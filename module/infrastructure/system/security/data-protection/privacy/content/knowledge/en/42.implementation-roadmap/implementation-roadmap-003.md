# From User Rights to Workflows

## 1. Lesson Objectives

Privacy is only meaningful when individuals can exercise their rights and the organization can handle requests consistently. A web page stating "you can request access to or deletion of your data" does not prove the organization can actually do so. When a request arrives, the intake team must know how to verify the requester, where to find the data, who approves, which systems must act, which vendors need coordination, what exceptions apply, and what evidence proves the request is complete.

**A data rights workflow** turns a published right into an operational process with inputs, accountable owners, statuses, deadlines, decisions, system actions, and responses to the individual. It bridges privacy policies, data inventory/ROPA, system architecture, operations teams, vendors, and support.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this lesson connects exercising data subject rights with privacy protection across the lifecycle: specifying purposes and data, minimizing collection, transparency, sharing controls, retention, deletion, and privacy impact assessment. Rights must be designed into products and processes from the start under **Privacy by Design**.

After this lesson, learners will be able to turn rights into workflows with owners and completion criteria; classify requests; appropriately verify requesters and authorized representatives; use ROPA/data inventory for routing; manage deadlines and exceptions; coordinate with vendors; produce auditable evidence; and measure effectiveness for improvement.

## 2. From Rights Promises to Execution Capability

A data right is presented to individuals in plain language, yet fulfilling it requires the organization to connect multiple components:

- **Interfaces and intake channels:** web, mobile app, email, call center, postal mail, or authorized representative.
- **Identity and authority:** confirming the right individual, representative, scope of authorization, and cases needing additional protection.
- **Request classification:** does the individual want to know, receive a copy, rectify, delete, restrict, object, withdraw a choice, or exercise another right?
- **Data map:** which systems store the data, what copies exist, and which recipients are processing it?
- **Decision rules:** conditions for fulfillment, exceptions, limits, and authorized approvers.
- **Actual actions:** retrieve, rectify, delete, lock processing, stop sharing, update, or send instructions to relevant parties.
- **Response and evidence:** notify results, scope handled, parts that cannot be fulfilled, and review/complaint mechanisms.

If one link is missing, the individual may receive an incomplete response. For example, the primary system confirms account deletion, while copies remain in the data warehouse or with an email provider. A good workflow must identify those copies and describe how they are handled.

### 2.1. Common Rights and the Work Behind Them

| Request category | Individual's intent | Operational work that may be required |
|---|---|---|
| Access/information | Know what data is processed, why, and with whom it is shared | Locate sources, scope, purposes, recipients, and relevant records |
| Receive a copy | Obtain relevant data in a suitable format | Aggregate across sources, standardize, exclude third-party data, and deliver securely |
| Rectification | Correct inaccurate/incomplete data | Verify fields, update the authoritative source, and sync copies/partners |
| Erasure | Delete data within the scope of the right | Assess conditions/exceptions, act across stores, copies, and backups per policy |
| Restriction of processing | Limit use of data where applicable | Apply status across APIs, search, jobs, exports, and vendors |
| Objection | Object to specific processing activities | Identify purposes, exception criteria, and stop when required |
| Withdraw a choice | Stop processing based on a withdrawn choice | Update source, SDKs, queues, pipelines, and recipients |
| Data portability or other rights | Receive/transfer data or exercise other rights | Determine scope, format, feasibility, and corresponding conditions |

The catalog of rights, terminology, conditions, exceptions, and deadlines **is not identical across all jurisdictions or organizations**. Workflows must be configurable by applicable regulations, roles, sectors, and policies; do not treat one table of deadlines or template responses as a universal legal rule.

## 3. Designing the Overall Workflow

