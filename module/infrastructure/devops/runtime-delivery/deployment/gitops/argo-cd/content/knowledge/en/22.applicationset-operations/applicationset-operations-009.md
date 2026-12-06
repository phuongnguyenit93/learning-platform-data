# Protecting Project Permissions and Credentials Against Pull Request Inputs

The Pull Request generator enables creating preview environments from PRs, yet PRs represent contributor-modifiable inputs. Branch names, titles, labels, head commits, and manifests at those commits must never autonomously dictate privileged projects, target clusters, or credentials available to the controller.

The goal of this lesson is keeping boundaries sharp: administrators control permissions and templates; PRs supply data strictly within permitted bounds. The lab uses a single specific PR, a ConfigMap-only project, a dedicated namespace, manual sync, and verification of an approved SHA before deployment.

## 1. Identify Which Inputs Are Untrusted

PRs from internal members can still carry mistakes or unreviewed edits. PRs from forks belong to an even more distinct trust boundary. Never assume PR data is safe merely because it came back over an authenticated SCM API.

| Data | Who Can Alter It? | Appropriate Usage |
| --- | --- | --- |
| Title, branch | PR author or editors with SCM permissions | Display with proper escaping or constrained discovery matching |
| PR number | Issued by provider within repository scope | Identity component combined with a fixed repo/instance |
| Labels | Users allowed to manage labels on PRs | Workflow signal; does not replace commit approval |
| Head SHA | Changes whenever PR receives new commits | Specific revision to review and deploy |
| Manifests at head SHA | PR source author | Render/inspect within preview permission boundaries |
| ApplicationSet, AppProject, Secret references | Trusted administrators | Fixed policy outside PR authors' edit access |

A `preview-approved` label can stay attached when the author pushes a new commit. Pinning source to `head_sha` tells you exactly which commit is being requested, yet a new `head_sha` does not automatically become an approved commit.

The Pull Request generator exposes metadata and revisions such as `number`, `branch`, `title`, and `head_sha`. Documentation also warns about risks when templating `project` from PR inputs. [Pull Request Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/).

## 2. Separate the Governance Plane from the PR Workload Repository

```mermaid
flowchart TD
    Admin[Administrators and policy reviewers] --> Control[Governance Git: ApplicationSet, Project, Secret references]
    Author[PR Author] --> PR[PR metadata and head commit]
    Control --> Template[Fixed template for permissions and destination]
    PR --> Params[Constrained PR parameters]
    Params --> Template
    Template --> App[Preview Application]
    App --> Review[Inspect manifests and approved SHA]
    Review --> Sandbox[Preview namespace or cluster]
```

Never let PR workloads simultaneously edit the governance templates deciding `project`, credential sources, or cluster access. If files share a repository, the governance deployment path must track a separately protected revision/path with proper reviews; never track the unapproved PR branch itself to update its own policies.

ApplicationSet carries broad authority to create and modify Applications. Anyone able to edit a set can swap data sources or Secret references; both Kubernetes permissions and Argo CD API permissions to edit sets must be tightly controlled. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

A normal PR change should never require permissions to update AppProjects, edit `argocd-rbac-cm`, write cluster credentials, or create ApplicationSets in the Argo CD control namespace.

## 3. Hard-Code Fields That Govern Authority

Dangerous configuration for an unprivileged preview intent:

```yaml
template:
  spec:
    project: '{{ .branch }}'
```

Here the branch name dictates project selection. Normalizing branch strings only sanitizes characters; it does not turn a PR-chosen project name into an administrator-approved decision.

A preview design should hard-code:

```yaml
template:
  spec:
    project: pr-preview
    source:
      repoURL: https://github.com/your-lab-org/preview-service.git
      targetRevision: '{{ .head_sha }}'
      path: preview
    destination:
      server: https://kubernetes.default.svc
      namespace: 'pr-safe-{{ .number }}'
```

`repoURL` is an administrator-approved repository, never an arbitrary URL taken from a PR. Namespaces derive from PR numbers within that fixed repo rather than directly using titles or branch names as destinations. The lab further bounds things to one specific PR number and one namespace via the project.

Avoid using the `default` project for convenience if it still grants broad sources, destinations, or resource kinds. Create a dedicated project with the minimal required source, destination, and resource kinds. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

