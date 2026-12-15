# Sharing via APIs and Webhooks

> **Chapter:** Data Sharing and Disclosure  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the personal data lifecycle, from purpose specification and data minimization to transparent notice and data subject rights; applying Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments.  
> **Audience:** Backend/API Engineers, Integration Engineers, Security/AppSec, SREs, Data Engineers, Product, Privacy/Legal, Vendor Management, and QA.  
> **Outcome:** Ability to design, review, test, and operate personal data sharing flows via APIs/webhooks with the **right recipient, right fields, right purpose, right conditions, failure safety, and verifiable processing evidence**.

> **Scope:** This lesson focuses on technical and governance design. APIs and webhooks are data-transmission mechanisms, not lawful bases. Specific rights and obligations must be determined under applicable law, actual roles, contracts, policies, and authorized decisions. Retention periods, payloads, and identifiers in examples are synthetic, not universal legal requirements.

## 1. Real-World Problem: Successful Delivery Does Not Mean Valid Sharing

An online learning platform integrates an email service and an analytics tool. When a learner completes a course, the system calls the email service API to send a certificate and emits a webhook event to the analytics tool.

Developers observe both requests returning HTTP 200. Infrastructure uses HTTPS, database records are encrypted, and tokens are issued to service accounts. However, the webhook payload contains full name, email, learning history, birth date, and support notes—many fields unnecessary for counting completions.

Meanwhile, a learner updated their choice for analytics; a queued job still exports data using the stale state. The analytics vendor also forwards logs to another subprocessor.

**Technical connectivity success does not prove data disclosure is within scope.** Check **sharing justification, access permissions, field necessity, actual recipients, active conditions, downstream activities, and data lifecycle**.

### Guiding Questions

1. Which API/webhook carries data, from which system to which system?
2. Who is the recipient in actual processing: internal, processor, independent controller, or another role?
3. Who are the data subjects, including people not directly using the app?
4. Which fields are mandatory, and which can be replaced by reference IDs or aggregates?
5. Have purpose, processing conditions, and relevant choices been evaluated?
6. Which identity makes the request, and where are permissions enforced?
7. What are the consequences if a webhook fails, arrives twice, or arrives out of order?
8. When requests for access, rectification, restriction, consent withdrawal, or erasure arrive, how are recipients informed?
9. How long does data remain in queues, logs, DLQs, vendors, subprocessors, and backups?
10. How do we prove the task completed, not merely that the recipient accepted the request?

### Learning Objectives

After this lesson, you will distinguish APIs and webhooks, design data-sharing contracts, enforce authentication/authorization/purpose controls, verify webhooks securely, handle duplicates/replays/retries, limit data in logs/queues, coordinate DSARs and retention, build incident runbooks, evaluate vendors, and test both allow and deny paths.

## 2. APIs vs. Webhooks: Similar in Data, Different in Interaction Model

An **API** lets one system send requests to another to retrieve data, trigger an operation, or sync state. A **webhook** is typically an HTTP callback: an event publisher automatically pushes notifications to a recipient-registered endpoint when a condition occurs.

| Aspect | Actively Called API | Event-Driven Webhook Push |
| --- | --- | --- |
| Who initiates? | Client/consumer calls when needed | Publisher sends when an event occurs |
| Timing | On demand or polling schedule | Near event time, potentially delayed |
| Data direction | Request, response, or both | Event payload and metadata |
| Control points | API gateway, service authz, response filtering | Publisher allowlist, signature, receiver validation |
| Retries | Depends on client and contract | Usually performed automatically by delivery workers |
| Duplicates | Possible if client retries | Common since delivery is typically at-least-once |
| Ordering | Follows call logic, not globally guaranteed | Never assume arrival in exact order |
| Privacy risk | Response returns excess fields or crosses tenants | Events push automatically without user-initiated action |
| Evidence | Authz decisions, execution, and response scope | Events, delivery attempts, ACKs, execution, verification |

### APIs Are Not Always Read-Only

An API can export data to partners, write records, create accounts, delete profiles, or queue bulk jobs. Evaluate by **operation**, not merely URL.

### Webhooks Are Not Always Harmless Notifications

Webhooks can carry full profiles, file download links, tokens, or third-party data. They can also trigger shipping, payments, role updates, or deletions. A receiver trusting unauthenticated webhooks risks corrupting data or leaking information.

### Four Data Directions to Separate

| Direction | Example | Risk |
| --- | --- | --- |
| **Outbound API** | System sends needed profile to a partner | Exporting excess fields or wrong recipient |
| **Inbound API** | Partner calls API to fetch status | Cross-tenant reads, overly broad token scopes |
| **Outbound webhook** | System pushes learner-completion events | Emitting unconditioned events, SSRF via callback URL |
| **Inbound webhook** | Vendor sends processing status for a request | Spoofed events, replays, erroneous state updates |

A real integration may use all four directions. Do not review only outbound webhooks while overlooking an inbound API where the vendor pulls details, or vice versa.

## 3. Where Does Personal Data Appear in APIs and Webhooks?

Identifying information can appear outside the JSON body labeled `data`.

| Location | Example | Issue to Inspect |
| --- | --- | --- |
| Request body | Full name, email, phone, progress | Is every field needed, and who receives it? |
| Response body | Profile, transaction status, permissions | Are excess fields returned beyond purpose? |
| Path | `/users/{id}`, `/orders/{id}` | IDs can link back to subjects |
| Query string | email, phone, searchTerm, token | Easily leaks into proxies, browser history, logs |
| HTTP headers | Cookie, Authorization, user reference | Never write secrets into observability |
| Webhook event metadata | event ID, tenant, subject, timestamp | Can constitute linkable personal data |
| Errors/traces | Raw payloads, stack traces, object dumps | Creates copies in monitoring systems |
| Retry queues/DLQs | Failed event messages | Data retained outside primary store |
| Attached files/links | Report/certificate download URLs | URLs can act as bearer capabilities |
| Recipient systems | Caches, search indexes, warehouses, backups | Hard to enforce rights and retention |

**Never label an event "PII-free" simply because the email column was omitted.** Tenant IDs, stable user references, IPs, timestamp sequences, free text, and URLs can enable linkage or re-identification.

### Minimizing Event Payloads

Instead of sending every learner attribute to announce lesson completion, send only **event ID, synthetic course ref, subject reference only if genuinely needed, and approved status attributes**. If the receiver needs details, use a callback carrying a reference requiring a pull API call under current authorization. Yet **reference + pull API does not guarantee privacy automatically**: the detail endpoint must still enforce scope, expiry, and permissions.

## 4. How Data Sharing and Disclosure Differ from Internal Access

**Sharing/disclosure** means letting another party access or receive personal data in a specific activity. That party may be a service in the same organization, a processor, a business partner, an independent controller, or a competent authority depending on context. Never determine accountability solely from internal network names or corporate branding.

### Three Separate Decision Layers

1. **Purpose and condition decision:** Why process the data, and does the activity meet legal and policy conditions?
2. **Sharing scope decision:** Which fields, which subjects, which recipient, for how long, and under what change conditions?
3. **Technical decision:** Who calls the API, with which credentials, what payload, where enforced, how protected, and how verified?

Product/Data Owners and Privacy/Legal coordinate business/legal determinations within their authority; Security/Engineering enforce controls. **Encryption, valid tokens, and HTTP success responses cannot substitute for the first two layers.**

### Recipient Roles Must Be Assessed per Activity

An email SaaS may process on instructions for sending alerts, while another partner holds an independent purpose for received data. Controller, processor, subprocessor, or equivalent classifications must reflect law, contracts, and facts. One partner can hold different roles across different activities.

**Example:** A carrier receives recipient phone numbers to deliver parcels. Do not assume all carrier activities are directed by the sender or that every phone number must vanish immediately upon HTTP 200; evaluate each party's true role, obligations, and retention.

## 5. Seven-Question Model for a Sharing Flow

| Question | Record Required | Example: Course Completion Alert |
| --- | --- | --- |
| **Who sends?** | Service/workload, owner, tenant | Learning API |
| **Who receives?** | Legal entity, endpoint, subprocessors, role | Notification provider A |
| **About whom?** | Data subjects and representation rights | Enrolled learners |
| **Which data?** | Data categories and field allowlist | Contact + template/course reference |
| **For what purpose?** | Purpose ID, necessity, approved conditions | Course-related notification |
| **When?** | Triggers, timing, event version, TTL | After valid completion state |
| **How does it end?** | Retention, subject rights, deletion/return, audit | Provider confirms outcome per scope |

Document this per **activity/operation**. "Vendor A approved" does not permit sending health data, granular history, or ad events when that is an unassessed activity.

### Field Scope Is Not a Checkbox

A list of name, phone, email, and `full_history` requires justifying each field. For sending study reminders, if only email and template ID are needed, omit the rest even if the API SDK supports them.

### Subject Scope

An order can involve a buyer and a recipient; a ticket can mention customers, support staff, and named third parties. Before sharing via API/webhook, check **whose data appears**, including individuals who never logged in or hold no account.

## 6. Data Flows and Trust Boundaries for APIs/Webhooks

~~~mermaid
flowchart LR
    U["Learner"] --> APP["App / Learning API"]
    APP --> DB[("Progress DB")]
    APP --> P["Policy + Recipient Gate"]
    P --> Q["Outbox / Queue"]
    Q --> WH["Webhook Publisher"]
    WH --> V["Vendor Endpoint"]
    V --> S["Subprocessor / Storage"]
    V --> CB["Vendor Webhook Response"]
    CB --> R["Inbound Receiver"]
    R --> J["Validated Processing Job"]
    J --> APP
    DB --> A["Audit metadata"]
    WH --> A
    R --> A
~~~

### Critical Boundaries

- **App → API:** does the user caller have permissions for that subject/record?
- **Service → policy gate:** is the service account permitted for that dataset/purpose/recipient?
- **Database → outbox:** is the event minimized before entering the queue?
- **Publisher → Internet/vendor:** how are destination, credentials, TLS, signatures, and payloads controlled?
- **Vendor → subprocessor:** who else gains access, where is it stored, and under what conditions?
- **Vendor → inbound webhook:** how do we distinguish authentic events from spoofed/replayed events?
- **Consumer → database:** which updates are authorized, idempotent, and tenant-scoped?
- **Audits/backups:** is data duplicated or retained longer than required?

### Two Maps to Link

A **data flow map** shows where data travels and which recipients receive it. **Data lineage** shows how data is derived, copied, joined, or transformed. When erasure requests or condition changes arrive, both maps are needed—not just initial API URLs.

## 7. Vetting Workflow Before Opening a Sharing Flow

1. **Business justification:** concrete purpose and no-share/lower-data alternatives.
2. **Data inventory:** field list, subjects, sensitivity classification, sources, and downstream.
3. **Role/legal assessment:** recipients, processing conditions, transparency, subject rights, and transfers under law.
4. **Threat modeling:** cross-tenant bugs, token leaks, spoofed webhooks, replays, SSRF, duplicates, wrong recipients, log leaks.
5. **Contract & vendor review:** DPA/appropriate agreements, subprocessors, retention/deletion, incidents, contacts, changes.
6. **Enforcement design:** authn/authz, purpose/field/recipient gates, signing and verification, queues, retries, TTLs.
7. **Testing:** negative tests at source and destination; verify data is withheld when conditions lack.
8. **Approval & rollout:** scoped approval per activity with monitoring and kill switches.
9. **Lifecycle & changes:** re-evaluate when rights, retention, derived data, event schemas, endpoints, vendors, or laws change.

