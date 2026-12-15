# Data correction

## 1. Data Correction Is a Requirement for Accuracy and Privacy

Data correction is the process of receiving, evaluating, and executing adjustments to inaccurate or incomplete data while ensuring changes apply to the right subject, within the right scope, and are never overwritten back by stale copies.

In security requirements design, the goal goes beyond "letting users edit their profile." A single change can affect contact details, business processing outcomes, shared datasets, search indices, and decisions relying on old values.

A complete data correction requirement must answer:

- Who may request a correction, who decides, and who writes the change?
- What information is genuinely inaccurate, incomplete, or merely no longer current?
- Which source is authoritative for that data field?
- Should the value be overwritten, or should a contextual amendment be appended?
- Which systems currently consume the old value?
- When can completion be reported, and what evidence proves it?
- How do we prevent edits from becoming an account takeover vector, modifying someone else's data, or concealing history?

For example, a customer reports an incorrect contact address in their current profile. The profile service updates successfully, yet the notification service continues using a stale cache. The source database is right, yet the goal of stopping deliveries to the wrong address fails.

This lesson focuses on turning data adjustment needs into concrete security requirements with measurable thresholds, enforcement scopes, and verification criteria.

## 2. Identifying What Needs Correction Before Choosing an Update Action

### 2.1. Distinguishing Current Data, Historical Data, and Assessments

| Situation | What to Determine | Appropriate Handling Direction |
| --- | --- | --- |
| Typo in current profile | Accurate value and verification source | Update current attribute with required authorization and evidence |
| Attribute changes over time | When does the new value take effect? | Update current state; retain history purposefully with suitable retention |
| Historical record of a past event | Is the error in the event or in interpretation? | Annotate or append linked correction; never fabricate history |
| Insufficient data for processing purpose | Which portion is missing? | Collect minimum necessary addition and record provenance |
| Subject disputes an assessment | Is it a fact, opinion, or inference? | Review basis, flag dispute, and apply appropriate workflow |
| Two people's records mistakenly linked | Identity relationships and downstream impact | Resolve bad linkage via controlled workflow, not merely renaming display fields |

ICO guidance on the right to rectification distinguishes factual inaccuracies from records accurately reflecting a mistake that occurred and from contextual opinions. The design takeaway is to establish what a record asserts before choosing between overwrite and addendum. Specific obligation scopes still depend on applicable regulations and assessment by authorized teams. [ICO, Right to rectification](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-rectification).

### 2.2. Not Every Update Is Correcting an Error

Someone who moves houses may need to update their current address. The address used for a completed past shipment may remain an accurate record of that transaction at that time.

Conversely, if the transaction address was entered incorrectly from the start, merely saying "this is history so we do not edit it" does not resolve the error. A contextual correction, marking the old value no longer usable as current fact, and handling business consequences may be required.

Requirements must specify:

- Meaning of the data field.
- Time period the value describes.
- How current values and corrections are presented.
- Access permissions to historical records.
- Which processes remain permitted to use old values.

### 2.3. Append-Only Is No Excuse to Skip Corrections

An event store that forbids mutating past records can still accept correction events and rebuild current projections.

However, appending an event while screens, reports, and decision systems continue reading the inaccurate value is insufficient. Acceptance criteria must cover actual data-usage outcomes.

You need neither erase every trace to fix an error nor keep inaccurate copies forever. History access permissions and retention are separate requirements that must be coordinated.

## 3. From Threat Model to Behavior Requiring Specification

### 3.1. Assets and Actors

Relevant assets include:

- Current profiles and identity relationships.
- Proposed values, supporting evidence, and attachments.
- Verification status, decisions, and rationales.
- Data versions, correction events, and propagation states across recipients.
- Controlled history, audits, and recovery data.
- Contact details used for authentication, recovery, or notifications.

Actors may include the data subject, a policy-verified representative, processing staff, source data owners, and workloads updating replicas.

Permission to submit a request does not equal permission to edit directly. Someone may legitimately report an inaccuracy while still requiring review before writing to the authoritative source.

