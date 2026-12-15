# RACI for Data Processing Activities

> **Chapter:** Roles and responsibilities  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle: purpose, minimization, transparency, data subject rights, Privacy by Design, sharing, retention, deletion, and impact assessment.  
> **Lesson scope:** Using a **RACI (Responsible, Accountable, Consulted, Informed)** matrix to assign responsibilities per **data processing activity**, from deciding purposes to technical implementation, operations, rights requests, incidents, and data deletion. Distinguishing **internal governance accountability under RACI** from **legal roles of entities deciding processing or processing on behalf of another**.

## Learning Objectives

After this lesson, learners will be able to:

1. Interpret the four symbols **R, A, C, I** accurately, explaining why a task row typically needs **one clear A** and capable R executors.
2. Distinguish **data controller/processor, joint controller scenarios, DPO, and internal task owners**, never confusing the `A` marker with statutory legal liability.
3. Build RACI by **purpose, activity, and live data flows**, rather than merely following an org chart.
4. Assign tasks across stages: defining purposes/bases, collection, notice, consent, data maps, security, sharing, derived data, retention, rights requests, DPIAs, and incidents.
5. Design accountability interfaces across **Product, Privacy/Legal, Engineering, Security, Operations, processing owners, and vendors**.
6. Spot governance failures: **missing A, multiple un-scoped A’s, informed-only roles given sign-off power, DPO forced to self-approve overseen work**, or “everyone is responsible” while nobody acts.
7. Link RACI to **tickets, data contracts, release gates, evidence, SLAs, escalations, and change workflows** so accountability works in real operations.
8. Practice tailoring the matrix for an online learning platform and test it against scenarios involving processors, deletion requests, and impact assessments.

## 1. Opening Scenario: Who Is Accountable When Data Keeps Flowing Out?

An online learning platform launches “Course recommendations from study progress.” Learners can disable it under Privacy settings. Product designs the toggle; Backend saves the state; Analytics still emits events to a vendor; Customer Support gets complaints; Security discovers data still leaves the boundary.

In the meeting:

- Product says: “I only own the UI.”
- Backend says: “The preference API succeeded.”
- Data Engineering says: “That topic belongs to Platform; I only consume.”
- Platform says: “We operate the broker; we don’t decide data contents.”
- Privacy says: “We advised on the purpose.”
- Vendor says: “We receive data per integration setup.”
- Support says: “We forwarded the ticket; nobody replied.”

Everyone may have done **part of a task**, yet nobody owned **ensuring the user’s choice enforced across the entire flow**.

> **RACI questions to answer:** Who *executes* blocking the event? Who is *ultimately accountable for the outcome*? Who must be *consulted before deciding*? Who needs *to be informed of results*? And at the vendor boundary, **which entity holds statutory/contractual duties**, beyond internal matrices?

A solid RACI table will not patch software bugs by itself. It establishes an **assignment, coordination, and accountability-proof mechanism** so defects do not fall between teams.

## 2. What Is RACI and What Is It Not?

| Symbol | Name | Check Question | Expected Behavior |
| --- | --- | --- | --- |
| **R — Responsible** | Executor(s) | Who directly does the work to finish the task? | Designs, configures, codes, runs jobs, tests, or responds per workflow. |
| **A — Accountable** | Ultimately accountable party **for that row in the matrix** | Who ensures completion to criteria and holds decision authority in scope? | Locks scope, priorities, confirms outputs, and handles failures. |
| **C — Consulted** | Consulted party | Who must give specialist input **before** decisions/actions? | Supplies privacy, legal, security, architectural, data, or user-need assessments. |
| **I — Informed** | Informed party | Who needs to know outcomes or changes to continue their work? | Receives proper updates; not an implicit approver. |

### 2.1. Two Crucial Distinctions

**R differs from A.** An engineer directly fixes consent handling (`R`), while the Engineering Lead confirms the fix works across all assigned flows (`A`). On small tasks, one role can hold `A/R` if it possesses both authority and capability.

**C differs from I.** Listing Privacy as `C` on adding a vendor means Privacy must be **consulted prior to signing/releasing**. Emailing Privacy after data already transferred accomplishes only “informed” (`I`), not consultation.

### 2.2. What RACI Does Not Solve Alone

RACI **is not**:

- A determination of legal basis for data processing.
- Proof that consent is valid.
- A processor contract or joint-controller agreement.
- A system access matrix; `R` grants no right to read all data.
- Proof that tasks succeeded; tests and evidence are still required.
- A transfer of statutory liability onto whoever holds the `A` marker.
- An excuse to ignore data subject duties when org charts get complex.

**RACI answers “who does and who governs the task,” while processing dossiers and law answer “what is permitted and which legal entity bears duties.”** Both layers must connect.

## 3. Never Confuse RACI “Accountable” With Statutory “Controller”

Under the **GDPR**, a *controller* is determined by deciding **purposes and means of processing**; a *processor* processes data **on behalf of the controller** under appropriate scope and conditions. Parties may also **jointly determine**, triggering *joint controllers* rules. Terms, definitions, and obligations in Vietnam or other regions may differ; check applicable law.

| Accountability Layer | Question | Example |
| --- | --- | --- |
| **Organization’s legal role** | Which legal entity decides purposes, and which processes on another’s behalf? | Platform operator decides purposes for account data; or processes course data under enterprise customer instructions. |
| **Internal RACI** | Which internal team owns each assigned task? | Product Owner is A for UX requirements; Engineering Lead is A for backend enforcement; Privacy is R/C for assessment. |
| **Inter-organizational contracts** | How do parties coordinate, report, protect, handle rights, and audit? | Service agreements, data processing terms, rights support protocols. |
| **Technical authorization** | Which service/user may read, transfer, or delete records? | RBAC/ABAC, service identities, purpose-bound access. |

**An internal A never replaces the legal entity’s statutory obligations.** Even if the Engineering Lead is A for the deletion API, the organization’s legal duty to honor erasure rights does not become that engineer’s personal statutory liability.

### 3.1. The DPO Should Not Become Approver of All Processing Activities

Within GDPR scope, the DPO handles tasks like advising, compliance monitoring, DPIA advice, and supervisory authority liaison under Articles 38–39, carrying independence and conflict-of-interest rules. Never turn the DPO into **A for organizational purpose decisions or accepting all risks** simply due to privacy expertise.

The DPO (where appointed and required/permitted by law) needs **timely consultation** and resources to work. A **Privacy Operations Lead** can hold A for internal intake workflow quality without equating to the DPO’s statutory duties.

### 3.2. Is Putting Vendor as R Internally Enough?

