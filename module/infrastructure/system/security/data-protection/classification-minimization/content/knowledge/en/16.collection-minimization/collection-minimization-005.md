# Default Value Review

## Learning Objectives

After this lesson, learners can:

- Explain **default value review** within **collection data minimization**; identify values, options, and collection behaviors that happen automatically even when the user has not actively provided or selected them.
- Distinguish **UI defaults**, **backend-inferred values**, **database defaults**, **SDK settings**, **integration defaults**, and **values initialized from existing profiles**.
- Analyze the impact of defaults on **processing purpose, necessity, data quality, ability to prove choices, and privacy**, especially when involving personal data or highly classified data.
- Clearly distinguish **omitting a field**, **sending `null`**, **empty string**, **`false`**, **`0`**, **system-inferred values**, and **user-confirmed choices**.
- Build a review matrix covering field, default source, storage and transmission paths, recipients, retention, alternatives, owner, and test evidence.
- Apply **collect-only-as-needed** measures: avoid auto-enabling tracking/sharing beyond need, avoid writing excess data to logs, avoid cloning production data to test, and control masking, retention, and deletion.
- Design tests proving that **when the user does nothing**, the system does not silently create or transmit extra personal data beyond the defined purpose.

## 1. What Is Default Value Review?

**Default value review** is the deliberate review of **values, options, configurations, or behaviors that a system applies automatically when no explicit instruction is received**, to verify that they are necessary, purpose-aligned, and do not increase out-of-scope data collection, usage, retention, or sharing.

For example, a delivery form has a "Delivery instructions" field prefilled with `Call before delivery; leave parcel at door`. When a buyer simply clicks "Place order", the backend may treat that as an instruction supplied by them, store it long-term, and send it to the shipping partner. Yet the buyer **may never have read or agreed to that text**. A seemingly harmless default can turn into inaccurate business data and unnecessary copies across multiple systems.

Similarly, an analytics library configured to auto-record every page view can generate device IDs, IP addresses, URLs, and behavioral sequences **as soon as the app launches**, even when the form has no tracking fields at all.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, default value review is part of **data minimization at collection time**. The goal is not "banning all default values", but **retaining only defaults that serve a defined purpose with accurate semantics**, controlled from UI to database, APIs, logs, copies, retention, and deletion.

> **Core Question:** If the user enters or selects nothing, what information does the system automatically generate, collect, infer, transmit, and retain? Is each behavior truly needed for a permitted purpose?

### 1.1. What Is a Default Value from a Data Governance Perspective?

A default can be:

- **Visible preselected value:** pre-selected shipping country, pre-populated note box, pre-checked checkbox.
- **UI-hidden value:** parameter `marketing_opt_in=true` sent by frontend or assigned by backend when the field is absent.
- **System-inferred value:** region estimated from IP address, device, location, language, or existing profile.
- **Schema/DB default:** `DEFAULT 'UNKNOWN'`, `DEFAULT false`, auto-recorded timestamps, or default statuses.
- **SDK behavior:** auto-capturing URLs, screen names, IPs, user agents, device identifiers, or form contents.
- **Workflow defaults:** exporting all fields to files, enabling request body logging, retaining events indefinitely, or syncing all records to analytics warehouses.
- **Sharing defaults:** every partner subscribed to an event, every staff member having export permission, or copying whole objects between services.

The word "default" must therefore be evaluated far more broadly than a `defaultValue` property in UI code.

### 1.2. A Syntactically Valid Value Can Still Be Unnecessary

A `birth_date` field may match ISO formatting, yet if the sole purpose is routine delivery, auto-generating or requesting birth date requires independent scrutiny. Likewise, writing `phone=""` or `location=0,0` to "satisfy the schema" can destroy the ability to distinguish real data from system-assigned placeholders.

**Data validation asks whether a value is valid. Data minimization asks whether collecting and keeping that value is necessary. Default value review must answer both.**

## 2. Why Can Defaults Increase Data Risk?

An inappropriate default can create three types of consequences simultaneously:

1. **Over-collection:** the system stores fields unnecessary to perform the described function.
2. **Corrupting data semantics:** the system represents an unmade choice as though the user affirmed or declined it.
3. **Unintended propagation:** an assumed value becomes an attribute in databases, APIs, events, logs, BI, backups, and partner feeds.

For example, `newsletter=true` on the backend can cause a new account to be recorded as "opted in to news", even when the UI never asked. The issue is not just one boolean: marketing workflows, analytics events, mailing vendors, and export copies may rely on that value.

Conversely, a default such as `retry_count=0` is a technical state typically needed to run a job; this default **is not necessarily personal data collection**. Evaluate by **field type, purpose, semantics, and consequences**, rather than applying one rigid rule to every default.

### 2.1. "Inaction" Is Not an Affirmative Choice

An untouched checkbox may represent an **unselected** state, even if the UI represents it as `false`. If the system must prove a valid affirmative act under applicable regulations, a backend-populated flag is not evidence of that act.

One cannot generalize that all processing requires consent, or that a checkbox alone suffices: **processing conditions depend on purpose, legal framework, and specific context**. Technically, separate **provable user actions** from **system-generated values**.

### 2.2. Costs and Impacts of Inappropriate Defaults

| Consequence | Example | What Must Be Clarified |
|---|---|---|
| **Privacy and individual rights** | Tracking or sharing additional data without verified conditions | Purpose, identifiability, destinations, and valid processing basis |
| **Data quality** | Default address treated as real address | Was the value confirmed; what correction and verification exist? |
| **Decision reliability** | `marketing_opt_in=false` treated as user actively declining | Is the choice provenance recorded separately? |
| **Attack surface** | Auto-capturing URLs containing tokens | Do SDKs, collectors, logs, and vendors receive excess data? |
| **Operational cost** | Backups and exports carrying unneeded fields | Retention, volume to review/delete, and incident cost |
| **Accountability** | Unknown who set the default and since which version | Owner, policy, change history, and proving tests |

