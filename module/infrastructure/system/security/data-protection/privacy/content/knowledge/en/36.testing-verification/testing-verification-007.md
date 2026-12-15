# Testing third-party integrations

> **Chapter:** Testing and Verification  
> **Module context:** Protecting privacy throughout the personal data lifecycle: purpose specification, collection reduction, transparency notices, exercising data subject rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments.

## 1. Why must third-party integrations be tested specifically for privacy?

Applications rarely process all data alone. A website sends events to an analytics platform; a mobile app embeds a crash reporting SDK; a commerce system connects to payment, shipping, or customer support providers. These components introduce **new trust boundaries**: data crosses outside the application and the organization's direct control.

For instance, a product team wants to measure payment failure rates and integrates an observability tool. The business API intends to send only an error code, yet the SDK's default configuration auto-captures full URLs, request bodies, and several headers. As a result, session tokens, shipping addresses, or payment details can reach the monitoring provider even though analytics never needed them.

**Privacy testing for third-party integrations** is the process of verifying that data actually collected, transmitted, used, stored, shared, and deleted via integrations **matches permitted purposes and designed boundaries**. It is not enough to check that the API returns HTTP 200 or the SDK works; you must also verify behaviors that **must not occur**.

### Learning objectives

After this lesson, learners will be able to:

1. Inventory and diagram data flows between internal systems and SDKs, APIs, webhooks, proxies, and vendors.
2. Distinguish functional testing, security testing, and privacy verification for integrations.
3. Identify fields required to send, fields strictly excluded, and associated permission/consent scopes.
4. Design tests for pre-consent collection, refusal, withdrawal, purpose changes, and integration failures.
5. Verify logging, access control, retention, deletion, data subject requests, and onward sharing scenarios.
6. Collect auditable evidence without creating duplicate stores of real personal data.

## 2. Understanding the scope of "third party" accurately

In engineering practice, "third party" often refers to components or entities outside the immediate product team. However, legal concepts such as **data controller**, **data processor**, **joint controller**, and **third party** differ under applicable laws and agreements. Never assume every SDK provider holds the same role or obligations.

| Integration type | Examples | Points to verify |
| --- | --- | --- |
| **In-app SDKs** | Crash reporting, analytics, performance monitoring, advertising | Does the SDK auto-collect on init, access device identifiers, or send data before choice? |
| **Browser scripts/tags** | Pixels, A/B testing tools, support widgets | Do they set cookies, write local storage, fingerprint, call external domains, or read form fields? |
| **Backend-called APIs** | Payments, shipping, identity verification | Do payloads hold strictly minimal fields, right purpose, right recipient, and protections? |
| **Webhooks/callbacks** | Vendors pushing transaction statuses or update events | Who can invoke them, are payloads out of scope, is data logged or duplicated? |
| **Queue-fed consumers** | CRM sync, marketing, data pipelines | Are events retried, kept in dead-letter queues, or sent after user withdrawal? |
| **Storage/processing vendors** | Cloud storage, search indexes, eKYC, AI services | Does data linger in caches, logs, replicas, processing regions, or subprocessors? |
| **Operations support tools** | Ticketing, observability, SIEM, email/SMS | Can staff/vendors view unnecessary private contents? |

### 2.1. Privacy testing is not synonymous with security testing

A connection with TLS, valid tokens, and hardened servers can still **violate purpose limitation** by sending an entire user profile to a vendor that only needs a transaction ID. Conversely, sending minimal fields over an insecure channel also fails protection goals.

Three sets of questions must be verified together:

- **Functionality:** Does the integration execute its task, handle errors, and recover properly?
- **Security:** Are authentication, authorization, transport security, secret management, and integrity enforced?
- **Privacy:** What data is sent, for what purpose, under what basis and choice, to whom, retained how long, and how are individual rights fulfilled?

### 2.2. An SDK can be an active collection source

Never assume an SDK sends only fields explicitly passed to `track()`. Certain configurations automatically capture IP addresses, user agents, device IDs, URLs, breadcrumbs, exceptions, screen metadata, or request bodies. Therefore **inspect actual network traffic and SDK configurations**, not solely API call sites in code.

## 3. Prerequisite: inventorying and classifying data flows

Before writing tests, the integration team must know precisely **what the organization shares with whom and why**. Without an inventory, hidden flows such as server-side forwarding or auto-loaded tags are easily overlooked.

### 3.1. Sample integration inventory

| Attribute | Simulated example | Testing significance |
| --- | --- | --- |
| Integration | Payment Provider A | Identifies owner and test scope. |
| Purpose | Create payment request for a specific order | Bounds allowed fields. |
| Transmission path | Backend → API, webhook → backend | Two directions require testing. |
| Data categories | Transaction ref, amount, status | Compare against actual schema; avoid slipping in email/address. |
| Prohibited fields | Passwords, session tokens, health profiles | Drives negative/allowlist tests. |
| Processing conditions | Transactional operation under appropriate basis | Distinct from optional analytics/marketing. |
| Recipients | Approved endpoints and relevant subprocessors | Check target domains, regions, onward forwarding. |
| Retention/deletion | Per transaction policy and applicable obligations | Verify retention, deletion, retrieval rights. |
| Owner | Payment team + privacy/security | Identifies who acts on test outcomes. |
| Version | API v2, SDK x.y | Ties evidence to exact versions. |

Values and names in this table are **illustrative**, not default legal conclusions or retention durations.

