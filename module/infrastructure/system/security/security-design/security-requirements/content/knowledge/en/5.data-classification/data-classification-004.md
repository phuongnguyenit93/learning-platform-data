# Personal Data

## 1. Objectives and scope

In the **Data Classification** chapter, personal data must be identified by the ability to link information to an individual in the actual context of use. Field names or storage locations are not enough to determine protection levels: a learner ID that displays no name can still lead to a complete profile when joined with other data.

The goal of this lesson is to translate personal data identification and classification into **specific, measurable, and verifiable security requirements**. Learners will practice identifying data requiring protection, describing risks, selecting architectural boundaries, and setting acceptance criteria for authentication, authorization, data processing, logging, and recovery.

After this lesson, learners can:

- Distinguish direct identifiers, indirect identifiers, inferred data, and transformed data.
- Build a data record by purpose, data subjects, processing flows, storage locations, and retention periods.
- Evaluate confidentiality, integrity, availability, and consequences for individuals.
- Write verifiable requirements for access control, data export, retention, deletion, and recovery.
- Trace from data fields to threat scenarios, requirements, and test evidence.

Classification in this lesson serves security design. Illustrative tier labels and durations are conventions of a hypothetical system, not legal definitions or universal thresholds.

## 2. Identifying personal data in context

### 2.1. Working concept

Within the scope of this lesson, **personal data** is information attached to or usable to identify an individual, directly or when combined with other information in the processing context. Evaluation must consider who can access the data, what other information sources they have, and what join operations they can perform.

For example, the string `learner_8f2c` appears to be merely a technical code. However, if support staff can look up this code to obtain a name and email, the activity history attached to the code must still be managed as data relating to an individual.

Do not ask only "does this field contain a name?". More useful questions are:

- Can the same person be recognized, distinguished, or tracked across activities from this data?
- Can the data be joined with accounts, devices, locations, or another information source?
- Who holds the mapping table, query rights, or auxiliary knowledge to perform that join?
- Does the data reveal anything about that person's behavior, capabilities, circumstances, or relationships?
- How do identifiability and consequences change if the dataset is exported in bulk?

### 2.2. Common forms

| Data form | Examples in an online learning platform | Why it must be considered |
|---|---|---|
| Direct identifiers | Full name, email, phone number | Can contact or match an individual relatively directly |
| Internal identifiers | Account ID, learner ID, support ticket ID | Allows joining records and typically has a path to identity |
| Device and access traces | IP address, login timestamp, device ID | Can support identification or activity linking depending on auxiliary data |
| Activity data | Enrolled courses, assignment history, learning progress | Describes behavior and outcomes of the person tied to the account |
| Inferred data | Competency assessments, dropout risk predictions | New information inferred from other data that can affect how learners are treated |
| Free-form content | Support messages, self-introductions, attachments | May contain unexpected information, including about other people |
| Account-linked authentication data | Password verification data, recovery tokens, auth secrets | Both relates to an individual and can open access privileges; requires a separate protection layer |

Personal data does not reside solely in the `users` table. It can appear in URLs, logs, backups, search indexes, exports, email notifications, analytics tools, and datasets used for testing.

### 2.3. Evaluating linkability

A record containing only study timestamps and a class code may be difficult to identify in isolation. When joined with a public class schedule or a small class roster, identifiability can increase. Therefore, a dataset's protection level cannot be inferred from each column independently.

```text
[Learner ID + progress] ----+
                          +--> [Learning profile tied to a specific person]
[Learner ID + email] -----+
```

Both read permission on each dataset and permission to join datasets must be examined. Splitting tables while letting the same account freely query all tables does not create a meaningful protection boundary.

## 3. Distinguishing personalness, sensitivity, and criticality

### 3.1. Personal data does not share a single protection level

Personalness answers whether data relates to an identifiable person. Sensitivity and criticality answer how severe the consequences are if the data is exposed, altered, or becomes unusable.

An instructor's name approved for public display is still information relating to an individual. Purposeful publication does not mean all other information about the instructor is also public, or that the profile's integrity does not need protection.

Conversely, login credentials or recovery tokens can create account takeover risk even when the secret string itself shows no username. The "personal data" label does not replace the "authentication secret" label. A piece of data may require multiple control attributes simultaneously.

