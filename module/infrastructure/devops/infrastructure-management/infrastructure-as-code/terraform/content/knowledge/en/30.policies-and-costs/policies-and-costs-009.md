# Storing Compliance Evidence and Linking It to Infrastructure Changes

Terraform describes and changes infrastructure as code, yet a controlled deployment must leave behind evidence showing who requested the change, which code was reviewed, what Terraform planned to do, which policies were checked, who approved, how apply ran, and what state the infrastructure reached afterward. Saving only a lone plan or disconnected logs makes it difficult for auditors to prove those artifacts belong to the same change.

Compliance evidence needs context, integrity, and a clear link to the change request. A sound evidence bundle connects the ticket or pull request to the commit, Terraform/provider/module versions, plan artifact, policy results, approvals, apply run, cloud audit events, and post-deployment state. When cost evaluation is needed, the bundle also records pre-change estimates and post-deployment actual cost data over the matching measurement period.

This lesson guides you through designing an evidence chain for Terraform changes, choosing which artifacts to retain, linking them by change ID and run identifiers, protecting sensitive data, verifying integrity, managing retention lifecycles, and handling missing or mismatched evidence.

## 1. Why Retain Evidence for Infrastructure Changes?

An infrastructure change can affect security, availability, data, cost, and compliance obligations. During an incident or audit, teams must be able to answer:

- Who requested the change and why?
- Which environments, cloud accounts, and resources were affected?
- Which source code was reviewed and approved?
- Which Terraform CLI, provider, and module versions were used?
- What actions did the plan propose?
- Which policy gates ran and what were their results?
- Who approved the plan and when?
- Did apply use the exact reviewed plan?
- Which API operations did the cloud platform execute?
- Did post-deployment state and services reach the expected state?
- How did estimated and actual costs change?

Evidence answering these questions helps teams investigate incidents, prove control effectiveness, reproduce decisions, and establish accountability. It also distinguishes an approved change from out-of-band manual edits.

## 2. Distinguishing Configuration, Evidence, and Outcome

Three data groups serve distinct roles:

| Group | Examples | Question Answered |
| --- | --- | --- |
| Desired source | HCL, module sources, variables, provider constraints | How did the team configure infrastructure? |
| Process evidence | Pull request, reviews, policy results, approvals, plan artifacts | How was the change controlled and approved? |
| Actual outcome | Apply output, state version, cloud audit logs, health checks, cost reports | How did the system actually change? |

Do not treat HCL as sole evidence. HCL declares desired state, not proof that it was deployed. Similarly, a new state snapshot does not prove the change was properly reviewed or approved.

## 3. Designing a Traceability Chain from Request to Outcome

Every change should carry a unique identifier, such as a change request ID or pull request ID. That identifier should appear in the metadata of linked systems to tie artifacts together.

A traceability chain may include:

1. Change request describing rationale, scope, risk, and accountable owner.
2. Pull request linked to the change request containing the HCL commit.
3. CI run verifying that exact commit.
4. Plan artifact generated from the specific commit, workspace, and state.
5. Policy engine recording rule sets, results, and exceptions.
6. Authorized reviewer review and approval.
7. Apply run executing the approved plan.
8. Cloud audit logs recording the corresponding API actions.
9. State version and post-deployment checks recording the outcome.
10. Cost reports linked to the corresponding environment and measurement period.

A change request ID is a useful linking key, but is insufficient on its own to authenticate artifacts. Also record commit SHA, CI run ID, plan hash, timestamps, actors, and environment.

## 4. Defining Minimum Metadata for a Change

An evidence manifest should record verifiable, cross-referenceable fields:

| Field | Contents |
| --- | --- |
| `change_id` | Change request or ticket ID |
| `repository` | Repository holding the Terraform configuration |
| `commit_sha` | Exact commit evaluated |
| `pull_request` | Pull request ID/URL and review status |
| `ci_run_id` | Pipeline run identifier |
| `terraform_version` | Terraform CLI version |
| `provider_lock_hash` | Hash of `.terraform.lock.hcl` |
| `module_revisions` | Versions or revisions of modules used |
| `workspace` | Terraform workspace or environment name |
| `backend_reference` | Logical backend/key name, without credentials |
| `plan_hash` | Hash of the saved plan artifact |
| `policy_result` | Policy version and evaluation outcomes |
| `approval` | Actor, timestamp, and approval decision |
| `apply_run_id` | Apply run identifier |
| `state_version` | State version/serial or snapshot ID after change |
| `audit_event_refs` | Cloud audit event IDs or links |
| `cost_report_ref` | Link to estimate/actual cost report if applicable |

