# Identify Bypass Paths Through Optional Jobs, Always-Run Steps, and Error Handling

A pipeline may display every security gate on a diagram yet still release when a critical check is skipped or fails. The root cause often lies in conditional logic and error handling: a security scan job runs only when the initiator toggles an option; a deployment job uses an always-run condition; a failing scan step is flagged to allow continuation; or a check command errors out while the script still exits with a success code.

These configurations create bypass paths around security gates. They are dangerous because overall pipeline status can show green while a mandatory requirement remains unverified. A "success" outcome must mean that all required checks executed and passed policy, or that an exception was approved per policy. "Did not run," "produced no result," and "ran and failed" are distinct states.

This lesson explains how to identify bypass paths through optional jobs, always-run steps, inter-job dependencies, and error handling. The focus is ensuring pipelines—from source code, workflows, and runners to release artifacts and deployment steps—consistently enforce security gates per policy while still allowing reporting and cleanup steps to run when needed.

## Learning objectives

After this lesson, learners will be able to:

- Distinguish mandatory jobs, optional jobs, informational-only jobs, and jobs executing sensitive actions.
- Spot `if` conditions, `needs` dependencies, `always()`, `failure()`, and `continue-on-error` settings that can alter pipeline paths.
- Identify swallowed errors in shells, scripts, pipeline commands, or exception handlers.
- Design fail-closed security gates with explicit outcomes that serve as mandatory dependencies for release.
- Separate always-run reporting/cleanup from steps holding deployment or resource-modification privileges.
- Test `success`, `failure`, `skipped`, `cancelled`, `timeout`, and missing-result states.

## 1. Understand job and step states

Not every step in a pipeline plays the same role. Before inspecting conditions, classify each job:

- **Mandatory jobs:** must run and achieve policy-compliant results, such as builds, tests, secret scans, dependency scans, signature checks, or provenance verification.
- **Optional jobs:** run only when valid conditions apply, such as creating previews, checking documentation, or non-gating benchmarks.
- **Informational jobs:** generate reports, statistics, notifications, or status summaries. These jobs must never decide on behalf of security gates.
- **Privileged jobs:** can publish artifacts, read secrets, modify IAM, write to registries, or deploy to environments. These jobs require explicit input conditions and strict controls.

### Do not equate skipped with success

A job can be in states such as:

| State | Meaning | Handling for security gates |
|---|---|---|
| success | Job ran and completed with passing result | Acceptable if check version and scope are valid |
| failure | Job ran but check or command failed | Block release unless an approved policy exception exists |
| skipped | Job did not run due to condition, dependency, or trigger | Must not automatically count as passing a mandatory check |
| cancelled | Job or workflow was canceled | No completion evidence; prohibit release |
| timed_out | Job exceeded allowed duration | No reliable result; treat as failure |
| unknown / missing result | Status unretrievable or check system returned no result | Fail closed for sensitive steps |

Specific state names vary across platforms. What matters is that policies distinguish "ran and passed" from "did not run or indeterminate." If a secret scanning job is skipped, one cannot conclude the repository is free of secrets merely because the overall pipeline succeeded.

### Job success does not mean every step succeeded

A job can finish successfully even when a child step errors out if the workflow allows continuation, catches and ignores the error, or the final command returns exit code 0. Therefore, inspect:

- The result of each mandatory step.
- The overall result of the job.
- Results of dependent jobs.
- Final security gate status.
- Digest and provenance of the artifact actually released.

Do not rely solely on the green checkmark on an overview page. Verify the logic that caused the job to be marked successful.

## 2. Bypass paths via optional jobs and run conditions

### Security scans turned optional

Risky configuration example:

```yaml
jobs:
  security-scan:
    if: ${{ inputs.run_security_scan }}
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/security-scan.sh

  deploy:
    needs: [build, security-scan]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/deploy.sh
```

There are two problems:

1. The initiator can disable `run_security_scan`, causing the scan job not to run.
2. The `deploy` job uses `always()`, allowing it to run even if dependent jobs fail or are skipped, depending on the rest of the workflow logic.

