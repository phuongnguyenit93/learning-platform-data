# Purpose change review

## 1. What is purpose change review?

**Purpose change review** is a structured evaluation performed before data already collected or used for **purpose A** is proposed for further processing under **purpose B**. The central question is: *Is the new usage appropriate, justified, and permitted; and how must data, recipients, duration, and access permissions be bounded?*

For example, an e-commerce system collects emails to send order confirmations. Another team wants to use that email list for product advertising. Even though both activities use the same `email` field within the same company, **transactional notifications** and **marketing** are distinct purposes. The change decision must be reviewed separately; existing availability or encryption of data does not create reuse rights.

In the data protection and minimization module, purpose bridges:

- **Inventory and classification:** what data exists, where is it, and how sensitive is it?
- **Data map:** which flows are active, who receives data, and is there onward transfer?
- **Minimization:** which fields, records, precision, and retention duration does the new purpose genuinely need?
- **Safeguards:** who may read it, and are masking, aggregation, encryption, privilege separation, or export limits needed?
- **Retention and deletion:** when the new purpose ends, how are copies and derived data handled?

Lesson objectives:

1. Recognize processing purpose changes and distinguish them from technical changes that do not alter purpose.
2. Write descriptions of the **current purpose** and **proposed purpose** concrete enough to verify.
3. Evaluate the relationship between both purposes, subject expectations, data categories, impacts, and safeguards.
4. Determine conditions regarding processing basis, subject disclosures, rights, and choices applicable in each context.
5. Document decisions: approved, approved with conditions, needs clarification, or rejected.
6. Map decisions into APIs, ETL, data contracts, access controls, logs, test environments, and deletion lifecycles.

**Limitation:** this lesson presents control methods and technical examples. Legal conclusions depend on jurisdiction, data types, party relationships, and applicable rules; no single formula or template "passes compliance" to automatically legalize any data use.

## 2. Establishing the purpose baseline before reviewing changes

To know whether purpose changed, first record the **approved purpose** at collection time and subsequent processing steps. Broad statements like "for business" or "improve experience" are insufficient to check usage limits.

A good purpose record includes:

| Component | Question to answer | Example |
|---|---|---|
| **Purpose ID** | How is the purpose identified? | `order_transaction_notice` |
| **Desired outcome** | What is the specific business task? | Send order confirmations and status updates |
| **Data source** | Where, when, and in what context was data collected? | Buyer-provided email during checkout |
| **Category and sensitivity** | Which fields, labels, direct/indirect identifiers? | `email: Restricted`, `order_id: Confidential` |
| **Affected subjects** | Whose data is it? | Buyers / order recipients |
| **Basis / policy** | Under what basis and notice is the activity permitted? | Reference processing record and current policy |
| **Processing scope** | Which services, teams, and actions are approved? | Notification Service sends transaction notices |
| **Recipients** | Who receives the data, and are there onward recipients? | Email provider within contract scope |
| **Locations / flows** | Where is data stored and transmitted? | Database → queue → provider |
| **Lifecycle** | Which fields are kept until when and upon what event? | Per transactional email retention policy |
| **Subject rights** | Are mechanisms available to view, edit, choose, restrict, or delete? | Address update channel and request handling |
| **Evidence** | Who approved, which version, when? | Review record with version and owner |

One dataset often serves **multiple valid purposes**, yet each must be declared separately with boundaries for each flow. Do not turn a purpose list into blanket access for every application.

### 2.1. Writing sufficiently specific purposes

| Vague description | More concrete description |
|---|---|
| "User analytics" | Calculate order count and revenue by month and region on aggregated data |
| "Improve service" | Measure API latency and error rates without collecting request bodies containing personal data |
| "Customer care" | Allow authorized staff to view an order's status to handle inquiries from the order owner |
| "Fraud prevention" | Detect anomalous payment requests using defined transaction fields within a controlled investigation window |
| "Train AI" | Evaluate a support-ticket classification model on data stripped of identifiers via an approved method |

Concrete descriptions enable cross-checking **field necessity**, recipients, impact, and termination criteria.

## 3. Signals that trigger a purpose change review

New products are not the only source of new purposes. A schema change or a data export path can also expand processing scope.

