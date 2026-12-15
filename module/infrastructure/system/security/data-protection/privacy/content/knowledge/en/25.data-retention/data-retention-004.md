# Retention by Data Type

In the **Storage and Retention** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**, retention periods must not be decided by a blanket rule such as “keep everything five years” or “delete everything when a user stops logging in”. Each category of personal data can serve **different purposes, activities, obligations, and recipient groups**, so policies must define **what is kept, from when, until when, and how it is handled when the need ends**.

On a learning platform, one learner can generate account profiles, progress, submissions, grades, certificates, support tickets, privacy preference history, security logs, exports, and inferred data. The organization may need to keep certain **certificate records** for verification under valid purposes, yet that never justifies keeping **every click, raw crash log, draft submission, and support screenshot** for the same duration.

**Retention by data type** is the practice of building and enforcing a **retention schedule** by data category, processing purpose, clock start trigger, retention conditions, and end action. A complete rule must answer **what data, belonging to whom, for which purpose, from which milestone, based on what decision, stored where, owned by whom, and backed by what execution evidence**.

> **Principle:** Keep data only within the scope and duration necessary for defined valid purposes or obligations. Yet do not mechanically delete records still required under lawful conditions. **Separate purposes, separate scopes, document exceptions, and ensure verifiability.**

This lesson connects core **SECURITY_DATA_PROTECTION_PRIVACY** practices: purpose specification, collection minimization, transparency notices, data subject rights, **Privacy by Design**, sharing governance, retention/deletion, and privacy impact assessments across the entire lifecycle.

**Legal boundary:** There is no universal day or year count for all accounts, grades, certificates, consents, DSARs, logs, or copies. Concrete rules must be determined by authorized teams checking **laws, contracts, sector rules, purposes, disputes, and active policies**. Hypothetical milestones in this lesson only **illustrate calculation logic and testing**, not legal mandates or recommended production durations.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Explain retention period, retention schedule, trigger, archive, disposal, anonymization, pseudonymization, and legal hold.
2. Distinguish **retention by data type** from a blanket deletion schedule across an entire database or account.
3. Build matrices across **data type × purpose × source × trigger × rule × action × owner**.
4. Identify clock start points for accounts, progress, submissions, certificates, tickets, logs, consent, DSARs, and AI.
5. Resolve cases where **one record serves multiple purposes** or carries a narrow preservation duty.
6. Design states for holds, processing restrictions, deletion, archival, and identifiability reduction.
7. Govern data across **backups, replicas, caches, data warehouses, exports, vendors, and AI**.
8. Design automation via TTLs, retention metadata, scheduled purges, and policy-as-code.
9. Write acceptance criteria, Gherkin scenarios, and tests for failure paths, retries, restores, and policy changes.
10. Produce evidence of processing scope and support subject rights without hoarding unnecessary new data.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Retention period** | Duration for retaining data under a specific purpose/obligation. | Keep certification details for an approved duration. |
| **Retention schedule** | Table of rules spanning multiple data types and systems. | Schedules for learning, accounts, support, and security. |
| **Retention trigger** | Milestone/event starting the retention clock. | Ticket closure, grade finalization, course completion. |
| **Retention expiry** | Point when standard retention rules expire. | Date computed per schedule version. |
| **Active storage** | Data serving ongoing operational processing. | Course database. |
| **Archive** | Low-access storage for a specific purpose. | Evidence records with narrow access. |
| **Deletion** | Removal action within system scope. | Purging temporary exports. |
| **Secure disposal** | Destruction/erasure via methods matching the storage medium. | Deleting files, versions, and shredding printouts. |
| **Anonymization** | Transformation so individuals are no longer identifiable under applicable criteria. | Assessed aggregated outcomes. |
| **Pseudonymization** | Reducing direct identifiers while linkability remains. | Learner code with mapping table. |
| **Legal/preservation hold** | Temporarily halting disposal within obligated/grounded scope. | Records tied to a dispute. |
| **Restriction of processing** | Limiting processing activities under specific conditions. | Retaining for reconciliation while blocking marketing use. |

### 2.1. Archiving Is Not Deletion

Moving data to cold storage reduces cost, yet information still **exists and remains recoverable**. Archives still need a purpose, access controls, retention limit, and endpoint.

### 2.2. Pseudonymization Is Not Anonymization

A stable code linked to course history, rare courses, and timestamps can re-identify individuals when combined with auxiliary sources. Never treat hashing emails as sufficient to waive personal data rules.

### 2.3. Deletion Has Multiple Layers

Hiding from UI, soft delete, deleting rows, deleting objects, destroying decryption keys, removing from indexes, handling backups, and recalling shared copies **are distinct actions**. Record accurately what was done and what remains unprocessed.

## 3. Why Not Use One Retention Period for Everything?

**Over-retention:** Keeping all clickstreams and drafts merely because certificates need retention expands the data exposed to users or attackers.

**Premature deletion:** An account-wide purge job can destroy records under valid retention duties or complaint evidence.

### 3.1. Practical Risks

- Inability to explain why a field is kept.
- Difficulty answering DSARs or locating copies needing deletion/restriction.
- Inferred/AI data or logs retained indefinitely.
- Recipients and vendors keeping data longer than the original purpose.
- Backups and restores resurrecting processed data.
- Sensitive data in free text or attachments over-retained.
- Holding everything because of a legal hold affecting only a few records.
- Accidentally deleting certificates or transactions still under retention duties.
- Legal/contractual updates never reaching technical jobs.
- Lack of evidence of expiry processing.

### 3.2. Retention Is a Product Property

When adding a field or creating an event, define **purpose, owner, retention class, trigger, downstream stores, and deletion strategy** at design time. Do not wait until storage spikes to decide.

## 4. Dimensions Determining Retention Periods

A decision can depend on:

1. **Data type:** profiles, submissions, grades, logs, tickets, certificates.
2. **Purpose:** course delivery, proof of results, support, security, marketing.
3. **Processing basis or retention duty** assessed under applicable law/contracts.
4. **Data subject:** learners, representatives, children, employees, partners.
5. **Sensitivity level:** free text, health, identifiers, inferences.
6. **Start milestone:** collection, completion, contract end, ticket closure.
7. **Scope of data needed:** full record vs. specific fields.
8. **Systems and copies:** databases, objects, logs, backups, BI, vendors.
9. **Rights state:** erasure, rectification, restriction requests, or related consents.
10. **Legal holds:** conditions, case files, approvers, review dates.
11. **Locations and recipients:** cloud regions, subprocessors, cross-border transfers.
12. **End-of-life action:** delete, purposeful archive, anonymize, or review.
13. **Verifiability:** policy version, jobs, minimal logs, reconciliation results.

**A single `expires_at` column cannot express all conditions.** It may store a policy-computed result, yet the system must know which policy and trigger produced it.

## 5. Data Mapping to Build a Retention Schedule

| Data Type | Examples | Purposes to Define | Typical Triggers to Examine |
| --- | --- | --- | --- |
| Account profile | Name, email, account ID. | Authentication and service operation. | Account relationship closure. |
| Course/class links | Enrollments, assignments, roles. | Academic and access management. | Class/term completion. |
| Progress | Viewed lessons, completion states. | Instruction and learning tracking. | Course completion/withdrawal. |
| Grades | Results, rubrics, comments. | Assessment and certification. | Grade finalization, appeal closure. |
| Submissions | Drafts, source files, videos. | Grading/feedback and appeal resolution. | Submission/grading/process end. |
| Certificates | Code, issue date, status. | Issuing and verifying credentials. | Expiry or end of verification duty. |
| Support tickets | Content, threads, files. | Problem resolution. | Ticket closure / case closure. |
| Choices/consents | Purpose, status, version. | Managing choices and accountability. | Choice changed/withdrawn, duty ends. |
| Privacy notices | Published versions and changes. | Transparency and accountability. | Version retired and proof need ends. |
| Rights records | DSARs, verification, decisions, delivery. | Handling rights / accountability. | Request closed and duty ends. |
| Security logs | Auth events, IPs, access. | Incident detection/investigation. | Event creation, investigation closed. |
| Debug logs | Stack traces, request metadata. | Diagnostics, bug fixing. | Log creation, debug need ends. |
| Analytics | Clickstreams, behavior, cohorts. | Statistics / product improvement. | Event collected, measurement window ends. |
| AI/ML | Prompts, embeddings, features, labels. | Learning assistance, model evaluation. | Session/purpose/model end. |
| Exports | CSV, PDF, partner transfer files. | Specific reconciliation/sharing. | Delivery/purpose completion. |
| Backup/DR | Snapshots, replicas. | Recoverability. | Backup cycle and restore policy. |
| Transactions | Vouchers, payment status. | Accounting / valid obligations. | Transaction milestone / statutory period. |
| Audit evidence | Approvals, processing events, receipts. | Accountability. | Event end and proof obligation. |