### Hard-Stop Signals

| Signal | Why Flow Cannot Open Yet |
| --- | --- |
| Unidentified recipients/subprocessors | Missing data-disclosure map |
| Vague purpose lacking owner | Cannot justify necessary fields |
| Field contract mismatches live payload | Data may leave out of scope |
| API permits cross-tenant queries | Direct data exposure risk |
| Vendor trains AI on data beyond proposed activity | Triggers new activity/purpose requiring review |
| No plan for rights, retention, or offboarding | Data may persist out of scope long-term |
| Webhook endpoint lacks origin authentication | Attackers can forge events |
| Cannot stop export when policy fails to verify | Fail-open on sensitive activities |

Never paper over these gaps by ticking "encrypted" or testing with real user data first and seeking approval later.

## 8. Data Contracts: Purpose-Minimal Payloads

A **data-sharing contract** should state: producer, consumer, activity/purpose, data categories, subjects, fields and types, status semantics, recipients, environments, conditions, retention, event schema/version, error handling, rights fulfillment, and contacts.

### Example: Course Completion Event

| Field | Illustrative Decision | Rationale |
| --- | --- | --- |
| `event_id` | Needed | Deduplication and delivery checks |
| `event_type` | Needed | Consumer identifies event kind |
| `occurred_at` | Needed if business logic depends on time | Ordering and behavior checks |
| `tenant_ref` | Needed in multi-tenant setups; must verify | Prevent writing to wrong customer |
| `learner_ref` | Only if receiver needs to match one subject | Reference may still be personal data |
| `course_ref` | Needed if aggregating by course | Avoid exposing sensitive categories unnecessarily |
| `status` | Needed, per approved enum | Do not send full learning history |
| `learner_name` | Unneeded for aggregate counters | Reduce direct identity |
| `email` | Unneeded for metrics | Avoid sharing contact info |
| `birth_date` | Unneeded | Excessive risk |
| `support_ticket_text` | Unneeded | May hold multi-subject data |
| `ip_address` | Unneeded for completion counts | Can identify or locate indirectly |

### Safer Event JSON Sample

~~~json
{
  "event_id": "evt-demo-2001",
  "event_type": "course.completed",
  "schema_version": "1.0",
  "occurred_at": "2026-11-30T03:00:00Z",
  "tenant_ref": "tenant-demo-A",
  "course_ref": "course-demo-14",
  "status": "completed",
  "purpose_ref": "P-COURSE-METRICS"
}
~~~

This payload is **illustrative only**. If aggregates suffice, reduce even further. References and timestamps can still link to individuals depending on matching capability; never declare the event anonymous.

### Never Stuff Full Profiles into Events

Webhooks should avoid unbounded `arbitrary_attributes` metadata maps letting teams push extra PII at will. Enforce schema validation, field allowlists, reviewed changes, and tests after every SDK/contract upgrade.

## 9. Data Sharing Must Not Rely on Environment Labels

| Environment | Data Rule |
| --- | --- |
| Production | Share only per approved activities and scope |
| Staging/QA | Default to synthetic/test data, sandbox endpoints, separate credentials |
| Local development | Never pull production dumps, secrets, or live request payloads to laptops |
| CI/CD | Never grant production tokens to jobs from feature branches |
| Vendor sandbox | Still receives and stores data; never feed real PII by default |
| DR/restore | Never replay old queues/webhooks to trigger unintended live side effects |

A staging webhook hitting a production vendor may carry fake data yet trigger real alerts/transactions. Conversely, if staging holds production copies, side effects can impact real users directly. Isolate **identities, accounts, endpoints, networks, recipients, test sinks, and data**.

## 10. Threat Modeling: What Can Go Wrong When Sharing?

| Threat | Example | Required Control |
| --- | --- | --- |
| **Over-sharing** | API returns full profile | Projections, field allowlists, minimal data |
| **Broken object authorization** | Swapping another user's record ID | Server-side subject/resource binding |
| **Cross-tenant leak** | Reading Tenant B data with Token A | Multi-layer tenant isolation |
| **Forged webhook** | Attacker sends fake `payment.confirmed` | Publisher/signature verification and business state checks |
| **Replay** | Valid signed event replayed to re-trigger action | Protocol timestamps/nonces + idempotency |
| **Duplicate delivery** | Retries trigger two notices or two deletions | Durable deduplication per event/operation |
| **Out-of-order** | `WITHDRAWN` arrives before stale `GRANTED` | Monotonic version/state transitions |
| **Outbound SSRF** | Callback URL targets internal metadata service | URL policies, DNS/IP checks at connect time |
| **Token leak** | Key exposed in query string/logs | Secret managers, log redaction, rotation |
| **Destination drift** | Vendor adds endpoint/region | Allowlists and change reviews |
| **Log/DLQ exposure** | Real payloads sit long-term in error queues | TTLs, encryption, IAM, redaction, replay controls |
| **Insecure redirect** | HTTPS endpoint redirects elsewhere | Control redirects, final targets, and IPs |
| **Payload injection** | JSON fields carry dangerous inputs/code | Schema validation, parameterized DBs, output encoding |
| **Policy outage** | Consent service fails and job defaults to sending | Block unconditioned activities, safe fallback |
| **Downstream retention** | Vendor retains events in logs/models | Contracts, monitoring, rights, deletion, offboarding |

### Risks Requiring No Attacker

A developer adding email to a webhook "for easier debugging," a vendor enabling default model training on payloads, or a queue replaying stale messages after withdrawal—all cause out-of-scope processing without anyone breaking encryption. Privacy threat models must include **abuse of valid permissions, purpose creep, and lifecycle bugs**.

## 11. API Authentication: Verifying Callers and Workloads

### 11.1. Client Identity Differs from User Authority

An app calling an API via a service account authenticates as a trusted service, yet user requests passing through it still require **actor and resource authorization**. If the backend trusts only service identity, callers can exploit the service as a *confused deputy* to read unauthorized data.

### 11.2. Common Mechanisms

| Mechanism | Use Case | Key Attention Points |
| --- | --- | --- |
| OAuth 2.0 access token | Delegated API access or service-to-service | Scopes, issuer, audience, expiry, grant type, actor boundaries |
| Client credentials | Workload calls API under its own authority | Does not impersonate end users or grant all-tenant rights |
| mTLS | Authenticating endpoints or workloads | Valid certs do not replace data-level authorization |
| HMAC/request signature | Verifying payload integrity and origin per contract | Canonicalization, signed parts, time/replay, key rotation |
| API key | Legacy or vendor integrations | Per-client secret, limited scope, rate limits, lifecycle |
| Workload federation | Service login without static long-lived secrets | Verify issuer/subject/audience and environment |

### 11.3. Valid Tokens Can Still Be Over-Scoped

An access token carrying `READ_ALL_CUSTOMERS` from a vendor may be cryptographically valid yet exceed single-tenant needs. Separate permissions across **allowed endpoints**, **allowed records/fields**, and **approved purposes/recipients**.

### 11.4. Never Put Tokens in URLs

Query strings and URLs get captured in proxies, browser history, CDNs, trackers, and logs. Pass credentials via protocol-defined protected mechanisms; never embed tokens in error messages or text learners might copy.

### 11.5. Token Verification Is More Than Parsing JSON

Decoding a JWT payload is not verification. Verify signatures/signing keys, allowed algorithms, issuer, audience, timestamps, subject, and appropriate permissions per token contract. Never trust algorithm headers or client-forged claims.

## 12. API Authorization: Scoping by Operation, Subject, Tenant, and Field

**Authentication** answers who is calling; **authorization** answers whether the operation on that specific resource is permitted.

### 12.1. Illustrative Permission Matrix

| Caller | Operation | Resource | Scope | Outcome |
| --- | --- | --- | --- | --- |
| Student A | Read own progress | Progress A | Tenant A, Student A | ALLOW if conditions met |
| Student A | Read B's progress | Progress B | Same tenant, no relationship | DENY |
| Partner notification service | Send notification | Contact + template | Approved recipient/tenant/purpose | Conditional ALLOW |
| Partner notification service | List all learners | Raw users database | Entire tenant | DENY |
| DSAR worker | Export approved case | Case-scoped dataset | Verified subject + case | Scoped ALLOW |
| Analytics loader | Upload ticket text | External analytics | Outside field contract | DENY |

### 12.2. APIs Checking Login Only Are Dangerous

Suppose a certificate export endpoint accepts `studentId` and `tenantId` in query params. The server must check **actor–tenant–student–operation** against authoritative sources. Never treat client parameters as proof of access, and avoid granting API DB accounts unmonitored bypass paths.

### 12.3. Field-Level Response Filtering

For a partner needing only order status, responses must omit street addresses, medical notes, phone numbers, others' info, or tokens. Enforce server-side projections/schema allowlists rather than hiding fields on the client UI.

### 12.4. Retrieval Permission Differs from Sharing Permission

A service allowed to READ internal data is not automatically allowed to EXPORT to a vendor. Authorization must distinguish read, aggregate, export, store, and delete, enforcing checks right where side effects happen.

### 12.5. Decision Formula

\[
\text{ALLOW} =
\text{TrustedCaller}
\land \text{ResourceScope}
\land \text{SubjectTenantAuthorization}
\land \text{ApprovedPurposeConditions}
\land \text{ApprovedRecipientAndFields}
\]

This is a conceptual engineering model. Depending on the activity, concrete conditions must reflect law and policy; never collapse all checks into one consent boolean.

## 13. Sharing via Outbound APIs: Pre-Send Checks

Consider a backend calling a vendor API to send alerts.

### 13.1. Required Steps

1. **Verified actor/workload:** never make outbound calls with shared unowned credentials.
2. **Approved operation:** send only alert types belonging to the matching activity.
3. **Valid recipient:** vendor, tenant, endpoint, and processing region per register.
4. **Field allowlist:** include only data sufficient for template and contact.
5. **Active conditions:** check purpose, scope, choices if applicable, and restriction states.
6. **Transport and credentials:** HTTPS, certificate validation, managed tokens/secrets.
7. **Request metadata:** correlation ID and idempotency key if supported by API.
8. **Response handling:** distinguish accepted, executed, partial, and failed.
9. **Minimal auditing:** avoid logging full request/response PII.
10. **Retention and rights:** contracts/DSAR workflows govern post-receipt data at the vendor.

### 13.2. Outbound APIs Are Not One Single Flow

An app may call:

- Certificate delivery API (operation `TRANSACTIONAL_NOTIFY`).
- Ad audience API (operation `MARKETING_AUDIENCE`).
- Completion metric API (operation `ANALYTICS_AGGREGATE`).
- AI ticket summary API (operation `AI_SUMMARIZE`).

These activities **do not share purposes, conditions, or data**, even when sharing an HTTP client library or vendor. Separate policies per activity.

### 13.3. Is Returning Errors Safe?

When a vendor returns 400/429/500, do not dump raw payloads into error loggers or infinite retry queues. Classify errors, retry only when safe, encrypt/protect retry metadata, and record verifiable statuses.

