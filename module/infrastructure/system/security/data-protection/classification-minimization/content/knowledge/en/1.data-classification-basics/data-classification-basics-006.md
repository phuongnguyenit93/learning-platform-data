# Risk-Based Classification

## 1. Objective and Context

In data protection, **risk-based classification** is the process of determining the potential consequences when data is accessed, disclosed, modified, misused, or loses availability; from there, commensurate protection levels and handling priorities are assigned. This approach avoids two extremes: protecting all data with the same expensive control set, or treating sensitive data the same as publicly releasable data.

This topic belongs to the **Data Classification Basics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. Within the module scope, classification is the starting point for deciding **minimal collection**, **sensitivity labeling**, **access rights**, **masking**, **sharing scope**, **retention periods**, **deletion**, and how to protect **logs, backups, and test data** throughout the entire lifecycle.

After this lesson, learners can:

- Distinguish **data classification level** from the **risk level of a specific data-handling scenario**.
- Identify impacts on individuals, business operations, and systems when data is compromised.
- Propose a consistent classification scale and apply override rules for exceptionally sensitive data.
- Evaluate inherent risk, residual risk, and select appropriate controls.
- Maintain classification labels as data moves through APIs, logs, copies, reports, test environments, and deletion workflows.

## 2. How Does Data Classification Differ from Risk Scoring?

These related concepts answer different questions:

| Concept | Question to Answer | Typical Output |
| --- | --- | --- |
| **Data classification** | If this data is exposed, altered, misused, or unavailable, how severe are the consequences? | Label: Public, Internal, Confidential, Restricted |
| **Risk assessment** | Within a specific system, workflow, or sharing flow, how likely is an incident and what is its impact? | Risk score/level for remediation prioritization, owner, and mitigating controls |
| **Controls** | How should we prevent, detect, and respond? | Access control, encryption, masking, collection limits, monitoring, deletion |

For example: an access token may allow session hijacking. The token itself requires a very high protection label even while currently sitting inside a tightly controlled service. When a configuration change causes tokens to appear in logs, **processing risk** rises sharply; the **inherent sensitivity of the token** does not newly change because of that.

A practical working model:

- **Classification labels** rely primarily on **credible impact if data is compromised**, usage purpose, identity-linkage potential, record volume, and protection obligations.
- **Scenario risk levels** depend on both **impact** and **likelihood**, accounting for storage context, recipients, exposure points, threats, and safeguards.
- **Labels do not automatically drop** merely because data is encrypted, access-controlled, or placed on an internal network. Controls reduce residual risk, but do not turn underlying data into public data.

In practice, data can cause harm across multiple dimensions:

| Impact Dimension | Assessment Question | Example |
| --- | --- | --- |
| **Confidentiality** | Who is affected if unauthorized parties learn the content? | Exposure of customer profiles, trade secrets |
| **Integrity** | What happens if values are modified without authorization? | Altering payout account numbers, wrong transaction limits |
| **Availability** | Which workflow stalls if data is deleted or inaccessible? | Loss of active shipping dispatch data |
| **Privacy and individual rights** | Could it cause tracking, fraud, discrimination, reputational harm, or loss of control over personal info? | Exposure of location, transaction history, health info |
| **Compliance and contracts** | Are there protection, purpose-limitation, or sharing obligations under policy/contracts/applicable law? | Providing data to a third party beyond approved scope |

**Key takeaway:** a seemingly ordinary field can still become sensitive when joined with other fields. For example, area codes combined with timestamps, access behavior, and device identifiers can create an individual trace; removing names alone does not guarantee an anonymized dataset.

## 3. Designing an Impact-Based Classification Scale

Organizations may use different tier counts and naming schemes. The table below is an **illustrative four-tier model**, not a default legal standard:

| Level | Label | Identification Criteria | Conditional Examples |
| --- | --- | --- | --- |
| **L0** | **Public** | Approved for publication by owner; disclosing that exact content causes no significant harm | Published product overview pages, public price lists |
| **L1** | **Internal** | Used within the organization; exposure has limited consequences but is not approved for public release | Routine operational procedures, low-sensitivity internal meeting schedules |
| **L2** | **Confidential** | Contains personal, commercial, or operational information where an incident could cause significant consequences | Customer lists with contact info, orders and shipping addresses, unpublished contracts |
| **L3** | **Restricted** | Incidents could cause very severe consequences or require special protective measures | Secret keys, passwords, active tokens, exceptionally sensitive identity data, large-scale sensitive datasets |

To help two reviewers reach similar conclusions, define an **impact scale** before assigning labels:

| Impact Level | Typical Signs | Classification Guidance |
| --- | --- | --- |
| **1 – Negligible** | Little or no measurable harm | L0 if approved for publication; otherwise at least L1 |
| **2 – Minor** | Internal inconvenience, simple remediation, no significant harm to individuals | L1 |
| **3 – Significant** | Could cause fraud, harassment, financial/contractual harm, or moderate impact to many people | L2 |
| **4 – Severe** | Major loss, substantial impact on individual rights, or disruption of critical business operations | L2, or L3 under special rules |
| **5 – Critical** | Risk of widespread account/system takeover, severe harm to individuals, critical system incident | L3 |

When multiple impact dimensions apply, **take the most severe substantiated dimension** to choose the initial level; never average them in a way that masks a severe consequence. For combined data, assess the entire dataset, **re-identification potential**, and consequences if recipients possess additional external sources.

**Override rules** should be stated clearly in policy:

1. **Authentication secrets and usable keys**: assign L3, even for a single string or single record.
2. **Exceptionally sensitive personal data or data capable of causing severe harm**: consider L3 based on context and applicable obligations.
3. **Large datasets, joined data, re-identifiable data**: may elevate the level above individual fields standing alone.
4. **Requirements from contracts, regulations, internal policies, or data owners**: apply the corresponding protection floor and record the basis.
5. **Mixed data**: until safely separable, protect the entire dataset at the highest level of its sensitive components.

Never assign L0 just because a table was placed on a website or a file is downloadable via URL. **Public** is the result of an approved decision, not the consequence of misconfigured access controls.

## 4. Assessing Risk in Specific Handling Scenarios

Once a classification level exists, assess each **incident scenario** to prioritize controls. A straightforward scoring formula for training is:

**Illustrative Risk = Likelihood (L) × Impact (I)**

Where:

- **L from 1 to 5**: 1 = rare/unlikely; 2 = low likelihood; 3 = possible; 4 = likely; 5 = very likely in the current context.
- **I from 1 to 5**: use the impact scale from Section 3, considering the credible consequence of that scenario.

| L × I Score | Reference Priority | Response Direction |
| --- | --- | --- |
| **1–4** | Low | Apply baseline controls, periodic monitoring |
| **5–9** | Medium | Assign owner, deadline, track control implementation |
| **10–16** | High | Reduce exposure and prioritize controls; seek residual-risk sign-off per policy |
| **17–25** | Critical | Urgent remediation, restrict or pause the risky processing flow |

This is only an **illustrative convention**: L and I are qualitative; multiplying them does not yield exact probabilities or monetary losses. Thresholds, risk-acceptance authorities, and remediation SLAs must be established by the organization. A scenario involving authentication secrets may require immediate action even if its score does not land in the highest cell.

### 4.1. Distinguishing Inherent Risk and Residual Risk

- **Inherent risk**: estimate before accounting for controls currently protecting the scenario.
- **Residual risk**: estimate after confirming actual controls operate and have evidence.

Example with L2 shipping-address data:

| Scenario | Before Controls | Controls | After Controls (Illustrative) |
| --- | --- | --- | --- |
| Any employee downloads the entire address list | L = 4, I = 4 → **16 (High)** | Role-based permissions, row limits, query inspection, access logs, and export alerts | L = 2, I = 4 → **8 (Medium)** |
| Login token accidentally written to centralized logs | L = 3, I = 5 → **15 (High)** | Block at source, strip tokens from logs, test filtering rules, revoke exposed tokens | L = 1, I = 5 → **5 (Medium)** |

