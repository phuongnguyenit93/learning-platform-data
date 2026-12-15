# Confidence Assessment of an Assurance Case: How Trustworthy Is a Security Conclusion?

**Confidence assessment** in an **assurance case** is the activity of determining how well-founded its **claims** are, the quality of its **argument**, the strength of its **evidence**, and which uncertainties or counterevidence (*defeaters*) might weaken the conclusion. The central question is not "how many PASS reports exist?" but **"what decisions can we safely base on this argument, within what scope, and why?"**

In the **Assurance case** chapter of the **SECURITY_SECURITY_ASSURANCE** module, confidence assessment connects security objectives with risk analysis, security requirements, design and operational controls, testing, audits, finding remediation, and governance decisions. Asserting that a security goal is met is credible only when the chain from requirements to evidence is inspectable and limitations are disclosed honestly.

For example, an API claims tenant A users cannot read tenant B data. A test suite reporting 100% PASS cannot justify high confidence if it tested only 20 of 48 endpoints, ran against an old build, skipped asynchronous exports, or omitted privileged roles. **Scope and reasoning quality matter just as much as test outcomes.**

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **assurance case confidence**, **claim satisfaction**, **residual risk**, and **risk acceptance decisions**.
2. Evaluate every layer of **Claim–Argument–Evidence (CAE)**, including context, criteria, premises, and links.
3. Inspect evidence for relevance, completeness, reliability, independence, integrity, timeliness, and reproducibility.
4. Detect gaps in reasoning, sampling, asset populations, assumptions, dependencies, and counterevidence (*defeaters*).
5. Construct qualitative confidence scales with explicit criteria and limits; avoid equating test PASS rates with system security probabilities.
6. Produce assessment reports with traceability, accountable owners, reviewers, and re-evaluation triggers.
7. Apply the methodology across API security, IAM, logging, and disaster recovery examples.

---

## 2. Before Scoring Confidence, Know What You Are Trusting

A structured assurance case supports **a specific decision**. Therefore, you cannot score "confidence in the entire system" before defining the security objective, subject, and boundaries.

Consider a scoped claim:

> **G0:** For the 48 customer-record endpoints of release R in production, every inventoried access path authenticates and enforces tenant/resource-level authorization before returning data, per permission matrix version S and defined roles.

This scope still excludes DBA direct database access, analytics platforms outside the API, and endpoints added after release R. Those elements must be audited separately or logged as out-of-scope with dedicated risk evaluations.

Separate four concepts:

| Concept | Question | Example |
|---|---|---|
| **Claim satisfaction** | Does evidence support the claim within scope? | Do all defined API paths enforce authorization? |
| **Confidence in assessment** | How solid are grounds to trust the assessment conclusion? | Were inventory, test versions, logs, and independent sources verified? |
| **Residual risk** | Which risks remain after controls? | Session hijacking, broad support roles, third-party dependencies |
| **Acceptance decision** | Who holds authority to accept operating with residual risk? | Business owner and security authority grant conditional approval |

**High confidence does not automatically mean high security.** Assessors can be highly confident a claim is **false** after reproducing a production cross-tenant leak. Conversely, zero findings does not automatically prove sufficient evidence to confirm a claim.

Nor should a signed **risk acceptance** pass as evidence that a control meets requirements: approving risk is a governance choice, whereas claim status must reflect technical evidence and scope.

## 3. CAE Model and Three Quality Layers

**Claim–Argument–Evidence (CAE)** underpins many assurance cases. In **Goal Structuring Notation (GSN)**, Goal, Strategy, Context, Assumption, Justification, and Solution nodes visually express those components. Notation is merely the medium; real value lies in logic and evidence.

### 3.1. Claim Quality

A strong claim must:

- Identify the system, security property, and purpose.
- Specify environment, release, point in time, or period.
- State covered assets, routes, roles, data flows, or processes.
- Define evaluation and acceptance criteria.
- State assumptions and explicit exclusions.
- Be falsifiable by counterexamples if reality diverges.

| Weak claim | Flaw | Reframed claim |
|---|---|---|
| "System is 100% secure" | Lacks criteria or bounds | "API paths in scope X enforce authz policy Y in release R" |
| "Data is encrypted" | Unclear state/data types | "Production database D and backups B encrypt at rest using managed key K" |
| "Zero critical bugs remain" | Unclear detection method and period | "Critical findings in check set F were fixed and retested per criteria C by date T" |
| "DR recovers in 4 hours" | Missing T0, T1, and service level | "Checkout reaches approved business recovery state ≤ 240 min under scenario S" |

