# Minimized field count

In the **Metrics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Minimized field count** is a metric tracking **the number of data fields removed from collection, reading, processing, storage, or sharing at a defined boundary** through data minimization policies. It turns the goal "process only necessary data" into a countable, verifiable change; however, **a reduced field count does not automatically prove policy compliance**, deletion of all copies, or proportional risk reduction.

Module context: designing data classification policies from **inventory and sensitivity labeling to purpose and sharing scope**, applying masking, collection restriction, retention, deletion, and protecting **logs, copies, and test data** across the full lifecycle. Accordingly, measure field counts **by purpose, actor, action, recipient, source/target boundary, and contract version**; compare the same population, keep Unknown/unobserved data separate, and verify that removed fields truly do not cross the protected boundary.

For example, a delivery-status API needs only `orderRef`, `deliveryStatus`, and `estimatedDeliveryAt`. The old version returned `recipientPhone`, `shippingAddress`, `supportNote`, `paymentCredentialRef`, and more; developers switched to an output DTO allowlist and query projection. After the change, the API exposes fewer fields. Yet if full requests/responses are still logged at the gateway or full entities still go out over Kafka, the metric must state **reduced at the API response**, never "removed from all systems."

> **Principle:** Count accurately **field identities removed because they are unnecessary for an approved purpose**, verify on the **data plane**, preserve **necessary-field completeness**, and reconcile **sensitive residual fields, downstream copies, and retention/deletion**. An API returning fewer fields due to a serializer bug, lost detector permissions, or broken feature is **not** a minimization achievement.

All figures and configurations here are academic illustrations, not universal metric targets or legal mandates; real policies and exceptions must be approved by data/business owners together with security/privacy/records and platform owners in context.

## 1. Learning outcomes

After this lesson, learners can:

1. Define Minimized field count and distinguish it from counts of records, bytes, copies, labels, masked fields, and removed values.
2. Select the right unit — **schema field**, semantic field, field occurrence, or field–copy edge — for the measurement goal.
3. Write a metric contract specifying **purpose, actor, action, boundary, baseline, current, necessary allowlist, versions, numerator/denominator, evidence, and Unknown**.
4. Compute absolute minimized field count, reduction rate, excess current field count, required-field completeness, and newly added fields.
5. Explain why a pretty count is insufficient: sensitive residual fields leaking, sources still running `SELECT *`, untested paths, or data remaining in events/backups.
6. Track nested JSON paths, arrays, dynamic maps, aliases, optional fields, GraphQL/Proto variants, and source-to-sink lineage.
7. Measure field minimization across forms, API requests/responses, SQL, messages, logs/APM, SaaS exports, warehouses/analytics, AI/RAG, and nonproduction.
8. Combine C/I/A classification, purpose, recipient rights, and necessity to distinguish high-risk excess fields.
9. Produce auditable **SQL/PostgreSQL, Java/Spring Boot, YAML/JSON Schema, Prometheus/PromQL, and Mermaid** examples.
10. Design positive/negative tests, CI schema gates, runtime canaries, and drift monitoring.
11. Apply remediation, auditing, and retention/hold/deletion/copy verification when field oversharing occurred.
12. Present measurement results with population sizes, limitations, and accountability rather than claiming "100% compliance."

## 2. What Minimized field count is and is not

Suppose a baseline response schema has 12 leaf fields. After a purpose-aligned redesign, the response has 5 fields; 7 baseline fields are removed with business approval and runtime verification. **Minimized field count = 7** at that exact endpoint/profile/version. If a field is hidden only in the UI while the JSON stays unchanged, **backend response minimization count = 0**.

| Metric | Answers | Does not prove |
|---|---|---|
| Baseline field count | How many field identities were at the boundary before change? | That every field was needed |
| Current field count | How many fields are at the boundary now? | That all fields are approved |
| Minimized field count | How many baseline fields were intentionally removed and verified? | That old copies disappeared |
| Current excess field count | How many fields currently sit outside the approved allowlist? | How many times they were emitted |
| Required-field completeness | Are mandatory fields still present? | Business correctness in all cases |
| Sensitive excess field count | Excess fields belonging to sensitive/unknown classes? | Exact quantified risk amount |
| Output-field reduction ratio | Share of baseline fields validly removed | Proportional drop in bytes, tokens, or records |
| Field–copy exposure | Across how many recipient/copy paths does a field appear? | That all paths were enumerated |
| Record disposition | Were records/copies handled per retention/deletion? | That this is schema minimization |

### 2.1. Fewer fields is not always an improvement

If a service returns HTTP 500 instead of a status object, error responses contain fewer fields because no data is returned. If a scanner fails and misses hidden fields, counts drop artificially. Mark Verified only when **the legitimate business flow works, observation is sufficient, and policy is satisfied**.

### 2.2. "Field" differs from "value"

Column `recipientPhone` is one field even across one million rows. When measuring schema-level identity, removing the column from a response counts once. Measuring field occurrences across many requests is a different unit requiring its own count and denominator.

### 2.3. Reading less differs from sharing less

SQL `SELECT` of three columns reduces read-level exposure; a controller serializing three fields while the repository runs `SELECT *` reduces only output. Never double-count the same field in one metric unless explicitly defined as multi-boundary.

## 3. Why track this metric?

Field count evaluates the **necessity principle** feature by feature, catches regressions when SDKs/APIs add fields, compares before-and-after at the same boundary, and drives developers to put field allowlists in code/tests. It also forces teams to justify each field's **purpose**, rather than merely labeling or encrypting everything.

| Decision | Metric value | Additional check |
|---|---|---|
| Remove `dateOfBirth` from signup | Input count drops | Server truly neither accepts nor stores it |
| Remove `rawPhone` from order-status DTO | Output count drops | Source queries and logs carry no raw phone |
| Switch event from full entity to status-only | Event field count drops | Consumers, DLQs, old events |
| Eliminate SQL `SELECT *` | DB projection count drops | Actual query shape |
| Stop sending prompt history to external model | Tool payload fields drop | Provider recipients/copies |
| Mask phone numbers in UI | Visible representation changes | Backend may still send raw |
| Tokenize customer ID | Raw representation changes | Token reversibility/linkability |
| Delete expired records | Record/copy count drops | Does not shrink schema field count |
| Replace production test dump with synthetic | Raw sensitive copies drop | Test data governance |
| Disable full request logging | Log attribute count drops | Collector/APM/vendor sinks |

### 3.1. Do not optimize this metric in isolation

Dropping 20 required fields breaks features and causes data quality/Integrity harm. Pair the metric with business acceptance, authorization, and correctness checks.

### 3.2. Do not use a percentage as a "safety" score

One exposed credential field is far worse than many removed Public fields. Report sensitivity/risk breakdowns, remaining excess fields, and exposure paths instead of concluding from one percentage.

## 4. Choosing the measurement boundary

A **boundary** is where data crosses and is recorded: client→API, API→service, service→DB, service→client, service→broker, broker→warehouse, app→logs/APM, source→exports, production→test, retriever→AI model, source→vendor.

Example for a feature:

~~~mermaid
flowchart LR
  A["Client form"] --> B["API validation + purpose filter"]
  B --> C["Service with verified actor"]
  C --> D["SQL column projection"]
  D --> E["Source data"]
  C --> F["Minimal response DTO"]
  C --> G["Minimal event DTO"]
  C --> H["Metadata-only logs"]
  G --> I["Broker and consumers"]
  F --> J["Authorized client"]
  K["Trusted labels + purpose + policy"] -. "verify" .-> B
  K -. "verify" .-> F
  K -. "verify" .-> G
  L["Tests and runtime evidence"] -. "observe" .-> D
  L -. "observe" .-> F
  L -. "observe" .-> G
  L -. "observe" .-> H
~~~

### 4.1. Metrics have concrete boundaries

When an API drops raw fields, record `MINIMIZED_FIELD_COUNT boundary=API_RESPONSE`. If the broker still emits the full entity, `EVENT_PAYLOAD` count is unchanged and requires separate remediation.

### 4.2. Actor and purpose must be clear

`READ_MASKED` for support, `READ_RAW` for a courier on an assigned task, and `VIEW_STATUS` for a customer have different field sets. Never mix them into a blurry average.

### 4.3. Environment, version, and time

Production API v1 baseline cannot be compared directly with staging GraphQL query v2 if schemas/actions differ. Include `deploymentRef`, `schemaRef`, `environment`, `snapshotAt`, and `metricPolicyVersion`.

## 5. Counting units and granularity

| Unit | Meaning | When used |
|---|---|---|
| Logical field | A concept such as `recipientPhone` | Governance/lineage |
| Contract leaf path | JSON Schema/Proto/OpenAPI path | API contract CI |
| Runtime field key | Field emitted in a payload | Observability/testing |
| Field occurrence | One field appearing in one row/event | Volume behavior |
| DB projection column | Actual column/expression read | Query minimization |
| Event field/version | A payload field of an eventType/version | Messaging |
| Log attribute | Field appearing in a log/span | Log minimization |
| Field–recipient edge | One field going to one consumer | Sharing scope |
| Field–copy edge | Field existing inside one copy | Lifecycle/inventory |
| UI control | Input/display component | UX collection vs actual network |

### 5.1. Keep units consistent

Do not divide "7 leaf fields removed" by "1 million records." Those are incompatible units. Do not combine fields from schema A and bytes from schema B into one ratio.

### 5.2. Containers vs leaves

A JSON object `customer` containing `contact` and `phone`: counting both parent and child double-counts; schema-level metrics should count only **canonical leaf paths**, tracking containers separately if needed.

### 5.3. Physical copies differ from logical fields

The same `recipientPhone` in primary DB, Redis, Kafka, warehouse, CSV, and backups is one logical concept across six **field–copy edges**. Reducing field identities at the API does not automatically revoke those other edges.

## 6. A reproducible metric contract

Example contract for an order-status API:

| Property | Illustrative value |
|---|---|
| metric_id | MINIMIZED_FIELD_COUNT_V1 |
| metric_owner | Data owner + application owner |
| feature/purpose | Customer tracking / view delivery status |
| actor/action | Verified customer / GET_ORDER_STATUS |
| boundary | Service → authenticated client HTTP response |
| unit | Distinct canonical leaf field identity |
| baseline | Deployed v1 response/schema snapshot |
| current | Deployed v2 response/schema snapshot |
| required_allowlist | orderRef, status, estimatedDeliveryAt |
| numerator | Baseline fields verified absent due to approved minimization |
| denominator | Eligible baseline fields within same profile |
| validation | Contract + runtime success/error paths, consumer and gateway scope |
| status | VERIFIED/PARTIAL/UNKNOWN with evidence |
| versions | Schema, deployed app, taxonomy, purpose, metric policy |
| time | Baseline time, verification time, snapshot watermark |
| exclusions | Documented, approved, and reported separately |
| complement | Current excess, required completeness, sensitive residual |

### 6.1. Metric owner differs from dashboard consumer

Business/data owners decide field need-to-know; developers measure/enforce, security/privacy review risk and enforcement; dashboard admins cannot unilaterally downgrade labels or grant field exclusions.

### 6.2. Contract changes must be flagged

A new field becoming required for an approved feature increases current count. Do not treat it as a regression if approved functional scope changed; rebaseline per policy and preserve like-for-like trends.

### 6.3. Null does not prove field absence

If JSON returns `recipientPhone:null`, the field key still exists. If an SDK sends `phone` in the request and the server drops it, server processing still received the data; measure at the collection boundary, not just final storage.

## 7. Formulas: removed, excess, added, and retained

Let:

- \(B\): set of baseline fields at the exact boundary/profile.
- \(C\): set of currently observed/declared fields at that boundary, after reconciling dynamic paths and versions.
- \(N\): set of approved necessary fields.
- \(V\subseteq B\): set of fields verified **absent from the boundary** due to valid minimization changes.
- \(U\): unobserved areas / insufficient evidence.

\[
M_{\mathrm{verified}}=|V|,\qquad
M_{\mathrm{candidate}}=|B\setminus C|.
\]

Only when scope is complete, functionality remains valid, field identity mapping is accurate, and no alternate-path leaks exist at the measurement boundary can we set \(V=B\setminus C\).

When \(|B|>0\), the ratio is:

\[
R_{\mathrm{minimized}}=\frac{M_{\mathrm{verified}}}{|B|}\times100\%.
\]

When \(|B|=0\), the ratio is **N/A**, not 100%. Additional sets:

\[
E=C\setminus N,\quad
A=C\setminus B,\quad
K=C\cap N.
\]

- \(|E|\): current excess fields.
- \(|A|\): newly appeared fields.
- \(|K|\): necessary fields still present; \(|K|/|N|\) is **necessary-field completeness** when \(|N|>0\).

### 7.1. Do not count losing required fields as an "achievement"

A bug dropping `status` from the response raises \(B\setminus C\) yet violates purpose. Before marking Verified, test \(|K|=|N|\) in the applicable profile and positive business behavior.

### 7.2. Discrete counts do not show traffic volume

Removing `phone` from 1 API version is one field identity, even if the API serves 10 million requests. Add occurrence/traffic metrics to see exposure reduction by volume.