~~~mermaid
flowchart TD
    A[Receive request via published channel] --> B[Generate request ID and record timestamp]
    B --> C[Classify right and scope]
    C --> D[Verify identity/authority appropriately]
    D --> E{Eligible for processing?}
    E -- Not yet --> F[Request more info securely or review]
    F --> D
    E -- Yes --> G[Look up ROPA, inventory, and lineage]
    G --> H[Route to owners, systems, and vendors]
    H --> I[Assess conditions, exceptions, and deadlines]
    I --> J[Approve per authority]
    J --> K[Execute actions on systems]
    K --> L[Reconcile results and copies]
    L --> M[Respond to individual via secure channel]
    M --> N[Close case and store minimal evidence]
    N --> O[Measure and improve]
~~~

The workflow must allow **splitting a request into multiple parts**. An access request may be fulfilled completely; a deletion request may be fulfilled for data without a retention basis while certain records must be kept under identified conditions. Do not force the entire request into a "done" state while parts remain in progress.

### 3.1. Recommended Statuses

| Status | Meaning |
| --- | --- |
| RECEIVED | Received, assigned a request ID |
| TRIAGED | Right/scope classified, assigned owner and deadline rule |
| IDENTITY_PENDING | Identity or authority verification needed |
| IN_PROGRESS | Locating data or executing actions |
| THIRD_PARTY_PENDING | Waiting for processor/recipient response |
| EXCEPTION_REVIEW | Exception or conflict requires a decision |
| PARTIALLY_COMPLETED | One part is finished; other parts remain open or restricted |
| RESPONDED | Appropriate response sent |
| CLOSED | Reconciled, completed, with no open tasks remaining |
| REOPENED | New information or complaint requires re-handling |

A request may have subtasks across multiple data stores and recipients. The overall status must not hide a subtask that is overdue or lacks evidence.

## 4. Step 1 — Intake and Request Logging

Depending on the model, an organization may receive requests via a privacy portal, app, published email, call center, mail, or representative. Channels must be easy to find, clearly guided, and not force individuals to provide more data than necessary to exercise their rights.

If received through an informal channel, staff must know how to route it into the workflow without letting sensitive contents spread across multiple inboxes.

### 4.1. Minimal Metadata

| Field | Purpose |
| --- | --- |
| request_id | Random identifier for tracking |
| received_at | Timestamp of receipt with timezone |
| channel | Channel used to submit the request |
| request_type | Category of right requested |
| subject_reference | Subject reference in the appropriate system |
| scope_description | Scope of data/services requested |
| requester_relationship | Data subject, representative, or relationship needing verification |
| jurisdiction/policy_ref | Rule determining conditions and deadlines |
| assigned_owner | Accountable point of contact |
| status | Workflow status |

There is no need to store full copies of every identity document or entire email threads if only the verification result and an evidence reference are needed. Case contents must have access controls and a separate retention period.

### 4.2. Do Not Turn Requests into Hard-to-Use Forms

Forms can help gather necessary details, but should not force individuals to know legal terms or internal system names. Use plain language such as "What data would you like to know we are processing?" or "What information would you like to correct?". Staff/workflows handle classification.

Do not reject a request solely because the individual used the wrong legal name for a right if their intent is clear. The workflow should allow reclassification with a recorded reason.

## 5. Step 2 — Verify Identity and Authority

Verification ensures data is provided, corrected, or deleted for the right person. Yet **excessive verification also creates risk**, because the organization may collect copies of IDs or unnecessary sensitive data.

Practical principles:

- Use existing reliable authentication methods when appropriate, such as an authenticated account session.
- Calibrate verification level to data type, action, and consequence of misdirected action.
- Request additional information only when truly necessary.
- Clearly state the reason, submission method, and how supplemental information is protected.
- Never ask for passwords, OTPs, or secrets; staff must never request them.
- Store verification outcomes/methods at the necessary level rather than copying excessive identity documents.

### 5.1. Representatives and Guardians

For requests submitted via a representative, verify both **the submitter's identity and their authority to act** per applicable law/policy. For children's data, consider age, the child's rights, best interests, type of information, and relevant regulations. Do not assume that merely knowing a parent/guardian relationship grants access to all private content of a child.

