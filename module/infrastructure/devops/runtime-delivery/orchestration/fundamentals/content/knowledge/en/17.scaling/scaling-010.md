# Preventing Fixed Replica Configurations From Conflicting With Autoscalers

## Why Can Replica Configuration Conflict With an Autoscaler?

In Kubernetes, the **spec.replicas** field of a Deployment or StatefulSet defines the number of Pods the controller must maintain. When a fixed replica count is committed in a manifest, declarative tools such as Helm or GitOps controllers can repeatedly reapply that value. Meanwhile, an autoscaler such as **HorizontalPodAutoscaler (HPA)** also modifies replica counts based on load and metrics.

If both the deployment manifest and the autoscaler try to control replica counts, two reconciliation loops overwrite each other. For example, Git declares 3 replicas, HPA scales up to 6 under high load, and then GitOps syncs and reverts the Deployment back to 3. HPA sees load is still high and scales back to 6. The result is Pod count oscillation, inability to retain autoscaling decisions, or continuous Pod creation and deletion.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand ownership of the `replicas` field between workload manifests and autoscalers, how HPA updates the scale subresource, and how to configure Helm/GitOps so two controllers do not manage the same field simultaneously.

## Scaling Mechanics in Kubernetes

Deployments and StatefulSets expose a **scale subresource** for reading or updating the desired replica count. HPA watches metrics and adjusts the target workload's scale through this subresource. Whenever `replicas` changes, the Deployment controller or StatefulSet controller reconciles by creating or deleting Pods to match the desired count.

HPA does not replace the Pod-managing controller. HPA only computes desired replicas; the workload controller remains responsible for creating, updating, and deleting Pods.

~~~mermaid
flowchart TD
    Metrics[Resource metrics / custom metrics] --> HPA[HorizontalPodAutoscaler]
    HPA -->|Updates scale subresource| Scale[Deployment or StatefulSet scale]
    Scale --> Spec[spec.replicas]
    Spec --> Controller[Workload controller]
    Controller --> Pods[Pods created or deleted]
    Git[Git / Helm / GitOps manifest] --> Apply[Apply or reconcile]
    Apply --> Spec
~~~

In this diagram, both HPA and manifest application can mutate the replica count. Design the pipeline so only a single authority owns replica count while autoscaling is active.

### How Does HPA Compute Replica Counts?

For resource usage metrics such as CPU, HPA compares current usage against the configured target. The commonly used conceptual formula is:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas} \times
\frac{\text{currentMetric}}{\text{targetMetric}}
\right\rceil
\]

For example, a Deployment currently has 4 Pods, average CPU is at 80%, and the target is 50%. HPA may compute desired replicas as:

\[
\left\lceil 4 \times \frac{80}{50} \right\rceil = 7
\]

The final result is further constrained by `minReplicas`, `maxReplicas`, tolerance, stabilization windows, scaling policies, and metric availability. This formula explains the scaling direction, not a promise that HPA always jumps directly to that number.

With percentage CPU utilization, containers must declare CPU requests so HPA has a denominator for relative usage. Without suitable requests, utilization cannot be determined for those containers and HPA cannot compute `desiredReplicas` as expected.

## Why Do Two Controllers Overwrite Each Other?

Consider a Deployment manifest stored in Git:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

HPA scales the Deployment up to 6 replicas as load rises. However, the next GitOps sync or Helm release reapplies the manifest with `replicas: 3`. HPA then re-evaluates metrics and scales back up again.

~~~mermaid
sequenceDiagram
    participant Git as Git / Helm
    participant API as Kubernetes API
    participant HPA as HPA controller
    participant Deploy as Deployment controller

    Git->>API: Apply replicas=3
    API->>Deploy: Desired replicas=3
    HPA->>API: Scale replicas=6
    API->>Deploy: Desired replicas=6
    Deploy->>API: Create additional Pods
    Git->>API: Reconcile replicas=3
    API->>Deploy: Desired replicas=3
    Deploy->>API: Delete excess Pods
    HPA->>API: Metrics still high, scale up to 6
~~~

This is a state-ownership conflict. HPA reacts to metrics, while GitOps reacts to drift between Git state and cluster state. Both systems behave correctly on their own, yet the configuration permits both to write to the same field.

Conflicts also occur when:

- A Helm chart always renders **spec.replicas** even when autoscaling is enabled.
- A pipeline runs **kubectl apply** with a fixed-replica manifest after HPA scales.
- A cron script runs **kubectl scale** to set replicas manually while HPA stays active.
- Multiple deployment tools manage the same Deployment with differing `replicas` settings.
- An operator edits `replicas` live, only for the next sync to revert it to Git's value.

## Principle: Only One Source Decides the Replica Count

