# Data subject access

## 1. Data Subject Access Is a Privacy Protection Process

**Data subject access** is the right of a data subject to request confirmation of whether an organization processes personal data about them, access data within the eligible scope, and receive information regarding the processing activities. Such a request is commonly called a subject access request or data subject access request, abbreviated SAR/DSAR.

Under GDPR, the European Commission describes three components: confirmation of processing, providing a copy of personal data, and information about the processing. See [guidance on dealing with requests from individuals](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/dealing-requests-individuals_en). This lesson uses GDPR as a cited example; actual scope of rights, deadlines, and exceptions for a real system must be determined under applicable regulations.

From a security requirements perspective, the goal is:

> Deliver the right data, covering the defined full scope, to the verified individual or valid representative, within the applicable timeframe, while protecting the data and rights of others.

This is a flow capable of concentrating large amounts of sensitive data in one place. A "Download my data" button can amplify damage if an account is compromised, an export is sent to the wrong recipient, or a worker gathers data using faulty filters.

This lesson sits in the Privacy requirement chapter of the security requirements module. The focus is turning access rights into contracts, architectural boundaries, invariants, and acceptance evidence. Requirement IDs, thresholds, and technical deadlines in examples are choices of a hypothetical system.

## 2. Distinguishing from Application Access Control and Other Rights

| Concept | Primary Question | Distinction to Maintain in Specification |
| --- | --- | --- |
| Application authorization | Who may read or edit a resource to perform business tasks? | An employee may read customer records yet cannot request a copy as if they were that customer |
| Data subject access | What data does the organization process about the subject and how is access provided? | May include data outside standard profile screens |
| Data portability | Which data can be received or transmitted under data portability conditions? | Do not equate its conditions and scope with subject access |
| Rectification or erasure | Which data must be corrected or erased under an approved request? | Do not automatically modify/delete merely because an access request is active |
| Admin export | Staff exporting data for operations or reporting | Requires separate permissions and purpose; never substitutes for DSAR workflows |

For example, someone may still request access to relevant data after closing an account if the organization continues processing it and the request falls within applicable scope. Therefore, signing into an active account cannot be the only path supported by the architecture.

Nor should downloading the `users` table count as complete. Relevant data may reside in transaction histories, support interactions, learning records, activity logs, or systems operated by vendors within defined processing scope.

Design must separate two tasks:

- **Authenticating the requester:** is the communicating party who they claim to be?
- **Resolving relevant data:** which accounts, identifiers, and records genuinely belong to that subject?

Passing the first step does not automatically prove the result of the second step is accurate.

## 3. Illustrative Scenario and Scope of Responsibility

A learning platform receives a request: "I want to view the personal data your organization stores and processes about me." Data may be distributed as follows:

| Source | Data to Evaluate Within Request Scope | Design Challenges |
| --- | --- | --- |
| Account system | Profile, change history, account status | Old emails, closed accounts, multiple accounts |
| Learning system | Course enrollments, scores, learning activity | Learner ID differs from login ID |
| Billing | Transactions and details related to requester | Transaction payer may differ from learner |
| Support | Tickets, threads, attachments with relevant data | Single document containing data of multiple people |
| Analytics | Events or inferred profiles still linkable to subject | Pseudonyms and identity-mapping pipelines |
| Vendors | Data in services brought into processing scope | Coordination protocols, response times, evidence |

Before setting technical requirements, determine the organization's responsibilities for each source. In enterprise services, the platform may process some data on behalf of an organizational customer while independently determining processing for other data. Do not assume all requests are answered directly to the subject by the same entity.

A workflow profile might state:

```yaml
profileId: access-request-demo-v2
responsibleOrganization: learning-service-demo
privacyPolicyVersion: privacy-profile-demo-7
requestType: SUBJECT_ACCESS
identityResolutionPolicy: subject-resolution-demo-3
requiredSources:
  - identity
  - learning
  - support
  - billing
  - analytics
```

This is an illustrative configuration, not an exhaustive catalog of legal obligations. `requiredSources` must be built from the actual data map and processing inventory, not picked from whichever connectors happen to be handy.