No. A vendor carries **execution duties by contract**. Yet the internal matrix must name who inside the organization is **A for coordinating and verifying vendor work**. Never push all responsibility onto a “Vendor” column and erase your organization’s role.

## 4. The Right Unit of Assignment Is Processing Activity, Not Department Name

Avoid vague RACI rows labeled “Security,” “Legal,” or “Privacy.” A processing activity must decompose finely enough for someone to verify deliverables.

### 4.1. Using a Processing Activity Inventory

For a learning platform, you might list:

| `processing_activity_id` | Purpose | Data | Main Processing Points |
| --- | --- | --- | --- |
| `course_progress` | Save progress to resume learning | Lesson, completion time, account ID | App → Learning API → DB → backup |
| `optional_recommendations` | Suggest optional lessons | Studied topics, interests, suggestion outputs | Learning event → Recommendation → cache |
| `marketing_email` | Send promotional emails | Email address, choice scope, messages | Campaign → queue → email provider |
| `optional_analytics` | Measure usage at approved granularity | Product events per data contract | SDK → collector → warehouse/vendor |
| `certificate_sharing` | Share certificates within chosen scope | Name, certificate, share link | Profile API → public/private link |
| `security_monitoring` | Detect anomalous access | Auth events and needed security signals | Identity → Security Monitoring |
| `rights_request_handling` | Intake/fulfill data rights | Requests, subject refs, minimal evidence | Privacy Intake → task service/vendor |

Each activity needs **assessed purpose, basis/conditions, owner, data categories, flows, and retention**. RACI is the governance execution layer over that inventory.

### 4.2. Split Tasks by “Verifiable Deliverables”

Never write “R: Backend — protect privacy” because completion cannot be verified. Replace with:

- “Implement `purpose_id` and consent-state checks at Recommendation Consumer.”
- “Block marketing emails pre-send if user withdrew.”
- “Verify fields emitted to vendor using data contract tests.”
- “Reconcile all destinations belonging to approved deletion request.”
- “Verify restores never resurrect stale choice states.”

**Each row needs a testable deliverable, one clear A, and at least one capable R.**

## 5. Internal Roles Commonly Participating in RACI

Organizations vary in team naming. Below, illustrative role codes are used:

| Code | Role | Contribution Scope |
| --- | --- | --- |
| **BO** | Business/Processing Owner | Governs purpose, need, safeguards, and outcomes within assigned scope; coordinates organizational duties. |
| **PM** | Product Manager/Feature Owner | Articulates requirements, priorities, user experience, and acceptance criteria. |
| **PR** | Privacy/Compliance Operations | Advises and coordinates privacy notices, rights workflows, impact assessments, and processing records. |
| **LE** | Legal/Regulatory Counsel | Identifies and advises on statutory conditions, contracts, exceptions, and complaints mechanisms. |
| **EN** | Engineering/Data/Platform Owner | Designs and operates APIs, databases, events, SDKs, warehouses, data maps, and enforcement mechanisms. |
| **SE** | Security/Incident Response | Access controls, threat modeling, security monitoring, incident handling, and notification coordination. |
| **OP** | Operations/Customer Support/Service Desk | Intake, ticket tracking, ops execution, user outreach, and reconciliation. |
| **DP** | DPO or independent advisor, if applicable | Advises, monitors, supports DPIAs, and corresponding independent tasks; not default processing decider. |

**These codes are for learning**, not mandatory job titles or departments. If an organization has three employees, one person may cover multiple codes while checking conflicts of interest, independence, and control effectiveness.

### 5.1. Distinguish “A Role” From “An Individual”

RACI should bind to an **accountable role**; project governance maps that role to the **current appointee, backup, on-call rotation, and escalation path**. Naming only one individual without backups stalls processes when that person resigns.

### 5.2. Outside the Internal Matrix

Vendors, partners, SaaS customers, or authorities belong in **interface agreements** or inter-organizational matrices, rather than casually sitting as columns inside your internal org chart as though directly managed teams.

## 6. Rules for Designing a Sound RACI Row

High-quality matrices remain consistent:

1. **One A per clearly described deliverable.** Two teams sharing “A” on one row leaves nobody making final calls.
2. **At least one R able to execute.** A row filled only with C/I executes nothing.
3. **A holds authority, resources, and escalation power.** Never assign A to someone who can only send reminder emails.
4. **C’s are consulted before decision milestones.** Never deploy first and “ask Privacy’s opinion” afterward.
5. **Do not make everyone C.** Consult only parties bringing real expertise or impact.
6. **I’s are updated purposefully.** Avoid broad emails carrying personal data.
7. **Distinguish internal sign-off from legal clearance.** Compliance reviews cannot be skipped by swapping A.
8. **Split rows when A’s collide.** If both Product and Platform need A, you probably merged two deliverables.
9. **Version RACI.** Changing owners, vendors, data, or systems triggers responsibility reviews.
10. **Every task produces outcome evidence.** A RACI sheet never counts as proof of completion.

### 6.1. When to Use A/R?

In small teams, one role can be **A/R**: executing and owning the outcome. This fits low-risk, conflict-free work. For sensitive activities, separate execution from verification—especially when law or policy requires independence.

### 6.2. Not Every Row Needs C and I

Routine technical tasks may involve only A and R. Add C/I only when someone needs consulting or informing. Avoid adding `I` solely so “every department shows up.”

## 7. Sample Matrix — Purpose, Transparency, and Collection Design

Legend: `A` accountable, `R` responsible, `C` consulted, `I` informed; `—` indicates no direct involvement in that task. Every row has **one A** and at least one R. Organizations must confirm concrete role assignments.

| Activity/Deliverable | BO | PM | PR | LE | EN | SE | OP | DP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Define processing purpose and necessity criteria | **A** | **R** | C | C | C | I | I | C |
| Assess basis/conditions for new purpose | **A** | C | **R** | **R** | I | I | I | C |
| Build data inventory and service data flow maps | **A** | C | **R** | I | **R** | C | C | I |
| Decide minimal dataset and processing scope | **A** | **R** | C | C | **R** | C | I | C |
| Draft and review privacy notice | **A** | C | **R** | C | I | I | I | C |
| Design feature choice/consent UX | C | **A** | **R** | C | **R** | C | I | C |
| Design backend purpose-policy enforcement rules | C | **R** | C | I | **A** | C | **R** | I |
| Design profile protection and default visibility | C | **A** | C | I | **R** | C | I | C |
| Enforce access controls for sensitive data | I | C | C | I | **R** | **A** | **R** | I |

This is a **hypothetical organizational matrix**, not mandatory assignment. For instance, in “processing basis,” BO owns the business decision within legal bounds while PR/LE execute specialist analysis. If law or policy demands separate advice/approval, decisions must never skip that step.