When HPA manages a workload, HPA should be the sole authority for replica counts. The Deployment or StatefulSet manifest still defines image, selector, template, resources, volumes, and other fields, but should not keep enforcing a hardcoded `replicas` value.

When autoscaling is disabled, declaring `replicas` in the manifest remains appropriate because the manifest owns the Pod count.

| Operating mode | Replica source of truth | Recommended configuration |
| --- | --- | --- |
| No autoscaling | Deployment manifest | Declare `spec.replicas` in Deployment/StatefulSet |
| HPA active | HPA via scale subresource | Omit `replicas` from the reconciled manifest |
| HPA paused by procedure | Operator or manifest per agreed runbook | Adjust min/max or perform controlled ownership handoff |
| KEDA managing autoscaling | KEDA creates/manages HPA and scale target | Prevent other tools from writing fixed `replicas` |

No hardcoded manifest value can simultaneously pin Pod counts and allow HPA free scaling. Pick one clear operating mode and configure deployment tooling accordingly.

## How to Configure a Deployment When Using HPA

Once HPA is created to manage a Deployment, omit the `replicas` field from the manifest. Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

When creating a brand-new Deployment without `replicas`, the API server defaults the initial count to 1; HPA then adjusts it to match `minReplicas` and metrics when the controller reconciles. When migrating a running Deployment from a fixed-replica manifest to HPA, removing the field from the manifest may cause the API server to apply the default before HPA updates it again. Perform this transition during a controlled rollout, monitor HPA and Pod counts, and configure an appropriate `minReplicas` to limit disruption.

HPA declares replica bounds and target metrics:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 75
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

In this example:

- HPA manages the Deployment named `catalog` in namespace `shop`.
- Replicas are bounded between 2 and 12.
- Target CPU utilization is 60% and target memory utilization is 75% relative to corresponding requests.
- Scale-up can grow rapidly per policy; scale-down uses a 300-second stabilization window to curb oscillation.
- Actual behavior also depends on metric availability, container requests, HPA evaluation logic, and cluster state.

With multiple metrics, HPA computes required replicas per metric, typically selects the highest valid recommendation, and then applies bounds and scaling behavior. If one metric fails to fetch, results can be affected; check HPA status rather than assuming failing metrics are ignored identically in all cases.

## Configuring Helm Charts Not to Render `replicas` When Autoscaling Is Enabled

Many Helm charts expose both `replicaCount` and `autoscaling.enabled`. The Deployment template should render `replicas` only when autoscaling is disabled.

Example `values.yaml`:

~~~yaml
replicaCount: 3

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 12
  targetCPUUtilizationPercentage: 60
~~~

Inside the Deployment template, use a conditional:

~~~yaml
spec:
{{ if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
{{ end }}
  selector:
    matchLabels:
      app: {{ include "catalog.selectorLabels" . | nindent 8 }}
~~~

The HPA template renders only when autoscaling is enabled:

~~~yaml
{{- if .Values.autoscaling.enabled }}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {{ include "catalog.fullname" . }}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {{ include "catalog.fullname" . }}
  minReplicas: {{ .Values.autoscaling.minReplicas }}
  maxReplicas: {{ .Values.autoscaling.maxReplicas }}
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: {{ .Values.autoscaling.targetCPUUtilizationPercentage }}
{{- end }}
~~~

When `autoscaling.enabled` is true, Helm renders the HPA and omits `spec.replicas` from the Deployment. When disabled, the chart renders the count from `replicaCount`. That allows the same chart to support both modes cleanly without creating two replica writers.

After updating templates, inspect the rendered manifests before deploying:

~~~bash
helm template catalog ./chart -n shop -f values-production.yaml
helm diff upgrade catalog ./chart -n shop -f values-production.yaml
~~~

Verify that the Deployment lacks `spec.replicas` when autoscaling is enabled and that the HPA points to the exact Deployment name. Do not check only the values file, because templates might still render `replicas` unconditionally regardless of `autoscaling.enabled`.

## GitOps: Retaining Automatic Reconciliation Without Overwriting Scale

GitOps controllers continuously compare cluster state against Git and reconcile drift. If GitOps keeps treating `spec.replicas` as a managed field, it will revert changes made by HPA.

The preferred fix remains omitting `spec.replicas` from rendered manifests whenever HPA is active. When source manifests cannot be changed immediately, you can use your GitOps tool's field-ignore mechanism, provided you understand how that tool applies updates.

For example, with Argo CD, you can ignore differences at JSON pointer `/spec/replicas`:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: catalog
      namespace: shop
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
~~~

`ignoreDifferences` stops Argo CD from flagging HPA-driven replica changes as drift needing correction. Depending on sync behavior, `RespectIgnoreDifferences=true` instructs syncs to honor ignored fields when applying resources. Verify your organization's Argo CD version and sync behavior before relying on this option.

Avoid broad wildcard ignores across all Deployments if only certain workloads use HPA. Scoping by group, kind, name, and namespace lowers the risk of ignoring a `replicas` change that should remain Git-managed.

For other GitOps tools, look up the equivalent mechanism to release reconciliation ownership of `replicas` or render manifests without that field. Do not assume an Argo CD annotation or setting works identically in Flux, a Helm controller, or another tool.

## Server-Side Apply and Field Ownership

Kubernetes Server-Side Apply (SSA) records field managers in `metadata.managedFields`. This makes it possible to see which manager claimed ownership of object fields and detect certain conflicts when multiple managers apply updates.

However, `managedFields` does not automatically prevent all conflicts between HPA and deployment tools. HPA mutates the scale subresource; other tools may use client-side apply, full updates, or custom sync methods. Depending on API calls, one side can still overwrite values without raising the conflict error an operator expects.

Principles to follow:

- Never force field ownership with `force-conflicts` just to silence a conflict without deciding which manager owns `replicas`.
- Inspect `managedFields` when diagnosing which tool manages an object and its fields.
- Verify whether deployment tooling uses client-side apply, server-side apply, or update calls.
- Pick one authoritative source for `replicas` and configure other managers to drop the field.
- Do not assume multiple field managers automatically imply a conflict; read actual ownership and update behavior.

Inspect managed fields with:

~~~bash
kubectl get deployment catalog -n shop -o yaml --show-managed-fields
kubectl get deployment catalog -n shop -o jsonpath='{.spec.replicas}'
kubectl get hpa catalog -n shop -o yaml
~~~

YAML output with `managedFields` can be verbose. Share only relevant sections and avoid leaking Secrets or sensitive data into logs.

## Manual Operations While HPA Is Active

The `kubectl scale` command modifies replica count at the moment it runs:

~~~bash
kubectl scale deployment/catalog -n shop --replicas=5
~~~

If HPA stays active, HPA may revert replicas back to match metrics and min/max bounds on its next evaluation cycle. Running `scale` creates no lasting guarantee that the workload will hold 5 replicas.

To change the floor or ceiling, update the HPA instead:

~~~bash
kubectl patch hpa catalog -n shop --type merge -p '{"spec":{"minReplicas":4,"maxReplicas":16}}'
~~~

In production, HPA edits should also flow through the organization's managed config source, such as GitOps or Helm values, to avoid drift. Pause HPA only under a clear runbook defining when replica ownership transfers and how autoscaling resumes.

Avoid mixing manual `kubectl scale`, an active HPA, and a fixed-replica GitOps sync without clear rules. Doing so leaves cluster state dependent on reconciliation timing and metric polling order.

## Prerequisites for HPA to Work Correctly

Removing `replicas` from manifests only fixes the ownership conflict. HPA still needs properly configured metrics and workload settings.

### Resource Metrics and Requests

For utilization-based CPU/memory metrics, containers must declare requests. Metrics Server or a compatible resource metrics provider must be healthy so HPA can retrieve usage data.

Check:

~~~bash
kubectl top pods -n shop
kubectl describe hpa catalog -n shop
kubectl get apiservices
~~~

If HPA reports `FailedGetResourceMetric`, inspect the Metrics API, Metrics Server, kubelet connectivity, node health, and metric availability. If requests are missing, utilization may report `unknown` for those containers.

### Min, Max, and Scaling Behavior

HPA operates strictly between `minReplicas` and `maxReplicas`. If a workload hits `maxReplicas` while load remains high, HPA cannot scale further. When load drops, it will not scale below `minReplicas`.

`behavior.scaleUp` and `behavior.scaleDown` regulate scaling velocity, cap Pod churn per interval, and dampen oscillation. A scale-down stabilization window is especially valuable under fluctuating load, though it should not be excessively long if workloads must shrink promptly to save resources.

### Application Readiness and Startup

New Pods take time to start and may not be Ready right away. HPA incorporates rules to dampen the impact of unready Pods on CPU calculations, yet readiness/startup probes and startup times remain critical. If new Pods repeatedly fail to reach Ready, adding replicas yields no extra serving capacity.

### Cluster Resource Limits

HPA can request more Pods, yet the scheduler still needs nodes with sufficient CPU, memory, GPUs, or matching topology. If the cluster lacks capacity, new Pods remain Pending. Where needed, Cluster Autoscaler or node autoscaling provisions nodes, which operates at a separate scaling layer from HPA.

Keep these distinct:

- **HPA:** adjusts workload Pod counts.
- **Cluster Autoscaler / node autoscaler:** adjusts cluster node counts based on scheduling demand.
- **VPA:** recommends or adjusts container requests/limits per policy; can interact with HPA when sharing request-based CPU/memory utilization metrics and requires careful design.

## Diagnosing Repeatedly Reset Replica Counts

When replicas repeatedly climb and snap back, inspect HPA, the Deployment, events, and deployment tooling simultaneously.

~~~bash
# Watch HPA and scaling reasons
kubectl get hpa -n shop -w
kubectl describe hpa catalog -n shop

# Watch Deployment replica counts
kubectl get deployment catalog -n shop -w
kubectl describe deployment catalog -n shop

# Inspect event history
kubectl get events -n shop --sort-by=.lastTimestamp

# Inspect HPA config and current replicas
kubectl get hpa catalog -n shop -o yaml
kubectl get deployment catalog -n shop -o yaml --show-managed-fields
~~~

Correlate replica change timestamps with:

- HPA conditions and events such as `SuccessfulRescale` or `FailedGetResourceMetric`.
- Sync runs from Argo CD, Flux, or CI/CD pipelines.
- Helm upgrade or `kubectl apply` executions.
- Manual `kubectl scale` invocations.
- `replicas` values in rendered manifests and Git.

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| HPA scales replicas up, then Deployment snaps back to Git count | GitOps reconciles fixed `spec.replicas` | Remove `replicas` from manifest or configure scoped field ignore |
| After each Helm upgrade, Pods revert to `replicaCount` | Helm template still renders `spec.replicas` with autoscaling enabled | Make template conditional on `autoscaling.enabled` |
| HPA never changes replicas | Failing metrics, missing requests, invalid target, or pinned at min/max | Check HPA conditions, Metrics API, requests, and bounds |
| Pods grow, but many stay Pending | Cluster lacks capacity or scheduling constraints block placement | Check scheduler events, quotas, node capacity, and node autoscaler |
| Replicas oscillate up and down continuously | Fluctuating metrics, poorly tuned stabilization or policies | Adjust HPA behavior, metric choice, and observation window |
| `kubectl scale` overridden by HPA | HPA remains the active controller | Edit HPA min/max or execute controller handoff runbook |

Do not react to resetting Pod counts by raising `maxReplicas` or deleting the HPA immediately. First determine which manager writes `replicas`, what manifests are rendered, and when reconciliations fire.

## Practice: Eliminating a Replica Ownership Conflict

Suppose Deployment `catalog` declares 3 replicas in Git. HPA sets `minReplicas: 2`, `maxReplicas: 10`, and a 60% CPU target. Under load, HPA scales Pods up to 7, but Argo CD syncs the Deployment back down to 3.

Follow this sequence:

1. Confirm HPA targets the right Deployment and reads healthy metrics.
2. Inspect source manifests and Helm/Kustomize rendered output to verify whether `spec.replicas` is still emitted.
3. Update the configuration source so `replicas` is omitted when HPA is enabled.
4. If the GitOps tool cannot change source manifests right away, configure field ignore specifically for `/spec/replicas` on that workload.
5. Sync the updated config and observe HPA alongside the Deployment over multiple cycles.
6. Apply controlled test load to confirm HPA scales Pods up.
7. Remove test load and observe scale-down respecting the stabilization window.
8. Verify GitOps syncs no longer reset HPA-managed replicas.

Completion criteria:

- HPA targets the correct workload with valid metrics.
- The Deployment manifest no longer sets hardcoded `replicas` while autoscaling is active, or GitOps ignores that field under a verified rule.
- HPA scales up and down freely between `minReplicas` and `maxReplicas`.
- GitOps syncs or Helm upgrades do not overwrite HPA-managed replica counts.
- New Pods schedule and reach Ready within cluster resource limits.
- When autoscaling is disabled, manifests manage replicas cleanly per the defined mode.

## Operational Principles

- Allow only one authority to control replica counts at any given time.
- When HPA is active, remove `spec.replicas` from reconciled manifests wherever possible.
- With Helm, render `replicas` only when autoscaling is disabled.
- With GitOps, scope ignored fields to specific workloads and verify both diff and sync behavior.
- Do not rely on `managedFields` as an automatic conflict shield; verify how each tool calls the API.
- Do not treat `kubectl scale` as a permanent configuration while HPA remains active.
- Tune min/max bounds and HPA behavior around cluster capacity, startup times, and load variability.
- Ensure metrics, requests, readiness, and node capacity support HPA turning decisions into real serving capacity.
- Monitor HPA, Deployment, events, and GitOps/Helm history together whenever replica counts shift unexpectedly.

HPA updates replica counts through the scale subresource based on metrics, whereas manifests, Helm, and GitOps can reapply declared replica counts. When both sides write to the same field, workloads repeatedly bounce up and down. Designating a single owner for `replicas`, omitting hardcoded counts when autoscaling is active, and verifying reconciliation behavior keep HPA stable, predictable, and aligned with desired workload state.