**Do not treat triggers in this table as approved policies.** Each organization must determine periods from law, purpose, relationships, and real documentation.

## 6. Classify by Field, Not Just Table

### 6.1. One Table Holds Multiple Data Types

A `learner_profile` table may hold login email, language, marketing preferences, support phone, and special notes. If they have **different purposes**, fields or stores may need splitting for proper retention.

### 6.2. Same Field Name Across Copies

Email in **login accounts** differs from email in **campaign exports** and email in **transaction vouchers**. Never apply one period across all copies merely because the column name matches.

### 6.3. Free Text and Files

Ticket bodies, essays, and attachments can contain sensitive or third-party data unforeseen by the schema. Table-level schedules still require **content, rights, and purpose review**.

### 6.4. Derived Data

Dropout predictions, vectors, and behavioral profiles do not escape retention simply because an algorithm generated them. Assess personal linkability and new purposes.

### 6.5. Do Not Keep Full Originals Just for Minimal Outcomes

If only certificate verification status is needed, consider **a scoped verification dataset** instead of retaining all learning logs alongside it.

## 7. Clock Start Points (Triggers)

| Trigger | Meaning | Common Pitfall |
| --- | --- | --- |
| `CreatedAt` | From record creation/collection. | Routine updates must not reset the clock. |
| `LastActiveAt` | From last valid activity per policy. | Bot emails/crons are not real user interactions. |
| `AccountClosedAt` | From account/relationship closure. | Other data may stay for separate purposes. |
| `CourseEndedAt` | From course/term completion. | Differs from certificate issue date. |
| `AssessmentFinalizedAt` | From finalized grades. | Needs rules for appeals/disputes. |
| `TicketClosedAt` | From true ticket closure. | Reopens and related tickets need rules. |
| `ConsentWithdrawnAt` | From withdrawing relevant choice. | Does not affect independent purposes. |
| `PurposeEndedAt` | From end of specific purpose. | Requires clear owner and criteria. |
| `ContractTerminatedAt` | From contract end. | Valid evidence obligations may remain. |
| `IncidentClosedAt` | From investigation closure. | Legal holds may still apply. |
| `ExportCompletedAt` | From delivery/reconciliation completion. | Differs from file creation or request time. |

### 7.1. Do Not Auto-Extend on Read Access

Staff reading an old log does not give that log a new purpose. Policy must define **which events genuinely reset or change retention** to prevent infinite storage.

### 7.2. `LastActive` Must Be Precisely Defined

Logging in, completing a lesson, changing an email, bot notifications, and sync jobs **do not mean the same thing**. If using last activity, state event source, actor, activity type, and valid conditions.

### 7.3. Triggers Can Arrive Late

Course completion events may retry or update retroactively. Build **idempotency, versioning, reconciliation, and audited expiry adjustments**.

### 7.4. Calendars, Timezones, and Special Dates

Use timezone-aware milestones and calculation rules for **calendar days/months/years, leap years, month-ends, and sector rules where applicable**. Never assume 30 days equals one month across all policies.

## 8. Deriving Retention from Purpose and Obligations

A decision framework is:

**For each permitted data item and purpose:** select a well-sourced trigger → determine the approved duration rule → check valid preservation exceptions → calculate disposal date → execute proper action and record minimal evidence.

### 8.1. “For Future Use” Is Insufficient

“Might be useful” fails to define **purpose, fields, target subjects, and end point**. Proposers must state concrete business outcomes.

### 8.2. Retention Duties Are Scoped

A duty to retain transaction records does not require keeping submissions, raw clickstreams, profile photos, and auth logs for the same individual. **Keep only the necessary subset.**

### 8.3. Retention Differs from Permission to Use

Data kept to prove an obligation is not automatically usable for **advertising, profiling, or AI**. Move it to restricted-access archives prohibiting secondary uses.

### 8.4. Resolve Conflicts Without Blanket “Max Date”

If a record serves multiple purposes, identify **the field subset and usage rights per purpose**, plus corresponding retention duties. Never extend the entire payload due to one narrow obligation.

## 9. Process for Creating a Retention Schedule

1. **Inventory:** list datasets, fields, sources, copies, recipients, and owners.
2. **Purpose mapping:** record purposes and processing conditions per group.
3. **Legal/contract review:** verify retention duties and exceptions by law and context.
4. **Classification:** identify personal/sensitive, children, third-party, and inferred data.
5. **Trigger:** pick verifiable milestones and reliable data sources.
6. **Rule:** set approved durations or review conditions.
7. **Action:** delete, substantively anonymize, strip fields, archive purposefully, or review.
8. **System coverage:** map to databases, logs, exports, BI, vendors, backups.
9. **Holds/rights:** design exceptions, restrictions, and rights request handling.
10. **Implementation:** policy versioning, jobs, storage lifecycles, permissions.
11. **Test/reconciliation:** verify proper deletion and proper retention.
12. **Change review:** reassess when purposes, laws, data, or infra change.

Do not let a single employee fill a spreadsheet and treat it as an authoritative decision. Require **approvers, sourced rationales, and translation into running controls**.

## 10. Account Profiles and Identities

Account profiles may contain **name, email, account ID, status, profile attributes, and authentication data**.

### 10.1. Active Accounts

Keep data genuinely needed to provide the account and service. Unused fields must be reviewed **even while the account remains active**.

### 10.2. Account Closure

Closing an account may trigger handling of email, profile photos, sessions, and login data under separate rules. Yet **certificates, transactions, disputes, or valid evidence** may require restricted retention under distinct conditions.

### 10.3. Authentication Secrets Have Different Lifecycles

Password hashes, recovery tokens, refresh tokens, sessions, and device bindings carry separate risks and durations. Never keep sessions on the account retention schedule; **never store active tokens in retention audits**.

### 10.4. Aliases and Changing Identifiers

Email changes, merged accounts, or learners switching schools can break deletion mapping. Use reliable identity mapping with narrow access rather than relying solely on unverified names/emails.

## 11. Enrollments and Learning Progress

### 11.1. Sub-Categories Inside Progress

- Enrollment and class relationships.
- Course completion status.
- Individual lesson views.
- Time-on-task and click events.
- Progress and skill scores.
- Course-level summaries.

### 11.2. Course Completion Does Not Mean Keeping Every Clickstream

An organization may need completion status for certification, while **raw per-action events** expire earlier. Assign distinct triggers and limits.

### 11.3. Dropouts

Counting solely from `CourseCompletedAt` means learners who withdraw never expire. Define **course withdrawn, enrollment ended, and abandoned under clear policy**, never keeping indefinitely.

### 11.4. Class Transfers and Role Changes

Historical data may need retention for a purpose, yet former instructors **do not automatically keep read access**. Retention must pair with access control; staying in storage does not mean visible to all roles.

### 11.5. Aggregates and Small Groups

Aggregated figures may follow different governance if genuinely non-identifiable. Very small cohorts or overlapping reports can still re-identify individuals.

## 12. Grades, Exams, and Submissions

| Group | Data | Retention Questions |
| --- | --- | --- |
| Final grades | Published outcomes. | Until when needed for accountability/certification? |
| Attempts | Draft answers, retries. | When does feedback need end? |
| Raw submissions | Files, text, videos. | Needed after grading/appeals? |
| Rubrics/feedback | Detailed comments. | How long needed for learner support/complaints? |
| Proctoring data | IP, device, if proctoring exists. | Distinct purpose and risk; which trigger? |
| Inferred outputs | AI scores, predictive labels. | Still serving an assessed purpose? |

### 12.1. Drafts Differ from Official Submissions

Autosaved drafts help learners continue work; official submissions support assessment. Never extend drafts to certificate retention periods.

### 12.2. Appeals and Corrections

During grade reviews, preserve **the relevant record scope** per workflow. Never freeze all class submissions because one record is disputed.

### 12.3. Free Text Containing Others' Data

Essays may mention family members or peers. Never assume all content belongs solely to the submitter's rights and schedule.

### 12.4. Grade Edits Do Not Unconditionally Wipe History

Change provenance may require preservation within valid scope; minimize data, restrict access, and limit duration for **audit of changes** rather than keeping raw submissions forever.

## 13. Certificates and Completion Verification

### 13.1. Minimal Verification Record

May contain certificate code, course, issue date, validity status, and necessary identifiers. It does not need exam answers or click histories.

### 13.2. Certificate Records Differ from Files

Distinguish **certificate records, temporary download PDFs, drafts, print files, public lookup codes, and partner-sent files**. Each has distinct purposes and controls.

### 13.3. Revoked Certificates

Assess whether revocation status and narrow evidence are needed to prevent false verification. Never expose private info on unrestricted public lookup links.

### 13.4. Recipients and Shared Copies

A certificate-printing partner may hold exported files. Retention schedules must link **sharing registers, data contracts, vendor duties, and deletion/return workflows**.

