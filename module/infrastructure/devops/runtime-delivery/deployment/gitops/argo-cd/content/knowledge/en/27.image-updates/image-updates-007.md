# Controlling Branches, Write Permissions, and Pull Request Workflows When Supported

A new image appearing in a registry should not become a production change simply because a bot can push to Git. You must define which branch the bot may propose to, who approves proposals, which credentials authorize writes, and which source the Application actually reads after merge.

This lesson designs a Git-based image update flow with Argo CD Image Updater. We distinguish direct push, pushing to a separate branch, and creating pull requests/merge requests; using native PRs when controller, CRD, and SCM support them, alongside an external CI fallback when unsupported. The goal is maintaining a verifiable path from artifact to reviewed Git change and then to the workload.

## 1. Separating image selection, Git writes, and release approval

```mermaid
flowchart LR
    R[Registry has new artifact] --> U[Updater selects candidate per policy]
    U --> H[Commit to proposal branch]
    H --> P[PR and checks on specific change]
    P --> M[Authorized person or workflow merges]
    M --> B[Branch tracked by Application]
    B --> A[Argo CD compares and syncs per policy]
    A --> K[Workload and runtime checks]
```

Each arrow can fail independently. “Image selected”, “pushed”, “PR opened”, “merged”, and “deployed” are five distinct outcomes. When reporting status, tie the outcome to the exact repository, branch, commit, and image.

| Write approach | Target modified | When can the Application see the new image? | Automatic PR? |
| --- | --- | --- | --- |
| `argocd` write-back | Source parameters on the Application | After the object updates and re-renders | Not created by this method |
| Git push to tracked branch | Files in Git | After push and refresh/reconcile | Not by default |
| Git push to separate branch | Files on proposal branch | After changes reach the source the Application tracks | Not necessarily; creating a branch does not mean creating a PR |
| Git write-back with supported PR mode | Proposal branch and PR/MR | When merged into the branch the Application tracks | Yes, per provider configuration |

For Applications managed in Git, direct source overrides can be overwritten by the Application's owning source. Choose write-back consistent with ownership; do not use a bot writing to the Application to bypass PR workflows enforced on manifests.

## 2. Checking capabilities before choosing configuration

