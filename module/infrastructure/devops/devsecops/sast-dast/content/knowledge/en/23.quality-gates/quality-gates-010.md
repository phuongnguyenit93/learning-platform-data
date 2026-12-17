# Tracking Policy Changes and Auditing Release Decisions

## 1. Why a "green" quality gate is not enough to prove a release decision

In a DevSecOps pipeline, a **quality gate** decides whether to permit merging a pull request (PR), cutting a release, or deploying. The gate may consume **SAST (Static Application Security Testing)** results from **Semgrep and CodeQL**, **DAST (Dynamic Application Security Testing)** results from **OWASP ZAP**, plus authorization, configuration, data, and functional checks. Yet a `PASS` result is meaningful only if it answers:

1. **Which rules** produced that verdict? Which policy version applied, and was it approved?
2. **Who changed** blocking criteria, scan rulesets, risk levels, or exceptions, and when did those edits take effect?
3. **Which source commit, artifact digest, and deployment** were evaluated?
4. **Which evidence** was actually used: reports, scan scope, tests, timestamps, and reliability?
5. **Who/what** approved the release, were there overrides, and what are the expiry and accountability?
6. Looking back three months later, can you **reconstruct or explain** why that decision was made?

Example: On Day T1, the quality gate blocks every `HIGH + CONFIRMED` finding. On Day T2, a PR modifies policy so `HIGH` emits only a warning. On Day T3, a release ships despite ZAP discovering a verified authorization flaw. If logs say merely `security_scan: success`, investigators **cannot tell whether the bug vanished, an exception was approved, or the policy was weakened**.

**Tracking policy changes** means governing the history, rationale, approvers, effective windows, and impact of quality gate rules. **Auditing release decisions** means creating durable records linking **release candidate + environment + policy version + evidence + verdict + decision maker/system**. Both reinforce each other: policy history explains why the same scan suite yielded different outcomes; decision records prove which policy governed which build.

Within the **DEVSECOPS_SAST_DAST** module, the goal is not merely running Semgrep, CodeQL, and ZAP, but **reading and verifying findings, handling false alerts, and integrating auditable security decisions into CI/CD**. This lesson takes a safe practical approach using synthetic data and authorized test environments.

## 2. Learning objectives and deliverables

Upon completion, learners can:

- Distinguish **security policy**, **scanner ruleset/query pack**, **baseline**, **exception**, **runtime configuration**, and **release decision**.
- Design a policy-change workflow: **proposal → semantic diff analysis → review/approval → testing → activation → monitoring/rollback**.
- Pin the **policy revision** at evaluation time to prevent drift between scanning and approval.
- Produce **scan manifests, gate decision records, and release approval records** bound to source SHA, image digest, environment, and evidence.
- Distinguish `PASS`, `FAIL`, `NEEDS_REVIEW`, `BLOCKED`, and `WAIVED` without treating vanishing alerts as fixed bugs.
- Design integrity controls, permissions, audit logs, retention policies, and emergency overrides.
- Run **replay/shadow evaluations** to see how a new policy alters release verdicts.
- Author CI/CD verification scenarios covering Semgrep/CodeQL/SARIF, ZAP, and business tests.

**Deliverables of a reference implementation** should include: versioned policy repository, change approval history, evaluator test suite, sanitized scan manifests, immutable per-run decision records, an explainable dashboard, and integrity verification workflows.

## 3. Four version layers commonly conflated

| Layer | Identifiers to retain | What it governs |
|---|---|---|
| **Gate policy** | `policy_id`, `policy_revision`, commit/hash | Blocking thresholds, states, exceptions, mandatory steps |
| **SAST/DAST configuration** | Semgrep ruleset commit, CodeQL pack version, ZAP policy/add-on versions | What tools inspect and how they detect |
| **Application candidate** | Full source commit, build run ID, image digest | Which application bytes are released |
| **Runtime environment** | Deployment ID, config revision, flags, route/tenant context | Under which conditions runtime is tested |

Policy `security-policy-12` might pair Semgrep rules `rules-18`, CodeQL queries `query-pack-4`, and ZAP scan policy `zap-context-7`. Upgrading the query pack can introduce new findings even though **the gate policy stayed unchanged**. Conversely, shifting `HIGH` from `FAIL` to `WARN` flips verdicts even when **not a single line of code or query changed**.

### 3.1. Never use mutable branch/tag names as sole identifiers

`main`, `latest`, `staging`, or `policy-current.yml` can move to different contents over time. For reproducible decisions, store the **exact commit SHA/digest** of the policy and **the exact policy payload loaded by the evaluator**. Likewise, use image digests when proving which artifact ran; image tags alone are insufficient.

### 3.2. Scope is part of the rules

Editing `include`/`exclude`, dropping a service from `required_modules`, turning off a ZAP context, or altering BOLA test roles can make scans turn "green" without fixing code. **Scope/rule configuration changes** must be treated as security changes, versioned, and reviewed in policy diffs.

## 4. Policy-change events and release decisions are two separate records

A **policy-change record** answers: *"Who changed what, why, when was it approved, and when did it take effect?"* A **release-decision record** answers: *"During this evaluation, which policy judged which artifact, using what evidence, with what outcome?"*

| Attribute | Policy-change record | Release-decision record |
|---|---|---|
| Identity | `policy_change_id` | `decision_id` |
| Subject | Policy repo, configs, rule packs | Release candidate and environment |
| Version | Old/new policy digest | Policy digest **actually applied** |
| Timestamps | Proposed/reviewed/approved/effective | Evaluated/approved/deployed |
| Accountable actors | Author, reviewers, policy owner | Automation, security/risk/release approver |
| Evidence | Diff, rationale, tests, shadow evaluation | Reports, scan manifests, triage, exceptions |
| Decision | Approve/reject/defer policy change | PASS/FAIL/NEEDS_REVIEW/BLOCKED/WAIVED |
| Audit | Change history and approvals | Proof for a specific build/deployment |

Never overwrite an older decision record simply because policy changed later. A record from T1 must continue proving **which policy executed at T1**, even after policy moved from revision 12 to 13.

## 5. Evidence chain to preserve in CI/CD

```mermaid
flowchart LR
    P["Policy commit / digest + approval"] --> E["Policy evaluator run"]
    R["Semgrep rules + CodeQL queries + ZAP scan config"] --> S["Scan runs + manifests"]
    C["Source commit + build provenance"] --> A["Immutable artifact digest"]
    A --> D["Deployment + config revision"]
    D --> S
    S --> E
    X["Finding triage + scoped exceptions"] --> E
    E --> O["Decision ID + reason codes + evidence references"]
    O --> U["Release approval / deployment action"]
    U --> L["Audit log + immutable evidence index"]
    P --> L
    S --> L
```

Links require **authoritative sources**. A manifest self-declaring `image_digest=d2` is insufficient if the deployment controller actually runs `d1`. A ZAP report claiming staging was scanned without recording auth context, scope, and deployment window cannot prove an authorization bug on `d2` is fixed.

**Principle:** Capture and store **identities of actual inputs** inside every job, rather than looking up `CURRENT_POLICY` or `LATEST_REPORT` weeks later to reconstruct history.

