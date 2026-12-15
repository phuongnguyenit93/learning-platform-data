# Claims in an Assurance Case: Scoped and Provable Assurance Statements

## 1. What Is a Claim?

In an **assurance case**, a **claim** is a **statement that an organization seeks to assert and must support with structured reasoning and appropriate evidence**. A claim typically expresses a property of a system, control, process, or outcome that assessors need justified confidence in, for example:

> "Administrative access to in-scope production systems was controlled in accordance with approved security requirements during the assessment period."

This statement is an **assertion requiring proof**, not a verified conclusion. To serve as a useful part of an assurance case, a claim must have boundaries, context, evaluation criteria, and an argumentative path leading to evidence. A statement like "the system is 100% secure" is virtually unverifiable: it specifies no threat model, system, timeframe, or assurance level.

In the **Assurance case** chapter of the **SECURITY_SECURITY_ASSURANCE** module, learners build an **evidence-based approach to evaluating whether a system meets security objectives**, spanning risk analysis, requirements, security controls, testing, audits, and finding remediation. **The claim is the central unit of an assurance conclusion**: verification targets must be stated clearly, supporting evidence linked, and remaining limitations disclosed transparently.

After completing this lesson, learners can:

- Distinguish claims, requirements, controls, arguments, evidence, assumptions, and conclusions.
- Write claims with clear **subject, property, scope, timeframe, conditions, and conclusion strength**.
- Decompose a top-level claim into independently assessable subclaims and build linking arguments.
- Identify **unsupported claims, insufficient evidence, flawed assumptions, counterevidence, and circular reasoning**.
- Use claims as the traceability spine in a continuous security assurance program.

## 2. What Is an Assurance Case and Where Does a Claim Fit?

An **assurance case** is a structured set of arguments and evidence supporting one or more conclusions that an evaluated target satisfies a defined set of properties or objectives under specified conditions. The target may be a product, system, architecture, operational process, cloud service, or set of security controls.

Its three core elements are commonly described as **Claim – Argument – Evidence (CAE)**:

| Element | Question | Example |
|---|---|---|
| **Claim** | What do we want to conclude? | "Production admin access is controlled per requirements" |
| **Argument** | Why are the underlying facts sufficient to support the claim? | "Controls span authentication, approval, least privilege, monitoring, and exception management; each verified within scope" |
| **Evidence** | Which concrete verification artifacts exist? | Role inventory, policy export, approval logs, privilege-grant tests, and exception reviews |

A simple diagram:

```mermaid
flowchart TD
    C0["CLAIM: Production admin access is controlled"]
    A0["ARGUMENT: Decompose across necessary control measures"]
    C1["SUBCLAIM: Identities and authentication are managed"]
    C2["SUBCLAIM: Privilege grants are approved"]
    C3["SUBCLAIM: Activity is logged and responded to"]
    E1["EVIDENCE: IAM export, MFA policy, tests"]
    E2["EVIDENCE: Approvals + grant events"]
    E3["EVIDENCE: Logging coverage, alert/case tests"]
    C0 --> A0
    A0 --> C1
    A0 --> C2
    A0 --> C3
    C1 --> E1
    C2 --> E2
    C3 --> E3
```

Arrows in the diagram indicate **argumentative support relationships**, not data flow, execution order, or mathematical proof. Evidence may validate one subclaim partially without proving the root claim if gaps persist elsewhere.

**What separates an assurance case from a checklist** is explaining *why* the facts together suffice to support the conclusion within a defined context and assumptions. A disconnected folder of config files does not constitute an argument.

## 3. How Claims Differ from Requirements, Risks, Controls, and Evidence

A typical assurance chain:

| Concept | Role | Administrative access example |
|---|---|---|
| **Risk / threat** | What must be mitigated or controlled | Attacker compromises an admin account and alters configuration |
| **Security objective** | Desired security outcome | Only authorized principals exercise administrative privileges |
| **Requirement** | Specific mandated condition to achieve objective | Normal grants must be approved prior to provisioning |
| **Control** | Organizational/technical measure enforcing requirement | IAM workflow, role policy, audit logging |
| **Claim** | Assertion of compliance/satisfaction state being made | All in-scope grants during the period followed control rules |
| **Argument** | Reasoning from requirement, implementation, and evidence to claim | Independently reconcile grant population against approvals and emergency paths |
| **Evidence** | Documents, events, or test outputs checking actual behavior | All IAM grant events, approval timestamps, and exceptions |
| **Finding** | Discrepancy or limitation uncovered | Two grants lacked approval or evidence |
| **Conclusion** | Reviewed judgment with scope and limitations | Claim only partially supported; remediation and retest required |

Requirements are prescriptive (*must be done*); claims are evaluative (*is/was satisfied*). Both may use similar wording while differing in timing and logical status. For example:

- **Requirement:** "Transaction data backups must meet a 5-minute RPO."
- **Claim:** "Across tested DR scenarios in scope, transaction data recovery points lag by no more than 5 minutes."
- **Evidence:** consistent-point restore results, operation logs, outage simulation timestamps, and reconciliation.

If a drill yields an 8-minute lag, **the requirement stays unchanged** while **the claim is unsupported** for that scenario. Do not rewrite the claim to "backup succeeded" and report RPO compliance.

