# Conditions to Continue, Pause, or Block a Pipeline

A security gate is a control point that decides whether a pipeline is allowed to move to the next step. A gate may evaluate test results, vulnerabilities, secrets, licenses, infrastructure configurations, provenance, signatures, access permissions, or approval conditions. Its outcome must have clear semantics: **continue** when all mandatory conditions pass; **pause** when evidence is still missing or an authorized decision is needed; **block** when policy is violated or safety conditions cannot be proven.

If these states are conflated, pipelines easily fall into two dangerous situations. Scanner errors, timeouts, or missing data may be treated as warnings and the pipeline still releases. Or every error may be hard-blocked, pushing operations teams to create uncontrolled bypasses to maintain delivery velocity. Good gate design requires classifying outcomes, defining behavior when supporting systems fail, specifying who can approve exceptions, and ensuring every decision is bound to the exact source revision and artifact digest.

A gate is not just a conditional statement in a workflow. It is a policy enforced at a trust boundary, with defined inputs, an explainable decision, controlled override permissions, and a durable audit record. Downstream jobs must only receive the corresponding artifacts and permissions after the gate permits it.

This lesson explains how to define conditions to continue, pause, or block a pipeline. Topics include the state model, inputs and evidence quality, fail-closed behavior, security thresholds, manual approval, exceptions/waivers, timeout/resume, enforcement across a DAG, auditing, and policy testing.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish between continue, pause, block, retry, and conditional skip states.
- Design a gate with deterministic inputs, policy, owners, and outcomes.
- Distinguish technical tool errors from security policy violations.
- Determine when to fail closed and when it is acceptable to pause for remediation or recovery.
- Bind gate decisions to source revision, artifact digest, workflow, and policy version.
- Design thresholds for vulnerabilities, secrets, licenses, tests, IaC, and provenance.
- Control manual approvals, exceptions, and waivers by scope, expiration, and accountable owner.
- Prevent bypasses through alternative workflow branches, retries, or post-gate artifact changes.
- Record audit logs and test pass, pause, block, and service failure paths.

## 1. Role of Security Gates in a Pipeline

### Gates protect a specific boundary

A gate should be placed before the pipeline transitions to a step with higher trust or higher impact. For example:

- Before an artifact is promoted from a candidate registry to a release registry.
- Before issuing a signing identity or publish credential.
- Before deploying to staging, pre-production, or production.
- Before running a migration that can modify data.
- Before opening access permissions for a workload or environment.
- Before accepting a cache or artifact produced by another job.

A gate must answer three questions:

1. **What subject is being evaluated?** A source revision, artifact digest, image manifest, deployment configuration, or specific policy change.
2. **What evidence is required?** Test results, scan reports, provenance, signatures, approvals, change records, or environment state.
3. **What decisions are permitted?** Continue, pause pending resolution, or block and require a new candidate.

Without clearly identifying the subject and evidence, a passing result could be misapplied to a different build or a modified artifact version.

### Gates differ from alerts

An informational alert helps humans observe risk without necessarily altering execution flow. A security gate is an enforcement point: its outcome determines the next action.

Classifications can include:

- **Informational:** recorded only; does not affect the decision.
- **Advisory:** displays recommendations; requires an owner to track.
- **Required gate:** must pass before proceeding.
- **Approval gate:** requires an authorized person or policy engine decision.
- **Emergency block:** halts immediately upon signs of compromise or severe violation.

Do not label a mandatory condition as a warning and allow the job to proceed. Clearly declare which gates are mandatory and which only provide information.

### Place gates where policy can actually be enforced

A scanner may run at the beginning of a pipeline, but if the deploy job does not check the scanner result, scanning does not create a security boundary. The gate must sit at the point where permissions are granted or state transitions occur.

For example, a release gate must be checked before the release principal receives push permissions; a production gate must be checked before the deploy principal receives production access. Checking a condition only inside a workflow file is insufficient if the pull request author can modify that workflow.

## 2. Three Primary Decisions: Continue, Pause, and Block

### Continue (CONTINUE)

Allow the pipeline to proceed when all mandatory conditions pass and the evidence belongs to the exact subject being processed.

Common conditions include:

- Artifact digest matches the digest recorded by the build.
- Provenance and signature are valid under the trust policy.
- Required tests and scans have passing, valid results.
- No findings exceed the blocking threshold.
- Dependencies/materials satisfy policy.
- Required approvals or change records are present.
- The artifact has not been quarantined or revoked.
- The policy version and job context remain valid.

