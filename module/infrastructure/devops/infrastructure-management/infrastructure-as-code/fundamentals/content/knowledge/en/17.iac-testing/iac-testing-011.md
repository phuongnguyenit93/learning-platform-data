# Choosing Appropriate Test Evidence Instead of Relying Only on Exit Code Zero

A test command exiting with code `0` only indicates that the process reported success according to how it was implemented. It does not prove the infrastructure reached the desired state, policies were complied with, or the application can serve users. A script can exit `0` while running zero assertions; a pipeline can swallow a prior command's failure; an apply command can succeed while the service's health check is still failing.

Therefore, when testing Infrastructure as Code (IaC), select **direct evidence for each requirement**. Evidence may take the form of assertion results, saved plans, policy reports, resource state from APIs, connectivity test outputs, or post-deployment behavioral metrics. Exit codes remain useful for controlling pipeline flow, but they must be paired with result payloads and explicit acceptance criteria.

In the **DEVOPS_IAC_FUNDAMENTALS** module, IaC declares desired infrastructure state and manages dependencies, state, and configuration drift. Test evidence verifies each layer from configuration through live resources while providing an audit trail so reviewers can decide whether to proceed with deployment or investigate further.

## What Does an Exit Code Tell You?

An exit code (or exit status) is the value a process returns to its caller to indicate execution outcome. By convention on Unix-like shells, `0` represents success and non-zero values represent failures or special states. However, exact meanings are defined by each program.

Example:

```bash
terraform validate
echo $?
```

If `terraform validate` returns `0`, Terraform has confirmed the configuration is valid according to the checks `validate` performs. That result does not prove cloud APIs can provision the resources, the account has enough quota, routes work, or the application can reach its database.

Some commands also use exit codes to signal non-error states. For instance, `terraform plan -detailed-exitcode` follows this contract:

| Exit Code | Meaning |
| ---: | --- |
| `0` | Plan succeeded with no changes to apply |
| `1` | Error creating plan |
| `2` | Plan succeeded and changes are proposed |

Consequently, pipelines must interpret exit codes according to the command's contract. Treating any non-zero value as failure breaks valid plans that propose changes; treating any value other than `1` as pass without inspecting the plan risks allowing unreviewed changes through.

## Why Is a Zero Exit Code Not Enough?

There are many reasons an exit code fails to reflect true infrastructure quality:

- **Command checks only one layer:** `terraform validate` checks configuration, not cloud behavior.
- **No assertions:** tests run to completion without comparing actual outcomes against expected conditions.
- **Masked failures:** scripts ignore child exit codes, use `|| true`, `continue-on-error`, or catch exceptions while still returning `0`.
- **Pipeline captures only the last command's exit code:** in shell pipelines, an earlier command fails while the final command succeeds.
- **Checking the wrong target:** tests inspect the wrong workspace, account, region, endpoint, or stale resource.
- **Stale results:** pipelines reuse reports or artifacts from an earlier commit or run.
- **Narrow check scope:** resources provision successfully while DNS, IAM, networking, or the application remain unready.
- **Tests never actually ran:** a step is skipped yet the pipeline marks it successful due to allow-skip settings.

Example script that can mask failures:

```bash
#!/usr/bin/env bash

terraform apply -auto-approve
echo "Apply step finished"
```

Without error handling enabled, if `echo` succeeds, the script's final exit code can be `0` even if `terraform apply` failed. A safer pattern is:

```bash
#!/usr/bin/env bash
set -euo pipefail

terraform apply -auto-approve
echo "Terraform apply completed"
```

`set -e` halts the script when certain standalone commands fail; `pipefail` ensures a pipeline returns an error if any command in the pipe fails; `-u` catches unset variables. These are helpful safeguards, yet they do not replace assertions and behavioral checks. Bash also has special contexts for `set -e` such as `if` conditions, `&&`, `||`, and command substitutions; complex scripts still require explicit exit code checks.