### 3.2. Assessing by consequences

| Property | Evaluation questions | Example consequences |
|---|---|---|
| Confidentiality | Who is allowed to know the data? What impact arises from exposing one record or the whole set? | Exposure of emails, schedules, private communications, or academic results |
| Integrity | Who is allowed to edit? Which decisions can inaccuracies alter? | Scores tampered with, notification emails altered, certificates wrongly issued |
| Availability | When do users or business processes need the data? Can lost data be recovered? | Unable to access progress, unable to verify results before registration deadlines |
| Blast radius | How many people does a single flaw affect, and for how long? | Export file containing an entire organization's data is wrongly shared |
| Combinability | Which sources help identify or infer additional information? | Joining progress, access history, and organizational profiles to infer personal behavior |

For inferred data, also examine provenance, calculation time, and error potential. A predicted "dropout risk" label is not a guaranteed fact about the learner; access rights and using the label for decision-making must be determined separately.

### 3.3. An illustrative classification convention

Suppose the design team uses four levels for **access and disclosure control**, while recording integrity and availability requirements separately:

| Illustrative level | Usage meaning | Examples | Controls to derive |
|---|---|---|---|
| Approved public | Permitted for display to everyone within defined scope | Approved instructor display name and bio | Publication control, editing control, and permitted public fields |
| Role-restricted | Readable only by personnel with appropriate business relationships | Learner names and IDs on the roster of the assigned instructor's class | Restrictions by class, organization, function, and identity |
| Highly restricted | Disclosure has major consequences or aggregates extensive personal info | Contact profiles, detailed grades, private support content, multi-person exports | Fine-grained permissions, export control, retention, and access auditing |
| Authentication secret | Data usable to open or recover access | Recovery tokens, authentication secrets | Excluded from normal responses; specialized protection and revocation capability |

This is an illustrative convention, not a mandatory labeling scheme. In real records, the last level may be expressed as an additional attribute rather than a rung on a single scale. What matters is that the label leads to concrete controls and has an accountable approver.

## 4. Documenting data records and tracking copies

### 4.1. Minimal record template

| Record field | What must be clarified |
|---|---|
| Data ID and name | Stable identifier for the dataset or field group |
| Described subjects | Learners, instructors, contacts, or people mentioned in content |
| Purpose | Specific function needing the data; other purposes must request separate internal approval |
| Source | User input, external service, system observation, or inference model |
| Identifiability | Direct identifying fields, link keys, auxiliary sources, and who can join |
| Classification level | Access control level, integrity and availability requirements, and rationale |
| Flows and locations | Databases, caches, logs, indexes, queues, exports, vendors, and backups |
| Access | Identities, roles, relationship to subject, operations, and permit conditions |
| Lifecycle | Collection time, end-of-purpose conditions, retention period, deletion, and recovery handling |
| Accountability and evidence | Purpose decision-maker, operations team, security requirements, and verification evidence |

Do not put real personal data or real secrets into example records. Use field names, synthetic data, and reference IDs pointing to appropriate management systems.

### 4.2. Example record

Suppose an online learning platform serves multiple organizations. Each learner belongs to one organization; instructors may view only necessary info for assigned classes. Support staff may access profiles only under support requests with defined scope.

| ID | Data group | Purpose | Classification and rationale |
|---|---|---|---|
| PD-01 | Account ID, name, contact email | Login, profile display, sending notifications | Email and contact profile are highly restricted; display name is public only if approved for that purpose |
| PD-02 | Course enrollments, progress, per-assignment scores | Displaying results and managing learning | Restricted by class relationship; detailed scores require strict read and edit limits |
| PD-03 | Access events, timestamps, IP | Incident detection and investigation | Personal-related data; only teams with investigation duties may query needed parts |
| PD-04 | Support content and attachments | Resolving user-reported issues | Highly restricted because free-form content may hold unexpected info |
| PD-05 | Personal profile export file | Letting users view and download data within their own scope | Highly restricted because it bundles information and is easily copied/forwarded |
| SEC-01 | Recovery tokens and password verification data | Authenticating or recovering access | Authentication secret; must not be placed into normal profile exports |

These business boundaries are inputs to security requirements. If reports for organization managers are needed later, roles, data fields, and readable scope must be specified additionally; never automatically open all data to everyone holding a manager role.

