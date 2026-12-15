# Review calendar

A **review calendar** in the **Governance** chapter of **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** is the governance schedule enabling an organization to **plan, trigger, assign ownership for, execute, evidence, and track outcomes of reviews** across how data is classified, collected, used, shared, masked, retained, deleted, and copied. A sound calendar is far more than a recurring meeting invite; it ensures every policy, data asset, processing purpose, safeguard, copy, and exception **gets revisited right when risk shifts**, backed by authorized approvers, fresh evidence, and post-review remediation tracking.

The scope of the entire module is: *designing data classification and minimization policies from inventory and sensitivity labeling through defining intended purposes and sharing scope; applying masking, collection limits, retention, deletion, and safeguarding logs, copies, and test data across the entire lifecycle*. Consequently, a review calendar must link **data inventory, sensitivity labels, purposes/recipients, field-level controls, retention schedules, disposal, logging/telemetry, backups, test artifacts, third parties, and AI pipelines**, rather than skimming a single “Data Protection Policy” once a year.

Synthetic example: a delivery platform holds an orders table, progress API, `DeliveryStatusChanged` topic, warehouse, Redis, support SaaS, DR archives, and a RAG support assistant. A quarterly cycle asks the data owner to confirm purposes and labels on recipient contact fields. Yet mid-quarter an API release begins returning `supportNote`, and a new vendor ingests raw CSV exports. Waiting strictly for **next quarter's calendar date** lets excess data flow for weeks undetected. A mature review calendar combines **periodic review cadences with immediate event-driven triggers** whenever risk changes.

> **Principle:** A review completes only when it covers **the right target, current policy/version, authorized reviewer, sufficiently fresh evidence, and auditable decisions**. “Invite sent”, “meeting held”, “owner clicked Complete”, “zero scanner alerts”, or “ticket closed” **never prove on their own** that data controls work properly.

All cadences, metrics, fields, roles, and timelines here are **learning examples**, not mandatory schedules or universal legal deadlines. In practice, rules from law, contracts, records schedules, incident workflows, data subject rights, operations, and staffing must be confirmed first by qualified internal authorities. **No additional `SPECIAL_NOTE` constraints were provided**, so this lesson introduces no extra assumptions.

## 1. Learning Objectives

After this lesson, learners can:

1. Define a review calendar, distinguishing **cadence**, **review window**, **due date**, **trigger**, **escalation**, **evidence**, and **remediation**.
2. Identify review targets along **inventory → classification → purpose → access/sharing → lifecycle → monitoring**.
3. Design cadences around **risk tiers, content volatility, environments, authoritative obligations, and observability** rather than one mechanical timer.
4. Pair **periodic reviews** with **event-driven reviews** for schema updates, label overrides, new recipients, retention/hold changes, vendor shifts, and incident findings.
5. Build RACI separating data owners, stewards, app/platform owners, security, privacy/records, vendor sponsors, and independent verifiers.
6. Specify review tasks carrying scope, population, `snapshotRef`, owners, evidence links, decisions, due dates, states, and next triggers.
7. Separate **review completed**, **control compliant**, **issue accepted with expiry**, **remediation verified**, and **unknown/unreviewed**.
8. Construct illustrative weekly/monthly/quarterly/annual portfolios while supporting **risk-specific overrides** and business-calendar/timezone rules.
9. Implement low-data models across **YAML, PostgreSQL SQL, JSON, Java/Spring Boot scheduling, Mermaid, and Prometheus**.
10. Track **on-time reviews, overdue items, coverage, evidence freshness, open findings, expiring exceptions, trigger-to-review lag, and orphaned owners**.
11. Write negative and positive tests covering calendars, timezones, idempotency, escalations, owner handovers, policy versions, and evidence access controls.
12. Apply handover checklists ensuring reviews yield **verifiable data-protection decisions** rather than empty meetings.

## 2. What Is a Review Calendar—and What Is It Not?

A **review calendar** sits inside the governance operating model: it translates policies and risks into **review obligations**, schedules tasks, assigns owners, gathers evidence, and records decisions. Related concepts:

| Concept | Core question | Caveat |
|---|---|---|
| Review cadence | How often must this be checked? | Driven by policy/impact, never guessed uniformly |
| Review window | During what interval is review permitted? | Tracks `openedAt`/`dueAt`/business calendar |
| Review task | Who must verify what? | Specific data scope bound to an assigned reviewer |
| Review trigger | What forces an early out-of-cycle review? | Schema, policy, vendor, or incident events |
| Evidence snapshot | Which version and timestamp does proof cover? | Never automatically counts as live state |
| Decision | Approve, require changes, reject, or escalate? | Authority + documented rationale |
| Remediation item | What must be fixed post-review? | Separate owner, due date, and verified closure |
| Risk acceptance | Who accepted an exception and until when? | Never equivalent to control passed |
| Effective review coverage | How much of the population was reviewed? | Requires an accurate denominator |
| Calendar health | Are schedulers and notifications running cleanly? | Healthy jobs != passing data safeguards |

### 2.1. Review Differs from Scanning

Scanners detect phone numbers appearing in logs; **review** evaluates whether processing is necessary and permitted under purpose, labels, and policy, assigning actions and owners. Healthy scanners never guarantee reviewers actually made decisions.

### 2.2. Review Differs from Audit

Independent audits assess evidence and control effectiveness at a higher bar. Periodic reviews are primarily first- and second-line owner activities generating auditable trails—never claim a review calendar replaces independent auditing.

### 2.3. Review Differs from Remediation

A data owner confirming an API over-shares raw fields means the review uncovered a gap. Remediation remains open until server projections, ACLs, logs, and copies meet acceptance criteria. Never close findings simply because the review meeting ended.

### 2.4. Reviews Must Not Live Solely Inside Calendar Invites

Outlook or Google Calendar invites cannot hold policy versions, approved scopes, evidence refs, decisions, hold states, or remediation trails. Maintain a **source-of-truth review register**, using calendar events strictly for reminders.

## 3. Why Organizations Need a Data Governance Review Calendar

A `Restricted` tag valid today turns wrong once producers add fields, owners rotate, purposes drift, vendors expand OAuth scopes, or restores pull back old data. Calendars help:

- **Prevent stale labels:** Invalidate labels when schemas, sources, or lineage change.
- **Stop purpose creep:** Catch operational datasets drifting into analytics or AI training unapproved.
- **Verify sharing permissions:** Check direct grants, public links, external sinks, and service accounts.
- **Enforce minimization:** Validate forms, APIs, events, and logs emit only essential fields.
- **Keep retention transparent:** Audit schedules, legal holds, deletion jobs, and restore gates.
- **Cover every copy:** Log sinks, CI bundles, warehouses, RAG indexes, partner downloads, backups.
- **Maintain accountability:** Keep stewards, owners, reviewers, and escalation paths active.
- **Retire exceptions:** Prevent perpetual waivers or allow-all shortcuts.
- **Drive real fixes:** Turn findings into owned, prioritized, tested remediation work.
- **Protect governance proof:** Guard access and retention across review artifacts themselves.

### 3.1. Mid-Cycle Exposure Risk

Quarterly calendars can easily miss a public CSV standing exposed for several hours. Therefore, **continuous control monitoring and event-driven triggers** must complement fixed cycles.

### 3.2. Too Many Reviews Cause Review Fatigue

Requiring manual daily sign-off on harmless `Public` docs breeds rubber-stamping. Risk-tiered cadences and batched reviews keep human attention focused—provided `High` and `Unknown` items never drop out of scope.

### 3.3. Too Few Reviews Cause Stale Evidence

Static documentation shifts slowly compared to dynamic API logs. Base cadence on churn rate, sensitivity, exposure surface, obligations, and automated control reliability.

## 4. Review Scope: Which Objects Carry a Schedule?

| Review category | Targets | Mandatory questions |
|---|---|---|
| Data inventory | Sources, assets, owners, lineage | Are new sources or uncataloged copies missing? |
| Classification | Dataset, field, and doc labels | Are labels accurate, trusted, and current? |
| Data purpose | Processes, use cases, purpose registers | Is the data still required for approved aims? |
| Collection | Forms, SDKs, API inputs | Are excess fields being ingested? |
| Processing | Jobs, SQL, feature pipelines | Are jobs reading or caching excess raw fields? |
| Sharing | API responses, exports, recipients | Are recipients and actions still authorized? |
| Access | RBAC/ABAC, direct grants, workloads | Do effective permissions fit least privilege? |
| Masking / redaction | UIs, APIs, field roles | Does plaintext leak in payloads, logs, or exports? |
| DLP | Policies, detectors, overrides | Do rules still cover active egress channels? |
| Logging / telemetry | App, gateway, APM, SIEM | Do attributes leak raw PII or tokens? |
| Copies / backups | Replicas, snapshots, archives | Are copy owners, ACLs, TTLs, and restores sound? |
| Development / test | CI fixtures, debug dumps, previews | Did unauthorized live data enter nonprod? |
| Retention | Record series, TTLs, holds | Do live schedules match actual disposition? |
| Deletion / correction | Subject requests, tombstones, propagation | Are copies verified, pending, held, or unknown? |
| Analytics / AI | Warehouse features, RAG, prompts | Are derived labels, ACLs, purposes, and vendors checked? |
| SaaS / vendors | External apps, DPAs, regions | Are recipients, scopes, and retention still approved? |
| Security operations | Findings, incidents, exceptions | Are items overdue, reopened, or regressing? |
| Monitoring health | Connectors, schema scanners, labels | Are dashboards hiding collection blind spots? |

### 4.1. Never Dump Everything into One Monolithic Review

Global classification taxonomies might review annually, dynamic API field contracts trigger on every schema change, backup restores follow DR drills, and vendor contracts align with renewals. Group them in one **calendar portfolio** rather than one bloated checklist.

### 4.2. Confidentiality Labels Do Not Cover Integrity, Availability, or Legal Duties

Confidentiality tiers never resolve integrity, availability, retention, residency, lawful basis, or contract rules automatically. Capture all applicable dimensions cleanly, marking `UNKNOWN` wherever evidence lacks.

### 4.3. Unobservable Sources Remain Inside the Population

A SaaS connector throwing HTTP 403 or an unscannable encrypted repo stays an explicit gap/unknown—never drop it from the denominator just to show 100% reviewed.

## 5. Review Granularity and Identity

Every review task must record **`reviewSubjectRef`**, subject type, environment, tenant/business scope, `policyRef` and version, data owner, review type, due window, and unique cycle/trigger ID.

| Granularity | Example | Why separate it |
|---|---|---|
| Policy | `CLASSIFICATION_POLICY_V3` | Approves baseline taxonomy and rules |
| System | Order Service prod | Overall service ownership and purpose |
| Dataset | `orders`, `customer_support` | Lineage of labels and retention |
| Field / profile | `recipientPhone` on status API | Field-level exposure boundaries |
| Copy | Backup v42, exported CSV | Distinct ACLs and disposal lifecycles |
| Flow / edge | Source → partner webhook | Specific recipient and purpose agreements |
| Control | `READ_RAW` authorization | Effective privilege checks |
| SaaS tenant | Helpdesk app + OAuth scopes | External copies and vendor permissions |
| Request cohort | Data subject request batch | Distinct statutory or contract clocks |
| Exception | Scoped public export waiver | Expiration and re-approval |
| Change event | Schema v5 adds `rawNote` | Immediate triggered evaluation |

### 5.1. Do Not Conflate Logical Assets with Physical Copies

One labeled dataset may spawn five copies across different regions and vendors. Dataset classification might need one task, while copy lifecycle review demands five scopes if ACLs and retention diverge.

### 5.2. Versioned Identity Prevents Misapplied Reviews

API v1 and v2 return distinct schemas. Reviewing v2 never clears v1 or lingering caches—pin exact `subjectRef` and `schemaVersion` so proof remains unambiguous.

### 5.3. Keep Raw Sensitive Values Out of Review Identifiers

Never embed `customerEmail`, phone numbers, tokens, or PII file paths inside calendar titles, event IDs, metric labels, or `ticketRef` keys. Use opaque identifiers linked to protected catalogs.

## 6. Cadence: Adapting Frequency to Risk, Volatility, and Obligations

No single frequency fits every domain. Illustrative model:

| Risk / change profile | Characteristics | Recommended review approach |
|---|---|---|
| High impact, exposed, fast-changing | Public APIs, sensitive exports | Event-triggered on change + frequent verification |
| High impact, relatively stable | Credentials, regulated archives, backups | Review on policy/access/restore changes + periodic checks |
| Medium impact, steady updates | Internal data products | Scheduled sampling + schema-change triggers |
| Low impact, static content | Stable public/internal reference docs | Longer periodic cadence + exception triggers |
| Unknown or unscannable | Unobservable vendor/encrypted stores | Owner triage + compensating controls + escalation |
| Statutory / contract deadline | Subject requests, legal holds | Authority-driven clocks, never arbitrary picks |
| Vendor contract renewal | SaaS DPAs, subprocessors | Pre-renewal and upon recipient shifts |
| Incident / regression | Data leaks, unauthorized downgrades | Immediate event-triggered triage |

### 6.1. State Explicitly How Periodic vs. Triggered Clocks Interact

A policy might assign `quarterly` periodic cadence for a steady source while enforcing immediate review on “new external recipient”. Generally enforce **whichever deadline arrives sooner** between periodic due dates and active high-severity triggers.

### 6.2. Frequency Does Not Replace Quality

Daily reviews fail if reviewers rubber-stamp “No change” without verifying live ACLs and payloads. Evidence quality and completion gates matter as much as cadence.

### 6.3. Automate Prep Work, Not Governance Approvals

Scanners assemble snapshots, diffs, populations, and candidate findings; **authorized humans or governed policy engines** issue formal decisions. Auto-closing reviews on “zero alerts” masks broken sensors.

## 7. Periodic vs. Event-Driven vs. Continuous Assurance

Three complementary mechanisms:

| Mechanism | Example | Role |
|---|---|---|
| **Periodic review** | Data owner reconfirms labels/purposes each cycle | Re-establishes baseline governance |
| **Event-driven review** | Schema adds field; vendor adds subprocessor | Catches mid-cycle shifts quickly |
| **Continuous assurance** | Monitors raw logs, public links, runtime auth | Detects active violations |
| **Incident response** | Public Restricted object or active token leak | Immediate containment without waiting |
| **Exception expiry review** | Temporary waiver nears expiration | Prevents silent permanence |
| **Post-change verification** | Follows label, access, or retention migrations | Confirms live data-plane enforcement |

### 7.1. Periodic Reviews Never Suffice for Critical Exposures

When a scanner spots `Restricted` data exposed publicly, trigger incident containment immediately per policy—use scheduled meetings later for root-cause lessons.

### 7.2. Event-Driven Triggers Demand Idempotency

Multiple bursts from one schema rollout must not spam hundreds of duplicate review tickets. Deduplicate via **`subjectRef + policyVersion + triggerType + eventEpisodeRef`** within a defined window while keeping raw occurrence logs.

### 7.3. Change Events Can Be Dropped

Webhooks fail, cloud auditing lags or disables, and vendors skip notices. Pair event listeners with **periodic reconciliation** and source-health alerts rather than assuming every event arrives cleanly.

## 8. Roles and RACI Inside the Review Calendar

| Role | Primary responsibilities | Boundaries |
|---|---|---|
| Accountable data owner | Approves purpose, classification, recipient context | Must not delete live records bypassing authority |
| Data steward | Maintains catalog, label lineage, review packets | Never downgrades `Restricted` labels outside policy |
| Application owner | Verifies API/DB/event/log paths and fixes code | Cannot self-declare new sharing purposes valid |
| IAM / platform owner | Enforces grants, ABAC, effective rights, backups, KMS | Cannot decide legal holds unilaterally |
| Security reviewer | Assesses risk, DLP, incident/control proof | Cannot hoard raw forensic payloads indefinitely |
| Privacy / records / legal | Governs retention, holds, rights, obligations (as applicable) | Does not provision application IAM grants |
| Vendor sponsor | Coordinates external recipients, contracts, copy tracking | Vendor “Accepted” != verified erased |
| QA / independent verifier | Validates acceptance tests and readbacks | Must not relax requirements just to pass |
| Governance coordinator | Runs portfolio schedule, escalation, and metrics | Never equates meeting completion with approval |
| Auditor | Performs independent scoped proof reviews | Never mutates review outcomes or history |

### 8.1. Every Task Needs Both an Accountable Owner and Assigned Reviewer

Orphaned tasks get abandoned during reorganizations. Resolve owners live from authoritative registries and enforce backup/escalation routing.

### 8.2. Risk-Based Separation of Duties

High-risk label downgrades, raw external exports, and hold changes require independent approvers. A developer merging a PR and clicking “Approved” on their own review fails SoD.

### 8.3. Vendors Never Replace Internal Accountable Sponsors

If a provider ignores deletion or retention inquiries, the internal sponsor must continue tracking, mark `Pending`/`Unknown`, and escalate—never closing tasks as “blocked externally”.

## 9. Review Lifecycle and State Machine

~~~mermaid
flowchart TD
    A["REVIEW_DUE / EVENT_TRIGGERED"] --> B["SCOPE_AND_OWNER_CONFIRMED"]
    B --> C["EVIDENCE_COLLECTING"]
    C --> D{"Evidence complete and current?"}
    D -->|No| E["BLOCKED_OR_PARTIAL"]
    E --> F["Escalate gap, owner and next action"]
    F --> C
    D -->|Yes| G["IN_REVIEW"]
    G --> H{"Decision"}
    H -->|Control matches policy| I["APPROVED_WITH_EVIDENCE"]
    H -->|Gap detected| J["REMEDIATION_REQUIRED"]
    H -->|Exception request| K["EXCEPTION_REVIEW"]
    K --> L["APPROVED_EXPIRING_EXCEPTION or REJECTED"]
    J --> M["Issue owner + due + verify gate"]
    M --> N["FOLLOW_UP_REVIEW"]
    N --> G
    I --> O["CYCLE_COMPLETED + NEXT_REVIEW_SCHEDULED"]
    L --> O
~~~

### 9.1. Review Status Differs from Control Status

A cycle can finish (`COMPLETE`) with `OPEN` findings when reviewers record valid decisions and assign owned remediation; yet the **underlying control stays non-compliant**. Keep “completed with actions” distinct from “approved compliant”.

### 9.2. Stale Evidence Still Fails

Last year's policy screenshot proves nothing about today's IAM policies, upgraded logging SDKs, or expanded OAuth tokens. Require source attribution, timestamps, tested scope, `policyVersion`, and freshness checks.

### 9.3. Completing Reviews While Remediation Runs

If reviewers record clear actions and owners, `REVIEW_COMPLETE_WITH_ACTIONS` can close the review phase while remediation tracks separately—paired with follow-up verification gates rather than dropping findings.

### 9.4. Due Differs from Overdue

Tasks sitting inside active review windows are `OPEN`/`IN_REVIEW`, turning `OVERDUE` strictly past `effectiveDueAt`. Honor business-day calendars and audited extension histories.

## 10. Review Task: Minimum Required Data

Whether triggered by weekly/monthly/quarterly cycles, asset onboarding, policy edits, or incidents, tasks must carry enough context for reviewers and auditors to reproduce outcomes cleanly:

| Field | Example | Meaning |
|---|---|---|
| `reviewTaskRef` | `REV-2026-EXAMPLE-042` | Opaque task identity |
| `reviewType` | `FIELD_LABEL_AND_PURPOSE` | Dimension under inspection |
| `subjectRef` / `subjectVersion` | `DATASET-ORDERS-V3` | Exact scoped version |
| `tenant` / `businessScopeRef` | `BUSINESS-UNIT-SCOPE` | Authorization boundary |
| `environment` | `production` | Keeps staging separate |
| `schedulePolicyRef` | `REVIEW-CALENDAR-V3` | Originating cadence/trigger policy |
| `triggerRef` / `triggerType` | `SCHEMA-CHANGE-EVT-17` | Reason task opened |
| `openedAt` / `dueAt` | ISO timestamp | Review window bounds |
| `lastCompletedAt` | timestamp or NULL | Historical trail |
| `accountableOwnerRef` | data owner role | Ultimate accountable party |
| `assignedReviewerRef` | assigned steward | Day-to-day executor |
| `independentApproverRef` | security reviewer | Risk-tiered independent check |
| `classification` / `riskTier` | Restricted / High | Prioritization tier |
| `purposeRef` / `recipientRef` | `VIEW_DELIVERY` / `CUSTOMER` | Necessary sharing bounds |
| `evidencePlanRef` | `PLAN-REV-42` | Facts required to conclude |
| `evidenceRefs` | Controlled references | Zero raw PII |
| `policyVersionRef` | `TAXONOMY-V5` | Ensures comparability |
| `decision` / `state` | `ACTION_REQUIRED` / `COMPLETE` | Explicit verdict |
| `findingRefs` | `FND-321` | Links to remediation items |
| `exceptionRef` / `holdRef` | where applicable | Never auto-marked compliant |
| `nextReviewAt` / `nextTrigger` | timestamp / event list | Continuity schedule |
| `calendarTimezone` | `Asia/Ho_Chi_Minh` | Display/recurrence rules |
| `auditEventRef` | `eventRef` | Traceability |

### 10.1. Keep Raw Identifiers Out of Review Calendars

Never write titles like “Review National ID 123…” or pack customer profiles into invite descriptions. Use safe `subjectRef` pointers to authorized catalogs.

### 10.2. Tasks Are Never Bare Yes/No Checkboxes

Supply context-tailored checklists, live evidence refs, limitations, classification rulings, finding categories, approvers, and remediation routes. “No changes” demands schema diffs and healthy scan proof—never a blank checkbox.

### 10.3. Multi-Tenancy and Delegated Reviewers

Stewards viewing aggregate portfolio metrics cannot automatically browse raw tenant evidence. Resolve permissions per verified identity; assignment never overrides data isolation.

## 11. Due-Date Calculation and Review Window Rules

Every review stems from a periodic rule or event trigger. Define cleanly:

- **Period anchor:** Prior verified completion, fixed calendar boundary, or policy effective date.
- **Window opens at:** Earliest timestamp reviewers may gather fresh evidence.
- **Effective due at:** Deadline computed under approved calendar and timezone rules.
- **Escalation at:** Notification/routing threshold before or past due per risk tier.
- **Max evidence age:** Freshness limit on snapshots independent of task open date.
- **Trigger effective date:** When an event was observed/confirmed (may trail `occurredAt`).
- **Exception expiry:** Date waivers expire without automatic renewal.

### 11.1. Fixed Cadence vs. Completion-Based Scheduling

Under fixed quarterly schedules, finishing Q1 late into Q2 must not push Q2 out indefinitely. Under “90 days from verified completion”, state that rule explicitly—the two models diverge sharply.

### 11.2. Calendar Days vs. Business Days

Five **calendar days** rarely match five **working days**. Account for weekends, DST, geographic calendars, and versioned official holiday lists—never hardcoding national holidays unless governed cleanly.

### 11.3. Store Timestamps as UTC Instants

Persist `occurredAt`, `openedAt`, and `dueAt` as UTC instants while storing `ZoneId` separately for recurrence rules and display. Moving a user's UI timezone should not silently extend deadlines unless policy says otherwise.

### 11.4. Prevent Boundary Double Execution

Schedulers ticking across `23:59`/`00:01`, DST jumps, or queue retries easily spawn duplicate tasks. Enforce deterministic schedule keys, unique DB constraints, and idempotent upserts.

### 11.5. Overdue Differs from Lacking Evidence

A task holding gathered evidence still turns `OVERDUE` once `effectiveDueAt` passes without an authorized decision. Conversely, full evidence alone never equals `APPROVED`.

## 12. Building Weekly, Monthly, Quarterly, and Annual Portfolios — Illustrative Model

This table **illustrates risk-tiered layering**, not fixed mandatory frequencies:

| Illustrative cadence | Review portfolio | Cycle-breaking triggers |
|---|---|---|
| Daily / near-real-time | Critical exposure alerts, connector health, expiring exceptions | Public links, exposed secrets, incidents |
| Weekly | Overdue high-risk findings, newly registered sources, API field drift | New restricted fields, error log leaks |
| Monthly | Privileged access reviews, DLP false-negative QA, log minimization spot-checks | New IAM grants, APM/SDK updates |
| Quarterly | Owner classification/purpose confirmations, external recipients, nonprod/CI copies | Schema, purpose, or vendor changes |
| Semi-annual | Data-map completeness, backup restore drills, high-impact AI flows | DR architecture or training-set shifts |
| Annual | Taxonomies, global minimization policy, retention schedules, vendor renewals | Law, contract, or policy revisions |
| Event-driven | Incidents, exceptions, deletions, holds, restores, vendors, schemas | Fires immediately upon event |

### 12.1. Read This Table Properly

“Quarterly” here belongs to a sample governance program—never imply `Restricted` datasets always wait three months. Higher risk or legal/contract clocks override slower cycles immediately.

### 12.2. Review Schedules Differ from Retention Job Schedules

Purge janitors may run nightly while governance reviews job adherence on a separate cadence. Whenever purges fail and expired records linger, raise findings immediately rather than waiting on quarterly meetings.

### 12.3. Buffer for External Dependencies

If a vendor takes 30 days to produce access audits, schedule evidence requests ahead of the due date with tracked reminders rather than holding empty review meetings awaiting data.

## 13. Reviewing Data Inventories and Data Maps

Inventory reviews inspect **planned/known sources, owners, environments, regions, sensitive classes, flows, vendors, copies, retention schedules, and scan reach**.

### 13.1. Checklist

- Are registered sources still live with accurate owners?
- Have shadow cloud accounts, buckets, SaaS OAuth apps, local exports, or nonprod clones appeared?
- Did producer → consumer streams gain extra recipients or derived tables?
- Did new tables, columns, JSON keys, topics, or DLQs emerge?
- Does the catalog track physical copies, backups, warehouses, test sets, and AI indexes?
- Are connectors scanning content deeply or metadata-only?
- Do 403/unreachable sources and API-limited vendors carry assigned owners?
- Do decommissioned sources still leave lingering retained copies?

### 13.2. Honest Snapshot Denominators

Compute coverage against the **authoritative planned population**, never merely healthy scanner outputs. Losing scan permissions never deletes a system from review scope.

### 13.3. Unknown Never Becomes Public

Buckets missing owners, labels, or scannability enter `Unknown`/`Partial` triage with follow-up actions—never tagged `Public` to close the calendar.

### 13.4. Review Outcomes

Conclude cleanly with `INVENTORY_VERIFIED_WITHIN_SCOPE`, `INVENTORY_GAP_REMEDIATION`, `SOURCE_NOT_IN_SCOPE_APPROVED`, or `NEEDS_AUTHORITY_REVIEW`—backed by scope and evidence, never claiming “all company data mapped” while shadow SaaS persists.

## 14. Reviewing Classification Labels and Inheritance Rules

Classification reviews verify **whether current labels stay accurate, who confirmed them, and whether proof postdates recent source/content changes**.

### 14.1. Label States to Separate

- `DIRECT_VERIFIED`: Owner or approved rule confirmed field/source directly.
- `INHERITED_VALID`: Propagated cleanly from trusted parent/rule/version.
- `AUTO_PROPOSED`: Classifier/ML suggested label awaiting required human sign-off.
- `STALE`: Source, schema, or policy updated post-verification.
- `CONFLICTED`: Source and downstream sink labels contradict.
- `UNKNOWN`/`UNSCANNABLE`: Missing reliable content inspection or provenance.
- `EXEMPT_APPROVED`: Bounded exception with expiry—never treated as verified.

### 14.2. Schema Updates Invalidate Prior Reviews

