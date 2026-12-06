# Storing Logs, Exit Codes, and Traceability Links from Commit to Execution

## Why Trace a Terraform Run?

When Terraform runs inside CI/CD, an infrastructure change passes through multiple steps: committing configuration, triggering the pipeline, initializing providers and backends, generating a plan proposal, human review, and finally an apply executing changes. During an incident, the team must be able to answer which commit produced the plan, which plan was approved, which job applied it, and what the final outcome was.

If only a raw console log snippet is saved without identifiers linking stages, investigations easily confuse commits, retries, or environments. If only a "green job" status is recorded, the team cannot tell whether Terraform saw zero changes, applied specific changes, or skipped checks.

Within module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, logs and exit codes serve as operational evidence of the plan/apply workflow. Every execution needs stable identifiers, structured results, and links to associated commits and artifacts. Data must suffice to reconstruct the deployment while remaining protected so state, plans, or credentials are never exposed.

## Distinguishing Log Types

A Terraform pipeline typically emits multiple log layers. They complement one another and should not be collapsed into a single source.

| Log Type | Contents | Purpose |
|---|---|---|
| CI job log | Executed commands, timestamps, stdout/stderr, step results | Track pipeline progress and diagnose job errors |
| Terraform CLI output | Diagnostics, plan summary, resource addresses, and apply outcomes | Understand what Terraform evaluated or executed |
| Structured execution log | Events, timestamps, commit SHA, run ID, workspace, exit code, and outcome | Search, filter, aggregate, and correlate across runs |
| Platform audit log | Actors, permissions, approvals, configuration edits, and cloud actions | Investigate who performed what action and when |
| Provider/debug log | Detailed Terraform/provider API communication | Diagnose deep technical bugs when standard logs are insufficient |

CI logs show which commands ran; Terraform output shows what commands reported; platform audit logs help verify real changes. Structured logs link these sources with a consistent metadata set.

Never leave `TF_LOG=TRACE` enabled permanently just to collect extra data. Debug logs can grow huge, capture requests/responses or sensitive data, and raise storage costs. Enable only during controlled investigations with restricted access and retention.

## Terraform Plan Exit Codes

By default, `terraform plan` returns exit code `0` whenever planning succeeds, even when changes are proposed. If the pipeline needs to distinguish "no changes" from "has changes", use `-detailed-exitcode`.

| Exit Code of `terraform plan -detailed-exitcode` | Meaning | How Pipeline Handles It |
|---|---|---|
| `0` | Plan succeeded, no changes needed | Record outcome `no_changes`; plan job can finish successfully |
| `1` | Error during planning | Record outcome `error`, preserve diagnostics, and fail job |
| `2` | Plan succeeded, changes proposed | Record outcome `changes`; save plan artifact for review per workflow |

Exit code `2` is a valid result, not a Terraform failure. If the pipeline treats any non-zero exit code as an error, a plan with changes gets flagged as failed even though Terraform planned cleanly. Conversely, using `|| true` to avoid failing hides exit code `1` and lets the pipeline continue with an invalid plan.

`terraform apply` does not use the `0/1/2` convention of `plan -detailed-exitcode`: success returns `0`, failure returns non-zero. Commands such as `terraform init`, `validate`, and `fmt -check` likewise follow normal command success/failure exit code rules.

## Capturing and Classifying Exit Codes in Bash

In shells running with `set -e`, a command returning non-zero stops the script immediately. Wrap the plan command inside an `if` branch to capture its exit code intentionally, then classify `0`, `1`, and `2`.