If there is a dispute, risk of harm, or unclear authority, escalate to specialized review rather than disclosing immediately.

### 5.2. When Verification Is Insufficient

`IDENTITY_PENDING` does not mean rejection. The workflow should record missing information, send secure instructions, track elapsed time, and continue per applicable rules. If requirements expire or a partial refusal applies, an authorized person must decide and explain appropriately.

## 6. Step 3 — Classify Rights and Define Scope

A single request may involve multiple rights. For example, "tell me what data you have, fix my date of birth, and delete my advertising profile" should be split into access, rectification, and deletion/cessation of a specific purpose. Each part may have different conditions, owners, and outcomes.

Clarify:

- All data or only a specific service/account?
- Data provided by the individual, observed, inferred, or supplied by third parties?
- Are reports, metadata, logs, files, copies, shared data, or AI outputs in scope?
- Is third-party data mixed into the same document or conversation?
- Do statutory exclusions or limitations apply?

Do not over-respond and disclose someone else's data. For instance, support emails containing third-party details must be reviewed and appropriately redacted.

An individual may ask to stop advertising while keeping their service account. Withdrawing one choice does not automatically mean deleting all data supported by other processing grounds. Workflows should link purpose IDs to stop only the relevant activity.

## 7. Step 4 — Use ROPA and Data Inventory for Routing

Without knowing where data resides, organizations easily act only on the primary system and miss copies.

Each processing activity in ROPA should link to:

- Data subject groups and data fields.
- Collection sources, APIs, services, databases, and storage locations.
- Search indexes, caches, warehouses, analytics, logs, and backups.
- Recipients, processors, sub-processors, and partners.
- Data owner, system owner, privacy owner, and points of contact.
- Retention policies, deletion methods, and exceptions.
- Data lineage and existing rights workflows.

### 7.1. Example Routing Matrix

| Storage/recipient | Data that may exist | Owner/task |
| --- | --- | --- |
| Customer database | Account profile and contact details | Account platform |
| Support tickets | Request content and attachments | Support system owner |
| Search index | Copies serving search | Search platform |
| Analytics warehouse | Events and analytical fields | Data platform |
| Logs/APM | Request metadata, possibly payloads | SRE/observability |
| Email service | Recipient addresses and delivery status | Messaging owner/vendor |
| Cloud storage | Uploaded files and exports | Storage owner |
| Vendors | Data processed on behalf or received for own purposes | Vendor owner |

This is an example only. Pull actual systems from current inventory/ROPA and lineage. Unverified sources must generate an `UNKNOWN/NOT_VERIFIED` task rather than assuming the source does not exist.

### 7.2. Routing Automation

A workflow engine can create tasks for owners by data type or processing activity. However, decisions regarding rights, bases, conflicts, exceptions, or refusals require an authorized human when policy requires. Automation prevents missed steps; it does not replace expert judgment.

## 8. Step 5 — Determine Deadlines and Track SLAs

Deadlines for data rights depend on law, role, request type, supplemental information, and circumstances. Do not apply one common number across every case.

A deadline rule should specify:

- Applicable regulation/policy and version.
- Start trigger and timezone.
- How business days/calendar days are counted, if applicable.
- Cases of extension, suspension ("clock stop"), or requests for additional information.
- When the individual must be notified of changes.
- Who is authorized to approve extensions or refusals.

Illustrative metadata sample:

~~~yaml
deadline_rule_id: DSR-RULE-EXAMPLE-03
policy_reference: PRIVACY-POLICY-EXAMPLE-04
trigger_event: valid_request_received
calculation_method: governed-by-applicable-rule
business_calendar: approved-calendar-ref
extension_allowed: requires-authorized-review
notice_required_for_change: true
~~~

This is an illustrative schema and does not prescribe specific legal deadlines.