Adding `supportNote` to an already-Confidential table does not inherit clean confirmation automatically. Fire field-level classification, purpose, retention, and API/event projection reviews immediately.

### 14.3. Inheritance Is Not Content Scanning

Tagging a parent folder `Restricted` does not guarantee S3 copies, CSV exports, or RAG chunks retained tags. Audit propagation and conservative defaults directly rather than claiming blanket coverage from parent tags.

### 14.4. Declassification Demands Authority

Lowering `Restricted` to `Internal`/`Public` requires documented rationale, verified transformation evidence, owner sign-off, and independent approval per risk—never relying on zero regex matches alone.

### 14.5. C/I/A and Obligation Metadata

Validating confidentiality while Integrity, Availability, holds, retention, or purpose stay `Unknown` cannot pass as “fully classified”—record missing dimensions explicitly.

## 15. Reviewing Processing Purposes and Data Minimization

For every data product and use case, the data owner confirms **purpose**, actors, permitted operations, essential fields, collection methods, transforms, recipients, and retention.

### 15.1. Triggers Requiring Purpose Review

- Features adding birthdates, health data, or precise location.
- Operational datasets feeding new BI, marketing, or AI training flows.
- Support SDKs turning on full request/response body logging.
- New external partners subscribing to topics, webhooks, or exports.
- Shifts in retention clocks or legal/contract bases.
- Expanded tenant/user scopes or `READ_RAW`/`EXPORT` grants.

### 15.2. Avoid Abstract “All-Field” Reviews

Bind purposes to concrete endpoints, SQL projections, event contracts, log allowlists, and recipients. `recipientPhone` can be essential for active courier tasks yet excessive in customer status lookups.

### 15.3. Inspect Both Inputs and Outputs

Hiding a phone field in frontend React proves nothing about API collection; removing it from JSON DTOs proves nothing if repositories still run `SELECT *`. Audit across boundaries: client input, DB read, API output, event egress, telemetry, and copies.

### 15.4. Preserving Necessary Fields

Minimization must respect Integrity and Availability: stripping `currencyCode`, order status, or required audit refs breaks workflows and security trails. Target **exact required fields without excess**, not blind column deletion.

### 15.5. Keep Measures Granular

Track fields dropped, remaining excess, label coverage, raw exposure, copy disposal, and necessary-field completeness separately—never collapsing them into one opaque “privacy score”.

## 16. Reviewing Access, ABAC, Masking, and Exports

### 16.1. Verify Effective Access Beyond Written Policy

Trace group inheritance, resource ACLs, OAuth scopes, presigned URLs, cross-account IAM trusts, service principals, and SaaS local roles to establish **effective permissions** per actor, resource, and action—never just reading Terraform scripts.

### 16.2. Separate Field-Level Operations

Distinguish `READ_MASKED`, `REVEAL_RAW`, `COPY_RAW`, `EXPORT`, `UPDATE`, and `DELETE`. Support agents allowed masked phones must remain blocked from bulk CSV exports; calendars must audit sensitive operations directly.

### 16.3. UI Masking Is Insufficient

Check raw HTTP payloads, browser caches, previews, print/PDF/download routes, clipboard handlers, search typeahead, nested GraphQL queries, and error traces—CSS masking never hides plaintext over the wire.

### 16.4. Pair Positive and Negative Access Tests

Verify unauthorized identities receive denials **while** legitimate roles complete core tasks—never celebrating blanket `deny-all` controls that break business delivery.

### 16.5. Respect Scope Bounds on Evidence

One HTTP 403 test against user A on resource R in context C proves C alone—never guaranteeing all service roles, signed URLs, or exports stay secure. Document tested paths alongside untested surfaces.

## 17. Reviewing Internal Sharing, SaaS, and Third-Party Processors

Recipient reviews frequently slip because external copies and roles live outside core databases.

### 17.1. End-to-End Flow Review

Confirm source sensitivity, purpose, minimization, approved recipient, field allowlist, output format, region, processor contract clauses, retention, and onward transfers under qualified policy authority.

### 17.2. Mandatory Triggers

- New vendor or subprocessor added.
- OAuth scopes expanded or sharing links made public.
- Tenant, processing location, or storage region shifted.
- New export templates, Kafka consumers, or partner webhooks launched.
- Raw-field DLP overrides or exceptions granted.
- Changes to data-sharing contracts, purposes, or consent bases.

### 17.3. Downloaded Copies Survive Access Revocation

Killing an API link stops future pulls while leaving previously downloaded CSVs inside vendor environments. Track copy ledgers and disposal evidence—email replies saying “acknowledged” never equal `VERIFIED_DISPOSED`.

### 17.4. Missing Vendor APIs Never Prove Zero Data

Lacking vendor audit, export, or deletion APIs is an observability gap. Mark `Unknown`, keep the internal sponsor accountable, apply mitigations, and schedule escalation rather than omitting the vendor from scope.

## 18. Reviewing Retention, Legal Holds, and Deletion

Reviewing retention differs from cron disposal execution. Calendars connect approved retention schedules to live disposal outcomes, hold enforcement, and copy lifecycles.

### 18.1. Verification Points

- Does every record family hold an owner, purpose, `scheduleRef`, and valid legal/contract anchor?
- Are TTL jobs running cleanly without silent batch failures or skipped archives?
- Do active holds carry valid scope, approvers, and review schedules?
- Are data subject erasure or correction tasks sitting `Pending` or `Overdue`?
- Do source purges propagate across Redis, search, BI, event/DLQs, and vendors?
- Do immutable backups enforce approved retention, ACLs, and restore guards?
- Do restores and replays apply current deletion tombstones prior to reopening traffic?

### 18.2. Per-Copy Lifecycle Statuses

Track `VERIFIED_DISPOSED`, `VERIFIED_RESTRICTED`, `PENDING`, `FAILED`, `HELD`, `UNKNOWN`, and `NOT_APPLICABLE_APPROVED`. `HELD` reflects authorized preservation rather than deletion; `UNKNOWN` never marks verified.

### 18.3. Never Violate Holds to Finish Calendar Checklists

Wiping shared KMS keys or breaking immutable archives threatens legal preservation and Availability. Apply target-scoped restrictions and schedule cleanup properly once holds release.

### 18.4. Honor Dedicated Clocks for Rights and Statutory Duties

Subject requests and statutory windows follow authoritative laws and policies—never wait for quarterly review dates when shorter legal clocks apply.

## 19. Reviewing Logging, Test Data, AI, and Backups

### 19.1. Logging and Telemetry

Confirm app, gateway, APM, and SIEM feeds strip raw request bodies, `Authorization` headers, SQL binds, support notes, national IDs, and unapproved prompts. Use synthetic canaries and field allowlists—labeling a stream `Internal` never stops token leaks.

### 19.2. CI, Test, and Developer Copies

Inventory and schedule TTLs across test fixtures, CI screenshots, heap dumps, build archives, local exports, preview branches, and cloud workspaces. Any approved production-derived subset demands provenance, minimization, de-identification verification, tight ACLs, and guaranteed cleanup.

### 19.3. Backups and DR

Audit backup labels, IAM, KMS roles, immutability settings, snapshot retention, isolated restore tests, and deletion-ledger replay. Verify via isolated restore rehearsals rather than running destructive tests on live backups.

### 19.4. AI, RAG, and Derived Artifacts

Verify RAG chunks, vector embeddings, LLM prompts, tool outputs, inference logs, and training sets retain source lineage, active ACLs, approved purposes, recipient rules, retention, and derived classifications. Prompt instructions saying “never leak PII” never substitute for tool authz—and deleting raw CSVs never proves model weights forgot data.

### 19.5. Reviewing Monitoring Tools Themselves

Audit DLP rules, classifiers, OCR/NER pipelines, schema scanners, catalog connectors, and exporters for version currency, precision/recall QA, coverage, and uptime. Zero alerts from a dead scanner never signal safety.

## 20. Standard Evidence Package for a Review Cycle

Calendar invites merely announce meetings; **review evidence packages** substantiate decisions without dumping raw PII into tickets.

| Evidence group | Safe metadata examples | Safeguards |
|---|---|---|
| Identity & scope | `taskRef`, `subjectRef`, `sourceVersion`, `tenantScope` | Catalog RBAC/ABAC |
| Policy context | `taxonomyRef`, `purposeRef`, `retentionRuleRef` | Live registry versions |
| Scan health | `connectorRef`, `scanMode`, watermark, health status | Track unreachable/partial separately |
| Data classification | Label tier, provenance, `reviewedAt` | Trusted owners/classifiers |
| Field minimization | Approved allowlist, schema diff counts | Verified against live API/SQL |
| Effective access | Tested actor/action, pass/deny, `ACLRef` | Zero raw secrets |
| DLP / sharing | `ruleVersion`, recipient scope, hit counts | Omit matched sensitive values |
| Lifecycle | `copyRef`, `holdRef`, disposal status | Readback checks where supported |
| AI / analytics | Source labels, transform/`ACLRef` | Purpose and inference checks |
| Decision | `approverRef`, `decisionCode`, rationale, `occurredAt` | Append-only audit trail |
| Follow-up | `findingRef`, remediation owner, `duePolicyRef` | Independent closure checks |

### 20.1. Fresh Evidence Can Still Be Partial

Today's metadata scan cannot verify encrypted PDFs; passing API schema checks while ignoring error paths leaves coverage partial. Always document **inspection capability and known limits**.

### 20.2. Never Copy Raw Datasets to “Complete Evidence”

Field category counts, authorized source refs, and synthetic tests suffice for routine reviews. Where forensic inspection genuinely demands live excerpts, bind it to case authority, auditing, retention, and purge rules.

### 20.3. Reject Stale Proof

If snapshots ran before schema v6 shipped, v6 reviews cannot sign off on v5 scans. Enforce `sourceVersion`, `policyVersion`, `lastScanAt`, and invalidation triggers strictly.

### 20.4. Express Uncertainty Honestly

Use `APPROVED_WITHIN_VERIFIED_SCOPE`, `ACTION_REQUIRED`, `INSUFFICIENT_EVIDENCE`, or `EXCEPTION_REQUESTED`—avoid blanket “COMPLIANT” labels while flows or recipients remain uninspected.

## 21. Review Decisions and Completion Criteria

Standard completion bar:

1. **Scoped target:** Exact source, field, flow, version, environment, and recipient evaluated.
2. **Valid authority:** Assigned owner/reviewer executed decisions within charter.
3. **Current proof:** Data and control snapshots postdate the latest relevant change.
4. **Honest population:** Unknown, partial, and unreachable stores stay inside scope.
5. **Recorded verdict:** Explicit decision—approved, remediation, exception, or deferred—with rationale.
6. **Linked findings:** Concrete backlog items assigned owners, priorities, due rules, and verification criteria.
7. **Isolated exceptions:** Risk acceptances specify justification, scope, and expiry without calling themselves fixed.
8. **Preserved audit trail:** Actors, timestamps, rule versions, evidence refs, and transitions retained.
9. **Scheduled continuity:** Next periodic review date and event triggers armed.
10. **Zero raw leaks:** Review records exclude raw matched PII or secrets.

### 21.1. Completed with Findings

Reviews can reach `COMPLETED_WITH_ACTIONS` once authorized reviewers evaluate proof and assign fixes—yet the **underlying control stays `FAIL`/`OPEN_FINDING`**. Track completed reviews separately from compliant controls and verified fixes.

### 21.2. Deferral Is Not Approval

When a SaaS outage blocks evidence gathering, mark `BLOCKED`/`DEFERRED_BY_APPROVED_PROCESS` with owner and next step—never counting it as a verified pass.

### 21.3. Conditional Automated Attestations

Low-risk periodic cycles permitting automated attestations must verify healthy sources, unchanged policy/schema versions, and fresh snapshots—escalating to human review upon any gap rather than closing blindly on zero alerts.

## 22. Exceptions, Risk Acceptance, and the Review Calendar

Exceptions covering classification or processing require **expirations, review triggers, and qualified approvals**.

### 22.1. Mandatory Exception Fields

`exceptionRef`, `policyRef`, affected field/asset/recipient scope, justification, residual risk, compensating controls, `approverRef`, `approvedAt`, `expiresAt`, `nextReviewAt`, renewal bounds, and remediation plan.

### 22.2. Exemptions Never Change Inherent Classification

If a bucket stays unscannable under vendor limits, granting an exception does not turn its contents `Public` or verified. Record coverage blind spots and compensating safeguards.

### 22.3. Pre-Expiry Reminders

Send nudges ahead of `expiresAt`, route owner re-reviews, and escalate overdue waivers. Once expired, exceptions cease automatically—policy must explicitly block access or force authorized review.

### 22.4. Conditional Renewals

Where legal/contract terms allow extensions, re-verify risk, copies, controls, and fresh proof—never cloning tickets with infinite `expiresAt` values.

### 22.5. Legal Holds Are Not Licenses to Leak

Legal holds protect data from disposal without granting broad sharing rights. Keep reviewing access locks, restore gates, and post-release cleanup.

## 23. Policy Governance: Reviewing Rules Themselves, Not Just Assets

Review calendars must also inspect the **policies and rules generating tasks** so governance stays calibrated as threats and business lines evolve.

### 23.1. Policy Artifacts Requiring Versioned Review

- Sensitivity taxonomies and C/I/A criteria.
- Inheritance and override rules.
- Field minimization, masking, and output profiles.
- DLP matching, confidence thresholds, and overrides.
- Internal/external sharing and third-party approval standards.
- Access control PDP/PEP attributes and auth design.
- Retention/disposition schedules, holds, deletion, and restore gates.
- Logging, telemetry, and security audit allowlists.
- Backup/DR and test-data policies.
- AI training, retrieval, provider, and derived-data rules.
- Evidence retention and incident playbooks.
- Review cadence rules, scopes, and exception standards.

### 23.2. Taxonomy Revisions Must Cascade Downstream

