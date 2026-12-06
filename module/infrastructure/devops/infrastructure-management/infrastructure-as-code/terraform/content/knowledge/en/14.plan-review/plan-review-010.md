# Establishing Plan Approval Criteria and Recording Approver Audit Trails

## 1. Why Is a Terraform Plan Approval Workflow Needed?

`terraform plan` shows which resources Terraform intends to create, update, replace, or destroy to bring infrastructure to the state described in configuration. A plan might alter a minor tag, yet it can also replace servers, open network ports, delete disks, or affect databases storing critical data.

Therefore, before applying in shared or production environments, teams need criteria to assess safety and define who is authorized to approve. An approval workflow must answer:

- Which commit, workspace, backend, and variable set generated the plan?
- Which resources will change and what is the expected impact?
- Are there destroy operations, replacements, permission changes, or sensitive network changes?
- Which risks and operational prerequisites did the reviewer check?
- Who approved, when did they approve, and for which exact plan?
- Once approved, did the pipeline apply the exact artifact that was reviewed?

A good workflow binds the approval decision to a specific plan, preserves sufficient audit evidence, and enables end-to-end traceability from source code changes to actual infrastructure operations.

## 2. Distinguishing Creator, Reviewer, Approver, and Applier

In a controlled deployment workflow, roles should be clearly defined:

| Role | Responsibility |
|---|---|
| Change proposer | Creates or updates configuration; explains goal and scope of change |
| Plan creator | Runs Terraform in the target environment, produces saved plan, and attaches provenance metadata |
| Technical reviewer | Inspects resources, attributes, dependencies, security, data, and operational impact |
| Approver | Issues approve/reject decision per policy and records rationale |
| Apply operator or pipeline | Applies the exact approved saved plan and stores execution results |

In small teams, one person may wear multiple hats, yet for high-risk changes the proposer and approver should be separated. A plan creator should not self-approve every production change if policy requires peer control.

The Terraform CLI does not itself provide an approval workflow tied to organizational identities. User authentication, approve permissions, decision logging, and history protection are typically handled by source control, CI/CD, ticketing, or change management systems. Terraform generates and applies plans; the orchestration platform must ensure the right individuals execute each step.

## 3. Creating a Reviewable and Reusable Plan

Before creating a plan, confirm you are in the right root module directory, backend, workspace, and cloud identity. Provider configuration, Terraform version, provider lock file, and input values can all affect the outcome.

Basic workflow:

```bash
terraform fmt -check
terraform init
terraform validate
terraform workspace show
terraform plan -out=tfplan
```

`terraform plan -out=tfplan` saves the computed plan to the binary `tfplan` file. This file allows the apply step to use the exact generated plan instead of computing a new one.

To view contents in readable form:

```bash
terraform show -no-color tfplan
```

To export JSON for analysis tools or policy engines:

```bash
terraform show -json tfplan
```

Do not send only a screenshot of the summary section. Reviewers need enough information to inspect each affected resource and attribute. Provide a summary for approvers alongside the protected plan artifact and a detailed report for technical reviewers.

## 4. Criterion 1: Confirming Target Environment and Plan Provenance

Before evaluating changes, reviewers must confirm the plan belongs to the intended environment. The same configuration may deploy to dev, test, or prod; picking the wrong workspace or backend can modify the wrong account or wrong state.

Information to cross-check:

- Repository name, branch, pull request, or change request.
- Commit SHA that generated the plan.
- Root module directory and relevant child modules.
- Workspace name and backend/state identifier matching the environment.
- Target account, project, subscription, region, or endpoint.
- Terraform CLI version and provider versions recorded in `.terraform.lock.hcl`.
- Variable files used and sources supplying critical variables.
- Plan creation timestamp and pipeline run ID.

Do not place credentials, tokens, or secret values into audit records. Record only environment identifiers and references to secret managers or identity mechanisms used.

If the workspace, account, or source commit cannot be verified, the plan is not eligible for approval. Reviewers must request regenerating the plan in the right context rather than guessing from artifact filenames.

## 5. Criterion 2: Understanding Create, Update, Replace, and Destroy Scope

Reviewers must read all changes, not just the `Plan: ...` summary line. Common action patterns:

| Indicator in Plan | Typical Meaning | Review Questions |
|---|---|---|
| `+` | Create new resource | Is the resource necessary, in the right environment, and properly configured? |
| `~` | Update in-place | Which attributes change and will it impact the service? |
| `-/+` | Destroy old resource then create new resource | Will there be downtime, data loss, or identifier changes? |
| `+/-` | Create new resource first then destroy old resource | Does the platform allow both objects to coexist? |
| `-` | Destroy resource | Is there data or dependent services that must be preserved? |