Loss magnitude, penalties, or legal obligations **cannot be inferred directly from a single default**; they must be evaluated per situation and applicable rules. The points above outline risk paths for responsible teams to inspect.

## 3. Sources of Default Values to Review

| Layer | Default Example | Risk Question to Ask |
|---|---|---|
| **UI forms** | Pre-checked "Save address", prefilled note | Does the user know and intend to supply this data? |
| **Autofill/profile** | Prefilling previous phone number, address | Is old data still accurate and right for the current recipient and order? |
| **Mobile/web apps** | Auto-reading GPS, ad ID, or device info | Are that precision and tracking level needed for the feature? |
| **API clients** | Omitted input yet SDK sends `include_full_profile=true` | Does the contract accidentally widen transmitted data? |
| **Backend DTOs/models** | `newsletter=true`, `share_with_partner=true` | Did the user actually choose this, or did the backend fabricate state? |
| **Database/schema** | `DEFAULT 'UNKNOWN'` or `DEFAULT CURRENT_TIMESTAMP` | Does it obscure value origin or create excess records? |
| **Events/analytics** | Auto-tracking every screen, URL, and property | Do consumers need the full payload to answer the purpose? |
| **Logs/tracing** | Enabling raw request/response in debug | Does it create off-purpose copies of personal data/secrets? |
| **ETL/BI** | `SELECT *` or syncing every column | Do reports need identifying data? |
| **Exports/integrations** | All fields automatically placed in CSV or sent to partners | Are field scope, record scope, and recipients approved? |
| **Retention/backups** | Unlimited retention, default snapshots enabled | Are duration, copy count, and restore permissions appropriate? |
| **Staging/test** | Pulling production database to generate fixtures | Can synthetic data or controlled transformed sets be used? |

### 3.1. Defaults Outside Business Code Must Also Be Checked

Some defaults come from infrastructure or vendors, such as log collector retention, SDK capture modes, headers logged by proxies, batch job temp areas, or default object storage permissions.

Engineering teams must check **the actual active values** by version and environment, rather than relying only on marketing docs or a single comment line. After upgrading an SDK, default behavior can change; a re-review trigger must exist.

### 3.2. Not Every Automatic Value Should Be Removed

Fields like `created_at`, `request_id`, `retry_count`, or initial processing states may serve integrity, support, coordination, and security. Reviews should determine:

- Is there a clear **business or technical purpose**?
- Does the value accurately describe a system event?
- Can it stay system-scoped rather than tied to an individual long-term?
- Does it need forwarding to every consumer or only select components?
- Are retention and permissions appropriate?

The goal is **removing unnecessary or misleading defaults**, not stripping technical values essential for safe system operation.

## 4. Clearly Distinguishing Missing, Null, Empty, False, and Defaults

This is critical when designing APIs, schemas, and choice receipts.

| State | JSON/DB Example | Possible Meaning | Common Misinterpretation |
|---|---|---|---|
| **Missing/absent** | No `delivery_note` key | Client did not supply the field | Backend fabricates a note and saves as user-entered |
| **Explicit null** | `"delivery_note": null` | Client explicitly sent null; exact meaning depends on contract | Treating null always like missing or always like "delete" |
| **Empty string** | `"delivery_note": ""` | User cleared text or client sent blank | Storing empty value and emitting events as real data |
| **False** | `"save_address": false` | Boolean false value, possibly from UI, client, or backend | Treating false as proof the user actively declined |
| **Zero** | `"quantity": 0` | Numeric 0 with distinct meaning | Truthy/falsy logic drops 0 or substitutes a default |
| **Sentinel** | `"address": "UNKNOWN"` | Placeholder value filling a gap | Synced to other systems as a real address |
| **Derived/inferred** | `region=...` from IP | System-estimated value | Recorded as user-confirmed data |
| **Confirmed** | User selects and confirms | Choice or data with matching provenance | Indistinguishable from prefilled values |

**There is no universal rule that `null` always means "do not collect" or "delete".** Meaning must be specified in the API contract and differs across CREATE, PATCH, REPLACE, and business workflows.

### 4.1. Tri-State Representation When Choices Must Be Proven

For an option like receiving marketing communications, you may need to distinguish:

- `UNSET`: no choice recorded yet.
- `OPTED_IN`: confirmed action or basis satisfying applicable conditions.
- `OPTED_OUT`: choice to decline/withdraw recorded per appropriate workflow.

Never turn `UNSET` into `OPTED_IN` merely because a checkbox was preselected. Nor does `UNSET` mean proof of refusal exists. In some systems, deciding **not to send marketing messages** can rely on `UNSET` without fabricating an `OPTED_OUT` event.

Example enum describing state:

```text
MarketingPreference:
  UNSET        -- no choice recorded from a verified source
  OPTED_IN     -- recorded appropriate choice/basis
  OPTED_OUT    -- recorded opt-out or withdrawal state
```

This is an illustrative model of **data semantics** and does not by itself prove compliance with all legal requirements. Relevant obligations require separate assessment.

### 4.2. PATCH Differs from CREATE

For PATCH, usually distinguish:

- **Field omitted from request:** keep existing data unchanged.
- **Field with explicit value:** update if valid and authorized.
- **Field set to `null`:** handle per contract, such as a request to clear the field if supported, or reject.

If the backend reads a DTO defaulting booleans to `false` and updates every field, a PATCH changing only a name can accidentally erase the user's choice on another field. Conversely, if code checks `if (value)` to detect "provided", `false` and `0` can be skipped.

**Whether a field is present in the payload is a property separate from the field's value.**

## 5. Testing Defaults by Purpose, Data, and Provenance

Every default should be evaluated with a consistent set of questions.

### 5.1. Define Purpose Before Value

Do not start with "should the checkbox default to true or false?". Ask first:

1. **Processing purpose:** what problem does this feature solve?
2. **Data field:** what is the minimum data to fulfill the purpose?
3. **Reasonable source:** should the data come from the user, system generation, existing source, or third party?
4. **Default:** if unentered, must a value be assigned? If so, could it be mistaken for a real choice?
5. **Permissions/processing conditions:** under which policies and rules must automatic collection, use, or sharing be assessed?
6. **Downstream flows:** to which databases, events, logs, BI, vendors, and backups is that default sent?
7. **Lifecycle:** when does the purpose end, where is it modified/deleted, and how are copies handled?

### 5.2. Practical Review Matrix

| Field / Behavior | Current Default | Valid Purpose to Verify | Review Recommendation |
|---|---|---|---|
| `delivery_note` | "Call before delivery" | Only when buyer needs extra instructions | Leave blank; hint via placeholder; send only if real text entered |
| `save_address` | `true` | Save address for future purchases | Do not auto-enable if unneeded; separate current-order use from profile saving |
| `marketing_updates` | `true` | Send marketing when valid processing conditions apply | Do not treat preset as affirmative choice; record provenance/state |
| `country_code` | Preselected by storefront region | Fee calculation or routing | Can preselect conditionally; display clearly, verify address before delivery |
| `geo_location` | Precise GPS auto-collected at checkout entry | Delivery address alone may suffice | Do not auto-collect exact location; evaluate need and access permissions |
| `analytics_auto_capture` | Capture all screens/forms | Measure checkout errors | Capture only needed events and fields; review processing conditions |
| `log_request_body` | `true` | Debug app errors | Disable raw-body logging by default; use request reference/error code |
| `partner_export_fields` | All fields of customer object | Delivery coordination | Build minimal DTO by purpose and recipient |
| `raw_event_retention` | No limit | Funnel analysis | Define needed duration by purpose; handle copies too |
| `test_dataset` | Production copy | Test software behavior | Use synthetic data or controlled exceptions |

This table shows **illustrative scenarios**. A field may be needed in a specialized business case, yet actual rationale and conditions must be documented; never keep it by default because "it was always there".

### 5.3. Risk Classification of Defaults

A simple approach prioritizes reviewing when a default:

- Generates **identifiable personal data**, secrets, exact location, or sensitive inferences.
- Enables **continuous sharing or tracking** without clear user action.
- **Persists long-term** or traverses many copies/recipients.
- Can cause **misinterpretation or adverse decisions** if treated as real data.
- Is hard to delete/correct or lacks provenance traceability.
- Applies across many apps or versions, creating broad impact.

An organization-defined low/medium/high scale can be used, but never turn those factors into a "compliance score" or an algorithm auto-deciding appropriateness.

## 6. UI Design: Do Not Turn Presets into Fabricated Decisions

### 6.1. Checkboxes and Switches

An option to save an address for future orders, send extra data, or use info for optional purposes should be designed so **state and consequences are clear**. For activities where law/workflow requires an affirmative act, do not rely on a pre-checked box to infer confirmation.

Setting a switch to off **does not by itself establish a processing basis**, yet avoids creating an "enabled" signal without action. Review transparency obligations, provided disclosures, ability to change choices, and conditions under applicable regulations.

Technically sound UI example:

```text
[ ] Save this address for future orders
[ ] Receive product promotion notifications (optional)

Delivery note (optional)
[ Enter instructions if needed... ]
```

**Placeholders** should be UI hints, not field values. If the user types no note, the frontend/backend should not submit `"Enter instructions if needed..."` as business data.

### 6.2. Prefill from Old Profiles

Prefill can save typing time, such as re-selecting a saved delivery address. Yet check:

- Is the current user authorized to use that information?
- Is the old address still accurate and right for this recipient?
- Is the field clearly visible for the user to inspect/edit?
- Does the system accidentally record "user confirmed address" simply because they did not touch the form?
- Is data saved for a prior purpose appropriate to reuse for the new purpose?
- When the user wants a different address, does the backend or a page refresh snap back to the default?

**Prefill differs from auto-save.** You may display a saved value, but **saving a new copy** requires separate evaluation.

### 6.3. Dropdowns and Preselected Values

A country/region field may be preselected by storefront country or shop config. That can be a **reasonable default** for fee calculation or guiding users, provided it is displayed transparently and confirmed when needed.

However, do not treat a default value `Vietnam` as proof the recipient is in Vietnam if the user never checked it. Wrong values can cause incorrect shipping fees, taxes, or dispatch.

### 6.4. Location, Camera, and Device Data

If only a shipping address is needed, do not auto-enable high-precision GPS collection and store movement history. If a feature needs coordinates when requested by the user, define **precision, timing, frequency, access rights, opt-out, and retention**.

Similarly, accessing camera, contacts, microphone, clipboard, or device identifiers requires specific purpose and interaction; never collect everything by default just because an SDK offers a convenient API.

## 7. Backend and API: Store Only What Was Actually Sent or Permitted to Infer

### 7.1. Avoid "Convenient" Defaults in DTOs

Example of a DTO initialized with defaults:

```text
marketingUpdates = true
saveAddress = true
deliveryNote = "Call before delivery"
```

If the client omits those fields, the backend can still persist and emit events containing those values. This is **server-side data fabrication**, not user-chosen data.

For optional fields unnecessary for the current processing purpose, another design is **omitting the field when unsent**, or storing an unselected state within necessary scope. If the system needs a business default, record proper provenance such as `source=SYSTEM_DEFAULT`, never equating it with `source=USER_CONFIRMED`.

### 7.2. Minimal Payload Example

Suppose the user enters only details needed for delivery. The payload can be:

```json
{
  "order_ref": "TEST-ORDER-031",
  "recipient_name": "Nguoi Nhan Gia Lap",
  "recipient_phone": "0900000000",
  "delivery_address": "Dia chi gia lap"
}
```

No need to add `birth_date`, `gps_coordinates`, `marketing_updates`, or `delivery_note` if they do not serve the defined purpose. Name, phone, and address in the example are **mock values**, not real data.