### 4.3. Data flows and control inheritance

```text
[Learner] -> [Profile API] -> [Database]
                  |               |
                  |               +--> [Cache / search index]
                  |               +--> [Export generation job]
                  |               +--> [Backups]
                  +--> [Event logs]

[Notifications] -> [Minimal data] -> [External email service]
```

Copies, inferred fields, and joined datasets must be re-evaluated. If an export file retains email and academic results, its protection level cannot be lowered simply because it is a "temporary file." If email is removed while retaining a learner ID that can be reverse-looked up, the information remains linkable.

Conversely, it is not necessary to mechanically keep every source-data control when a transformation genuinely reduces risk. Changing classification levels must be based on output analysis, access conditions, and appropriate evidence.

## 5. Masking, tokenization, and anonymization

Transformation techniques solve different problems. Describe accurately the conditions under which they protect and the residual risks that remain.

| Technique | Example | Limitation to state in requirements |
|---|---|---|
| UI masking | Displaying `n***@example.invalid` | If the API still returns the full email, callers with API access still receive the raw data |
| Encryption | Storing contact fields in encrypted form | Parties with decryption rights can still read; does not make data anonymous |
| Identifier tokenization | Replacing email with learner ID and keeping a separate mapping table | Must protect the mapping table, join permissions, and other linkable traces |
| Aggregation | Reporting only completion counts per group | Small groups or overlapping queries can expose personal info |
| Synthetic data | Generating profiles and learning results not based on real records | Must ensure generation or sampling does not accidentally copy real data |
| Context-evaluated anonymization | Transforming so identifiability is prevented under evaluated assumptions | Must consider multiple fields, auxiliary sources, publication mode, and inference; dropping names is not enough |

**Tokenizing identifiers does not equal anonymization.** If the system still holds a mapping table or traces can still be joined to identify someone, the data must continue to be managed according to that linkability.

Hashing emails also does not automatically eliminate identifiability. Emails can be guessed and matched; a stable hash can even help join multiple datasets. To use transformation techniques to reduce control levels, state the adversary model, auxiliary information, and verification checks rather than merely naming an algorithm.

For example, a rule "do not display groups under 10 people" can be a risk-reduction measure for a specific report. It does not by itself prove the report is anonymized: viewers can compare multiple filters or timestamps to deduce one person's data. Evaluate the entire permitted query set, not just individual result cells.

## 6. Translating classification into security requirements

### 6.1. Verifiable requirement structure

Each requirement should state an ID, protected data, applicable conditions, mandatory behavior, implementation ownership, and acceptance method. When using metrics, specify the measurement start point and observable outcome.

```text
Data -> Protection objective -> Threat -> Risk
     -> Requirement -> Architectural mechanism -> Test / evidence
```

Example: PD-02 contains per-assignment scores; the objective is that only personnel with appropriate duties may read and edit; the threat is a learner changing the profile ID in the URL; the risk is exposing others' scores; the requirement is verifying subject relationship on every request; evidence is testing cross-account, cross-organization, and multi-endpoint access.

Statements like "secure user data," "only authorized users can view," or "delete when not needed" do not specify enough test conditions. The requirements below concretize this for the hypothetical system; all numbers must be confirmed upon application.

### 6.2. Authentication and actions requiring re-verification

**REQ-PII-AUTH-01:** Every API reading or modifying private profiles must identify the caller via an application-accepted authentication mechanism before performing access. Requests missing credentials, with expired sessions, or with invalid credentials must not return private profile fields.

**REQ-PII-AUTH-02:** Before creating a profile export file or changing a contact email, the user must have a successful identity re-verification within the past 5 minutes, bound to the exact account and session. Tests must prove that a valid session without re-verification, or with an expired re-verification, cannot perform the action.

Successful authentication indicates only that the caller is recognized under the chosen mechanism. It does not prove the caller may read every profile; authorization must still run against the specific object.

### 6.3. Authorization by object, field, and relationship

**REQ-PII-AUTHZ-01:** Learners may read only personal profiles, progress, and scores belonging to their own account. The server must obtain identity from trusted authentication context and check permissions on the requested object; never use a browser-sent user ID as proof of ownership.

