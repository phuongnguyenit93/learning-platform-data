# Preventing Scripts from Swallowing Errors, Ignoring Results, or Implicitly Picking the Wrong Environment

A deployment pipeline can show green even though a critical step failed. A script might continue after a failing command, a pipeline might preserve only the exit code of the last command, a function might ignore a return value, or a deployment tool might use a default context pointing to the wrong cluster. These bugs are dangerous because the system reports success while actual state does not match the intended release.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, execution automation must ensure every step has explicit inputs, verified results, errors propagated back to the pipeline, and the target environment confirmed before changes occur. Deployment scripts sit on the production control path; they must be designed, tested, and observed like application code.

This lesson focuses on the root causes behind scripts swallowing errors, ignoring results, or implicitly picking the wrong environment, along with execution patterns that stop pipelines at the right time and provide verifiable evidence.

## 1. Execution Contract of a Deployment Script

A reliable script needs an explicit contract before running:

- **Inputs:** environment, artifact digest, config revision, namespace, region, and operational parameters.
- **Preconditions:** access permissions, system state, tool versions, and safety conditions.
- **Actions:** the changes the script is authorized to make.
- **Outputs:** status, release ID, applied artifact/config, and verification evidence.
- **Exit status:** exit code indicating success or failure category.
- **Side effects:** resources, data, or traffic that may be altered.
- **Timeout/retry:** time limits and retry policies.
- **Audit:** who/what program ran, when, with which parameters, and with what result.

Reaching the last line of a script must never be treated as proof of success. A script succeeds only when every mandatory step satisfies its conditions, target state is verified, and the true result is returned to the caller.

### Every Step Must Produce a Deterministic Result

A step can return:

- Success: conditions satisfied with evidence.
- Failure: action incomplete or state incorrect.
- Intentional skip: condition did not apply and the reason was recorded.
- Intervention required: missing permissions, approval, or an external condition.

Never turn a failure into “skipped” just to keep the pipeline moving. If an optional step does not apply, the script must state that explicitly; if a mandatory step fails, it must return a non-zero exit code.

## 2. Exit Codes Are Critical Control Signals

Most shells and CLI tools use exit codes to communicate outcomes:

- Code 0 typically indicates success.
- Non-zero codes indicate failure or a tool-defined special state.

Exact meanings depend on the program. For instance, a search tool may return 1 when nothing matches; that can be normal during a check step, yet an error if the step requires finding a resource.

### Never Ignore Exit Codes

Patterns that easily mask errors:

~~~bash
deploy-command
echo "deploy finished"
~~~

If the shell is not configured to exit on error, `echo` still runs. If the script ends with `echo`, the final exit code can be 0 and the pipeline reports success even though `deploy-command` failed.

A similar bug occurs when overwriting status before checking it:

~~~bash
deploy-command
status=$?
echo "starting verification"
verify-command
exit 0
~~~

Here, the deploy result is discarded and the script explicitly returns 0. Every mandatory step must be checked immediately after execution.

### Propagate Exit Codes to the Caller

A child script must return its real result to the parent script. If the parent invokes a child without checking status, the pipeline keeps running. Wrapper functions must also return the original error code rather than always returning success.

~~~bash
run_required() {
  local step_name="$1"
  shift

  printf 'START step=%s\n' "$step_name"

  if "$@"; then
    printf 'PASS step=%s\n' "$step_name"
    return 0
  else
    local rc=$?
    printf 'FAIL step=%s exit_code=%s\n' "$step_name" "$rc" >&2
    return "$rc"
  fi
}
~~~

This function takes a step name and the command with separate arguments. If the command fails, it logs the exit code and returns that exact code to the caller.

## 3. Error Control in Bash

Bash provides useful options, though a single configuration line should never be treated as an absolute guarantee.

### Strict Mode Helps, With Known Limitations

A common pattern:

~~~bash
set -Eeuo pipefail
~~~

- **-e:** instructs the shell to exit when a command fails in most ordinary contexts.
- **-u:** treats referencing unset variables as an error.
- **-o pipefail:** causes a pipeline to return an error if any command in the pipeline fails, rather than only checking the last command.
- **-E:** ensures `ERR` traps are inherited inside certain function and subshell contexts.

