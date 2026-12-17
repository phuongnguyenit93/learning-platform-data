# Data Minimization by Architecture

## 1. Data Minimization Is an Architectural Decision

**Data minimization** is the principle of collecting, using, sharing, and retaining only data appropriate for a **specific, necessary, and defined purpose**. In system architecture, the critical question is not just "can this data be stored?" but "which component truly needs which data, at what granularity, for how long, and for what operation?".

Suppose an e-commerce service needs to deliver an order. The fulfillment system may need the recipient's name, address, and a contact method during the delivery window. However, a system tracking on-time delivery rates typically only needs the order reference, status, and region-level aggregates. If every service receives the full customer profile table, unnecessary data spreads across logs, caches, queues, analytics replicas, and third-party systems.

Effective data minimization must be designed **before data enters the system** and enforced across every boundary. Dropping columns after data has been replicated to ten places is far harder than designing each component to receive only what it needs from the start.

Within module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, data minimization connects directly to:

- **Least privilege:** services read only the fields required for their task and within their authorized scope.
- **Secure defaults:** unapproved fields or purposes are never collected, exposed in APIs, or replicated automatically.
- **Defense in depth:** data is constrained across forms, APIs, services, events, storage, and observability channels.
- **Fail-safe error handling:** authorization or validation errors must never dump entire profiles for "easy debugging."
- **Trust boundaries:** every crossing between services, tenants, vendors, or storage zones is a checkpoint to re-evaluate required data scope.
- **Attack surface reduction:** less sensitive data means fewer places storing, processing, copying, or potentially leaking it.

### Learning Objectives

After this lesson, learners can:

1. Distinguish data minimization from encryption, masking, and access control.
2. Construct a mapping of **purpose → data fields → components → retention → processing basis**.
3. Design APIs, events, databases, and logs containing only necessary data.
4. Identify easily overlooked derived data, copies, caches, backups, and telemetry.
5. Build lifecycle limits and verify deletion or cessation of data use.
6. Evaluate trade-offs among business accuracy, performance, investigability, and privacy.

## 2. Distinguishing Data Protection Controls

| Control | Primary Question | Example | Limitation to Understand |
| --- | --- | --- | --- |
| **Data minimization** | Is this field needed for this purpose? | Analytics receives region codes instead of home addresses | Must be evaluated end-to-end across data flows and copies |
| **Purpose limitation** | For which defined purpose is the data used? | Shipping address is not automatically usable for advertising | A field needed for purpose A must not be reused automatically for B |
| **Access control** | Who is allowed to read or write? | Only the delivery service reads addresses | Excess data still exists and remains exposed if breached |
| **Encryption** | Who can decrypt or observe data in transit or at rest? | Encrypting addresses at rest | Services authorized to decrypt still process all collected data |
| **Pseudonymization** | Can direct identifiers be replaced with surrogate codes? | Using `customer_ref` instead of email | Data can still be re-linked to individuals via mapping keys |
| **Aggregation** | Can group metrics replace individual records? | Successful orders per day and region | Small groups or cross-dataset joins can still reveal individuals |
| **Retention/deletion** | Until when must the data be kept? | Deleting delivery contact after purpose expiry | Must also handle caches, events, replicas, and backups |

**Encryption does not replace data minimization.** Encrypting an entire customer profile and distributing it to every service still creates unnecessary access paths. Likewise, hashing an email does not automatically make data anonymous: email addresses have predictable domains, hashes can be brute-forced, and linkability via auxiliary data remains.

Not all data relating to a person is forbidden to collect; the rule is to establish **clear necessity, appropriate scope, and bounded retention**. In practice, decisions must also align with applicable laws, contracts, and organizational policies in operating jurisdictions. This lesson focuses on technical design rather than prescribing universal legal retention periods.

## 3. Defining "Necessary" via Purpose and Data Contracts

A collection decision can be described using six elements:

~~~text
Purpose -> Operation -> Data fields -> Granularity
        -> Receiving actor/process -> Retention + termination condition
~~~

