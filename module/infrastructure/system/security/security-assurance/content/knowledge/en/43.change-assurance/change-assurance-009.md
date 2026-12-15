# Traceability change — Change traceability in security assurance

## 1. Why is change traceability needed?

A system may pass a security assessment today yet lose its secure state after a single change to source code, configuration, access permissions, infrastructure, or operational processes. Therefore, a **security assurance** program must be able to answer: *On what decision, what evidence, and with what post-deployment outcome was every change permitted into the live environment?*

**Change traceability** is the ability to link and retrieve information related to a change across its entire lifecycle: need and risk → control requirement → change scope → assessment/approval → modified artifacts → tests and outcomes → release/deployment → post-deployment observation and confirmation. Links must point to the **exact version** that was reviewed, tested, and put into operation.

For example, when a production service account's privileges are expanded, the assurance team must determine:

- Why did the service need new permissions, and what risk is being accepted?
- Which exact policy/permissions changed? Who implemented it and who held approval authority?
- Which tests proved the new permissions are sufficient without over-granting?
- Which configuration was actually deployed, in which environment, and when?
- Is there evidence verifying runtime state, anomaly monitoring, and a rollback plan?

**Traceability is not merely storing Git history or deployment logs.** History only tells what happened inside one system; traceability proves the relationships connecting *purpose, decisions, technical changes, security controls, and operational state*.

### Learning objectives

After this lesson, learners can:

1. Define the link chain and minimum data fields required for a change to be auditable.
2. Design bidirectional traceability across risks, requirements, artifacts, tests, and deployments.
3. Build evidence bound to immutable versions with clear provenance and timestamps.
4. Apply automated checks to detect changes lacking approvals, tests, or post-deployment verification.
5. Handle traceability for emergency changes, out-of-process changes, and configuration drift.

## 2. Scope and core concepts

In the context of **SECURITY_SECURITY_ASSURANCE**, changes can affect security objectives, control design, test outcomes, or audit evidence. Traceability targets must not be limited to application source code.

| Change type | Examples | Trails to connect |
| --- | --- | --- |
| Source code | Editing API auth, authorization checks | Security requirement, pull request, commit, tests, build, deployment |
| Infrastructure as Code (IaC) | Editing security groups, IAM policies, KMS policies | Ticket, plan/diff, permission review, apply run, resource state |
| Runtime configuration | Toggling feature flags, editing timeouts/sessions | Request, edit privileges, before/after config, change logs, runtime check |
| Identity and access | Adding roles, granting temporary privileges | Principal, scope, expiry, approval, grant/revocation logs |
| Dependencies | Upgrading libraries, container images, or base OS | Vulnerabilities/risks, SBOM, versions, scan outputs, released artifact |
| Controls or policies | Changing MFA conditions, log retention windows | Security objective, control, impact, decision, tests, compliance reports |
| Urgent operations | Production hotfix, temporarily disabling a control | Incident, decision maker, exception bounds, post-review, and restoration |

Three concepts to distinguish:

- **Change management** coordinates proposing, reviewing, scheduling, deploying, and closing changes.
- **Version/history tracking** records versions or events as they occur.
- **Change traceability** connects all of that evidence into a chain sufficient to verify validity, impact magnitude, and security posture of a change.

### Forward traceability and backward traceability

**Forward traceability** starts from a risk, requirement, or control to locate all related changes and verification results. Example: `CTRL-IAM-04` requires least privilege → which IAM changes touched that control → on which deployments did the corresponding tests run?

**Backward traceability** starts from an active production change and traces back to its artifact, commit, ticket, rationale, approval, and originating requirement. Example: an IAM policy currently grants permissions → which run updated it → using which artifact/diff → who approved → why was granting it allowed?

Both directions are essential. Forward-only makes catching out-of-process changes difficult; backward-only struggles to prove every security requirement was implemented and tested.

## 3. End-to-end linking model

```mermaid
flowchart LR
    R["Risk / incident / need"] --> C["Requirement / security control"]
    C --> T["Change record / ticket"]
    T --> D["Impact assessment and approval"]
    D --> P["PR / config / IaC diff"]
    P --> V["Testing and policy checks"]
    V --> B["Build / immutable artifact"]
    B --> X["Deployment per environment"]
    X --> O["Runtime verification / monitoring"]
    O --> Z["Change closure / post-review"]
```