### 7.3. Unknown does not become zero

If runtime sampling misses an optional `rawPhone` while untested paths remain, keep PARTIAL/UNKNOWN and exclude from V. Define coverage/evidence per the metric contract.

## 8. Numerical example with a delivery API

Suppose the baseline has 11 fields:

| Field | Required for status | Illustrative label | v2 |
|---|---|---|---|
| `orderRef` | Yes | Linkable/Internal | Keep |
| `status` | Yes | Internal | Keep |
| `estimatedDeliveryAt` | Yes | Internal | Keep |
| `recipientName` | No | Confidential | Remove |
| `recipientPhone` | No | Confidential | Remove |
| `shippingAddress` | No | Confidential | Remove |
| `supportNote` | No | Unknown/Restricted review | Remove |
| `paymentCredentialRef` | No | Restricted | Remove |
| `customerEmail` | No | Confidential | Remove |
| `internalRiskScore` | No | Derived/Restricted | Remove |
| `rawPartnerMetadata` | No | Unknown | Remove |

After the fix, the response functions properly with the three required fields. Once verified at that exact boundary, **minimized field count = 8**, baseline=11, current=3, reduction≈72.73%, current excess=0, necessary completeness=3/3. This number **does not** assert that those 8 fields were deleted from the database or backups.

### 8.1. One sensitive residual changes the conclusion

If JSON still returns `paymentCredentialRef`, minimized count=7 and high-risk excess=1. Despite a large percentage drop, this remains a triage finding.

### 8.2. Fixing the response does not fix DB projection

If the repository still runs `SELECT *`, the output metric improves while the `DB_READ` metric does not. Only when the query selects those three fields is there separate verified DB reduction.

### 8.3. Event v1 and legacy clients

If the service still emits full `OrderEntity` to event consumers, the event payload is not minimized. If old v1 clients remain served, report those cohorts and populations separately.

## 9. Baselines require evidence and versioning

### 9.1. Where do baselines come from?

- Approved OpenAPI/AsyncAPI/Proto/JSON Schema contracts.
- Production-like runtime response/payload samples using synthetic test inputs.
- Database query/projection snapshots (without raw bind values).
- Event schema versions and retained historical payload shapes.
- Log/APM attribute allowlists and observed metadata schemas.
- Data catalog/lineage field identities.

### 9.2. Do not take baselines from screenshots

UI may hide fields that remain in JSON. Developers misremember old schemas, or generated code holds unused fields; require source/readback evidence.

### 9.3. Feature changes affect comparisons

An approved requirement adding `deliveryWindow` raises current field count. Note `scope changed / approved additions` and compare like-for-like rather than forcing counts to strictly fall.

### 9.4. No baseline available

If none exists, measure **current unnecessary fields** and establish a prospective baseline. Never fabricate "20 removed" without historical evidence.

### 9.5. Rollbacks resurrect fields

Post-release, an old serializer/route version may be rolled back or replayed; verified results must be monitored for drift and time validity.

## 10. Denominator, exposure population, and scope

A field-reduction rate is measured over **eligible baseline leaf fields** of that profile, not every field in the database. Unobservable sources must be reported outside the ratio.

### 10.1. Different denominators

- Reduction rate → \(|B|\).
- Excess proportion → \(|C|\) or an explicitly documented approved population.
- Necessary completeness → \(|N|\).
- Sensitive baseline reduction → baseline fields with trusted sensitive labels.
- Runtime field occurrences → observed eligible responses/events.
- Source coverage → planned sources/operations with scan capability.

### 10.2. Do not exclude Unknown

An unclassified column remains a baseline field; it does not turn Public automatically. Unknown sensitivity and unavailable sources require separate counts.

### 10.3. Healthy connector ≠ full field coverage

An API scanner may test one happy-path payload while missing GraphQL nested fields, error bodies, and optional variants. Report scan mode, scope, watermarks, and PARTIAL rather than claiming 100%.

## 11. Canonical field identity and avoiding miscounting

In distributed systems, one concept may carry multiple names: `recipientPhone`, `mobile`, `contactNumber`, or `contact.phone`. A naive name diff reports **removed=1, added=1** while raw data stays exposed.

### 11.1. Required identity layers

- **Logical concept**: what data the field represents (recipient phone, address, status).
- **Source origin**: table/column/schema-path/producer `fieldRef`.
- **Contract field**: output path, schema version, action, recipient.
- **Transformation**: raw, masked, derived, tokenized, aggregated, dropped.
- **Classification/purpose**: label source, owner, approved processing purpose.
- **Boundary**: where the field is received and used.

### 11.2. Alias example

If SQL selects `recipient_phone AS mobile` and the API renames `recipientPhone` to `mobile`, the count of "removed" field names might look like 1 while **semantic raw phone removed = 0**. Field-lineage evaluators must detect aliases and check approved purposes.

### 11.3. One field across multiple copies

The same `recipientPhone` in primary DB, Redis, Kafka, warehouse, CSV, and backups is one logical concept yet six **field–copy edges**. Field-identity reduction at the API does not automatically revoke those other edges.

### 11.4. Do not embed raw identities in fieldRef

Use governed opaque `fieldRef`/`sourceRef`/`schemaPathRef`; keep `customerPhone`, emails, and full URIs/object paths containing PII out of metric labels. Restrict catalog mappings via IAM while publishing only aggregates to monitoring.

## 12. Nested JSON, arrays, optional fields, and dynamic schemas

A JSON response has object `recipient`, array `packages[]`, and conditional fields. Counting parents alongside leaves double-counts one logical input.

~~~json
{
  "orderRef": "ORDER_FAKE_123",
  "recipient": {
    "name": "SYNTHETIC_NAME",
    "phone": "SYNTHETIC_PHONE"
  },
  "packages": [
    {
      "status": "IN_TRANSIT",
      "weightClass": "STANDARD"
    }
  ]
}
~~~

By **leaf schema paths**: `orderRef`, `recipient.name`, `recipient.phone`, `packages[].status`, `packages[].weightClass` = 5. Do not add `recipient`/`packages` containers unless defining a separate container-field count metric.

### 12.1. Optional fields absent in samples

`rawPhone` may appear in JSON only when `taskActive=true`; testing one `taskInactive` response misses `rawPhone`. Use schema allowlists, variant coverage, and runtime tests across all authorized/denied states.

### 12.2. Empty arrays

`packages=[]` has zero item-field occurrences in that payload, yet schema fields `packages[].status` and `packages[].weightClass` still exist. Separate schema counts from observed occurrence counts.

### 12.3. Unbounded maps

A `Map<String,Object>`, dynamic JSONB key, or permitted `additionalProperties` can admit new fields unknown to the registry. Flag `UNKNOWN_DYNAMIC_KEYS`, enforce field-naming constraints, allowlists, and source observations; never report "3 fields Verified" when arbitrary payload extensions exist.

### 12.4. GraphQL, Proto, and aliasing

GraphQL nested resolvers can return raw fields per selection set; Proto field numbers retain semantics across renames; JSON union variants carry distinct field sets. Choose canonical source field identities and versioned contract paths to prevent mistaken removals.

### 12.5. Flattening/merging does not necessarily minimize data

Concatenating name/phone/address into one free-text string `contactSummary` lowers schema field count from 3 to 1 without **reducing shared information content**. Require semantic/content checks and never reward fake reduction ratios.

## 13. Distinguishing field removal, null, masking, hashing, tokenization, and encryption

Some actions alter representation without genuinely minimizing raw data at every boundary.

| Transformation | Counts toward minimized field count? | Caveats |
|---|---|---|
| Omit field from response at boundary | Possibly, if verified and approved | Old copies/other routes differ |
| Remove input field from form *and server* | Yes, at collection boundary | SDKs/background collectors |
| Server rejects unapproved request fields | Not collected in accepted flow | Do error logs echo input? |
| `field: null` | Usually **not counted as removed** at schema level | Key remains; raw input upstream? |
| Empty string | No | Field remains; semantics may differ |
| CSS blur/hide on frontend | Does not count as backend output removal | Network payload stays raw |
| Masked phone | Representation change, not field removal | Partial identifier/linkability |
| Redacted text/document | May reduce content/exposure, not field count | Hidden metadata/layers |
| Hashed email/phone | Not removed/anonymous by default | Dictionary/linkability risks |
| Tokenized identifier | Raw representation changed | Lookup table ACL/lifecycle |
| Field-value encryption | Not minimization | Secrets/keys/access still exist |
| Aggregated derived count | Raw fields may stay out downstream | Small-cohort inference |
| Pseudonymization | Not anonymous by default | Re-identification risk |
| Delete source column | Schema count changes | Backups/CDC/materializations may remain |

### 13.1. Report two metric families side by side

**Field count reduction** for physical/logical fields removed from a boundary; **raw-sensitive representation reduction** for fields shifted to masked/derived/tokenized. Never inflate `fieldRemovedCount` with `maskedCount`.

### 13.2. A field still read before being dropped

If the server runs `SELECT *` and then maps an output DTO, response fields shrink while database reads and in-process exposure remain. Track a separate `DB_READ` projection metric and app memory/log risk review.

### 13.3. Never promise anonymity

Hashed phones or tokenized `customerId` values can still link back to individuals; changing representation reduces one vector of exposure while data rights, source lineage, and retention obligations remain.

## 14. Classification, purpose, and actor-specific necessity

A field is "excess" only when unnecessary for the **business purpose and approved action/recipient scope**, not merely because it is Confidential.

| Task/actor | Needed fields | Unneeded fields | Boundary |
|---|---|---|---|
| Customer viewing status | `orderRef`/status/ETA | `recipientPhone`, `riskScore` | Customer API response |
| Support verifying case | `caseRef`/status/masked contact | Full payment credential | Support UI/API |
| Courier delivering | `taskRef`, task-scoped contact | `internalRiskScore` | Courier task API |
| BI late-delivery stats | Grouped status/count | Raw phone/address | Warehouse/report |
| Payment reconciliation | Authorized transaction refs | Customer support note | Payment job |
| Security diagnostics | `routeTemplate`/statusFamily/duration/errorCategory | Request body/tokens | Logs/APM |
| RAG support bot | Approved status/tool summary | Unrestricted DB rows | Model context |
| Synthetic integration tests | Fake identifiers/status | Prod personal records | Nonproduction |

### 14.1. Sensitivity labels do not replace necessity

A phone number may be necessary for an active courier task yet excess for a status API. Conversely, an Internal-only field may still be unnecessary for a task and should be dropped.

### 14.2. C/I/A and Integrity

Removing `paymentStatus` from an update form prevents mass assignment (Integrity) in addition to Confidentiality. Yet dropping `status` from a valid response breaks Availability/correctness. Evaluate full C/I/A and business impact.

### 14.3. Purpose and consent context cannot be inferred from field name

An email used for invoicing has a different basis/context than an email used for marketing; field count matches while purpose differs. Contracts must bind `purposeRef`, `authorizedRecipientRef`, and action.

### 14.4. Unknown policy is a blocker

If the data owner has not approved whether `supportNote` can be dropped, developers must not invent allowlists arbitrarily. Record `NEEDS_OWNER_REVIEW` and handle conservatively rather than turning "not observed" into compliant.

## 15. Measuring across the lifecycle without blind summation

The data lifecycle spans: collection → storage → processing → sharing → copies → retention/disposition. Because the same logical field crosses multiple boundaries, report a **matrix**.

| Boundary | Baseline | Current | Removed verified | Residual risk |
|---|---:|---:|---:|---|
| Customer form request | 7 | 4 | 3 | Input validation/log review |
| Database read projection | 11 | 5 | 6 | Query variants/joins |
| Order status API output | 11 | 3 | 8 | Older versions |
| Delivery event schema | 10 | 5 | 5 | DLQs/history |
| App diagnostic log | 9 | 4 | 5 | Gateway/APM |
| Partner webhook | 8 | 6 | 2 | Contract/recipient review |
| BI report | 12 | 4 | 8 | Small-cell inference |
| Test dataset | 12 | 5 synthetic | Not directly comparable | Raw data elimination by copy |

Figures are **independent and illustrative**. Do not sum 3+6+8+5+5+2+8 to claim "37 unique fields" because the same field can be removed at multiple boundaries. Report **verified field–boundary reductions** only if the unit is explicitly defined as field×boundary.

### 15.1. Schema field count vs per-request occurrence

In an event stream, fields per schema may drop while event frequency climbs; total sensitive occurrences may not drop. Volume/occurrence measurement requires a separate population.

### 15.2. Storage retention is not field reduction

Deleting 5 million expired rows on schedule does not shrink schema count by 1 field. Use record/copy disposition metrics instead of turning them into Minimized field count.

### 15.3. Copies and restorative data

If a source column is deleted while backups remain, report "source schema field removed" alongside accurate copy statuses (`VERIFIED/PENDING/HELD/UNKNOWN`).

## 16. Collection minimization: web forms, mobile SDKs, and API inputs

Data minimization starts before data reaches the server. A form may omit `birthDate` while a mobile SDK/analytics library still collects it, or a hidden HTML input still submits it in the request.

