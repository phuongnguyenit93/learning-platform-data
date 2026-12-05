# Auditing Unused Resources, Labels, and Permissions

In the **Configuration Operations** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson teaches how to audit ConfigMaps, Secrets, labels, and permissions accumulated across multiple deployments. The goal is to reduce surplus resources and excess permissions while preserving discovery, configuration updates, new Pod startup, and recovery capabilities.

An old object is not necessarily unused. It may be invoked monthly by a CronJob, read only at startup by an application, selected by a watcher via labels, or retained by a ReplicaSet for rollback. Therefore, auditing must produce per-object evidence and decisions rather than turning resource age or the absence of live Pods into automatic deletion criteria.

## 1. Scenario and Target Outcomes

Suppose namespace `shop` runs service `checkout` with these characteristics:

- Current Pods receive ConfigMap `checkout-config-r9` and Secret `checkout-db-cred-r5` via volumes.
- The application still uses DiscoveryClient to discover Services and EndpointSlices in `shop`.
- ConfigMap `checkout-config-r6` no longer appears in the current release configuration.
- Label `legacy.example/refresh` remains left over after switching the configuration update mechanism.
- An old RoleBinding still grants the runtime ServiceAccount permission to read Secrets via the API.
- CronJob `monthly-reconciliation` has no running Pod at audit time, yet still needs its own credential.

The operations team wants to remove what is no longer needed without breaking service discovery, halting refreshes for other applications, or destroying the rollback path.

After this lesson, you will be able to:

1. Inventory resources and consumers across both live state and future deployment templates.
2. Distinguish descriptive labels from control-affecting labels.
3. Evaluate effective permissions rather than merely inspecting Role names or binding counts.
4. Convert a cleanup candidate into a scoped change with clear verification and recovery plans.

Commands in this lesson are examples for a learning environment or environments with appropriate permissions. They are for observation; change decisions must go through the system's proper resource management source.

## 2. Classifying Audit Findings Before Cleaning Up

Use a simple set of statuses in the report:

| Assessment status | Meaning | Next action |
| --- | --- | --- |
| In use | Confirmed consumer or function exists | Retain and update ownership metadata |
| Intentionally retained | Serves rollback, scheduled runs, or recovery workflows | Record rationale, end condition, and review date |
| Insufficient evidence | Unclear owner, consumer, or observation scope | Continue investigating; do not conclude removable |
| Removal candidate | No remaining need within verified scope | Prepare change, tests, and recovery plan |
| Removed and verified | Management source and live state updated | Close record with post-change evidence |

These are report statuses defined by the operations team, not built-in Kubernetes labels. Do not attach experimental labels to running resources merely to build a candidate list.

### Signals That Only Prompt Questions

| Signal | Why is it insufficient to conclude unused? |
| --- | --- |
| Exists for a long time | May be stable configuration or long-lived credentials |
| No `ownerReferences` | Standalone resources can still be used by Pods or clients |
| No Pods currently referencing it | Workloads scaled to 0, CronJobs, or rollbacks may still need it |
| No recent GET requests seen | Clients may read at startup or rely on caches/files |
| Role not called by current runtime | Permissions may serve reconnect, refresh, or another controller |
| Label absent from application code | Services, policies, watchers, or admin tools may use it |
| Name not found in one YAML file | Name may be rendered, profile-computed, or from another source |

Strong evidence combines declarative source, cluster state, effective configuration, behavior across required lifecycle events, and confirmation from the responsible owner. A quiet observation window does not prove every future usage branch has been eliminated.

## 3. Inventorying by Exact Scope and Managing Actor

### 3.1. Identifying Keys and Required Fields

Each item should be identified by at least `apiGroup/kind`, namespace if applicable, and name. Also record the live object's UID when distinguishing cases where the same name was recreated.

Useful columns:

| Information group | Example |
| --- | --- |
| Identity | `core/ConfigMap`, `shop`, `checkout-config-r6`, live UID |
| Operational ownership | Team managing `checkout`, contact, repository/overlay |
| Lifecycle management | GitOps, Helm, operator, controller, or provisioning workflow |
| Consumers | Deployment, CronJob, property source, watcher, policy |
| Retention rationale | Valid rollback target until selected milestone |
| Evidence and limits | Which workload types were checked; unknown dynamic sources |
| Proposal | Keep, narrow, transfer ownership, or remove |
| Recovery | Source manifest revision, Secret source, and required verification steps |

Recommended labels like `app.kubernetes.io/name`, `instance`, `part-of`, and `managed-by` help tools identify applications. They remain metadata that must be verified, not absolute proof of ownership or consumption. [Kubernetes: Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/).

### 3.2. Initial Observation with Read-Only Commands

```powershell
kubectl get deployments,statefulsets,daemonsets,replicasets,jobs,cronjobs,pods -n shop
kubectl get configmaps -n shop -o custom-columns='NAME:.metadata.name,CREATED:.metadata.creationTimestamp'
kubectl get secrets -n shop -o custom-columns='NAME:.metadata.name,TYPE:.type,CREATED:.metadata.creationTimestamp'
kubectl get services -n shop --show-labels
kubectl get serviceaccounts,roles,rolebindings -n shop
kubectl get clusterroles,clusterrolebindings
```

Cluster-scoped commands are only for operators with matching observation permissions. Do not treat results truncated by RBAC as a complete dataset.

