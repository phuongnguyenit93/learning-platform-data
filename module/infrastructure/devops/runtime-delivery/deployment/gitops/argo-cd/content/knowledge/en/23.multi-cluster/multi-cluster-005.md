# Deploying the Same Application to Multiple Clusters with ApplicationSet

ApplicationSet lets you describe one Application template and generate multiple Applications from a selected list of clusters. Each Application has an explicit Git source, project, and destination; the Application controller continues to synchronize each application with its corresponding target cluster.

This approach avoids duplicating Application manifests, but does not turn multiple clusters into a single deployment transaction. One cluster can be `Synced` and `Healthy` while another cluster lacks permissions, fails to pull images, or does not have a required API version yet. Operators must control both the selected cluster set and deployment evidence on each cluster.

This lesson uses the Cluster generator to deploy an application from the same Git commit to two lab clusters, verify rollout at each site, and then extend to per-environment configuration and cluster add/remove lifecycles.

## 1. Model: one ApplicationSet, multiple Applications, multiple independent states

~~~mermaid
flowchart TD
    R["Managed cluster registrations and labels"] --> G["Cluster generator + selector"]
    T["Application template + selected Git commit"] --> S["ApplicationSet controller"]
    G --> S
    S --> A["Application fleet-demo-west"]
    S --> B["Application fleet-demo-east"]
    A --> C["Cluster west / fleet-demo namespace"]
    B --> D["Cluster east / fleet-demo namespace"]
    C --> E["Sync and health of west"]
    D --> F["Sync and health of east"]
~~~

Example output:

| Application | Source | Destination | Namespace |
|---|---|---|---|
| `fleet-demo-west` | Same repo, path, and Git SHA | West API server | `fleet-demo` |
| `fleet-demo-east` | Same repo, path, and Git SHA | East API server | `fleet-demo` |

Two Deployments across two clusters can share the name `fleet-demo`. They live in two different Kubernetes APIs. Two Applications in the Argo CD management namespace must have different names.

Layers to distinguish:

- **ApplicationSet:** selects clusters and generates/updates Applications.
- **Application:** represents one deployment of the application at one destination.
- **Workload:** Deployment, Service, ConfigMap, and other resources on the target cluster.
- **Traffic/data:** cross-cluster load balancing, global DNS, and data replication require separate design.

ApplicationSet does not automatically establish inter-cluster networking, replicate databases, or shift traffic when a region fails.

## 2. Choosing the right generator

| Source of cluster list | Suitable choice | Characteristics |
|---|---|---|
| Clusters registered in Argo CD with clear metadata | Cluster generator | Uses registration inventory and selectors |
| Short, fixed list reviewed directly | List generator | Explicitly states names/servers and parameters |
| Inventory in a separate repository | Git generator or appropriate combination | Must tie inventory to registration and policy |
| Many applications multiplied by many clusters | Matrix of app source and Cluster generator | Must control product count and avoid name collisions |

For a single application and already-registered clusters, the Cluster generator is usually the clearest starting point. There is no need for Matrix just to generate two Applications for one application.

