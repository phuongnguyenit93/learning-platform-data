# Processing for Compliance with an Obligation

> **Chapter:** Lawful Basis for Processing  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, data minimization, transparent notice, data subject rights, Privacy by Design, sharing controls, retention, deletion, and privacy impact assessment.  
> **Audience:** Product Owners, Legal/Privacy, Compliance, Security, software/data engineers, operations, HR, finance, and QA.  
> **Objective:** Identify situations where data is processed to fulfill an **actually applicable statutory obligation**, demonstrate necessity, limit scope, govern evidence, and avoid abusing "compliance" as a catch-all excuse.

> **Legal note:** This lesson covers how to analyze and design processes, not legal conclusions for a specific case. The term "legal obligation" is a lawful basis prescribed in the **EU's GDPR**; corresponding mechanisms in Vietnam are **not identical** to the six bases in GDPR. One must determine the country, legal regime, industry sector, effective timeframe, and specific obligation before deciding. Business examples below are illustrative only; never infer an obligation to collect any field or apply any retention period without verifying against applicable legal texts.

## 1. What Does "Processing to Comply with an Obligation" Mean?

Organizations sometimes must collect, store, verify, or disclose personal data to fulfill an obligation imposed by law. For instance, a business may need to create and retain records under tax/accounting rules; an employer may have to perform labor-related statutory filings; a regulated entity may have to verify or report information in circumstances mandated by law.

The core issue is not whether the organization has a "good reason" to process data. Rather, it is:

**Which obligation, from which legal source, applies to whom, mandates what outcome, and processing of which specific personal data is necessary to fulfill that obligation?**

For example, if applicable regulations require retaining certain details on transaction records, the organization may need to keep **the data serving that record obligation** for the relevant period. That does not automatically permit using the same data to send ads, build preference profiles, or share with arbitrary partners. One piece of data may coexist across activities with different **purposes, lawful bases, and retention periods**.

### Three Principles to Remember

1. **There must be a real obligation:** The obligation must be verified from an effective legal source applicable to the organization/activity—not merely from a commercial contract or internal preference.
2. **Process only necessary data:** The scope of data types, individuals, recipients, timing, and retention duration must relate directly to that obligation; consider less privacy-intrusive ways to comply.
3. **No exemption from remaining obligations:** A mechanism permitting processing without consent, where applicable, **does not mean** ignoring purpose limitation, security, transparency, access controls, retention limits, data subject rights, or impact assessments when needed.

### Learning Outcomes

After this lesson, you will:

- Distinguish a legal obligation from a contractual obligation, self-imposed policy, business request, or "just in case" storage.
- Understand the role of **GDPR Article 6(1)(c)** and recognize differences from Vietnam's personal data protection framework.
- Perform checks on **source of obligation, obligated entity, necessity, and proportionality** before collecting/processing data.
- Design workflows to intake requests from competent authorities, review disclosure scope, and keep minimal audit trails.
- Separate data that must be retained to fulfill an obligation from data that can be deleted when other purposes end.
- Build a decision record (legal-obligation register) and test cases to enforce controls over related data flows.

## 2. Legal Frameworks: Different Regulatory Systems Must Be Distinguished

### 2.1. Explicit Example Under the EU GDPR

**GDPR Article 6(1)(c)** provides a lawful basis when processing is necessary for compliance with a legal obligation to which the controller is subject. **Article 6(3)** specifies that the basis for the obligation must be laid down by Union law or Member State law to which the controller is subject; the law may specify the purpose of processing and other limits. According to European Data Protection Board (EDPB) guidance, the specific obligation in applicable law binding on the controller must be identified, and processing must be necessary/proportionate to that objective.

Examples may relate to tax reporting, mandatory record retention, or fulfilling a legally grounded order from a competent authority. **Merely being loosely related to a law does not automatically qualify**: one must identify the provision, context, obligated party, and data needed. Obligations stemming solely from contracts with customers/partners do not automatically become a "legal obligation" basis under Article 6(1)(c).

Keep in mind that **Article 6(1)(c) is not a blanket license**: when processing sensitive special category data under GDPR, the corresponding conditions of **Article 9** must also be reviewed; data relating to criminal convictions/offences is subject to specific rules in **Article 10**. Transparency, security, retention limits, and individual rights requirements must still be evaluated under applicable rules.

**References:** [GDPR text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) and [EDPB guidance on lawful processing for SMEs](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en).

### 2.2. Do Not Transplant GDPR Structure Verbatim to Vietnam

In Vietnam, the **Personal Data Protection Law No. 91/2025/QH15** takes effect on **01/01/2026**, together with **Decree No. 356/2025/NĐ-CP** detailing implementation measures. Decree 356/2025/NĐ-CP replaces Decree 13/2023/NĐ-CP from its effective date per the decree's terms.

Law 91/2025/QH15 regulates **consent** (Article 9), collecting data with prior consent unless otherwise prescribed by law (Article 11), and **cases of processing without consent** (Article 19). Article 19 specifies concrete situations, including activities of state agencies as prescribed, urgent situations, certain cases performing agreements under law, and other cases prescribed by law; while imposing oversight mechanism requirements for non-consent cases.

**Article 19 is not a mirror of the term "legal obligation" in GDPR Article 6(1)(c).** One should not casually record "GDPR 6(1)(c)" as the legal basis for all operations in Vietnam, or assume that saying "we have to comply with regulations" allows unrestricted processing without consent. Legal/Privacy must identify **which specific case under Vietnamese law and sector regulations** applies, along with conditions, limits, oversight obligations, and execution methods.

**References:** [Official Gazette for Law No. 91/2025/QH15](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm), [Government Portal – Decree No. 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160). When applying in practice, verify the original text, amending instruments, and currently effective sector rules.

### 2.3. Comparison to Avoid Confusion

