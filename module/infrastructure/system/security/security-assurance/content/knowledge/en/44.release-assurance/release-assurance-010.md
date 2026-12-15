# Release Conclusion: Making Evidence-Backed Security Release Decisions

## 1. What Is a Release Conclusion?

A **release conclusion** in security assurance is a substantiated judgment on whether a release **qualifies to enter a defined environment, deployment stage, or user scope**, based on security requirements, control status, test results, residual risk, operational capability, and evidence limitations at decision time.

Within the **Release assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the release conclusion connects **risk analysis → security requirements → controls → testing/audit → evidence → decision → monitoring and remediation**. It is neither a Boolean `approved=true` flag nor a casual “test suite is green”. A sound conclusion clearly explains **what we know, what we do not know, what could alter the decision, and who is accountable**.

Example: `invoice-api` prepares to upgrade from build `b-17` to `b-18`. Unit tests and SAST pass, yet the new export endpoint lacks negative cross-tenant access tests. The release manager cannot cite 95% passing executed tests to assert that **tenant data is protected across the entire release**. The untested portion is a critical **assurance gap** requiring supplemental evidence or an authorized policy exception if eligible.

Conversely, if build `b-18` allows a tenant A token to download tenant B's files, that is **evidence of a control failure**, not just missing paperwork. The proper response is typically holding the release, containment, or incident response matched to impact—never letting a large PASS count override counter-evidence.

**Release conclusions are valid strictly at a point in time and within a defined scope.** A `GO` for a single-region canary does not imply `GO` for all regions or `GO` indefinitely. Post-deploy, configuration drift, event-source outages, or newly disclosed exploits can invalidate the original basis.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish security assurance conclusions, release readiness, release approvals, risk acceptance, deployment outcomes, and post-release verification.
2. Build risk- and objective-based **release acceptance criteria**.
3. Assemble release evidence packages bound to exact code, build digests, configurations, environments, scope, and timestamps.
4. Classify `GO`, `GO_WITH_CONDITIONS`, `HOLD`, `NO_GO`, and `ROLLBACK/CONTAIN` without equating `UNKNOWN` with PASS.
5. Synthesize findings, test coverage, exceptions, and residual risk in an auditable manner.
6. Write release conclusions stating clear claims, supporting evidence, assumptions, limitations, approvers, and monitoring conditions.
7. Design pre-release, canary, post-release, and context-driven reassessment workflows.
8. Test release decision logic and assurance reporting for missing sources, version mismatches, regressions, and expired exceptions.

## 2. Distinguishing Conclusion Layers in the Release Lifecycle

Saying “the release was approved” can obscure distinct activities. Separate at least these layers:

| Layer | Question | Involved People/Groups | Output |
|---|---|---|---|
| **Security evidence assessment** | Are controls and tests adequately verified in scope? | Security reviewers, control owners | Findings, coverage, assurance claims, limitations |
| **Release readiness conclusion** | Per release criteria, does the release have sufficient basis to proceed in scope? | Release assurance reviewers, release team | Reasoned `GO/HOLD/NO_GO/CONDITIONAL` |
| **Risk/exception decision** | Can remaining residual risk or requirement deviations be temporarily accepted? | Authorized risk owners, policy/legal if needed | Conditioned risk decision or exception record |
| **Release authorization & execution** | Who authorizes deployment and how did live deployment go? | Release authority, operations, change management | Approval, deployment events, outcomes, rollback |
| **Post-release assurance** | Do runtime artifact/controls and monitoring hold post-deploy? | Platform/SecOps, service owner, assurance | Runtime verification, monitoring, follow-up findings |

A **security reviewer** may conclude “evidence is insufficient”, while a **risk owner** accepts a bounded level of risk within authority; if policy permits and no hard stop is breached, the **release authority** can still authorize a constrained rollout. Keep these decisions **separate**, never rewriting a review into “security control PASS”.

### 2.1. Approvals and Conclusions Are Not Interchangeable

- `TEST_PASSED`: a specific check met acceptance criteria in scope.
- `CONTROL_SUPPORTED`: evidence supports the control claim within evaluated scope and period.
- `RISK_ACCEPTED`: authorized actor accepted remaining risk with explicit bounds.
- `RELEASE_AUTHORIZED`: authorized actor permitted release execution under conditions.
- `DEPLOYED`: artifact was actually deployed.
- `POST_RELEASE_VERIFIED`: specified post-deployment verification criteria were confirmed.

Never infer `DEPLOYED ⇒ SECURE` or `RISK_ACCEPTED ⇒ CONTROL_PASSED`.

## 3. A Release Conclusion Is a Bounded Assurance Claim

A release conclusion should read like a **claim**:

> “For release R, artifact A, environment E, and scope S, as of time T, security conditions under policy P were checked with the listed evidence; remaining findings/limitations were dispositioned via corresponding decisions; the release may (or may not) proceed to stage G.”

A claim requires:

| Element | Meaning |
|---|---|
| **Subject** | Release/build, service, features, and changes under decision |
| **Target** | Environment, region, cloud account, tenant cohort, feature flag, deployment stage |
| **Risk context** | Data classification, criticality, attack surface, priority threat scenarios |
| **Requirements** | Versioned security policies, standards, baselines, release gate rules |
| **Evidence** | Test runs, artifact provenance, security reviews, effective configs, audit logs |
| **Acceptance criteria** | Conditions to satisfy and non-waivable rules |
| **Open issues** | Findings, exceptions, missing evidence, untested scope, unknowns |
| **Decision** | GO/HOLD/NO_GO/GO_WITH_CONDITIONS and rationale |
| **Authority** | Reviewer, risk approver, and release approver |
| **Validity** | `as_of`, expiry, rollout stage, change triggers |
| **Post-release obligations** | Health checks, canary criteria, monitoring, follow-up, rollback/containment |

**Do not promise “absolute security”.** Security assurance carries value when stating exact scope and limitations, especially across complex multi-dependency changes.

### 3.1. A Weak Conclusion vs. a Strong Conclusion

**Weak:** “Scanned and QA PASSED; ready to release.”

**Stronger:**

> “As of 10:00 UTC on the assessment date, build digest D of `invoice-api` completed mandatory checks for routes listed in inventory I on staging with verified artifact integrity. Cross-tenant export tests remain unexecuted, and `export-worker` audit source coverage is unverified. Therefore, there is insufficient basis for full-production GO; test E and source check L must complete prior to re-approval. Available evidence does not support tenant isolation on the export route.”

The second statement specifies **what would change the decision**. When tests are incomplete, never presume they will pass later.

## 4. Inputs to a Release Conclusion

Release reviewers should not start from a green dashboard; first establish the **evaluation population and requirements**.

| Input Group | What Must Be Known |
|---|---|
| **Change description** | Release ID, change tickets, features, hotfixes, added/removed capabilities |
| **System context** | Architecture, inventory, data flows, tenant boundaries, trust assumptions |
| **Security objectives** | Confidentiality, integrity, availability, privacy, recoverability |
| **Requirement sources** | Internal policies, standards, baselines, contracts, and other obligations if applicable |
| **Risk assessment** | Impact, exploitability, exposure, asset criticality, critical threats |
| **Design/control changes** | Authn/authz, KMS, IAM, logging, network, supply chain, DR/BC |
| **Test plan** | Required tests, expected behavior, environment, owners, sample/population |
| **Execution evidence** | Test results, scans, reviews, policy evaluations, sign-offs |
| **Artifact provenance** | Commit, toolchain, dependency snapshot, digest, signatures if applicable |
| **Deployment plan** | Targets, windows, canary cohort, feature flags, rollback/roll-forward |
| **Operational readiness** | Monitoring, source health, on-call, incident response, restore paths |
| **Open findings/exceptions** | Severity, affected scope, remediation, accepted risk, and expiry |

