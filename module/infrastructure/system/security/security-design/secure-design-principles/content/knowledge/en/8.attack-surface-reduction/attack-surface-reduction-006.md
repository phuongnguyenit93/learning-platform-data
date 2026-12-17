# Reducing Collected Data

> **Chapter:** Attack Surface Reduction  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Shrink the attack surface by limiting the data a system receives, creates, transmits, and retains to actual needs. This lesson applies least privilege, secure defaults, defense in depth, fail-secure error handling, and trust boundary evaluation **right from design time**.

## 1. Why Is Collecting Less Data a Security Decision?

A support scheduling app might only need a display name, contact channel, appointment time, and problem description. If the form also demands date of birth, home address, ID document photos, and full order history despite not needing them to schedule support, the system needlessly creates high-value assets for attackers. That data can pass through APIs, logs, queues, analytics, backups, or external vendors; every stop adds another point that can be accessed or misused.

**Reducing collected data (data minimization at collection)** is the design decision to accept only the attributes, granularity, and volume of information sufficient to fulfill a defined purpose, within the required context and timeframe. The goal of this lesson is **attack surface reduction**: when a data category is never collected, fewer processing paths, access permissions, copy stores, and exposure consequences exist around it.

This is not advice to "always collect as few bytes as possible." For instance, a system needs sufficient data to prevent fraud, verify authorization, record mandatory audit events, or meet approved business requirements. Design must distinguish **necessary data**, **nice-to-have data**, and **data collected on the assumption it might be useful someday**.

After this lesson, learners can:

1. Inventory collected data and identify the specific purpose of every field.
2. Spot redundant data across forms, APIs, telemetry, logs, replicas, and external integrations.
3. Propose progressive collection, field allowlists, derived/aggregated values, and avoiding raw payload storage.
4. Design controls at trust boundaries, including system state when data is missing, malformed, or exceeds expectations.
5. Set verification criteria for business completion, data reduction, and residual risk before deployment.

## 2. Distinguishing Collection, Processing, Retention, and Sharing

A system might shorten data retention while still over-collecting upfront. To decide the right place for change, separate the stages:

| Activity | Design Question | Risk Example |
|---|---|---|
| **Collection** | Which fields do clients, APIs, SDKs, or partners send into the system? | API accepts full customer profile solely to confirm an order ID. |
| **Processing / use** | Which components transform, analyze, or read the data? | Worker can access entire sensitive records despite needing only one status. |
| **Transfer / sharing** | What data crosses to another service, account, or vendor? | Sending raw logs containing phone numbers to an analytics tool. |
| **Storage** | Where does data reside across DBs, object storage, caches, logs, or queues? | Raw payload saved in both the DB and a dead-letter queue. |
| **Retention / deletion** | How long must it be kept and how are copies purged per policy? | Data deleted from main table yet remains in long-term snapshots. |

**Collecting less right at the input boundary** is generally stronger than ingesting everything and masking it in the UI: copies generated mid-processing may already hold unnecessary data. Still, some workflows legitimately require receiving sensitive data briefly for verification followed by rapid deletion. In those cases, document the rationale, processing zone, lifetime, and who may view the data.

These protections reinforce one another:

- **Data minimization:** Strip unneeded data at the source or before the next boundary.
- **Least privilege:** Restrict which users/processes may access the data that must remain.
- **Secure defaults:** Optional fields and extra collection flows are disabled/not requested by default unless business needs require them.
- **Defense in depth:** Enforce API allowlists, restrict store permissions, and exclude sensitive fields from logs where appropriate.
- **Fail secure:** Never fall back to logging full payloads or loosening schemas on processing errors.

Reducing data must go hand in hand with **reducing access paths and copy counts**, otherwise uncontrolled trust boundaries remain.

## 3. Identifying What Data Moves Through the System

Before deciding which fields to drop, build a **data flow map**. For each data type, know its origin, purpose, sensitivity, processing location, authorized viewers, retention period, and onward destinations.