## 6. Which edits must be governed as policy changes?

More than a `policy.yml` file affects the gate.

| Change group | Example | Risk if untracked |
|---|---|---|
| **Thresholds & states** | `HIGH + CONFIRMED` from FAIL to WARN | Releasing verified vulnerabilities |
| **Evidence bar** | Dropping required DAST verification | Claiming fixes from SAST alone |
| **Mandatory coverage** | Dropping `billing-api` from CodeQL | 0 findings from skipping scans |
| **Baseline** | Auto-adding new findings to legacy debt | Legitimizing untriaged new debt |
| **Rule/query packs** | Disabling Semgrep SQLi rule, switching CodeQL suite | Losing detection while dashboards look clean |
| **DAST context** | Removing authenticated spider or admin role | Missing sensitive routes |
| **Risk classification** | Altering data classes or severity mappings | Downgrading risk without justification |
| **Exception behavior** | Ignoring `expires_at` checks | Permanent waivers |
| **CI permissions** | PR gains write access to policy store | Self-loosening gates to pass |
| **Audit/retention** | Purging reports early, silencing decision logs | Unable to explain historical releases |
| **Deployment preconditions** | Dropping digest/rollout preflight | DAST scanning stale images |

Define **security-sensitive paths** in repositories with matching ownership controls. Policy documentation should also update when decisions change, though prose updates never substitute for enforcement.

## 7. Auditable policy-change workflow

```mermaid
flowchart TD
    A["Propose change ID + rationale"] --> B["Policy diff and impact assessment"]
    B --> C["Unit tests + replay/shadow on scan fixtures"]
    C --> D{"Does change relax safety conditions?"}
    D -- "Yes" --> E["Independent security/risk owner review"]
    D -- "No" --> F["Review per policy ownership"]
    E --> G{"Approval valid?"}
    F --> G
    G -- "No" --> X["REJECTED / NEEDS_CHANGES"]
    G -- "Yes" --> H["Publish signed/verified policy revision"]
    H --> I["Effective window and staged rollout"]
    I --> J["CI pins exact revision at evaluation"]
    J --> K["Monitor decisions and drift"]
    K --> L["Audit evidence; revert revision if needed"]
```

Different steps may demand different approval tiers by change severity. Weakening protections on systems holding sensitive data must not be self-approved by the PR author. **Separation of duties** and emergency overrides must map to real organizational authorities.

### 7.1. Minimum elements of a policy change

1. Change request ID, author, sponsor, and affected services/environments.
2. Rationale: reduce FPs, swap tools, fix evaluator bugs, adopt new policy, or mitigate incidents.
3. **Semantic diff**: which sample findings/states flip PASS ↔ FAIL ↔ REVIEW ↔ BLOCKED?
4. Policy test evidence comparing old and new outputs.
5. Impact on PR gates, release gates, runtime DAST, baselines, and exceptions.
6. Authorized approvals, effective window, and rollout/rollback plans.
7. Follow-up monitoring: owner, anomaly thresholds, review date.

## 8. Text diffs and semantic diffs are not identical

A diff:

```diff
- fail_on:
-   - risk: HIGH
-     confidence: CONFIRMED
+ review_on:
+   - risk: HIGH
+     confidence: CONFIRMED
```

looks like only a few lines yet flips **FAIL → NEEDS_REVIEW** for an entire tier of findings. Conversely, reordering YAML keys can produce a large text diff while **changing zero decisions** if parsers treat them identically.

**Semantic diffs** should answer:

- Which sample finding inputs change gate verdicts?
- Which states become more permissive or stricter?
- Are modules/roles/routes added to or dropped from coverage?
- Does the policy edit selectively alter staging, production, or an artifact family?
- Are new exceptions, longer TTLs, or looser owner approvals introduced?
- Do rule/query updates cause certain logical findings to vanish?

### 8.1. Example semantic diff table

| Test case | Policy rev 12 | Policy rev 13 | Review |
|---|---|---|---|
| `HIGH + CONFIRMED`, production | FAIL | NEEDS_REVIEW | **Relaxes control**; requires approval |
| `CRITICAL + CONFIRMED`, production | FAIL | FAIL | Unchanged |
| `HIGH + NEEDS_VALIDATION` | NEEDS_REVIEW | NEEDS_REVIEW | Unchanged |
| CodeQL missing required module | BLOCKED | PASS | **Unacceptable** without explanation and equivalent control |
| Confirmed Low on public asset | PASS + ticket | PASS + ticket | Unchanged |

Good policy governance pairs source changes with **outcome-difference tables** over versioned fixtures stored in the change record.

## 9. Determining "effective date" accurately across systems

A policy can be merged, approved, published, loaded, and **take effect** at distinct moments:

| Timestamp | Meaning |
|---|---|
| `proposed_at` | Request created |
| `approved_at` | Authorized reviewer approved |
| `published_at` | Policy artifact published to trusted store |
| `effective_from` | Time or condition when systems begin applying the revision |
| `evaluated_at` | Quality gate actually evaluated using the policy |
| `superseded_at` | Revision replaced by a newer revision |
| `revoked_at` | Revision revoked per workflow |

Log UTC ISO-8601 timestamps alongside the **actual loaded revision hash**, never relying solely on planned `effective_from`. Clocks across CI and services can skew; audits should preserve per-system timestamps and trusted sources rather than trusting log-line ordering alone.

### 9.1. Why pin policy inside a single evaluation?

Suppose scanning starts under policy rev 12, yet before the evaluator runs, `policy-current.yml` moves to rev 13. Without revision pinning, a report may be judged under a policy **different from the one previewed at release start**. Decisions must log the exact **policy digest** loaded by the evaluator, and pipelines should define consistent policy-selection rules for each release attempt.

## 10. Effective policy and release candidate should be cleanly frozen

Practical flow:

1. CI receives **release candidate ID** and Git source SHA.
2. Build produces an artifact digest; staging deployment verifies exact digest and config revision.
3. Pipeline fetches the **approved policy revision** from a trusted store and records its digest/approval ref.
4. Scanners execute with **explicit config/ruleset versions**.
5. Gate evaluates captured evidence against captured policy; decision record embeds those exact revisions.
6. If policy or candidate changes mid-flight, **never silently overwrite old records**: create a fresh evaluation noting `supersedes` where appropriate.

**Note:** Urgent new policy rules may arise mid-release. Organizations must define when to force **re-evaluation** under newer policy, especially during Critical vulnerabilities or incidents. Revision pinning gives historical clarity—**it is never an excuse to ignore newly mandated active security rules**.

## 11. Isolating policy-as-code from untrusted application code

If a single PR can simultaneously:

- introduce a dangerous sink,
- change `risk_tier=HIGH` to `LOW` in policy,
- disable the matching Semgrep rule,
- alter the SARIF import script, and
- edit `exceptions.yml` to self-approve,

then the quality gate risks being neutralized inside the exact PR it is supposed to police.

**Recommended permission model:**

