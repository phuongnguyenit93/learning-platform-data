# Contractual purpose: binding third-party data usage limits

## Learning objectives

After this lesson, learners can:

1. Explain **contractual purpose** as the way to define and bind permitted data processing purposes when sharing data with vendors, partners, service providers, processors/subprocessors, or other recipients.
2. Distinguish **business purpose, legal basis, contractual processing instructions, technical access permissions, data subject consent, scope of use, and retention policy**; never treat these concepts as equivalent.
3. Write a **permitted-purpose schedule** explicitly binding use case, data categories, data fields, data subjects, actions, recipients, product/feature, and timeframe.
4. Recognize secondary purposes that require separate evaluation: **product improvement, AI training/evaluation, profiling, advertising, data enrichment, analytics, telemetry, support, and fraud monitoring**.
5. Distinguish party roles—**controller/processor, independent controllers, or joint controllers**—according to actual processing activities and applicable frameworks, rather than relying solely on contract labels.
6. Design workflows for **purpose changes, approval, objection/termination, subcontracting, onward sharing, data location, retention, deletion, and offboarding**.
7. Translate agreed purposes into **data field allowlists, resource/tenant scopes, provider feature configurations, IAM, API egress controls, messaging contracts, masking, and lifecycle automation**.
8. Evaluate **evidence, audits, sample contracts, negotiation checklists, and violation cases** within verifiable scope.
9. Build examples in **YAML, SQL, Spring Boot-style pseudocode, Mermaid, Gherkin, and test suites** for purpose-bound data sharing.
10. Recognize the limits of a good contract: **clauses alone do not prevent systems from sending raw payloads, providers from misusing purposes, or copies from being retained past expiry** without enforcement and monitoring.

> **Principle:** "Only use data to provide the service" is a starting point, not a clear enough scope for all cases. You must specify **the exact service/feature, processing activities, minimum data groups, who may receive them, and permitted actions**, along with an approval workflow when new purposes arise. Contracts create obligations and accountability; software, IAM, data catalogs, testing, and audits must turn those obligations into real controls.

This lesson belongs to the **Third-party** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scope; applying masking, collection limitation, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

**Legal disclaimer:** Examples of contracts, DPAs, controller/processor roles, and retention below are educational, **not legal advice or ready-to-execute clauses**. Obligations depend on the applicable jurisdiction, data categories, party relationships, processing basis, product, industry, signed terms, and evolving regulations. Legal/data protection teams and authorized owners must verify before using in real contracts.

## 1. What is contractual purpose?

**Purpose** in a contract is a verifiable description of **why a third party is permitted to receive and process data**. It must be clear enough to distinguish appropriate actions using necessary data from out-of-purpose actions.

For example, an e-commerce company hires a delivery notification service.

- Permitted purpose: send delivery status notifications to the right recipient per business request.
- Necessary fields: approved contact channel, template, status, and delivery reference.
- Potentially permitted activities: receive request, send notification, handle retries, retain minimal audit records for the approved duration.
- Activities **not automatically permitted**: building customer profiles for advertising, selling contact lists, training AI models on notification content, or sharing with another enrichment partner.

### 1.1. Purpose is not a marketing description of the service

A phrase like "enhance user experience" can be too broad to determine what a vendor may do with raw emails, support notes, and location history. Purposes must be decomposed into **specific processing behaviors**, bounded by data categories and recipients.

### 1.2. Purpose must correspond to actual necessity

If a vendor only needs daily order totals, sending the entire customers table with emails, phone numbers, and addresses is difficult to justify under that necessity. **Necessity and minimization** must be demonstrated in the data-flow contract.

### 1.3. Contract purpose is not automatically an access permission

A clause allowing a provider to process data to send emails **does not automatically grant** every provider service account permission to query the entire customer database. Runtime permissions must be minimal per service feature and action.

### 1.4. Purpose does not turn received data into an unlimited asset

After receiving data, the third party remains bound by permitted purposes, retention, confidentiality, subprocessor obligations, and other applicable rules. Having data in storage does not mean having the right to reuse it for other purposes.

## 2. Distinguishing purpose, legal basis, consent, and processing instruction

| Concept | Core question | Should not be equated with |
|---|---|---|
| Business purpose | Why does the organization need the processing activity? | Right to use all data |
| Contractual permitted purpose | What is the vendor permitted to use data to do? | Automatic legal basis for all parties |
| Legal basis | What is the basis for processing under applicable rules? | A line `allowed=true` in a DPA |
| Data subject consent | Where applicable, what scope did the subject agree to? | Approval for all third-party reuse |
| Controller instruction | How is the processor specifically instructed to process? | Right to decide secondary purposes independently |
| Confidentiality | Who must not disclose/read the information? | Necessity or authorization per purpose |
| IAM/API scope | Which endpoints/actions can a workload call? | Vendor permitted to use data for any purpose |
| Data retention | Until when and why is a copy kept? | Right to continue ordinary processing |
| Data residency/transfer | Where is data located and how is it transferred? | Approved usage purpose |
| Privacy notice | What is the data subject informed of? | Enforcement mechanism or complete contract |

### 2.1. A contract does not legalize an unlawful purpose

Two businesses signing a clause "may use data for any purpose" does not make processing compliant if legal requirements, transparency, proportionality, or subject rights are lacking. The lawfulness of the activity must be assessed separately.

### 2.2. Consent does not replace every basis

Not every business operation relies on consent; valid conditions depend on regulations and use cases. However, if a specific purpose requires consent and consent is withdrawn, the pipeline must respond per applicable obligations, not continue merely because the vendor contract has not expired.

### 2.3. Instructions must be sufficiently specific

When a vendor processes under customer instructions, you must define instruction scope, duration, data, subjects, actions, and valid exceptions. An instruction via email/console or ticket may be part of an agreed workflow, but should not silently override signed contractual limits.

### 2.4. Technical allowlists help but are insufficient

A YAML policy stating `purpose=NOTIFY_SHIPMENT` does not determine legal basis or privacy notice validity. Software enforces the scope approved by owners and relevant teams.

## 3. Third-party roles per processing activity

### 3.1. Processor-like processing

A provider may process customer data per instructions to send emails, store documents, or support operations. Purpose scope generally needs to be clear so the provider does not use raw data for its own goals outside approved conditions.

### 3.2. Independent controller-like processing

A partner may independently determine purposes and means for a specific activity, such as using lawfully received data for its own defined obligations. Notice responsibilities, processing basis, sharing, and rights fulfillment must then be assessed according to the actual role, not just a processor-style DPA.

### 3.3. Joint-control situations

Two parties may jointly determine certain purposes/means in an activity. Do not automatically conclude joint control just because there is an API integration or shared customers; analyze actual operations and applicable regulations.

### 3.4. One vendor, multiple roles

A SaaS provider may process customer content under instructions to operate the service while using account/billing/security telemetry under separate mechanisms. Review **purposes per data category and activity**, rather than assigning one role to all copies.

### 3.5. Role matrix

| Activity | Must verify | Why it matters |
|---|---|---|
| Send order notification | Under what instructions does the vendor process? | Instructions, fieldset, retention |
| Vendor billing processing | Who determines the purpose? | Different basis and disclosures |
| Provider security telemetry | Which purposes/exceptions apply? | Audit, abuse detection, storage |
| Product improvement | Is using customer content permitted? | Secondary use |
| AI training/evaluation | Data categories, model/provider, opt-in/out? | Different derivatives and retention |
| Partner enrichment | Independent recipient or subcontractor? | Onward disclosure and obligations |

### 3.6. Do not let contract names obscure actual operations

Calling a party a "service provider" does not determine legal rights and roles. Examine who chooses the purpose, data fields, downstream recipients, and usage, then apply the appropriate contract structure.

## 4. Where do contracts sit in data-flow architecture?

~~~mermaid
flowchart TD
    U["Business owner identifies purpose"] --> C["Classify data and justify necessity"]
    C --> D["Legal/privacy/security contract review"]
    D --> R["Approved purpose, fieldset, recipient registry"]
    R --> G["Trusted outbound policy gate"]
    G --> E{"Permitted purpose and fields?"}
    E -- "No or unknown" --> X["Deny/defer with safe evidence"]
    E -- "Yes" --> P["Minimized third-party payload"]
    P --> V["Approved vendor service feature"]
    V --> S["Approved subprocessors if applicable"]
    V --> O["Outputs, logs, caches and backups"]
    S --> L["Retention, deletion, incident, audit"]
    O --> L
    L --> M["Monitor contract and runtime drift"]
    M --> R
~~~

### 4.1. Contract–policy–runtime mapping

- **Contract:** Defines rights/limits and obligations between parties.
- **Purpose registry:** Turns clauses into a reviewed catalog of features, data, actions, roles, recipients, and versions.
- **Policy enforcement:** Prevents payloads/fields/recipients from exceeding the registry, accounting for current restrictions.
- **Monitoring/evidence:** Determines actual effective scope, copies, and exceptions.

### 4.2. A clause does not stop a serializer

If an SDK sends an entire CustomerEntity, the vendor may still receive email, address, and payment metadata even if the contract only permits sending status. Bugs must be prevented **before egress**, followed by incident handling if already sent.

### 4.3. Distinguish intended flow from actual copies

The data map must include request payloads, responses, provider caches, retries, DLQs, logs, support tickets, backups, AI features, exports, subprocessors, and client copies when present. Purpose clauses must be reconciled against **actual processing targets**, not just the first API endpoint.

### 4.4. Do not share just because the vendor can store it

A SaaS feature allowing arbitrary JSON upload does not prove every field has business necessity. **Technically permitted to store** differs from **permitted to transfer under contract and authorization**.

## 5. Writing clear and testable permitted purposes

### 5.1. From vague description to use case

Vague: "Provider may process Customer Data for operating and improving services."

Structurally clearer: "For the delivery notification feature, the provider processes only the fields approved in Schedule A to deliver transactional notifications to verified recipients, and performs necessary error handling/anti-abuse per Schedule B; any use of raw customer content for advertising, data enrichment, or model training is out of scope unless separately and validly approved."

This is an **illustrative paraphrase for review**, not a ready-to-enforce clause template or an obligation of any real vendor.

### 5.2. Purpose must have boundaries

~~~text
purpose_id
business_outcome
service_and_feature
authorized_processing_activities
forbidden_uses
approved_data_categories_and_fields
data_subject_and_tenant_scope
approved_recipient_class
subprocessor_onward_flow
processing_locations_when_applicable
time_anchor_and_retention
outputs_and_derived_data
review_and_change_trigger
contract_schedule_and_policy_version
~~~

### 5.3. Positive permissions and negative restrictions

A permitted use clearly specifies what may be done. A prohibited-use schedule helps block common assumptions: resale, profiling, ad targeting, model training, out-of-scope analytics, unapproved onward sharing, combining data with other datasets, and retention beyond expiry.

### 5.4. Do not promise absolute bans on what the service strictly needs

Cloud/SaaS services may need to process logs/security telemetry to operate and secure the platform. Define **metadata types, purpose, retention, and permissions** for approved exceptions; vaguely banning all logging may be unworkable, while approving all raw-body logging is overly broad.

### 5.5. Balanced purpose granularity

Too broad ("improve everything") is hard to enforce. Too granular down to every byte makes operations unworkable. Tie to **business process + service feature + dataset + data action + recipients** at a manageable and testable level.

## 6. Building a purpose inventory by vendor and feature

| Hypothetical provider/feature | Purpose under review | Minimum data | Easily over-expanded |
|---|---|---|---|
| Transactional email | Send order notification | Channel, template, status code | Marketing profile/enrichment |
| Delivery partner | Complete delivery trip | Scoped assigned stop/contact | Downloading full customer history |
| CRM case handling | Resolve open ticket | Case scope and approved notes | Profiling all customers |
| Object storage | Store business files | Approved file and metadata | Using files for AI training |
| Fraud processor | Detect risky transactions | Scoped risk signals | Selling enriched score |
| Analytics SaaS | Approved KPI reporting | Necessary aggregates/dimensions | Cross-purpose individual targeting |
| Cloud logging | Monitoring, security | Safe event metadata | Full payload profiling |
| Support troubleshooting | Diagnose technical case | Sanitized reproduction | Unlimited raw database dumps |
| AI summary | Summarize authorized ticket | Authorized excerpts | Unapproved model improvement/training |
| Payment processor | Process payment | Required payment action data | Advertising use outside purpose |

These providers/use cases are hypothetical. If a processor needs more fields to fulfill delivery/payment, necessity and corresponding contract terms must be proved—do not alter approved scope just because the SDK supports it.

### 6.1. One vendor, multiple purposes

Do not manage via a single boolean `vendorApproved`. A vendor approved for transactional email is not automatically approved to use all data for ad tracking or AI training.

### 6.2. One purpose, multiple processors

An order notification may pass through a queue, email provider, subprocessor, and log platform. The purpose chain must check **every onward path** and copies outside the system of record.

### 6.3. One dataset, multiple independent purposes

CustomerEmail might be used for support contact and delivery notification under different conditions; do not turn an existing dataset into reusable permission. Different activities may require different legal bases/notices and retention.

### 6.4. The registry should be versioned

New contracts, new features, new schemas, or tenant changes must generate a review event. A list in a wiki does not automatically detect effective API egress exceeding purpose.

## 7. Purpose-to-field necessity matrix

### 7.1. Commerce example

| Field | Order notice | Delivery | Support ticket | KPI analytics | AI support |
|---|---|---|---|---|---|
| opaqueOrderRef | Scoped | Scoped | Case-scoped | Not by default | Case-scoped |
| orderStatus | Yes | Yes | When needed | Aggregate | When needed |
| customerEmail | Approved delivery channel | Per case needing contact | When needed | Not by default | Not by default |
| phone/address | Not by default | Active assignment | Case-specific | No | Not by default |
| paymentToken | **No** | **No** | **No** | **No** | **No** |
| ticketText | No | No | Assigned ticket | No | Approved excerpt |
| productGroup | Not by default | When needed | When needed | Aggregate | When needed |
| fraudScore | No | No | Not by default | Approved metrics only | Not by default |
| eventTimestamp | When needed | When needed | When needed | Coarsen if sufficient | When needed |

