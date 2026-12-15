# Security Assurance Concept Map: Connecting Objectives, Risks, Controls, Evidence, and Decisions

## 1. Learning Objectives and How to Use This Map

After this lesson, learners can:

- Explain **Security Assurance** as the activity of building and maintaining an **evidence-based foundation** that a system meets its **security objectives** within a specific scope and time period; distinguish it from claiming "the system is 100% secure."
- Draw and read a **concept map** containing the nodes **business objective, asset, risk, threat, requirement, security control, control instance, test, evidence, finding, exception, decision, remediation, and reassessment**.
- Distinguish the relationships **drives, applies_to, mitigates, implements, verifies, supports, contradicts, invalidates, and escalates_to**, avoiding invalid inferences from one type of fact to a stronger conclusion.
- Link **governance and risk management** with protecting **identity, data, cryptographic keys, network, architecture, cloud, Kubernetes, and the software supply chain**.
- Connect **secure design/build/change** with **audit logging, monitoring, detection, incident response, remediation, business continuity, disaster recovery, and third-party assurance**.
- Design an **assurance case** following the **claim → argument → evidence** structure, including scope, assumptions, uncertainty, and accountable owners.
- Explain the role of **policy, standards, control frameworks, compliance, and audit**, while avoiding equating "mapping to a framework" with "an operating control."
- Specify how **PASS/FAIL/UNKNOWN/NOT_TESTED/EXCEPTION_APPROVED** affect the overall assessment; never allow a green dashboard to hide hard-gate failures.
- Determine the conditions under which evidence **remains suitable**, when **re-testing** is required after a change or drift, and how to handle source-health/data-quality gaps.
- Build diagrams, traceability tables, YAML/SQL examples, and an organizational roadmap for an assurance program with **roles, escalation, metrics, evidence lifecycle, and continuous feedback**.
- Analyze a multi-tenant SaaS case study from threat scenario to verified remediation, without mistaking the test result of one access path for the entire system.
- Self-assess using integrated scenarios and identify **which nodes/relationships are missing** when a report claims "compliant" or "fully tested."

This lesson belongs to the **Security Assurance Summary** chapter in the `SECURITY_SECURITY_ASSURANCE` service:

> "Build an evidence-based approach to evaluating whether a system meets security objectives, from risk analysis, requirements, and security controls to testing, auditing, and remediating findings. Learn how to organize a continuous security assurance program across development and operations."

This lesson **synthesizes relationships** across topics rather than serving as a disconnected glossary. When encountering a new system, learners can follow the map to ask: **what needs to be protected → against which risks → through which requirements and controls → based on which tests/evidence → what conclusions and actions follow → when must it be reassessed**.

## 2. Where Does Security Assurance Fit in the Big Picture?

**Security Assurance** is the set of activities for **establishing arguments, collecting evidence, evaluating control effectiveness, and governing uncertainty** in order to establish a trustworthy basis for a security decision.

It is related to, but **not identical to**:

| Domain | Focus | What question does security assurance ask? |
|---|---|---|
| **Security engineering** | Designing and implementing defenses | Do the design and configuration meet the objective? |
| **Security operations** | Operating, observing, handling events | Do controls operate in the real environment/period? |
| **Risk management** | Prioritizing, accepting, treating risks | Which assumptions and evidence is the risk based on? |
| **Compliance** | Meeting obligations within applicable scope | Which requirements apply, and is the evidence sufficient for which assessment? |
| **Audit** | Methodical assessment with appropriate independence | Can sources, scope, tests, and decisions be re-verified? |
| **Incident response** | Investigating/containing/eradicating and recovering from incidents | Which assurance claims are changed by findings from an incident? |
| **Business continuity / DR** | Sustaining and recovering business capabilities | Have RTO/RPO and security gates been rehearsed in the right scope? |
| **Governance** | Decision rights, policies, accountability | Who signs off, who owns the risk, who closes, who triggers a re-test? |

An organization may have many security tools yet lack assurance if it does not know **what those tools prove**. Conversely, an impressive set of assurance documentation without practical verification also does not create corresponding confidence.

### 2.1. Security Assurance Is Not a Single Status Label

A conclusion should generally take the form:

> "Under baseline version B, within asset population scope P, at point in time/period T, assertion A is supported by evidence E and method M with limitations L. Open findings F and risks R are governed through owner O."

Statements such as "the system is completely secure" or "certified, therefore all configurations are correct" should not be used without basis across the entire scope.

## 3. High-Level Diagram: From Business to Continuous Assurance Loop

```mermaid
flowchart TD
    BO["Business objectives / BIA / assets"] --> TH["Threats + vulnerabilities + risk scenarios"]
    BO --> SO["Security objectives: CIA + trust"]
    TH --> SO
    SO --> REQ["Policies / requirements / standards"]
    REQ --> CON["Controls + control instances"]
    TH --> CON
    CON --> IMPL["Architecture + implementation + operations"]
    IMPL --> OBS["Tests / monitoring / audit observations"]
    REQ --> ASSERT["Testable assertions"]
    CON --> ASSERT
    ASSERT --> EVAL["Evaluation: expected vs observed"]
    OBS --> EVID["Evidence + provenance + quality"]
    EVID --> EVAL
    EVAL --> CLAIM["Assurance case: claim / argument / evidence"]
    CLAIM --> DEC["Risk and delivery decisions"]
    EVAL --> FIND["Findings / deviations / uncertainty"]
    FIND --> ACT["Remediation / exception / escalation / incident"]
    DEC --> ACT
    ACT --> VERIFY["Re-test + residual risk review"]
    VERIFY --> EVAL
    CH["Change / new threats / drift"] --> ASSERT
    CH --> EVID
```

Read the diagram in **two directions**:

- **Top-down (forward reasoning):** business creates objectives; threats and risks lead to requirements/controls; operations and tests produce evidence; evidence supports conclusions and decisions.
- **Bottom-up (audit tracing):** a dashboard stating "MFA passed" must trace back to the assertion, control instance, population, baseline, negative test, source, timestamp, and decision.

An arrow is not an automatic guarantee. For example, "control selected to reduce risk" **does not prove** the control is deployed or that operating effectiveness is achieved.

## 4. Grammar of the Map: Nodes, Relationships, and Scope

A technical concept map should have explicit **node types** and **edge semantics**. If every relationship is simply named "related_to", it is very difficult to know what can be inferred from a given piece of evidence.

### 4.1. Core Node Types

| Node group | Meaning | Example ID |
|---|---|---|
| `BusinessObjective` | Business outcome to sustain | `BO-CHECKOUT-01` |
| `Asset` / `DataAsset` | Component/dataset to protect | `ASSET-ORDER-DB` |
| `ThreatScenario` | Adversarial scenario or hazard | `TS-CROSS-TENANT-READ` |
| `Risk` | Likelihood/impact under risk criteria | `R-DATA-07` |
| `SecurityObjective` | Security objective | `SO-TENANT-ISOLATION` |
| `Requirement` | Required condition | `REQ-AUTHZ-03` |
| `Control` | Control mechanism to satisfy requirement | `CTRL-AUTHZ-01` |
| `ControlInstance` | Control on a specific asset/environment | `CTRL-AUTHZ-01@orders-api-prod` |
| `Assertion` | Testable statement | `AS-TENANT-01` |
| `Test` / `Procedure` | Method to check expected/observed | `TEST-NEG-AUTHZ-02` |
| `Evidence` | Data/record supporting or refuting assertion | `EV-AUTHZ-209` |
| `Assessment` | Conclusion within scope/period | `ASSESS-2026Q4-19` |
| `Finding` | Deviation/gap requiring action | `F-AUTHZ-12` |
| `Exception` | Conditional deviation decision, if permitted | `EX-LEGACY-04` |
| `Decision` | Decision by an authorized authority | `D-HOLD-RELEASE-08` |
| `Change` / `Incident` | Event that may alter risk/evidence | `CHG-348` |
| `Remediation` / `Retest` | Fixing action and verification test | `FIX-AUTHZ-21` |
| `Owner` / `Authority` | Responsibility and approval authority | `ROLE-RISK-OWNER` |

### 4.2. Relationships to Distinguish

| Relationship | Read as | Example |
|---|---|---|
| `drives` | Creates need/objective | Business objective drives security objective |
| `exposes_to` | Associated with threat scenario | Asset exposes_to threat scenario |
| `mitigates` | Designed to reduce risk | Control mitigates risk |
| `is_required_by` | Required by | Control is_required_by requirement |
| `implements_on` | Control implemented on specific object | Control instance implements_on asset |
| `verifies` | Test verifies assertion | Test verifies assertion |
| `observes` | Evidence records state/behavior | Evidence observes control instance |
| `supports` | Suitable evidence supports claim | Evidence supports assessment |
| `contradicts` | Evidence refutes claim | Failed test contradicts PASS claim |
| `depends_on` | Assertion depends on other assumption/source | DR claim depends_on KMS availability |
| `owned_by` | Assigns responsibility | Finding owned_by platform team |
| `accepted_by` | Risk decided by authorized person | Risk accepted_by authorized owner |
| `triggers` | Initiates workflow/task | FAIL triggers finding/escalation |
| `invalidates` | Requires review of old evidence/conclusion | Authorization release invalidates old test |
| `remediates` | Action addresses root cause | Change remediates finding |
| `retests` | Verifies after action | Test retests control instance |
| `supersedes` | New version replaces old with history | Baseline v3 supersedes v2 |