When a plan includes replacement or destroy, clearly identify the cause, affected objects, operation order, recovery capability, and accountable owner. Do not treat a replacement as an ordinary update merely because the resource count before and after stays unchanged.

Minimum questions:

- Which resources are added, modified, replaced, or deleted?
- Are any resources shared or consumed by other systems?
- Do changes affect IDs, IPs, DNS, endpoints, routes, or resource names?
- Are any dependencies modified or removed?
- Does the plan contain operations outside the ticket or pull request scope?

## 6. Criterion 3: Assessing Security and Access Permissions

Changes involving identities, permissions, networking, and data require careful review because they can widen access scope or weaken existing controls.

Check at minimum:

- IAM roles, policies, service accounts, managed identities, and granted permissions.
- Whether new permissions adhere to the principle of least privilege.
- Whether security groups, firewalls, network ACLs, routes, and endpoints open new access paths.
- Whether any administrative port or internal service is exposed to the Internet.
- Whether public access settings on buckets, databases, snapshots, or storage are altered.
- Whether encryption, key management, TLS, or logging is disabled or modified.
- Whether secrets or sensitive data appear in plans, outputs, or artifacts.

A change such as `0.0.0.0/0` on an administrative port, granting `*` permissions to a broad principal, or disabling encryption must be treated as a high-risk signal requiring justification, mitigations, and proper-level approval.

Marking values `sensitive` in Terraform does not encrypt saved plan contents. Protect read access to artifacts and logs, and avoid copying secret values into comments or approval records.

## 7. Criterion 4: Assessing Data, Availability, and Recoverability

Replacement or deletion operations can affect data and service continuity. Before approving, determine:

- Does the resource store persistent data?
- Do recent snapshots, backups, or replication exist, and has restore capability been tested?
- Are storage class, retention, versioning, encryption, or backup policies modified?
- What is the expected downtime and user impact?
- Can deployment use create-before-destroy, rolling, or blue/green strategies?
- Are quotas, capacity, and API limits sufficient to create replacement resources?
- What is the rollback plan if apply succeeds partially or the application fails?

Never approve deleting a database, bucket, or disk based solely on resource name. Verify the data owner, retention policy, backup requirements, and confirmation that the data may be deleted per procedure.

## 8. Criterion 5: Assessing Dependencies and Cascading Impact

A single change can affect many other resources through the dependency graph. For example, replacing a VPC can cascade to subnets, routes, network interfaces, and VMs; changing `for_each` keys can alter state addresses; changing providers or modules can affect numerous resources.

Reviewers should check:

- Which resources directly or indirectly depend on the changing resource?
- Do `replace_triggered_by`, `depends_on`, `create_before_destroy`, or `prevent_destroy` affect the plan?
- Does changing list ordering or map keys shift resource instance addresses?
- Are any resources replaced even though business content did not change?
- Is creating the new resource first feasible given unique naming, quotas, and service limits?

When needed, use `terraform graph` to visualize dependencies. The graph helps clarify ordering and blast radius, though the plan remains the primary authority for exact operations in this run.

## 9. Criterion 6: Checking Unknown Values, Drift, and Cost

Some attributes may show `known after apply` because Terraform receives values only after creating or querying resources. Reviewers must distinguish reasonable unknown values from critical undetermined data that still requires approval.

For unknown values, ask:

- Do they affect access permissions, network scope, or routing?
- Do they affect data placement, encryption keys, or endpoints?
- Are values controlled by the provider or platform in a predictable way?
- Can results be verified post-apply via outputs or a separate check step?

Changes in a plan do not mean new configuration is the sole cause. Provider refresh may detect drift from manual edits outside Terraform. Cross-check commits, change history, and operational logs to identify the origin.

Evaluate cost when a plan creates compute instances, databases, NAT gateways, load balancers, storage, or services billed by time and traffic. If changes are significant, estimate impact per budget policy or request financial/technical owner confirmation.

## 10. Criterion 7: Checking Policies and Configuration Quality

Beyond manual review, teams can automatically validate plans using policy-as-code. Terraform can export plan JSON:

```bash
terraform show -json tfplan > tfplan.json
```

A policy engine or validation tool can evaluate conditions such as:

- Disallowing public resources outside an approved allowlist.
- Disallowing disabling encryption or logging in production environments.
- Disallowing broad administrative permissions without exceptions.
- Protecting critical or data-bearing resources from deletion.
- Enforcing owner, environment, cost center, or governance tags.
- Restricting allowed instance types, regions, or services.