### 7.1. Why Does PM Hold A on Consent UI While BO Retains Legal Accountability?

That row’s concrete deliverable is **feature user experience**. PM owns delivering UX; BO still governs the processing activity and the organization retains statutory liabilities. To show overall purpose sign-off, create a separate row “Decide launching processing activity” with authorized A—**never cram two outcomes into one row**.

### 7.2. Why Does EN Hold A on Policy Enforcement?

That is technical accountability ensuring defined entry points enforce rules. BO/PR still shape purpose and requirements, yet **verifying data-blocking mechanics** belongs to the Engineering owner. If a vendor/consumer sits outside Engineering, add a dedicated communication and reconciliation task.

## 8. Sample Matrix — Sharing, Retention, and Lifecycle Operations

| Activity/Deliverable | BO | PM | PR | LE | EN | SE | OP | DP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Approve purpose/scope of vendor sharing | **A** | **R** | C | C | C | C | I | C |
| Execute vendor security & access review | I | C | C | C | **R** | **A** | C | I |
| Review contracts/data processing terms | **A** | C | **R** | **R** | C | C | I | C |
| Implement data contracts and recipient allowlists | I | **R** | C | I | **A** | C | **R** | I |
| Define purpose-based retention/deletion policy | **A** | C | **R** | C | C | C | **R** | C |
| Configure TTL/retention in DB, topics, caches, logs | I | C | C | I | **A** | C | **R** | I |
| Reconcile data at vendors and subprocessors | **A** | I | **R** | C | C | C | **R** | I |
| Test backup/restore preserves rights states | I | I | C | I | **A** | **R** | **R** | I |
| Review schema/event consumer/purpose changes | C | **R** | C | C | **A** | C | **R** | I |

### 8.1. Anchor the Matrix to Data Lifecycle Stages

From purpose definition to deletion, records traverse multiple systems. Assigning duties only through the primary DB while ignoring warehouses, logs, DLQs, vendors, or backups breaks accountability at boundaries.

A complete RACI follows the **data flow map**. Adding an outbound stream requires named owners to:

- Assess purpose and necessity;
- Approve scope/recipients;
- Implement field bounds and transfer conditions;
- Test live behavior;
- Manage recipient retention/rights;
- Reconcile upon stopping processing or changing vendors.

### 8.2. Do Not Mistake Vendor Contracts for Technical Outcomes

A clause requiring vendors to erase data does not prove they erased data for a specific request. The matrix must assign **R** to the team dispatching and tracking requests, and **A** to the party ensuring coordination until sufficient evidence arrives.

## 9. Sample Matrix — Data Subject Rights, DPIA, and Incidents

| Activity/Deliverable | BO | PM | PR | LE | EN | SE | OP | DP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Intake and triage data requests | I | I | **A** | C | I | I | **R** | C |
| Risk-tiered verification of requester standing | I | I | **A** | C | C | C | **R** | C |
| Decide rights scope and applicable exceptions | **A** | I | **R** | **R** | C | C | C | C |
| Execute access/edit/delete across services | I | I | C | I | **A** | C | **R** | I |
| Reconcile results across all sinks and vendors | I | I | **A** | C | **R** | C | **R** | C |
| Approve rights response wording | **A** | I | **R** | C | C | I | **R** | C |
| Screen PIA/DPIA need and build assessment file | **A** | C | **R** | C | C | C | I | C |
| Implement privacy-assessment remediations | C | **R** | C | I | **A** | **R** | **R** | I |
| Investigate and contain personal data incidents | I | I | C | C | **R** | **A** | **R** | C |
| Assess incident notification/reporting duties | **A** | I | **R** | **R** | C | **R** | C | C |
| Periodically review processing records and privacy risks | C | I | **A** | C | **R** | C | **R** | C |

### 9.1. “Execute Deletion” Row Transfers Zero Decision Power to Engineers

EN is A for **technical execution quality**, not deciding applicable law or deletion exceptions. Erasure scope and basis were approved in the prior row. If executors spot flawed or incomplete decisions, they **escalate**, never expanding deletion scope on their own.

### 9.2. Rights Execution Across Multiple Services

When PR is A for reconciliation, PR must hold authority to demand statuses/evidence from executors, vendors, and Operations. Without that authority, RACI is paper-only. Assign **task owners** per system with real deadlines; avoid unmonitored group inboxes.

### 9.3. Advisory Role of the DPO

The DP column illustrates **consultation and independent oversight duties when a DPO exists**. It waives no statutory DPO responsibilities. Check actual laws and structures to confirm mandatory consultation timings, reporting lines, and conflict-of-interest rules.

## 10. RACI and Controller–Processor Duties in SaaS

A learning platform provider may:

- Independently decide purposes for direct users’ account data.
- Process grades and learning progress **under instructions from enterprise/school customers**.
- Engage external email, cloud, or analytics services supporting defined activities.

**Roles must be evaluated per processing activity**, never slapping one label “we are always a processor” across all data.

### 10.1. Example Inter-Organizational Division of Responsibilities

| Activity | Enterprise Customer Deciding Purposes | SaaS Provider Processing on Instructions | Infra Vendor / Subprocessor |
| --- | --- | --- | --- |
| Purpose of using grades for training evaluation | Decides purpose and conditions per actual role | Operates within instructions and contract | Never adds independent purposes |
| Configure customer report permissions | Defines who may access per appropriate policy | Enforces authorization and audit via service | Restricts access per contract |
| Learner progress deletion request | Evaluates rights, basis/exceptions, and decides per actual accountability | Assists executing valid instructions and supplies evidence | Assists within contract scope |
| Data incident in SaaS infrastructure | Coordinates meeting its own obligations | Detects, handles, notifies responsible party per applicable terms | Supports reporting/controls per agreement |
| Sharing data with new provider | Assesses/authorizes per role and agreement | Assesses conditions, bounds, deploys only if permitted | Processes strictly per agreed duties/conditions |

This table is a responsibility model and **does not conclude exact legal roles** for every party. Under GDPR, Article 28 processor contracts, Article 26 joint-controller arrangements (if any), and related duties apply per case. Vietnamese law carries its own rules, terms, and conditions requiring review.

### 10.2. Internal Matrices Never Replace Contract Terms

Even when a SaaS customer is the entity deciding processing for an activity, the provider still needs an **internal RACI** knowing who receives instructions, verifies validity, executes, reconciles, and reports back.

If an instruction appears unlawful or outside agreed scope, trigger appropriate escalation rather than **blindly obeying merely because a partner holds A** in an internal chart.

### 10.3. Jointly Deciding Processing

