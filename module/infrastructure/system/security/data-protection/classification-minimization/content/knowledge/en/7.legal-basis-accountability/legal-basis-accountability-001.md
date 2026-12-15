# Lawful basis: identifying a lawful basis for data processing and demonstrating accountability

**Lawful basis** is the **legal ground that permits a personal data processing activity to be carried out** within the scope of applicable law. That basis must be tied to a **specific processing purpose**, the necessary data categories, the accountable actor, and the actual conditions of the processing activity. Selecting a label such as "consent" or "contract" in an internal form does not by itself make the activity lawful.

This lesson is in the **Legal Basis and Accountability** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. When designing data classification and minimization policies, lawful basis must be evaluated together with **data inventory, data map, sensitivity labels, purpose limitation, masking, sharing restrictions, retention, data deletion, and copy controls in logs, backups, and test environments**.

The goal of this lesson is to help learners answer:

1. Why must a processing purpose have its legal basis reviewed before collecting or reusing data?
2. How are common lawful bases defined under the GDPR, and why must that exact list not be applied indiscriminately to every country?
3. How do you demonstrate that the chosen basis is appropriate, rather than merely recording a label on a document?
4. When a purpose, provider, data type, or lifecycle changes, where must the decision be re-evaluated?

> **Scope:** The GDPR concepts and examples below are used to teach design methodology. The Vietnam section outlines the legal framework in effect at the time of writing. In real-world application, you must identify the exact jurisdiction, data subjects, industry sector, and relevant version of the law; learning materials do not replace legal review for a specific product.

## 1. Distinguishing lawful basis, purpose, and accountability

Three distinct core questions:

| Concept | Question | Order example |
| --- | --- | --- |
| **Purpose** | What outcome is the data processed to achieve? | Using the address to deliver a placed order. |
| **Lawful basis** | Why does the law permit processing data for that purpose? | In a GDPR-governed scenario, processing necessary for performing a contract may fit delivery. |
| **Accountability** | Who decides, what evidence exists, and how is compliance demonstrated? | Purpose–field–basis matrix, carrier dispatch flow, retention, and review records. |

A purpose that is useful to a business does not necessarily have a valid lawful basis. Conversely, having a lawful basis does not mean **every field** may be collected or data may be reused for **every purpose**.

**Example:** collecting an address for delivery does not automatically permit sending the address to an advertising partner. The advertising flow is a new purpose, involves a new recipient, and may require a different basis/condition. Even when an activity is permitted, you must still evaluate whether the data is genuinely necessary and how long it may be retained.

### A lawful basis does not replace the remaining principles

A processing activity must also satisfy other applicable requirements regarding transparency, fairness, purpose limitation, minimization, accuracy, storage limitation, security, and accountability. Under the GDPR, these principles are stated in Article 5; Article 6 governs the lawfulness of processing.

For example, a user consenting to receive an email newsletter does not make requiring a full date of birth necessary if the system never uses date of birth for the newsletter.

## 2. First determine which legal regime applies

Legal frameworks may differ in how they define lawful bases, consent requirements, exceptions, individual rights, and organizational obligations. A business may be subject to **multiple frameworks simultaneously**, depending on whose data is processed, where operations occur, who is targeted, and the processing behavior.

| Scope assessment step | Questions to clarify |
| --- | --- |
| Data subjects | Whose data is it, which group do they belong to, and are children or sensitive data involved? |
| Locations and actors | Where are the controller/processor, processing unit, providers, and recipients located? |
| Applicable laws | Which aspects of GDPR, Vietnamese law, sector laws, and electronic communications/marketing rules apply? |
| Specific purpose | What is each operation using the data for, and which data is necessary? |
| Timing | Which laws and implementing regulations are in effect when the activity starts and runs? |

**Do not equate** the phrase "the six GDPR lawful bases" with a universal list for Vietnam. The next sections present two frameworks to illustrate the analytical method and points of distinction.

## 3. Six lawful bases under the GDPR — Article 6(1)

The GDPR lists six bases in Article 6(1). You must choose the basis that **genuinely applies** to the **purpose and processing activity under review**. A single system may use different bases for different purposes.