## What Is Test Evidence?

**Test evidence** is verifiable data demonstrating that a requirement or acceptance criterion was checked in a specific context.

Examples:

- A `terraform validate` report proving configuration passed schema and structural checks.
- A unit test report showing assertions on module inputs, outputs, or logic passed.
- A saved plan and policy result showing proposed actions violate no rules.
- An API response or platform query confirming real resource IDs, attributes, and status.
- A connectivity check confirming the workload reaches the database via the expected endpoint.
- A smoke test confirming a core business request succeeds.
- Post-deployment metrics and logs showing errors, latency, and availability within defined thresholds.

Evidence must tie directly to the requirement. For example, if the requirement is "database must not allow public access," a log line saying `terraform apply succeeded` is not direct evidence. You must inspect the database's network/public-access attributes from the plan or API, and where appropriate verify that connections from untrusted networks are denied.

## Building a Chain from Requirements to Evidence

Before picking test tools, state clearly what must be proven. A simple chain consists of:

1. **Requirement:** the condition the infrastructure or application must satisfy.
2. **Acceptance criterion:** measurable or observable value/behavior proving compliance.
3. **Verification method:** command, assertion, API query, or probe to execute.
4. **Evidence:** report, output, artifact, or observation retained.
5. **Decision:** pass, fail, inconclusive, or skipped per defined rules.

Examples:

| Requirement | Acceptance Criterion | Check | Evidence |
| --- | --- | --- | --- |
| Storage must be encrypted | Encryption enabled using an approved key | Read plan JSON and query storage attributes post-apply | Policy report and sanitized API response |
| Database not public | Public access disabled with no unauthorized public network path | Policy check, API inspection, and network test | Assertion report, DB attributes, and negative connection result |
| Workload reads required bucket | Workload identity reads test object in target bucket | Execute request from workload or equivalent identity | Object read output, verified principal, and resource |
| Workload cannot read out-of-scope bucket | Requests to unauthorized bucket are denied | Negative access test | Service error/decision code and test identity |
| API serves after deployment | Health endpoint and smoke request pass criteria | Send request through DNS/Load Balancer | HTTP status, response assertions, and timestamp |
| Change does not delete database | Plan contains no database destroy/replacement | Analyze saved plan | Plan artifact and policy decision |

Criteria must be concrete enough for two people to evaluate the same outcome identically. "Database works well" is too vague; "TLS connection from application subnet succeeds within a 5-second timeout and a health-table query returns expected rows" is testable.

## Selecting Evidence by Test Layer

### 1. Static Checks: Evidence of Configuration Validity

Commands such as `terraform fmt -check`, `terraform validate`, TFLint, and configuration scanners show which static rules the code satisfies.

Evidence should include:

- Command name and tool version.
- Repository revision or commit SHA.
- Modules/directories checked.
- Per-rule or per-test-case outcomes, not only total pass counts.
- Warnings, exemptions, and waiver justifications.

For example, a passing `terraform validate` does not prove a module accepts valid inputs across all combinations. Add test cases for boundary values and invalid inputs to prove validation logic works as intended.

### 2. Unit / Module Tests: Evidence from Assertions

Unit tests must assert concrete results. Example with Terraform test:

```hcl
run "production_requires_flow_logs" {
  command = plan

  variables {
    environment      = "production"
    enable_flow_logs = true
  }

  assert {
    condition     = output.flow_logs_enabled == true
    error_message = "Production must enable VPC flow logs."
  }
}
```

Assertions prove outputs hold expected values in the test context. If tests use a mock provider, evidence applies only to simulated logic/configuration; it does not prove real cloud APIs enabled flow logs.

Test reports should list `run` block names, assertions, results, Terraform version, and which providers were mocked. A summary like "10 tests passed" without test names or details fails to show reviewers which requirements were verified.

### 3. Plan / Policy Tests: Evidence of Proposed Changes

