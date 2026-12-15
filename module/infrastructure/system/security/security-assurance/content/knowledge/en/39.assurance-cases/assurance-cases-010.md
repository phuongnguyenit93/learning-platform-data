# Updating an Assurance Case

A document-management SaaS platform passed pre-launch security evaluation. Assurance case version 1.0 concluded that **tenant data isolation, workload least privilege, security logging, and recoverability** had adequate evidence for the tested scope. Later, engineering moved exports from synchronous API handling to an **asynchronous queue and worker**, added a cloud role for the worker, and deployed to another region. Legacy tests still showed green; the assurance case stayed untouched.

The catch: old tests checked permissions solely at the API, whereas the worker now processes data under its own service identity. Proving "user B cannot export tenant A's documents" at the API **does not prove** the worker rejects a message carrying an unauthorized object ID. Prior security confidence has **lost representativeness** even though nobody found a brand-new CVE. Reusing version 1.0's "PASS" to approve the new release stretches the **assurance claim beyond current evidence**.

**Updating an assurance case (assurance case maintenance / evolution)** is the process of **re-evaluating, revising, supplementing, and approving an evidence-backed argument** whenever changes to systems, risks, requirements, controls, evidence sources, or new knowledge affect conclusion confidence. It covers trigger detection, impact analysis across claims–arguments–evidence, separating valid vs. stale evidence, adding tests/checks, resolving counterevidence and findings, updating residual risks, baselining new versions, and continuing to monitor invalidation conditions.

In the **Assurance case** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is never merely "updating docs to match a release." The goal is **sustaining justified confidence** that the system continues meeting security objectives—from risk analysis, requirements, and controls to testing, audits, and remediation—across development and operations.

> **Principle:** An assurance case holds **only for the defined scope, timeframe, system state, assumptions, and evidence sources**. Whenever any foundational condition shifts, reassess affected portions before reusing prior conclusions.

This guide outlines an actionable update workflow for software and cloud/SaaS systems—spanning claim modeling, change impact, evidence quality, CI/CD, risk governance, and approvals. All IDs, figures, timelines, and sample outputs are purely for learning, not actual artifacts or audit verdicts of any real organization.

## 1. Why Must an Assurance Case Be Updated?

An assurance case is not a static certificate. A claim justified at `T0` can lose sufficient support at `T1` due to:

- Architectural changes introducing new **trust boundaries**.
- Expanded asset, region, customer/tenant, or vendor scope.
- Reclassified security objectives or business impacts.
- New threats emerging or exploit conditions shifting.
- Updated requirements, security policies, contracts, or applicable regulations.
- Control misconfiguration, drift, disabling, lost coverage, or owner changes.
- Findings, incidents, or near misses disproving prior assumptions.
- Test evidence bound only to older builds/images/configs.
- Broken test tools, log-source data loss, or expired reports.
- Vendor changes in control execution, subprocessors, or report scope.
- Expired risk exceptions or inactive compensating controls.
- Data retention purging evidence needed for re-verification.
- Remediated controls, added tests, or stronger fresh evidence.
- Reviewers uncovering flawed causal logic, vague claims, or unexamined counterevidence.

Updating an assurance case can **raise, lower, or maintain confidence**. "Update" never means "force status back to PASS"; many accurate updates conclude **NEEDS_REVALIDATION, INCOMPLETE, UNSUPPORTED, or RISK_ACCEPTED**.

### 1.1. What Happens If Updates Wait Until Audit Season?

A deployment today might widen IAM rights while the next audit sits six months away. Meanwhile, release gates, risk registers, and leadership rely on stale conclusions to ship features or onboard customers. **The gap between change and reassessment** is a prime driver of false assurance.

Full audits are unnecessary after every commit. Run **change-driven impact analysis** with verification commensurate to risk: low-risk tweaks may require revalidating an evidence link, whereas trust-boundary or privilege shifts typically demand fresh tests and reviews.

### 1.2. Common Update Categories

| Category | Examples | Key question |
| --- | --- | --- |
| **System-driven** | New release, new region, key rotation, IAM drift | Does old claim still hold for the new system version? |
| **Knowledge-driven** | Incident, false negative uncovered, audit finding, new threat | What did prior reasoning miss or get wrong? |
| **Assurance-driven** | New tests, fresh evidence, reviewer confirms control fix | Can we strengthen claim support and close findings? |
| **Requirement-driven** | Policy/contract mandates new audit logs | Which claims need altered text or extra tests? |
| **Context-driven** | Altered data sensitivity, tenant model, vendor | Do initial assumptions/scope still fit? |

One event can span multiple categories. A cloud migration is both a system change and context change, introducing new risks and making old tests unrepresentative.

## 2. Elements to Understand Before Updating

An assurance case typically follows **Claim–Argument–Evidence (CAE)** or nodes resembling **Goal Structuring Notation (GSN)**. Specialized diagramming tools are optional; what matters is preserving clear logical links so reviewers see why evidence supports conclusions.

| Element | Role | Example |
| --- | --- | --- |
| **Claim / Goal** | Assertion requiring in-scope support | "Cross-tenant document reads denied in release R" |
| **Argument / Strategy** | Reasoning showing subclaims and evidence suffice for parent claim | "All paths enforce authorization at trust boundaries" |
| **Subclaim** | Narrower required condition | "Worker checks object permissions at execution time" |
| **Evidence / Solution** | Specific test runs, config readbacks, logs, audit reviews | Negative A/B tests on worker image digest D |
| **Context** | Version, environment, architecture, criteria, definitions | Production region A, worker D, policy V |
| **Assumption** | Required premise not directly proven | "All object reads pass through service X" |
| **Justification** | Rationale for decomposition, method, sample, or rule | Risk-based selection per threat model |
| **Counter-evidence / defeater** | Information challenging claim or argument | Incident reveals message replay bypasses authz |
| **Residual risk / limitation** | Unchecked or uneliminated portion | DR region lacks equivalent tests |
| **Reviewer decision** | Authoritative judgment at a point in time | Supported in scope; region B pending |

### 2.1. Claims Must Not Be Vague

**Vague:** "The system is secure."

**Clearer:** "In production account `acct-prod-01` and `region-a` running document API release `r42` and export-worker digest `sha256:<digest>`, document read/export flows were tested across controlled test tenants A/B; authorized flows succeed and unauthorized cross-tenant access is denied at API and worker; untested paths are recorded under limitations."

Clear conclusions never promise absolute security. They pinpoint **assertion**, **scope**, **evidence**, and **limitations**.

### 2.2. Arguments Cannot Be Mere Link Lists

A claim "tenant isolation passes" linked to a SAST report, one unit test, and an IAM screenshot—without explaining **which access paths, trust boundaries, or failure modes** those items test—lacks an argument. The argument must explain:
1. Necessary conditions and sufficiency threshold.
2. Subclaims and why they cover the requirement.
3. Why evidence is relevant, high-quality, and version-matched.
4. Which assumptions are relied upon.
5. Which counterevidence, known gaps, and limitations persist.

### 2.3. GSN Is a Reasoning Model, Not a Universal Schema for Every Artifact

In GSN, Goal, Strategy, Context, Assumption, Justification, and Solution nodes express reasoning. Follow the semantics of your organization's chosen method. The Mermaid diagram below **illustrates GSN-styled CAE links** and is not a formal GSN specification or standard assessment:

```mermaid
flowchart TD
    C["G1 — Claim: tenant isolation at release R"]
    CTX["Context: account / regions / digest / period"]
    A["Assumption: all paths inventoried"]
    S["Strategy: decompose by trust boundary"]
    SUB1["G2 — API authorization"]
    SUB2["G3 — Worker/object authorization"]
    SUB3["G4 — Auditability and response"]
    E1["E1 — API positive/negative tests"]
    E2["E2 — Worker tests + IAM readback"]
    E3["E3 — Audit canary + SOC runbook"]
    C --> S
    CTX -.-> C
    A -.-> S
    S --> SUB1
    S --> SUB2
    S --> SUB3
    SUB1 --> E1
    SUB2 --> E2
    SUB3 --> E3
```

If a worker message can originate outside the API, the assumption "all paths inventoried" breaks. **Re-open the argument** rather than tossing another test into E2 while keeping all conclusions intact.

## 3. Assurance Cases Are Living Structures with Versions and Validity Conditions

### 3.1. What Is a Baseline?

An **assurance baseline** is a governed bundle comprising:
- Approved claim/subclaim IDs and statements.
- Architecture, trust boundary, and asset inventory versions.
- Security objectives, risk models, and requirement versions.
- Control baseline and IAM/network/logging scopes.
- Test methodologies, evidence types, and coverage.
- Test results/config/artifact digests.
- Assumptions, exceptions, limitations, residual risks.
- Reviews/approvals and effective dates.
- Events or deadlines triggering re-evaluation.

A baseline need not be one monolithic file. It can be a **signed/integrity-checked manifest** linking artifacts in an access-controlled store.

### 3.2. Separating Case Versions from System Versions

| Object | Example version | Meaning |
| --- | --- | --- |
| Application | `r42` | Business-logic release version |
| Container/workload | `sha256:<digest>` | Actual deployed artifact |
| Infrastructure | `iac-commit-xy` | Declared infrastructure |
| Effective runtime | `iam-snapshot-2026...` | Observed configs/privileges |
| Security requirements | `sr-v3` | Mandatory conditions |
| Threat model | `tm-v5` | Threats and assumptions |
| Test suite | `authz-negative-v8` | Methodology and fixtures |
| Evidence | `EV-AUTH-091-r2` | Concrete artifact |
| Assurance case | `AC-ISOLATION-v2` | Reviewed argument/claims |
| Assurance decision | `DEC-AC-022` | Conclusion at milestone |

Bumping `AC-ISOLATION-v2` does not prove production images updated. Conversely, deploying a new image does not force rewriting every claim text—yet **requires an explicit impact/applicability decision**.

### 3.3. Validity Window

A claim can specify:
- **Effective from:** when config/tests were confirmed.
- **Valid through:** suitability window/conditions; never default to infinite.
- **Expiration/review by:** mandatory reassessment deadline per policy.
- **Change triggers:** events forcing immediate revalidation.
- **Scope binding:** environment, account, release, and region.
- **Evidence freshness:** age and representativeness conditions of artifacts.

Never apply one blanket rule like "30 days is fine for all evidence." An approved change record holds historical value indefinitely; an IAM snapshot can go stale minutes after a policy edit. **Validity depends on the assertion's nature**, not file age alone.

