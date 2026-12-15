# Updating the Data Map: Keeping Data Flow Maps Aligned with Live Systems

**Updating the data map** is the process of recording, inspecting, and approving changes in **existing data, where data travels, processing purposes, recipients, sensitivity, access permissions, and lifecycle** into the system's data map. A data map is only useful when it describes the current state, rather than being merely a diagram drawn when a project began.

This lesson belongs to the **Data map** chapter in the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, aimed at designing data classification and minimization policies: from inventorying and sensitivity labeling, purpose/sharing limits to masking, retention, data deletion, and protecting logs, backups, and test data across the entire lifecycle.

**Lesson objectives:** Learners can identify events requiring map review, accurately update related nodes and flows, check data protection impacts, link the map to code/infrastructure changes, and confirm diagrams reflect deployed systems.

## 1. What Is a Data Map and Why Must It Be Updated?

A **data map** describes **where data originates**, **which components it passes through**, **where it is transformed or stored**, **to whom it is sent**, and **how its lifecycle ends**. Depending on the organization, it comprises flow diagrams, system lists, data inventory, data lineage, and linked metadata.

A valuable map should represent at least two object types:

- **Nodes:** collection sources, apps, APIs, services, databases, queues, caches, logs, data warehouses, backups, third parties, test environments, or export points.
- **Edges (flows):** receiving, sending, syncing, copying, transforming, or deleting data between nodes, accompanied by attributes needed to understand and protect that flow.

A `customers` table adding a `phone_number` column may not yet change data flows. However, if this column starts entering `order_created`, logs, or a notification provider, it **has changed sharing scope, copies, and risks**, even though system names remain unchanged.

**Distinguishing three related concepts:**

| Component | Core Question | Example Change to Record |
| --- | --- | --- |
| **Data inventory** | Which datasets/assets exist and who owns them? | Table has `phone_number` field, classified as personal info. |
| **Data map** | Which nodes and flows does the dataset travel through? | Add flow `Notification Service → SMS Provider` sending phone number. |
| **Data lineage** | From which source and via which transformation is a dataset or target attribute created? | `notification_destination` comes from `customer.phone_number` per selected order. |

An organization can manage all three in the same tool. What matters is that **information is linked together and updated consistently**, not forcing three separate software tools.

### Consequences of an Outdated Map

When a map does not yet record a new webhook or a log capturing request bodies, managers may underestimate locations holding sensitive data. When customers request deletion or modification of data under applicable procedures, operations teams may miss queues, caches, warehouses, or partners. During an incident, lacking flow and access info slows impact scoping.

The map also ceases to effectively support **data minimization** if it does not show who receives unneeded fields and which copies persist past retention.

## 2. When Must a Data Map Update Be Considered?

Do not wait only for an annual review cycle. Certain changes must enter evaluation right within design, review, or deployment workflows.

| Trigger Event Group | Examples | Parts of Data Map Typically Affected |
| --- | --- | --- |
| **New collection** | Form begins asking for birth date, GPS, verification docs. | Source, data categories, purpose, processing basis, classification, retention. |
| **Schema changes** | Adding fields in APIs, messages, or databases. | Fields, mappings, and consumers receiving the new field. |
| **New integrations** | Enabling SMS, analytics SDKs, partner webhooks. | Receiving node, transfer flow, processing region, and sharing policies. |
| **Purpose expansion** | Using transaction data for ad campaigns. | Purpose, field set, recipients, usage controls, and retention. |
| **New storage or location changes** | Adding read replicas, buckets, storage regions, caches. | Copies, storage locations, permissions, and lifecycle. |
| **Log/monitoring changes** | Enabling debug body logging, switching APM providers. | Logged field types, log systems, recipients, retention periods. |
| **Retention/deletion changes** | Shortening TTL, changing delete strategy, adding grounded legal holds. | Lifespan, deletion points, exceptions, backup/restore. |
| **Test environments or exports** | Copying real data to staging, creating new CSV files. | Environments, receiving points, sensitive data, permissions, lifecycle. |
| **Process/owner changes** | Shifting owning teams or changing vendors. | Owners, approvers, contracts, and remediation contacts. |
| **Incidents or detected drift** | Discovering logs contain emails despite map stating "metadata only." | As-built map, verification evidence, and corrective actions. |
| **Decommissioning features/systems** | Turning off webhooks, dropping indices, or stopping vendors. | Closing flows, checking residual data, and recording change history. |

