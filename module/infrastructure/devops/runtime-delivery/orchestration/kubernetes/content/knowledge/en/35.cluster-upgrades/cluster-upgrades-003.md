# Detecting Deprecated APIs and Migrating Manifests Before API Removal

Upgrading Kubernetes is not merely swapping versions of `kube-apiserver`, kubelet, or node pools. A Deployment may be running fine today, yet the next deploy fails because its manifest still declares a **removed API version**. A controller, operator, or GitOps pipeline still calling an old endpoint can also stop reconciling after the upgrade, even if existing Pods are not deleted.

This lesson belongs to the **Cluster Upgrades** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Within the scope of operating Kubernetes from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, we practice detecting deprecated APIs, updating manifests to desired state, testing on a target cluster, and safely monitoring workloads. The focus is **migrating before API removal**, backed by evidence and a recovery plan.

After this lesson, learners will be able to:

- Distinguish between `deprecated` APIs, APIs no longer `served`, and objects stored inside the cluster.
- Inventory APIs used in Git/Kustomize/Helm manifests, live objects, webhooks, operators, and clients calling the API server.
- Identify exact replacement schemas and migrate Ingress, CronJob, PodDisruptionBudget, and HorizontalPodAutoscaler.
- Recognize cases where CRDs, conversion webhooks, or storage versions require a separate plan.
- Establish CI checks, testing on a target-version cluster, and upgrade/rollback runbooks based on real signals.

## 1. Understanding the Lifecycle of a Kubernetes API Version

A Kubernetes resource is identified by `apiVersion` and `kind`, for example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
```

`apiVersion` indicates the **object's API group and schema version**, not the cluster's Kubernetes version. An `apps/v1` resource can exist across many Kubernetes releases. When an old API is removed, what disappears is typically the **endpoint serving that version**; the object itself can still be accessed via the newer version if the group/resource remains supported and conversion is valid.

| Concept | Meaning | Operational Consequence |
| --- | --- | --- |
| `Deprecated` | API version announced for future removal; may still be served by the current API server | Old manifests and clients may still work, but migration must be planned |
| `Served` | API server currently provides a REST endpoint for that version | Manifests/clients can send requests to this endpoint if authorized |
| `Removed` / no longer served | Target-version API server no longer provides the old endpoint | `kubectl apply`, GitOps, or controllers calling the old API fail with `no matches for kind`/`the server could not find the requested resource` |
| `Preferred version` | Version prioritized by API discovery for a group/resource | `kubectl get` usually displays the preferred version, not which version the source manifest originally used |
| `Storage version` | How the resource is persisted internally in etcd | Does not necessarily match the `apiVersion` clients use; especially important when changing CRD versions |

```text
Manifest or client calls old API
               |
               v
        Kubernetes API server
          /           \
   Endpoint still   Endpoint
       served        removed
      |                |
      v                v
 Admission,       Request fails
 conversion            |
      |                v
      v           GitOps/controller
  Object is        cannot reconcile
 processed/stored