## 4. Separating Case Updates, Evidence Refreshes, and System Updates

A new release involves three distinct activities:

1. **System change:** code/config/identity/data flow modified.
2. **Evidence refresh:** fresh test runs, snapshots, or logs captured for the changed state.
3. **Argument/claim update:** checking whether fresh evidence supports the same assertion or demands re-splitting claims or updating context/assumptions.

| Scenario | Required action |
| --- | --- |
| Clarified prose without altering claims/logic | Version case; review scope and links |
| Production IAM config edited | Impact privilege-dependent claims, effective readbacks, access tests |
| Test runner changed while test logic unchanged | Verify equivalence/provenance and valid fresh evidence |
| Threat model adds async attack path | Add subclaims/control tests and revisit parent claim |
| Old test found to be false positive | Retract/invalidate evidence; re-evaluate conclusions |
| New contract updates requirements | Update criteria, scope, claims, and control mappings |
| Finding remediated | Change refs + retest + reviewer decision—not merely closing ticket |
| New vendor added | Review shared responsibility, inherited controls, contract, evidence |
| Evidence file merely renamed | Preserve identity/provenance and refs; do not treat as re-test |

### 4.1. Refreshing Evidence Cannot Fix an Argument Gap

If security requirements cover both API and worker, running 100 more API unit tests proves nothing about worker permission checks. Adding evidence on one path never compensates for missing coverage on another.

### 4.2. Updates Do Not Always Raise Confidence

A broader scan may expose a previously missed vulnerability, lowering claim confidence. That represents **improved insight and honesty**, even though the dashboard gained a FAIL.

## 5. Triggers Requiring Assurance Case Re-Evaluation

Programs cannot rely on human memory to revisit cases. Maintain a **trigger catalog**, mappings, and owners for re-evaluation.

### 5.1. Trigger Categories by Source

| Category | Example triggers | Likely impacted areas |
| --- | --- | --- |
| **Architecture** | API adds queue, service mesh, tenant sharing | Trust boundaries, data-flow claims |
| **Identity/IAM** | Role grants, workload federation, break-glass | Least privilege and accountability |
| **Data protection** | New region, schema/classification, retention | Confidentiality, privacy, keys |
| **Application release** | Authz logic, session/token, export changes | Behavioral tests, artifact lineage |
| **Platform** | K8s admission/CNI/OS runtime changes | Network isolation, runtime hardening |
| **Detection/logging** | Parser, SIEM source, retention coverage loss | Auditability/IR evidence claims |
| **Recovery** | Backup, PITR, KMS, DR region changes | RPO/RTO and restore assurance |
| **Third-party** | Vendor/subprocessor or contract shifts | Inherited/shared control claims |
| **Risk/threat** | Active exploits, risk score/asset criticality shifts | Threat model and acceptance |
| **Assurance data** | Invalid tests, false negatives, stale reports | Evidence support and confidence |
| **Operational incident** | Security incident or near miss | Assumptions, preventive/detective claims |
| **Exception/governance** | Exception expiry, unowned controls | Claim validity, residual risk |
| **Policy/requirements** | Added audit, encryption, authz mandates | Goal text, criteria, argument coverage |

### 5.2. Not Every Trigger Fails a Claim

Tweaking logging config may leave encryption-at-rest claims untouched while impacting auditability claims. **Relationship-driven impact analysis** avoids both errors:
- *underreaction:* revisiting zero claims.
- *overreaction:* invalidating the entire case and retesting unrelated systems.

### 5.3. When Evidence Conflicts with Prior Conclusions

If an incident shows user B read document A, **direct counterevidence** against "all unauthorized cross-tenant reads are denied" must attach immediately to the relevant claim and launch risk-aligned response. Never wait for sprint review or annual audits to strip a stale PASS badge.

### 5.4. Formal Trigger Definition

Each trigger record can specify:
- source event type, asset IDs, and timestamp;
- mapping to claims/controls;
- materiality threshold and mandatory escalation rules;
- review/notification owner;
- policy-driven response/impact-analysis SLA;
- supplemental evidence needed;
- rules placing cases in `NEEDS_REVALIDATION` or `UNSUPPORTED`;
- logged rationale for "no impact" rulings.

## 6. Assurance Case Update Lifecycle

```mermaid
flowchart TD
    T["Event: release / incident / new evidence"] --> M["Map event to assets / requirements / claims"]
    M --> A["Impact assessment + risk triage"]
    A --> D{"Material to claim validity?"}
    D -->|"No, with evidence"| N["Record no-impact rationale + reviewer"]
    D -->|"Yes or unclear"| I["Mark affected case NEEDS_REVALIDATION"]
    I --> R["Revise claim / assumptions / argument / coverage"]
    R --> E["Collect fresh evidence + verify provenance"]
    E --> Q{"Evidence and tests sufficient?"}
    Q -->|"No"| F["Finding / exception / risk decision / new tests"]
    F --> R
    Q -->|"Yes"| V["Independent review + counter-evidence check"]
    V --> G{"Approve scoped conclusion?"}
    G -->|"Not yet"| F
    G -->|"Yes"| B["Versioned baseline + publish decision"]
    N --> MON["Continuous monitoring + new triggers"]
    B --> MON
    MON --> T
```

### 6.1. Case Statuses and Meanings

| Status | Proper meaning |
| --- | --- |
| `DRAFT` | Argument or text unreviewed |
| `IN_REVIEW` | Reviewer evaluating claim/argument/evidence |
| `SUPPORTED_IN_SCOPE` | Conclusion backed adequately for stated scope and period |
| `SUPPORTED_WITH_LIMITATIONS` | Partial grounded conclusion with clear limitations |
| `NEEDS_REVALIDATION` | Change/trigger leaves evidence applicability unverified |
| `INCOMPLETE_EVIDENCE` | Missing sources/tests needed for stated claim |
| `CHALLENGED_BY_EVIDENCE` | Counterevidence under investigation or weakening claim |
| `UNSUPPORTED` | Conclusion cannot be supported under current criteria |
| `RISK_ACCEPTED_TIME_BOUND` | Time-limited residual risk approved; never equivalent to PASS |
| `SUPERSEDED` | Replaced by newer baseline; history preserved |
| `RETIRED` | Claim retired due to justified system/scope removal |

This is a **workflow example**, not a mandatory framework taxonomy. Risk/assurance owners must agree on decision rules. `SUPPORTED_WITH_LIMITATIONS` may still block critical release gates depending on policy.

### 6.2. Separating Incident State from Assurance State

An incident may turn `RESOLVED` once service recovers, yet the tenant-isolation claim remains `NEEDS_REVALIDATION` until fixes deploy and retest. Both statuses serve distinct purposes and must never auto-sync to PASS.

### 6.3. Assured Before vs. Assured After

Every update should retain:
- prior claim and the evidence accepted then;
- the triggering event;
- investigative/change actions;
- new evidence and reviewer;
- updated conclusion;
- remaining untested scope;
- link to prior decision and supersession rationale.

History lets auditors understand **why the organization held a belief previously**, rather than seeing only an overwritten current file.

## 7. Graph-Based Impact Analysis

An assurance case is a dependency network; visual inspection of flat diagrams easily misses parent claims or many-to-many evidence links.

### 7.1. Nodes and Relationships to Track

- `Asset/Service/Region/Identity/DataFlow`.
- `Risk/Threat/AbuseCase`.
- `SecurityObjective/Requirement`.
- `Control/Policy/ConfigurationVersion`.
- `Claim/Subclaim/Argument/Assumption`.
- `TestCase/TestRun/ExpectedAssertion`.
- `Evidence/Source/CollectionPeriod`.
- `Finding/Exception/Remediation/Retest`.
- `Decision/Baseline/Approver`.

Sample edges:
- `requirement REQUIRES control`;
- `control IMPLEMENTED_BY asset`;
- `claim SUPPORTED_BY evidence`;
- `argument DEPENDS_ON subclaim`;
- `assumption VALID_FOR context`;
- `evidence GENERATED_FROM test run`;
- `finding CHALLENGES claim`;
- `change AFFECTS asset/requirement/control`.

### 7.2. Illustrative Change Propagation

```mermaid
flowchart LR
    CH["Change: export-worker cloud role"] --> IAM["IAM permission state"]
    CH --> W["Worker execution boundary"]
    IAM --> C1["Subclaim: least privilege"]
    W --> C2["Subclaim: per-object authorization"]
    C1 --> TOP["Parent claim: tenant data protection"]
    C2 --> TOP
    E1["Old IAM snapshot"] -.-> C1
    E2["Old API-only authz test"] -.-> C2
    C1 --> T1["New effective IAM test"]
    C2 --> T2["Worker negative authz test"]
    T1 --> DEC["Updated scoped decision"]
    T2 --> DEC
    TOP --> DEC
```

Dashed lines to old evidence remind reviewers to evaluate **applicability**. Do not automatically discard "old" evidence across the board: source security requirements may remain valid design evidence even when **insufficient for runtime effectiveness**.

### 7.3. Cascading Effects

If subclaim G3 loses sufficient evidence, parent claim G1 cannot hold its prior strength **unless the argument provides a valid alternative proof path**. Reviewers must state that alternative explicitly rather than deleting G3 to force PASS.

### 7.4. Avoiding "Dense Graphs Without Reasoning"

Auto-linking one requirement to hundreds of scanner runs proves neither sufficiency nor coverage. Every support edge must specify:
- support type (design, implementation, operating effectiveness);
- scope/timeframe;
- expected vs. observed outcome;
- reliability and limitations;
- topics/paths **not** verified by that evidence.

## 8. Change-Impact Analysis Algorithm (Illustrative)

An internal tool can help reviewers identify impacted claims from altered assets/controls. Algorithms never confirm security on their own; they merely **suggest review scope**.

### 8.1. Inputs and Outputs

**Input:** change event, affected asset IDs, versioned requirements and graph; criticality/risk; evidence/test mappings.

**Output:** impacted claims/subclaims, assumptions needing review, potentially stale evidence, suggested tests/reviewers, draft decision status with rationale, and mapping gaps.

**Key safeguard:** if a new asset lacks graph mappings, **never conclude zero impact**. Flag `UNMAPPED_CHANGE` and require inventory/threat-model review.

### 8.2. Pseudocode