A handy sanity check: **Can you imagine evidence that would falsify the claim?** If not, the claim may be a slogan or overly vague.

### 3.2. Argument Quality

Arguments must show why subclaims are **necessary** and why the set is **sufficient** to uphold the parent claim within selected scope. For example, G0 on tenant isolation requires:

- **G1:** Role matrices, privileges, and tenant ownership are approved.
- **G2:** Inventoried paths enforce server-side object/tenant authorization.
- **G3:** Valid, invalid, cross-tenant, and privileged-role scenarios are tested.
- **G4:** Privileges, configs, logging, and monitoring operated per policy during the period.
- **G5:** Dependencies, exceptions, out-of-scope paths, and residual risks were evaluated.

If G2 fails on a critical endpoint, stellar evidence on G1, G3, and G4 cannot justify passing G0 when the argument mandates **all conditions hold jointly**.

### 3.3. Evidence Quality

Evidence must support **the exact proposition** and remain verifiable:

| Evidence | Can prove | Cannot prove alone |
|---|---|---|
| Design review, threat model | Design and modeled threats were examined in scope | Controls operate in production |
| IAM policy export | Permission config at capture time | All real sessions across period complied |
| Integration security tests | Correct behavior on tested cases, build, and environment | Absence of untested attack paths |
| Penetration test | Specific outcomes for tested attack scenarios | Immunity against every attack |
| Logs and access reviews | Events and workflows within collection scope | Absence from logs proves events never happened |
| Audit reports and retests | Controls/findings assessed under stated criteria and period | Whole system complies beyond audit bounds |
| Signed risk acceptance | Competent authority made a decision | Technical vulnerability was remediated |

Even an evidence record stamped PASS requires checking raw data, methods, timestamps, and conditions.

## 4. End-to-End Confidence Assessment Workflow

~~~mermaid
flowchart TD
    A["Define claim and decision purpose"] --> B["Lock scope, criteria, context, and assumptions"]
    B --> C["Review argument / GSN structure"]
    C --> D["Verify evidence, coverage, and provenance"]
    D --> E["Seek defeaters, contradictions, and gaps"]
    E --> F["Evaluate each subclaim"]
    F --> G{"Sufficient evidence and no critical blockers?"}
    G -- "No" --> H["NOT DEMONSTRATED / CONTRADICTED"]
    G -- "Yes" --> I["SUPPORTED with confidence rationale"]
    H --> J["Actions, retest, and reassessment"]
    I --> K["Independent review and risk decision"]
    K --> J
    J --> A
~~~

**Step 1 — Lock decision purpose.** Does the case inform go-live, risk review, audit closure, DR readiness, or change approval? Who relies on it?

**Step 2 — Lock scope.** State versions, environments, timeframes, user roles, assets, dependencies, data boundaries, and exclusions. Anchor approved threat models and security requirements in context.

**Step 3 — Review argument.** Check AND/OR links, premises, decomposition, claim–evidence links, and potentially missed attack paths or dependencies.

**Step 4 — Verify evidence.** Inspect source artifacts; confirm sources, collection methods, versions, populations, filters, outcomes, and verifiers.

**Step 5 — Actively hunt counterevidence.** Inspect failing tests, audit findings, incidents, security exceptions, log gaps, conflicting data, or pre-change artifacts.

**Step 6 — Evaluate subclaims.** Document what is supported, unproven, contradicted, or out of scope. Never average passing branches to paper over a critical failing branch.

**Step 7 — State confidence conclusion.** Explain conclusion strength, limitations, sensitive assumptions, verification depth, and required actions.

**Step 8 — Independent review and ongoing maintenance.** Competent reviewers challenge the case, decision-makers address risk, and changes or new findings trigger reassessment.

## 5. Verify Coverage Before Trusting Results

Coverage metrics mean nothing unless the **population** is verified. For "all production admin accounts enforce MFA," population must span all high-privilege accounts, inherited rights, emergency accounts, and relevant cloud accounts—not just exports from one admin table.

A **scope/coverage matrix** helps:

| Dimension | Question | Reconciliation source |
|---|---|---|
| Asset | Are all components processing or exposing data identified? | Asset inventory, IaC, runtime inventory |
| Route/flow | Are HTTP, async exports, downloads, webhooks, caches, and legacy versions covered? | Routers, gateways, OpenAPI, tracing |
| Identity | Are end-users, support, admins, machines, and break-glass covered? | IdP/IAM, role graphs, approvals |
| Environment | Do staging policies and trust boundaries match production? | Config diffs, deployment manifests |
| Time | Does evidence match target release/period? | Audit trails, config history, release records |
| Threat | Are high-impact attack paths and assets reflected? | Threat model, attack trees, incidents |
| Dependency | Are IdP, KMS, backups, vendors, and control planes included? | Architecture, vendor assurance |

For example, tests covering 47/48 inventoried endpoints give **97.9% endpoint coverage against that inventory**. They do not prove 97.9% security, nor certify all 48 endpoints are protected—the single untested endpoint might be an export route carrying maximum impact.

### 5.1. Sampling and Inference Bounds

If an audit samples 25 out of 120 accounts and finds 3 exceptions, you have proof of 3 cases within 25 samples. You cannot automatically assert a 12% defect rate across all 120 accounts unless sampling design permits statistical inference.

Risk-based sampling surfaces high-impact flaws yet may lack representativeness; probability sampling supports estimates under defined statistical assumptions. **Confidence intervals for exception rates** differ completely from **the probability a system cannot be breached**.

Even testing 100% of items in a table requires checking if the table itself is **complete**. Verifying population completeness is frequently its own subclaim requiring separate evidence.

## 6. Logical Fallacies That Weaken Arguments

| Issue | Example | Remedy |
|---|---|---|
| Missing premise | MFA exists, so unauthorized access is impossible | Check authz, sessions, roles, exceptions, data paths |
| Circular reasoning | Control works because audit passed; audit passed because team said it works | Apply criteria and independent evidence |
| Wrong evidence | TLS scan cited to prove authorization | Bind each evidence item to its target security property |
| Dropped AND branch | One of three flows secured yet G0 passes | Explicitly enforce all mandatory branches |
| Under-scoped argument | Only user flow tested while claim covers admins | State tested paths and expand |
| Appeal to authority | "Vendor says compliant" | Inspect reports, scope, period, exceptions, shared responsibilities |
| Duplicate source | Three dashboards query one incomplete log | Note correlation; seek independent corroboration |
| Ignored counterevidence | Bypass endpoint persists yet case reads SUPPORTED | Mark claim challenged and retest post-fix |
| Stale evidence | Release R-1 tests cited for release R | Check changes and re-run |

A strong diagnostic is assuming **every stated evidence item is true** and asking whether the claim could still fail via another path. If a major counterexample appears, the argument likely misses a premise.

For data confidentiality claims, proving TLS and encryption at rest never suffices if a valid endpoint can be abused to export another tenant's data. Evaluate end-to-end attack paths, not isolated component compliance.

## 7. Evaluating Evidence Quality

Use an attribute table recording **met/unmet/insufficient info** with rationale rather than merely tallying artifacts.

| Attribute | Question | Verification method |
|---|---|---|
| **Relevance** | Does evidence support the exact claim or subclaim? | Map each test/control to criteria |
| **Sufficiency** | Are volume and scope commensurate with risk? | Compare population, time window, scenario coverage |
| **Reliability** | Is the source trustworthy and tamper-resistant? | Source system, write permissions, independent checks |
| **Accuracy** | Are queries, filters, labels, and timestamps right? | Query/replay, record-count checks, timezone normalization |
| **Integrity** | Altered or truncated post-collection? | Versioning, hashes, audit trails, proper custody |
| **Timeliness** | Reflects target release and assessment period? | Deploy logs, dates, config-change history |
| **Reproducibility** | Can others re-verify? | Test run IDs, inputs, expected/actual, raw logs |
| **Independence** | Shared faults or biased self-review? | Lineage checks, independent reviewers |
| **Consistency** | Any conflicting evidence? | Cross-check logs, scans, findings, incidents |

**Hashes** detect file modifications post-hashing—they do not prove source data was accurate or complete prior to hashing. **Screenshots** capture points in time, not continuous operation. **Empty logs** do not prove zero events unless right-source, right-period, zero-drop collection is verified.

### 7.1. Sample Evidence Record

~~~yaml
evidence_id: EV-AUTHZ-014
claim_id: G2
type: security-integration-test
artifact_ref: "restricted/evidence/authz-report-014"
collected_at_utc: "2026-09-30T08:15:00Z"
system: customer-records-api
release: R-2026-09
environment: production-like
scope:
  endpoint_inventory_ref: "restricted/inventory/routes-2026-09"
  endpoints_total: 48
  endpoints_tested: 47
  roles: [customer, support, tenant-admin]
  cases: [own-tenant, cross-tenant, missing-token, expired-token]