```mermaid
flowchart LR
    C["User / client app"] -->|"Form, events"| A["Intake API: allowlist and validation"]
    A -->|"Required fields"| B["Business service"]
    B -->|"Minimal data"| D[("Business store")]
    B -->|"Filtered event"| Q["Queue"]
    B -->|"Secret-free event"| L["Logs / telemetry"]
    Q -->|"Approved fields"| X["Third-party service"]
    B -. "Strip extra payload before forwarding" .-> Z["Control boundary"]
```

This diagram is a conceptual example. In real systems, paths also run through mobile SDKs, CDNs, proxies, error reporters, traces, customer support tools, backups, model training datasets, and reconciliation systems. Drawing just the `users` table is not enough to see what the system collects.

### 3.1. Sample Field Inventory

| Field / Data Type | Source | Purpose | Needed? | Recommended Handling |
|---|---|---|---|---|
| `ticket_id` | Server-generated | Identify support request | Yes | Generate server-side; do not accept arbitrary client IDs |
| `contact_channel` | User choice | Deliver support outcome | Yes if contact needed | Let user pick channel; ask only matching contact info |
| `contact_value` | User input | Reply to request | Yes per chosen channel | Validate format, bound length, protect at rest |
| `issue_category` | User choice | Route request | Likely needed | Finite list of issue categories |
| `issue_description` | User input | Describe concrete bug | Yes, though not arbitrary data | Cap length; instruct users not to send passwords/tokens |
| Date of birth | User | No purpose in tech support | No by assumption | Omit from form/schema/API |
| ID document photo | User | Unneeded for standard support | No by assumption | Disallow upload in this flow |
| Full order history | Other system | Likely needs only relevant order ID | No for full history | Look up by valid ID, fetch only needed attributes |
| Session token / Authorization header | Client | Authentication, authorization | Needed to handle request | Validate at proper boundary; never log raw token to logs/analytics |

This table assumes **a standard support application**. If a special identity-verification workflow exists, the design team must define its distinct purpose, trigger conditions, permissions, and retention—never using that exception as a pretext to collect ID documents from everyone by default.

### 3.2. Inventory Questions to Answer

For every proposed field, ask:

1. Which feature **cannot operate properly** without this field?
2. Can the info be fetched from an authorized internal source instead of asking the user again? Does that lookup open a new access privilege?
3. Can a flag, status, reference code, range bucket, or aggregate replace the granular value?
4. Is the info needed right now, or only upon reaching a specific business step?
5. Which parties need to see the raw value, and who only needs the derived outcome?
6. Once the purpose ends, where can it be deleted; are any retention exceptions defined?

If a purpose and accountable owner cannot be named, a new field **should not be enabled by default**.

## 4. Design Patterns for Reducing Data Upfront

### 4.1. Do Not Request Unneeded Fields

The simplest measure is **removing the field from UI and API contracts**. If a feature only needs to confirm someone meets an age requirement, consider using a `age_requirement_met` attestation from a trusted verification source (where appropriate) instead of collecting and storing full date of birth. However, a client-asserted flag is not proof; verify source, freshness, and context of any verification result.

If the system only needs one notification channel, do not require both email and phone number by default. Enable only the field matching user choice and explained purpose.

### 4.2. Progressive Collection

A multi-stage journey need not gather everything at step one:

- Browsing products: needs no payment identity details.
- Booking an appointment: needs only scheduling and confirmation fields.
- Completing a transaction: asks for additional details required for that transaction.
- Handling exceptions: collects supplemental proof only after business conditions and authority are verified.

This reduces how many users and sessions have unused data collected. Explicitly design how long drafts, temp files, and entered fields persist if users abandon mid-flow.

### 4.3. Accept Only Allowlisted Fields

Clients can send extra fields outside the UI, such as `isAdmin`, `internalNotes`, `fullProfile`, or `debugContext`. The backend must enforce a clear contract on accepted fields, data types, length limits, and authoritative sources.

```json
{
  "category": "billing_question",
  "message": "I need help with the invoice for order H-123.",
  "contact": {
    "channel": "email",
    "value": "customer@example.invalid"
  }
}
```

Pseudocode example:

```text
function createTicket(authenticatedUser, incomingRequest):
    allowed = validateStrictSchema(incomingRequest, {
        category: enumKnownCategories,
        message: boundedNonSecretText,
        contact: oneSupportedContactMethod
    })

    if allowed is INVALID:
        return REJECT_WITHOUT_PERSISTING_PAYLOAD

    enforceTicketCreationPolicy(authenticatedUser)
    ticket = {
        id: generateServerSideId(),
        ownerId: authenticatedUser.id,
        category: allowed.category,
        sanitizedMessage: allowed.message,
        contact: allowed.contact
    }
    persistTicket(ticket)
    return ticket.id
```

This is a **design pattern**, not a complete secret-filtering library. Free-text strings can still contain sensitive data pasted accidentally by users; limit content, guide users, apply appropriate masking, and restrict access. A `sanitizedMessage` helper does not guarantee catching every secret.

For out-of-schema fields, **explicit rejection** helps catch over-posting clients or contract bugs. Some protocols ignore unknown fields for version compatibility; if choosing that approach, ensure unknown fields are never persisted, forwarded, or logged verbatim. Never auto-bind all client properties directly into DB models without checking update permissions.

### 4.4. Store Only Derived or Aggregated Results When Sufficient

For instance, a reporting system might need only daily ticket counts by error category. If the goal is aggregate trends, there is no need to copy full `message` and `contact_value` fields into the analytics warehouse.

However, **hashing, encryption, or pseudonymization is not equivalent to eliminating data**. Hashes remain vulnerable to dictionary lookup on small domains; encrypted data still exists and can be decrypted if keys leak; pseudonymized data can be re-linked via mapping tables or auxiliary attributes. Evaluate re-identification, linkage, and real access needs.

### 4.5. Process at the Source Instead of Shipping Raw Data

If a device can compute a needed signal locally, ship only the approved outcome instead of raw sensor streams. For files or images, extract task-relevant properties and strip extra metadata before forwarding downstream, **when the extraction step can be trusted**.

Client-side processing shrinks data transmitted to servers, yet is not a trust boundary for authorization decisions: clients can be modified. If results govern authorization, billing, or critical controls, the server must obtain verifiable proof.

## 5. End-to-End Example: Designing a Support Request Feature

Suppose a product offers "Report Order Issue." The initial design sends the user's full profile, shipping addresses, past order history, and an app trace snippet whenever the user clicks "Submit Support."

### 5.1. Initial Design and Risks

```text
POST /support/tickets
  user_profile: full object
  order_history: every order and address
  application_logs: raw trace
  current_order_id: H-123
  problem_description: "Cannot download invoice"
```

Issues:

- A support request for order H-123 does not need every prior address and order.
- If the request errors, middleware logging raw payloads can expose sensitive attributes in logs.
- Pushing the whole event into the message broker and external ticketing SaaS multiplies copies of unneeded data.
- If support accounts can view the entire payload, compromise of one support account exposes far more data.
- Error analytics paths may unintentionally send tokens, cookies, or personal info to telemetry vendors.

### 5.2. Purpose-Bounded Design

```mermaid
flowchart TD
    U["User picks order and describes issue"] --> API["Support API"]
    API --> AUTH{"Authenticated and authorized for order?"}
    AUTH -->|No / unknown| DENY["Deny, create no ticket"]
    AUTH -->|Yes| V["Validate schema: order ID, issue type, bounded description"]
    V -->|Invalid or extra data| REJECT["Reject and return contract error"]
    V -->|Valid| MIN["Create ticket with server ID, order ID, and needed fields"]
    MIN --> STORE[("Privilege-scoped ticket store")]
    MIN --> EVT["Minimal queue event"]
    EVT --> VENDOR["Authorized support service"]
    MIN --> LOG["Log correlation ID, status, and error code only"]
```

Redesigned API contract:

```json
{
  "order_id": "H-123",
  "issue_type": "invoice_download",
  "description": "Cannot download the invoice for this order."
}
```