If the system needs to handle marketing preferences, use a **separate contract or field with explicit meaning**, processing conditions, and choice provenance. Do not let the order-creation function decide that the user opted in to marketing.

### 7.3. Checking Field Presence

In a JSON API, this can be illustrated as:

```java
// Illustrative code for presence-check principle; not a complete controller.
boolean noteProvided = payload.has("delivery_note");
if (noteProvided && !payload.get("delivery_note").isNull()) {
    String note = payload.get("delivery_note").asText();
    if (!note.isBlank()) {
        // Validate length/content and use only within permitted purpose.
        shippingCommand.setDeliveryNote(note);
    }
}

// Do not assign a note when the request did not supply one.
// Do not log raw payloads or contact data just for debugging.
```

This example does not replace validation, authorization, type checking, and error handling. Accepting `null` or empty strings must be documented in the API contract; never turn field absence into a high-impact choice or deletion request.

### 7.4. Do Not Use Truthy/Falsy to Detect Fields

An error-prone pattern:

```javascript
// Wrong if needing to distinguish missing from 0, false, and empty string:
const quantity = input.quantity || 1;

// Explicitly check whether the field is present:
const quantityProvided =
  Object.prototype.hasOwnProperty.call(input, "quantity");

if (quantityProvided) {
  // Validate whether 0 is valid per business rules; never silently turn into 1.
}
```

`input.quantity || 1` turns `0` into `1`. `input.preference || true` turns `false` into `true`. In workflows involving choices and privacy, such bugs directly corrupt state.

### 7.5. Allowlist Instead of Copying Whole Objects

If the frontend sends a `customer` object with dozens of fields, the backend should not forward all of them to the Shipping API. Prefer an explicit DTO for the **permitted field set**:

```text
ShippingRequest:
    shipment_ref
    recipient_name
    recipient_phone
    delivery_address

Do not include by default:
    date_of_birth
    marketing_preferences
    browsing_history
    raw_device_identifiers
    support_notes_unrelated_to_delivery
```

**Not accepting a field does not mean omitting protection of that field in other systems.** Source databases, caches, logs, and exports still require classification/controls for the data they hold.

## 8. Database Defaults, Schema Migrations, and Historical Data

### 8.1. Database Defaults Can Obscure Data Origin

Example:

```sql
-- Pattern that loses distinction: false could come from the user or the DB.
CREATE TABLE customer_preferences (
    customer_id VARCHAR(64) PRIMARY KEY,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);
```

This structure can be useful if only a boolean deciding **whether processing is allowed** under a specific policy is needed, yet insufficient if the system must distinguish **no choice yet**, **actively declined**, and **opted in**.

An alternative is states `UNSET`, `OPTED_IN`, `OPTED_OUT` with properly governed provenance/timestamp metadata. Not every system needs full click history as evidence; collect only what is needed for obligations and purpose.

### 8.2. What Is Wrong with Sentinels Like "UNKNOWN"?

Strings `"UNKNOWN"`, `"N/A"`, `"0000000000"`, or address `"Default Address"` easily enter reports and downstream systems as real values. They also hinder distinguishing **missing data** from **synthetic test data**.

If a field has not been supplied, model missingness **with clear semantics** in the schema/API. Never use a realistic placeholder value when it could trigger shipping, contact, notifications, or unintended sharing.

### 8.3. Migrations Can Fabricate Large Volumes of Default Data

Adding a column with `DEFAULT 'YES'` or backfilling a value across all legacy users can **create millions of new states** without corresponding choices. Distinguish:

- Defaults for **new records**.
- Backfills for **historical records**.
- Interpretation of missing values prior to migration.
- How state is preserved or restored on rollback.
- How consumers interpret the default semantically.

For example, a migration turning all `NULL`s into `false` may suit logic "do not perform activity without condition met", yet **does not automatically turn that state into proof the user declined**. Processes must check impacts on analytics, consent/preference records, and partners.

### 8.4. Do Not Use `NOT NULL` to Force Unneeded Collection

A `birth_date NOT NULL` column forces clients to supply birth date or fabricate fake data, even when the feature does not need it. Schemas must not enforce "mandatory" constraints merely because engineers want simpler validation.

Database constraints must reflect **approved business rules**. For a step truly needing information, request it at **time of use**, rather than collecting early in an unrelated flow.

## 9. Tracking SDKs, Logs, and Default Capture

### 9.1. Analytics Can Collect Data Before Form Submission

An auto-capturing SDK can commonly capture paths, devices, timestamps, session IDs, network details, and behavior. Those traces can constitute personal data when linkable to a specific person, even without a name in the payload.

When reviewing:

- Identify **which events are truly needed** to answer measurement questions.
- Check configs for auto-capture, page URLs/queries, form values, screen recording, device identifiers, and default fields.
- Check whether the SDK emits events **on app load** or only after processing conditions are defined and permitted.
- Review third-party SDKs, observability plugins, and server-side collectors.
- Check retention of raw events and where they were transmitted, not just summary dashboards.

If the purpose is only "checkout error rate by app version", raw search queries, names, emails, or multi-month behavioral history are usually unnecessary.

### 9.2. Debug Logging Is a Default That Must Be Checked

Example configuration auto-logging raw requests on every error:

```text
DEBUG_HTTP_REQUEST_BODY=true
TRACE_INCLUDE_AUTH_HEADERS=true
LOG_CUSTOMER_OBJECT_ON_FAILURE=true
```

This configuration is **unsuitable to run broadly by default** if it risks putting personal data or secrets into logs. Prefer request IDs, standardized error codes, statuses, and minimal metadata; test normal, error, timeout, and retry paths.

Encrypting logs at rest is a supplemental safeguard, not a justification for logging excess data. Once data has been logged, fixing the logger default **does not erase historical copies** in collectors, indexes, exports, archives, backups, or vendors.

### 9.3. Event Schemas Must Not Auto-Pick Extra Fields