The Cluster generator reads Argo CD cluster registration data, typically stored in Secrets in the Argo CD namespace. It provides parameters such as `name`, `nameNormalized`, `server`, and metadata for templates. [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

A cluster does not automatically become a valid destination merely by having a name entry in Git. Argo CD still needs connectivity, credentials, target permissions, and matching project policies.

## 3. Fleet metadata contract

Before writing the ApplicationSet, define operationally meaningful metadata:

~~~yaml
metadata:
  labels:
    argocd.argoproj.io/secret-type: cluster
    fleet.example.com/name: fleet-demo-lab
    fleet.example.com/enabled: "true"
    fleet.example.com/id: west
    fleet.example.com/environment: lab
    fleet.example.com/rollout-ring: canary
~~~

These labels reside on the **cluster registration Secret**, not on target Nodes or Namespaces.

| Label | Meaning | Who should modify it |
|---|---|---|
| `fleet.example.com/name` | Application fleet participated in | Platform or inventory owner |
| `fleet.example.com/enabled` | Whether selected for current generation | Onboarding/offboarding flow |
| `fleet.example.com/id` | Short, stable, unique ID for naming formula | Cluster registration flow |
| `fleet.example.com/environment` | Select environment configuration when needed | Reviewed configuration flow |
| `fleet.example.com/rollout-ring` | Metadata for grouping rollouts | Release flow |

Changing membership labels can make Applications appear or disappear. Changing IDs can equate to deleting the old-named Application and creating a new name. These changes must be reviewed as deployment changes, not merely metadata decoration.

The ID label should be:

- Short and valid as part of a Kubernetes name when interpolated into the naming formula.
- Free of mutable info like IP addresses or employee display names.
- Unique within the scope of the ApplicationSet.
- Kept stable across the expected lifetime of the cluster registration.

`nameNormalized` normalizes cluster names, but does not guarantee uniqueness after normalization or length after suffixing. Two different strings can normalize to the same name. If using a separate ID, still validate uniqueness and length.

For label keys containing `/` or `.`, Go Template typically accesses them with `index`:

~~~gotemplate
{{ index .metadata.labels "fleet.example.com/id" }}
~~~

`missingkey=error` helps, though it does not replace data validation: map access via `index` should not be treated as checking all empty keys or invalid business values. In the lab, the selector explicitly allows two IDs, `west` and `east`, to clarify scope.

## 4. Cluster selection must be explicit

A selector can combine label conditions:

~~~yaml
generators:
  - clusters:
      selector:
        matchLabels:
          argocd.argoproj.io/secret-type: cluster
          fleet.example.com/name: fleet-demo-lab
          fleet.example.com/enabled: "true"
        matchExpressions:
          - key: fleet.example.com/id
            operator: In
            values: ["west", "east"]
~~~

`matchLabels` conditions and expressions must all be satisfied together. Two values in `In` represent matching either of those two IDs.

This gives two layers of selection:

1. The cluster must actively belong to the fleet and be enabled.
2. The cluster ID must be in the lab allowlist.

A new cluster with matching fleet labels but ID `north` will not be deployed automatically. It requires reviewing and adding the ID to the ApplicationSet manifest. For a large fleet, the allowlist can be replaced by another inventory contract, such as ID existence and platform-controlled membership; in that case, editing labels becomes a direct deployment-granting path and must be governed accordingly.

### Local cluster

The default cluster where Argo CD runs may not have an explicit registration Secret. A selector based on Secret labels may not select this default local cluster.

However, if the local cluster already has a registration Secret and matching labels, it can be selected. Do not treat `secret-type: cluster` as a "remote-only in every setup" guarantee. Verify the actual endpoint set before applying.

### One endpoint is not two independent clusters

Do not create two Secrets pointing to the same API endpoint and treat them as two independent physical targets. Doing so can create two Applications managing the same namespace/resources and lead to ownership conflicts.

Before generating, verify:

~~~text
each cluster ID → exactly one intended registration
each registration → exact intended endpoint
each Application → one non-overlapping destination
~~~

## 5. Prerequisites before deployment

For each target, prepare independently:

| Area | Check |
|---|---|
| Registration | Name/server right; credential unexpired with a rotation path |
| Network | Argo CD Pods reach API endpoint; private routes/proxies right |
| TLS | Valid CA and hostname |
| Permissions | Read state and create/update/delete required app kinds in namespace |
| Namespace | `fleet-demo` exists with matching quota and policies |
| API | Kinds/API versions in rendered output are supported |
| Runtime | Images pullable; registry credentials and admission aligned |
| Project | Permits right repo, server/namespace, and kinds |
| Capacity | Cluster has resources for rollout and required replicas |

Do not assume two clusters' credentials have identical permissions just because both use a service account named `argocd-manager`. Nor should you assume a chart rendering on `west` will pass admission on `east`.

In the lab below, the namespace is pre-created by the platform to avoid granting Namespace creation permissions to the deployment identity. If `CreateNamespace=true` is used elsewhere, corresponding cluster-scoped permissions must be granted and verified; `destination.namespace` does not grant those permissions by itself.

## 6. Lab: preparing the shared application source

The lab uses:

- One Argo CD instance with the ApplicationSet controller.
- Two truly independent clusters, registered as `west` and `east`.
- The `fleet-demo` namespace already bootstrapped on each target.
- One test Git repository readable by Argo CD.
- Manual sync, without autosync enabled yet.
- ApplicationSet `create-update` policy confirmed effective.

If the controller does not allow per-ApplicationSet policy overrides, the per-set manifest alone does not dictate the effective policy. Administrators must prepare the lab environment per actual controller configuration. Do not alter a shared policy solely for an unassessed lab.

### 6.1. Repository structure

~~~text
apps/
└── fleet-demo/
    └── base/
        ├── kustomization.yaml
        ├── deployment.yaml
        └── service.yaml
~~~

`kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
configMapGenerator:
  - name: fleet-demo-page
    literals:
      - 'index.html=<h1>fleet-demo release one</h1>'
~~~

`deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fleet-demo
  labels:
    app.kubernetes.io/name: fleet-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: fleet-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: fleet-demo
    spec:
      containers:
        - name: web
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          volumeMounts:
            - name: page
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: page
          configMap:
            name: fleet-demo-page
~~~

`service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: fleet-demo
  labels:
    app.kubernetes.io/name: fleet-demo
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: fleet-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The image is an example for the lab. Before syncing, choose an approved image/tag or digest pullable from both clusters; if admission requires non-root or other policies, prepare an image and manifest meeting those policies. When exact artifact reproducibility is needed, pin a digest rather than relying on a mutable tag.

Kustomize renames the generated ConfigMap with a hash suffix and rewrites the matching reference in the Deployment. Changing the page content changes the reference in the Pod template, providing an observable rollout. Inspect the output:

~~~bash
kubectl kustomize apps/fleet-demo/base
~~~

Commit the source and record the actual SHA:

~~~bash
git rev-parse HEAD
~~~

Use that SHA for the ApplicationSet's `targetRevision`. The placeholder `<APP_COMMIT_SHA>` in the next example must be replaced before applying. Pinning a Git commit stabilizes Git content; external artifacts such as image tags still have their own lifecycle.

## 7. Preparing registration metadata and AppProject

### 7.1. Inventorying registrations without printing credentials

In Bash, use the management cluster context:

~~~bash
management_context=argocd-lab

kubectl --context="$management_context" -n argocd get secrets \
  -l argocd.argoproj.io/secret-type=cluster -o json |
  jq '.items[] | {
    secret: .metadata.name,
    cluster: (.data.name | @base64d),
    server: (.data.server | @base64d),
    labels: .metadata.labels
  }'
~~~

The command selects names, endpoints, and labels; it does not dump `config` containing credentials. Identify the exact west/east Secrets before adding labels.

The example below assumes two Secrets named `cluster-west` and `cluster-east`; replace with actual names:

~~~bash
kubectl --context="$management_context" -n argocd label secret cluster-west \
  fleet.example.com/name=fleet-demo-lab \
  fleet.example.com/enabled=true \
  fleet.example.com/id=west \
  fleet.example.com/environment=lab \
  fleet.example.com/rollout-ring=canary --overwrite

kubectl --context="$management_context" -n argocd label secret cluster-east \
  fleet.example.com/name=fleet-demo-lab \
  fleet.example.com/enabled=true \
  fleet.example.com/id=east \
  fleet.example.com/environment=lab \
  fleet.example.com/rollout-ring=stable --overwrite
~~~

If a controller or Git already manages Secret metadata, update that source per the lab workflow so changes are not reconciled back. Do not create new Secrets merely to add labels to an existing registration.

### 7.2. AppProject scoped to the two targets

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: fleet-demo-lab
  namespace: argocd
spec:
  description: Same application on two lab clusters
  sourceRepos:
    - https://github.com/example/fleet-demo-config.git
  destinations:
    - server: https://api.west.example.com:6443
      namespace: fleet-demo
    - server: https://api.east.example.com:6443
      namespace: fleet-demo
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
~~~

Replace repo and endpoints with actual registration values. Do not accidentally put west's API URL for east because display names look similar.

A fixed project in the template ensures permission scope does not depend on labels provided by cluster inventory. Project policy is the Argo CD layer; the target principal still needs matching Kubernetes permissions. If using project-scoped registrations or features that extend effective destinations, inspect the full active policy rather than just a single project manifest.

## 8. ApplicationSet deploying the same source to two clusters

Save the manifest with placeholders replaced as `fleet-demo-appset.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: fleet-demo
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - clusters:
        selector:
          matchLabels:
            argocd.argoproj.io/secret-type: cluster
            fleet.example.com/name: fleet-demo-lab
            fleet.example.com/enabled: "true"
          matchExpressions:
            - key: fleet.example.com/id
              operator: In
              values: ["west", "east"]
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'fleet-demo-{{ index .metadata.labels "fleet.example.com/id" }}'
      labels:
        fleet.example.com/application: fleet-demo
        fleet.example.com/cluster-id: '{{ index .metadata.labels "fleet.example.com/id" }}'
        fleet.example.com/rollout-ring: '{{ index .metadata.labels "fleet.example.com/rollout-ring" }}'
    spec:
      project: fleet-demo-lab
      source:
        repoURL: https://github.com/example/fleet-demo-config.git
        targetRevision: "<APP_COMMIT_SHA>"
        path: apps/fleet-demo/base
      destination:
        server: '{{.server}}'
        namespace: fleet-demo
~~~

Lab design decisions:

- **Same repo/path/SHA:** identical Git input for both Applications.
- **Server from registration:** uses the selected cluster's endpoint.
- **Fixed namespace:** prevents inventory from shifting namespaces out of scope.
- **Fixed project:** prevents arbitrary labels from picking a project.
- **Name by ID:** each Application gets a distinct identity.
- **No automated sync:** deliberate rollout ordering.
- **`create-update`:** preserves Applications if membership shrinks, assuming that policy is active.
- **`preserveResourcesOnDeletion`:** selects resource-preservation behavior via ApplicationSet finalizer mechanics; must be verified on live state.

Labels in `template.metadata` live on the **Application**. They are not automatically copied to all workload resources. Workload labels are defined in the source or rendering tool.

`preserveResourcesOnDeletion` is not a mechanism preventing Application deletion. It relates to the resources finalizer and preserving resources when an Application is deleted. Likewise, `create-update` does not stop spec updates or stop autosync on existing Applications. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/), [Application deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

### 8.1. Preview before applying

~~~bash
argocd appset generate fleet-demo-appset.yaml -o yaml
~~~

Expected output is exactly two Applications:

~~~text
fleet-demo-west → right west API / fleet-demo
fleet-demo-east → right east API / fleet-demo
~~~

Inspect all sources, projects, destinations, and labels. Do not merely count two names. If the count differs from expected, stop applying and investigate selectors/registrations.

Preview still depends on the Argo CD server, API permissions, and registration data at execution time. A successful preview does not lock metadata against changes right afterward.

Apply the prepared AppProject and ApplicationSet:

~~~bash
kubectl --context="$management_context" apply -f fleet-demo-project.yaml
kubectl --context="$management_context" apply -f fleet-demo-appset.yaml
~~~

### 8.2. Verifying generated Applications

~~~bash
kubectl --context="$management_context" -n argocd get applications \
  -l fleet.example.com/application=fleet-demo \
  -o json |
  jq '.items[] | {
    name: .metadata.name,
    uid: .metadata.uid,
    owners: .metadata.ownerReferences,
    project: .spec.project,
    source: .spec.source,
    destination: .spec.destination,
    sync: .status.sync.status,
    health: .status.health.status
  }'
