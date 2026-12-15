# Pre-Integration Privacy Assessment

A learning platform wants to add an AI service to recommend courses and summarize learner submissions. The product team receives an impressive demo; the vendor asserts that “data are encrypted and comply with security standards.” Engineers only need to add an API key and call the endpoint. After testing, they discover the request transmits names, emails, learning history, assignment text containing third-party information, and several device identifiers; the provider may retain prompts for error diagnostics, rely on subprocessors, and operate across multiple regions.

An integration may work functionally yet **fail privacy expectations**. Once data leave the system, tweaking the UI or signing extra documents afterward will not automatically recall copies already created.

**Pre-integration privacy assessment** (*privacy due diligence / pre-integration privacy review*) is the process of determining what data an external vendor, SDK, API, or service will **access, for what purpose, under what role and conditions, where, for how long, and with which onward recipients**, and then deciding whether to deploy, narrow, redesign, delay, or reject it.

This lesson belongs to the **Processors and Third Parties** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It situates integration across the entire personal data protection lifecycle: **purpose specification, collection minimization, transparent notice, data subject rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessment**.

> **Legal Boundary:** Terms such as *controller*, *processor*, *joint controller*, *subprocessor*, “third party,” international transfer conditions, contractual obligations, notification deadlines, and impact assessment thresholds **differ across jurisdictions**. All examples in this lesson are governance and system-design practices; **applicable law, contracts, activities, and actual roles** must be verified before concluding an integration is permitted. Security reports, certifications, DPAs, or consent checkboxes **do not by themselves replace legal bases or privacy conditions**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify situations requiring privacy review **before adding a vendor, SDK, API, cloud service, AI tool, or internal–external connection**.
2. Distinguish the party determining purposes, the party processing on instructions, independent recipients, joint decision-makers, and subprocessors based on **actual operations and applicable law**.
3. Map data from collection, transmission, querying, logging, storage, and derivation through to deletion or return.
4. Ask the right questions regarding purposes, legal bases, notices, consent where applicable, rights, children's data, employees, and third parties.
5. Evaluate necessity and design options to **avoid sending data**, use synthetic data, drop fields, redact, or aggregate.
6. Verify agreements, subprocessors, processing locations, transfers, retention limits, rights assistance, and incident handling appropriate to the context.
7. Design a risk-based review cycle, PIA/DPIA triggers where needed, and a **release gate** that does not auto-approve when information is missing.
8. Verify SDKs, network requests, logs, tokens, access permissions, egress paths, and actual transmitted data prior to release.
9. Organize approvals, operations, change reviews, audits, and evidenced vendor **offboarding**.
10. Analyze an AI integration scenario for a multi-tenant learning platform and propose a lower-risk alternative.

## 2. An “Integration” Is a Data Activity, Not Just a Dependency

### 2.1. Common Integration Forms

A vendor can access data in many ways:

- **Web/mobile SDK:** runs inside the app, reading events, device identifiers, form states, or metadata.
- **Server-to-server API:** the system sends payloads to a partner endpoint.
- **Webhook/event bus:** each event triggers a data transfer, even when the user is off-screen.
- **Plugin/extension:** runs inside software, browsers, or admin consoles.
- **Cloud hosting/storage/CDN:** stores, transmits, caches, or processes data while serving features.
- **Email/SMS/push provider:** receives contact addresses, notification content, and metadata.
- **AI/search/translation:** receives prompts, documents, context, or generates embeddings and inference outputs.
- **Analytics/advertising/fraud detection:** collects events, identifiers, IPs, fingerprints, or risk scores.
- **Support/remote maintenance:** gains access to view logs, screens, databases, or download debug files.
- **Data warehouse/BI:** syncs or grants query permissions for reporting.

**No statement like “we only call an API” fully describes the activity.** An SDK may fire its own network requests, proxies may log payloads, providers keep logs and backups, or AI models generate derived data.

### 2.2. Integration Points Can Be One-Off or Continuous

- **One-off:** transferring a defined record or file.
- **Scheduled:** daily/monthly batch exports.
- **Event-driven:** webhooks triggered by progress, payments, or errors.
- **Continuous streams:** analytics SDKs, streaming, API polling, or replication.
- **Persistent access:** vendor support accounts, VPNs, or dashboards.

Even a single transmission can result in long-term retention. With continuous streams, **purposes, rights, recipients, and contract states can shift between processing cycles**.

### 2.3. Review Before Purchasing and Before Enabling Real Data

Reviews can be staged in **multiple tiers**:

1. **Discovery:** identify candidates and needs; grant no real data access yet.
2. **Design review:** document flows, roles, risks, and conditions.
3. **Contract/technical validation:** inspect agreements, architecture, and tests.
4. **Controlled pilot:** test with synthetic data or explicitly scoped permitted data.
5. **Production gate:** activate only once relevant conditions are proven.
6. **Monitoring/change review:** maintain governance throughout the integration's life.

Not every PoC requires the full heavy procurement contract process of production, **but any PoC using real data is still a processing activity requiring appropriate pre-execution review**.

## 3. Why Review Privacy Separately from Security?

**Security** focuses on confidentiality, integrity, availability, and preventing unauthorized access. **Privacy** also asks whether data should be collected/transferred at all, for what purpose, who decides, and how data subjects exercise their rights.

| Scenario | Security May Be Good | Remaining Privacy Issues |
| --- | --- | --- |
| API uses TLS, tokens, and encrypted storage. | Reduces interception/theft risk. | Payloads may hold unnecessary fields or an unassessed new purpose. |
| Vendor holds a security audit report. | Shows certain controls were evaluated within report scope. | Does not prove legal basis, transparency, rights, subprocessors, or proper retention. |
| Dashboard restricted to enterprise admins. | Has authentication and authorization. | Admins might view employee data beyond their duties or in excessive detail. |
| AI provider pledges prompt encryption. | Protects content in transit and at rest. | Prompts may still be stored, used for model improvement, or sent to subprocessors. |
| Data store placed in a selected region. | May satisfy technical/location requirements. | Logs, support, CDNs, backups, or cross-region access still need inspection. |

**An integration can be secure yet inappropriate in purpose limitation or necessity.**

## 4. First Step: Define the Need and Lower-Data Options

### 4.1. Describe the Business Problem

Before evaluating vendors, ask:

1. What problem does the feature need to solve?
2. Does the desired outcome require **real personal data**?
3. Can an internal solution or aggregated data work?
4. Can processing happen on-device or in an organization-controlled environment?
5. If a vendor is needed, exactly which data, actions, and access duration are required?
6. If not integrated, what is the business impact and what alternatives exist?

A proposal saying “integrate AI to boost efficiency” is not enough. Specify **what the AI does, on which data, and which decisions its outputs inform**.

### 4.2. “Already Having the Data” Does Not Justify Sharing

The platform holds emails and learning history to provide accounts and record progress. That **does not automatically allow** sending full history to a recommender engine or marketing partner.

### 4.3. Comparing Options

| Option | Data Leave System? | Potential Benefits | Limits/Risks to Examine |
| --- | --- | --- | --- |
| No integration | No new paths created. | Preserves source control. | May lack advanced feature. |
| Synthetic data for API evaluation | No real user data needed. | Tests quality, latency, API contract. | Does not simulate all edge cases. |
| Send short user-selected topics | Far less data than full history. | May suffice for course recommendations. | Still needs legal basis/conditions and recipient limits. |
| Send evaluated aggregated data | May reduce individual linkability. | Useful for cohort analysis. | Small groups risk re-identification. |
| Send minimal task-scoped field set | Real data but narrow scope. | Supports richer features. | Requires role, rights, log, and retention controls. |
| Send full profile and submissions | Large data volume. | Convenient for developers. | Easily exceeds need, creates copies, hard-to-reverse risk. |

**Minimization is an upstream design decision**, not merely stripping fields from logs after sending.

## 5. Determine Actual Roles Between Organization and Vendor

### 5.1. Do Not Rely on Commercial Labels

A vendor may call itself a “processor” in sales collateral while intending to use all customer prompts to build its own products. **Independently determining purposes and essential means** can affect legal role classification under applicable law.

### 5.2. Relationships to Analyze