`custom-columns` restricts what is printed on screen for Secrets; it does not turn LIST Secret permission into metadata-only access. The operator must hold appropriate permissions; never grant broad permissions to an application just to run an inventory sweep. Kubernetes notes that GET/LIST/WATCH on Secrets can expose Secret data. [Kubernetes: Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

`kubectl get all` does not list every resource type requiring review. Explicitly list the relevant types, and include custom resources from operators or platforms in use.

### 3.3. Ownership Differs from Usage References

`ownerReferences` express Kubernetes owner/dependent relationships, distinct from label/selector matching. A ConfigMap name in a PodSpec does not automatically create an `ownerReference` tying the ConfigMap's retention or deletion to the Pod. [Kubernetes: Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

Garbage collection handles lifecycle relationships known to Kubernetes; it does not prove on the application team's behalf that every ConfigMap, Secret, or label has zero consumers left. [Kubernetes: Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Do not add `ownerReference` arbitrarily just to "keep things tidy." Changing these relationships can cause resources to be deleted along with an owner or violate ownership scope rules.

## 4. Finding Direct References from Workloads

### 4.1. Locations That Must Be Checked

Do not inspect only `spec.containers` of currently running Pods:

| Reference source | Common locations |
| --- | --- |
| Volume | `volumes[].configMap`, `volumes[].secret` |
| Projected volume | ConfigMap/Secret sources in `volumes[].projected.sources` |
| Environment variables | `env[].valueFrom.configMapKeyRef` and `secretKeyRef` |
| Env group imports | `envFrom[].configMapRef` and `secretRef` |
| Image pull credentials | `imagePullSecrets` on Pods or related ServiceAccount config |
| API identity | `serviceAccountName` |
| Workload templates | Pod templates in Deployment, StatefulSet, DaemonSet, ReplicaSet, and Job |
| Schedules | `CronJob.spec.jobTemplate.spec.template` |
| Auxiliary components | Init containers, sidecars, and ephemeral containers when present |

Old ReplicaSets and templates scaled to 0 matter when evaluating Pod recreation or rollback capability. A CronJob with no current Pod still represents a declared future consumer.

### 4.2. PowerShell Script to Build a Reference Table

The script below queries a single namespace and outputs referenced object names; it does not query ConfigMap/Secret contents and makes no cluster changes. Workload snapshots can still contain sensitive data if someone placed literal values in a PodSpec, so do not export full JSON to shared artifacts.

```powershell
$auditNamespace = 'shop'
$workloadTypes = 'deployments,statefulsets,daemonsets,replicasets,jobs,cronjobs,pods'
$workloadSnapshot = kubectl get $workloadTypes -n $auditNamespace -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to retrieve a complete workload snapshot; cannot conclude references are missing.'
}
$workloads = ($workloadSnapshot | ConvertFrom-Json).items

function New-ReferenceRow {
    param(
        [string]$Workload,
        [string]$RefKind,
        [string]$RefName,
        [string]$Path
    )
    if (-not [string]::IsNullOrWhiteSpace($RefName)) {
        [pscustomobject]@{
            Namespace = $auditNamespace
            Workload = $Workload
            Kind = $RefKind
            Name = $RefName
            Path = $Path
        }
    }
}

$references = @(
    foreach ($item in $workloads) {
        $workloadName = '{0}/{1}' -f $item.kind, $item.metadata.name
        $podSpec = switch ($item.kind) {
            'Pod' { $item.spec }
            'CronJob' { $item.spec.jobTemplate.spec.template.spec }
            default { $item.spec.template.spec }
        }
        if ($null -eq $podSpec) { continue }

        foreach ($volume in @($podSpec.volumes)) {
            if ($null -eq $volume) { continue }
            New-ReferenceRow $workloadName 'ConfigMap' $volume.configMap.name 'volume'
            New-ReferenceRow $workloadName 'Secret' $volume.secret.secretName 'volume'
            foreach ($source in @($volume.projected.sources)) {
                if ($null -eq $source) { continue }
                New-ReferenceRow $workloadName 'ConfigMap' $source.configMap.name 'projected'
                New-ReferenceRow $workloadName 'Secret' $source.secret.name 'projected'
            }
        }

        $containers = @($podSpec.containers) + @($podSpec.initContainers) + @($podSpec.ephemeralContainers)
        foreach ($container in $containers) {
            if ($null -eq $container) { continue }
            foreach ($entry in @($container.env)) {
                if ($null -eq $entry) { continue }
                New-ReferenceRow $workloadName 'ConfigMap' $entry.valueFrom.configMapKeyRef.name 'env'
                New-ReferenceRow $workloadName 'Secret' $entry.valueFrom.secretKeyRef.name 'env'
            }
            foreach ($entry in @($container.envFrom)) {
                if ($null -eq $entry) { continue }
                New-ReferenceRow $workloadName 'ConfigMap' $entry.configMapRef.name 'envFrom'
                New-ReferenceRow $workloadName 'Secret' $entry.secretRef.name 'envFrom'
            }
        }

        foreach ($pullSecret in @($podSpec.imagePullSecrets)) {
            if ($null -eq $pullSecret) { continue }
            New-ReferenceRow $workloadName 'Secret' $pullSecret.name 'imagePullSecrets'
        }
        $accountName = $podSpec.serviceAccountName
        if ([string]::IsNullOrWhiteSpace($accountName)) { $accountName = 'default' }
        New-ReferenceRow $workloadName 'ServiceAccount' $accountName 'serviceAccountName'
    }
)

$references |
    Sort-Object Kind, Name, Workload, Path -Unique |
    Format-Table Namespace, Workload, Kind, Name, Path -AutoSize
```

This is an evidence-gathering tool for the listed standard fields, not a universal detector of all unused resources. It does not check `ServiceAccount.imagePullSecrets`, Ingress TLS Secrets, custom resources, CSI/providers, dynamically computed names, Git/Helm sources, or off-cluster release history.

An empty result only means nothing was found in that field set and snapshot. Never wire a "zero references found" list straight into bulk delete commands.

## 5. Accounting for Dependencies Not Directly Inside PodSpec

### 5.1. Spring Cloud Kubernetes Property Sources

An application can call the Kubernetes API to fetch configuration by name, profile, or selector. Example source configuration:

```yaml
spring:
  application:
    name: checkout
  cloud:
    kubernetes:
      config:
        namespace: shop
        sources:
          - name: checkout-defaults
          - name: checkout-config-r9
```

Names in this example are configuration sources, not volume references guaranteed to appear in PodSpec. Spring Cloud Kubernetes supports naming rules and multiple ConfigMap sources; profile-specific sources or extra configs must also be checked per your active release. [Spring Cloud Kubernetes: ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

During an audit, inspect effective configuration from authoritative sources: packaged defaults, environment variables, imports, overlays, and bootstrap mechanics if used. Do not search only for literal object names inside Deployment files.

Pay special attention to default names derived from `spring.application.name`, sources shared across multiple applications, and chart-rendered names. Not finding `checkout-defaults` in volume lists does not prove it is no longer used.

### 5.2. DiscoveryClient, LoadBalancer, and Watchers

| Component | Dependencies to record |
| --- | --- |
| DiscoveryClient | Search namespaces, Services, Endpoints/EndpointSlices, metadata or labels used |
| Spring Cloud LoadBalancer | Instance list source, metadata used for selection, and cache effects |
| Configuration Watcher | Namespaces, ConfigMap/Secret selectors, refresh targets, and controller identity |
| Shared Config Server or Discovery Server | Applications in other namespaces may consume data indirectly |

An application not directly calling GET ConfigMap does not mean the system does not need that object: an intermediary component or watcher may still need it. Similarly, a Service still called via DNS or external clients does not become surplus merely because one DiscoveryClient stopped using it.

### 5.3. Distinguishing "No Longer Observed" from "No Longer Needed"

A client can continue running on cached data or configuration already loaded into memory. Revoking a permission or deleting a resource and seeing current requests succeed does not prove the next startup cycle will succeed.

Verification scope must cover relevant lifecycle behaviors: starting a new Pod, refreshing, reconnecting watches, loading required profiles, running scheduled jobs, and recovering from retained versions. Not everything must run in production; choose environments and test steps proportional to the change's impact.

## 6. Auditing Labels as Part of the System Contract

### 6.1. Who Reads This Label?

| Label location | Potential consumers | Impact of removal or modification |
| --- | --- | --- |
| Pod labels | Service selectors, NetworkPolicy, scheduling, monitoring | Alters endpoint sets, network paths, or Pod selection |
| Service labels | DiscoveryClient, monitoring tools, routing rules | Service disappears from discovery or is interpreted differently |
| ConfigMap/Secret labels | Configuration Watcher or custom controllers | Stops watching or changes processed config set |
| Namespace labels | Policies or admin tools selecting namespaces | Changes policy enforcement scope |
| ClusterRole labels | Aggregation mechanics | Alters rules aggregated into another Role |
| Ownership/management labels | Helm, GitOps, inventory, or operations automation | Breaks identification or gets overwritten by management tools |

Distinguish labels on Deployment metadata from labels in Pod `spec.template.metadata.labels`. They reside on different objects. Removing a label "on the Deployment" can produce very different outcomes depending on which location was edited.

Selectors using `!=` or `notin` can match objects lacking that label key altogether. Therefore, never treat a negated selector as automatic proof that the matched set represents confirmed-removable resources. [Kubernetes: Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

### 6.2. Service Labels Are Not the Same as Service Selectors

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: shop
  labels:
    app.kubernetes.io/name: checkout
    discovery.example/enabled: "true"
spec:
  selector:
    app.kubernetes.io/name: checkout
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

`metadata.labels` describes the Service itself. `spec.selector` selects Pods to populate the serving endpoint set. Removing a metadata label used for discovery and changing the Pod selector are two independent changes. [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/).

If the application configuration specifies:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        service-labels:
          discovery.example/enabled: "true"
```

removing `discovery.example/enabled` from the Service can drop that Service from the discovery set. Certain metadata also affects instance interpretation; DiscoveryClient documentation defines port-selection rules, including the `primary-port-name` label on Services. [Spring Cloud Kubernetes: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Never assume a label is "decorative" merely because the Service still has a ClusterIP or Pods remain Ready. Check both the instance list clients actually receive and business calls routed through LoadBalancer.

### 6.3. Configuration Watcher Labels

In the default configuration described by current documentation, Watcher selects ConfigMaps labeled `spring.cloud.kubernetes.config: "true"`. Watching Secrets must be explicitly enabled; when enabled, the corresponding label is `spring.cloud.kubernetes.secret: "true"`. Selectors can be reconfigured. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Before removing a label:

1. Identify which Watcher is running and its actual version/configuration.
2. Determine whether the resource falls within its selected set.
3. Identify which applications receive refreshes from that resource.
4. Verify whether the update flow is still needed, including whether apps moved to rollout.
5. Switch or retire the old mechanism in the right order, then verify a subsequent config change.

Never delete a shared Watcher merely because `checkout` no longer needs refresh. Other applications may still depend on that controller. Filtering labels used by Watcher also do not create label-scoped RBAC restrictions for Watcher's identity.

### 6.4. Example of Removing a Proven-Redundant Label

Suppose you verified `legacy.example/refresh` is no longer used by code, controllers, selectors, charts, or automation, while the watcher label still serves a verified flow. The diff in the managed source might be simply:

```diff
 metadata:
   labels:
     app.kubernetes.io/name: checkout
     spring.cloud.kubernetes.config: "true"
-    legacy.example/refresh: "enabled"
```

Do not simultaneously rename the ConfigMap, change the loading source, and revoke API permissions in the same change just to clean up a label. Isolating independent variables helps pinpoint causes if refresh recipients or application behavior shift.

### 6.5. Labels Can Participate in Role Aggregation

A ClusterRole not directly referenced by any RoleBinding can still contribute rules to an aggregated ClusterRole via label selectors. Removing an aggregation label can silently strip permissions elsewhere; directly editing `rules` on an aggregated role may also be overwritten by the controller. [Kubernetes RBAC: Aggregated ClusterRoles](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#aggregated-clusterroles).

Consequently, auditing RBAC labels must inspect `aggregationRule` and generated Roles, rather than searching only `roleRef` names.

## 7. Auditing and Narrowing Unneeded Permissions

### 7.1. Tracing from Subject to Effective Permissions

Audit chain:

```text
Workload / controller / job
  → ServiceAccount or user identity
  → RoleBindings and ClusterRoleBindings, including group bindings
  → Roles / ClusterRoles, including aggregation
  → allowed resources, namespaces, and verbs
  → actual runtime needs across lifecycle phases
```

Kubernetes RBAC is additive across applicable grants and has no deny rules. Deleting one binding may not reduce permissions if another binding still grants the same capability. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

For each permission proposed for removal, answer:

- Who holds it, and which overlapping grant paths exist?
- Which feature previously needed this permission, and how has that feature changed?
- Is it used only at startup, refresh, reconnect, or on infrequent schedules?
- Do shared controllers or workloads scaled to 0 still need it?
- After the change, which required permissions must stay and which excess permissions must be gone?

A ServiceAccount with no running Pods at audit time is not necessarily unused. Check templates, schedules, and deployment sources. Bindings referencing a deleted identity should also be cleaned up on schedule, because reusing an identity name can unintentionally reactivate old permissions. Kubernetes recommends periodically auditing redundant RBAC entries and privilege escalation paths. [Kubernetes: RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

### 7.2. Post-Change Permission Contract for `checkout`

In the verified scenario:

| Need | Decision |
| --- | --- |
| Reading mounted ConfigMap and Secret | Keep volume references; runtime needs no API permission for file reading |
| Discovery in `shop` | Keep permissions matching the discovery resources of the active implementation |
| Legacy Secret API reads | Remove the old grant path after proving zero consumers remain |
| Shared Watcher | Keep separate identity and permissions strictly matching its required scope |
| Creating/editing workloads or RBAC by runtime | Outside the example's runtime contract |

Sample Role for an **implementation verified to need only Service and EndpointSlice reads**, without reading Pods for extra metadata:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-discovery
  namespace: shop
rules:
  - apiGroups:
      - ""
    resources:
      - services
    verbs:
      - get
      - list
      - watch
  - apiGroups:
      - discovery.k8s.io
    resources:
      - endpointslices
    verbs:
      - get
      - list
      - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-discovery
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout-runtime
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-discovery
```

This is not a universal default Role for every starter. If your release uses Endpoints or requires extra resources, check the exact implementation and live requests before choosing rules. Never retain Secret permissions simply because an older example lumped every resource into one Role.

Applying a new narrower Role while leaving the old RoleBinding granting LIST/WATCH Secret does not complete narrowing. Edit or remove the exact excess grant in the managed source after checking all subjects sharing that Role.

The runtime still needs API credentials for discovery; do not blindly disable token automounting solely because it stopped reading Secrets via the API. Conversely, a workload fully migrated to DNS and mounted files can be evaluated to further reduce permissions and token mounting.

### 7.3. When Is a Role or ClusterRole a Removal Candidate?

Having no direct binding is only a signal. Before concluding, check:

1. Related RoleBindings/ClusterRoleBindings across the full scope.
2. `aggregationRule` and aggregation labels.
3. Whether chart, operator, or GitOps desired state still declares the need.
4. Responsibilities of the controller or system account managing the object.
5. Recovery, bootstrap, or infrequently run job scenarios.

Do not edit system Roles/Bindings as if they were application-owned resources. If they fall within audit scope, coordinate with the platform owner and corresponding reconciliation mechanism.

## 8. Verifying Permissions Before and After Changes

### 8.1. Matrix of Permissions to Keep vs. Remove

For `checkout-runtime`'s contract, use PowerShell to impersonate the identity alongside standard ServiceAccount groups:

```powershell
$identityArgs = @(
    '--as=system:serviceaccount:shop:checkout-runtime'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:shop'
    '--as-group=system:authenticated'
)

kubectl auth can-i get services -n shop @identityArgs
kubectl auth can-i list endpointslices.discovery.k8s.io -n shop @identityArgs
kubectl auth can-i get configmaps/checkout-config-r9 -n shop @identityArgs
kubectl auth can-i list secrets -n shop @identityArgs
kubectl auth can-i watch secrets -n shop @identityArgs
kubectl auth can-i patch configmaps/checkout-config-r9 -n shop @identityArgs
kubectl auth can-i create deployments.apps -n shop @identityArgs
```

The operator needs appropriate user and group impersonation permissions. When an environment uses a different identity mechanism, align the group set and checks with the workload's real identity. `kubectl auth can-i` tests whether an action is permitted; it does not prove the resource exists or that application features work. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Expected results after removing redundant grants:

| Action | Result in example |
| --- | --- |
| GET Service in `shop` | `yes` |
| LIST EndpointSlice in `shop` | `yes` |
| GET ConfigMap consumed via volume | `no` |
| LIST/WATCH Secret | `no` |
| PATCH ConfigMap | `no` |
| Create Deployment | `no` |

A `no` result is the intentional outcome for out-of-scope checks; the CLI may return a non-zero exit code. Do not treat every non-zero result as a test environment failure.

If LIST Secret still returns `yes`, hunt down the remaining grant source rather than looking only at the new Role. If a required discovery permission flips to `no`, the narrowing change has not succeeded.

The application can still read mounted credentials even when GET/LIST Secret via the API is denied. Those are two separate data paths. Revoking API permissions also does not erase credential copies already received by running processes.

### 8.2. Verify Behavior, Not Just Capabilities

Functional checks should correspond to the changes made:

| Change | Verification required |
| --- | --- |
| Removed legacy config API permissions | New Pods start, read files, and serve with right configuration |
| Retained discovery permissions | Instance list is accurate and clients call services after updates/reconnects |
| Removed old watcher label | Retained flows still update properly; retired flow stops firing unexpected refreshes |
| Removed old config version | No retained templates or recovery scripts still require that name |
| Removed scheduled job permissions | Run the corresponding job in a test environment, not just HTTP runtime checks |
| Narrowed namespace scope | Out-of-scope consumers identified and handled |

Healthy running Pods can mask a bug that surfaces only on the next startup. A client with an open watch may not re-authenticate/re-authorize until a new connection opens. Include those lifecycle milestones in the verification plan rather than merely waiting a fixed time and concluding success.

## 9. Using Runtime Observation and Audits Within Their Limits

### 9.1. Match Observation Windows to Usage Cycles

Observation duration must align with startup, refresh, reconnect, CronJob schedules, credential rotation, and rollback windows. A monthly job cannot be declared unused simply because zero activity occurred over 30 minutes.

When waiting a full cycle is impractical, run controlled verification in an appropriate environment and document uncovered gaps. Never turn missing data into negative proof.

Useful logs/metrics include:

- `Forbidden` errors, ConfigMap/Secret not-found errors, and volume mount failures.
- Startups, restarts, readiness, and ability to execute valid work.
- Discovery instance counts, instance-selection errors, and service call errors.
- Where refreshes are delivered, effective configuration versions, and convergence latency.
- Scheduled job completions, new connections, and reconnect behavior.
- Resources recreated by controllers or permissions unexpectedly re-granted by management sources.

These items are system observability requirements, not default metrics guaranteed by Spring Cloud Kubernetes. Never put Secret values, full configurations, or credentials into logs/metrics.

### 9.2. What Can Audit Logs Help Prove?

API audit logs can identify the identity, verb, resource, namespace, and object name accessed. `Metadata` level records operation metadata without request/response bodies; configure audit policies appropriately to avoid storing Secret payloads. [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

For volume-reading applications, each file read does not generate a new GET Secret request from the application. Therefore, seeing zero GETs in audit logs does not prove the process is not using the credential.

Also know whether audit logging is enabled, covers the relevant request types, and retains enough history. A collection gap is not evidence that a permission or resource went unused.

### 9.3. Post-Change Observation Commands

```powershell
kubectl get pods -n shop -l app.kubernetes.io/name=checkout
kubectl get endpointslices -n shop -l kubernetes.io/service-name=checkout
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl logs -n shop -l app.kubernetes.io/name=checkout -c app --since=10m --prefix=true
```

Match labels and container names against real manifests. Events do not replace audit logs or client logs for enumerating all API requests. Service EndpointSlices do not replace inspecting the instance list reaching DiscoveryClient/LoadBalancer, especially when caches or additional filters exist.

## 10. Cleaning Up via the Managing Source While Preserving Recovery

### 10.1. Turning Findings into Concrete Changes

Each candidate with sufficient evidence needs:

| Item | Details to define |
| --- | --- |
| Exact object | Kind, namespace, name, and live UID check when needed |
| Source to edit | Repository, chart, operator, or actual provisioning system |
| Removal rationale | Consumers migrated, permission unneeded, or label has zero readers |
| Blast radius | Covered workloads, controllers, namespaces, and lifecycle phases |
| Verification plan | Kept/removed permissions, startup, and related functions |
| Stop conditions | Discovery, refresh, mount, startup, or job failures beyond tolerance |
| Recovery | Source manifests, Secret provisioning path, and minimum permissions to restore |

Re-check live state right before executing. Stale snapshots may miss a recent rollout or a recreated object with the same name. When tooling supports UID/`resourceVersion` preconditions, use them to protect intent against the exact target object.

Never use broad selectors or "missing retain label" filters as a substitute for a reviewed object list. A dry-run validates an API request at the API layer, not whether the resource lacks business consumers.

### 10.2. With GitOps, Helm, or Operators

If desired state still declares the object, manual deletion in the cluster may just create drift followed by recreation. Conversely, with pruning enabled, removing a manifest from desired state can delete the live resource. Flux clearly documents garbage collection for previously applied resources absent from the current revision. [Flux: Kustomization, prune](https://fluxcd.io/flux/components/kustomize/kustomizations/#prune).

For controller-managed labels or rules, edit the authoritative source. Never try to hold a live edit that fights the reconciling chart or controller.

Inspect the rendered plan before applying: was only the intended label, binding, or resource removed; does it pull in unrelated chart changes; will rollback-retained resources get pruned? When an operator creates a target Secret, examine both the source declaration lifecycle and operator policies rather than deleting only the child Secret.

### 10.3. Remove Demand Before Removing Provisioning Capability

A typical retirement order for `checkout`'s legacy mechanism:

1. Confirm the new loading source and all related workloads have switched to the chosen contract.
2. Verify startup, discovery, and retained update flows.
3. Remove labels/config triggering the old mechanism if no longer needed.
4. Revoke the old permission grant path; retain permissions for active features.
5. Confirm no templates or pending jobs rely on the old resource.
6. After the valid retention window, remove the old resource from the management source.
7. Observe reconciliation status and behavior at scheduled checkpoints.

Adjust ordering to actual dependencies. Do not keep a dangerous permission merely to wait on removing a descriptive label; equally, do not revoke permissions still needed by a consumer before migrating that consumer.

Keep changes small enough to isolate impact. A single batch changing Service selectors, deleting Secrets, dropping Watcher, and editing ClusterRoles makes root-cause analysis difficult if functionality degrades.

### 10.4. Recovery Is More Than Recreating an Object Name

If recovery is needed, use source manifests and authorized data paths, ordering resources ahead of referencing workloads. Note that recreated objects receive new UIDs, alongside relevant ownership and controller relationships.

For Secrets, old YAML copies or ciphertexts are useful only if decryption still works and the credential remains valid at the target system. Deleting a Kubernetes Secret does not revoke a database password; recreating a Secret does not make a revoked password work again.

If only one feature needs recovery, restore the exact needed scope rather than granting `cluster-admin` or every old permission to get past errors. Record the recovery decision in the management source so controllers do not keep oscillating state.

Resources stuck in `Terminating` must have their owners/controllers and finalizers inspected. Never strip finalizers merely to empty a cleanup list without understanding the lifecycle invariant they protect.

## 11. Lab Practice and Recording Results

### 11.1. Candidate Matrix for the Scenario

After collecting and verifying sufficient evidence, an illustrative report might look like:

| Item | Confirmed evidence | Decision |
| --- | --- | --- |
| `checkout-config-r9` | Pod template and config source actively using it | Keep |
| `checkout-config-r8` | Part of accepted rollback bundle | Retain temporarily; review at end of rollback window |
| `checkout-config-r6` | Not used by live/desired state, outside retained rollback bundle | Removal candidate in separate change |
| Label `legacy.example/refresh` | Zero consumers in audited scope | Remove exact key; keep required control labels |
| Legacy runtime Secret API binding | Consumers migrated to volumes; permission matrix and startup tests pass | Revoke this grant path |
| Secret for `monthly-reconciliation` | Still referenced by CronJob template | Keep despite zero current Pods |
| ClusterRole with no direct binding but aggregation | Rules still aggregated into another Role | Do not mark surplus solely from binding lookup |
| Resource with unidentified owner | Evidence scope incomplete | Insufficient evidence; continue establishing ownership |

Conclusions in this table are hypothetical post-verification outcomes, not instructions to delete matching names on a real cluster.

### 11.2. Practice Sequence

Use a test namespace, non-sensitive config, and dummy credentials or restricted test accounts:

1. Deploy a workload using active configuration, a rollback version, and a genuinely obsolete old version.
2. Add a CronJob with its own Secret and zero running Pods to see the limitation of scanning only Pods.
3. Build an inventory and run the reference script; document the covered source set.
4. Reconcile property sources, Service/discovery selectors, watchers, and effective permissions.
5. Pick an old label with zero consumers, create a diff removing only that label, and verify retained flows.
6. Narrow the runtime's legacy API permissions; test both allowed and disallowed actions.
7. Spawn new Pods or roll out in the lab, verifying discovery and config loading still work.
8. For scheduled jobs, verify schedule/template and test execution via the proper lab workflow.
9. Remove the confirmed-obsolete config version through the management source; verify controllers do not recreate it or prune retained versions.
10. Practice recovering a selected item, confirming no out-of-contract broad permissions are needed.

Never use real Secret data or another application's resources to demonstrate cleanup. This exercise evaluates evidence quality and functional preservation, not how many delete commands were run.

### 11.3. Evidence to Close an Audit Cycle

Record at minimum: reviewed item list, per-item decisions, observation scope, management source revision, actual changes, before/after permission matrices, functional test results, and items lacking sufficient evidence.

Progress metrics can include unresolved-owner items closed, excess grant paths removed, zero-consumer legacy labels retired, and retained items with clear review milestones. Pair these with functional guardrails such as mount/startup errors, unexpected 403s, empty discovery, and non-converging refreshes.

Schedule the next audit based on release cadence, configuration mechanism changes, credential rotations, and operations team lifecycle. Intentionally retained items must be revisited against their recorded conditions rather than living forever simply because they were once marked needed for rollback.
