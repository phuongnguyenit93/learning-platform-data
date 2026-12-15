# Sharing Reports with Partners

## 1. Scenario Objective

Sharing reports with partners is a routine activity in service operations: an enterprise sends performance, quality, usage, progress, incident, or campaign outcome reports to an external organization. A report may contain only aggregated metrics, or it may contain names, account IDs, emails, support ticket contents, locations, health info, transaction histories, or behaviorally inferred data.

An Excel file with just a few rows is not automatically safe. A report aggregated over small groups can let a partner deduce an individual; a pseudonymized code can be re-linked to a source profile; a PDF without names can still leak data via metadata or comment notes. Even with proper content, sending to the wrong recipient, opening a public link, or leaving download access active longer than the purpose requires creates risk.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this exercise connects privacy principles across the entire personal data lifecycle: purpose specification, collection minimization, transparency, data subject rights enforcement, **Privacy by Design**, sharing governance, retention, deletion, and privacy impact assessment.

After this lesson, learners can identify purposes and party roles; minimize data fields; assess re-identification risk; design approvals, transmission, access grants, retention, and report deletion; handle misdirected deliveries; and record auditable evidence.

## 2. Running Scenario: LearnBridge Service Performance Report

### 2.1. Context

LearnBridge is a fictional learning platform. Its operating company contracts with BrightPath, a partner providing learning support programs for several schools. Under the quarterly evaluation plan, BrightPath requests a report containing:

- Number of enrolled and completed learners.
- Assignment completion rates by course and class group.
- A list of learners needing support due to recent inactivity.
- Assessment scores, login counts, and teacher notes.
- Emails and phone numbers so BrightPath can proactively reach out.

The product team plans to export a CSV from the data warehouse and email it. The file may have several thousand rows. The data team proposes adding names, student IDs, schools, classes, and exercise history to make analysis easier for the partner. The privacy team receives a review request before sharing.

This is a **completely fictional scenario**. Organization names, partners, data, and requests do not describe real systems or contracts.

### 2.2. Why Does the Request Need Review?

The request mixes multiple purposes:

| Requested Content | Potential Purpose | Issues to Clarify |
|---|---|---|
| Enrollment and completion counts | Measure program outcomes | Can aggregate figures replace individual learner lists? |
| Assignment completion rate | Evaluate progress | Do small class groups expose individual results? |
| Inactivity list | Support outreach | Is the partner responsible for outreach; which fields are needed? |
| Scores and login history | Analyze effectiveness | Are granular scores and timestamps required? |
| Teacher notes | Understand support context | Free-text notes may contain sensitive information. |
| Email/phone number | Contact learners | Can a controlled outreach workflow replace bulk file transfers? |

**Do not approve the entire data package merely because part of the report is useful.** Separate each purpose, recipient, data field, and desired outcome. Part may be shared in aggregate; another part may need a dedicated workflow; another may be unnecessary and should be excluded.

## 3. Step One: Determine Party Roles

Before choosing a report format, determine who decides the purposes and means of each activity. Labels like "partner," "vendor," or "implementing unit" do not automatically determine data processing roles.

| General Role | Interpretation | Check Questions |
|---|---|---|
| Party deciding purposes and means (controller in some legal frameworks) | Decides why and which essential means are used | Who decides the report's purpose, subject groups, fields, recipients, and retention? |
| Party processing on instructions (processor) | Processes on behalf of the deciding party under instructions and agreement | Does the partner strictly perform an assigned service, or decide independent purposes? |
| Independent recipient | Receives data and independently determines a separate processing activity | Does the partner use the report for its own analytics or outreach? |
| Joint decision-makers | Two or more parties jointly determine essential purposes/means | Do both jointly design the activity, or does each decide separate parts? |

Exact legal terms and definitions depend on applicable regulations. Analyze **by specific activity**, not merely by company names or boilerplate contract clauses.

### 3.1. Applying to LearnBridge

Ask:

1. Did both parties jointly define program evaluation metrics, or did BrightPath independently request them after the contract began?
2. Does BrightPath only perform support outreach under instructions, or does it choose learners, messaging, and channels independently?
3. Will BrightPath use learning data for its own reports or combine it with other sources?
4. Who responds to learner requests to access, correct, or delete shared data?
5. Who is responsible for notices, security, retention, incident handling, and deletion?

A partner may be a processor for support tasks, yet an independent decision-maker for its own product statistics. Map roles **per purpose** and obtain confirmation from an authorized owner.

**Do not conclude whether BrightPath is a processor or controller** from the scenario summary alone. The prompt omits the contract, actual decision-making, and applicable law; those must be verified.

## 4. Step Two: Define Purpose and Sharing Conditions

Data sharing is a processing activity. Define the specific purpose, legal basis or processing conditions, data subject groups, data scope, recipients, permitted uses, retention, transparency, and related rights.

| Purpose | Minimal Proposed Data | Preliminary Decision |
|---|---|---|
| Enrollment/completion reporting | Course, reporting period, aggregate counts | Prefer aggregation; check small groups. |
| Completion rates | Course, sufficiently large group, counts and rates | Share only after assessing individual inference risk. |
| Identifying learners needing support | Reference ID and support status | Needs clear purpose, recipient authority, minimal data. |
| Sharing detailed scores | Likely unnecessary for high-level reporting | Not approved; consider aggregate level. |
| Teacher notes | May contain private child/family info | Exclude from general report; review necessity and conditions separately. |
| Email/phone numbers | Personal contact channels | Hold pending clarification of conditions and outreach owner. |

Do not use one blanket basis for every purpose. Conditions for sharing aggregate metrics may differ from transferring emails for partner outreach to individual learners. Having a service contract does not automatically permit sending unrelated data. Nor is consent a default tool to legitimize requests beyond what is necessary.

## 5. Step Three: Minimize Data Before Export

**Data minimization** limits data to what is adequate and necessary for the purpose. Just because a partner wants a field—or it happens to sit in the data warehouse—does not mean it belongs in the report.

| Requested Field | Needed for Overall Report? | Preferred Option |
|---|---|---|
| Learner name | Usually no | Exclude. |
| Student ID | Not needed for totals; may be needed for approved support list | Use limited reference code only if genuinely needed. |
| School/class | Grouping may be needed | Use sufficiently large group level; avoid overly granular combinations. |
| Course | Usually needed | Keep course code/name at needed level. |
| Exact login dates | Usually unnecessary | Use time windows or standardized status. |
| Per-assignment scores | Often overly granular | Use rates, score bands, or aggregate indicators. |
| Free-text notes | Usually unnecessary for KPIs | Exclude from report; review independently if specific support needs exist. |
| Email/phone | Needed only for approved outreach flows | Use outreach portal or controlled handoff workflow. |
| IP/device ID | Unnecessary for standard learning effectiveness reports | Remove from file. |

### 5.1. Example Aggregate Report After Minimization

~~~csv
quarter,course_ref,learner_group,registered_count,completed_count,completion_rate
2026-Q3,COURSE-A,GROUP-LARGE-01,240,198,82.5
2026-Q3,COURSE-B,GROUP-LARGE-02,180,135,75.0
~~~

Values are synthetic. Still verify whether `learner_group` is large enough and whether it can be linked to a roster BrightPath already knows. If a group has only one learner, a 100% rate reveals an individual's outcome even without a name.

### 5.2. A Report Need Not Be a File

If the partner only needs to contact selected learners:

- LearnBridge can retain contact data and send invitations via an approved workflow.
- The partner submits support requests with reference IDs; LearnBridge checks scope and dispatches.
- A partner portal can display role-restricted fields.
- Aggregate reports are separated from identifying lists, with distinct owners and permissions.

Reducing copies narrows the risk surface and simplifies access, retention, and deletion management.

## 6. Step Four: Assess Aggregation, Pseudonymization, and Re-Identification Risk

### 6.1. Aggregation Does Not Guarantee Anonymity

A table without names can still identify an individual when a group has only one or two people; combinations of school, class, course, time, and events are sufficiently unique; the partner has a roster to cross-reference; or consecutive reporting periods allow differencing to deduce newly joined individuals.

