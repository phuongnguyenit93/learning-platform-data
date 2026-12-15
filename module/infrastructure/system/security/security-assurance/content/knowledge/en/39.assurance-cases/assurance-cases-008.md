# Claim Hierarchy in an Assurance Case: Decomposing Security Claims into Arguments and Evidence

## 1. Why Must We Have a Claim Hierarchy?

A report might state: **"Production meets security objectives."** Yet that sentence omits which system, which objective, which risks, over what timeframe, or which evidence grounds the conclusion. Relying on one certificate, one dashboard screenshot, or one passing test easily creates ungrounded confidence.

In the **Assurance case** chapter of the **SECURITY_SECURITY_ASSURANCE** module, a **claim hierarchy** organizes a high-level assurance objective into **smaller, concrete, testable subclaims**, then links each subclaim to appropriate reasoning, assumptions, scope, and evidence.

A sound claim hierarchy answers four questions:

1. **What is being asserted?** Example: production admin privileges are controlled across defined access paths.
2. **Why is there basis to trust that assertion?** Which subclaims jointly uphold the argument?
3. **Which evidence supports each subclaim?** Effective configurations, test results, logs, audits, reports, measurements, or competent-authority confirmations?
4. **What remains unproven?** Scope limits, assumptions, exceptions, insufficient data sources, and counterevidence (*defeaters*).

A system packed with security controls can still lack a credible assurance case, because **having controls** differs from **proving controls address the right risks, cover full scope, and operate effectively**.

### Learning Outcomes

After this lesson, learners can:

- Explain relationships among **claim, subclaim, argument, strategy, context, assumption, evidence**, and **defeater**.
- Build claim trees/graphs with crisp boundaries, success criteria, testable leaf nodes, and appropriate **AND/OR** combination rules.
- Express arguments in the mindset of **Goal Structuring Notation (GSN)** or **Claims–Arguments–Evidence (CAE)** without treating diagrams as proof.
- Trace claims to requirements, threat/risk models, control IDs, tests, evidence records, and findings.
- Assess **coverage, sufficiency, trustworthiness, unknowns, and counterevidence** before endorsing a parent claim.
- Manage claim lifecycles as requirements, architectures, configurations, evidence, or risks evolve.

## 2. How Do Assurance Cases and Claim Hierarchies Differ from Checklists?

An **assurance case** is a **structured, evidence-backed argument** explaining why a system/service meets goals or required properties **within disclosed scope and assumptions**.

A **claim hierarchy** is its assertion-organizing backbone: showing **which subclaims support which parent claim**, under which reasoning strategy, and under what inferential conditions.

| Element | Role | Example |
|---|---|---|
| **Top-level claim** | Overarching assertion requiring assurance | "Production admin access in scope is controlled per baseline" |
| **Subclaim** | Narrower condition supporting a higher claim | "In-scope admin principals are completely identified" |
| **Argument/strategy** | Rationale for decomposing and combining subclaims | "Assure across inventory, preventive controls, detection, and governance" |
| **Context** | Scope, definitions, design, versions, and objectives | Two production tenants, Nov 1–30, IAM baseline v4 |
| **Assumption** | Conditionally accepted premise unproven in current branch | "IAM inventory source is authoritative per policy" |
| **Evidence/solution** | Records or verification outputs supporting a claim | Inventory API export, policy bindings, negative tests |
| **Defeater / counterargument** | Situation capable of breaking the argument | A legacy auth path fails to enforce MFA |
| **Finding/gap** | Discrepancy or missing evidence needing action | One principal bypasses; one tenant lacks access auditing |

Checklists keep tasks from slipping, yet marking `MFA enabled = Yes`, `Logging = Yes`, `Backup = Yes` never explains why those three **suffice** for "admin access is controlled," nor reveals dependencies and unverified conditions.

**Note:** an assurance case is a justified argument, not inherently an **absolute formal proof**. Conclusion strength relies on decomposition quality, combination rationale, evidence, and assumptions.

## 3. From Risk to Tightly Bounded Top-Level Claims

A good top-level claim targets a **risk-meaningful security property**, avoiding absolutes like "completely secure," "unhackable," or "compliant with all standards."

### Claim Template

> Within **[system/scope]**, for **[assets and behaviors/risks]**, during **[period/state]**, **[security property]** is satisfied per **[baseline/acceptance criteria]**, under **[disclosed assumptions and limits]**.

Example:

> For interactive administrative access paths to the two production identity tenants during November 2026, in-scope sessions are controlled by authentication and monitoring mechanisms meeting IAM Baseline v4, per defined data sources and checks.

This statement **still requires decomposition** and testing to pass. Yet it already pins down:

- Subject: two production tenants, admin principals, and access paths.
- Property: admin authentication and monitoring.
- Timeframe: specific period.
- Baseline: target document/version.
- Conditions: data scope and verification methods.

A claim on **business continuity availability** carries different boundaries: services, MBCO, RTO, RPO, dependencies, and failure models. Never force an IAM tree template onto unrelated properties.

## 4. Key Logical Concepts in a Hierarchy

### 4.1. A Parent Claim Is Not Automatically True Just Because Subclaims Exist

Let `G0` be a high-level claim and `G1`, `G2` be subclaims. An arrow `G1 → G0` denotes "G1 supports G0," **not automatic logical entailment**. An argument strategy must explain why the subclaims cover `G0`'s requirements.

For example, "all admins require MFA" is not sufficiently supported by two subclaims: "MFA policy exists" and "policy was reviewed." It misses **application scope**, **effective enforcement**, **bypass paths**, and **in-period operation**.

### 4.2. Units of Assertion and Quantifiers

Distinguish:

- **At least one exists:** one admin login path enforces MFA.
- **All in scope:** every admin login path in the population enforces MFA.
- **Proportional:** at least 99% of inspected sessions met approved rules.
- **Conditional:** whenever admin rights are granted, changes emit timely audit events.

One passing test supports **"an operational path exists"**; it does not support **"every path complies."** Denominators, periods, coverage, and sampling methods must align with quantifiers.

### 4.3. Assurance Level Is Not a Decorative Label

