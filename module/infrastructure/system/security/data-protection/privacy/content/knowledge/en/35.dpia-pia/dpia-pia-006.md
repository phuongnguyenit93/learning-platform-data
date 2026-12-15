# Identifying Mitigation Measures

## 1. Lesson Objectives and Role in DPIA/PIA

After this lesson, learners will be able to:

- Translate **identified privacy risks** into concrete mitigation measures with accountable owners and verification criteria.
- Distinguish initial risk, residual risk, root cause, impact pathway, and consequences for **individuals' rights, freedoms, and interests**.
- Prioritize changes in **processing purpose and data design** before merely adding security tools.
- Select appropriate controls for each stage: collection, use, access, sharing, retention, deletion, and fulfilling data subject rights.
- Evaluate whether a safeguard genuinely lowers likelihood, reduces severity, or merely creates an illusion of safety.
- Build an implementation plan, measure effectiveness, assess residual risk, and decide whether to deploy, redesign, or escalate for review.
- Organize re-review cycles when purposes, technology, user groups, data, or processors change.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the goal is protecting privacy across the entire personal data lifecycle: **purpose specification**, **collection minimization**, **transparent notice**, **data subject rights**, **Privacy by Design**, **sharing**, **retention**, **deletion**, and **privacy impact assessment**. In the **DPIA and PIA** chapter, identifying mitigation measures is the step that turns analysis into actionable, verifiable changes.

**DPIA** (*Data Protection Impact Assessment*) and **PIA** (*Privacy Impact Assessment*) are structured approaches to evaluate how data processing activities affect privacy. Scope, naming, mandatory triggers, and statutory procedures vary by country and activity. This lesson focuses on **technical and governance methodology**, without setting a single universal form or legal threshold.

> **Core principle:** a DPIA/PIA that merely states "high risk" without specifying **what to fix, who fixes it, how to test it, and what risks remain** has not yet made the product safer.

## 2. What Is a Mitigation Measure?

A **privacy risk mitigation measure** is a change in design, technology, organization, or process that lowers the likelihood or adverse consequence of a personal data processing activity. It must tie to a **specific risk** and have feasible evidence for evaluation.

For example, an app wants to measure search page effectiveness:

- Risk: raw search history can reveal health conditions, personal interests, or a linkable identity.
- Mitigation at purpose: count searches and bucket result counts only.
- Mitigation at collection: drop `query_text`, full URL, and unnecessary user IDs from analytics schemas.
- Mitigation in operations: collector rejects properties outside an allowlist; inspect network payloads; limit raw event retention.
- Residual risk: inference may still be possible from very small cohorts, event timestamps, or network metadata. Assess and adjust further.

A single line stating **"encrypt data"** is insufficient when the risk is **over-collection**, **off-purpose tracking**, **lack of choice**, **unfair inference**, or **inability to delete data sent to partners**.

### 2.1. Four Risk Treatment Directions

| Direction | Meaning | Example |
| --- | --- | --- |
| **Avoid risk** | Drop an unnecessary risky purpose, data item, or activity. | Do not record continuous audio to count lesson opens. |
| **Reduce risk** | Modify processing to limit likelihood or harm severity. | Collect duration buckets only, restrict access by task. |
| **Allocate duties/conditions with stakeholders** | Use contracts, vendor controls, response roles; helps manage part of the risk. | Bind vendors not to reuse data for other purposes and provide deletion mechanisms. |
| **Accept residual risk** | Authorized party accepts remaining risk after evaluation. | Accept minor statistical margin in aggregated metrics after testing. |

**Data protection accountability cannot be transferred completely via contract alone.** And **"risk acceptance" must never be used to legitimize processing that fails mandatory conditions under applicable law or policy.** When valid processing conditions are absent or impacts cannot be lowered to an acceptable level, change or halt the activity.

## 3. Starting from Harm to People

In security assessments, organizations often ask "could the system lose data, money, or reputation?" A DPIA/PIA must add the question **"what consequences could the person whose data is processed suffer?"**.

| Technical/Process Risk | Potential Privacy Consequence |
| --- | --- |
| Cross-tenant API read | A stranger views an individual's profile, relationships, or contact details. |
| Health data exposure | Stigma, embarrassment, discrimination, loss of trust, or risk of targeting. |
| Persistent cross-service device ID | Behavioral tracking and profiling beyond user expectations. |
| Flawed inference model | Users misclassified or treated adversely based on inaccurate info. |
| Unable to delete data at partner | Data persists and continues to be used after the purpose ends. |
| Lack of alternative to biometrics | People unable or unwilling to use biometrics are blocked from accessing service. |
| Unbounded processing of children's data | Sensitive records follow children for years and impair autonomy. |
| Exposure of aid recipients' identities | Causes safety threats, intrusion into private life, or exposure of sensitive ties. |

A security measure can lower breach risk without addressing **fairness**, **autonomy**, **transparency**, **accessibility**, or **proportionality**. Therefore, each risk must be framed by harm to people.

### 3.1. Risk Statement Formula

Use the template:

> When **[cause/condition]**, **[processing path or event]** can affect **[affected data/group]**, causing **[real-world consequence for individuals]**.

Example:

> When the app sends full URLs to a third-party analytics system, query parameters may contain health topics or access tokens. This can allow recipients outside the original purpose to infer health status or access user accounts.

Writing "Risk of data breach" is too vague: designers struggle to tell which field to strip, which path to block, and how to measure success.

## 4. Workflow for Turning Risks into Mitigation Measures