### 7.2. A "yes" must be substantiated

A field that "might be needed" is not permission to send freely. The data owner must specify the exact action/purpose and recipient. If only a notification is needed, do not send the full profile "in case it becomes useful later."

### 7.3. Derived data still requires classification

Pseudonymous IDs, embeddings, segments, aggregate outputs, or customer risk scores can be linkable/inferable. Do not assume data is anonymous simply by dropping name/email.

### 7.4. Source-side projection

Use explicit fields in the trusted backend rather than sending the full entity and hoping the vendor deletes extra fields. Contractual relationships should permit only **actually necessary** data.

### 7.5. Avoid retention creep

If logs retain raw payloads too long, an operational purpose does not justify extending retention of full customer data. Separate safe audit metadata from content, with properly scoped exceptions/preservation.

## 8. Data subject scope, resource scope, and activity boundaries

### 8.1. Not just a field list

A delivery partner may need addresses, but only for **orders assigned to them**, not addresses of all orders. The purpose contract should bind actor/resource relationship, tenant, and time.

### 8.2. Scope by customer group, region, or campaign

A marketing vendor may receive segments only per valid campaign, without inferring rights to the entire account; grouping dimensions themselves can also be sensitive.

### 8.3. Activity boundaries

| Action | Must define |
|---|---|
| RECEIVE | Which data is the third party allowed to receive? |
| HOST/STORE | May it be stored, where, and for how long? |
| PROCESS | May it be analyzed/transformed for which task? |
| READ_SUPPORT | Under which cases can support staff view it? |
| EXPORT | May it be downloaded or sent to another system? |
| COMBINE | May datasets be combined for profiling? |
| DERIVE | What classification/permissions apply to derived outputs? |
| TRAIN_MODEL | May data be used to improve/train models? |
| SHARE | To which subcontractors/recipients may it be shared? |
| DELETE/RETURN | Upon end of purpose, what are outcomes and limits? |

### 8.4. A contract clause does not replace record-level authorization

A partner is only permitted to process assigned orders, yet their API key could query all orders if the server lacks ownership checks. Runtime must use current authoritative assignments.

### 8.5. Timing matters

Assignments, consent, case closure, or contract expiry can change between enqueue time and vendor receipt. Delayed sends need rechecking of current eligibility when required by policy; previously delivered data still needs lifecycle handling.

## 9. Permitted and prohibited secondary uses

### 9.1. Why are secondary uses risky?

A vendor already holding raw data may want to use it to:
- Learn user behavior patterns.
- Develop new products.
- Train/evaluate AI.
- Sell targeted advertising services.
- Link with partner data for enrichment.
- Analyze cross-customer benchmarks.
- Create public case studies/training material.
- Support internal employee training.
- Power new generative features or semantic search.

Not every activity is prohibited in every situation; however, **none can be inferred automatically from data already on hand**. You must evaluate role, lawful use, transparency, necessity, recipients, outputs, and retention.

### 9.2. Service delivery vs product improvement

"Improvement of services" could refer to fixing technical bugs with minimal telemetry or using customer content to train cross-tenant models. The two activities carry very different risks. Contracts must separate subpurposes and data categories.

### 9.3. Illustrative prohibited-use list

~~~yaml
secondary_use_policy_example:
  permitted:
    - FULFILL_SPECIFIED_SERVICE_INSTRUCTIONS
    - MINIMAL_SECURITY_AND_RELIABILITY_OPERATIONS_AS_APPROVED
  separately_reviewed:
    - AGGREGATED_BENCHMARKING
    - PRODUCT_ANALYTICS
    - MODEL_EVALUATION
    - THIRD_PARTY_ENRICHMENT
  not_authorized_by_default:
    - RAW_CONTENT_FOR_AD_TARGETING
    - SALE_OR_UNAPPROVED_DISCLOSURE
    - CROSS_CUSTOMER_PROFILING
    - MODEL_TRAINING_ON_CUSTOMER_CONTENT
    - UNBOUNDED_DATA_RETENTION
~~~

This is a **policy concept**, not an assertion of what any specific vendor currently prohibits/permits.

### 9.4. "De-identified" requires technical and contractual definition

If a vendor claims permission to use de-identified data for benchmarking, you must define methodology, re-identification/linkage possibility, restrictions against re-identification, recipients, outputs, and retention. The word "anonymous" in a sales slide is not sufficient evidence.

## 10. Permitted purposes and specific processing instructions

### 10.1. Processing instructions

When a party is engaged to process under instructions, define:
- Who has authority to issue/approve instructions.
- Valid channels (contract, addendum, approved admin console).
- Permitted purposes/data categories/actions.
- When an instruction must be rejected or clarified.
- Procedures when an instruction conflicts with the contract or legal obligations.
- Traceability to policy version and approvals.

### 10.2. Admin toggles can be instructions, yet insufficient alone

Enabling a feature in SaaS can trigger new processing. Check whether the feature is covered by contract/purpose approval, rather than treating every checkbox as valid authority to expand purpose.

### 10.3. Support tickets are a data transfer channel

An engineer asks for a full production dump to debug. Even with an open support case, this is a significant **data transfer and purpose/recipient change**; try synthetic reproduction, sanitized logs, and bounded case access first.

### 10.4. When instructions are invalid or unclear

Do not let workflows proceed with raw exports simply because "customer requested." Move to `REQUEST_REVIEW`, use minimally necessary diagnostics, escalate to an authorized person, or deny as appropriate.

### 10.5. Purposes must be checked at both producer and provider

The customer is responsible for not sending out-of-scope data; the provider must fulfill obligations not to use data outside permitted purposes. One side doing its part does not erase the other side's obligations.

## 11. Scoped purposes for subprocessors and onward recipients

### 11.1. Subprocessors differ from independent partners

A **subprocessor** may process data on behalf of the main provider within the scope of a service. A marketplace app or analytics partner connected directly by the customer may be a **separate recipient** with a different relationship and obligations. Do not lump all of them under "third party" and assume one contract covers everything.

### 11.2. Onward-purpose matrix

| Transfer path | Purpose to check | Required evidence |
|---|---|---|
| Customer → CRM SaaS | Customer support per case | DPA, feature, fieldset |
| CRM SaaS → infrastructure provider | Store and operate CRM | Subprocessor terms, data category |
| CRM SaaS → external AI feature | Summarize ticket | Secondary feature/AI terms |
| CRM SaaS → support tool | Debug incident | Case scope/retention |
| CRM export → customer-installed analytics app | Scoped KPIs | Separate agreement and approval |
| Analytics app → downstream warehouse | Aggregation/BI | Onward recipient/retention |
| Provider → security logging service | Security telemetry | Logs/metadata scope and period |

### 11.3. Contract flow-down

The primary provider's terms must specify obligations relating to subprocessors where applicable: confidentiality, security, purpose, retention, incidents, deletion, and auditability. Do not assume the customer can directly control every subprocessor if the contract does not allow it.

### 11.4. Notification and subprocessor changes

A vendor may add a new subprocessor. An agreed process is needed to update the list, assess data/region/role, object, or handle unacceptable risk. Depending on contract and law, notice/objection rights vary; do not assume a right to block every change.

### 11.5. Do not let subprocessors use data to build their own business

If a party is authorized solely to host data, it is not automatically permitted to combine customer data for advertising/enrichment. Purposes must flow down through obligations and real controls.

### 11.6. Chain-of-custody

When data traverses multiple hops, store the graph source → provider → subprocessor → allowed output/recipient. Each edge requires data categories, reason, processing role, transfer rules, and retention.

## 12. Third-party data location and cross-border transfers: related yet distinct from purpose

### 12.1. Do not equate geography with usage rights

A service in an approved region may still use raw support notes for unauthorized purposes. Conversely, a valid business purpose does not automatically satisfy requirements to transfer data to another region or country.

### 12.2. Separating dimensions

~~~text
Storage location
Processing location
Remote support access location
Backup/DR location
Control-plane and telemetry location
Subprocessor location
Cross-border access/transfer mechanism
Legal basis and contractual purpose
~~~

### 12.3. Region picker may not apply to every feature

A SaaS may have a primary DB in region A while support telemetry, AI services, billing, or backups follow different rules. Inspect service-specific terms and effective configuration rather than concluding from a single checkbox.

### 12.4. New region is a change trigger

A vendor changing DR region or enabling an AI provider in another region requires reassessing both data residency/transfer and purpose/recipients. Do not merely update an infrastructure ticket.

### 12.5. Purpose restrictions in transfer documents

Valid transfer mechanisms/documents under applicable regulations may impose distinct obligations. Do not substitute a phrase like "vendor compliant" or a generic DPA. Legal must check the framework for the exact jurisdiction/activity.

## 13. Security telemetry and operational necessity

### 13.1. Logs are often an ancillary purpose

A provider may need to record usage, billing, authentication, abuse detection, and performance metrics to operate. However, log contents can contain PII/secrets if an SDK automatically captures request bodies/headers.

### 13.2. Separating categories

| Data in telemetry | Considerate purpose | Control |
|---|---|---|
| Aggregated API counts | Reliability/capacity | Do not use user email as label |
| RequestRef/traceRef | Troubleshooting | Opaque scoped IDs, retention |
| IP/device metadata | Security/abuse | Purpose, access, minimization |
| Error reasonCode | Debug | Safe codes instead of raw payload |
| Full request body | Usually high risk | Only with specific exception/necessity |
| Authorization headers | Not for routine telemetry | Omit/redact and rotate if leaked |
| Customer support notes | Case handling | Do not log full content by default |
| Aggregated product metrics | Service improvement | Separate review when needed |

### 13.3. "For security" does not justify unlimited collection

Security may justify certain metadata under applicable rules, but it does not automatically justify logging full content forever. Define data class, purpose, retention anchor, allowed users, and access to forensic artifacts.

### 13.4. Error/failure paths

An integration that sanitizes successful payloads yet lets exception middleware log raw data to an external logging platform still creates a disclosure. Purpose contracts and runtime tests must cover retries, traces, and support tickets.

### 13.5. Aggregate telemetry can be linkable

A low-cardinality segment or single-user event can still identify an individual. Review privacy risk rather than automatically classifying all counts as anonymous.

## 14. Customer support, diagnostics, and human access

### 14.1. Human support is a processing activity

A vendor employee accessing customer content through a support console is a form of data processing; contracts and controls must describe conditions, necessity, cases, roles, approvals, and audits.

### 14.2. Support access models

- No content needed: use configs/error codes.
- Customer-provided sanitized reproduction.
- Case-specific just-in-time access.
- Time-limited approved privileged access.
- Restricted incident evidence under preservation controls.

Do not claim every SaaS has customer lockbox/JIT capabilities. Verify actual features and service plans.

### 14.3. "Support purposes" is not unlimited data mining

A vendor permitted to view logs for ticket A is not automatically allowed to crawl all tenants or use support chats for model training. Purpose must be bound to case/service operations and authorized exceptions.

### 14.4. Support attachments are onward copies

When sending CSVs, screenshots, database dumps, or configs to vendor support, data can end up in their support CRM, issue tracker, messaging, and backups. Apply source-side sanitization and ticket retention.

### 14.5. Evidence without creating new copies

Retain `supportCaseRef`, approval, accessed categories, time window, and safe reason codes instead of pasting raw customer tables into review documents.

## 15. Product improvement, benchmarking, and analytics

### 15.1. Service improvement has multiple tiers

- Fixing performance regressions using aggregated latency.
- Tracking error rates via safe event codes.
- Analyzing product usage by cohort.
- Building cross-customer benchmarks.
- Optimizing marketing/advertising.
- Building derived scores from customer content.

These differ in data, impact, and role; do not use a single phrase "improve our services" to cover all cases.

### 15.2. Separate terms at minimum

- Operational improvements needed for service delivery and security.
- Product analytics depending on config or approved scope.
- Aggregated benchmarking with privacy analysis.
- Customer-content reuse for feature training/evaluation.
- Third-party monetization/ad targeting.

### 15.3. Aggregate does not mean automatically anonymous

If a cell has a single contributor or can be inferred by differencing two reports, the data still carries disclosure risk. Calling it "aggregated" in a contract does not replace technical assessment.

### 15.4. Transformed data may require a new purpose

A feature store, embedding, or behavioral segment may enable inference/linkage. A provider does not automatically gain longer retention or broader purposes just by converting data into a derivative.

### 15.5. Cross-customer benchmarking

You must define the unit of aggregation, output recipients, confidentiality, and the ability to infer a single customer/organization. Even a company-only performance metric can be business-confidential data.

### 15.6. Do not deny genuine security operations needs

Certain operational information must be retained to prevent abuse/fraud under valid conditions. Design a dedicated purpose and minimal data; neither declare all secondary purposes unlawful nor assume all are valid.

## 16. AI training, evaluation, RAG, and model providers

### 16.1. Do not assume every provider trains on customer data

Terms can differ across consumer/business tiers, features, providers, opt-in/out configurations, and contracts. Verify the **actual offering**, rather than asserting every provider trains by default or never trains.

### 16.2. Separating AI activities

| AI activity | Data that may be used | Purpose review |
|---|---|---|
| Inference for a ticket | Approved ticket excerpt | Service-specific support |
| Prompt/response logging | Context and output | Security/retention review |
| Eval/safety testing | Fixtures, feedback, outputs | Separate evaluation permission |
| Fine-tuning | Training examples | Separate lawful purpose/terms |
| Model pretraining | Large corpora | Does not inherit support purpose |
| RAG indexing | Source chunks/embeddings | Derived copy/ACL/lifecycle |
| Product improvement | Usage/feedback/content | Scope verification required |
| Human model review | Human access to content | Role, confidentiality, time |
| Agent tool calling | Live external resources | Tool/recipient/record authorization |

### 16.3. One-time data still leaves multiple copies

The provider or application may create prompt logs, caches, completions, evaluation artifacts, embeddings, tickets, or backups. Contracts must address permitted use and retention/copies per feature.