| Issue | EU GDPR Framework | Vietnamese Framework to Verify |
| --- | --- | --- |
| Position of "legal obligation" | Basis under Article 6(1)(c) when conditions are satisfied | Analyze the processing scenario under Law 91/2025, Articles 9, 11, 19, and sector regulations; no 1-to-1 mapping |
| Source of obligation | EU / Member State law applicable to the controller, per Article 6(3) | Legal instruments, authority, and specific rules effective for the entity carrying out the activity |
| Relationship with consent | Processing properly grounded in 6(1)(c) does not rely on consent for that same activity | Must determine whether it falls under a non-consent case or other conditions under applicable law |
| Scope obligations | Necessary, proportionate, purpose-limited, and other principles | Necessary, aligned with purpose, conditions, and safeguards under law, decree, and sector regulations |
| Individual rights | Depending on basis/provisions, differing rights and exceptions apply | Depending on rights, cases, and exceptions under Vietnamese law and related regulations |
| Decision record | Record legal basis, purpose, necessity, and evidence | Record provision/authority, processing conditions, scope, oversight mechanism, and corresponding evidence |

**Conclusion of this section:** This lesson uses "processing to comply with an obligation" as a **design and control scenario**; invoking a specific legal basis must be verified by qualified specialists under the applicable legal system.

## 3. Six Checks Before Invoking an Obligation

### 3.1. Does the Obligation Have a Sufficiently Definite Legal Source?

There must be a legal text, provision, order/decision from a competent authority, or appropriate legal ground showing what the organization is required to do. **Internal rules, Product decisions, vendor terms, and internal audit preferences** do not automatically become legal obligations.

When reading a source, do not stop at the title of the law. Ask: which article mandates what action; what event triggers the obligation; which entity must perform it; are there guiding instruments or exceptions; is it in force at the time of processing?

### 3.2. Does the Obligation Apply to This Organization or Role?

Within the same industry, businesses, regulators, data controllers, and delegated processors can carry different responsibilities. One cannot invoke a **regulator's** obligation as justification for a business to collect arbitrary information on its own; nor assume a vendor may use data outside delegated scope because the customer has reporting obligations.

### 3.3. Is Processing Genuinely Necessary to Fulfill the Obligation?

Ask: **Without processing this data type, could compliance be achieved in a reasonable, less privacy-intrusive way?** Processing need not be the sole conceivable technical choice, yet it must have a practical, reasonable, and proportionate connection to fulfilling the obligation.

For instance, if an obligation only requires aggregate counts, do not by default send a full list of every individual. If specific transactions must be identified, certain identifiers may be needed; one must still verify the exact level of granularity required by the rule.

### 3.4. Do Data, Subjects, Recipients, and Duration Exceed the Obligation?

Separate what **must be done** from what the organization **wants to do additionally**. An obligation to keep transaction records does not authorize building advertising profiles. A reporting requirement to a competent authority does not authorize sharing that same data with commercial partners.

Bound: data types, subject groups, collection timing, purpose, authorized viewers, destination, transmission format, retention limit, and termination conditions.

### 3.5. Are There Additional Conditions for This Data or Activity?

Health data, biometrics, financial data, children's data, litigation data, or other categories may have additional rules depending on law. Cross-border transfers, vendor sharing, and automated profiling also require separate scrutiny.

Never infer "there is an obligation, so all other conditions are waived." Certain activities may require a PIA/DPIA, dedicated security measures, restricted viewer pools, or prerequisites before disclosure.

### 3.6. Can the Conclusion Be Proven and Changes Tracked?

Record **who verified it**, which version of the legal source, assumptions, approved data scope, verification evidence, start/end dates, and triggers for re-review. If the obligation is amended, repealed, shifts scope, or ceases to apply, the processing activity must be reassessed.

| Check | Sign Review Can Proceed | Sign to Stop / Clarify |
| --- | --- | --- |
| Legal source | Applicable source found and obligation clearly described | Only "management asked" or "industry custom" |
| Obligated entity | Obligation falls on the corresponding entity/role | Citing another entity's obligation |
| Necessity | Can explain why fields are needed and no reasonable lower-data option exists | Collecting everything for convenient aggregation |
| Scope | Defined recipients, purpose, timing, and retention period | Plans to reuse data for marketing |
| Additional conditions | Analyzed related rules and open questions | Ignored special data / sharing conditions |
| Evidence & review | Designated approver and decision record | Only verbal confirmation; nobody accountable |

**Important:** A "pass" in the table **does not verify lawfulness on its own**. It is a checklist to prepare an evidence-based review, not a substitute for qualified authority determining applicable law.

## 4. Distinguishing "Complying with an Obligation" from Other Reasons

| Situation | Distinction Required | Proper Handling |
| --- | --- | --- |
| Business must prepare/retain records under applicable tax or accounting law | May be a genuine legal obligation; scope, fields, and duration depend on exact law | Legal/Finance verify rules; Engineering stores and serves only needed fields |
| Seller commits in a contract to send periodic offers | Contractual commitment does not become a legal obligation under GDPR 6(1)(c) | Determine appropriate basis/conditions for marketing; do not label "legal obligation" |
| Company policy requires keeping all logs for 20 years | Self-imposed policy does not prove a legal obligation | Identify real purpose, necessity, reasonable retention, and applicable obligations |
| Competent authority requests data disclosure | May be valid if instrument, authority, scope, and procedure are verified | Verify request, provide only necessary parts, record evidence |
| Cloud vendor asks for extra customer data for support | Vendor preference is not the customer's legal obligation | Review processing agreement, purpose, fields, rights, and lower-data options |
| User consents to receive advertising | Separate purpose activity requiring its own applicable conditions | Segregate from mandatory record processing or statutory reporting |
| Audit team needs to reconcile transactions | Statutory audit, contractual audit, and internal policy audit have distinct scopes | Identify request source, recipients, needed fields, and safeguards |
| Immediate threat to life detected | May fall under vital interests / urgent protection, not default legal obligation | Identify scenario, basis/exception, authority, and separate evidence |
| Employee wants salary history of all colleagues | No access right merely because HR has reporting obligations | Segregate view permissions by role, purpose, and recipient |