| GDPR basis | When it may be appropriate | Illustrative example | What must be verified |
| --- | --- | --- | --- |
| **(a) Consent** | The individual freely agrees to one or more specific purposes, meeting validity conditions. | Voluntarily opting in to promotional emails. | Consent is specific, informed, demonstrable, and withdrawable; silence is not consent. |
| **(b) Contract** | Processing is **objectively necessary** to perform a contract with the individual or pre-contractual steps at their request. | An address sufficiently detailed to deliver a placed order. | The activity is genuinely needed for the core service, not merely inserted into terms of service for convenience. |
| **(c) Legal obligation** | Processing is needed to comply with a legal obligation applicable to the controller. | Retaining certain transaction details under an actual retention obligation. | Identify the relevant statute, obligation, field set, and retention period. |
| **(d) Vital interests** | Necessary to protect a person's life or vital interests in appropriate circumstances. | Providing necessary data to handle a life-threatening emergency. | Not used for routine operations merely to process faster. |
| **(e) Public task / official authority** | Necessary to perform a task in the public interest or exercise official authority grounded in law. | A competent authority processing data to perform a statutory task. | The task and authority must have a basis in appropriate law. |
| **(f) Legitimate interests** | Necessary for legitimate interests of the controller/third party and not overridden by the individual's rights, interests, and fundamental freedoms. | Certain fraud detection measures, subject to a specific balancing test. | Identify the interest, prove necessity, and assess impact and individual rights. |

**Important limitations:**

- Under Article 6(1), basis (f) **does not apply to processing carried out by public authorities in the performance of their tasks**.
- Bases (c) and (e) are tied to requirements for a legal basis in EU or Member State law under Article 6(3).
- **Legitimate interests** does not mean "the business finds it beneficial"; it requires assessing purpose, necessity, balancing of impact, and the individual's reasonable expectations.
- **Contract** does not automatically legitimize personalized advertising, precise location collection, or any arbitrary clause added to a contract.
- If processing relies on **consent**, you must design proof of consent and handling of withdrawal; do not arbitrarily use a "fallback basis" to continue the exact same activity after an individual withdraws consent.

### Special categories of data require additional conditions

For **special categories of personal data** under GDPR Article 9, an Article 6 basis is **not sufficient**: you must also identify an **appropriate exception condition under Article 9(2)** for that activity. In certain cases involving data relating to criminal convictions and offences, Article 10 sets separate conditions. Do not assume "ordinary consent exists" or "it is encrypted" is sufficient for every type of sensitive data.

For example, if an application only needs to prove a user is **eligible**, consider verifying and storing a **minimal outcome** rather than collecting and storing all raw source data by default; sector-specific legal conditions and demonstrability must still be evaluated.

Official source: [GDPR (EU) 2016/679 — EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), especially Articles 5, 6, 7, 9, 10, 13–14, 25, and 30.

## 4. Legal framework on consent and processing without consent in Vietnam

In Vietnam, the **Personal Data Protection Law No. 91/2025/QH15**, enacted on **June 26, 2025**, takes effect from **January 1, 2026**. Key implementing guidance includes **Decree No. 356/2025/ND-CP**, effective from **January 1, 2026**. When determining grounds for processing, these provisions must be read alongside sector-specific laws and regulations applicable to the concrete activity.

### 4.1. Consent under Article 9

Article 9 of the Personal Data Protection Law governs **consent of the personal data subject**. Key points for system design include:

- Consent must be based on **voluntariness**, and the individual must **clearly know** the types of data, purposes, the controller or controller-and-processor, and related rights and obligations.
- The form of expression must be **clear and specific**, capable of being expressed or verified as prescribed.
- **Each purpose** must be handled clearly; do not force an individual to consent to purposes outside the agreed scope as an attached condition.
- **Silence or non-response is not considered consent**.
- When an individual changes a choice or submits a request, handle it according to the rights, obligations, and exceptions prescribed by law—do not treat an old checkbox as an indefinite right to use data for any purpose.

### 4.2. Cases of processing without consent under Article 19

