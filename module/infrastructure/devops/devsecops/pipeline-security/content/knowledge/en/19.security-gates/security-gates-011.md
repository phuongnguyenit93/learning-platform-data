# Recording Decision Rationale and Evidence Linked to the Exact Run

A security gate can block or permit merges, publications, promotions, or deployments. When explaining why a pipeline allowed an artifact forward, storing only a `passed` status is insufficient. Teams must know which exact run performed the evaluation, which source code and artifact were inspected, which policy version applied, which evidence was read, which person or workload made the decision, and whether any exceptions or approvals were involved.

Within **DEVSECOPS_PIPELINE_SECURITY**, every gate decision must be recorded in a record traceable to the exact workflow run and attempt, source revision, artifact digest, and environment. Records must capture both outcome and rationale, input data, policy, identity, and timestamp. Across retries, policy edits, or artifact updates, separate evaluations must remain distinct. The goal is enabling auditors or incident responders to reconstruct decisions from evidence rather than guessing from current dashboard states.

## 1. Why Pass/Fail Status Alone Is Insufficient

Aggregate status indicates the final outcome while discarding decision context. Two runs may both read `passed` yet stem from different commits, artifacts, policies, or evidence. A `failed` run might fail due to threshold-breaching findings, scanner outages, missing attestations, or network errors.

With status alone, organizations struggle to answer:

- Which run evaluated the currently deployed artifact?
- Did the executing workflow match a reviewed revision?
- Which policy and ruleset versions did the gate enforce?
- Did scanners finish complete coverage or return partial results?
- Which finding caused the gate to fail, or why was a finding accepted?
- Did anyone bypass the gate, approve an exception, or alter policy?
- Is the evidence used for the decision intact and verifiable?
- Did the artifact change after the gate passed?

A decision is trustworthy only when outcomes bind to the exact evaluated subject and supporting data remains accessible and verifiable later.

## 2. Identifying the Exact Execution Run

Do not rely solely on workflow name or run number as a complete identifier. Pipelines can execute multiple runs for the same commit, retry jobs, rerun with altered parameters, or run distinct workflows in the same repository.

Records must link at minimum:

- CI platform, organization/project, and repository.
- Workflow/pipeline ID, definition path, and workflow file revision.
- Workflow run ID, attempt, job ID, and step/gate ID.
- Trigger: pull request, push, tag, schedule, dispatch, or other event.
- Full checked-out commit SHA; for pull requests, distinguish head commit from merge commit.
- Branch/tag, pull request ID, and review status if relevant.
- Start time, end time, and standard timezone, preferably UTC.
- Outcomes and completion status of each gate-dependent job.

Run IDs must pair with platform and repository because the same numeric ID can recur across projects. Attempts must also be recorded: retries may use different runners, caches, dependencies, or external states than initial attempts.

## 3. Binding Decisions to Specific Artifacts and Environments

Gates can evaluate source before build, artifacts post-build, or configurations pre-deploy. Records must state exactly what the gate evaluated.

For source:

- Repository and commit SHA.
- Pull request/review reference and working-tree state.
- Submodules, dependencies, or supplemental sources affecting output.

For artifacts:

- Name, type, version, and registry repository.
- Immutable digest of the evaluated image/package/binary.
- SBOM, provenance, signatures, and attestations referencing that exact digest.
- Relationship among scanned, published, and deployed artifacts.

For deployments:

- Environment ID, cluster/project/account/namespace, or corresponding target.
- Deployed artifact digest and configuration revision.
- Deploy workflow, deployer identity, and related approvals.
- Rollout results, health checks, or live state if gates depend on them.

Never log only mutable tags such as `stable` or `production`. Tags move; decisions must link to exact digests. If an artifact changes after passing a gate, prior decisions do not automatically carry over to new content.

## 4. Recording the Exact Policy and Configuration Applied

Gate outcomes depend on policy. If policy updates after a run, saving only the current policy name cannot reconstruct past decisions.

Capture:

- Policy ID and policy-as-code version or commit SHA.
- Ruleset, thresholds, severity mappings, and mandatory conditions.
- Scanner, plugin, rule-pack versions, and scan configuration.
- Policy-referenced data sources, such as vulnerability databases or allowlists.
- Gate parameters and environment selections affecting the decision.
- Exceptions, suppressions, baselines, or overrides active at evaluation time.
- Policy effective timestamp and approving person/team.

If policies are pulled from a separate repository or service, store the immutable revision or policy content digest. Avoid recording only branch names like `main`, since contents can change after the run completes.

## 5. Storing Input Evidence Behind the Decision

Records must carry enough detail to show what the gate relied on. Embedding large files directly inside one record is unnecessary; immutable references to reports or evidence stores suffice as long as targets remain accessible throughout retention.

Example evidence by gate type:

| Gate type | Evidence to link |
|---|---|
| SAST | SARIF report, scanner/rule version, file scope, findings, and triage states |
| SCA | SBOM, dependency tree, advisory snapshot, packages/versions, and policy results |
| Secret scanning | Finding ID, redacted secret type, location, revocation state, and rescan output |
| IaC/policy | Evaluated plan or manifest, policy version, resources, and violations |
| Container/image | Image digest, SBOM, scan report, base image, and signature verification results |
| Provenance | Attestation, subject digest, builder identity, source/materials, and signature |
| Deploy approval | Deployment request, environment, approver, ticket, and deployed digest |

Store digests of each report or evidence file to detect tampering. When reports contain source code, secrets, or sensitive vulnerability details, apply appropriate read restrictions and retention. Never copy secret values into decision-record explanations.

## 6. Distinguishing Outcome, Rationale, and Execution State

Gates should distinguish at least three execution states:

- **Passed:** all mandatory checks ran successfully and policy conditions were satisfied.
- **Failed:** policy conditions failed or risks exceeded defined thresholds.
- **Incomplete/Indeterminate:** insufficient data to decide, such as scanner timeouts, missing permissions, unloaded reports, or incomplete scan scope.

Then record the corresponding business decision: allow, block, allow with approved exception, or manual review required. Never fold `incomplete` into `passed`. If an organization chooses fail-open for a specific operational failure, log policy, rationale, scope, and approver; never allow silent fail-open behavior.

Rationales must be explicit. For example, "passed because zero new Critical/High findings exist in scanned source scope and all mandatory jobs completed" is far more useful than "security passed." For failures, name the failing finding/policy rule and required remediation steps.

## 7. Recording the Person or Workload Making the Decision

While CI evaluates automatically, records must identify the acting identities. Distinguish builders, scanners, policy evaluators, approvers, and bypass actors.

Capture:

- Workload identity/service account, issuer, and audience when using OIDC/federation.
- Repository, workflow, job, and environment the identity may represent.
- Human approver or manual operator using appropriate internal IDs.
- Role and authority scope at decision time.
- Authentication source and related request/correlation ID.
- Timestamp and specific action: approve, reject, override, suppress, retry, or edit policy.

Never log display names alone, since names can change or collide. Use stable platform identifiers while keeping personal data minimal for auditing.

## 8. Recording Approval and Exception Rationales

When a gate fails yet release must still proceed, manage that decision as a controlled exception. Avoid context-free comments or bare "approved" labels.

An exception record must capture:

- Specific gate/finding/policy rule and affected artifact/source/environment.
- Business and technical justification why pre-release remediation is infeasible.
- Residual risk, exploitability, and impact.
- Mitigations, such as restricting exposure, disabling features, narrowing privileges, or increasing monitoring.
- Requester, approver, and basis of authority.
- Approval timestamp, expiration date, and review schedule.
- Early revocation triggers, such as new exploits, environment shifts, or patch availability.
- Related ticket/incident/change request.

Exception requesters should not self-approve their own risk when policy requires separation of duties. Exceptions must bind to the exact digest or revision; never apply them automatically to newly built artifacts sharing the same tag.

## 9. Managing Bypasses and Manual Operations

Bypasses may be necessary during operational incidents or emergencies, yet remain privileged actions. Log both successful bypasses and failed attempts.