## 14. Outbound Webhooks: Responsible Publisher Design

Publishers manage subscriber URLs, pick events, build payloads, sign, and dispatch. Because publishers reach both the Internet and internal data, they carry risks of **data exfiltration and SSRF**.

### 14.1. Controlled Subscription Registration

Bind each subscription to:

| Field | Purpose |
| --- | --- |
| `subscription_id` | Unique identifier for the recipient |
| `owner/tenant` | Who may create and edit subscriptions |
| `approved_event_types` | Prevent subscribing to arbitrary events |
| `recipient endpoint` | Controlled HTTPS destination |
| `recipient role/contract` | Recipient and processing conditions |
| `purpose_scope` | Which activity the event serves |
| `field/schema version` | Prevent arbitrary attribute leaks |
| `signing_key_ref` | Dedicated lifecycle-managed secret |
| `retry/TTL policy` | When to retry, halt, and alert |
| `lifecycle status` | Active/suspended/revoked/offboarding |

### 14.2. Never Send Before Reconciling Policy

An event may be created while conditions hold, yet delivery gets delayed. **Publishers must evaluate active policy at dispatch time**, especially for consent-based flows, changed choices, or restrictions. If conditions fail, never switch to another endpoint or backfill later merely to hit KPIs.

### 14.3. Minimize Fields Before the Queue

Do not serialize entire User objects into outboxes/queues expecting to strip fields before final HTTP POST. Queues and DLQs are storage points with viewers; build minimal event contracts right at the producer.

### 14.4. Event References Can Be Safer Than Full Profiles

Publishers send only event IDs and resource references; receivers call a protected API to fetch needed parts. This caps auto-pushed data and lets pull APIs verify live permissions. Still rate-limit pull APIs, block enumeration, and enforce TTLs and recipient binding on references.

## 15. SSRF: Protecting Systems When Accepting Callback URLs

**Server-Side Request Forgery (SSRF)** occurs when someone tricks an HTTP publisher into sending requests to unintended destinations—loopback, internal networks, cloud metadata services, or admin endpoints.

### 15.1. Verify at Two Points in Time

**At URL registration:** verify subscription ownership, HTTPS scheme, valid hostnames, domain/destination policies, DNS/IP risks, and allowlists.

**At actual connect time:** re-resolve and verify final IPs/destinations because DNS can flip (DNS rebinding), return multiple records, or follow different routes. Never validate URLs solely once upon user entry.

### 15.2. Bypass Paths to Block

- `localhost`, IPv4/IPv6 loopback, and private/link-local/metadata IP ranges.
- Internal hostnames and DNS records pointing to private addresses.
- Shorthand IPs, alternate encodings, or tricky IDN/URL parsing quirks.
- 30x redirects toward unapproved targets.
- DNS rebinding flipping IPs between check and connect.
- Egress proxies or service meshes overriding destinations.
- URLs embedding userinfo/credentials or endpoints carrying secrets in queries.

### 15.3. Multi-Layer Controls

1. Allow HTTPS within supported bounds; enforce valid certificate checks.
2. Use recipient allowlists/destination policies wherever feasible.
3. Block non-public IP ranges and sensitive architectural targets.
4. Validate resolved IPs **right at connection time** and enforce network egress rules.
5. Disable unnecessary redirects, or revalidate every redirect target.
6. Restrict ports, HTTP methods, and payload sizes.
7. Never send production credentials to subscriber-controlled URLs.
8. Monitor destination drift, DNS errors, and anomalous requests.

### 15.4. Privacy Takeaway

SSRF is not purely an infrastructure bug. A publisher can be abused as a proxy to exfiltrate internal personal data or credential-bearing metadata to unauthorized destinations. URL controls are part of **controlling data recipients**.

## 16. Inbound Webhooks: Never Trust Callbacks Just Because They Hit the Right URL

A webhook endpoint is often Internet-facing. Anyone discovering the URL can send HTTP POSTs unless strong origin authentication is enforced.

### 16.1. Receiver Checklist

| Step | Required Action |
| --- | --- |
| 1 | Restrict HTTP methods, content types, request sizes, and rates |
| 2 | Preserve **raw request body** for protocol signature verification |
| 3 | Identify exact subscription/vendor and signing secret or public key |
| 4 | Verify signature/MAC, allowed algorithms, and signed components |
| 5 | Check freshness/replay per sender protocol |
| 6 | Parse and validate schema after verification |
| 7 | Bind event to authorized tenant, resource, and activity |
| 8 | Handle duplicates and out-of-order arrivals safely |
| 9 | Persist durably before returning an accepted status |
| 10 | Execute scoped business logic asynchronously; record minimal audit |

### 16.2. Vendors Sign Differently

Some providers sign raw bodies; others sign `timestamp + body` or canonicalized HTTP components. **Never force one generic HMAC formula** across all webhooks. Prefer maintained official verification SDKs, verify documentation, and test against live signed sandbox requests.

### 16.3. IP Allowlists Are Insufficient Alone

Sender IPs can be shared, rotated, or proxied. IP filtering can serve as defense-in-depth where suitable, yet cannot replace origin authentication and event integrity checks.

### 16.4. Secret Endpoints Are Insufficient

A URL holding a token or unguessable path can leak via logs/configs. When webhooks affect personal data, authenticate exact origin, permissions, and content via trusted schemes.

## 17. HMAC and Webhook Signatures: Verification Principles

**HMAC** lets two parties sharing a secret verify integrity and known origin within a designed auth scheme. It **does not encrypt payloads** and does not prove processing is lawful.

### 17.1. What Must Be Verified

- Exact **raw body** before parsing and re-serializing.
- Event ID or delivery ID per protocol.
- Timestamp and signed context fields if supported by the scheme.
- Allowed algorithms; block downgrades to weak or unsigned algorithms.
- Exact signing secret bound to **publisher/subscription/tenant**.
- Constant-time signature comparison.
- Key rotation with bounded overlap windows and immediate revocation on compromise.

### 17.2. Illustrative Synthetic Custom Scheme

Suppose two parties explicitly agree on a demo scheme:

~~~text
signed_bytes = utf8(timestamp + "." + event_id + ".") || raw_body
signature = lowercase_hex(HMAC_SHA256(signing_secret, signed_bytes))

Synthetic headers:
X-Demo-Event-Id: evt-demo-2001
X-Demo-Timestamp: 1796010000
X-Demo-Signature: <hex_digest>
~~~

This scheme only illustrates **what bytes must be signed**; it is not compatible with other vendors by default nor a universal standard. Timestamp/event ID must be authenticated components—never read them from unsigned headers assuming replay protection.

### 17.3. Controlled TypeScript HMAC Verification Sample

~~~typescript
import { createHmac, timingSafeEqual } from "node:crypto";

type VerifyInput = {
  rawBody: Buffer;
  eventId: string;
  timestamp: string;
  signatureHex: string;
  secret: Buffer; // Loaded from secret manager per verified subscription
};

function verifyDemoSignature(input: VerifyInput): boolean {
  if (!/^[a-zA-Z0-9_-]{1,128}$/.test(input.eventId)) return false;
  if (!/^[0-9]{1,20}$/.test(input.timestamp)) return false;
  if (!/^[a-f0-9]{64}$/i.test(input.signatureHex)) return false;
  if (input.rawBody.length > 1024 * 1024) return false;

  const prefix = Buffer.from(
    input.timestamp + "." + input.eventId + ".", "utf8"
  );
  const signedBytes = Buffer.concat([prefix, input.rawBody]);
  const expected = createHmac("sha256", input.secret)
    .update(signedBytes)
    .digest();
  const received = Buffer.from(input.signatureHex, "hex");
  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}

// After verifyDemoSignature succeeds:
// - Check timestamp against configured tolerance and trusted clock.
// - Verify event ID has not run via durable idempotency store.
// - Parse/validate schema, tenant, activity, resource, and conditions.
// - Persist event durably before ACKing; execute side effects safely.
~~~

### Critical Limitations of This Example

- The demo function **omits** timestamp freshness, deduplication, tenant authorization, schema validation, rate limiting, key rotation, auditing, and transactions. Copying it verbatim and calling it production-secure would be wrong.
- There is no universal timestamp scheme across vendors. Verify signatures strictly against actual specifications/SDKs.
- Never log secrets, raw bodies, signature headers, or tokens when debugging.
- Ensure raw bytes are preserved before body parsers alter whitespace, encoding, or JSON key order.
- When multiple secrets overlap during rotation, verify against authorized active keys and expiry policies—never accept revoked keys.

### 17.4. Signing Complex HTTP Components

If methods, paths, headers, or proxied HTTP parts must be signed, ad-hoc canonicalization is error-prone. Consider **RFC 9421 — HTTP Message Signatures** or provider-supported standards instead of inventing string concatenation without exact contracts.

## 18. Replays and Duplicates: The Same Event Can Arrive Repeatedly

Never assume exactly-once HTTP delivery. A subscriber timing out after saving a record prompts publisher retries, and webhooks can arrive late behind newer events.

### 18.1. Distinguish Replay Attacks from Legitimate Retries

| Scenario | Behavior |
| --- | --- |
| Attacker replays a captured signed request | Signature may still verify; block replay per scheme |
| Publisher retries after timeout | Legitimate request needing ACK without re-executing |
| Publisher emits duplicate due to bug | Must not double side effects |
| Event arrives late behind newer state | Must not roll back business/permission state |
| Operator replays from DLQ | Must re-verify event and conditions at replay time |

### 18.2. Two Layers of Defense

**Freshness/replay protection:** where protocols sign timestamps/event IDs, validate timestamps and cache verified event IDs over the needed window. Never trust unsigned timestamp headers.

**Durable idempotency:** persist received/executed event/operation records in durable storage and check before side effects. Needed even with freshness windows because legitimate retries can exceed those windows.

### 18.3. Idempotency Keys Are Not Just Strings

Scope keys by **publisher/tenant/event type/operation** so two senders reusing an ID do not collide. Use unique constraints/transactions to prevent races when two workers process the same event concurrently. Never check "ID unseen" in memory and execute externally without atomic deduplication.

### 18.4. Never Turn Wrong States into Right States

If a receiver already processed an event, retries must return appropriate ACKs and **avoid repeating** emails, permission grants, invoices, or deletions. Yet if an event sits only in RAM before durable persistence, never return success and risk losing the event on restart.

## 19. Retries, Backoff, DLQs, and Processing States

### 19.1. Classifying Responses Properly

| Case | Illustrative Handling |
| --- | --- |
| 2xx after durable receiver persistence | Record accepted; side effects may run asynchronously |
| 401/403 from receiver | Check keys, permissions, subscription; do not retry indefinitely |
| 400/422 from schema mismatch | Mark invalid, fix contract; do not endlessly resend malformed payloads |
| 408/429 or timeout/rate limit | Retry with backoff/jitter per agreement and duplicate protection |
| Transient 5xx | Bounded retries, monitoring; move to DLQ beyond threshold |
| 3xx redirect | Never auto-forward data to unvetted targets |
| Unknown outcome after network drop | Assume neither success nor failure; rely on idempotency and reconciliation |

HTTP status shows **communication outcome at one point**. A `202 Accepted` usually means async queueing—not that business execution finished or downstream data was deleted.

### 19.2. Delivery State Flow