However, `-e` has contextual exceptions such as `if` conditions, loops, `&&`/`||` lists, and certain command substitutions. Functions invoked inside conditional checks may also behave unexpectedly. Therefore:

- Use explicit checks for critical steps.
- Do not rely on `set -e` as a substitute for error handling.
- Test both success and failure branches.
- Never use a `trap` solely to print a message and continue.
- Preserve the original exit code during error handling.

### Pipelines Can Mask Errors

By default, shells may take the exit code of the last command in a pipeline. Example:

~~~bash
deploy-command 2>&1 | tee deploy.log
~~~

If `deploy-command` fails while `tee` writes logs successfully, the pipeline can return 0. Enable `pipefail`:

~~~bash
set -o pipefail
deploy-command 2>&1 | tee deploy.log
~~~

Then failures inside the pipeline propagate outward. Still inspect exit codes and logs to determine which command failed.

### Capturing Status of Each Command in a Pipeline

Bash exposes the `PIPESTATUS` array holding exit codes for each pipeline stage. Read it immediately after the pipeline because any subsequent command overwrites the array:

~~~bash
set +e
deploy-command 2>&1 | tee deploy.log
pipeline_status=("${PIPESTATUS[@]}")
set -e

deploy_rc="${pipeline_status[0]}"
tee_rc="${pipeline_status[1]}"

if (( deploy_rc != 0 )); then
  printf 'deploy failed: %s\n' "$deploy_rc" >&2
  exit "$deploy_rc"
fi

if (( tee_rc != 0 )); then
  printf 'log capture failed: %s\n' "$tee_rc" >&2
  exit "$tee_rc"
fi
~~~

This example separates deployment failure from logging failure. In real scripts, ensure toggling `errexit` aligns with the rest of the flow and no command executes between the pipeline and capturing `PIPESTATUS`.

### Command Substitution and Masked Errors

Command substitution is frequently used to capture output:

~~~bash
target_context="$(resolve-context)"
~~~

Verify that `resolve-context` actually succeeded. If a script performs multiple assignments or string concatenations, keep each critical operation as a separate step and validate its output before using it.

Never fall back to an empty string or default value when environment resolution fails. An undetermined context must stop the script before mutating resources.

### Special Exit Statuses

Some commands use code 1 to indicate “not found,” “no changes,” or “false condition.” Distinguish between:

- Code 0: condition met.
- Documented special code: valid outcome, though not conventional success.
- Other codes: execution error.

For instance, `grep` returns 1 when no lines match and another code on error. If zero matches is a valid case, handle code 1 explicitly; never use a generic `|| true` to swallow all errors.

## 4. Error Control in PowerShell

In PowerShell, cmdlet errors and native program exit codes are two separate mechanisms that must be controlled independently.

### ErrorActionPreference

You can set:

~~~powershell
$ErrorActionPreference = 'Stop'
~~~

This turns many non-terminating cmdlet errors into terminating flow-stopping errors. However, it does not replace checking exit codes of native programs such as `kubectl`, `terraform`, `helm`, or other deployment tools.

For native programs, `stderr` and exit codes are distinct signals. How PowerShell converts `stderr` into error records varies across versions and configurations. If setting `ErrorActionPreference` to `Stop` script-wide, test how the runner handles native `stderr`; never let a warning on `stderr` prevent reading the actual exit code.

### Checking LASTEXITCODE Immediately After Native Commands

Example:

~~~powershell
Get-Command -Name 'kubectl' -CommandType Application -ErrorAction Stop | Out-Null
& kubectl get deployment orders-api --namespace production
$nativeExitCode = $LASTEXITCODE

if ($nativeExitCode -ne 0) {
    throw "kubectl get deployment failed with exit code $nativeExitCode"
}
~~~

Capture `$LASTEXITCODE` immediately after the native command. Running another program before saving the value can overwrite the status you intended to inspect.

### Wrapper for Native Commands

Standardize invocation:

~~~powershell
function Invoke-NativeCommand {
    param(
        [Parameter(Mandatory)]
        [string]$FilePath,

        [Parameter()]
        [string[]]$ArgumentList = @()
    )

    $nativeCommand = Get-Command -Name $FilePath -CommandType Application -ErrorAction Stop
    $nativeExitCode = $null
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $nativeCommand.Path @ArgumentList
        $nativeExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }

    if ($null -eq $nativeExitCode) {
        throw "$FilePath did not return a native exit status"
    }

    if ($nativeExitCode -ne 0) {
        throw "$FilePath failed with exit code $nativeExitCode"
    }
}
~~~

