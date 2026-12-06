# Tracking Compliance Evidence and Policy Change History

Infrastructure as Code (IaC) helps organizations describe infrastructure as code and deploy changes through repeatable workflows. As the number of repositories, environments, and operating teams grows, verifying that a deployment succeeded is not enough. Organizations must also prove which policies a configuration was evaluated against, what the results were, who approved exceptions, and how policies evolved over time.

**Compliance evidence** is a verifiable set of data linking a control requirement to configurations, evaluation outcomes, approval decisions, and actual deployment state. **Policy change history** records who changed a rule, what changed, why, how it was reviewed and tested, and which version was active during each evaluation.

These two elements complement each other. Evidence shows which rules evaluated a specific change; policy history explains how those rules were created and updated. Storing only a “pass” result without the policy version makes it difficult to reconstruct past decisions. Storing only policy Git history without linking it to plans and deployments makes it difficult to prove a specific environment was controlled.

## Compliance Evidence in the IaC Workflow

### What Questions Must Evidence Answer?

A good evidence set should help auditors determine:

- **What was evaluated?** Which repository, commit, module, resource, account/project, environment, and state?
- **When was it evaluated?** Timestamps for plan creation, policy execution, approval, and apply.
- **Which standards were applied?** Policy bundle, version, checksum, rule set, and applicable scope.
- **What inputs were used?** Source revision, plan artifact, variables, providers, environment metadata, and related data.
- **What was the result?** Pass, deny, warning, findings, exceptions, or checks unable to run.
- **Who was accountable?** Change author, reviewers, approvers, and pipeline identity.
- **What happened after evaluation?** Was the plan applied, canceled, expired, or re-evaluated?
- **Can integrity be verified?** Does the evidence have unique identifiers, timestamps, hashes, and trustworthy retention history?

For example, a pull request modifying a security group may have a source scan reporting no forbidden rules, a plan scan confirming only HTTPS from an allowed network range is opened, a reviewer approving the plan, and the pipeline applying the exact saved plan. Evidence must link these events to the same commit, environment, and deployment run.

### Common Types of Evidence

| Evidence Type | Content | Examples |
| --- | --- | --- |
| Source evidence | Source code and revision evaluated | Repository, commit SHA, pull request, module refs |
| Policy evidence | Rules enforced | Policy bundle version, commit, checksum, rule IDs |
| Scan evidence | IaC code analysis results | Scanner version, findings, severity, file/line/resource |
| Plan evidence | Projected Terraform actions | Saved plan ID/hash, plan summary, protected JSON report |
| Decision evidence | Policy engine determinations | Pass/deny/warn, rule results, reasons, and timestamps |
| Approval evidence | Human decisions | Approver, role, timestamp, plan hash, and environment |
| Deployment evidence | Execution outcomes | Pipeline run ID, principal, apply result, resource changes |
| Runtime evidence | Actual post-deployment state | Cloud audit logs, configuration inventory, drift scans, health checks |
| Exception evidence | Controlled exceptions | Scope, justification, owner, compensating controls, expiration date |

Not every system needs to collect every type of evidence at the same granularity. Choose based on control requirements, risk level, and tool capabilities. However, evidence should be sufficient to link requirement → policy → target → result → decision → actual state.

## Distinguishing Policy Evaluation from Compliance Proof

A policy engine answers the question: “Do the evaluated inputs violate this rule?” Compliance evidence answers a broader question: “What was evaluated, under which rules, in what context, who made the decision, and does the deployed state match that outcome?”

A `PASS` result does not by itself prove the entire system is compliant. The policy might have scanned only one directory, skipped submodules, failed to read dynamic values, or not checked live resources yet. Or a plan may have passed while an operator modified configurations directly after apply.

Therefore, record the evaluation scope and limitations clearly. For instance, “source scan pass” means only that the rule set ran against the specified files without findings above threshold; it does not mean the entire cloud account is secure.

## Policy History Must Be Managed Like Source Code

### Store Policies in Version-Controlled Repositories

Policy as Code should be stored in Git or an equivalent version-control system. Every change needs:

- Traceable commits and pull requests.
- Description of goals, control requirements, and reasons for the change.
- Reviewers accountable for the policy.
- Tests demonstrating behavior before and after the change.
- Immutable release versions or tags.
- Compatibility information for plan schemas, scanners, and pipelines.
- Rollout, policy rollback, and exception handling guidance.

Do not modify policies directly in production environments without creating change history. Policy settings managed via administrative UIs must also be exported or recorded in retrievable audit logs.

### Policy Versioning and Identification