Two top-level claims labeled "High assurance" differ sharply in quality if only one includes negative tests, trusted inventories, independent review, and counterexample analysis. Any organizational assurance tier must rest on **published criteria** without masking FAIL/INCONCLUSIVE nodes.

## 5. GSN Structure: Goal, Strategy, Context, Assumption, Solution

**Goal Structuring Notation (GSN)** depicts assurance arguments using specialized element types. Within this lesson, focus on reading and applying core concepts:

| GSN element | Content | Question |
|---|---|---|
| **Goal (G)** | Claim needing support | "What must be true?" |
| **Strategy (S)** | How claim splits into subgoals | "Why is this split sufficient and sound?" |
| **Context (C)** | Definitions, background, scope, and criteria | "Under what conditions is the argument framed?" |
| **Assumption (A)** | Condition assumed for inference validity | "What is accepted yet requires monitoring?" |
| **Justification (J)** | Rationale for choosing strategy or criteria | "Why is this choice reasonable?" |
| **Solution/Evidence (Sn)** | Data/tests supporting a claim | "Which artifact or result supports it?" |
| **Away goal/context** | Reference to a goal/argument managed elsewhere | "Which external assurance is reused?" |
| **Undeveloped goal** | Claim not yet decomposed or fully argued | "What remains to be completed?" |

Never confuse **Strategy** with a "remediation action plan." Strategy in an assurance case is **decomposition and linking logic**, whereas remediation lives in finding-management workflows.

### Conceptual Illustration (Not a Formal GSN Diagram)

```mermaid
flowchart TD
  C0["C0: Context<br/>scope, baseline, period"] -.-> G0["G0: Privileged access<br/>controlled in scope"]
  A0["A0: Assumption<br/>inventory authority"] -.-> S0["S0: Decompose by<br/>inventory, prevention,<br/>observation and review"]
  G0 --> S0
  S0 --> G1["G1: In-scope admin<br/>identities identified"]
  S0 --> G2["G2: MFA enforcement<br/>covers applicable paths"]
  S0 --> G3["G3: Privileged actions<br/>are observable"]
  S0 --> G4["G4: Deviations are<br/>reviewed and handled"]
  G1 --> E1["Sn1: Inventory export"]
  G2 --> E2["Sn2: Effective policy<br/>and negative tests"]
  G3 --> E3["Sn3: Source-to-alert<br/>test records"]
  G4 --> E4["Sn4: Review and<br/>remediation tickets"]
```

This diagram **illustrates support flow** without fully specifying every edge semantic. Real arguments must bind `strategy_id`, combination rules, claim owners, contexts, assumptions, and evidence refs; here, all four subclaims are **jointly required (AND)** under the chosen strategy and **do not prove out-of-scope risks**.

## 6. CAE: Claims–Arguments–Evidence as Core Mindset

The **Claims–Arguments–Evidence (CAE)** model emphasizes three layers:

1. **Claim:** an assertion needing assurance.
2. **Argument:** rationale and inferential method connecting results/evidence to the assertion.
3. **Evidence:** trustworthy observations or check outputs backing the argument.

Example:

| Element | Content |
|---|---|
| Claim | During the period, all in-scope admin privilege changes are audited |
| Argument | Establish full population from change sources, correlate event ID/timestamps across the audit pipeline, and test data-loss conditions |
| Evidence | Change inventory, source audit events, SIEM ingestion records, pipeline health, authorized event-generation tests |
| Limitation | Three out-of-scope integrated accounts remain unverified without source validation |

With **evidence but no argument**, an auditor cannot see how data relates to conclusions. With **argument but no evidence**, conclusions remain hypotheses. If evidence falls short of scope, the parent claim cannot climb to PASS merely on tidy logic.

## 7. Decomposing from the Top Claim: Start with Proof Obligations

A **proof obligation** in assurance cases is **what must be proven or backed by sufficiently credible evidence** to accept a claim under the chosen method—not necessarily a mathematical proof.

Example top claim:

> `G0`: "All in-scope admin access paths are blocked from use when mandatory authentication is unmet."

Decomposed into:

| Subclaim | Proof obligation | If unmet |
|---|---|---|
| `G1 Population` | All in-scope admin principals and paths are identified | Unknown who/what remains unguarded |
| `G2 Policy` | Authentication policy aligns with baseline and admin classes | Inadequate design |
| `G3 Enforcement` | Policy is active across protected admin paths | Bypass paths allow non-MFA login |
| `G4 Change governance` | New principals/roles/paths cannot silently escape scope | Claim rapidly goes stale |
| `G5 Exceptions` | Emergency/legacy exceptions carry dedicated compliant controls | Exceptions open over-privileged backdoors |
| `G6 Observation` | Measurements/checks detect enforcement failures | Cannot sustain claim across period |

Alternative splits work if justified. A strong tree does **not maximize node count**—it **eliminates major reasoning gaps** between objectives and evidence.

### Conditional MECE Check

**Mutually exclusive, collectively exhaustive (MECE)** thinking helps spot overlaps and blind spots, though security controls naturally interact. Subclaims need not be strictly disjoint. What matters:

- **Coverage:** are any major failure modes or requirements omitted?
- **Sufficiency:** if all subclaims hold, are there grounds to accept the parent claim *in scope*?
- **Necessity:** which subclaims are mandatory vs. confidence-enhancing?
- **Independence:** do multiple subclaims share one flaw that invalidates all evidence at once?
- **Traceability:** is every subclaim linked to risks/controls/evidence?

## 8. AND, OR, and Alternative Argument Strategies

Claim hierarchies easily misreport conclusions unless node combination rules are defined.

### 8.1. AND: All Mandatory Conditions Must Pass

Suppose `G0` requires **G1: inventory**, **G2: MFA enforcement**, and **G3: exception governance**. When all three are mandatory, one **FAIL** cannot be offset by two PASSES.

\[
G_0 \Leftarrow G_1 \land G_2 \land G_3
\]

This is a **prescribed evaluation rule**; the formula alone does not prove three conditions exhaust all threats—you must still verify decomposition logic and assumptions.

### 8.2. OR: Multiple Paths Satisfy the Same Objective