### 13.5. Never Default to “Permanent”

Certain credentials carry sector or contractual obligations. Verify **specific rules and credential types**, avoiding arbitrary choices across all certificates.

## 14. Support Tickets and Communications

### 14.1. Tickets May Hold Unforeseen Data

Learners may send emails, photos, IDs, raw logs, or health details in free text. Manage **attachments and raw text** differently from ticket status and metadata.

### 14.2. Close and Reopen Triggers

Ticket closure usually starts retention checks. On reopen, define explicitly **whether the clock resets or opens a new case**, preventing random pings from extending retention forever.

### 14.3. Support Vendors and Cloud Helpdesks

With SaaS helpdesks, data may live in another region. Check **vendor retention, support permissions, and deletion/return workflows**.

### 14.4. Case-Related Holds

A disputed ticket may require preservation under valid conditions. Holds require **scope and owner**, never prolonging everyone else's tickets.

## 15. Consent, Notices, and Privacy Choices

### 15.1. Purpose of Consent Evidence

Records may store **purpose, notice version, status, actor, timestamp, and mechanism** to manage choices and prove compliance. They must not be used for ads or other analytics.

### 15.2. Withdrawal Affects Processing, Not Always All Evidence

When a consent-based purpose is withdrawn, corresponding activities must stop/be handled per applicable conditions. Minimal evidence of prior choice and withdrawal time may have **a separate retention purpose/condition**; evaluate explicitly.

### 15.3. Notice Versions and Viewing Events

Published notice text may need retention to prove what users were shown. However, **every scroll log or notice-open event** per user is not automatically needed.

### 15.4. Not All Processing Relies on Consent

Never tie all data retention to one preference flag. **Purposes, conditions, and obligations** differ; keeping proof does not permit continuing out-of-purpose processing.

## 16. Data Subject Rights (DSAR) Records

Rights requests generate new data: **case IDs, request text, verification info, representative proof, decisions, exports, delivery logs, and handler info**.

### 16.1. Case Metadata Differs from Data Exports

A DSAR record may need evidence of **intake, proportionate verification, assessment, and response** under regulations. Export files holding full personal data are high-risk one-time delivery copies; **never retain them as long as case metadata**.

### 16.2. Verification Documents Need Separate Limits

If ID documents or extra data were ever needed for verification, assess **discarding raw copies after verification and keeping only minimal check outcomes**. Never keep ID scans indefinitely simply because requests are legal workflows.

### 16.3. Representatives and Authorizations

Proof of representation has scope and expiry. Once purpose or authority ends, keep only minimal accountability proof; **never treat old files as permanent authorization**.

### 16.4. Case Closure Milestones

Define clearly when a request closes: decision issued, response delivered, or follow-up complete? Unresolved disputes may fall under valid exceptions, yet **never hold every DSAR indefinitely for hypothetical disputes**.

### 16.5. Erasure Requests Targeting Evidence Itself

Rights records contain personal data. When a subject requests erasure, **evaluate retention obligations and rights scope**, rather than treating all audit/DSAR data as automatically exempt or instantly deletable.

## 17. Security and Authentication Logs

### 17.1. Serving Specific Security Purposes

Security logs may include **timestamps, user IDs, IPs, devices, actions, MFA outcomes, auth errors, and resource accesses**. Retention must derive from **detection, response, investigation, and valid conditions**, not slogans like “longer logs are always safer”.

### 17.2. One Log Type May Need Two Granularities

- **Raw events:** detailed for near-term investigations.
- **Aggregated/safer summaries:** minimal indicators for trend monitoring.
- **Incident files:** triaged fields tied to an incident.
- **Specially preserved evidence:** subset under valid preservation conditions.

Never keep all raw logs on the incident-file retention schedule.

### 17.3. Never Log Secrets Under Retention Excuses

Passwords, OTPs, active tokens, private keys, and full `Authorization` headers **must never become routine log evidence**. Short TTLs do not fix exposing secrets once logged.

### 17.4. Logs Span Multiple Systems

Logs reside in **SIEM, observability tools, object archives, SOC vendors, alert emails, notebooks, and backups**. Deleting in one dashboard does not prove all copies were handled.

### 17.5. Scoped Incident Holds

When investigating unauthorized access, preserve **only relevant events, accounts, timeframes, and systems** per decision; never flip company-wide logs to infinite retention.

## 18. Debug Logs, APM, and Telemetry

Debug logs typically have a distinct lifecycle from security evidence.

### 18.1. Data Potentially Leaked in Logs

- URLs containing emails or IDs.
- Request bodies, query parameters, response snippets.
- Stack traces, crash dumps.
- Device/IP, user-agent, session metadata.
- Ticket or lesson text attached to errors.
- Correlation IDs linking a person across services.

### 18.2. Unneeded Data Must Not Enter Initially

**Short retention does not substitute for minimization at collection.** Scrub raw payloads, secrets, and free text before logs reach APM, rather than copying personal data and promising to delete later.

### 18.3. Distinguish Log Tiers

Temporary deploy logs, normal production logs, rare error logs, and crash dumps may need **separate triggers, permissions, and limits**. Never label something “technical data” to keep it forever.

### 18.4. Observability Vendors

Logging vendors may store data in other regions with support access or sub-exports. Retention schedules must cover **destinations, contracts, rights, and vendor deletion capability**.

### 18.5. Emergency Debug Modes Must Auto-Expire

If full debug is enabled during an outage, require **approvals, timeouts, minimization, mode shutoff, and cleanup of generated logs**. Never leave verbose configs active post-incident.

## 19. Analytics, Clickstreams, and Reporting

### 19.1. Raw Events vs. Statistics

Per-click event sets carry far higher granularity and individual linkability than course completion reports. Measuring completion rates may require only **counts or properly assessed cohorts**.

### 19.2. Avoid Keeping Raw Events Just for Future Analysis

Never use “might need for ML later” as an unlimited purpose. When a new purpose arises, **reassess data and processing conditions**; never auto-extend all historical records.

### 19.3. Multi-Tier Data Pipelines

A pipeline may span **event bus → raw warehouse → transformed tables → dashboard caches → CSV exports**. Even from one source, **layers may have different limits and recipients**. Data lineage must propagate retention across every tier.

### 19.4. Effective Anonymization

Reports with large cohorts or assessed statistics may cease to be personal data under defined conditions. Yet small cells, overlapping filters, and stable IDs can **re-identify**, requiring real assessment before applying anonymous schedules.

### 19.5. Statistics Stay Valid After Source Data Expires

You may retain **appropriate aggregates** for trend analysis without retaining every source row. Record transformation criteria, scope, and quality without increasing re-identification risk.

## 20. AI Data, Models, and Inferred Data

AI systems generate **prompts, transcripts, caches, embeddings, features, inference results, training datasets, evaluation sets, model artifacts, and logs**. Avoid a generic “AI data” label with an unclear blanket period.

### 20.1. Prompts and Answers

If a tutor assistant needs only **the current turn**, do not retain long-term personal chat history by default. If chat history is a feature, define **duration, access, account closure behavior, deletion, and vendor rules**.

### 20.2. Embeddings and Vector Indexes

Vectors may link to learners or submission text; **never assume they are anonymous**. Deletion or updates of source content may require deleting/updating related vectors and retrieval caches.

### 20.3. Inferred Labels

Dropout-risk scores supporting an active course may **lose their purpose once the term ends**, even while final exam grades remain retained. Retention must follow the prediction's purpose and impact.

### 20.4. Training Data and Models

Deleting a record from the active dataset does not prove **models, feature stores, checkpoints, or evaluation exports** are unaffected. Govern lineage, rights-handling methods, and technical limits honestly. Never promise “instant model unlearning” without technical proof.

### 20.5. AI Vendors

Terms for processing regions, logging, data use, retention, and deletion vary by product/endpoint. Never assume parity with the application database.

## 21. Children, Sensitive Data, and Vulnerable Groups

Retention may require **dedicated controls** for high-risk data categories or subjects depending on context.

### 21.1. Sensitivity Does Not Create One Universal Statutory Number

Health text or children's records do not share one magic deletion day everywhere. Verify **laws, purposes, data classes, rights, and required safeguards**.

### 21.2. Narrow Purpose and Narrow Access

Sensitive support notes needed for one ticket must not be copied into academic reports or data lakes and kept on certificate schedules.

### 21.3. Data Minimization Before Retention

If a field does not need collecting, the best fix is **not collecting it**—not collecting needlessly and relying on TTLs to limit damage.

### 21.4. Third-Party Data in Records

A submission or ticket by Learner A may contain B's data. Evaluate **content and rights** during exports, retention, and deletion rather than looking only at the record owner.

## 22. Shared Data, Exports, and Recipients

### 22.1. Exports Have Independent Lifecycles