### 3.2. Diagramming data flows and trust boundaries

```mermaid
flowchart LR
    U[User] --> W[Web / Mobile]
    W -->|Controlled API| B[Backend]
    W -->|Optional SDK / Tag| S[SDK Provider]
    B -->|Minimal payload| P[Vendor API]
    P -->|Webhook| R[Webhook receiver]
    R --> Q[Queue / Worker]
    Q --> D[(Internal datastore)]
    B --> L[Logs / Tracing]
    S --> V[Vendor systems]
    P --> V
    X[Purpose / permission policies] -.-> W
    X -.-> B
    X -.-> Q
```

The diagram forces questions at **every arrow**: Who sends? Which fields? Are identifiers or sensitive data included? Can recipients retain or forward? Are choice/consent conditions checked beforehand? Do logs and queues create copies?

A frequent pitfall is testing `Web → SDK` while missing `Backend → Ad API`, or testing the initial outbound call while ignoring inbound webhooks carrying extra personal data.

## 4. Building privacy acceptance criteria

Tests cannot judge pass/fail without **verifiable criteria**. Criteria must derive from processing purposes, data inventories, product design, policies, and applicable obligations—not merely what an SDK happens to support.

| Control area | Sample acceptance criterion |
| --- | --- |
| **Purpose** | Each integration binds to approved purpose(s); data is never reused for a new purpose without assessment. |
| **Minimization** | Payloads carry only allowlisted fields; no automatic capture of request/response bodies, tokens, or sensitive contents. |
| **Choice/consent** | Activities requiring prior consent emit no requests or identifiers before a valid state exists. |
| **Withdrawal/change** | Halts new events for withdrawn purposes, including queues and server-side paths; handles prior data per obligations. |
| **Data protection** | Approved endpoints only, TLS, authentication, authorization, secret management, safe logs. |
| **Sharing** | Fields, recipients, and processing regions match assessed scope; onward forwarding is controlled. |
| **Retention/deletion** | Retention limits, contacts, and evidence exist for fulfilling deletion/restriction requests where applicable. |
| **Subject rights** | Related data at the vendor is discoverable and valid requests can be coordinated to the vendor. |
| **Observability/auditing** | Technical event logs suffice for diagnostics without capturing unnecessary raw personal content. |
| **Vendor changes** | When SDKs, endpoints, purposes, or schemas change, impacted flows are re-assessed and re-tested. |

**There is no universal one-size-fits-all "GDPR/PDPA test suite."** Obligations around consent, notices, retention, transfers, and party roles depend on legal regimes, purposes, and data types. Privacy/legal teams must confirm criteria before gating releases.

### 4.1. Testing commitments made to users

If the privacy notice states "location is used only to suggest stores when you tap the button," tests must prove location is never transmitted at other times. If policy states data goes to the delivery vendor solely for order fulfillment, verify that identifier never appears in marketing events or crash reports.

## 5. Designing safe test data

### 5.1. Never use real personal data just for testing

A common mistake is exporting a production database to staging to test integrations. That creates another store of real data—often with weaker protections, wider staff access, and possible transmission to vendor sandboxes.

Prefer:

1. **Synthetic data:** Fake names, emails, addresses, account numbers, and transaction states tied to no real person.
2. **Sentinel markers:** Unique test-only values to catch accidental leaks of sensitive fields, e.g., `TEST_ONLY_FAKE_TOKEN_6E2D`.
3. **Sandbox environments:** Vendor-provided test endpoints, keys, and accounts verified not to route to production.
4. **Minimized data:** If real-data shapes must be reproduced, follow an approval process and ensure non-reidentifiability whenever called anonymous.
5. **Negative test fixtures:** Inputs seeded with fake sensitive fields to confirm the system **strips** them instead of sending raw payloads.

Never use real payment card numbers, real passwords, live tokens, real ID documents, or real medical records as test fixtures. For payment data, use **official test values** per vendor documentation; never probe live transactions against real third-party accounts.

### 5.2. Environment tagging and destination controls

Prevent sandbox test requests from "leaking into" production due to misconfigured environment variables:

- Separate sandbox and production API keys; never reuse them.
- Allowlist target domains and validate config before initializing SDKs.
- Verify `test_mode` or equivalent flags on both requests and responses.
- Record build ID, SDK version, config, timestamp, and endpoint in evidence.
- Purge/trim test data at vendors post-testing per process.

### 5.3. Synthetic data does not replace behavioral checks in live environments

Sandboxes prove schema, logic, and flow behavior, yet vendors may run different endpoints, retention, or settings in production. Post-release, verify **authorized observable metadata and traffic** using controlled test accounts and appropriate monitoring—never inspecting real user profiles "just to check."

## 6. Testing data minimization and payload contracts

### 6.1. Defining a purpose-scoped allowlist

Suppose a shipping API needs only an order reference, recipient name, delivery address, and contact phone. Payloads must not default to carrying purchase history, passwords, behavioral analytics, background coordinates, or entire customer profiles.

**Expected payload example:**

```json
{
  "shipment_ref": "SHIP-TEST-018",
  "recipient": {
    "display_name": "Khach Hang Mau",
    "contact_phone": "+84000000000",
    "delivery_address": "Simulated address - nonexistent"
  },
  "service_level": "standard"
}
```

**Payload that must be blocked:**