For instance, remote access control may deploy **Option A** or **Option B** approved by the organization as equivalently effective **for the same objective and scope**.

\[
G_0 \Leftarrow G_A \lor G_B
\]

Never place an arbitrary OR between "MFA" and "logging" if policy mandates both. Logging does not substitute for preventive authentication.

### 8.3. Weighted/Score-Based Rollups: Handle with Care

A "70% score = PASS" model may fit **maturity assessments** when formulas, weights, and hard gates are approved. Never use it to claim **all mandatory claim conditions passed**. Passing many low-risk controls must never mask a critical control FAIL.

### 8.4. Unknown Conditions Are Not TRUE

Three-valued logic keeps missing evidence visible:

| Child state | Meaning | Under AND |
|---|---|---|
| PASS | Valid evidence confirms condition met | Does not block if other conditions hold |
| FAIL | Valid evidence confirms mandatory condition unmet | Parent claim FAILS per defined rule |
| INCONCLUSIVE | Insufficient data to decide | Parent cannot PASS; without known FAIL, typically INCONCLUSIVE |

When one subclaim FAILS and another is INCONCLUSIVE, the parent may report **FAIL with coverage gap**, preserving visibility into unverified portions.

## 9. Writing Claim Nodes Clearly Enough to Test

A claim node can capture these fields:

| Field | Meaning | Example |
|---|---|---|
| `claim_id` | Stable ID within hierarchy version | `IAM-G3` |
| `parent_claim_id` | Position in hierarchy | `IAM-G0` |
| `text` | Clear, non-circular statement | "Admin interactive authentication enforces MFA" |
| `scope` | Tenants, environments, principal types, access paths | `prod-a`, `prod-b` |
| `period` | Effective point in time or window | 2026-11-01–2026-11-30 |
| `requirement_refs` | Related clauses/baselines | `IAM-BASELINE-v4` |
| `risk_refs` | Linked threat/risk scenarios | Privileged session compromise |
| `acceptance_criteria` | Quantitative/qualitative PASS thresholds | Zero bypasses in approved tests; population covered |
| `decomposition_rule` | Justified AND/OR/other | `AND` |
| `evidence_refs` | Raw artifacts, tests, review records | `EV-IAM-032` |
| `assumptions` | Premises needed for conclusion applicability | Source inventory is authoritative |
| `defeaters` | Counterevidence needing resolution | Legacy protocol bypass |
| `owner` | Person accountable for control and updates | Identity platform |
| `status` | PASS/FAIL/INCONCLUSIVE with rationale | `INCONCLUSIVE` when tenant B missing |

**Avoid untestable claims:** "System is optimally designed," "All attacks blocked," "Zero residual risk." Use statements bounded by scope, threat model, target behavior, and criteria.

## 10. Decomposing by Threat, Asset, Lifecycle, or Control?

No single hierarchy pattern rules all cases. Choose based on the assurance question.

| Decomposition strategy | When suitable | What is easily missed |
|---|---|---|
| **By risk/threat scenario** | Goal is preventing, detecting, and handling defined attack paths | Operational errors outside threat model |
| **By asset/architecture** | Multi-boundary systems with multiple data stores/tenants | Business logic spanning multiple systems |
| **By security objective** | Confidentiality, integrity, availability, accountability | Shared dependencies and cross-cutting controls |
| **By control lifecycle** | Design, deployment, operation, drift detection, remediation | A single failure mode crossing multiple layers |
| **By SDLC stage** | Secure design, build, deployment, operation | Cross-lifecycle or third-party risks |
| **By stakeholder claim** | Reporting to auditors, business owners, regulators, customers | Inferring technical fulfillment from KPIs |
| **Hybrid multi-strategy** | Complex systems with strong traceability governance | Duplicate claims, blurred ownership, double-counted evidence |

For **customer data protection**, you might split by data lifecycle **collect → transmit → process → store → share → delete**, then subdivide each stage by **control design, effective configuration, and operating effectiveness**—while still adding cross-cutting conditions like key management, identity, and third-party processing.

**Rule:** every strategy must state **why the split covers the parent claim's requirements** and identify items delegated to other arguments.

## 11. Sample Claim Hierarchy for Admin Privilege Management

Suppose a system runs two production identity tenants `prod-a` and `prod-b` connected to cloud management APIs. Business and security owners require privileged access to be authenticated, bounded, logged, and reviewed under `IAM-Baseline-v4`.

### 11.1. Top-Level Claim

`IAM-G0`: "Across both production tenants and listed in-scope admin access paths, administrative activities are controlled per approved baseline during the assessment period."

This overarching statement requires defining **"controlled."** The table treats four subclaim groups as mandatory:

| Node | Subclaim | Goal | Primary evidence group |
|---|---|---|---|
| `IAM-G1` | Admin identities and access paths are completely identified | Accurate denominator | Inventory, role graph, access paths |
| `IAM-G2` | Privileges and authentication enforce proper scope | Prevention/enforcement | Role bindings, SSO/MFA, negative tests |
| `IAM-G3` | Privilege changes and access are adequately observable | Accountability/detection | Source audit logs, ingestion, alert tests |
| `IAM-G4` | Changes, exceptions, and violations are governed in period | Governance/correction | Reviews, tickets, exceptions, retests |

**Strategy `IAM-S0`:** apply **AND** decomposition across **identify → control → observe → govern**. Branches support the claim within **defined scope**, without claiming out-of-baseline attack paths are eliminated.

### 11.2. Drilling into Prevention

`IAM-G2` can split into:

- `IAM-G2.1`: human admins meet approved strong authentication conditions.
- `IAM-G2.2`: admin privileges are scoped appropriately per least privilege.
- `IAM-G2.3`: privileged sessions across identified access paths have no bypasses outside valid exceptions.
- `IAM-G2.4`: temporary privileges and emergency access are granted/revoked per conditions.

Branch `IAM-G2.3` demands **negative testing** per login/protocol path—not merely "MFA policy exists." Branch `IAM-G2.4` requires reviewing break-glass accounts and actual logins rather than silently excluding them from the population.

### 11.3. Observation Branch Can FAIL Independently