| Situation | What to ask? | Example |
|---|---|---|
| **Adding a business purpose** | Does the new activity aim for a different outcome than the old purpose? | Transactional email → advertising |
| **Reusing data for AI/ML** | Does training/inference fit within disclosed and assessed scope? | Support tickets → chatbot training data |
| **New recipient party** | Does the recipient process on behalf of or set its own purpose? | Sharing order history with a partner |
| **Expanding data/scope** | Are fields, records, history length, users, or sensitive groups added? | Monthly stats → per-customer history |
| **Changing outcomes or decisions** | Is data used to predict, rank, exclude, or affect users? | Revenue report → personal risk scoring |
| **Extending retention** | Why is data kept longer? | Keep logs 2 years to mine behavior |
| **Joining external sources** | Does joining increase identifiability or create new inferences? | Joining purchase habits with external profiles |
| **Forwarding / changing environment** | Does the new sink use data for another purpose? | Export production to vendor sandbox |
| **Changing use of same field** | Does the new use fall outside initial expectations? | Delivery phone number → marketing list |

A purely technical change—such as migrating a database to another server while keeping purpose, fields, accessors, and duration unchanged—**might not be a purpose change**. Still, it must undergo location, vendor, security, and data-flow reviews if new risks arise.

If unsure whether purpose changed, set `needs_review` and gather info; never label every new purpose "improve service" to skip evaluation.

## 4. Assessment workflow from proposal to decision

### Step 1: Register request and lock scope

The proposer documents:

- **New purpose:** actions, outputs, affected groups, and completion criteria.
- **Sources:** datasets/fields, collection origin, relevant notice/policy versions.
- **Operations:** read, store, match, join, export, predict, share, train, delete.
- **Recipients:** services, staff, teams, vendors, and onward recipients.
- **Locations:** processing, storage, backups, logs, caches, analytics, and test data.
- **Scope:** record count/types, granularity, historical depth, and run schedule.
- **Duration:** when purpose starts/ends, proposed retention.
- **Alternatives:** can synthetic data, fake data, or fresh collection with proper notices work?

**Pre-assessment gate:** prohibit launching new production flows while the request remains undecided. A draft contract or ticket does not equal approval.

### Step 2: Reconstruct original purpose context

Read the purpose record, inventory, data map, contracts, and disclosures given to subjects. Determine:

- Under what circumstances was data provided?
- What could data providers reasonably expect regarding further processing?
- Was data collected directly or received from a third party with constraints?
- Are there subject choices or restrictions, such as marketing opt-ins?
- Do current access and retention policies allow the proposed extension or sharing?

Failing to find original purpose descriptions or bases is a **gap to resolve**, not default permission.

### Step 3: Evaluate suitability and applicable conditions

Examine the link between old and new purposes, collection context, data categories, impact on subjects, and planned safeguards. **Do not conclude solely from feature names or same-company processing.**

Next, separate purpose compatibility from **authorization basis to process**. Even a seemingly related activity may require distinct conditions, notices, choices, assessments, or bases under applicable rules. Conversely, regulations may permit specific further processing under strict conditions; reviewers must ground decisions in actual context.

### Step 4: Analyze risks and output sensitivity

Assess both source data and **derived data after joining, filtering, inferring, or scoring**:

- Are there direct/indirect identifiers, financial details, exact location, secrets, or specially protected data?
- Can personal behavior or status be inferred from combined data?
- Is there automated decision-making or processing that significantly impacts individuals?
- Who can view plaintext, bulk-export, download, or join with other data?
- Are there new infrastructure regions, vendors, or processing durations?
- Are there risks from longer retention, stale data, or poor fitness-for-purpose?

When risk is high, an **in-depth impact assessment** may be needed per policy and applicable duties. Do not automate legal conclusions merely from field counts or arbitrary scores.

### Step 5: Justify necessity and minimize

For every field, require a verifiable statement: *"To accomplish X, the system needs field Y at precision Z for duration T."*

If unjustifiable, omit the field from the new purpose. Consider options:

1. **No processing:** the new purpose does not need personal data.
2. **Aggregation:** only counts, averages, totals by suitable buckets are needed.
3. **Granularity reduction:** use age brackets or broad regions instead of exact birthdates/addresses.
4. **Fake or synthetic data:** especially for testing and model development.
5. **Masking or tokenization:** provide only parts recipients are allowed to use; assess linkability.
6. **Fresh purpose-built collection:** when the new purpose needs data outside initial scope.
7. **Record limits:** only active orders, relevant tenants, or truly required timeframes.

Pseudonymization, hashing, or encryption **do not automatically render data anonymous** or validate a new purpose. Evaluate re-identification risk and retention of keys or mapping tables.

### Step 6: Evaluate recipients, flows, and lifecycle

Use the data map to trace **source → transform → destination → onward recipient**. At each hop, record:

- Sensitivity label of output data.
- Recipients, owner, purpose, and access permissions.
- Potential writing to logs, caches, queues, staging, backups, exports.
- Processing regions/locations and related data-transfer duties.
- Deletion triggers, durations, and confirmation duties.
- Impact on subject rights, choices, and requests.

If recipients can use data for independent purposes or forward it, evaluate that activity explicitly; do not dismiss it as "contracted vendor."

### Step 7: Decide, enforce, and monitor

Outcomes may be:

| Outcome | When to use | Required actions |
|---|---|---|
| **Approved** | Bases and controls suffice; scope is defined | Update purpose register, policies, permissions, and data map |
| **Approved with conditions** | Permitted only after dropping fields, limiting recipients, or meeting concrete conditions | Record conditions, owner, evidence, and open flow only once conditions are met |
| **Needs clarification** | Missing basis, recipient details, risk assessment, or retention | Block new flow deployment; gather evidence |
| **Requires separate authorization/process** | New purpose must pass separate notice/consent/basis mechanism depending on case | Complete applicable mechanism before using data |
| **Rejected** | Lacks necessary purpose, exceeds permitted scope, or unmitigated risk | Do not deploy; revoke trial configs/export paths |

An "Approved with conditions" decision takes effect only once **conditions are implemented and verified**. Never mark a live flow "approved" while purpose or scope remains pending review.

## 5. Framework for assessing alignment between old and new purposes

An analytical framework typically checks the factors below. These are **questions for structured reasoning**, not a scoring algorithm or automated legal verdict.

| Factor | Core question | Lower-risk example | Higher-concern example |
|---|---|---|---|
| **Purpose link** | How close is the new purpose to collection? | Measure failed notification rates to keep those notifications working | Use transactional email list for third-party ads |
| **Context and expectations** | Could data providers reasonably expect the new activity? | Check order status when buyer contacts support | Profile detailed buying behavior outside shopping context |
| **Type and sensitivity** | Is data directly/indirectly identifying or sensitive? | Sufficiently large aggregate metrics, inference-checked | Send addresses, phone numbers, detailed histories |
| **Consequences for subjects** | Does it cause harm, surveillance, discrimination, loss of control, or other impacts? | De-personalized system error stats | Personal scoring altering service access |
| **Safeguards** | Are fields trimmed, purposes separated, access limited, encrypted, masked, retained briefly? | Needed data only, time-bounded, no exports | Recipient can download all and reuse freely |
| **Processing conditions/bases** | Does the new purpose satisfy applicable requirements? | Evaluated basis and limits documented | Relying solely on "we collected it before" |
| **Notices and choices** | Must notices be updated or appropriate choices/consents executed? | Corresponding notice workflow completed | Ignoring contact preferences or original commitments |
| **Lifecycle** | Does it introduce longer retention or new copies? | Short-lived intermediate sets with deletion rules | Keep data indefinitely to "use later" |

Document **reasoning for each factor**, citing evidence and counterarguments where needed. A case using fewer columns can still represent a major purpose change if outputs create new impacts. A technical activity close to the old purpose may still lack necessary legal conditions or safeguards.

### 5.1. Three easily confused scenarios

**Scenario A: Monitoring email delivery service errors**

Old purpose: send order confirmation emails. Described new purpose: count send errors to ensure notifications work. Functionally close, yet **there is no reason to log full addresses and email contents** when success rates and error codes suffice. The change may be treated as operational support, still requiring updated log flows and retention.