**Both content changes and path changes need review.** An existing data-sending flow adding a sensitive field can still have greater impact than adding a node containing no personal data.

## 3. Minimum Information Model for an Updatable Data Map

### 3.1. Nodes: Components Holding or Processing Data

A node should have a stable ID and traceable attributes:

| Attribute | Utility | Example |
| --- | --- | --- |
| `node_id` | Link key across diagrams, inventory, tickets, and source code. | `notification_service` |
| `type` | Identify API, database, broker, third party, backup... | `application_service` |
| `environment` / `region` | Know deployment scope and processing location. | `production` / approved region |
| `owner` | Who confirms data and controls at this node? | Notification team |
| `data_assets` | Datasets/fields present at the node. | SMS recipient number and delivery status |
| `classification` | Data label per applicable policy. | Personal information |
| `access_control` | Which roles/service accounts have access? | Notification-sending service account |
| `retention` | Milestone or event ending storage need. | Per approved operational policy |
| `evidence_ref` | Configuration, contract, or deployment evidence. | Schema ID, PR, or IaC resource |

The attributes above can be stored in a catalog and **linked** via ID; no need to duplicate all info inside every drawn node on a diagram.

### 3.2. Flows: Where Data Moves From and To

For each flow, state **source → destination**, transfer mechanism, purpose, data categories/transferred fields, transformations, frequency, recipients, protection in transit, and how info is updated or deleted.

Example flow entry:

```yaml
flow_id: send_delivery_sms
source: notification_service
destination: approved_sms_provider
trigger: "Order transitions to out-for-delivery status"
purpose: "Send delivery status notification"
fields:
  - recipient_phone
  - message_text
transformation: "Select only phone number and templated notification text"
classification: "personal"  # Example; per actual labeling policy
owner: notification_team
transport: "Protected API"
retention: "Per approved agreement/operational need"
deletion_or_expiry: "Per data management procedure with recipient"
evidence_ref: "CHANGE-1234"
```

**Note:** This is a map metadata template, not a mandatory configuration format or a list of legal scenarios applicable to all systems. The `message_text` field may contain order details, so message contents must still be inspected when assessing sensitivity.

## 4. Process for Updating the Data Map on Change

An operational workflow can be broken into eight steps. Each step must have an accountable owner and corresponding evidence.

### Step 1 — Record the Change and Intended Scope

Upon a PR, business request, SDK upgrade, infrastructure change, or runtime discovery, open a short change record with:

- Reason for change and data processing purpose.
- Feature name, service, environment, owning team, and target timing.
- New, removed, or repurposed fields/datasets.
- Added recipients, stopped recipients, and durations needing changes.
- Indicators impacting sensitive data, external sharing, retention, and deletion requirements.

Not every code edit requires editing the map. For instance, renaming a local variable without altering data/flows may not need an update. Conversely, enabling body-logging configuration **may need an update**, even without editing application code.

### Step 2 — Identify Impacted Parts of the Map

Start from known nodes/flows, then follow the **direction data travels** to find all direct and indirect receiving points. Specifically check less-visible branches: error queues, logs/traces, caches, indices, snapshots, reports, exports, and test.

A "before → after" table can be used:

| Object | Before | After | Action |
| --- | --- | --- | --- |
| Node | No SMS provider | Add SMS provider | Create node and owner. |
| Flow | Only sends email from internal service | Add SMS flow | Record new edge, purpose, fields. |
| Data asset | `phone` used only for delivery contact | Also used for status updates | Record new purpose and recipient. |
| Logs | Stores only error codes | Risk of logging vendor API payloads | Verify and restrict logs. |
| Retention | Source data rules exist | Data spawned at provider | Define duration/handling path at recipient. |

### Step 3 — Verify What Data Actually Traverses the Flow

Do not equate "schema permits receiving" with "payload currently sent" or "already stored." Reconcile API/event contracts, DTO mappings, ETL/CDC configs, log policies, and deployment evidence.

Items to verify include:

1. Which data fields **are sent** in each scenario type, and do optional fields arise?
2. Does the recipient **store long-term**, cache, or process transiently only? Are there onward copies?
3. Where is data **trimmed, masked, tokenized, or aggregated**, before or after the recipient obtains originals?
4. Does the flow push extra data into **logs, traces, DLQs, retries, replays, or reports**?
5. Are deprecated fields truly removed from new data, existing copies, and export paths?

Prioritize evidence from configurations and controlled tests; do not create extra personal-info copies merely to save evidence.

### Step 4 — Assess Classification and Minimization Impact

For each impacted flow/recipient, evaluate:

- **Purpose:** Is there a specific, active usage reason with an owner?
- **Necessity:** Does the recipient need the full record or only a few fields, flags, or reference IDs?
- **Sensitivity:** Does source data classification change at destination due to combination, transformation, or exposing new attributes?
- **Sharing scope:** Are new internal teams, third parties, or processing regions approved per policy?
- **Protection:** Are access controls, encryption, log redaction, key management, usage limits, and export limits suitable?
- **Lifecycle:** How long is data still needed; are deletion/update mechanisms and restore or replay handling designed?

For example, if a provider only needs phone number and templated content to send SMS, do not pass `full_customer_profile`, address, birth date, or payment info into the API merely because the partner supports it.

### Step 5 — Update Nodes, Flows, and Linked Metadata

Update **both diagrams and descriptive structures**. A new arrow on a diagram without recipient, field set, purpose, and retention is hard to use during audits or data deletion.

When modifying a node, inspect all inbound/outbound edges. When modifying a schema, check all consumers and derived data. When a system decommissions, do not erase history; mark closed status and residual-data handling outcomes so change rationale remains traceable.

### Step 6 — Review and Approve Related Impacts

Product teams confirm purpose; engineering teams confirm actual flows and implementation; data owners confirm datasets, lifecycle, and necessity; security/privacy or legal functions participate per risk level and internal processes.

Not every change needs the same approval level. However, adding sensitive data, transferring to third parties, changing processing regions, or extending retention should undergo impact assessment before release.

### Step 7 — Reconcile After Deployment

After release, compare the **intended data map** against the running system:

- Do actual APIs/events match approved schemas and field sets?
- Do receiving endpoints, queues, buckets, and deployment regions match the catalog?
- Do logs/traces record unexpected data?
- Do caches, indices, data warehouses, and backups create extra copies?
- Do deletion, update, and TTL flows work on new copies?
- Are any collectors, SDKs, features, or config flags active only in production creating undocumented flows?

If discrepancies appear, log issues and owners; **fix the system or adjust the map after decisions are reviewed**, never assuming whatever appears at runtime is automatically permitted.

### Step 8 — Record Version and Schedule Re-Verification

Close the change with ID, map version, reviewer, effective date, evidence, and open risks/items. Set re-check cadence based on sensitivity or change frequency. The map must distinguish **unreleased plans** from **active flows**.

```mermaid
flowchart TD
    A["PR / business change / detected drift"] --> B["Open change record"]
    B --> C["Identify affected nodes, edges, and data"]
    C --> D["Reconcile schemas, configs, actual processing flows"]
    D --> E["Assess purpose, minimization, classification, permissions, retention"]
    E --> F{"Unresolved issues?"}
    F -- "Yes" --> G["Fix design or make control decision"]
    G --> D
    F -- "No" --> H["Update data map and linked inventory"]
    H --> I["Review per impact tier"]
    I --> J["Deploy and verify as-built"]
    J --> K{"Drift exists?"}
    K -- "Yes" --> G
    K -- "No" --> L["Tag current version, store evidence"]
```

