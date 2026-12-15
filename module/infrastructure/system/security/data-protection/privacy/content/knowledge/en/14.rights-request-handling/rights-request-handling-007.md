# Coordinating with Data Processors

> **Chapter:** Request Intake and Handling  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparency, data subject rights, Privacy by Design, sharing, retention, deletion, and privacy impact assessments.  
> **Audience:** Product, Privacy/Legal, Procurement/Vendor Management, Security, Engineering, Data, SRE, Support, and QA.  
> **Target Outcome:** Know how to organize a verifiable coordination workflow with data processors and subprocessors when a data subject exercises rights; define roles, deliverables, deadlines, evidence, errors, and exceptions.

> **Legal Notice:** Controller, processor, third-party obligations, and individual rights vary by jurisdiction, legal relationship, purpose, and contract. Technical examples and internal timelines in this lesson are for practice only. In production, Legal/Privacy must verify currently effective statutes, sector rules, data transfer regulations, and active agreements; never apply one global deadline or template across every legal regime.

## 1. Why Can’t a Subject Request Be Handled Only in the Core System?

A customer requests deleting marketing data after leaving an e-commerce app. The company deletes the marketing profile in its internal database and emails “Completed.” Yet their email address remains in the newsletter platform, ad audiences stay in another vendor, support downloaded an export CSV, and an analytics copy keeps feeding new campaigns.

The root issue is not merely “missing a delete API call.” The organization lacks a workflow **defining who is accountable, who processes what for which purpose, who holds authority to issue instructions, how parties coordinate, and how outcomes are verified**. Once data is shared, fulfilling a rights decision often requires coordinated action across multiple roles.

**Coordinating with data processors** in *data subject rights request handling* means the parties governing processing and the parties executing processing on instructions securely exchange details, instructions, statuses, and evidence to evaluate and fulfill valid requests.

The goal is not tossing the entire request over the wall to a vendor and washing your hands of it. The goal is giving the requester **a consistent, transparent, compliant, and verifiable process**, even when data spans multiple systems and vendors.

### Six Questions You Must Answer

1. **Who is the controller, processor, or subprocessor** for the activity and data in question?
2. **Which right** is invoked, is it valid, and is it within the recipient’s scope?
3. **Where does the subject’s data live** across services, APIs, exports, copies, and recipients?
4. **What is the processor instructed to do**, what minimum info suffices, and what limits apply?
5. **When must each step finish**, and who tracks deadlines, errors, and exceptions?
6. **What evidence confirms completion**, as distinct from merely sending a request or getting HTTP 200?

After this lesson, you can map coordination flows, establish operational SLAs and work contracts, design minimal request envelopes, build idempotent workflows, test access/rectification/erasure/restriction/withdrawal rights, and oversee subprocessors.

## 2. Distinguish Roles Before Sending Any Instructions

Labels in contracts, architecture diagrams, and live systems may diverge. Roles must be determined **per processing activity and purpose**, not merely from the word “vendor.”

| Role | Practical Description | Example | Upon a Rights Request |
| --- | --- | --- | --- |
| **Data controller** | Determines core purposes and means of processing within applicable law | E-commerce company deciding to use email for newsletters | Typically determines eligibility, scope, and required instructions; tracks completion |
| **Data processor** | Processes data on the controller’s behalf within assigned scope and law | Email platform sending newsletters from the company’s list | Assists and executes valid instructions, reports status, never alters purposes unilaterally |
| **Subprocessor** | Engaged by a processor for part of the work under permitted conditions | Email host’s storage or bounce-handling infra | Coordinates through approved accountability/instruction chains with contacts and evidence |
| **Independent controller** | Determines its own purposes and means of separate processing | Partner using details for its own statutory obligations where permitted | Requires independent rights assessment and forwarding rules; cannot simply be ordered to wipe everything |
| **Joint controller (if applicable)** | Parties jointly determining elements within shared control | Two organizations co-designing an analytics campaign | Must allocate duties, contact points, and rights handling under relevant regime |
| **Personal data controller and processor** | Role term used under Vietnamese law | Organization simultaneously deciding and directly executing processing | Determine exact duties under the Personal Data Protection Law and implementing decrees |

**One vendor can wear multiple hats.** An email provider may process mailing lists strictly on instructions for one purpose while processing its own billing invoices for its own purposes and obligations. Deleting a newsletter list does not authorize forcing them to erase valid tax/accounting records; equally, it forbids continuing marketing sends once the instructed activity must stop.

### Easy-to-Confuse Examples

**Scenario A — Outsourced CRM:** A company decides to use a CRM for customer care, configuring fields and campaigns; the vendor runs the platform under a processing contract. A controller–processor relationship likely applies.

**Scenario B — Courier / Delivery Partner:** A courier receives shipping addresses to deliver parcels, yet also carries independent statutory duties and operational decisions in certain activities. Do not assume full processor status purely from an API integration.

**Scenario C — Advertising SDK Vendor:** The vendor may define its own purposes when consuming user data. Inspect both contract and actual data behavior; never rely on a “processor” label in marketing brochures as sufficient proof.

**Rule:** Assign roles by **dataset + activity + purpose + contractual terms + actual behavior**. When uncertain, set status to awaiting Legal/Privacy review rather than sending data or irreversible commands.

## 3. Frameworks of Responsibility to Understand

### 3.1. Under the EU GDPR

GDPR **Article 28(3)(e)** requires the controller–processor contract to stipulate that the processor assists the controller, taking into account the nature of processing and insofar as possible, via appropriate technical and organizational measures for fulfilling the controller’s obligation to respond to Chapter III data subject requests.

Related articles to inspect:

- **Article 28(3)(a):** process only on documented instructions from the controller, subject to applicable statutory exceptions.
- **Articles 28(2), 28(4):** conditions for engaging subprocessors and flowing down equivalent obligations.
- **Article 28(3)(g):** at the end of services, at the controller’s choice, delete or return all personal data and delete existing copies unless EU/Member State law requires retention.
- **Article 28(3)(h):** provide information necessary to demonstrate compliance and allow audits/inspections within agreed bounds.
- **Article 12 and Chapter III:** transparency and rights fulfillment duties, deadlines, and exceptions by right.
- **Article 19:** conditions for notifying recipients regarding rectification, erasure, or restriction.
- **Article 32:** security of processing; appropriate technical and organizational measures.

GDPR generally requires controllers to respond **without undue delay and within one month** under Article 12, subject to conditional extensions; that is the **statutory deadline of the overall process**, not a target for processors to wait until day 29 to reply. Operations usually need shorter internal SLAs to leave time for verification, evidence reconciliation, and user communication.

Source: [GDPR — EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) (notably Articles 12, 15–22, 28, and 32).

### 3.2. Under Vietnamese Law

**Personal Data Protection Law No. 91/2025/QH15**, effective **01/01/2026**, together with **Decree No. 356/2025/ND-CP** detailing implementation measures, establishes Vietnam’s framework. Vietnamese law defines data controllers, processors, controller-processors, and third parties, with dedicated rules on subject rights, request handling, sharing, and role-based responsibilities.

Never copy GDPR workflows 1:1 into Vietnamese procedures. Cross-check **eligibility conditions, required procedures, right-specific deadlines, responsible actors, limitations/refusal grounds, and obligations toward processors or third parties**. For example, deletion request deadlines appear in **Article 5 of Decree 356/2025/ND-CP** under specific conditions; never turn one right’s timeframe into a blanket SLA for all requests.