**Scenario B: Using order emails for marketing**

Old purpose: complete transactions and send order notices. New purpose: promote products. Reuse rights cannot be inferred from "having the email." Check processing basis, marketing opt-in scope, disclosures provided, new recipients, and preference-update workflows. If conditions are missing, **do not run the campaign**.

**Scenario C: Using support ticket data to train an AI assistant**

Old purpose: resolve a specific customer issue. New purpose: build a long-term training dataset potentially serving multiple products. Separately evaluate the new purpose, sensitive details in conversations, model memorization/leakage potential, vendors, retention, and deletion workflows. Prefer **synthetic data or edited, verified documents** over feeding full raw tickets into the pipeline.

## 6. Purpose change review record

Records must be concrete enough for implementers and auditors to tell **what was approved**, beyond seeing `approved: true`.

Educational YAML metadata example:

~~~yaml
review_id: pcr-2026-014
requested_by: analytics-team
owner: order-platform-team
old_purpose:
  id: order_fulfillment
  description: Process and fulfill orders
  evidence_ref: policies/purpose/order-fulfillment
new_purpose:
  id: monthly_revenue_reporting
  description: Monthly revenue reporting by sufficiently broad region
  intended_users: [finance_analysts]
source:
  datasets: [commerce.orders, commerce.customers]
  proposed_fields:
    - order_total
    - placed_at
    - delivery_region
    - customer_id
assessment:
  relationship: related_but_distinct_reporting_use
  expectations: review_completed
  processing_basis_review: pending
  reidentification_risk: needs_group_size_assessment
  recipients: [analytics_warehouse]
  new_locations: [loc-analytics-staging, loc-warehouse]
  retention_policy_ref: policies/analytics-aggregates
minimization:
  output_fields: [month, region, order_count, revenue_total]
  prohibited_output_fields: [name, email, phone, delivery_address]
  intermediate_identifier_use: under_review
safeguards:
  schema_allowlist: required
  access_scope: finance_aggregate_read
  logging: metadata_only
  deletion_propagation: required_if_intermediate_personal_data
decision:
  status: needs_clarification
  blocking_items:
    - processing_basis_review
    - group_size_and_inference_review
  approved_by: null
  effective_at: null
~~~

In this example, `needs_clarification` means **the new flow may not open yet**. `customer_id` might be used temporarily in the pipeline to count unique customers, yet requires proving necessity, access rights, and retention; never skip review merely because an ID is not a name or email.

Real records should include version, next review date, decision authority, go-live gate checks, and links to data contracts or policy enforcement. Do not write real personal data into approval records.

## 7. End-to-end example: from order fulfillment to analytics and marketing

Suppose the source system contains:

~~~text
customers(
  customer_id, full_name, email, phone,
  birth_date, marketing_opt_in
)
orders(
  order_id, customer_id, placed_at, order_total,
  delivery_address, delivery_region, order_status
)
payment_methods(
  customer_id, payment_token
)
~~~

Current purposes cover **order processing**, **transaction alerts**, and **payments**. Two teams propose changes:

- BI wants monthly revenue by region.
- Marketing wants to export email lists of "repeat buyers" to a campaign provider.

### 7.1. Analyzing the BI proposal

The desired output may simply be:

| Output field | Reason | Need raw identifying data in output? |
|---|---|---|
| `month` | Time bucket | No |
| `region` | Broad regional bucket | No |
| `order_count` | Order count | No |
| `revenue_total` | Revenue sum | No |

Do not send `email`, `phone`, `birth_date`, or `payment_token` to the reporting warehouse. If ETL joins user tables to determine region, check whether `orders.delivery_region` already suffices. If joins are needed, limit lifespan and permissions of intermediate sets.

Example reporting query over an **authorized, field-reduced view**:

~~~sql
SELECT
    DATE_TRUNC('month', placed_at) AS revenue_month,
    delivery_region,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue_total
FROM authorized_order_reporting_source
GROUP BY DATE_TRUNC('month', placed_at), delivery_region;
~~~

`authorized_order_reporting_source` is a hypothetical source view governed by purpose, permissions, and scope. Reports must also check **small groups, differencing queries, and joinability with external sources**; aggregation alone does not prove complete anonymity.