### 16.1. Input field allowlist

An endpoint creating a tracking subscription accepts only:

~~~json
{
  "orderRef": "ORDER_FAKE_123",
  "notificationPreference": "PUSH"
}
~~~

Do not accept `recipientPhone`, `address`, or payment credentials if purpose and identity are already satisfied. The server must not merely ignore them in display; it must reject/ignore unapproved properties per approved contract without logging raw inputs.

### 16.2. Server-side enforcement

- Use request DTOs instead of JPA entity binding.
- Never trust client-supplied `purpose=ALLOWED`, `tenantRef`, or `classification=PUBLIC`.
- Validate max lengths, nested data, field types, and unknown properties.
- Derive scope from the verified principal context, not from request body authority.
- Do not echo offending inputs in HTTP errors.

### 16.3. Common input counting errors

If a field is removed from the UI while the server still accepts it optionally, the input contract is not minimized. If the server parses the raw body before dropping fields prior to DB storage, the collection boundary still received the data. If an SDK sends unapproved device identifiers, form field counts miss the leak.

### 16.4. Positive acceptance

Any ticket reducing input fields must verify the business flow still completes; remaining required fields must not break validation. For `PATCH`, absent/null/empty have distinct semantics — avoid unintentionally clearing data when removing fields.

## 17. Java/Spring Boot: request DTOs and strict input boundaries

The illustrative snippet uses Spring Boot 3 / Jakarta Validation. Verify Jackson settings in your actual version/application; validation annotations alone do not enforce purpose policies, authentication, or authorization.

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public enum NotificationPreference {
    PUSH, EMAIL_DISABLED
}

@JsonIgnoreProperties(ignoreUnknown = false)
public record TrackingSubscriptionRequest(
    @NotBlank @Size(max = 80) String orderRef,
    @NotNull NotificationPreference notificationPreference
) {}
~~~

**Note:** `@JsonIgnoreProperties(ignoreUnknown = false)` signals intent not to ignore unknowns, yet **does not guarantee Jackson fails in every configuration**. Verify the mapper enables `FAIL_ON_UNKNOWN_PROPERTIES` or equivalent schema validation, and test actual HTTP behavior.

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;

@Configuration
public class StrictJsonBindingConfig {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer strictUnknownProperties() {
        return builder -> builder.featuresToEnable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
    }
}
~~~

### 17.1. Strictness must fit each endpoint

Some read endpoints carry backward-compatible optional fields; sensitive mutations usually require strict DTOs. Do not flip global configuration without checking system-wide compatibility; examples serve to help teams understand and test actual application behavior.

### 17.2. Unknown property test

A `POST` payload containing `paymentCredentialRef` or `ownerRole` must be rejected per contract, never update persistent entities, and never leave raw values in application/gateway logs.

### 17.3. Do not log bodies on validation failure

Exception handlers should return bounded codes (`INVALID_FIELD`/`SCHEMA_REJECTED`) without echoing the full payload. Logging raw invalid bodies means removing fields from accepted DTOs failed to minimize processing at the log boundary.

## 18. Output minimization: DTOs and response profiles

A server needing only status can return:

~~~java
import java.time.OffsetDateTime;

public enum DeliveryStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED
}

public record OrderStatusView(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}
~~~

### 18.1. Do not return entities and hide them on the frontend

Even if CSS blurs or React skips rendering `phone`, the raw object remains in the network panel, browser cache, Redux/devtools, and extensions.

### 18.2. Field-level authorization

`READ_MASKED` and `EXPORT_RAW` must be separate actions. A support agent may view a masked phone on an assigned case without holding raw export rights; a customer's status DTO needs no phone at all.

### 18.3. Projection and serialization

DTOs constrain output shapes; the data layer should also project only necessary columns whenever feasible. If object mappers use `@JsonAnyGetter` or dynamic properties, contract tests must catch newly exposed fields.

### 18.4. HTTP errors and pagination metadata

A 3-field success response still leaks if error bodies echo full invalid inputs, pagination metadata includes raw contacts, or debug stack traces leak. Contract and runtime tests must cover these variants.

## 19. SQL: filter early, project exact columns

### 19.1. Unminimized baseline query

~~~sql
-- Anti-pattern: reads all columns into service memory.
SELECT *
FROM order_status_read_model
WHERE order_ref = :order_ref;
~~~

### 19.2. Minimized query

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.visibility_state = 'ACTIVE';
~~~

### 19.3. Row scoping does not replace column projection

A `SELECT` of 3 columns without tenant/record authorization leaks another customer's status. Conversely, a tenant-scoped `SELECT *` still reads excess columns. Both controls complement each other.

### 19.4. Aggregate and derived queries

`COUNT(*)` does not return raw fields, yet small-cohort results can re-identify individuals. Filter by authorized tenant/record before aggregating, and protect query logs from recording raw binds.

### 19.5. Field counts in SQL expressions

`SELECT CONCAT(name, ':', phone) AS contactLine` packs two sensitive concepts into one projected column. Reducing column count from 2 to 1 does not reduce information; semantic lineage and detector reviews remain mandatory.

## 20. Event/message minimization: producer to consumer

A `DeliveryStatusChanged` event typically needs only `eventRef`, `orderRef`, `status`, `occurredAt`, `schemaVersion`; do not emit full `OrderEntity` to all subscribers.

~~~java
import java.time.Instant;

public record DeliveryStatusChanged(
    String eventRef,
    String orderRef,
    DeliveryStatus status,
    Instant occurredAt,
    String schemaVersion
) {}
~~~

### 20.1. Count body, key, and headers separately

Kafka message keys may hold phones/emails; headers may carry contacts, tenant tokens, or secrets. "Event body has only 5 fields" does not prove the entire message envelope is safe.

### 20.2. Schema versions and runtime payloads

One topic may hold v1 full entities and v2 minimal DTOs. Track event-type/version/path-specific metrics; older messages in DLQs/retention remain copies requiring governance.

### 20.3. Consumer mappings and optional fields

Dropping a field needed by a consumer for a valid purpose breaks downstream systems; coordinate migrations/versioning. If a consumer still retains v1 event archives, do not claim all copies are minimized.

### 20.4. Idempotency, ordering, and replay

Replaying an old event after deletion can resurrect deleted contacts if consumers ignore current tombstones. This is a lifecycle risk; reducing field counts on new producers does not resolve historical replay.

## 21. Logs, metrics, traces, and error paths

Logging is a **data recipient**. A 3-field request DTO means little if an HTTP interceptor logs bodies and `Authorization` headers, turning observability into a sensitive copy.

### 21.1. Baseline attribute inventory

Enumerate event-type names, structured fields, trace attributes/baggage, gateway access logs, ORM bound params, HTTP client wire logs, exception/error summaries, and CI test reports. Never merely grep `log.info` in source code.

### 21.2. Minimize at the producer

Diagnostic events typically need only `routeTemplate`, `statusFamily`, `durationMs`, bounded `errorCategory`, and an opaque `requestRef` — never raw URLs/queries/bodies/headers, phones/emails, tokens, or AI prompts.

~~~json
{
  "eventType": "ORDER_STATUS_LOOKUP",
  "routeTemplate": "/v1/orders/{orderRef}/status",
  "statusFamily": "2xx",
  "durationMs": 24,
  "errorCategory": null,
  "requestRef": "random-opaque-ref"
}
~~~

### 21.3. Sampling does not remove sensitive fields

Cutting sampling from 100% to 1% reduces occurrences, **not** field identity exposure, if sampled spans still carry tokens. Strip raw fields before sampling.

### 21.4. Mandatory audits must not be lost to minimization

Security audits may need `verifiedActorRef`/`action`/`resourceRef`/`decision`/`timestamp`; do not sample them alongside diagnostic traces. Minimize values while preserving completeness and Integrity under approved audit obligations.

### 21.5. Metric labels themselves create exposure

A Prometheus series label `customerPhone`/`orderRef`/`email` builds a high-cardinality index capable of linking users; stick to bounded dimensions like `source_type`, `environment`, `boundary`, `risk_tier`, and `verification_state`.

## 22. Caches, exports, backups, and retained data copies

A field removed from new responses may still live in browser caches, Redis, CSV exports, warehouses, SaaS partners, Kafka DLQs, or backups. Report **current field counts at a boundary** separately from **disposition outcomes for copies**.

### 22.1. Field-level copy ledger

For removed sensitive fields, data owners need `sourceRef`/`fieldRef`, `copyRef`/version, recipient, classification, purpose, `retentionRuleRef`, hold state, and expected disposition. Use controlled refs; never copy raw values into tickets.

### 22.2. Historical payloads

Producer v2 no longer emits `rawPhone`, yet Kafka v1 events remain inside the retention window. Passing a schema diff does not delete old events. Enforce policy-defined expiry, restricted access, DLQ handling, and replay gates honoring current deletion/correction tombstones.

### 22.3. Backups may be legitimately retained

Immutable backups under approved recovery schedules or legal holds may not permit immediate physical erasure; never destroy shared encryption keys or vaults indiscriminately to improve KPIs. Record `HELD`/`RETAINED_APPROVED`, restore controls, and next review date.

### 22.4. Revoking links does not recall downloaded files

A recipient already downloaded the CSV. Disabling a signed link stops future downloads without erasing external copies. Partner disposition uses `VERIFIED`/`PENDING`/`HELD`/`UNKNOWN` with scope/limitations; never add it to API field removal.

### 22.5. Do not double-count unique fields across copies

If `rawPhone` is removed from both REST and Kafka, report 2 **field–boundary reductions** if that is the unit, yet only 1 logical concept. Never claim 2 unique personal data fields were globally erased.

## 23. Development, testing, and synthetic data

Nonproduction is not automatically Public. Moving a production snapshot to staging, CI, laptops, or remote workspaces multiplies raw data copies.

### 23.1. Synthetic-by-default

Tests use fake identifiers, phone/email markers, and synthetic tenants. Block real email/SMS delivery and production credentials. A schema may keep all 11 fields with newly generated values: **do not call those 11 fields removed**, since the unit is field identities rather than real values.

### 23.2. Approved production-like subsets

If a representative dataset is necessary, require owner/purpose approval, field minimization, re-identification review, IAM/region/expiry, copy inventory, and a deletion plan. Taking 1% of production records does not automatically anonymize them.

### 23.3. CI and local artifacts

Browser screenshots, request dumps, test reports, IDE heap dumps, Git history, build caches, and cloud-synced Downloads are potential copies. A new test avoiding raw bodies does not erase older artifacts.

### 23.4. Verification

Test that developer roles cannot read production, synthetic canaries never leak into CI logs, preview environments lack production secrets, and old artifacts have real disposition/hold evidence. A 403 source scan is Unknown, not zero raw field exposure.

## 24. Analytics, BI, and derived outputs

A BI report needs only daily counts, yet ETL runs `SELECT *` on customer orders. Aggregate at the source to keep raw phones/addresses out of staging and reports.

### 24.1. Field identities vs information content

SQL `CONCAT(name, phone) AS contactLine` shrinks two columns into one while carrying both sensitive concepts. Counting reduced projection columns is insufficient: require transformation lineage, derived sensitivity, and content/inference reviews.

### 24.2. Small-cohort inference

A count=1 in a tiny region can expose an individual even without direct IDs. Aggregated output is not automatically Public; apply release/suppression/access policies per use case.

### 24.3. Warehouse and BI copies

Raw staging tables, materialized views, cached reports, CSV exports, and shared dashboards maintain separate copies. Distinguish removal at the BI output from raw data persisting in the pipeline.

### 24.4. Integrity of aggregated data

Dropping `currencyCode`, `timezone`, or `taxCategory` when calculations need them corrupts results. Necessary-field completeness and data-quality tests are prerequisites for recognizing minimization.

## 25. AI, RAG, prompts, and tool boundaries

### 25.1. Minimal tool outputs

A support bot answering order status needs a scoped `GetOrderStatus` tool, not `SQL_QUERY_ALL_TABLES`. Enforce tenant/record/field authorization at the server tool gateway; prompt instructions are not a security boundary.

### 25.2. RAG context

A retrieved document chunk may hold support notes or addresses even when the query asks only for ETA. Filter source docs by current ACLs, retrieve exact passages, and apply field/purpose filters before the model; track context field identities/recipients.

### 25.3. Index/prompt/provider copies

Embeddings, vector chunks, prompt logs, cached tool outputs, and training snapshots are copies with separate labels/retentions. Dropping a field from new prompts neither erases old copies nor "unlearns" model weights.

### 25.4. Token count differs from field count

Cutting 10,000 tokens by shortening prose does not remove a schema field. Removing one credential field reduces count by 1 yet eliminates major risk. Report byte/token reductions separately where needed.

### 25.5. Training-purpose drift

A dataset approved for operations is not automatically approved for AI training. Counts stay flat while purpose and recipient shift; require governance review and a separate scope.

## 26. Evidence levels for verified field reduction

Before counting a field in the verified numerator, evaluators must confirm **the change is intentional, purpose-aligned, identity-accurate, and active at the boundary**.