A CSV created for certificate reconciliation can reside in:

- Export worker / temp storage.
- Object storage and download links.
- Email/chat attachments.
- Staff laptops.
- Shared workspaces or file servers.
- Vendor portals or receiving systems.
- Backup/cache copies.
- BI exports or notebook artifacts.

**Deleting from the source DB does not delete all exports.** Retention schedules must identify **holders, storage locations, purposes, and end-of-life duties**.

### 22.2. Contracts and Recipient Roles

Vendors may act as processors, independent controllers, or other statutory roles. Examine **contracts, data processing terms, return/delete clauses, retention exceptions, and onward sharing**. Never assume all recipients share identical rights and schedules.

### 22.3. Sharing Evidence May Need a Different Period

Sharing registers, manifests, and receipts serving **accountability** do not need to keep full copies of transferred files. Prefer **metadata, scope, recipient, decision, status, and timestamp**.

### 22.4. Onward Processing by Recipients

If a vendor uses subprocessors or changes regions, retention must cover **all copies within obligation scope**, not just the first-hop partner.

### 22.5. Contract Termination

Distinguish **access revocation, data return, deletion confirmation, retention exceptions, and vendor backup handling**. An email saying “deleted” is confirmation only within the stated scope, not an independent audit of every copy.

## 23. Backups, Replicas, and Disaster Recovery

Backups hold **full dataset snapshots** for recovery. This is a legitimate architectural need requiring separate governance, not justification to keep all data indefinitely.

### 23.1. Forms of Copies

- Synchronous same-region replicas.
- Scheduled backups within one region.
- Multi-period versioned snapshots.
- Cold standby archives.
- Cross-region DR copies.
- Manual snapshots taken before migrations.
- Production clones copied to test environments.

### 23.2. Active Data Differs from Backup Data

A record deleted from live systems may persist in backups until backup rotation completes. Define **backup lifecycles, restore conditions, access limits, and exceptions**; never promise simultaneous erasure across every medium without mechanisms and proof.

### 23.3. Restores Must Not Resurrect Invalid Processing

After restoring an old snapshot, you may need to **replay deletion ledgers/tombstones, reinstate restriction states, and block re-sync of expired data**. Test restore workflows, not just routine delete commands.

### 23.4. Protecting Backups

Encryption, restore authorization, account/region controls, and audits are essential yet **do not replace retention schedules**. Snapshots holding full sensitive datasets remain risky when overly accessible.

### 23.5. Debug Clones Do Not Inherit Unbounded Backup Rules

A production snapshot spun up to debug a bug is **a distinct processing copy** requiring an owner, purpose, scope, location, and explicit end. Prefer synthetic or minimized datasets.

## 24. Caches, Search, Queues, and Secondary Copies

### 24.1. Caches

Caches have TTLs; yet serving cached data after access revocation can leak records despite DB updates/deletes. Verify **event-driven invalidation, user/tenant scoping, and duration limits**.

### 24.2. Search Indexes

Deleting a source record does not automatically purge search index documents or search snapshots. Implement **de-indexing, verification probes, and scoped copy cleanup**.

### 24.3. Queues and Dead-Letter Queues

Messages can carry personal data. Queue retention, retries, DLQs, replays, and consumer logs can outlive source data. Use **references instead of full payloads** where feasible.

### 24.4. Event Replay

Replaying old events can rebuild expired or restricted data. Consumers must check **current policy, rights status, and deletion markers**.

### 24.5. Device Copies and Offline Storage

Mobile apps may keep local caches, downloads, and offline bundles. Retention must coordinate **session/logout, device controls, sync/invalidation, and user disclosures**; never promise instant remote deletion from unmanaged devices.

## 25. One Record Serving Multiple Purposes

This is the most critical scenario when designing **retention by data type**.

### 25.1. Example

A learner profile's email is used for:

1. Login and operational account notices.
2. Delivering certificates for a defined purpose.
3. Managing support requests.
4. Sending marketing under separate conditions.
5. Proving transactions or service relationships within obligation scope.

If marketing ends while the account stays active, do not delete the email from auth. Conversely, auth needing the email **never justifies keeping marketing lists or sending campaigns**.

### 25.2. Purpose-Separated Design

- One authoritative identity store with narrow access.
- Distinct datasets/field sets per consumer.
- Retention policies per **purpose × dataset**.
- Usage authorization checked against current purpose/status.
- Keep only fields/evidence tied to narrow obligations when other purposes end.
- Govern exports and derived datasets.
- Lineage metadata to coordinate rights, corrections, and deletions.

### 25.3. Never Use `max(expiry)` for the Entire Raw Payload

If a few fields need longer retention to prove certifications, do not prolong **every click, prompt, draft file, and private note**. Compute limits per **actual data scope and purpose**.

### 25.4. Never Use `min(expiry)` to Violate Obligations

Conversely, picking the shortest date across a whole profile could destroy evidence under valid retention duties. Use **rule precedence, legal review, and dataset-scoped actions**, not mechanical min/max math.

## 26. Legal Holds, Preservation, and Retention Exceptions

A **legal hold** or valid preservation mechanism may suspend routine deletion for a defined subset. It requires **scope, basis, owner, and review milestone**.

### 26.1. Recommended Fields

- Hold ID and matter/basis category.
- Authorized decision maker.
- Scope of subjects, datasets, fields, and timeframe.
- Start date and release conditions.
- Purpose strictly limited to preservation.
- Narrow access controls and use restrictions.
- Affected systems and copies.
- Review owner, cadence, and audit metadata.
- Hold release workflow and schedule recalculation.
- Tracking impact on DSARs/erasure where applicable.

### 26.2. Holds Are Not New Usage Licenses

Keeping data for a legal matter does not allow analytics, marketing, or AI use. Move or isolate into **restricted preservation storage with purpose limits**.

### 26.3. Avoid Unowned Indefinite Holds

A `hold=true` flag without documentation or review conditions keeps data forever. Verify **whether the hold remains active, properly scoped, owned, and when it releases**.

### 26.4. After Hold Release

Do not assume standard retention restarts from the release date. Records may have already passed normal expiry while held; upon release, **recalculate against original triggers and policies**, then dispose if no retention ground remains.

### 26.5. Do Not Delete During Active Valid Holds

Premature deletion compromises preservation duties and investigations. Systems must **prevent disposal within the exact hold scope** without locking unrelated records.

## 27. Auditable Retention Schedule Template

The table below is a **structural example**; durations are left blank because they must be decided per real laws, contracts, and purposes.

| Data Category | Purpose | Trigger | Retention Rule | End Action | Owner |
| --- | --- | --- | --- | --- | --- |
| Session token | Session authentication | Token issued/revoked | Per approved auth policy | Revoke and purge token/cache | IAM owner |
| Account profile | Account provisioning | Account closed | Per relationship and applicable rules | Delete/strip fields; keep narrow exceptions | Product owner |
| Raw clickstream | Progress / feature tuning | Event occurred or window ended | Per approved analytics purpose | Delete raw; consider appropriate stats | Analytics owner |
| Final assessment | Certification / appeals | Finalized | Per certification and duties | Narrow archive or dispose on expiry | Education owner |
| Draft submission | Autosave drafts | Submitted/abandoned | Per draft-specific need | Delete drafts and temp files | Course owner |
| Certificate record | Certificate verification | Issued/expired | Per credential type and rules | Keep minimal; delete when expired | Certificate owner |
| Support attachment | Ticket resolution | Ticket closed | Per file/ticket type | Delete/minimize file data | Support owner |
| DSAR export | Delivering copy | Delivery completed | Per approved delivery flow | Revoke link and purge managed copy | Privacy operations |
| Security raw log | Detection / investigation | Event occurred | Per risk/incident policy | Delete raw or move to case hold | Security owner |
| Consent evidence | Choice governance | Choice changed/ended | Per valid proof needs | Keep minimal metadata / process | Privacy owner |
| Backup copy | Recovery | Backup created | Per approved backup lifecycle | Expire snapshot, protect restores | SRE owner |
| Vendor export | Recipient reconciliation | Work completed / contract end | Per DPA/contract and law | Return/delete and confirm properly | Vendor owner |

### 27.1. Additional Columns for Real Operations

**Policy ID, version, legal/business reference, sensitivity, source system, downstream copies, date rule, exception process, approver, review date, evidence ref, and implementation status**.

### 27.2. Never Treat Blank Cells as Infinite

Where retention is undetermined, status must be **`NeedsReview/Blocked`** per policy—never default `null = never_delete`.

### 27.3. Event-Based Rules Instead of Hard Numbers

A policy may require review when **an activity/relationship ends**, then evaluate obligations or criteria. Not every rule begins with an absolute day count.

## 28. Example Policy YAML with Pending-Approval Fields