If MFA authentication PASSES yet the SIEM drops events from one cloud account, `IAM-G3` FAILS or turns INCONCLUSIVE depending on specific control criteria and evidence. Under the stated strategy, `IAM-G0` cannot PASS solely on strong prevention.

That is why **claim hierarchies emphasize relationships between controls**, not flat tool lists.

## 12. Binding Each Leaf Claim to Appropriate Evidence

A **leaf claim** is a node not decomposed further in a given argument version; it must carry **evidence or a valid reference to another argument**, never passing by default for lacking children.

| Leaf claim | Direct evidence | Quality checks |
|---|---|---|
| `IAM-G1.1`: complete admin inventory | IAM API export + role graph + reconciled source inventory | Scope, pagination, tenant IDs, snapshot time |
| `IAM-G2.1`: MFA enforced | Effective policy + sign-in logs + negative tests | Right access paths, period, account types |
| `IAM-G2.2`: privileges scoped | Role binding export + `can-i` checks or equivalent | Effective permissions, inheritance, impersonation |
| `IAM-G3.1`: audit events generated | Source audit config + event tests | Event IDs, sources, clocks, required fields |
| `IAM-G3.2`: events forwarded | Collector/SIEM records + pipeline health | Drops, parse errors, lag, missing sources |
| `IAM-G4.1`: access reviews operational | In-period access review tickets + sample checks | Complete population, approval evidence |
| `IAM-G4.2`: exceptions managed | Exception register + approvals + expiry + tests | Scope, authority, monitoring, overdue items |

**Never swap one evidence type for another without revisiting the argument.** An ISO certificate does not verify customer-configured tenant IAM; a policy PDF does not prove full-period operation; one log screenshot does not prove full-source pipeline coverage.

If a node is **unresolved/undeveloped**, keep its status explicit rather than plugging the gap with "this part surely works."

## 13. Decomposition Sufficiency: Checking for Reasoning Gaps

A **reasoning gap** occurs when evidence and subclaims look valid yet **fail to entail the parent claim**.

Example:

- `G1`: database encryption at rest enabled.
- `G2`: API enforces TLS.
- `G0`: customer data cannot be read unauthorizedly.

Both subclaims may PASS while the parent claim **remains unproven**, missing access control, IAM role governance, key management, logging, backups, and outbound data flows.

To catch reasoning gaps, ask:

1. Assuming every child node PASSES, construct a **counterexample** where the parent claim still fails.
2. List missing dependent conditions: account scope, data flows, third parties, identities, privileged admins.
3. Check whether child claims address only **design** while the parent claims **operation**.
4. Check whether a branch claims "all systems" while its denominator comes from an incomplete scanner list.
5. Check whether subclaims share a single dependency whose failure breaks all evidence simultaneously.
6. Upon finding a counterexample, **revise the strategy/hierarchy**—do not just attach more screenshots.

**Counterexample:** the database is encrypted, yet an application support role holds plaintext export permissions over all records without business need. The flaw lies not in encryption, but in **a top-level argument omitting data-export authorization**.

## 14. Keeping Assumptions, Contexts, and Justifications Visible

A claim holds only **under specific conditions**. Hiding assumptions tricks readers into believing assurance spans further than reality.

| Type | Example | Governance |
|---|---|---|
| **Context** | Service v3, production tenant IDs, audit period | Version, source, and effective date |
| **Assumption** | IAM inventory system is authoritative for admin roles | Owner confirmation, periodic checks/reconciliation |
| **Justification** | Split across prevent, detect, respond because threat model requires all three | Threat-model/risk rationale |
| **External dependency** | Cloud provider secures hypervisor layer | Shared-responsibility mapping, vendor evidence |
| **Scope limitation** | Excludes legacy integration slated for planned retirement | Finding/exception and impact on top-level claim |

**Material assumptions can become subclaims.** If inventory completeness is decisive, do not leave "inventory is authoritative" as an unchecked assumption forever. Create a subclaim verifying inventory reconciliation against resource/role graphs and update workflows.

For **third-party assurance**, vendor reports apply only when service/region/period/control scope match; customer-side **Complementary User Entity Controls (CUECs)** need separate evidence where required.

## 15. Defeaters: Actively Seeking What Could Falsify the Claim

A **Defeater** is a condition, piece of evidence, or argument capable of **refuting, weakening, or casting doubt** on a claim or link in an assurance case.

MFA claim examples:

- A legacy authentication path still lets admins log in without MFA.
- An unapproved break-glass account lacks required safeguards.
- A conditional-access policy excludes an entire group unintentionally.
- Logs could not be collected from one tenant, leaving period enforcement unknown.
- An identity provider fallback behavior went untested in negative tests.

Not every defeater triggers immediate FAIL: some are **verified counterexamples**, some **plausible but untested**, and some **mitigated** pending evidence.

| Defeater status | Meaning | Handling |
|---|---|---|
| **OPEN – verified** | Confirmed counterevidence breaking linked claim | Finding, FAIL, containment, and retest |
| **OPEN – plausible** | Reasonable breakdown path not yet evaluated | Threat analysis, tests, disclose uncertainty |
| **MITIGATED – evidence pending** | Fix built yet effectiveness unverified | Keep open or require test before closure |
| **CLOSED – verified** | Counterevidence resolved in scope with fresh evidence | Retain history, rationale, and reviewer |
| **OUT OF SCOPE – approved** | Outside claim scope with approved boundary | Never mask out-of-bounds risk to initial goal |

**Ask "what would prove us wrong?" before selecting samples**, avoiding cherry-picking easy-to-pass checks.

## 16. Evidence Quality and Per-Claim Confidence

An evidence record can be **properly formatted** yet unfit to support a claim.

