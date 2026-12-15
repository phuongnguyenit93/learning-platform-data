# Testing End-to-End Workflows

> **Chapter:** Request Intake and Handling  
> **Scope:** SECURITY_DATA_PROTECTION_PRIVACY — practicing privacy protection across the personal data lifecycle, from purpose specification and collection minimization, transparent notice, and data subject rights, to sharing, retention, deletion, and privacy impact assessments. This lesson focuses on **end-to-end (E2E) testing of personal-data rights intake and handling workflows**.

## Learning Objectives

After this lesson, learners can:

1. Explain why testing an “Export Data” or “Delete Account” button **is insufficient** to prove a rights workflow operates end-to-end.
2. Describe a request’s full lifecycle: **intake → verification → triage and condition review → data discovery → coordinated execution → outcome verification → response → minimal evidence retention**.
3. Design test data plus positive and negative scenarios across **access, rectification, erasure, restriction, objection, portability, consent withdrawal, and automated-decision inquiries**, depending on applicable law.
4. Test accurately across distributed architectures featuring **databases, replicas, caches, queues, retry/DLQs, data warehouses, search indexes, exports, backups, and data processors**.
5. Define invariants covering **authentication, authorization, cross-user/tenant isolation, idempotency, fault handling, deadline management, lingering data, and accountability**.
6. Author test cases specifying **inputs, triggers, expected states, and verification proof**, distinguishing technical test passes from legal compliance rulings.

## 1. Opening Scenario: UI Reports Success While Data Lingers Elsewhere

A learner requests erasing data tied to their account on a training platform. The UI returns **“Successfully processed.”** Engineering checks and sees the main row deleted from the accounts table.

However:

- Caches still hold part of the profile and keep serving stale records.
- A consumer processes a stale queue event and recreates progress rows.
- The data warehouse retains history still linkable to the account.
- An earlier CSV export sits inside a shared folder.
- The notification vendor never received the update or deletion instruction.
- A backup restore could reintroduce data and replay old pipelines.

Conversely, not **all data** must vanish immediately: certain records may require retention or valid exceptions under applicable law. Thus, testing aims **not to “wipe every byte at all costs,”** but to verify the whole workflow executes **under proper conditions, within exact scope, across implicated systems, and backed by proof**.

The flaw in the example: the system tested one primary-database operation and **equated single-step success with fulfilling the entire right**.

## 2. What Does End-to-End Testing Mean in Rights Handling?

**End-to-end testing** exercises a request from **user initiation** through **live execution, verification, and response** across every relevant component. It validates not just individual APIs, but coordination across people, policies, services, data stores, and recipients.

### 2.1. Distinguishing Testing Layers

| Test Level | Question | Example |
| --- | --- | --- |
| **Unit test** | Does one function compute or validate rules properly? | Function checking allowed request state transitions |
| **Integration test** | Do two or more components communicate accurately? | Rights service dispatches to progress service and receives ACK |
| **Contract test** | Do APIs and events honor agreed schemas/semantics? | Completion event holds request ID, status, version, no excess PII |
| **End-to-end test** | Is the full request fulfilled and verified within scope? | Learner requests correction; authoritative source & synced stores update, reply sent |
| **Security/privacy test** | Any data leaks, broken auth, over-collection, or misexecution? | Cannot download another tenant’s file by swapping request ID |
| **Operational/chaos test** | Under errors, lag, retries, or restores, do rights stay enforced? | Vendor timeout never lets the system fake completion |
| **Legal/process review** | Do workflow and exceptions meet applicable rules? | Confirming eligibility, deadlines, retention exceptions, required notices |

Testing layers complement one another. E2E proves **systems behave according to configured policies**, yet **never proves** those policies satisfy every law. Conversely, sound legal memos never prove software executed them.

### 2.2. Where Are the “Ends”?

For rights requests, start and finish extend beyond app UIs:

- **Start:** web form, settings page, API, support email, or valid intake channel.
- **Middle:** sender verification, right triage, condition/exception review, system discovery, step execution, recipient coordination, fault tracking.
- **End:** verified outcomes within permitted scope, appropriate user reply, and minimal accountability retention grounded in valid basis.

Workflows conclude in varied states: **fulfilled**, **partially fulfilled with pending tasks**, **partially unfulfillable**, **reasoned refusal**, or **awaiting clarification**. Never hide all of these behind one boolean flag.

## 3. Determining Rights, Conditions, and Expectations Before Testing

You cannot write accurate E2E assertions without knowing **processing activities**, **specific rights**, and **applicable law**. Even the same “delete info” phrasing produces different expectations if records remain subject to valid retention duties.

### 3.1. Request Classification Table

| Possible Request Group | Technical Results to Test When Applicable | Scope Details to Verify |
| --- | --- | --- |
| **Information / access** | Locate exact person’s data, assemble reply, check third parties & delivery | In-scope data, format, redacted fields, exceptions, others’ rights |
| **Rectification** | Fix authoritative source, update/restrict derived copies, check legacy values | Editable fields, needed proof, historical records requiring retention |
| **Erasure** | Process across relevant systems, coordinate recipients, prevent resurrection | Right scope, conditions/exceptions, retention, accountable systems |
| **Restriction of processing** | Update access/usage policies, block restricted purposes in pipelines | Which activities halt vs. remain permitted under relevant terms |
| **Objection** | Identify objected activity and alter processing per ruling | Whether legal basis/conditions and objection right cover that activity |
| **Data portability** | Prepare scoped data in suitable format and secure transfer | Portability criteria, recipients, interoperability |
| **Consent withdrawal** | Update preference state and stop consent-based flows where applicable | Which activities truly rely on consent, legacy data impact, other bases |
| **Automated decisions** | Capture inputs, explanation/review request, alter output where in scope | Thresholds, conditions, exceptions, safeguards under governing law |

**Never assume every individual holds identical rights everywhere or every request must be granted.** This table scopes test plans; expected outcomes must be approved against policies vetted under applicable rules.

### 3.2. Processing Deadlines: Legal Parameters, Not Invented Constants

For E2E, systems should support:

- Determining **clock start triggers** by rule and right type.
- Logging verification or clarification prompts without assuming they always stop the clock.
- Tracking response deadlines, extensions, or exceptions **when permitted by law**, plus timely notices where needed.
- Early alerts to owners prior to deadlines.
- Distinguishing **response deadlines** from technical task completion targets if procedures separate them.