**Takeaway:** Many valid reasons exist to process data, yet **one should not change a lawful basis label just to bypass consent or deny user controls**. Labels must reflect the nature of the activity and the applicable legal source.

## 5. Workflow for Handling a "Data Needed for Compliance" Request

### Step 1 — Intake Request with Primary Source Evidence

The requester states the purpose, obligated entity, triggering event, and source of request. Example: "Need to prepare transaction data for period X to fulfill record obligations under regulation Y," rather than "Compliance needs all user data."

**Output:** intake ticket with request ID, owner, and description of what must be fulfilled.

### Step 2 — Verify Legal Instrument/Authority and Applicable Jurisdiction

Legal/Compliance verify the provision, effective date, obligated entity, specific obligation, exceptions, deadlines, and conflicts. If multiple jurisdictions are involved, analyze each scope separately. While the legal source is unclear, do not approve new collection or sharing.

**Output:** conditional legal conclusion or list of unverified items.

### Step 3 — Translate the Obligation into Specific Processing Activities

Separate operations such as generating records, verifying transactions, archiving, disclosing on request, and aggregate reporting. Do not merge these with product analytics or marketing, even when sharing the same database.

**Output:** each activity has an ID, purpose, data subject group, and accountable owner.

### Step 4 — Select Minimum Dataset and Proportionate Processing

Data/Engineering inventory existing fields, sources, granularity, identifiability, and storage locations; propose data-minimization options. Product verifies business context; Legal/Privacy cross-checks statutory requirements; Security assesses access and transfer risks.

**Output:** matrix of "requirement → data → necessity rationale → alternatives → decision."

### Step 5 — Assess Additional Conditions and Restrictions

Review data subject rights, transparency, sensitive data, involved individuals, vendor contracts, cross-border transfers, and PIA/DPIA where appropriate. Clarify controller and processor responsibilities under applicable law.

**Output:** list of mandatory conditions, assignees, and blocked activities.

### Step 6 — Design and Test Controlled Processing Paths

Enforce access controls, requester authority verification, export field limits, appropriate encryption/transmission channels, log inspection, retention, data view restrictions, and incident response. Test both **prohibited export fields** and cross-role access.

**Output:** data contract, SOP, test cases, and verified evidence.

### Step 7 — Approve, Execute, and Retain Minimal Evidence

Authorized approver confirms conditions; Operations executes within approved scope; verify recipient acknowledgment and processing status. The decision log records rationale, executor, data types used, and evidence links—without copying full personal data into audit logs.

**Output:** decision, execution result, and minimal audit trail.

### Step 8 — Review Obligations, Retention Limits, and Processing Termination

Set a review date; when the period expires or obligation ends, assess which data to delete/anonymize, which remains retained under independent obligations, and how to restrict residual data use. Mandatory re-review when laws, activities, fields, recipients, or periods change.

~~~mermaid
flowchart TD
    A["Request to process for compliance"] --> B["Legal/Compliance verify<br/>source, validity, authority"]
    B --> C{"Applicable obligation<br/>and clear purpose?"}
    C -->|"Not yet"| D["Clarify/adjust request;<br/>do not open new flow"]
    C -->|"Yes"| E["Data/Product select required<br/>data and lower-data option"]
    E --> F["Privacy/Security review<br/>conditions and risks"]
    F --> G{"Conditions met<br/>for deployment?"}
    G -->|"Not yet"| D
    G -->|"Yes"| H["Engineering designs<br/>controls and tests"]
    H --> I["Approve, process,<br/>record minimal evidence"]
    I --> J["Retention / rights<br/>and review on legal change"]
    J -->|"Obligation changes"| B
~~~

## 6. Sample Record: "Obligation – Activity – Data"

A **legal-obligation register** can extend a purpose register/data inventory rather than requiring a separate system if governance data is complete. Each record must have enough detail for others to know **why data is processed and where its boundaries lie**.

| Field | What to Record |
| --- | --- |
| **Obligation ID** | Stable reference ID; links to legal documents and related activities |
| **Jurisdiction and legal source** | Country/legal regime, instrument and clause, version, effective date |
| **Obligated entity** | Legal entity, department, accountable controller/processor role |
| **Trigger and deadline** | When the obligation arises, execution deadline, when it ends |
| **Purpose and operations** | Collecting, creating, verifying, storing, disclosing/reporting, or deleting data to fulfill which obligation |
| **Subject groups** | Customers, recipients, employees, individuals named in records, etc. |
| **Data minimization** | Strictly needed fields, granularity, evaluated alternatives, excluded fields |
| **Sources and recipients** | Systems, vendors, receiving authorities, transfer channels, authorized viewers |
| **Mechanism / basis** | GDPR 6(1)(c) if applicable, or specific case/conditions under Vietnamese law and sector regulations |
| **Transparency and rights** | How individuals are informed, request handling, justified exceptions |
| **Retention** | Trigger event, duration per obligation source, exceptions, and end-of-life action |
| **Risks and controls** | Harm risks to individuals, technical controls, impact assessment needs |
| **Approval and review** | Verifier, decision, next review date, triggers for re-review |

### 6.1. Illustrative YAML Template

Fields are **purely structural and hypothetical**, not asserting that any specific industry or organization holds the obligation below. Never enter real personal data or confidential content into learning templates.

~~~yaml
obligation_id: "OBL-ACCOUNTING-001"
title: "Retain operational records within applicable regulatory scope"
jurisdiction: "<country_and_regime>"
legal_source:
  instrument: "<instrument_name>"
  provision: "<verified_provision>"
  effective_on: "<effective_date>"
  review_status: "pending_legal_verification"
