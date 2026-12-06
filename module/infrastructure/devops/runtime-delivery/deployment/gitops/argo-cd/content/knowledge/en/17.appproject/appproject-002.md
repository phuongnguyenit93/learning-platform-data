# Restricting sourceRepos to Trusted Sources

## Objectives and Context

An Application should not be free to pull manifests from every repository that Argo CD can access. In an AppProject, `spec.sourceRepos` is where the repositories permitted for use within the project are declared. This is part of controlling GitOps inputs: which sources can become desired state for Argo CD to distribute into clusters.

This lesson belongs to the AppProject chapter of DEVOPS_ARGO_CD. You will configure a specific repository list, distinguish source usage permission from access credentials, inspect multi-source Applications, and practice both allowed and denied cases.

Illustrative scenario:

~~~text
Project: commerce
Approved deployment repository:
  https://git.example.com/platform/commerce-deploy.git

Approved values repository:
  https://git.example.com/platform/commerce-values.git

Experimental repository:
  https://git.example.com/sandbox/unreviewed.git
~~~

The goal is for the `commerce` project to use the two designated sources and reject the experimental source. The fact that the experimental repository is on the same host, contains valid YAML, or that Argo CD already has credentials to read it does not make that source permitted in the project.

The URLs and names in this lesson are examples. When practicing, replace them with lab repositories you control.

## 1. Where does sourceRepos sit in the delivery flow?

An Application references an AppProject via `spec.project`. When checking sources, Argo CD matches the Application's repositories against the project configuration, while also checking destinations and related permissions.

~~~mermaid
flowchart LR
    U[Application and Application-generating source] --> P[Referenced AppProject]
    P --> S[Check sourceRepos]
    S --> R[Access and render permitted source]
    R --> K[Check resources and destination]
    K --> C[Sync to cluster]
    A[Credentials, TLS, SSH trust, and network] --> R
~~~

The diagram is a separation of responsibilities, not a claim that every internal call runs sequentially exactly once. The key takeaway is that "being permitted to use a repository" and "being able to connect to a repository" are two different conditions.