| Component | Source/control |
|---|---|
| Standard policy | Protected branch/repository or approved immutable artifact |
| Ruleset | Controlled commit/tag, pinned SHA/digest/version |
| Policy evaluator | Trusted CI job/runner, pinned version |
| Approval store | Role-gated channel; never trust PR self-declarations |
| PR scan | Least privilege, no access to production credentials |
| Release decision | Job authorized to validate evidence and append-only write records |
| Artifact/deploy provenance | CI registry + deployment controller/attestations |

**CODEOWNERS**, branch protection, and review workflows are supporting layers; verify they are **actually enforced**. A `CODEOWNERS` file on a branch permitting admin/author bypasses does not protect policy.

## 12. Separating policy edits from scanner ruleset updates

Semgrep, CodeQL, and ZAP supply **evidence**, while gate policies decide **treatment**. Three change classes exist:

1. **Policy-only:** Changing `HIGH + CONFIRMED` from FAIL to REVIEW; identical reports yield different verdicts.
2. **Detector-only:** Adding a CodeQL query or Semgrep rule; identical code surfaces new findings.
3. **Combined:** Changing rulesets and gate thresholds together; hard to isolate cause without dual-runs.

When detectors change, record **old/new tool and rule versions**, coverage, comparison results on the same commit, and separate `NEWLY_DETECTED` (first seen by tool) from `NEWLY_INTRODUCED` (created by new code). Never blame current PR developers for every alert surfaced by a ruleset bump.

### 12.1. Golden rule for major transitions

**Change one variable at a time when possible**: run the new policy on old evidence, or run the new ruleset on the same code under current policy, then compare. If forced to change both together, publish a four-quadrant matrix so reviewers understand why decisions shifted.

## 13. Shadow evaluation: testing new policies without impacting real releases

**Shadow evaluation** runs the **proposed policy on the exact same evidence** as the active policy without **using shadow outputs to approve releases**. This reveals unintended loosening or tightening.

```text
evidence set E-1042 (captured and hash-verified)
  ├─ evaluator(policy rev 12, E-1042) → FAIL [SEC-201]
  └─ evaluator(policy rev 13, E-1042) → PASS
                                      └─ delta must be reviewed
```

Metrics to inspect:

- How many decisions flip `FAIL → PASS`, `BLOCKED → PASS`, or `NEEDS_REVIEW → PASS`?
- How many Critical/High findings pass through due to threshold shifts?
- How many false positives dropped, with what **evidence and scope**?
- Did review latency, blocked-scan rates, or coverage shift?
- Per-service, sensitive-data, environment, and policy-exception impacts.

**Never replay reports lacking integrity or scope** and treat the delta as reality. Shadow evaluation proves **policy impact on that evidence set**, not safety across all future scenarios.

## 14. Policy regression test suites belong with policy revisions

A policy change requires more than eyeball diffing. Maintain **unit/contract tests for the evaluator**:

| Test ID | Input evidence | Expected |
|---|---|---|
| `POL-01` | `CRITICAL + CONFIRMED`, no exception | FAIL |
| `POL-02` | `HIGH + CONFIRMED`, production | FAIL per sample policy |
| `POL-03` | `HIGH + NEEDS_VALIDATION` | NEEDS_REVIEW/hold |
| `POL-04` | Semgrep error or bad report hash | BLOCKED |
| `POL-05` | CodeQL DB missing required module | BLOCKED |
| `POL-06` | ZAP reached `/login` only; auth routes untested | BLOCKED if DAST required |
| `POL-07` | Scoped exception expired | Not waived; evaluate finding |
| `POL-08` | Staging exception applied to production | Invalid |
| `POL-09` | Baseline legacy Critical lacking accepted risk | Do not auto-PASS release |
| `POL-10` | Same finding shifted lines after refactor | Match review; do not mark fixed |
| `POL-11` | Ruleset changed, new finding on old code | Classify newly detected |
| `POL-12` | Unapproved or revoked policy | BLOCKED if evaluator attempts use |
| `POL-13` | Policy digest changed unexpectedly mid-evaluation | Re-evaluate; never overwrite results |
| `POL-14` | Low/Info violating no hard policy, full evidence | PASS + ticket per SLA |

Thresholds and `NEEDS_REVIEW` behavior must fit **PR/release scopes**; the table is an **illustrative contract**, not a universal default. Real evaluators read the policy revision dynamically rather than hardcoding parallel rules.

## 15. Versioned policy-as-code schema with effective conditions

```yaml
# Illustrative INTERNAL policy schema, not direct CI config.
policy_id: devsecops-security-gates
revision: security-policy-13
source_commit: "<FULL_POLICY_COMMIT_SHA>"
content_digest: "sha256:<POLICY_DIGEST>"
owner: appsec-policy-team
scope:
  stages: [pull_request, release]
  services: [orders-api, billing-api, customer-ui]
  environments: [isolated-staging, production]
effective:
  from: "2026-12-10T00:00:00Z"
  mode: approved_revision_only
required:
  - source_sha_verified
  - scanner_execution_and_coverage_valid
  - report_integrity_verified
release_required:
  - artifact_build_provenance_verified
  - deployed_digest_verified
  - stable_rollout
  - authorized_dast_context_and_api_tests
rules:
  - when: {risk: CRITICAL, confidence: CONFIRMED}
    then: FAIL
  - when: {risk: HIGH, confidence: CONFIRMED}
    then: FAIL
  - when: {risk: HIGH, confidence: NEEDS_VALIDATION}
    then: NEEDS_REVIEW
on_missing_identity_or_required_scan: BLOCKED
exceptions:
  approved_store_only: true
  require_scope_and_expiry: true
audit:
  record_policy_digest: true
  record_decision_and_reasons: true
  record_report_digests: true
```

**This is a self-designed learning schema**, not natively understood by Semgrep, CodeQL, ZAP, or any CI provider. Operating it requires a **parser, schema validator, policy evaluator, and enforcement**. `content_digest` and `source_commit` must be computed/verified by authorized pipeline steps—never trust self-declared digests without verifying corresponding bytes.

## 16. Example policy change request record

```yaml
change_id: POL-CHANGE-204
policy_id: devsecops-security-gates
from_revision: security-policy-12
to_revision: security-policy-13
old_policy_digest: "sha256:<OLD_POLICY_DIGEST>"
new_policy_digest: "sha256:<NEW_POLICY_DIGEST>"
author: platform-security-engineer
reason: "Reduce reviewed false positives without reducing required coverage."
affected_scope:
  stage: pull_request
  services: [customer-ui]
semantic_diff:
  decisions_changed:
    fail_to_pass: 0
    fail_to_review: 0
    review_to_pass: 12
  source_evidence_set: "policy-fixtures/E-1042"
  evidence_digest: "sha256:<EVIDENCE_SET_DIGEST>"
security_review:
  reviewer: appsec-policy-owner
  approval_ref: "approvals/POL-CHANGE-204"
  status: APPROVED
effective_from: "2026-12-10T00:00:00Z"
rollback_revision: security-policy-12
monitor_until: "2026-12-17T00:00:00Z"
```

**Note:** Counts and timestamps are examples, not real test runs. `status: APPROVED` self-written in YAML **is insufficient proof**: the evaluator must verify against authoritative approval stores, revisions/digests, and release rules.