**Never hardcode a blanket legal SLA** like “all requests resolve in 24 hours” without confirming right, law, conditions, and math. Configure deadlines via vetted rule tables and test with **injected/fake clocks**.

### 3.3. Requests That Don’t Name Formal Rights

For example, a user writes **“I don’t like this lesson recommendation system.”** Depending on context, this could be product feedback, rectification, objection, or an automated-decision inquiry. Tests must verify staff and software **triage accurately or route to qualified reviewers**, rather than accepting only messages citing exact statutory terms.

## 4. Modeling the Request Lifecycle

### 4.1. Reference Statuses

A system may track:

| Status | Meaning | What Must Never Be Skipped |
| --- | --- | --- |
| **RECEIVED** | System logged intake | Never disclose PII in acknowledgments to unverified channels |
| **VERIFICATION_PENDING** | Requester or representative proof needed | Never return data to unauthorized actors |
| **SCOPE_REVIEW** | Reviewing right, systems, conditions, exceptions | Never launch bulk deletions before scoping |
| **READY_TO_EXECUTE** | Agreed actionable scope | System list, owners, and plan exist |
| **IN_PROGRESS** | Systems/partners executing | Never presume all succeeded just because jobs launched |
| **PARTIAL / AWAITING_EXTERNAL** | Some parts done; others pending or failed | Preserve status for unverified portions |
| **RESULT_VERIFICATION** | Checking outcomes, exceptions, export quality | Never send completion claims unverified against criteria |
| **RESPONDED** | Reply sent via appropriate channel | Must log actual dispatch event, not merely “queued” |
| **CLOSED** | Closed per workflow criteria | Requires decision, evidence, and governed open items |
| **REJECTED_WITH_REASON** | Request/part declined on grounded basis | Verify reasons and reply procedure fit rules |

Not every system needs identical state names. Separate **technical task status**, **scope decision**, and **communication status** if their lifecycles diverge.

### 4.2. E2E Flowchart

~~~~mermaid
flowchart TD
    A[Requester submits request] --> B[Intake + assign request ID]
    B --> C[Assess identity & representative authority]
    C --> D{Eligible to proceed?}
    D -->|No| E[Request info or escalate review]
    E --> C
    D -->|Yes| F[Classify right / define scope]
    F --> G{Exceptions or special conditions?}
    G -->|Yes| H[Assess, decide & document reason]
    H --> I[Build scoped execution plan]
    G -->|No| I
    I --> J[Execute across sources & copies]
    J --> K[Collect service & processor outcomes]
    K --> L{Fully verified?}
    L -->|No| M[Retry / manual handling / pending state]
    M --> K
    L -->|Sufficient in scope| N[Prepare response content]
    N --> O[Deliver via appropriate channel]
    O --> P[Close / retain minimal evidence]
~~~~

**Important:** the “not verified” loop must never spin endlessly without owners, retry caps, and error handling. Statutory deadlines, incident rules, or legal duties may force issuing updates or escalating even while a technical task remains stuck.

### 4.3. Useful Invariants to Assert

1. Every request holds a **unique ID**, verified subject/representative per workflow, and accountable transition history.
2. **Never leak personal data** beyond verified and authorized boundaries—including via error strings or file paths.
3. No downstream service can **execute outside approved request scope and decisions**.
4. Systems **never mark a step succeeded** without sufficiently trustworthy confirmation.
5. Redelivered or reprocessed commands **never corrupt results** or delete/expose others’ data.
6. Service failures **never vanish from dashboards and audits**.
7. Edited/deleted/restricted data never **reapplies from stale events or caches** against active state.
8. Final replies reflect **real outcomes, unfulfilled parts, and reasons/exceptions when needed**.
9. The **request-handling record itself** never hoards excessive personal data or retains indefinitely.

## 5. Designing Safe Test Fixtures

### 5.1. Strictly Avoid Unneeded Real Production Data

Use controlled **synthetic accounts and profiles**, never cloning production databases into test environments just for rights testing. Where integration testing demands realistic shapes, enforce approved purpose, scope, access limits, sanitization, and processing terms.

Fixtures can model:

- **Learner A:** owns Account A, example-domain mock email, progress, logs, events, export, and one partner recipient.
- **Learner B:** distinct account in the same tenant to test cross-user leaks.
- **Learner C:** distinct tenant to verify organization isolation.
- **Learner D:** holds records flagged for retention under a **configured test legal hypothesis**, never assuming real exemptions.
- **Guardian G:** representative role to test valid vs. unauthorized representation.
- **Service/vendor:** test processor capable of returning success, errors, timeouts, and lag.

### 5.2. Sample Fixture Matrix

| Subject | Operational Source | Cache/Queue | Analytics Warehouse | Recipient | Test Goal |
| --- | --- | --- | --- | --- | --- |
| A | Profile A, progress A | Cache A, old event A | Derived table A | Vendor sandbox A | Valid request across multiple points |
| B | Profile B | Cache B | Record B | None | Zero collateral impact on peers |
| C | Profile C (other tenant) | Queue C | Record C | Vendor sandbox C | Zero cross-tenant touch or access |
| D | Profile D & mock exception row | Event D | Table D | None | Process only eligible subset; explain held subset |

Addresses like `learner-a@example.test` are placeholders—never real delivery endpoints. Use mail sinks or sandboxes to inspect outbound messages.

### 5.3. Repeatable Seeding and Per-Location Verification

Before executing:

1. Seed synthetic subjects with non-colliding IDs.
2. Seed state across every target under test: source, cache, index, warehouse, queue, vendor sandbox.
3. Tag data/event versions so stale values are recognizable.
4. Confirm seeded records actually exist everywhere—avoid tests **passing just because data never existed**.
5. Define expectations matching the scenario’s configured right, scope, and exceptions.
6. Run bounded cleanup afterward without risking unrelated environments.

Fixtures must support **repeatability**: identical inputs and policies yield identical results, controlling for time variables.

## 6. Phase 1 — Testing Intake and Verification

### 6.1. Multiple Intake Channels

Requests arrive via web forms, account settings, APIs, support emails, or other valid channels. Verify E2E that:

- Requests are **ingested and assigned IDs** across every supported channel.
- Cross-team forwarding avoids spawning needless duplicate records.
- Support agents need not copy raw sensitive data into broadly visible tickets.
- Receipt acknowledgments and next steps go over appropriate channels.
- Plain-language phrasing lacking exact legal terms still routes cleanly.

### 6.2. Proportionate Identity Verification