Call the wrapper with separate arguments:

~~~powershell
Invoke-NativeCommand -FilePath 'kubectl' -ArgumentList @(
    'apply',
    '-f',
    'deployment.yaml',
    '--namespace',
    'staging'
)
~~~

Never concatenate an entire command into a string and execute it with `Invoke-Expression`. Separating arguments preserves data boundaries and reduces quoting bugs and injection risks.

### Distinguishing $? and LASTEXITCODE

- `$?` reflects the success status of the most recent PowerShell statement.
- `$LASTEXITCODE` holds the exit code of the most recent native program.

For native commands, always check `$LASTEXITCODE`. Behavior around `stderr` and native pipelines differs across PowerShell versions; never infer success simply from the absence of exceptions or red output.

## 5. Never Let Pipelines Continue After Mandatory Step Failures

Pipelines must define which steps are mandatory and which can run independently to collect diagnostics.

Examples:

- Artifact validation fails: stop before deploy.
- Environment verification fails: stop before changes.
- Applying manifest fails: do not run promote.
- Readiness timeout: do not shift traffic.
- Smoke test fails: keep stable version and block release.
- Failure notification: can be recorded separately, yet must never turn a failed deploy status into success.

### Separating Main Steps from Cleanup Steps

Cleanup may need to run even when deployment fails, yet must not mask the original error. Use `trap` or `finally` to collect logs and release resources, then preserve the original exit code.

A pattern to avoid:

~~~bash
deploy-command || true
cleanup-command
exit 0
~~~

This turns every deploy failure into success. When cleanup is needed, save the failure status in a variable, run cleanup, and exit with the original error code.

~~~bash
deploy_rc=0

if deploy-command; then
  printf 'deploy succeeded\n'
else
  deploy_rc=$?
  printf 'deploy failed: %s\n' "$deploy_rc" >&2
fi

cleanup-command || cleanup_rc=$?

if (( deploy_rc != 0 )); then
  exit "$deploy_rc"
fi

if [[ -n "${cleanup_rc:-}" ]] && (( cleanup_rc != 0 )); then
  exit "$cleanup_rc"
fi
~~~

This example shows preserving deploy errors separately from cleanup errors. Production scripts should initialize variables, keep cleanup idempotent, and define explicitly whether cleanup failures fail the pipeline or raise a warning per policy.

## 6. Selecting the Target Environment Explicitly

One of the riskiest errors is relying on the default context of the pipeline runner. Tools may point to a different cluster, account, subscription, project, or namespace than intended.

Never let scripts guess the environment from:

- Current `kubectl` context.
- Cloud CLI default account or project.
- Environment variables left over from a prior job.
- Personal configuration files on a runner.
- Git branch or branch name without a controlled mapping.
- Hardcoded defaults in the script when parameters are missing.

### Requiring Explicit Environment Input

Bash example:

~~~bash
: "${TARGET_ENV:?TARGET_ENV is required}"

case "$TARGET_ENV" in
  dev|staging|production)
    ;;
  *)
    printf 'unsupported TARGET_ENV: %s\n' "$TARGET_ENV" >&2
    exit 2
    ;;
esac
~~~

Never default to production when a variable is missing or unrecognized. Configuration errors must be caught before invoking resource-mutating tools.

### Using Governed Mappings

Each environment should map to concrete values:

| Attribute | Example to Specify |
|---|---|
| Environment | `staging` or `production` |
| Cloud account/project | Exact ID |
| Region | Target region |
| Cluster/context | Cluster name or identifier |
| Namespace | Workload namespace |
| Artifact | Digest to deploy |
| Configuration | Approved revision |
| Identity | Service account/workload identity |
| Traffic target | Corresponding gateway or target group |

Never derive critical values from approximate strings or non-unique resource names.

### Verifying Actual Context Before Applying

The flow should:

1. Read the input environment.
2. Look up the mapping from trusted configuration.
3. Authenticate cloud identity and current permissions.
4. Read actual context/account/region from the CLI.
5. Compare against expected values.
6. Verify namespace and resource scope.
7. Proceed only if every value matches.

If any value is unknown or mismatched, halt before the write step.