### 3.2. Illustrative Risk Table

| Threat or Error | Impact | Target Requirement Outcome |
| --- | --- | --- |
| Caller alters `subject_id` or `tenant_id` | Modifies another person's data | Bind object and tenant via authoritative context |
| Form permits editing `verified`, `role`, or `owner` | Privilege escalation or process bypass | Allow only permitted fields and state transitions |
| Using new contact address as proof of old account ownership | Account takeover | Separate requester verification from new-channel verification |
| Request based on stale version overwrites newer change | Lost valid update | Concurrency control and conflict detection |
| Post-correction import brings old value back | Error recurs | Source precedence and versioning prevent resurrecting superseded values |
| Primary store updated while cache and search remain stale | Continued use of inaccurate data | Propagation scope, latency bounds, and stale-sync behavior |
| Staff abuses correction workflow to alter audits | Loss of evidence | Separate data-handling permissions from audit management |
| Old and new values logged to broad-access logs | Expands sensitive data exposure | Minimal auditing; detailed history has separate permissions and retention |
| Old snapshot restored and service reopened immediately | Inaccurate data reappears | Reconcile and reapply corrections prior to serving |
| Profile fixed without reviewing derived outputs | Decisions still rely on wrong inputs | Identify derived data or decisions requiring re-evaluation |

From this table, each requirement needs a trigger, owner, object, enforcement point, and evidence. "Supports data correction" cannot serve as a test criterion.

## 4. Determining Scope and Authoritative Sources

### 4.1. Inventorying Where Data Resides and Is Used

Do not stop at the profile table. Identify:

- Replicas, caches, and search indices.
- Contact, notification, and business-execution systems.
- Analytics warehouses, export files, events, and queues.
- Derived data, reports, or relevant inferred results.
- Data recipients outside direct control boundaries.
- Backups and recovery environments.

The inventory should document each field, meaning, authoritative source, owner, consumers, update mechanism, confirmation method, and ability to block old values.

A system unaware of where data traveled cannot prove how far a correction took effect.

### 4.2. Decision Authority Can Vary by Field

Display names may allow self-service edits under policy. A verified status or ownership relationship may require additional checks. Data supplied by another system may require coordinating with that source's owner.

Do not declare one system the authoritative source for an entire profile when individual fields are actually governed by different parties.

When two sources conflict, define resolution rules or a pending-review state. Never pick whichever value arrived last merely because it bears a newer timestamp.

### 4.3. Keeping Identifiers Stable and Handling Bad Linkages Carefully

A mutable attribute should never serve as the sole basis to merge or split people.

Changing an email address does not mean moving all transactions to another account using that email. Changing a name is also not proof that two profiles belong to the same individual.

If the underlying error lies in identity linkage, evaluate impacted scope, authorization, and cross-account exposure. Editing a display field does not cure a faulty subject link.

## 5. Intake and Verification Without Introducing New Risks

### 5.1. Minimum Information to Collect

A request should capture:

- Target object or profile in question.
- Field claimed to be inaccurate or incomplete.
- Desired adjustment and reason.
- Necessary supporting evidence if required by data type.
- Scope of impact known to the requester.
- Appropriate response channel and tracking ID.

Do not force requesters to re-enter an entire sensitive profile just to fix one minor attribute. Intake forms and attachments themselves form a dataset requiring authorization, transit protection, and retention limits.

Self-declared fields like `subject_id`, `tenant_id`, or `acting_as` are inputs only. The server must still verify the relationship to the requested object.

### 5.2. Identity Verification Must Match Risk

Define assurance levels per adjustment type. An active login session may suffice for low-risk edits yet fall short for changes affecting ownership or account recovery.

When requesting extra proof, collect only what is needed for that check. Never mandate government ID uploads for every display-name typo fix.

Conversely, knowing information currently sitting in the profile is not conclusive proof of ownership—that data may have leaked.