Subject scope is also not identical to the currently logged-in tenant. If an individual has data across multiple domains under the organization's responsibility, apply appropriate cross-domain verification. Conversely, never expose an entire tenant's data merely because the requester is a tenant admin.

## 4. Threat Model and Invariants to Uphold

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R1 | Impersonator uses compromised email, ID docs, or hijacked session to request export | Gains victim's full personal dataset |
| R2 | Matches data via recycled email, identical names, or wrong tenant ID | Sends another person's data |
| R3 | Connector skips a source or treats timeout as no data | Incomplete response falsely declared complete |
| R4 | Copy contains third-party info, secrets, or out-of-scope data | Violates disclosure boundaries |
| R5 | Download link, temp file, or object storage permissions leak | Unauthorized party obtains data package |
| R6 | Staff or workers hold permission to collect/view all cases | Privilege abuse and bulk exfiltration |
| R7 | Queue fails, drops case, or miscalculates deadlines | Missed or delayed response |
| R8 | Logs, verification proof, or drafts retained excessively | Creates a secondary sensitive data store |

Invariants of the illustrative workflow:

1. Every case has an identified target subject, identity-linking basis, scope, and verified recipient.
2. Every record in the response package has provenance and an in-scope rationale; ambiguous records are never merged automatically.
3. Error, unsearched, and zero-data states are three distinct outcomes.
4. The data package is released only after passing scope, third-party rights, and recipient authorization checks.
5. Every read, approval, download, and revocation follows case-level authorization; knowing a case ID confers no access rights.
6. The workflow retains execution evidence without copying full sensitive data into audit logs.

## 5. Intake and State Model

### 5.1. Intake Paths Must Work Outside the Happy Path

A self-service portal can streamline verification and tracking, yet the workflow must also handle requests via other official channels, users who lost login access, and representatives. Intake staff must be able to route cases without resetting the original receipt timestamp.