## 7. Guards Before Production Operations

Before high-impact operations, scripts must check conditions and display the exact target.

Useful guards:

- Environment is on the allowlist.
- Account/project/cluster matches.
- Namespace lies within permitted scope.
- Artifact digest matches the release record.
- Config revision matches.
- User or pipeline has an authorized identity.
- Current resources are in expected state.
- No other deployment holds a lock.
- Capacity and readiness prerequisites pass.
- Approval gate is satisfied if required by workflow.

### Never Use Interactive Prompts in Non-Interactive Pipelines

Automated scripts must never wait indefinitely for someone to type “yes.” For production, approvals should happen via CI/CD system gates or audited approval mechanisms. Scripts receive approval evidence and validate it prior to acting.

A flag like `--confirm-production` should be only part of a guard, never sole proof of authorization. Verify environment, identity, and policy together.

### Dry-Run and Plan

Where supported by the tool, run `plan`/`diff` before `apply` to preview expected changes. Dry-runs catch wrong scopes and unintended edits, yet do not replace checking actual context or permissions.

Plan results should be tied to the exact artifact, config, and state used at apply time. If state changes after planning, generate a new plan rather than applying a stale one.

## 8. Quoting, Arguments, and Environment Variables

Quoting bugs can cause commands to receive different arguments than intended. They can also introduce command injection if input data is concatenated into command strings.

### Pass Arguments Separately

Prefer invoking programs with an executable and individual arguments instead of building a command string and passing it to `eval`.

In Bash:

~~~bash
kubectl apply   --filename "$manifest_path"   --namespace "$target_namespace"
~~~

In PowerShell:

~~~powershell
& kubectl apply --filename $manifestPath --namespace $targetNamespace
$nativeExitCode = $LASTEXITCODE
if ($nativeExitCode -ne 0) {
    throw "kubectl apply failed: $nativeExitCode"
}
~~~

### Validate Input Data

Values such as environment, namespace, release ID, and file paths should be validated against allowed formats. Do not merely strip odd characters and continue; define valid allowlists.

Never pass untrusted content into:

- `eval` or `Invoke-Expression`.
- Dynamically constructed shell scripts.
- Unparameterized SQL strings.
- Executable templates.
- Command options without value validation.

### Prevent Empty Variables from Changing Scope

An empty path or namespace variable can make a tool fall back to defaults. Before executing, verify all mandatory parameters are non-empty and point to the right scope.

Avoid implicit fallbacks like “if namespace is absent, use default.” Defaults vary by runner and user.

## 9. Never Ignore Outputs or Verification Results

Exit code 0 only tells you the command reported success per its contract. It does not prove the desired state exists in the target system.

For instance, an apply command can be accepted while the rollout remains incomplete. Read state after the operation:

- Correct artifact digest is running.
- Correct config revision.
- Expected replica count and Ready status.
- Endpoints are published.
- Health checks and smoke tests pass.
- Live traffic reaches the right version.
- No business errors exceed thresholds.

### Check Outcomes Instead of Only Commands

A deploy step can be specified with preconditions and postconditions:

| Step | Precondition | Postcondition |
|---|---|---|
| Apply artifact | Correct context, valid digest | Workload declares desired digest |
| Wait rollout | Workload applied | New replicas Ready/Available |
| Verify endpoint | Route published | Smoke tests through route pass |
| Promote traffic | Release gate passed | Router confirms traffic target |
| Complete | SLO healthy in observation window | Release record marked complete |

If postconditions fail, the pipeline must report failure even if the preceding command returned 0.

## 10. Bounded Timeouts and Retries

Wait commands without timeouts can hold runner resources indefinitely. Infinite retries can hide configuration errors and overload systems.

### Timeouts

Every step needs an appropriate timeout:

- API calls and cloud CLIs.
- Infrastructure apply.
- Waiting for rollout/readiness.
- Smoke tests.
- Waiting for locks.
- Database migrations or backfills.
- Traffic shifting and propagation.

Timeouts should align with operational SLOs and realistic startup times. On timeout, scripts must stop subsequent steps, gather state, and return an error.

### Retries

Retry only potentially transient errors such as network timeouts, throttling, or service unavailability. Never retry endlessly on:

- Wrong environment or permissions.
- Invalid manifests.
- Incompatible schemas.
- Missing required secrets/configs.
- Nonexistent artifacts.
- Policy denials.