obligated_entity: "<legal_entity_or_role>"
trigger: "<obligation_trigger_event>"
purpose: "Generate and retain records to fulfill the identified obligation"
operations:
  - "create_required_record"
  - "retain_required_record"
  - "provide_when_validly_requested"
subject_groups:
  - "Buyers"
  - "Related_recipients_if_any"
field_decisions:
  - field: "<required_field>"
    necessity: "<requires_verification>"
    less_intrusive_option: "<evaluated_alternative>"
    status: "pending"
  - field: "<unnecessary_field>"
    necessity: "not_justified_for_this_obligation"
    status: "exclude"
systems:
  - "<record_storage_system>"
  - "<copies_and_secondary_systems>"
recipients:
  - name: "<valid_authority_or_partner>"
    verified_authority_and_scope: false
privacy_conditions:
  applicable_framework: "<legal_privacy_conclusion>"
  consent_exemption_or_lawful_basis: "pending_verification"
  notice: "<channel_and_content_to_verify>"
  request_handling: "<data_subject_rights_workflow>"
retention:
  start_event: "<trigger_point>"
  period: "pending_legal_verification"
  restricted_use_after_primary_purpose: true
  deletion_after_expiry: "<approved_procedure>"
security_controls:
  - "least_privilege"
  - "approved_recipient_and_channel"
  - "field_allowlist"
  - "minimal_audit_record"
evidence:
  legal_review: "<internal_link>"
  data_flow: "<internal_link>"
  technical_tests: "<internal_link>"
approvals:
  legal_privacy: "pending"
  process_owner: "pending"
review_triggers:
  - "law_amended_or_repealed"
  - "new_processing_purpose"
  - "new_data_field_or_recipient"
  - "retention_change"
~~~

### 6.2. Evidence Recording Rules

Do not just write "complies with Law XYZ." Record the **provision, obligation, data, and necessary link**. Unverified items should show `pending` status, owner name, and due date rather than an unowned legal assertion.

Keep links to original documents/internal records under access control. If legal files involve investigative confidentiality, customer documents, or sensitive ID numbers, restrict read access right at the catalog level; the inventory usually needs only metadata and controlled locations.

## 7. Scenario A: Invoices and Using Data for Marketing

**Assumption:** An e-commerce marketplace sells goods and must issue/retain records under actual tax and accounting regulations applicable to the business. Buyers provide transaction details. Simultaneously, Product wants to use all invoice data to build personalized offer profiles.

### 7.1. Separating Processing Activities

| Purpose ID | Activity | What Must Be Verified | Do Not Automatically Infer |
| --- | --- | --- | --- |
| **P-ORDER** | Receive and fulfill orders | Transaction processing conditions, data needed to provide service | Does not mean sharing with all partners |
| **P-INVOICE** | Create, retain, and provide records when legally required | Applicable text, required fields, obligated entity, retention period | Does not mean retaining every field from the order |
| **P-SUPPORT** | Look up records to resolve valid requests | Which staff need access, which content needs handling | Does not allow all staff to download full profiles |
| **P-ANALYTICS** | Count orders, revenue, aggregate segments | Whether personal data is needed or aggregation suffices | Do not automatically use individual identifiable records |
| **P-MARKETING** | Personalized recommendations and ads | Separate purpose and processing conditions, source, timing, rights | Not automatically legitimized by P-INVOICE |

**Decision point:** Legal/Finance verify exact record requirements. If a rule requires a type of information, use only appropriate information to fulfill that obligation. Simply because a shipping address exists on an order does not mean copying every delivery detail into the invoice store.

### 7.2. Data Flow Map

~~~mermaid
flowchart LR
    U["Customer places order"] --> O["Order system"]
    O --> I["Record generation service<br/>permitted fields"]
    I --> R[("Record store<br/>statutory retention")]
    I --> X["Valid disclosure channel<br/>if requested"]
    O --> A["Aggregate metrics store"]
    O -.-> M["Marketing: purpose<br/>requires separate review"]
    R --> D["Expiry handling<br/>and justified exceptions"]
~~~

The dashed branch reminds us that **Marketing is not yet authorized merely because order data exists**. If the project wishes to proceed, it must define the new activity, verify applicable conditions, and assess risks separately.

### 7.3. Data Fields by Obligation, Not Convenience

Sample discussion on needed vs. unnecessary fields:

| Field Group | Potentially Relevant to Record Obligation? | What Must Be Verified? |
| --- | --- | --- |
| Transaction/record ID, date, amount, subject of transaction | Potentially | Verify against applicable rules, format, granularity |
| Buyer/seller identification details | Potentially in certain cases | Entity type and record type; exact mandatory fields |
| Detailed shipping address | Not by default | Is it actually a mandatory component of the record? |
| Preferences, click history, ad scores | Does not directly serve statutory record obligations | Exclude from P-INVOICE flow; do not "collect just in case" |
| IP, device, access behavior | Not by default | If needed for security/anti-fraud, assess distinct purpose and conditions |

**Do not arbitrarily set a "5-year" or "10-year" limit** without verifying the exact record type, legal entity, rules effective at that time, and calculation method. Records must note the legal source, start milestone, verified duration, expiry action, and remaining exceptions.

### 7.4. If a Buyer Requests Account Deletion

Organizations should avoid either extreme: **"All data must be kept by law"** or **"Once the account is deleted, all records instantly vanish."**

Separate them: account-experience data eligible for deletion goes through the deletion workflow; records still under a valid retention obligation continue to be stored **strictly within mandatory scope and purpose**, with restricted access and clear explanation; related marketing data must be evaluated under its own rights mechanism and conditions. When the obligation ends, evaluate deletion/anonymization and related copies.

## 8. Scenario B: Data Disclosure Request from a Competent Authority

Customer Support receives an email claiming to be from a "competent authority," demanding an export of all names, emails, addresses, and purchase histories for a group of accounts. The sender demands urgent same-day response and provides a personal email address.

**Do not treat an email carrying an agency's name as sufficient proof.** A proper workflow routes this to the accountable team and verifies:

1. **Identity and authority:** Is the agency/signatory genuine and authorized to demand this data category in which case or proceeding?
2. **Basis and form:** Which legal instrument or provision grounds the request; are the format and delivery channel valid under regulations?
3. **Subjects, timeframe, and scope:** Which individuals/transactions, time window, and data fields are specified? Can scope be narrowed to comply without transferring excess data?
4. **Execution method:** Transfer channel, encryption, recipient verification, approvers, deadline, and delivery confirmation.
5. **Notification to individuals:** Are there notice obligations, rights, or disclosure restrictions under rules and specific context?
6. **Evidence retention:** Log request ID, verification result, approver, inventory of data types sent, timestamp, and channel, kept at minimal level.

If conflicts arise over validity, scope, or unusual circumstances, **pause out-of-band sharing and escalate to Legal/Compliance/authorized contact**, rather than sending data under time pressure. Where a valid order requires urgent response, activate the approved emergency workflow without arbitrary delay.

### Illustrative Responsibility Matrix

| Step | Owner | Evidence |
| --- | --- | --- |
| Request intake | Support / Legal intake | Case ID, original document/channel |
| Verify authority and basis | Legal / Compliance | Legal source, scope, format |
| Locate relevant data | Engineering / Data | Dataset list, controlled query output |
| Restrict export and inspect contents | Legal + Data owner + Security | Field allowlist, recipient, scope |
| Transfer via secure channel | Authorized Security / Operations | Execution record and confirmation |
| Record keeping and retention | Legal/Privacy + record owner | Review date, access limits, expiry action |

**Pitfall to avoid:** State agencies acting under their official powers does not turn every private business into a state agency; a business's compliance obligations, if any, must be determined separately from regulations and valid orders.

## 9. Scenario C: HR and Statutory Reporting

A company processes employee data to fulfill statutory reporting, records, labor administration, or other obligations under actually applicable law. At the same time, management wants to use that data to build an internal public productivity leaderboard.

| Activity | Nature to Examine | Privacy by Design Limits |
| --- | --- | --- |
| Preparing and storing info needed for mandatory filings/reports | Must identify provision, fields, and reportable subjects | Only required fields, role-based access, and justified retention |
| Retaining related records per obligation | Must check record types and corresponding periods | Control copies, task-based access, expiry |
| Aggregate reporting for leadership | May be a distinct internal purpose | Prefer aggregation, access controls, and avoid re-identification |
| Building employee surveillance/scoring profiles | Not automatically part of reporting obligations | Separate purpose, conditions, proportionality, transparency, and risks |
| Publishing details on a company-wide dashboard | Not required by default for compliance | Narrow audience or use aggregated figures where appropriate |

Employee data typically involves an unequal power relationship; "consent" or a clause in internal labor regulations does not automatically solve every issue. Examine labor law, data protection law, sector regulations, and actual obligations rather than attaching one generic basis to all HR flows.

## 10. Enforcing Limits in Software

### 10.1. One Obligation, One Verifiable Processing Scope

Data structures should link:

**obligation_id → purpose_id → dataset_ids → approved_fields → approved_recipients → retention_policy → controls/tests**.

Links do not need to live in the same database. The data inventory holds dataset metadata; the purpose/obligation register records purpose and legal source; access policies enforce actual permissions; audit logs record executed actions. Simply labeling an obligation **does not enforce controls on its own**.

### 10.2. Restricting Fields on Export

A pseudocode example illustrating allowlist thinking:

~~~pseudo
function prepareLegallyRequiredExport(request):
    case = verifyLegalRequestAndAuthority(request)
    if not case.valid:
        return denyAndEscalate()

    obligation = loadApprovedObligation(case.obligationId)
    if obligation.missing or obligation.reviewExpired:
        return denyAndEscalate()

    scope = intersect(
        case.allowedSubjectsAndDates,
        obligation.allowedSubjectsAndDates
    )
    fields = intersect(
        case.requestedFields,
        obligation.approvedFields
    )
    if scope.empty or fields.empty:
        return denyAndEscalate()

    data = queryAuthorizedDatasets(scope, fields)
    data = applyAdditionalLegalChecksAndThirdPartyProtections(data)
    transferThroughApprovedChannel(data, case.verifiedRecipient)
    auditMinimalMetadata(case.id, obligation.id, scope, fields)
    return completed
~~~

This is merely **design-oriented pseudocode**. Authority checks, text interpretation, authentication mechanisms, error handling, key management, security requirements, and exceptions must be implemented via approved real processes. Never accept a `"legal=true"` status string from the client as permission to export data.

### 10.3. Preventing Secondary Purpose Use

If a record store serves a mandatory compliance purpose, marketing jobs should not have default read access to it. Designs can use separated data pipelines, aggregate tables, role-/attribute-based access controls, and policy checks at the API/warehouse layer. Avoid copying raw records from the compliance store to analytics out of convenience; every new purpose requires prior review.

### 10.4. Minimizing Logs and Test Data

When accessing/exporting data, audit trails should record enough to investigate **who, when, under which request, which scope, and what outcome**, without automatically duplicating the entire exported payload. Never write tokens, passwords, or sensitive data into shared logs. Dev/test environments should prioritize synthetic or appropriately sanitized data.

### 10.5. Monitoring Changing Obligations

Assign an owner to track legal instruments; changes in law or obligation scope must generate tickets updating field allowlists, retention, notices, vendor flows, documentation, and tests. A field once needed under an old obligation is not necessarily needed forever.

## 11. Transparency and Data Subject Rights

**Not requiring consent** in a legally permitted case **does not mean individuals lose all rights** or that the organization can process silently without limit.

### 11.1. What Information Should Be Provided?

Depending on the legal regime, notices may need to specify the processing entity, data types, purposes, basis/conditions, recipients, retention duration, rights, and contact methods. Where lawful notice restrictions exist (e.g., in certain legal proceedings), legal contacts must verify the **conditions and scope of restriction** rather than applying them blanket-wide.