| Level | Evidence | What can be concluded |
|---|---|---|
| CLAIMED | Ticket requests field removal | Intent |
| SCHEMA_CHANGED | DTO/OpenAPI no longer lists property | Declared contract |
| CODE_MERGED | Pull request merged | Code changed |
| DEPLOYED | Release/config running | Deployment milestone |
| RUNTIME_OBSERVED | Actual response omits field | Tested path only |
| CONTRACT_VERIFIED | Schema allowlist + variants tested | Tested contract coverage |
| QUERY_VERIFIED | Actual DB projection inspected | DB-read boundary |
| SINK_VERIFIED | Gateway/APM/events/exports checked | Tested destination |
| COPY_VERIFIED | Per-copy outcome evidence | Known-copy scope |
| PARTIAL/UNKNOWN | Missing path/connector/vendor | Not fully verified |

### 26.1. Positive/negative behavior

Verify excess fields are gone, required fields remain intact, authorized callers complete business tasks, unauthorized tenants/fields/exports are denied, and mandatory audits are preserved.

### 26.2. Evidence freshness

Yesterday's v2 HTTP success sample does not prove a current v1 rollback or optional error paths are safe. Record `deploymentRef`, `contractVersion`, `observedPaths`, `actorProfileRef`, `verifiedAt`, and scan coverage.

### 26.3. Missing path is not success

If a gateway scanner lacks permissions or GraphQL variants remain untested, mark PARTIAL; never add to verified V if the metric contract requires full profile coverage.

### 26.4. Independent review

High-risk field reductions require data owner/security review when policy dictates. Developers must not unilaterally downgrade classifications or drop required fields to make counts look good.

## 27. Monitoring pipeline for Minimized field count

~~~mermaid
flowchart TD
    A["Trusted field catalog and lineage"] --> C["Baseline field set per boundary"]
    B["Approved purpose/recipient allowlist"] --> D["Required field set"]
    E["Deployed schema version"] --> F["Observed current field set"]
    G["Runtime API/event/log probes"] --> F
    C --> H["Canonical identity reconciliation"]
    D --> H
    F --> H
    H --> I{"Scope and evidence complete?"}
    I -->|No| J["Partial/Unknown finding + owner"]
    I -->|Yes| K["Verified removed, added, excess, retained"]
    K --> L["Versioned metric snapshot"]
    L --> M["Safe aggregate dashboard"]
    J --> M
    K --> N["Regression alerts + remediation"]
~~~

### 27.1. Separate source health from field metrics

Scanner errors/403s make currently observed fields appear smaller. Track planned connectors, scan capabilities, `lastHealthyAt`, and partial/unknown counts; never treat missing observations as removed.

### 27.2. Snapshot consistency

Baselines, deployed schemas, and policies can change between reads. Define `snapshotRef`/watermarks/cohorts rather than comparing current v3 against purpose v1 and summing field differences.

### 27.3. Idempotent ingest

Retrying the same event must not duplicate facts. Key logically by `snapshotRef+boundaryRef+canonicalFieldRef` (or `field–boundary–recipient` when multiple recipients apply per metric contract).

### 27.4. Minimal evidence

Collectors store `fieldRef`, label, presence status, scan state, `evidenceRef`, and timestamp — never copying raw field values as "proof."

## 28. PostgreSQL: schema for snapshots, field facts, and scan health

Illustrative PostgreSQL DDL; production requires tenant-aware keys/FKs, authorization/RLS, event-time logic, versioned policies, indexes, evidence retention, and immutable audits.

~~~sql
CREATE TABLE field_minimization_snapshots (
    snapshot_ref           TEXT PRIMARY KEY,
    boundary_ref           TEXT NOT NULL,
    environment_ref        TEXT NOT NULL,
    actor_profile_ref      TEXT NOT NULL,
    purpose_ref            TEXT NOT NULL,
    action_ref             TEXT NOT NULL,
    recipient_ref          TEXT NOT NULL,
    baseline_contract_ref  TEXT NOT NULL,
    current_contract_ref   TEXT NOT NULL,
    metric_policy_ref      TEXT NOT NULL,
    taxonomy_version_ref   TEXT NOT NULL,
    snapshot_at            TIMESTAMPTZ NOT NULL,
    evidence_coverage      TEXT NOT NULL
);

CREATE TABLE field_minimization_facts (
    snapshot_ref           TEXT NOT NULL,
    canonical_field_ref    TEXT NOT NULL,
    baseline_present       BOOLEAN NOT NULL,
    current_present        BOOLEAN,
    necessary_approved     BOOLEAN,
    source_label_ref       TEXT,
    risk_tier              TEXT NOT NULL,
    change_class           TEXT NOT NULL,
    verification_state     TEXT NOT NULL,
    evidence_ref           TEXT,
    observed_at            TIMESTAMPTZ,
    PRIMARY KEY (snapshot_ref, canonical_field_ref),
    FOREIGN KEY (snapshot_ref)
      REFERENCES field_minimization_snapshots(snapshot_ref)
);

CREATE TABLE field_minimization_source_health (
    snapshot_ref           TEXT NOT NULL,
    source_ref             TEXT NOT NULL,
    expected_capability    TEXT NOT NULL,
    observed_capability    TEXT,
    connector_state        TEXT NOT NULL,
    last_success_at        TIMESTAMPTZ,
    gap_reason             TEXT,
    PRIMARY KEY (snapshot_ref, source_ref)
);

CREATE TABLE field_minimization_findings (
    finding_ref            TEXT PRIMARY KEY,
    snapshot_ref           TEXT NOT NULL,
    canonical_field_ref    TEXT,
    finding_category       TEXT NOT NULL,
    risk_tier              TEXT NOT NULL,
    owner_ref              TEXT,
    state                  TEXT NOT NULL,
    evidence_ref           TEXT,
    detected_at            TIMESTAMPTZ NOT NULL
);
~~~

### 28.1. Store Unknown differently from false

`current_present IS NULL` means whether the field exists is unknown; never treat it as absent. `necessary_approved IS NULL` does not mean unused.

### 28.2. Unique field per snapshot

The primary key prevents scanner retries from double-counting. If a field spans multiple boundaries or physical copies, use distinct snapshots or add the dimension matching the metric unit.

### 28.3. Data from trusted evaluators

Clients must never `POST verification_state=VERIFIED` to inflate counts. Field identity normalization and evidence must originate from trusted policies/contracts/runtime probes.

### 28.4. Metric ledgers also have labels and retention

Evidence refs, schema paths, tenant compartments, and source names can reveal architecture and data subjects; enforce RBAC/ABAC, export permissions, and lifecycle rules on fact tables.

## 29. SQL: counting evidence-backed minimized fields

The following query assumes facts are normalized by the evaluator from trusted contract/schema/runtime sources. It does not by itself prove raw fields were removed; it **only aggregates evidence state**.

~~~sql
SELECT
    s.boundary_ref,
    s.environment_ref,
    s.purpose_ref,
    s.actor_profile_ref,
    COUNT(*) FILTER (
        WHERE f.baseline_present = TRUE
    ) AS baseline_fields,
    COUNT(*) FILTER (
        WHERE f.current_present = TRUE
    ) AS current_observed_fields,
    COUNT(*) FILTER (
        WHERE f.baseline_present = TRUE
          AND f.current_present = FALSE
          AND f.necessary_approved = FALSE
          AND f.change_class = 'REMOVED_BY_MINIMIZATION'
          AND f.verification_state = 'VERIFIED'
          AND f.evidence_ref IS NOT NULL
    ) AS minimized_fields_verified,
    COUNT(*) FILTER (
        WHERE f.current_present = TRUE
          AND f.necessary_approved = FALSE
    ) AS current_excess_fields,
    COUNT(*) FILTER (
        WHERE f.baseline_present = FALSE
          AND f.current_present = TRUE
    ) AS added_fields,
    COUNT(*) FILTER (
        WHERE f.current_present IS NULL
           OR f.necessary_approved IS NULL
           OR f.verification_state IN ('UNKNOWN','PARTIAL')
    ) AS unresolved_field_facts
FROM field_minimization_snapshots s
JOIN field_minimization_facts f
    ON f.snapshot_ref = s.snapshot_ref
WHERE s.snapshot_ref = :authorized_snapshot_ref
GROUP BY
    s.boundary_ref,
    s.environment_ref,
    s.purpose_ref,
    s.actor_profile_ref;
~~~

### 29.1. NULL guards against false positives

If `current_present=NULL` because a scanner lacked permissions, the field stays out of the removed numerator. SQL reports fewer `current_observed_fields` while increasing `unresolved_field_facts`, surfacing monitoring gaps on the dashboard.

### 29.2. Verified state comes from evidence

Booleans/enums inserted by an unprivileged client cannot make metrics trustworthy. Contract checkers, deployed schemas, runtime probes, and policy owners must produce state, with the evaluator preserving provenance and timestamps.

### 29.3. Tenant/data scope

`:authorized_snapshot_ref` must be checked by the service for identity, tenant, actor/role, and purpose. The illustrative DDL omits a tenant column; production requires tenant-scoped data models and RLS/ABAC rather than equating parameter binding with authorization.

### 29.4. Unobserved fields are not automatically absent

An HTTP test hitting only the status path does not rule out optional `rawPhone` on an emergency path. Reconcile producer/consumer schemas and test coverage before counting verified.

## 30. SQL: ratios, required completeness, and risk tiers

Facts must be built from the **union of baseline, current, and required fields**; otherwise never-observed necessary fields disappear from the completeness denominator.

~~~sql
WITH by_risk AS (
    SELECT
        risk_tier,
        COUNT(*) FILTER (
            WHERE baseline_present = TRUE
        ) AS baseline_count,
        COUNT(*) FILTER (
            WHERE baseline_present = TRUE
              AND current_present = FALSE
              AND necessary_approved = FALSE
              AND verification_state = 'VERIFIED'
              AND change_class = 'REMOVED_BY_MINIMIZATION'
              AND evidence_ref IS NOT NULL
        ) AS minimized_count,
        COUNT(*) FILTER (
            WHERE current_present = TRUE
              AND necessary_approved = FALSE
        ) AS excess_count,
        COUNT(*) FILTER (
            WHERE necessary_approved = TRUE
        ) AS required_count,
        COUNT(*) FILTER (
            WHERE necessary_approved = TRUE
              AND current_present = TRUE
        ) AS required_retained_count,
        COUNT(*) FILTER (
            WHERE current_present IS NULL
               OR necessary_approved IS NULL
        ) AS unknown_count
    FROM field_minimization_facts
    WHERE snapshot_ref = :authorized_snapshot_ref
    GROUP BY risk_tier
)
SELECT
    risk_tier,
    baseline_count,
    minimized_count,
    excess_count,
    required_count,
    required_retained_count,
    unknown_count,
    ROUND(
        100.0 * minimized_count
        / NULLIF(baseline_count, 0), 2
    ) AS verified_reduction_pct,
    ROUND(
        100.0 * required_retained_count
        / NULLIF(required_count, 0), 2
    ) AS necessary_completeness_pct
FROM by_risk
ORDER BY risk_tier;
~~~

### 30.1. Zero denominator

`NULLIF` returns SQL NULL when baseline or required count equals 0. Dashboards must show `N/A` and `population=0`; never use `COALESCE(...,100)` to turn a KPI falsely green.

### 30.2. Unknown risk tier must be preserved

An unclassified sensitive field can be high risk. Preserve the `UNKNOWN` risk bucket, owner, and review rather than defaulting to `LOW` merely because classification is missing.

### 30.3. Necessary completeness is a complementary control

If a developer drops 8 fields yet misses mandatory `orderRef`, reduction looks high while completeness fails. Test actual functional outputs rather than relying solely on approved flags.

### 30.4. Changing risk-weight policies breaks trend comparability

If risk-weighted field scores are introduced later, record weighting policy/version and rebaseline history. Never treat risk scores as loss probabilities or legal standards.

## 31. JSON Schema: locking the field list at the response boundary

One way to make Minimized field count measurable is defining a **closed** output schema and checking actual serialization. JSON Schema 2020-12 example for status view:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/order-status-v2",
  "title": "OrderStatusView",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderRef", "status"],
  "properties": {
    "orderRef": {
      "type": "string",
      "minLength": 8,
      "maxLength": 80
    },
    "status": {
      "type": "string",
      "enum": ["CREATED", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
    },
    "estimatedDeliveryAt": {
      "type": ["string", "null"],
      "format": "date-time"
    }
  }
}
~~~

### 31.1. Why is `additionalProperties: false` needed?

If a serializer accidentally appends `recipientPhone` or `internalRiskScore`, schema validation must fail rather than ignoring extra fields. Ensure validators/versions are enforced in execution, not merely stored as documentation.

### 31.2. Passing schema does not prove authorization

A response with exactly three fields can still belong to another tenant's order. Record/tenant/action rights must be enforced on the backend; test negative cross-tenant/BOLA cases independently.

### 31.3. Error states and optional paths

Success schemas do not check 400/403/500 error bodies or alternate response variants. Test full API contracts, controller advice, GraphQL/gRPC mappings, and gateway instrumentation per scope.