**Possible decision:** require completing purpose/basis evaluation, schema limits, intermediate-data protections, and inference-risk testing before enabling the pipeline.

### 7.2. Analyzing the marketing proposal

Marketing expects `email` and repeat-buyer lists. Open questions include:

- What basis/conditions permit using emails and purchase history to send or personalize ads?
- What scope does `marketing_opt_in` represent, when did it take effect, and how is it changed/withdrawn?
- At list generation time, are customers still eligible to be contacted?
- May the campaign provider use emails for its own purposes or forward them?
- Must detailed transaction history be transmitted, or only an approved segment flag?
- Can selection and sending occur at the source system to reduce sharing?
- How are exports, campaign logs, and vendor copies handled upon completion?

Without evidence of appropriate usage scope, status must be **pending review or rejected**. Never treat `marketing_opt_in = true` as automatic basis for all campaigns or partners; attribute semantics and processing authority must be verified against disclosures and applicable rules.

### 7.3. Decision comparison

| Criterion | BI revenue reporting | Marketing campaign |
|---|---|---|
| New purpose | Operational/financial statistics | Contact or influence purchasing behavior |
| Minimum data | Month, region, order count, total revenue | Eligible contact info, segment if permitted |
| Direct identifiers in output | Unneeded | May be needed to contact |
| Recipients | Warehouse and BI users | Campaign systems, vendors, onward recipients |
| Primary risks | Re-identification from small groups/intermediate data | Out-of-expectation use, out-of-scope sharing |
| Protection conditions | Projection, aggregation, query/retention limits | Verify permitted scope, contact preferences, minimization, deletion at sink |
| Initial conclusion | Complete assessment and controls needed | Block flow until sufficient conditions are established |

There is no universal "BI yes, marketing no" answer for every organization. The difference lies in **the mandatory questions, measures, and evidence to examine**.

## 8. Designing data flows to prevent off-purpose use

An architecture should separate **collected data**, **purpose-based permissions**, and **exported data**.

~~~mermaid
flowchart LR
    A["Data source<br/>with classification"] --> B["Purpose registry<br/>currently permitted purposes"]
    B --> C["Policy gate<br/>identity + purpose + scope"]
    C --> D["Projection / masking<br/>approved fields only"]
    D --> E["Approved recipients"]
    E --> F["Retention / deletion<br/>per flow"]
    G["Purpose change request"] --> H{"Review + decision"}
    H -->|"Eligible"| B
    H -->|"Insufficient / denied"| I["Keep new flow blocked"]
    E --> J["Audit metadata<br/>no plaintext"]
~~~

**Review does not replace enforcement.** Even when a new purpose is approved, systems must constrain data across access paths: APIs, views, data pipelines, background jobs, exports, and direct users.

### 8.1. Pseudocode for purpose control at access points

~~~text
function exportDataForPurpose(actor, purposeId, datasetId, requestedScope):
    decision = purposeRegistry.getCurrentDecision(purposeId, datasetId)

    require(decision.status == "approved")
    require(decision.conditionsSatisfied == true)
    requireAuthorized(actor, purposeId, datasetId, requestedScope)

    allowedFields = decision.allowedFields
    allowedRecords = resolveRecordScope(actor, decision, requestedScope)

    data = queryOnlyAllowedProjection(
        datasetId,
        allowedFields,
        allowedRecords
    )

    output = applyApprovedTransformations(data, decision)
    auditMetadataOnly(actor, purposeId, datasetId, allowedFields, requestedScope)

    sendOnlyToApprovedRecipient(output, decision.recipientId)
~~~

This is **behavioral pseudocode**, not a policy engine product. In real deployments, identity, record scope, tenancy, and export permissions must be checked against trusted sources. Never accept a client-supplied `purposeId` as proof of permission; cross-check against service identity, task, and active decisions.

### 8.2. Purpose-scoped data contracts

A data contract for a revenue warehouse might state:

~~~yaml
contract_id: orders-monthly-revenue-v2
purpose_id: monthly_revenue_reporting
producer: orders-platform
recipient: analytics-platform
fields:
  - revenue_month
  - region
  - order_count
  - revenue_total