If `Internal` changes meaning or a new regulated tier appears, owners reclassify impacted fields/assets, update DLP/ABAC/masking/retention bindings, and adjust sharing contracts immediately when effective—without waiting on annual cycles.

### 23.3. Version Pinning and Historical Context

Pin `policyVersion` and evaluator version on every task so auditors see why last year's decision differed from today's. Tightened requirements invalidate old evidence or trigger targeted re-reviews.

### 23.4. Reviewer Checklists Are Controls Too

Updating review criteria while forms serve cached checklist templates lets reviewers miss new export risks. Version `checklistVersion`, update training, and test template rollouts.

## 24. Linking Review Calendars to Remediation Backlogs

Findings trigger dedicated remediation workflows:

~~~mermaid
flowchart LR
    A["Review task"] --> B{"Finding?"}
    B -->|No| C["Decision + next periodic/event trigger"]
    B -->|Yes| D["Canonical remediation finding"]
    D --> E["Severity and accountable owner"]
    E --> F["Contain if active exposure"]
    F --> G["Source fix and historical copy scope"]
    G --> H["Runtime verification and independent review"]
    H --> I{"Acceptance criteria passed?"}
    I -->|No| E
    I -->|Yes| J["Verified remediation"]
    J --> K["Review recurrence and next cycle"]
    C --> K
~~~

### 24.1. Review Completion != Verified Remediation

`completedAt` precedes `verifiedAt`. Keep both metrics distinct; if a critical leak is contained while partner copies linger, remediation stays open carrying residual risk.

### 24.2. One-to-Many Findings

One dataset review may uncover over-broad API payloads, raw APM logging, and mislabeled backups—spawning three remediation tasks across three owners while keeping clear linkage to the parent review.

### 24.3. Tracking Recurrence Across Cycles

If a previously removed `Restricted` column reappears in a DTO, log a triggered regression keeping original `firstSeen` history rather than pretending it is a brand-new low-age finding.

### 24.4. Urgent Leaks Never Wait for Scheduled Meetings

Live exposures trigger incident containment immediately under policy regardless of future calendar dates. Continuous monitoring and on-call response backstop every schedule.

## 25. Visual Architecture of the Review Calendar Model

~~~mermaid
flowchart TD
    P["Approved schedule policies"] --> S["Periodic review planner"]
    T["Schema/purpose/recipient/incident events"] --> E["Event-driven trigger engine"]
    I["Data inventory and ownership registry"] --> S
    I --> E
    S --> Q["Durable review queue"]
    E --> Q
    Q --> R["Scope + owner resolution"]
    R --> X["Evidence plan and current snapshot"]
    X --> H{"Evidence sufficiently current?"}
    H -->|No| G["Coverage gap / blocker"]
    G --> Q
    H -->|Yes| A["Authorized reviewer and decision"]
    A --> D["Immutable decision record"]
    A --> F["Remediation or exception"]
    D --> N["Next review and reminders"]
    F --> N
    N --> S
    N --> E
    Q --> M["Health, overdue, coverage metrics"]
~~~

### 25.1. Queue DB as Source of Truth Over Invites

Treat the review database/queue as authoritative. Emails, `.ics` invites, Slack nudges, and BI tiles are read-only projections—deleting an invite never cancels or finishes a governance obligation.

### 25.2. Reconciling Against Authoritative Inventory

Whenever a new asset enters production without scheduled tasks, reconcilers diff expected obligations against live queues and flag missing tasks—rather than scheduling solely known prior subjects.

### 25.3. Monitoring Event Health

If message queues drop `schema-changed` events, periodic reconciliation catches `sourceVersion` drift. Monitor dropped messages, consumer lag, and dead subscriptions alongside calendar tasks.

## 26. Metadata-Only JSON Example for a Review Task

Illustrative internal task payload free of raw customer values:

~~~json
{
  "reviewTaskRef": "REV-DEMO-2026-001",
  "reviewType": "CLASSIFICATION_AND_PURPOSE",
  "reviewSubjectRef": "ORDER_STATUS_API-V3",
  "subjectKind": "api_response_profile",
  "environment": "production",
  "tenantScopeRef": "opaque-domain-scope",
  "ownerRoleRef": "order-domain-data-owner",
  "reviewerRoleRef": "data-steward",
  "approverRoleRef": "data-security-reviewer",
  "riskTier": "HIGH",
  "policyVersionRef": "GOVERNANCE-REVIEW-V3",
  "taxonomyVersionRef": "DATA-LABELS-V5",
  "purposeRef": "VIEW_DELIVERY_STATUS",
  "recipientRef": "AUTHORIZED_CUSTOMER",
  "trigger": {
    "kind": "SCHEMA_CHANGED",
    "eventRef": "SCHEMA-EVT-00077",
    "observedAt": "2026-11-30T08:10:00Z"
  },
  "openedAt": "2026-11-30T08:10:00Z",
  "effectiveDueAt": null,
  "duePolicyRef": "RISK_BASED_REVIEW_RULE_PENDING_RESOLUTION",
  "calendarTimezone": "Asia/Ho_Chi_Minh",
  "workflowState": "EVIDENCE_COLLECTING",
  "evidenceCoverage": "PARTIAL",
  "coverageLimitations": [
    "ERROR_PATH_NOT_SCANNED",
    "OLD_CLIENT_VERSION_NOT_REVIEWED"
  ],
  "evidenceRefs": [
    "CONTROLLED-CONTRACT-EVIDENCE-12"
  ],
  "findings": [],
  "decision": null,
  "nextAction": "RESOLVE_DUE_RULE_AND_COMPLETE_VARIANT_TESTS",
  "dataValueSamplesIncluded": false
}
~~~

### 26.1. `null` `effectiveDueAt` Signals a Governance Gap

Using `null` here illustrates an unresolved due rule—never indefinite High-risk immunity. Owners/platforms must resolve due rules per policy while active exposures route independently to incident response.

### 26.2. Scope Evidence Refs Tightly

Refs must never serve unauthenticated raw payloads. Gate detail views on actor, tenant, purpose, and action with auditing and retention—even schema paths carry sensitivity.

### 26.3. Prevent Reviewers from Overriding Policy Versions

If callers can submit lower `riskTier` or stale `taxonomyVersion` values to pass gates, reviews lose integrity. Resolve those server-side from authoritative registries, trusted identities, and verified sources.

## 27. Illustrative YAML Review Calendar Policy

This YAML captures **governance intent**, not live plug-and-play enforcement. Real usage demands adapters, approvals, versioning, security, monitoring, and testing.

~~~yaml
policy_id: DATA_PROTECTION_REVIEW_CALENDAR_EXAMPLE
version: 3
approval_state: illustrative_not_approved
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Governance
lesson: Review calendar

governance:
  owner_registry_ref: APPROVED_DATA_OWNER_REGISTRY
  inventory_registry_ref: TRUSTED_SOURCE_INVENTORY
  taxonomy_registry_ref: APPROVED_DATA_LABELS
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  retention_registry_ref: APPROVED_RETENTION_AND_HOLD
  legal_contract_deadline_source_ref: AUTHORIZED_OBLIGATIONS_REGISTRY
  independent_review_when_high_risk: true
  self_approval_for_high_risk: prohibited

review_subjects:
  - source_inventory
  - label_and_inheritance
  - purpose_and_necessary_field_profiles
  - access_masking_and_data_exports
  - dlp_detectors_and_overrides
  - log_telemetry_and_security_audit
  - data_retention_and_deletion
  - backups_and_restore_controls
  - development_test_and_ci_copies
  - saas_and_external_processors
  - analytics_ai_rag_context
  - monitoring_connectors_and_metrics
  - exceptions_and_accepted_risk

cadence:
  rule_registry_ref: APPROVED_RISK_TIER_CADENCE
  fixed_calendar_period_for_policy_reviews: supported
  last_verified_completion_based_for_some_controls: supported
  high_risk_change_trigger_overrides_periodic_wait: true
  no_global_default_legal_deadline: true
  timezone_ref: REVIEW_CALENDAR_TIMEZONE
  business_calendar_ref: APPROVED_WORKING_DAY_CALENDAR
  expired_exception: requires_authorized_action_not_auto_renew

triggers:
  - source_or_field_schema_changed
  - data_classification_downgraded
  - purpose_or_recipient_changed
  - new_external_vendor_or_oauth_scope
  - public_link_or_raw_sensitive_export
  - access_grant_or_role_changed
  - new_logging_apm_or_dlp_version
  - data_copied_to_nonproduction
  - retention_hold_or_deletion_rule_changed
  - restore_or_event_replay
  - new_ai_training_or_rag_index
  - incident_or_control_regression
  - owner_unavailable_or_departed
  - reviewer_exception_expired
  - scanner_unreachable_or_partial

workflow:
  review_task_requires_owner_scope_and_evidence_plan: true
  evidence_freshness_by_control_registry_ref: APPROVED_EVIDENCE_TTL
  review_completion_not_equal_remediation_verified: true
  blocked_or_partial_review_not_auto_approved: true
  complete_with_actions_is_distinct_from_control_pass: true
  approved_exceptions_require_scope_reason_and_expiry: true
  preserve_original_due_and_first_seen_history: true
  idempotency_key:
    - review_subject_ref
    - review_policy_version
    - cycle_or_event_episode_ref
    - review_type
  notification_does_not_change_review_state: true

evidence:
  no_raw_sensitive_value_in_calendar_or_notification: true
  controlled_evidence_ref_only: true
  source_scan_capability_and_watermark: required
  policy_and_subject_version: required
  review_decision_and_authorized_actor: required
  unknown_copy_or_source: explicit
  historical_copies_not_implicitly_deleted: true
  audit_and_retention_registry_ref: REVIEW_EVIDENCE_SCHEDULE

metrics:
  review_subject_coverage: required
  due_and_overdue_by_risk: required
  completed_with_actions: separate_from_compliant
  trigger_to_triage_latency: required
  evidence_freshness_and_partial: required
  orphaned_owner_and_expiring_exception: required
  reviewer_load_and_alert_health: required
  findings_to_verified_remediation: tracked_separately
~~~

### 27.1. Never Hardcode Frequencies from Illustrative YAML

`cadence.rule_registry_ref` points to authorized risk-tier rules rather than baking fixed day counts into prose. Missing policies open `POLICY_UNKNOWN` findings rather than inventing fake `dueAt` stamps.

### 27.2. Triggers Open Reviews—They Never Approve Changes

A `schema_changed` event opens a review task rather than auto-tagging fields `Public` or opening external sharing. Decisions flow strictly through trusted owners and controls.

### 27.3. Separate Approved Exceptions from Unresolved Risks

Time-bound exceptions track separately from compliant controls—they never erase risk or verify deletion/ACL parity. Schedule reviews right before expiry and upon context changes.

## 28. PostgreSQL: Storing Schedule Rules and Materialized Review Tasks

Implementations need immutable schedule rules, materialized tasks, and append-only event logs. This **PostgreSQL example** leaves composite tenant FKs, RLS/ABAC, outboxes, indexes, retention, and policy locks for full production design.