| Possible Relationship | Illustrative Indicator | Decisions Required |
| --- | --- | --- |
| Party determining purposes | Decides why data are used, who is covered, and core conditions. | Which legal entity bears which statutory duties? |
| Instructed processor | Processes only within service scope and valid instructions. | Are onward-use bans and rights assistance bound? |
| Independent recipient | Receives data and pursues its own purposes. | What are the legal bases/conditions for each side and for sharing? |
| Joint decision-makers | Jointly determine certain essential purposes/means. | How are obligations and notices to individuals allocated? |
| Subprocessor | Used by the primary processor for part of the service. | What notice/approval mechanisms and flow-down duties apply? |

This is a **conceptual framework**, not a verbatim legal definition for every regime. One vendor can also conduct multiple activities under **different roles per purpose**.

### 5.3. Questions to Spot Proprietary Uses

- Does the vendor claim rights to **train models or build new products**?
- May it combine data with other customers' datasets?
- Does it claim rights for advertising, market research, or selling/onward sharing?
- Who decides retention periods for prompts, logs, or exports?
- Can you demand halting processing/deletion, and via what mechanism?
- Does the vendor handle rights requests directly or solely on instructions?
- If the customer terminates, does the vendor claim any independent purpose requiring explanation?

**Lack of clear answers** is a reason to investigate further, not a default assumption that everything is permitted.

## 6. Map Data Before Integrating

### 6.1. “Outbound Data” Come from Many Sources

An API request may contain:

- Fields entered by the user.
- Saved profile information.
- Context pulled from another system.
- Default metadata from SDKs, URLs, headers, or cookies.
- Error events or device info.
- Contents of user-uploaded files.
- Inferred product data.
- Config secrets/tokens or accidentally logged credentials.

### 6.2. Do Not Stop at the Request Body

Examine **responses, retries, logs, queues, caches, temporary files, backups, and support systems**. A vendor may skip storing payloads in its primary database yet persist them in traces, support tickets, or anti-abuse pipelines.

### 6.3. Illustrative Data Flow Diagram

~~~mermaid
flowchart TD
    U["Learner: profile, assignments, choices"] --> F["Web/Mobile + SDK"]
    F --> API["Learning platform API"]
    API --> DB["Profile and progress store"]
    API --> MAP["Data mapping + purpose/rights gate"]
    DB --> MAP
    MAP --> MIN["Data minimization and field filter"]
    MIN --> OUT["Egress proxy / API adapter"]
    OUT --> V["Primary vendor"]
    V --> LOG["Logs, caches, backups per conditions"]
    V --> SUB["Subprocessor or support service"]
    V --> RESULT["Results/recommendations/inferred data"]
    RESULT --> API
    A["Policy + contract + review + retention"] -.-> MAP
    A -.-> OUT
    A -.-> V
    A -.-> SUB
~~~

Every arrow is a **possibility to verify**, not a claim that every system contains that flow. The review must identify **actual processing locations and who has access**, including vendor internal admin tools.

### 6.4. Field-to-Recipient Matrix

| Field/Source | Candidate Purpose | Truly Needed? | Verification Points |
| --- | --- | --- | --- |
| Learner name | Personalized UI | Usually review before sending. | Can a temporary code be used or omitted? |
| Email | Login/contact | Not needed by default for AI recommendations. | Does the vendor store or reuse it? |
| Learner-selected topics | Lesson recommendations | May be needed minimally. | Can sensitive free text be entered? |
| Detailed learning history | Behavioral recommendations | Requires separate review. | Can aggregated topics replace it? |
| Submission contents | Feedback/grading | Higher impact. | Third parties, sensitive files, children's data? |
| Tenant ID | Source isolation | May need scoped identifier. | Avoid system-wide identifiers. |
| IP/device | Security or telemetry | Not inherently needed for AI features. | Does SDK/vendor auto-collect metadata? |
| Embeddings and inference scores | Vendor output | New data to govern. | Linkability, retention, rights, accuracy. |

**Removing names does not guarantee anonymization** when linking IDs, rare attributes, or combinable sources remain.

## 7. Purposes and Processing Bases Must Be Determined Separately

### 7.1. A “New Feature” Can Be a New Purpose

If progress data were collected to help learners resume lessons, sending those data to AI to classify “dropout risk” is a different activity with potentially significant impact. Determine **purpose, lawful conditions, transparency, rights, and risks**—do not look only at schema similarity.

### 7.2. Do Not Bundle Marketing into the Core Service

An analytics SDK providing error statistics may also include advertising attribution. The two functions may collect different fields and use data differently. **Do not rely on error measurement needs to auto-enable advertising/retargeting** if applicable conditions are unmet.

### 7.3. Consent Does Not Automatically Solve Everything

When an activity genuinely relies on statutory consent:

- Check conditions of choice, informed content, and contextual validity.
- Scope must clearly specify purposes, data, and recipients where needed.
- Mechanisms to modify/withdraw must meet applicable rules.
- Backend and vendor must enforce it, not merely toggle a UI checkbox.

However, **not every processing activity requires consent**, and an “I agree to the policy” box does not legitimize all purposes.

### 7.4. Individual Rights Affect Vendor Flows

When an activity must stop or be restricted under a valid rights decision, know which **jobs, queues, APIs, logs, and vendors** process for that purpose. Do not let a service account keep calling a vendor merely because its technical token remains valid.

## 8. Transparency: What Must Users Know About Integrations?

### 8.1. Notices Must Match Actual Flows

Saying “data are used to improve experience” does not clearly explain that **submission text is sent to an external AI service to generate automated feedback** if that is a key use.

Depending on law and context, notices may need to reflect:

- Responsible party and recipient categories.
- Data categories and specific purposes.
- Relevant legal bases and conditions.
- Use of AI, inference, or automated decision-making when material.
- Retention periods or criteria.
- Data transfers or other legally mandated disclosures.
- Rights and how to contact or change choices where applicable.

### 8.2. Just-in-Time Contextual Notice

Example next to a **Get AI Recommendations** button:

> “If enabled, your selected topics along with [specified learning data] will be processed to generate recommendations. [View processor, data usage, retention, and relevant rights].”

This is a **template to populate with reality**. Never write “AI only sees topics” if the system also sends learning history, emails, or document excerpts.

### 8.3. SDKs Running Before User Action

If an SDK begins sending device identifiers as soon as the app opens, a notice appearing on a later screen may be **untimely** for that activity. Re-evaluate SDK initialization order, collection config, and conditions per data type.

## 9. Classifying Integration Risk

No single score fits every organization. Consider multiple dimensions and use **risk tiers to calibrate review depth**, never to waive mandatory obligations.

| Dimension | Signals to Check |
| --- | --- |
| Data | Direct identifiers, granular behavior, sensitive data, children's/third-party data. |
| Scale | User count, field count, frequency, duration, recipient count. |
| Purpose | Feature support, analytics, ads, scoring, prediction, decision-making. |
| Recipients | Roles, subprocessor count, independent use rights, deletion/audit capability. |
| Transfers | Storage locations, remote access, international flows, and legal conditions. |
| Reversibility | One-way broadcast, public data, trained models, hard-to-purge backups. |
| Individual impact | Exposure, tracking, discrimination, erroneous outcomes, loss of control. |
| Architecture | Background SDKs, wildcard egress, broad credentials, full-payload logs. |
| Rights & lifecycle | Ability to satisfy DSARs, halt, rectify, erase, or restrict on request. |
| Governance quality | Missing records, vague contracts, unannounced vendor changes. |

### 9.1. Example Scenario Tiers

- **Potentially lower impact:** an uptime checker receiving only technical status verified to contain no personal data by design.
- **Requires careful review:** an email service receiving learner contact addresses and notification content.
- **Requires deeper assessment:** an AI receiving free-form assignments and learning profiles to generate learner-linked inferred labels.
- **Requires special controls:** a vendor accessing children's data, high-impact data, or maintaining continuous connections via broad admin permissions.

Tier names are solely for **internal triage**. They do not determine lawfulness or mandatory assessment thresholds.

## 10. PIA/DPIA and Impact Assessments

### 10.1. Vendor Assessment Differs from Processing Impact Assessment

**Vendor due diligence** evaluates partner capability, contracts, recipients, and counterparty risks. A **PIA/DPIA or equivalent process** focuses on the processing activity, purpose, necessity, impact on individuals, and risk mitigation measures.

A secure vendor can still be used for an **inappropriate purpose**, so vendor reviews do not replace impact assessments when required.

### 10.2. When to Consider Deep Assessment

Signals may include:

- Children's data or highly sensitive categories under applicable law.
- Systematic monitoring or combining multiple personal sources.
- Generating inferred profiles, risk scores, or decisions with significant impact.
- Broad sharing across multiple parties where onward transfers are hard to govern.
- Transferring data into new legal or geographic contexts.
- Large-scale or prolonged processing.
- Difficulty exercising rights, correcting errors, or deleting data.
- Copies or models capable of memorizing information hard to retract.

**Signals do not automatically mean every law mandates a DPIA**, but practical thresholds and accountable decision-makers must be identified before deployment.

### 10.3. Impact Assessment Questions

1. What are the concrete benefits and purposes for users?
2. Can the goal be achieved with less data or different technology?
3. How do individuals reasonably expect their data to be used?
4. How are sensitive data or vulnerable groups impacted?
5. If the vendor fails, leaks, misuses, or misinfers, who is harmed?
6. Which risks cannot be solved by encryption alone?
7. Are rights, notice, correction/deletion, and monitoring mechanisms operational?
8. Should the integration be rejected or restructured rather than conditionally approved?

## 11. Vendor Technical and Security Due Diligence

Security review is **part of**, not the entirety of, a privacy review.

### 11.1. Controls to Check

| Domain | Questions |
| --- | --- |
| Identity & access | Are MFA, least privilege, separate support accounts, and access expiry enforced? |
| Encryption | How are data protected in transit and at rest? Who manages keys? |
| Tenant isolation | Are tenants/workspaces isolated, with cross-tenant access and log mixing tested? |
| Logging | Do logs contain prompts, headers, tokens, or raw personal data? |
| Retention | How are data, logs, files, and backups retained and purged? |
| Incidents | How are detection, coordination, scoping, and statutory assistance handled? |
| Subprocessors | Which subprocessors receive data and what is the change process? |
| Environments | Do production, support, dev, or test environments use real customer data? |
| Offboarding | Can access be revoked, data deleted/returned, and proper evidence obtained? |
| Independent assurance | Which **specific scope**, period, and exceptions do audit reports/certifications cover? |

### 11.2. Read Report Scope Accurately

A report covering **System A** does not automatically cover **AI Service B**, new modules, other subprocessors, or development phases. Check versions, periods, systems, exceptions, and compensating controls.

### 11.3. Do Not Treat Certifications as Shortcuts

Certifications and independent reports help prioritize reviews, but neither **the absence of a badge proves insecurity** nor **the presence of a badge proves compliance with all privacy requirements**.

## 12. Contracts, DPAs, and Data Usage Limits

### 12.1. Clauses to Examine

Depending on law and relationship, contract records may need to define:

- Contracting parties, roles, and service purposes/scope.
- Data categories and data subject groups.
- Permitted instructions and **prohibited** uses.
- Security, access control, and personnel confidentiality conditions.
- Subprocessors, change notifications/approval authorities.
- Data transfers, processing locations, and supplementary conditions.
- Assistance with data subject rights and competent authority requests.
- Incident notification, investigation cooperation, and remediation.
- Retention, backups, and deletion/return upon termination.
- Audits, evidence, and change management.
- Rights to use data for service improvement, analytics, AI training, or proprietary purposes.
- Liability, termination triggers, and handling non-conforming events.

### 12.2. A DPA Does Not Grant Sharing Rights

A **data processing agreement** defines bilateral duties for a given relationship, but **does not turn data collected for purpose A into data permitted to be transferred for purpose B**.

### 12.3. Watch for Practice Contradicting Contracts

If the contract states “prompts are not stored,” yet network traces, logs, technical docs, or service terms show prompts may be kept for support, **clarify and resolve the conflict before sending real data**.

### 12.4. Authority and Change Conditions

Vendors may alter terms or configurations mid-contract. Define who is accountable for detecting changes and when **flows must be halted/blocked** until new conditions are assessed.

## 13. Subprocessors and Recipient Chains

### 13.1. The Primary Vendor Is Rarely the Endpoint

An AI provider may rely on:

- Cloud hosting.
- Logging/observability services.
- Anti-abuse systems.
- Technical support vendors.
- Foundation model providers.
- Performance analytics tools.
- Backup storage or cross-region processors.

**The goal is not merely counting vendors**, but knowing **who actually receives or accesses which data for what purpose**.

### 13.2. Minimum Questions

1. What is the current list and role of subprocessors?
2. Do they receive raw content, metadata, or only infrastructure services?
3. Do they have proprietary use or onward sharing rights?
4. How are changes notified, consulted, or approved?
5. Do security, rights, retention, and deletion obligations flow down the chain?
6. Can incidents be traced and coordinated across them?
7. Upon termination, how is subprocessor data handled?

### 13.3. Subprocessor Changes Trigger Review

If a vendor adds a new event analytics service, do not just ask “is the service reputable?” Check **new data types, purposes, processing locations, retention, and appropriate agreements**. Sometimes configuration changes or halting transmission are required.

## 14. Cross-Jurisdictional Data Transfers

### 14.1. Server Location Is Only Part of the Story

Data may be stored in region A while support from region B accesses them, logs aggregate in region C, or backups live elsewhere. Document **actual paths and access rights**, not just a region dropdown in a dashboard.

### 14.2. Information to Collect

- Primary storage and replica locations.
- Locations processing requests, inference, logs, or support.
- Cross-region remote access permissions.
- Subprocessors and onward transfer conditions.
- Transfer bases/mechanisms under applicable law where needed.
- Feasibility of regional pinning or internal processing.
- Notice, contract, or supplementary assessment duties.

### 14.3. Do Not Infer Lawfulness from Country Names

A location or vendor is never universally “permitted” or “prohibited” for all data types. Apply **actual legal regimes, transfer types, roles, purposes, and operational facts**.

## 15. Children's, Employee, and Third-Party Data

### 15.1. Children and Representatives

If the learning service involves children, establish applicable statutory conditions for **notices, choices, representation, data limits, and purposes**. Do not assume an adult account checkbox covers all children's content appearing in uploaded files.

### 15.2. Employees

Employee learning data may be used for **training records** or expand into **productivity surveillance**. Employment dynamics and power imbalances require evaluating whether choices are truly free against actual law and legal bases.

### 15.3. Third-Party Data in Files

An assignment photo may include another person's name, story, or email. The uploader may lack authority to send all of those data to an AI vendor.

Recommended actions:

- Guide users to redact unnecessary details before uploading.
- Restrict file types/sizes and sensitive data where appropriate.
- Apply minimization or redaction steps where sufficient control exists.
- Assess source, purpose, recipients, and indirect-collection duties.
- Do not feed every file to AI merely because a “Summarize” button exists.

### 15.4. Inferred Data Can Still Be Personal Data

A “dropout risk” label attached to a learner can affect decisions and rights. Never call such data “non-personal” simply because an algorithm generated it.

## 16. Assessing Common Integration Types

### 16.1. Analytics and Advertising SDKs

Risks: initializing before required notice/choice, device identifiers, cross-screen tracking, URLs containing IDs, form input events, and behavioral profiling.

Checks:

- When does the SDK initialize?
- Does it collect by default even when features are off?
- Which fields are in payloads across each platform?
- Are advertising, fingerprinting, or proprietary purposes present?
- Can features be disabled, fields restricted, and network verified?
- Are retention and rights managed at the recipient?

### 16.2. Email/SMS/Push Providers

Risks: notification text revealing sensitive courses, contact metadata, misdelivery, multiple marketing lists, and post-termination retention.

Check **separation of essential vs. promotional messages**, minimal data, choice rights where applicable, non-oversharing templates, accurate recipient lists, and halting dispatch once purpose conditions end.

### 16.3. Cloud Hosting/Storage/CDN

Risks: public buckets, access logs with IDs, cross-region backups, overly broad support access, or real data in staging.

Check locations, permissions, keys, logs, backups, lifecycles, test data, and offboarding paths—not just the main endpoint.

### 16.4. AI/LLM and Translation/Summarization Tools

Risks: prompts, context, files, embeddings, logs, inaccurate or leaking outputs, training, subprocessors, caches, and out-of-scope retrieval tools.

Check purposes, minimal inputs, non-reuse terms where needed, rights over derived data, stop/delete capability, prompt-leakage testing, and **tenant/purpose-scoped document retrieval**.

### 16.5. Fraud Detection and Fingerprinting

Risks: collecting device attributes, behavior, location, or cross-source linkable signals; misclassification blocking service access.

Evaluate necessity, proportionality, transparency, legal basis, accuracy, rights, impacts, and lower-data alternatives. Never assume “security” automatically permits every form of tracking.

### 16.6. Support / Remote Access Vendors