## 5. End-to-End Example: Adding Delivery SMS Notifications

### 5.1. System Before the Change

A sales platform stores recipient phone numbers for delivery contact. The order service emits `order_status_changed` messages containing `order_id` and status. There is no SMS provider yet.

```mermaid
flowchart LR
    U["Buyer"] --> O["Order Service"]
    O --> D[("Orders DB")]
    O --> Q["Event Broker: order_id + status"]
    Q --> T["Tracking Service"]
    O --> L[("Minimal technical logs")]
```

**New requirement:** when an order transitions to "out for delivery," send an SMS notice to the recipient's phone number. This requirement creates a **new processing purpose and flow to a third party**; the data map must be updated beforehand and verified after deployment.

### 5.2. New Design and Minimal Data Level

One approach keeps the order status event minimal; Notification Service receives `order_id` and status, then performs a controlled query to fetch the exact phone number when sending is needed.

```mermaid
flowchart LR
    O["Order Service"] --> Q["Event: order_id + status"]
    Q --> N["Notification Service"]
    N --> A["Order Contact API: phone number by order ID"]
    A --> D[("Orders DB")]
    N --> S["SMS Provider: phone + appropriate content"]
    N --> L[("Logs: request_id, outcome, error code")]
```

This option reduces the chance of **phone numbers being replicated to every broker consumer**. However, it does not automatically avoid all copies: the SMS provider may store received data; retry systems may hold phone numbers and content; logs or APM may capture payloads. All must be inventoried.

Illustrative field set of the internal message:

```json
{
  "event_id": "evt_01",
  "order_id": "ord_982",
  "new_status": "OUT_FOR_DELIVERY",
  "occurred_at": "2026-11-30T06:00:00Z"
}
```

Illustrative payload sent to provider:

```json
{
  "recipient_phone": "+84900000000",
  "message_text": "Your order is out for delivery."
}
```

The values above are sample data. For real systems, message content must be reviewed so sensitive info is not disclosed on phone lock screens or to unnecessary recipients. Determine processing basis and notice/consent requirements matching actual purpose, rather than assuming all SMS messages share identical conditions.

### 5.3. Updating the Map with a Change Record

| Object | What to Add or Verify | Suggested Owner |
| --- | --- | --- |
| `notification_service` | Node processing status, calling Contact API and SMS provider. | Notification team |
| `order_contact_api` | Flow looking up phone number by order ID, restricting permissions and returned fields. | Orders team |
| `sms_provider` | Provider, processing region, received data, retention/deletion policy, support contact. | Integration team + vendor management |
| `send_delivery_sms` | Edge from Notification Service to provider; purpose and field set. | Notification team |
| `notification_retry_store` | Does it store payloads or error info, TTL, and deletion method? | Notification ops team |
| `notification_log` | Ban logging phone numbers/bodies by default, log correlation IDs and outcomes. | App + monitoring teams |
| `notification_deletion_flow` | If contact details are edited/deleted, how do pending queues and provider handle it? | Data owner + integration team |

If provider retention or deletion behavior is not yet verified, the change record must clearly list **unverified items, responsible owners, and mitigation measures** before concluding the flow meets requirements.

### 5.4. Storing Before-and-After History

A simple metadata example:

```yaml
change_id: CHANGE-1234
feature: delivery-sms
map_version_before: "1.8"
map_version_after: "1.9"
lifecycle_state: "implemented-and-verified"
reason: "Send delivery status updates via SMS"
nodes_added:
  - notification_service
  - approved_sms_provider
flows_added:
  - flow_id: lookup_delivery_phone
    source: notification_service
    destination: order_contact_api
    fields: [order_id, recipient_phone]
  - flow_id: send_delivery_sms
    source: notification_service
    destination: approved_sms_provider
    fields: [recipient_phone, message_text]
control_review:
  classification: "personal"
  data_minimization: "Do not emit phone numbers onto shared events"
  log_policy: "Do not log phone numbers or message bodies by default"
  retention: "Per approved policy/agreement"
  deletion: "Process exists for retries, provider storage, and restores"
owners:
  business: fulfillment_product
  technical: notification_team
evidence:
  - "API contract review"
  - "Provider configuration review"
  - "Integration test"
```

The `lifecycle_state` field should use `implemented-and-verified` only when actual evidence exists. If still an intended design, reflect accurate states such as `proposed` or `approved-pending-release`.

### 5.5. Post-Release Checks

- Is event `order_status_changed` still restricted to `order_id` and status per design?
- Does Contact API return only phone numbers to authorized services without adding other profile fields?
- Do logs, error reporting, traces, and retry/DLQ retain phone numbers or SMS bodies outside approved scope?
- Does the service account hold least-privilege permissions to call the provider?
- Where does the provider store data, with whom do they share it, and how does it expire? If unverified, has it been logged as an open issue?
- When a phone number changes before send time, does the system fetch fresh data or keep sending the old copy? Operational conditions and accountability limits must be designed.
- When retiring the SMS feature, who revokes API keys, closes retries, disables flows, and handles residual data?

A well-updated map must answer these questions without having to re-explore the entire system from scratch.

## 6. Bidirectional Updates: Adding and Removing Data

Many teams draw **new** arrows yet forget to delete or close **deprecated** flows. Therefore, an update cycle must distinguish:

| Change Type | Action on Data Map | Additional Checks Needed |
| --- | --- | --- |
| **Add** | Add new node/flow/data asset, classification, and purpose. | Retention, permissions, recipients, test, backups. |
| **Modify** | Update fields, transformations, locations, recipients, or durations. | Downstream impact and compatibility. |
| **Remove** | Mark stopped generating data/flows, keep change history. | Does old data remain in caches, warehouses, backups, export files, partners? |
| **Split** | One flow becomes multiple flows by purpose/consumer. | Each branch needs separate owner, fields, and lifecycle. |
| **Merge** | Multiple sources form a shared derived dataset. | Re-classify due to combination, identity linking, and new risks. |
| **Move** | Change region/environment/processing platform. | Consistency, storage locations, temporary copies, recovery mechanisms. |

**Removal example:** an organization stops exporting customer profiles to an old BI tool. The map must record the flow is inactive, yet must also track residual files/tables at BI, job schedulers, caches, downloaded reports, and backup expiration. Simply erasing an arrow from the diagram loses track of copies still needing handling.

## 7. Keeping the Data Map Consistent with Inventory, Classification, and Retention

One change may require updating multiple related metadata types. Do not edit diagrams while neglecting information that enforces data protection.

| Decision | Must Reconcile with Data Map | Common Errors |
| --- | --- | --- |
| **Inventory** | Are assets, field sets, owners, and storage locations on the map? | New nodes are omitted from the data catalog. |
| **Classification** | Do sensitivity labels match fields actually appearing at each destination? | Labeling sets containing phone numbers/addresses as "internal." |
| **Purpose limitation** | Does each flow have a distinct purpose? Does purpose change when adding consumers? | Using an operational feed for ads without re-assessing. |
| **Minimization** | Do consumers receive only necessary fields? | Emitting full customer objects across all events. |
| **Access control** | Who/which apps may read, export, or restore data? | New recipients use overly privileged accounts. |
| **Masking/tokenization** | Does processing happen before or after data reaches destination? | Assuming UI masking makes the data lake safe too. |
| **Retention/deletion** | Do stores, copies, and deletion flows have clear periods/mechanisms? | Setting TTL only on primary tables, skipping queues/backups/partners. |
| **Testing** | Are there production → staging flows or dumps for testing? | Treating test data as outside data map scope. |