CONTINUE must specify the permitted next step and which permissions may be granted. Passing one gate should not automatically grant all permissions across the entire pipeline.

### Pause (PAUSE)

Pause when there is not yet sufficient basis to continue, but the situation can be resolved by supplying additional evidence, waiting for a service to recover, or obtaining a decision from an authorized party.

Examples:

- Waiting for manual approval for production.
- A scanner is overloaded and has not yet returned results.
- Scan results are incomplete because a data source is temporarily unreachable.
- An owner must confirm that a finding has been properly triaged.
- Waiting for a change window or maintenance window.
- Waiting for an external dependency condition, such as lifting a deployment freeze.

PAUSE must preserve the exact subject under evaluation and must not grant downstream permissions while waiting. On resume, the pipeline must re-check freshness, digest, policy version, and approval status. Do not assume that a pre-pause decision remains valid.

### Block (BLOCK)

Block when there is a policy violation, invalid evidence, or inability to guarantee a safe boundary. The pipeline must not automatically proceed.

Examples:

- Artifact digest does not match the provenance or scan report.
- Signature is invalid or the signer is untrusted.
- Source revision/workflow is not permitted to create a release.
- A secret is detected in the artifact or repository under a mandatory policy.
- Findings exceed the blocking threshold without a valid waiver.
- The job lacks mandatory approval or attempts to bypass environment protection.
- The artifact is revoked/quarantined.
- There are indicators that a credential or runner is compromised.

BLOCK should require fixing the root cause and regenerating evidence. When artifact content changes, a new candidate typically must be built, rescanned, and re-approved. Do not delete findings from reports or manually alter status to turn a blocked artifact into a releasable one.

### Retry and skip are not substitute outcomes

- **RETRY:** retry a recoverable technical operation within limits and under idempotency rules.
- **SKIP:** use only when the gate is marked non-applicable under defined conditions with auditing; never use it to bypass a required gate because a tool failed.
- **UNKNOWN/ERROR:** no safe decision exists yet; for mandatory gates, keep the pipeline paused or blocked per policy, never auto-transition to continue.

Do not collapse timeouts, authentication failures, scanner crashes, and findings into a single boolean value.

## 3. State Model and Transitions

### States must have deterministic semantics

A practical model can use:

| State | Meaning | Downstream permissions |
|---|---|---|
| PENDING | Not yet evaluated | Not granted |
| RUNNING | Collecting evidence/evaluating | Not granted |
| CONTINUE | All mandatory conditions passed | Grant only defined permissions |
| PAUSE | Waiting for valid evidence or decision | Not granted |
| BLOCK | Policy violation or invalid evidence | Not granted |
| ERROR | Gate cannot produce a reliable decision | Not granted if mandatory gate |
| EXPIRED | Result or approval is no longer valid | Not granted; re-evaluate |
| SKIPPED | Gate does not apply per policy | Proceed only if skip condition is verified |

Some platforms only support pass/fail or success/failure. PAUSE can be mapped to an approval-wait state or a pending job, provided equivalent semantics and auditing are preserved.

### State transition diagram

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> CONTINUE: Evidence and policy pass
    RUNNING --> PAUSE: Approval or evidence pending
    RUNNING --> BLOCK: Policy violation
    RUNNING --> ERROR: Evaluator unavailable
    PAUSE --> RUNNING: Resume and re-evaluate
    PAUSE --> EXPIRED: Timeout or evidence stale
    ERROR --> RUNNING: Controlled retry
    ERROR --> BLOCK: Required gate cannot be satisfied
    EXPIRED --> RUNNING: Refresh evidence
    CONTINUE --> [*]
    BLOCK --> [*]
    SKIPPED --> [*]: Explicit not-applicable policy