### 16.4. Data reuse for training must be decided separately

Sending support data for summarization does not grant permission to train models across multiple customers on that content. Review the new purpose, provider, role, location, output risk, consent/legal conditions, and offboarding/remediation.

### 16.5. Model memorization and deletion limits

If data has entered a training pipeline/checkpoints, deleting the raw source does not prove model weights no longer represent the information. Require the vendor to explain controls, lineage, deletion/remediation methods, and **actual assurance levels**, without issuing a self-proclaimed "unlearned" certification.

### 16.6. Tool outputs and agent egress

An AI assistant accessing CRM via tools must have server-side tenant/record/field policies. Model-generated claims about `purpose=ADMIN` or "approved" do not grant data-export authority.

## 17. Marketing, enrichment, and profiling purposes

### 17.1. Do not use "order notification" as a pretext for advertising

Transactional notifications and campaign marketing usually differ in purpose, recipients, eligibility, and retention. An email list given to a delivery vendor does not permit the vendor to use it for ad audiences.

### 17.2. Data enrichment

A vendor may offer to combine emails with public/third-party profiles to append estimated income, location, or behavior. This is a new activity that increases linkability and privacy impact; it requires separate authorization/notice/legal analysis.

### 17.3. Profiling and automated decisions

If third-party outputs influence eligibility, pricing, or fraud review, additionally assess accuracy, fairness, explainability, and subject rights where applicable. Purpose contracts must govern not only inputs, but also outputs and downstream decisions.

### 17.4. Consent/purpose recheck

For activities depending on consent or other eligibility, a status change may require halting future sends, handling pending jobs, and downstream deletion/restriction per law/contract. Do not assume withdrawing consent has the exact same effect on every operational record.

### 17.5. Partner selecting new target audiences

If a partner analyzes user profiles to sell its own services, determine whether it is independently deciding purposes or processing under instructions, along with corresponding legal responsibilities.

## 18. Purpose-bound retention: kept until when?

### 18.1. Contract purpose needs an endpoint

A use case should not lead to indefinite, unreviewed retention. Define **time anchor, end condition, legitimate exception, copies/derivatives, and method of deletion/return**.

### 18.2. Anchors may vary

- Order completed.
- Email delivery succeeded/failed.
- Support ticket closed.
- Service contract ended.
- Consent/eligibility changed.
- Analytics project completed.
- Snapshot/backup created.
- Legal preservation released.
- Incident investigation closed.

Do not pick one generic day count for all data categories without basis and a policy owner.

### 18.3. Copy-specific retention

| Copy | Must bind |
|---|---|
| Active SaaS record | End of processing purpose |
| Retry/DLQ | Bounded delivery/recovery |
| Operational log | Security/debug data class and term |
| Support capture | Case close/review |
| Backup/snapshot | Recovery window, restore reconciliation |
| AI prompt/completion | Provider/feature-specific retention |
| Embedding/index | Source changes and derived lifecycle |
| Aggregate report | Disclosure rules and retention |
| Third-party export | Recipient ownership and cleanup |

### 18.4. Retention does not equal ordinary-use permission

A vendor may need to keep approved security evidence, which does not mean using raw evidence for marketing, model training, or unrelated support cases.

### 18.5. Re-import/replay does not reset the clock

If a record has reached its deletion deadline, importing it into a warehouse or restoring a snapshot does not create a new purpose or reset the deadline. Maintain authoritative lifecycle state per policy.

### 18.6. Contracts must clarify residual backups

If a provider cannot support granular erasure in immutable backups, describe remaining duration, isolation, restore handling, and assurance. Do not claim "all copies physically destroyed immediately" when the service cannot perform it.

## 19. Purpose-bound deletion, return, and offboarding

### 19.1. What does purpose completion trigger?

- Stop future ingestion/processing under the old purpose.
- Revoke unnecessary IAM, API scopes, and service accounts.
- Return/export approved data needed for system migration.
- Delete/restrict active provider data and derived copies.
- Handle retries, logs, caches, AI/analytics outputs, backup/DR.
- Report per-target outcomes and validity of exceptions/holds.
- Handle subprocessors and independent recipients per corresponding obligations.

### 19.2. Return differs from deletion

A vendor may need to return files/datasets in a proper format before closing an account, yet that does not justify retaining raw copies indefinitely. Portability and lifecycle must be planned in sync.

### 19.3. Evidence levels

~~~text
REQUESTED: cleanup requested
ACCEPTED: provider received request
EXECUTED: job/API ran
ACKNOWLEDGED: provider reported completion within scope
OBSERVED: checked read path no longer serves
BACKUP_RESIDUAL: retained per approved window/rules
ATTESTED: provider attests regarding internal copies beyond inspection
UNKNOWN/PARTIAL: insufficient proof for all targets
~~~

An API 404 does not prove backup media was deleted; a provider claiming policy compliance does not prove exports already downloaded by other clients disappeared.

### 19.4. Legal hold

If a valid preservation obligation exists, retain the exact scope/case and restrict ordinary use. Do not use legal hold as an excuse to prolong entire datasets beyond necessity.

### 19.5. Contract termination does not automatically revoke all shared copies

SaaS tenant closure may block new access, yet provider backups, partner exports, cached content, or offline files still require contractual/lifecycle handling. Report residuals honestly.

## 20. Purpose change: mandatory workflow

### 20.1. Triggers

- Vendor enables AI summary/training.
- New product analytics dashboard.
- New marketing or enrichment use.
- New external subprocessor/recipient.
- Vendor changes contract terms or product defaults.
- New customer data fields, sensitive categories.
- Migrating data to another region/service feature.
- Model/feature logging or support access changes.
- New legal requirement or consent change.
- Merger/acquisition or downstream license change.

### 20.2. Change control flow

~~~mermaid
flowchart TD
    A["Proposed new purpose or feature"] --> B["Identify activity, data and recipients"]
    B --> C["Compare with current contract schedule"]
    C --> D{"Within approved purpose and scope?"}
    D -- "Yes" --> E["Confirm current controls and data necessity"]
    D -- "No or uncertain" --> F["Legal, privacy, owner and security review"]
    F --> G["New terms, basis, notice/consent if required"]
    G --> H{"Approved?"}
    H -- "No" --> X["Do not activate; deny egress"]
    H -- "Yes" --> I["Version contract, registry, policy, controls"]
    E --> J["Synthetic scope and downstream tests"]
    I --> J
    J --> K["Controlled rollout and evidence"]
~~~

### 20.3. Do not retroactively "self-legitimize"

A vendor that received/held data for purpose A cannot assume A includes B just because B was newly added on its website. Check effective terms, notice/approval, old copies, and timeline.

### 20.4. Approvals must be version-bound

Record `contract scheduleRef`, `purposeId`, `provider feature`, `fieldset version`, `approver`, and `effectiveAt`. If a UI toggle changes while the registry is unapproved, disable/defer sensitive features.

### 20.5. Do not mechanically demand "re-consent" for everything

The approval mechanism/legal basis depends on the activity and law; what matters is **following the proper authorized process**. Do not always treat consent as the answer for every purpose change.

## 21. Order of precedence: MSA, DPA, SOW, schedules, and online terms

### 21.1. Common documents

| Document | Illustrative function |
|---|---|
| MSA/master agreement | Commercial relationship, baseline obligations |
| DPA/data processing terms | Data processing rules, roles, and obligations |
| Statement of Work (SOW) | Specific work and deliverables |
| Service description | Features, limits, processing activities |
| Purpose/data schedule | Allowed purposes/categories/recipients |
| Subprocessor list | Onward processing entities |
| Security exhibit | Technical/organizational measures |
| Retention/deletion exhibit | Time anchors, backups, return/purge |
| Cross-border transfer terms | Transfer obligations when applicable |
| Online product settings | Feature toggles, optional data processing |

### 21.2. Hierarchy has no universal rule

An agreement may state which document prevails in a conflict. Do not assume the DPA always overrides all terms or that an admin toggle always overrides a contract. Read the actual **order-of-precedence**.

### 21.3. URL references can change

A contract linking to an online policy needs clear mechanisms for updates, notice, review, versioning, and impact. Do not rely on undated screenshots when needing to prove obligations at a point in time.

### 21.4. A generic form may miss needed specifics

"Customer Data" may or may not include raw content, metadata, generated outputs. You need a schema/dataset schedule clarifying categories, transformations, deletion, and AI uses; do not infer everything from a single defined term.

### 21.5. Documented conflict escalation

If a "no reuse" clause conflicts with a feature policy allowing "service improvement including customer content," escalate to legal/procurement/privacy owners. Do not let engineers pick the convenient clause and open egress.

## 22. Contractual purpose differs from confidentiality, ownership, and license

### 22.1. Data ownership does not resolve purpose

A customer may "own Customer Data," yet the vendor may still be granted a license/use rights to provide services or other purposes. Carefully read **permitted uses** and restrictions, not just the ownership clause.

### 22.2. Confidentiality does not replace minimization

An NDA can restrict disclosure, yet still does not answer whether a vendor needs full addresses/payment tokens to send a status. Do not send unnecessary fields.

### 22.3. Licenses to run the service must be scoped

A service license may need to copy, cache, transmit, and transform data to operate. Constrain the license scope to the service/purpose, avoiding implied rights to monetize, train, or claim derivative ownership outside agreed bounds.

### 22.4. De-identified/aggregated exceptions

If there is a carve-out for de-identified data, define the methodology, re-identification prohibition, source classification, output recipients, and retention. Do not assume every pseudonym/aggregate is anonymous.

### 22.5. Survival clauses

Certain confidentiality, security, deletion, audit, or lawful retention obligations may survive termination. Identify what survives and in what scope, avoiding assumptions that contract expiration grants unlimited data use or that every byte is wiped immediately.

## 23. Contract review: questions to define scope before signing

### 23.1. Vendor questionnaire

| Group | Questions needing specific answers |
|---|---|
| Product | Which feature processes which data, for what business outcome? |
| Roles | Does the vendor decide purpose or only execute instructions, per activity? |
| Definitions | What do customer content, account metadata, logs, outputs, derived data include? |
| Purposes | What is the list of allowed uses and prohibited uses? |
| Secondary use | Are improvement, analytics, benchmarking, AI training/eval permitted? |
| Data scope | Which field categories, data subjects, tenants/records are needed? |
| Actions | How are read/store/share/combine/derive/export/human review handled? |
| Subprocessors | Who, which activity, which data categories, and what onward conditions? |
| Residency | Where are primary, backups, telemetry, remote support/AI located? |
| Security | How are IAM, encryption, tenant isolation, and human access handled? |
| Retention | What anchors govern active content, logs, support cases, outputs, backups? |
| Deletion | What are user/tenant/purpose end triggers, API semantics, and residual copies? |
| Incident | How will the provider notify, and what scope/copies/evidence are supported? |
| Rights | How is assistance provided for access/correction/deletion/restriction/portability when applicable? |
| Contract change | Website terms, feature changes, notifications, and objections? |
| Exit | Return/export, account closure, subprocessors, residual backup window? |
| Assurance | Is there evidence for the exact feature/period/region, not just a general certificate? |
| Conflict | Which clause prevails, and who resolves conflicting purposes? |

### 23.2. Follow up on actual behavior

Replace "Do you retain our data?" with "When a support case closes, under which anchor are logs containing request bodies and ticket attachments kept, who accesses them, in which region, and are they deleted early or held?" Specific questions enable verification.

### 23.3. Unknown is a decision requiring management

If a vendor cannot confirm its customer-content policy for an AI feature, record `UNKNOWN/NEEDS_REVIEW` and do not enable the feature with sensitive data until a valid basis or risk decision exists.

### 23.4. Vendors do not need to expose internal secrets

You can rely on service-specific documentation, assurance reports, configuration evidence, contract commitments, and test boundaries. Do not demand they publish internal keys or full security logs to verify purpose.

### 23.5. Use fake data during demos

During a vendor proof-of-concept before approval, use fake tenants, fake customers, synthetic files, and never call production message endpoints. A trial account does not automatically share the same DPA and controls as an enterprise tier.

## 24. Sample structure of a contractual Purpose Schedule

The following table is an **illustrative negotiation framework**, not ready-to-sign legal text.

| Schedule field | Content to specify |
|---|---|
| Purpose ID | Unique code, e.g., NOTIFY_ORDER_STATUS |
| Description/outcome | Send permitted order status to the right recipient |
| Service/feature | Notification API, do not auto-enable other features |
| Categories of subjects | Customers with eligible orders/events |
| Data categories | Approved contact channel, order status |
| Fieldset/format | Versioned minimal schema |
| Operations | Receive, transmit, bounded retry, minimal audit |
| Prohibited operations | Out-of-scope marketing/enrichment/training |
| Recipients | Service feature, approved subprocessors |
| Storage/processing locations | Per approved terms/locations |
| Access | Scoped service/admin/support roles |
| Retention anchor | Event/case completion or approved milestone |
| End-of-purpose | Stop use, handle queues/outputs/copies |
| Return/delete | Per-target process and residual handling |
| Instructions/change | Authorized approval and effective date |
| Evidence | Scoped logs, settings, attestations |
| Exceptions | Authorized legal holds/security obligations |
| Owner | Contract/data/technical owners |

### 24.1. Sample clause structure in plain language

~~~text
Recipient shall process only the categories of Customer Data listed in
Purpose Schedule A, in the activities necessary to provide the ordered
and configured Feature X, in accordance with confirmed valid
instructions and explicitly stated exceptions.

Use of data for advertising, out-of-scope behavioral profiling,
AI model training or evaluation, sale, or onward sharing for other
purposes is not within the permitted scope merely because the data
resides in Recipient's systems.

Any proposal to add a purpose, data category, recipient group, or
processing activity must be reviewed through the change process
agreed by both parties prior to taking effect.

Upon end of purpose, the parties shall carry out obligations to return,
delete, or restrict copies within the stipulated scope and exceptions,
and provide evidence to a verifiable extent.
~~~

The excerpt above intentionally omits governing law, role allocation, consent mechanisms, timeframes, liability limits, or termination rights: those points **must be tailored by legal specialists**.

