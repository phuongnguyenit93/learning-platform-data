# Location data: Classifying and Minimizing Location Data

## Learning Objectives

After this lesson, learners can:

1. Identify **location data** in many forms: addresses, coordinates, grid cells/areas, network signals, inferred locations, and movement histories.
2. Distinguish **precise location**, **approximate location**, **semantic location**, **temporal location series**, and **derived location sets**, rather than treating every latitude/longitude field identically.
3. Explain the security and privacy impact of location data, especially the ability to infer home, workplace, routines, and re-identify individuals by combining sources.
4. Determine the location data **genuinely needed for each purpose**, limiting precision, collection frequency, timeframe, record volume, and recipients.
5. Design **classification, labeling, access control, masking/coarsening, sharing, retention, and deletion** for location data across APIs, databases, events, logs, backups, and test environments.
6. Test protection requirements using delivery, nearest-pickup-point lookup, regional reporting, and device-based location usage scenarios.

> **Principle:** Systems should not collect precise GPS coordinates and continuous history simply because a feature "needs to know location." First define **what level of location the output needs, when, and for whom**.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, Location data belongs to **Data Categories**. It requires careful attention during inventorying, sensitivity labeling, purpose definition, sharing, masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle.

## 1. What is location data?

**Location data** is information that describes or enables inferring **the spatial position of a person, device, vehicle, order, asset, or event**, typically accompanied by a timestamp and accuracy level.

Location data is not limited to latitude and longitude. Delivery addresses, area codes, nearest-pickup lookup results, network signals, or timestamped point sequences can all contain or reveal location.

### 1.1. Common Forms of Location Data

| Form | Examples | Granularity and Risks to Evaluate |
|---|---|---|
| **Textual address** | Street number, street, ward, city | Can pinpoint residence or delivery destination |
| **Geographic coordinates** | Latitude, longitude | Sensitivity depends on precision, timestamp, and linkage to a person |
| **Administrative area** | Province, city, district | Less granular, though rare areas can still hint at individuals |
| **Spatial grid/code** | Grid cell, geohash, zone code | Not inherently anonymous; resolution and auxiliary data affect risk |
| **Network-based location** | IP, Wi-Fi, cell tower, Bluetooth signals | Inferred location varies in reliability; can track devices |
| **Semantic location** | "Home," "workplace," "pickup point" | Can be sensitive even without exact coordinates |
| **Movement trails** | Minute-by-minute locations | Can expose schedules, habits, relationships, or sensitive places |
| **Inferred location** | "Usually in area X at night" | Derived data that can be highly sensitive |
| **Asset/order location** | Delivery drop-off spot, current vehicle position | Still carries personal impact if linked to recipients or staff |
| **Regional reports** | Order counts per district and week | Lower risk potential; examine small groups and source joins |

Technical field names alone cannot determine whether data is **personal data** under applicable rules. Evaluate identifiability or linkability to an individual, context, and definitions in the applicable framework.

### 1.2. A Single Point Is Not the Whole Context

A location record may contain:

| Component | Technical Example | Role and Considerations |
|---|---|---|
| Position | `latitude`, `longitude`, or `administrative_area` | Spatial description, either precise or approximate |
| Time | `observed_at` | Binds location to a timestamp, enabling movement inference |
| Accuracy | `accuracy_meters` | Estimated error from the source; does not guarantee true location falls strictly inside the radius |
| Source | GPS, network, user-entered, derived | Determines interpretation and reliability |
| Linkage identifier | `device_id`, `account_id`, `order_id` | Can turn isolated points into personal history |
| Purpose | `delivery`, `nearby_search`, `analytics` | Basis for assessing necessity |
| Lifespan | `expires_at`, `retention_policy_id` | Governs how long data persists |
| Access rights | `purpose`/`recipient`/`operation` | Limits who sees it and at what granularity |

**Technical accuracy** and **privacy sensitivity** are not the same. An approximate location can become sensitive if collected hundreds of times per day and linked to the same person.

## 2. Why Does Location Data Require Separate Evaluation?

Location data can reveal far more than the answer to "where?" Combined with timestamps, event sequences, and linkage paths, it enables inferences far beyond the stated purpose.

### 2.1. Risks from a Single Location

A coordinate or address can tie to a home, delivery point, or live presence. If given to someone without a business need, the recipient can:

- Identify where someone lives or currently is.
- Correlate that information with other records to identify a person.
- Access information about a private place the subject did not expect to share.
- Use the data out of scope: advertising, tracking, harassment, or other actions.

Not all coordinates share equal sensitivity: a public warehouse's coordinates carry far less personal impact than the location of someone needing special protection. **Context determines severity.**

### 2.2. Risks from Multiple Points Over Time

A sequence of locations can reveal:

1. Areas frequently visited at night, hinting at a home.
2. Locations frequented during business hours, hinting at a workplace.
3. Travel schedules, routines, and periods away from home.
4. Visited venues and relationships inferable from them.
5. Correlation potential against public records or external provider datasets.

This does not mean every inference is accurate. **Erroneous inferences** also cause impact: systems may draw false conclusions about a person and use them to make decisions or classify them.

### 2.3. Combining Sources Increases Re-identification Risk

Suppose dataset A contains only timestamped locations and a pseudonym, while dataset B holds order events and delivery times. Joining both allows the organization to link the pseudonym to a specific customer.

Therefore:

- Stripping names and emails **does not automatically make movement trajectories anonymous**.
- Using device IDs or pseudonyms still requires evaluating linkability.
- Rounded coordinates can still reveal private zones across multiple samples.
- Small-group statistics or rare movement patterns can expose individuals.

De-identification measures must be evaluated across **the entire dataset and recipient context**, not column by column in isolation.