## 17. Scan manifests: binding data to exact sources

SAST and DAST differ in nature:

| Attribute | Semgrep/CodeQL (SAST) | OWASP ZAP/API/browser tests (DAST) |
|---|---|---|
| Target subject | Source tree/commit, languages, build DB | URL/runtime, artifact digest, deployment |
| Detector version | Semgrep rules / CodeQL packs | ZAP version / add-ons / config / context |
| Scope | Files/modules/queries | Origins, endpoints, methods, auth roles/tenants |
| Evidence | Rule ID, locations, taint/call traces, SARIF/JSON | Requests/responses, HTTP behavior, oracles |
| Missing-data risk | Excluded modules, missing CodeQL DB | Login failed, crawler missed routes |
| Report identity | `scan_run_id` + hash + source SHA | `scan_run_id` + hash + target/deploy identity |

**Never use provenance-free result files** to verify a release policy passed. Attach manifests (ideally CI-generated) reconciled against real sources.

### 17.1. Sample JSON scan manifest

```json
{
  "schemaVersion": "1.0",
  "scanRunId": "security-scan-1042",
  "service": "orders-api",
  "sourceSha": "<SOURCE_COMMIT_SHA>",
  "sourceTreeClean": true,
  "build": {
    "runId": "build-1042",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "provenanceRef": "build-attestations/build-1042"
  },
  "deployment": {
    "id": "staging-deploy-1042",
    "environment": "isolated-staging",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "configRevision": "cfg-47",
    "rolloutVerified": true
  },
  "scanners": [
    {
      "name": "Semgrep",
      "version": "<PINNED_SEMGREP_VERSION>",
      "rulesetRef": "security-rules-18",
      "status": "completed",
      "requiredCoverageMet": true,
      "reportRef": "reports/semgrep-1042.json",
      "reportSha256": "<SEMGREP_REPORT_HASH>"
    },
    {
      "name": "CodeQL",
      "version": "<PINNED_CODEQL_VERSION>",
      "queryPackRef": "codeql-java-security-4",
      "status": "completed",
      "requiredCoverageMet": true,
      "reportRef": "reports/codeql-1042.sarif",
      "reportSha256": "<CODEQL_REPORT_HASH>"
    },
    {
      "name": "OWASP ZAP",
      "version": "<PINNED_ZAP_VERSION>",
      "scanContextRef": "staging-context-7",
      "status": "completed",
      "requiredCoverageMet": true,
      "reportRef": "reports/zap-1042.json",
      "reportSha256": "<ZAP_REPORT_HASH>"
    }
  ]
}
```

**A manifest is not truth just because it sits in JSON.** Verify report hashes, artifact/provenance, deployment state, rulesets, scope, and actual job outcomes. For SAST-only stages, never set `requiredCoverageMet=true` on unexecuted DAST; mark DAST `NOT_ASSESSED` if not yet reached.

## 18. SARIF and finding IDs: retain both results and context

**SARIF** is the static analysis interchange format commonly emitted by CodeQL and optionally by Semgrep depending on mode/version. Fields like `ruleId`, `locations`, `partialFingerprints`, and code flows assist reading findings.

However:

- A SARIF file normally **does not hold all policy and deployment metadata**.
- A producer/host's `baselineState` may reflect a baseline **different from** your internal debt baseline.
- Line/path/fingerprints can shift after refactors; never equate "disappeared" with fixed.
- One finding may correlate with a DAST observation into a logical issue, yet must match **source–sink, build identity, route/actor, and evidence** rather than rule names alone.
- Scanner severity/confidence labels are **triage inputs**, not substitutes for risk policy.

Release decisions should reference triage-managed **logical finding IDs** plus per-scan **occurrence IDs**, preserving history when files/lines shift.

## 19. Release decision model: minimum fields per record

A **release decision record** must answer **who/what decided, under which policy, on which candidate, when, using what evidence, and with which exceptions**.

| Group | Fields to store |
|---|---|
| Identity | Decision ID, release candidate ID, source SHA, artifact digest |
| Environment | Stage, deployment ID, config revision, tested target URL/scope |
| Policy | Policy ID, revision, content digest, effective window, approval ref |
| Scanners | Tool/ruleset versions, scan run IDs, report hashes, statuses, coverage |
| Findings | Blocking issue IDs, risk/confidence, baseline state, dispositions |
| Exceptions | Exception IDs, scope, approver, expiration, residual risk |
| Decision | PASS/FAIL/NEEDS_REVIEW/BLOCKED/WAIVED, reasons, rule IDs |
| Actors | Evaluator identity/version, approver, separation-of-duties validation |
| Timing | Evaluated at, approved at, deployed at, policy effective context |
| Integrity | Record digest/signature reference, storage location, supersession links |

### 19.1. Gate result vs. approval vs. deployment

**Gate `PASS`** proves stage inputs and policy conditions passed at evaluation time. **Release approval** is procedural permission to ship (potentially requiring product/ops sign-off). **Deployment completed** proves rollout executed in the target environment. Record these three events separately, linked by IDs and digests, rather than collapsing into `released=true`.

## 20. Sample release decision record

```json
{
  "schemaVersion": "1.0",
  "decisionId": "release-decision-2026-1042",
  "candidate": {
    "service": "orders-api",
    "sourceSha": "<FULL_SOURCE_SHA>",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "buildRunId": "build-1042"
  },
  "target": {
    "environment": "isolated-staging",
    "deploymentId": "staging-deploy-1042",
    "configRevision": "cfg-47"
  },
  "policy": {
    "id": "devsecops-security-gates",
    "revision": "security-policy-13",
    "contentDigest": "sha256:<POLICY_DIGEST>",
    "approvalRef": "approvals/POL-CHANGE-204"
  },
  "evidence": {
    "manifestRef": "security-scan-1042",
    "manifestDigest": "sha256:<SCAN_MANIFEST_HASH>",
    "requiredCoverageMet": true
  },
  "result": {
    "status": "FAIL",
    "reasonCodes": ["CONFIRMED_CROSS_TENANT_ACCESS"],
    "blockingFindingIds": ["SEC-201"],
    "exceptionIdsApplied": [],
    "nextAction": "Fix owner/tenant guard, rebuild and rerun security tests"
  },
  "evaluator": {
    "identity": "trusted-ci-policy-evaluator",
    "version": "evaluator-4",
    "evaluatedAt": "2026-12-11T09:40:00Z"
  },
  "audit": {
    "recordDigest": "sha256:<DECISION_RECORD_HASH>",
    "appendOnlyEventRef": "audit/events/decision-1042"
  }
}
```

All IDs, placeholder SHAs, and timestamps are **mock data**. `recordDigest` must be computed over a clearly defined canonical representation (e.g., before adding the digest field or using an enveloping signature) to avoid **self-referential hashes**. Hashing JSON containing `recordDigest` itself without a convention makes signed/hashed bytes undefined.

**Specifically:** this is a **FAIL** record because a finding was verified; it is not a "successful release." Later decisions after fixes create new records rather than editing the old FAIL record into PASS.

## 21. Immutable auditing: what do append-only stores and signatures solve?