Not every project uses the same ticketing, CI, or backend systems. Select fields that can be captured reliably, keep field names consistent, and avoid writing secrets into the manifest.

## 5. Linking Terraform Changes with Pull Requests

Pull requests serve as source-code review checkpoints. Review summaries should cover:

- Rationale for the change and linked change request.
- Environment and resources expected to be impacted.
- Changes to IAM, networking, encryption, secrets, or data.
- Results of `fmt`, `validate`, tests, and scanners.
- Plan summary and link to protected artifacts.
- Risks of downtime, replacement, migration, or cost.
- Rollback or recovery plans when needed.

Commit SHAs must be recorded in pipelines and manifests. If a commit changes after review, the old plan no longer represents the new code. Pipelines must regenerate associated evidence and require fresh review per policy.

Do not rely on branch names as unique identifiers. Branches can be updated or deleted; commit SHAs identify exact contents.

## 6. Recording Terraform, Provider, and Module Versions

To explain a plan or reproduce an environment, record tool and dependency versions:

- Terraform CLI version.
- Provider source addresses and selected versions.
- `.terraform.lock.hcl` for the commit.
- Module Registry versions or Git commit revisions.
- Static analysis/policy tools and rule set versions.
- Runner image or toolchain version if CI uses fixed images.

The provider lock file records selected provider packages and checksums. It does not lock Registry/Git modules. Modules must be pinned via version constraints or source revisions.

Do not store registry tokens or backend credentials in evidence. Recording registry/mirror names and source addresses suffices to identify dependencies, while protecting config files if they contain sensitive internal details.

## 7. Storing Plan Artifacts and Human-Readable Outputs

Terraform can generate saved plans:

```bash
terraform plan -out=tfplan
terraform show -no-color tfplan > plan.txt
terraform show -json tfplan > plan.json
```

These three artifacts serve different purposes:

- `tfplan` is the saved plan usable as input to apply.
- `plan.txt` is a readable rendering for reviewers to inspect.
- `plan.json` is structured data useful for policy engines or analysis tools.

Saved plans and JSON plans can contain sensitive values from variables, resources, data sources, and state. Control read access, encrypt at rest and in transit, limit retention windows, and avoid attaching them to public pull requests.

Plan artifacts must be linked to the matching commit SHA, CI run, workspace, state, and provider lock file. Keeping only a text summary without the original artifact may be insufficient to prove apply executed the exact reviewed plan.

## 8. Hashing Artifacts for Integrity Verification

Hashing detects whether a file was altered after creation. Example on Linux:

```bash
sha256sum tfplan plan.txt plan.json
```