```bash
#!/usr/bin/env bash
set -euo pipefail

PLAN_FILE="artifacts/terraform.tfplan"
PLAN_LOG="artifacts/terraform-plan.log"
mkdir -p artifacts

if terraform plan \
  -no-color \
  -detailed-exitcode \
  -out="$PLAN_FILE" \
  >"$PLAN_LOG" 2>&1; then
  PLAN_EXIT_CODE=0
else
  PLAN_EXIT_CODE=$?
fi

cat "$PLAN_LOG"

case "$PLAN_EXIT_CODE" in
  0)
    PLAN_OUTCOME="no_changes"
    ;;
  2)
    PLAN_OUTCOME="changes"
    ;;
  *)
    PLAN_OUTCOME="error"
    printf 'terraform plan failed with exit code %s\n' "$PLAN_EXIT_CODE" >&2
    exit "$PLAN_EXIT_CODE"
    ;;
esac

printf 'Plan outcome: %s (exit code %s)\n' "$PLAN_OUTCOME" "$PLAN_EXIT_CODE"
```

This script captures the original exit code before running `cat`, because `cat`'s exit code is not Terraform's exit code. It also avoids `|| true`, preventing plan errors from turning into false successes. The pipeline can use `PLAN_OUTCOME=changes` to trigger subsequent review, while `no_changes` skips apply.

When piping `terraform plan | tee plan.log`, note that the shell may return `tee`'s exit code instead of Terraform's unless checking `PIPESTATUS` in Bash. Redirecting output to a file and reading it back as shown above is simpler when exact exit codes matter. If still using `tee`, enable `pipefail` and capture `PIPESTATUS` immediately after the pipeline before running another command.

## Standardizing Execution Metadata

Every plan/apply job should log a consistent set of metadata. CI variable names differ across GitHub Actions, GitLab CI, Azure Pipelines, and other platforms, so normalize them into internal variables before invoking Terraform.

Useful fields include:

| Group | Fields to Record | Purpose |
|---|---|---|
| Source code | `repository`, `commit_sha`, `branch`, `pull_request` | Identify exact executed source |
| Pipeline | `pipeline_run_id`, `run_attempt`, `job_id`, `workflow_url` | Distinguish runs, retries, and steps |
| Triggering actor | `actor`, `trigger_event`, `approver` | Identify requester and approver |
| Terraform scope | `working_directory`, `workspace`, `backend_ref`, `environment` | Identify associated state and environment |
| Toolchain | `terraform_version`, `provider_lock_digest`, `module_revision` | Reproduce used dependencies |
| Plan | `plan_outcome`, `plan_exit_code`, `plan_artifact`, `plan_digest` | Link plan results to specific artifacts |
| Apply | `apply_run_id`, `apply_exit_code`, `apply_started_at`, `apply_finished_at` | Record infrastructure execution runs |

`backend_ref` should be a non-sensitive logical identifier, such as `s3://state-bucket/platform/network/production` or an HCP Terraform workspace name if policy permits. Never log access keys, secrets, tokens, session credentials, or backend configurations containing secrets.

Commit SHA is a stronger source identifier than branch name. Branches can advance to new commits after a pipeline runs; the SHA pinpoints exact checked-out contents. For pull requests, you can log both the head commit SHA and the merge commit SHA actually tested, explicitly noting which SHA was used.

## Writing Structured JSON Logs

JSON logs allow log systems to query by field instead of parsing free-form text. An event can look like:

```json
{
  "timestamp": "2026-11-30T09:15:22Z",
  "level": "INFO",
  "event": "terraform_plan_finished",
  "repository": "platform/infrastructure",
  "commit_sha": "<full-commit-sha>",
  "pipeline_run_id": "<run-id>",
  "job_id": "plan-production",
  "environment": "production",
  "workspace": "production",
  "terraform_version": "<pinned-version>",
  "plan_exit_code": 2,
  "plan_outcome": "changes",
  "plan_digest": "<sha256>",
  "workflow_url": "<ci-run-url>"
}
```

Values in angle brackets are placeholders filled by the pipeline from runtime context. Do not use this example as fixed operational data.

If `jq` is available, generate JSON cleanly without manual string concatenation and escaping issues:

```bash
jq -cn \
  --arg timestamp "$RUN_TIMESTAMP" \
  --arg event "terraform_plan_finished" \
  --arg repository "$REPOSITORY" \
  --arg commit_sha "$COMMIT_SHA" \
  --arg run_id "$PIPELINE_RUN_ID" \
  --arg workspace "$TF_WORKSPACE" \
  --arg outcome "$PLAN_OUTCOME" \
  --arg workflow_url "$WORKFLOW_URL" \
  --argjson exit_code "$PLAN_EXIT_CODE" \
  '{timestamp:$timestamp,level:"INFO",event:$event,repository:$repository,commit_sha:$commit_sha,pipeline_run_id:$run_id,workspace:$workspace,plan_outcome:$outcome,plan_exit_code:$exit_code,workflow_url:$workflow_url}' \
  >> "$EXECUTION_LOG"
```

Never dump the entire environment into logs using `env` or `printenv`; CI variables often contain tokens and credentials. Explicitly select allowed fields, validate values before logging, and avoid placing sensitive data in messages or URL query strings.

## Linking Commit, Plan Artifact, and Apply

To trace from commit to infrastructure changes, the pipeline must create an explicit link chain:

```mermaid
flowchart TD
  A[Commit SHA] --> B[CI workflow run]
  B --> C[Terraform plan job]
  C --> D[Plan artifact + digest]
  D --> E[Review and approval]
  E --> F[Apply job]
  F --> G[Apply result + audit event]
  G --> H[Cloud resource changes]
```

Plan artifacts must bind to the commit, run, environment, backend/workspace, and toolchain that produced them. The apply job must download the exact reviewed artifact, verify its digest, and execute against the exact state used during planning. Never generate a new plan inside the apply job and treat it as previously approved.

Saved plans are sensitive data: they can contain configuration values and secret data marked sensitive by Terraform. Never commit plans to Git, upload them as public artifacts, or attach raw plans to tickets or chat. Restrict read permissions, set retention, and delete artifacts per policy. Logs can record artifact names, digests, and links to controlled artifact stores rather than plan contents.

Digests detect swapped or corrupted artifacts in transit. Example on a Linux runner:

```bash
sha256sum artifacts/terraform.tfplan > artifacts/terraform.tfplan.sha256
```

In the apply job, verify the digest before use:

```bash
sha256sum --check artifacts/terraform.tfplan.sha256
terraform apply -no-color artifacts/terraform.tfplan
```

Digests do not replace ACLs or approvals. They only confirm the consumed file matches the hashed file; artifact access control, metadata integrity, and approver identity must still be managed separately.

## Recording Plan and Apply Events Separately

Plan and apply are distinct events that may run in separate jobs or at different times. Never log a single "Terraform succeeded" line for the entire workflow.

### Plan Event

Record:

- Commit SHA and pipeline run that generated the plan.
- Terraform version and digest of `.terraform.lock.hcl`.
- Selected backend/workspace/environment.
- Exit code and outcome (`no_changes`, `changes`, or `error`).
- Artifact name, digest, and retention period.
- Links to job logs and review/approval pages.

### Apply Event

Record:

- Commit SHA and approved plan digest.
- Run/job ID performing apply.
- Runner actor/identity and approver per policy.
- Backend/workspace/environment.
- Start timestamp, end timestamp, and exit code.
- Post-verification outcomes and links to cloud audit logs if available.

If apply fails, record diagnostics and the real exit code; never record outcome `success` merely because a log upload step succeeded. If apply is retried, each attempt needs its own ID while remaining linked to the same change request and plan provenance.

## Example Traceable Plan and Apply Jobs

Condensed Bash example for the plan job:

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p artifacts
COMMIT_SHA="$(git rev-parse HEAD)"
LOCK_DIGEST="$(sha256sum .terraform.lock.hcl | awk '{print $1}')"
PLAN_FILE="artifacts/terraform.tfplan"
PLAN_LOG="artifacts/terraform-plan.log"

if terraform version -json > artifacts/terraform-version.json; then
  TERRAFORM_VERSION="$(jq -r '.terraform_version' artifacts/terraform-version.json)"
else
  echo "Unable to read Terraform version" >&2
  exit 1