```

**Primary risk:** `kubectl get deployments` succeeding **does not prove** all Git manifests and clients have stopped using old APIs. `get` uses current API server/discovery, which can return objects in the newer version. You must inspect **declarative sources**, **rendered manifests**, and **actual requests hitting the API server**.

There is no single removal milestone for all APIs. The milestones below are useful historical examples; when planning for a specific cluster, always consult the **API deprecation guide for each target version** and your Kubernetes distribution's documentation.

| Resource / Legacy API | Replacement Version | Kubernetes Release Removing Old Endpoint | Migration Notes |
| --- | --- | --- | --- |
| `extensions/v1beta1` or `networking.k8s.io/v1beta1` `Ingress` | `networking.k8s.io/v1` | 1.22 | Update `backend` structure, declare `pathType`, check host/path/controller behavior |
| `batch/v1beta1` `CronJob` | `batch/v1` | 1.25 | Check schema, schedule, job template, and missed-schedule behavior |
| `policy/v1beta1` `PodDisruptionBudget` | `policy/v1` | 1.25 | Beware semantic difference when `selector: {}` |
| `autoscaling/v2beta1`/`autoscaling/v2beta2` `HorizontalPodAutoscaler` | `autoscaling/v2` | 1.26 | Check metrics/target structure, especially old manifests with custom metrics |
| `apps/v1beta1`, `apps/v1beta2` `Deployment` | `apps/v1` | 1.16 | `spec.selector` must be explicitly declared and match Pod template labels |

Do not assume every `v1beta1` API is removed at the same time. Nor should you arbitrarily edit the `apiVersion` of a third-party CRD without verifying that the CRD/controller supports the target schema.

## 2. Inventorying APIs to Migrate Before Modifying the Cluster

### 2.1. Lock Source, Target Versions, and Upgrade Schedule

Before editing manifests, identify the running API server version and the **planned** target upgrade version:

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
```

`kubectl version` displays client/server details if permissions and connectivity allow; node versions do not necessarily match the API server version during an upgrade. Also record versions of dependent components: ingress controller, CSI/CNI, metrics adapter, policy engine, GitOps controller, operators, and CLIs/SDKs talking to the API server.

Build a matrix for **every minor version traversed** in the upgrade plan (not just the final one): which APIs remain served, which become deprecated, which are removed, and what controller/CRD compatibility requirements apply. When stepping through multiple minor versions sequentially, fix issues before the first step that stops serving an old API.

### 2.2. Inspect APIs Currently Served by the Cluster

```bash
kubectl api-versions
kubectl api-resources
kubectl get --raw /apis/networking.k8s.io
kubectl get --raw /apis/networking.k8s.io/v1
kubectl explain ingress.spec.rules --api-version=networking.k8s.io/v1
```

- `kubectl api-versions` and API discovery show versions **served in the current cluster**. Having an old API present here **does not** prove it will exist on the target version.
- `kubectl api-resources` helps identify resource types and API groups, but does not replace the per-release deprecated API catalog.
- `kubectl explain --api-version=...` helps read field structures from the served schema; some extensions/CRDs may need OpenAPI or separate docs if explanations are incomplete.
- RBAC permissions or API discovery configuration can restrict some commands. Do not treat an authorization error as evidence an API was removed.

### 2.3. Inspect Declarative Sources and Rendered Output

Inspect the **Git repositories serving as the source of desired state**: raw YAML, Kustomize bases/overlays, Helm charts/templates, operator-generated manifests, deploy workflows, Jobs, or scheduled `kubectl apply` scripts.

```bash
# Run in the repository containing manifests (for example with rg/ripgrep):
rg -n 'apiVersion:[[:space:]]*(extensions/v1beta1|networking.k8s.io/v1beta1|batch/v1beta1|policy/v1beta1|autoscaling/v2beta[12]|apps/v1beta[12])' .

# If using Kustomize, inspect the transformed YAML:
kubectl kustomize ./deploy/overlays/staging

# If using Helm, inspect YAML rendered for the target Kubernetes version:
helm template orders ./charts/orders --namespace shop --kube-version 1.XX.0
```

`1.XX.0` is a placeholder for the target version and must be substituted before running. With Helm, you may also need to pass `--values`, `--set`, or `--api-versions` matching the environment so templates take the right branches; Helm templates with conditionals like `.Capabilities.APIVersions.Has` and `.Capabilities.KubeVersion` can emit **different** APIs per target. Do not merely grep source templates and declare everything clean, because `apiVersion` may be constructed dynamically.

Beyond rendered manifests, inspect **release manifests/history** managed by Helm or GitOps: the latest revision may be fixed, yet rolling back to an older chart/revision could recreate removed APIs. CI pipelines, Helm chart catalogs, and fallback environment configs must all receive the same fix.

### 2.4. Check Clients and Controllers Still Calling Old Endpoints