The server authenticates the caller, checks authorization on `order_id`, pulls minimal needed fields from the authorized order system, and mints `ticket_id`. If support only needs an email for replies, use the verified contact channel on file after checking purpose and access permissions. **Just because data already sits in a DB does not mean every service is allowed to reuse it.**

### 5.3. Boundaries and Data Transfer Policy

| Boundary | Minimal Data Potentially Needed | Should Not Send by Default | Additional Controls |
|---|---|---|---|
| Browser → Support API | `order_id`, issue type, bounded description | Full user profile, session cookie in body, order history | Order-scoped authn/authz, strict schema, size cap |
| Support API → Ticket DB | `ticket_id`, owner, order ID, approved content | Copies of all customer attributes | Least-privilege DB role, per-ticket authz, retention limit |
| Support API → Message broker | Ticket ID, status, job type | Raw request, access tokens, attachment content if unneeded | Event schema, topic ACL, retention TTL, DLQ inspection |
| Broker → Support platform | Fields needed to handle ticket per contract | Payment data, addresses from other orders, raw traces | Dedicated credentials, transport security, sharing scope checks |
| API → Logging/tracing | Correlation ID, error code, timestamp, sanitized IDs | Authorization headers, cookies, full bodies, query results | Structured logging config, source filtering, error tests |
| Core system → Analytics | Counts by issue category and time period | Free-text descriptions, emails, full ticket content | Aggregation and small-group granularity limits where needed |

**Note on correlation IDs:** A correlation ID generated for request tracing can still become linkable data if used to stitch a user's activity across multiple sources. Define its scope, retention, and lookup permissions; never assume every ID is benign.

## 6. Commonly Missed "Hidden" Collection Paths

You do not shrink the attack surface by trimming UI input fields while keeping every technical copy.

### 6.1. Logging, Tracing, and Crash Reporting

`debug` modes, HTTP body logs, exception messages, or stack traces can capture headers, tokens, payloads, DB queries, or connection strings. Designs should:

- Use a **log field allowlist** rather than logging raw requests/responses and hoping downstream scrubbers catch everything.
- Separate security audit events from routine diagnostic logs, each with appropriate data scope and retention.
- Never log credentials, passwords, tokens, secrets, session cookies, or sensitive file contents.
- Treat error message fields and partner-returned metadata as untrusted data.
- When a log formatter or secret scrubber fails, enforce a policy that drops sensitive payloads rather than reverting to raw logging.

Example of a purposeful event:

```json
{
  "event": "support_ticket_created",
  "request_id": "req-8c71",
  "ticket_id": "t-219",
  "result": "accepted",
  "duration_ms": 46
}
```

Values are illustrative. There is no need to embed full `description`, `contact`, or `authorization_header` in every success event.

### 6.2. Queues and Dead-Letter Queues

A message does not exist solely at consumption time. It can sit in brokers, retry queues, dead-letter queues, replay archives, and debugging tools. Shipping entire customer payloads "for convenience" creates uncontrolled copies.

A common pattern is sending `ticket_id` and task type so an appropriately privileged worker fetches only needed fields on demand. This carries a trade-off: the worker depends on source availability and access control; handle states where the record was deleted or permissions revoked. Never pass reference IDs while forgetting worker authorization checks.

### 6.3. SDKs, Analytics, Monitoring, and Third-Party Services

SDKs can auto-collect click events, device metadata, location, IPs, error payloads, or user identifiers. Inspect **effective configurations**, transmitted fields, purposes, destinations, permissions, and lifecycles. Do not stream all app events or free-text error descriptions to external analytics by default.

When integrating search engines, chatbots, or content-processing models, decide the minimal data sent into prompts, outputs, and integration logs; strip secrets and out-of-scope records. A vendor's security features do not justify over-sharing data.

### 6.4. Metadata Can Still Disclose Information

Filenames, IP addresses, locations, timestamps, URLs, user agents, customer IDs, and behavioral patterns can reveal a lot when combined. Even a `hashed_email` can link users across datasets. Data classification must therefore consider **linkability and inference**, not just explicit name or phone fields.

## 7. Retaining Data Only as Long as Needed and Reducing Residual Copies