**Scope comes first.** If the inventory omits a new production account, “passed across all scanned accounts” cannot support “passed across all production”. Never drop data-deficient assets from the denominator to improve metrics.

## 5. Step 1 — Define Release Scope and Change Magnitude

Before checking PASS/FAIL, answer: **which build, what is changing, where does it run, and who is impacted?**

### 5.1. Mandatory Scope Dimensions

- **Artifact:** source commit, build ID, image digest, packages, SBOM if used.
- **Runtime:** environment, production accounts, clusters, regions, namespaces, tenant cohorts.
- **Interfaces:** API endpoints, background jobs, batch/exports, integrations, webhooks, admin routes.
- **Identity:** users, privileged users, service accounts, CI/CD identities, vendor tokens.
- **Data:** personal data, customer data, invoices, payment data, secrets, logs, backups.
- **Dependencies:** IdP, KMS, databases, message brokers, object stores, CDNs, SIEM, vendor APIs.
- **Release mechanics:** feature flags, schema migrations, deployment rings, staged rollouts, manual operations.
- **Time:** build, scan, review, deploy dates, and coverage periods of operating evidence.

### 5.2. “One Release” Can Comprise Many Subjects

A SaaS release might bundle:

1. New API service build.
2. One-time database migration.
3. New worker image.
4. IAM role update.
5. Feature flag enabled for one cohort.
6. Monitoring rule and dashboard updates.

If security tests ran only on the API build, reviewers cannot infer that **migration, worker IAM, and detection rules** passed. A **release bill of materials** or manifest listing every component and its version may be required.

## 6. Step 2 — Risk-Based Change Impact Assessment

Release conclusions must examine impacts on **security objectives**, not just count code changes.

| Change Type | Critical Failure Mode | Priority Evidence |
|---|---|---|
| Authorization middleware | Skips tenant/resource ownership checks | Cross-tenant negative E2E and service-token tests |
| Identity provider config | MFA/SSO/session bypass | Effective IdP policy, revoked-user and negative authn tests |
| Cloud IAM role | Excess privileges or widened trust policy | Effective permissions, diffs, and approvals |
| KMS/key rotation | Unauthorized decrypt or broken restores | Key-use negative tests, restore rehearsals |
| Object storage/exports | Mis-scoped signed URLs, cache data leaks | Download expiry, resource authz, storage ACLs |
| Logging pipeline | Audit source lost or detector misses schema | End-to-end synthetic events, source health |
| CI/CD pipeline | Gate bypassed, bad artifact signing, over-scoped deploy token | Gate enforcement, provenance, protected deployment |
| Dependency/image | Changed secure defaults, new advisories, supply-chain exposure | SCA/image scans, digest match, targeted regressions |
| Database migration | Cross-tenant joins, data loss, incompatible rollback | Data integrity/isolation and restore/rollback checks |
| Network/ingress | Public management ports, mTLS bypass | Effective configs and path tests |
| Vendor integration | Expanded data scope, subprocessors, new API privileges | Scope/contract evidence and integration tests |

A small change at a security boundary can carry massive risk, while a large UI layout change may be low risk. Classify by **consequence, exploitability, exposure, and dependencies**—not diff size.

### 6.1. Risk-Based Test Selection Never Drops Mandatory Invariants

Baseline tests for authorization, data protection, artifact provenance, logging, and recoverability may be required per service tier. Impact assessment adds targeted checks; never slap an unsubstantiated “unrelated” label to skip policy-mandated critical tests.

## 7. Step 3 — Verifiable Release Acceptance Criteria

**Acceptance criteria** specify the conditions required to advance a release to a target stage. Agree on them **before reading test results**, avoiding shifting goalposts when tests fail.

A typical criteria set includes:

1. Zero **verified security failures** in hard-stop categories lacking policy-compliant containment/remediation.
2. Required security controls hold tests/evidence **matching the artifact, environment, and scope**.
3. Required tests carry clear statuses: PASS/FAIL/SKIP/ERROR/UNKNOWN; never turn missing into PASS.
4. Test coverage encompasses **critical changes and trust boundaries**.
5. SAST/SCA/IaC/secret scans and reviews satisfy policy, with exceptions tracked separately.
6. Artifacts are signed/provenance-verified per rules and match the deployed digest.
7. IAM, encryption, logging, backup/DR, and runtime configs exhibit zero unresolved critical regressions.
8. All high-impact findings, mitigations, and risk exceptions follow the authority matrix.
9. Rollback/roll-forward/containment plans are feasible; at least one recovery path evaluated against live dependencies.
10. Monitoring/source health, on-call, and incident escalation are ready post-release.
11. Post-check milestones, owners, canary exit criteria, and kill switches are defined.
12. Any unresolved limitations are disclosed in the decision without breaching policy bounds.

### 7.1. “Zero Criticals” Is Not Enough

A report showing `0 Critical` while scanners failed to run or inventory was incomplete supports no conclusion. Combine **finding state + source health + coverage + review quality**.

Conversely, a Critical finding may require applicability checks on the actual artifact before judging the release; never downgrade severity or delete findings just to clear a gate.

### 7.2. Hard Stops vs. Soft Gates

- **Hard stop:** a policy condition barring standard exceptions—for instance, verified cross-tenant customer data exposure in a sensitive scope under a hypothetical policy.
- **Conditional gate:** may advance within bounded scope with an approved risk decision, verified compensating controls, and an explicit expiry.
- **Informational check:** supplies supporting evidence without automatically gating release, though related findings still require review.

Hard stops are **internal rules approved under risk/obligations**, not a universal checklist identical across all companies.

## 8. Release Decision States

A clear state model avoids ambiguous “Approve” buttons.

| State | Typical Condition | Action |
|---|---|---|
| **GO** | Evidence satisfies mandatory gates in scope; no policy blockers remain | Proceed to stated stage; execute post-checks |
| **GO_WITH_CONDITIONS** | Permitted gaps have bounded scope, approvals, mitigations, and review dates | Deploy constrained; monitor and enforce conditions |
| **HOLD** | Tests/evidence missing, stale, sources broken, or inconclusive results | Pause normal path; supplement info / retest |
| **NO_GO** | Verified security failure or hard stop; no permitted workaround | Block stage; remediate/contain then reassess |
| **ROLLBACK_OR_CONTAIN** | Post-deploy regression, monitoring loss, or safety guardrail breach | Follow runbooks and authority; never assume rollback is always safe |
| **REASSESS_REQUIRED** | Material change post-conclusion or decision conditions invalidated | Re-evaluate claims, evidence, and approvals |

**`HOLD` differs from `NO_GO`.** `HOLD` usually reflects insufficient basis; `NO_GO` reflects evidence or policy prohibiting release progression. Neither implies “we proved the system is unsafe in every context”.

**`GO_WITH_CONDITIONS` is not “partial PASS”.** It is a bounded governance decision; underlying FAIL or UNKNOWN security tests/controls must still show accurately.

## 9. Workflow from Evidence to Conclusion

```mermaid
flowchart TD
    A["Release scope, manifest and security requirements"] --> B["Change-impact + test requirements"]
    B --> C["Evidence collection & validity"]
    C --> D{"Coverage, provenance, freshness sufficient?"}
    D -- "No" --> H["HOLD: evidence gap or stale"]
    D -- "Yes" --> E{"Verified failure / hard stop?"}
    E -- "Yes" --> N["NO_GO: fix, contain, incident triage"]
    E -- "No" --> F{"Residual risk / exceptions remain?"}
    F -- "Non-blocking" --> G["GO per stage and scope"]
    F -- "Yes" --> J{"Eligible under policy and authority?"}
    J -- "No" --> N
    J -- "Yes; conditions met" --> K["GO_WITH_CONDITIONS bounded"]
    J -- "Insufficient" --> H
    G --> P["Deploy, canary and runtime verification"]
    K --> P
    P --> Q{"Guardrails and post-release checks met?"}
    Q -- "Yes" --> R["Record post-release conclusion, continue monitoring"]
    Q -- "No" --> S["Pause / rollback / contain / reassess"]
    S --> C
```

