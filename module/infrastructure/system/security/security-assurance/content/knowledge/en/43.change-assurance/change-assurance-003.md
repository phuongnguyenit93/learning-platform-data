# Change approval: controlled and evidence-backed change authorization

## 1. What is change approval?

**Change approval** is the activity of **assessing and authoritatively deciding that a specific change is permitted to execute within a defined scope, conditions, timing, and risk level**. In technology environments, the subject of the decision can be an application release, infrastructure configuration, IAM permissions, security policy, data change, cloud service, or a critical operational procedure.

Proper approval is more than clicking an **Approve** button in a ticket. A valid decision must establish **who approved**, **under which policy they are authorized**, **what information was reviewed**, **exactly which change is being approved**, **when the decision is effective**, and **whether actual deployment matches what was approved**.

For example: an operations team requests opening a security group from the internal admin network to an application server. The ticket is approved for one specific port and connection source. If the implementer subsequently edits the security group to `0.0.0.0/0` or opens extra administrative ports, **the initial approval does not automatically authorize the expanded change**.

In the **Change assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the objective is **evidence-based assessment that systems meet security objectives**, from risk analysis, requirements, and controls to testing, audits, and remediation. Therefore, change approval must be designed as a **verifiable security control**, connecting change governance workflows to deployment data, IAM, CI/CD, cloud logs, and post-deployment verification results.

After this lesson, learners can:

- Distinguish change request, review, approval, authorization, deployment, and post-change verification.
- Identify change types, risk tiers, approvers, sufficiency conditions, and approval validity periods.
- Design mechanisms to prevent bypasses across UI, API, CI/CD, cloud console, and emergency accounts.
- Bind approval decisions to the **exact deployment target and configuration/release artifact**.
- Verify completeness of the change population, evidence quality, emergency cases, and deviations.
- Build test cases, metrics, assurance reporting, and continuous remediation mechanisms.

## 2. Why is change approval a security control?

An inadequately reviewed change can **broaden privileges, delete logging, weaken encryption, break access controls, corrupt data, or disrupt availability**. Such failures can stem from misconfiguration, missing dependency awareness, emergency changes, or intentional action.

The outcome change approval seeks is not necessarily "zero incidents after deployment." The primary goal is **ensuring changes are deliberated and authorized by the right person before execution**, while enabling verification that actual deployment scope complies with those conditions.

A typical assurance chain:

```mermaid
flowchart LR
    R["Risk scenario and security objective"] --> Q["Control requirement: change must be approved"]
    Q --> D["Design: policy, roles, workflow, and gates"]
    D --> O["Operation: request, review, decision"]
    O --> X["Execution: deploy/IAM/cloud/config"]
    X --> V["Validation: reconciliation and post-change testing"]
    V --> E["Evidence: logs, artifact, approval, findings"]
    E --> C["Assurance conclusion per scope and period"]
    C --> F["Remediation and control improvement"]
    F --> D
```

For a production system, security assurance questions do not stop at "do we have a change management process?" You must also answer:

- Does it cover **all change paths** within scope?
- Is the actual deployment population reconciled against requests/approvals?
- Are rejected, expired, incomplete, or unauthorized decisions blocked?
- Is the approval bound to the exact **commit, artifact, policy diff, and environment**?
- Is it enforced that the requester cannot grant approval authority to themselves in violation of rules?
- Is there post-deployment verification, drift detection, and handling of unauthorized changes?

**Approval is an essential control but does not replace technical testing.** An authorized approver can still miss a vulnerability; additional conditions such as code review, testing, policy-as-code, post-deploy observation, and rollback are needed depending on risk level.

## 3. Commonly confused concepts

| Concept | Purpose | Must not be inferred |
|---|---|---|
| **Change request** | Describes need, scope, impact, and proposal | Having a ticket does not mean authority to deploy |
| **Technical review** | Checks technical correctness, tests, dependencies, and rollout approach | Passing review does not mean business/security approval |
| **Security review** | Examines confidentiality, integrity, availability, controls, and risk impact | A Security sign-off does not cover every organizational authority |
| **Approval / authorization** | Permits execution per scope, conditions, and timing | Does not cover a different diff, environment, or timeframe |
| **Deployment execution** | Actually alters runtime, code, permissions, or configuration | Successful deploy does not prove it was approved |
| **Post-change verification** | Verifies post-change state, business functions, security guardrails | Post-deploy testing does not retroactively legitimize a missing approval |
| **Change record** | Record linking events end-to-end | A record with complete metadata can still hold an invalid approval |
| **Exception / risk acceptance** | Governance decision on baseline deviation under defined conditions | Approving an exception does not waive an external obligation |
| **Emergency change** | Defined handling path for urgent changes | "Urgent" does not by default permit dropping all controls |

For example, "code review" and "change approval" can be two independent controls: the reviewer confirms the diff is sound, while the change approver confirms **conditions are met to release that diff into production** with the stated data, risk, and timing.

In a small organization, roles may be combined under risk policy, yet combining responsibilities must be evaluated alongside **segregation of duties (SoD)** and appropriate independent controls.

## 4. Defining the scope of changes requiring approval

A common gap is checking only application releases while omitting cloud console, IAM, firewall, or database changes. Scope can encompass:

1. **Application/code:** releases, feature flags, rollbacks, libraries, runtime configuration.
2. **Infrastructure:** networking, DNS, load balancers, security groups, Kubernetes manifests, cloud resources.
3. **Identity and access:** role grants, privileged groups, service accounts, policies, trust relationships.
4. **Security controls:** WAF, SIEM rules, EDR policies, MFA, key management, logging, backup/retention.
5. **Data and database:** schema migrations, data transformations, imports/exports, data deletion, access migrations.
6. **Third-party integrations:** OAuth scopes, API connectors, SaaS settings, secrets, and vendor permissions.
7. **Operational process:** DR/BCP procedures, runbook schedules, automated remediation branch changes.
8. **Emergency actions:** isolating accounts, blocking ports, restoring versions, blocking malicious traffic.

Not every micro-operation must go through the exact same heavy workflow. Policy should **classify by risk and predictability**, while retaining appropriate monitoring/traceability requirements.

### 4.1. Production boundary and related environments

A change in staging may not require the same approval level as production; however, if staging **uses real data, holds production credentials, or has permissions into real cloud accounts**, its risk can match production. Scope must rest on **actual privileges and impact**, not just the environment name.

