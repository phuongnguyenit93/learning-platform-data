# Prioritizing Root Cause Remediation Over Adding Manual Approval Steps

When a CI/CD pipeline suffers a security incident or repeatedly releases non-compliant artifacts, a common reaction is to add another approval step, require more sign-offs, or route more decisions to human operators. This approach can help during containment, yet if the root cause lies in overly broad permissions, unenforced trust boundaries, artifacts not identified by digest, or a fail-open policy engine, adding another button-clicker only creates extra steps without eliminating the error-enabling condition.

Effective improvement begins by reconstructing what happened from evidence, identifying the mechanism that allowed the incident to occur, and examining why existing controls failed to prevent or detect it. Next, the organization prioritizes design, configuration, and automation changes to remove the cause or reduce recurrence likelihood. Manual approvals still have a role for risk decisions, high-privilege changes, and bounded exceptions; they should not replace controls that can be enforced automatically and consistently.

This lesson guides prioritizing root-cause remediation in pipeline security. It covers distinguishing symptoms from causes, collecting evidence, analyzing causal chains, assessing control quality, selecting technical solutions, determining when approval is needed, rolling out changes safely, and measuring outcomes. The goal is reducing real risk, reducing recurring errors, and making the secure release path the default behavior.

## Learning Objectives

After this lesson, learners can:

- Distinguish symptom, trigger, contributing factor, root cause, and control gap.
- Use evidence to reconstruct a causal chain for a CI/CD incident or finding.
- Analyze causes at the architecture, policy, identity, runner, artifact, and operational levels.
- Recognize when adding manual approvals treats only symptoms.
- Prioritize solutions that eliminate error conditions and enforce at trust boundaries.
- Turn findings into remediations with owners, acceptance criteria, and tests.
- Combine automation with independent review for high-risk decisions.
- Roll out changes in phases, monitor drift, and maintain rollback plans.
- Measure effectiveness via outcomes and leading indicators rather than approval step counts.
- Update threat models, policies, runbooks, and inventories after improvements.

## 1. Why Adding Approvals Does Not Automatically Make Pipelines Safer

### Approval Is Only a Decision, Not a Technical Boundary

An approval can confirm that an authorized person reviewed a change. However, if the system does not lock the approved content, verify the executor's privileges, or check the current state, approval may fail to govern the actual action.

Examples:

- A reviewer inspects manifest A, but the pipeline applies manifest B after a values file changes.
- An approver signs off on an image tag, yet the registry tag already points to a different digest.
- A reviewer approves a workflow, then new commits are pushed to the pull request while the approval persists.
- A release manager clicks approve, while the runner still holds credentials with out-of-scope deploy privileges.
- A waiver is granted without expiry enforcement, so it persists indefinitely.
- A scanner fails, yet the job continues passing; adding a final pipeline approver does not guarantee the scanner ran.

In these scenarios, the problem lies in binding, enforcement, identity, or evidence. Adding approvals without fixing those conditions does not guarantee controlled execution.

### Cost and Risk of Manual Gates

Every manual step introduces wait time, context switching, and dependency on on-duty personnel. If approval requests fire too frequently, reviewers may rubber-stamp them without reading evidence. When pipelines generate many minor exceptions, approvers get overloaded and critical decisions blend into routine requests.

Manual gates can also create:

- Long queues and release delays.
- Repeated approvals for the same content.
- Inconsistent decisions across teams or shifts.
- Out-of-process bypasses under tight deadlines.
- Ambiguous accountability between approver and executor.
- Audit records listing an approver's name while missing subject, scope, and policy.
- False confidence that human review equates to reduced risk.

This is not an argument to remove all approvals. It is a reason to use approvals only when decisions require human judgment or risk authority, while automating checks determinable by policy.

### When Manual Approval Is Truly Needed

Human approval is appropriate when:

- Residual risk requires acceptance by a risk owner.
- Changes impact trust roots, production IAM, or signing authority.
- Actions are hard to reverse or carry major business impact.
- Temporary exceptions exist requiring an authority to evaluate compensating controls.
- Evidence includes qualitative factors not yet assessable automatically.
- Changes fall outside the pre-approved baseline.