A request spanning multiple owners can stall at a vendor or legacy system. Track an overall statutory/policy deadline, internal task due dates, pre-deadline escalation thresholds, and an audit trail for due-date changes. Do not let waiting on a vendor silently breach the overall deadline.

## 9. Step 6 — Decide Exceptions, Restrictions, and Refusals

Not every request can be fulfilled as submitted. It may be necessary to protect others' rights, retain data under an obligation, or apply a prescribed exception. Exceptions must be justified and must not be used arbitrarily to bypass the workflow.

### 9.1. Exception Record

| Field | Content |
| --- | --- |
| exception_id | Exception identifier |
| request_id | Related request |
| requested_action | Action requested by the individual |
| scope_limited | Portion of data/action restricted |
| policy_or_legal_reference | Rule/condition serving as basis |
| reasoning_summary | Rationale and basis |
| approver_role | Authorized role |
| reviewed_at | Review timestamp |
| reassessment_trigger | Date or event for re-evaluation |
| notice_plan | Response content for the individual |

### 9.2. Example Partial Deletion Request

An individual requests deletion of all data:

- Marketing data with no remaining purpose or valid retention basis: move to deletion.
- Certain transaction records required to be kept under verified conditions: restrict use and apply a retention period.
- Tickets containing third-party data: evaluate separation/redaction instead of blind disclosure or deletion.
- Periodic backups still existing: control restores, access, and end-of-lifecycle timing.

The result may be `PARTIALLY_COMPLETED` until remaining tasks are handled. The response should explain what was deleted, what is retained/restricted, and the reason at an appropriate level.

### 9.3. Partial Refusal

If a portion cannot be fulfilled, record the basis, evidence, authorized decision-maker, affected portion, and how the individual can request a review or lodge a complaint per applicable policy. Avoid a generic "cannot process" reply for all cases.

## 10. Step 7 — Execute Actions on Systems

Each task must clearly identify the target, operation, scope, owner, before/after state, and evidence.

### 10.1. Access and Providing a Copy

- Gather data from in-scope sources.
- Filter by subject and purpose; check for third-party data.
- Standardize into a readable format, explaining codes/fields when needed.
- Inspect files, strip unnecessary metadata and unrelated content.
- Deliver via a secure channel and verify the right recipient.

### 10.2. Rectification

- Verify fields to correct and the authoritative source.
- Update the primary system; avoid editing one copy manually out of sync.
- Check secondary systems, indexes, caches, and recipients needing update notices.
- Keep an appropriate change history without unnecessarily exposing old data.
- Verify post-update via authorized tests.

### 10.3. Deletion

Deletion workflows must consider databases, search indexes, caches, event stores, warehouses, file storage, queues, vendors, exports, and backups following lineage.

**Do not use HTTP 200 or a UI "deleted" message as proof that all data has been deleted.** Each location needs an appropriate method and outcome. Where backups or retention obligations have exceptions, record conditions, access restrictions, retention, and post-restore handling.

### 10.4. Restriction or Objection

Restriction actions must reach pipelines using the data: APIs, recommendations, profiling, campaigns, exports, background jobs, and vendors. A status field in the UI is insufficient if jobs continue processing.

### 10.5. Withdrawing a Choice

When a choice is withdrawn, update the authoritative state at the source and check all consumers. Offline queues, retries, SDKs, and vendors must not continue the stopped purpose outside permitted scope. Previously collected data is managed per applicable bases and policies; do not automatically delete everything if another valid purpose exists.

## 11. Step 8 — Coordinate Vendors and Recipients

Requests may involve processors, sub-processors, or independent recipients. The ability to locate and act on data depends on contracts, roles, and each party's capabilities.

Coordination process:

1. Identify recipients from ROPA, vendor inventory, and lineage.
2. Create a task with request ID, minimal reference, right type, and required coordination action.
3. Send via verified contact point and secure channel.
4. Track acknowledgment, status, and internal due dates.
5. Evaluate responses/evidence; do not accept generic confirmations when deeper verification is needed.
6. Reconcile data returned, corrected, restricted, or deleted.
7. Close task and store evidence reference in the main workflow.