~~~

Compare the owner UID against the UID of ApplicationSet `fleet-demo`. Labels help querying, but do not replace ownership evidence.

Before syncing, Applications may show `OutOfSync` because workloads do not yet exist; this does not mean ApplicationSet failed to generate Applications. Check separately:

~~~bash
kubectl --context="$management_context" -n argocd \
  get applicationset fleet-demo -o json |
  jq '.status.conditions // []'
~~~

A successful condition on the parent does not prove Pods are Ready on both clusters.

## 9. Syncing the canary first, then the remaining cluster

Start with `west`:

~~~bash
argocd app get fleet-demo-west
argocd app diff fleet-demo-west
argocd app sync fleet-demo-west
argocd app wait fleet-demo-west --sync --health --timeout 180
~~~

`app diff` can use exit codes to signal differences; read stdout and stderr rather than mistaking every non-zero code for a credential error.

Verify the target independently using the confirmed `west` context:

~~~bash
kubectl --context=target-west -n fleet-demo \
  rollout status deployment/fleet-demo --timeout=180s

kubectl --context=target-west -n fleet-demo \
  get deployment,pods,service,configmap
~~~

You can check HTTP via port-forward in a separate terminal:

~~~bash
kubectl --context=target-west -n fleet-demo \
  port-forward service/fleet-demo 18080:80