fi

if terraform plan -no-color -detailed-exitcode -out="$PLAN_FILE" >"$PLAN_LOG" 2>&1; then
  PLAN_EXIT_CODE=0
else
  PLAN_EXIT_CODE=$?
fi

cat "$PLAN_LOG"

case "$PLAN_EXIT_CODE" in
  0) PLAN_OUTCOME="no_changes" ;;
  2) PLAN_OUTCOME="changes" ;;
  *) PLAN_OUTCOME="error" ; exit "$PLAN_EXIT_CODE" ;;
esac

PLAN_DIGEST="$(sha256sum "$PLAN_FILE" | awk '{print $1}')"
printf 'commit_sha=%s\n' "$COMMIT_SHA"
printf 'terraform_version=%s\n' "$TERRAFORM_VERSION"
printf 'lock_digest=%s\n' "$LOCK_DIGEST"
printf 'plan_exit_code=%s\n' "$PLAN_EXIT_CODE"
printf 'plan_outcome=%s\n' "$PLAN_OUTCOME"
printf 'plan_digest=%s\n' "$PLAN_DIGEST"
```

This snippet assumes `jq` and `sha256sum` are present on a Linux runner. In real pipelines, supply `TF_WORKSPACE`, run ID, repository, environment, and workflow URL from the CI system; verify the workspace after selection and write metadata into structured logs/artifact manifests. If the plan has changes, publish the plan file via a protected artifact mechanism and require review. If there are no changes, no apply step is needed.

The apply job must check out the exact commit that generated the plan, use compatible toolchain/lock files, download the artifact from the exact run, and verify the digest. If the source state changed after planning, the saved plan may be stale and Terraform will reject it or render it unsuitable; in that case, create a new plan and re-review instead of forcing apply.

## Linking Traces Across CI Systems

Variable names vary across platforms, yet can be normalized into one shared schema:

| Internal Metadata | GitHub Actions | GitLab CI/CD |
|---|---|---|
| Commit SHA | `GITHUB_SHA` | `CI_COMMIT_SHA` |
| Run/pipeline ID | `GITHUB_RUN_ID` and `GITHUB_RUN_ATTEMPT` | `CI_PIPELINE_ID` and `CI_JOB_ID` |
| Repository/project | `GITHUB_REPOSITORY` | `CI_PROJECT_PATH` |
| Branch/ref | `GITHUB_REF` | `CI_COMMIT_REF_NAME` |
| Actor/user | `GITHUB_ACTOR` | `GITLAB_USER_LOGIN` (when available in job context) |
| Workflow/job URL | `GITHUB_SERVER_URL` + repository + run ID | `CI_PIPELINE_URL` and `CI_JOB_URL` |

Variable availability and names can differ by event, runner, or platform version. Check the official context documentation for your CI system; never assume a variable always exists for every trigger type.

In multi-job pipelines, pass metadata via artifact manifests or controlled outputs. Every job logs the same `correlation_id` or `change_id`, along with its own `job_id` and `attempt`. This enables querying the full plan/review/apply chain while distinguishing retries.

Never use branch names as the sole correlation ID because multiple commits run on the same branch. A useful identifier combines repository, commit SHA, pipeline run ID, and attempt; environment/backend/workspace are added to distinguish the target state.

## Handling Retries and Concurrent Runs

CI may retry a job due to runner disconnects or timeouts. Logs must distinguish:

- Retrying the same job within the same pipeline.
- A new pipeline running on a different commit.
- A new plan generated after state changed.
- An apply retry after an earlier ambiguous outcome.

Never automatically retry `terraform apply` solely because a job timed out. The command may have completed partial operations before the runner disconnected. Before retrying, inspect job status, Terraform state, backend locks, and actual resource status. Record a new attempt and link it to the initial execution.

State locking and CI concurrency controls serve different roles. Backend locks protect state writes per backend capabilities; CI concurrency groups coordinate jobs sharing state scope. Structured logs should record state identity so runs contending for the same backend/key/workspace can be queried.

## Protecting Logs, Artifacts, and Metadata

Logs must provide traceability without becoming a data leak channel.

- Never log access keys, secrets, tokens, passwords, or private key contents.
- Never print full environments, `terraform.tfstate`, saved plans, or `terraform show -json` into public logs.
- Store plan artifacts in repositories with proper ACLs, encryption, and TTLs; grant access strictly to required reviewers and apply jobs.
- Restrict CI log read permissions, especially for production jobs or jobs accessing state.
- Never embed secrets in artifact names, branches, commit messages, tags, or URLs.
- Enable `TF_LOG` only when debugging; limit duration, storage location, and readers.
- Store commit SHA, run ID, digest, exit code, and log links instead of copying sensitive payloads.
- Set retention on logs and artifacts per audit, compliance, and cost requirements.

Terraform masks certain values marked `sensitive`, yet that does not guarantee every provider diagnostic, shell command, or log formatter strips sensitive data. Design access controls and inspect actual emitted outputs.

## Diagnosing Missing Traceability Links

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Apply log exists but plan is missing | Artifact deleted, name lacks run ID, or metadata not passed | Search by commit SHA, pipeline ID, and digest; check artifact store retention |
| Plan has changes but job marked failed | Exit code `2` treated as generic failure | Verify `-detailed-exitcode` flag and classify code `2` separately |
| Plan errored yet pipeline stayed green | `|| true` present, pipeline lost exit code, or wrapper swallowed error | Inspect shell, `pipefail`, `PIPESTATUS`, and original exit code |
| Apply used the wrong plan | Artifact fetched from wrong run/commit or artifact name reused | Compare commit SHA, run ID, environment, digest, and approval record |
| Cannot identify who applied | Only runner or job name saved, missing actor/identity/audit | Correlate CI actor, approvals, and cloud/HCP Terraform audit logs |
| Logs missing workspace/backend | Metadata not standardized prior to Terraform commands | Log backend reference and verify `terraform workspace show` |
| Logs contain sensitive data | Debug logs, env dumps, or plan JSON printed uncontrollably | Restrict access, handle artifact via incident process, and fix logging policy |
| Retries produce confusing results | Missing attempt ID and no post-timeout state checks | Separate run/attempt, inspect state and resources before retrying |

## Traceability Review Checklist

| Item | Passing Criteria |
|---|---|
| Commit identity | Full commit SHA actually checked out is recorded |
| Pipeline identity | Run ID, job ID, and attempt recorded to distinguish retries |
| Execution scope | Working directory, environment, backend reference, and workspace recorded |
| Toolchain | Terraform version and lock file digest recorded |
| Exit codes | Properly distinguishes `0`, `1`, `2` from `plan -detailed-exitcode` |
| Structured logs | JSON events include timestamp, level, event, and correlation ID |
| Plan provenance | Plan artifact binds to commit, run, workspace, and digest |
| Approval | Linked to approver or approval record |
| Apply provenance | Apply job uses exact approved plan artifact and records separate exit code |
| Artifact security | Plans/logs protected by ACLs, encryption, and retention |
| Secret safety | Zero credentials, state, or sensitive payloads logged |
| Retry handling | Timeouts/retries recorded and state verified before subsequent runs |
| Audit link | Links to platform audit events for investigations |

## Conclusion

A traceable Terraform CI/CD workflow connects commit SHA, pipeline run, job, workspace/backend, plan artifact, approval, and apply result using consistent metadata. Write structured logs with timestamps and correlation IDs, classify `0`, `1`, and `2` exit codes from `terraform plan -detailed-exitcode` accurately, and preserve original exit codes when shells process output. Plan artifacts must be protected, digest-verified, and applied from the exact reviewed run. During retries, timeouts, or incident investigations, correlate CI logs with Terraform output, state, and platform audit logs. Good logging lets teams determine which commit drove which change, who approved it, and how execution finished without exposing state or credentials.