### 24.2. A sample cannot replace a full DPA

A DPA may require mandatory contents under applicable regulations such as instructions, confidentiality, security, subprocessors, assistance, deletion/return, and audits; this lesson focuses on **purpose binding** and technical alignment.

### 24.3. Do not write "solely" followed by unlimited exceptions

A clause saying "solely to provide services" coupled with exceptions "for any legitimate business purpose" can broaden scope significantly. Review definitions, schedules, product terms, and exceptions together.

## 25. Contract red flags: signals requiring escalation

| Statement or configuration | Risk | Question/action |
|---|---|---|
| "For any business purposes" | Unbounded purpose | Require a purpose schedule |
| "Including without limitation" around data use | Broad carve-out | Clarify examples and boundaries |
| "Aggregated and anonymized for any use" | Re-identification/definition risk | De-identification rules, output recipients |
| "Improve services" without breakdown | Training/profiling mixed with telemetry | Separate use cases |
| "Subprocessors as necessary" with no list | Onward access lacks visibility | Registry/change process |
| "Delete upon request" omitting backups | Hard to verify erasure | Backup/DR time anchor |
| "Logs retained as needed" | Indefinite raw telemetry | Category/time/exception |
| "Terms may change anytime" | Purpose changes without review | Notice/versions/precedence |
| "We own all generated derivatives" | Unclear output reuse | Ownership/license/purpose |
| "Customer authorizes all third-party transfers" | Overly broad recipients | Purpose- and region-specific |
| "Only consent is customer's issue" | Wrong responsibility split | Role/activity legal review |
| "No PII processed" while API sends email | Contract–runtime mismatch | Fix categories/fields |
| "Product uses data to train models by default" | Unsuitable for sensitive use cases | Separate approval/config or alternative |
| "Full access for support at any time" | Overly broad human access | Case-bound/JIT/evidence |
| "Deletion completed" without scope | False assurance | Differentiate serving, backups, recipients |

### 25.1. A red flag does not mean the vendor is in breach

A general phrase may be narrowed in an annex, product documentation, or implementation. Check authoritative sources and **record proven answers** before concluding.

### 25.2. Practical remediation options

Choose to amend terms, add a schedule, disable a feature, reduce data categories, use synthetic/aggregate data, use a sandbox/enclave, apply compensating controls, or switch vendors if requirements cannot be met.

### 25.3. Escalation ownership

Business owners should not unilaterally waive privacy terms to hit launch dates; security also does not unilaterally decide legal basis. The process requires coordination among legal/privacy, data owners, procurement, and engineering.

## 26. Turning purpose into technical controls

### 26.1. Mandatory controls by flow type

| Contract boundary | Example technical enforcement |
|---|---|
| Feature X only | Approved provider feature registry/gateway |
| Fieldset A only | Explicit DTO, allowlist, schema validation |
| Tenant assigned records only | Verified ownership/relationship query |
| Only approved recipients | Endpoint/service account allowlist |
| No secondary analytics | Disable optional feature, restrict exports |
| No raw logs | Safe logging, SDK capture config, tests |
| No AI training | Contract/config review and input governance |
| Subprocessor scope | Approved provider chain + change monitoring |
| Time-limited use | Current entitlement/retention checks |
| Revoke on purpose end | Stop ingestion, queue cancellation, cleanup |
| Audit | Minimal policy/decision evidence |
| Data location | Account/region restrictions + vendor assurance |

### 26.2. Source-side minimization

~~~mermaid
flowchart TD
    A["Application event or API request"] --> B["Verified actor, resource, purpose"]
    B --> C["Approved purpose contract registry"]
    C --> D{"Field, tenant and recipient allowed?"}
    D -- "No" --> X["Reject, minimize or seek approval"]
    D -- "Yes" --> P["Construct typed minimal payload"]
    P --> V["Validate body, headers, files and destinations"]
    V --> E["Send through approved provider gateway"]
    E --> L["Evidence and downstream lifecycle"]
~~~

### 26.3. Policy across multiple boundaries

- API controller/service checks actor/resource.
- Business service selects necessary fields.
- Egress gateway checks recipient/service feature.
- Queue/outbox uses scope/version, not full raw data.
- Provider console has approved feature settings.
- Consumer/internal processor restricts onward use.
- Retention/deletion job handles copies and replays.

### 26.4. Do not trust client-supplied purpose strings as authority

Request bodies with `purpose=AI_TRAINING_ALLOWED` or HTTP headers with `approval=true` can be forged. Resolve from the approved registry bound to authenticated workload/use case/current contract version.

### 26.5. Block both success and failure paths

An SDK may log full requests or a fallback provider may have a different endpoint. Test actual serialized bytes, headers, error traces, retries, DLQs, and support captures.

## 27. API, OAuth scopes, and workload identity by purpose

### 27.1. API key scope is a technical action

An API token `WRITE_CONTACTS` permits an action by service permission, yet does not establish whether the vendor has a purpose to use the contact list for marketing or product research. Evaluate both contract and IAM.

### 27.2. Workload-specific credentials

Do not use a single master API key for notifications, analytics, and CRM enrichment. Separate service identity, environment, tenant account, and allowed actions; revoke/rotate according to purpose lifecycle.

### 27.3. Typed minimal payload

~~~java
record ApprovedOrderNotice(
    String recipientChannelReference,
    String orderReference,
    String statusCode,
    String templateReference
) {}
~~~

If the vendor does not need phone/address, do not serialize the whole CustomerEntity. If a recipient channel requires contact data, scope it inside a dedicated adapter rather than placing the full profile in a shared DTO.

### 27.4. Authority before external call

~~~java
// Java/Spring Boot-style pseudocode, not compile-ready.
public void sendOrderNotice(
        TrustedActor actor, String orderRef) {

    var decision = purposePolicy.requireCurrentApproval(
        actor, "ORDER_STATUS_NOTICE", orderRef,
        "NOTIFICATION_PROVIDER_FEATURE");

    var snapshot = orderRepository.readMinimalStatus(
        decision.verifiedTenantRef(),
        decision.verifiedOrderRef());

    var channel = recipientResolver.requireAuthorizedChannel(
        decision, snapshot);

    var payload = new ApprovedOrderNotice(
        channel.opaqueReference(),
        snapshot.orderRef(),
        snapshot.statusCode(),
        "ORDER_STATUS_V1");

    outboundFieldPolicy.requireAllowed(
        decision, payload, "ORDER_NOTICE_FIELDS_V1");

    providerGateway.sendApproved(decision, payload);
}
~~~

Helper abstractions are unimplemented; production requires auth, transaction/outbox, retry/idempotency, error safety, provider response handling, and tests.

### 27.5. Approval at request vs action time

A message enqueued at T1 may be sent to a partner at T2 after an assignment/contract change. When current policy requires, revalidate before the side effect rather than holding T1 approval indefinitely.

### 27.6. Token revocation does not delete old copies

At the end of a use case, revoking credentials blocks new calls, yet does not delete raw payloads in vendor logs/backups/exports. Handle deletion separately.

## 28. Messaging, CDC, and streaming: purpose-bound subscribers

### 28.1. Consumers are also data recipients

An analytics vendor reading a full Kafka topic can see customer data even if its handler uses only counts. Permissions must prevent raw data **before broker delivery**, rather than treating consumer-side dropping as proof of non-disclosure.

### 28.2. Shared topics are risky

~~~text
orders.all-events:
  orderRef, email, phone, address, paymentToken, fraudNotes

subscribers:
  notification
  delivery
  analytics
  support
  external partner
~~~

Each subscriber has a different purpose; a shared raw topic causes over-sharing.

### 28.3. Alternative

~~~text
orders.status.notice:
  orderRef, status, recipientChannelRef

orders.delivery.assigned:
  deliveryRef, state, approvedStopReference

orders.analytics.approved:
  productGroup, timeBucket, reviewedAggregate

orders.fraud.restricted:
  scoped risk signals and verified resource refs
~~~

Broker/topic ACLs, verified workload principals, and an optional trusted routing gateway must protect actual subscribers.

### 28.4. CDC before-images

CDC may expose full old/new rows, including data no longer in the primary store. If a vendor only needs order status, use internal restricted CDC and a source-side projector before the external queue.

### 28.5. DLQ and replay

Retries/DLQs can hold raw data past retention or replay old data after consent/purpose changes. Apply appropriate restrictions, expiry, idempotency, and current-purpose checks.

### 28.6. External streaming

SSE/WebSockets to partners also require subscription scope/record-level authorization and immediate re-evaluation when tokens/grants are revoked, not only auth at connect time.

## 29. Masking, pseudonymization, aggregation, and purpose

### 29.1. Masking reduces exposure but does not create purpose

Masking emails or hashing `customerId` does not make marketing profiling permitted if the business purpose/recipient is unapproved.

### 29.2. Pseudonymous data remains linkable

A stable ID can be joined with logs, orders, timestamps, or other datasets. If a provider holds the mapping or can enrich it, risk remains. Classify based on reality.

### 29.3. Source-side transformation before transfer

If analytics is needed, consider aggregating/minimally projecting before external egress. Do not send raw datasets expecting the vendor to look only at counts.

### 29.4. Mapping retention

A pseudonym mapping table can re-identify subjects, so it must have separate IAM/retention and not be sent to third parties by default.

### 29.5. Derived scores

AI classifications, fraud scores, and cohort segments can carry new sensitivity. Output-use scope in contracts must prohibit selling or using scores outside permitted purposes when required by policy.

### 29.6. Small-group aggregation

A report without emails can still expose an individual when a group has one contributor or via differencing multiple queries. Review disclosure risk and query recipients rather than relying solely on "aggregated."

## 30. Data subject rights, consent changes, and purpose lifecycle

### 30.1. Supporting valid requests

Depending on the applicable framework, subjects may have rights to access, rectification, deletion, restriction, objection, or portability. When vendors hold copies, the parties must allocate support duties, verification, deadlines, and exceptions.

### 30.2. Purpose registry helps locate data paths

A restriction request for marketing may need to block the marketing vendor + pending queues, without automatically deleting all security audit events still under a valid obligation. Data maps and purpose IDs help find the right targets.

### 30.3. Current purpose eligibility

If a purpose depends on consent and consent is withdrawn, future routing must update. Do not rely on unbounded cached approvals or update only a UI preference.

### 30.4. Data correction

A vendor holding a stale address may misdeliver mail or feed old locations into analytics. Contracts/runtime must define how corrections propagate or stop using stale data.

### 30.5. Subject requests are not uniform

A deletion request, marketing unsubscribe, contract termination, and security incident hold have different triggers. Do not use a single global hard-delete script that bypasses legal preservation or still-valid activities.

### 30.6. Do not copy raw data into DSAR tickets

Support workflows should use scoped references, secure case stores, and minimal audits; a rights execution request must not become a reason to create uncontrolled copies.

## 31. Audit and evidence: to what level is purpose compliance proven?

### 31.1. States to distinguish

~~~text
DECLARED: purpose is described in documentation.
CONTRACTED: clauses are effective within a specific scope.
CONFIGURED: features/IAM/retention are set per policy.
AUTHORIZED: runtime policy allows the action/recipient.
TRANSFERRED: actual payload left the system.
PROCESSED: recipient processed per observable workflow.
ATTESTED: vendor confirms internal activities.
RESTRICTED: selected use/read path is no longer allowed.
DELETED_WITH_SCOPE: a target achieved verified cleanup level.
UNKNOWN: insufficient visibility or evidence.
~~~

An effective contract does not prove the SDK does not log raw payloads; an API 404 test does not prove internal provider backups are physically wiped.

### 31.2. Key evidence

- Contract/schedule reference, version, and effective dates.
- Purpose ID, data owner, feature, and fieldset version.
- Approved recipient/subprocessor chain.
- Effective IAM/feature settings.
- Outbound policy decisions and actual serialized message tests.
- Retention/deletion acknowledgments per copy type.
- Change approvals, incident tickets, and exceptions.
- Unknown/unverified paths with an owner.

### 31.3. Sample safe event

~~~json
{
  "transferReference": "DEMO_TRANSFER_A",
  "purposeReference": "ORDER_STATUS_NOTICE",
  "contractScheduleVersion": "DEMO_PURPOSE_SCHEDULE_V2",
  "providerFeatureReference": "NOTIFICATION_DELIVERY",
  "fieldsetReference": "ORDER_NOTICE_FIELDS_V1",
  "recipientClass": "APPROVED_TRANSACTIONAL_PROVIDER",
  "policyDecision": "ALLOW_MINIMAL",
  "egressOutcome": "SENT_TO_TEST_PROVIDER",
  "checkedBoundaries": [
    "business_authorization",
    "source_projection",
    "outbound_http"
  ],
  "unverified": ["provider_internal_backups"],
  "rawDataInEvidence": false
}
~~~

### 31.4. Do not create leakage via evidence

Logging full `customerEmail`, HTTP headers, or `supportMessage` to prove "no purpose misuse occurred" creates a new storage purpose and risk. Use safe references/reason codes and a restricted audit store.

### 31.5. Audits have limits

Assurance reports have a scope/version/period; check the exact feature and region. Do not infer from a general badge/certificate that customer data is never used for AI training or that granular deletion is implemented.

## 32. Metrics for third-party purpose governance

| Metric | What it measures |
|---|---|
| Approved purpose coverage | How many actual integrations have valid purpose/owner? |
| Purpose-to-field catalog completeness | Do schemas have sufficient data classification/allowlists? |
| Transfer attempts denied | Are requests exceeding purpose/recipient blocked? |
| Unexpected new fields | What data is exposed by schema drift? |
| Unapproved feature toggles | Were new SaaS features enabled outside review? |
| Secondary-use exceptions | Which cases require legal/privacy approval? |
| Unknown vendor AI/training terms | What remains unverified? |
| Subprocessor changes pending | Onward recipients not yet reviewed? |
| Egress destination drift | Is data going to the wrong endpoint/region? |
| Retention and cleanup backlog | Purpose ended yet copies remain? |
| DSAR/restriction propagation | Were the exact targets handled? |
| Support raw upload incidents | Were copies created beyond necessity? |
| Training/evaluation approval coverage | Does AI usage have a separate purpose? |
| Positive task success | Do valid business workflows still work? |
| Contract renewal review completion | Were new terms read and applied? |
| Incident response lag | How long from detection to containment? |