The strongest observation source is requests hitting the API server: audit logs (when enabled), API server dashboards, and deprecated-API metrics. Where `apiserver_requested_deprecated_apis` is exposed, filter by `group`, `version`, `resource`, `subresource`, and `removed_release` to see which deprecated requests the API server **has seen**.

```promql
apiserver_requested_deprecated_apis{group="networking.k8s.io",version="v1beta1"}
```

This metric is a **detection signal**, typically tracking that a request occurred since the API server process started; a non-zero value does not prove requests are still arriving continuously. To pinpoint **which client, when, and from where**, use audit logs with timestamps, `userAgent`, identity/service account, verb, and request URI if your audit policy logs those fields. The API server can also emit deprecation warnings to clients; warnings should be surfaced in CI/logs and addressed, though they do not replace runtime inventorying.

Commonly overlooked actors include: operators built on old Kubernetes client libraries, custom controllers, external cron jobs/scripts, webhooks/policy engines, CI/CD pipelines, backup/restore tools, and GitOps controllers. Updating a manifest to `apps/v1` does not fix an old binary still watching `extensions/v1beta1`.

### 2.5. Do Not Confuse Returned Object API Version with Creation Version

```bash
kubectl get deployments -A -o yaml
kubectl get ingress -A -o yaml
```

These commands are useful for viewing **current state**, but the `apiVersion` shown in the output usually reflects the version returned by the API server, **does not prove** which version originally created the object, and does not reveal which endpoints every script calls. A robust inventory combines Git sources, rendered output, audit/metrics, and client inspection.

## 3. Migrating Ingress to `networking.k8s.io/v1`: Schema Changes Required

This is a common case when preparing for Kubernetes 1.22. Consider a legacy Ingress:

```yaml
apiVersion: networking.k8s.io/v1beta1
kind: Ingress
metadata:
  name: storefront
  namespace: shop
spec:
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            backend:
              serviceName: storefront
              servicePort: 80
```

In `networking.k8s.io/v1`, you must declare `pathType` and convert the backend structure from `serviceName`/`servicePort` to `service.name`/`service.port`. Updated manifest:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
  namespace: shop
spec:
  ingressClassName: public
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: storefront
                port:
                  number: 80
```

This example assumes the cluster has an `IngressClass` named `public` supported by the ingress controller and a Service `shop/storefront` exposing `port: 80`. Verify the actual class before applying; some older controllers used the `kubernetes.io/ingress.class` annotation, while `spec.ingressClassName` follows its own class-selection mechanism. Do not pick a class name solely because it appears in an example.

| Legacy Field | New Field | What to Verify |
| --- | --- | --- |
| `apiVersion: networking.k8s.io/v1beta1` | `networking.k8s.io/v1` | Target cluster serves v1, controller understands Ingress v1 |
| `backend.serviceName: storefront` | `backend.service.name: storefront` | Service exists in the exact namespace |
| `backend.servicePort: 80` | `backend.service.port.number: 80` | This is the **Service port**, not necessarily the container port |
| Path without `pathType` | `pathType: Prefix` or appropriate type | Routing/path matching behavior after conversion |
| Old class annotation, if any | `spec.ingressClassName` per controller capability | Controller picks up the rule and applies configuration |

**Watch path semantics:** `Prefix` in Ingress v1 matches by path segment, which does not automatically equate to regex or custom string-prefix rules of all legacy ingress controllers. `ImplementationSpecific` leaves path interpretation to the controller; it is not a guarantee that old behavior stays identical. For paths with rewrites/regex/redirects or vendor-specific annotations, test against the **exact target controller** with real requests rather than bulk-editing YAML by pattern.

After applying in a test environment matching the target version:

```bash
kubectl -n shop get ingress storefront -o yaml
kubectl -n shop describe ingress storefront
kubectl -n shop get service storefront
curl -v --resolve shop.example.com:80:203.0.113.10 http://shop.example.com/
```

`203.0.113.10` is a documentation example IP; substitute the actual listener IP. If the system uses HTTPS, test TLS/SNI with an HTTPS URL and `--resolve shop.example.com:443:<real-IP>`, verifying certificate, hostname, and path. `kubectl apply` succeeding is not enough: verify controller reconciliation, Service endpoints, and end-user responses.

## 4. Other Common API Migrations

### 4.1. CronJob: `batch/v1beta1` → `batch/v1`

Kubernetes removed the `batch/v1beta1` endpoint for CronJob in 1.25; `batch/v1` was already available earlier. For a simple CronJob, many fields stay the same, yet you must still check the schema and Job execution results:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: cleanup
  namespace: shop
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: cleanup
              image: registry.example.com/shop-cleanup:v2
              command: ["/app/cleanup"]
```