Example on PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath tfplan
```

Record hashes in the manifest or artifact metadata system. When passing artifacts across jobs, recompute hashes and compare against recorded values.

A hash only proves file contents still match the stored digest. If someone with permissions can alter both the file and the manifest/hash, hashing alone does not prove provenance. Protect manifests with restricted write access, signatures, or an audit-logged storage system.

## 9. Recording Policy and Compliance Gate Results

Policy-as-code can evaluate plans before apply. Depending on organizational architecture, policies may verify:

- Whether resources are permitted in this environment.
- Whether security groups open administrative ports to the Internet.
- Whether storage/databases enable encryption.
- Whether resources carry owner, environment, and cost center tags.
- Whether IAM policies grant out-of-scope permissions.
- Whether resources belong to approved regions or accounts.
- Whether changes breach internal cost limits or quotas.

Policy evidence should record:

- Name and version of the policy bundle/rule set.
- Commit or digest of the rule set.
- Plan artifact hash evaluated by the policy.
- Outcome of each rule: pass, fail, warning, or not applicable.
- Approved exceptions, approvers, and expiration dates.
- Execution timestamp and CI job identifier.

Do not save only a summary line saying "policy passed." During audits, teams must identify which rules ran and exactly which plan was evaluated. If the policy engine supports JSON output or signed attestations, prefer storing structured artifacts.

## 10. Distinguishing Warnings from Blocking Conditions

Mechanisms in Terraform do not share the same semantics:

| Mechanism | When Condition Fails | Evidence to Retain |
| --- | --- | --- |
| Variable validation | Reports error and blocks input processing | Validation error and test cases |
| Precondition | Reports error, blocks related operation | Resource address, condition, and error |
| Postcondition | Reports error, can block downstream dependencies | Resource/data source result and error |
| `check` assertion | Emits warning; plan/apply continues | Warning, assertion, and evaluation timestamp |
| CI policy gate | Depends on rule config; can block merge/apply | Rule version, decision, and approval |

Never treat a `check` block warning as a policy gate. If a rule must block deployment, retain evidence from the mechanism that actually enforces the block.

## 11. Recording Approvals Independently of CI Results

CI success does not mean a change is approved. For controlled environments, approvals must record:

- Approver identity and role.
- Approval timestamp.
- Change ID and commit SHA.
- Inspected plan hash or artifact ID.
- Permitted target environment.
- Accompanying conditions/exceptions.
- Validity window if the plan is not applied immediately.

If a plan is regenerated after approval, determine whether the prior approval still applies or fresh review is required. Never use a blanket approval for every plan on a branch.

Separate the change author from the approver when policy mandates separation of duties. CI/CD systems should maintain audit logs of actors and approval states.

## 12. Linking Apply to the Approved Saved Plan

When applying a saved plan:

```bash
terraform apply tfplan
```

The pipeline must prove `tfplan` is the exact artifact accepted by reviewers and policy gates. Verify hash, commit, workspace, and change ID before passing the file into the apply job.

Never silently generate a fresh plan inside the apply job when procedures require applying the exact saved plan. If the saved plan becomes invalid because state changed, stop and generate a new plan; the new plan must go through corresponding review/approval.

After apply, retain the apply run ID, start/end timestamps, actor or workload identity, exit status, relevant outputs, and reference to the plan hash. Do not expose full outputs that might contain secrets in public logs.

## 13. Capturing Events from Cloud Audit Logs

Terraform logs show how the CLI called providers and what responses it received. Cloud audit logs show which API actions the target service received, from which principal, and when.

Example audit sources:

- AWS CloudTrail.
- Azure Activity Log.
- Google Cloud Audit Logs.

Link events using:

- Cloud account/project/subscription.
- Resource ID or resource name.
- Executing principal/role.
- API operation.
- Timestamp and request/event ID.
- Region and API outcome.

A single apply can generate many API events, and one API event does not necessarily map one-to-one with one resource block. Retain relevant event references along with time range and resource scope; do not conclude that missing an event means Terraform made no changes if audit logging was not completely configured.

## 14. Retaining Pre- and Post-Change State Evidence

State is a vital part of infrastructure management history. If the backend supports versioning, record snapshot IDs/versions before and after apply. Some backends or managed Terraform services also provide state version history and write metadata.

Terraform state can contain:

- Passwords, tokens, or secrets from providers.
- Internal endpoints and network addresses.
- Resource and data source attributes.
- Sensitive outputs.
- Account and infrastructure identifiers.

Therefore, never attach raw state to pull requests or public tickets. Store state in an access-controlled backend; in the evidence manifest, typically record only state version ID, workspace, lineage/serial if safely obtainable, and a link to the protected snapshot.

If state must be exported for investigation:

```bash
terraform state pull
```

This command outputs state contents and may display sensitive data. Run it only in appropriately privileged environments; do not save exported state into open artifact folders or CI logs.

## 15. Recording Drift and Out-of-Terraform Changes

A plan may detect discrepancies between HCL, state, and live infrastructure. If an out-of-Terraform change is accepted, evidence should record:

- Resource address and remote ID.
- Modified attributes or deleted resources.
- Detection timestamp.
- Source audit event or incident.
- Decision to revert or accept drift.
- HCL commit reflecting the new desired state.
- Refresh-only plan/apply if used.
- Normal plan confirming configuration convergence afterward.

A refresh-only plan can record actual state back into Terraform state when applied, but does not edit HCL. Therefore, evidence must clearly distinguish syncing state from updating configuration as two separate steps.

## 16. Linking Cost Evidence to Changes

Terraform plans do not natively provide complete cost reports for all providers/resources. If the organization uses cost estimation tools or billing data, store separately:

- Pre-change and post-change cost estimates.
- Tool, version, and pricing data source used.
- Commit SHA and plan hash on which the estimate is based.
- Assumptions for runtime hours, region, usage, and discounts.
- Monthly or period-based cost increase/decrease.
- Reviewer and cost-acceptance decision.

Estimates are not actual invoices. Actual costs depend on usage, runtime duration, traffic, storage, licensing, discounts, taxes, and shared charges. Post-deployment, link the change ID to billing exports or cost allocation reports by matching account, project, subscription, tag, and time period.

Do not compare a monthly estimate against a few days of actual spend without normalizing time windows and assumptions. State currency, measurement period, and allocation methodology clearly.

## 17. Using Tags to Support Cost Allocation and Ownership

Tags or labels link resources to owners, environments, applications, cost centers, and change IDs where supported by the platform. Example:

```hcl
locals {
  common_tags = {
    Application = var.application_name
    Environment = var.environment
    Owner       = var.owner
    CostCenter  = var.cost_center
  }
}