A sample notice illustrating structure, not production-ready legal text:

> "We process certain transaction record information to the extent necessary to fulfill record retention and disclosure obligations under applicable regulations. Information is accessed or disclosed only to authorized parties within appropriate scope and retained for the mandatory duration. Processing activities for other purposes are described separately."

In a real product, this statement must be supplemented with **specific obligations, data types, recipients, retention periods, and mandatory contents**, never used as a blanket statement to evade transparency.

### 11.2. What If an Individual Withdraws Consent?

Do not process every request as a "delete all" command. Distinguish:

- **Consent-based activities:** evaluate the withdrawal request and consequences under applicable rules.
- **Activities grounded in a qualifying legal obligation:** assess whether the obligation genuinely requires continued processing, which scope, and for how long; do not assert that all data must be deleted or all data must be kept.
- **Activities with separate purposes like advertising:** update/assess processing status under their corresponding basis and rights; never rely on record-keeping obligations to continue advertising.

Under GDPR, the right to erasure carries conditions and exceptions; for example, Article 17(3)(b) addresses processing necessary for compliance with a legal obligation, yet **it is not a blanket exemption** for all account data. Rights of access, rectification, and others must still be assessed under applicable clauses. In Vietnam, non-consent processing under Article 19 and exercising/excepting data subject rights must be evaluated under Law 91/2025/QH15 and related instruments, not mechanically copied from GDPR rules.

### 11.3. Retaining Mandatory Data While Restricting Access

Sometimes part of a record must remain after a user closes their account. In that case, separate obligation-serving data from experience/marketing profiles; disable out-of-scope usage permissions; set an expiry date; control copies; and explain the decision appropriately to the requester.

### 11.4. Grounded and Auditable Responses

Instead of "Cannot delete due to law," a request-handling record should note:

1. Which data portions are retained and for what purpose.
2. Verified basis/conditions and retention period; who owns the evaluation.
3. Which portions can be corrected, deleted, or restricted under applicable rights.
4. Measures limiting access and usage during continued retention.
5. How the decision is communicated and channels for follow-up inquiries per process.

## 12. Retention, Legal Hold, and End of Obligation

A common mistake is turning "must keep certain records" into "keep all related data indefinitely." **Retention must be tied to a specific obligation, record type, and calculation milestone.**

| Question | What to Record in Design |
| --- | --- |
| Why must it be kept? | Source of obligation, provision, covered record types |
| What is kept? | Necessary fields and records; excess fields removed |
| When does counting start? | Trigger event specified by the instrument/applicable conditions |
| Until when? | Verified duration, exceptions, and valid extension scenarios |
| Who may view it? | Necessary roles, export approvals, minimal access logs |
| Where else does data reside? | Primary store, indexes, caches, exports, backups, vendors |
| How is expiry handled? | Deletion, destruction, or appropriate measure; testing and evidence |
| What about disputes / hold orders? | Verified legal hold mechanism, scope, approval, and release point |

**Legal hold** is the operational term for suspending deletion of a data scope when there is a valid basis to preserve evidence or support legal proceedings. Never assume every dispute or audit justifies keeping all data indefinitely. Legal/Compliance must record the basis, approver, dataset scope, start time, review cadence, and hold-release criteria.

### Example: Two Purposes Using the Same Email

The system holds an email for **sending newsletters** and the email appears in **transaction records**. When a user requests stopping newsletters, the team may need to stop marketing processing under applicable conditions; yet the email within the record archive may need to be retained per the verified obligation. Do not copy data from the record store to continue ad campaigns, and do not blindly purge the entire archive if doing so violates a valid retention obligation.

### Backups and Restores

If selective deletion cannot run immediately in backups, there must be protection policies, rotation schedules, access restrictions, and safeguards against **reactivating validly deleted data** during restores. Never assert "backups expire in 30 days" without verifying actual schedules. Copies held by vendors must also fall within review scope.

## 13. Sharing Data to Fulfill Obligations: Controlling Each Recipient

Reporting obligations may entail disclosing data to competent authorities, yet **that does not mean all vendors or partners may receive full datasets**. Whenever a recipient exists, determine:

- **Who receives:** legal entity/agency, contact point, and verified receiving authority.
- **Why they receive:** specific obligation or processing activity; never bundle with secondary purposes.
- **What they receive:** necessary fields, subjects, timeframe, and format.
- **How they receive:** appropriate channel, authentication, access control, encryption, and error checking.
- **How long used and kept:** usage scope, vendor governance terms, recipient's own obligations.
- **Who approves:** authorized contact and evidence.

A technical processor under contract may help an organization fulfill an obligation, yet gains no right to independently use that data to train models or market products. For cross-border transfers or third-party processing, check supplemental framework requirements. Distinguish **disclosures to competent authorities** from **services processed by contractors on your behalf**.

## 14. Risks to Individuals and Impact Assessment

Even when a processing obligation is verified, risks to individuals persist:

| Risk | Impact on Data Subject | Controls to Consider |
| --- | --- | --- |
| Collecting beyond provision | Increases exposed info, unexpected processing | Provision-to-field matrix, API/export allowlists |
| Retaining too long or unknown expiry | Data persists after obligation ends | Retention register, expiry jobs, review owner |
| Disclosing to wrong recipient | Loss of privacy, hard to remediate after transfer | Authority verification, secure channel, dual control when needed |
| Merging mandatory data with marketing | Out-of-purpose reuse, behavioral inference | Segregate permissions/purposes, flow controls, access audits |
| Inaccurate data in mandatory records | Individuals suffer harm from erroneous reports | Data quality checks and correction/amendment workflows |
| Lack of transparency on retained data | Users think data was deleted while records persist | Notices and rights responses under applicable law |
| Over-collecting/disclosing sensitive data | High risk to reputation, health, finances, or opportunities | Review additional conditions, minimize data, restrict access |
| Over-relying on outdated instruments | Storing or sharing under repealed rules | Legal tracking owner, review schedule, and change management |