Even when approval is required, the system must still bind approval to payload, verify authority and expiry, restrict the executor, and record audits. Approval is one link in the control chain, not a replacement for the rest.

## 2. Distinguish Symptom, Trigger, and Root Cause

### Concepts to Separate

- **Symptom:** what is observed, e.g., a release is blocked or the wrong artifact is deployed.
- **Trigger:** the initiating event, e.g., a registry tag is moved.
- **Contributing factor:** a condition making the incident easier or increasing impact, e.g., broad overwrite permissions.
- **Root cause:** an underlying condition in design or operations allowing the event chain to produce the outcome.
- **Control gap:** a missing, misplaced, non-functional, or unevidenced control.
- **Detection gap:** a necessary signal not logged, alerted on, or handled in time.
- **Recovery gap:** the organization cannot restore a trusted state or determine blast radius.

Not every incident has a single root cause. Multiple causes may need to be addressed together. Avoid picking a cause too close to the final action merely to close a report quickly.

### Example Causal Chain

Suppose a pipeline deploys an unapproved artifact:

1. The registry allows a release tag to be overwritten.
2. The scan report references digest A.
3. The deployment manifest references a mutable tag.
4. Post-scan, the tag is moved to digest B.
5. The deployment controller pulls digest B.
6. The deployment gate checks only tag/version and approval ID.
7. Audits record only package version, not runtime digest.

The symptom is that an unapproved artifact ran. The trigger is tag movement. Causes and control gaps include missing immutability policy, digest not bound across stages, gate checking the wrong subject, and incomplete audit data. Adding a manager approval step does not resolve these mechanisms. Appropriate remediation is pinning digests, blocking overwrites, verifying digests at promotion/deployment, and recording runtime digests.

### Do Not Confuse Individual Behavior with Systemic Causes

Conclusions like “the operator forgot to check the tag” do not explain why the system allowed deployment without digest verification. Ask:

- Why did the operator have to remember to check manually?
- Why did the deployment API not verify the subject itself?
- Why did the UI not show the scanned digest alongside the pending deployment digest?
- Why did the operator's role permit bypassing the gate?
- Why did tests not cover tag movement?
- Why were audits insufficient to detect it?

Analysis must drive design or process changes to reduce recurrence, not merely remind staff to be more careful.

## 3. Collect Evidence Before Choosing Remediation

### Reconstruct the Timeline

Gather data from independent systems:

- Source control: commits, pull requests, reviewers, branch rules, and workflow revisions.
- CI orchestrator: run/job IDs, triggers, runner assignments, token issuance, and gate results.
- Runner: image digests, job execution, workspace/cache metadata, and network events.
- IAM: principals, roles, trust conditions, token issuance, permission changes, and revocations.
- Secret manager: secret references, consumers, access events, and rotations.
- Registry: pushes/pulls, digests, tag movements, overwrites, and deletes.
- Scanner/verifier: subject digests, tool versions, database versions, and decisions.
- Approval service: approvers, authorities, payload digests, expiries, and revocations.
- Deployment platform: plan digests, targets, executors, actual resource diffs, and runtime digests.
- Audit/observability: correlation IDs, timestamps, alerts, and incident timelines.

Normalize timestamps to UTC, keep original timestamps, and note known clock skew. Link events via run ID, job ID, request ID, artifact digest, and execution ID.

### Mark Confidence and Gaps

Each finding should clearly record:

- Confirmed: direct evidence with clear source.
- Strongly supported: multiple independent sources align.
- Possible: plausible hypothesis lacking full confirmation.
- Unknown: missing logs or coverage.
- Disproven: credible evidence refutes the hypothesis.

Do not interpret absence of logs as evidence that an action did not occur. Document retention limits, unavailable sources, and unobservable time windows.

### Separate Facts from Interpretations

A useful table:

| Evidenced fact | Interpretation | What to verify |
|---|---|---|
| Tag pointed to digest B after scan | Artifact may have been swapped | Which actor/identity moved the tag? |
| Deployment record lacks digest | Cannot reconcile runtime | Is there another runtime inventory source? |
| Job held a write token | Job had publish capability | Which resources did the token target? |
| Gate recorded pass | Policy engine returned pass | Does evidence subject match artifact? |
| Waiver lacks expiry | Exception may persist long-term | Is there an external control to revoke it? |