**Do not infer `supports = proves everything`.** Evidence only supports a claim **within specific scope, time, quality, and assumptions**.

### 4.3. An Edge Must Have Context

A relationship "Evidence E supports Claim C" should record:
- Asset/control scope.
- Baseline/test method version.
- Observed/collected/evaluated timestamps.
- Coverage, limitations, data source health.
- Reviewer and confidence.
- Validity status after change.

Without these attributes, the graph may look complete yet easily produce **false assurance**.

## 5. Thinking Axis One: Protection Objectives and Business Context

The first question is not "what tools does the system use?", but rather:

> "If the system fails, is lost, or is abused, **what impact do the business and people suffer**?"

### 5.1. Business Objectives → Security Objectives

Example of a payment platform:
- **Business objective:** customers create and confirm orders accurately.
- **Confidentiality:** customer A cannot read customer B's order data.
- **Integrity:** totals, payment status, and ledger cannot be tampered with or duplicated.
- **Availability:** the minimum payment journey is recovered according to the BIA.
- **Authenticity/accountability:** privileged actions have authenticated identity and an audit trail.
- **Privacy:** data is processed according to applicable obligations and purposes.

These objectives lead to **different requirements**; a single control such as MFA cannot replace all authorization, data integrity, or DR checks.

### 5.2. Business Impact Analysis (BIA)

BIA helps determine:
- Critical services and business processes.
- Impact severity over downtime duration.
- Critical data/transactions.
- Dependencies: IdP, DNS, KMS, payment provider, network, database.
- Minimum service/critical functions.
- RTO/RPO targets approved by an authorized decision.

BIA is **an input for prioritization and recovery assurance**; the mere existence of a BIA file does not prove actual DR meets objectives.

## 6. Thinking Axis Two: Threat Modeling and Risk Management

**Threat** answers what can cause harm; **vulnerability/weakness** describes a flaw or condition; **risk** combines scenario, likelihood/impact per organizational methodology; **control** is a risk reduction measure.

### 6.1. Example Chain

- **Asset:** multi-tenant API serving invoice data.
- **Threat scenario:** tenant A user guesses an ID or exploits a cache key to read tenant B's invoice.
- **Weakness:** authorization check missing `tenant_id` on an export path.
- **Impact:** confidentiality breach and potential privacy obligations triggered.
- **Objective:** tenant isolation across all access paths.
- **Requirement:** enforce object-level authorization by tenant identity for API/export/cache.
- **Control:** authorization middleware, data access predicates, policy testing, audit.
- **Assertion:** A's request to object B must be denied across in-scope routes.
- **Test:** authorized negative tests on test fixtures.
- **Evidence:** HTTP outcomes, request IDs, release digest, test scope.
- **Finding/decision:** FAIL → hold rollout, remediation, and re-test.

### 6.2. Do Not Confuse Risk Score with Evidence

A `High` risk score helps prioritize but does not by itself confirm control FAIL. Conversely, a clear test FAIL does not necessarily prove all real-world impacts have already occurred. Distinguish:
- **Potential impact**.
- **Confirmed weakness/control failure**.
- **Evidence of exploitation**.
- **Confirmed data impact**.
- **Residual risk after action**.

### 6.3. Risk Treatment

Treatment options may include:
- **Mitigate:** implement controls, verify effectiveness.
- **Avoid:** halt activity/do not deploy functionality with unacceptable risk.
- **Transfer/share:** address part of the consequences via contract/insurance while still governing the remainder.
- **Accept:** decide on risk according to appropriate authority and conditions; does not self-exempt obligations.

**Risk acceptance ≠ control PASS ≠ legal exemption.**

## 7. Thinking Axis Three: Policy, Standards, Controls, and Compliance

These are four related layers with distinct roles.

| Concept | Core question | Example |
|---|---|---|
| **Policy** | What does the organization require at the principle/governance level? | Privileged access must be governed |
| **Standard/baseline** | What is the specific mandatory threshold/configuration? | MFA for interactive privileged access per scope |
| **Requirement** | What statement must be satisfied in applicable situations? | All admin entry points in population use strong auth |
| **Control** | Which measure achieves the requirement? | IdP conditional access + enforcement |
| **Procedure/runbook** | How is the control deployed/checked? | Onboarding, review, break-glass test |
| **Framework** | How are control domains and outcomes organized/mapped? | A selected control catalog |
| **Compliance assessment** | Are applicable obligations met with evidence? | Periodic review, scope, conditions, and exclusions |
| **Audit** | Methodical inspection with sufficient independence per objective? | Test operating effectiveness and traceability |

### 7.1. Framework Mapping Is a Relationship, Not a Conclusion

A control can map to multiple criteria across different frameworks. Mapping supports **traceability**, but:
- Does not prove the control is implemented.
- Does not prove the running version passes.
- Does not determine all legal/contractual obligations.
- Does not waive the need for tests and evidence.

**"100% requirements mapped"** can only represent **mapping coverage** if the data is accurate; it is not yet **100% compliant**.

### 7.2. Applicability and Shared Responsibilities

Requirements must specify:
- Legal/contractual/organizational source and version.
- In-scope services/assets/data.
- Provider/customer roles when using SaaS/cloud.
- Approved `NOT_APPLICABLE` conditions.
- Whether exceptions are allowed and by which authority.

Do not mark a requirement "N/A" just because it is hard to check or lacks an owner.

## 8. Thinking Axis Four: Control Lifecycle and Effectiveness

A control is not an icon in a spreadsheet.

### 8.1. Four Tiers to Check

| Tier | Question | Typical evidence |
|---|---|---|
| **Designed** | Is the design suitable for the threat/requirement? | Architecture, threat model, policy |
| **Implemented** | Is it deployed properly on asset/runtime? | Config snapshot, IaC/runtime comparison |
| **Operating** | Does it enforce behavior across the real period/scope? | Negative tests, events, canaries, periodic checks |
| **Assessed** | What does the evidence suffice to conclude, and with what limits? | Reviewed test results, provenance, and coverage |

A PASS design review does not automatically create an operating PASS. A pipeline success only proves deployment execution met tool conditions, not that the control itself is right.

### 8.2. Control Instances

`CTRL-IAM-01` may be a template control, but in practice instances must be checked:
- `CTRL-IAM-01@prod-account-A`.
- `CTRL-IAM-01@prod-account-B`.
- `CTRL-IAM-01@DR-account-C`.

An assessment in account A **does not automatically carry over as PASS** for B/C. Population must come from an approved source and be reconciled against actual state.

### 8.3. Control Effectiveness and Exceptions

A workload deviating from baseline with a valid exception can only be described as:
- A deviation exists.
- The risk owner approved specific conditions (if permitted).
- Compensating controls remain active and tested.
- Expiry/remediation are tracked.

Do not color a control PASS just to make a dashboard look good.

## 9. Protection Axis: Identity, Authentication, Authorization, and Assurance

Identity assurance must prove **identities are properly established and permissions are effectively enforced**.

### 9.1. IAM Map

```mermaid
flowchart LR
    ID["Identity lifecycle"] --> AUTHN["Authentication: MFA / workload auth"]
    AUTHN --> AUTHZ["Authorization: effective permissions"]
    AUTHZ --> RES["Resource / data access"]
    ID --> REV["Provisioning / deprovisioning / access review"]
    AUTHZ --> LOG["Audit / privileged activity"]
    REV --> TEST["Negative tests / effective access checks"]
    LOG --> TEST
    TEST --> CLAIM["Scoped least-privilege assurance"]
```

### 9.2. Key Distinctions

- **Authentication:** who the user/application is via an authentication mechanism.
- **Authorization:** what that identity **is allowed to do on which object**.
- **Accounting/audit:** how actions are logged with actor/target/outcome.
- **Identity proofing:** verification level of a real-world identity or per appropriate process.
- **Workload identity:** service-to-service, tokens, federation, and machine principals.
- **Privileged access:** admin/break-glass, time-bound elevation, and review.

### 9.3. Example Claim

> "Privileged identities in inventory P only hold effective permissions per baseline B; admin paths enforce strong authentication within scope; permission changes are audited and revoked after need ends."

Evidence must include **inventory, effective IAM graph, sessions/tokens, MFA enforcement tests, event coverage**. A screenshot of an "MFA enabled" page does not prove all bypass paths are closed.

## 10. Protection Axis: Data Protection, Privacy, and Encryption Keys

Data protection consists of **multiple linked claims**; it cannot be replaced by a single "encrypted" flag.

### 10.1. Nodes to Map

| Node | Assurance question |
|---|---|
| **Data classification** | Are data types and sensitivity properly identified? |
| **Data flow** | Which APIs, jobs, caches, logs, backups, and vendors does data traverse? |
| **Authorization** | Who can read/modify/delete/export across actual paths? |
| **Encryption in transit** | Are required connections protected per baseline? |
| **Encryption at rest** | Are data stores/replicas/backups encrypted in scope? |
| **Key management** | Are key lifecycle, access, policy, rotation, and recovery checked? |
| **Integrity** | Do data/transactions have invariants and reconciliation? |
| **Retention/deletion** | Under which obligations does data persist/delete/retain? |
| **Privacy obligations** | Applicability and controller/processor responsibilities? |
| **Evidence minimization** | Do audit artifacts avoid unnecessarily collecting PII/secrets? |