~~~mermaid
flowchart TD
    E["EVENT_CREATED"] --> P["POLICY_CHECK"]
    P -->|"Conditions unmet"| B["BLOCKED / REVIEW"]
    P -->|"Pass"| Q["QUEUED"]
    Q --> S["SENDING"]
    S -->|"Valid ACK"| A["ACKNOWLEDGED"]
    S -->|"Transient error"| R["RETRY_SCHEDULED"]
    R --> P
    S -->|"Unrecoverable error"| D["DLQ / ESCALATED"]
    A --> X["DOWNSTREAM_EXECUTED"]
    X --> V["VERIFIED where needed"]
    D --> C["Manual reconciliation"]
    C --> P
~~~

### 19.3. Queues Are Not Privacy-Exempt Zones

Queued events can hold personal data even before reaching vendors. DLQs retain failed events longer and may be read by multiple support staff. Enforce minimal data, encryption, IAM, retention, safe logs, approved redrives, and deletion once unneeded.

### 19.4. Backoff Must Not Retain Data Forever

Retry caps, max message age, and expiry actions must reflect business, contracts, and law—never treat one fixed number as a universal legal mandate. Once conditions expire or purposes are revoked, halt new dispatches instead of draining backlogs blindly.

### 19.5. Reconciliation

For critical actions like data deletion or unsubscription, reconcile delivery status against **actual vendor state**. If the vendor only returned ACK, keep cases pending/partial until needed execution is verified.

## 20. Event Ordering, Versioning, and Mid-Flight Permission Changes

### 20.1. Out-of-Order Hazard

09:00: Event A records **GRANTED** for a hypothetical personalization choice.

10:00: Event B records **WITHDRAWN**, newer version.

10:05: Receiver gets B first, then A via retry.

If the receiver overwrites based solely on arrival time, the stale event **re-enables a withdrawn activity**.

### 20.2. Countermeasures

- Define an authoritative source of truth and state version.
- Scope monotonic versions/sequences clearly by subject/purpose.
- Older events must never overwrite newer states; enforce state-machine transitions.
- Consumers re-check conditions before activity side effects.
- Never trust unauthenticated caller timestamps; validity conditions need real semantics.
- Retries and DLQ replays must evaluate live current state.
- Design for dropped events, duplicates, and partial processing.

### 20.3. When Events Signal State Changes Rather Than Final Data

A webhook may simply say "state changed." Receivers should query an authorized API for current state where suitable, rather than treating delayed payloads as permanent truth. Still restrict pull APIs with permissions and limits to avoid over-exposure.

### 20.4. Do Not Assume Global Ordering

In distributed systems, events across shards or vendors lack total order. Design per **object and operation**: version per subject/purpose, idempotency per event, transactions/optimistic concurrency, and reconciliation where needed.

## 21. Purpose, Consent, and Choice: Knowing When Not to Send

An activity may require consent or rely on other bases/conditions under applicable law. **Do not assume every API needs consent, yet never use an API key's existence to justify sharing.**

### 21.1. Design by Activity

| Activity | Example | What to Decide Before Sharing |
| --- | --- | --- |
| Transactional alerts | Enrolled course updates | Purpose and activity-serving conditions |
| Marketing | Ad audience sync | Appropriate conditions and choices, recipient scope |
| Statistics | Counting completions | Can aggregates suffice or are learner IDs needed? |
| Personalization | Sending features to recommender | Processing conditions and subject constraints |
| Behavioral analytics | SDK pushing usage events | Which fields/recipients/vendors are approved? |
| Rights fulfillment | Sending deletion order to processor | Request verification, scope, exceptions, accountability |

### 21.2. Bind State to Purpose, Not Just User

Someone can accept service notices while declining marketing, or activities may rely on non-consent bases. Track **exact purpose, scope, recipient/version, and active conditions**, never one global `allowed=true` flag.

### 21.3. Unknown States Must Fail Safe

| Illustrative State | Consent-Based Activity |
| --- | --- |
| GRANTED valid, in scope | Proceed if all other conditions pass |
| DENIED | Do not emit data for that activity |
| WITHDRAWN | Do not initiate new processing on withdrawn choice |
| UNKNOWN/PENDING | Do not treat as consented |
| STALE/OUT_OF_SCOPE | Block or route to review |
| State-check service down | Never fail-open for consent-dependent activities |

Other evaluated activities need not halt due to marketing consent state. For instance, an educational feature with its own basis should not break completely because personalization choice checks errored.

### 21.4. Consumers and Vendors Must Receive Changes Properly

For consent-based flows, check frontend SDKs, producers, queues, workers, already-exported data, and downstream/vendors. Withdrawal may require **halting new processing** while assessing existing data under applicable rights and rules; never assume historical data always deletes instantaneously or stays forever.

## 22. Data Subject Rights via APIs and Webhooks

Rights of access, rectification, erasure, restriction, objection, or others depending on law may require **identifying recipients that received data** and coordinating execution within valid scope.

### 22.1. DSAR APIs Must Not Be Export-All

User A's access request requires verifying identity/representative authority, scoping data, and respecting others' rights. Responses can contain Person B, support staff, or employee details; returning raw unprojected objects is dangerous.

### 22.2. Flows Typically Needing Integration

| Function | Possible Operation | Risk |
| --- | --- | --- |
| Access/data portability | Secure export or download | Leaked links, cross-tenant, third-party data |
| Rectification | Update + sync to authorized recipients | Stale copies overwrite new values |
| Restriction of processing | Update policy and halt producers/consumers | Stale queues keep sending |
| Choice withdrawal | Choice change + stop relevant processing | Vendor keeps running activity |
| Erasure | Scoped deletion instruction | Wrongful deletion, missed subprocessors, ACK mistaken for done |
| Objection/adjustment | Purpose-specific suppression | Reusing data from elsewhere |

### 22.3. Coordinating Rights with Processors

~~~mermaid
sequenceDiagram
    participant U as Data Subject
    participant O as Privacy Operations
    participant L as Privacy/Legal
    participant D as Data/Engineering
    participant V as Vendor API
    participant S as Subprocessor
    U->>O: Rights request
    O->>L: Verify scope and conditions
    L-->>D: Approved operation and dataset
    D->>V: Authenticated instruction with scoped IDs
    V->>S: Forward per relationship/contract
    S-->>V: Outcome / exception
    V-->>D: ACK, EXECUTED, or other status
    D-->>O: Verified results and open items
    O-->>U: Accurate status response
~~~

Not every recipient is a processor bound to direct instructions. With independent controllers or competent authorities, assess separate relationships and obligations rather than sending blanket delete commands without authority.

### 22.4. Never Turn DSARs into New Data Leaks

Never send ID document photos, raw emails, or full dossiers in webhooks merely to verify a requester. Use case references, vetted identity/scope, and secure channels. Protect download paths with strict permissions, short lifetimes, and recipient binding.

## 23. Deletion, Retention, and Post-Sharing Data Lifecycle

Once a webhook hits a vendor, purging internal queues does not erase recipient copies. Know **who received data, where copies form, and how long processing lasts**.

### 23.1. Data Lifecycle by Storage Location

| Storage Point | What to Verify |
| --- | --- |
| Source database | Retention and source erasure/restriction decisions |
| Outbox | How long events sit pending, whether personal fields appear |
| Delivery queue | TTLs, encryption, read permissions, replay policies |
| DLQ | Retention cap, access reviews, redrive controls |
| HTTP request logs | Do headers/queries/bodies hold PII or tokens? |
| Primary vendor | Datasets/fields, purposes, copies, rights, retention |
| Subprocessors | Relationships, storage/access regions, matching duties |
| Caches/search/warehouses | Can derived data still link to individuals? |
| Backups/snapshots | Can restores resurrect validly deleted data? |
| Client/mobile/browser | SDKs, local queues, offline retries, stale states |

### 23.2. Retention Is Not an Arbitrary Number

Retention at each point must derive from purpose, valid duties, data categories, contracts, and applicable law. This lesson sets no universal "30-day" or "90-day" standard. An event captured for debugging is not automatically retained forever for hypothetical future investigations.

### 23.3. Deleting Source Records and Preventing Resurrection

If a DLQ holds an event for a validly erased profile, blind redrives recreate recipient records. Enforce policy re-checks, deletion ledgers/restore guards, version checks, and statutory exceptions.

### 23.4. When Vendors Return Success Statuses

**SENT** proves dispatch; **ACKNOWLEDGED** confirms receipt; **EXECUTED** indicates reported completion; **VERIFIED** means reconciled against scope/criteria. Standardize status semantics in contracts instead of guessing from HTTP 200/202.

### 23.5. Controlling Excess Sources

Far better than chasing copies everywhere is **omitting unneeded PII from queues, logs, and webhooks upfront**. Producer minimization shrinks the footprint needing rights and retention tracking.

## 24. Sharing with Vendors, Subprocessors, and Data Transfers

### 24.1. What Security Reviews vs. What Privacy/Legal Decides

Security/Engineering verifies authentication, API security, crypto, logging, egress, field allowlists, key rotation, and incident response. Privacy/Legal alongside Business/Data Owners assess roles, purposes, lawful bases/conditions, transparency, rights, retention, and transfer procedures under applicable law.

### 24.2. What Belongs in the Register

| Category | Information |
| --- | --- |
| Identity | Legal entity/vendor, service, and owner |
| Activity | API/webhook name, purpose, operation, data categories |
| Role | Processing relationship per activity |
| Subjects | Subject groups, including non-account holders |
| Destination | Endpoint, tenant, storage/access regions, subprocessors |
| Authorization | Scopes, credentials, fields, and policies |
| Contract | DPA/appropriate agreements, changes, incidents, audits |
| Rights | DSAR coordination, erasure/remediation, reconciliation |
| Retention | Source, queues, vendor, backups, purposes/exceptions |
| Monitoring | Review cadence, scope drift, delivery failures, incidents |

### 24.3. Cross-Border Transfers Can Happen Unexpectedly

A vendor may store data in one region while support engineers access from another, subprocessors operate elsewhere, or failover shifts regions. Map **origin, storage, access points, onward recipients, and API/SDK/log paths**, then assess legal duties with authorized specialists. Neither TLS nor cloud region selection alone settles transfer validity.

### 24.4. When Vendors Release New Versions

New SDKs can auto-add events, device attributes, or endpoints; new APIs may turn on AI training. **Change reviews must compare actual behavior against data-sharing contracts**, not merely check semver numbers and security badges.

## 25. Logging, Observability, and Privacy-Preserving Audits

Organizations need logs to spot abuse, delivery errors, and aid investigations. Yet logging full payloads creates a **new PII store with wide access and long retention**.

### 25.1. Appropriate Audit Data

| Suggested Field | Value |
| --- | --- |
| `event_ref/delivery_ref` | Reconcile send/receive |
| `source_workload` | Who emitted the event |
| `activity/purpose_ref` | Which purpose was evaluated |
| `tenant_ref` | Customer boundary |
| `schema_version` | Contract at processing time |
| `recipient_ref` | Approved destination |
| `policy_decision/version` | Allow, block, or pending review |
| `attempt_count` | Delivery attempts |
| `HTTP status class` | Transport success or failure class |
| `processing_state` | ACK, EXECUTED, VERIFIED, PARTIAL |
| `occurred_at/correlation` | Timestamp and tracing |
| `error_code` | Non-exposing error code |