Assess the report alongside **other data sources the recipient may know**, reporting frequency, granularity, and the potential for overlapping queries.

### 6.2. Pseudonymization Does Not Remove Governance Obligations

Replacing names with `LEARNER-001` reduces direct identifier exposure, but the partner can re-link it if a mapping table or another source exists. Stable codes also allow tracking the same individual across periods.

If longitudinal reconciliation is needed, document why the same code is used; consider partner- or purpose-specific codes; keep mapping tables in a separate authorized system; restrict lookup access; audit lookups; and define code lifespans.

**Pseudonymized data may still be personal data** if re-linkable in context. Never label it anonymous simply because names were removed or IDs replaced.

### 6.3. Choose Group Thresholds Based on Risk

There is no universal group size guaranteeing anonymity for all data. Appropriate thresholds depend on sensitivity, recipient background knowledge, granularity, linkability, and repeatable queries.

Prudent process:

1. Identify the smallest group that can appear.
2. Check whether the recipient has rosters or other sources to identify members.
3. Merge groups, coarsen time granularity, or drop risky breakdown dimensions.
4. Restrict overlapping queries and export frequency where inference is possible.
5. Test edge cases involving small groups and outlier individuals.

Do not check cell counts alone. A large group can still expose one person if attributes of nearly all members are already known, leaving only one unknown individual.

## 7. Step Five: Control Recipients and Delivery Channels

Once content is approved, control **who receives it, via which channel, who can open it, whether it can be downloaded/forwarded, and how long access remains valid**.

### 7.1. Verify Recipients

- Confirm recipients represent the right organization and hold relevant duties.
- Do not rely on old email lists in thread histories as sole proof.
- Audit distribution lists, sharing portal permissions, and service accounts.
- Separate access to aggregate reports from access to identifying support lists.
- When points of contact change, revoke old access and confirm new rights.

### 7.2. Select Sharing Channel

| Channel | Risks | Controls |
|---|---|---|
| Email attachment | Misdirected send, forwarding, lingering copies, compromised mailbox | Recipient verification, appropriate file protection, approval, and data limits. |
| Sharing link | Anyone-with-link access, downloads, or access lingering past purpose | Named recipients only, expiration, revocation, and audit. |
| Partner portal | Shared accounts, overly broad roles, uncontrolled exports | Risk-based SSO/MFA, RBAC, tenant isolation, logging, and reviews. |
| API | Long-lived tokens, wrong endpoints, over-exposed payloads | Authentication, object-level authorization, TLS, allowlists, and audits. |
| SFTP/file transfer | Shared credentials, wrong directories, long-lived files | Individual identities, folder scoping, encryption, retention, and receipt/deletion confirmation. |

No channel is inherently secure by name alone. Verify both configuration and operational usage.

### 7.3. Report Metadata and Auxiliary Content

Before sending, inspect filenames, sheet names, hidden tabs/rows/columns, formulas, comments, tracked changes, author metadata, internal paths, pivot caches, chart data, external links, extra pages, and headers/footers.

A file with its email column deleted may still retain emails in a hidden sheet or pivot cache. Export from clean sources or inspect auxiliary components prior to release.

## 8. Step Six: Retention and Post-Sharing Deletion

Every report must have a **purpose, owner, and expiration**. Do not send files and let recipients keep them indefinitely.

Before sharing, determine:

1. Until when or which event may the partner retain the report?
2. How are copies in emails, downloads, caches, BI tools, and backups handled?
3. Is the partner allowed to reuse the report for other purposes or transfer it onward?
4. Who confirms deletion or restricted use when the purpose ends?
5. If part of the data must be retained due to obligations or disputes, which part, why, and how is access restricted?

### 8.1. Evidence-Backed Deletion Confirmation

A message saying "deleted the file" may be insufficient if the report sits in downloads folders, multiple mailboxes, file shares, BI tools, backups, forwarded emails, or derivative exports. Procedures must be established in agreements and system capabilities. Request appropriate deletion confirmations or evidence while recognizing copies the partner is obligated to retain.

