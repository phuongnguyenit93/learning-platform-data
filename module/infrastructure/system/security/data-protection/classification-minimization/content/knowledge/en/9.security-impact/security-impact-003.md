# Availability impact — consequences when data is unavailable

**Availability impact** is the severity of consequences to an organization's operations, users, and stakeholders when **data or the ability to use data is no longer available at the right time, scope, and required quality**. Incidents can include unresponsive services, locked data, accidental record deletions, replication lag, unusable search indexes, or inability to restore backups when needed.

In the **Security Impact** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, assessing availability impact places decisions on **inventory, classification, labeling, minimization, and data lifecycle management** into business context. The most sensitive data does not always require the fastest recovery; conversely, publicly releasable data cannot necessarily tolerate arbitrary outages.

> **Lesson objective:** Identify consequences when a dataset cannot be used; distinguish availability impact from confidentiality and integrity; establish well-founded recovery requirements; select measures such as replicas, backups, access controls, retention, data minimization, and recovery testing without creating unnecessary copies.

## 1. What does data availability mean?

Across the three security properties commonly called the **CIA triad**:

| Property | Question | Incident example |
| --- | --- | --- |
| **Confidentiality** | Can unauthorized parties read the data? | Recipient addresses are exposed from logs. |
| **Integrity** | Has data been wrongly altered, corrupted, or falsified? | Order status is mistakenly flipped to “delivered.” |
| **Availability** | Can **authorized** users and systems access and use data when needed? | The shipping label service cannot read delivery addresses. |

The three properties are related but distinct. A datastore encrypted by ransomware can lose availability while also suffering integrity and confidentiality impact if data is exfiltrated. When assessing **availability impact**, focus on the **consequences of failing to serve legitimate needs**, while noting other CIA impacts for separate assessment.

Availability is more than “the server is still running”:

- **Accessible:** APIs, databases, encryption keys, networks, and service identities are functioning.
- **Timely:** Information arrives before business deadlines; tomorrow's report cannot substitute for data needed today to handle an incident.
- **Fresh enough:** A replica lagging by hours may be useless for real-time delivery dispatch.
- **Usable:** If critical fields are missing, schemas break compatibility, or legitimate users are blocked by permission errors, bytes may sit on disk yet remain unusable.
- **Recoverable:** When primary assets fail, copies, tools, keys, and recovery procedures must actually work.

A record **properly deleted per policy** because its purpose ended is not automatically an availability incident. An incident occurs when data **still validly needed** becomes unavailable, or when retention/deletion design prevents legitimate operations or obligations from being fulfilled.

## 2. Why assess availability impact by data and business context?

Consider two types of information in a store's database:

- **Published product images:** Publicly viewable, low confidentiality; yet losing image data on the website during peak hours can reduce revenue.
- **Delivery address records:** Require privacy protection; if inaccessible during a delivery shift, packing and shipping grind to a halt.

Protection requirements **cannot be inferred solely from a “sensitive” label**. You must examine **which processes need the data**, at what times, whether workarounds exist, and what consequences unfold as an outage persists.

Impacts when data is missing can include:

| Impact group | Consequences to evaluate | Example |
| --- | --- | --- |
| **Operations** | Inability to execute a critical step, accumulating backlog. | Unable to generate new shipping labels. |
| **Customers/users** | Service unusable, delayed transactions, or lost access opportunities. | Customers cannot track orders. |
| **Financial** | Lost revenue, manual processing costs, compensation under applicable commitments. | Dispatching deliveries manually using spreadsheets. |
| **Safety/human** | Unavailable data hinders emergency handling. | Emergency contact for someone needing assistance is inaccessible, where applicable. |
| **Legal/contractual** | Failure to meet applicable timelines or data access obligations. | Unable to produce required records in a valid process. |
| **Reputational** | Loss of trust due to repeated disruptions or slow responses. | Partners do not receive service status updates on time. |
| **Operations & incident response** | Loss of needed logs/audit trails slows verification and recovery. | Unable to look up error history to scope an incident. |

**Do not assume** outages across every group carry equal severity. Impact must be evaluated by **affected parties, scale, duration, timing, and temporary fallback capability**.

## 3. Distinguishing data classification from availability impact level

A classification model focused solely on **confidentiality** may be insufficient for backup or recovery decisions. Public information needs no concealment from the public, yet the document delivery system might be mission-critical. Conversely, confidential records archived for compliance may need strict access controls without requiring millisecond retrieval latency.

