# Data reuse: Reusing data according to processing purpose

**Data reuse** is the subsequent use of data that has already been collected, generated, or stored for another processing activity. That activity may fall within the **original purpose** or serve a **new purpose**. Every reuse request must clarify the desired outcome, genuinely required data fields, who is authorized to use it, sensitivity levels, and how data is handled upon completion.

For example, a customer support system collects emails and inquiry contents to respond to a ticket. Using the email to send the resolution may fit the defined purpose. Using full ticket contents to train models, build marketing profiles, or share with a new partner are activities that **must be evaluated separately**. Data already existing in the system does not mean it can be used for any purpose.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, governing data reuse connects directly to **inventorying, sensitivity classification, purpose definition, sharing limits, and minimization**. Assessment outcomes must be enforced via access permissions, masking, retention, deletion, and the protection of logs, copies, and test data throughout the lifecycle.

## 1. Why must data reuse be governed?

Reasonable reuse reduces duplicate collection and creates new value from existing data. However, usage scope easily expands when multiple teams access a shared database, data warehouse, or centralized analytics suite.

Key risks include:

- **Purpose creep — silent purpose expansion:** information collected for delivery gradually gets used for marketing, scoring, or behavioral monitoring without review.
- **Excess copying:** analytics teams pull full customer profiles when only transaction counts are needed.
- **Recipient expansion:** data is pushed to partners, SaaS tools, or AI services outside approved scope.
- **Re-identification and linkability:** order IDs, timestamps, regions, and logs when combined can reveal individual activity.
- **Lifecycle extension:** source data's purpose has ended, yet exports, caches, training tables, or test datasets persist.
- **Misjudged classification:** a trimmed dataset may still hold enough information to identify or infer.

The operational rule is: **assess purpose and scope before opening access or creating new copies**.

## 2. Distinguishing reuse, sharing, and copying

Not every data read creates a new purpose, and not every reuse requires creating a copy.

| Activity | Key question | Example |
| --- | --- | --- |
| **Use under original purpose** | Does the activity belong to the defined workflow and scope? | Read address to deliver the right order. |
| **Reuse within same purpose** | Is continued access needed to complete or remediate the business task? | Reuse order ID to resolve a late-delivery complaint. |
| **Reuse for a new purpose** | What are the new purpose, applicable basis, and risks? | Use ticket history to train a predictive model. |
| **Data sharing** | Who is the recipient and what are they permitted to do? | Send needed delivery fields to a shipping partner. |
| **Data copying** | Where do copies reside and how long do they exist? | Export CSV to a staging area. |
| **Data transformation** | What data does the transformation output and is it still linkable? | Produce weekly delayed-order counts. |

Reuse can occur via direct queries without creating copies. Conversely, caches or backups may serve existing technical purposes yet still require inventorying and lifecycle limits. Therefore, check both **processing purpose** and **data paths**.

## 3. Distinguishing source purpose and new purpose

Both source and reuse purposes must be specific enough to tie to operations and data fields. Generic labels like "improve service" or "for analytics" are insufficient to decide access scope.

| Source data | Original purpose | Proposed reuse | Questions to answer |
| --- | --- | --- | --- |
| Order ID and delivery status | Track and fulfill orders | Calculate weekly late-delivery rate | Can only dates, statuses, and aggregated counts be used? |
| Support email | Contact regarding ticket | Send product promotions | Are there an appropriate basis and conditions for marketing contact? |
| Ticket contents | Handle customer support | Train error-classification model | Can synthetic data, reviewed samples, or de-identified text be used? |
| Shipping address | Deliver product | Analyze delivery density by area | Can district or zone replace detailed street addresses? |
| Login logs | Investigate and detect anomalies | Marketing behavioral analytics | How does the target purpose differ from security purpose? |
| ID document images | Verify special cases | Reproduce UI bugs in test | Can completely fake images replace real ones? |

A purpose can be commercially useful yet still **not require data at its existing granularity**. Check whether the outcome is achievable with less data before building a new pipeline.

### Purpose limitation and evaluating further use

**Purpose limitation** is the principle of clearly defining processing purposes and controlling subsequent use. Under some legal frameworks, compatibility between old and new purposes can be an important part of assessment; concrete criteria and exceptions depend on law, contracts, and context.

No single conclusion fits every country or data type. **Purpose compatibility, valid processing bases, notice duties, and consent requirements are related yet distinct issues.** Do not assume every reuse requires fresh consent, nor that seeing compatible purposes automatically suffices to proceed. Check applicable regulations before deployment.

