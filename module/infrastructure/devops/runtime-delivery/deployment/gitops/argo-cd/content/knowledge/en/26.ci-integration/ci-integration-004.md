# Creating Commits or Pull Requests to Update Deployment Versions

A CI job finishing a build does not mean the environment has selected the new artifact. The next step in GitOps is making a traceable change to the configuration source: either a direct commit where policy allows, or a branch and pull request for pre-merge review. Argo CD then reads the official source and reconciles the cluster.

This lesson focuses on building a reliable configuration update step: accepting validated inputs, modifying the exact field, detecting no-ops, creating commits/PRs, and handling re-runs or concurrent changes. Deployment itself is verified separately and is not inferred from a successful push.

## 1. Choosing Job Output Based on Environment Policy

| Configuration Write Method | When It Fits | Key Conditions |
| --- | --- | --- |
| Direct commit to tracked branch | Environments where automation is permitted to update within clear scope | Permissions/validation and history suffice to assess impact as soon as the branch moves |
| Branch + PR | Needs review, required checks, or separation of proposal from approval | Job must create/update the PR, not just push a branch and consider itself done |
| Emit proposal artifact for another system | Dedicated release orchestrator exists | Handoff contract and completion states must be explicit |

Both commits and PRs require valid configuration contents. A PR is not automatically safe if the bot can bypass merges or if authors can alter validation. Conversely, an authorized direct-commit workflow still needs permission limits, checks, and recovery mechanisms.