**REQ-PII-AUTHZ-02:** Instructors may read only class rosters and learning results needed for their currently assigned classes within the correct organization. Responses must not contain private contact fields, support content, or authentication secrets outside the approved function scope.

**REQ-PII-AUTHZ-03:** Support access is bound to a support ticket ID, the permitted profile set, and a maximum duration of 2 hours. Authorization checks must apply upon access, including via file download APIs and background jobs, not solely on the ticket-opening screen.

Acceptance criteria must cover: swapping profile IDs to another person; swapping organization IDs; list queries, search, and exports; requesting additional fields; using file links after permission expiration; and calls concurrent with permission revocation. The system must not reveal forbidden fields via error messages or partial responses.

Caches must also have clear data and permission scopes. For example, a profile response cache sharing keys across two organizations can leak data even when database queries check permissions properly.

### 6.4. Minimization and purpose control

**REQ-PII-DATA-01:** The account creation API shall accept only the field set approved for registration. Every stored field must have a purpose, user group, and retention condition in the data record. Fields outside the input contract must be rejected or stripped per specified behavior; tests must verify they are not saved into databases, logs, or background events.

**REQ-PII-DATA-02:** The email sending service receives only the recipient address, template ID, and minimal parameters for the corresponding notification. Do not pass the entire profile, detailed scores, or support content merely for coding convenience. Data used in contract testing must be synthetic.

**REQ-PII-DATA-03:** Operational data must not automatically move to development or test environments. If a real processing flow requires special source data, scope, transformation, authorized viewers, and duration must be approved beforehand; routine testing uses synthetic data.

Reducing field counts is insufficient if a free-text field accepts arbitrary content. For support content, design input guidance, access restrictions, attachment handling, and safeguards to keep that content out of logs or out-of-scope observability tools.

### 6.5. Protection in transit and at rest

**REQ-PII-CRYPT-01:** Flows carrying private profiles across network connections identified in the data diagram must use encryption and endpoint authentication per approved configuration. Connections to services with untrusted certificates or hostname mismatches must fail; there must be no automatic fallback to unencrypted transport.

**REQ-PII-CRYPT-02:** Databases, backups, and export file stores must be encrypted at rest per approved mechanisms. Store administration permissions and key usage permissions must be defined; tests using unprivileged identities must show data cannot be read or decrypted via that access path.

Specifications must describe where data is decrypted for processing, who has read access, and where plaintext may appear such as memory, temporary files, or error logs. Disk encryption does not stop an application from returning data to the wrong person and does not replace authorization requirements.

Password verification data requires dedicated password-hashing mechanisms per authentication policy; recovery tokens require separate lifecycles and invalidation capability. Do not include these items in profile export workflows merely because they reside in the same account table.

### 6.6. Protecting integrity

**REQ-PII-INT-01:** Learners must not be able to update their own scores or roles via the profile-editing API. The editable field list must be determined on the server side; sending extra `score`, `role`, or `organizationId` fields must not alter protected values.

**REQ-PII-INT-02:** Changing an email must pass verification of the new address before that address can be used for access recovery. Verification codes must bind to account, target address, purpose, and expiration, and succeed only once.

**REQ-PII-INT-03:** Score changes by authorized personnel must record actor, target, timestamp, reason, and result. Before-and-after change evidence must be stored only in a location with access rights matching score sensitivity, rather than dumping full details into general application logs.

Testing must attempt out-of-scope field updates, using another account's verification code, reusing consumed codes, and sending two concurrent verification requests. Passing a single valid update does not prove unauthorized update paths are blocked.

### 6.7. Investigation logging without redundant copies

**REQ-PII-LOG-01:** Events for reading profiles under support permissions, generating exports, changing permissions, changing emails, and processing deletions must record actor ID, internal object ID, operation type, timestamp, result, and correlation ID. Do not record profile contents, passwords, tokens, full emails, or export file contents in general event logs.

**REQ-PII-LOG-02:** Audit logs are retained for 90 days for the investigation purpose defined in the example, queryable only by teams with appropriate duties. Log queries and exports must also be access-controlled. Internal IDs in logs remain classified according to their linkability to individuals.

Verify using synthetic data with easily recognizable marker values: run success, error, and denied flows, then check logs across all locations declared in the diagram. Never write real sensitive values into another search system just to test for leakage.