AppProject also restricts destinations, resource types, and provides project roles. A newly created `default` project is usually very broad, including `sourceRepos: ['*']`. Therefore, creating a dedicated project must go hand in hand with binding the right Applications to that project. [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 1.1. Easily confused fields

| Field | Located on | Role |
| --- | --- | --- |
| `spec.sourceRepos` | AppProject | Repositories the project permits to be used |
| `spec.project` | Application | Project the Application belongs to |
| `spec.source.repoURL` | Single-source Application | Source URL of the Application |
| `spec.sources[].repoURL` | Multi-source Application | URL of each source |
| `spec.sourceNamespaces` | AppProject | Namespaces containing Applications permitted to reference the project in that model; not a Git repository list |

Do not put `sourceRepos` on an Application and expect the project to be restricted. Do not use `sourceNamespaces` to control Git hosts.

### 1.2. A project is not synonymous with a credential

A project can permit a public repository without registering separate credentials. For private repositories, Argo CD still needs credentials, TLS/SSH trust, and proper network connectivity.

Conversely, a repository that is registered and reports a successful connection can still be rejected in a project. If you edit credentials to fix a "repository not permitted" error, you are fixing the wrong layer.

## 2. Start with a list of explicit URLs

Example AppProject:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: commerce
  namespace: argocd
spec:
  description: Deployment and values sources designated by the commerce team
  sourceRepos:
    - https://git.example.com/platform/commerce-deploy.git
    - https://git.example.com/platform/commerce-values.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: commerce-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

The resource/destination part in the example is only for a ConfigMap test. A real application project needs a separately designed set of permissions; adding a permitted source does not automatically permit Deployments, CRDs, or other namespaces.

Application using the project:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: commerce-demo
  namespace: argocd
spec:
  project: commerce
  source:
    repoURL: https://git.example.com/platform/commerce-deploy.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: manifests
  destination:
    server: https://kubernetes.default.svc
    namespace: commerce-lab
~~~

With a configuration containing only explicit positive URLs, write down the expected outcomes clearly:

| Repository | Expected policy outcome |
| --- | --- |
| `platform/commerce-deploy.git` | Allowed |
| `platform/commerce-values.git` | Allowed |
| `sandbox/unreviewed.git` | Denied |
| `platform/commerce-deploy-copy.git` | Denied |
| Same repository on a different host or protocol | Verify URL and normalization for the version; do not assume equivalence |

"Explicit URL" here means not using wildcards to widen the scope. Matching still involves a URL normalization step rather than a simple byte-for-byte comparison.

### 2.1. Permissions are at the repository level, not the path or revision level

The following configuration permits the repository:

~~~yaml
sourceRepos:
  - https://git.example.com/platform/commerce-deploy.git
~~~

It does not express "only the `production` directory", "only the `main` branch", or "only the `orders` chart".

In the Application:

~~~yaml
source:
  repoURL: https://git.example.com/platform/commerce-deploy.git
  path: environments/production
  targetRevision: main
~~~

`path` and `targetRevision` select inputs for the Application. They do not turn `sourceRepos` into a directory or branch ACL.

Do not write:

~~~yaml
sourceRepos:
  - https://git.example.com/platform/commerce-deploy.git/environments/production
~~~

and treat that as a directory permission. If areas within a monorepo have different trust levels, you must combine permissions to modify Applications, Git write permissions, reviews, repository organization, and other appropriate controls.

### 2.2. URL normalization must be verified

Argo CD code normalizes URLs before matching. The inspected normalization function handles casing, whitespace, the `.git` suffix, and certain SSH forms; the function's own comment also notes that the algorithm may change between releases. Do not rely on URL formatting differences as a trust boundary. [NormalizeGitURL source code](https://github.com/argoproj/argo-cd/blob/master/util/git/git.go).

Standardize on one URL format across:

- AppProject.
- Applications and ApplicationSets generating Applications.
- Repository/credential declarations.
- Policy test records.

Two URLs being treated as equivalent during comparison does not guarantee both will connect successfully. Some Git hosts, notably GitLab, require the `.git` suffix and Argo CD does not follow the corresponding redirects. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Do not embed tokens/passwords in URLs inside `sourceRepos` or Applications. Manage credentials through Argo CD's repository/secret mechanism.

## 3. Wildcards and negation require out-of-scope test cases

### 3.1. Wildcards expand the trust domain

The following patterns illustrate different breadths:

| Pattern | Meaning to consider |
| --- | --- |
| `'*'` | Opens all sources on the repository dimension |
| `'https://git.example.com/platform/*'` | Opens repositories one level under the platform path according to current glob rules |
| `'https://git.example.com/platform/**'` | Opens nested multi-level paths as well |
| Explicit repository URL | Narrow scope, easy to reconcile and inventory |

In the inspected current rules, `/` is the separator; `*` in a path pattern and `**` have different scopes. Separately, the entry `'*'` is handled as permitting all sources. Do not use PowerShell `-like` or a handwritten regex as proof that Argo CD will match identically. [AppProject source matching code](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/app_project_types.go).

For example, opening an entire organization has governance consequences: newly created repositories in the organization or repositories that change ownership can fall into the permitted scope without editing the project. Therefore, permissions to create/transfer repositories in that area are also relevant to the trust decision.

### 3.2. Docs describe deny precedence, but verify the implementation

Argo CD supports entries starting with `!` to express negation. The Projects documentation describes the intent as requiring a matching allow rule and no matching deny rule excluding the source; `!*` is an invalid rule.

If used in YAML, a string starting with `!` must be quoted, for example:

~~~yaml
sourceRepos:
  - 'https://git.example.com/platform/*'
  - '!https://git.example.com/platform/experimental.git'
~~~

This is an example for policy analysis, not the primary recommended configuration for the lab. Do not treat this list like a "last rule wins" firewall: changing the order is not a way to override a matching deny.

There is an important difference observed when inspecting the code: in tags `v3.2.0` and `v3.3.0` that were read, `IsSourcePermitted` uses the result of the negation check to update the flag marking whether the source matched. A URL that does not match the denied pattern can cause that flag to become true even if it did not match a positive allow rule. This is a conclusion from code analysis, not a report of runtime tests executed on your server. [AppProject v3.2.0 source](https://github.com/argoproj/argo-cd/blob/v3.2.0/pkg/apis/application/v1alpha1/app_project_types.go), [AppProject v3.3.0 source](https://github.com/argoproj/argo-cd/blob/v3.3.0/pkg/apis/application/v1alpha1/app_project_types.go).

Implication for designing tests:

~~~text
Policy has allow platform/* and deny experimental.git

Testing only:
  commerce-deploy.git is allowed
  experimental.git is denied
→ Not enough

Must also test:
  sandbox/unreviewed.git
  out-of-scope host or group
→ Only then can unintended policy expansion be detected
~~~

Therefore, for the requirement "trust only a defined set of repositories", this lesson uses a list of explicit positive URLs as the primary configuration. If negation is needed, inspect the exact release/build you are running, test out-of-allow sources, and do not deploy the policy until results match intent.

Do not assume a "deny-only list" is a closed allowlist. And do not copy the formula described in the documentation into a mock test suite and treat that result as runtime proof.

### 3.3. An empty list differs from a wildcard

~~~yaml
sourceRepos: []
~~~

represents no sources in the local project list. This is completely different from:

~~~yaml
sourceRepos:
  - '*'
~~~

When an environment uses global projects or inheritance/composite configuration mechanisms, inspect the effective policy along with its declaring sources. Do not evaluate a project from a single standalone file while ignoring governance configs applied on top.

Do not edit the system-wide `default` project to empty just to practice. Labs should have their own project to avoid affecting Applications using that project.

## 4. Which repositories count as sources across Application types?

### 4.1. Single-source Git

~~~yaml
source:
  repoURL: https://git.example.com/platform/commerce-deploy.git
  targetRevision: main
  path: environments/lab
~~~

The repository URL is the value that must be in the policy. The render directory and branch still require governance, but do not add `path` to a `sourceRepos` entry as a directory ACL.

### 4.2. Helm repository

~~~yaml
source:
  repoURL: https://charts.example.com/approved
  chart: commerce
  targetRevision: 1.2.3
~~~

`repoURL` here is the Helm repository URL, not a Git URL. If the project uses that source, the corresponding URL must be placed in the permitted list. Permitting a Git repository on the same hostname does not automatically permit all Helm repositories on that host.

For Helm OCI or OCI source types, the URL format differs by source type and configuration. Use the actual `repoURL` value verified for your version; do not arbitrarily add/remove `oci://` or alter the URL structure just to match a broad pattern.

### 4.3. Multiple sources and values repositories

Example of an Application taking a chart from one source and values from Git:

~~~yaml
spec:
  project: commerce
  sources:
    - repoURL: https://charts.example.com/approved
      chart: commerce
      targetRevision: 1.2.3
      helm:
        valueFiles:
          - $values/environments/lab/values.yaml
    - repoURL: https://git.example.com/platform/commerce-values.git
      targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
      ref: values
  destination:
    server: https://kubernetes.default.svc
    namespace: commerce-lab
~~~

The project must evaluate both URLs. A repository providing only values can still change images, replicas, resources, Secret references, or security settings of the rendered manifests; it remains a trusted input.

The multiple sources documentation describes `ref` and how external repositories are used for values. Not having `path` on the values source does not make that repository disappear from the Application's source list. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Permission-checking code iterates through `spec.sources`, checking each source; with features like Source Hydrator there are also separate dry/sync sources. Therefore, the inventory must reflect the actual sources of the Application types in use. [ValidatePermissions source code](https://github.com/argoproj/argo-cd/blob/master/util/argo/argo.go).

### 4.4. AppProject does not automatically sandbox all dependencies

A primary repository may contain:

- Helm chart dependencies.
- Kustomize remote bases or components.
- Config Management Plugins downloading additional inputs.
- Rendering scripts/tools with their own behavior.

A repository allowlist is not proof that all indirect network access is restricted the same way. Argo CD security documentation explicitly calls out remote bases and chart dependencies as paths requiring further evaluation; write access to a trusted source can affect rendering inputs and deployed resources. [Argo CD Security: Git, Helm, and dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#git--helm-repositories).

Determine how dependencies are pinned/vendored into the source, which tools are enabled, and the network/credentials of the rendering environment. Do not assume Kustomize can access every private repository registered in Argo CD: private remote bases have separate credential rules. [Kustomize Private Remote Bases](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#private-remote-bases).

`sourceRepos` is also not an image registry allowlist. A valid manifest from an approved repository can still reference external images if no other controls exist.

## 5. Define "trusted source" by who can change its content

A URL is only the name of a trust domain. Before adding a source to a project, answer:

| Question | Reason |
| --- | --- |
| Who has write, merge, or admin permissions on the repository? | Those individuals can change desired state |
| Which branch/ref does the Application use and who can update it? | HEAD/branches/tags have different lifecycles than commit SHAs |
| Are proper reviews and branch protections in place? | Distinguishes proposers from those who land changes into deployment sources |
| Does the repository fetch external dependencies? | Rendered content may depend on other sources |
| Are there hooks or plugins? | Inputs can trigger behavior beyond simple manifests |
| Can the URL/repository be moved, change owner, or have content altered? | URL-based policy does not evaluate organizational changes |
| Who can modify the AppProject and `spec.project`? | Prevents self-switching to a broader project |
| Is there required source/signature verification evidence? | A URL allowlist does not verify every commit/artifact |

These are questions for designing deployment sources, not a rule that every repository must share the exact same organizational model.

Pinning a commit SHA selects a stable input for a deployment. It does not prove the commit was reviewed or validly signed. If the organization requires signature/source integrity verification, that is a separate configuration and verification layer.

### 5.1. Permission to edit a project is permission to alter trust boundaries

If someone can add `'*'` to the project themselves or switch an Application to a broader project, a narrow source list fails its original objective.

A sensible separation typically includes:

- People/tools administering AppProject policies.
- People updating content in permitted sources.
- Sync accounts holding only the permissions needed for the application scope.
- Git sources managing Applications/AppProjects with proper reviews.

AppProject does not replace Argo CD RBAC or Kubernetes RBAC. The project defines part of the application boundaries; credentials and API permissions still determine what actions can be executed.

### 5.2. Project-scoped repositories still need clear policies

Binding a repository credential to a project is a way to manage the usage scope of a registered repository. It does not mean `sourceRepos` is properly designed or that all contents of that repository are inherently trustworthy.

Conversely, a URL in `sourceRepos` does not create credentials or grant Git read access. Both the project scope of repository credentials and the source policy must be checked when diagnosing issues.

## 6. Lab: explicit allowlist and rejecting external sources

### 6.1. Prerequisites and lab scope

The lab uses:

| Component | Illustrative value |
| --- | --- |
| Kubernetes context | `lab-k8s` |
| Argo CD context | `lab-cd` |
| Control plane namespace | `argocd` |
| Target namespace | `source-policy-lab` |
| AppProject | `source-policy-lab` |
| Repository A | Approved source |
| Repository B | Outside-allowlist source, still reachable to distinguish policy errors |
| Test resource | ConfigMap, no hooks or real data |

Two lab repositories under your control are required. Do not use repositories with unknown contents to test policy. The setup account has permissions to manage the lab project/Applications; deployment credentials have ConfigMap permissions in the lab namespace.

Create the `source-policy-lab` Namespace once outside the workload manifest path. Lab Applications do not use auto-sync or Force/Replace.

### 6.2. Prepare two sources with simple content

Repository A, at `manifests/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: approved-source-marker
  namespace: source-policy-lab
data:
  source: approved-repository-a
~~~

Repository B, at `manifests/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rejected-source-marker
  namespace: source-policy-lab
data:
  source: repository-b-outside-allowlist
~~~

Commit/push each repository and record their separate SHAs. The two markers have different names to avoid using the same object as the result for both tests.

Confirm Repository B actually exists, has a valid URL, and is reachable under lab conditions. Do not use a non-existent URL as the sole test; network or not-found errors do not prove the policy works.

### 6.3. Declare a project allowing only A

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: source-policy-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/approved-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: source-policy-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Replace URL A with the real URL. Save as `source-policy-project.yaml` in a separate governance source and apply:

~~~powershell
kubectl --context lab-k8s apply -f source-policy-project.yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to apply lab project' }

argocd proj get source-policy-lab --argocd-context lab-cd -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to read project from Argo CD' }
~~~

Read back the live policy. If the project is managed by GitOps, ensure changes are made in the owning source; live patches may be reverted.

### 6.4. Create an Application using source A

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-allowed
  namespace: argocd
spec:
  project: source-policy-lab
  source:
    repoURL: https://git.example.com/platform/approved-lab.git
    targetRevision: REPLACE_WITH_A_FULL_COMMIT_SHA
    path: manifests
  destination:
    server: https://kubernetes.default.svc
    namespace: source-policy-lab
~~~

Replace URL/SHA; apply the Application file, refresh, then sync:

~~~powershell
argocd app get source-allowed --argocd-context lab-cd --refresh
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application A' }

argocd app sync source-allowed --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Source A failed to sync; check the specific error' }

kubectl --context lab-k8s -n source-policy-lab get configmap approved-source-marker -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Marker from source A not found' }
~~~

The result should be that the manifest from A is applied to the right namespace. If the error is destination or resource kind, fix the lab configuration within the proper scope; do not add a source wildcard to cure unrelated errors.

### 6.5. Create an Application testing source B via the Kubernetes API

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-rejected
  namespace: argocd
spec:
  project: source-policy-lab
  source:
    repoURL: https://git.example.com/sandbox/unapproved-lab.git
    targetRevision: REPLACE_WITH_B_FULL_COMMIT_SHA
    path: manifests
  destination:
    server: https://kubernetes.default.svc
    namespace: source-policy-lab
~~~

Do not add URL B to `sourceRepos`. For this lab, apply the CR via `kubectl` to observe controller evaluation:

~~~powershell
kubectl --context lab-k8s apply -f source-rejected-application.yaml
if ($LASTEXITCODE -ne 0) { throw 'Kubernetes did not accept the CR; read the error first' }

argocd app get source-rejected --argocd-context lab-cd --refresh
~~~

Kubernetes accepting a schema-valid Application CR does not mean Argo CD permits deploying that source. If created via the Argo CD API/CLI, the request may also be rejected immediately during validation before the CR is created. The two entry paths have different feedback timing.

Read the conditions:

~~~powershell
$rawRejected = kubectl --context lab-k8s -n argocd get application source-rejected -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application testing source B' }

$rejectedApp = $rawRejected | ConvertFrom-Json
$rejectedApp.status.conditions | Format-Table type, message -Wrap
~~~

After the controller reconciles, you should see a reason stating the repository is not permitted in the project, typically `InvalidSpecError` mentioning the corresponding URL/project. If it is not there yet, keep observing; do not treat an un-updated status as passing the test.

### 6.6. Attempt a blocked sync and verify the marker is not created

Before testing, confirm marker B does not already exist in the new namespace. Then:

~~~powershell
$syncOutput = argocd app sync source-rejected --argocd-context lab-cd --prune=false --dry-run=false 2>&1
$syncExitCode = $LASTEXITCODE
$syncOutput

if ($syncExitCode -eq 0) {
    throw 'Sync of source B was not blocked as expected; stop and check effective policy'
}
~~~

A non-zero exit code alone is not enough. Compare the conditions and output to show the reason is an unpermitted source repository, rather than server disconnection, insufficient account permissions, or a wrong SHA.

~~~powershell
$markerB = kubectl --context lab-k8s -n source-policy-lab get configmap rejected-source-marker --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Failed to check marker B' }
if ($markerB) { throw 'Marker B exists unexpectedly; identify what created it' }
~~~

A satisfactory set of evidence includes:

- A belongs to the right project and syncs.
- B belongs to the same project but has a condition rejecting the source.
- Syncing B cannot deploy.
- Marker A exists; marker B does not exist.
- Live `sourceRepos` has no `'*'` or unintended source B.

Do not rely solely on marker B being absent: an Application that has never been synced can also lack a marker even if the policy is open.

### 6.7. Test additional out-of-scope URLs and multiple sources

Build a verification matrix on the exact release:

| Case | Expected result with allowlist A |
| --- | --- |
| A, valid SHA/path | Permitted on the source dimension |
| B on same host, different group | Denied |
| Repository with a name similar to A | Denied |
| Different host | Denied |
| A with non-existent path | Passes source check but fails render/path, not an allowlist error |
| Multiple sources containing A and B | B makes the Application invalid on the source dimension |
| Values repository B, no path | Must still be denied if not permitted |
| SSH URL instead of HTTPS | Verify according to normalization and actual policy; do not assume equivalent permission |

If evaluating a policy with negation, include a repository outside the positive allow rule that also does not match the deny pattern. This is a mandatory case to catch unintended expansion analyzed in section 3.

All repositories used in testing must have lab-controlled content. Do not sync an arbitrary repository from the internet to test patterns.

## 7. Inventory sources before tightening an in-use project

Do not replace `sourceRepos: ['*']` with a short list in production and only afterward look for which Applications broke.

### 7.1. Read Applications and all repoURLs

PowerShell example reading required metadata:

~~~powershell
$rawApplications = kubectl --context lab-k8s -n argocd get applications.argoproj.io -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application list' }

$applications = $rawApplications | ConvertFrom-Json
$sourceInventory = @(
    foreach ($application in $applications.items) {
        if ($application.spec.project -ne 'commerce') { continue }

        if ($application.spec.sources) {
            $position = 0
            foreach ($source in $application.spec.sources) {
                $position++
                [PSCustomObject]@{
                    Application = $application.metadata.name
                    Namespace = $application.metadata.namespace
                    SourcePosition = $position
                    RepoURL = $source.repoURL
                    Revision = $source.targetRevision
                    Path = $source.path
                    Chart = $source.chart
                    Ref = $source.ref
                }
            }
        } elseif ($application.spec.source) {
            $source = $application.spec.source
            [PSCustomObject]@{
                Application = $application.metadata.name
                Namespace = $application.metadata.namespace
                SourcePosition = 1
                RepoURL = $source.repoURL
                Revision = $source.targetRevision
                Path = $source.path
                Chart = $source.chart
                Ref = $source.ref
            }
        }
    }
)
$sourceInventory | Sort-Object Application, SourcePosition | Format-Table -AutoSize
~~~

This example covers standard Application sources in the `argocd` namespace. If the environment allows Applications in other namespaces, use the configured namespace scope and corresponding read permissions. If using Source Hydrator or other source types, include those fields in the inventory.

Do not overlook ApplicationSet templates or pipelines that had not yet created an Application at snapshot time. A live inventory is a point-in-time snapshot; Application-generating sources can produce different URLs later.

### 7.2. Roll out policy against the known set

A suitable sequence:

1. Inventory actual URLs, credential scopes, and Application-generating sources.
2. Identify the owner and trust level of each repository.
3. Choose canonical URLs and an explicit source list.
4. Separate Applications needing different sources into appropriate projects if design requires.
5. Test on a lab/canary project with the same version and inheritance mechanisms.
6. Run allow, deny, and out-of-scope URL cases.
7. Update the policy in the declarative source and read back live state.
8. Refresh affected Applications, checking conditions and revisions.
9. Monitor new Applications created from generators/pipelines.

Tightening `sourceRepos` does not automatically mean deployed workloads will be deleted. Nor does it prove every in-flight operation was canceled or every old cache was immediately evicted. For changes affecting live environments, evaluate operations and related execution paths in the current version.

If the policy disrupts a valid source, restore the verified URL set or fix the right configuration source, rather than setting `'*'` as the default workaround.

## 8. Layer-by-layer error diagnosis

| Symptom | Layer to check | How to distinguish |
| --- | --- | --- |
| Repository not permitted in project | `sourceRepos`/effective project | Read `spec.project`, actual URL, policy/inheritance |
| Authentication failed | Git/Helm/OCI credentials | Check repository credentials; do not open a wildcard |
| TLS or unknown host key | Connection trust | Configure CA/SSH host key properly; do not treat as a source policy error |
| Revision/path/chart not found | Source content/identifier | Source may already be permitted but rendering failed |
| Destination not permitted | Project destination | `sourceRepos` cannot fix this error |
| Resource kind not permitted | Project resource policy | Keep source allowlist; add the right kind if designed to |
| Chart source permitted but values blocked | Multiple sources | Check each `repoURL` and `ref` |
| Pattern looks narrow yet unknown repo works | Glob/negation/effective policy | Test out-of-allow URLs; inspect release and source code |
| Repo added successfully yet app blocked | Connectivity vs usage permission | Check `sourceRepos` and credential project scope |
| Live policy differs from Git | Owning source/automation | Fix the managing AppProject manifest/Helm/Kustomize |

Do not treat `Unknown`, `OutOfSync`, or a generic exit code as the final diagnosis. Read the condition/message and link it to the specific URL/project.

If the Application is still using `default`, testing `sourceRepos` on the `commerce` project says nothing about that Application. Verify the binding before analyzing patterns.

## 9. Common design mistakes

**Keeping `'*'` and adding a few explicit URLs.**

The new URLs do not narrow the entry that opens all sources. The entire list must be evaluated.

**Using a Git organization as a boundary without governing who can create repositories.**

An organization wildcard can grant indirect deployment rights to more people than intended.

**Putting a path or branch into a `sourceRepos` entry.**

This field checks repositories; it does not express path/ref ACLs that way.

**Allowing the chart but forgetting the values repository.**

Values are inputs that affect manifests. Multiple sources must be inventoried completely.

**Opening `sourceRepos` to fix a credential error.**

Permitting a source does not provide credentials. The two layers must be checked separately.

**Assuming deny has the same meaning in every build.**

Documentation and implementation must be cross-checked; testing out-of-allow URLs provides evidence of the actual scope.

**Trusting a repo without checking dependencies/plugins.**

Rendering inputs can pass through other sources. Repository policy does not replace tool and render-environment controls.

**Letting deployers edit the project to a wildcard themselves.**

Being able to edit policies or switch projects can nullify the original source boundary.

## 10. Self-check and completion criteria

**If Argo CD can already read Repository B, does the project automatically allow using B?**

No. Credentials/connectivity and permission to use a source within a project are two separate layers.

**Does permitting a repository mean only the `main` branch can be used?**

No. `sourceRepos` does not restrict branches or paths. Application specs and Git workflows must be governed accordingly.

**For an Application pulling a chart from A and values from B, which sources must be checked?**

Both URLs. B having no path is still a declared source and affects manifests.

**A policy has a wildcard and a deny; testing an allowed repo and a denied repo both pass. Is that enough?**

Not yet. You must test a source outside the positive allow that also does not match the deny, along with relevant URL variants, on the exact running release.

**Does a repository in the allowlist guarantee all images and dependencies are approved?**

No. A permitted repository is an input trust domain; images, remote dependencies, plugins, and source integrity require appropriate control layers.

**Can we lock down the `default` project on an active shared system just to practice this lesson?**

You should not practice on a shared project. Create a separate lab project and touch only lab Applications.

You have completed this lesson when you achieve all of the following:

- The AppProject has an appropriate list of source URLs with no unintended wildcards.
- The Application references the right project.
- You can distinguish source permission, repository credentials, and sync permissions.
- The lab permits A, blocks B with the right policy reason, and does not create marker B.
- Values/chart sources and dependencies are inventoried as needed.
- Policy patterns are verified including out-of-scope cases.
- Who has permission to modify AppProjects/Applications and Git sources has been identified.
- Policy changes are stored in the proper declarative source and verified live.

A source boundary is valuable when the trusted list matches actual inputs and unintended cases have been verified. AppProject provides the repository control mechanism; permissions over content changes, revisions, dependencies, and policies determine what scope that mechanism protects in GitOps operations.