The image and command here are illustrative. Before migrating, check `schedule`, `concurrencyPolicy`, deadlines, `timeZone` against target cluster support, behavior when jobs run slow, ServiceAccount permissions, and resource limits. Do not trigger a data-modifying cleanup job solely to test schema; validate via dry-run and harmless jobs in staging.

### 4.2. PodDisruptionBudget: `policy/v1beta1` → `policy/v1`

Example updated PDB:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: storefront-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: storefront
```

**Critical trap:** in `policy/v1beta1`, `selector: {}` selects **no Pods**; in `policy/v1`, an empty selector `{}` selects **all Pods in the namespace**. Therefore, changing only `apiVersion` on a PDB with an empty selector can unexpectedly block drains/maintenance for unrelated workloads. Inspect and declare explicit selectors; check `currentHealthy`, `desiredHealthy`, `disruptionsAllowed`, and selected Pods via `kubectl describe pdb`.

### 4.3. HorizontalPodAutoscaler: From Beta to `autoscaling/v2`

HPAs in `autoscaling/v2beta1` or `autoscaling/v2beta2` must move to `autoscaling/v2` before beta endpoints are removed in Kubernetes 1.26. Example using CPU utilization:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: storefront-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: storefront
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

In older beta versions, the `spec.metrics[].resource`/`target` structure differed from v2. Verify every field rather than mechanically swapping `apiVersion`, especially for object/external/custom metrics. Beyond schema, verify Metrics Server/metrics adapters, container CPU requests, HPA conditions, and that the Deployment can scale up within quota/node limits.

### 4.4. Legacy Deployment APIs and Immutable Selectors

When moving a `Deployment` from `apps/v1beta1`/`apps/v1beta2`/`extensions/v1beta1` to `apps/v1`, ensure `spec.selector` is explicitly declared and **matches** `spec.template.metadata.labels`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: storefront
  template:
    metadata:
      labels:
        app: storefront
    spec:
      containers:
        - name: storefront
          image: registry.example.com/storefront:v4
```

For existing Deployments, the selector is normally **immutable** in `apps/v1`. If the migrated manifest changes the selector, the API server will reject the update; do not rush to delete/recreate a production Deployment to fix a schema error, as doing so can cause downtime or orphan/replace Pod ownership. Preserve the valid selector from live managed state and test updates in a compatible environment.

## 5. CRDs, API Aggregation, and Operators: Migration Takes More Than One `apiVersion` Line

Third-party APIs have lifecycles independent of built-in Kubernetes APIs. A `CustomResourceDefinition` (CRD) declares served and storage versions and may use a conversion webhook when schemas change. An API from an aggregated API server via `APIService` also depends on that extension API server's Service/certificate/backend.

```bash
kubectl get crd
kubectl get apiservice
kubectl get crd <crd-name> -o yaml
kubectl get crd <crd-name> -o jsonpath='{.status.storedVersions}{"\n"}'
```

`<crd-name>` is a placeholder; do not run literal `<`/`>` brackets. For CRDs, understand three parts:

| Field | Content | What to Watch |
| --- | --- | --- |
| `spec.versions[].served` | Whether an endpoint for this version is exposed to clients | Do not disable the old version before all clients/operators use the new version |
| `spec.versions[].storage` | Version used to persist new/updated objects | Only one primary storage version at a time; changing it does not automatically migrate existing stored objects |
| `status.storedVersions` | List of versions ever used to store objects and possibly still present in storage | Do not remove old versions from status by guesswork before objects are truly migrated |

Changing CRD versions typically involves: confirming the operator supports both old/new versions; deploying the schema and conversion webhook (if needed); keeping both versions `served` during transition; migrating clients/manifests to the new version; updating the storage version and **migrating stored data using the CRD/operator's proper method**; and only after verifying all objects and clients have moved, disabling `served` on the old version and cleaning `storedVersions` per supported procedure.

If a conversion webhook is unavailable when the API server needs to convert versions, LIST/GET/UPDATE operations on objects can fail even when the new YAML is valid. Check operator/webhook health, TLS, networking, RBAC, and upgrade order before changing CRDs. Many operators manage their own CRDs; manually editing a CRD may be overwritten by the operator/Helm/GitOps or break later upgrades.

## 6. Migrating Manifests and Dependent Actors via a Workflow

### 6.1. Define Verification Outputs for Each API

An item in the migration plan should include:

| Tracking Column | Example |
| --- | --- |
| Legacy API / removed version | `networking.k8s.io/v1beta1`, Ingress; endpoint removed in 1.22 |
| Related manifests/charts | `deploy/base/ingress.yaml`, `charts/storefront/templates/ingress.yaml` |
| Related clients/controllers | ingress controller, GitOps reconciler, deploy scripts, SDK inside operator |
| New API and schema differences | `networking.k8s.io/v1`, `pathType`, `backend.service` |
| Test criteria | Server dry-run passes; rule picked up by controller; TLS/HTTP routing works |
| Owner, environment, rollback | Service owner; target-version staging; release/chart with new schema |

### 6.2. Render, Validate, and Test on the Exact Target Cluster

Safe flow for each manifest group:

1. **Capture baseline:** record Kubernetes and controller versions, resource inventory, Ready Pods, HPA/PDB, routes, latency/error metrics, Job schedules, and storage health.
2. **Edit declarative source:** update YAML/Helm/Kustomize in the repository or wherever GitOps manages desired state; do not merely run `kubectl edit` and introduce source drift.
3. **Render with real config:** inspect all overlays/values/conditional templates deployed to environments, including rollback revisions and scheduled Jobs.
4. **Validate schema:** use a linter or Kubernetes schema validator with the target version's catalog, then run `kubectl apply --dry-run=server` on a **test cluster running the target version** with matching CRDs/admission webhooks.
5. **Test behavior:** for Ingress verify host/path/TLS; for HPA verify metrics/scaling; for CronJob verify schedule and Job; for PDB verify selected Pods and eviction budget; for CRDs verify conversion, reconciliation, and data.
6. **Controlled rollout:** canary/small service groups first, monitor warnings/deprecated API requests, and upgrade the cluster only once acceptance criteria pass.

Example check on pre-rendered manifests in a build output directory:

```bash
kubectl --context <target-staging-context> apply \
  --dry-run=server -f ./rendered/

kubectl --context <target-staging-context> diff -f ./rendered/
```

Replace `<target-staging-context>` with the real staging context before running. `--dry-run=server` invokes schema/admission on the **connected server**, so running it against an old cluster does not fully predict future target cluster behavior. It does not persist objects yet still exercises supported validation/admission stages; it may be rejected by webhooks that do not declare appropriate dry-run support. `kubectl diff` only shows config differences and may return a non-zero exit code when differences exist; it does not replace traffic testing.

If a CRD is not yet installed on the test environment, testing a Custom Resource manifest will fail with `no matches for kind` even when the manifest is valid. Install the CRD/operator **at the right version and in the right order** in staging before testing CRs. Do not relax checks by disabling validation globally.