When a security scan is a release requirement, never let the initiator choose whether to run it. If certain change types genuinely do not require a specific check, policies must reliably determine applicability and record evidence explaining why the check did not apply. An optional checkbox or input is not evidence that a check may be skipped.

### Skipped jobs can still make a pipeline look green

A job with conditions like `if: false`, `if: inputs.optional_check`, or branch-filtering conditions can be skipped. Some platforms treat a skipped job as a passing status for certain required-check mechanisms. Thus, simply marking a scan job name as required does not guarantee the job actually runs in every scenario.

In GitHub Actions, a skipped job can be reported as successful and fail to block merges even when configured as a required status check. Conversely, if an entire workflow is skipped by branch/path filters, the status check may never be created, leaving it pending. Test exact platform behavior and branch protection configurations under real scenarios.

A resilient design uses a stable security gate job that always emits a result and evaluates every mandatory check itself. Optional jobs must never replace this gate.

### Using path conditions to accidentally skip checks

Path filters can save resources, yet easily create gaps if scoped incorrectly. For instance, a workflow runs security scans only on changes inside `src/`, while ignoring changes in:

- Workflows and reusable workflows.
- Build or deployment scripts.
- Dependency manifests and lockfiles.
- Dockerfiles, build images, and runner configurations.
- Policies, secret references, IAM, or release manifests.

An adversary can modify the pipeline control files themselves without triggering checks. Build a list of sensitive paths and inspect every path capable of affecting builds or deployments. If scans are skipped for a subset of changes, protected policies must govern that classification, and policy changes themselves require independent review.

## 3. Bypass paths via always(), failure(), and dependencies

### always() is not a deployment authorization condition

In GitHub Actions, `always()` is a status function allowing a job or step to be evaluated even when prior dependencies fail or are canceled. It is useful for log collection, result reporting, and cleanup. However, using it as a deployment condition lets pipelines proceed after a security gate fails.

Unsafe example:

```yaml
deploy:
  needs: [build, security-gate]
  if: ${{ always() }}
  runs-on: ubuntu-latest
  steps:
    - run: ./scripts/deploy.sh
```

The proper pattern for privileged jobs requires successful outcomes from every mandatory dependency:

```yaml
deploy:
  needs: [build, security-gate]
  if: ${{ needs.build.result == 'success' && needs.security-gate.result == 'success' }}
  runs-on: ubuntu-latest
  steps:
    - run: ./scripts/deploy.sh
```

Conditions must cover all relevant gates. If deployment also depends on provenance checks, environment approvals, or artifact digest checks, those outcomes must be confirmed as well. Never allow an optional job to substitute for a mandatory job's result.

### Using always() appropriately

`always()` is appropriate for tasks that must execute to preserve evidence or clean up state, such as:

- Uploading logs and diagnostic reports after test failures.
- Deleting temporary workspaces, files with sensitive data, or job-specific test resources.
- Sending outcome notifications to monitoring channels.
- Aggregating mandatory job results to render the final security gate decision.

These steps require least privilege. Reporting must not deploy; cleanup must not delete audit logs or evidence artifacts; notifications must not grant secrets or alter policies. For tasks that do not need to run when a workflow is canceled, consider `!cancelled()` instead of `always()` to avoid long-running tasks holding runners after an operator cancels the run.

### Understanding `needs` dependencies

`needs` defines dependency relationships between jobs. If a required job fails or is skipped, downstream jobs normally do not run under default GitHub Actions behavior. However, adding status functions like `always()` in conditions overrides that default behavior.

Key principles:

- Directly list in `needs` every job whose result is mandatory for sensitive actions.
- Do not assume deployment depends on a security gate merely because both jobs live in the same workflow.
- Do not let a deploy job depend on an aggregator job that could return success when scans were skipped.
- If an aggregating gate runs after failures to evaluate status, the gate itself must check each individual result and return failure when evidence is missing.
- Avoid creating alternate deployment paths via reusable workflows, manual triggers, or external automation that bypass the same policies.

## 4. Bypass paths via error handling and continue-on-error

### Swallowing errors with || true or exiting successfully