~~~

From another terminal, call `http://127.0.0.1:18080` and verify `release one`, then stop port-forward. In environments with monitoring or service tests, use proper checks instead of relying solely on Pod Ready.

Once `west` meets requirements:

~~~bash
argocd app get fleet-demo-east
argocd app diff fleet-demo-east
argocd app sync fleet-demo-east
argocd app wait fleet-demo-east --sync --health --timeout 180
~~~

Repeat checks on `target-east`. Use a different local port if the previous port-forward is still running.

Record evidence:

| Cluster | Application | Actual Git SHA | Sync | Health | Service check |
|---|---|---|---|---|---|
| west | fleet-demo-west | Selected SHA | Synced | Healthy | Expected content |
| east | fleet-demo-east | Same SHA | Synced | Healthy | Expected content |

Source status can be inspected with:

~~~bash
argocd app get fleet-demo-west -o json
argocd app get fleet-demo-east -o json
~~~

For the lab's single-source Applications, compare `spec.source.targetRevision` and `status.sync.revision` after sync. A changed desired source does not prove runtime is already on that revision.

If `east` fails, `west` does not automatically roll back just because both share one ApplicationSet. Determine whether the failure is a release-wide bug or a target-specific error before deciding to continue, pause, or recover.

## 10. Releasing a new version without blindly updating the entire fleet