~~~yaml
retention_schedule:
  schedule_id: learning_privacy_retention_v1
  language: en
  status: draft_requires_approval
  owner: assigned_data_governance_owner
  legal_review: pending
  scope:
    platform: learning_platform
    personal_data: true
  rules:
    - policy_id: session_token_v1
      data_category: authentication_session
      purpose: secure_authenticated_session
      trigger: token_revoked_or_expired
      duration_ref: approved_iam_policy_required
      disposal_action: revoke_then_purge
      systems:
        - session_store
        - applicable_cache
    - policy_id: course_raw_event_v1
      data_category: raw_course_activity
      purpose: approved_learning_analytics
      trigger: event_occurred
      duration_ref: approved_analytics_retention_required
      disposal_action: purge_or_anonymize_if_verified
      systems:
        - event_pipeline
        - warehouse_raw_zone
    - policy_id: certificate_record_v1
      data_category: certificate_verification_record
      purpose: verify_valid_certificate
      trigger: certificate_issued
      duration_ref: sector_specific_review_required
      disposal_action: assess_then_minimize_or_purge
      systems:
        - certificate_database
    - policy_id: dsar_export_v1
      data_category: temporary_subject_data_export
      purpose: deliver_subject_copy
      trigger: approved_delivery_completed
      duration_ref: approved_delivery_ttl_required
      disposal_action: revoke_download_and_delete_managed_copy
      systems:
        - protected_export_storage
  exceptions:
    legal_hold:
      requires_case_ref: true
      requires_scope: true
      requires_authorized_approver: true
      requires_review_date: true
      restrict_non_hold_processing: true
  governance:
    no_default_infinite_retention: true
    field_level_minimization: true
    review_on_purpose_or_law_change: true
    backup_restore_reconciliation: required
    vendor_retention_mapping: required
  release_gate:
    active: false
    reason: durations_and_legal_conditions_pending
~~~

**This is an illustrative template, not an active policy.** Pending items require authorized decisions. Never replace `duration_ref` with a random period or flip `status` to `approved` just to pass CI.

## 29. Hypothetical Calculation Example and Decision Diagram

A sample ticket closes on **2026-04-01**. To test algorithm logic, suppose a demo policy sets **45 calendar days** post-closure. Expiry is calculated under defined calendar rules and a consistent timezone. If the same ticket holds an attachment verifying an incident and a valid hold covers only that attachment, **not all fields or files of the ticket must be retained**.

**The number 45 is strictly for algorithm testing, not a recommended or mandatory retention period for real tickets.**

### 29.1. Diagram

~~~mermaid
flowchart TD
    A["Record or dataset needing retention decision"] --> B["Identify data category + purpose + owner"]
    B --> C{"Approved policy exists?"}
    C -- "No" --> D["NeedsReview: do not default to infinite"]
    C -- "Yes" --> E["Identify trigger and compute expiry"]
    E --> F["Check retention duties, rights, and exceptions"]
    F --> G{"Active hold or retention duty in scope?"}
    G -- "Yes" --> H["Keep needed scope, restrict use, set review"]
    H --> I["Review and release hold when eligible"]
    I --> F
    G -- "No" --> J{"Expired / purpose ended?"}
    J -- "No" --> K["Keep in scope; recheck when trigger changes"]
    J -- "Yes" --> L["Execute appropriate action per system/copy"]
    L --> M["Verify outcomes, errors, backups, and recipients"]
    M --> N["Write minimal audit metadata and close/reconcile"]
~~~

### 29.2. Meaningful Stopping Points

The diagram shows **insufficient info is a state requiring remediation**, not a silent infinite-retention branch. Retention exceptions must be **grounded and scoped**, rather than disabling cleanup system-wide.

## 30. Retention Execution Architecture in a Learning Platform

An architecture may comprise:

1. **Data catalog** mapping data categories/purposes, sources, and downstream stores.
2. **Policy registry** holding versioned schedules, triggers, actions, and owners.
3. **Trigger service** ingesting course/ticket/account closures or rights events.
4. **Eligibility evaluator** identifying records eligible for processing.
5. **Hold/exception registry** specifying preservation/restriction scopes.
6. **Disposal orchestrator** dispatching delete/anonymize/archive jobs per system.
7. **Downstream adapters** handling databases, objects, caches, search, BI, and vendors.
8. **Backup/restore controls** following approved policies and preventing post-restore resurrection.
9. **Audit evidence** logging metadata, policy versions, counts, and failures.
10. **Reconciliation dashboard** tracking backlogs, retries, mismatches, and exceptions.
11. **Change-review gate** checking shifts in data types, services, or laws.
12. **Data owner/Privacy approval** governing rules and exceptions outside cron guessing.

### 30.1. Triggers Should Be Idempotent

Emitting `account_closed` twice must not delete two out-of-scope sets. Jobs need **request IDs, policy versions, state tracking, and retry safety**.

### 30.2. Deletion Is a Workflow, Not Just a SQL Statement

A successful `DELETE` in the primary database does not verify **files, caches, indexes, warehouses, vendors, backups, and access controls**.

### 30.3. Partial Failures Must Be Surfaced

If the database succeeds while object storage fails, status must be **`partial/pending_reconciliation`**, never “all data deleted”.

## 31. Pseudocode for Scoped Retention Evaluation

~~~text
function evaluateRetention(recordRef, now):
    metadata = loadMinimalRecordClassification(recordRef)

    policy = loadApprovedPolicy(
        dataCategory = metadata.category,
        purpose = metadata.purpose,
        policyVersion = metadata.policyRef
    )

    if policy is missing or policy not active:
        return NEEDS_REVIEW_WITHOUT_DELETING

    trigger = resolveTrustedTrigger(metadata, policy.trigger)
    if trigger is unknown:
        return HOLD_FOR_VALIDATION_WITH_OWNER

    expiry = calculateExpiry(trigger, policy.durationRule)

    holds = findActiveScopedHolds(
        subject = metadata.subjectRef,
        dataCategory = metadata.category,
        recordRef = recordRef
    )

    if holds cover all or part of recordRef:
        isolateAndRestrictCoveredScope(holds)
        return HOLD_SCOPE_AND_REVIEW_SCHEDULE

    if not expiryReached(expiry, now):
        return RETAIN_UNTIL_EXPIRY

    if not currentLegalBusinessConditionsPermitDisposal(recordRef, policy):
        return NEEDS_AUTHORIZED_REVIEW

    plan = buildMinimalDisposalPlan(
        recordRef,
        policy.endAction,
        affectedSystems = metadata.dataLineage
    )

    result = executeIdempotentDisposal(plan)

    recordMinimalEvidence({
        recordReference: recordRef,
        policyVersion: policy.version,
        triggerReference: trigger.reference,
        plannedScope: plan.scope,
        completedSystems: result.completed,
        pendingSystems: result.pending,
        timestamp: now
    })

    return result.status
~~~

### 31.1. What the Pseudocode Leaves Unsolved

This is not production code: transactions, race conditions, multi-purpose data, eventual consistency, locking, authorization, backup lifecycles, legal rules, and verification are required. **Never run production purges based solely on pseudocode.**

### 31.2. Test Non-Deletion Too

Tests must ensure **unexpired records or valid holds are not deleted**. Deleting the right target while accidentally deleting another cannot pass.

### 31.3. Never Store Raw Payloads in Evidence

Store **scoped record references, policies, timestamps, counts/outcomes, errors, and exceptions** as needed. Never create a duplicate copy of deleted data just to prove deletion.

## 32. Executing Deletion or Minimization at Expiry

A trustworthy workflow needs **decision points, scoped plans, per-system handling, and reconciliation**, instead of one “Delete all” button.

### 32.1. Reference Steps

1. **Discovery:** locate exact datasets, records, subjects, and copies.
2. **Classification:** identify data type, purpose, and policy version.
3. **Eligibility:** evaluate triggers and expiry from trusted sources.
4. **Hold check:** detect preservation duties or processing restrictions.
5. **Scope planning:** separate fields/records to keep from those to process.
6. **Authorize:** enforce approvals for high-impact deletion.
7. **Execute:** delete, substantively anonymize, strip fields, or transition state per policy.
8. **Propagate:** coordinate caches, search, BI, queues, exports, and recipients.
9. **Reconcile:** verify successes, failures, and unverifiable targets.
10. **Evidence:** log policy, scope, systems, and outcomes metadata.
11. **Review:** resolve exceptions, disputes, and improve rules.

### 32.2. Soft Delete Differs from Physical Purge

Setting `deleted_at` or `is_deleted` hides records from UIs, yet **raw rows remain in storage, replicas, and backups**. When policy requires real deletion, build appropriate backend disposal and copy lifecycles.

### 32.3. Anonymization Must Be Assessed

Stripping name/email fails if rare courses, timestamps, or stable IDs allow re-identification. Perform technical and legal review before marking “anonymous”.

### 32.4. Field Reduction Instead of Retaining Whole Records