An allowed Git source does not mean every commit inside that repo has been reviewed. AppProject `sourceRepos` restricts repositories, not individual SHA approvals.

## 4. Distinguish Three Credential Groups

| Credential | Who Uses It? | Scope to Control |
| --- | --- | --- |
| SCM API | ApplicationSet controller querying PR APIs | Readable repositories, PR metadata, token lifecycle |
| Git repository | `repo-server` reading preview revision sources | Clone URLs, repository/credential templates, minimal read access |
| Cluster deployment | Argo CD applying resources to target | Minimal cluster, namespace, and resource verbs |

An API token able to read PRs does not automatically grant Git clone access. Clone credentials do not restrict Kubernetes permissions. None of the three should ever be mounted into PR workloads or placed into annotations, Helm values, ConfigMaps, or preview logs.

For private repositories, configure Git credentials via Argo CD's managed mechanism. Never embed tokens in `repoURL` or construct URLs with passwords just to make previews work. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Keep `tokenRef.secretName`/`key` and custom API endpoints inside fixed governance configurations. If untrusted users can change the target endpoint while picking Secret references, credentials could be exfiltrated outside intended targets. Administrators can restrict API endpoints, disable unused SCM/PR generators, and enable `tokenRef` strict mode.

When strict mode is enabled, the `tokenRef` Secret needs label `argocd.argoproj.io/secret-type=scm-creds`. That label lets the Secret participate in the reference mechanism per configuration; it does not reduce the token's scope or make exposure safe. API allowlists also apply per provider support and do not replace manifest edit controls. [SCM Providers secrets consideration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Appset-Any-Namespace/#scm-providers-secrets-consideration).

Verify token rotation using the same identity and repository rather than just confirming a Secret has the expected name. Deleting a Kubernetes Secret also does not revoke the token at the SCM provider.

## 5. Project Limits Alone Do Not Isolate PR Code Running in Pods

A project can restrict repositories, destinations, and resource kinds. It does not replace admission policies inspecting Pod fields, Kubernetes permissions of deployment credentials, or network isolation between namespaces.

If a PR deploys a Deployment, the author controls `image`, `command`, `serviceAccountName`, `volumes`, and many other fields unless blocked by policy. Disallowing `Secret` in the AppProject does not stop a workload from mounting existing Secrets in that same namespace.