## 3. Contextual Classification of Location Data

**Location data** is a **data category**. It is not a uniform classification level across all systems.

An organization may use an illustrative taxonomy such as PUBLIC, INTERNAL, CONFIDENTIAL, and HIGHLY_SENSITIVE/RESTRICTED. Names and tiers depend on organizational policy, not a mandatory legal standard.

### 3.1. Illustrative Assessment Examples

| Data Asset | Classification to Consider | Assessment Rationale |
|---|---|---|
| Coordinates of a published retail store | Can be PUBLIC after approval | Business venue; contains no unexpected personal data |
| Report of delivery counts by city | Can be INTERNAL or appropriate tier | May contain business info; check small groups |
| Delivery address tied to order ID and recipient | Typically CONFIDENTIAL or higher by context | Identifies residence and delivery channel |
| Live location of on-duty staff | Assess high protection by impact | Enables individual tracking, especially if widely shared |
| Detailed multi-month GPS history of a person | Can be HIGHLY_SENSITIVE per taxonomy and risk | Allows inferring habits and private places |
| Location of person under special protection | May require very high protection | Disclosure could cause severe safety consequences |
| Order zone codes without IDs in a large aggregate set | Re-evaluate for derived data | Check linkage risk against other sources |
| Single IP address in logs | Depends on context, co-occurring data, and rules | Inferred location may be imprecise, yet remains linkable |

Avoid blanket rules like **"GPS = RESTRICTED, city = PUBLIC"** for every case. A city column can still be sensitive if tied to a special profile or combined with a tiny group.

### 3.2. Classification Differs from Data Necessity

Suppose a report only needs order counts by district. Exact addresses remain protected as CONFIDENTIAL in the delivery system, whereas for the report:

- Plaintext address: **NOT_NECESSARY** at the output.
- District code or derived zone: **REQUIRED/CONDITIONAL** depending on reporting needs.
- Evaluated aggregate set: may carry its **own classification**, depending on risk and content.

Sensitivity indicates **how to protect**; necessity indicates **whether processing is needed**. Even low-sensitivity fields must be excluded from a flow if unnecessary.

### 3.3. Classification When Data Transforms

Example pipeline: shipping address -> zone code -> weekly orders by zone.

- **Source address:** retains classification based on identification risk and delivery purpose.
- **Zone code tied to each `order_id`:** remains linkable back to an individual; does not automatically become PUBLIC.
- **Regional aggregate metrics:** can reduce risk, yet requires checking group sizes, rare entries, external joins, and release rules.

Labels on derived data require **review**, never automatic downgrading merely because a geohash, rounding, or aggregation function ran.

## 4. Processing Purpose Determines What Location Is Truly Needed

The most important question when proposing location collection is:

> **What granularity of "where" does the feature need to answer, for whom, and over what timeframe?**

### 4.1. Purpose-Based Necessity Matrix

| Purpose | Desired Output | Location Data Potentially Needed | Data Typically Unnecessary |
|---|---|---|---|
| **Physical delivery** | Deliver parcel to chosen destination | Detailed delivery address; pickup coordinates if chosen | Continuous customer device GPS, movement history |
| **Find nearest pickup points** | List of pickup spots within radius | Current position or user-entered area, within search session only | Long-term location history, background tracking |
| **Regional weather lookup** | Forecast for user's chosen area | City/region or approximate location | Home address and user identity if unneeded |
| **Delivery route planning** | Optimal route for active order stops | Order stop locations and required traffic data | Tracking customer GPS outside orders |
| **Active delivery vehicle tracking** | Movement status during assigned shift | Vehicle/task location during delivery window | Off-shift personal location or indefinite history |
| **Regional order reporting** | Counts by zone and period | Zone code, period, aggregated counts | Per-person addresses and trajectories in output |
| **Fraud prevention** | Detecting defined anomalous signals | May need location/region indicators within narrow scope and rules | Collecting exact continuous location from everyone by default |
| **Location-based marketing** | Reaching audiences matching criteria | Must assess purpose, legal conditions, and minimal data | Reusing delivery addresses for campaigns without assessment |
| **Emergency response coordination** | Locating individuals needing task-scoped help | May need exact location under permitted conditions | Sharing all location lists with all recipients |

This table shows **evaluation direction**, not blanket permission under any legal regime. Even a valid business purpose requires verifying processing conditions and protections.

### 4.2. Precise Location Must Be Justified

If an app only displays city weather, requesting meter-level coordinates and background tracking typically exceeds stated needs.

Solutions include:

- Letting users **enter a city name**.
- Requesting **approximate location** only during the session if quick lookup is helpful.
- Translating coordinates into a region inside a controlled processing zone, then discarding the raw source.
- Storing no history when the feature does not need it.

If a feature genuinely needs precise location, restrict **when it is collected**, **who can see it**, **where it is sent**, and **how long it is kept**.

## 5. Collecting Location: Intentional, Contextual, and Only When Needed

### 5.1. Direct User Input

User-entered addresses can be appropriate for delivery. Still:

- Require an address only when `fulfillment_method` needs a delivery destination.
- Offer pickup points or alternatives where business logic allows.
- Avoid auto-suggesting or retaining detailed addresses beyond stated purposes.
- Constrain free-text note fields that can hold unexpected sensitive details.
- Evaluate whether a default address needs saving for reuse or only for the current order.

A user entering a shipping address **does not imply consent** for continuous device location tracking.

### 5.2. Collecting from Sensors or OS APIs

Mobile apps can read location from OS APIs per user permissions and settings. Distinguish:

- **OS/browser permission:** technical capability for the app to access location.
- **Purpose/processing conditions:** basis and scope for using data once obtained.
- **Organizational policy:** who may receive, use, store, export, and delete data.