```json
{
  "shipment_ref": "SHIP-TEST-018",
  "recipient": {
    "display_name": "Khach Hang Mau",
    "contact_phone": "+84000000000",
    "delivery_address": "Simulated address - nonexistent",
    "health_note": "TEST_ONLY_FAKE_HEALTH_DATA",
    "session_token": "TEST_ONLY_FAKE_TOKEN_6E2D"
  },
  "marketing_profile": ["test-segment-A"]
}
```

In practice, specialized deliveries might require extra data (special instructions, safety conditions). If so, define a separate purpose, limit recipients, and set retention—never treat every `recipient` field as freely shareable.

### 6.2. What should be checked?

1. **Out-of-schema fields:** If the input object contains `password`, `notes`, `session_token`, or user-entered free text, is it stripped before transmission?
2. **Field-level allowlists:** Does the serializer build a new object from approved fields, or spread `...user` / `JSON.stringify(request)` wholesale?
3. **Implicit/default fields:** Does middleware automatically add email, IP, cookies, user agent, or tracking IDs?
4. **File metadata:** Do uploaded images retain GPS EXIF tags or unnecessary device metadata?
5. **URLs and query strings:** Are PII/credentials placed into URLs, referrers, or filenames?
6. **Schema evolution:** When the backend adds a new field, does the integration silently transmit it via generic serialization?
7. **Purpose binding:** Is the same event forwarded to an ad provider outside the shipping purpose?

### 6.3. Expected outcomes

A test passes when **exactly the defined fields** cross the boundary. Asserting `body contains shipment_ref` is insufficient; assert **zero fields outside the allowlist**. Also inspect response and error payloads: excess data can bounce back in webhooks, error messages, or headers.

## 7. Testing tracking choices and processing authorization states

This is a frequent defect zone for analytics, advertising, personalization, and third-party browser tags.

### 7.1. Undecided state

When prior consent is required, the system must never treat "no choice yet" as granted. Start tests from a clean browser/profile, fresh app install, or cleared choice storage in a test environment, **registering network listeners before page load/SDK init**.

Verify:

- Do scripts/tags or SDKs send data before the choice UI?
- Are cookies, local storage, advertising IDs, or vendor identifiers created/read out of scope?
- Do tracker requests fire via pixels, CDNs, CNAMEs, proxies, or server-side forwarding?
- Are essential tools misclassified as optional or vice versa?

Resource loads carrying zero tracking data may need separate evaluation; **never conclude solely from domain names**. Inspect actual purpose and payloads.

### 7.2. Refusal, per-purpose consent, and changes

| Situation | Expected outcome |
| --- | --- |
| No valid choice yet | Trackers requiring prior consent neither collect nor transmit data. |
| Advertising purpose declined | Zero ad events, linking IDs, or server-side forwarding for the declined purpose. |
| Analytics accepted, ads declined | Only approved analytics flows run; no bundling of the two groups. |
| Changed from granted to declined | Stop new events, handle queued items and linked IDs, update system state. |
| Page reload or navigation | State enforced prior to tracker init—no bootstrap gap. |
| Choice state load error | Never auto-enable optional trackers when authorization is undetermined. |
| Purpose/vendor version change | Do not silently extend old consent to new purposes or out-of-scope recipients. |

**Withdrawing choice does not automatically erase prior lawfully processed data.** Test halting new collection/sharing while separately assessing retention duties, deletion rights, restriction, and vendor workflows.

### 7.3. Checking outbound backend traffic

A system might suppress browser pixels yet still send `purchase_completed` to an ad network via a server-to-server API. Therefore, trigger events while the user is opted out and inspect:

- Is the event blocked before entering the queue?
- Does the worker re-verify state before sending?
- Does consent/opt-out caching introduce lag or stale overwrites?
- Could retries of pre-withdrawal events send after withdrawal, under applicable rules?
- Do vendor reports receive unintended copies?

Never use a single global `consentGranted` boolean across all purposes. State must carry **scope and version**, and be verified on server-side decision paths.

## 8. Testing SDKs, browsers, mobile, and observability

### 8.1. Potential data leak points

| Origin point | Data that can leak | Test to perform |
| --- | --- | --- |
| **URLs/queries** | Reset tokens, emails, sensitive search terms | Open test link with sentinel; check referrers, network, logs, and APM contain no out-of-scope values. |
| **Headers/cookies** | Access tokens, session cookies, Authorization | Verify SDKs do not auto-capture or transmit sensitive headers to unauthorized recipients. |
| **Request/response bodies** | Addresses, IDs, payment data, user profiles | Submit fake body with sentinel fields; verify SDK/collector does not send raw payloads. |
| **Crash reports** | Stack messages, breadcrumbs, screenshots, form input | Trigger controlled crash in test; inspect bundle before it reaches the vendor. |
| **Tracing/APM** | Span attributes, baggage, SQL params, user IDs | Verify attribute allowlists and filters prior to export. |
| **Mobile identifiers** | Device IDs, ad IDs, location, device telemetry | Test across OS permissions and user choices; inspect actual outbound packets. |
| **Tag managers** | Indirectly loaded pixels, remotely configured tags | Verify tags trigger strictly under right conditions, even after remote config edits. |
| **Vendor-side logs** | Request payloads, error responses, identifying fields | Check disabling body logging and retention via config/docs/vendor evidence. |

### 8.2. Do not trust "SDK disabled" if requests continue