~~~sql
CREATE TABLE governance_review_rules (
    rule_ref               TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    review_type            TEXT NOT NULL,
    subject_type           TEXT NOT NULL,
    risk_tier              TEXT NOT NULL,
    cadence_kind           TEXT NOT NULL,
    recurrence_rule_ref    TEXT NOT NULL,
    calendar_timezone     TEXT NOT NULL,
    business_calendar_ref  TEXT,
    evidence_policy_ref    TEXT NOT NULL,
    approval_state         TEXT NOT NULL,
    policy_version_ref     TEXT NOT NULL,
    effective_from         TIMESTAMPTZ NOT NULL,
    effective_until        TIMESTAMPTZ,
    created_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE governance_review_tasks (
    task_ref               TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    rule_ref               TEXT NOT NULL,
    review_subject_ref     TEXT NOT NULL,
    subject_version_ref    TEXT NOT NULL,
    cycle_or_episode_ref   TEXT NOT NULL,
    trigger_type           TEXT NOT NULL,
    trigger_ref            TEXT,
    owner_role_ref         TEXT,
    reviewer_role_ref      TEXT,
    approver_role_ref      TEXT,
    risk_tier              TEXT NOT NULL,
    workflow_state         TEXT NOT NULL,
    decision_code          TEXT,
    evidence_coverage      TEXT NOT NULL,
    evidence_ref           TEXT,
    policy_version_ref     TEXT NOT NULL,
    opened_at              TIMESTAMPTZ NOT NULL,
    effective_due_at       TIMESTAMPTZ,
    reviewed_at            TIMESTAMPTZ,
    completed_at           TIMESTAMPTZ,
    next_review_at         TIMESTAMPTZ,
    updated_at             TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (rule_ref)
      REFERENCES governance_review_rules(rule_ref),
    UNIQUE (
      tenant_scope_ref, review_subject_ref,
      rule_ref, cycle_or_episode_ref, trigger_type
    )
);

CREATE TABLE governance_review_events (
    event_ref           TEXT PRIMARY KEY,
    task_ref            TEXT NOT NULL,
    tenant_scope_ref    TEXT NOT NULL,
    actor_ref           TEXT NOT NULL,
    previous_state      TEXT,
    new_state           TEXT NOT NULL,
    reason_code         TEXT NOT NULL,
    evidence_ref        TEXT,
    occurred_at         TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (task_ref)
      REFERENCES governance_review_tasks(task_ref)
);

CREATE TABLE governance_review_findings (
    finding_ref          TEXT PRIMARY KEY,
    task_ref             TEXT NOT NULL,
    tenant_scope_ref     TEXT NOT NULL,
    category             TEXT NOT NULL,
    risk_tier            TEXT NOT NULL,
    accountable_owner_ref TEXT,
    remediation_ref      TEXT,
    workflow_state       TEXT NOT NULL,
    evidence_ref         TEXT,
    detected_at          TIMESTAMPTZ NOT NULL
);
~~~

### 28.1. Idempotency and Concurrency

Unique keys stop duplicate tasks per episode, yet event bursts require careful episode identity modeling. Use atomic inserts, optimistic locking, and ensure scheduler retries never reset `dueAt`.

### 28.2. Multi-Tenancy Gaps in Simplified DDL

Plain FKs on `rule_ref`/`task_ref` alone cannot guard against cross-tenant mismatches if app logic glitches. Production enforces composite `(tenant_scope_ref, ...)` FKs, PostgreSQL RLS, and verified server tenant contexts.

### 28.3. Append-Only Audit Trails

Never overwrite prior decisions silently; append rows to `governance_review_events` recording actor, time, rationale, and proof while protecting audit retention.

### 28.4. Policy Migrations vs. Historical Records

When cadence tiers revise, keep historical rule records intact, flag active tasks needing re-baselining, and never rewrite past deadlines to conceal overdue items.

## 29. PostgreSQL: Due, Overdue, Ownership, and Review Coverage

Dashboards need visibility across **due tasks**, on-time completions, actions-required outcomes, `unknown`/`partial` proof, overdue counts, and unowned tasks. This query reflects materialized tasks only and **does not replace expected-obligation reconciliation**.

~~~sql
WITH scoped AS (
    SELECT
        task_ref,
        review_subject_ref,
        risk_tier,
        workflow_state,
        evidence_coverage,
        owner_role_ref,
        opened_at,
        effective_due_at,
        completed_at,
        decision_code
    FROM governance_review_tasks
    WHERE tenant_scope_ref = :authorized_tenant_scope_ref
      AND opened_at <= :snapshot_at
)
SELECT
    risk_tier,
    COUNT(*) AS generated_tasks,
    COUNT(*) FILTER (
      WHERE workflow_state IN (
        'REVIEW_DUE',
        'SCOPE_AND_OWNER_CONFIRMED',
        'EVIDENCE_COLLECTING',
        'IN_REVIEW',
        'BLOCKED_OR_PARTIAL',
        'REMEDIATION_REQUIRED'
      )
    ) AS active_tasks,
    COUNT(*) FILTER (
      WHERE owner_role_ref IS NULL
    ) AS unowned_tasks,
    COUNT(*) FILTER (
      WHERE effective_due_at IS NULL
    ) AS missing_due_rule_tasks,
    COUNT(*) FILTER (
      WHERE completed_at IS NULL
        AND effective_due_at < :snapshot_at
    ) AS overdue_tasks,
    COUNT(*) FILTER (
      WHERE completed_at IS NOT NULL
        AND effective_due_at IS NOT NULL
        AND completed_at <= effective_due_at
    ) AS completed_on_time_tasks,
    COUNT(*) FILTER (
      WHERE decision_code = 'ACTION_REQUIRED'
    ) AS action_required_tasks,
    COUNT(*) FILTER (
      WHERE evidence_coverage IN ('PARTIAL', 'UNKNOWN')
    ) AS incomplete_evidence_tasks
FROM scoped
GROUP BY risk_tier
ORDER BY risk_tier;
~~~

### 29.1. Timeliness Still Requires Fresh Evidence

Completing ahead of `dueAt` with stale proof fails quality. Gate on-time KPIs on **verified evidence freshness**, not timestamps alone.

### 29.2. Where Do Exceptions Sit?

Keep `RISK_ACCEPTED_WITH_EXPIRY` in its own risk register rather than counting it as compliant. Report owner, expiry, last decision, and active risk separately.

### 29.3. Zero Tasks Never Means Zero Obligations

Broken schedulers or incomplete asset catalogs yield zero rows; reconcile continuously against **expected obligations from authoritative registries** and health monitors.

### 29.4. Guard Against Unmapped Enum Drift

Adding a `WAITING_VENDOR` state without updating SQL filters silently drops backlog items. Enforce contract tests failing on unmapped statuses.

## 30. PostgreSQL: Detecting Missed Reviews Missing from the Calendar

Measuring **expected review coverage** catches scheduling failures that task-only queries miss. Assume an authorized view computed from live inventories and policies yields one row per expected review key:

~~~sql
-- Illustrative governed view populated from authoritative scope.
-- Columns: tenant_scope_ref, rule_ref, review_subject_ref,
-- subject_version_ref, cycle_or_episode_ref, trigger_type.
SELECT
    e.review_subject_ref,
    e.rule_ref,
    e.cycle_or_episode_ref,
    e.trigger_type
FROM governed_expected_review_obligations e
LEFT JOIN governance_review_tasks t
  ON t.tenant_scope_ref = e.tenant_scope_ref
 AND t.rule_ref = e.rule_ref
 AND t.review_subject_ref = e.review_subject_ref
 AND t.cycle_or_episode_ref = e.cycle_or_episode_ref
 AND t.trigger_type = e.trigger_type
WHERE e.tenant_scope_ref = :authorized_tenant_scope_ref
  AND t.task_ref IS NULL;
~~~

### 30.1. Expected Views Must Derive Externally from Tasks

Deriving expected obligations from already-created tasks hides every missed task. Source expectations strictly from inventories, policies, owners, and connector health.

### 30.2. Unreachable Sources Stay In Scope

When a SaaS integration hits 403, its review obligation persists as long as the system stays in service scope—open a coverage gap assigned to the platform owner instead of dropping it from metrics.

### 30.3. Policy Version Drift

Targets reviewed under an outdated taxonomy while a newer policy applies should diff `policyVersion`/`sourceVersion` and open fresh re-review obligations.

### 30.4. One Source Review Does Not Cover Physical Copies

If one dataset spawns four physical copies with distinct retention/ACLs, expected obligations should track copy-specific review tasks where risk demands it.

## 31. PostgreSQL: Review Decisions, Follow-Ups, and Exception States

Breaking down verdicts stops collapsing every “Complete” into compliant:

~~~sql
SELECT
    risk_tier,
    decision_code,
    evidence_coverage,
    COUNT(*) AS tasks
FROM governance_review_tasks
WHERE tenant_scope_ref = :authorized_tenant_scope_ref
  AND opened_at >= :window_start
  AND opened_at < :window_end
GROUP BY risk_tier, decision_code, evidence_coverage
ORDER BY risk_tier, decision_code, evidence_coverage;
~~~

### 31.1. Linking to Remediation Closure

Closing a review as `ACTION_REQUIRED` fixes nothing by itself; join findings through to verified technical remediation. ITSM tickets marked `DONE` without live readback remain `REMEDIATION_UNVERIFIED`.

### 31.2. Event-Sourced Metrics

Compute review latencies, handoffs, reopens, and renewals from append-only events so mutable rows never erase rework history.

### 31.3. Never Judge Reviewers on Throughput Alone

Rewarding “1,000 assets reviewed per day” encourages rubber-stamping. Track evidence freshness, finding precision, overdue high-risk backlogs, reopen rates, and real exposure reduction.

### 31.4. Deduplicate Findings Safely

One mislabeled source firing multiple alerts should consolidate via canonical `findingRef` without losing affected downstream copies or recipients.

## 32. Calendars and Timezones: Accurate Recurrence Semantics

### 32.1. UTC Instants Paired with Local Calendar Rules

Persist `dueAt` in UTC and `calendarTimezone` via IANA IDs. Under rules like “last business day of the owner's local month”, adding `Duration.ofDays(30)` breaks completely.

### 32.2. DST Transitions and Ambiguous Times

DST zones skip or repeat local clock hours. Rely on timezone-aware calendar libraries and explicit rules for gaps/overlaps rather than adding fixed millisecond intervals.

### 32.3. `Asia/Ho_Chi_Minh` Is Illustrative, Not a Global Hardcode

Systems operating internationally must store per-rule or per-owner approved calendar zones rather than hardcoding one regional timezone across global vendors.

### 32.4. Month-End Anchors

Monthly reviews set to “end of month” mean Feb 28/29, Apr 30, Jul 31—never blindly pinning day 31. Keep fixed annual/quarterly calendar anchors consistent when policy calls for fixed dates.

### 32.5. Holidays and SLAs

Working-day rules demand versioned authoritative holiday calendars; calendar-day clocks include weekends and holidays. Statutory deadlines follow strict statutory clock rules without casual holiday extensions.

### 32.6. Preserve History Whenever Due Dates Change

If policy amendments shift `dueAt`, retain `oldDueAt`, `newDueAt`, rationale, authority, `policyVersion`, and `effectiveAt` rather than silently rewriting history to clear overdue counts.

## 33. Spring Boot: Schedulers Materialize Obligations—They Never Self-Approve

A Spring Boot scheduler periodically materializes expected review tasks for human/policy workflows, never auto-marking controls compliant. Server-side planners supply due dates using approved calendars/timezones, backed by DB uniqueness and idempotency.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

record DueReviewObligation(
    String tenantScopeRef,
    String ruleRef,
    String reviewSubjectRef,
    String subjectVersionRef,
    String cycleOrEpisodeRef,
    String triggerType,
    Instant openedAt,
    Instant effectiveDueAt,
    String policyVersionRef
) {}

interface ApprovedReviewPlanner {
    // Reads approved scope, policy, owners and calendar rules.
    List<DueReviewObligation> findDueObligations(Instant at);
}

interface ReviewTaskWriter {
    // Must be idempotent by governed obligation identity,
    // transactional and safe across concurrent workers.
    boolean insertIfAbsent(DueReviewObligation obligation);
}

interface ReviewSchedulerAudit {
    void recordMaterialization(String category, long count);
}

@Component
public final class GovernanceReviewScheduler {
    private final ApprovedReviewPlanner planner;
    private final ReviewTaskWriter writer;
    private final ReviewSchedulerAudit audit;
    private final Clock clock;

    public GovernanceReviewScheduler(
        ApprovedReviewPlanner planner,
        ReviewTaskWriter writer,
        ReviewSchedulerAudit audit,
        Clock clock
    ) {
        this.planner = planner;
        this.writer = writer;
        this.audit = audit;
        this.clock = clock;
    }

    // Illustrative scan cadence only. The approved domain
    // calendar, not this cron expression, determines dueAt.
    @Scheduled(cron = "0 */15 * * * *", zone = "UTC")
    public void materializeDueReviews() {
        Instant now = clock.instant();
        long created = 0;
        for (DueReviewObligation obligation
                : planner.findDueObligations(now)) {
            if (writer.insertIfAbsent(obligation)) {
                created++;
            }
        }
        audit.recordMaterialization(
            "REVIEW_TASKS_CREATED", created
        );
    }
}
~~~

### 33.1. A 15-Minute Cron Does Not Mean Reviewing Every 15 Minutes

The cron merely polls for due obligations; business cadences live inside `ApprovedReviewPlanner`, while near-real-time exposures rely on event listeners.

### 33.2. Multi-Node Concurrency

Multiple app replicas running `@Scheduled` simultaneously will race. Enforce DB unique constraints paired with transactional insert-on-conflict or distributed locking.

### 33.3. Planners Never Invent Default Policies

If a risk-tier rule or owner is missing, open a governance gap and escalate rather than slipping in `now + 90 days` just to keep jobs green.

### 33.4. Transactional Outbox for Notifications

Creating tasks in PostgreSQL and sending invites/emails cross system boundaries. Pair inserts with transactional outboxes and retries so lost emails never drop tasks or mask errors.

### 33.5. Monitor Scheduler Health

If cron execution stalls, overdue task counts freeze falsely. Emit heartbeats, `lastSuccessAt`, and reconcile against expected schedules continuously.

## 34. Java: Policy Resolvers for Due Times—Avoid Hardcoding 90 Days

A classic anti-pattern:

~~~java
// Incorrect for risk- and calendar-driven governance:
// Instant nextDue = lastCompleted.plus(Duration.ofDays(90));
~~~

Instead, isolate due calculation behind explicit approved policy contracts:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.util.Optional;

record ReviewRuleContext(
    String ruleRef,
    String riskTier,
    String reviewType,
    String policyVersionRef,
    ZoneId timezoneId,
    String businessCalendarRef
) {}

record ReviewDueDecision(
    Instant windowOpensAt,
    Instant effectiveDueAt,
    String ruleVersionRef,
    String reasonCode
) {}

interface ApprovedReviewCalendarPolicy {
    ReviewDueDecision calculatePeriodicDue(
        ReviewRuleContext context,
        Instant policyPeriodAnchor
    );

    Optional<ReviewDueDecision> calculateTriggeredDue(
        ReviewRuleContext context,
        String eventCategory,
        Instant trustedEventAt
    );
}
~~~

### 34.1. Fixed Anchor vs. Last Completion

This interface intentionally leaves cadence semantics to the approved policy implementation, tested against exact calendar/timezone rules and appropriate anchor timestamps.

### 34.2. Triggered Reviews Never Silently Shift Fixed Periodic Anchors

Mid-quarter schema updates trigger immediate out-of-cycle reviews without pushing next quarter's fixed date back unless explicit policy specifies cycle resets.

### 34.3. Missing Rules Never Equal “Never Due”

If policy lookup lacks a valid calendar rule, raise an escalation gap rather than persisting `effectiveDueAt = null` and hiding overdue risk forever.

### 34.4. Resolve Context Server-Side

Pull `ReviewRuleContext` and `riskTier` strictly from trusted registries—never letting reviewers pass lower risk strings in API payloads for longer deadlines.

## 35. Event-Driven Triggers: Schema, Recipient, and Label Changes

Contract diffs, new IAM grants, DLP hits, subprocessors, backup restores, and policy revisions launch triggered reviews:

~~~json
{
  "eventRef": "GOVERNANCE-EVENT-2026-004",
  "eventType": "DATA_SCHEMA_CHANGED",
  "sourceRef": "order-service-production",
  "subjectRef": "ORDER_STATUS_RESPONSE-V3",
  "changeCategory": "NEW_UNREVIEWED_FIELD",
  "riskHint": "HIGH_REVIEW",
  "trustedObservedAt": "2026-11-30T08:10:00Z",
  "schemaVersionRef": "ORDER-STATUS-V3",
  "policyVersionRef": "MINIMIZATION-GOVERNANCE-V3",
  "evidenceRef": "CONTROLLED-SCHEMA-DIFF-004",
  "payloadContainsRawPersonalValues": false
}
~~~

### 35.1. Authenticate Event Provenance

Reject caller-supplied `riskTier=LOW` or fake `review_passed` flags. Verify producer identities, signatures/authz, and look up current classifications server-side.

### 35.2. Reconciliation Guards Against Dropped Events

Idempotency prevents duplicates yet misses dropped messages. Run periodic schema/inventory diffs alongside consumer-lag alerts.

### 35.3. Batching Related Release Changes Safely

Adding two sensitive columns in one release can map to one episode review—provided every affected `fieldRef` and checklist item stays tracked rather than blurring unrelated findings into one green stamp.

### 35.4. Enforce Incident Severity Floors

Exposed `Restricted` links or live credential leaks route straight to incident response immediately rather than sitting in next day's review queue.

## 36. Calendar Exports and Invites: Auxiliary Reminders Only

Calendar invites remind owners effectively, yet titles and bodies sync across phones and email servers. Strip raw IDs, sensitive findings, and signed evidence links cleanly.

Minimal **iCalendar (`.ics`) example** using opaque refs and illustrative UTC times:

~~~text
BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Example Data Governance//Review Calendar//EN
CALSCALE:GREGORIAN
BEGIN:VEVENT
UID:review-demo-2026-001@example.invalid
DTSTAMP:20261130T090000Z
DTSTART:20261202T020000Z
DTEND:20261202T023000Z
SUMMARY:Data Governance Review - controlled reference
DESCRIPTION:Review task REV-DEMO-2026-001. Open authorized workspace.
STATUS:CONFIRMED
END:VEVENT
END:VCALENDAR
~~~

### 36.1. `.ics` Is Not the Source of Truth

Declining or deleting a calendar invite never changes task states or `dueAt` inside the governance database. Link invites via versioned UIDs and log schedule edits cleanly.

### 36.2. Scrub `SUMMARY` and `DESCRIPTION`

Titles like “Purge patient X medical file” leak straight onto lock screens and mail logs. Stick to generic titles paired with access-controlled workspace refs.

### 36.3. UTC Export Times Do Not Mean Every Reviewer Lives in UTC

`.ics` writes interoperable UTC while client apps render local views; keep authoritative timezone and holiday recurrence math inside the backend policy engine rather than `.ics` `RRULE` hacks.

### 36.4. Protect Attendee Lists

Invite lists expose who administers sensitive datasets or incident cases. Invite strictly assigned reviewer roles and forbid public calendars or auto-forwarding.

## 37. Metrics: Measuring Coverage, Timeliness, and Evidence Quality

Measure governance via **metric contracts** pinning exact scopes, numerators, denominators, and freshness rather than meeting counts:

| Metric | Definition | Common pitfall |
|---|---|---|
| Expected review obligations | Eligible `subjects × rules × cycles` | Counting only already-created tasks |
| Task materialization coverage | Generated expected tasks / expected obligations | Hides failed schedulers |
| Review completion rate | Validly completed reviews / due reviews in window | Conflating approved vs. action-required |
| On-time completion | Reviews finished before `dueAt` / eligible due tasks | Gaming `dueAt` to look green |
| Overdue count | Uncompleted due tasks past `effectiveDueAt` | Counting `NULL` dueAt as on time |
| Evidence completeness | Current required proofs / applicable items | Equating HTTP 200 with full scan |
| Owner coverage | Eligible tasks holding active owners / total eligible | Omitting unowned assets |
| Trigger-to-triage latency | Trusted event detection to acknowledged review | Using late ingest time over occurrence |
| Findings rate | Reviews flagging confirmed issues / reviewed tasks | Skewed by fatigue or narrow scans |
| Remediation verified rate | Fixes verified live / actionable findings | Equating Jira Done with verified fix |
| Exception renewal age | Time since last authorized re-review | Auto-renewing via reminders |
| Source health | Healthy connectors / planned connectors | Counting 9/10 while missing huge stores |
| Policy freshness | Tasks reviewed under live `policyVersion` | Reusing stale taxonomy verdicts |
| Reviewer workload | Open tasks/owner by risk tier | Incentivizing fast rubber-stamping |
| Recurrence rate | Previously closed issues resurfacing | Creating new IDs to erase history |
| Unknown scope count | Planned items unobservable or unverified | Defaulting `Unknown` to `Public` |

### 37.1. Formal Completion Formula

Let $O_t$ denote the set of expected review obligations due at time $t$ within approved scope/policy, and $C_t \subseteq O_t$ the cycles **holding valid decisions, current evidence, and confirmed owners**. Then:

\[
ReviewCompletion(t)=\frac{|C_t|}{|O_t|}.
\]

If $|O_t| = 0$, report **N/A**—never 100%. Whenever source discovery remains incomplete, percentages describe solely known planned scope and must accompany source coverage and `unknown` counts.

### 37.2. Completed-with-Findings vs. Compliant

Cycles marked `ACTION_REQUIRED` with open remediation may count inside $C_t$ if the contract tracks *completed reviews*, yet **never enter compliant-control numerators**. Publish both ratios separately.

### 37.3. Aggregate Completion Masks Severity

Completing 100 Low reviews while leaving 1 Critical public exposure unreviewed yields 99% completion with severe live exposure. Surface counts per risk tier, oldest critical overdue age, and active incident triggers.

### 37.4. Annotate Metrics with Timestamps and Policy Versions

Shifting cadence from quarterly to monthly enlarges denominators without performance drops. Display policy/scope change markers for apples-to-apples comparisons.

## 38. Prometheus: Safe Aggregate Metrics Free of Raw Identifiers

Expose only bounded low-cardinality labels: `review_type`, `environment`, `risk_tier`, `status`, and `source_type`. Exclude `fieldRef`, customer IDs, `ticketRef`, PII paths, and reviewer emails.

~~~text
governance_review_expected{environment="production",risk_tier="high"} 120
governance_review_completed{environment="production",risk_tier="high"} 105
governance_review_overdue{environment="production",risk_tier="high"} 7
governance_review_missing_owner{environment="production",risk_tier="high"} 3
governance_review_insufficient_evidence{environment="production",risk_tier="high"} 9
governance_review_completed_with_findings{environment="production",risk_tier="high"} 18
governance_review_source_health{environment="production",source_type="saas",status="unreachable"} 1
governance_review_snapshot_timestamp_seconds{environment="production"} 1796040000
~~~

### 38.1. Review Completion Ratio

~~~promql
sum by (environment, risk_tier) (
  governance_review_completed
)
/
sum by (environment, risk_tier) (
  governance_review_expected
)
~~~

Both gauges must reflect the **exact same atomic snapshot** so ratios never divide mismatched cycles across scrapes.

### 38.2. Detecting Stale Snapshots

~~~promql
time() -
governance_review_snapshot_timestamp_seconds{
  environment="production"
}
~~~

Set stale alert thresholds around operational SLOs rather than treating arbitrary second counts as statutory norms.

### 38.3. On-Time vs. Pending Requires History, Not Two Snapshot Gauges

Historical timeliness requires append-only task/event ledgers plus calendar rules—never compute “on-time rate” by subtracting current `overdue` from `completed`.

### 38.4. Missing Series != Zero Overdue

Broken exporters erase time series without fixing overdue tasks. Alert on missing exporters, stale snapshots, dropped feeds, and reconciliation diffs.

### 38.5. Never Apply `rate()` to Snapshot Gauges

`governance_review_completed` drops whenever scopes or policy versions shift, breaking monotonic counter assumptions. Track completions/sec using dedicated event counters.

## 39. Governance Dashboards and Role-Based Queues

### 39.1. Executive / Leadership View

- Reviews due, completed, and on-time by risk tier and domain.
- Unreviewed/overdue high-impact items and unknown subjects.
- Breakdown across approved, actions-required, exceptions, and insufficient proof.
- Open remediation/incidents and verified fixes—never merged with meeting attendance.
- Vendor, copy, retention, hold, and expiring-waiver pipelines.
- Health/coverage of scanners, discovery, and event pipelines.

### 39.2. Data Owner Work Queue

- `SubjectRef`, review type, policy version, `dueAt`, `lastReviewedAt`, priority/risk.
- Applicable checklists, missing proofs, reviewers/approvers, next actions.
- Linked fields, recipients, and copies inside access-controlled catalogs.
- Blocked vendor replies, dependencies, and expiring exceptions.
- Open findings, remediation owners, and upcoming triggered reviews.
- Attestation/sign-off controls limited cleanly to authorized scope.

### 39.3. Security / Privacy / Records View

- Label downgrades, public sensitive links, out-of-purpose raw sharing.
- Overdue data subject requests, retention backlogs, and legal holds.
- New vendors/subprocessors and RAG/AI prompt/index flows.
- Elevated grants, DLP rules/overrides, log and test-data copies.
- High-risk gaps and missing runtime enforcement verification.

### 39.4. Data Quality / Operations View

- Unowned sources, missing cadence rules, stale checklist templates.
- Scheduler heartbeats, queue lags, idempotent write errors, missed triggers.
- Scan reach, pagination drops, connector 403/429s.
- Orphaned tasks lacking expected-obligation entries.
- Stale evidence reused under newer policies.
- Cardinality, storage, and PII hygiene inside calendar tables.

### 39.5. Authorize Dashboard Exports Separately

Read-only dashboard viewers must not bulk-export lists of sensitive assets, vendors, security gaps, or proof refs. Gate `EXPORT_REPORT` actions with auditing and minimization.

## 40. Review Scheduler Test Strategy

Verify both **task generation** and **workflow state transitions/approvals**, guarding specifically against false-green states when schedulers or connectors fail.

### 40.1. Unit Tests for Cadence Resolvers

- Monthly/quarterly fixed anchors, month-ends, and leap years.
- Calendar days vs. business days against versioned holiday calendars.
- DST gaps/overlaps preserving exact UTC instants.
- Window opens, effective due dates, and tier escalations.
- Missing cadence rules yielding `POLICY_UNKNOWN` rather than defaulting 90 days.
- Mid-cycle schema changes spawning independent triggered tasks.
- Triggered reviews leaving fixed periodic cycles intact.
- Expiring waivers firing reviews/escalations instead of auto-renewing.
- Audited due extensions preserving `oldDueAt`.
- Policy version upgrades triggering scoped re-evaluation.

### 40.2. Persistence and Concurrency Integration Tests

- Multi-node scheduler runs produce zero duplicate tasks.
- Duplicate/replayed schema events deduplicate cleanly per episode.
- DB transactions roll back cleanly if outbox/audit writes fail.
- Email/invite failures preserve materialized DB tasks and retry delivery.
- Reclassifying assets Low → High updates schedules cleanly.
- Departed/missing owners escalate rather than assigning randomly.
- Tenant A cannot view or modify tenant B tasks/evidence.
- Append-only audit events verify actor and authority bounds.
- Unknown status enums fail contract tests rather than slipping out of metrics.
- Expected-obligation diffs catch missed scheduled sources.
- Decommissioned sources retaining copies stay under copy review.

### 40.3. Runtime / Integration Evidence Checks

- API field reviewers see accurate schemas, purposes, and versions.
- Positive and negative checks verify IAM grants and effective rights.
- Synthetic PII/secret canaries stay out of logs and calendar invites.
- 403/429 or truncated vendor pagination resolves to `PARTIAL`/`INSUFFICIENT_EVIDENCE`.
- Backup restore rehearsals enforce deletion/correction reconciliation.
- Vendor HTTP 202 stays `PENDING` rather than `VERIFIED_DISPOSED`.
- Stale scans fail compliance sign-offs on newer schemas.
- Broken endpoints fail positive functionality assertions rather than passing minimization.
- `COMPLETED_WITH_ACTIONS` never counts as compliant controls.

### 40.4. Strictly Synthetic Data

Test suites use mock `subjectRefs`, synthetic tenants, fake token canaries, and stub vendor endpoints—never pushing production PII into CI logs, invites, or screenshots.

## 41. JUnit: Idempotent Scheduler Retries

Using section 33 interfaces, an in-memory store validates scheduler retry idempotency—remembering production still relies on real DB unique constraints and transactions.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

public class GovernanceReviewSchedulerTest {

    @Test
    void runningSchedulerTwiceDoesNotDuplicateObligation() {
        Instant now = Instant.parse("2026-11-30T09:00:00Z");
        DueReviewObligation due = new DueReviewObligation(
            "tenant-synthetic",
            "review-rule-synthetic",
            "subject-synthetic",
            "v3",
            "cycle-synthetic-2026-q4",
            "PERIODIC",
            now.minusSeconds(100),
            now.plusSeconds(86400),
            "governance-policy-v3"
        );

        ApprovedReviewPlanner planner = at -> List.of(due);

        Set<String> taskKeys = new HashSet<>();
        ReviewTaskWriter writer = obligation ->
            taskKeys.add(
                obligation.tenantScopeRef() + ":"
                + obligation.ruleRef() + ":"
                + obligation.reviewSubjectRef() + ":"
                + obligation.cycleOrEpisodeRef() + ":"
                + obligation.triggerType()
            );

        List<Long> createdCounts = new java.util.ArrayList<>();
        ReviewSchedulerAudit audit = (category, count) -> {
            if ("REVIEW_TASKS_CREATED".equals(category)) {
                createdCounts.add(count);
            }
        };

        var scheduler = new GovernanceReviewScheduler(
            planner, writer, audit,
            Clock.fixed(now, ZoneOffset.UTC)
        );

        scheduler.materializeDueReviews();
        scheduler.materializeDueReviews();

        assertEquals(1, taskKeys.size());
        assertEquals(List.of(1L, 0L), createdCounts);
    }
}
~~~

### 41.1. In-Memory Sets Do Not Replace Database Constraints

`HashSet` unit tests omit multi-node races. Real services need unique DB keys, transactional insert-on-conflict, and outbox idempotency.

### 41.2. Test Policy Resolvers Independently

This test verifies wiring between planner and writer without testing calendar date math or proof adequacy. Pair it with dedicated resolver suites covering timezones, holidays, boundaries, and expiries.

### 41.3. Keep Synthetic Fixtures Separate from Live Policy

`review-rule-synthetic` and Q4 keys are unit fixtures, making no claim about statutory quarterly schedules or universal 1-day SLAs.

## 42. Review Calendar Test Matrix

| Scenario | Expected outcome |
|---|---|
| Valid periodic rule, eligible asset | Single task with cycle key created |
| Scheduler runs twice in same cycle | Zero duplicates |
| Two nodes materialize simultaneously | DB uniqueness/transaction guards cleanly |
| Source scanner hits 403 | Coverage gap logged; no auto-approval |
| SaaS API returns first page only | Marked `PARTIAL`, never full evidence |
| Catalog asset missing owner | Escalates owner discovery |
| Unknown risk tier | Conservative review; never defaults `Low` |
| Source label shifts post-review | Triggers re-review and invalidates stale proof |
| New API column outside allowlist | Fires purpose/field review |
| Nested raw GraphQL field exposed | Triggers control review and tests |
| New partner webhook added | Triggers recipient, purpose, flow review |
| Vendor introduces new subprocessor | Triggers vendor governance review |
| OAuth app widens scopes | Fires sharing and access review |
| Public link exposes `Restricted` asset | Incident escalation immediately—never waits |
| Live token printed to APM logs | Incident and rotation workflow fires |
| Encrypted/unsupported file format | Incomplete proof assigned an owner |
| Taxonomy upgrades version | Re-reviews impacted assets |
| Review attaches last year's scan | Fails freshness validation |
| Source v2 reviewed while v1 runs live | Keeps v1 coverage gap visible |
| Parent tagged, child copy strips tag | Flags propagation defect |
| DLP detector misses canary test | Tunes rules and flags blind spot |
| Unauthorized label downgrade | Blocks and escalates |
| Approved declassification with proof | Records scoped decision cleanly |
| Data owner departs company | Reassigns via authoritative directory |
| Reviewer approves own high-risk exception | Blocked by SoD |
| Risk acceptance omits expiration | Rejected by policy gate |
| Exception hits expiry | Re-reviews rather than auto-renewing |
| Active legal hold | Preserves narrowly, locks use, blocks purge |
| Hold releases | Triggers disposition re-evaluation |
| Primary row wiped while DLQ holds raw payload | Keeps copy review open |
| DR restore revives deleted rows | Restore gate blocks and catches error |
| Vendor replies HTTP 202 to delete | Stays `Pending`, not `Verified` |
| Partner copies remain unobservable | Marked `Unknown` with sponsor follow-up |
| Dashboard queries unauthorized tenant | RBAC/ABAC denies |
| Invite subject leaks customer ID | Flagged as calendar data leak |
| Proof URL acts as bearer secret | Flagged as access-control defect |
| Invite email fails to send | DB task survives; notification retries |
| Dropped schema event in broker | Periodic reconciliation flags drift |
| Scheduler misses heartbeat | Fires monitoring health alert |
| Required rule yields `null` `dueAt` | Logs missing-rule gap |
| Reviewer pushes `dueAt` unauthorized | Audited and blocked |
| Business days vs. calendar days | Computes distinct dates accurately |
| Leap-year February cycle | Handles Feb 29 / month-end properly |
| DST spring-forward gap | Preserves exact UTC trigger time |
| DST fall-back overlap | Prevents duplicate cycle creation |
| Finished on time with stale scans | Fails completion check |
| Finished with open findings | Marked `completed-with-actions`, not compliant |
| Jira closed without live readback | Remediation stays unverified |
| Healthy scans miss unregistered asset | Obligation diff catches gap |
| Zero expected tasks denominator | Displays `N/A`, never 100% |
| Onboarding new SaaS lowers rate | Scope annotation explains denominator growth |
| Waiver expires mid-blocked vendor audit | Escalates instead of auto-extending |
| 1 Critical overdue vs. 99 Low on time | Priority queue highlights Critical loudly |
| Removing sensitive field breaks valid API | Positive functionality test catches break |
| New RAG index lacks source ACL | Fires AI lineage/access review |
| AI training reads support notes | Triggers purpose/recipient review |
| Production dump spotted in CI fixtures | Triggers nonprod governance review |
| Upgraded logging SDK captures bodies | Fires event-driven log audit |
| Backup snapshot ACL widens | Fires access/restore review |
| Dynamic map fields unsupported by scanner | Marks `UNKNOWN` paths rather than verified |
| Retry overwrites prior review verdict | Fails audit integrity check |
| Reviewer clicks Complete inside calendar app | Rejects sign-off lacking register evidence |

### 42.1. Pin Test Scope and Identities

Record `policyVersion`, `subjectRef`, environment, synthetic principal, expected state, and evidence type—never embedding real phone numbers, secrets, or live support text inside test reports.

### 42.2. Never Pass Unobservable Sources

A verification query yielding zero rows due to permission denials proves nothing. Healthy source-access checks remain a prerequisite to valid proof.

### 42.3. Permitted Workflows Must Keep Working

A review culminating in “block every external export” can violate valid contractual obligations. Verify both permitted business paths and blocked improper paths.

## 43. Runbook: Handling Overdue Tasks or Stale Evidence

1. **Identify type:** Periodic, triggered, waiver-expiry, or incident-driven; gather `taskRef`, `riskTier`, purpose, `ruleVersion`, and `due`.
2. **Verify source & owner:** Is the system still active? Did the owner depart? Did connectors lose permissions? Mark `UNKNOWN` rather than closing blindly.
3. **Verify due math:** Confirm timezone, holiday calendar, anchor date, rule shifts, and approved extensions—never editing `firstDueAt` unlogged.
4. **Assess live risk:** Public `Restricted` links, exposed secrets, unlawful processing, or broken holds escalate to incidents immediately.
5. **Gather fresh proof:** Current schemas, labels, fields, effective IAM, copy/hold states—noting scan reach and timestamps.
6. **Triage missing proof:** On 403/truncation/vendor delays, assign platform/vendor sponsors, deadlines, and interim mitigations.
7. **Route reviewers/approvers:** Engage owners, stewards, security, records, and independent approvers per risk tier.
8. **Conduct review:** Validate necessity, sharing, controls, lifecycles, copies, and positive functional tests.
9. **Record verdict:** Approved with proof, actions required, exception review, or insufficient proof—with actor, timestamp, and policy version.
10. **Spawn/update findings:** Assign owners, severities, due rules, acceptance bars, and per-copy actions separately from review status.
11. **Follow through:** Verify source readbacks post-fix, independent closure sign-off, and armed regression triggers.
12. **Restore calendar health:** Fix missing owners, dead connectors, or scheduler bugs and re-run reconciliation.
13. **Report honestly:** Surface overdue age, critical gaps, unknowns, next due dates, and residual risks—never claiming “data protected” just because tasks finished.

### 43.1. Respect Authoritative Due Dates

`dueAt` flows from governed policy. Tweaking `dueAt` just to clear SLA dashboards without charter authority falsifies reporting; statutory and contractual deadlines always override meeting convenience.

### 43.2. Calendar Outages Are Independent Blind Spots

Stopped schedulers yield `overdueCount=0`. Maintain heartbeats, expected-task reconciliation, and dead-feed alarms.

### 43.3. Never Mail Raw Data During Reviews

Share opaque `subjectRef` tags and gated workspace links—never raw API payloads, customer CSVs, or tokens—protecting evidence repositories with minimization and retention too.

## 44. Case Study: Review Calendar for a Delivery Platform

### 44.1. Architecture and Data Elements

A synthetic platform runs Order Service (Spring Boot), PostgreSQL, Redis, Kafka, Data Warehouse, Support SaaS, Partner Webhooks, API Gateway/APM, Backup Vault, CI pipelines, and a RAG support assistant.

Illustrative data elements:

| Data element | Illustrative label | Purpose and controls |
|---|---|---|
| `orderRef` / status / ETA | Internal / linkable | Customer view scoped by ownership |
| `recipientPhone` / address | Confidential | Courier tasks; masked in support UI |
| `paymentCredentialRef` | Restricted | Payment flow only; zero raw exports |
| `supportNote` | Unknown / unstructured | Owner review; excluded from logs/AI |
| `internalRiskScore` | Derived / sensitive | Restricted purpose and recipients |
| `customerEmail` | Confidential | Approved notification channels |
| Raw tokens / headers | Secret | Stripped from logs; secrets-managed |
| Delivery aggregates | Derived / context-bound | BI reporting with small-cell guards |

### 44.2. Designed Review Portfolio

The sample governance program tracks:

- **Data inventory & classification:** Owners review catalogs, lineage, new fields, and inherited tags on approved cadences.
- **API minimization:** Changes to `OrderStatusView` trigger allowlist validation; periodic diffs align source schemas with live client builds.
- **Access & masking:** Effective `READ_RAW`/`EXPORT` rights, courier/support scopes, and cross-tenant negative suites.
- **Kafka / event schemas:** Contract updates trigger reviews covering live topics, DLQs, and replay copies.
- **Logging / APM:** SDK upgrades trigger telemetry canary checks and omission tests.
- **SaaS / partners:** New vendors, OAuth scopes, recipients, or renewals fire targeted reviews.
- **Retention / deletion:** Failed purges, expiring holds, and restores trigger immediate follow-up.
- **CI / testing:** Production-like dumps or secret alerts trigger nonprod audits.
- **RAG / AI:** New indexes, model providers, training uses, or source ACL updates trigger reviews.
- **Governance policy:** Taxonomy, purpose, or schedule version bumps re-evaluate impacted domains.

Fixed periodic intervals use **no arbitrary global month count**: each risk cohort follows its governed rule, while live exposures fire incident workflows instantly.

### 44.3. Sample Cycle with 20 Expected Obligations

At period close, expected obligations total 20 across approved scope:

| Review outcome | Count | Meaning |
|---|---:|---|
| Approved with fresh evidence | 13 | Scope and controls validated |
| Completed with actions | 4 | Decision logged; remediation open |
| Incomplete evidence / blocked | 2 | Scanner or vendor proof lacking |
| Unreviewed and overdue | 1 | Escalated to accountable owner |
| **Total** | **20** | Expected population |

Where metric rules count valid actions-required completions inside review progress:

\[
C_{\mathrm{review}}=(13+4)/20=85\%.
\]

However, **13/20 = 65%** represents strictly “approved with fresh evidence inside this scope”—never 65% enterprise compliance. With **4 open remediation items** and **3 incomplete/overdue**, “85% review completion” **never** means 85% of controls pass.

### 44.4. Mid-Cycle Schema Event

Mid-quarter, API v3 exposes `supportNote` in `order-status` responses. Event-driven schema diffing fires an immediate review on `VIEW_DELIVERY_STATUS`. The owner confirms `supportNote` has zero business need here, and security checks discover error logs also print raw notes. Actions:

1. Strip raw `supportNote` at backend serialization—not CSS.
2. Tighten repository queries away from `SELECT *`.
3. Scrub gateway/APM logs and add canary positive/negative tests.
4. Inspect Kafka consumers, BI warehouses, and RAG indexes for copies.
5. Track per-copy cleanup across Redis, logs, vendors, and backups.
6. Log `ACTION_REQUIRED` plus linked findings rather than marking compliant.

### 44.5. Vendor Expands OAuth Scope

Support SaaS adds attachment-reading scopes; policy triggers an independent recipient, purpose, and security review immediately. Since the vendor cannot list prior file pulls, record `UNKNOWN_EXTERNAL_COPIES` with sponsor follow-up—never trusting legacy approvals.

### 44.6. Backups Under Legal Hold

Records governance confirms a backup falls under valid retention and hold. Report `HELD_WITH_RESTORE_RESTRICTIONS` rather than `VERIFIED_DELETED`, setting a post-release trigger to re-evaluate cleanup cleanly.

### 44.7. Complete Post-Cycle Report

Strong reporting states: 20 expected obligations, 17 decided (13 approved, 4 actions), 2 blocked on proof, 1 overdue; source reach, classifier health, critical findings, owners, due policy, `Unknown`/`HELD` copy states, and follow-up dates—never rounding up to 100% protected while gaps stay open.

### 44.8. Core Payoff

Success is measured not by meeting hours, but by **qualified reviews triggered on every material change**, clear owner backlogs, instant containment of live leaks, and transparent separation of active purges from held/unknown copies.

## 45. Anti-Patterns Reducing Review Calendars to Theater

| Anti-pattern | Consequence | Better design |
|---|---|---|
| Clicking “No change” quarterly | Misses mid-cycle schema/vendor drift | Pair periodic cycles with event triggers |
| Treating calendar invites as reviews | Zero proof or formal verdicts | Back schedules with a durable review ledger |
| Counting attendees instead of controls | Vanity metrics | Measure fresh proof and verified fixes |
| Zero alerts = compliant | Hides dead scanners | Track source health and blind spots |
| Denominator = created tasks only | Conceals missed assets | Reconcile against expected inventory |
| Re-tagging `High`/`Unknown` to `Low` | Fake green KPIs | Lock risk tiers to trusted owners/taxonomies |
| Blanket 90-day cadence everywhere | Misaligned to risk and law | Governed risk-specific cadence policies |
| Measuring next due from late sign-off | Perpetually slips fixed cycles | Explicit fixed vs. completion-based rules |
| Multi-node schedulers without unique keys | Duplicate task storms | Idempotent DB constraints |
| UI lets reviewers push `dueAt` casually | Masks SLA breaches | Policy-governed due dates with audit trails |
| Counting `NULL` `dueAt` as on time | Conceals missing rules | Alert on missing due configs |
| Treating business days as 24h blocks | Breaks DST and holiday SLAs | Governed calendar/timezone resolvers |
| Skipping DST and month-end tests | Skips or duplicates cycles | Zoned boundary unit suites |
| Periodic runs resetting event reviews | Drops urgent change checks | Separate cycle IDs vs. episode keys |
| Auto-approving on zero DLP hits | False compliance | Require positive proof and health checks |
| Reviewers self-approving downgrades | Breaks SoD | Mandatory independent approvers |
| Reporting exceptions as compliant | Hides residual risk | Track expiry and risk registers separately |
| Auto-renewing risk acceptances | Permanent policy bypass | Expiry-gated re-reviews |
| Closing findings when meetings finish | Leaves broken runtime systems | Separate remediation verification gates |
| Primary DB wipe = all copies deleted | DLQs, backups, vendors survive | Per-copy lifecycle tracking |
| Calling `HELD` backups deleted | Falsifies records state | Track holds and restore guards |
| Vendor HTTP 202 = verified erased | Unproven remote state | Keep `Pending` until scoped proof arrives |
| Checking catalog tags without API tests | Payloads still leak raw PII | Verify field projection at boundaries |
| Trusting UI masking alone | Raw JSON reaches browsers | Server-side filtering and negative tests |
| Testing only HTTP 200 paths | Error handlers dump secrets | Test negative and failure paths |
| Stripping audit fields for minimization | Blinds security forensics | Maintain minimal safe audit allowlists |
| RAG indexes skipping source ACLs | Cross-tenant leakage | Bind lineage and retrieval ACLs |
| Blindness to nonprod copies | CI and dev laptops hoard PII | Track test provenance and cleanup |
| Invites carrying customer identifiers | Leaks data across mail systems | Use opaque refs and gated portals |
| Allowing every viewer bulk report exports | Exposes sensitive asset metadata | Enforce separate export authz and trimming |
| Hoarding review proof forever | Unneeded metadata risk | Set retention schedules on evidence too |
| Scoring reviewers purely on speed | Fuels rubber-stamping | Measure evidence quality and risk reduction |
| Ignoring owner turnover | Unowned overdue backlogs | Sync with authoritative org directories |
| Approving reviews while scanner throws 403 | Unverified sign-off | Enforce blocked/partial and escalate |
| Updating policies without re-evaluating tasks | Decisions stay stale | Trigger version invalidation |
| Ignoring dropped change events | Uncaught drift | Reconcile inventories periodically |
| Checking only current object versions | Older S3 versions survive | Track version- and copy-aware scopes |
| Forgetting expiring exceptions/holds | Stale residual risk lingers | Wire expiry and release triggers |

## 46. Scenario Exercises with Guidance

### A. Quarterly Review Just Finished, Schema Adds `rawPhone`

**Question:** Wait until next quarter?

**Guidance:** No—if policy triggers on schema changes, open an out-of-cycle review immediately assessing purpose, recipient output profiles, and severity.

### B. 30 Tasks Created, 25 Done, Yet 10 Assets Lack Tasks

**Question:** Is completion 25/30?

**Guidance:** Completion of generated tasks is 25/30, yet **obligation coverage** measures against all 40 expected targets—indicating materialization or inventory gaps rather than 83.3% coverage.

### C. Reviewer Marks Complete While Remediation Sits Pending

**Question:** What are the review and control states?

**Guidance:** Review status may stand at `COMPLETED_WITH_ACTIONS` if decisions and proof are sound, while underlying control compliance stays unverified/open.

### D. High-Risk Exception Expires While Owner Leaves Company

**Question:** Auto-extend until backfilled?

**Guidance:** Never. Route re-review/escalation to authorized backups preserving history and residual risk—zero silent auto-approval.

### E. Vendor Returns HTTP 202 for Deletion

**Question:** Mark `VERIFIED_DISPOSED`?

**Guidance:** No; acceptance is `Pending`. Gather scoped verification proof or mark `Unknown` with sponsor follow-up.

### F. Backup Under Legal Hold Past Standard Retention

**Question:** Purge backup to satisfy review calendar?

**Guidance:** Never purge against active holds; verify hold authority, lock access and restores, schedule post-release re-evaluation, and report `HELD`.

### G. Queue Outage Drops Schema Change Events

**Question:** Does zero tasks mean zero changes?

**Guidance:** No. Alert on ingestion health, reconcile inventories periodically against live schemas, and materialize missed tasks.

### H. Monthly Due Date Lands on Month-End in a DST Zone

**Question:** Is `+ 30 days` fine?

**Guidance:** Never by default; use governed month-end/timezone/business-calendar resolvers tested across DST jumps.

### I. Developer Flips Sensitive Field Label to `Public` to Pass Review

**Question:** Which controls failed?

**Guidance:** Label provenance, independent declassification approval, content-scan verification, and immutable change auditing.

### J. UI Masks `rawPhone` While Raw JSON Still Arrives

**Question:** Does the masking review pass?

**Guidance:** No. Demand backend field projections, authorization, and negative HTTP tests.

### K. New Approved Client Feature Adds `deliveryWindow`

**Question:** Does rising field count mean minimization failed?

**Guidance:** Not necessarily. Valid business purposes evolve; update approved contracts/versions and verify functionality alongside negative exclusions.

### L. Source Decommissioned While Logs Remain

**Question:** Remove completely from the review calendar?

**Guidance:** End active-source reviews while keeping copy retention, hold, and deletion checks scheduled until verified disposed.

### M. RAG Chatbot Reads `supportNote` for a New Use Case

**Question:** Which reviews fire?

**Guidance:** Purpose/AI data flow, source labels and ACLs, vendor/retention terms, and derived vector index copies.

### N. Scanner Cannot OCR Encrypted/Scanned PDFs

**Question:** Conclude files are `Public`?

**Guidance:** No. Flag unknown content modality, trigger owner/manual inspection, and apply risk-tiered safeguards.

### O. Annual Review Tightens Definition of `Restricted`

**Question:** Retroactively edit last year's compliant scores?

**Guidance:** No. Preserve historical `policyVersions`, open targeted re-reviews on impacted records, and annotate re-baselined trends.

### P. Review Completion Hits 100% While One Critical Raw Export Sits Public

**Question:** Report data is protected?

**Guidance:** No. Live risks and remediation stand apart from review completion; launch immediate containment and copy cleanup.

## 47. Implementation Roadmap and Maturity Stages

### 47.1. Stage 0 — Ad-Hoc Meeting Invites

Teams send email reminders without complete asset inventories, owners, expected denominators, or evidence trails. Begin by building authoritative inventories, owner directories, review types, and risk rules rather than measuring meeting attendance.

### 47.2. Stage 1 — Governed Review Obligations and Minimum Audits

Every subject, rule, and cycle holds `reviewTaskRef`, accountable owner, reviewer, `dueAt`, `evidencePlan`, and verdict. Calendar invites act purely as PII-free projections backed by overdue/ownership alerts.

### 47.3. Stage 2 — Risk-Tiered Cadence and Event Triggers

Enforce risk-tier schedules, schema/vendor/label/exception triggers, idempotent task materialization, missed-event reconciliation, proper timezone/holiday math, and versioned rules.

### 47.4. Stage 3 — Full Data Lifecycle Coverage

Extend across APIs/SQL/events, effective ACLs/masking, telemetry, backups/copies, nonprod, SaaS, analytics/AI, retention/deletion, and restores—linking per-copy statuses directly to remediation backlogs.

### 47.5. Stage 4 — Continuous Assurance and Closed-Loop Governance

Automate fresh proof snapshots with scan capabilities, SoD approval gates, false-negative QA, synthetic negative tests, scheduler/event health monitors, incident handoffs, verified remediation, and exception governance—while keeping `Unknown`/`Partial` visible honestly.

### 47.6. Roll Out High-Risk First

Prioritize externally exposed flows, third-party shares, raw sensitive fields, and deletion/hold obligations first, then scale smoothly across steady low-risk stores without creating blinding review fatigue.

## 48. Review Calendar Design Checklist

### 48.1. Policy and Scope

- [ ] Review categories cover inventory, classification, purpose, controls, lifecycle, and copies.
- [ ] Every review subject carries a canonical opaque ID and version.
- [ ] Cadences follow approved risk rules rather than one global frequency.
- [ ] Periodic anchors vs. event-trigger rules are specified unambiguously.
- [ ] Business calendars, timezones, and day-counting tie to authoritative sources.
- [ ] Inventory scope keeps unreachable, unowned, and hidden copies visible.
- [ ] C/I/A, recipients, purposes, and retention/holds stay distinct from single classification labels.
- [ ] Exceptions and accepted risks carry owners, scope, rationale, expiries, and review triggers.

### 48.2. Review Tasks and Approvals

- [ ] Tasks specify owner, reviewer, approver, `dueAt`, `evidencePlan`, and `policyVersion`.
- [ ] Reviewers stay scoped by tenant/authority with SoD on high-risk changes.
- [ ] Decisions distinguish approved, actions-required, insufficient evidence, and exception.
- [ ] `Completed-with-actions` never masquerades as compliant controls.
- [ ] Proof records `observedAt`, scan capabilities, provenance, and limitations.
- [ ] Owner departures trigger automated reassignment and escalation.
- [ ] Extensions and reopens preserve original `dueAt` and transition logs.
- [ ] Zero closures rely solely on calendar RSVPs or “zero alerts”.

### 48.3. Technical Implementation

- [ ] Expected-obligation registries live independently of task tables.
- [ ] Schedulers enforce idempotency, multi-node safety, and heartbeats.
- [ ] Triggered reviews never wipe out fixed periodic cycles silently.
- [ ] Periodic reconcilers catch dropped or duplicated events.
- [ ] JSON, REST, and queue payloads strip raw values and credentials.
- [ ] Calendar exports omit sensitive system titles and bearer evidence URLs.
- [ ] DBs enforce tenant isolation, audit trails, retention, and authorized exports.
- [ ] Tests cover month-ends, leap years, DST, and versioned holiday rules.
- [ ] Monitors alert on overdue, unknown, partial, and dead telemetry feeds.
- [ ] Policy revisions invalidate stale proof and fire targeted re-reviews.

### 48.4. Data-Control Evidence

- [ ] Labels and provenance re-validate post schema/content shifts.
- [ ] Field minimization across APIs, events, error paths, and logs carries positive/negative tests.
- [ ] Effective IAM/ABAC, masking, and export rights hold live proof.
- [ ] DLP rules, overrides, recall QA, and connector health undergo review.
- [ ] SaaS/vendor scopes, regions, recipients, and copies carry internal sponsors.
- [ ] CI, test, log, APM, AI/RAG, and backup copies follow lifecycle reviews.
- [ ] Retention, deletion, and holds track genuine per-source and per-copy statuses.
- [ ] Restores and replays block resurfaced deleted/corrected records.
- [ ] Primary DB erasure never claims enterprise-wide physical wiping.
- [ ] Review proof and tickets themselves carry retention and disposal policies.

## 49. Operations Checklist and Summary

### 49.1. Pre-Review

- [ ] Confirm expected population and accountable owners.
- [ ] Confirm active policies, taxonomies, purposes, and versions.
- [ ] Validate windows and deadlines per calendar, region, and risk tier.
- [ ] Request vendor/platform proof early enough ahead of deadlines.
- [ ] Audit scanner/connector health, pagination, modality reach, and freshness.
- [ ] Deduplicate triggers cleanly while preserving canonical lineage.
- [ ] Confirm reviewer authority and independent approvers where needed.
- [ ] Strip PII and secrets from meeting invites and reminder emails.

### 49.2. During Review

- [ ] Verify data necessity, sensitivity labels, C/I/A, and legal/contract duties.
- [ ] Inspect effective access, server projections, masking, and sharing routes.
- [ ] Cover primary stores, backups, logs, test fixtures, warehouses, vendors, and AI copies.
- [ ] Mark `Unknown`/`Partial` honestly wherever visibility fails.
- [ ] Assess purpose/recipient drift and incident triggers.
- [ ] Record scoped verdicts strictly grounded in fresh proof.
- [ ] Open remediation findings with owners, risk tiers, acceptance criteria, and due rules.
- [ ] Block `APPROVED` verdicts built on zero alerts or bare checkboxes.

### 49.3. Post-Review

- [ ] Persist append-only decision histories, approvers, and safe evidence refs.
- [ ] Track remediation across `Verified`, `Pending`, `Held`, and `Unknown`.
- [ ] Maintain residual risks and exceptions in a separate expiring register.
- [ ] Recompute next periodic dates accurately without slipping fixed anchors.
- [ ] Keep event-driven listeners and health alerts active between cycles.
- [ ] Escalate unresolved owner, vendor, or scanner gaps cleanly.
- [ ] Separate completed reviews, compliant controls, and verified fixes on dashboards.
- [ ] Publish denominators, source health, overdue ages, and risk tiers accurately.
- [ ] Apply retention, hold, ACL, and export controls onto review evidence itself.
- [ ] Re-trigger reviews immediately whenever policies, schemas, or recipients change.
- [ ] Document verification bounds and remaining follow-up transparently.
- [ ] Completing this educational lesson never substitutes for academic content QA or live production compliance audits.

---

**Key takeaway:** A **review calendar** is a **both periodic and event-driven** data-governance engine linking **data inventory → classification/provenance → purpose/field minimization → effective access/masking/DLP/sharing → logs/test/AI/vendors/backups → retention/deletion/restores**. Reviews generate real assurance only when bound to **exact subjects/scopes/versions, accountable owners, authorized due rules, fresh proof, valid decisions, and closed-loop remediation**—never merely because a meeting occurred. Keep **review completion, control compliance, risk acceptance, verified fixes, and Pending/Held/Unknown copy states** strictly distinct, refusing to game deadlines or mistake silent dead scanners for safety. While baseline cadences scale by risk tier, **critical exposures and material shifts trigger reviews immediately**, protected by scheduler idempotency, timezone correctness, and inventory reconciliation. Finally, apply **minimization, least privilege, and retention to calendars, dashboards, notifications, and evidence** so governance never spawns new data leaks.