### 10.2. Example Where "Key Rotation PASS" Is Not Enough

A new key was created and the old key retired. However:
- Older app versions may fail to decrypt new data.
- Backup/DR regions may lack key usage permissions.
- Old sessions/credentials may still grant access.
- Other data copies may use a different encryption context.

Therefore, a "rotation complete" claim requires **key inventory, effective access, encryption/decrypt checks, recovery validation, and approved scope**; never delete an old key before verifying which data still needs decryption.

### 10.3. Legal Obligations Are Not Automatically Solved by Technical Configuration

Encryption is an important control, but it does not replace requirements potentially related to **processing purpose, retention, disclosure, access requests, and data transfer**. Applicable obligations must be confirmed by accountable parties against current sources, not inferred from a single technical test.

## 11. Design Axis: Secure Architecture, Trust Boundaries, and Network Controls

Secure architecture translates **trust boundaries**, assumptions, dependencies, and threat scenarios into testable security controls.

### 11.1. Frequently Appearing Nodes/Relationships

- Asset/data flow **crosses** trust boundary.
- Identity **authenticates_to** service.
- Service **authorizes** action on resource.
- Network path **is_restricted_by** firewall/security group/policy.
- Data **is_protected_by** encryption/keys.
- Components **depend_on** IdP/KMS/DNS/database/vendor.
- Threat scenario **targets** a trust boundary.
- Control **mitigates** an identified abuse path.
- Test **attempts** both allowed and denied behaviors.

### 11.2. Desired State vs Effective State

Network rules in Terraform state the **desired** condition; actual routes, proxies, WAFs, application authz, and bypass paths determine **observed behavior**. A network policy existing does not guarantee traffic is blocked in the live topology if plugins, controllers, or alternate paths misalign.

### 11.3. Post-Change Review Focus

After an architecture change, ask:
- Which new boundaries emerged?
- Does data cross into a new region/vendor/tenant?
- Were any roles/secrets/network paths expanded?
- Which existing assurance evidence was **invalidated**?
- Does the test inventory include new paths?
- Did control owners change?

## 12. Platform Axis: Secure Configuration, Cloud, and Kubernetes

Infrastructure evolves continuously; many failures stem from **configuration drift, missing inventory, mixed versions, or mistaken shared responsibility**.

### 12.1. Infrastructure Map

```mermaid
flowchart TD
    BASE["Approved security baseline"] --> IAC["IaC / GitOps desired configuration"]
    IAC --> CONT["Controllers / deployment"]
    CONT --> RUN["Observed runtime state"]
    RUN --> CHECK["Config + behavior + effective access tests"]
    BASE --> CHECK
    INV["Cloud / cluster / workload inventory"] --> CHECK
    CHECK --> RES["PASS / FAIL / UNKNOWN by control instance"]
    CH["Drift / new account / new release"] --> INV
    CH --> CHECK
    RES --> FIX["Finding / remediation / re-test"]
    FIX --> RUN
```

### 12.2. Cloud Assurance

Typical sources include:
- Cloud organizations/projects/accounts/regions.
- Identity/resource policies and IAM effective access.
- Network ingress/egress, routing, WAF.
- Storage encryption, access, retention.
- Logs/sink health.
- Key/secret lifecycle.
- Backups, recovery, and vendor/shared controls.

**A Cloud API returning HTTP 200** only proves the query succeeded in one scope; it does not confirm **all assets are covered**.

### 12.3. Kubernetes Assurance

Check:
- Cluster/namespace/workload inventory.
- **Running** PodSpecs, controller templates, Jobs/CronJobs.
- ServiceAccount/RBAC and admission.
- Image digest, runtime security context, pod privileges.
- Network policies per plugin/topology.
- Audit source health, event classes.
- GitOps desired state vs observed state.

A deleted Pod can be recreated by a CronJob/Operator. Closing a finding requires fixing the **source of recreation** and re-testing runtime, not merely taking a snapshot showing "Pod disappeared."

## 13. Development Axis: Secure SDLC, CI/CD, and Software Supply Chain

Release security assurance must connect **source → build → artifact → checks → deployment → runtime**.

### 13.1. Provenance Chain

```mermaid
flowchart LR
    SRC["Reviewed commit"] --> BUILD["Build run / builder identity"]
    BUILD --> ART["Immutable artifact digest"]
    BUILD --> TEST["SAST / SCA / IaC / security gates"]
    ART --> DEP["Approved deployment"]
    DEP --> RT["Observed runtime digest"]
    TEST --> EV["Versioned test evidence"]
    RT --> VER["Runtime + security verification"]
    EV --> VER
    VER --> OUT["Scoped release assurance"]
```

### 13.2. Mistakes to Avoid

- "Overall pipeline SUCCESS" even though the security job was `SKIPPED`.
- Scan PASS on digest A while production runs digest B.
- PR merged treated as runtime remediated.
- Staging tests extrapolated to production PASS without assessing differences.
- A scanner output interpreted as zero remaining vulnerabilities.
- Failing to re-scan/re-evaluate when new vulnerabilities or policy changes occur.

### 13.3. Required Evidence

- Commit, builder, run, artifact digest, provenance.
- Security policy and rules/scanner versions.
- Results of actually executed jobs; `FAIL/NOT_TESTED/EXCEPTION`.
- Change approval and deployment identity.
- Runtime digest/config/IAM/network.
- Negative tests for abuse paths.
- Evidence freshness and revalidation after release.

## 14. Verification Axis: Verification, Validation, and Testing

Not all verification methods share the same scope.

| Method | What it checks | Common limitations |
|---|---|---|
| **Static analysis** | Patterns/code/IaC against rule sets | Does not know all runtime paths |
| **Configuration review** | Baseline vs desired/observed config | Does not prove behavior yet |
| **Effective access analysis** | Permissions per source semantics | May miss sessions/alternate paths |
| **Unit/integration tests** | Behavior per test fixtures | Covers only specific cases and versions |
| **Negative security tests** | Are unauthorized paths denied? | Does not represent all attacker paths |
| **Penetration testing** | Scoped manual/active testing | Time-bound and limited coverage |
| **Vulnerability scanning** | Detecting flaws via signatures/rules | False positives/negatives; relevance needs review |
| **Audit sampling** | Control effectiveness via sample/period | Cannot strictly extrapolate beyond sample |
| **DR exercise** | Recovery capability per scenario | Does not replace full RTO/RPO/incident coverage |
| **Continuous monitoring** | State and events over time | Depends on source health and detection design |

### 14.1. Expected, Observed, and Decision Rule

A good test specifies:
- **Assertion:** what needs to be proven.
- **Expected:** required state/behavior.
- **Observed:** actual outcome from source.
- **Scope:** asset ID, principal, region, version, period.
- **Method:** procedure, authorization, tool/rule version.
- **Evidence:** IDs, timestamps, provenance, and limitations.
- **Decision rule:** when PASS, FAIL, UNKNOWN.
- **Reviewer:** who approves the conclusion.

### 14.2. No Test Is Not PASS

`NOT_TESTED` and `UNKNOWN` differ: **not yet tested** is one factual state; **attempted/collected but insufficient information** is another. If there is a confirmed violation indicator on a subset, never let unknown parts override an existing `FAIL`.

## 15. Observation Axis: Logging, Monitoring, and Detection Engineering

Logging produces **records**; detection engineering builds the **capability to recognize threat patterns**; incident response handles active incidents. They are linked nodes, yet distinct.

### 15.1. Event-to-Action Chain

```mermaid
flowchart LR
    A["Security-relevant action"] --> B["Event generation"]
    B --> C["Collector / transport"]
    C --> D["Protected sink + parsing"]
    D --> E["Detection / correlation"]
    E --> F["Alert and triage"]
    F --> G["Incident / assurance finding"]
    G --> H["Contain / investigate / remediate"]
    H --> I["Re-test and improved detection"]
    I --> E
```

### 15.2. Assurance Questions by Layer

- Are required event classes generated?
- Do sources/sinks cover all production accounts/clusters per inventory?
- Are there suitable canaries/tests proving end-to-end delivery?
- Are there dropped events, invalid schemas, ingestion lag, or retention gaps?
- Do detectors catch test scenarios and send actionable alerts?
- Does triage have sufficient staffing/decision authority in time?
- Do new findings drive rule/test improvements?

### 15.3. No Alerts Is Not No Attacks

If a collector loses read permissions, a query showing "0 detections" may result from **0 incoming data**. In that case:
- The logging/source coverage control may **FAIL** per requirement.
- Claims about unobserved behavior may be **UNKNOWN**.
- One must not declare "zero incidents in the period" based solely on a broken source.

## 16. Response Axis: Incident, Remediation, and Assurance Lessons

**Incident response** does not mean **change rollback** or **finding closure**. Its duties include:
- Detection/triage.
- Incident declaration and leadership coordination.
- Evidence preservation.
- Containment.
- Investigation and scope assessment.
- Eradication when needed.
- Recovery and return to service.
- Review/lessons learned.
- Updating threats, controls, tests, and assurance claims.