~~~mermaid
flowchart TD
    A["Purpose and data flow map"] --> B["Describe risks to individuals"]
    B --> C["Assess initial risk level"]
    C --> D{"Can processing need be eliminated?"}
    D -->|"Yes"| E["Drop field / remove flow / redesign"]
    D -->|"No"| F["Select technical and organizational measures"]
    E --> G["Assign owner, verification criteria, deadline"]
    F --> G
    G --> H["Implement and test"]
    H --> I["Assess residual risk"]
    I --> J{"Conditions and acceptance level met?"}
    J -->|"No"| K["Redesign / escalate / pause"]
    K --> D
    J -->|"Yes"| L["Reasoned approval and ongoing monitoring"]
~~~

Every measure should trace from **risk source** to **design change** and finally **verification evidence**. Do not rate residual risk lower merely because "a plan exists": separate **implemented**, **tested**, **pending**, and **proposed only**.

### 4.1. Risk-to-Measure Linking Template

| Field | Question |
| --- | --- |
| Risk ID | Under which ID is this risk tracked? |
| Data flow/asset | Where does data travel from and to, through which services and recipients? |
| Data subject group | Who is affected; are children/vulnerable groups involved? |
| Harm | If the scenario occurs, what is the consequence to them? |
| Cause | Overly broad permissions, open schema, indefinite retention, vague purpose...? |
| Initial risk | Severity and likelihood prior to new measures. |
| Mitigation option | Changes required and why they work. |
| Owner | Who implements, who verifies effectiveness, who accepts residual risk? |
| Evidence | Tests, configs, audit logs, decision docs, vendor review results. |
| Residual risk | What can still happen after proven safeguards? |
| Status | Proposed / in progress / verified / needs fix / closed. |

## 5. Identifying Root Causes to Choose the Right Measures

Sometimes the same symptom stems from different root causes.

| Symptom | Possible Root Cause | Corresponding Measure |
| --- | --- | --- |
| Partner receives overly full profile | Producer emits entire internal entity | Purpose-scoped projection and schema; send only needed fields. |
| User sees another tenant's data | Missing object-level authorization | Server-side actor–action–resource–tenant checks; negative tests. |
| Deletion request incomplete | Uninventoried caches, queues, backups, and recipients | Data inventory, deletion workflow, reconciliation, and completion evidence. |
| System holds sensitive search data | SDK auto-captures full URL or query | Route templates, disable auto-capture, collector allowlist. |
| Users do not understand tracking | Vague notice, ineffective choices | Purpose-based descriptions, enforceable choice controls, state tests. |
| Children misidentified | Matching model unsuited to context | Group-level quality evaluation, re-verification workflow, alternative choice. |
| Unauthorized access detected too late | Missing audit on sensitive access paths | Add business events, check log coverage, alert on anomalous access. |

For instance, if unneeded data is sitting in the system, **better encryption** does not fix the root cause. **Removing data from the collection flow** and purging legacy copies often reduces multiple risks at once.

## 6. Prioritize Mitigating Right at Design

Choose solutions at layers that reduce risk inherently, before looking solely at mitigating aftermath.

### 6.1. Order of Questions

1. **Is this processing activity needed?** Can the goal be met without personal data or sensitive data?
2. **Can scope be reduced?** Reduce fields, subject count, duration, precision, frequency, recipients, or geography?
3. **Can it run at source or on-device?** Must raw data travel to servers or partners?
4. **Can statistics or minimal results suffice?** Instead of receiving full raw data?
5. **Can purposes or recipients be separated?** Prevent support data from serving ads or unrelated analytics.
6. **How are access, sharing, retention, and deletion controlled?**
7. **How is effectiveness proven?** Automated tests, payload checks, audits, reports, and drills.

### 6.2. Comparing Three Options

An app wants to know whether users completed a physical exercise:

| Design | Data | Preliminary Assessment |
| --- | --- | --- |
| A. Record video, retain continuous footage, and run facial recognition | Video, biometric templates, activity history | Huge data volume, high impact scope; must prove necessity. |
| B. Process video ephemerally on-device, send completion flag only | Transient local data, completion flag | Can reduce data sent to server; still assess camera permissions and device risks. |
| C. User taps confirm completion | Completion status | Minimal intrusion; whether accuracy suffices depends on the business question. |

If Option C satisfies the goal, picking C can be more effective than layering controls over Option A's video store. If movement quality must be measured for specialized needs, Option B may fit yet requires evaluating algorithm quality, usability, and processing conditions.

## 7. Measures for Purpose and Necessity

A DPIA/PIA must specify measures addressing risks of **off-purpose or disproportionate data processing**.

| Risk | Measure | Verification Evidence |
| --- | --- | --- |
| Vague purpose | Write purpose statement specifying outputs, data scope, users, and processing bounds. | Reviewed product/privacy docs; requirement-to-field mapping. |
| Reusing data for new purpose | Purpose review, separate services/destinations, no automatic historical backfill. | Data-flow diff, policy, destination list, and test results. |
| Over-collection | Drop fields or switch to aggregated outputs; enforce schema allowlists. | Actual payloads, schema diff, tests rejecting disallowed fields. |
| Continuous capture when event-based suffices | Switch to on-demand capture, cap frequency and duration. | Sensor/SDK configs, traffic and stored-data checks. |
| Unintended sensitive inference | Restrict input features, model types, or purpose bindings. | Model review, feature inventory, and output tests. |
| Auxiliary data leaking into telemetry | Configure SDK, disable auto-capture, strip URLs and errors. | Network traffic inspection, event schemas, synthetic-data tests. |

**Purposes must be described and enforced at the proper level.** A purpose code in a log means little if the service still lets clients call endpoints returning out-of-scope data.

## 8. Measures for Transparency and Autonomy

Risks such as **users not knowing how data is processed**, **lacking practical choice**, or **opting out yet the system still collects** are usually not solved by encryption.

