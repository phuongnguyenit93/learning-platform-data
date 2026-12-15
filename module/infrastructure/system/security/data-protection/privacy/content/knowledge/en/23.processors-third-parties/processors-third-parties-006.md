# Subprocessor Management

## 1. Why Govern Parties with Whom the Organization Has No Direct Contract?

An online learning platform engages a SaaS vendor to send study notifications. That SaaS vendor in turn uses a cloud provider to store recipient lists, a monitoring provider to receive error logs, and a customer support service able to view tickets. If the platform only reviews its contract with the initial SaaS vendor without knowing **who actually receives, stores, accesses, or processes data at downstream tiers**, the privacy program can overlook major risks.

Vendors engaged by a **processor** to perform personal data processing activities on behalf of a **controller**, within a specific processing chain, are commonly termed **subprocessors**. Managing subprocessors does not mean the organization must personally inspect every server of every company in the chain; it means maintaining **visibility, evaluation, contractual obligations, change controls, monitoring, and accountability** proportionate to the outsourced processing risks.

A new partner in the chain can alter **where data are processed, who can access them, what lands in logs, how long data persist, and whether user requests can be fulfilled**. Thus, subprocessor management is integral to **Privacy by Design, data sharing governance, and impact assessments**—not merely a procurement or legal formality.

This **Subprocessor Management** lesson belongs to the **Processors and Third Parties** chapter of **SECURITY_DATA_PROTECTION_PRIVACY**. It frames the topic across the full data lifecycle: purpose specification, collection/sharing minimization, transparent notice, individual rights, retention/deletion, data transfers, and technical/organizational safeguards.

### Learning Outcomes

After this lesson, readers will be able to:

1. Distinguish **controllers, processors, subprocessors, sub-subprocessors, other suppliers, and independent controllers** based on actual activities.
2. Describe the chain of accountability and data flows from the controller through multiple service-delivery tiers.
3. Understand requirements for **prior written authorization, change notifications, and opportunity to object** under GDPR Article 28(2) where applicable, without over-generalizing to every legal system.
4. Build a **subprocessor register** covering purposes, datasets, locations, access rights, retention, and contracts.
5. Organize **risk-based due diligence, flow-down contracts, transfer checks, and recipient risk assessments**.
6. Design a lifecycle workflow: **proposal → assessment → authorization → deployment → monitoring → change → termination**.
7. Apply controls including **field allowlists, tenant isolation, IAM, JIT, safe logging, key management, API scopes, and egress gates**.
8. Coordinate with subprocessors on **DSARs, choice withdrawals, restriction/deletion, incidents, and backup restores**.
9. Distinguish **documentary evidence** from **technical evidence of live running systems**.
10. Handle challenging cases: embedded SDKs, AI model providers, multi-tier subprocessors, silent changes, and objection rights.

> **Legal Scope Note:** GDPR is used as a prominent reference framework for controller–processor–subprocessor relationships. Laws in Vietnam, other countries, and regulated sectors carry their own terms, contract conditions, transfer rules, notices, and liabilities; always check current statutes per activity. Internal approval of a subprocessor **does not by itself make processing lawful**, and omitting a party from a list **does not prove that party processes no data**.

## 2. Subprocessors Are Defined by Activity, Not Company Label

An organization may play different roles across activities:

- **Processor** when carrying out a processing task on a controller's instructions.
- **Independent controller** for an activity whose purposes/means it determines independently, where law and facts align.
- **Subprocessor** when engaged by another processor to process personal data within a controller's service chain.
- **Non-processing supplier** in the activity at hand—for example, delivering physical supplies without touching personal data.

**Contract labels like “vendor,” “partner,” “subcontractor,” “reseller,” or “cloud provider” do not decide roles.** Inspect which data pass through, who decides essential purposes/means, whose instructions apply, who holds access, and actual processing tasks.

### 2.1. Classification Examples

| Scenario | Potential Role in Specific Flow | What to Verify |
| --- | --- | --- |
| School decides purpose of running a platform for learners | Potentially the activity controller | Actual role and applicable law |
| Platform company processes records per school instructions | Potentially a processor | Contract and purpose decision authority |
| Platform rents cloud host to store school records | Potentially a subprocessor | Access/storage/backups and contracts |
| Cloud host rents auxiliary infra to execute same chain | Potentially a sub-subprocessor | Contract chain, permissions, data |
| Platform runs an analytics tool for its own decided purpose | Not automatically the school's subprocessor | Who is the controller of that analytics? |
| Learner proactively shares profile with external service via separate feature | Potentially independent controller/recipient | Transfer flow, rights, and duties |
| Office-supply vendor touching zero personal data | Not a subprocessor of the data flow by default | Confirm zero system access in practice |

A SaaS service may act as a **processor for service-delivery data** yet an **independent controller for certain account/administration activities**. Separate activities and datasets rather than applying one label to the entire legal entity.

### 2.2. Useful Technical Signals That Are Not Conclusive Alone

- Do service accounts or vendor staff access the system?
- Does it receive requests containing personal data?
- Does it store, transmit, modify, delete, organize, or analyze data?
- Can it see metadata like IPs, URLs, IDs, or log contents?
- Is it permitted to use data for secondary purposes?
- Does another entity perform work on its behalf?
- Who determines retention and onward recipients?

**You cannot rely solely on plaintext visibility to decide whether a party “processes” data.** Storing or transmitting encrypted data can still constitute personal data processing; evaluate roles under applicable law and actual conditions.

## 3. The Controller → Processor → Subprocessor Chain

~~~mermaid
flowchart TD
    C[Controller: determines purposes/means] -->|Processing contract and instructions| P[Processor: learning platform]
    P -->|Contract and appropriate authorization| S1[Subprocessor A: cloud hosting]
    P -->|Contract and appropriate authorization| S2[Subprocessor B: email delivery]
    P -->|Contract and appropriate authorization| S3[Subprocessor C: support tooling]
    S1 -->|Subcontracting chain if relevant| SS[Sub-subprocessor: auxiliary infra]
    S2 -->|Subcontracting chain if relevant| SM[Sub-subprocessor: delivery network]
    C -.->|Oversight, approval/contract terms| S1
    C -.->|Oversight, approval/contract terms| S2
    C -.->|Oversight, approval/contract terms| S3
~~~

In this diagram, obligation arrows **illustrate accountability and contractual flow**. They do not imply the controller must sign direct contracts with every subprocessor; responsibility and authorization conditions depend on contracts and law.

### 3.1. Obligations Must Flow Continuously Down the Chain

If a processor commits to using data strictly for transactional emails, engaging a subprocessor **must not turn those data into marketing or out-of-scope model training**. Relevant restrictions must cascade into contracts, service designs, and live configurations.

### 3.2. Chains Often Extend Beyond Two Tiers

Subprocessor A may engage Subprocessor B for infrastructure. Governance must consider **onward subcontracting authorization** and how essential obligations flow down, rather than stopping at tier-one lists when deeper tiers process scoped data.

### 3.3. Never Confuse “Indirect Access” with “Zero Risk”

A vendor using an admin dashboard or remote support channel can touch data without owning the primary database. Conversely, automated transmission pipelines can process at massive scale without any human reading records visually.

## 4. Why Organizations Must Know What Subprocessors Do

Subprocessor governance prevents:

- **Shadow processing:** a new entity processes data without appearing in inventories.
- **Purpose creep:** recipients reuse data for new purposes.
- **Data over-sharing:** transmitting full profiles instead of required fields.
- **Geographic drift:** shifting storage regions or remote access unassessed.
- **Hidden sub-subprocessors:** deeper chains than originally disclosed.
- **Access creep:** vendor accounts retaining permanent access.
- **Retention gaps:** data deleted at the processor yet lingering in subprocessor logs/backups.
- **DSAR failures:** inability to find, rectify, restrict, or delete data in scope.
- **Incident coordination failures:** downstream provider suffers a breach while upstream finds out too late.
- **Vendor lock-in:** inability to return or delete data at termination.
- **Policy-to-implementation gaps:** DPA sounds solid while SDKs/configs leak extra fields.
- **Chain transparency gaps:** notices/data maps drift out of sync with live operations.

The goal is not to label every subprocessor high-risk. The goal is to **know, bound, and oversee proportionately** to data types, impact, permissions, and actual roles.

## 5. GDPR Article 28 Obligations: Precise Understanding

Where GDPR governs the relationship, **Article 28(2)** provides that the processor shall not engage another processor without **prior specific or general written authorization of the controller**. Under general written authorization, the processor must **inform the controller of any intended changes concerning the addition or replacement of other processors**, thereby giving the controller the opportunity to object.

**Article 28(4)** provides that when a processor engages another processor for specific processing activities on behalf of the controller, **the same data protection obligations as set out in the controller–processor contract under Article 28(3)** shall be imposed on that other processor by contract or other legal act, in particular providing sufficient guarantees regarding technical and organizational measures. Where that other processor fails to fulfill its obligations, the initial processor **remains fully liable to the controller for the performance of that other processor's obligations**, per Article 28(4).

### 5.1. Operational Implications

1. **Never unilaterally add** subprocessors outside the controller's lawful/contractual authorization model.
2. Distinguish **specific authorization** versus **general written authorization**.
3. Under general authorization, maintain an effective **intended-change notification** and **opportunity to object**.
4. Subprocessor contracts must reflect required data protection obligations.
5. Maintain **evidence of authorization, notices, responses, contracts, and enforcement**.
6. Under Article 28(4), a processor cannot deflect all accountability by saying “it was our subprocessor's fault.”

### 5.2. Never Invent a Fixed Universal Notice Deadline

GDPR Article 28(2) specifies no universal day count for advance notice across all contracts. Notification windows, objection mechanics, dispute resolution, and termination triggers must be **explicitly agreed, practical in contract, and compliant with applicable law**. Never claim “7/15/30 days is a universal statutory standard.”

### 5.3. Controller Authorization Does Not Waive Other Duties

Controller approval of a subprocessor does not legitimize expanding purposes, sending excess sensitive fields, or unlawful international transfers. Still evaluate **legal bases, purpose limits, contracts, safeguards, transparency, and transfers**.

### 5.4. Do Not Apply Article 28 Mechanically to Every Entity

If a partner is an independent controller for its own activity, a subprocessor addendum cannot resolve the relationship. Establish correct roles, disclosure mechanisms, and corresponding obligations.

## 6. Specific Authorization vs. General Written Authorization

| Criterion | Specific Authorization | General Written Authorization |
| --- | --- | --- |
| Nature | Controller approves each specific subprocessor before delegation | Controller approves a general mechanism to engage other processors |
| Adding a new party | Usually requires explicit prior approval per agreed terms | Processor notifies intended additions/replacements, giving opportunity to object per Art. 28(2) |
| Evidence | Per-vendor/activity request, due diligence, approval | Written authorization, notice list/mechanism, change and objection history |
| Governance risk | Bottlenecks or skipped approvals if workflows lag | Notices miss right contacts; unclear objection mechanism |
| Verification point | Does approval match exact activity scope? | Are notice and objection mechanisms substantive per law/contract? |

### 6.1. Specific Authorization Does Not Require Monthly Paper Signatures

An electronic workflow recording **written proof, authorized approver, recipient, purpose, effective date, and version** can satisfy requirements under valid terms. Wet-ink signatures are not inherently required; follow applicable law and contract form.

### 6.2. General Authorization Is Not Permission for Secret Additions

A clause granting general subprocessor authorization **does not permit skipping notice of intended changes** where Article 28(2) applies. Controllers must receive notice and have a meaningful opportunity to object.

### 6.3. Objections Need a Real Resolution Workflow

When a controller objects, both sides need clear intake owners, contractual response windows, service-impact analysis, technical alternatives, and exit/termination options if unresolved. Never mark “notified” and treat objections like routine support bugs.