### 16.1. How Does an Incident Change the Map?

For example, an incident reveals an OAuth token was not revoked:
1. Threat assumptions about token lifecycle must be updated.
2. Identity control `CTRL-TOKEN-REVOCATION` is re-evaluated.
3. Test suite must include negative tests for still-valid tokens/sessions.
4. Logging detection needs source coverage checked.
5. Finding/risk and remediation attach to the control instance.
6. Old evidence of "role removed" is insufficient to prove "access revoked."
7. Incident closure and assurance finding closure may occur at **different times**.

### 16.2. Do Not Restore Security by Resurrecting a Weak Version

Rolling back an application version with a severe authz flaw may restore availability while degrading confidentiality. Decisions must compare **rollback target safety, compatibility, data integrity, keys/IAM, incidents, and alternative rollforward/containment**.

## 17. Business Continuity Axis: BCP, DR, RTO, and RPO

BCP/DR evaluates the **ability to sustain or recover business services**, not merely the existence of backup files.

### 17.1. Definitions to Connect Properly

- **BIA** determines criticality and recovery objectives.
- **BCP** organizes continuity of operations and controlled degraded modes.
- **DR plan/runbook** specifies how to recover systems, data, and dependencies.
- **RTO** is the time target to recover a defined level of service.
- **RPO** is the acceptable data loss window relative to a recovery point.
- **DR exercise** generates evidence of achieving those conditions in a tested scenario.
- **Security gates after recovery** verify IAM, KMS, audit, network, encryption, and authorization after restore.

### 17.2. RTO/RPO Does Not Equal Backup Job Status

Hypothetical example:
- Minimum checkout business service has an RTO target of **60 minutes**.
- DB restored after 18 minutes.
- API healthy after 31 minutes.
- Full authentication, KMS, routing, audit, and checkout journey restored after 81 minutes.

If the BIA recovery definition includes that journey, the observed time is **81 minutes**; the test **fails the 60-minute RTO**, even though both backup and DB succeeded.

For RPO, the **recovery point** must be compared against committed/acknowledged data per business definition; a single replication lag chart is insufficient.

### 17.3. Dependencies and Shared Failure

DR can be blocked by IdP, KMS, DNS, external payment gateways, or recovery region permissions. The dependency map must link these nodes to **business service, control, owner, test, and fallback**. A failure in a shared KMS can impact multiple services; severity should rely on **blast radius and BIA**, not just a single database ticket.

## 18. External Axis: Third-Party Assurance and Shared Responsibility

Third parties and fourth parties can be part of both the threat surface and recovery dependencies.

### 18.1. Responsibility Chain

```mermaid
flowchart TD
    B["Customer business objective"] --> S["SaaS / cloud dependency"]
    S --> P["Provider controls"]
    S --> C["Customer controls"]
    S --> SUB["Subservice / fourth party"]
    P --> EV1["Provider report / attestation"]
    C --> EV2["Tenant IAM / config / audit tests"]
    SUB --> EV3["Subservice scope and dependencies"]
    EV1 --> A["Shared-responsibility assurance assessment"]
    EV2 --> A
    EV3 --> A
    A --> R["Risk / contract / continuity decisions"]
```

### 18.2. Provider Reports Do Not Replace Customer Evidence

A report on cloud infrastructure controls does not prove a SaaS customer tenant enabled MFA, restricted admin grants, or configured data retention properly. Check:
- Scope: entity/product/region/period.
- Exceptions, qualifications, and exclusions.
- Controls the provider is responsible for.
- Controls the customer must configure/test.
- Complementary user entity controls where applicable.
- Incident notification, BCP/exit, and vendor remediation.
- Evidence sources that are insufficient or stale.

### 18.3. Vendor Incidents and Assurance

A vendor email stating "resolved" is a **provider claim**, insufficient on its own to conclude customer-side access has been revoked. Inspect:
- Actual tenant grants, SSO, OAuth, API tokens.
- Data exposure and time window.
- Provenance/scope of vendor-provided evidence.
- Legal/privacy/contract implications.
- Residual risk and revalidation.

## 19. Compliance and Audit Axis: Obligations, Scope, and Reproducibility

Compliance is the assessment of **appropriate obligations within applicable scope**, not merely "having a certification logo."

### 19.1. Three Questions Before Concluding

1. **Applicable?** Which requirement/contract/framework source, version, and asset/data scope?
2. **Implemented and effective?** Do control instances, methods, and evidence support that requirement?
3. **Assessed with authority?** Who assessed it, and does the conclusion record exclusions, period, limitations, and review?

### 19.2. Audit Evidence Must Be Reproducible

An audit trail should contain:
- Requirement/control mappings and versions.
- Population/asset IDs.
- Test plan and sampling rationale.
- Expected/observed, evidence refs/timestamps.
- Evidence validity/integrity/provenance.
- Approvals and exceptions.
- FAIL/UNKNOWN/NOT_TESTED and findings.
- Closure evidence and historical revisions.

Do not rewrite historical stories when the next period PASSes: a past violation must remain traceable for **exposure period and remediation**.

### 19.3. Risk Acceptance Does Not Exceed Authority

An executive may accept **internal risk** within their authority, but that decision **does not alter laws or contracts**. External notification/retention conditions must be determined by accountable functions in the specific context; never invent generic legal deadlines.

## 20. Reasoning Axis: Assurance Case and Claim–Argument–Evidence

An **assurance case** is a structured way to show **why a claim is trustworthy**, based on subclaims, assumptions, evidence, and evaluations.

### 20.1. An Illustrative Structure

```mermaid
flowchart TD
    C["Top claim: order data is isolated by tenant across defined scope"]
    C --> A1["Subclaim A: authorization enforced on REST routes"]
    C --> A2["Subclaim B: export/jobs do not bypass tenant isolation"]
    C --> A3["Subclaim C: cache/data-layer does not mix tenants"]
    C --> A4["Subclaim D: audit detects out-of-scope access"]
    A1 --> E1["Negative REST tests + runtime digest"]
    A2 --> E2["Export job tests + access path inventory"]
    A3 --> E3["Cache-key review + cross-tenant simulations"]
    A4 --> E4["Audit canary + source coverage"]
    C --> CTX["Context: assets, tenants, release, data classification, timeframe"]
    C --> ASS["Assumptions / limitations / outstanding risks"]
```

### 20.2. An Argument Is Not a List of Files

A sound assurance case must explain:
- Why do the subclaims **suffice to support** the top claim?
- Why is evidence from test T relevant to assertion A?
- Is the scope population complete?
- Are there **bypass paths** outside the test inventory?
- Is there **contradicting** evidence?
- Do sources have appropriate health/provenance?
- What remains `UNKNOWN`?
- After which changes must subclaims be re-evaluated?

### 20.3. Bounded Arguments, Not "100% Guarantee"

A strong conclusion:
> "Within the scope of registered production routes at release digest X and approved tenant test cohorts, required negative tests PASS and log/source coverage evidence meets criteria for assessment period T. External reporting/export paths not yet fully tested remain UNKNOWN and block claiming the entire system is tenant-safe."

## 21. Data Axis: Evidence Lifecycle, Provenance, and Trust

Automation is only valuable when evidence is properly understood.

### 21.1. Evidence Lifecycle

```mermaid
flowchart LR
    SPEC["Evidence specification"] --> COL["Collection"]
    COL --> RAW["Raw observation"]
    RAW --> QUAL["Quality / provenance validation"]
    QUAL --> EVAL["Assertion evaluation"]
    EVAL --> REV["Independent review / assessment"]
    REV --> REP["Scoped report snapshot"]
    REP --> RET["Retention / historical audit"]
    CH["Change / drift / new risk"] --> INV["Invalidate affected conclusions"]
    INV --> COL
    QUAL --> GAP["Missing / stale / conflict finding"]
    GAP --> COL
```

### 21.2. Quality Dimensions

| Dimension | Question |
|---|---|
| **Relevance** | What does the data directly test? |
| **Scope completeness** | Does it cover all assets/principals/routes/event classes? |
| **Time relevance** | Correct period, post-remediation, before/after deployment? |
| **Authenticity** | Can the source and actor be authenticated? |
| **Provenance** | Collector, API/query, method, and versions? |
| **Integrity** | Was the artifact altered after collection? |
| **Accuracy/semantics** | Are source fields interpreted properly? |
| **Consistency** | Do IDs, release, environment, and timestamps align? |
| **Reproducibility** | Can the method and results be re-verified? |
| **Privacy/retention** | Is minimal data retained per obligations? |
| **Independence** | Is a source/reviewer independent from the owner required? |
| **Limitations** | Are gaps, assumptions, and unknowns visible? |

### 21.3. A Hash Does Not Prove Source Truth

If an artifact is SHA-256 hashed, the hash helps check **stored content has not changed since hashing** given trusted custody. It does not prove **the API returned accurate data, the collector missed nothing, the clock was accurate, the test was valid, or the conclusion is right**.

### 21.4. Source Health Is Part of Evidence

A monitoring system showing zero alerts while a collector is silent must be flagged **coverage degraded/UNKNOWN**, not displayed as "0 incidents" as a certain conclusion. Expected vs observed population and source/ingest health must be measured.