A change to a shared deployment pipeline or identity provider can also affect multiple production systems. Assess the **control plane/shared dependencies**, not only the directly modified application.

## 5. Starting with risk scenarios

A rationale model for change approval:

> Because an implementer could introduce an unreviewed or out-of-scope change into production, security configurations or application behavior could degrade, leading to data exposure, integrity loss, outage, or loss of investigative capability.

From there emerge specific risk paths:

| Change path | Adverse event | Controls to examine |
|---|---|---|
| Pull request modified after review | Unchecked code gets released | Binding review to approved commit/diff |
| Pipeline deploys with broad token | A job bypasses environment approval | Policy gates, IAM, and pipeline audits |
| Direct console/IAM edit | Admin grants privileges without a request | Preventive IAM policy + detection reconciliation |
| Emergency change | Bypass used outside incidents | Activation criteria, expiry, retrospective audit |
| Production feature flag | Enables unreviewed new data-processing capability | Govern flags as changes according to risk |
| Database migration | Deletes/alters out-of-scope data without rollback | Data owner, migration tests, backup, and verification |
| Logging rule change | Disables detection or widens suppression | Security-specific approval and regression tests |
| Vendor change | Third party opens new permissions/integrations | Contract/shared responsibility, vendor review |

**Risk tier must not be calculated solely from lines of code or statement counts.** A one-line change opening a public ACL can be far riskier than a release with thousands of UI lines.

## 6. Standard, normal, and emergency changes

Many organizations distinguish three operational types; exact names and criteria depend on each entity's policy.

| Change type | Characteristics | Typically suitable approval approach | Key evidence |
|---|---|---|---|
| **Standard / pre-authorized** | Repeatable, narrow scope, established procedure/tests, well-understood risk | Pre-approve the **procedure template**; each execution follows conditions and automated gates | Approved template, runtime parameters, tests, execution audit |
| **Normal** | Planned change whose impact requires dedicated assessment | Review and approve **before execution** per risk tier | Scope, diff, risk assessment, approvals, timestamps |
| **Emergency** | Requires rapid action to address an urgent situation | Dedicated urgent path with limits, authority, and retrospective review | Incident ID, urgency rationale, privileges, timing, logs, retrospective review |

**Pre-authorized standard change does not mean "no controls needed."** The organization must approve a **specific change type, trigger conditions, allowed parameters, runbook version, guardrails, and monitoring mechanisms**. Any execution exceeding the template or scope must route to another workflow.

**Emergency change is not a normal change relabeled after deployment.** If policy allows executing ahead of certain regular approval steps, clearly define emergency authority, activation criteria, evidence of necessity, expiry, and retrospective review timing. Never backdate approvals to look pre-approved.

### 6.1. Standard change example

A **credential rotation workflow that does not increase privileges**, once pre-approved, may run automatically when all conditions are met:

- Credential type, system, account, and application fall within the approved template.
- No scope expansion or trust boundary shift.
- A verification mechanism checks the system receives the new credential.
- Audit events, least-privilege execution identity, and safe rollback/re-issuance exist.
- Any validation failure halts and queues for review.

If rotation requires opening root rights or switching the receiving account, it no longer fits the legacy template.

## 7. Minimum contents of a change request

| Field | Question | Example |
|---|---|---|
| `change_id` | Durable ID to link logs and approvals? | `CHG-2026-0142` |
| `title`, `reason` | Why is the change needed and what is the desired outcome? | Restrict admin API |
| `requester`, `implementer` | Who proposes and who executes? | Platform Team |
| `business_owner`, `technical_owner` | Who bears business/technical impact? | Product owner, SRE |
| `risk_tier`, `change_type` | Type/risk and rationale? | Normal / High |
| `scope` | Which systems, accounts, environments, regions? | Production tenant A |
| `current_state`, `target_state` | What is changing? | Specific diff |
| `artifact_ref` / `commit_sha` | Which code/config revision was reviewed? | Artifact digest |
| `dependencies`, `impact` | Security and business impact? | IAM, data flow, downtime |
| `test_plan`, `test_results` | Are pre-deploy checks sufficient? | CI run + security review |
| `deployment_plan` | Steps, executor, schedule/window | Runbook and maintenance window |
| `rollback_or_recovery_plan` | How to revert/recover if it fails? | Sequence and trigger conditions |
| `approval_policy_ref` | Rules on who may approve and conditions? | Policy version 3 |
| `approvals` | Actor, role, time, decision, scope | Approval event ID |
| `emergency_or_exception_ref` | Is there an urgent path or approved exception? | Incident/exception ID |
| `post_change_validation` | What was verified post-execution? | Smoke/security tests |
| `evidence_refs` | Log and document sources for reassessment | Change log, deploy audit |

**Do not collect secrets** such as tokens, private keys, or passwords inside tickets. Store only references to a permission-controlled secret vault. When config diffs must be inspected, redact in a controlled way so critical decision context is not lost.

## 8. When is an approval valid?

Clicking **Approve** has control value only when it satisfies **conditions on actor, object, timing, and content**.

| Verification dimension | Necessary condition |
|---|---|
| **Identity** | Approver is authenticated with a traceable actor ID; not an unattributed shared account |
| **Authority** | Authorized to approve for that risk tier/type and scope under effective policy |
| **Independence** | Complies with SoD and self-approval limits; compensating controls exist where policy permits exceptions |
| **Specificity** | Approval binds to the exact change, environment, diff, and version |
| **Information** | Approver has impact, risk, and test/evidence information sufficient for the change type |
| **Temporal order** | For normal changes, valid approval **precedes execution** and has not expired |
| **Conditions** | Conditions attached to the decision are satisfied prior to the required phase |
| **Integrity** | Approval event cannot be altered or forged without leaving a trace |
| **Revocation** | Revoked approval or significant changes to diff, scope, risk, or timing require re-review |
| **Accountability** | Decision rationale exists along with remediation steps when deployment diverges |

If a policy changes after approval, determine the **version effective at the time of decision** and when policy requires re-approval. Do not evaluate an older decision against a new rule without explaining effective dates.

### 8.1. Approval is not just a timestamp

When comparing `approved_at <= deployed_at`, ensure both timestamps rely on **trustworthy time**. If separate systems have clock skew or second-level granularity, equal timestamps do not prove approval preceded execution. You may need **event sequences, transaction IDs, gate audit trails, and chain integrity**.

An approval added to a ticket after deployment does not count as pre-approval, even if someone backdates a comment.