Do not promise "immediate complete deletion from all systems" if backups, downstream systems, or retention obligations are uncontrolled. Accurately state policies, scopes, timelines, and exceptions.

## 9. Data Subject Rights and Transparency

When reports contain personal data, organizations must consider how individuals are informed about purposes, recipients, choices, and related rights under applicable regulations.

Verify:

- Have learners been informed about sharing with the partner or relevant partner categories?
- Is support outreach explained separately from aggregate reporting?
- Are choices or consent required for any activities?
- When a learner requests access, correction, or deletion, who coordinates the shared data?
- If learners are children, who holds representative authority and how are their interests/safety protected?
- Could recipients use the report to make decisions affecting individuals; have related risks and rights been assessed?

Vague notices like "we may share data with partners" may not explain enough. Copy must reflect actual operations: recipient categories, purposes, data types, uses, and rights channels. Final copy must be reviewed against roles, contracts, data types, and relevant laws.

## 10. Step Seven: Pre-Approval Risk Assessment

| Factor | Question | Risk Example |
|---|---|---|
| Sensitivity | Is there health, children's, financial, or personal evaluation data? | Disclosure carries major consequences. |
| Granularity | Individual, class, group, or aggregate level? | Small groups expose individuals. |
| Linkability | Does the recipient have rosters or external data to cross-reference? | Pseudonymous IDs re-linked to identities. |
| Recipient scope | One point of contact or multiple groups/accounts? | Multiple copies, hard to revoke. |
| Usage rights | Can they view, export, forward, or combine? | Data repurposed for new uses. |
| Transmission channel | Identity checks, encryption, expiration, and audit present? | Misdirected send or public links. |
| Retention | How many copies and for how long? | Files persist after service ends. |
| Individual impact | Could the report lead to adverse evaluations or decisions? | Learners misclassified. |

If the activity meets criteria requiring a privacy impact assessment under applicable law/policy, conduct the corresponding process prior to deployment. Do not assume every report mandates a DPIA; nor skip assessments when context indicates high risk.

## 11. Sharing Decision Workflow

~~~mermaid
flowchart TD
    A[Partner sends request] --> B[Define purpose and roles]
    B --> C{Purposes and conditions clear?}
    C -- No --> X[Hold request pending clarification]
    C -- Yes --> D[Inventory fields and sources]
    D --> E[Minimize, aggregate, or pseudonymize]
    E --> F[Assess re-identification and impact]
    F --> G{Scope appropriate?}
    G -- No --> H[Drop fields, change format, or reject part of request]
    H --> E
    G -- Yes --> I[Approve content and recipients]
    I --> J[Transmit via controlled channel]
    J --> K[Monitor access, retention, and data rights]
    K --> L[Purpose ends: revoke and handle copies]
    L --> M[Reconcile and store evidence]
~~~

### 11.1. Preliminary Decisions for LearnBridge

| Item | Preliminary Decision | Actions to Complete |
|---|---|---|
| Enrollment/completion counts | Can share aggregated | Check small groups, periods, and breakdown dimensions. |
| Rates by class group | Conditional | Merge groups or coarsen granularity. |
| Inactivity list | Split into separate review flow | Verify purpose, roles, minimal data, and outreach authority. |
| Per-assignment scores | Insufficient basis | Prove necessity; consider aggregate level. |
| Teacher notes | Exclude from general report | If needed separately, review sensitive data and authority. |
| Email/phone numbers | Not approved | Clarify conditions, recipients, and outreach alternatives. |

These are preliminary conclusions based on scenario info, not legal determinations. Release only after verification items and approvals are resolved.

## 12. Sample Manifest for a Single Share

~~~yaml
share_id: SHARE-EXAMPLE-2026-Q3-01
activity_id: partner_learning_summary
report_ref: report-aggregate-v1
purpose: evaluate group-level learning program outcomes
sender_owner: learnbridge-data-owner
recipient_org: BrightPath
recipient_contact_role: approved-program-reviewer
data_scope:
  - quarter
  - course_ref
  - learner_group
  - registered_count
  - completed_count
  - completion_rate