### 31.4. `date-time` format depends on validator

Some JSON Schema validators treat `format` as an annotation rather than an assertion. Ensure tests actually verify timezone/precision and approved business semantics.

### 31.5. Protecting the contract registry

Schema field names, paths, and risk labels can reveal internal details. Access/exports require scope, retention, and an approved release process.

## 32. YAML: metric policy and verification contract

The YAML below is an **illustrative specification**, not automatically enforced by Spring Boot, PostgreSQL, Prometheus, or any policy engine. It requires parsers, owner approvals, source adapters, CI gates, and runtime evidence.

~~~yaml
metric_id: MINIMIZED_FIELD_COUNT_EXAMPLE
version: 3
approval_state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
lesson: Minimized field count

governance:
  business_purpose_registry_ref: APPROVED_PURPOSES
  classification_registry_ref: TRUSTED_DATA_LABELS
  source_inventory_ref: DATA_ASSET_AND_COPY_INVENTORY
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE
  accountable_data_owner_role: domain_data_owner
  implementation_owner_role: application_owner
  independent_verifier_role: data_security_when_high_risk

population:
  environment: production
  boundary_ref: DELIVERY_STATUS_API_RESPONSE
  action_ref: GET_ORDER_STATUS
  actor_profile_ref: VERIFIED_CUSTOMER
  recipient_ref: AUTHORIZED_CUSTOMER_CLIENT
  unit: canonical_leaf_field_identity
  count_nested_containers: false
  count_array_element_paths_once: true
  compare_exact_versions: true
  baseline_contract_ref: ORDER_STATUS_V1
  current_contract_ref: ORDER_STATUS_V2
  approved_necessary_field_set_ref: ORDER_STATUS_ALLOWED_FIELDS_V2
  identity_mapping_ref: APPROVED_FIELD_LINEAGE
  schema_dynamic_fields: unknown_until_reviewed

numerator:
  eligible: baseline_present
  verified_removed_conditions:
    - current_presence_confirmed_absent
    - approved_minimization_reason
    - unnecessary_for_current_purpose
    - actual_deployed_boundary_verified
    - required_business_fields_still_work
    - current_policy_and_source_label_resolved
  not_verified_when:
    - connector_unreachable
    - only_frontend_hidden
    - field_renamed_without_semantic_removal
    - field_masked_but_counted_as_removed
    - field_null_or_empty_only
    - required_field_broken_or_missing
    - runtime_variant_untested

denominator:
  population: eligible_baseline_field_identities
  zero_denominator: NA
  unknown_and_partial: report_separately
  no_silent_exclusion_on_scanner_failure: true

companion_metrics:
  - current_excess_field_count
  - required_field_completeness
  - newly_added_field_count
  - sensitive_excess_field_count
  - unverified_field_count
  - boundary_scan_health
  - downstream_field_copy_exposure
  - retention_disposition_outcome
  - functional_acceptance_rate

verification:
  schema_contract_tests: required
  runtime_positive_and_negative_tests: required
  tenant_and_record_authorization: required
  error_and_optional_paths: required
  message_header_key_and_dlq_paths: when_applicable
  log_apm_gateway_sources: when_applicable
  approved_copy_and_restore_review: when_applicable
  evidence_store: controlled_metadata_only
  policy_version_and_snapshot_timestamp: required

dashboard:
  aggregate_dimensions:
    - environment
    - boundary_type
    - actor_profile_category
    - sensitivity_tier
    - verification_state
  forbid_raw_field_values_in_metric_labels: true
  export_authorization: separate_from_read
  source_health_heartbeat: required
  incomplete_measurement_status: PARTIAL_OR_UNKNOWN

review_triggers:
  - new_contract_field
  - renamed_or_transformed_sensitive_field
  - runtime_serializer_or_query_changed
  - new_event_consumer_or_vendor
  - new_logging_or_apm_sdk
  - classification_or_purpose_changed
  - deletion_retention_hold_changed
  - restore_or_replay
  - detector_or_connector_unhealthy
~~~

### 32.1. Do not treat policy YAML as actual measurement

A field marked for removal in YAML that still appears raw at runtime is a failure. Evidence must come from deployed schemas, content-safe probes, and source/sink readbacks.

### 32.2. Defining metadata-only

Collectors store field categories, opaque refs, counts, versions, scope, and proof — never raw matched values. An opaque `evidenceRef` is not a bearer URL bypassing IAM.

### 32.3. Policy changes require versioning/review

If the actor profile or necessary field set changes, figures must be rebaselined or tagged as a scope change. Never compare percentages across incompatible policies.

## 33. JSON: snapshot evidence for auditing field reduction

~~~json
{
  "metricId": "MINIMIZED_FIELD_COUNT_V1",
  "snapshotRef": "snapshot-demo-2026-11-30",
  "boundaryRef": "DELIVERY_STATUS_API_RESPONSE",
  "environment": "production",
  "actorProfileRef": "VERIFIED_CUSTOMER",
  "purposeRef": "VIEW_DELIVERY_STATUS",
  "actionRef": "GET_ORDER_STATUS",
  "baselineContractRef": "ORDER_STATUS_V1",
  "currentContractRef": "ORDER_STATUS_V2",
  "policyVersionRef": "MINIMIZATION_POLICY_V3",
  "fieldIdentityMode": "CANONICAL_LEAF",
  "baselineFieldCount": 11,
  "currentFieldCount": 3,
  "verifiedRemovedFieldCount": 8,
  "currentExcessFieldCount": 0,
  "newlyAddedFieldCount": 0,
  "necessaryFieldCount": 3,
  "necessaryRetainedCount": 3,
  "unresolvedFieldCount": 0,
  "evidenceCoverage": "VERIFIED_FOR_LISTED_API_PATHS",
  "verifiedPaths": [
    "authorized_status_success",
    "unauthorized_status_denied",
    "error_response_schema"
  ],
  "excludedPaths": [],
  "downstreamCopyStatus": "NOT_INCLUDED_IN_THIS_METRIC",
  "snapshotAt": "2026-11-30T10:00:00Z",
  "evidenceRef": "controlled-evidence-opaque-42",
  "limitations": [
    "HISTORICAL_CLIENT_CACHE_NOT_ASSESSED",
    "OLD_EVENT_COPIES_REVIEWED_SEPARATELY"
  ]
}
~~~

### 33.1. Difference between 0 excess and no data

0 current excess on verified paths does not rule out raw fields in old CDN caches, partners, or Kafka. State explicit exclusions and link copy monitoring.

### 33.2. No raw field values

JSON evidence holds only aggregate counts and controlled refs. Never place phones, emails, payment tokens, SQL bind values, or user identifiers into tickets/metrics.

### 33.3. `evidenceRef` has its own ACL

Allowing every dashboard viewer direct access to raw evidence URLs creates a new leak. Enforce evidence-store authorization by actor/purpose, auditing, and retention.

## 34. Java: state-checked Minimized field count calculator

The Java 17+ example receives **normalized facts from trusted sources**. It does not itself verify that applications or vendors dropped raw data; it simply calculates field identities for **one consistent boundary/profile/snapshot**.

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

enum PresenceState {
    PRESENT, VERIFIED_ABSENT, UNKNOWN
}

enum VerificationState {
    VERIFIED, PARTIAL, UNVERIFIED
}

record FieldMinimizationFact(
    String canonicalFieldRef,
    boolean baselinePresent,
    PresenceState currentPresence,
    Boolean necessaryForPurpose,
    boolean approvedMinimizationReason,
    VerificationState verification,
    String evidenceRef
) {}

record MinimizedFieldSummary(
    long baselineFields,
    long currentObservedFields,
    long verifiedMinimizedFields,
    long currentExcessFields,
    long newlyAddedFields,
    long necessaryFields,
    long necessaryRetainedFields,
    long unresolvedFieldFacts,
    OptionalDouble verifiedReductionRatio,
    OptionalDouble necessaryCompletenessRatio
) {}

public final class MinimizedFieldCountCalculator {

    public MinimizedFieldSummary summarize(
        List<FieldMinimizationFact> facts
    ) {
        Objects.requireNonNull(facts, "facts");
        Set<String> uniqueRefs = new HashSet<>();

        long baseline = 0;
        long current = 0;
        long removed = 0;
        long excess = 0;
        long added = 0;
        long needed = 0;
        long retained = 0;
        long unresolved = 0;

        for (FieldMinimizationFact fact : facts) {
            if (fact == null
                || fact.canonicalFieldRef() == null
                || fact.canonicalFieldRef().isBlank()
                || fact.currentPresence() == null
                || fact.verification() == null) {
                throw new IllegalArgumentException("INVALID_FACT");
            }
            if (!uniqueRefs.add(fact.canonicalFieldRef())) {
                throw new IllegalArgumentException("DUPLICATE_FIELD");
            }

            boolean present =
                fact.currentPresence() == PresenceState.PRESENT;
            boolean absent =
                fact.currentPresence() == PresenceState.VERIFIED_ABSENT;
            boolean unnecessary =
                Boolean.FALSE.equals(fact.necessaryForPurpose());
            boolean necessary =
                Boolean.TRUE.equals(fact.necessaryForPurpose());

            if (fact.baselinePresent()) baseline++;
            if (present) current++;
            if (present && !fact.baselinePresent()) added++;
            if (present && unnecessary) excess++;

            if (necessary) {
                needed++;
                if (present) retained++;
            }

            if (fact.currentPresence() == PresenceState.UNKNOWN
                || fact.necessaryForPurpose() == null
                || fact.verification() != VerificationState.VERIFIED) {
                unresolved++;
            }

            if (fact.baselinePresent()
                && absent
                && unnecessary
                && fact.approvedMinimizationReason()
                && fact.verification() == VerificationState.VERIFIED
                && fact.evidenceRef() != null
                && !fact.evidenceRef().isBlank()) {
                removed++;
            }
        }

        return new MinimizedFieldSummary(
            baseline,
            current,
            removed,
            excess,
            added,
            needed,
            retained,
            unresolved,
            baseline == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of((double) removed / baseline),
            needed == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of((double) retained / needed)
        );
    }
}
~~~

### 34.1. Current presence and verification are two distinct decisions

`VERIFIED_ABSENT` indicates verified field absence **within scope**, yet if overall verification is `PARTIAL`, it must not enter the minimized count. Never infer absence just because a JSON sample omitted an optional field.

### 34.2. Never trust client-supplied data

Records with `verification=VERIFIED` must be assembled on the backend from approved policies, data owners, contracts/deployments, runtime probes, and evidence stores — never accepted from an HTTP caller's `POST`.

### 34.3. Unresolved represents missing evidence

Unknown presence, unapproved necessity, or partial verification must never count as removed. Report the reason breakdown; never assume all unresolved fields are excess.

### 34.4. Duplicate `fieldRef` must raise an alert

Throw `DUPLICATE_FIELD` to catch scanner retries or broken canonical mappings. Never silently double-count; fix the identity scheme and ingest checkpoints.

### 34.5. Apply by cohort

The function summarizes one snapshot/boundary/actor/purpose. To aggregate across boundaries, define the `field–boundary` unit and risk reporting rather than calling the sum unique global fields.

## 35. JUnit: verifying metric invariants and negative cases

Tests use synthetic `fieldRefs`, with zero production PII. Assumes the enums/records from Section 34 are declared in the corresponding Java test module.

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class MinimizedFieldCountCalculatorTest {
    private final MinimizedFieldCountCalculator calculator =
        new MinimizedFieldCountCalculator();

    private FieldMinimizationFact f(
        String ref,
        boolean baseline,
        PresenceState presence,
        Boolean necessary,
        boolean approved,
        VerificationState verified,
        String evidence
    ) {
        return new FieldMinimizationFact(
            ref, baseline, presence, necessary,
            approved, verified, evidence
        );
    }

    @Test
    void countsOnlyApprovedVerifiedRemovedFields() {
        var facts = List.of(
            f("status", true, PresenceState.PRESENT,
              true, false, VerificationState.VERIFIED, "ev-1"),
            f("eta", true, PresenceState.PRESENT,
              true, false, VerificationState.VERIFIED, "ev-2"),
            f("rawPhone", true, PresenceState.VERIFIED_ABSENT,
              false, true, VerificationState.VERIFIED, "ev-3"),
            f("unknownPath", true, PresenceState.UNKNOWN,
              false, true, VerificationState.PARTIAL, null)
        );

        MinimizedFieldSummary result =
            calculator.summarize(facts);

        assertEquals(4, result.baselineFields());
        assertEquals(2, result.currentObservedFields());
        assertEquals(1, result.verifiedMinimizedFields());
        assertEquals(1, result.unresolvedFieldFacts());
        assertEquals(2, result.necessaryRetainedFields());
        assertEquals(0.25,
            result.verifiedReductionRatio().orElseThrow(), 1e-9);
    }

    @Test
    void losingRequiredStatusIsNotValidMinimization() {
        var result = calculator.summarize(List.of(
            f("status", true, PresenceState.VERIFIED_ABSENT,
              true, true, VerificationState.VERIFIED, "ev-4")
        ));
        assertEquals(0, result.verifiedMinimizedFields());
        assertEquals(0, result.necessaryRetainedFields());
        assertEquals(0.0,
            result.necessaryCompletenessRatio().orElseThrow(), 1e-9);
    }

    @Test
    void unknownDoesNotCountAsRemoved() {
        var result = calculator.summarize(List.of(
            f("maybePhone", true, PresenceState.UNKNOWN,
              null, true, VerificationState.PARTIAL, null)
        ));
        assertEquals(0, result.verifiedMinimizedFields());
        assertEquals(1, result.unresolvedFieldFacts());
    }

    @Test
    void zeroBaselineIsNA() {
        var result = calculator.summarize(List.of());
        assertTrue(result.verifiedReductionRatio().isEmpty());
        assertTrue(result.necessaryCompletenessRatio().isEmpty());
    }

    @Test
    void duplicateIdentityIsRejected() {
        var fact = f("status", true, PresenceState.PRESENT,
            true, false, VerificationState.VERIFIED, "ev-5");
        assertThrows(IllegalArgumentException.class,
            () -> calculator.summarize(List.of(fact, fact)));
    }
}
~~~

