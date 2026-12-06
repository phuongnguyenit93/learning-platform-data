# Retaining Execution Evidence for Traceability and Investigation

An Infrastructure as Code (IaC) run can create, update, replace, or delete many resources. When a deployment succeeds, the team needs to know precisely which code was applied, who triggered and approved it, which tools were used, what the plan changed, and how infrastructure responded. When a deployment fails or causes an incident, this information helps reconstruct events, determine impact scope, and find root causes.

**Execution evidence** is the collection of verifiable records and artifacts about an IaC run. It can include pipeline metadata, source code and tool versions, plans, apply results, secret-redacted logs, approvals, platform audit events, and post-deployment verification results.

Retaining good evidence is more than keeping a single log file. Evidence pieces must link together via run identifier, commit, environment, and timestamp; have clear provenance; be protected from unauthorized tampering; and be retained for appropriate durations. At the same time, evidence can contain sensitive information, so collection must accompany data classification and access controls.

## 1. Why Retain Execution Evidence?

Execution evidence supports multiple activities across the infrastructure lifecycle:

- **Change traceability:** identify the commit, actor, pipeline, environment, and affected resources.
- **Incident investigation:** reconstruct steps before, during, and after apply; correlate tool errors with API responses and platform audit logs.
- **Auditing:** prove changes passed review, approval, and execution via authorized identities.
- **Impact analysis:** inspect planned vs. actual outcomes to see which resources were created, updated, replaced, or deleted.
- **Recovery and reconciliation:** identify state, configuration versions, and infrastructure status associated with the incident timestamp.
- **Process improvement:** spot frequently failing steps, wait times, permission errors, and changes requiring added controls.

For example, after an apply run, a production application cannot connect to the database. A bare "pipeline failed" message is insufficient to investigate. The team needs to know which commit the pipeline used, whether the plan altered security groups or subnets, which operations completed before failure, which request IDs APIs returned, and what changes audit logs recorded.

## 2. Essential Components of an Evidence Package

Not every run needs to retain all data at the same level of detail. However, a useful evidence package typically contains these groups:

| Group | Information to Retain | Question Answered |
|---|---|---|
| Run identity | Run ID, pipeline/job ID, start and end timestamps | Which run is this? |
| Code source | Repository, commit SHA, branch/tag, pull request | Which code ran? |
| Deployment context | Environment, root module, workspace, backend/state key with sensitive details masked | Where did the run target? |
| Tools and dependencies | CLI, provider, module versions, lockfile, or runner image | Which execution environment produced the output? |
| Plan | Plan artifact, change summary, checksum | What did the tool intend to do? |
| Review and approval | Reviewers, approvers, timestamps, and decision references | Who authorized it? |
| Apply | Actor, timestamps, outcome, exit code, and errors | What was executed? |
| Platform evidence | Audit events, request IDs, operation IDs, resources, and timestamps | What did APIs or services record? |
| Post-deployment verification | Health checks, policy/test results, metrics, or smoke tests | Did the outcome meet requirements? |

Metadata should be recorded in structured form so machines can filter and correlate it. Free-text logs remain useful for diagnostics, yet struggle to replace a manifest with stable identifying fields.

## 3. Linking Evidence to the Exact Code Version and Environment

An execution record must specify the exact inputs that produced the outcome. Key fields include:

- Full commit SHA instead of only branch name, since branches can move.
- Related pull request or change request.
- Module and provider versions; for Terraform, retain `.terraform.lock.hcl` alongside source code.
- Terraform CLI version and runner/container image environment.
- Environment name, account/subscription/project, region, and workspace or root module.
- Backend and state key at the necessary identification level, without putting credentials or state contents into the manifest.
- Non-sensitive input variables or references to managed configuration versions.

Avoid recording only `branch=main` or `environment=prod`. Reproducing a run requires knowing the exact commit SHA and exact infrastructure scope. Configuration sources that can override one another—such as variable files, environment variables, or pipeline parameters—should also be recorded without capturing secret values.

## 4. Retaining Plans and Review Evidence

Plans show what the tool intended to change at planning time. With Terraform, binary plans can be saved with `-out`:

```bash
terraform plan -out=change.tfplan
terraform show -no-color change.tfplan > plan-summary.txt
```

The `change.tfplan` file can contain sensitive data and detailed infrastructure information. Output from `terraform show` can also expose certain values depending on configuration. Therefore, be sure to:

- Store plans in a private, encrypted artifact store with restricted download permissions.
- Bind the plan to commit SHA, run ID, environment, and state from which it was generated.
- Compute checksums to detect file tampering during handoff between jobs.
- Limit retention duration and delete artifacts once no longer needed.
- Mask or strip sensitive data in summaries displayed to reviewers.
- Never attach plans to public pull requests or unprotected communication channels.

If a pipeline generates a plan in one job and applies in another, the apply job must retrieve the exact reviewed artifact and verify checksum and context before applying. Never silently regenerate a plan after approval and treat it as the same change. If a plan becomes invalid because state or configuration changed, generate a new plan and review again.

Review evidence should capture approvers, timestamps, reviewed scope, pull request or change ticket links, and decisions. A green job indicator alone does not prove an authorized person approved the change.

## 5. Retaining Apply Results and Tool Logs

Apply results should record at least:

- Run ID and job ID corresponding to the plan.
- Commit, environment, and state scope.
- Actor or workload identity that executed apply.
- Start time, end time, and duration.
- Final status: succeeded, failed, canceled, or timed out.
- Exit code, error type, and secret-redacted messages.
- Counts or lists of resources created, updated, replaced, and destroyed if provided by the tool.
- Outputs needed for verification, after evaluating sensitivity.

Logs must preserve enough context to understand the event sequence without capturing every piece of data the tool can access. Avoid keeping high-verbosity debug logging enabled long-term in production without proper filtering and protection. Debug logs can contain requests, responses, headers, environment variables, or authentication details.

If a job is canceled or loses connectivity, record that the outcome may be ambiguous. A timed-out pipeline does not mean APIs failed to execute operations; the platform may have completed part or all of the request. In that case, platform audit logs and live resource states are essential additional evidence sources to inspect.

## 6. Correlating Pipeline Logs with Platform Audit Logs

Pipeline logs show which commands the tool ran and what responses it received. Cloud or target service audit logs show which identity called APIs, which operations were accepted, and which resources were affected. Both sources complement each other.

Whenever possible, collect or store references to:

- Actor, role, or workload identity.
- API action or operation name.
- Resource ID and resource type.
- Platform-issued request ID, correlation ID, or operation ID.
- Event timestamp in UTC.
- Outcome, error code, and denial reason.
- Account, subscription, project, or region.

Not every provider surfaces request IDs in Terraform output. When direct links are missing, use the combination of actor, timestamp, resource ID, and operation to correlate. Clock synchronization across runners and logging systems is vital to reconstruct accurate event ordering.

Audit logs should also be shipped to centralized storage with separate permissions and tamper protection. If logs reside only in the same account or runner and can be deleted by the deployment identity itself, investigative value drops if that account is compromised.

## 7. Retaining Post-Deployment Test and Verification Results

Plan/apply succeeding only tells you the tool completed the operations it manages. It does not prove the application functions properly or operational criteria are satisfied.

Therefore, the evidence package should contain appropriate verification results:

- `terraform fmt -check`, `terraform validate`, and module tests.
- Policy as code or security scanning results.
- Network connectivity, DNS, and access permission checks.
- Application smoke tests or health checks.
- Integration test results once resources are ready.
- Key post-release metrics or alerts.
- Backup, replication, or recovery configuration verification results when changes are relevant.

Each result should clearly record code version, environment, timestamp, and status. If a check step was skipped, record that explicitly rather than letting readers infer all checks ran.

## 8. Integrity and Provenance of Evidence

Evidence is only valuable when readers can trust it belongs to the stated run and has not been altered out-of-band.

Key practices:

1. Use unique identifiers for runs, plans, and artifacts.
2. Compute checksums such as SHA-256 for plans or artifacts needing integrity verification.
3. Store artifacts in private repositories with access controls, encryption, and audit logging.
4. Restrict edit or delete permissions after release; use retention locks or immutable storage where audit requirements demand.
5. Link artifacts to commit SHA, workflow run, and approval decision.
6. Record tool and dependency versions so how the outcome was produced can be explained.
7. Protect clocks and synchronize time so event sequences can be reconciled.

A checksum proves the current file matches the recorded checksum, but does not by itself prove who generated the checksum or that the original file was valid. Protect both manifests and checksum storage—for example, store them alongside artifacts in a system with access control and an audit trail.