In practice, `GO` may still require change windows, approvals, and segregation of duties; this diagram illustrates the **assurance decision**, not skipping corporate release management.

### 9.1. Deliberate Evaluation Sequence

- **Never evaluate risk acceptance before knowing exact findings and scope.**
- **Never treat missing evidence as a verified failure**, yet never pass it through either.
- **Never adjust severity subjectively** just to clear a failed gate.
- **Never substitute risk acceptance** for hard stops or non-waivable obligations.
- **Never release broadly** on evidence covering only a canary, staging, or single tenant.

## 10. Evidence Quality and Fitness for Purpose

A release decision is only as strong as its supporting evidence. Assess multiple dimensions:

| Attribute | Verification Question |
|---|---|
| **Authenticity/provenance** | Which source built the artifact, which collector gathered records, and is it traceable? |
| **Integrity** | Were evidence and artifacts protected from unauthorized post-capture changes? |
| **Relevance** | Does this check support the exact requirement/security claim? |
| **Completeness** | Are all required endpoints, identities, assets, regions, periods, and test cases covered? |
| **Freshness** | Does evidence still reflect current state after relevant changes? |
| **Environment parity** | Do staging and production differ in config, IdP, network, data, or feature flags? |
| **Artifact match** | Does the scanned/tested build share the exact digest slated for deployment? |
| **Reproducibility** | Are tool/test versions, inputs, expected/actual, and run IDs retained for verification? |
| **Independence** | Do “independent” evidence pieces share a common single point of failure? |
| **Limitations** | Are there skipped tests, truncated outputs, missing sources, or unhandled exceptions? |

### 10.1. Fresh Upload Does Not Mean Fresh Data

A report uploaded at 14:00 may hold a runtime scan from 09:00 while IAM changed in between. Store `uploaded_at`, `test_run_at`, `observed_at`, `period_end`, and `reviewed_at` separately.

A newly published vendor report covering only older products and past audit periods does not support a release introducing a new integration without bridging/scope analysis.

### 10.2. Signatures and Hashes Do Not Prove Business-Logic Security

Hashes compare bytes and signatures verify origin under a trust policy; neither proves **proper authorization**, **absence of data leaks**, or **freedom from vulnerabilities**. Threat-scenario tests and arguments remain necessary.

## 11. Test Coverage and Mandatory Denominators

A release can PASS 500 tests while missing a single new endpoint. Conclusions must rest on the **required test matrix**, not arbitrary passing test counts.

Suppose a release has 40 mandatory security test scenarios:

| Status | Count | Meaning |
|---|---:|---|
| PASS | 31 | Tested and satisfied criteria |
| FAIL | 2 | Evidenced non-conformity |
| NOT_RUN | 4 | Did not execute |
| ERROR | 2 | Tool/pipeline yielded no conclusion |
| INCONCLUSIVE | 1 | Output insufficient to determine |
| **Total** | **40** | Full denominator must be preserved |

`Required test verified pass rate = 31/40 = 77.5%` on the mandatory matrix. Never compute `31/(31+2) ≈ 93.9%` and advertise it as the pass rate for **all 40** required tests. Both figures answer different questions, so always state the denominator.

Yet **77.5% is not a “safety percentage” either**. One FAIL on cross-tenant reads can outweigh dozens of PASSes on low-risk checks.

### 11.1. Covering the Population, Not Only Test IDs

If an “IAM least privilege” check scanned only 2 of 4 production cloud accounts, the test status alone misrepresents coverage. Separate:

- Required account/region/tenant population.
- Observed population.
- Which subset queries/tests actually executed on.
- Sources blocked by permissions or returning no data.
- Approved exclusions and report limitations.

**Missing data must never turn into 0 violations.**

## 12. Findings, Risk Levels, and Release Decisions

Evaluate open findings by **consequence, exploitability, exposure, relevance to release scope, and remediation/mitigation evidence**.

| Finding State | Impact on Release |
|---|---|
| **Verified critical failure in scope** | Usually triggers NO_GO/hard stop or incident/containment per policy |
| **High finding with tested compensating control** | Assess residual risk, exception authority, and bounding conditions |
| **Clearly justified out-of-scope finding** | Does not automatically block release; log rationale and dependencies |
| **Untriaged scanner output** | Not yet a confirmed failure; requires triage and prioritization |
| **Evidenced known false positive** | May be cleared from blocking per workflow, keeping audit trail |
| **Fix claimed, un-retested** | Never mark `VERIFIED_CLOSED`; requires verification |
| **Fixed and properly retested** | May clear blocker within verified scope/tests |
| **Missing logging or test source** | Assurance gap; never auto-convert to COMPLIANT |
| **Time-bound risk acceptance** | Decision to proceed within scope; finding stays open until fixed |

### 12.1. Separating Three Types of Gaps

- **Control gap:** evidence proves the control failed; requires fix/mitigation.
- **Evidence gap:** missing source/coverage; unknown if control holds; requires collection/verification.
- **Policy/requirements gap:** published criteria are missing, conflicting, or miss real risk; requires governance review.

All three can coexist. For instance, a verified object-ACL flaw **plus** a disconnected log collector represent both a control failure and an assurance gap.

### 12.2. Remediation Aging and Releases

A 45-day-old finding remains 45 days old after a `GO_WITH_CONDITIONS` release—its age never resets on a new release decision. Once fixed and deployed, retest before marking `VERIFIED_CLOSED`. Never open a fresh ticket with a new discovery date to hide overdue aging.

## 13. GO_WITH_CONDITIONS and Risk Acceptance

Release conditions must be **verifiable and owned**, never vague promises like “monitor closely”.

A conditional decision should specify:

| Condition | Concrete Specification |
|---|---|
| **Scope** | E.g., 5% customer canary in region A only; bulk export disabled |
| **Time window** | Explicit expiry and review milestone; no auto-renewal |
| **Compensating control** | Tested rule/privilege restriction with ID, build, and evidence |
| **Monitoring** | Synthetic negative tests, audit lag, source last-seen, on-call owner |
| **Stop condition** | Cross-tenant access FAIL, config drift, telemetry loss, incident signal |
| **Revalidation deadline** | When missing tests must run and who owns completion |
| **Risk acceptance** | Signed/workflow decision, risk scenario, residual risk, authority |
| **Exposure boundary** | Feature flag, account allowlist, rate limits, or disable switch |
| **Response plan** | Pause rollout, revoke credentials, safe containment/rollback |
| **Evidence/approval** | Decision ID, policy version, reviewer, and release approver |

### 13.1. Conditional GO Is Not Permitted for All Cases

If a negative test proves tenant A can read tenant B's invoice files and policy designates cross-tenant customer data exposure a hard stop, never grant “GO_WITH_CONDITIONS because the business owner promised a fix next week”. Prioritize containment, impact investigation, and remediation under proper authority.

Where policy permits exceptions, **the reviewer keeps the control verdict as FAIL** while the risk owner conditionally accepts the risk. Reports preserve both labels and explain fully.

### 13.2. Insufficient Conditions

- “Security team will keep an eye on it.”
- “Nobody has exploited it so far.”
- “Vendor says they're working on it.”
- “We'll fix it next sprint.”
- “We'll monitor in SIEM” without verifying logs even reach SIEM.

Convert such statements into **owner, metric, evidence, deadline, threshold, and failure action** before treating them as real guardrails.

## 14. Who Owns the Conclusion vs. Who Authorizes Release?

Releases cross multiple authorities. Security leads should not unilaterally dictate all business priorities, nor should code owners unilaterally waive critical gates.