### 10.1. Pinning a new revision

In the Git source, change the page content:

~~~yaml
configMapGenerator:
  - name: fleet-demo-page
    literals:
      - 'index.html=<h1>fleet-demo release two</h1>'
~~~

Commit, record the new SHA, and re-render to see the ConfigMap name/reference change. Then update `template.spec.source.targetRevision` on the ApplicationSet to the new SHA via the source managing its manifest.

If the ApplicationSet and application live in the same repository, do not try to write a commit referencing its own SHA. You can publish the application commit first and then commit the pin update in the deployment config, or use a separate config repository.

The ApplicationSet can update the desired source of both Applications. Because the lab has no autosync, this does not automatically synchronize workloads in both places. Verify both Applications still point to the right destinations, then release sequentially:

~~~bash
argocd app diff fleet-demo-west
argocd app sync fleet-demo-west --prune
argocd app wait fleet-demo-west --sync --health --timeout 180
~~~

Review the diff before pruning so only stale application resources—such as the old hashed ConfigMap—are deleted. Check `west` HTTP shows `release two`; verify `east` stays on the previous version until synced.

After canary verification and the planned soak period:

~~~bash
argocd app diff fleet-demo-east
argocd app sync fleet-demo-east --prune
argocd app wait fleet-demo-east --sync --health --timeout 180
~~~