For example, "improve customer experience" is too broad to justify retaining every field. A narrower, verifiable purpose is "calculate on-time delivery rate by province and week." For this purpose, minimum fields can be week, province code, total orders, and on-time orders; recipient name, phone number, street address, and product browsing history are unnecessary.

### 3.1. Sample Decision Matrix

Assume a system supports ordering, payment, delivery, support, and analytics:

| Purpose | Required Data | Data Not to Forward | Receiving Component | When to Review for Deletion/Reduction |
| --- | --- | --- | --- | --- |
| Session authentication | Session reference, expiry timestamp, account status | Delivery address, order history | Identity service | When session expires or is revoked |
| Order creation | Cart reference, items, quantities, total amount, customer reference | Date of birth, full clickstream history | Order service | Per order lifecycle and record-keeping obligations |
| Delivery | Order reference, shipping address, required contact method | Payment details, shopping preferences | Delivery service | After delivery completion and post-delivery issue window |
| Payment | Amount, currency, order reference, provider-issued token | Raw card number, shipping address if unneeded by processor | Payment service / provider | Per transaction processing window and retention obligations |
| Performance metrics | Appropriately granular region code, day/week, order status | Name, email, phone number, exact address | Analytics pipeline | Per analytics window and aggregated data policy |
| Customer support | Ticket ID, order status, contact info needed for the case | Full profile and sensitive authentication data | Support service | When case closes, except where valid obligations require retention |

These deletion trigger examples describe **business conditions**, not a complete legal retention policy. Concrete retention durations must match each data category and real obligations; a single TTL cannot apply blindly to all orders or records.

### 3.2. Screening Questions Before Adding a Field

For every proposed field, architects require business teams to answer:

1. **Specific purpose:** which operation will fail if this field is missing?
2. **Lower-data alternative:** can a boolean flag, value range, region code, or opaque reference replace the raw value?
3. **Timing:** must it be collected at registration, or only when the user invokes the feature?
4. **Processing location:** does it need to leave the device, the owning service, or the organization?
5. **Precision:** do we need a full street address, postal code, province, or only aggregated statistics?
6. **Lifetime:** what signal marks the end of the purpose, and what happens to copies?
7. **User choice and basis:** is optional data clearly separated from mandatory data?
8. **Cost of exposure:** how does this field increase breach, profiling, or misuse risk?

Without a verifiable answer to question 1, the field should not enter the data contract. If an answer exists yet questions 2–6 offer a leaner alternative, document why the broader collection is still chosen.

## 4. Start with Data Flow Diagrams and Trust Boundaries

Inventory **data sources**, processing systems, data sinks, and export paths. Do not draw only the primary database; include support tools, observability, ETL, admin consoles, and third-party providers.

~~~text
 [User / Device]
           |
           | Checkout form (only fields needed for checkout)
           v
 +---------------------+
 | API Gateway / BFF   |  <- Trust boundary: client -> backend
 +---------------------+
           |
           v
 +---------------------+      +----------------------+
 | Order Service       |----->| Payment Service      |
 | order_id, line items|      | amount, payment token|
 +---------------------+      +----------------------+
           |
           | order_id + delivery_ref (never full profile)
           v
 +---------------------+      +----------------------+
 | Delivery Service    |----->| Delivery Provider    |
 | contact, address    |      | required delivery data|
 +---------------------+      +----------------------+
           |
           | status + region at needed granularity
           v
 +---------------------+
 | Analytics           |
 | aggregated metrics  |
 +---------------------+

 Alongside each arrow: verify purpose, fields, permissions, TTL, and copies.
~~~

Boundaries to state explicitly:

- **Client → Server:** inputs may be controlled by users or attackers; the server must not accept every field simply because the client sent it.
- **Service → Service:** downstream services receive only task-required fields and hold scoped permissions.
- **Tenant → Tenant:** order references must never allow cross-tenant access, even with minimized payloads.
- **Organization → Third Party:** payloads must be tailored to contractual terms and actual provider requirements.
- **Production → Analytics/Support/Observability:** auxiliary read paths can still create sensitive copies outliving source records.
- **Operational Zone → Backup/Archive:** recovery snapshots do not disappear automatically when primary records are deleted.