```text
function assessImpact(change, graph, currentBaseline):
    require authorized(change)
    affectedNodes = mapChangedAssetsAndRequirements(change, graph)

    if affectedNodes.empty:
        return NEEDS_REVIEW("unmapped change; cannot assert no impact")

    impactedClaims = reverseTraverseDependencies(affectedNodes, graph)
    impactedAssumptions = findAssumptions(impactedClaims, graph)
    candidateEvidence = findSupportingEvidence(impactedClaims, graph)

    for evidence in candidateEvidence:
        if evidence.scopeDoesNotMatch(change.targetScope) or
           evidence.versionNotRepresentative(change.newVersion) or
           evidence.sourceHealthUnknown or
           evidence.wasContradicted:
            markEvidenceApplicability(evidence, "REVIEW_REQUIRED")

    for claim in impactedClaims:
        markStatus(claim, "NEEDS_REVALIDATION")
        proposeTests(claim, expectedFailureModes, positiveAndNegative)
        recordRiskAndOwner(claim)

    return reviewPackage(
        changes = change,
        claims = impactedClaims,
        assumptions = impactedAssumptions,
        evidence = candidateEvidence,
        missingMappings = discoverCoverageGaps(change, graph)
    )

# Never auto-transition NEEDS_REVALIDATION to SUPPORTED_IN_SCOPE:
# only competent reviewers decide after suitable evidence/tests arrive.
```

This pseudocode expresses desired logic, **not executable production code**; named helpers require proper design, validation, and access controls. For active incidents, trigger risk-aligned IR processes rather than merely queuing revalidation tasks.

### 8.3. False Negatives in Impact Mapping

If the graph lacks an edge from worker to storage, a tool might assume an IAM edit affects only infrastructure claims. Thus asset inventories and threat models remain critical prerequisites; apply a **conservative fallback** when mappings are incomplete: widen review scope and hold inconclusive status.

## 9. Updating Claim Text After Changes

Do not simply increment a release number in the title.

### 9.1. Inspect Every Claim Component

1. **Subject:** which system/asset?
2. **Property:** exact security property?
3. **Scope:** environment, regions, tenant/data types, and APIs/workflows?
4. **Conditions:** assumptions and operating modes?
5. **Time/version:** period, deployed artifact, config state?
6. **Acceptance:** conditions required for support?
7. **Evidence:** test/event/approval refs and source provenance?
8. **Limitations:** untested areas and residual risks?
9. **Authority:** who approved and when?
10. **Invalidation:** which events or changes force re-review?

### 9.2. Claim Revision Example

**Claim v1:** "Export API prevents all cross-tenant access."

**Architectural change:** Async export worker runs with its own service identity and queue.

**Claim v2:**
> "In release `r43` of production region A, the export flow spanning API→queue→worker→object store across test tenants A/B enforces authorization using trustworthy identity/tenant context at each boundary and denies unauthorized exports; testing covers valid jobs, cross-tenant objects, retries, forged payloads, and revoked access. Paths in DR region B remain untested and are logged as limitations. Evidence links to worker digest, IAM/config snapshots, and test runs."

V2 sharpens clarity and pinpoints new tests required. **Do not mark V2 SUPPORTED** merely because it reads better; collect the evidence first.

### 9.3. Never Alter Claims to "Dodge" Findings

If v1 covered both production and DR while DR lacks coverage, you may revise the claim to "production region A" **only if the scope change is approved and the DR gap/risk is explicitly reported**. Never silently slice DR out of scope to declare full compliance.

## 10. Re-Evaluating Assumptions, Contexts, and Justifications

Assurance cases rely on vital premises not directly tested in every run. Changes frequently expose weak spots here.

### 10.1. Assumption Register

| Assumption ID | Content | Risk if false | Re-check trigger |
| --- | --- | --- | --- |
| `ASM-01` | All object reads pass authorization enforcement | Worker/batch bypass | New endpoint/queue/worker |
| `ASM-02` | Workload IAM stays within service scope | Credential blast radius | IAM policy, role binding change |
| `ASM-03` | Cloud audit logs cover production regions/accounts | Investigation blind spots | New region, parser, collector |
| `ASM-04` | Backups decrypt at DR | Restore fails on KMS | Key rotation/DR changes |
| `ASM-05` | Vendor processes data within agreed regions | Data residency/privacy risk | Contract/subprocessor change |
| `ASM-06` | Test artifacts match deployed production images | False CI assurance | Build/release pipeline change |
| `ASM-07` | Resource inventory covers all tenant data paths | Unprotected shadow paths | New storage/service/data flow |

### 10.2. Context Is Not Assumption

"Production spans account A and region B at date T" is an **established/observed context**; "all object-read paths traverse component X" is an **assumption needing proof or bounds**. When an assumption is security-critical, convert it into an **evidenced subclaim** instead of leaving it unverified long term.

### 10.3. Method Justifications Can Also Expire

An organization sampled 10 admin accounts when total population was 12. Following cloud expansion to 500 identities, reusing the old sample without revisiting selection rationale no longer suffices. Record when methodology rationales expire.

## 11. Evidence Applicability: Right Artifact Does Not Guarantee Right Conclusion

When updating a case, ask not only "do we have evidence?" but "does this evidence **still support the claim after the change?**"

### 11.1. Verification Dimensions

| Dimension | Reviewer question |
| --- | --- |
| **Relevance** | Does evidence test the exact property and failure mode? |
| **Sufficiency** | Enough paths, populations, samples, and negative cases? |
| **Reliability** | Are sources, tools, collectors, and operators trustworthy? |
| **Integrity** | Are artifacts preserved/tamper-evident? |
| **Provenance** | Are source system, query, and test runner/version identified? |
| **Scope** | Matching account, service, tenant, region, data class? |
| **Version** | Do artifact/config/test versions match runtime? |
| **Temporal validity** | When collected, which period covered, any drift afterward? |
| **Source health** | Did logs/scanners/test pipelines run without missing data? |
| **Counter-evidence** | Any conflicting results or incidents? |
| **Reproducibility** | Can authorized reviewers reproduce tests and outputs? |
| **Confidentiality** | Does storing/sharing evidence risk disclosure? |

### 11.2. Separate Evidence Status from Claim Status

| Evidence status | Meaning |
| --- | --- |
| `VALID_FOR_SCOPE` | Artifact fits documented scope/conditions |
| `REVIEW_REQUIRED` | Post-change applicability unknown |
| `STALE_FOR_CURRENT_STATE` | Historically valid yet unrepresentative of current state |
| `INVALIDATED` | Faulty source, corrupted, false positive, or major contradiction |
| `SUPERSEDED` | Replaced by newer artifact version per policy |
| `MISSING_OR_UNAVAILABLE` | Unretrievable during assessment window |
| `INCOMPLETE_COVERAGE` | Proves only part of assertion |
| `CONTRADICTED` | Credible evidence challenges content |

Last month's IAM config screenshot remains valid historical evidence for last month's audit, yet turns `STALE_FOR_CURRENT_STATE` once policy changes. Keep history intact to preserve why past decisions were made.

### 11.3. Never Equate Link Counts with Confidence

Twenty reports from one scanner reading one inventory missing region B do not constitute twenty independent coverage confirmations. Check **source dependencies/correlation**, population truth, methods, and shared failure modes.

### 11.4. Empty Results Do Not Mean Zero Risk

If CI scanners fail authentication or SIEM sources go dark, empty queries may simply reflect blind spots. Tag `SOURCE_UNHEALTHY`, re-collect evidence, or document known unknowns—never retain "zero vulnerabilities" just because the latest run stayed empty.

## 12. Counterevidence, Defeaters, and Shifting Knowledge

**Counter-evidence / defeaters** can defeat or weaken a claim, argument, or assumption even while old evidence sits intact.

Examples:

- A new negative test proves cross-tenant access is ALLOWED.
- Incident investigation reveals out-of-band IAM changes.
- Source-health report confirms multi-hour log loss.
- Updated vendor report excludes a region the case assumed covered.
- Test fixtures proved invalid, causing false negatives.
- Security requirements tightened following risk review.

### 12.1. Two Common Challenge Types

- **Rebuttal:** outcome directly contradicts claim. E.g., evidence shows user B read object A; "zero unauthorized access" is refuted directly.
- **Undercutter:** evidence/argument becomes untrustworthy or unrepresentative. E.g., negative test PASSED only because the test object did not exist; outcome proves nothing about authorization denial.

Both demand response, yet differ in action: rebuttals often trigger containment and remediation, whereas undercutters demand fixing test fixtures and re-running to observe true control behavior.

### 12.2. Handling Workflow

1. Log event/finding, source, and reliability.
2. Identify affected claims, assumptions, and evidence.
3. Assess whether an active incident requires immediate response.
4. Set affected claims to challenged or under-evidenced.
5. Collect independent, authorized reproducible evidence.
6. Update arguments/controls/tests if counterevidence holds.
7. Track remediation and verified retests.
8. Reviewer accepts or dismisses counterevidence with explicit rationale.
9. Publish updated case/conclusion version and residual risks.
10. Update monitoring to detect recurrence.

**Never delete a FAIL test when a new PASS arrives.** Explain differences in version, environment, data, or conditions.

## 13. Risk-Based Prioritization for Case Updates

Not every case carries equal urgency. Weigh:
- Critical business capabilities and data classification.
- Confidentiality/integrity/availability impact.
- Exposure, exploitability, and active threat levels.
- Change scope: one test tenant vs. all production regions?
- Blast radius and privileged identities.
- Claim importance to releases/contracts/audits.
- Evidence trustworthiness and gap severity.
- Number of subclaims/controls hinging on a challenged assumption.
- Risk of continuing decisions on stale cases.
- Whether compensating controls hold verified evidence.
- Dependencies and time required to test/review.
- Specific legal/regulatory/contractual mandates.

### 13.1. When a Critical Claim Loses Support

If production tenant confidentiality is refuted, do not wait for doc edits before acting:
1. Trigger IR/containment or risk-aligned escalation.
2. Flag affected claims/release decisions for urgent review.
3. Document scope and current evidence; preserve required artifacts.
4. Assess customer impact/residual risk with competent owners.
5. Fix controls, deploy safely, and verify.
6. Approve updated case or restrict operations/features until proven.

### 13.2. Evidence Debt vs. Assurance Debt

**Evidence debt:** required artifacts are insufficient, stale, or non-reproducible.

**Argument debt:** claims/assumptions/coverage mappings lag behind architecture/threat models.

**Control debt:** actual preventive/detective/recovery controls fall short of requirements.