### 25.2. What Not to Log by Default

- Raw HTTP request/response bodies containing PII.
- `Authorization`/`Cookie` headers, signing secrets, signatures, or tokens.
- URLs holding sensitive queries or active pre-signed download links.
- ID documents, medical records, images, and financial details.
- Full stack traces serializing user objects.
- Identity-mapping values or pseudonym keys unless strictly needed.

### 25.3. Metadata Can Still Link Individuals

`Event ID`, stable `subject_ref`, and timestamps can combine to identify or infer behavior. Audits still require permissions, retention, security, purpose limits, and rights handling—never claim "no PII" just because names are absent.

### 25.4. Observe Right at the Side-Effect Point

To prove "no data sent after `WITHDRAWN`," inspect actual requests from publishers, queues/workers, and vendors where possible; checking only frontend network or backend decision logs misses alternate paths.

## 26. Encryption, Credential Protection, and Event Signing

### 26.1. TLS Protects Channels, Not Purposes

HTTPS/TLS with certificate validation is mandatory for modern Internet integrations. Yet sending **out-of-scope data** to the right vendor over an encrypted channel remains a privacy violation.

### 26.2. Per-Subscription/Per-Recipient Secrets

Sharing one HMAC secret across hundreds of customers makes revocation and containment painful. Prefer per-recipient/subscription keys/secrets where architecture permits, restrict readers, store in secret managers, and audit usage.

### 26.3. Planned Rotation

When rotating signing keys:

1. Issue new key over secure channel bound to subscription.
2. Define overlap window and key versions if contract supports.
3. Receiver accepts old/new keys **only during valid overlap**.
4. Publisher switches to new key and verifies deliveries.
5. Revoke old key; purge remnants from logs, configs, and backups.
6. Upon compromise, revoke immediately instead of waiting out overlap.

### 26.4. Signatures Are Not Encryption

HMAC detects tampering and authenticates origins sharing a secret, yet payloads remain plaintext to anyone reading unencrypted transit or post-decryption storage. Valid receivers can still misuse data. Security and usage policies must pair together.

### 26.5. Lost Keys Do Not Erase Disclosed Data

If a signing key leaks, assess exposure duration, potential forged events accepted, data alterations, recipients, and executed actions. Rotating keys does not undo wrongful deletions or externally transmitted info.

## 27. Load Limits, Rate Limiting, and Availability

Webhook endpoints face traffic spikes. Overloads can drop rights-fulfillment events, notifications, or prompt hasty debug leaks.

### 27.1. Controls to Consider

| Control | Goal |
| --- | --- |
| Max payload size | Block oversized events or excess data |
| Method/content-type allowlist | Reduce unexpected inputs |
| Per-recipient rate limits | Prevent one subscriber exhausting resources |
| Backpressure/queues | Decouple intake from business execution |
| Timeouts | Avoid hung requests |
| Bounded retries | Stop retrying indefinitely when conditions/endpoints fail |
| Dead-letter/alerts | Avoid silently losing events |
| Circuit breakers | Curb cascading failures with recovery policies |
| Per-operation quotas | Prevent unneeded bulk data exports |

### 27.2. Never Return Success Before Durable Persistence

If an endpoint returns 200/202 and crashes before saving the event, the publisher stops retrying and the task vanishes. Design **ACK after durable acceptance** per provider protocol, then process asynchronously with tracking.

### 27.3. Never Hold Backlogs Past Condition Expiry

During vendor outages, queues holding subject-referenced events may linger longer than planned. Upon recovery, workers must evaluate **current conditions, event age, and erased/restricted records**—never blindly flush stale events just to reach "100% delivery."

### 27.4. Rights-Related Webhooks Need Fallbacks

If a rights-fulfillment webhook pipeline stalls, track the case inside primary systems with owners, escalations, and statutory deadlines. Never let `delivery failed` cause subject requests to drop or close improperly.

## 28. Change Management: Schemas, Event Types, and Endpoints Are Privacy Changes

Integrations change when:

- Adding fields to API responses or webhook payloads.
- Renaming events or turning aggregate events into per-person events.
- Adding endpoints, infrastructure regions, CDNs, AI services, or subprocessors.
- Changing OAuth scopes, token privileges, or IAM roles.
- Enabling auto-retries, replays, or longer DLQ retention.
- Adding marketing/training purposes to data previously limited to learning.
- Changing tenant/subject mappings or consent sources.
- Adding attachments, download URLs, or free-text payloads.
- Switching staging/prod environments or vendor accounts.
- Changing retention/deletion policies or DSAR support.

### Re-Assessment Workflow

1. Diff current contract against proposed changes.
2. Check whether purposes, data, subjects, or recipients changed.
3. Assess conditions/roles/legality with Privacy/Legal as needed.
4. Update data maps, vendor registers, and policies.
5. Run threat models with Security.
6. Update schema validation, signatures, authz, idempotency, and tests.
7. Deploy within approved scope with monitoring/rollback.
8. Record approvals, owners, unverified gaps, and live outcomes.

**Never treat adding a JSON field as a "backend-only" change** if that field can identify, infer, or disclose personal info to another party.

## 29. Incident Response When APIs/Webhooks Mis-Share Data

### 29.1. Trigger Scenarios

A webhook pushes learner payloads to the wrong endpoint; an API suffers IDOR; a signing secret leaks; a vendor swaps subprocessors unreviewed; an old withdrawal event replays; or logs capture sensitive download URLs.

### 29.2. Nine-Step Process

1. **Detect and triage:** identify flow type, resources, tenants, recipients, and potentially affected data.
2. **Containment:** pause risky subscriptions/exports, revoke keys, or block endpoints per authorized decision.
3. **Preserve minimal evidence:** delivery IDs, timelines, policy versions, events, accesses, and blind spots.
4. **Determine scope:** subject groups, data types, grounded counts, copies, and onward recipients.
5. **Contact vendor via authorized channels:** demand isolation, usage halt, investigation, evidence, and cooperation.
6. **Engage Privacy/Legal:** assess reporting/notification duties, rights, and remedies under applicable law.
7. **Technical remediation:** fix field contracts, authz, signatures, IAM, queues/replays, and endpoint allowlists.
8. **Reconcile outcomes:** was data actually received/used; do copies or open actions remain?
9. **Prevent recurrence:** regression tests, drift alerts, owner reviews, and change governance.

### 29.3. Distinguish Levels of Evidence

| Conclusion | Required Evidence |
| --- | --- |
| "Blocked new requests" | Config/policy/traffic evidence |
| "No evidence vendor read it" | State logging coverage and blind spots |
| "Payload reached vendor" | Delivery/ACK evidence |
| "Data deleted at recipient" | Verified outcome per dataset/scope |
| "Zero remaining risk" | Avoid absolute claims while blind spots remain |

Never claim "no leak" just because an API returned 500, as requests may reach vendors before timeouts. Avoid pasting exposed payloads into investigation chats; use references and restricted channels.

## 30. Governance Roles and RACI

**R = Responsible; A = Accountable; C = Consulted; I = Informed.** Tailor to organizational structure and real authority, separating distinct accountable decisions.

| Task | Product/Data Owner | Privacy/Legal | Security | Engineering/Data | Vendor Management | QA/SRE |
| --- | --- | --- | --- | --- | --- | --- |
| Business need/sharing purpose | A/R | C | C | C | C | I |
| Verify legal conditions and rights | C | A/R | C | C | C | I |
| Select minimal fields and recipients | A on requirements | C | C | R | C | C |
| Verify roles, DPA, transfers | C | A/R | C | C | R coordinate | I |
| Design threat model & controls | C | C | A/R | R implement | C | C |
| Implement API authz/purpose/field gates | C | C | C/Reviewer | A/R | I | R test |
| Implement webhook signing/verification & retries | I | C | C/Reviewer | A/R | C vendor contract | R ops/test |
| Manage secrets, egress, monitoring | I | C | A security standards | R code | C | R infra |
| Verify DSAR/vendor operation scope | C | A/R rights decision | C | R execute | R contact vendor | R track |
| Technical incident triage | I | C | A/R | R support | R vendor coord | R ops |
| Incident notification duties | C | A/R | C provide evidence | C | C | I |
| Offboarding & data return/deletion | A on relationship | A on separate legal duties | C | R integration | R coordinate | R infra |

**Note:** Some rows span multiple accountability dimensions (e.g., offboarding involves both commercial decisions and legal duties). Formal RACIs split concrete decisions so each has one clear A; never use Security reviews to replace legal determinations or vice versa.

### Resolving Conflicts

Product wants to send full learning history because a partner demands it, Security flags excessive payloads, and Privacy has not assessed secondary use. Proper workflow: pause unconditioned sharing, Product justifies need, Data proposes low-data options, Privacy/Legal verifies conditions, Security/Engineering designs tests, and authorized owners decide residual risk. **Never rewrite payloads into clever encodings to bypass policies.**

## 31. Case Study A — EdTech Sending Course-Completion Webhooks

### 31.1. Context

An EdTech platform wants to count course completions in Analytics Tool A. Whenever a learner finishes a lesson, the backend emits an event. SDK A asks for name, email, birth date, course history, device, and location; Product needs only completion rates by course category.

### 31.2. Decisions to Separate

| Issue | Question | Direction |
| --- | --- | --- |
| Purpose | Need per-course rates or individual behavioral profiles? | Separate statistics from personalization |
| Data | Are email, DOB, and IP truly needed? | Minimize/aggregate where sufficient |
| Actor | Which service emits the event? | Operation-scoped workload identity |
| Recipient | Does Analytics A use subprocessors? | Data flows, contracts, reviews |
| Policy | What are processing conditions and choices? | Privacy/Legal assesses; Engineering enforces |
| Webhook retry | Could workers emit stale events post-withdrawal? | Re-checks, expiry, versioning |
| Retention | How long do events sit in DLQs and vendor? | Rules and owners per location |

### 31.3. Illustrative Design

1. Product specifies output: completion counts per course category/period, omitting individual history.
2. Data proposes internal aggregation where feasible, reducing or dropping subject identifiers.
3. Privacy/Legal reviews processing scope and sharing conditions; vendor assessed per activity.
4. Engineering builds a payload schema allowlist and subscribes solely to **course.completed**.
5. Security configures API/workload scopes, HTTPS, signatures, SSRF controls, secrets, and monitoring.
6. Publisher keeps raw profiles out of queues; retries enforce expiry and re-checks where needed.
7. QA tests missing conditions, changed choices, new fields, wrong recipients, duplicates, and out-of-order arrivals.
8. Vendor supports subject rights/retention within applicable scope.

### 31.4. Acceptance Criteria

- No emails, phone numbers, birth dates, or support text in metric payloads.
- No events sent to other vendor accounts or unapproved endpoints.
- If consent-based, `UNKNOWN`/`DENIED`/`WITHDRAWN` emits no out-of-scope data.
- Retries/duplicates do not double-count completions.
- Stale events never overwrite newer state or resurrect restricted records.
- Live payload evidence exists, not merely dashboard config screenshots.

**Lesson:** The choice is not between "no analytics" and "send full profiles." Redesigning data flows meets goals with far less personal data.

## 32. Case Study B — Orders Involving Both Buyer and Recipient