Remediation should rest on confirmed facts and the risk of unknowns, not unchecked assumptions.

## 4. Systematic Causal Chain Analysis

### Using 5 Whys Properly

5 Whys helps trace underlying conditions, though it is not an exercise forcing exactly five questions. Every answer must rest on evidence.

Example:

- Why did the release use a different artifact from the scanned one? Because deployment pulled a mutable tag.
- Why did deployment use a tag? Because manifests were generated from a version string.
- Why was no digest used? Because the pipeline did not pass the digest from build to deployment.
- Why was there no digest check? Because the deployment API checked only the release approval ID.
- Why did the API not enforce it? Because security requirements did not mandate binding artifact identity at the deployment boundary.

Actionable causes may include missing requirements, missing enforcement, and missing tests. “Reminding teams to use digests” is insufficient if the system still accepts tags.

### Use Fault Trees or Causal Graphs for Multi-Branch Incidents

An incident may simultaneously require:

- A job running untrusted code.
- The job receiving credentials with artifact write access.
- Shared runner state.
- An artifact promoted without provenance checks.

Conditions can be modeled with AND/OR gates to identify sufficient paths to impact. Check alternative paths and whether controls can be bypassed.

### Analyze Control Failures

For each control, classify:

| Gap type | Description | Example |
|---|---|---|
| Design | Control does not cover the threat | Gate does not bind digest |
| Placement | Control sits at the wrong trust boundary | Scans only in CI, not verified at deploy |
| Implementation | Control exists in design but is not implemented | Workflow does not call verifier |
| Configuration | Rule is configured too broadly | OIDC subject wildcard |
| Operation | Control fails to run or errors pass | Scanner timeout still passes |
| Coverage | Alternative path bypasses control | Direct CLI deployment |
| Evidence | Cannot prove control ran | Logs omit subject digest |
| Ownership | No owner handles drift | Stale policy never reviewed |
| Recovery | Fails to revoke or restore trust | Token remains valid post-incident |

### Look for Latent Conditions

Beyond immediate errors, examine:

- Incentives and deadlines creating pressure to bypass.
- Processes generating excessive false positives.
- Tools lacking suitable APIs or automation.
- Permissions granted per team rather than per job.
- Shared services lacking clear ownership.
- Tests covering only happy paths.
- Audits failing to link source, artifact, and deployment.
- Exceptions auto-renewing.
- Runbooks requiring manual steps infeasible during incidents.

Latent conditions often explain why the same class of failure recurs across many repositories.

## 5. Select Remediation by Cause-Elimination Leverage

### Solution Priority Order

Prioritize changes by their ability to eliminate or block error-enabling conditions:

1. Eliminate unnecessary capabilities.
2. Restrict privileges and separate trust boundaries.
3. Enforce policies where side effects occur.
4. Automate input and evidence verification.
5. Improve observability and detection.
6. Standardize processes and runbooks.
7. Add manual review/approval where judgment or residual risk remains.

This is an order for evaluating options, not a rigid mechanical rule. An incident may require temporary containment and manual approval while technical remediation is built.

### Eliminate Capabilities

Examples:

- Remove deploy privileges from build jobs.
- Drop long-lived credentials in favor of short-lived workload identities.
- Eliminate persistent runners for jobs from forks.
- Block overwriting release artifacts.
- Remove direct deployment paths that bypass gates.
- Remove integrations with no active consumers.
- Strip admin privileges from publisher identities.

Eliminating a capability reduces attack surface more strongly than asking operators to confirm they will not use it.

### Enforce at Trust Boundaries

Place controls where the system transitions from one trust context to another:

- SCM enforces reviews and protected branches.
- CI control plane verifies workflows/refs and permissions.
- Credential broker verifies identity claims, audiences, and scopes.
- Registry enforces immutable digests and publisher policies.
- Signing service verifies builder/provenance.
- Promotion service validates candidates and approvals.
- Deployment API/admission controller validates artifact/config digests, scopes, and policies.
- Runtime monitor checks actual state and drift.

A job inside a workflow cannot serve as the sole authority asserting that the job itself satisfied policy.