A field like `metadata: {...customer}` or `properties: request.body` can drag along dozens of out-of-contract attributes. Require explicit contracts and **field allowlists** at producers/collectors, checking schema changes before release.

If a new field `health_note` or `device_fingerprint` appears from an SDK upgrade, inventory and classification must be reviewed. Never assume every attribute an SDK provides falls under the existing analytics purpose.

## 10. Sharing and Data Copying Defaults

A major risk lies in **pipeline defaults**, not just single-field defaults.

| Default Behavior | Why Review Is Needed? | Design Direction |
|---|---|---|
| Sending whole `customer` to shipping service | Transfers data outside delivery needs | DTO containing only order-serving details |
| Fan-out events to all consumers | Unneeded recipients and copies | Approved consumer list, purpose-scoped subscriptions |
| `SELECT *` into warehouse | Identifying sets reach BI even when only counts are needed | Purpose-scoped projection/aggregation per analysis question |
| Exporting all orders to CSV by default | Increases people and scope affected if exposed | Limit records, fields, recipients, and download window |
| Logging full messages in DLQ | Creates long-lived sensitive payload copies | Limit payloads and retention; protect access |
| Keeping all snapshots/backups indefinitely | Copy lifecycle exceeds need | Backup/restore policy with owner and duration |
| Creating staging from production dumps | Copies real data to another environment | Synthetic data, reviewed transformations, and controlled exceptions |
| Enabling vendor sync immediately on new fields | Shares new data outside approved scope | Field mapping, contract/condition review, and tests |

**Data minimization does not mean deleting all backups**: backups may be needed for recovery or valid obligations. Tune **copy counts, permissions, durations, and restore procedures** to defined needs.

### 10.1. Sample Data Flow

```mermaid
flowchart TD
    U[User] -->|Only needed and provided fields| F[Checkout Form]
    F --> A[API validation + presence check]
    A --> D[(Order DB)]
    A --> E[Event contract allowlist]
    E --> Q[(Queue / Retry)]
    Q --> S[Shipping Worker]
    S -->|Only fields needed for delivery| P[Shipping Partner]
    A -->|Minimal log schema| L[(Log Collector)]
    D --> G[Aggregation / BI]
    D --> B[(Backup / Snapshot)]
    D --> T[Policy-governed Staging/Test]
```

In practice, not every branch is permitted to receive the same payload. Flow maps must specify **which fields travel where**, rather than merely connecting systems with arrows.

### 10.2. A Default Change Can Fabricate New Data

For example, previously `marketingUpdates` was absent from the `OrderCreated` event. After an upgrade, the event serializer auto-populates the value from the model even when the user never chose it. Marketing consumers can receive newly fabricated data without review.

Therefore, every default change must check **event contracts, versions, consumers, copies, and historical data semantics**, not just UI impact.

## 11. Classifying Data to Prioritize Default Reviews

Labels help identify where deeper review is needed, yet **do not decide every default choice**.

| Data Group | Common Default Issues | Priority |
|---|---|---|
| **Personal data** | Prefilling or collecting identifiers, addresses, phones before needed | Check purpose, required fields, timing, and source |
| **Contextually sensitive personal data** | Collecting exact location, private details, free text | Additional review of data type, impact, and processing conditions |
| **Behavioral data** | Auto-tracking clickstreams or long-lived device IDs | Reduce events/identifiers and retention duration |
| **Financial/transaction data** | Exporting full transaction history for consumers needing only status | Restrict fields and role-based access |
| **Credentials/secrets** | Debug logs/telemetry capturing tokens | Never log; govern secrets and handle exposure incidents |
| **Business confidential data** | Broad default sharing of internal reports | Review permissions, recipients, and exports |
| **Synthetic test data** | Realistic placeholders or production copies | Verify provenance; prevent confusing test data with production |

Never assume a default is low-risk merely because its current label is `INTERNAL`. Event sequences or combined datasets can alter identifiability and impact; evaluate **datasets, pipelines, and recipients** together.

## 12. Default Value Review Lifecycle in Development

### Step 1 — Inventory Defaults

List where default values or behaviors appear: forms, components, API contracts, DTOs, database schemas, SDKs, ETL, logs, exports, backups, and vendors. Record `asset_id`, `flow_id`, owner, and environment.

### Step 2 — Identify Fields and Purposes

For each default, record **field/behavior**, data category, classification level, purpose ID, business need, and recipient boundaries. Without a defined purpose, set state to `NEEDS_REVIEW` rather than rationalizing the default.

### Step 3 — Inspect "No-Interaction" Semantics

Design tests where the user **enters nothing, clicks nothing, enables no tracking, and selects no options**. Observe what data the backend still generates, which events fire, what the DB stores, and whether history is misread as an affirmative choice.

### Step 4 — Decide Keep, Change, Remove, or Defer

| Decision | When Appropriate? | Example |
|---|---|---|
| **REMOVE_DEFAULT** | No need to collect or auto-generate data | Remove prefilled delivery instructions |
| **NO_COLLECTION_UNTIL_NEEDED** | Not needed at the current step | Ask supplemental info only when the feature needing it appears |
| **KEEP_TECHNICAL_DEFAULT** | Needed for correctness/operations without semantic distortion | `retry_count=0` |
| **PREFILL_WITH_CONFIRMATION** | Existing value is valid yet must be verified | Saved shipping address, clearly displayed |
| **UNSET_STATE** | Need to distinguish unchosen from explicit choice | Marketing preference in `UNSET` state |
| **SCOPE_AND_RESTRICT** | Default is needed yet scope is currently too wide | Send only approved fields to one consumer |
| **NEEDS_REVIEW** | Insufficient basis to decide | SDK auto-capture with unclear configuration |

### Step 5 — Fix Contracts and Enforcement Points

Synchronize UI, backend, database migrations, event schemas, collectors, and consumers. Do not merely remove `value="..."` from the UI while the backend still assigns the old default.

### Step 6 — Test Before and After Release