## 9. Segregation of Duties (SoD) and approval authority

**Segregation of duties** reduces the risk that one person requests, approves, deploys, and verifies a high-risk change without independent scrutiny.

Roles can include:

| Role | Rights/responsibilities | Conflict controls |
|---|---|---|
| **Requester** | States purpose, risk, scope, and desired outcome | Cannot declare their own proposal approved |
| **Code/technical reviewer** | Checks diff, design, tests, and technical impact | Reviews exact commit being deployed |
| **Security reviewer** | Evaluates risk, access, data, logging, dependencies | Does not replace business authority if policy requires it |
| **Business owner** | Confirms timing, downtime tolerance, and business impact | Cannot unilaterally waive mandatory security conditions |
| **Change approver / authority** | Approves per risk tier and delegation | Authority must remain valid and scoped |
| **Implementer / pipeline identity** | Executes approved content | Lacks rights to edit approval records or expand scope |
| **Independent verifier** | Checks execution, outcomes, and evidence | Does not rely solely on implementer's status |
| **Risk owner / exception approver** | Decides on residual risk and properly authorized exceptions | Cannot arbitrarily waive external obligations |

Depending on size and risk, organizations use different role structures; there is no universal rule that **every commit requires a multi-person board**. What matters is avoiding **dangerous conflicts** and demonstrating sound alternative mechanisms.

### 9.1. Privilege conflicts in CI/CD

Someone might not self-approve a PR in the UI yet still hold:

- Repository admin rights to edit branch protections.
- Rights to modify pipeline workflows or environment approvals.
- Rights to edit the policy-as-code evaluator.
- Direct access to production cloud credentials independent of the pipeline.
- Rights to alter/delete audit logs of the verification system.

Thus SoD must examine **effective permissions across the entire delivery path**, not just ticket roles. Separate those who can modify guardrails from those subject to them, with independent review and logging for changes to those guardrails themselves.

## 10. Risk tiering of changes

An internal model can assess these factors:

1. **Attack surface:** exposed endpoints, Internet access, external connections, trust boundaries.
2. **Privilege:** privilege escalation, token changes, service identities, or cross-account capabilities.
3. **Data:** processing sensitive data, usage purpose, sharing, or deletion.
4. **Criticality:** services on BIA critical paths, RTO/RPO impact, customer impact.
5. **Rollback capability:** can it return cleanly to prior state or is it irreversible?
6. **Blast radius:** single instance vs. multiple regions, tenants, or broad customer base.
7. **Novelty/complexity:** untested architecture, schema, vendor, or dependency changes.
8. **Control posture:** is existing automation/testing/logging reliable or are findings open?
9. **Urgency:** addressing an active incident vs. simply behind schedule?

| Illustrative risk tier | Change | Suggested review conditions |
|---|---|---|
| **Low** | UI copy tweak touching no data/privileges; full test suite | Streamlined workflow, automated if criteria met |
| **Medium** | Feature config change within internal scope | Technical owner and appropriate gates |
| **High** | Modifying IAM, networking, encryption, customer data storage | Independent security/risk review per policy and rollback evidence |
| **Critical** | Changing root trust, key recovery, bulk data deletion, disabling critical logs | Senior authority or defined urgent path, special conditions |

These are example risk-tier groupings, **not mandatory rules from a specific standard**. Edge cases like a small change creating major risk must have a **criticality override**; never downgrade risk tier due to small diff line counts.

## 11. Which reviews must finish before approval?

Depending on change type, the readiness evidence bundle can cover:

| Review area | Question | Typical evidence |
|---|---|---|
| **Business need** | What goal does the change serve, and who confirms impact? | Business case, issue, BIA |
| **Architecture** | Do dependencies, failure domains, flows, or trust boundaries change? | Diagrams, design review |
| **Secure coding** | Are input validation, auth, secrets, and dependency risks checked? | PR review, SAST/DAST where relevant |
| **Access/IAM** | Do new rights fit least privilege and proper grant authority? | Policy diff, role grant proposal |
| **Data/privacy** | New data processed, storage location, retention, new partners? | Data flows, classification, privacy review |
| **Infrastructure/availability** | What are blast radius, load, capacity, and fallback? | Tests, canary plan, rollback |
| **Backup/DR** | Do schema/key changes affect recoverability? | Backup/restore tests and dependencies |
| **Logging/detection** | Does it drop log sources or rules, creating monitoring blind spots? | Telemetry contract, regression tests |
| **Policy/compliance** | Are there mandatory requirements or exception conditions? | Requirement mapping, approvals |
| **Implementation readiness** | Are artifacts, runbooks, owners, and stop conditions ready? | Release checklist, rollout plan |

A single approve click need not contain all these documents directly. The approval record can **point to the relevant versions and review outputs**; what matters is that the approver has evidence they exist and apply to the **exact diff** and period.

## 12. Binding approval to immutable diffs, commits, and artifacts

A dangerous bypass pattern:

1. Commit **A** is reviewed.
2. The PR author pushes commit **B** after review.
3. The pipeline builds an artifact from commit B and deploys it.
4. The ticket still reads "Approved" from step 1.

If approval is bound only to a **branch name, ticket name, or text version**, the decision may no longer apply to what was deployed.

Control measures:

- PR approvals must require re-review upon **material content changes** per policy.
- Deployments should bind to a **commit SHA**, artifact digest, or gated manifest version.
- Build provenance must show which source and pipeline produced the artifact under proper input controls.
- Changing release parameters, tenants, environments, deploy privileges, or feature flags may require separate approval.
- Execution gates check that **approval remains valid** for the exact target immediately prior to deploy.
- Maintain an audit trace from `change_id` → `approval_event_id` → `artifact_digest` → `deployment_id`.

```mermaid
flowchart TD
    A["Change request + approved scope"] --> B["PR/diff and technical review"]
    B --> C["Build artifact + digest"]
    C --> D["Approval event bound to artifact and environment"]
    D --> E{"Policy gate: right digest, actor, risk, validity?"}
    E -->|No| F["Deny and record violation"]
    E -->|Yes| G["Deploy by authorized identity"]
    G --> H["Deployment audit + post-change test"]
    H --> I["Reconcile with change and approval record"]
```

**Approval is not a cryptographic signature unless the actual system implements that attestation mechanism.** Storing reviewer names and digests in an editable table still allows tampering. Examine access controls, audit trails, event sources, and policy modification rights.

## 13. Designing policy gates in CI/CD