If a party processes on instructions, assistance duties for rights must be specified in the agreement. If a recipient determines its own purposes, evaluate roles and responsibilities for that activity. Unresponsive vendors require escalation, risk assessment, and legal/contractual remedies; do not close a request merely because an email was sent.

## 12. Step 9 — Respond to the Individual and Close the Request

A good response typically includes:

- Request ID or reference for follow-up communication.
- Type of right processed and scope.
- Actions taken and outcomes.
- Any part that could not be fulfilled or was restricted, with an appropriate explanation.
- Status of parts still in progress if phased responses are needed.
- How to contact, request review, or lodge a complaint under applicable regulations.
- How to retrieve results securely if a data copy is provided.

Do not include sensitive technical details, other people's data, or details that could expose security controls in the response.

Before closing, verify subtasks, vendor statuses, exceptions/approvals, response to the right person and channel, appropriate retention/access on evidence, and that no open tasks are hidden beneath an overall status.

## 13. Workflow Example: LearnBridge Account Deletion Request

This is an illustrative scenario to demonstrate routing, not a legal conclusion for a specific country.

| Task | Owner | Action | Evidence |
| --- | --- | --- | --- |
| Verify requester | Identity/support | Verify via appropriate account/channel | Verification result ref |
| Determine scope | Privacy operations | Separate account, learning, marketing, and support | ROPA/inventory refs |
| Marketing | Marketing platform | Stop purpose and handle per decision | Deletion result |
| Learning profile | Learning platform | Delete or apply approved exception | Job result/reconciliation |
| Support tickets | Support platform | Check third-party data and retention conditions | Ticket action ref |
| Search/warehouse | Data platform | Delete/update index and copies | Verification ref |
| Email provider | Vendor owner | Send task per role/agreement | Vendor response ref |
| Backup | Infrastructure | Apply retention, control restore | Backup policy/test ref |
| Response | Privacy operations | Send results/limitations | Response record ref |

Illustrative timeline:

| Illustrative milestone | Event | Status |
| --- | --- | --- |
| 12/01 09:00 | Request received via account portal | RECEIVED |
| 12/01 09:04 | Verification completed | TRIAGED |
| 12/01 09:20 | Inventory identifies relevant systems | IN_PROGRESS |
| 12/01 11:10 | Marketing and support tasks completed | PARTIALLY_COMPLETED |
| 12/02 10:00 | Data platform verifies index/warehouse | IN_PROGRESS |
| 12/02 15:00 | Vendor confirms receipt | THIRD_PARTY_PENDING |
| Later | Reconciliation, exception/backup decisions, and response | Depends on outcome |

Milestones illustrate logging only. **Actual deadlines must come from the deadline rule defined for the request**, not inferred from the table.

## 14. Workflow Data and Audit Trail

### 14.1. Sample Case Record

~~~yaml
request_id: DSR-EXAMPLE-00042
request_type:
  - erasure
subject_ref: subject-token-42
received_at: "2026-12-01T02:00:00Z"
channel: authenticated-portal
verification:
  status: verified
  method_ref: identity-check-policy-02
deadline_rule_ref: DSR-RULE-EXAMPLE-03
tasks:
  - system_ref: learning-platform
    owner_role: learning-data-owner
    status: completed
  - system_ref: analytics-warehouse
    owner_role: data-platform-owner
    status: in-progress
  - system_ref: email-provider
    owner_role: vendor-manager
    status: pending
decision:
  status: partial
  approval_ref: PRIV-DECISION-EXAMPLE-09
response:
  status: pending
closed_at: null
~~~

This is synthetic data. The sample represents a multi-task request. Do not store passwords, OTPs, or tokens in the case record.

### 14.2. What Should the Audit Trail Keep?

The audit trail can record request ID, operation type, actor/role, timestamp, system and task, outcome as status/outcome code, evidence/decision reference, deadline milestone, and reason for status changes.