| Attribute | Question | Risk indicator |
|---|---|---|
| **Relevance** | Matches target subject, control, and assertion? | Backup evidence cited to prove MFA |
| **Scope/completeness** | Matches population, accounts, regions, and period? | New tenant added yet missing from report |
| **Accuracy** | Fields, identities, timestamps, units interpreted rightly? | Timezone mismatch or parser misreading |
| **Freshness** | Still represents evaluated state? | Pulled prior to major migration |
| **Provenance** | Source, collector, permissions, query, and version known? | CSV lacking source metadata |
| **Integrity** | Artifact protected from unauthorized edits? | Manifest and file editable with identical permissions |
| **Reproducibility** | Can measurements or raw checks be reproduced? | Dashboard image missing filters |
| **Independence** | Truly independent sources or shared pipeline? | Two dashboards reading one faulty collector |
| **Confidentiality** | Does collecting/storing evidence create new exposure? | Logs holding secrets/PII shared broadly |

**Two separate statements:** "evidence qualified" and "claim passed." High-quality evidence can prove **FAIL**; missing quality evidence typically yields **INCONCLUSIVE**, not PASS.

Checksums detect file edits when manifests are protected; checksums do not prove source events happened or collectors used accurate filters. For critical audits, keep artifact ID, source metadata, identity, UTC timestamps, access history, and redaction rules.

## 17. Claim Coverage: Pretty Trees with Empty Branches

Claim hierarchy quality depends on **what the tree actually covers**. Measure across dimensions:

| Coverage | Right denominator | Meaning |
|---|---|---|
| **Requirement coverage** | Total in-scope requirements | Which requirements map to claims/controls? |
| **Risk scenario coverage** | Approved threat/risk scenarios | Which priority risks have arguments? |
| **Claim development coverage** | All leaf claims needing evidence | How many leaf claims have valid checks? |
| **Evidence qualification coverage** | Claims/assets/periods needing proof | How much has quality-verified evidence? |
| **Tested behavior coverage** | Behaviors/scenarios needing tests | How many behaviors were tested in scope? |
| **Dependency coverage** | Critical dependencies identified | Were IAM/KMS/vendors/collectors/DR checked? |

Example: a tree has **20 leaf claims**, 16 hold valid evidence—14 PASS, 2 FAIL—and 4 remain untested. Then:

- **Evidence-qualified leaf coverage:** `16/20 = 80%`.
- **Pass rate on qualified set:** `14/16 = 87.5%`.
- **Verified PASS share across all leaf claims:** `14/20 = 70%`.
- **Overall status:** cannot report "87.5% top-level assurance PASS" when AND logic has 2 failing and 4 untested subclaims.

Aggregate metrics help only when **unit, scope, weighting, and combination logic** are disclosed. For mandatory conditions, never let a shiny percentage obscure a critical FAIL.

## 18. Sampling and Evidence Representativeness

A leaf claim may say "all admin privilege changes have approvals" while evidence consists of 10 pre-picked tickets. You must know the population and selection method.

### Workflow for Binding Samples to Claims

1. Establish an **independent population** of all events/assets/identities in scope and period.
2. Fix the unit: one admin change, one user, one session, or one ticket—never mix units.
3. Pick risk-aligned sampling: full population, random, stratified, or targeted high-risk.
4. Record query, method, sample size, timeframe, exclusions, and pick samples blind to results where possible.
5. Retain FAIL, timeout, and missing-data samples; never swap failing items for easy ones.
6. State generalization bounds: a targeted sample does not randomly represent the whole population.
7. Upon finding a counterexample, update claims and findings, and consider expanding checks to find root cause.

**One verified violation can refute a universal claim** ("all changes are approved"), whereas 10 passing samples do not necessarily prove all 10,000 changes complied.

### Sample Design Belongs Inside the Strategy

If a subclaim relies on sample statistics, the argument must justify why the sample is suitable alongside tolerance/acceptance bounds—never merely attach a table and act as if the entire population was inspected.

## 19. Confidence in Evidence vs. Truth of a Claim

Two separate judgments apply:

- **Claim result:** PASS, FAIL, INCONCLUSIVE against defined criteria.
- **Confidence in assessment:** trust in the evaluation based on evidence quality, coverage, independence, and uncertainty.

Never equate "high confidence" with "PASS": you can have **high confidence** that a claim FAILED because a negative test reproduced a bypass. Conversely, "PASS in one staging test" may offer only limited confidence for production.

| Claim result | Confidence | Interpretation |
|---|---|---|
| PASS | High in scope | Strong evidence covers tested conditions |
| PASS | Limited | May require narrowing claim or adding tests; never extrapolate to all failure modes |
| FAIL | High | Clear violation evidence; remediation required |
| FAIL | Limited | Violation indicators need source/method check to rule out false positives |
| INCONCLUSIVE | N/A or low | Insufficient basis for control conclusion |
| NOT_APPLICABLE | Needs applicability evidence | Must prove why target sits outside scope |

Never invent "99% confidence" without a valid statistical/quantitative model. If using internal scores, publish rubrics, hard gates, and critical-subclaim failure rules.

## 20. Rules for Rolling Up Status from Leaves to Root

When a hierarchy has **mandatory AND branches**, apply these conservative rules—provided **strategy sufficiency and assumptions hold**:

| Mandatory subclaim states | Suggested parent outcome | Notes |
|---|---|---|
| All PASS, valid strategy/evidence | May PASS within scope | Check reasoning gaps and defeaters first |
| At least one verified FAIL | FAIL | Simultaneously record any un-evidenced branches |
| Zero FAIL, at least one INCONCLUSIVE | INCONCLUSIVE | Must not infer PASS |
| Valid in-scope N/A | Re-evaluate strategy/scope | N/A never counts as PASS |
| Material assumption invalidated | Reassess; typically INCONCLUSIVE or FAIL depending on claim | Do not merely re-sum status badges |

**Under OR:** one PASS branch supports the parent only if alternatives **are truly approved as sufficient for the exact same objective**; never abuse OR to dodge a mandatory control.

### Illustrative Pseudocode