### 32.1. Context

Buyer An places an order shipped to Binh. The system calls Carrier C's API with recipient name, phone, and delivery address. C sends shipping-status webhooks. C uses routing app D; one callback echoes Binh's raw address and phone back even though the commerce system only needs status codes.

### 32.2. Risks

- Two data subjects appear in one order.
- C may have independent processing activities or varying roles per purpose.
- Webhook callbacks contain excess PII, then enter logs/queues.
- Status events could be spoofed or replayed, corrupting delivery records.
- Access/erasure requests from Binh require verification and scoped permissions even without an account.
- D may access addresses for routing under evaluated relationships; never treat all downstream recipients identically.

### 32.3. Improved Design

| Operation | Data/Control |
| --- | --- |
| Create shipment API | Required delivery fields only, order/recipient scope |
| Status webhook | `shipment_ref` + status + minimal event metadata |
| Webhook verification | Valid signing scheme, replay/duplicate protection |
| Update order state | State machine; never regress from delivered to `in_transit` on late events |
| Customer support | Return exact info for An or Binh per verified permissions |
| Data subject request | Review each party's scope and role; downstream reconciliation |
| Retention/offboarding | Clear data map and contracts for C/D, copies, and records |

### 32.4. Testing

Create synthetic An/Binh across two tenants sharing internal shipment refs to test scope confusion; send webhooks with invalid signatures or stale versions; verify no bad updates, no logged addresses, and no cross-user API leaks.

**Lesson:** One business record can span multiple subjects; APIs/webhooks must constrain **subjects, purposes, and fields**, not just receiving systems.

## 33. Case Study C — Duplicate and Spoofed Payment Webhooks

### 33.1. Context

An e-commerce app receives payment-status webhooks from a payment provider. Events retry on receiver timeouts. An attacker sends forged POSTs mimicking `payment.succeeded`, while one legitimate message arrives twice.

### 33.2. Checks Required

1. Receiver preserves raw bodies and verifies the provider's exact signature scheme.
2. Derive trusted tenant/provider from signature and subscription; never trust self-declared fields.
3. Deduplicate event IDs durably; post-processing side effects are idempotent.
4. Reconcile transactions against authoritative payment and order states where needed.
5. Out-of-order events never revert verified states.
6. Debug logs avoid dumping sensitive customer/payment payloads.
7. ACK failures never create double charges or double notices.

### 33.3. Distinguishing States

| State | Meaning |
| --- | --- |
| `VALID_SIGNATURE` | Event came from a source holding the signing secret/key; does not prove valid business state |
| `DURABLY_ACCEPTED` | Receiver persisted the trusted event for processing |
| `BUSINESS_VERIFIED` | Transaction/order validated appropriately |
| `SIDE_EFFECT_EXECUTED` | Business action completed idempotently |
| `RECONCILED` | State reconciled where needed |

**Never return another tenant's buyer info** just because a payment ID appeared in a webhook; bind provider account, merchant, order, and tenant strictly.

### 33.4. Conclusion

Signatures prevent payload forgery within scheme bounds; idempotency and state checks prevent duplication or corruption. Both are essential; a valid signature neither guarantees business authorization nor permits altering arbitrary orders.

## 34. Case Study D — AI SaaS API and Data-Reuse Purposes

### 34.1. Context

Support wants to send customer tickets to an AI SaaS for summarization. Tickets hold names, emails, order IDs, occasional health info, third-party mentions, and attachments. The vendor enables "service improvement/model training" by default.

### 34.2. Data and Recipient Analysis

| Component | Risk | Mitigation |
| --- | --- | --- |
| Raw ticket body | Sensitive and multi-subject content | Minimize/mask fields, test with synthetic data |
| Attachments | Photos, IDs, unrelated files | Omit by default; handle via separate gated options |
| API token | Access to all models/workspaces | Scope per service/tenant, secret manager |
| Input/output logs | PII and generative outputs | Verify retention, log policies, contracts |
| Model training | Vendor secondary purpose | Review roles/conditions, restrict/configure, or do not use |
| Subprocessors | Storage, inference, tech support | Inventory list and actual flows |
| Subject rights | Prompts, responses, embeddings, backups | Coordinate within exact scope and conditions |

### 34.3. Deployment Strategy

1. Prototype with synthetic tickets—never push production dumps to vendors to "test quality."
2. Product defines value needed from summaries without sending unneeded fields.
3. Privacy/Legal reviews purposes, subject groups, conditions, and vendor role.
4. Vendor Management checks processing locations, subprocessors, training/logging, deletion/return.
5. Engineering builds field sanitization, token scopes, API recipient allowlists, and audits.
6. Security tests injection, PII leaks, webhooks/callbacks, logging, key rotation, and incidents.
7. Restrict operations if training/secondary use remains unassessed or fails requirements.

### 34.4. Lesson

Valid HTTPS and API tokens do not entitle vendors to train AI on tickets or keep inputs indefinitely. **Data-sharing contracts must govern behavior after the vendor receives data.**

## 35. Data-Sharing Contract Template for APIs and Webhooks

YAML template for training only. `PENDING` fields mean unapproved—**never interpret as permission to transmit live personal data**.

~~~yaml
integration_id: "INT-EDTECH-EVENTS-DEMO"
owner:
  business: "Learning Product"
  data: "Learning Data Steward"
  privacy: "Privacy Office"
  security: "Platform Security"
  implementation: "Integration Engineering"
service_name: "SECURITY_DATA_PROTECTION_PRIVACY"
activity:
  activity_id: "ACT-COURSE-METRICS"
  purpose_id: "P-COURSE-METRICS"
  description: "Count course completions by cohort"
  legal_review: "PENDING"
  subject_groups:
    - "learners"
  source_datasets:
    - "DS-COURSE-PROGRESS"
recipient:
  vendor_id: "VENDOR-DEMO-ANALYTICS"
  role_by_activity: "PENDING_REVIEW"
  destination_ref: "approved-webhook-destination"
  allowed_regions: "PENDING_REVIEW"
  subprocessor_register_ref: "PENDING_REVIEW"
  dpa_or_contract_ref: "PENDING_REVIEW"
data_contract:
  event_type: "course.completed"
  schema_version: "1.0"
  allowed_fields:
    - "event_id"
    - "event_type"
    - "schema_version"
    - "occurred_at"
    - "tenant_ref"
    - "course_ref"
    - "status"
    - "purpose_ref"
  denied_fields:
    - "name"
    - "email"
    - "birth_date"
    - "support_ticket_text"
    - "raw_ip_address"
  test_payload_ref: "synthetic-course-completed-v1"
security:
  separate_publisher_identity: true
  recipient_and_tenant_binding: true
  enforce_https_and_certificate_validation: true
  signing_scheme_ref: "approved-provider-specific-scheme"
  signing_secret_ref: "secrets-manager/webhook-demo"
  verify_signature_at_receiver: true
  require_schema_validation: true
  block_unapproved_redirect: true
  egress_policy_ref: "approved-webhook-egress"
  no_raw_pii_in_logs: true
  rate_and_payload_limits: true
processing:
  verify_current_scope_before_delivery: true
  consent_check_only_when_applicable: true
  durable_outbox: true
  idempotency_scope: "publisher-tenant-event-operation"
  retry_policy_ref: "PENDING"
  dlq_and_redrive_policy_ref: "PENDING"
  reconciliation_required: true
data_lifecycle:
  source_retention_ref: "PENDING"
  queue_and_dlq_retention_ref: "PENDING"
  vendor_retention_ref: "PENDING"
  data_subject_rights_ref: "PENDING"
  deletion_and_backup_ref: "PENDING"
  offboarding_ref: "PENDING"
governance:
  security_threat_model_ref: "PENDING"
  privacy_impact_review_ref: "PENDING"
  contract_approval_ref: "PENDING"
  negative_test_evidence_ref: "PENDING"
  risk_approver: "designated-authorized-owner"
  deployment_status: "NOT_APPROVED_FOR_LIVE_PERSONAL_DATA"
review_triggers:
  - "new_purpose"
  - "new_field_or_event"
  - "new_vendor_or_subprocessor"
  - "new_destination_or_region"
  - "new_credential_scope"
  - "incident_or_dsar_failure"
~~~

### Using the Template

- One vendor can host multiple integrations/activities with **distinct purposes, data contracts, and roles**.
- Field allowlists are code-enforced controls, not just repository documentation.
- Signing schemes must match the specific publisher/receiver—never assume one generic standard.
- Field, SDK, event, or subprocessor changes must trigger review and testing.
- While any mandatory gate stays `PENDING`, never feed real user payloads into the flow.

## 36. Pseudocode: Controlled Outbound Sharing Gate and Worker

TypeScript snippet illustrating **deciding before queuing events and re-checking before dispatch**. Pseudocode with unimplemented helpers.

~~~typescript
type SharingIntent = {
  tenantRef: string;
  subjectRef: string;
  eventType: string;
  purposeId: string;
  recipientRef: string;
  datasetRef: string;
  fields: string[];
};

type Gate =
  | { kind: "ALLOW"; policyVersion: number }
  | { kind: "BLOCK"; reason: string }
  | { kind: "REVIEW"; reason: string };

async function authorizeSharing(
  caller: VerifiedWorkloadIdentity,
  intent: SharingIntent
): Promise<Gate> {
  if (!await trustedTenantSubjectBinding(caller, intent)) {
    return { kind: "BLOCK", reason: "INVALID_ACTOR_SCOPE" };
  }
  const contract = await loadActiveSharingContract(
    intent.purposeId, intent.recipientRef
  );
  if (!contract) {
    return { kind: "REVIEW", reason: "UNAPPROVED_CONTRACT" };
  }
  if (!contract.permits(intent.eventType, intent.datasetRef,
                        intent.fields)) {
    return { kind: "BLOCK", reason: "EVENT_OR_FIELDS_OUT_OF_SCOPE" };
  }
  const conditions = await checkCurrentProcessingConditions(
    intent, contract
  );
  if (conditions !== "SATISFIED") {
    return { kind: "BLOCK", reason: "CONDITIONS_NOT_MET" };
  }
  return { kind: "ALLOW", policyVersion: contract.version };
}

async function publishApprovedEvent(
  caller: VerifiedWorkloadIdentity,
  intent: SharingIntent
) {
  const decision = await authorizeSharing(caller, intent);
  auditDecisionMetadataOnly(caller, intent, decision);
  if (decision.kind !== "ALLOW") {
    return { status: "NOT_SENT" };
  }

  const minimalPayload = await buildAllowlistedPayload(intent);
  // Persist to durable outbox in the same business transaction where appropriate.
  return persistDurableOutbox(minimalPayload, {
    policyVersion: decision.policyVersion,
    recipientRef: intent.recipientRef,
    purposeId: intent.purposeId,
    tenantRef: intent.tenantRef
  });
}

async function deliverFromOutbox(event: ApprovedOutboxEvent) {
  // Re-check since policy, consent, subject, or recipient may have changed.
  const current = await recheckEventAuthorization(event);
  if (!current.allowed || event.expired) {
    await recordSafeBlockedOutcome(event.id, "STALE_OR_NOT_ALLOWED");
    return;
  }
  // Production requires version binding/atomic claim against races and duplicates.
  await sendSignedWebhookUsingApprovedDestination(event);
  await recordDeliveryAttemptMetadata(event.id);
}
~~~

