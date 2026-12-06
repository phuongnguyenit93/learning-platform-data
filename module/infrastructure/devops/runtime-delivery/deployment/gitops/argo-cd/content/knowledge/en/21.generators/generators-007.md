# Discovering Repositories with the SCM Provider Generator

When every service has its own repository, a hand-written list of Applications quickly becomes incomplete or outdated. The SCM Provider generator lets ApplicationSet call the source control management system's API, discover repositories matching a convention, and generate Applications using a shared template.

What needs to be clarified is that a discovered repository is not necessarily deployed yet. There are still filters, Application identity, Git credentials, project, destination, and sync actions. This lesson uses GitHub to observe each step with two lab repositories containing only ConfigMaps.

## 1. What problem does SCM discovery solve?

The SCM Provider generator fits when **a list of repositories** is the input data—for example, when each service lives in its own repository inside an organization. If you already have one known repository and want to discover directories inside it, the Git directory generator is usually more suitable. If the lifecycle unit is a pull request, look at the Pull Request generator.

```mermaid
flowchart LR
    SCM[SCM provider API] --> Inventory[Candidate repositories and branches]
    Inventory --> Filter[Filter name, topic, branch, and path]
    Filter --> Params[Parameters for each result]
    Params --> Set[ApplicationSet template]
    Set --> App[Generated Application]
    App --> Git[Repo-server reads Git]
    Git --> Cluster[Render and sync workloads]
```

This design involves two separate access paths:

| Access path | Component using it | Purpose |
| --- | --- | --- |
| SCM API | ApplicationSet controller | Discover repositories, branches, and metadata |
| Git clone/fetch | Argo CD repository component | Read manifests at the Application's revision |

A token that calls the API successfully does not prove Git cloning will succeed. Being able to clone also does not prove the project or Kubernetes permissions allow deployment.

GitHub, GitLab, Gitea, Bitbucket, and other providers each have their own configuration. For example, GitHub scans an organization; GitLab uses a group and has subgroup options. Choose the right provider type and verify the capabilities supported by your Argo CD version. [SCM Provider Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-SCM-Provider/).

## 2. Understanding repository and branch scope

For GitHub, minimal configuration usually requires an organization and API authentication:

```yaml
github:
  organization: your-lab-org
  allBranches: false
  excludeArchivedRepos: true
  tokenRef:
    secretName: scm-discovery-token
    key: token
```

`allBranches: false` discovers only the default branch of each repository. It does not guarantee all repositories use `main`. If `allBranches: true` is enabled, a single repository can produce multiple parameter sets across branches; both filters and Application identity must be revisited.

In this lab, the default branch is required to be `main` and an extra condition `branchMatch: '^main$'` is added. If someone switches the default branch to `develop`, `main` still exists yet is no longer discovered when scanning only the default branch.