Record only what is needed to prove the activity. Do not store copies of personal data, identity documents, tokens, or entire correspondence threads in audit logs by default. Sensitive evidence, if truly needed, should sit in a separate repository with dedicated permissions and retention.

## 15. Automating While Preserving Accountability

A workflow engine, ticketing system, or API orchestration can:

- Create tasks by system and processing activity from inventory.
- Send reminders, escalations, and alerts for stalled tasks.
- Check completion status and missing evidence.
- Call controlled deletion/rectification APIs.
- Log workflow events and aggregate KPIs.

Decisions requiring human review include representative verification or suspected spoofing; conflicts with others' rights; exceptions/partial refusals; high risk, sensitive data, or children's data; conflicts between law/contract/retention; and concluding a source has no data when evidence is insufficient.

### 15.1. Safety Rules for Rights-Execution APIs

A deletion API should not simply accept a client-supplied subject ID and delete everything. It must:

1. Authenticate the principal and execution permissions.
2. Obtain the subject reference from a trusted context.
3. Verify request ID, right type, and approved decision.
4. Determine system/field scope, policies, and exceptions.
5. Perform idempotent or safely retryable operations.
6. Return status and evidence reference without returning unnecessary sensitive payloads.
7. Reconcile downstream systems and copies.

Re-running a job must not cause unexpected side effects or bypass approved exceptions. APIs must handle intermediate states and partial failures.

## 16. Measuring Workflow Effectiveness

| Metric | Interpretation | Caveats to record |
| --- | --- | --- |
| Request volume by right | Volume by right and channel | Higher volume may reflect better accessibility. |
| Time to triage | Time from receipt to classification/owner | Depends on complexity and intake quality. |
| On-time response rate | Rate of responses within deadline rule | Must align on extensions/pauses and market rules. |
| First-pass completion | Completed without reopening due to missed sources | Must not incentivize premature closure to boost rate. |
| Partial fulfillment rate | Rate of partial fulfillments | Analyze root causes; do not treat every partial case as a failure. |
| Vendor task completion | External tasks with confirmation matching conditions/timelines | A sent email is not proof the vendor executed it. |
| Reopen/complaint rate | Reopened requests or complaints | Reflects unclear responses or incomplete execution. |
| Evidence completeness | Tasks with evidence meeting criteria | Volume of documents does not equal good evidence. |
| Search coverage | Sources in inventory with a rights execution path | Disclose uninventoried sources. |

### 16.1. Interpreting KPIs Properly

In one period, an organization receives 100 requests: 70 closed, 20 waiting on vendors, 10 pending verification. A 70% closure rate does not by itself prove good or bad performance. You must check whether vendor tasks were escalated; whether verification requests included reasonable guidance; whether the 70 closed requests have proper evidence and responses; and whether any were reopened due to missed backups or indexes.

KPIs must drive **accurate and fair completion**, not encourage refusals or premature closures.

## 17. Common Operational Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Acting only on primary DB | Misses indexes, logs, vendors, and backups | Route from inventory/lineage |
| Demanding excessive ID documents | Collects extra sensitive data and obstructs rights | Risk-based verification; use authenticated sessions when suitable |
| Using one deadline for all requests | Violates right/market rules | Deadline rules with source, version, and owner |
| Collapsing all requests into one status | Hides completed parts and stalled tasks | Split tasks by right, system, and recipient |
| Emailing vendor without tracking | Unknown if the request was executed | Owner, due date, escalation, and evidence |
| Deleting everything immediately | May violate retention obligations or others' rights | Exception review by authorized role |
| Keeping everything indefinitely | Increases risk and violates minimization | Retention policy and exception review |
| Logging full PII in audit logs | Creates a new sensitive data store | Minimal metadata and evidence references |
| Trusting only UI status | Backend/jobs/vendors may still process | Verify runtime at consumers and recipients |
| No reopen/complaint path | Cannot correct wrong outcomes | Reopen state and escalation |