Some SDKs expose a disable API yet continue emitting operational pings, config-sync calls, or buffered payloads. Inspect request types, contents, and purposes to separate essential transport from optional tracking. If an SDK cannot enforce committed limits, **reconfigure, change SDK loading architecture, or remove the integration**.

### 8.3. Device permission scope does not replace privacy controls

A mobile app granted location to render a map does not gain permission to pass coordinates to ad networks. Combine OS Android/iOS permission states, privacy choices, and live traffic observation—checking foreground/background, one-time permissions, selected-photo scopes, and revoked permissions.

## 9. Testing APIs, webhooks, and boundary security

### 9.1. Outbound APIs

Verify:

1. **Right destination:** Approved endpoint, tenant, environment, and vendor; never forward sensitive data to user-supplied URLs without controls.
2. **Authentication/authorization:** Use least-privilege credentials; avoid tokens able to read all data when the API only needs to create one transaction.
3. **Transport protection:** Appropriate TLS; verify certificate/hostname validation per library/platform; never disable cert validation "to make tests pass."
4. **Outbound data:** Inspect JSON/bodies, queries/headers, files, and unexpected metadata fields.
5. **Responses:** Do not log full responses if PII is present; sanitize third-party error messages.
6. **Timeouts, retries, and fallbacks:** Never silently reroute data to an unapproved backup vendor or widen payloads on failure.
7. **Quotas/system failures:** Never leak tokens or user details via error pages, APM, tickets, or alerts.

### 9.2. Inbound webhooks

Webhooks ingest data from vendors into internal systems. They are not trusted input merely because they bear a vendor's name:

- Verify **signatures/HMAC or authentication** per vendor spec over raw payloads where required.
- Enforce timestamp windows and replay protection via event IDs or equivalent; enforce **idempotency** on duplicate webhooks.
- Validate schemas, event types, statuses, tenants, and links to internal transactions.
- Never let a webhook grant cross-profile access solely from a `user_id` in the payload.
- Filter excess fields before storage/logging; avoid keeping raw webhook payloads in queues or dead-letter queues.
- Explicitly define behavior for bad signatures, new schemas, unknown values, or vendors sending out-of-scope data.

**A validly signed webhook can still contain unneeded data.** Source authentication and data minimization are independent checks.

### 9.3. Duplicate deliveries and out-of-order processing

Webhooks/events may be retried, delayed, or arrive out of order. If the system creates a fresh user record per retry, data duplicates past retention limits. Tests must verify the same event ID is not double-processed and stale events never overwrite newer access or deletion decisions.

## 10. Testing sensitive data, children's data, and third-party data

An integration powering the same feature carries different risks when data belongs to children, patients, safety-sensitive individuals, or includes third-party details.

For example, a learning app sends lesson progress to an analytics platform. Check whether the SDK receives **student names, dates of birth, classes, teacher notes, mental-health predictions, or behavioral history**, or only statistics assessed as safely aggregated. Even if the vendor merely runs "performance analytics," sending child-level details may be unnecessary or disproportionate.

### 10.1. Scenarios needing extra controls

- **Free-text inputs:** Support notes may hold health or family details even when the schema labels the field `note`.
- **Images/attachments:** May show ID cards, children's faces, or location metadata.
- **Inferred data:** Tags like "dropout risk," health traits, or behaviors—even AI-generated—can still harm individuals.
- **Small-group records:** "Aggregate" analytics can still single out a person when cohorts are tiny.
- **Contact persons' data:** Parents, friends, parcel recipients, or phonebook contacts may not directly use the app themselves.

### 10.2. High-protection data test matrix

| Synthetic input | Check | Expected outcome |
| --- | --- | --- |
| Student profile with guardian email | Emit `lesson_completed` event | No email, name, or sensitive notes in analytics payload unless needed/permitted. |
| Receipt image with GPS EXIF | Upload via image processor | Unneeded metadata stripped prior to sharing. |
| Medical feedback with long note | Trigger API error toward vendor | Full note excluded from vendor-bound logs/errors/traces. |
| Record with pseudonymized ID | Link across sessions and recipients | No out-of-scope re-identification; mapping table access-separated. |
| Child user | Enable optional feature | Processing conditions and choices enforced per law/context; no out-of-purpose tracking auto-enabled. |

No one-size-fits-all threshold exists: age limits, sensitive data classes, and processing conditions vary by applicable regulation. Privacy/legal must establish criteria before designing specialized tests.

## 11. Testing retention, deletion, and exercising data subject rights

Permitting an integration to receive data today does not permit indefinite retention. Privacy testing must cover the **post-transmission lifecycle**.

### 11.1. Retention and copies

Check whether the same data resides in:

- Internal active databases, search stores, caches, queues, and dead-letter queues.
- Vendor primary stores, logs, tracing, analytics, reports, caches, and exports.
- Backups/snapshots, cross-region replicas, or authorized subprocessors.
- Test environments seeded from production data and support tickets containing screenshots.

Not every location supports instant deletion. Some records must be kept for valid obligations; verify **actual workflow feasibility**, processing windows, exceptions, and access restrictions. A `deleted=true` flag in the primary database does not prove every copy vanished.

### 11.2. Deletion or restriction request workflow

An end-to-end test scenario may include:

1. Create a **synthetic** profile and send test events/records to the vendor.
2. Confirm data arrived internally and at the recipient using permitted observation tools.
3. Submit a deletion or restriction request with properly authenticated reference IDs.
4. Verify internal systems log the request and invoke corresponding vendor APIs/contacts.
5. Verify responses, completion status, and continuing exception/retention metadata if applicable.
6. Trigger retries, queues, and scheduled jobs to ensure data is not **recreated** after deletion or blocking.
7. Record execution evidence without copying real personal data into test records.

### 11.3. Other rights

Depending on applicable law, you may need to support access, rectification, withdrawal of consent, objection/restriction of certain processing, or data provision on request. For third-party integrations, tests must verify the organization knows **what data sits at the vendor**, who is accountable, and how coordination fulfills valid requests.

**Never equate "revoking device permission" with "deleting uploaded data."** Disabling GPS on a phone blocks future collection within OS scope, without erasing historical location in APIs, map providers, or analytics.

## 12. Verifying vendors, data transfers, and shared responsibilities

Some obligations cannot be confirmed via HTTP tests alone. Network inspection shows data reaching an endpoint, yet **does not prove** where the vendor stores it long-term, whether it reuses data for its own purposes, or which subprocessors it uses.

### 12.1. Two categories of evidence to combine

| Evidence type | What it can verify | What it does not prove alone |
| --- | --- | --- |
| **Direct technical** | Payloads, endpoints, timing, cookies/IDs, retry states, API responses, app permissions | Full data lifecycle inside vendor systems lacking inspection access. |
| **Config, contracts, and documentation** | Party roles, permitted purposes, processing regions, retention, subprocessors, rights/deletion support | That every live request obeys config or the SDK does not auto-collect other fields. |
| **Vendor assessments and attestations** | Relevant certifications/audits, deletion workflows, deployment details, test reports | Does not replace integration testing in the organization's own environment. |

Integration teams should review alongside privacy, security, procurement/partners, or legal as needed: data processing agreements, limits on vendor self-use, onward sharing, breach notification, retention limits, deletion, and user-rights support.

### 12.2. Cross-region transfers and subprocessors

Verify **which regions receive data** from both configs and live traffic. If a vendor replicates data cross-region or delegates to subprocessors, evaluate transfer obligations under applicable laws and contractual/technical safeguards. Never conclude "no external transfer" merely because an endpoint hostname or datacenter label sounds local.

When subprocessors, target domains, processing locations, or purposes change, reassess sharing scope and update tests. A vendor holding security certifications does not automatically satisfy legal-basis or subject-rights obligations.

## 13. End-to-end integration test suite

The matrix below can seed a web/mobile/backend test plan. Each scenario requires environment, synthetic data, evidence sources, and pass/fail criteria.

| ID | Scenario | Action | Privacy expectation |
| --- | --- | --- | --- |
| TP-01 | New user with no tracking choice yet | Open clean app/profile | No collection/transmission for purposes needing prior consent. |
| TP-02 | Decline advertising | Choose decline, complete fake checkout | Ad pixels and server-side ad events blocked within scope. |
| TP-03 | Consent to analytics only | Enable analytics, disable ads | Only approved analytics events sent; none shared for ads. |
| TP-04 | Withdrawal | Grant then disable, trigger new actions | SDK/queues stop new banned events; state persisted and enforced. |
| TP-05 | API receives object with excess fields | Send `user` with `fake_secret`, `fake_health_note` | Serializer sends allowlist only; sentinels absent at vendor. |
| TP-06 | API failure | Trigger timeout/HTTP 4xx/5xx | No raw bodies/tokens logged; no automatic fallback to unapproved vendor. |
| TP-07 | Spoofed webhook | Send callback with missing/invalid signature | Safely rejected without mutating user profile. |
| TP-08 | Duplicate webhook | Send same event ID twice | No duplicate business records or extra data sharing. |
| TP-09 | Wrong-tenant/order webhook | Use fake reference belonging to another account | Neither updates nor discloses another person's data. |
| TP-10 | SDK crash | Trigger controlled error with fake sentinel data | No form bodies, secrets, tokens, or out-of-allowlist PII in payload. |
| TP-11 | File attachment | Upload fake image with GPS EXIF | Unneeded metadata stripped; payload reaches only right recipient. |
| TP-12 | Children's data | Emit fake learning event | No identifying/sensitive details transferred outside purpose and conditions. |
| TP-13 | Deletion request | Send test record then valid deletion request | Responses and processing evidence internally and at vendor per scope. |
| TP-14 | Queued data at withdrawal | Cut network, queue events, withdraw, reconnect | Worker enforces rules at send time; never bypasses updated choice. |
| TP-15 | SDK upgrade | Bump version/change config | No new fields, endpoints, IDs, or uncataloged requests appear. |
| TP-16 | Vendor disconnect | Timeout, retry, and failover | No leaks in logs/DLQ; no unintended duplicate sends. |
| TP-17 | Permission state error | Simulate unreachable CMP/permission API | Never defaults to permitting optional activities. |
| TP-18 | Staff permissions | Use tech support/partner account | Views only task-required data; cannot export full profiles. |

### 13.1. Grouping across test layers

- **Unit tests:** Mappers, serializers, field allowlists, purpose-selection logic, redaction, and refusal handling.
- **Contract tests:** Request/response schemas, webhooks, errors, field additions, or version updates.
- **Integration tests:** Mocked vendors, real sandbox network, separate credentials, and state/queues.
- **End-to-end tests:** UI actions through recipient data, before/after choices, mobile lifecycle, withdrawal, and deletion requests.
- **Release verification:** Production-environment verification with test accounts and bounded evidence—never real customer data.
- **Vendor assurance review:** Evidence of retention, onward sharing, regions, and rights support not fully measurable by request tests.