### Automate What Is Verifiable

Deterministic checks should be automated:

- Digest matches.
- Signature/provenance verification.
- Required scan presence and subject match.
- Expiry/revocation.
- Approver authority.
- Resource scope.
- Policy version compatibility.
- Token audience/subject.
- Immutable artifact state.
- Runner image baseline.
- Required audit fields.

Humans should focus on risk judgment, exception rationale, and business trade-offs.

## 6. Diagnose Common CI/CD Issues

### Exposed Secrets

Symptom: secrets appear in logs, workspaces, or untrusted jobs.

Causal questions:

- Was the secret passed to a job that did not need it?
- Did the token have overly broad scope or excessive TTL?
- Could forks/pull requests access the secret?
- Was log redaction sufficient?
- Were runners/workspaces reused?
- Can workload identity replace it?

Root remediation:

- Remove secrets from unnecessary jobs.
- Use workload identity scoped by job/ref/audience.
- Restrict token TTL and resource scope.
- Separate runner trust tiers.
- Enforce secret access at the broker.
- Add negative tests for forks and untrusted branches.
- Add auditing and revocation tests.

Adding an approval for every secret read usually fails to fix overly broad permissions or log leaks.

### Runners Reused Across Trust Tiers

Symptom: release jobs can read files or caches from prior jobs.

Causes may include persistent runners, uncleaned workspaces, shared cache namespaces, or unverified cleanup.

Root remediation:

- Separate pools by trust tier.
- Use ephemeral runners for sensitive workloads.
- Destroy workspaces and credentials post-job.
- Isolate cache namespaces and verify provenance.
- Enforce scheduling policies outside workflows.
- Test for cross-job residue and cache poisoning.

### Gates Producing False Positives or False Negatives

Symptom: teams repeatedly request waivers or critical findings go unblocked.

Investigation:

- Does the rule match the asset/context?
- Are scanner database/tool versions appropriate?
- Is evidence bound to the exact digest?
- Is severity mapping consistent?
- Does the gate fail open on scanner errors?
- Are there off-gate deployment paths?
- Do findings have owners and remediation SLAs?

Remediation:

- Fix rules and test corpora.
- Standardize policy versions.
- Define failure behavior.
- Add verifiers at the deployment boundary.
- Tune signals to reduce noise under control.
- Bind waivers to finding/digest/expiry.
- Monitor false positives/negatives via sample reviews.

Adding more approvers when scanner noise is high merely shifts workload onto humans.

### Reused Approvals

Symptom: an approval valid for an old payload is applied to a new configuration.

Remediation:

- Canonicalize payloads.
- Bind digest, scope, environment, and action.
- Invalidate when material inputs change.
- Check expiry/revocation immediately before side effects.
- Use nonces/operation IDs and anti-replay protections.
- Test mutations between approval and execution.

### Incomplete Artifact Provenance

Symptom: cannot prove an artifact was built from trusted source/workflows.

Remediation:

- Standardize builder identities and provenance formats.
- Generate attestations inside a trusted build service.
- Bind source/materials and artifact digests.
- Verify at promotion and deployment.
- Record signer trust and policy versions.
- Block releases when evidence is missing or subjects mismatch.

Do not ask a release manager to sign off manually in place of technical provenance.

## 7. Turn Findings into Verifiable Remediations

### Structure Findings Clearly

Each finding needs:

- ID and detection date.
- Asset, service, and trust boundary.
- Threat/scenario.
- Evidence and confidence.
- Symptom and impact.
- Trigger and causal chain.
- Root cause/contributing factors.
- Control gap.
- Existing compensating controls.
- Remediation options.
- Residual risk.
- Owner and target date.

Avoid vague descriptions like “strengthen pipeline security”. Descriptions must be specific enough for a reviewer to know what change closes the finding.

### Acceptance Criteria Must Describe Behavior

Avoid criteria like “updated policy” or “added approval”. Use observable behavior:

- Jobs from forks cannot obtain release identities.
- Registry rejects attempts to overwrite release digests.
- Deployment API rejects manifests whose digest differs from the approval.
- Scanner timeouts move required gates to BLOCKED.
- Expired tokens cannot execute publish/deploy operations.
- Runner instances are destroyed post-job and lose registration.
- Artifacts lacking valid provenance cannot be promoted.
- Bypass events generate alerts and complete audits.