Multi-dimensional matrix example:

| Illustrative data asset | Confidentiality impact | Availability impact | Rationale |
| --- | --- | --- | --- |
| Public guidance docs central to incident handling | Low | Moderate or high depending on service | Not confidential, yet disruption impedes response. |
| Addresses for orders awaiting delivery | High | High during order-processing shifts | Needs both personal protection and timely availability. |
| Secrets used to decrypt operational data | Very high | Potentially very high | Losing key usability leaves data intact on disk yet unreadable. |
| Internal planning drafts not yet due for use | Moderate/high | Potentially low at present | Content needs protection, but immediate access is unnecessary. |
| Aggregated stats used only for quarterly reports | Potentially low | Depends on reporting deadline and rebuildability | Can be recomputed from source if source exists and time permits. |
| Change logs ensuring business correctness | Content-dependent | High if sole source for recovery | Losing logs may prevent reconciling occurred events. |

This is an **illustrative classification**, not a mandatory rule or conclusion for a concrete system. Organizations must define criteria and levels suited to their needs; the same asset can shift impact levels by **lifecycle stage, seasonality, or emergency timing**.

## 4. Unavailability modes to identify during inventory

Do not just check “does the database have a backup?” Unavailability incidents stem from many causes:

| Scenario | Mechanism | Could data still remain on disk? |
| --- | --- | --- |
| Service/database down | Infrastructure failure, buggy deployment, overload. | Yes; yet applications cannot reach it. |
| Denial-of-service attack or resource exhaustion | Capacity to serve valid requests is depleted. | Yes; yet responses miss deadlines. |
| Network or access misconfiguration | Service cannot connect to DB or partner. | Yes. |
| Lost decryption keys or auth failure | Cannot decrypt, or legitimate service accounts are blocked. | Yes; yet unusable. |
| Logic bug / accidental deletion | Needed data is overwritten or deleted. | Possibly no; or only in history/backups. |
| Replica lag, stale cache | Copy fails to keep pace with source data. | Yes; yet insufficiently fresh. |
| Backlogged queue, unprocessed DLQ | Events fail to reach consumers on time. | Yes; yet unprocessed. |
| Ransomware or sabotage | Data, keys, or backups encrypted or destroyed. | Bytes may remain yet are unusable. |
| Misconfigured deletion/retention | Job expires data before required cutoff. | May be lost from source; recovery depends on valid copies. |
| Restore failure | Backup unreadable or missing dependencies. | Backup exists yet cannot restore service. |

**Different failure modes require different safeguards:** a read replica helps if a machine dies, but may not save accidentally deleted data if the deletion replicates. Backups help against logic bugs, yet if stored under the same administrative permissions as production, an attacker can destroy both. Test against each failure mode rather than merely noting “HA enabled.”

## 5. Assessing impact severity: BIA and outage duration

**Business Impact Analysis (BIA)** identifies critical processes, data/system dependencies, time-varying impacts, and tolerable disruption levels. It informs recovery prioritization.

### Step 1 — Identify processes and data touchpoints

Do not start solely from hostnames. Ask which data the **“confirm order and deliver”** process depends on: inventory, orders, addresses, payment status, tracking IDs, service auth, reconciliation logs? Each group can have different priority levels.

### Step 2 — Specify concrete unavailability scenarios

Distinguish full DB unreadability, a locked table, unsynced fresh data, slow APIs, or missing fields. Different scenarios yield different impacts and recovery needs.

### Step 3 — Evaluate consequences over time

A simple framework:

| Unavailability duration | Assessment questions |
| --- | --- |
| First few minutes | Are transactions rejected, customer errors triggered, or key actions blocked? |
| After a short operational window | How does backlog build? Can manual processing or degraded mode take over? |
| Spanning a shift or day | Are customer/partner commitments breached, reconciliation lost, or compensating errors rising? |
| Beyond tolerance threshold | Which consequences become unacceptable under regulations, safety, or business obligations? |

Do not apply identical thresholds to every service. Thresholds must be set by **business/data owners** based on demonstrable impact.

### Step 4 — Evaluate substitutability

Can the data be rebuilt from another source? Is a sufficiently fresh copy available? Can a manual workflow sustain operations? Does switching to fallback expose extra personal data or weaken controls?

For example, staff might look up statuses directly from a shipping partner in an emergency; however, if doing so requires downloading a file of all addresses onto personal laptops, **new security risks** could outweigh the benefit.

### Step 5 — Assign impact levels against defined criteria