## 7. Subprocessor Management Lifecycle Model

~~~mermaid
flowchart TD
    A[Business need / vendor proposal] --> B[Classify roles and data flow]
    B --> C[Risk-based due diligence]
    C --> D[Inspect contract / transfers / controls]
    D --> E[Authorization / notice per applicable mechanism]
    E --> F{Eligible for use?}
    F -->|Not yet| G[Halt or choose alternative]
    F -->|Yes| H[Onboard with bounded permissions and data]
    H --> I[Test payloads, access, and destinations]
    I --> J[Monitor and review periodically]
    J --> K{Change / incident / termination?}
    K -->|Change| B
    K -->|Incident| L[Incident coordination]
    K -->|Termination| M[Offboarding / return / delete / revoke]
    L --> J
    M --> N[Evidence and closure]
~~~

### 7.1. Mandatory Control Gates to Separate

- **Contract gate:** Are contract terms, authorizations, and liabilities sufficient?
- **Privacy gate:** Do purposes, fields, subjects, retention, and transfers align?
- **Security gate:** Are access, data, and system protections vetted?
- **Technical gate:** Does the integration send/receive strictly approved scope?
- **Operational gate:** Are owners, alerts, DSAR, incident, and offboarding ready?

Never let signing a contract automatically activate a **production API key** prior to verifying live data behavior.

## 8. Start from the Processing Activity Register and Data Flows

To decide whether an organization is a subprocessor in a given activity, know **sources, data categories, purposes, systems, recipients, and lifecycle**.

~~~mermaid
flowchart LR
    U[Learner] --> A[Application]
    A --> P[Processor: platform]
    P --> C1[Subprocessor: cloud/database]
    P --> C2[Subprocessor: transactional email]
    P --> C3[Subprocessor: ticket support]
    P --> C4[Subprocessor: error monitoring]
    C2 --> C5[Sub-subprocessor: mail infrastructure]
    C3 --> C6[Sub-subprocessor: hosting]
    C1 --> C7[Other backup/location]
    C4 --> C8[Log and retention store]
~~~

### 8.1. Every Edge Requires Metadata

Drawing “Platform → Cloud” is insufficient. Specify:

- Which data or categories traverse the edge?
- Which exact processing operation occurs?
- Which principal sends/receives, in what context?
- Are direct identifiers, indirect identifiers, or sensitive data included?
- Where is the recipient located, and who provides remote support?
- Are there onward subprocessors?
- What condition/authorization permits this flow?
- How are rights, deletion, and restriction executed there?
- What operational evidence substantiates it?

### 8.2. Arrows Track Personal Data, Not Money

A vendor hired by a processor to design a logo without touching customer personal data is typically **not a subprocessor of that data flow**. Conversely, a free APM tool receiving stack traces containing emails may participate in personal data processing despite zero invoice cost.

### 8.3. Map Data by Version

Architectures evolve across SDKs, cloud regions, support tools, AI, and contracts. Maps need **owners, verification dates, update timestamps, and change triggers**—not a static one-time diagram.

## 9. Minimum Subprocessor Register Fields

| Governance Field | Question to Answer |
| --- | --- |
| Subprocessor ID & legal entity | Who actually performs the activity? |
| Parent processor | Engaged by whom, at which tier? |
| Service and purpose | Why are data processed? |
| Data categories | Contact, progress, events, logs, support, sensitive data? |
| Subject categories | Learners, teachers, children, employees? |
| Access model | Storage, transit, plaintext viewing, remote support? |
| Data lineage | First-party → processor → subprocessor → deeper tiers |
| Locations | Storage, backups, support, remote access regions |
| Authorization | Specific/general, document ref, scope, effective status |
| DPA/contract version | Binding instrument, flow-down clauses |
| Security assurances | Assessments completed and scope limits |
| Transfer mechanism | Cross-border transfer conditions where applicable |
| Retention/deletion | Schedules and return/delete mechanics, backups |
| Rights support | APIs/workflows for DSARs, restriction, deletion |
| Incident process | Contacts, notification, coordination mechanisms |
| Owner | Business/data owner and vendor manager |
| Criticality/risk | Harm potential and service dependency |
| Status | Proposed, authorized, active, suspended, offboarded |
| Change history | Additions, replacements, new regions/subprocessors |
| Last review/next trigger | Freshness of evidence |

### 9.1. Do Not Store Raw Personal Data in the Register

Governance registers need only **data categories, subject categories, field names, data-flow IDs, and security references**. Never build a table holding health notes or learner email lists just to prove vendor oversight.

### 9.2. One Legal Entity with Multiple Services Needs Per-Activity Records

A single cloud vendor offering both object storage and session replay represents two distinct flows in data, purpose, retention, and rights. Link them via a shared entity ID while **separating processing scopes**.

## 10. Sample Data Flow Record for a Subprocessor

~~~yaml
# Illustrative template; not an approved production record.
record_id: SUBPROC-EMAIL-01
controller_context: customer_school_as_assessed
parent_processor: learning_platform
subprocessor:
  legal_entity: example_email_provider
  service: transactional_delivery
  role_assessment: processor_under_parent_in_this_activity
purpose: send_approved_course_notifications
data_subject_categories:
  - enrolled_learners
allowed_data_fields:
  - approved_email_destination
  - approved_template_identifier
  - minimal_template_variables
forbidden_data_fields:
  - learning_grades
  - health_information
  - raw_support_messages
  - persistent_device_identifier
  - authentication_secrets
data_flows:
  source: platform_email_gateway
  destination: provider_approved_api
  downstream: must_be_disclosed_and_reviewed
locations:
  processing: to_be_verified
  support_access: to_be_verified
  backups: to_be_verified
authorization:
  model: general_or_specific_as_contract
  evidence_ref: approved_document_reference
contract:
  dpa_ref: signed_or_approved_reference
  flow_down_verified: pending_legal_review
  transfer_assessment: pending_if_applicable
security:
  credential_scope: send_approved_messages_only
  payload_allowlist: enabled_when_implemented
  audit: metadata_only
rights:
  deletion_and_access_process: documented_if_applicable
retention:
  at_recipient: approved_schedule_required
change_triggers:
  - new_data_field
  - new_subprocessor
  - new_country_or_remote_access
  - new_purpose
  - new_retention
  - incident
lifecycle_status: proposed_not_active
owners:
  business: product_data_owner
  technical: integrations_engineering
  privacy: privacy_team_review_role
~~~

Values like `pending` or `to_be_verified` mark **gaps to resolve**, never defaults to flip to “compliant.” Keep real data off while scope remains unclear.

## 11. Identifying Vendors Needing Subprocessor Assessment

Commonly overlooked categories:

1. Cloud databases, compute, object storage, backups, and CDNs.
2. Email/SMS/push notification providers.
3. Log/APM/error tracking and session replay tools.
4. Support ticketing, remote access, and customer success tooling.
5. Payment processing per activity-level role.
6. OCR, media processing, transcription, or video hosting.
7. AI model APIs, embeddings, vector search, and data annotation.
8. Data warehouses, ETL, BI, and conversion tracking.
9. Identity services and MFA providers.
10. Fraud detection, anti-abuse, and risk-scoring services.
11. Backup restoration and incident response contractors.
12. Software maintenance contractors holding production access.
13. External storage/collaboration tools receiving automated syncs.
14. Sub-subprocessors of the services above where relevant.
15. Corporate affiliates participating in the processing chain.

### 11.1. Payment Vendors Do Not Always Share One Role

A payment provider may be an independent controller for certain obligations/means while processing on behalf in others. Never drop every payment partner into a subprocessor register without a **role assessment**.

### 11.2. Anti-Fraud Services Are Not Exempt from Privacy

Security processing may carry different legal bases/conditions than marketing, yet still requires **minimization, rights, retention, recipient scoping, and impact assessments**.

### 11.3. Even Log Metadata Can Be Personal Data

IPs, correlatable request IDs, routes containing user IDs, query-string emails, and session traces can identify individuals. Never exclude an APM provider simply because “we don't send the customers table.”

## 12. Risk-Tiering Subprocessors

Not every subprocessor needs identical scrutiny. Tier by **individual impact and risk of losing data control**, not contract price.

| Factor | Lower When | Higher When |
| --- | --- | --- |
| Data types | Aggregated technical metrics not reasonably identifiable | Sensitive data, children, private chats |
| Scale | Limited volume | Many individuals, multiple tenants |
| Linkability | Short-lived, purpose-scoped IDs | Global IDs, multi-source raw records |
| Access | Encrypted/restricted; few staff need access | Plaintext, broad frequent support access |
| Purpose | Narrow, transparent task | Profiling/inference, secondary uses |
| Supply chain | Shallow tiers, easy to trace | Deep tiers, hard to trace |
| Locations | Assessed with proper safeguards | Unclear regions/remote access, complex transfers |
| Lifecycle | Deleted and evidenced on schedule | Data lingering in uncontrolled logs/backups |
| Substitutability | Clear migration and purge plan | Severe vendor lock-in |
| Rights & incidents | Fast support with evidence | Lacking contacts/processes, hard to coordinate |
| Track record | Prompt fixes, current info | Repeat deviations or opacity |

### 12.1. High Risk Does Not Automatically Mean Prohibited

Necessary sensitive-data workflows may legitimately use vetted partners with strong controls and valid conditions. Assess **necessity, safeguards, residual risk, roles, and statutory readiness**. Where mandatory requirements fail, however, a high aesthetic rating cannot rescue the integration.

### 12.2. Never Let an “Average Score” Mask Mandatory Failures

A vendor scoring 95% on a checklist yet **lacking authorization under the applicable legal model** or **sending health data for an unauthorized independent purpose** may still need to be halted. Separate **mandatory gates** from optimization scores.

## 13. Pre-Onboarding Subprocessor Due Diligence

Due diligence groups:

| Group | Questions/Checks |
| --- | --- |
| Roles and purposes | On whose behalf, under whose instructions? Any independent uses? |
| Data categories and scope | Which fields, whose data, from which sources? |
| Subcontracting chain | List, functions, change notifications, flow-down |
| Security controls | Authentication, authorization, encryption, logs, backups, monitoring |
| Isolation | Tenant isolation, support access, sandbox/production |
| Locations and transfers | Storage, remote access, DR, subprocessor locations |
| Retention & deletion | TTL, return/delete, logs, backups, evidence |
| Rights support | Search, export, rectification, deletion, restriction per conditions |
| Incident response | Detection, notification, investigation, remediation |
| Contract | DPA/flow-down duties, audit/info, termination |
| Independent proof | Scoped audit reports or certifications |
| Operational readiness | Owners, contacts, contractual SLAs, substitutability |

### 13.1. Ask “Who Sees Data?” by Staff Role

A service may store data in Region A while support personnel in Region B hold remote access. Knowing only the **data center region** fails to capture actual flows and transfer/access conditions.

### 13.2. Ensure Data Are Not Used for Secondary Purposes

Ask explicitly: does the recipient use payloads for **proprietary analytics, advertising, AI training, product improvement, or cross-customer merging**? Answers must match roles, contracts, configurations, and tests—not marketing slogans.

### 13.3. Having Paperwork Is Not Proof of Runtime Effectiveness

SOC 2, ISO 27001, or internal policies support assessment, yet verify **scope, period, exceptions, systems, and controls governing this exact flow**. They do not prove controller authorization, valid purpose, or accurate retention.

## 14. Evidence Levels and How to Read Them