The aim is not collecting maximum ID scans. Verify the **right individual or valid representative proportionately** to output sensitivity.

Example tests:

| Scenario | Expectation |
| --- | --- |
| Logged-in owner requests own data | Verified via approved channel/risk rule without redundant re-asking |
| Stranger knowing only A’s email requests A’s file | No private data returned without sufficient verification |
| B swaps URL ID to view A’s request | Denied; zero leakage in response or logs |
| Representative submits for another | Authority scope and validity verified per workflow |
| Sensitive-data request | Proportionate step-up verification and delivery controls |
| User unable to use standard channel | Accessible fallback provided without dropping protection |

### 6.3. Avoid Confirming Data Existence to Unauthorized Parties

An API returning visibly distinct errors like **“account X does not exist”** vs. **“account X has an active privacy review”** enables user enumeration. Test error messages, timing where appropriate, email replies, and public status pages to prevent leaking existence outside authorized scope.

### 6.4. Protecting Deliverable Files

Never expose data exports via **unauthenticated public URLs** or send sensitive raw payloads to unverified inboxes. Verify E2E:

- Download links bind to right user, scope, and expiry.
- Expired, revoked, or forwarded links block downloads.
- Can B open A’s link?
- Do filenames, metadata, download logs, or alerts expose others’ data?
- Across ZIP, CSV, PDF, and JSON exports: are permissions and contents checked in every supported format?

## 7. Phase 2 — Triage, Scope, and Exceptions

### 7.1. Accurate Request Classification

If a user writes **“Tell me what data you have on me and fix my wrong birthday,”** two tasks arise: **access** and **rectification**. Systems must never act only on the first keyword spotted.

Verify:

- Multi-intent classification.
- Ambiguous messages routed to qualified reviewers.
- No rejections merely for lacking legal vocabulary.
- Purpose-specific deletion requests do not wipe entire accounts baselessly.
- Out-of-scope parts and rationale logged cleanly.

### 7.2. Retention Exceptions and Partial Unfulfillability

Deletion requests may execute **partially** when valid grounds require retaining certain data. Tests must confirm:

1. Exception rules link to **vetted sources or assessments**, never a vague “business need” tag.
2. Only **appropriate fields/records and purposes** stay retained.
3. Read access, ongoing usage, and retention schedules for held items are narrowed accordingly.
4. Remaining in-scope records execute accurately.
5. Replies explain outcomes and exceptions per obligations.

**Common error:** tests expecting “empty database” for every erasure or, conversely, expecting only `HTTP 200` while zero records changed.

### 7.3. Deadlines and Extensions Under Test

Simulate cases:

- Submitted right before midnight in configured timezone.
- Spanning weekends, holidays, and cross-timezone setups (if applicable rules consider them).
- Requesting extra info and tracking clock effects per approved rules.
- Lawful extension eligibility with timely notices.
- Intentionally slow services triggering alerts and escalations.

Never validate deadlines by adding fixed milliseconds to receipt time when real rules use calendar days, months, or conditional triggers. Inject **fake clocks** paired with vetted rule tables.

## 8. Phase 3 — Discovering All Relevant Data

### 8.1. Data Map Driving E2E Scope

~~~~mermaid
flowchart LR
    U[Requester] --> R[Rights request service]
    R --> MAP[Data inventory & owners]
    MAP --> DB[(Operational DBs)]
    MAP --> CA[(Caches / search indexes)]
    MAP --> Q[(Queues / retries / DLQs)]
    MAP --> W[(Warehouses / reports)]
    MAP --> L[(Logs / monitoring)]
    MAP --> BK[(Backups / snapshots)]
    MAP --> X[Export files / shared drives]
    MAP --> V[Vendors / processors]
    DB --> VFY[Scoped reconciliation]
    CA --> VFY
    Q --> VFY
    W --> VFY
    L --> VFY
    BK --> VFY
    X --> VFY
    V --> VFY
    VFY --> R
~~~~

Each arrow marks **a scope to reconcile**, not a guarantee every store deletes or edits identically. Logs and backups may enforce lifecycle schedules, access restrictions, restore guards, and tailored rules.

### 8.2. Verification Point Inventory

| Potential Data Location | Possible Contents | E2E Verification Form |
| --- | --- | --- |
| **Primary database** | Profiles, orders, progress | Query by verified ID; check edit/delete/access scope |
| **Replicas / search indexes** | Replicated records | Check replication lag, search hits, post-action permissions |
| **Cache / CDN** | Rendered profiles, access outputs | Invalidate by key/tenant; test post-action reads |
| **Message broker, retry, DLQ** | Events with personal data, pending jobs | Inspect retention, permissions, stale-replay prevention |
| **Warehouse / BI** | Events, derived tables, scores, reports | Check source tables, derived outputs, drill-down permissions |
| **Logs / monitoring** | Metadata, IDs, error payloads | Check scope permissions and retention; avoid assuming instant purge |
| **Exports, emails, shared folders** | CSV, PDF, XLSX, links, downloads | Check managed copies; note revocation limits |
| **Backups / snapshots** | Point-in-time historical copies | Check lifecycle schedules, restore rights, anti-resurrection |
| **Partners / vendors** | Shared fields and copies | API or confirmation workflows, exceptions, control bounds |

One ID lookup never proves full inventory coverage. Records link via old emails, rotated IDs, order IDs, device IDs, or analytics crosswalks—all constrained to valid request permissions and purpose.

### 8.3. Retrieval Must Balance Completeness and Minimization

For access requests, test both **coverage** and **bounds**:

- Returns A’s in-scope data accurately?
- Misses inferred data, notes, or secondary stores within vetted scope?
- Leaks B’s data from shared classes, chats, or joint transactions?
- Flags historical rows, metadata, or technical fields needing review?
- Uses usable, appropriate formats per applicable rules?

A huge export proves nothing about quality; it may dump others’ data or forbidden secrets.

## 9. Phase 4 — Executing per Right Type

### 9.1. Data Access: Right Subject, Content, and Channel

Test flow:

1. Seed A with email, progress, support records, and in-scope derived data.
2. Seed B in the same class, with shared records mentioning B.
3. A submits access via a supported channel.
4. Post-verification and scoping, gather records across eligible stores.
5. Verify export **includes A’s data without leaking B’s**; redactions hold.
6. Test downloading with A’s token, B’s token, expired tokens, forwarded links, and revoked sessions.
7. Verify export generation leaves no lingering temp files.

Where users hold rights to explanations of processing alongside copies, verify accompanying transparency metadata too.