## 4. Assessment checklist for reuse requests

1. **Origin purpose:** why was data collected or generated? How were affected parties informed?
2. **Target purpose:** what is the specific business decision or outcome? Is there a measurable output description?
3. **Relationship:** how close is the new purpose to the old one? Could affected individuals reasonably expect this processing?
4. **Content and sensitivity:** is there personal data, private content, technical secrets, direct identifiers, or re-identification potential?
5. **Consequences:** does it create behavioral profiles, automated decisions, surveillance, or adverse impacts?
6. **Basis and obligations:** which processing conditions, notices, choices, sharing, retention, or deletion duties apply?
7. **Data-reduction options:** can fields, records, precision, or timeframes be trimmed, or aggregated/synthetic data used?
8. **Recipients:** which roles, services, vendors, or partners access it; where is data stored?
9. **Lifecycle:** how are retention, logs, exports, backups, test copies, and deletion requests handled?
10. **Accountability:** who approves, where is evidence stored, and which changes trigger re-assessment?

Decisions are not binary ("allow" or "deny"). A proposal may be **conditionally approved**—for instance, permitting only aggregated metrics exported into a segregated region without passing personal identifiers to recipients.

### Decision workflow

~~~mermaid
flowchart TD
    A["Reuse proposal with specific purpose and recipients"] --> B["Look up inventory, source data, and policies"]
    B --> C{"Within approved purpose scope?"}
    C -->|Yes| D["Confirm fields, subjects, and permissions"]
    C -->|Different / unclear| E["Assess suitability, impact, and processing basis"]
    E --> F{"Conditions met for new purpose?"}
    F -->|No| X["Stop or redesign"]
    F -->|Yes / conditional| G["Minimize and design safeguards"]
    D --> G
    G --> H["Approve purpose ID, owner, and retention"]
    H --> I["Enforce policies at APIs, queries, exports, and sinks"]
    I --> J["Test, monitor, review on change"]
~~~

Where information on purpose, basis, or recipients is unclear, do not open access merely because a technical query is easy to run.

## 5. Purpose – data – recipient matrix

A **purpose – data – recipient** matrix turns decisions into testable rules. Each purpose must specify outputs, permitted fields, consuming systems, and lifecycle.

| Example Purpose ID | Desired outcome | Data to consider | Recipients | Limits |
| --- | --- | --- | --- | --- |
| ORDER_FULFILLMENT | Deliver order to right person | Order ID, required delivery details | Fulfillment service, authorized partner | Assigned orders only |
| SUPPORT_RESOLUTION | Resolve ticket | Ticket ID, issue type, contact channel, content to handle | Authorized support team | Exclude full payloads from logs/tests |
| DELIVERY_METRICS | Count delayed orders weekly | Date/week, status, counts | Analytics team | Aggregated output, no emails/addresses |
| SECURITY_INVESTIGATION | Investigate anomalous access | Timestamps, results, reference IDs when needed | Authorized security team | Do not use for marketing |
| MODEL_TRAINING_CANDIDATE | Experiment with error classification | Reviewed samples, error labels, fields needed for evaluation | Approved modeling team | Assess purpose and reduce data before running |

These rows are **examples for policy design**, not proof that every purpose is already permitted. One dataset can serve multiple purposes, but usage rights for each purpose ID must be defined separately.

## 6. Data minimization for reuse purposes

Even when reuse is permitted, data must remain **adequate, relevant, and limited to what is necessary**.

| Minimization dimension | Verification question | Implementation direction |
| --- | --- | --- |
| **Data fields** | Are email, phone, or full content needed? | Select specific columns; avoid exporting whole entities |
| **Record scope** | Are all users needed or one timeframe/region? | Filter according to purpose |
| **Granularity** | Are individual records needed or only counts and rates? | Aggregate, truncate, mask where appropriate |
| **Frequency** | Is real-time needed or periodic reporting? | Pick a sufficient schedule |
| **Recipients** | Who genuinely needs the results? | Role- and purpose-based permissions |
| **Duration** | Until when must intermediate sets exist? | TTLs, cleanup, retention |
| **Location** | Must copies be moved to another environment? | Process near source or use restricted views |

### SQL example generating a field-restricted report

Suppose the data owner approved `DELIVERY_METRICS` and the orders table contains email, address, and status. The reporting query can return only aggregated results:

~~~sql
-- PostgreSQL example; query permissions must be verified separately.
SELECT
    date_trunc('week', created_at) AS report_week,
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE delivery_status = 'DELAYED'
    ) AS delayed_orders
FROM orders
WHERE created_at >= :from_date
  AND created_at < :to_date
GROUP BY date_trunc('week', created_at)
ORDER BY report_week;
~~~

The query returns no emails or addresses. Still, limit reporting windows, execution rights, viewers, small-group inference risks, and accuracy of the "delayed" definition. If grouping by actual delivery timestamp is needed, use the timestamp matching business semantics.

### Masking does not automatically legitimize reuse

**Masking** hides partial values, **pseudonymization** substitutes linkable tokens, while **anonymization** requires evaluating identifiability in real context. Never infer that dropping the name column makes a dataset anonymous or freely usable.

For example, a hashed customer ID paired with region, delivery timestamps, and purchase history may still allow linking back to an individual. Evaluate both content and joinability with external sources.

## 7. How does classification apply during reuse?

**Classification** determines risk-based protection levels; **purpose** determines whether usage is appropriate and permitted. Both are independent conditions and must be verified concurrently.

| Situation | Notes | Controls |
| --- | --- | --- |
| Read aggregated ticket counts | May be less sensitive than raw tickets if inference risk is low | Assess small groups, publishing rights, and output classification |
| Send email to reply to support | Personal data needs context-based protection | Allow only assigned services/staff to read; omit from logs when unneeded |
| Use ID images for testing | Content stays high-sensitivity even in test | Prefer fake images; exceptions require approval and protection |
| Use access logs for marketing | Differs from security purpose; can link behavior | Assess new purpose and limit data |
| Combine orders with location | Can increase identifiability | Re-evaluate classification of the new dataset |
| Share dataset with AI tool | Recipients and storage locations change | Review service terms, scope, and copies |

Labels `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` are purely illustrative. Real decisions rely on content, impact, recipients, and organizational policies. **Encryption, compression, or format conversion does not automatically lower sensitivity.**

## 8. Reuse proposal and approval records

To avoid informal permissions granted over unrecorded chats, tie every proposal to a purpose record linked to assets in the data inventory.

~~~yaml
reuseRequest:
  requestId: reuse-delivery-metrics-001
  sourceAsset: orders-sor
  sourcePurpose: order_fulfilment
  proposedPurpose: delivery_metrics
  businessOutcome: "Measure weekly late delivery rate"
  requesterTeam: analytics
  dataOwner: order_operations
  legalAndPolicyReview: required
  classificationReview: required
  requestedFields:
    - createdAt
    - deliveryStatus
  prohibitedFields:
    - customerEmail
    - shippingAddress
    - accessToken
  processingMethod: "Aggregate in approved environment"
  recipients:
    - reporting_dashboard
  outputFields:
    - reportWeek
    - totalOrders
    - delayedOrders
  retentionPolicyRef: DELIVERY_METRICS_RETENTION
  tempCopyPolicyRef: REPORT_STAGING_RETENTION
  reviewTriggers:
    - new_field
    - new_recipient
    - new_business_purpose
    - external_processor_change
  approvalStatus: PENDING
~~~

This is **illustrative metadata**, not syntax understood universally by all tools. `PENDING` means **do not deploy reuse yet**. If approved, record the decision-maker, basis and conditions, timestamp, version, and review date. Never place real personal data or secrets inside records as examples.

### Participating roles

- **Data owner:** confirms original purpose, governance scope, needed data, and business decision.
- **Requesting team:** describes outputs, justifies necessity, and operates within approved scope.
- **Security, privacy, legal where applicable:** assesses risks, bases, sharing terms, and related duties.
- **Engineering and data platform:** enforces permissions, schemas, transformations, and lifecycle controls.
- **Operations:** monitors results, handles errors, retention, deletion, and incidents.

An organization may combine roles, yet approval and operational accountability must remain clear.

## 9. Enforcing purpose-based access

An account having database read access **does not prove** every read serves an approved purpose. Controls should check **principal, asset, authenticated purpose, fields, scope, operations, and recipients**.

~~~mermaid
flowchart LR
    A["Reuse app or job"] --> B["Authenticate principal and purpose context"]
    B --> C["Policy decision point"]
    P["Purpose registry and data catalog"] --> C
    C -->|Permitted with specific fields and scope| D["Policy enforcement point"]
    C -->|Insufficient conditions| X["Deny and log secure event"]
    D --> E["Restricted query or transformation"]
    E --> F["Approved recipients"]
    F --> G["Retention, deletion, and monitoring"]