Use bounded retry counts, exponential backoff, and jitter. Once retries are exhausted, return the final error and preserve evidence.

### Avoid Retrying Non-Idempotent Operations

A command might create a resource while the client times out before receiving the response. Blind retries can create duplicate records or resources. Use idempotency keys, request IDs, unique names, or inspect actual state before retrying.

## 11. Idempotency and Concurrency Control

A script may be re-run due to pipeline retries, manual re-triggers, or runner disconnects. Operations should be idempotent: repeated runs converge the system to desired state without duplicating side effects.

Principles:

- Use stable resource identities.
- Inspect current state before creating or deleting.
- Attach release IDs and idempotency keys.
- Avoid random names when identifying the same deployment.
- Separate create, update, and delete operations.
- Persist checkpoints for migrations or long tasks.
- Support resuming after interruption.

### Pipeline Locking

Two pipelines running concurrently can deploy to the same environment or alter the same traffic router simultaneously. Enforce concurrency control per service/environment:

- Only one release mutates the active target at a time.
- Locks have an owner, timestamp, and TTL or lease mechanism.
- Locks are released upon completion or controlled expiration.
- New pipelines verify lock state before starting.
- Never delete another owner's lock solely because time elapsed without checking state.

Locks do not replace context and state checks. They solely coordinate operations that must run sequentially.

## 12. Logging, Output, and Auditing

Script logs should show operators which steps ran, with which non-sensitive inputs, what results occurred, and why execution stopped.

A log event should contain:

- Timestamp.
- Pipeline run ID and release ID.
- Service and environment.
- Step name.
- Artifact digest/config revision.
- Target account/cluster/namespace as appropriate.
- Duration.
- Exit code or status.
- Error category and correlation ID.

Never log secrets, tokens, private keys, passwords, or sensitive payloads. When confirming credentials, log masked identities or secret reference IDs appropriately.

### Separating Diagnostic Logs from Machine-Readable Results

Text logs serve humans; pipelines need structured outputs for orchestration. Emit a JSON summary containing:

- `status`.
- `environment`.
- `release_id`.
- `artifact_digest`.
- `config_revision`.
- `completed_steps`.
- `failed_step`.
- `exit_code`.
- `verification_result`.

Output schemas must be stable and versioned if downstream steps rely on them.

### Never Let Logging Failures Mask Deployment Failures

If logging fails after a deployment failed, preserve the deployment error as the primary failure and record the logging error separately. If deployment succeeds yet mandatory audit logging fails, policy must specify explicitly whether the release can be marked complete. Never silently drop audits and report success.

## 13. Gate-by-Gate Pipeline Execution

A safe pipeline should be split into clearly bounded steps and advance only when the prior gate passes.

~~~mermaid
flowchart TD
    A[Receive inputs and release metadata] --> B[Validate parameters]
    B --> C[Verify identity and environment]
    C --> D[Preflight and lock]
    D --> E[Verify artifact/config]
    E --> F[Plan or dry-run]
    F --> G[Apply/deploy]
    G --> H[Check exit code]
    H --> I[Wait for readiness with timeout]
    I --> J[Smoke test and postconditions]
    J --> K{All gates passed?}
    K -->|No| L[Keep traffic stable, collect evidence]
    K -->|Yes| M[Promote per policy]
    M --> N[Observe and record release result]
    N --> O[Release lock]
~~~

Every gate needs:

- Defined inputs and outputs.
- Full exit status propagation.
- Timeout and retry policies.
- Logs and correlation IDs.
- Failure behavior.
- Resume conditions if the pipeline is interrupted.

Avoid bundling multiple mutating operations into one long uncheckpointed command. When an error occurs, the team must know precisely which steps succeeded and which did not.

## 14. Bash Example: Deploying with Explicit Environment Checks

The following example illustrates input checks, environment mapping, cluster verification, deploy invocation, and rollout verification. Context and namespace names are illustrative; replace them with governed mappings in real projects.

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${TARGET_ENV:?TARGET_ENV is required}"
: "${IMAGE_DIGEST:?IMAGE_DIGEST is required}"

