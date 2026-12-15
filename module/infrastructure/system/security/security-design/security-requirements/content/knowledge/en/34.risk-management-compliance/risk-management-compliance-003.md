# Categorize

## 1. Determining impact levels before specifying safeguards

**Categorize** is the activity of classifying information and systems by potential impact from loss of confidentiality, integrity, or availability. Results must explain which information needs protection, which business functions depend on it, and what consequences follow for the organization, individuals, and stakeholders.

In the **Risk management and compliance** chapter of the security requirements module, categorization is an input for turning information security objectives into concrete requirements. Impact labels are only useful when developers can trace them to architectural decisions, authentication, authorization, data protection, logging, and recovery requirements.

For example, "the payment portal has a high impact level" does not tell engineers what to test. The record must show that unauthorized modification of a beneficiary account could lead to mass misdirected payouts, and link that consequence to approval requirements, binding approved content, and checks at payout execution.

This lesson uses **NIST RMF in SP 800-37 Rev. 2**, **FIPS 199**, and the methodology of **SP 800-60 Vol. 1 Rev. 1** as versioned reference frameworks. Requirement IDs and operational thresholds here are illustrative designs. They are neither default categorization tables for every enterprise nor conclusions that a specific legal obligation is met.

### Learning objectives

After this lesson, learners can:

1. Describe system scope and information types requiring categorization.
2. Argue separately for impacts of lost confidentiality, integrity, and availability.
3. Synthesize results, record assumptions, and identify approvers.
4. Trace impact levels to risks, security requirements, and test evidence.
5. Recognize which changes require revisiting categorization decisions.

## 2. Distinguishing outputs commonly lumped together as categorization

| Activity | Primary question | Example output |
|---|---|---|
| Data labeling | Where may data be shared, used, and stored? | Public, Internal, Restricted per organizational policy |
| Security categorization | How severe are consequences of losing each security objective? | C = Moderate, I = High, A = Moderate |
| Risk assessment | What are the likelihood and consequences of a threat scenario in context? | Payment-order tampering risk requiring treatment before release |
| Vulnerability assessment | What are the traits and severity of a technical weakness? | Missing permission check on approval API |
| Applicable obligation identification | Which commitments, policies, or regulations govern this processing? | Contract clauses on data, access, and evidence |
| Risk acceptance | Who accepts remaining residual risk, in what scope and timeframe? | Decision with owner, conditions, and expiration date |

There is no fixed conversion from a Restricted label to High, from a vulnerability score to system impact level, or from a vendor certification to a product security conclusion. Each output answers a different question and requires its own rationale.

Even public information can require high integrity. If a public file determines payout receiving accounts, tampering with its content can cause severe harm even though reading it creates no extra damage.

Similarly, a rarely attacked system can still carry high impact if an incident occurs. Not having observed attacks does not explain the consequence of a successfully altered payout order.

## 3. Position of Categorize in risk management