~~~

Example enforcement logic in an aggregation API:

~~~text
function getDeliveryMetrics(request, authenticatedPrincipal):
    purpose = resolveApprovedPurpose(
        authenticatedPrincipal,
        request.purposeId
    )
    if purpose != "DELIVERY_METRICS":
        deny()

    requireRole(authenticatedPrincipal, "reporting_analyst")
    requireApprovedRecipient(request.recipient, purpose)
    enforceAllowedDateRange(request.from, request.to, purpose)

    report = aggregateApprovedOrderFields(
        from = request.from,
        to = request.to
    )
    recordAuditEvent(
        actorRef = authenticatedPrincipal.id,
        purposeId = purpose,
        datasetRef = "orders-sor",
        action = "AGGREGATE",
        outcome = "ALLOWED"
    )
    return report
~~~

This pseudocode illustrates **policy enforcement at execution boundaries**; caller-provided `purposeId` cannot be trusted without checking against permissions and approved decisions. Production applications also need authentication, resource authorization, query throttling, and anti-abuse.

Additional controls may include:

1. **Purpose-scoped views or datasets:** expose only approved projections.
2. **Dedicated service accounts:** analytics jobs do not use full-privilege transactional accounts.
3. **Row/column-level security:** restrict records and attributes where supported by infrastructure.
4. **Validated queries:** prevent clients from requesting arbitrary sensitive columns.
5. **Export governance:** dashboard view permission does not grant raw data download rights.
6. **Lineage tracking:** record sources, transformations, and sinks to support audits and deletion.

Controls must match policy. Column-restricted views help little if the same role can read the full raw source table directly.

## 10. Reuse in analytics, machine learning, and testing

### Analytics

Prefer aggregating inside environments authorized to process source data. If outputs must be retained longer, check whether counts, rates, time buckets, or broad regions suffice. For small statistical groups, evaluate inference risks.

### Machine learning and AI services

Proposals using real tickets for model training must describe the task, sample types, input fields, model provider, prompt/dataset storage, authorized personnel, and artifact handling. Pipelines can spawn labeled sets, snapshots, embeddings, logs, and training runs. **Embeddings are not automatically anonymous data**; inference or inversion risk depends on content and usage.

Consider synthetic/fake data, removing unnecessary identifiers, reviewed sample sets, and controls on sharing with external providers.

### Testing and debugging

Needing to reproduce a bug does not automatically authorize copying production databases to development. Unit/integration tests usually work with fake data. Where real data is needed for an approved exception, limit rows, fields, access rights, duration, and apply appropriate de-identification. Data in test environments is classified by its actual content.

### Log reuse

Logs have distinct operational, security, or audit purposes. Avoid turning logs into a shadow store for marketing or analytics without purpose assessment. Logs can hold IPs, user IDs, trace IDs, and easily linkable info; log copies must be inventoried and protected proportionally to risk.

## 11. Retention, deletion, and revoking access upon reuse

A reuse activity can spawn staging tables, caches, export files, dashboards, training sets, and backups. They require **their own purpose, owner, and lifecycle**, along with lineage back to source data.

| Location | Data map information | Controls |
| --- | --- | --- |
| **SoR / source** | Owner, classification, source purpose | Provide only approved scope |
| **Jobs, queues, staging** | Copied fields, creation time, retry/DLQ | TTLs, cleanup, orphan copy collection |
| **Reuse dataset** | Target purpose, transformations, classification | Purpose-scoped access, export controls, retention |
| **Dashboards / exports** | Recipients, download rights, duration | Sharing limits and revocation |
| **Logs and audits** | Identifiable content, logging rationale | Avoid surplus payload logs, protect audits |
| **Backups / archives** | Snapshots and rotation schedules | Backup protection, restore and expiry controls |
| **ML artifacts / tests** | Sample origin, embeddings, files, and durations | Assess traceability and retraining/remediation |

**The retention period of a reuse dataset does not automatically equal the source duration**, yet a new purpose neither authorizes infinite retention nor overrides source obligations.

### When data updates or deletion are needed