A **sample rubric**, which must be calibrated to organizational policy:

| Availability impact level | Typical consequences | Prioritization direction |
| --- | --- | --- |
| **Low** | Delays non-urgent work, rebuildable, causes no significant harm. | Recover under standard schedule. |
| **Moderate** | Disrupts one unit; workarounds exist at added time/effort cost. | Clear recovery targets and monitoring. |
| **High** | Major impact on core business/customers, backlog or obligations easily breached. | Prioritized recovery design, periodic drills, and alerting. |
| **Critical** | Likely severe harm to people, the organization, or essential obligations if prolonged. | Dedicated recovery coordination, isolated protection, drills, and tight monitoring. |

**Never** treat these tiers as legal risk standards or derive a fixed RTO from a label alone. Anchor each level to approved organizational thresholds and real scenarios.

## 6. Time objectives: MTD/MAO, RTO, RPO, and data freshness

Three terms are frequently confused:

| Term | Meaning | Illustrative example |
| --- | --- | --- |
| **MTD/MAO** (Maximum Tolerable Downtime / Maximum Acceptable Outage) | Maximum disruption window a business can endure before consequences become unacceptable, as defined by the organization. | Delivery ops determines it cannot wait longer than one processing shift. |
| **RTO** (Recovery Time Objective) | Target time from disruption until **service capability is restored at a defined level**. | Target recovering the shipping-label API within 30 minutes. |
| **RPO** (Recovery Point Objective) | Limit on **acceptable data loss measured in time** when recovering to a pre-incident point. | Avoid losing committed changes older than 5 minutes prior to the incident. |

Also consider:

- **Freshness/lag objective:** If replicas, warehouses, or caches remain online with delayed data, what maximum lag is acceptable?
- **Service level objective (SLO):** Success rate, latency, or uptime committed over an observation period. SLO is not another name for RTO.
- **Restore throughput:** Finishing a snapshot restore does not mean backlog clearing, event replay, or business consistency checks are done.
- **Dependencies:** A service's RTO must account for network links, encryption keys, identity systems, DNS, vendors, and other needed data.

**RTO and RPO are design targets**, not proof the system will meet them. Verification requires drills and measurement. Hourly backups do not prove a one-hour RPO if jobs fail, snapshots corrupt, or transactions were not durably committed.

### Distinguishing example

If a system is down for 20 minutes and then accessible again, yet the newest recoverable data is 2 hours old, downtime and potential data loss are **two separate issues**. Assessments must record both **access recovery** and **recoverable data point**.

## 7. End-to-end example: delivery operations data

**Hypothetical context:** An e-commerce app has services that confirm orders, read delivery addresses, and send needed details to a shipping carrier. Source data is also replicated to a read replica, cache, event broker, backups, and analytics.

### 7.1. Dependency map

```mermaid
flowchart LR
    U["Authorized staff/customers"] --> O["Order Service"]
    O --> DB[("Orders DB")]
    O --> A["Delivery Contact API"]
    A --> DB
    O --> Q["Order Event Broker"]
    Q --> S["Shipping Adapter"]
    S --> P["Shipping Carrier"]
    DB --> R[("Read Replica")]
    DB --> B[("Backup / Snapshot")]
    Q --> W[("Analytics Aggregate")]
    O --> L[("Operational Logs")]
    K["Identity + Key Management"] --> O
    K --> DB
```

Orders DB availability alone does not guarantee business continuity if **Identity/Key Management** or the link to the shipping carrier fails. Conversely, the analytics warehouse being down for 30 minutes might not block shipping directly if outside the order-processing path. Analyze **criticality by role in the workflow**.

### 7.2. Asset impact matrix

| Asset | When unavailable | Affected parties | Target direction |
| --- | --- | --- | --- |
| Active orders | Cannot confirm/check status or communicate accurately with shipping. | Buyers, warehouse, delivery team. | High priority; RTO/RPO set by BIA. |
| Delivery address and contact | Cannot create labels or handle delivery exceptions. | Warehouse and couriers. | Available during order processing, strict access control. |
| Summary reporting store | Dashboards temporarily stale; rebuildable. | Analytics team. | Evaluate reporting deadlines; usually not same tier as real-time order handling. |
| Operational logs | Harder to diagnose and reconcile errors, especially during major incidents. | SRE/support. | Needs sufficient diagnostic data and durability per purpose, without full PII. |
| Backups + restore tools/keys | Cannot recover if primary data is corrupted. | All dependent operations. | Independent protection and real restore drills. |
| Order info cache | Slower reads or stale state on cache failure; dependency varies by design. | Read APIs, staff, customers. | Define fallbacks, TTLs, and staleness avoidance. |

