# Choosing Application Code and Deployment Configuration Repositories by Responsibility

A business logic change, a resource increase, and an authorization to release a new version to production may be owned by three different people. A GitOps repository structure needs to reflect that distinction. Choosing one or multiple repositories only makes sense when we know who is allowed to change which content, who approves it, and which system reads that content to deploy.

In Argo CD, Git stores the desired state of Kubernetes resources. The repository containing application code can be an input to the build process, but it is not by default the place that determines production state. This lesson guides you through choosing repository boundaries by responsibility, connecting both sides through artifacts and release history, and practicing a workflow that separates source code from configuration.

## 1. Three Types of Data to Distinguish

| Type | Which question does it answer? | Examples | Primary consuming system |
| --- | --- | --- | --- |
| Application code | How does the program work? | Source code, tests, Dockerfile | CI/build system |
| Release artifact | Which exact product was produced? | Container image by digest, Helm chart by version | Registry, deployment tool |
| Deployment configuration | Which artifact runs, where, and with what parameters? | Deployment, values, overlay, Application | Argo CD and Kubernetes |

A source commit might not have been built yet. A built image might not have been authorized for production yet. A timeout or resource request change might require redeploying configuration without building a new image.

Common workflow:

```mermaid
flowchart LR
    S[Application source repository] --> T[CI tests and builds]
    T --> I[Artifact registry]
    T --> P[PR to configuration repository]
    I --> P
    P --> R[Review and merge]
    R --> A[Argo CD reads desired state]
    A --> K[Kubernetes cluster]
    I --> K
```