When two organizations genuinely co-determine purposes and means in an activity, putting an R/A for each in a project table does not establish or execute statutory duties. Analyze roles and establish transparent allocation of responsibilities per applicable law.

## 11. Handoffs Where Accountability Easily Drops

RACI brings maximum value at **team or system boundaries**.

### 11.1. Product → Privacy → Engineering

Product proposes personalization; Privacy/Legal assesses purposes and data; Engineering builds policy gates.

If Product has not locked “which data is used,” Privacy cannot assess adequately. If Privacy advises checking consent at processing time yet Engineering checks only at button click, a gap opens between **policy design** and **implementation**.

Require handoff artifacts: purpose ID, purpose version, data contract, consent/choice state, allowed destinations, retention, acceptance tests, and review decisions.

### 11.2. Engineering → Platform/Data

Backend emits `lesson.completed` unaware a third consumer subscribed to the broker. Maintain a `consumer registry` and release gate with a clear **A** for authorizing new consumers; avoid vague norms like “whoever wrote the code owns it.”

### 11.3. Privacy/Operations → Vendor

Privacy opens a stop-processing request with a vendor; vendor replies “Accepted”; Operations marks it done. Assign an **A for outcome reconciliation**, avoiding mistaking request acceptance for completion.

### 11.4. Incident Response → Legal/Privacy

Security contains an intrusion; PR/LE must evaluate affected personal data and notification/reporting duties. Never treat patching the vulnerability as proof zero data obligations remain.

## 12. Executable Workflow: From Proposal to Release

~~~mermaid
flowchart TD
    P["Product proposes new data processing"] --> I["Inventory: purpose, data,<br/>subjects, systems, recipients"]
    I --> BO["Business/Processing Owner<br/>locks scope and accountability"]
    BO --> PR["Consult Privacy / Legal<br/>on processing conditions & notices"]
    PR --> RISK["Privacy risk assessment<br/>and DPIA/PIA if needed"]
    RISK --> EN["Engineering + Security<br/>design safeguards"]
    EN --> TEST["Test enforcement,<br/>retention, rights, and vendors"]
    TEST --> G{"Sufficient evidence<br/>and release conditions?"}
    G -->|"No"| FIX["Named owner fixes gaps<br/>and re-evaluates"]
    FIX --> EN
    G -->|"Yes"| A["Authorized A accepts<br/>deliverable outputs"]
    A --> REL["Controlled release"]
    REL --> MON["Monitor, fulfill rights,<br/>and review on changes"]
~~~

Each box needs appropriately leveled **A/R**, yet no single individual must be A for every decision in the chart. Mandatory legal steps, DPIAs, and high-risk controls must follow proper workflows—never bypassed merely because a project manager agrees.

### 12.1. Example RACI-Linked Release Checklist

| Pre-Release Condition | A | R | Evidence |
| --- | --- | --- | --- |
| Purpose and data approved | BO | PM, PR | Purpose record, legal review |
| Data flow/consumer map updated | BO | EN, PR | Data map, schema/consumer registry |
| Transparent choice UX, zero dark patterns | PM | PM/EN, PR | UX tests, approved copy |
| Processing conditions checked at enforcement points | EN | EN/OP | Integration tests, network tests, queue tests |
| Access controls and secure logging | SE | EN/SE | Security tests, logging review |
| Retention/deletion and rights workflows ready | BO | PR, EN, OP | Retention policy, DSAR tests |
| Vendors reviewed and controlled | BO | PM, PR, LE | Contracts, assessments, technical evidence |
| DPIA/PIA or risk review finished if needed | BO | PR, EN, SE | Assessment file and proper decisions |

This table summarizes outputs; break large items into issue-tracker tasks so “BO A for everything” does not overload one role.

## 13. Practical RACI for Data Subject Rights Requests (DSAR)

A learner requests eligible erasure. Systems span `Account DB`, `Learning DB`, `Analytics Warehouse`, `Email Provider`, `Search Index`, and backups.

### 13.1. Per-Stage RACI

| Stage | A | R | C | I |
| --- | --- | --- | --- | --- |
| Intake, timestamping, and triage | Privacy Operations Lead | Service Desk | Legal on hard triage | Business Owner |
| Standing verification as needed | Privacy Operations Lead | Identity/Support | Security, Legal | Coordinator |
| Determine right, scope, and exceptions | Business/Processing Owner | Privacy + Legal | Data Owners, Security, DPO if any | Support |
| Dispatch tasks to relevant stores | Rights Coordinator Lead | Service Owners | Privacy | Response owner |
| Execute in Learning DB | Learning Engineering Lead | Learning Executor | Privacy, Security if needed | Rights Coordinator |
| Execute in Analytics Warehouse | Data Platform Lead | Data Executor | Privacy, Business Owner | Rights Coordinator |
| Request and confirm with vendor | Vendor Operations Owner | Vendor Coordinator | Privacy + Legal | Rights Coordinator |
| Reconcile full-scope evidence | Privacy Operations Lead | Rights Coordinator + Service Owners | Legal, DPO if applicable | Business Owner |
| Send approved reply to right person | Business/Processing Owner | Privacy/Support | Legal if needed | Service Owners |

Every row has one task-level A. Similar titles may belong to one person in small orgs, yet pair with conflict controls, access checks, and backups.

### 13.2. Execution Sequence and Evidence

~~~mermaid
sequenceDiagram
    participant U as Learner
    participant IN as Privacy Intake
    participant BO as Processing Owner
    participant CO as Rights Coordinator
    participant LE as Learning Service
    participant WH as Warehouse
    participant VD as Vendor
    U->>IN: Submit scoped erasure request
    IN->>IN: Intake and verify appropriately
    IN->>BO: Present scope, basis, and exceptions
    BO-->>CO: Approved decision
    par Execute per data map
      CO->>LE: Task + scope + request ID
      CO->>WH: Task + scope + request ID
      CO->>VD: Contractual request
    end
    LE-->>CO: Commit outcome + evidence
    WH-->>CO: Outcome/exception + evidence
    VD-->>CO: Accepted or applied
    CO->>CO: Reconcile pending tasks and sinks
    CO-->>IN: Provable outcome
    IN-->>U: Accurate outcome response
~~~

`VENDOR_REQUEST_ACCEPTED` does not equal `VENDOR_APPLIED`. RACI must ensure **A for reconciliation** never closes tickets just because another team sent a request.

### 13.3. Response Deadlines

Deadlines follow right type and applicable law, never set unilaterally by a RACI table. The A must ensure tasks carry **matching deadlines, escalations, and outcome notices**, rather than dumping tasks on another team and assuming obligations vanished.

## 14. RACI for Consent and User Choice Management

