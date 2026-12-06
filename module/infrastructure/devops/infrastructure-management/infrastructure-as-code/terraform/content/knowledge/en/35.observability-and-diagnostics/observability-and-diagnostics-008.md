# Collecting Versions, Plans, and Logs to Reproduce Errors

When Terraform encounters an error, the final message usually only indicates which operation failed. To find the root cause and reliably reproduce the error, collect sufficient context from the run: Terraform and provider versions, input configuration, workspace and backend, infrastructure state at execution time, generated plan, and relevant logs. Missing any one of these factors can cause the same configuration to yield different results on another machine or at another time.

In the Terraform module, learners practice managing infrastructure with HCL, providers, resources, modules, state, `plan`/`apply`, and CI/CD. The **Observability and Diagnostics** chapter focuses on building auditable technical evidence, protecting sensitive data, and helping teammates reproduce errors without accidentally modifying infrastructure.

## 1. Objectives of diagnostic collection

A good diagnostic bundle must answer five questions:

1. **Which command was run?** Record the exact working directory, command, arguments, variable files, and pipeline step.
2. **Which Terraform and provider versions?** Record CLI version, selected provider source and version, and external module versions if any.
3. **In what environment did the command run?** Identify OS, runner architecture, workspace, backend, access identity, and relevant environment variables.
4. **What did Terraform intend to do?** Save the plan and readable representation to identify which resources were created, updated, replaced, or destroyed.
5. **Where did the error appear?** Record logs, timestamps, execution step, verbatim error message, and events immediately preceding it.

Distinguish three types of information. **Configuration** tells what the team wants Terraform to manage. **State and API-read data** tell what status Terraform observed. **Plan** tells what Terraform intends to change when comparing configuration with read state. Logs help explain the process leading to that outcome.

No single log file replaces all of these data points. For instance, logs may show the API returned a permission error, yet without knowing which identity the provider used and which endpoint it connected to, others will struggle to reproduce it. Conversely, having only a plan may not explain why the provider failed to initialize or query the API.

## 2. Recording Terraform and provider versions

Version differences can alter how Terraform parses HCL, how providers interpret schemas, default values, refresh behavior, or state handling. Thus, the first step is recording the exact versions used during the failing run.

Run these commands inside the right root module directory:

```shell
terraform version
terraform providers
terraform workspace show
```

- `terraform version` displays the Terraform CLI version and providers installed in the working directory.
- `terraform providers` lists providers required by the configuration and modules, helping cross-check provider sources against the dependency tree.
- `terraform workspace show` confirms the active workspace. The same configuration can manage different resource sets across workspaces.

The `.terraform.lock.hcl` file records provider version selections and package checksums. Keep it alongside source changes and inspect its diff during upgrades. If the lock file changed unexpectedly, identify which command or process updated it.

Example version constraint declaration:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

The `required_version` constraint describes acceptable Terraform CLI versions. The `version` constraint inside each provider describes compatible provider versions. The two constraints have different meanings and do not replace the lock file. In reproducible environments, keep the lock file in version control and update it only via intentional changes.

When needing to reproduce an error, do not arbitrarily run `terraform init -upgrade`. This option can pick newer provider versions within constraints and alter initial conditions. To verify the lock file can be used as-is, run:

```shell
terraform init -lockfile=readonly
```

This command tells Terraform not to update the lock file. Initialization still requires backend access and downloading providers if not already present. Use the exact backend configuration and approved access permissions for the reproduction environment.

Beyond Terraform and providers, record external module versions. Modules fetched from registries or Git can vary by version or revision. If a module declaration references a Git branch rather than a specific commit, the same configuration can download different source code at two points in time. For critical modules, pin versions or revisions and record the selected source.

## 3. Recording the run environment and inputs

A plan depends on many factors outside `.tf` files. Before reproducing an error, build an environment profile with these items:

| Information group | Details to record | Why it matters |
| --- | --- | --- |
| Source code | Commit ID, branch, uncommitted changes, root module directory | Identifies exact configuration and templates read |
| Toolchain | Terraform CLI, OS, architecture, shell, auxiliary tool versions | Detects differences between personal workstations and CI runners |
| Providers and modules | Source, version, lock file, module version/revision | Identifies schemas and plugin behavior |
| Backend and state | Backend type, workspace, redacted state key or name, snapshot time | Identifies the resource set Terraform manages |
| Inputs | `.tfvars` files, used environment variables, relevant defaults | Recreates identical configuration values |
| Connectivity | Region, account/project, endpoint, cluster context, and masked identity | Identifies exact API and permission scope |
| Command | Full command, flags, working directory, and exit code | Reproduces the exact operation |