The diagram shows a logical sequence; in practice, many links are **many-to-many**. One ticket may span multiple repos and multiple controls; one test may cover multiple requirements. Traceability designs should label relationship types—such as `addresses`, `modifies`, `validated_by`, `approved_by`, `deployed_as`—rather than pasting bare URLs.

A complete record can contain these components:

| Component | Minimum information | Audit question |
| --- | --- | --- |
| Identity | Unique `change_id`, type, status, accountable owner | Which change is this, and who owns it? |
| Origin | Ticket/incident, business rationale, requirement, risk/control IDs | Why is the change needed? |
| Scope | Assets, systems, environments, data, before/after version diffs | What is affected? |
| Assessment | Impact analysis across CIA, privileges, data, dependencies; risk rating | What new or residual risks exist? |
| Decision | Authorized approver, outcome, timestamp, validity scope | Who accepted it and under what conditions? |
| Execution | PR, commit SHA, config version, artifact digest, run ID | Which exact revision changed? |
| Verification | Test cases, results, policy scans, executor, outputs | What evidence proves requirements were met? |
| Deployment | Environment, targets, timing, executor/system, rollback | What is running and where? |
| Post-review | Runtime state, telemetry, alerts, reconciliation against expected | Does the live system match the approved version? |
| Closure | Status, findings, exceptions, evidence paths, retention period | When and why was it closed? |

**Not every change requires the exact same set of approvals or tests.** Evidence depth depends on risk level and internal policy rules; however, for any change affecting security controls, there must always be a trail linking version, decision, and verification results.

## 4. Designing durable IDs and trustworthy evidence

A URL pointing to `main`, a live config file, or a constantly updating dashboard cannot reliably prove historical state. Weeks later, content at that link may bear little resemblance to what was approved. Sound evidence requires:

1. **Immutable identifiers:** `change_id`, commit SHA, pipeline run ID, artifact digest, policy version, deployment ID, cloud audit event ID.
2. **Context:** timestamps (preferably UTC), environment, assets, human or service identity, test conditions, and outcome status.
3. **Authoritative sources:** VCS, CI/CD, ticketing systems, cloud/IAM audit logs, test reports; write/edit/delete permissions tightly controlled.
4. **Integrity:** versioned snapshots, checksums, or signatures where appropriate; defined access policies and evidence retention periods.
5. **Reproducibility:** show which commit/artifact tests ran on; which artifact entered which environment; and post-deployment state vs. approved baseline.

Distinguish **integrity** from **correctness**: a checksum proves an artifact has not changed since a reference value, not that its contents were thoroughly tested. Conversely, passing tests on a different commit do not prove the running version is safe.

The illustrative data model below demonstrates structure; IDs and results are hypothetical.

```yaml
change_id: CHG-2026-0042
title: Restrict object read permissions for reporting service
reason:
  request_id: REQ-417
  risk_id: RISK-018
  control_ids: [CTRL-IAM-04, CTRL-LOG-03]
owner: team-data-platform
scope:
  system: reporting-service
  environment: production
  asset: iam-role/reporting-reader
  before_revision: iam-policy@a73c91
  after_revision: iam-policy@d82f4e
assessment:
  risk_level: high
  concerns: [least-privilege, access-logging]
approval:
  decision: approved
  record_id: APR-981
  approver_role: security-owner
  approved_at: "2026-11-10T08:30:00Z"
implementation:
  pull_request: 318
  commit_sha: "9a6d0c1f2b3e4d5a6c7e8f90123456789abcdef0"
  pipeline_run_id: "ci-5721"
  artifact_digest: "sha256:<stored-artifact-digest>"
verification:
  test_run_id: "sec-test-903"
  positive_case: passed
  negative_case: passed
  policy_scan: passed
deployment:
  run_id: "deploy-570"
  deployed_at: "2026-11-10T10:15:00Z"
  runtime_revision: iam-policy@d82f4e
  post_deploy_check: passed
closure:
  state: closed
  evidence_package: "evidence/CHG-2026-0042/"
```