For high audit requirements, manifests or artifacts can be signed by a workload identity and signatures stored with metadata. Signing requires a trust chain, key management, and verification procedures; merely adding a plain text `signature` field creates no authenticity.

## 9. Protecting Secrets and Sensitive Data in Evidence

Plans, state, logs, and outputs can contain sensitive data. Do not choose to retain everything indefinitely solely for potential investigations.

Before storing, classify data:

- **Internal public data:** commit SHA, run ID, tool versions, environment name.
- **Restricted operational data:** resource IDs, network names, internal addresses, plan summaries, request IDs.
- **Sensitive data:** passwords, tokens, private keys, secret values, and state or plans containing secrets.
- **Specially protected data:** user data, personally identifiable information, or regulated data if appearing in logs.

Apply controls:

- Mask secrets before logging or displaying plans.
- Do not store full state inside pipeline artifacts when a backend/version reference suffices.
- Restrict download permissions on plans and detailed logs.
- Encrypt artifacts at rest and in transit.
- Set retention periods aligned with operational utility and audit mandates.
- Log access and monitor unusual downloads.
- Securely delete or expire artifacts per policy when no longer needed.

Avoid passing credentials on the command line where they can appear in process lists or runner logs. Also avoid putting secrets into manifests, artifact names, or visible labels. Use secret managers and short-lived identities to minimize secrets traversing pipelines.

## 10. Structured Evidence Manifest

A manifest brings key information together and establishes links across artifacts. The YAML example below illustrates structure; IDs, paths, and checksums are placeholder values:

```yaml
evidence_schema: "1.0"
run:
  id: "iac-prod-2026-12-02-0042"
  pipeline: "infrastructure-deploy"
  started_at: "2026-12-02T08:15:00Z"
  finished_at: "2026-12-02T08:18:42Z"
  result: "succeeded"
source:
  repository: "platform/infrastructure"
  commit: "0123456789abcdef0123456789abcdef01234567"
  pull_request: "482"
target:
  environment: "production"
  account: "production-account"
  root_module: "environments/production"
  state_reference: "production/application"
toolchain:
  terraform_version: "1.x"
  runner_image: "iac-runner@sha256:example"
  lockfile_sha256: "example-lockfile-digest"
plan:
  artifact: "restricted://evidence/run-0042/change.tfplan"
  sha256: "example-plan-digest"
approval:
  reviewer: "approved-identity"
  reference: "change-request-482"
apply:
  actor: "production-deploy-role"
  result: "succeeded"
  exit_code: 0
  platform_request_ids:
    - "request-example-01"
verification:
  health_check: "passed"
  policy_check: "passed"
```

This manifest contains no credentials, passwords, state content, or sensitive variable values. In practice, any field that might disclose internal information must also be classified and access-restricted. Do not record placeholder versions like `1.x` in real systems; pipelines must record exact versions.

Manifests should be generated automatically from the pipeline and actual run data, never hand-written after an incident occurs. If a field has no data, explicitly mark `unknown`, `not_collected`, or omit per schema; never fill in speculative values.

## 11. Evidence Collection Workflow in CI/CD

An IaC pipeline can collect evidence across stages:

1. **Start run:** generate run ID and record commit, pull request, actor, and target environment.
2. **Prepare toolchain:** record CLI version, provider lockfile, runner image, and configuration source.
3. **Pre-plan checks:** store format, validate, test, and policy scan results.
4. **Generate plan:** store the plan artifact in a restricted store, compute checksum, and create a secret-redacted summary.
5. **Review:** store approval reference, reviewer, and timestamp.
6. **Apply:** verify plan artifact and checksum, record actor, timestamps, outcome, exit code, and errors.
7. **Collect audit events:** link platform request IDs and resource IDs if available.
8. **Verify:** store health checks, smoke tests, policy checks, and relevant monitoring results.
9. **Finalize manifest:** link artifacts, checksums, metadata, and outcomes.
10. **Store and expire:** transfer evidence to storage with proper retention, access controls, and deletion procedures.

```mermaid
flowchart TD
    A[Commit and change request] --> B[Generate Run ID and metadata]
    B --> C[Check code and toolchain]
    C --> D[Generate plan and checksum]
    D --> E[Review and approval]
    E --> F[Apply exact approved artifact]
    F --> G[Collect logs and audit events]
    G --> H[Health checks and verification]
    H --> I[Generate evidence manifest]
    I --> J[Store in controlled repository with retention]
```