## 18. Case Exercises

### Scenario A — Delete Account While Transaction Records Must Be Kept

A user requests deletion of their account and all information. The responsible department states certain transaction records must be retained under applicable conditions.

**Hint:** Separate data by purpose/source; verify retention conditions with an authorized person; delete or stop purposes no longer needed; restrict use and access for the retained portion; set reassessment conditions; respond explaining what was handled and what was restricted.

### Scenario B — Representative Requests a Child's Records

Someone claiming to be a parent requests all learning information and private notes of a child.

**Hint:** Do not send immediately to the email they provided. Verify identity and authority, weigh the child's rights/interests, check for third-party data, and limit content. Escalate to specialized review if there is a dispute or risk of harm.

### Scenario C — Account Deleted Yet Analytics Still Receives Events

The workflow marks `CLOSED`, yet the SDK continues sending events with a subject reference.

**Hint:** Cannot be considered complete. Check client, queues, backend, event bus, vendors, and caches; verify cessation of processing for the related purpose and reconcile data already sent.

### Scenario D — Unresponsive Vendor

An email provider has not answered a deletion task after multiple reminders.

**Hint:** Do not close just because emails were sent. Escalate via owner/contract, review obligations and capabilities, assess risk, reflect incomplete status, and notify appropriately.

### Scenario E — Access Request Contains Third-Party Data

A user requests copies of support emails that include information about another customer.

**Hint:** Review right scope and third-party data; redact/exclude content needing protection per applicable rules or explain restrictions. Retain evidence of the reviewed version.

### Scenario F — Deadline Passed While Subtask Remains Open

The dashboard shows an on-time response, yet the search index task is unfinished.

**Hint:** Do not use the response status to mask unfinished execution. Track response milestones and action milestones separately, verify transparency of the response, escalate, and track outcomes. KPIs must reflect both response and action.

## 19. Data Rights Workflow Implementation Roadmap

| Phase | Work | Required deliverables |
| --- | --- | --- |
| 1. Baseline | Inventory rights, contacts, channels; map laws/policies per activity | Rights matrix, owners, deadline rules, and gap list |
| 2. Data mapping | Connect ROPA, catalog, lineage, vendors, and retention | List of sources, copies, recipients, and routing paths |
| 3. Minimum viable workflow | Intake, request ID, triage, verification, owners, status, and escalation | Unified audited process |
| 4. System integration | Integrate delete/rectify APIs, search, warehouse, vendors, and backups | Actions and reconciliation |
| 5. Security/privacy controls | Access permissions, evidence, representatives, exceptions | Control and approval rules |
| 6. Metrics and assurance | Dashboards, testing, drills, sample audits | Defined metrics and evidence |
| 7. Continuous improvement | Review changes, complaints, incidents, and findings | Workflow updated to product/regulations |

### 19.1. Start Small Enough

You may select one product and one common request type to pilot. The scope must still include exception handling, vendors, and secondary data sources; do not pick an easy case and claim organization-wide capability.

After the pilot, measure overdue tasks, unlocated sources, and manual steps; test third-party data and representative cases; verify outcomes in systems/copies; gather feedback; and refine schemas, owners, deadline rules, and escalations before scaling.

## 20. Workflow Acceptance Matrix

| ID | Criterion | Expected evidence |
| --- | --- | --- |
| DSR-AC-01 | Requests via published channels are logged and assigned an ID | Minimized intake log, multi-channel test |
| DSR-AC-02 | Proper right classification and deadline rule applied | Triage record, rule reference |
| DSR-AC-03 | Risk-based identity/authority verification | Verification outcome, representative test |
| DSR-AC-04 | Routed to systems/recipients in the data map | ROPA/inventory mapping, task coverage |
| DSR-AC-05 | Exceptions reviewed by proper authority | Decision record, policy/legal reference |
| DSR-AC-06 | Deletion/rectification/restriction verified across relevant sources | Result, reconciliation, evidence ref |
| DSR-AC-07 | Vendor tasks have owner, due date, escalation, and outcome | Vendor request/response, verification |
| DSR-AC-08 | Response sent to right person, channel, and scope | Response record, channel verification |
| DSR-AC-09 | Audit trail is minimal and protected | Access review, retention, log sample |
| DSR-AC-10 | Unfinished tasks are not masked by overall status | Workflow state test, dashboard reconciliation |
| DSR-AC-11 | Reopen/complaint and review mechanism exists | Reopen test, escalation record |
| DSR-AC-12 | Metrics have definitions, scope, denominators, and sources | KPI specification, sample report |

