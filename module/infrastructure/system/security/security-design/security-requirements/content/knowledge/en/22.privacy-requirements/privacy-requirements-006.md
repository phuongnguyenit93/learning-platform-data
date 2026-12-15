# Data deletion

## 1. Data Deletion Requirements in Privacy Design

Data deletion is the capability to receive, evaluate, execute, and prove the removal of data according to scope, processing purposes, and applicable conditions. In privacy design, this requirement covers serving data subjects, deciding what to retain, and coordinating all systems processing the data.

For example, a customer requests deletion of information provided to a service. Disabling customer login does not automatically handle CRM profiles, support tickets, analytics data, or copies sent to vendors. Conversely, a request to delete marketing records may not require closing the entire account.

Specifications must answer:

- Who is requesting, which subject does it concern, and what verification proof suffices?
- Which data is in scope, what purposes does it serve, and in which systems does it reside?
- Which parts get deleted, which require a separate decision, and who is accountable?
- When must usage stop, and when must deletion finish across live stores and remaining copies?
- How do we prevent data re-ingestion and report outcomes accurately matching what was executed?

NIST Privacy Framework 1.0 covers accessing data elements for deletion, disposing of data per policy, minimizing audits, and verifying technical safeguards under CT.DM-P. These serve as reference points for turning privacy goals into system requirements. See [NIST Privacy Framework 1.0 — Core](https://www.nist.gov/system/files/documents/2021/05/05/NIST-Privacy-Framework-V1.0-Core-PDF.pdf).

Determining legal obligations and deadlines must follow the project's applicable jurisdiction. The language of this lesson does not determine which national regulations govern a system.

## 2. Data Deletion, Account Closure, and Related Actions

| Action | Direct Outcome | Decisions Still Requiring Clarification |
| --- | --- | --- |
| Deactivate account | User can no longer sign in via that flow | How are profile data, history, and copies handled? |
| Revoke sessions or tokens | Restricts credential usage | Do stored or exported records still exist? |
| Delete user-selected content | Handles a specific document, post, or record | Does other subject-related data elsewhere fall under the request? |
| Delete personal data on request | Handles decided data categories | Are there exceptions, pending copies, or recipients to track? |
| Retention-based deletion | Processes data upon expiration conditions | How are clocks, holds, and renewals managed? |
| Restrict processing | Retains data within permitted bounds while halting certain uses | Who may read it and when must it be re-evaluated? |
| Anonymize data | Transforms data per evaluated anonymization target | Does the result truly meet the target and approved decision? |

Replacing an email with a UUID or setting `deleted = true` does not prove completion of a personal data deletion request. Each action needs a product meaning and verifiable assurance level.

Under GDPR, EDPB guidance explains that the right to erasure carries application conditions and exceptions. For instance, withdrawing consent involves checking whether another lawful basis remains; not every request results in deleting all data. See [EDPB — Right to erasure](https://www.edpb.europa.eu/sme/be-compliant/respect-individuals-rights_en#right-to-erasure-right-to-be-forgotten). This is an example under a specific framework, not a universal legal rule for all projects.

Technically, systems must represent differing decisions per data category. A single "account deleted" flag fails this need if it obscures parts still retained or awaiting disposal.

## 3. Data Scope Must Be Defined by Subject and Purpose

### 3.1. Mapping Data and Recipients

One subject can appear under multiple IDs: account ID, CRM customer ID, transaction ID, device ID, or partner-issued ID. To execute requests accurately, projects need to know relationships across IDs and matching quality.

A deletion inventory should record at least data category, processing purpose, storing system, owner, retention period, recipients, and request-handling mechanism.

Self-constructed example for a subscription service:

| Data Category | Recorded Purpose | Illustrative Storage | Decisions Needed |
| --- | --- | --- | --- |
| Display profile | Provide account features | Profile service, caches | Which fields to delete, when serving stops |
| Marketing list | Send content per managed choices | CRM, mail provider | Stop usage and handle recipient copies |
| Transactions | Execute and reconcile transactions | Business systems | Separate deletable parts from specific justified retention |
| Support tickets | Resolve support requests | Helpdesk, attachments | Assess free-text content and third-party info |
| Analytics events | Analyze service usage | Event store, data warehouse | Handle IDs, derived data, and prior exports |
| Documents and exports | Deliver documents or reports | Object storage, staging | Delete versions, previews, and stop distribution |
| Deletion request records | Track execution and explain outcomes | Request management system | Retain only necessary metadata under separate retention |

This table does not assert any category is always permitted to be kept. Every retention decision needs an approved basis for its exact purpose and context.

### 3.2. Non-Account Data and Multi-Subject Documents

Someone may contact support before registering, use a service as a guest, or appear in data provided by someone else. Workflows need ways to locate and match such cases using available details.

For support tickets holding information on both the requester and others, decide at the field, text-segment, or copy level. Deleting an entire document merely because one person's name appears can destroy out-of-scope data.

A tenant administrator also lacks automatic authority to request deletion on every subject's behalf across all purposes. Separate organizational resource administration from representing individuals under applicable procedures.

### 3.3. Identifying All In-Scope Copies

Beyond primary stores, inventory caches, search indices, replicas, queues, dead-letter queues, analytics stores, exports, logs, snapshots, backups, and vendors.

For data downloaded onto recipient devices, document control mechanisms and limits clearly. Never report "all copies deleted" merely because a download link was revoked.

## 4. Request Intake and Verification

### 4.1. Request Channels Must Be Clear and Usable

Projects must define intake channels: in-account settings, web forms, email, or support workflows. Users need to know how to submit requests, what info to supply, how to track status, and service consequences.

If account deletion deletes content or halts active tasks, explain impacts prior to final confirmation. Never force users through retention offers or steps unrelated to verifying and deciding the request.

Confirmation flows must distinguish "request received" from "deletion completed." A tracking code must never become a bearer token allowing holders to view detailed subject records.

### 4.2. Verification Proportional to Risk

Forged requests can destroy another person's data. Conversely, demanding excessive documents during intake creates extra sensitive data to protect.

Leverage authenticated sessions, step-up verification, or existing attributes for checks. When account access is lost, provide an approved fallback workflow; never force users to create a new account by default.

EDPB notes under GDPR guidance that when reasonable doubts exist regarding identity, organizations may request additional information to confirm it. See [EDPB — How to handle data subject rights request](https://www.edpb.europa.eu/sme/be-compliant/respect-individuals-rights_en#how-to-handle-data-subject-rights-request).

Technical specifications must state:

- Which signals trigger additional verification.
- Which proof types are accepted and who reviews them.
- Transit channels, access controls, and retention limits for proof.
- How representatives are verified when applicable.
- How insufficient information is handled without leaking unauthorized data.

Never write ID copies or verification answers into application logs. If proof must be kept, give it dedicated storage and policy.

### 4.3. Preventing Abuse While Preserving Intake Access

Rate limits can protect forms yet need legitimate recourse for falsely blocked users. Public responses must not reveal whether an email has an account or previously requested deletion.

Email-link requests need appropriate tokens, expiration, and replay defenses. If a link triggers irreversible actions, prevent automated email security scanners prefetching links from fulfilling the confirmation step.

## 5. Deletion Decisions per Data Category

### 5.1. One Request Can Yield Multiple Outcomes

Policy owners must decide separately per data slice:

| Outcome | Meaning | Info to Record |
| --- | --- | --- |
| To be deleted | Scope eligible for execution | Targets, method, timelines, and owner |
| Needs more info | Insufficient basis to verify subject or scope | Missing details, contact path, and handler |
| Partial retention | Approved basis exists for specific portion | Minimum scope, permitted purpose, release/review date |
| Pending copy disposal | Live systems done while deferred targets await | Remaining locations, restrictions, deadlines, required evidence |
| Partially denied | Decision per applicable workflow | Rationale, appeal/review channel per defined responsibilities |

Never use "might need for analytics later" as an engineering excuse to keep everything. Implementers need structured decisions rather than inferring retention bases from table existence.

### 5.2. Retained Data Must Be Strictly Purpose-Restricted

Suppose project policy confirms part of transaction records must remain for specific reconciliation purposes. That does not permit continuing to use the same data for marketing or personalization.

Separate storage, restrict fields, limit readers, and block normal processing pipelines. Retention needs an end cutoff or review condition with an accountable owner.

Holds must bind to scope and decision version. Workers must re-check conditions before irreversible steps per design. If decisions shift after partial deletion, never promise deleted portions can be restored to satisfy a new hold.

### 5.3. Execution Decision Record Template

```text
requestId
subjectRef and verified resolution context
actorRef / representative details within necessary scope
dataCategory + processingPurpose
targetSystems
decision: DELETE / RETAIN_RESTRICTED / NEEDS_REVIEW
decisionReasonRef
policyVersion
receivedAt
executionEligibleAt
responseDueAt
executionDueAt
retentionReviewAt if applicable
```

This template illustrates required fields rather than mandating a rigid schema. References must be handled as subject-linkable data.

Specifically, request receipt time and execution-eligibility time are distinct markers. Delayed workers or prolonged verification must never reset the overall response clock.

## 6. Workflow States and Responsibilities

### 6.1. Separating Request Handling from Copy Disposal

```mermaid
flowchart TD
    A["Received"] --> B["Verify subject and scope"]
    B --> C["Decide per purpose"]
    C --> D["Execute deletable portions"]
    C --> E["Manage restricted retained portions"]
    D --> F["Verify per system and recipient"]
    F --> G["Track pending copies"]
    E --> H["Notify outcome per scope"]
    G --> H
    H --> I["Close or continue monitoring per policy"]
```

Sending a response does not mean all technical cleanup finished. Systems must separately display case status, per-category outcomes, and per-target execution status.

A case might have responded to the user, cleared operational stores, and still have backups awaiting retention expiry. Where contracts permit this, notices and records must accurately represent pending portions.

### 6.2. Role Allocation

- Intake teams track deadlines and communicate with subjects.
- Data owners confirm systems, purposes, and identity mappings.
- Policy owners or delegated roles decide conditions, exceptions, and retention scope.
- Orchestrator services and workers execute approved plans.
- Downstream system owners confirm results and resolve failures.
- Verification or audit roles inspect evidence per responsibility.

Staff handling requests via admin UIs need authorization, tenant isolation, and auditing. Viewing cases does not inherently grant permission to delete records or alter retention bases.

Overdue cases need owners and escalation paths. Never let them vanish in queues because one downstream system is not integrated yet.

## 7. Translating Decisions into Controllable Technical Tasks

### 7.1. Plans Must Link to the Inventory

For each deletable part, the coordinator identifies target systems and approved actions. Do not merely publish a "user deleted" event and assume every consumer complies.

Tasks bind to the request, resolved subject, tenant, object generation, data category, purpose, and policy. Payloads carry only routing and verification details—never copy whole personal profiles into queue messages.

Illustrative pseudocode:

```text
for each decisionPart in approvedPlan:
    if decisionPart.action == DELETE:
        createScopedTasks(decisionPart, knownTargetSystems)

    if decisionPart.action == RETAIN_RESTRICTED:
        applyApprovedRestrictions(decisionPart)
        scheduleRetentionReview(decisionPart)

trackEachTaskUntilItsRequiredEvidenceIsAvailable()
```

A timed-out task has no verification result. Coordinators distinguish unsent, accepted, running, processed, verified, and failed per each target's contract.

### 7.2. Blocking Usage During Execution

If a decision terminates a processing purpose, enforce it across read paths, background jobs, exports, and integrations. Pending cleanup is no excuse to keep using data outside decided scope.

For instance, marketing records awaiting deletion in a mail service must be excluded from new list-building jobs. Previously materialized lists also need appropriate verification or cancellation policies.

Conversely, restricted retained portions require access paths matching the retention decision. Do not apply an account-wide block across all purpose permissions if doing so breaks approved business scope.

### 7.3. Retries, Concurrency, and Re-Ingestion Prevention

Tasks must retry safely across network errors or worker crashes. A single request must never expand into another tenant; an old task must never delete a newer account reusing an email.

Handle sources capable of recreating data: stale queues, CRM re-syncs, periodic imports, replicas, or backups. A deletion ledger or equivalent can hold decisions for these flows to reconcile against.

Anti-reingestion records still require their own purpose, permissions, and retention. Never keep full user profiles in a table named "suppression" and call them deleted.

If retaining a reference for matching, assess linkability and reversibility. Hashing an email does not make that reference anonymous. Storing such references requires explicit approval under strictly limited purpose.

## 8. Copies, Derived Data, and Recovery

### 8.1. Handling Each Copy Type

| Target Type | What to Verify |
| --- | --- |
| Databases and replicas | Decided fields, rows, and relations handled; lagging replicas serve no out-of-policy data |
| Caches and search | Old content, snippets, and results stop serving; rebuilds do not reintroduce data |
| Files and objects | Versions, previews, thumbnails, staging, and export artifacts included in plan |
| Queues and dead-letter queues | Payloads obey retention; replays do not invalidate deletion decisions |
| Analytics stores | Related IDs and data handled per scope; pipelines do not pull back from old sources |
| Logs, traces, and audits | Minimized by design; in-scope data handled under defined policy |
| Backups and snapshots | Track retention, restore permissions, and reapplying deletion decisions before reopening |
| Derived data | Assess lingering subject linkability and safeguards for specific purposes |

Never treat all aggregates as outside personal data scope. Small cohorts or activity sequences may remain linkable. If retaining via anonymization, obtain formal decisions and evidence for that outcome.

Similarly, deleting training rows does not prove all influence vanished from a model. If models are in scope, assess and specify separate requirements instead of promising unsupported technical operations.

### 8.2. Backups Lacking Per-Record Deletion Need Explicit Handling

Projects must know whether backups support selective deletion. Where unsupported, plans specify lifetime, access limits, restore preconditions, and deletion reconciliation.

Copies awaiting retention expiry need explicit status and end dates. Backup existence must never justify keeping data in live serving stores contrary to decisions.

Procedures must cover test-restore copies, archives, and cross-region snapshots. Copying old backups elsewhere must not erase data scope or disposal deadlines.

### 8.3. Restores Must Preserve Privacy Decisions

Hypothetical scenario:

```text
Day 1: snapshot created containing subject P's data
Day 2: deletion request for P decided and executed
Day 3: Day 1 snapshot restored
```

Restored environments must remain isolated from live serving and routine processing until post-snapshot decisions are reconciled. Systems rebuilt from restored data must likewise obey those decisions.

If the deletion decision store itself rolls back to Day 1, Day 2's request disappears. Thus, the ledger or authoritative decision store needs durability, independent recovery, and freshness checks.

If decision-source freshness cannot be verified, do not open restored data to users assuming cleanup jobs will catch up later.

## 9. Vendors, Recipients, and Tracking Responsibilities

### 9.1. An Organization Can Hold Multiple Roles

Identify who determines processing purposes, who processes on instruction, and who bears independent responsibility under applicable contexts.

Contracts must specify request mechanisms, scope, reconciliation IDs, deadlines, evidence, and escalation paths. Never assume all recipients share identical APIs or deletion capabilities.

In integrations, sending deletion requests or notifying outcomes follows defined responsibilities. Choosing content and basis belongs to approved workflows, not worker guesswork.

### 9.2. Receipt Acknowledgment Differs from Execution Confirmation

A webhook returning HTTP 202 may merely confirm task receipt. Systems must know which response proves completion and which data, copies, or purposes it covers.

A tracking model might include:

```text
NOT_REQUESTED
    → REQUEST_SENT
    → ACCEPTED
    → EXECUTION_REPORTED
    → VERIFIED_TO_CONTRACT

Other branches:
    → RETRY_PENDING / NEEDS_REVIEW / OVERDUE
```

These states are illustrative design choices. Projects must map partner responses and agreed verification criteria accurately.

If a partner fails, the request remains incomplete. Track retries, alerts, owners, and how limits are disclosed while maintaining related processing restrictions per decision.

### 9.3. Send Only Information Necessary for Execution

Partner requests should use managed partner IDs or references sufficient to identify target data. Never send full personal profiles across multiple systems just to ask them to delete.

Protect transit channels, workload identities, and deletion API privileges. Partner responses or proofs may also contain sensitive info; keep raw payloads out of public logs or overly broad support tools.

## 10. Measurable Specification Example and Risk Matrix

### 10.1. Context and Illustrative Milestones

Suppose a subscription service has profiles, marketing CRM, helpdesk, analytics store, and mail provider. Part of transaction data is kept only with a separate basis decision.

The project selects these internal targets:

- Send request receipt confirmation within 24 hours of `receivedAt`.
- Assign handler and initial review within 3 days of `receivedAt`.
- Manage `responseDueAt` per applicable case policy; workers never modify this deadline.
- `t0` is when the deletion plan is eligible and durably persisted.
- Stop new processing for terminated purposes within `t0 + 60 seconds` across service-controlled channels.
- Clear operational stores within 24 hours of `t0`.
- Example backups have a last copy containing data created prior to `t0 + 24 hours`, kept at most 30 days and expired within the next 24 hours; total tracking bound is 32 days from `t0`.
- Dispatch tasks to partners within 24 hours of `t0`; contracted verification target is 7 days, escalating when overdue.
- Retain case audit for 90 days under approved metadata schema.

**These are illustrative assumptions, not universal legal deadlines.** `receivedAt`, `responseDueAt`, and `t0` must stay separate. Meeting engineering targets measured from `t0` does not prove compliance with response obligations measured from intake.

Backup bounds hold only if the entire copy chain meets assumptions; test-restore copies enter that lifecycle too. Retained-basis items and unverified partners require separate statuses.

### 10.2. Requirements Matrix

| ID | Risk | Required Behavior | Acceptance Evidence |
| --- | --- | --- | --- |
| DD-01 | Deleting wrong person or unauthorized action | Verify subject and representative; check scope authority | Forged requests, tenant swaps, or cross-subject refs create zero valid deletion tasks |
| DD-02 | Missing non-account data | Plan links inventory, purposes, IDs, and target systems | Test fixtures with CRM records, guest records, and support files located within approved scope |
| DD-03 | Over-retention or deleting needed records | Decide per data category; retained parts carry scope, read ACLs, and review dates | Only approved retained portions survive; never re-enter unauthorized marketing or analytics |
| DD-04 | Continued processing contrary to decision | Halt new processing for terminated purposes within 60 seconds of t0 | New marketing jobs and exports omit decided records; stale-state nodes never skip checks |
| DD-05 | Reporting complete before targets finish | Track and verify per target; clear operational stores within 24 hours | Simulate one target timeout; overall scope stays incomplete and retries per policy |
| DD-06 | Imports or replays resurrect profiles | Apply deletion decisions to legacy data matching object generation | Event replays and CRM syncs recreate zero old data; new accounts reusing email are untouched |
| DD-07 | Backups reopen handled data | Manage copies under 32-day cap and reconcile decisions before live restore | Restore pre-t0 snapshot in test env; target data never returns when opened |
| DD-08 | Losing track of vendor portions | Track partner tasks, response semantics, and contract deadlines | HTTP 202 stays at accepted; partners >7 days escalate, never marked verified |
| DD-09 | Evidence creates new copies | Logs and audits hold approved metadata only; verification proof has separate storage | Success and error paths write zero profile payloads or ID docs to telemetry |
| DD-10 | Deadlines stretched unchecked | Preserve `receivedAt`, `responseDueAt`, and decision history; deadline edits require policy basis | Retries, worker swaps, or added targets never reset clocks; approaching deadlines alert |
| DD-11 | Misleading outcome notices | Separate intake, operational clearance, retained parts, and pending items | Notices never claim all data vanished while backups or partners remain pending |
| DD-12 | Exceptions never re-evaluated | Assign owner, review date, and action when retention basis expires | Expiring test holds trigger review or next action; no indefinite keeps from stale flags |

Each requirement links to implementing components, owners, policies, and evidence. Codes above are illustrative, not certification of system compliance.

### 10.3. Acceptance Criteria for Partial Retention

```gherkin
Given request R has been verified
And policy permits deleting marketing profile of P
And part of transaction data has an approved restricted-retention decision
When R's plan executes
Then marketing profile is processed within approved scope
And retained data is accessed solely for the defined purpose
And R's outcome clearly states retained portions and review cutoff
And no notice claims all data of P was deleted
```

### 10.4. Acceptance Criteria for Incomplete Partner

```gherkin
Given internal operational stores are verified processed
And partner has only acknowledged task receipt
When system generates outcome report
Then partner portion remains pending
And carries an owner and contract follow-up deadline
And report never turns ACCEPTED into VERIFIED
```

These criteria guide project test authoring, not claims that deletion on a real service has occurred.

## 11. End-to-End Testing and Change Management

### 11.1. Scenarios to Cover

A test plan can use synthetic data with known relationships:

1. **Verification and authorization:** valid subject, valid representative, forged requests, cross-tenant, insufficient admin rights.
2. **Scope completeness:** non-account records, multiple IDs, nested fields, free text, multi-subject files.
3. **Mixed decisions:** deletable parts, retained parts, needs-more-info, decision changes.
4. **Technical failures:** timeouts, duplicate messages, worker crashes, offline targets, retries after unacknowledged success.
5. **Anti-resurrection:** old CRM imports, queue replays, search rebuilds, pre-request snapshots.
6. **Recipients:** accepted but unprocessed, partial confirmation, overdue, missing proof.
7. **Timing:** near deadlines, distinct clocks, multi-day jobs, policy config updates.
8. **Transparency:** notices, tracking UIs, and audit records match identical state.

Failing to find an email in one DB does not prove no related data remains. Checks rely on inventory, resolution links, and actual read paths.

Tests should also avoid keeping real data inside defect reports. Synthetic data and controlled references verify behavior without creating extra copies.

### 11.2. Evidence Explaining Outcomes

Store request IDs, schema/policy versions, timestamps, per-target outcomes, retention decisions, evidence references, and response history. Full source records need not be retained to prove disposal.

Distinguish machine execution receipts from contract-verified outcomes. For instance, a worker receipt while inventory shows an unhandled object version fails full completion criteria.

Retention for audits, identity proof, and anti-resurrection ledgers may differ because they serve distinct purposes. Each needs its own rationale, owner, and cleanup rules.

### 11.3. Workflows Must Track Architectural Changes

When adding SDKs, vendors, tables, note fields, or analytics pipelines, update the inventory and deletion handling before real data enters new paths.

A useful engineering gate requires every new personal data store to declare owner, linking IDs, purpose, retention, and deletion-workflow integration. Updating only a privacy notice provides no technical disposal mechanism.

When a missed system is discovered, scope impacted cases, re-evaluate statuses, execute missing parts, and amend notices per procedure. Never keep stale complete statuses merely because they were shown before.

## 12. Result Notifications and Common Specification Mistakes

### 12.1. Notices Must Match Executed Scope

Example notice for a synthetic case:

> Profile and marketing data within approved scope have been processed across operational systems. Part of transaction data is retained for the notified purpose and duration. Remaining backup copies are tracked under our disposal schedule; data from them will not re-enter active use prior to applying this request's decisions.

Real notices must give case-appropriate details, expected timelines or review triggers, unfulfilled portions, and contact channels. Omit internal security details or other people's data.

Response channels must still work after account closure. Define how requesters receive outcomes or check status securely without reopening closed accounts.

### 12.2. Statements Needing Clarification

| Vague Statement | Additions Needed |
| --- | --- |
| "Users can delete data" | Channels, verification, scope, decision conditions, accountable owners |
| "Closing account equals deleted" | Remaining data categories, purposes, per-system statuses |
| "Must log in to request" | Fallback path for users lacking or having lost account access |
| "Retained for business" | Minimum scope, approved basis, read permissions, review cutoff |
| "Sent request to partner" | Receipt meaning, completion proof, deadlines, escalation |
| "Deleted in 24 hours" | Start clock, targets, exceptions, backups, verification method |
| "Zero personal data remains" | Inventory, derived data, retained references, conclusion bounds |
| "Keep records as proof" | Needed metadata, evidence store, access controls, retention |

A complete data deletion specification links **subject request → verification → purpose-based decision → system and recipient scope → execution and anti-resurrection → evidence → accurate status notice**. This chain turns a privacy commitment into measurable, verifiable product behavior.