### 35.1. Unit tests do not prove real deployment

A passing calculator does not mean fields were removed from gateways/APM/events. Test fact producers, source schema versions, runtime HTTP/SQL paths, and sink captures independently.

### 35.2. Add edge tests

Alias renames, nested fields, array item paths, dynamic maps, optional variants, error responses, new required fields, 403 connectors, duplicate snapshots, and rolled-back serializers all require dedicated tests.

### 35.3. Never omit positive tests

If a developer strips too many fields and breaks an authorized feature, verified reduction must be blocked by necessary-field completeness and end-to-end business tests.

## 36. Prometheus and PromQL: publishing aggregate counts

An exporter publishes **snapshot gauges** computed from the same `snapshotRef`, **never** placing `fieldRef`, `customerRef`, `ticketRef`, raw object paths, or phones/emails into metric labels.

~~~text
minimization_baseline_fields{environment="production",boundary_type="api_response",risk_tier="all"} 11
minimization_current_fields{environment="production",boundary_type="api_response",risk_tier="all"} 3
minimization_verified_removed_fields{environment="production",boundary_type="api_response",risk_tier="all"} 8
minimization_current_excess_fields{environment="production",boundary_type="api_response",risk_tier="all"} 0
minimization_unresolved_fields{environment="production",boundary_type="api_response",risk_tier="all"} 0
minimization_snapshot_timestamp_seconds{environment="production",boundary_type="api_response"} 1796032800
minimization_source_health{environment="production",source_type="api_contract",state="complete"} 1
~~~

### 36.1. Verified reduction ratio

~~~promql
sum by (environment, boundary_type) (
  minimization_verified_removed_fields{risk_tier="all"}
)
/
sum by (environment, boundary_type) (
  minimization_baseline_fields{risk_tier="all"}
)
~~~

The result is a ratio in `0..1`, optionally multiplied by 100 on the dashboard. Never sum `risk_tier="all"` with per-risk-tier series, as that double-counts.

### 36.2. Excess fields by boundary

~~~promql
sum by (environment, boundary_type) (
  minimization_current_excess_fields{risk_tier="all"}
)
~~~

### 36.3. Snapshot age to prevent false green

~~~promql
time()
-
minimization_snapshot_timestamp_seconds{
  environment="production",
  boundary_type="api_response"
}
~~~

Alert thresholds depend on approved monitoring freshness objectives; there is no universal 5-minute or 24-hour default for every source.

### 36.4. Gauges are not monotonic counters

Verified removed counts can decrease when schemas roll back, fields are reintroduced, or policy populations change. Never use `increase()` or `rate()` as on counters to infer fields removed per second. If a flow rate is wanted, add an idempotent event counter keyed by verified remediation episodes under a distinct name.

### 36.5. Zero/missing denominator

`baseline=0` yields undefined/N/A; missing metrics during an outage must never be called 0 excess. Export heartbeats, planned source health, and Unknown coverage alongside.

### 36.6. Cardinality and privacy

Use bounded dimensions: `environment`, `boundary_type`, `risk_tier`, `verification_state`. Never put field names, phones, `orderRef`, `requestRef`, or tenant IDs in high-cardinality time series. Authorized catalog drill-downs require separate access/retention controls.

## 37. Risk-weighted counts and sensitive residual fields

In basic counts every field carries weight 1, yet risk varies. Report distributions by classification tier or **complementary** weighted indicators without replacing absolute Minimized field count.

### 37.1. Example on another population

| Illustrative tier | Baseline fields | Verified removed | Current excess |
|---|---:|---:|---:|
| Public/Low | 8 | 6 | 1 |
| Internal | 5 | 3 | 0 |
| Confidential | 4 | 3 | 1 |
| Restricted | 2 | 1 | 1 |
| Unknown | 3 | 0 | 2 |
| **Total** | **22** | **13** | **5** |

Reduction = 13/22 ≈ 59.09%, yet **1 Restricted and 2 Unknown excess fields** remain, so low risk cannot be concluded.

### 37.2. Governed weighting formula

With weights \(w_f>0\) approved per taxonomy and risk context:

\[
R_{\mathrm{weighted}}=
\frac{\sum_{f\in V}w_f}{\sum_{f\in B}w_f}.
\]

This ratio is valid only when weights/tiers and snapshots share the same policy version, without silently dropping Unknowns.

### 37.3. Do not treat scores as financial loss

Risk weights guide internal prioritization; they are neither harm probabilities, legal obligations, nor compliance thresholds. Report raw counts, tier-specific findings, uncertain labels, and effective access separately.

### 37.4. High sensitivity does not always mean a field is excess

A Restricted payment reference may be needed for reconciliation in an approved action. Never delete a field solely because risk is high if the task requires it; apply field-level authorization, masking/tokenization, and scoping.

## 38. SLIs/SLOs and operational alerting

SLIs are measurements, SLOs are owner-approved targets, and alerts trigger action. Any field-reduction metric must pair with companion metrics so functionality is preserved.

### 38.1. Suggested SLI set

- Verified minimized field count by boundary, profile, and schema version.
- Current excess field count, high-risk excess count.
- Newly added/unreviewed field count.
- Necessary-field completeness and business success rate.
- Unverified/Unknown/partial field facts.
- Contract-vs-runtime field drift.
- Detector/connector health and last snapshot age.
- API/event/log downstream copy coverage.
- Historical retained copies with pending/held/unknown outcomes.
- Remediation reopens, regression age, and risk-tier time-to-fix.

### 38.2. Risk-based triggers

| Alert | Condition | Action |
|---|---|---|
| HIGH_RISK_EXCESS | Restricted field outside allowlist | Triage/incident review |
| FIELD_REINTRODUCED | Previously removed field reappears | Reopen, check rollback |
| UNREVIEWED_NEW_FIELD | Schema adds field with unknown purpose | Data owner review |
| REQUIRED_FIELD_MISSING | Completeness drops | Halt rollout, fix functionality |
| CONTRACT_RUNTIME_DRIFT | Serializer emits extra field | Contract/endpoint investigation |
| CONNECTOR_UNREACHABLE | 403, timeout, partial scan | Unknown coverage owner |
| RAW_LOG_CAPTURE | Canary found in gateway/APM | Remediate log pipeline |
| NEW_RECIPIENT | New vendor/consumer | Sharing approval |
| COPY_DISPOSITION_PENDING | Old export/DLQ remains | Lifecycle follow-up |
| SNAPSHOT_STALE | Monitoring not updating | Observability incident |

### 38.3. SLOs are more than "cut 30% of fields"

An already-minimal API may drop 0 fields while fully satisfying purpose. Stronger goals include **0 unapproved Restricted fields on verified paths**, 100% required fields retained, all new schema fields reviewed, and zero observability blind spots per risk SLO.

### 38.4. Metadata-only alerts

Never place raw tokens/PII or full customer-containing object paths into tickets/Slack. Emit bounded categories, `boundaryRef`, `riskTier`, `ownerRoleRef`, and controlled `evidenceRef`.

### 38.5. Incident priority floor

A credential field appearing on a public endpoint is an incident candidate even if overall reduction ratio is 90%. Risk-based alerts operate independently of percentages.

## 39. Trends, attribution, and fair comparisons

Weekly count charts easily mislead when features change scope, detectors upgrade, or API traffic mixes shift.

### 39.1. Cohort identity

Compare identical endpoint/action/actor/purpose, boundary, schema, environment, and policy snapshots. When populations shift, annotate scope changes rather than plotting directly on one continuous line.

### 39.2. Added vs removed

A baseline of 11 fields moving to 7 current fields where v2 added 2 approved fields: the raw difference of 4 **does not** equal baseline fields removed. Actually: removed=6, added=2, net=−4. Map \(B\setminus C\) and \(C\setminus B\).

### 39.3. Rename is not removal

If `rawPhone` is renamed `contactNumber`, the semantic field still exists; report renamed/transformed rather than incrementing `verifiedRemoved`. Moving from phone to an irreversible purpose-specific aggregate requires transformation evidence.

### 39.4. Coverage expansion

If a scanner newly discovers a previously unknown dynamic field, current excess rises even as governance coverage improves. Trends should show observed scope deltas and sensitivity rather than blaming developers.

### 39.5. Shifting traffic mix

If more requests hit a minimal endpoint, average observed fields/response drops even when per-endpoint schemas haven't changed. Separate traffic-weighted occurrence metrics from schema-level minimized field identities.

### 39.6. Reclassification drift

A field once Internal verified Restricted after an incident alters risk-tier metrics even when field counts stay constant. Record taxonomy versions and current label provenance rather than comparing on the same scale.

## 40. Sampling, detection accuracy, and blind spots

Evaluators typically cannot inspect every production payload. Sampling helps, provided scope and confidence are disclosed.

### 40.1. Schema declaration differs from actual runtime

OpenAPI omits `recipientPhone`, yet a serializer, exception handler, or GraphQL nested resolver still emits `rawPhone`. Combine contract tests with synthetic runtime probes across variants rather than relying on one source.

### 40.2. One sample is insufficient

Optional fields, per-role data, errors, pagination, feature flags, and canary deployments yield different shapes. Without testing them, `PARTIAL` and `unresolved` counts fit better than `VERIFIED_ABSENT`.

### 40.3. False positives/false negatives

Detectors may trigger on a field named `phone` in an empty debug property, or miss encoded free text holding credentials. Measure precision/recall on synthetic/approved gold sets, paired with source lineage and owner reviews.

### 40.4. Confidentiality, Integrity, and Availability

Minimization lowers Confidentiality exposure but must never break Integrity (e.g., dropping `currencyCode` in financial math) or Availability (deleting backups/blocking recovery). Testing must verify full C/I/A and applicable obligations.

### 40.5. Provenance and data owners

An ML suggestion with `confidence=0.98` is not automatically an accurate classification; manual labels can also go stale. Approved purposes and source field lineage govern necessity checks — never trust client-supplied field labels.

### 40.6. Scanner health is a precondition for using counts

HTTP 200 returning page 1 while dropping pagination tokens, SaaS 403s, unsupported encrypted attachments, and unscanned object versions must report as coverage gaps, never "0 excess."

## 41. Threat model and metric anti-gaming

| Risk | How it creates fake-good counts | Control |
|---|---|---|
| Frontend-only hiding | Visible fields drop while JSON stays raw | Backend DTO/network tests |
| Null replacement | Value empty yet key persists | Schema-level presence |
| Rename raw field | Diff reports removed + added | Canonical lineage |
| Concatenate fields | 2 columns → 1 string holding both | Semantic/content inspection |
| `SELECT *` then filter | Response minimal, DB reads excess | Per-boundary metrics |
| Unhealthy scanner | Current count low due to missing data | Source health and Unknown |
| Broken endpoint | Empty/error responses | Positive functionality tests |
| Incomplete actor coverage | Raw hidden only on selected role | Role/profile test matrix |
| Extra event headers/keys | Body clean, envelope leaks | Full envelope tests |
| Old events/DLQs | New schema clean, history stays | Copy inventory/retention |
| Tokenization as removal | Raw → reversible token | Separate representation metric |
| Hash as anonymous | Linkability remains | Re-identification risk review |
| New approved field | Net count rises | Purpose rebaseline |
| Zero baseline | 0/0 becomes 100% | N/A |
| Unknown risk tier dropped | High-risk residual hidden | Unknown bucket |
| False Public label | Sensitive field downgraded to pass | Trusted owner/QA |
| Dynamic Map | Fields unenumerated | Strict schema/scan coverage |
| Cross-tenant API | Minimal fields yet wrong record | BOLA/ABAC tests |
| Raw CI fixtures | Production status clean, test leaks | Test-data copy checks |
| Raw metric labels | Monitoring builds PII index | Low-cardinality allowlist |
| Snapshot scope change | Trends incomparable | Contract/version metadata |

### 41.1. Code reviews must evaluate necessity