resource "aws_s3_bucket" "application_data" {
  bucket = var.bucket_name
  tags   = local.common_tags
}
```

This example illustrates tags for an AWS resource. Not every resource type supports the same tag set; verify provider schemas and organizational conventions.

Tags assist cost allocation and owner lookup, but do not by themselves prove a change was approved. Tag values can be modified outside Terraform; combine them with cloud audit logs and change history.

## 18. Storing Evidence in a Traceable Structure

An evidence bundle for each change can be organized by identifier:

```text
evidence/
  CHG-1042/
    manifest.json
    source/
      commit.txt
      provider-lock.sha256
    plan/
      tfplan
      plan.txt
      plan.json
    policy/
      decision.json
    approval/
      approval-record.json
    apply/
      apply-summary.json
    audit/
      cloud-event-references.json
    state/
      state-version-reference.json
    cost/
      estimate-summary.json
      actual-cost-reference.json
```

This is an illustrative logical structure, not a requirement to store all files in a Git repository. Sensitive artifacts like `tfplan`, `plan.json`, and state references should live in an artifact store or secure storage system with appropriate access controls, encryption, and retention.

Manifests should hold paths or artifact IDs rather than duplicating sensitive data into a combined file.

## 19. Example Manifest Linking Artifacts

A manifest may look like:

```json
{
  "change_id": "CHG-1042",
  "repository": "platform/infrastructure",
  "commit_sha": "0123456789abcdef0123456789abcdef01234567",
  "pull_request": "PR-218",
  "ci_run_id": "run-8841",
  "terraform_version": "1.8.5",
  "workspace": "production",
  "provider_lock_hash": "sha256:...",
  "plan_artifact": {
    "id": "artifact-771",
    "sha256": "..."
  },
  "policy": {
    "bundle_version": "2026.11",
    "decision": "pass",
    "result_artifact": "policy-result-771"
  },
  "approval": {
    "actor": "release-approver",
    "decision": "approved",
    "record": "approval-218"
  },
  "apply_run_id": "apply-8842",
  "state_version": "state-version-550",
  "audit_event_refs": [
    "cloud-event-abc123"
  ],
  "cost_report_ref": "cost-estimate-771"
}
```

Values in the example are dummy data. In real systems, never write tokens, passwords, access keys, state contents, or sensitive values into manifests. If a field has no data, use an explicit status like `not_applicable`, `pending`, or omit the field per agreed schema; never invent fake IDs.

## 20. Protecting Authenticity and Integrity of Evidence

An evidence bundle is valuable when others can verify where it came from and whether contents were altered. You can combine:

- SHA-256 hashes for artifacts.
- Signatures or attestations from CI identities.
- Restricted write permissions and role-based read access.
- Artifact store audit logs.
- Object versioning or immutable/WORM retention if required for audits.
- Time-synchronized timestamps from CI/cloud systems.
- Unambiguous links between commits and run IDs.

Hashes do not prove who created a file; signatures must be verified against trusted identities/keys. Immutable storage reduces modification/deletion risk after writing, but requires proper retention and administrative permissions.

## 21. Managing Evidence Retention and Lifecycles

Not every artifact needs to be kept for the same duration. Set retention based on legal, contractual, security, and investigative needs.

Example classification:

| Evidence Type | Retention Consideration |
| --- | --- |
| Pull requests, approvals, and change records | Match change-record retention period |
| Sensitive plan artifacts | Shortest duration needed after apply/review completes |
| Policy decisions and attestations | Match audit/compliance requirements |
| Cloud audit event references | Match source audit system retention |
| State snapshots/versions | Match backup and recovery policies |
| Cost estimates and billing reports | Match reconciliation cycles and financial policy |

When retention expires, delete artifacts per approved procedures and keep deletion audit records if required. Never arbitrarily delete state versions or audit logs needed for recovery and audits.

## 22. Protecting Secrets and Sensitive Data

Plans, state, logs, and test outputs can contain secrets even when HCL marks values as sensitive. Before storing evidence:

- Classify artifacts by sensitivity level.
- Encrypt in transit and at rest.
- Restrict access by role and purpose.
- Never attach raw state or plan JSON to public issues.
- Mask credentials in logs and error messages.
- Never place tokens in manifests, URLs, or command lines.
- Record artifact IDs and hashes instead of copying sensitive payloads.
- Maintain an incident procedure if a secret accidentally appears in evidence.

Masking a value in a UI does not remove the secret from the underlying file. If an exposed credential is discovered, treat it as a secret incident: revoke/rotate the credential and audit where the artifact was accessed.

## 23. Handling Missing or Mismatched Evidence

Signs that an evidence bundle is incomplete include:

- Commit SHA in the manifest differs from the reviewed commit.
- Plan hash does not match the artifact passed to apply.
- Policy result references a different plan.
- Approval was recorded before the final plan was generated.
- Apply run lacks a link to the change ID.
- Cloud audit logs show events outside plan scope.
- State version does not correspond to the apply run.
- Cost report uses a different measurement period or environment.

When a mismatch is detected:

1. Pause downstream deployment steps if the change is not yet complete.
2. Identify which artifact is the authoritative source.
3. Verify commit, plan hash, run ID, and actor.
4. Re-collect evidence from source systems rather than fabricating missing data.
5. Document gaps and remediation decisions clearly.
6. Require fresh review/approval if the plan or contents changed.

Never edit a manifest to make two artifacts appear to match without verifying provenance. Recording mismatches is itself part of the audit trail.

## 24. End-to-End Workflow for an Infrastructure Change

A workflow can be organized as follows:

1. Open a change request and identify owner, goal, environment, and risks.
2. Create a pull request and link the change ID.
3. Review HCL, module/provider versions, and `.terraform.lock.hcl`.
4. Run `fmt`, `validate`, tests, and pre-plan static/policy checks.
5. Generate the plan artifact tied to commit SHA, workspace, and CI run ID.
6. Compute hashes, store artifacts securely, and run policies against that exact plan.
7. Collect policy results, cost estimates, and authorized reviews.
8. Record approval referencing the specific plan hash and environment.
9. Apply the approved saved plan.
10. Store apply run, results, and state version reference.
11. Link cloud audit events, post-deployment checks, and cost reports.
12. Finalize the manifest, verify integrity, and enforce retention.

If a plan changes or becomes invalid before apply, return to plan generation and review. Never reuse prior approvals by default.

## 25. Evidence Bundle Review Checklist

- [ ] Clear change ID and owner exist.
- [ ] Manifest links repository, commit SHA, and pull request.
- [ ] Terraform CLI version and provider lock file hash are recorded.
- [ ] Module source/version or revision is recorded.
- [ ] Plan artifact and hash match the reviewed plan.
- [ ] Policy results include rule set version and plan reference.
- [ ] Approval includes actor, timestamp, environment, and plan reference.
- [ ] Apply run used the exact approved saved plan.
- [ ] Cloud audit events correlate by resource, actor, and timestamp.
- [ ] State version/snapshot reference is safely recorded.
- [ ] Drift and exceptions are explained.
- [ ] Cost estimates are distinguished from actual costs with clear measurement periods.
- [ ] Sensitive artifacts are encrypted with restricted access.
- [ ] Hashes/signatures or attestations are verified.
- [ ] Retention aligns with audit and recovery requirements.

## 26. Self-Check Questions

1. Why is HCL insufficient to prove a change was deployed and approved?
2. Which fields help link a change request to a commit and CI run?
3. What purposes do saved plans, plan text, and JSON plans serve?
4. Why must plan artifacts and state be protected as sensitive data?
5. What does an artifact hash prove, and what does it not prove?
6. Which metadata must a policy decision record to be auditable?
7. Why must an approval reference the exact plan hash?
8. What evidence do cloud audit logs add beyond Terraform apply logs?
9. When should state version references be stored instead of raw state?
10. Why can cost estimates not be treated as actual costs?
11. How do you handle mismatches between commit, plan, approval, and apply?
12. Which measures ensure evidence integrity and traceability?

When you can answer these questions, you can build an auditable evidence chain from change request to infrastructure outcome, tie policies and approvals to the exact plan, and protect state, artifacts, and cost data throughout the deployment lifecycle.