If post-course verification needs only pass status and verification code, **strip detailed answers, notes, and unnecessary metadata** while keeping fields with active purposes. Purpose-split schemas simplify this.

### 32.5. Do Not Declare Completion Before Reconciliation

A job exiting 0 while the warehouse missed the command or a vendor has not confirmed does not mean “all data deleted”. Conclusions must state **scope and assurance level**.

## 33. Interactions with Erasure, Restriction, and Rectification Requests

**Retention expiry** is a routine trigger; **rights requests** can require action at other times. The two flows must coordinate without being conflated.

### 33.1. Erasure Rights Do Not Always Delete Everything Immediately

Depending on law and context, requests may require evaluating **retention bases, purposes, exceptions, and data scopes**. Never reply “all deleted” if valid evidence remains kept or copies remain pending.

### 33.2. Processing Restriction Differs from Deletion

In some cases, data must be **retained yet blocked from certain operations**, such as during an accuracy dispute. Enforce across **APIs, search, analytics, jobs, and vendors** where decisions/laws require.

### 33.3. Rectification and Copies

Grades corrected at source may still leave stale versions in reports, exports, or receiving systems. Retention schedules need **lineage and update/restriction permissions for stale copies** within assessed scope.

### 33.4. Consent Withdrawal

Withdrawing preferences can alter conditions for **a specific purpose** without replacing all retention duties. Separate data serving only that purpose from valid choice evidence.

### 33.5. Communicating Results to Users

If records remain under valid obligations, responses must **accurately reflect the scope** per rights and law, rather than displaying “Successfully deleted” when merely hidden from the profile.

## 34. Case Study: End of a Course

**Hypothetical scenario:** An education platform holds data for 700 learners in Course X. The course ends, and operations wants to “keep all data on the certificate retention period”.

### 34.1. Actual Data

- Learner IDs and contact info.
- Course X enrollments.
- Completion status.
- Final and per-assignment grades.
- Drafts and final submissions.
- Per-lesson clickstream.
- TA notes and support threads.
- Certificate files and codes.
- Security logs, API logs, and analytics events.
- Exports sent to a certificate-printing partner.

### 34.2. Retention Questions

| Group | Right Questions |
| --- | --- |
| Completion status | Until when must course completion be proven? |
| Per-assignment scores | Needed for appeals/regrading, or only final grade? |
| Draft submissions | Needed after final submission locked? |
| Clickstream | Is progress guidance still active or finished? |
| Tickets | Any unresolved issues or complaints? |
| Certificates | What credential type and verification duties apply? |
| Logs | Separate security/debug purposes and policies? |
| Vendor exports | When must the partner delete/return? |
| Backups | Could restores reintroduce expired data? |

### 34.3. Design Approach

- Keep **minimal certificate data** under approved conditions.
- Assess final results and grading evidence separately.
- Delete drafts and clickstreams when their purposes end.
- Never use one learner's legal hold to freeze the entire course.
- Audit exports, vendors, and copies.
- Record evidence of scope and any unverifiable parts.

### 34.4. Avoid Wrong Conclusions

“All Class X data deleted” is false if certificates, backups, valid archives, or recipient copies remain. Report **conclusions by data class, purpose, and system**.

## 35. Case Study: One Email with Three Retention Periods

**Hypothetical scenario:** A user's email sits in three places.

| Place | Purpose | Trigger | Action at Purpose End |
| --- | --- | --- | --- |
| Auth database | Login and account service. | Account closed. | Handle account IDs/sessions per policy. |
| Marketing list | Optional newsletter. | Choice withdrawn or purpose ended. | Stop use; handle marketing copy per conditions. |
| Transactions/vouchers | Record of delivered service. | Transaction milestone / relationship close. | Retain obligated voucher scope, then dispose. |

### 35.1. Never Compute One Global User Expiry

Withdrawing marketing consent does not invalidate auth records. Conversely, an active account does not permit keeping marketing lists after conditions end.

### 35.2. Minimize Duplication

Use **reference IDs or purpose-scoped datasets** instead of copying full profiles into every system. Still govern linkage and access so one ID cannot enable improper cross-tracking.

### 35.3. Account Deletion Must Check All Three Places

When a user requests erasure under applicable rights, workflows must **evaluate each purpose**, rather than calling one auth DB endpoint and closing the case.

## 36. Retention Test Matrix

| Test Category | Scenario | What to Prove |
| --- | --- | --- |
| **Trigger** | Course completed, learner withdrew, account closed. | Clock start matches policy. |
| **Timezone** | Milestones near midnight across two timezones. | No early/late deletion outside approved rule. |
| **Calendar** | Month-ends, leap years, month/year durations. | Date arithmetic matches explicit rules. |
| **Version** | Policy changes after record exists. | Transition includes review, audit, and legacy rules. |
| **Multiple purposes** | One record serves two purposes. | Whole payload neither over-retained nor wrongly wiped. |
| **Field-level** | Only a few fields require retention. | Other fields disposed properly. |
| **Hold** | One record under valid legal hold. | Held scope preserved; out-of-scope follows schedule. |
| **Hold release** | Hold releases after original deadline passed. | Re-evaluated and processed; no baseless reset. |
| **DSAR** | Pre-deadline erasure request. | Evaluated for conditions/exceptions and answered accurately. |
| **Consent** | Opt-out from optional purpose. | Related processing stops without breaking other purposes. |
| **Logs** | Raw PII in debug events. | Excess not stored/sent; cleaned at expiry. |
| **Exports** | Temp file download expires. | Links and managed copies handled properly. |
| **Vendors** | Exported copies at processor. | Contractual accountability/confirmation within scope. |
| **Search** | Source record processed. | No longer surfaces improperly in index. |
| **Cache** | Logout, deletion, or access revocation. | Restricted data never served to another account. |
| **Queue** | Old event replayed. | Out-of-condition records not reprocessed. |
| **Backup** | Old snapshot restored. | Erasure/restriction states reapplied properly. |
| **Retry** | Deletion job times out then retries. | Idempotent without deleting fresh records. |
| **Partial** | DB succeeds, object storage fails. | Status marked partial with retry and reconciliation. |
| **Audit** | Disposal job finishes. | Metadata covers scope without containing deleted payload. |
| **Security** | Ordinary actor tries altering policy/hold. | Unauthorized duration edits or hold removals blocked. |
| **Monitoring** | Purge backlog grows. | Right owner alerted without leaking personal data. |

### 36.1. Testing Retained Data Matters Equally

If a system deletes 1,000 expired records while wrongly deleting 20 unexpired records, tests must fail. Write **negative assertions for ineligible records**.

### 36.2. Avoid Casual Use of Production Data

Build synthetic subjects, tenants, cases, transactions, and event histories. If production testing is ever necessary, follow **authorized procedures, narrow scope, and safety controls**.

## 37. Acceptance Criteria in Gherkin

~~~gherkin
Feature: Apply retention periods by data type and purpose

  Scenario: Draft submission purpose ends
    Given a synthetic draft has passed its trigger and approved policy limit
    And no valid retention duty or hold applies
    When the retention worker evaluates the draft
    Then the system processes the draft per policy action
    And does not delete final grades or certificates still requiring retention
    And records minimal outcome evidence

  Scenario: Single profile serves multiple purposes
    Given a synthetic email appears in auth and the marketing list
    And marketing usage conditions have ended
    And the auth account remains active under its own purpose
    When the marketing policy executes
    Then marketing email usage stops/is handled per conditions
    And auth is not deleted solely because marketing ended
    And decisions are traceable per purpose

  Scenario: Hold applies to a single record
    Given a synthetic ticket is past routine retention
    And one attachment in the ticket carries a valid case hold
    When the retention job runs
    Then the held attachment is not deleted against the decision
    And out-of-scope parts continue evaluation under their own schedule
    And the hold has an owner, scope, and review schedule

  Scenario: Hold releases after expiry passed
    Given a record passed its original limit while preserved under a hold
    When the hold is released by authorized decision
    Then the system recalculates conditions with the proper trigger and policy
    And does not restart the entire retention clock from zero
    And schedules disposal if no retention basis remains

  Scenario: Multi-location deletion
    Given a synthetic record has a primary row, search index entry, and temp export
    When the record becomes eligible for disposal
    Then relevant adapters receive scoped processing requests
    And the system tracks per-location outcomes
    And does not mark fully complete while one destination fails

  Scenario: Restoring from an old backup
    Given a test record was deleted in active data
    And an older backup remains per backup schedule
    When a snapshot is restored in an authorized environment
    Then deletion/restriction states are reapplied
    And consumers do not re-ingest records outside conditions

  Scenario: Unapproved policy
    Given a new data category lacks a valid retention rule
    When the system prepares for release
    Then the workflow opens a review request and assigns an owner
    And does not turn null duration into infinite retention
    And does not run ungrounded deletions

  Scenario: DSAR and valid retention duty
    Given a valid erasure request requires evaluation
    And certain fields fall under a scoped retention duty
    When the system computes the processing decision
    Then only the subset needed under assessed conditions is kept
    And out-of-scope fields are handled per decision
    And the response does not claim all copies vanished

  Scenario: Consistent retention calculation
    Given a demo policy defines trigger and date arithmetic
    When the job runs across two system timezones
    Then the same record yields consistent expiry decisions
    And limits never shift due to worker local time

  Scenario: Idempotent retry after failure
    Given a previous run partially processed synthetic data
    When the job retries with the same operation ID
    Then retries are idempotent by design
    And no out-of-scope data is deleted
    And audits preserve attempt history and outcomes