prohibited_fields:
  - customer_id
  - email
  - phone
  - birth_date
  - delivery_address
  - payment_token
controls:
  aggregation_review: required
  schema_allowlist: required
  cross_tenant_access: denied
  bulk_export: approved_reports_only
  audit: metadata_only
retention_policy_ref: policies/monthly-revenue-report
change_control:
  require_purpose_review_on:
    - new_field
    - new_recipient
    - new_use_case
    - extended_retention
~~~

A contract is only a data agreement; **real schema, policy, and permission checks** are needed so source changes or `SELECT *` in BI tools do not leak extra columns.

### 8.3. Enforcing purpose separation

Complementary options:

- **Dedicated views or schemas** per purpose, instead of exposing full tables to multiple services.
- **RBAC/ABAC** combining identity, purpose, task, tenant, time, and sensitivity.
- **Outbound field allowlists** per data contract/recipient.
- **Purpose tags** in data catalogs and lineage; check when pipelines change inputs/outputs.
- **Audit metadata** recording actor, purpose, resource, action, and decision; avoid logging plaintext.
- **Revocation workflows** for permissions, jobs, access tokens, and copies when a purpose expires.

Do not substitute "encrypted" or "internal services only" for purpose-based controls. A service holding decryption keys can still misuse plaintext out of purpose.

## 9. Retention and deletion when purposes change

A purpose change easily causes **purpose creep**: data continues sitting around "just in case" even after the prior purpose ended. Reviews must plan lifecycles concretely per data category and location.

Example with the same email data:

| Flow / purpose | Data needed | Reference end event | Deletion questions |
|---|---|---|---|
| Order processing | Necessary transactional contact info | Completion of purpose and related obligations | Does a retention basis remain for support/disputes? |
| Transactional alerts | Email, event ID to send | Task completion and related retention duties | Do queues, retries, logs/providers still hold copies? |
| Approved campaign | Contact and selective attributes per scope | Campaign end, preference change, or policy expiration | Do export lists/vendors handle requests? |
| Revenue report | Monthly/regional metrics | Per reporting/financial policy | Do intermediate tables retain identifiers or join keys? |

Rules must distinguish **continuing old purpose**, **permitted new purpose**, and **expired purpose**. If the old purpose ends while another valid purpose keeps part of the data, retain **only the needed portion** under that policy—do not keep every copy by default.

Suggested process:

1. Identify all affected records, fields, derived data, and copies.
2. Link each location/copy to currently valid purposes.
3. For expired purposes, delete, suppress, disable access, or transition status per policy and obligations.
4. Check warehouses, search indexes, caches, queues, logs, exports, test data, and partners.
5. For backups lacking immediate per-record deletion, apply lifecycle rules and **re-apply deletion upon restore**.
6. Store completion evidence, approved exceptions, owners, and review checkpoints.

**Full deletion cannot be proven solely by deleting from a source table or destroying a shared key.** Inspect plaintext, backup keys, derived datasets, and recipient copies.

## 10. Easily overlooked purpose-leak paths

### 10.1. Logs and monitoring

Product wants to study user behavior from error logs. If logs hold emails, addresses, or request bodies captured for troubleshooting, pivoting to behavioral analytics can be a **different purpose**. Check whether non-identifying metadata suffices, trim logs at the source, and re-assess retention before use.

### 10.2. Data warehouses and data lakes

ETL often dumps raw tables to "make future analysis easy." That signals scope unbound to a concrete purpose. When opening a new report, re-verify required fields, records, BI rights, data history, and source-join risks; never assume all analytics use cases are approved just because data sits in the warehouse.

### 10.3. Test and staging copies

Copying production to staging for feature development can introduce **new recipients, environments, and purposes**. Prefer synthetic/fake data. Where real data is needed in approved cases, record scope, authorized users, sensitivity reductions, retention, and deletion.

### 10.4. Vendors and onward recipients

A partner initially handling transactional alerts may later want data to measure ad effectiveness or train proprietary models. That change must be evaluated at the **recipient**, even if the source company changed zero lines of code. Check onward-use rights, contracts, subcontractors, processing locations, termination, and deletion mechanisms.

### 10.5. AI/ML and derived data