Strings like `sha256:<...>` are illustrative placeholders; production systems must record **real digest values** and store evidence in a governed repository. Never place secrets, tokens, passwords, sensitive user data, or excessive raw logs into change records.

### Traceability graph and consistency rules

Each entity can be modeled as a node and each relationship as an edge:

- `REQ-417 --requires--> CTRL-IAM-04`
- `CHG-2026-0042 --addresses--> REQ-417`
- `CHG-2026-0042 --modifies--> commit:9a6d0c1...`
- `commit:9a6d0c1... --validated_by--> sec-test-903`
- `deploy-570 --deployed_from--> artifact:<digest>`
- `deploy-570 --verified_by--> runtime-check-570`

When querying, confirm the tested commit produced the artifact and the deployed artifact digest matches the recorded digest. Otherwise, the evidence chain breaks even if every URL resolves. For direct config deployments producing no binary, use **configuration revision/hash, approved diff, and apply event ID** as equivalent identifiers.

## 5. Practical scenario: modifying an IAM policy in production

Suppose `reporting-service` currently holds read permissions across every object in a data bucket. The security objective is restricting permissions to the `reports/` prefix and ensuring accesses are auditable via logs.

**Step 1 — Create request and assess impact.** The system owner opens `CHG-2026-0042`, linking `CTRL-IAM-04` (least privilege) and `CTRL-LOG-03` (access logging). Scope covers `iam-role/reporting-reader`, target bucket, dependent services, risk of breaking valid access, and risk of over-privilege. Prepare a bounded rollback plan and accountable owner.

**Step 2 — Implement as versioned configuration.** PR #318 modifies the IAM policy; reviewers inspect the *before* and *after* permission diff. Excerpt of the post-change object-read policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::example-reporting-data/reports/*"]
    }
  ]
}
```

This is only one illustrative statement. Effective permissions still depend on other policies and control layers (identity/resource policies, permission boundaries, SCPs if present). Therefore, testing must evaluate **effective permissions**, not merely JSON text.

**Step 3 — Verify and approve.** Pipeline runs syntax checks, IaC policy checks, and permission tests: role reads valid objects under `reports/`, cannot read objects outside that prefix, and holds no write actions unless granted elsewhere. Results, commit, and test environment are archived under a run ID. Approvers review test results and risk assessment before authorizing production deploy.

**Step 4 — Deploy and confirm.** Deployment logs record the actual applied configuration revision; post-deployment verification reads back live config/permissions, confirms expected role behavior, logs cloud audit event IDs, and monitors access errors. Close the ticket only after post-deploy verification is linked.

**Step 5 — Query back during audits or incidents.** If a month later the role is found reading objects outside `reports/`, investigators compare runtime state against `deploy-570`'s revision, trace subsequent changes, and isolate whether the cause was an added policy, drift, an alternate deployment path, or flawed effective-permission evaluation. Traceability accelerates narrowing hypotheses, though it does not guarantee zero misconfigurations by itself.

### Requirement–evidence matrix for the example

| Requirement / control | Implementation decision | Specific check | Evidence to retain |
| --- | --- | --- | --- |
| `CTRL-IAM-04`: least privilege | Grant only `s3:GetObject` on `reports/` prefix | Allow and deny cases; effective permission evaluation | Policy diff, commit/revision-bound test report |
| `CTRL-LOG-03`: traceable access | Use audit mechanism matching accessed resource | Confirm sample access event ingested per enabled config | Audit config, sample event ID, post-review result |
| `RISK-018`: avoid service outage | Monitored rollout and recovery plan | Smoke test legitimate access; watch `AccessDenied` errors | Deployment run, smoke test output, monitoring logs |

## 6. Integrating traceability into SDLC and operations

Effective designs collect evidence **as events occur**. Gathering screenshots and chat logs at quarter-end typically loses timestamps, versions, or executors.

| Phase | Required action | Automatable gates |
| --- | --- | --- |
| Intake | Create `change_id`; link request, system, control/risk, and owner | Reject changes missing mandatory identifiers/scope |
| Pre-edit | Impact assessment, risk rating, and recovery plan | Enforce reviewers/gates by change type and risk level |
| PR / IaC | Bind ticket to PR, commit, policy diff, and test cases | Branch protection, reviews, secret and policy checks |
| Build / verify | Record commit, test runs, results, artifact digest/SBOM as suited | Block build or promotion when mandatory requirements fail |
| Deploy | Validate artifact, approval decision, target environment | Block deploy on digest/approval mismatch |
| Post-deploy | Reconcile runtime, monitor, log drift/exceptions, and close ticket | Prevent closure if mandatory verification evidence is missing |

Logic checks for production deployment can be expressed in pseudocode:

```text
ALLOW_DEPLOY(change, artifact, environment) =
    change.id exists
    AND change.scope includes environment
    AND required_approvals_are_valid(change, environment)
    AND test_report.commit == artifact.source_commit
    AND test_report.result == "passed"
    AND artifact.digest == deployment.requested_digest
    AND no_unresolved_blocking_finding(change)