All three interact yet differ. Running extra scans to pay down evidence debt while the control itself is broken still fails assurance.

## 14. Designing a Verification Plan When Claims Change

Post-impact analysis, verify **affected security properties** rather than re-running legacy tests blindly.

### 14.1. From Failure Modes to Tests

| Change or doubt | Subclaim | New test/verification |
| --- | --- | --- |
| Export shifts to async worker | Worker does not bypass business authz | Positive tenant A and negative tenant B job tests |
| Worker role gets new storage rights | Workload obeys least privilege | Effective IAM readback; allowed/denied access tests |
| Production region B added | Isolation and logging apply in region B | Deploy digest/config checks + region-specific tests |
| JWT validator swapped | Only valid tokens matching audience/issuer pass | Expired/wrong-audience/revoked token tests |
| KMS key rotated | Data read/recovered per policy | Encrypt/decrypt, key-access audit, restore drill |
| SIEM parser updated | Detection sources keep event semantics | Canary producer→collector→rule→alert |
| Cloud account migrated | Audit and guardrails stay enforced | Config readback + positive/negative API tests |
| Vulnerability patched | Exploit path closed in scope | Retest root mechanism on deployed image/config |
| New data-processing vendor added | Handling/notice/retention meet rules | Contract/evidence review + controlled integration test |
| Backup architecture altered | Recovery meets RPO/RTO and security | Measured restore + integrity + authz tests |

### 14.2. Same-Shaped Tests Are Not Automatically Enough

An old test named `testTenantIsolation` previously hit the synchronous API. Post-queue migration, it may still assert API 403 without testing worker message handling. Inspect **assertions, setup, fixtures, and actual code paths**, not just test names or counts.

### 14.3. Positive/Negative Controls and Failure Paths

- **Positive:** valid requests succeed, proving services/credentials/resources work.
- **Negative:** unauthorized requests fail due to policy—not outages or missing test objects.
- **Boundary:** expired/revoked tokens, cross-tenant, cross-region, worker retries, replayed messages.
- **Failure-path:** stopped log collectors, broken test engines, missing sources, KMS outages.
- **Regression:** previously observed failure modes stay fixed on target builds/configs.
- **Effective-state check:** test runs and policy readbacks bind to exact production scope.
- **Longitudinal:** watch for drift or recurrence after one passing run.

### 14.4. Where Should Tests Run?

| Environment | Evidence it supports | Limitations |
| --- | --- | --- |
| Unit/isolated component | Logic or contracts under test config | Does not prove cloud IAM/production runtime |
| CI integration | Service interactions on specific build | Differs from production regions/IAM/secrets |
| Staging | Near-production behavior if baseline aligns | Must reconcile differences |
| Authorized production test | Effective controls on live in-scope assets | Must avoid unauthorized real data and side effects |
| DR/backup environment | Scenario-specific recoverability | Does not prove primary region or all disasters |
| Vendor independent report | Inherited controls within report scope | Customer-side config remains untested |

**Never actively exploit or access unauthorized customer data** to generate negative test proof. Use test tenants, controlled resources, and proper authorizations.

## 15. End-to-End Update Workflow from Trigger to Approval

### Step 1 — Generate Change/Evidence Event

Log event ID, type, timestamp, source, and accountable person. Examples:

- `CHG-071`: worker image `D2` replaces `D1`.
- `IAM-027`: cloud role grants modified.
- `INC-014`: incident confirms replay job bypassed authz.
- `EVD-099`: old test discovered using flawed fixtures.

For active incidents, prioritize IR and evidence preservation; case maintenance never replaces emergency response.

### Step 2 — Bound Scope and Impact

Map event to assets, controls, requirements, risks, and claims. Check graph coverage and surface linked assumptions. Record unmapped nodes or unknowns.

### Step 3 — Set Interim Status

- Unaffected: log `NO_IMPACT_WITH_RATIONALE` with reviewer and evidence.
- Uncertain impact: `NEEDS_REVALIDATION`.
- Direct counterevidence: `CHALLENGED_BY_EVIDENCE` or `UNSUPPORTED` per policy.
- Old evidence inaccessible/flawed: `INCOMPLETE_EVIDENCE`.
- Time-bound accepted risk: record separate decision; never generate PASS.

### Step 4 — Update Threat/Requirement/Argument

If boundaries/requirements shifted, revise scope, add subclaims, retire falsified assumptions, and update rationales and verification methods.

### Step 5 — Gather Evidence and Test

Verify provenance, source health, representative configs, fixtures, outcomes, and logs. Never fabricate fresh evidence merely by updating dates on old documents.

### Step 6 — Review Counterevidence and Gaps

Reviewers inspect failed tests, missing paths, source faults, conflicting outcomes, and residual risks. If insufficient, hold unsupported status and open findings/actions.

### Step 7 — Approve New Decision

Competent authorities confirm:
- alignment with target scope;
- sufficient argument and supporting evidence;
- valid compensating controls/exceptions;
- conclusions no broader than evidence;
- documented invalidation/review conditions.

### Step 8 — Version and Publish

Preserve the old baseline; publish the new case with changelog, refs, approvers, and effective scope. Update references across release gates, audits, risk registers, and downstream reports.

### Step 9 — Monitor and Learn from Change

Configure event/drift triggers, test reruns, evidence expirations, and recurring-review cadences. Investigate cases repeatedly re-opening so systemic causes are fixed—not just paperwork.

## 16. Roles and Separation of Duties

| Role | Update responsibility | Decisions outside sole authority |
| --- | --- | --- |
| **Service/product owner** | Defines business scope and change impact | Self-declaring security PASS |
| **Security architect** | Updates threat model, boundaries, subclaims | Dismissing counterevidence without evidence |
| **Control owner** | Operates controls, confirms expected state | Self-closing critical findings without review |
| **Test/assurance engineer** | Designs tests, gathers provenance/results | Substituting for risk-owner decisions |
| **SOC/IR** | Supplies incident/detection counterevidence | Auto-clearing assurance findings on incident closure |
| **Platform/IAM/SRE** | Effective config, IAM/KMS/DR evidence | Using CI PASS instead of runtime checks |
| **Vendor owner** | Coordinates providers, inherited control evidence | Assuming vendor reports cover customer side |
| **Risk owner** | Approves time-bound residual risk where authorized | Converting accepted risk into verified fix |
| **Independent reviewer** | Verifies claim–argument–evidence and closures | Altering raw evidence to hit target outcomes |
| **Assurance case custodian** | Versioning, lineage, statuses, publication | Overriding expert verdicts administratively |
| **Legal/privacy/compliance** | Checks data/contractual mandates | Declaring all technical layers secure |

### 16.1. What Must Reviewers Verify?

Reviewers do more than skim executive summaries. They need appropriate permissions to inspect:
- case diffs, claim versions, and triggers;
- in-scope requirements and assets;
- evidence links, timestamps, integrity/provenance;
- test setups, expected/actual outputs;
- runtime/config equivalence;
- known unknowns, failed tests, and exceptions;
- risk/impact relative to the decision at hand.

### 16.2. Multi-Tier Approvals Can Apply

A low-risk change altering log collection mechanics without touching semantics may need peer review; a critical claim governing production customer data may require security architect, assurance reviewer, and risk owner sign-off. Processes must be **risk-based, defined, and audited**, rather than measuring safety by signature count.

## 17. Change Management and CI/CD: Keeping Evidence Bound to Releases

Link assurance cases to the SDLC. Pipelines can automate evidence capture, yet **release approval must never infer blindly from one green job**.

### 17.1. Change-to-Control-Test Mapping

Conceptual rule-as-code illustration:

| Changed files/resources | Recommended review/tests |
| --- | --- |
| `authz/**`, token validation | Tenant authorization, session/revocation tests |
| `queue/**`, `workers/**` | Async boundary/replay/idempotency tests |
| `iam/**`, role bindings | Least-privilege effective readbacks |
| `network/**`, ingress/egress | Allowed/denied paths, public exposure |
| `logging/**`, SIEM parsers | Audit canaries, source health |
| `backup/**`, KMS/DR configs | Restore, decrypt, and integrity checks |
| `vendor/**`, data-flow docs | Shared-responsibility/privacy/contract reviews |
| `tests/**` | Test-method equivalence, fixture validity |

This is an **impact suggestion table**, not directly executable rules. When edits touch unmapped paths or shared libraries, enforce fallback review rather than concluding "no security control impact."

### 17.2. Security Evidence Bundle Structure

A release can store:
- source commit and build/release artifact digests;
- IaC commit and effective infrastructure snapshots;
- test suite versions, runner versions, test IDs, outputs;
- dependency/vulnerability/SAST/DAST findings and coverage;
- IAM/network/authz positive-negative test outputs;
- logging source-health/canaries;
- exception/risk-acceptance refs;
- assurance impact-analysis records;
- reviewer/release decisions and limitations.

Not every release requires physical restores or pen tests. Calibrate testing to **security impact, risk, and dependencies**, verifying critical controls under approved terms.

### 17.3. Gate Statuses Preventing False PASS

| Outcome | Meaning |
| --- | --- |
| `PASS_FOR_SCOPE` | Required tests/claims proven within scope |
| `FAIL` | Mandatory property failed |
| `INCOMPLETE` | Evidence or mappings missing |
| `NOT_RUN` | Tests did not execute |
| `BLOCKED` | Preconditions/safety prevented test execution |
| `NEEDS_REVIEW` | Change impacts claims or risks requiring review |
| `CONDITIONAL_APPROVAL` | Authorized exception with scope and expiry |
| `SUPERSEDED` | Gate result bound to older build/config |

**Scanner errors, missing logs, absent tests, or skipped checks must never auto-flip to PASS.**

### 17.4. Build vs. Deployed State

CI may verify `image digest A` while production runs `image digest B` or different IAM policies. Link ***tested artifact → deployed artifact → effective runtime conditions*** before letting new releases rely on old tests instead of retesting.

### 17.5. Timestamping Verification

A bundle built at 09:00 pre-deploy precedes an IAM edit at 09:15 post-deploy. Record **timestamps and triggers** to spot invalidation instead of treating stored CI files as current truth.

## 18. Technical Case Study: Tenant Isolation After Adding an Async Worker

Consider a SaaS platform serving tenants A/B. Previously, the API handled authorization and served documents directly. After change, queues, workers, and object storage generate asynchronous outputs.

### 18.1. Architecture Before and After