source:
  test_run_id: SEC-AUTHZ-014
  collector_role: security-test-engineer
known_gap:
  - async-export-not-tested
review:
  independent_reviewer: pending
  integrity_record_ref: "restricted/evidence/hash-manifest"
~~~

This is a **hypothetical** example, not real evidence. Such records enable traceability, yet assessors must still open test outcomes, inspect what "tested" meant, examine omitted endpoints, check real build versions, and review environment bounds.

## 8. Uncertainty, Assumptions, and Defeaters

**Uncertainty** covers unknowns or insufficient certainty. Not every uncertainty invalidates a claim, yet you must assess whether it alters the decision.

| Uncertainty source | Example | Handling |
|---|---|---|
| Scope | Inventory omits async export | Reconcile router/runtime, expand case |
| Threat model | Session theft omitted | Review attack scenarios and trust boundaries |
| Measurement | Log timezone skew, flaky timeouts | Sync clocks, normalize measurements |
| Implementation | Staging tests differ from prod policies | Config diffs, production-safe checks |
| Temporal | Evidence predates IdP/IAM edits | Impact analysis and retest |
| Supplier | Third party lacks matching audit scope | Vendor assurance, integration tests, risk management |
| Sampling | Sample omits high-privilege groups | Stratify, expand, or document limits |
| Adversarial | Adversaries shift tactics, new CVEs emerge | Threat intelligence, security testing, monitoring |

### 8.1. Assumptions Are Not Evidence

Assuming "IdP supplies valid tokens per approved config" requires an owner, rationale, and re-check triggers. If a claim seeks to prove all endpoints enforce authorization middleware, **you cannot assume that premise**. That is circular reasoning.

### 8.2. Three Useful Defeater Categories

- **Rebutting defeater:** direct evidence contradicting the claim. E.g., export endpoint returns cross-tenant data.
- **Undercutting defeater:** evidence may be true yet fails to support the conclusion as claimed. E.g., suite PASSES on build R-1 while claim asserts release R.
- **Undermining defeater:** source or premise itself is suspect. E.g., logs filtered out an account or inventory is incomplete.

| Type | Required action | Possible outcome |
|---|---|---|
| Rebutting | Fix control, retest, assess impact | Claim stays CONTRADICTED until fresh evidence or valid scope |
| Undercutting | Prove evidence–claim link or collect matching evidence | Until resolved: NOT DEMONSTRATED |
| Undermining | Fix source, verify population, run independent checks | Evidence untrustworthy until verified |

**Opening a ticket does not resolve a defeater.** A finding directly hitting a claim must stay reflected until fixed, retested, and properly assessed. Risk acceptance can enable conditional decisions without magically turning a broken claim true.

## 9. Evidence Independence and Correlation

Three distinct reports may flow from one pipeline and share one configuration flaw. Report count does not equal independent verification count.

~~~text
Authorization unit tests -----+
                               +--> same code, fixtures, and test oracle
CI coverage report ------------+

Runtime synthetic check -------> request through live API path
Cloud IAM audit log ------------> identity control plane
Independent review ------------> challenges threat model, routes, and tests
~~~

Diverse sources improve bug detection, yet still check shared points: do synthetic checks use special tokens unlike real users, do logs cover all accounts, and did reviewers inspect raw artifacts rather than reading dashboards?

**True independence reduces shared-cause failures.** Not every artifact needs a separate vendor, yet lineage, conflicts of interest, and write access to sources must be clear.

## 10. Confidence Tiers: Using Explained Qualitative Scales

No single confidence scale fits every assurance case automatically. Organizations can adopt qualitative scales suited to goals and risk. Example:

| Level | Meaning | Typical conditions |
|---|---|---|
| **High** | Argument and evidence strongly support scope with no unresolved major gaps | Clear claim, full decomposition, trusted sources, adequate coverage, independent review |
| **Moderate** | Supporting grounds exist alongside defined, managed limitations | Low-impact scenarios untested; monitored or scheduled for addition |
| **Low** | Missing key premises, coverage, or evidence | Screenshots only, lacks independent sources, or untested in production |
| **Undetermined** | Insufficient data to judge | Unknown population, missing criteria, or inaccessible sources |