Regarding GDPR, EDPB guidance notes that requesters are not forced to use a specific form and do not have to explain their motive to exercise the right of access. See [EDPB summary of right of access guidelines](https://www.edpb.europa.eu/system/files/documents/2025-09/right-of-access-guidelines-summary_en.pdf). Product design should not make a "valid reason" input mandatory by default for intake.

Intake acknowledgments should provide a case ID and safe tracking method, without disclosing account existence or sensitive data to an unverified party. Rate limits and anti-automation must protect the system while offering valid recourse for false positives.

### 5.2. Business States Need Explicit Transition Conditions

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> IDENTITY_CHECK
    IDENTITY_CHECK --> SCOPED: Verification and linking sufficient
    IDENTITY_CHECK --> NEEDS_INFORMATION: Additional info required
    NEEDS_INFORMATION --> IDENTITY_CHECK: New info received
    SCOPED --> COLLECTING
    COLLECTING --> REVIEW
    COLLECTING --> ACTION_REQUIRED: Source error or ambiguous data
    ACTION_REQUIRED --> COLLECTING: Dependency resolved
    REVIEW --> READY: Content and recipient approved
    READY --> DELIVERING
    DELIVERING --> RESPONDED: Delivered via chosen channel
    RESPONDED --> CLOSED: Evidence stored and temp data cleaned
```

Rejection, partial fulfillment, withdrawal, appeals, or amended response branches must be specified separately by policy. The diagram forbids automatically marking a failed case complete.

A notification email saying "your data package is ready" does not by itself prove the response obligation is complete. `RESPONDED` must tie to actual access delivery and applicable policy; a "downloaded" status should be tracked separately if needed.

Retries must bind to the case and package generation, avoiding generating multiple active links or sending two differing packages without tracking which was approved.

## 6. Identity Verification, Representatives, and Subject Linking

### 6.1. Verification Strength Must Match Risk

An active login session may serve as initial evidence, yet it may be insufficient for exporting a sensitive dataset. Re-authentication or additional checks suited to the subject's authentication method, data type, and exposure risk may be needed.

Conversely, forcing everyone to upload ID documents can collect unnecessary data. [EDPB Guidelines 01/2022, Sections 3.2–3.4](https://www.edpb.europa.eu/system/files/documents/2023-04/edpb_guidelines_202201_data_subject_rights_access_v2_en.pdf) analyze verification, proportionality, and requests via representatives. Collecting additional proof must be justified and protected within strictly necessary bounds.

Technical requirements may stipulate:

- Selecting verification methods by profile and risk signals, with fallback paths for lost accounts.
- Never relying on easily obtained facts or personal knowledge questions as sole proof for sensitive packages.
- Never trusting a new delivery email address merely because it appears in the request email body.
- Separating identity verification from verifying control of the delivery channel.
- Storing minimal verification outcomes and references; never retaining ID copies indefinitely in tickets.

### 6.2. Representatives Require Scoped Authority

If submitted via a representative, verify authorization relationship, scope, validity period, and permitted recipient per applicable rules. Authority to "submit a request" does not automatically imply authority to "receive the full copy."

Cases involving children, guardians, or incapacitated individuals require dedicated profiles. Never write a blanket rule assuming anyone claiming to be a parent or account manager receives all data.

If representative authority is revoked prior to delivery, the system must re-evaluate delivery eligibility rather than relying solely on verification performed at intake.

### 6.3. Identity Linking Requires Provenance

A subject-resolution record can hold verified links between a subject and account IDs, learner IDs, customer IDs, or pseudonyms. Each link carries a source, confidence level, and relevant organizational scope.

Never query `email = requestedEmail` across every database and merge results. Emails change, are shared, or get recycled. Likewise, do not treat matching current name or phone number as conclusive proof across all history.

For pseudonymous data, assess valid linkability by design rather than excluding it from scope simply because it lacks a name. Records whose ownership cannot be established need a separate review outcome rather than being attached to the closest candidate.

## 7. Determining Data to Search and Information to Return

### 7.1. A Data Map Is a Mandatory Input

Each source in the inventory should document an owner, data categories, lookup identifiers, retention period, search method, export capability, involved vendors, and retrieval evidence. Cover both structured stores and in-scope unstructured sources.

Do not default to returning only what the user typed in. Activity logs or assessment records may need consideration. Restricted or withheld parts require an applicable justification, not merely sitting in a table named "internal."

Historical archives, backups, logs, and external systems must be assessed individually by applicable scope and practical retrievability. Do not blanket-exempt all backups, nor mandate restoring full backups into production to search for records.

### 7.2. Do Not Return Only a Generic Privacy Notice

The response package should help the subject understand the data and related processing activities. Depending on the profile, mapped information categories may include purposes, data categories, recipients, retention periods or criteria, collection sources, and other details required by applicable rules.

A privacy notice can serve as a reference, yet you must check whether its text reflects processing specific to the requester. A hyperlink to a policy page does not substitute for providing copies of data determined to be in scope.

### 7.3. Fixing Reference Points and Preserving Relevant Data

Publish the reference cut-off point for data evaluation and handle mutations during collection. Under a GDPR profile, EDPB guides evaluating data as of request receipt and taking steps to prevent responsive data from disappearing mid-process; see [Guidelines 01/2022, Sections 2.3.3 and 5.3](https://www.edpb.europa.eu/system/files/documents/2023-04/edpb_guidelines_202201_data_subject_rights_access_v2_en.pdf).

Technically, each connector must record its read timestamp, queried range, and relevant lag. Without a consistent cross-system snapshot, never describe the package as an atomic snapshot of the entire platform.

Case preservation mechanisms must have scope and duration limits. Never turn an access request into an excuse to keep all subject data indefinitely or automatically cancel other deletion requests without a proper decision.

## 8. Collection via Scoped Connectors with Evidence

### 8.1. The Orchestrator Does Not Need Arbitrary Read Access Everywhere

```mermaid
flowchart LR
    R[Verified and scoped case] --> O[Orchestrator]
    O --> C1[Profile connector]
    O --> C2[Learning connector]
    O --> C3[Support and other connectors]
    C1 --> S[Case-scoped temporary staging]
    C2 --> S
    C3 --> S
    S --> V[Scope and disclosure-limit checks]
    V --> P[Approved response package]
    P --> D[Access-controlled delivery channel]
    O --> A[Audit and deadline tracking]
```

The orchestrator coordinates work; each connector reads only its granted sources, data categories, and scope. If one service account can arbitrarily export every tenant, a single bug or case abuse causes massive blast radius.

An abstract contract:

```text
collectSource(caseIdentity, sourceId):
    case = loadAuthorizedCase(caseIdentity)
    require case.identityState == VERIFIED
    require sourceId belongs to case.approvedSourceScope

    subjectRefs = verifiedReferencesFor(case.subject, sourceId)
    result = sourceConnector.collect(
        subjectRefs,
        case.referenceTime,
        case.approvedDataScope
    )

    verify provenance, scope and collection outcome
    persist protected result and source evidence
    return source status and evidence reference
```

`subjectRefs` are never raw SQL or end-user-submitted filter predicates. The backend resolves them from approved subject-resolution records. Read access to results must also be restricted per case, not solely the connector invocation.

### 8.2. Standardizing Per-Source Statuses

| Status | Meaning |
| --- | --- |
| `FOUND` | Searched within recorded scope; data found |
| `NO_MATCH` | Searched successfully within recorded scope; no matching data found |
| `FAILED_RETRYABLE` | No outcome yet due to retryable error |
| `NEEDS_REVIEW` | Ambiguous data found or scope review required |
| `PENDING_EXTERNAL` | Awaiting external source or coordinating team |
| `EXCLUDED_BY_DECISION` | Explicit exclusion/restriction decision with rationale and accountable owner |

Never convert timeouts, lost permissions, or unimplemented connectors into `NO_MATCH`. For mandatory sources, the case must surface unresolved gaps. If policy allows partial responses, disclose the scope and next steps; never label the package complete.

Retries should be idempotent per case, source, and collection generation. Stale runs arriving late must not overwrite approved outcomes without version control.

### 8.3. Internal Manifest vs. Subject Manifest

The internal manifest can store sources, read timestamps, search scopes, counts, statuses, revisions, and evidence references. Avoid exposing internal table names, service credentials, or infrastructure details in the package delivered to the subject.

The delivery manifest should present understandable data category names, reference timestamps, file lists with descriptions, any withheld portions if applicable, and how to ask follow-up questions. Both manifests serve different goals yet must link for investigation and completeness proof.

## 9. Checking Third-Party Data and Disclosure Restrictions

### 9.1. Do Not Export Raw Documents Solely Because They Name the Subject

A support thread may contain data about the requester, family members, employees, and other customers. An invoice may involve distinct learners and payers. Determine which portions fall under access rights and how to provide context without over-disclosing.

GDPR Article 15(4) requires that copies must not adversely affect the rights and freedoms of others. This forms a basis for case-by-case assessment, not a blanket excuse to reject whole requests; see [GDPR Article 15](https://eur-lex.europa.eu/eli/reg/2016/679/) and [EDPB summary on restrictions](https://www.edpb.europa.eu/system/files/documents/2025-09/right-of-access-guidelines-summary_en.pdf).

The illustrative workflow must record:

- Which portions are provided, redacted, or withheld.
- Which rule or decision applied to each portion.
- Reviewer, policy version, and approval timestamp.
- Explanatory information deliverable to the subject per policy.

Cases involving trade secrets, others' rights, or statutory restrictions must escalate to authorized reviewers. Export workers must never infer exceptions solely from table names, "internal" tags, or processing cost.

### 9.2. Redaction Must Remove Data from the Delivered Artifact

Drawing a black rectangle over text does not guarantee the underlying content is deleted. Inspect copyable/searchable text layers, OCR layers, metadata, comments, revision history, attachments, and original files inside archives.

Do not inspect only visual previews. Verify raw bytes or extractable content from the exact final artifact delivered, appropriate to its format. Originals and redacted versions require separate permissions and storage paths; download links must never mistakenly point to originals.

Automated scanners can catch canaries, out-of-scope identifiers, or risky formats, yet do not replace contextual review. Workflows need a review path for multi-subject documents or unclear cases.

## 10. Format and Quality of the Response Package

A useful data package preserves relevant meaning and helps the recipient understand it. Do not simply zip a pile of unexplained JSON files and call it intelligible.

Illustrative structure:

```text
response-demo/
    read-me.html
    processing-information.html
    manifest.json
    profile.json
    learning-records.csv
    support-records.json
    attachments/
```

This is a logical structure for the lesson, not a mandate to generate these files during documentation authoring. Actual response formats must follow legitimate needs, accessibility, and applicable policies.

Guidance documents should explain field names, status codes, units, timezones, sources, and date formats. If a value is an inference or score, do not present it as an undisputed fact provided directly by the subject.

Quality requirements may include:

- No silent truncation caused by row limits, file-size caps, or connector pagination.
- Never alter original values to prettify outputs; if adding explanations or corrections, clearly distinguish source and timestamp.
- Verify every file listed in the manifest exists and opens; record checksums to catch corruption or generation mix-ups.
- Escape content when generating HTML, restrict active content, and check attachments per risk.
- For CSVs opened in spreadsheet tools, mitigate formula execution risks; if safe encoding alters displayed values, preserve a way to access exact originals and explain the transformation.
- Exclude internal paths, download tokens, encryption keys, or verification evidence from the recipient manifest.

Checksums prove an artifact matches its hashed bytes, not that data is complete or belongs to the right subject. Keep these two checks separate.

## 11. Secure Delivery and Authorization Until Download

### 11.1. Data Packages Require Object-Level Authorization

Knowing a case ID, export ID, or object key does not grant download rights. The server must verify the binding across recipient, subject, case, approved generation, and delivery state.

An illustrative design uses an authenticated download portal. Notifications state only that results are ready, without attaching sensitive packages or leaking content in subject lines. Other channels can remain valid if evaluated with commensurate safeguards.

Pseudocode:

```text
openExport(receiverIdentity, caseId, generation):
    receiver = authenticate(receiverIdentity)
    case = loadCaseWithAccessCheck(receiver, caseId)
    require case.deliveryState permits access
    require currentReceiverAuthority(receiver, case)

    export = loadApprovedExport(caseId, generation)
    require export is not expired or revoked
    require export matches the approved recipient and scope

    record authorized delivery event
    stream through the approved protected channel
```

Define behavior when representative authority or recipient session changes between package generation and download. For highly sensitive content, profiles may require step-up authentication before download, while providing suitable support paths when requesters lack an active account.

### 11.2. Signed URLs Do Not Bind to a Specific User by Themselves

A presigned URL can allow anyone holding the URL to read the object under its constraints. If recipient verification or pre-expiry revocation is required, enforce it explicitly; do not claim a long random URL suffices.

For example, a technical profile sets a 7-day package lifetime and requires revocation commands to reject all new downloads within 60 seconds. This is an illustrative choice. You cannot promise 60 seconds if direct object downloads continue accepting old URLs longer without revocation checks.

Separately define active streaming requests, range-request resumes, network-error retries, and already-sent links. Stopping new downloads does not delete copies already saved on the recipient's device.

### 11.3. Securing Storage Zones and Auxiliary Paths

Temporary packages, review copies, and final objects must be encrypted, least-privilege scoped, and subject to defined retention. No public buckets, shared CDNs, or debug download endpoints bypassing authorization.

Keep tokens and package contents out of logs, referrers, analytics, and tracking tools. Do not consume single-use links merely because an email security scanner prefetches the URL before user authentication; if single-use mechanics are chosen, define explicit consumption and retry rules.

## 12. Deadlines, Error Coordination, and Completion Evidence

### 12.1. Legal Deadlines Differ from Engineering SLAs

For example, under GDPR, responses must occur without undue delay and within one month; certain cases allow a two-month extension, provided notice is given within the first month under applicable conditions. See [EDPB summary on deadlines](https://www.edpb.europa.eu/system/files/documents/2025-09/right-of-access-guidelines-summary_en.pdf). Never substitute a fixed 30-day constant for calendar-month calculations required by a profile.

The deadline engine needs policy versions, receipt timestamps, timezones, and approved calculation rules. Requesting identity clarification, scope narrowing, or waiting on a vendor must not pause or extend deadlines indefinitely.

Rules for pausing, extending, refusing, or charging fees—where applicable—require conditions, authorized decision-makers, and notice evidence. Do not automatically treat repeat requests as abusive or impose fees to throttle system load. In the GDPR example, routine fulfillment is not a feature restricted to paid-tier users; see [European Commission on handling requests](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/dealing-requests-individuals_en).

### 12.2. Tracking Per-Case Milestones

Milestones worth separating include intake, verification completion, scope lock, per-source collection, review, ready, delivered, and case closure. Never substitute worker start time for the time the organization received the request.

Internal SLAs should leave buffer for review and incident handling prior to the external response deadline. For example, targeting intake acknowledgment within one business day is an operational choice, not a universal legal deadline.

If mandatory sources remain unresolved, alert the owner and surface gaps. A job timeout must never transition a case to `COMPLETED`. Partial responses or inability notices are controlled decisions that must not hide remaining obligations.

### 12.3. Audit and Retention Are Also in Protection Scope

Audits must suffice to prove who did what, on which case and policy, without copying full profiles or export archives. Illustrative event:

```yaml
eventType: SUBJECT_ACCESS_EXPORT_APPROVED
caseAuditId: case-demo-204
subjectAuditRef: subject-demo-18
profileVersion: access-request-demo-v2
exportGeneration: 3
sourceScopeReview: COMPLETE
recipientAuthorityReview: PASS
reviewerAuditId: operator-demo-6
correlationId: trace-demo-341
```

Audit IDs are not credentials. Logs require tamper protection, restricted readership, and separate retention. Case administration permissions do not automatically grant read access to all contents inside export packages.

After closing a case, clean up temp files, drafts, links, verification copies, and preservation holds per policy. Evidence records may carry a different retention period than export packages, yet still need a clear purpose. Do not let every artifact linger forever simply "for audit."

## 13. Risk-Linked Sample Requirement Set

| ID | Requirement | Risk and Acceptance Evidence |
| --- | --- | --- |
| ACCESS-01 | Requests via official channels enter a case with receipt timestamp and owner; account-loss intake paths exist | R7; test intake flows, channel routing, and case reconciliation |
| ACCESS-02 | Identity and representative authority are verified per profile; collect only necessary evidence | R1, R8; impersonation, lost-account, representative tests, and over-collection audit |
| ACCESS-03 | All subject/account/pseudonym links have provenance and scope; ambiguous records are never merged automatically | R2; changed, recycled, duplicate-name, and cross-tenant email fixtures |
| ACCESS-04 | Every in-scope source records an explicit outcome and evidence; errors never convert to no-match | R3; connector faults, pagination, lag, and source manifests |
| ACCESS-05 | Reference cutoff and case preservation are defined; never claim global snapshot without one | R3, R7; mutate data, trigger retention expiry, and verify read timestamps |
| ACCESS-06 | Response package is checked for scope, third-party data, and disclosure limits before approval | R2, R4; out-of-scope canaries, multi-party threads, and post-redaction file inspection |
| ACCESS-07 | Copies and processing info are delivered per profile in intelligible formats; no silent truncation | R3; schema, manifest, large-file, and data-code explanation checks |
| ACCESS-08 | Only currently authorized recipients may download approved generations; IDs or links confer no rights | R1, R5; IDOR, leaked link, expired representative, and direct storage access tests |
| ACCESS-09 | Package expiry/revocation enforces measurable cutoffs across all download paths, with rules for active streams | R5; test gateway, direct links, range requests, and caches |
| ACCESS-10 | Profile deadlines compute from accurate receipt time; extensions or refusals require decisions and notices per policy | R7; month-boundary, pending-verification, source-error, and escalation tests |
| ACCESS-11 | Workloads and staff collect, review, and deliver strictly within assigned task/case scope | R6; test aggregation permissions, bulk actions, and cross-case access |
| ACCESS-12 | Evidence and artifacts obey verified retention, auditing, and cleanup; no out-of-policy sensitive logging | R5, R8; inspect queues, logs, temp files, ID docs, and expired objects |

Detailed completeness specification example:

```yaml
id: ACCESS-04
asset: subject-access-case
precondition: Identity and source scope have been approved
requiredBehavior:
  - Record an explicit outcome for every in-scope source
  - Distinguish no-match from failed or pending collection
  - Prevent a full-completion claim while required sources are unresolved
failureBehavior:
  - Escalate unresolved sources to the case owner
  - Apply the approved policy for any partial response
measurement:
  inScopeSourcesWithRecordedOutcomePercent: 100
  fullCompletionClaimsWithUnresolvedRequiredSources: 0
evidence:
  - Source manifest and connector run records
  - Fault-injection and pagination tests
owner: privacy-operations
```

Recording a status alone does not prove a connector searched accurately. Evidence must cover subject resolution, in-scope queries, pagination, source data, and mapping into the package.

## 14. Test Matrix to Prove Properties

These are test design criteria, not QA results of a specific system. Use synthetic data and authorized test accounts.

| Scenario | Expected Outcome |
| --- | --- |
| Valid user requests their own data | Case matches subject, includes source scope and reference cutoff |
| Outsider guesses case ID or tampers with subject ID | Cannot read sensitive state or download another case's data |
| Session with takeover risk requests sensitive export | Applies step-up verification or review flow per profile |
| Closed account or lost-login user | Valid intake and verification path exists without forcing fake account creation |
| Representative authorized only to submit, not receive copies | No download rights granted automatically to representative |
| Authorization revoked after package becomes ready | Recipient eligibility re-evaluated prior to delivery |
| Two people used the same email at different times | Histories never merged solely on matching email |
| Individual holds multiple verified IDs or pseudonyms | Data collected across approved in-scope links |
| Connector times out, drops pages, or external source stalls | Never falsely marked no-data or complete |
| Data mutates or hits retention expiry mid-process | Reference cutoff and preservation operate per profile |
| Document contains multiple individuals' data | Only reviewed portions provided; never mechanically dropped whole |
| Redaction on files with OCR, comments, or attachments | Removed content cannot be extracted from final artifact under defined checks |
| Oversized file, many pages, or format with active content | No silent truncation, no unsafe execution in chosen presentation |
| Download link shared or object storage accessed directly | Cannot bypass recipient and package-state conditions |
| Package expires, is revoked, or changes generation | New downloads enforce approved limits and version |
| Email scanner opens link prior to user | Does not burn valid access outside link-consumption contract |
| Case spans month-end, timezone change, or extension | Deadlines and notices match profile; never reset indefinitely |
| Unassigned staff attempts bulk export across cases | Blocked by assignment and permission boundaries |
| Case closed and artifact retention expires | Temp files, links, and non-retained evidence disposed per policy |

Counting HTTP `200` is insufficient. Compare package contents against authoritative source data, check manifests, other users' canary records, per-source statuses, storage ACLs, and all download paths. Measure completion rates alongside data quality and delivered scope.

## 15. Common Specification Mistakes

- **"Having a profile page supports the right of access."** Fails to cover data and processing details outside that page.
- **"Logged in means export everything immediately."** Ignores session risk, recipient rights, and aggregate package sensitivity.
- **"Always require government ID."** May over-collect while still failing to prove linkage to the target account.
- **"Search everything by current email."** Misses prior emails, recycled addresses, linked accounts, and shared usage.
- **"If a source errors, record no data."** Hides gaps and produces false completion claims.
- **"If a document names the requester, send it verbatim."** Neglects third-party data and disclosure bounds.
- **"A long URL ensures only the subject downloads it."** Confuses unguessability with authentication and object-level authorization.
- **"Notification sent equals case completed."** Fails to verify access was actually delivered per response method.
- **"Keep all drafts for audit."** Creates secondary sensitive stores without clear retention or purpose.

Subject access becomes a reliable capability only when an organization proves the full chain from requester to source data, disclosure decisions, and final recipient. Good specifications clarify scope, ambiguous data, and failed sources, tying each step to deadlines and evidence—fulfilling privacy rights without turning the process into a centralized data leak vector.