Some non-sensitive details can be captured with commands:

```shell
git rev-parse HEAD
git status --short
terraform version
terraform providers
terraform workspace show
```

If the project does not use Git, record the revision or release version of the configuration bundle per team workflow. For CI/CD, save the pipeline name, job, runner image, and run ID. Do not put tokens, passwords, private keys, or full sensitive variable values into reports.

In particular, record the variable files passed to the command and the order used. Terraform can receive values from variable defaults, `.tfvars` files, `-var-file` options, `TF_VAR_*` environment variables, or `-var` arguments. If the same variable is set in multiple sources, precedence can affect the result. List only filenames and variable names when values cannot be shared.

For example, these two commands do not necessarily yield the same plan:

```shell
terraform plan -var-file="staging.tfvars"
terraform plan -var-file="production.tfvars"
```

Do not swap a production variable file for another file and conclude you reproduced the original error. If inputs must be shared, create a sanitized copy and verify that the remaining values preserve the error-triggering condition.

## 4. Collecting and reading plans

A plan is critical evidence for understanding which resources Terraform intends to modify. When running `terraform plan`, Terraform reads configuration and state, and usually refreshes info from providers before computing changes. Thus, a plan reflects the state Terraform observed at runtime, given specific inputs and access permissions.

To save a plan into a readable file:

```shell
terraform plan -input=false -no-color -out="artifacts/diagnostic.tfplan"
terraform show -no-color "artifacts/diagnostic.tfplan"
```

The `artifacts` directory must exist before running. `-input=false` prevents Terraform from prompting interactively, suiting pipelines and reproductions with fully declared inputs. `-no-color` keeps output clean to store and diff in logs. `-out` saves the generated plan so `terraform show` can read it back.

Plan output commonly uses these symbols:

| Symbol | Meaning |
| --- | --- |
| `+` | Resource created |
| `~` | Resource updated in place |
| `-` | Resource destroyed |
| `-/+` | Resource replaced, typically destroy then create |
| `<=` | Data source read |

Pay close attention to replacement changes. A single attribute change can force the provider to destroy and recreate a resource instead of updating in place. If the resource stores data, holds IP addresses, or serves production traffic, replacement can cause downtime or data loss without protective strategies.

`-detailed-exitcode` can be used in CI to distinguish plan outcomes:

```shell
terraform plan -detailed-exitcode -input=false -no-color
```

- Exit code `0`: plan succeeded and no changes are required.
- Exit code `1`: error occurred while generating plan.
- Exit code `2`: plan succeeded and changes are present.

Pipelines must treat exit code `2` as a plan with changes requiring review, not as an ordinary execution failure. When using this command in scripts, preserve the original exit code and document how the pipeline interprets results.

If machine-readable data is needed, Terraform can export JSON from a saved plan:

```shell
terraform show -json "artifacts/diagnostic.tfplan" > "artifacts/diagnostic-plan.json"
```

JSON is useful when filtering resources, comparing attributes, or integrating with policy-checking tools. However, plans and JSON can contain sensitive values, even when the plan UI masks certain values as `(sensitive value)`. Do not send these files into public tickets, code repositories, or unauthorized chat channels. Store them only with access controls and retention limits.

A saved plan can serve as input to `terraform apply`. Therefore, a plan file is an artifact capable of modifying infrastructure if applied, not a harmless log file. In diagnostic work, only read the plan and do not apply it. If testing apply is necessary, use a test environment and a separate approval process.

Plans also have a time boundary. If state or infrastructure changes after creating a plan, the plan may no longer be valid to apply. When reproducing, record the plan generation timestamp and corresponding backend state; do not assume two plans at two different times will match.

## 5. Collecting Terraform logs

Terraform supports logging via the `TF_LOG` environment variable. Common levels include `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`, and `OFF`. When diagnosing hard-to-reproduce errors, `TRACE` offers the highest detail, yet generates large data volumes and may log sensitive information.