case "$TARGET_ENV" in
  staging)
    expected_context="cluster-staging"
    target_namespace="orders-staging"
    ;;
  production)
    expected_context="cluster-production"
    target_namespace="orders-production"
    ;;
  *)
    printf 'unsupported environment: %s\n' "$TARGET_ENV" >&2
    exit 2
    ;;
esac

actual_context="$(kubectl config current-context)"
if [[ "$actual_context" != "$expected_context" ]]; then
  printf 'context mismatch: expected=%s actual=%s\n' \
    "$expected_context" "$actual_context" >&2
  exit 3
fi

run_required() {
  local step_name="$1"
  shift

  printf 'START step=%s env=%s\n' "$step_name" "$TARGET_ENV"
  if "$@"; then
    printf 'PASS step=%s\n' "$step_name"
  else
    local rc=$?
    printf 'FAIL step=%s exit_code=%s\n' "$step_name" "$rc" >&2
    return "$rc"
  fi
}

run_required deploy kubectl set image \
  deployment/orders-api \
  "orders-api=$IMAGE_DIGEST" \
  --namespace "$target_namespace"

run_required rollout kubectl rollout status \
  deployment/orders-api \
  --namespace "$target_namespace" \
  --timeout=5m

run_required verify kubectl get deployment orders-api \
  --namespace "$target_namespace"

printf 'DEPLOYMENT_RESULT=SUCCESS env=%s digest=%s\n' \
  "$TARGET_ENV" "$IMAGE_DIGEST"
~~~

Key points:

- Environment and digest are mandatory inputs.
- Environment values must belong to an allowlist.
- Script compares actual context against expected context.
- Each mandatory step runs via a wrapper verifying its outcome.
- Rollout has a timeout.
- Script never relies on a default context unverified.

In real production environments, add checks for cloud account, region, namespace policies, artifact provenance, approvals, and smoke tests via live routes.

## 15. PowerShell Example: Checking Native Exit Codes and Environments

~~~powershell
param(
    [Parameter(Mandatory)]
    [ValidateSet('staging', 'production')]
    [string]$Environment,

    [Parameter(Mandatory)]
    [string]$ImageDigest
)

$ErrorActionPreference = 'Stop'

$targets = @{
    staging = @{
        Context = 'cluster-staging'
        Namespace = 'orders-staging'
    }
    production = @{
        Context = 'cluster-production'
        Namespace = 'orders-production'
    }
}

$target = $targets[$Environment]

function Invoke-NativeCommand {
    param(
        [Parameter(Mandatory)]
        [string]$FilePath,

        [Parameter()]
        [string[]]$ArgumentList = @()
    )

    $nativeCommand = Get-Command -Name $FilePath -CommandType Application -ErrorAction Stop
    $nativeExitCode = $null
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $nativeCommand.Path @ArgumentList
        $nativeExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }

    if ($null -eq $nativeExitCode) {
        throw "$FilePath did not return a native exit status"
    }

    if ($nativeExitCode -ne 0) {
        throw "$FilePath failed with exit code $nativeExitCode"
    }
}

$actualContext = Invoke-NativeCommand -FilePath 'kubectl' -ArgumentList @(
    'config', 'current-context'
)

if ($actualContext.Trim() -ne $target.Context) {
    throw "Context mismatch: expected $($target.Context), got $actualContext"
}

Invoke-NativeCommand -FilePath 'kubectl' -ArgumentList @(
    'set', 'image',
    'deployment/orders-api',
    "orders-api=$ImageDigest",
    '--namespace', $target.Namespace
)

Invoke-NativeCommand -FilePath 'kubectl' -ArgumentList @(
    'rollout', 'status',
    'deployment/orders-api',
    '--namespace', $target.Namespace,
    '--timeout=5m'
)
~~~

This is a structural example, not a complete production script. In real environments, context mappings must come from trusted configuration alongside cloud identity and release metadata verification. The command reading context has its exit code checked separately before comparison.

## 16. Testing Scripts Before Production Use

Deployment scripts also require testing. Never run once on a happy path and assume it is safe.

### Testing the Happy Path

- Valid inputs.
- Correct environment mapping.
- Tools return exit code 0.
- Postconditions pass.
- Output summary contains full metadata.
- Lock is released.

### Testing Failure Paths

- Missing mandatory parameters.
- Invalid environment.
- Mismatched context/account.
- Native command returns non-zero code.
- Mid-pipeline command fails while final command succeeds.
- Readiness timeout.
- Smoke test failure.
- Unable to write log or output file.
- Runner interrupted between steps.
- Lock held by another pipeline.