### 6.3. Verify Binary Compatibility and RBAC

Before upgrading the cluster, upgrade or replace clients/controllers that do not support the new API. Logs may show `failed to list/watch ...`, `no matches for kind`, discovery cache errors, or REST requests to old endpoints; some errors only appear after a restart because existing watches stay open until disconnected.

RBAC `apiGroups` usually specify the group such as `networking.k8s.io` without the version (`v1`/`v1beta1`), yet changing group or kind may require additional permissions for the actual resource/subresource. Check ServiceAccounts, permissions, and audit logs; never grant `cluster-admin` just to silence API errors.

## 7. Pre-, During-, and Post-Upgrade Runbook

### Before the Change Window

- Confirm source/target versions and all intermediate steps in the upgrade schedule; review the API deprecation guide for exact releases.
- Eliminate removed APIs from Git sources, Helm/Kustomize renders, operators, client SDKs, and scheduled scripts. Inspect warnings/audit/metrics over an observation window long enough to capture periodic Jobs.
- Complete `server dry-run` and functional conformance tests on a staging cluster matching the target version with compatible controllers and CRDs.
- Account for headroom for Pod restarts, rollouts, node drains, HPAs, and PDBs; verify backups/restores for stateful resources and data recoverability.
- Prepare a rollback **compatible with the target API schema**. An old chart revision containing a removed API is not a safe rollback once the cluster upgrades.

### During the Change Window

```bash
kubectl get nodes -o wide
kubectl get deployments -A
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get events -A --sort-by=.lastTimestamp
kubectl get --raw /apis/networking.k8s.io
```

Monitor API server availability, error rates, and deprecated API warnings; controller health and reconcile errors; Pod ready, pending, and crashloop ratios; Service/Ingress routes, TLS, HPAs, PDBs, and missed CronJob schedules. When API errors occur, capture **request URI/group/version/kind, userAgent, and client identity** rather than patching only the object shown in `kubectl get`.

### After the Upgrade

Verify GitOps/Helm sync has no version errors; controllers maintain desired state; workloads actively serve requests; CronJob schedules fire properly; HPAs have metrics; PDBs and drains still have budget; and CRD/webhook conversions succeed. Monitor through at least one full cycle of important periodic jobs, as legacy API failures can remain hidden until a rarely run script triggers.

Do not declare APIs clean simply because the deprecated metric shows nothing on a cluster that **already removed that endpoint**: legacy requests may be failing before being counted under the deprecated metric. Inspect API errors and client logs throughout the post-upgrade phase.

## 8. Diagnosing Test or Upgrade Failures

| Symptom | Suspect | How to Verify / Remediate |
| --- | --- | --- |
| `no matches for kind "Ingress" in version "networking.k8s.io/v1beta1"` | Old endpoint not served | Check rendered YAML, discovery, and target version; migrate to `networking.k8s.io/v1` with valid schema |
| `unknown field "serviceName"` | Changed `apiVersion` while leaving old backend fields | Switch to `backend.service.name`/`service.port` and add `pathType` |
| Ingress apply succeeds yet returns HTTP 404 | Different controller/class/path or precedence | Check class, rules, and logs; test request by hostname/path, verify Service endpoints |
| Migrated PDB unexpectedly blocks many Pods | `selector: {}` differs semantically between v1beta1/v1 | Inspect selector and `describe pdb`, replace with explicit `matchLabels`/selector |
| `failed to list/watch` in operator | Binary uses removed API version | Identify `userAgent`/resource from logs, upgrade operator/client SDK and permissions if needed |
| `Conversion webhook failed` on Custom Resource | Missing webhook, TLS/service error, or unsupported conversion | Inspect CRD, webhook endpoints, certificates, and logs; restore webhook before migrating data |
| HPA exists yet metrics show `<unknown>` | Broken metrics schema migration or non-responsive metrics adapter | `describe hpa`, adapter/APIService, requests, and metric source |
| Helm rollback fails due to legacy API | Rollback chart/revision renders unserved manifest | Use a schema-migrated rollback release or a valid application recovery path on the target cluster |