Risks: screen-sharing learner data, downloading production logs, shared accounts, session recordings, and copies inside tickets.

Design **temporary access, least privilege, controlled support channels, field masking, appropriate logs, revocation, and export cleanup**; never let one support ticket open permanent admin rights.

## 17. Controlling Inputs, Outputs, and Telemetry

### 17.1. Never Let Serializers Dump All Fields

A pattern like `JSON.stringify(user)` can accidentally send emails, phone numbers, or sensitive flags as models evolve. Prefer **allowlists verified by contract tests**.

### 17.2. Free-Form User Inputs

Prompts or assignment files may contain unexpected data. For free-form inputs, filtering a few metadata fields **is not enough**. Assess content risk, guide users, restrict purposes, apply minimization controls, and handle out-of-scope discoveries.

### 17.3. Vendor Outputs

Checks:

- Does the vendor return new personal data or another person's information?
- Are results attached to individual profiles?
- Who views and uses the results?
- Is there risk of inaccurate inference or high impact?
- How are results stored, exported, fed into analytics, or passed to downstream models?

**Privacy review does not stop at outbound requests.**

### 17.4. Debugging Data

Do not block emails in the request body only to have a reverse proxy log full URLs, headers, prompts, or files into APM. Test **every observable surface**.

## 18. Pre-Integration Assessment Record Template

The sample record below is intentionally **unapproved**, illustrating how a team defines real evidence prior to activation.

~~~yaml
integration_id: PRIV-VENDOR-DEMO-002
title: Optional learning recommendations
status: draft_not_approved
owner:
  product: learning-product-owner
  technical: learning-platform-team
  privacy: privacy-review-team
vendor:
  organization_ref: proposed-ai-provider
  service_ref: recommendation-api
  role_analysis_ref: pending
  subprocessor_register_ref: pending
  processing_locations_ref: pending
processing:
  purpose_id: optional-learning-recommendations
  necessity_assessment_ref: pending
  lawful_basis_and_conditions_ref: pending
  notice_and_choice_ref: pending
  rights_handling_ref: pending
  privacy_impact_ref: pending_if_required
data_flow:
  source_systems:
    - learning-profile-service
  proposed_input_fields:
    - selected_learning_topics
  excluded_fields:
    - email
    - phone
    - assessment_answers
    - unrelated_attachments
  output_categories:
    - course_recommendation
  telemetry_and_logs_ref: pending
  retention_and_deletion_ref: pending
  backup_and_derived_data_ref: pending
controls:
  payload_allowlist_test: required
  trusted_recipient_validation: required
  purpose_gate: required
  per_tenant_access_test: required
  logging_minimization_test: required
  stop_and_revoke_plan: required
contract:
  dpa_or_other_agreement_ref: pending_as_applicable
  purpose_and_onward_use_ref: pending
  incident_support_ref: pending
  termination_assistance_ref: pending
approval:
  decision: not_approved
  approver_ref: null
  conditions_verified_at: null
release_gate: blocked_until_review_complete
example_only: true
~~~

### 18.1. Every Reference Must Carry Meaning

`pending` is not a checkbox for someone to flip to `approved` cosmetically. Evidence must answer **actual data, roles, rights, conditions, impacts, and controls**, with owners and versioning on change.

### 18.2. Do Not Embed Real Data in Assessment Records

Privacy records may need sample payloads, but never copy real assignments, emails, ID documents, tokens, and prompts into broad tickets. Use **synthetic data, schemas, and safe references**.

### 18.3. Distinguish Paper Completion from Technical Effectiveness

Having complete paperwork does not prove the SDK is configured right, the network omits excess fields, or the vendor disabled proprietary reuse. Require an **execution-evidenced release gate**.

## 19. Workflow from Request to Decision

~~~mermaid
flowchart TD
    A["Vendor/SDK/API/AI proposal"] --> B["State purpose and compare lower-data options"]
    B --> C["Data map: source, fields, subjects, recipients, storage/deletion"]
    C --> D["Assess roles, law, contracts, transparency, rights"]
    D --> E["Risk screening and PIA/DPIA where needed"]
    E --> F["Security + subprocessor + location + technical review"]
    F --> G{"Eligible to test?"}
    G -- "Not yet" --> H["Supplement / narrow scope / reject"]
    H --> B
    G -- "Yes" --> I["Controlled pilot, prefer synthetic data"]
    I --> J["Test network, SDK, logs, rights, and outputs"]
    J --> K{"Actual flow matches record?"}
    K -- "No" --> L["Fix code, config, or contract; retest"]
    L --> J
    K -- "Yes" --> M["Authorized approver decides release"]
    M --> N{"Approved within scope?"}
    N -- "No" --> O["Do not enable production"]
    N -- "Yes" --> P["Enable in scope, monitor, and review changes"]
    P --> Q["Halt, revoke, and handle copies on termination"]
~~~

**The review must complete before real data leave under the proposed activity**, not merely before broad launch. A PoC processing real data still requires appropriate assessment.

## 20. Checks Before Enabling an SDK or Sending Real Requests

### 20.1. Preparing the Test Environment

- Use **synthetic data** representing structure without real user profiles.
- Provision test-environment API keys with only needed scope.
- Block egress outside the evaluated endpoint where architecture allows.
- Disable unnecessary plugins/features.
- Set minimal logging; avoid full bodies or secrets.
- Define cleanup for test files, results, and credentials afterward.
- Check whether the vendor processes test data for its own purposes under its terms.

### 20.2. Inspect Network Traffic, Not Just the UI

A “Do not use for analytics” checkbox may not affect the SDK payload if misconfigured. Check:

1. On app startup, do any requests leave?
2. Before user interaction or required choices, does the SDK send data?
3. Do headers/query strings carry unexpected IDs or tokens?
4. When the user disables the feature, do requests actually stop?
5. When uploading files, which metadata or contents are sent?
6. On errors, are stack traces containing user info transmitted?
7. On AI calls, is retrieval context leaking outside the tenant or lesson?
8. What fields does the vendor return, and does any unexpected info leak?

### 20.3. Test Edge and Exception States

Do not test only the happy path:

- Missing permissions or unmet processing conditions.
- User declines optional features where applicable.
- Learner switches tenants or closes their account.
- File contains third-party data.
- Request timeout, retry, or queue backlog.
- Vendor changes endpoint or subprocessor configuration.
- Revoked token or terminated contract.
- A permission changes between enqueue and execution.

## 21. Data Contracts and Minimal Fields

### 21.1. Define Before Coding

A data contract may define:

| Category | Rule |
| --- | --- |
| Purpose | Recommend courses solely from user-selected learning topics. |
| Input | `topic_ids` and scoped session identifier, if needed. |
| Do not send | Email, phone, submissions, third-party content, HR attributes. |
| Subjects | Only eligible sessions in the correct tenant. |
| Recipient | Assessed vendor endpoint and role. |
| Output | List of recommended courses; no productivity scores. |
| Logging | Minimal metadata; do not store full prompts unless needed. |
| Retention | Explicit rules for inputs/outputs/logs/caches per agreement and law. |
| Rights | How to stop, adjust, access, or handle data where applicable. |
| Change triggers | Adding fields, new purposes, AI training, vendor or location changes. |

### 21.2. Reducing Identifiability Is Not Anonymization by Default

A temporary ID can still link back to a learner if the system holds a mapping table or the vendor holds correlating metadata. Assess **contextual identifiability**, not just the absence of names.

### 21.3. Never Use “Zero Storage” as an Absolute Promise

If the vendor uses caches, audit logs, or backups, accurately describe **data types, purposes, retention criteria, and deletion capability** rather than promising “every byte disappears instantly” without verification.

## 22. Pre-Vendor Gate Architecture

### 22.1. Separate Business Logic from Vendor Adapters

Instead of multiple services calling out directly with broad API keys, use an **adapter or egress gateway** to:

- Restrict permitted endpoints/recipients.
- Enforce data contracts.
- Isolate purposes and tenants.
- Check relevant rights/choice states.
- Strip unnecessary fields.
- Manage tokens and rate limits.
- Log audit metadata.
- Halt or fail safe when reviews are incomplete.

### 22.2. Gateways Do Not Fully Replace Legal Review

A gateway can block out-of-allowlist fields, yet cannot determine on its own whether a purpose has an adequate legal basis or statutory notice. Connect **technical rules with versioned, owned specialist decisions**.

### 22.3. Never Let Callers Self-Assert Every Condition