If a feature relies on consent, tasks can include:

1. Define purpose and processing conditions.
2. Design notice and choice mechanisms.
3. Log GRANT/DENY/WITHDRAW events with timestamps and versions.
4. Place checks at SDKs, APIs, consumers, queues, and vendors.
5. Sync changes across devices, preventing stale GRANTs overwriting withdrawals.
6. Halt new processing when choice expires or revokes.
7. Assess collected legacy data and separate erasure/restriction rights.

### 14.1. Questions Needing Explicit A/R

- **Who is A** for determining whether the purpose genuinely relies on consent? Never assume merely because Product calls it “optional.”
- **Who is A** for usable withdrawal UI? Does someone run usability tests?
- **Who is A** for authoritative state? How are offline devices and retries handled?
- **Who is A** for ensuring marketing queues stop sending after WITHDRAW?
- **Who is A** for vendor confirmations if partners miss events?
- **Who is A** for evaluating historical data post-withdrawal?

RACI turns “respect user choice” from a slogan into testable tasks.

### 14.2. Close Gaps Between UI and Backend

If PM holds A only for UI and EN holds A only for APIs while nobody owns **end-to-end testing**, bugs like “UI OFF yet data still transmits” appear. Add a dedicated deliverable: **“Verify purpose-scoped processing halts across all service boundaries”** — A holds end-to-end release-gate sign-off, R includes Engineering/QA, with Privacy consulted.

## 15. RACI for Privacy Impact Assessments and Risk

An impact assessment is not creating one “DPIA.pdf” and leaving Privacy to shoulder everything.

### 15.1. Splitting Six Deliverables

| Deliverable | Suggested A | Suggested R | Mandatory C to Evaluate Contextually |
| --- | --- | --- | --- |
| Processing, purpose, system description | Processing Owner | Product + Engineering | Privacy |
| Screen need for PIA/DPIA per law and risk | Processing Owner | Privacy | Legal, DPO if any |
| Describe individual harm scenarios | Processing Owner | Privacy + Data Owners | Security, Legal, fitting user advocates |
| Propose and deploy risk mitigations | Engineering Owner for technical deliverables | Engineering + Platform | Privacy, Security |
| Re-assess residual risk post-controls | Processing Owner | Privacy + Engineering | Legal, Security, DPO if any |
| Deploy/non-deploy decision within rules | Authorized tier per policy | Processing Owner | Privacy/Legal/DPO per duties and assessment |

**Suggested A’s never supersede statutory duties.** Under GDPR Article 35, the DPO is consulted on DPIAs per rules; never default the DPO into deciding purposes or accepting risk on the organization’s behalf.

### 15.2. Never “Sign Off” Unacceptable Risks

If an activity lacks a processing basis or mandatory DPIA/steps remain unfinished, having BO or an executive hold A never legitimizes launch. Add rows for **statutory condition verification** and **stop/escalation rules** alongside residual risk acceptance.

## 16. RACI During Personal Data Incidents

An incident can be both Security and privacy. Different tasks need different A’s:

| Task | A | R | Key C/I |
| --- | --- | --- | --- |
| Intake alert and activate incident playbook | Incident Commander | Security Operations | Engineering, Privacy notified per rules |
| Isolate component and halt leak flow | Security Lead | Security + Engineering | Service Owner, Privacy |
| Investigate affected systems, data, and subjects | Incident Commander | Security + Data Owners | Privacy, Legal |
| Determine statutory notification/reporting duties | Designated Processing/Legal Decision Owner | Privacy + Legal | Security, DPO if any |
| Approve notice/remediation wording to individuals | Authorized tier per policy | Privacy + Communications | Legal, Security |
| Fix vulnerability and test non-recurrence | Engineering Lead | Engineering + Security | Privacy, Product |
| Post-mortem and update risk register/RACI | Privacy Governance Lead | Privacy + Incident Team | Processing Owner, Legal |

### 16.1. Incident Check Example

A student export file gets mis-sent. Incident Commander holds A for investigation and cutting sharing; Legal/Privacy assesses statutory data obligations; Engineering blocks the bad export path; Customer Support helps contact individuals using approved copy.

If “Security” holds sole A for every row, workflows risk overlooking **privacy harms, notification text, and legal duties**. Assign by **deliverable** rather than equating incidents with technical patching alone.

## 17. Data Contracts and Handoff Criteria Make RACI Work

RACI fails if R does not know what “done” looks like.

### 17.1. Attach Completion Criteria to Every Task

Example task `IMPLEMENT_PURPOSE_GATE`:

| Attribute | Example Content |
| --- | --- |
| Task | Block personalization events lacking valid choice |
| Processing activity | `optional_recommendations` |
| A | Recommendation Engineering Lead |
| R | Backend/Consumer Team |
| C | Privacy, Product, Security |
| I | Rights Operations |
| Input | Purpose policy, consent state, revision, event schema |
| Output | Consumer drops events missing conditions |
| Acceptance test | GRANT/DENY/WITHDRAW, stale events, retries, disconnects |
| Evidence | Test reports, metadata outcome logs, change references |
| Deadline | Approved release milestone, no arbitrary promises |
| Escalation | Engineering Lead → Processing Owner if release criteria fail |

If policy inputs or vendor contracts are missing, R teams hold authority to flag **blocked dependency** instead of assuming “allow by default” to close tickets.

### 17.2. Data Contracts as Accountability Protocols

A strong `data_contract` specifies:

- Approved `purpose_id` and processing activity;
- Source producer and destination recipients;
- Allowed fields and data categories;
- Consent/choice or corresponding basis conditions where applicable;
- Retention bounds and storage regions;
- Schema version and owner;
- Rights handling and change/deletion rules;
- Behavior when conditions cannot be verified;
- Tests and evidence required before adding consumers.

RACI links each accountability field to a concrete role and deliverable, instead of saying “Data team owns everything.”

## 18. YAML Template: RACI Bound to Processing Activity and Release Gate

~~~yaml
processing_activity_id: optional_recommendations
raci_version: "1.0"
title: "Course recommendations based on progress"

legal_context:
  role_assessment_ref: APPROVED_ROLE_ASSESSMENT_REQUIRED
  purpose_review_ref: APPROVED_PURPOSE_REVIEW_REQUIRED
  applicable_law_review_ref: ACTUAL_LEGAL_REVIEW_REQUIRED

role_directory:
  BO: "processing_owner_role"
  PM: "product_owner_role"
  PR: "privacy_operations_role"
  LE: "legal_counsel_role"
  EN: "recommendation_engineering_owner_role"
  SE: "security_owner_role"
  OP: "service_operations_role"
  DP: "dpo_if_appointed"