Label each edge on the diagram:

~~~text
[Purpose] + [Data fields] + [Sensitivity] + [Allowed recipient]
          + [Access check] + [Retention] + [Audit owner]
~~~

Trust boundaries thus become concrete enforcement checkpoints rather than abstract lines.

## 5. Minimal Collection at the UI and API Layers

### 5.1. Just-in-Time Collection

Do not ask for home address, phone number, date of birth, or occupation during signup if account creation does not require them. Request delivery information only when a customer chooses delivery; request supplemental details only for services or regions with corresponding conditions.

**Progressive collection** means asking for data when the relevant workflow occurs, explaining the purpose, and taking only what is needed. Balance user experience: extra prompts can add friction; user selections can be saved if helpful, provided they have a dedicated purpose and retention policy rather than indefinite storage by default.

If you only need to know a user is **at least 18 years old**, an age-verification assertion or eligibility confirmation can involve less data than storing full date of birth and ID document images. Still, evaluate verifier trustworthiness, spoofing resistance, validity periods, and audit obligations before selecting that model.

### 5.2. Allowlist APIs Instead of "Accept All and Filter Later"

A common mistake is persisting raw request inputs directly:

~~~typescript
// Avoid: body may contain fields outside the contract.
await orders.create({ ...req.body, customerId: req.user.id });
~~~

A controlled design should:

1. Validate input schemas using an **allowlist**.
2. Reject or strip out-of-contract fields under a consistent policy; for sensitive APIs, prefer rejecting to catch integration bugs early.
3. Derive identity, tenant, and permissions from trusted server-side authentication context.
4. Map only approved fields into persistence models.
5. Return only fields defined in the caller's response contract.

TypeScript example using Zod (assuming prior authentication middleware):

~~~typescript
import { z } from "zod";

const CreateOrderInput = z.object({
  cartId: z.string().uuid(),
  destinationRef: z.string().uuid(),
  shippingOptionId: z.string().uuid()
}).strict();

type Principal = { userId: string; tenantId: string };

async function createOrder(rawBody: unknown, principal: Principal) {
  const input = CreateOrderInput.parse(rawBody);

  // Verify cart and destinationRef belong to the right tenant/user.
  // Never treat UUID format or schema validation as authorization.
  await authorizeCart(principal, input.cartId);
  await authorizeDestination(principal, input.destinationRef);

  const order = await orderRepository.create({
    cartId: input.cartId,
    destinationRef: input.destinationRef,
    shippingOptionId: input.shippingOptionId,
    customerRef: principal.userId,
    tenantId: principal.tenantId
  });

  return {
    orderId: order.id,
    status: order.status,
    total: order.total
  };
}
~~~

*`authorizeCart`, `authorizeDestination`, and `orderRepository` are illustrative interfaces; real implementations must handle transactions, TOCTOU protection, and authorization on actual objects.*

Here, **destinationRef** is merely an opaque reference key to an address record managed by an appropriately authorized service. Using references curbs address proliferation, yet the reference key itself is not proof of access permission. Receiving services must verify permissions and purpose before resolving it.

### 5.3. Responses and Admin Endpoints Must Also Be Minimal

Endpoints that auto-serialize full database entities can accidentally expose newly added columns later. Build explicit **response DTOs** tailored per role and use case. For internal tools, avoid the excuse "admins need to see everything": support staff may only need order status and the last four digits of a contact number, while fulfillment staff need the full contact number during active delivery.

For list, search, and export APIs, also restrict filterable and sortable fields. Prevent sensitive data inference through result counts, error messages, timing differences, or unrestricted aggregate queries.

## 6. Separating Data by Purpose at the Storage Layer

### 6.1. Avoid the "Mega Profile Table" Shared by Every Service

A single `customer_profile` table holding identity, payment info, purchase history, phone, address, devices, and marketing data encourages overly broad read grants. A cleaner boundary layout:

| Ownership Scope | Primary Data | Read Access |
| --- | --- | --- |
| Identity | `user_ref`, required credentials, session policy | Identity service |
| Orders | `order_ref`, `customer_ref`, items, status, totals | Ordering and authorized workflows |
| Delivery | `delivery_ref`, contact address, schedule, expiry | Fulfillment and chosen provider |
| Payments | `payment_ref`, provider token, transaction status | Payments; strictly scoped by function |
| Analytics | Appropriately granular aggregate metrics | Roles with approved analytics purpose |

**This does not require five physical databases.** You can start with separate schemas, privileges, or modules as long as data access paths are enforced. Physical separation only adds value if APIs, backups, admin roles, and read permissions enforce the same boundaries.

### 6.2. Choose Minimum Granularity

Examples:

- Regional shipping calculation: use postal zones or normalized regions rather than sending street addresses to the pricing service when unnecessary.
- Threshold verification: return a "pass/fail" assertion if business logic does not require raw values.
- Incident analysis: log error codes and route templates rather than storing request bodies by default.
- User segmentation: use broad age brackets when permitted by purpose and checked for re-identification risk.

**Derived data still requires governance.** Risk scores, behavioral segments, feature lists, embedding vectors, or inference outputs can still relate to an individual even without names. Never assume data is "anonymous" merely because email was omitted.

### 6.3. Storage Schemas with Explicit Expiration

Illustrative PostgreSQL schema separating delivery contact info from order records:

~~~sql
CREATE TABLE delivery_contact (
    delivery_ref UUID PRIMARY KEY,
    tenant_ref UUID NOT NULL,
    order_ref UUID NOT NULL,
    encrypted_recipient TEXT NOT NULL,
    encrypted_address TEXT NOT NULL,
    encrypted_phone TEXT,
    purpose_code TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    legal_hold BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX idx_delivery_contact_expiry
    ON delivery_contact (expires_at)
    WHERE legal_hold = FALSE;
~~~

This is an **illustrative model**, not a complete production schema: production systems need row/tenant authorization checks, key management, backup policies, business constraints, and safeguards against indefinite retention. The **expires_at** field must be computed from valid purposes and approved retention schedules rather than arbitrary defaults. The **legal_hold** flag requires dedicated governance so it is never abused to keep data indefinitely.

## 7. Minimization Across Event Streams, Integrations, and Copies

### 7.1. Events Are Independent Data Contracts

An `OrderCreated` event often turns into a raw snapshot of the full order and customer. This creates shadow data stores across brokers, consumers, dead-letter queues, replay engines, and event inspection UIs.

An event supporting order-rate analytics may only need:

~~~json
{
  "event_type": "order.created",
  "schema_version": 1,
  "event_id": "c65cf16a-1966-4a34-9fb7-6f50ec2c9914",
  "order_ref": "0c888e58-78cc-4718-bc08-8215ea654388",
  "occurred_at": "2026-12-03T10:00:00Z",
  "region_bucket": "south",
  "order_total_bucket": "100k-500k"
}
~~~

All values shown are synthetic. Exclude names, phone numbers, shipping addresses, payment tokens, or detailed cart contents unless consumers genuinely require them. When an authorized consumer needs additional fields, pass a reference and require calling a dedicated API where the data owner verifies service identity, tenant, purpose, and field scope.

Reference-based designs carry trade-offs: they introduce runtime coupling to source services, added latency, and call-failure modes. Evaluate reliability, use short-TTL caches if needed, and avoid replicating sensitive fields where unnecessary. When a specific consumer genuinely needs full payloads, publish a dedicated event with controlled subscribers, retention, and payload protection instead of broadcasting on a shared topic.

### 7.2. Commonly Overlooked Copies

| Data Path | Risk | Architectural Control |
| --- | --- | --- |
| Message broker / DLQ | Payloads outlive the source database | Minimal schemas, TTLs, topic ACLs, DLQ handling |
| Cache / CDN | Personal data inside cache keys or cached responses | Scoped cache-control, opaque keys, TTLs, tenant partitioning |
| Search index | Full-text indexing of sensitive fields | Index only searchable fields; filter permissions before returning results |
| BI / ETL | Full-table replication into data lakes | Purpose-scoped projections, source-side aggregation where viable, catalog & retention |
| Third-party SaaS | Data exported outside organizational control | Integration-specific field allowlists, vendor governance, and retention limits |
| Backup / snapshot | Deleted records persist in backups | Retention limits, backup security, post-restore deletion re-application |
| Test / staging | Real data used for testing | Synthetic or appropriately transformed datasets; never clone production by default |

Minimization must cover **data at rest**, **data in transit**, and **operational copies generated during execution**. A service that deletes primary records on time while leaving full payloads sitting in a DLQ for months has not met end-to-end goals.

## 8. Logs, Tracing, and Metrics Must Not Break Privacy

Observability requires enough context for troubleshooting and incident response, yet logs easily become a secondary personal data store.

**Design Principles:**

1. Log **event type, timestamp, service, status, duration, error_code, correlation reference** by default; do not log request/response bodies.
2. Centralize sensitive-field redaction in shared **serializers** or logging libraries; do not rely on individual developers remembering to mask secrets.
3. Store real identities only in narrowly scoped stores when truly needed for investigation, linked via controlled reference IDs.
4. Bound metric label cardinality; avoid putting `user_id`, email, address, tokens, or raw URL queries in labels.
5. Apply sampling, TTLs, and time-bounded, approved debug modes; ensure turning on debug never accidentally dumps full production data.
6. Trace propagation may carry `trace_id`; never inject PII or tokens into baggage, span attributes, or exception messages.

Example:

~~~typescript
// Avoid: PII and tokens can enter centralized log pipelines.
logger.info("create-order", { requestBody: req.body, headers: req.headers });

// Better: record only fields approved for operational goals.
logger.info("order.create.result", {
  service: "order-api",
  operation: "create",
  orderRef: order.id,
  status: "accepted",
  durationMs: elapsedMs,
  correlationRef: req.context.traceId
});
~~~

**orderRef** and **correlationRef** remain linkable to an individual. Do not treat them as anonymous; restrict who can search them, bound retention, and control joins with primary stores. During security investigations, richer details may be necessary, but access should flow through privileged, time-limited, and audited workflows.

### 8.1. When Data "Absence" Is Also a Signal

Minimization cannot justify losing the ability to verify correct system behavior. For instance, you do not log raw tokens, yet you may need **authorization decision codes**, **policy version**, **timestamp**, **service**, and **outcome** to audit allow/deny behavior. Define **minimum sufficient evidence** based on threat models and investigative needs rather than swinging between logging everything or logging nothing.

## 9. Designing the Data Lifecycle: Create, Use, Expire, Delete

Without lifecycle governance, minimization only caps field counts while records accumulate forever. For every data class, define **purpose-end state**, **owner**, **retention period**, **deletion mechanism**, and **verification method**.

~~~text
Collect -> Validate -> Use -> Limit access -> Expire
                                            |
                         +------------------+-----------------+
                         |                                    |
                       Delete                     Retain under explicit
                         |                         valid obligation/hold
                         v                                    |
               Remove downstream copies          Review and re-evaluate
                         |
                   Verify + Audit
~~~

### 9.1. Retention Is Part of Schemas and Event Contracts

A retention policy can be represented as follows:

| Data Class | Owner | Retention Clock Start | Deletion Review Trigger | Exceptions |
| --- | --- | --- | --- | --- |
| Temporary session | Identity | Session creation | Session expiration or revocation | Justified incident investigation |
| Delivery contact | Delivery | Delivery & post-issue completion | Contact purpose ended, past approved limit | Disputes or valid retention obligations |
| Technical events | Platform/SRE | Event generation | Past defined investigation window | Open incidents requiring evidence preservation |
| Aggregated data | Analytics | Metric creation | No longer needed, or aggregation safety degraded | Applicable obligations |

These milestones are **policy triggers**, not fixed universal durations. Exact retention periods must align with specific purposes, jurisdictions, and business rules.

### 9.2. Deleting Data in Distributed Systems

Proper deletion often spans multiple steps:

1. Identify the subject, tenant, and data classes using trusted internal identifiers.
2. Evaluate requests, retention obligations, and valid exceptions.
3. Record the processing decision, scope, and deadlines across receiving systems.
4. Delete or disable source records; emit deletion signals to copy-holding consumers without leaking extra personal data inside deletion events.
5. Execute across caches, search indexes, analytics, object stores, and queues where copies exist and policy permits.
6. Track per-system status; retry failures and escalate incomplete targets.
7. Ensure **backup restores**, **event replays**, or **resynchronizations** do not resurrect deleted data.

Illustrative scheduled cleanup for expired delivery records (PostgreSQL):

~~~sql
DELETE FROM delivery_contact
WHERE expires_at < CURRENT_TIMESTAMP
  AND legal_hold = FALSE;
~~~

Production systems must batch deletions safely for database load, audit deleted row counts per run, manage failures, and ensure no active business references still rely on the records. Deleting from the primary table does not remove rows from snapshots, WAL archives, replicas, or external systems. **Backups** follow distinct lifecycles and deletion models; establish bounded backup retention, controlled restore access, and post-restore deletion re-application procedures.

### 9.3. Avoid Keeping History Forever "Just in Case"

The "might be useful someday" mindset is a primary driver of over-collection. When a new analytics need arises, document its purpose, evaluate minimal data and processing basis, and build an appropriate pipeline. Never default to dumping all historical data indefinitely into a data lake.

## 10. Analytics, Machine Learning, and Derived Data

Analytics pipelines easily spawn untracked copies: raw events → staging tables → features → model artifacts → reports. Apply minimization questions at **every stage**.

| Need | Lower-Data Alternative | What Must Be Checked |
| --- | --- | --- |
| Completed orders by province | Daily/weekly regional aggregates | Can small groups reveal individuals? |
| Conversion measurement | Metrics across sufficiently large cohorts | Is a persistent personal ID needed? |
| Fraud detection | Only required and evaluated features | Bias impact, retention, permissions, linkage risk |
| Product recommendations | Near-real-time signals or coarse features | History window, purpose, and user choices |
| Model training | Curated datasets with separated/restricted features | Can training examples, labels, or outputs leak information? |

**Aggregation does not guarantee anonymity.** A group of one person or data combinable with external datasets remains re-identifiable. Techniques like cohort thresholds, suppression, query limits, and differential privacy can mitigate risk when appropriate, but require careful evaluation of assumptions, utility, and privacy budgets—never treat a technique name as automatic proof of protection.

For ML, data can persist in **feature stores, training caches, checkpoints, model artifacts, or evaluation datasets**. If usage scope changes or deletion obligations apply, governance must cover those artifacts, including potential dataset or model retraining depending on context.

## 11. End-to-End Example: Verifying Eligibility Without Keeping Raw Documents

### Problem

A service restricts a feature to users meeting an age threshold. A naive, over-collecting architecture stores **date of birth, ID document photos, address, and ID numbers** directly inside `user_profile` just to answer a yes/no question.

### Minimized Design

~~~text
 [User] --- required proof ---> [Trusted Verifier]
                                       |
             assertion: eligible, scope, expiry
                                       |
                                       v
 [Application] <--- verifiable verification outcome
      |
      +--> Store only eligibility status and expiry if needed
      +--> Verify issuer, integrity, subject, purpose, and TTL
      +--> Never store ID photos or date of birth without separate justification
~~~

While assertions reduce data stored by the application, the **verifier still processes personal data**. Evaluate third-party data transfers, user rights, processing agreements, evidence retention, and issuer trustworthiness. If an assertion can be forged or replayed across accounts, minimizing fields alone is insecure. Bind assertions to the exact subject, context, and expiration; deny when verification fails.

### Comparing Approaches

| Aspect | Full Profile Collection | Minimal Assertion Storage |
| --- | --- | --- |
| Data stored by app | DOB, ID photos, ID numbers, result | Eligibility outcome, issuer, usage scope, expiry, required reference |
| Exposure surface | High volume of sensitive data in app backend | Less in app backend, but introduces boundary with issuer |
| Verification | App validates documents and anti-spoofing itself | Must verify signature/issuer, subject, audience, expiry, and replay protection |
| Auditability | Relies on retained source records | Needs minimal appropriate evidence to explain decisions |
| Trade-offs | Higher data custody liability | Dependency on verifier availability and assertion integrity |

Assertions do not fit every case: if laws or business rules demand raw records, isolate precisely what is mandatory and minimize everything else. Decisions must go through system design and privacy review rather than relying solely on technology choices.

## 12. Measuring Minimization as a System Property

A slogan like "we collect very little data" is hard to verify. Operational metrics and design checks are required:

- **Field necessity coverage:** percentage of fields with documented purpose, owner, sensitivity classification, and retention period.
- **Data copy inventory:** number of stores and streams holding each sensitive data class, including logs, queues, backups, and test environments.
- **Retention compliance:** percentage of expired records processed on schedule per approved policy.
- **Export minimization:** percentage of APIs/events emitting only contracted fields with no unexpected sensitive fields.
- **Access scope:** number of services/roles authorized to read sensitive fields versus those strictly requiring them.
- **Deletion completion:** percentage of deletion requests completed across in-scope components with audit evidence and error handling.
- **Privacy regression:** count of schema changes introducing unpurposed fields or unreviewed data flows.

Evaluate these metrics alongside **functional quality**: reducing data must not break deliveries, destroy critical investigative evidence, or corrupt access controls. The optimization target is **sufficient data for legitimate purposes**, not the lowest byte count at any cost.

### 12.1. Estimating Architectural Impact

Suppose a system processes **30,000 orders/day**, each redundant delivery contact record averages **0.5 KiB**, and it is copied into three unneeded downstream systems. Over 365 days:

~~~text
30,000 orders/day x 365 days = 10,950,000 orders/year
10,950,000 x 0.5 KiB         = 5,475,000 KiB / copy
Three copies                 = 16,425,000 KiB (~15.7 GiB)
~~~

This simple payload calculation excludes indexes, logs, metadata, backups, and storage overhead. More critical than GiB volume is that three unneeded copies created **three additional access surfaces and three deletion workflows**. If even one copy has overly broad permissions, breach risk rises regardless of storage size.

## 13. Test Design and Review Workflows

Data minimization should be embedded into **architecture reviews**, **API/schema reviews**, **threat modeling**, and **CI/CD**. Tests must verify both normal and failure paths.

| Test Case | Observed Component | Expected Outcome |
| --- | --- | --- |
| Client sends extra `birthDate` field to order API | Input validation | Reject or strip field per policy; never persist |
| Support role requests full `delivery_contact` | Owning service authorization | Return only permitted fields and records; never raw entities |
| `OrderCreated` event published | Event contract | Contains no phone number, address, token, or unneeded PII |
| Debug logging enabled during production error | Logging/redaction | Never emits request bodies, cookies, or Authorization headers |
| Data expires | TTL worker + consumers | Processed per policy at source and in-scope replicas |
| Old snapshot restored | Backup/recovery | Recorded deletions remain enforced post-restore |
| Analytics service queries by `user_id` | Purpose + access control | Receives only dataset scoped to approved purpose and privileges |
| User supplies order ID from another tenant | Authorization | Lookup denied despite syntactically valid reference |
| New column added to database | DTO/schema contract | Not exposed automatically through APIs, events, or logs |

### 13.1. Automated Schema Checks

Store a **data contract** declaring allowed fields and purpose per API/event. Illustrative example:

~~~yaml
name: order.created
owner: order-platform
purpose: downstream-order-processing
fields:
  - name: event_id
    classification: internal
  - name: order_ref
    classification: personal-linkable
  - name: occurred_at
    classification: internal
  - name: order_status
    classification: internal
forbidden_fields:
  - email
  - raw_phone
  - shipping_address
  - access_token
review_on_schema_change: true
~~~

Contract validators can check serialized events against allowlists and flag new fields. However, **denylists are never exhaustive**; treat allowlists as the source of truth, review semantics of new fields, and guard against sensitive data smuggled inside free-text fields like `description`, `message`, or error strings.

### 13.2. Pre-Approval Architecture Checklist

- [ ] Every processing purpose is specifically described and has an owner.
- [ ] Every collected field has documented necessity, granularity, and collection timing.
- [ ] Optional data, mandatory data, and processing bases are clearly distinguished.
- [ ] API inputs/outputs enforce allowlists; raw entities are never serialized indiscriminately.
- [ ] Services and tenants access only authorized fields and objects.
- [ ] Events, queues, caches, logs, traces, BI, and vendors are mapped in the data flow diagram.
- [ ] All copies have defined retention limits, owners, and access policies.
- [ ] Expiration/deletion/recovery workflows and execution verification exist per data class.
- [ ] Derived data, aggregates, feature stores, and model artifacts are evaluated for linkability risk.
- [ ] Tests cover excess inputs, authorization failures, stale copies, and debug logging.
- [ ] Schema changes or new integrations require privacy and security review.

## 14. Practice Exercises

### Exercise A — Redesigning a "Shared Profile"

A platform stores a single **customer_profile** table containing: `customer_id`, `email`, `full_name`, `phone`, `home_address`, `birthday`, `payment_card_number`, `purchase_history`, `marketing_preferences`, `device_history`. Four services—Order, Delivery, Analytics, and Support—all have `SELECT` access on the whole table and share backups. The `OrderCreated` event broadcasts the entire profile to all consumers.

Propose:

1. Minimum data required by each service per specific purpose and operation.
2. At least three trust boundaries and corresponding controls.
3. Replacement API or event contracts for the `OrderCreated` payload.
4. Lifecycles for delivery contact info, analytics data, and backup copies.
5. Two regression tests preventing new columns from leaking automatically.

**Evaluation Hints:** separate card data from Order and use provider-appropriate payment mechanisms; Delivery receives addresses and contacts only for active deliveries; Analytics uses cohorts or aggregates; Support sees case-approved fields; all reference IDs still require authorization checks.

### Exercise B — Trade-Off Decision

An SRE team requests storing **all HTTP request bodies** for 180 days to debug rare incidents. A product team proposes collecting continuous GPS coordinates to predict delivery ETAs, whereas the current system uses region codes. Write a brief response covering:

- Exact goals and necessary evidence.
- Lower-data alternatives (structured telemetry, incident-triggered diagnostics, region buckets, or on-device calculation where feasible).
- Security, privacy, accuracy, and operational risks.
- Retention boundaries, access controls, and verification mechanisms before enabling in production.

### Exercise C — Cross-System Deletion Audit

A customer requests personal data handling for a completed order. Data exists in PostgreSQL, cache, broker, DLQ, data lake, support system, and backups. Build a table mapping **system → data category → current purpose → handling decision → owner → completion evidence**. Distinguish immediately deletable data, data under valid retention obligations, and data handled via backup lifecycle rotation.

**Pass Criteria:** solution addresses shadow copies and restore workflows, does not infer "deleted" from one SQL command, and enforces authorization and tenant boundaries.

## 15. Design Summary

**Data minimization by architecture** is executed through a concrete chain of decisions: defining purpose, choosing minimal fields and granularity, governing data at every trust boundary, bounding permissions and storage locations, designing retention lifecycles, and verifying deletion. It complements encryption, authentication, authorization, and defense in depth, and cannot be replaced by them.

A useful question before any schema, API, or event change is: **"If this data is leaked, copied, or cannot be deleted, is collecting and transmitting it truly essential for the stated purpose?"** If the answer is unclear, narrow the scope further before shipping.