A **Privacy Impact Assessment (PIA/DPIA)**, where appropriate, must evaluate necessity, proportionality, affected groups, risks, and safeguards. Concluding "there is a legal obligation" **does not mean low risk**. When data is sensitive, large-scale, involves monitoring, or complex sharing, check intensive assessment criteria under the applicable regime.

## 15. Cross-Team Collaboration: Product, Legal/Privacy, Security, and Engineering

| Role | Primary Responsibilities | Handoff Evidence |
| --- | --- | --- |
| **Legal / Privacy / Compliance** | Verify obligation source, applicable regime, conditions, exceptions, subject rights, and impact assessment triggers | Legal memo/decision log, provisions, required actions |
| **Product / Business / Finance / HR** | Describe business outcomes, trigger events, contacts, and existing data | Business workflows, obligation list, actual needs |
| **Engineering / Data** | Verify fields, sources, schemas, flows, storage, secondary systems, and expiry capabilities | Data inventory, data map, implementation plan, and tests |
| **Security** | Enforce access controls, transfer channels, minimal audit, vendor governance, and incident response | Security review, access controls, monitoring, and evidence |
| **Operations / SRE** | Operate data transfers, record storage, backups, deletion, and restores | Runbooks, minimal operational logs, job statuses |
| **Support / QA** | Intake requests, test export fields and data subject rights, protect others' data | Test cases, handling records, and open issues |

**Tie-breaker rule:** If a business team wants to collect everything "just in case of audit," Legal has not yet verified the requirement source, and Security says it can encrypt safely, the team must not treat encryption as sufficient justification. Narrow the request, clarify the provision, test lower-data options, and enable the flow only after conditions are met under the approved process.

## 16. Acceptance Testing and Evidence to Retain

| Test Case | Expected Outcome |
| --- | --- |
| Valid reporting request within exact scope | Only approved records, fields, and timeframe are exported |
| Request for extra fields outside obligation | Rejected or routed for review; never auto-expanded |
| Business account lacking export permission | Cannot read or download data outside assigned tasks |
| Replacing recipient with unknown address | Transfer blocked or requires recipient verification per workflow |
| Obligation expires with no exceptions | Expiry job executes; related storage locations checked |
| Verified legal hold active | Deletion paused within exact scope; unrelated records not kept indefinitely |
| User requests account deletion | Separates obligation-retained data from data eligible for other handling |
| Law or authority requirement changes | Triggers review, updates records, schemas, retention, and tests before new flow opens |
| SDK or log accidentally captures extra data | Drift detected and remediated prior to release / corrective action taken |

Tests should use **synthetic data**, sample documents, and mock endpoints. If real processes must access sensitive data, test outputs should store only minimal metadata/evidence under access control. Operational testing does not replace verifying the lawfulness of the obligation source.

## 17. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| "Company has a contract so that's a legal obligation" | Contractual duties are not statutory obligations under GDPR 6(1)(c) | Verify exact legal source and mechanism; do not conflate |
| "Law requires reporting so we can keep all data" | Obligations have limits on records, fields, and duration | Keep only needed parts for verified period and justified exceptions |
| "No consent needed means no transparency needed" | Other responsibilities may still apply | Check disclosure obligations and specific exceptions |
| "Sensitive data is allowed once 6(1)(c) applies" | Certain categories require dedicated conditions | Check GDPR Art. 9/10 or equivalent provisions |
| "Legally retained data can be used for ads" | Advertising purpose differs from original obligation | Separate activities/bases; verify conditions before reuse |
| "GDPR and Vietnamese law share the exact same bases" | Legal structures and conditions differ | Map per regime, legal text, and timeframe |
| "An agency emailing a request is enough" | Risk of spoofing or ultra vires demands | Verify identity, scope, form, and channel |
| "Hold under legal hold with no review date" | Leads to over-retention and missing ownership | Record basis, scope, approver, review cycle, and release trigger |
| "Account deletion must immediately delete all records" | May conflict with verified retention obligations | Segregate data by purpose, conditions, and retention |
| "Internal policy always requires 10-year retention" | Policy does not replace obligations or necessity review | Verify law, purpose, and clearly justify retention duration |
| "Security certification allows sending full datasets" | Technical measures do not establish lawfulness of sharing | Check recipient, fields, purpose, conditions, and rights |

## 18. Case Study Exercises

### Exercise A — Transaction Records and a Closed Account

A customer closes a shopping account and requests data deletion. The company holds order records, invoices, analytics events, marketing email lists, employee-downloaded CSV files, and backups. Accounting claims invoices must be kept under applicable rules yet has not provided the specific clause or duration.

**Tasks:**

1. Divide the data into distinct purpose groups and assign owners.
2. Write five questions for Legal/Finance to verify record retention obligations.
3. Identify locations to check when handling data eligible for deletion.
4. Draft a sample customer response avoiding promises to delete everything or keep everything before verification.
5. Propose two technical controls preventing the record archive from being used for marketing.

**Guidance:** Separate record obligations from transaction ops, analytics, and marketing; log legal source, record types, duration/exceptions; intake rights within scope; restrict access to record stores; check vendors, exports, and backups.

### Exercise B — Urgent Disclosure Request

An email bearing a regulator's logo demands a file listing all customers and transaction histories sent to a personal email within one hour. The sender warns of fines for delay.

**Tasks:** Design an authority and validity verification workflow, scope-question checklist, secure transfer method once grounded, audit trail to keep, and handling plan if the request is genuinely urgent yet the channel remains unverified.

**Guidance:** Verify through trusted contacts and authorized workflows rather than sending the file outright; check legal text, subjects, timeframe, and fields; use approved channels, protect recipients, keep minimal audit logs.

### Exercise C — HR Reporting and a Public Dashboard