excluded_fields:
  - learner_name
  - email
  - phone
  - free_text_teacher_notes
  - exact_login_timestamp
delivery_channel: authenticated-partner-portal
access_expiry: "2026-12-31"
retention_policy_ref: RET-PARTNER-EXAMPLE-02
approval_ref: APPROVAL-EXAMPLE-17
status: approved-for-example
~~~

All data is synthetic. The manifest distinguishes the generated file, the approved file, and the actually transmitted file. When regenerating files after edits, verify checksums/versions or equivalent mechanisms to ensure the exact approved version is transmitted.

A manifest does not replace contracts, legal roles, processing bases, notices, or statutory obligations. It enables tracing what content was authorized for sharing, with whom, why, when, and within what limits.

## 13. Partner Processing Agreements and Terms

When an activity requires data processing agreements or clauses, content is determined by roles and applicable law. Topics that may need coverage:

- Purposes, data categories, subject groups, and permitted operations.
- Processing instructions and restrictions against secondary uses.
- Authorized personnel, security requirements, and account management.
- Subprocessors, approvals, and change management mechanisms.
- Processing locations, data transfers, and related safeguards.
- Assistance with data subject rights requests.
- Incident notification and cooperation.
- Retention, return, deletion, and proof upon termination.
- Audit rights, information provision, and breach remedies.

If a partner acts as an independent decision-maker for its own purposes, agreements and notices must reflect that relationship accurately. Never label a party a processor just to avoid clarifying purposes and responsibilities.

## 14. Error Scenario: Report Sent to Wrong Recipient

### 14.1. Sequence of Events

A LearnBridge employee exports a support report containing student IDs and emails. The employee sends it to an address closely resembling BrightPath's contact but belonging to a different organization. The email is sent; it is unknown whether the recipient opened or downloaded the file.

### 14.2. Immediate Actions

1. Report via the internal incident channel; log discovery time, reporter, file/version, recipient, and channel.
2. If a link was used, revoke permissions or disable it within controllable scope. If an attachment, contact the recipient through an approved workflow requesting they not open/forward and delete it; do not assume they have not viewed it.
3. Preserve minimal evidence: email headers, share audits, file checksums, and related logs.
4. Determine subject groups, data types, record counts, sensitivity, and potential harm.
5. Assess whether this constitutes a personal data breach, notification obligations, recipients, and statutory/role-based timelines.
6. Coordinate via verified contacts; pause further sharing during investigation.
7. Fix recipient verification, file review, and sharing controls post-incident.

### 14.3. What Not to Do

- Do not delete emails or logs to conceal mistakes.
- Do not send another file containing more data to "explain" without approval.
- Do not assert "zero risk because the file was password-protected" without assessing the password strength, recipient, and data.
- Do not wait for proof the recipient opened the file before notifying incident response.
- Do not invent generic notification deadlines; determine actual obligations by role and regulations.

### 14.4. Sample Timeline Log

| Timestamp | Event | Evidence to Preserve |
|---|---|---|
| 09:05 | Employee discovers misdirected email | Incident ref, email header, file version |
| 09:12 | Reported incident to internal contact | Ticket and assignee |
| 09:18 | Revoked sharing link if applicable | Share audit and verification result |
| 09:25 | Verified actual recipient | Directory/recipient validation |
| 09:40 | Began assessing affected data and subjects | Data manifest and sources |
| Later | Handling/notification/closure decisions | Approver, rationale, and evidence |

Timestamps are illustrative. Real timelines must distinguish **time sent, time discovered, time intaken, time verified, and time controls took effect**.

## 15. Role Division in Sharing Workflows

| Role | Typical Responsibilities |
|---|---|
| Business owner | Explain business purpose and partner needs. |
| Data owner/steward | Identify fields, sources, classification, and minimization. |
| Privacy/legal owner | Review roles, processing conditions, transparency, rights, and risks. |
| Security | Review delivery channels, permissions, encryption, logging, and incident response. |
| Partner/vendor manager | Verify organization, contacts, contracts, and recipient permissions. |
| Engineering/data platform | Build reports per data contracts, restrict fields, and provide evidence. |
| Approver | Approve within authority, scope, and exceptions. |
| Sender/operator | Verify final version, recipients, channel, and manifest. |