### 6.8. Data exports and copy control

**REQ-PII-EXPORT-01:** Personal export files may contain only data belonging to the authenticated account and the permitted export field list. They must not contain authentication secrets, others' content, or unapproved internal fields. Background jobs must preserve bindings between requester, organization, data scope, and export output.

**REQ-PII-EXPORT-02:** Files may be downloaded only through an authenticated access point checking permissions on every download. Maximum download lifetime is 15 minutes from when the job transitions to ready state. After expiration or when the export request is canceled, the download endpoint must deny access; the file must be deleted from active storage within at most 24 hours of expiration or cancellation.

The example design does not rely solely on a long unguessable URL for authorization. The file store is non-public; the download endpoint verifies account, current permissions, status, and expiration. If using pre-signed links enabling direct download, revocation capability and corresponding verification must be re-specified rather than assuming job cancellation automatically invalidates the link.

Testing covers downloading with another account, swapping job IDs, accessing the store directly, downloading before ready, downloading after expiration, and downloading after permission revocation. Verify file contents as well, not just HTTP status codes.

### 6.9. Retention, deletion, and recovery

Retention periods must have a clear starting milestone, such as end of processing purpose or validation of a deletion request. Data still needed for an approved purpose must have its own scope and duration; never use an undefined exception to keep all profiles forever.

**REQ-PII-LIFE-01:** For data approved for deletion, the system must block access through routine business flows immediately upon receiving a valid deletion request, and delete from active stores within 24 hours. Active store scope includes databases, caches, indexes, and export files within the deletion scope. Each location must have completion confirmation or trackable error status.

**REQ-PII-LIFE-02:** Backups containing data in deletion scope expire within at most 35 days. The system maintains an appropriately protected deletion control ledger containing only minimal information to reapply deletion. Before a restored copy is opened to users, deletion requests and access restrictions arising after that backup's timestamp must be applied.

**REQ-PII-REC-01:** For learning data still within retention, illustrative recovery targets are RPO at most 24 hours and RTO at most 4 hours. RPO is the maximum acceptable data loss measured in time; RTO is the target time to restore operations after an outage. Measuring RTO must include permission checks and processing relevant deletion requests before reopening the service.

The deletion control ledger may also contain personal-related data, so it needs its own access permissions and lifetime. It must be available during recovery and appropriately protected from being overwritten by older state during the same restore. If this mechanism cannot be built, recovery requirements must be redesigned or the gap recorded for risk decision.

Verify lifecycle by seeding synthetic data across declared stores, confirming deletion, measuring times, querying across all still-allowed flows, and drilling recovery from a backup prior to deletion. Deleted data must not reappear through the newly restored service. A `deleted=true` flag alone does not prove deletion across all in-scope copies.

## 7. Traceability matrix from risk to verification

| Data and risk scenario | Related requirements | Architectural mechanism | Acceptance evidence |
|---|---|---|---|
| PD-01, PD-02: Swapping profile ID to read others' info | REQ-PII-AUTH-01, REQ-PII-AUTHZ-01, REQ-PII-AUTHZ-02 | Server-side object relationship checks; field limits; scoped caching | Cross-account, cross-class, cross-org tests; field and cache response checks |
| PD-02: Altering scores or roles by adding payload fields | REQ-PII-INT-01, REQ-PII-INT-03 | Allowlisted update contracts; separate permission checks for score edits | Submitting prohibited fields; before/after data checks; trail reconciliation |
| PD-03, PD-04: Leakage via logs and investigation tools | REQ-PII-LOG-01, REQ-PII-LOG-02 | Log field allowlists; restricted log store; separation from business data | Error-flow tests with synthetic data; log inspection; unauthorized query tests |
| PD-05: Export downloaded by wrong person or after permission expiry | REQ-PII-AUTH-02, REQ-PII-EXPORT-01, REQ-PII-EXPORT-02 | Identity-bound jobs; private store; download endpoint checking rights and expiry | File content checks; wrong-account, expired, canceled, and direct-store tests |
| PD-01, PD-02: Data routed to unapproved purposes | REQ-PII-DATA-01, REQ-PII-DATA-02, REQ-PII-DATA-03 | Data contracts, minimal mappers, environment isolation | Payload and event tests; purpose records; confirmation test data is synthetic |
| Confirmed-deleted data reappears after recovery | REQ-PII-LIFE-01, REQ-PII-LIFE-02, REQ-PII-REC-01 | Store tracking; deletion control ledger; gating service reopening until processed | Deletion and recovery drills; per-store state reconciliation; time measurement |