Record stores need enough integrity to prevent or detect silent tampering:

| Mechanism | What it helps | Limitations |
|---|---|---|
| **Hash report/manifest** | Detects byte modifications against trusted hashes | Anyone authorized to edit both file and hash can alter both |
| **Signatures/attestations** | Binds data to verified key/signer identities | Requires key management, trust roots, rotation |
| **Append-only audit store** | Preserves history rather than overwriting | Admin permissions may still require governance/monitoring |
| **WORM/object lock** | Restricts edits/deletions within retention window | Needs proper configuration and permissions |
| **External timestamp/log** | Helps prove events existed at a point in time | Depends on trust and synchronization guarantees |
| **RBAC/separation of duties** | Prevents policy editors from self-approving releases | Must audit effective permissions and break-glass |
| **Audit integrity checks** | Detects missing entries or broken evidence chains | Cannot prove the initial entry was truthful |

**Hashes do not prove origin.** Bytes can remain unmodified while originating from a scanner run on the wrong commit. Integrity must pair with **provenance, access control, and target verification**.

### 21.1. Hash chains require threat-model awareness

In an append-only event log, each event can store `previous_event_digest` and `event_digest`. Mid-log tampering breaks the chain **if the trusted tip is held independently**. If an attacker can rewrite the entire log and replace the root/latest hash, hash chains alone will not stop them. Avoid claiming "absolute tamper immunity."

## 22. Timestamps, race conditions, and mid-evaluation drift

A release decision is not instantaneous:

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as Trusted CI
    participant Pol as Policy registry
    participant Dep as Deployment controller
    participant Scan as SAST/DAST jobs
    participant Audit as Audit store
    Dev->>CI: Request release candidate c2
    CI->>Pol: Resolve approved policy digest P13
    Pol-->>CI: P13 + approval/effective metadata
    CI->>CI: Build image digest d2 + provenance
    CI->>Dep: Deploy d2 to isolated staging
    Dep-->>CI: Verified stable rollout d2/config k2
    CI->>Scan: Run Semgrep/CodeQL/ZAP with pinned configs
    Scan-->>CI: Reports + scan manifests + integrity hashes
    CI->>CI: Evaluate evidence with exact P13
    CI->>Audit: Append decision ID, P13, d2, evidence, status
    Audit-->>CI: Durable audit reference
    CI-->>Dev: Gate result + reasons + next action
```

### 22.1. Drift races to prevent

1. **Policy drift:** Evaluator reads mutable policy file after scans finish.
2. **Artifact drift:** Image tag repoints to another digest between checks and deploy.
3. **Deployment drift:** DAST runs during rolling update, hitting mixed replica versions.
4. **Evidence drift:** Report overwritten by rerun job while gate reads newer output.
5. **Exception drift:** Exception expires or gets revoked while release awaits approval.
6. **Approval drift:** Approver signed off on old policy while pipeline applies a newer digest.

Countermeasures: **pin/digest all inputs**, check validity windows and preconditions, assign per-attempt IDs, revalidate right before promotion, and issue **new evaluations/approvals when inputs change meaningfully** rather than mutating old records to hide drift.

## 23. Safe decision rules: preflight before risk

An evaluator must distinguish:

| Status | Cause | Action |
|---|---|---|
| **PASS** | Valid required evidence, approved policy, zero unwaived blocking findings | Advance stage, store evidence |
| **FAIL** | Verified threshold breach or hard-policy violation | Block and create remediation action |
| **NEEDS_REVIEW** | Confidence/risk/exception insufficient for auto-decision | Mandatory review or hold per policy |
| **BLOCKED** | Invalid source/digest/policy/coverage/report integrity/scan | Do not use outputs to advance |
| **WAIVED** | Active, properly scoped approved exception | Pass only under stated conditions; never mark bug fixed |
| **NOT_ASSESSED** | Route/module/role untested | Surface as gap; never treat as "0 vulnerabilities" |

If policy is unapproved, CodeQL DB lacks a module, ZAP sees only `401` on mandatory routes, or scans report the wrong digest, **there is no basis to PASS**; state is `BLOCKED`. Verified bugs return `FAIL`. Ambiguous alerts awaiting review return `NEEDS_REVIEW` with deadlines and actions.

## 24. Pseudocode selecting trusted policy and recording decisions

```python
# Intentional pseudocode: registries/stores represent trusted services
# projects must implement; NOT a standalone runnable script.
def evaluate_release(candidate, evidence, policy_registry, approval_store,
                     deployment_controller, audit_store):
    policy = policy_registry.resolve_effective_approved(
        candidate.service,
        candidate.environment,
        candidate.evaluation_time,
    )
    if policy is None:
        return audit_store.record_blocked(
            candidate, reason="NO_APPROVED_EFFECTIVE_POLICY"
        )

    if not policy_registry.verify_digest_and_approval(policy):
        return audit_store.record_blocked(
            candidate, reason="POLICY_INTEGRITY_OR_APPROVAL_FAILED"
        )

    if not deployment_controller.verify_digest_and_config(
        candidate.deployment_id,
        candidate.artifact_digest,
        candidate.config_revision,
    ):
        return audit_store.record_blocked(
            candidate, reason="RUNTIME_TARGET_MISMATCH"
        )

    if not evidence.reports_valid or not evidence.required_coverage_met:
        return audit_store.record_blocked(
            candidate, reason="INVALID_OR_INCOMPLETE_SECURITY_EVIDENCE"
        )

    # Fetch finding dispositions and exceptions from role-protected store.
    dispositions = approval_store.verified_dispositions(
        evidence.logical_finding_ids, candidate, policy.revision
    )
    result = policy.evaluate(evidence, dispositions)

    # Record captures exact digests/revisions of all loaded inputs.
    # Real audit stores must ensure durability, access control, and integrity.
    decision = audit_store.append_decision(
        candidate=candidate,
        policy_id=policy.id,
        policy_revision=policy.revision,
        policy_digest=policy.digest,
        evidence_manifest_digest=evidence.manifest_digest,
        result=result,
    )
    return decision
```

**Do not use this code as a production policy engine.** It omits write-time races/revocations, signatures, clock skew, multi-replica handling, full approval workflows, multi-tenant contexts, and idempotent retries. Production requires **schema validation, policy tests, authorization, durable audit writes, and pre-promotion revalidation**.

### 24.1. Never "convert to PASS" if audit logging fails

If policy mandates **auditing decisions prior to release approval**, an evaluator returning PASS while the audit store fails to persist must result in **BLOCKED per rule**, never silently deploying. Transaction ordering and idempotent retries must be designed so network retries do not write conflicting records for one attempt.

## 25. Exceptions: altering decisions without pretending bugs are fixed

**Accepted risk** differs from **false positive** and **temporary bypass**:

| Type | Nature | Required details |
|---|---|---|
| `FALSE_POSITIVE` | Scanner assumption false within reviewed scope | Code/runtime evidence, reviewer, scope, review expiry |
| `ACCEPTED_RISK` | Real flaw remains, risk formally accepted | Authorized owner, business rationale, residual risk, TTL |
| `TEMPORARY_BYPASS` | Gate requirement inapplicable in controlled emergency | Scope, approval, strict TTL, compensating check, retest |
| `MITIGATED` | Risk reduced while root cause stays | Mitigation, effectiveness, root-cause remediation deadline |
| `FIXED_VERIFIED` | Fix verified on right source/artifact and behavior | Tests, deployments, scan evidence, closure |

**Note:** Every exception can affect release outcomes. Treat **creating/editing/revoking exceptions** as audited events with role-based approvals. Never let an account self-approve its own exceptions when separation of duties applies.

### 25.1. Sample exception record

```yaml
exception_id: SEC-EX-042
type: ACCEPTED_RISK
finding_id: SEC-417
scope:
  service: orders-api
  environment: isolated-staging
  allowed_artifact_lineage: "reviewed-staging-builds"
  affected_endpoint: "GET /api/legacy-report"