Specifically, **labeling does not replace minimization**. A flow holding sensitive data may need tight controls; yet if that field is unnecessary for the purpose, the priority solution is **do not send it**. Aggregated sets can also carry re-identification risk when groups are too small or linkable to other sources.

## 8. Automating Drift Detection (Data Map Drift)

**Drift** is divergence between the approved map and actual system data or flows. Two common types exist:

- **Document drift:** code/infrastructure changed yet the map was not updated.
- **Implementation drift:** the map describes approved flows yet actual deployment has extra fields, recipients, copies, or different retention.

No single automated tool sees every flow. Combine multiple evidence sources:

| Automated or Semi-Automated Source | Can Detect | Cannot Fully Infer Automatically |
| --- | --- | --- |
| **OpenAPI, GraphQL/schema registry** | Added/removed request, response, event fields. | Business purpose and which fields are actually stored. |
| **Database migrations/catalogs** | Added tables/columns, views, indices, new objects. | How data leaves the DB and validity of collection. |
| **Infrastructure as Code** | Buckets, queues, replicas, caches, deployment regions, backups. | All manual export files or third-party flows. |
| **ETL/ELT, CDC, DAG metadata** | Pipeline sources–targets, schedules, and declared transformations. | Actual sensitive field sets if dynamically configured. |
| **Network/API gateway/service mesh telemetry** | Service connections and receiving endpoints. | Payload contents when encrypted or data purposes. |
| **Controlled DLP/classification scanning** | Sensitive data indicators in some stores/logs. | Valid usage rights and full coverage of unscanned flows. |
| **PR/change tickets** | Intended rationale and impact reviews. | Whether production matches the plan. |
| **Data owner and vendor confirmations** | Purpose, recipients, and processing rules. | Runtime config discrepancies if untested. |

### Process to Detect and Remediate Drift

1. Take the **current map version** as the comparison baseline.
2. Gather actual metadata from trusted sources within permitted scope; avoid exporting sensitive data as evidence.
3. Match objects using stable IDs (asset, service, flow, schema, resource); for unstable names, maintain mapping tables.
4. Compare **nodes, edges, fields, environments, recipients, retention, and owners**; distinguish planned changes pending release.
5. Create alerts or issues with **priority, affected data, owner, and evidence**.
6. Manually verify root cause; fix actual config or propose a new map per approval workflow.
7. Re-run checks and close issues upon confirmation.

Drift involving new sensitive data or external sharing needs higher priority than display-name mismatches. Auto-updating the map to match everything observed **can legitimize an unapproved flow**; a responsible review step is required.

## 9. Embedding Data Map Updates into Development Workflows

Instead of treating the data map as separate documentation, link it to development and operational work.

### 9.1. During Feature Design

Require designers to identify sources, data fields, destinations, purposes, and lifecycles before locking API/event contracts. Use the map to ask whether a consumer needs identifying data or just status/aggregates.

### 9.2. During Pull Requests and Infrastructure Changes

If a PR adds a field to `customer_profile` and an event emits the entire entity, review must assess **all subscribers**. One DTO change can expand sharing without any new API.

Sample PR checklist:

```markdown
## Data flow impact
- [ ] No data/flow changes (explained)
- [ ] Changes exist: updated nodes, edges, fields, owner, and purpose
- [ ] Reviewed classification, minimization, access, retention, and deletion
- [ ] Checked logs, traces, caches, queues/DLQs, analytics, backups, and test
- [ ] Linked change record and data map version
- [ ] Plan exists to verify as-built post-release
```

In real templates, pick **one of the two states** ("no changes" or "changes exist") and complete the corresponding steps; do not check both simultaneously.

### 9.3. During Deployment and Operations

Intended maps can serve as release criteria for significant data changes. Post-deployment, verify via contract tests, resource configs, telemetry, or controlled test flow checks. Record as-built status and effective timestamp.