Even data genuinely required at collection must not live forever. At design time, define the lifecycle from intake through deletion or aggregation:

```mermaid
stateDiagram-v2
    [*] --> COLLECTED: Receive permitted fields
    COLLECTED --> ACTIVE: Serve approved purpose
    ACTIVE --> MINIMIZED: Strip granular data no longer needed
    ACTIVE --> RETENTION_HOLD: Defined retention obligation exists
    RETENTION_HOLD --> MINIMIZED: Hold condition expires
    MINIMIZED --> DELETION_SCHEDULED: Usage period ends
    DELETION_SCHEDULED --> DELETED: Purge across in-scope stores
    DELETED --> [*]
```

For each data group, specify:

- **Retention duration:** Which event starts the clock (ticket closed, transaction finalized, account closed)? What valid retention holds exist?
- **Storage locations:** Primary DB, caches, logs, brokers, snapshots, backups, analytics, and vendors.
- **Deletion mechanism:** Direct delete, TTL expiry, batch purge, de-linking/anonymization, or policy workflow.
- **Reconciliation:** How to detect data lingering in secondary stores or queues?
- **Restore handling:** When restoring an old backup, how are deletions/revocations replayed so purged data does not silently reappear?

Not every copy can be deleted instantly—especially backups with independent lifecycles and records under legal holds. Document technical and policy constraints, restrict access during the waiting period, and verify expiry. Never equate "deleted from UI" with deleted across the entire system.

**Collect less, keep only as long as needed, and restrict access** are three complementary measures. Encryption remains vital, yet encryption neither removes copies nor eliminates impact if keys and decryption rights leak.

## 8. Risks of Mechanical Data Reduction

Minimization is a purpose- and risk-driven decision; dropping the wrong field introduces new bugs:

| Thoughtless Decision | Adverse Impact | How to Evaluate |
|---|---|---|
| Deleting all auth logs to "avoid collecting IPs" | Hard to detect anomalous logins and investigate incidents | Identify needed events, granularity, access limits, and minimal appropriate retention |
| Keeping only client-sent `verified=true` flag | Authorization condition can be spoofed | Outcomes need trusted provenance, scope, expiry, and verifiability |
| Not saving payment reconciliation IDs | Cannot tell if a transaction completed or double-charged | Keep minimal reference codes and state needed for business integrity |
| Collecting aggregates with tiny group sizes | Individuals can be inferred | Assess group size, linkability, inference risk, and publication rules |
| Deleting data the moment a user closes a form | Loses accepted business proof or breaks in-flight workflows | Identify when purpose truly concludes and set reasonable retention |
| Saving every raw file "for possible later analysis" | Expands exposed data surface | Store only with a concrete purpose; extract/keep minimal attributes |

For example, fraud detection may need security signals retained for a reasonable period. The question is not "delete all signals" but **which signals genuinely aid detection, how long to keep them, who accesses them, and whether less intrusive options exist**.

Where regulatory or internal retention policies apply, incorporate them into design requirements. This lesson does not prescribe a universal retention duration across all industries and jurisdictions.

## 9. Measuring Attack Surface Reduction

Minimization value must be judged by **data sensitivity and boundary crossings**, not byte count alone. A few bytes of sensitive ID numbers can be far riskier than a large public file.

Useful indicators:

| Metric | Meaning | Interpretation Warning |
|---|---|---|
| Fields collected per feature | Tracks intake reduction | Not all fields carry equal risk |
| Sensitive data categories handled | Reduces protection, audit, and access burden | Classify metadata and derived data accurately |
| Stores / third parties receiving data | Measures data sprawl | A single store can still hold overly broad access |
| Copies of raw payloads | Spots residue in logs, queues, backups, exports | Misses untracked copies outside observability |
| Average transfer and storage volume | Evaluates engineering cost | Fewer bytes does not automatically equal higher security |
| Purpose-bound retention duration | Shrinks data exposure window | Must track exceptions and verify deletion/revocation |
| Read/write permissions tied to data | Links minimization to least privilege | Measure effective privileges and real access paths |
| Rejection rate for extra fields | Detects client/API contract drift | Check valid business causes to avoid breaking old clients arbitrarily |