Do not trust client flags like `privacyApproved=true` or `consent=true` as authoritative. Pull those states from **trusted, scope-checked rights and purpose sources**.

## 23. Integration Gate Pseudocode

~~~typescript
type IntegrationDecision =
  | { effect: "deny"; reason: string }
  | { effect: "review"; reason: string }
  | {
      effect: "allow";
      recipientId: string;
      purposeId: string;
      allowedFields: string[];
    };

type ApprovedIntegration = {
  status: "draft" | "approved" | "suspended" | "revoked";
  recipientId: string;
  purposeId: string;
  schemaVersion: string;
  allowedFields: string[];
  validUntilMs: number;
};

function evaluateVendorDelivery(input: {
  policy: ApprovedIntegration | null;
  trustedRecipientId: string;
  trustedPurposeId: string;
  actualSchemaVersion: string;
  nowMs: number;
  processingConditionsMet: boolean;
  applicableSubjectRestrictionsApplied: boolean;
  vendorConditionsStillValid: boolean;
}): IntegrationDecision {
  // Technical control example, NOT a legal basis inference engine.
  // All states must be verified by the backend / trusted sources.
  const p = input.policy;
  if (p === null || p.status !== "approved") {
    return { effect: "deny", reason: "integration_not_approved" };
  }
  if (!input.processingConditionsMet ||
      !input.applicableSubjectRestrictionsApplied) {
    return { effect: "deny", reason: "privacy_conditions_unmet" };
  }
  if (!input.vendorConditionsStillValid) {
    return { effect: "review", reason: "vendor_condition_changed" };
  }
  if (input.nowMs >= p.validUntilMs) {
    return { effect: "deny", reason: "integration_expired" };
  }
  if (p.recipientId !== input.trustedRecipientId ||
      p.purposeId !== input.trustedPurposeId) {
    return { effect: "deny", reason: "scope_mismatch" };
  }
  if (p.schemaVersion !== input.actualSchemaVersion) {
    return { effect: "review", reason: "schema_change" };
  }
  return {
    effect: "allow",
    recipientId: p.recipientId,
    purposeId: p.purposeId,
    allowedFields: p.allowedFields
  };
}
~~~

**This function returns only the permitted boundary**—it does not filter actual payloads yet. The PEP must construct payloads strictly via the allowlist, check resources/tenants/records, secure channels, handle race conditions, and reject out-of-scope fields **before transmitting data**.

### 23.1. Do Not Equate “Allow” with Lawful

`effect: "allow"` is only meaningful within a **properly constructed and verified policy**. If legal documentation is missing, necessity fails, or the recipient breaches usage terms, technical enforcement alone is insufficient.

### 23.2. Permissions Can Change Inside Queues

A job may be enqueued while a feature is permitted yet execute after the learner withdraws consent or the vendor is suspended. Where appropriate, **re-verify current state at execution time**, not only at enqueue time.

## 24. Pre-Release Test Records and Evidence

### 24.1. Sample Test Manifest

~~~json
{
  "review_id": "VENDOR-REVIEW-DEMO-002",
  "integration_id": "PRIV-VENDOR-DEMO-002",
  "build_ref": "example-build-not-real",
  "purpose_ref": "optional-learning-recommendations",
  "recipient_ref": "proposed-ai-provider",
  "test_data": "synthetic_only",
  "expected_fields": ["selected_learning_topics"],
  "observed_fields": ["selected_learning_topics"],
  "unexpected_personal_data_detected": false,
  "network_targets_ref": "DEMO-TEST-TRACE-REFERENCE",
  "log_payload_review": "pending",
  "rights_flow_test": "pending",
  "subprocessor_review": "pending",
  "decision": "not_ready_for_production",
  "example_only": true
}
~~~

### 24.2. What Evidence Is Credible?

| Claim | Evidence to Inspect |
| --- | --- |
| “Does not send emails.” | Live test requests across branches plus SDK, header, and log checks. |
| “Only one endpoint receives data.” | Network egress, vendor config, and scoped subprocessors. |
| “Processes only when user enables feature.” | On/off state tests and pre-request timing checks. |
| “Data not used for training.” | Service terms/contracts, actual settings where available, evidence scope. |
| “No children's data.” | Audience/source analysis and free-text controls, not just UI labels. |
| “Deletable.” | Deletion API/workflow and verification results per copy type. |
| “Access revoked.” | Tokens, keys, jobs, endpoints, and post-revocation access test results. |
| “Processing region restricted.” | Dataflow, vendor terms, support/log/backup paths, and tests where applicable. |

**Configuration screenshots are insufficient if live SDKs or network calls transmit out-of-scope data.**

## 25. Approval Workflow and Accountability

### 25.1. Reference RACI

RACI distinguishes **R** – Responsible (executes), **A** – Accountable (decision owner in hierarchy), **C** – Consulted, **I** – Informed. This table does not allocate statutory liability between legal entities.

| Task | Product/Business | Data/Engineering | Privacy/Legal | Security/Vendor | Compliance/QA |
| --- | --- | --- | --- | --- | --- |
| State purpose/need and alternatives | **A/R** | C | C | I | I |
| Data map/schema, minimization | C | **A/R** | C | C | C |
| Role and basis/conditions analysis | C | C | **A/R** specialist | C | I |
| Vendor/subprocessor/contract review | C | C | C | **A/R** in scope | C |
| Privacy impact assessment when needed | R provides context | R provides flows | **A** specialist coordination per model | C | C |
| Implement adapter/SDK, rights, logs | C | **A/R** | C | C | C |
| Test network/dataflow/rights | I | **R** | C | R technical | **A** test coordination |
| Scoped release decision | **A** or delegated owner | C | C | C | R record-keeping |
| Monitor vendor/condition changes | C | R technical monitoring | C | **A/R** vendor mgmt | R tracking |
| Handle related incidents and rights | A business coordination | R technical | R specialist duties | R vendor coordination | R evidence |
| Termination/deletion/revocation | **A** program owner | R execution | C | R vendor coordination | R verification |

An organization may have a DPO or dedicated function with independent statutory duties under applicable law; **never use a DPO's signature to offload core processing decision accountability**.

### 25.2. Sales Representatives Are Not Privacy Approvers

A vendor salesperson's email confirmation or “other customers use it this way” **is not enough**. Decisions must rest on actual scope, specialist expertise, and organizational authority.

### 25.3. Conditional Approval

A proposal may be approved **in principle** contingent on removing email from payloads, disabling prompt training, finalizing the contract, and testing deletion. Until conditions are verified, the status must remain **real data not yet enabled**.

## 26. Assessment Lifecycle States

| Status | Meaning |
| --- | --- |
| `intake` | New proposal; business need being described. |
| `data_mapping` | Identifying data, purposes, flows, recipients. |
| `privacy_review` | Assessing law, transparency, rights, and impact. |
| `vendor_due_diligence` | Vetting contracts, subprocessors, regions, and controls. |
| `technical_validation` | Testing payloads, SDKs, APIs, rights, and retention. |
| `approved_conditional` | Decision reached with unmet conditions; not enabled by default. |
| `active_limited` | Piloted strictly within approved scope. |
| `production_approved` | Permitted to operate in exact scope/version while conditions hold. |
| `suspended` | Halted due to change or risk. |
| `revoked` | Approval withdrawn. |
| `offboarding` | Disconnecting and handling residual data. |
| `closed` | Verified complete with any residual items documented. |
| `rejected` | Ineligible or unsuitable for the need. |

**Record status must match live configuration.** A `closed` ticket with an active API key does not prove the integration stopped.

## 27. Release Gate: Pre-Production Conditions

A strong release checklist evaluates **each meaningful condition** rather than counting uploaded files.

### 27.1. Scoped Conditions Required

1. Purpose, necessity, and lower-data options evaluated.
2. Data map covers inputs/outputs/logs, sources, and recipients.
3. Legal bases, notices, rights, and statutory conditions determined.
4. Party roles, contracts, subprocessors, and transfers reviewed where relevant.
5. Risks and PIA/DPIA (if needed) concluded with mitigations.
6. Schema allowlist, tenant/permission controls, and purpose gates implemented.
7. SDK/network tests confirm no out-of-scope data.
8. Retention, deletion, backups, derived data, and rights support designed.
9. Kill switch, drift detection, and incident contacts established.
10. Authorized approver sign-off with versioned scope and evidence.

### 27.2. Rejection Is Also a Valid Outcome

If vendor data usage cannot be clarified, legal conditions fail, or data are unnecessary for the feature, valid outcomes include **rejecting, switching vendors, narrowing data, or not building the feature**.