Article 19 specifies **cases where consent is not required**, including situations to protect life, health, or legitimate rights and interests in circumstances prescribed by law; processing related to emergencies/security and violation prevention; activities of state agencies in accordance with law; **performing an agreement** between the data subject and relevant entities in accordance with law; and other cases prescribed by law.

**It cannot be inferred** that any contract, commercial interest, or security purpose is automatically exempt from consent. Each case requires identifying the **exact statutory conditions**, proving necessity, oversight/safeguard obligations, and other corresponding requirements.

### 4.3. Do not mechanically copy rules across frameworks

| Situation | Appropriate way of thinking |
| --- | --- |
| System governed by GDPR | Map to one of the Article 6 bases and additional conditions if needed; ensure GDPR principles are met. |
| System governed by Vietnamese law | Map to rules on consent, non-consent cases, and related obligations under Vietnamese law—do not merely attach a "legitimate interest" label. |
| Cross-border activity | Identify all genuinely applicable requirements simultaneously; cross-border flows may carry independent obligations distinct from the processing basis. |
| Sector-specific activity | Check sector regulations, notice requirements, security, retention, and relevant individual rights. |

Official references: [Law No. 91/2025/QH15 — Government Legal Documents Portal](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) and [Decree No. 356/2025/ND-CP — Government Official Gazette](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-356-2025-nd-cp-468371.htm). For a real-world case, verify the Vietnamese statutory provisions and effective status at the time of deployment.

## 5. Choose a basis by **purpose**, not by table or application name

A single `customers` table may serve order delivery, invoicing/document issuance, customer support, fraud prevention, and advertising. These purposes may have **different legal bases/conditions**, different field sets, and different retention periods.

| Processing purpose | Candidate data | Example GDPR reasoning | Further clarification needed |
| --- | --- | --- | --- |
| Deliver a placed order | Order ID, recipient, necessary address | Contract, if genuinely needed to perform delivery. | Is a phone number needed? Which fields does the partner receive? |
| Send an optional marketing newsletter | Email, subscription status, and proof | Consent may be appropriate; applicable e-marketing rules must also be checked. | Opt-in flow, consent withdrawal, and minimum evidence retention period. |
| Comply with statutory record obligations | Data fields required by regulation | Legal obligation where a specific statutory ground exists. | Statute, record type, period, and access rights. |
| Detect anomalous API usage | Selected technical signals | Legitimate interests may be considered if conditions are met and a balancing test passes. | Which data is actually needed, monitoring window, and risk to individuals. |
| Analyze daily transaction counts | Date, aggregated counts | First check whether processing as non-identifying statistics is feasible; if still personal data, determine a basis. | Could small groups enable re-identification; who can view reports? |
| Support a customer on an active order | Order ID and verification info | Depends on actual request and relationship with the individual; does not implicitly allow viewing the entire profile. | Caller authentication flow, staff permissions, support log retention. |

These are **assessment examples**, not legal conclusions applicable uniformly to every application. An invoked basis must be tied to **actual facts**, legal scope, accountable parties, and corresponding evidence.

## 6. Process for determining and documenting lawful basis evidence

### Step 1 — List processing activities

Do not start with a `legal_basis: consent` column in a shared file. List **activities with distinct purposes**: account registration, order fulfillment, sending marketing, account protection, reporting, customer support, testing, partner sharing.

Each activity must describe: **who**, **which data**, **does what**, **why**, **where**, and **until when**.

### Step 2 — Identify applicable laws for the activity

Review the data subjects, accountable organization, operating countries/regions, recipients, special data, and sector rules. If unclear, record it as an item requiring legal review—**do not pick the most convenient basis yourself**.

### Step 3 — Test necessity and lower-data alternatives

For each field, answer: "If this field is removed, which specific purpose fails?". Can date of birth be replaced by an age-threshold flag, exact address by region, customer identifier by aggregated metrics, or can creating a warehouse copy be avoided?

**Lawful basis and data minimization must be evaluated together**: having a ground for processing does not permit excessive collection.

### Step 4 — Select the basis/condition that matches reality