Policy check results should be stored alongside the pipeline run and tied to the exact plan artifact. Passing policy checks does not replace human review for high-impact changes; policies only verify conditions encoded into rules.

Plan JSON and saved plans can contain sensitive data. Protect them as restricted-access artifacts, avoid printing full JSON to public logs, and set appropriate retention periods.

## 11. Classifying Risk Levels and Approval Tiers

Teams can build a risk matrix to decide who must review and what level of approval is required. Example:

| Level | Example | Review/Approval Requirement |
|---|---|---|
| Low | Adding tags, descriptions, or changes with no runtime impact | One technical reviewer or standard approval workflow |
| Medium | Adding stateless resources, capacity changes, or internal network adjustments | Technical reviewer and service owner |
| High | Server replacement, IAM changes, public networking, databases, storage, or resource deletion | Specialized reviewer, service owner, and authorized approver |
| Very High | Broad production changes, data deletion, security foundation changes, or multi-system impact | Multi-party approval, change window, and verified rollback plan |

This is a reference template. Each organization must define specific criteria based on system criticality, compliance requirements, and recovery capability. Do not classify risk solely by resource count; a single change to an IAM policy or database can carry greater impact than dozens of tag updates.

## 12. Recording Approver Audit Trails

An approval record must link the approver to the exact plan reviewed. At minimum, store:

| Field | Purpose |
|---|---|
| Repository and commit SHA | Identifies source code that produced the plan |
| Pull request / change ticket | Links plan to the change request |
| Pipeline run ID | Traces the run that produced the artifact |
| Environment, workspace, and backend identifier | Identifies infrastructure scope |
| Terraform version and provider lock file | Records tools and providers used |
| Plan artifact name and SHA-256 | Identifies and verifies integrity of the plan file |
| Plan creation timestamp | Establishes age and context of the plan |
| Reviewer and approver | Establishes accountability and approval authority |
| Decision timestamp | Records when the plan was approved or rejected |
| Decision and rationale | Stores approve/reject status along with comments |
| Apply run ID and outcome | Links the decision to actual execution |

Do not store only an approver's display name. Use authenticated identities from source control or CI/CD, such as user ID, organizational email, or traceable account identifier. Records must be timestamped with restricted edit permissions.

Terraform does not itself record an individual's approval decision. Use CI/CD approval gates, pull request reviews, or a change management system to capture identity, timestamp, and decision. If organizational compliance requires immutable auditing, store logs in a tamper-resistant system with appropriate retention policies.

## 13. Binding Approval to the Exact Saved Plan

A common risk is reviewers inspecting one plan while the pipeline runs `terraform apply` to compute or apply a different plan. To prevent this, bind approval to a specific artifact.

Recommended workflow:

1. Pipeline checks out the exact commit and initializes the right backend/workspace.
2. Pipeline runs `terraform plan -out=tfplan`.
3. Pipeline generates a human-readable view with `terraform show -no-color tfplan` and optionally exports JSON for policy checks.
4. Pipeline computes the SHA-256 of `tfplan`, saves it with metadata, and uploads the artifact to protected storage.
5. Reviewers inspect plan contents, policy results, and provenance metadata.
6. An authorized approver approves the exact pipeline run and exact artifact hash.
7. The apply step downloads the approved artifact, verifies the hash, and runs `terraform apply tfplan`.
8. Pipeline records the executing actor, timestamp, apply outcome, and link to the approval record.

You can compute the artifact hash in Bash:

```bash
sha256sum tfplan
```

Or PowerShell:

```powershell
Get-FileHash tfplan -Algorithm SHA256
```

Hashing detects whether an artifact changed between review and apply. However, a hash is only meaningful when the hash record is stored in a trusted system and bound to authenticated access/approvals. If a plan is regenerated—even from the same commit—treat it as a new artifact and re-review per policy.

## 14. Verifying Saved Plan Validity Before Apply

A saved plan reflects configuration, inputs, and state at creation time. It is not an indefinite license to apply. During the wait for review, state can change due to another deployment, manual edits, or another automated process.

Terraform may reject applying a saved plan if state changed in a way that invalidates the plan. Do not attempt to force-apply by bypassing checks. Generate a new plan, evaluate differences, and obtain fresh approval.

Before apply, the pipeline must verify:

- The artifact matches the approved pipeline run.
- SHA-256 matches the hash in the approval record.
- The artifact belongs to the right commit, workspace, backend, and environment.
- The plan has not been superseded by another artifact.
- Elapsed time from plan to apply remains within policy limits.
- Approval has not been revoked and has not expired.

