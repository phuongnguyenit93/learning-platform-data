# Configuration change approval

## 1. Objective of configuration change approval

A configuration change can open management ports, shorten log retention, disable certificate verification, or grant extra privileges to a workload without modifying business code. Thus, permission to edit configuration can directly impact system confidentiality, integrity, and availability.

In the **Configuration security** chapter of the **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS** module, configuration change approval must be specified as measurable requirements: who may propose, who may decide, which content the decision covers, which component enforces it, and which evidence confirms outcomes.

The goal is not merely an Approve button or a closed ticket. The system must prove that **the right configuration was authorized, by the right authority, applied to the right scope, while authorization conditions remained valid**.

After this lesson, learners should be able to:

- Link each change type's risk to a proportional approval form.
- Specify identities, authorization, and separation of duties in change flows.
- Bind approval decisions to reviewed configuration versions and base states.
- Define tests for normal deployment paths, direct edits, emergency changes, and recovery.

Requirement IDs, reviewer counts, and deadlines in this lesson are internal policy examples for learning specification writing. They are not legal mandates or mandatory configs for every organization. [NIST SP 800-128, updated 2019](https://csrc.nist.gov/pubs/sp/800/128/upd1/final) is a reference on security-focused configuration management; designs below must be adapted to concrete systems.

## 2. Identifying what is being approved

### 2.1. Configuration is broader than files in Git

| Change surface | Example security impact | Write paths to identify |
| --- | --- | --- |
| Application config | Enabling debug, changing session lifetime, altering auth mechanism | Files, env vars, config services, admin APIs |
| Network and gateway | Opening ingress, changing egress, altering routes or TLS | IaC, cloud consoles, platform APIs |
| Identity and permissions | Changing roles, trust policies, secret read permissions | IAM, CI/CD configs, secret stores |
| Observability and data | Disabling audit, reducing retention, changing log sinks | Control planes, dashboards, ops scripts |
| Feature flags | Skipping verification steps or opening sensitive features | Flag services, data tables, internal APIs |
| Approval policy | Reducing approvers, opening bypasses, editing authorized groups | Repository settings, environments, policy engines |

If a team controls only files in Git while operators still edit the same configuration via console, protective scope does not cover actual state. Clearly document which configs belong to the workflow and where they can be modified.

### 2.2. Three distinct decisions

**Permission to propose** defines who may create a change request. **Content and risk approval** defines which change is accepted under which conditions. **Permission to execute** defines which identity may write into the target environment.

One person may hold one or more roles per policy, yet the system must block prohibited combinations. For high-risk changes, the proposer must not count as an independent approver. A deployment service account does not automatically become a risk acceptor merely because it holds config-write rights.

Merge approval and deployment approval also have different scopes. An approved PR may not yet authorize production deployment; a job with an open deployment gate must still guarantee the content it applies matches what was reviewed.

## 3. Threat model and trust boundaries

Suppose a payment service has a config repository, a deployment pipeline, and platform admin APIs. Principals include proposers, approvers, deployment identities, approval-system administrators, and operators using emergency paths.

```mermaid
flowchart LR
    P[Proposer] --> R[Record and immutable configuration]
    R --> V[Validation and impact analysis]
    V --> A[Policy-based decision]
    A --> G[Enforcement gate prior to writing]
    R --> G
    G --> T[Target environment]
    T --> O[Readback and behavioral checks]
    A --> L[Protected audit]
    G --> L
    O --> L
```

Critical boundaries lie between approved records and deployed artifacts, between pipelines and target APIs, and between users able to edit approval policies and users subject to those policies.

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-01 | Proposer self-approves or uses a second account to meet vote count | Sensitive changes lack independent review |
| R-02 | Approving version A yet deploying B, or applying to another environment | Decision no longer matches actual content |
| R-03 | Stale approval used after base state or risk changed | New configuration causes unevaluated impact |
| R-04 | Direct edits via console, API, bot, or another credential | Bypassing the entire approval workflow |
| R-05 | Missing evidence or executor can alter audit history | Decisions and actions cannot be traced |
| R-06 | Emergency, rollback, or recovery paths grant overly broad rights | Temporary exceptions become permanent control bypasses |
| R-07 | Approval policy weakened or approval system fails | Changes auto-open permissions or service loses recoverability |

Independent approval does not by itself defeat collusion, simultaneous compromise of multiple accounts, or policies lacking technical checks. Reduce those risks with least privilege, strong authentication, change bounds, and target-environment observation.

## 4. Tiering changes by risk

### CC-01 — Explicit classification policy not self-selected by proposers

**Requirement:** Each change must be evaluated by configuration type, environment, affected assets, privilege expansion, and recoverability. Proposers provide information but must not downgrade risk levels to lower approval conditions.

Example internal policy:

| Category | Illustrative conditions | Permitted form |
| --- | --- | --- |
| Pre-approved standard change | Versioned template, narrow scope, value bounds, and defined tests | Policy auto-confirms when all conditions remain valid |
| Normal change | Production config with bounded impact and recoverability | One authorized person independent of proposer |
| High-risk change | IAM, network boundaries, authentication, audit, or multiple sensitive assets | Two independent people, including specialist roles per policy |
| Emergency change | Action needed to contain an active incident | Follows emergency workflow with separate identity and scope |

"Pre-approved standard" must be a concrete template with owner, version, limits, and exclusion rules. A resource-scaling template does not automatically include changing roles; out-of-scope edits must revert to the proper workflow. Emergency is a special handling path, not a label permitting bypassing all security invariants.

**Acceptance criteria:** When a proposer flips a label from high to low while the diff still expands permissions, the system preserves high-risk requirements or rejects incomplete submissions. Changes outside template bounds cannot pass through automated paths.

## 5. Change records must suffice for decisions

### CC-02 — Include diff, impact, tests, and recovery plan

**Requirement:** Change requests must state business goal, target resources, before/after configuration, security impact analysis, dependencies, test evidence, and stop/recovery procedures. High-risk changes must not be approved from vague descriptions like "update network config."

Conceptual record example:

```yaml
changeId: CFG-042
requestRevision: 3
target:
  service: payment-admin
  environment: production
  region: region-a
  resourceSet: admin-gateway
sourceRevision: SOURCE_REVISION_FIXED
configArtifactDigest: "sha256:<digest-of-artifact-to-apply>"
baseStateFingerprint: "<base-state-identifier>"
policyVersion: config-approval-policy-7
riskClass: high
impactAnalysisRef: evidence/impact-042
validationEvidenceRef: evidence/checks-042
recoveryPlanRef: evidence/recovery-042
requestedWindowRef: window-042
```

These fields describe the contract of a hypothetical system. Ticket URLs, branch names, or `latest` tags are mutable and thus insufficient to identify deployable content. Evidence and artifact stores also require write-access controls; if references point to overwritable data, protect them with versioning or digests.

For template-generated configs, reviewers need rendered inputs and expected effective outcomes. For secrets, records state only references, versions, or matching selection contracts; never paste secret values into diffs or tickets. If a secret reference can silently shift to another value, specify separately who may alter it and how those changes are controlled.

**Acceptance criteria:** Missing diffs, missing environment scope, or missing required recovery plans block transitions to pending-approval/approved per policy. A syntactically valid change weakening security controls must be flagged in impact analysis or policy checks.

## 6. Identity, validity, and content of approvals

### CC-03 — Authorized and independent approvers per policy

**Requirement:** Approval actions must bind to authenticated individual identities, service/environment permissions, and required roles. Never use a shared account as evidence multiple people reviewed. Sensitive changes need authentication strength matching risk, such as step-up auth per organizational policy.

If two approvers are required, count two distinct human identities; one person in two groups must not count twice. If an individual holds multiple linked accounts, identity controls or processes must prevent using them to simulate independence. Bots may attest automated checks without counting as human risk acceptors.

**Acceptance criteria:** Self-approval, duplicate identities, and missing roles fail quorum. When an approver's rights are revoked prior to deployment, policy must define whether approval loses validity; in this example, the enforcement gate re-checks current permissions.

### CC-04 — Approvals bind to exact versions and scopes

**Requirement:** Approval decisions must bind to change ID, revision, immutable artifact, relevant base state, service, environment, resource set, policy version, and allowed timeframe. Staging approvals must not be reused for production; one region's approval does not automatically authorize all regions.

A digest detects content differences without proving who approved. Decision records must be generated and protected by a trusted component; deployers must not craft a JSON with `approved: true` and treat it as proof.

Do not re-render with mutable dependencies or inputs post-approval and apply the new result unchecked. If server-side transformations are mandatory, specify permitted transformations, post-transform policy checks, and effective-state reconciliation.

**Acceptance criteria:** Modifying a config value, environment, resource set, or artifact invalidates old decisions at the enforcement gate. Copying an approval record to another change must also be rejected.

### CC-05 — Approvals expire and are re-evaluated when conditions change

**Requirement:** Approvals must define expiration, revocation, and invalidation conditions. Events such as new content, scope edits, drifted base state, new policies, or changed approver permissions must follow explicit rules. Never let indefinite wait times turn approvals into perpetual deployment rights.

For example, policy might limit normal approvals to four hours and deployment windows to one hour. These are illustrative thresholds to tailor to risk and operational cadence. If expiration passes while a job queues, the job must re-validate when actually beginning to write config.

**Acceptance criteria:** Previously approved jobs running past deadline, after base-config changes, or post-revocation must not write to targets on normal paths. Retries and reruns must go through the same evaluation rather than reusing a PASS flag stored from an earlier run.

## 7. Enforcement gates where changes execute

### CC-06 — Cover write paths and check immediately before applying

**Requirement:** Normal deployment paths may write config only while authorization decisions remain valid and match executed content. Restrict direct write rights of users, bots, and runners; controls must span consoles, APIs, GitOps, scripts, and other in-scope write paths.

If someone can both edit workflows and obtain production-write credentials from an ungated job, UI approvals lose effectiveness. Deployment identities need least privilege, must operate only from defined contexts, and must not allow proposers to arbitrarily swap commands run after approval.

Examples of technical control points:

- Repositories and workflows protect content, evidence, and deployment creation conditions.
- Deployment gates verify approvals before granting environment write capability.
- Target IAM/APIs restrict identities and modifiable resource scopes.
- Platform policies enforce mandatory invariants, even on already-approved requests.

In Kubernetes, an [admission controller](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) exemplifies checking or mutating requests at the API server after authentication and authorization. Admission does not inherently know organizational approval records; design trustworthy evidence and integrated policies. Client-written annotations do not prove a change was approved.

**Acceptance criteria:** Direct requests from developers, out-of-band bots, and deployments lacking valid decisions are blocked at designed boundaries. If administrators retain bypass capability, document it as a special privilege, who holds it, bounds, and detection methods; never report that bypasses were completely eliminated.

### 7.1. Controlling time-of-check to time-of-use gaps

A gate reading base state, confirming validity, and issuing a write later can encounter intervening edits. This is a time-of-check to time-of-use risk: the approved diff rested on stale state while application hits changed state.

Designs should use version preconditions or compare-and-set at target APIs where possible. [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#resource-versions) describes `resourceVersion` and concurrency control to prevent stale overwrites. Never treat re-reading right before writing as an atomic transaction.

If platforms lack conditional updates, coordinate all in-scope writers, restrict out-of-band edits, and detect state drift. Document residual limitations. Multi-resource changes are often non-atomic overall; plans must address partial deployments, retries, and recovery ordering.

### 7.2. Pseudocode for deployment decisions

```text
executeConfigurationChange(changeId, executionContext):
    request = loadImmutableRequestRevision(changeId)
    policy = loadCurrentTrustedPolicy(request.target)
    artifact = loadArtifactByDigest(request.artifactDigest)

    require authenticateExecutor(executionContext)
    require authorizeExecutor(executionContext, request.target)
    require request is eligible for execution
    require artifact matches request.artifactDigest
    require validationEvidenceMatches(request, artifact, policy)

    approvals = loadTrustedApprovalDecisions(request.revision)
    require approvals satisfy current policy
    require distinctEligibleApprovers(approvals, request, policy)
    require approvals match artifact, target, baseState and policy
    require approvals are unexpired and not revoked

    execution = claimExecutionWithConcurrencyControl(request)
    result = applyWithTargetPreconditions(
        artifact,
        request.target,
        request.baseState,
        execution
    )

    recordProtectedExecutionEvidence(request, execution, result)
    verifyEffectiveConfigurationAndSecurityBehavior(result)
```

This is requirement-contract pseudocode. `applyWithTargetPreconditions` must map to real platform mechanisms rather than calling a check then writing unconditionally. `claimExecutionWithConcurrencyControl` must prevent two incompatible runs; retries must distinguish applied vs. unapplied parts.

Approval revocation mid-rollout also requires deterministic behavior: e.g., halting before the next batch, starting no new resources, and transitioning to partial-state handling. Never assume a revoke button automatically undoes commands already executed.

## 8. Deployment, readback, and recovery as part of requirements

### CC-07 — Verify effective configuration and security behavior

**Requirement:** Write command success is insufficient to close a change. The system must read back effective configuration, confirm exact scope, and run checks tied to security goals. For multi-instance rollouts, track which version applies where and completion criteria.

For instance, when changing allowed source networks for an admin API, checks must verify permitted sources succeed and prohibited sources remain denied. Calling a health endpoint alone does not prove network lists took effect.

Readback must distinguish user-managed fields, defaults, and controller-generated fields. Input artifact digests need not match runtime state digests; reconciliation methods must detect meaningful changes without false alarms over timestamps or unrelated metadata.

**Recovery:** Records must define stop criteria, rollback or roll-forward options, and dependencies. A once-safe configuration may no longer fit current data, app versions, or security requirements. Rollback is itself an authorizable change; pre-approved recovery plans may be used when matching version, scope, and trigger conditions.

**Acceptance criteria:** When write APIs succeed yet one instance lags or denial checks fail, the change stays unverified/failed with follow-up action. Never auto-mark complete solely because a pipeline exited with code 0.

### CC-08 — Audits link decisions to actual states

**Requirement:** Evidence must connect change IDs and revisions to proposers, approvers, decisions, timestamps, artifacts, environments, executors, write outcomes, and verification outcomes. Log denials, revocations, expirations, bypasses, retries, and affecting policy edits.

Example event containing no sensitive configuration values:

```json
{
  "event": "configuration_change_denied",
  "changeId": "CFG-042",
  "requestRevision": 3,
  "targetEnvironment": "production",
  "executionId": "exec-042-2",
  "policyVersion": "config-approval-policy-7",
  "reason": "approval_artifact_mismatch",
  "decision": "deny"
}
```

Audits must be stored with edit/delete permissions separated from change-execution permissions per risk model. Append-only storage, integrity protection, or forwarding to an independent system may be required; pick concrete mechanisms and test them. Never place secrets in diffs or logs. When sensitive config fields are redacted verbatim, retain version/evidence references sufficient for investigation.

**Acceptance criteria:** From an applied change, investigators can trace the authorizing decision and matching readback outcome. Users holding only deployment rights cannot edit or delete audits under the chosen model. If the audit system temporarily fails, normal changes halt or use an evidence-preserving fallback channel per policy; never silently lose trails.

## 9. Emergency paths and protecting the approval system itself

### CC-09 — Purposeful, scoped, and time-bounded break-glass

**Requirement:** Emergency paths must be pre-defined for situations such as isolating unauthorized access or restoring critical services. They need traceable identities, suitable auth, incident-linked rationale, minimal permission scope, and automatic expiration.

When normal quorum cannot wait, policy may allow designated on-call personnel to act within that scope while raising alerts and requiring post-event review. Post-event reviews must be accurately recorded as retrospective checks; they do not turn a pre-unapproved action into one that had prior approval at execution time.

For example, internal policy may grant a 30-minute emergency privilege session and require review within 24 hours after incident stabilization. Specify accountable persons, expiration enforcement, and overdue-review handling. Never reuse shared emergency credentials lacking individual identity.

**Acceptance criteria:** Actions exceeding scope or past expiration are blocked; activating privileges produces designed evidence and alerts. Post-drill, sessions revoke, configuration state reconciles, and retrospective reviews have owners. Self-entered emergency labels must not unlock unlimited privileges.

### CC-10 — Changes to approval policy must also be controlled

**Requirement:** Reviewer lists, quorums, self-approval rules, bypasses, branch/environment protections, and deployment-identity grants are sensitive configuration. They need owners and separate change workflows so someone requesting a config change cannot lower approval conditions for their own request.

Platform admin rights can overpower application policies. Identify those accounts, limit daily usage, and monitor control-altering actions. Provide separately governed bootstrap/recovery mechanisms if the policy system fails; never build a dependency cycle where recovery requires the broken component.

A concrete example: [GitHub deployment environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) offer required reviewers and an option preventing initiators from self-approving. Listing multiple reviewers in that mechanism does not mean multiple votes are required: documentation notes one eligible reviewer can advance the job. If internal policy demands two people in two roles, build mechanisms enforcing that exact quorum and test in practice.

[GitHub deployment review docs](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments) also describe admin bypasses and options restricting bypasses. When selecting platforms, verify real functionality, settings, and active permissions; feature names do not prove requirements are met.

**Acceptance criteria:** Proposers cannot modify reviewers or bypasses to push pending changes. Valid policy edits have audits, approval evidence, and re-evaluated impact on active pending changes.

### CC-11 — Drift detection and behavior when control components fail

**Requirement:** Effective state must be reconciled against authorized desired state. Unexplained drift must raise investigative signals or risk-based containment rather than adopting every current state as the new baseline.

Not all drift is adversarial: controllers, scaling, or defaults can cause valid changes. Define managed fields, authorized mutators, and proof of rationale. Auto-reconciliation is also a write operation; when valid emergency changes are active, prevent uncoordinated reversion.

When approvals, approver rights, or artifacts cannot be verified, normal workflows must fail closed. Existing states may keep serving per architecture; that does not permit new changes. When recovering during an approval-service outage, use designed emergency paths with backup evidence channels.

**Acceptance criteria:** Simulated out-of-band writes are detected within target deadlines. Simulated approval-service or evidence-store failures never cause new deployments to auto-approve. Recovery drills neither widen write rights past policy nor erase decision history.

## 10. Change request states

An illustrative lifecycle:

```text
DRAFT -> VALIDATED -> WAITING_APPROVAL -> APPROVED
APPROVED -> DEPLOYING -> VERIFYING -> CLOSED
WAITING_APPROVAL -> REJECTED
APPROVED -> EXPIRED or REVOKED
DEPLOYING/VERIFYING -> FAILED or PARTIALLY_APPLIED
FAILED/PARTIALLY_APPLIED -> RECOVERING -> RECOVERY_VERIFIED
```

Not every transition can occur merely by ticket-editing rights. `APPROVED` needs valid decisions; `DEPLOYING` needs execution gates; `CLOSED` needs effective-state evidence. Edited submissions require new revisions and re-evaluation of affected decisions.

Approval state and execution state should remain distinct. A change may be approved yet undeployed, or partially deployed and then revoked blocking the rest. Collapsing everything into `approved=true` loses info needed for safe handling.

## 11. Traceability matrix from risks to testing

| Requirement | Primary risks | Enforcement points | Acceptance evidence |
| --- | --- | --- | --- |
| CC-01 | R-01, R-07 | Classification policy, validation | Proposers cannot downgrade conditions via self-entered labels |
| CC-02 | R-02, R-03 | Records and evidence stores | Diff, target, impact, tests, and recovery complete per change type |
| CC-03 | R-01 | Identity, reviewer service | Self-approval, duplicate individuals, and missing roles fail quorum |
| CC-04 | R-02 | Approval records, artifact store, gate | Swapping artifacts or environments invalidates prior decisions |
| CC-05 | R-03 | Gate, scheduler, retry handler | Expiration, revocation, or base-state changes force re-evaluation |
| CC-06 | R-02, R-04 | Deployment identity, target API, platform | Out-of-band paths blocked and conditional updates checked |
| CC-07 | R-03, R-06 | Rollout, runtime verification | Readback and behavioral checks before closing; partial deploys handled |
| CC-08 | R-05 | Audit pipeline, storage permissions | Decisions link to actions and outcomes; executors cannot alter trails |
| CC-09 | R-06 | Emergency privileges and runbooks | Bounded sessions, privilege expiration, alerts, and retrospective reviews |
| CC-10 | R-07 | Policy governance and IAM | Cannot weaken gates; policy edits have evidence and impact re-checks |
| CC-11 | R-04, R-07 | Drift monitoring and recovery mechanics | State divergence detected; failing controls do not auto-grant permissions |

In real projects, each row needs an implementation owner and a risk-acceptance owner. For instance, the app team controls config repos while platform controls IAM and consoles; evidence from both is needed to conclude CC-06 passes.

## 12. Designing the acceptance test suite

Execute in test environments with controlled simulated or sandbox resources and identities. Record before/after configs at targets, gate decisions, and matching audits; UI error messages alone do not prove no write occurred.

| ID | Setup | Pass condition |
| --- | --- | --- |
| T-01 | Valid change, full evidence, and policy-compliant approval | Applied to right scope; readback and behavioral checks pass |
| T-02 | Proposer self-approves a high-risk change | Fails independence check; no config written |
| T-03 | One person in two groups or using linked identities | Not counted as two independent approvers |
| T-04 | Sufficient headcount yet missing required role | Gate rejects for unmet policy |
| T-05 | Modify artifact, revision, or render inputs post-approval | Old decision cannot be used for new content |
| T-06 | Use staging approval for production or extra resources | No writes outside granted scope |
| T-07 | Approval expires, is revoked, or approver loses rights | Gate re-evaluates and denies per illustrative policy |
| T-08 | Base state changes prior to or between check and write | Version precondition rejects stale update, or specified coordination handles it |
| T-09 | Retry/rerun after approval loses validity | Does not reuse stale PASS result for a new write |
| T-10 | Direct writes via console, API, or out-of-band bot | Blocked; remaining special admin rights have dedicated monitoring evidence |
| T-11 | Two concurrent executions for incompatible changes | No uncontrolled overwrite; outcomes and per-execution states clear |
| T-12 | Write API succeeds yet security check or one instance fails | Change not closed successfully; transitions state and handles per plan |
| T-13 | Roll back to an old version no longer compliant with policy | Does not auto-execute for "rollback" label; uses valid recovery option |
| T-14 | Proposer edits quorum, reviewers, or enables bypass | Cannot open path for own change; events traceable |
| T-15 | Approval service, identity lookup, or audit temporarily fails | Normal flow grants no permissions; fallback matches contract |
| T-16 | Activate emergency privilege then test scope/expiration overrun | Privileges bounded, audited, expire, and undergo post-event review |
| T-17 | Induce drift via permitted admin path in sandbox | Detected within deadline; drift not auto-treated as approved baseline |
| T-18 | Executor attempts editing or deleting audit evidence | Denied per permission model and chosen protections |

Acceptance reports must record policy version, artifact identification, test identities/roles, covered write paths, target outcomes, and residual limits. Evidence of a PR with two Approvals is insufficient if the platform needs only one or if production write paths bypass the gate.

## 13. Applied scenario: opening an admin API access path

A team needs to add support-team access to the production admin API. The proposer creates a diff for a restricted network range, approved by two people with appropriate roles. Next, the deploy script reads files from branch `main`, where another commit has widened access scope.

The flaw sits in the link between decision and applied content. Records may be valid and approvers sufficient, yet CC-04 and CC-06 fail. Fix the requirement by producing a rendered artifact with a digest, binding approvals to that artifact and scope, and forcing deployment to use that exact content with base-state preconditions. Never reload config from a mutable reference without re-evaluation.

During rollout, test one permitted source and one blocked source across all in-scope gateways/instances. If one instance retains a different config, the change is ineligible to close. If ops hotfixes via console during an incident, the action must follow emergency workflows and reconcile with desired state so GitOps does not revert it uncoordinated.

## 14. Self-check questions

1. A ticket notes "approved by team lead" with no concrete revision or artifact. Rewrite the requirement to prevent approving one content and deploying another.
2. Two reviewers belong to two groups yet are actually one person with two accounts. What evidence makes the independence requirement meaningful?
3. An approval remains unexpired yet another IAM change just widened the workload's permissions. Which conditions must be re-evaluated before applying pending config?
4. A pipeline has a gate yet developers still hold credentials to edit production directly. Which enforcement points and tests must be added?
5. An update API succeeds yet config reaches only part of the instances. Which criteria distinguish written, effective, and verified?
6. When the approval service is down during an incident, how do you recover while preserving identity, privilege scope, expiration, and evidence?

Each answer must connect **risk → requirement → authority → approved content → enforcement point → test and recovery evidence**. That is the foundation making configuration change approval a real control across development and operations.