Claims like "removed 8 fields" must be justified by approved purposes and required-field profiles. Optimizing purely for ratios can strip fields essential to delivery and cause Integrity/Availability harm.

### 41.2. Combine multiple metrics

Measure removal count, current excess, sensitive residual, required completeness, field–copy exposure, detector health, and remediation evidence. No single number suffices to prove compliance.

## 42. Case study: improving the delivery-status feature

### 42.1. Context and purpose

A simulated system comprises Order Service (Spring Boot), PostgreSQL, Redis, Kafka, warehouse, partner CRM, API gateway/APM, backup vault, CI, and a RAG support bot. Product wants **customers to view delivery progress**, while a separate courier-task flow needs task-scoped contacts and a payment workflow needs reconciliation. The team must minimize **customer status viewing**, without erasing contacts needed by other approved purposes.

### 42.2. Response v1 has 12 fields

| v1 field | Needed for status purpose? | Illustrative label |
|---|---|---|
| `orderRef` | Yes | Linkable/Internal |
| `deliveryStatus` | Yes | Internal |
| `estimatedDeliveryAt` | Yes | Internal |
| `recipientName` | No | Confidential |
| `recipientPhone` | No | Confidential |
| `shippingAddress` | No | Confidential |
| `customerEmail` | No | Confidential |
| `customerRef` | No | Linkable/Internal |
| `paymentCredentialRef` | No | Restricted |
| `supportNote` | No | Unknown/free text |
| `internalRiskScore` | No | Restricted/derived |
| `rawPartnerMetadata` | No | Unknown |

**Baseline \(B\)** has 12 canonical leaf identities. The data owner approves **necessary fields \(N\)** for v2: `orderRef`, `deliveryStatus`, `estimatedDeliveryAt`, plus one new field `deliveryWindow` (derived, approved for the ETA UI).

### 42.3. Current v2 has 4 fields

~~~json
{
  "orderRef": "ORDER_FAKE_123456",
  "deliveryStatus": "IN_TRANSIT",
  "estimatedDeliveryAt": "2026-11-30T12:00:00Z",
  "deliveryWindow": "AFTERNOON"
}
~~~

Within the exact tested API status boundary and actor profile:

- **Baseline fields = 12.**
- **Current fields = 4.**
- **Verified baseline removed = 9** (all unneeded fields from v1).
- **New approved field = 1** (`deliveryWindow`).
- **Retained necessary old fields = 3.**
- **Current excess = 0.**
- **Necessary current completeness = 4/4.**
- **Reduction over baseline = 9/12 = 75%.**
- **Net field-count difference = 12 − 4 = 8**, which **differs from verified removed count = 9** due to one new field.

Distinguishing `removed=9` from `net decrease=8` is a key field-identity lesson: a dashboard reporting "8 fields eliminated" purely from total count difference hides the legitimate addition of a new field.

### 42.4. Other boundaries may still fall short

| Boundary | Observation after DTO fix | Status |
|---|---|---|
| Customer API response | v2 returns 4 approved fields | VERIFIED on tested paths |
| DB query | Repository still runs `SELECT *` | NOT_MINIMIZED at DB read |
| Delivery event | Producer emits full v1 entity | NOT_MINIMIZED |
| API gateway | Traces retain raw URL queries | PARTIAL/REMEDIATION |
| Redis | Old cached responses hold `rawPhone` | Copy disposition pending |
| Partner CRM | Downloaded old CSV | External copy unknown |
| Backup | Immutable versions in retention | HELD/RETAINED_APPROVED |
| RAG support | Old chunks hold `supportNote` | Reindex/ACL review |
| CI fixtures | Synthetic v2 payloads | TEST_DATA_CONTROL verified in scope |

Hence the accurate statement is **9 baseline fields removed from the customer v2 API response along verified paths**, not that 9 sensitive fields vanished from all storage.

### 42.5. Root causes and remediation tasks

1. Build an output DTO allowlist instead of serializing the entity.
2. Use SQL projection for the 3 source fields + valid `deliveryWindow` calculation.
3. Enforce server-side tenant/record/field authorization on the status endpoint.
4. Separate a minimal `DeliveryStatusChanged` event and update consumers.
5. Stop raw query/body/header logging in the API gateway/APM/ORM.
6. Invalidate cached v1 entries by scope without wiping other tenants' caches.
7. Build a copy ledger for old events/DLQs, warehouses, vendor exports, backups, and RAG.
8. Enforce retention/hold/restore gates with actual per-copy outcomes.
9. Add schema diffs, positive/negative tests, and synthetic leak canaries to CI.
10. Monitor regressions and report added/removed/excess/unobserved fields.

### 42.6. One small change can drop the metric

Post-rollout, a new SDK serializer accidentally emits `recipientPhone` inside a support error object. `currentExcess=1` on the error profile; regression alerts must open a finding even though success status responses still have 4 fields. Measuring only happy paths allows a 75% dashboard to mask leaks.

### 42.7. Executive message

"Status API v2 removed 9/12 baseline fields via policy-approved mappings, retained 4/4 fields required for the current feature, and shows zero excess fields on tested paths. **DB, event, log, and copy boundaries carry separate backlogs**, with provider copies still Unknown and backups governed under approved retention. No universal data deletion claim is made."

## 43. Runbook: a sensitive field reappears

### 43.1. Signal

A schema scanner or synthetic canary detects `rawPhone` in API v3, an event key, or a log field post-deployment, even though Minimized field count was previously Verified.

### 43.2. Handling steps

1. **Confirm metric contract**: `boundaryRef`, action, purpose, actor, environment, baseline/current refs, `detectionAt`, and policy version.
2. **Check monitoring health**: source health, last scan, versions, optional/error path coverage; avoid false conclusions from scanner/parser errors.
3. **Verify classification and necessity**: canonical `fieldRef`, source label, approved purpose, new functionality vs unauthorized addition.
4. **Assess exposure**: does the field carry raw sensitive data, public links, external recipients, or active credentials? Escalate as an incident per policy without waiting for dashboard reviews.
5. **Contain with authority**: block egress/roll back/disable unsafe exporters, enforce scoped field authorization. Never destructively wipe data or backups indiscriminately.
6. **Open remediation finding**: `sourceFieldRef`, boundary, affected versions/consumers, severity, owner, expected outcome, and safe `evidenceRef`.
7. **Trace root cause**: new serializer, DTO regression, `SELECT *`, event schema, GraphQL selection, APM SDK config, or policy label drift.
8. **Fix at the right layer**: projection/allowlist/server authorization/query/log schema; avoid CSS-only masking.
9. **Check historical copies**: caches, gateways, logs, event topics/DLQs, warehouses, SaaS, CI artifacts, backups; verify membership/holds before acting.
10. **Positive + negative tests**: approved fields accurate, denied actors receive no raw data, synthetic canaries absent from tested sinks, mandatory audits preserved.
11. **Controlled deployment**: versioned change/rollback gates and runtime readbacks.
12. **Independent verification when applicable**: evidence meets scoped end-state, not just PR merge.
13. **Recalculate metrics**: removed/current excess/added, reporting partial/unknown sources.
14. **Monitor recurrence**: new schema changes, SDK updates, copy replay, restores, and external recipient drift.

### 43.3. Never attach raw values to tickets

Findings need only `fieldCategory`, `sourceRef`, observed path/method, version, and `controlledEvidenceRef`. Never send real phones/secrets/tokens in Slack/Jira/dashboards or log samples.

### 43.4. Containment differs from root-cause remediation

Disabling a public link stops new downloads, yet already-downloaded CSVs may remain with recipients. Source fixes stop raw emission in new API calls, while old logs/DLQs/caches require separate handling. Each action carries its own outcome.

### 43.5. Observability is not absolute

A metadata-only scanner cannot verify encrypted ZIP contents or external vendor copies. Report limitations and owner/`nextAction` rather than inferring zero data from "field not seen."

## 44. Minimized field count test matrix

| Case | Expectation |
|---|---|
| Baseline 11, current 3, 8 validly removed | Verified count = 8 |
| Baseline 12, current 4 with 1 new | Removed = 9, added = 1, net = −8 |
| No baseline | Current excess reportable; removal N/A |
| Empty baseline and current | Ratio N/A |
| Missing required `status` field | Never counts as valid minimization |
| Field absent due to HTTP 500 | Positive business test fails |
| Optional field absent in 1 sample | Not auto-verified absent |
| Field exposed in GraphQL alternate resolver | Current excess |
| Field in HTTP error response | Exposure finding |
| CSS hides `rawPhone` | API removed = 0 |
| JSON `rawPhone: null` | Field identity still present |
| Empty string replacing raw value | Not field removal |
| `rawPhone` renamed `mobile` | Semantic removal = 0 |
| SQL alias `contact_number` | Canonical field mapping |
| Two fields merged into `contactSummary` | Semantic data still present |
| Masked phone replacing raw | Separate representation metric |
| Hashed email still linkable | Not called anonymized |
| Public token lookup | Access/linkability finding |
| Encrypted-only field | Not automatically minimized |
| New business-approved field | New addition/rebaseline |
| New field lacking purpose | Current excess or review |
| Dynamic map arbitrary keys | Unknown paths, strict contract |
| JSON nested phone | Leaf path detection |
| `packages[]` empty | Schema field still exists |
| Protobuf rename keeping field number | Identity preserved |
| Support role `READ_MASKED` | No raw export |
| Tenant A actor reads tenant B order | Deny, even with minimal DTO |
| API response 3 yet DB `SELECT *` | Output verified, DB not |
| SQL projection missing tenant predicate | Access finding |
| SQL `concat(name, phone)` | Not semantic removal |
| Schema unit vs occurrence mixed | Metric contract violation |
| 1 field across 1M records | Identity count = 1 |
| 1 field across 5 copies | Copy-edge count = 5 |
| Event schema v2 minimal, v1 DLQ remains | Historical copy pending |
| Kafka header holds phone | Message envelope excess |
| Kafka key holds email | Key privacy finding |
| Cross-tenant cache key | Auth/cache isolation failure |
| Browser cache v1 raw | Historical copy scope |
| Raw CSV export downloaded by partner | Recipient disposition open |
| Old backup snapshot held | HELD/restore gate, not erased |
| Restore resurrects deleted raw | Lifecycle failure |
| API logs clean, APM raw body | Log boundary not minimized |
| Trace baggage holds customer email | Forbidden attribute |
| Prometheus label holds `customerRef` | Telemetry privacy failure |
| CI uses production dump | Test data governance finding |
| Synthetic test phone triggers real SMS | Egress safety failure |
| RAG chunk loses source ACL | Retrieval policy failure |
| Model prompt newly excludes phone | Provider copies tracked separately |
| Hashing test data only | Data transformation, not field removal |
| Classifier Unknown defaults Public | Governance failure |
| Scanner 403 drops current count | Unknown, no verified removal |
| Scanner returns first paginated page | Partial, not full |
| Runtime exporter missing series | No-data/health alert |
| Zero denominator displayed as 100% | Broken dashboard |
| Unknown risk tier excluded | Falsely improved percentage |
| Field identity duplicated by retries | Ingest/data-quality failure |
| Baseline and current differ in purpose | Noncomparable |
| Schema changed yet policy unversioned | Review/rebaseline |
| Production rollback reintroduces field | Recurrence alert |
| Approved feature adds one field | Added count/rebaseline |
| Copy ledger has unknown external copies | No universal deletion claim |
| Deletion API accepted only | PENDING, not Verified |
| Active hold | No destructive disposition |
| Required audit field mistakenly removed | Integrity/audit failure |
| Source query minimized, logs still raw | Per-boundary distinction |
| Field removed in UI only | No backend minimization |
| Negative auth test 403 | Context-specific proof only |
| New vendor recipient | Sharing/purpose review |
| One Restricted excess alongside 95% reduction | Risk escalation independent of % |
| CI code test passes yet deployed API differs | Runtime verification fails |
| `evidenceRef` is public bearer URL | Evidence access violation |
| High-risk verifier same as executor when SoD required | Review gate fails |
| All sources scanned yet accuracy untested | Quality uncertainty |
| New API schema variant never observed | Partial coverage |
| Log matched secret pasted into ticket | Incident and evidence leak |
| External copy unknown after link revoked | Follow-up retained |

### 44.1. Do not test one boundary and claim the whole system

The matrix applies only within actual source/recipient scopes. A backend JSON test does not replace broker/backup/vendor verification. For every test, record environment, source version, actor/purpose, and coverage limitations.

### 44.2. Test valid business use cases

If output drops `rawPhone` for customers while a courier on an active task can no longer contact them, the team must fix the task-specific required profile rather than exposing raw data on the general status endpoint.

### 44.3. Test failure evidence must stay safe

Never attach real requests/responses containing PII to CI reports. Use synthetic canaries, bounded error categories, and controlled evidence links.

## 45. Developer and data owner review questions

### 45.1. Before removing a field

- Which business purpose does the field serve, and who is its source/owner?
- Is the data raw, derived, masked, or tokenized?
- Is the field mandatory for a specific actor/action/recipient?
- Is it on an Integrity/Availability critical path?
- What are its source label, retention, legal hold, and recipient obligations?
- Does the field appear in DB queries, APIs, events, logs, exports, AI context, and test datasets?
- Are baseline/current contract versions accurate?
- Are there aliases/flattening/dynamic maps making a field look dropped when it remains?

