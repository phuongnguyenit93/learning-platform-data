# Separating Configuration Repository Write Access from Cluster Administration

A CI job that needs to propose a new image or configuration does not necessarily need a kubeconfig, an Argo CD admin token, or `cluster-admin` privileges. With GitOps, the job can open a pull request against the configuration repository; once the change is approved, Argo CD uses its own identity to reconcile the cluster.

Separating permissions this way distinguishes who proposes, who approves, and who executes. However, write access to a source trusted by Argo CD still exerts indirect influence over the cluster. This lesson establishes the boundary between Git, the Argo CD API, and the Kubernetes API, then walks through a CI workflow that interacts only with Git while Argo CD handles deployment.

## 1. Three Distinct Permission Domains

| Domain | Example Permissions | Impact |
| --- | --- | --- |
| Git server | Read repository, push branches, open PRs, merge main branch | Modify source contents or propose changes |
| Argo CD API | Get Application, sync, update source/destination, manage projects/clusters | Control Argo CD behavior and management scope |
| Kubernetes API | Get/create/update resources, manage RBAC/CRDs/Namespaces | Directly read or modify the cluster per RBAC |

A credential in one domain does not automatically work in the other two. A Git token is not a Kubernetes token; an Argo CD project role token is not a kubeconfig. Yet they can end up inside the same job if permission design is overly broad.

A job that only creates PRs should be granted only the permissions needed for Git. Add Argo CD API permissions only when there is a specific requirement such as fetching live status or executing a designed sync step. Cluster administration privileges belong to platform management workflows and should not come bundled by default with build/release jobs.

## 2. Identity Assignment Model

```mermaid
flowchart LR
    C[CI: Git proposal identity] --> P[Config branch and pull request]
    P --> R[Authorized review and merge]
    R --> G[Official config branch]
    G --> A[Argo CD: source read access]
    A --> K[Controller: separate Kubernetes identity]
    K --> W[Resources at allowed destination]
    O[Platform admin] --> S[Project Application cluster credentials]
    S --> A
```

A reference matrix:

| Identity | Required Permissions | Permissions Not to Grant Without Need |
| --- | --- | --- |
| Untrusted PR test CI | Read source and run tests in appropriate environment | Write official config, publish official artifacts, deploy |
| Trusted build CI | Read source, publish allowed artifacts per registry policy | Cluster admin, modify AppProject |
| Config proposal bot | Read config, push proposal branch, create/update PR | Bypass review/merge, edit control repository |
| Reviewer / release owner | Approve changes per environment | Admin rights across all clusters just to review |
| Argo CD Git reader | Read sources required for rendering | Write to repository unless architecture requires it |
| Cluster reconciliation controller | Kubernetes permissions scoped to approved deployment | Automatic cluster-admin for every environment |
| Observer CI (if needed) | Get specific Application via Argo CD API | Update app, override manifest, edit project/credentials |