reason: "Staging-only legacy report is isolated pending replacement."
residual_risk: "Confirmed access weakness remains inside isolated workflow."
mitigations:
  - "feature disabled for unapproved roles"
approver: authorized-risk-owner
approval_ref: "risk-approvals/SEC-EX-042"
approved_at: "2026-12-11T08:00:00Z"
expires_at: "2026-12-20T08:00:00Z"
revalidate_if:
  - external_route_enabled
  - data_classification_changed
  - auth_model_changed
```

This example carries **no real validity**. `approver: authorized-risk-owner` does not prove approval; the gate must verify `approval_ref`, scope, timestamps, and **revocation status** against an authoritative system. Staging exceptions **never apply automatically to production**.

## 26. Emergency overrides and break-glass workflows

Emergencies happen, such as hotfixing a live outage while a scanner or audit store is down. **Break-glass does not permanently disable gates**; processes should include:

1. **Qualifying event:** Incident ID, urgency, why normal pipelines cannot wait.
2. **Minimal scope:** Service, artifact digest, environment, single release attempt or short window.
3. **Authorized sign-off:** Delegated person/group; dual approval where policy demands.
4. **Compensating controls:** Manual review, alternate scan, staged deployment, traffic limits, monitoring.
5. **Non-bypassable trail:** Audit event capturing rationale, approvers, bypassed checks, expiry, references.
6. **Post-release verification:** Rerun bypassed checks and remediate findings.
7. **Auto-expiry:** Never carry overrides to other releases or environments.

### 26.1. What if the audit store itself is down?

Policy may require **halting releases when evidence cannot be persisted**. If an enterprise supports an emergency path, it needs an **approved alternate event-recording channel capable of reconciliation** rather than defaulting to `PASS` when logging fails. Without an authorized, trustworthy alternative, the gate must return **BLOCKED**.

## 27. Same policy revision across environments can yield different verdicts

Policies often scope rules by **stage, asset, and environment**:

| Candidate | Evidence | Policy condition | Illustrative result |
|---|---|---|---|
| `customer-ui` PR | New `MEDIUM + NEEDS_VALIDATION` | PR review per SLA | NEEDS_REVIEW |
| Staging release | DAST missing session while DAST required | Mandatory coverage | BLOCKED |
| Production release | `HIGH + CONFIRMED` on customer API | Production threshold | FAIL |
| Staging release with active `SEC-EX-042` | Finding matches exact exception scope | Approved exception | WAIVED for that condition |
| Production release with same `SEC-EX-042` | Exception limited to staging | Scope mismatch | Not waived; evaluate per risk |
| Canary rollout `d2` | DAST scanned only replica `d1` | Incomplete deployment identity | BLOCKED or scan versions separately |

**Release decisions** must specify full environment and stage. Never infer production-runtime `PASS` from source-only PR `PASS`, nor use staging reports with different auth/configs to declare all production impacts checked.

## 28. Rollbacks are also audited decisions

Operationally, not only **rolling forward** needs records; **rollbacks** carry risk too:

- The rollback build may reintroduce vulnerabilities fixed in the newer release.
- Database migrations may be incompatible with the older image.
- Policies/rulesets may have changed since the prior release.
- Feature flags and rotated secrets may alter context.

Rollback records therefore need **from/to artifact digests**, rationale, operator, timestamp, target config, and policy-compliant risk review. Never simply cite `old release PASSED` as proof every current condition still holds.

### 28.1. "Past decisions" are not permanent approvals

A newly disclosed Critical finding or altered tenant boundary can render a previously approved image unsafe. Support **event-driven re-evaluation** on meaningful changes while keeping prior decisions preserved and unrewritten.

## 29. Events that must be captured in the audit trail

| Event type | When emitted | Minimum data |
|---|---|---|
| `POLICY_CHANGE_PROPOSED` | Policy PR/proposal opened | Change ID, author, old/new refs |
| `POLICY_CHANGE_APPROVED` | Authorized reviewer approves | Approver, approval ref, digest |
| `POLICY_REVISION_EFFECTIVE` | Revision activated | Policy digest, effective time, scope |
| `RULESET_CHANGED` | SAST/DAST configuration edits | Old/new rule/query/context refs |
| `SCAN_STARTED/COMPLETED` | Tool runs | Scan ID, source/deployment identity, status |
| `GATE_EVALUATED` | Evaluator issues verdict | Decision ID, policy, evidence, reasons |
| `GATE_REVIEWED` | Authorized reviewer reviews verdict | Reviewer, disposition, rationale |
| `EXCEPTION_APPROVED/REVOKED` | Exception state changes | Exception ID, scope, TTL, approver |
| `RELEASE_APPROVED/REJECTED` | Release decision | Candidate, decision ref, owner |
| `DEPLOYMENT_STARTED/COMPLETED` | Release rollout executes | Environment, digest, deployment ID |
| `ROLLBACK_EXECUTED` | Reverted to prior build | From/to digest, reason, risk review |
| `EVIDENCE_ACCESS/EXPORT` | Sensitive evidence accessed when policy requires | Actor, resource, purpose |

Not every event needs the full report inline. **Immutable references + digests + trusted sources** beat duplicating raw HTTP payloads or SARIF inside audit logs. Store raw evidence, where needed, in access-restricted retention storage.

## 30. Data minimization and retention windows

Security evidence can contain:

- Source snippets holding hardcoded secrets.
- `Authorization`, `Cookie` headers, session IDs, signed URLs.
- HTTP bodies containing PII, accounts, or payment data.
- Internal infrastructure details from error/debug output.
- Approver names and work metadata.

**Never dump those directly into public CI summaries.** Pick appropriate storage tiers:

| Location | Should contain | Restrictions |
|---|---|---|
| PR check summary | Status, reason codes, finding IDs, links | No tokens, PII, or raw requests |
| Decision record | Digests, source/policy refs, owner, outcome | No need for full source snippets |
| Sanitized evidence artifact | Redacted HTTP fields, synthetic markers, method/path patterns | Scrub signed URLs, cookies, credentials |
| Restricted raw evidence store | Minimal investigative data only when genuinely required | Access controls, auditing, retention/TTL |
| Long-term audit index | Record IDs, digests, timestamps, provenance | Do not retain payloads past need |

**Retention periods** must match organizational and regulatory mandates, supporting legal holds where needed rather than hardcoding an arbitrary year count. Deleting expired evidence must preserve decision-index consistency and record disposal per policy.

## 31. Abnormal scanner exits: retain BLOCKED reasons

CI anti-pattern:

```bash
# DO NOT DO THIS: hides scanner crash/config errors as exit success.
semgrep scan --config rules/security.yml . || true
```

Semgrep can fail to load configs; CodeQL can lack a database; ZAP can lack sessions and miss APIs. Empty files or ignored exit codes **never permit** concluding `0 vulnerabilities`.

Proper workflows separate:

1. **Tool execution health:** Did the job actually succeed under the pinned version?
2. **Report integrity/schema:** Is the report valid with matching hashes?
3. **Mandatory coverage:** Were required modules, routes, actors, and queries checked?
4. **Risk evaluation:** Are findings triaged and exceptions active?

In decision records, write `BLOCKED` with `reasonCode=SCANNER_FAILED` or `MANDATORY_COVERAGE_MISSING`, scan run ID, owner, and rerun steps. Never overwrite the old `BLOCKED` record upon rerun; new runs write new linked decisions.

## 32. Baselines, false positives, and suppressions require history

Legacy repos may use a **SAST debt baseline** to prevent new debt without blocking every PR over known issues. Yet baselines do not mean **all legacy findings are accepted**.

### 32.1. Baseline events to store

- Initial snapshot, source SHA, scope, tool/ruleset, and report hashes.
- Triage/owner per logical finding, false-positive reviews, accepted-risk decisions.
- Ruleset upgrades distinguishing `NEWLY_DETECTED` from `NEWLY_INTRODUCED`.
- Fixes/retests, file/line/fingerprint shifts, and matching reviews.
- Each baseline revision, approver, rationale, and reviewed newly introduced candidates.

**Never auto-update baselines after every merge**; a new flaw could be "laundered" into old debt unreviewed. When adding suppressions, constrain scope/expiry and audit reasons; adding `nosemgrep` to code **never fixes vulnerabilities**.

### 32.2. When changing legacy debt policy

For example, shifting from blocking only new `CRITICAL` to blocking new `HIGH` too. Shadow-evaluate recent PRs, measure FP rates and review latency, prepare owners/triage—never flip one config line and dump untriaged backlogs on teams blindly.

## 33. CI/CD pipeline with two independent approval types

Conceptual workflow:

```yaml
# Workflow pseudocode, NOT runnable GitHub/GitLab/Jenkins syntax.
workflow: audited-security-release
trusted_inputs:
  policy: approved_revision_and_digest
  scanners: pinned_semgrep_codeql_zap