**Granting OS location permission does not automatically authorize every processing purpose.** Conversely, having a valid processing basis does not allow bypassing platform permissions and settings.

### 5.3. Foreground vs. Background Location

| Collection Mode | Potentially Suitable Scenario | Checks Required |
|---|---|---|
| One-time on "Find near me" click | Nearest pickup lookup | Is storage needed, accuracy level, fallback on denial |
| While an active transport task runs | Tracking delivery vehicle for fulfillment | Shift/task scope, viewer permissions, stop on completion |
| Periodically while feature is open | Features genuinely needing continuous updates | Frequency, retention cap, purpose, recipients |
| Background collection when feature is unused | Broad monitoring activities | Strict assessment of necessity, authority, and impact |
| Manual area/address entry | Users declining location permissions | Does the feature work via the low-data alternative? |

Never assume that because hardware supports high precision, the backend must fetch maximum precision.

### 5.4. Handling Denied or Revoked Permissions

Design flows explicitly:

1. Without permission, offer a **lower-data alternative** if feasible, such as manual region selection.
2. Avoid nagging permission loops or requests unrelated to active features.
3. When a user revokes permission, halt **subsequent collection** appropriately.
4. Previously collected data may require handling under separate rules, bases, and retention/deletion policies; **revoking an OS permission does not automatically erase existing copies**.
5. Synchronize permission changes with collection pipelines so background jobs do not keep polling outside design.

## 6. Accuracy, Precision, and Derived Location Data

### 6.1. Easily Confused Concepts

- **Accuracy:** how close an estimate is to true physical position.
- **Precision / representational resolution:** how finely the value is expressed.
- **Uncertainty:** margin of error or confidence interval of a measurement/inference.
- **Granularity:** spatial/temporal unit size, e.g., district, grid cell, GPS point, or per-minute.
- **Freshness:** when the position was measured; stale locations may not reflect current presence.

Many decimal places in coordinates **do not guarantee high real-world accuracy**. Nor should `accuracy_meters` be assumed to be a hard boundary containing true position; interpretation depends on APIs and measurement methods.

### 6.2. Reducing Precision / Coarsening

Approaches may include:

1. Using **city/province** instead of coordinates.
2. Converting to **zone codes** or **grid cells** at suitable resolution.
3. Rounding coordinates per policy; examine boundary effects.
4. Replacing coordinates with a **yes/no service-area flag**.
5. Replacing detailed trajectories with **aggregate metrics**.
6. Retaining only the **endpoint** for a task when step-by-step history is unneeded.

**Warning:** rounding, geohashes, and grid cells do not guarantee anonymity. In sparsely populated areas, dense histories, or when recipients hold auxiliary data, sequences of grid cells can still re-identify people.

### 6.3. Do Not Coarsen Beyond Purpose Integrity

If delivery requires a specific street/door number, storing only the city fails the task. Minimization does not mean maximally coarsening everything; it means **choosing the minimal granularity that still delivers accurate, safe, and valid outcomes**.

Measure:

- Task failure rates when reducing granularity.
- Acceptable positional tolerance per feature.
- Privacy risk reduction achieved.
- Likelihood recipients can infer precise positions from supplied outputs.

## 7. Reference Architecture: From Device to Services and Recipients

Suppose an e-commerce app supports **finding the nearest pickup point** and **home delivery**. These features serve distinct purposes and do not inherently require shared location data.

~~~mermaid
flowchart LR
    U["User"] -->|"Choose area or grant search-time location"| APP["Web/Mobile App"]
    subgraph PROD["Controlled application zone"]
        APP --> API["API Gateway"]
        API --> NEAR["Nearby Pickup Service"]
        API --> ORDER["Order Service"]
        ORDER --> DB[("Orders Database")]
        ORDER --> FUL["Fulfillment Integration"]
        API --> LOG[("Filtered Logs/Traces")]
        ORDER --> AGG["Reporting Aggregator"]
    end
    NEAR -->|"Only suitable pickup point results"| APP
    FUL -->|"Assigned order address"| SHIP["Delivery Partner"]
    AGG -->|"Reviewed regional reports"| BI[("Analytics/BI")]
    DB -->|"Policy-based backup"| BACK[("Backup Storage")]
    GEN["Synthetic Test Generator"] --> TEST[("Non-production Test")]
~~~

This diagram is an architectural example, **not proof that controls are enforced**. When building a real system map, verify API contracts, event schemas, database access, log/backup policies, and recipient flows.

### 7.1. Nearest Pickup Lookup Flow

Purpose: user wants to view pickup locations near a selected area.

- May send **approximate session-only location** or a manually entered area.
- Service returns a **list of pickup points** and display info.
- Do not write GPS to the user profile or forward it to analytics by default.
- If diagnostic logging is needed, avoid logging exact coordinates and linked IDs without specific justification.
- Review caching and TTL for ephemeral location inputs.

### 7.2. Home Delivery Flow

Purpose: deliver an order to the buyer-confirmed destination.

- Potentially needed data: order ID, delivery address, relevant delivery instructions, contact channel when needed.
- Only the partner assigned to that exact order receives the needed payload.
- Do not forward device GPS history or full purchase history simply by reusing a broad DTO.
- Restrict retention and recipient scope per policy, contract, and obligations.
- After completion, evaluate whether data still needs retention for another defined purpose.

### 7.3. Regional Reporting Flow

Purpose: count orders by district/week.

- Derive `delivery_zone` inside an authorized processing boundary.
- BI receives only zone, period, and aggregated counts.
- Exclude verbatim addresses and customer IDs from counting datasets.
- Check small groups and external source join risks prior to sharing.

## 8. Using Data Maps and Lineage to Find Location Data Everywhere