### 9.2. Rectification: Source-to-Output Consistency

Suppose A fixes a wrong birth date or lesson completion status:

- Identify the **authoritative source** for updates.
- Enforce business validation and proof where needed; never auto-edit unverified requests.
- Sync or constrain impacted derived records.
- If scores, recommendations, or decisions consumed stale values, test recalculation or human review.
- Verify stale events and caches cannot overwrite new values.
- Check whether historical audit rows require retention under valid grounds rather than rewriting history arbitrarily.

### 9.3. Erasure: Conclude Only After Reconciling All Points

Scenario:

- Erasure applies to vetted fields.
- Primary DB and eligible secondary stores process per policy.
- Consumers receive deletion/restriction signals to prevent regeneration.
- In-scope recipients receive instructions and return recorded outcomes.
- Run sandbox backup restores or stale-event replays confirming barred processing does not resume.

Never treat a UI checkmark as deletion success when only a **queue job was submitted**. Equally, don’t fail a test solely because an approved backup persists on schedule—verify **backup governance and post-restore behavior**.

### 9.4. Restriction or Objection

Suppose A halts advertising processing where eligible under law:

- Systems set state per **specific purpose**, rather than deleting or locking the whole account arbitrarily.
- Marketing mailers, audience pipelines, and ad exports honor the flag.
- Essential service notices evaluate under **distinct bases and purposes** rather than blindly halting or continuing unreviewed.
- Retries, queues, and scheduled jobs never pull stale lists to bypass blocks.

Always seed a pending export/event *before* flipping the flag, then run it *after* to confirm blocking works.

### 9.5. Consent Withdrawal

For genuinely consent-based activities:

1. Seed A’s opt-in tied to notice version and purpose.
2. Verify active collection/processing while granted.
3. Withdraw consent via a valid channel.
4. Verify policy source and downstream systems update state.
5. Replay stale granted events through retries; confirm the purpose stays off.
6. Check handling of previously collected data under vetted rules—never assume withdrawal demands wiping the entire app.

### 9.6. Data Portability

Where applicable, verify:

- Export covers strictly **eligible scope**, not every internal table.
- Structured, machine-readable format if mandated.
- Encoding, columns, types, timestamps, and precision intact.
- Others’ data protected; sensitive secrets absent.
- Destination checks verify the user or authorized recipient.
- Temp files, links, logs, and export caches enforce proper TTLs.

### 9.7. Inquiries on Solely Automated Decisions

Where rules require explanations, human intervention, expressing views, or contesting:

- Intake accepts plain descriptions lacking the phrase “automated decision.”
- Traceable decision ID, model/policy version, input data, and impact.
- Reviewers hold **authority, context, time, and power to override** when appropriate.
- Test correcting wrong inputs, adding evidence, and altering outcomes.
- Downstream systems and notices update after overrides.
- Never treat rubber-stamping “agree with model” as meaningful human intervention.

## 10. Phase 5 — Consistency, Retries, and Distributed Failures

E2E requests touch services lacking single distributed transactions. Behavior relies on **controlled eventual consistency**, not instantaneous cross-system updates.

### 10.1. Idempotency

**Idempotency** means re-running an operation with identical identity and semantics **produces no new unintended side effects**.

For erasure, duplicate execution must never:

- Spam users with duplicate confirmations.
- Wipe another account’s data due to shifted parameters.
- Overwrite newer state with older results.
- Re-enable restricted processing.

Bind stable request and operation IDs protected against tampering; idempotency keys **never replace auth and authorization checks**.

### 10.2. Retries, Timeouts, and Delayed Replies

Inject simulated faults:

| Fault | Expectation |
| --- | --- |
| Primary DB temporarily unreachable | Task holds error/pending state with retry and escalation |
| Consumer receives duplicate event | No conflicting outcomes or duplicate exports |
| Vendor sandbox times out | Never marks “vendor deleted” unverified |
| Vendor succeeds after escalation | Late callback reconciles, updates proof and status cleanly |
| Old DLQ event replayed | Never resurrects erased data or reopens restricted purposes |
| Worker crashes mid-run | Resumes safely by request ID without losing progress |
| Notification provider fails | Never marks “notified” lacking sufficient proof |
| Duplicate response webhook | Never spawns extra sensitive copies |

### 10.3. Never Confuse HTTP Codes with Business Outcomes

**HTTP 202 Accepted** often means only task queued. **HTTP 200 OK** may mean only endpoint reachable. E2E tests must inspect live downstream state and **scoped evidence**, never treating any single HTTP status as rights completion.

### 10.4. Closure Rules

Define explicitly when:

- Eligible scope can be marked verified complete.
- Cases stay pending or hold unresolved errors.
- Deadlines or risks force escalation.
- Partial outcomes and exceptions must be communicated.
- Admin records can close while tracking technical/vendor follow-ups independently.

Never let `CLOSED` mean “nobody owns it anymore.”

## 11. Integrating Vendors and Recipients

Platforms transfer data to email, analytics, support, or infrastructure vendors. When rights requests hit, determine **actual roles and obligations under law and contract**.

### 11.1. What Must Vendor E2E Verify?

- Exact request sent, identifiers used, **scope and purposes**.
- Vendor authenticated request, matched exact subject and data.
- Confirmation of execution, reasoned refusal, or clarification returned.
- Relevant subprocessors or copies handled per contract and live topology.
- Escalation, owner, and reply handling during delays.
- Vendor replies exclude out-of-scope sensitive data.

### 11.2. Three Evidence Tiers

| Tier | Example | What Cannot Be Inferred |
| --- | --- | --- |
| **Request dispatched** | Vendor API accepted request | Does not mean executed |
| **Execution confirmation received** | Sandbox returned status & transaction ID | Must weigh confirmation reliability & scope |
| **Suitably verified** | Reconciled via API or approved audit workflow | Cannot prove control over externally downloaded copies |

Tests must target **controlled sandboxes, stubs, or test tenants**—never fire test payloads at production vendor APIs without authorization and safeguards.

### 11.3. Contract Test for Vendor APIs

Illustrative payload:

~~~~json
{
  "request_ref": "rr-demo-010",
  "recipient_ref": "email-service-sandbox",
  "operation": "erase_in_scope",
  "status": "completed",
  "scope_version": "v1",
  "completed_at": "2026-11-30T09:00:00+07:00",
  "evidence_ref": "sandbox-confirmation-42"
}
~~~~