## 4. Common Types of Claims

| Type | Assertion level | Example |
|---|---|---|
| **Top-level claim** | Primary assurance conclusion for a system or objective | "Service X meets approved security objectives within scope and period" |
| **Intermediate/subclaim** | A condition or aspect group supporting a higher claim | "Privileged actions are authenticated, approved, and logged" |
| **Leaf claim** | Specific statement directly testable with evidence | "No standard grant lacked valid approval in the verified population" |
| **Process claim** | Assertion about workflows, roles, and control behavior | "P1 incidents are triaged and escalated per procedure" |
| **Product/system claim** | Assertion about technical state or capability | "Database restore achieves committed data point in tested scenario" |
| **Conditional claim** | Holds under specified conditions/assumptions | "When the IdP is available and devices are managed, users cannot log in as admin without required auth" |
| **Negative claim** | Asserts an undesired event did not occur within scope | "No unapproved accounts held admin rights in the inspected snapshot" |
| **Comparative claim** | Evaluates variance against a baseline or criterion | "P1 alert handling latency meets approved targets across test cases" |

**Negative claims** like "no unauthorized access path exists" are especially hard to support unless every access path can be exhaustively enumerated. Usually, reframe them into bounded statements: "across the listed interfaces, roles, and access paths, tests A–B–C found no bypass of approval conditions." That yields a stronger conclusion in **honesty**, even though narrower in scope.

Not every leaf claim has a single direct proof file. Multiple evidence items and composite checks may be needed; what matters is that **the inference method is explained and reviewable**.

## 5. Writing Clear, Falsifiable Claims

A practical template:

> **[Subject/population]** **[achieves property or meets requirement]** **[in environment and timeframe]**, **[per approved criteria/conditions]**, subject to **[disclosed limitations and exceptions]**.

Weak example:

> "Backups are secure and reliable."

Better-scoped example:

> "For transactional databases listed in the approved BIA version, restoration from the isolated vault recovers a consistent state meeting a maximum 15-minute RPO and 2-hour RTO in rehearsed failover scenarios, while restricting backup deletion privileges per the verified design."

The second statement still requires **properly scaled and scenario-matched tests**—it is not true simply because it sounds thorough.

### 5.1. Six Questions Before Accepting a Claim

1. **Subject:** which service, build, tenant, asset set, process, or people are covered?
2. **Property:** which security property or criterion is being asserted?
3. **Boundary:** what is excluded? Any specific environments, regions, account types, or third parties?
4. **Time:** is the claim valid at a point in time, over a period, or continuously under given conditions?
5. **Condition:** which operational assumptions, threat models, configurations, and versions must hold?
6. **Verification:** what evidence would strengthen the claim, and what counterexample would refute it?

A valuable claim must be **falsifiable with appropriate data**. If every test outcome gets interpreted as supporting the claim, the assurance criterion is poorly defined.

### 5.2. Avoiding Four Overstated Claim Patterns

| Weak statement | Problem | Improved framing |
|---|---|---|
| "The system is completely secure." | Unbounded threats, time, and scope | Specify objectives, concrete risks, and environment boundaries |
| "100% of devices are protected." | Undefined population and protection definition | Reference reconciled asset inventory and applied controls |
| "Data can never be lost." | Ignores common failures, corruption, ransomware, RPO | Express recovery capability for tested scenarios |
| "The vendor is compliant." | Omits service, obligations, period, and evidence | Claim specific responsibilities and engagement evidence |

## 6. Claims Have Distinct Identifiers and Statuses

To track across periods, each claim should have minimal metadata:

| Attribute | Role |
|---|---|
| `claim_id` | Stable identifier independent of display title |
| `statement` | Testable assertion text |
| `claim_type` | Top-level, intermediate, leaf, conditional, etc. |
| `scope_ref` | Assets, environment, population, and boundaries |
| `time_window` | Assessment period or point in time |
| `objective_refs` | Linked risks, requirements, and objectives |
| `parent_claims`, `child_claims` | Argument hierarchy links |
| `argument_ref` | Rationale connecting subclaims/evidence for support |
| `assumption_refs`, `context_refs` | Conditions and context |
| `evidence_refs`, `test_refs` | Evidence and verification methods |
| `owner`, `reviewer` | Accountable owner and assessor |
| `status`, `confidence` | Support status and justified confidence level |
| `version`, `effective_at`, `last_reviewed` | Change and validity tracking |
| `defeaters`, `open_findings` | Counterevidence, discrepancies, and unresolved limits |

Possible statuses include **draft, under review, supported, partially supported, unsupported, inconclusive, superseded**. These are governance taxonomy examples, not mandatory states across every notation.

**`supported` does not mean "permanently true"**; it means adequate support exists for the assessed scope, timestamp, and evidence quality. If the environment changes or evidence expires, the status must be revisited.

## 7. Context: Conditions for Interpreting the Assertion Correctly

**Context** supplies terminology, scope, system descriptions, threats, and design decisions needed to understand a claim. A claim "MFA is enabled" can mean very different things depending on:

- Which tenant and which roles count as production privileged?
- Does "MFA enabled" mean configured or **actually enforced** across login paths?
- How are human, service, and emergency identities defined?
- Console, CLI, API, SSO logins, legacy tokens, and bypass paths?
- Which period, IdP version, and policy version?
- Is MFA just an added factor or a stronger policy specifying particular methods?
- Which requirement and threat model is the control addressing?

Context should point to **versioned authoritative artifacts** such as system boundaries, asset inventories, identity models, privileged-role catalogs, and security requirements. Never use a "generic context" to excuse missing evidence.

### 7.1. System Boundary Limits

For instance, a claim may cover **production tenant A**, yet staff can reach production via tenant B or a vendor account. If context omits those paths, the claim might hold in a narrow slice without supporting the broader business objective.

Explicitly document **out-of-scope paths or assets** and analyze the impact of exclusions. An ungoverned scope exclusion does not automatically become risk acceptance.

## 8. Assumptions and Justifications: Not Evidence

An **Assumption** is something treated as true to construct an argument, though it may need checking, monitoring, or assurance from another party. A **Justification** explains why a chosen argument strategy or decomposition is appropriate.

Example:

- **Context:** "Privileged accounts are defined in role catalog version 4."
- **Assumption:** "The role catalog reflects effective administrative privileges in production."
- **Justification:** "Evaluated across authentication, privilege granting, and auditing paths because these three dimensions address distinct stages of privilege-abuse risk."
- **Evidence:** "Comparison of role catalog against IAM export and inherited permissions; period verification logs."

If the role catalog is incomplete, **the assumption fails**, dragging down confidence in the claim. Never treat an unverified assumption as an evidenced leaf claim.

An assumption tracking table:

| Assumption | Owner | Verification method | When violated |
|---|---|---|---|
| Privileged identity catalog is complete | IAM owner | Reconcile role inventory, group memberships, and cloud audit | Expand population, re-test claim |
| Critical logs are not dropped | Logging owner | Check coverage, ingest lag, dropped events | Operational claims may turn inconclusive |
| Test config matches production | SRE/Test owner | Compare versions, topology, policies, and data paths | Restrict inference from tests |
| Vendor honors log commitments | Vendor manager | Review contract/report scope, test exports | Open finding and evaluate compensating controls |

High-impact assumptions need an accountable owner and **monitoring conditions**, especially for long-lived claims.

## 9. Decomposing Top-Level Claims into Subclaims

Decomposition turns a large goal into testable pieces. However, **flawed decomposition creates an illusion of assurance**.

Consider the top-level claim:

> "The order processing system ensures secure resilience per approved objectives."

It may be split into necessary conditions:

- **C1:** Required data and dependencies are identified from the BIA.
- **C2:** Sufficiently fresh recovery points exist and restore consistently.
- **C3:** Infrastructure, IAM, keys, network, and configuration recover within RTO.
- **C4:** Restored copies are protected from threat-model failure modes or attacks.
- **C5:** Business operations and monitoring are verified prior to taking traffic.
- **C6:** Processes exist to handle deviations, exceptions, and failed drill results.

You must explain **why these subclaims are sufficient** for the top-level claim under the threat model and scope. Splitting solely into "database up" and "application up" can miss IAM permissions, queue data, payment reconciliation, and security preconditions.

### 9.1. AND and OR Cannot Be Used Arbitrarily

- **AND decomposition:** every subclaim must be supported to support the parent claim.
- **OR / alternative argument:** at least one suitable strategy under **explicitly defined conditions** can support the claim.
- **Conditional branch:** a branch applies only in specific situations, e.g., emergency access; you must prove cases fall under that branch and satisfy its conditions.

For example, "login is protected by MFA **or** by an unverified OTP code" are not equivalent options. Using OR requires **an obligation permitting alternatives** and an argument proving sufficiency.

### 9.2. Checking Sufficiency and Independence

When reviewing a decomposition, ask:

1. Are **all execution paths** and in-scope subjects covered?
2. Are rare but high-impact cases like break-glass or workload identities omitted?
3. Are subclaims genuinely independent, or do all three rest on one unverified assumption?
4. Does any subclaim merely rephrase the top-level claim in different words?
5. Do evidence items across branches share one source and one blind spot?
6. Can you construct a counterexample making the top claim false even if every current branch "passes"?

If a counterexample exists, **fix the decomposition or narrow the top-level claim** instead of masking the weakness.

## 10. Introductory Goal Structuring Notation (GSN) Structure

**Goal Structuring Notation (GSN)** is a structured way to depict assurance arguments. In GSN, a **Goal** typically holds the claim needing support; a **Strategy** explains the decomposition; **Context**, **Assumption**, and **Justification** supply background and rationale; **Solution** references supporting evidence. GSN notation helps reveal which claims remain unsupported or rely on assumptions.

| GSN element | Role | Example |
|---|---|---|
| **Goal (G)** | Statement needing support | `G0`: Admin privileges are controlled |
| **Strategy (S)** | Reasoning on how to split or address a Goal | `S0`: Split across identity, granting, and monitoring |
| **Context (C)** | Definitions/boundaries clarifying a Goal | `C0`: Tenants and role catalog |
| **Assumption (A)** | Condition assumed for the argument to hold | `A0`: Role catalog is complete |
| **Justification (J)** | Rationale for selecting a Strategy or criterion | `J0`: Branches cover modeled privilege-abuse chain |
| **Solution (Sn)** | Evidence or verification result | `Sn1`: IAM export and tests |