If a user cannot access an old channel specifically because that contact detail is wrong, provide a controlled fallback verification path. Avoid catch-22 loops where only the disputed datum can validate the request.

### 5.3. Separating Requester Verification from New-Value Verification

When changing an email or phone number, two distinct questions arise:

1. Is the actor authorized to request changes to this account's attributes?
2. Does the actor control the new channel, or does the new value meet verification criteria?

Confirming a code sent to the new email answers only part of question two. It does not prove authority to modify the existing account.

Design new-channel activation, notifications, account recovery, and old-link invalidation together. Never let an unverified value immediately become an authoritative recovery channel.

### 5.4. Separating Permissions Across Steps

| Action | Control to Specify |
| --- | --- |
| Submit request | Identity or intake channel; anti-abuse; no unauthorized profile disclosure |
| View status | Check relationship to request and tenant |
| Read evidence | Case-scoped permissions; never exposed via guessable URLs |
| Evaluate facts | Owner or role appropriate to field category |
| Apply change | Allowed field set, verification conditions, and versioning |
| Propagate to consumers | Workload identity, data scope, and version checks |
| Close or reject request | Rationale, decision authority, notification, and audit |

High-impact edits may require separating reviewer and executor per risk policy. Make this an explicit requirement for the specific change class, not manual approval for every minor update.

## 6. Processing Workflow and State Semantics

### 6.1. An Illustrative Request Lifecycle

~~~text
Received
    -> verifying authority and subject
    -> evaluating information
    -> approved or alternate decision
    -> applied at authoritative source
    -> propagating and verifying
    -> completed within confirmed scope
~~~

States may include awaiting more information, disputed, partially processed, failed, or rejected. Specify who may trigger each transition and under what preconditions.

An accepted request is not yet an approved change. A change written at the source does not mean every consumer already uses the accurate data.

### 6.2. Time Milestones Must Not Be Mixed

Useful milestones:

- T_received: request received and logged by the system.
- T_verified: requester authority and subject verified per policy.
- T_decided: evaluation decision recorded.
- T_applied: change durably persisted at authoritative source.
- T_effective_i: usage point i has applied the accurate version or stopped using the old value as required.
- T_completed: eligible to close request within published scope.

An internal propagation SLA may measure from T_applied. It does not replace the overall request deadline if applicable rules mandate an earlier cutoff.

Never reset T_received upon team transfers, info requests, or retries to mask wait times. Deadline calculation, pauses, and extensions must be governed by applicable policy.

### 6.3. How Should Disputed Data Be Used?

During review, flagging an unverified state, restricting certain uses, or pausing high-impact processing may be necessary.

Specify exact fields, workflows, and durations affected. A `disputed` tag ignored by every consumer creates zero real restriction.

Conversely, locking an entire account over a minor display-name typo may be disproportionate. Behavior must follow risk and authoritative policy, not a single global flag.

### 6.4. Rejection or Unable to Verify

Not every proposed value is automatically accepted as accurate. More information, contextual annotation, or rejection under applicable procedures may be needed.

Outcomes need clear rationale, feedback or appeal paths where policy requires, and the data's status while pending. Never use generic notices to disguise dropped requests.

Responses to requesters must not leak others' data or exploitable security control internals.

## 7. Safely Applying Changes at the Authoritative Source

### 7.1. Field Controls and Business Rules

APIs must restrict editable fields. Never map arbitrary request attributes directly onto internal records.

Fields like `tenant`, `owner`, `role`, `verified`, data source, and policy version require separate workflows if modifiable at all. Callers must never set a "verified" flag via a JSON field.

Validate new values against field semantics: type, length, required format, supported characters, and cross-field constraints.

Normalization must not silently destroy meaning. Do not strip diacritics from names, truncate strings, or force everything lowercase solely for easier comparison unless business rules permit.

### 7.2. Preventing Lost Updates Under Concurrency

Suppose two requests both read version 12:

~~~text
A: edit contact address, based on version 12
B: edit contact address, also based on version 12