```

Every transition must record the actor or service identity, timestamp, reason, and evidence reference. Do not allow a job to write a CONTINUE status directly into the result store without going through a trusted evaluator.

### Do not use ambiguous booleans

A `success=true` value does not tell you whether the gate ran, whether it was skipped, whether the scanner returned complete results, or whether an approval expired. Use a decision object with explicit fields:

- `decision`: CONTINUE, PAUSE, BLOCK, ERROR, or SKIPPED.
- `subject`: artifact digest/source revision/deployment config.
- `policy_id` and `policy_version`.
- `evidence_refs`: reports/attestations checked.
- `reason_codes`: reason codes for pass/pause/block.
- `evaluated_at` and `expires_at`.
- `evaluator_identity`.
- `approval_ref` if applicable.

The exact schema depends on the platform, but these attributes help downstream consumers and auditors understand the decision.

## 4. Gate Inputs and Evidence Quality

### Identify the subject before evaluation

A gate must identify the subject using an immutable identifier:

- Source commit or revision.
- Artifact/package digest.
- Container manifest/index digest.
- Deployment configuration revision/digest.
- Workflow definition revision.
- Target environment and release candidate ID.

Do not rely solely on branch names, package versions, or mutable tags. If the subject changes after the gate runs, old results must not automatically apply to the new subject.

### Identify mandatory evidence

Depending on the gate type, evidence may include:

| Evidence group | Examples |
|---|---|
| Source | Commit, review status, branch protection, workflow revision |
| Build | Builder identity, provenance, materials, build parameters |
| Integrity | Artifact digest, signature, SBOM, attestation |
| Security scan | SAST, SCA, secret scan, container/IaC scan, malware scan |
| Quality | Unit, integration, regression, coverage, quality threshold |
| Compliance | License, policy, exception/waiver, required approval |
| Environment | Deployment config revision, freeze state, capacity/health |
| Change | Change ticket, approver, maintenance window, rollback plan |

Each evidence reference must include its source, subject digest, creation timestamp, status, and verification method. A report without a subject or without a way to identify the scanned artifact is insufficient as release evidence.

### Verify freshness and completeness

Evidence may have a valid signature yet be stale or fail to cover the current artifact. The gate must verify:

- Does the report reference the exact digest?
- Was the report generated under an acceptable scanner/policy version?
- Did any mandatory scan step fail or fail to run?
- Were new dependencies added after the scan timestamp?
- Is the approval still valid and scoped to the right environment?
- Have any findings/waivers expired or been revoked?
- Has the artifact changed since it was scanned?

A missing mandatory report is not equivalent to having zero findings. It represents insufficient evidence.

## 5. Building Decision Policies

### Deny-by-default for mandatory gates

Policy must explicitly state allow and deny conditions. If a mandatory condition is not proven, the pipeline must not infer that it passed.

Examples:

- Valid scan results exist and do not exceed threshold: may continue.
- Findings require review and no owner decision exists yet: pause.
- Prohibited findings or invalid artifact signature: block.
- Scanner unreachable and the gate is mandatory: pause or block per SLA; do not continue.
- Scanner marked advisory by policy: log warning and continue within the approved advisory scope.

### Classify findings by severity and context

Decisions should not rest solely on a single severity number. Consider:

- Severity level.
- Exploitability and exploit maturity.
- Whether the artifact contains the affected component.
- Whether the component is reachable/exposed at runtime.
- The environment and privileges held by the application.
- Availability of patches or mitigations.
- Organizational policy, regulations, or SLAs.

Example matrix:

| Finding/context | Reference decision |
|---|---|
| Critical with confirmed exploit affecting production artifact | BLOCK |
| High, exploitable, no mitigation available | BLOCK or PAUSE per policy |
| Medium requiring owner impact assessment | PAUSE |
| Low with remediation plan within SLA | CONTINUE with tracking if policy allows |
| False positive finding with evidence and valid waiver | CONTINUE within waiver scope |
| Scanner failed to complete on a mandatory gate | PAUSE or BLOCK, never treat as clean |
| Scan report belongs to a different digest | BLOCK |
| Advisory result from a non-mandatory gate | CONTINUE with warning |

This is a design example; actual thresholds must follow organizational risk appetite and requirements. Do not allow individual teams to lower thresholds for production releases without governance.

### Policies must be versioned and owned

Each policy must have:

- ID and version.
- Accountable owner.
- Applicable scope: repository, workflow, artifact type, and environment.
- Required evidence.
- Thresholds and reason codes.
- Behavior on error, timeout, or missing data.
- Approval/waiver rules.
- Effective date and review date.
- Test cases for expected decisions.

Policy changes require review and testing before enforcement. Record the policy version in every decision record to explain why an artifact was allowed or blocked at that point in time.

## 6. Behavior When Scanners or Supporting Services Fail

### Distinguish evaluator errors from findings

Technical failures may include:

- Scanner fails to start or crashes.
- Registry API is unreachable.
- Scanner credentials expired.
- Returned output has a schema error.
- Queue is overloaded or job times out.
- An advisory/database source fails to update.
- Policy service or identity provider is unavailable.

These conditions do not prove the artifact is clean. The gate must specify whether each dependency is mandatory or advisory and define behavior when that dependency fails.

### Controlled fail-closed behavior

For mandatory gates before release or production, evaluator errors must not become CONTINUE. Depending on recoverability, the gate can:

- PAUSE to retry within limits or wait for service recovery.
- BLOCK if the SLA expires, evidence cannot be obtained, or evaluator integrity is suspect.
- Use cached evidence only when policy explicitly allows it, it is still valid, and the subject digest matches.

Fail-closed does not mean every error immediately hard-blocks. The pipeline can pause to allow service recovery, while granting no downstream permissions during that time.

### Retries must be bounded and idempotent

Retries are appropriate only for potentially transient failures. Requirements include:

- Bounded attempt count and backoff.
- Correlation ID linking attempts.
- Idempotency keys for operations with side effects.
- No duplicate approval requests or release events created.
- No subject changes across retry attempts.
- Re-checking freshness and digest after retry.

Do not retry infinitely, which stalls the pipeline or overloads the scanner. Once the retry budget is exhausted, transition to PAUSE or BLOCK per policy.

### When recent evidence can be used

Use prior evidence only when policy clearly specifies:

- Evidence is bound to the exact digest.
- Scanner and policy versions remain acceptable.
- Freshness window has not expired.
- No advisory update or new event forces a rescan.
- No changes occurred in source/materials or revocation status.
- Evidence is stored from a source with integrity protection and auditability.

Do not reuse scan results from a previous version for a new artifact simply because the package name is the same.

## 7. Continue Conditions (CONTINUE)

### Only continue when all mandatory gates pass

Before allowing downstream jobs to run, verify:

1. Subject identity still matches the artifact being processed.
2. All mandatory evidence exists and is verifiable.
3. Policy version applies to the right repository, workflow, and environment.
4. No unresolved blocking findings exist.
5. Any waivers/exceptions are valid and within scope.
6. Required approvals are bound to the current subject.
7. The artifact has not been quarantined, revoked, or modified.
8. Downstream actions receive only least-privilege permissions.

Passing a gate does not mean all risks have disappeared. It only proves that the policy-defined conditions were satisfied at evaluation time.

### Conditional continue and advisory findings

If the organization allows continuing with low or advisory findings, explicitly record:

- Finding ID and severity.
- Remediation owner.
- Deadline/SLA.
- Mitigations.
- Authorizing policy clause.
- Permitted gate/environment.

Do not use a generic pass state to hide open findings. Downstream consumers and release records must be able to trace accompanying conditions.

### Issue permissions just in time

After CONTINUE, issue tokens or permissions for the next step with narrow scope and short lifetime. For example, passing a release gate only permits the promotion service to read the candidate and write to the release repository; it does not need permission to delete packages or modify registry policies.

If the pipeline pauses after continue but before deploy, credentials should not persist indefinitely. Re-issue them after resume and re-verify that the decision remains valid.

## 8. Pause Conditions (PAUSE)

### Valid reasons to pause

- Waiting for a production approver.
- Waiting for mandatory scans or tests to finish.
- Waiting for a supporting system to recover.
- Waiting for an owner to confirm a finding or exception.
- Waiting for a change window, freeze lift, or maintenance window.
- Waiting for the environment to meet health/capacity prerequisites.
- Waiting for evidence to be signed or fully replicated.

Every pause needs a reason code, owner, deadline, and next action. Do not allow indefinite pauses without an accountable owner.

### Manual approvals must bind to the subject

An approval request should display:

- Artifact digest and package/version.
- Source revision and workflow run.
- Scan/provenance summary.
- Active findings and applied waivers.
- Target environment.
- Deployment configuration revision.
- Change ticket and rollback plan.
- Policy version and approval expiration.

Approvers need to know exactly what content is being authorized for deployment. Do not approve an entire branch or tag generically without locking the digest.

### Resume must re-evaluate

When a pipeline resumes:

- Verify the artifact digest has not changed.
- Check that evidence has not expired.
- Verify the approval is still valid, matches the environment, and falls within the approver's scope.
- Check the policy version and revoke/quarantine status.
- Check current change window/freeze/health conditions.
- Re-run evaluators required by policy.

If any condition has changed, transition back to RUNNING to re-evaluate or BLOCK. Do not automatically turn PAUSE into CONTINUE simply because a user clicked resume.

### Timeouts and expiration

Set expiration limits for:

- Approval requests.
- Scan/evidence waits.
- Change windows.
- Exceptions/waivers.
- Gate decisions.
- Tokens issued after a gate.

On timeout, transition to EXPIRED or BLOCK/PAUSE per policy and record the reason. Never treat timeout as a pass. If proceeding is still required after expiration, create a new request and re-verify evidence.

## 9. Block Conditions (BLOCK)

### Block on policy violations or integrity loss

Conditions that typically require blocking:

- Artifact digest differs from the subject of provenance, signature, SBOM, or scans.
- Provenance is missing or records an untrusted builder/source/workflow.
- Signature is invalid, signer is unauthorized, or trust root is revoked.
- Findings exceed mandatory thresholds.
- Secrets are detected in the artifact or release output.
- License violates policy without a waiver.
- Artifact is quarantined/revoked.
- Source or workflow does not meet release criteria.
- Approval is missing, bound to the wrong subject, or expired.
- Indicators of runner, signing service, or credential compromise.
- Deployment target or action exceeds permitted scope.

### Blocks must provide reason and remediation path

A block result should provide:

- Reason code and policy clause.
- Subject digest/revision.
- Evidence that triggered the decision.
- Timestamp and evaluator identity.
- Assigned remediation owner.
- Conditions required to re-run.
- Whether a new candidate build is needed or only additional evidence.

Do not expose secret values or sensitive data in error messages. Provide enough information to fix the issue while keeping logs and UI safe.

### Do not manually re-open a blocked gate

If blocked because the artifact changed, do not clear the block status and continue with the same tag. Build a new candidate or re-verify the exact subject through the proper process. If blocked due to a false positive, handle it through an authorized, time-bound, audited waiver; do not edit scanner reports directly.

## 10. Controlled Exceptions and Waivers

### Waivers are not blanket bypasses

A waiver permits a specific finding or condition to be handled outside normal policy within a defined scope. It must not disable the entire security gate.

A waiver must specify:

- Specific finding/policy ID.
- Artifact digest or source revision.
- Repository, workflow, and environment.
- Business justification and risk assessment.
- Compensating controls/mitigations.
- Risk-accepting owner.
- Independent approver if required.
- Creation and expiration timestamps.
- Revocation or closure conditions.

Do not create waivers scoped solely to a package name or branch if contents can change. A new digest requires re-evaluation.

### Separate requester and approver

Developers may request waivers but should not self-approve exceptions for production when policy requires separation of duties. The approver must hold appropriate authority and should not be the same principal that built the artifact or modified the policy.

For emergency exceptions, use a break-glass process with MFA, short expiration, dedicated audit trail, and mandatory post-incident review.

### Expired or revoked waivers

The gate must evaluate waivers at decision time, not only at creation time. If a waiver expires, is revoked, or no longer matches the digest/environment, the finding reverts to blocking. Retain waiver history and related decisions so auditors know which exceptions applied to which deployments.

## 11. Gates by Stage and Risk Type

### Source gate

Before building:

- Source revision must be identified by commit.
- Workflow definitions and reusable workflows must be trusted.
- Required reviews and branch protections must pass.
- Pull requests from forks must not receive release credentials.
- Secret scanning and source policy checks must pass.
- Submodules/actions/dependency sources must be pinned per policy.

### Build gate

Before publishing a candidate:

- Builder identity is on the allowlist.
- Runner image and toolchain meet the baseline.
- Materials and dependencies have verifiable origins.
- Build does not use out-of-scope credentials.
- Artifact digest is computed and verified after upload.
- Provenance and SBOM bind to the exact digest.

### Artifact/release gate

Before promotion:

- Signature and provenance are valid.
- Scan and test evidence are fresh and match the digest.
- No blocking findings exist.
- License/compliance checks pass.
- Artifact is not revoked/quarantined.
- Approval is bound to the digest and release context.

### Deployment gate

Before deploying:

- Artifact digest matches the release record.
- Environment approval and change window are valid.
- Deployment configuration is reviewed.
- Workload identity holds environment-appropriate permissions.
- Rollback plan and health checks are ready.
- Target cluster/account/namespace is on the allowlist.

### Post-deployment gate

After deploying:

- Health checks, smoke tests, and rollout status pass.
- Runtime digest is reconciled against the approved digest.
- Drift or image substitution is detected.
- Audit record is updated.
- If post-deploy checks fail, halt rollout, pause, or roll back per policy.

Do not rely solely on pre-deploy gates. An API-level deployment success does not prove that runtime is running the exact digest or meeting health policies.

## 12. Enforcing Gates in Workflows and Control Planes

### Do not let a workflow self-approve

Workflow files can be modified by untrusted source revisions. Critical gates require enforcement at the control plane or an independent service:

- Runner group authorization.
- Environment protection.
- Required status/checks from a trusted service.
- Policy engine verifying identity and artifact digest.
- Secret broker issuing credentials only after the gate passes.
- Registry accepting publishes only from the release principal.
- Admission controller verifying image digest/provenance before execution.

In-workflow conditions can help orchestrate execution, but they must not be the sole layer protecting production secrets or deploy permissions.

### Control all entry points to the same resource

An application may be deployed through multiple workflows, repositories, or tools. If only one pipeline has a gate, another deploy path can bypass policy.

Inventory all entry points:

- Main CI workflow.
- Manual workflow/dispatch.
- Release automation.
- GitOps controller.
- Deployment API/CLI.
- Scheduled jobs.
- Break-glass process.
- External integrations or service accounts.

Apply the same policy where permissions are granted or at the admission boundary. Do not let a secondary service account deploy directly without meeting the same conditions.

### Gates must protect DAGs and fan-in

In pipelines with parallel branches, a release gate must wait for all mandatory results. Do not let one passing branch advance the pipeline while a scan or test branch is still pending/failed.

If a stage produces multiple artifacts, each subject needs its own evidence. If a deployment spans multiple images or charts, the gate must verify the entire list of deployed digests.

### Prevent TOCTOU after the gate

A race condition can occur when a gate checks a tag and that tag is overwritten before deployment. Mitigations:

- Pin the digest before the gate runs.
- Store the digest in the decision record.
- Have the deploy job pull by that digest.
- Configure the release registry to disallow overwrites or arbitrary alias moves.
- Revalidate the digest immediately before executing privileged actions.
- Do not re-read the subject from a mutable variable after the gate.

If the artifact changes, the gate result becomes invalid.

## 13. Decision Policy Example

### Decision table

| Condition | Decision | Next action |
|---|---|---|
| All required scans pass, provenance valid, approvals sufficient | CONTINUE | Grant permissions for the next stage |
| Waiting for production approver | PAUSE | Hold candidate, wait for approval |
| Required scanner times out with retry budget remaining | PAUSE | Bounded retry, grant no permissions |
| Required scanner exhausts retry budget | BLOCK or PAUSE per SLA | Log error, await resolution or close gate |
| Artifact digest mismatches provenance | BLOCK | Quarantine, investigate, produce valid candidate |
| Finding exceeds threshold without waiver | BLOCK | Remediate finding, rescan |
| Finding has valid waiver matching digest | CONTINUE conditionally | Record waiver and track SLA |
| Non-mandatory advisory scanner fails | CONTINUE with warning | Clearly record missing advisory data |
| Approval expired | PAUSE/EXPIRED | Request new approval |
| Artifact revoked after passing | BLOCK | Prevent promotion/deploy and handle incident |

### Policy pseudocode

```text
decision = BLOCK