```mermaid
flowchart LR
    subgraph BEFORE["Before: sync export"]
        U1["User"] --> API1["API + authz"]
        API1 --> O1[("Object store")]
    end
    subgraph AFTER["After: async export"]
        U2["User"] --> API2["API + authz"]
        API2 --> Q["Queue / job payload"]
        Q --> W["Export worker / service identity"]
        W --> O2[("Object store")]
        W --> OUT["Output link"]
    end
```

Adding a queue alters core assumptions:
- The API checks privileges at enqueue time, yet jobs execute later.
- User permissions may be revoked before the worker runs.
- Messages can replay, expire, or arrive from other producers.
- Workload cloud identity has different access scope than user identities.
- Object storage audits may log only the service principal, lacking end-user context.
- Output links carry distinct lifecycles, TTLs, and scopes.
- Containment workflows must cover pending/in-flight jobs, not just the API.

### 18.2. Assurance Baseline v1

**Claim `CLM-TENANT-01@v1`:** When user B requests unshared tenant A document, the API denies it.

**Evidence:** API negative tests on release `r42`, cloud gateway auth logs, and business authz logic review.

**Limitation:** covers synchronous API path; async worker untested as it did not yet exist.

### 18.3. Trigger

**Change event `CHG-ASYNC-042`:** `document-api` enqueues jobs; `export-worker` runs under cloud service role `role-export` with object-store access.

**Impact:** Parent tenant-data protection claim requires review. V1 API evidence stays useful for the API path yet **cannot support the v2 export workflow**.

### 18.4. Security Requirements for New State

| Requirement | Property |
| --- | --- |
| `SR-AUTH-01` | Only authorized principals can request object exports |
| `SR-AUTH-02` | Worker verifies authorization at execution boundary or via properly designed/protected delegated capability |
| `SR-IAM-03` | Worker service identity holds no access beyond required resources |
| `SR-JOB-04` | Job context protected against tampering/replay/revocation failures |
| `SR-OBJ-05` | Output storage/links never expose objects across tenant boundaries |
| `SR-LOG-06` | API→job→worker→object correlation has inspectable audit refs |
| `SR-REC-07` | Ability exists to halt/revoke pending jobs and links during incidents |

The worker does not necessarily have to call a specific "re-authorize" endpoint every time: **signed capability tokens bound to actor/resource/scope/TTL with revocation controls** can work if architecture and threat model verify the property. What is non-negotiable is **never trusting arbitrary client-declared payloads** and never bypassing access boundaries.

### 18.5. Updated Decomposition

```mermaid
flowchart TD
    ROOT["CLM-TENANT-01@v2: Export preserves tenant boundary"] --> S1["API request authorization"]
    ROOT --> S2["Trusted job context + execution authorization"]
    ROOT --> S3["Workload IAM least privilege"]
    ROOT --> S4["Output access / expiry / revocation"]
    ROOT --> S5["Audit + incident containment"]
    S1 --> E1["API A/B tests"]
    S2 --> E2["Forged/replayed/revoked job tests"]
    S3 --> E3["Effective IAM allow/deny tests"]
    S4 --> E4["Output link tenant isolation tests"]
    S5 --> E5["End-to-end audit canary + runbook drill"]
```

### 18.6. Verification Matrix

| Test ID | Preconditions | Expected | Evidence |
| --- | --- | --- | --- |
| `AT-01` | User A owns test object A | Authorized export succeeds | API + worker results |
| `AT-02` | Valid User B lacks rights to object A | Denies cross-tenant request | API decision log |
| `AT-03` | Injected test job spoofing actor/tenant B requesting object A | Worker denies/produces no output | Worker authz audit + output check |
| `AT-04` | User A loses privileges post-enqueue | Execution obeys approved revocation semantics | Job/identity timeline |
| `AT-05` | Worker role accesses out-of-scope test bucket | Denied by effective IAM policy | Cloud access decision |
| `AT-06` | Worker replays already-completed job | No duplicate outputs/unauthorized side effects | Idempotency output |
| `AT-07` | Unauthorized attempt on output link | Denial, expiry, and scope work | Storage/API authz |
| `AT-08` | Synthetic denied job | Log reaches archive with accurate correlation | SIEM query/canary |
| `AT-09` | Halt queue/worker per runbook test | Pending work stops creating output | Controlled drill |

This is a **hypothetical test plan**, not instructions for unauthorized production tampering. Use test tenants/resources with proper approvals.

### 18.7. When a Test FAILS

Suppose `AT-03` reveals the worker blindly trusts `tenant_id` in the job payload and creates output. Proper sequence:

1. Record finding, evidence, and affected versions.
2. Mark execution-authorization subclaim `CHALLENGED_BY_EVIDENCE`.
3. Assess whether parent confidentiality claim remains supported.
4. Execute risk/containment on live export flows.
5. Fix authorization contract and worker; inspect IAM if needed.
6. Link fix to artifacts/configs and test runs.
7. Retest positive/negative/replay cases within approved scope.
8. Reviewer verifies and issues a new case version.
9. Monitor recurrence whenever worker or dependencies shift.

Never delete the FAIL test or claim "risk eliminated" merely because API tests still PASS.

### 18.8. If Region B Testing Is Unavailable

Write a calibrated conclusion:
> "For release r43 and worker digest D2, security invariants of the export workflow were verified in production region A within A/B test scope. Region B remains unverified; opening traffic to region B depends on a separate gate/decision and commensurate evidence."

**This is an accountable, bounded conclusion**, rather than stretching a region-A PASS everywhere.

## 19. Cloud, Platform, and Configuration Assurance

In cloud/containers, security claims depend on layered state beyond source code edits.

### 19.1. Changes That Rapidly Age Cases

| Layer | Trigger | Fresh evidence |
| --- | --- | --- |
| Organization/account | New account, SCP/org policy | Effective guardrails and audits |
| IAM/identity federation | Role trusts, MFA, workload identity | Allow/deny tests, role graphs |
| Network | VPC/SG/NetworkPolicy/CNI/ingress | Effective allowed/blocked routes |
| Kubernetes | Admission, RBAC, service accounts, runtime | Enforcement tests, configs/logs |
| Container/host | OS patches, sandbox/runtime, seccomp | Runtime state + representative tests |
| KMS/secrets | Key grants, rotation, secret stores | Authorized/unauthorized access checks |
| Data storage | Bucket ACLs, DB roles, object lifecycles | Resource policies, authz, test objects |
| Logging | CloudTrail, parsers, archives, retention | End-to-end synthetic events + source health |
| DR | Cross-region replication, backup keys, PITR | Restore tests and measured RPO/RTO |
| Supply chain | Dependencies/artifacts/registries/builds | Provenance, scan outputs, deploy digests |

### 19.2. Declared State ≠ Effective State

A Terraform plan or Kubernetes manifest may show valid NetworkPolicies while runtime CNI fails to enforce them; repo IAM policies may diverge from active roles; IaC logging configs may be disabled post-deploy. Assurance updates should **pair declared-state evidence with runtime readbacks and behavioral tests**.

### 19.3. Limits of Control Inheritance

Managed cloud providers may assure their underlying infrastructure controls, yet customers still own IAM rights, bucket policies, audit setups, and key configurations under shared responsibility. Updates across provider/service-tier shifts must revisit **inherited claims** and uncovered **customer controls**.

## 20. Vendor and Third-Party Assurance Dependencies

Cases often rely on vendor audit reports/attestations. Whenever vendors shift regions, subprocessors, or logging policies, revisit dependent inherited claims.

### 20.1. Review Questions

1. Does the report/certificate cover the exact service and tier?
2. Are the audit period and issuance date still relevant?
3. Are there exceptions/qualified findings affecting claims?
4. Which complementary customer controls must we operate?
5. Were critical subprocessors/services carved out?
6. Did the vendor change security-relevant features or data handling?
7. Did incidents or breach notices alter confidence?
8. Are there new data-residency/retention/privacy obligations?
9. Do alternate checks exist when vendors cannot share raw logs?
10. Are exit paths and key/credential revocation ready if risk turns unacceptable?

### 20.2. Period-Bounded Evidence

Last year's vendor audit helps clarify control design yet fails to prove zero vendor incidents today or valid current customer settings. Inspect **report period, scope, bridge evidence, and changes**. Never treat ISO/IEC 27001 or SOC 2 reports as guarantees of zero vulnerabilities.

### 20.3. Subprocessor Changes Can Invalidate Data Claims

If a processor relocates storage from region A to B, revisit data-residency claims across:
- current contractual/legal/privacy obligations;
- data flows plus backups/caches;
- subprocessor scope and audit rights;
- retention/incident notifications;
- actual technical controls and evidence.

Never perform a find-and-replace on vendor names while keeping all old verdicts intact.

## 21. Incident Response, Findings, and Lessons Learned as Evolution Inputs

Assurance cases and incident management reinforce one another without merging into one process.

### 21.1. Evidence Flow

```mermaid
flowchart LR
    INC["Incident / near miss"] --> TIM["Verified timeline + source gaps"]
    TIM --> FAIL["Control failure / contributing factors"]
    FAIL --> CLAIM["Affected claims + assumptions"]
    CLAIM --> ACTION["Fixes / preventive controls / risks"]
    ACTION --> RET["Deployed-state retest"]
    RET --> DEC["Updated assurance case"]
    DEC --> MON["Recurrence monitoring"]
    MON --> CLAIM
```

### 21.2. Incident Resolved Does Not Mean Claim Supported

IR may mark an incident `RESOLVED` post-containment and recovery, yet if regression tests have not run in the target region, the non-recurrence claim stays `NEEDS_REVALIDATION`. Maintain distinct closure criteria.

### 21.3. Lessons Must Reach Controls and Arguments

Example incident where one region missed log retention:
- **Finding:** SIEM lacked events in the new region.
- **Root condition:** region onboarding lacked mandatory audit-source controls.
- **Requirement:** every production region must enforce IAM/object audit sources.
- **Preventive action:** IaC guardrails and onboarding checklists.
- **Detective action:** source-health canaries.
- **Evidence:** region B effective logging + canary output.
- **Assurance update:** revise `auditability subclaim` and note pre/post-fix limits.

A PIR doc stating "Lessons learned done" proves none of those steps actually operate.

## 22. Security Governance for Evidence and Case Repositories

Assurance cases store sensitive material: architecture diagrams, privilege maps, security findings, incident evidence, customer-data references, and DR plans.

### 22.1. Principles