A commits as version 13
B arrives later and must not silently overwrite version 13
~~~

Use version checks, compare-and-set, or suitable transactions. For HTTP APIs, `If-Match` with an appropriate entity tag provides conditional updates to avoid overwriting changed data. Per RFC 9110, `If-Match` uses strong comparison; unmet conditions follow precondition semantics, typically HTTP 412 when prior success cannot be confirmed. [RFC 9110, Section 13.1.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1).

Conceptual example:

~~~http
PATCH /profiles/profile-demo-001
If-Match: "profile-v12"
Content-Type: application/json

{
  "display_name": "Sample Display Name B"
}
~~~

Entity tags must be server-generated and validated per design. `If-Match: *` only checks existence of a current representation; it does not substitute for comparing a specific version to catch stale updates.

Concurrency control does not replace authentication, authorization, and request verification.

### 7.3. Decisions and Data Writes Must Be Consistent

A request approved against older data may become invalid after an intervening change. Before committing, verify mandatory preconditions still hold under the chosen consistency model.

Link together:

- Request and approved decision.
- Subject, tenant, and field set.
- Before and after versions.
- Executing actor or workload.
- Propagation jobs and corresponding audits.

Never report success if a value was persisted while completely losing track of required correction events. Architecture must resolve races between data writes and propagation recording, e.g., via transactional outboxes.

### 7.4. Retries Must Preserve Operation Meaning

After a timeout, a caller may not know whether a change persisted. Retries of the same operation must support status lookup or contracted idempotency.

An idempotency key must never let a different caller or tenant read results belonging to an unauthorized request. Nor may reusing the same key with different content silently masquerade as the old operation.

Never use automatic rollback to restore inaccurate data merely because the network response dropped.

## 8. Propagating Corrections and Preventing Old Data from Returning

### 8.1. Scope Must Match Actual Usage Locations

Conceptual flow:

~~~mermaid
flowchart LR
    A["Verified request and authorization"] --> B["Review and decision"]
    B --> C["Authoritative data source"]
    C --> D["Correction job or event"]
    D --> E["Caches, replicas, and search"]
    D --> F["Business execution systems"]
    D --> G["Analytics store or relevant recipients"]
    E --> H["Version and effectiveness reconciliation"]
    F --> H
    G --> H
~~~

Every arrow requires authorized identity, transit protection, retry semantics, and failure detection.

Publishing to an event bus does not prove consumers updated. Nor does updating a consumer store suffice if its read path still serves a stale cache.

### 8.2. Identifiers, Versioning, and Event Ordering

Events need enough metadata for recipients to identify the exact object, tenant, change type, and version. Never use the changing contact detail itself as the sole identifier key.

Define handling for duplicate, delayed, out-of-order, and gapped events. Versions must carry semantics scoped to the object or field, not merely caller-supplied timestamps.

A crucial detail: if events carry deltas only, receiving version 14 before version 13 does not mean version 13's changes arrived.

~~~text
v13: edit display name
v14: edit contact address

Consumer receives only patch v14:
    must not conclude display name is also up to date
~~~

Designs may require strict ordering, fetching a current snapshot, or per-field versioning. Dropping every event with a number smaller than the highest seen can lose partial corrections.

If events carry full snapshots, know which fields and versions the snapshot covers. Never let old events overwrite newer confirmed outcomes.

### 8.3. Events Need Not Carry Full Sensitive Data

Emit reference IDs and versions, letting authorized consumers fetch needed attributes from protected sources.

If payloads must include new values, restrict fields, recipients, and queue retention. An event carrying full old and new profiles can unnecessarily widen data exposure.

Recipients must verify event provenance or fetch channels. Never let an unauthorized workload emit events that alter records elsewhere.

### 8.4. Periodic Imports Can Invalidate Corrections

An old import batch may contain inaccurate data already corrected at the current source.

Establish authoritative precedence rules:

- Where must local corrections feed back to upstream sources?
- Is there a flag or version marking old data as superseded?
- On conflicting values, does the system reject, reconcile, or route to review?
- Who is accountable for fixing sources that repeatedly re-inject wrong data?

Never apply last-write-wins blindly if "written later" merely means an old file was uploaded later.

### 8.5. Caches and High-Impact Usage Paths

After source correction, a sensitive workflow might still read stale cache. Requirements must specify latency bounds and behavior when current versions cannot be verified.

Options include cache invalidation, reading the authoritative source for high-impact actions, or halting use of disputed fields past sync deadlines.

Distinguish between:

- Consumer received the event.
- Consumer store persisted the new version.
- All relevant read paths stopped serving the old value as current.

Achieving one does not prove the other two.

## 9. Historical Objects, Derived Data, and External Recipients

### 9.1. Historical Records Require Clear Semantics

If history is kept, display or handle it so authorized readers distinguish prior values, corrected errors, and currently effective values.

Do not tuck a note into an obscure screen while the wrong field continues driving search or decisions.

Data correction workflows must also never rewrite audits into alternate history. If an audit contains an error, handle it via linked supplemental events and separate permissions.

### 9.2. Derived Data Must Be Evaluated by Dependency

A report, cohort, or automated score may have been computed from inaccurate data.

Requirements must distinguish:

- Derived data that can be recomputed.
- Issued decisions requiring business re-evaluation.
- Historical records needing contextual annotation.
- Datasets or models not fixable via a routine row update.

Fixing an input does not prove prior reports, conclusions, or completed effects were corrected. When reprocessing is required, define dedicated owners, scope, and evidence.

Never promise that correcting one record automatically removes all influence from already trained models. Identify which data products are truly in scope and feasible handling methods for them.

### 9.3. External Recipients Need Separate Tracking States

If data was transferred externally, maintain a recipient inventory and workflow for fulfilling related obligations per applicable policy.

States should distinguish:

- Relevant recipients identified.
- Correction notice or request sent.
- Recipient acknowledged receipt.
- Recipient confirmed application within specific scope.
- Unverified, failed, or documented exception.

Never report "fixed everywhere" merely because a notification email went out. Where recipient systems lie outside direct control, disclose evidence limits and escalation paths.

Notices must also minimize data. Send only what the authorized party needs—never re-broadcast an entire flawed profile to describe a small change.

## 10. Backups, Restores, and Replays Must Not Resurrect Errors

### 10.1. Do Not Confuse Backups with Current Data

An old backup can hold pre-correction values. Define copy lifetimes, access permissions, and conditions for restoration.

If individual records inside backups cannot be edited, the architecture must reapply authoritative states before returning data to business flows. Never use technical backup immutability as an excuse to resume serving inaccurate data.

### 10.2. Restore to Isolated Staging and Reconcile

An illustrative workflow:

1. Restore backup into an isolated zone closed to live traffic.
2. Identify data cutoff, version, and any missing event gaps.
3. Load corrections and lifecycle state changes occurring after that cutoff.
4. Apply them respecting ordering and authority semantics.
5. Rebuild caches, indices, and projections from reconciled data.
6. Verify impacted fields and usage preconditions.
7. Reopen only scope with complete verification evidence.

If no reliable correction source exists, keep unverified status and follow failure policy. Never assume a restored snapshot holds the most accurate data simply because restoration succeeded.

### 10.3. Coordinating with Deletion and Retention

A record deleted under an active decision must not be recreated merely because an old correction event awaits replay.

Define precedence and ordering among updates, corrections, usage restrictions, and deletions. When object versions change or IDs are reused, old events must never mutate new objects by mistake.

Correction catalogs or anti-resurrection records must stay minimal, protected, and retained only as long as the committed recovery window. Never retain all old values forever for replay convenience.

Correcting an attribute also does not automatically extend retention for the entire profile. Any rule altering retention clocks must be specified separately with clear justification.

## 11. Auditing, Access Control, and Evidence

### 11.1. Process Auditing Differs from Storing Every Value

Useful metadata can include:

- Request ID, internal object ID, and tenant within permitted scope.
- Actor, verification method, and processing role.
- Evaluated field set, before and after versions.
- Decision, reason code, and effective policy.
- Receipt, decision, commit, and per-target confirmation timestamps.
- Failures, retries, unverified parts, and next owner.

Never log full old values, new values, or verification documents into general logs.

If detailed history is needed for accountability, keep it in a dedicated purpose-scoped store with appropriate access controls, encryption, and retention. Application audits can reference that store.

### 11.2. Hashing Does Not Automatically Make Evidence Non-Sensitive

A fingerprint of a value from a predictable domain can still enable matching or brute-force probing. Never assume hashing phone numbers or structured IDs removes identification risk.

Tracking IDs and request metadata can also link to an individual. They still require scope and retention controls.

### 11.3. Defining Sufficient Completion Evidence

Evidence chains should connect:

~~~text
Valid request
    -> authoritative decision
    -> source change and version
    -> required propagation scope
    -> confirmations across usage points
    -> final status and notification
~~~

"Database row updated" proves only one link in that chain.

If a consumer is disrupted, status must reflect the incomplete portion. Blocking reads can satisfy stopping use of wrong values during certain outages, yet does not prove the consumer serves accurate values.

## 12. Measurable Requirement Set for an Illustrative Scenario

### 12.1. Scope and Assumptions

Suppose a platform allows customers to request corrections to display name and mailing address in their current profile. This address is used by a document-delivery service; addresses on completed transactions are evaluated separately for historical meaning.

Direct scope covers the profile service, caches, search, and document-delivery service. External recipients are managed via a separate inventory.

Thresholds below are lesson assumptions:

- Verified and approved changes must persist at the source within 5 minutes of T_decided.
- Within 60 seconds after T_applied, new document-delivery decisions must no longer use the old address as current information.
- Within 15 minutes after T_applied, direct consumers must apply the new version per contract.
- On breaches, the request remains flagged failed or partial; never relabel complete to hide violations.

These thresholds do not replace privacy request deadlines established by applicable rules. Track both elapsed time from T_received and per-stage durations.

### 12.2. Requirements and Acceptance Criteria Matrix

| ID | Security Requirement | Acceptance Criteria |
| --- | --- | --- |
| DC-01 | Actors may affect only profiles, tenants, and field sets within their permissions or verified representation | Tampering with subject, tenant, or adding privileged fields edits nothing; no unauthorized value exposure |
| DC-02 | Verify request authority, validity, and source precedence prior to writing | Unapproved proposed values never appear as verified data |
| DC-03 | Every request carries a tracking ID, status, and distinct milestone timestamps | Intake, decision, commit, propagation, and completion are distinguishable; retries never reset receipt time |
| DC-04 | Approved in-scope changes commit durably within 5 minutes of T_decided | Reconcile decision, version, and source write timestamp; breaches record as violations |
| DC-05 | Concurrent updates never silently overwrite committed changes | Stale-version requests trigger conflict handling or explicit merge rules; no edited fields lost |
| DC-06 | Within 60 seconds of T_applied, new document-delivery decisions use accurate data or block if unverifiable | Warm caches, slow nodes, and previously queued jobs produce zero new sends using stale values past limit |
| DC-07 | Direct consumers apply the new version within 15 minutes of T_applied | Verified at consumer stores and read paths; blocked consumers still record incomplete updates |
| DC-08 | Duplicate, missing, or out-of-order events neither drop fields nor resurrect old values | Test cross-field patches, snapshots, and replays; version gaps trigger reconciliation |
| DC-09 | Periodic imports from legacy sources never silently overwrite corrected outcomes | Re-importing stale data triggers rejection, reconciliation, or authoritative decision—not automatic reversion |
| DC-10 | Every change records audits linking decision and version; general logs exclude full old/new values or proof | Trace actor and outcome without duplicating sensitive profile copies in broad-access logs |
| DC-11 | Restores and replays reapply corrections and lifecycle states prior to opening data | Pre-change snapshots never make wrong values current; old events never recreate deleted profiles |
| DC-12 | Recipient status and completion notices accurately match evidence | Sending notice is not reported as recipient fixed; unverified parts assign owners and follow-up paths |