Argo CD and Image Updater have separate versions, controllers, and APIs. Current stable docs describe the v1.x `ImageUpdater` CRD and include a Git Pull Request section; do not assume every v1.x controller or legacy annotation setup supports newer fields. See [Image Updater Overview](https://argocd-image-updater.readthedocs.io/en/stable/).

Before the lab, confirm platform installation details and cross-check the available schema:

```powershell
argocd version --client
argocd-image-updater version
kubectl --context gitops-lab get crd imageupdaters.argocd-image-updater.argoproj.io
kubectl --context gitops-lab explain imageupdaters.spec.writeBackConfig.gitConfig --api-version=argocd-image-updater.argoproj.io/v1alpha1
kubectl --context gitops-lab explain imageupdaters.spec.writeBackConfig.gitConfig.pullRequest --api-version=argocd-image-updater.argoproj.io/v1alpha1
```

A local binary does not prove the controller runs the same version. Record the controller image/version, installed CRD, and actual SCM. Check release documentation for that exact version rather than treating the presence of `v1alpha1` as proof every field exists.

Choose one of three paths:

| Confirmed state | Path |
| --- | --- |
| Controller/CRD has native PR and SCM is supported | Configure `gitConfig.pullRequest` for the matching provider |
| Git write-back to a separate branch works, no native PR yet | Bot creates branch; CI/SCM automation opens PR, with merge policy |
| Only Application updates available or write-back unverified | Use a separate verified Git/PR workflow, or hold auto-writes until capabilities are ready |

Do not strip out the `pullRequest` field just to “make it run” while keeping credentials able to push to the deployment branch. If a field is dropped or an older controller ignores it, behavior can diverge from intent. SCM branch protection must act as the real enforcement guardrail even if bot config is misconfigured.

## 3. Four branch concepts to document explicitly

Suppose the Application fetches manifests from `main` of the config repository:

| Concept | Example | Responsibility |
| --- | --- | --- |
| Branch tracked by Application | `main` | Git source used to compute desired state |
| Base branch for proposals | `main` | Starting point and merge target of PRs |
| Head branch holding updates | Branch created by bot | Contains unapproved commits |
| Accepted commit | Commit on main after merge | Input to cross-check when verifying deployment |

Branch names are not a permission boundary if the token can still push/bypass everywhere. Likewise, never point `Application.spec.source.targetRevision` to a bot branch just to see the image change before review: that feeds unmerged proposals into the deployment source.

### 3.1. Direct push vs. pushing a separate branch

Example illustrating direct Git write-back only:

```yaml
writeBackConfig:
  method: git:secret:image-update-git
  gitConfig:
    branch: main
    writeBackTarget: kustomization
```

There is no `pullRequest` in this configuration. If permitted, the updater can write to main. Use only for environments that intentionally accept that style of automatic updates.

With Git write-back supporting branch separation, the following form means branching off base main and writing to another branch:

```yaml
writeBackConfig:
  method: git:secret:image-update-git
  gitConfig:
    branch: 'main:image-update-{{.SHA256}}'
    writeBackTarget: kustomization
```

This creates/pushes a branch without yet calling an API to open a PR. External automation must handle the next step. Verify template syntax for your version; never inject untrusted tag/image names into branch names in ways that cause ref errors or collisions.

### 3.2. Native PR uses base branch, not base:head

When native PR is supported, the `branch` field holds only the base, such as `main`. The controller generates the head automatically. Do not combine `branch: main:some-head` with `pullRequest`; current documentation notes this is an invalid configuration. See [Branch configuration for PR](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/#branch-configuration).

Do not invent `pullRequest: true` or `method: pull-request`: those are not the CRD structures used in this lesson's examples. PR mode is an add-on configuration for Git write-back.

### 3.3. Pinned SHA does not follow new commits automatically

If an Application pins a SHA/tag, the bot pushing to main does not automatically move the Application to the new SHA. Under a pinned-revision model, a PR must update that pin in the source owning the Application/ApplicationSet, and that source must be verified as well.

Multi-source applications may read a chart from a registry and values from Git. The repository written to, branch, and values file must correspond to the source actually rendered. Never push to the chart repository merely because it is the first `repoURL`, or treat one SHA as covering the entire source vector.

## 4. Write permissions: separating identities and enforcement mechanisms

A bot authorized to open PRs still needs somewhere to push commits. On GitHub, `Contents` write permission to push does not by itself enforce a “propose-only” model; branch protections/rulesets and bypass permissions govern how the bot can land changes onto main.

| Identity/function | Required permission by design | Recommended scope |
| --- | --- | --- |
| Argo CD reads config | Read repository/ref to deploy | Allowed config repo; no push rights needed to render |
| Updater reads registry | List/read tags, manifests per strategy | Selected image repository |
| Bot writes proposals | Create/push head in config repository | Specific repository, policy-permitted branches |
| Bot opens PR | Call API to read/create PRs on SCM | Same repository/provider; API-compatible credential |
| Merge person/workflow | Accept changes passing checks/reviews | Per branch policy and operational assignment |
| Argo CD syncs workload | Kubernetes/Argo CD permissions for app | Designed cluster/namespace/kinds |

With a GitHub fine-grained token/App, the PR creation API requires `Pull requests` write; Git push and merge APIs have separate permission requirements. Do not interpret a token having `Contents` write as “unable to merge”. Verify that branch rules apply to that bot/App and that the bot is excluded from bypass lists. See [GitHub Pull requests API](https://docs.github.com/en/rest/pulls/pulls#create-a-pull-request).

Practical decisions for the lab:

1. Use a dedicated lab repository; install/scope the bot solely to that repository.
2. Main requires PRs, checks, and reviews; disallow direct bot push/bypass, force push, or deleting deployment branches.
3. The bot can create head branches in the repo; head prefix rules do not accidentally block branches it generates.
4. Edits to branch rules, check workflows, ImageUpdater policy, and credentials are controlled by the platform owner.
5. Never grant repository/organization admin or cluster-admin just to fix a PR creation error.

This is the lab's permission design, not a claim that every SCM supports per-file ACLs. If an SCM/token is scoped only to the repository level, paths in the CR are behavioral settings, not ACLs protecting remaining files. When strict boundaries across teams/environments are needed, use separate repositories or suitable policy mechanisms.

## 5. Credentials and connectivity for two different channels

### 5.1. Git transport and SCM API

A successful Git push does not prove the bot can open a PR. An SSH key working for Git does not supply a bearer token for the native PR creation API. For the GitHub example in this lesson, use HTTPS with a PAT or a supported GitHub App; do not put an SSH secret into PR mode expecting the controller to convert it into a token.

A Secret referenced via `git:secret:<name>` must reside in the same namespace as the ImageUpdater CR per the current API, and the controller's ServiceAccount must be allowed to read it. Examples will use `git:secret:image-pr-writer` in namespace `argocd`. Provision the secret through your platform's secret management mechanism; never commit tokens to config repositories.

Secret contract details for administrators to prepare:

| Selected auth method | Keys per tool documentation | What to verify |
| --- | --- | --- |
| HTTPS user + PAT | `username`, `password`; set `insecure` to string `"false"` | Real token in password, right repo/scope, expiry/rotation managed |
| GitHub App | `githubAppID`, `githubAppInstallationID`, `githubAppPrivateKey`; proper TLS config | App installed on right repo with required permissions |
| SSH for Git-only fallback | `sshPrivateKey`; set `insecure` to string `"false"` | Host key trusted; PR-opening API handled by another identity |

Never pass tokens/private keys via `--from-literal` in terminals with shared history/logs. Never print `kubectl get secret -o yaml`, decoded secrets, or full environment dumps when debugging authentication.

### 5.2. Verifying trust instead of disabling verification

For secret-based configurations, configure TLS/SSH verification explicitly per version and prepare CA/known hosts. Do not assume Argo CD's reader credentials automatically carry all trust/config into another controller.

The SCM API and Git transport can use different hosts, especially in enterprise setups. Inspect repository URL, API host, proxies, CAs, and routes from the controller Pod. An API certificate failure after a successful push is not solved by broadening token scopes.

Current docs distinguish trust paths for SCM API vs. Git transport, as well as different defaults across credential types; check [Git credentials and TLS](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/#specifying-git-credentials) for your running version. If the controller cannot satisfy your system's server verification policy, use another verified flow rather than disabling verification to proceed.

### 5.3. Secret references are also permission to act as an identity

Anyone able to edit a CR to pick a secret can make the controller act under that identity if RBAC and controller mechanics allow it. Therefore, govern write access to ImageUpdater CRs and secret references alongside credentials themselves, rather than merely hiding token values.

An AppProject restricting Application sources/destinations/kinds does not replace SCM permissions, ServiceAccount Secret-read rights, or policy on who can edit CRs. Choosing Git write-back also does not automatically revoke broad Kubernetes permissions the controller already holds from an earlier install.

## 6. PR policies enforced at the SCM

An open PR can still be merged prematurely by a bot or staff if branch policy does not require checks. Set these rules on main before enabling the updater:

| Condition | Purpose in the lab |
| --- | --- |
| Require PR and independent review | Separate proposer from approver |
| Explicitly named required checks | Block merge when render/policy/artifact validation fails |
| Dismiss stale approvals on head updates per policy | Prevent old approvals from applying to unreviewed new content |
| No bypass for the bot | Prevent bot tokens from landing changes straight onto main |
| Block force push/deletion on main | Preserve deployment history/source per workflow |
| Require up-to-date branch or merge queue if used | Evaluate combined result against moving base |

Available features and enforcement scope depend on SCM/plan/ruleset. On GitHub, branch protection has an option applying restrictions to administrators/bypass actors too; verify effective settings, not just rule names. See [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Example `CODEOWNERS` for the lab repository, replacing org/teams with real owners:

```text
/apps/promo-web/lab/ @example-org/app-release-reviewers
/control/ @example-org/platform-reviewers
/.github/ @example-org/platform-reviewers
```

`CODEOWNERS` assigns review responsibility; making those approvals mandatory for merge also requires enabling the corresponding requirement. Protect both `CODEOWNERS` and check workflows, otherwise a change could modify its own reviewers/checks. See [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

PR CI should at minimum verify the set of modified files, render with the right tool/version, ensure the image moves only to permitted artifacts, and prevent expanding resources/destinations/permissions. Manifest validation needs neither push tokens nor production kubeconfigs. Never check out and execute untrusted scripts from the head branch inside a job holding write tokens. See [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use).

## 7. Lab: Application reads only main, updater only proposes

### 7.1. Prerequisites and scope

Examples use GitHub to illustrate native PR configuration. Replace all org/repo/registry placeholders with real lab resources before running. Never use production repositories to test permissions.

| Component | Illustrative value |
| --- | --- |
| Config repository | `https://github.com/example-org/image-pr-lab.git` |
| Base/branch tracked by Application | `main` |
| Image repository | `registry.example.com/lab/promo-web` |
| Application and project | `image-pr-lab` |
| Control namespace | `argocd` |
| Workload namespace | `image-pr-workload` |
| Kubernetes / Argo CD CLI context | `gitops-lab` / `lab-control` |
| Platform-provisioned writer Secret | `image-pr-writer` in namespace argocd |

Argo CD, an Image Updater controller/CRD supporting the chosen config, source reader, registry access, and writer configured per policy above must already be present. This lesson does not reinstall controllers/CRDs or alter shared permissions.

The registry fixture holds exactly two stable builds, 1.8.1 and 1.8.2, of the lab HTTP image serving port 8080 where `GET /` succeeds. Stable tags are not reassigned and match node platform. Keep the fixture stable during testing so no other candidates appear mid-run.

Repository tree:

```text
image-pr-lab/
├── apps/promo-web/lab/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    ├── application.yaml
    └── image-updater.yaml
```

The workload Application reads only `apps/promo-web/lab`. Control files are administered separately; the workload project must not deploy these control resources.

### 7.2. Baseline 1.8.1 workload

`apps/promo-web/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
images:
  - name: registry.example.com/lab/promo-web
    newTag: 1.8.1
```

`apps/promo-web/lab/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: promo-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: promo-web
  template:
    metadata:
      labels:
        app: promo-web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/lab/promo-web:1.8.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

`apps/promo-web/lab/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: promo-web
spec:
  selector:
    app: promo-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Render inside the lab repository workspace:

```powershell
kubectl kustomize apps/promo-web/lab
```

Output must contain strictly two resources, no placeholders, and image 1.8.1. If the image needs pull secrets or different probes/resources, establish a working baseline before testing the updater; the updater's registry rights do not grant Pods pull rights.

### 7.3. Project and manual-sync Application

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: image-pr-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://github.com/example-org/image-pr-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: image-pr-workload
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
```

`control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: image-pr-lab
  namespace: argocd
  labels:
    learning.example.com/image-workflow: reviewed-lab
spec:
  project: image-pr-lab
  source:
    repoURL: https://github.com/example-org/image-pr-lab.git
    targetRevision: main
    path: apps/promo-web/lab
  destination:
    server: https://kubernetes.default.svc
    namespace: image-pr-workload
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Replace the Git URL in both files. The destination cluster here is the cluster hosting lab Argo CD. The Project restricts workload sources/destinations/kinds per [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/). Automated sync is off in this lesson so the merge step and deployment step can be observed separately.

Commit/push base configs to main per lab workflow, confirm name/context/namespace do not belong to another app, then seed:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace image-pr-workload
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get image-pr-lab --refresh --argocd-context lab-control
argocd app manifests image-pr-lab --argocd-context lab-control
argocd app diff image-pr-lab --argocd-context lab-control
```

If the namespace already exists, verify ownership rather than deleting and recreating it. Once diff/inventory are right, sync the baseline:

```powershell
argocd app sync image-pr-lab --argocd-context lab-control
argocd app wait image-pr-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-workload rollout status deployment/promo-web --timeout=240s
```

Verify desired/live image is 1.8.1 and the application works. Do not create the ImageUpdater CR until main is protected and the writer has been verified against its expected repository/branch scope.

## 8. Configuring native PR once support is confirmed

`control/image-updater.yaml` for the same GitHub repository:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: reviewed-image-lab
  namespace: argocd
spec:
  writeBackConfig:
    method: git:secret:image-pr-writer
    gitConfig:
      repository: https://github.com/example-org/image-pr-lab.git
      branch: main
      writeBackTarget: kustomization:/apps/promo-web/lab
      pullRequest:
        github: {}
  applicationRefs:
    - namePattern: image-pr-lab
      labelSelectors:
        matchLabels:
          learning.example.com/image-workflow: reviewed-lab
      useAnnotations: false
      images:
        - alias: web
          imageName: registry.example.com/lab/promo-web:1.8.x
          commonUpdateSettings:
            updateStrategy: semver
            forceUpdate: false
            allowTags: 'regexp:^1[.]8[.][0-9]+$'
          manifestTargets:
            kustomize:
              name: registry.example.com/lab/promo-web
```

Adjust real repository/image values and verify these points before applying:

- The CR sits in the Application's namespace; `metadata.namespace: argocd` is not the workload namespace. Do not add `spec.namespace`.
- Exact `namePattern` combined with labels targets only the single lab Application. Do not let other CRs/bots manage the same image.
- `useAnnotations: false` keeps configuration in the CR; do not turn on annotation mode and assume writeBackConfig/images here still govern behavior as before.
- `branch: main` is the PR base. The controller creates the head; the Application keeps reading main.
- `writeBackTarget` points to the Kustomization directory from the repository root, not a filename. The expected PR updates `newTag` in that exact file.
- `manifestTargets.kustomize.name` maps the original image name; alias web does not automatically match every container named web.

The current GitConfig/PullRequest structure requires exactly one provider inside the `pullRequest` block. This example specifies only `github`; do not declare both `github` and `gitlab` expecting “auto-detection”. Check [Image Updater API types](https://github.com/argoproj-labs/argocd-image-updater/blob/master/api/v1alpha1/imageupdater_types.go) and your installed schema; master code is a current reference, not a substitute for the installed API.

Tag set/strategy constrains candidates; in the stable fixture, 1.8.2 is the highest eligible patch. It does not prove the artifact was tested or reviewers agreed to release it. See [Image configuration](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/).

Validate schema with server dry-run first, in the lab context:

```powershell
kubectl --context gitops-lab -n argocd apply --dry-run=server --validate=strict -f control/image-updater.yaml
```

A successful dry-run only confirms the request passed corresponding schema/admission checks; it does not prove Git credentials, SCM API, branch policies, or write-back work. If your installed tool version lacks these options/fields, stop the native PR path and use the appropriate option in section 11.

Review/commit control config via the lab's owning source, then apply:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/image-updater.yaml
$iu = kubectl --context gitops-lab -n argocd get imageupdaters.argocd-image-updater.argoproj.io reviewed-image-lab -o json | ConvertFrom-Json
$iu.spec.writeBackConfig
$iu.status.conditions
$iu.status.recentUpdates
```

Read back the live CR to confirm pullRequest/provider/base/target remain intact after admission/defaulting. Monitor generation, observedGeneration, and check timestamps per your schema. Updater status/logs help diagnose selection/write errors, not replace inspecting the PR and Argo CD sources.

Current documentation describes PR mode generating head branches from target/update sets and avoiding duplicate PRs when an open PR with the same head/base already exists. This is not a repository-wide lock, does not mean only one PR can exist across all image updates, and does not automatically resolve conflicts with another bot.

## 9. Verifying before merge: a proposal is not yet desired state

### 9.1. Inspecting the actual PR and head commit

Use an independent SCM reader account or SCM UI; for example, an appropriately logged-in GitHub CLI:

```powershell
gh pr list --repo example-org/image-pr-lab --base main --state open --json number,url,headRefName,headRefOid,baseRefName,title
```

Select the exact PR created by the lab update and note its PR number/URL. The example below uses 123; substitute the actual number:

```powershell
$prNumber = 123
gh pr view $prNumber --repo example-org/image-pr-lab --json number,url,headRefName,headRefOid,baseRefName,state,isDraft,reviewDecision,statusCheckRollup,files
gh pr diff $prNumber --repo example-org/image-pr-lab
```

These commands inspect the current snapshot. Whenever head changes, re-read commits/checks/diff; reviewing an older snapshot does not prove a new snapshot passed the same gates. See [gh pr view](https://cli.github.com/manual/gh_pr_view) and [gh pr diff](https://cli.github.com/manual/gh_pr_diff).

A valid PR for the fixture must show:

| Evidence | Expectation |
| --- | --- |
| Repository/base | Exact lab config repo and main |
| Head | Proposal branch of the defined workflow, record its SHA |
| Diff | Only the target image/version in the lab Kustomization; no changes to destination, RBAC, secrets, or control workflows |
| Artifact | 1.8.2 matching allowed content/build and node platform |
| Checks | Render/policy/artifact checks ran against effective PR contents |
| Review | Required owners per branch policy, not merely a bot-applied label |

If using default write-back instead of kustomization, the file may be `.argocd-source-<app>.yaml` in the source path; CI must understand that format. Argo CD supports reading source overrides in Git as described at [Store Overrides In Git](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/#store-overrides-in-git). Never rely on “Git has a commit” while ignoring whether that file actually affects rendering.

### 9.2. Inspecting the Application while the PR is still open

```powershell
$app = argocd app get image-pr-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.spec.source
$app.status.sync
argocd app manifests image-pr-lab --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-workload get deployment promo-web -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
```

Expect the Application to still track main, with desired/live remaining 1.8.1 while main is unchanged. The app may show Synced/Healthy at the old version: that is expected behavior, not proof the PR deployed.

If image 1.8.2 already appears before merge, find out why: the Application tracks head, a direct source override exists, another writer changed main, or tools are using the wrong context. Never merge just to “sync history” before understanding out-of-band changes.

### 9.3. Merge is a separate approval action

Only a person/workflow authorized by policy merges once checks/reviews pass. The lab configures no bot auto-approve/auto-merge; inspect other SCM automations as well so a label or integration does not accidentally enable that behavior.

If auto-merge is needed in a real design, explicitly define artifact/environment/checks/review conditions and enforce them in the SCM. Adding “approved” to a title or label does not create a permission boundary.

Closing a PR without merging rejects only that current proposal. If the image remains eligible and the updater remains active, do not treat closing a PR as blacklisting the image or a durable pause. Update policy/freeze in the owning source when further proposals must be prevented.

## 10. After merge: confirming the commit is read and the image is deployed

### 10.1. Recording the accepted source

```powershell
gh pr view $prNumber --repo example-org/image-pr-lab --json number,state,mergedAt,mergeCommit,headRefOid,baseRefName,url
```

The pre-merge head commit can differ from the commit on main after squash/rebase/merge. Do not use a PR head SHA to insist Argo CD must report that exact SHA.

In a lab config repo workspace verified to point to the right origin remote, fetch current main:

```powershell
git remote get-url origin
$mainRef = git ls-remote --exit-code origin refs/heads/main
if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve accepted main revision' }
$acceptedMain = ($mainRef -split '\s+')[0]
$acceptedMain
```

Confirm this main contains the merged change and nothing outside observation scope. For the lab, keep main/fixture steady during the verification window. If main has moved further ahead, inspect the desired state of the new tip and commit relationship; do not declare an older PR as the current deployed state merely because it was merged earlier.

Tracking a branch differs from pinning a SHA/tag; see [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/). With multi-repository sources, record the corresponding revision set rather than a single `acceptedMain`.

### 10.2. Refreshing and inspecting manifests/diff before sync

```powershell
$app = argocd app get image-pr-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.status.sync.revision
$app.status.sync.status
argocd app manifests image-pr-lab --argocd-context lab-control
argocd app diff image-pr-lab --argocd-context lab-control
```

Wait until Argo CD compares the accepted revision; confirm source repo/path/targetRevision/destination remain right, manifests render image 1.8.2, and diff shows only intended changes. A manual-sync app can show OutOfSync after merge while the workload remains on 1.8.1. That is a separate step from PR merge.

Do not work around an un-updated source with `app sync --revision <PR-head>`: that can bypass the accepted branch and intended policies. Identify the root cause in refresh/source pin/override/path first.

### 10.3. Syncing and verifying the outcome

Once source/diff are verified, run the lab sync from the Application's current source:

```powershell
argocd app sync image-pr-lab --argocd-context lab-control
argocd app wait image-pr-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-workload rollout status deployment/promo-web --timeout=240s
$app = argocd app get image-pr-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.status.sync.revision
$app.status.sync.status
$app.status.health.status
kubectl --context gitops-lab -n image-pr-workload get deployment promo-web -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
kubectl --context gitops-lab -n image-pr-workload get pods -l app=promo-web
```

Evidence must tie to the exact Application/cluster/effective source: accepted revision, Synced/Healthy, right desired/live image, and new Pods passing readiness; add HTTP tests per lab contract. A passing `wait` command alone can merely reflect old healthy state unless revision and image are cross-checked.

If an environment enables automated sync, merging can trigger rollout immediately on controller reconciliation, subject to sync policy/windows/permissions. Review/merge is the point permitting desired state to change, not a promise that a separate Deploy button still awaits. See [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 11. Without native PR: separating branch writer from PR opener

### 11.1. Git-only configuration to a proposal branch

Use this fallback branch only in place of native PR config, never running both for the same target. In versions supporting `base:target`/template syntax:

```yaml
writeBackConfig:
  method: git:secret:image-update-git
  gitConfig:
    repository: https://github.com/example-org/image-pr-lab.git
    branch: 'main:image-update-{{.SHA256}}'
    writeBackTarget: kustomization:/apps/promo-web/lab
```

There is no `pullRequest` block in the fallback. The updater writes the branch; CI/SCM automation uses separate API credentials to open the PR. The Application still tracks main. The Git writer may use SSH if chosen by the platform, while the API caller must hold an appropriate token.

If branch splitting is also absent from your installation, let CI/another bot make the entire config change in its own workspace and open the PR. Never let the updater push to main and hope CI opens a PR afterward to make up for missing review.

### 11.2. Contract for PR-opening automation

Inputs must suffice for verification:

```text
repository: allowed lab repository
base: main
head: bot-created branch and current SHA
allowed target: apps/promo-web/lab/kustomization.yaml
application/environment: image-pr-lab / lab
artifact: verified repository + tag/digest
```

CI must validate head provenance, right base, diff touching only permitted fields/files, and matching artifact. Branch prefixes, PR titles, or SHA hashes in branch names do not prove contents are trustworthy.

A workflow can be implemented as follows:

1. Receive the branch/candidate event and fetch head from SCM, never trusting unverified payload-claimed values.
2. Read/render changes in a job without write tokens; never execute arbitrary scripts from head.
3. A trusted job receives only verified results, re-checks the head SHA, and opens the PR with a scoped token.
4. Lock concurrency by repo/base/target and candidate; query existing PRs before creating one.
5. If head changed, re-validate; if already merged, record it; if closed/rejected, follow policy rather than reopening endlessly.
6. Store URL, base/head SHAs, and validation results for traceability; never log credentials.

Check-then-create is not atomic. Two jobs can still both observe “no PR yet”; serialize with a lock and handle API responses properly. A timeout during PR creation is an indeterminate result, not proof the server failed to create it.

### 11.3. Example GitHub CLI steps after head is validated

This is only the API-call portion inside the trusted job, excluding the full validation pipeline. Use `gh` supplied with an appropriate token via CI secret mechanisms. Never embed tokens in scripts.

```powershell
$repoSlug = 'example-org/image-pr-lab'
$baseBranch = 'main'
$headBranch = 'image-update-<actual-hash-from-bot-branch>'

# Only proceed after replacing placeholders and verifying repo/base/head/diff.
if ($headBranch.Contains('<')) { throw 'Resolve and validate the actual head branch first' }
$existingJson = gh pr list --repo $repoSlug --base $baseBranch --head $headBranch --state all --limit 100 --json number,state,url,headRefOid,baseRefName
if ($LASTEXITCODE -ne 0) { throw 'Cannot read existing pull requests' }
$existing = @($existingJson | ConvertFrom-Json)
$existing
```

Pagination/limits must be handled at system scale; never treat a truncated list as proving no PR ever existed. In a lab with a single update/candidate, inspect SCM history whenever results are ambiguous. See [gh pr list](https://cli.github.com/manual/gh_pr_list).

If an OPEN PR exists, reuse its URL and verify head without creating another. If MERGED, verify changes landed on base. If CLOSED without merge, follow your defined rejection/retry decision. Only create when no PR is proven to exist and the lock still belongs to this job.

Prepare a reviewable description using a UTF-8 file outside the checkout instead of interpolating multi-line bodies in shell args:

```powershell
$bodyPath = Join-Path ([IO.Path]::GetTempPath()) ('image-pr-body-' + [Guid]::NewGuid().ToString('N') + '.md')
$body = @"
Update promo-web in lab from 1.8.1 to 1.8.2.

Target: apps/promo-web/lab/kustomization.yaml
Base: $baseBranch
Head: $headBranch

Validation: attach the actual render, policy and artifact evidence.
Deployment: Argo CD still follows main; merge does not prove rollout success.
"@
[IO.File]::WriteAllText($bodyPath, $body, [Text.UTF8Encoding]::new($false))

gh pr create --repo $repoSlug --base $baseBranch --head $headBranch --title 'chore: update promo-web image in lab' --body-file $bodyPath --no-maintainer-edit
$createExitCode = $LASTEXITCODE
if ($createExitCode -ne 0) {
    gh pr list --repo $repoSlug --base $baseBranch --head $headBranch --state all --limit 100 --json number,state,url,headRefOid
    throw 'Creation outcome requires reconciliation; inspect SCM before any retry'
}
```

Run the create snippet only after the preconditions above, replacing placeholder notes in the body with real evidence. Skipping unexecuted “validation” text does not turn it into a passing check. After creation, read back URL/head/base on the SCM and record the outcome.

`--body-file` and `--base`/`--head` explicitly specify content/targets; `--no-maintainer-edit` does not replace writer permissions or branch rules. See [gh pr create](https://cli.github.com/manual/gh_pr_create). Do not treat `gh pr create --dry-run` as an absolute promise of no remote writes: CLI docs note it can still push Git.

CI fallback is an external component requiring its own operations, rotation, and retry handling. It does not magically turn an older Image Updater version into native PR mode and must not run concurrently with a native PR bot for the same update.

## 12. Contention, stale PRs, and rejected changes

### 12.1. Multiple updates while a PR is open

Two common policies require an intentional choice:

| Proposed policy | Benefit | What to manage |
| --- | --- | --- |
| One fixed candidate/PR | Reviewers inspect a stable snapshot | Older PR may be superseded by newer candidate; needs explicit superseding/cleanup |
| One rolling PR updated per app/environment group | Fewer PRs | Head updates require re-running checks/reviews; never carry over old approvals casually |

Do not assume the controller supports your preferred policy merely because head names contain a hash. Across upgrades, head-naming rules can change; inspect old and new PRs/branches to avoid duplicate proposals for the same target. Never auto-delete old PRs before confirming they are superseded or no longer needed by reviewers.

One bot updating Kustomization while another bot updates source overrides can produce a valid-looking PR that renders a different image. Choose one owner per image config location and verify the final manifest.

### 12.2. Conflicts and non-fast-forward errors

When a push is rejected because the branch moved, fetch/recompute against current base or regenerate the proposal per policy, then re-render/re-review. Never force push to main. If updating an existing head is required, define force/lease/review policies separately; lesson examples do not call for force push.

Git distinguishes fast-forward updates from history-overwriting cases; see [git push](https://git-scm.com/docs/git-push). Never fix conflicts by expanding token permissions or disabling branch rules.

### 12.3. Freezing before rollback or long-term rejection

If artifact 1.8.2 must be stopped from further proposals, update image policy or freeze the updater for that exact target via the CR's owning source, wait for the controller to observe the new config, then clean up open PRs/branches. For example, a wildcard ignore tag filter stops new candidates within that image's scope:

```yaml
commonUpdateSettings:
  updateStrategy: semver
  forceUpdate: false
  ignoreTags:
    - '*'
```

This does not revert pushed commits, close PRs, remove source overrides, or abort running operations. Separate pause/freeze actions from cleaning up already-generated changes.

After deployment, rollback via Git must return the accepted desired state to an appropriate artifact, evaluate data/migrations, and verify runtime. If you only patch the live Deployment while the updater/Argo CD still follows the newer desired image, reconciliation can bring it right back. Reverting a PR without blocking why the bot re-proposed it can also create an update loop.

Retain old artifacts and usable build provenance per retention policy. An old tag still visible in Git does not prove the registry still keeps all manifests/layers or that the image still works with current data.

## 13. Diagnosing by failing boundary

| Symptom | Boundary to inspect | Resolution direction |
| --- | --- | --- |
| CR rejects pullRequest | Controller/CRD/API version | Check actual installation; do not drop field and let bot write main |
| Schema valid yet no app matched | Namespace, exact name/label, source type | Fix scope to exact app; do not open namespace-wide glob to test |
| Candidate found yet push fails | Git URL, writer auth, branch policy, trust | Separate credential errors, TLS, and policy rejections |
| Push succeeds yet PR not opened | API token/provider/endpoint/rate limit | SSH push does not prove an API token exists |
| PR created without labels | Labeling step/auxiliary rights | Inspect PR/checks directly; labels must never be the sole guardrail |
| PR open yet workload changes pre-merge | Application tracking head, override, or another writer | Stop conflicting write path and identify desired-state source |
| Merged yet app stays on old image | Pin/branch/path/override file/source vector | Read effective source and render, not just PR status |
| App Healthy yet on old version | Revision/image not cross-checked | Check accepted revision and desired/live images |
| Main changed without review | Direct-write mode or bot has bypass | Revoke bad bypass path, fix policy before re-enabling |
| PR create timed out and retry created duplicate | Unreconciled API result / missing lock | Query by repo/base/head and verify before creating again |
| Closed PR keeps reappearing | Candidate/policy still allows it | Record rejection in policy or effective freeze |
| Token expires after some time | Credential lifecycle | Rotate via secret manager, verify both Git and API without printing secrets |

Never troubleshoot every error with hard refresh, controller restarts, or admin grants. Find the last step with verified success and inspect the very next boundary.

## 14. Completion criteria and lab cleanup

The design portion is complete when you can pinpoint the source the Application tracks, proposal base/head, written file/field, read/write/merge identities, and the SCM mechanism blocking direct writes to main. Explain why pushing a separate branch does not create a PR by itself and when CI fallback is required.

The lab is complete when you have a consistent evidence chain: baseline 1.8.1, PR on the right target selecting 1.8.2, main/workload unchanged before merge, checks/reviews per policy, accepted commit post-merge, Argo CD rendering the right image, and rollout passing criteria. If only PR creation succeeded, report that exact milestone rather than calling it a successful deployment.

When cleaning up, stop the updater/CI from generating new proposals via the owning source first, confirm it took effect, then handle lab PRs/branches per actual state. Never delete someone else's PR head or shared deployment branches. Writers/tokens/App installations may only be revoked once confirmed dedicated to the lab.

Then explicitly choose whether to keep or delete the Application/workload per actual finalizers/cascade and ownership. Clean up only verified lab namespaces/resources; never delete shared CRDs, controllers, shared credentials, or artifacts used by other environments. Freezing the bot does not automatically clean up generated changes nor replace verifying remaining desired state.