- Which gate was bypassed and which conditions were skipped?
- Who acted, under which identity, and under which approval?
- Rationale, incident/change ticket, and applicable scope?
- Affected artifact digest, commit, run ID/attempt, and environment?
- Start/end timestamps and validity limits?
- Compensating controls and plan to re-run checks?
- Who conducts post-event review and when?

Never allow arbitrary environment variables or inputs to disable gates without emitting audit events. Separate bypass permissions from routine coding and deployment permissions; alert on use and periodically review recurring bypasses.

## 10. Protecting Evidence from Tampering

A decision record loses value if someone holding artifact publish rights can later edit reports, policy snapshots, or audit logs.

Recommended controls:

- Store records in audited systems with restricted write access.
- Attach digests to referenced reports, policy snapshots, and artifacts.
- Sign/attest critical evidence where platforms support it.
- Separate create, read, edit, delete, and retention-admin permissions.
- Replicate audit records to a system independent of regular runners and registries.
- Enable immutable storage/retention locks for critical release or incident records when appropriate.
- Synchronize clocks and log timestamps in UTC using a trusted time source.
- Monitor metadata edits/deletions, policy changes, and access-permission changes.

Never edit historical records to reflect newer policies or scan outputs. When re-evaluating, create a new record linked to the prior decision via supersedes/reassesses relationships.

## 11. Linking Retries, Re-Runs, and Re-Evaluations

Retries are not always identical to initial attempts. A rerun may execute with a newer scanner, updated policy, shifted dependencies, or fresher vulnerability databases.

- Give each attempt a unique identifier linked to the original run.
- Log retry reason: infrastructure error, timeout, changed inputs, or manual trigger.
- Explicitly note which inputs changed across attempts.
- Never overwrite prior attempt results; preserve history and mark which attempt produced the final artifact.
- If policy or rule packs change, create a new evaluation tied to the updated revision.
- If artifact digests change, re-evaluate the new artifact even if source commits match.
- If only one scanner reran, the aggregate record must specify which evidence came from which attempt.

Every gate decision must reference the exact evidence set used to reach it. Never merge results across runs without retaining per-result provenance.

## 12. Setting Retention Periods and Retrievability

Gate decisions are release evidence. Retention periods should align with artifact lifetimes and investigative/audit obligations.

- Retain gate records at least as long as the artifact remains deployable or rollback-eligible.
- Retain longer during incident holds, legal holds, or audit mandates.
- Ensure links to logs, SARIF, SBOMs, provenance, and approvals remain reachable.
- Prevent dangling links/references when registries garbage-collect artifacts or scanners purge data.
- Log rationale and approvers when deleting expired records.
- Avoid storing unnecessary secrets or sensitive payloads solely for long-term evidence retention.

If evidence spans multiple systems, maintain stable IDs and mappings. Store a compact decision manifest in the audit system pointing to larger files in secured storage.

## 13. Example Decision Record Structure

The JSON below illustrates a decision record for an artifact. This is a reference structure, not a mandatory CI platform schema:

```json
{
  "decision_id": "gate-decision-<unique-id>",
  "subject": {
    "repository": "platform/service-api",
    "commit": "<full-commit-sha>",
    "artifact": "registry.example.invalid/platform/service-api",
    "digest": "sha256:<artifact-digest>",
    "environment": "production"
  },
  "execution": {
    "ci_platform": "ci.example.invalid",
    "workflow_id": "release",
    "workflow_revision": "<workflow-commit-sha>",
    "run_id": "<run-id>",
    "attempt": 2,
    "job_id": "security-gate",
    "started_at": "<UTC-timestamp>",
    "completed_at": "<UTC-timestamp>"
  },
  "policy": {
    "policy_id": "production-release",
    "revision": "<policy-commit-sha>",
    "scanner_versions": ["sast:<version>", "sca:<version>"],
    "rule_pack_revision": "<rule-pack-revision>"
  },
  "result": {
    "execution_status": "passed",
    "decision": "allow",
    "reason": "Required scans completed and policy thresholds were met",
    "evidence": [
      {"type": "sarif", "reference": "<report-reference>", "digest": "sha256:<report-digest>"},
      {"type": "sbom", "reference": "<sbom-reference>", "digest": "sha256:<sbom-digest>"},
      {"type": "provenance", "reference": "<attestation-reference>", "digest": "sha256:<attestation-digest>"}
    ]
  },
  "actor": {
    "workload_identity": "<verified-workload-subject>",
    "approver": null
  },
  "exception": null
}
```