A policy bundle can carry a version such as `platform-baseline-2.3.0`. Beyond human-readable names, record the commit SHA or digest to identify exact contents. If a version label can be moved to different contents, storing only the label is insufficient to prove which policy actually ran.

Each evaluation should store at minimum:

- Policy bundle name and version.
- Bundle commit SHA or digest.
- List of rule IDs and engine version if applicable.
- Schema or type of input data evaluated.
- Severity, threshold configuration, and active exceptions.
- Evaluation timestamp and result.

When a policy engine changes how it interprets rules or plan schemas, the engine version is also part of the context. Identical policy sources under two different engine versions may yield different results if behavioral changes occurred.

### Semantic Versioning for Policy Bundles

Versioning conventions can help users understand impact levels:

| Change Type | Suggested Version Convention | Example |
| --- | --- | --- |
| Bug fix in a rule without changing interface or intended meaning | PATCH | Fixing a comparison expression that misflagged a valid configuration |
| Adding new rules or checks in a compatible way | MINOR | Adding an owner tag check, initially in warning mode |
| Breaking interface changes or stricter mandatory policy | MAJOR | Elevating a previously allowed configuration to deny or changing required input schema |

This is an internal management convention, not a guarantee that every policy change can be classified mechanically. Changing from warn to deny can create major impact even if only one line of code changed. Release notes must explain operational impact and affected teams.

## Designing an Evidence Record for Each Evaluation

An evaluation record should link source, policy, target, result, and decision. JSON or an equivalent structured format can be used.

```json
{
  "evaluation_id": "eval-2026-12-02-00421",
  "timestamp": "2026-12-02T09:15:00Z",
  "repository": "acme/platform-infrastructure",
  "commit_sha": "7a91d0e4c2b6f83a7c1d5e9f0a2b4c6d8e0f1234",
  "environment": "production",
  "target": {
    "account_id": "333333333333",
    "region": "ap-southeast-1",
    "state_key": "production/network/terraform.tfstate",
    "workspace": "default"
  },
  "policy": {
    "bundle": "platform-baseline",
    "version": "2.3.0",
    "commit_sha": "2b6e4d8f0a1c3e5b7d9f1029384756abcdef01234",
    "digest": "sha256:<policy-bundle-digest>",
    "engine": "opa",
    "engine_version": "<pinned-engine-version>"
  },
  "input": {
    "type": "terraform-plan-json",
    "artifact_id": "plan-prod-network-00421",
    "sha256": "<plan-artifact-digest>"
  },
  "result": {
    "decision": "allow",
    "passed": 42,
    "failed": 0,
    "warnings": 1
  },
  "approval": {
    "required": true,
    "approver_id": "user-approval-reference-184",
    "approved_at": "2026-12-02T09:42:00Z"
  },
  "deployment": {
    "pipeline_run_id": "run-88421",
    "status": "applied"
  }
}
```

The values above only illustrate structure, not real identifiers. In real implementations, use IDs from source systems and standardized timestamps. Do not put secrets, tokens, private keys, or full state contents into evidence records. If linking sensitive artifacts is necessary, store IDs and digests along with access-controlled storage locations.

### Linking Evidence with IDs and Hashes

Do not rely on filenames or job names because they can repeat. Each evaluation needs a unique ID; critical artifacts need digests or signatures to detect tampering. Records can reference:

- Commit SHA of the IaC repository.
- Digest of modules or policy bundles.
- Hash of the saved plan and non-secret input files.
- Pipeline run ID and artifact ID.
- Approval record ID.
- Cloud audit event or change request ID.

Hashes help verify the integrity of stored contents, though they do not prove contents are accurate or produced by a trusted actor. When provenance verification is required, combine signatures, attestations, pipeline identities, and controlled storage.

## Collecting Evidence Across CI/CD

A workflow can collect evidence at each stage rather than only generating a report at the end.

```text
Pull Request
    |
    v
Source revision + code review
    |
    v
Static scan + policy evaluation
    |
    v
Terraform plan + plan policy
    |
    v
Evidence package + approval
    |
    v
Apply exact approved artifact
    |
    v
Cloud audit + post-deploy verification
    |
    v
Evidence store / compliance reporting
```

### Pull Request Stage

Collect commit SHA, pull request ID, reviewers, scanner version, policy bundle version, and source scan results. If a finding is waived, record the exception ID along with its scope and expiration.

### Plan Stage

Record Terraform version, provider lockfile digest, module refs, backend/state key, workspace, account/project, region, non-secret input variables, and plan artifact hash. Explicitly record whether the policy engine evaluated source or plan, the input schema, and per-rule outcomes.