stages:
  - name: policy_resolution
    require_approved_and_effective: true
    output: [policy_digest, approval_reference]
  - name: sast
    tools: [Semgrep, CodeQL]
    input: source_commit_sha
    output: [scan_manifest, sarif_json_reports, report_hashes]
    on_failed_or_incomplete: BLOCKED
  - name: build
    output: [image_digest, build_provenance]
  - name: isolated_staging
    input: image_digest
    require_stable_rollout: true
  - name: dast
    tools: [OWASP_ZAP, authenticated_api_tests]
    fixtures: synthetic_only
    output: [scan_manifest, sanitized_runtime_evidence]
    on_wrong_target_or_missing_auth: BLOCKED
  - name: policy_evaluation
    inputs: [policy_digest, scan_manifests, approved_exceptions]
    output: [decision_id, status, reason_codes]
  - name: release_approval
    require_valid_gate_decision: true
    require_release_owner_authorization: true
  - name: audit_and_promotion
    require_durable_decision_record: true
    require_exact_artifact_digest: true
    output: [deployment_id, audit_reference]
```

This is an **educational spec**: teams must build real stages, permissions, and error handling on their CI platform. Never treat `require_*` keys as active protection without an evaluator and tests proving them.

### 33.1. Two approval types that must stay separate

**Policy-change approval** authorizes changing rules; **release approval** authorizes shipping a concrete candidate under **currently active rules**. A security-policy reviewer is not automatically authorized to approve production releases, and vice versa. Authority mappings vary by organization, yet every record must capture who actually approved.

## 34. Post-incident audit: how to reconstruct a release

Suppose someone reports: "release `d2` shipped despite finding `SEC-201`." Investigators can trace:

1. Locate **release candidate ID** and deployment ID at the time in question; verify image digest `d2` actually deployed.
2. Read the **release decision ID** used by the release controller—never check only current UI state.
3. Identify the **policy revision/digest** loaded by the evaluator, `effective_at`, and approval reference.
4. Retrieve **scan manifests** for Semgrep/CodeQL/ZAP and API tests; verify report hashes, tool versions, scopes, and user/tenant fixtures.
5. Inspect `SEC-201` triage history: risk/confidence, last seen, baseline, false-positive/accepted-risk disposition, expiry.
6. If `WAIVED`, confirm the exception applied **within that environment and candidate lineage**.
7. Inspect **policy-change events** to see if thresholds were relaxed prior to release, who approved, and shadow results.
8. Inspect deployment/rollback events and config drift; did a canary/rolling update cause ZAP to scan an old build?
9. Separate **policy faults**, **pipeline execution faults**, **detector/coverage faults**, **triage faults**, and **human faults**; assign remediation and preventive actions.

**Never draw conclusions from the current dashboard alone.** Dashboards may reflect newer policies/rulesets, re-triaged data, or findings closed post-release. Audits must expose **state known at decision time** alongside subsequent edits.

## 35. Case study exercise: a policy change flips a release status

A hypothetical staging environment holds these records:

```text
P12 — approved policy security-policy-12:
  HIGH + CONFIRMED => FAIL
  Missing mandatory DAST coverage => BLOCKED

P13 — proposed policy security-policy-13:
  HIGH + CONFIRMED => NEEDS_REVIEW
  Missing mandatory DAST coverage => BLOCKED
  Approved? No

C2 — source commit c2; built image digest d2
D2 — isolated-staging currently runs image digest d2/config cfg-8

S1 — CodeQL on c2: finding SEC-417, risk HIGH, confirmed in review
Z1 — ZAP on d2: scan completed, but only /login was reachable
R1 — release summary from a script:
  "passed=true", "policy=latest", "scanner_alert_count=0"

EX1 — accepted-risk exception:
  finding SEC-417, environment=dev-only, expires in 2 days