tasks:
  - task_id: PURPOSE_APPROVAL
    deliverable: "Purpose, data, and basis assessed"
    A: BO
    R: [PM, PR]
    C: [LE, EN, DP]
    I: [OP]
    evidence_required:
      - approved_processing_record

  - task_id: PRIVACY_CONTROLS
    deliverable: "Block processing per choice and purpose"
    A: EN
    R: [EN, OP]
    C: [PR, SE, PM]
    I: [BO]
    evidence_required:
      - integration_test_report
      - recipient_allowlist_review
      - withdrawal_replay_test

  - task_id: RELEASE_PRIVACY_GATE
    deliverable: "Review processing conditions, tests, and risks pre-release"
    A: BO
    R: [PR, EN]
    C: [LE, SE, PM, DP]
    I: [OP]
    evidence_required:
      - legal_conditions_review
      - privacy_risk_decision
      - technical_enforcement_results

governance:
  effective_from: "SET_AFTER_APPROVAL"
  next_review: "ON_MATERIAL_CHANGE"
  triggers:
    - purpose_change
    - data_schema_change
    - new_consumer_or_vendor
    - retention_change
    - rights_incident_or_control_failure
~~~

This is an **illustrative YAML, not an approved config**. Replace `APPROVED_*_REQUIRED` values with real records; `DP` applies only when the role is established. Role codes never grant data access privileges automatically.

### 18.1. Avoid Turning RACI Files Into Sensitive Personal Data Lists

`role_directory` may reference functional groups and on-call rotations in internal directories. Never put national IDs, personal account details, or passwords into responsibility docs.

### 18.2. Version Every Change

When adding an analytics vendor or switching service ownership, update `raci_version`, effective dates, scope, deliverables, approvers, and change evidence. Never overwrite a point-in-time approved matrix and lose audit history of who was accountable when an event occurred.

## 19. Checking RACI Quality With Automated Rules

Large matrices easily suffer flaws:

- A row lacks an A.
- Two A’s coexist on an unsplit deliverable.
- Zero R’s assigned.
- A role code missing from the directory.
- A lacks authority or a backup.
- Critical tasks omit evidence or deadlines.
- DPO assigned A on decisions compromising independence.
- Vendor listed as sole A while the org still must coordinate.
- Data rights tasks disconnected from service owners.

### 19.1. Basic Validation Pseudocode

~~~text
function validateRaci(activity):
    for task in activity.tasks:
        assert task.id is unique
        assert task.deliverable is specific_and_testable

        accountableRoles = normalize(task.A)
        responsibleRoles = normalize(task.R)

        assert count(accountableRoles) == 1
        assert count(responsibleRoles) >= 1

        for role in union(task.A, task.R, task.C, task.I):
            assert role is defined in role_directory

        assert task.A has documented_authority_for(task)
        assert task.evidence_required is not empty for critical_tasks

        if task.is_legal_gate:
            assert required_legal_privacy_reviews_are_present

        if task.involves_external_processor:
            assert internal_vendor_coordination_owner_exists

        if task.is_high_impact:
            assert escalation_and_reviewer_are_defined

    assert role_directory_has_backup_owners
    assert review_triggers_cover_material_changes
    return validation_report
~~~

This is **pseudocode**, not a legal authority validator. A script checks structure, yet cannot tell whether picking “EN as A for legal clauses” makes sense without governance review.

### 19.2. Distinguish Syntax Checks From Substantive Checks

**Syntax:** every row has exactly one A, ≥1 R, defined roles, unique task IDs.

**Substance:** does A truly hold authority? Were C’s consulted before decisions? Were vendors, backups, data lineage, or affected user groups missed? Does risk acceptance fit proper authority and applicable law?

Both are required.

## 20. Decision Rights Principles and Handling Conflicts

Often Product wants to launch quickly while Privacy/Legal or Security raises unresolved issues.

### 20.1. RACI Never Lets A Override a “Hard Stop”

If mandatory conditions fail—such as unestablished processing conditions, missing legally required DPIA, or unmitigated severe risk—the release A **may not treat internal governance authority as a pass to skip them**.

Enforce **stop, escalate, remediate, re-review** with proper specialist authorities.

### 20.2. When Two People Both Want to Be A

Example: PM owns UX release, EN owns backend enforcement.

Do not pick one arbitrarily; **split deliverables**:

- “UX displays clear choices and working withdrawal” → PM A.
- “Backend enforces live state at all assigned entry points” → EN A.
- “Processing activity satisfies approved release conditions” → BO A, with specialist reviews per workflow.

### 20.3. When A Cannot Control a Vendor Directly

Do not assign a junior staffer A for “Vendor deletes data” if they can only file a ticket. Split:

- “Send contractual request” — Vendor Coordinator R, Vendor Operations Owner A.
- “Execute vendor-side request” — vendor’s duty under contract and legal role.
- “Verify confirmation/reconcile with data rights” — Privacy Operations Lead A, Vendor Coordinator R.

This reflects **control boundaries without abandoning coordination accountability**.

## 21. Escalation, Backups, and Handling Stalled Work

A RACI naming roles without on-call coverage, deadlines, and escalation rights quickly decays.

### 21.1. Suggested Operational Structure

| Component | Example |
| --- | --- |
| **Task owner (R)** | A service owner executing tasks in a concrete system. |
| **Accountable owner (A)** | Person verifying task deliverable outcomes. |
| **Backup owner** | Alternate covering when primary owner is unavailable. |
| **Deadline policy** | Deadlines matching task nature and applicable law, no arbitrary promises. |
| **Escalation trigger** | Overdue tasks, security bugs, silent vendor, unclear policy, out-of-scope data. |
| **Escalation path** | Service Lead → Processing Owner → Privacy/Legal/Incident governance per case. |
| **Evidence** | Test reports, transaction refs, vendor acknowledgements, or review rulings. |
| **Closure criteria** | Verified outcome or properly handled exception, not just ticket status toggles. |

### 21.2. What Must Informed (I) Parties Receive?

Informed roles need only task metadata, e.g., request ID, task type, status, release impact. Never send full study records, ID verification docs, or sensitive data to wide email lists just because everyone holds `I`.

### 21.3. Handling Urgent Incidents

During incidents, on-call responders may need authority to block flows temporarily. RACI should define **emergency action authority**, followed by privacy/legal assessment and evidence logging—instead of waiting on full consultation while data leaks live.

## 22. Common Mistakes When Building Privacy RACI