The numbers above assume controls have been **verified**. If controls are only planned, do not record residual risk as though safeguards are already active. When risk decreases, the data's L2 or L3 label **remains unchanged**.

### 4.2. Factors That Change Likelihood

- Number of users and systems with read, edit, export, or sharing permissions.
- Exposure across the Internet, APIs, shared links, service accounts, and partner integrations.
- Availability of attacks, misconfigurations, insider threats, and operator errors.
- Whether data resides in logs, reports, unmanaged copies, personal devices, or test environments.
- **Actual** effectiveness of access controls, encryption, key management, alerting, and response procedures.

Do not equate **high access frequency** with **high danger**: frequency is only one factor affecting exposure; impact still depends on content and processing purpose.

## 5. Classification Workflow from Inventory to Protection Decisions

A practical six-step workflow repeats whenever systems or usage purposes change:

~~~mermaid
flowchart TD
    A[Inventory assets and data flows] --> B[Identify purpose, owner, and recipients]
    B --> C[Assess impact and re-identification potential]
    C --> D[Assign classification label and apply floors]
    D --> E[Assess risk scenarios and select controls]
    E --> F[Register, enforce, monitor, and review]
    F -->|Change in data or usage| A
~~~

**Step 1 – Inventory:** find everywhere data exists: databases, object storage, queue messages, export files, event records, analytics systems, application logs, backups, read replicas, and employee devices. An uninventoried asset is difficult to protect or delete completely.

**Step 2 – Put data in context:** document the specific purpose, corresponding processing basis, accountable owner, authorized user groups, eligible partners, and sharing conditions. Check whether each field is genuinely necessary for that purpose.

**Step 3 – Assess impact:** evaluate confidentiality, integrity, availability, privacy, contractual/legal impact, volume, and joinability. Build scenarios such as over-privileged access, bulk exports, tampering, or copying to inappropriate environments.

**Step 4 – Assign labels:** apply the organization's impact scale and overrides. Labels may sit at **field**, **column**, **file**, **table**, **dataset**, **API response**, or **data product** level depending on architecture. For mixed data groups, choose the highest protection level until verifiable separation exists.

**Step 5 – Select controls:** calculate risk per scenario, prioritizing **eliminating unnecessary data**, shortening retention, and limiting copies before adding complex control layers. Enforce access policies, masking, encryption, sharing verification, and deletion.

**Step 6 – Record and review:** preserve evidence of label approver, timestamp, rationale, controls, and review cycle. Trigger re-evaluation when adding fields, exposing APIs, changing recipients, scaling volume, migrating to cloud, adding logs, or changing usage purposes.

## 6. End-to-End Example: Order-Processing Platform

Suppose an e-commerce system needs to accept orders, deliver goods, support customers, and analyze delivery efficiency. During inventory, the team identifies these datasets:

| Asset | Actual Purpose | Key Assessment | Proposed Label |
| --- | --- | --- | --- |
| Approved published product description pages | Present products to customers | Publication decision exists; low disclosure impact | **L0** |
| Internal packing guidelines | Warehouse instructions | Exposure causes limited impact | **L1** |
| Order ID + full name + phone number + delivery address | Delivery, order support | Identifies individuals; risk of abuse or harassment | **L2** |
| Behavior table tied to customer_id, location, and granular timestamps | Behavioral analysis, if valid purpose exists | Easy to link and infer personal behavior; may cause significant harm | **L2 or L3**, depending on scale, content, and policy |
| Shipping partner API key | Authenticate requests to external service | Exposure enables impersonation or unauthorized access | **L3** |
| Monthly total-orders report with small groups removed and reviewed | Aggregate analytics | Lower re-identification risk, yet not automatically approved for public release | **L1**, or L0 after publication approval |

### 6.1. Collect Strictly for Purpose

Shipping operations need the **delivery address at order fulfillment time**, whereas monthly revenue reports generally do not need full names, phone numbers, or street addresses. A better approach is creating an analytics dataset containing only month, appropriately aggregated region, shipping type, and order count.