**Keep claim status separate**:

- **SUPPORTED:** current evidence and argument uphold claim in scope.
- **NOT DEMONSTRATED:** insufficient evidence to conclude.
- **CONTRADICTED/CHALLENGED:** direct counterevidence or material doubt exists.
- **OUT OF SCOPE:** outside the evaluated assertion.

Two axes prevent confusion. Examples:

| Claim assessment | Confidence in assessment | Interpretation |
|---|---|---|
| SUPPORTED | High | Strong evidentiary base backs the claim in scope |
| SUPPORTED | Low | Positive reading rests on weak evidence; revisit |
| NOT DEMONSTRATED | High | Very certain current evidence is inadequate |
| CONTRADICTED | High | Credible, reproducible counterevidence exists |
| NOT DEMONSTRATED | Undetermined | Even sources or evaluation methods are unclear |

A bare `"confidence: HIGH"` field **is ambiguous** unless specifying trust in **claim truth** vs. trust in **assessment accuracy**.

### 10.1. Gate Criteria Before High-Confidence Positive Conclusions

Possible gates include:

1. Claim, criteria, scope, version, and period locked.
2. Zero circular premises or missing mandatory branches.
3. Evidence matches versions with traceable provenance.
4. High-risk asset/flow populations and coverage verified.
5. Claim-impacting counterevidence resolved or claim transparently adjusted.
6. Evidence reviewed, with dependencies and residual risks explained.

Missing **one critical gate** cannot be offset by piles of unrelated artifacts. This is an illustrative governance rule to calibrate against organizational assurance standards.

## 11. Quantitative Metrics: Avoid False Precision

A team might try averaging percentages:

~~~text
Security tests pass: 100%
SAST checks pass: 100%
Benchmark checks pass: 100%

Average = 100%
~~~

This **does not signify 100% probability the system is secure**. Each rate measures a different check set; all three might miss the same threat, test an old version, or share a false assumption. No credible probability model turns averaged PASS rates into claim truth probability.

Bayesian, reliability, or statistical models can help when variables, data, independence/dependence assumptions, priors, likelihoods, and sensitivity checks are clearly defined. In security, adaptive adversaries, sparse failure data, and missing telemetry mean **absolute confidence numbers require extreme caution**.

### 11.1. Sensitivity Analysis

More practical questions include:

- If one export endpoint is omitted, does the top claim still hold?
- If the IdP drops 7 days of logs, how does operating effectiveness change?
- If support roles hold broader rights than modeled, how far does the conclusion shift?
- If test results mismatch production builds, is the evidence still relevant?

Any assumption whose shift flips the conclusion should be flagged **material**, assigned an owner, and given a verification plan.

### 11.2. Avoiding Bad Statistical Inference

30/30 passing tests show 30 tested scenarios met criteria—not that every input or attack behavior is safe. Even confidence intervals on defect rates from a well-sampled population do not equal the probability of "zero vulnerabilities."

Whenever metrics inform decisions, state denominators, subject sets, timeframes, selection methods, PASS conditions, source data, and limits.

## 12. End-to-End Example: Confidence Assessment of a Multi-Tenant API

The scenario below is **hypothetical for study**, not a real system evaluation.

### 12.1. Context and Top-Level Claim

A SaaS platform exposes 48 customer-record endpoints with customer, support, and tenant-admin roles, backed by an API gateway, backend service, asynchronous exports, and an IdP.

**G0:** For production release R, all inventoried API paths enforce tenant/resource authorization before returning data, per requirement AUTHZ-01.

Mandatory branches:

| Claim | Content | Evidence |
|---|---|---|
| G1 | Roles/permissions defined and approved | Role matrix, policy version |
| G2 | Enforcement present on every in-scope path | Inventory, code/config reviews, runtime tests |
| G3 | Critical attack scenarios tested on right build | Authz tests, negative cases, pen test |
| G4 | Privileges, configs, logging operate per policy | IAM logs, change events, access reviews |
| G5 | Exceptions, dependencies, residual risks assessed | Threat model, risk register, decisions |

### 12.2. Evidence and Weaknesses

| Evidence | Observation | Meaning |
|---|---|---|
| E1 | Role matrix v3 approved | Supports G1 |
| E2 | Inventory lists 48 routes; tests ran 47 | G2/G3 lack full coverage |
| E3 | 47 routes PASS on build R-1 | Undercutting: mismatches release R |
| E4 | IAM logs cover only 23/30 days | G4 unproven across full period |
| E5 | Pen test reproduces cross-tenant read via export | Rebutting against G2 and G0 |
| E6 | Ticket shows "fix merged" for export | Does not prove deployment or retest |
| E7 | Risk exception exists for support role | Proves risk decision; not G0 fulfillment |