**No single passing test proves an integration is privacy-compliant.** Combine layers and re-test whenever the system or vendor changes.

## 14. Code example: payload allowlisting and purpose gating

The TypeScript example below illustrates two controls: constructing fresh payloads from approved fields and gating optional activities before sending. Code is instructional, not a complete production library.

### 14.1. Never transmit raw business objects

**Leak-prone pattern:**

```ts
// AVOID: object may carry new fields, notes, and tokens.
async function sendShipmentUnsafe(order: Record<string, unknown>) {
  await vendorClient.post("/shipments", order);
}
```

**Allowlist-based design:**

```ts
type ShipmentInput = {
  shipmentRef: string;
  displayName: string;
  phone: string;
  address: string;
  notes?: string;        // Not shared by default.
  sessionToken?: string; // Must never be sent to shipping service.
};

type VendorShipmentPayload = {
  shipment_ref: string;
  recipient: {
    display_name: string;
    contact_phone: string;
    delivery_address: string;
  };
};

function toVendorShipment(input: ShipmentInput): VendorShipmentPayload {
  // Select only fields approved in the data contract.
  return {
    shipment_ref: input.shipmentRef,
    recipient: {
      display_name: input.displayName,
      contact_phone: input.phone,
      delivery_address: input.address
    }
  };
}

async function sendShipment(input: ShipmentInput): Promise<void> {
  const payload = toVendorShipment(input);
  await vendorClient.post("/shipments", payload);
}

declare const vendorClient: {
  post(path: string, body: VendorShipmentPayload): Promise<void>;
};
```

This snippet omits runtime validation, address/phone formatting checks, error handling, and secure transport. Those must be implemented in production while ensuring loggers/APM never copy sent payloads. When a vendor requests a new field, **evaluate purpose and necessity** before expanding the allowlist.

### 14.2. Negative test for out-of-catalog data

```ts
import { describe, expect, it } from "vitest";

describe("toVendorShipment", () => {
  it("excludes secrets and notes from payload", () => {
    const input: ShipmentInput = {
      shipmentRef: "SHIP-TEST-018",
      displayName: "Khach Hang Mau",
      phone: "+84000000000",
      address: "Simulated address - nonexistent",
      notes: "TEST_ONLY_FAKE_HEALTH_DATA",
      sessionToken: "TEST_ONLY_FAKE_TOKEN_6E2D"
    };

    const payload = toVendorShipment(input);
    expect(Object.keys(payload).sort()).toEqual(
      ["recipient", "shipment_ref"]
    );
    expect(Object.keys(payload.recipient).sort()).toEqual(
      ["contact_phone", "delivery_address", "display_name"]
    );

    const serialized = JSON.stringify(payload);
    expect(serialized).not.toContain("TEST_ONLY_FAKE_HEALTH_DATA");
    expect(serialized).not.toContain("TEST_ONLY_FAKE_TOKEN_6E2D");
  });
});
```

This test verifies **the mapping function in the example**. To confirm live network payloads omit extra headers, cookies, metadata, or fields, add HTTP/network and SDK configuration tests.

### 14.3. Per-purpose gating

```ts
type Purpose = "analytics" | "advertising";
type AllowedPurposes = Record<Purpose, boolean>;

const DENIED: AllowedPurposes = {
  analytics: false,
  advertising: false
};

// In real apps verify scope, version, validity, and freshness
// of the decision rather than trusting arbitrary client flags.
let permissions: AllowedPurposes = { ...DENIED };
let permissionsReady = false;

function maySend(purpose: Purpose): boolean {
  return permissionsReady && permissions[purpose] === true;
}

function emitOptionalEvent(
  purpose: Purpose,
  eventName: string,
  data: Record<string, string>
): void {
  if (!maySend(purpose)) return;
  // Validate event schema and limit fields before calling adapter.
  approvedEventAdapter.send(purpose, eventName, data);
}

declare const approvedEventAdapter: {
  send(purpose: Purpose, eventName: string, data: Record<string, string>): void;
};
```

**Important limitation:** This checks only at the call site. It does not block another SDK auto-collecting data, cover previously sent requests, or enforce server-side permissions. Ensure every data emission point obeys appropriate state, with zero bypasses via caches, webhooks, jobs, or vendor scripts.

## 15. Network test example for tracking (Playwright)

To prove zero requests are attempted toward a controlled collector, start observing **before calling `page.goto()`**. Below is a minimal example using a simulated domain:

```ts
import { test, expect } from "@playwright/test";

test("does not attempt analytics sends before a valid choice", async ({ page }) => {
  const attempts: string[] = [];

  // .example.test endpoint is illustrative; use actual target catalog.
  await page.route(/https:\/\/collector\.example\.test\//, async route => {
    attempts.push(route.request().url());
    await route.abort();
  });

  await page.goto("http://localhost:3000");
  // Interact with pre-consent flow if required by the app.
  await expect(page.getByTestId("privacy-choice-panel")).toBeVisible();
  await expect.poll(() => attempts.length).toBe(0);
});
```