Conceptual example:

```text
G0: Privileged access control objective is satisfied in defined scope
  inContextOf C0: production tenants A/B and period 2026-Q3
  inContextOf A0: privileged-role inventory is complete
  supportedBy S0: argue through identity, grant and monitoring
    supportedBy G1: identities are adequately authenticated
      supportedBy Sn1: identity-policy mapping test evidence
    supportedBy G2: grants follow authorized approval workflow
      supportedBy Sn2: grant population and approval comparison
    supportedBy G3: privileged actions are auditable and triaged
      supportedBy Sn3: log coverage and response exercises
```

This is **structural pseudocode**, not a GSN file ready for tool import. In full notation, node types and links follow strict syntactic rules. Never attach a `Solution` label to an unbacked assertion: **a Solution must reference concrete evidence and reviewable results**.

### 10.1. Claims Without Evidence Yet

A claim may temporarily be marked **undeveloped / unsubstantiated** during design, but it must remain visible with a verification plan. Never paper over gaps with "per industry best practice" if that is not valid evidence for the actual system.

## 11. Argument: Evidence Does Not Leap to a Conclusion on Its Own

An **Argument** is the structured rationale showing evaluators why selected evidence supports a claim. It must bridge requirements, data assumptions, testing methods, and observed results.

Example:

> "During the defined period, we extracted the population of all privileged grants from source audit logs. Each standard grant was matched against a valid approval timestamped before the grant; emergency grants were inspected under a separate workflow. The population was reconciled with cloud and IdP inventories; therefore, test results across the verified set support the privilege-grant control claim within this scope."

Reviewers must scrutinize **the inference steps**:

- Does the IAM audit log capture every grant path, or are there API bypasses?
- Can approvals be backdated or have timestamps altered?
- Is the list of roles classified as privileged complete?
- Do emergency cases have clear definitions, authority, expiry, and post-event review?
- Could missing IDs, delayed logs, or duplicate records skew results?
- Do out-of-scope exclusions render the top-level claim overstated?

The argument must explain why the data suffices, not merely list submitted filenames.

### 11.1. Avoiding Circular Reasoning

Circular example:

- "The system is secure because it passed the security assessment."
- "The security assessment passed because the operations team confirmed the system is secure."

No independent evidence validates the underlying target property. Arguments must connect to **actual tests, defined assessment methods, and data from trustworthy sources**, with reproducible results.

### 11.2. Avoiding Inference from Absence of Signals

"No P1 incidents were detected" **does not prove** "no P1 incidents occurred." Telemetry may be missing, rules inactive, or SOC alerts missed. To support detection claims, inspect **coverage, log source health, rule testing, escalation, and threat-coverage limits**.

## 12. Is the Evidence Enough to Support the Claim?

Many evidence types exist:

| Type | Examples | Common limitations |
|---|---|---|
| **Design artifact** | Threat model, policy, architecture, procedure | Shows intent, not actual runtime state |
| **Configuration artifact** | Policy export, IaC, IAM roles, SIEM rules | May reflect only a single point in time |
| **Operational record** | Audit logs, approvals, tickets, backup runs, triage cases | Must verify population, timeframe, and provenance |
| **Test result** | Integration tests, restore drills, adversary simulation | Supports only tested scope and conditions |
| **Review / independent assessment** | Audit findings, test reviews, vendor assessments | Must inspect scope, period, method, and caveats |
| **Observation/interview** | Operational observation, owner interviews | May lack historical proof and breadth |
| **Metrics** | Coverage, detection latency, RPO/RTO attainment | Denominator, calculation, and source quality govern validity |

A strong evidence item must be **relevant, complete, accurate, timely, reliable, traceable**, and appropriately protected. You need to know who generated it, from which system, when, with what filters, whether scope is full, whether the file was altered, and whether source records can be verified.

A post-export digital signature or hash checks **file integrity from the time recorded**, yet **does not prove the originating source or query logic was right**. Combine authoritative sources, extraction methods, audit trails, and cross-checks.

### 12.1. Design Evidence Around the Claim, Not Vice Versa

A common mistake is grabbing an existing screenshot and tailoring a claim to fit it. A better workflow:

1. Define the claim and falsifiable criteria.
2. List required population, scope, period, and data sources.
3. Design tests checking both passing and failing/negative conditions.
4. Collect evidence under a data contract, preserving queries/filters and versions.
5. Analyze outcomes, record uncertainty, and adjust claim status.
6. If sufficient evidence cannot be obtained, keep **inconclusive** or narrow the claim transparently.

## 13. Population, Sampling, and Claim Coverage

Claims containing **"all"**, **"none"**, or **"continuous"** impose strict demands on **completeness of the observed set**.

Example: "All production admin accounts fall under the approved authentication policy." You must establish:

- Every current account and **any account that held admin privileges during the period**.
- Direct roles, group-inherited privileges, temporary elevation, cross-account/tenant, and break-glass accounts.
- Human, non-human, service, and external identities.
- Console, API, CLI, federation, and long-lived token paths.
- Authoritative IAM sources, export limits, pagination, and missing fields.

