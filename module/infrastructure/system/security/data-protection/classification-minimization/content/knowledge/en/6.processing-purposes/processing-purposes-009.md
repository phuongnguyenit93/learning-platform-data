# Purpose compatibility: Assessing compatibility between data processing purposes

Data collected to fulfill one defined purpose cannot automatically be used for any other purpose. For example, a customer email provided to receive order confirmations may appear in an operational database, event queue, and analytics warehouse. The mere availability of that data in those systems **does not create a right** to use the email for advertising profiling or transfer it to new recipients.

**Purpose compatibility** is a structured assessment step: when proposing **further processing** of previously collected data, an organization checks whether the new purpose aligns with the original purpose, the collection context, and applicable processing conditions. The outcome guides whether to proceed within permitted scope, add safeguards, route to a separate approval process, or halt processing.

This lesson belongs to the **Processing Purposes** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies—from inventorying and sensitivity labeling to defining usage purposes and sharing scope; learners apply masking, collection limits, retention, deletion, and the protection of logs, copies, and test data across the lifecycle.

After this lesson, learners will be able to:

- Distinguish continuing the **same purpose** from **further processing for a different purpose**.
- Assess compatibility using criteria covering purpose linkage, context, data category, impact, and safeguards.
- Document evidenced decision records with owner, usage conditions, data scope, and review schedule.
- Design purpose controls across APIs, ETL, data warehouses, report exports, and sharing flows.
- Recognize scenarios requiring separate assessment/approval and avoid assuming masking or data availability validates a new purpose.

## 1. What is purpose compatibility?

**Purpose compatibility** is the degree of alignment between the **purpose defined at collection or receipt** (*original purpose*) and the **proposed subsequent processing purpose** (*further purpose*), considering practical context and relevant processing conditions.

Three cases must be separated:

| Case | Example | Approach |
|---|---|---|
| Continuing the original purpose | Resending a delivery alert after a prior send failure | Verify the operation remains within approved scope and conditions |
| Further processing purpose | Using login events to analyze account-takeover risk | Assess compatibility, applicable conditions, minimum data, and controls |
| Distinctly new purpose | Using invoice emails to build an ad audience for third parties | Not permitted by default; requires appropriate review and authorization/approval before execution |

Two purposes both serving "customers" or "business operations" is **insufficient** to conclude compatibility. Conversely, adopting new technology in a processing step does not automatically change the purpose; examine **actual usage outcomes and impact**.

### 1.1. Distinguishing compatibility from other conditions

| Concept | Question | What not to infer |
|---|---|---|
| **Specified purpose** | What was the data originally collected to do? | One broad sentence allows every use |
| **Purpose compatibility** | How closely does further use relate to and fit the original purpose? | Being related means unconditionally permitted |
| **Processing basis and conditions** | Is processing permitted under applicable rules and circumstances? | Compatibility assessment fully replaces identifying a basis |
| **Authorization** | May the actor/service read or share data right now? | SQL read access grants rights for all purposes |
| **Data minimization** | Can fewer fields, records, or lower granularity be used? | A valid purpose justifies retaining all source data |
| **Retention** | When does data need end; do retention obligations remain? | A new purpose automatically extends retention of all copies |

**Important:** Criteria, bases, and processing obligations vary by jurisdiction, data category, and relationship with data subjects. This lesson presents a **governance and system design framework** and does not assert that a compatibility check automatically grants legal authority under every law. Where applicable mechanisms require specific authorization, notices, assessments, or distinct bases, satisfy those requirements prior to deployment.

## 2. Why must further processing purposes be assessed?

Consider an example: a delivery service collects buyer addresses to ship orders. After successful delivery, analytics wants individual addresses to predict purchasing propensity, while operations wants delivery-incident details to spot workflow defects.

Both proposals stem from delivery data yet differ across:

- **Expected outcome:** individual behavioral prediction vs. operational defect analysis.
- **Granularity:** exact individual addresses vs. route-level summary metrics.
- **Access audience:** model development team vs. incident-handling staff.
- **Customer impact:** individual profiling vs. improving order fulfillment.
- **Duration data remains needed:** potentially different windows.
- **Storage and sharing:** training datasets, dashboards, logs, and different receiving systems.

Skipping assessment leads to **purpose creep**: new tasks continually tap copies created for another job. Risk rises even though nobody altered the original collection form.

A compatibility assessment provides an **evidenced decision gate** before data flows change, helping business teams justify necessity and engineering enforce exact boundaries.