### Tie Tests to Root Causes

Each remediation needs at least:

- Positive test: valid paths keep working.
- Negative test: dangerous behavior is denied.
- Boundary test: expiry/scope/digest conditions are tested at edges.
- Regression test: the old failure does not recur.
- Operational test: alerts, rollbacks, and runbooks function where applicable.

Do not close a finding solely because a unit test for a new function passed; verify enforcement in the real system.

## 8. When Manual Approval Is Needed

### Decisions Requiring Judgment

Manual approval fits when approvers must weigh:

- Business impact and deployment timing.
- Residual risk that cannot be eliminated immediately.
- Exceptions with compensating controls.
- Changes to trust roots or special production privileges.
- Hard-to-reverse actions.
- Legal or governance requirements demanding an accountable person.

Approvals must state rationale and conditions. Never use approvals as meaningless sign-offs where reviewers lack sufficient context.

### Checks That Should Be Automated

Do not ask approvers to visually verify computable conditions:

- Does the artifact digest match?
- Has the approval expired?
- Does the approver hold authority?
- Is the target within scope?
- Does scan/provenance evidence have the right subject?
- Does the token have the right audience?
- Does the runner image match the baseline?
- Is the policy version compatible?
- Has the artifact been revoked/quarantined?

### Design High-Quality Approvals

Provide approvers with:

- Payload digest and source revision.
- Artifact digest and provenance.
- Rendered diff/plan.
- Security gate summary and findings.
- Environment/resource scope.
- Risk statement and compensating controls.
- Expiry, rollback, and owner.
- Changes since the previous review.

Systems must reset approvals when material payloads change. Approvers should never have to hunt for evidence across tools or deduce what will be deployed.

## 9. Prioritize Remediation by Risk and Effectiveness

### Prioritization Factors

Evaluate:

- Severity and potential impact.
- Exploitability and exposure.
- Blast radius.
- Privilege level.
- Number of pipelines/services sharing the control.
- Evidence certainty.
- Ability to eliminate root causes.
- Implementation timeline and dependencies.
- Risk of regressions or availability impact.
- Rollback feasibility.

A shared platform remediation can lower risk across many services and warrants higher priority than a manual gate in a single repository.

### Compare Options

| Option | Risk reduced | Operational cost | Limitations |
|---|---|---|---|
| Add manual approval | Can increase review on one change | High and recurring | Does not self-enforce payload/permissions |
| Restrict permissions | Shrinks capabilities and blast radius | Moderate upfront | Requires accurate privilege mapping |
| Enforce at API/control plane | Blocks bypasses at execution points | Engineering investment | Requires all paths to cross boundary |
| Auto-verify digests/evidence | Cuts binding bugs and stale evidence | Low once standardized | Depends on evidence sources |
| Increase telemetry | Shortens detection/investigation | Storage cost | Does not prevent actions alone |
| Separate runners/identities | Cuts cross-trust compromise | Platform cost | Requires pool/capacity management |

Choose solutions based on cause and context. Multiple layers can be combined, while explicitly stating which layer prevents, which detects, and which supports recovery.

### Prioritize Shared Controls

Shared controls typically deliver high leverage:

- Identity brokers and permission templates.
- Runner isolation platforms.
- Registry immutability.
- Provenance/signing services.
- Policy engines and deployment admission.
- Central auditing/correlation.
- Versioned, reviewed standard reusable workflows.

Investing in shared controls avoids forcing every team to build bespoke approval steps.

## 10. Deploy Remediations Without Creating New Risks

### Phased Approach

1. Containment: restrict privileges or pause risky paths.
2. Design: define target state and acceptance criteria.
3. Test: verify positive, negative, and failure modes.
4. Pilot: apply to a representative service/runner pool.
5. Rollout: expand by cohort and monitor.
6. Verify: check effective permissions and production behavior.
7. Close: update findings, threat models, inventories, and runbooks.

Do not roll out broad policy changes without checking consumer impact and fallbacks.

### Canary and Rollback