## 22. Status Axis: PASS, FAIL, UNKNOWN, and Why Not to Mix Them

A consistent status table prevents **checkbox security**.

| Status | Meaning | Counted as verified control PASS? |
|---|---|---|
| `PASS` | Test/assertion passed with valid evidence in scope/time | Yes, within claim limits |
| `FAIL` | Evidence proves required criterion violated | No |
| `UNKNOWN` | Missing data, conflict, or insufficient basis to conclude | No |
| `NOT_TESTED` | Required check not yet executed | No |
| `STALE_EVIDENCE` | Evidence no longer matches current state/period | No |
| `PENDING_VALIDATION` | Action taken but insufficient re-test | No |
| `EXCEPTION_APPROVED` | Deviation has risk management decision per scope/expiry | Does not self-PASS |
| `NOT_APPLICABLE` | Not applicable per review and valid rationale | Excluded from PASS; publish denominator rule |
| `OUT_OF_SCOPE` | Outside approved assessment scope | Cannot be mixed into full-scope conclusions |
| `CLOSED_VERIFIED` | Finding/exc. closed with suitable evidence and decision | Does not automatically prove other controls |

### 22.1. Aggregating Mandatory Assertions

Suppose a control has three assertions:
1. Effective access does not exceed baseline.
2. Old tokens have no usable path after revocation.
3. Audit logs all actions per policy.

- If **1 FAILs**, the control cannot be called PASS across that scope.
- If **none FAIL but 1 is UNKNOWN**, there is no basis for full PASS.
- If **all three PASS** with valid evidence/versions/scope, PASS may be concluded **for the tested control instance/period**.
- If there is an **exception**, report the deviation and residual risk separately.
- If there is a confirmed test FAIL, never turn it into UNKNOWN merely because another source is missing.

## 23. Handling Axis: Findings, Remediation, Exceptions, and Closure

**Finding** is an observation/conclusion of a deviation or gap; **remediation** is fixing activity; **exception** is a temporary decision on a deviation if permitted; **closure** is verified completion or another governance basis.

### 23.1. Handling Flow

```mermaid
flowchart TD
    A["Assessment FAIL / material UNKNOWN"] --> B["Finding / coverage gap"]
    B --> C["Severity + scope + risk owner"]
    C --> D{"Treatment path"}
    D -->|"Remediate"| E["Fix root cause + change record"]
    D -->|"Temporary exception allowed"| F["Approve scope + expiry + compensating controls"]
    D -->|"Avoid"| G["Disable / decommission affected path"]
    E --> H["Verification: test effective state"]
    G --> H
    F --> I["Monitor conditions / renewal / expiry"]
    I --> H
    H --> J{"Required closure gates PASS?"}
    J -->|"Yes"| K["CLOSED_VERIFIED / reason + evidence"]
    J -->|"No / UNKNOWN"| L["Open finding / escalate / rework"]
    L --> C
```

### 23.2. Do Not Equate Milestones

- Ticket created.
- Remediation assigned.
- Pull request merged.
- Pipeline deployed.
- Effective state observed.
- Security negative tests passed.
- Independent review.
- Closure decision.

A ticket can be `DONE` before **operating effectiveness** is tested. Closing an exception upon **expiry** does not make the violation vanish; it requires an unresolved state/risk owner.

### 23.3. Escalation Is an Accountability Path

Material failures, overdue findings, expired exceptions, or critical evidence gaps must be routed to **the right authority, with acknowledgment, deadline, and fallback**. Escalation does not replace incident declaration, legal notification, or risk approval authority. It ensures issues are not "orphaned" between teams.

## 24. Change Axis: Change Assurance and Validity Over Time

Security assurance is not an immutable snapshot. A release, policy change, or threat discovery can render previously PASS evidence **no longer suitable**.

### 24.1. Events Requiring Revalidation

- Authorization middleware or cache key changes.
- User/role/group, OAuth grant, or IAM trust changes.
- New cloud account/cluster/region.
- Service migrates to a vendor or changes subprocessor.
- Encryption key/secret/network policy changes.
- New API export route or data flow.
- New vulnerability affecting an already-scanned release.
- Logging source/schema modified.
- DR recovery dependency or KMS policy changes.
- Requirement, risk appetite, BIA, or legal applicability changes.
- Evidence collection/evaluator bug discovered.

### 24.2. Post-Change Sequence

```mermaid
flowchart TD
    CH["Change / new threat / incident"] --> IMP["Impact analysis: assets + controls + claims"]
    IMP --> INV["Mark affected evidence stale / requires revalidation"]
    INV --> C["Collect new observations and tests"]
    C --> Q{"Complete + fresh + trusted?"}
    Q -->|"No"| U["UNKNOWN / finding / hold gate"]
    Q -->|"Yes"| E["Evaluate expected vs observed"]
    E --> R["PASS / FAIL / risk decision"]
    U --> OWN["Owner, remediation and next check"]
    R --> OWN
    OWN --> IMP
```

### 24.3. Rollback Does Not Prove Safe Recovery

Rolling back an application to a prior image may:
- Reopen an old vulnerability.
- Fail to reverse data written under the new schema.
- Fail to revoke tokens/keys/credentials.
- Fail to "undo" payment/email/webhook side effects.
- Fail to recover lost logs.

Decisions between **rollback/rollforward/feature disable/containment** must consider CIA, data integrity, target security, and evidence. "Deployment rollback success" differs from "risk resolved."

## 25. Metrics Axis: What Should Be Measured?

A sound assurance program distinguishes **process/output metrics** from **verified security outcomes**.

| Metric | Meaning | Must not be inferred |
|---|---|---|
| Checklist completion | How many items were answered | Controls are operating |
| Evidence record coverage | How many assertions have data | Data is sufficient quality |
| Validated evidence coverage | How many assertions have valid evidence | Assertions all PASS |
| Verified control PASS coverage | How many instances pass mandatory tests | All threat paths eliminated |
| Verified FAIL | How many conditions were refuted | Automatically reveals all real impact |
| UNKNOWN/NOT_TESTED | Unsubstantiated portion | Zero risk |
| Finding aging / re-test | Fixing work and verification effectiveness | Only ticket closure duration |
| Exception exposure | Active deviations, scope, expiry | Compliance PASS |
| Detection coverage | Scenarios detected within test set | Zero unknown attacks |
| DR drill outcome | Recovery capability within scenario scope | All disasters will pass |
| Evidence freshness/source health | Observation quality remains current | State unchanged |
| Escalation coverage | Material triggers have proper cases/decisions | Material risk mitigated |
| Risk trend | Change in risk level per methodology | Comparable if scope/metric changed |

### 25.1. Denominator Example

Suppose a program has **100 mandatory assertions** in scope:
- **80** have evidence records.
- **70** records pass the quality gate.
- Among the 70 valid, **55 PASS, 10 FAIL, 5 UNKNOWN**.
- **10** have records but insufficient evidence quality.
- **20** not yet collected.

Conclusion:
- Record coverage: **80/100 = 80%**.
- Validated evidence coverage: **70/100 = 70%**.
- Verified PASS over scope: **55/100 = 55%**.
- Verified FAIL over scope: **10/100 = 10%**.
- Validated UNKNOWN: **5/100 = 5%**.
- Quality-insufficient records: **10/100 = 10%**.
- Not collected: **20/100 = 20%**.

The groups sum **55 + 10 + 5 + 10 + 20 = 100**. Never report "80% secure" because 80% only states **record coverage**.

### 25.2. Beware Aggregate Scores

A hard-gate authorization FAIL on a critical system cannot be masked by 99 PASS documentation checks. Executive reports should present:
- **N and denominator**.
- Material risks/hard gates.
- PASS/FAIL/UNKNOWN/NOT_TESTED separated.
- Source quality and point in time.
- Owners, decisions, deadlines, and re-test.
- Shifts in population/metric definitions.

## 26. Organizational Axis: Roles, Segregation of Duties, and Assurance Program

The concept map is not just technical systems. Each critical node needs an owner and authority.

### 26.1. Brief RACI

| Activity | Service owner | Control owner | Assurance reviewer | Risk owner | Decision authority |
|---|---|---|---|---|---|
| Asset inventory/scope | A/R | C | C | I | I |
| Control assertion/expected | C | A/R | C | I | I |
| Implement control/change | R | A/C | I | I | I |
| Collect evidence/test | R | C | A/R per model | I | I |
| Assess sufficiency/limitations | C | C | A/R | I | I |
| Risk treatment/acceptance | C | C | C | A/R | A if policy requires |
| Hold release/rollback decision | C/R | C | C | C | A/R |
| Re-test and verified closure | R | C | A/R | C | A by tier |
| Executive reporting | I | C | R | A/C | I |

`R` = Responsible (executes); `A` = Accountable (final approval authority for activity); `C` = Consulted; `I` = Informed. Examples must be tailored to the organization; a specific decision must have **clear, non-conflicting authority**.

### 26.2. Separation of Duties

For high-risk controls, the person modifying code/IaC should not self-provide evidence, self-review, and self-accept risk when policy requires independence. Reviewers can **reject PASS** when evidence is missing or stale. A signature only carries weight when the signer has **proper responsibility scope and sufficient information**.