### Production Readiness Requirements

- Protect caller identity, trusted tenant/subject binding, permissions, and condition policies.
- Handle outbox transactions, races between policy checks and side effects, optimistic concurrency.
- Validate recipient/certificate/IP at connect time; block SSRF and redirects.
- Sign per provider scheme with rotation/revocation; never hardcode secrets.
- Durable idempotency on both sender and receiver; safe backoff, retries, and DLQs.
- Handle errors without leaking event secrets to logs or retrying out-of-condition.
- Per-system/vendor evidence, rights, retention, and offboarding.
- Negative tests at the **actual outbound request point**, not only unit checks.

**Important:** Never emit PII events if current conditions cannot be verified. Yet systems may need degraded modes for independently assessed features; never let marketing preferences block essential services or subject rights.

## 37. Risk-Based API/Webhook Test Matrix

An integration is technically ready only with evidence covering **allow paths, deny paths, and failure cases**. Select tests matching architecture and risk rather than running blindly against live user data.

| Code | Scenario | Expected Outcome |
| --- | --- | --- |
| SH-01 | Valid API caller, right tenant/resource/operation | Returns approved fields only |
| SH-02 | Invalid or expired token | Returns no data |
| SH-03 | Validly signed token with wrong audience | Denied |
| SH-04 | Client tampers with `tenantId` | Cannot read/share other-tenant data |
| SH-05 | User A requests User B's data | Denied per real relationship |
| SH-06 | Request asks for out-of-allowlist field | Excess field not emitted |
| SH-07 | Service with READ calls EXPORT | Denied |
| SH-08 | Self-declared unapproved `purposeId` | Blocked/review |
| SH-09 | Unregistered recipient | No API/webhook emitted |
| SH-10 | New endpoint outside allowlist | Receives no data |
| SH-11 | New SDK adds email/IP to event | Field schema test catches and blocks |
| SH-12 | Event fails conditions at creation | Never enters outbound flow |
| SH-13 | Conditions change while event queued | Re-checked before side effect |
| SH-14 | Consent `UNKNOWN` on consent-based activity | Never treated as `GRANTED` |
| SH-15 | `WITHDRAWN` arrives before stale `GRANTED` | Does not re-open wrong processing |
| SH-16 | Staging token hits production vendor | Blocked or unauthorized |
| SH-17 | Webhook lacks signature | Receiver rejects |
| SH-18 | Signature off by one byte | Receiver rejects |
| SH-19 | Signature uses revoked key | Receiver rejects |
| SH-20 | Raw JSON whitespace altered post-signing | Raw-byte verification fails per scheme |
| SH-21 | Invalid timestamp or outside authenticated freshness window | Rejected per protocol |
| SH-22 | Validly signed event ID replayed | Side effect not re-executed |
| SH-23 | Valid delivery arrives twice | Durable dedup executes exactly once per operation |
| SH-24 | Two workers handle same event concurrently | Does not double unintended side effects |
| SH-25 | Webhook arrives out of order | Never overwrites newer state illegally |
| SH-26 | Unsupported payload schema/version | Never processed blindly |
| SH-27 | Payload exceeds size limit | Safely rejected without logging full payload |
| SH-28 | Sender sends GET instead of POST | Endpoint enforces method contract, no side effects |
| SH-29 | Headers holding token/signature logged | Secret scanning/canary test detects and fixes |
| SH-30 | Callback URL targets loopback/private IP | Publisher blocks at registration/dispatch |
| SH-31 | DNS flips to internal IP | Connect-time IP check stops SSRF |
| SH-32 | HTTPS callback redirects to another endpoint | No data sent to unapproved target |
| SH-33 | Webhook receiver returns 429 | Bounded retry/backoff applied |
| SH-34 | Receiver processes then times out before ACK | Retry does not double impact |
| SH-35 | DLQ redriven after policy/subject change | Never sends data lacking conditions |
| SH-36 | DLQ holds sensitive payloads | Permissions, TTLs, logging, cleanup protected |
| SH-37 | Vendor returns 202 for deletion order | Not auto-marked `VERIFIED` |
| SH-38 | Subprocessor reports partial execution | Case marked `PARTIAL` with owner and escalation |
| SH-39 | DSAR access involves two subjects | Filtered/approved per matching rights |
| SH-40 | Snapshot restore holds stale events | Never resurrects processing post-erasure/restriction |
| SH-41 | Normal signing key rotation | Controlled overlap transition works |
| SH-42 | Signing key compromised | Revoked and rejected per incident plan |
| SH-43 | Network drops between request and ACK | Neither assumed; reconciled via idempotency |
| SH-44 | Vendor account offboarded | Tokens/routes/subscriptions disabled; legacy data handled per plan |
| SH-45 | Event ID collision across two publishers | Namespace/dedup scope does not drop valid events |
| SH-46 | Schema adds free-text or attachments | Triggers privacy/security review and tests |
| SH-47 | Recipient shifts region or subprocessor | Approved via change review before new flow |
| SH-48 | Traffic burst causes overload | Backpressure, limits, and alerts prevent silent drops |

### Depth of Testing

A negative test checking only client HTTP status is insufficient. When proving "not shared," observe **gateway/egress, queues, producers, receivers, or vendors** where verifiable. For example, if the API returns 403 yet a browser SDK already pushed data directly to the vendor, the privacy control still failed.

### Evidence-Backed Test Reporting

| Test Attribute | Content |
| --- | --- |
| `test_id` | Test ID, version, and timestamp |
| `integration_scope` | API/webhook, event, tenant, environment |
| `precondition` | Policies, roles, synthetic data, states |
| `action` | Request/event and simulated failure |
| `expected` | Outcomes in source, queue, network, receiver |
| `observed` | Live outcome and observation coverage |
| `evidence_ref` | Protected metadata logs, traces, test artifacts |
| `issue_owner` | Person fixing gaps |
| `status` | `PASS`, `FAIL`, `PARTIAL`, or `UNVERIFIED` |

Never use real data or live secrets in out-of-scope tests. For SSRF tests, verify against controlled test targets and safe mechanisms—never probe live cloud metadata services or out-of-scope production systems.

## 38. Operations Runbook and Monitoring Metrics

### 38.1. Regular Checks

| Activity | Question to Confirm |
| --- | --- |
| Data flow review | Are there new endpoints/fields/recipients? |
| Authz & scope review | Are service accounts or tokens over-privileged? |
| Webhook signature errors | Spoofing, wrong keys, SDK scheme drift? |
| Queue/DLQ review | Stale events, infinite retries, lingering PII? |
| Delivery success | Is ACK confused with executed? |
| Purpose/choice drift | Is data still sent after state changes? |
| Vendor/subprocessor | Changed roles, targets, or storage regions? |
| DSAR/retention | Are downstream action cases stuck? |
| Secrets | Old credentials, shared keys, expiry, rotation? |
| Incidents | Unfixed gaps/SLA misses or root causes? |

### 38.2. Suggested KPIs/KRIs

| Metric | Interpretation | Caution in Use |
| --- | --- | --- |
| % integrations with data-sharing contracts | Scope governance coverage | Contracts may lag live payloads |
| % events with field/schema allowlists | Outbound data control | Must test live flow data |
| Unregistered recipient count | Blind-spot discovery | Investigate true roles carefully |
| Valid signed delivery rate | Inbound origin protection | Does not prove payload purpose validity |
| Duplicate side-effect rate | Idempotency and retries | Count all observable occurrences |
| DLQ age and overdue event count | Out-of-purpose lingering data | Do not optimize by blindly purging rights events |
| % DSAR vendor outcomes `VERIFIED` | Rights execution capability | Never equate ACK with `VERIFIED` |
| Time to detect egress anomalies | Mis-sharing detection speed | Zero alerts does not equal zero risk |
| % schema changes with review/tests | Drift governance | Rubber-stamp reviews fail |
| Keys missing owners/rotation | Credential hygiene | Assess scope and impact |
| % events halted post-withdrawal in scope | Choice enforcement | Check queues and vendors too |

### 38.3. Runbook: Delayed Delivery

1. Identify event type, purpose, receiver, and priority.
2. Check active policy state and data scope inside backlog.
3. Separate network, auth, schema, vendor outage, quota, or processing errors.
4. Never fail-open or dump raw payloads into email/chat to debug.
5. Retry bounded per contract; move to owned DLQ past threshold.
6. If subject-rights related, notify Privacy Operations to track deadlines and fallbacks.
7. Upon recovery, replay only still-permitted, version-valid events.
8. Reconcile outcomes and log residual risks instead of merely flipping status to `DELIVERED`.

### 38.4. Runbook: Compromised Signing Secret

Pause/restrict at-risk flows, revoke the suspected secret, issue new keys via secure channels, evaluate events across the exposure window, reconcile impact, and notify authorized stakeholders. Never wait for scheduled rotation windows during active compromise.

## 39. Practical Exercises

### Exercise A — Learner Analytics Webhook

A learning platform wants to use `course.completed` webhooks to count completions per lesson group. The planned payload includes name, email, birth date, course history, and device ID.

**Requirements:**

1. Write a data-sharing contract for this activity with a field allowlist.
2. Propose aggregate or reference-based data reduction.
3. Show where purpose, recipient, and authorization gates sit.
4. Design tests for unknown processing states and schema additions.
5. Identify retention and downstream recipients needing review.

**Hint:** A webhook's ability to carry all fields is no reason to send them. Start from actual required business outputs.

### Exercise B — Receiver Rejects Valid-Looking Webhook Signatures

A payment partner posts events. The receiver currently parses JSON, re-serializes it, and computes HMAC, while the vendor signs raw bodies. A developer plans to skip verification to "stop webhook errors."

**Requirements:** Explain why signature mismatches occur; write safe middleware ordering, secret rotation, bad-signature, replay, and duplicate tests. Explain why IP allowlists or obscure URLs cannot replace verification.

**Hint:** Use raw bytes and exact vendor schemes, verify signatures cleanly, then process business logic. Never fix bugs by disabling origin checks.

### Exercise C — User-Registered Callback URLs

An app lets enterprise admins register webhook URLs. One tenant inputs a public hostname that later resolves internally at delivery time, and the publisher follows redirects.

**Requirements:** Draw network boundaries, explain SSRF, propose checks at both registration and connect time, redirect/egress policies, safe negative tests, and destination audits.

**Hint:** Validating URL strings or DNS once is insufficient; verify target IPs at connect time and restrict live routes.

### Exercise D — Choice Withdrawn After Enqueue

09:00: demo user's ad event is queued while conditions hold. 10:00: user status becomes `WITHDRAWN`. 23:00: worker uses stale consent cache and prepares to push to vendor.

**Requirements:** Design policy versioning/re-checks, TTLs, stale-message handling, duplicate prevention, and separating marketing stops from independent learning activities.

**Hint:** A valid service token does not mean the activity remains eligible; avoid replaying out-of-scope backlogs.

### Exercise E — Erasure Across Three Parties

Organization sent profiles to Processor A, A uses Subprocessor B, and the internal warehouse holds derived data. User requests valid partial erasure. A's API returns HTTP 202.

**Requirements:** Build a data–recipient matrix, role splits, verification workflow, `SENT`/`ACK`/`EXECUTED`/`VERIFIED` states, and backup handling. Identify retention exceptions needing Privacy/Legal decisions.