The arrow from the registry to the cluster shows where the cluster pulls the image from. Argo CD does not need to download the entire image and transfer it to the cluster. With this workflow, CI creates the artifact and proposes a desired state change; Argo CD reconciles resources from the approved configuration. See [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

## 2. Start with Responsibility, Then Name the Repositories

### 2.1. Identify the Owner for Each Decision

A reference assignment model:

| Change content | Typical proposer | Required approver | Appropriate storage location |
| --- | --- | --- | --- |
| Application logic, tests, dependencies | Development team | Application owner | Source repository |
| How images are built and published | Development/platform team | Build pipeline owner | Source or shared build repository |
| Image selection for dev | CI or development team | Per dev policy | Dev environment configuration |
| Image selection for production | Release bot or development team | Release owner | Production configuration |
| Timeout, replicas, requests/limits | Application/operations team | Service and environment owner | Deployment configuration |
| Destination, project, deploy permissions | Platform team | Platform owner | Protected Argo CD control configuration |
| Cluster-wide policy, CRD, ingress controller | Platform team | Cluster owner | Platform repository |
| Secret values | Secret management system | Secret and access owner | Secret store, not plaintext Git |

This is a model for discussion, not a rule saying developers cannot edit manifests. The development team can own the service's manifests as well. What needs to be clearly separated is **permission to propose application changes** and **permission to authorize changes to run in a specific environment**.

For each directory you plan to create, answer:

1. Who must review changes here?
2. Which environments can a merged change affect?
3. Which pipeline/controller has permission to write or deploy it?
4. If someone with permission to edit this content makes a mistake, what is the blast radius?
5. When rolling back, which code, artifact, or configuration needs to be reverted?

If two groups of content have very different answers, that is a signal that clearer permission and review boundaries are needed; a separate repository is one option to establish that boundary.

### 2.2. Why Are Source and Configuration Commonly Separated?

Argo CD recommends separating the configuration repository from source code to reduce unnecessary builds when only manifests are edited, keep deployment history readable, support products assembled from multiple sources, and separate access permissions. Separating source also helps avoid certain CI loops caused by bots writing manifests back into the same repository that triggers builds. See [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/#separating-config-vs-source-code-repositories).

Separating repositories does not automatically solve all of those issues. If a bot still has permission to write directly to production, or deployment configuration pulls dependencies from an uncontrolled branch, the new boundary may exist in name only.

## 3. Options and When Each Fits

### 3.1. Shared Repository, Separate Directories

```text
shop-api/
├── src/
├── tests/
├── Dockerfile
└── deploy/
    ├── base/
    └── overlays/
        ├── dev/
        └── prod/
```

Suitable when the team is small, development and release permissions are relatively unified, the application is simple, and source/manifests need to change in the same PR. Argo CD points only to the specific deploy path.

In return, pipelines must be designed so configuration updates do not trigger unnecessary builds, while protecting changes that affect production. A commit containing both code and manifests only makes the Git change atomic; build, publish, and deploy remain steps that can succeed or fail independently.

Do not let Argo CD scan the repository root containing tests, documentation, and various YAML files. Choose a narrow, well-structured deployment output path.

### 3.2. Separate Source, Configuration by Team or Product

```text
shop-api/                 # source of one service
payment-worker/           # source of another service
commerce-deploy/          # desired state of the commerce product
```

Suitable when a team is responsible for multiple services and wants a single configuration release history across environments, while each service has its own build cycle. Each service's CI only proposes updates to the configuration portion belonging to that service.

This is a reasonable starting choice for many teams: clear enough on responsibility without creating a separate configuration repository for every small unit. You must manage conflicts, reviews, and the impact of shared bases because one repository may contain multiple environments.

### 3.3. Configuration Separated by Environment or Trust Domain

```text
commerce-deploy-nonprod/
commerce-deploy-prod/
```

Suitable when production must have completely different read/write permissions, credentials, reviewers, or approval cycles from non-production. Standard CI can open PRs to nonprod, while production uses a bot or users with a separate permission scope.

The cost is promotion across multiple repositories, multiple connections, and the possibility of structural divergence. You need tooling to open PRs and check consistency; avoid copying entire directory trees and hoping all copies always stay identical.

Separating each environment into its own repository is not mandatory for every system. Choose it when ownership/permission requirements are specific enough to justify the operational overhead.

### 3.4. One Large GitOps Repository for the Whole Organization

```text
fleet-config/
├── teams/
│   ├── commerce/
│   └── analytics/
├── environments/
└── clusters/
```

Suitable when multiple teams share a permission model, validation tooling, and sufficiently strong review processes; cross-service changes need to be visible together. It helps with search and standardization, but increases change volume, conflicts, and the impact of mistakes in shared components.

A team's directory in a monorepo does not automatically create a permission isolation zone. In particular, protect Application, ApplicationSet, AppProject files, and governance pipelines. When teams cannot trust one another to the required degree, separating repositories or management scopes may be more appropriate than merely adding folders.

### 3.5. Two Independent Decision Axes

"Monorepo or multi-repo" and "whether source shares a repo with desired state" are two different questions.

| Source | Deployment configuration | Viable model |
| --- | --- | --- |
| One source monorepo | One separate config repo | Multiple services built in one system, desired state reviewed separately |
| Multiple source repos | One config repo per product | Assemble built artifacts into product configuration |
| Multiple source repos | Multiple config repos per team | Distributed permissions and release cycles |
| Shared source and deploy | One or more app repos | Each app repo must independently protect its deployment section |

There is no rule that "every service must have exactly two repos." The unit of separation should follow ownership, trust level, and release coordination.

## 4. Where Do Permission Boundaries Live?

### 4.1. Path Is Content Selection, Not the Entire Authorization Mechanism

An Application selects `repoURL`, `targetRevision`, and `path` to render resources. An AppProject can restrict source repositories, destinations, and deployable resource kinds. The `sourceRepos` list controls repository URLs, not a directory-level ACL inside that repository. See [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Therefore, the statement "The dev Application only points to `overlays/dev`, so someone with write access to the repository definitely cannot affect production" is not well-founded. You must also examine write permissions on prod files, shared bases, pipelines, Applications, and parent Application sources.

Someone without `sync` permission in Argo CD can still indirectly trigger a deployment if they are allowed to modify desired state watched by an auto-sync Application. Git permissions and Argo CD permissions must be evaluated together.

### 4.2. Mandatory Reviews Require Enforcement Mechanisms

If using GitHub, `CODEOWNERS` can designate reviewers for each area. Example for a hypothetical configuration repository:

```text
# Illustrative teams must be replaced with teams having valid permissions.
*                                      @example/platform
/apps/shop-api/                         @example/shop-team
/apps/shop-api/overlays/prod/            @example/release-team
/bootstrap/                             @example/platform
/.github/CODEOWNERS                     @example/platform
```

More specific patterns later in the file can override earlier patterns. This is an example of review routing, not a mechanism that automatically blocks writes by path. If a change to base affects prod but only requires shop-team review, the process is still missing a control layer.

On GitHub, requiring code owner approval must be paired with appropriate review requirements and branch protection/rulesets; simply adding a CODEOWNERS file does not automatically block merges. Protect both the ownership file and bypass paths according to organization policy. See [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) and [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

With other Git providers, use the equivalent mechanism verified on that system. Do not assume a CODEOWNERS file behaves identically everywhere.

### 4.3. Secondary Sources Are Also Part of the Trust Boundary

An allowed overlay can reference a remote base or chart dependency from another source. Argo CD's repository allow-list is not a list that automatically covers every repository a rendering tool might reach out to. Check dependencies, credentials, and required network access paths as well. See [Security: remote bases and Helm dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

Similarly, allowing edits to an AppProject or an Application permitted to deploy into the namespace hosting Argo CD carries significant administrative implications. Keep bootstrap and platform policies in a separately protected workflow, even if directory-wise they reside in the same repository.

## 5. A Reference Structure by Ownership Group

Application code repository:

```text
shop-api/
├── src/
├── tests/
├── Dockerfile
├── version.txt
└── .ci/                  # test/build workflow of the chosen platform
```

Configuration repository:

```text
commerce-deploy/
├── apps/
│   └── shop-api/
│       ├── base/
│       └── overlays/
│           ├── dev/
│           └── prod/
├── bootstrap/            # Application and AppProject in the lab example
└── .github/
    └── CODEOWNERS
```

Platform repository if it has separate responsibilities:

```text
platform-config/
├── argocd/
├── cluster-addons/
└── policies/
```

These trees are templates to choose from. Do not create empty CI files or a separate platform repository just to match the diagram. For a real system, specify exactly who owns the files that can create/edit Applications and who owns workload configuration.

Shared sections should reduce structural duplication, but their blast radius must be clear. Changing the base can affect every overlay following the same revision. If you want to upgrade dev before prod, per-environment artifact selection must live at a layer that allows the two places to change independently, or Applications must track different controlled snapshots.

A common design mistake is placing a single image version in the base, having both dev and prod follow the main branch, and expecting only dev to upgrade after merging an image change. GitOps will do exactly what the source describes: both desired states change together.

## 6. Contract Between CI and the Configuration Repository

### 6.1. Build Artifacts Once, Promote the Same Artifact

CI should publish clearly identifiable outputs: source commit, image address, digest, test results, and build link. For images, a digest identifies specific content; a tag can be reassigned depending on registry policy. See [Kubernetes Container Images](https://kubernetes.io/docs/concepts/containers/images/).

A Deployment snippet for a real workload might look like:

```yaml
containers:
  - name: shop-api
    image: registry.example.com/commerce/shop-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

This is an illustrative template; it must be replaced with the real digest of a published image. Do not copy placeholders into a cluster. Pinning a digest also does not by itself prove an image has been tested or is trustworthy; that requires evidence from the build/approval chain.

If you want to verify that "the artifact that passed dev is moved to prod," reuse the same digest. Rebuilding the source commit for production can produce different content due to changes in dependencies, base images, or the build environment.

### 6.2. Automated Changes Should Have a Narrow Scope

A proposed contract:

```text
CI Input:
  source repository + tested commit

Build Output:
  immutable artifact reference + test/build evidence

Proposed CI Change:
  PR updating only the artifact and traceability metadata of the allowed app/environment

Merge Conditions:
  configuration checks + proper reviewers + environment policy

After Merge:
  Argo CD reads new desired state; syncs according to the Application's policy
```

The build bot does not need cluster admin permissions to carry out this proposal step. If the system uses auto-sync, CI does not need to call the Argo CD API just to trigger every deployment. If the process has a separate manual/automated sync step, grant permissions only for the required operations and environments.

Do not allow code from untrusted PRs to use credentials that write to production. Separate PR testing jobs from jobs authorized to publish artifacts or open release proposals, following the security mechanisms of your CI platform.

### 6.3. Avoiding Races and Loops

A bot updating configuration needs to handle the following situations:

- The target branch has new commits: rebase/merge and recheck the diff; do not force-push over other changes.
- Two builds finish out of order: do not automatically downgrade a version just because an older build finished later; apply an explicit release selection policy.
- A PR with the same artifact already exists: update or reuse the proposal by identifier key to avoid opening multiple duplicate PRs.
- Configuration changes trigger the pipeline: the config pipeline should validate/render, not by default rebuild the application and write config again.
- No diff: exit without creating an empty commit that triggers a new loop.

CI path filters help reduce work and loops, but they are not an access control mechanism for repository content. Write and merge policies must be enforced independently.

## 7. Lab: Proving Source and Desired State Have Separate Lifecycles

### 7.1. Goal and Prerequisites

The lab uses two repositories and a ConfigMap as a version record. It demonstrates which repository Argo CD watches, how a change is promoted between two environments, and how to modify configuration without changing source code.

The lab does not build images, run Pods, or certify an application release as production-ready. The names `dev`/`prod` below are both **test namespaces** in a single lab cluster. The `artifactRef` field holds a mock record ID `lab-record-v1`, not an image reference for the cluster to pull.

Prerequisites:

- Two separate Git repositories created, with a `main` branch and appropriate review workflow for the lab.
- `shop-api`: source repository, illustrative URL `https://git.example.com/commerce/shop-api.git`.
- `commerce-deploy`: configuration repository, illustrative URL `https://git.example.com/commerce/commerce-deploy.git`.
- Argo CD installed in the `argocd` namespace of the lab cluster.
- Kubernetes context `gitops-lab` pointing to that cluster; Argo CD CLI context is `lab-control`.
- Argo CD can read the configuration repository; the exercise does not require Argo CD to read the source repository.

Replace illustrative URLs/contexts with real values. Use resource names that do not belong to other applications and do not practice on production.

Commands use PowerShell. `kubectl --context` selects the Kubernetes context; `argocd --argocd-context` selects the Argo CD CLI connection.

### 7.2. Create a Source Commit as Milestone S1

Clone both repositories into your lab working directory:

```powershell
git clone https://git.example.com/commerce/shop-api.git
git clone https://git.example.com/commerce/commerce-deploy.git
```

In the `shop-api` source repository, create `src/message.txt`:

```text
hello from source version 1
```

Commit, review, and merge this file following the source repository workflow. It is minimal source data used as an observation milestone, not a complete application.

Get the SHA of the merged commit on remote:

```powershell
git -C shop-api fetch origin
git -C shop-api rev-parse origin/main
```

Call this full SHA `S1`. If the merge workflow uses squash/rebase, use the confirmed post-merge SHA; do not mistakenly copy a temporary SHA from a feature branch and describe it as the released source commit.

### 7.3. Create Desired State in the Configuration Repository

In `commerce-deploy`, create:

```text
apps/shop-api/
├── base/
│   ├── kustomization.yaml
│   └── release-record.yaml
└── overlays/
    ├── dev/
    │   ├── kustomization.yaml
    │   └── environment-patch.yaml
    └── prod/
        ├── kustomization.yaml
        └── environment-patch.yaml
```

`apps/shop-api/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - release-record.yaml
```

`apps/shop-api/base/release-record.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
  labels:
    learning.example.com/lab: repo-boundary
data:
  application: shop-api
  sourceRepository: https://git.example.com/commerce/shop-api.git
  sourceCommit: REPLACE_WITH_SOURCE_COMMIT_S1
  artifactRef: lab-record-v1
  message: hello from source version 1
  environment: unset
  requestTimeout: "3s"
```

Replace `sourceRepository` with the real URL and `sourceCommit` with SHA `S1`. These fields are traceability metadata; Argo CD does not automatically build, clone, or sync a repository just because its URL appears in a ConfigMap.

`apps/shop-api/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/shop-api/overlays/dev/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
data:
  environment: dev
  requestTimeout: "3s"
```

`apps/shop-api/overlays/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/shop-api/overlays/prod/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
data:
  environment: prod
  requestTimeout: "10s"
```

Do not set a namespace in the base/overlays in this lab; the target namespace is specified by the Application and will be prepared separately. Each overlay renders a ConfigMap. Argo CD detects Kustomize from `kustomization.yaml`; see [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

In the `commerce-deploy` directory, inspect the local output:

```powershell
kubectl kustomize apps/shop-api/overlays/dev
kubectl kustomize apps/shop-api/overlays/prod
```

Verify the exact source SHA `S1`, `artifactRef=lab-record-v1`, different environments, and timeouts `3s`/`10s` respectively. `environment: unset` should no longer appear. This is local rendering, not yet deployed to the cluster.

### 7.4. Add Separately Reviewed Control Configuration

Create `bootstrap/repo-boundary-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: repo-boundary
  namespace: argocd
spec:
  description: Lab source va deploy repository rieng
  sourceRepos:
    - https://git.example.com/commerce/commerce-deploy.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: repo-boundary-dev
    - server: https://kubernetes.default.svc
      namespace: repo-boundary-prod
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

`https://kubernetes.default.svc` selects the cluster hosting Argo CD in this lab. If using a remote cluster, replace it with the registered address and verify corresponding permissions/connectivity.

Create `bootstrap/shop-api-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: repo-boundary-shop-dev
  namespace: argocd
  labels:
    learning.example.com/lab: repo-boundary
spec:
  project: repo-boundary
  source:
    repoURL: https://git.example.com/commerce/commerce-deploy.git
    targetRevision: main
    path: apps/shop-api/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: repo-boundary-dev
  syncPolicy: {}
```

Create `bootstrap/shop-api-prod.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: repo-boundary-shop-prod
  namespace: argocd
  labels:
    learning.example.com/lab: repo-boundary
spec:
  project: repo-boundary
  source:
    repoURL: https://git.example.com/commerce/commerce-deploy.git
    targetRevision: main
    path: apps/shop-api/overlays/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: repo-boundary-prod
  syncPolicy: {}
```

Replace all three repository URLs with the real configuration repository URL. The project only permits ConfigMaps in the two lab namespaces; the Applications are not allowed to deploy Namespaces or create other Applications.

Both apps track the configuration `main` branch, not the source branch. `syncPolicy: {}` disables automated sync, allowing you to observe the diff before each synchronization. Tracking a branch causes the desired revision to move when the branch receives new commits; pinning a commit is another option when a fixed snapshot is needed. See [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

In the lab, bootstrap files are reviewed and applied separately by the operator. The two Applications only read workload overlays; they do not track `bootstrap/` and do not scan the root. If a real system has a parent Application managing bootstrap, the source of that parent Application itself must be protected.

Commit, review, merge, and push the complete configuration. Call this first configuration SHA `C1`. You do not need to insert SHA `C1` into the very file creating the commit; the `sourceCommit` data in the ConfigMap records `S1`, which belongs to the separate source repository.

### 7.5. Bootstrap on the Lab Cluster

Confirm the context before creating resources:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab -n argocd get applications.argoproj.io
```

Check that the lab names do not belong to another exercise, then create the namespaces:

```powershell
kubectl --context gitops-lab create namespace repo-boundary-dev
kubectl --context gitops-lab create namespace repo-boundary-prod
```

If the namespaces already exist, verify ownership and contents instead of deleting them just to rerun sample commands. The project does not allow Namespaces, so do not use the exercise's Applications to create them.

From the `commerce-deploy` directory, apply the reviewed bootstrap configuration:

```powershell
kubectl --context gitops-lab -n argocd apply -f bootstrap/repo-boundary-project.yaml
kubectl --context gitops-lab -n argocd apply -f bootstrap/shop-api-dev.yaml
kubectl --context gitops-lab -n argocd apply -f bootstrap/shop-api-prod.yaml
```

For a system that already has GitOps bootstrap, use the parent Application's workflow instead of creating two sources owning the same resources. Private repository read credentials are configured via the platform's mechanism; do not place tokens into example manifests or ConfigMaps.

Read the live Applications and confirm repository/path/destination are correct. Dev example:

```powershell
$devApp = kubectl --context gitops-lab -n argocd get application repo-boundary-shop-dev -o json | ConvertFrom-Json
[pscustomobject]@{
  Repository = $devApp.spec.source.repoURL
  TrackingRevision = $devApp.spec.source.targetRevision
  Path = $devApp.spec.source.path
  Namespace = $devApp.spec.destination.namespace
  Sync = $devApp.status.sync.status
  ObservedRevision = $devApp.status.sync.revision
}
```

Repeat for prod. Neither app may point to the source repo or read the `bootstrap/` path.

### 7.6. Sync Configuration C1 and Read the Result

Keep the configuration branch stable during lab observation, and retrieve the actual post-merge SHA `C1`:

```powershell
git fetch origin
git rev-parse origin/main
```

Refresh and view the diff:

```powershell
argocd app get repo-boundary-shop-dev --refresh --argocd-context lab-control
argocd app diff repo-boundary-shop-dev --argocd-context lab-control
argocd app get repo-boundary-shop-prod --refresh --argocd-context lab-control
argocd app diff repo-boundary-shop-prod --argocd-context lab-control
```

With new namespaces, the diff should only create the `shop-release-record` ConfigMap in the respective namespace. When there is a diff, the diff command may return a non-zero exit code to indicate differences; read the message to distinguish that from access/render errors.

Set the variable to the verified real SHA `C1`, then sync each app:

```powershell
$configC1 = 'REPLACE_WITH_CONFIG_COMMIT_C1'
argocd app sync repo-boundary-shop-dev --revision $configC1 --argocd-context lab-control
argocd app wait repo-boundary-shop-dev --sync --timeout 120 --argocd-context lab-control
argocd app sync repo-boundary-shop-prod --revision $configC1 --argocd-context lab-control
argocd app wait repo-boundary-shop-prod --sync --timeout 120 --argocd-context lab-control
```

Stop if the variable still contains a placeholder or the branch changed unexpectedly; re-read the desired state and diff before choosing the revision allowed to sync.

Verify live:

```powershell
kubectl --context gitops-lab -n repo-boundary-dev get configmap shop-release-record -o jsonpath='{.data}'
kubectl --context gitops-lab -n repo-boundary-prod get configmap shop-release-record -o jsonpath='{.data}'
```

Both records must show `sourceCommit=S1` and `artifactRef=lab-record-v1`, while environment/timeout match their respective overlays. After refreshing, both Applications should be `Synced` with the processed configuration revision `C1`.

Note the three distinct values:

| Value | Meaning |
| --- | --- |
| `Application.spec.source.targetRevision = main` | Tracked configuration reference |
| Resolved/observed revision `C1` | Configuration repository commit that Argo CD compares/syncs |
| `ConfigMap.data.sourceCommit = S1` | Metadata recording the application source commit in the lab record |

`S1` does not automatically become the Application's revision. Confusing these two SHAs makes release investigation harder, especially when configuration changes without source changing.

## 8. Practice Three Changes with Different Responsibilities

### 8.1. Change Source: Does Not Automatically Change Configuration Desired State

In `shop-api`, update `src/message.txt` to:

```text
hello from source version 2
```

Review, merge, push, and record the new source commit `S2`. Do not modify `commerce-deploy` yet.

Refresh both Applications and read both ConfigMaps again. The result must still show record `S1`/`lab-record-v1`, because Argo CD is tracking the configuration repository. The existence of a new source commit is not evidence that the version has been authorized to run in any environment.

In a real system, CI will test/build from `S2`, publish the artifact, and provide the digest. The lab skips the build and simply creates a mock record ID `lab-record-v2` for the next step.

### 8.2. Propose Bringing Record S2 into Dev

In `commerce-deploy`, edit **only** `apps/shop-api/overlays/dev/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
data:
  environment: dev
  requestTimeout: "3s"
  sourceCommit: REPLACE_WITH_SOURCE_COMMIT_S2
  artifactRef: lab-record-v2
  message: hello from source version 2
```

Replace the placeholder with SHA `S2`. Do not change the base's source metadata, because prod still inherits the v1 record from it. A dev PR should clearly show the new source commit, the new record/artifact ID, and the single modified path.

Render both dev and prod, then inspect the Git diff before committing:

```powershell
kubectl kustomize apps/shop-api/overlays/dev
kubectl kustomize apps/shop-api/overlays/prod
git diff -- apps/shop-api
```

Dev must show `S2`/`lab-record-v2`; prod remains `S1`/`lab-record-v1`. Review, merge, and push the configuration change; call the new commit `C2`.

Refresh/diff each app. Dev should show a diff on the three version fields in the ConfigMap. Prod has no resource diff if the prior live state was accurate. Because both apps track the same repository and branch, **prod's observed Git revision may advance to C2 even though prod's resources did not change**. Do not use the config SHA alone to conclude that the prod artifact was upgraded.

Sync only dev with the real SHA `C2` using the same method as the previous step, then read both ConfigMaps:

```text
dev:  sourceCommit=S2, artifactRef=lab-record-v2, environment=dev, timeout=3s
prod: sourceCommit=S1, artifactRef=lab-record-v1, environment=prod, timeout=10s
```

This is evidence of properly scoped dev promotion. Both apps can be `Synced` and resolve config commit `C2`, while their release record data differs.

### 8.3. Promote the Same Record to Prod

After accepting the dev result, create a separate PR editing `apps/shop-api/overlays/prod/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
data:
  environment: prod
  requestTimeout: "10s"
  sourceCommit: REPLACE_WITH_SOURCE_COMMIT_S2
  artifactRef: lab-record-v2
  message: hello from source version 2
```

Reuse the exact same SHA `S2` and record `lab-record-v2` that passed dev. Do not copy the dev patch verbatim and cause prod to get `environment=dev` or a `3s` timeout.

Review, merge, push as commit `C3`, refresh/diff, and then sync prod with the verified configuration SHA `C3`. The result is both environments sharing record v2 while keeping separate environment configurations. For real workloads, the exact same digest that was approved must be recorded and deployed, without rebuilding a different image during the promotion step.

### 8.4. Change Operational Configuration Without Changing Source

Create a PR changing only prod's timeout from `10s` to `15s` in the prod patch. Keep `sourceCommit=S2` and `artifactRef=lab-record-v2` unchanged. After review/merge, config has a new commit `C4`; source does not need a new commit and no new artifact needs to be built just to change this data.

Render, diff, and sync prod. The prod ConfigMap must only change the timeout. The lab only demonstrates that Kubernetes data changes; for real applications, how the program reloads ConfigMaps or whether a restart is required must be designed separately.

## 9. Traceability Records and Rollback

### 9.1. Record Source, Artifact, and Configuration Together

A useful release record may include:

| Field | Symbolic example | Purpose |
| --- | --- | --- |
| Source repository + commit | `shop-api` at `S2` | Trace back to the built code |
| Artifact reference/digest | Real image digest; lab uses `lab-record-v2` | Identify the selected product |
| Build/test evidence | Corresponding CI link | Verify the artifact passed required checks |
| Config repository + commit | `commerce-deploy` at `C3` | Reproduce release desired state |
| Application + destination | Prod app, specific namespace/cluster | Identify where it was deployed |
| Deployment result | Operation, observed revision, and runtime checks | Distinguish selected from successfully running |

In real Git, replace symbols with full identifiers and review/build URLs. You do not need to embed the entire record in annotations or ConfigMaps if the organization already has a traceability system; what must be preserved is the ability to link the identifiers accurately.

### 9.2. Roll Back Only What Needs to Be Reverted

If record v2 needs to roll back to v1 while prod's new `15s` timeout remains valid, create a configuration change returning the three version fields to `S1`, `lab-record-v1`, and v1 message; keep the `15s` timeout. Review the output, merge the new configuration commit, and sync the right app.

Reverting a Git commit is one way to generate a change, but the scope of the revert must be re-read. If the old commit simultaneously modified image, timeout, and policy, reverting the entire commit may undo parts you wanted to keep.

Do not reset/force-push a tracked branch just to make history look as if a release never happened. Record an auditable rollback change, and keep older artifacts retrievable for as long as needed. Reverting manifests does not automatically undo database migrations or volume data.

## 10. What If Shared Manifests Live Next to Source?

A team may keep a Helm chart or Kustomize base next to source to develop alongside the application, then publish or reference a controlled version from the configuration repository. That does not conflict with production configuration belonging to a different repository.

Distinguish between:

- **Reusable deployment structure:** Deployment templates, chart schemas, base manifests.
- **Per-environment choices:** Template/chart version, image digest, values/patches, destination, and sync policy.

For example, the chart is published from the source repository, while per-environment values live in the config repository. Argo CD supports multiple sources for an Application to use a chart together with values from Git. When using `spec.sources`, the singular `source` field is ignored; each source needs an appropriate revision. See [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Do not turn `sources` into a way of stuffing every microservice/repository into one giant Application. Application boundaries should continue to reflect lifecycle and destination management. ApplicationSet can generate multiple Applications when managing a set of apps.

If using remote bases/chart dependencies, control the secondary source's revision and Argo CD's access to it. Pinning a config commit while leaving the base tracking `HEAD` does not guarantee reproducing past output.

## 11. Secrets and Platform Configuration Should Not Be Mixed into Source

A private repository does not make plaintext secrets safe to commit. Git readers, history, mirrors, or CI logs can expose that content. Do not place kubeconfigs, Git tokens, registry credentials, or application secret values into sample configuration trees.

You can store declarations referencing an approved secret management system, or encrypted content managed with proper key management. Argo CD describes available approaches and recommends handling secrets at the destination cluster to minimize Argo CD's need to access secret values; see [Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

Similarly, Argo CD's repository read credentials and CI's PR write credentials are two different permission types. Argo CD typically only needs read access to the configuration source; the build bot may only need to create PRs within an allowed scope. Do not share a single organization admin token just to simplify every step.

## 12. How to Decide for Your System

Use the following table as decision questions, not a repository-counting formula:

| Practical need | Design preference |
| --- | --- |
| Small team owning source and lab environments | Can share a repo with clear paths and triggers |
| Multiple source repos assembled into one product | Product-level config repo makes the artifact combination visible |
| Production permissions vastly different from nonprod | Strengthen review/permission boundaries; consider a separate prod config repo |
| Multiple teams with different trust levels | Separate management scopes/repositories by trust domain |
| Multiple services needing coordinated config changes | Config monorepo can support shared review, still must evaluate deploy scope |
| Many independent services with few coupled changes | Per-team/service config can reduce conflicts and excessive permissions |
| Multiple places sharing one template | Version the template, keep environment selections explicit |
| Merely because folder count is growing | Not enough reason to split; revisit responsibilities and permissions first |

A decision should be documented concisely: which model is chosen, who owns source/config/bootstrap, which bots hold which permissions, how artifacts move from dev to prod, how traceability/rollback works, and what conditions will trigger further splitting. This is more useful than merely keeping a tidy directory tree.

## 13. Common Mistakes and Warning Signs

| Mistake | Symptom | Correction |
| --- | --- | --- |
| Argo CD pointed at wrong source repo/path | Source commits unexpectedly change app desired state or fail to render | Point to the right config source and verify the live spec |
| Image for all environments placed in base tracking same branch | Dev PR causes prod to also have an image diff | Separate release selection in overlays/values or managed snapshots |
| CODEOWNERS treated as documentation only | PRs modifying prod still merge without required review | Enable mandatory review policies and control bypasses |
| CI bot has direct write access to production | Build completion immediately changes prod desired state | Reduce permissions, use PRs and per-environment approvals |
| Config updated inside source triggers continuous builds | Many bot commits and redundant builds creating no new value | Split workflows/repos, filter triggers, and handle no-diff exits |
| Using mutable tags as the sole release identifier | Same YAML may pull a different image | Choose immutable artifacts and appropriate registry policies |
| Two repos with no traceability link | Cannot determine which source commit an image belongs to | Link source SHA, artifact, and config commit via build evidence |
| Promoting by rebuilding | Dev and prod run images with different contents despite same source SHA | Promote the exact tested artifact |
| Mixing bootstrap and workloads under recursive scan | Workload PRs can unexpectedly spawn Applications/AppProjects | Narrow `source.path`, separate ownership flows and permissions |
| Editing live Application directly to fix an incident | Configuration reverts after reconciliation | Fix the Git source that owns the Application/desired state |

## 14. Completion Criteria and Lab Cleanup

You complete the lesson when you can explain why you chose your repository boundaries and demonstrate the lab evidence:

- Source `S2` exists without editing config, and both environments remain on record `S1`.
- The dev PR switches only dev's record; prod remains unchanged even though it resolves the new config commit.
- The prod PR reuses the record/artifact accepted in dev and retains separate prod configuration.
- Changing the timeout requires only a config change, without a new source build.
- You can distinguish source SHA, artifact reference, and config SHA during a release investigation.
- Permission to edit source does not implicitly grant permission to change production desired state.

If cleaning up the lab, check what owns the Applications first to avoid having them recreated. Check finalizers and the delete command's cascade behavior, verify which ConfigMaps remain after removing the Applications, and then clean up only the resources owned by this exercise. Do not delete shared repository credentials or namespaces containing other resources. The Project should only be removed once no Applications use it.