When inventorying location data, do not search only for `latitude` or `longitude` columns. Location can appear in:

- Order address JSON objects.
- Delivery instruction fields describing homes/doors.
- URLs or query parameters on location-search APIs.
- Events containing pickup/drop-off points.
- Cell/network identifiers or IP data.
- Third-party payloads and webhook responses.
- Debug logs, traces, exceptions, and APM.
- CSV exports, data warehouses, BI, and analyst notebooks.
- Caches, queues, dead-letter queues, and retry storage.
- Backups/snapshots, staging, and test data.
- Prompts/embeddings/datasets in analytics or AI pipelines.

### 8.1. Location Data Flow Table

| Flow ID | Source -> Destination | Location Data Transmitted | Purpose | Key Controls |
|---|---|---|---|---|
| LOC-01 | App -> Nearby Service | Entered area or approximate position | FIND_PICKUP_POINT | Avoid account history storage when unneeded; appropriate TTL |
| LOC-02 | Checkout -> Order DB | Delivery address sufficient for physical order | PHYSICAL_DELIVERY | Conditional collection, column labels, authorization |
| LOC-03 | Order -> Delivery Partner | Address for assigned order + contact if needed | DELIVER_ASSIGNED_ORDER | Field allowlist, recipient/record scope |
| LOC-04 | Order DB -> Aggregator | Source address or derived zone inside authorized boundary | DELIVERY_OPERATIONS_REPORT | Projection; no plaintext export to BI |
| LOC-05 | Aggregator -> BI | Zone and aggregated figures | DELIVERY_OPERATIONS_REPORT | Re-identification review and export permissions |
| LOC-06 | Service -> Logs | Technical metadata | INCIDENT_DIAGNOSTICS | Do not log full coordinates/addresses by default |
| LOC-07 | DB -> Backup | Copies of source location data | DISASTER_RECOVERY | Encryption, restore permissions, retention, and reconciliation |
| LOC-08 | Synthetic Generator -> Test | Synthetic positions for test scenarios | TEST_AUTOMATION | No default production copies |

**Data lineage** must connect source addresses to zone codes and reports so you know which derived artifacts require inspection if purposes or deletion policies change.

### 8.2. Marking Trust Boundaries

Critical boundaries include:

- User device -> backend.
- Business system -> logging/observability system.
- Production -> analytics or test.
- Organization -> delivery partners or SaaS.
- Database holding plaintext addresses -> coarsened dataset.
- Online store -> backup or archive.

A TLS-encrypted path can still **transmit excessive data** to a recipient. Encryption protects transit; it does not replace necessity and sharing-scope checks.

## 9. Labeling Location Data

Metadata should track **data category**, **protection level**, **purpose**, **granularity**, **source**, **sharing policy, and retention** using distinct attributes.

Illustrative YAML example:

~~~yaml
asset_id: sales.orders.shipping_location
asset_type: COLUMN_GROUP
data_category: LOCATION_DATA
location_subtype: DELIVERY_DESTINATION
precision_class: ADDRESS_LEVEL
source: USER_ENTERED
classification: CONFIDENTIAL
data_owner: order_data_owner
collection_purpose: PHYSICAL_DELIVERY
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    required_when: "fulfillment_method == HOME_DELIVERY"
    operations: [READ_FOR_ASSIGNED_ORDER, UPDATE_BEFORE_DISPATCH]
    recipients: [order_service, assigned_delivery_partner]
  - purpose_id: DELIVERY_OPERATIONS_REPORT
    necessity: DERIVED_AGGREGATE_ONLY
    operations: [DERIVE_ZONE_IN_CONTROLLED_BOUNDARY]
    recipients: [approved_aggregation_pipeline]
    prohibited_outputs: [RAW_ADDRESS, PRECISE_COORDINATE]
retention_policy_id: RET_ORDER_DELIVERY_LOCATION_V1
sharing_policy_id: SHARE_DELIVERY_LOCATION_V1
label_state: NEEDS_REVIEW
review_triggers:
  - NEW_PURPOSE
  - NEW_RECIPIENT
  - MORE_PRECISE_LOCATION
  - NEW_LOCATION_HISTORY
  - RETENTION_CHANGE
~~~

This is a **hypothetical educational schema**, not a mandatory YAML standard. IDs must point to real decisions and policies. `NEEDS_REVIEW` means these rules must not be assumed approved or enforced.

### 9.1. Location-Specific Attributes

| Attribute | Meaning |
|---|---|
| `location_subtype` | Delivery address, pickup point, device position, inferred zone, trajectory, etc. |
| `precision_class` | ADDRESS_LEVEL, POINT_APPROXIMATE, ADMIN_AREA, GRID_CELL, etc. |
| `temporal_granularity` | Single on-demand point, per-minute, per-shift, daily, etc. |
| `source` | User-entered, GPS, network, partner, inferred |
| `linked_identifier` | Linked to account, order, device, or person? |
| `history_enabled` | Stores multiple points over time? |
| `derived_from` | Source asset for zones or metrics |
| `purpose_id` | Why is the data collected and used? |
| `recipient_scope` | Who receives the data, at what granularity? |
| `retention_policy_id` | Under which rules is data retained/deleted? |
| `assessment_reference` | Which classification/privacy impact assessment supports the decision? |

A label like **LOCATION_DATA** alone will not block staff from viewing addresses or prevent pipelines from storing movement histories. Metadata must connect to **policy enforcement** and real testing.

### 9.2. Keep Real Location Values Out of Labels

Record:

- `asset_id = orders.shipping_location`
- `data_category = LOCATION_DATA`
- `precision_class = ADDRESS_LEVEL`

Never name labels after specific street addresses, home coordinates, or individual device IDs. Label management systems also require write restrictions and audit trails.