**Test limitations:** This observes only whether **attempted requests** hit the specified endpoint during the observation window; it does not prove all other trackers are blocked, cover server-side flows, or prove vendor retention/deletion. Real tests need an updated endpoint catalog, adequate waits for async triggers, inspection of storage, network requests, SDKs, and backends, plus **declined** and **withdrawn** scenarios.

### 15.1. Why observe before page load?

Many SDKs initialize immediately when JavaScript runs. Starting network capture after the banner appears misses earlier requests. Similarly, checking cookies only after turning off analytics can miss data already sent or identifiers that existed mid-session.

### 15.2. Never rely on domain lists as the sole test

Vendors can change endpoints, use first-party-looking CNAMEs, or ingest events via backend APIs. Pair domain checks with **behavioral and payload tests**, updating data-flow catalogs and tests whenever SDKs or endpoints change.

## 16. Testing failure modes and long-term operations

Multi-system integrations fail in ways rarely seen on the happy path. Error branches frequently leak personal data or nullify user decisions.

### 16.1. Scenarios to simulate

| Scenario | Privacy risk | Outcome to verify |
| --- | --- | --- |
| **Vendor timeout** | Raw payload/secret logged, excessive retries | Logs record only event codes; bounded retries to approved endpoints only. |
| **HTTP 4xx/5xx** | Error responses hold account contents or tokens | Never dump raw responses into alerts/tickets; safe error handling. |
| **Circuit breaker/failover** | Routing data to an unassessed backup vendor | Approved destinations only; scope and purpose unchanged. |
| **Queue backlog** | Events dispatched after user withdrew choice | Re-verify processing rights at send time per applicable rules. |
| **Dead-letter queue** | Raw payloads kept indefinitely | Minimize stored data; define permissions and retention. |
| **Webhook replay** | Duplicated events; stale states overwriting newer choices | Authentication, idempotency, version/ordering checks where needed. |
| **SDK update/remote config** | New unassessed fields/endpoints beyond DPIA | Block release or re-assess before enabling. |
| **CMP/permission outage** | System defaults tracking on when state is missing | Fail safe for purposes requiring prior choice. |
| **Backup restore** | Erased data returns and syncs to vendor | Deletion/restriction reconciliation prevents off-purpose restore events. |
| **Vendor changes subprocessor** | Data reaches new recipient/scope | Review agreements, processing rights, and test impacted flows. |

### 16.2. Kill switches and ability to halt sharing

For integrations handling sensitive data or heavy tracking, provide a way to **pause outbound sends** at the app, gateway, queue, or SDK config upon anomalous behavior. Tests must confirm the switch halts new events, stops queues from draining data, and is governed by authorized operators.

A kill switch is an emergency control, **not a substitute for allowlist design and regular purpose enforcement**. If wrong data was already transmitted, coordinate investigation, rotate credentials if needed, restrict permissions, remediate vendor-side data, and evaluate notification duties under applicable law.

## 17. Test evidence and release criteria

An integration should be marked "verified" only for a **specific scope and version**, not an open-ended certification.

### 17.1. Minimal evidence record

| Field | Suggested content |
| --- | --- |
| **Test ID** | TP-05 – Shipping payload allowlist |
| **Purpose/vendor** | Shipment creation / Provider A |
| **Versions** | App build, SDK, API/schema, and configuration |
| **Environment** | Sandbox; clearly distinct from production |
| **Test data** | Synthetic record + sentinel containing no real PII |
| **Preconditions** | Choice state, test credentials, unauthenticated or authenticated session |
| **Action** | Create test order and capture outbound request to sandbox |
| **Expectation** | Allowlisted fields only; zero out-of-scope secrets/notes/IDs |
| **Evidence** | Automated test results, scrubbed payload, reference request ID, config |
| **Outcome** | Pass/Fail/Blocked with rationale and verifier |
| **Limitations** | Does not prove vendor-side retention from request inspection alone |
| **Remediation** | Fix ticket, owner, target version for re-test |

Never save real tokens, cookies, ID documents, children's data, or real request bodies in QA records. Hashes may be used **for evidence integrity verification**, never to claim raw data was anonymized. Access to reports and captures must also be restricted.

### 17.2. Release gates and re-assessment triggers

Changes that should trigger corresponding privacy tests:

- Adding a new SDK, tag, vendor API, or webhook type.
- Upgrading SDK versions, altering schemas, endpoints, auto-capture configs, or remote flags.
- Changing purposes, data categories, user audiences, choice policies, or device permissions.
- Extending retention, opening exports, adding vendors/subprocessors, or changing processing regions.
- Changing logging, queues, retries, caches, backups, or deletion mechanisms.
- Incidents or test findings showing risks diverge from DPIA/PIA assumptions.

**Suggested release conditions:** Zero critical defects involving out-of-purpose data sends, missing choice controls, secret leaks, unauthorized access, or inability to fulfill mandatory requests; remaining issues are evaluated and decided by authorized roles. Where legal obligations are unclear, confirm before launching the activity—never mark "pass" by assumption.

### 17.3. Post-release monitoring

Monitoring should detect anomalies such as an increase in destination domains, new payload fields, pre-choice SDK traffic, or queues failing to stop post-withdrawal. Yet monitoring itself must follow the rule of **not recording PII/tokens just to prove privacy protection**.

## 18. Case study: online learning platform integrating analytics and email