In automated pipelines, enforce blocking conditions directly at the **point capable of pushing changes into production**, rather than merely alerting after deployment.

Conceptual control logic example:

```text
function isAuthorizedDeployment(change, artifact, deployment, context):
    assert change.exists
    assert deployment.environment in change.approved_environments
    assert deployment.target_resources subset_of change.approved_resources
    assert deployment.artifact_digest == change.approved_artifact_digest
    assert change.status == "approved"
    assert change.approval_is_effective_at(deployment.time)
    assert change.conditions_are_satisfied
    assert approvers_are_authorized(change.risk_tier, change.scope)
    assert segregation_of_duties_is_satisfied
    assert required_tests_are_valid_for(artifact, context)

    return allow

on failed assertion:
    deny deployment
    record rejection with policy version and reason
```

This snippet is **pseudocode**. Real pipelines must handle concurrent state changes, race conditions, identities, timing, revocation events, exceptions, and out-of-pipeline targets. `subset_of` must also be defined over **actual resource identities and effective privileges**, not mere string matching.

### 13.1. Gates must protect themselves

A gate becomes meaningless if the implementer can:

- Edit the policy file on the same branch without review.
- Disable environment protections, branch rules, or job validators.
- Route deployment to a workflow that skips the gate.
- Use static credentials with direct deployment permissions.
- Forge approval events or manually alter ticket statuses.
- Re-run a job with a different artifact after approval.

Apply least privilege, protect guardrail modifications, rotate/revoke credentials, audit policy configuration, and detect out-of-pipeline deployments. For critical systems, use **short-lived deployment identities bound to the workload/job** plus cloud/IAM-layer guardrails to close bypass paths.

## 14. Approvals for IAM, network, data, and security control changes

Different change types have distinct properties; one generic checklist easily misses critical conditions.

### 14.1. IAM/privileged access

- Who receives/holds privileges, why, and for how long?
- Current vs. new role, permission delta, delegation, and inheritance?
- Are there non-human accounts, API tokens, or emergency access?
- Does the approver hold authority for this privilege type and system?
- Where is the grant executed (IAM API, cloud console, PAM, IaC)?
- Are expiry, recertification, and event logs configured for new privileges?
- Are **grant events reconciled with approvals** to detect out-of-workflow grants?

A change approved for read-only access does not cover actually granting `iam:*`.

### 14.2. Network/security groups

- Source/destination, protocol, port, IP range, direction, and duration?
- Does it widen paths from the Internet or lower-trust zones?
- Was the policy diff altered after approval?
- Are there negative tests confirming prohibited paths remain blocked?
- Are inventory/flow logs available to detect drift?

### 14.3. Database/schema and data

- Which migration script, checksum, rollback, or roll-forward exists?
- Does it alter classification/retention, delete data, or export to a vendor?
- Do backups and restore tests match the criticality of the data?
- Was the migration tested in an equivalent environment with post-run reconciliation?
- Does the approver hold authority over the data and business impact?

A migration dropping a column does not automatically have a safe rollback, especially if data is already lost. The process must assess **actual recoverability**, not merely accept a line reading "rollback available."

### 14.4. Security logging, detection, and policies

- Does the new rule reduce coverage, raise suppression, or drop severity?
- Are there positive/negative tests and log source checks?
- Does disabling a detector or firewall rule require dedicated Security authority?
- Is there a before/after baseline to detect drift?
- Are controls in place when the approval/gate system itself is modified by the change?

### 14.5. Third-party/vendor changes

- Does SaaS add data flows, OAuth scopes, support accounts, or subprocessors?
- Do contracts, security reviews, and customer/vendor responsibilities change?
- Are notifications sent per contract terms and do access revocation paths exist?
- Do the technical approver and data risk acceptor hold the right roles?

A vendor marking "maintenance completed" does not prove our organization approved the portion of change within our own responsibility scope.

## 15. Normal change workflow from proposal to closure

A complete workflow may include:

1. **Create:** generate change ID, owner, purpose, scope, type, and planned window.
2. **Assess:** evaluate risks, BIA, data flows, dependencies, rollback/recovery.
3. **Prepare:** assemble diff, test plan/results, runbook, required approvals.
4. **Review:** technical/security/business reviews per risk tier.
5. **Approve or reject:** decision bound to actor, authority, scope, version, conditions, and validity.
6. **Check right before execute:** verify approval remains valid; no material diff, scope, or condition changes.
7. **Execute:** only via authorized identity/path, storing deployment audit.
8. **Verify:** smoke tests, security controls, health, rollback triggers, and expected state.
9. **Reconcile:** compare actual diff/artifact/deployment against approved change.
10. **Close:** record outcome, deviations, incidents, evidence, reviewer, and lessons.
11. **Improve:** update templates, policies, monitoring, or address bypasses.

**Closing a change record must never rely solely on "pipeline green."** A passing build and successful deploy can still create overly broad roles or drop logging. High-risk changes require explicit security validation criteria.

### 15.1. Statuses and history

A tracker may use `draft`, `submitted`, `under_review`, `approved`, `rejected`, `scheduled`, `in_progress`, `implemented`, `verification_failed`, `closed`, `cancelled`, and `superseded`.

**Point-in-time status does not replace event history.** Once a ticket is `closed`, determining whether approval preceded deployment still requires inspecting timestamped and versioned event records.

## 16. Emergency changes: urgent without losing accountability

An emergency change may require rapid rollout to **halt an attack, restore service, or address an active risk**. Workflows must allow response while maintaining traceability and appropriate minimum controls.

An internal model may require:

- Clear criteria defining an emergency; never use "missed deadline" as the sole reason.
- Linked incident/change ID, commander, implementer, and activation authority.
- Narrowest necessary scope, validity duration, and restoration conditions.
- Recording pre-execution decisions **when feasible**, or recording justification under the approved urgent path.
- Mandatory audit events, bounded emergency permissions, outcome verification.
- **Retrospective review/post-implementation review** within policy deadlines.
- Investigation when a change is misclassified as emergency.

Distinguish three timestamps:

| Timestamp | Meaning |
|---|---|
| `emergency_declared_at` | Start of situation meeting emergency criteria |
| `executed_at` | Actual change execution occurs |
| `retrospective_review_at` | Post-event review of necessity, scope, outcome, and urgent-process compliance |

If policy permits retrospective review, post-execution review can be **valid under the emergency branch**. However, it **is not "pre-execution approval"**; reporting must accurately distinguish decision types.