With automated sync, CI can finish its part with a commit/PR without calling the Argo CD API to deploy. See [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 3. Git Write Access Is Still Part of Deployment Power

If someone can write directly to the branch that an auto-sync Application tracks, they can alter the desired state without clicking sync. Therefore, "having no kubeconfig" does not mean "unable to affect the cluster."

The Argo CD documentation notes that compromising write access to a trusted repository can lead to image swaps or resource removal for pruning. See [Security: Unauthorized Deployments](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#unauthorized-deployments).

The entire chain must be protected:

1. Which job receives Git write credentials?
2. Which repositories/branches can the credentials write to, and can they bypass policy?
3. Which changes require review before entering the official source?
4. Which source/path/revision does the Application track?
5. Which resources do the Project and Kubernetes RBAC allow modifying?
6. Do the job or controller hold any other implicit credentials or permissions?

A PR that only updates an image has a different scope from a PR that can modify an Application, AppProject, or cluster registration. Separating workload sources from control sources is one way to express this boundary. If sharing a repository, equivalent enforcement policies must exist; directory names do not automatically create ACLs.

## 4. Designing Git Credentials for CI

### 4.1. Repository Scope and Purpose

The proposal bot should only access the repositories it needs to update, using a service identity with a clear owner and lifecycle. Grant branch/PR creation permissions at the Git platform level, while merge or bypass permissions are governed by environment policy.

On GitHub, a GitHub App installation access token is scoped to specific repositories and the permissions granted to the installation. This is one option for clearly scoped automation; see [Authenticating as a GitHub App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation).

Do not default to using an organization administrator's personal token for cloning, pushing, merging, and deploying. For other providers, choose a verified, appropriately scoped automation identity mechanism.

### 4.2. Argo CD Read Credentials Differ from Bot Write Credentials

Argo CD typically only needs read access to a repository to render manifests. The bot needs write access to submit proposals. Use separate credentials so you can revoke or rotate one side without inadvertently granting source write access to a read-only component.

An SSH deploy key can be attached to a specific repository, but write access is not a path-scoped permission. GitHub describes the characteristics and limits of deploy keys in [Managing deploy keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys). Evaluate the actual permissions of your chosen mechanism instead of assuming from the name "deploy key" that it can only edit a single image file.

### 4.3. Branch Protection and Review

A bot permitted to push branches does not need permission to push directly to `main`. Configure required checks/reviews and control bypasses in the Git system. On GitHub, branch protection supports pre-merge requirements; see [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

If you want to restrict a bot to changing only certain fields, inspect the diff/manifest and enforce corresponding review/policy mechanisms. Standard repository write tokens do not equate to an ACL for a single YAML path. Never describe an unenforced convention as a permission guarantee.

## 5. AppProject and Cluster RBAC Complement Git Permissions

An AppProject can restrict source repositories, destinations, and kinds. For workloads managing only namespaced resources, do not open access to the Argo CD namespace or all cluster-scoped resources. See [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

However, an AppProject does not replace Kubernetes RBAC, admission control, or namespace design. Specifically, permission to create Pods/workloads can indirectly allow using Secrets, volumes, or ServiceAccounts in that namespace. Do not conclude that "without permission to get Secrets, a workload cannot access secrets." See [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#workload-creation).

A project that only allows Deployments in a namespace containing a powerful ServiceAccount still requires careful evaluation. Isolate sensitive namespaces/credentials, and restrict service accounts and workload policies to actual needs.

In the lab below, the project allows only ConfigMaps so we can observe the permission flow without creating Pods or attaching application credentials. This illustrates the boundary, not a sufficiently privileged template for every production application.

## 6. Checking Implicit Runner Permissions

Omitting `KUBECONFIG` in a pipeline does not prove a job lacks cluster privileges. A runner might inherit:

- A kubeconfig in the home directory of the runner's user account.
- A mounted ServiceAccount token when the runner/job runs inside Kubernetes.
- A cloud identity allowed to fetch credentials or access the cluster.
- Leftover credentials from a previous job on a reused runner.
- A container runtime socket or host privileges that can reach credential storage.
- Argo CD, Git, or registry tokens in environment variables or files the job does not actually need.

Do not dump the entire environment, home directory, or Secrets into logs to audit this. Inspect runner configurations, lists of granted secrets, identity bindings, and check for expected presence without printing values.

If a runner Pod does not need the Kubernetes API, disable automatic token mounting with `automountServiceAccountToken: false` and avoid attaching unnecessary bindings. This alone is not a guarantee that no other credentials exist; see [Configure Service Accounts](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#opt-out-of-api-credential-automounting).

Jobs testing untrusted PR code must be separated from jobs receiving write credentials. Even a "render manifest" step can execute tools/plugins or read content controlled by the PR author, so the test execution environment's permissions must also be constrained.

## 7. Lab: CI Only Opens a PR, Argo CD Deploys

### 7.1. Two Repositories, Two Execution Environments

Use two separate lab repositories:

| Repository | Contents | Who Can Write? |
| --- | --- | --- |
| `ci-boundary-workload` | Desired ConfigMap for staging lab | Bot can create branches/PRs; merged per review policy |
| `ci-boundary-control` | AppProject and Application | Platform administration team |

Illustrative URLs:

```text
https://git.example.com/team/ci-boundary-workload.git
https://git.example.com/platform/ci-boundary-control.git
```

Execution environments:

- **Lab admin session:** holds Kubernetes/Argo CD contexts for seeding and observation.
- **Proposal CI job/session:** holds only the required Git permissions for the workload repo, with no Argo CD/Kubernetes credentials and no other inherited runner privileges.

If you run both parts inside the same admin shell and simply avoid typing `kubectl` during the Git part, you have only proven your procedure skips Kubernetes commands—not that credentials are separated. Permission evidence must come from actual identity/runner configuration.

Lab values:

| Component | Value |
| --- | --- |
| Admin Kubernetes context | `gitops-lab` |
| Argo CD namespace | `argocd` |
| Admin Argo CD CLI context | `lab-control` |
| Workload namespace | `ci-boundary-staging` |
| Project | `ci-boundary` |
| Application | `ci-boundary-staging` |

You need a running Argo CD instance, both repositories created, branch review policies configured, and credentials provisioned outside Git via platform mechanisms. Replace URLs/contexts with real values and use a test namespace not owned by another system.

### 7.2. Initial Workload Source

In the `ci-boundary-workload` repository:

```text
apps/demo/staging/
└── release-record.yaml
```

`apps/demo/staging/release-record.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: release-record
  labels:
    learning.example.com/lab: ci-permission-boundary
data:
  environment: staging
  release: v1
  buildId: initial
```

This is a mock release record containing no secrets and builds or runs no images. Commit/review/merge/push the initial state following your workload repo process.

### 7.3. Admin-Owned Control Source

In the `ci-boundary-control` repository, create `project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: ci-boundary
  namespace: argocd
spec:
  description: Lab CI proposes Git, Argo CD reconciles workload
  sourceRepos:
    - https://git.example.com/team/ci-boundary-workload.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: ci-boundary-staging
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Create `application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: ci-boundary-staging
  namespace: argocd
spec:
  project: ci-boundary
  source:
    repoURL: https://git.example.com/team/ci-boundary-workload.git
    targetRevision: main
    path: apps/demo/staging
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: ci-boundary-staging
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - FailOnSharedResource=true
```

Use real URLs. `enabled` requires an Argo CD version supporting that field; verify your installed CRD/configuration. The example enables auto-sync so CI does not need to call a deploy API, while leaving automated prune disabled in the lab. Disabling automated prune does not prevent all manual or cascading deletions.

Argo CD is granted **read** credentials for the workload repository through platform mechanisms. CI needs no access to the control repository and receives no controller credentials. `https://kubernetes.default.svc` selects the cluster hosting Argo CD in this lab.

### 7.4. One-Time Admin Seed

In the admin session, verify the context and namespace name, then create the lab scope:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace ci-boundary-staging
```

If it already exists, check ownership/contents before reusing; do not delete it just to re-run the sample command. After reviewing/committing/pushing the control config, from the control repo checkout:

```powershell
kubectl --context gitops-lab -n argocd apply -f project.yaml
kubectl --context gitops-lab -n argocd apply -f application.yaml
```

If another system already owns AppProjects/Applications, place these in that system's source instead of performing competing applies.

Observe initial auto-sync using the admin identity:

```powershell
argocd app get ci-boundary-staging --refresh --argocd-context lab-control
argocd app wait ci-boundary-staging --sync --timeout 180 --argocd-context lab-control
kubectl --context gitops-lab -n ci-boundary-staging get configmap release-record -o jsonpath='{.data}'
```

The result must show `environment=staging, release=v1, buildId=initial`. The desired inventory contains only the ConfigMap in the proper namespace; resolve any source/permission errors at the right layer before testing the CI job.

## 8. CI Job Proposing Configuration Without Cluster Access

### 8.1. Job Contract

Before running, runner and Git administrators verify:

| Capability | Desired State in Proposal Job |
| --- | --- |
| Read workload repository | Yes |
| Push proposal branch and create PR | Yes, per Git server permissions |
| Direct write / bypass main branch | Not granted in lab model |
| Write control repository | No |
| Argo CD API credentials | No |
| Kubernetes/cloud credentials with cluster rights | No |
| Registry credentials unrelated to this operation | No |

You cannot prove these purely by reading a script snippet. You must verify app/token permissions, repository access, branch policies, the list of secrets injected into the job, and actual runner/identity settings.

With GitHub Actions, `GITHUB_TOKEN` has configurable permissions; using an action also requires assessing what tokens/secrets it can access. See [Use GITHUB_TOKEN for authentication](https://docs.github.com/en/actions/tutorials/authenticate-with-github_token). Do not assume a repository's default token can write to another repository, or that it is read-only just because the workflow omits explicit permissions.

### 8.2. Operations Inside the Job's Git Workspace

Use credentials injected by CI through the appropriate mechanism; do not embed tokens in remote URLs or echo them to logs. Inside the Git-only job:

```powershell
git clone https://git.example.com/team/ci-boundary-workload.git
git -C ci-boundary-workload switch -c propose/staging-build-1042
```

Use the real URL. Branch from the latest verified target branch state; if CI pre-populates a checkout, use that checkout instead of cloning over an existing directory.

The job updates strictly `apps/demo/staging/release-record.yaml` to:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: release-record
  labels:
    learning.example.com/lab: ci-permission-boundary
data:
  environment: staging
  release: v2
  buildId: build-1042
```

In a real pipeline, use a structure-aware YAML processor or controlled tool, target the exact kind/name/path, and inspect the diff. Build/release inputs must be validated against a contract; never interpolate arbitrary strings from PRs directly into shell commands or control manifests.

Verify, then commit and push:

```powershell
git -C ci-boundary-workload diff --stat
git -C ci-boundary-workload diff -- apps/demo/staging/release-record.yaml
git -C ci-boundary-workload diff --name-only
git -C ci-boundary-workload add -- apps/demo/staging/release-record.yaml
git -C ci-boundary-workload commit -m "Propose staging release build 1042"
git -C ci-boundary-workload push -u origin propose/staging-build-1042
```

Commit author name and email can be configured for the bot per platform conventions, but they are not authentication proof. The Git server identity granted push rights and audit events reveal which credential performed the action.

The job creates or updates a PR via the Git server API/tool using its granted permissions. The proposal description should state the environment, path, before/after values, related source/build, and verification method. No `kubectl apply`, no `argocd login`, and no cluster credentials are needed to open this PR.

If automation only pushes a branch without opening a PR as contracted, the proposal task is incomplete. In the lab, you may open the PR via the UI using an authorized bot/user to observe the flow, but distinguish which parts are genuinely automated.

### 8.3. Before Merge, Live Remains v1

While the PR is unmerged into `main`, the administrator observes from the separate admin session:

```powershell
argocd app get ci-boundary-staging --refresh --argocd-context lab-control
kubectl --context gitops-lab -n ci-boundary-staging get configmap release-record -o jsonpath='{.data}'
```

The result must remain v1/initial if `main` has no other changes. The Application tracks `main`, not the `propose/...` branch. The bot successfully pushing a branch does not mean it has permission to deploy a new desired state.

If live is already v2 before merge, inspect the Application source/revision, branch policy, manual operations, and any other sources that might own the resource. Do not simply assume auto-sync watches every branch in the repository.

## 9. Approved Merge, Argo CD Deploys with Its Own Identity

A reviewer checks the diff, CI status, and data scope, then merges via the main branch process. In the lab, the bot credential cannot bypass this step.

After merge, the administrator determines the actual config commit on `main`. A merge/squash SHA can differ from the PR head, so verify against Git server info rather than taking a feature branch SHA and assuming it is the deployed commit.

Observe auto-sync:

```powershell
argocd app get ci-boundary-staging --refresh --argocd-context lab-control
argocd app wait ci-boundary-staging --sync --timeout 180 --argocd-context lab-control
kubectl --context gitops-lab -n ci-boundary-staging get configmap release-record -o jsonpath='{.data}'
```

The expected result is `environment=staging, release=v2, buildId=build-1042`. Inspect the desired/observed revision and operation to tie the change to the exact config commit:

```powershell
$app = argocd app get ci-boundary-staging --refresh --argocd-context lab-control -o json | ConvertFrom-Json
[pscustomobject]@{
  Repository = $app.spec.source.repoURL
  Tracking = $app.spec.source.targetRevision
  Path = $app.spec.source.path
  Server = $app.spec.destination.server
  Namespace = $app.spec.destination.namespace
  ComparedRevision = $app.status.sync.revision
  Sync = $app.status.sync.status
  Operation = $app.status.operationState.phase
}
```

If the branch has multiple concurrent commits, check what the observed revision contains before attributing the outcome solely to this PR. Do not use a stale Synced status as proof of a new change.

The key point to prove is that the Git job did not call the Kubernetes or Argo CD APIs to deploy; execution was performed by the controller using its own identity after the official desired state changed. This conclusion holds only when actual runner/permission settings were verified beforehand.

## 10. Where Should Authorization Evidence Be Stored?

A traceability chain can include:

| Layer | Appropriate Evidence |
| --- | --- |
| CI | Job identity, workflow version, granted secrets/permissions by name/scope, sanitized action logs |
| Git | Push/PR/merge actor, head/base/merge commit, reviews/checks, and branch policies |
| Argo CD | Application/project/destination, processed revision, operation, and relevant audit/API events |
| Kubernetes | Controller identity in audit logs if available, resource identity, and changed contents |
| Runtime | Lab ConfigMap data; for real workloads, corresponding rollout/health/business checks |

You do not need to print tokens, private keys, kubeconfigs, or full environments to generate evidence. Granted secret names do not prove their contents are secure, but they allow inventorying without exposing credentials.

A commit authored by `ci-bot` does not prove the bot has only Git permissions. A log without `kubectl` commands does not prove the runner lacks an administrative cloud role. Combine activity history with verified permission and identity configurations.

## 11. If CI Only Needs to Observe Argo CD

The Git-only flow above needs no Argo CD token. If there is a requirement to fetch live status in a separate job, you can grant API access scoped to the specific app rather than giving CI a kubeconfig.

### 11.1. Get Role for One Application

In the admin-owned control source, the role snippet added to the existing AppProject `spec` can be:

```yaml
roles:
  - name: ci-observer
    description: Read-only access to the lab Application status
    policies:
      - p, proj:ci-boundary:ci-observer, applications, get, ci-boundary/ci-boundary-staging, allow
```

This is a configuration snippet to merge into the full reviewed project, not a stripped-down AppProject replacing all existing sources/destinations/kinds. The lab keeps Applications in the Argo CD installation namespace; if using Applications in any namespace, verify the corresponding policy object format.

A project role token carries permissions per the role's policies. Changing policies or revoking tokens affects token usability; manage expiration and ownership. See [Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

### 11.2. Verifying Effective Permissions Using the Exact Identity

In an isolated observer job/shell, the platform supplies `ARGOCD_SERVER` and `ARGOCD_AUTH_TOKEN` via an appropriate secret mechanism, along with required TLS trust. Do not echo values and do not use an already-logged-in admin session to test in place of the observer.

You can query permissions without performing mutations:

```powershell
argocd account can-i get applications ci-boundary/ci-boundary-staging
argocd account can-i sync applications ci-boundary/ci-boundary-staging
argocd account can-i update applications ci-boundary/ci-boundary-staging
argocd account can-i update projects ci-boundary
```

With a properly restricted observer configuration, `get` should be allowed, while `sync`, `update` app, and `update` project should be denied. Then read the app:

```powershell
argocd app get ci-boundary-staging -o json
```

`can-i` evaluates effective permissions without attempting to modify or delete resources; see [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Account for global/default roles, OIDC groups, and all inherited policies. Writing a role with only `get` does not guarantee the actual identity is not granted `sync` from elsewhere. If effective permissions are broader than intended, fix the policy source granting the excess access and re-test.

Do not grant observers access to view all projects, clusters, or repositories. Also avoid placing plaintext sensitive data in Application values or manifests while expecting API readers not to see it.

## 12. If a Job Must Execute Sync

Some workflows require a dedicated deployment job after a merge is approved. You can grant Argo CD permissions scoped to the app without giving the job administrative Kubernetes access.

Example role for this need, added only when the workflow is explicitly designed:

```yaml
roles:
  - name: ci-sync
    description: Read and sync only the lab Application
    policies:
      - p, proj:ci-boundary:ci-sync, applications, get, ci-boundary/ci-boundary-staging, allow
      - p, proj:ci-boundary:ci-sync, applications, sync, ci-boundary/ci-boundary-staging, allow
```

Keep observer and sync roles as separate identities/scopes when responsibilities differ. A sync role does not need permission to edit projects, register clusters, or update sources/destinations just to trigger an allowed operation.

However, sync is a consequential deployment permission. Consider pruning, the resource types the app manages, and the ability to pick different revisions. Do not interpret "not cluster-admin" as "incapable of major impact."

### 12.1. Be Careful with Revision and Override

Argo CD provides an `override` privilege to allow syncing different contents/revisions under supported mechanisms. As of v3.2, `application.sync.requireOverridePrivilegeForRevisionSync: "true"` can require override when passing a revision to sync; this flag defaults to false per current documentation.

Therefore, withholding `override` does not automatically guarantee that an identity with `sync` can only sync the merged branch head on every installation. Platforms must check their version, flags, and effective policies, and design how allowed snapshots are selected. See [RBAC Configuration: override action](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action).

Do not grant broad override just to get a pipeline past a permission error. When the goal is to let approved Git state govern deployments, a flow that withholds API sync from proposal jobs is usually easier to control.

### 12.2. Authentication Is Not Authorization

You can use project role tokens or an OIDC/token-exchange approach compatible with your configured system. Tokens must have proper issuer/audience/claim mappings and policies; do not assume every OIDC token from CI is accepted by Argo CD or receives the same permissions.

Argo CD documents headless options in [CI/CD Pipeline Authentication](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#cicd-pipeline-authentication). Choose a mechanism with appropriate expiration, revocation, and auditing; do not substitute a long-lived admin token.

`argocd --core` uses Kubernetes credentials/in-cluster identity directly instead of the normal API auth flow. This is not a way to "skip the Argo CD token while keeping the same boundary" if it requires giving the job a kubeconfig. For this lesson's goal, avoid shifting broad privileges from one credential form to another without shrinking scope.

## 13. Rules for Production Pipelines and Runners

### 13.1. Separate Jobs by Trust Level

A workable structure:

```text
Untrusted PR:
  check source/config with least privilege, no write/deploy credentials

Build from trusted source:
  test + build + publish to strictly scoped registry

Config proposal:
  receive valid artifact + open PR in allowed config repo

Change approval:
  review/checks/merge per environment policy

Reconciliation:
  Argo CD executes, or dedicated narrowly scoped sync job if needed

Observation:
  receive results/audit or call get via restricted read-only identity
```

Do not allow workflows from arbitrary PRs to alter job logic and then run with production write credentials. Protect workflows/pipelines, reusable actions, executed scripts, and job dependency sources according to the privilege level the job receives.

### 13.2. Credential Lifecycle

For every credential, document its owner, storage location, consumer, scope, expiration, rotation/revocation method, and post-rotation verification evidence. Removing a person's Git access may not revoke service deploy keys or tokens they previously created.

Prefer short-lived credential issuance where the platform supports it, while still constraining permissions. A short-lived token with org-admin privileges still has massive reach while valid.

Never store secrets in Git, Docker build layers, job caches, or artifact logs. Log masking is a supporting control and does not guarantee every representation of a secret will be redacted. Pass credentials via CI mechanisms and avoid putting values in CLI arguments or URLs whenever suitable alternatives exist.

### 13.3. Idempotency and Change Scope

The bot must handle no-ops, duplicate PRs, conflicts, advancing branches, and out-of-order build completions. None of these should be "fixed" by granting force-push or review-bypass privileges.

Keep diffs clearly scoped: one app/environment, and only allowed image fields or release metadata. If policy permits only one change type, validate the final manifest and deny control/permission modifications outside the contract. Protect where the policy runs so PR authors cannot modify the check and approve themselves.

## 14. Verifying Boundaries with Appropriate Actions

| Goal | Appropriate Verification Method | Should Not Be Used as Sole Evidence |
| --- | --- | --- |
| Bot cannot write control repo | Git server permissions/installation scope and audits | Current script lacks a control-push command |
| Bot cannot bypass main | Branch/ruleset rules, actor permissions, and bypass list | Existence of a CODEOWNERS file |
| CI lacks cluster credentials | Runner config, secret mounts, cloud identities, and bindings | Empty `KUBECONFIG` variable |
| Observer only reads target app | Effective policies and `argocd account can-i` as observer identity | Token named `readonly` |
| Controller needs no overly broad rights | Kubernetes RBAC/admission and actual app/project scopes | Only one namespace in source manifest |
| Change deployed accurately | Git merge commit + Argo CD revision/operation + live resource | PR merged or a stale Synced status |

To verify Kubernetes RBAC, an administrator can use `kubectl auth can-i` or permission reviews with authorized identities/impersonation rather than attempting to create a ClusterRoleBinding to see if it gets blocked. Never grant broad impersonation to CI just so it can test its own permissions.

Do not attempt out-of-scope mutations just to prove a boundary holds. Configuration audits and effective permission queries are normally sufficient to spot excess privileges without altering resources.

## 15. Handling Errors at the Right Permission Layer

| Error | Layer to Check | Resolution |
| --- | --- | --- |
| CI can clone but branch push is denied | Git permissions / branch policy | Grant needed proposal permission while keeping review policy |
| Push succeeds but PR creation fails | Git API permissions / installation scope | Add required PR permissions per contract |
| CI attempt to write control repo is denied | Repository boundary | Likely working as designed; route control changes to owning team |
| Merged, but Argo CD cannot fetch | Argo CD Git read credentials, URL/CA/network | Fix read path; do not give CI write tokens to Argo CD to test |
| Argo CD reports destination/kind forbidden | AppProject | Verify deployment intent; update policy via review only if needed |
| Sync fails with Kubernetes Forbidden | Controller credentials/RBAC on target cluster | Fix exact controller rights needed; do not put cluster-admin in CI |
| Observer can read more apps than expected | Global/default role or group mapping | Narrow the source of excess permissions and re-check |
| Sync job cannot select revision | Override requirement flag / policy / version | Check snapshot design; do not reflexively grant broad override |
| Live changed before PR merged | Source/revision/operation and actors with bypass | Investigate execution chain rather than inferring solely from bot logs |
| Git credentials revoked yet deploys continue | Argo CD retains desired state / separate read creds | Check source and operations; revoking write creds does not undo past changes |

When a credential leaks, revoke it in the issuing system, audit Git/Argo CD/Kubernetes changes that occurred, and recover via a managed source. Do not merely rename a secret variable and assume the old credential is invalidated.

## 16. Lab Completion and Cleanup

The lab succeeds when the bot can open a workload PR, live remains v1 before merge, and Argo CD transitions the ConfigMap to v2 after merge without the proposal job calling a deploy API. You must also have actual runner/permission evidence, not merely script inspection.

You should be able to explain why Git access still holds indirect impact, why the control repo is separately protected, what AppProject/RBAC constrain, and when a separate Argo CD observer or sync identity is warranted.

When cleaning up, check which source owns the Application and prevent recreation loops from that source. Explicitly decide whether to keep or delete the ConfigMap, inspect finalizers/cascade behavior, and clean up only lab resources with confirmed ownership. Revoke unused lab credentials/roles in their management system, without deleting shared credentials or controllers. Remove the Project only after no Applications reference it.