### 26.3. Assurance Program Charter

A mature program requires:
- Approved security/business objectives and scope.
- Risk appetite, materiality/hard gates.
- Control catalog and evidence specifications.
- Test cadence, continuous monitoring, and change invalidation.
- RACI, approval/exception/escalation.
- Evidence store, privacy, integrity, retention.
- Findings/remediation/retest lifecycle.
- Dashboards, decision records, and review cadence.
- Independent audit/review commensurate with risk.
- Budget, operational capacity, and improvement roadmap.

## 27. Cross-Domain Dependency Map

A key skill is seeing **cross-domain dependency paths** rather than boxing topics into "silos."

| If changed/deviated | Assurance areas potentially impacted | Critical question |
|---|---|---|
| IAM role broader than baseline | Access control, data protection, audit, incident | Effective permissions, sessions, and misuse evidence? |
| New authentication/authorization release | Secure SDLC, architecture, API, privacy, logging | Tested on exact release and all entry points? |
| Storage encryption key rotation | Crypto, data, backups, DR, service availability | Do decrypt/recovery with new key succeed? |
| K8s admission policy bypass | Platform, RBAC, CI/CD, runtime monitoring | Do controllers/runtime create non-compliant workloads? |
| Audit collector down | Logging, detection, compliance, incident analysis | Which event classes/period missing, which claims UNKNOWN? |
| Database schema migration | Change, integrity, rollback, backup/DR | Are app versions, transactions, and restore compatible? |
| Extended vendor support access | Third-party, IAM, data protection, privacy | Provider/customer grants and contract scope? |
| RTO target missed | BIA/BCP/DR, risk, metrics, reporting | Has minimum business service been fully tested? |
| Exception expired | Control deviation, risk acceptance, governance, audit | Does deviation remain, and who holds authority? |
| Threat intelligence on new flaw | Risk, vulnerability management, software supply chain | Which artifacts/controls need re-evaluation? |
| New cloud account | Inventory, IAM, logging, encryption, assurance coverage | Owners/control instances/evidence established? |
| Privacy obligation changed | Data flows, retention, third-party, compliance | Which applicability, baseline, and evidence specs must change? |

**Read the map as a dependency system:** one change event can **invalidate multiple claims**, not only the test result of the module that detected the event.

## 28. "What If...?" Questions to Defeat False Assurance

To test argument durability, ask **falsifiable** questions:

1. **If the collector returns 403**, does the dashboard show UNKNOWN or still PASS?
2. **If a new asset appears**, does it enter the population and become NOT_TESTED until checked?
3. **If the artifact digest differs**, is the old pipeline scan stopped from supporting the runtime claim?
4. **If old tokens remain valid**, is "role removed" flagged as insufficient remediation?
5. **If the vendor report period expires**, is the evidence marked stale?
6. **If a hard gate FAILs**, does a 99% overall PASS still stop the whole system from turning green?
7. **If DR only tested DB restore**, is the business service RTO claim bounded?
8. **If a log source drops**, is "0 detections" converted into UNKNOWN coverage?
9. **If an exception is approved**, does the control deviation remain visible?
10. **If policy/requirement versions change**, do historical reports retain traceability?
11. **If two sources conflict**, does the reviewer preserve both and investigate?
12. **If a finding transfers teams**, are ownership and escalation deadlines preserved?
13. **If an incident reveals an unforeseen bypass**, are threat model/tests updated?
14. **If the application rolls back**, are keys, data, external events, and security posture checked?
15. **If a claim lacks sufficient evidence**, are decision-makers clearly shown the unknowns?

A system that cannot answer these questions should not claim comprehensive assurance based solely on a checklist.

## 29. Integrated Case Study: Multi-Tenant SaaS from Threat to Re-test

**Hypothetical context:** a company operates an order-management SaaS. The system includes:
- `orders-api` on Kubernetes across two production cloud accounts.
- Managed database and shared cache.
- IdP, service principals, KMS, audit sink, and SIEM.
- CI/CD with code review, SAST/SCA, and deployment gates.
- Payment provider, backup/DR per BIA.
- Critical objectives: tenant isolation, integrity, availability, and auditability.

### 29.1. Phase A — Threat/Risk and Requirements

The threat model identifies a scenario where a **cache key lacking tenant binding** allows tenant A to read tenant B's data. The team establishes:
- `SO-ISOLATION-01`: no cross-tenant reads.
- `REQ-AUTHZ-03`: all read/export/cache paths must enforce tenant-scoped authorization.
- `CTRL-AUTHZ-01`: authorization middleware + scoped predicates.
- `CTRL-CACHE-02`: cache key includes tenant dimension.
- `CTRL-AUDIT-03`: access-related events include actor/tenant/resource.
- `AS-NEG-TENANT-01`: negative tests must deny cross-tenant reads.

### 29.2. Phase B — Release and Evidence

Release `v3.4` is deployed as a canary. Pipeline SAST PASSed on commit A, but the runtime container digest must be reconciled to know whether it matches that build. Negative tests on the REST API PASS; a new export route is not yet in the test inventory.

Here:
- **REST assertion:** may PASS within the tested subset.
- **Export assertion:** `NOT_TESTED`.
- **Full tenant isolation claim:** **insufficient evidence**.
- **Release claim:** requires runtime digest/provenance.
- **Audit claim:** requires source coverage, not merely an enabled flag.

### 29.3. Phase C — Failure and Incident

An additional negative test sends a request from tenant A to tenant B's export and receives unauthorized data. This is a **confirmed control failure within test scope**. It **does not by itself prove** real customer data was exfiltrated.

Actions:
1. Record finding and link release/control.
2. Hold canary rollout per hard gate.
3. Trigger incident triage if incident criteria apply; preserve evidence.
4. Identify all cache/export/background job paths.
5. Assess source log health and potentially impacted customers.
6. Choose feature disable, safe rollback, or authorized rollforward.
7. Remediate cache key and authorization predicate.
8. Run negative tests across all routes/tenants and verify runtime digest.
9. Verify audit canary, data integrity, and external effects.
10. Evaluate residual risk and decide resume under proper authority.

### 29.4. Post-Fix Evidence

| Assertion | Evidence | Example status |
|---|---|---|
| REST tenant authorization | Positive/negative tests on new release digest | PASS within tested set |
| Export tenant authorization | Negative tests A→B/B→A and export paths | PASS if sufficient |
| Cache tenant binding | Key review, runtime behavior, canary | PASS within scope |
| Audit access records | End-to-end canary + source health | UNKNOWN if one cluster missing |
| Production artifact identity | Registry/runtime digest join | PASS if matching |
| Historical exposure | SIEM/DB/access logs, incident analysis | UNKNOWN until investigated |
| Payment integrity | Transaction reconciliation and queue checks | PASS if verified |

If one cluster's audit source is missing, **do not** declare all security objectives met just because three authz tests PASSed. State the **top claim as partially supported with open items**.

### 29.5. Sample Decision Record

> "Negative tests for REST/export/cache on the new release digest passed within tested scope. Audit source coverage on one production cluster remains insufficient; access events from the prior period cannot yet be fully concluded. We recommend continuing to limit rollout until mandatory monitoring conditions are verified or a valid risk decision is issued within authorized limits. Incident investigation and retrospective customer-data impact review remain open under a separate case."

### 29.6. Condensed Case Map

```mermaid
flowchart TD
    R["Risk: cross-tenant read"] --> SO["Objective: tenant isolation"]
    SO --> REQ["Requirement: enforce authz on all access paths"]
    REQ --> C1["Control: middleware + scoped data predicates"]
    REQ --> C2["Control: cache tenant binding"]
    REQ --> C3["Control: security audit"]
    C1 --> T1["Negative REST/export tests"]
    C2 --> T2["Cache behavior tests"]
    C3 --> T3["Audit canary and source coverage"]
    T1 --> E["Evidence + quality assessment"]
    T2 --> E
    T3 --> E
    E --> A{"All mandatory gates PASS?"}
    A -->|"No / unknown"| F["Finding / incident / hold rollout"]
    A -->|"Yes"| G["Scoped assurance claim"]
    F --> FIX["Remediation + re-test"]
    FIX --> E
```

## 30. YAML Example Representing Concept Map and Assurance Links

The following example is **entirely hypothetical**, used to learn how to link object types. `evidence://` and `policy://` are illustrative references, not existing evidence.