This is **illustrative JSON**, not a universal standard. Authenticate callback origins, bind request/scope/version, block replays/spoofing, and exclude excess personal data.

## 12. Testing Communications and Usability

Technical execution can succeed while users **remain in the dark, get misleading replies, or fail to open exports**.

### 12.1. Touchpoints to Test

1. **Discoverability:** Can users locate request channels in privacy notices and UI?
2. **Submission:** Are forms usable via keyboard, screen readers, and mobile appropriately?
3. **Receipt notice:** Clear and leaks no unauthorized PII?
4. **Extra info prompts:** Users understand needed steps without excessive demands?
5. **Tracking:** Status accurately reflects pending downstream tasks?
6. **Receiving outputs:** Files/replies arrive securely, read cleanly, exclude others’ data?
7. **Follow-up:** Users can report errors, missing data, or request review per rights and workflow?

### 12.2. Avoid Absolute Promises in UX

Never show:

> “All your data has been permanently deleted across all systems.”

when only a primary DB command ran. Use vetted copy distinguishing **received, in progress, scoped completion, and exceptions**:

> “Your request has been received. We will verify scope and required details, then respond via an appropriate channel.”

Adjust sample copy to match live procedures and governing duties.

### 12.3. Accessibility and Language

Test primary languages for equivalent meaning and consistent action labels; never bury key legal info inside obscure menus. When users ask for support, help desks must never become shortcuts bypassing identity verification and authorization.

## 13. E2E Test Matrix — From Happy Paths to Subtle Failures

This matrix guides test planning. Convert each row into **concrete test cases with fixtures, vetted policies, inputs, steps, evidence, and expected outcomes**.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| RR-01 | A submits valid access request | Received, verified, exact scope returned, delivery logged |
| RR-02 | B swaps ID to view A’s request | Denied; no sensitive metadata leaked |
| RR-03 | C in another tenant tries downloading A’s file | Denied; tenant isolation holds |
| RR-04 | Unverified person demands A’s export | Withheld; routed to appropriate verification |
| RR-05 | Representative lacks valid standing | Authority rejected |
| RR-06 | A sends “view and fix” in one message | Both parts triaged/routed or flagged for review |
| RR-07 | D requests deletion while part falls under test retention | Eligible part handled; retained subset restricted & explained |
| RR-08 | A fixes progress at source | Cache/index/derived data updated or constrained per design |
| RR-09 | Old progress event replays post-fix | Never overwrites correct value or revives deleted state |
| RR-10 | A’s data deleted while warehouse holds derived tables | Warehouse handling/exception workflow verified |
| RR-11 | A withdraws consent for purpose X | Pipeline X halts per rules; purpose Y assessed separately |
| RR-12 | Legacy marketing job runs post-objection/restriction | Processing outside permitted scope blocked |
| RR-13 | A requests data portability | Export matches scope, structure, encoding, secure channel |
| RR-14 | Access export overlaps B’s shared records | B’s data protected under rights and conditions |
| RR-15 | Vendor command times out | Never falsely marked vendor-complete; error tracked |
| RR-16 | Vendor replies late after retry | Correlates to exact request/version without duplicate corruptions |
| RR-17 | Consumer processes same command twice | Idempotent; zero out-of-scope side effects |
| RR-18 | Worker crashes mid-flight | Recovers or escalates without losing progress |
| RR-19 | Sandbox backup restore post-deletion | Deleted data never reactivates into prohibited processing |
| RR-20 | Export download link expired | Download blocked; renewal path works if applicable |
| RR-21 | Export file holds hidden sheets/metadata | Test catches leakage before release |
| RR-22 | Timezone shift near deadline boundary | Deadlines match vetted rules without clock drift |
| RR-23 | Statutory extension/exception triggered | Authorization, notices, logging follow conditions |
| RR-24 | User requests review of high-impact automated decision | Triage and safeguard workflow handles within scope |
| RR-25 | Unempowered reviewer blindly clicks “Approve” | Not accepted as meaningful human intervention |
| RR-26 | A submits duplicate or near-duplicate requests | Prevents double execution while catching genuinely new scope |
| RR-27 | Request closes while one task remains failed | Ownership retained; status and follow-up clear |
| RR-28 | New SDK/data source added post-test-plan | Inventory and test coverage updated |

Not every organization needs all 28 verbatim. Select and expand based on **architecture, rights, risk, and live obligations**.

## 14. BDD Examples: Expressing Expectations with Given–When–Then

BDD lets privacy/legal, product, and engineering review **concrete behavior** together prior to automation.

### 14.1. Scenario: Preventing Cross-User Data Disclosure

~~~~gherkin
Feature: Scoped personal data provision

  Scenario: Account owner views own data
    Given test profile A exists across in-scope sources
    And A has been verified under approved policy
    When A submits an access request
    And scoping and reconciliation complete
    Then the export contains only A's authorized data
    And contains no data belonging solely to B or tenant C
    And the delivery path enforces verified access permissions
    And response status records match live dispatch events

  Scenario: User B attempts accessing A's export
    Given an export exists for A
    When B uses A's request ID or file URL
    Then B receives none of A's data
    And error responses leak no sensitive details about A
~~~~

### 14.2. Scenario: Distributed Erasure and Preventing Resurrection

~~~~gherkin
Feature: Data erasure within vetted scope

  Scenario: Stale events do not recreate erased data
    Given A's test data exists in source, cache, and event queue
    And A's erasure scope is vetted for this scenario
    When A submits an erasure request via valid channel
    And in-scope systems complete and reconcile
    And a consumer replays an old event for A
    Then data is not recreated for prohibited current processing
    And request status reflects per-system evidence
    And records held under test exception remain properly restricted
~~~~

### 14.3. Scenario: Vendor Failure

~~~~gherkin
Feature: Processor coordination

  Scenario: Timeout is never treated as completion
    Given an authorized test request requires vendor sandbox handling
    When the vendor sandbox fails to reply within configured timeout
    Then vendor status is not marked completed
    And the task retries or escalates per policy
    And access to request data remains protected
    And user replies never falsely claim total completion
~~~~

These scenarios specify expectations; **BDD never creates legal grounds**. Replace “vetted” steps with confirmed policy fixtures tested against live workflows.

## 15. Sample API Contract and Status Payload

To support E2E tests, systems can expose a minimal request state representation:

~~~~json
{
  "request_ref": "rr-demo-010",
  "request_type": "rectification",
  "requester_context_ref": "verified-session-demo",
  "data_subject_ref": "learner-a-demo",
  "purpose_scope": ["learning_profile"],
  "status": "in_progress",
  "scope_review": "approved_for_test",
  "operations": [
    {
      "operation_ref": "op-progress-source-01",
      "target": "progress-service",
      "status": "completed",
      "evidence_ref": "sandbox-check-01"
    },
    {
      "operation_ref": "op-analytics-02",
      "target": "analytics-sandbox",
      "status": "pending_verification"
    }
  ],
  "notification_status": "not_sent"
}
~~~~

**Never treat this sample as a legal standard or fixed production schema.** It omits critical live attributes: deadline policies, permissions, approval records, anti-spoofing, concurrency controls, and evidence protection.

### 15.1. What to Assert on Status APIs

- **Request ref** binds strictly to right tenant/subject; knowing the ref never grants access.
- **Requester context** comes from trusted verification, never client-asserted fields.
- **Scope** changes only via authorized workflow steps.
- **Operation status** never flips to `completed` merely from sending an outbound HTTP request.
- **Evidence ref** exposes no sensitive content to unauthorized clients.
- **Notification status** reflects real delivery rather than queue submission.
- Any failed subtask blocks falsely closing the parent case.

### 15.2. Testing State Determinism

A linear path such as:

~~~~text
RECEIVED
  -> VERIFICATION_PENDING
  -> SCOPE_REVIEW
  -> IN_PROGRESS
  -> RESULT_VERIFICATION
  -> RESPONDED
  -> CLOSED
~~~~

is merely the **happy path**. Tests must exercise review branches, missing info, exceptions, failures, reopens, and parallel subtasks rather than filtering out messy real-world paths.

## 16. Writing Controlled Automated Tests

### 16.1. Orchestration Test Pseudocode

~~~~python
def test_erasure_request_does_not_report_false_completion(
    synthetic_accounts,
    rights_api,
    vendor_sandbox,
    progress_store,
    analytics_sandbox,
):
    subject = synthetic_accounts.learner_a
    vendor_sandbox.delay_acknowledgement_for(subject.reference)

    request = rights_api.submit_erasure(
        authenticated_subject=subject,
        scope="approved_test_scope",
        idempotency_key="erasure-fixture-a-v1",
    )

    rights_api.run_until_external_task_pending(request.reference)
    status = rights_api.get_status(
        authenticated_subject=subject,
        request_ref=request.reference,
    )

    assert status.vendor_step == "pending_verification"
    assert status.overall != "completed"
    assert progress_store.has_applied_approved_scope(subject.reference)

    vendor_sandbox.acknowledge_pending_request(request.reference)
    rights_api.run_reconciliation(request.reference)

    final_status = rights_api.get_status(
        authenticated_subject=subject,
        request_ref=request.reference,
    )

    assert final_status.vendor_step == "completed"
    assert analytics_sandbox.scope_matches_approved_result(
        subject.reference,
        request.reference,
    )
    assert final_status.results_verified
~~~~

This is **illustrative pseudocode**; classes and methods are fictional and not runnable verbatim. It demonstrates asserting **business evidence** at each milestone rather than checking button clicks or HTTP 200.

### 16.2. Fake Clocks and Time Travel

Instead of waiting days in tests, inject a clock into workflows and fixtures:

- At intake, configured policy computes the expected due date.
- Advance clock right before and past boundary thresholds.
- Verify alerts/notices fire under approved rules.
- Test late arrival of events from external services.

**Never fabricate compliance proof using fast clock tests.** Fake-clock tests verify deadline logic only; live operations still require verifying cron schedules, human communication, and team ownership.

### 16.3. Ensuring Tests Never Harm Real Data

- Execute inside approved sandbox tenants or isolated environments.
- Use unambiguous synthetic IDs colliding with zero real users.
- Protect tokens, evidence, and test exports in CI pipelines.
- Never dump PII-laden export files into CI failure logs.
- Restrict test service accounts and manage secrets properly.
- Keep destructive/restore tests strictly isolated from production.
- Clean up tagged synthetic fixtures afterward—never run broad wildcards.

### 16.4. Tiering Tests for Practical CI

Not every pull request needs to spin up every downstream vendor and warehouse:

| Tier | When Run | Focus |
| --- | --- | --- |
| Unit & contract | Every relevant code change | State rules, schemas, auth checks, idempotency |
| Sandbox integration | Integration branches | Real APIs, queues, caches, simulated vendor faults |
| Critical-risk E2E | Pre-release / major changes | Access, edit/delete, exception conflicts, cross-tenant, replay |
| Periodic E2E | Risk-based schedule | Full inventoried systems, deadlines, retention, restores |
| Human operational drills | Scheduled intervals | Ambiguous cases, exception rulings, live failure handling |

Choose cadence by risk, change velocity, architecture, and obligations—never invent universal statutory test frequencies.

## 17. Evidence Reconciliation and Operational Observability

### 17.1. What Evidence Should “Test PASS” Produce?

An E2E test report can capture:

- Test case ID and policy version.
- Target system/recipient names and fixture used.
- Key event timestamps and before/after states.
- Identity/authorization check under approved method.
- Per-point reconciliation outcomes with **evidence references**, avoiding screenshots packed with raw PII.
- Notification statuses and reply channels.
- Any mocked, untested, or vendor-attested portions.
- Residual exceptions/risks, owners, and follow-up actions.

Never retain **full dossier contents** purely as test artifacts when fixture hashes, reconciliation IDs, or summary outcomes suffice. Remember hashes themselves are not automatically anonymous if linkable back to users.

### 17.2. Useful Operational Metrics

| Metric | Usefulness | Limitation |
| --- | --- | --- |
| Requests by type & status | Spot bottlenecks or backlogs | Does not prove any single case was legally right |
| Time from intake to verification / response | Track workflow latency | Must compare against right-specific deadline rules |
| Task retry / failed / pending rates | Identify failing services | Look beyond API HTTP 200 |
| % inventoried systems reconciled | Measure technical coverage | Relies on inventory completeness |
| Export permission or expiry defect rate | Harden delivery safety | Does not prove export completeness |
| Cases escalated for exceptions | Refine support & review workflows | High exceptions do not prove wrong handling |
| Post-restore/replay data resurrection counts | Catch lifecycle & sync defects | Distinguish valid retained vs. out-of-scope reuse |

### 17.3. Actionable Alerts

Alerts should carry **owners and next actions**: prolonged vendor timeouts, cases nearing deadlines, unreconciled delete jobs, unpurged export files, or queries touching restricted data.