### 8.1. Applicable Measures

- Write notices by **purpose and context**, clear and suited to the user group; explain sources, fields, recipients, retention, and rights.
- Surface notices at **the point where users make decisions**, not buried solely in hard-to-find documents.
- Design consent, refusal, change, or withdrawal mechanisms **where applicable regulations and processing bases require them**, and check that state at actual processing points.
- Do not initialize SDKs or sharing flows requiring extra conditions before those conditions are confirmed.
- Provide **less intrusive alternatives** where appropriate, e.g., access codes instead of biometrics.
- Maintain identity verification and workflows fulfilling data subject rights without exposing others' information.
- Test the full UI → API → queue → vendor path when choices change, including events already queued.

### 8.2. Testing Choice Mechanisms

| Scenario | Outcome to Verify |
| --- | --- |
| No state yet for consent-dependent purpose | Zero tracking or processing actions occur for unpermitted purposes. |
| User declines | No events emitted, no tracking IDs generated beyond permitted scope. |
| User permits | Activates only the declared purpose and fields. |
| Revoked after SDK already ran | Halts further processing, handles pending queues/IDs and prior data per applicable duties. |
| Device switch or another account login | Does not misapply choices across users or sessions. |
| Children / legal representatives | Representation conditions and age/context rules verified under applicable regulations. |

Do not assume **every processing activity must rely on consent**, or that consent suffices for every purpose. Processing bases and conditions must follow applicable law, data categories, and specific context.

## 9. Measures for Access Control and Data Security

When risks stem from **unauthorized access, leakage, corruption, or data loss**, security measures are an essential DPIA/PIA component.

| Control | Risk Reduced | Caveats to Note |
| --- | --- | --- |
| Strong authentication and workload identity | Impersonated accounts/apps | Authentication alone verifies neither purpose nor record ownership. |
| RBAC/ABAC and resource-level authorization | Wrong role, tenant, or user access | Enforce at the data-owning service, not just the UI. |
| Environment and tenant isolation | Single incident affecting broad data | Check backups, analytics, exports, and background jobs too. |
| API projection and field-level authorization | Returning excess info in responses | Never serialize entire database entities. |
| Encryption in transit and at rest | Eavesdropping or stolen storage media | Authorized decryptors can still read plaintext. |
| KMS/HSM key management | Compromised or misused key material | Restrict decrypt rights; establish rotation and revocation workflows. |
| Rate limits and export limits | Easy bulk extraction | Does not replace per-resource authorization checks. |
| Access audit logs | Hard to detect/investigate abuse | Log minimal metadata only, protect, and set retention. |
| Secure SDLC, testing, and patch management | Long-lived code and config flaws | Assign owners; tests must cover concrete risks. |

### 9.1. Avoiding "Securitizing" Every Privacy Issue

Distinguish:

- **Security:** an unauthorized employee is blocked from reading medical charts.
- **Purpose limitation:** even authorized staff use data only for permitted tasks.
- **Data minimization:** support screens do not need entire medical histories.
- **Transparency:** users are properly informed of processing activities.
- **Rights:** users can exercise valid requests over their data.

A system with strong cryptography that collects excessively, stores indefinitely, and shares off-purpose can still pose substantial privacy risks.

## 10. Measures in Retention, Deletion, and Rights Fulfillment

### 10.1. Differentiating Duration by Data and Purpose

| Issue | Measure to Define | Evidence |
| --- | --- | --- |
| Raw data retained indefinitely | Purpose-based retention and end-of-processing triggers, proper TTLs. | Retention policy, deletion jobs, and sample audits. |
| Copies across multiple systems | Data inventory, lineage, and recipient map. | Source–destination inventory, reconciliation results. |
| Backups retaining deleted data | Copy retention/purge schedules, restore controls, and post-recovery workflows. | Restore tests and deletion-state handling. |
| Replay from queues | Limit retention/replay, re-check conditions before processing. | Replay tests after deletion requests or permission changes. |
| Unable to locate an individual's data | Controlled ID mapping design and request-handling workflow. | End-to-end rights tests, progress audits. |
| Partner unable to delete | Agreements and technical/API deletion or processing confirmations. | Vendor test results and completion evidence. |
| Audit logs capturing excessive PII | Retain minimal metadata only, restricted access, separate retention. | Log schemas, inspection queries, and configs. |

### 10.2. Is Crypto-Erasure Suitable?

**Cryptographic erasure** can render encrypted data undecryptable when the proper key is destroyed. However, it is only effective within its designed bounds:

- Data to be erased must be protected by appropriately scoped keys; shared multi-user keys may preclude selective erasure.
- No usable plaintext remains in exports, logs, caches, vendors, or other copies.
- Key recovery via backups and older versions is handled per policy.
- Does not destroy data required to be kept under valid obligations.

Never mark a deletion request complete solely because a KMS key was deleted without reconciling copies and downstream effects across related systems.

## 11. Measures for Sharing and Third Parties

A service may control internal databases well yet still face risks when sending data to analytics, cloud, insurance, payment intermediaries, or record-processing partners.

### 11.1. Selecting Measures

1. **Re-examine sharing needs:** what personal info does the partner genuinely need? Can aggregated metrics suffice?
2. **Minimize fields at source:** APIs/webhooks/SDKs send only approved schemas; do not pass full records expecting the vendor to drop extras.
3. **Define roles and duties:** who determines purposes, who processes on instructions, who handles rights requests and incidents.
4. **Control onward recipients:** subprocessors, secondary destinations, transfers across jurisdictions, and secondary uses.
5. **Set contractual terms and verify reality:** access rights, security, duration, deletion/return of data, audits, and incident notification.
6. **Limit operational access:** dedicated credentials, least scope, quotas, revocation, and export monitoring.
7. **Prepare sharing cutoff:** disable destinations, revoke links, drain queues, confirm received copies.
8. **Reconcile rights:** workflows fulfilling valid requests must cover relevant recipients and copies.