| Evidence | What It Can Show | Insufficient to Conclude |
| --- | --- | --- |
| Public policy | Vendor stated commitments | Customer account's specific configuration |
| Subprocessor list | Published vendor list | Exhaustive live flow list unless reconciled |
| Signed DPA | Documentary obligations | Technical controls running properly |
| Third-party audit | Control scope during a period | Every system, location, or legal condition |
| Pentest summary | Selected technical security tests | Zero PII leakage in logs/SDKs |
| Encryption architecture | Protection by design | Who holds keys and plaintext access |
| Network payload test | Data on tested wire path | Server-to-server/off-wire backups |
| Retention/deletion report | Job execution or confirmation | All copies handled if scope is vague |
| Incident response drill | Simulated coordination capability | Guaranteed execution in every live incident |
| Authorization/change log | Approval/notice workflow | Data stayed in scope without technical checks |

### 14.1. Evaluate Freshness

Last year's audit report may miss **new SDKs, new subprocessors, new support teams, or new regions**. Trigger reviews on material change, not strictly calendar anniversaries.

### 14.2. Redacted Reports Are Not Automatically Useless

Some vendors share reports solely under NDA. Evaluate **control objectives, scopes, results, exceptions, and compensating controls**, explicitly documenting anything unverifiable. Never mark PASS without evidence.

## 15. Subprocessor Contracts: How “Flow-Down” Works

Where a processor must act on controller instructions, engaging a subprocessor requires flowing down **equivalent data protection obligations appropriate to the delegated activity** as required by law and contract.

Legal and vendor owners typically verify:

1. Purpose, nature, duration, and scope of delegated processing.
2. Personal data categories and subject groups.
3. Processing strictly on valid instructions; bans on secondary use.
4. Confidentiality of authorized personnel.
5. Risk-proportionate technical and organizational measures.
6. Conditions for engaging further sub-subprocessors.
7. Data subject rights assistance.
8. Security, incident notification, and DPIA support where applicable.
9. Information/evidence provision or audit support per law/contract.
10. Data return/deletion at termination, accounting for valid retention duties.
11. Processing locations/transfers and statutory safeguards where applicable.
12. Liability, notices, remediation, and emergency contacts.
13. Change and exit/termination procedures.
14. Resolving conflicts between downstream terms and upstream commitments.

### 15.1. “Same Data Protection Obligations” Does Not Mean Copy-Pasting Contracts Verbatim

Downstream services and infrastructure differ. Obligations must deliver equivalent protective substance adapted to the activity so the processor can meet its commitments to the controller. Application of Article 28(4) requires legal/contractual review rather than matching clause headings.

### 15.2. Reject Clauses Saying “We May Freely Use Any Suppliers”

An overly broad clause lacking authorization/notification mechanisms or data boundaries may violate applicable relationship rules. Connect **authorization models, lists, functions, changes, and objection rights**.

### 15.3. Flow-Down Must Reach Sub-Subprocessors

If a subprocessor hires a deeper subprocessor, downstream contracts must preserve necessary obligations down the chain. The processor should maintain **traceability and subcontracting governance**, rather than stopping accountability at tier one.

## 16. Pre-Engagement Request Template for a New Subprocessor

~~~yaml
# Internal request example; not a certification or approval.
request_id: SUBREQ-2026-041
requested_by: platform_integrations
parent_processor: learning_platform
proposed_subprocessor: provider_example
service: document_text_extraction
business_need: extract_text_for_accessibility_feature
purpose_id: approved_accessibility_support
data:
  categories:
    - learner_uploaded_documents
  possible_sensitive_content: true
  subject_scope: selected_users_only
proposed_fields:
  - necessary_document_content
  - scoped_request_identifier
not_proposed:
  - complete_learner_profile
  - marketing_identifiers
  - unrelated_chat_history
processing:
  destinations: to_be_verified
  remote_access_locations: to_be_verified
  subprocessors_below: to_be_verified
  retention_and_logs: to_be_verified
controller_authorization:
  model: check_current_dpa
  notification_or_specific_approval: required_before_activation
checks:
  necessity: pending
  security: pending
  contract_flow_down: pending
  international_transfer: pending_if_applicable
  rights_support: pending
  incident_contact: pending
implementation:
  strict_payload_contract: planned
  tenant_scope: required
  test_with_synthetic_documents: required
  feature_flag: disabled_until_approved
risk_owner: responsible_data_owner
status: proposed
~~~

### 16.1. Distinguish “Missing Data” from “None”

If support locations are unknown, write `UNKNOWN` or `pending`—never `none`. A blank answer from a vendor does not prove zero sub-subprocessors exist.

### 16.2. Do Not Collect Real Learner Files for Due Diligence

Use **synthetic samples, mock data, and contracts**, avoiding sending real sensitive files to an unvetted vendor merely to test a feature.

## 17. Public Subprocessor Lists vs. Internal Registers

Many vendors maintain a public subprocessor webpage. Organizations often need both a **customer/notice-facing list** and a detailed **internal register**.

### 17.1. Public Lists Should Be Clear

Helpful items include:

- Legal entity name.
- Service/function.
- Processing activity categories.
- Verified processing regions.
- How to subscribe to change notifications.
- Last updated date and objection contact per contract mechanism.

Public lists need not expose secrets, sensitive configs, or unnecessary details, yet must be **truthful and sufficient for applicable transparency/authorization duties**.

### 17.2. What Does the Internal Register Add?

Contract IDs, exact data/access scopes, sub-subprocessors, owners, due diligence outcomes, gaps, incidents, retention, transfers, payload tests, and evidence. Never treat a vendor's marketing page as the sole source of truth for data flows.

### 17.3. Keep Both Versions Synchronized

If the internal register lists a new vendor while the controller-facing list lacks the update, that is a **governance gap**. Keep proposals marked inactive, notify/publish per law and contract, and activate only when eligible.

## 18. Change Notifications: Controllers Must Genuinely Know and Be Able to Object

Subprocessor change management runs in two directions:

- **Processor → controller:** processor notifies intended addition/replacement of subprocessors per law/contract.
- **Subprocessor → processor:** subprocessor notifies changes to its downstream chain, regions, or features affecting commitments.

### 18.1. Notification Contents Sufficient for Assessment

| Info | Rationale |
| --- | --- |
| Added/replaced entity | Identify exact legal entity |
| Function and purpose | Understand new processing activity |
| Data/subject categories | Assess who is affected |
| Locations and transfers | Evaluate geographic conditions |
| Proposed effective date | Allow time to review/object/prepare |
| Related sub-subprocessors | Govern onward chain |
| Safeguards | Evaluate proportionality |
| Contract/DPA updates | Identify obligation shifts |
| Objection channel/method | Make objection rights meaningful |
| Contact/owner | Coordinate review |
| Consequences of objection | Alternative configurations or contract remedies |

### 18.2. “Updated Webpage” May Be Insufficient Notice

Check **which method the contract specifies**, whether the controller is subscribed/notified at the right contact, whether notice precedes the effective date, and whether an objection path works in practice. Never assume a silent webpage update satisfies every contract.

### 18.3. Never Impose Imaginary Deadlines

Absent a specific period in source materials/contracts/law, specify **per agreed terms giving meaningful opportunity to object** rather than inventing a figure and calling it a “GDPR statutory rule.”

## 19. Lifecycle of a Subprocessor Change

~~~mermaid
sequenceDiagram
    participant SP as Subprocessor
    participant P as Processor
    participant C as Controller
    participant T as Technical owner
    SP->>P: Notify intended change / downstream addition
    P->>P: Impact, legal, and security review
    P->>C: Notify / request approval per applicable mechanism
    C->>C: Evaluate and respond / object if needed
    alt Conditions unmet / unresolved objection
        P->>T: Do not activate new flow
        P->>C: Discuss alternative options
    else Eligible under valid mechanism
        P->>T: Update contract, permissions, schema, region, monitoring
        T->>T: Test with synthetic data
        T->>P: Evidence and deployed version
        P->>C: Record status and satisfied conditions
    end
~~~

### 19.1. Do Not Enable First and Ask Approval Later

A new SDK can phone home as soon as the package deploys. If approval/notice is incomplete, the unauthorized flow already started. Enforce **feature flags, egress allowlists, unissued credentials, and release gates**.

### 19.2. Ensure Replacement Does Not Drop Old Obligations

When replacing a cloud, log, or email processor, handle **return/deletion of legacy data, caches, queues, backups, access revocation, and incident contacts**. Removing an integration from code does not purge stored data.

### 19.3. Changing Regions Can Matter as Much as Changing Legal Entities

Even keeping the same subprocessor, shifting data centers, remote access locations, or model-provider policies can alter applicable conditions. Track **contractual change triggers**, not merely company names.

## 20. Controller Objects to a New Subprocessor: How to Handle

A school using a platform may object to routing learner data to a new vendor in an unagreed region or due to risk.

### 20.1. Recommended Workflow

1. Receive and record the objection via the contractual channel.
2. Reconcile **subprocessor, flow, data fields, and planned effective date**.
3. Do not route affected data onward unless mandatory conditions are satisfied.
4. Discuss rationale, risk mitigations, or alternatives.
5. Check whether the subprocessor can be **excluded for that controller** via dedicated regions/services.
6. Evaluate **opt-out configurations or vendor switching** without breaking data or rights.
7. If unresolved, invoke contractual/legal mechanisms for disputes, service scope, and termination.
8. Archive evidence of decisions, affected systems, and data rights.

### 20.2. Never Assume “Silence = Consent” in Every Model

General-authorization response mechanisms must follow **contracts, law, and genuine opportunity to object**. Never treat silence as consent to sneak through material changes, especially involving sensitive data or affected customers.

### 20.3. Do Not Confuse Controller Subprocessor Objections with Individual Rights

A controller's right to object to a subprocessor change under contract/Article 28 **differs from** an individual data subject's statutory right to object to certain processing. Maintain separate workflows even when touching the same data.

## 21. Governing Cross-Border Transfers Across Subprocessor Chains

Processors and subprocessors may span countries, or data may sit in one country while support logs in from another.

### 21.1. Identify All Potential Transfer Surfaces

- Primary storage and backups.
- Remote staff access locations.
- Log/APM, session replay, and error-report processing sites.
- AI model/training/inference regions if any.
- Sub-subprocessors and CDN/DR sites.
- Credential provisioning/support and investigation data destinations.
- Export channels, offices, and support tooling.
- Legal role model and transfer direction for each party.

### 21.2. Assess Legal Mechanisms Accurately

Where GDPR Chapter V applies, check appropriate transfer mechanisms—such as **adequacy decisions or appropriate safeguards** (e.g., standard contractual clauses where applicable) plus contextual assessments/measures. Never assume having a DPA satisfies international transfer rules.

### 21.3. Avoid Labeling Every Network Packet a “Cross-Border Transfer” Mechanically

Whether a flow triggers statutory international transfer mechanisms depends on **parties, roles, and exact legal definitions**, not merely IP addresses or hostnames. Conversely, a local domain name does not guarantee absence of international vendor access/transfers.

### 21.4. Encrypted Data Do Not Waive All Conditions

Verify **who holds keys, plaintext access rights, encryption models, support access, and recovery**. Pseudonymization, encryption, and regional controls are useful safeguards, not substitutes for transfer and purpose assessments.

## 22. Minimal Sharing Controls for Subprocessors

Authorizing a subprocessor for one task does not mean it needs **all data held by the processor**.

### 22.1. Layers of Restriction

| Layer | Example |
| --- | --- |
| Purpose | Transactional emails only; no separate marketing |
| Subjects | Only learners requiring notification |
| Tenant | Only schools/orgs within service scope |
| Fields | Email and template; no grades or health notes |
| Precision | Display study time, not millisecond timestamps |
| Timing | Only on approved triggers |
| Frequency | Do not stream every click per second unnecessarily |
| Recipient | Authorized endpoint/vendor |
| Action | Send, not bulk-read all profiles |
| Retention | Schedule per purpose and contract |
| Downstream | Only sub-subprocessors permitted for the activity |
| Evidence | Field paths/metadata instead of raw profiles |