### Fault Injection

Replace commands with stubs or mocks to force non-zero exit codes, timeouts, or bad outputs. You do not need to trigger real production failures to verify a script's error handling.

Verify that:

- Subsequent steps do not run when a mandatory step fails.
- The original exit code propagates to the caller.
- Cleanup still runs without masking errors.
- No write operations execute when environment guards fail.
- Retries stay within configured limits.
- Resume creates no duplicate side effects.

### Testing Configuration and Contracts

If scripts output JSON or result artifacts, validate their schema. If scripts are invoked from multiple pipelines, verify callers pass all required arguments and handle exit statuses accurately.

## 17. Common Pitfalls

- **Command fails but script continues:** missing exit code checks or error handling.
- **Pipeline hides errors:** checking only the final command's exit status.
- **Relying solely on `set -e`:** missing shell contextual exceptions.
- **Functions always returning 0:** wrappers masking child command status.
- **Using generic `|| true`:** turning real failures into valid states.
- **Ignoring `$LASTEXITCODE`:** native command fails while PowerShell continues.
- **Checking `$?` only after multiple commands:** the status to inspect was overwritten.
- **Using default contexts:** deploying to an unintended cluster/account.
- **Missing environment falls back to default:** script picks an unrequested target.
- **Concatenating commands into strings and using `eval`:** quoting bugs or command injection.
- **Skipping postcondition checks:** command succeeded yet rollout is not ready.
- **No timeouts:** pipelines hang and hold runners.
- **Infinite retries:** hides config errors and increases load.
- **Cleanup returns 0 after failure:** erases original exit code.
- **Two pipelines running concurrently:** overwrite release state or traffic targets.
- **Logs containing secrets:** leaks credentials in CI/CD systems.

## 18. Pre-Production Checklist for Deployment Scripts

### Inputs and Environment

- [ ] Every mandatory parameter is declared and validated.
- [ ] Environment belongs to an allowlist with no implicit defaults.
- [ ] Account/project, region, cluster/context, and namespace are verified.
- [ ] Artifact digest and config revision match the release record.
- [ ] Identity and execution permissions are verified.
- [ ] Approval gate is verified if required by workflow.

### Exit Codes and Errors

- [ ] Every mandatory step checks exit status.
- [ ] Pipeline commands use `pipefail` or equivalent mechanisms.
- [ ] Wrapper functions return original errors.
- [ ] Native commands in PowerShell check `$LASTEXITCODE`.
- [ ] No `|| true` or empty catch blocks mask errors.
- [ ] Cleanup does not overwrite deploy failures.
- [ ] Errors are classified and propagated to callers.

### Execution and Outcomes

- [ ] Arguments are passed separately; `eval` is never used.
- [ ] Timeouts and retries are bounded.
- [ ] Retries apply only to transient errors.
- [ ] Operations are safely re-runnable or idempotent.
- [ ] Locks/concurrency controls exist where needed.
- [ ] Postconditions are verified post-deploy.
- [ ] Traffic is never promoted if readiness or smoke tests fail.

### Observability and Testing

- [ ] Logs include run ID, release ID, environment, and step.
- [ ] Secrets and sensitive data are masked.
- [ ] Machine-readable outputs follow a stable schema.
- [ ] Tests cover invalid inputs, wrong contexts, and non-zero exit codes.
- [ ] Tests cover in-pipeline failures, timeouts, and interruptions.
- [ ] Evidence confirms cleanup and resume work properly.
- [ ] Execution outcomes are persisted for auditing.

## Conclusion

Reliable deployment scripts make inputs explicit, verify the target environment, inspect every exit code, and confirm post-operation state. Bash strict mode and PowerShell `ErrorActionPreference` help but do not replace explicit error handling; pipelines need `pipefail` or per-stage checks, and PowerShell native commands require checking `$LASTEXITCODE` immediately after execution.

Never let defaults or personal contexts decide production targets. Use allowlists, governed mappings, identity checks, preflight checks, and postconditions. Combining timeouts, bounded retries, idempotency, locks, logging, and fault-injection tests ensures execution automation stops at the right time, propagates errors accurately, and provides clear evidence for every deployment.