**A contract does not replace technical evidence.** For example, a clause stating "retain data for 30 days only" should be checked against actual retention configs, copies, deletion capabilities, and test results.

### 11.2. Cross-Border Sharing

If data is processed in another jurisdiction or accessed from another country, responsible teams must evaluate transfer rules, party roles, and safeguards under applicable regulations. Never assume data encryption or signing a contract suffices for every transfer.

## 12. Measures for Sensitive Data and Children

Health data, biometrics, children's data, and high-consequence info require contextual risk evaluation rather than merely bumping a multiplier score.

| Scenario | Priority Measures | Remaining Risks to Weigh |
| --- | --- | --- |
| Capturing children's faces to log in | Prefer device/passkey authentication or less intrusive methods meeting the goal. | Representation authority, fallback options, fairness, shared-device access. |
| Continuous health monitoring | Needed metrics/intervals only; on-device processing where suitable; separate care and analytics. | Inferred data, sensor errors, access bounds, retention. |
| AI predicting sensitive conditions | Restrict features, validate purpose, quality, and error consequences. | Bias, explainability, right to decision review. |
| Sharing child records with caregivers | Verify representation status, per-record rights, and changes over time. | Disclosure to unauthorized parties, sensitive family dynamics. |
| Centralized biometric templates | Consider on-device matching, isolate templates, restrict access, and unenrollment. | Templates remain linkable, long-term misuse; biometrics are hard to change. |
| Small-group health reporting | Coarsen, group, suppress, or apply suitable techniques. | Re-identification via rare traits and external sources. |

**Note:** a pseudonymized dataset remains personal data whenever linkability back to individuals persists. Identification/anonymization techniques must be evaluated against context and attack capabilities, not merely algorithm names.

### 12.1. Avoiding Measures That Create New Harm

For example, forcing all children to use facial recognition to curb account fraud may raise tracking risks, block service access, or cause discrimination. A measure reducing security risk can introduce **new privacy risks**, which must enter the same risk register.

## 13. Privacy-Enhancing Technologies (PETs) and Their Limits

Certain **privacy-enhancing technologies (PETs)** help reduce personal data processing, though effectiveness depends on configuration and goals.

| Technique | Appropriate When | Do Not Misunderstand As |
| --- | --- | --- |
| **Pseudonymization/tokenization** | Need to separate direct identifiers from analytics or processing data. | Does not automatically anonymize data; mapping tables must be protected. |
| **Aggregation** | Need counts by group or time window only. | Very small cohorts can still expose individuals. |
| **Generalization/bucketing** | Exact values like precise location or millisecond timestamps are unneeded. | Combining multiple attributes can still re-identify. |
| **Differential privacy** | Publishing/computing stats engineered with quantitative privacy guarantees. | Requires evaluated mechanisms, parameters, and privacy budgets; not arbitrary noise. |
| **On-device processing** | Raw data need not leave the device to meet the goal. | Device, sync, SDKs, and telemetry still carry risks. |
| **Encryption and key management** | Need transit/at-rest protection or decryption control. | Authorized decrypting users/apps can still misuse data. |
| **Purpose/tenant/key isolation** | Reduce linkability and blast radius of an incident. | Must check caches, backups, exports, and side channels too. |
| **Suitable secure computation** | Problems requiring computation on data with restricted exposure. | Feasibility, threat models, performance, and outputs still need assessment. |

**Do not pick technology before defining risk.** If you only need feature usage counts, an aggregated counter can be simpler and less risky than building an encrypted system storing every behavioral sequence.

## 14. Scoring Risk Before and After Mitigation

Organizations can use qualitative or semi-quantitative matrices to aid prioritization. All scales in this section **are training examples only**, not legal formulas or mandatory DPIA thresholds.

### 14.1. Defining Two Separate Dimensions

- **Severity (S):** if the event happens, how severe is the harm to individuals' rights, freedoms, interests, and safety?
- **Likelihood (L):** given access paths, exposure, exploitability, existing controls, and evidence, how likely is the event?

A 1–5 scale can be used:

| Level | S — Severity (illustrative) | L — Likelihood (illustrative) |
| --- | --- | --- |
| 1 | Limited impact, easily remediated | Unlikely under verified conditions |
| 2 | Minor inconvenience or intrusion, remediable | Seldom occurs |
| 3 | Significant impact on privacy or choice | Possible under certain conditions |
| 4 | Major harm, sensitive, hard to remediate | High likelihood in current context |
| 5 | Very severe, lasting, or hard-to-reverse consequences | Likely to occur frequently / ongoing |

One simple representation is a **reference score S × L**, e.g., S=4 and L=3 gives 12. However, **never reduce all decisions to a single product**: a severity-5, likelihood-1 incident can still demand special attention. Weigh data categories, vulnerable groups, headcount, reversibility, uncertainty, and independent legal duties.

### 14.2. Initial Risk and Residual Risk

**Inherent (initial) risk**: estimated for the proposed activity prior to the specific controls under review, within the agreed assessment scope.

**Residual risk**: risk remaining after measures **genuinely implemented and proven effective**. If a measure is unimplemented, record a separate target rating; never use target ratings to approve go-live.