- **Classification:** label content per policy.
- **Least privilege:** case viewers do not automatically get raw evidence access.
- **Separation of duties:** control modifiers cannot self-edit critical verdicts to clear findings.
- **Integrity:** versioned edits, protected branches, or append-only audit logs.
- **Confidentiality:** encryption at rest/in transit, redaction, protected refs.
- **Retention:** store per policy/legal terms; avoid retaining PII indefinitely.
- **Traceability:** clear case→claim→evidence→reviewer chain.
- **Reproducibility:** source IDs, test run IDs, timestamps, digests.
- **Availability:** backup/restore case repository aligned with BCP.
- **Auditability:** who edited claims, swapped evidence, or accepted risk, and when.
- **Trust:** accept evidence only from provenance-verified, authorized sources.

### 22.2. Never Store Secrets in Documents

**Never** embed cloud credentials, API tokens, private keys, decrypted DB backups, customer documents, or needless raw exploit details. Link to access-controlled evidence vaults and log artifact type/confidence. Where raw evidence must hold sensitive details, enforce strict access workflows.

### 22.3. Preserving Evidence History

When fresh tests replace old ones, keep old artifact metadata tagged `SUPERSEDED_BY` with rationale. Overwriting files under identical names blocks auditors from reconstructing past decision bases.

### 22.4. Identifiers and Digital Signatures

Hashes/digital signatures verify content integrity/provenance under a trust model, yet **do not prove content was truthful when signed**. Check sources, signers/collectors, permissions, timestamps, tool versions, and limits.

## 23. Version Control and Change Logs for Assurance Cases

### 23.1. What Every Update Record Needs

| Field | Meaning |
| --- | --- |
| `change_id` | Triggering event or change request |
| `case_id + base_version` | Base case and evaluated baseline |
| `new_version` | Proposed/approved new version |
| `affected_claim_ids` | Impacted claims/subclaims |
| `changed_requirements/assumptions` | Updated argumentative content |
| `evidence_diff` | New, stale, invalidated, superseded artifacts |
| `test_plan + runs` | Verification methods and outputs |
| `findings + risk_decisions` | Discrepancies and boundaries |
| `reviewer + approval_at` | Approver and timestamp |
| `effective_scope/version` | Target config/release/region |
| `invalidation_triggers` | Re-opening conditions |
| `publication_refs` | Where conclusions are consumed |

### 23.2. Sample Change Log

| Version | Trigger | Change | Decision |
| --- | --- | --- | --- |
| `v1.0` | Initial sync release | API-only authz claim + tests | Supported for sync path |
| `v1.1` | Async worker introduced | Added worker, job, and IAM subclaims | Needs revalidation |
| `v1.2` | Negative worker test FAIL | Defeater + finding + containment | Unsupported for async path |
| `v1.3` | Fix deployed | Worker authz + IAM + log retests | Supported in region A with limits |
| `v1.4` | Region B launch | Added region B scope and tests | Pending/conditional per policy |

Statuses are **illustrative**. Version numbers do not replace evidence, and approvals may carry distinct `decision IDs`.

### 23.3. Meaningful Case Diffs Beat "Updated on..."

A useful diff answers:
- Which claims were added, dropped, or re-scoped?
- Which assumptions were refuted?
- Which arguments were re-decomposed?
- Which evidence went stale or contradicted?
- Which tests re-ran and on which versions?
- Which risks/exceptions shifted?
- Who verified and why?
- Were all downstream reports using old verdicts updated?

A note reading "Updated assurance case on Nov 28" helps reviewers very little.

## 24. Finalizing Decisions and Managing Residual Risk

### 24.1. Illustrative Decision Taxonomy

| Conclusion | Conditions |
| --- | --- |
| `SUPPORTED_IN_SCOPE` | Argument sufficient, required controls pass evidence/tests, limitations clear |
| `SUPPORTED_WITH_LIMITATIONS` | Grounded partial conclusion with transparent scope limits |
| `NEEDS_REVALIDATION` | Triggered yet assessment/testing unfinished |
| `INCOMPLETE_EVIDENCE` | Missing key sources/methods/coverage |
| `UNSUPPORTED` | Current claim unbacked or refuted by verified counterevidence |
| `BLOCKED_FOR_RELEASE` | Mandatory gate criteria unmet per policy |
| `CONDITIONAL_RISK_APPROVAL` | Authorized time-bound exception with compensating controls |
| `SUPERSEDED` | Prior decision kept for lineage, not current reliance |

These statuses are **illustrative governance conventions**, not mandatory standards. A confirmed confidentiality FAIL generally cannot be spun as "supported with limitations" just because another component passed; consider the specific property and policy.

### 24.2. Risk Acceptance Requires Data

If operations proceed within permitted limits despite an under-evidenced subclaim, record:
- risk scenario and impact;
- control/claim/asset scope;
- evidence gaps and known unknowns;
- compensating controls and tests;
- risk owner/authority, approval/date;
- expiry/review triggers;
- action plan and escalation;
- halt/pivot operating triggers.

**Risk acceptance approval is a decision, not proof a control is fixed.** Never change `UNSUPPORTED` to `SUPPORTED` just because risk was accepted.

### 24.3. Confidence Levels and What Cannot Be Claimed

Qualitative confidence levels (*high/medium/low*) work when policy defines them cleanly; avoid arbitrary percentages like "98% secure" from test PASS rates. Test rates mean something only alongside **denominators, coverage, failure modes, and defined sources**.

### 24.4. Do Not Call Every Gap a Vulnerability

Missing audit evidence can render a claim unverifiable even while the control operates fine. A failed negative test confirming an authorization bypass is a **control failure**. Classify evidence/assurance gaps, actual control defects, risk exceptions, and operational incidents distinctly so each gets the right fix.

## 25. Reviewer Checklist for Every Update

Reviewers should verify:

- [ ] Trigger and change event exist with reliable source/timestamp.
- [ ] Scope/asset inventory updated; unmapped pieces flagged.
- [ ] Security objectives and criteria not quietly narrowed.
- [ ] Claims and subclaims carry IDs and diffs.
- [ ] Context/assumptions/justifications reviewed.
- [ ] Trust-boundary shifts modeled.
- [ ] Supporting evidence matches assets, period, region, and version.
- [ ] Source health and provenance verified.
- [ ] Tests cover commensurate positive/negative/boundary/failure-path cases.
- [ ] Expected/actual test outputs, fixtures, and environments clear.
- [ ] Deployed digests/effective configs match test evidence.
- [ ] Conflicting/failed evidence preserved, never hidden.
- [ ] Findings, incidents, and risk exceptions linked to right claims.
- [ ] Risk owners approved exceptions within authority.
- [ ] Conclusions stay within evidence and sample bounds.
- [ ] Risk-commensurate independent/peer review completed.
- [ ] Prior versions/baselines retained with decision history.
- [ ] Invalidation/monitoring triggers configured for new state.
- [ ] Downstream releases/reports stop reusing out-of-scope old verdicts.

## 26. YAML Template for an Updated Assurance Case Record

This is an **illustrative schema**, not formal GSN, not any tool's native config, and **does not depict real evidence**. Full raw-evidence attributes live in an access-controlled vault.

```yaml
assurance_case_update:
  case_id: "AC-TENANT-ISOLATION-EXAMPLE"
  service: "SECURITY_SECURITY_ASSURANCE"
  module_chapter: "Assurance case"
  base_version: "1.0"
  proposed_version: "2.0"
  update_id: "AC-CHANGE-EXAMPLE-042"
  status: "needs-revalidation"

  triggers:
    - event_id: "CHG-ASYNC-042"
      event_type: "architecture-change"
      occurred_at: "<UTC-timestamp>"
      description: "Export moved to async worker with workload IAM"
      source_ref: "<approved-change-record>"

  scope:
    environments: ["production"]
    regions: ["region-a"]
    services: ["document-api", "export-worker", "object-storage"]
    test_tenants: ["tenant-A-test", "tenant-B-test"]
    tested_release: "<application-release>"
    worker_image_digest: "<sha256-digest>"
    iac_revision: "<iac-commit>"
    effective_config_ref: "<restricted-runtime-snapshot>"
    explicitly_excluded: ["DR region-b not yet verified"]

  requirements:
    security_objectives: ["OBJ-DATA-CONFIDENTIALITY"]
    risk_refs: ["RISK-CROSS-TENANT-01"]
    requirement_refs: ["SR-AUTH-01", "SR-AUTH-02", "SR-IAM-03"]
    control_baseline_ref: "<versioned-control-baseline>"
    threat_model_ref: "<updated-threat-model>"

  claims:
    - id: "CLM-TENANT-01"
      text: "Export workflow enforces authorized tenant/object access"
      status: "needs-revalidation"
      assumptions:
        - "All in-scope export producers are identified"
      argument_ref: "<argument-decomposition-v2>"
      subclaim_ids:
        - "CLM-API-AUTHZ"
        - "CLM-WORKER-AUTHZ"
        - "CLM-WORKLOAD-IAM"
        - "CLM-AUDITABILITY"
      limitations:
        - "region-b has not been independently tested"

  evidence:
    - id: "EV-API-AUTH-01"
      source_ref: "<protected-old-api-test>"
      previous_scope: "sync-api-only"
      applicability: "valid-for-api-subclaim-only"
      reviewer_note: "Cannot establish worker authorization"
    - id: "EV-WORKER-AUTH-02"
      source_ref: "<worker-positive-negative-run>"
      applicability: "<valid|needs-review|failed>"
      execution_context_ref: "<test-env-and-image-digest>"
      observed_at: "<UTC-timestamp>"
    - id: "EV-IAM-03"
      source_ref: "<effective-iam-allow-deny-results>"
      applicability: "<valid|needs-review|failed>"
      observed_at: "<UTC-timestamp>"

  counter_evidence:
    - ref: "<incident-or-negative-test-finding-if-any>"
      status: "<investigating|confirmed|dismissed-with-reason>"
      affected_claims: ["CLM-WORKER-AUTHZ"]

  actions:
    - id: "ACT-AUTHZ-01"
      finding_refs: ["<finding-if-applicable>"]
      owner: "<backend-owner>"
      due_at: "<UTC-date>"
      status: "<open|in-progress|deployed|verified>"
      acceptance_criteria:
        - "Authorized export succeeds for tenant A test object"
        - "Cross-tenant export is denied at worker"
        - "Retry/revoked request cannot bypass authorization"
        - "Production effective state matches tested artifact"
      verification_refs: ["<retest-run-id>"]

  risk:
    residual_risk_refs: ["<risk-id>"]
    exceptions: ["<approved-time-bound-exception-if-any>"]
    risk_owner: "<authorized-risk-owner>"

  decision:
    result: "<supported|limited|needs-review|unsupported|conditional>"
    evidence_reviewed_at: "<UTC-timestamp>"
    reviewer: "<authorized-independent-reviewer>"
    approved_by: "<appropriate-authority>"
    limitations: ["<unverified-path-or-region>"]
    reason: "<explicit-argument-for-decision>"
    supersedes_decision_ref: "<previous-decision-id>"
    valid_from: "<UTC-timestamp-if-approved>"
    revalidation_triggers:
      - "worker release or IAM role change"
      - "tenant data flow change"
      - "failed authz negative regression"
      - "logging source-health failure"

  evidence_management:
    vault_ref: "<restricted-evidence-vault>"
    manifest_integrity_ref: "<hash-or-signed-manifest>"
    retention_policy_ref: "<authorized-policy>"
    audit_history_ref: "<versioned-change-history>"
```