| Role | Typical Accountability |
|---|---|
| **Release manager** | Coordinates readiness, time windows, dependencies, and overall governance sign-off |
| **Service/business owner** | Defines impact, criticality, business priorities, and contingencies |
| **Control/security owner** | Designs/maintains controls, supplies tests, fixes findings |
| **Security assurance reviewer** | Inspects scope, quality, findings, claims, limitations, and issues expert verdict |
| **Authorized risk owner** | Evaluates/accepts residual risk or exceptions within policy limits |
| **Change/release authority** | Authorizes deployment into target environment/stage per process |
| **Platform/SRE/DevOps** | Executes deploy, runtime checks, monitoring, rollback |
| **SecOps/incident team** | Verifies telemetry, detects regressions, contains incidents |
| **Legal/privacy/compliance** | Reviews data/contractual duties when scope requires |
| **Internal audit** | Independently assesses workflow completeness, evidence, and traceability |

### 14.1. Segregation of Duties

For high-risk releases, the code author must not be the sole party evaluating tests, approving exceptions, and authorizing deployment. Enforce multi-role approvals, independent checks, or automated policy enforcement tailored to org size.

**Dissent must be preserved.** If the security reviewer recommends NO_GO, the business owner pushes to deploy due to outage impact, and the risk committee grants bounded approval, the record must retain the original objection, authority, justification, and non-waivable constraints.

## 15. Sample Release Decision Table

| Criterion | Status | Evidence | Decision / Action |
|---|---|---|---|
| Artifact identity | PASS | Build digest + deployment manifest | Can use digest-bound tests |
| Authn/authz regression | FAIL | Negative test E-AUTH-17 | Block affected scope; remediate |
| Cloud IAM least privilege | UNDER_REVIEW | Policy diff lacking effective-permission test | No conclusion yet |
| Audit logging coverage | UNKNOWN | `export-worker` collector receives no events | Restore source; test end-to-end |
| Critical vulnerability scan | PASS_WITH_SCOPE | Image scan and rule version | State scope; do not infer zero flaws |
| Backup/restore readiness | STALE | Restore test predates key rotation | Retest decrypt/recovery path |
| Rollback safety | PENDING | Migration compatibility untested | Verify or prepare roll-forward |
| Risk exception | NOT_APPROVED | Lacks authority decision | Cannot rely on exception |
| Deployment approval | NOT_GRANTED | Readiness retains blockers | `NO_GO` or `HOLD` per rules and failure |

Here, the negative authz test **FAILED**, providing clear grounds for `NO_GO` on the affected scope. UNDER_REVIEW/UNKNOWN cells remain distinct issues rather than erasing the FAIL.

### 15.1. Short Executive Conclusion Sample

> “Release R is not authorized for production expansion at time T because test E confirmed cross-tenant access on the export route; additionally, audit coverage and rollback safety remain unverified. Owner A will fix authorization, owner B will restore auditing, and owner C will verify a safe rollback strategy. Security assurance will re-review once target evidence is complete and containment is verified.”

The conclusion cites **reasons and actions**, not just “red”.

## 16. Data Fields of a Release Conclusion Record

A record must preserve **why the decision was made** and **what was known at that exact time**.

| Group | Key Fields |
|---|---|
| **Identity** | `conclusion_id`, `release_id`, `change_id`, `decision_version` |
| **Subject** | `service`, `artifact_digest`, `source_commit`, `manifest_ref` |
| **Scope** | `target_environment`, `regions`, `accounts`, `tenant_cohort`, `feature_flags` |
| **Policy** | `policy_version`, `applicable_requirements`, `hard_stop_rules` |
| **Risk** | `risk_assessment_ref`, `criticality`, `open_findings`, `residual_risk` |
| **Coverage** | `required_test_matrix`, `executed`, `failed`, `skipped`, `not_run`, `unknown` |
| **Evidence** | `evidence_refs`, `test_runs`, `source_health`, `artifact_provenance`, `limitations` |
| **Conclusion** | `readiness_state`, `reason_codes`, `claim_text`, `as_of` |
| **Authority** | `assessed_by`, `risk_accepted_by`, `approved_by`, `approval_record` |
| **Conditions** | `allowed_scope`, `expires_at`, `stop_conditions`, `next_review_at` |
| **Operations** | `rollout_stage`, `canary_gates`, `rollback_plan_ref`, `on_call` |
| **History** | `supersedes`, `invalidated_at`, `invalidation_reason`, `post_release_ref` |

Never store secrets, raw auth tokens, or customer data in decision records. Reference protected evidence repositories instead.

## 17. YAML Example: A Re-Verifiable HOLD Decision

This sample is **structurally illustrative**; it is neither a real release decision nor ready-to-run CI/CD configuration:

```yaml
release_conclusion:
  conclusion_id: REL-CONCLUSION-2026-010
  version: 1
  release_id: REL-INVOICE-B18
  change_id: CH-INVOICE-102
  service: invoice-platform
  subject:
    source_commit: "example-commit-b18"
    artifact_digest: "example-sha256-build-b18"
    manifest_ref: "release-manifest://invoice/b18"
  target:
    environment: production
    regions: [region-a]
    services: [invoice-api, export-worker]
    cohort: "full-production"
    feature_flags: [invoice-export-v2]
  assessment:
    as_of: "2026-11-28T10:00:00Z"
    policy_version: "release-security-gates-v4"
    security_objectives:
      - tenant_confidentiality
      - privileged_access_control
      - auditability
      - recoverability
    evidence_refs:
      - "evidence-store://build/b18/provenance"
      - "evidence-store://test/b18/authz-negative"
    required_tests:
      - id: T-AUTHZ-EXPORT-CROSS-TENANT
        status: NOT_RUN
      - id: T-IAM-WORKER-EFFECTIVE
        status: PENDING
      - id: T-LOG-EXPORT-E2E
        status: UNKNOWN_SOURCE
    unknowns:
      - "New export endpoint not in approved API inventory"
      - "Worker audit source coverage not verified"
  risk:
    open_findings: []
    risk_acceptance_ref: null
    exception_status: NOT_APPROVED
  conclusion:
    readiness_state: HOLD
    reason_codes:
      - MISSING_REQUIRED_AUTHORIZATION_TEST
      - INCOMPLETE_ENDPOINT_COVERAGE
      - UNVERIFIED_AUDIT_SOURCE
    scope_limitation: "No authorization to expand export feature to production"
  reviewers:
    security_assurance: security_assurance_team
    control_owner: invoice_api_team
    release_approver: null
  conditions:
    next_review_at: null
    required_before_reassessment:
      - "Complete cross-tenant export test on target build"
      - "Verify worker IAM and audit source health"
      - "Update endpoint inventory and change-impact assessment"
  operations:
    rollout_authorized: false
    rollback_plan_ref: "controlled-change-record://CH-INVOICE-102/rollback"
```

The `HOLD` outcome reflects **insufficient evidence**, not that the control is proven broken. Once a failing test proves unauthorized data reads, a new decision must reflect `NO_GO`/hard stop per policy while preserving history.

### 17.1. Semantics of `PENDING`

`PENDING` is not a security verdict. For required tests, evaluators must normalize to valid conclusive/gap statuses (`NOT_RUN`, `ERROR`, `INCONCLUSIVE`, `PASS`, `FAIL`) with rationale—never treating `PENDING` as PASS.

`release_approver: null` means **no approval exists**; `rollout_authorized: false` is consistent. Workflows must never infer authority simply because an artifact exists.

## 18. Decision Synthesis Pseudocode

Illustrative pseudocode avoiding confusion across `UNKNOWN`, `FAIL`, and `APPROVED_EXCEPTION`:

```text
function assessRelease(release, policy, evidence, asOf):
    scope = resolveReleaseManifestAndTargetScope(release)
    required = selectSecurityRequirementsAndTests(scope, policy)
    failures = verifiedFailuresApplicableToTarget(release, evidence)
    if containsProhibitedFailure(failures, policy):
        return NO_GO("HARD_STOP_SECURITY_FAILURE", failures)

    gaps = []
    if scope is incomplete or unknown:
        gaps.add("RELEASE_SCOPE_INCOMPLETE")
    if not evidenceProvenanceAndBuildMatch(evidence, release.digest):
        gaps.add("ARTIFACT_OR_EVIDENCE_MISMATCH")
    if requiredTestsHaveMissingSourceOrCoverage(required, evidence):
        gaps.add("INSUFFICIENT_EVIDENCE")
    if requiredEvidenceStaleAfterRelevantChange(required, evidence):
        gaps.add("NEEDS_REVALIDATION")
    if not operationalReadinessAndRecoveryEvidenceAdequate(release):
        gaps.add("OPERATIONAL_READINESS_GAP")

    decision = null
    if containsUnresolvedRequiredFailure(failures):
        decision = findAuthorizedRiskException(failures, scope, asOf)
        if not policyAllowsException(decision, failures):
            return NO_GO("UNRESOLVED_SECURITY_FAILURE")
        if not compensatingMeasuresVerified(decision, evidence):
            gaps.add("EXCEPTION_CONDITIONS_UNVERIFIED")
        if not isValidTimeBoundApproval(decision, scope, asOf):
            gaps.add("INVALID_OR_EXPIRED_EXCEPTION")

    if gaps is not empty:
        return HOLD(gaps, failures)

    if decision is not null:
        return GO_WITH_CONDITIONS(decision.scope, decision.stopConditions)

    return GO(scope, asOf, evidence.references, limitations)
```

This is **not a complete production algorithm**. Real engines must handle concurrent controls/claims, event ordering, clock skew, policy precedence, release authorities, applicable laws/contracts, and post-deploy monitoring. Critically, never stop checking once a valid exception is found and ignore **other unexecuted required tests**; aggregate all blockers and unknowns before finalizing the decision.

### 18.1. Decision Engine Invariants

- Never issue `GO` while a verified hard-stop failure exists.
- Issue `GO_WITH_CONDITIONS` only when scope, authority, conditions, and expiry satisfy policy and **all other mandatory acceptance criteria** are met.
- `UNKNOWN`, `SKIP`, `ERROR`, `STALE` never default to PASS.
- Expired exceptions or shifted scope force decision re-evaluation.
- A positive PASS never cancels a negative security FAIL on the same control.
- Empty scan output from an offline source is never `NO_FINDING`.
- Release GO never marks open findings as verified remediated.

## 19. Conclusions Pre-Release, at Canary, and Post-Release

A **release conclusion** has a lifecycle rather than ending assurance at pre-deploy sign-off.

```mermaid
flowchart LR
    A["Pre-release assessment"] --> B{"Readiness GO / HOLD / NO_GO?"}
    B -- "GO or conditional" --> C["Deploy canary / limited scope"]
    B -- "HOLD / NO_GO" --> X["Fix, gather evidence, reassess"]
    C --> D["Verify runtime digest, config, controls"]
    D --> E{"Security probes + telemetry guardrails met?"}
    E -- "Yes" --> F["Progressive rollout / broader decision"]
    E -- "No" --> G["Pause, contain, rollback/roll-forward"]
    F --> H["Post-release assurance snapshot"]
    H --> I["Monitor drift, incidents, and changes"]
    I --> J{"Relevant change or failure?"}
    J -- "Yes" --> X
    J -- "No" --> I
    G --> X
    X --> A
```

### 19.1. Pre-Release Conclusion

Relying on test environments, artifact provenance, reviews, and pre-deploy verifiable evidence, this conclusion supports **authorizing the next stage**, without asserting production runtime is comprehensively proven.

### 19.2. Canary / Restricted Rollout Conclusion

After deploying to a bounded cohort:

- Verify **runtime artifact digest and effective configuration**.
- Run negative authn/authz probes using appropriate test actors/resources.
- Verify source health and end-to-end audit events.
- Check guardrails for isolation, errors, unusual access, and key operations.
- Confirm feature flag/tenant/account restrictions remain enforced.
- Record routes and identity classes receiving zero traffic/tests in the cohort.

**Zero canary alerts does not prove safety**, especially when alerting is broken or sensitive paths saw no traffic.

### 19.3. Post-Release Conclusion

Post-release verification ties back to the pre-deploy decision: which assumptions held or failed? Did scope widen? Are there runtime drifts, incident signals, or data gaps? If so, update claims and risks.

A pre-release `GO` can flip to `REASSESS_REQUIRED` upon spotting widened production IAM permissions, even if code never changed.

## 20. Rollback, Roll-Forward, and Containment in Decisions

Every release needs a plan to **control fallout when a security guardrail fails**. Yet rollback is not automatically safe.

| Option | Appropriate When | Risks to Inspect |
|---|---|---|
| **Pause rollout** | Canary shows anomalies not yet widespread | Traffic routing and mixed-version state |
| **Feature disable** | Bug is isolated to new feature | Do async workers, queues, caches, signed URLs truly stop? |
| **Rollback application** | Old build is compatible with data, schemas, keys, and IAM | Reintroduces old bugs, loses data, or breaks formats? |
| **Roll-forward hotfix** | Rollback incompatible yet narrow fix is testable | Rushed testing, provenance, migration, blast radius |
| **Revoke credentials** | Exposed tokens/keys or excessive privileges | Service availability, rotation, and recovery |
| **Isolate/contain** | Active data exposure or exploitation risk | Customer impact, investigation, and recovery capability |
| **Restore/recover** | Integrity/availability lost | RTO/RPO, decryption keys, data, forensic evidence |

### 20.1. Recovery Readiness Is Release Evidence

A **rollback plan written in a ticket** is design evidence. Believing rollback is feasible requires assessing schema, version, storage format, feature flag, data migration, and key compatibility alongside suitable rehearsals/verification.

For irreversible database migrations, never list “rollback image” in conclusions as a proven guardrail. Design **roll-forward, dual-write, compatibility windows, or feature isolation** before deployment.

### 20.2. Pausing Is Not Remediation

Disabling an endpoint after catching an unauthorized export may be **effective containment**. The authorization finding still requires root-cause remediation and retesting; accessed data may need separate investigation. Keep containment, remediation, and verification distinct in decision history.

## 21. Emergency Releases

An emergency hotfix may need rapid deployment to halt an ongoing incident before all routine tests finish. This demands a **separate controlled decision pathway**, not dropping all gates.

### 21.1. Minimal Record for an Emergency Conclusion

- Incident/finding ID and risk of delaying deployment.
- Mandatory security invariants requiring immediate checks.
- Scope/expiry of emergency authorization.
- Artifact/build/provenance and which tests did/did not run.
- Risk owner and release authority per hierarchy.
- Containment measures, canary, on-call, and monitoring sources.
- Stop conditions and rollback/roll-forward readiness.
- Deadlines for deferred tests, retrospective review, and owners.
- Applicable legal/contractual obligations to address, if relevant.

If a test did not run, log `NOT_RUN` and record `EMERGENCY_AUTHORIZED_WITH_GAPS` per organizational taxonomy—**never flip it to PASS**. Not every failure type or obligation is waivable even in emergencies.

### 21.2. Prioritizing Stopping Real Harm

During an active data-exfiltration exploit, containment may need immediate execution under incident response authority. Never stall urgent defense awaiting routine release forms when delay worsens harm; concurrently preserve an audit trail of the emergency decision and review it afterward.

## 22. End-to-End Example: Release Conclusion for a SaaS Invoicing Platform

### 22.1. Context and Objectives

Suppose release `REL-INVOICE-B18` includes:

- `invoice-api` updating authorization middleware.
- `export-worker` generating export files and signed URLs on object storage.
- Database migration altering invoice lookup keys.
- Cloud IAM widening worker permissions to read a new prefix.
- Detection rules updated for export events.

Deployment target is **production region A**, starting with canary and expanding to all tenants if criteria pass. Priority requirements: **tenant isolation, least privilege, logging, data integrity, and recoverability**.

### 22.2. Evidence Received by the Reviewer

| Group | Hypothetical Evidence | Assessment |
|---|---|---|
| Build provenance | CI digest `b-18` matches canary manifest | Supports artifact identity |
| SAST/SCA | PASS on defined rules; one Medium finding has plan | Helpful, yet does not prove runtime authz |
| Authz unit tests | 120 test cases PASS | Insufficient if export route is missing from matrix |
| Negative cross-tenant API | Existing routes PASS | Supports checked routes |
| Negative export download | Tenant A uses signed URL to fetch tenant B file | **Verified failure** in test scenario if data/test valid |
| Worker IAM | `storage.read.*` role exceeds approved scope | Needs effective-permission review and remediation |
| Logging | `export-worker` collector drops events for 30 minutes | **Assurance/detection gap** |
| Restore | Tested before KMS migration; untested on new key | Stale for post-change recovery claim |
| Rollback | `b-17` cannot read object key format written by new worker | Rollback safety unproven |
| Exception | Business owner proposes 14-day extension; unapproved | Grants no gate bypass authority |

### 22.3. Claim and Subclaim Model

```mermaid
flowchart TD
    G["G0: Is release b-18 eligible to expand in production?"] --> S["Strategy: decompose by risk & control claims"]
    S --> G1["G1: Tenant authorization and export isolation"]
    S --> G2["G2: Worker IAM least privilege"]
    S --> G3["G3: Logging and detection coverage"]
    S --> G4["G4: Artifact identity and release governance"]
    S --> G5["G5: Recovery/rollback readiness"]
    G1 --> E1["E1: negative export test FAIL"]
    G2 --> E2["E2: role scope UNDER_REVIEW"]
    G3 --> E3["E3: collector gap UNKNOWN"]
    G4 --> E4["E4: digest match PASS"]
    G5 --> E5["E5: rollback PENDING"]
    E1 --> N["Release conclusion: NO_GO for expansion"]
    N --> R["Contain, fix, retest, reassess"]
```

Supporting subclaim `G4` does not cancel `G1`'s failure. Depending on severity, the team may need to **pause the canary, disable export, preserve evidence, and investigate impact**, beyond merely halting expansion.

### 22.4. Decision Evaluation Table

| Claim / Criterion | Status | Consequence |
|---|---|---|
| Tenant confidentiality on export | `FAIL` | Block expansion; evaluate incident/containment per policy |
| Existing invoice read paths | `PASS_WITH_SCOPE` | Do not generalize to new export route |
| Worker least privilege | `UNDER_REVIEW` | Needs effective permissions and deny tests |
| Event audit/detection | `UNKNOWN_COVERAGE` | Restore telemetry and backfill where feasible |
| Build/deployment integrity | `PASS_WITH_SCOPE` | Supports artifact identity only |
| Recovery readiness | `NOT_VERIFIED` | Prepare safe plan beyond simple rollback |
| Exception authority | `NOT_APPROVED` | No valid risk decision exists |
| **Conclusion** | **`NO_GO` for full production rollout** | Contain, remediate, and re-evaluate |

### 22.5. Complete Written Conclusion

> **Subject:** release `REL-INVOICE-B18`, production deployment region A, proposed expansion of `invoice-export-v2` to all tenants.
>
> **Timestamp:** per linked assessment record and review evidence sources.
>
> **Verified:** canary artifact matches the tested build digest; negative tests on legacy APIs in inventory PASSED within test scope.
>
> **Failed:** a negative test on the export path returned data outside the actor's tenant under verified test conditions. This refutes the export feature's tenant-isolation claim.
>
> **Insufficient evidence:** worker effective IAM permissions, logging coverage during the collector outage, and recovery capability after key/data-format changes.
>
> **Decision:** `NO_GO` for expanding the production release. Do not cite passing test percentages for approval. Contain the affected feature, triage impact per incident process, fix authorization, restrict worker privileges, restore audit sources, verify recovery plans, and retest on the updated artifact. Re-evaluate only once complete evidence and proper approvals exist.

This is a **hypothetical educational example**, not real test output for any production system. Specific release/time/evidence IDs must come from authoritative sources in practice.

### 22.6. Conditions to Reconsider GO After Remediation

1. Root cause fixed on export path/worker per acceptance criteria.
2. Negative tests for actor/tenant/resource, signed URLs, caches, and async paths PASS on the exact build.
3. Worker IAM least privilege reconciled with verified deny cases.
4. Audit events arrive in storage, detection rules match, and health alerts operate; gaps disclosed.
5. Recovery/roll-forward plan matching new schema/keys verified.
6. Findings retested without deleting FAIL history.
7. Canary targets and post-deploy guardrails met with zero unassessed changes.
8. Release authority issues a fresh decision with timestamp, scope, and evidence.

**A passing staging retest never authorizes full production GO automatically.** Reconcile target-environment artifacts, effective configs, identities, and guardrails.

## 23. Writing Assurance Statements by Status

### 23.1. GO

> “As of T, release R on artifact digest D was evaluated for stage S in environment E under policy P. Mandatory checks and available evidence meet in-scope acceptance criteria with no unresolved policy blockers. Release is considered ready for stage S, subject to post-checks H and defined reassessment triggers.”

Avoid “zero vulnerabilities” unless a rigorous method truly supports such an extreme claim—which is rarely realistic.

### 23.2. HOLD

> “Evidence remains missing or unverified for requirements Q within scope S; basis is currently insufficient to determine release readiness. Additional tests/sources and re-evaluation are required; no approval exists for the next stage.”

Never write “control failed” when data is merely missing.

### 23.3. NO_GO

> “Test E verified that criterion C is unmet on artifact A in scope S; the issue is a blocker under policy P. The release is not permitted to advance to stage G. Owner O will execute containment/remediation and retest prior to reassessment.”

### 23.4. GO_WITH_CONDITIONS

> “Release is authorized within scope S and window T1–T2 under decision ID X; control gaps/limitations Y remain documented. Compensating measures M are verified by evidence E; stop conditions and monitoring H are mandatory. Decision is void outside S/T2 or after unassessed material changes.”

A conditional GO document **must never erase recorded FAILs/UNKNOWNs**, nor state “requirements fully satisfied” while relying on exceptions.

### 23.5. Post-Release Revalidation

> “The pre-release conclusion as of T0 was re-checked at T1 against live running artifacts/configs. Results confirm conditions A and B within canary scope; detected drift C requires reopening the linked claim and pausing expansion pending fresh evidence.”

## 24. Evidence for Operational Readiness

A release passing CI yet failing to operate safely in production is a security assurance failure.

| Capability | Minimum Evidence to Consider |
|---|---|
| **Asset/target inventory** | Services/accounts/regions/tenant cohorts actually receiving the new build |
| **Runtime artifact check** | Digest, image signature/attestation if applicable, deployment events |
| **Identity/secrets** | Service accounts, permission scopes, key usage, rotation/revocation runbooks |
| **Logging & detection** | Synthetic events, source last-seen, schema validation, alert delivery |
| **On-call/incident response** | Escalation contacts, runbooks, containment permissions, communications |
| **Capacity/availability** | Health probes, error budget/SLO monitoring, dependency limits |
| **Backup/recovery** | Restore/rollback/roll-forward tests matching architecture and key state |
| **Data integrity** | Migration checks, reconciliation, idempotency, access control |
| **Change controls** | Feature-flag ownership, manual-override auditing, canary boundaries |
| **Risk governance** | Open finding ownership, exceptions, stop criteria, review calendar |