### 16.1. Example: isolating a compromised credential

When credential abuse is suspected, IR may need to immediately revoke it and cut sessions. The emergency path can allow an authorized IR actor to execute using an incident ID, IdP logs, recorded timestamps, and subsequent review. Once safe, verify:

- Credentials/sessions are revoked across relevant systems.
- Critical service recovery permissions were not inadvertently broken.
- Permissions are restored under controlled procedures after the incident, leaving no permanent bypass.
- Review determines whether the change stayed within incident scope and whether policy updates are needed.

Never leave emergency permissions active indefinitely or use them for routine releases.

## 17. Standard changes and template-based approval

Repeatable changes can be **pre-authorized** once the organization has verified design, risk level, and execution conditions.

Example of a certificate replacement template:

- Permits only certificates for registered services.
- CA and key/lifecycle rules are pre-approved; no out-of-scope trust policy changes.
- Automatically verifies expiration dates and valid certificate chains.
- Includes canary/smoke tests, rollback, and alerts if TLS drops.
- Records `template_version`, `execution_id`, actor, and artifact checksum.
- When parameters fall outside approved bounds, automatically **denies/escalates to normal review**.

Assurance assessment for standard changes has **two layers**: template approval (**design control**) and whether each execution adhered to the template (**operating control**).

A job running "100 times without incident" does not prove proper scoping if the pipeline still allows arbitrary parameter overrides or 20 runs occurred outside the catalog.

## 18. Approvals and sensitive security changes

Certain changes can weaken the change approval control system itself, such as:

- Disabling Git branch protection.
- Removing security reviewer requirements or editing the approved reviewers list.
- Broadening pipeline IAM roles or CI service accounts.
- Modifying the policy evaluator, thresholds, or allowing unlogged bypasses.
- Disabling audit logs, shrinking retention, or altering evidence deletion rights.
- Changing artifact signing keys, repository trust, or workload identity mechanisms.

These changes should be treated as **high-risk or critical** per policy, with appropriate independent approvers, regression testing, and drift detection.

Some organizations use a **controlled break-glass** model when the primary approval system fails. Define activation criteria, short-lived privileges, independent logging, and retrospective review; never allow break-glass to remain an unmonitored always-on admin account.

## 19. Change approval bypass scenarios

| Bypass | Consequence | Detection and mitigation |
|---|---|---|
| Deploying from personal laptop using cloud token | Bypasses controlled pipeline | Restrict direct deploys, audit cloud APIs, rotate credentials |
| Manual configuration edit in console | Drift from approved IaC | IaC drift detectors, cloud config events |
| Approval bound to commit A, deploy commit B | Unapproved content deployed | Verify digest/commit right at the gate |
| PR author grants themselves reviewer permissions | Violates SoD | Govern RBAC and log policy changes |
| Automation labels ticket "approved" without checks | Fake or unconditioned approval | Verify approval events, actor/authority, policy |
| Downgrading risk tier to low to dodge review | Skips critical checks | Sourced risk rules, approval for overrides |
| Labeling rushed releases as emergency | Normalizes skipping workflow | Track emergency ratio, retrospective audits |
| Narrow scope approved, broad scope deployed | Out-of-scope resources/rights | Compare desired vs. approved diff, deployment audits |
| Toggling feature flag post-release | Enables unreviewed risky feature | Flag governance, production change events |
| Deploying a revoked change | Decision no longer valid | Real-time gates and revocation checks |
| Using static credentials of departed staff | Missing attribution, privilege bypass | Short-lived credentials, identity lifecycle |
| Overwriting approval/deployment logs | Loss of audit evidence | RBAC, append-only/independent logs per risk |

**A dashboard showing 100% approved tickets can be severely misleading** if the denominator includes only created tickets. Reconcile backward from **all actual changes** to uncover ticketless operations.

## 20. Evidence for change approval assurance

Collect evidence for both **design** and **operation**:

| Claim to verify | Appropriate evidence | Limitations to check |
|---|---|---|
| Policy and risk tiers exist | Policies, workflow versions, delegation matrices | Does not prove process adherence |
| Approvers hold sufficient authority | RBAC/delegation history and approval events | Rights may have changed over time |
| Correct artifact reviewed | PR/commits, artifact digests, approval bindings | Branch name is insufficient |
| Pre-deploy approval for normal branch | Approval events and deployment events, timing/sequence | Timestamps may be skewed or altered |
| SoD upheld | Reviewer/author/implementer IDs, privileged admin rights | Do not inspect only UI fields |
| All executions traced | Cloud/IAM/CI/CD logs and source populations | Logs may be incomplete |
| Emergencies follow rules | Incident IDs, rationale, authorization, post-review | Do not use retrospective review to fake prior timing |
| Actual change matches approved scope | Diffs, resource IDs, event audits, config snapshots | Out-of-IaC/PR edits may exist |
| Rollback and verification exist | Test plans/results, deployment health, recovery evidence | "Rollback plan exists" in a ticket proves neither usability nor safety |
| Exceptions properly authorized | Exception approvals, expiry, compensating controls, risk decisions | Exceptions do not make a control compliant |

A screenshot showing `Approved` does not prove actor, authority, timestamp, diff, context, or proper execution. Maintain **event IDs and source links**.

### 20.1. Illustrative evidence manifest

```yaml
evidence_bundle:
  audit_period:
    start_inclusive: "2026-10-01T00:00:00Z"
    end_exclusive: "2026-11-01T00:00:00Z"
  scope: "Production environment for service-order-api"
  control_ref: CTRL-CHANGE-APPROVAL-01
  population_source: "deployment-event-stream"
  sources:
    - "change-request-register"
    - "approval-event-log"
    - "ci-deployment-audit"
    - "cloud-api-audit"
  evidence_items:
    - id: EV-CHANGE-POP-01
      description: "All observed production deployment events"
    - id: EV-APPROVALS-02
      description: "Approval decisions, actors, authority and versions"
    - id: EV-ARTIFACTS-03
      description: "Commit and artifact binding records"
    - id: EV-EXCEPTIONS-04
      description: "Emergency and exception cases"
  quality_requirements:
    - "Export query and filters retained"
    - "Population reconciled with independent deployment logs"
    - "Unknown or unmatched events reported separately"
  reviewer: independent-assurance-reviewer
  assessment_status: not_assessed
```

This example is a **data model**, not a mandated evidence format. All IDs and periods are hypothetical. The `not_assessed` status underscores that listing documents **is not yet a passing control conclusion**.