### 45.2. After the fix

- Does the actual deployed payload match the allowlist across success/error/optional paths?
- Does the backend enforce query projection and server authorization?
- Are new fields approved or excess?
- Do required fields, legitimate user workflows, and mandatory audits still work?
- Do sources, gateways, brokers, APM, warehouses, or external vendors hold data copies needing action?
- Are backward-compatible legacy clients/events still retaining raw fields?
- Do removed fields have trusted evidence, reviewers, and timestamps?
- Are scanners/connectors healthy, snapshots complete, and pagination unskipped?
- What triggers re-verification when schemas/recipients/policies change?

### 45.3. When reporting

- Is the unit schema field, occurrence, or field–copy edge?
- Is the count verified removed or net decrease?
- What are the denominator, `baselineRef`, `currentRef`, and scope?
- Where do sensitive residuals/Unknowns sit?
- Are copy outcomes (`Verified`, `Pending`, `Held`, `Unknown`) included?
- Are zero denominators or missing data handled as N/A?
- Have business functionality and tenant authorization been tested?
- Can the dashboard expose raw identities/credentials via exports?

## 46. Scenario exercises with guided solutions

### A. Field count drops when API errors

**Prompt:** Baseline has 10 fields; post-deploy HTTP 500 responses contain only `message` and `traceRef`. Dashboard reports 8 fields reduced.

**Solution:** Do not recognize Verified minimization because business functionality failed and responses do not belong to the success profile. Separate error-path contracts; verify positive success first.

### B. Raw phone is renamed

**Prompt:** `recipientPhone` disappears and `mobileContact` appears, both mapping to the same raw source.

**Solution:** Schema diff shows 1 removed/1 added yet semantic field removed = 0. Update canonical identity mapping; do not reward the ratio.

### C. New approved field

**Prompt:** Baseline 12 fields; 9 removed, 3 kept, and 1 valid `deliveryWindow` field added.

**Solution:** Verified removed = 9, current = 4, net decrease = 8, added = 1, reduction = 9/12 = 75%, completeness = 4/4; report each figure explicitly.

### D. Status DTO accurate yet repository runs `SELECT *`

**Prompt:** Endpoint returns 3 approved fields while the query reads 11 columns.

**Solution:** `API_RESPONSE` dropped 8; `DB_READ` has no matching reduction. Add SQL projection and inspect actual query shapes and tenant/record scopes.

### E. Masked on the frontend

**Prompt:** React renders `*****123`, yet network payload still holds phone.

**Solution:** Visible presentation changed; backend fields removed = 0. Enforce server-side field projection/masked responses per authorized profile.

### F. One Restricted excess

**Prompt:** 100 baseline fields, 99 verified removed, 1 Restricted payment credential remains in the response.

**Solution:** Count 99 does not erase the incident. Trigger risk-based exposure alerts, containment, recipient/copy reviews, and remediation.

### G. Record deletion

**Prompt:** 1 million expired rows deleted from the database while the schema keeps the same 20 columns.

**Solution:** Minimized schema field count = 0; track row/copy disposition, retention/hold outcomes, and restore verification metrics separately.

### H. Event v1 remains in DLQ

**Prompt:** Producer v2 sends 5 fields instead of 12, yet v1 events remain stored.

**Solution:** v2 `EVENT_PAYLOAD` reduction within versioned scope; historical copy disposition/DLQs/replay are separate obligations, not universal erasure.

### I. Cloud scanner hits 403

**Prompt:** Previous scan saw 9 fields; after permission failure it sees 0.

**Solution:** `UNKNOWN`/`PARTIAL` and source health alert, never `verifiedRemoved=9`. Repair the connector and re-run with pagination and capability checks.

### J. Tokenization and hashing

**Prompt:** Replacing `rawEmail` with `hashedEmail` and calling the data anonymous.

**Solution:** Insufficient. Hashes can be linkable/dictionary-guessable and tokenization has lookup mappings; report representation transformation with re-identification review rather than counting raw fields semantically removed.

### K. Form stops asking for phone number

**Prompt:** UI drops phone, yet backend still accepts and logs it if a client sends the extra property.

**Solution:** Collection boundary not met. Enforce strict DTO/schemas rejecting unknown sensitive properties, safe error logging, and HTTP/request instrumentation tests.

### L. Shorter prompt

**Prompt:** RAG shrinks from 8,000 to 4,000 tokens yet still carries raw `supportNote`.

**Solution:** Token count fell, while sensitive field reduction may be 0; inspect current ACLs/purposes/recipients and prompt field profiles.

### M. Wrong completeness calculation

**Prompt:** Required set is `orderRef`, `status`, `ETA`; current returns only `orderRef` and `ETA`.

**Solution:** 2/3 completeness — fails Verified minimization even if all other raw fields were removed. Fix serializer/functionality.

### N. Nonproduction uses synthetic values

**Prompt:** Test dataset keeps 12 columns with freshly generated fake values.

**Solution:** Zero schema field removal if columns stay unchanged; recognize under separate test-data provenance/de-identification/copy minimization metrics.

### O. Metrics with Unknown field tier

**Prompt:** Unknown-labeled fields are not counted sensitive, showing high-risk residual = 0.

**Solution:** Avoid Unknown→Low. Report unknown categories, owner reviews, and source discovery capabilities.

### P. Field removed after data sent to partner

**Prompt:** Webhook v2 drops `address`, yet the partner holds CSV v1.

**Solution:** New egress boundary minimized; old recipient copy remains pending/unknown. Revoking/restricting downloads does not prove partner deletion.

## 47. Metric implementation roadmap by maturity level

### 47.1. Stage 0 — no reliable baseline yet

Teams only have self-reported field counts in spreadsheets or screenshots. First pick **one high-risk feature/boundary** with a data owner, purpose profile, baseline schema, and actual response tests. Never present pretty numbers when sources lack evidence.

### 47.2. Stage 1 — approved allowlist and baseline

Lock field names + canonical identities, approved necessary sets, response/input DTOs, schema tests, and versioned baselines. Count removed/excess/added/retained within one clear cohort.

### 47.3. Stage 2 — runtime verification

Add actual deployed API responses, SQL projections, event contracts, log/APM probes, and negative authorization tests. Separate `SCHEMA_CHANGED` from `VERIFIED_AT_BOUNDARY`, adding source health and Unknown handling.

### 47.4. Stage 3 — cross-copy and risk prioritization

Expand to exports, warehouses, historical Kafka events, external partners, test/CI copies, backups, and RAG. Report risk-tiered current excess, recipient/copy statuses, and retention/deletion evidence. Never blindly sum fields across all boundaries.

### 47.5. Stage 4 — continuous detection and prevention

CI schema diffs and policy-as-code, event-driven alerts for new fields, runtime synthetic canaries, deployment and rollback checks, provenance QA, auto-generated actionable findings, and periodic source reconciliation. Periodically rebaseline when purposes/policies change.

### 47.6. Choose targets by risk

Never demand "every API must cut 50% of fields": already-minimal APIs may cut nothing. Focus on **no unapproved high-risk fields, required completeness, evidence coverage, and drift prevention**, with owner-defined risk targets.

## 48. Design and operations checklist for Minimized field count

### 48.1. Metric contract

- [ ] Unique `metric_id` and version; owner identified and approved.
- [ ] Purpose, actor, action, recipient, and system boundary defined.
- [ ] Unit defined: logical field, leaf path, occurrence, or field–copy edge.
- [ ] Baseline/current contract refs and deployment/environment/time clear.
- [ ] Approved required set N and canonical identity mapping come from trusted sources.
- [ ] Removed numerator includes only approved, verified, unnecessary baseline fields.
- [ ] Denominator is eligible baseline, never indiscriminately all database fields.
- [ ] Zero denominator/N/A and Unknown/Partial have explicit semantics.
- [ ] Scope changes and new approved fields are reported separately.

### 48.2. Data semantics and permissions

- [ ] Source classification/owner/purpose carry provenance.
- [ ] Renames, flattening, nulls, CSS hiding, masking, and encryption are not mistaken for removal.
- [ ] Nested/array/dynamic paths are handled at proper granularity.
- [ ] Residual sensitive fields and Unknown risks have separate categories.
- [ ] Server-side tenant/record/field/action authorization is tested.
- [ ] Necessary fields and positive business functionality remain intact.
- [ ] C/I/A and retention/hold/recipient obligations are not overlooked.
- [ ] Data owners approve declassification/necessity changes per policy.

### 48.3. Implementation engineering

- [ ] Input DTO allowlists and unknown-field handling.
- [ ] Output DTOs are not ORM entities; actual serializers enforce strict schemas.
- [ ] SQL projections select exact columns and filter by verified scope.
- [ ] Event bodies, headers, and keys have approved schemas.
- [ ] Gateways/WAF/APM/ORM/HTTP clients do not capture raw fields outside policy.
- [ ] Caches/exports/BI/partners/RAG recipients and historical copies are checked.
- [ ] Test/CI fixtures are synthetic-by-default without arbitrary production copies.
- [ ] Restores/replays enforce current deletion/correction gates.
- [ ] Policy/spec examples have been translated into tested real enforcement.

### 48.4. Evidence and monitoring

- [ ] Runtime paths cover success, errors, optionals, and feature-flag variants.
- [ ] `evidenceRef`, `policyVersion`, scan capabilities, `snapshotAt`, and verifiers are explicit.
- [ ] Detector 403/timeout/partial/pagination errors → UNKNOWN, never pass.
- [ ] Never trust user/client `POST` of state `VERIFIED`.
- [ ] No raw sensitive matches/values in monitoring tables, logs, or alerts.
- [ ] Metrics publish aggregate bounded labels and source health.
- [ ] Dashboards include required completeness, new fields, current excess, and Unknown.
- [ ] Critical high-risk field exposures alert independently of percentages.
- [ ] Scope/version changes and rollbacks do not distort trend comparisons.
- [ ] Remediations carry owners, policy deadlines, and actual readbacks.

### 48.5. Reporting

- [ ] Write "at verified boundary and profile" instead of "all data."
- [ ] State absolute fields removed, net change, and newly added.
- [ ] State denominator and necessary-field completeness.
- [ ] State sensitive residual/excess and unknown coverage.
- [ ] Never conflate schema removal with historical data deletion.
- [ ] Distinguish `Verified`, `Pending`, `Held`, and `Unknown` on copies when applicable.
- [ ] Retain evidence/owner/policy versions and technical limitations.
- [ ] Never equate STEP 4 technical completion with professional Content QA or production compliance approval.

## 49. Self-check questions and summary

### 49.1. Quick questions

1. If 11 baseline fields change to 3 current fields by dropping 9 and adding 1, what is **removed count**? → **9**, while net decrease = 8.
2. If a raw field is renamed, does it count as removed? → No, if semantics and exposure remain.
3. If a JSON key exists with `value=null`, has the schema field been removed? → Not yet.
4. If the output DTO is minimal yet the database runs `SELECT *`, is the entire pipeline minimal? → No; boundaries have distinct states.
5. If a detector hits 403 and sees no fields, what should the metric report? → Unknown/Partial, not Verified.
6. If a Restricted field remains in the response despite removing 90% of baseline fields, what takes priority? → Risk/incident handling, not just the ratio.
7. If old Kafka events remain in a DLQ, does a minimal v2 schema prove data was globally removed? → No.
8. If a required business field disappears, is the count reduction accepted? → No, if functionality/evidence violates acceptance.
9. If a valid backup is on hold, should it be deleted to raise KPIs? → No; use hold-aware disposition/restore gates.
10. If a chatbot prompt becomes shorter, is token reduction equal to field reduction? → Not necessarily.

### 49.2. Defining a good outcome

A quality **Minimized field count** program does not merely drive field counts down endlessly. It proves every collected/read/shared field has an **explicit purpose, owner, classification, proper representation, access scope, and lifecycle**, while excess fields are removed at boundaries with evidence and **without breaking legitimate operations**.

### 49.3. Areas remaining Unknown

Accept and transparently report unobserved sources, private vendor copies, unsupported file formats, historical events, and limited scan modes. "Everything checked" holds only for the stated scope, versions, and capabilities.

---

**Key takeaway:** **Minimized field count** is **the number of field identities intentionally removed and verified at an exact purpose–actor–action–recipient–boundary**, not a mechanical difference in JSON key counts. Report **baseline, current, verified removed, newly added, current excess, required-field completeness, and evidence coverage**; a field renamed, nulled, masked, hashed, encrypted, or missing due to errors **is not automatically a removed field**. Separate improvements at **API/SQL/event/log/AI/test boundaries** from data remaining in **caches, exports, DLQs, warehouses, SaaS, and backups**; retention, holds, deletion, correction, and restores have separate evidence. A high number never excuses **Restricted/Unknown residual fields, tenant authorization gaps, broken functionality, or scanner outages**. State results strictly within the verified scope, with clear owners, policy versions, and next actions.