Models trained on data can produce artifacts, embeddings, indexes, training sets, and inference logs. **Deleting a source row does not guarantee all influence of that data disappears from artifacts.** Purpose change plans must document technology, data types used, access rights, copies, control/deletion methods, and technical limits to assess.

## 11. Evidence and roles in the approval workflow

| Role | Typical responsibilities |
|---|---|
| **Requester** | Describe purpose, data rationale, fields/records, outcomes, and alternatives |
| **Data owner** | Confirm active purpose, data quality, usage scope, and data ownership |
| **Product / business owner** | Confirm real need, business impact, and how users are informed |
| **Security / engineering** | Assess authorization, encryption, masking, logging, exports, data flows, and enforceability |
| **Privacy / legal / compliance** | Assess applicable conditions/bases, subject disclosures, duties, contracts, and risks |
| **Data platform / vendor owner** | Confirm locations, ETL, vendors, retention, and sink deletion/revocation mechanisms |
| **Authorized approver** | Record decision, conditions, effective dates, accountability, and review schedule |

One person may hold multiple roles in smaller organizations, yet **accountability must be clear**, especially when sensitive data expands in scope or goes to external processors.

Minimum documentation for decision traceability:

- Before/after proposal and active purpose with source evidence.
- Field set, record scope, labels, and transformation outputs.
- Matrix of assessed factors, uncertainties, and conclusions.
- Applicable basis/policy and confirmation of disclosures/choice mechanisms where needed.
- Updated data map: sources, sinks, recipients, and onward transfers.
- Retention, deletion, technical controls, and test results.
- Decision, owner, effective date, pre-go-live conditions, version, and next review date.

## 12. Testing purpose change review in deployment workflows

Do not rely on approval docs without mechanisms catching drift during deployment.

| Test case | Expected result |
|---|---|
| New-purpose request stays `needs_clarification` | Access rights and exports remain disabled |
| BI pipeline source adds `email` column | Allowlist blocks auto-forwarding new column to sink |
| Account lacking financial-report role requests export | Denied and audit metadata recorded |
| User from another tenant accesses detailed report | Restricted by tenant and permissions |
| Vendor changes processing sink or forwards data | Triggers re-assessment of purpose/recipients/risk |
| Aggregated metric contains very small group | Reviewed or output suppressed per policy |
| Exception log emits phone number or address | Leak detected and stripped at logging source |
| New purpose reaches expiration | Permissions/jobs revoked, copies handled, outcome logged |
| Deleted data restored from backup | Re-triggers deletion rules prior to reuse |
| Contact preference changes | Excluded from ineligible contact flows |
| Reviewer conditions incomplete pre-deployment | Deployment/release gate keeps unapproved state |

Enforcement may combine policy engines, review gates, configuration checks, contract tests, or layered controls. Automation catches defined violations, yet **does not replace contextual and basis assessment**.

## 13. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Data already exists so we can reuse it" | Purpose expansion goes unassessed | Submit request and evaluate new scope before processing |
| Writing "improve service" as an overbroad purpose | Impossible to test necessity | State concrete outcomes, fields, recipients, and durations |
| Equating compatibility with lawfulness | Skips distinct conditions for new activity | Evaluate both purpose context and applicable bases/conditions |
| Checking only input data | Misses inferences from joins, profiles, or models | Re-classify outputs and derived data |
| Hashing/encrypting and assuming anonymity | Data remains traceable or joinable | Assess re-identification risk and key access |
| Decision marked "approved" without field limits | Pipelines may run `SELECT *` | Projections/allowlists and data contracts |
| Ignoring logs/queues/backups and test data | Copies persist outside the new purpose | Map data to every sink; assign distinct retention |
| Ignoring onward recipients | Partners use data out of scope | Review agreements, subcontractors, and onward transfers |
| Failing to update notices or choices when needed | Subjects lack awareness or control over new activity | Run appropriate disclosure/rights workflow per case |
| Merging purposes post-approval | Access rights sprawl; hard to shut down one purpose | Separate purpose IDs, permission scopes, and retention |
| Deleting primary and closing ticket | Warehouse, caches, exports, and partners retain data | Propagate deletion, verify, and control restores |
| Failing to re-evaluate when schema or use case changes | Old purpose expands silently | Review triggers and schema drift detection |