| Anti-pattern | Symptom | Consequence | Fix |
| --- | --- | --- | --- |
| **Everyone accountable** | A assigned to Product, Privacy, and Security on one row | Unclear who decides and handles failures | Split smaller deliverables, one A per row |
| **No responsible party** | Only A plus many C/I’s | Nobody executes | Assign capable R with deadlines and resources |
| **Privacy owns all privacy work** | PR always A/R, Engineering and Product only I | Zero enforcement in live services | BO/PM/EN own their respective parts |
| **DPO is universal approver** | DPO is A for purposes, risks, DPIAs, and execution | Conflict risk and muddled obligations | Advise/monitor in role; decision owners hold A |
| **Legal consulted after launch** | LE marked C yet sent docs post-release | Cannot adjust before decisions | Enforce review gates and consultation SLAs |
| **Vendor owns deletion** | Internal team drops task once API hits vendor | Nobody verifies results | Internal A for coordination; track accepted/applied |
| **One matrix for everything** | One row “Data privacy compliance” for all processing | Missing boundaries and evidence | Build per activity and deliverable type |
| **No data map link** | RACI ignores logs, warehouses, backups | Misses data during deletion or sharing | Link tasks to data maps/consumer/vendor registries |
| **RACI never updated** | A leaves, vendor changes, sheet stays stale | Handoffs fail and ownership vanishes | Versioning, review triggers, backup owners |
| **RACI equals access control** | Granting R to support gives read-all access | Out-of-duty data exposure | Separate technical least-privilege authorization |
| **Ticket closed, no evidence** | Teams declare DONE without checks | False rights replies or lingering risk | Acceptance criteria and evidence manifests |
| **A without authority** | A cannot allocate resources or stop release | Plans stay unexecutable | Assign A with authority or define escalation |

### 22.1. Test With “What If That Person Goes on Leave?”

If an A takes two weeks off, can the team identify the backup, open tasks, release blockers, and where evidence lives? If not, build a **role directory**, backup owners, status dashboards, and handover protocols.

## 23. Measuring RACI Assignment Effectiveness

Do not merely count written tables. Check whether RACI drives accurate execution.

| Metric | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| % of processing activities with clear owners | Accountability coverage | Does not prove activity is lawful |
| % of tasks with one A and ≥1 R | RACI structural quality | Does not prove A holds real authority |
| Privacy tasks delayed by unclear owner | Assignment gaps | Analyze root cause rather than blaming staff |
| % of vendor/schema changes reviewed on time | Design-change control | Never count CC emails as substantive reviews |
| % of controls with verified evidence | Execution level | Never credit risk reduction for planned controls |
| Time to route rights tasks to right service owner | Coordination capability | Avoid expanding ticket data beyond scope |
| Unconfirmed vendor requests | Dependencies needing escalation | Separate accepted from applied |
| Deletions/withdrawals reversed on restore | Lifecycle and ops risk | Require verified restore tests |
| Incidents missing handoff/privacy review | Incident governance effectiveness | Track team accountability without exposing personal details |
| % of RACIs reviewed upon material change | Freshness | Never update merely to hit KPIs |

Dashboards should carry only necessary metadata. Never expose a company-wide dashboard displaying individual learners’ privacy request histories.

## 24. Comprehensive Case: Adding a Learning Analytics Vendor

### 24.1. Context

`LearningHub` runs an internal `Learning Service` and `Analytics Warehouse`. Product wants a vendor to measure engagement. Initial proposal emits per event:

~~~json
{
  "learner_id": "LEARNER-EXAMPLE-1",
  "course_id": "course-security-101",
  "event_name": "lesson_completed",
  "occurred_at": "2026-11-30T02:10:00Z",
  "device_metadata": "DETAILED_DEVICE_INFORMATION"
}
~~~

The team includes PM, BO, PR, LE, EN, SE, OP, and the vendor. Product wants to ship in one sprint. The vendor already supplied an API key, yet clarity is missing on:

- Purpose and basis for the new activity;
- Minimal data genuinely needed;
- Consent or choice scope/conditions if applicable;
- Data flows and vendor subcontractors;
- Retention, rights execution, and stop-sending mechanisms;
- Who approves, who implements, who tests, and who reconciles post-launch.

### 24.2. Poor RACI

A single table:

| Task | Product | Engineering | Privacy | Vendor |
| --- | --- | --- | --- | --- |
| “Add analytics” | A | A | I | R |

Broken because **two A’s cover an overly broad task**, Privacy learns only post-decision, and the vendor is R while nobody internally owns checking data flows and rights.

### 24.3. Decompose and Reassign

| Deliverable | A | R | C | Evidence |
| --- | --- | --- | --- | --- |
| Specific business need and purpose | BO | PM | PR, LE | Purpose proposal, lower-data options |
| Basis/conditions and transparency | BO | PR, LE | PM, DPO if any | Assessment docs, notices/consent if needed |
| Data contracts and data maps | EN | EN, Data Platform | PR, SE | Schema allowlist, outbound flows |
| Vendor assessment and contract | BO | Vendor Coordinator, LE | PR, SE | Assessment/contract under applicable law |
| SDK, event, and policy gate protections | EN | SDK/Backend/Data Teams | PR, SE | Pre/post choice tests, retries, queues |
| Retention/deletion/vendor rights rules | BO | PR, OP, EN | LE | Retention records, task workflows, tests |
| Risk review, PIA/DPIA when needed | BO | PR, EN | LE, SE, DPO | Assessment file, mitigations |
| Verified release conditions | BO | PM, EN, PR | LE, SE | Release checklist and test results |
| Post-launch operational monitoring | EN | OP, Data Platform | PR, SE | Data-limit dashboards, incident triggers |
| Reconcile vendor-linked rights requests | PR | OP, Vendor Coordinator | LE, EN | Tickets, accepted/applied evidence |

**A roles here belong to deliverable scopes**, not replacing legal-role analyses of the organization and processors. In data rights tasks, PR holds A for **internal reconciliation processes**, not deciding purposes in place of the controller.

### 24.4. Two Critical Design Changes

**First: minimization.** Analytics needs course completion rates, not raw device metadata or persistent IDs on every event. Explore aggregation or granularity reduction before handing personal data to a vendor.

**Second: choice conditions and enforcement.** If purpose depends on consent, block SDKs/events to the vendor until valid conditions exist, stop post-withdrawal, and recheck on job runs. Placing a `privacy_notice_link` in UI never replaces backend controls.

### 24.5. Post-Launch Incident Detection

Suppose post-launch tests reveal the vendor still receives data from withdrawn accounts.

- EN holds A to cut the technical flow in assigned services; EN/SE hold R to fix and test.
- Incident Commander takes coordination if incident thresholds trigger; Security/Engineering investigate.
- BO, PR, LE assess impact, obligations, and handling of transferred data.
- Vendor Coordinator tracks vendor confirmation of matching measures.
- PR/OP coordinate rights requests and appropriate replies.
- Decision-makers deciding to continue/halt the feature must hold proper authority grounded in statutory conditions and risk review.