Ratings in the table are **directional**, not approved availability commitments.

### 7.3. Example recovery target specification

Suppose the business team identifies label creation as critical and **proposes**:

```yaml
business_process: shipment_creation
data_asset: active_orders
availability_impact: HIGH
failure_mode: "Unable to read active orders"
rto_target: "30m"
rpo_target: "5m"
freshness_target: "Shipment status data fresh enough for operational needs"
dependencies:
  - order_database
  - identity_service
  - decryption_keys
  - shipping_provider_link
owner: fulfillment_team
validation:
  - backup_restore_drill
  - failover_test
  - replay_reconciliation_test
approval_status: "proposed"
```

This is a **documentation example**, not YAML configuration that automatically enforces RTO/RPO. Values must be agreed upon across business owners, SRE, security, and stakeholders. `approval_status: proposed` distinguishes hypothetical targets from active operational commitments.

**Avoid:** “Because delivery addresses are sensitive, replicate them to every region and keep all copies forever.” Expanding replication can increase resilience yet simultaneously increases **places holding personal data**, control scope, and cost; design within clear bounds.

## 8. How data minimization affects availability

Data minimization can **improve recoverability** by stripping unnecessary data from primary paths, reducing components requiring sync, and shrinking restore volume. However, **flawed minimization** can remove information needed to deliver the service or reconcile after an incident.

| Minimization decision | Availability benefit | Risk if implemented without assessment |
| --- | --- | --- |
| Omit unnecessary fields | Less data to validate, protect, back up, and sync. | Accidentally dropping fields needed for transactions, verification, or recovery. |
| Purpose-scoped API/event projections | Smaller payloads; consumers less coupled to huge schemas. | Missing reference keys, versions, or states needed for accurate processing. |
| Use aggregated statistics | Shrinks analytics warehouse size and rebuild time. | Unable to investigate details if detail was an unrecorded valid purpose. |
| Process transiently then delete | Reduces backlog, copies, and exposure scope. | Premature deletion destroys data needed for rollback/reconciliation/retention obligations. |
| TTLs on caches, queues, and logs | Reduces unnecessary backlog, storage, and recovery pressure. | TTL shorter than retry/investigation window causes incomplete recovery. |
| Back up only datasets needed for recovery | Narrows volume and restore privileges. | Omitting metadata, keys/mappings, configs, or essential dependencies. |
| Synthetic/fake data in testing | Avoids extra PII copies; lowers risk in weaker environments. | Test suites miss distribution, compatibility, or real restore bugs if under-designed. |

### Optimize for **recoverable value**, not minimum bytes

The core question is not “how to delete the most?” but:

1. **Which fields/records are truly required to complete operations normally and during recovery?**
2. **Can that data be regenerated from another protected source, and how long does that take?**
3. **Which fields serve only historical or audit purposes and can be stored separately with tighter access?**
4. **Can recovery rely on minimal state + an appropriate event log rather than multiple full copies?**
5. **Does the design still satisfy retention, deletion, and applicable obligations?**

For example, an “order delivered” event for a dashboard might only need order ID, status, and timestamp. Yet a **replay** flow needs an `event_id` or ordering metadata to handle duplicates and sequencing. Do not strip recovery metadata just because it does not appear on screen.

## 9. Backups, replication, and restores: different purposes

| Mechanism | Primarily supports | Does NOT automatically solve |
| --- | --- | --- |
| **High availability / failover** | Keeping service running when a node/zone fails. | Logical accidental deletions, app bugs, or cluster-wide attacks. |
| **Replica** | Scaling reads, reducing single-node reliance. | Accidental deletes or bad writes can replicate; sync lag still occurs. |
| **Backup / point-in-time recovery** | Recovering to a saved pre-error/pre-sabotage state within system capability. | Does not guarantee zero data loss, RTO, or working restores if untested. |
| **Archive** | Storing long-term or infrequently accessed data. | Does not inherently serve fast online queries; retrieval can be slow. |
| **Event replay** | Rebuilding state from event history if complete and accurate. | Does not replace trusted event sources, idempotency, ordering, or consistency checks. |
| **Cache** | Lowering latency and source load, sometimes aiding temporary reads. | Should not be the sole copy of durable data. |
| **Offline/isolated recovery copy** | Survivability when primary systems are compromised. | Still needs protection, restore testing, and retention/access governance. |