Example:

```bash
./scripts/security-scan.sh || true
```

This command turns any scanner error code into shell success. Similar patterns are equally dangerous:

```bash
./scripts/security-scan.sh
echo "scan finished"
exit 0
```

If a script fails to check exit codes, or always terminates with `exit 0`, the pipeline can show success despite failed checks. Inspect the entire shell script, not just the line invoking the scanner.

With Bash, use:

```bash
set -euo pipefail

./scripts/security-scan.sh
```

`set -euo pipefail` provides a useful baseline: stopping when commands fail in contexts where `errexit` applies, catching unset variables, and propagating errors in pipeline commands. However, `set -e` has exceptions in conditional expressions, functions, and shell constructs; it does not replace explicit exit code checks for critical commands. When intentional error handling is needed, inspect the result and return an appropriate exit code.

### Errors masked inside pipeline commands

A common mistake is:

```bash
./scripts/security-scan.sh | tee scan.log
```

If the shell captures only the exit code of the final command (`tee`), scanner failures can be masked. Use `set -o pipefail` or inspect each process's exit status so the pipeline fails whenever the scanner fails.

Similarly, in PowerShell, note that cmdlets with non-terminating errors may not halt scripts. Set `$ErrorActionPreference = 'Stop'` for cmdlet errors and check `$LASTEXITCODE` after invoking native programs. In Python/Node.js, never catch exceptions and silently ignore them; if execution cannot safely continue, make the process exit with a non-zero code.

### continue-on-error obscures check status

`continue-on-error` can be useful for non-mandatory tasks like benchmarks or supplemental reporting. Yet when applied to a mandatory scanner, the job may proceed and be marked successful despite step failure.

Risky example:

```yaml
- name: Dependency scan
  continue-on-error: true
  run: ./scripts/dependency-scan.sh
```

Do not enable `continue-on-error` on mandatory release-gate checks. To preserve reports when a scanner fails, store the scan step outcome, allow reporting steps to run, and let a dedicated security gate evaluate status and fail if mandatory checks did not succeed.

In GitHub Actions, distinguish `steps.<id>.outcome` from `steps.<id>.conclusion`: when `continue-on-error` is applied, `outcome` may be `failure` while `conclusion` is adjusted to `success`. If policies need the original failure, check the right field rather than only the adjusted overall status. Test this behavior on actual runner versions and workflows.

### Catching errors without resolving final state

A try/catch block may log an error and continue without deciding whether the pipeline should halt. Classify errors:

- **Mandatory errors:** scan did not run, timeout, authentication failure, missing data, unreadable provenance, or unresponsive policy engine. Must fail the gate.
- **Non-mandatory errors:** chart generation failures, supplemental benchmarks, or notification failures not affecting release decisions. May be logged and continued per policy.
- **Approved exceptions:** carrying an approval ID, authorized principal, scope, expiration, and justification. Must be recorded as an exception, never disguised as a passing scan.

Never turn a check-system error into "no issues found." If a scanner cannot run, the true result is "no evidence," not "no vulnerabilities."

## 5. Designing fail-closed security gates

A reliable security gate needs four properties:

1. **Consistent:** always produced for flows required by policy, never controlled by optional initiator inputs.
2. **Comprehensive:** depends on all mandatory checks and evaluates the proper change scope.
3. **Explicit:** distinguishes `success`, `failure`, `skipped`, `cancelled`, `timeout`, and approved exceptions.
4. **Appropriately privileged:** strictly evaluates results and renders a decision; deployment permissions reside in separate jobs.

### Example aggregating gate in GitHub Actions

The pattern below illustrates a gate job that always runs to evaluate mandatory job outcomes. `always()` is used on the aggregating gate so it can report failure if any dependency is skipped or fails. The `deploy` job runs only when both `build` and `security-gate` succeed.