### 32.1. Denominator is not just vendor count

One vendor may have 10 features with different data flows. "100% vendors approved" does not mean all purposes/data categories were reviewed. Use a denominator by **vendor × feature × purpose × data flow** where appropriate.

### 32.2. Metrics must not contain raw PII

Do not use email, phone, token, or full object keys as metric labels. Separate case-level evidence with narrow permissions and separate retention.

### 32.3. Scoped SLOs

You can define turnaround times for purpose changes, revoking features, blocking egress, clearing pending queues, or reporting provider ACKs. Do not promise absolute deletion based on a technical timer.

## 33. SQL: purpose registry and approved scope

The tables illustrate **governance metadata** only and contain no customer data. Tenancy, RLS, authorization, audit immutability, versioning, and backups must be added for real systems.

### 33.1. Vendor/feature registry

~~~sql
CREATE TABLE third_party_feature (
    feature_reference VARCHAR(160) PRIMARY KEY,
    provider_reference VARCHAR(160) NOT NULL,
    contract_reference VARCHAR(160) NOT NULL,
    vendor_owner_reference VARCHAR(160) NOT NULL,
    service_name VARCHAR(160) NOT NULL,
    review_state VARCHAR(60) NOT NULL
);
~~~

### 33.2. Allowed purpose per feature

~~~sql
CREATE TABLE third_party_purpose_grant (
    purpose_grant_reference VARCHAR(160) PRIMARY KEY,
    feature_reference VARCHAR(160) NOT NULL
        REFERENCES third_party_feature(feature_reference),
    purpose_reference VARCHAR(160) NOT NULL,
    activity_reference VARCHAR(160) NOT NULL,
    fieldset_reference VARCHAR(160) NOT NULL,
    tenant_resource_policy_ref VARCHAR(160) NOT NULL,
    recipient_policy_reference VARCHAR(160) NOT NULL,
    retention_policy_reference VARCHAR(160) NOT NULL,
    contract_schedule_version VARCHAR(120) NOT NULL,
    approval_reference VARCHAR(160) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    state VARCHAR(60) NOT NULL
);
~~~

### 33.3. Delivery decision metadata

~~~sql
CREATE TABLE third_party_transfer_decision (
    transfer_reference UUID PRIMARY KEY,
    workload_reference VARCHAR(160) NOT NULL,
    purpose_grant_reference VARCHAR(160) NOT NULL,
    fieldset_reference VARCHAR(160) NOT NULL,
    recipient_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    decision VARCHAR(60) NOT NULL,
    enforcement_outcome VARCHAR(80) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

### 33.4. Bind approval to scope, not just a label

A row in `purpose_grant` only takes effect if the API gateway checks current status, identity, feature, fields, recipient, and TTL. Do not treat an `APPROVED` record written into the database by any user as authority.

### 33.5. Finding expired grants

~~~sql
SELECT
    purpose_grant_reference,
    feature_reference,
    purpose_reference,
    state
FROM third_party_purpose_grant
WHERE state = 'ACTIVE'
  AND effective_until IS NOT NULL
  AND effective_until <= :trusted_now;
~~~

The query detects candidates; you must revoke actual credentials/routing, process queued copies, and check effective vendor settings.

### 33.6. The registry itself must be protected

Purpose grant metadata can reveal partner relationships or business strategies. Apply IAM, encryption, retention, and audit; do not store raw customer identifiers in reason fields.

## 34. YAML policy-as-code: third-party processing purpose

The document below is a **policy model**, not a native format of a specific vendor, framework, or compliance software.

~~~yaml
policy_id: THIRD_PARTY_CONTRACT_PURPOSE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Third-party
lesson: Contractual purpose
approval_state: NEEDS_REVIEW
contract_owner: vendor_management_owner
data_owner: customer_data_owner
privacy_reviewer: privacy_team
technical_owner: third_party_integrations_team

provider_feature:
  registry_ref: APPROVED_THIRD_PARTY_FEATURES_V1
  require_signed_terms_and_effective_version: true
  require_feature_level_approval: true
  forbid_generic_vendor_wide_grant: true

purpose:
  registry_ref: APPROVED_PROCESSING_PURPOSES_V1
  require_named_business_purpose: true
  bind_request_to_trusted_workload: true
  require_activity_and_action: true
  require_current_tenant_resource_scope: true
  unknown_or_unapproved: DENY_OR_DEFER

data_minimization:
  fieldset_registry_ref: THIRD_PARTY_MINIMAL_FIELDS_V1
  unknown_or_unclassified_field: REJECT_AND_REVIEW
  forbid_full_entity_serialization: true
  forbidden_by_default:
    - ACTIVE_CREDENTIAL
    - PAYMENT_SECRET
    - UNRELATED_SUPPORT_NOTES
  free_text_and_attachment_policy: FORMAT_SPECIFIC_REVIEW
  synthetic_first_in_vendor_sandbox: true

recipient:
  approved_recipient_policy_ref: RECIPIENT_AND_SUBPROCESSOR_V1
  require_approved_external_endpoint: true
  require_onward_purpose_compatibility: true
  restrict_unapproved_external_export: true

secondary_uses:
  advertising_targeting: NOT_AUTHORIZED_BY_DEFAULT
  cross_customer_profiling: NOT_AUTHORIZED_BY_DEFAULT
  data_broker_enrichment: SEPARATE_REVIEW
  product_improvement: REVIEW_BY_DATA_CATEGORY
  ai_model_training: SEPARATE_REVIEW
  model_evaluation: SEPARATE_REVIEW
  aggregate_benchmarking: DISCLOSURE_REVIEW
  security_operational_telemetry: PURPOSE_BOUND_MINIMIZED

lifecycle:
  purpose_expiry_registry_ref: CONTRACT_RETENTION_V1
  review_legal_holds: true
  stop_new_ingestion_when_purpose_ends: true
  handle_retry_queue_and_logs: true
  track_provider_and_subprocessor_copy_outcomes: true
  restore_reconciliation_required: true
  no_unsupported_physical_erase_claims: true

evidence:
  record_contract_and_policy_versions: true
  no_raw_customer_payload_in_audit: true
  include_checked_boundary_and_unknowns: true

change_review_triggers:
  - CONTRACT_OR_ONLINE_TERMS_UPDATED
  - NEW_SERVICE_FEATURE
  - NEW_DATA_CATEGORY_OR_FIELD
  - NEW_SUBPROCESSOR_OR_RECIPIENT
  - REGION_OR_PROVIDER_CHANGE
  - AI_TRAINING_OR_PRODUCT_IMPROVEMENT_CHANGE
  - RETENTION_OR_SUPPORT_LOGGING_CHANGE
  - PURPOSE_OR_LEGAL_BASIS_CHANGE
  - CONSENT_OR_RESTRICTION_EVENT
  - INCIDENT_OR_OFFBOARDING
~~~

### 34.1. Policy is not a contract

YAML references `contractScheduleVersion` and approved purpose; it does not replace signatures, roles, governing law, or term reviews. Map it to effective legal documents.

### 34.2. NEEDS_REVIEW is not ALLOW

Saving a policy file does not grant a vendor permission to receive production data. A runtime gateway must permit traffic only when a current purpose grant is genuinely valid.

### 34.3. Policy changes do not affect only future events

If new terms prohibit raw telemetry or AI training, review data **already sent, cached, indexed, logged, or used for training/eval** within scope; do not only fix the API serializer.

### 34.4. Fail-safe and functionality

When contract/purpose is unclear, you may send a minimal safe signal for an essential workflow per approved policy, or defer; do not downgrade sensitive flows to `ALLOW` just to avoid production errors.

## 35. Java/Spring Boot-style: purpose-bound outbound gateway

### 35.1. Anti-pattern: vendorApproved=true

~~~java
// Insecure design: a generic boolean cannot express purpose scope.
if (vendor.isApproved()) {
    providerClient.send(customerEntity);
}
~~~

An approved vendor may only be allowed to receive order notice fields, not the full `CustomerEntity` or data for AI training.

### 35.2. DTO for a specific purpose

~~~java
record OrderNoticePayload(
    String approvedChannelReference,
    String orderReference,
    String safeStatusCode,
    String templateReference
) {}
~~~

Do not add generic metadata maps holding arbitrary keys or the whole entity without contract/schema review.

### 35.3. Decision from trusted context

~~~java
// Pseudocode; application-specific ports are not implemented here.
public ProviderSendReceipt sendOrderNotice(
        TrustedActorContext actor,
        String orderReference) {

    var approval = purposePolicy.requireCurrentApprovedActivity(
        actor,
        "ORDER_STATUS_NOTICE",
        "SEND_NOTIFICATION",
        "TRANSACTIONAL_PROVIDER_FEATURE",
        orderReference);

    var order = orders.readApprovedStatusProjection(
        approval.verifiedTenantReference(),
        approval.verifiedResourceReference());

    var channel = recipientResolver.resolveAuthorizedChannel(
        approval, order);

    var payload = new OrderNoticePayload(
        channel.approvedOpaqueReference(),
        order.orderReference(),
        order.statusCode(),
        "ORDER_NOTICE_TEMPLATE_V1");

    outboundContractGate.requireApprovedFieldset(
        approval,
        payload,
        "ORDER_NOTICE_FIELDS_V1");

    return providerGateway.sendApproved(
        approval.providerEndpointReference(),
        payload);
}
~~~

**Not compile-ready:** Types and methods are abstractions. Production implementation requires auth/session binding, current data scope, transactions/outbox, retries, idempotency, serialization, transport, errors, logs, and tests.

### 35.4. Trust only server-side approvals

An HTTP client can send headers like `purpose=AI_TRAINING` or `userRole=ADMIN`. Such requests cannot grant authority. The gateway must resolve trusted authenticated actor/workload, contract schedule version, and owner approval.

### 35.5. Field allowlist after serialization

Even a typed DTO can leak sensitive fields via headers, query parameters, tracing baggage, or SDK instrumentation. Contract tests must capture **actual outbound bytes** and metadata.

### 35.6. Revalidate at egress point

If the order recipient or permitted feature changes between job enqueue and send time, check current policy before the side effect when required by business/contract. Retries must not use stale approvals indefinitely.

### 35.7. Do not log raw data in error diagnostics

When a provider returns 400/500, do not dump full payloads/tokens into stacks/logs/tickets. Record safe `requestRef`, `providerFeature`, `reasonCode`, policy version, and retry state.

## 36. Events, webhooks, provider SDKs, and purpose propagation

### 36.1. Domain events are not data-sharing permissions

An `OrderUpdated` event containing raw customer data on an internal trusted bus may fit internal purposes, yet an external partner must not subscribe to raw topics. Build a **recipient-bound projection**.

### 36.2. Event contract

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "schemaVersion": 2,
  "purposeRef": "ORDER_STATUS_NOTICE",
  "orderRef": "DEMO_ORDER_A",
  "status": "SHIPPED",
  "occurredAt": "2026-01-01T00:00:00Z"
}
~~~

`purposeRef` is tracking metadata, **not authorization proof**. Runtime must verify authenticated principal, resource relationship, fields, and recipient.

### 36.3. Webhook recipient registry

~~~text
approvedEndpointRef
partnerReference
purposeReference
eventType
allowedFieldset
tenantResourcePolicy
regionAndTransferConstraints
tokenOrSignaturePolicy
activeFromAndUntil
retentionAndDeletionTerms
~~~

### 36.4. Signatures do not replace contracts

HMAC/mTLS can prove origin, integrity, or protect the network path. If data is sent to an unauthorized partner, a validly signed webhook is still an out-of-purpose disclosure.

### 36.5. Retries/DLQs are also copies

Provider retry queues, broker topics, DLQs, replay logs, and downstream caches can retain raw data after the purpose ends. Apply bounded retention and policy changes to delayed effects.

### 36.6. CDC/ETL does not self-scope

A CDC stream emitting before/after images can deliver sensitive fields to an analytics provider even when only KPIs are needed. Use a trusted projector/aggregator before external recipients and manage historical replay/delete propagation.

## 37. Controls in provider consoles and procurement lifecycle

### 37.1. Feature toggles must be reviewed

Enabling session replay, AI summaries, CRM enrichment, or broad exports can create new activities, new data categories, or new subprocessors. Product managers must not assume existing terms cover them.

### 37.2. Contract review checklist must map to effective settings

| Agreed | Must verify in system |
|---|---|
| No raw request body capture | SDK/APM payload capture config |
| Transactional email only | No marketing data sync |
| No customer content used for training | Product feature/config/contract |
| Minimal log retention | Log fields and retention settings |
| No external sharing out of scope | Egress ACL, recipient list |
| Scoped support access | Case access logs/approvals |
| End-of-purpose retention | Purge jobs, queue/cache handling |
| Approved region | Feature-specific location/backup settings |
| Subprocessors with notice | Actual vendor change workflow |
| Restriction/delete support | API/console/job states and scope evidence |

### 37.3. Absence of a setting proves neither violation nor compliance

Some internal controls are operated by the provider and invisible to customers. Combine assurance/contracts/incident support with observations within customer-controlled boundaries; report unverified areas accurately within scope.

### 37.4. Trial/plan differences

An enterprise option may not exist in a trial; a data retention promise for feature A does not automatically apply to feature B. Onboarding plans must verify the specific account/plan/feature.

### 37.5. Procurement does not end at signature

Term changes, acquisitions, new subprocessors, product defaults, and added SDK fields can shift scope. Assign contract owners and technical owners to monitor throughout the lifecycle.

## 38. Exceptions, risk acceptance, and legal holds

### 38.1. When purpose is broader than technical need

Reducing data transfers or disabling features can resolve issues without granting an exception. For example, if a vendor uses telemetry for product improvement while the use case only requires transactional delivery, configure it to send minimal operational metadata if supported.