A practical strategy often combines mechanisms, yet every additional copy must be recorded in the **data inventory/data map** with an **owner, location, sensitivity label, permissions, retention period, purpose, and deletion path**.

### When copies increase security risk

To achieve high availability, organizations may store data across regions, accounts, or providers. This can improve resilience against regional outages while simultaneously creating:

- More places where permissions and keys must be managed.
- More locations holding personal data, sometimes across jurisdictions.
- Historical snapshots containing data already deleted from production.
- Risk of out-of-purpose access from recovery or test environments.
- Possibility of resurrecting old records during rollback.

Therefore, backups are no excuse to abandon minimization. Define the **required recovery dataset scope and tiers**, restrict restore privileges, protect keys, set retention, and design how changes/deletions are reapplied after recovery.

## 10. Designing availability across the data lifecycle

Availability impact assessment belongs in **every stage**, not solely while data is active.

| Stage | Availability need | Protection question |
| --- | --- | --- |
| **Collection** | Receive data on time without losing valid transactions. | Are there safe queues or retries? Are duplicates prevented? |
| **Processing** | Access enough info to complete the task. | Are there hidden dependencies like identity APIs or key vaults? |
| **Active storage** | Read/write per SLO and granted permissions. | How are replication, zone loss, capacity, and failover tested? |
| **Sharing/sync** | Deliver right fields to right recipients on time. | How are lag, retries, DLQs, contracts, and reconciliation handled when a recipient is down? |
| **Analytics** | Supply data fresh enough for reporting deadlines. | Can it be rebuilt from source after an outage? Must detail be retained? |
| **Backup/archive** | Recoverable when legitimate purpose requires. | Are backups intact, with keys/schemas, retention, and restore permissions? |
| **Expiry/deletion** | Stop using data whose purpose ended. | Does deletion avoid breaking data still validly needed? |
| **Restore/replay** | Recover needed data without resurrecting deleted info. | How are tombstones, permission changes, consent, and new policies reapplied? |

**Do not retain data forever to “guarantee availability.”** Data past its purpose with no retention obligation must be handled per policy; if part of it must be retained to prove transactions or support valid investigations, keep only the justified portion with restricted access rather than across every copy.

## 11. Key technical controls

### 11.1. Reducing single points of failure

Critical components such as databases, service discovery, DNS, identity, decryption keys, and storage must be examined across the **full dependency path**. Duplicating a database does not eliminate a single point of failure if both copies rely on a single key vault lacking a recovery plan.

### 11.2. Fallbacks and graceful degradation

If the product recommendation service is unavailable, the page can still render the approved catalog. If a detailed dashboard fails, display a status notice or metrics verified to be fresh enough.

Never fall back to **unapproved sensitive data**, overly stale snapshots causing bad decisions, or widening read permissions to “keep the system running.” Set clear boundaries: which features may degrade, maximum allowable data age, and when to halt operations rather than return wrong information.

### 11.3. Bounded retries, idempotency, and backlog handling

When networks or partners are unavailable:

- Retry with bounds and **exponential backoff** to avoid amplifying load.
- Use `event_id` or suitable keys so consumers reprocess without creating duplicate orders or unwanted notifications.
- Monitor **queue lag**, oldest pending message age, DLQs, and reconciliation tasks.
- Implement circuit-breaking/shedding when safe processing cannot be guaranteed.
- Design **how to recover once the downstream comes back**, not merely how to enqueue.

Do not set arbitrary short queue TTLs if transactions still need processing after an outage; equally, do not retain PII-bearing events indefinitely simply for lack of a replay tool.

### 11.4. Access control and protecting recovery channels

Backups and decryption keys are highly sensitive. Users authorized to read operational data do not necessarily need permission to **download entire backups**. Backup deletion and production administration privileges should be separated and monitored per policy to reduce simultaneous sabotage risks.

Restrict privileged accounts, maintain audit trails usable during incidents, and protect independent recovery paths appropriately. The goal is sufficient recoverability **without creating overly broad data access**.

### 11.5. Recoverability must be tested

A plan on paper does not prove RTO/RPO compliance. Tests should cover **real restore execution**, data verification, dependency startup, connectivity recovery, and backlog draining. Time each phase to find bottlenecks.

Do not use production copies containing personal data in test environments by default; procedures can be tested with representative synthetic datasets, using isolated controlled environments when validating real recovery accuracy.