If the analytics team asks to export the entire orders table to compute provincial totals, the approver should ask: *Can an aggregate query run at the source and supply only the needed result?* Sharing less data reduces both incident impact and misuse risk.

### 6.2. When One Data Element Crosses Multiple Surfaces

For the **delivery address** field labeled L2:

1. **Database:** store with function-based access policy; only fulfillment operations need the full address.
2. **API:** return strictly the fields the caller needs. Customer care staff may see a shortened address until delivery handling is required.
3. **Logs:** record correlation IDs, processing statuses, and error codes; never log full requests/responses containing addresses or tokens.
4. **Analytics:** use sufficiently large geographic zones/regions, strip direct identifiers, and check linkage risk.
5. **Backups:** apply protection rules equivalent to source data, restrict restore accounts, and enforce retention limits.
6. **Testing:** use synthetic or mock data; if an approved extract is used, de-identify it and verify residual risk.
7. **End of purpose:** delete or obscure per approved schedule, including caches and copies within control scope; backups need expiration workflows and restore safeguards preventing deleted data from resurfacing.

If logs record an API key, that log line must be handled as **L3** data; stop logging immediately, determine exposure scope, revoke/rotate the key, and remediate records per incident procedure. Masking the key only in the log viewer UI does not resolve stored copies.

### 6.3. Describing Classification Metadata

Below is an **illustrative metadata** template for a data catalog or governance system. Values are examples, not a mandatory schema:

~~~yaml
asset_id: order.delivery_contact
owner: order-operations
fields:
  - order_id
  - recipient_name
  - phone_number
  - delivery_address
classification: L2_CONFIDENTIAL
classification_reason: "Identifies individuals and specifies delivery address"
purpose: "Fulfill and support order deliveries"
authorized_recipients:
  - order-fulfillment
  - approved-delivery-partner
access_policy: "need-to-know; role-scoped; audited"
log_policy: "Do not log raw contact data or credentials"
test_data_policy: "Synthetic by default"
retention_rule: "Per approved retention schedule for orders"
deletion_rule: "Delete or de-identify when purpose and retention obligations end"
review_trigger:
  - new_receiver
  - new_purpose
  - new_field
  - bulk_export
review_owner: data-steward
~~~

The **purpose** field must be concrete enough to verify collection and sharing. The **retention_rule** field must point to an actual schedule approved by the organization; never pick an arbitrary day count while record-keeping obligations remain.

## 7. Mapping Classification to Controls

The guidance table below is a starting point for policy design. Specific controls must derive from risk assessments, infrastructure, and applicable obligations:

| Activity | L0 – Public | L1 – Internal | L2 – Confidential | L3 – Restricted |
| --- | --- | --- | --- | --- |
| **Access** | Per publication decision | Internal accounts and authorized groups | Role-based need-to-know, log sensitive access | Least privilege, separation of duties, approval, and tight monitoring |
| **Sharing** | Approved version may be published | Share within business scope | Verify purpose, recipient, contract/transfer channel | Specifically approved channels and recipients only; restrict exports |
| **Storage and transit** | Protect integrity, prevent unauthorized edits | Baseline security controls | Appropriate encryption, key management, and access limits | Strict encryption and key management; isolate or harden processing environments |
| **Display** | Approved content | Show only to valid groups | Partial masking based on role and purpose | Hidden by default; decrypt/display minimally only when authorized |
| **Logging and monitoring** | Track changes | Avoid logging unnecessary data | Redact/suppress sensitive fields, alert on bulk downloads | Never log secrets; monitor access and key usage |
| **Copies, backups, test** | Version control and integrity | Access control | Equivalent label protection as source; mock data for tests | Limit copying; never use real secrets in tests |
| **Retention and deletion** | Per purpose and content schedule | Per internal schedule | Per purpose/retention limit and traceable deletion | Keep minimum necessary; control keys, copies, logs, and restores |

Several boundaries must be distinguished:

- **Masking** usually hides part of a value on display. It does not automatically make the source record in the database safe.
- **Tokenization** replaces sensitive values with tokens and manages mappings in a separately protected store; risk depends on reversibility and mapping-store access rights.
- **Pseudonymization** replaces identifiers with substitute codes yet remains re-linkable via keys or lookup tables; data may still constitute personal data.
- **Anonymization** requires assessing re-identification feasibility in real context. Simply deleting a name column or hashing email is insufficient to claim anonymization.
- **Encryption** reduces exposure upon storage-media loss or transit interception, yet authorized users or compromised apps can still read data after decryption.

## 8. Bringing Classification Labels into Technical Implementation

Policy only takes effect when translated into decisions at processing points. An access-check pseudocode example:

~~~python
def can_read(user, asset, purpose, context):
    if purpose not in asset.allowed_purposes:
        return False
    if user.role not in asset.allowed_roles:
        return False
    if asset.classification == "L3_RESTRICTED":
        return (
            user.has_explicit_approval(asset.id)
            and context.is_managed_device
            and context.strong_authentication
        )
    return True

def delivery_response(order, user):
    if can_read(user, order.delivery_contact_asset, "fulfill_delivery", user.context):
        return order.delivery_contact
    return {"order_id": order.id, "delivery_status": order.status}
~~~

This snippet illustrates only the principle: verify **purpose + role + context + label level** before outputting data. Real systems must check across every access path, not a single API; read permissions must be verified server-side with default-deny policies and appropriate administrative audit logging.

A data-flow diagram helps spot where labels might be forgotten:

~~~mermaid
flowchart LR
    S[Order L2] --> API[Fulfillment API: filter fields]
    S --> DB[Database: restrict permissions]
    S --> LOG[Logs: strip sensitive content]
    S --> ANA[Analytics: aggregate and check re-identification]
    DB --> BK[Backup: L2 protection and expiration schedule]
    DB --> TEST[Test: prefer mock data]
    API --> PARTNER[Authorized partner: purpose-bound]
~~~

Practical rule: **never assume a lower label when data is copied or transformed**. A CSV dump, screenshot, query result, BI report, or AI system response still needs label evaluation according to the data it reveals. Output data may be downgraded only after **proving** solely lower-sensitivity information remains and obtaining authorized approval.

## 9. Lifecycle, Accountability, and Re-Evaluation

### 9.1. Embedding Classification Across the Lifecycle

| Stage | Essential Control Question |
| --- | --- |
| **Collection** | Which fields serve the defined purpose? Can we skip collecting them or collect at lower granularity? |
| **Ingestion and storage** | Has the label been recorded? Who is the owner? Are commensurate permissions, encryption, and auditing in place? |
| **Use and sharing** | Does the recipient have the right role, purpose, field scope, and usage duration? Is there combination risk for re-identification? |
| **Copying and transformation** | Do exports, logs, caches, backups, analytics pipelines, and test data carry over or re-evaluate labels? |
| **Retention** | Which purpose or retention obligation still requires the data, for how long, and in which locations? |
| **Deletion / de-identification** | Is there a plan for databases, copies, search indexes, caches, logs, partners, and backups per policy? Is there completion evidence? |

Not every system can immediately delete individual records from immutable backups. In that case, a clear backup lifecycle policy with expiration windows, restricted access, controls preventing reuse of deleted data after restore, and exception handling per applicable requirements is needed.

### 9.2. Who Is Accountable?

- **Data owner**: ultimately accountable for classification level, purpose, and sharing approvals within assigned scope.
- **Data steward / data governance**: maintains metadata, guides consistent criteria, verifies labels, and tracks changes.
- **Information security and privacy teams**: support impact assessments, threat analysis, control requirements, and escalation overrides.
- **Engineering / operations teams**: implement access controls, log protection, backups, test environments, and data deletion; retain operational evidence.
- **Data consumers**: use data strictly for approved purposes without creating unauthorized copies or out-of-scope shares.

In ambiguous cases, data creators should propose a conservative label and escalate to the data owner per policy. Every exception requires an approver, rationale, scope, expiration date, and compensating controls.