## 3. When must a purpose be re-evaluated?

You do not need a new record for every read inside an already-approved flow. Re-evaluate when **significant changes** occur relative to original purpose and scope, such as:

1. **Outcome change:** from sending invoices to marketing, or account management to behavioral scoring.
2. **Data type change:** adding precise location, health data, free-text notes, or high-sensitivity fields.
3. **Subject or recipient change:** granting data to another team, a new vendor, or moving it externally.
4. **Analytical method change:** joining sources to infer new insights, profiling, predictive models, or training datasets.
5. **Scope and duration change:** using multi-year data for a purpose needing only recent events.
6. **Environment change:** copying production to testing, analytics, or external services that retain payloads.
7. **Context change:** collection conditions, reasonable expectations, prior disclosures, or related obligations shift.

A situation may remain under the old purpose yet still require controls: routing order confirmation emails to a new notification service keeps the same purpose, yet **sharing with a new recipient** requires assessment, protection configuration, and meeting relevant conditions.

## 4. Five groups of compatibility assessment criteria

Assessments should rely on **reasoning and evidence in concrete context**. Commonly used criteria cover purpose linkage, collection context, nature of data, potential consequences, and safeguards.

### 4.1. Link between original and new purposes

Ask:

- Do both purposes serve one workflow or produce two distinct outcomes?
- Is the new processing needed to complete, verify, or protect the original workflow?
- Can the link be explained concretely without relying on umbrella phrases like "improve product"?
- Which data is genuinely needed for the new purpose, and is there a lower-data path to the outcome?

**Example:** using order ID and delivery status to investigate a shipping incident links directly to order fulfillment. Using purchase history to sell behavioral profiles to advertisers has completely different goals and recipients.

A close link is a positive factor, yet **insufficient to decide alone**.

### 4.2. Collection context and reasonable expectations

Examine how data reached the organization:

- Did users actively input data for a feature, or was it collected automatically?
- What disclosures were provided regarding usage and recipients?
- Is there a direct relationship or an intermediary third party?
- Could data providers reasonably anticipate the subsequent use?
- Are there power imbalances or groups needing special protection?

For example, shoppers normally expect shipping addresses to be used for delivery and order-related issues. They do not necessarily expect those addresses to enter a multi-year personal mobility analytics system.

User expectations are not the sole criterion; cross-check against real processing conditions and obligations.

### 4.3. Nature and sensitivity of the data

Assess:

- Is the data direct identifiers, contact info, financial, location, free-text, or specially sensitive data?
- Can it be linked with other info to re-identify individuals?
- How has it been pseudonymized, aggregated, or anonymized, and has that been verified?
- Does combining multiple sources create sensitive new inferences?

Using `customer_email` for another purpose requires different scrutiny than weekly order counts. Still, aggregating into overly small groups risks inferring individual info. **Dropping names or hashing emails does not suffice to declare data anonymous.**

### 4.4. Expected consequences and impact on affected individuals

Look beyond organizational benefit; examine what can happen to data subjects:

- Does it increase tracking, behavioral profiling, or consequential decisions affecting individuals?
- Does sharing widen exposure to unauthorized access, leaks, or off-purpose use?
- Could the data lead to discrimination, sensitive disclosures, or loss of control?
- Can users perceive, object to, or exercise relevant rights under applicable mechanisms?
- Does using stale, inaccurate, or out-of-context data introduce added risk?

An aggregated report of delayed deliveries by region carries different impact from an individual buyer trustworthiness ranking based on order history.

### 4.5. Existing and additional safeguards

Safeguards can reduce risk:

- Use only genuinely needed **fields, records, and timeframes**.
- Aggregate prior to sharing; apply masking/pseudonymization where appropriate.
- Restrict access by role, task, and **verified purpose**.
- Segregate environments, encrypt, limit exports, write audits without sensitive payloads.
- Limit recipients, define retention windows, handle copies, and delete upon purpose completion.
- Assess re-identification risk; verify removal of granular details where needed.

Safeguards are **part of the assessment**, not a "free pass" for any new purpose. Even with masking, a purpose may still require another authorization mechanism or be rejected.

## 5. Do not decide by a single numerical score

Questionnaires or rating tiers can aid review, yet avoid formulas like "total score >= 70 means compatible" that override decisive requirements.

Example:

| Criterion | Scenario A: delivery defect analysis | Scenario B: individual ad profiling |
|---|---|---|
| Link to delivery purpose | Direct and clear | Weak or different purpose |
| Context and expectations | May align with incident remediation | Requires separate review of expectations and conditions |
| Necessary data | Can use order, error code, and region | Often requires multiple identity/behavioral attributes |
| Impact on individuals | Primarily tied to bug fixes | Involves profiling, sharing, and new impacts |
| Risk-mitigation measures | Aggregation, staff limits, short retention | Even with masking, requires reviewing rights and new purpose |
| Preliminary outcome | Can consider permitting with conditions | Insufficient basis; escalate for separate review and approval |

This table illustrates how to **write structured reasoning**; formal outcomes must rest on evidence, applicable duties, and decisions by authorized roles. A single high-risk factor or unmet condition can halt a proposal even when other criteria look favorable.

## 6. Assessment workflow from request to decision

```mermaid
flowchart TD
    A["Data reuse proposal"] --> B["Identify original purpose and new purpose"]
    B --> C["Inventory assets, fields, sources, lineage, recipients"]
    C --> D{"Still within approved purpose and scope?"}
    D -- "Yes" --> E["Verify current conditions and access rights"]
    D -- "No" --> F["Evaluate 5 compatibility criteria groups"]
    F --> G["Verify basis, notices, and applicable duties"]
    G --> H{"Eligible for processing?"}
    H -- "No or unclear" --> I["Deny / pause / route to separate approval"]
    H -- "Yes, with conditions" --> J["Reduce data, limit recipients, set retention and safeguards"]
    E --> K["Enforce policy"]
    J --> L["Owner approves and records dossier"]
    L --> K
    K --> M["Monitor and re-evaluate upon change"]
```

### Step 1. Describe the new processing request in concrete language

Record the **target goal**, result consumers, operations, affected subjects, planned data, duration, and sinks. "Analyze to optimize" is insufficient. More concrete: "Calculate monthly late-delivery rate by delivery zone; retain only group counts."

### Step 2. Trace original purpose and conditions

Look up the purpose registry, collection disclosures, processing conditions, data inventory, and sharing history. If original purpose or data provenance cannot be determined, **there is insufficient info to conclude compatibility**; clarify provenance first.

### Step 3. Define actual scope

List **fields + record scope + sources + recipients + flows + retention**. A request to "use order data" may only need order ID and timestamp—not full name, email, address, or notes.

### Step 4. Evaluate criteria and applicable conditions

Write findings for each criteria group, supporting evidence, and uncertainty levels. Determine whether further processing requires a separate authorization mechanism, notice updates, or supplemental requirements depending on scope and applicable rules.

### Step 5. Render a clear decision

A governance system may use these states:

| State | Operational meaning |
|---|---|
| `WITHIN_APPROVED_PURPOSE` | Activity falls within current scope; still verify permissions and conditions |
| `COMPATIBLE_WITH_CONTROLS` | Further processing approved under assessment and specific conditions |
| `SEPARATE_AUTHORIZATION_REQUIRED` | Do not run yet; must pass another appropriate mechanism/basis/approval |
| `NOT_PERMITTED` | Processing disallowed for the proposed request |
| `PENDING_REVIEW` | Missing info or undecided; systems must block the new flow |

These codes are **illustrative internal conventions**. Do not apply them verbatim to every legal system; bind them to real review processes.

### Step 6. Update and enforce

If permitted, update the purpose registry, data map, field mappings, recipient lists, retention, and access permissions. Record approver, timestamp, version, scope, and attached conditions. Test the data flow prior to granting access.

### Step 7. Re-evaluate when conditions change

Re-assess when adding sensitive fields, combining new sources, changing vendors, extending retention, or moving from summary reports to per-individual analysis. A past compatibility decision applies **only within its approved scope**.

## 7. Sample assessment record

Suppose an e-commerce system collects delivery statuses to track orders. Operations proposes calculating monthly late-delivery rates by route from order data, publishing only aggregated figures.

Sample YAML record:

```yaml
assessment_id: COMP-DELIVERY-AGG-2026-01
original_purpose_id: order_fulfillment
proposed_purpose_id: delivery_delay_quality_report
status: COMPATIBLE_WITH_CONTROLS
scope:
  source_assets:
    - commerce/delivery-events
  fields:
    - delivery_month
    - route_region
    - delivery_delay_flag
  excluded_fields:
    - contact_email
    - full_address
    - free_text_note
  recipients:
    - logistics-operations
  output_asset: analytics/delivery-delay-monthly
  output_granularity: month_and_region

assessment:
  link_between_purposes: direct_service_quality_followup
  collection_context: order_delivery_process
  data_nature: aggregated_operational_events
  potential_impact: low_only_if_groups_are_sufficiently_large
  safeguards:
    - remove_direct_identifiers_before_analytics
    - suppress_small_groups
    - restrict_exports
    - restrict_access_by_role_and_purpose
  applicable_conditions_checked: true
  evidence_ref: internal-assessment-record

retention:
  source_policy_ref: ORDER_DELIVERY_EVENTS_V1
  output_policy_ref: MONTHLY_LOGISTICS_METRICS_V1
approval:
  owner: logistics-data-owner
  approver: data-governance-reviewer
  approved_on: "2026-11-30"
  recheck_on_scope_change: true
version: 1
```

Codes, findings, and dates are **illustrative examples**; they do not prove any real-world scenario has been approved. The `applicable_conditions_checked` attribute must point to an auditable real record—never trust a boolean self-entered by the requester.

If small-group aggregation cannot be prevented from revealing individuals, the record must be revised (e.g., merge regions, suppress low-count buckets) or halted. **Never infer data is anonymous solely because the email column was dropped.**

## 8. From compatibility records to technical controls

Controls must exist wherever data can be read, transformed, shared, or exported: APIs, database views, ETL, event pipelines, data warehouses, and export portals. Purpose names stored in metadata work only when those points **read and enforce policy**.

Pseudocode illustrating a service evaluating data usage requests:

```text
processForFurtherPurpose(actor, request, destination):
    source = catalog.getVerifiedAsset(request.sourceAssetId)
    originalPurpose = purposeRegistry.getApproved(source.originalPurposeId)
    furtherPurpose = purposeRegistry.getApproved(request.furtherPurposeId)

    if source is missing or originalPurpose is missing:
        deny("Source provenance or original purpose is unknown")

    if furtherPurpose is missing:
        deny("Requested purpose is not approved")

    assessment = governance.getValidAssessment(
        source.id,
        originalPurpose.id,
        furtherPurpose.id,
        request.fields,
        destination,
        currentPolicyVersion()
    )

    if assessment is missing or assessment.status not in [
        "WITHIN_APPROVED_PURPOSE",
        "COMPATIBLE_WITH_CONTROLS"
    ]:
        deny("No valid authorization for this use")

    if not processingConditionsSatisfied(source, actor, furtherPurpose):
        deny("Processing conditions are not satisfied")

    if not accessPolicyAllows(actor, source, furtherPurpose, destination):
        deny("Actor or destination is not authorized")

    if not requestWithinApprovedScope(request, assessment):
        deny("Requested fields, records or period exceed approval")

    output = readMinimumApprovedData(source, request, assessment)
    output = applyRequiredProtection(output, assessment.safeguards)

    if not receiverCanEnforceControls(destination, assessment):
        deny("Recipient cannot meet required controls")

    registerDerivedAssetAndRetention(
        output, source.id, furtherPurpose.id,
        assessment.retentionPolicy
    )
    deliverWithApprovedControls(destination, output)
    auditMetadataOnly(source.id, furtherPurpose.id, assessment.id, "allow")
```

This is **educational pseudocode**, not a legal algorithm or production-ready component. Production systems must handle authentication, record-level conditions, transactions, revocation rights, distributed failures, and recipient-side security controls.

Key points:

- Do not use an arbitrary client-sent `purpose_id` as proof of permission. It must bind to tasks, roles, policies, and approved records.
- Assessment results must match **asset, fields, recipient, processing operations, timeframe, and version**. Approval for a summary table does not authorize querying all identifiable source records.
- Missing records, expired records, or unclear source provenance must **block or trigger review**, never auto-assign "compatible."
- Jobs creating derived datasets must store links to sources, purposes, and retention for subsequent tracing and deletion.
- Audits should log asset ID, purpose, assessment ID, decision, and timestamp; avoid logging full sensitive payloads.

## 9. Compatibility across lineage, copying, and sharing

A common pitfall occurs when a data lake or data warehouse holds data from many purposes. An analytics team sees the table available and queries it directly to avoid requesting data from the source service. **Physical storage location does not alter permitted purpose.**

Consider the flow:

```mermaid
flowchart LR
    A["Order form"] --> B["Checkout API"]
    B --> C["Orders DB"]
    C --> D["ETL / Data warehouse"]
    C --> E["Notification service"]
    D --> F["Aggregated ops reports"]
    D -. "Proposed new purpose" .-> G["Marketing list"]
    G --> H{"Assessment + processing conditions"}
    H -- "Unpermitted" --> I["Block export"]
    H -- "Permitted within scope" --> J["Protect, limit, and audit"]
```

The data map must show:

1. **Source and original purpose:** where data originated, what was disclosed, and why it was collected.
2. **Copy/transformation chain:** which assets hold raw, filtered, aggregated, or derived versions.
3. **Each consumer's purpose:** what outcome each reader produces.
4. **Permitted fields and conditions:** do not equate broad access with genuine necessity.
5. **Where controls must apply:** prior to export, during processing, and at the recipient.
6. **Lifecycle:** when purpose ends; whether related copies, caches, logs, backups, DLQs, or test data exist.

If a copy is created without preserving source metadata, compatibility assessments lose their footing. Reliable lineage, sensitivity labeling, or metadata propagation at each hop is essential.

## 10. Collection limits, masking, and retention by purpose

**Minimize prior to reuse.** If a new purpose only needs summary numbers, produce those aggregates inside a controlled zone and transfer only needed outputs. Avoid granting entire raw tables and asking recipients to "use only what you need."

**Masking and pseudonymization.** Both techniques reduce exposure risk during display or sharing; they do not manufacture compatibility. If tokens can be reversed, data joined, or identities inferred, protective constraints still apply.

**Purpose-by-purpose retention.** A record may be kept for transaction dispute handling, while an analytics copy's purpose has ended and requires deletion. Approving a new use case does not automatically extend every copy's lifespan. Define end triggers, deletion conditions, and any justified retention obligations.

**Logs and test data.** Reusing real data to test algorithms, debug, or analyze logs is processing requiring purpose and controls. Prefer synthetic, aggregated, or suitably transformed data. Prevent new endpoints from logging request bodies containing sensitive data.

**Backups and deletion.** If further processing spawns extra assets, update copy inventories and deletion plans. Data removed from primary systems may persist in backups protected on rotation schedules; restore workflows must handle it and avoid claiming full erasure without basis.

## 11. Practical scenario: from invoices to fraud analysis and marketing

**Context:** an online store collects emails, shipping addresses, order details, and payment events to complete transactions. Data syncs to a warehouse.

Operations and marketing submit three proposals:

| Proposal | Initial analysis | Decision direction |
|---|---|---|
| **A. Analyze late orders by route** | Linked to delivery; can use aggregated and de-identified data | Assess compatibility and conditions; supply minimal fields, verify reports |
| **B. Use transaction events to detect fraud signals** | Related to transaction security, yet may process sensitive data and assess individuals | Separately assess risk, processing conditions, field scope, impact, and retention before launch |
| **C. Sell buyer email list to an ad partner** | Purpose, recipients, and impact differ starkly from transaction fulfillment | Not compatible by default; block flow until proper review and authorization exist, or reject |

For proposal **A**, a design can build a `delivery_delay_monthly` table with only month, route, and delayed order count using an adequate group threshold. If names, emails, or detailed addresses are unneeded, exclude them from the flow.

For proposal **B**, never assume "anti-fraud is useful" justifies processing arbitrary data. Define needed events, output usage, automated-decision safeguards where relevant, viewer roles, and error-correction workflows.

For proposal **C**, an admin possessing permission to export all emails still cannot turn transaction processing into ad sharing. Workflows must check new usage conditions under applicable legal and policy frameworks, executing only if permitted with clear scope—otherwise deny.

### Lesson from the scenario

A "compatible" outcome always carries **scope and conditions**: a purpose may be permitted using aggregated data yet barred when using individually identifiable profiles or sharing externally. Assessments must track **actual processing mechanics**, not merely use-case titles.

## 12. Testing the compatibility workflow

After designing policies, test enforcement across common scenarios:

| Test | Action | Expected result |
|---|---|---|
| Unapproved purpose | Send read email request with `purpose=marketing` lacking valid assessment | Denied before returning data |
| Self-asserted purpose | Client alters `purpose_id` in request | Grants no extra rights; server verifies context and policy |
| Exceeding approved fields | Assessment allows month and region, request adds email | Denied or uses defined safe fallback; email not exposed |
| Exceeding record scope | Approved for one group/timeframe; request asks for all history | Blocked as out of scope |
| New recipient | Export data to vendor absent from record | Requires re-assessment and approval prior to sharing |
| Escalated risk | Aggregated dataset shifts to per-customer analysis | Fresh assessment before deployment |
| Missing provenance | Asset cannot trace original purpose | Blocked or quarantined for clarification |
| Version change | New field appears after V1 assessment approved | New field does not auto-inherit rights |
| Expiration / revocation | Assessment revoked or expired | New requests denied; handle permissions and copies per policy |
| Logs and monitoring | Trigger error on request with sensitive payload | Audit has decision and assessment ID; no sensitive data |
| Retention and deletion | New purpose completes and hits deletion due date | Derived datasets, caches, and scoped copies processed with evidence |

Useful governance metrics:

- Percentage of further-processing use cases with valid compatibility records or separate approvals.
- Count of sharing flows blocked due to undefined or expired purposes.
- Percentage of downstream assets mapped to source purpose and destinations.
- Time from change proposal to decision and control deployment.
- Count of assessments missing owner, basis, or overdue for review.
- Percentage of processing jobs using only approved fields and records.
- Count of schema/consumer changes triggering re-evaluation.

Registry metrics must be reconciled against real behavior: do APIs, ETL, exports, SDKs, and logs genuinely follow the rules? **Having an assessment record does not prove every flow complies.**

## 13. Common mistakes

1. **Treating "business-related" as compatible.** Purpose linkage must be concrete and consider context, data, impact, and safeguards.
2. **Judging by use-case name.** An "operational analytics" project could pull raw emails, exact locations, and build personal profiles.
3. **Auto-approving via scores.** An unmet mandatory processing condition cannot be offset by high scores elsewhere.
4. **Confusing technical privileges with purpose rights.** Having table `SELECT` access does not allow sharing or reusing every column.
5. **Assuming masking legitimizes a new purpose.** Transformed data may remain identifiable or impactful.
6. **Forgetting sources and copies.** Without provenance, original purpose cannot be verified and downstream policy targets go missing.
7. **Permanent approvals.** Changes to schemas, recipients, analytics models, or sensitive data must trigger reviews.
8. **One assessment for an entire data warehouse.** Different columns, record groups, and purposes require distinct decision scopes.
9. **Ignoring retention.** A new purpose gets used to justify keeping all historical data indefinitely.
10. **Treating compatibility assessment as replacing all other duties.** Authorization, processing conditions, user disclosures, safeguards, and deletion rights still apply by context.

## 14. Applied exercise

**Context:** An appointment app collects full name, email, phone number, appointment time, and free-text notes to confirm, modify, and support appointments. It also keeps access logs and generates statistics. Product wants three new features:

- **Feature A:** weekly canceled appointment counts by service category.
- **Feature B:** train a model predicting no-show users using free-text notes and personal history.
- **Feature C:** send the list of booked customers to an ad partner to build marketing audiences.

Complete the following:

1. Describe the original purpose and each new purpose concretely.
2. Identify data assets, collection sources, fields, user groups, and recipients for each proposal.
3. Evaluate all five compatibility criteria groups sequentially: **link**, **context**, **data nature**, **impact**, and **safeguards**.
4. Propose one status—`PENDING_REVIEW`, `COMPATIBLE_WITH_CONTROLS`, `SEPARATE_AUTHORIZATION_REQUIRED`, or `NOT_PERMITTED`—for each proposal; explain remaining conditions to verify without asserting universal legal outcomes.
5. For Feature A, design the minimal dataset and anti-inference rules when buckets have few records.
6. For Features B and C, identify factors requiring further evaluation/approval before granting access; consider whether lower-sensitivity data can meet goals.
7. Propose four technical tests: blocking mis-purposed requests, blocking out-of-scope fields, checking new recipients, and checking derived dataset deletion.

**Hints:** A can be designed as aggregated stats provided groups are large enough and follow review workflows. B carries higher risk because notes may contain sensitive details and predictions target individuals, requiring separate review of data, impact, processing conditions, and retention. C differs starkly in purpose and recipients; without sufficient basis, bar data export. For all three, determine applicable requirements in specific context before execution.

**Takeaway:** *Purpose compatibility* evaluates whether **further processing fits the original purpose and practical conditions**. Good decisions require basis, scope, approvers, safeguards, and review schedules. Linking those decisions to the data inventory, classification, APIs/ETL, masking, retention, and deletion helps prevent off-purpose data reuse across the entire lifecycle.