```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/build.sh

  dependency-scan:
    needs: [build]
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/dependency-scan.sh

  secret-scan:
    needs: [build]
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/secret-scan.sh

  security-gate:
    needs: [build, dependency-scan, secret-scan]
    if: ${{ always() }}
    runs-on: ubuntu-latest
    steps:
      - name: Verify all mandatory checks succeeded
        env:
          BUILD_RESULT: ${{ needs.build.result }}
          DEPENDENCY_RESULT: ${{ needs.dependency-scan.result }}
          SECRET_RESULT: ${{ needs.secret-scan.result }}
        run: |
          set -eu
          for result in "$BUILD_RESULT" "$DEPENDENCY_RESULT" "$SECRET_RESULT"; do
            if [ "$result" != "success" ]; then
              echo "Required check did not succeed: $result" >&2
              exit 1
            fi
          done

  deploy:
    needs: [build, security-gate]
    if: ${{ needs.build.result == 'success' && needs.security-gate.result == 'success' }}
    runs-on: ubuntu-latest
    environment: production
    steps:
      - run: ./scripts/deploy-approved-artifact.sh
```

This pattern has several important characteristics:

- `dependency-scan` and `secret-scan` are mandatory jobs with no optional input conditions and no `continue-on-error`.
- `security-gate` uses `always()` solely to evaluate and aggregate statuses, never to deploy or grant permissions.
- Results are passed through environment variables. The script checks each status and fails if any mandatory job did not succeed.
- `deploy` requires both `build` and `security-gate` to succeed. If a scan is skipped, the gate fails and deployment does not run.
- Environment protections and production approvals must still be configured independently. The example does not replace provenance, signature, or artifact digest checks.

In real workflows, include all mandatory gates such as tests, signature verification, provenance, policies, and release approvals. If a "not applicable" condition exists, a policy engine must emit an auditable outcome and the gate must verify the policy permitting that case. Never accept a skipped job as an implicit exception.

### Separating optional jobs from release gates

Example of an optional preview job:

```yaml
jobs:
  preview:
    if: ${{ inputs.create_preview == true }}
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/create-preview.sh
```

This job is strictly for previews. It must never substitute for tests, scans, provenance, or approvals. If previews can write to registries or shared environments, assign separate permission scopes and control deployment targets; never assume "optional" means "zero risk."

## 6. Using always() safely for reporting and cleanup

Some steps must run even when builds or tests fail. Example:

```yaml
  report:
    needs: [build, security-gate, deploy]
    if: ${{ always() }}
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Summarize status
        env:
          BUILD_RESULT: ${{ needs.build.result }}
          GATE_RESULT: ${{ needs.security-gate.result }}
          DEPLOY_RESULT: ${{ needs.deploy.result }}
        run: |
          printf 'build=%s\n' "$BUILD_RESULT"
          printf 'security-gate=%s\n' "$GATE_RESULT"
          printf 'deploy=%s\n' "$DEPLOY_RESULT"
```

The reporting job can run to surface status after deployment is blocked. It must never use its reporting outcome to decide deployment can proceed, and must hold no production write credentials.

For cleanup:

- Delete only temporary workspaces or resources belonging to that specific job.
- Do not delete audit logs, provenance, release artifacts, or forensic evidence.
- Revoke temporary credentials if the issuance mechanism requires explicit revocation; still configure lifetimes so credentials expire even when cleanup fails to run.
- Cap cleanup timeouts and network permissions so runners are not held indefinitely.
- Never use cleanup to "patch" gate status to success or erase traces of failure.

A cleanup step using `always()` makes sense if the task must run after both failures and cancellations. If it only needs to run when the workflow has not been canceled, `!cancelled()` may be more appropriate. Test behavior when operators cancel runs, runners lose connectivity, or jobs time out.

## 7. Testing bypass paths before release

Visual inspection of YAML is not enough. Run deliberate scenarios on a test branch or staging environment to verify actual results.