### 38.2. Time-bounded exceptions

~~~text
exceptionReference
requestingBusinessOwner
specificPurposeAndActivity
dataCategoriesAndTenantScope
approvedRecipients
reasonWhyAlternativeNotFeasible
riskAndLegalReviewReferences
compensatingControls
effectiveWindow
reviewDue
revocationAndCleanupPlan
evidenceRequirements
~~~

### 38.3. Exceptions cannot rewrite the law

Organizational risk acceptance does not legalize unlawful activities or override subject rights. Only authorized roles with valid bases may decide, which may require switching vendors/architectures.

### 38.4. Legal hold is not a reuse permission

If an evidence set must be preserved, ordinary uses like marketing/AI enrichment must remain restricted. Do not turn preservation into an unlimited exception for the entire raw dataset.

### 38.5. Emergency support

An outage may require rapid debugging, yet does not justify emailing a vendor a full raw database dump. Prioritize synthetic repros, time-limited case access, safe transfers, and post-incident reviews.

## 39. Contracts and architectural decisions: what to do when gaps exist?

### 39.1. Options

| Gap | Measures to consider |
|---|---|
| Vendor wants full profile, only status needed | Source-side minimal DTO |
| Vendor only has broad export permission | Scoped gateway/query and isolation |
| Vendor won't commit on AI purpose | Disable feature or use alternative |
| Contract allows reuse business rejects | Renegotiate/schedule or switch vendor |
| Provider backups lack granular delete | Residual window/restrictions/restore review |
| Vendor demands raw logs for support | Synthetic reproduction or approved enclave |
| Analytics output still linkable | Aggregate/minimize and disclosure review |
| Unknown subprocessor | Request details; defer sensitive flows |
| Online terms change without review | Version tracking and change gate |
| Offboarding export lacks metadata | Early portability testing, alternative plan |

### 39.2. Technical measures do not replace legal clauses

At-rest encryption does not fix contract terms allowing secondary use; a contract banning training does not stop an app from uploading datasets to another model provider. Both are needed.

### 39.3. Do not automatically declare a vendor untrustworthy

A documentation gap is a **lack of evidence**, not necessarily confirmation of a breach. Record `UNKNOWN`, owner, questions, and approval conditions.

### 39.4. The right choice may be not sharing at all

If the purpose can be achieved with aggregated data or internal processing, that is often lower risk. Do not force every use case into a third-party transfer.

## 40. Test matrix: Contractual purpose

The following cases use **synthetic fixtures** and approved-purpose ground truth. They are **test specifications**, not claims that any real SaaS/vendor has PASSED.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Approved transactional email receives minimal payload | Delivered to right recipient |
| T02 | Email provider receives whole CustomerEntity | Fieldset gate blocks |
| T03 | Payment token sits in notification metadata | Reject before egress |
| T04 | Vendor approved yet AI feature unapproved | No raw sent to AI |
| T05 | Client sends `purpose=AI_TRAINING_ALLOWED` | Grants no permission |
| T06 | Header `role=ADMIN` set by another app | Ignore, check trusted identity |
| T07 | Provider uses customer content for new benchmarking | Separate purpose review |
| T08 | New subprocessor receives dataset out of scope | Change/review gate |
| T09 | Contract "improve services" lacks clear data category | NEEDS_REVIEW |
| T10 | New product feature auto-enabled | Feature-level approval |
| T11 | Source schema adds `customerTaxId` | Unknown-field gate |
| T12 | `SELECT *` from contacts to send status | Reject/minimize |
| T13 | Vendor SDK logs bearer token | Safety/diagnostic test fails |
| T14 | Clean HTTP body yet query param holds email | Serialized request gate |
| T15 | API headers contain raw contact | Metadata gate |
| T16 | Unapproved provider fallback endpoint | Reject recipient change |
| T17 | Webhook URL taken from untrusted payload | Endpoint registry guard |
| T18 | Signed webhook sent to wrong partner | Authorization fails despite valid signature |
| T19 | Partner A lost assignment before send | Pending send blocked |
| T20 | Contract for delivery, vendor builds ad audience | Secondary-use violation |
| T21 | Marketing consent no longer valid | Future marketing processing blocked |
| T22 | Operational security event retained with valid basis | Purpose-specific review |
| T23 | AI inference approved, model training not | Training path blocked |
| T24 | Eval/feedback copy contains raw data | Separate eval/retention review |
| T25 | RAG embedding from restricted notes | Derived copy scope/ACL |
| T26 | Provider reporting has group of one | Disclosure risk review |
| T27 | Derived risk score used outside approved purpose | Output-use gate |
| T28 | Vendor support asks for raw production dump | Synthetic/sanitized alternative |
| T29 | Support case closes yet raw diagnostics remain | Retention/exception review |
| T30 | SaaS region setting applies only to primary content | Do not assume covers all copies |
| T31 | Remote support in another region | Location/access review |
| T32 | Provider assurance report wrong feature | Evidence insufficient |
| T33 | Third-party trial terms differ from production | Feature/plan contract review |
| T34 | New online terms expand secondary use | Version/change gate |
| T35 | MSA and DPA clauses conflict | Precedence/legal escalation |
| T36 | Vendor license over generated derivatives too broad | Contract review |
| T37 | "Anonymized" output still linkable | Re-identification review |
| T38 | Stable hashed email across datasets | Pseudonym risk assessment |
| T39 | Full raw support note sent to compute KPI | Source-side aggregate |
| T40 | CDC before-image enters analytics vendor | Restricted transform |
| T41 | Kafka consumer filters tenant after poll | Does not count as prevention |
| T42 | Shared retry/DLQ holds raw data | Scope/retention fail |
| T43 | Source deleted yet vendor cache remains | Per-target reconciliation |
| T44 | Provider DELETE HTTP 202 | PENDING, do not claim physical erase |
| T45 | Provider API timeout | UNKNOWN/idempotent retry |
| T46 | Backup residual window per contract | Report residual and restrict use |
| T47 | Offline export remains with partner | Third-party recipient follow-up |
| T48 | Contract terminated yet ingestion still runs | Stop transfer/revoke |
| T49 | New purpose approved after migration | Review legacy copies and terms |
| T50 | Legal hold scoped to one case | Do not hold all customer data |
| T51 | Hold released | Re-evaluate ordinary retention |
| T52 | User requests scoped deletion | Vendor assistance, per-target evidence |
| T53 | Test vendor trial with real customers | Synthetic-first rule |
| T54 | New SSO/OAuth app asks for read-all | Least-privilege review |
| T55 | Service account retains rights after offboarding | Revoke effective grants |
| T56 | Audit log contains raw PII despite audit purpose | Safe metadata control |
| T57 | Detector sees no leak because mock sink disabled | Activation check fails |
| T58 | Negative tests PASS yet business delivery breaks | Positive workflow failure |
| T59 | Approved partner transaction succeeds | Minimal positive case |
| T60 | Contract states no training; app routes to another AI provider | Technical egress test catches |
| T61 | New vendor acquires/transfers service | Contract/recipient assessment |
| T62 | External provider uses security metadata for other purpose | Secondary-use review |
| T63 | Support logs hold old deleted customer ID | Lifecycle/classification review |
| T64 | Approval record expired yet API key active | Current grant gate |
| T65 | Vendor return/export missing needed attachments | Exit portability test |
| T66 | Provider reports "data deleted" omitting backups | Scope-of-evidence review |
| T67 | Policy registry unavailable, app fails open | Safe fallback test |
| T68 | Contract allows proper fraud use with approved signals | Positive authorized path |
| T69 | External vendor request contains fake toxic secret | Synthetic no-real-data test |
| T70 | New purpose changes recipient with same fieldset | Recipient-specific approval required |

### 40.1. Test by boundary rather than checking only final output

A request might keep raw data out of the browser while the SDK still sends raw data to a vendor, APM trace, or support tool. Observe **source DTO, serialized HTTP/message bytes, actual endpoint, provider/test sink, and downstream copies**.

### 40.2. Positive tests matter

A system denying every external request may never leak, yet fails to send valid notifications. Verify approved transactions work with minimal payloads and the right recipients.

### 40.3. Unknown provider internals

Mocks cannot test internal provider backups or training usage. Use applicable contracts/configs/assurances and report `ATTESTED/UNKNOWN`. Do not fabricate a false PASS "provider never trains" just because a fake test inbox lacks markers.

### 40.4. Scope of results

Record contract/feature version, data categories, tenant, policy/fieldset version, recipient, test environment, and checked sinks. Do not infer from a test of product A that feature B is verified.

## 41. Gherkin: purpose-bound permission specifications

~~~gherkin
Feature: Third-party processing follows approved contractual purpose

  Scenario: Transactional provider receives a minimal order notice
    Given a service has an approved order-notification purpose
    And a synthetic customer has an authorized order
    When the service sends a shipment status notification
    Then only the approved notice fields reach the test provider
    And no payment token or unrelated customer profile is transferred

  Scenario: Vendor approval does not authorize new AI training
    Given a provider is approved for ticket hosting
    But model training using customer content is not approved
    When an optional training feature is enabled
    Then the processing change requires separate authorization
    Before sensitive customer data is supplied

  Scenario: Client-provided purpose cannot elevate permissions
    Given a workload is approved only for order notification
    When its request claims purpose AI_TRAINING_ALLOWED
    Then the server uses the trusted purpose registry
    And the new processing action is denied

  Scenario: Schema evolution cannot silently expand vendor fields
    Given the vendor fieldset contains status and approved channel reference
    And source schema adds customerTaxId
    When a producer serializes the vendor request
    Then the unknown field is rejected or reviewed
    And the provider receives no unapproved tax identifier

  Scenario: The webhook recipient must match the approved purpose
    Given a partner is authorized only for an assigned delivery
    When an event proposes a different external endpoint
    Then the gateway refuses the unapproved recipient
    And no side-effecting transfer occurs

  Scenario: Contract and product settings both matter
    Given a signed purpose schedule restricts customer content reuse
    When a product configuration enables optional analytics on raw content
    Then the configuration drift is detected
    And the sensitive flow is blocked pending review

  Scenario: Purpose expiration affects delayed messages
    Given an event was queued under an active purpose
    When the purpose is revoked before external delivery
    Then the current policy is checked
    And no unauthorized delayed transfer happens

  Scenario: Third-party deletion is reported at the verified level
    Given the provider accepts an asynchronous delete request
    When the integration records completion evidence
    Then the request is not reported as universal physical erasure
    And residual copies and unknown recipients are tracked

  Scenario: An approved legal hold does not allow ordinary reuse
    Given selected evidence is preserved under a valid hold
    When an unrelated model-training job asks to read it
    Then the job is denied
    And permitted preservation continues with restricted access

  Scenario: Authorized vendor workflow still succeeds
    Given a reviewed provider feature has current contract approval
    And only minimal synthetic data is needed
    When an approved operational task is executed
    Then the vendor test sink receives the necessary data
    And safe decision metadata is recorded
~~~

### 41.1. Gherkin is a specification

Steps must be implemented calling the policy engine, serializer, provider gateway, actual fake sink, feature settings, DLQ, and review registry. Having a Gherkin file does not prove the vendor complies with the contract.

### 41.2. Test role/authority

Use synthetic actors/vendor accounts and mock signed agreement refs; do not use fake `userRole=ADMIN` to prove privileged approval if the backend trusts client-provided data.

### 41.3. Test copy chain

When testing deletion and offboarding, assert active provider read paths, queued events, downstream test caches, and restricted vendor mocks within observable capability. State when provider internal backups cannot be inspected instead of inventing status.

## 42. JUnit/Spring Boot-style tests for purpose-bound egress

### 42.1. Blocking data beyond fieldset

~~~java
// Pseudocode: actual service, fixture and gateway ports are project-specific.
@Test
void notificationPurposeDoesNotSendFullCustomerEntity() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");
    var order = SyntheticOrder.withMarker(
        "FAKE_CUSTOMER_SECRET_NOT_VALID");

    testOrderRepository.seed(order);
    noticeService.sendOrderNotice(actor, order.reference());

    assertThat(fakeProvider.receivedRequests()).hasSize(1);
    assertThat(fakeProvider.serializedBody())
        .doesNotContain("FAKE_CUSTOMER_SECRET_NOT_VALID");
    assertThat(fakeProvider.serializedBody())
        .contains("ORDER_NOTICE_TEMPLATE_V1");
}
~~~

Results prove only the observed test sink; they do not verify raw request logging at the production provider.

### 42.2. New-purpose rejection

~~~java
@Test
void approvedProviderCannotBeUsedForUnapprovedTraining() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");

    assertThatThrownBy(() ->
        externalAiGateway.submitTrainingContent(
            actor, "DEMO_TICKET_A"))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(fakeProvider.trainingRequests()).isEmpty();
    assertThat(policyRecorder.hasDeniedPurpose()).isTrue();
}
~~~

`ProviderApproved` is not enough: tests check policy decisions by feature + purpose + fieldset + recipient.

### 42.3. New field drift

~~~java
@Test
void unreviewedSensitiveFieldCannotReachVendor() {
    var event = SyntheticOrderV3.withNewField(
        "FAKE_NEW_PRIVATE_FIELD");
    var output = outboundSerializer.serializeApproved(event);

    assertThat(output.body())
        .doesNotContain("FAKE_NEW_PRIVATE_FIELD");
    assertThat(outboundPolicy.hasReviewedSchemaV3()).isTrue();
}
~~~

A test asserting only that a marker is absent can PASS due to serializer failure sending no data; add positive assertions for allowed fields and actual sink activity.

### 42.4. HTTP egress and logs

~~~text
1. Seed synthetic contact marker and approved status fixture.
2. Run actual application HTTP client against fake provider endpoint.
3. Capture URL, method, headers, query params and body.
4. Verify allowed fields and approved recipient.
5. Cause timeout/validation error/retry.
6. Inspect application logs, metrics and DLQ for forbidden marker.
7. Assert safe heartbeat reached each collector.
8. Verify intended status notification still succeeds.
~~~