**Hint:** HTTP 202 is insufficient to close cases. Never disclose others' data or wipe required legal records unreviewed.

### Exercise F — API Exporting Wrong Tenant's Profiles

A SaaS lets teachers view learner progress. The endpoint takes `tenantId` from the client, while the service account can read the whole DB. Two tenants reuse the same `studentId`.

**Requirements:** Design trusted actor–tenant binding, row/field policies, six negative tests, auditing, and investigation of prior exports before patching.

**Hint:** Identical IDs do not prove tenant ownership. Test with two tenants and synthetic learners.

### Exercise G — AI Vendor Adds a New Purpose

After an update, a ticket-summarization API begins saving content for training. The vendor announces moving data to a subprocessor in a new region.

**Requirements:** Draft a change request covering purpose, role, data, subjects, storage locations, retention, contracts, rights, PIA/DPIA if needed, and tests. Propose avoiding sending raw tickets until review passes.

**Hint:** Never assume legacy terms and SSL suffice for a new training purpose.

### Exercise H — Retry/Timeout Errors During Alert Delivery

Publisher sends a signed webhook; receiver updates cleanly yet times out before returning ACK. Publisher retries; two workers process the same event concurrently.

**Requirements:** Design a durable inbox, unique keys/transactions, processing states, idempotent side effects, bounded retries, and DLQs; explain when ACKs must be sent.

**Hint:** Checking event IDs in RAM fails; persist durably and handle backend races.

### Grading Rubric

Score each criterion **0 = missing; 1 = idea present without tests/owner; 2 = clear scope, conditions, owner, and evidence**:

| Criterion | Level 2 Achieved When |
| --- | --- |
| Purpose and recipients | Defines activities, roles, scope, recipients/subprocessors |
| Data minimization | Has field/subject/tenant allowlists and lower-data options |
| API/webhook security | Appropriate identity, authz, signatures, SSRF/replay controls |
| Async operations | Retries, idempotency, ordering, queues/DLQs, reconciliation |
| Rights and lifecycle | Consent/conditions, DSAR, retention, deletion, offboarding |
| Testing and accountability | Negative tests at side-effect points, audits, escalations |

Self-study target **10/12 points**; this is not compliance certification or release approval.

## 40. Pre-Launch Checklist for APIs or Webhooks Carrying Personal Data

### Need and Governance

- [ ] Specific activity purpose and output confirmed by Data Owner/Product.
- [ ] Permissions and processing conditions assessed by authorized personnel.
- [ ] Recipients, per-activity roles, subprocessors, and processing/access locations verified.
- [ ] Data-sharing contract lists events/operations, field allowlists, and scope.
- [ ] Unneeded fields, free text, and multi-subject data stripped unless justified.
- [ ] DPA/agreements or equivalent mechanisms ready where needed; rights, incident, retention duties clear.
- [ ] Cross-border flows reviewed where relevant.

### Authentication, Authorization, and Sharing

- [ ] API caller/workload identities verified; no shared admin tokens.
- [ ] Tokens bind issuer, audience, expiry, scope, and environment.
- [ ] Server-side authorization checks tenant, subject, resource, field, and operation.
- [ ] READ permissions never imply EXPORT/SHARE.
- [ ] Purposes and conditions checked right where side effects occur.
- [ ] Endpoints, tenants, and recipients sit on allowlists with egress controls.
- [ ] HTTPS/TLS certificate validation, key/secret lifecycles, and rotation reviewed.

### Outbound Webhooks

- [ ] Subscriptions have owners, event types, purposes, recipients, endpoints, and TTLs.
- [ ] Payloads minimized before entering outboxes/queues.
- [ ] Registered URLs and connect-time IPs enforce SSRF/DNS rebinding defenses.
- [ ] Redirects to unapproved targets blocked.
- [ ] Events signed/authenticated per agreed recipient scheme.
- [ ] Bounded retries, backoff, status handling, and DLQs configured.
- [ ] Processing conditions re-checked before dispatching delayed events where needed.

### Inbound Webhooks

- [ ] Callbacks never trusted by URL alone; verify raw body/signatures or approved equivalents.
- [ ] Freshness/replay checked when protocol provides authenticated factors.
- [ ] Signature checks use exact subscription secrets/keys and constant-time comparison.
- [ ] Method/content type, payload size, and rates restricted; schemas validated before handling.
- [ ] Tenant, resource, activity, and business state verified; never update from unverified claims.
- [ ] Durable dedup/idempotency protects against races and out-of-order arrivals.
- [ ] ACK only after durable acceptance or per contract; never equate ACK with business completion.

### Privacy and Lifecycle

- [ ] Data in logs, DLQs, caches, warehouses, vendors, and backups has owners and retention.
- [ ] Consent/choice changes propagate across producers, queues, workers, and recipients where applicable.
- [ ] Channels support subject rights, per-system states, and exception handling.
- [ ] Deletions/retention cannot be undone by stale events or restores.
- [ ] Vendor offboarding revokes tokens/subscriptions, handles data return/deletion, and verifies outcomes.
- [ ] Field/endpoint/vendor/schema/region/AI purpose changes trigger re-review.

### Evidence and Operational Readiness

- [ ] Tests cover wrong tenant, wrong permissions, excess fields, wrong recipients, and policy outages.
- [ ] Tests cover forged signatures, revoked keys, replays, duplicates, out-of-order events, and timeouts.
- [ ] Safe controlled SSRF/redirect tests run within authorized bounds.
- [ ] Metadata logs, alerts, and incident runbooks active; no casual logging of tokens/raw PII.
- [ ] `SENT`/`ACK`/`EXECUTED`/`VERIFIED` states separated cleanly.
- [ ] Owners and workflows handle `FAIL`/`PARTIAL`/`UNVERIFIED` rather than stamping `PASS`.

### Mandatory Traceability Chain

An independent reviewer must be able to trace:

**Business need → Purpose/conditions → Subjects/dataset/fields → Caller authorization → Recipients/subprocessors → API/webhook contract → Signatures/transport → Delivery/retries → Processing outcome → Retention/DSAR → Evidence/owner**.

If any link is missing, mark **unverified** with a remediation owner; never conclude compliance merely because HTTP requests succeeded.

## 41. Self-Check Questions

1. How do APIs and webhooks differ in initiator and timing?
2. Why does an HTTP 200 response not prove personal data sharing aligns with purpose?
3. When can a reference or event ID still constitute personal data?
4. Why should client-declared `tenantId` and `purposeId` never be trusted?
5. How do authentication, authorization, and processing conditions differ?
6. Is a service with internal read permissions automatically allowed to export data to a vendor?
7. How do field allowlists and schema versions support data minimization?
8. Which groups of individuals might appear inside an order payload?
9. When publishers allow registering callback URLs, how can SSRF arise?
10. Why check IP addresses at connect time, not only when saving the URL?
11. Why does HTTPS not replace webhook signatures?
12. Why does a valid signature not prove lawful processing?
13. Why do raw bodies matter for signature verification with certain providers?
14. How must timestamps/event IDs be authenticated to meaningfully prevent replays?
15. How do replay attacks differ from legitimate retries?
16. Why must idempotency be durable and race-safe?
17. What harm can an out-of-order event cause after withdrawal?
18. Why re-check conditions before workers emit long-queued events?
19. What privacy risks can DLQs introduce?
20. When a vendor returns 202 for a deletion order, what status should the system record?
21. Where can data persist after being sent via webhook?
22. When two subjects appear in one record, what must DSAR exports watch out for?
23. How does a vendor adding a subprocessor impact governance conditions?
24. Why must staging tokens never call production vendors?
25. Is a signed webhook enough to stop SSRF when a publisher sends outbound requests?
26. Why might a minor SDK update require privacy re-assessment?
27. What facts are needed when investigating an API/webhook leak?
28. Who decides processing conditions, who builds authz, and who verifies outcomes?
29. What risks might a 100% delivery-success KPI overlook?
30. When must a sharing flow stop or escalate to Privacy/Legal for review?

**Answer guidance:** APIs and webhooks are technical conduits; they require explicit purposes, subjects, data, scope, recipients, conditions, and ownership. Security needs TLS, identity, field/tenant authz, origin verification, and egress controls. Distributed systems need idempotency, protocol-aligned replay protection, ordering, and re-checks when conditions shift. DSARs, retention, and incidents require tracking downstream/vendors/subprocessors and reconciling outcomes rather than trusting ACKs. Never treat a security badge or HTTP 200 as legal compliance.

## 42. References

1. **OWASP Webhook Security Cheat Sheet** — two-way publisher/subscriber controls, signatures, replays, duplicates, SSRF, secrets, rate limits, and logging: [OWASP Webhook Security](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html).
2. **OWASP API Security Project** — object-level authorization, function-level authorization, data exposure, and API governance risks: [OWASP API Security](https://owasp.org/www-project-api-security/).
3. **OWASP Cheat Sheet Series** — REST, OAuth, authentication, logging, SSRF, and secrets management practices: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
4. **IETF RFC 9421 — HTTP Message Signatures** — signing and verifying HTTP message components for authenticity/integrity: [RFC 9421](https://www.rfc-editor.org/rfc/rfc9421).
5. **IETF RFC 6749, RFC 6750** — OAuth 2.0 Authorization Framework and Bearer Token Usage; verify current profiles, standards, and security guidance upon implementation: [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749), [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).
6. **CloudEvents** — event metadata model reference for event-driven systems; does not resolve privacy or authentication itself: [CloudEvents](https://cloudevents.io/).
7. **NIST Privacy Framework** — privacy risk governance guidance for processing/sharing activities: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
8. **EU GDPR, Regulation (EU) 2016/679** — processing principles, party obligations, data protection by design, subject rights, and transfers where applicable: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
9. **Vietnamese Personal Data Protection Laws** — verify currently effective statutes, implementing decrees, and sector regulations on roles, purposes, conditions, sharing, cross-border processing, and rights: [Government Portal](https://vanban.chinhphu.vn/), [Official Gazette](https://congbao.chinhphu.vn/).

**How to use sources:** Protocols and security guides support design/verification; official laws and guidance determine obligations in context. Across multiple recipients or legal regimes, never copy-paste one DPA template, one HMAC formula, or one retention schedule to self-certify sharing eligibility.

## 43. Summary: Data Sharing Must Be Verifiable

**APIs and webhooks are not shortcuts to freely reuse personal data.** Every flow needs a defined activity and purpose, the right recipient, minimal data, verified caller and processing permissions, channel and event protections, safe error/duplicate/replay handling, and accountability for data post-sharing.

Next, pick **one outbound API and one inbound/outbound webhook** (live or simulated), map full data flows and trust boundaries, draft field/recipient contracts, write **at least eight negative tests**, test a **duplicate/out-of-order event**, simulate a **withdrawal or erasure request**, and reconcile **SENT → ACKNOWLEDGED → EXECUTED → VERIFIED** across relevant systems.

If you can prove data **cannot go to wrong recipients or exceed scope**, forged events trigger no actions, retries never duplicate side effects, permission changes enforce across workers/vendors, and unverified gaps carry owners, you have turned *Privacy by Design* into **a responsible, secure, and accountable API and webhook data-sharing capability**.