### 27.3. Never Substitute Risk Scores for Legal Rules

Do not use rules like “score under 10 automatically permits children's data or cross-border transfers.” Scores support **prioritization and tiering**, not waiving obligations.

## 28. Post-Release Monitoring

### 28.1. Integrations Are Evolving Relationships

Even if initially compliant, these changes create risk:

- Adding fields to learner domain objects.
- Switching AI models/providers or “data retention” settings.
- SDK updates collecting extra events/identifiers.
- Vendors adding subprocessors, regions, or logging.
- Expanding integrations to new learner groups or children.
- Product shifting purpose from recommendations to scoring.
- Enabling marketing/analytics inside the same SDK.
- Altering terms, contracts, recipients, or defaults.
- Changes in rights/choices or legal requirements.
- Extending retention or adding derived data.

### 28.2. Review Triggers

Changes in **data category, purpose, recipient, subprocessor, storage location, retention, AI feature, rights handling, or scale/risk** should trigger proportionate review **before the new flow runs**.

### 28.3. Risk-Based Runtime Observation

Monitor for:

- New egress destinations.
- Payload field drift and unexpected size spikes.
- Unexpected request frequencies.
- Data sent prior to applicable choices/conditions.
- 4xx/5xx retries logging sensitive payloads.
- Outbound paths lacking purpose/tenant context.
- Vendor settings diverging from approved versions.
- Support accounts or credentials remaining active past expiration.
- Rights or jobs failing to stop after status changes.

You do not need to log **full personal contents** in monitoring tools to catch drift; prefer schemas, metadata, event IDs, and data-minimized evidence.

## 29. Handling Third-Party Incidents

### 29.1. When Incorrect Data Are Sent

Example: a new build accidentally transmits emails and quiz answers to an AI vendor instead of only learning topics.

Determine:

1. Is the flow still running; where must it stop?
2. Which data, how many individuals, what subject categories, timeframe, and recipients?
3. Are copies sitting in queues, logs, retries, support systems, or subprocessors?
4. How has the vendor used, stored, or forwarded them?
5. Are statutory/contractual incident, notification, or rights duties triggered?
6. What impact-limiting, deletion/restriction, and verification measures are feasible?
7. How must tests, policies, code, and release processes be updated?

**Never create “retroactive approval” to treat an erroneous transmission as authorized.** Incidents that occurred must be logged and handled under proper procedures.

### 29.2. Incident Notification Is Not Just “Will Notify Promptly”

Agreements need contacts, channels, required details, investigation cooperation, and statutory alignments. Actual notification timing and contents must follow **applicable obligations**, not a single arbitrary number across all parties.

### 29.3. Verify Vendor Investigation Capability

If there is no way to determine which logs hold payloads, which subprocessors received them, retention windows, and deletion status, remediation will be severely hampered. Evaluate this **before integration**, not during an incident.

## 30. Retention, Deletion, and Offboarding Lifecycle

### 30.1. Data May Span Multiple Layers

| Location | Governance Focus |
| --- | --- |
| Platform source | Purpose, retention, rights, and onward sync. |
| Temporary requests/queues | TTL, retries, dead-letter queues, error copies. |
| Vendor primary storage | Purpose, access, retention, and deletion. |
| Vendor logs/traces | Metadata or prompts, TTL, support access. |
| Backups/snapshots | Retention cycle and restore conditions. |
| Subprocessors | Flow-down duties, copies, and verification. |
| Outputs/embeddings | Derived data, linkability, and rights. |
| Audit/contracts | Minimal evidence, viewer permissions, separate retention. |

### 30.2. Offboarding Is More Than Deleting an API Key

When ending an integration:

1. Halt new requests, schedulers, webhooks, and pending jobs.
2. Revoke keys, tokens, support accounts, and dashboard access.
3. Inventory sent data, vendor storage locations, and derived data.
4. Execute return/deletion/restriction workflows per role, contract, and law.
5. Request appropriate evidence and inspect unaddressed items.
6. Check backups, logs, subprocessors, and restore conditions.
7. Test calls to old endpoints to confirm access is gone.
8. Close records with owners and deadlines for any residual items.

**An email stating “data deleted” must be interpreted within its specific scope**—it does not prove caches, backups, or models have forgotten everything.

### 30.3. Do Not Accidentally Purge Valid Retention Evidence

Certain processing, billing, or incident records may need to be retained under applicable conditions. Distinguish **source copies whose purpose ended**, **scoped retention evidence**, and **derived data**.

## 31. End-to-End Scenario: Integrating AI Learning Recommendations

### 31.1. Initial Proposal

A platform serves multiple enterprises alongside some programs for younger learners. The product team wants external AI to:

- Recommend personalized courses.
- Summarize submitted assignments.
- Flag learners “at risk of dropping out.”
- Send engagement reports to enterprise managers.

Backend engineers propose sending an entire `learner_profile` object containing name, email, age, department, per-video progress, grades, assignment text, and attachments. The vendor notes prompts may be retained for abuse monitoring and involves multiple subprocessors. The team plans a single “I agree to AI” checkbox.

### 31.2. Splitting into Separate Activities

| Activity | Purpose and Impact | Assessment Direction |
| --- | --- | --- |
| Topic-based recommendations | Achievable with minimal data. | Prefer minimal topics; assess conditions and vendor. |
| Assignment summarization | Free text may contain sensitive/third-party data. | Separate scope, minimization, and content controls. |
| Dropout risk prediction | Creates individual-linked inferred data. | Assess quality, rights, and impact; PIA/DPIA where appropriate. |
| Enterprise manager reporting | Distinct recipient and purpose from learning support. | Check basis, aggregation level, rights, and workplace surveillance risk. |

Do not merge four activities into one “improve experience” purpose, one checkbox, or one data contract.

### 31.3. Questions That Must Be Answered

1. Which learners will actually use the feature? Are children or employees involved?
2. What are the organization–vendor–enterprise customer roles for each purpose?
3. Can recommendations work without names, emails, assignments, or age?
4. Does the vendor retain data, train on them, allow staff viewing, or share onward?
5. Which subprocessors and processing regions receive data?
6. Are inferred data attached to profiles and sent to HR?
7. How do notices, legal bases, and learner choices/rights apply?
8. When a user changes preferences, how are already-queued jobs handled?
9. Can prompts, outputs, logs, and embeddings be deleted when conditions require?
10. If the vendor returns bad outputs or leaks another tenant's data, who handles it?
11. Can synthetic data evaluate quality before production?
12. What conditions require halting or blocking release of the integration?

### 31.4. Option A — Pilot Without Real Personal Data

- Generate synthetic learning topic lists and test accounts.
- Evaluate recommendation quality, latency, and output structure.
- Block sending real emails, files, lesson histories, and identifiers.
- Test SDK/network/egress and error branches.
- Vet the vendor, reuse terms, subprocessors, and retention.
- Keep risk prediction and HR reporting disabled.

This helps the team understand the product **before deciding whether real data processing is even needed**.

### 31.5. Option B — Narrow-Scoped Integration, When Conditions Are Met

Assuming assessment supports proceeding with recommendations from **actively user-selected topics** under proper conditions:

- Dedicated purpose ID for course recommendations.
- Inputs limited to topics and minimal technical metadata when needed.
- Never send emails, names, assignment contents, or employee rosters.
- Block cross-tenant queries and out-of-scope file transmission.
- Enforce data contracts, source policies, and adapter controls.
- Establish contractual terms on vendor usage, logs, and subprocessors.
- Design notices/choices and rights per applicable law.
- Maintain live tests, kill switches, retention, and offboarding.
- Periodically re-review on new models, subprocessors, or data types.

**Less data does not make an activity lawful by itself**, but reduces exposure and risk once valid conditions exist.

### 31.6. Option C — Hold or Reject

If the vendor fails to clarify proprietary prompt reuse, cannot constrain recipients, or the system cannot proportionately fulfill rights and retention duties, **do not feed real user data into the integration**. Seek another vendor, change computation approaches, narrow scope, or drop the feature.

### 31.7. One Month Later: SDK Update

A new SDK version begins sending `device_id` and page-view events on app startup. Even though the team did not edit microcopy, **the data flow has changed**.

Halt/block out-of-scope flows and re-check the SDK, purposes, conditions, notices, recipients, and release gate—never say “last month's vendor review still covers it.”

### 31.8. When a User Requests Deletion