## 14. Practical exercise: evaluating three further-processing proposals

A platform stores:

~~~text
customer_profiles(
  customer_id, email, phone, birth_date, marketing_opt_in
)
orders(
  order_id, customer_id, amount, status,
  delivery_region, delivery_address, placed_at
)
support_tickets(
  ticket_id, customer_id, message_body, created_at
)
~~~

Current declared purposes: order processing and delivery; transactional notifications; resolving support tickets. Product submits three proposals:

1. **Reporting:** sum monthly revenue by region for inventory planning.
2. **Marketing:** export emails and purchase history to a partner building personalized campaigns.
3. **Support AI:** use verbatim `support_tickets.message_body` and email to train an auto-reply assistant.

### Requirements

- For each proposal, write a specific purpose and highlight differences from current purposes.
- List required fields and fields that can be omitted, coarsened, or replaced by fake/synthetic data.
- Identify sensitive data types and risks after JOINs, segmentation, or modeling.
- Identify recipients, processing regions to verify, derived data, backups/logs, and proposed retention.
- Analyze old/new purpose alignment, expectations, impacts, conditions/bases, and subject choices.
- Issue one decision: `approved`, `approved_with_conditions`, `needs_clarification`, or `rejected`. Each decision must include **reasoning and evidence to gather**.
- Propose at least three verifiable controls in code/pipelines and deletion mechanisms upon purpose completion.

### Assessment guide

**Proposal 1 – revenue reporting:** output can be limited to month, region, order count, and revenue. Email, phone, birthdate, detailed address, and ticket text are unneeded. If the pipeline uses `customer_id` temporarily to aggregate, assess intermediate exposure and delete post-processing; check small-group risks. A suitable decision may be **needs clarification or approved with conditions**, depending on basis, purpose, and risk assessments.

**Proposal 2 – marketing:** a distinct use case from transactions; clarify contact-preference scope, processing basis, segmentation fields, recipients/subcontractors, and onward-use rights. Do not send full purchase history by default. Without sufficient processing conditions, **block export**. Never infer `marketing_opt_in` covers every activity from the column name alone.

**Proposal 3 – support AI:** ticket text can hold sensitive info absent from the schema. Model training spawns training sets, embeddings, checkpoints/artifacts, and new vendors; deletion/recovery must be assessed upfront. Trial **synthetic scenarios, redacted text, and synthetic data** before touching real data. Require separate review of purpose, necessity, security, and subject rights.

Submissions succeed when learners identify: *old/new purpose, permitted boundaries, data categories/fields, risks, recipients, conditional decision, enforcement measures, and termination lifecycle*. Answering only "the new purpose benefits the business" is insufficient.

## 15. Pre-approval checklist for a new purpose

- [ ] Original purpose has clear records and source evidence.
- [ ] New purpose is concretely described with defined outputs and end date/conditions.
- [ ] Degree of relationship between purposes, context, and initial expectations was evaluated.
- [ ] Processing basis/conditions, disclosures, and applicable choices were assessed.
- [ ] Lists of fields, records, data types, and labels exist for both source and outputs.
- [ ] Necessity of every field was justified; data-reduction options were examined.
- [ ] Joinability, inference, small groups, and derived data risks were evaluated.
- [ ] Data map covers recipients, subcontractors, processing regions, logs, staging, backups, and exports.
- [ ] Permissions by action, purpose, role, tenant, and record are enforced.
- [ ] Data contracts, schema allowlists, and export policies are updated.
- [ ] Retention, deletion, and revocation mechanisms exist upon purpose completion.
- [ ] Pre-launch conditions are tracked and verified.
- [ ] Reviewer, owner, decision, version, effective date, and review schedule exist.
- [ ] Changes to schemas, recipients, purposes, retention, or processing methods trigger re-evaluation.

**Point to remember:** Purpose change review ensures collected data **does not automatically become a free-for-all source for any new purpose**. Sound workflows start from a clear purpose, cross-check context/bases, prove necessity, constrain recipients and technical controls, and maintain retention and deletion down to the very last copy.
