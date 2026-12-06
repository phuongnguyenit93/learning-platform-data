# Organizing Development, Staging, and Production Configurations

Three environments typically run the same product but differ in purpose, data, permissions, and rate of change. A GitOps configuration must clearly express which parts are shared, which parts intentionally differ, and which version is permitted to run in each place. Copying three sets of manifests and editing them manually over time makes consistency hard to maintain; letting every environment share a single source without boundaries makes misdeployment easy.

This lesson organizes configurations using a Kustomize base and three overlays, maps each environment to its own Application and destination, and then practices selecting revisions independently. By the end of this lesson, you will be able to read a configuration and determine which environment it belongs to, which source it comes from, who controls it, and where changes will be applied.

## 1. Define the purpose before creating directories

| Environment | Primary Purpose | Typical Configuration Characteristics | Typical Acceptance Criteria |
| --- | --- | --- | --- |
| Development | Fast feedback for early development/integration | Test data, verbose logs, sandbox dependencies, frequent changes allowed | Basic build/integration works, configuration is valid |
| Staging | Verify release candidates under representative conditions | Structure close to production for the characteristics being tested, separate credentials/data | Business flows, migrations, compatibility, and rollout meet the plan |
| Production | Serve real users/systems | Official permissions, data, domains, and operational policies | Service readiness, observability, approval, and recovery criteria |

This table is a design framework, not a rule requiring development to lack safeguards or staging to match production in every dimension. Staging needs to resemble production in the characteristics that are meaningful for the verification tests. If staging uses a different database engine or ingress mechanism than production, test results must be interpreted within those limits.

The name `staging` does not by itself guarantee that a version has been verified. A process must explicitly state which checks take place here, what data they use, and what evidence authorizes promotion.

## 2. Separate three types of decisions

### 2.1. Shared application structure

Examples: Deployments/Services belonging to the service, container names, internal ports, ConfigMap structure, and valid defaults. This is the part suited for a base or a versioned chart.

You must understand the blast radius when editing shared parts. If all three Applications track the same branch, a change in the base can change the desired state of all three even though only a single base directory was edited.

### 2.2. Inherent environment differences

Examples: hostnames, dependency endpoints, namespace/cluster, log level, secret references, observability, and certain capacity limits. These values follow the environment and must not be copied verbatim from development to production during promotion.

A different timeout between staging and production can be valid if there is a reason and an owner. However, unexplained differences make verification harder to trust. You should maintain a comparison table and rationale for important values.

### 2.3. Release version selection

Examples: manifest Git SHA, image digest, Helm chart version, and values revision. Development may be on a new version, staging on a candidate under test, and production still on the previous stable version.

Promotion typically updates the version selection at the target environment. It does not mean replacing production with the entire development directory, including endpoints and credentials.

This can be expressed as:

```text
Environment desired state
  = structure selected at a revision
  + environment-specific configuration
  + permitted destination and policies
```

## 3. Decide where configs live and where workloads run

### 3.1. Directories, repositories, and clusters are different boundaries

| Choice | What it solves | What it does not automatically solve |
| --- | --- | --- |
| Three overlay directories | Expresses configuration differences for easy comparison | Per-environment write permissions in Git |
| Separate production repository | Can establish separate permissions, review, and credential boundaries | Application/runtime safety if cluster permissions remain too broad |
| Separate namespaces | Isolates namespaced resource names and supports permission/policy scoping | Complete network, resource, or trust isolation |
| Separate clusters | Isolates the control plane and cluster operational scope by design | Protection against all failures if Git/credentials/automation still have broad permissions |
| Separate Applications/AppProjects | Separates desired state, operations, and Argo CD policies | Replacing Git permissions or rendered output validation |