For policy or runner changes:

- Pick canaries with representative workloads.
- Measure pre/post baselines.
- Monitor gate failures and false positives.
- Maintain explicit rollback versions.
- Audit both changes and rollbacks.
- Never roll back by permanently disabling security controls.
- If rollback reopens risk, attach compensating controls and expiries.

### Manage Compatibility

Policy changes can affect older workflows. Need to:

- Identify consumers and dependencies.
- Version policies/schemas.
- Define migration windows.
- Enforce expiries on exceptions.
- Notify owners.
- Track adoption.
- Block old versions past deadlines per policy.

### Observe Side Effects

Post-rollout, check:

- Build/release success rates.
- Gate pass/fail outcomes and reasons.
- Token issuance/denials.
- Registry accesses and digests.
- Deployment outcomes.
- Runner capacity and queue times.
- Alert quality.
- Bypass and exception counts.

If a new control blocks valid behavior, investigate rules and context; do not hastily disable the control without a risk review.

## 11. Manage Action Items and Ownership

### One Finding Can Spawn Multiple Actions

Split actions by control owner:

- Platform fixes runner isolation.
- IAM owner narrows workload trust.
- Development pins dependencies.
- Registry owner enforces immutability.
- Security updates policies/tests.
- Operations adds runtime digest verification.
- Service owner tracks risk and deadlines.

Each action has an owner, due date, dependencies, and evidence.

### Avoid Vague Actions

| Weak action | Verifiable action |
|---|---|
| Remind teams not to use broad tokens | Migrate jobs to workload identity with audience/resource scope and negative tests |
| Add an artifact check step | Deployment API compares runtime digest against approved digest |
| Strengthen workflow reviews | Require CODEOWNERS and external policy checks outside the modified workflow |
| Monitor runners better | Log runner image digest/job assignment and alert on non-ephemeral instances |
| Improve scanning | Gate verifies subject digest, tool status, and freshness |
| Train on waivers | Policy engine auto-rejects expired/revoked waivers |

Training helps, but never replaces design fixes when mistakes can be prevented through enforcement.

### Closure Criteria

Close findings only when:

- Root causes are resolved or residual risk is accepted by proper authority.
- Controls are deployed at the right boundaries.
- Positive/negative tests pass.
- Effective permissions are verified.
- Evidence is stored and linked.
- Owners and runbooks are updated.
- Drift monitoring is enabled.
- Independent reviewers confirm where required by risk tier.

## 12. Measure Improvement Effectiveness

### Measure Outcomes Instead of Step Counts

Useful outcomes:

- Rate of incidents/findings recurring from the same root cause.
- Number of remaining bypass paths.
- Percentage of deployed artifacts with valid digests/provenance.
- Percentage of privileged identities with proper scope/TTL.
- Percentage of runners meeting the isolation baseline.
- Percentage of expired exceptions blocked on time.
- Detection and containment times.
- Percentage of remediations with negative tests.
- Percentage of audit records complete enough to reconstruct events.
- Count of excess permissions removed.

Do not treat more approvals or more completed checklists as proof of safer pipelines.

### Leading and Lagging Indicators

| Group | Metric | Meaning |
|---|---|---|
| Leading | Digest verification coverage | How many release paths verify subjects |
| Leading | Privileged identity review coverage | How many identities undergo access reviews |
| Leading | Negative test coverage | How many controls have denial tests |
| Leading | Expired exception enforcement | Whether expired waivers are blocked |
| Leading | Drift detection latency | Time to detect config drift |
| Lagging | Repeat incident rate | Whether root causes recur |
| Lagging | Unauthorized deployments | Actions outside approvals |
| Lagging | Secret exposure incidents | Exposed credentials |
| Lagging | Recovery time | Time to restore trust |
| Lagging | Release integrity incidents | Artifact/deployment mismatches |

Every metric requires a definition, data source, owner, baseline, and review cadence. Avoid comparing teams if coverage or calculation methods differ.

### Measure Side Effects

Improvements can cut risk while increasing queues or false positives. Monitor:

- Lead times and queue times.
- Build/release failure rates.
- Scanner false positives/negatives.
- Manual overrides and waivers.
- Platform availability.
- Developer toil.
- Incidents caused by control misconfiguration.