```yaml
knowledge_map:
  id: MAP-SECASSURE-2026-001
  version: "1.0"
  program: SECURITY_SECURITY_ASSURANCE
  service: orders-api
  environment: production
  scope_version: "2026Q4"
  nodes:
    - id: BO-ORDERS-01
      type: BusinessObjective
      statement: "Customers can access only their own orders"
    - id: SO-ISOLATION-01
      type: SecurityObjective
      statement: "Tenant data isolation"
    - id: R-CROSS-TENANT-01
      type: Risk
      statement: "Cross-tenant data disclosure via cache/export"
    - id: REQ-AUTHZ-03
      type: Requirement
      baseline_ref: "policy://authz/tenant-v3"
    - id: CTRL-AUTHZ-01
      type: Control
      statement: "Tenant-scoped authorization"
    - id: INST-AUTHZ-ORDERS-PROD
      type: ControlInstance
      asset_id: orders-api-prod
      release_digest_ref: "registry://orders/sha256-example"
    - id: AS-EXPORT-NEG-01
      type: Assertion
      expected: "Tenant A cannot export Tenant B's orders"
    - id: TEST-EXPORT-101
      type: Test
      procedure: "Authorized negative test with synthetic tenants"
    - id: EV-EXPORT-101
      type: Evidence
      source_ref: "evidence://authz/EV-EXPORT-101"
      observed_at: "2026-11-28T10:00:00Z"
      provenance_status: UNVERIFIED
    - id: ASSESS-EXPORT-101
      type: Assessment
      status: UNKNOWN
      reason: "Evidence provenance and route coverage not validated"
      reviewer: security-assurance
    - id: FIND-AUTHZ-01
      type: Finding
      status: PENDING_REVIEW
      owner: orders-platform
  edges:
    - {from: BO-ORDERS-01, relation: drives, to: SO-ISOLATION-01}
    - {from: R-CROSS-TENANT-01, relation: threatens, to: SO-ISOLATION-01}
    - {from: SO-ISOLATION-01, relation: is_defined_by, to: REQ-AUTHZ-03}
    - {from: CTRL-AUTHZ-01, relation: implements, to: REQ-AUTHZ-03}
    - {from: INST-AUTHZ-ORDERS-PROD, relation: is_instance_of, to: CTRL-AUTHZ-01}
    - {from: AS-EXPORT-NEG-01, relation: verifies, to: INST-AUTHZ-ORDERS-PROD}
    - {from: TEST-EXPORT-101, relation: tests, to: AS-EXPORT-NEG-01}
    - {from: EV-EXPORT-101, relation: observes, to: TEST-EXPORT-101}
    - {from: ASSESS-EXPORT-101, relation: evaluates, to: AS-EXPORT-NEG-01}
    - {from: FIND-AUTHZ-01, relation: tracks_gap_of, to: ASSESS-EXPORT-101}
  claim:
    statement: "All production order exports enforce tenant isolation"
    status: UNKNOWN
    limitation: "Example only; no verified full-scope evidence"
    reviewed_at: null
```

### 30.1. Clarifying Common Misconceptions

- The existence of `EV-EXPORT-101` in the example does not prove the control PASSes.
- `provenance_status: UNVERIFIED` makes the evidence insufficient for a strong conclusion.
- `ASSESS-EXPORT-101.status: UNKNOWN` indicates **insufficient evidence**, not confirmation of a vulnerability.
- If a trusted test actually proves B's data is returned to A, it must create a **FAIL assessment and substantiated finding**, not merely UNKNOWN.
- `scope_version` and `release_digest_ref` bound the scope of validity.
- In a real system, `supports` and `contradicts` edges should carry metadata on strength, context, and limitations, not just IDs.
- `claim.status` must be computed over **mandatory assertions** and governance, not assigned by "number of linked files."

### 30.2. Graph Quality Also Depends on Schema

Check:
- Unique IDs and no dangling links to nonexistent nodes.
- Proper relationship types and directions.
- Versioned asset/control/requirement mappings.
- Evidence refs have permissions, source, and integrity metadata.
- Control instances in population without tests.
- Claims without a support path or with contradicting evidence.
- Risk/exception/decision with owners and validity states.
- When a node changes, impact analysis knows which claims require review.

## 31. Illustrative SQL: Finding Assertions Missing Evidence/Assessment

A knowledge map can power dashboards based on **expected assertions** rather than merely counting collected artifacts.

Assume modeled tables:
- `expected_assertions(assertion_id, control_instance_id, in_scope)`.
- `assessment_results(assessment_id, assertion_id, status, evidence_quality, assessed_at)`.
- `assessment_evidence(assessment_id, evidence_id)`.

Illustrative **read-only** PostgreSQL query:

```sql
WITH required AS (
    SELECT assertion_id, control_instance_id
    FROM expected_assertions
    WHERE in_scope = TRUE
),
latest_assessment AS (
    SELECT
        a.assessment_id,
        a.assertion_id,
        a.status,
        a.evidence_quality,
        a.assessed_at,
        ROW_NUMBER() OVER (
            PARTITION BY a.assertion_id
            ORDER BY a.assessed_at DESC, a.assessment_id DESC
        ) AS rank_latest
    FROM assessment_results AS a
),
scoped AS (
    SELECT
        r.assertion_id,
        r.control_instance_id,
        a.assessment_id,
        CASE
            WHEN a.assessment_id IS NULL THEN 'NOT_TESTED'
            WHEN a.evidence_quality IS DISTINCT FROM 'VALIDATED'
                THEN 'UNKNOWN'
            WHEN a.status IN ('PASS', 'FAIL', 'UNKNOWN')
                THEN a.status
            ELSE 'UNKNOWN'
        END AS assurance_status,
        COUNT(e.evidence_id) AS linked_evidence_count
    FROM required AS r
    LEFT JOIN latest_assessment AS a
      ON a.assertion_id = r.assertion_id
     AND a.rank_latest = 1
    LEFT JOIN assessment_evidence AS e
      ON e.assessment_id = a.assessment_id
    GROUP BY
        r.assertion_id,
        r.control_instance_id,
        a.assessment_id,
        a.status,
        a.evidence_quality
)
SELECT
    assertion_id,
    control_instance_id,
    assurance_status,
    linked_evidence_count
FROM scoped
WHERE assurance_status IN ('UNKNOWN', 'NOT_TESTED', 'FAIL')
   OR linked_evidence_count = 0
ORDER BY control_instance_id, assertion_id;
```

### 31.1. Why This Query Is Not an Assurance Engine by Itself

- Requires an **independent, complete expected population**; without asset inventory, the query omits assertions altogether.
- Uses only the **latest assessment**, not evaluating across a time period.
- `evidence_quality` is an externally assessed label; SQL does not verify hashes/sources/coverage.
- `linked_evidence_count > 0` does not prove the evidence is **sufficient** or of the **right type**.
- No scope/version/TTL/change invalidation in the example schema.
- Does not yet handle **multiple mandatory tests per assertion**.
- A `FAIL` with trustworthy evidence must be retained and prioritized by severity, not turned into UNKNOWN because another source is missing.
- In real data, historical joins/pagination or duplicate records can cause miscounts; constraints and validation are needed.
- Cases where an assessment has an evidence link whose file in the store was deleted must be checked from another source.
- The query **is only a gap report for review**; it does not auto-accept risks or close findings.

### 31.2. Common Denominator Mistake

If a dashboard only counts existing `assessment_results`, control instances **that were never tested** will not appear. Starting from `expected_assertions` keeps **NOT_TESTED** in the denominator, provided the registry is reconciled against live inventory.

## 32. Roadmap for Reading the Map: Six Ordered Questions

When assigned to assess any system, use six question clusters:

### Question A — What Needs to Be Protected?

- Business outcomes, criticality, BIA, and data?
- Assets, entry points, trust boundaries, and dependencies?
- Specific security objectives?

### Question B — What Can Go Wrong?

- Threat scenarios, vulnerabilities, likelihood/impact?
- Which assumptions are being made?
- Risk appetite/tolerance and materiality thresholds?

### Question C — Which Requirements Must Be Met?

- Policy, standards, legal/contract applicability?
- Control objectives and baseline version?
- Shared responsibility and exceptions?

### Question D — Which Controls Are in Place?

- Design, deployment, runtime, and owners?
- Are control instances sufficient across assets?
- Any gaps in prevention, detection, response, or recovery?

### Question E — What Evidence Supports the Conclusion?

- Assertions/test methods, expected/observed?
- Evidence provenance, scope, time, and source health?
- Are PASS/FAIL/UNKNOWN/NOT_TESTED handled properly?
- Any contradictory evidence or negative paths?

### Question F — How Is It Decided and Maintained?

- Findings, remediation, exceptions, and escalation?
- Risk/decision authority and closure gates?
- Re-test, monitoring, change invalidation?
- Reporting N, material risks, owners, and next actions?

These six questions can serve as a **framework for architecture review, release checks, audit preparation, and executive risk assessment**.

## 33. Anti-Patterns to Flag on the Map

| Anti-pattern | Manifestation in the graph | Remediation |
|---|---|---|
| **Checklist theater** | Checklist YES connects directly to assurance PASS | Add assertion/test/evidence/quality gate |
| **Framework theater** | Requirement mapped to control ⇒ compliant | Verify implementation/operating effectiveness |
| **No population** | Only control instances with collected evidence exist | Reconcile expected asset scope |
| **Snapshot overreach** | Point-in-time config ⇒ "always secure" | Event/period coverage or bounded claim |
| **Untrusted provenance** | Evidence link without source/version | Capture metadata, integrity, and review |
| **UNKNOWN hidden** | Missing data dropped from denominator | Report UNKNOWN/NOT_TESTED and source health |
| **Exception laundering** | Approved deviation ⇒ control PASS | Keep risk/expiry/conditions separate |
| **PR merge = closure** | Action_taken ⇒ resolved_verified | Runtime negative tests and reviewer |
| **Vendor certificate = all controls** | Provider report supports customer MFA | Shared-responsibility mapping |
| **Pipeline green = release secure** | Build success supports runtime authz | Digest, required gates, runtime tests |
| **No logs = no incidents** | Zero detections ⇒ zero risk | Pipeline health, coverage, and backfill |
| **Restore job = DR readiness** | Backup success ⇒ business RTO PASS | Integrated DR test and security gates |
| **Aggressive average** | 99% PASS masks hard-gate FAIL | Material risk reporting |
| **No change invalidation** | Evidence PASS forever | Version/time/change-linked revalidation |
| **Unowned findings** | FAIL without owner/decision | RACI, escalation, deadlines |
| **Risk acceptance as compliance** | Internal approval ⇒ external obligation waived | Legal/contract applicability review |