### 22.2. Email Provider Example

~~~json
{
  "recipient_address": "learner041@example.invalid",
  "template_id": "approved_lesson_reminder",
  "variables": {
    "display_time": "Monday, 09:00"
  }
}
~~~

Do not automatically send **email, full name, grades, support diagnoses, lesson history, or marketing segments** unless each field is strictly necessary and has been assessed for the purpose.

### 22.3. Minimize at the Source

Prefer **vendor-specific server-side projections/DTOs**, strict schemas, egress checks, and never serialize full ORM objects. Avoid pushing excess data to vendors and asking them to filter afterward, as data may already hit logs and backups.

### 22.4. Bound Metadata Too

Even with minimal JSON fields, recipients see IPs, headers, URLs, tokens, user agents, or referrers. Check **fields auto-added by SDKs/vendors**; never equate the request body with all data the recipient processes.

## 23. Subprocessor Identity and Access Governance

A vendor must not hold read access to the entire production database just to debug one ticket.

### 23.1. Recommended Measures

- Dedicated workload identities/API keys per service and purpose.
- Scoped endpoints, actions, tenants, and datasets.
- MFA or appropriate step-up authentication for authorized support staff.
- **Just-in-time** time-bound permissions for sensitive access.
- No shared admin accounts across staff or multiple vendors.
- Revoke access at case or contract completion.
- Audit/logging **free of unneeded raw sensitive data**.
- Remote access controls and environment segmentation.
- Rate limits and anomaly alerts on exports.
- Access reviews when vendor staff change roles.
- Block access to DSAR/retention/legal-hold stores outside assigned tasks.

### 23.2. Zero Trust Is More Than “Having a VPN”

A private tunnel or IP allowlist cannot tell whether a caller is authorized to **read a specific tenant's data for a given purpose**. Enforce application- and dataset-level authorization.

### 23.3. Segregation of Duties for Sensitive Vendor Access

Requesters, scope approvers, and executors may need separation based on risk. Small organizations can use **compensating controls and independent post-access audits** rather than abandoning oversight.

## 24. Logging, Telemetry, and Incidental Data to Subprocessors

An APM/error tracker can receive personal data through **stack traces, URL queries, request bodies, tracing baggage, session replays, or crash reports** without product teams treating it as sharing.

### 24.1. Test Live Data Flows, Not Just SDK Descriptions

Test cases using synthetic accounts:

1. First page load, prior to optional purpose selection where relevant.
2. Submitting forms with synthetic sensitive markers.
3. Triggering validation errors or test crashes.
4. Toggling feature flags and updating SDKs.
5. Logging out and switching accounts.
6. Testing offline/retry/background events.
7. Inspecting both direct-to-vendor and server-to-server requests.
8. Checking which fields arrive in vendor test workspaces.
9. Comparing contracts against vendor-added metadata.
10. Documenting observability blind spots in production and deeper subprocessors.

### 24.2. Never Push Real Data into Unapproved Test Tools

Use `example.invalid` email domains, fake tokens, synthetic profiles, and test endpoints. HAR/capture files may carry live cookies; protect and sanitize them before sharing with reviewers.

### 24.3. Never Enable Default “Redact PII” and Call It Done

Filters miss **free text, inferred labels, sensitive course names, indirect IDs, and nested fields**. Combine source-side allowlists with synthetic payload tests.

## 25. Subprocessors in AI Services and Model Providers

AI introduces extra recipient layers: model APIs, vector databases, logging/monitoring, moderation, retrieval, GPU infrastructure, and support partners. Model providers can hold varying roles depending on contracts and operations.

### 25.1. Core Questions

- Is the model provider a processor/subprocessor for **inference**, or does it pursue proprietary purposes?
- Which data enter prompts and context: queries, chat history, profiles, third-party data?
- Does the provider retain requests/outputs or use them for safety monitoring or training under specific terms?
- Are there cloud/GPU/logging/moderation subprocessors?
- From which locations are data processed or supported?
- Does retrieval block cross-tenant and unauthorized records **before prompt assembly**?
- Are embeddings, features, or individual-linked inferred outputs generated?
- How are retention, deletion, and DSARs supported?
- Can lower-data approaches or internal processing replace external calls?

### 25.2. Sending Full Chat Histories to Recommend One Lesson Is a Red Flag

If a user asks “what lesson is next?”, **completed lessons and learning goals** likely suffice. Never send **full profiles, health notes, or support chats** merely because the model API accepts large context windows.

### 25.3. Training Differs from Inference

Using data to **answer the current request** differs from **improving general models**. Establish purposes, roles, legal bases, contracts, configs, and individual rights separately—never infer from vendor ads.

### 25.4. Retrieval Leaks Occur Before Outputs Are Masked

If a vector index injects another learner's document into a prompt, hiding it in the model's final answer **does not undo transferring those data into the model pipeline**. Enforce authorization and field minimization before retrieval and prompt assembly.

## 26. Coordinating Data Subject Rights Across the Chain

Learners may request access, rectification, erasure, restriction, or other rights under applicable law. While the processor holds primary databases, subprocessors may retain **logs, email delivery records, chat tickets, embeddings, or copies**.

### 26.1. Assistance Obligations in GDPR Relationships

Under GDPR, contracts per **Article 28(3)(e)** require the processor, taking into account the nature of processing, to assist the controller by appropriate technical and organizational measures, insofar as possible, in fulfilling controller obligations to respond to data subject rights requests. Delegating to subprocessors requires building **corresponding downstream assistance**, per Article 28(4) and appropriate contracts.

This **does not mean subprocessors independently decide** whether a requester is entitled to delete all data in every case. Follow **roles, instructions, verification, limits, exceptions, and lawful conditions**.

### 26.2. Sample Coordination Flow

~~~mermaid
sequenceDiagram
    participant DS as Data subject
    participant C as Controller
    participant P as Processor
    participant S as Subprocessor
    DS->>C: Rights request via valid channel
    C->>C: Verify / scope / legal assessment
    C->>P: Scoped instruction within obligations
    P->>P: Locate data across owned systems
    P->>S: Request assistance via approved channel
    S->>S: Execute per instructions / valid exceptions
    S->>P: Outcome + minimal evidence
    P->>C: Aggregate + open/pending items
    C->>DS: Respond per applicable law
~~~

### 26.3. Never Broadcast Raw DSAR Requests to Every Vendor

A ticket carrying identity document scans or private correspondence should not be forwarded wholesale to every subprocessor. Use **case references, subject mappings, actions, scopes, and minimal identifiers** needed for the subprocessor to act.

### 26.4. ID Mapping Challenges

A subprocessor may know learners by `external_contact_id`, the processor by `learner_ref`, and the controller by student ID. Never dump entire identity mapping tables “for convenience.” Maintain **scoped, purpose-bound, access-controlled, TTL-governed lookups**.

### 26.5. Never Mark Completed Merely on Request Dispatch

A DSAR tracker showing “vendor deletion requested” does not mean the subprocessor executed it. Separate **requested, acknowledged, executed, verified, excepted, and failed**, assigning owners to handle failures.

## 27. Deletion, Return, and End of Processing

When processing ends in the chain, data may require **return or deletion** per instructions and contracts, accounting for valid statutory retention obligations.

### 27.1. GDPR Article 28(3)(g) Reference

Under GDPR, controller–processor contracts per Article 28(3)(g) require, at the controller's choice, deleting or returning all personal data after processing services end, and deleting existing copies **unless Union or Member State law requires storage**. Flow corresponding protections down to subprocessors per Article 28(4).

### 27.2. Data-Level Offboarding Checklist

- Identify source and derived data involved.
- Halt APIs/SDKs/queues/webhooks transmitting new data.
- Revoke service accounts, support personnel access, and credentials.
- Complete **return/export** where instructed within scope.
- Handle data in operational storage.
- Handle logs, search indexes, caches, temp files, dead-letter queues.
- Reconcile backup lifecycles and restore conditions.
- Coordinate sub-subprocessors.
- Record statutory retention exceptions and restrict secondary use.
- Obtain deletion/return evidence stating scope and limits.
- Retest post-offboarding/restore where risk warrants.

### 27.3. “Deleted in Primary DB” Is Insufficient

Data may persist in **audit logs, debug dumps, APM, warehouses, backups, email delivery history, and queues**. Clarify what lies in scope, handling methods, and retention duties—never promise “instant permanent erasure everywhere” if unproven.

### 27.4. Never Auto-Delete Data Under a Valid Legal Hold

Records required for statutory duties or disputes must be preserved under **strict access and purpose limits**, never reused arbitrarily.

## 28. Data Protection Incidents at a Subprocessor

An incident at a subprocessor can impact thousands of learners even if the primary processor wasn't breached—for example, an APM tool exposing raw error logs containing emails and form inputs.

### 28.1. Information Flow Must Stay Clear

~~~mermaid
flowchart TD
    A[Subprocessor detects indicator] --> B[Containment and evidence preservation]
    B --> C[Notify processor per contract/law]
    C --> D[Processor assesses scope, coordinates fixes]
    D --> E[Notify controller per law/contract]
    E --> F[Controller assesses impact and duties]
    F --> G[Notify authorities/individuals where required]
    G --> H[Remediate, DSAR, audit, and retest]
~~~

### 28.2. GDPR Article 33(2) Example

Where GDPR applies, **the processor shall notify the controller without undue delay** after becoming aware of a personal data breach, per Article 33(2). Processor–subprocessor notification and assistance duties must be contractually bound so the processor can meet this duty. **Never mechanically apply controller-to-authority statutory clocks** identically to every subprocessor-to-processor notice.

### 28.3. Initial Notification Contents

Do not wait for a complete forensic report where prompt notice applies. Preliminary notices can cover:

- Detection timestamp and containment status.
- Subprocessor/system type and affected activities.
- Potentially affected data categories and subjects.
- Estimated timeframe and scale, distinguishing confirmed from unknown.
- Likelihood of access, disclosure, loss, alteration, or destruction.
- Mitigations already applied.
- Contact person and next scheduled update.
- Assistance requests for tracing, revocation, or fixes.

### 28.4. Never Email Raw Incident Dumps Unencrypted

Incident evidence can be sensitive. Use **protected channels, role-based access, traceability, and copy limits**, supplying facts needed for processor/controller duty evaluations.

### 28.5. An Incident Does Not Automatically Require Public Notification

Notification obligations depend on **incident type, applicable law, risk level, data, impact, and regulations**. Never conclude solely from an alert or a “security incident” ticket.

## 29. Contracts and Cross-Chain Incident Response Capability

A sound incident playbook includes:

1. Primary and backup contacts at every tier.
2. Periodically tested emergency channels.
3. Incident severity levels and escalation criteria.
4. Notice timelines fast enough to support processor/controller duties.
5. Investigation cooperation, evidence preservation, and update commitments.
6. System access rules and investigation data protection.
7. Ability to identify affected tenants, subjects, fields, and recipients.
8. Revocation workflows for permissions, tokens, links, and flow halts.
9. Handling involved sub-subprocessors.
10. Accountability for impact evaluation and statutory notifications.
11. Post-incident reviews and remediation retesting.
12. Ensuring confidentiality clauses never block mandatory legal notifications.

### 29.1. Tabletop Exercise

Scenario: a new chain vendor reports storing **access tokens in logs for 48 hours**. Require teams to show **who receives notice, who revokes tokens, how affected tenants are identified, where copies exist, and who handles customer notifications**.

### 29.2. Never Pick SLAs by Price Alone

Notification/coordination speed must match potential harm and statutory duties. A cheap vendor lacking incident contacts and impact traceability may be unsuitable for high-risk flows.

## 30. Testing Tenant and Customer Isolation