In operations, set review cadences by sensitivity and change frequency. Retention changes, backup restores, vendor switches, or incident handling should trigger immediate map checks rather than waiting for periodic meetings.

## 10. Versioning and Point-in-Time Accuracy

A map might simultaneously describe **live systems**, **approved-but-unreleased changes**, and **historical systems**. Without versioning, users easily mistake data as already present at a destination before a flow was actually turned on.

Each change should carry metadata:

| Field | Role |
| --- | --- |
| `map_version` | Approved version or commit/ID. |
| `change_id` | Links tickets, PRs, architecture decisions. |
| `effective_from` | When the version begins reflecting the live system. |
| `lifecycle_state` | `proposed`, `approved`, `deployed`, `verified`, `retired`... |
| `reviewers` | People responsible for confirming content and controls. |
| `evidence_refs` | Schemas, IaC, tests, or reconciliation results. |
| `previous_version` | Links change history and supports investigations. |
| `open_issues` | Discrepancies or incomplete items with owners. |

An **approved** version does not prove **deployed and verified**. Keep states separated instead of updating effective dates based on estimates. On rollback, re-check disabled flows, data created during the change window, and impacts on existing copies.

Do not store sensitive info, passwords, or tokens inside data map documents for "easy reference." Documents should use **field names, labels, resource IDs, and controlled references**.

## 11. Checking Map Quality Before and After Updates

A "pretty" map is not necessarily accurate. Inspect across three layers:

**Completeness:** Are all nodes, flows, key copies, and relevant recipients included? Are logs, DLQs, data warehouses, exports, backups, and test omitted?

**Accuracy:** Do fields, purposes, destinations, classification, owners, retention, and deletion mechanisms reflect actual deployment? If descriptions are only intended design, is the status clearly noted?

**Actionability:** When needing to delete a data category, remediate a leak, or retire a vendor, can operators trace relevant places and contact the right owners?

Suggested acceptance criteria:

- [ ] New/changed/retired nodes, edges, and data assets have stable IDs and history links.
- [ ] Every key flow records source, destination, purpose, field set, and owner.
- [ ] Sensitive data has labels and safeguards per policy.
- [ ] Evaluated whether fields can be dropped, aggregated data used, or source queried on demand.
- [ ] Access permissions and third-party/data-region sharing scope are reviewed.
- [ ] Retention, deletion/transformation points, backup handling, replay, and residual copies are covered.
- [ ] Intended map and runtime are reconciled; drift has clear issues.
- [ ] Change record, version, approver, effective date, and verification evidence exist.
- [ ] When retiring a flow, historical data remaining at prior destinations has been reviewed.

## 12. Metrics to Keep the Data Map from Growing Stale

| Metric | Suggested Measurement | Considerations |
| --- | --- | --- |
| **Critical flow coverage** | Mapped and verified critical flows / total discovered critical flows. | Denominator must rely on actual discovery; never pull only from the map to claim 100%. |
| **Flows with owner/purpose rate** | Flows with valid owner and purpose / total active flows. | Having an owner does not mean the purpose is approved. |
| **Sensitive flows with retention/deletion rate** | Flows/stores holding sensitive data with lifecycle rules / total relevant. | Valid exceptions must be recorded; never default blank fields to "unneeded." |
| **Post-change update time** | Elapsed time from effective change to verified as-built map. | For sensitive changes, review before deployment. |
| **Open drift backlog** | Open discrepancies, segmented by sensitivity and age. | Do not just count volume; weigh impact severity. |
| **Reviewed data-impact changes rate** | Data-changing PRs/releases with map assessment / total relevant changes. | Use consistent criteria to identify changes. |
| **Closed flows with residual handling rate** | Retired flows with old-data handling plans and evidence / total retired flows. | Watch backups, exports, and vendors. |

Do not treat a percentage metric as absolute proof of safety. Data omitted from discovery scope can make all KPIs look good while the map remains incomplete.