Distinguish data at the platform, transmitted requests, prompts/logs, embeddings/outputs, vendor/subprocessor data, and copies at customer tenants. Handle per **applicable rights, legal bases, and exceptions**—never announce “deleted” after clearing only one local table.

## 32. Additional Scenarios to Consider

### 32.1. Learning Video Services and CDNs

Video vendors may observe IPs, watch times, account IDs, or streaming histories. Assess data needed for playback, logs, CDN nodes, auxiliary analytics, and potential advertising reuse.

### 32.2. Enterprise SSO Integrations

Federated login may send/receive emails, names, employee IDs, groups, and org details. Do not store every IdP claim long-term by default; check **allowlists, change synchronization, account deletion, user rights, and tenant isolation**.

### 32.3. Credential Verification Services

You may only need to verify “valid certificate” instead of sharing the **entire learning history**. Check signed/minimal verification outputs, retention, and access permissions.

### 32.4. Automated Essay Grading

Proposed transmission of full free-form essays to a vendor for grading. Check accuracy, explainability, learner impact, third-party data, rights, reuse purposes, and deep impact assessment where needed.

### 32.5. APM Tools Logging Application Errors

If APM is added solely to measure response latency yet the agent logs **request bodies containing learner profiles**, that exceeds need. Test live payloads, mask fields, and restrict logging.

### 32.6. Staff Using Personal AI Accounts

An employee pasting real logs into an unassessed AI tool may have created an **ungoverned data flow**. Stop ongoing use, identify affected data/recipients, assess as an incident, and provide safer tools—never backfill a record as “pre-approved.”

### 32.7. Multi-Entity / Partner Platforms

Sharing across subsidiaries, academic partners, and customers can involve differing roles. **Being intra-group does not exempt data assessments** when the purpose decision-maker or legal recipient changes.

### 32.8. Vendor Emergency Support

JIT/break-glass access may be granted under designed conditions, yet **emergency access must never become blanket profile reading**. Enforce expiry, scope, identity, monitoring, and revocation while observing privacy duties.

## 33. Integration Governance Quality Metrics

| Metric | What It Detects | Limitation |
| --- | --- | --- |
| Unowned vendors/SDKs receiving personal data. | Shadow integrations. | A complete registry alone does not prove runtime flows match. |
| % integrations with verified purpose and data map. | Pre-release review health. | Docs may go stale after SDK updates. |
| Out-of-allowlist endpoints/recipients. | Out-of-scope data flows. | Distinguish valid infra domains from new recipients. |
| Schema drift or newly added fields. | Excess data transmission risk. | Every change needs content review, not just counts. |
| Vendors with unclear proprietary prompt reuse. | Missing conditions/transparency. | Never judge solely from marketing copy. |
| Integrations lacking DSAR/deletion plans. | Unmanaged copy risk. | Execution capability must be tested. |
| Unreviewed subprocessor changes. | Changed data flows or obligations. | Varies by legal/contractual conditions and roles. |
| Builds sending data prior to required conditions. | Processing timing defects. | Assess per applicable law and actual data types. |
| Offboardings with lingering tokens/jobs/data. | Residual access risk. | Do not rely solely on ticket status. |
| Vendor incident handling time. | Coordination effectiveness. | Do not optimize speed by skipping analysis. |
| Vendor reviews updated on purpose changes. | Change management health. | Reviews must be substantive, not date bumps. |

**Do not optimize for “100% fast vendor approvals”** by auto-approving incomplete files. Effectiveness means sound decisions, clear boundaries, and working controls.

## 34. Pre-Integration and Post-Change Test Suite

| Test | Expected Result |
| --- | --- |
| SDK installed but feature disabled. | No data transmitted outside defined conditions. |
| User does not opt into optional feature where applicable. | Choice-dependent flows do not execute. |
| API payload adds `email` due to schema update. | Allowlist blocks it; drift detected. |
| Request from tenant A references tenant B resource. | Rejected before transmission. |
| Assignment file contains third-party content. | Minimization and appropriate processing scope applied. |
| AI retrieval returns docs from another class. | Excluded from prompt/output for caller. |
| Client self-sends `approved=true`. | Backend ignores/distrusts it. |
| Vendor endpoint URL changes. | Blocked from transmitting to unassessed destination. |
| Vendor output contains unexpected sensitive IDs. | Blocked/quarantined or routed for review. |
| SDK/proxy logs contain tokens, prompts, or emails. | Detected and fixed; failing scope not released. |
| Synthetic test fixtures used. | No real data needed for initial testing. |
| Real data used for conditional pilot. | Only with authority, met conditions, and verified scope. |
| Vendor announces new subprocessor. | Triggers review per applicable agreement/law. |
| Contract expires while API key still works. | Kill switch/authorization blocks calls. |
| Job enqueued before user changed preference. | Current state rechecked at execution where needed. |
| Vendor times out and requests retry. | No payload leakage; retries respect TTL/scope. |
| Learner account deletion. | Workflow covers source, vendor, logs, outputs, and valid exceptions. |
| Offboarding complete yet token still authenticates. | Do not mark closed; revoke and retest. |
| Backup restore reverts old config. | Current policies/revocations re-applied. |
| Impact report ticked “N/A” only. | Scoped justification and evidence required; never auto-skipped. |
| SDK update adds ad attribution. | Triggers new purpose and data assessment. |
| Wrong data transmitted to out-of-scope vendor. | Halt further sends; investigate and handle incident/rights. |

### 34.1. Tests Must Cover the Full Pipeline

An HTTP 200 or polished UI **does not prove** compliant purpose handling. Combine contract, dataflow, network, SDK, backend, rights, log, retention, and halt/deletion checks.

### 34.2. Avoid Real Personal Data in Tests When Unnecessary

Prefer synthetic test fixtures. If a special test requires personal data, assess basis, necessity, scope, environment, and applicable conditions—never open production access just because “QA wants real examples.”

## 35. Common Mistakes and Misconceptions

| Misconception | Why It Falls Short | Remediation |
| --- | --- | --- |
| “Reputable vendor means privacy is handled.” | Reputation does not define this integration's purpose, roles, or dataflow. | Assess exact service and scope. |
| “An ISO/SOC report finishes the review.” | Reports are scoped and security-focused. | Read scope; add privacy/technical review. |
| “Just an API call, no storage.” | Vendors may retain logs, caches, backups, or outputs. | Map the entire lifecycle and subprocessors. |
| “TLS makes sharing lawful.” | Security does not replace legal basis/purpose. | Assess legal conditions and minimization separately. |
| “A DPA allows any payload.” | Contracts do not replace purpose limits or schemas. | Bind contracts to purposes and data contracts. |
| “PoCs skip review.” | PoCs with real data still process personal data. | Use synthetic data or review beforehand. |
| “Dropping names equals anonymization.” | IDs, rare attributes, and joinable sources re-identify. | Assess actual re-identification risk. |
| “One AI checkbox covers every purpose.” | Recommendations, grading, HR, and marketing differ. | Separate purposes, bases, and rights. |
| “SDK collects nothing until Submit is clicked.” | May auto-run on screen open. | Run network tests and control initialization timing. |
| “Vendor claims EU region, so no other checks needed.” | Support/logs/backups/subprocessors may be elsewhere. | Map dataflows and contextual transfer duties. |
| “Vendor is a processor because it says so.” | Roles depend on actual activities and law. | Analyze each purpose. |
| “AI outputs aren't personal data.” | Individual-linked labels/embeddings can be personal data. | Govern outputs and rights. |
| “30-day prompt retention is short, so always allowed.” | Retention needs specific purpose/basis and data assessment. | Check necessity, contracts, rights, and law. |
| “Vendor approved means all SDK versions are fine.” | Versions can alter fields, endpoints, subprocessors. | Set change triggers and retest. |
| “Disabling the integration deletes vendor data.” | Stopping sends does not purge old copies. | Execute offboarding and gather evidence. |
| “Forms never contain third parties.” | Free-form files can include others' data. | Restrict, guide, and inspect content. |
| “Legal reviewed the contract so code matches.” | APIs/SDKs can send beyond the agreement. | Test payloads, egress, and outputs. |
| “Unsure what vendor keeps, let's enable first.” | Leaves lifecycle, rights, and incidents ungoverned. | Pause, clarify, switch vendors or redesign. |

## 36. Self-Check Questions

**Question 1.** Why must privacy review start before an SDK or API receives real user data?

**Hint:** Once sent, data can generate hard-to-retract logs, copies, and downstream uses; purposes, conditions, and controls must be set upfront.