### 12.3. Initial Assessment

~~~text
G1: SUPPORTED per approved role matrix.
G2: CONTRADICTED by cross-tenant leak in export.
G3: NOT DEMONSTRATED for release R.
G4: NOT DEMONSTRATED for full period due to 7-day log gap.
G5: PENDING_REVIEW for support privileges and dependencies.

G0: CONTRADICTED within initial claim scope.
Positive assurance for G0: no grounds for High confidence.

Confidence that export endpoint is flawed:
  Can be High if tests reproduce in right environment with independent verification.

Decision: escalate to competent owner; open CAP and risk assessment.
~~~

Notice: confidence in **bug existence** can be high while confidence in **security claim G0** is very low. Never sum passing branches to override direct counterevidence.

### 12.4. Required Actions and Evidence

1. Fix tenant/object checks at both export job creation **and** result retrieval, including support/admin roles.
2. Reconcile routers, OpenAPI, gateways, and background jobs to verify complete route coverage.
3. Run security tests on deployed artifact R with target configs—unauthorized, missing token, cross-tenant, alternate roles.
4. Repair log ingestion, run end-to-end event tests, and document the unrecoverable 7-day gap.
5. Reconcile IAM roles against production reality; inspect exceptions and privileged paths.
6. Run independent retests, recording run IDs, evidence links, verifiers, timestamps, and per-claim outcomes.
7. Update claim statuses and confidence rationales; never auto-close when tickets hit "Done."

### 12.5. Interpreting Post-Fix Outcomes

Suppose the team delivers:

- Deployment evidence proving new build R contains the fix.
- 48/48 routes verified per validated inventory, covering async exports and special roles.
- Pen-test retest fails to reproduce cross-tenant access under described methods.
- Logging operates completely during a **new verification window** with source checks.
- Independent reviewer confirms tests, coverage, assumptions, and residual risks.

Corresponding technical branches can rise in status. Yet **complete logs in October never prove complete logs during September's missing 7 days**. If G4 still targets September, retain `NOT DEMONSTRATED` or cite trustworthy alternate history—never silently shift dates to force a PASS.

A sound conclusion:

> "In release R and the new verification window, inventoried API paths were tested across specified scenarios with no cross-tenant access reproduced; role policies, changes, and logging were verified per cited evidence. Conclusions are bounded to the described version, access paths, and test methods. The 7-day log gap from the prior period remains tracked as an un-reconstructible assurance limitation."

That informs decisions far better than "system is 100% secure."

## 13. Applying to IAM, Data Protection, DR, and Audits

### 13.1. Identity and Access Control

**Claim:** interactive production privileged accounts enforce MFA and require pre-grant approval.

Required evidence: multi-source population, enforcement configs across all login paths, approval tickets, IAM change logs, exception register, and normal/emergency provisioning tests. One user's MFA screenshot cannot cover every account or a whole quarter.

### 13.2. Data Protection

**Claim:** sensitive data in DB D and backups B is encrypted with managed keys within scope and period T.

Required evidence: data inventory, KMS/HSM policies, storage configs, key-usage logs, decrypt/restore tests, key-admin rights, change monitoring. DB encryption alone does not prove backups restore or keys remained unexposed.

### 13.3. Disaster Recovery

**Claim:** checkout meets 240-minute RTO and 15-minute RPO under primary-region loss with approved business and security conditions.

Required evidence: BIA, runbooks, dependency maps, T0/T1 timestamps, failover logs, data freshness, transaction tests, integrity, IAM/KMS/logging, and sign-off. A 90-minute DB restore supports only one technical slice; if end-to-end drills take 320 minutes, reflect that counterevidence directly.

### 13.4. Audits and Evidence

**Claim:** production privileges undergo quarterly review and unneeded access is revoked.

Required evidence: privilege population, review sheets, owner decisions, meeting minutes, revocation tickets, post-edit runtime state, operational checks. Review minutes alone do not prove revocations executed.

## 14. Confidence Assessment Report Template

Helpful reports for approvers should state:

| Field | Content |
|---|---|
| Case/Claim ID and version | Exact claim evaluated |
| Decision context | Who uses the assessment for which decision |
| Scope, period, assumptions | Boundaries, dependencies, conditions |
| Criteria/argument strategy | Requirements and decomposition logic |
| Evidence index | Source artifacts, origins, timestamps, methods |
| Defeaters & uncertainties | Counterevidence, coverage gaps, material assumptions |
| Claim assessment | SUPPORTED / NOT DEMONSTRATED / CONTRADICTED |
| Confidence in assessment | Qualitative rating and explanation |
| Residual risks | Risks, competent authorities, deadlines |
| Decision & conditions | Approve, defer, or conditional terms |
| Owner/reviewer | Maintainer and verifier |
| Review triggers | Changes forcing reassessment |

~~~yaml
confidence_assessment:
  case_id: AC-EXAMPLE-2026
  case_version: "2.0"
  claim_id: G0
  release: R
  environment: production
  assessed_at_utc: "2026-10-15T09:30:00Z"
  objective: "Tenant-level API authorization"
  criteria_ref: "restricted/requirements/AUTHZ-01"
  evidence:
    - id: E8
      role: deployment-proof
      result: VERIFIED
    - id: E9
      role: authorization-test
      result: VERIFIED
    - id: E11
      role: logging-operation
      result: PARTIAL
  subclaims:
    G1: SUPPORTED
    G2: SUPPORTED
    G3: SUPPORTED
    G4: NOT_DEMONSTRATED
    G5: PENDING_REVIEW
  overall_claim_status: NOT_DEMONSTRATED
  confidence_in_assessment: HIGH
  rationale: >
    Technical evidence supports the scoped implementation.
    Historical operation is not demonstrated for the full period.
  material_limitations:
    - historical-log-gap
    - support-role-review-pending
  open_defeaters:
    - finding_id: LOG-EXAMPLE-004
      disposition: tracked
  reviewer_role: INDEPENDENT_SECURITY_REVIEWER
  decision: "No unrestricted assurance endorsement"
  next_review_triggers:
    - IAM-policy-change
    - new-data-export-route
    - material-incident
~~~

Here, **HIGH** rates confidence in the **NOT DEMONSTRATED** judgment—not a high probability of security. All names, numbers, timestamps, and paths are study placeholders; link real evidence in practice.

## 15. Independent Challenge and Conditions to Raise Confidence

A reviewer should pick key branches and **try to refute** the argument:

1. Read the top claim; verify subject, version, scope, and acceptance criteria.
2. Check AND/OR strategy and ask which subclaims are missing against known threats.
3. Search for an attack path breaking the claim even if all current evidence is true.
4. Spot-check source artifacts, run IDs, queries, timestamps, and versions.
5. Verify population completeness from a second source.
6. Hunt for shared sources that could corrupt multiple dashboards/tests alike.
7. Check every finding, incident, and exception affecting the claim.
8. Inspect residual risks, approval authority, and condition expiry.
9. Check triggers invalidating evidence or assumptions.
10. Record findings, owners, actions, deadlines, and retest mandates.

Accepting a case does not demand proof against "every scenario on earth." Aim for **assurance commensurate with risk and decision stakes**, with accurately stated boundaries. Reviews must go beyond counting files or green tiles.

## 16. Confidence in SDLC and Continuous Operations

Confidence can drop **without editing a single word in the case** once production shifts.

Typical triggers:

- Added endpoints, user roles, sensitive data, cloud accounts, or vendors.
- Changes to IAM, IdP, KMS, networks, TLS, routing, or trust boundaries.
- New vulnerabilities, incidents, audit findings, failing tests, or log gaps.
- Capacity/load growth rendering prior DR drills unrepresentative.
- Evidence freshness expiry or shifted audit windows.
- Changes in security requirements, risk tolerance, or threat models.
- Tools, test suites, policy-as-code, or telemetry losing target coverage.

~~~text
Change / finding / incident
          ↓
Identify affected claims and evidence
          ↓
Assess impact on scope, premises, and defeaters
          ↓
Mark NEEDS_REVIEW / invalidated if needed
          ↓
Collect and verify fresh evidence
          ↓
Independent review and updated assessment
          ↓
Versioned decision + monitoring conditions
~~~

Release R-1 tests can be **completely valid for R-1** yet insufficient for release R. Traceability linking controls, configs, tests, evidence, and versions to claims pinpoints exactly what needs reassessment rather than blindly re-checking everything.