Never put secrets, tokens, or sensitive data into records. Values inside angle brackets are placeholders. Real implementations must use stable IDs, actual digests, and links to audit systems. When approvals or exceptions apply, explicitly capture identity, timestamp, rationale, and expiration rather than a single descriptive string.

## 14. Example Decision and Evidence Recording Flow

```mermaid
flowchart TD
    A[Workflow run and attempt identified] --> B[Bind source revision and artifact digest]
    B --> C[Load immutable policy revision]
    C --> D[Collect scanner, provenance and approval evidence]
    D --> E[Evaluate required controls]
    E --> F{Result}
    F -->|Pass| G[Record allow decision and rationale]
    F -->|Fail| H[Record block decision and failing evidence]
    F -->|Incomplete| I[Record missing evidence and stop or apply explicit policy]
    H --> J{Approved exception?}
    J -->|Yes| K[Record approver, scope, mitigation and expiry]
    J -->|No| L[Remediate and create a new evaluation]
    G --> M[Sign/store decision record]
    K --> M
    I --> N[Resolve missing evidence and rerun]
    L --> N
    M --> O[Link decision to promotion/deployment event]
```

The diagram emphasizes persisting decisions and evidence prior to promotion/deployment. When source, artifacts, policies, or evidence change, create a new evaluation instead of altering historical records.

## 15. Checklist for Recording Run-Bound Rationale and Evidence

- [ ] Records capture CI platform, project/repository, workflow ID/revision, run ID, attempt, job, and trigger.
- [ ] Source commit SHA, pull request/review, and workflow revision are accurately recorded.
- [ ] Evaluated artifacts carry immutable digests; tags serve only as supplemental labels.
- [ ] Target environment and relevant configuration are recorded.
- [ ] Policy ID/revision, scanner versions, rule packs, and thresholds are stored.
- [ ] Input evidence carries stable references and digests for integrity verification.
- [ ] Execution states distinguish passed, failed, and incomplete.
- [ ] Decision rationales clearly state satisfied/unmet criteria and relevant findings.
- [ ] Workload identities, approvers, and bypass actors use stable IDs.
- [ ] Exceptions capture scope, rationale, compensating controls, approver, and expiration date.
- [ ] Retries/attempts and changed inputs are recorded separately without overwriting history.
- [ ] Records and evidence are protected from unauthorized modification/deletion.
- [ ] Read permissions, retention, legal/incident holds, and deletion procedures are defined.
- [ ] Decisions link cleanly to promoted digests and live deployed digests.
- [ ] Decisions can be reconstructed from records and evidence without guessing from current state.

## 16. Records to Retain for Auditing

For each gate decision, maintain:

1. **Run identity:** CI platform, repository, workflow revision, run ID, attempt, job, trigger, and timestamps.
2. **Subject:** commit, pull request, artifact digest, environment, and target.
3. **Policy:** policy ID/revision, rule pack, scanner versions, thresholds, and data sources.
4. **Evidence:** scan reports, SBOMs, provenance, signatures, approvals, deployment plans, and per-file digests.
5. **Outcome:** execution status, decision, rationale, impacting findings, and unmet conditions.
6. **Identities:** workload actors, approvers, bypass actors, roles, and request/correlation IDs.
7. **Exceptions:** rationale, scope, residual risk, compensating controls, approvers, and expirations.
8. **History:** retries, re-evaluations, policy changes, artifact changes, and links to prior decisions.
9. **Preservation:** storage location, signatures/digests, retention, holds, access logs, and deletion events.
10. **Post-gate outcome:** promotion/deployment events, live digests, and environment status.

Revisit these records whenever changing CI platforms, policy engines, scanners, registries, or approval workflows. A sound decision record proves which person or workload made what decision, based on which evidence and policy version, for which exact run and artifact, and at what exact timestamp.