| Risk ID | Initial S/L (example) | Measures | Verified Residual S/L (example) |
| --- | --- | --- | --- |
| R01 — SDK leaks sensitive URLs | S=4, L=4 | Strip full URLs, route templates, collector allowlist, and payload tests | S=4, L=1 |
| R02 — Cross-tenant API access | S=5, L=3 | Auth checks at service and queries, negative tests, export monitoring | S=5, L=1 |
| R03 — Indefinite behavioral storage | S=3, L=4 | Replace with aggregation and verified retention | S=2, L=2 |
| R04 — Partner copies undeleted | S=4, L=3 | Reduce sharing, deletion workflow, vendor and backup reconciliation | S=4, L=2 |

Scores illustrate methodology only. For example, R02 keeps S=5 because if a severe flaw bypasses controls, potential impact remains unchanged; controls lowered probability. In R03, eliminating part of the raw data can lower both likelihood and severity.

### 14.3. Recording Assumptions and Confidence

Record:

- Which data and individual groups were examined?
- Which attack or misuse paths were modeled?
- Were existing controls tested or merely described?
- Does the assessment depend on vendor/SDK, configuration, or user behavior changes?
- Are there logging gaps or unknowns about recipient copies?
- When must it be re-assessed?

**Lack of full evidence** does not equal "low risk." Whenever a control remains unmeasured, reflect uncertainty and a verification plan.

## 15. Selecting Measures by Effectiveness, Cost, and Side Risks

A good safeguard answers **which risk is reduced**, **by what mechanism**, **whether it is verifiable**, and **whether it creates new risks**.

### 15.1. Option Evaluation Table

| Criterion | Questions |
| --- | --- |
| **Risk reduction** | Does it reduce root cause, likelihood, or consequence severity? |
| **Coverage** | Does it span all data paths, services, tenants, copies, and vendors? |
| **Feasibility** | Does it fit architecture, users, cost, timeline, and business needs? |
| **Evidence** | Can it be automatically tested, audited, or practically reconciled? |
| **User impact** | Does it hinder rights, accessibility, choice, or essential services? |
| **Side risks** | Does it add tracking, logging, copying, false positives, or new data requirements? |
| **Sustainability** | Is there an owner, drift monitoring, and update workflow? |
| **Timing** | Needed before go-live or deferrable if risk permits? |

For example, adding biometric authentication against account takeover reduces one access risk, yet introduces risks of template capture, matching disparities, and lack of alternatives. A lower-data strong authentication method may be warranted.

### 15.2. Layering Measures

For high risks, multiple **complementary layers** are usually needed:

1. **Prevent at source:** do not collect/transmit unneeded data.
2. **Restrict at enforcement points:** check purpose, resource, tenant, and rights at server/collector.
3. **Protect at rest/in sharing:** encryption, least privilege, retention.
4. **Detect:** audit logs, schema drift alerts, anomalous export alerts.
5. **Respond/recover:** revoke access, disable destinations, handle copies, and support users.

Layers do not replace one another, especially when one misconfiguration or overly broad permission can bypass multiple controls simultaneously.

## 16. End-to-End Example: DPIA for a Family Health Tracking App

### 16.1. Context and Processing Flow

Suppose an app lets caregivers track appointments, log health metrics, and receive reminders for family members, possibly including children. The app uses a mobile SDK, API, notification system, database, analytics, and a cloud vendor.

Initial design:

- On screen open, the SDK sends **full URL/screen title, user ID, and device info** to analytics.
- The API returns **full family profiles**, even though the screen only needs appointment status.
- Any caregiver role can view **all records in the family account** without checking per-person authority.
- Raw events and CSV exports lack consistent retention limits.
- The analytics partner supports queries yet deletion of received data remains unverified.

~~~mermaid
flowchart LR
    A["Caregiver / user"] --> B["Mobile app"]
    B --> C["Appointments & profiles API"]
    C --> D[("Health database")]
    B --> E["Analytics SDK"]
    E --> F["Analytics vendor"]
    C --> G["Notification service"]
    C --> H["Audit metadata"]
    D --> I["Backup"]
    J["Rights / deletion requests"] --> C
    J --> F
~~~

### 16.2. Writing the Risk Register Before Picking Solutions

| Risk ID | Risk to Individuals | Primary Cause |
| --- | --- | --- |
| R01 | Analytics vendor can infer a person's health details or appointments. | Screen names, URLs, and IDs sent automatically. |
| R02 | One caregiver views sensitive info of someone outside their representation authority. | Overly broad family-account permissions. |
| R03 | Users cannot control analytics tracking. | SDK initializes before checking purpose conditions. |
| R04 | Data persists after purpose ends or valid deletion request. | Missing inventory, retention, and propagation to vendor/backups. |
| R05 | Compromise of one service account exposes massive data. | API returns entire entities and service account holds broad rights. |
| R06 | New auth measure blocks access for some caregivers. | Planned design forces biometrics without alternatives. |

### 16.3. Selected Measures

| Risk ID | Primary Measure | Supporting Controls | Acceptance Evidence |
| --- | --- | --- | --- |
| **R01** | Disable auto-capture, switch to data-reduced events. | Route templates, collector allowlist, inspect destinations. | Payload tests with dummy health values and tokens; vendor receives no sensitive fields. |
| **R02** | Server verifies representation status per person and record type. | Resource-level authorization, revocation, and audits. | Caregiver A/B permission tests, expired status, and cache checks. |
| **R03** | Purpose gate before SDK initialization/emission. | Test refusal, preference changes, pending queue. | Network capture proving zero unpermitted events. |
| **R04** | Data inventory and retention by data category/purpose. | Cross-system deletion, vendor reconciliation, backup restore. | End-to-end deletion rehearsal with evidence per processing point. |
| **R05** | API projection limited to fields needed by screen. | Least-privilege IAM, export limits, service permission isolation. | Responses/logs contain no extra fields; cross-tenant read tests. |
| **R06** | Do not mandate biometric templates; prefer lower-data auth. | Alternative login methods, accessibility tests. | Users access valid services without supplying photos/templates. |