```text
evaluate(parent):
    if strategy_not_justified or scope_unverified:
        return INCONCLUSIVE with argument_gap

    if critical_assumption_invalid:
        return reevaluate_parent_with_assumption_finding

    children = applicable_mandatory_subclaims(parent)

    if parent.strategy == AND:
        if any(child.status == FAIL for child in children):
            return FAIL with failing_children_and_unknowns
        if any(child.status == INCONCLUSIVE for child in children):
            return INCONCLUSIVE with missing_evidence
        if all(child.status == PASS for child in children)
           and defeaters_resolved and evidence_is_qualified:
            return PASS
        return INCONCLUSIVE

    if parent.strategy == OR:
        if alternatives_are_approved_and_equivalent
           and any(branch_is_proven_sufficient for branch in children):
            return PASS with selected_branch_and_limitations
        if all(branch_is_disproven for branch in children):
            return FAIL
        return INCONCLUSIVE
```

This is **pedagogical logic**, not an automated standard rule engine. When an assumption fails, weigh **specific impact** before choosing FAIL/INCONCLUSIVE; claims carrying direct counterevidence can FAIL independently.

## 21. A YAML Schema for Auditable Claim Hierarchies

The data model should separate **claim definition**, **decomposition argument**, **evidence**, and **assessment status**; otherwise historical conclusions get overwritten when baselines shift.

```yaml
assurance_case_id: ac-privileged-access-20261128
version: "1.0"
service: SECURITY_SECURITY_ASSURANCE
top_claim:
  claim_id: IAM-G0
  text: "Scoped production administrative access is adequately controlled"
  scope:
    environments: [production]
    tenant_ids: [prod-a, prod-b]
    principal_types: [interactive-human-admin]
    period: "2026-11-01/2026-11-28"
  requirement_refs: [IAM-BASELINE-v4]
  risk_refs: [RISK-PRIV-ACCESS]
  owner: security-architecture
  strategy:
    id: IAM-S0
    type: AND
    rationale: "Complete population, prevention, observation, and governance are all required"
    child_claim_ids: [IAM-G1, IAM-G2, IAM-G3, IAM-G4]
  context_refs: [IAM-C0]
  assumptions: [IAM-A1]
  defeaters: [IAM-D1]
claims:
  - claim_id: IAM-G1
    text: "Administrative identities and paths in scope are identified"
    owner: identity-platform
    acceptance_criteria:
      - "Authoritative population reconciled with cloud role assignments"
    evidence_refs: [EV-INV-001, EV-ROLE-002]
  - claim_id: IAM-G2
    text: "Approved MFA and privilege controls are enforced"
    owner: identity-security
    acceptance_criteria:
      - "No unauthorized bypass on approved negative tests"
    evidence_refs: [EV-POLICY-003, EV-TEST-004]
  - claim_id: IAM-G3
    text: "Privileged access and changes are observable"
    owner: detection-engineering
    evidence_refs: [EV-AUDIT-005, EV-PIPELINE-006]
  - claim_id: IAM-G4
    text: "Changes and exceptions are governed and corrected"
    owner: iam-governance
    evidence_refs: [EV-REVIEW-007, EV-EXCEPTIONS-008]
assessment:
  assessed_at_utc: "2026-11-28T05:00:00Z"
  evaluator_version: claim-evaluator-v2
  child_results:
    IAM-G1: PASS
    IAM-G2: FAIL
    IAM-G3: INCONCLUSIVE
    IAM-G4: PASS
  top_claim_result: FAIL
  reasoning: "MFA bypass confirmed; one audit source lacks valid coverage"
  finding_refs: [FIND-IAM-021, EV-GAP-006]
  confidence: "High in verified bypass, limited for full audit coverage"
```

**This is simulated data.** A YAML file is only storage syntax; it does not turn `top_claim_result: FAIL` into an independent audit without real artifacts. Production systems must verify every referenced ID exists, zero invalid cycles occur, strategies stay consistent, and evidence carries provenance, periods, hashes/manifests, and access controls.

### Separating Reusable Cases from Current Assessments

A claim structure can carry over across periods, yet `assessment` needs **per-period snapshots/versions**. Never overwrite last month's `PASS` with this month's `FAIL`; store **status history** to track drift and impact windows.

## 22. Managing Shared Assumptions and Dependencies Across Cases

In large environments, multiple claims share prerequisites: inventory, KMS, cloud identity, logging, time sync, or vendors. Copying subclaims across trees without version links invites one tree to show FAIL while another stays PASS.

Safeguards:

- Maintain a **claim registry** with IDs, versions, owners, scopes, dependencies, last reviewed, and evidence refs.
- Use **away goals/references** to reuse arguments only when scopes truly align.
- Inspect **shared assumptions** capable of triggering common-mode failures.
- When dependencies shift, identify parent claims needing re-evaluation.
- Prevent cycles like `G1 → G2 → G1` as if two claims proved each other.
- Avoid reusing stale evidence across versions/tenants without applicability checks.

For instance, "backups can restore" depends on **KMS key readiness**; revoking a KMS key simultaneously impacts RPO, DR, and business continuity claims. Dependency graphs must highlight every claim needing review.

## 23. Traceability from Requirements, Risks, and Controls to Nodes

A claim hierarchy must not drift apart from operational reality. Every leaf or major branch needs traceability.

| Traceability direction | Question | Tool/record |
|---|---|---|
| **Risk → Claim** | Which risk does this argument address? | Threat model/risk register |
| **Requirement → Claim** | Which mandatory conditions apply in scope? | Baseline, policy, contract clause |
| **Claim → Control** | Which mechanisms fulfill the assertion? | Control framework, config/runbooks |
| **Claim → Test** | Which check can falsify/support the claim? | Test plan, negative tests, sampling |
| **Test → Evidence** | Which raw data from which source? | Test run ID, event/asset IDs, manifest |
| **Evidence → Decision** | Why PASS/FAIL/INCONCLUSIVE? | Evaluator version, rationale, reviewer |
| **Finding → Retest** | How were gaps fixed and re-verified? | Tickets, change IDs, before/after evidence |
| **Change → Impacted claims** | When does old assurance expire? | CI/CD, asset inventory, change alerts |

**Bidirectional traceability** helps: trace from a security requirement to supporting claims, and from an evidence artifact to every claim relying on it. When an artifact turns out bad or expired, pinpoint **every impacted conclusion**.

## 24. Evidence Integrity and Provenance in a Claim Tree

A claim tree cites diverse artifacts: architecture designs, config exports, logs, tickets, DR results, third-party reports. Distinguish **data origin** from **file storage location**.