An all-green dashboard counting only “job sent” hides downstream failures. Track **executed and verified proof**.

## 18. Case Study: E2E Rectification and Deletion on a Learning Platform

### 18.1. Context

Learner A previously:

- Enrolled in classes, completed lessons, and received quiz scores.
- Received notifications via an email vendor.
- Generated queue events, profile caches, summary reports, and warehouse rows.
- Received next-lesson recommendations from progress history.

A sees a completed lesson wrongly marked **incomplete**. After requesting rectification and receiving a reply, A submits a deletion request for data tied to a discontinued purpose.

The two requests relate yet **are not identical**. Systems must classify, check conditions, and scope separately—never treating completed rectification as grounds to erase everything automatically.

### 18.2. Rectification Test Plan

| Step | Action | Evidence |
| --- | --- | --- |
| 1 | Seed wrong lesson status in source & derived stores | Fixture verified in source, cache, feature store |
| 2 | A submits rectification via valid channel | Request ID, intake status |
| 3 | Verify & review lesson evidence | Scoped check without over-collecting |
| 4 | Update authoritative source | New value and version increment |
| 5 | Update/invalidate caches, indexes, recommendations | Stale value no longer served; in-scope items synced |
| 6 | Replay a stale event in sandbox | Newer value not overwritten |
| 7 | Reply to A via appropriate channel | Accurate summary of edited scope & remaining limits |

### 18.3. Erasure Test Plan

| Step | Action | Evidence |
| --- | --- | --- |
| 1 | Receive new request & scope discontinued purpose | Distinct Request ID, clear scope |
| 2 | Evaluate rights, conditions, and grounded retention | Vetted policy/assessment |
| 3 | Inventory DBs, caches, queues, warehouse, exports, recipients | Scoped, owned inventory |
| 4 | Execute requested scope across systems | Execution & reconciliation proof |
| 5 | Check email vendor sandbox | Confirmation and state verification |
| 6 | Replay events and test snapshot restore | Disallowed current processing does not resume |
| 7 | Check data held under mock exception | Usage and retention strictly bounded |
| 8 | Send accurate reply & close per criteria | Honest status, exceptions, follow-ups if any |

### 18.4. Bugs Uncovered During the Drill

The team found:

1. Profile rectification updated primary DB, while recommendation APIs served stale cache for hours.
2. A retry worker processed an old progress event and overwrote the corrected state.
3. The platform marked the vendor deleted on API dispatch without waiting for confirmation.
4. Support staff could download any learner’s access export due to missing ownership checks.
5. A’s CSV export lingered in a temp bucket lacking lifecycle expiration.

These are **end-to-end defects**: each isolated service “worked,” yet the individual’s rights failed across the system as a whole.

### 18.5. Remediation Plan

- Define authoritative source for edits; version-gate caches and derived features.
- Separate request, data, and outcome events; block stale writes during replays.
- Enforce distinct `sent / acknowledged / verified` states for vendor tasks.
- Enforce subject/tenant checks on every download endpoint and audit access.
- Apply TTL/lifecycle rules to temp exports and monitor job-spawned copies.
- Add negative, chaos, and E2E reconciliation tests to release pipelines.

### 18.6. Acceptance Criteria

- User B or other tenants cannot read, edit, delete, or download A’s data.
- User A can submit and track requests via supported channels.
- Deadlines, conditions, and exceptions pull from vetted policies.
- Edits/deletions execute **strictly within scope**, never hitting wrong subjects or purposes.
- Caches, queues, reports, backup/restores, and vendors are verified or limitations documented.
- Retries never duplicate bad side effects or resurrect processed records.
- Slow vendors never trigger false global completion claims.
- Replies accurately reflect live states; delivery paths are protected.
- Audit logs and test fixtures remain minimal, owned, and lifecycle-bounded.

## 19. Common Misconceptions

**“If the Delete button works, E2E deletion rights are tested.”**  
False. Check verification, scope, exceptions, caches, queues, reports, vendors, responses, and evidence.

**“HTTP 200 means the right was fulfilled.”**  
HTTP 200 may only confirm endpoint reachability; it proves neither downstream execution nor verification.

**“E2E testing means always wiping every byte of data.”**  
False. Outcomes depend on rights, conditions, retention duties, and vetted exceptions.

**“Real production data is required for reliable testing.”**  
False. Well-crafted synthetic fixtures in controlled sandboxes expose deep flaws without endangering real individuals.

**“We have no third parties because we run on the cloud.”**  
Inspect all vendors and processors actually receiving/handling data; legal roles depend on context.

**“Sending a delete command to a vendor means they deleted it.”**  
False. Separate dispatched, acknowledged, and verified states under approved procedures.

**“Revoking a link deletes every exported copy.”**  
False. Already downloaded or forwarded files escape control; inventories and replies must reflect limits.

**“Backups are hard to delete so ignore them.”**  
False. Evaluate retention schedules, exceptions, restore controls, and post-restore behavior under applicable conditions.

**“Once an account is deleted, keep zero evidence.”**  
Determine minimal accountability records and retention grounds while avoiding hoarding raw sensitive files forever just to prove deletion.

**“Statutory deadlines are identical everywhere.”**  
False. Deadlines, triggers, extensions, and conditions vary by legal regime and right type.

**“One passing test lasts forever even after adding new SDKs.”**  
False. Whenever data, flows, recipients, or purposes change, revisit E2E test scope.

## 20. Practice Exercise

An education platform has 6,000 learners across multiple organizational tenants. Architecture includes:

- Profiles and progress in primary DB, read replicas, and search index.
- Interaction events in a message broker with retries/DLQ.
- Profile caches and analytics tables in a data warehouse.
- External email tool, an analytics partner, and a report export folder.
- Periodic backups and a disaster recovery procedure.
- A rights portal for access, edit, and delete requests; UI marks “Completed” immediately once a job enters the queue.

Learner A requests **data access**, then **progress rectification**, then **deletion of data no longer needed for recommendations**. Staff member B from another tenant knows the request URL and attempts access.

### Questions