One subprocessor may serve multiple controllers and schools. **Shared infrastructure** is not inherently unlawful, yet requires strong data/permission isolation.

### 30.1. Risk Surfaces

- APIs allowing reading other tenants' data by ID.
- Shared sessions/cookies across customers.
- Queries or BI dashboards missing tenant filters.
- Misconfigured object storage keys or bucket ACLs.
- Support agents viewing all accounts without a case.
- Data warehouses/ETLs mixing school IDs.
- AI vector indexes failing to filter tenant metadata.
- Backups/exports restored into wrong workspaces.
- Webhooks firing Customer A's events to Customer B's endpoint.

### 30.2. Synthetic Testing

Create synthetic **Tenant A** and **Tenant B** profiles; require subprocessors or integrations to prove A cannot read, edit, or export B's data across **APIs, portals, search, file links, queues, analytics, and support tools** within scope.

### 30.3. Encryption at Rest Is Insufficient

If the vendor app can decrypt and retrieve across all tenants, encryption does not replace authorization. Check **keys, permissions, policy enforcement, and bypass testing**.

## 31. Controlling SDKs and Subprocessors Outside Primary APIs

Apps often embed analytics, chat widgets, video players, captchas, error trackers, or AI widgets directly client-side. These parties may receive data invisible to backend logs.

### 31.1. Questions When Integrating a New SDK

- Does it transmit personal data directly from browsers/mobile?
- Does the script/SDK auto-capture events or form fields?
- Does it send IPs, cookies, device IDs, or referrers beyond custom payloads?
- Does it initialize before mandatory user choices where applicable?
- Which subprocessors and sub-subprocessors does it connect to?
- Can it pull remote config updates or shift destinations?
- Does it log payloads into SDK error monitors?
- Can it be enabled strictly for eligible features/conditions?
- How do you test with synthetic accounts and vendor sandboxes?
- Who tracks SDK updates and subprocessor list changes?

### 31.2. Check Server-to-Server Too

Conversely, seeing zero browser requests to a vendor **does not prove the backend avoids calling a subprocessor** via queues or server APIs. Test data flows across all tiers.

### 31.3. Classify Every Unknown Destination

An unfamiliar domain is not automatically a violation, nor should it be marked “harmless” merely because it looks like a CDN or monitor. Verify **recipient, data types, roles, purposes, and authorization**.

## 32. Remote Support Access and Subprocessor Staff

In many services, support or incident staff receive data access when tickets open.

### 32.1. Appropriate Controls

| Aspect | Recommendation |
| --- | --- |
| Request | Ticket/case with explicit justification |
| Authentication | Identity, MFA/step-up calibrated to risk |
| Scope | Required dataset, tenant, system, and actions |
| Duration | JIT and auto-revocation |
| Confidentiality | Need-to-know and personnel obligations |
| Audit | Actor, timestamp, action, rule/case |
| Monitoring | Alerts on out-of-scope exports/usage |
| Review | Post-access audit for high risks |
| Locations | Remote access locations evaluated |
| Completion | Revoke access and purge support copies |

### 32.2. Avoid Sending Production Dumps in Tickets

Support can usually troubleshoot with **request IDs, error codes, test fixtures, and statistics**. Never ship full learner exports as a default diagnostic step.

### 32.3. Staff Confidentiality Agreements Still Need Technical Authorization

NDAs and HR policies are only an organizational layer—they do not replace **scoping, technical permissions, monitoring, and revocation**.

## 33. Monitoring Vendor Changes in Evidence and Configurations

An approved subprocessor may alter:

- Cloud infrastructure or backup regions.
- Sub-subprocessors.
- Log retention or request storage policies.
- AI training/usage configurations.
- Default SDK auto-tracking.
- Support workflows and remote access locations.
- Encryption/key custody.
- Authentication/API scopes.
- Contract terms or retention.
- DSAR/deletion API capabilities.
- Certifications or audit scope.
- Data-impacting incident posture.

### 33.1. Change Triggers Matter More Than Fixed Calendars

Schedule periodic reviews by risk, yet **material changes** must trigger immediate review. A vendor shifting processing regions today cannot wait until next year's scheduled check.

### 33.2. Sources to Detect Changes

- Formal contractual vendor notifications.
- Subprocessor lists and version histories.
- Change feeds, release notes, and SDK dependency diffs.
- Network/egress monitoring within authorized bounds.
- Cloud config and IAM drift checks.
- Updated terms and assurance reports.
- Incident notifications.
- Controller/customer feedback on features and rights.

### 33.3. Vendor Claims Are Unverified Until Checked

If a vendor states “we collect no new data,” verify **payloads, destinations, builds, configurations, and data scopes**. Record what was directly observed versus what rests on assertions.

## 34. Change Controls in CI/CD and Procurement

New subprocessor risks arise in both **procurement** and **source code**. A developer adding an SDK via a package manager can open a new flow before Procurement knows.

~~~mermaid
flowchart TD
    A[Integration / dependency / contract proposal] --> B[Vendor classification & data flow]
    B --> C{Processes personal data?}
    C -->|No in evaluated scope| D[Record conclusion and review trigger]
    C -->|Yes| E[Processor/subprocessor role assessment]
    E --> F[Security/privacy/legal due diligence]
    F --> G[Authorization + contract + transfers]
    G --> H[Approved field/purpose/recipient contract]
    H --> I[CI tests + SDK egress checks]
    I --> J{Mandatory conditions met?}
    J -->|No| K[Block / remediation]
    J -->|Yes| L[Deploy + runtime monitoring]
    L --> M[Changes, incidents, rights, exit]
~~~

### 34.1. PRs That Should Auto-Trigger Review

- New packages with network egress or SDK tracking.
- Adding hostnames/vendor destinations.
- Adding events containing personal data.
- Updating model providers.
- Changing storage/backup locations.
- Modifying vendor service account IAM roles.
- Enabling session replay.
- Adding automated exports/reports to external systems.
- Changing fields in subprocessor payloads.
- Altering retention or queue replay logic.
- Changing legal entity/tenant routing.

### 34.2. Gates Must Not Self-Certify Legality

CI can check **vendor IDs, contract/authorization states, field allowlists, deployment versions, and tests**. It cannot adjudicate legal conditions or DPIAs; require owned specialist review outcomes.

### 34.3. Distinguish Technical Libraries from Data-Processing Services

Not every open-source library is a subprocessor. A purely local library making zero external calls creates no new recipient, though code still needs security/privacy review. An SDK transmitting externally may constitute a new processing activity.

## 35. Pseudocode for a Subprocessor Activation Gate

~~~javascript
// Illustrative governance logic; not a production enforcement service.
async function authorizeSubprocessorUse(request, deployment) {
  const record = await inventory.findByServiceAndRecipient(
    request.serviceId,
    request.recipientId
  );

  if (!record || record.status !== "approved_active") {
    return { allow: false, reason: "SUBPROCESSOR_NOT_APPROVED" };
  }

  if (!record.authorization.isValidFor(request.controllerScope)) {
    return { allow: false, reason: "CONTROLLER_AUTHORIZATION_MISSING" };
  }

  if (!record.contract.isEffectiveFor(request.purposeId)) {
    return { allow: false, reason: "CONTRACT_SCOPE_MISMATCH" };
  }

  if (!subsetOf(request.fieldPaths, record.allowedFieldPaths)) {
    return { allow: false, reason: "DATA_CONTRACT_VIOLATION" };
  }

  if (!subsetOf(request.tenants, record.allowedTenantScopes)) {
    return { allow: false, reason: "TENANT_SCOPE_VIOLATION" };
  }

  if (!record.locations.allCurrentLocationsReviewed) {
    return { allow: false, reason: "LOCATION_REVIEW_REQUIRED" };
  }

  if (deployment.contractVersion !== record.contractVersion) {
    return { allow: false, reason: "STALE_CONTRACT_VERSION" };
  }

  return {
    allow: true,
    recipient: record.approvedEndpoint,
    payloadContract: record.payloadContractId
  };
}
~~~

### 35.1. Technical Gates Protect Only Modeled Flows

If an inventory misses a direct-to-vendor SDK, server gates never see it. Combine **asset discovery, egress controls, SDK inventories, and runtime checks**.

### 35.2. Never Trust Caller-Supplied Governance Claims

Principals, purposes, tenants, and contract versions must come from **verified workflows or identities**, never self-asserted query parameters claiming APPROVED.

### 35.3. Governed Emergency Containment

During incidents needing immediate blocks, systems may hold **containment controls** bypassing standard onboarding delays. Never confuse blocking authority with permission to **open new sharing flows**; bound, log, and post-audit any emergency exception.

## 36. Testing Subprocessor Changes in the Pipeline

A test matrix must cover both **integration paths and governance workflows**.

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| SUB-01 | Vendor absent from register | Personal data flow blocked |
| SUB-02 | Vendor recorded with `proposed` status | No real data transmitted |
| SUB-03 | DPA not yet effective | Blocked or flagged per rule |
| SUB-04 | General authorization missing intended change notice per mechanism | Not assumed satisfied |
| SUB-05 | Unresolved controller objection | Affected flow never auto-activated |
| SUB-06 | Specific approval for A deployed as B | B denied A's approval |
| SUB-07 | Right recipient, wrong purpose | DENY |
| SUB-08 | Payload contains out-of-allowlist `health_note` | Blocked before sending |
| SUB-09 | Nested debug field holds email | Never forwarded to vendor |
| SUB-10 | Server SDK calls unfamiliar endpoint | Egress drift detected |
| SUB-11 | Mobile SDK sends directly | Preference states and live flows checked |
| SUB-12 | Vendor shifts processing region | Triggers review/transfer assessment |
| SUB-13 | Vendor changes sub-subprocessor | Notification/assessment chain updated |
| SUB-14 | Vendor support accesses other tenant | Denied and audited |
| SUB-15 | Support JIT expires | Access revoked |
| SUB-16 | Controller requests deletion in valid scope | Executed with evidence |
| SUB-17 | One vendor deletion job fails | Case never falsely closed |
| SUB-18 | Backup restore after deletion request | Does not reactivate restricted data |
| SUB-19 | Incident at subprocessor | Escalated via right channel and applicable timeframe |
| SUB-20 | Contract termination | Egress stopped, credentials revoked, exit executed |
| SUB-21 | Vendor alters log retention | Triggers policy/contract review |
| SUB-22 | AI provider enables training reuse | Not assumed permitted |
| SUB-23 | Subprocessor targets wrong customer endpoint | Tenant isolation holds |
| SUB-24 | Queue fires event after purpose/choice change | Handled per current conditions |
| SUB-25 | Controller requests current list | Accurate scope/version supplied |
| SUB-26 | 5xx error logs raw personal data to tracker | Detected and fixed at source |
| SUB-27 | Batch request exceeds approved scope | Both field and row scope blocked |
| SUB-28 | Policy engine times out | High-risk flows fail closed |
| SUB-29 | Old vendor token works post-offboard | Revocation test FAILS if usable |
| SUB-30 | Contract version updates while old release runs | Version mismatch monitored/blocked |

### 36.1. Never Run Every Test on Real Data

Create **synthetic Tenant A/B, accounts, logs, and sensitive-text fixtures**. Probing cross-tenant isolation with real third-party profiles on unauthorized systems is unacceptable QA practice.

### 36.2. Test Scope Invisible to Browsers

Browser dev tools miss server-to-server calls, and unit tests miss vendor logs/backups. Document **observation points** and what can only be verified via vendor reports/audits.

## 37. Evidence of Authorization, Contracts, and Execution

An adequate evidence pack proves:

- Exact subprocessors used, legal entity, and service version.
- Covered activities and data scopes.
- Specific or general controller authorization per applicable conditions.
- How change notifications and opportunity to object operated.
- DPAs/flow-down and transfer assessments where needed.
- Controls and actual enforcement points.
- Field/data, recipient, and tenant test evidence.
- Outcomes for rights, incidents, and retention.
- Deployed releases/configs using the vendor.
- Gaps/exceptions and accountable owners.
- Offboarding or replacement status.

### 37.1. Sample Evidence Index

~~~yaml
evidence_pack: SUBPROC-EMAIL-01-REVIEW-2026
scope:
  controller_set: contract_defined_scope
  service: transactional_notification
  environment: production_configuration_under_review
review:
  controller_authorization_ref: protected_reference
  subprocessor_contract_ref: protected_reference
  transfer_assessment_ref: protected_reference_if_needed
technical:
  payload_contract_version: email-v3
  network_test_ref: sanitized_test_report
  tenant_isolation_test_ref: synthetic_test_report
  credential_scope_ref: configuration_reference
  log_redaction_test_ref: evidence_reference
operations:
  rights_test_ref: synthetic_dsar_drill
  incident_contact_test_ref: drill_reference
  deletion_exit_plan_ref: reviewed_plan
limitations:
  - downstream_backup_scope_requires_vendor_assurance
owners:
  primary: vendor_governance_owner
  technical: integration_owner
status: review_completed_only_if_required_gates_pass
~~~

Do not treat placeholder `protected_reference` strings as real evidence. Production uses verified IDs and results behind access controls.

### 37.2. Never Copy Sensitive Contracts/Evidence Arbitrarily

DPAs, audit reports, and pentests carry confidentiality or NDAs. Use permissioned repositories, metadata, and reference links—avoid dumping raw files into open tickets or chats.

## 38. Audit Rights, Information, and Continuous Assurance

Under GDPR, Article 28(3)(h) requires making available **all information necessary to demonstrate compliance with Article 28 obligations and allowing for and contributing to audits, including inspections**, within controller–processor relationships. Article 28(4) requires flowing down corresponding protective obligations in subprocessing activities.

### 38.1. Audits Do Not Always Require Walking Into Every Data Center

Assessments can leverage **third-party audits, attestations, technical docs, tests, exception reports, and contractual inspection rights** matched to risk and obligations. Never use “data center tours unavailable” as an excuse to drop all verification.

### 38.2. Certifications Do Not Transfer Legal Accountability

An infosec certificate can be useful evidence for a scope of controls, yet **does not replace subprocessor authorization, legal bases, necessity, DSAR support, or notice duties**.

### 38.3. Document Audit Scope Limits

An audit report covering core cloud infrastructure yet excluding a **new AI inference service** cannot prove the AI service was vetted.

## 39. RACI Across Controller, Processor, Subprocessor, and Internal Teams

The table below is an **illustrative governance model**, not a substitute for statutory/contractual liability allocation.

| Activity | Controller | Processor/vendor owner | Privacy/legal | Security/engineering | Subprocessor |
| --- | --- | --- | --- | --- | --- |
| Define on-behalf purpose/scope | **A/R** per role | C | C | C | I/C |
| Propose subprocessor | I/C per mechanism | **A/R** | C | C | C |
| Assess role and duties | A for controller decisions | R | **R/C** | C | C |
| Art. 28 authorization/notice where applicable | **A/R** on approval/response | **R** runs workflow | C | I | I/C |
| Flow-down contracts | I/C | **A/R** | **R/C** | C | **R** signs/executes in scope |
| Test fields/recipients/tenants | I/C | A | C | **R** | R/C per layer |
| Check international transfers | A in controller scope | R | **R/C** | C | C |
| Deploy/disable integration | I | A | C | **R** | C |
| Monitoring and incidents | C/A for controller duties | **R** coordinates | C | **R** fixes | **R** per own duties |
| DSAR/deletion assistance | **A** per law | **R** coordinates | C | R | **R** on instructions |
| Offboarding/return/delete | A on choice where applicable | **R** | C | R | **R** executes |
| Independent checks | A/governance owner | C | C | C | C/ supplies evidence |

**A = Accountable, R = Responsible, C = Consulted, I = Informed.** Multiple legal entities may share legal accountability in context; within a **concrete internal workflow**, assign one clear final decision authority.

### 39.1. Vendor Owners Do Not Just Pay Invoices

Vendor managers must oversee **contracts, changes, contacts, assessments, rights, incidents, and exit**. Engineering owners know exact egress points; Privacy/Legal check duties; controllers stay informed and decide per authorization models.

### 39.2. DPOs Do Not Automatically Sign Every Contract

Where a statutory DPO exists, respect oversight/advisory independence and avoid conflicts of interest. Never offload all purpose or procurement decisions onto the DPO.

## 40. Setting Incident, DSAR, and Deletion SLAs

Avoid copying one fixed set of numbers across all vendors without reviewing duties and risk.

### 40.1. Work Backward from Upstream Obligations

1. Identify the controller's statutory/contractual deadline in context.
2. Estimate time the controller needs to verify, assess, respond, and fix.
3. Determine coordination time the processor needs across subprocessors.
4. Set **subprocessor info/action SLAs** early enough in contracts/workflows.
5. Maintain escalation paths when initial facts are incomplete.
6. Test via realistic scenarios/drills.
7. Track delays and fix root causes.

### 40.2. Never Confuse Distinct Clocks

- Incident notice: subprocessor → processor.
- Incident notice: processor → controller.
- Assessment and notification: controller → authority/individuals where law requires.
- Rights request deadlines.
- Offboarding return/deletion deadlines.
- Subprocessor change timing under authorization models.

Timelines differ; **never turn one relationship's statutory deadline into a universal SLA for every tier**.

### 40.3. Test Weekend and Holiday Scenarios

Emergency contacts, JIT access, signing authorities, ticketing systems, and multi-timezone support must stay operational—never a dead mailbox nobody monitors.

## 41. Multi-Vendor Controllers and Multi-Customer Processors

A SaaS platform serves many schools/enterprises. A new subprocessor may suit one customer yet face objection or regional restrictions from another.

### 41.1. Per-Controller Configuration

You may need:

- Customer-specific processor/subprocessor restrictions.
- Contract-bound data region or destination segregation.
- Segregated vendor accounts/workspaces.
- Enabling features only where the customer holds valid authorizations/conditions.
- Consent/purpose gates for selected activities.
- Ability to route to an alternative provider.
- Blocking cross-customer data flows.
- Reporting recipient lists **scoped strictly to that controller**.

### 41.2. Never Use One Global Flag Saying All Customers Agreed

A `subprocessor_approved=true` flag fails if only some customers approved. Bind **authorization model, tenant/controller scope, contract version, and effective date**.

### 41.3. Feature Availability Differs from Legal Permission

Having an AI summarization toggle in a build does not make it lawful for every tenant. **Feature flags must depend on decisions/conditions** and stay off when unmet.

## 42. Exit Strategy and Vendor Portability

A sound plan designs for **termination** right at onboarding.

### 42.1. Before Choosing a Vendor

- In what formats can data be exported/returned?
- What post-exit deletion options exist?
- How does the vendor handle logs, backups, and sub-subprocessors?
- Can credentials and remote access be revoked?
- What contractual lock-in or notice periods apply?
- Can core service continuity hold during migration?
- Can optional data stop without breaking core functions?
- Are replacement vendors or in-house options viable?
- How must derived datasets be handled?
- Who owns post-migration testing?

### 42.2. Layered Offboarding

~~~mermaid
flowchart TD
    A[Decision to terminate/switch vendor] --> B[Freeze new data flows]
    B --> C[Inventory datasets and replicas]
    C --> D[Return/export per instruction]
    D --> E[Delete/restrict per duties]
    E --> F[Revoke identity/keys/links]
    F --> G[Verify logs, queues, backup handling]
    G --> H[Sub-subprocessor confirmations]
    H --> I[Update inventory, notices, contracts]
    I --> J[Evidence and closure]
~~~

### 42.3. Generic Deletion Certificates May Be Insufficient

Ask **which data, which systems, which periods, which copies, which retention exceptions, which method, and what remediation deadlines**. Saying “we comply with industry standards” gives zero case-specific proof.

### 42.4. Avoid Transferring Excess Data When Switching Vendors

When migrating, never copy all logs or stale historical records if the new vendor needs only active operational data. **Migration is itself a sharing activity** requiring field/subject/purpose bounds.

## 43. Individual Consequences: Risk Analysis Framework

Do not stop subprocessor assessments at “vendor risk score 7/10.” Write concrete harm scenarios:

| Scenario | Potential Impact |
| --- | --- |
| Email vendor receives grades and health notes | Privacy exposure, stigma, loss of trust |
| Support vendor can search learners across all schools | Out-of-duty viewing, cross-customer leaks |
| AI provider keeps full chat histories | Inferred profiling, secondary use, obstructed rights |
| Log vendor stores tokens and sensitive URLs | Session hijacking, private info exposure |
| Backups linger past expectations | Prolonged exposure and deletion debt |
| Vendor moves data to unassessed region | Changed legal regime, access, and protections |
| New sub-subprocessor holds admin rights | Added access path hard to oversee |
| Vendor delays incident reporting | Delayed containment and notifications |
| Vendor fails tenant isolation | Cross-school/learner profile leaks |
| Inference model misuses children's data | Profiling and out-of-purpose risk |
| Email delivery logs expose sensitive course topics | Inference of interests or health/life situations |
| Unrevoked service credentials post-offboard | Continued unauthorized access |

### 43.1. Risk Statement Pattern

~~~text
In [activity and subprocessor],
[if event/missing control occurs],
[data/subject group] may be [processed/disclosed/rights-restricted],
leading to [specific consequence],
due to [data path/technical mechanism/condition].
~~~

### 43.2. Weigh Detectability and Remediability

Data broadcast to multiple parties hard to recall can carry higher consequence than a bad request blocked at a gateway. Evaluate **data paths, copies, detectability, assistance rights, scale, and sensitivity**.

## 44. PIA/DPIA and New Subprocessors

Where an activity poses high risk under applicable law, a **DPIA** may be required; internal PIAs offer broader screening before changes.

### 44.1. Screening Triggers

- Children's or vulnerable individuals' data.
- Health or sensitive data categories.
- Large scale or continuous behavioral tracking.
- Profiling/AI with potentially significant effects.
- Combining multiple sources with persistent cross-service IDs.
- Potential secondary use by partners.
- International transfers or major location shifts.
- Multi-tier subprocessors lacking traceability.
- Inability to execute rights, restriction, or deletion.
- Broad partner access to raw data.
- Repeat incidents or weak control evidence.

### 44.2. Analyzing Lower-Data Options

Compare:

1. Avoid subprocessors; process inside existing systems.
2. Use subprocessors yet send only **minimal results or fields**.
3. Apply effective pseudonymization/aggregation aligned with purpose.
4. Select a vendor with stricter permissions, regions, and retention.
5. Split processing between internal and external services to limit exposure.
6. Decline launching the feature if necessity and conditions fail.

### 44.3. Due Diligence Does Not Replace a DPIA

A vendor with strong security reports may still power **behavioral tracking or sensitive inference** harming individuals. A PIA/DPIA evaluates processing activity and harm, not just vendor security posture.

## 45. Metrics for Monitoring a Subprocessor Program