### 26.1. Never Fake Placeholders into Real Results

Replace placeholders with real artifacts/versions/evidence and reviewers. Never type `status: supported` simply to make the file look finished. Link actual test outputs and assessor authority/limits.

### 26.2. IDs and Referenced Evidence Must Remain Retrievable

An `evidence_ref` pointing to a deleted file or unreadable report is a gap—existence of a string link proves nothing. References need integrity metadata or authoritative repositories.

### 26.3. Legacy References Retain Historical Value

Never discard v1 evidence; it explains earlier decisions and separates tested API paths from new worker paths. Preserve provenance, scope, and applicability limits.

## 27. Metrics for an Assurance Case Maintenance Program

Do not measure success solely by "how many case files got edited." Combine **coverage, freshness, lead time, evidence quality, gap discovery, and remediation effectiveness**.

| Metric | Question answered | Limit to disclose |
| --- | --- | --- |
| **Change-impact coverage** | Of security-relevant changes, how many mapped to claims and reviews? | Incomplete change/inventory ingestion skews denominator |
| **Claim freshness** | Do critical claims hold runtime-applicable evidence? | Evidence age alone is not decisive |
| **Time to invalidate** | Latency from trigger to flagging revalidation? | Affected by trigger-detection lag |
| **Time to revalidate** | Latency from change detection to well-evidenced conclusion? | Speed does not equal accuracy |
| **Evidence completeness** | Which required paths/controls/tests lack evidence? | File existence does not equal sufficiency |
| **Mapping gap count** | How many asset or control changes lack mappings? | Zero mapping gaps does not prove perfect inventory |
| **Supported claim rate** | How many in-scope claims pass this period? | Denominator must isolate critical scoped claims |
| **Critical unsupported claims** | Which critical requirements are unproven or failed? | Separate FAIL from INCOMPLETE |
| **Open defeaters** | How many counterevidence items are confirmed or under investigation? | Rising counts may reflect stronger detection |
| **Retest effectiveness** | Post-remediation, which failure modes are verified fixed? | Tests may miss alternate paths |
| **Repeat gaps/drift** | Are claims reopening for identical root causes? | Depends on monitoring coverage |
| **Risk acceptance exposure** | Which exceptions stay active/overdue? | Accepted risk is not a supported claim |
| **Review independence** | Did critical decisions receive peer/independent checks? | Signatures do not replace inspection |
| **Downstream decision traceability** | Are releases/audits citing the current case version? | Link presence does not guarantee understanding of limits |

### 27.1. Change-Event Coverage Formula

\[
\text{Impact review coverage}
=
\frac{\text{Security-relevant changes with recorded impact decision}}
{\text{Total recorded security-relevant changes in period}}
\times 100\%
\]

A `NO_IMPACT_WITH_RATIONALE` decision enters the numerator only with reviewer justification; blank-mapping default "no impact" rulings **do not count**. Verify whether change feeds across CI, cloud audits, IdP, vendor notices, and ops are complete.

### 27.2. Avoid Ambiguous Case Status Rollups

Suppose there are **100 mandatory claim-scope-version assertions**:

| Illustrative conclusion | Count | Meaning |
| --- | ---: | --- |
| `SUPPORTED_IN_SCOPE` | 62 | Sufficient evidence for stated assertion |
| `SUPPORTED_WITH_LIMITATIONS` | 11 | Scoped bounds require disclosure |
| `NEEDS_REVALIDATION` | 12 | Change awaiting impact/tests |
| `INCOMPLETE_EVIDENCE` | 9 | Missing evidence |
| `UNSUPPORTED` | 4 | Control/argument failure |
| `RISK_ACCEPTED_TIME_BOUND` | 2 | Approved residual risk |
| **Total** | **100** | Disjoint illustrative buckets |

These are **hypothetical numbers**, not a real report. A 62% `SUPPORTED_IN_SCOPE` rate does not represent overall security because claims vary in criticality, scope gaps may exist, and one critical FAIL can block release regardless of how many other claims PASS.

### 27.3. Event-Driven Evidence Freshness

Last week's test on digest D1 turns stale today when production rolls to D2; a requirements rationale doc may stay valid for months. Measure **freshness via applicability triggers**:
- claims matching runtime/evidence versions;
- claims with unknown source health;
- claims pending revalidation after material changes;
- claims leaning on expired reports;
- claims resting on unverified assumptions.

### 27.4. Metrics Must Not Incentivize Hiding Risk

Rewarding teams purely on PASS count encourages shrinking scope, dropping hard subclaims, weakening test fixtures, or turning findings into exceptions. Pair metrics with **negative-finding transparency, missing coverage, reopened items, reviewer quality**, and audit trails—never green rates alone.

## 28. Reporting and Downstream Consumers

Assurance cases rarely stop with one reviewer. They feed:
- release approvals;
- product/security steering committees;
- audits and control inspections;
- incident/root-cause follow-ups;
- third-party assurance;
- risk registers/exception workflows;
- architecture reviews;
- regulatory/contractual responses where applicable;
- operations and continuous monitoring.

### 28.1. Release Decisions vs. Audit Decisions Carry Different Scopes

A release gate asks "does version R satisfy deployment security requirements?"; an audit asks "did controls operate per policy throughout the period?" **One passing point-in-time test never proves period-of-time operating effectiveness.** Bind evidence to the exact assertion type.

### 28.2. Sample Executive Status Note

> "The export tenant-isolation assurance case updated from v1 to v2 following production rollout of the async worker. The API subclaim retains regression evidence on release R43. Worker authorization and IAM were retested in region A using test tenants A/B. Region B awaits negative tests; object-data auditing in B is missing, keeping the auditability subclaim at `INCOMPLETE_EVIDENCE`. Supported scope excludes region B. Risk owners have accepted actions; full-production assurance is not yet concluded."

This is a **communication sample**, not a real status. It clarifies **what passed, what is missing, and which decisions cannot yet be made**, avoiding a misleading "Security approved" checkmark.

### 28.3. Reporting by Detail Level

| Audience | Needs to see | Should restrict |
| --- | --- | --- |
| Engineering | Claim diffs, paths, failure modes, test IDs | Raw secrets and customer data |
| AppSec/Architecture | Argument graphs, assumptions, counter-evidence | Out-of-scope or need-to-know details |
| SRE/SOC | Effective configs, logging, drift, revalidation triggers | Unauthorized operational data |
| Risk/Leadership | Supported/unsupported critical claims, actions, residual risks | Exploitation details unnecessary for decisions |
| Audit/Assurance | Provenance, versions, review evidence, limitations | Raw evidence only under authorization |
| Vendor/Customer | Contractual commitments and relevant evidence | Other tenants' or vendors' details |

### 28.4. When New Information Surfaces Post-Sign-Off

If a region-A test FAILS after v2 approval:
1. Flag affected claims/decisions so they are no longer reused as passing.
2. Notify downstream consumers per impact policy.
3. Log supplemental evidence and why the new issue emerged.
4. Preserve prior case/decision versions with timestamps.
5. Launch appropriate findings/incidents/remediation.
6. Publish a revised decision post-verification.
7. Never quietly edit v2 as though the prior conclusion never existed.

## 29. Anti-Patterns When Updating Assurance Cases

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| "Signed once, never revisit" | Misses drift and new threats | Change/incident triggers + reviews |
| Editing only the footer date | Evidence mismatches versions | Mapping, impact analysis, proof refresh |
| One claim: "system is secure" | Unbounded and untestable | Property, scope, context, limitations |
| Padding link counts to look thorough | Multiple sources share one blind spot | Assess independence/coverage |
| API test PASS proves worker secure | Ignores trust boundaries | Data-flow threat models + worker tests |
| Missing mapping assumed no impact | False-negative impact analysis | Conservative fallback + inventory reviews |
| Expired evidence staying green | Claims go unrepresentative | Validity windows/trigger-based expiry |
| Staging screenshot proving prod runtime | Scope mismatch | Digest/config matching + approved tests |
| Merged PR counted as verified fix | Control not yet deployed | Effective-state readbacks + retests |
| Scanner "0 findings" despite broken source | Blind spot mistaken for security | Source-health checks and INCOMPLETE |
| Deleting FAIL tests upon new PASS | Erases counterevidence history | Reconcile, supersede with rationale |
| Mixing assumptions with facts | Argument hinges on false premises | Assumption register + test critical assumptions |
| Granting risk exception then marking fixed | Hides residual risk | Separate time-bound risk decisions |
| Narrowing claims quietly to dodge findings | Misreports scope | Scope approvals and gap disclosures |
| Extrapolating region A tests to region B | Unverified DR/customer regions | Region-specific/representative evidence |
| Vendor certs prove all controls pass | Shared-responsibility gaps | Report scopes + customer config tests |
| Conflating claim v1 and v2 | Cannot reproduce decisions | Versioned baselines, IDs, diffs |
| Control fixer closes critical claims | Lacks independent review | Separation of duties |
| Hardcoding secrets in bundles | Secondary data exposure | Vault refs, minimization, RBAC |
| "99% confidence" from green tests | Metric lacks denominator/threat model | Scoped qualitative assessments |
| Neglecting downstream reports | Stale verdicts stay in circulation | Notify/deprecate/supersede |
| Cron-only reviews ignoring events | Material changes slip mid-cycle | Event-driven + periodic reviews |
| Reviewers reading summaries, skipping fails | Misses counter-evidence | Evidence/defeater checklists |
| Marking UNKNOWN as PASS to ship on time | False assurance | NOT_RUN/INCOMPLETE and gate policy |
| Case version bumps without updating risk register | Lost residual risks | Linked governance lifecycles |