- If relying on **consent**, design the choice flow, provided notice, evidence, and withdrawal handling.
- If relying on **contract/agreement**, demonstrate that the data is necessary for a specific obligation or request, not merely listed in terms of service.
- If relying on a **legal obligation**, point to the applicable enactment and obligation content.
- If invoking **GDPR legitimate interests**, document the interest assessment, necessity, rights balancing, and impact-mitigation measures.
- If invoking **emergency, vital interests, or public authority**, record the situation, authority, conditions, timing, and usage limits.

### Step 5 — Record the decision and uncertainty

Records must show **who decided, decision date, legal ground, and evidence**. When conditions remain unverified or opinions differ, set status to **needs review** instead of marking "approved" just because data already exists in the system.

### Step 6 — Turn decisions into technical behavior

Legal conditions require enforcement mechanisms: purposes and individual choices are separated, APIs restrict fields, recipients have appropriate permissions, logs are filtered, retention is defined, and deletion requests propagate to relevant copies.

### Step 7 — Verify before release and after system changes

Reconcile forms/consent, APIs, queues, DBs, BI, vendors, and actual logs against the decision record. When a new purpose, new data, recipient change, or retention modification occurs, reopen the assessment.

```mermaid
flowchart TD
    A["Processing activity and specific purpose"] --> B["Identify applicable legal regime and scope"]
    B --> C["Field set, sensitive data, recipients, retention"]
    C --> D{"Can processing be avoided or use less data?"}
    D -- "Yes" --> E["Eliminate, minimize, or aggregate"]
    D -- "No" --> F["Keep only necessary data"]
    E --> G["Map against applicable legal basis / conditions"]
    F --> G
    G --> H{"Sufficient grounds and evidence?"}
    H -- "Not yet" --> I["Supplement assessment or redesign"]
    I --> C
    H -- "Yes" --> J["Record decision, owner, controls, and retention"]
    J --> K["Test, deploy, and monitor changes"]
```

## 7. Designing purpose-specific, verifiable consent

When an activity genuinely relies on consent, the UI and backend must enable the organization to **prove what the user consented to and when**.

**Example:** a checkout screen includes an option to subscribe to a marketing newsletter. Making a purchase should not be treated as consent to marketing emails. Give users a separate choice, clearly state what they will receive, and provide a way to change their choice as required.

An illustrative record:

```json
{
  "subject_ref": "sub_8f20",
  "purpose_id": "marketing_newsletter",
  "consent_notice_version": "newsletter-2026-01",
  "choice": "granted",
  "recorded_at": "2026-11-30T06:00:00Z",
  "capture_channel": "web_checkout"
}
```

This model is only **one way to store evidence**; it does not mean every organization must store those exact fields or use direct personal identifiers. The evidence set, access permissions, and retention period must be determined by actual obligations. Do not record full sessions, IPs, fingerprints, or form payloads beyond necessity just to "ensure we have evidence".

### When a user changes or withdraws consent

A technical flow needs consistent handling:

1. Authenticate the person performing the action at an appropriate assurance level.
2. Update the choice **per purpose** with timestamp and status.
3. Prevent new dispatch jobs/events for the withdrawn purpose and handle pending queues.
4. Notify or synchronize status to relevant processors if needed.
5. Evaluate deletion, minimization, or retaining minimal grounded evidence; do not blindly delete data needed for another valid obligation.
6. Verify actual behavior and whether stale jobs, caches, or backups could reintroduce outdated state.

Under the GDPR, Article 7(3) provides that withdrawal of consent does not affect the lawfulness of processing based on consent **before its withdrawal**, and withdrawing must be as easy as giving consent. Detailed rules under other legal systems must be checked separately.

## 8. When the basis is not consent: proving "necessity"

A common mistake is using the word "necessary" as the sole explanation. Concrete **reasoning and evidence** are required.

### Contract / agreement

If delivery requires an address to ship goods to a customer, record:

- The specific transaction or service requested by the individual.
- Why home delivery cannot be performed without the address.
- Minimum granularity: the address is collected only at the delivery step; choosing pickup at a collection point may require a different field set.
- Which recipients truly need this field; for example, the analytics team does not need the full street address.
- When the need ends and the ground for retaining a subset of data, if any.