On Linux or macOS, enable logging temporarily for one command:

```shell
mkdir -p artifacts
TF_LOG=TRACE TF_LOG_PATH="artifacts/terraform-trace.log" terraform plan -input=false -no-color
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force artifacts | Out-Null
$env:TF_LOG = "TRACE"
$env:TF_LOG_PATH = "artifacts/terraform-trace.log"
terraform plan -input=false -no-color
Remove-Item Env:TF_LOG -ErrorAction SilentlyContinue
Remove-Item Env:TF_LOG_PATH -ErrorAction SilentlyContinue
```

`TF_LOG_PATH` specifies where logs are written. If unset, logs are usually written to standard error. Use a distinct path per run to avoid overwriting or mixing reproductions. Check access permissions and disk space of the log directory.

In Terraform versions supporting component-level logging, `TF_LOG_CORE` and `TF_LOG_PROVIDER` focus logs on Terraform Core or providers. Example:

```shell
TF_LOG_CORE=DEBUG TF_LOG_PROVIDER=TRACE TF_LOG_PATH="artifacts/provider-debug.log" terraform plan -input=false -no-color
```

Core logs help when examining configuration parsing, dependency graphs, state, or operation orchestration. Provider logs help when errors occur during plugin startup, authentication, sending requests, or reading API responses. Syntax and detail levels may depend on version; if per-component variables have no effect in your environment, check documentation for that Terraform version and use general `TF_LOG` briefly.

Do not leave `TRACE` permanently enabled on pipelines. Enable only for controlled diagnostic runs, limit scope, and disable immediately after gathering sufficient evidence. Logs can contain internal URLs, account names, headers, request/response payloads, configuration values, or provider-emitted data. Review contents and classify before sharing.

## 6. Reproducing errors under control

Reproducing an error means recreating enough of the exact conditions to observe the same phenomenon. Simply re-running the same command may not reproduce the error if provider versions, state, workspace, or API data changed.

Procedure:

1. **Pin revision.** Use the same commit or configuration version that produced the error. Record any uncommitted changes if the original run used them.
2. **Pin tooling.** Use the same Terraform CLI, provider, and module versions. Keep `.terraform.lock.hcl` intact; do not upgrade providers during reproduction.
3. **Pin working directory.** Run from the exact root module, preserving file structure, module sources, and templates referenced by configuration.
4. **Pin inputs.** Use the exact variable files, non-sensitive environment variables, and approved configuration values. Note secrets supplied via secret managers without copying them into reports.
5. **Pin state scope.** Confirm backend, workspace, and state key. If reproducing outside the original environment, use an authorized state snapshot and protect it as sensitive data.
6. **Pin identity and network.** Confirm account/project, region, endpoint, role, API permissions, DNS, proxy, and runner network reachability.
7. **Re-run plan.** Generate a new plan and logs in a dedicated artifact directory. Record exit code, timestamp, duration, and verbatim errors.
8. **Compare evidence.** Compare plan, versions, logs, and inputs between original and reproduction runs. Document differences instead of changing multiple factors at once.

For production errors, prefer reproducing in an isolated environment with equivalent data and permissions. If production state must be read, do so through the approved backend and permissions; avoid downloading state to personal laptops or creating uncontrolled copies. Do not run apply to test whether the error disappears.

Certain flags help narrow down issues, yet alter plan conditions:

- `-refresh=false` skips normal refresh and helps distinguish API read errors from state/configuration computation errors. Output does not fully reflect external drift and should not replace normal plans.
- `-target` restricts the scope of considered resources. It can skip dependencies or related changes, so use it only to test a specific hypothesis and note it clearly in reports.
- `-replace=ADDRESS` requests replacing a resource. This is a plan-mutating directive, not a harmless info-gathering flag. Do not add it during reproduction just to experiment.

Do not disable state locking to bypass lock errors. Locks protect concurrent runs from overwriting state. If a lock error occurs, record the backend, timestamp, lock message, and team lock-handling procedure; only release locks via authorized workflows after confirming no active process is running.

## 7. Classifying errors by evidence

Classifying errors helps pick the right data to inspect. Do not jump straight to editing HCL before determining whether the error stems from configuration, provider, backend, or runtime environment.