Specifically test **absence/null/false/zero**, create vs PATCH, prefill, refresh, offline retries, legacy clients, legacy data migrations, auto-capture, raw logging, and copy locations.

### Step 7 — Verify Impact on Previously Collected Data

Changing a default today does not erase data collected earlier. Use inventory and data maps to find fields/copies no longer appropriate, and evaluate retention, deletion, correction, and obligations/exceptions per policy.

### Step 8 — Maintain Across Changes

Trigger reviews when adding fields, upgrading SDKs, modifying forms, changing API contracts, running DB migrations, adding partners, opening exports, or adjusting logging/retention. Embed into code reviews, schema diffs, and release checklists.

```mermaid
flowchart TD
    A[Discover defaults in UI / API / DB / SDK] --> B[Map purpose, field, owner, and flow]
    B --> C{Need to create or collect when user takes no action?}
    C -->|No| D[Remove or defer]
    C -->|Yes| E[Justify reason and design semantics]
    D --> F[Update UI, API, schema, and pipeline]
    E --> F
    F --> G[Test missing/null/false/zero and events]
    G --> H[Check recipients, logs, copies, retention]
    H --> I[Approve, record evidence, and deploy]
    I --> J[Re-review upon change]
    J --> A
```

This is a **sample workflow**; approval layers and execution details depend on the organization, yet must have owners and verifiable evidence.

## 13. Metadata for a Review Decision

A governance record should describe the **default and review outcome**, without storing real personal data as examples.

```yaml
review_id: DEFAULT-CHECKOUT-005
asset_id: checkout.shipping_form
field_id: delivery_note
environment: production
data_category: free_text_potential_personal_data
classification_reference: data-classification-policy
purpose_id: P-FULFILL-DELIVERY

default_before:
  source: frontend_component
  type: prefilled_value
  description: non_empty_shipping_instruction
  exposed_to_user: true
  treated_as_user_input: true

review:
  decision: REMOVE_DEFAULT
  rationale: >-
    Delivery note is optional. There is no need to auto-generate content
    when the user has not entered and confirmed it.
  business_owner: checkout-product
  technical_owner: order-platform
  reviewer_role: data-governance
  state: APPROVED
  reviewed_at: "2026-11-30"

contract_after:
  field_optional: true
  missing_means: not_provided
  explicit_null: follow_documented_contract
  forward_only_when_needed: true

downstream_checks:
  - checkout-api
  - order-db
  - shipping-event
  - carrier-export
  - application-logs
  - analytics-events

evidence:
  - ui-no-input-test
  - api-payload-test
  - log-redaction-test
  - event-schema-review

retention_reference: order-data-lifecycle-policy
deletion_reference: shipping-data-deletion-workflow
review_triggers:
  - checkout-form-change
  - sdk-or-library-upgrade
  - new-recipient
  - schema-migration
```

The YAML above is **illustrative metadata** and does not automatically configure UI/APIs or enforce permissions. `APPROVED` status must rest on actual processes, and production behavior must be verified separately. Field/policy names and timestamps are for lesson purposes only.

### 13.1. Who Is Accountable?

| Activity | Participating Role | Evidence |
|---|---|---|
| Genuine necessity of field | Product/Business Owner | Purpose statement and business requirements |
| UI, API, DB defaults | Engineering | Component review, DTO/schema diff, migration plan |
| SDK, logs, collectors, backups | Platform/SRE | Configs, pipelines, lifecycle, and tests |
| Data classification and recipients | Data Governance/Security | Inventory, data map, classification |
| Processing conditions and obligations | Privacy/Legal as assigned | Assessment/opinion and justified decision |
| Business cost/impact | Business/Finance as applicable | Impact and data-quality analysis |
| Approval and outcome verification | Policy-authorized approver | Review record, test reports, and exceptions |

Do not equate authority to set a UI default with authority to determine legal conditions. A Product Owner can define feature needs, while specific personal data processing conditions must be assessed per accountability and applicable rules.

## 14. Testing Defaults: What Must Be Proven?

### 14.1. Test Matrix

| Test Case | Action | Result to Verify |
|---|---|---|
| **No interaction** | Open form, touch no options, submit | Does not auto-collect/transmit optional fields outside purpose |
| **Explicit false** | User turns off an option | `false` is not flipped to `true` by JS/DTO/DB defaults |
| **Explicit zero** | Send `0` in a field supporting 0 | Not replaced with a default merely because it is falsy |
| **Missing field** | Omit `delivery_note` key | Backend does not fabricate a note as "user entered" |
| **Explicit null** | Send key with `null` | Handled per approved contract, not guessed |
| **Blank string** | Send empty string | Does not store/forward fake note if unneeded |
| **Prefilled profile** | Show old address without confirmation | Does not record false provenance or use data out of scope |
| **Create vs PATCH** | PATCH updates only field A | Does not reset B to default or lose prior choices |
| **Legacy client version** | Old client omits new field | Safe default and compatibility behavior already decided |
| **Migration** | Backfill new column | Does not turn `UNSET` into non-existent confirmation events |
| **Analytics SDK** | Merely open screen | Does not emit raw URL/form/device data outside contract |
| **Error and retry** | API error, timeout, and retry | Logs/events do not dump payloads holding excess data |
| **Third-party export** | Create shipping request | Sends only needed fields and records, no unrelated defaults |
| **Staging data** | Create test dataset | Uses synthetic fixtures instead of auto-copying production |
| **Retention/restore** | Expiration or backup restore | Lifecycle and required deletions verified per policy |

### 14.2. Verification Layers

- **Unit tests:** UI state, normalization, field presence, and mapping.
- **Contract tests:** JSON requests/responses and events have exact fields and semantics.
- **Integration tests:** DB defaults, migrations, event consumers, SDKs, and vendor mappings.
- **Security/privacy review:** what data can identify or enable inference, who receives it, and what log paths could arise.
- **Lifecycle tests:** caches, exports, queues, backups, retention, and deletion handling.
- **Production configuration verification:** verify running configuration, not merely staging configs or sample files.