If a product wants to collect `birth_date` just to deliver ordinary household items with no age requirement, writing "to perform the contract" does not prove necessity.

### Legal obligation

To invoke a legal obligation, the record must link to the **genuinely applicable obligation**, specifying required documents/fields, retention period, and permitted scope of use. An internal company policy **does not turn itself into a legal obligation**.

### Legitimate interests under the GDPR

A **Legitimate Interests Assessment (LIA)** typically examines three areas:

| Area | Question |
| --- | --- |
| **Purpose test** | Is the pursued interest specific and lawful? Who benefits? |
| **Necessity test** | Is the activity genuinely necessary for that interest; is there a less intrusive alternative? |
| **Balancing test** | Do the individual's rights, freedoms, and interests override the invoked interest? Consider reasonable expectations, sensitivity, risks, vulnerable groups, and safeguards. |

The outcome should not simply say "balanced, passed". It must state rejected alternatives, retained data, the individual's right to object where applicable, transparency measures, and re-review conditions. A GDPR LIA **must not be used as a substitute label** for non-consent grounds under Vietnamese law.

## 9. Lawful basis and sensitive data, children, and inferred data

Validity often requires **deeper assessment** when data or subjects have special characteristics. This is where classification helps prioritize review.

| Situation | Why attention is needed | Recommended data design |
| --- | --- | --- |
| Health, biometric, or specially sensitive data | May face additional legal conditions and stricter controls. | Accept only strictly necessary fields/outcome flags; restrict storage locations and recipients. |
| Children's data | Rules on rights, consent/representation, and safeguards may differ. | Avoid unnecessary identification and tracking; review age verification and appropriate workflows. |
| Inferred data or risk scores | May reveal sensitive traits or strongly affect individuals even without a name. | Define purpose, generation source, accuracy, retention, and explainability. |
| Indirectly identifiable data | Device IDs, cookies, order IDs, or attribute combinations may link to a person. | Do not assume data is non-personal without assessing identifiability. |
| Cross-border sharing | May carry separate obligations on data transfers and recipients. | Build a data map; clarify roles, scope, storage locations, and transfer requirements. |

**Masking, pseudonymization, and encryption** reduce certain risks but do not by themselves create a lawful basis. A hashed identifier can still be personal data when re-linking is possible. Conversely, once aggregated data is genuinely non-identifiable in the applicable context, the assessment may change; do not claim anonymization merely because names were stripped.

## 10. Linking lawful basis to data inventory and data map

Legal records must connect to **actual flows and copies**; if they sit only in a memo, developers struggle to translate them into technical limits.

Consider an illustrative data flow for an online store:

```mermaid
flowchart LR
    U["Customer"] --> O["Checkout API"]
    O --> DB[("Orders DB")]
    DB --> SH["Shipping Adapter"]
    SH --> P["Shipping Partner"]
    O --> EV["Event Broker: order ID + status"]
    EV --> BI["Aggregated Metrics"]
    O --> LG[("Minimal metadata logs")]
    DB --> BK[("Policy-governed backups")]
    U --> MC["Newsletter opt-in"]
    MC --> ML["Mailing List"]
```

Build the matrix by **purpose**, rather than assigning one blanket basis to the `Orders DB` node:

| Flow / activity | Purpose | Necessary fields | Legal conditions to evaluate | Lifecycle / copies |
| --- | --- | --- | --- | --- |
| `checkout_to_orders` | Create and process orders | Order ID, relevant order/delivery info | Contractual/agreement relationship and applicable law. | DB, backup, logs; defined retention milestones. |
| `orders_to_shipping` | Delivery | Name/address/phone **if needed** for delivery method | Processing scope matching delivery purpose and sharing obligations. | Data at partner under agreement and law. |
| `orders_to_metrics` | Count daily orders | Date and aggregated metrics | Assess whether still personal data; if so, determine basis. | Aggregated dataset; separate retention limit. |
| `checkout_to_newsletter` | Send marketing info | Email and choice status | When consent-based, prove consent per purpose. | Stop sending on choice change; manage evidence. |
| `orders_to_logs` | Error diagnosis | Correlation ID, error code, latency | Assess basis/conditions for operational purpose. | TTL and PII/token filtering before writing. |
| `orders_to_backup` | System recovery | Data sufficient for valid recovery needs | Identify relevant purpose and safeguard/storage obligations. | Retention limit, restore permissions, handling deleted data. |