if subject_digest is missing:
    decision = BLOCK
elif required_evidence is incomplete:
    decision = PAUSE
elif evaluator_error and gate_is_required:
    decision = PAUSE
elif signature_invalid or provenance_subject_mismatch:
    decision = BLOCK
elif artifact_is_revoked or quarantined:
    decision = BLOCK
elif blocking_findings_exist and no_valid_waiver:
    decision = BLOCK
elif required_approval_missing:
    decision = PAUSE
elif evidence_is_stale:
    decision = PAUSE
else:
    decision = CONTINUE

record(decision, subject_digest, policy_version, evidence_refs, reason_codes)
```

This is illustrative logic. Real policies must define explicit precedence when multiple conditions occur simultaneously—for example, an artifact missing approval that also has an invalid signature must result in BLOCK, not merely PAUSE. Reason-code classification must preserve all important findings even though the final decision is a single state.

### Decision precedence

A useful precedence order:

1. BLOCK if there is an integrity violation, revocation, or prohibited policy condition.
2. PAUSE if evidence is missing, approval is pending, or an evaluator is temporarily unavailable.
3. CONTINUE only when all mandatory conditions pass.
4. SKIPPED only when policy determines the gate is not applicable.
5. ERROR must never auto-convert to pass; map according to defined failure behavior.

When multiple errors exist, store the full list of reason codes. The final decision must not obscure higher-risk causes.

## 14. Gate Auditing, Observability, and Reporting

### Required decision record fields

Each evaluation must record:

- Gate ID and policy ID/version.
- Pipeline run, job, and workflow definition.
- Repository, source revision, and actor.
- Artifact/deployment subject digest.
- Evidence references, digests, and timestamps.
- Evaluator identity and tool version.
- Decision: CONTINUE, PAUSE, BLOCK, ERROR, or SKIPPED.
- Reason codes and policy clauses.
- Approval/waiver references and expirations.
- Start/end timestamps and correlation ID.
- Downstream actions granted or denied.

Store records outside the runner and protect them from modification/deletion by the evaluated job. Never log tokens, private keys, or secret values.

### Operational metrics

Track:

- Pass/pause/block rates by gate and repository.
- Approval wait times.
- Scanner timeouts/errors and retry counts.
- Findings by severity and age.
- Open, soon-to-expire, and overdue waivers.
- Bypass/break-glass counts.
- Artifacts revoked after passing.
- Rate of promotions/deployments using pinned digests.
- Gate skip rates and reasons.

Metrics help detect overly slow gates, overly broad policies, or waiver abuse. Do not optimize solely for pass rate; the goal is accurate, auditable decisions.

### Essential alerts

- A mandatory gate is skipped or an evaluator fails to run.
- ERROR/timeout is mapped to CONTINUE.
- An approval is created by an invalid principal.
- A waiver is overdue or applied to the wrong digest.
- An artifact changes after the gate.
- A deploy path bypasses a required gate.
- A gate policy is modified without review.
- Break-glass is used or production permissions are granted out-of-band.

## 15. Incident Response When a Gate Decides Incorrectly

### When a pipeline continues erroneously

If an artifact was allowed through when it should have been blocked:

1. Halt further promotion and deployment.
2. Identify the digest, environments, and consumers that received the artifact.
3. Revoke downstream credentials if still valid.
4. Quarantine the artifact and related evidence.
5. Inspect policy version, evaluator output, and decision records.
6. Determine whether the error stemmed from missing evidence, wrong thresholds, bypass, or a race condition.
7. Assess active deployments; roll back or redeploy per incident policy.
8. Fix the policy and add regression tests.
9. Verify all other deploy paths enforce the updated policy.
10. Document blast radius and approve incident closure.

### When a pipeline is blocked erroneously

False positives or evaluator errors can cause disruption. Handle them by:

- Preserving existing evidence and decision records.
- Verifying the subject digest and tool output.
- Having an authorized owner/approver validate the finding or exception.
- Using a scoped, time-bound waiver if policy permits.
- Never editing scan reports directly or deleting audit events.
- Updating rules/tests if the policy itself is genuinely wrong.
- Re-running the gate with an approved policy version.

Do not create long-lived bypasses to work around a single scanner error.

### When a gate service is compromised

If a policy engine, scanner service, signing service, or approval system shows signs of compromise:

- Pause gates/deployments that depend on that service.
- Revoke associated identities/tokens.
- Preserve logs and evidence outside the affected system.
- Identify the time window during which decisions cannot be trusted.
- Review artifacts allowed during that window.
- Re-verify using an independent verifier or trust root.
- Restore the service from verified configurations/images.
- Update policies and change-control procedures.

## 16. Example: Release Gate Before Granting Production Access

Suppose a candidate image has been built and scanned. The pipeline must decide whether to permit promotion and production deployment.

Workflow:

1. Fetch the artifact by digest, not by mutable tag.
2. Verify signature and provenance subject digest.
3. Verify builder identity, source revision, and workflow definition.
4. Verify the SBOM and scan reports reference the same digest.
5. Evaluate findings against thresholds and active waivers.
6. Verify the artifact is not revoked/quarantined.
7. Check production approval, change record, and maintenance window.
8. If approval is missing, transition to PAUSE and grant no production credentials.
9. Once approval arrives, verify the approver, expiration, environment, and digest, then re-evaluate the gate.
10. If all conditions pass, record CONTINUE and issue a short-lived production workload identity.
11. The deploy job uses the approved digest.
12. Record the deployment and run the post-deployment health gate.
13. If the digest or evidence changes before deploy, BLOCK and require re-evaluation.

Flow diagram:

```mermaid
flowchart TD
    START["Candidate artifact + digest"] --> EVID["Collect provenance, signature, scan and test evidence"]
    EVID --> CHECK{"Evidence complete and valid?"}
    CHECK -->|No, can be obtained| PAUSE["PAUSE: wait or retry"]
    CHECK -->|Integrity/policy violation| BLOCK["BLOCK: quarantine and remediate"]
    CHECK -->|Yes| FIND{"Blocking finding?"}
    FIND -->|Yes, no valid waiver| BLOCK
    FIND -->|Needs owner decision| PAUSE
    FIND -->|No| APPROVAL{"Required approval present?"}
    APPROVAL -->|No| PAUSE
    APPROVAL -->|Yes| RECHECK["Revalidate digest, freshness and policy"]
    RECHECK -->|Changed or expired| BLOCK
    RECHECK -->|Still valid| CONTINUE["CONTINUE: issue scoped production identity"]
    CONTINUE --> DEPLOY["Deploy pinned digest"]
    DEPLOY --> POST["Post-deployment health gate"]