If the reviewer's list covers 50 SSO users while omitting 8 service identities and 2 emergency accounts, the claim for **all identities** is unverified.

### 13.1. Illustrating Multi-State Outcomes

A reconciled population contains **64 identities** that held privileged access: **57 human, 6 workload identities, 1 break-glass**. Applying **controls corresponding to each identity type**, illustrative results:

| Type | Population | Sufficient pass evidence | Verified discrepancy | Insufficient evidence |
|---|---:|---:|---:|---:|
| Human | 57 | 56 | 1 | 0 |
| Workload identities | 6 | 5 | 0 | 1 |
| Break-glass | 1 | 1 | 0 | 0 |
| **Total** | **64** | **62** | **1** | **1** |

In this example, **62/64 = 96.875%** of evaluated subjects met their respective criteria. That is a **descriptive rate**—it does not mean "the claim that all identities comply" is true: one **fail** and one **inconclusive** case must be handled individually. If the source objective mandates every subject, 96.875% cannot be converted into a compliant conclusion.

Note: **Human MFA** and **workload-identity authentication controls** differ technically. The top-level claim must frame privileged access governance by identity class rather than forcing a human MFA test onto non-human accounts.

### 13.2. When Using Sampling

Sampling can be a valuable assurance tool when:

- The population has been validated as complete from an appropriate source.
- The sampling method is disclosed: random, risk-based, stratified, or hybrid.
- Error tolerances, coverage, limits, and inference rules are defined.
- High-risk items such as break-glass, policy changes, and exceptions are examined appropriately.

**Passing 20 samples does not prove all 20,000 transactions passed.** Never assert absolutes from samples alone; when using statistical methods, state sampling assumptions and confidence bounds explicitly without inventing assurance percentages.

## 14. Defeaters, Counterevidence, and Unresolved Issues

In assurance practice, a **defeater** is a reason or piece of evidence capable of weakening or refuting the argument supporting a claim. A defeater can be an actual counterexample, a falsified assumption, or an observation boundary that degrades confidence.

Example: the claim "backups suffice to recover from ransomware" faces these defeaters:

| Defeater | Risk to claim | Verification/mitigation |
|---|---|---|
| Backup vault shares production admin permissions | Attacker could delete backup copies too | Verify IAM, separate control planes, test delete denial |
| Recent backups contain malware or altered data | Restore could reinfect environment | Select clean recovery point, test in isolated environment |
| Decryption keys unavailable when primary IAM/KMS fails | Copies exist yet remain unusable | Test key recovery and authorized break-glass |
| Dependent systems fail to recover | Data restores, yet service remains down | End-to-end DR exercise and dependency validation |
| No testing at production scale | Claimed RTO unreliable | Exercise under representative load/volume or state limit |

Distinguish:

- **Counterevidence:** actual evidence demonstrating a failing case.
- **Potential defeater:** plausible scenario that could break the argument, not yet sufficiently tested.
- **Open question:** information missing to decide.
- **Residual risk:** known remaining risk after controls and organizational response.

Not every potential defeater immediately invalidates a claim, yet a claim should not be reported strongly while **material defeaters remain unaddressed or unassessed**. Assign owners, deadlines, and impact on conclusions.

## 15. Confidence: How Should Conclusion Confidence Be Interpreted?

**Confidence** in assurance usually reflects the degree of trust in a claim based on argument quality and evidence. Do not treat labels like `high`, `medium`, or `low` as mathematical probabilities without a valid quantitative methodology.

Consider these dimensions:

1. **Evidence quality:** source, timestamp, completeness, reproducibility.
2. **Argument strength:** is reasoning complete, non-circular, and inclusive of necessary conditions?
3. **Coverage:** are all in-scope assets, data, permissions, and execution paths included?
4. **Validation diversity:** do config checks, operational tests, and independent reviews reinforce each other?
5. **Outstanding defeaters:** what impact do counterevidence or unverified assumptions carry?
6. **Change/freshness:** do data and conclusions still match the current system?

Illustrative qualitative rating:

| Descriptive level | Illustrative conditions |
|---|---|
| **Higher confidence** | Clear scope, reconciled population, tests cover critical conditions, trustworthy evidence, no unresolved major defeaters |
| **Moderate confidence** | Evidence supports most parts, with non-critical assumptions/limits or untested minor variants |
| **Lower confidence** | Incomplete scope, unreliable source data, narrow testing, or unresolved material defeaters |
| **No basis to conclude** | No valid evidence or argument for the asserted property |

These labels are an educational framework; organizations must define their own scales if used in reporting. High-quality evidence within a **narrow scope** must never be phrased as high confidence for a **broader scope**.

## 16. Complete Example: Assurance Case for Privileged Access

Suppose a company evaluates production tenant A over **2026-09-01–2026-11-30 UTC**. The goal is controlling privilege-abuse risk across identity systems and cloud resources.

### 16.1. Top-Level Claim

**G0 — Statement:**

> "Within production tenant A and the stated period, in-scope administrative privilege grants and usage were authenticated, approved, logged, and handled for exceptions in accordance with approved requirements."