| Metric | What It Detects | Caveat |
| --- | --- | --- |
| % active subprocessors with record and owner | Coverage | Reconcile against live egress |
| % flows with clear authorization state | Approval hygiene | Does not equal lawfulness |
| Count of intended changes notified properly | Controller transparency | Verify receipt and conditions |
| Unresolved objections count | Risk of premature activation | Track per customer scope |
| % flow-down DPAs checked | Chain binding | Paperwork must match enforcement |
| Observed unapproved destinations | Shadow vendors | Avoid logging excess raw payloads |
| Blocked out-of-contract fields | Data minimization | Check for pre-block leakage |
| Vendor DSAR SLA compliance | Rights support | Closed tickets alone are insufficient |
| Failed/overdue deletion requests | Lifecycle gaps | Inspect copies and derived data |
| Incident detection → notification latency | Coordination capability | Weigh obligations and impact |
| Over-privileged/expired service accounts | IAM risk | Test actual revocation |
| Freshness of location/sub-subprocessor reviews | Transfer chain health | One vendor may have multiple flows |
| Expired exceptions count | Governance debt | Triage by risk |
| % exits with return/deletion proof | Offboarding health | Evidence must specify scope |
| Incidents with real individual impact | Outcomes | Never hide reports to look good |

### 45.1. Never Mask Legal Failures with Compliance Averages

If 99% of integrations have contracts while the remaining 1% sends unauthorized sensitive data, the overall score does not prove compliance. Report **mandatory controls, impact levels, and remediation status**.

### 45.2. Minimize Monitoring Data Too

Do not dump every vendor request body into a new audit data lake just to hunt bad fields. Use **field names, schema check outcomes, purposes, recipient IDs, event counts, versions, and synthetic test markers**.

## 46. End-to-End Scenario: LearnNet Replaces Its Email Subprocessor

### 46.1. Context

**North Campus** school uses **LearnNet** to manage learning progress. Assume the evaluated relationship: North Campus determines certain learner-processing purposes; LearnNet processes on its behalf for those purposes. LearnNet engages **MailPilot** for transactional emails. MailPilot relies on **QueueCloud** to transport and queue messages.

LearnNet plans to replace MailPilot with **SendNova** for lower cost. SendNova uses **ErrorProbe** for error monitoring and operates support in another region. Data may include email, course title, schedule, and account ID; in accessibility-support emails, course titles can be sensitive.

### 46.2. Initial Gaps

| Finding | Current State | Risk |
| --- | --- | --- |
| LN-01 | Vendor owner weighed only price and delivery SLA | Missing necessity/privacy review |
| LN-02 | Contract uses general authorization yet lacks change-notice workflow | Controller loses objection opportunity per applicable terms |
| LN-03 | SendNova uses ErrorProbe unlisted anywhere | Opaque processing chain |
| LN-04 | Email SDK transmits full `learner_profile` | Exposes unneeded grades, health notes, IDs |
| LN-05 | Support uses non-expiring admin accounts | Broad, ungoverned access |
| LN-06 | SendNova support regions unknown | Cannot evaluate transfers/remote access |
| LN-07 | QueueCloud retries/logs exceed contract TTL | Retention mismatch |
| LN-08 | New vendor lacks DSAR/deletion process | Cannot guarantee rights assistance |
| LN-09 | Old contract omits sub-subprocessors | Flow-down gap |
| LN-10 | Code switches to SendNova on PR merge | Missing release authorization gate |

### 46.3. Step 1: Identify Roles and Activities

- North Campus–LearnNet: assess controller/processor **per specific purpose**, avoiding blanket generalizations.
- LearnNet–SendNova: SendNova may act as LearnNet's subprocessor for mail delivery.
- SendNova–ErrorProbe: ErrorProbe may be a deeper subprocessor if receiving scoped personal data.
- SendNova–QueueCloud: verify exact services used and data received.
- If SendNova conducts proprietary activities on any data: run a **separate role/purpose assessment**, never folding them into subprocessor scope.

### 46.4. Step 2: Minimal Data Contract

~~~json
{
  "recipient_email": "synthetic_learner@example.invalid",
  "template_id": "course_reminder_v2",
  "variables": {
    "time_label": "09:00 Monday"
  }
}
~~~

Never inject `health_note`, `grade`, `complete_learning_history`, `global_device_id`, or `raw_support_ticket`. For sensitive topics, consider generic templates linking into the app instead of exposing topic names in external email payloads.

### 46.5. Step 3: Authorization and Notification

Prior to activation, LearnNet must inspect **contractual/statutory approval models**, notifying North Campus of the intended change if general authorization requires it, giving the controller opportunity to object. Simultaneously verify **DPA/flow-down**, processing regions, staff permissions, and retention schedules—never treating “PR merge day” as authorization day.

### 46.6. Step 4: Technical Testing

- Egress allows only the approved SendNova endpoint.
- Payloads carry strictly contract fields.
- ErrorProbe does not store out-of-scope emails or raw requests.
- Queue retries prevent duplicates and halt if purpose eligibility lapses.
- Support accounts cannot read other tenants.
- Vendor tokens stay out of logs.
- Vendor test workspace uses synthetic data.
- Test evidence binds build, config, and contract versions.

### 46.7. Step 5: Cutover and Exit

- Halt new MailPilot flows after clean cutover.
- Inspect queued items in QueueCloud and legacy copies.
- Revoke legacy credentials, accounts, and automations.
- Return/delete per duties with scoped evidence.
- Update registers, controller notices, and data flows.
- Monitor SendNova under permitted production conditions.

### 46.8. Go/No-Go Decision Question

**Do not go live** if required authorizations are missing, roles/recipients are unclear, mandatory DPA/flow-down terms fail, sensitive fields over-transmit, or ErrorProbe flows remain uncontrollable. An email reaching an inbox **is not a complete privacy test**.

## 47. Sub-Case: Cloud Provider Changes Backup Infrastructure

A processor operates in an assessed region. Its cloud provider announces migrating backups to a subsidiary service in another region under the same brand.

### 47.1. Checks Required

- Is the new backup host the same legal entity or a distinct subprocessor?
- Which data/tenants move?
- Does remote support access change?
- Are legal transfer implications triggered?
- Who holds encryption keys?
- How do retention/restore and DSARs change?
- Are controller authorization/notification workflows triggered?
- Can regions be pinned or that backup tier avoided?

### 47.2. Never Judge Solely by Logo and Brand

One brand can encompass multiple legal entities executing operations. Conversely, minor technical changes within the exact same service do not always constitute **adding a different processor**; evaluate actual conditions and contracts.

## 48. Sub-Case: APM Tool Collects Sensitive Data Despite “No PII Sent”

A monitoring vendor is hired solely for **latency and error codes**. Yet an engineer logs raw request bodies on exceptions; some requests hold health support notes.

### 48.1. Issues

- Actual transmitted data diverge from contract specs.
- Subprocessor may receive out-of-purpose sensitive info.
- APM records hold separate retention and support access.
- Data may have forwarded to hosting sub-subprocessors.
- Incident/remediation review and inventory updates may be required.

### 48.2. Proper Remediation

1. Block or strip logging at the source.
2. Keep minimal evidence in secure channels.
3. Determine timeframe, data categories, recipients, and copies.
4. Notify/coordinate per relationships and duties.
5. Handle transmitted data per contract and law.
6. Test with synthetic payloads on error/crash paths.
7. Establish a log contract for permitted fields.
8. Re-review necessity and security/privacy of the tool.

### 48.3. Never Rely Solely on Vendor Regex Filters

Sensitive info can hide in **free text, course titles, hidden fields, or indirect identifiers** missed by standard PII regexes.

## 49. Sub-Case: AI Subprocessor Uses Data for Training

A platform sends queries for model inference. Following a configuration/terms change, the service announces certain data may be used for **model improvement**.

### 49.1. Analysis

- Is this a new processing activity with a different purpose?
- Who decides the new purpose and controller/processor roles?
- What did the original data contract permit?
- Do prompts contain personal/sensitive/third-party data?
- How do legal bases, notices, and consent/choice apply?
- Can data usage be opted out, or can another endpoint/provider be used?
- Did subprocessors/locations/retention change?
- Were data already sent before discovery?
- How are individual rights handled for stored and derived data?

### 49.2. Safer Decision

Never leave training enabled merely because the vendor says “quality improvement” or flipped a default. **Suspend affected flows if required conditions are unmet**, evaluate minimization options, and re-assess before re-enabling.

## 50. Lifecycle Subprocessor Management Checklist

### A. Before Sharing Data

- [ ] Controller/processor/subprocessor roles determined per activity.
- [ ] Data sources, purposes, subject groups, and allowed fields documented.
- [ ] Options avoiding subprocessors or personal data evaluated.
- [ ] Downstream entities and functions listed in needed scope.
- [ ] Storage, backups, support, and deeper subprocessors evaluated.
- [ ] Legal bases/conditions and individual rights checked under applicable law.
- [ ] Risk-calibrated security/privacy due diligence completed.
- [ ] Prior authorization/approval and change notification model satisfied.
- [ ] Appropriate DPA/flow-down contracts in place.
- [ ] Transfer assessments/safeguards completed where needed.
- [ ] Accountable owners and authorized approvals recorded.
- [ ] DSAR, incident, retention, and exit plans established.

### B. During Implementation

- [ ] Field allowlists enforced per purpose and recipient.
- [ ] Subject/tenant/action scope enforced.
- [ ] API keys, service accounts, and JIT access bounded.
- [ ] Egress restricted solely to approved destinations.
- [ ] Frontend SDKs and server-to-server calls both tested.
- [ ] Raw logs, tokens, and sensitive free text never forwarded out of contract.
- [ ] Condition/choice gates enforced where required.
- [ ] Vendor test workspaces exercised using synthetic data.
- [ ] Releases bound to contract/authorization versions.
- [ ] Minimal audits, privacy-safe monitoring, and kill switches active.

### C. In Active Operation

- [ ] Subprocessor register kept current with owners.
- [ ] Triggers set for vendor, location, SDK, purpose, and retention changes.
- [ ] Change notices and objections tracked per contract.
- [ ] Security/privacy assurances kept valid and relevant.
- [ ] Permissions, tenants, fields, and vendor logs inspected where appropriate.
- [ ] DSAR workflows enforced within scope, deadlines, and evidence.
- [ ] Incident contacts, drills, and impact-tracing capability maintained.
- [ ] Retention, backup, and restore controls active.
- [ ] Exceptions governed and gaps tracked to closure.
- [ ] Notices, data maps, and PIA/DPIA updated when needed.

### D. On Replacement / Termination

- [ ] Exit decision and data scope defined.
- [ ] New data flows to old service halted on time.
- [ ] Credentials, support/JIT access, and tokens revoked.
- [ ] Queued jobs, integrations, and file exports resolved.
- [ ] Return/deletion executed per valid instructions and contracts.
- [ ] Evidence gathered across operational stores, logs, and backup scope.
- [ ] Sub-subprocessors and retention exceptions addressed.
- [ ] Inventories, controller notices, and contracts updated.
- [ ] Verified zero old egress paths or permissions remain live.
- [ ] Owner signs off on closure and any residual items.