### Scenario A: New Manifest Is Correct, Yet Helm Still Creates Legacy Ingress

Source YAML moved to `networking.k8s.io/v1`; staging tested a single file and passed. However, the Helm chart has conditional branches on `.Capabilities.KubeVersion`, and another environment renders `networking.k8s.io/v1beta1`. During the upgrade, GitOps fails to create the Ingress. Resolution: reproduce rendering with the **exact values and target version** Helm uses, fix conditional templates, and review rollback chart revisions. Test across the full supported version matrix before merging.

### Scenario B: Resource Still Exists, Yet Operator Stops Updating

A CRD has `v1alpha1` and `v1beta1`; new manifests use beta, the API server returns CRs normally, yet an older operator still calls the alpha endpoint whose `served` flag was turned off. No new Pods reconcile. You must upgrade the operator/controller in compatible order, keep alpha served during the transition while safe, verify conversion webhooks and storage versions, and only then disable the endpoint. Changing only the Custom Resource manifests is insufficient.

### Scenario C: After Upgrade, CronJob Stops Running on Schedule

CronJob source moved to `batch/v1`, yet an init script or backup tool still creates Jobs/CronJobs via the legacy API. Testing only `kubectl get cronjobs` missed this rare code path. Check audit logs around scheduled times, script images/CLIs, and API permissions, then update the tool and run a safe test job in staging. Keep verification spanning at least one real schedule cycle in the release plan.

## 9. Acceptance Rules and Self-Practice

Consider an API group **upgrade-ready** only with evidence that: source manifests and rendered output contain no versions removed in the target; server-side validation passes on a suitable staging cluster; clients/controllers/operators are tested against the new API; no relevant deprecated requests appear during a meaningful observation period; all key application functions and data are verified; and rollback versions also use served APIs.

### Self-Practice Questions

1. Why is `kubectl get ingress -A -o yaml` returning `networking.k8s.io/v1` insufficient to conclude all Ingress manifests have been migrated?
2. An Ingress v1beta1 uses `backend.serviceName`, `backend.servicePort`, and omits `pathType`. What mandatory edits and routing tests are required before Kubernetes 1.22?
3. An old PDB specifies `selector: {}`. What can happen if you only change `policy/v1beta1` to `policy/v1` and run `kubectl drain`?
4. A deprecated API metric holds value 1 for several hours. Can you conclude a controller is continuously calling the old API? What data sources identify the culprit?
5. For a CRD with two versions, why does changing `spec.versions[].storage` not mean all old objects have been migrated in etcd? When can the old version be removed from `status.storedVersions`?
6. Does server dry-run on a 1.21 cluster prove an Ingress manifest will work on a 1.22 cluster? Where else must you verify?
7. A Helm rollback revision still contains a `batch/v1beta1` CronJob after the cluster moves to 1.25. How should the rollback plan be prepared before upgrading?

### Reference Docs for Version-by-Version Verification

- [Kubernetes Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/) — check deprecation/removal milestones and schema changes per release.
- [Kubernetes API Reference](https://kubernetes.io/docs/reference/kubernetes-api/) — fields and data types supported by the API server.
- [CustomResourceDefinition Versioning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/) — served/storage versions, conversion, and CRD data migration.
- [Kubernetes Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) — compatibility limits among API server, kubelet, `kubectl`, and control components.

**End goal of a successful migration plan:** the new APIs are used consistently across manifests, pipelines, and clients; target-version staging confirms full admission, reconciliation, and application behavior; every API slated for removal is addressed before upgrading the cluster; and operators have monitoring data plus a compatible recovery path. Kubernetes maintains **desired state** only as long as controllers and management tools can still communicate with the API server using served schemas.
