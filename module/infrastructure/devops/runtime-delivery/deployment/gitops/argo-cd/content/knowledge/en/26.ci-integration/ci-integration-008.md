# Handling Retries and Concurrent Updates Without Losing Configuration Changes

A pipeline might push configuration successfully and then lose connectivity before receiving the response. Another pipeline might finish building faster even though it was triggered later. Meanwhile, an operator scales up replicas or adjusts memory limits directly in the GitOps repository. If a job retries by overwriting the branch with a stale whole file, a single retry can erase valid changes or revert the environment to an older image.

In the **DEVOPS_ARGO_CD** module, CI builds artifacts and proposes desired-state changes in Git; Argo CD reconciles and syncs them to Kubernetes. This lesson designs a Git update step with request identification, current-state checks, and concurrency handling. Correctness must hold across CI retries, multiple concurrent writers, and ambiguous push outcomes.

Examples use JSON-formatted Helm values, Git, Bash, and `jq` so before/after data changes are easy to inspect. URLs, images, SHAs, request IDs, and target names are illustrative. Commands apply only to a prepared lab repo/branch; never run them against production or alter a cluster to simulate Git failures.

## 1. Distinguishing Retries, Races, and Stale Requests

| Scenario | Risk if Handled Naively | Desired Outcome |
|---|---|---|
| Same request runs a second time | Extra commits or repeated side effects | Recognize request was already recorded and return result |
| Two jobs both read commit B | Second job overwrites with stale snapshot | Preserve updates already accepted on remote |
| Older release job finishes after newer release | Old image becomes latest desired state | Halt or mark request superseded |
| Push loses connection | Unknown whether remote accepted it | Re-read remote before deciding on retry |
| Someone else edits replicas/resources | Bot regenerates file from stale template | Preserve fields outside the bot's scope |
| Two requests update the same image | Text merge might still succeed | Check semantic conflict before writing |

Retrying means re-running an action—it does not make an unsafe action safe. Serial execution reduces job collisions, yet does not by itself enforce valid release ordering. A conflict-free Git merge does not prove an older release should still apply.

Define outcomes in business terms: which request, for which application/environment, intending to transition from which state to which artifact. Every retry of the same request must carry those exact inputs; attempt counts exist solely for observability.

## 2. Defining Invariants Before Choosing Locking Mechanisms

The configuration update step in this lesson maintains these invariants:

- Artifacts are selected by verified repository and digest; never re-resolve mutable tags on retries.
- The bot modifies only image digests and release metadata it owns, preserving all other fields from the latest remote snapshot.
- The same request ID is never reused with a different payload.
- State transitions occur only if the current release still matches the precondition the request was approved against.
- Configuration and the request-processing receipt are written in the same commit on the same branch.
- Never force the remote to accept history that drops already-accepted commits.

"Without losing changes" covers both preserving fields in files and preserving release intent. Keeping Git history intact while appending a new commit that inadvertently reverts an image to an older version is still a business-logic bug even though no commit was deleted.

Constraining writer permissions by repository, branch, and path is part of the design. Script checks catch mistakes; server-side rulesets, reviews, and checks must prevent other writers from bypassing the same policy. A bot allowed to bypass every rule can still break invariants if misconfigured.

## 3. Using Stable Request IDs and Durable Receipts

A minimal release request contains:

```yaml
requestId: orders-dev-rel-0042
scope: orders-dev
imageRepository: registry.example.com/commerce/orders
expectedDigest: '<DIGEST_D0>'
expectedReleaseRequestId: bootstrap-0001
desiredDigest: '<DIGEST_D1>'
sourceRevision: '<D1_FULL_SOURCE_SHA>'
```

This is illustrative request data, not a Kubernetes resource. Expected state is locked when preparing/approving the request; retries must never rewrite it to "whatever happens to be on remote right now." Accepting a different base release is a new decision requiring a new request per policy.