**Common trait:** a critical reasoning path is shortened. The engineering lesson is always to look for **missing edges and evidence**.

## 34. Practical Exercise: Draw Your Own Map for a System

**Scenario:** an e-commerce platform operates APIs, cloud accounts, Kubernetes, IdP, KMS, managed database, payment provider, CI/CD, and SIEM. Simulated observations:

| Code | Observation |
|---|---|
| A | A new export API lacks object-level authorization negative tests |
| B | CI/CD SAST PASSed for artifact digest A; production runs digest B |
| C | A service role has a narrow direct IAM policy, but cross-account trust is unchecked |
| D | Audit collector from 2/10 production clusters lost source for 24 hours |
| E | Backup jobs `SUCCESS`; critical checkout lacks an integrated DR drill |
| F | Vendor has an assurance report, but customer MFA is unchecked |
| G | IAM security baseline changed versions after the last review |
| H | An exception for legacy admin access has expired |
| I | A vulnerability has a merged PR, no runtime re-test yet |
| J | Dashboard reports "90% compliant"; denominator only includes controls with records |
| K | Payment gateway times out in DR region and KMS recovery permissions unconfirmed |
| L | A suspected data exposure incident lacks evidence determining actual scope |

### 34.1. Tasks

1. Draw a **graph of at least 15 nodes** across 8 types: risk, objective, requirement, control, asset, assertion, evidence, finding, decision.
2. For A, create threat scenario, security objective, authorization control, negative test, and how to record UNKNOWN.
3. For B, point out the **missing edge** from CI evidence to runtime digest.
4. For C, design an effective IAM permissions map including principal, policies, trust, and sessions.
5. For D, distinguish **logging FAIL/DEGRADED** from **UNKNOWN** detection/incident claims.
6. For E/K, build a dependency graph of business recovery, RTO/RPO, KMS, network, audit, and payment gateway.
7. For F, draw the **provider/customer responsibility split**.
8. For G, record which evidence/assessments must be invalidated/re-evaluated when the baseline changes.
9. For H, distinguish approved exception, expired unresolved, and verified closure.
10. For I, list tests/evidence required before closing the finding.
11. For J, design **expected population denominator**, PASS/FAIL/UNKNOWN/NOT_TESTED, and data source health.
12. For L, distinguish possible exposure, confirmed vulnerability, confirmed incident, and unknown data impact.
13. Use **Claim–Argument–Evidence** to construct a top claim for tenant isolation with at least three subclaims.
14. Propose a **RACI** with owner, reviewer, risk approver, incident commander, and legal/privacy.
15. Create a YAML graph record with `nodes`, `edges`, `baseline_version`, `evidence_refs`, and `limitations`.
16. Calculate the example of 100 assertions, 80 with records, 70 validated, 55 PASS, 10 FAIL, 5 validated UNKNOWN, 10 unvalidated, 20 uncollected; state the exact 5 relevant ratios.
17. Identify at least 5 **hard-gate triggers** requiring escalation before release or out-of-band.
18. Establish **revalidation triggers** after release, IAM change, new account, vendor change, and DR failure.
19. Write a 200–300 word executive assurance brief: what is known, not known, risk, decision, and responsible owner.
20. Draw the **finding → remediation → deployment → runtime re-test → decision → monitoring** loop; explain why "ticket done" is not an outcome.
21. Distinguish checks at **design, implementation, and operating effectiveness**, choosing one specific evidence item per tier.
22. Write 10 falsifying questions to test whether assertions in the map are genuinely trustworthy.

### 34.2. Assessment Hints

- **A:** no test on export path → top tenant-isolation claim cannot achieve PASS.
- **B:** different digest → scan A does not prove production B.
- **C:** narrow direct grants do not prove narrow effective access across trust paths.
- **D:** source failure does not permit concluding no attacks occurred.
- **E/K:** backup success differs from business recovery RTO/RPO.
- **F:** provider report does not replace customer configuration evidence.
- **G:** versioned baseline is a validity condition for an assessment.
- **H:** expiry does not eliminate the deviation.
- **I:** remediation action is not yet verified.
- **J:** denominator suffers from selection bias.
- **L:** do not inflate suspected exposure into confirmed disclosure.
- **Outcome:** a good map helps locate **exact missing nodes/edges** and produces owned actions.

## 35. Self-Assessment Rubric for Map and Assurance Case

The rubric below is a learning framework, **not a certification standard**.

| Criterion | Weak map | Adequate map | Strong map |
|---|---|---|---|
| **Objective linkage** | Lists only tools | Has security objectives | Ties business impact, threats, and objective |
| **Requirements** | No source/version | Has control IDs | Has applicability and baseline version |
| **Scope/population** | Generic system only | Some asset IDs | Has inventory, instances, period, owner |
| **Edge semantics** | Every edge "related" | Some specific relations | Distinguishes implements/tests/supports/contradicts/invalidates |
| **Tests** | Checkbox YES | Has test IDs | Falsifiable assertions, negative paths, test scope |
| **Evidence** | Screenshot/self-declaration | Has file refs | Provenance, timestamps, quality, integrity, limitations |
| **Uncertainty** | Only PASS/FAIL | Has UNKNOWN | FAIL/UNKNOWN/NOT_TESTED/exception with proper semantics |
| **Risk handling** | No owner | Has finding | Has treatment, authority, re-test, residual risk |
| **Continuity** | One-time snapshot | Periodic review | Change invalidation, monitoring, and historical trace |
| **Reporting** | % green | PASS/FAIL counts | N, hard gates, source health, decisions |
| **Independence** | Self-signed | Peer review | Segregation commensurate with risk and reproducibility |
| **Cross-domain** | Isolated modules | Has dependencies | Sees shared failures, vendor/customer, and recovery |

Do not sum a total score and declare safety if a **material hard gate FAILs**. The rubric's purpose is to find **missing reasoning paths and evidence**, not to create new checklist theater.

## 36. Final Checklist: Is an Assurance Conclusion Ready for Decision?

### 36.1. Context

- [ ] Claim ties to business/security objective and risk scenario.
- [ ] Requirement/applicability and baseline version are clear.
- [ ] Scope: service, asset IDs, environment, data, and timeframe.
- [ ] Expected population has an independent source and owner.
- [ ] Critical hard gates and dependencies are identified.

### 36.2. Controls and Evidence

- [ ] Control instances are properly mapped to requirements.
- [ ] Design/implementation/operating effectiveness are not conflated.
- [ ] Test assertions have expected/observed and FAIL conditions.
- [ ] Positive/negative paths suitable for the objective were examined.
- [ ] Evidence refs trace to source, version, time, and provenance.
- [ ] Quality/completeness/freshness/integrity were verified.
- [ ] Source health and missing data are visible.
- [ ] Scans/tests from another release/asset are not used as PASS.
- [ ] Snapshot is not extrapolated to "always true" without period evidence.

### 36.3. Evaluation and Decision

- [ ] PASS/FAIL/UNKNOWN/NOT_TESTED/N/A/exception carry exact semantics.
- [ ] Hard-gate FAIL/UNKNOWN items are highlighted separately in the report.
- [ ] Findings have owner, impact, severity, due date, and escalation.
- [ ] Risk acceptance has authority and scope, without faking compliance.
- [ ] Remediation closure is based on verified evidence, not merely ticket status.
- [ ] Legal/vendor/DR obligations are evaluated by accountable parties.
- [ ] Revalidation is triggered after change/incident/drift.
- [ ] Historical reports and evidence remain retrievable.
- [ ] Residual risk, limitations, and next decisions are clear.
- [ ] Conclusion does not exceed the scope supported by evidence.

## 37. Summary: The Concept Map Is a Reasoning Tool, Not a Decorative Diagram

A trustworthy security assurance system is not measured by **number of security tools, checklist rows, policy PDFs, certificates, or green boxes**. It is measured by the ability to explain **how a claim relates to business objectives and risks**, **which controls support it, on which assets, in which period**, based on **which tests and evidence**, and how **findings/unknowns/residual risks** have been converted into action.

The concept map of `SECURITY_SECURITY_ASSURANCE` can be remembered as a chain:

**Business objective & risk → Security objective → Requirement/baseline → Control instance → Testable assertion → Evidence with provenance → Scoped assessment → Assurance claim → Decision → Remediation/exception/escalation → Re-test → Continuous monitoring.**

Every **change, incident, threat discovery, policy update, or asset expansion** can require part of the graph to be re-evaluated. **Gaps, FAILs, and UNKNOWNs** must always remain visible, never made to disappear for a dashboard or KPI. The ultimate goal is **verifiable security and accountable decision-making**, not creating an unfounded sense of safety.