## 21. Operational Checklist

**Upon Receiving a Request**

- [ ] Intake channel and instructions are easy to find and user-appropriate.
- [ ] Request ID, receipt timestamp, right type, and owner assigned.
- [ ] Verification conducted at necessary level via secure channel.
- [ ] Representatives, children, or special-review cases considered.
- [ ] Multiple rights/scopes split within the same request.
- [ ] Deadline rule includes source, version, start trigger, and modifier authority.

**During Processing**

- [ ] Consult ROPA, inventory, lineage, vendors, and copies.
- [ ] Task owner, due date, status, and escalation defined.
- [ ] Exceptions/refusals have basis and authorized approver.
- [ ] Deletion/rectification/restriction checked across systems, queues, indexes, logs, and recipients as appropriate.
- [ ] Backups and retained data have retention, restore, and access controls.
- [ ] Evidence is data-minimized and stored in an appropriate repository.

**Before Closing**

- [ ] Subtasks reconciled; unfinished parts are not hidden.
- [ ] Response explains outcomes and limitations appropriately.
- [ ] Correct recipient and secure channel confirmed.
- [ ] Review/complaint or reopen path available.
- [ ] Audit trail and retention applied.
- [ ] KPIs/findings reflect execution quality and timeliness.

## 22. Self-Check Questions

1. Why is publishing rights on a website insufficient proof of capability to fulfill them?
2. Why should identity verification follow risk and data minimization principles?
3. Why might a single request require multiple tasks and sub-statuses?
4. At which step do ROPA and data inventory assist the workflow?
5. Why not use one fixed deadline for every request type/market?
6. How should partial deletion and retention under valid conditions be represented?
7. Why is emailing a vendor to delete data insufficient to close a task?
8. Why should audit trails not store raw ID documents or sensitive content by default?
9. What must be done if an SDK keeps sending events after a right has been executed?
10. Which KPI could incentivize bad workflow behavior if optimizing only for closed requests?

**Answer hints:** (1) Requires data sources, owners, permissions, systems, vendors, and execution mechanisms. (2) Excessive verification creates additional sensitive data and obstructs rights. (3) Multiple rights, systems, and recipients have differing conditions/actions. (4) Routing to storage locations, activities, owners, and recipients. (5) Regulations, roles, rights, start triggers, and exceptions differ. (6) `PARTIALLY_COMPLETED` or equivalent status, stating completed parts and retained/in-progress parts. (7) Sending a request does not prove the recipient acted or produced evidence. (8) Avoids creating a new PII/secrets store. (9) Check sources/queues/vendors, stop the terminated purpose, and reconcile sent data. (10) Closure rate or average time if it encourages premature closures, skipped tasks, or refusals.

## 23. Key Takeaways

**A workflow is how data rights become executable and verifiable actions.** Start with appropriate intake and verification, classify the request, use ROPA/data inventory to find the right sources, route to owners and vendors, decide exceptions under proper authority, execute across relevant stores, reconcile, and respond to the individual.

Under **Privacy by Design**, rights must be built into data and product design from the beginning: every purpose has an owner, every store has a rights-execution path, every recipient has coordination duties, every exception has a basis, and every status has evidence. Measurement looks not only at whether requests close quickly, but also at whether outcomes are complete, accurate, secure, and understandable to the individual.