**Note:** the same `email` may serve order communications and marketing; the two purposes must be managed separately even if the data physically resides in the same table. Opting out of marketing does not automatically require deleting an email still needed for an order; conversely, retaining an email for order processing does not permit continuing promotional messages.

## 11. Accountability records: what evidence should be kept?

**Accountability** under the GDPR includes responsibility for compliance and the **ability to demonstrate compliance** under Article 5(2). In practice, records must allow a reviewer to answer: *Who authorized this activity, on what basis, with what data, for whom, and for how long?*

A concise per-activity record may contain:

| Record field | Meaning |
| --- | --- |
| `processing_activity_id` | Unique ID for the activity and its versions. |
| `purpose` | Specific, verifiable purpose. |
| `applicable_regimes` | Legal regimes that have been assessed. |
| `legal_basis_assessment` | Applicable provisions/bases and rationale per legal regime. |
| `data_categories` | Fields/data categories and sensitivity classification. |
| `necessity_rationale` | Why each data group is needed; lower-data alternatives considered. |
| `controller_processor_roles` | Decision-making entity and executing processors. |
| `recipients_and_locations` | Systems, partners, processing regions, and transfer flows. |
| `transparency_and_rights` | Information provided to individuals and how applicable rights are handled. |
| `retention_and_deletion` | End-of-need triggers, retention obligations, deletion mechanism, and related copies. |
| `evidence_refs` | References to notices, contracts, LIAs, consent records, tests, and diagram versions. |
| `owner_review_status` | Accountable owner, status, approval date, and next review date. |

Example metadata for the **newsletter sending purpose**:

```yaml
processing_activity_id: newsletter_signup
purpose: "Send newsletter emails chosen by the recipient"
data_categories:
  - email_address
  - consent_status
applicable_regimes:
  - "Determine by actual user scope and operations"
legal_basis_assessment:
  status: "pending_legal_review"
  candidate: "consent"
  explanation: "Optional newsletter; applicable regulations must be checked"
minimization:
  collect: [email_address]
  avoid: [date_of_birth, home_address, full_profile]
recipients:
  - "Approved email delivery service"
retention:
  active_subscription: "Per newsletter need and approved policy"
  evidence_after_opt_out: "Determine per applicable obligations/policy"
controls:
  opt_out_by_purpose: true
  log_full_email_by_default: false
  review_vendor_retention: true
owner: "product_newsletter"
evidence_refs:
  - "notice-version-id"
  - "consent-flow-review"
  - "provider-contract-id"
```

The value `pending_legal_review` is an **unapproved status**, not evidence of permission to deploy. This template does not require storing statutory texts or sensitive personal data inside the YAML itself. Keep only **necessary references and metadata** in the inventory document.

### Store accountability records minimally

"Being accountable" does not mean keeping every IP address, browser payload, request body, and activity history indefinitely. Evidence should be designed to be **purpose-bound, sufficiently verifiable, time-limited, and access-controlled**. Documents containing personal data are also assets that require classification and lifecycle management.

## 12. When purposes or conditions change

A lawful basis assessed at design time does not guarantee every future version remains appropriate. Certain changes must reopen review:

- **Adding a new purpose:** using transaction data for advertising, model training, or individual behavioral profiling.
- **Adding sensitive fields/data:** collecting precise location, biometrics, identity documents, health data, or combining sources that create new identifiability.
- **Changing recipients:** integrating third parties, analytics SDKs, webhooks, or transferring data to a new region.
- **Changing processing methods:** profiling, automated decision-making, cross-service identifier linking.
- **Extending retention:** keeping logs/backups/warehouses beyond the original purpose.
- **User choice changes:** withdrawing consent, objecting, or requesting deletion/rectification under applicable rights.
- **Legal or regulatory changes:** confirming new conditions and updating technical mechanisms.