Recommended metadata:

| Field | Meaning |
|---|---|
| `evidence_id` | Stable ID |
| `source_system` / `source_resource_id` | Originating system and object |
| `collector_identity` / `method_version` | Who/what collected and by which method |
| `collected_at_utc` / `event_at_utc` | Collection and event timestamps |
| `assessment_period` | Covered period for conclusions |
| `query/filter`, `pagination` | How collected records were selected |
| `raw_ref` / `derived_ref` | Separates raw source from processed output |
| `hash_algorithm` / `manifest_ref` | Conditional integrity verification |
| `access_classification` / `retention` | Protection and lifecycle |
| `limitations` / `quality_status` | Unverified or weaker portions |

**File hashes do not verify content truth.** A cleanly hashed screenshot built on wrong filters still fails to support a claim. High-quality evidence requires **provenance, coverage, accuracy, integrity, and sound methods**.

## 25. Full Counterexample: Three Subclaims PASS Yet Top Claim Still Fails

Suppose a PII-handling architecture asserts:

> `DATA-G0`: "User profile data is accessed solely by authorized principals in production."

The author initially decomposes into:

- `DATA-G1`: storage encryption at rest enabled — PASS.
- `DATA-G2`: client-to-server TLS enforced — PASS.
- `DATA-G3`: secrets stored in secret manager — PASS.

**Counterexample:** an application support account holds permissions to read every profile with zero business justification and zero auditing—all three subclaims still PASS. Thus **the strategy is insufficient** to support `DATA-G0`.

The tree needs additions or restructuring:

| Required subclaim | Appropriate evidence |
|---|---|
| **Identity authorization** – all data access paths enforce effective permissions | RBAC/ABAC policies, access tests, row-level authorization |
| **Privileged access governance** – support/admin rights justified and bounded | JIT approvals, role reviews, expiry |
| **Key management** – keys usable only by right principals | KMS grants, access logs, rotation controls |
| **Data flow coverage** – APIs, backups, exports, and third parties in scope | Data-flow mapping, export tests, vendor assurance |
| **Monitoring/response** – anomalous reads logged and triaged | Audit events, detection tests, case records |
| **Retention/deletion** – data does not persist outside approved scope | Retention configs, deletion tests |

**Lesson:** whenever all child subclaims PASS yet a plausible in-scope counterexample refutes the parent claim, that is an **argument flaw**, not merely a missing test. Fix the hierarchy and strategy.

## 26. Quantitative Scenario: One MFA Bypass Reshapes the Root

Suppose `IAM-G0` requires **all interactive admin principals** across two production tenants to meet the MFA baseline. Authoritative inventory counts 50 principals:

- 48 principals carry valid enforcement evidence → **PASS**.
- One principal has a negative test confirming legacy login **bypasses MFA** → **FAIL**.
- One principal lacks evidence because the collector lacked permissions → **INCONCLUSIVE**.

**Population breakdown:**

| Metric | Formula | Result |
|---|---:|---:|
| Verified PASS share | 48/50 | 96% |
| Qualified assessment coverage | (48 + 1)/50 | 98% |
| Known FAIL | 1/50 | 2% |
| INCONCLUSIVE | 1/50 | 2% |
| Parent enforcement claim (AND/"all") | At least one verified bypass | **FAIL** |

Never report "98% compliance" when 98% is **assessment coverage** inclusive of a FAIL. Even 96% fails to satisfy a universal top-level claim. One verified bypass refutes "all admins require MFA" in scope.

If `IAM-G3` on audit coverage is also INCONCLUSIVE because one tenant lacks an event source, `IAM-G0` should report **FAIL (confirmed bypass) + audit evidence gap open**, never hiding gaps behind one percentage.

### Verifiable Remediation Steps

1. Inspect which legacy login paths are permitted; contain impact safely.
2. Fix policy/selectors or block legacy authentication per approved change process.
3. Re-run negative tests with test principals, preserving source sign-in events and decisions.
4. Reconcile full admin population against effective enforcement, including valid break-glass exceptions.
5. Restore collector permissions and retrieve the missing tenant.
6. Update leaf claims, evidence IDs, findings, retest timestamps, and re-evaluate root only after all mandatory conditions have sufficient backing.

Never close findings solely because an owner edited config; verify **the bypass path no longer works** and introduced no regressions elsewhere.

## 27. Claim Hierarchies and the Change Lifecycle

An assurance case once valid can go stale after:

- Adding cloud accounts/regions/tenants or new sensitive data.
- Changing identity architecture, auth policies, secrets, or KMS.
- Changing vendors/subprocessors, processing locations, and shared responsibility.
- Updating requirements, baselines, or risk-acceptance criteria.
- Modifying code, parsers, event schemas, CI/CD, or deployment configs.
- New incidents, bypasses, vulnerabilities, or audit exceptions.
- Evidence expiry, collector outages, or non-representative sampling.

### Claim Statuses Over Time

Track at minimum:

- `DRAFT`: claim/strategy under construction, no conclusion.
- `UNDER_REVIEW`: evaluating logic, scope, and artifacts.
- `SUPPORTED` / `PASS`: meets criteria in scope with valid evidence.
- `NOT_SUPPORTED` / `FAIL`: counterevidence exists or mandatory conditions fail.
- `INCONCLUSIVE`: insufficient data to decide.
- `SUPERSEDED`: replaced by another version; retain history.
- `REASSESSMENT_REQUIRED`: changes invalidate prior assessment.

Exact status names vary by organization. **Never conflate** document workflow status with security claim status: a document marked "Approved" does not automatically pass the security claims inside it.

## 28. Common Reasoning Anti-Patterns