A request ID identifies a specific intent, distinct from an attempt ID. For example, GitHub keeps `GITHUB_RUN_ID` constant across re-runs while `GITHUB_RUN_ATTEMPT` increments. When using run IDs as identifiers, pair them with repo and scope; a dedicated release request ID remains appropriate when multiple workflows interact. See [GitHub Actions variables](https://docs.github.com/en/actions/reference/workflows-and-actions/variables).

Store payloads alongside their IDs in controlled storage. Never mint new random IDs per retry, and never embed attempt numbers into idempotency keys. Retries must fetch the previously determined artifact/payload rather than rebuilding and silently substituting a different digest under the same ID.

Receipts in this example live at `.ci/receipts/orders-dev/<requestId>.json`. When found:

| Receipt Contents | Handling |
|---|---|
| Matches scope, artifact, source, and expected state | Report request already recorded; do not write again |
| Same ID but different payload | Halt with identity conflict |
| Absent | Proceed to check current state |

A receipt proves the request was previously committed to the branch, not that the image is still the active selection or running on a cluster. If release R2 has superseded R1, re-running R1 must return "already processed" while preserving R2—never attempting to restore R1's desired state.

## 4. Field-Level and Release-Level Conflict Checks

Suppose request R1 wants to update digest D0 to D1. An operator edits `replicaCount: 2` to `3` while the job runs. Upon re-reading remote, the image is still D0 and the release ID matches expected state; the bot can apply its release fields onto the updated file while keeping `replicaCount: 3`.

If release R2 has already changed D0 to D2, R1 no longer holds a valid precondition for base D0. Overwriting D2 with D1 simply because "R1's job just finished" clobbers newer intent. The bot must halt and report a release conflict; humans or the orchestrator decide whether the request remains valid.

Comparing digests alone has a flaw: state could transition from D0 to D2 and back to D0. An old request seeing D0 again might assume nothing changed. This lesson adds `expectedReleaseRequestId` to distinguish state transitions. Rolling back to D0 must carry a new release ID so stale requests cannot slip past checks just because digests match.

This requires every writer changing releases to update the ID per policy and never delete the idempotency ledger. If someone edits an image while leaving stale metadata, checks lose completeness. Orchestrator-issued monotonic generations/sequences can strengthen this further; never compare release order by lexicographical sorting of Git SHAs or digest strings.

## 5. Retrying Operations from the Latest Remote Snapshot

```mermaid
flowchart TD
    A[Receive immutable payload] --> B[Fetch target branch]
    B --> C{Receipt exists for ID?}
    C -->|Payload matches| D[Report already processed; do not write]
    C -->|Payload differs| E[Halt: identity conflict]
    C -->|Absent| F{Expected release still matches?}
    F -->|No| G[Halt: release conflict]
    F -->|Yes| H[Edit allowed fields on fresh snapshot]
    H --> I[Verify diff and render]
    I --> J[Commit config with receipt]
    J --> K[Normal push]
    K -->|Success| L[Record config commit]
    K -->|Failure or unknown| M[Re-read remote; bounded retry]
    M --> B
```

Git rejects non-fast-forward branch pushes by default in normal setups. That is a history-preservation guardrail, not a release-ordering algorithm. Never use `--force` to push past races. See [git push and fast-forward](https://git-scm.com/docs/git-push).

After a rejected push, rebuild your change on top of the latest remote snapshot and re-check expected state. Never copy over an entire file generated from an earlier snapshot. Rebasing or merging may be valid in other workflows, but never substitute blind `ours` or `theirs` resolution for business conflict checks.

Push failures can also stem from permissions, hooks, branch protection, or network errors. Do not classify every non-zero exit code as a race. If remote is unreadable, the outcome is unknown; reconcile state before acting again. If remote did not advance and no receipt exists, fix the root error instead of endlessly generating commits.

## 6. Preparing a Narrow-Scope Lab Repo

Use a dedicated GitOps repo with a pre-existing `ci-race-lab` branch on `origin`. The lab branch permits normal pushes by the designated writer while forbidding history rewrites. Never substitute a production branch for the lab branch. Each runner/terminal uses its own clone with proper Git identity and credentials.

```text
gitops-config/
├── charts/orders/
│   ├── Chart.yaml
│   └── templates/deployment.yaml
├── environments/dev/orders.values.json
└── .ci/receipts/orders-dev/
```

Initial `environments/dev/orders.values.json`:

```json
{
  "replicaCount": 2,
  "image": {
    "repository": "registry.example.com/commerce/orders",
    "digest": "<ACTUAL_DIGEST_D0>"
  },
  "resources": {
    "requests": {"cpu": "50m", "memory": "64Mi"},
    "limits": {"cpu": "250m", "memory": "256Mi"}
  },
  "trace": {
    "sourceRevision": "<D0_FULL_SOURCE_SHA>",
    "releaseRequestId": "bootstrap-0001"
  }
}
```

Replace placeholders with a `sha256:` digest plus 64 hex characters and real SHAs before running. JSON lets `jq` edit structurally while also serving directly as Helm values in the lab; never edit JSON/YAML with unconstrained text search-and-replace.

`charts/orders/Chart.yaml`:

```yaml
apiVersion: v2
name: orders
version: 0.1.0
type: application
```

`charts/orders/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  annotations:
    trace.example.com/release-request-id: {{ .Values.trace.releaseRequestId | quote }}
    trace.example.com/source-revision: {{ .Values.trace.sourceRevision | quote }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}
    spec:
      containers:
        - name: orders
          image: {{ printf "%s@%s" .Values.image.repository .Values.image.digest | quote }}
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
```

This lab tests Git and rendering without requiring cluster deployment of the sample image. When adapting charts for real workloads, add required operational configurations such as ports, probes, security contexts, and image policies; never treat minimal manifests as production standards.

Commit the bootstrap contents to the lab branch before rehearsing. Do not commit fake receipts for unprocessed requests. An empty receipt directory may not show up in Git until the script writes the first receipt.

## 7. Update Script Contract

The script below runs via Bash at the root of a clean clone of the lab repo. The runner needs Git with `switch`, `jq`, Helm, and `cmp`. Store the script outside the clone so it does not create untracked files violating the clean-workspace check. Never share one workspace between two jobs.

Required input variables:

| Variable | Source and Meaning |
|---|---|
| `REQUEST_ID` | Request ID stable across retry attempts |
| `IMAGE_REPOSITORY` | Selected artifact repository |
| `EXPECTED_DIGEST` | Active digest when request was prepared |
| `EXPECTED_REQUEST_ID` | Active release request when request was prepared |
| `DESIRED_DIGEST` | Artifact digest to roll into environment |
| `SOURCE_REVISION` | Full source SHA tied to the new artifact |

Branch, scope, and paths are fixed inside the lab script. Never accept arbitrary paths from PR comments or events and let a privileged bot write to them. Build, approval, and release request data must originate from trusted flows; regex checks validate format only.

Example input setup once real artifacts exist:

```bash
export REQUEST_ID=orders-dev-rel-0042
export IMAGE_REPOSITORY=registry.example.com/commerce/orders
export EXPECTED_DIGEST='sha256:<64_HEX_CHARS_FOR_D0>'
export EXPECTED_REQUEST_ID=bootstrap-0001
export DESIRED_DIGEST='sha256:<64_HEX_CHARS_FOR_D1>'
export SOURCE_REVISION='<D1_FULL_SOURCE_SHA>'
bash /path-outside-clone/update-orders-release.sh
```

Replace all placeholders. The script rejects a request whose expected digest equals desired digest to keep the lab focused on release transitions; real systems may define separate no-op handling, yet must still distinguish "request already processed" from "matching artifact without evidence."

A matching receipt exits cleanly without committing. If the digest already matches `desired` without a receipt and expected state mismatches, the script halts instead of guessing who applied the change. That conservative choice avoids taking credit for another writer's update.

## 8. Lab Script Updating from Fresh Snapshot and Writing Receipt Together

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${REQUEST_ID:?required}"
: "${IMAGE_REPOSITORY:?required}"
: "${EXPECTED_DIGEST:?required}"
: "${EXPECTED_REQUEST_ID:?required}"
: "${DESIRED_DIGEST:?required}"
: "${SOURCE_REVISION:?required}"

readonly TARGET_BRANCH=ci-race-lab
readonly SCOPE=orders-dev
readonly CONFIG_PATH=environments/dev/orders.values.json
readonly RECEIPT_DIR=.ci/receipts/orders-dev
readonly MAX_ATTEMPTS=4

[[ "$REQUEST_ID" =~ ^[a-z0-9][a-z0-9-]{0,79}$ ]]
[[ "$EXPECTED_REQUEST_ID" =~ ^[a-z0-9][a-z0-9-]{0,79}$ ]]
[[ "$EXPECTED_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
[[ "$DESIRED_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
[[ "$SOURCE_REVISION" =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]]
[[ "$EXPECTED_DIGEST" != "$DESIRED_DIGEST" ]]

for tool in git jq helm cmp; do
  command -v "$tool" >/dev/null
done
[[ "$(git rev-parse --show-prefix)" == "" ]]
[[ -z "$(git status --porcelain)" ]]
git check-ref-format "refs/heads/$TARGET_BRANCH"

receipt="$RECEIPT_DIR/$REQUEST_ID.json"
attempt=0
failed_base=""

receipt_matches() {
  jq -e \
    --arg id "$REQUEST_ID" \
    --arg scope "$SCOPE" \
    --arg repo "$IMAGE_REPOSITORY" \
    --arg expected "$EXPECTED_DIGEST" \
    --arg expectedId "$EXPECTED_REQUEST_ID" \
    --arg desired "$DESIRED_DIGEST" \
    --arg source "$SOURCE_REVISION" \
    '.schemaVersion == 1 and .requestId == $id and
     .scope == $scope and .imageRepository == $repo and
     .expectedDigest == $expected and
     .expectedReleaseRequestId == $expectedId and
     .desiredDigest == $desired and .sourceRevision == $source' \
    "$receipt" >/dev/null
}

while :; do
  if ! git fetch --no-tags origin \
    "refs/heads/$TARGET_BRANCH:refs/remotes/origin/$TARGET_BRANCH"; then
    echo 'OUTCOME=UNKNOWN reason=cannot-read-remote' >&2
    exit 75
  fi
  base=$(git rev-parse --verify "refs/remotes/origin/$TARGET_BRANCH")
  git switch --detach "$base"

  if [[ -f "$receipt" ]]; then
    if receipt_matches; then
      echo "OUTCOME=ALREADY_APPLIED request=$REQUEST_ID observed_tip=$base"
      exit 0
    fi
    echo 'OUTCOME=IDEMPOTENCY_CONFLICT' >&2
    exit 42
  fi

  if [[ -n "$failed_base" && "$base" == "$failed_base" ]]; then
    echo 'OUTCOME=NOT_CONFIRMED reason=push-error-no-observed-advance' >&2
    exit 75
  fi
  if (( attempt >= MAX_ATTEMPTS )); then
    echo 'OUTCOME=RETRY_EXHAUSTED' >&2
    exit 75
  fi

  jq -e '(.image.repository | type == "string") and
         (.image.digest | type == "string") and
         (.trace.releaseRequestId | type == "string") and
         (.trace.sourceRevision | type == "string")' \
    "$CONFIG_PATH" >/dev/null
  current_repo=$(jq -er '.image.repository' "$CONFIG_PATH")
  current_digest=$(jq -er '.image.digest' "$CONFIG_PATH")
  current_request=$(jq -er '.trace.releaseRequestId' "$CONFIG_PATH")

  if [[ "$current_repo" != "$IMAGE_REPOSITORY" ||
        "$current_digest" != "$EXPECTED_DIGEST" ||
        "$current_request" != "$EXPECTED_REQUEST_ID" ]]; then
    echo "OUTCOME=SEMANTIC_CONFLICT observed_request=$current_request" >&2
    exit 43
  fi

  attempt=$((attempt + 1))
  values_tmp=$(mktemp)
  jq --arg digest "$DESIRED_DIGEST" \
     --arg source "$SOURCE_REVISION" \
     --arg id "$REQUEST_ID" \
     '.image.digest = $digest |
      .trace.sourceRevision = $source |
      .trace.releaseRequestId = $id' \
     "$CONFIG_PATH" > "$values_tmp"
  mv "$values_tmp" "$CONFIG_PATH"

  mkdir -p "$RECEIPT_DIR"
  receipt_tmp=$(mktemp)
  jq -n \
    --arg id "$REQUEST_ID" \
    --arg scope "$SCOPE" \
    --arg repo "$IMAGE_REPOSITORY" \
    --arg expected "$EXPECTED_DIGEST" \
    --arg expectedId "$EXPECTED_REQUEST_ID" \
    --arg desired "$DESIRED_DIGEST" \
    --arg source "$SOURCE_REVISION" \
    '{schemaVersion:1, requestId:$id, scope:$scope,
      imageRepository:$repo, expectedDigest:$expected,
      expectedReleaseRequestId:$expectedId,
      desiredDigest:$desired, sourceRevision:$source}' \
    > "$receipt_tmp"
  mv "$receipt_tmp" "$receipt"

  # Semantic equality outside the three permitted fields.
  cmp \
    <(git show "$base:$CONFIG_PATH" |
      jq -S 'del(.image.digest, .trace.sourceRevision, .trace.releaseRequestId)') \
    <(jq -S 'del(.image.digest, .trace.sourceRevision, .trace.releaseRequestId)' \
      "$CONFIG_PATH")

  helm template orders charts/orders --namespace orders-dev \
    -f "$CONFIG_PATH" >/dev/null
  git diff --check
  git add -- "$CONFIG_PATH" "$receipt"

  staged_count=0
  while IFS= read -r staged_path; do
    if [[ "$staged_path" != "$CONFIG_PATH" && "$staged_path" != "$receipt" ]]; then
      echo 'OUTCOME=UNEXPECTED_STAGED_PATH' >&2
      exit 44
    fi
    staged_count=$((staged_count + 1))
  done < <(git diff --cached --name-only)
  [[ "$staged_count" -eq 2 ]]

  git commit -m "chore(orders-dev): release $REQUEST_ID"
  candidate=$(git rev-parse HEAD)
  if git push origin "HEAD:refs/heads/$TARGET_BRANCH"; then
    echo "OUTCOME=COMMITTED request=$REQUEST_ID config_revision=$candidate"
    exit 0
  fi

  # Re-read remote on the next pass, including a possibly accepted receipt.
  failed_base="$base"
  sleep "$((1 + RANDOM % 3))"
done
```

The script builds an unpushed local commit as a trial attempt. When a race occurs, it switches to a detached HEAD at the fresh remote snapshot and rebuilds the attempt rather than amending or cherry-picking the stale commit blindly. `git fetch` is scoped to the target branch without force-updating rewritten refs; see [git fetch refspec](https://git-scm.com/docs/git-fetch).

`cmp` compares normalized JSON data after stripping the exact three permitted fields. It protects `replicaCount`, `resources`, and other keys present on the updated base. `jq` may reformat JSON, so this checks data semantics rather than byte-for-byte formatting. For YAML requiring comment/format preservation, pick tools and checks suited to YAML rather than assuming `jq` handles it.

Rendering is only one check in this lab. Real workflows also need schema/policy checks, artifact verification, and target diff confirmation; `helm template` succeeding does not prove an image is secure or runnable.

Exit codes 42, 43, and 44 are custom script conventions, not Git or Argo CD standards. Code 75 signals reconciliation/remediation is needed before re-running. When a push fails without an observed remote advance, the script does not assume the transaction failed; any subsequent run still reads remote receipts first.

## 9. Rehearsing Two Writers and a Valid Config Change

Create two clones A and B of the lab repo. Both start from initial state D0 and request `bootstrap-0001`. Keep A's release input as R1: D0 to D1. Do not share `.git`, the index, or working trees between terminals.

In clone B, edit replicas structurally on the latest snapshot, then commit and push normally:

```bash
git fetch origin ci-race-lab
git switch --detach origin/ci-race-lab
values_tmp=$(mktemp)
jq '.replicaCount = 3' environments/dev/orders.values.json > "$values_tmp"
mv "$values_tmp" environments/dev/orders.values.json
git add -- environments/dev/orders.values.json
git commit -m 'scale orders dev to three replicas'
git push origin HEAD:refs/heads/ci-race-lab
```

Then run the script in A with R1. Expect the final remote to have 3 replicas, digest D1, request R1, and receipt R1. If B pushes right between A's fetch and push, A's first push will be rejected; A must re-read, preserve `replicaCount: 3`, and then create a fresh attempt.

Verify from an observer clone or by re-fetching the branch:

```bash
git fetch origin ci-race-lab
git show origin/ci-race-lab:environments/dev/orders.values.json
git show origin/ci-race-lab:.ci/receipts/orders-dev/orders-dev-rel-0042.json
git log --oneline origin/ci-race-lab -5
```

To reproduce the exact race window deterministically, you can insert a manual pause right before push in the lab script, let B push, and then resume A. Never put test pauses into production pipelines. What matters is the final remote state and preserved fields, not just how many retry lines the script printed.

Next, have A and B submit two requests with different IDs, sharing expected D0/bootstrap yet targeting D1 and D2. Only the first release transition succeeds; the second sees the updated release ID/digest and halts with a conflict. If both apply merely because they ran sequentially, the expected-state check was bypassed.

## 10. Testing Retries After a Release Has Been Superseded

After R1 succeeds, re-run the exact same R1 payload. Expect `ALREADY_APPLIED`, with zero new commits for that request. Record remote SHAs before and after while no other writers operate to confirm.

Next, create a valid R2 based on D1/R1 transitioning to D2. Re-run R1 once more: R1's receipt still matches, so the script does not revert D2 back to D1. Report "already processed" separately from "currently active release."

Change `DESIRED_DIGEST` while keeping ID R1 and run again. Expect `IDEMPOTENCY_CONFLICT`; never overwrite an old receipt. If rebuilds produce a different artifact, either retain the old build output for retries or issue a new verified request.

Perform a valid rollback to D0 using request R3 with expected D2/R2. Then replay an older unprocessed request expecting D0/bootstrap. Even though the digest is back to D0, the active ID is now R3, so the stale request must be blocked. This tests the A→B→A transition pattern.

Never "clean up" receipts just to make retry tests pass. To run an isolated lab, use a fresh lab branch/repo and fresh bootstrap. In real systems, retention or replacement deduplication mechanisms must retain records for any requests that could still be replayed.

## 11. Bringing This Mechanism into Controlled PR and Merge Workflows

The script pushes directly to the lab branch so learners see the race mechanics clearly. For GitOps branches requiring reviews, the bot should open/update proposals per policy so branch protection/rulesets and merge controls enforce required gates. GitHub supports required reviews, status checks, merge queues, and force-push restrictions; configure bypass permissions carefully. See [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

A PR workflow can be structured as:

1. Validate the request and artifact, and read merged receipts on the target branch.
2. Look up existing proposals by repo/scope/request ID and deterministic branch rather than opening a new PR per attempt.
3. If no proposal exists, create it from the latest base; if one exists, check its payload and head before updating.
4. Run field-ownership, expected-release, render, and policy checks against the merge preview with the current base.
5. On approved merge, keep config and receipt in the same merged change; record the actual post-merge config revision.

Two PRs both passing against base D0 can still conflict on release order when merged sequentially. Expected-state checks must re-run against the latest base/merge target via branch-update rules or a merge queue; a stale passing status check is not enough.

Squash merges change the commit SHA relative to the proposal commit. Link the request to the actual config commit that landed on the target branch rather than treating the PR head SHA as the final config revision. Receipts do not need to embed the SHA of the commit creating them, avoiding self-reference loops.

If an existing PR for the same request has manual edits outside the payload, halt for ownership arbitration. Never force-push over that branch just because the bot created it. Closed, superseded, or rejected PRs also need explicit tracking states so retries do not resurrect a rejected decision.

## 12. Scoping CI Locks Properly and Understanding Queue Limits

Locks help when multiple jobs write to the same branch. You can centralize config writes into a workflow or orchestrator inside the GitOps repo so application builds run in parallel while branch updates are serialized.

Example GitHub Actions configuration for a writer step within the same repository:

```yaml
concurrency:
  group: gitops-config-ci-race-lab-writer
  cancel-in-progress: false
```

The shared group limits concurrent writers; by default GitHub keeps at most one pending run and newer requests can replace older pending ones. Documentation now describes a `queue: max` option for larger queues; check your service version before adopting. See [Control workflow concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).

```yaml
concurrency:
  group: gitops-config-ci-race-lab-writer
  cancel-in-progress: false
  queue: max
```

Queue arrival order does not substitute for business release order. GitHub concurrency groups are repository-scoped; setting the same group string in different source repos does not create a cross-repo lock. Centralize writers or use a shared orchestrator. See [Workflow concurrency syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency).

In GitLab, `resource_group` serializes jobs; different process modes pick queued jobs differently, and newest-first modes still require idempotent jobs. See [GitLab resource groups](https://docs.gitlab.com/ci/resource_groups/). Choose mechanisms based on where the actual writer runs, not CI product labels alone.

If pending requests must never be dropped, use durable queues and per-request state tracking. Canceling a runner does not undo a commit it already pushed; subsequent runners must still inspect receipts and remote state. Expiring locks or non-CI writers are also why Git-level concurrency checks must stay in place.

## 13. Connecting Git Outcomes to Argo CD Without Repeating Side Effects

Argo CD uses Git config as desired state; CI can update the repo and let automated sync reconcile instead of issuing cluster mutations on every retry. See [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

If wiring the lab to Argo CD, the Application can reference the chart in the same repo with values via a relative path from the chart:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: commerce-dev
  source:
    repoURL: https://git.example.com/platform/gitops-config.git
    targetRevision: ci-race-lab
    path: charts/orders
    helm:
      valueFiles:
        - ../../environments/dev/orders.values.json
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
```

This is an illustrative config and does not need to be applied here. Ensure the project allows the right repo/destination/resources, and configure repo credentials, namespace, and image pull access before deploying real workloads. Never let CI edit projects or destinations as part of an image retry.

`COMMITTED` or `ALREADY_APPLIED` does not mean deployed. A separate observation step must check config revision, operation, health, and live image rollout. When an Application tracks a branch and remote already holds R2, retrying R1 must never force-sync an older revision just to make R1 report "success."

If using automated sync, understand retry/self-heal policies in your Argo CD version; those retry sync operations, distinct from retrying Git commits. See [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/). Never deal with readiness failures by emitting identical image commits to poke the controller.

Hooks, migrations, or external-to-Git actions need their own idempotency locks and recovery contracts. Git receipts only prevent re-recording configuration requests; they do not guarantee webhooks, notifications, database migrations, or external APIs execute only once.

## 14. Classifying Results and Reconciling Before Retrying

| Result | Meaning | Next Action |
|---|---|---|
| `COMMITTED` | Push confirmed acceptance of config/receipt commit | Record config SHA, move to deployment observation |
| `ALREADY_APPLIED` | Receipt with matching payload exists on checked branch | Do not re-write; inspect current release if needed |
| `IDEMPOTENCY_CONFLICT` | Same ID paired with different data | Investigate request issuer; never manually alter ledger |
| `SEMANTIC_CONFLICT` | Base release no longer matches | Mark superseded or request new release decision per workflow |
| `UNKNOWN` / `NOT_CONFIRMED` | Remote outcome could not be confirmed | Reconcile receipts/refs and fix network/permissions before retrying |
| `RETRY_EXHAUSTED` | Contention exceeded retry budget | Hand off to orchestrator/queue with exact same payload |
| Check/render failure | Candidate invalid | Fix root cause; never bypass checks to push |

Minimal logs should record request/scope, source SHA, image digest, attempt ID, base SHA, candidate SHA, observed remote tip, and outcome. Never log credentials or URLs containing tokens. Recording attempts helps debug timeouts, while deduplication remains keyed on the request.

When a push may have succeeded before a runner died, a retry must begin by reading remote state and receipts. Never rely solely on a local flag like `push_done=false` or a red CI job status. Conversely, a green CI job does not prove Argo CD synced the exact revision.

If an external system receives post-commit notifications, use an event/outbox pattern or retries with stable IDs. Expect at-least-once delivery and make receivers idempotent or use dedicated transactions; never claim exactly-once across the whole pipeline on the strength of a single receipt file.

## 15. Completion Criteria and Operational Takeaways

A design succeeds when you can demonstrate all of the following with remote Git evidence:

- Retrying the same request creates no extra release transitions and leaves the artifact unchanged.
- Replica/resource edits are preserved when the bot updates an image.
- Two requests sharing a base yet targeting different artifacts never silently overwrite each other.
- Re-running an older release after a newer release does not revert desired state.
- Different payloads sharing an ID are blocked, even when only the digest changed after a rebuild.
- Transitioning an image and reverting to the prior digest still blocks stale requests.
- Ambiguous push outcomes trigger reconciliation rather than force-pushes or guessed success.
- Config commits are linked separately to downstream Argo CD and workload state.

Long-term operations must preserve ownership rules, idempotency ledgers, merge-time checks, and bounded retries across CI provider or repo management changes. If any writer can arbitrarily edit release IDs or delete receipts, fix permissions and policies rather than expecting scripts to recover lost semantics.

Safe updates rest on recognizing the same request across attempts, reading the latest accepted state, scoping edits strictly, and halting whenever release preconditions no longer hold. Locks reduce collisions; evidence and transition preconditions determine whether a write remains valid.