~~~

Scenarios model expected system behavior. **Retain or delete outcomes must still derive from authoritative retention rules**, not from test scripts.

## 38. Observability, Reconciliation, and Disposal Evidence

### 38.1. Recommended Metadata

- Retention job/operation ID.
- Data category and purpose/policy ID.
- Policy version and trigger reference.
- Dataset, timeframe, partition, or object group scope.
- Counts of records/objects evaluated, eligible, processed, and failed.
- Processed locations vs. pending locations.
- Hold/exception references without exposing confidential case content.
- Timestamp, worker/service, and verification source.
- Related incident/reconciliation or ticket links if any.
- Accurate conclusion within verified scope.

### 38.2. Never Log Payloads to Prove Deletion

Copying deleted records into audit logs **recreates personal data copies**. Use scoped metadata, counts, and appropriate technical proof.

### 38.3. “Deletion Command Sent” Is Not “Deleted”

An async job API may return accepted. Separate **requested, queued, executed, verified, partial, and failed** by evidence source.

### 38.4. Verification Limits

For end-user devices, physical printouts, or unmanaged vendor copies, absolute verification may be impossible. Record **requested/confirmed/checked**, never inflating assurance claims.

## 39. Runbook When Overdue Data Is Discovered

Suppose an audit discovers raw clickstreams for an old course remain in the warehouse past policy expiry.

### Step 1 — Verify Policy and Trigger

Check data category, purpose, version, retention conditions, and start milestone. Do not delete immediately if **valid obligations or holds** remain unreconciled.

### Step 2 — Scope the Data

Identify sources, copies, subject groups, counts, timeframes, consumers, recipients, and sensitivity. Avoid creating extra data dumps outside investigation needs.

### Step 3 — Reduce Ongoing Exposure

Depending on authority, restrict access, halt export jobs, hide datasets, or isolate overdue data during assessment.

### Step 4 — Identify Root Cause

Causes may include missing dropout triggers, failed jobs, unapproved schedules, missed vendor commands, new schemas, backup restores, or broken `last_activity` fields.

### Step 5 — Assess Impact and Obligations

Security/Privacy/Legal and Data Owners assess individual risk, incident/notification duties under law, and exception handling. Do not treat every retention defect as identical.

### Step 6 — Remediate Within Scope

Execute purges, field stripping, or archive adjustments where eligible; track copies, indexes, exports, vendors, and backup lifecycles. Keep minimal evidence.

### Step 7 — Regression and Verification

Add tests for triggers, restores, sync, counts, and access; verify fixes did not **wrongly delete ineligible records**.

### Step 8 — Close and Prevent Recurrence

Record conclusions, processed counts, unverifiable portions, owners, backlogs, policy/code changes, and review dates. Never close simply because a cleanup script returned 0.

## 40. Privacy Risk Assessment of Retention Schedules

### 40.1. Risk Scenario

> “A platform stores all learning activity as raw events indefinitely. A warehouse copy is broadly shared with teams not directly responsible, increasing risks of behavioral profiling, purpose creep, and inability to fulfill rights requests on legacy data.”

### 40.2. What to Evaluate

- Identifiability, sensitivity, and subject volume.
- Linkability with auxiliary datasets.
- Impacts of over-retention, wrongful deletion, or inability to delete.
- Vulnerable groups or children's data.
- Permissions and recipients at source and downstream.
- Storage regions, vendors, DR, AI, and model artifacts.
- Purposes/processing conditions, rights, and transparency.
- Evidence of active enforcement controls.
- Residual risk after testing, not just on paper.

### 40.3. PIA/DPIA and Change Reviews

For major changes to purposes, sensitive data, AI/profiling, subject scale, recipients, or retention, screen for impact assessments under **applicable laws and programs**. No single day threshold in this lesson decides every DPIA.

### 40.4. Goal Is Not Fastest Deletion at Any Cost

Sound retention means **minimum necessary and lawful**, preserving accuracy, accountability, and rights. Deleting records under a valid hold can be just as severe as over-retention.

## 41. Meaningful Operational Metrics

| Metric | Reference Calculation | Pitfall to Avoid |
| --- | --- | --- |
| **Schedule coverage** | Datasets/fields with approved rules / inventoried in-scope datasets. | Ignoring logs, AI, SaaS, backups. |
| **Unclassified data** | Data groups missing purpose/trigger/owner. | Null must not become infinite retention. |
| **Overdue objects** | Past-due unprocessed items per policy, excluding holds. | Counting valid holds as unclassified defects. |
| **Disposal success** | Processed & reconciled items / eligible items. | API accepted ≠ completed. |
| **Partial processing backlog** | Failures in downstream adapters. | Never fold into overall success. |
| **Hold review coverage** | Holds with active owner, scope, and review. | Unmonitored infinite holds. |
| **Restore regression coverage** | Restore drills verifying rights/deletion replay. | Don't just test whether restored data is readable. |
| **Vendor deletion tracking** | Out-of-scope items with recipient responses/proof. | Don't equate every attestation with independent audit. |
| **Trigger accuracy** | Records with trusted policy-aligned milestones. | Never use `created_at` for everything. |
| **Retention drift** | Datasets/regions/services diverging from policy. | Don't check only primary databases. |
| **DSAR integration** | Rights requests looked up and processed across data lineage. | Never disclose other people's raw records. |
| **Audit minimization** | Evidence contains no unnecessary payloads or secrets. | Never build a shadow PII store to boost KPIs. |
| **Unreviewed exceptions** | Holds or retention overrides lacking justification. | Don't treat a low count as good if nothing is detected. |

Every metric requires **a denominator, owner, cadence, and remediation action**. Zero does not prove there is no overdue data if inventory coverage is incomplete.

## 42. Common Mistakes to Avoid

| Misconception | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| “All account data keeps the same period.” | Multiple purposes and obligations apply. | Classify by purpose/field. |
| “Active account means keep every event.” | Behavioral data has its own purpose. | Separate trigger for raw events. |
| “Closing an account deletes everything at once.” | Valid vouchers, certificates, or holds may apply. | Process by purpose and scope. |
| “Archived means deleted.” | Data still exists and remains recoverable. | Separate archive and disposal schedules. |
| “Hashing emails makes them anonymous.” | Can be probed or re-linked. | Evaluate actual identifiability. |
| “All logs must be kept forever for safety.” | Increases risk without a tied purpose. | Keep only raw/case evidence as needed. |
| “One retention duty blocks deleting any column.” | The duty may apply only to a narrow subset. | Split fields and restrict access. |
| “Consent withdrawal deletes every record immediately.” | Other purposes or obligations may differ. | Determine conditions per purpose. |
| “DB retention TTL applies to warehouses and vendors.” | Copies have separate lifecycles. | Data lineage and propagation. |
| “Soft delete means fully deleted.” | Raw data still remains in many places. | Describe processing level and verify. |
| “Backups can be kept as long as desired.” | Backups are copies with purposes and schedules. | Lifecycle, access controls, and restore safeguards. |
| “Just bump the expiry date after every read.” | Easily creates infinite retention. | Defined and tested triggers. |
| “Hold=true is reason to keep forever.” | Lacks scope, owner, and review. | Holds with decision, review date, and release. |
| “Once deleted at source, reply complete.” | Caches, exports, vendors, or backups may remain. | Reconciliation by scope. |
| “AI-generated data is not personal data.” | May relate to individuals or inferences. | Classification, retention, and lineage. |
| “Having an audit log means data was deleted.” | An audit is a trail, not proof across systems. | Verifiable disposal and stated limits. |

## 43. Practical Scenarios

### Scenario A — Clickstream Kept on the Certificate Schedule

Per-minute click data is kept on the same schedule as certificate records because both belong to the same learner.

**Guidance:** Examine the purposes of clickstream versus certificates, data minimization, triggers, and keeping only minimal outcomes.

### Scenario B — Closed Ticket Still Retains Sensitive Files

Support closed the case, yet ID document images remain in cloud tickets and exports.

**Guidance:** Files may carry separate retention; process source, objects, vendors, and copies.

### Scenario C — Dropped-Out Learner Accounts