### Approval Stage

Approvals must reference the exact plan hash, environment, and target. Record approver, role, timestamp, comments, and accepted exceptions. If the plan or target changes, previous approvals no longer apply.

### Apply Stage

Record pipeline run ID, executing identity, downloaded plan hash, hash verification result, and apply outcome. If the pipeline generates a new plan or applies a different artifact, corresponding evaluation and approval records must be created.

### Post-Deployment Stage

Link apply outcomes to cloud audit logs, inventory, or configuration snapshots. Record drift checks, health checks, and remediation if any. Post-deployment evidence helps determine whether live state still matches the evaluated configuration and policies.

## Storing Evidence Securely and Auditably

Compliance evidence may contain sensitive details about architecture, accounts, permissions, resources, and changes. Protect the evidence store similarly to critical operational data.

### Integrity and Tamper Resistance

Use storage with controlled write access, versioning, or appropriate append-only/immutable mechanisms. The system must log who created, read, modified, or deleted records. For high-assurance evidence, use object lock/WORM, digital signatures, or hash chains to detect tampering.

Do not grant a deployment pipeline permission to delete its own audit history. Evidence store administration permissions should be separated from infrastructure apply permissions. The evidence storage account can belong to a separate administrative domain and accept data only through a controlled write interface.

### Access Control

Not every engineer needs to read all evidence. Permissions can be segmented by repository, environment, control group, artifact type, or audit purpose. Readers of sensitive plans may require higher privileges than those viewing only compliance summaries.

Separate write, read, retention administration, and delete permissions. Evidence deletion operations must be separately controlled, audited, and executed strictly under retention policies.

### Retention and Storage Duration

Retention periods depend on contractual, legal, audit, and internal policy requirements. Define retention periods separately for:

- Source scan and policy evaluation reports.
- Plan artifacts that may contain sensitive data.
- Approval and deployment records.
- Cloud audit logs and runtime evidence.
- Exception records and remediation history.

Do not retain every artifact indefinitely if it holds sensitive data or no longer serves a purpose. Conversely, do not delete required evidence before the audit window closes. Metadata, hashes, and decisions can often be retained longer than sensitive artifacts if policy permits.

### Time Synchronization

To reconstruct event sequences, pipelines, policy engines, approval systems, and cloud audits need synchronized clocks. Store timestamps in a standard format with timezone, preferring UTC, and record time sources. Clock skew can make it difficult to establish whether a policy ran before or after a change was applied.

## Managing Policy Change History

### Change Workflow

A policy change should go through a workflow similar to an IaC change:

1. Open a proposal stating goals, control requirements, and impact scope.
2. Edit the policy in a separate branch and describe rules added, modified, or removed.
3. Write tests for pass, fail, boundary, and exception cases.
4. Run the policy against representative datasets and sanitized plans stripped of sensitive data.
5. Compare results against the current version to identify decision changes.
6. Review by policy owners and representatives of impacted teams.
7. Publish an immutable version/tag, recording commit and digest.
8. Roll out by environment or in warn mode before enforcing where appropriate.
9. Monitor findings, exceptions, and block rates after release.
10. Store release evidence and update user documentation.

### Policy Diff Is More Than Text Diff

A tiny change in an expression can alter a large number of decisions. For example, changing a comparison operator or default severity can turn hundreds of configurations from allow to deny. Therefore, run old and new policies on the same representative dataset to produce a **decision diff**.

A decision diff should highlight:

- Objects that previously passed and now fail.
- Objects that previously failed and now pass.
- New findings or removed findings.
- Exceptions that are no longer valid.
- Impacted teams, accounts, repositories, or environments.
- Business justification and enforcement timing.

Do not estimate policy risk solely by line count changed. A short rule can impact the entire organization.

### Phased Policy Rollout

For new rules or wide-impact changes, roll out in phases:

| Phase | Behavior | Goal |
| --- | --- | --- |
| Test | Run against fixtures and historical data | Verify rule logic correctness |
| Observe | Evaluate without blocking | Measure real-world finding scope |
| Warn | Display warnings and notify owners | Give teams time to remediate |
| Enforce | Deny or require approval on violations | Enforce mandatory policy |
| Review | Monitor results, exceptions, and false positives | Tune rules based on evidence |

Not every policy needs an observe phase. For exposed secrets or immediately exploitable dangerous configurations, immediate blocking may be necessary under incident workflows. Phased rollout suits scenarios where the organization needs to understand impact before applying a broad standard change.