### 24.1. Never Equate Service Health with Security Health

HTTP 200 and normal CPU do not show whether cross-tenant tokens are denied. Require **security-specific probes** and monitoring source checks. A “zero-downtime” release can still degrade confidentiality or auditability.

### 24.2. When Monitoring Is a Decision Condition

If conditional GO requires audit logs to arrive and alert within N minutes, track **ingestion lag**, **source coverage**, **detection rules**, **last-seen**, and **on-call acknowledgment**. When a source stops, the decision may require reassessment/containment; never treat “no alerts seen” as satisfying the condition.

## 25. Metrics for Evaluating Release Conclusion Quality

Metrics must improve **decision quality**, rather than encouraging teams to trim tests to boost GO counts.

| Metric | Definition | Limitations |
|---|---|---|
| **Release readiness coverage** | Releases with complete required assessments / all in-scope releases | Must include emergency/manual releases if policy requires |
| **Required test completeness** | Mandatory tests with valid outcomes / total required tests | Never drop NOT_RUN/ERROR/UNKNOWN |
| **Security gate failure count** | Releases blocked by verified security failures | Higher counts may reflect stronger detection |
| **Evidence/source quality gaps** | Releases with unverified source health, provenance, or scope | Never infer 0 findings when scanners are offline |
| **Conditional GO count & age** | Active conditional decisions, age, and expiry | Exceptions are not remediation |
| **Expired exception count** | Expired decisions still allowing rollout/exposure | Governance red flag requiring action |
| **Post-release security regressions** | Findings appearing post-deploy linked to the change | Depends on monitoring capability and window |
| **Time to detect/contain** | From rollout or initial evidence to detection/containment | Needs consistent timestamps and methodology |
| **Retest/closure lead time** | From fix deployed to verified closure | Ticket DONE alone is insufficient |
| **Decision reversals** | GO converted to HOLD/rollback upon new evidence | Needs root-cause analysis, not mere penalty counts |
| **Traceability completeness** | Conclusions linking risk → test → evidence → decision → deployment | Links alone do not prove evidence content is sound |
| **Production verification coverage** | Stages/cohorts with verified runtime controls / total target cohorts | Separate canary from full production |

### 25.1. Dashboards Must Surface Risk, Not Just Progress

A release with 99% passing tests yet one verified critical cross-tenant leak must display a prominent blocking state. A release with 100% passing tests where the scanner missed one production region must also display **coverage unknown**.

Leadership needs to know: which releases are blocked, why, blast radius, remediation plans, and who must approve. Engineering needs: specific test/finding/evidence IDs, owners, deadlines, and retest criteria.

## 26. Reverse Auditing a Release Conclusion

An independent reviewer should pick any GO or NO_GO conclusion and reconstruct it without relying on the report author's word.

**Expected traceability chain:**

```text
Security objective / Risk scenario
  → Requirement + policy version
  → Release/change ID + target environment/scope
  → Affected control / security invariant
  → Test plan + required test population
  → Test execution + artifact/build digest + runtime evidence
  → Findings / exceptions / residual risk
  → Review and release authority
  → Readiness decision + reason codes + as-of
  → Deployment outcome + post-release verification
  → Follow-up finding / remediation / re-assessment
```

If any link is missing, assess whether the claim loses sufficient support.

### 26.1. Particularly Dangerous Traceability Failures

- Test result omits build digest while production deployed another version.
- Exception approval lacks scope/expiry or valid approver authority.
- Release GO relies only on a checklist, untraceable to raw evidence/provenance.
- Findings marked `closed` on PR merge without runtime verification.
- Approved test exclusions omitted from decisions; dashboard shows only PASS.
- No point-in-time snapshot saved, causing historical figures to shift as tickets update.
- Artifact tag repointed; scan report still names the tag despite mismatched digest.
- Rollback plan exists without schema/data compatibility backing.
- Auditors cannot inspect raw evidence in an appropriately authorized channel, making verification impossible.

### 26.2. Protecting Evidence and Privacy

Release evidence can expose sensitive configurations, account names, policies, endpoints, vulnerabilities, and test data. Enforce **data minimization**, RBAC, redaction, and versioned/audited/retained storage. Never embed secrets or tokens in tickets or public release notes.

Hashes/digests verify integrity; they **do not verify security logic** or replace source quality reviews.

## 27. Testing Matrix for Decision Engines and Release Workflows

Test not only security controls, but also whether the **conclusion engine** handles missing data, wrong scope, and invalid approvals properly.

| Test ID | Scenario | Expected |
|---|---|---|
| **RC-01** | Required tests complete, right artifact/scope, zero blockers | Can return `GO` per policy and authority |
| **RC-02** | Mandatory test not executed | `HOLD`, never auto-PASS |
| **RC-03** | Negative cross-tenant authz test FAILS | `NO_GO` per hard stop; triage/contain |
| **RC-04** | 99 tests PASS, one hard-stop test FAILS | Must not average into GO |
| **RC-05** | Test errors due to runner losing permissions | `UNKNOWN/ERROR`; inspect pipeline |
| **RC-06** | Staging PASS, production runs different build digest | Reject evidence mismatch |
| **RC-07** | API inventory omits new export route | Coverage gap; add tests |
| **RC-08** | New production cloud account omitted from scan population | Hold / bound claim; do not claim full production |
| **RC-09** | Audit source stops sending for 30 minutes | Never treat “zero alerts” as PASS |
| **RC-10** | Vulnerability scanner rule pack updates and findings rise | Distinguish method delta from regression |
| **RC-11** | Finding fixed via PR, not yet deployed/retested | Not verified closed |
| **RC-12** | Valid risk acceptance, yet outside tenant cohort | Does not apply to new cohort |
| **RC-13** | Expired exception still submitted to gate | Block and re-evaluate |
| **RC-14** | Release approver violates authority matrix | Block deployment; audit trail |
| **RC-15** | Compensating control merely proposed | Do not treat residual risk reduction as verified |
| **RC-16** | Conditional GO has stop conditions without monitoring owner | Invalid conditions; keep HOLD |
| **RC-17** | Canary has right artifact while log collector suffers outage | Halt expansion; assess contingency |
| **RC-18** | Image rollback to old version breaks schema compatibility | Do not mark rollback ready |
| **RC-19** | Security regression emerges post-GO | Reassess/invalidate decision per trigger |
| **RC-20** | Urgent hotfix has properly authorized waiver | Store `EMERGENCY_WITH_GAPS`; never fake PASS |
| **RC-21** | Hotfix lacks mandatory approval | Governance gate FAIL |
| **RC-22** | Old signed URLs still work after feature disabled | Containment test FAIL; do not declare safe |
| **RC-23** | KMS policy changes; restore test predates new key | Stale recovery evidence; retest needed |
| **RC-24** | Replayed detection rule PASSes while live events fail to arrive | End-to-end source gap |
| **RC-25** | Finding reopened after failed retest | Preserve history; never arbitrarily reset aging |
| **RC-26** | Evidence updated post-decision without versioning | Traceability violation; forensic/review needed |
| **RC-27** | Out-of-CI manual IAM edit post-pre-release review | Invalidate affected claim and re-review |
| **RC-28** | Reviewer logs NO_GO while risk owner proposes GO | Preserve both; verify policy/authority |
| **RC-29** | Feature flag expands to an unassessed region | Scope violation and reassessment |
| **RC-30** | SaaS vendor audit report excludes new integration | Unusable for new release claim |
| **RC-31** | Weeks-old `GO` reused for another build | Never reuse decisions across periods/subjects |
| **RC-32** | Post-release tests PASS while unresolved Critical finding remains | Check blocker; never auto-close finding |
| **RC-33** | CI script fails yet pipeline exits 0 | Security gate not confirmed PASS |
| **RC-34** | Audit samples a GO release to reconstruct | Complete policy, artifacts, tests, approvals, runtime checks |
| **RC-35** | Compensating measure fails mid-conditional window | Revoke/reassess decision; contain per plan |
| **RC-36** | Rollout halted midway with partial cohort deployed | Report per actual cohort; never aggregate whole system |