AFTER_DEPLOY:
    record(deployment_id, artifact_digest, target, timestamp)
    compare(runtime_revision, approved_revision)
    attach(post_deploy_evidence)
    close_only_when(required_post_checks_pass)
```

Pseudocode expresses **verification constraints**; `required_approvals_are_valid` cannot simply assume existence of an approver name suffices. Verify authority, expiry, approval conditions, and separation of duties per policy. Different environments and risk tiers require tailored gate policies.

### Emergency changes, exceptions, and manual deployments

During severe incidents, rapid deployment may precede certain standard steps. Even then, the trace record must capture:

- Incident ID, requester, scope, and emergency rationale.
- Decision maker's identity, emergency privileges used, and timestamps.
- Before/after artifact or configuration, commands/actions, and target audit events.
- Minimal checks completed, residual risks, and monitoring conditions.
- Post-review deadline, owner completing deferred approvals/tests, temporary privilege revocation time, and control restoration results.

For instance, when temporarily widening a firewall rule to restore connectivity, do not treat closing the incident as completing assurance. The change record must link to a time-bound exception, evidence of who opened the rule, live rule status, and proof the rule was revoked or formally accepted.

If an **out-of-process change** is detected (direct cloud console edit, role granted outside IaC, mismatched artifact digest), open an event/investigation record, preserve the audit trail intact, and link corrective actions. Never edit historical records to make it look like the change was approved on time.

## 7. Traceability quality controls and gap detection

Automated checks can surface the following issues once data syncs across ticketing, VCS, pipelines, CD, IAM, and cloud audits:

| Signal | Example | Action |
| --- | --- | --- |
| Orphan change | Production deploy lacks valid `change_id` | Block if policy demands; open investigation if deployed |
| Version mismatch evidence | PR tested commit A; deploy used artifact from commit B | Require evidence/tests matching the deployed artifact |
| Out-of-order approval | Approval created after a normal deployment | Flag anomaly; verify whether emergency workflow applied |
| Missing security tests | IAM policy modified without negative tests | Supplement effective-permission verification |
| Missing runtime confirmation | Pipeline passed yet runtime shows drift | Reconcile configuration and remediate or accept exception |
| Broken links | Evidence URL points to a purged CI job | Restore snapshot or archive evidence per retention rules |
| Overdue exceptions | Elevated privileges not revoked on schedule | Alert owner, resolve exception, update status |

### Tracking metrics

Metrics usable for continuous security assurance:

- **Traceability coverage rate:** in-scope production changes with complete mandatory links / total in-scope production changes in the period.
- **Deployed artifact match rate:** deployments successfully reconciled by digest/revision / total deployments requiring reconciliation.
- **On-time post-review completion rate:** changes requiring post-review completed on time / total changes requiring post-review.
- **Count of unauthorized or drifted changes**, broken down by impact severity and time to remediate.
- **Evidence retrieval latency:** time from audit request to assembling a complete dossier with IDs, versions, and verification outcomes.

Metrics are meaningful only when denominators, environment scopes, and exceptions are explicitly defined. A dashboard claiming 100% of tickets have URLs proves nothing if those URLs point to unrelated builds.

## 8. Packaging evidence for audits and investigations

When assessing a change, assemble an **evidence package** by `change_id`: rationale/risk/controls, timestamped approvals, before/after diffs, commit and artifact identifiers, test reports, deployment events, post-review outcomes, exceptions, findings, and closure decisions.

Reviewing an evidence package should verify sequentially:

1. **Completeness:** Are all mandatory nodes and relationships present per the change's risk class?
2. **Consistency:** Do tests, approvals, artifacts, deployments, and runtime reference the exact same revision/target?
3. **Chronology:** Does the sequence request → approval → deployment → post-review comply with policy, including declared exceptions?
4. **Integrity:** Can checksums/signatures, access permissions, edit logs, and record origins be verified?
5. **Effectiveness:** Do tests and post-reviews actually prove relevant controls, including failure/negative cases where needed?
6. **Retention:** Can authorized reviewers access the evidence throughout required retention periods?

Store sensitive evidence in restricted-access vaults with proper retention; keep change records limited to IDs/metadata or controlled links. Never dump raw logs containing personal data, secrets, or exploit details into general tickets.

**Audit caveat:** a complete traceability chain proves the organization can explain and verify a change at a point in time. It is one piece of assurance—it does not replace control design assessment, independent testing, or continuous monitoring.

## 9. Common implementation mistakes and fixes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Each tool uses isolated IDs with no mapping | Cannot connect ticket ↔ artifact ↔ deploy | Standardize `change_id`; sync links via APIs/events |
| Relying on mutable branch names or tags | Uncertain which version was actually tested | Record commit SHA, digest, and timestamp |
| Treating PR review as production approval | Approver lacks environment/risk authority | Separate code review, security sign-off, and deploy approval |
| Collecting only positive test results | Over-broad grants slip past undetected | Add negative tests, effective-permission checks, regressions |
| Assuming deploy success equals right runtime | Misses drift, silent rollbacks, or manual edits | Read back target state/config and link post-reviews |
| Recording evidence manually weeks later | Missing events, versions, out-of-order trails | Capture events automatically at PR/build/deploy and protect audit logs |
| Stuffing everything into one massive ticket | Hard to search, leaks sensitive data, fragile history | Keep metadata, IDs, and links to controlled evidence stores |

## 10. Applied exercises

**Scenario A — Tested wrong version.** An authentication config change has a passing test report for commit `abc123`; the deployed artifact came from `def456`. Ticket and PR are both approved. Can the change record be closed?

*Answer hint:* Insufficient evidence. Inspect the diff between both commits, check the artifact's build origin, and rerun/collect tests matching the live `def456` version; also re-evaluate approval scope if content changed.

**Scenario B — Emergency privilege grant.** On-call edits an IAM policy directly while the IaC pipeline is down to restore service. List at least five traces that must be preserved.

*Answer hint:* Incident/change ID, emergency rationale, identities of executor and urgent approver, cloud audit event ID and timestamp, before/after policy diff, effective permission scope, post-edit verification, post-review deadline, and evidence of IaC reconciliation.

**Scenario C — Audit inquiry.** An auditor asks: "Are changes affecting `CTRL-IAM-04` over the past month still running and verified?" Describe how to query this.

*Answer hint:* Trace forward from `CTRL-IAM-04` to in-period change IDs, linking commits/diffs, test reports, decisions, deployment IDs, and current runtime state; distinguish rolled-back, active, excepted, and evidence-gap cases. Then sample backward from live IAM resources to uncover ticketless changes.

### Self-assessment checklist

- Bidirectional traceability exists from **requirements/controls to changes** and from **production state back to originating decisions**.
- Every technical artifact specifies exact commit, revision, digest, and environment.
- Approvals carry clear actor/authority, timestamp, scope, and applicability conditions.
- Test results link to security criteria and include necessary negative/failure cases.
- Runtime state and drift are verified; exceptions have owners, expiries, and resolution paths.
- Evidence packages uphold integrity, access control, and audit retrievability.

When these criteria hold, **change traceability** builds an evidence chain keeping security assurance effective across system evolution and operations: changes can be explained, actual deployments verified, and gaps between control design and live state resolved swiftly.