The file creator should not unilaterally decide every aspect. For sensitive data or large-scale sharing, segregate creation, review, and approval duties proportionate to risk.

## 16. Pre-Send Verification Matrix

| Category | Question | Evidence |
|---|---|---|
| Purpose | Does the report serve a specific identified purpose? | Request, owner approval, activity ref |
| Roles | Are party roles defined per activity? | Contracts, SOWs, decisions |
| Processing conditions | Are appropriate sharing conditions verified? | Policy/legal review ref |
| Data minimization | Is every field necessary for the purpose? | Data dictionary, field review, export schema |
| Re-identification | Could small groups/combinations expose individuals? | Risk assessment, sample tests |
| Recipients | Are identity, organization, role, and access verified? | Recipient validation, access list |
| Channel | Are transmission and downloads controlled? | Channel config, link expiry, API policy |
| File hygiene | Checked hidden sheets/metadata/comments/hidden data? | Export checks or scan results |
| Retention | Are retention periods and copy handling defined? | Retention policy, agreements, deletion plan |
| Data rights | Is there a path to handle valid requests? | DSR workflow, owner mapping |
| Vendor/transfer | Are recipients and processing locations appropriate? | Vendor review, transfer assessment if applicable |
| Approval | Did the right approver sign off on the exact version? | Approval record and manifest |

**Stop conditions:** unclear purpose/roles, unverified recipients, out-of-scope data detected, unaddressed re-identification risks, or missing required approvals must block release via the planned flow.

## 17. Common Mistakes and Lessons Learned

| Mistake | Risk | Remediation |
|---|---|---|
| Sending all data because partner said "need it for analysis" | Excessive sharing | Ask for business outputs and check every field. |
| Labeling partner a processor solely by contract title | Actual role may differ | Analyze who determines purposes/means. |
| Removing names while keeping stable IDs | Individuals can be re-linked | Assess pseudonymization and linking sources. |
| Checking only total row counts | Small groups can expose individuals | Check small cells, background knowledge, and overlapping queries. |
| Emailing long distribution lists | Hard to revoke, many copies | Authenticated portals, least privilege, and expirations. |
| Skipping hidden sheet/metadata checks | Removed data may still linger | Export clean copies and inspect entire files. |
| No expiration date | Reports retained indefinitely | Retention policies and deletion reconciliation. |
| Fixing notices instead of fixing bad flows | Behavior remains improper | Reassess purpose, conditions, permissions, and design. |
| Not tracking partner deletion requests | Unknown if copies were handled | Confirm and store evidence. |
| Not recording approver/version | Cannot trace what was sent | Manifests, versions/checksums, and approval records. |

## 18. Decision Exercises

Choose one direction: **share aggregated**, **conditional share after review**, **split workflow**, **request more info**, or **reject unnecessary parts**.

### Scenario A — KPIs by Large Group

BrightPath only needs enrollment and completion counts by course, quarter, and region. No individual lists needed.

**Suggestion:** Can share aggregated after checking small groups, cross-referencing possibilities, purpose, and recipients. Minimize fields and specify period/scope.

### Scenario B — Inactive Learner List

The partner wants to know which learners haven't logged in so they can call to offer support.

**Suggestion:** Separate into a support outreach activity; verify roles/conditions, authorized callers, minimal data, and applicable transparency. Consider having LearnBridge perform outreach without transferring emails/phones.

### Scenario C — Teacher Notes

The partner wants all notes to "understand each learner's circumstances."

**Suggestion:** Do not share yet. Free-text notes may contain health, family, or third-party data. Determine concrete needs, necessary fields, conditions, authority, and data-reduction options.

### Scenario D — A Two-Learner Group

The report lacks names, yet one group has only two learners and the partner already knows one dropped out.

**Suggestion:** The remaining person's status can be deduced. Merge groups, drop breakdown dimensions, or hold sharing until the risk is mitigated.