In the referenced RMF, steps include Prepare, Categorize, Select, Implement, Assess, Authorize, and Monitor. Categorize provides the basis for control selection; it relies on system and business information rather than waiting until testing to attach labels. [Source: NIST — Categorize Step](https://csrc.nist.gov/projects/risk-management/about-rmf/categorize-step).

SP 800-37 Rev. 2 divides Categorize into the following three tasks. [Source: SP 800-37 Rev. 2, Section 3.2 and Table E-2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf).

| Task | Required output | Primary responsibility per framework |
|---|---|---|
| C-1 — System Description | System characteristics description | System Owner |
| C-2 — Security Categorization | Recorded system and information categorization results | System Owner; Information Owner or Steward |
| C-3 — Security Categorization Review and Approval | Categorization decision reviewed and approved | Authorizing Official or representative; agency privacy role for systems processing PII |

In an enterprise, responsibilities can map to product owners, data owners, architects, security, privacy, and risk-governance authorities. Record who supplies rationale and who decides; do not replace every role with a generic team name.

Illustrative product-team workflow:

```mermaid
flowchart TD
    A[Business functions and system scope] --> B[Information types and life cycle]
    B --> C[Confidentiality, integrity, availability loss scenarios]
    C --> D[Impact levels and rationale]
    D --> E[Consolidation, review, and approval]
    E --> F[Control selection and requirements spec]
    F --> G[Architecture, implementation, and verification]
    G --> H[Change monitoring]
    H --> A
```

An approved categorization record does not mean the system is authorized to operate or all controls are verified. For example, the team may agree on I = High while testing against payout-order tampering remains unfinished.

## 4. Starting with a verifiable scope

### 4.1. Describing the system by what it does

Suppose the organization builds **Payment Approval Portal**, a portal for receiving and approving payment requests. The main flow covers creating requests, attaching supporting documents, updating beneficiaries, approving, and sending orders to the payout execution unit.

The illustrative scope includes the API, admin UI, database, document store, command queue, processing worker, exports, and backups owned by the team. Identity service, key management service, and bank gateway are recorded as external dependencies with corresponding interfaces, owners, and protection duties.

A description listing only containers or servers misses business meaning. Conversely, writing only "financial app" is insufficient to identify data copies in queues or permissions a worker needs when sending orders.

### 4.2. Scope questions to answer

| Aspect | What to record in the example |
|---|---|
| Functions | Does the portal only propose and approve, or can it also execute payouts? |
| Identities | Which employees, approvers, admins, workloads, and support accounts participate? |
| Data boundaries | Which organizational units or tenants share processing? |
| Connected flows | Who sends data to the portal, who consumes outputs, via which interfaces? |
| Copies | Queue payloads, downloaded CSVs, documents, logs, backups, recovery environments |
| Admin privileges | Who can change config, grant permissions, restore data, or read dumps? |
| Dependencies | How do identity, keys, email, and payout services affect the main flow? |
| Operating conditions | Cutoff hours, business hours, transaction volumes, manual fallback procedures |

Placing the bank outside the management boundary does not eliminate consequences from an erroneous order generated by the portal. The team must analyze both outbound data and the conditions under which the receiver trusts that output.

### 4.3. Inventorying information types semantically

"SQL table," "JSON," and "PDF" are representations. Information types must be described by purpose: beneficiary profiles, payment requests, approval decisions, supporting documents, or permission-admin data.

One information type can appear in multiple places. Approval decisions may sit in the database, queue events, reconciliation files, and logs. Every place holding data needs handling decisions; do not assume all copies share the same allowed readers.

In the example, the team inventories `IT-01` through `IT-05`, attaching owner, locations, life cycle, consumers, and assessment rationale to each. An inventory item with an unknown owner must be marked as missing info rather than defaulted to Low.

## 5. Evaluating the three impact dimensions

### 5.1. Confidentiality, integrity, and availability

- **Confidentiality — C:** consequences when information is disclosed outside permitted scope.
- **Integrity — I:** consequences when information is modified or destroyed without authorization, including data underpinning business decisions.
- **Availability — A:** consequences when information or functions cannot be accessed or used when needed.

FIPS 199 uses three impact levels: **Low** for limited adverse effects, **Moderate** for serious adverse effects, and **High** for severe or catastrophic adverse effects. Levels must be interpreted in the context of the organization and affected individuals. [Source: FIPS 199, Section 3](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.199.pdf).

The payment portal record must describe concrete consequences before picking levels:

| Dimension | Illustrative scenario | Evidence/rationale to gather |
|---|---|---|
| C | Unauthorized download of all beneficiary profiles and supporting documents | Information types, number affected, misuse potential, handling obligations |
| I | Changing receiving account after a transaction is approved | Payout scale, detectability, reversibility, cascading impact |
| A | Unable to send orders before cutoff time | Business deadlines, backlog, fallback options, consequences of delay |

Saying "there is financial impact" is not enough. Know whether impact is minor, substantial, or prevents performing a primary organizational function; also consider harmed individuals, related units, and recovery time.

### 5.2. Timing and duration alter consequences

For the illustrative portal, a 30-minute outage during low traffic might be handled by waiting. The same duration right before cutoff can delay bulk payouts. Thus, A assessment must specify business windows and incident types under consideration.

Numbers like 30 minutes only describe the scenario. There is no universal rule equating a specific outage minute count to Low, Moderate, or High. Business owners must explain consequences and ability to sustain functions under those conditions.

For I, ask when errors are detected. A bad record blocked before sending an order differs from a bad record already used by downstream systems to pay out. Assessment must not stop at the data-entry UI boundary.

### 5.3. Separating impact from control effectiveness

In the example, storage encryption is a confidentiality control. It does not erase consequences if beneficiary profiles are actually disclosed through an API authorized to decrypt them.

Likewise, having backups still requires assessing consequences when payout functions cannot be used on time. Whether backups restore within allowed limits must be proven through design and drills.

SP 800-60 notes that impact determination is generally independent of mechanisms used to reduce compromise consequences. Initial provisional levels need contextual review; data aggregation, critical functions, and timing factors may require raising the system level. [Source: SP 800-60 Vol. 1 Rev. 1, Sections 4.2–4.4](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-60v1r1.pdf).

## 6. Consolidating results without losing rationale

### 6.1. Preserving the three components before using a single level

Under FIPS 199, the system level for each objective takes the highest level among corresponding information types, called the **high-water mark**. At the system level, each objective uses Low, Moderate, or High; Not Applicable is not used. [Source: FIPS 199, Security Categorization Applied to Information Systems](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.199.pdf).

```text
C_system = max(C of information types in scope)
I_system = max(I of information types in scope)
A_system = max(A of information types in scope)

Order: Low < Moderate < High
```

This consolidates per dimension; system factors mentioned earlier still need review afterward. Do not average levels, and do not use a large count of Low information types to dilute one High type.

When an overall **system impact level** is needed in NIST's illustrated approach, take the highest of the three components. Records must still preserve the CIA vector so downstream decisions clearly see which objective drove that level. [Source: NIST RMF Categorize Step FAQs, Q11 and Q21](https://csrc.nist.gov/CSRC/media/Projects/risk-management/documents/02-Categorize%20Step/NIST%20RMF%20Categorize%20Step-FAQs.pdf).

### 6.2. Example with business assumptions

Suppose the portal has authority to issue payout orders handling sums large relative to organizational financial capacity. Mass erroneous payouts could prevent the organization from executing a primary function. During disruptions, the organization has an evaluated manual fallback to sustain a portion of essential operations.

The table below is a hypothetical result of a working session among business owner, data owner, and security. Levels are chosen by consequence in this scenario, not by data type name.

| ID | Information type | C | I | A | Primary rationale in the example |
|---|---|---|---|---|---|
| IT-01 | Beneficiary profiles | Moderate | High | Moderate | Disclosure causes serious harm; altering accounts can redirect bulk payouts |
| IT-02 | Payment orders and approval decisions | Moderate | High | Moderate | Content and approval state govern executed orders |
| IT-03 | Supporting documents | Moderate | Moderate | Low | Disclosure or tampering causes serious harm; reconciliation sources and resubmission exist by assumption |
| IT-04 | Business audit | Moderate | High | Moderate | Mandatory input for reconciliation and payout-order release control in this design |
| IT-05 | Published help content | Low | Low | Low | Limited impact from discrepancy; never used as payout basis or config |

Initial consolidation result:

```text
SC(Payment Approval Portal) = {
    (confidentiality, Moderate),
    (integrity, High),
    (availability, Moderate)
}

Illustrative system impact level = High
```

The team continues examining aggregated data, admin privileges, dependencies, and cutoff windows. In this hypothetical scenario, the review finds no grounds to raise C or A; records log both conclusion and reasoning. If the manual fallback has not been verified, the A argument lacks evidence and is not yet ready for approval.

Do not infer that every audit log has I = High. IT-04's result stems from the log's specific role in payout control in this design. Another system must re-analyze its own evidence usage flows.

### 6.3. Aggregated data and shared functions

An individual payout record can carry different consequences from the organization's entire transaction history. During review, the team must analyze both per-record exposure and exposure of whole exports an admin can generate.

A worker serving multiple units may hold broader privileges than individual users. If a worker uses shared keys or accounts able to issue orders for any tenant, consequence scope must reflect that capability. Splitting the UI into multiple screens does not prove consequences are separated.

If architecture changes to create truly independent boundaries, re-describe permissions, data flows, and dependencies. For the portal under review, isolating the help store matters only when it holds no credentials or configuration capable of affecting the payout system.

## 7. Recording decisions so others can reproduce them

### 7.1. Minimum product-team record

Records should allow someone absent from the meeting to answer: why this level was chosen, where the basis came from, and whether it still fits the current system.

| Component | Content in the illustrative record |
|---|---|
| Target | System name, owner, scope revision, and environment |
| Basis | Business functions, data diagrams, impact evaluation, identified obligations |
| Information inventory | Information types, owners, locations, copies, consumers |
| CIA rationale | Consequences, levels per dimension, related assumptions |
| Consolidation | System vector, overall level if used, adjustment factors |
| Open points | Issues, who needs to answer, due date, interim handling |
| Traceability | Risk IDs, requirement IDs, architectural decisions, required evidence |
| Approval | Decision role, approved revision, date, validity conditions |
| Changes | Events forcing re-review and history of adjustment reasons |

### 7.2. Illustrative record template

The template below is an internal example schema, not a mandatory NIST format. IDs are hypothetical references showing traceability.

```yaml
decision_id: CAT-PAY-001
system: Payment Approval Portal
scope_revision: boundary-v3
method_reference:
  - NIST SP 800-37 Rev. 2
  - FIPS 199
  - NIST SP 800-60 Vol. 1 Rev. 1
business_function: Approve and issue payment instructions
information_types:
  - IT-01
  - IT-02
  - IT-03
  - IT-04
  - IT-05
security_category:
  confidentiality: MODERATE
  integrity: HIGH
  availability: MODERATE
overall_impact: HIGH
rationale_references:
  - BIA-PAY-003
  - INFO-INVENTORY-PAY-002
  - THREAT-PAY-004
assumptions:
  - Manual fallback supports essential payments during the defined outage window
  - Published help content cannot change payment routing
review_state: PENDING_APPROVAL
decision_owner_role: Business system owner
required_review_roles:
  - Information owner
  - Security representative
  - Privacy representative
  - Designated risk authority
requirement_references:
  - SR-AUTH-01
  - SR-AUTHZ-01
  - SR-DATA-01
  - SR-AUDIT-01
  - SR-REC-01
```

`PENDING_APPROVAL` means the record is only proposed. Do not treat a populated record as an approval decision. Upon approval, store the exact record version and evidence of review by the authorized official; when scope changes, the old decision does not automatically cover the new part.

In real records, assumptions about manual fallbacks must link to specific evaluation evidence. File paths or document IDs are merely access mechanisms; they do not prove the underlying content remains true.

## 8. Turning categorization into verifiable requirements

### 8.1. Traceability chain must reach behavior

```text
IT-02: payout order
  -> I = High because altering orders can redirect bulk payouts
  -> R-PAY-02: altering order content after approval
  -> SR-AUTHZ-01: approved content must match issued content
  -> Enforcement points: order issuance service and approval decision store
  -> TV-PAY-02: modifying account or amount after approval must be blocked
  -> Evidence: API outcome, business state, audit, and no order issued
```

I = High does not dictate a single technical mechanism. Teams must combine threat models and architecture to pick enforcement points. In the example, checking only in the UI misses workers, internal APIs, or retry paths.

### 8.2. Requirement matrix for the illustrative portal

| Requirement | Related risk and property | Specified behavior | Verification evidence |
|---|---|---|---|
| SR-AUTH-01 — Approval authentication | R-PAY-01: session takeover of approver; I | Each approval must have verified identity and valid step-up auth evidence per product policy | Valid, expired, missing evidence, or wrong subject; check decision and side effects |
| SR-AUTHZ-01 — Permission and content binding | R-PAY-02: privilege escalation, cross-tenant approval, or order alteration; C/I | Issuance point must verify tenant, order permission, content version, and approval decision; changing related data must invalidate prior decision | Direct API/worker calls; edit amount, beneficiary, or version post-approval; order must not issue |
| SR-DATA-01 — Data copy protection | R-PAY-03: unauthorized reads of storage, backups, or exports; C | Inventory locations holding IT-01/IT-02 must use approved data protection profile and access policy, including decryption paths | Config checks, read permissions, key usage; attempt access via out-of-scope principal |
| SR-AUDIT-01 — Recording and protecting decisions | R-PAY-04: tampering or missing payout evidence; I | Store actor, tenant, order/version, decision, timestamp, and correlation ID; forbid business principals from editing finalized records; strip secrets from logs | Event checks on allow/deny paths; attempt edit/delete via business role; sensitive data scan |
| SR-REC-01 — Payout function recovery | R-PAY-05: outage or wrong-state restore; A/I | Restore essential flows with data, permissions, and dependencies per business-accepted RTO/RPO; do not replay completed orders | Restore drills and reconciliation on representative test data; measure duration, data point, and duplicate orders |

These requirements are product frames needing clarification via profiles and parameters. For instance, "valid step-up auth" must link to a policy defining accepted methods, evidence age, and subject/action binding. Do not infer a standard auth level solely from the High label.

### 8.3. Clarifying measurable criteria instead of letting adjectives decide behavior

Suppose the business owner selects **max RTO of 2 hours** and **max RPO of 15 minutes** for the essential payout flow. These are targets specific to the example, not values generated automatically by A = Moderate.

- RTO needs an outage start marker and a definition of "essential flow operational again," including needed access permissions and dependencies.
- RPO must specify the protected dataset and how data loss up to the disruption timestamp is determined.
- Recovery must also preserve integrity: transactions already issued before the incident must not re-issue merely because the database was restored to an earlier point.

Acceptance criteria for a test case can be written as:

```text
ID: TV-PAY-02
Links: CAT-PAY-001 / IT-02 / R-PAY-02 / SR-AUTHZ-01

Given:
  Order P of tenant A, version 7 was approved by an authorized user.
  Approval decision binds to the content of version 7.

When:
  Caller modifies beneficiary account to create version 8,
  then requests issuance using version 7's approval decision.

Then:
  Issuance service rejects per specified error contract.
  No outbound payout order is sent and it is not marked issued.
  Denial audit is stored referencing the correct order and versions.
  Full account numbers, credentials, or secrets are not logged to audit.
```

This test verifies one requirement. It does not prove the whole system meets I = High, nor substitute for checking other update paths, permission administration, or concurrency consistency.

## 9. Linking with baselines, privacy, and compliance

### 9.1. Categorization level as an input to control selection

SP 800-53B provides three security control baselines by impact level plus tailoring guidance; the privacy baseline is described independently of system impact level. Baselines are starting points for selection, not the full product specification. [Source: NIST SP 800-53B — Control Baselines for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/b/upd1/final).

In the illustrative portal, a baseline might indicate access control or audit groups to examine. The team must still define which resources are controlled, which tenants can read, who can approve, where logs sit, and what evidence proves proper behavior.

Do not mark as met just because a control appears in a mapping table. Evidence must link to appropriately scoped configs or implementations and related assessment results.

### 9.2. Privacy must inspect legitimate processing activities

For example, the portal uses beneficiary profiles to generate staff evaluation reports outside the defined purpose. Harm to individuals can occur even when no one bypasses technical controls or breaks encryption.

Thus, the illustrative team keeps a separate assessment track for processing purpose, affected individuals, needed data collection, retention periods, and recipients. Do not use C = Moderate to conclude all personal-data handling issues are resolved.

When document data scope is unclear, data owners and privacy roles must resolve the ambiguity. Do not solve it by slapping one label on all PDFs and ignoring actual content.

### 9.3. Building an obligation registry by applicability conditions

An obligation registry for the portal can record:

| Field | Purpose |
|---|---|
| Source and version | Identifies exact contract, policy, or document to cross-check |
| Applicability conditions | Which info types, actors, processing activities, and parties trigger the obligation |
| Scope | Which systems, environments, providers, and data copies are affected |
| Derived requirements | Corresponding Requirement IDs, owners, and acceptance criteria |
| Evidence | Documents, configs, tests, or operational records to retain |
| Review timing | Effective dates and events requiring conclusion updates |

A contractual document-retention clause must be analyzed alongside access-restriction and post-purpose deletion requirements. Never derive retention periods from CIA levels or copy numbers simply because another product uses them.

For storage providers or identity services, document their responsibilities and the product's configuration duties. A provider's certification does not prove the team restricted decryption permissions, disabled payload logging, or tested restores on the payout flow.

## 10. Evidence-based review and approval

A good review focuses on inspectable rationale rather than voting High vs. Moderate.

| Review topic | What must be shown in the illustrative portal |
|---|---|
| Scope | Exports, queues, backups, and admin tools were examined |
| Information | Inventory covers both business data and payout-supporting data/permissions |
| Consequences | Separate scenarios exist for C, I, A and impact on stakeholders |
| Assumptions | Manual fallback, reconciliation sources, and permission bounds are grounded |
| Consolidation | No averaging; scale and dependencies examined |
| Consistency | Two systems with identical consequences do not get different levels just due to different owners |
| Traceability | Every material consequence links to risks and protection needs |
| Decisions | Authorized official approves exact revision; open points have handling paths |

If the business owner has not confirmed the ability to sustain essential payouts during outages, the record can stay pending additional rationale. Do not turn "unknown" into Low or use an unauthorized signature to finish paperwork.

In disagreements, record the arguments and missing evidence. For instance, operations thinks it can restore in two hours while the business owner can tolerate only one hour before cutoff. The issue to resolve is business conditions and recovery capability, rather than changing the A label to make both sides look aligned.

## 11. Maintaining decisions across the development life cycle

Initial categorization may be right at design time yet fail to cover a product change. NIST recommends revisiting risk management activities, including categorization, during operations and upon relevant events. [Source: NIST RMF Categorize Step FAQs, Q8](https://csrc.nist.gov/CSRC/media/Projects/risk-management/documents/02-Categorize%20Step/NIST%20RMF%20Categorize%20Step-FAQs.pdf).

For the payment portal, the team sets these review triggers:

- Adding automated order-issuance rights to a system that previously only created requests.
- Adding document types or fields with different disclosure consequences.
- Expanding from one unit to multiple tenants and raising total payout value.
- Using transaction history for a new analytics purpose or sharing with new recipients.
- Changing identity service, key management, storage, or recovery procedures.
- Changing cutoff hours, manual procedures, retention limits, or contract clauses.
- Discovering an incident showing previous consequence scope or control assumptions were wrong.

A change like increasing tenant count must be evaluated for aggregation consequences before concluding a level bump is needed. Not every change alters the CIA vector, yet records must show the question was examined and why the decision stayed or changed.

The example's change process logs `CAT-PAY-001` alongside scope revision in architectural decisions and related requirements. When changes are approved, update affected information inventories, threat models, requirements, and verification plans. An unchanged High label does not mean traceability work stays unchanged.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix in records |
|---|---|---|
| Categorizing by table name or file format only | Misses usage purpose and copies outside the database | Tie info types to business processes, owners, and full life cycles |
| Public data so all CIA are Low | Misses content tampering or service outage consequences | Write separate scenarios per dimension |
| Encryption exists so lower C level | Mixes disclosure consequence with one control's effectiveness | Keep impact rationale; evaluate controls and residual risk separately |
| Marking High for everything to avoid analysis | Obscures priorities and leaves requirements unexplained | Record rationale per dimension and allocate protection by scope |
| Picking Low to fit budget | Creates protection needs mismatched to real harm | Keep grounded results; handle budget and risk decisions via proper authority |
| Averaging data levels | Erases a critical system consequence | Consolidate per objective and examine system factors |
| Provider already assessed so ignore dependencies | Misses config, permissions, and product responsibilities | Document interface contracts, duties, and related evidence |
| Finishing categorization table equals compliance | Lacks implementation, verification, and obligation evidence | Trace from applicable sources to requirements and actual results |
| Not updating after adding features | Old decisions fail to reflect new harm potential | Embed categorization review triggers into change control |

## 13. Deliverables to hand off

For the lesson example, the team hands off a record package containing a versioned scope description, information type inventory, CIA rationale, consolidation results, assumptions and evidence, review/approval decisions, and links to requirement IDs.

Implementers must find enforcement points for requirements; testers must find expected outcomes and test data; risk managers must see the rationale for chosen levels and conditions that could alter them.

Categorize's value lies in connecting business consequences with verifiable protection. In the payment portal, the `(Moderate, High, Moderate)` vector becomes useful when it drives binding approval decisions to order content, tenant-scoped permissions, data copy protection, trustworthy audit, and recovery without duplicate payouts.