GitHub uses **repository topics** for label filtering. A `gitops-lab` topic on a repository differs from issue/pull request labels and differs from Kubernetes labels on Applications. [GitHub mode](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-SCM-Provider/#github).

Common parameters used in templates:

| Go template expression | Meaning | Usage in this lesson |
| --- | --- | --- |
| `{{ .organization }}` | Organization/owner containing repository | Traceability annotation |
| `{{ .repository }}` | Repository name | Identity component |
| `{{ .url }}` | Clone URL per selected protocol | `source.repoURL` |
| `{{ .branch }}` | Discovered branch | Record discovery source |
| `{{ .sha }}` | Commit SHA of discovered branch | Pin `source.targetRevision` |
| `{{ .labels }}` | Comma-separated labels/topics string | Descriptive annotation |
| `{{ .branchNormalized }}` | Character-normalized branch | Useful for multi-branch designs |

Repository ID and short SHA forms are also available. Use the full SHA to pin source; do not put SHA into the Application name when wanting to keep one object across versions. If the name includes the commit, every code change can turn into a new identity.

This lesson uses `goTemplate: true` and `missingkey=error` to surface references to missing keys. Go template processes string fields individually; it does not check duplicate names or destinations automatically. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

## 3. Designing filters: AND within an item, OR across items

A filter used for the lab:

```yaml
filters:
  - repositoryMatch: '^scm-demo-(catalog|checkout)$'
    branchMatch: '^main$'
    labelMatch: '^gitops-lab$'
    pathsExist:
      - k8s/lab.yaml
    pathsDoNotExist:
      - .gitops/disabled
```

Within a single filter item, all conditions must match. When declaring multiple filter items, matching any one item can admit a result into the generated set. Without `filters`, you have not constrained the set with these conditions. [SCM filters](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-SCM-Provider/#filters).

Wrong example for the intent "right name AND right topic":

```yaml
filters:
  - repositoryMatch: '^scm-demo-'
  - labelMatch: '^gitops-lab$'
```

These are two separate selection paths. Repositories matching the name OR repositories matching the topic can enter; to require both, put them in the same item.

Match fields use regex, not directory globs. Anchors `^` and `$` bound the full string. `pathsExist`/`pathsDoNotExist` check specific paths that must exist or be absent; do not assume `k8s/*.yaml` will automatically scan all YAML files.

File existence is only a discovery condition. The file can contain broken YAML, a kind disallowed by the project, or a resource targeting the wrong namespace. Therefore, Application preview must still be paired with workload render/diff.

A topic or marker file can act as an opt-in/opt-out switch for the application set. Someone able to add a topic, change the default branch, or add `.gitops/disabled` is also changing operational input, even without modifying the ApplicationSet YAML.

## 4. Authenticating each access path

### 4.1. SCM API credentials

`tokenRef` references a key in a Kubernetes Secret for the controller to call the API. GitHub also supports GitHub Apps via `appSecretName` in the documented format. Choose the mechanism suited to your identity system; the lab uses `tokenRef` for clarity.

With fine-grained GitHub tokens, listing repositories requires Metadata read; branch APIs and path/content checks involve Contents read. Token repository scope, organization policies, and token approval also determine what the token sees. Grant only the read permissions needed for discovery. [Organization repositories](https://docs.github.com/en/rest/repos/repos#list-organization-repositories), [Branches](https://docs.github.com/en/rest/branches/branches), [Repository contents](https://docs.github.com/en/rest/repos/contents#get-repository-content).

A GitHub App also needs the proper installation, permissions, and granted repository list. Installing an app in an organization does not automatically grant access to every repository there.

### 4.2. Git credentials

`cloneProtocol: https` selects the clone URL format placed into `.url`. It does not embed `tokenRef` into the URL, nor does it configure Argo CD clone credentials automatically.

For private repositories, prepare repository credentials or a credential template matching the actual URL and project. If using SSH, you need consistent keys, known hosts, and protocol. Do not put tokens into `repoURL` or annotations to bridge the two access paths. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

An organization may issue identities for both API and Git from the same system, yet both must still be configured and verified. Know whether revoking a token affects discovery, cloning, or both.

### 4.3. Control permissions and deployment scope

The project must allow the source repositories, destinations, and resource kinds. An SCM token does not grant Kubernetes permissions. At the same time, permission to edit the ApplicationSet is permission to edit distribution mechanics: editors can change filters, templates, endpoints, or Secret references.

Keep `project` fixed in the lab template. Do not derive `project` from repository names for convenience before designing input data controls. Administrators must control both the set manifest and generator data sources. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Some installations disable the SCM generator, restrict custom API URLs, or enable `tokenRef` strict mode. Under strict mode, the referenced Secret must carry the label `argocd.argoproj.io/secret-type: scm-creds`. Check effective controller configuration before diagnosing failures as bad tokens. API allowlists have their own scope and do not replace manifest edit permissions or network controls. [SCM Providers secrets consideration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Appset-Any-Namespace/#scm-providers-secrets-consideration).

## 5. GitHub lab with two controlled repositories

### 5.1. Prepare organization and data

Use a lab organization within your authorized administrative scope. You need Argo CD / ApplicationSet controller, a server-compatible CLI, `kubectl`, and `jq`. Shell commands below use Bash; PowerShell requires adapting variable assignment, line continuation, and quoting. These are instructions for hands-on practice, not commands already executed in your environment.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Confirm the right management cluster and installation. Destination `https://kubernetes.default.svc` is the installation's internal cluster, not automatically inferred from the terminal's active Kubernetes context.

Replace `your-lab-org` with the real organization in both project and set. The `ghlab` alias in the Application name is a stable lab SCM scope chosen by you.

Prepare three repositories:

| Repository | Default branch | `k8s/lab.yaml` | Topic `gitops-lab` | Marker `.gitops/disabled` | Initial result |
| --- | --- | --- | --- | --- | --- |
| `scm-demo-catalog` | `main` | Yes | Yes | No | Selected |
| `scm-demo-checkout` | `main` | Yes | Not yet | No | Not selected yet |
| `scm-demo-docs` | `main` | Optional | Optional | No | Does not match name filter |

Both workload repositories must have real commits on `main`. In `scm-demo-catalog`, create `k8s/lab.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: scm-discovery-demo
  labels:
    training.example.com/lab: scm-provider
    training.example.com/component: catalog
data:
  component: catalog
  message: discovered-from-github
```

In `scm-demo-checkout`, use the same structure but change `component` in label and data to `checkout`. Do not declare a fixed namespace; the Application destination selects each namespace separately.

Store the project and ApplicationSet in a separate management area. The SCM generator discovers service repositories; it does not re-read management YAML to update the running set manifest itself.

### 5.2. Prepare namespaces and project

```bash
kubectl --context "$KUBE_CONTEXT" create namespace scm-lab-catalog
kubectl --context "$KUBE_CONTEXT" create namespace scm-lab-checkout
```

If any name exists, check ownership and contents before proceeding. Confirm the same for the set/Applications to be created; do not overwrite as a way to restart the lab.

File `scm-lab-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: scm-lab
  namespace: argocd
spec:
  description: SCM discovery lab for two reviewed repositories
  sourceRepos:
    - https://github.com/your-lab-org/scm-demo-catalog.git
    - https://github.com/your-lab-org/scm-demo-checkout.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: scm-lab-catalog
    - server: https://kubernetes.default.svc
      namespace: scm-lab-checkout
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

The project permits only the two reviewed repositories and two prepared namespaces. It grants no namespace creation permissions and allows no cluster-scoped resources.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f scm-lab-project.yaml
```

### 5.3. Prepare the discovery Secret

Prefer provisioning tokens through your organization's secret management system. In a local lab you can create a Secret from a protected file outside Git:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd create secret generic scm-discovery-token \
  --from-file=token=/secure/runtime/scm-provider-token

kubectl --context "$KUBE_CONTEXT" -n argocd label secret scm-discovery-token \
  argocd.argoproj.io/secret-type=scm-creds

kubectl --context "$KUBE_CONTEXT" -n argocd get secret scm-discovery-token --show-labels
```

The file path is illustrative; replace it with a real file containing only the token, without BOM or trailing characters, with restricted access permissions. Do not pass token values on the command line, do not print Secret data into review artifacts, and do not commit token files.

The Secret resides in the same `argocd` namespace as the lab set. If it already exists, check ownership before updating through the agreed mechanism. If using private repositories, complete separate Git credential configuration before syncing workload Applications.

### 5.4. Declare an ApplicationSet with a narrow filter

File `scm-lab-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: scm-discovery-lab
  namespace: argocd
  labels:
    training.example.com/lab: scm-provider
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - scmProvider:
        cloneProtocol: https
        requeueAfterSeconds: 1800
        github:
          organization: your-lab-org
          allBranches: false
          excludeArchivedRepos: true
          tokenRef:
            secretName: scm-discovery-token
            key: token
        filters:
          - repositoryMatch: '^scm-demo-(catalog|checkout)$'
            branchMatch: '^main$'
            labelMatch: '^gitops-lab$'
            pathsExist:
              - k8s/lab.yaml
            pathsDoNotExist:
              - .gitops/disabled
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: '{{ printf "scm-ghlab-%s" .repository | normalize }}'
      labels:
        training.example.com/lab: scm-provider
        governance.example.com/set-key: scm-discovery-lab
        governance.example.com/delivery-owner: platform-delivery
      annotations:
        governance.example.com/source-organization: '{{ .organization }}'
        governance.example.com/source-repository: '{{ .repository }}'
        governance.example.com/discovered-branch: '{{ .branch }}'
        governance.example.com/discovered-sha: '{{ .sha }}'
        governance.example.com/repository-topics: '{{ .labels }}'
    spec:
      project: scm-lab
      source:
        repoURL: '{{ .url }}'
        targetRevision: '{{ .sha }}'
        path: k8s
        directory:
          recurse: false
          include: lab.yaml
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ printf "scm-lab-%s" (trimPrefix "scm-demo-" .repository) }}'
      syncPolicy: {}
```

The alias `ghlab` is fixed in the naming formula to distinguish this lab's SCM scope. If additional shared values are passed via `scmProvider.values`, reference them via `.values.<key>` in the template and verify the rendered output.

The expected Application name is `scm-ghlab-scm-demo-catalog`; the workload namespace is `scm-lab-catalog`. The Application name stays stable across commits; the SHA serves as `targetRevision` and a traceability annotation.

`directory.include: lab.yaml` renders only the selected lab file inside each repository's `k8s` folder. This is a workload renderer setting, distinct from SCM discovery path filters. For Helm/Kustomize, design appropriate source fields instead of keeping plain directory settings hoping Argo CD picks the tool automatically. [Directory applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Child Applications do not enable auto-sync. The controller can generate/update Applications without automatically deploying the ConfigMap. `preserveResourcesOnDeletion: true` affects attaching deletion finalizers to generated Applications; it does not prevent Applications from being deleted when the output set changes.

### 5.5. Preview before creating the set

Run with the manifest updated to the real organization, Secret provisioned, and provider permitted:

```bash
argocd appset generate scm-lab-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Initially only one Application should appear with these attributes:

| Attribute | Expected value |
| --- | --- |
| Name | `scm-ghlab-scm-demo-catalog` |
| Source repository | HTTPS clone URL of `scm-demo-catalog` in the lab organization |
| Source revision | Full SHA, non-empty |
| Source path | `k8s` |
| Project | `scm-lab` |
| Destination namespace | `scm-lab-catalog` |
| Auto-sync | Disabled |

`checkout` is absent due to missing topic; `docs` is absent due to failing the name filter. Inspect the full output to catch unexpected Applications or destinations. Preview queries provider data and is therefore not an offline render.

You can also inspect the name list via current dry-run:

```bash
if ! argocd appset create scm-lab-appset.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > scm-preview.json; then
  printf '%s\n' 'STOP: SCM preview failed; do not create the set'
  exit 1
fi

jq '.status.resources | map(.name) as $names |
    {total: ($names | length), names: $names,
     duplicates: ($names | group_by(.) | map(select(length > 1) | .[0]))}' \
  scm-preview.json
```

Count must equal one and duplicates must be empty. If output lacks fields, JSON is invalid, or the API returns an error, stop and investigate; do not convert a preview error into an empty list and treat it as valid. The dry-run command does not persist the ApplicationSet. See [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/) and [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

SCM metadata can change between previews: someone might add a topic or push a new commit. Record timestamp, result list, and discovered SHA; re-check if inputs change before deployment.

### 5.6. Create the set and inspect the Application before syncing

After review and confirming no name collisions in inventory:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f scm-lab-appset.yaml

kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset scm-discovery-lab -o yaml
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=scm-discovery-lab \
  -o custom-columns='NAME:.metadata.name,REPO:.spec.source.repoURL,REVISION:.spec.source.targetRevision,DEST:.spec.destination.namespace'
```

Wait for reconciliation and inspect conditions if the Application has not appeared yet. Do not apply preview output as human-managed Applications in parallel; the set owns the generated Applications.

The lab uses `apply` to bootstrap the reviewed set. If the set belongs to a management Application in a GitOps system, update through that owner instead of maintaining a direct write path.

Inspect the catalog Application:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application scm-ghlab-scm-demo-catalog -o json \
  | jq '{name: .metadata.name, uid: .metadata.uid,
         owners: .metadata.ownerReferences,
         discoveredSHA: .metadata.annotations["governance.example.com/discovered-sha"],
         project: .spec.project, source: .spec.source,
         destination: .spec.destination, syncPolicy: .spec.syncPolicy}'
```

The owner reference must point to the current set, source URL must match the lab HTTPS repository, `targetRevision` must match the discovered SHA, and destination must match the namespace. Stop if any value is out of scope; do not sync just "to see if it works."

### 5.7. Sync the catalog workload individually

```bash
argocd app get scm-ghlab-scm-demo-catalog --refresh \
  --argocd-context "$ARGO_CONTEXT"
argocd app diff scm-ghlab-scm-demo-catalog --argocd-context "$ARGO_CONTEXT"
```

The diff is expected to create only ConfigMap `scm-discovery-demo` in `scm-lab-catalog`. If renderer, repo credentials, or project reports an error, fix that specific layer first.

```bash
argocd app sync scm-ghlab-scm-demo-catalog --argocd-context "$ARGO_CONTEXT"
argocd app wait scm-ghlab-scm-demo-catalog --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n scm-lab-catalog \
  get configmap scm-discovery-demo -o yaml

argocd app get scm-ghlab-scm-demo-catalog -o json \
  --argocd-context "$ARGO_CONTEXT" \
  | jq '{desiredRevision: .spec.source.targetRevision,
         comparedRevision: .status.sync.revision,
         syncStatus: .status.sync.status,
         operation: .status.operationState.phase}'
```

Confirm the ConfigMap has `component: catalog` and synced revision matches desired SHA. Successful discovery, Application creation, and workload deployment are three separate pieces of evidence.

## 6. Adding a repository to the set via topic

Keep filter and template unchanged. On the `scm-demo-checkout` repository in the lab organization, add topic `gitops-lab` through permitted GitHub governance. Do not add the topic to repositories outside the lab list.

Re-run preview. The resulting set should grow from one to two:

| Application | Source repository | Namespace |
| --- | --- | --- |
| `scm-ghlab-scm-demo-catalog` | `scm-demo-catalog` | `scm-lab-catalog` |
| `scm-ghlab-scm-demo-checkout` | `scm-demo-checkout` | `scm-lab-checkout` |

This demonstrates an SCM metadata change altering the desired set without editing ApplicationSet YAML. Govern who can attach opt-in topics and record the change in operational logs.

The controller uses its configured check interval. The lab sets `requeueAfterSeconds: 1800` (30 minutes), which is also the default in the referenced stable source. Do not confuse it with the three-minute default of the Git generator. [SCM provider polling implementation](https://github.com/argoproj/argo-cd/blob/stable/applicationset/generators/scm_provider.go).

You can request an early reconcile in the lab via the refresh annotation:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd annotate applicationset scm-discovery-lab \
  argocd.argoproj.io/application-set-refresh=true --overwrite

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=scm-discovery-lab
```

Wait for the controller to process it; the annotation cannot bypass API rate limits or broken credentials. Once the `checkout` Application appears with the right spec, inspect its diff and sync it individually:

```bash
argocd app get scm-ghlab-scm-demo-checkout --refresh \
  --argocd-context "$ARGO_CONTEXT"
argocd app diff scm-ghlab-scm-demo-checkout --argocd-context "$ARGO_CONTEXT"
argocd app sync scm-ghlab-scm-demo-checkout --argocd-context "$ARGO_CONTEXT"
argocd app wait scm-ghlab-scm-demo-checkout --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n scm-lab-checkout \
  get configmap scm-discovery-demo -o yaml
```

The result has two ConfigMaps in two namespaces with the right components. There is no need to bulk-sync all applications in the installation to complete this change.

## 7. New commits update revision while preserving the Application

Record the current UID of the catalog Application:

```bash
CATALOG_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application scm-ghlab-scm-demo-catalog -o jsonpath='{.metadata.uid}')
```

Change `data.message` of the ConfigMap in catalog, review, and merge into `main`. After SCM reconciliation, `targetRevision` and the `discovered-sha` annotation must update to the new commit; Application name and namespace stay unchanged.

```bash
CATALOG_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application scm-ghlab-scm-demo-catalog -o jsonpath='{.metadata.uid}')
test -n "$CATALOG_UID_BEFORE" && test "$CATALOG_UID_BEFORE" = "$CATALOG_UID_AFTER"
```

This check must succeed. If the UID changed, look for a delete/recreate operation or unintended identity shift; do not treat ending up with the same name as sufficient.

Because auto-sync is not enabled, the live ConfigMap may still hold the old message until the Application is synced. Inspect the diff and sync catalog to finish rolling out the new version. Using `.sha` records the desired revision explicitly; it does not mean every commit has been deployed. If the branch advances multiple times between polls, the controller may observe the latest state instead of running an operation for every intermediate commit.

## 8. Expanding to multiple branches requires redesigning identity and destination

Preview only on a test configuration copy—do not alter the running set directly: enable `allBranches: true` and restrict branches with an appropriate regex, such as `main` and organization-defined release branches.

If the name depends only on repository, multiple branches will collide on the same Application name. One illustrative pattern combines provider alias, repository, and `branchNormalized`. However, normalization can cause two different branches to produce the same result, and long names face length limits. Check for collisions across the entire output set and against existing Applications.

Destinations must also be distinct. Two differently named Applications deploying identically named ConfigMaps into the same namespace still fight over one resource. Do not infer workload isolation from distinct names.

Enabling all branches increases Application count, API calls, path checks, and the scope of code entering the cluster. Experimental branches should not automatically inherit production permissions. If the goal is previews for open/closed PRs, the Pull Request generator may fit better than general branch lifecycles.

## 9. Non-matching repositories can leave the Application set

All of the following changes can shrink output:

| Change | Impact to evaluate |
| --- | --- |
| Remove `gitops-lab` topic | Repository fails `labelMatch` |
| Add `.gitops/disabled` marker | Fails `pathsDoNotExist` |
| Delete or move `k8s/lab.yaml` | Fails `pathsExist` |
| Change default branch | No longer matches `branchMatch` in the lab |
| Archive repository | Excluded when `excludeArchivedRepos` is enabled |
| Credential loses visibility to repository | Visible set can change or generator errors |

Do not test removing topics/markers on Applications holding live workloads just to watch deletion. Preview in a separate environment and compare before/after lists. In real operations, decisions to keep, hand over, or delete workloads must be approved before shrinking the set.

`applicationsSync: create-update` can prevent ApplicationSet from deleting Applications when output changes. The controller's `--policy` setting may take precedence if overrides are not enabled; verify effective policy before relying on the field on the set. This policy does not block deleting the set or solve ownership handoffs. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Generated Applications carry an owner reference to the set. Deletion finalizers on Applications can trigger workload deletion when Applications are deleted. `preserveResourcesOnDeletion` does not mean keeping Applications or restoring deleted data; inspect live metadata and inventory. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Credential rotation is also an operational change: check visible repositories before/after, verify the API path with the new identity, and verify Git clone credentials separately. Do not swap the token and merely verify the Secret name matches.

## 10. Layer-by-layer diagnostics

### 10.1. Expected repository is missing

Check in sequence:

1. Are organization/group and provider endpoint right?
2. Does the SCM identity have permission to see that repository? Has the app installation or token been granted that repository?
3. Does the repository have commits and the expected default branch?
4. Do all conditions in a filter pass on the discovered branch?
5. Is the checked topic actually a repository topic?
6. Is the provider disabled, API URL blocked, or Secret reference rejected by strict mode?

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset scm-discovery-lab -o json \
  | jq '{generation: .metadata.generation, conditions: .status.conditions}'
```

Use an organization-standardized API tool to test using **the exact same identity** as the controller. A personal browser account may see repositories invisible to the controller token. Never put tokens or full HTTP Authorization headers into tickets/logs.

GitHub can return 404 for an existing resource when the identity lacks access. Therefore, 404 alone is not enough to conclude a path/repository does not exist; verify permissions alongside URL, ref, and identity. [Troubleshooting GitHub REST API](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api#404-not-found-for-an-existing-resource).

### 10.2. API errors or rate limits

More repositories, branches, and path filters increase API calls. On 403/429, inspect provider messages, rate-limit response headers, and reset times per runbook. Do not repeatedly refresh or shrink polling intervals to work around rate limits. [GitHub rate limit status](https://docs.github.com/en/rest/rate-limit/rate-limit).

With GitHub Enterprise or self-hosted SCM, distinguish API hostname, clone hostname, proxy, and CA for each path. A reachable API does not prove repo-server has Git network reachability. Fix trust/proxy on the right component instead of disabling TLS verification as a default workaround.

A generator error and a valid empty set are two distinct states. If preview fails, do not ignore the exit code and treat an empty output file as a decision to delete all applications.

### 10.3. Application exists yet workload is wrong

| Symptom | Layer to check |
| --- | --- |
| Repository discovered but clone fails | Git credentials, URL/protocol, CA, and repo-server network |
| Project rejects source or destination | `sourceRepos`, `destinations`, and Application's actual project |
| Revision unreachable | Discovered SHA, Git permissions, and repository state |
| Missing/broken manifest render | `k8s` path, `include: lab.yaml`, and appropriate renderer |
| Application OutOfSync yet ConfigMap unchanged | Template uses manual sync; inspect diff before syncing |
| Two repositories collide on name | Naming formula and collision after normalization |
| Different Application names yet resources clash | Group/kind/namespace/name at destination |

Status inspection steps should print only necessary fields: names, credential-free source URLs, revisions, destinations, conditions, and operation errors. Do not request dumping an entire namespace of Secrets to diagnose discovery.

## 11. Explicit lab cleanup

Record the current inventory before cleaning up: one Application if you skipped adding checkout's topic, or two if you completed that section. If the ApplicationSet is managed by a parent management Application, coordinate removing it from that management source first to prevent recreation.

Delete the set with orphan to temporarily preserve child Applications:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset scm-discovery-lab --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=scm-discovery-lab -o yaml
```

Wait for orphan deletion to finish and inspect `ownerReferences`/`finalizers`. When intentionally deleting lab ConfigMaps too, request cascade on each confirmed Application:

```bash
argocd app delete scm-ghlab-scm-demo-catalog --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
```

If `checkout` was generated, delete it separately:

```bash
argocd app delete scm-ghlab-scm-demo-checkout --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
```

`--cascade=true` explicitly requests deleting resources managed by the Application, even if the set previously configured workload preservation. The CLI may add a deletion finalizer to carry out the request; do not use this flag if you want to keep workloads. [argocd app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

Confirm ConfigMap `scm-discovery-demo` is gone from every namespace used. Remove the lab project, namespaces, and credentials only after confirming no other dependencies remain. Revoke unneeded tokens/API app installations via the identity owner; deleting the lab Secret does not revoke the token in the SCM. You do not need to delete repositories to finish cleaning up Kubernetes resources.

## 12. Self-check questions

**1. How do the SCM Provider generator and Git directory generator differ in input data?**

SCM Provider discovers a list of repositories via the provider's API. Git directory generator discovers directories inside a specified repository.

**2. Must two separate filter items both match?**

No. Conditions within a single item are AND; multiple items can form OR branches. To require both name and topic, place them in the same item.

**3. Does `allBranches: false` mean it always reads `main`?**

No. It reads the default branch. The lab requires `main` as default branch and also sets `branchMatch` separately.

**4. Does an API token reading a repository prove the Application can clone Git?**

No. You must verify Argo CD's Git credentials and the generated URL/protocol.

**5. Why avoid putting SHA in the Application name?**

SHA changes per commit. Putting it in identity creates new Applications instead of updating the revision on a stable object.

**6. Is removing the `gitops-lab` topic just harmless metadata editing?**

No. It can cause the repository to leave the generated set, affecting Application and workload lifecycle per active policies and finalizers.

**7. Why is a healthy parent/set status insufficient to verify workloads?**

You must verify generated Applications, desired revisions, sync operations, and resources at the destination. Discovery, rendering, and syncing each require separate evidence.

A clear SCM discovery workflow bounds the repository set, governs who can edit input data, keeps identities stable, and observes both API and Git paths. When scaling to more services, inspect generated output and deployment scope before loosening filters or enabling automated sync.