### 27.1. Testing Criteria for Conclusions

A quality decision-engine test preserves:

- Input release manifest, policy version, evidence snapshot.
- Expected decision and reason codes.
- Actual decision, runner, evaluator version, and timestamp.
- Proof of scope, authority, and stop conditions.
- Skipped tests, missing data, offline sources, and sensitive cases.
- Audit logs of decision changes, approvals, and revalidation.

Testing only “HOLD when test FAILs” while skipping **missing tests, wrong digests, or out-of-scope exceptions** leaves the decision engine vulnerable to authorizing policy-violating releases.

## 28. Common Pitfalls

| Pitfall | Consequence | Right Practice |
|---|---|---|
| Concluding “green pipeline = safe release” | Misses authorization/runtime flaws | Bind gates to security claims and evidence |
| Counting PASS tests instead of requirement coverage | Unmapped new routes or missing sources ignored | Required test matrix and population |
| Using staging evidence for all of production | IAM, secrets, feature flags, and network differ | Match artifacts/configs and run post-deploy checks |
| Substituting one SAST scan for regression tests | Misses cross-tenant logic and API bypasses | Negative tests and effective configs |
| Treating untriaged findings as false positives | Can overlook real risk | Justified triage with owners |
| Treating zero findings as zero risk | Scanners may have lost sources | Source health and completeness |
| Using exceptions to convert FAIL into PASS | Masks violations and residual risk | Separate tests/controls from risk decisions |
| Conditional GO lacking expiry or stop rules | Uncontrolled lingering exceptions | Bounded scope, expiry, monitoring |
| Recording “Approved” without authority | Unclear who is accountable | Approval matrices and audits |
| Closing findings upon code merge | Flaws may persist in production | Deployed artifact + retest |
| Ignoring signed URLs/caches/async flows | Vulnerabilities persist via side paths | Attack-path testing |
| Leaving rollback untested | Rollback can reintroduce bugs or corrupt data | Rehearsals / compatibility analysis |
| Skipping post-deploy runtime checks | Cloud drift and wrong digests go unseen | Post-release verification |
| Overwriting old evidence on retests | Loses history and decision rationale | Versioned immutable evidence |
| Unmanaged emergency paths | Gates disabled without accountability | Time-bound authorized workflows |
| Approving full production from a small canary | Over-generalizes scope | Stage-specific readiness decisions |
| Treating recent uploads as fresh observations | Misjudges evidence freshness | Observation/period timestamps + change triggers |
| Ignoring vendor/data dependency shifts | Old assurance case becomes invalid | Third-party scope/change reviews |
| Treating “0 blocked releases” as an achievement | May reflect weak or disabled gates | Track post-release regressions/coverage |
| Concluding “no vulnerabilities” post-testing | Claims exceed finite test methods | Bounded statements noting uncertainty |

## 29. Hands-On Exercise: Concluding a Payment and Invoicing Release

You are the security assurance reviewer for a multi-tenant SaaS system comprising `payment-api`, `invoice-api`, `export-worker`, CI/CD, IdP, KMS, object storage, SIEM, and a report-processing vendor. Release `REL-2026-010` plans to update authorization middleware, add an export API, rotate KMS keys, upgrade the database, and enable the feature across all production.

Hypothetical initial facts:

1. The release manifest lists three images, a migration, and an IAM policy update; an auxiliary report-export worker lacks a digest in the manifest.
2. SAST/SCA/IaC scans PASS for executed suites, yet cross-tenant bulk export security tests are `NOT_RUN`.
3. A real check confirms a tenant A token can fetch tenant B's file via an old cached signed URL.
4. The export-worker's cloud IAM role grants read access to more prefixes than the approved design.
5. Logging rules changed schema; SIEM missed export events for 45 minutes with no proof of source recovery yet.
6. Restore tests passed last month, yet predated key rotation and the database migration.
7. The release manager plans an image rollback, yet the post-migration schema is incompatible with the old worker.
8. The business owner proposes a 48-hour conditional GO for 100% of customers. The risk owner has not assessed residual risk and the exception is unapproved.
9. Canary ran only in one region with low traffic, lacking privileged/support identity requests.
10. Post-testing, a manual edit widened network rules in another production account without review.

### Tasks

1. Write **security objectives and the top-level release claim** for production scope, separating conditions per region/cohort.
2. Compile the release manifest and identify missing artifacts/dependencies.
3. Classify each fact: `VERIFIED_FAILURE`, `EVIDENCE_GAP`, `STALE_EVIDENCE`, `RUNTIME_DRIFT`, `OPERATIONAL_GAP`, or `APPROVAL_GAP`.
4. Design a required test matrix covering authorization, signed URLs, worker IAM, KMS/restore, audit logging, migration, and networking.
5. Explain why SAST PASS and unit tests cannot outweigh verified cross-tenant exposure.
6. Produce release gate decisions with `GO/HOLD/NO_GO` per stage without converting `NOT_RUN` into PASS.
7. Evaluate the proposed conditional GO: scope, risk owner, hard stops, mitigations, duration, and monitoring. Are any items **ineligible** for exceptions?
8. Propose immediate containment for the signed URL and assess impact without prematurely declaring a confirmed data breach.
9. Build a rollback/roll-forward plan considering compatibility across images, schemas, KMS, and object key formats.
10. Write a release conclusion record containing evidence IDs, build digests, policy version, findings, risk decision, approval, as-of, and reason codes.
11. Draft a **NO_GO assurance statement** detailing what was proven, counter-evidence, unknowns, and reassessment criteria.
12. Post-fix and retest, specify mandatory evidence to consider GO for canary and then full rollout.
13. Design post-release security probes/metrics and stop conditions if audit source loss persists.
14. Write eight test cases for the decision engine covering hard-stop FAIL, missing source, wrong digest, expired exception, wrong authority, rollback incompatibility, post-release drift, and reassessment.
15. Explain who signs off readiness, who holds authority to accept risk, who approves release, and who owns incident/containment.

### Guided Approach

- A signed URL exposing tenant B's data to tenant A is **decisive counter-evidence** against the tenant-isolation claim once the test is verified.
- `NOT_RUN`, missing worker digest, logging gap, stale restore evidence, rollback incompatibility, and manual drift are blockers/unknowns requiring resolution per policy.
- A business owner's proposal is not a valid acceptance; `GO_WITH_CONDITIONS` is inappropriate when a hard stop forbids exceptions.
- A low-traffic canary passing in one region does not prove all identity classes and production regions pass.
- Post-remediation requires **retesting and production runtime verification**, never merely merging a PR.

**Completion criterion:** an independent reviewer can trace **risk → security requirement → release manifest/scope → control/test → evidence → finding/exception → gate decision → deployment → post-release verification → remediation** while stating all conclusion limitations clearly.

## 30. Key Takeaways

**A release conclusion is an evidence-backed, scoped, point-in-time, and properly authorized assurance decision—not a checkmark for a green pipeline.** To hold value, it must identify the exact release artifact and environment, assess change risk, verify security invariants and required tests, validate provenance/freshness/coverage, separate findings from risk acceptance, keep `UNKNOWN` distinct from PASS, and verify substantive rollback/monitoring readiness. `GO` authorizes progression only to the stated scope/stage; post-deployment requires ongoing runtime verification and reassessment whenever controls, sources, or contexts change. In **SECURITY_SECURITY_ASSURANCE**, the chain **risk → requirements → controls → evidence → release conclusion → monitoring → remediation** builds a continuous security assurance program across development and operations.