## 21. Population: source from execution, not just tickets

This is the single most important principle when testing operating effectiveness:

> To know whether all production changes were properly approved, **start from the population of actual changes**, then reconcile backward to requests and decisions.

A ticket-only source can miss:

- Cloud console/API changes outside tickets.
- Direct IAM role grants.
- Urgent hotfixes or shell scripts editing configurations.
- Feature flag toggles inside SaaS platforms.
- Automated jobs modifying resources without human review.
- Partners/vendors holding permissions to modify systems.
- Manual rollbacks or out-of-pipeline database changes.

A reconciliation workflow:

1. Define the change **universe** by scope and period, including event types and assets.
2. Pull the population from **authoritative execution sources** (CI/CD, cloud audit, IAM, DB audit, etc.) rather than solely from the change register.
3. Verify completeness: pagination, log coverage, latency, late events, duplicates, API limits.
4. Normalize actor/target, event time, change ID, artifact digest, deploy ID.
5. Classify normal/standard/emergency based on evidence and policy.
6. Join events against change records, approval events, and applicable rule versions.
7. Categorize **pass/fail/inconclusive**; investigate unmatched events.
8. Record results, limitations, findings, and post-review actions.

### 21.1. Example with an unreconciled population

Suppose cloud/CI/CD logs show **200 actual deployments** in a period:

| Group | Count |
|---|---:|
| Normal changes with valid pre-execution approval | 186 |
| Standard changes matching an approved template | 7 |
| Emergency changes with valid urgent-path evidence | 3 |
| Evidence of process/approval violation | 2 |
| Insufficiently reconciled (missing change ID or log) | 2 |
| **Total** | **200** |

Here **196/200 = 98%** of events have evidence meeting their applicable branch; **2 fail** and **2 inconclusive**. If the requirement mandates **all changes** be governed by rule, you must neither conclude "overall 98% compliant" nor drop the two unknowns from the denominator.

A valid emergency deployment **must not be counted as a normal change approved before execution**; verify it against its dedicated rules.

## 22. Sampling: when needed and its limitations

When a period contains tens of thousands of changes, use layered verification:

- **Full automated reconciliation** on IDs, temporal ordering, status, scope, and machine-verifiable fields.
- **Risk-based deep review** for IAM, network, key, data, emergency, exception, and privileged-actor changes.
- **Random/stratified sampling** for routine operations where methodology fits and the population is complete.
- **Independent challenge** selecting from cloud audit or scanner feeds rather than a list curated by the change owner.

Document **sampling method, population, sample size, error thresholds, inference limits, and tested exceptions**. A sample of 20 tickets handpicked by the administrator is not representative.

### 22.1. Avoiding selection bias

An auditor picking only 50 `closed` change records can miss:

- Deployments without any ticket.
- Rejected tickets where the change executed anyway.
- Changes stuck `in_progress` despite production already changing.
- Emergencies lacking retrospective review.
- Changes with records whose execution exceeded approved scope.

Therefore, test procedures should **start from execution events** and sample across independent sources; unmatched cases require explanation rather than silent exclusion.

## 23. Illustrative SQL reconciling deployments and approvals

Assume **normalized** tables:

- `deployments(deployment_id, change_id, executed_at, environment, artifact_digest, deploy_type)`.
- `changes(change_id, approved_artifact_digest, approved_environment, change_type)`.
- `approval_events(change_id, actor_id, decided_at, decision, approval_event_id)`.

The following query **checks only partial normal-change conditions**: whether an approval preceded deployment for the matching artifact/environment. It **does not verify authority, SoD, expiry, approval conditions, source data quality, or emergencies**.

```sql
WITH normal_deploys AS (
  SELECT d.deployment_id, d.change_id, d.executed_at,
         d.environment, d.artifact_digest
  FROM deployments d
  WHERE d.environment = 'production'
    AND d.deploy_type = 'normal'
    AND d.executed_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
    AND d.executed_at <  TIMESTAMPTZ '2026-11-01 00:00:00+00'
),
checks AS (
  SELECT d.deployment_id, d.change_id,
         CASE WHEN c.change_id IS NULL THEN FALSE
              ELSE TRUE END AS change_found,
         CASE WHEN c.approved_artifact_digest = d.artifact_digest
                   AND c.approved_environment = d.environment
              THEN TRUE ELSE FALSE END AS artifact_scope_matches,
         EXISTS (
           SELECT 1
           FROM approval_events a
           WHERE a.change_id = d.change_id
             AND a.decision = 'approved'
             AND a.decided_at < d.executed_at
         ) AS prior_approval_event
  FROM normal_deploys d
  LEFT JOIN changes c ON c.change_id = d.change_id
)
SELECT deployment_id, change_id,
       change_found, artifact_scope_matches, prior_approval_event
FROM checks
ORDER BY deployment_id;
```

**Important note:** the `prior_approval_event` predicate proves only that *some* approval event exists for that change ID, **not necessarily that the approval bound to the deployed artifact** or remained unrevoked. To draw valid conclusions, a production schema must link approvals to **change version, artifact digest, scope, actor authority, and revocation**. This example intentionally exposes that gap so learners do not mistake a simple query for complete assurance.

For multi-path real changes, population must also incorporate cloud/IAM/database events, not only CI/CD `deployments`.

## 24. Testing change approval design and operation

| Test | Input/scenario | Expected outcome |
|---|---|---|
| **Normal positive** | Change with valid diff, tests, and authority | Gate allows deploy, preserves approval binding |
| **Normal missing approval** | Deployment lacking approval | Gate denies or evidence flags bypass for handling |
| **Approval too late** | Approval event occurs after execution | Marked fail under normal branch |
| **Invalid approver** | Actor lacks authority for risk tier | Not accepted as a valid approval |
| **Self-approval** | Requester/implementer self-approves violating SoD | Rejected or routed to approved exception path |
| **Diff changed** | Commit/artifact altered post-approval | Approval requires re-review per policy |
| **Scope changed** | Staging changed to production, extra resources added | Does not inherit permissions outside scope |
| **Revoked approval** | Decision withdrawn prior to deploy | Gate must deny |
| **Expired window** | Deploy outside approved timeframe | Old approval cannot be used |
| **Bypass CI** | Controlled test of admin editing config directly | Preventive deny or detection and appropriate escalation |
| **Emergency legitimate** | Valid incident ID and emergency actor/path | Follows emergency policy with audit and post-review |
| **Fake emergency** | Routine change labeled urgent to skip review | Detected/invalidated, finding raised |
| **Standard out-of-template** | Runbook parameter exceeds allowed list | Escalated to normal review or denied |
| **Missing telemetry** | Pipeline/cloud log export fails | Test marked inconclusive and data gap opened |
| **Rollback** | Failed deploy rolled back using approved artifact | Controlled and logged, final state verified |
| **Security regression** | Change disables logging or widens policy | Tests detect, control review and response occur |
| **Approval system outage** | Approval system unreachable | Fail-safe or emergency path per policy with independent logs |
| **Post-deploy drift** | Config altered after pipeline pass | Detector alerts on diff and assigns remediation |