```

If approval does not arrive before timeout, the gate expires and does not auto-deploy. To proceed afterward, create a new approval and re-evaluate evidence under current policy.

## 17. Testing Security Gates

Test policies like source code. Every rule needs corresponding pass, pause, block, error, and expiration test cases.

| Test scenario | Expected outcome |
|---|---|
| All mandatory evidence valid and matching digest | CONTINUE |
| Missing mandatory scan report | PAUSE or BLOCK per policy, never CONTINUE |
| Scanner timeout | Bounded PAUSE/retry, or BLOCK upon SLA expiration |
| Advisory scanner failure | CONTINUE with warning if policy permits |
| Invalid signature | BLOCK |
| Signer not on allowlist | BLOCK |
| Provenance subject digest differs from artifact | BLOCK |
| Finding exceeds threshold without waiver | BLOCK |
| Finding has valid waiver matching digest and unexpired | Conditional CONTINUE |
| Expired waiver | BLOCK or PAUSE for new decision |
| Missing approval | PAUSE |
| Approval for wrong environment or wrong digest | BLOCK |
| Artifact revoked after gate pass | BLOCK and revoke downstream permissions |
| Tag moved after scan | Digest revalidation detects mismatch, BLOCK |
| Policy engine unavailable | Grant no permissions; PAUSE/BLOCK per policy |
| Retry generates duplicate promotion request | Idempotency prevents duplicate side effects |
| Gate skipped via alternative workflow branch | Control plane/admission policy denies |
| Job attempts to self-write CONTINUE decision | Service identity/policy blocks |
| Evidence stale on resume | Re-evaluate, do not auto-CONTINUE |
| Post-deployment health check fails | Halt rollout or roll back per policy |

### Acceptance criteria

- The three decisions CONTINUE, PAUSE, and BLOCK have clear semantics.
- Mandatory gates do not fail open on evaluator error or missing evidence.
- Subjects are identified by immutable digests/revisions.
- Evidence has clearly linked source, freshness, signature, and subject.
- Policies have owners, versions, scopes, and test cases.
- Timeouts, retries, and resumes have bounds, idempotency, and revalidation.
- Approvals/waivers bind to digest, environment, owner, and expiration.
- Downstream credentials are issued only after CONTINUE and with minimal scope.
- Every deployment or promotion path passes through an enforcement point.
- Decision records and audit logs are independently retrievable.
- Pass, pause, block, error, stale, and bypass cases are all tested.

## 18. Review Checklist for Continue, Pause, or Block Conditions

- [ ] Gate subject is identified by commit, digest, or deployment config revision.
- [ ] Mandatory evidence and evidence issuers are listed.
- [ ] CONTINUE occurs only when all mandatory conditions pass.
- [ ] PAUSE preserves the subject and grants no downstream permissions.
- [ ] BLOCK includes a reason code, owner, and remediation path.
- [ ] ERROR/timeout/missing data is never mapped to pass.
- [ ] Retries have limits, backoff, and idempotency.
- [ ] Resume re-checks digest, freshness, policy, and approval.
- [ ] Gate policy has a version, owner, scope, and review date.
- [ ] Risk-based thresholds and waivers have explicit scope/expiration.
- [ ] Manual approvals bind to a specific digest and environment.
- [ ] Waivers are independently approved and revocable.
- [ ] Control plane/admission boundary enforces gates outside untrusted workflows.
- [ ] All DAG branches and deploy paths must traverse the corresponding gates.
- [ ] Artifacts are pinned by digest to prevent post-gate TOCTOU.
- [ ] Downstream identities are issued only after a valid decision.
- [ ] Audit records store evidence, policy version, decision, principal, and timestamp.
- [ ] Alerts exist for bypasses, fail-open events, overdue waivers, and artifact changes.
- [ ] Pass, pause, block, error, timeout, stale evidence, and recovery paths are tested.

Conditions to continue, pause, or block a pipeline must be defined as enforceable, auditable policy. CONTINUE grants permissions only when valid evidence binds to the exact subject; PAUSE holds the pipeline at a safe boundary pending resolution; BLOCK prevents artifacts or changes violating policy from advancing. When evaluators fail closed, approvals/waivers are constrained, every deployment path goes through an enforcement point, and decision records are durably stored, security gates become a reliable control mechanism across CI/CD.