**Context:** role catalog, tenant IDs, access control policy, identity classifications, emergency conditions, in-scope access paths.

**Material assumption:** IAM grant logs and the privileged-role inventory suffice to establish the population. This assumption requires **verification**, not mere assertion by the owner.

### 16.2. Subclaims

| ID | Subclaim | Primary evidence | Key defeater |
|---|---|---|---|
| **G1** | Human admin identities enforce policy-compliant authentication | IdP policy export, role mapping, login tests | An API/SSO path bypassing enforcement |
| **G2** | Workload identities and emergency accounts have commensurate controls | Inventory, credential policy, expiry, break-glass tests | Unowned shared credentials |
| **G3** | Every normal grant has valid prior approval | IAM grant population, approval workflow, timestamp tests | Direct grants outside workflow |
| **G4** | Admin activity and permission changes are logged sufficiently for investigation | Log coverage, collection health, historical retrieval tests | Missing log sources or schema drift |
| **G5** | Deviations and exceptions are detected, assigned, and handled | Exception register, cases/tickets, escalation tests | Disabled alerts, cases closed without remediation |

**Argument:** G0 is supported only if G1–G5 are supported **under their applicable conditions**, and the decomposition is shown sufficient for the threat model. There is no G6 claim covering physical intrusion or all software libraries: those risks lie outside this G0.

### 16.3. Test Scenarios

- **Positive:** provision a validly approved admin grant; logs and workflow align; passes.
- **Negative:** simulate an unapproved privilege grant in an authorized environment; preventive control blocks or detective control alerts per approved criteria.
- **Boundary:** approval arrives after grant; allowed only via emergency flow when specific criteria hold.
- **Coverage:** reconcile all role assignments and historical changes, not just users who currently remain admins.
- **Outage:** log collector fails or loses permissions; system must surface telemetry gaps and related claims must not default to pass.
- **Emergency:** activate break-glass account with full audit and post-use review per procedure.

### 16.4. Proper Conclusion When Discrepancies Exist

Suppose there is **1 unapproved grant**, one non-human branch lacks complete evidence, and two log-forwarding failures have no impact assessment. Do not write "G0 passes because 98% of cases complied."

The proper conclusion is: **G3 failed** under tested conditions; **G2 lacks sufficient evidence** for part of the population; **G4 requires a log-gap impact assessment**; therefore **G0 is not fully supported**. Each point gets a finding/assurance limitation, an owner, and a retest plan. Supported parts may be noted, without altering G0 criteria to disguise discrepancies.

## 17. Second Example: Claim for Secure Recovery Capability

An ordering service has **required RPO = 5 minutes**, **required RTO = 2 hours**. Top-level claim:

> "Service order data and processing functions can recover securely within approved RPO/RTO limits for disruption scenarios inside the DR scope."

Four subclaims might be:

1. **Correct data:** backups/transaction logs restore a consistent business state within RPO.
2. **Correct timing:** environment and service regain essential business functions within RTO.
3. **Security:** IAM, secrets, keys, logging, and trusted data-source checks complete before opening traffic.
4. **Operations:** runbooks, owners, capacity, and coordination mechanisms work when the primary production environment or account is lost.

In a hypothetical drill: outage begins at **10:00 UTC**, latest consistent data point is **09:52 UTC**, full order processing returns at **11:40 UTC**.

- **Actual RPO = 8 minutes**, failing the 5-minute requirement.
- **Actual RTO = 1 hour 40 minutes**, meeting the 2-hour requirement.
- If only database restore was tested without IAM/logging or reconciliation, security and business-function claims also **lack sufficient evidence**.

The proper evaluation is **top-level claim not supported**. Results like "backup succeeded," "database started," or "RTO met" do not substitute for remaining conditions.

## 18. Claims About Continuous Monitoring and Validity Over Time

A **point-in-time** claim may hold for one snapshot. **Continuous** or **period-of-time** claims are much stronger:

- **Point-in-time:** "At 12:00 UTC on date T, storage buckets in the verified population had encryption enabled per policy."
- **Period-of-time:** "During the quarter, at no point did in-scope buckets have encryption disabled in violation of policy."
- **Ongoing capability:** "Monitoring detects and handles drift within specified thresholds."

These assertions require different evidence. A screenshot on day T cannot prove every second of the quarter, whereas a current snapshot plus change logs can jointly support a period assessment if **log coverage and reliability** have been verified.

When using automated assurance, determine:

- Scan interval and observation latency.
- Ephemeral assets appearing and disappearing between scans.
- Missing data, API timeouts, schema drift, or expired tokens.
- How unobservable intervals are counted: typically `unknown`, not `pass`.
- Ability to alter evaluators, disable rules, change scope, or add exceptions.
- How conclusions are versioned when policies, IaC, or threat models change.

A dashboard reporting "compliant = 100%" may cover only **assets the scanner successfully reached**. Inspect **the denominator and source quality** before elevating it to a system-wide claim.

## 19. An Assurance Case Is a Living Record: Versioning and Change

Claims do not exist outside time. Triggers requiring review include:

| Trigger | Impact on claim |
|---|---|
| New software release | Config scope, APIs, threat model, or tests may change |
| Added region/cloud account/tenant | New population and access paths lack evidence |
| Changed IAM/IdP, key management, or backup vendor | Assumptions, shared responsibility, and verification mechanisms change |
| New policy/requirement | Acceptance criteria or effective dates shift |
| Real security incident | May produce counterevidence or invalidate assumptions |
| Testing reveals false negative | Detection leaf claim must be revisited |
| Logging/retention change | Historical evidence lost or traceability broken |
| Finding remediated | Requires retest, not merely marking a ticket `done` |
| Evidence expired or superseded | Conclusion may turn stale or inconclusive |

Retain **claim version**, **argument version**, **evidence IDs**, **assessment date**, **system baseline**, **reviewer**, and **condition changes**. Never retroactively edit an old claim to match a new outcome and erase the trail.

### 19.1. Baseline for an Assessment Period

When reporting Q3/2026 conclusions, preserve:

- Statements and requirements effective during the quarter.
- Asset/identity population for the period and corresponding assumptions.
- Policy/control versions and in-period changes.
- Test methods, inputs/outputs, results, and evidence references.
- Findings or limitations existing at conclusion time.

A November configuration snapshot does not prove the environment matched it in September. Likewise, a requirement change effective in December cannot automatically re-grade September behavior without grounds for retroactive application.

## 20. Structured Claim Template in YAML

The following example is a **learning record**, not a direct import format for GSN, SACM, GRC tools, or any mandatory standard. IDs, dates, and criteria are hypothetical.

```yaml
assurance_case_id: AC-PRIV-001
case_version: "1.0"
top_level_claim:
  id: G0
  statement: >
    Privileged access in production tenant A is
    authenticated, authorized and auditable according
    to the approved controls during the stated period.
  status: partially_supported
  claim_type: top_level

scope:
  tenant_ids: [tenant-a]
  environment: production
  interval:
    start_inclusive: "2026-09-01T00:00:00Z"
    end_exclusive: "2026-12-01T00:00:00Z"
  population_sources:
    - privileged-role-catalog
    - iam-role-assignment-history

context:
  requirement_refs:
    - REQ-PRIV-AUTH-01
    - REQ-PRIV-GRANT-02
    - REQ-PRIV-LOG-03
  threat_model_ref: TM-PRIV-2026
  baseline_ref: prod-tenant-a-2026-sep-nov

assumptions:
  - id: A1
    statement: "The privileged role inventory covers all paths."
    validation_ref: TEST-ROLE-COVERAGE
    validation_status: pending

argument:
  id: S0
  type: all_required_subclaims
  rationale: >
    Authentication, authorized privilege grants and
    auditable operations jointly support G0 for scope.
  subclaims:
    - id: G1
      statement: "Human privileged access follows approved authentication controls."
      status: supported
      evidence_refs: [EV-IDP-001, EV-TEST-002]
    - id: G2
      statement: "Privileged grants follow the approved authorization path."
      status: not_supported
      evidence_refs: [EV-IAM-GRANTS-003, EV-APPROVALS-004]
      finding_refs: [FIND-IAM-019]
    - id: G3
      statement: "Privileged actions are logged and investigated as required."
      status: inconclusive
      evidence_refs: [EV-LOG-HEALTH-005]
      finding_refs: [GAP-LOG-006]

review:
  owner: security-assurance
  reviewer: independent-security-reviewer
  assessed_at: "2026-12-05T10:00:00Z"
  next_review_trigger:
    - "Material IAM change"
    - "Control retest"
    - "Important evidence becomes invalid"
  open_defeaters:
    - "Privileged role catalog coverage pending validation"
```

Key takeaways:

- `G0` must not be labeled `supported` when a required subclaim fails or has major uncertainty.
- `EV-...` entries are **references** only; in production systems they must point to evidence with source, period, scope, owner, and appropriate protection.
- `Assumption A1` is unverified and **cannot silently be treated as fact**.
- Claim `status` reflects an assessment judgment, **not an automated build/test outcome**.
- `reviewer` should have independence commensurate with the assurance program's requirements.

## 21. Evaluating a Claim: 8-Step Review Process

A reviewer can apply the following workflow:

1. **Read the statement:** precisely which system, property, scope, timeframe, and assurance level are claimed?
2. **Check grounding:** which requirement, risk assessment, and threat model motivate the claim? Are versions and validity accurate?
3. **Inspect context/assumptions:** are terms, scope, and critical assumptions verified or governed?
4. **Review decomposition:** are subclaims sufficient, non-redundant in form, and inclusive of all execution paths and necessary conditions?
5. **Review argument:** why are subclaims and evidence taken to support the claim? Any circular reasoning or over-inference?
6. **Inspect evidence:** right sources, period, population, collection method, metadata, outcomes, and integrity?
7. **Seek counterevidence:** discrepancies, defects, incidents, failed tests, log gaps, exceptions, or counterexamples weakening the claim?
8. **Conclude and decide:** supported/partially supported/unsupported/inconclusive in what scope; findings, owners, deadlines, and retest plans?

### 21.1. Stress-Test Suite for Claim Robustness