## 10. APIs and Data Contracts for Location Data

APIs should specify when location is accepted, its granularity, and its recipients. Separate the pickup-lookup endpoint from order creation instead of passing an object containing full device telemetry.

### 10.1. Approximate-Level Request Example

Mock JSON example, using no real person's location:

~~~json
{
  "purpose": "FIND_PICKUP_POINT",
  "search_area": {
    "type": "ADMINISTRATIVE_AREA",
    "area_code": "DEMO_DISTRICT_A"
  },
  "max_results": 10
}
~~~

The service needs no exact coordinates when searching by user-selected region. The `purpose` field describes intent at the contract layer only; **never trust it as proof of approval**. The backend must verify workflow, identity, and permissions.

### 10.2. Example When Session Coordinates Are Needed

~~~json
{
  "search_mode": "NEAR_CURRENT_LOCATION",
  "location": {
    "latitude": 10.0000,
    "longitude": 106.0000,
    "accuracy_meters": 1000,
    "observed_at": "2026-01-01T08:00:00Z"
  },
  "purpose": "FIND_PICKUP_POINT"
}
~~~

Values above are **purely illustrative test fixtures**; they represent no real person's location. The API must validate source and timestamp. It can process the location once and discard the raw coordinates after generating results; **never save them to the user profile automatically**.

### 10.3. Anti-Pattern: Passing the Entire User Profile

~~~json
{
  "customer": {
    "customer_id": "DEMO_USER",
    "email": "demo@example.invalid",
    "home_address": "DEMO_ADDRESS",
    "precise_location_history": ["DEMO_POINT_1", "DEMO_POINT_2"],
    "support_notes": "DEMO_PRIVATE_NOTES"
  },
  "request": "FIND_PICKUP_POINT"
}
~~~

This is an **anti-pattern** because pickup lookup typically needs no email, home address, location history, or support notes. Even with authentication and encryption, the payload violates minimization if those fields are unnecessary.

### 10.4. What Technical Contracts Should Specify

- Purpose ID and business outcome.
- Input field allowlist, schema, and required conditions.
- Accepted location modes: region, approximate point, address.
- Accuracy/frequency limits per feature.
- Expiration time for ephemeral locations.
- Outputs and fields transmissible to each consumer.
- Prohibition on storing/logging plaintext unnecessarily.
- Handling missing permissions, stale data, or uncertain inputs.
- Versioning policy and re-evaluation triggers when adding fields/recipients.

## 11. Access Control and Sharing for Location Data

### 11.1. Purpose-, Recipient-, and Record-Based Permissions

An order support agent may need to view the address of an **assigned order**, yet should never download the address history of all customers.

Combine:

1. Authenticated user/workload identity.
2. Approved purpose.
3. Record or region within duty scope.
4. Operation: partial view, update, export, routing, aggregation.
5. Permitted output granularity.
6. Timestamp and order/task status.
7. Separate approval for exports or expanded access when appropriate.

Illustrative pseudocode:

~~~text
function authorizeLocationUse(actor, asset, purpose, operation, context):
    decision = purposeRegistry.lookup(asset.id, purpose)

    if decision is missing or decision.state != APPROVED:
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if not actor.isAssignedTo(context.orderOrTaskId):
        return DENY

    if not decision.permits(actor, operation, context):
        return DENY

    allowedPrecision = decision.precisionFor(actor, operation, context)
    allowedFields = decision.allowedFieldsFor(actor, operation)

    return ALLOW_WITH_PROJECTION(
        fields = allowedFields,
        precision = allowedPrecision,
        audit = true
    )
~~~

This pseudocode illustrates **control principles**, not a complete production authorization system. Purpose, assignment, and roles must be verified from **trusted server-side sources**, never taken directly from client-supplied strings.

### 11.2. Third Parties

For delivery partners, map providers, or analytics SaaS, define:

- Which location data is sent and why it is needed.
- Whether the recipient may reuse data for its own purposes.
- Whether customer identifiers are needed or reference IDs suffice.
- Whether exact locations, history, or just a single point is required.
- Geographic and record scope received.
- How data is stored, copied, logged, deleted, or returned.
- Legal, contractual, and safeguard terms governing sharing.

Never assume **being inside the same organization** grants everyone equal access; similarly, using TLS does not prove the recipient is authorized to use the data.

### 11.3. Bulk Exports and Queries

An API showing only one order's address is not safe if BI or admin SQL permits exporting **millions of coordinates**. Control:

- Database queries and object storage.
- Events, queues, DLQs, and ETLs.
- BI, notebooks, CSVs, and dashboards.
- Backoffice tools, cohort reports, and batch exports.
- Service accounts and partner API keys.

For granular location data, bulk exports may require separate review workflows, row/time limits, and auditing.

## 12. Masking and Risk-Reducing Transformations

### 12.1. Difference Between Masking and Minimization

**Masking** restricts what a person or system sees. **Minimization** decides which data should be collected, processed, or retained in the first place.

If a report only needs order counts by province, instead of exporting partially masked addresses, **omit addresses from the report altogether** and export only province codes and aggregate counts.

### 12.2. Techniques and Limitations

| Technique | Intended Use | Limitations |
|---|---|---|
| Field removal | Exclude location if unneeded | Feature must still achieve required output |
| Spatial coarsening | Point -> zone; address -> district | Grid cells/zones can still identify rare cases |
| Temporal coarsening | Per-minute -> daily/weekly | Combining multiple periods can still enable inference |
| Aggregation | Counts by region and time | Small groups and repeated queries can leak values |
| Redaction | Strip addresses/coordinates from logs and exports | Must cover all output generation paths |
| Tokenization | Replace user-linked IDs with references | Mapping vault remains sensitive |
| Encryption | Protect data at rest/in transit | Does not solve over-collection or purpose creep |
| TTL limits | Expire ephemeral location data automatically | Must handle caches, queues, copies, and failed jobs |
| Enhanced statistical methods | Reduce individual exposure in aggregates when properly designed | Requires tuning parameters, scale, queries, and utility trade-offs |

