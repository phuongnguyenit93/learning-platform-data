# Separating Platform Configuration Repositories from Application Repositories

Separating repositories separates permissions to modify the delivery system from permissions to modify workloads. Application teams can edit service manifests, values, or image versions without simultaneously being able to modify platform AppProjects, RBAC, cluster credentials, or ApplicationSets.

The boundary is meaningful when write permissions, reviews, automation credentials, and Argo CD policies all reflect that split. Simply creating two directories `platform/` and `apps/` in a single repository where everyone can write directly to every file does not create the same level of separation.

This lesson explains how to classify configurations, structure Git sources, connect Applications from the platform repo to the application repo, and organize promotions/rollbacks when changes span multiple repositories.

## 1. Distinguishing three repository types

| Type | Typical contents | Change cadence and ownership |
|---|---|---|
| Application source code | Source code, unit tests, Dockerfile, build configuration | Development team, build/test pipelines |
| Application deployment configuration | Workload manifests, Helm values, Kustomize overlays, per-environment images/digests | Application team and scoped release owners |
| Platform configuration | Argo CD configuration, AppProject/RBAC, Application/ApplicationSet, policies, and platform add-ons | Platform team and respective authorized owners |

The Argo CD documentation recommends considering separating Kubernetes configuration from source code to clarify change history and access permissions. Further separating **platform config** from **application config** in this lesson builds on the authorization and governance lifecycle needs of those two configuration groups. [Argo CD: Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

Not every service must have exactly three repositories. An organization may use an app-config monorepo for multiple services or multiple repos by governance domain. What must be clear is who can change what and what impact each change can cause.

### Do not classify solely by Kind

A NetworkPolicy may be enforced as a shared standard by the platform or managed by an application team within delegated permissions. A ServiceAccount/Role may serve a specific workload yet still require review for the permissions it grants. Shared CRDs and controllers typically have a different lifecycle from an application's custom resources.

Classify by responsibility, blast radius, and permissions required to manage them, rather than putting every YAML file into one repo just because they share a format.

## 2. Git edit permissions can become deployment permissions

If an Application tracks a branch and automated sync is enabled, a change pushed to that branch can become the desired state applied to the cluster. Therefore, merge permission into a config repo is part of release permission.

Both sides must be evaluated:

```text
Who can modify the Git source tracked by the Application?

Who can modify the Application itself, project, destination,
source, revision, and deployment policies?
```

A team allowed to edit workload configuration should not by default be able to choose a broader project or edit global RBAC. Separating the platform repo helps clarify the change flow on the second side.

Separate repos are also insufficient if a single CI token has write access to both repos, or if a group can bypass all review controls. You must inspect effective permissions of humans and automation, not just ownership lists in documentation.

## 3. Sample repository layouts

### Platform repository

```text
platform-config/
  clusters/
    training/
      projects/
        demo-team.yaml
      applications/
        demo-training.yaml
      platform-addons/
        ingress-controller.yaml
        policy-controller.yaml
    production/
      projects/
      applications/
      platform-addons/
  argocd/
    rbac/
    settings/
  policies/
  .github/
    CODEOWNERS
```

Platform files must be rendered/managed via the chosen mechanism; a directory tree alone does not make Argo CD automatically read every file. Each bootstrap/ApplicationSet/Application must point to the exact path it manages.

### Application configuration repository

```text
demo-app-config/
  apps/
    demo/
      base/
        deployment.yaml
        service.yaml
        kustomization.yaml
      overlays/
        development/
          kustomization.yaml
        production/
          kustomization.yaml
  environments/
    training/
      configmap.yaml
  .github/
    CODEOWNERS
```

This tree illustrates where configuration is stored. The lab below only uses a ConfigMap in `environments/training` so no real workloads or data need to be deployed.

### Link between the two repos

```mermaid
flowchart LR
    C[Application source code and CI] --> I[Built and verified image]
    I --> A[Application config repo]
    P[Platform config repo] --> D[Application and AppProject definitions]
    D -->|source repo/path/revision| A
    A --> R[Argo CD renders and reconciles]
    D --> R
    R --> K[Allowed workload namespace]
```

The platform repo defines “which Application runs from where, to where, under which project.” The application repo defines “what the desired workload for that Application is.” Both sides collaborate without needing the same write permissions.

## 4. Permissions and credentials matrix

| Principal | Source code repo | App config repo | Platform config repo | Argo CD/Kubernetes permissions |
|---|---|---|---|---|
| Application team | Per development scope | Propose/merge for assigned environments | Propose changes via platform flow if needed | get/sync or other scoped permissions |
| Build CI | Read source and produce artifacts | May open PRs to update versions if granted | No automatic governance edit permissions | Does not by default need cluster write credentials |
| Promotion automation | Read verified versions | Update exact section/environment | Only update pin/catalog when design requires | Least privilege for the specific task |
| Platform team | Does not need dev rights to every app to run platform | Support permissions per process | Manage policies, bootstrap, ApplicationSets, and system | Appropriate platform permissions |
| Argo CD | Read source if rendering | Read allowed repos/paths | Read platform repo if using GitOps for bootstrap | Destination credentials and separate policies |

Distinguish **Argo CD read Git credentials** from **CI write Git credentials**. Argo CD reading manifests does not mean it needs a token with push permissions to the repo. CI only updating a version file also does not mean it needs an Argo CD admin token or a cluster-admin kubeconfig.

For private repositories, credential templates can match by URL prefix and serve multiple repos. Thus, two differently named repos are not guaranteed to use differently scoped credentials. Inspect the scope of the actual token/SSH key/provider app and templates; AppProject source policy is a separate control layer. [Argo CD: Private Repositories — Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates).

Do not put plaintext bearer tokens, kubeconfigs, or client secrets in the platform repo just because it is private. The repo can hold references and secret integration configurations per design; secret management must be decided separately. [Argo CD: Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

## 5. Reviews and branch protections must be enforceable

One approach on GitHub is combining CODEOWNERS with rules requiring reviews/status checks. Example in the platform repo:

```text
* @example/platform-team
/clusters/production/ @example/platform-production
/.github/CODEOWNERS @example/repository-admins
```

In the application repo:

```text
* @example/app-maintainers
/apps/demo/overlays/production/ @example/app-release
/.github/CODEOWNERS @example/repository-admins
```

These are syntax examples, not real group names. CODEOWNERS identifies the required reviewers, while requiring approval before merge must be configured through the repository's corresponding mechanisms. GitHub documents requiring code owner reviews and branch protection separately. [GitHub: About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners), [GitHub: About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Check bypass permissions and permissions to modify the ownership/rule files themselves. Do not treat the existence of a CODEOWNERS file as proof that no one can write directly to the deployment branch.

With other Git providers, apply an equivalent model based on actual platform features. The intent to preserve is: an ordinary app change cannot modify platform policies, and a production change goes through the appropriate review flow.

## 6. Bootstrap objects carry special privilege

### Applications in the platform repo

An Application chooses project, source, destination, revision, and sync policy. Changing those fields can alter governance boundaries, not merely modify a business value of the application.

In this lesson's centralized model, the platform manages Application definitions. Application teams propose source/destination/project changes when needed via the platform flow; they can still edit workload manifests in the app repo within their granted scope.

If the organization needs self-service Applications in team namespaces, a suitable namespace/permission model must be designed. Moving an Application file into the app repo by itself does not create a controlled self-service mechanism.

### App of Apps

A parent Application can create child Applications. The parent's source repository therefore carries critical governance power, especially when it can select child projects. Argo CD documentation notes App of Apps is an admin-level tool and emphasizes reviewing the `project` field. [Argo CD: Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

Do not point a privileged root bootstrap at a directory where any app developer can make arbitrary changes. Nor should you place a root bootstrap inside a workload path with overly broad glob/recurse settings that could turn a new file into unintended governance configuration.

### ApplicationSet and generator sources

An ApplicationSet can generate a large number of Applications. If the template allows project or destination to come from data editable by others, write access to the generator source can impact governance.

One way to narrow scope in a suitable model is keeping critical boundary fields fixed/controlled in the template while letting app data supply only accepted fields. Even then, review generator source scope, output count, and Application deletion behavior. [Argo CD: ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Do not protect only the ApplicationSet file while ignoring the repo containing generator files. The data source is also an input with power to affect behavior.

## 7. Choosing how to track versions between the two repos

### Tracking the app-config branch

```yaml
source:
  repoURL: https://git.example.com/demo/demo-app-config.git
  targetRevision: main
  path: apps/demo/overlays/development
```

A change merged into `main` can be seen by the Application without modifying the platform repo. This model reduces steps for routine app changes, but merge permission on the tracked branch/app path becomes part of the permission to change that environment.

### Pinning the app-config commit in the platform repo

```yaml
source:
  repoURL: https://git.example.com/demo/demo-app-config.git
  targetRevision: <chosen commit SHA>
  path: apps/demo/overlays/production
```

The bracketed string is a placeholder to replace with a real SHA, not a valid literal revision to apply as-is. With pinning, app-config changes are not deployed until the Application moves to the chosen commit. The platform repo or a release catalog has an explicit pin-update step.

| Tracking approach | Who decides the deployed desired revision? | Considerations |
|---|---|---|
| Branch | People/processes merging commits to the tracked branch, plus sync policy | Review scope and merge permissions must match the environment |
| Commit pin | People/processes updating the Application/catalog ref | Adds a promotion step; avoid turning platform into an unnecessary bottleneck |
| Tag/version | Depends on actual semantics and tag/artifact protection | Do not assume all tags are immutable if the system allows overwriting |

This is a release governance choice with no single answer for every environment. Development may track a branch, production may pin commits; or production may use a protected branch and production reviews in the app-config repo if that is the chosen model.

### Dependencies must be sufficiently reproducible

Pinning the app repo commit may not make the entire output immutable if that repo uses remote bases or floating dependencies. Argo CD documentation gives examples of manifests changing meaning when upstream Helm/Kustomize sources change without your Git changing. [Argo CD: Ensuring manifests at Git revisions are truly immutable](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/#ensuring-manifests-at-git-revisions-are-truly-immutable).

Specify chart versions, remote base revisions, and how artifacts/images are retained per workflow. Separating repos must be paired with dependency management, rather than creating a web of references to `main` everywhere and calling it a locked release.

## 8. Multiple sources do not replace governance boundaries

An Application can use multiple sources, such as a platform-selected chart and values in an application repo. This feature combines outputs into **one Application**, rather than creating two independent permission zones inside it. [Argo CD: Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

When using it:

- Inspect all sources/refs and the combined resource set.
- Identify who can change the chart, values, overrides, and revisions.
- Check which functional/permission parts of the chart can be altered by values.
- Investigate resource identity collisions across sources; do not use overrides as an ambiguous ownership mechanism.

Do not bundle all platform add-ons and independent apps into a single multi-source Application just to have one Sync button. They have different lifecycles, governance permissions, and deletion plans.

## 9. Hands-on with two repositories and a ConfigMap

The lab uses a platform repo holding AppProject/Application and an application repo holding a ConfigMap. It demonstrates linking via source URL/path and proves app changes do not require editing platform policies.

You do not need to create new hosted repositories for this lesson if a matching lab environment already exists; prepare two authorized repositories and appropriate read credentials. Do not include real Secrets or workloads. The namespace `repo-split-lab` is pre-provisioned by the platform, not managed by the lesson's Application.

### 9.1. Application repository

Example repo:

```text
demo-app-config/
  environments/
    training/
      configmap.yaml
```

Contents of `environments/training/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: repo-split-demo
  namespace: repo-split-lab
  labels:
    training.example.com/lab: repository-split
data:
  message: "baseline from application configuration repository"
```

Commit/push to the `main` branch of the app repo using the lab Git workflow. Record the baseline commit. If you only push to a feature branch not tracked by the Application, do not expect `main` to pick up that change automatically.

### 9.2. Project in the platform repository

`clusters/training/projects/demo-team.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: demo-team
  namespace: argocd
spec:
  description: "Separate application desired state from platform governance"
  sourceRepos:
    - https://git.example.com/demo/demo-app-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: repo-split-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
  roles:
    - name: deployer
      groups:
        - org:demo:developers
      policies:
        - p, proj:demo-team:deployer, applications, get, demo-team/*, allow
        - p, proj:demo-team:deployer, applications, sync, demo-team/*, allow
```

Replace URLs and groups with the prepared lab environment values. Group mappings do not create users; if testing with a platform admin account, do not use that result to represent developer permissions.

The project only allows the app repo as the workload source, the dedicated destination namespace, and the ConfigMap kind. The platform repo holds the project object, but does not automatically need to be added to `sourceRepos` of this **workload project**; platform bootstrapping is a separate management flow.

### 9.3. Application in the platform repository

`clusters/training/applications/demo-training.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: demo-training
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: demo-team
  source:
    repoURL: https://git.example.com/demo/demo-app-config.git
    targetRevision: main
    path: environments/training
  destination:
    server: https://kubernetes.default.svc
    namespace: repo-split-lab
  syncPolicy: {}
```

The Application sits outside the workload path. The baseline disables automated sync so each step is easy to observe. The lab uses the cluster hosting Argo CD as the destination; if using a remote cluster, substitute the registered server URL and corresponding target context.

Commit these two files via the platform Git repo. The lesson uses controlled bootstrap via Kubernetes CLI; do not add a root App of Apps or ApplicationSet just to deploy a single lab object.

### 9.4. Bootstrap exactly the two platform objects

Commands use Bash; set absolute paths to the two actual lab working copies:

```bash
PLATFORM_REPO=/work/platform-config
APP_CONFIG_REPO=/work/demo-app-config
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
APP=demo-training

kubectl --context "$TARGET_CONTEXT" get namespace repo-split-lab

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f "$PLATFORM_REPO/clusters/training/projects/demo-team.yaml"

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f "$PLATFORM_REPO/clusters/training/applications/demo-training.yaml"
```

The person performing bootstrap must have appropriate permissions for the management namespace. Do not grant this permission to developers just so they can edit a ConfigMap.

Inspect the Application and rendered manifests:

```bash
argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app manifests "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Expect the source to be the app repo, path `environments/training`, project `demo-team`, destination `repo-split-lab`, and only the ConfigMap rendered. A diff with changes may return a non-zero exit code; read the output to distinguish it from repository/render errors.

### 9.5. Sync baseline

```bash
argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n repo-split-lab \
  get configmap repo-split-demo -o yaml
```

Record the baseline message, ConfigMap UID, and synced revision. Do not enable prune, force, or replace; a lab ConfigMap does not need those options to prove repository linking.

Inspect the live project in the management cluster to confirm configuration was applied from the platform source:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get appproject demo-team -o yaml
```

### 9.6. Modify only the app repo

Update the message in `APP_CONFIG_REPO/environments/training/configmap.yaml`:

```yaml
data:
  message: "updated through the application configuration workflow"
```

Push through the app repo's commit/review/push flow without touching the Application or project in the platform repo. Refresh/diff the Application to see the new revision, then manually sync.

```bash
argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n repo-split-lab \
  get configmap repo-split-demo -o yaml
```

Expect the new message to be applied, the UID preserved, and the project policy unchanged. The platform repo needs no new commit because the baseline Application tracks the app repo's `main` branch.

If the Application pins a SHA, the outcome differs: the ref must be updated via the chosen promotion flow. Do not manually edit the Application file outside its management source and forget to record it in the platform repo.

### 9.7. Check permission boundaries with a developer session

If an SSO lab session representing the developer group is available, inspect the principal and query permissions:

```bash
argocd account get-user-info --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications demo-team/demo-training \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i update applications demo-team/demo-training \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i update projects demo-team \
  --argocd-context "$ARGO_CONTEXT"
```

Under the minimal role, the developer can sync but cannot update the Application/project from this role. Global/default policies or other groups can grant additional permissions, so inspect effective permissions. Also verify on the Git provider that developers cannot merge/bypass platform policies outside the design.

If no developer session is available, note the verification limitation rather than using admin and inferring all roles are correct. `can-i` checks evaluate authorization decisions, not every runtime sync condition.

### 9.8. Negative design cases

Do not apply the following invalid manifests to a live cluster. State the layer that must block them in the model:

| Out-of-design change | Layer that must block / require appropriate review |
|---|---|
| App repo adds an AppProject to expand its own permissions | Resource/destination policy and bootstrap governance permissions |
| Developer changes `spec.project` to a broad project | Application edit permissions and platform repo source |
| App CI uses a token to edit global RBAC | Git credential scopes and API/management source permissions |
| AppSet takes an arbitrary project from a team-editable file | Template controls and generator source governance |
| Updating a branch-tracked remote base changes all apps at once | Version/dependency policy and rendered output review |

Renaming directories is not enough to address these paths; boundary-enforcing policies and credentials are needed.

### 9.9. Lab cleanup

You may keep the setup for further study. If cleaning up, verify the Application only manages the lesson's ConfigMap, then delete with cascade per lab procedures. Afterward, handle the Application/project manifests in the platform repo and app path according to defined ownership.

Do not merely delete the Application file from the platform repo and conclude the ConfigMap is gone; the outcome depends on bootstrap/prune/finalizer mechanisms. Do not delete a namespace provisioned by another process as a cleanup shortcut.

Include in the report: both repositories/refs/paths, baseline and app-change commits, bootstrap source, destination, before/after UID and message, and developer permission verification.

## 10. Promotion and cross-repository changes

Two repositories do not share an automatic atomic Git transaction. States can exist where the platform has changed while the app has not, or the app has a new commit while the pinned ref has not yet been updated.

A promotion flow can look like:

```text
Build and verify artifact
    -> app-config PR updates version/digest for development
    -> environment verification
    -> production promotion PR or revision pin update
    -> reconciliation and serving verification
```

When a platform dependency changes, add compatibility conditions:

```text
Prepare compatible platform controller/API/policy
    -> confirm readiness
    -> enable app to use new capability
    -> remove old component when no consumers remain
```

Do not treat sync waves inside one Application as a transaction coordinating all Applications and repositories. When CRDs/controllers and custom resources live on different lifecycles, verify API and actual readiness before dependent actions.

To avoid bottlenecks, routine app changes can stay in the app-config repo and only require platform review when platform boundaries/dependencies change. If production requires platform-controlled revision pins, standardize promotion automation instead of having operators manually edit SHAs without audit trails.

## 11. Rollback to the exact source that changed

| Change type | Source to inspect first |
|---|---|
| Only app message/image/values changed | App-config commit and tracked Application revision |
| Source/path/project/destination changed | Application manifest or catalog in platform repo |
| AppProject/RBAC changed | Platform governance source and affected Applications |
| Shared chart/base changed | Dependencies/versions and related consumers |
| Application data changed | Data recovery mechanism, not just reverting YAML |

For the ConfigMap lab, you can create a new commit reverting the identified app change, then sync normally. If the Application still pins another commit, reverting only the app repo branch does not change the desired revision.

Do not roll back every repo to “the same timestamp” without checking compatibility. A platform rollback can affect many Applications; an app rollback might be incompatible with a downgraded API/controller. State clearly which state needs recovery and the expected evidence.

Keep two kinds of trails:

- Decision trail: chosen PR/review/ref/version.
- Execution trail: synced revision, operation result, live resources, and serving checks.

Git shows intent was recorded; it does not prove the cluster reached that state.

## 12. When to use a monorepo or split further?

| Option | Justified when | What must be addressed |
|---|---|---|
| One repo with clear partitions | Shared trust domain, enforceable path/review controls, and CI | Do not treat directories as default access controls |
| Separate platform repo, app-config monorepo | Many apps share management flows while governance must be separated | Per-app/environment ownership, CI/render impact, and bot scopes |
| Separate platform repo, multiple app repos | Teams/lifecycles/write permissions need greater independence | Standardizing promotion, dependencies, and inventory |
| Separate production config repo | Dedicated merge permissions/credentials/release schedule needed | Avoiding config drift and defining source of truth per environment |

No directory structure replaces understanding trust boundaries. Too many repositories increase coordination and duplication; too few repositories can bundle permissions and history undesirably. Choose based on permissions to enforce, change lifecycles, and operational capacity.

## 13. Check your understanding

**1. Does creating two directories, platform and apps, automatically separate write permissions?**

No. Repository/path permissions, review/rules, and automation credentials are required to enforce that split.

**2. Why do Applications often belong in the platform repo in this model?**

Because they select project, source, destination, revision, and sync policy—fields that can alter management scope. This is a governance choice, not a requirement that every organization use the same directory tree.

**3. The app repo has a new commit, but the Application pins an old SHA. Is Argo CD failing to detect Git?**

Not necessarily. The desired revision remains the selected SHA; a promotion/ref-update step is needed per design.

**4. Two separate repos using a single CI token that writes everywhere—have good credential boundaries been created?**

Not yet. The token's scope could allow the app pipeline to modify platform configuration; permissions must be scoped per purpose.

**5. Does multiple sources turn a platform-sourced chart and an app-sourced values file into two independent permission zones?**

No. They are combined within a single Application; change permissions and combined outputs must be evaluated as a whole.

**6. Does reverting app Git alone restore all data or platform policy changes?**

No. The exact source and state that changed must be addressed, along with data recovery mechanisms where applicable.

An effective repository split clarifies who can change workloads, who can change delivery mechanisms, and which management source each change passes through. When Git permissions, Argo CD permissions, credentials, and promotion workflows all match that model, separation reduces confusion and keeps change scope verifiable.