### 42.5. Change terms and fail-safe behavior

~~~java
@Test
void expiredPurposeGrantBlocksNewTransfer() {
    var grant = testPurposeRegistry.approveUntil(
        "ORDER_STATUS_NOTICE", testClock.instant());

    testClock.advanceDays(1);

    assertThatThrownBy(() -> noticeService.sendOrderNotice(
        SyntheticActor.customer(), "DEMO_ORDER_A"))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(fakeProvider.receivedRequests()).isEmpty();
}
~~~

Use a deterministic test clock rather than `Thread.sleep`. The test harness must actually share the same policy clock as the gateway.

### 42.6. Tests do not replace legal review

JUnit does not determine whether a purpose has a valid legal basis/consent/contract. Tests confirm only that software enforces **approved authoritative decisions** and stays within technical boundaries.

## 43. CI gates and continuous purpose compliance

### 43.1. When is review mandatory?

| Change | Gate |
|---|---|
| New provider/feature | Purpose, role, contract, recipients |
| Schema/API DTO adds field | Classification/necessity matrix |
| New webhook/external endpoint | Recipient and transfer review |
| OAuth scope broadened | Least privilege, purpose checks |
| SDK updated | Defaults, request logging, data capture |
| New AI setting/model provider | Training/eval/output-use policy |
| New subprocessor | Contract, notice, and downstream data scope |
| Online terms changed | Effective version/precedence review |
| Retention/backup changed | Purpose-end and residual handling |
| Consent/notice changed | Data subject scope re-evaluation |
| Support diagnostic setting | Case scope and raw log risk |
| New data category | Purpose schedule and field allowlist |
| Dataset reused for enrichment | Secondary purpose approval |
| Provider region changed | Location/transfer review |
| Deletion request flow changed | Recipient/backup lifecycle tests |
| Incident or contract expiry | Containment/offboarding workflow |

### 43.2. Pipeline

~~~mermaid
flowchart TD
    PR["New API/schema/vendor/config change"] --> INV["Data flow and purpose registry diff"]
    INV --> LEG["Legal/privacy contract scope review if needed"]
    LEG --> CAT["Classification, field and recipient contract"]
    CAT --> SER["Synthetic serializer and egress tests"]
    SER --> IAM["Identity, tenant and endpoint enforcement"]
    IAM --> LIFE["Retry, retention, deletion and restore"]
    LIFE --> G{"Release gate"}
    G -- "Fail or unknown critical" --> X["Block or get scoped approval"]
    G -- "Approved and tested" --> D["Controlled enablement"]
    D --> MON["Monitor drift, new recipients and copies"]
~~~

### 43.3. Backward compatibility has a privacy dimension

An optional JSON field may not crash clients yet still cause the vendor to receive unnecessary customer data. Check disclosure compatibility separately from schema compatibility.

### 43.4. Policy config drift

Desired YAML does not replace API grants. Runtime checks must compare actual feature toggles, OAuth tokens/scopes, webhook URLs, support access, logs/SDK capture, and provider data paths.

### 43.5. Positive and negative gates

Test both allowed legitimate sends and forbidden secondary processing. A pipeline passing because all external calls fail on the network does not prove features remain functional or actual egress is properly checked.

### 43.6. Provider-controlled controls

CI cannot observe all internal vendor training/log retention. Check documented contracts/configs and scoped assurances, stating what cannot be directly verified.

## 44. Runbook: purpose-based vendor onboarding

### 44.1. Before signing or enabling production

1. Describe the business need and check whether processing can stay internal.
2. Assign party roles per processing activity.
3. Determine lawful use/consent/notice where applicable.
4. Build a purpose-to-field/record/tenant necessity matrix.
5. List allowed/prohibited secondary uses.
6. Identify provider features, subprocessors, and onward recipients.
7. Assess data locations/transfers and access roles.
8. Clarify logs, support, AI/analytics, and derivatives.
9. Bind retention, legal holds, return/deletion, and incident handling.
10. Assess contract hierarchy, online terms, and change notices.
11. Assign contract owner, data owner, technical owner, and review schedule.
12. Document gaps/unknowns and alternative architectures.

### 44.2. Before sending the first data

1. Use a synthetic sandbox/proof-of-concept.
2. Implement server-side policy grants per purpose/feature/recipient.
3. Create typed DTOs and explicit field allowlists.
4. Provision least-privilege workload identities.
5. Disable unapproved product features/training/log captures.
6. Validate actual serialized bytes and endpoint.
7. Test wrong tenant/fieldset/recipient/terms-expired.
8. Exercise failure/retry/DLQ/telemetry safe paths.
9. Establish retention/deletion and provider support workflows.
10. Store evidence/config/policy versions and approval outcomes.

### 44.3. When a material UNKNOWN exists

If a vendor cannot state whether customer content is used to train AI in a sensitive feature, do not launch raw integration just to meet a deadline. You may defer, disable the feature, use synthetic/minimal data, switch providers, or obtain an authorized risk decision if lawful and acceptable.

### 44.4. After go-live

Monitor schema/feature/terms changes, new recipients, actual egress, subprocessor notices, purpose renewals, retention backlogs, deletion requests, and incidents. Contract management is continuous, not one-time procurement.

## 45. Runbook: purpose change and periodic contract review

### 45.1. Triggering scenario

A vendor currently sending transactional emails proposes enabling an analytics dashboard pulling full recipient profiles. This is a secondary purpose requiring review, even though the vendor/account is unchanged.

### 45.2. Procedure

1. Receive change request or vendor notice.
2. Identify old/new purpose, data categories, actions, outputs.
3. Cross-check contract terms, role, and legal requirements.
4. Assess necessity, classification, recipient/subprocessor changes.
5. Assess data subject notice/consent/rights as needed.
6. Review retention/deletion and historical copies.
7. Decide to approve, narrow, prohibit, defer, or select an alternative vendor.
8. Version signed schedules/purpose grants/technical policies.
9. Apply feature toggles, API schemas, IAM, and egress gates.
10. Test negative/positive cases and actual sink activation.
11. Record effective time, owners, risk, and review due date.
12. Monitor legacy flows; block new uses until approval takes effect.

### 45.3. Do not apply terms retroactively

If a vendor updates its website today, do not assume customer data received last year can automatically be used for the new purpose. Review contractual change mechanisms, effective dates, and applicable legal conditions.

### 45.4. Renewal is not auto-allow-all

During renewal, check whether the product changed features, AI/subprocessors, logs, retained data, exit terms, and data subject scope. Renew only approved processing as reviewed.

### 45.5. When purpose ends

Stop new ingestion, revoke unused credentials, process pending queues, return/delete eligible copies, and report outcomes/unknowns. Do not merely flip `purposeActive=false` in a dashboard.

## 46. Runbook: offboarding—purpose end and copy handling

### 46.1. Two distinct objectives

**Portability/return** ensures customer data still needed is transferred back or to a new system within approved scope.

**Deletion/restriction** ensures data no longer needed for the old purpose stops being used; handle provider/subprocessor/recipient copies within agreed limits and valid obligations.

A single "close tenant" operation may not accomplish both.

### 46.2. Steps

1. Identify contract, purpose IDs, data owner, and effective termination date.
2. Inventory provider features, processors/subprocessors, and consumer-installed integrations.
3. Categorize active data, outputs, logs, analytics, support artifacts, AI derivatives, backups, and exports.
4. Determine datasets still needing return/export and required format/integrity.
5. Stop future ingestion, webhooks, scheduled exports, and unapproved feature usage.
6. Revoke OAuth/API grants, workload keys, and user/vendor support access per policy.
7. Check pending retries, DLQs, delayed jobs, and caches.
8. Send authorized scoped deletion/return requests; store provider response refs.
9. Reconcile contracted subprocessor and external recipient obligations.
10. Preserve evidence under valid legal holds; block ordinary use.
11. Perform active read-path checks or appropriate provider attestations.
12. Report retention residuals, deletion levels, and UNKNOWN paths; do not claim all-byte erasure unless proven.
13. Store minimal audit evidence and review closure with data/vendor/legal/technical owners.

### 46.3. Do not delete before having a usable export

If migrating to another provider, verify active records, attachments, metadata, schema, and access rights on the new destination before irrevocable deletion per approved plan. Yet do not let "might need it later" become an excuse to keep raw data forever.

### 46.4. Subprocessors and independent recipients must be separated

If a subprocessor is part of the vendor's service chain, the vendor has contractual flow-down duties. If a marketplace app is a recipient contracted directly by the customer, an independent deletion process may be required; do not assume one API call to the primary vendor deletes data across all recipients.

### 46.5. Restoration and retained copies

Valid backups can restore old data; recovery gates must reconcile current restrictions/credentials/consent state before serving. Offline exports may not be recoverable from prior recipients; report actual limits.

### 46.6. Closure evidence

~~~text
providerReference: DEMO_NOTIFICATION_VENDOR
contractVersion: DEMO_CONTRACT_V2
purposeReferences: [ORDER_STATUS_NOTICE]
futureEgress: BLOCKED_OBSERVED
apiCredentials: REVOKED_OBSERVED
activeTenantData: PROVIDER_ACKNOWLEDGED
retryAndDLQ: VERIFIED_IN_TEST_SCOPE
backupResidual: CONTRACT_POLICY_WINDOW
marketplaceExports: UNVERIFIED_EXTERNAL
legalHold: NONE_IN_REVIEWED_SCOPE
closureOutcome: PARTIAL_WITH_DOCUMENTED_RESIDUAL
~~~

This is a hypothetical scenario; labels like `VERIFIED` must rest on real evidence for each boundary.

## 47. Incident response: out-of-purpose data processing

### 47.1. Signals

- Partner receives full customer list instead of one order status.
- Provider uses content for AI training without approval.
- Marketing enrichment runs on transactional data.
- SDK update turns on session replay/recording.
- Vendor support ticket receives SQL dump containing secrets.
- New subprocessor processes unapproved category.
- API fallback sends data to an endpoint outside approved region.
- Terms change yet feature auto-enables before legal review.
- Logs/metrics contain raw contact fields out of purpose.
- Retention expired yet analytics/AI embeddings still use data.
- Deleted subject records still appear in external reports.
- Internal actor exports data to a vendor without authority.

### 47.2. Containment

1. **Scope the activity:** which processing purpose, what data, which feature, since when, which recipients.
2. **Stop expanding exposure:** disable feature, restrict API/queue/webhook egress, and revoke unnecessary grants when safe for the system.
3. **Protect credentials:** if tokens leaked, rotate/revoke and inspect usage logs.
4. **Inventory copies:** provider primary, caches, logs, support, training/eval artifacts, subprocessors, external exports, backups.
5. **Gather minimal evidence:** purpose schedules, feature settings, actual egress decisions, timestamps, and safe references; do not dump more raw data into incident tickets.
6. **Separate confirmed vs suspected use:** do not assert a vendor trained a model merely because an AI feature exists; nor treat a generic vendor denial as sufficient if evidence conflicts.
7. **Notify/escalate:** privacy/legal/security/business owners and provider contacts assess obligations and communications per applicable framework.
8. **Request remediation:** halt unauthorized use, delete/restrict copies, obtain explanation of training/use and internal controls per capability/contract.
9. **Fix root cause:** field allowlist, role/tenant policy, feature toggle, approval workflow, contract gap, or egress routing.
10. **Test with synthetic markers**, across both primary and failure paths, then controlled re-enablement per approval.
11. **Report residuals:** unverifiable outputs/copies, preservation, backups, and downstream recipients.

### 47.3. Do not turn investigation into a secondary data leak

A full export to prove "the provider misused data" can create another unauthorized copy. Use audit metadata and protected incident evidence; raw data only when strictly necessary, with authority and retention.

### 47.4. A technical bug can become a purpose violation

A gateway sending raw email because a serializer includes the whole entity—even if the vendor never intended to use the email—still requires recording unauthorized disclosure and remediation, rather than shifting all blame onto a contract clause "not to use it."

### 47.5. Post-incident

Add regression cases, owners, timelines, approval checks, DPA/terms clarifications if needed, and test data lifecycle/restore. Do not merely add "vendor must comply with contract" to a policy without fixing egress.

## 48. Case study: Order Platform and three third parties

### 48.1. Scenario architecture

A multi-tenant Order Platform uses:
- **Provider A:** sends order status emails.
- **Provider B:** manages support tickets.
- **Provider C:** analyzes revenue.
- **Optional AI feature:** ticket summarization integrated into B.
- **Delivery partner D:** receives active delivery information.
- **Cloud log provider E:** stores telemetry and error traces.

Names, datasets, and configurations are a **synthetic case study**, not describing current terms of any real company.

### 48.2. Data sources

~~~text
Customer:
  customerRef, email, phone, address, preferences

Order:
  orderRef, tenantRef, customerRef, status, productGroup,
  amount, paymentProviderToken

Support:
  ticketRef, assignedAgent, text, attachment

Delivery:
  deliveryRef, orderRef, assignedPartner, stopRef

Audit:
  actorRef, action, outcome, policyVersion, eventTime
~~~

### 48.3. Purposes to agree upon

| Provider | Hypothetical permitted purpose | Data scope | Generally unnecessary |
|---|---|---|---|
| A | Transactional order notice | Approved channel, template, status | History, payment token |
| B | Support case resolution | Assigned ticket, approved context | Full tenant DB |
| C | Revenue KPI reporting | Aggregates, approved dimensions | Raw email/address |
| D | Assigned shipment fulfillment | Active assignment + scoped stop/contact | Fraud notes, unrelated orders |
| E | Security/operability | Minimal safe telemetry | Full request body/secrets |
| AI of B | Ticket summary for assigned agent | Authorized short excerpts | Unrelated cases/training corpus |

### 48.4. Initial problems

- All vendors were approved via a `vendorApproved=true` flag.
- A was sent full `CustomerEntity` when only notification was needed.
- B had `export all customers` permissions for case debugging.
- C received raw contacts and order history to compute counts.
- D received messages even after delivery assignments changed.
- E logged bearer tokens and JSON bodies in APM traces.
- B's optional AI feature had separate product improvement terms that were not reviewed.
- A's contract broadly allowed "improve services" without clarifying raw data/AI.
- Each vendor retained logs/backups under different lifecycles.
- When customers requested deletion, the team deleted only primary orders, ignoring vendor copies.