Test suites must store **expected/actual**, setup, scope, timing, owner, evidence, and outcome. For negative/bypass tests, use test environments or approved plans; never make destructive production changes merely to prove the system denies them.

### 24.1. Distinguishing test outcomes

- **Pass:** adequate evidence shows the condition is met within scope/period.
- **Fail:** evidence shows an in-scope change violated the condition.
- **Inconclusive:** cannot verify due to missing population, provenance, timing, or mapping.
- **Not applicable:** source condition truly does not apply per approved rationale.

Never turn `inconclusive` into `pass`, nor mark an emergency case fail merely for lacking prior approval when policy explicitly **permits and governs** retrospective review.

## 25. Approval failure and finding management

When an improperly approved change is detected, the finding record should document:

1. **Criterion:** specific change approval requirement and effective version.
2. **Condition:** which event lacked approval, had wrong diff, wrong approver, or wrong timing?
3. **Scope:** targets, environments, risk, period, and population.
4. **Evidence:** source logs, artifacts, approval history, queries, and trace IDs.
5. **Impact:** did the change expand privileges, lose data, disrupt service, or drop telemetry?
6. **Cause:** pipeline bypass, misconfigured policy, excessive rights, untrusted clocks, etc.
7. **Containment:** is rollback, privilege restriction, or IR activation needed?
8. **Owner/deadline:** accountable party and remediation timeframe per risk.
9. **Permanent remediation:** fix privileges, gates, pipelines, workflows, or governance.
10. **Retest:** retest the bypass path and reconcile population post-fix.

**Supplemental post-deploy approval does not erase a violation of a "approve before deploy" requirement.** Retrospective review, risk evaluation, and treatment can occur, yet the prior period's conclusion must reflect the truth.

A finding of **missing logs** does not automatically prove a deployment lacked approval. Separate **evidence gap** from **confirmed control failure**, while checking whether missing audit logs violate separate evidence-management requirements.

## 26. Metrics and reporting for change assurance

| Metric | Purpose | Reliability caveats |
|---|---|---|
| **Authorized deployment coverage** | Share of executions with approval per applicable branch | Denominator from execution, not tickets |
| **Unmatched deployments** | Changes lacking full approval/change links | Investigate; do not auto-mark pass or fail |
| **Unauthorized change count** | Count of confirmed non-compliant changes | Stratify by criticality and impact |
| **Emergency change ratio** | Signal of urgent-path usage | High ratio is not automatically abuse; check context |
| **Overdue retrospective reviews** | Urgent changes missing timely post-review | Measure against effective emergency policy |
| **Approval-to-deploy latency** | Time from approval to execution | Too long can yield stale approvals; short isn't always good |
| **Diff mismatch incidents** | Deploys mismatching approved artifact/diff | Supply-chain risk or bypass indicator |
| **Self-approval violations** | Uncontrolled SoD risk | Reconcile effective rights, not just ticket names |
| **Policy gate bypass attempts** | Attempts/paths executing outside gates | Can rise as detection improves |
| **Post-change verification failures** | Changes causing unintended impacts | Break down by risk tier and criticality |
| **Unknown data coverage** | Missing CI/cloud/IAM audits making conclusions insufficient | Null/unknown must never count as compliant |
| **Approval policy drift** | Guardrails edited outside process | Requires separate versioning and change logs |

To curb **Goodhart/gaming**, do not rely solely on `approved tickets / all tickets`. A team could open tickets only for approved deploys, keeping the dashboard at 100%. Compare the **deployment/actual change population** against the register and flag missing IDs.

### 26.1. Coverage metric formulas

\[
\mathrm{AuthorizedCoverage} =
\frac{\mathrm{VerifiedAuthorizedExecutions}}
{\mathrm{AllConfirmedInScopeExecutions}}\times 100\%.
\]

Report alongside:

\[
\mathrm{UnknownRate} =
\frac{\mathrm{ExecutionsWithInsufficientEvidence}}
{\mathrm{AllConfirmedInScopeExecutions}}\times 100\%.
\]

If there are **196 authorized**, **2 unauthorized**, and **2 unknown** out of **200 executions**, that gives `98%` evidenced authorized and `1%` unknown. However, **this coverage rate does not turn "all changes approved" into a pass**; the two failures and two unknowns must be addressed.

## 27. Case study: IAM change exceeding approved content

**Hypothetical scenario:** an order-service release team needs permission for the app to read a reporting S3 bucket. Ticket `CHG-072` is approved for the service role to **read** one bucket in production account A. The team deploys via IaC through a pipeline.

### 27.1. Expected vs. actual events

- **Requested change:** add `GetObject` permission on bucket X, no trust policy change.
- **Approval:** an authorized reviewer approves commit `A` for production environment A.
- **Post-approval change:** commit `B` adds write/delete rights and widens resource scope.
- **Deployment:** pipeline builds an artifact from commit B and allows deployment because it checks only whether the ticket status is `Approved`.
- **Outcome:** the role gains overly broad permissions; cloud logs capture the policy update, yet the workflow raises no mismatch alert.

### 27.2. Which controls failed

| Control | Expectation | Observation | Conclusion |
|---|---|---|---|
| Diff-bound approval | Commit B requires re-review | Old approval reused | Fail |
| Artifact/scope gate | Reject if digest or policy delta diverges | Checked only ticket status | Fail |
| Least privilege review | Write/delete rights require justification | Never reviewed in proposal | Unmet |
| Change execution audit | IAM policy update logged | Event ID and actor recorded | Partial useful evidence |
| Drift/detection | Detects privilege expansion beyond scope | No alert | Gap requiring verification |
| Post-change validation | Reconcile actual policy vs. approved scope | App smoke test only | Failed verification scope |