## Tracking Exceptions and Remediation

An exception is a controlled decision allowing an object to not satisfy a rule within a defined scope or duration. Exceptions should not be a way to permanently disable policies.

An exception record should contain:

- ID and exempted rule.
- Applicable resource, repository, account/project, or environment.
- Business justification and accepted risk.
- Compensating controls.
- Owner accountable for remediation.
- Approver and approval timestamp.
- Expiration date or mandatory review date.
- Links to remediation tickets and completion evidence.

The policy engine should check exceptions against specific scopes. Avoid wildcard exceptions like “skip rule for all of production.” When an exception expires, the rule must resume enforcement or require a new approval.

### Remediation Tracking

Findings need states such as new, acknowledged, in progress, mitigated, verified, or accepted exception. Closing a finding requires evidence: fixing commit, plan showing no violation, live resource updated, or independent verification confirming compensating controls.

Do not mark a finding resolved merely because a commit was merged. If the pipeline has not applied or out-of-band IaC resources were not updated, risk remains in the live environment.

## Continuous Evaluation and Drift Detection

Policy evaluation in a pull request is only a point-in-time assessment. Infrastructure can change afterward due to manual actions, service auto-adjustments, organizational changes, or another pipeline.

For continuous tracking, combine:

- Scheduled scans of IaC repositories to catch new policies applied to older code.
- Periodic Terraform plans to detect drift in state.
- Cloud inventory/configuration scans to evaluate live resources.
- Cloud audit event collection to trace out-of-pipeline changes.
- Re-evaluation when policy bundles change.
- Tracking expiring exceptions and overdue remediation findings.

Terraform plans can detect certain discrepancies between state and infrastructure, though they do not replace cloud inventory/compliance tools. Cloud configuration scanners see live resources though they do not necessarily know repository intent. Combining both sources reconciles desired state and actual state.

### Distinguishing Point-in-Time Compliance from Continuous Compliance

A passing report from yesterday does not prove resources remain compliant today. Evidence must carry timestamps, scope, and validity periods. For continuous requirements, evaluate periodically or on change events.

Remediation SLAs can be set by risk level—for example, critical findings require immediate response, while high findings require faster resolution than low findings. Specific deadlines are set by the organization according to business needs and applicable regulations.

## Policy and Evaluation Evidence Example

The following example uses simple Rego/OPA to deny a change creating public SSH ingress in plan data transformed into an appropriate structure:

```rego
package iac.network

deny contains msg if {
  rule := input.resource_changes[_]
  rule.type == "aws_security_group_rule"
  change := rule.change.after
  change.type == "ingress"
  change.from_port <= 22
  change.to_port >= 22
  change.cidr_blocks[_] == "0.0.0.0/0"
  msg := sprintf("SSH ingress is public: %s", [rule.address])
}
```

This policy snippet illustrates the concept. Terraform plan JSON schemas can represent security group rules across multiple resource types or inline blocks; real policies must inspect the exact schema and data structures of the active provider version, including IPv6 and other ingress declaration patterns. Write tests to verify rules do not miss equivalent cases.

Evaluation results should record policy version, input artifact hash, rule ID, decision, and finding. Example summary:

```json
{
  "evaluation_id": "eval-421",
  "policy": "network-baseline@2.3.0",
  "policy_digest": "sha256:<digest>",
  "input_plan_sha256": "<plan-digest>",
  "rule_id": "NET-SSH-001",
  "decision": "deny",
  "finding": {
    "resource": "aws_security_group_rule.admin_ssh",
    "severity": "high",
    "message": "SSH ingress is public"
  },
  "evaluated_at": "2026-12-02T09:15:00Z"
}
```

Summaries do not need to embed the full plan or secrets. They reference protected artifacts and store sufficient metadata to look up the policy, input, and result.

## Operational Metrics for a Policy Program

Tracking metrics shows whether policies are reducing risk or merely generating extra alerts:

| Metric | Meaning | Usage |
| --- | --- | --- |
| Coverage | Percentage of repositories, environments, or resources within evaluation scope | Identify uncontrolled gaps |
| Evaluation success rate | Percentage of policy jobs completing cleanly | Distinguish real passes from broken pipelines |
| Violation rate | Percentage of plans/sources with findings by rule | Identify common risk categories |
| New violation count | Number of new violations relative to baseline | Measure effectiveness at preventing new issues |
| Mean time to remediate | Average time to resolve findings | Assess remediation capability |
| Exception count and age | Number and age of active exceptions | Spot stale exceptions |
| Expired exception count | Exceptions past expiry not yet closed | Detect governance gaps |
| Policy change impact | Number of targets changing decision on policy update | Estimate rollout risk |
| Evidence completeness | Percentage of evaluations with commit, policy version, input hash, decision, and approval | Assess audit readiness |
| Drift findings | Number of resources drifting from configuration or policy | Track post-deployment compliance |