A PASS test record must log version, environment, scope, and uncovered areas. Specifically, **UI tests do not prove the backend stopped collecting data**; verify requests, stored data, and downstream consumers.

### 14.3. Metrics for Tracking Reviews

Measure:

- Percentage of optional fields with reviewed purpose and default state.
- Count of server defaults generating data when fields are absent.
- Count of SDKs or pipelines with auto-capture enabled before review.
- Count of discrepancies between contracts and actual payloads sent to vendors.
- Count of migration/backfill columns altering semantics of unmade choices.
- Pass rate of missing/null/false/zero and create/PATCH tests with clear outcomes.
- Findings regarding raw request logging, test copies, and undefined retention.

**High coverage does not guarantee appropriate defaults.** Examine decision quality and evidence, not merely the count of boxes checked "reviewed".

## 15. End-to-End Example: Checkout and Delivery

An online store has a checkout form with name, phone, address, delivery note, and two optional choices: save address for next time, receive product promotion updates.

### 15.1. Risky Initial State

UI:

- Pre-checked `saveAddress=true`.
- Pre-checked `marketingUpdates=true`.
- `deliveryNote="Call before delivery"`.
- Frontend sends the entire `customer_profile` in the request.
- Analytics SDK auto-records URLs and events on every click.

Backend:

- If `marketingUpdates` is absent, DTO defaults it to `true`.
- Database has `DEFAULT 'Call before delivery'` on the note column.
- Event `OrderCreated` serializes the whole customer entity.
- Error logs write the request body; retry queue holds the raw payload.

**Risk path:** someone touching zero options still generates a preference lacking valid evidence, a fabricated note, and personal profile copies across events, logs, analytics, warehouses, and vendors.

### 15.2. Redesign by Purpose

| Purpose | Fields Truly Needed | Reviewed Default |
|---|---|---|
| Create order and deliver | Order ID, required recipient name/phone/address | Do not auto-create unconfirmed notes or addresses |
| Save address for future purchases | Address and permitted save status for this purpose | Do not auto-enable; separate current-order use from profile saving |
| Send marketing content | Contact details and valid processing conditions | Do not treat preset as affirmative user choice |
| Checkout analytics | Step ID, status, app version, minimal metadata | Disable excess auto-capture; do not send form values |
| Error troubleshooting | Request reference, error code, timestamp | Do not log raw requests and credentials |
| Sales reporting | Order counts/aggregates by period | Do not forward customer profiles to BI by default |

A post-review checkout model can look like:

```json
{
  "order_ref": "TEST-ORDER-031",
  "delivery": {
    "recipient_name": "Nguoi Nhan Gia Lap",
    "recipient_phone": "0900000000",
    "address": "Dia chi gia lap"
  }
}
```

No `delivery_note` when unentered; no `marketingUpdates` inside the delivery DTO since it is a separate purpose; address-saving state is handled independently. Examples use mock data.

### 15.3. End-to-End Verification

```mermaid
flowchart LR
    F[Checkout Form] -->|Only provided/necessary fields| A[Order API]
    A --> D[(Order DB)]
    A --> Q[(Shipping Event)]
    Q --> C[Carrier Adapter]
    C --> P[Shipping Partner]
    A --> L[(Log: minimal metadata)]
    A --> E[Analytics: event allowlist]
    D --> B[(Backup)]
    D --> T[Synthetic Test Data where applicable]
```

When testing "user enters only delivery information":

1. Capture request payload **in a test environment with mock data**; confirm no auto-created notes or preferences exist.
2. Check DB record: optional fields hold no fabricated values or wrong choice provenance.
3. Check event queue and partner payload: only fields approved for delivery.
4. Check logs for both success and error flows: no raw body, token, or excess data.
5. Check analytics: no out-of-contract URLs/queries or contact details.
6. Check copies/retention and permissions: no new copies outside inventory lacking review.
7. Check legacy clients and migrations: omitting fields does not produce default `true`.

### 15.4. Changes Require Reviewing Previously Collected Data

If the system previously recorded `marketingUpdates=true` for many accounts without distinguishing provenance, **never assert that all those accounts actively opted in**. Escalate to accountable owners to assess historical data, reliability, downstream impact, processing conditions, and appropriate remediation.

Likewise, removing `deliveryNote`'s default today does not clean old events, CSV files, logs, or backups holding fabricated notes. Inventory, correction/deletion, and retention processes still need review without arbitrarily deleting data subject to retention obligations.

## 16. Edge Cases and Common Mistakes

| Wrong Practice | Issue | Remediation |
|---|---|---|
| "Nobody typed anything so auto-fill a value to fit schema." | Creates fake/unneeded data | Model missing/null explicitly and require only when needed |
| "Checkbox was pre-checked so we have proof of consent." | Default is not an affirmative act | Separate choice provenance and review processing conditions |
| "False means the user declined." | Might be a backend/DB default | Track provenance state when distinction is needed |
| "Null always means delete the field." | CREATE/PATCH meanings may differ | Document contract clearly and check presence |
| "Fixing the UI alone is enough." | Backend/DB/SDK still assign or send old defaults | Test across UI → API → storage → consumers |
| "Default country is user-confirmed data." | May just be a locale-based suggestion | Display clearly and verify at point of use |
| "Hashing IDs eliminates personal data." | Can still be linked and tracked across sessions | Evaluate pseudonymization and identifiability |
| "With encryption we can collect the whole object." | Encryption does not make excess data necessary | Field minimization and purpose limitation |
| "SDKs only send technical data." | IP, URL, device ID, and behavior can identify | Review auto-capture and recipients |
| "`SELECT *` is faster so send all fields." | Creates copies and broad access scope | Purpose-scoped projections/DTOs |
| "Raw request logging is only enabled in debug." | Logs can flow to collectors/vendors | Disable by default, redact, and test error paths |
| "Staging uses production dumps but password-protected." | Creates sensitive copies in another environment | Synthetic data, tight permissions, and exceptions |
| "Setting retention to 0 everywhere is minimization." | Can lose data needed for operations/obligations | Retention per purpose and approved policy |
| "Dropping the new default handles old data." | Logs, BI, queues, and backups still remain | Inventory, lineage, and remediation plan |
| "An approved default lasts forever." | Purposes, SDKs, consumers, and policies evolve | Review triggers, versioning, and regression tests |