## 12. Recovery drills and handling deleted data

An availability drill must verify both **consistency** and **privacy** once service resumes.

```mermaid
sequenceDiagram
    participant SRE as SRE/Incident commander
    participant Owner as Data owner
    participant Backup as Backup/Restore
    participant DB as Restored database
    participant Events as Deletion/change ledger
    participant App as Application/API
    SRE->>Owner: Identify dataset, purpose, and recovery point
    SRE->>Backup: Verify copy, permissions, and keys
    Backup-->>DB: Restore data to selected point
    SRE->>Events: Fetch changes/deletions after recovery point
    Events-->>DB: Reapply changes via consistent workflow
    Owner->>DB: Verify state and data requiring restriction/deletion
    SRE->>App: Test access, order processing, and reconciliation
    App-->>SRE: Test results and remaining backlog
    SRE->>Owner: Record actual RTO/RPO and discrepancies to fix
```

This diagram is conceptual; a **deletion/change ledger** or tombstone mechanism must be designed upfront, reliable, and protected as needed. Do not keep every personal detail in the ledger indefinitely just for restore convenience. When handling data required to be retained under applicable obligations, clearly distinguish **what must be kept** from **what may no longer be used**.

### Post-restore verification steps

1. **Is restored data usable?** Are schemas, indexes, app versions, encryption, keys, permissions, and dependencies compatible?
2. **Were valid transactions lost?** Reconcile orders, payments/shipments, or trusted source data via valid mechanisms.
3. **Did deleted records reappear?** Check deletion statuses, preference/consent changes, or access restrictions post-snapshot.
4. **Were tasks duplicated?** Check retries/replays and idempotency.
5. **Are secondary copies synced?** Caches, search indexes, warehouses, queues, partners, and operational logs.
6. **Were RTO/RPO and quality met?** Account for testing, reconciliation, and safely returning business flows to service.

If recovery exposes a distinct legal/privacy issue, log the issue and assign an owner. **Do not return unverified restored data to live service merely to hit a time target.**

## 13. Example of quantifying impact and separating backlog from data loss

Suppose a service averages **100 label-creation requests per minute**. If the label API stops for **20 minutes**, affected workload could be roughly **2,000 requests**, *assuming steady traffic, no fallback, and all requests arriving during the outage*.

However, do not conclude “2,000 orders lost” from that figure alone:

- If requests were rejected and clients safely retried, those may be **delayed transactions**, not lost data.
- If requests were **durably persisted in a queue**, they may represent backlog to drain once service recovers.
- If the API returned success without durably saving transactions, **actual data loss** may have occurred, requiring reconciliation.
- If some requests were recreated without idempotency, **duplicate orders** may arise, impacting integrity.
- If backlog misses shipping cutoffs, business impact may exceed what outage minutes suggest.

Similarly, a **5-minute RPO** does not guarantee losing exactly 5 minutes of data: it is a **target bound** to be verified against recovery methods and actual incident timing.

A sample impact record:

```yaml
incident_scenario: shipment_api_unavailable
asset: active_order_data
business_process: shipment_creation
failure_duration_observed: "20m"
incoming_rate_estimate: "100 requests/min"
estimated_affected_requests: 2000
confirmed_lost_records: "not_determined"
confirmed_backlog: "requires_queue_and_client_evidence"
impact_dimensions:
  - customer_delay
  - operations_backlog
  - reconciliation_work
rto_target: "Per approved target"
rpo_target: "Per approved target"
next_actions:
  - "Reconcile queues and confirmed orders"
  - "Check retry/idempotency"
  - "Measure actual recovery time"
```

Use values like `not_determined` when data is lacking, avoiding conflating affected requests with confirmed losses.

## 14. Recording availability impact in data inventory and data maps

BIA results should feed back into data design to become actionable. Beyond confidentiality labels and owners, records can include:

| Field | Meaning |
| --- | --- |
| `data_asset_id` | Specific dataset, avoiding generic whole-server assessments. |
| `business_processes` | Processes and operations depending on the data. |
| `data_owner` / `technical_owner` | Who determines impact and who implements protection. |
| `availability_impact` | Impact level and rationale per organizational criteria. |
| `failure_scenarios` | Evaluated unavailability modes. |
| `dependency_map` | Related databases, network, auth, keys, queues, partners, and backups. |
| `rto_target`, `rpo_target` | Proposed/approved targets along with status. |
| `freshness_requirement` | Maximum acceptable lag in copies/reporting tools. |
| `recovery_strategy` | Replicas, snapshots, replay, manual fallback, reconciliation. |
| `data_classification` | Separate sensitivity label; not derived directly from availability. |
| `minimization_and_retention` | Which data is kept, where, and for how long for recovery. |
| `validation_evidence` | Drill links, restore results, owner sign-off, assessment date. |