The aim is reducing risk at reasonable operational cost, not routing every failure into manual approval queues.

## 13. Update Threat Models and Policies After Remediation

### Threat Models Must Reflect New Controls

After fixing root causes:

- Update assets/actors/trust boundaries.
- Document old abuse cases and eliminated paths.
- Add new controls and enforcement points.
- Record residual risk.
- Link incidents/findings and change IDs.
- Record tests proving controls.
- Set the next review trigger.

Do not delete threats merely because a control was added. Mark them mitigated and record re-evaluation conditions.

### Policies and Standards

If remediation addresses recurring issues, standardize into:

- Secure workflow templates.
- Runner baselines.
- Workload identity policies.
- Artifact promotion policies.
- Approval schemas.
- Evidence freshness rules.
- Deployment admission policies.
- Waiver lifecycles.
- Audit requirements.

Standardization lets services adopt the same baseline without inventing extra manual approvals per repository.

### Feedback Loop

Test results, incidents, and audits must feed back into the improvement backlog. If a control fails, update test corpora and threat models; if multiple teams need the same waiver, revisit platform capabilities or policy usability.

## 14. Example: Reducing Manual Approvals by Fixing Root Permissions

An organization has many release workflows. On every deployment, release managers must approve cloud role access requests. Investigation shows build jobs and deploy jobs share a broad service account. Because the token holds production privileges, the pipeline requires human sign-off every time.

### Root-Cause Analysis

- Build jobs only need source read and candidate artifact write access.
- Deploy jobs need privileges to update a specific resource set.
- The shared service account holds privileges broader than both needs.
- Approvals are not bound to resource scopes or digests.
- Runners retain tokens for long durations.
- Audits do not distinguish build identity from deploy identity.

Adding a second approver does not narrow the token.

### Root Remediation

1. Separate build identity and deploy identity.
2. Build identity only reads source and writes to candidate namespaces.
3. Deploy identity is issued solely via a broker after gates/approvals pass.
4. Credentials carry strict audience, resource scope, and short TTLs.
5. Approvals bind artifact digest, config digest, environment, and action.
6. Deployment API enforces scope and digest.
7. Audits link approver, executor, and runtime digest.
8. Negative tests confirm build identity cannot deploy.
9. Expiry/revocation tests confirm old tokens cannot be reused.

### Outcomes to Measure

- Identities holding production privileges decrease.
- Zero build jobs receive production tokens.
- Digest-bound deployments reach target rates.
- No rise in unauthorized deployments.
- Approval queue time drops while required risk approvals remain intact.
- Negative tests run periodically and catch regressions.

The expected result is that approvals remain only for decisions truly requiring judgment, while technical privileges are enforced automatically.

## 15. Example: Reducing Repeated Waivers by Fixing Scanner Noise

A team frequently requests waivers for scanner false positives across a package group. The organization considers adding a senior approver for all waivers.

### Root-Cause Analysis

- Scanner rules fail to distinguish vendored packages from runtime packages.
- Incomplete SBOMs prevent scanners from identifying component context.
- Duplicate findings appear across multiple images.
- Owners lack a false-positive triage workflow.
- Waiver records omit finding IDs and expiries.
- Gates fail to distinguish scan unavailable from scan pass.

### Root Remediation

- Improve SBOMs and component identification.
- Version and review fixed rule/exception logic.
- Standardize deduplication and ownership.
- Issue waivers bound to finding, digest, rationale, and expiry.
- Required scanner outages transition gates to blocked.
- Add sample reviews to measure false positives/negatives.
- Auto-close waivers when artifact digests are retired or findings are fixed, per policy.

### Outcomes to Measure

- False-positive rates drop.
- Repeated waivers decline.
- Findings with assigned owners rise.
- Scan evidence subject matches increase.
- No increase in false negatives or release bypasses.
- Triage durations fall.

Adding approvers only lengthens queues if scanner noise remains unchanged.

## 16. Root-Cause Analysis and Remediation Plan Templates

### Finding Template