### 12.3. Why Rounding Coordinates Alone Is Insufficient

Suppose positions are rounded to a grid cell. If a user routinely travels between three fixed cells, the cell set and timestamps can still reveal daily routines.

Evaluate simultaneously:

- Spatial resolution.
- Temporal resolution.
- Population density in the area.
- Observation count and retention duration.
- Accompanying persistent identifiers.
- Other datasets recipients could cross-reference.

If statistical protection against repeated queries or highly sensitive data is required, consider query limits, group-size thresholds, or **properly designed and validated** privacy-enhancing statistical methods. Never treat simple rounding as guaranteed anonymity.

## 13. Retention and Deletion of Location Data

For location data, **history over time** rapidly escalates impact without purpose limits and retention caps. Distinguish ephemeral task data from historical records retained for another purpose.

### 13.1. Purpose-Driven Lifecycle

| Data | Purpose | Retention Direction to Evaluate |
|---|---|---|
| One-time location sent for pickup search | Return nearby locations | Session/request-only unless storage is needed |
| Address on an active delivery order | Physical delivery | Duration needed for fulfillment and justified retention obligations |
| Vehicle positions during a shift | Coordinating active shift | Duration and granularity matching shift needs |
| GPS history for new analytics | Route or behavior analysis | Separate review of purpose, necessity, granularity, and lifespan |
| Order counts by district | Operational reporting | Separate retention for evaluated aggregate datasets |
| Location data in error logs | Incident diagnostics | Avoid plaintext logging; if truly required, enforce strict limits and permissions |

Do not pick arbitrary rules like "7 days" or "1 year" for every scenario. Exact durations depend on purpose, applicable obligations, necessity, and approved decisions.

### 13.2. End of Purpose Does Not Mean Systems Auto-Delete

An address can exist in:

- Orders DB and auxiliary tables.
- API caches.
- Event buses, queues, or dead-letter queues.
- Log stores, APM, traces, and error files.
- Data warehouses, reports, and CSV exports.
- Shipping partner copies.
- Snapshots, backups, and archives.
- Staging/test or AI datasets if any.

When purpose ends, **stop active usage flows**, review valid retention holds, and handle data/copies per policy. Never conclude "everything is deleted" simply because a `DELETE` succeeded in the primary database.

### 13.3. Backups and Recovery

Backups may hold addresses and location histories. Ensure:

1. Protection commensurate with source data via permissions, encryption, and key management.
2. Documented creation schedules and backup lifespans.
3. Strict control over who can restore and into which environments.
4. Mechanisms to **reconcile deletion/restriction decisions** post-restore, avoiding reuse of expired data.
5. Restored data does not automatically reopen revoked sharing permissions.

Backup deletion handling must align with policy and technical feasibility; never promise instant per-byte erasure across snapshots if unverifiable.

## 14. Location Data in Logs, Telemetry, Tests, and AI

### 14.1. Logs and Traces

Locations can leak into logs via query strings, request bodies, exceptions, debug dumps, or third-party payloads. Specifically avoid storing **exact coordinates + timestamp + account ID** as a default log line.

For a pickup-lookup API, logs might need only:

- Normalized route.
- Request type (area-based vs. coordinate-based).
- Status and error code.
- Latency and controlled trace ID.
- Technical diagnostic outcomes.

If spatial info must be logged for an approved diagnostic purpose, evaluate whether an **area code or error code** suffices before logging exact points.

### 14.2. Staging and Tests

Do not copy full GPS histories or real customer addresses to dev environments by default. Routing tests can use:

- **Synthetic** addresses and coordinates.
- Service-area boundary cases.
- Out-of-range or missing locations.
- Invalid/uncertain coordinates.
- Roaming or administrative-boundary change data.
- Mock street graphs or sample venue networks.

If an exception genuinely requires production data, document purpose, data volume, permissions, environment, lifespan, and cleanup mechanisms.

### 14.3. Analytics and AI

Location data can enter feature stores, prompts, embeddings, training sets, evaluation logs, or checkpoints. Ask:

- Are exact coordinates needed, or do zones, distances, or in-area flags suffice?
- Has the new analytics/training purpose been reviewed?
- Can synthetic or aggregated data be used?
- What data do vendors/model providers receive, and do they retain/reuse it?
- Can derived datasets infer homes, workplaces, or behavioral patterns?
- How are retention and deletion managed across raw data, features, embeddings, and logs?

**Embeddings or name-stripped datasets are not automatically anonymous.** Evaluate inference, linkage, re-identification, and recipient scope.

## 15. Practice Scenario: Delivery App and Demand Heatmap

Suppose an e-commerce platform offers:

- Buyers order physical products and provide a shipping address.
- Delivery partners receive lists of assigned orders.
- The app has a "Find pickup points near me" button.
- Reporting wants order counts by district/week.
- Product proposes enabling background customer GPS "to improve regional accuracy."
- Engineering wants to log every location request and copy the production database into staging.

### 15.1. Step 1 — Split Purposes

| Purpose ID | Outcome | Data to Evaluate |
|---|---|---|
| PHYSICAL_DELIVERY | Deliver the right order to the specified place | Delivery address and contact when needed |
| FIND_PICKUP_POINT | Return pickup points near an area | Entered region or session-scoped approximate position |
| OPERATIONS_REPORTING | Count orders by district and week | District code, period, and aggregate counts |
| INCIDENT_DIAGNOSTICS | Identify API errors and latency | Technical metadata; no default plaintext coordinates |
| TEST_AUTOMATION | Validate routing logic accuracy | Synthetic dataset with boundary cases |