### Illustrative Quantitative Example

Suppose each initial support request sends **120 KiB** covering profile, order history, and logs. The new design sends **2 KiB** of needed fields. At **10,000 requests/day**, counting just that API payload:

- Input data before: roughly **1,171.9 MiB/day**.
- Input data after: roughly **19.5 MiB/day**.
- Byte reduction on this path: roughly **98.3%**.

These numbers are **assumptions to illustrate the math**, not a benchmark or proportional security-risk reduction. Measure in reality—checking which fields were dropped, what still reaches secondary systems, and whether remaining data still fulfills valid business needs.

Sometimes a change cuts very few bytes yet completely stops sending **ID document numbers** into analytics; that can improve security far more than compressing hundreds of KiB of non-sensitive text.

## 10. Architecture Review: Choosing Options Before Deployment

Conduct reviews in six steps:

1. **Define functionality:** What business result must be achieved? Who are the actors and who holds authority?
2. **Inventory data/paths:** List collected fields, sources, recipients, purposes, sensitivity, retention, and generated copies.
3. **Eliminate unneeded data:** Drop extra fields, substitute less granular values, or collect only when actually required.
4. **Design boundaries:** Allowlists, authn, authz, forwarding rules to workers/partners, and fail-secure error states.
5. **Weigh trade-offs:** Business usability, customer support, security investigation, performance, dependencies, and recoverability.
6. **Define evidence:** Test valid behavior, reject extra payloads, inspect logs, queues, backups, TTLs, and access permissions.

### Sample ADR for Collection Reduction

| Item | Illustrative Content |
|---|---|
| **Context** | Ticket creation API sends full profiles and order history to support SaaS |
| **Assets** | Contact details, purchase history, issue descriptions, access credentials |
| **Risks** | Data sprawl in logs, queues, partners, and wider breach impact if credentials leak |
| **Option A** | Keep sending full profile so support filters it on their side |
| **Option B** | Collect only order ID, issue type, bounded description; server pulls needed fields per authz; emit minimal event |
| **Decision** | Choose B for standard support flow |
| **Scope** | Exceptional support cases require separate, controlled supplemental collection conditions |
| **Trade-offs** | Support service may need authorized follow-up queries; must manage API contract evolution |
| **Invariants** | Out-of-schema data is neither stored nor forwarded; order-scoped access control remains enforced |
| **Evidence** | Test extra payloads, cross-account permissions, error logs, partner events, and deletion expiry |
| **Residual risk** | Free-text descriptions may still contain sensitive info; limit content and handle safely |

This lesson outputs **decisions and architectural requirements**, not a claim that trimming fields alone guarantees security. During implementation, verify API contracts, data queries, SDK configs, log pipelines, and storage against the decision.

## 11. Common Mistakes

| Claim | Why It Falls Short | Question to Ask |
|---|---|---|
| "It's encrypted, so collect everything." | Data can still be misused, leaked via decryption rights, or live in other copies | Which fields actually need to exist? |
| "Deleting from the main table means it's gone." | Logs, caches, brokers, snapshots, and partners may retain copies | Have we mapped the lifecycle and reconciled deletions? |
| "Not shown in the UI means the backend doesn't collect it." | APIs/SDKs can still send hidden fields or middleware can log payloads | Have intake contracts and outbound events been verified? |
| "Hashing emails makes them completely anonymous." | Hashes and metadata can still be probed, linked, and re-identified | Can we skip collecting it or use a less linkable signal? |
| "Store raw data to make debugging easy." | Logs and debug tools become uncontrolled sensitive stores | Can we log error codes, correlation IDs, and allowlisted fields instead? |
| "Data is already in the system, so any service can use it." | Violates purpose boundaries and expands access privileges | Who has authority, for what purpose, and over which dataset? |
| "Data minimization means deleting all security logs." | Can blind detection and reconciliation | What minimal security events are required, kept how long, and readable by whom? |

A balanced approach is **collecting just enough for features and security controls to operate**, while bounding where data spreads and how long it lasts. Everything kept must have an owner, purpose, and clear rationale.