| Anti-pattern | Why flawed | Fix |
|---|---|---|
| **Overbroad top claim** | Unclear what must be proven | Bound assets, threats, period, and baseline |
| **Splitting by tool names** | "Has SIEM, has WAF" does not assure objectives | Split by proof obligations and threat paths |
| **Leaf without evidence** | Claim stays an empty promise | Attach tests/records or mark undeveloped |
| **Policy = operating effectiveness** | Confuses design with actual runtime behavior | Add effective config and runtime tests |
| **Treating AND as an average** | Masks critical subclaim FAILs | Enforce hard gates in combination logic |
| **Arbitrary OR** | Non-equivalent controls treated as substitutes | Require justification for alternative controls |
| **Universal "all" from tiny sample** | Generalizes past data | Disclose population, sample, and limits |
| **Unclear scope/period** | Unclear what evidence covers | Bind IDs, dates, baselines |
| **Hidden shared assumptions** | One fault breaks multiple conclusions | Maintain dependency and assumption registers |
| **Ignoring defeaters** | Pretty tree masking live bypasses | Counterargument reviews + negative tests |
| **Marking missing evidence PASS** | Creates false assurance | Mark INCONCLUSIVE + follow up |
| **Marking missing evidence FAIL for all controls** | Ungrounded assertion | Separate collection gaps from control violations |
| **Reusing out-of-scope vendor reports** | Fails to support target system | Verify product, period, exceptions, CUECs |
| **One artifact supporting every claim** | Skips relevance and independence checks | Map claim-specific evidence |
| **Updating evidence without updating claims** | Leaves assurance case stale | Change-impact mapping and reassessment |
| **Closing findings on "Fixed" tickets** | Lacks retest | Re-run failed path and archive evidence |
| **Hiding exceptions under N/A** | Hides residual risk | Track time-bound accepted exceptions separately |
| **Counting PASS nodes as sole KPI** | Ignores severity/coverage/reasoning gaps | Multi-dimensional scorecards and reviews |

## 29. Exercise: Build a Claim Hierarchy for Cloud Key Management

**Hypothetical context:** an online learning system stores encrypted learner outcomes and customer data. Services run across two production cloud accounts with cross-region backups and KMS. Data owners mandate **preventing unauthorized plaintext access and ensuring recoverability within approved targets**.

Engineering submits these artifacts:

- Database IaC declaring encryption at rest.
- An IAM snapshot showing the current key policy lets the application role use KMS.
- Daily backup job success reports, **no restore tests** in the standby region.
- An alert rule for privileged key policy changes, lacking end-to-end alert delivery tests.
- Service account list from one cloud account, missing the second account.
- A vendor report covering cloud provider controls, unclear on customer-side key policy duties.

### Tasks

1. Write a **scoped, testable top-level claim**—or split into two top claims if confidentiality and recoverability need distinct logic.
2. Select an **AND** decomposition spanning data flow, IAM, KMS, backups, operations, monitoring, and governance; explain why it covers risks.
3. Write at least **8 subclaims/leaf claims**, each with ID, owner, acceptance criteria, and expected evidence.
4. Identify **contexts, assumptions, dependencies, and defeaters**; include safe counter-checks for at least two defeaters.
5. Distinguish having encryption config from proving effective key usage and absence of unauthorized plaintext paths.
6. Assign **PASS/FAIL/INCONCLUSIVE** to subclaims strictly from provided evidence—do not invent missing data.
7. Identify **reasoning gaps** if the tree stops at "encrypted" and "backup enabled."
8. Design a **recovery test** incorporating transaction watermarks, DR-site KMS permissions, and data consistency checks for RPO.
9. Propose an **evidence register, integrity manifest, reviewer, and retest strategy**.
10. Write a crisp assurance conclusion: what is supported, what remains unproven, and prioritized next actions.

### Self-Check Questions

- Why do passing subclaims not automatically entail a passing top claim?
- How do strategies differ from evidence and remediation plans?
- When should you decompose with AND vs. OR?
- Which GSN elements capture context and assumptions?
- Why is a "policy enabled" screenshot insufficient for operating effectiveness?
- What separates a verified counterexample from a hypothesized defeater?
- Why can "1 verified bypass" refute a claim using the quantifier "all"?
- Does 90% leaf-evidence coverage mean 90% system compliance?
- If multiple claims depend on one cloud KMS, what dependency governance is needed?
- When changing vendors or IAM baselines, what happens to old assurance cases?

## 30. Pre-Acceptance Review Checklist for a Claim Hierarchy

An assurance case should inform decisions only when reviewers can verify:

- [ ] **Clear top claim:** subject, security objective, threat/failure model, period, baseline, and limits.
- [ ] **Justified strategy:** decomposition rationale, valid AND/OR logic, mandatory conditions, and alternatives.
- [ ] **No obvious reasoning gaps:** searched for in-scope counterexamples even when subclaims could PASS.
- [ ] **Leaf nodes backed by tests/evidence:** claim IDs, owners, acceptance criteria, raw refs, and provenance.
- [ ] **Clear scope and population:** tenants/accounts/regions, subject types, data flows, periods, and exclusions.
- [ ] **Governed assumptions/dependencies:** authoritative inventories, shared vendor controls, IAM/KMS/log pipelines, change impacts.
- [ ] **Addressed defeaters:** known counterevidence, plausible untested paths, and mitigation/retest outcomes.
- [ ] **Qualified evidence:** relevance, completeness, accuracy, freshness, integrity, reproducibility, and independence where needed.
- [ ] **Unvarnished conclusions:** per-claim PASS/FAIL/INCONCLUSIVE preserving missing data and critical FAILs.
- [ ] **Risk/exceptions separated from measurements:** authorized, time-bound acceptances never convert FAIL to PASS.
- [ ] **Findings linked to retests:** owners, priorities, change evidence, negative tests, and closure reviews.
- [ ] **Versioning and continuous assurance:** claim/evaluator/baseline versions, period-bound artifacts, re-evaluation triggers.
- [ ] **Evidence security:** zero stored tokens/private keys; least-privilege access, retention, and risk-aligned chain of custody.

**Claim hierarchies form the argumentative skeleton of an assurance case.** Their value lies not in sprawling box-and-arrow diagrams, but in pinpointing **exactly which conditions, reasoning, evidence, and boundaries support a security claim**. Under-evidenced claims must stay marked insufficient; verified counterevidence must change conclusions; and every fix must loop back to the same claim tree for retesting. That is how security assurance becomes **auditable, explainable, and continuously maintained across development and operations**.