### 27.3. Remediation and retest

1. Immediately assess whether the escalated rights were used or require IR/containment.
2. Revoke/tighten permissions back to safe scope under proper authority; check side effects.
3. Bind approvals to **commit/artifact digest**, environment, and IAM policy diffs.
4. Configure the pipeline to require re-review on new PR commits and **deny on mismatch**.
5. Restrict direct IAM changes outside workflow; add reconciliation.
6. Run negative test adding write permissions post-review: gate must reject.
7. Re-verify cloud IAM policies and audit events; document finding, owner, deadline, and result.
8. Inspect other deployments in the period to check if the failure mode happened more broadly.

**Assurance conclusion:** the initial ticket held an approval, yet **does not prove deployment B was approved**. This is an unauthorized out-of-scope change; never write "approved by reviewer A" for the new permissions.

## 28. Traceable YAML change record template

The template below is an **illustrative internal record model**, not a production API or CI/CD config.

```yaml
change:
  change_id: CHG-2026-0142
  version: "2"
  title: "Restrict admin ingress for order service"
  type: normal
  risk_tier: high
  status: under_review

scope:
  service: order-service
  environment: production
  cloud_account: account-a
  resource_ids:
    - sg-order-admin
  change_window:
    start: "2026-12-02T01:00:00Z"
    end: "2026-12-02T02:00:00Z"

proposed_change:
  source_revision: "source-commit-example"
  artifact_digest: "example-digest-not-a-real-sha256"
  configuration_diff_ref: DIFF-2026-041
  expected_result: "Admin ingress limited to authorized network"
  rollback_plan_ref: RUNBOOK-ROLLBACK-ORDER-01

assessment:
  risk_scenario_ref: RISK-ADMIN-INGRESS-007
  security_impact_review_ref: REV-SEC-2026-058
  required_tests:
    - "positive authorized access"
    - "negative external access"
    - "existing service connectivity"
  test_evidence_refs: []

approval:
  policy_ref: POLICY-CHANGE-APPROVAL-v3
  status: pending
  required_roles:
    - technical-owner
    - security-reviewer
  decision_events: []
  valid_only_for_artifact_digest: "example-digest-not-a-real-sha256"
  auto_invalidate_on_material_diff: true

execution:
  deployment_id: null
  executed_at: null
  execution_actor_ref: null
  artifact_digest: null
  actual_diff_ref: null

verification:
  security_tests: not_run
  business_smoke_tests: not_run
  reconciliation_result: pending
  evidence_refs: []

governance:
  change_owner: platform-team
  business_owner: order-operations
  reviewer: independent-assurance
  audit_trail_ref: AUDIT-CHG-2026-0142
```

Fields `status: under_review`, `approval.status: pending`, and `execution.deployment_id: null` emphasize this record is **not yet approved and not yet deployed**. IDs and thresholds are hypothetical.

In real systems, representations of approvals, policies, artifacts, and revocations must be designed with **edit permissions, audit trail protection, and effective dates**. An arbitrarily editable YAML file is not a trustworthy approval source.

## 29. Practical lab: designing Change Approval for an e-learning platform

**Context:** a learning platform comprises a student API, payment service, IAM system, cloud network, databases, and SIEM. Teams deploy via Git + CI/CD, though several admins still hold direct cloud console edit rights. Security wants to prove **all production changes with security impact are properly approved**, while still enabling incident response.

Complete the following:

1. Write a **risk statement**, security objective, and **control requirement** for change approval. State scope and justified exclusions.
2. Classify at least **six changes** as standard, normal, or emergency and explain by risk tier: UI copy, IAM privilege elevation, firewall edit, cert rotation, disabling a detection rule, locking an account during an incident.
3. For an **IAM change**, create a request with ID, before/after privileges, owner, risk, artifact/diff, tests, rollback, and timing.
4. Build an **approval policy** across risk tiers, defining roles and SoD; specify when Security/Business/Legal authority is required.
5. Describe the flow **PR → build → artifact → approval → deploy → verification**, marking gate stops when diffs change or approvals expire.
6. Create a table of **bypass paths**: console, API, out-of-pipeline IaC, vendor, emergency, feature flags, and DB scripts.
7. Identify authoritative population sources for actual changes without relying solely on change tickets; explain how to verify cloud audit completeness.
8. Write at least **four negative tests**: post-execution approval, mismatched digest deploy, self-approval, direct cloud role grant. State expected results and evidence.
9. Design a **standard change template** for credential rotation with guardrails, parameter bounds, and out-of-template detection.
10. Build an **emergency flow** for a credential exposure incident, including incident ID, authorized actors, logs, expiry, and retrospective review.
11. Use a hypothetical dataset: 200 production executions, 186 approved normal, 7 template-compliant standard, 3 valid emergency, 2 unauthorized, 2 unknown. Compute percentages and explain why compliance of all changes cannot be concluded.
12. Build an evidence manifest with `deployment_id`, `change_id`, `approval_event_id`, `actor`, `artifact_digest`, `executed_at`, `policy_version`, and `test_result`.
13. Simulate an event missing logs due to a collector failure; choose `pass`, `fail`, or `inconclusive` and specify a verification plan.
14. Draft a finding where CI policy checks only ticket status rather than artifact digest. Define remediation and retest.
15. Design a dashboard showing authorized coverage, unknowns, mismatches, overdue emergency reviews, owners, and next actions.

**Success criteria:** an independent assessor can verify **who authorized which exact change, under what rules and evidence, before/after which timestamps; whether execution matched scope; whether out-of-workflow paths were detected; whether emergencies followed the urgent branch; and whether deviations have owners and retests**.

## 30. Key takeaways

**Change approval is an authoritative decision bound to a specific change and execution conditions**, not an `Approved` status label. Control quality depends on **scope, risk classification, right actor, exact content/digest, proper timing, SoD, bypass prevention, and reconciliation against actual deployment events**.

Practice chain:

**Risk/requirement → request + impact/diff → technical/security review → authorized decision → pre-execution gate → audited deploy → verify and reconcile → finding/remediation/retest.**

In the **SECURITY_SECURITY_ASSURANCE** program, a change is **properly governed** only when you can answer: *what changed, who is accountable, who approved which piece, whether the decision remained valid at deployment, whether deployed content matched, whether evidence is complete, and how gaps were resolved*. Missing logs do not mean zero violations; having a ticket does not mean authorized; post-deployment approval does not erase an earlier approval process gap.