1. Verify the request, affected data scope, and valid retention obligations.
2. Consult inventory and lineage to locate all related reuse flows and recipients.
3. Apply changes in authoritative systems per decision.
4. Handle datasets, caches, indexes, staging, export files, and related sinks.
5. Review logs, audits, and backups per their distinct purposes, obligations, and rotation rules; preserve evidence where required.
6. If data contributed to model training or artifacts, assess removal feasibility, retraining, or suitable remediation; never claim removal from all artifacts without verification.
7. Record results, errors, exceptions, and reconciliation; avoid restoring processed data from backups back into pipelines.

Reuse approvals need **termination conditions**: when to stop ingesting fresh data, revoke permissions, halt jobs, clean up exported outputs, and log completion evidence.

## 12. Testing and monitoring reuse policies

Catalog approval alone is insufficient. APIs, queries, and pipelines must enforce approved scope.

| Test case | Expected result |
| --- | --- |
| Job lacks valid or approved purpose ID | Blocked from reading source data |
| Authorized report viewer requests adding emails | Denied or receives only permitted projection |
| Query exceeds approved timeframe or assets | Blocked and generates audit event |
| Export to unapproved recipient | Sharing permission denied |
| Source schema adds a new field | New field does not auto-propagate into reuse dataset |
| Job fails after creating staging table | Cleanup, retries, and orphan artifact tracking operate |
| Purpose expires | New access stops and copies are handled per policy |
| Source data deletion request arrives | Reuse sinks are inventoried and handled or valid exception recorded |
| Audit records reuse activity | Captures actor, purpose, asset, outcome; omits raw sensitive payloads |
| Report contains very small groups | Inference risk assessed before sharing |

Useful indicators: purposes lacking owners, requests denied for purpose mismatch, datasets past retention, active shared exports, failed staging cleanup jobs, and data lacking lineage. Monitoring must avoid generating extra logs containing unnecessary raw data.

## 13. Exercise: reusing customer support ticket history

A product team wants to "improve experience" using 18 months of historical support tickets. The source table has:

~~~text
ticketId, accountId, contactEmail, issueType,
customerMessage, attachmentUrl, createdAt, resolvedAt,
supportAgentId, resolutionCode
~~~

Product proposes:

1. **Reporting:** count tickets by month and issue type.
2. **Classification model:** use ticket content to predict issue types for new tickets.
3. **Marketing:** use emails and ticket contents to send product recommendations.

**Task:** define concrete purpose, required fields, risks, recipients, approval conditions, and lifecycle for each proposal.

### Suggested solution

**Monthly reporting:** concrete purpose can be counting tickets by month and type. Processing may need `ticketId` for deduplication, `issueType`, and `createdAt`; outputs retain only month, issue type, and counts. Do not export emails, messages, or attachments to the dashboard. Check small groups, viewer permissions, and output retention.

**Classification model:** a separate purpose needing basis and suitability assessment. `customerMessage` may hold customer or third-party personal data. Try synthetic data or reviewed, de-identified, field-restricted samples. Define who labels, where datasets live, recipients, logs, embeddings, and retention before running.

**Marketing:** independently assess processing basis, expectations and choices of affected individuals, compatibility between support and marketing purposes, notice/consent conditions, and objection rights where applicable. Do not transfer data to marketing systems prior to clear decision. It may conclude **do not use** ticket data for this purpose.

**18-month scope:** having 18 months on hand does not prove the entire window is needed for every purpose. Each proposal must pick a sufficient range considering retention and source constraints.

**Data flows:** inventory SoR, ETL/staging, dashboards, training sets, partner tools, export files, logs, backups, and test data. Design paths to revoke rights, halt pipelines, and handle copies when purposes expire or valid requests arrive.

### Self-assessment checklist

- Have I described **source and reuse purposes** with concrete business outcomes?
- Can I justify each field as **genuinely needed** or substitute aggregated/reduced data?
- Have I checked **basis, sensitivity, expectations, consequences, and recipients** before granting access?
- Are data permissions tied to **approved purpose IDs**, roles, and scopes?
- Do new datasets have owners, classifications, lineage, and suitable retention/deletion?
- Are logs, exports, backups, ML artifacts, and test environments included in the data map?
- When purposes change or expire, are mechanisms in place to **revoke, halt pipelines, handle copies, and verify outcomes**?

**Expected learning outcome:** learners can evaluate a reuse request across processing purpose, necessity, classification, and sharing scope; produce auditable decision records; enforce access permissions and minimal transformations; and manage retention, deletion, and spawned copies so data reuse stays within permitted boundaries.