**Question 2.** If a vendor holds a security audit report, can we skip analyzing processing legal bases?

**Hint:** No. Security and privacy have different focuses; certifications do not establish purposes or legal bases.

**Question 3.** What benefit does using synthetic data in a PoC provide?

**Hint:** Validates APIs, feature quality, and architecture without sharing real user profiles.

**Question 4.** A vendor claims to be a processor yet may use prompts to train its own product. What must be examined?

**Hint:** Actual roles and purposes, reuse conditions, recipients, contracts, and applicable duties.

**Question 5.** Why does omitting emails from prompts not make the data anonymous?

**Hint:** Metadata, IDs, rare topics, and other sources can allow linking back to the individual.

**Question 6.** An SDK sends device IDs on app open. What problem arises if the notice sits at the bottom of a form?

**Hint:** Collection already occurred beforehand; inspect conditions, timing, and initialization config.

**Question 7.** A learner uploads a file containing classmates' details; does the uploader's checkbox cover everyone's rights?

**Hint:** No. The uploader lacks automatic authority for every individual; assess source, minimization, and duties.

**Question 8.** Why ask about subprocessors once the primary vendor is approved?

**Hint:** Subprocessors may receive or access data, altering processing locations and lifecycle terms.

**Question 9.** Does selecting a region in config prove all data are processed solely there?

**Hint:** No. Check logs, support, backups, subprocessors, and remote access permissions.

**Question 10.** Can one “AI” checkbox cover course recommendations, grading, dropout prediction, and HR reporting?

**Hint:** Purposes, data, impacts, rights, and bases must be separated; one blanket option may be invalid.

**Question 11.** If the PEP returns allow but the serializer sends the entire user object, where is the defect?

**Hint:** Failure to enforce data contracts and minimization at egress, plus missing payload validation.

**Question 12.** Why is `consent=true` from a client insufficient to authorize sending to a vendor?

**Hint:** Requires a trusted source, purpose scope, authorized actor, current status, and real conditions.

**Question 13.** Prior to release, must we know how long the vendor keeps prompts and how deletion works?

**Hint:** Yes, where relevant; lifecycle, rights, and contracts must be clear. Never promise total erasure unverified.

**Question 14.** When should a team stop rather than force-completing a checklist?

**Hint:** Missing valid purpose/basis, unknown data destinations, out-of-scope vendor reuse, or uncontrollable impact.

**Question 15.** The vendor updates the SDK to add advertising attribution. Is re-assessment needed?

**Hint:** It may introduce new purposes, data types, or recipients; verify conditions and flows before enabling.

**Question 16.** A vendor contract ended, yet its token still works. Is offboarding complete?

**Hint:** No; revoke real permissions, jobs, and copies, then verify.

**Question 17.** Why do AI results labeling individuals belong in a privacy review?

**Hint:** Inferred data can be linkable, impact learners, contain errors, and carry separate rights/retention.

**Question 18.** A job enqueued while a feature was enabled executes after the user changes preferences. What should happen?

**Hint:** Recheck current state at execution within required scope rather than relying on stale decisions.

**Question 19.** Why must privacy reviews inspect logs, backups, and support tickets?

**Hint:** They can retain real data copies with different recipients, permissions, and retention limits.

**Question 20.** How do you verify an integration does not transmit emails?

**Hint:** Run test payloads, inspect network/SDK/proxy/logs across branches, and enforce allowlists.

## 37. Pre-Integration Privacy Assessment Checklist

### A. Need and Scope

- [ ] Feature, purpose, and real benefit defined—not just “convenient service.”
- [ ] Alternatives evaluated: no integration, internal processing, or synthetic/aggregated/minimal-field data.
- [ ] Integration type identified: SDK, API, webhook, AI, hosting, support, or BI.
- [ ] Sender, vendor, legal entity, accountable owners, and onward recipients identified.
- [ ] Data types, sources, subject groups, sensitivity, and third-party presence described.
- [ ] Checked whether free-form inputs may contain out-of-schema information.
- [ ] Outputs, embeddings, inferred labels, and onward uses identified.
- [ ] Business, technical, privacy, and vendor management owners assigned.

### B. Obligations, Rights, and Impact

- [ ] Role analysis performed per activity under applicable law.
- [ ] Purpose and legal basis/conditions established for the proposed flow.
- [ ] Purpose-scoped notices and choices/rights designed for proper timing and scope.
- [ ] Consent/Terms/DPA not treated as blanket permission for any data processing.
- [ ] Children's, employee, third-party, and sensitive data considered.
- [ ] PIA/DPIA or equivalent assessed when law or risk requires.
- [ ] Access/rectification/erasure/restriction/objection/withdrawal rights evaluated as appropriate.
- [ ] Rights and incident coordination channels with vendor established.
- [ ] Existing data not reused for new purposes merely because available.
- [ ] If major legal points remain unclear, real out-of-scope data flows kept off.

### C. Vendor, Contracts, and Locations

- [ ] Appropriate contracts/agreements, purpose limits, and onward-use restrictions reviewed.
- [ ] Subprocessors, onward recipients, and change mechanisms identified.
- [ ] Storage, processing, backup, support, and remote access locations examined.
- [ ] Cross-jurisdictional data transfer conditions evaluated where relevant.
- [ ] Security reports read within exact scope; logos not treated as sole proof.
- [ ] Retention/deletion/return and termination terms established.
- [ ] Vendor notification, incident cooperation, and handling contacts defined.
- [ ] Re-assessment triggers set for vendor terms, location, or subprocessor changes.

### D. Technical and Testing

- [ ] Dataflow covers requests, responses, SDKs, logs, caches, queues, backups, outputs, and vendor.
- [ ] Payloads enforce field allowlists and tenant/purpose gates.
- [ ] Credentials, emails, submissions, or out-of-scope info never transmitted.
- [ ] Minimal egress controls and API key/permission scoping applied where suitable.
- [ ] Synthetic data tests executed prior to any real-data pilot.
- [ ] SDK initialization, network, headers/queries/bodies, and error paths tested.
- [ ] Behavior tested when users leave features off or change choices where applicable.
- [ ] Retries, queues, stale permissions, and vendor timeouts tested.
- [ ] Logs/proxies/APM/support checked to avoid redundant data copies.
- [ ] Per-tenant AI retrieval and output controls tested where applicable.
- [ ] Kill switch, drift detection, and unmet-condition blocks implemented.
- [ ] Technical decisions never trust client-asserted `approved` flags.
- [ ] Release decision issued with exact scope, version, and verified evidence.

### E. Operations and Offboarding

- [ ] Review triggers set for data, purpose, model, SDK, vendor, or region changes.
- [ ] Schema/payload/recipient drift monitored without over-logging personal contents.
- [ ] Periodic reviews scheduled proportionate to risk and reality.
- [ ] Response plan ready for misdirected data or vendor incidents.
- [ ] Capability to halt requests, webhooks, schedulers, and pending jobs.
- [ ] Capability to revoke tokens, service accounts, support access, and endpoints.
- [ ] Inventory maintained of sent data, outputs, logs, caches, backups, subprocessors.
- [ ] Copy handling/deletion/return, evidence, and residual tracking planned.
- [ ] Total deletion never claimed solely from a generic vendor statement.
- [ ] Assessment records and evidence secured with dedicated retention limits.
- [ ] Any past deviations handled transparently, never retroactively approved.
- [ ] New deployments do not reuse old approvals when scope shifts.

This checklist helps govern third-party selection and integration, **yet does not by itself prove all legal duties are satisfied or zero privacy risk remains**.

## 38. Conclusion

**Pre-integration privacy assessment** brings the question “should data go to this party?” to **design time**, rather than asking “does the API work yet?” after real data have already left. A sound integration has a **specific purpose, minimal data, clear party roles, assessed processing conditions, controlled contracts and recipients, operational rights support, defined retention/deletion, and technical verification on live flows**.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, vendor evaluation cannot be separated from Privacy by Design, purpose limitation, collection minimization, transparent notice, subject rights, sharing controls, and impact assessments. **Approval is not the finish line**: SDKs, models, subprocessors, contracts, and data flows change; organizations must keep monitoring, halt when conditions lapse, and offboard with evidence.

**Before adding an SDK, sending the first request, or granting vendor access, ask: “What data does this party truly need, for what purpose, who else receives or reuses them, which rights and obligations apply, and how will we prove data stayed within scope and were halted or handled when required?”**