## 12. Case Study Exercise: Reducing Data for APIs and Telemetry

An e-commerce app plans a "Report Delivery Issue" feature. The team proposes sending from the mobile app to the API:

```json
{
  "user_profile": "full_profile_object",
  "all_orders": "entire_order_history",
  "gps_history": "last_30_days",
  "session_token": "raw_session_token",
  "order_id": "H-123",
  "issue_type": "delivery_delay",
  "note": "Order arrived late"
}
```

The API forwards the raw payload to a ticket-management SaaS and logs the entire body on `500` errors. Ops says it needs all data for "future analysis."

**Tasks:**

1. Classify each field by the delivery-issue report's purpose. Which to drop immediately, which require permission checks, or which can be resolved by reference?
2. Rewrite the API contract with minimal data. If contacting the buyer is required, under what conditions should info be asked/fetched?
3. Point out at least four boundaries where data could be copied or sent unintentionally.
4. Design `500` error logging to support diagnosis without storing session tokens, GPS history, or raw bodies.
5. If the support SaaS stops responding, what state should the system hold? Should it send the entire payload via "fallback" email?
6. Propose five verification proofs demonstrating the new design completes business tasks while reducing the attack surface.

**Solution Guidance:**

- Fields **worth keeping** are `order_id`, `issue_type`, and a bounded `note`; the server authenticates the user and checks permission on order `H-123`.
- `user_profile`, `all_orders`, `gps_history`, and raw tokens in the body have **no default justification** in this flow. If business logic needs specific delivery info, retrieve the exact record and fields via an authorized source.
- Never log raw requests or pass full objects to support SaaS; events can contain ticket ID, issue type, processing status, and fields required by the approved contract.
- When SaaS fails, tickets can sit in `PENDING_DELIVERY` inside a secure store with bounded worker retries. Never divert sensitive data to unapproved email/tools as a fallback.
- Verification: API rejects unsupported fields; User A cannot open tickets on Order B; error logs lack tokens/addresses/GPS; queues and SaaS payloads carry only approved fields; data is purged/retention-capped per policy after purpose ends.

## 13. Checklist for Designing Reduced Data Collection

- [ ] Documented business purpose, assets, users, and trust boundaries of the collection flow?
- [ ] Every field has a necessity rationale and approving owner?
- [ ] Unneeded fields removed from forms, API contracts, SDKs, and storage flows?
- [ ] Optional data collected only when the relevant business step truly requires it?
- [ ] API uses clear schema/allowlist, enforces size limits, and neither stores nor forwards extra fields?
- [ ] Derived, aggregated, reference IDs, or source-side processing considered instead of raw data?
- [ ] Client- or partner-sent fields treated as untrusted; results used for authorization verified at trusted sources?
- [ ] Logs, traces, crash reports, queues, DLQs, analytics, and SDKs do not auto-collect out-of-purpose sensitive payloads?
- [ ] Data sent to partners restricted per contract, identity, privileges, and minimal scope?
- [ ] Mapped retention periods and deletion paths across DB, cache, snapshots, backups, logs, queues, and vendors?
- [ ] Plan exists when log/filter/partner components fail without reverting to raw logging or broadcasting data?
- [ ] Auditing, security evidence, and data needed for business correctness remain preserved?
- [ ] Measured reduction in **sensitive data types, intake points, copy counts, and retention windows**, alongside bytes?
- [ ] Tested valid business flows, malformed/off-schema requests, cross-object access, dependency faults, and fallback paths?
- [ ] Trade-offs and residual risks recorded in architectural decisions for pre-deployment verification?

**Key Takeaway:** Attack surface reduction starts with a concrete design question: **"Does the system genuinely need to collect this data to fulfill its defined purpose?"** Eliminating redundant data at intake, bounding fields across each boundary, minimizing copies, enforcing retention, and preserving necessary security evidence shrink the blast radius when systems fail or get breached. This applies secure design alongside least privilege, secure defaults, defense in depth, and fail-secure handling right from the architecture blueprint.