"Collect background GPS to improve accuracy" states no output unattainable via less intrusive data. **Re-evaluate the proposal** before enabling it.

### 15.2. Step 2 — Minimal Data Table

| Field | Order Delivery | Pickup Lookup | Weekly/District Report |
|---|---|---|---|
| `order_id` | Needed per duty | Unneeded for simple lookup | Unneeded in aggregate output |
| `full_shipping_address` | Needed for home delivery | Unneeded when searching an area | Unneeded at output |
| `device_gps_current` | Not needed by default with delivery address | Conditional if user chooses near-me search | Unneeded |
| `device_gps_history` | Unneeded per stated requirements | Unneeded | Unneeded |
| `delivery_zone` | Useful for routing support | Useful for search area | Needed for stats |
| `delivery_timestamp` | Needed for operational status per purpose | Unneeded | Weekly granularity only |
| `customer_email` | Potentially needed for notifications per channel | Unneeded | Unneeded |
| `status` | Needed | Unneeded | Needed to categorize delivery outcomes |

This table shows illustrative decisions. When new tasks emerge, document their purpose and re-evaluate rather than silently piping data from one flow to another.

### 15.3. Step 3 — Risks and Controls

| Risk | Impact | Mitigation |
|---|---|---|
| Continuous background GPS | Behavioral tracking unnecessary for stated goals | Do not collect; one-time only when user initiates lookup |
| Partner receives full address history | Exposes home addresses beyond assigned orders | Assignment scoping, field allowlists, permissions, contracts |
| Reports contain per-order coordinates | Allows inferring identity/residence areas | Derive zones and aggregate inside authorized boundary |
| Logs retain locations and account IDs | Creates secondary location database | Redact or omit plaintext logging; clear retention caps |
| Production snapshots in staging | Spreads real data to broader environments | Synthetic data; controlled exceptions |
| Backups resurrect expired data | Reuses data lacking valid basis | Reconcile deletion states post-restore |
| Zone codes published for rare groups | Re-identification risk | Review small groups, granularity, and join risks |

### 15.4. Step 4 — Target Design Outcomes

- Pickup lookup API works with user-selected areas; GPS is optional.
- If a user opts into GPS, use session-scoped data only without building account location histories.
- Delivery services receive only assigned orders and needed destination details.
- BI receives reviewed zone/week aggregates.
- Logs contain no plaintext coordinates or addresses without approved justification.
- Tests use synthetic data; snapshots and backups follow dedicated policies.
- Data maps and policy registries link flows with owners, purposes, classifications, retention, and test evidence.

## 16. Testing Location Data in Systems

### 16.1. Testing Collection Conditions

~~~text
GIVEN user chooses pickup at a selected store
WHEN  checkout is submitted
THEN  home_delivery_address is not required
AND   no device GPS collection is triggered for delivery

GIVEN user does not grant location permission
WHEN  user opens nearby pickup search
THEN  user can choose an area manually when supported
AND   no background tracking is started
~~~

### 16.2. Testing Necessity and Authorization

~~~text
GIVEN purpose = OPERATIONS_REPORTING
WHEN  reporting_service requests raw location history
THEN  access is denied
AND   only approved aggregate fields are available

GIVEN delivery_partner is assigned to order A only
WHEN  partner requests shipping_location of order B
THEN  access is denied
AND   a safe audit event is recorded
~~~

### 16.3. Testing Against Leakage in Logs and Tests

~~~text
GIVEN a request contains controlled fake coordinates and address markers
WHEN  the application handles success and error paths
THEN  raw markers do not appear in approved log sinks
AND   error responses contain no raw location payload

GIVEN non_production_location_dataset is generated
WHEN  provenance checks are executed
THEN  records are synthetic or have a documented approved exception
~~~

Use identifiable fake markers in controlled test environments. Never inject real home coordinates or real production customer data into tests to probe for leaks.

### 16.4. Testing Retention and Purpose Changes

~~~text
GIVEN an ephemeral nearby_search location has completed its purpose
WHEN  cleanup executes
THEN  temporary records are deleted or expired by approved policy
AND   no unapproved long-term history is created

GIVEN a new analytics consumer requests exact coordinates
WHEN  data contract is updated
THEN  purpose, necessity, classification and sharing decisions
      must be reviewed before the consumer is enabled

GIVEN a database backup is restored
WHEN  the application resumes processing
THEN  current access restrictions and deletion decisions are reconciled
~~~

These examples describe test requirements; **do not infer that permissions and policies exist in the real system** simply because tests are written.

### 16.5. Monitoring Metrics

| Metric | Meaning |
|---|---|
| % of location fields with purpose/necessity and owner | Can we justify why we collect the data? |
| Count of features collecting background location | Are there off-session tracking features needing review? |
| % of flows with purpose-appropriate precision | Are exact points sent when regions suffice? |
| Count of location fields exported outside allowlist | Is over-sharing occurring in APIs/events/exports? |
| Count of exact location markers in logs/tests | Are unintended location copies being created? |
| Count of recipients authorized to read granular history | Exposure surface and recipient footprint |
| % of retention/deletions completed per purpose | Are lifecycles closing per policy? |
| Count of derived datasets lacking lineage/review | Is unassessed re-identification risk present? |
| Count of purpose/recipient changes without review | Are policies being bypassed on new integrations? |

## 17. Common Pitfalls