Never blame a single “toggle owner” when ownership over event brokers and recipients was never designed.

## 25. Exercise: Inspect and Fix a Flawed RACI

### Prompt

A project processing personal data has this matrix:

| Task | PM | Privacy | Engineering | Security | Support |
| --- | --- | --- | --- | --- | --- |
| Define purpose and basis | A | I | R | — | — |
| Design consent UI | A | I | R | — | — |
| Check processing post-withdrawal | — | A | C | I | R |
| Delete data in warehouse | — | A | I | C | R |
| Report data incidents | A | A | R | R | I |
| Coordinate vendor | — | — | R | I | — |

Evaluate:

1. Which rows lack A or have too many A’s?
2. Does “Define purpose and basis” engage enough specialist roles?
3. Who can actually code/test stopping processing after withdrawal?
4. Can Support directly delete warehouse data? If not, how should R/A shift?
5. Which distinct tasks are merged into “Report data incidents”?
6. Is anyone internally accountable for vendors and data rights?
7. Which verifiable deliverables should be added to the table?
8. In a small org, if one person covers Product and Privacy, how are conflicts and decision rights protected?
9. If the same service acts as processor for enterprise customers yet controller for account data, at which layer must RACI change?
10. Why can RACI never skip a mandatory DPIA or statutory notification duties?

### Suggested Fixes

- **Purpose/basis:** Assign BO as A, Product R for business need; Privacy/Legal participate in proper review, DPO consulted if present when applicable.
- **Consent UX:** PM as A fits UI deliverables, yet Privacy must not be mere I when choice text needs evaluation; change to C or R per process.
- **Post-withdrawal enforcement:** Engineering/Service Owner A, Engineering R; Privacy C, Operations R for reconciliation and vendors.
- **Warehouse deletion:** Data Platform Lead A, Data Engineering R; Privacy C/oversight within scope; Support intakes and routes tickets rather than holding direct delete privileges.
- **Incidents:** split containment, impact assessment, notification duty rulings, messaging, and remediation; one A per deliverable.
- **Vendors:** require internal A for sharing purpose/reconciliation, and R’s for contract, technical, and operational reviews.
- **Evidence:** purpose records, legal reviews, control tests, data maps, task outcomes, vendor confirmations, risk rulings, response records.
- **Layering:** internal RACI serves governance, while processing legal entities carry roles, duties, and contracts under applicable law.

## 26. Checklist for Building and Operating Data Processing RACI

### Before Assigning

- [ ] Processing activity inventory exists by specific purpose, not only org charts.
- [ ] Data maps trace through clients, APIs, services, event brokers, warehouses, logs, backups, and vendors.
- [ ] Legal roles of entities are established per activity and applicable law.
- [ ] Directory lists functional groups and backups rather than single individual names.
- [ ] Organizational legal obligations are distinguished from internal task duties.

### Quality of Every RACI Row

- [ ] Deliverables are clearly stated and testable.
- [ ] Every row has **exactly one A** within task scope.
- [ ] At least **one capable, permissioned R** exists.
- [ ] A holds authority, resources, escalation paths, and sign-off power.
- [ ] C’s are consulted **before** impactful decisions; I’s receive only needed updates.
- [ ] DPO is not assigned to decide every processing activity, conflicting with independent oversight.
- [ ] Technical permissions are granted separately per least privilege, never inferred from `R`.

### Lifecycle and Coordination Coverage

- [ ] A/R assigned for purpose, basis, minimization, notices, and user choices.
- [ ] A/R assigned for technical enforcement across SDKs, APIs, consumers, batches, and caches.
- [ ] A/R assigned for vendor vetting, contracts, recipient changes, and vendor outcomes.
- [ ] A/R assigned for retention, data deletion, copies, backups, and restores.
- [ ] A/R assigned for rights intake, verification, decisions, and execution.
- [ ] A/R assigned for DPIAs/PIAs where needed, risk reviews, and incident duties.
- [ ] Coordination focal points exist across controller–processor/enterprise customer boundaries.

### Evidence and Operations

- [ ] Tasks specify inputs, outputs, acceptance criteria, owners, deadlines, and evidence.
- [ ] Release gates block bypassing unmet mandatory legal conditions.
- [ ] Escalations exist for stalled tasks, slow vendors, and absent owners.
- [ ] Evidence distinguishes **requested, received, applied, and verified**.
- [ ] RACI includes versions, effective dates, review triggers, and approval history.
- [ ] Matrices are tested periodically via tabletops and realistic incident drills.
- [ ] Sharing RACI/ticket updates never exposes personal data outside task scope.

## Guiding References

- **GDPR — Regulation (EU) 2016/679:** [Official text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Relevant articles: Article 4(7)–(8) on controller/processor, Article 5(2) on accountability, Articles 24–25 on responsibility and design, Article 26 on joint controllers, Articles 28–29 on processors, Articles 32–36 on security, breaches, and DPIAs, Articles 37–39 on the DPO.
- **EDPB:** [Guidelines and resources from the European Data Protection Board](https://www.edpb.europa.eu/). Useful for further guidance on identifying controller–processor roles and duties under GDPR.
- **ISO/IEC 27701:** Privacy Information Management System (PIMS) guidance for responsibility allocation and processing governance; check current standard editions when applying.
- **ISO/IEC 27001:** Information security management guidance supporting roles, access, and technical controls; does not replace privacy requirements or legal roles.
- **Vietnam:** Personal Data Protection Law No. **91/2025/QH15** alongside implementing rules and related legislation effective at deployment time. Duties of corresponding roles must be determined under Vietnamese law, never copying GDPR terms or example RACI tables verbatim as legal mandates.

RACI is an **adaptable governance tool**, not a universal legal matrix for all organizations. Verify authorities, contracts, real org structures, and applicable regulations before production use.

## Takeaways

**RACI for data processing activities turns privacy accountability from slogans into deliverables with executors, ultimate owners, consulted specialists, and informed parties.** Start from **purposes, data maps, and legal roles**, then decompose work across the lifecycle: design, collection, use, sharing, retention, data rights, incidents, and DPIAs. Every row needs **an empowered A**, **capable R’s**, **timely C’s**, and **bounded I’s**. Never equate an internal A with the statutory controller, dump all duties onto the DPO or vendors, or mark complete without execution evidence. RACI works only when wired into **change workflows, release gates, task/evidence tracking, and escalation paths**, ensuring user choices and rights execute end to end.