### Scenario E — Using Reports to Train Models

BrightPath wants to use scores and assignment histories in quarterly reports to train its proprietary course recommendation model.

**Suggestion:** This is a new purpose. Reassess purposes, roles, processing conditions, transparency, sensitivity, rights, and impacts. Approving a KPI report does not authorize model training.

### Scenario F — Misdirected Email

An employee emails a report with student IDs and emails to another organization due to a typo.

**Suggestion:** Trigger incident response, revoke links if applicable, preserve evidence, determine scope, and assess notification obligations. Never erase traces or assume the recipient didn't open it.

## 19. Operational Checklist per Share

Before clicking Send or enabling permissions:

- [ ] Share request exists with an accountable business owner.
- [ ] Purpose, scope, and each party's roles are defined.
- [ ] Processing conditions and transparency obligations reviewed.
- [ ] Field list restricted to purpose; no excess data or secrets.
- [ ] Aggregate reports evaluated for small groups and linkability.
- [ ] Pseudonymized data has ID/mapping controls; never mislabeled anonymous.
- [ ] Recipients, organizations, roles, access groups, and download rights verified.
- [ ] Delivery channel has appropriate auth, protection, expiration, and auditing.
- [ ] Hidden sheets, comments, metadata, external links, and auxiliary data inspected.
- [ ] Approval matches exact version, sharing manifest, and release evidence.
- [ ] Retention, copy handling, onward recipients, and end-of-purpose deletion defined.
- [ ] Data subject rights and request coordination mechanisms defined.
- [ ] Incident contacts and revocation mechanisms ready in case of error.
- [ ] Review triggers scheduled for changes in purpose, fields, partner, recipients, or channel.

After sending:

- [ ] Reconcile actual recipients and delivery timestamps.
- [ ] Verify access permissions match scope.
- [ ] Log file receipt confirmation or transfer completion per workflow.
- [ ] Monitor deadlines, revoke links/accounts when no longer needed.
- [ ] Reconcile deletion or copy handling per policies/agreements.
- [ ] Log findings if discrepancies appear; store evidence in a protected repository.

## 20. Self-Check Questions

1. Why is "the partner requested it" insufficient to share every field in a report?
2. What determines each party's role: contract titles or actual operations?
3. How can an aggregate table disclose an individual?
4. Does replacing student IDs with stable tokens automatically make data anonymous?
5. Why should learner outreach flows be separated from KPI reports?
6. Why check hidden sheets, metadata, and pivot caches before sending?
7. When a report's purpose ends, which copies must be considered?
8. What must be done when discovering a file was sent to the wrong recipient?
9. Does KPI approval permit using the file for model training?
10. When is a privacy impact assessment needed?

**Suggested answers:** (1) Must prove purpose, conditions, necessity, scope, and recipient rights. (2) Actual operations determine who sets purposes/means; contracts are evidence to reconcile. (3) Tiny groups, background knowledge, attribute combinations, or overlapping queries. (4) No; if linkable/re-identifiable, appropriate governance still applies. (5) Individual outreach has different purposes, recipients, data, and safeguards than aggregate KPIs. (6) Removed data can persist in auxiliary components. (7) Emails, downloads, BI tools, file shares, caches, backups, exports, and recipient copies. (8) Report to IR, revoke permissions if possible, preserve evidence, determine scope, and assess legal/role obligations. (9) No; that is a new purpose requiring separate assessment. (10) When applicable law/policy and activity risk levels require it.

## 21. Takeaways

Sharing reports with partners is a personal data processing activity that must be designed and controlled before exporting files. Start with **purposes and roles**, then minimize data to what is necessary, assess re-identification risk, verify recipients and delivery channels, and manage post-share permissions, retention, deletion, and evidence.

Under **Privacy by Design**, never turn a reporting request into an excuse to send full profiles. Aggregate reports still require small-group and linkability checks; pseudonymized codes can still be personal data; hiding names in UI views does not erase copies in files, logs, or partner systems. When information on purpose, roles, recipients, or processing conditions is missing, hold the share for review and release only approved versions.