Splitting environments by namespace within a single cluster may be suitable for labs or certain needs. When stronger isolation is needed, evaluate separate clusters along with access permissions and real operational costs. Namespaces must be paired with mechanisms such as appropriate RBAC, quotas, and network policies; see [Kubernetes Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

### 3.2. One branch with three directories is an observable model

```text
app-config/
├── apps/demo/base/
├── apps/demo/overlays/development/
├── apps/demo/overlays/staging/
├── apps/demo/overlays/production/
└── control/
```

This model lets you review differences between environments within a single configuration tree. If you use per-environment branches, you must manage merges, cherry-picks, and conflicts so that you do not accidentally carry over endpoints or values from another environment into production.

Per-environment branches are not inherently wrong, but there should be a concrete reason and a clear change-transfer process. Do not treat a branch named `prod` as a substitute for mandatory reviews and credential boundaries.

If teams have different trust domains or permissions, you can keep the shared base/chart and the production values/overlay in separate repositories. In that case, you must manage the revisions of the related sources so unpinned dependencies do not alter old render results.

## 4. Categorize configurations to prevent accidental inheritance

| Configuration Category | Reference Placement | Examples |
| --- | --- | --- |
| Shared Kubernetes structure | Base/chart | Workload names, Services, configuration format |
| Non-sensitive environment values | Per-environment overlay/values | Log level, hostname, sandbox endpoints |
| Release selection | Promotion configuration or per-Application pin | Git SHA, image digest, chart version |
| Credentials/secret values | Approved secret management system | DB password, API token |
| Argo CD destination/permissions | Protected control configuration | Cluster server, namespace, AppProject |
| Values managed by other controllers | Appropriate field ownership design | Certain fields controlled by an autoscaler/operator |

Avoid putting production endpoints as defaults in the base and expecting every development overlay to always remember to override them. For values required per environment, use explicit checks so missing or wrong outputs are caught before deployment.

ConfigMaps are only for non-sensitive data. A private repository and base64-encoded Secret values do not replace a secrets management mechanism. You can store references to secrets provisioned at the destination according to the platform solution; see [Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

## 5. Application model for three environments

```mermaid
flowchart LR
    B[Application Base] --> D[Development Overlay]
    B --> S[Staging Overlay]
    B --> P[Production Overlay]
    D --> AD[Development Application]
    S --> AS[Staging Application]
    P --> AP[Production Application]
    AD --> ND[Development Destination]
    AS --> NS[Staging Destination]
    AP --> NP[Production Destination]
```

Each Application has a clearly declared source path, revision, project, and destination. Namespaces can use the same resource names inside, because resource identity also includes namespace and cluster.

Do not use a single Application and switch its destination back and forth between the development and production namespaces as a promotion method. The destination is where the app manages resources; changing it also raises questions about resources at the old target. Keep each environment's Application stable and change the selected revision or configuration instead.

You can generate three Applications using an ApplicationSet from a governed list. However, an `environment` name in a generator does not automatically enforce policy; the template must still produce the right project, source path, server, and namespace.

## 6. Lab: Kustomize base and three overlays

### 6.1. Scope and prerequisites

The lab deploys one ConfigMap for each environment into three namespaces of the same test cluster. The name `production` in the lab is strictly a learning label; this lesson does not touch real production. There are no Pods or real API connections, so the lab only verifies Git/Kubernetes configuration, not application readiness.

| Component | Illustrative Value |
| --- | --- |
| Configuration repository | `https://git.example.com/platform/environment-demo.git` |
| Kubernetes context | `gitops-lab` |
| Argo CD namespace | `argocd` |
| Argo CD CLI context | `lab-control` |
| Development namespace | `env-demo-development` |
| Staging namespace | `env-demo-staging` |
| Production namespace | `env-demo-production` |

You need a working Argo CD instance, a readable repository, Git/kubectl/argocd tools, and permissions to seed AppProjects/Applications in the lab. Replace the URL/context with real values and make sure the names do not already belong to another application.

Source structure:

```text
environment-demo/
├── apps/demo/
│   ├── base/
│   │   ├── kustomization.yaml
│   │   └── configmap.yaml
│   └── overlays/
│       ├── development/
│       │   ├── kustomization.yaml
│       │   └── environment-patch.yaml
│       ├── staging/
│       │   ├── kustomization.yaml
│       │   └── environment-patch.yaml
│       └── production/
│           ├── kustomization.yaml
│           └── environment-patch.yaml
└── control/
    ├── projects.yaml
    ├── development-app.yaml
    ├── staging-app.yaml
    └── production-app.yaml
```

Kustomize supports a shared base and overlays that reference the base for customization. The example uses the `patches` field; see [Bases and Overlays](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/#bases-and-overlays).

### 6.2. A base without real environment identity

`apps/demo/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`apps/demo/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
  labels:
    learning.example.com/lab: environment-configuration
data:
  release: v1
  environment: unset
  logLevel: info
  apiEndpoint: https://replace-me.invalid
  requestTimeout: "5s"
  experimentalFeature: "false"
```

The values `unset`/`replace-me.invalid` are sentinel markers indicating values that must be replaced and checked by overlays. They are not an automatic validation mechanism. Do not point an Application directly at this base for deployment.

`release` is illustrative data representing a version in this lesson. For real workloads, you must select a real artifact such as an image digest or chart version; changing this string in a ConfigMap does not automatically build or replace an image.

### 6.3. Development

`apps/demo/overlays/development/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/demo/overlays/development/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  environment: development
  logLevel: debug
  apiEndpoint: https://api.development.example.test
  requestTimeout: "3s"
  experimentalFeature: "true"
```

### 6.4. Staging

`apps/demo/overlays/staging/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/demo/overlays/staging/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  environment: staging
  logLevel: info
  apiEndpoint: https://api.staging.example.test
  requestTimeout: "5s"
  experimentalFeature: "false"
```

Staging keeps its structure and certain choices similar to production to verify official conditions, while keeping its endpoint separate. If a feature toggle is enabled in development but disabled in production, you must explicitly state the scope of features tested in staging. Do not treat a test run with the toggle off as evidence of behavior when it is on.

### 6.5. Production

`apps/demo/overlays/production/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/demo/overlays/production/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  environment: production
  logLevel: info
  apiEndpoint: https://api.production.example.test
  requestTimeout: "5s"
  experimentalFeature: "false"
```

The `example.test` hostnames are sample data only; the lab does not connect to these endpoints. ConfigMap data values are always strings, so boolean/timeout values are explicitly represented as strings.

### 6.6. Render all three before committing

From the repository root directory:

```powershell
kubectl kustomize apps/demo/overlays/development
kubectl kustomize apps/demo/overlays/staging
kubectl kustomize apps/demo/overlays/production
```

Compare the outputs:

| Key | Development | Staging | Production |
| --- | --- | --- | --- |
| `release` | v1 | v1 | v1 |
| `environment` | development | staging | production |
| `logLevel` | debug | info | info |
| `apiEndpoint` | Development endpoint | Staging endpoint | Production endpoint |
| `requestTimeout` | 3s | 5s | 5s |
| `experimentalFeature` | true | false | false |

Each output has exactly one `demo-settings` ConfigMap, no remaining sentinel values, and no Secret/Namespace/Application objects. Two environments with the same value can still declare it explicitly in each overlay if you want reviewers to see each environment's decision; avoid adding hard-to-follow inheritance layers just to save a few lines.

Commit, review, and push the complete base and overlays. Retrieve the full merged SHA on the remote, referred to as `C1`:

```powershell
git fetch origin
git rev-parse origin/main
```

The control files created next can reference SHA `C1`. All three Applications initially select the same snapshot while rendering different overlays.

## 7. Create projects and Applications with explicit mappings

### 7.1. Projects for each lab namespace

Create `control/projects.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: env-demo-development
  namespace: argocd
spec:
  description: Cau hinh development cua lab
  sourceRepos:
    - https://git.example.com/platform/environment-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: env-demo-development
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: env-demo-staging
  namespace: argocd
spec:
  description: Cau hinh staging cua lab
  sourceRepos:
    - https://git.example.com/platform/environment-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: env-demo-staging
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: env-demo-production
  namespace: argocd
spec:
  description: Cau hinh production gia lap cua lab
  sourceRepos:
    - https://git.example.com/platform/environment-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: env-demo-production
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace the three URLs with the real repository. AppProject supports restricting sources, destinations, and resource kinds; see [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

The lab projects do not allow creating Namespaces, Secrets, Deployments, or cluster-scoped resources. For real workloads, grant only the exact additional kinds needed after review; do not open up everything just to bypass a permission error.

Three projects do not automatically create per-directory Git permissions. Anyone permitted to edit Application or project manifests can also affect environment mapping. The control section must belong to a protected governance flow, while app/project operational permissions are granted per organizational policy.

### 7.2. Development Application

`control/development-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: env-demo-development
  namespace: argocd
  labels:
    learning.example.com/lab: environment-configuration
    learning.example.com/environment: development
spec:
  project: env-demo-development
  source:
    repoURL: https://git.example.com/platform/environment-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/demo/overlays/development
  destination:
    server: https://kubernetes.default.svc
    namespace: env-demo-development
  syncPolicy: {}
```

### 7.3. Staging Application

`control/staging-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: env-demo-staging
  namespace: argocd
  labels:
    learning.example.com/lab: environment-configuration
    learning.example.com/environment: staging
spec:
  project: env-demo-staging
  source:
    repoURL: https://git.example.com/platform/environment-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/demo/overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: env-demo-staging
  syncPolicy: {}
```

### 7.4. Lab production Application

`control/production-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: env-demo-production
  namespace: argocd
  labels:
    learning.example.com/lab: environment-configuration
    learning.example.com/environment: production
spec:
  project: env-demo-production
  source:
    repoURL: https://git.example.com/platform/environment-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/demo/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: env-demo-production
  syncPolicy: {}
```

Replace the URL and all three placeholders with the real pushed SHA `C1`. Do not add `source.directory` because the paths contain Kustomize; Argo CD detects `kustomization.yaml`. See [Kustomize in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

`metadata.namespace: argocd` is where the Application object is stored. `spec.destination.namespace` is where the ConfigMap is deployed. Do not confuse these two namespaces when copying manifests between environments.

`syncPolicy: {}` does not enable automated sync. This lesson uses manual sync to observe ordering; this is not a rule that real production must always be manual. You can use auto-sync with reviews, Git policies, and appropriate release conditions once the design meets requirements.

## 8. Bootstrap and pre-sync checks

### 8.1. Prepare namespaces

Check the context and lab names:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab -n argocd get applications.argoproj.io
```

Only create the namespaces after confirming this is a dedicated test scope:

```powershell
kubectl --context gitops-lab create namespace env-demo-development
kubectl --context gitops-lab create namespace env-demo-staging
kubectl --context gitops-lab create namespace env-demo-production
```

If they already exist, check ownership and contents before reusing them. Do not delete a namespace just to make a create command succeed.

Commit and review the control files according to your governance process. From the repository directory, for a standalone lab:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/projects.yaml
kubectl --context gitops-lab -n argocd apply -f control/development-app.yaml
kubectl --context gitops-lab -n argocd apply -f control/staging-app.yaml
kubectl --context gitops-lab -n argocd apply -f control/production-app.yaml
```

If Applications/AppProjects are already owned by App of Apps or another tool, place the configuration into that source and deploy through the corresponding flow. Do not create two sources reconciling the same resource.

For private repositories, configure read access separately through platform mechanisms; do not place Git credentials into the base or overlays. `kubectl --context` selects the Kubernetes context, while `argocd --argocd-context` selects the Argo CD CLI connection.

### 8.2. Inspect live mappings

Example of reading the development Application:

```powershell
$dev = kubectl --context gitops-lab -n argocd get application env-demo-development -o json | ConvertFrom-Json
[pscustomobject]@{
  Project = $dev.spec.project
  Repository = $dev.spec.source.repoURL
  Revision = $dev.spec.source.targetRevision
  Path = $dev.spec.source.path
  Server = $dev.spec.destination.server
  Namespace = $dev.spec.destination.namespace
}
```

Repeat for staging and production. Verify against:

| Application | Project | Source path | Destination namespace |
| --- | --- | --- | --- |
| `env-demo-development` | `env-demo-development` | `apps/demo/overlays/development` | `env-demo-development` |
| `env-demo-staging` | `env-demo-staging` | `apps/demo/overlays/staging` | `env-demo-staging` |
| `env-demo-production` | `env-demo-production` | `apps/demo/overlays/production` | `env-demo-production` |

All three use SHA `C1` and the lab cluster server. No app points to the base or the repository root.

### 8.3. Inspect manifests and diffs per environment

```powershell
argocd app get env-demo-development --refresh --argocd-context lab-control
argocd app manifests env-demo-development --argocd-context lab-control
argocd app diff env-demo-development --argocd-context lab-control
argocd app get env-demo-staging --refresh --argocd-context lab-control
argocd app manifests env-demo-staging --argocd-context lab-control
argocd app diff env-demo-staging --argocd-context lab-control
argocd app get env-demo-production --refresh --argocd-context lab-control
argocd app manifests env-demo-production --argocd-context lab-control
argocd app diff env-demo-production --argocd-context lab-control
```

Each manifest output contains only the `demo-settings` ConfigMap with the right environment data. In a fresh lab, the diff must only create the ConfigMap in its corresponding namespace. If you see other resources, deletions of old resources, or adoption of existing data, stop to investigate the source and ownership.

A non-zero exit code from the diff command may simply indicate that differences exist; read the message to distinguish connection/render errors. Local rendering with kubectl and rendering in Argo CD must be cross-checked when Kustomize versions or build options differ.

## 9. Sync C1 and verify three distinct configurations

Set the real SHA `C1`, then sync development first:

```powershell
$configC1 = 'REPLACE_WITH_CONFIG_COMMIT_C1'
argocd app sync env-demo-development --revision $configC1 --argocd-context lab-control
argocd app wait env-demo-development --sync --timeout 120 --argocd-context lab-control
kubectl --context gitops-lab -n env-demo-development get configmap demo-settings -o jsonpath='{.data}'
```

Do not run while the placeholder is still present. Development must have `environment=development`, the development endpoint, debug logging, timeout `3s`, and feature `true`.

After checking development, sync staging:

```powershell
argocd app sync env-demo-staging --revision $configC1 --argocd-context lab-control
argocd app wait env-demo-staging --sync --timeout 120 --argocd-context lab-control
kubectl --context gitops-lab -n env-demo-staging get configmap demo-settings -o jsonpath='{.data}'
```

Staging must use the staging endpoint, info logging, timeout `5s`, and feature `false`. Next, sync lab production:

```powershell
argocd app sync env-demo-production --revision $configC1 --argocd-context lab-control
argocd app wait env-demo-production --sync --timeout 120 --argocd-context lab-control
kubectl --context gitops-lab -n env-demo-production get configmap demo-settings -o jsonpath='{.data}'
```

Production must have production's data, not the development data just deployed. When a timeout occurs, read the conditions and operation state instead of automatically retrying the sync command.

After refreshing, all three apps should be `Synced` at their corresponding revisions. You can quickly inspect one app:

```powershell
$prod = argocd app get env-demo-production --refresh --argocd-context lab-control -o json | ConvertFrom-Json
[pscustomobject]@{
  Desired = $prod.spec.source.targetRevision
  Observed = $prod.status.sync.revision
  Sync = $prod.status.sync.status
  Operation = $prod.status.operationState.phase
}
```

App status and live data complement each other. Reading the ConfigMap in the right namespace proves the configuration reached the right environment; it does not yet prove a real application has reloaded the configuration.

## 10. Select revisions per environment for controlled promotion

### 10.1. Create a snapshot C2

In the base, change only `release: v1` to `release: v2`. Keep all three overlays unchanged. Review, commit, and push, naming the new SHA `C2`.

At snapshot `C2`, all three overlays have release v2 when rendered from that snapshot. However, all three Applications are still pinned to `C1`, so pushing `C2` does not automatically move all three environments.

With a Git source, pinning a commit fixes the selected content; tracking a branch fetches the branch head resolved on refresh. See [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

### 10.2. Development selects C2 first

Change only `source.targetRevision` in `control/development-app.yaml` to SHA `C2`, then deploy the change through the Application's ownership flow. For a standalone seeded lab:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/development-app.yaml
```

Refresh and diff development. Only `release` in the ConfigMap changes to v2; the endpoint, log level, and toggle still follow the development overlay. Staging and production still select `C1`.

```powershell
$configC2 = 'REPLACE_WITH_CONFIG_COMMIT_C2'
argocd app get env-demo-development --refresh --argocd-context lab-control
argocd app diff env-demo-development --argocd-context lab-control
argocd app sync env-demo-development --revision $configC2 --argocd-context lab-control
argocd app wait env-demo-development --sync --timeout 120 --argocd-context lab-control
```

Read all three ConfigMaps again. Development must be v2, while staging and production remain v1. If another environment changed, inspect the pins, Application ownership source, and executed operations before continuing.

### 10.3. Staging then production select the same snapshot

After accepting development, update the staging pin to the same SHA `C2`. Review the mapping and diff, apply the Application change, and sync staging. After meeting staging criteria, do the same for production.

Do not copy the development patch over staging/production. Promoting the revision selection keeps each Application pointing to its own environment overlay.

| Stage | Development | Staging | Production |
| --- | --- | --- | --- |
| Initial | `C1` / v1 | `C1` / v1 | `C1` / v1 |
| After development verification | `C2` / v2 | `C1` / v1 | `C1` / v1 |
| After staging verification | `C2` / v2 | `C2` / v2 | `C1` / v1 |
| After production promotion | `C2` / v2 | `C2` / v2 | `C2` / v2 |

Throughout the entire process, the endpoint, log level, and toggle remain distinct by design. Having all three in `Synced` state does not require all three to be on the same revision during rollout transitions.

The lab only changes release data for observation. With real applications, you must promote the exact verified artifact along with approved configurations and confirm rollout, business behavior, and data compatibility. Having the same config SHA does not by itself guarantee that remote images or dependencies are immutable.

### 10.4. New environment config may not go with an old release

Suppose production needs an urgent endpoint or timeout fix before receiving release v2. You must create a snapshot that accurately expresses release v1 together with the new production configuration, rather than blindly pointing to `C2` just because the edited file happens to be there.

Rolling back to `C1` can also revert environment-specific configurations back to their state at `C1`. Before rolling back, inspect the entire output that will change. If a new configuration fix must be retained, create a commit expressing the desired combination and review it.

## 11. Helm approach with per-environment values

If an application uses a chart, you can organize it as:

```text
charts/demo/
├── Chart.yaml
├── templates/
├── values.yaml
└── values/
    ├── common.yaml
    ├── development.yaml
    ├── staging.yaml
    └── production.yaml
```

Example source assuming the chart lives in Git, once the chart and corresponding files exist:

```yaml
source:
  repoURL: https://git.example.com/platform/demo-chart.git
  targetRevision: REPLACE_WITH_CHART_GIT_COMMIT_SHA
  path: charts/demo
  helm:
    valueFiles:
      - values/common.yaml
      - values/staging.yaml
```

Development and production select their own files. Paths in the example are relative to the chart directory. Do not combine all three environment files into the same Application.

With multiple values files, later files take higher precedence when keys collide. Argo CD also follows the override precedence `parameters > valuesObject > values > valueFiles > values.yaml` of the chart. Therefore, you must inspect both the Application spec and the final rendered manifest, not just a single values file. See [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

If the chart comes from a Helm repository, `targetRevision` is the chart version, not a Git SHA. If values live in a different Git repository, use multiple sources according to a controlled design and pin each related revision. With a `ref` for the values source, paths like `$values/...` start from the referenced repository root. See [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Do not enable ignoring missing values files for a mandatory environment file: silently falling back to defaults can render an unintended configuration. For critical values, use a schema, policy, or manifest check to catch missing or wrong values before deployment.

## 12. Controlling per-environment config in review and CI

A configuration workflow should verify at least the following layers:

| Check Layer | Question |
| --- | --- |
| Source | Are the repository, revision, path, and values files correct? |
| Mapping | Are the Application, project, server, and namespace right for the environment? |
| Output | Are the resource kinds, names, namespaces, endpoints, and secret references right? |
| Policy | Does this environment allow those kinds, permissions, or toggles? |
| Consistency | Are differences from staging/production justified? |
| Runtime | Does the app load the config, roll out, and meet environment criteria? |

A successful render or Kubernetes accepting a ConfigMap does not confirm that `environment=unset` is a valid application configuration. In the lab, sentinels and expected tables serve as supplementary criteria. In real systems, write explicit checks for endpoints, namespaces, secret references, and required values.

For a PR modifying the base, render all three overlays and indicate which environments will pick up the new snapshot. For a PR modifying only the production overlay, still inspect the production output and check shared dependencies if any exist. Do not rely solely on changed filenames to conclude the scope of impact.

A promotion proposal should state:

```text
Target environment: staging
Application: env-demo-staging
Selected revision: C1 -> C2, using full SHA in practice
Source path: remains overlays/staging
Destination: keep staging server/namespace
Changed output: release v1 -> v2
Environment values: staging endpoint, info, feature=false
Evidence: development results and required staging checks to complete
Recovery: approved revision/config combination to roll back to
```

Production review and merge permissions must be enforced through Git controls and Argo CD permissions, not merely written in descriptions. Even someone without permission to click sync can indirectly trigger deployment if allowed to modify a source tracked by an auto-sync app.

## 13. Common pitfalls

| Symptom | Cause to Investigate | Remediation |
| --- | --- | --- |
| Production has development endpoints | Copied development patch/values or picked wrong path | Fix environment source, compare final manifest and destination |
| All three change when testing only development | Tracking the same branch with shared release/base values | Select per-environment revisions or release values explicitly |
| Staging differs from production with no explanation | Diverged manifest copies, many override layers | Reduce structural duplication and document intentional differences |
| Edited values but output did not change | Values overridden by parameters/valuesObject or later file | Check Application precedence order and final render |
| App reports missing kustomization/values | Path does not exist at the pinned revision | Choose a commit containing all files, check exact casing |
| Points to right overlay but deploys to wrong namespace | Wrong Application destination or manifest hardcodes another namespace | Compare effective namespace of each resource |
| Development accidentally accesses real data | Shared endpoint/credentials or unseparated permissions | Fix data/dependency design and environment permissions |
| Config merged but no change seen | Application pinned to old commit or not synced yet | Inspect live spec, pin, and operations; do not blindly switch to HEAD |
| App Synced but app still uses old values | ConfigMap reload/restart mechanism unsuitable | Verify how the program reads config and performs actual rollout |
| Rollback loses new production configuration | Reverting snapshot also brings back old overlay | Create and review the exact release/config combination to restore |

## 14. Lab completion and cleanup

You have achieved the goal when you can demonstrate:

- The base contains shared structure/parts, and the three overlays express intentional differences.
- No sentinel values remain in the output of any environment.
- The three Applications maintain stable paths, projects, and destinations with accurate mappings.
- The same snapshot can produce three different valid configurations; all three being Synced does not require all three to be on the same revision during transitions.
- Development selects `C2` first while staging and production remain on `C1` until individually re-pinned.
- Promotion preserves the target environment configuration instead of copying endpoints or toggles from the source environment.
- You can distinguish between storing configuration, syncing resources, and confirming that the application has loaded the configuration.

When cleaning up, check the Application ownership source to avoid recreation, inspect live finalizers, and explicitly choose whether to keep or delete workloads. Only clean up the three lab ConfigMaps/namespaces after confirming ownership and verifying there are no other resources to preserve. Projects should only be removed when no apps still use them; shared Git/cluster credentials continue to be governed by platform policy.