### 16.4. Identifying Residual Risk

After implementing and testing R01, network metadata may still reach the request endpoint; verify logging policies, IP handling, and vendor retention. For R02, representation status can change in reality; the system must refresh and verify permissions over time. For R04, some backups carry fixed windows by legal obligation or technical mechanics; define valid handling on restore.

Crucially, **never mark every row "LOW" right after writing a safeguard table**. Unverified limits require owners, plans, and authorized decisions before rollout.

## 17. From Proposed Measures to Implementation Plan

A safeguard must not stop at "improve access control" or "train staff." Record **action, scope, owner, deadline, test method, and completion criteria**.

### 17.1. Structured Plan Record Example

~~~yaml
risk_id: R02
risk_statement: >
  Caregivers can view health records outside authorized scope
  because the API checks permissions only at the family-account level.
mitigation_id: M02
control_type: preventive
action: >
  Add server-side subject- and resource-level representation checks
  in the service, applied across read, search, export, and cache.
owner: identity-and-access-team
reviewers:
  - privacy-team
  - security-team
priority: must_complete_before_rollout
status: in_progress
acceptance_criteria:
  - "Caregiver A cannot read records belonging solely to caregiver B"
  - "Expired/revoked rights no longer work via sessions or caches"
  - "Audit records allow/deny decisions with minimal metadata"
evidence:
  - "integration-test-report"
  - "api-policy-configuration"
  - "audit-sample"
residual_risk_review: pending
~~~

This is an **example plan representation**, not a mandatory format. Actual evidence links must be secured, traceable by authorized people, and omit verbatim personal records unless necessary.

### 17.2. Practical Role Assignment

| Role | Responsibilities |
| --- | --- |
| **Controller / product owner** | Define purpose, necessity, business design decisions, and resources. |
| **Privacy/Legal/DPO depending on structure** | Assess processing conditions, rights, individual risks, consultation and notice needs. |
| **Engineering/Architecture** | Update APIs, schemas, pipelines, data, tests, and deletability. |
| **Security** | Threat modeling, access controls, cryptography, logging, incident response. |
| **Data/Analytics/AI** | Minimize data, statistical granularity, data lineage, fairness/quality where relevant. |
| **Vendor management/Procurement** | Contractual controls, subprocessors, retention, deletion evidence, and incident comms. |
| **Risk acceptance owner** | Make final decisions per authority and documented risk levels; do not implicitly push accountability onto DPIA writers. |

Organizational policies specify who must sign off, and applicable laws may mandate separate reviews. The lesson does not assume one title holds approval authority for every project.

## 18. Designing Verifiable Acceptance Criteria

### 18.1. Write Passing Conditions Instead of Promises

| Vague Commitment | Concrete Verification Criteria |
| --- | --- |
| "Will not collect sensitive data" | API/SDK transmits via allowlist; tests with dummy emails, phones, tokens show none in payloads. |
| "Only authorized users access" | Cross-tenant read/search/export and expired-permission tests denied on server. |
| "Data deleted upon expiry" | Retention jobs run on schedule; reconcile primary store, cache, queue, and backup workflow. |
| "Vendor will not misuse data" | Approved field mappings, destination configs, and audit/deletion procedures confirmed. |
| "Data is anonymized" | Evaluated re-identification risks across groups, external data joins, and publication workflows. |
| "Consent is respected" | Test every choice state across client, collector, jobs, and destinations. |
| "Monitoring is in place" | Audit logs cover high-risk access actions; alerts have responders and drills. |

### 18.2. Check Both Effectiveness and Side Effects

A control blocking data access might disrupt legitimate workflows; masking might leave staff lacking info needed for valid requests; biometric auth might exclude user groups. Tests must cover **operability**, **accessibility**, **fairness**, and **risk of generating new data**, not merely confirm security switches are enabled.

## 19. Verification via Code and Pipeline Testing

For event tracking, a mitigation measure can be implemented as a **schema allowlist** before sending and repeated at the collector.

~~~typescript
type Event =
  | {
      name: "appointment_reminder_viewed";
      properties: {
        channel: "app" | "web";
        reminder_type: "scheduled" | "rescheduled";
      };
    }
  | {
      name: "feature_used";
      properties: {
        feature_code: "calendar" | "notifications";
      };
    };

type PurposeState = { analyticsAllowed: boolean };

function makeSafeEvent(event: Event, state: PurposeState): object | null {
  if (!state.analyticsAllowed) return null;

  if (event.name === "appointment_reminder_viewed") {
    const { channel, reminder_type } = event.properties;
    if (!["app", "web"].includes(channel)) return null;
    if (!["scheduled", "rescheduled"].includes(reminder_type)) return null;
    return {
      name: event.name,
      properties: { channel, reminder_type }
    };
  }

  if (event.name === "feature_used") {
    const { feature_code } = event.properties;
    if (!["calendar", "notifications"].includes(feature_code)) return null;
    return {
      name: event.name,
      properties: { feature_code }
    };
  }

  return null;
}

// Do not add full name, medical record ID, clinical notes, or full URLs.
// The collector must also validate schema because TypeScript does not protect runtime data.
~~~

**Important limitation:** the example validates only wrapper-created payloads. SDKs or vendors may automatically attach IPs, cookie IDs, user agents, or other fields; inspect actual network traffic, device settings, collectors, storage, and destinations. The sample code is not a complete consent or legal management system.

### 19.1. Priority Test Suite