A saved plan is evidence of what Terraform intends to do against state and configuration at creation time. Export JSON to inspect actions and attributes:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

A policy engine can produce reports containing:

- Executed rules and policy bundle version.
- Inspected resource addresses.
- Attribute values or actions triggering violations.
- Pass/fail decisions and approved exceptions.
- Hash or identifier of the inspected plan.

A plan is evidence of proposed changes, not proof that post-apply resources actually possess those attributes. Query the platform or test behavior post-apply whenever live-state confirmation is required.

### 4. Integration Tests: Evidence from the Real Platform

Integration tests should confirm resources were created in the right account/project/region with expected attributes.

For example, using AWS CLI, query bucket encryption settings after deployment:

```bash
aws s3api get-bucket-encryption \
  --bucket "$BUCKET_NAME" \
  --query 'ServerSideEncryptionConfiguration.Rules[*].ApplyServerSideEncryptionByDefault.SSEAlgorithm' \
  --output text
```

Compare the output against expected values, such as policy-approved encryption algorithms. Simply getting exit code `0` is insufficient if the script never validates output content—the API may return a valid configuration that violates policy.

Good tests check:

- Resource IDs and target scope match the deployment.
- Security and critical configuration attributes match expected values.
- Cross-resource relationships work, such as subnets belonging to the expected VPC.
- Real connectivity from the right network path and identity.
- Cleanup or final state is handled per plan.

### 5. End-to-End Tests: Evidence of Service Behavior

When the goal is a working application, test from the client or workload perspective. Example:

```bash
curl --fail --silent --show-error \
  --connect-timeout 3 \
  --max-time 10 \
  https://api.example.com/health
```

This command exits non-zero on connection or HTTP errors thanks to `--fail`. However, if the endpoint returns `200` with a JSON body saying the database is disconnected, the exit code can still be `0`. Tests must inspect response bodies or invoke a functional endpoint with explicit assertions.

Example checking response body in Python:

```python
import json
import urllib.request

with urllib.request.urlopen("https://api.example.com/health", timeout=10) as response:
    payload = json.load(response)

assert payload["status"] == "healthy"
assert payload["dependencies"]["database"] == "ready"
```

This is a minimal example. In CI, handle TLS, authentication, timeouts, bounded retries, and contextual error messages. Never log tokens or sensitive data in reports.

### 6. Operational Checks: Evidence Over Time

A single passing smoke test does not prove a service stays stable over hours or under load. For operational requirements, collect evidence across a defined observation window and thresholds:

- Availability over the observation window.
- Error rates and request success ratios.
- p95/p99 latency against service targets.
- CPU, memory, storage, and network utilization.
- Restart counts, failed health checks, or anomalous events.
- Backup completion and restore test outcomes.
- Detected drift or out-of-band modifications.

A chart without a time range, data source, or acceptance threshold is insufficient. Reports should state the metric, measurement window, source, pass condition, and any data gaps.

## Binding Evidence to the Right Run

A report is useful only if you know which run produced it. For IaC, record contextual metadata:

| Metadata | Why It Matters |
| --- | --- |
| Commit SHA or source revision | Identifies the exact code tested |
| Run ID and timestamp | Distinguishes runs and assesses freshness |
| Module and working directory | Identifies configuration scope |
| Terraform and provider versions | Explains version-specific behavior differences |
| Workspace / backend / state identity | Confirms target environment and state |
| Account / project / subscription and region | Prevents checking the wrong target scope |
| Non-sensitive input set or environment variables | Reproduces test conditions |
| Test suite and policy version | Identifies which rules executed |
| Resource IDs and operation IDs | Links evidence to real resources |
| Execution actor / identity | Traces permissions and accountability |

Never embed secret values in metadata. When proving a specific secret version was used, log only version identifiers or policy-approved safe references, never secret values.

## Distinguishing Pass, Fail, Inconclusive, and Skipped