| Pitfall | Why It Poses Risk | Remediation |
|---|---|---|
| "Location is just latitude/longitude" | Misses addresses, network signals, regions, and inferred locations | Inventory multiple source/location formats |
| "OS permission suffices as basis to use data" | Confuses technical capability with processing conditions | Separate OS permissions, purpose, legal review, and policy |
| "More accurate GPS is always better" | Over-collects detail; complicates copy governance | Pick precision sufficient for the output |
| "Rounded coordinates are anonymous" | Point sequences remain linkable/re-identifiable | Assess space, time, and auxiliary sources |
| "Taking only current location isn't sensitive" | Even a single point tied to a person and time can cause harm | Classify by context |
| "Keeping device IDs without names is safe" | Device IDs still link multiple records | Assess identifiability and lifespan |
| "All departments need shipping addresses" | Opens access and recipients beyond purpose | Assignment scoping, task views, projections |
| "Regional reports need raw GPS" | Raw data is rarely needed at output | Aggregate inside controlled boundaries |
| "Hiding addresses in UI counts as masking" | APIs, SQL, and exports still carry plaintext | Enforce controls at server and data layers |
| "TLS makes sharing valid" | TLS does not check purpose or recipient | Verify sharing scope and field allowlists |
| "Logs are just technical metadata" | Logs can capture coordinates, IPs, and IDs | Redaction, TTL, export restrictions |
| "Staging doesn't impact privacy" | Production data spreads to broader-access zones | Synthetic data and controlled exceptions |
| "Deleting from DB deletes everything" | Caches, queues, BI, backups, and partners remain | Data maps and multi-target deletion |
| "Inferred locations are less sensitive than coordinates" | Labels like home/workplace can be highly sensitive | Evaluate derived data too |
| "Location data always shares one classification" | Risk varies by content, context, and impact | Classify per asset and flow |
| "Keep history for potential future use" | Fuels purpose creep and re-identification | Purpose-based retention and proof of need |

## 18. Practice Exercise

An application offers **nearest store search**, **order delivery**, and **regional demand reporting**. Product proposes polling device location every 30 seconds while the app is open, retaining it for 12 months, and feeding all coordinates into the BI warehouse. Engineering wants a production snapshot to test routing. A delivery partner requests a list of all past addresses used by customers to "speed up handling."

### Tasks

1. Write **three specific purpose statements** for the three features; distinguish outputs and recipients.
2. For each purpose, choose minimal location data: user-entered area, session position, shipping address, zone code, or GPS history.
3. Assess **privacy/security risks** of polling every 30 seconds and retaining for 12 months; do not assume this duration is appropriate.
4. Build a classification matrix for shipping addresses, session positions, device histories, and aggregate figures.
5. Propose a data map with at least these nodes: app, API, orders, partner, warehouse, logs, backups, and tests.
6. Design controls so partners see only assigned orders and BI receives no unnecessary plaintext.
7. Write three tests covering permissions, exports, logs, and retention.
8. Propose evidence to confirm risk reduction post-deployment.

### Suggested Solution

| Feature | Purpose | Lower-Data Design |
|---|---|---|
| Store lookup | Return stores near user's requested area | Let user pick region; session GPS is conditional, no history saved |
| Order delivery | Deliver parcel to designated destination | Store order-required address; partners read assigned orders under strict permissions |
| Demand reporting | Summarize orders by zone/period | Zone codes and aggregate counts; exclude per-person coordinates from BI |

**Polling every 30 seconds for 12 months** builds a massive history capable of inferring routines and linking individuals. The proposal must be evaluated against specific needs and processing conditions; lower-data alternatives include one-time action-triggered lookups or omitting GPS entirely.

**Partners** must never receive all historical addresses by default. Only data needed for assigned orders within defined lifespans has a basis for consideration. Systems must enforce assignment, purpose, and field allowlists.

**Tests** should use synthetic addresses/coordinates covering edge cases. If exporting production data under an exception, define scope, permissions, lifespan, controls, and separate approval.

**Verification evidence** includes API/event schemas, authorization test results, synthetic test fixtures, log audits, BI dataset lineage, retention configs, and deletion job outcomes.

## 19. Checklist for Location Data

- [ ] Identified all location forms: addresses, coordinates, regions, network-derived, inferred locations, and histories.
- [ ] Documented specific processing purposes, owners, and permissible conditions per context.
- [ ] Verified per-field necessity by purpose, operation, recipient, and timing.
- [ ] Considered area/user-entered alternatives instead of exact GPS when sufficient.
- [ ] Bounded accuracy, frequency, timeframe, and continuity by feature.
- [ ] Enforced platform permissions and appropriate fallback when users deny/revoke access.
- [ ] Decided classification by data risk and linkability, not column names alone.
- [ ] Conducted separate risk reviews for derived datasets after joins/coarsening/aggregation.
- [ ] Stored metadata for data category, precision, source, purpose, owner, recipients, retention, and review state.
- [ ] Enforced record/duty authorization, masking/field projections, and export restrictions.
- [ ] Ensured partners receive only necessary location data within assessed scope.
- [ ] Included APIs, events, BI, logs, caches, queues, backups, tests, and AI datasets in the data map.
- [ ] Kept unnecessary exact locations/identifiers out of logs and error responses.
- [ ] Implemented retention policies, deletion workflows, and post-restore reconciliation.
- [ ] Built tests covering access denial, over-sharing, excess fields, copies, and purpose changes.
- [ ] Established review triggers when increasing precision or adding history, recipients, purposes, or lifespans.

**Key Takeaways:** **Location data** is more than a coordinate pair; **location + time + identifier + history** can create highly sensitive information. Proper classification must evaluate impact and re-identification risk; effective minimization must choose **the location granularity, frequency, scope, and duration genuinely required for the purpose**. Policies succeed only when enforced across APIs, databases, events, partners, logs, backups, tests, and derived datasets, and verified with testing and operational evidence.