| Test scenario | Expected outcome |
|---|---|
| Initiator disables optional job input | Optional job is skipped; mandatory security gate still runs |
| Mandatory scanner exits with non-zero code | Scanner job fails; gate fails; deploy is skipped |
| Scanner fails to fetch database or authenticate | Gate fails due to lack of valid evidence |
| A dependency job is skipped | Gate receives skipped status and fails |
| A step with `continue-on-error` errors out | Gate inspects original outcome or mandatory jobs disallow the flag; release fails |
| Scanner command before `tee` fails | `pipefail` or exit-code check fails the job |
| Build job fails while report uses `always()` | Report still runs; deploy does not run |
| Workflow is canceled mid-scan | Deploy does not run; cleanup/report execute per policy |
| Artifact is swapped for a different digest post-gate | Pre-deploy digest/provenance check fails |
| Another workflow path calls deploy directly | Target policy or permissions deny without matching evidence and approval |

### Check both entry and exit paths

- **Entry paths:** triggers, inputs, path filters, branch conditions, reusable workflows, schedules, and manual dispatches.
- **Dependency paths:** `needs`, job-level `if`, step-level `if`, matrices, job skips, and workflow cancellations.
- **Error paths:** exit codes, exceptions, timeouts, retries, `continue-on-error`, `|| true`, pipeline commands, and fallbacks.
- **Release paths:** selected artifact, digest, provenance, security gates, approvals, and deploy identity.
- **Out-of-workflow paths:** direct registry/cloud permissions, other automation, admin accounts, and manual deployment capabilities.

A pipeline can protect releases only if target systems also require corresponding evidence. If users can bypass CI and deploy directly using personal credentials, workflow controls alone are insufficient.

## 8. Evidence and monitoring

To investigate a release, retain:

- Workflow revision and conditional configuration at runtime.
- Trigger, actor, inputs used, and commit SHA.
- Outcome of every mandatory job and step, including skipped, canceled, and timed-out states.
- Exit codes of scan/test tools and reasons for any retries or exceptions.
- Scanner version, rulesets, policies, and test data needed to reproduce results.
- Security gate outcomes, evaluated dependency lists, and approved exceptions.
- Artifact digest, signature, provenance, environment approval, and deploy principal.
- Logs from registries, identity providers, and target environments.

Do not store only the final `success` status. Preserve individual check statuses to prove gates passed because checks actually executed and succeeded. Audit logs must be protected against tampering by jobs or operators with deployment privileges.

Monitor for warning signs:

- Security jobs skipped while releases still occur.
- Deploy jobs with `always()` or conditions allowing execution after dependency failures.
- Security scans with `continue-on-error`, `|| true`, or exception-swallowing handlers.
- Aggregating gates failing to check `skipped`, `cancelled`, or `unknown` states.
- Path filters omitting changes in workflows, dependencies, builds, or policies.
- Released artifacts whose digests do not match those checked by the gate.

## 9. Pipeline review checklist

- [ ] All mandatory checks are clearly classified and independent of optional initiator-controlled inputs.
- [ ] A stable security gate exists and always emits a result for every protected release flow.
- [ ] Gates distinguish `success`, `failure`, `skipped`, `cancelled`, `timed_out`, and unknown states.
- [ ] All privileged jobs list full mandatory dependencies and require successful outcomes.
- [ ] `always()` is never used as a condition for deploying, publishing, granting permissions, or modifying production.
- [ ] `always()` is used solely for least-privilege status aggregation, reporting, or cleanup.
- [ ] Mandatory scanners and security gates do not use `continue-on-error` or error-swallowing mechanisms.
- [ ] Scripts check exit codes accurately; pipeline commands use `pipefail` or handle each command's result.
- [ ] Path/branch conditions do not omit workflows, dependencies, runners, secrets, IAM, or release configurations.
- [ ] Reporting jobs hold no permissions to alter gate outcomes or trigger deployments.
- [ ] Artifacts are verified by digest and provenance immediately before deployment.
- [ ] Failure, skipped, cancelled, timeout, missing-result, and out-of-workflow deployment paths have been tested.
- [ ] Logs capture step-by-step results, workflow revisions, policies, artifact digests, approvals, and executing principals.

A trustworthy pipeline must fail closed at every release gate: if a mandatory check does not run, returns no result, or fails, sensitive actions must stop. Optional jobs can aid developers, and `always()` can preserve reporting and cleanup; however, release decisions must rest strictly on verified mandatory results that are traceable and bound to the exact artifact.