Do not force every outcome into binary pass/fail. In real operations, tests sometimes cannot reach a conclusion.

| Status | Meaning | How to Handle |
| --- | --- | --- |
| PASS | Evidence satisfies acceptance criteria | Allow advancing if other gates also pass |
| FAIL | Evidence shows criteria were not met | Block release, investigate, and fix root cause |
| INCONCLUSIVE | Insufficient data or check could not determine outcome | Never treat as pass; re-run or gather additional evidence |
| SKIPPED | Test did not execute due to pipeline config or conditions | State reason, owner, and replacement check if mandatory |
| WAIVED | Authorized exemption granted | Record reason, scope, approver, and expiration date |

For instance, a cloud API timeout while querying encryption does not prove a bucket is unencrypted—nor does it prove it is encrypted; the result is inconclusive. If a security check is mandatory, the pipeline must not mark it pass just because the error came from the network. Apply bounded retries or require a compensating check.

A test skipped due to missing credentials is also not a pass. If credentials are mandatory for the pipeline, report fail or inconclusive per policy. Issue waivers only through an explicit exception process with authorized approvers.

## Designing Meaningful Assertions

Assertions must verify attributes or behaviors tied directly to requirements. Avoid weak assertions such as:

- "Command did not crash."
- "Output is non-empty."
- "Resource ID exists."
- "HTTP status is 200" without checking body or dependencies.
- "Passed test count is greater than 0."

For example, if a requirement states a subnet must belong to a designated production VPC, assert that the subnet's `vpc_id` equals the expected VPC ID rather than merely confirming the subnet has an ID.

For non-public database requirements, assert public accessibility flags and related network settings; for application-only connectivity, add positive tests from valid workloads and negative tests from unauthorized sources.

### Positive and Negative Checks

A positive check confirms authorized actions succeed. A negative check confirms unauthorized actions are denied.

IAM example:

| Check Type | Action | Expected Result |
| --- | --- | --- |
| Positive | Workload reads object from authorized bucket | Succeeds |
| Negative | Same workload reads object from out-of-scope bucket | Denied |
| Positive | Pipeline reads state backend for assigned environment | Succeeds |
| Negative | Development pipeline writes to production state | Denied |

Negative tests are especially valuable for security because overly permissive policies still let happy paths pass. Evidence should record the exact principal, resource, and action tested.

## Handling Pipelines and Exit Codes Properly

Pipelines must preserve both exit codes and report contents. Key practices:

- Enable strict shell error handling and check exit codes on critical commands.
- For piped commands such as `terraform plan | tee plan.log`, enable `set -o pipefail` in Bash so you do not capture only `tee`'s exit code.
- Avoid `|| true` on mandatory checks; if certain errors are acceptable, define explicit rules and waiver states.
- Never apply `continue-on-error` to mandatory security or approval gates without a compensating gate.
- Save structured reports such as JUnit XML, JSON, or SARIF when supported by tooling.
- Verify reports correspond to the current run ID and commit.
- Enforce timeouts so hung tests are not mistaken for normal execution indefinitely.

Bash example preserving errors while capturing logs:

```bash
#!/usr/bin/env bash
set -euo pipefail

terraform plan -detailed-exitcode -out=tfplan 2>&1 | tee plan.log
```

The command above still requires handling exit code `2` from `terraform plan -detailed-exitcode`, since `2` indicates a plan with changes rather than an error. Wrap it to distinguish the three outcomes and permit apply only after plans with changes pass review. Never convert every `2` into a blind pass without running policies and approvals.

Conceptual handling logic:

```text
Run terraform plan -detailed-exitcode and save plan
If exit code = 0:
    Confirm no-change; record plan evidence
If exit code = 2:
    Analyze plan, run policies, require review/approval
If exit code = 1 or other:
    Mark error and halt
```