Each requirement needs an implementing team and an accountable acceptance owner. For example, the API team implements permission checks, the data team manages store lifecycles, the platform team manages file stores and recovery, and business owners define purposes and usage scope. Responsibilities must be agreed upon; team names in a table do not create commitments by themselves.

If a requirement cannot be met, the record must state affected data, residual risk, compensating controls, authorized decision-maker, and review date. Never downgrade classification to make an under-controlled design appear compliant.

## 8. Maintaining requirements across the development lifecycle

Classification must be reviewed whenever identifiability, purpose, permissions, or data locations change. The following changes can invalidate older evidence:

- Adding free-text fields, attachments, or inferred data.
- Joining two datasets previously evaluated separately.
- Opening a new role, search feature, report, or bulk export.
- Sending data to a new vendor, observability tool, or analytics model.
- Changing caching, log formats, backup locations, or recovery procedures.
- Publishing data externally or to a broader viewer set.

During design, update records and threat models. During implementation, tie requirements to concrete enforcement points. Before release, gather evidence across relevant access paths and configurations. In operations, monitor permission changes, failed deletion jobs, and recovery capability within defined scope.

You do not need to rerun every test for a minor change. Select affected tests based on data and requirement traceability; expand scope when a change touches permission boundaries, linkability, or a new storage location.

## 9. Common errors

| Error | Why it is insufficient | Adjustment |
|---|---|---|
| Marking only names, emails, and phones | Misses internal IDs, traces, and inferred data linkable to a person | Evaluate identifiability, linkability, and consequences in context |
| Using one label for an entire table or database | Fields, subsets, and uses may require different permissions | Specify down to field groups and controlled flows; a higher overall level may be used if justified |
| Masking UI while returning full data in API | Data still reaches user devices | Filter fields and check permissions on the server |
| Logged in means allowed to view data | Lacks object- and organization-level authorization checks | Verify relationship to data at every access path |
| Hashing emails or dropping names and assuming anonymity | Can still be guessed, joined, or have identity inferred | Evaluate auxiliary info, joins, and publication mode |
| Encrypting stores while giving application accounts broad rights | Data can still be read via the app or privileged identities | Restrict permissions, fields, purpose, and export capability |
| Logging full payloads for easier debugging | Logs become a broadly accessible profile store | Log only investigation-needed fields, use correlation IDs, and manage log stores |
| Deleting primary record while ignoring caches, exports, and backups | Data persists or returns after recovery | Map copies, set separate deadlines, and test post-deletion recovery |
| Testing only one valid profile | Fails to catch cross-user, cross-org, or export leaks | Test denials, time boundaries, background jobs, and copies |

## 10. Application exercise

A team wants to build a learning progress report for organization managers. Data includes learner ID, email, work group, course, score, and last access time. Initially the screen shows only completion rates by group, but spreadsheet downloads and time filtering are planned. Some groups have only one or two people.

Complete the following:

1. Identify direct personal data, indirect personal data, activity data, and inferred data. List sources that could help link to a specific person.
2. Create records for source data, aggregated results, export files, and logs. Record purpose, permitted viewers, duration, and storage locations for each group.
3. Evaluate confidentiality, integrity, and availability consequences. Explain why an aggregate report does not automatically eliminate risk to individuals.
4. Write requirements for managers viewing only their organization, limiting exported fields, and checking permissions in both background jobs and file downloads.
5. Propose measures limiting inference from small groups and overlapping queries. State limitations of the measures rather than merely choosing a count threshold.
6. Set retention, deletion, and recovery criteria, including handling exported files in system storage and data remaining in backups.
7. Build a matrix linking each risk to a requirement and an observable verification check.

A well-founded solution must show the data path from source to each output, explain who can identify learners, and prove permissions are checked at enforcement points. A screen displaying less information is insufficient to conclude that APIs, export files, logs, and recovery copies have commensurate protection.