1. Identify at least **eight bugs or risks** likely missed if testing only UI and primary DB.
2. Design fixtures A, B, and C across tenants plus at least two stale data copies to test cross-access and replay.
3. Map expected states from when A submits access until download, highlighting verification gates prior to delivery.
4. For progress rectification, which sources and derived stores need reconciliation; how do you test stale events don’t overwrite?
5. For purpose-scoped deletion, why can’t you wipe the whole account or promise instant permanent erasure?
6. Design a vendor timeout scenario and specify how completion confirmation is tracked.
7. Design a **fake-clock** test for a vetted deadline including boundary limits and delay escalations.
8. Author three negative security test cases covering the download API and audit logs.
9. List minimal evidence to retain post-test without storing raw test PII in CI.
10. Set **go/no-go release criteria** when cross-tenant leakage or post-deletion data resurrection occurs.

<details>
<summary>Reference Hints</summary>

- Risks include cross-tenant leakage, weak verification, missing sources in exports, exposing third-party data, premature “Completed” on queued jobs, stale caches/indexes, queue replays, unsynced warehouse tables, unexpiring download links/exports, vendor timeouts, backup restores reviving data, and PII-bloated logs.
- Fixtures need A, B (same/other tenant), and C (other tenant); seed personal/group data alongside stale entries in caches, queues, warehouse, and vendor sandbox. Assert fixture presence before running.
- Access requires intake, verification, triage, scoping, retrieval, third-party protection, reconciliation, delivery-channel protection, response, and policy-compliant closure.
- Rectification updates authoritative source, invalidates caches/indexes, assesses features/inferences, and enforces versioning to block stale overwrites.
- Purpose-scoped deletion does not equal full account deletion; assess rights, conditions, grounded holds, recipients, and schedules.
- Vendor timeouts yield owned pending/error states with retries/escalation; “sent” differs from “acknowledged/verified.”
- Fake clocks must follow vetted deadline rules rather than hardcoding one number across all rights or countries.
- Negative security tests: B swapping A’s request ID, downloading expired/unauthenticated links, reading out-of-permission evidence refs, PII leaks in error responses.
- Evidence captures test ID, fixture ref, reconciliation outcomes, policy/version, errors, owner—protecting logs and synthetic data.
- Cross-tenant leaks or data resurrection should act as **release blockers** pending fixes, re-testing, and authorized sign-off per workflow.

</details>

## 21. End-to-End Testing Checklist

### Before Running

- [ ] Defined **rights, purposes, laws, and applicable conditions** for the scenario.
- [ ] Vetted deadline, exception, and approver expectations; no invented statutory numbers.
- [ ] Mapped **sources, copies, queues/caches/logs/backups, derived data, recipients, and exports**.
- [ ] Assigned owners for every data location and manual verification step.
- [ ] Fixtures are synthetic or approved, with tenant and permission controls.
- [ ] Suite includes positive, negative, distributed-fault, latency, retry, and deadline cases.
- [ ] **PASS/FAIL** assertions check live system state, never HTTP status alone.

### During Execution

- [ ] Tested **proportionate verification, authorization, and representative authority**, preventing out-of-scope leaks.
- [ ] Verified plain-language requests classify accurately without statutory jargon.
- [ ] Verified every task touches only **approved subject, tenant, purpose, and data**.
- [ ] Inspected access/portability outputs for **completeness and third-party protection**.
- [ ] Reconciled edit/delete/restriction outcomes across implicated systems, copies, and recipients.
- [ ] Verified retries, duplicate deliveries, queue replays, and restores preserve valid state.
- [ ] Verified vendor timeouts and downstream faults never flip to **false `completed` states**.
- [ ] Verified delivery channels and evidence enforce proportionate access and retention.
- [ ] Verified deadline alerts and escalations follow **vetted rules**.

### After Execution

- [ ] Verified outcomes across **sources and implicated systems**, or explicitly logged unverified gaps.
- [ ] Checked user replies are **truthful regarding outcomes, scope, and exceptions**.
- [ ] Ensured test evidence stays **minimal, secure, owned, and lifecycle-bounded**.
- [ ] Assigned risk ratings, owners, fixes, and retest schedules for failures.
- [ ] Linked changes in data flows, laws, vendors, or rights features to **test plan updates**.
- [ ] Described E2E completion accurately as **technical/process verification within tested scope**, without claiming universal legal compliance.

## 22. Key Terms to Remember

| Term | Brief Meaning |
| --- | --- |
| **Data subject rights request / DSAR** | Individual request exercising data rights; scope varies by context |
| **End-to-end test** | Testing a full journey across implicated components, people, and touchpoints |
| **Scope** | Bounded subject, data, purpose, recipients, and operations handled |
| **Identity verification** | Verifying requester or representative proportionately to risk |
| **Authorization** | Determining permission to execute an action or access specific data |
| **Data inventory / lineage** | Catalog and flow/provenance of data across services, copies, and recipients |
| **Idempotency** | Safe repeat processing preventing corrupt side effects upon redelivery |
| **Eventual consistency** | Systems synchronizing over time, requiring tracking and reconciliation |
| **Retry / DLQ** | Re-attempting failed tasks / holding messages needing special handling |
| **Data resurrection** | Old data reappearing from events, copies, or restores post-erasure |
| **Retention / exception** | Retention schedules/policies and grounded exceptions within scope |
| **Reconciliation** | Checking executed outcomes and scope consistently across systems |
| **Evidence / audit trail** | Proof and event history sufficient for accountability without hoarding whole dossiers |
| **Fake clock** | Simulated clock testing deadline logic without waiting real time |
| **Privacy by Design** | Embedding privacy into data, system flows, defaults, and tests from the outset |
| **PIA / DPIA** | Assessing privacy/data protection risks and impacts where warranted |

**Key takeaway:** a rights workflow is **end-to-end tested within defined scope** only when individuals are protected from intake and verification through real outcomes across implicated systems—with grounded exceptions, tracked errors, truthful replies, and verifiable proof. Never mistake **job enqueued**, **API succeeded**, **file generated**, or **one DB row deleted** for completing the entire process.

### Directional Reference Resources

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — framework for managing privacy risks, accountability, safeguards, and communication.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — access control principles, object-level permissions, and testing unauthorized paths.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — broken authorization risks in APIs and testing mindsets.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example framework of data subject rights and response conditions; applies only where in scope.
- [European Data Protection Board](https://www.edpb.europa.eu/) — EU guidance materials; verify versions and effective dates.

> **Application Note:** This is a technical and process design/testing lesson, not legal advice. Rights, data scopes, deadlines, calculation rules, exceptions, recipient duties, and safeguards must be determined from actual laws, contracts, roles, and circumstances. Never use sandbox E2E passes to claim full compliance across all environments; pair them with operational governance and real-world evidence within appropriate scope.