1. Send inputs containing dummy emails, access tokens, health data; verify none appear in events.
2. Toggle user preferences before, during, and after SDK initialization; inspect pending events.
3. Access records same-tenant/cross-tenant, active/expired permissions, and check caches.
4. Delete a test record then inspect database, read models, queues, analytics, backups, and vendor destinations within policy scope.
5. Elevate one service's permissions; verify other services still cannot export out-of-scope data.
6. Alter schemas/APIs/SDKs and verify no sensitive attributes appear automatically.
7. Check permissions and audits of users querying raw logs, exports, and AI datasets.
8. Simulate disconnects or vendor deletion failures; ensure retries, incomplete-status reporting, and accountable owners exist.

## 20. Re-Assessing Residual Risk and Deployment Decisions

After testing, record re-assessment for each risk. The goal is an evidenced, transparent decision across accountable parties.

### 20.1. Mandatory Questions Before Closing a Risk

- Has the safeguard been **deployed** in production or an appropriate verification environment?
- Is there objective, reproducible evidence matching the exact code/config version?
- Are any paths uncovered: caches, jobs, exports, vendors, SDKs, historical data?
- Do risks remain for vulnerable groups or special data types?
- Did any measure introduce new risks requiring entry in the risk register?
- Does risk exceed organizational tolerance or trigger extra legal procedures?
- Does the decision maker hold proper authority and receive uncertainty notes and open measures?

### 20.2. Three Illustrative Decision States

| State | Interpretation |
| --- | --- |
| **Ready to deploy under approved conditions** | Key controls evidenced; residual risk within acceptable bounds per workflow. |
| **Limited rollout / ongoing assessment** | Operate only within controlled scope if policy and applicable obligations allow; open measures have clear owners and deadlines. |
| **Not cleared for launch / requires redesign** | Severe risks remain or processing conditions unmet; must drop flow, add measures, or escalate. |

Where law requires **prior consultation with a supervisory authority** for certain high residual risks post-mitigation, organizations must identify and complete that duty under applicable regulations. No single global score or threshold substitutes for legal review.

**Risk acceptance must be a documented decision**, naming approver, scope, conditions, timestamp, evidence, and review deadline; never default to "silence means approval."

## 21. Monitoring Effectiveness After Deployment

A safeguard may pass testing yet lose effectiveness when SDKs update, new data arrives, policies shift, or staff change. DPIA/PIA should define **monitoring signals** and re-assessment conditions.

| Metric/Signal | Meaning |
| --- | --- |
| Schema violations and new properties | Detects data exceeding approved tracking inventory. |
| Denied accesses and anomalous exports | Checks authorization and data harvesting behaviors. |
| Deletion request failure counts | Spots unhandled copies or broken vendor links. |
| Datasets past retention limits | Catches data held longer than approved purposes. |
| New vendors/destinations | Flags unassessed sharing flow changes. |
| Privileged access, policy changes | Flags expanding access reach. |
| Input/model data drift | Can shift inferences, bias, or affected cohorts. |
| User complaints and privacy grievances | Signals unforeseen real-world harm. |
| User group changes or scale growth | Risks to children/vulnerable groups and impact severity may rise. |
| Incidents, near-misses, drill results | Tests playbook effectiveness and DPIA assumptions. |

These signals should have **owners**, review cadences, and reasoned response thresholds. Do not collect unneeded personal data just to prove a safeguard works; use aggregated metrics and minimal audit metadata.

### 21.1. Re-Assessment Triggers

Revisit measures when:

- Processing purpose or applicable processing basis/conditions change.
- Adding data fields, sensitive data, or subject groups like children.
- Changing architecture, SDKs, vendors, processing countries/locations, or sharing methods.
- Changing retention, access permissions, algorithms, AI models, or identification mechanics.
- Incidents, new vulnerabilities, complaints, or technical evidence contradicting initial assumptions occur.
- Significant scale growth or changes in how outputs drive decisions affecting individuals.

**DPIA/PIA is a living dossier.** Completing a form at release does not replace ongoing assessment as systems evolve.

## 22. Common Mistakes When Identifying Mitigation Measures

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing only "encryption," "staff training," "follow policy" | Unclear which risk drops or what evidence suffices. | Specify root cause, concrete change, owner, and test. |
| Assessing risk solely from business angle | Misses harm to individuals and privacy. | Describe consequences to users, including vulnerable groups. |
| Failing to ask if data truly needs collecting | Forced to defend a datastore that need not exist. | Start by eliminating/minimizing data and purposes. |
| Treating pseudonymization as absolute anonymization | Underestimates linkage/re-identification potential. | Inspect mapping tables, metadata, and joinable data. |
| Assuming vendor contract shifts all responsibility | Misses onward sharing or improper retention. | Data-flow review, audit rights, and technical reconciliation. |
| Using scoring tables to hide severe scenarios | Overlooks huge harms merely due to low estimated probability. | Weigh severity, uncertainty, and hard-to-reverse harms separately. |
| Lowering residual risk before implementation | Go-live based on merely planned controls. | Separate planned from verified. |
| Ignoring historical data and copies | Deletion/withdrawal works only on new data. | Inventory, backfill review, tests across stores and vendors. |
| Solutions that increase user surveillance | Adds tracking or reduces autonomy. | Evaluate side harms and lower-data options. |
| Assigning responsibility solely to legal | Controls never enter code or operations. | Assign technical owners, acceptance criteria, and tests. |
| Not defining who accepts risk | Open measures linger unaddressed. | Clear approval workflow, authority, and deadlines. |
| Failing to review when purpose or SDK changes | Controls degrade post-launch. | Re-assessment triggers, monitoring, schema reviews, and drills. |

## 23. Workshop Workflow for Defining Measures