Sources: [Law No. 91/2025/QH15 — Government Gazette](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm); [Decree No. 356/2025/ND-CP — Government Legal Portal](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

### 3.3. Three Vital Distinctions

1. **A processing contract does not replace the law:** A DPA (data processing agreement) must reflect actual roles and legal duties; having a contract does not automatically make processing lawful.
2. **Forwarding to a processor does not offload accountability:** The party responsible for evaluating/responding must track, aggregate, and decide under law and contract.
3. **Processors cannot invent a new legal basis:** Upon receiving a stop-marketing instruction, never relabel the activity “security analytics” to keep running it; genuinely separate grounded activities require separate assessment.

## 4. RACI and Decision Path for a Request

Workflows can adapt the following matrix (`R` = Responsible, `A` = Accountable, `C` = Consulted, `I` = Informed). Internal RACI **never overrides** statutory liability.

| Activity | Controller Privacy/Legal | Controller Support/DSAR Ops | Controller Eng/Data | Processor | Security / Vendor Mgmt |
| --- | --- | --- | --- | --- | --- |
| Determine conditions/exceptions and rights assessment basis | A/R | C | C | I/C as needed | C |
| Intake, deadline tracking, and subject communication | A/C | R | I | I/C | I |
| Verify requester and authority | A/C | R | C | I per scope | C |
| Locate data and map recipients | A/C | C | R | R for assigned systems | C |
| Issue formal instructions to processor | A | R | C | I | C |
| Execute on processor-operated systems | I/C | I | C | A/R within contract scope | C |
| Coordinate authorized subprocessors | C | I | C | A/R | C |
| Inspect evidence and handle gaps | A | R | R | R supplies evidence | R/C |
| Final response decision to subject | A | R | C | C per scope | C |
| Update DPAs, runbooks, SLAs, or offboarding | A/C | C | C | C | R/A internally |

**Never read “A/R for processor” as authority for the processor to decide legal exceptions.** Here `A` means accountability **for executing the assigned technical scope**, never deciding purposes or subject rights in the controller’s place.

### Approval Governance

Decisions on rights scope, continued retention grounds, notice duties, denials, or restrictions must rest with an **authorized owner**. Processors must know who holds authority to instruct and how to flag/escalate conflicting, out-of-contract, or potentially unlawful instructions.

## 5. Preparing Before the First Request Arrives

Waiting until a user files a request to ask “which vendors hold this data?” leaves too little time to act. Capture key details during vendor selection and onboarding.

### 5.1. Processor Profile Tied to Data Inventory

| Field to Maintain | Meaning |
| --- | --- |
| Vendor/processor ID | Stable code, legal entity name, technical and legal contacts |
| Role per activity | Verified processor, subprocessor, independent controller, or other |
| Controller/contract owner | Who may send instructions and who owns the contract |
| Purpose & dataset IDs | Which purposes, data classes, and subject groups are processed |
| Data flows | Source → processor → subprocessor, APIs, exports, storage regions if relevant |
| DPA & rights support terms | Supported rights, scope, obligations, exceptions, audit terms |
| Data locator | How to locate vendor records without spreading raw identifiers needlessly |
| DSR contact/API | Endpoint, auth method, support channel, escalation channel |
| Internal SLAs & escalation | Ack, execution, verification targets, retries, failures, backup contacts |
| Retention & deletion behavior | Primary store, caches, logs, backups, copies, end-of-contract rules |
| Evidence and audit | Confirmation types vendor provides, reconciliation method, access permissions |
| Subprocessors | List, scope, change-notice process, flow-down duties |
| Security constraints | Encryption, access controls, tenant isolation, logs, incident response |
| Coverage / blind spots | What runs via API, needs manual support, or remains unverified |

**Never duplicate personal data inside the catalog.** Store metadata and pointers to secured records; access live subject records only for valid, permissioned cases.

### 5.2. Procurement and Vendor Due Diligence Questions

Before signing or integrating, ask:

1. Does the vendor offer an API or portal for access, rectification, erasure, and restriction?
2. Can records be looked up by **controller-supplied ID**, or must raw emails/phones be sent?
3. Upon deletion, how are primary stores, replicas, search indexes, caches, logs, and backups handled?
4. Can the vendor export data in useful, secure formats free of third-party records?
5. Which subprocessors are used, where, under what terms, and how are changes notified?
6. Who may submit requests, and is signed auth/mTLS/OAuth with narrow scoping supported?
7. Do turnaround times fit within the deadlines the controller must meet?
8. What evidence is returned: ticket IDs, per-record statuses, error reports, deletion confirmations, audit reports?
9. What process governs sector-law conflicts, legal holds, or independent retention duties?
10. At contract termination, how is data returned/deleted and verified?

A marketing line saying “we are GDPR compliant” **does not answer any of these questions**.

## 6. Ten-Step Coordination Workflow When a Subject Submits a Request

### Step 1 — Intake via Published Channels

Generate a case ID, receipt timestamp, channel, and right requested. Never force order recipients, support contacts, or non-account subjects to sign into accounts they do not own.

**Output:** Case in `RECEIVED`, DSAR Ops owner, and verification checklist.

### Step 2 — Proportionate Identity and Authority Verification

Verify before releasing data or executing irreversible actions using risk-proportionate methods. Never collect full ID scans merely because a vendor “prefers it” when lighter proof suffices. Check legal standing where acting via representatives.

**Output:** Verification decision with minimal protected evidence; never forward full verification dossiers to every processor.

### Step 3 — Legal/Privacy Determines Rights, Conditions, and Regime

“Stop sending ads” may implicate preferences, objection, consent withdrawal, or marketing-profile deletion—not automatically full erasure. Classify by purpose, applicable right, exceptions, and statutory deadlines.

**Output:** Scoped decision, conditions, response deadline, and review flags.

### Step 4 — Data/Engineering Maps Involved Parties

Using inventory, data map, and lineage, list primary stores, SaaS tools, vendors, derived stores, exports, pipelines, backups, and known subprocessors. Confirm whether data **actually** reached each party rather than merely might reach it.

**Output:** Inventory of vendor + dataset + purpose + role + task type.

### Step 5 — Split Request into Per-Party Instructions

Send an **authenticated, sufficient, yet minimal** instruction: case reference, subject/vendor locator, operation, scope, purpose, data class, approval reference, internal target, reply channel, and escalation path. Never include full order histories in a deletion command if the vendor needs only a `contactId`.

**Output:** Instruction ID, request envelope, and dispatch proof.

### Step 6 — Processor Receives and Validates Instruction

The processor verifies the instructing controller/channel, customer/tenant, subject mapping, contractual scope, third-party risks, and technical prerequisites. If unclear or seemingly outside authority, the processor notifies/escalates per contract and law—**never guessing and acting more broadly**.

**Output:** ACK with ticket ID, timestamp, and status (`Accepted` / `Needs Clarification` / `Rejected with Reason`).

### Step 7 — Processor Coordinates Subprocessors and Executes

The processor executes across systems it controls, relays valid scoped instructions to authorized subprocessors, and tracks per-target status. Where a component operates as an independent controller, invoke separate accountability flows rather than treating it as a subprocessor.

**Output:** Per-system/per-subprocessor outcomes, completed scope, exceptions, and errors.

### Step 8 — Reconcile Evidence and Open Items

The controller or coordinator checks whether vendor outputs cover the approved scope. HTTP 200 or “ticket closed” may confirm only receipt. Separate **queued, accepted, executed, verified**; reconcile exported copies and verify ongoing processing actually halted.

**Output:** Progress ledger with evidence; open items retain owners and due dates.

### Step 9 — Resolve Exceptions, Failures, and Deadlines

If a vendor reports “not found,” hits errors, or cites retention obligations, triage and verify. Never close blindly; check statutory/contractual bases for claimed holds, switch to fallback channels if APIs break, and apply processing restrictions where warranted. Escalate early if statutory deadlines face risk.

**Output:** Disposition of open items and compliant action plan—no arbitrary “extensions.”

### Step 10 — Respond to the Subject and Improve

Synthesize outcomes strictly within **verified actual scope**, communicating completed items or valid reasons for unfulfilled portions while protecting third-party data and confidential secrets. Update vendor inventories, contracts, test cases, or controls whenever blind spots surface.

**Output:** Factual response, decision record, and minimal evidence.

### Coordination Diagram

~~~mermaid
flowchart TD
    A["Subject submits request"] --> B["Support / DSAR intake"]
    B --> C["Verify requester<br/>& Privacy/Legal review"]
    C --> D["Data inventory + data map<br/>identify involved parties"]
    D --> E["Authenticated instruction<br/>with minimal scope"]
    E --> P1["Processor A"]
    E --> P2["Processor B"]
    P1 --> S["Authorized<br/>subprocessor"]
    P1 --> V["ACK / Execute / Verify"]
    S --> V
    P2 --> V
    V --> F{"Evidence covers<br/>approved scope?"}
    F -->|"No"| G["Investigate, retry, escalate<br/>or handle exceptions"]
    G --> V
    F -->|"Yes"| H["Compile response,<br/>store minimal trail"]
    H --> A
~~~

## 7. When a Processor Receives Requests Directly from Subjects

Users frequently contact an email host or storage provider directly even though that vendor processes data on behalf of another business. If the vendor unilaterally deletes or exports data without checking roles, it risks data loss, cross-tenant exposure, or contract breach.

### Direct Intake Procedure

1. **Classify the activity:** Does the vendor hold this data as processor for a given controller, or as an independent controller?
2. **Protect tenant confidentiality:** Never confirm the person has records at Customer X without satisfying legal and verification rules.
3. **Route via proper channels:** In a processor role, notify the controller and assist per DPA/instructions; never usurp final scope decisions.
4. **Protect deadlines:** Forward promptly per internal SLA so the controller retains time to assess rather than waiting until contract limits expire.
5. **Separate vendor’s own controller data:** If the vendor processes separate data as an independent controller, run its own rights workflow for that portion.
6. **Log minimally:** Case ID, source, timestamp, controller contact, forwarding state—never spawn extra sensitive copies.

### Quick Decision Table

| Request Received at Vendor | Context | Reasonable Step |
| --- | --- | --- |
| “Remove my email from Company X’s mailing list” | Vendor sends mail on X’s instructions | Securely log, identify tenant, forward to controller or act per pre-approved instructions. |
| “Show me what data Company X keeps on me” | Vendor does not determine X’s purposes | Never dump unilaterally; coordinate with X for verification and fulfillment. |
| “Delete invoice from buying service directly from vendor” | Vendor may be controller for that transaction | Trigger vendor’s own workflow with its distinct bases/exceptions. |
| “Delete all content across multiple corporate accounts” | Data may belong to several controllers | Never merge/disclose cross-tenant; classify and route to respective owners. |

## 8. Matching Right Type to Processor Instructions

A generic “handleDSR” command is too vague. Each right imposes distinct technical, data, and exception requirements depending on legal regime.

| Request Type | Tasks Assignable to Processor | What to Avoid |
| --- | --- | --- |
| **Access / information** | Locate and export controller-scoped data in approved format | Returning third-party data or confidential system secrets |
| **Rectification** | Update authoritative records, indexes, copies, sync mechanisms | Fixing one copy only for an overnight batch to overwrite it |
| **Erasure / destruction** | Delete eligible records, derived data, caches, downstream items per valid instruction | Deleting legally retained records or marking “done” on enqueue |
| **Restriction of processing** | Apply activity- or field-level hold status; block relevant jobs | Wrongfully deleting or continuing restricted processing |
| **Objection** | Halt/block specified activity post-assessment; adjust permissions | Treating objection as blanket deletion regardless of other bases |
| **Consent withdrawal** | Sync updated consent state; block tasks relying on withdrawn consent | Treating withdrawal as full account deletion or reusing stale consent |
| **Portability / structured export** | Prepare structured export within eligible scope and conditions | Dumping staff details, other customers, or tokens |
| **Automated-decision inquiries** | Locate input data, model/version, outputs, and relevant audit traces | Assuming everyone is entitled to proprietary source code/models |

**When a real request falls outside standard enums or involves sector rules**, record the exact statutory right and tailor tasks rather than forcing an enum and guessing.

### Example: Updating Email in a CRM

The controller confirms a user changed emails. The CRM processor updates contact records, search indexes, and upcoming mail jobs. Yet if an ERP nightly sync keeps pushing the legacy email back into CRM, rectification fails. Data lineage identifies the **source of truth** and sync directions rather than patching only the CRM UI.

## 9. Exchange Protocol: Minimal, Authenticated, No Over-Disclosure

Vendor instructions need enough information to execute accurately without turning orchestration into a warehouse for raw identity documents or customer dossiers.

### 9.1. Suggested Fields

| Field | Purpose |
| --- | --- |
| `instruction_id` | Idempotency key and shared bilateral reference |
| `controller_ref` / `tenant_ref` | Identifies authorized instructing party under contract |
| `case_ref` | Links to managed rights case; avoid embedding real names |
| `operation` | `ERASE`, `ACCESS_EXPORT`, `RECTIFY`, `RESTRICT`, `WITHDRAWAL_SYNC`… |
| `subject_locator` | Vendor-known correlation ID/key; avoid raw emails where possible |
| `dataset_scope` / `purpose_scope` | Bounds affected data and activities |
| `authorization_reference` | Confirms workflow review and approval |
| `requested_action` / `constraints` | Fields, stores, copy types, exceptions, third-party safeguards |
| `deadline` / `priority` | Internal SLA and alerts; never substitutes for statutory deadlines |
| `response_channel` | Authenticated endpoint for ACKs, progress, outcomes |
| `evidence_requirements` | Minimum statuses and confirmation types required |
| `policy_version` | Detects scope edits or superseded older commands |

### 9.2. Fictional JSON Example

~~~json
{
  "instruction_id": "instr-example-0042",
  "case_ref": "DSAR-example-024",
  "controller_ref": "shop-example",
  "tenant_ref": "tenant-demo",
  "operation": "ERASE",
  "subject_locator": {
    "type": "vendor_contact_ref",
    "value": "contact-demo-123"
  },
  "purpose_scope": ["P-NEWSLETTER"],
  "dataset_scope": ["DS-MAILING-CONTACTS"],
  "authorized_by_role": "privacy-operations",
  "authorization_reference": "review-example-8",
  "policy_version": 3,
  "requested_at": "2026-11-30T08:00:00+07:00",
  "internal_due_at": "2026-12-03T08:00:00+07:00",
  "response_channel_ref": "verified-dsar-webhook",
  "requested_evidence": ["per_dataset_status", "executed_at", "exceptions"]
}
~~~

Dates and IDs here are **purely simulated**. Do not treat Dec 3 as a statutory deadline; it illustrates an internal SLA. Real systems must verify legal grounds, representative authority, processing locations, and DPA alignment.

### 9.3. Securing the Exchange Channel

- Mutual authentication and least-privilege tenant-scoped API keys/credentials.
- Approved transport, replay protection, request/webhook signing, or architectural equivalent.
- Include request ID, version, timestamp, TTL where appropriate, and bind operation/subject.
- Never email full exports unencrypted without appropriate safeguards.
- Redact personal data values in logs; audit metadata still needs access control and retention.
- Verify callbacks against spoofing and tenant mismatches; never trust an unauthenticated “completed” webhook.

## 10. Deadlines: One Statutory Clock, Multiple Operational Clocks

The controller must understand statutory start dates and deadlines under applicable law. Processors need **shorter internal milestones** leaving the controller room to consolidate evidence, review exceptions, and reply. Never let vendor SLAs dictate non-compliance with statutory deadlines.

| Milestone Type | Tracked By | Example Action |
| --- | --- | --- |
| Request receipt date | DSAR Operations | Log timestamp, channel, procedural validity |
| Verification completion date | Controller | Confirm subject/authority without over-collecting |
| Initial notice/reply target | Controller per applicable framework | Acknowledge receipt and share procedural info as required |
| Vendor dispatch target | Operations | Issue properly scoped instruction promptly |
| Vendor ACK SLA | Vendor Mgmt / processor | Confirm receipt, supported scope, or clarification needs |
| Vendor execution SLA | Processor | Run jobs, report failures and exceptions |
| Verification deadline | Controller + vendor | Reconcile lingering data, subprocessors, open items |
| Statutory response/completion deadline | Controller / legally accountable party | Deliver reply; assess valid extension rules if applicable |
| Backup lifecycle milestone | Ops owner | Follow retention, restore guards, and accurate disclosure rules |

### Illustrative Timeline

Suppose internal operations set an internal consolidation target of T+10 days:

- T+0: Intake, assign owner, assess verification, apply real statutory deadline rule.
- T+1: Define scope, identify vendors, dispatch approved instructions.
- T+2: Vendor ACKs or requests clarification.
- T+5: Vendor executes and returns per-system statuses.
- T+7: Controller reconciles, resolves errors and follow-ups.
- T+10: Internal outcome ready for response or escalated per workflow.

**This is not a universal recommended SLA.** Where law requires faster turnaround or multiple parties/sensitive data add complexity, adjust accordingly. Build **buffer** for holidays, timezones, outages, third-party dependencies, and extensions only when legally permitted.

### Never “Stop the Clock” Unilaterally

Never assume handing a ticket to a vendor, requesting arbitrary extra documents, or setting status to “Waiting” automatically pauses or extends statutory deadlines. Case managers must document verified legal rules, conditions, and notice evidence where required.

## 11. Coordination Statuses and Idempotency

A single `DONE` flag is too coarse. Track **controller case status** alongside **per-vendor instruction status**.

| Instruction Status | Meaning |
| --- | --- |
| `CREATED` | Prepared, not yet dispatched |
| `SENT` | Sent via approved channel; receipt unconfirmed |
| `ACKNOWLEDGED` | Vendor confirmed receipt; preliminary scoping |
| `NEEDS_CLARIFICATION` | Missing subject locator or unclear scope |
| `ACCEPTED` | Vendor confirms ability to execute instruction |
| `IN_PROGRESS` | Running across one or more components |
| `PARTIALLY_COMPLETED` | Some parts finished; others pending/errored/excepted |
| `EXECUTED` | Vendor reports task execution completed |
| `VERIFIED` | Results reconciled against scope criteria |
| `REJECTED_WITH_REASON` | Instruction declined with reasons and follow-up path |
| `ESCALATED` | Requires legal, technical, or contract-management intervention |
| `CLOSED` | Instruction concluded per recorded decision; does not close parent rights case |

### Why Is Idempotency Required?

Webhooks fail, clients retry, message queues redeliver, and regional replicas sync late. An instruction can arrive **multiple times**; processors must never delete the wrong entity or create conflicting state. Use **instruction IDs**, versions, and verified subject scopes so re-execution preserves exact state.

### Out-of-Order Events Must Not Overwrite Newer Decisions

If instruction version 4 stops newsletters while stale record version 3 allowed them, late arrival of version 3 must never re-enable restricted processing. Enforce version checks, transactions, ordered events, or equivalent system controls.

### “Received” Is Not “Deleted”

Separate three evidence tiers:

1. **Delivery/ACK evidence:** Message reached the right processor and was accepted.
2. **Execution evidence:** Specific jobs ran, reporting success/failure per store.
3. **Verification evidence:** Target stores confirm absence/update, copy/source regeneration checks passed, and open items resolved.

## 12. Workflow Orchestration: Technical Pseudocode

This mock code highlights **decision authorization, scoping, idempotency, and separating dispatch from verified completion**; it is not production code.

~~~typescript
type RightsAction =
  | "ACCESS_EXPORT"
  | "RECTIFY"
  | "ERASE"
  | "RESTRICT"
  | "WITHDRAWAL_SYNC";

type VendorInstruction = {
  instructionId: string;
  controllerId: string;
  vendorId: string;
  subjectRef: string;
  purposeIds: string[];
  datasetIds: string[];
  operation: RightsAction;
  policyVersion: number;
  decisionRef: string;
};

async function dispatchApprovedInstruction(item: VendorInstruction) {
  const decision = await loadVerifiedPrivacyDecision(item.decisionRef);
  if (!decision || !decision.permits(item)) {
    return { status: "REVIEW_REQUIRED" };
  }

  const contract = await loadActiveVendorContract(item.vendorId);
  if (!contract || !contract.covers(item)) {
    return { status: "ESCALATE_VENDOR_SCOPE" };
  }

  // Block wrong-tenant/subject dispatch; keep retries idempotent.
  const existing = await findInstruction(item.instructionId);
  if (existing && existing.policyVersion > item.policyVersion) {
    return { status: "STALE_INSTRUCTION_REJECTED" };
  }

  const response = await sendViaApprovedVendorChannel(item, {
    idempotencyKey: item.instructionId
  });

  await recordMinimalAudit({
    instructionId: item.instructionId,
    vendorId: item.vendorId,
    operation: item.operation,
    status: response.status
  });

  // Never equate accepted or HTTP 200 with rights completion.
  return { status: "AWAITING_EXECUTION_AND_VERIFICATION" };
}
~~~

**Do not run directly:** Lacks mutual auth, subject mapping, tenant authorization, replay protection, transactional outbox/retries, cryptographic evidence, callback versioning, statutory exception logic, and sensitive-data protections. Live code requires Security, Privacy/Legal, and Engineering review.

### Event-Driven vs. Synchronous APIs

**Synchronous APIs** fit small immediate operations, yet cannot replace checking copies and downstream systems. **Event-driven workflows** fit long multi-party chains, demanding correlation IDs, state tracking, idempotency, retries, dead-letter queues, and duplicate/scope protections.

Never push raw personal data into message queues merely for convenience; use permissioned lookup references wherever secure lookup exists.

## 13. Subprocessors: Accountability Does Not Stop at Tier-1 Vendors

Suppose a company uses email vendor **A**; A uses storage service **B** and delivery analytics **C**. Erasing a contact at A **does not guarantee** B and C handled their copies.

~~~mermaid
flowchart LR
    U["Data subject"] --> C["Controller / DSAR team"]
    C --> A["Processor A:<br/>Email platform"]
    A --> B["Subprocessor B:<br/>Storage"]
    A --> D["Subprocessor C:<br/>Delivery analytics"]
    B --> A
    D --> A
    A --> R["Evidence +<br/>exceptions + statuses"]
    R --> C
    C --> U
~~~

### Chain Requirements to Document

- **Subprocessor authorization:** consent/notice mechanisms under law and DPA.
- **Scope and fields flowing downstream:** field set, purpose, storage region, retention.
- **Instruction relay point:** controller instructs A, A coordinates B/C under contract; avoid issuing ad-hoc commands directly to parties lacking contractual/legal privity.
- **Evidence collection:** A aggregates per-location outcomes, limits, and exceptions; controller retains audit rights under contract/law.
- **Subprocessor changes:** update data-flow maps, rights scope, lingering locations, and transparency notices as needed.

### Unauthorized Subprocessor Usage

Never fix an unapproved subprocessor merely by updating a vendor list to “match reality.” Evaluate **process/contract breach, subject risk, shared data, containment/remediation**, and statutory notification duties across Privacy/Legal, Security, and Vendor Management.

## 14. Access Rights: Retrieving Vendor Data to Reply to the Subject

A person requests access to their data. A CRM vendor may return contacts, communication history, segments, and processing logs. You cannot dump the whole tenant database and send the raw file to the user.

### Controlled Retrieval Process

1. Controller verifies requester and decides rights scope, conditions, and exceptions.
2. Data team resolves the subject’s ID mapping inside the CRM.
3. Processor prepares a scoped export **strictly for the dataset and person** in agreed format.
4. Apply filtering and inspect against third-party data, secrets, and security rules before delivery.
5. Controller consolidates across sources, checking duplicates, context, and accuracy.
6. Deliver via authenticated/secure channel; store minimal evidence.

### Export Quality Checks

| Question | Error Indicator |
| --- | --- |
| Right subject? | File holds another contact sharing an old email or device. |
| Complete scope? | Missing derived datasets the controller ruled disclosable. |
| Any others’ info? | Ticket names buyers or staff outside scope. |
| Any confidential data? | File exposes API keys, tokens, or system configs. |
| Usable and understandable? | Export contains opaque internal codes lacking clear labels. |
| Deliverable securely? | Public download link lacking recipient access control. |

**A processor returning data for controller review does not mean the vendor replies to subjects directly.** Role allocation must be defined in the DPA and governing law.

## 15. Rectification: Making Fixes Stick Across Sources and Copies

Suppose a customer updates their phone number in the app. The CRM processor and SMS processor still hold the old number. If tomorrow’s batch sync pulls from an older store, the wrong number returns.

### What to Determine

- **Source of truth** per attribute and who holds edit authority.
- **Sync direction:** A → B → C, batch vs. real-time, ordering, and conflict handling.
- **Data versions and timestamps:** newer updates must never be overwritten by older events.
- **Downstream exports:** must recipients be updated, restricted, or notified under applicable rules?
- **Change history:** records requiring retention for statutory or audit purposes must not be silently falsified; determine proper addendum/amendment logging.
- **Verification proof:** re-read source store, CRM, SMS vendor, and verify overnight jobs.

**Editing an email/ticket mentioning multiple people** requires reviewing each subject’s rights; never alter original legal records where an addendum/annotation is the proper mechanism.

## 16. Erasure, Retention, and Backups at Processors

For deletion requests, controllers may instruct one or more processors to erase eligible data. Yet **deletion at a vendor is rarely one API call taking instant effect across all copies**.

### Locations to Check

| Data Location | Example | Evidence Needed from Processor |
| --- | --- | --- |
| Primary store | Contact row, user profile | Deletion executed and reconciled |
| Replicas/caches | Query replicas, mail-send caches | Invalidation/replication status; stale read checks |
| Search index | Contact lookup index | Reindexed or ID removed within scope |
| Events/queues | Queued mail jobs, dead-letter | Blocked barred activities; no regeneration |
| File exports | CSVs, campaign temp data | Location, owner, deletion/handling scope |
| Analytics/derived | Segments, user-level stats | Linkability check and handling plan |
| Logs | Events with emails or metadata | Appropriate retention, access restriction, handling conditions |
| Backups/snapshots | Recovery copies | Rotation policy, restore controls, protection against reactivation |
| Subprocessors | Downstream storage/analytics | Scope confirmation and results through contract chain |

### Backups Do Not Support Row-by-Row Deletion

Vendors must explain **storage method, retention, access limits, whether backups are used outside disaster recovery, and what occurs on restore**. One pattern uses a minimal deletion ledger reapplying deletions/restrictions before restored data serves new processing. This alone does not guarantee compliance everywhere; Legal/Privacy must assess against governing law.

### Independent Retention Duties of Vendors

If a processor or recipient holds independent statutory retention duties for specific records, verify the **legal role of that retention**, exact clauses, minimal fields, and usage restrictions. Never let a vague “we keep everything for compliance” block an entire instruction.

## 17. Restriction, Objection, and Consent Withdrawal Across External Systems

Not every request is a deletion order.

### 17.1. Restriction of Processing

Certain activities may need blocking while underlying records remain under verified grounds—for instance, barring a contact from ads while keeping valid transaction details. Processors may need **per-purpose statuses**, API enforcement, and consumer checks; a single `is_deleted=false` flag cannot capture this scope.

### 17.2. Objection to Processing

Rights and consequences vary by legal basis and context. Once the controller determines a purpose must halt, instructions must target **the exact stopped activity**—never allowing a vendor to switch the same activity to another basis to keep running it.

### 17.3. Consent Withdrawal

For consent-based activities, withdrawal events must reach every component capable of firing SDKs, sending emails, building segments, scoring, or sharing. Recording `WITHDRAWN` inside the controller does not update vendors automatically:

1. Increment version or emit ordered withdrawal events.
2. Block new execution at enforcement points.
3. Send scoped update instructions to relevant processors and subprocessors.
4. Verify recipient states, handling retries and errors.
5. Review previously collected data, retention, and deletion rights where conditions apply.

**Withdrawing consent does not automatically erase data backed by separate valid bases**, yet forbids continuing processing for the withdrawn purpose.

## 18. Non-Account Users, Multi-Person Records, and Representatives

### 18.1. Delivery Recipients Without Accounts

A gift recipient receives a parcel ordered by someone else. Their phone number sits in CRM, courier, and notification systems. They request deleting their number post-delivery.

Never refuse simply because they lack a buyer account. The controller must verify the **link between requester and data** proportionately, assess retained records, and separate purposes. Vendors can locate records via a controller-provided **order recipient reference** post-verification instead of sharing the full order exposing buyer details.

### 18.2. Tickets Holding Multiple People’s Data

Buyer, recipient, and support agents can all appear in one ticket. On an access/erasure/rectification request, processors must not blindly dump or wipe the entire ticket. Identify **relevant portions, rights, and exceptions**, applying redaction, splitting, or other measures per valid decision.

### 18.3. Representatives and Children’s Data

Before executing parent/guardian requests, verify authority and scope under applicable law. Processors must never assume account-management permissions grant access/deletion across another person’s records. Representative proof is sensitive data; share only minimally needed details.

### 18.4. Identity Collisions During Mapping

Emails change, get recycled, or overlap across systems. One contact ID may link multiple addresses; a family account may span multiple individuals. Uncontrolled mapping risks **erasing or exporting the wrong person’s data**. For irreversible or broad operations, enforce extra checks, dry-runs, and risk-matched approvals.

## 19. End-to-End Scenario: Marketing Deletion at an E-Commerce Marketplace

### 19.1. Context

An e-commerce marketplace operates:

- **Internal CRM:** stores marketing profiles and contact preferences.
- **Processor A — email provider:** holds contact lists and campaign logs within service scope.
- **Processor B — analytics platform:** ingests browsing events and builds segments where permitted.
- **Subprocessor A1:** stores email delivery telemetry for A.
- **Courier partner C:** may hold independent roles and duties by activity, requiring verification.
- **Invoice archive:** stores records under separately assessed obligations.

Customer Lan requests: “Stop using my information for advertising and delete marketing profiles no longer needed.” Lan still has an order in transit.

### 19.2. Separating Purposes

| Purpose | Active Processing | Must Evaluate |
| --- | --- | --- |
| P-AD | Targeted ads or audience sharing | Conditions to continue, Lan’s choices, deletion/restriction, recipients |
| P-NEWS | Promotional newsletters | Preferences, suppression logic, lists at email vendor |
| P-ORDER | Fulfilling order currently in transit | Data scope strictly needed to complete valid transaction |
| P-INVOICE | Issuing/retaining statutory records if required | Legal source, required fields, retention, rights |
| P-SECURITY | Anti-abuse/auth under applicable conditions | Actually needed log data and retention |

Sending a blanket “erase all user data” command to every vendor disrupts live deliveries and valid duties; conversely, clicking “unsubscribe” on the frontend **fails** if ad teams reuse legacy segments.

### 19.3. Interaction Diagram

~~~mermaid
sequenceDiagram
    participant U as Lan / subject
    participant C as Controller / Privacy
    participant A as Email processor A
    participant A1 as Subprocessor A1
    participant B as Analytics processor B
    U->>C: Request stop & delete marketing
    C->>C: Verify, separate P-AD/P-NEWS from P-ORDER
    C->>A: ERASURE/RESTRICTION per contact & purpose
    C->>B: Halt P-AD processing + related data
    A->>A1: Relay in-scope instruction
    A1-->>A: Outcomes and exceptions
    A-->>C: ACK then EXECUTED/VERIFIED
    B-->>C: Outcomes across segments, events, downstream
    C->>C: Check queued jobs, derived data & rights
    C-->>U: Reply on completed scope & valid retained scope
~~~

### 19.4. Illustrative Decision Table

| Dataset / Holder | Handling for Lan’s Request | Must Verify |
| --- | --- | --- |
| Internal marketing CRM | Restrict/erase no longer permitted parts per decision | Cross-purpose data and rights state |
| Email contacts at A | Instruct suppression/deletion accordingly; preserve blocklist strictly to avoid re-sending | How vendor scopes and retains suppression lists |
| Ad segments at B | Stop creation/use; handle existing segments per applicable rules | Sub-store events, partners, derived outputs |
| Subprocessor A1 | A coordinates and supplies evidence across relevant scope | Copies, retention, deletion status |
| In-transit order & C | Never cancel active order or erase shipping address just for marketing opt-out | Fulfillment duties and required delivery data |
| Invoices | Retain validly obligated subset under restricted access | Clauses, periods, purposes, systems |
| Marketing queue | Cancel disallowed jobs; inspect consumers | Pre-request enqueued email jobs |

### 19.5. Failures to Catch

- A returns HTTP 202 with no execution result, yet controller replies “deleted.”
- B deletes current segments, then a nightly job rebuilds them from old events.
- Subprocessor A1 retains copies longer than stated and A has no visibility.
- Contact is deleted while poorly designed suppression lets the user get re-imported and emailed.
- Courier receives a full address wipe while the shipment is still out for delivery.
- Case lacks deadlines and owners when a vendor stops replying.

### 19.6. Completion Criteria

The controller can prove accurate request assessment, properly scoped instructions, cessation of disallowed marketing, verified outcomes per recipient, resolution of valid exceptions, and truthful communication. Never treat a few green tickets as sufficient across the whole chain.

## 20. Second Scenario: EdTech Learner Requesting Vendor-Held Data

An online learning platform uses a processor to store speaking-practice videos and a subprocessor for audio analysis. A learner requests access and deletion of voice recordings. Some recordings sit in an experimental recommendation model project.

### Questions to Resolve

1. What roles do the platform and partners hold for **video storage**, **audio analysis**, and **model training**? Are roles identical across all three?
2. Did the request come from the learner, a parent, or a representative? What verification fits the context?
3. Do videos capture voices or faces of other individuals?
4. Which versions/copies exist across storage, CDN, feature stores, and subprocessors?
5. Must model training be evaluated as a distinct processing purpose?
6. If the processor deletes only the raw audio file, do embeddings and derived outputs still relate to the learner?
7. Do special retention conditions or valid exceptions apply?
8. What evidence proves processing stopped or data was handled as decided?

**Implementation direction:** Map source → processor → subprocessor → derived outputs; separate learning-record rights from model-training purposes; Legal/Privacy assesses conditions and exceptions; processors act strictly on scoped instructions. Never assume deleting an audio file makes a trained model “completely forget” the data.

## 21. Handling Errors, Disputes, and Incidents

### 21.1. Vendor Claims “No Data Found”

May be true—or caused by wrong locators, data sitting at a subprocessor, derived data, or wrong-tenant lookup. Cross-check data flows and transfer logs; ask the vendor to check approved correlation IDs. **Never log “no data” from a single failed lookup.**

### 21.2. Vendor Cites Retention Obligations

Request exact statutory basis and applicable role, data classes, purpose, retention period, and access limits. Legal/Privacy evaluates whether the vendor holds as processor under instructions, independent controller for a separate activity, or under valid retention grounds. Never force vendors to wipe independently mandated tax records; equally, never let vague “compliance” claims justify keeping all marketing data.

### 21.3. Prolonged Vendor API Outage

Switch to approved support channels, trigger escalation, set status `PARTIALLY_COMPLETED` with deadlines, and consider halting new data feeds if risk warrants. Never email personal data to a vendor employee’s personal inbox “to move faster” through unapproved channels.

### 21.4. Out-of-Scope Processing Discovered

If a processor uses data beyond permitted purposes or shares with unapproved parties, this ceases to be a routine rights request. Evaluate **incident investigation workflows, flow restrictions, impact assessments, breach notification duties, and individual rights** under applicable regimes with Security and Legal/Privacy.

### 21.5. Suspected Accidental Deletion or Investigation Tampering

Attackers may impersonate account owners to wipe logs; staff may issue unauthorized instructions. Enforce proportionate verification, least-privilege approvals, and review gates on irreversible actions. Never blanket-deny deletion requests citing unspecified “security reasons.”

## 22. Integration Testing and Contractual Controls

| Test | Test Data / Scenario | Outcome to Verify |
| --- | --- | --- |
| Vendor honors exact tenant | Request for tenant X where IDs overlap tenant Y | Impacts X only; never leaks/alters Y |
| Instruction lacking authorization | Direct API call without valid approval | Vendor rejects/escalates; never exports or deletes |
| Narrow purpose scope | Delete P-NEWS while preserving valid order purposes | No out-of-scope deletion or disclosure |
| One person, multiple IDs | CRM ID differs from email-vendor ID | Accurate mapping; no misses or wrong merges |
| Multi-subject data | Ticket holds customer and staff | No wrong disclosure or deletion of others |
| Duplicate command | Same instruction ID sent twice | Idempotent; no flipped or doubled effects |
| Stale command arrives late | Version 3 arrives after Version 4 | Never reverts newer restriction/state |
| Vendor ACKs without executing | Returns accepted/202 | Case never marks `VERIFIED` |
| Partial vendor execution | Main DB clears; cache fails | `PARTIAL`; retries, owner, separate evidence |
| Unresponsive subprocessor | Processor ran; subprocessor pending | Never claims full done; escalates per duties |
| Data exported to third party | Independent recipient role | Follows legal coordination; no invalid orders |
| Queue runs post-withdrawal | Queued marketing message in queue | Disallowed side effect blocked |
| Backup restore | Restore pre-deletion snapshot | Deleted data not reactivated into live processing |
| Access export | Vendor file contains another user’s row | Filtered/redacted; never sent to subject |
| Deadline near breach | Vendor times out while case awaits review | Escalates before deadline; extends only if valid |
| Contract termination | Processor returns or deletes data per contract/law | Handover record, copies, subprocessors, valid proof |

### Evidence Depth

Matched to risk, evidence includes authenticated receipts, per-dataset statuses, execution counts, test-account verification queries, subprocessor confirmations, field-contract reconciliation logs, and audit records. **Never ask vendors to send back deleted raw personal data “to prove deletion”** when low-exposure verification suffices.

### Pre-Production Testing

Use synthetic data simulating timeouts, retries, duplicates, out-of-order events, wrong tenants, wrong subjects, partial failures, legal holds, vendor suspension, and restores. Test human ops beyond APIs: who catches escalations, who re-triggers, who signs off, and what reaches the user.

## 23. DPAs and Offboarding Must Support Real Rights Fulfillment

A DPA may promise broad compliance while lacking **APIs, contacts, operational scope, and evidence** needed in practice. Review with Legal/Privacy and Procurement:

| Clause Area | Negotiation / Verification Questions |
| --- | --- |
| Documented instructions | Who may instruct, via which channel, what scope, and when must processor flag conflicts? |
| Rights assistance | Which rights are supported technically vs. manually, with what limits or fees? |
| Turnaround & escalation | ACK, execution, verification, urgency, priority tiers, backup contacts |
| Authorization | Preventing spoofed requests, tenant isolation, logs, protecting rights records |
| Subprocessors | Approval terms, flow-down obligations, accountability chain, reporting |
| Deletion & data return | Export formats, erasure scope across copies/backups, timelines, certifications |
| Audit rights | Records and inspection rights under regulations and contracts |
| Derived data | Analytics, logs, AI, feature stores, and vendor’s own usage boundaries |
| Termination | Data return, deletion, valid holds, subprocessors, final evidence |
| Service changes | Integrations, schemas, recipients, storage regions, new purposes, change notices |

### Offboarding Workflow

When leaving a vendor, do more than revoking API keys. Identify active processing, data needed to sustain service and subject rights, data requiring return/deletion per law and contract, validly retained data, copies/subprocessors, evidence, and contacts for open requests.

Open rights tickets must **transfer cleanly with assigned owners**; never lose requests because a vendor changed or admin accounts closed.

## 24. Sample Runbook for DSAR Vendor Coordination

This sample uses **mock metadata and identifiers**; never treat it as a mandatory legal template or approved configuration.

~~~yaml
case_id: "DSAR-demo-024"
request_type: "ERASURE"
request_received_at: "2026-11-30T08:00:00+07:00"
case_owner: "Privacy Operations"
jurisdiction_and_deadline:
  legal_review_status: "pending_verified_framework"
  legal_deadline: "to_be_calculated_from_applicable_rules"
  internal_review_due: "set_by_case_owner"
identity_and_authority:
  result: "verified_for_training_example"
  evidence_ref: "restricted-proof-demo"
purpose_scope:
  - "P-NEWSLETTER"
data_subject_ref: "subject-demo-01"
data_map_reference: "map-demo-001"
vendor_instructions:
  - instruction_id: "instr-demo-0042"
    vendor_id: "processor-email-A"
    vendor_role: "processor"
    tenant_ref: "tenant-demo"
    subject_locator_ref: "contact-demo-123"
    operation: "ERASE"
    dataset_scope: ["DS-EMAIL-CONTACTS"]
    policy_version: 3
    status: "ACKNOWLEDGED"
    subprocessor_follow_up: "pending"
    result_evidence_ref: "pending"
    escalation_owner: "Vendor Management"
  - instruction_id: "instr-demo-0043"
    vendor_id: "processor-analytics-B"
    vendor_role: "processor"
    subject_locator_ref: "analytics-demo-456"
    operation: "RESTRICT"
    dataset_scope: ["DS-AD-SEGMENTS"]
    policy_version: 2
    status: "IN_PROGRESS"
    result_evidence_ref: "pending"
decision_and_exceptions:
  reviewed_by: "Legal/Privacy"
  legal_hold_status: "pending_if_applicable"
  restricted_retention: "evaluate_if_applicable"
verification:
  completed_vendor_scopes: []
  open_scopes: ["processor-email-A", "processor-analytics-B"]
  callback_authentication: "required"
  stale_event_prevention: "versioned"
  resynchronization_test: "pending"
subject_communications:
  acknowledgement: "pending"
  final_response: "not_sent_until_scoped_outcomes_verified"
audit:
  store_only_necessary_metadata: true
  retention_policy_ref: "pending_review"
review_triggers:
  - "vendor_failure"
  - "new_subprocessor"
  - "subject_mapping_conflict"
  - "request_scope_change"
  - "deadline_risk"
~~~

### Interpretation

Each vendor carries its own instruction, dataset scope, and status. One vendor completing does not mark the case complete. `legal_deadline` must come from the governing statutory framework rather than internal SLAs. `evidence_ref` points to permissioned records rather than copying subject contents into general YAML files.

## 25. Coordination Quality Metrics

| Metric | Meaning | Limitation |
| --- | --- | --- |
| % processors with owner, DPA, DSR contact | Readiness ahead of requests | Having a contact does not prove responsiveness. |
| % datasets with vendor/subprocessor map | Flow visibility | Does not prove uncataloged flows don’t exist. |
| Time from intake to valid instruction | Initial orchestration speed | Fast dispatch with wrong scope causes harm. |
| % instructions ACKed within SLA | Receipt responsiveness | ACK is not execution. |
| Verified execution rate | Evidence-backed completion | Surface certificates never replace risk-matched checks. |
| Subprocessors lacking status | Downstream blind spots | Balance risk and permissions without unreasonable demands. |
| Cases risking statutory deadline breach | Early escalation need | Wrong deadline math skews this metric. |
| Wrong-subject / wrong-tenant errors | Severe auth/mapping failure | Goal is zero prevention, not just counting. |
| Post-deletion/withdrawal data resurrection | Orchestration and sync quality | Inspect producers, consumers, and vendors. |
| % vendors tested on schema/API changes | Drift resilience | Paper reviews alone miss live behavior. |

### What Not to Optimize Blindly

Never chase “fast ticket closure” by defaulting `VERIFIED`, skipping exceptions, hiding errors, or collecting unneeded personal data. Sound metrics **surface problems and ensure accurate fulfillment**, preserving transparency.

## 26. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling every recipient a processor | Wrong instructions, ignores independent controllers | Assign roles by activity and purpose with Legal/Privacy |
| Controller delegates everything to vendor | Loses legal owner and response synthesis | Keep central case owner and verified scope decisions |
| Tracking tier-1 vendors while ignoring subprocessors | Copies linger off-map | Maintain subprocessor maps and contractual flow-downs |
| Using raw emails to identify all accounts | Cross-person/tenant exposure | Scoped authoritative ID mappings and verification |
| Forwarding ID scans to every vendor | Spawns extra sensitive stores | Minimize verification payloads; send attestations |
| One `DELETE` across all purposes | Wipes valid records and others’ rights | Split scope by activity, dataset, subject, exceptions |
| Processor unilaterally decides “must retain forever” | Exceeds role or over-retains | Demand statutory grounds; review by role |
| API HTTP 200 equals deleted | Actually only ACKed or queued | Separate `ACK`, `EXECUTED`, `VERIFIED` |
| Ignoring partial failures | Case closes while systems lag | Per-vendor status, retries, escalation, truthful reply |
| Old batches recreate data post-withdrawal | Disallowed processing resumes | Policy rechecks, versioning, consumer blocks |
| Replying before vendor evidence arrives | Subject gets inaccurate assurance | Report verified parts; list open items |
| Treating vendor SLA as statutory deadline | Late or miscalculated compliance | Configure statutory rules with internal buffers |
| Skipping wrong-tenant or non-account tests | Wrongful wipes/leaks or missed subjects | Test identity, auth, linkage, fallback intake |
| Editing only privacy notices when bad flows appear | Out-of-scope processing continues | Contain/fix flows, check legal bases, then update docs |
| Turning off APIs as sole vendor offboarding | Orphaned copies and open cases | Offboard with return/delete, subprocessors, evidence |

## 27. Guided Practice Exercises

### Exercise A — Two Processors and an Unresponsive Subprocessor

A customer requests erasing ad profiles. Internal CRM deleted theirs; email vendor A confirmed execution; analytics B hasn’t replied; A’s subprocessor C lacks confirmation. Deadline approaches.

**Tasks:**

1. Diagram controller–A–B–C showing roles and data locations.
2. Build a per-instruction status table without collapsing to `DONE`.
3. Name escalation owners for B and A/C.
4. Separate provably completed items from open items.
5. Draft a customer reply without falsely claiming full deletion before evidence exists.

**Guidance:** Controller keeps case ownership; A coordinates C under the DPA; B escalates; reply separates completed vs. unverified portions alongside applicable rights/deadlines.

### Exercise B — Vendor Receives Direct User Request

Someone messages an email provider: “Tell me what Company X collected about me.” Vendor finds that email in three tenants without verified identity.

**Tasks:** Design intake, role split, cross-tenant protection, routing to the right controller, and minimal logging. Explain why the vendor cannot export all three tenants.

**Guidance:** Matching email never proves cross-tenant access; determine role per tenant and scope without leaking records or customer relationships.

### Exercise C — Sync Bug Breaking Rectification

Customer updates phone number in the app. CRM vendor updates it, yet legacy ERP keeps overwriting it nightly.

**Tasks:** Identify source of truth, mapping keys, version conflict, jobs to fix, verification metadata, and three post-fix test cases.

**Guidance:** Rectification fails if fixed in one place only; prevent stale sources from overwriting newer truths and sync relevant recipients.

### Exercise D — Deletion Request from Non-Account Recipient

Parcel recipient Binh asks to delete their phone number post-delivery. Data sits across orders, courier, and SMS vendor. Buyer An holds the account and separate info.

**Tasks:** Verify Binh’s request without exposing An’s order; determine courier/SMS roles per activity; draft minimal per-party instructions; list retention checks before deletion.

**Guidance:** Non-buyers can still be data subjects; never delete or expose An’s details baselessly; inspect delivery duties and statutory retention if any.

### Exercise E — Consent Withdrawal vs. Queued Job

User withdraws newsletter consent at 12:00. Vendor A enqueued mail at 11:00 for 16:00 delivery. System B receives `WITHDRAWN` v10, while delayed `GRANTED` v9 arrives later.

**Tasks:** Identify block points, version checks, state required at A and B, user disclosure, and concurrency tests.

**Guidance:** Prior queueing never authorizes sending after legal conditions change; consumers verify live state, and stale versions never revert withdrawals.

### Exercise F — SaaS Platform Offboarding

A company migrates CRMs. Old vendor says primary records are deleted while retaining logs and backups on its own schedule; two access requests remain open.

**Tasks:** Build checklist covering transfer, log/backup checks, subprocessors, valid retention, open requests, evidence sources, and sign-off owner.

**Guidance:** Locking admin logins is not offboarding. Audit terms, roles, retention, in-flight requests, and reconcilable proof.

## 28. Pre-Release Checklist for Vendor Rights Workflows

- [ ] Roles mapped accurately per dataset, purpose, and activity.
- [ ] Vendor/subprocessor profiles, DPAs/equivalents, technical and legal contacts established.
- [ ] Data inventory, data flows, and subject linkage sufficient to locate records.
- [ ] Intake handles non-account data subjects.
- [ ] Identity/representative verification proportionate and safeguards sensitive data.
- [ ] Legal/Privacy confirms right types, conditions, exceptions, and governing deadlines.
- [ ] Case owner and decision authority clear; vendors never guess rights scope.
- [ ] Vendor instructions authenticated and scoped by tenant, subject, purpose, dataset.
- [ ] Raw dossiers or excessive verification docs never broadcast to vendors.
- [ ] Internal ACK, execution, verification, and escalation SLAs fit statutory deadlines.
- [ ] Controller never treats ACK or HTTP 200 as completion proof.
- [ ] Per-vendor and per-subprocessor statuses maintained; partial errors never hidden.
- [ ] Idempotency, versioning, retries, dead-letter queues, and callback validation implemented.
- [ ] Safeguards prevent stale syncs or queued jobs from recreating restricted/deleted data.
- [ ] Erasure covers logs, backups, caches, indexes, derived data, and vendors.
- [ ] Access/exports enforce third-party protection and secure transfer.
- [ ] Rectification tracks source of truth and multi-directional syncs.
- [ ] Withdrawals and restrictions propagate to exact purposes and recipients.
- [ ] Workflows handle direct-to-processor requests, independent controllers, and role disputes.
- [ ] Decisions, evidence, and truthful user replies cover completed vs. pending items.
- [ ] Workflow audit logs enforce purpose limits, access controls, minimal fields, and retention.
- [ ] Tests cover wrong-subject, wrong-tenant, subprocessors, retries, timeouts, restores, offboarding.

### Definition of Done

A reviewer can trace any request end-to-end:

**Subject → verification & right → controller/processor roles → purpose/dataset/recipient map → authorized instructions → per-vendor/subprocessor statuses → exceptions & deadlines → execution/verification evidence → subject response**.

Wherever a link lacks clarity, record **unverified gap**, owner, risk, and next steps—never flip a dashboard green prematurely.

## 29. End-of-Lesson Self-Check Questions

1. Why isn’t a data recipient automatically a processor for every activity?
2. How does GDPR Article 28(3)(e) relate to a controller answering subject requests?
3. Why can’t a controller treat forwarding a request to a vendor as fulfilling its duty?
4. What should a processor do upon receiving a user request directly before disclosing data?
5. Which minimum metadata does a vendor need to execute a deletion instruction accurately?
6. Why avoid sending national ID/passport scans to every vendor to verify identity?
7. How do `ACK`, `EXECUTED`, and `VERIFIED` differ?
8. Why can a slow subprocessor alter overall case conclusions?
9. How do you prevent stale events from restoring withdrawn consent or deleted data?
10. Which parties may hold data about a non-account delivery recipient?
11. If a vendor claims it must keep all data for “compliance,” what clarifications should the controller demand?
12. Should withdrawing ad consent automatically wipe valid order records?
13. Why must rectification trace sources of truth and lineage?
14. Which backup/restore elements require verification during vendor erasure handling?
15. Which test cases catch third-party data leaking in access exports?
16. Why do open DSARs still require owners and evidence when terminating a vendor contract?

**Suggested Answers:** Roles derive from actual purpose and activity, not vendor labels. Controllers coordinate and verify; processors assist per instructions and duties; subprocessors require managed chains. Instructions need scope, identity mapping, auth, versioning, and proof. ACK confirms receipt; EXECUTED reports run completion; VERIFIED confirms reconciled outcomes. Never apply one delete/withdrawal across unrelated purposes; multi-subject data and copies demand review. Deadlines, exceptions, and notices follow applicable law.

## 30. References and Principles of Use

1. **EU GDPR — Regulation (EU) 2016/679**, notably Article 12, Chapter III, Article 19, Article 28, and Article 32. Official text: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **European Data Protection Board (EDPB)** — controller/processor role guidelines: [EDPB Guidelines on Controller and Processor](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-072020-concepts-controller-and-processor-gdpr_en).
3. **Vietnam — Personal Data Protection Law No. 91/2025/QH15**, effective 01/01/2026: [Government Gazette](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm).
4. **Vietnam — Decree No. 356/2025/ND-CP**, effective 01/01/2026, detailing implementation of the Personal Data Protection Law: [Government Legal Portal](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

**In live application:** check currently effective laws, sector rules, joint/independent/processor roles, contracts, transfers, and specific right conditions. Exercises and pseudocode never substitute for authorized legal advice.

## 31. Remember and Apply

**A data subject rights request does not stop at your organizational perimeter.** Whenever data sits in SaaS tools, vendors, subprocessors, or independent recipients, know who owns what, issue authorized instructions, track each target, and verify completed scope. Processors must be architected to support privacy from day one—not improvised via ad-hoc emails during incidents.

In your next project, pick **one rights request spanning at least two vendors**, diagram controller–processor–subprocessor data flows, draft minimal instruction envelopes per party, simulate one vendor returning `ACK` without `EXECUTED` alongside a subprocessor error, and write a user reply stating strictly verified outcomes. That turns **Privacy by Design, transparency, and subject rights** into an owned, timely, controlled, and provable coordination process.