DC-06 measures preventing misuse. DC-07 measures consumers actually receiving and serving new data. Read-blocking can help satisfy DC-06 during some faults without automatically satisfying DC-07.

### 12.3. Measurement Cutoff for High-Impact Actions

~~~text
T_applied:
    profile source durably commits new value and version

T_decision:
    document-delivery service decides which address to use

If T_decision >= T_applied + 60 seconds:
    use version satisfying current requirement
    or withhold send decision when unverifiable
~~~

Define clock sources, acceptable skew, and measurement precision. The 60-second bound must cover caches, queues, refresh schedules, and retry paths.

Documents already dispatched prior to cutoff are not automatically recalled by editing the profile. Handling prior impacts requires a separate business requirement with owner and evidence.

### 12.4. Traceable Specification Example

~~~yaml
requirement_id: DC-06
risk_id: TH-CORRECTION-04
risk: Documents continue going to the wrong address after profile correction
data_scope: Current mailing address in in-scope profile
trigger: New value durably persisted by authoritative source
start_marker: T_applied
maximum_effect_delay_seconds: 60
enforcement_scope:
  - All document-delivery decision nodes
  - Caches and data replicas used by those nodes
  - Queued jobs not yet having made a send decision
required_behavior:
  - Use data satisfying the effective correction version
  - Never use stale values as current information past the limit
failure_behavior: Withhold send decision if mandatory conditions cannot be verified
separate_requirements:
  - Per-consumer update and confirmation
  - Handling already-dispatched documents
  - Notification obligations for external recipients
verification:
  - Warm cache with stale version prior to edit
  - Verify decisions across all nodes past the limit
  - Update disruption must not bypass verification checks
evidence:
  - Source version and commit timestamp
  - Version used at decision point
  - Outcome, reason code, and minimized audit record
owner: Profile team, delivery team, and platform team
~~~

This is an illustrative specification, not a deployment config. Replace conceptual scope with concrete inventories and link to corresponding architecture, policies, and tests.

## 13. Risk-Based Verification Design

### 13.1. Test Data and Baseline Pre-Change Checks

Use synthetic data and suitable test tenants. Create profiles with known initial versions and values.

Before submitting a request, confirm read paths and consumers actually serve the baseline value. If an API already withheld data due to missing permissions, continuing to deny post-edit proves nothing about correction behavior.

A baseline case covers:

1. Read initial value from source and in-scope consumers.
2. Submit request as authorized actor.
3. Verify, decide, and log milestone timestamps.
4. Check value and version post-commit.
5. Observe consumers and high-impact usage paths.
6. Reconcile final status against per-location evidence.

### 13.2. Authorization and Verification

Test valid subject, another user, another tenant, unqualified representative, and unassigned staff.

Test status endpoints, evidence downloads, and admin paths—not solely the profile edit API.

Inject non-allowlisted fields like `verified` or `role` into requests. Ensure they remain unchanged even if the request contains valid edits too.

For login or recovery attributes, specifically test an actor controlling only the new channel. Verifying the new channel must never grant takeover access to the existing profile.

### 13.3. Concurrency and Idempotency

Test two edits to the same field and to different fields based on the same version.

Prove zero data loss and verify any merges obey explicit rules. Never assume cross-field updates always auto-merge safely; fields can share business invariants.

Simulate post-commit timeouts and retry the identical request. Outcomes must correlate to the original operation or return contracted conflicts, never creating two contradictory decisions.

### 13.4. Propagation and Out-of-Order Events

Include:

- Consumer with pre-warmed cache before correction.
- Duplicate event delivery.
- Two cross-field patches arriving out of order.
- Consumer missing an intermediate version.
- Stale snapshot arriving after a newer version.
- Periodic import containing pre-correction values.
- Consumer restart or catch-up after disruption.