## 17. Practical Exercise: Reviewing Defaults in an Account Registration App

**Scenario:** An app offers accounts to track orders. The registration form includes email, password, name, phone, date of birth, and address; newsletter subscription is pre-checked. The backend defaults to saving address and phone for future orders; the analytics SDK auto-collects full URLs, device IDs, and events. Several fields have `NOT NULL DEFAULT 'UNKNOWN'` in the database. Production copies are periodically loaded into staging for testing.

### 17.1. Requirements

1. Write a **purpose statement** for **account creation**; distinguish it from delivery, marketing, and behavioral analytics.
2. List each field and answer: **needed at registration or only when using a later feature?**
3. Identify at least **five defaults** across UI, backend, DB, SDK, and sharing/testing workflows.
4. For each default, state value source, data type, identifiability, recipients, retention duration, and risk if misinterpreted as user-confirmed.
5. Design an approach for `UNSET`, `OPTED_IN`, `OPTED_OUT` if the system truly needs to distinguish those states.
6. Write two mock JSON payloads: **user makes no option selection** and **user explicitly makes a choice**; distinguish decision provenance.
7. Propose a fix for `NOT NULL DEFAULT 'UNKNOWN'` on non-mandatory fields and a safe migration strategy for historical data.
8. Diagram the flow form → API → DB → event → analytics → logs → backup/test; mark where excess data must not go.
9. Create at least eight test cases covering missing/null/false/zero, create/PATCH, auto-capture, logs, retention, and legacy clients.
10. State owners, evidence, and how to evaluate historical data if improper defaults were previously collected.

### 17.2. Suggested Solution

**Sample purpose statement:** "Collect email and necessary authentication credentials to create, manage, and secure a user account; collect delivery details only when an order occurs, while marketing preferences and analytics have separate purposes and processing conditions."

**Priority review table:**

| Field / Behavior | Initial Analysis | Recommendation |
|---|---|---|
| Email and authentication credentials | May be needed for account creation per design | Collect minimally, protect secrets, never log passwords |
| Legal/real name | Not necessarily needed for login/signup | Define purpose; do not force merely because form includes it |
| Delivery phone number | Not needed prior to an order if workflow permits | Collect just in time when demand arises |
| Date of birth | Unproven need for account creation purpose | Do not collect without appropriate purpose/condition |
| Address | May be needed for delivery, not registration | Do not auto-save for future; evaluate separate option |
| Pre-checked newsletter | Not an affirmative user choice | Do not fabricate evidence; govern state/provenance |
| `DEFAULT 'UNKNOWN'` | Corrupts missing-data semantics | Fix schema/contract and plan migration |
| SDK auto-capture | May receive IP, device ID, URL outside need | Keep only minimal events per purpose |
| Log full request | May copy email/password/token | Do not log raw payloads; test error paths |
| Production dump for staging | Creates unneeded real-data copies | Use synthetic data and restrict exceptions |

**Important reminder:** If account creation has specific legal or technical requirements for age verification, fraud, or authentication, collecting a field can be examined under a **defined specific purpose**. Never assume date of birth or phone must always be removed in every application.

### 17.3. Self-Evaluation Criteria

A solution meets expectations when it:

- Clearly distinguishes **user-provided**, **prefill**, **backend default**, **DB default**, and **SDK-generated values**.
- Does not confuse "inaction" with an affirmative choice; specifies provenance and timing when evidence is required.
- Correctly identifies fields that can be **omitted or deferred**.
- Covers **requests, storage, events, logs, exports, backups, vendors, and tests**.
- States responsibilities, review triggers, practical testing, and historical data scope requiring assessment.
- Does not invent legal obligations or fixed retention counts for all data types.

## 18. Default Value Review Checklist

- [ ] Inventoried defaults across UI, backend, database, SDKs, analytics, events, logs, and pipelines.
- [ ] Each default has a clear purpose, owner, and necessity rationale.
- [ ] User-confirmed values are distinguished from prefill, inferred values, and system defaults.
- [ ] Missing/null/empty/false/zero semantics are defined properly for CREATE, PATCH, and consumers.
- [ ] No personal or private data is auto-populated just to satisfy schemas.
- [ ] Sharing/tracking options do not rely on presets as proof of choice.
- [ ] Processing conditions and transparency requirements are evaluated under applicable policies/laws.
- [ ] Direct, indirect personal data and inference risks from SDK defaults are checked.
- [ ] APIs/DTOs accept and transmit only purpose-needed fields; never serialize whole objects.
- [ ] Database defaults/migrations do not create fake states or lose provenance.
- [ ] Tests exist for user inaction, legacy clients, and historical data.
- [ ] Logs, traces, retries, queues, BI, and exports do not receive extra sensitive fields by default.
- [ ] All copies, recipients, retention, and deletion paths are updated in inventory/data maps.
- [ ] Backup restores and staging/test are controlled, preferring synthetic fixtures.
- [ ] Impacts on masking, access rights, label classification, and sharing are reviewed.
- [ ] Reviews record keep/change/remove/defer decisions, owners, evidence, and re-review triggers.

**Key Takeaway:** **Default value review is not just checking which boxes are pre-ticked.** It is the discipline of inspecting every behavior a system generates automatically **when the user has not supplied or selected anything**. A system respects minimization when it **neither auto-collects unneeded data, nor fabricates choice evidence, nor silently propagates extra copies**, and when retained data is classified, protected by access/masking controls, governed by retention, and verified for deletion throughout its lifecycle.