## 30. Applied Scenarios and Resolution Paths

### Scenario A — Container Digest Changed While Legacy Tests Stay Green

Negative tenant-isolation CI tests passed on image D1; production deploys hotfix D2. The assurance case still reads `SUPPORTED_IN_SCOPE` for D1 and gets reused to approve D2. Valid?

**Insufficient.** Run impact analysis on the hotfix, compare D1/D2, and assess test applicability. If properties could be impacted, retest/verify D2 or hold `NEEDS_REVALIDATION`. Never infer "no security impact" from a commit message saying "hotfix only."

### Scenario B — IAM Policy Edited Without Updating Case

Cloud admins widen `role-export` to read an extra bucket per engineering request; the case still claims least privilege. What is required?

Log the change event; review role scopes, asset sensitivity, arguments, and effective policies. Run allowed/denied tests; if rights exceed requirements, open findings, remediate, and mark affected claims unsupported.

### Scenario C — New Region Outside the Graph

The organization launches region B while asset inventories and tracing cover only region A. The impact tool returns "0 affected claims." Close the task?

**No.** Zero hits can mean a mapping gap. Flag `UNMAPPED_CHANGE`, update inventories/graphs, and evaluate inherited controls, logging/IAM/DR/tests in B before deciding.

### Scenario D — Incident Proves Authorization Bypass

A report confirms user B read document A via the async worker. API negative tests still PASS. Is the parent confidentiality claim still supported?

**No—prior broad conclusions cannot stand.** Handle the incident, link counterevidence, inspect arguments and controls, fix and retest end-to-end, then restore scoped claim support.

### Scenario E — Negative Test PASSES Because Service Was Down

Test "B cannot download document A" returned 503, and the pipeline marked PASS because no content returned. Valid evidence?

**No.** The test lacked positive controls and expected-denial semantics. Verify the service runs, target resources exist, accounts are valid, and denial comes specifically from authorization.

### Scenario F — Expired Vendor Report

A vendor attestation covered services last month, yet the vendor just changed subprocessors and storage locations. Enough to support privacy claims?

**Cannot conclude automatically.** Assess scope/timeframe, changes, contracts/data flows, and supplemental evidence. Affected claims require revalidation.

### Scenario G — Scanner False Negative Discovered

A vulnerability scanner missed a path due to missing collector rights. How do you handle claims built on "zero findings"?

Mark impacted evidence `INCOMPLETE_COVERAGE` or `INVALIDATED` as appropriate, fix permissions/inventories, rescan, evaluate conclusion shifts, and document the coverage gap.

### Scenario H — Risk Accepted While Control Unfixed

The risk owner permits temporary operation of an over-privileged legacy worker with compensating controls and an expiry date. Update the case to `SUPPORTED_IN_SCOPE`?

**Not on approval alone.** Record the risk acceptance, limitations, expiry, and monitoring accurately; keep the unproven security property at its proper status.

### Scenario I — Old and New Tests Conflict

Old tests report export DENY; new tests report ALLOW. Developers want to keep only the latest PASS report in the case. What is needed?

Reconcile versions, fixtures, conditions, timestamps, and sources. Preserve counterevidence and history, judge claims by trustworthy evidence, and never cherry-pick preferred outputs.

### Scenario J — Same Test Name, Different Assertions

`testExportSecurity` once verified the API returned 403; later it checked only that jobs queued successfully. Dashboards still count the same test. The risk?

**Test semantic drift.** Version test methodologies and expected assertions, compare coverage, and update mappings; identical test names never guarantee equivalence.

### Scenario K — Business Tightens RPO/RTO

An updated BIA sets tighter RPO targets while old restore tests met the previous target. Does the current assurance case meet the new requirement?

**Not automatically.** Update recovery requirements, inspect backup/PITR designs, and re-drill against new criteria; document transitional gaps and risks.

### Scenario L — Case Carrying Hundreds of Evidence Links

A claim links 100 scan reports all from one scanner running on an inventory missing the DR cluster. Is confidence higher than with 1 report?

Not commensurately. Inspect independence, coverage, and failure modes. Hundreds of outputs sharing one blind spot prove nothing about the DR cluster.

### Scenario M — Dropping DR from Claims Silently

Release gates mandate assurance for production and DR. A team restricts claim scope solely to primary region because DR lacks evidence, yet still reports "all production secure." Acceptable?

**No.** Scope edits require approval; DR coverage gaps must be reported to separate risk decisions/gates rather than cut quietly.

### Scenario N — Approved Case Lacking Reviewer History

A wiki lists `SUPPORTED` without recording who approved, when, or on which tests. Strong assurance evidence?

**Insufficient provenance/authority.** Require case versions, reviewers/approvals, evidence manifests, and scope; if unrecoverable, log an assurance gap and re-review.

### Scenario O — Post-Incident New Controls

IR adds source-health canaries and logging-pipeline regression tests. How does new evidence affect assurance?

Update detection/auditability subclaims, linked evidence, and runbooks; run canaries in right regions and address unobserved past windows and residual gaps. New tests never erase historical blind spots.

### Scenario P — Staging Test Passes While Production Drifts

IaC specifies deny-egress, staging tests PASS, yet production CNI fails to enforce NetworkPolicies. Does the egress security claim pass?

**No.** Declared state and staging never substitute for runtime enforcement. Fix the platform, check effective network paths, and retest.

### Scenario Q — Case Untouched After Vendor Incident

A provider issues notice of a compromise potentially affecting audit logs. The organization still cites the vendor's older attestation for log integrity. What is required?

Assess incident scope and evidence reliability, request authorized provider reports, inspect archive integrity, log counterevidence/gaps, and update assurance decisions.

### Scenario R — Changes Audited Only Annually

Across six months, multiple IAM role edits and SIEM parser upgrades occurred, yet the case is reviewed only before the annual audit. What needs improvement?

Establish event-driven impact assessments, automated source-health checks, and risk-based review cadences rather than relying solely on periodic checks.

### Scenario S — Reviewer Cannot Access Raw Customer Data

A reviewer must verify isolation without permission to read production customer documents. Still verifiable?

**Yes, within proper bounds**, using test tenant objects, authorization decisions, sanitized metadata, controlled queries, and protected evidence refs. Never grant unauthorized data access in the name of assurance.

### Scenario T — Case v2 Approved Before Adverse Monitoring Signal

Post-sign-off on case v2, monitoring spots worker role drift causing a negative test to FAIL. Edit v2 directly while keeping old signatures?

**No.** Create an event/counterevidence record, invalidate affected conclusions, preserve version history, fix controls, retest, and approve a new revision/decision. Notify downstream consumers relying on the old verdict.

## 31. Comprehensive Checklist for Updating Assurance Cases

- [ ] Assurance case ID, baseline version, and owner exist.
- [ ] Claims specify security property, assets, environment, region, version, and period.
- [ ] Traceability connects risks/security objectives/requirements and controls.
- [ ] Context/assumptions/justifications recorded with review triggers.
- [ ] Subclaims span critical trust boundaries.
- [ ] Graphs and asset inventories updated upon topology shifts.
- [ ] Trigger sources include releases, IAM, network, logging, DR, vendors, incidents, risks.
- [ ] Every trigger yields an event ID, timestamp, scope, and owner.
- [ ] Unmapped changes never default to no-impact.
- [ ] Change-impact analysis identifies downstream/parent claims.
- [ ] Affected claims enter review status before informing new decisions.
- [ ] Methods exist to determine evidence applicability vs. staleness.
- [ ] Test methodologies and fixtures are versioned.
- [ ] Evidence records sources, timestamps, environments, and artifact/config digests.
- [ ] Positive/negative/boundary/failure-path tests match risk level.
- [ ] Reviewers verify runtime behavior and effective state within scope.
- [ ] Contradictory/failed evidence and known unknowns stay visible.
- [ ] Findings and incidents link to claims and argument flaws.
- [ ] Corrective actions carry owners, acceptance criteria, and deployed-state retests.
- [ ] Risk acceptances are signed by competent authority with expiry and compensating controls.
- [ ] Vendor inherited controls include report scopes and customer-side tests.
- [ ] Evidence protected separately with sensitive-data minimization.
- [ ] Zero secrets, raw private keys, or customer content in public case docs.
- [ ] Case version, decision version, and production release version kept distinct.
- [ ] Prior versions and reviewer/audit histories preserved.
- [ ] New decisions explicitly distinguish supported, unsupported, conditional, incomplete, or revalidation.
- [ ] Release gates treat test errors/missing evidence as insufficient, never flipping to PASS.
- [ ] Independent/peer approvals align with criticality.
- [ ] Downstream audit/release/risk reports updated when cases are superseded.
- [ ] Post-approval monitoring/drift/expiry/recheck triggers configured.
- [ ] Metrics include denominators, coverage, and data quality.
- [ ] Active security incidents follow IR without waiting for case edits.
- [ ] Assurance claims never outpace evidence and disclosed limitations.

## 32. Conclusion

**Updating an assurance case** is far more than tweaking a diagram or bumping a release date. It is the ongoing discipline of **preserving the validity of security reasoning as systems and risk knowledge evolve**: spotting triggers, scoping impact, revisiting assumptions and claims, judging evidence applicability, gathering fresh proof, addressing counterevidence and findings, approving bounded conclusions, and watching invalidation conditions.

In **SECURITY_SECURITY_ASSURANCE**, the crux is linking **risk → requirement → control → Claim–Argument–Evidence → test/audit → remediation → retest → residual-risk decision**. An older case can provide solid historical proof without supporting new builds, regions, or trust boundaries. Above all, **CI PASS does not equal production control effectiveness**, dense evidence links do not equal full coverage, and risk acceptance never converts a finding into a verified fix.

A trustworthy assurance program needs **owned traceability graphs, versioned baselines, evidence quality gates, change/drift detection, independent reviewers, and accountability for updating downstream decisions**. Conclusions must explicitly pin down which system, which data, which timeframe, and what remains unproven.

**A well-maintained assurance case is not one that stays permanently green—it is one that honestly mirrors current evidence: pinpointing exactly what is supported, what is refuted, what remains unknown, who owns remediation, and which conditions must be verified before the organization continues trusting that conclusion.**