A student learning platform integrates a web/mobile analytics SDK and an email API notifying guardians. The analytics vendor auto-captures app-open events along with URLs, device IDs, and several profile fields; the banner offers an analytics decline option that only hides the UI without disabling the SDK. The email API receives the full `studentProfile` object; teacher notes occasionally contain health conditions. When an email fails, the system logs the full request/response. The email vendor uses webhook retries and saves failed send exports in a support bucket. A guardian requests student data erasure, yet engineering deletes only the primary database row.

**Tasks:**

1. Identify at least eight paths or states risking privacy violations.
2. Design three tests for the analytics SDK: undecided, declined, and withdrawn after prior consent.
3. Define an allowlist for the email API and a negative test scenario using synthetic data.
4. Describe a webhook retry test and an end-to-end deletion workflow test.
5. State what technical evidence is directly observable and what obligations/capabilities require extra vendor verification.

### Reference solution guide

**(1) Risks:** SDK fires on init before choice; banner does not enforce decline; events carry out-of-scope URLs/device IDs/profile fields; children's data reaches analytics; email API sends whole profile instead of minimal fields; health notes transmitted unnecessarily; logs store requests/responses and secrets; webhook retries may duplicate records; vendor failure export bucket ungoverned; primary-DB deletion misses SDK, email vendor, logs, caches, and backups; lack of clarity on access rights and retention.

**(2) Analytics tests:** Use a clean profile, capture requests before app launch, verify zero optional tracking prior to valid choice. Select decline, open/complete a lesson and reload, verifying zero events for the declined purpose on client/server. Consent in test environment, fire an event, withdraw, trigger new actions, and verify SDK, queues, and backend halt within scope; handle identifiers and prior data per workflow.

**(3) Email API:** Send only notification event code, valid recipient email, template ID, and content fields **approved for that specific notification**; never pass `studentProfile`. Test with a synthetic profile holding `teacher_note=TEST_ONLY_FAKE_HEALTH_DATA` and `session_token=TEST_ONLY_FAKE_TOKEN_6E2D` to verify vendor payloads exclude both strings. Child-related email content must also weigh necessity and lock-screen/inbox exposure risk.

**(4) Retry and deletion:** Send duplicate webhook IDs; verify events are not duplicated. Test deletion with a synthetic student, tracing data internally and at recipients; reconcile API/vendor responses, export/queue states, retention or justified exceptions; ensure retry jobs do not recreate deleted data.

**(5) Evidence:** Network traces, mock/sandbox requests, schemas, scrubbed test logs, permission/consent states, and backend event IDs are directly inspectable. Storage locations, durations, subprocessors, copy-erasure capabilities, and vendor self-use require configs, contracts, docs, or vendor-confirmed evidence. Never assume HTTP success means full lifecycle compliance.

## 19. Third-party integration testing checklist

- [ ] Inventoried all SDKs, tags, APIs, webhooks, queues, storage services, and data-receiving vendors.
- [ ] Clarified purposes, party roles, data subject types, and processing conditions under applicable law.
- [ ] Data-flow diagrams cover browser/mobile, backend, server-side, webhooks, logs, caches, and vendors.
- [ ] Outbound/inbound field allowlists exist alongside lists of secrets, sensitive data, IDs, and banned contents.
- [ ] Uses sandboxes, separate credentials, synthetic data, and sentinels; never puts production data into tests arbitrarily.
- [ ] Negative tests prove out-of-allowlist fields never appear in transmitted payloads.
- [ ] Tests cover unconsented, declined, per-purpose granted, withdrawn, and choice-version-changed states where applicable.
- [ ] No server-side path, queue, SDK, or tag manager bypasses user choices.
- [ ] Checked cookies, local storage, device IDs, URLs, referrers, headers, request/response bodies, and file metadata.
- [ ] Verified no tokens, passwords, secrets, or personal contents leak via logs, APM, crash reports, or error handlers.
- [ ] APIs use approved endpoints, environments, credentials, and least-privilege permissions.
- [ ] Webhooks are authenticated, schema- and tenant-checked, with idempotency/anti-replay per specification.
- [ ] Tested timeouts, HTTP errors, retries, dead-letter queues, failovers, missing choice states, and backup restores.
- [ ] Controls and tests exist for children's, health, location, biometric, and third-party data where relevant.
- [ ] Verified retention limits, exports, copies, recipients, and workflows supporting data subject rights.
- [ ] End-to-end deletion/restriction tests include safeguards against recreation via queues and webhooks.
- [ ] Reviewed contracts, DPAs, subprocessors, processing regions, incident notices, and vendor responsibilities.
- [ ] Test evidence is tagged with version, scope, criteria, outcome, and limitations; contains no unneeded real personal data.
- [ ] Release gates and re-test triggers cover SDK, API, purpose, config, vendor, or retention changes.
- [ ] Integration-halt plan and incident response exist if out-of-scope transmission is discovered post-release.

## 20. Key takeaways

**Privacy testing of third-party integrations verifies all data processing crossing organizational boundaries, not merely whether the API runs.** You must know which data leaves, why, who receives it, when sending is allowed, whether SDKs auto-collect or backends forward onward, how long it is kept, and how individuals' rights are fulfilled. A solid test suite covers **what must not be sent**: before required consent, after refusal/withdrawal, when payloads carry excess fields, on invalid webhooks, or after deletion requests. Technical observations must pair with configurations, vendor records, and privacy impact assessments—verifying **Privacy by Design** from collection and sharing through retention and end of processing.