If configuration, provider versions, input variables, or state change after approval, assess whether the plan still reflects the approved intent. Typically, meaningful changes require generating a new plan and re-reviewing.

## 15. Sample Approval Record

A record can be stored in a ticketing system, pull request, or CI/CD. Illustrative data structure example:

```yaml
change_id: CHG-2026-0142
repository: infrastructure-live
commit_sha: 7f3a1d9c...
pull_request: 284
pipeline_run: terraform-prod-5831
environment: production
workspace: production
backend_ref: prod-state/terraform.tfstate
terraform_version: 1.9.x
provider_lock_digest: sha256:...
plan_artifact: tfplan
plan_sha256: 4b1c...
plan_created_at: 2026-11-30T09:30:00Z
reviewer:
  identity: reviewer@example.org
  reviewed_at: 2026-11-30T09:45:00Z
approver:
  identity: approver@example.org
  decision: approved
  approved_at: 2026-11-30T10:00:00Z
  comment: "Verified replacement, backup, and deployment window."
apply:
  run_id: terraform-prod-5832
  actor: deployment-service
  completed_at: 2026-11-30T10:12:00Z
  result: succeeded
```

Values in this example only illustrate structure, not an actual deployment. Never place passwords, tokens, access keys, or sensitive plan contents into the record. `backend_ref` should be a safe identifier containing no credentials.

## 16. Rejecting, Revoking, or Expiring Approvals

Approvals must have clear states. If reviewers detect out-of-scope changes, unmitigated risks, or missing evidence, they can reject the plan and request updates. When a plan changes after review, an old decision must not carry over automatically to the new artifact.

Cases requiring re-approval:

- Commit or Terraform configuration changed after plan creation.
- Provider lock file or Terraform version changed.
- Input variable set or workspace/backend changed.
- State was updated by another apply.
- Artifact hash mismatch.
- Approval expired or was revoked.
- New plan contains destroy/replacement operations or security changes outside approved scope.

If a plan expires, generate a new plan and re-review. Never use an old saved plan simply because the artifact still sits in storage.

## 17. Retaining Audit Trails and Protecting Evidence

Review and approval records must be retained per operational, audit, and compliance policies. Keep links among pull requests, pipeline runs, plan artifacts, approval records, and apply results for end-to-end traceability.

Measures to apply:

- Restrict read permissions on saved plans and plan JSON per least privilege.
- Store artifacts in repositories with versioning, retention, and download controls.
- Capture actors and timestamps from authentication systems without allowing arbitrary user edits.
- Retain policy check logs, review comments, and apply results.
- Document rationales for exceptions or emergency approvals.
- Never store credentials or secret values in tickets, comments, or audit manifests.
- Enforce artifact deletion schedules per policy because plans can contain sensitive data.

Audit trails must be detailed enough to answer who proposed, who reviewed, who approved, which plan was applied, and what happened. At the same time, limit sensitive data so audit evidence never becomes an information leak.

## 18. Plan Review and Approval Checklist

- [ ] Correct repository, commit, pull request, and change ticket.
- [ ] Correct account/project/subscription, region, backend, and workspace.
- [ ] Terraform version and provider lock file verified.
- [ ] Read all created, updated, replaced, and destroyed resources.
- [ ] Checked IAM, networking, public exposure, encryption, and logging.
- [ ] Verified data, backups, retention, and recovery plan.
- [ ] Assessed dependency graph, downtime, quotas, and cost.
- [ ] Reviewed `known after apply` values impacting safety.
- [ ] Policy checks ran and results are recorded.
- [ ] Reviewer and approver have proper authority and verified identities.
- [ ] Approval is bound to the exact plan artifact and SHA-256.
- [ ] Saved plan has not expired and remains valid against current state.
- [ ] Pipeline applies the exact approved artifact.
- [ ] Apply run ID, actor, timestamp, and outcome are recorded in the audit trail.

## 19. Conclusion

Terraform plan approval should be grounded in change scope, environment, security, data, dependencies, cost, and recoverability. Reviewers must understand create, update, replace, and destroy operations, while approvers must hold appropriate authority and tie decisions to a specific plan.

Recording commit, pipeline run, workspace, backend, provider version, plan hash, reviewer/approver identities, timestamps, and apply results enables full traceability from change request to actual infrastructure. When pipelines apply the exact reviewed saved plan, verify artifact integrity, and maintain controlled audit trails, deployments become transparent, auditable, and less prone to unintended changes.