An effective working session can follow these steps:

1. **Lock purpose and scope:** features, users, data, processing flows, systems/recipients.
2. **Read risk statements:** each clearly states cause, impact path, and consequence for individuals.
3. **Initial assessment:** severity, likelihood, evidence confidence, and assumptions.
4. **Find source avoidance/reduction:** drop fields, process locally, separate purposes, reduce granularity.
5. **Add technical and organizational controls:** authorization, retention, notice, rights, sharing, audit, and response.
6. **Pick verifiable options:** state expected effectiveness, side risks, user impact, and cost.
7. **Assign owners and acceptance criteria:** prioritize pre-rollout or per approved plan.
8. **Test and log evidence:** verify in meaningful environments and per destination.
9. **Assess residual risk:** state unresolved parts, uncertainty, and escalation needs.
10. **Authorized decision and set monitoring:** approve, halt/revise, or run limited pilot if appropriate.

Participating teams should include product, engineering, security, data/AI where relevant, privacy/legal, operations, and business process owners. Where suitable, gather input from users or affected group representatives, especially to uncover harms developers may not foresee.

## 24. Pre-Finalization DPIA/PIA Checklist

- [ ] Each risk describes cause, processing path, affected group, and privacy consequence.
- [ ] Purpose and necessity of each data category established; lower-data options considered.
- [ ] Initial risk assessed consistently with recorded assumptions.
- [ ] Measures address root causes, not merely generic security tools.
- [ ] Controls for transparency, processing conditions, choice, and subject rights assessed where applicable.
- [ ] APIs, SDKs, logs, analytics, microservices, vendors, and copies receive no data beyond needed purpose.
- [ ] Appropriate access control, cryptography, key management, audit, and incident response in place.
- [ ] Purpose-based retention, deletion mechanisms, and reconciliation across queues, backups, exports, and vendors exist.
- [ ] Children, health/biometric data, or high-risk groups examined if present.
- [ ] Side effects of measures on accessibility, autonomy, and fairness evaluated.
- [ ] Every measure has a clear owner, priority, status, and verification criteria.
- [ ] Testing proved effectiveness against real attack/processing paths.
- [ ] Residual risk evaluated based on verified measures, recording uncertainty.
- [ ] Unacceptable remaining risks have decisions to redesign, halt, or escalate appropriately.
- [ ] Authorized confirmation, stored evidence, and re-assessment schedule/triggers recorded.
- [ ] Assessment does not authorize processing violating applicable legal conditions and policies.

## 25. Self-Check Questions and Exercise

**Question 1.** A system stores facial photos to count store visits. Developers propose encrypting photos and enforcing strong staff passwords. Why must DPIA/PIA still consider zero-photo or on-device counting options?

*Hint:* is collecting biometric data itself necessary and proportionate to counting visits?

**Question 2.** A risk register states "Risk: data leak; measure: security compliance; residual risk: LOW." Rewrite it into a concrete risk, three relevant measures, and verification methods.

*Hint:* specify actor, access path, data fields, harm, and negative tests.

**Question 3.** Product built a deletion request feature, yet the data warehouse and analytics vendor lack handling support. Is "adding a delete button" enough?

*Hint:* data lineage, queues, copies, retention, recipient confirmation, and request-handling status.

**Question 4.** Why is the risk of bias in a health-record classification algorithm not solved solely by access control and encryption?

*Hint:* outcomes can be inaccurate or cause adverse treatment even when every access is authorized.

**Question 5.** After drafting a plan to implement tenant-level access control without tests yet, should the organization lower the residual risk score?

*Hint:* distinguish expected effectiveness, proven effectiveness, and evidence limits.

### Case Study Exercise: Defining Mitigations for an Education System

An online learning platform collects name, age, school, exercise history, and video views. The product team proposes adding **facial recognition** for attendance and sending student behavioral data to a third party to analyze concentration levels. Data is kept indefinitely; rights of parents/representatives and students are not clearly modeled.

Tasks:

1. Write at least **six risk statements**, covering purpose, over-collection, biometrics, sharing, children's rights, and retention/deletion.
2. Identify affected subject groups, data, flow paths, and real-world consequences.
3. Assess initial risk on an illustrative scale, recording assumptions and uncertainty.
4. Propose first options **avoiding biometrics** or **avoiding transmitting raw behavioral data**.
5. Select technical and organizational measures per risk: record-level auth, event schema, transparency, choice/representation, vendor, retention, and rights handling.
6. Attach each measure to an **owner**, evidence, test, and pre-rollout status.
7. Evaluate side effects such as excluding students unable to use facial recognition or unfair scoring outcomes.
8. Compute illustrative residual risk for at least three risks, explaining why severity and likelihood may change differently.
9. Identify cases requiring design halt, escalation, or DPIA/PIA duties under applicable regulations.
10. Propose re-assessment triggers for adding vendors, changing SDKs, changing purposes, or students aging/changing representation rights.

**Exercise grading criteria:** every risk must connect directly to one or more measures lowering cause or consequence; measures must be verifiable; privacy scope covers the full lifecycle; and accountable owners recognize residual risks.

## 26. Conclusion

**Identifying mitigation measures** in a DPIA/PIA is a design and decision-making activity anchored in human consequences. Rather than merely listing "encryption, authorization, training," implementation teams must tie risks to **purposes, data volume, processing points, recipients, rights, retention limits, and verification methods**.

A credible measure has a **root cause to fix, concrete change, accountable owner, evidence, and residual risk evaluation**. Prioritize eliminating unnecessary processing, minimizing data at the source, protecting and bounding what truly must be processed, and monitoring as systems change. That is how Privacy by Design moves from principle to testable reality.