### 10.2. Same desired revision does not mean simultaneous runtime update

During a valid rollout window:

~~~text
Desired:
  west = SHA2
  east = SHA2

Runtime:
  west = SHA2, verified
  east = SHA1, awaiting sync decision
~~~

Dashboards should reflect this as an intentional transition state. A single cell saying "fleet is on SHA2" derived from the template will be inaccurate.

If different groups must hold different desired revisions over longer periods, use an explicit promotion model such as non-overlapping generator branches with separate `values.revision` entries. Even "the same application" can intentionally run different controlled releases; record this as deliberate rather than calling everything uniform.

### 10.3. Do not use sync waves as a cross-cluster orchestrator

Sync waves order resources within a single Application. Putting waves on resources in `west` and `east` does not create a cross-cluster queue in a two-independent-Application model.

To automate rollouts across cluster groups:

- A pipeline can orchestrate Applications and retain evidence.
- ApplicationSet Progressive Syncs / RollingSync can be evaluated if your version and feature flags support it.
- Define gates using health, metrics, and business checks.

Progressive Syncs documentation describes grouping Applications by labels and controlling update pacing. The feature must be explicitly enabled per release; RollingSync has specific interactions with autosync. Do not add a `strategy` block into production and assume behavior matches a manual lab. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/), [Sync waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

## 11. Same application with different per-environment configurations

What stays common may be the application artifact, while replicas, domains, storage, or resource requests vary by environment.

### 11.1. Kustomize overlays

Example source layout extension:

~~~text
apps/fleet-demo/
├── base/
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
~~~

`prod/kustomization.yaml` overlay:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
replicas:
  - name: fleet-demo
    count: 3
~~~

After adding a label contract restricting `environment` to `dev` or `prod`, you can select the path:

~~~yaml
source:
  repoURL: https://github.com/example/fleet-demo-config.git
  targetRevision: "<APP_COMMIT_SHA>"
  path: 'apps/fleet-demo/overlays/{{ index .metadata.labels "fleet.example.com/environment" }}'
~~~

At the same time, add an environment allowlist selector and preview the entire set. Do not apply this snippet to a lab using `environment=lab` without a matching overlay.

Changing the `environment` label can alter rendering and replica count even when the Git SHA stays constant. Therefore, labels driving overlay selection are high-impact deployment inputs requiring audit and review.

Do not assume `destination.namespace` overrides every `metadata.namespace` rendered by the source. Inspect manifests to avoid overlays hardcoding an unintended namespace.

### 11.2. Helm values

With a chart in Git, you can keep a shared chart/revision and select per-environment values:

~~~yaml
source:
  repoURL: https://github.com/example/fleet-demo-config.git
  targetRevision: "<APP_COMMIT_SHA>"
  path: charts/fleet-demo
  helm:
    valueFiles:
      - values-common.yaml
      - 'values-{{ index .metadata.labels "fleet.example.com/environment" }}.yaml'
~~~

Files must exist at the exact paths per configuration source semantics. When using an external values repository, manage the revision of the values source as well; "same chart version" does not prove all inputs match.

Do not put real secrets into cluster labels or public Helm values to differentiate environments. Use an appropriate secret management mechanism on each target.

### 11.3. Using Cluster generator values

You can attach string `values` to generators for template use:

~~~yaml
generators:
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/environment: dev
      values:
        revision: "<DEV_COMMIT_SHA>"
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/environment: prod
      values:
        revision: "<PROD_COMMIT_SHA>"
template:
  spec:
    source:
      targetRevision: '{{.values.revision}}'
~~~

This is an illustrative snippet; combine it with full fleet, ID, and project constraints in a real config. Selectors must avoid overlap producing the same Application name. Generator values appear under the `values.` prefix, not directly as `revision`.

Do not use multiple generators as an implicit fallback mechanism. If two generators match the same cluster with the same naming formula, resolve duplicate errors or design disjoint sets; do not assume "last branch wins".

## 12. Adding, pausing, and removing clusters from a fleet

### 12.1. Onboarding a new cluster

A workflow can follow:

1. Register the cluster with verified credentials and scope.
2. Bootstrap namespaces, quotas, policies, and dependencies.
3. Attach stable ID, environment, and rollout ring.
4. Keep membership disabled while checking readiness.
5. Review selector/allowlist changes per the fleet model.
6. Preview generated Applications and destinations.
7. Enable membership through the approved flow.
8. Sync canary and collect target evidence.

In the lab, cluster ID `north` only deploys once added to the allowlist in addition to labeling. Expected Application count grows from two to three. Verify the new name does not collide and existing names do not change.

ApplicationSet does not replace target bootstrapping. If a new cluster lacks required CRDs or namespaces, generating the Application is not enough for the workload to run.

### 12.2. Pausing rollouts

Switching `enabled=false` removes the cluster from the generation set, but is not a pause mechanism for existing Applications.

If `create-update` is in effect, the old Application remains and keeps its existing spec. If it has autosync, it can still reconcile workloads from its own source. If policy permits deletion, dropping membership can delete the Application.

To pause an incident-affected cluster, choose appropriate controls over source/revision, auto-sync, operations, or rollout groups, then verify live state. Record the time limit and return-to-service plan.

### 12.3. Controlled offboarding

Do not delete the cluster Secret first. Losing credentials or registration while resources still need cleanup can cause deletion/finalizers to fail.

The sequence must fit the system:

~~~text
Identify workloads/traffic/data to migrate
    → stop issuing new changes and hold appropriate policies
    → remove cluster from generation set via reviewed change
    → handle Application/resources per keep or delete decision
    → verify cleanup while connectivity and permissions remain
    → remove registration and revoke credentials
~~~

With `create-update`, you can keep the Application for investigation while noting it is no longer updated by the current generation set. With `preserveResourcesOnDeletion: true`, deleting the Application can leave workloads behind. Inventory those resources before declaring offboarding complete.

Deleting an Application while the cluster still matches the selector can cause the controller to recreate it. Conversely, removing the selector when policy permits deletion can trigger immediate cleanup. Control the ordering and effective policy.

## 13. Investigating when only some clusters succeed

| Symptom | What to check |
|---|---|
| No Application for `east` | Registration, labels on right Secret, selector, local cluster semantics, duplicate names |
| Two Applications but same server | Inventory/registration endpoints and template destination |
| Parent reports template error | Missing key, Go Template syntax, naming formula, label value |
| Application rejected by project | Effective repo, server, namespace, and resource whitelist |
| Sync Forbidden on one cluster | Target principal, RBAC/cloud authorization, and admission |
| Deployment not Ready | Image pull, quota, scheduling, probes, policies, runtime |
| Same SHA yet different output | Helm/Kustomize versions/options, values, cluster API, live mutation |
| `east` unchanged after new Git commit | Pin SHA not updated, manual sync, desired vs. runtime gap |
| Label removed and Application vanished | Policy allows deletion; inspect finalizers and resources immediately |
| Label removed yet Application stays and syncs | Policy retains Application; autosync runs independently |
| One cluster unobservable | Network, credential expiry, discovery/cache permissions |

Follow a clear diagnostic chain:

~~~text
Is the cluster in the selected set?
    ↓
Was the Application generated with the right name and destination?
    ↓
Does the source render and does the project permit it?
    ↓
Did the sync operation succeed?
    ↓
Is the workload Healthy and serving properly?
~~~

Do not alter fleet-wide templates just because one target has a quota or registry credential failure. Equally, do not assume a failure on one cluster is always isolated: a deprecated API or unsupported image architecture can foreshadow failures on remaining clusters.

## 14. Drift, rollback, and fleet accuracy

### Drift

Drift on `west` does not automatically mean `east` has drifted. Each Application compares desired state against its own live target. Record the exact cluster, Application, resource, and changed fields.

With self-heal enabled, manual changes may be reverted to Git. For a hotfix, use a controlled flow and update the corresponding source; patching a generated Application can be overwritten by the ApplicationSet.

### Rollback

With GitOps, a common recovery path is updating the pin or reverting the source to a known good revision and syncing targets as planned. Do not only roll back runtime on one cluster while the template still demands the broken revision and automation can re-apply it.

Before rolling back, verify:

- Did the release alter schemas/data?
- Which clusters already received the new revision?
- Which clusters only changed desired state without syncing yet?
- Does impact require stopping traffic or running reverse migrations?
- What automation could keep rolling out during recovery?

Rolling back one cluster successfully does not prove cross-region data is consistent. ApplicationSet manages deployment configuration; it does not provide multi-cluster database rollback transactions.

### Reporting accurate state

For each target, report at least:

~~~text
cluster ID / expected API endpoint
Application / owner ApplicationSet
desired Git revision
revision recorded after sync
latest sync status / health / operation
service verification
exceptions and remaining actions
~~~

When per-cluster overlays or values exist, include the input configuration identifier. Using the same image artifact does not mean every runtime configuration matches.

## 15. Lab completion criteria

The lab is complete when the learner has evidence that:

1. Exactly two independent registrations are selected with no unintended targets.
2. Two Applications have stable names, right owners, projects, and destinations.
3. Both use the chosen input Git SHA.
4. `west` is synced and verified before `east`.
5. Both targets run the application and return expected content.
6. The new release is promoted with verification; desired and runtime are not conflated in reporting.
7. Membership removal and cleanup behavior are explained via policy/finalizers.
8. Credentials, namespaces, and target permissions remain separate from application source.
9. No duplicate Applications overlap management of the same resources unintentionally.
10. All lab resources requiring cleanup are inventoried per cluster before disconnecting.

To clean up the lab, decide whether to keep or delete workloads first, execute while target connections remain active, wait for operations to finish, and only then remove the dedicated AppProject/registrations if no consumers remain. Do not bulk-delete Argo CD namespaces or cluster Secrets solely because they share a prefix.

## 16. Self-check questions

1. Why does the same Git commit not guarantee two clusters roll out simultaneously or both succeed?
2. Are Node labels used by the Cluster generator in the same way as labels on a registration Secret?
3. Why can changing a cluster ID trigger an Application deletion and creation?
4. Under what condition can the local cluster be selected by a selector meant only for remote clusters?
5. Why is inspecting server/namespace necessary rather than only counting generated Applications?
6. Why is `create-update` not a mechanism for pausing autosync?
7. When is Matrix needed, and why does deploying one application across many clusters not automatically require it?
8. How do sync waves inside one Application differ from orchestrating rollouts across clusters?
9. Why should target credentials not be removed before cleanup?
10. What extra information must be reported when clusters share an artifact but use different overlays?

## References

- [Cluster Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/): registration parameters, selectors, and local cluster.
- [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/): accessing metadata and field-level template constraints.
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): Application create/update/delete policies.
- [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/): owner references, finalizers, and preserving resources.
- [Kustomize with Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/): Kustomize source and render options.
- [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/): option to orchestrate Applications by group once evaluated.
- [Sync phases and waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/): resource ordering within one Application.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): Deployment rollout and status on each cluster.