Proper exit code handling prevents pipelines from misreading states. Nonetheless, release decisions still rely on plan artifacts, policy reports, and appropriate approvals.

## Protecting and Retaining Evidence

Plans, state, logs, JSON reports, and test outputs can contain sensitive data such as variable values, internal endpoints, resource metadata, or secrets leaked through outputs. Apply safeguards:

- Store artifacts in authenticated systems with role-based access control.
- Encrypt in transit and at rest per organizational requirements.
- Mask or scrub tokens, passwords, private keys, and personal data.
- Never publish `.tfstate`, saved plans, or JSON plans in public repositories.
- Limit retention periods according to audit needs and data policies.
- Ensure artifacts link cleanly to run ID, commit, and approvals.
- Audit who downloads, views, or approves artifacts when compliance requires it.
- Never alter test reports post-run to turn failures into passes; when creating summaries, retain links to raw results.

To verify artifact integrity, store checksums or digests alongside run metadata. Checksums detect content tampering; combine them with runner identity, provenance, and access controls to guarantee trusted origin.

## Evidence Selection Matrix

| Claim to Prove | Primary Evidence | Supporting Evidence | Insufficient Alone |
| --- | --- | --- | --- |
| Configuration valid | Validate/lint report | Tool/provider versions, commit | Overall pipeline exit code |
| No unintended destructive changes | Saved plan and policy report | Owner review, plan JSON | Passing `terraform validate` |
| Resources provisioned accurately | API inspection and real attributes | State show, resource IDs | `terraform apply` exit 0 |
| Permissions properly scoped | Positive/negative access tests | Policy diff, principal/resource/action | IAM policy created cleanly |
| Service ready | Health/smoke tests and response assertions | Metrics, logs, traces | Single HTTP 200 or process running |
| Service stable | Metrics over observation window vs. SLO thresholds | Synthetic tests, incident/log review | One passing smoke test |
| No critical drift | Scheduled plan/drift reports | API inspection, owner sign-off | Unchanged local state |
| Recoverable | Restore test and measured recovery time | Backup job report, runbook | Backup job reports success |

Choose the most direct evidence available. Supporting evidence boosts confidence, yet piling up unrelated reports does not prove a system is secure.

## Organizing Evidence Gates in CI/CD

A pipeline can require distinct evidence before advancing across stages:

```mermaid
flowchart TD
    A[Pull request and commit SHA] --> B[Static checks]
    B --> C[Unit/module test report]
    C --> D[Saved plan]
    D --> E[Policy report]
    E --> F{Evidence sufficient and passing?}
    F -- No --> G[Fail or inconclusive; block next step]
    F -- Yes --> H[Review and approval]
    H --> I[Apply exact saved plan]
    I --> J[API/resource verification]
    J --> K[Integration and smoke tests]
    K --> L{Behavior meets criteria?}
    L -- No --> M[Investigate, rollback, or recover]
    L -- Yes --> N[Monitor metrics and drift]
    N --> O[Archive evidence bundle and close release]
```

An evidence bundle can include:

1. Run metadata: commit, run ID, tool versions, environment, and state identity.
2. Static, lint, and security reports.
3. Unit and module test reports.
4. Saved plan and policy outcomes.
5. Approval record tied to the plan digest.
6. Apply outcomes and resource identifiers.
7. API inspection, integration test, and smoke test reports.
8. Monitoring snapshot or link to dashboard over the observation window.
9. Cleanup or rollback outcomes if applicable.

Not every pipeline must store every artifact forever. Tune retention to risk, audit needs, and data policies. What matters is that reviewers can trace any release decision back to raw evidence.

## Example: Verifying a Database After Terraform Apply

Suppose Terraform provisions a production database with requirements: non-public, encryption enabled, accessible only from application subnets, and passing health checks.

Having `terraform apply` return `0` is insufficient. Break evidence down as:

| Requirement | Verification | Evidence |
| --- | --- | --- |
| Non-public | Read public accessibility attribute from API | API response asserting `false` |
| Encryption enabled | Inspect storage encryption and key reference | Sanitized API response and policy outcome |
| Only app subnets connect | Inspect security group/network path and test from workload | Policy inspection, positive connection test |
| External networks blocked | Attempt connection from out-of-scope source | Negative test confirming denial |
| Database ready | Poll status and run health query | Resource status, query output, and timestamp |
| App uses database | Call business API reading test data | Response assertion and correlation ID logs |

If API inspection passes while workload connectivity fails, the overall requirement is not satisfied. Status is fail or inconclusive depending on cause; investigate DNS, routes, firewalls, IAM, secrets, and readiness. Evidence must clearly show which layer passed and which failed.

## Pre-Release Evidence Evaluation Checklist

- [ ] Every critical requirement has concrete acceptance criteria.
- [ ] Every criterion maps to a verification step and corresponding evidence.
- [ ] Tests actually ran; none were silently skipped or masked.
- [ ] Exit codes are interpreted strictly per each command's contract.
- [ ] Assertions verify values/behaviors rather than mere process exit.
- [ ] Evidence binds to the right commit, run ID, environment, workspace, and state.
- [ ] Reviewed plan matches the exact saved plan applied.
- [ ] Real resources are verified when requirements involve cloud APIs or live state.
- [ ] Behavioral and negative tests cover applicable security requirements.
- [ ] Inconclusive or skipped outcomes are never treated as pass.
- [ ] Artifacts and reports are protected without leaking secrets.
- [ ] Exceptions and residual risks have accountable owners.

## Common Mistakes

- **Equating exit code `0` with a healthy system.** Exit codes reflect only a process's own completion contract.
- **Lacking concrete assertions.** Tests can pass without checking the actual condition to be proven.
- **Storing only summaries.** A line saying "all checks passed" omits which tests ran and which requirements were verified.
- **Swallowing errors in scripts or pipelines.** `|| true`, `continue-on-error`, or missing `pipefail` masks failures.
- **Using stale evidence.** Reports from another commit or run do not prove current code was tested.
- **Confusing plans with live state.** Plans describe proposed changes; API inspection and behavioral tests verify post-apply state.
- **Treating inconclusive as pass.** Missing data is not proof of compliance.
- **Testing only positive paths.** Overly broad permissions stay hidden without negative tests.
- **Storing artifacts insecurely.** Plans, state, and reports can expose sensitive data.
- **Ignoring report origin and integrity.** Artifacts can be swapped or misattributed across runs.

## Self-Check Exercise

An IaC pipeline reports green with exit code `0`. Logs show `terraform apply` completed, yet the database connectivity check was skipped due to missing credentials. The reviewer must decide whether to approve the release.

Answer the following:

1. What does exit code `0` prove, and what does it fail to prove?
2. Is the connectivity check status pass, fail, inconclusive, or skipped?
3. What evidence must be gathered to confirm the database is ready and reachable by the workload?
4. If credentials cannot be supplied in the current pipeline, what alternative check could verify the exact same requirement?
5. Which commit, environment, and run ID must the supplemental report bind to?
6. Who is authorized to grant an exemption if the connectivity check is a mandatory gate?

Hint: exit code `0` proves only that executed processes reported success per their contracts. A skipped connectivity check is not a pass. Run checks from an identity and network path equivalent to the workload, verify database status via API, and execute a health query or smoke test. Without sufficient permissions, the outcome is inconclusive or requires an explicitly approved waiver; do not automatically permit release.

When evaluating an IaC pipeline, ask **which evidence proves each requirement is satisfied**, rather than merely asking what exit code the final command returned. Exit codes drive execution control; assertions, plans, policy reports, API inspections, and behavioral tests reveal whether the system truly meets its goals. Pairing clearly attributed, environment-specific, and protected evidence makes release decisions auditable, explainable, and traceable.