### Integrated metadata example

```yaml
asset_id: active_order_data
business_processes: [checkout, shipment_creation]
classification:
  confidentiality: "personal_and_internal"
  availability_impact: "HIGH"
impact_rationale: "Disrupts shipping label creation and warehouse dispatch"
data_owner: fulfillment_team
technical_owner: order_platform_team
availability:
  rto_target: "30m"
  rpo_target: "5m"
  approval_state: "proposed"
  critical_dependencies:
    - orders_db
    - identity
    - key_management
    - outbound_shipment_connectivity
recovery:
  strategy: "Replica + backup restore + event reconciliation"
  last_drill: "not_yet_verified"
minimization:
  shipment_payload: "Only info needed for shipping carrier"
  logs: "Diagnostic metadata only; no default body logging"
retention:
  active_orders: "Per transaction needs and policy"
  backups: "Per approved backup lifecycle"
review_triggers:
  - new_data_copy
  - rto_rpo_change
  - schema_or_retention_change
  - recovery_test_failure
```

The YAML is a **design metadata template**, not self-enforcing protection configuration. Targets, labels, and strategies must be approved and measured against live systems.

## 15. Post-implementation measurement and verification

Do not rely on a single “database uptime” metric. Measure against user needs and data usability:

| Metric/SLI | Question | Suggested measurement |
| --- | --- | --- |
| **Good-request success rate** | Can authorized users complete actions needing data? | Successful tasks / valid tasks in window, clearly defining exclusions. |
| **Percentile latency** | Is it fast enough for data-dependent flows? | p95/p99 across key APIs, especially during failover. |
| **Data freshness/replication lag** | Are copies fresh enough to use? | Update/receipt time delta or pipeline checkpoints. |
| **Queue age and backlog** | How long is data waiting to be processed? | Oldest event age, queued message count, DLQ size. |
| **Restore success** | Do backups actually restore? | Drill success rate and details; verify data usability. |
| **Actual recovery time** | Did real recovery meet targets? | Time from incident start to business tasks returning to defined baseline. |
| **Actual recovery point** | How far before the incident is the recovered data point? | Compare checkpoints and verified durable transactions. |
| **Data loss/duplicate count** | Were transactions lost or double-processed? | Reconcile transaction IDs, independent sources, and appropriate logs. |
| **Deletion reapplication after restore** | Was data requiring deletion restored against policy? | Test tombstones, usage restrictions, and index/cache data. |
| **Recovery access audit** | Are restore and export privileges abused? | Audit privileged actions and permission changes. |

**Measurement note:** A request failing due to bad input is not an availability incident; an API returning HTTP 200 with stale state can still **fail business requirements**. SLI definitions must reflect real outcomes, not merely HTTP codes or process liveness.

Metrics need thresholds, owners, measurement sources, and response playbooks. A high SLO does not solve the **inability to recover accurate data** after logic bugs; therefore combine availability monitoring with recovery drills.

## 16. Anti-patterns to avoid

**“Public data has low availability impact.”** False. Public pages with safety guidance, incident updates, or services serving millions may need high availability.

**“Confidential data always needs the shortest RTO.”** Confidentiality and availability are different dimensions. Highly sensitive records in an archive may need stronger access protection rather than sub-second retrieval, absent other obligations.

**“Having a replica makes us safe from accidental deletion.”** Replication usually copies logic errors too. Backups/point-in-time recovery and reconciliation processes are needed.

**“Backup completed means recovery works.”** Does not prove readability, keys/schemas, app compatibility, restore duration, or backlog handling. Test it.

**“To recover fast, keep all data forever.”** Violates minimization/retention goals, increases PII copies and cost. Keep **sufficient justified data** for recovery objectives, not everything forever.

**“30-minute RTO means every incident ends in 30 minutes.”** RTO is a **target**, not a real-world guarantee. Coverage and tolerances must be stated in measurement scenarios.

**“Once backup restore finishes, serve traffic immediately.”** May replay deleted data, duplicate transactions, or break schema compatibility. Verify, reconcile, and reapply deletion/permission states as designed.