| Error group | Common signs | Evidence to inspect |
| --- | --- | --- |
| Syntax or configuration | HCL parse errors, missing variables, mismatched types | Config files, error lines, input variables, `terraform validate` output |
| Provider initialization | Cannot download plugin, wrong checksum, cannot start provider process | `terraform version`, lock file, `terraform init`, Core/provider logs, network to registry |
| Authentication or authorization | API returns `401`/`403` or access denied | Masked identity, account/project, role, scope, and related request logs |
| API connectivity | Timeout, DNS failure, TLS, proxy, or unreachable endpoint | Runner, endpoint, DNS, certificates, proxy, wait times, and provider logs |
| Backend or state | Cannot access backend, state lock, unexpected workspace or lineage | Backend type, workspace, redacted state key, lock message, and init logs |
| Unexpected plan | Resource replaced, repeating attribute changes, or drift appears | Plan, state at run time, refresh, provider version, and external changes |
| Error during apply | API rejects operation, quota, dependency, or partial operation | Approved plan, apply logs, events/API responses, and actual post-error state |
| Local vs. CI discrepancy | Personal machine succeeds while runner fails | Runner image, OS/architecture, environment variables, credentials, network, and working directory |

For instance, an `AccessDenied` error from a cloud API usually requires checking identity and policies. Changing version constraints will not fix permission errors. Similarly, a plugin download failure usually calls for checking registry, proxy, checksums, and lock file before editing resources.

If a plan reports a resource will be replaced, identify which attribute forces replacement per the provider schema. Compare configuration values with state values and API data. Do not remove resources from state or re-import just to make the plan look clean; state operations require a clear hypothesis, backups, and approved procedures.

## 8. Comparing two runs

When reproduction produces a different outcome than the original run, compare systematically from environment down to data:

| Order | Comparison question | Example difference |
| --- | --- | --- |
| 1 | Same source code? | Different commit or uncommitted files |
| 2 | Same Terraform/provider/modules? | Lock file updated or Git module pulled a new revision |
| 3 | Same working directory and command? | Missing `-var-file` or running in wrong root module |
| 4 | Same workspace/backend/state? | Running staging instead of production or state changed |
| 5 | Same inputs? | Different `TF_VAR_*` environment variables or secrets pointing to another account |
| 6 | Same access environment? | Runner lacks permissions, different proxy, or restricted endpoint |
| 7 | Did infrastructure change outside Terraform? | Operator edited manually or controller updated attributes |

If all conditions above match yet the error still does not reproduce, check timing and service consistency factors: API rate limits, eventual consistency, short-lived tokens, changing data source results, or concurrent events. Record timestamps and request IDs returned by the service if present; they help correlate provider-side logs.

Avoid changing multiple factors in a single test. Change one factor with a clear hypothesis, re-run in the appropriate environment, and record the outcome. This isolates which factor is tied to the error.

## 9. Protecting state, plans, and logs

Diagnostic artifacts can be more sensitive than source code. Terraform state, saved plans, JSON plans, and detailed logs can contain passwords, tokens, private endpoints, account details, variable values, and resource data. Marking variables with `sensitive = true` mainly affects how Terraform displays certain values; it does not guarantee stripping values from state or all log types.

Apply these principles:

- Store artifacts in storage with controlled read and download access. Grant access only to incident responders.
- Set short retention limits per internal policy; delete temporary artifacts once diagnosis completes.
- Do not commit state, saved plans, JSON plans, `TRACE` logs, or credential files to repositories.
- Do not post raw artifacts to public issues, paste services, or unapproved chat channels.
- When sharing, create a sanitized copy. Keep the original in a secure vault if cross-checking is required.
- Do not alter original logs to hide information and treat them as unaltered originals. Clearly label which copy was sanitized and store hashes or metadata of the original per team procedures.
- If tokens or secrets are discovered in artifacts shared out of scope, report per incident response procedures and revoke/rotate the affected secrets.

Before sending a diagnostic bundle, review account names, subscription/project IDs, internal URLs, IP addresses, headers, payloads, and values that identify environments. Replace them with consistent placeholders like `ACCOUNT_A`, `CLUSTER_TEST`, or `TOKEN_REDACTED`, provided necessary relationships to understand the error remain intact.

## 10. Reproducible bug report template

A clear report lets recipients know which commands to run and which data to inspect. You can use the following template:

```text
Title:
  [Terraform] <operation> failed at <resource/module>

Timestamp:
  <ISO-8601 timestamp and timezone>

Source code:
  Commit: <commit-id>
  Working directory: <root module>
  Uncommitted changes: <yes/no; description>

Versions:
  Terraform CLI: <terraform version>
  Provider: <source and version>
  Module: <source and version/revision>
  Lock file: <commit or checksum>

Environment:
  Runner/OS/architecture: <sanitized>
  Backend/workspace: <backend type and workspace>
  Account/region/endpoint: <placeholder>
  Identity: <masked role/service account>

Command:
  <full command, omitting secret values>

Inputs:
  <var-file names, relevant env var names, no secrets>

Expected result:
  <description>

Actual result:
  <verbatim sanitized error message>
  Exit code: <code>

Plan:
  <relevant resource/action; artifact location in secure storage>

Logs:
  <artifact location, log level, time window, and request ID if any>

Reproduction steps:
  1. <step>
  2. <step>
  3. <command and result>

Attempted:
  <single-factor changes and results>

Sharing restrictions:
  <which artifacts contain sensitive data and secure storage location>
```

Error messages should be kept technically verbatim after scrubbing secrets. If logs are trimmed, clearly state which sections were omitted and keep relevant timestamps or error lines so others can locate them in the original.

## 11. Scenario exercise

A pipeline runs Terraform on a CI runner. `plan` succeeds on an engineer's workstation yet fails on the runner with the provider returning `403 Forbidden`. The team needs to determine whether this is a configuration, version, or access permission error.

Follow in sequence:

1. Record commit, root module, `plan` command, and variable files used in both environments.
2. Collect `terraform version`, `terraform providers`, and the lock file; confirm both environments use the same Terraform CLI, provider, and module revisions.
3. Record workspace, backend, account/project, region, and masked endpoints. Do not copy tokens into the report.
4. Verify whether the runner uses the same identity type as local. If using a different identity, compare roles and policies at the required API permission level.
5. Generate a plan and provider logs in a controlled run. Record request ID, timestamp, and response code if provided by the API.
6. Compare identity, endpoint, and permissions before editing Terraform configuration.

If versions and configuration match yet the runner uses a service account lacking read permissions for a resource type, the cause lies in identity or policy. If the runner targets the wrong account or endpoint, fix environment configuration. If the provider fails to initialize before calling the API, shift inspection to plugins, lock file, network, and initialization logs.

Once the cause is identified, the team makes the smallest change in configuration or access permissions, re-runs `plan`, and requests review. There is no need—and it is unwise—to run `apply` just to verify the `403` error disappeared.

## 12. Pre-handoff checklist

- [ ] Exact configuration commit or revision included.
- [ ] Terraform CLI, provider, and module versions included.
- [ ] Lock file and any dependency changes recorded.
- [ ] Working directory, command, arguments, and exit code included.
- [ ] Workspace, backend, and state scope recorded without exposing secrets.
- [ ] Variable files and relevant environment variables listed.
- [ ] Saved plan or necessary plan excerpt placed in secure storage.
- [ ] Logs at appropriate level with timestamps included.
- [ ] Reproduction steps and expected/actual results included.
- [ ] Reviewed and sanitized before sharing.
- [ ] No apply or state operations performed outside approved scope.

## 13. Self-check questions

1. Why must both the Terraform CLI version and provider versions be saved when reproducing an error?
2. How does `.terraform.lock.hcl` help make dependencies reproducible?
3. How does a plan differ from a log, and why must a saved plan be protected?
4. When should `TF_LOG`, `TF_LOG_CORE`, or `TF_LOG_PROVIDER` be used?
5. Why can running `plan` with `-refresh=false` produce different results from a regular plan?
6. Which factors must match between local and CI to reproduce an error?
7. Why must state locking never be disabled or a plan applied just to investigate an error?
8. Does `sensitive = true` guarantee tokens will not appear in state or logs?

When handing off a Terraform error, the recipient needs enough data to understand the environment, identify the exact operation, and reproduce under control. Recording versions, plans, and logs aligned to the same timestamp separates configuration errors from provider, backend, state, access permission, or external change errors, while reducing the risk of introducing unintended changes during diagnosis.