~~~yaml
finding:
  id: "FIND-0001"
  service: "DEVSECOPS_PIPELINE_SECURITY"
  observed_symptom: "Deployment subject differs from approved artifact"
  trigger: "Registry tag moved after scan"
  evidence_refs:
    - "registry-audit"
    - "scan-attestation"
    - "deployment-record"
  confidence: "confirmed"
  causal_chain:
    - "Release tag allowed overwrite"
    - "Deployment referenced mutable tag"
    - "Gate checked version, not digest"
  root_causes:
    - "Artifact identity not bound across scan, promotion and deployment"
  contributing_factors:
    - "Registry audit did not alert on tag movement"
  control_gaps:
    - "No digest comparison at deployment boundary"
  impact:
    assets:
      - "release-artifact"
      - "production-workload"
    environments:
      - "production"
~~~

### Remediation Template

~~~yaml
remediation:
  finding_id: "FIND-0001"
  actions:
    - id: "ACT-001"
      owner: "registry-platform"
      change: "Enforce immutable release tags"
      acceptance_criteria:
        - "Overwrite attempt is rejected"
        - "Audit records denied attempt"
      tests:
        - "release-tag-overwrite-negative-test"
      due_date: "YYYY-MM-DD"
      status: "open"
    - id: "ACT-002"
      owner: "deployment-platform"
      change: "Require approved artifact digest"
      acceptance_criteria:
        - "Deployment digest equals approval subject"
        - "Digest mismatch blocks execution"
      tests:
        - "deployment-digest-mismatch-test"
      due_date: "YYYY-MM-DD"
      status: "open"
  residual_risk:
    owner: "authorized-risk-owner"
    review_date: "YYYY-MM-DD"
~~~

Templates illustrate structure only. Replace IDs, owners, dates, and evidence references with real data; never include secrets or unnecessary sensitive details.

## 17. Checklist for Selecting Remediation

- [ ] Symptom, trigger, contributing factor, and root cause are separated.
- [ ] Causal chain has evidence and confidence levels.
- [ ] Control gaps are classified across design, placement, implementation, configuration, operation, coverage, evidence, ownership, or recovery.
- [ ] Bypass paths and trust boundaries have been checked.
- [ ] Remediation eliminates capabilities or error-enabling conditions where possible.
- [ ] Enforcement sits where side effects occur.
- [ ] Deterministic checks are automated.
- [ ] Manual approvals remain only for necessary judgment/risk acceptance.
- [ ] Approvals bind to exact payload, digest, scope, and expiry.
- [ ] Action items have owner, due date, dependencies, and acceptance criteria.
- [ ] Positive, negative, boundary, and regression tests are defined.
- [ ] Rollouts include canary, telemetry, and rollback plans.
- [ ] Effective permissions are verified after changes.
- [ ] Threat models, policies, inventories, and runbooks are updated.
- [ ] Residual risk has an owner and review date.

## 18. Checklist for Evaluating Post-Deployment Effectiveness

- [ ] Root causes are resolved or residual risk is accepted by proper authority.
- [ ] Controls operate at the right trust boundaries.
- [ ] No alternative execution paths bypass the controls.
- [ ] Negative tests prove dangerous behavior is denied.
- [ ] Positive tests confirm valid workflows continue operating.
- [ ] Tokens/identities hold only necessary privileges with appropriate TTLs.
- [ ] Artifact/configuration digests are verified across stages.
- [ ] Exception/waiver expiries and revocations are enforced.
- [ ] Audits capture enough data to reconstruct decisions and executions.
- [ ] Drift alerts and owners are assigned.
- [ ] Metrics have baselines, data sources, and owners.
- [ ] No excessive false positives or availability impacts exceed thresholds.
- [ ] Findings do not recur over an appropriate observation window.
- [ ] Closure evidence is confirmed by an independent reviewer where required.

Prioritizing root-cause remediation over adding manual approval steps makes pipelines safer by changing system capabilities and behavior. Evidence and causal analysis pinpoint error-enabling conditions; remediation removes unnecessary privileges or paths, enforces policies at trust boundaries, and automates payload/evidence verification; human approvals remain reserved for risk decisions requiring judgment. When every change carries acceptance criteria, negative tests, owners, and outcome metrics, organizations prove risk actually dropped rather than merely proving the process gained extra approval steps.