Track critical `NOT DEMONSTRATED` claims, open defeaters, overdue evidence rates, unassessed changes, and failed retests. These are **assurance program quality metrics**, not an overall system safety probability.

## 17. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| "100% tests PASS = 100% secure" | Creates false precision | Report scope, scenarios, versions, and limits |
| Claims lacking subject/period | Unverifiable | Lock assets, environment, release, and criteria |
| One green control turns G0 green | Skips mandatory branches | Check decomposition logic and dependencies |
| Using scans targeting the wrong property | Invalid argument | Map each evidence item to its property |
| Measuring coverage against incomplete inventory | Misses assets | Reconcile inventories independently |
| Counting dashboards on one log as independent | Misses shared-source errors | Check lineage and correlation |
| End-of-period screenshot replacing history | Fails to prove continuous operation | Add config history and event logs |
| Ignoring open findings because CAP exists | Counterevidence stays active | Keep challenged status until retest |
| Conflating risk accepted with compliant | Misreports control state | Separate governance decisions from claim assessments |
| Unrecorded scope shrinks post-FAIL | Artificial score polishing | Version, disclose limits, require approval |
| Trusting formula-less confidence scores | Hard to audit or challenge | Use criterion-backed scales, rationale, blocking gates |
| Skipping post-change reviews | Stale evidence | Trigger impact reviews, retests, updates |
| Self-assessing one's own evidence | Hard-to-spot bias | Risk-commensurate independent review |
| Treating missing evidence as confirmed breach | Over-infers past data | Separate NOT DEMONSTRATED from CONTRADICTED |

## 18. Practice Exercises

### Scenario A — Overbroad Claim

A project team reports: "System is secure because SAST is green, pen test had no criticals, and TLS is enabled."

1. Rewrite a claim specifying security property, release, environment, scope, and criteria.
2. State which properties each artifact actually supports and what remains unproven.
3. Decompose the claim into at least four branches with an evidence plan.
4. Name three defeaters that could break the claim even if all stated facts hold.
5. Propose a justified confidence level and steps to raise it.

### Scenario B — Coverage and Roles

An API has 60 routes; security tests ran 54 routes and all PASSED; an export endpoint and an overly broad support role went untested. Inventory also lacks verification of one cloud account.

1. What is the exact conclusion supported by 54/60 tests?
2. Why does 90% route coverage not equal 90% security?
3. Which extra evidence on population, flows, and roles is needed?
4. Distinguish an export bug (rebutting), wrong test build (undercutting), and incomplete inventory (undermining).
5. Does management accepting support-role risk turn "all cross-tenant access is blocked" into PASS?

### Scenario C — Post-Fix Evidence

A claim states "all production admin events reached SIEM in Q3." An audit found 9 days of logging missing in August. Post-fix, October has full logs and alert tests PASS.

1. How should the Q3 claim be rated?
2. Under what conditions can a new claim be written for October?
3. Distinguish evidence of a currently working control from prior-period evidence.
4. Draft an assessment record containing status, confidence rationale, open limitations, and reviewer.
5. Choose review triggers for adding new cloud accounts.

### Scenario D — Challenging Scoring

A team computes: unit tests 100% PASS, SAST 100% PASS, benchmarks 100% PASS; average = 100%, hence "100% confidence, all future releases are safe."

Critique this on probabilistic logic, source correlation, missing scope/threats, test representativeness, production operations, and re-evaluation conditions.

**Hint:** sound assessment separates **whether evidence exists**, **whether it is relevant and sufficient**, **whether the argument entails the claim**, and **which residual risks decision-makers accept**.

## 19. Key Takeaways

**Confidence assessment of an assurance case** methodically checks whether a claim is backed by **a structured argument and accurate, properly scoped, reliable, current evidence**, while handling material assumptions, gaps, and counterevidence transparently.

When reviewing a case, ask: **What does the claim assert and where does it apply? Is the argument complete? Does evidence prove the right property? Is the population complete? Are there common failure modes, stale data, or unresolved counterevidence? Does confidence describe claim truth or assessment reliability? When must it be reassessed?**

In **SECURITY_SECURITY_ASSURANCE**, the trustworthy decision chain is:

**Security objective / risk → scoped claim → challengeable argument → verified evidence → uncertainty & defeater evaluation → conclusion with confidence rationale → authorized decision → retest and continuous updates.**

Assurance is never created by green boxes or unexplained scores. It comes from **proving why a conclusion warrants trust to a stated degree, on which evidence, what remains missing, and what triggers reconsideration**.