HR must file certain statutory reports. A department head proposes using report data to build a ranking of individual compensation, productivity, and leave status visible to all department managers.

**Tasks:** Distinguish mandatory reporting from employee evaluation; list fields needing isolation; design an aggregate reporting solution; propose Legal and Security review; document risks to employees.

**Guidance:** HR obligations do not grant data viewing rights to unauthorized personnel. Define obligation source and scope; restrict access, aggregate where sufficient, assess risks to workers.

### Exercise D — Data Used During a Security Incident

A vendor reports a potential exposure of customer data. Operations wants to export the entire database to "submit to authorities if needed," despite not yet knowing notification obligations or specific requests.

**Tasks:** Separate technical investigation, notification obligation assessment, and authority disclosure; design a controlled evidence-preservation plan; note points for Legal/Privacy verification; list scenarios triggering impact assessments and regulatory notifications.

**Guidance:** Preserve relevant evidence within needed scope securely; verify obligations/urgency before expanding sharing; never create uncontrolled full database copies merely on the possibility of reporting.

## 19. Checklist Before Using "Legal Obligation" as a Reason to Process

- [ ] Identified applicable country/legal regime, legal entity, and obligated role.
- [ ] Have a specific, effective legal instrument/provision/authority at the time of processing.
- [ ] Purpose and processing operations strictly serve the identified obligation.
- [ ] Demonstrated necessity/proportionality of each field, subject group, and granularity.
- [ ] Considered fulfilling the obligation with less data or fewer recipients.
- [ ] Did not bundle marketing, analytics, model training, or secondary purposes into the original obligation.
- [ ] If using GDPR 6(1)(c), verified the obligation applies to the controller and related conditions.
- [ ] If using the Vietnamese framework, verified Law 91/2025/QH15, Decree 356/2025/NĐ-CP, and actual sector rules; did not substitute GDPR labels.
- [ ] Checked supplemental conditions for sensitive data, vulnerable groups, recipients, and data transfers.
- [ ] Verified transparency notices, data subject rights, exceptions, and explanations appropriately.
- [ ] Defined retention period, legal hold if any, hold-release conditions, and expiry/deletion workflows.
- [ ] Enforced access controls, export limits, recipient verification, and minimal logging.
- [ ] Have a legal reviewer, technical owner, test cases, and decision evidence.
- [ ] Have reassessment triggers when laws, obligations, fields, systems, recipients, or purposes change.

**Completion criteria:** Someone outside the project can trace a processing activity from **obligation source → obligated entity → needed data → purpose and recipients → safeguards → retention → data subject rights → testing evidence**. No critical link is replaced by "because the law requires it" without a source or owner.

## 20. Knowledge Self-Check

1. Is an obligation from a vendor contract sufficient on its own for a GDPR 6(1)(c) basis? Why?
2. Which elements of a data disclosure order/request must be verified before execution?
3. Does "necessary to comply with an obligation" mean collecting all data first and filtering later?
4. Why must retaining invoices be distinguished from using invoice data for advertising?
5. Can GDPR 6(1)(c) be mapped directly to every non-consent case in Vietnam?
6. When a user requests deletion, how do we avoid both violating record retention obligations and over-retaining data?
7. Does a data security obligation automatically allow logging full payloads across all systems?
8. When retention limits change or laws are amended, which documentation and controls must be updated?
9. Why might activities using sensitive data need additional conditions even when a general processing basis exists?
10. Who is responsible for verifying the law, and who is responsible for verifying technical data flows?

**Suggested answers:** (1) Not automatically; contracts differ from statutory obligations. (2) Authority, legal source, form, subjects/scope, channel, and approver. (3) No; process only necessary and proportionate data. (4) Two different purposes, conditions, and rights. (5) No; must evaluate Vietnamese framework and sector laws independently. (6) Separate data by purpose, retention, exceptions, and systems. (7) No; logs also require purpose, controls, and retention. (8) Register, inventory, access controls, data map, policy, tests, notices if relevant. (9) Dedicated rules on data categories/processing conditions. (10) Legal/Privacy/Compliance verify sources and conditions; Engineering/Data/Security verify behavior and controls; Product/business units confirm business need.

## 21. References and How to Use Them

The sources below provide verifiable reference frameworks. When applying to an organization, **read the original texts and verify effective status/amendments at implementation time**, especially sector regulations and applicable procedures:

1. **EU GDPR — Regulation (EU) 2016/679**, especially Articles 5, 6(1)(c), 6(3), 9, 10, 13–17, and related sections: [EUR-Lex, GDPR text](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **European Data Protection Board (EDPB)** — business guidance on lawful data processing, including processing for legal obligations: [Process personal data lawfully](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en).
3. **Vietnam — Personal Data Protection Law No. 91/2025/QH15**, effective 01/01/2026; see Articles 9, 11, 14, 19, and related provisions: [Government Official Gazette](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm).
4. **Vietnam — Decree No. 356/2025/NĐ-CP**, effective 01/01/2026, detailing implementation of the Personal Data Protection Law: [Government Legal Database](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

These sources serve educational and reference purposes. If a sector-specific text mandates filing, reporting, records, or archiving obligations, reference **that exact sector-specific text** rather than treating this reference list as a substitute.

## 22. Key Takeaways and Application

**"Processing to comply with an obligation" is only a meaningful conclusion when you can prove which obligation applies and why the specific processing activity is necessary to fulfill it.** Never use the phrase "required by law" as a generic label to collect extra data, share overly broadly, retain indefinitely, or bypass individual rights.

In your next project, pick **one compliance requirement** and create a record row covering: **legal source → obligated party → purpose → minimum fields → subject groups → systems and recipients → conditions/exceptions → retention → rights → controls and evidence**. Note unverified points, escalate to the proper owner, and test an "out-of-scope request" scenario to ensure the system rejects it. That is how **lawful basis**, *Privacy by Design*, and compliance operations connect into an executable, verifiable process.