Inspect both stored data and actual usage outcomes. A consumer updating its DB table while screens or jobs still read stale cache fails the full goal.

### 13.5. Failures, Recovery, and Replays

Inject faults between source commit and event emission, between consumer write and acknowledgment, and during reconciliation.

Status must reflect incomplete parts. Retries must not change object IDs or sever links to the original decision.

Restore a pre-correction snapshot into a verification environment. Confirm data opens only after reapplying authoritative newer states.

Combine with deleted-profile or changed-identity-generation tests to prove old correction events never affect the wrong target.

### 13.6. Historical Data and Derived Effects

Create a historical record with concrete meaning and inspect display post-correction. Authorized readers must distinguish history, error, and current value.

If reports or derived decisions are in scope, confirm re-evaluation tasks actually run and tag outputs with accurate input versions.

Never treat a single profile `UPDATE` as proof for the entire downstream chain.

### 13.7. Evidence Must Not Introduce New Leaks

Inspect logs, traces, notifications, and test reports to ensure full old values, new values, or verification files are not leaked outside permitted bounds.

Use test case IDs, versions, and sanitized results for reconciliation. Read permissions on test evidence and audits must also match sensitivity.

## 14. Operations and Completion Reporting Criteria

Metrics should reflect outcomes rather than raw request counts:

| Metric | Meaning |
| --- | --- |
| Time from intake to decision | Surfaces stalled requests or repeated handoffs |
| Time from decision to commit | Verifies source execution responsiveness |
| Per-consumer lag | Pinpoints slow caches, replicas, or downstream systems |
| Decisions using stale values past cutoff | Measures effectiveness violations at usage points |
| Partial requests and max age | Prevents indefinite pending states |
| Conflicts, retries, and version-gapped events | Detects consistency issues |
| Mismatches caused by imports or restores | Tracks stale-data resurrection risk |
| Unconfirmed recipients and unverified scope | Surfaces completion boundaries |

When committing to a maximum bound, p95 or averages do not prove every request passed. Track breaches and unobservable segments.

Completion notices must match confirmed scope: which fields changed, where applied, where handled differently, and which parts lie beyond direct verification.

Never say "updated everywhere" when the inventory fails to cover all recipients. Nor leave requests stuck in vague pending status when a refusal or exception decision actually occurred and warrants explanation per workflow.

## 15. Common Specification Mistakes

| Inadequate Statement | Risk | Clarification Needed |
| --- | --- | --- |
| Users can edit all their info | Alters privileged fields or affects others | Specify field sets, verification levels, and risk-based workflows |
| Knowing the new email authorizes changing account email | Account takeover | Separate account edit authority from proving control of new channel |
| Authenticated so no subject check needed | Edits someone else's data | Check object, tenant, and delegation relationships |
| PATCH success equals correction complete | Copies and consumers remain stale | Separate commit, propagation, effectiveness, and final status |
| Dropping lower-version events prevents overwrites | Can drop cross-field patches | Define snapshot, patch, ordering, and gap-reconciliation semantics |
| Latest update always wins | Stale imports arrive late | Rely on source precedence and meaningful versioning |
| Immutable history cannot be corrected | Wrong data keeps being used | Append linked corrections and fix current usage outcomes |
| Log before and after values for easy checks | Creates shadow sensitive store | Minimal auditing; detailed history has separate permissions and retention |
| Fixing profile fixes all prior decisions | Misses derived consequences | Specify re-evaluation jobs and accountable owners |
| Restore succeeded so data is usable | Resurrects old errors | Reapply corrections and lifecycle states before opening |
| Notified partner means partner fixed it | Claims exceed evidence | Track acknowledgment, application, and unverified scope |

A verifiable data correction requirement connects request authority, truth verification, controlled mutation, propagation scope, and effectiveness evidence. When these links are clearly specified, the system can prove inaccurate data stops being used as current information within committed bounds.
