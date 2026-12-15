# Privacy in Identity Proofing: Proof Enough, Process Data for Its Purpose

## 1. Why Does Identity Proofing Need a Privacy Design?

Identity proofing establishes the link between a registrant and a claimed identity with a defined level of confidence. To accomplish that, systems may have to process documents, personal information, facial photos, video, contact addresses, and anti-fraud signals. This is also a dataset capable of causing severe harm if misused.

**Privacy in identity proofing** is determining which data needs processing, for what purpose, by whom, for how long, and with what controls for the person whose data it is. It must be present throughout designing verification flows, selecting providers, operating, and closing out record lifecycles.

For example, a contractor portal only needs to know that the registrant was verified per policy and linked to the right account. If this portal also receives document photos, selfies, and full lookup responses, data spreads further without necessarily improving access decisions. An appropriate design keeps evidence where proofing accountability sits and transfers only necessary results and attributes to apps.

Privacy is also not solely preventing leaks. A well-encrypted system can still cause harm if it merges profiles across services, uses proofing photos to train models users never expected, or retains videos indefinitely without an appropriate purpose. [Source: NIST SP 800-63A-4, Sections 3.3 and 7](https://pages.nist.gov/800-63-4/sp800-63a/privacy/).

In an Identity and Access Management (IAM) platform, this design must accompany authentication, MFA, account provisioning, recovery, SSO, authorization, and auditing. **Least privilege** limits permissions of people and services; **data minimization** limits how much info they can collect, use, and retain.

After this lesson, learners can:

- Distinguish privacy from security and identity assurance levels.
- Map data flows from evidence capture through deletion or account termination.
- Apply data minimization, purpose limitation, and selective disclosure.
- Distinguish notice, consent, and applicable data-processing conditions.
- Design retention, authorization, logging, and handling of user requests without distorting verification results.

## 2. Scope: NIST Requirements and Implementation Choices

This lesson uses **NIST SP 800-63A-4** as its technical foundation for identity proofing and enrollment; points on sharing via federation connect to SP 800-63C-4. When content is presented as a NIST requirement, understand it within the document's applicability scope and corresponding assurance level. Architectural examples, field names, or statuses in this lesson are illustrative choices.

NIST SP 800-63A-4 distinguishes requirements in Section 3.3 from supplemental privacy guidance in Section 7. The document also contains provisions specific to U.S. federal agencies. Do not turn a requirement specific to that group of organizations into universal law for every enterprise or every country.

Retention periods, data usage conditions, scope of individual rights, and notice obligations also depend on sector, jurisdiction, and applicable policies. Design records must capture conditions actually applying to the service rather than assigning one retention period or one consent template to all cases. [Source: NIST SP 800-63A-4, Sections 3.3 and 3.7](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

### 2.1. Three Questions That Must Stay Separate

| Aspect | Primary Question | Example |
| --- | --- | --- |
| Identity assurance | Is there sufficient basis to link the registrant to the claimed identity? | Evidence validated and ownership verified per target IAL |
| Security | Who can access, alter, or steal data and results? | Encryption, service auth, RBAC/ABAC, privilege controls |
| Privacy | Is data processing necessary, purpose-bound, and aligned with explained expectations? | Not sending video to an app needing only the proofing outcome |

**IAL — Identity Assurance Level** is not the number of stored documents. Collecting more data does not automatically raise IAL; deleting data too early to the point of breaking workflow requirements also fails to make an appropriate design. Designs must satisfy the chosen assurance level while trimming processing beyond need.

## 3. Identifying Data and Responsibilities Before Choosing Tools

### 3.1. Typical Participating Parties

- **Applicant:** person requesting verification.
- **CSP — Credential Service Provider:** party responsible for providing proofing and identity registration services.
- **Proofing agent or trusted referee:** person participating in live inspection or handling exceptions within authority.
- **Validation source:** issuing party or accepted source confirming attributes and evidence.
- **Technology provider:** service reading documents, checking biometrics, video, or anti-fraud.
- **IdP and RP:** federated identity provider and relying application consuming results, in federated deployments.

One organization may hold multiple roles. Responsibilities must be described by function and actual data flows; a product label like "verification service" does not reveal which party receives, stores, or reuses data.

### 3.2. Inventorying Data by Purpose

| Data Group | Possible Purpose | Risks to Consider |
| --- | --- | --- |
| Identifying attributes | Resolve and cross-check identity | Identity theft, unintended record linking |
| Document photos or data | Check authenticity and attributes | Exposing unneeded details, copying into tickets or logs |
| Facial photos, video, biometric templates | Link person to evidence or support chosen flow | Re-identification, tracking, mismatch, reuse |
| Contact addresses | Confirmation, notification, and support | Exposing contact info, sending to wrong person |
| Device and network signals | Detect attack indicators | Over-tracking, inference beyond anti-fraud purpose |
| Results, reasons, and history | Decisions, auditing, dispute resolution | Mislabeling, leaking sensitive source or decision details |
| Notice and consent records | Prove presented content and user choices | Over-logging traces or using consent out of scope |

Inventories should also record source, recipients, storage location, read permissions, sharing conditions, and deletion conditions. According to NIST, privacy risk assessments must cover photos, videos, biometrics, evidence copies, data processed by third parties, and data capable of identifying individuals once combined or analyzed. [Source: NIST SP 800-63A-4, Section 3.3.1](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#privacy-risk-assessment).

## 4. Data Minimization at Every Step

Minimization is not merely dropping a few form fields. Limits are needed at four points: **collection, processing, retention, and sharing**.

### 4.1. Decide Verification Needs Before Collecting Evidence

Before requesting documents, a service must identify why an account must bind to a real-world human and which IAL fits. A feature needing only a sign-in account does not naturally need the same evidence volume as a workflow requiring a verified identity.

If the chosen process mandates specific core attributes or evidence combinations, satisfy them. For instance, SP 800-63A-4 requires core attributes including a government identifier in corresponding IAL workflows. That does not mean every app screen, every RP, or every log gets to receive that ID number. [Source: NIST SP 800-63A-4, Section 2.2](https://pages.nist.gov/800-63-4/sp800-63a.html#core-attributes).

### 4.2. Separate Ephemeral Processing Needs from Long-Term Storage Needs

A field may be needed to issue a validation query yet not need to remain in the application database afterward. A photo may be needed to perform comparison, while the audit record needs only evidence reference, method, policy version, and result.

However, do not delete early before fulfilling obligations of the chosen workflow. Distinguish data serving proofing execution, data serving the subscriber account, dispute-handling records, and data required by applicable retention rules. Each group has its own purpose and lifecycle.

### 4.3. Reduce Data Sent to Each Party

A document-checking provider should receive only inputs needed for its assigned task. An application consuming outcomes does not inherently need that provider's raw inputs. A customer support tool should also not receive document photos merely so staff can locate applications more easily.

Masking or cropping data can help in display and shared copies, yet must not strip features that validation needs to inspect. Where full copies must be processed in one step, restrict processing location, retention duration, and viewers, then generate reduced representations for other tasks.

NIST requires limiting processing to the minimum info needed for proofing, fraud prevention, and supplying attributes for RP decisions. "Might be useful in the future" is not a concrete enough purpose to design around keeping everything. [Source: NIST SP 800-63A-4, Sections 3.3.2 and 7.1](https://pages.nist.gov/800-63-4/sp800-63a/privacy/#collection-and-data-minimization).

## 5. Data Mapping and Reference Architecture

```mermaid
flowchart LR
    A[Registrant] -->|Evidence per workflow| P[CSP Intake Portal]
    P -->|Required inputs| V[Validation and Verification Service]
    V -->|Minimal query| S[Accepted Sources]
    S -->|Cross-check result| V
    V -->|Result and references| R[Result Record]
    P -->|Time-bounded data to retain| E[Protected Evidence Store]
    E -->|Duty-based viewing| H[Authorized Personnel]
    H -->|Decision and rationale| R
    R -->|Account link and needed attributes| I[IAM or IdP System]
    I -->|Assertion and permitted attributes| RP[RP Application]
    R -->|Minimal events| L[Audit Logs]
    E -->|Retention purpose ended| D[Deletion and Confirmation Flow]
```

This is an illustrative architecture. It highlights that evidence stores, result records, account stores, and logs may require different permissions and lifetimes. Not every system needs the exact number of components shown in the diagram.

Key questions when reading flows:

1. Which data leaves the user's device and enters whose domain?
2. Does the capture SDK send additional telemetry or device identifiers?
3. Do provider responses contain excess data that the system accidentally logs?
4. Do photos or tokens appear in URLs, traces, session-replay tools, or bug reports?
5. Upon deleting an application, how are copies in temp stores, queues, logs, and providers handled?

A screen with just two fields can still generate multiple hidden data flows. Therefore, inventory browser integrations, backend integrations, and support operations alike.

## 6. Notice and Consent Must Carry Concrete Meaning

### 6.1. Notice at Time of Collection

NIST requires CSPs to clearly notify at collection time: data purpose, which info is mandatory or voluntary, consequences of non-provision, which data is saved in the account, and retention info or related support request mechanisms.

Merely placing a link to lengthy terms does not ensure registrants understand the flow. UIs should present core points in plain language right where users act, then allow reading full details. [Source: NIST SP 800-63A-4, Sections 3.3.2 and 7.2](https://pages.nist.gov/800-63-4/sp800-63a/privacy/#notice-and-consent).

Example of notice content needed, populated with the service's real info:

```text
Purpose: cross-check identity evidence and confirm you are the subject of the evidence.
Required data: attributes and evidence listed for this workflow.
Processors: service-providing organization and stated task-executing partners.
Retention: data categories, start trigger for retention countdown, and handling upon expiration.
Choices: alternative verification methods or support channels, if offered.
Contact: how to request data corrections, reviews, or privacy issue handling.
```

This is a content framework for drafting UI, not a ready-to-apply policy template. Products must state specific details instead of generic descriptions.

### 6.2. Consent for One Purpose Is Not Consent for Every Purpose

Under SP 800-63A-4, the CSP must obtain explicit, informed consent before collecting and using biometrics per applicable requirements. If recording proofing sessions, the CSP must notify and obtain consent prior to recording, alongside publishing retention schedules and deletion procedures.

The following choices should not be bundled together:

- Performing facial comparison to verify identity.
- Recording and retaining the entire video session.
- Using data to train or improve models.
- Using attributes for marketing or offering other services.

Consent language must tie to actual purposes, data, and notice versions. An "I agree" checkbox does not solve failing to name recipients or failing to limit purposes. Consent also does not replace risk assessments and other processing conditions applicable to the organization. [Source: NIST SP 800-63A-4, Section 3.11](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-the-use-of-biometrics), [Section 4 on recording](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

### 6.3. Optional Data Needs Meaningful Choice

For supplemental purposes outside the identity service, re-evaluate risks, notices, and suitable controls. When using consent for those supplemental purposes, do not make accepting supplemental purposes a condition for using the identity service under NIST guidance.

If a user declines a collection option, the system should clarify alternative methods or how to request support if available. Do not promise every service offers every choice; also do not label a field "optional" when leaving it blank blocks progression without explanation. [Source: NIST SP 800-63A-4, Section 7.3](https://pages.nist.gov/800-63-4/sp800-63a/privacy/#use-limitation).

## 7. Biometrics, Video, and Anti-Fraud Data

### 7.1. Distinguishing Samples, Templates, and Outcomes

Selfies, video samples, feature representations or templates, and match outcomes play different roles. Templates should not be treated as harmless simply because humans cannot view them like photos. Linkability, re-identification, or misuse still depend on how systems are built and supplemental data.

A "match/no-match" outcome can also cause major impact when linked to a person's name and used to deny service. Therefore, data minimization is not merely replacing photos with a score while neglecting the rest of the workflow.

### 7.2. 1:1 Comparison and 1:N Search Have Different Scopes

| Usage | Question | Privacy Consequence |
| --- | --- | --- |
| 1:1 comparison | Does registrant sample match reference sample of claimed identity? | Requires protecting samples and controlling false mismatches in that case |
| 1:N search | Does sample appear in another set of records? | Expands comparison scope, enabling cross-record linkage and false positives |

Do not switch from 1:1 to 1:N merely because a vendor includes deduplication features. Under NIST, using 1:N for resolution, deduplication, or fraud detection must rest on a privacy risk assessment and satisfy corresponding requirements. Never deny registration based solely on 1:N search results without manual review confirming the match is not a false positive. [Source: NIST SP 800-63A-4, Section 3.11](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-the-use-of-biometrics).

### 7.3. Not Every Process Mandates the Same Biometrics

IAL2 includes pathways not using automated biometric matching. In NIST terminology, Non-Biometric Pathway may still include an agent manually comparing facial photos; the pathway name does not mean zero facial data processing.

At IAL3, Revision 4 requires collecting and retaining biometric samples for purposes stated in the standard. Thus, one cannot assert a universal rule "all samples must be deleted immediately after comparison" across all IAL levels. Choose a workflow meeting assurance needs, then identify processing and retention genuinely required. [Source: NIST SP 800-63A-4, Sections 4.2.6 and 4.3.3](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

### 7.4. Anti-Fraud Still Needs Purpose Limitation

Device fingerprints, IP addresses, error histories, and network signals can help spot attacks, yet when aggregated can also build behavioral profiles. Specify which signals are needed for which fraud types, who may use them, and how long they are retained.

A "needs investigation" outcome does not equal "confirmed fraud". If data is shared across systems, false labels can cause lasting harm to legitimate people. Mechanisms are needed to update, correct, or retract conclusions after handling appeals. NIST mandates privacy risk assessments of fraud-check technologies prior to deployment. [Source: NIST SP 800-63A-4, Section 3.2](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#fraud-management).

## 8. Retention and Deletion per Data Type

### 8.1. Retention Policy Needs More Than a Number

A retention policy may need to state:

1. Data type and storage location, including copies at providers.
2. Retention purpose after proofing finishes.
3. Clock-start trigger: upload, decision, dispute closure, or account closure.
4. Specific duration or deletion condition.
5. Permitted exceptions, approver, and review schedule.
6. How to verify data was deleted or removed from ordinary use.

No single duration in this lesson applies to all document photos, videos, biometric templates, and logs. NIST mandates documented policies for retention, protection, and deletion; for biometrics, there are also requirements to publish default retention durations and deletion workflows aligned with applicable conditions. [Source: NIST SP 800-63A-4, Sections 3.1 and 3.11](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

| Record Group | Lifecycle Design Basis |
| --- | --- |
| Incomplete applications | Need to resume workflow and handle errors; do not keep indefinitely by default |
| Raw evidence of processed applications | Proofing needs, dispute resolution, or applicable retention conditions |
| Proofing results in account | Need to prove achieved level and manage identity lifecycle |
| Anti-fraud data | Investigation purpose, data quality, and conclusion update conditions |
| Audit logs | Decision and access tracing; trim unnecessary direct details |
| Notice and consent records | Ability to verify purpose, selections, and applied versions |

### 8.2. Deletion Must Follow Actual Data Flows

Deleting a row in the main database may still leave images in object storage, thumbnails, temp files, caches, exports, dead-letter queues, logs, or vendor stores. Workflows must track copies created across the real architecture.

An illustrative implementation flow:

```text
Receive request or retention-expiration event
    -> Identify application and scope of related data
    -> Check deletion eligibility and active legal/policy holds
    -> Stop sharing or no-longer-appropriate access
    -> Delete data across operational stores and notify processors
    -> Handle backups per policy and restore capability
    -> Confirm completion; write minimal execution record
    -> Notify result and any portion unable to be deleted if applicable
```

Never record "fully deleted" merely upon creating a pending deletion request. Where obligations require retaining part of the data, restrict usage purpose and explain the retained portion per applicable procedures.

### 8.3. Backups and Recovery Are Part of the Design

Policy must define how long backups stay, who may restore, and how to stop deleted data from re-entering operational stores after a restore. Deletion requests occurring after backup timestamps may need re-application.

Encryption helps protect backups, yet key deletion achieves the intended effect only when design covers the exact keys, copies, and related data scope. Never treat enabling encryption as equivalent to performing data deletion.

## 9. Authorizing Humans and Workloads Handling Proofing

### 9.1. RBAC Defines Roles, ABAC Limits Context

| Subject | Permissions Potentially Needed | What Should Be Restricted |
| --- | --- | --- |
| Proofing agent | View assigned applications and record checks | Cannot bulk-download evidence store or access all tenants |
| Trusted referee | View facts needed for exception applications | Cannot arbitrarily alter policies or erase audit trails |
| Support staff | View status and guide resolution | Does not receive photos, templates, or source info unless needed |
| Validation service | Read inputs and write results for assigned tasks | Cannot list all evidence or use data for other purposes |
| Enrollment service | Receive results and link right accounts | Does not inherently need document photos or video |
| Privacy request handler | Execute requests within authority | Cannot arbitrarily approve exceptions or export data untraceably |

RBAC can grant permission groups by job function. ABAC can add tenant, assigned application, access purpose, workflow status, or grant-duration conditions. These conditions must be checked server-side, even when UIs hide buttons.

### 9.2. Privileges and Service Identities Need Lifecycles Too

Workload accounts reading evidence must have dedicated identities, least privilege, and revocability. Never share one API key across test, production, and all vendors. Staff permissions must be revoked when leaving duties or finishing application-handling needs.

Emergency access may be needed in some organizations, yet should have rationale, scope, duration, and review per policy. Being an infrastructure admin does not automatically create a need to view every document photo.

### 9.3. Logs Must Support Investigation Without Copying Evidence

Logs can record internal application ID, actor, action, timestamp, policy version, and result. Avoid logging full vendor requests/responses, as they can contain ID numbers, photos, or tokens.

Example of a data-minimized internal event; this is not a NIST-mandated schema:

```json
{
  "event": "proofing.decision.recorded",
  "case_ref": "case_demo_013",
  "actor_ref": "agent_demo_07",
  "decision": "approved",
  "policy_version": "proofing-policy-v3",
  "evidence_refs": ["evidence_demo_a"],
  "raw_document_included": false
}
```

Reference IDs can still relate to individuals when traced back to applications. Data-minimized logs still require authorization and appropriate retention periods.

## 10. External Providers and Secondary Uses

When integrating OCR, biometric, or video services, verify in practice where data arrives, what functions use it, whether it is forwarded, and what deletion mechanisms exist. An API returning only outcomes does not prove the provider does not store inputs.

Items to clarify in designs and agreements include:

- Roles and responsibilities of parties for each task.
- Inputs, outputs, and extra telemetry collected.
- Processing purposes, potential use for model training or evaluation.
- Subprocessors, processing locations, and operational support scope.
- Retention, deletion, backup policies, and execution confirmation mechanisms.
- Incident notification, appeal support, and integration termination mechanisms.

If wanting to use real photos for testing or improvements, treat that as a separate processing activity needing its own evaluation. Users providing photos for proofing does not automatically cover every research activity. NIST sets voluntariness, notice, and consent requirements in technology testing scenarios using corresponding user data. [Source: NIST SP 800-63A-4, Sections 3.3, 3.5, 3.11, and 3.13](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

Development environments should use synthetic data or datasets with appropriate usage scopes. Redacting names from real document photos is not enough to consider photos anonymized, since faces, document numbers, or other details can still identify individuals.

## 11. Sharing Results Across IAM and Federation

### 11.1. RPs Usually Need Bounded Results and Attributes

An RP may need an account identifier within its scope, established IAL level, relevant verification timestamp or context, and attributes required for functionality. That does not inherently grant the RP access to the entire evidence dossier.

In another example, if a feature only needs to know a user meets an age threshold, a derived value like `age_over_threshold` reduces data compared to full date of birth. However, the source must be genuinely trustworthy to establish the attribute, and the result must bind to the exact person or account; a self-asserted boolean carries different value.

NIST SP 800-63C-4 encourages derived attributes when meeting needs and reducing unnecessary RP data collection. Merely renaming fields does not protect data if another token still carries full birth dates or documents. [Source: NIST SP 800-63C-4, Section 7.3](https://pages.nist.gov/800-63-4/sp800-63c/privacy/#data-minimization).

### 11.2. Per-RP Identifiers Reduce Unneeded Correlation

A shared identifier used across all apps makes correlating user activity across parties easier. Pairwise pseudonymous identifiers can reduce certain correlation capabilities by using RP-scoped identifiers.

Pseudonymization does not mean complete anonymity. If all RPs still receive the same email, document number, or identifying certificate, they can correlate via those attributes. Central IdPs can also observe sign-in activity in hub-and-spoke federation models. [Source: NIST SP 800-63C-4, Section 7.1](https://pages.nist.gov/800-63-4/sp800-63c/privacy/#minimizing-tracking-and-profiling).

### 11.3. Tokens and Encrypted Representations Still Need Sharing Policies

Signed JWTs do not make content secret. Token encryption protects against parties lacking decryption keys, yet legitimate recipients still read sent payloads. Thus, decide permitted data sharing before picking message packaging and protection mechanisms.

Similarly, replacing ID numbers with hash values does not automatically guarantee anonymity. If values are guessable or reused consistently across places, guessing and correlation risks remain. Evaluate representations, access permissions, and correlation needs instead of merely checking whether data is no longer plaintext.

## 12. Access, Correction, Deletion Requests, and Resolving Errors

Users need an easy-to-find channel to report inaccurate data, impersonation, false rejection, or learn how their applications are handled. NIST mandates redress mechanisms for identity proofing issues and requires evaluating their effectiveness. [Source: NIST SP 800-63A-4, Sections 3.6 and 7.4](https://pages.nist.gov/800-63-4/sp800-63a/privacy/#redress).

A request-handling flow should balance two needs:

- Confirming sufficiently that the requester has authority over the record, avoiding sending evidence to impersonators.
- Avoiding forcing users to supply excessive extra data or repeat workflows heavier than needed to handle the issue.

Correcting a contact address does not mean rewriting original evidence. If changes affect verified identity, systems may require supplemental validation or verification per policy. Preserve enough decision history to explain changes without keeping wrong data active as current truth.

Error messages must also limit data disclosure. Guide users to supplement or request review without confirming exact internal source values. Answering an anonymous inquiry with "document number is right, only birth date was wrong" can turn the system into an oracle helping guess personal data.

For deletion requests, explain executed scope, data that must be kept if any, and how to appeal or track outcomes. Do not equate withdrawing consent for an optional purpose with every related record immediately vanishing regardless of applicable retention conditions.

## 13. Privacy Risk Assessment by Impact on Individuals

NIST requires CSPs to conduct and document privacy risk assessments, review periodically, and update when service changes alter personal data processing. Summaries must be provided to RPs using the service so they can assess related risk portions. [Source: NIST SP 800-63A-4, Section 3.3.1](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#privacy-risk-assessment).

Assessments can step through processing activities, potential issues, impacts on individuals, and mitigations:

| Activity | Potential Issue | Impact | Illustrative Mitigation |
| --- | --- | --- | --- |
| Keeping document photos after completion | Data persists beyond need | Increases harm from misuse or breaches | Classify retention, restrict access, delete when purpose ends |
| Sharing anti-fraud outcomes | Wrong labels propagate across services | Unfairly denied or suspected | Distinguish conclusion levels; maintain correction/update workflows |
| Broad device tracking | Cross-context tracking outside proofing | Loss of control or unexpected surveillance | Limit signals, purposes, and lifetimes |
| Using real data for testing | Reuse outside original purpose | Exposing or re-identifying users | Prefer synthetic data; evaluate and control separate activities |
| Automated rejections from mismatches | Tools perform poorly for user groups | Loss of service access | Test performance, provide manual review and suitable pathways |

Three helpful objectives when reviewing designs are:

- **Predictability:** users and operators can reasonably understand and anticipate how data will be handled.
- **Manageability:** ability to govern data granularly, such as editing, deleting, and selective disclosure.
- **Disassociability:** ability to process data or events without binding to individuals or devices beyond operational needs.

These complement confidentiality, integrity, and availability. An encrypted store used for unexpected purposes may protect secrets from outsiders yet still lack predictability. [Source: NIST SP 800-63A-4, Section 3.3.1](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/), [SP 800-63C-4, Section 7.1](https://pages.nist.gov/800-63-4/sp800-63c/privacy/).

Changes like adding SDKs, enabling 1:N, switching vendors, sharing extra attributes, or extending video retention all alter risk. Privacy risk assessments must track those changes rather than sitting as a document signed once at project kickoff.

## 14. Example: Reducing Data for a Contractor Portal

An enterprise uses a CSP to verify contractors before opening accounts. The initial design sent the CSP's entire result package to the access portal, attached document photos to support tickets, and let project management view records "for convenient checking".

Needs analysis revealed managers only need confirmation that the account belongs to the right person and the contract remains active. They do not need document photos to decide which project someone joins.

The design was revised as follows:

1. The CSP processes evidence under the enterprise's chosen workflow and IAL. The system records purpose, notice, and required consent choices.
2. The evidence store allows duty-based access strictly for roles handling proofing or related records.
3. IAM receives results, identifiers needed for account binding, and functional attributes; photos are not copied onto standard accounts.
4. The project portal uses contract status and approvals to grant RBAC/ABAC permissions. Proofing results do not auto-grant admin rights.
5. Support tickets use application IDs and status. If evidence review is needed, authorized personnel go through controlled storage rather than attaching copies.
6. Retention policies separate evidence, results, and logs. Deletion workflows cover both the CSP and internal stores.
7. When an identity error appeal arrives, designated staff hold sufficient references to investigate without opening the evidence store to entire project teams.

What changed was trimming data per party and clarifying responsibilities. The workflow still verifies sufficiently per chosen levels; privacy must never serve as an excuse to mark passed before completing required conditions.

## 15. Common Misconceptions

| Statement | Correct Understanding |
| --- | --- |
| "Encrypted means privacy is solved." | Encryption protects part of access; purpose limits, data volume, and retention remain needed. |
| "Users agreed to all terms." | Must know what they were notified of and consented to; consent does not replace all other controls. |
| "Collecting more documents raises IAL." | Assurance depends on overall requirements and verification methods. |
| "Proofing used photos, so photos must stay for account lifetime." | Processing needs and retention needs must be determined separately per workflow. |
| "All data must be deleted right after comparison." | Some levels and purposes carry retention requirements; build policies per data and applicable rules. |
| "Templates or hashes are anonymous data." | Linkability and re-identification must be assessed in real contexts. |
| "RPs consume results, so they need all evidence." | RPs need data fitting functions and agreements, not copies of dossiers by default. |
| "Anti-fraud data stays forever." | Anti-fraud activities also need privacy assessments, quality checks, and data lifecycles. |
| "Deleted from database means completely gone." | Operational copies, logs, exports, backups, and vendors remain. |
| "Admins always get to view all evidence." | Privileges must attach to duty, scope, and proper audit trails. |

Good privacy design helps systems verify identity sufficiently while minimizing data volume and out-of-scope uses. Outcomes must hold across the whole lifecycle: from intake forms, verification tools, and operators through IAM accounts, attribute-consuming apps, and retention-end workflows.

## References

- [NIST SP 800-63A-4 — Identity Proofing Requirements: privacy risk assessment, notice, data protection, biometrics, and redress](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).
- [NIST SP 800-63A-4 — Privacy Considerations: data minimization, consent, and use limitation](https://pages.nist.gov/800-63-4/sp800-63a/privacy/).
- [NIST SP 800-63A-4 — Identity Assurance Level Requirements: pathways and requirements per IAL](https://pages.nist.gov/800-63-4/sp800-63a/ial/).
- [NIST SP 800-63A-4 — Full text: concepts, core attributes, and identity lifecycle](https://pages.nist.gov/800-63-4/sp800-63a.html).
- [NIST SP 800-63C-4 — Privacy Considerations: minimizing tracking, per-RP identifiers, and derived attributes](https://pages.nist.gov/800-63-4/sp800-63c/privacy/).