| Review test | Method | Expected outcome |
|---|---|---|
| **Boundary test** | Add an out-of-scope tenant/asset and see if conclusion silently expands | Claim stays bounded to scope or triggers reassessment |
| **Population test** | Look for accounts/privileges created and revoked mid-period | History not missed due to end-of-period snapshot |
| **Negative test** | Simulate a controlled violation | Control/test detects it or exposes clear gap |
| **Missing evidence test** | Drop collector logs or truncate export pagination | Claim turns inconclusive on affected portion |
| **Assumption invalidation** | Simulate a flawed role catalog or inventory hole | Argument flagged for review rather than passing automatically |
| **Defeater review** | Propose a plausible bypass path | Either tested, explicitly excluded, or assigned owner |
| **Freshness test** | Change policy/version after test date | Old evidence does not auto-certify new version |
| **Independent reproducibility** | Another reviewer re-runs query/test from inputs and manifest | Reproduces matching result or explains discrepancy |

## 22. Common Pitfalls When Writing Claims

| Pitfall | Consequence | Remedy |
|---|---|---|
| "100% secure" claim without boundaries | Unfalsifiable and untestable | Specify objective, scope, threat, and period |
| Copying a requirement and marking it "met" | Conclusion lacks testing | Distinguish prescriptive requirement from verified assertion |
| Splitting G0 into overly generic items | Gaps between subclaims | Analyze attack paths/dependencies and necessary conditions |
| Using a screenshot as evidence for "all" cases | Proves neither population nor history | Use authoritative sources, logs, and reconciliation |
| Using an assumption as its own evidence | Circular argument | Verify assumption or narrow conclusion |
| Ignoring counterevidence and exceptions | Failures stay hidden | Record defeaters, open findings, and impact |
| Testing only the happy path | Misses errors, bypasses, and boundary cases | Test negative, outage, boundary, and emergency cases |
| Treating green tool output as full-system compliance | Tools have scope/latency/blind spots | Check coverage, scanner health, and data contracts |
| Saying "compliant" instead of scoped claims | Overreaches obligations and evidence | Cite requirements and evaluate every condition |
| Treating risk acceptance as compliance evidence | Misreports compliance status | Separate residual risk from compliance conclusions |
| Failing to version and track validity | Assessment period cannot be reproduced | Baseline statements, evidence, and tests per period |
| Rewriting claims to match test results | Masks gaps or weakens requirements unapproved | Review changes and preserve audit trail |
| Closing findings because tickets are done | Unclear if control actually works | Retest and update claim status |
| Conflating fail and inconclusive | Either wrong judgment or ignored missing evidence | Record both statuses clearly with next verification steps |

## 23. Practice Lab: Building an Assurance Case for Logging and Incident Triage

**Hypothetical scenario:** an online learning platform runs a production API, administrative accounts, and a centralized log repository. Internal policy mandates logging privileged changes; related alerts must be triaged per approved priority and SLA. The system runs a SIEM, though some new servers may not have collectors attached yet.

Design the assurance case at the claim level:

1. Write **G0** covering the ability to record and handle privileged activities per approved requirements; state **tenants, environment, asset set, and period**.
2. List contexts: role catalog, log sources, severity definitions, on-call schedule, approval workflow, and threat model.
3. Propose **at least three subclaims** for telemetry coverage, detection logic, and alert/case handling. Explain why they are necessary conditions and what remains out of scope.
4. State **one critical assumption** and an independent verification plan, e.g., host inventory completeness.
5. For each subclaim, specify **tests, population, evidence source, pass/fail/inconclusive criteria, and period**.
6. Create two *negative* scenarios: one host stops sending logs and one P1 alert loses escalation routing. Describe which claims they affect.
7. Give **one counterexample** where every written subclaim passes yet G0 remains unsupported; adjust or extend the structure.
8. Design an evidence manifest containing claim ID, test ID, evidence ID, query, export time, source, and result.
9. Suppose 50 hosts are in population: 47 send logs properly, 2 lack collectors, and 1 is unverified. Compute observed rate, separate fail from inconclusive, and formulate the proper conclusion for G0.
10. Design the remediation workflow, ownership, and retest after enabling collectors on the two hosts and verifying the remaining one.

**Grading hint:** in item 9, **47/50 = 94%** of hosts have evidence of meeting log forwarding; two non-sending hosts represent a **discrepancy**, and one host has **insufficient evidence**. If G0 mandates all in-scope hosts be monitored, the claim is **not fully supported**. Never turn 94% into `pass` simply because no incident occurred.

**Passing criteria:** G0 is specific enough to be falsifiable, subclaims and arguments are non-circular, each leaf claim has a verification method and evidence source, assumptions/defeaters are governed, and conclusions accurately express scope and limitations.

## 24. Summary

A claim is the **assertive conclusion requiring proof** in an assurance case. Its value comes from **scope precision**, **sound decomposition reasoning**, **trustworthy evidence**, **defeater evaluation**, and **maintainability as the environment evolves**.

Memory chain:

**Security objective → bounded claim → context/assumptions → strategy and subclaims → evidence/tests → defeater assessment → conditional conclusion → remediation/retest.**

In **SECURITY_SECURITY_ASSURANCE**, the goal is not generating numerous "compliant" or "secure" badges, but delivering **inspectable conclusions**: what is supported, under which conditions, by which evidence, what remains unknown, and who is accountable for remediation.