```

### 35.1. Tasks

1. Identify at least **four contradictions or missing facts** in R1.
2. Which policy revision is effective for evaluation, and why is `latest` insufficient?
3. `SEC-417` is a confirmed High finding; what is the verdict under P12?
4. Since required ZAP coverage failed, what should the aggregate outcome be **before debating severity**?
5. Can EX1 waive the finding for staging?
6. If P13 is approved later, may the **old R1 record be edited** to reflect a P13 verdict?
7. Draft a new decision record with reason codes, digest/source, scan refs, and reviewer actions.
8. Propose policy unit tests and shadow evaluations to confirm whether flipping `FAIL → NEEDS_REVIEW` is properly approved.
9. Describe the break-glass channel if this were a real incident and DAST could not run properly.

### 35.2. Reference solution

- **P13 is unapproved** and must not load just because `policy=latest`. Check the policy registry to confirm P12 is effective for that stage and time.
- **S1** holds `HIGH + CONFIRMED`, candidate for **FAIL** under P12.
- **Z1** never reached required routes, so **mandatory DAST coverage failed**; following preflight order, release evaluation is **BLOCKED** with an explicit reason, while preserving the unresolved High finding.
- **R1** self-declares `passed=true` lacking source/policy digests, provenance, coverage, reasons, or approvals; `scanner_alert_count=0` contradicts S1 and omits run details.
- **EX1** is `dev-only`, inapplicable to isolated staging where scopes differ; also requires checking trusted approval records.
- **P13**, once approved, must produce a fresh evaluation over valid evidence—never overwrite old records or equate relaxing policy with fixing vulnerabilities.
- Release candidate `d2` can advance under policy only when evidence/coverage passes and no unresolved blocking findings or missing exceptions remain.

## 36. Gherkin: verifying policy changes and release auditing

```gherkin
Feature: Track policy changes and audit release decisions

  Scenario: Do not apply unapproved policy revisions
    Given policy revision P12 is approved and effective
    And policy revision P13 is proposed but unapproved
    When CI evaluates release candidate d2
    Then the evaluator loads the exact digest of P12 from the trusted registry
    And the decision record logs policy revision/digest and approval reference

  Scenario: Policy changes must never mutate decision history
    Given decision D100 was created under policy P12 for digest d2
    And policy P13 is later approved and becomes effective
    When the same candidate is re-evaluated
    Then the system creates a new decision ID using P13
    And D100 preserves its original data and historical linkage

  Scenario: Missing DAST coverage is never treated as safe
    Given staging runs confirmed digest d2
    And ZAP crawled only the login page without reaching required APIs
    When the release gate evaluates the scan manifest
    Then the status is BLOCKED with reason MANDATORY_DAST_COVERAGE_MISSING
    And PASS must not be recorded just because ZAP reported zero alerts

  Scenario: Staging exceptions cannot apply to production
    Given finding SEC-417 has an accepted risk approved for staging only
    When the pipeline evaluates a production release
    Then the exception does not apply to production
    And the finding is evaluated under production policy

  Scenario: Raising/lowering HIGH threshold requires semantic diff and reviewer
    Given policy P12 defines HIGH CONFIRMED as FAIL
    And policy P13 proposes changing it to NEEDS_REVIEW
    When the policy change is reviewed
    Then shadow evaluation displays all decisions altered
    And the policy does not take effect before authorized approval

  Scenario: Never complete release if mandatory audit persistence fails
    Given the provisional security verdict is PASS
    And policy requires appending an audit record prior to promotion
    When the audit store fails to confirm persistence
    Then promotion halts in BLOCKED state
    And the system logs or alerts to enable controlled retry

  Scenario: Do not mark vulnerabilities fixed via suppressions
    Given SAST has a confirmed SQL Injection finding
    And a developer adds a suppression comment instead of SQL binding
    When the scan stops reporting that finding
    Then audit triage does not auto-transition the finding to FIXED_VERIFIED
    And reviewers require source–sink checks and regression tests
```

Scenarios serve as **acceptance criteria**; executing them requires step definitions, mock/sandbox policy registries, stable report fixtures, approval stores, audit stores, and assertions. Gherkin text alone does not enforce release gates.

## 37. Design, operations, and audit checklist

- [ ] Separate policy version, scanner ruleset/query pack, application artifact, and runtime config.
- [ ] Maintain `policy_id`, immutable revision/digest, owner, and verified approval reference.
- [ ] Policy branches enforce real reviews/permissions/ownership; untrusted PRs cannot relax gates.
- [ ] Changes to thresholds, scope, exclusions, baselines, exceptions, and CI permissions are governed.
- [ ] Every policy change records request, rationale, old/new digests, author, reviewer, and effective window.
- [ ] Maintain **semantic diffs** and unit tests for FAIL/NEEDS_REVIEW/BLOCKED/PASS—not just Git text diffs.
- [ ] Shadow evaluations log exact evidence set, versions, decision deltas, and reviewer.
- [ ] Never use mutable `latest`/`main`/tags as policy identity inside decisions.
- [ ] CI logs **exact loaded policy digest**; policy changes mid-scan/release trigger re-evaluation if needed.
- [ ] Record source SHAs, tool versions, ruleset/query versions, scan run IDs, and report hashes.
- [ ] Verify CodeQL/Semgrep coverage; missing databases/modules never produce PASS.
- [ ] ZAP tracks target, deployment digest, authenticated context, routes/methods, and real coverage.
- [ ] DAST runs strictly on authorized environments/routes with synthetic fixtures and safe bounds.
- [ ] Distinguish valid scan reports, zero findings in scope, and scanner failures/partials.
- [ ] Legacy baselines never auto-mean accepted risk; baseline updates require approval.
- [ ] False positives, suppressions, and accepted risks include reviewer, evidence, scope, and expiry.
- [ ] Staging exceptions never bleed into production; revocations checked on evaluation.
- [ ] Gate `PASS` differs from release approval and deployment success; log separate events.
- [ ] Decision records include candidate digest, policy digest, evidence refs, status, and reason codes.
- [ ] `BLOCKED`/`FAIL` outputs are preserved on reruns; new runs link via `supersedes`.
- [ ] Audit stores enforce access controls, append-only/retention/integrity per threat model.
- [ ] Verify report/manifest hashes; never treat hashes alone as independent provenance proof.
- [ ] Canonical record digests/hashes avoid self-referential cycles.
- [ ] Mandatory audit-store failures never get skipped to release.
- [ ] Idempotency/retry designs prevent conflicting conclusions after network faults.
- [ ] Rollouts/canaries/rollbacks preserve exact artifact digests and per-environment audit events.
- [ ] Emergency overrides require incident, approver, scope, TTL, residual risk, and retest.
- [ ] Audits/logs/reports redact tokens, cookies, secrets, signed URLs, and PII with clear ACLs/retention.
- [ ] Dashboards surface scan coverage, blocked runs, policy drift, rule edits, and expired exceptions.
- [ ] Conduct audit drills reconstructing past releases from original policies, sources, artifacts, and reports.

## 38. Summary

**Tracking policy changes and auditing release decisions** is essential to a trustworthy quality gate. A `PASS` is hollow unless you know **which policy revision applied**, which scanners/rulesets and scopes ran, **which artifact was actually tested**, who approved exceptions, and why release moved forward. Policies require **versioning, semantic diffs, review/approval, effective windows, and rollback plans**; every evaluation requires a **decision ID, reason codes, integrity/provenance-backed evidence, and non-overwritable audit trails**.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to find and trace source findings, **OWASP ZAP with API/browser tests** for runtime proof on exact builds and environments, and bind them to approved policy-as-code in CI/CD. **Never turn scanner failures, missing coverage, policy drift, expired exceptions, or empty reports into proof of safety.** A good release decision is not only right at release time—it remains **explainable, auditable, and accountable** long afterward.