## 13. Common Mistakes When Updating

**"Just drawing another arrow is enough."** Without data fields, purpose, recipients, owner, and retention, arrows do not support minimization assessments or deletion execution.

**"The new schema adds no systems, so it does not affect the map."** Adding one field can cause all event consumers or logs to receive sensitive data even though topology is unchanged.

**"The data map is managed solely by a security team."** Security can set criteria, yet business and engineering owners must provide, verify content, and own changes in their systems.

**"Automated tool discovery is accurate enough."** Scanners rarely confirm processing rationale, third-party stored data, manual exports, or valid retention exceptions.

**"Deleting the flow from the map means the data is gone."** Export files, snapshots, warehouses, caches, and partners may still hold old copies. Track stopping data generation and handling residual data as two distinct tasks.

**"Encrypted flows need no updating."** Encryption protects certain data states yet does not eliminate the need to inventory recipients, purposes, data fields, and lifecycles.

**"Maps are documents needed only before audits."** Systems can change after every release; updating only seasonally makes maps untrustworthy right when incidents strike.

## 14. Practice Exercise: Updating the Map When Adding an Analytics SDK

**Context:** an e-commerce app has an order-viewing screen. The data map currently records `Order Service → Orders DB` and `Order Service → Notification Service`. The product team wants to install an analytics SDK to **count daily screen opens**. By default, the SDK can collect `user_id`, `order_id`, `device_id`, `screen_name`, `timestamp_ms`, and device location if configured.

**Tasks:**

1. Specify new nodes, edges, and datasets to consider adding to the data map.
2. For the purpose of counting daily opens only, propose minimal data and feasible aggregation flows.
3. Name at least four places or mechanisms that could create undescribed copies.
4. List metadata to ask the SDK provider before approval.
5. Propose as-built checks and remediation if the SDK covertly sends device location outside design.

**Reference solution:**

- Examine **client analytics adapter**, **collector/backend**, **analytics provider or aggregation warehouse** nodes, and resulting edges. Know which party the SDK actually connects to, processing regions, and transmitted fields.
- If only **daily counts** are needed, emit a `screen_opened` event with `screen_name` and date, or aggregate counts on the backend; `user_id`, `order_id`, `device_id`, or exact location are unnecessary for the stated goal. If wanting **unique users** or individual journey analysis, that is a different purpose needing re-evaluation.
- Check on-device SDK queues/buffers, collectors, logs, retries/DLQs, analytics warehouses, dashboards, exports, and backups.
- For the provider, know received field sets, storage locations, onward processors, retention, deletion methods, access permissions, config changes, and collection-checking/limiting controls. Review protection requirements and processing basis fitting actual context.
- Inspect payloads in controlled environments and production configs, contracts/schemas, logs, and destinations. If out-of-design location appears, log drift, block flow or fix SDK/config, handle collected data per process, and only then mark the map verified.

**Self-assessment criteria:** updates must include **source, destination, content, purpose, classification label, permissions, retention, copies, and owner**; distinguish intended state from live state; and provide ways to verify and remediate unapproved flows.

## 15. Workplace Application Rule

For every change impacting data, ask three questions in sequence:

1. **What changed in the data or path?** Nodes, flows, fields, purposes, destinations, copies, permissions, retention, deletion mechanisms, or deployment locations?
2. **Do the map and linked metadata reflect that change?** Are there owner, classification, minimization assessment, retention, and decision history?
3. **Is there evidence the live system matches the map?** Contract tests, configs, sanitized log sources, routing data, partner confirmations, or controlled runtime checks?

An updated data map is valuable when it enables product, engineering, and security teams to **make decisions about data that actually exists**: knowing where to reduce sharing, spotting redundant copies, classifying accurately, and handling retention/deletion across the full lifecycle. Therefore, updating the data map must be part of system changes and routine operations, with accountable owners and verification evidence.