If a stage fails, the pipeline should still retain metadata and results from steps that already ran. For example, if plan fails there is no apply artifact, yet redacted logs, run ID, commit, validation/provider errors, and timestamps must be kept. The manifest must reflect the failed status rather than producing a record that looks complete.

## 12. Using Evidence for Incident Investigation

When an IaC change causes an incident, investigation should follow a correlatable chain:

1. Identify when the incident started and which services are affected.
2. Find IaC runs within that time window by environment and resources.
3. Cross-reference commit, pull request, plan, and approval to establish the intended change.
4. Read apply logs to see how far the tool progressed and what errors occurred.
5. Correlate request ID, actor, and resource ID against platform audit logs.
6. Inspect relevant state versions or snapshots and current resource states.
7. Compare the plan against audit events to spot differences between planned and actual actions.
8. Review health checks, metrics, traces, and application logs to determine impact.
9. Document root cause, impact scope, remediation decision, and supporting evidence.

Do not conclude root cause from only the last log line. An apply run can create several resources successfully before failing on a later step. A timed-out run may also have already sent API requests without receiving final responses. Cross-reference multiple sources and distinguish confirmed facts from unknowns.

During investigation, preserve original evidence intact whenever possible. Create working copies for analysis, log who accesses or extracts artifacts, and avoid modifying original logs. If exposed secrets are discovered inside evidence, handle them per secret-incident procedures and restrict access to that artifact.

## 13. Retention Policies and Evidence Governance

Retention periods must match environment criticality, audit mandates, investigative needs, and cost. No single retention window suits every artifact.

| Evidence Type | Suggested Retention Policy |
|---|---|
| Run manifest and deployment metadata | Retain per organizational traceability and audit windows |
| Binary plan artifacts | Short window, kept only as needed for review, reproduction, or investigation |
| Redacted plan summaries | Can be retained longer if free of sensitive data and serving a clear purpose |
| Apply logs and test results | Retain per operational and audit requirements |
| Platform audit logs | Store in a centralized system with tamper protection |
| State and state backups | Follow dedicated backend/backup policy; do not substitute log retention |
| Artifacts containing secrets or sensitive data | Minimize retention, encrypt, strictly restrict permissions and expiration |

Policies should specify owners, read permissions, download permissions, delete permissions, storage locations, encryption, retention, and legal hold handling if applicable. Deletions should be logged so expiration per policy can be demonstrated.

## 14. Common Mistakes

- **Saving only console logs:** lacks commit, environment, approval, plan, and links to audit events.
- **Saving only pass/fail status:** unknown which resources changed or where the operation stopped.
- **Omitting commit SHA:** branch names are insufficient to identify the exact code that ran.
- **Reusing plans out of context:** plans bind to specific state and planning runs and cannot be arbitrarily applied to other environments.
- **Committing state and plans to public stores:** can expose infrastructure layout and secrets.
- **Enabling debug logs and retaining indefinitely:** logs may contain headers, requests, or sensitive values.
- **Unsynchronized clocks:** hard to determine event ordering across runners, providers, and platforms.
- **Uncontrolled editing or deleting of artifacts:** evidence loses trustworthiness.
- **Skipping verification steps:** apply succeeds while the service may still fail to operate.
- **Writing manifests manually after an incident:** prone to missing or inaccurate data; generate automatically at execution time.

## 15. Principles to Remember

- Every run needs a run ID linked to specific commit, environment, state scope, and toolchain.
- Retain plans, reviews, approvals, apply results, audit events, and verification outcomes as linked parts of the same run.
- Use appropriate checksums or signatures to verify artifact integrity and provenance.
- Correlate pipeline logs with platform audit logs to confirm actual operations.
- Record timestamps in a consistent standard and synchronize clocks across systems.
- Never store credentials, state, or sensitive values in unprotected manifests or logs.
- Store artifacts in repositories with explicit encryption, access control, auditing, and retention.
- Keep evidence from failed runs too; accurately record completed vs. unexecuted steps.
- Verify the application after apply because tool success does not mean the service is ready.
- Use evidence packages to investigate, improve controls, and explain changes—not merely for storage.

Execution evidence turns an IaC run into a traceable event. When source code, plans, approvals, applies, audit events, and verification results are linked, teams can clearly answer what was requested, who approved it, what the tool did, and how live infrastructure responded. Protecting data and preserving evidence integrity keeps those answers trustworthy whenever investigation or auditing is required.