A change review model:

```text
Change request
  -> identify old purpose and new purpose
  -> check applicable laws and accountable parties
  -> re-evaluate necessity, classification, and recipients
  -> determine basis and safeguards for the new purpose
  -> update notices, user choices, and contracts as needed
  -> update data inventory, data map, retention, and tests
  -> approve according to impact level
  -> deploy and verify in practice
```

If processing continues for another purpose, conditions on **purpose compatibility and further use** must be evaluated under the applicable legal regime; never assume the initial lawful basis automatically follows the data everywhere.

## 13. Specific responsibilities of each role

| Role | Common responsibilities in the process |
| --- | --- |
| **Business/product owner** | State the purpose, justify business need, define feature scope, and handle purpose changes. |
| **Data owner** | Inventory data categories, classification, purposes, recipients, retention, and copy obligations. |
| **Legal/privacy/compliance** | Assess applicable legal regimes, bases, special conditions, notices, individual rights, and other required conditions. |
| **Architect/backend/data engineer** | Design API/event schemas, field restrictions, access controls, sharing flows, and data deletion. |
| **Security/SRE/operations** | Protect logs, backups, keys/secrets, monitoring, recovery, and retention enforcement. |
| **QA/test** | Verify consent flows, rights, processing-stop conditions, payload limits, and test data. |
| **Processor/vendor** | Execute within assigned scope and applicable legal/contractual obligations; provide operational info needed for inventory, monitoring, and request handling. |

Specific legal roles and responsibilities must be determined by the **definitions of each applicable legal regime**, not solely by internal job titles. One organization may decide purposes in one flow while acting as a processor following instructions in another.

## 14. Common mistakes

**"We can process anything as long as there is a checkbox."** Consent must be valid, specific, and aligned with the purpose. An option to receive a newsletter does not justify collecting home address, location, or purchase history unnecessary for the newsletter.

**"The user agreed to the Terms of Service, so all data is necessary for the contract."** Writing a clause into a contract does not by itself prove each data field is necessary to deliver the service under applicable law.

**"Legitimate interests is a universal global basis."** It is a specific basis under the GDPR and certain frameworks with similar provisions; that label cannot be applied directly in Vietnam while disregarding laws currently in force.

**"Good security means we don't need a lawful basis."** Encryption, masking, IAM, and auditing are security controls; they do not replace a processing ground or purpose limitation.

**"One table can only have one lawful basis."** The same field may serve multiple purposes, each requiring its own analysis. Mixing data across purposes must be avoided.

**"Withdrawing consent means deleting all of that person's data immediately."** Request handling and deletion must consider **all purposes, retention obligations, and valid exceptions**. Nor may a consent-based purpose continue after consent is withdrawn without re-examining lawfulness.

**"Deleting from the primary table ends the obligation."** Copies in caches, search indexes, queues/DLQs, exports, vendors, logs, and backups have different lifecycles; appropriate mechanisms and processing evidence are required.

**"No name collected means no personal data."** Session IDs, IPs, device IDs, and combined events can identify or link to an individual, depending on context and applicable law.

## 15. Practical exercise: separating purposes in an ordering application

**Context:** An online store processes:

- `email`, `recipient_name`, `delivery_address`, `order_id` for delivery.
- `invoice_info` to issue and retain mandatory records per applicable requirements.
- `email` and `purchase_history` to suggest personalized ads.
- `ip_address`, `request_id`, `error_code` to detect errors and anomalous activity.
- Copies of order data into a warehouse and staging environment.

The product team proposes attaching **a single "consent" label to the entire `customers` table** and keeping all fields for five years.

**Tasks:**

1. Split into distinct processing activities by purpose and state the basis/conditions to verify **if GDPR applies**. If deployed in Vietnam, describe how to identify corresponding conditions under Vietnamese law.
2. Identify which fields should be restricted or removed in each activity and why.
3. Design an evidence matrix to retain for at least two purposes.
4. Explain how to handle a customer opting out of advertising while an order still needs delivery.
5. Identify which copies must be reviewed before concluding data deletion is complete.