A learner leaves the program without completing, so `course_completed_at` is never set and the deletion job never triggers.

**Guidance:** Add triggers for withdrawn/relationship-ended or separate states, rather than relying on a milestone that never arrives.

### Scenario D — Marketing Opt-Out Withdrawal

A user withdraws marketing consent while continuing to learn and log in normally.

**Guidance:** Stop processing for the linked purpose without deleting auth data that still has separate grounds. Check consent choice evidence per purpose.

### Scenario E — System-Wide Legal Hold

One person's complaint leads an admin to lock the entire database and all logs indefinitely.

**Guidance:** Holds need subject/data/timeframe scope, an owner, and reviews; out-of-scope data continues on schedule.

### Scenario F — Restored Data Resurrects Deleted Records

An old backup brings previously erased data back into the search index and AI feature store.

**Guidance:** Restores must reapply deletion/restriction state before consumers read them again.

### Scenario G — DSAR File Still Has an Active Link

After sending a copy to an authorized requester, the download link remains active indefinitely.

**Guidance:** File delivery carries its own TTL/ACL and responsibilities, separate from the DSAR case record.

### Scenario H — Unowned AI Training Dataset

A team keeps embeddings and prompts for years after an experimental model ends “for future research”.

**Guidance:** Requires a new purpose/assessment, owner, retention, data class, vendor review, and handling of outputs/model artifacts.

### Scenario I — Accidental Deletion of Certificate Records

An account deletion job also wipes the certificate ledger, preventing learners from verifying issued credentials even though the workflow requires retaining them.

**Guidance:** Separate records by purpose and scope; maintain negative tests and valid policy checks before deletion.

### Scenario J — Debug Logs Sent to a Vendor

The app deletes production logs, yet the APM vendor still retains exported payloads.

**Guidance:** Data-flow inventory, vendor retention, pre-logging data minimization, and reconciliation of received copies.

### Scenario K — Retention Period Changed After Launch

A new policy shortens retention for raw analytics, yet 10 years of legacy data remain in the warehouse.

**Guidance:** Controlled migration/backfill and legacy record resolution are required, not just applying rules to new data.

### Scenario L — Small Report Identifies an Individual

Data keeps an aggregated report for a course with only one learner and assumes privacy retention does not apply.

**Guidance:** Evaluate re-identification via small cohorts and overlapping filters.

### Scenario M — Support Emails Re-Trigger Expiry

Each time a bot sends an auto-reply, `last_activity` updates and the ticket never expires.

**Guidance:** Define triggers via valid business activity, not every automation.

### Scenario N — Deletion Job Runs Only Once

Object storage fails during one purge run, yet the system still marks `completed` and skips retries.

**Guidance:** Partial states, idempotency, queues, and per-adapter reconciliation.

## 44. Self-Check Questions

**Q1.** Why can one learner have multiple retention periods?

*Hint:* Different data categories serve distinct purposes, triggers, and obligations.

**Q2.** Is an archived copy considered fully deleted?

*Hint:* No; the data still exists and remains recoverable.

**Q3.** Why is the retention trigger just as important as the day/year count?

*Hint:* Without knowing which event starts the clock, expiry cannot be determined consistently.

**Q4.** Can a log's retention reset whenever staff read it?

*Hint:* Not automatically; valid policy triggers are required.

**Q5.** Does a legal hold on Ticket A extend retention for all of Learner A's data?

*Hint:* Not by default. It must follow defined scope and retention conditions.

**Q6.** If an account is deleted, must certificates always be deleted at the same time?

*Hint:* Depends on purposes, obligations, and scope; evaluate certificate type.

**Q7.** Why might security logs and debug logs carry different schedules?

*Hint:* Different purposes, granularity, and risk profiles.

**Q8.** Does hashing emails automatically make data anonymous?

*Hint:* No; values can be probed or linked via auxiliary data.

**Q9.** Once the database purges records, where else must be checked?

*Hint:* Caches, indexes, queues, BI, exports, AI, backups, vendors, and devices.

**Q10.** If a deletion job partially succeeds, may it be marked complete?

*Hint:* No. Track pending items and reconcile.

**Q11.** Can withdrawing consent for one purpose affect other activities?

*Hint:* Evaluate conditions per purpose; neither blanket-apply nor ignore linked activities.

**Q12.** Why must unexpired data also be tested?

*Hint:* To prevent accidental deletion of information still validly required.

**Q13.** When rules change, how is legacy data handled?

*Hint:* Review historical applicability, run migrations/recalculations, track exceptions, and test.

**Q14.** How does a sound retention schedule connect to Privacy by Design?

*Hint:* Purpose from design time, minimization, rights, copy governance, erasure, and verification.

## 45. Retention-by-Data-Type Implementation Checklist

### 45.1. Before Approving a Schedule

- [ ] Inventoried data across databases, files, logs, analytics, AI, and copies.
- [ ] Every data category has a clear purpose and owner.
- [ ] No vague “keep in case needed in the future” purpose remains.
- [ ] Applicable laws, contracts, and obligations identified for the exact scope.
- [ ] Sensitive, children's, and third-party data reviewed where relevant.
- [ ] Raw events, final outcomes, certificates, and evidence separated.
- [ ] Triggers defined with reliable sources, timezones, and consistent math.
- [ ] Blank durations never treated as infinite retention.
- [ ] Multi-purpose fields in one table have separation/minimization plans.
- [ ] Retention actions and review schedules defined, not just expiry dates.
- [ ] Approvers and policy versions recorded; unapproved drafts do not trigger purges.
- [ ] Triggers exist for dropouts/closed relationships, not just completions.

### 45.2. Systems and Copies

- [ ] Mapped to object storage, caches, search indexes, queues, and DLQs.
- [ ] Warehouse, BI, exports, notebooks, and model artifacts have rules.
- [ ] Vendors/clouds/subprocessors have retention terms and duties.
- [ ] Backups/replicas/DR have lifecycles and restore plans preventing resurrection.
- [ ] Data on offline devices / managed workspaces reviewed.
- [ ] Permissions separate active processing from narrow obligation preservation.
- [ ] Moving to archive is never treated as proof of deletion.
- [ ] Temporary exports and expired links have cleanup mechanisms.
- [ ] Changes in purpose, schema, region, or recipients trigger reviews.

### 45.3. Rights and Exceptions

- [ ] Erasure, rectification, and restriction requests evaluated by law and context.
- [ ] Consent and notice records have separate schedules for appropriate purposes.
- [ ] DSAR records separate metadata from data exports and verification IDs.
- [ ] Holds have basis, scope, owner, access limits, and review dates.
- [ ] Hold release recalculates rules without arbitrarily resetting clocks.
- [ ] Obligated retention data is blocked from unconditional reuse for other purposes.
- [ ] Honest response procedures distinguish processed parts from exceptions.

### 45.4. Execution and Testing

- [ ] Policy registry, versioning, and owners exist.
- [ ] Trigger events are trusted and idempotent.
- [ ] Disposal jobs enforce scoping, dry-runs/validation where needed, and retries.
- [ ] Tests protect unexpired data and active holds.
- [ ] Tests cover partial failures, race conditions, and calendars/timezones.
- [ ] Tests cover multiple purposes and field-level retention.
- [ ] Tests cover deletion at sources, caches, indexes, BI, and exports.
- [ ] Restore/DR game days verify tombstones appropriately.
- [ ] Audits avoid copying processed raw data or tokens.
- [ ] Reconciliations track pending/unknown locations.
- [ ] Alerts detect overdue data, orphan data, and policy drift.
- [ ] Runbooks and owners handle overdue data, wrongful deletion, or undeletable data.

## 46. Summary

**Retention by data type** turns storage limitation into **an enforceable and verifiable schedule**. A record is not just a table name and creation date; it binds to **purposes, data categories, obligations, triggers, scopes, recipients, copies, and end-of-life actions**. Consequently, account profiles, progress, raw events, grades, certificates, support, consent, DSARs, logs, AI, and backups must not share one default clock.

A sound system does not merely **delete past expiry**; it **retains obligated subsets properly**, limits permissions when only evidentiary purposes remain, handles subject requests conditionally, eliminates forgotten copies, and **tests that data does not reappear after restores or replays**. Legal holds require scope and review, while splitting data by purpose prevents both over-retention and wrongful deletion.

In module **SECURITY_DATA_PROTECTION_PRIVACY**, a retention schedule is **Privacy by Design** across the data lifecycle: **collect only what is needed, be transparent on purpose, govern recipients, limit processing, support rights, minimize retained data, and prove deletion/restriction within verifiable boundaries**.

**Conclusion:** A good retention schedule is not the table with the most numbers, but **a justified set of decisions matched to data type and purpose, anchored by clear triggers, propagated across copies, bounded by reviewed exceptions, and backed by proof that systems genuinely process data when no reason to retain remains**.