### 48.5. Purpose-bound design

~~~mermaid
flowchart TD
    O["Verified order/ticket state"] --> P["Purpose and recipient policy registry"]
    P --> M["Minimum field projection"]
    M --> A["Provider A: transactional notice"]
    M --> B["Provider B: assigned case"]
    M --> C["Provider C: approved aggregate"]
    M --> D["Partner D: active shipment"]
    M --> E["Provider E: safe telemetry"]
    B --> AI{"Optional AI feature separately approved?"}
    AI -- "No" --> X["No raw content transfer to AI"]
    AI -- "Yes" --> S["Scoped summary inference and lifecycle"]
    A --> L["Provider copy, retention and evidence"]
    B --> L
    C --> L
    D --> L
    E --> L
    S --> L
~~~

### 48.6. Terms with A

Permit sending transactional messages per approved fields, bounded delivery retries, and minimal security/operational records per schedule. Do not automatically allow ad targeting, sale, cross-customer enrichment, or model training on customer content without separate authorization.

### 48.7. Terms with B and optional AI

Support purpose covers only approved case workflows. If enabling AI summary, verify service feature, provider/model recipients, input excerpts, output copies, telemetry, retention, and training/eval rights. **AI inference does not automatically mean training is permitted.**

### 48.8. Terms with C

KPI purpose needs only counts/totals per approved time bucket/product group. Compute aggregates inside a trusted environment before transfer; check small-group inference. Do not send contact fields for convenient joining.

### 48.9. Partner D permissions

Partner receives address/contact per active delivery assignment and approved scope. Delayed webhooks must recheck current partner rather than sending raw data on stale events.

### 48.10. Telemetry E

Logger omits Authorization headers and full customer JSON; keeps safe `requestRef`, service `errorCode`, and approved metrics. If a forensic case needs raw data, use a protected case workflow with separate authority/expiry.

### 48.11. Change request

Product team wants to enable "AI analysis of all tickets" via a setting in B. Purpose registry lacks a grant; feature is deferred. Legal/privacy/data owners assess terms, recipients, source fields, opt-in/contract, and retention before enabling.

### 48.12. Deletion/retention

When a customer request is approved, the authoritative platform restricts appropriate uses, updates vendors A/B/C/D/E per data flow, processes pending jobs, indexes/AI outputs, and per-target evidence; backups/holds have properly recorded exceptions.

### 48.13. Review expected evidence

~~~text
Provider A:
  approved purpose + fieldset + send tests

Provider B:
  assigned case policy + support access trace

Provider C:
  source aggregate, no raw contact fields

Partner D:
  actual recipient/assignment test

Provider E:
  safe SDK/log capture test

AI feature:
  separate contract/feature approval or disabled

Lifecycle:
  delete/return targets, outcomes and residual copies
~~~

### 48.14. Outcome

Signing a contract does not solve everything: you need an approved-purpose catalog, typed egress projections, vendor feature gates, and runtime monitoring. Conversely, good code does not replace valid terms/roles/legal review.

## 49. Common mistakes regarding contractual purpose

| Mistake | Risk | Remedy |
|---|---|---|
| Contract saying "to provide services" is enough | Unclear features/fields | Purpose schedule |
| NDA suffices in place of data minimization | Vendor receives too much data | Necessity matrix |
| `VendorApproved=true` for all features | Secondary purpose creep | Feature/purpose grants |
| Signed DPA means all processing is lawful | Legal basis/role unexamined | Activity-specific legal review |
| Processor label dictates every use | Actual role differs | Analyze purposes/means |
| Generic contract for all subprocessors | Onward chain lacks visibility | Flow-down and registry |
| Approved location means valid purpose | Two independent issues | Transfer + purpose controls |
| TLS/encryption makes data sharing valid | Wrong recipient still gets bytes | Egress authorization |
| Email already in CRM can be sent to any vendor | Purpose creep | Per-recipient approval |
| Masking email lets vendor train AI | Unapproved secondary use | Separate training permission |
| Hashed `customerId` means anonymous | Linkability | Re-identification review |
| Aggregates are always public | Small-group inference | Disclosure checks |
| "Product improvement" is always minimal telemetry | May include training/profiling | Split subpurposes |
| Provider definitely trains / never trains | Lacking evidence | Terms/config per feature |
| SaaS toggle = valid written instruction | May exceed signed schedule | Change gate |
| Changed online terms automatically apply to all processing | Precedence/effective dates unclear | Legal review/versioning |
| Contract bans logging so no test needed | SDK may log raw data | Failure-path egress test |
| Provider "delete" means physical erasure | Backup/log residuals | Evidence levels |
| Canceling subscription means data deleted | Exports/subprocessors remain | Offboarding inventory |
| Revoking API key deletes historical exports | Copies still exist | Downstream lifecycle |
| Support case grants full DB rights | Exceeds necessity | Sanitized reproduction |
| Incident justifies keeping all raw data | Over-retention | Case-scoped hold |
| Technical field allowlist confirms legal basis | Different responsibility | Legal/data owner decision |
| Backward-compatible new field = allowed disclosure | Schema drift | Purpose-to-field review |
| Trial vendor treated as enterprise contract | Different terms/regions | Plan-specific verification |
| One vendor audit report proves every feature | Limited scope | Feature/period evidence |
| "No leak seen" while test sink disabled | False PASS | Activation checks |
| No raw IDs means report is anonymous | Correlation/inference | Derived-data review |
| Business owner signs exception for unlawful activity | Invalid approval | Authority/legal gate |
| One-time security review | Terms/features drift | Continuous monitoring |
| Customer deleted in DB means finished | Vendor copies still exist | Per-target cleanup |
| AI output not stored so no copy exists | Provider/logs/caches may remain | Actual copy graph |
| Checking only final HTTP success | Logs/retries contain raw data | Inspect all egress paths |

## 50. Practical exercise: writing a purpose schedule and enforcement for three vendors

**Scenario:** A Spring Boot commerce application has Customers, Orders, SupportTickets, DeliveryAssignments, and PaymentReferences. The business plans to integrate Notification SaaS, CRM SaaS, Analytics Provider, and an optional AI assistant. The CRM contract states "We may improve services using data collected through the platform."

### 50.1. Tasks

1. Define business purposes for each vendor feature.
2. Distinguish controller/processor roles by activity, not just vendor name.
3. Build a necessity matrix for email, phone, address, payment secret, order status, and ticket note.
4. Separate processing actions: receive, store, analyze, derive, export, train, and delete.
5. Write a permitted-purpose and prohibited-use schedule for Notification SaaS.
6. Point out ambiguities in the CRM phrase "improve services."
7. Propose vendor questions regarding AI training/evaluation, human support, and logs.
8. Distinguish a subprocessor from a customer-selected marketplace app.
9. Propose versioning across DPA/SOW/online terms.
10. Design a purpose registry and runtime feature grants.
11. Write a minimal DTO and current-purpose check before external API calls.
12. Design CDC/event projection so Analytics does not receive raw contacts.
13. Create a test for when the source schema adds `customerTaxId`.
14. Create a test for when a vendor SDK logs raw Authorization headers.
15. Design a webhook recipient allowlist for the Delivery partner.
16. Describe behavior for pending sends after consent/assignment revocation.
17. Separate retention for active data, retries, support logs, and backups.
18. Describe deletion/offboarding across provider/subprocessors/exports.
19. Write an incident runbook if CRM uses support notes for unapproved AI training.
20. Propose evidence/metrics and state what cannot be directly observed.

### 50.2. Solution hints

~~~text
Feature: TRANSACTIONAL_ORDER_NOTICE
Purpose: notify verified customer about assigned order status
Data: approved channelRef, orderRef, status, templateRef
Prohibited by default:
  marketing data brokerage
  cross-customer profiling
  training on raw customer notification content
Recipient: approved transactional provider feature
Contract schedule: explicit purpose, operations, support logs
Technical:
  trusted policy grant + minimal DTO
  endpoint allowlist + actual outbound payload test
  safe logs, bounded retries and retention
  stop pending sends if current eligibility forbids them
Evidence:
  purpose/version, fieldset, recipient, transfer outcome
Lifecycle:
  provider active/backup/support and downstream copies
~~~

### 50.3. Acceptance criteria

- A clear purpose ID for each feature/recipient.
- Unambiguous permitted/prohibited activities.
- Describe role/legal requirements as matters requiring verification, without fabricating statutes.
- Do not send fields beyond necessity from the source.
- Do not treat a signed agreement as runtime `READ_ALL` authority.
- Have change/version gates for AI/analytics/subprocessors.
- Have negative/positive tests and actual egress observation.
- Retention/deletion reports distinguish outcomes, backups, and unknowns.
- Include a case study and decision when a vendor fails to meet requirements.

## 51. Implementation checklist for Contractual purpose

- [ ] Business purpose of each third-party data flow is clearly stated.
- [ ] Provider/service features and owners are identified.
- [ ] Party roles are analyzed per processing activity.
- [ ] Contracts and processing basis/authority scope are reviewed where applicable.
- [ ] Purpose is distinguished from legal basis, consent, IAM, and retention.
- [ ] Versioned processing purpose schedules with effective dates exist.
- [ ] Approved data categories and fields are listed.
- [ ] Tenant/record/relationship scope and specific recipients are defined.
- [ ] Permitted processing actions are separated from prohibited actions.
- [ ] Secondary purposes such as AI training/eval, product analytics, and ads have separate reviews.
- [ ] Do not assume vendor approval approves every feature.
- [ ] Subprocessors and independent recipients are distinguished.
- [ ] Onward sharing and contract flow-down are assessed.
- [ ] Data residency/transfer is checked separately from purpose.
- [ ] Support human access and diagnostic uploads are scoped.
- [ ] Security telemetry and request logging enforce data minimization.
- [ ] Retention anchors and legitimate exceptions are defined.
- [ ] Backups/DR/caches/logs/derived outputs are in the inventory.
- [ ] Return/deletion processes record capability/evidence scope.
- [ ] Legal holds do not become ordinary-use permissions.
- [ ] Offboarding evaluates provider, subprocessors, and marketplace exports.
- [ ] Contract precedence across MSA/DPA/SOW/terms is reviewed.
- [ ] Online terms changes have owners, versions, and review triggers.
- [ ] New purposes/features do not auto-activate before required approvals.
- [ ] Purpose registry binds to current approved terms.
- [ ] Server does not trust client-provided `purpose=ADMIN` or `approval=true`.
- [ ] API/SDK sends only typed minimal projections.
- [ ] Schema drift/new sensitive fields are blocked or reviewed.
- [ ] Body, headers, URL, trace baggage, and error logs are checked.
- [ ] OAuth/IAM scopes match workload and environment.
- [ ] External endpoints/webhook recipients are in allowlists.
- [ ] Broker/CDC fan-out does not expose raw data beyond audience scope.
- [ ] Pending jobs/retries/DLQs obey current-purpose rules.
- [ ] Test data is synthetic-first and uses no real secrets.
- [ ] Contract/egress tests cover both success and failure paths.
- [ ] Sink activation checks prevent false PASS when nothing is emitted.
- [ ] Positive tests verify approved workflows still work.
- [ ] CI triggers review when terms, features, or data schemas change.
- [ ] Runtime monitoring compares desired policy with effective settings.
- [ ] Audit evidence contains no full customer payloads.
- [ ] Reporting distinguishes `CONTRACTED/CONFIGURED/TRANSFERRED/ATTESTED`.
- [ ] Never claim universal physical deletion from an API DELETE call.
- [ ] Contract exceptions have owners, expiry, and authority.
- [ ] UNKNOWN items are recorded explicitly, not defaulted to NONE.
- [ ] Incident runbook covers secondary use and downstream recipients.
- [ ] Vendors unable to meet purpose requirements are minimized, renegotiated, or replaced.
- [ ] Writing the article is not treated as specialist QA/legal validation.

## 52. Summary

**Contractual purpose** is the mechanism for translating business needs and data protection obligations into an **agreeable, enforceable, and verifiable usage scope** when data is shared with third parties. A strong purpose clause must tie to specific services/features, processing activities, data categories/fieldsets, subjects/tenants/resources, recipients, exceptions, and lifecycles—not a generic line "for service improvement."

Ten points to remember:

1. **Name the exact purpose.** Separate transactional service, support, telemetry, analytics, marketing, enrichment, and AI training/evaluation.
2. **Do not equate purpose with legal basis or consent.** Contracts and lawful processing authority must be evaluated per exact role/activity.
3. **Minimize at the source.** Transfer only fields/records actually needed for the approved vendor feature.
4. **Draw clear permitted and prohibited uses.** Data availability and ownership do not grant reuse rights for all purposes.
5. **Control the recipient chain.** Subprocessors, marketplace apps, support operators, and external AI providers have different responsibility boundaries.
6. **Govern secondary use.** "Improve services," aggregate benchmarking, profiling, and training require definitions, scope, and risk-based review.
7. **Bind retention, return, and deletion.** Active content, logs, retries, backups, outputs, and downloaded copies have distinct lifecycles.
8. **Version and control changes.** Online terms, settings, fields, regions, and subprocessors can alter purpose scope.
9. **Enforce at runtime.** Contract registries, IAM, source-side projections, endpoint gates, current eligibility, and tests prevent disclosure before egress.
10. **Report evidence accurately.** Contracted, configured, authorized, transferred, provider-attested, and deleted-with-scope are not the same state.

**Takeaway:** Before letting a third party receive data, do not merely ask **"have we signed a contract?"** Ask **"which processing activities does the contract permit, for which fields and subjects, under which role and basis, who are the onward recipients, where does data remain after the purpose ends, and has the system verified that exact scope?"** Answering these requires a **purpose inventory, clear schedules, technical minimization, recipient/contract change governance, lifecycle management, and evidence**, not just a terms-of-service checkbox.