Do not optimize by driving finding counts down at all costs. Disabling rules or widening exceptions lowers finding counts while increasing risk. Read metrics alongside policy history, exceptions, and deployment events.

## Common Mistakes When Storing Evidence

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing only pass/fail status | Unknown which policy and inputs were evaluated | Store policy version/digest, input hash, scope, and engine version |
| Using branch names instead of commit SHAs | Cannot pinpoint exact code executed | Store immutable commits |
| Storing reports without linking plans | Cannot prove report applies to deployed plan | Attach plan artifact ID/hash to reports and approvals |
| Modifying policies directly in UI | Incomplete change history or hard to review | Manage policies via Git and audit all config changes |
| Using movable tags without storing digests | Cannot reproduce actual policy run | Store commit SHA/digest and protect release tags |
| Logs containing secrets or full state | Increases data leakage risk | Store summaries, redact, and isolate sensitive artifacts |
| Exceptions without expiration dates | Violations waived indefinitely | Require owner, approver, scope, and expiry |
| Evaluating only in pull requests | Misses drift or out-of-IaC changes | Evaluate periodically and collect runtime evidence |
| Not storing apply results | Unknown whether passing plan was actually deployed | Link evaluation, approval, pipeline run, and cloud audit |
| Updating policies without decision diffs | May block broadly or silently weaken controls | Test on representative data and roll out in phases |

## Workflow for Building an Evidence and Policy History Program

An organization can implement this in the following sequence:

1. **Define control requirements:** translate security, operational, and compliance requirements into testable rules.
2. **Assign policy owners:** each rule group has an owner, reviewers, and an approval process.
3. **Manage policies in Git:** use pull requests, commits, tests, and immutable release tags.
4. **Define evidence schema:** standardize evaluation ID, source revision, policy digest, input hash, decision, approval, and deployment ID.
5. **Integrate pipelines:** collect evidence from source scans, plans, approvals, applies, and post-deploy verification.
6. **Protect the evidence store:** enforce access controls, encryption, retention, versioning, and tamper resistance.
7. **Manage exceptions/remediation:** bind owner, scope, expiry, tickets, and completion evidence.
8. **Establish continuous evaluation:** scheduled scans, drift detection, cloud inventory, and audit events.
9. **Track metrics:** coverage, evaluation success, violations, remediation time, exception age, and evidence completeness.
10. **Review and improve:** analyze decision diffs on policy changes, update tests, and adjust rollouts based on real impact.

## Checklist for Each Compliance Evaluation

- Are repository, commit SHA, and evaluated file/resource scope identified?
- Are policy bundle, version, commit/digest, and engine version recorded?
- Is the input clearly identified as source, plan, or inventory, with clear schema and scope?
- Are plan hash, state key, workspace, account/project, and region linked?
- Do per-rule results include decision, severity, resource, and reason?
- Do findings and exceptions have an owner, approver, scope, and duration?
- Does approval reference the exact plan hash and environment?
- Is the apply result linked to the pipeline run and executing identity?
- Does runtime evidence or cloud audit confirm actual state?
- Does the record have a hash/signature and reside in controlled storage?
- Have secrets, tokens, and sensitive state contents been excluded from reports?
- Are evidence retention duration and access permissions appropriate?

## Checklist for Each Policy Change

- Are goals, control requirements, and impact scope described?
- Does the policy change have a pull request, commit, and accountable reviewers?
- Do tests cover allow, deny, boundary, missing values, and exceptions?
- Were old and new policies run on the same dataset to produce a decision diff?
- Are affected teams, repositories, and environments identified?
- Have version, commit SHA/digest, and release notes been created?
- Is there an observe/warn/enforce plan suited to the risk level?
- Do existing exceptions need updating or revocation?
- Is there a way to roll back the policy to a known version without unintended infrastructure changes?
- Are release evidence and policy effective timestamps stored?

Tracking compliance evidence and policy change history turns policy into an auditable part of the IaC lifecycle. When each evaluation is bound to the exact commit, policy digest, inputs, environment, decision, and deployment outcome—and each policy change carries reviews, tests, decision diffs, and release history—organizations can explain why a change was permitted, prove controls were enforced, and detect when live state ceases to comply.