Argo CD outlines the flow where CI publishes an image, updates manifests, and pushes changes to Git; calling sync from CI is optional depending on architecture. See [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

## 2. Input and Output Contract

### 2.1. Inputs Must Suffice to Select the Exact Target

| Field | Example Meaning | Required Validation |
| --- | --- | --- |
| Application | `demo-web` | Belongs to the set of apps the job is allowed to update |
| Environment | `staging` | Maps to an explicitly defined path/branch; never accept arbitrary paths |
| Artifact | Valid image repository + digest or version | Exists in registry, matches build source and platform |
| Source commit | Code built/tested | Taken from trusted job/evidence |
| Build identifier | Release job ID | Valid for metadata usage, not an arbitrary shell string |
| Config repository / base branch | Desired state source | Allow-listed and compliant with environment policy |
| Mode | Commit or PR | Configured by policy, not self-selected to bypass review |

Never grab an arbitrary image reference from an untrusted PR comment and feed it straight into production configuration. Verify the provenance of the payload and constrain the values the job may use.

### 2.2. Distinguishing Completion States

A reference set of states:

```text
NO_CHANGE            artifact already matches desired value on checked base
COMMITTED            local commit created, remote push not yet proven
PUSHED               commit/branch exists on remote
PROPOSAL_OPEN        PR open for specific change, not yet merged
ALREADY_PROPOSED     verified matching proposal already exists
MERGED               change entered official source
DEPLOYED_VERIFIED    revision/resource/runtime verified per separate criteria
FAILED_OR_BLOCKED    operation error or decision criteria not met
```

Do not use a single "success" label for pushing a branch, opening a PR, and deploying. Tracking systems need to know at which step the pipeline fulfilled its responsibility.

`NO_CHANGE` also does not mean the live workload is correct. It only states that the checked configuration source already contains the input artifact; Argo CD might still be unsynced or the runtime might be unhealthy.

## 3. Single Source of Truth for Effective Version

| Source Format | Typical Update Location | Risks to Verify |
| --- | --- | --- |
| Plain manifest | Image of the exact kind/name/container | Accidentally editing sidecar/init containers or another environment |
| Kustomize | `images` in the selected overlay | Other overrides in Application/base nullify the edited file |
| Helm | Values/parameters per chart interface | Key unused by chart or overridden by higher-precedence layer |
| Helm repository chart | Chart version in managed Application/source | Changing chart version may alter many things beyond image |
| ApplicationSet / App of Apps | Application-generating source or catalog/pin | Editing a live child Application may be reconciled back |

Inspect rendered manifests, not just values inside a single file. If an app is pinned to an old config SHA, a new commit to the branch will not change its revision. If an app tracks a branch, detecting a new commit can alter desired state. See [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

## 4. Lab and Prerequisites

The lab demonstrates a job updating the image of a staging Deployment in a config repository. The Deployment manifest uses JSON so PowerShell can manipulate its structure using built-in tools without whole-file text replacement. Argo CD directory sources can read JSON manifests.

Prerequisites:

- A lab config repository with branch `main`, Git credentials provisioned outside source, and defined commit/PR policies.
- PowerShell 7 and Git; plus GitHub CLI if practicing the GitHub PR path.
- Two published images of the lab HTTP app, with digests called D1 and D2.
- If running the deployment section: working Argo CD and lab cluster, nodes able to pull the images, app serving `GET /` on port 8080, matching platform and lab resources.
- CI receives only Git/PR permissions; cluster seeding and observation use a separate admin identity.

This lesson does not build applications or provision registry credentials. Do not fabricate a fake 64-character digest to test rollout; use real values from verified publish results. If practicing only the Git/PR portion, you may stop before deployment, but do not call that a successful deploy.

Illustrative values:

| Component | Value |
| --- | --- |
| Config repository | `https://git.example.com/team/deployment-version-demo.git` |
| Image repository | `registry.example.com/team/demo-web` |
| Target path | `apps/demo/staging/deployment.json` |
| Kubernetes context | `gitops-lab` |
| Workload namespace | `ci-version-staging` |
| Argo CD CLI context | `lab-control` |
| Application / project | `ci-version-staging` |

Structure:

```text
deployment-version-demo/
├── apps/demo/staging/
│   ├── deployment.json
│   └── service.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

The control folder belongs to administrators and needs its own policy. The bot does not need permission to edit projects or destinations just to update an image.

## 5. Initial Manifest and Argo CD Source

### 5.1. Deployment Using D1

`apps/demo/staging/deployment.json`:

```json
{
  "apiVersion": "apps/v1",
  "kind": "Deployment",
  "metadata": {
    "name": "version-update-demo",
    "labels": {
      "learning.example.com/lab": "ci-version-update"
    }
  },
  "spec": {
    "replicas": 2,
    "selector": {
      "matchLabels": {
        "app": "version-update-demo"
      }
    },
    "template": {
      "metadata": {
        "labels": {
          "app": "version-update-demo"
        }
      },
      "spec": {
        "automountServiceAccountToken": false,
        "containers": [
          {
            "name": "web",
            "image": "registry.example.com/team/demo-web@sha256:REPLACE_WITH_OLD_DIGEST_HEX",
            "ports": [
              {
                "name": "http",
                "containerPort": 8080
              }
            ],
            "readinessProbe": {
              "httpGet": {
                "path": "/",
                "port": "http"
              },
              "periodSeconds": 5
            },
            "resources": {
              "requests": {
                "cpu": "50m",
                "memory": "64Mi"
              },
              "limits": {
                "cpu": "250m",
                "memory": "128Mi"
              }
            }
          }
        ]
      }
    }
  }
}
```

Replace the entire image string with the real repository and D1 digest. Adjust resource/probe settings for your lab app before establishing the baseline if needed. Private registries must have pull credentials prepared by the platform beforehand; do not bundle credential provisioning into a subsequent image bump.

`apps/demo/staging/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: version-update-demo
spec:
  selector:
    app: version-update-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

### 5.2. Control Seed for Lab

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: ci-version-staging
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/team/deployment-version-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: ci-version-staging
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
  name: ci-version-staging
  namespace: argocd
spec:
  project: ci-version-staging
  source:
    repoURL: https://git.example.com/team/deployment-version-demo.git
    targetRevision: main
    path: apps/demo/staging
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: ci-version-staging
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Use your real Git URL. The lab uses manual sync so you can observe after changes land on `main`. `https://kubernetes.default.svc` targets the cluster where Argo CD is installed. If the app is already managed by a parent source/set, put the manifest there rather than creating dual ownership.

Review and merge the initial source. If practicing deployment, the admin verifies context/ownership, creates the namespace, and seeds:

```powershell
kubectl --context gitops-lab create namespace ci-version-staging
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get ci-version-staging --refresh --argocd-context lab-control
argocd app manifests ci-version-staging --argocd-context lab-control
argocd app diff ci-version-staging --argocd-context lab-control
```

If the namespace already exists, inspect it rather than deleting it to re-run commands. Outputs must show the Deployment/Service, image D1, and lab destination. Sync the approved config and confirm the baseline works before bumping to D2.

## 6. Preparing the Job Workspace Explicitly

### 6.1. Checking Native Command Exit Codes

In PowerShell, do not simply set `$ErrorActionPreference = 'Stop'` and assume every `git` error will halt the job across all runtime configurations. Check exit codes directly for native commands that must succeed.

A small helper for ordinary Git commands in the following steps:

```powershell
$ErrorActionPreference = 'Stop'

function Invoke-GitChecked {
  param([string[]]$GitArguments)
  $result = & git @GitArguments
  $gitExit = $LASTEXITCODE
  if ($gitExit -ne 0) {
    throw "Git operation failed with exit code $gitExit"
  }
  return $result
}
```

Commands with special exit codes like `git diff --quiet` are handled separately below. Do not lump every non-zero exit code under a single meaning.

### 6.2. Clean Checkout from a Known Base

Example where CI has checked out the config repository into `deployment-version-demo`:

```powershell
$repoDir = (Resolve-Path 'deployment-version-demo').Path
$targetRel = 'apps/demo/staging/deployment.json'
$imageRepository = 'registry.example.com/team/demo-web'
$newDigest = 'sha256:REPLACE_WITH_NEW_DIGEST_HEX'
$buildId = 'build-1042'

if ($newDigest -cnotmatch '^sha256:[0-9a-f]{64}$') {
  throw 'Invalid published image digest'
}
if ($buildId -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$') {
  throw 'Invalid build identifier'
}
$newImage = $imageRepository + '@' + $newDigest
$dirty = @(Invoke-GitChecked -GitArguments @('-C', $repoDir, 'status', '--porcelain'))
if ($dirty.Count -ne 0) { throw 'Workspace must be clean' }

Invoke-GitChecked -GitArguments @('-C', $repoDir, 'fetch', 'origin')
$baseCommit = Invoke-GitChecked -GitArguments @('-C', $repoDir, 'rev-parse', 'origin/main')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'switch', '--detach', $baseCommit)
```

Substitute real values before running. The repository, image, environment, and path in the example come from allow-listed job configs, not arbitrary strings passed from untrusted PRs.

Do not reset or wipe user modifications to force a clean checkout. Dedicated job workspaces starting from a known state prevent accidentally committing leftover files. A detached base is not an error; the job creates a proposal branch only after confirming there is a change.

## 7. Updating the Target Field and Detecting NO_CHANGE

### 7.1. Inspecting Target Before Writing

```powershell
$targetPath = Join-Path $repoDir $targetRel
$beforeText = [IO.File]::ReadAllText($targetPath)
$manifest = $beforeText | ConvertFrom-Json

if ($manifest.apiVersion -cne 'apps/v1' -or
    $manifest.kind -cne 'Deployment' -or
    $manifest.metadata.name -cne 'version-update-demo') {
  throw 'Unexpected manifest identity'
}
$web = @($manifest.spec.template.spec.containers | Where-Object name -CEQ 'web')
if ($web.Count -ne 1) { throw 'Expected exactly one web container' }
$oldImage = $web[0].image
if ($oldImage -ceq $newImage) {
  Write-Output 'RESULT=NO_CHANGE'
  exit 0
}
```

This block is designed for a standalone job script; `exit 0` ends the update job because no diff needs to be created. If wrapping into a function/library, return the corresponding status per system contract rather than terminating the host unexpectedly.

Do not create empty commits just to trigger deployments. If Git already specifies D2 while runtime is wrong, resolve that in the reconciliation/rollout layer; creating another identical commit does not substitute for investigating the root cause.

### 7.2. Verifying Only the Image Changed Structurally

```powershell
$beforeCanonical = ($beforeText | ConvertFrom-Json) | ConvertTo-Json -Depth 100
$web[0].image = $newImage
$afterText = $manifest | ConvertTo-Json -Depth 100

$verify = $afterText | ConvertFrom-Json
$verifyWeb = @($verify.spec.template.spec.containers | Where-Object name -CEQ 'web')
if ($verifyWeb.Count -ne 1 -or $verifyWeb[0].image -cne $newImage) {
  throw 'Image update verification failed'
}
$verifyWeb[0].image = $oldImage
$restoredCanonical = $verify | ConvertTo-Json -Depth 100
if ($restoredCanonical -cne $beforeCanonical) {
  throw 'Unexpected semantic change outside the selected image'
}

[IO.File]::WriteAllText(
  $targetPath,
  $afterText + [Environment]::NewLine,
  [Text.UTF8Encoding]::new($false)
)
```

This is a scope check tailored to a JSON manifest with a known lab schema. It does not replace Kubernetes validation, duplicate-key/general schema checks, or runtime checks. Serializers may alter formatting; use the same version/formatter as the baseline and inspect the text diff to keep PRs easy to review.

`ConvertTo-Json` needs sufficient depth for the manifest structure to avoid truncating content; see [ConvertTo-Json](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/convertto-json).

## 8. Checking the Diff and Creating a Commit

### 8.1. Allowing Only the Target File

Continuing in the job workspace:

```powershell
$changedFiles = @(Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--name-only'))
$untrackedFiles = @(Invoke-GitChecked -GitArguments @('-C', $repoDir, 'ls-files', '--others', '--exclude-standard'))
if ($changedFiles.Count -ne 1 -or $changedFiles[0] -cne $targetRel) {
  throw 'Unexpected changed file set'
}
if ($untrackedFiles.Count -ne 0) { throw 'Unexpected untracked files' }
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--check')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--', $targetRel)
```

Do not use `git add .` just because the job has its own workspace. Staging explicitly by path prevents accidentally committing logs, render outputs, credentials, or unexpected generated files.

If running validation/rendering produces files, write outputs to a temporary location outside the Application source, then re-verify the set of files to be staged. With the JSON lab, you can use platform validation; if calling Kubernetes server-side dry-run requires credentials, design a separate validation job with scoped permissions instead of giving admin kubeconfigs to the proposal job.

### 8.2. Distinguishing Diffs from Tool Errors

`git diff --quiet` returns exit code 0 when there is no difference and 1 when differences exist. Other exit codes must be treated as errors. See [git diff](https://git-scm.com/docs/git-diff).

Example if used as an extra guard:

```powershell
& git -C $repoDir diff --quiet -- $targetRel
$diffExit = $LASTEXITCODE
if ($diffExit -eq 0) {
  Write-Output 'RESULT=NO_CHANGE'
  exit 0
}
if ($diffExit -ne 1) { throw 'git diff failed' }
```

This block avoids calling `Invoke-GitChecked` because code 1 has a valid meaning. If a runner is configured to convert any non-zero native exit code into an exception, allow/handle expected codes in your CI wrapper. Never apply `|| true` indiscriminately to all errors and proceed to commit.

### 8.3. Creating a Proposal Branch with an Identifying Key

A branch named deterministically by environment/application/digest helps detect re-runs of the same proposal:

```powershell
$proposalBranch = 'promote/staging-demo-' + $newDigest.Substring(7)
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'switch', '-c', $proposalBranch)
```

This example is for a new proposal in a clean workspace. If the corresponding local/remote branch or PR already exists, do not blindly overwrite/delete it; follow the existing-proposal check flow described later. Including the full digest in the key prevents treating two digests sharing a short prefix as the same release.

Git supports creating a branch during switch; see [git switch](https://git-scm.com/docs/git-switch). Do not use branch-reset flags merely to make re-runs appear successful.

### 8.4. Staging and Committing Strictly Within Scope

Configure the bot's commit author per your organization inside the job workspace without altering global Git config on shared machines:

```powershell
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'config', '--local', 'user.name', 'Config Promotion Bot')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'config', '--local', 'user.email', 'config-promotion@example.test')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'add', '--', $targetRel)
$stagedFiles = @(Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--cached', '--name-only'))
if ($stagedFiles.Count -ne 1 -or $stagedFiles[0] -cne $targetRel) {
  throw 'Unexpected staged file set'
}
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--cached', '--check')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'commit', '-m', "Promote demo staging to $buildId")
$configProposalCommit = Invoke-GitChecked -GitArguments @('-C', $repoDir, 'rev-parse', 'HEAD')
```

Replace name/email with your bot identity. Commit authorship is not authentication: Git server audits and the credential actor identify who actually had push permission.

At this point, only `COMMITTED` has been reached. There is no proof yet that the commit is on the remote, a PR is open, or the environment has changed.

## 9. PR Path: Push Branch and Open Proposal

### 9.1. Pushing a Specific Ref

```powershell
$proposalRefspec = 'HEAD:refs/heads/' + $proposalBranch
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'push', '--set-upstream', 'origin', $proposalRefspec)
```

An explicit refspec prevents pushing unintended refs due to runner default push configs. A successful push means the branch/commit is on the remote, not that it has entered `main`.

Never embed tokens in URLs or print credentials to logs for debugging. CI provides Git credentials through the chosen mechanism; API tokens for creating PRs and Git credentials may have different scopes or authentication methods.

### 9.2. Example Opening a PR with GitHub CLI

If using GitHub or GitHub Enterprise supporting this tool, prepare `gh` and automation auth outside source. Substitute real repository/host values. With GitLab or Bitbucket, use equivalent APIs/tools under the same contract.

PR body content should be built from verified values and written to a temporary file outside the Git checkout:

```powershell
$githubRepo = 'example/deployment-version-demo'
$sourceCommit = 'REPLACE_WITH_VERIFIED_SOURCE_COMMIT'
$buildUrl = 'https://ci.example.test/builds/build-1042'
$bodyPath = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName())
$body = @"
Bump demo staging web container image from current artifact to verified artifact.

Application: ci-version-staging
Path: apps/demo/staging/deployment.json
Base config commit: $baseCommit
Proposal config commit: $configProposalCommit
Old image: $oldImage
New image: $newImage
Source commit: $sourceCommit
Build evidence: $buildUrl

Scope: web container image only; no changes to identity, Service, or destination.
Validation: structural and diff-scope checks; attach actual test results here.
Deploy: Application tracks main, manual sync in lab after merge.
Recovery: propose a new commit/PR reverting to an approved artifact if eligible.

Promotion-Key: staging/demo/$newDigest
"@
[IO.File]::WriteAllText($bodyPath, $body, [Text.UTF8Encoding]::new($false))
$prTitle = "Promote demo staging to $buildId"
& gh pr create --repo $githubRepo --base main --head $proposalBranch --title $prTitle --body-file $bodyPath
if ($LASTEXITCODE -ne 0) { throw 'PR creation failed; inspect remote state before retry' }
```

Substitute real source commit and build URL evidence before creating the PR. The temp file and body text are job artifacts, not files to commit into the manifest path. Review the body text to ensure you do not accidentally claim validations that have not run.

`--body-file` keeps multiline content clean without escaping newlines into one long command. GitHub CLI documents its flags in [gh pr create](https://cli.github.com/manual/gh_pr_create).

After creation, the job should record the PR number/URL, head SHA, and promotion key from the platform's API output. Do not log merely "pushed" when the job's responsibility is opening a PR.

### 9.3. Handling Existing PRs

You can query open PRs by base/head using a read command:

```powershell
$openPrJson = & gh pr list --repo $githubRepo --base main --head $proposalBranch --state open --json number,url,headRefName
if ($LASTEXITCODE -ne 0) { throw 'Cannot query existing proposals' }
$openPrs = @($openPrJson | ConvertFrom-Json)
$openPrs | Select-Object number, url, headRefName
```

See [gh pr list](https://cli.github.com/manual/gh_pr_list). Before returning `ALREADY_PROPOSED`, verify that the PR actually proposes the same app/environment/digest and contains no out-of-scope edits. Branch names or body markers are search keys, not proof that the contents were already checked.

Cases to distinguish:

| Remote State | Handling |
| --- | --- |
| No branch/PR | Create new proposal from checked base |
| Branch and PR exist with matching contents | Reuse and record PR rather than opening another |
| Branch exists with right commit but no PR | After verification, complete the missing PR creation step |
| Branch/PR with same name but different contents | Halt for coordination/review; do not overwrite blindly |
| PR merged and `main` already has artifact | Result may be `NO_CHANGE` after re-reading `main` |
| PR closed without merging | Apply reopen/new-proposal policy; never treat as approved |

If the PR creation command times out, the PR may already exist on the server. Query remote state before retrying; a network error does not prove the server-side operation did not occur.

## 10. Direct Commit Path When Policy Allows

If an environment allows the bot to write directly to the tracked branch, skip PR creation while still running validation, path-specific staging, committing, and recording artifact/base/config SHAs.

Once the commit is created from an appropriate base:

```powershell
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'push', 'origin', 'HEAD:refs/heads/main')
```

This command succeeds only when the Git server/policy permits it and the update satisfies ref rules. If the branch has moved ahead, the push may be rejected as non-fast-forward. Git rejects branch updates that drop history by default; see [git push](https://git-scm.com/docs/git-push).

Do not add `--force` or switch to a bypass credential just to make the job pass. An accepted direct push can become desired state as soon as Argo CD refreshes; write access to the main branch is part of indirect release authority.

Never let a job fall back automatically from PR creation to a direct push after PR creation fails. Write mode is a policy decision, not a fallback for permission or API errors.

## 11. Advancing Branches and Concurrent Runs

### 11.1. Updating from the New Base Instead of Clinging to the Old Checkout

Two jobs may both read base A. Job 1 creates change B, while someone else lands C on `main`. Job 2 must not wipe out C to force a branch based on A onto `main`.

The proper sequence is:

1. Fetch fresh state and identify the currently selected artifact.
2. Apply release policy: does the input artifact still need to be proposed?
3. If still needed, re-apply the structural change on top of the new base or perform controlled conflict integration.
4. Re-run validation/diff since context has changed.
5. Push/open/update PR per policy, with bounded retries.

The code samples in this lesson intentionally do not reset/force-push existing branches or auto-resolve conflicts. They represent the core for creating new proposals; production systems wrap this with remote state orchestration, release selection, and re-validation. When facts are insufficient, halting with clear diagnostics is better than overwriting another change.

### 11.2. Out-of-Order Build Completions

Build 1041 might finish slower than build 1042. If the bot simply treats "whichever job finished last" as the latest version, it may unintentionally propose reverting to an older artifact.

You need an explicit ordering policy: source lineage, a release identifier managed by the release system, or an approved selection. Do not arbitrarily compare digest strings to decide which version is newer; digests identify content, not release order.

### 11.3. Locking and Concurrency at the Right Scope

You can serialize proposal jobs per app/environment without locking the entire repository for all applications. PRs for different apps can coexist if changes are independent, whereas edits to shared bases require wider impact analysis.

A CI lock protects only jobs that participate in it; it does not stop humans or external systems from pushing or merging. You must still handle advancing branches and inspect remote state at operation time.

## 12. PR Validation and Avoiding Pipeline Loops

A CI workflow can separate concerns as follows:

```mermaid
flowchart LR
    S[Accepted source] --> B[Build and publish artifact]
    B --> U[Config update job]
    U --> P[Commit or PR]
    P --> V[Config validation]
    V --> M[Change enters official source]
    M --> A[Argo CD]
```

Config validation should not rebuild source by default and then write another config commit. A single misconfigured feedback loop can make bots generate endless useless commits, builds, and PRs.

Points to check:

- Build triggers and config triggers differ by responsibility.
- The update job returns `NO_CHANGE` when the artifact already matches.
- PRs with the same promotion key are queried and reused.
- Does the workflow/credential creating the PR actually trigger required checks under platform behavior?
- Could skipping CI prevent required checks from ever completing?
- Is the job allowed to run workflows/scripts edited by untrusted content?

Do not use `[skip ci]` as a universal fix for every loop. Design triggers and job graphs properly while understanding your provider's check policies. GitHub models workflows and triggers as distinct configuration elements; see [Workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows).

## 13. Post-Merge/Push: Did Argo CD Actually Receive the New Version?

### 13.1. Reading the Official Config Commit

After a PR merge, the PR head SHA can differ from the merge/squash SHA. After a direct push, remote `main` might continue advancing. Verify the actual accepted commit and file contents at that commit.

```powershell
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'fetch', 'origin')
$officialConfigCommit = Invoke-GitChecked -GitArguments @('-C', $repoDir, 'rev-parse', 'origin/main')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'show', "${officialConfigCommit}:apps/demo/staging/deployment.json")
```

Do not attribute everything currently at the tip of `main` solely to your PR if concurrent commits landed. Specify the exact authorized revision and inspect that snapshot's contents.

### 13.2. Observing with an Appropriate Identity

In the lab's separate cluster admin/observation session:

```powershell
argocd app get ci-version-staging --refresh --argocd-context lab-control
argocd app manifests ci-version-staging --argocd-context lab-control
argocd app diff ci-version-staging --argocd-context lab-control
```

The desired manifest must specify image D2 and modify only the checked scope. If the app pins an old SHA or has another override, a new commit alone will not select D2. Fix the source owning the Application/parameter rather than patching the live Deployment to mask a source issue.

The lab uses manual sync. After confirming the exact snapshot and verifying the source is stable, sync the approved revision:

```powershell
argocd app sync ci-version-staging --revision $officialConfigCommit --argocd-context lab-control
argocd app wait ci-version-staging --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n ci-version-staging rollout status deployment/version-update-demo --timeout=240s
```

`--revision` picks the snapshot for that operation without changing the fact that the Application tracks `main`. If `main` has already received newer changes, re-read the desired revision and scope before concluding Synced. In systems configured with auto-sync, there is no need to add a sync command from the proposal job; see [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### 13.3. Verifying the Workload Instead of Just Watching the PR

```powershell
kubectl --context gitops-lab -n ci-version-staging get deployment version-update-demo -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
kubectl --context gitops-lab -n ci-version-staging get pods -l app=version-update-demo
```

The desired image must be D2; active Pods must belong to the new rollout and pass readiness. When checking multi-architecture `imageID` values, reconcile index/manifest/platform rather than forcing every runtime to report the exact index digest string.

You can port-forward the Service and test `GET /` per the lab contract. For real systems, add service-level business/observability criteria. Pushing, merging, or reaching Synced does not automatically prove runtime requirements are met.

## 14. Recovering via a New Traceable Change

If the new artifact fails criteria, evaluate rolling back to the prior artifact. Open a new commit/PR restoring the exact image to a known-working digest while preserving other needed config changes, then follow the full validation/merge/sync/observation chain again.

Do not reset the main branch or re-tag an old image to make history look as if the release never happened. Keep older artifacts pullable for the required recovery window. Rebuilding the same source to "recreate the old version" is not guaranteed to yield identical contents.

If a push/PR fails partway, first check what exists locally and remotely: commit, branch, PR, or merge. Then resume from the missing step after checking state rather than blindly re-running every mutation.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Commit says "nothing to commit" | Artifact already matches or edit missed target | Return `NO_CHANGE` if verified; otherwise fix target logic |
| PR contains unexpected extra files | Dirty workspace, `add .`, render outputs mixed into source | Stop, stage exact files, store temporary outputs separately |
| File changed but rendered image unchanged | Higher override or wrong key/container/path | Check effective values and source schema |
| Git failed yet job stayed green | Native exit codes unchecked or errors swallowed | Distinguish valid codes from errors and halt at the right step |
| Non-fast-forward push rejected | Target branch received newer changes | Fetch, re-evaluate release/base, and recreate/integrate cleanly |
| Pushed branch yet no PR exists | API step lacked permissions or timed out | Query state, then complete PR creation if needed |
| Re-run opens duplicate PRs | Missing proposal key and remote lookup | Key on app/environment/artifact and verify before reusing |
| Older build downgrades version | Using job completion time as release order | Enforce explicit release/source ordering policy |
| PR merged yet app stays on old version | App tracks different source/pin/path or hasn't synced | Inspect live Application and source revision |
| Workflow loops infinitely | Config update triggers build/update in same loop | Separate triggers/responsibilities and handle no-ops |
| Proposal job asks for cluster-admin | Proposal and deploy flows mixed permissions | Separate credentials/jobs; grant deploy API only if specifically required |

## 16. Lab Completion Criteria and Cleanup

This lesson succeeds when you can demonstrate that the job selects the exact target, structurally updates only the image, returns `NO_CHANGE` when appropriate, and stages only the allowed file. For the PR path, there must be a real remote proposal and clear status tracking; for direct commit, you must know which policy allows pushing and which config SHA entered the official source.

You should be able to explain how to handle advancing branches, existing PRs, network timeouts with unknown outcomes, and out-of-order build completions. Git/PR outcomes must be reported separately from Argo CD/runtime outcomes.

If practicing deployment and cleaning up the lab, stop port-forwarding, check which source owns the Application to prevent recreation, explicitly decide whether to keep or delete the Deployment/Service, and check actual finalizers/cascade behavior. Clean up only lab namespaces/resources with confirmed ownership; never delete shared credentials or artifacts still needed for rollback. Close/delete lab branches/PRs only according to verified state, and never delete branches of proposals still under review by others.