### Suggested solution

| Activity | Assessment direction | Proposed minimization |
| --- | --- | --- |
| Order delivery fulfillment | Under GDPR, assess contractual necessity; under Vietnam law, assess processing under agreement and applicable statutory conditions. | Collect only contact/delivery info needed for the delivery method; do not pass purchase history to the carrier. |
| Mandatory record retention | Under GDPR, assess legal obligation; in Vietnam, check retention duties under sector laws. | Retain only fields/records actually required by the obligation and for the appropriate period. |
| Personalized marketing | Separately evaluate valid basis, notice, choice, and applicable marketing rules. | Do not reuse purchase history or send to partners by default without grounds; collect strictly by purpose. |
| Security and operations | Assess basis under legal regime, necessity, and impact; consider less intrusive monitoring measures. | Use error codes, timestamps, and sufficient technical signals; do not log every request body. |
| Analytics/staging | Evaluate purpose and recipients, especially feasibility of aggregated/synthetic data. | Warehouse stores only fields needed for analysis; staging prioritizes synthetic data. |

If the customer cancels advertising, stop advertising jobs and handle data/copies **dedicated to the advertising purpose**, while confirming which other purposes retain valid grounds to continue serving the order or mandatory record retention. The matrix must clearly show **referenced provisions, approver, choice change/withdrawal conditions, retention, and recipients**.

Copies to review may include primary DB, read replicas, caches, queues, logs, warehouse, exports, marketing/shipping providers, backup snapshots, and staging. Do not claim all copies are deleted immediately if backup architecture or third parties do not yet support it; document actual policy and practical limitations.

## 16. Lawful basis and accountability review checklist

- [ ] Listed **specific processing purposes** instead of picking one basis for the entire database.
- [ ] Identified the **applicable legal regime and effective dates**.
- [ ] Mapped processing bases/conditions against **actual facts and evidence**.
- [ ] Checked additional conditions for sensitive data, children, or special processing where applicable.
- [ ] Every data field has a necessity rationale; removal, reduction, outcome flags, or aggregation considered.
- [ ] Assessed transparency, individual rights, consent/withdrawal, or objection conditions where relevant.
- [ ] Recorded accountable owner, reviewer, relevant provisions, and approval status.
- [ ] Recorded recipients, third parties, processing regions, copies, and necessary data lineage.
- [ ] Retention, deletion, or restriction of use defined **by purpose and obligation**, including logs, backups, and tests.
- [ ] Tests exist ensuring APIs/events contain only necessary fields and logs do not record unnecessary PII/tokens.
- [ ] Changes in purpose, schema, recipients, or law trigger re-evaluation.
- [ ] Evidence exists for post-deployment verification and mechanisms exist when reality diverges from design.

## 17. Legal and guidance references

The sources below are **starting points for cross-referencing provisions**, not a substitute for determining legal scope for each activity:

1. **European Union:** [GDPR — Regulation (EU) 2016/679 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). See Article 5 (principles and accountability), Article 6 (lawfulness of processing), Article 7 (conditions for consent), Articles 9–10 (special data categories), Articles 13–14 (information to be provided), Article 25 (data protection by design), and Article 30 (records of processing activities).
2. **European Commission:** [Legal grounds for processing data](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/legal-grounds-processing-data_en) — explanation of processing grounds under the GDPR.
3. **Vietnam:** [Personal Data Protection Law No. 91/2025/QH15 — Government Legal Documents Portal](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), enacted June 26, 2025, effective January 1, 2026; especially Article 9 and Article 19.
4. **Vietnam:** [Decree No. 356/2025/ND-CP — Government Official Gazette](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-356-2025-nd-cp-468371.htm), effective January 1, 2026, detailing several articles and implementation measures of the Personal Data Protection Law.

Lawful basis is applied accountably only when **each purpose has a clear ground, data is limited to what is sufficient, recipients and copies are controlled, retention periods are justified, and every decision can be demonstrated**. Accountability lies in consistency among documentation, design, and the running system.