## 51. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Only direct vendors need review.” | Subprocessors and sub-subprocessors can also process data. |
| “Cloud vendors can't read plaintext, so no processing occurs.” | Roles and activities follow law; encrypted storage/transit can still be processing. |
| “Every third party is a subprocessor.” | May be an independent controller or a supplier outside the data flow. |
| “If the contract calls them subprocessor, they are one.” | Roles rest on operational reality. |
| “Controller signed a DPA, so processor can hire anyone.” | Under GDPR, authorization and Article 28(2) mechanisms apply. |
| “General authorization means skipping change notices.” | Article 28(2) requires informing of intended additions/replacements for objection opportunity. |
| “GDPR always mandates exactly 30 days' notice.” | No fixed day count sits in Article 28(2); inspect contracts and applicable law. |
| “Contracted subprocessors can use data for new purposes.” | Purposes and processing conditions still require evaluation. |
| “Processor bears no responsibility if a subprocessor errs.” | Under Article 28(4), the initial processor remains liable to the controller for subprocessor duties. |
| “Signed DPA means skip payload tests.” | DPAs do not automatically block sensitive fields from SDKs/APIs/logs. |
| “SOC 2 / ISO 27001 guarantees GDPR compliance.” | Audits/certificates are scoped and do not replace all privacy duties. |
| “It's just logs, so not personal data.” | IPs, URLs, tokens, IDs, and form data can relate to individuals. |
| “Just check the vendor's public list webpage.” | Verify data flows, scope, authorization, and live streams. |
| “Same brand means no recipient change.” | Legal entities, regions, remote access, or downstream vendors may change. |
| “Encryption solves international transfers.” | Still assess transfer conditions, roles, and required measures. |
| “Only client SDKs pose leakage risk.” | Server-to-server, queues, ETL, and support can also leak data. |
| “No browser requests means no subprocessor.” | Backends, workers, or service accounts may call external endpoints. |
| “Controller objection is just a contract detail; deploy first.” | Satisfy authorization/notice/objection rules before new processing. |
| “One `approved=true` flag covers all customers.” | Scope and contracts vary per controller. |
| “Vendor deleted main DB, so everything is gone.” | Check logs, backups, queues, sub-subprocessors, and exceptions. |
| “Closed DSAR ticket proves vendor finished.” | Require outcomes and scoped evidence. |
| “Subprocessor incidents are solely the vendor's problem.” | Processors/controllers hold duties and require timely notice and help. |
| “Every incident requires immediate public notice.” | Duties depend on incident type and law; assess impact first. |
| “Last year's audit covers all new features.” | Scope, versions, and regions can shift. |
| “More vendors means more modern architecture.” | Each link adds risk and governance burden; use only when needed. |
| “Consent withdrawal erases all subprocessor copies instantly.” | Coordinate per duties and handle previously shared data distinctly. |
| “Free tools cannot be subprocessors.” | Unpaid tools can still process personal data. |
| “When contracts end, tokens auto-expire.” | Revoke and test technically. |
| “High KPI compliance counts are enough.” | Real protection and mandatory compliance are the goal. |

## 52. Self-Check Questions

**Question 1.** A platform hires an email processor, which hires a log vendor receiving raw emails. Can that log vendor be a sub-subprocessor?

**Hint:** Potentially yes if it processes personal data in the delegated chain. Classify by actual facts and check contracts/authorizations.

**Question 2.** A firm supplies office equipment without touching personal data. Is it a subprocessor by default?

**Hint:** No. Roles depend on concrete processing activities.

**Question 3.** What does GDPR Article 28(2) require before a processor engages another processor?

**Hint:** Prior specific or general written authorization, and under general authorization informing of intended additions/replacements so the controller has an opportunity to object.

**Question 4.** Can a processor disclaim all liability if a subprocessor breaches obligations under GDPR Article 28(4)?

**Hint:** No; Article 28(4) states the initial processor remains fully liable to the controller for the performance of the other processor's obligations.

**Question 5.** Is there a mandatory universal 30-day general change-notice period in Article 28(2)?

**Hint:** No fixed day count appears in that Article; check contracts and applicable law to ensure meaningful objection opportunity.

**Question 6.** Does a comprehensive DPA prove an SDK sends no sensitive data?

**Hint:** No. Run network/payload tests, check egress, and verify vendor practices as appropriate.

**Question 7.** Why examine remote support locations alongside data center regions?

**Hint:** Data can be accessed remotely from elsewhere, altering risks and legal conditions.

**Question 8.** If a controller objects to a new vendor yet the feature flag goes live anyway, what failed?

**Hint:** Authorization/notification workflows were decoupled from deployment; enforce controller-scoped gates.

**Question 9.** When deleting an account at a processor, why do subprocessors still matter?

**Hint:** Email records, logs, backups, tickets, embeddings, and derived data may persist there; coordinate per obligations.

**Question 10.** When a subprocessor discovers a personal data breach, who coordinates notifications?

**Hint:** Contractual chains and law govern; under GDPR Article 33(2), the processor must notify the controller without undue delay after becoming aware.

**Question 11.** Does a SOC 2 report legitimize feeding children's data into AI training?

**Hint:** No. Purposes, legal bases/conditions, contracts, transparency, rights, and PIA/DPIA (if applicable) are all required.

**Question 12.** Data are encrypted yet a subprocessor stores and restores them. Must the subprocessor still be assessed?

**Hint:** Potentially yes; do not rely solely on plaintext visibility to exclude processing duties.

**Question 13.** Why cannot Controller A's approval auto-apply to Controller B?

**Hint:** Contracts, data, locations, scopes, and authorization models may differ.

**Question 14.** When a vendor cannot instantly delete every backup copy, what should you do?

**Hint:** Evaluate duties and retention grounds, access restrictions, backup rotation/restore schedules, reconciliation, compensating controls, and evidence instead of promising absolute instant erasure.

**Question 15.** An AI provider processes prompts to answer queries, then seeks to reuse them for training. Is that always the same processing purpose?

**Hint:** No. Assess the new activity, roles, legal bases, notices, contracts, rights, retention, and conditions.

**Question 16.** `health_note` is blocked at the gateway yet still written raw in a subprocessor's proxy log. Does the end-to-end test PASS?

**Hint:** It must not PASS overall; an excess copy still occurred and requires remediation.

**Question 17.** Why ask about tier-two subprocessors?

**Hint:** Data and obligations cascade across tiers; flow-down, locations, rights, incidents, and deletion must all be governed.

**Question 18.** At offboarding, is disabling the frontend SDK sufficient?

**Hint:** No; server-to-server calls, queues, service tokens, storage, logs, backups, support, sub-subprocessors, and legacy copies remain.

## 53. Practical Exercise: Designing EduSphere's Subprocessor Program

**Hypothetical Context:** **EduSphere** runs a multi-tenant learning platform for schools. In one activity group, each school is assessed as controller and EduSphere as processor. Data include learner accounts, progress, grades, accessibility support notes, chats, email notifications, logs, AI suggestions, warehouses, and backups.

EduSphere currently uses or plans to use:

1. **CloudGrid** for databases and object storage.
2. **MailPilot** for transactional emails.
3. **CrashWatch** for error monitoring.
4. **TutorAI** for Q&A and lesson suggestions.
5. **TicketDesk** for support tickets.
6. **DataVista** for statistical reporting.
7. **QueueServe** for email queues, engaged by MailPilot.
8. **MetricsHost** for logs, engaged by CrashWatch.
9. **NewCloudRegion** for backups, proposed by CloudGrid.
10. A new mobile SDK auto-sending session analytics to an unclassified service.

### Known Issues

- Some school contracts use specific authorization; others use general authorization.
- MailPilot wants to swap QueueServe for a new provider without timely notice per agreed process.
- CrashWatch receives full request bodies containing support notes and synthetic test tokens.
- TutorAI is configured to potentially store requests for model improvement.
- TicketDesk support holds non-expiring production admin accounts.
- CloudGrid backups sit in a different region than engineering documented.
- A DSAR job deletes only from the primary database, calling zero vendors.
- MailPilot may keep delivery logs longer than EduSphere's retention schedule.
- DataVista can query raw scores and emails even though reports need only completion rates.
- One controller objected to TutorAI yet the feature flag stays enabled for all schools.
- The new SDK lacks a data-flow entry yet is ready to merge.
- Audit evidence is just a spreadsheet saying “Vendor Approved” without contract versions or actual data details.

### Tasks

1. **Role assessment:** Classify each entity by activity; flag cases lacking sufficient facts to conclude.
2. **Chain diagram:** Controller–EduSphere–subprocessors–sub-subprocessors and data arrows.
3. **Inventory:** Design a register with legal entity, purpose, data fields, subject categories, locations, rights, retention, contracts, owners, and statuses.
4. **Purpose mapping:** Separate core learning, transactional emails, optional analytics, AI suggestions, support, and security logging.
5. **Field minimization:** For each recipient, pick required fields and fields to exclude.
6. **Controller-specific authorization:** Design support for mixed specific/general authorization customers without bleeding states.
7. **Notice and objection:** Map pre-activation change notices and objection resolution.
8. **Flow-down:** Draft a contractual flow-down checklist for subprocessors and sub-subprocessors.
9. **Transfer assessment:** Identify storage, backup, remote support, and AI processing locations needing review.
10. **Due diligence:** Draft risk-calibrated security and privacy questions.
11. **IAM/JIT:** Restrict support access and API keys by tenant/purpose/case.
12. **Data contracts:** Write distinct schemas for email, logs, BI, and AI—never sharing full learner objects.
13. **SDK discovery:** Identify web/mobile observation points and direct-to-vendor inspection methods.
14. **CI/CD gate:** Block merging/deploying new flows while authorizations/contracts remain pending.
15. **Runtime monitoring:** Choose at least eight metrics tracking vendor drift, data, permissions, and copies.
16. **Subprocessor change:** Handle MailPilot replacing QueueServe with notice/objection timelines per active mechanism.
17. **Region change:** Evaluate NewCloudRegion and transfer/remote-access implications.
18. **DSAR:** Design deleting one learner across DBs, logs, email, tickets, AI, warehouse, and backups within valid scope.
19. **Incident tabletop:** Outline coordination when CrashWatch exposes sensitive data inside improperly accessed logs.
20. **RACI:** Assign controller, EduSphere vendor owner, privacy/legal, security, engineering, and vendors.
21. **PIA/DPIA:** Identify at least five individual harms and lower-data alternatives.
22. **Offboarding:** Plan replacing MailPilot/TutorAI, revoking access, return/deletion, and verifying copies.
23. **Evidence package:** Specify evidence for contracts, authorizations, data flows, tests, rights/incidents, and exit.
24. **Go/no-go:** Specify mandatory conditions forcing a vendor halt even when features work functionally.

### Suggested Deliverables

- A **processing chain diagram** (Mermaid or annotated visual).
- A **subprocessor register** with at least ten entries or verifiable relationships.
- A **task–purpose–field–recipient–location–controller scope matrix**.
- A **test suite** with at least 15 negative/edge cases covering changes, disclosure, rights, incidents, and offboarding.
- A **change notice template** specifying proposed date, purpose, location, and objection channel.
- A **flow-down contract checklist**.
- A **DSAR/incident workflow** with owners, cases, and safe evidence.
- A **risk register** prioritized by learner impact.
- A **go/no-go decision** explaining legal and technical conditions.

### Evaluation Criteria

Submissions must prove **who each subprocessor is, who engaged them, which data categories they process for which purpose, where, under which authorization and contract, what access points and copies exist, and how rights/incidents/deletions coordinate**. Distinguish **true subprocessors from independent controllers**, never guessing from “vendor” labels. Strong solutions **reduce fields and recipients**, test live data, and block deployment whenever mandatory conditions fail.

## 54. Key Takeaways

**Subprocessor management** governs **accountability and data flows across a processing supply chain**, from controller through processor to subsequent delivery tiers. No partner is safe merely because it signed a contract with a processor, nor exempt from review because data are encrypted or labeled “metadata.”

In relationships governed by GDPR Article 28, core elements include **prior specific or general written authorization; notifying intended additions or replacements so controllers can object under general authorization; flowing down data protection obligations; and the initial processor remaining accountable to the controller for subprocessor performance**. Other legal conditions—including purposes, transfers, and data subject rights—must still be examined independently.

In practice, maintain **versioned registers and data flows, risk-based due diligence, contract/authorization gates, field minimization, bounded permissions, SDK/API/server-to-server tests, change monitoring, DSARs, incident coordination, retention, and exit verification**. Every change in vendor, sub-subprocessor, processing location, data field, or purpose can alter risks and obligations.

**The destination is not a long vendor spreadsheet marked APPROVED—it is the ability to prove personal data travel strictly to the right parties, for the right purposes, within defined scope and retention, with clear accountability at every tier of the chain.**