**“Logs are only for debugging, unrelated to availability.”** Missing monitoring and audit metadata prolongs incident resolution; yet logging full PII for easy debugging expands exposure risk. Keep minimal logs sufficient for diagnostics.

**“Availability targets require replicating to any region.”** Storage location bounds, personal data protection, cross-border sharing, and governance rights still apply under applicable policy/law.

## 17. Availability impact assessment checklist before design approval

- [ ] Accurately identified **data assets**, owners, and using processes.
- [ ] Described unavailability scenarios: outages, permission/key failures, accidental deletes, corruption, lag, and failed restores.
- [ ] Evaluated impact across **time, scale, users, finances, obligations, and temporary operations**.
- [ ] **Availability impact** label determined separately from confidentiality/integrity.
- [ ] **RTO, RPO, and data freshness** targets defined with explicit approvers and status.
- [ ] Dependency map covers DB, queues, identity, key management, network, partners, logs, backups.
- [ ] Recovery/redundancy options selected and tested for suitability against each failure mode.
- [ ] Data minimization assessed so information needed for transactions/restores is not dropped by mistake.
- [ ] Every replica, snapshot, archive, log, cache, DLQ, and test copy has an owner, label, permissions, retention, and deletion path.
- [ ] Recovery plan avoids resurrecting deleted data or overriding changed preferences against policy.
- [ ] Restore tested, data verified, and actual RTO/RPO measured; untested items marked “unverified.”
- [ ] User-aligned KPIs/SLIs and threshold breach actions defined.
- [ ] Reassessment mechanism exists when schemas, sources, flows, business needs, retention, infrastructure, or vendors change.

## 18. Practical exercise: classifying and selecting recovery measures

**Scenario:** A commerce system holds four datasets:

1. **Public Catalog**: product names, published prices, and descriptions; used by the website to take orders.
2. **Active Orders**: order status, delivery address, confirmed payment.
3. **Quarterly Summary Reports**: monthly order counts, recomputable from transactions still having valid retention basis.
4. **Backups and decryption keys**: used to recover transaction data during incidents.

Infrastructure includes one read replica, daily backups, an order-status event queue, and operational logs. The product team proposes **the same availability tier for all**, keeping full event payloads in backups indefinitely, and allowing staging to restore production for testing.

**Requirements:**

1. Rank availability impact levels **using self-defined criteria**, stating rationale and business periods that alter severity. Clearly distinguish confidentiality labels.
2. Identify scenarios that a replica **does not solve** versus scenarios backups can support.
3. Propose the minimum data to retain in status events and info needed for replay/reconciliation.
4. Design **proposed** RTO/RPO targets for at least one process; state evidence needed to accept the targets.
5. Design a restore testing plan that does not copy real personal data to staging by default.
6. Explain how to handle records deleted prior to restoring an older backup.

### Solution hints

- Public Catalog has low confidentiality impact yet can carry high availability impact during shopping hours. Active Orders usually need high availability during delivery shifts and are sensitive. Quarterly reports can recover more slowly if still recomputable and not yet due. Backups and decryption keys are **essential dependencies**; losing access to them can cause recovery to fail.
- Read replicas do not automatically protect against replicated accidental deletions, widespread destructive encryption, or application logic bugs. Backups need independent storage, protection, and restore testing.
- Status events can include `event_id`, `order_id`, status, timestamp, and version/sequence if needed for reprocessing; they **do not** need names, phone numbers, or addresses by default in every event. Consumers needing details should query via controlled APIs.
- RTO/RPO must rest on a BIA and be tested using realistic scenarios; measure API recovery, backlog clearing, data point, and consistency—not just server boot time.
- Routine tests use synthetic data; exceptional cases genuinely needing real data to test specific conditions must pass controlled review, field/row minimization, and time limits.
- Post-restore, use a trusted change/deletion ledger or equivalent process to reapply states per policy, reconcile source data, and return the system to service only after verification.

**Self-assessment criteria:** Submissions should explain why **sensitivity differs from unavailability impact**, why **replicas differ from backups**, and how **minimization + retention + restore** coexist without losing validly needed data or resurrecting data that had to be deleted.

**Conclusion:** Availability impact is the consequence when authorized people or systems **cannot use needed data at the right time**. Accurate assessment requires looking at business processes, dependencies, timing, and recoverability; use results to set targets and controls. With fully classified and inventoried data, organizations can build resilience **while upholding minimization, copy protection, and data lifecycle principles**.