Kubernetes warns that workload creation rights can imply access to resources and ServiceAccounts within that namespace. Therefore, never place admin tokens, production Secrets, or privileged ServiceAccounts in namespaces running untrusted preview code. [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#workload-creation).

For previews running Pods, design extra layers aligned with your threat model:

- Separate namespaces or dedicated clusters based on trust level; never deploy into the Argo CD namespace.
- Low-privilege runtime ServiceAccounts; disable auto-mounting API tokens when workloads do not need them.
- Admission policies constraining privileges, host access, allowed images, and ServiceAccounts.
- NetworkPolicies enforced by a capable CNI to restrict connections to internal systems and metadata endpoints per design.
- Quotas and time-to-live bounds on PR environments to cap resource consumption.

Pod Security Admission and network/tenant isolation are complementary layers not provided automatically by ApplicationSet. [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/), [Kubernetes Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

The lab below allows only ConfigMaps and runs no PR code in Pods. That isolates configuration boundary checks without requiring a full runtime code sandbox. Lab results do not prove a project permitting arbitrary Deployments achieves equivalent isolation.

## 6. Avoid Turning PR Data into YAML or Executable Commands

Titles and branches must remain inert data. Never concatenate them directly into shell commands, privileged URLs, or YAML patches without context-appropriate validation and escaping.

`templatePatch` can mutate many template fields. Documentation warns about structural injection from untrusted inputs and suggests `toJson` when escaping strings such as newlines. While `spec.project` is unsupported in `templatePatch`, do not treat that single restriction as proof `templatePatch` is universally safe. [Template Patch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch).

Distinguish two layers:

| Control | What It Solves |
| --- | --- |
| Proper escaping/serialization | Keeps data inside string boundaries, preventing syntax breakout |
| Allowlists and authorization policies | Decides whether that value/field is permitted to affect deployment |

A well-escaped string can still specify an unauthorized project name or endpoint if logic lets users pick them. This lab avoids `templatePatch`, never feeds titles into policies, and uses only `number` and `head_sha` in fixed positions.

If CI uses privileged PR events to supply credentials, never check out and execute untrusted PR code inside the same job holding broad tokens or privileges. Separate code inspection from deployment authorization and secret delivery. [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use).

## 7. Lab: One Specific PR with a ConfigMap

### 7.1. Preparation Before Labeling

Use a lab cluster and repository, active Argo CD/ApplicationSet controllers, server-compatible CLI, `kubectl`, and `jq`. Commands below use Bash; PowerShell requires adapting variables, quoting, and line continuation. These are practice instructions, not commands already run in your environment.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
set -o pipefail
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

The example repo is `your-lab-org/preview-service`. Replace owner/repo with your real repository across all manifests. Examples use PR number `17`; substitute all occurrences of `17` with your actual lab PR, not only in the Application name.

Open a PR containing `preview/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: preview-message
  labels:
    training.example.com/lab: pr-boundary
data:
  message: reviewed-preview-content
```

Include no credentials or real data. Do not attach the `preview-approved` label yet. Record repository URL, PR number, base/head repositories, author, and the head SHA under review. For forks, confirm Argo CD can fetch that commit through the fixed source; if unresolvable, stop and design a trusted fetch/artifact flow instead of templating `repoURL` from the PR.

### 7.2. Prepare Separate Namespace and Governance Project

Confirm namespace `pr-safe-17`, set `pr-safe-lab`, and Application `pr-safe-17` are unused, then create the namespace:

```bash
kubectl --context "$KUBE_CONTEXT" create namespace pr-safe-17
```

Governance file `pr-preview-project.yaml`, kept outside PR workload edit permissions:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: pr-preview
  namespace: argocd
spec:
  description: ConfigMap-only preview for one reviewed lab PR
  sourceRepos:
    - https://github.com/your-lab-org/preview-service.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: pr-safe-17
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

The project disallows Secrets, Pods, Deployments, Roles, RoleBindings, Applications, and ApplicationSets. It forbids cluster-scoped resources and destination namespace `argocd`. Remember this is an allowlist on manifests Argo CD deploys; it does not alter the controller's underlying Kubernetes permissions.

In an isolated lab, using the internal destination above works. Real preview platforms running code need low-privilege target clusters/credentials verified independently. Never alter a shared installation's cluster Secret just to match this lab example.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f pr-preview-project.yaml
```

### 7.3. Discovery Token Kept Outside the PR

An administrator supplies an API token scoped to reading PRs on that exact repository via secret management. If the lab reads from a protected token file outside Git:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd create secret generic pr-discovery-token \
  --from-file=token=/secure/runtime/pr-discovery-token

kubectl --context "$KUBE_CONTEXT" -n argocd label secret pr-discovery-token \
  argocd.argoproj.io/secret-type=scm-creds

kubectl --context "$KUBE_CONTEXT" -n argocd get secret pr-discovery-token --show-labels
```

The path is an example; the real file contains only a valid token with no trailing junk and must never be committed. Never dump Secret data to prove token creation. The Secret stays in namespace `argocd`, not the PR workload namespace. Git clone credentials are configured separately if the repo is private.

### 7.4. ApplicationSet Fixing Project/Repo and Scoping to One PR

Governance file `pr-safe-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: pr-safe-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - pullRequest:
        requeueAfterSeconds: 1800
        github:
          owner: your-lab-org
          repo: preview-service
          tokenRef:
            secretName: pr-discovery-token
            key: token
          labels:
            - preview-approved
      selector:
        matchLabels:
          number: "17"
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'pr-safe-{{ .number }}'
      labels:
        governance.example.com/set-key: pr-safe-lab
        training.example.com/lab: pr-boundary
      annotations:
        governance.example.com/pr-number: '{{ .number }}'
        governance.example.com/discovered-head: '{{ .head_sha }}'
    spec:
      project: pr-preview
      source:
        repoURL: https://github.com/your-lab-org/preview-service.git
        targetRevision: '{{ .head_sha }}'
        path: preview
        directory:
          recurse: false
          include: configmap.yaml
      destination:
        server: https://kubernetes.default.svc
        namespace: 'pr-safe-{{ .number }}'
      syncPolicy: {}
```

There is no `automated` block or RollingSync. The ApplicationSet updates `targetRevision` when head moves, yet the Application workload does not auto-apply because lab config omits auto-sync.

The source forces plain directory rendering and selects only `configmap.yaml`. That narrows rendering scope in the lab; the PR can still alter the contents of that file, so the project and manifest review remain necessary. Never enable plugins or switch to Helm just to execute unvetted files.

The label is a discovery signal, and the `number` selector caps the lab inventory. Neither proves the commit is approved. Identity uses the PR number within a fixed repository rather than `title` or `head_sha`, avoiding spawning new Applications per commit.

### 7.5. Apply Controlled Label and Preview Exact Inventory

A reviewer inspects the PR contents and records the specific approved head SHA. Only then does an actor with workflow permission attach the `preview-approved` label. Never let authors self-apply the label as a self-service deployment bypass if your trust model forbids it.

```bash
argocd appset generate pr-safe-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Output must show exactly one Application `pr-safe-17`, project `pr-preview`, fixed repo, revision matching the reviewed head SHA, source path `preview`, destination `pr-safe-17`, and no `automated` policy.

If unlabeled or if the PR is closed, the set can validly be empty per discovery criteria. When you expect an approved PR, an empty set needs investigation before continuing; API errors are never valid empty sets.

Validate names with current dry-run:

```bash
if ! argocd appset create pr-safe-appset.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > pr-preview.json; then
  printf '%s\n' 'STOP: PR preview failed'
  exit 1
fi

if ! jq -e '
  (.status.resources | type == "array") and
  ([.status.resources[].name] == ["pr-safe-17"])
' pr-preview.json; then
  printf '%s\n' 'STOP: unexpected PR Application inventory'
  exit 1
fi
```

Adjust output parsing if your version uses a different schema after checking docs; never fall back to an empty default to mask errors. Previewing the Application is neither workload deployment nor proof that permissions are tight enough. [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Administrator creates the set from the reviewed governance source:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f pr-safe-appset.yaml
```

Wait for the controller to generate the Application; check its owner reference to the current set UID and verify permission, source, and destination fields. Never manually apply previewed Application YAML to create a parallel management path.

### 7.6. Bind Approval to Repository, PR, and SHA

Minimal approval record:

```text
SCM instance: github.com
Repository: your-lab-org/preview-service
PR: 17
Reviewed head SHA: ...
Rendered manifest reviewed: ...
Allowed project/destination: pr-preview / training-lab / pr-safe-17
Reviewer and time: ...
Approval expires or becomes stale when head changes: yes
```

The head SHA must come from the trusted PR/API and match reviewed contents, never from a string pasted into a PR title or author comment.

In the authorized deployer's shell:

```bash
export APPROVED_SHA='replace-with-the-reviewed-head-commit-sha'
```

Do not copy the placeholder literally. For GitHub labs using full SHA-1 hashes, check for 40 hex characters:

```bash
if ! printf '%s' "$APPROVED_SHA" | jq -R -e 'test("^[0-9a-f]{40}$")' >/dev/null; then
  printf '%s\n' 'STOP: provide the full reviewed GitHub head SHA'
  exit 1
fi
```

This is a syntax check, not approval verification. An external approval mechanism must still attest that this SHA is cleared for deployment.

### 7.7. Verify Application Matches Boundaries Before Render/Sync

```bash
if ! argocd app get pr-safe-17 -o json --argocd-context "$ARGO_CONTEXT" \
  > pr-safe-application.json; then
  printf '%s\n' 'STOP: unable to read Application'
  exit 1
fi

if ! jq -e --arg sha "$APPROVED_SHA" '
  .metadata.name == "pr-safe-17" and
  .metadata.namespace == "argocd" and
  .spec.project == "pr-preview" and
  .spec.source.repoURL == "https://github.com/your-lab-org/preview-service.git" and
  .spec.source.targetRevision == $sha and
  .spec.source.path == "preview" and
  .spec.source.directory.include == "configmap.yaml" and
  (.spec.source.directory.recurse != true) and
  .spec.destination.server == "https://kubernetes.default.svc" and
  .spec.destination.namespace == "pr-safe-17" and
  ((.spec.sources // []) | length == 0) and
  (.spec.source.plugin == null) and
  (.spec.syncPolicy.automated == null)
' pr-safe-application.json; then
  printf '%s\n' 'STOP: Application differs from the reviewed boundary or SHA'
  exit 1
fi
```

Substitute your real repository literal in the gate alongside the manifest. This check validates a snapshot of the Application; it does not lock the object against subsequent edits. Because PR head can move between steps, the sync call itself must pass the approved SHA explicitly rather than implicitly syncing "whatever revision is current."

The lab uses no Helm parameters, Kustomize overrides, multiple sources, or plugins. When expanding beyond plain manifests, include all those fields in reviews and policy gates; checking `project` and `repoURL` alone cannot prove rendered manifests match a reviewed checkout.

### 7.8. Render and Diff at the Approved SHA

```bash
argocd app manifests pr-safe-17 --revision "$APPROVED_SHA" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff pr-safe-17 --revision "$APPROVED_SHA" \
  --argocd-context "$ARGO_CONTEXT"
```

Review output at that exact revision: in the lab only ConfigMap `preview-message` appears, with expected data and no management resources, hooks, or stray namespaces. `diff` uses exit codes to signal differences; distinguish expected diffs from render/API errors.

Render/diff commands do not auto-approve contents. If unexpected Secrets or sensitive data show up, escalate through secure channels without posting full artifacts onto public PRs. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/), [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

### 7.9. Sync Exact SHA with a Trusted Deployment Identity

The deploying user or bot must be a managed identity scoped to the right Application and never execute untrusted PR code inside the process holding those credentials. Run:

```bash
argocd app sync pr-safe-17 --revision "$APPROVED_SHA" \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait pr-safe-17 --operation --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
```

An explicit revision pins the operation to the approved commit even if the generator picks up a newer head afterward. Never pass `--retry-refresh` to let retries silently jump to an unreviewed revision. Never replace the SHA with a branch name at the final step. [app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Some installations require `override` privilege when passing an explicit revision. Since Argo CD 3.2, `application.sync.requireOverridePrivilegeForRevisionSync` controls this path. Never grant broad `override` rights to PR authors or turn off checks just to make the command succeed; design a scoped, trusted release/bot identity beforehand. [RBAC override](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action).

If your environment forbids explicit revision sync, use a trusted promotion flow pinning the Application's desired revision to the approved SHA and syncing through the approved path. Never self-escalate permissions. Keeping a separate approval catalog or governance manifest holding approved SHAs decouples PR proposals from what is actually cleared to deploy.

Inspect the operation result and workload:

```bash
argocd app get pr-safe-17 -o json --argocd-context "$ARGO_CONTEXT" \
  | jq --arg sha "$APPROVED_SHA" '
      {desiredRevision: .spec.source.targetRevision,
       phase: .status.operationState.phase,
       operationRevision: .status.operationState.syncResult.revision,
       approvedRevisionApplied:
         (.status.operationState.phase == "Succeeded" and
          .status.operationState.syncResult.revision == $sha)}'

kubectl --context "$KUBE_CONTEXT" -n pr-safe-17 \
  get configmap preview-message -o yaml
```

`approvedRevisionApplied` must be `true` and data must match reviewed contents. If a new head arrived mid-operation, the Application may turn `OutOfSync` against the new desired SHA; that is no reason to sync again automatically. Record the state and wait for fresh approval.

## 8. Test Changing Head While Retaining the Label to Verify the Gate

In the lab PR, edit the ConfigMap message and push a new commit while leaving the `preview-approved` label attached. This harmless data change demonstrates that an old approval does not carry over to a new commit.

After controller reconciliation:

| Component | Expected State |
| --- | --- |
| PR number and Application name | Unchanged |
| Head SHA/`targetRevision` requested by generator | Updates to new commit |
| `preview-approved` label | May remain present |
| Live ConfigMap | Keeps prior approved contents since no new sync ran |
| Gate vs. old `APPROVED_SHA` | Halts because desired SHA changed |

No auto-sync and no external sync-orchestrating controller are prerequisites of the lab. Inspect accounts and audit logs if the workload changes unexpectedly.

To deploy the new commit, re-review its contents and rendered manifests, issue a fresh approval for the new SHA, and rerun the gate and sync. In real automation, a head-change event should invalidate prior approvals in the approval system rather than just posting a reminder comment.

You can also set the PR title to an unusual yet harmless string—such as punctuation or newlines—and re-run preview. `project`, `repoURL`, `destination`, and Secret references must remain intact because the template never places `title` in those positions. The exercise needs no attempts to exfiltrate Secrets or leak credentials to verify the boundary.

## 9. Verify Permissions with Both Allowed and Denied Cases

Test with accounts representing each role rather than using an admin account to claim everyone else is restricted. Argo CD RBAC and Kubernetes RBAC are two separate authorization systems.

Example Argo CD checks for the currently logged-in user:

```bash
argocd account can-i get applications pr-preview/pr-safe-17 \
  --argocd-context "$ARGO_CONTEXT"
argocd account can-i update projects pr-preview --argocd-context "$ARGO_CONTEXT"
argocd account can-i update applicationsets pr-preview/pr-safe-lab \
  --argocd-context "$ARGO_CONTEXT"
```

PR viewers should get only assigned read rights, with zero rights to edit projects or sets. Release users/bots should hold sync on the specific Application and revision override per design. Never assume omitting one `allow` rule suffices if `policy.default` or another SSO group grants broad access. [account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Suggested test matrix:

| Identity / Access Path | Action | Expected Result per Design |
| --- | --- | --- |
| PR author | Edit code/manifests in PR | Allowed in their repo |
| PR author | Edit ApplicationSet/AppProject or Argo CD Secrets | Denied |
| Workflow reviewer | Apply preview opt-in label | Only when granted SCM permission |
| Release bot | Sync exact approved SHA of lab app | Allowed per workflow |
| Preview viewer | Override local manifests, change destination | Denied |
| Preview deploy credential | Write ConfigMap inside lab namespace | Allowed as needed |
| Preview deploy credential | Read admin Secrets or write other namespaces | Denied |

Verify deploy permissions using the actual Kubernetes identity Argo CD uses for that destination. Running `kubectl auth can-i` under your personal admin context does not prove the controller is low-privilege. If using impersonation to test, administrators need proper permissions and must know the exact principal being evaluated.

### 9.1. Negative Test with Harmless Manifests

In a separate lab run or unapproved test branch never cleared for sync, change the resource kind in the preview file to an unlisted kind using nonsensitive dummy data. Render and check policy to verify it is rejected before deployment. Never use production Secrets, real credentials, or data-reading payloads for testing.

In the main lab, the AppProject allows only ConfigMaps. Adding a Pod, Secret, RoleBinding, or ApplicationSet must not pass as a valid workload simply because it resides in an allowed repository. If your org's policy gates or render validators miss it, stop before syncing and fix the check layer.

When testing Argo CD/Kubernetes enforcement itself, run only in a lab using harmless resources and clear failure criteria. Do not treat `diff` displaying a resource as proof it is allowed to apply; check conditions/operations and confirm the object was never created.

### 9.2. Check Counts and Destinations

Scoping to one PR number keeps the lab to a single Application. When scaling to many PRs, enforce budgets on Application count, namespaces, and TTLs. Contributors opening many PRs must not exhaust preview capacity unexpectedly.

Inspect `metadata.namespace` inside workload manifests, Application destinations, and real Kubernetes permissions together. Separate namespaces alone do not create hard network or compute isolation; assess outcomes against your actual isolation layers. Never widen destination to `argocd` or `*` just to let one test manifest sync.

## 10. Stronger Automation Model for Multiple PRs

To enable auto-sync previews, do not merely flip `automated` on in the current template while keeping label-based approval. Build a trusted decision pipeline:

```text
Proposed PR head
        ↓
Inspect code + rendered manifests + policy in an environment without broad credentials
        ↓
Approved record: repo identity + PR number + head SHA + policy version
        ↓
Trusted component publishes cleared config/artifact for deployment
        ↓
Argo CD syncs into sandbox with constrained credentials
```

Approved records must never be writable by arbitrary PR code. When the SHA changes, the trusted component must never reuse an old approval for the new head. Invalidate/mark stale automatically or require re-review per policy.

Build artifacts must also bind to inspected contents, such as verified digests produced by the build pipeline. A mutable tag named after the PR does not prove the current image matches the approved SHA. Never expose release tokens inside build jobs running untrusted fork code.

When using Helm, Kustomize, or plugins, audit dependencies, remote sources, and the rendering environment. Renderers parsing PR manifests form a managed data-processing boundary; an AppProject at the apply layer is not a sandbox for arbitrary rendering tools.

Choose automation levels aligned with your verified isolation capabilities. A ConfigMap lab establishes authorization/approval principles; it does not provide a sandbox for running arbitrary code from any fork.

## 11. Common Failures and Evidence to Collect

| Symptom | Where to Investigate |
| --- | --- |
| Application selects project outside preview | Templated project, template overrides, or unprotected governance source |
| Valid API token fails to clone Git | Git credentials, URL, fork SHA reachability, and repository rights |
| Workload auto-updates on head change | Auto-sync, RollingSync, bot, or user syncing out of workflow |
| `approved` label present yet unreviewed SHA | Approval workflow unbound to commit or not invalidated on push |
| Project rejects resources | PR manifest exceeds allowed kind/destination; do not widen permissions just to clear error |
| `tokenRef` rejected | Secret name/key, namespace, and strict-mode label; never dump token |
| API requests hit wrong host | Endpoint/allowlist/network policy and ApplicationSet edit permissions |
| Viewer account can edit set/project | `policy.default`, SSO groups, or direct Kubernetes RBAC granting access |

Useful evidence includes ApplicationSet UID/generation, project name, credential-free source URL, PR number, discovered SHA, approved SHA, operation revision, conditions/errors, and timestamps. Never post tokens, private keys, or full Secrets to PRs or tickets.

If credential exposure is suspected, revoke/rotate at the identity provider and audit logs accordingly; deleting a Kubernetes Secret alone does not complete revocation. Identify exactly which API, Git, or cluster credentials were exposed to scope remediation accurately.

## 12. Cleaning Up Previews When PRs Close or Expire

Closed PRs or lost label/selector matches can drop Applications from the generated set. Whether Applications are deleted and whether workloads persist or vanish depends on policies and finalizers, not PR state alone.

Because the lab uses `preserveResourcesOnDeletion=true`, inventory remaining resources. Ensure the governance source will not recreate the set, then delete the set with orphan if you want item-by-item control:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset pr-safe-lab --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd get application pr-safe-17 -o yaml
```

If the Application remains and your goal is cleaning up the lab ConfigMap, after confirming the exact target:

```bash
argocd app delete pr-safe-17 --cascade=true --argocd-context "$ARGO_CONTEXT"
```

Cascade requests deleting Application-managed resources and can add finalizers even when the set previously used `preserve=true`. If the Application was already deleted when the PR left the set while the ConfigMap remained, verify UID/ownership and delete that exact lab ConfigMap directly; never recreate an Application solely to clean up.

```bash
kubectl --context "$KUBE_CONTEXT" -n pr-safe-17 get configmap preview-message
```

Remove the lab namespace, project, and dedicated credentials only once no dependencies remain. Revoke the SCM token if no longer needed. In real preview platforms, assign owners and TTLs for leftover workloads/namespaces so PR code cannot hold resources indefinitely after workflows finish.

## 13. Check Your Understanding

**1. Does PR data returned over a token-authenticated API become trusted data?**

No. The token authenticates the API channel; titles, branches, and commit contents remain controlled by external actors.

**2. Does normalizing a branch name and using it as `project` solve authorization?**

No. Normalization sanitizes characters; it does not decide whether contributors are allowed to use that project.

**3. Does pinning `targetRevision=head_sha` mean the SHA is approved?**

No. A fresh head is merely what the PR proposes. Approval must bind to a specific reviewed SHA.

**4. Why avoid placing API tokens inside preview namespaces?**

If PR code runs in workloads able to read resources in the same namespace, tokens fall within reach. Administrative credentials must stay separate from untrusted workloads.

**5. Is disallowing kind `Secret` sufficient to protect existing Secrets from a permitted Pod?**

No. Evaluate workload creation rights, resource mounts, ServiceAccounts, admission policies, and actual isolation.

**6. Does escaping `templatePatch` with `toJson` replace permission allowlists?**

No. Escaping protects data syntax; you must still constrain which fields and values inputs may affect.

**7. What must happen if an `approved` label survives pushing a new commit?**

Invalidate the stale approval in your workflow, keep the gate blocking unreviewed SHAs, and re-review the new commit before authorizing deployment.

A safe preview design lets PRs propose contents while governance configs and deployment identities enforce what is allowed. Fixed projects, isolated credentials, proper sandboxing, and revision-bound approvals together form a verifiable boundary.