### 9.3. Mandatory Review Triggers

Review immediately when new fields appear (especially identifiers and locations), new data sources are joined, partners/recipients change, external APIs open, volume scales significantly, purposes adjust, analytics copies are created, logs are found holding raw data, incidents occur, or applicable obligations change. Beyond event triggers, organizations should set periodic review cycles based on label tier and asset volatility.

Enforcement can be tracked with metrics such as percentage of labeled assets, percentage of assets with owners, number of collected-but-unused fields, count of L2/L3 copies lacking defined retention, DLP violation counts, and deletion-request turnaround time. Metrics help surface gaps; metrics alone do not replace substantive evaluation.

## 10. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| "Data is on the internal network, so it is only L1" | Storage location does not dictate disclosure impact | Label by consequences; network isolation is a risk-reducing control |
| "Only one record, so it is not sensitive" | One secret or sensitive address can still cause severe harm | Apply overrides and evaluate individual impact |
| "Hashed email equals anonymous" | Emails can be guessed/matched and re-linked | Distinguish hashing, pseudonymization, anonymization; test re-identification |
| "Aggregated data is always public" | Small groups or overly granular filters can reveal individuals | Check group sizes, joinability, and publication decisions |
| "Encrypted, so lower the label" | Data remains sensitive upon decryption or authorized access | Keep the label; lower likelihood score once controls are verified |
| "Deleting from the primary table completes deletion" | Copies persist in logs, caches, indexes, replicas, backups, and partners | Map lifecycle and deletion/restore procedures |
| "Classify only the database" | Export files, BI tables, snapshots, and test data can leak just like sources | Track lineage and propagate labels to copies |

## 11. Applied Exercise with Guided Answers

**Scenario:** A development team wants to bring real order data into staging to test a statistics feature. The dataset includes order ID, recipient name, phone number, street address, total amount, shipping carrier API key, and order date. The team plans to open staging access to all engineers and keep the data for six months.

Answer for yourself:

1. What are the classification levels of the fields and the copy as a whole? Which field triggers a floor?
2. What is the most notable risk scenario, and how does likelihood change when opening access to the whole team?
3. Does the statistics feature need real names, phone numbers, addresses, and API keys?
4. What alternative reduces data, log risk, and future deletion cost?
5. When the testing window ends, which data locations must be checked?

**Guided Answers:**

- Order IDs, contacts, addresses, and transactions typically warrant at least **L2** in a customer-identification context. **An active API key is L3**; the entire copy containing the key must be protected at L3 until the key is stripped and reliably sanitized.
- Exposure scenarios via staging, logs, and broad-privilege accounts substantially raise likelihood. Exact risk scores cannot be quantified without infrastructure, tooling, and access-scope specifics.
- If the purpose is strictly statistics, **synthetic** data or suitably aggregated tables can satisfy testing; build reproducible test datasets free of real secrets.
- Narrow staging permissions, use dedicated test credentials, apply log filtering, restrict copying, and schedule expiration when creating the environment.
- Inspect the staging database, snapshots, backups, export files, buckets, caches, logs, reports, and related pipelines; record deletion or expiration per approved rules.

### Pre-Approval Checklist for a Dataset

- [ ] Identified **owner, specific purpose, recipients, and applicable obligations**.
- [ ] Inventoried fields, source systems, destinations, and copies.
- [ ] Assessed impact on individuals, the organization, and re-identification potential.
- [ ] Selected label by impact and applied override rules.
- [ ] Described at least one exposure, tampering, or loss scenario along with residual risk after controls.
- [ ] Removed unnecessary fields, limited sharing, and defined retention duration.
- [ ] Checked logs, backups, test data, and deletion or de-identification plans.
- [ ] Recorded approver, review date, re-evaluation triggers, and control evidence.

**Learning takeaway:** risk-based classification starts from *the consequences of processing data in a specific context*. Proper labeling guides access and protection by impact level; risk-scenario assessment prioritizes enforcement. Both are meaningful only alongside minimized collection, controlled sharing, bounded retention, and handling across every copy in the lifecycle.
