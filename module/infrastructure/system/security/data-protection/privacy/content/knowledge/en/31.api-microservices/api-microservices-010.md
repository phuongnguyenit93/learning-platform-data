# Endpoint Privacy Testing in APIs and Microservices

## 1. Objectives and Scope

An API can authenticate properly, return HTTP 200 in valid format, and have zero SQL injection flaws, yet still leak personal data: returning entire objects instead of needed fields, allowing staff to view profiles outside their responsibility, disclosing info through error messages, writing tokens into logs, or continuing to emit marketing events after a user has objected.

**Endpoint privacy testing** is the practice of verifying that each API entry point enforces boundaries on **purpose, data subjects, caller identity, field scope, processing lifetime, and recipients**, even under abnormal conditions. This topic belongs to the **APIs and Microservices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module: protecting privacy across the entire personal data lifecycle, from collection minimization and transparency to sharing, retention, deletion, and exercising subject rights.

In this lesson, *endpoint* encompasses REST, GraphQL, gRPC, webhooks, streaming pipelines, and internal microservice APIs. Examples use synthetic and hypothetical data to explain methodology; real policies must be defined by product, purpose, and applicable regulations.

After this lesson, learners will be able to:

1. Turn **Privacy by Design** goals into measurable test criteria for endpoints.
2. Write test matrices combining caller, data object, purpose, and accessible fields.
3. Detect **IDOR/BOLA**, overfetching, mass assignment, and leaks via errors, logs, caches, and asynchronous responses.
4. Test opt-out/consent withdrawal/objection, data subject rights, and sharing flows to other services.
5. Set up automated test suites, synthetic test data, and verification workflows covering both API responses and downstream effects.

## 2. How Does Privacy Testing Differ From Functional and Security Testing?

| Perspective | Key Question | Example Test Outcome |
|---|---|---|
| Functional | Does the API return the expected business type and content? | Returns the right appointment for the provided ID |
| Security | Can an unauthorized person read/modify a resource? | Blocks another user's token from accessing an appointment |
| **Privacy** | Does an authorized user receive and process **only the right data, for the right purpose, at the right time**? | Support agent sees only masked phone number; data does not reach the ad system |
| Compliance & governance | Does processing align with notices, legal basis, contracts, and applicable legal rules? | Data-sharing policy translates into verifiable evidence checks |

These test categories overlap. For example, IDOR is a security vulnerability that can also expose personal data. Yet **an authenticated API does not automatically protect privacy**: a user allowed to view their own order must not receive someone else's full address; a delivery service allowed to read a shipping address is not thereby permitted to send that address to an ad measurement system.

The key is testing **observability**: verifying not merely HTTP status codes or config flags, but also response fields, emitted events, log trails, and post-operation storage state.

### 2.1. Defining Acceptance Criteria Before Writing Tests

For every endpoint handling personal data, establish at least:

- **Valid purpose:** which task or right does processing serve?
- **Data subjects:** whose data is the caller allowed to process, and under what relationship?
- **Minimal data:** which fields are mandatory, and which can be omitted, masked, or aggregated?
- **Basis and choices:** when is consent required; which steps are impacted by objection or consent withdrawal?
- **Recipients and destinations:** does the API pass data to another service, partner, or storage zone?
- **Lifecycle:** retention limits for master data, caches, logs, exports, and async outputs?
- **Evidence:** how can tests verify endpoints, redacted logs, queues, and downstream state?

Without answering these questions, writing hundreds of test requests does not prove endpoint privacy compliance.

## 3. Start From the Data Map and Threat Model

Consider a hypothetical medical appointment platform with `GET /v1/appointments/{appointmentId}`. An appointment may include booking ID, time, clinic, patient ID, contact number, notes, and sensitive health-related data.

A sample data map:

| Component | Data Passing Through | Processing Scope to Clarify |
|---|---|---|
| Mobile/web client | Time, status, facility name, display info | Only authenticated user's own data |
| API gateway | Route, session identity, correlation ID, network metadata | Never log query strings or tokens containing sensitive data |
| Appointment Service | Schedule data and access relationships | Enforce policies by record and purpose |
| Patient Service | Contact details and personal profiles | Return only attributes truly needed by the caller |
| Notification Service | Contact address for valid notification purpose | Never forward data to advertising services |
| Event broker | Schedule-change events, related-party metadata | Avoid broadcasting full objects into shared messages |
| Data warehouse and audit | Aggregated metrics, required access logs | Are unneeded identifiers, sensitive data, or plaintext retained? |

Threat models must examine at least these actors: users altering URL IDs; internal staff viewing beyond authority; services with valid tokens acting out of purpose; compromised system accounts; third-party recipients; cache misconfigurations; logging or analytics systems retaining data copies.

Critical **trust boundaries** typically appear at client → gateway, gateway → service, service → database, service → event broker, and service → third parties. At each boundary, ask whether identity, tenant, purpose, and authorization decisions are re-verified or merely trusted from a caller-created header.

### 3.1. Test Checkpoint Diagram

~~~mermaid
flowchart LR
    A[Client App] --> B[API Gateway]
    B --> C[Endpoint & Authorization Check]
    C --> D[Personal Data Service]
    D --> E[(Database)]
    C --> F[Minimal Response]
    C --> G[Event / Queue]
    G --> H[Other Services or Partners]
    B --> I[Logs / Tracing]
    C --> I
    D --> I
    J[Privacy Testing] -. verify .-> C
    J -. inspect .-> F
    J -. cross-check .-> G
    J -. audit .-> I
~~~

A successful test checks both **immediate endpoint output** and **side effects** within appropriate scope. For instance, a marketing preference update endpoint may return the right response while marketing events still go out after the user objected.

## 4. Designing the Caller – Data – Purpose – Action Matrix

You cannot test privacy with a single admin account. Create test identities and synthetic profiles matching every policy branch.

| Calling Subject | Target Data | Purpose | Expected Permission |
|---|---|---|---|
| Patient A | A's own appointment | View appointment | Read fields in the patient-facing contract |
| Patient A | Patient B's appointment | View appointment | Deny or conceal existence per policy |
| Assigned support agent | A's appointment | Assist rescheduling | See only needed operational info; mask sensitive data if unneeded |
| Unassigned support agent | A's appointment | Support | Deny |
| Appointment reminder service | A's contact | Send valid reminder | Use only the contact channel needed for the reminder |
| Analytics service | Appointment set | Statistics | Receive only approved aggregated/de-identified data |
| Marketing service | A's schedule/ID | Advertising | Block when purpose disallowed or valid objection active |
| Tenant X account | Tenant Y record | Any purpose | Cannot read/write across tenant boundaries |

Turn each row into **positive and negative test cases**: valid permissions, missing permissions, newly expired permissions, reassigned record owners, revoked delegation, revoked sessions, and cross-tenant data.

### 4.1. Multi-Dimensional Authorization

Role checks (RBAC) answer only part of the question: **does the staff member hold the support role?** For personal data, many systems also check:

- Is the caller in the right tenant, unit, and area of responsibility?
- Does the caller have an active business relationship with the record?
- Does the request have an approved usage purpose?
- Are there new restrictions from privacy preferences or record status?
- Does the API response include fields that role cannot read even when allowed to view the record?

Attribute-based (ABAC) or relationship-based (ReBAC) policies may apply; tests must observe the **final decision**, independent of which model name the product uses.

## 5. Testing Authentication, Object Authorization, and Field Authorization

### 5.1. Key Test Cases

| Case | Operation | Expected Result |
|---|---|---|
| Unauthenticated | Call endpoint requiring login | 401 or system standard response; contains no personal data |
| Invalid/expired token | Call with invalid token | Returns no data; rejects revoked tokens |
| IDOR/BOLA | A alters URL ID to request B's profile | Denied, even if A knows a valid ID |
| Tenant isolation | Use Tenant X token requesting Tenant Y ID | Cannot read/write; zero leak via fields or metadata |
| Field-level authorization | Support account requests full national ID | No plaintext if function permits masked view only |
| Bulk endpoint | Submit multiple IDs including someone else's ID | Never return forbidden records; handle errors and counts per policy |
| Export endpoint | Request download of full profiles | Enforce separate **export** permission, not inferred from single-record view |
| Newly revoked permission | Retry request/stream using old permission | Deny new access; handle active streams per revocation policy |

**403 or 404?** Either can be appropriate depending on the API contract. What matters is preventing unauthorized users from inferring whether a person/record exists through error messages, differing payloads, or unnecessary metadata. Avoid assuming 404 is safe if the body still echoes the customer's name.

### 5.2. Do Not Trust Client-Declared Purpose Parameters

Suppose an endpoint accepts `X-Processing-Purpose: medical-care`. If the server checks only that the header is present, any client can attach that purpose to bypass policy. Tests must intentionally send **syntactically valid purposes incompatible with identity, permissions, or workflow**.

A request is valid only when the system cross-checks purpose against granted permissions, business context, and active policy. Service tokens also need scope and audience limits; mutual TLS or OAuth does not automatically prove a service can read every data field.

### 5.3. Testing Permission Changes Over Time

Permissions can change after a session or file download URL is created. Test:

1. Grant support access to profile A.
2. Initiate a paginated request or timed file download.
3. Revoke permission or reassign the profile to another team.
4. Re-call the endpoint, re-fetch the artifact, and inspect queued events.

Expectations depend on revocation policy: new requests must check active permissions; download URLs, long-lived streams, and in-flight tasks must have expirations, cancellation mechanisms, or documented approved behavior. Never assume revoking permission in Service A immediately wipes copies already exported to Service B.

## 6. Testing Data Minimization in Requests and Responses

### 6.1. Designing Safe Response Contracts

Example of a patient looking up appointment details:

~~~http
GET /v1/appointments/apt_901 HTTP/1.1
Authorization: Bearer <synthetic-token>
Accept: application/json
~~~

A response meeting UI needs might be:

~~~json
{
  "id": "apt_901",
  "startsAt": "2026-12-05T09:00:00+07:00",
  "status": "confirmed",
  "clinicName": "Clinic A",
  "contactMasked": "******4567"
}
~~~

The response **does not by default need** health record fields, full ID numbers, internal notes, staff emails, or foreign keys traceable to other data. Tests must check not only required fields, but **assert forbidden fields do not appear**.

| Case | Test | Risk Detected |
|---|---|---|
| DTO contains too many fields | Compare response against per-role allowlist | Overfetching; exposing out-of-contract attributes |
| API supports field selection | Try adding `fields=internalNotes,healthDetails` | Bypassing field-level restrictions |
| Nested relations | Call `include=patient,doctor,history` | Data leaks through nested objects |
| Pagination | Call last page, cross-tenant filter, or sort by sensitive field | Identity leaks via lists, counts, or cursors |
| Search | Query by unauthorized email/phone | Enumeration or confirming existence of individuals |
| New API schema | Add field to backend model | Serialization accidentally exposing sensitive fields in responses |

**Explicit allowlists** per caller group are safer than serializing whole entities and stripping a few fields via blocklists. When contracts change, contract tests should block unassessed sensitive fields from exposure.

### 6.2. Input Minimization and Preventing Mass Assignment

A profile update endpoint may intend users to edit only `displayName` and `notificationPreference`, yet the JSON binder accepts every entity property. Send a payload adding fields like **role, tenantId, patientRiskFlag, consentStatus, verificationLevel** to verify they are rejected or ignored per contract and **do not alter underlying data**.

Example:

~~~json
{
  "displayName": "Test User",
  "role": "admin",
  "tenantId": "tenant_other",
  "marketingConsent": true
}
~~~

A safe result is not merely returning HTTP 400/403; **re-read the profile** to confirm permissions, tenant, and privacy preferences stayed untouched. On creation endpoints, try submitting extra fields or records containing another user's info to verify the system does not store excess data merely because the client sent it.

### 6.3. Preventing Leaks Through Non-Body Channels

Also inspect **headers, URLs, redirects, file names, response metadata, logs, and caches**. For example:

- `Location` or `Content-Disposition` containing full names or ID numbers.
- Query strings containing emails, phone numbers, or access tokens—which can be saved in proxies, browser history, and tracking tools.
- Pagination `Link`/cursors or total counts hinting at unauthorized identities.
- Error messages containing SQL queries, input values, profile contents, or another user's info.
- Shared caches serving User A's data to User B because cache keys omit tenant/identity/permission.

For responses carrying sensitive personal data, `Cache-Control: no-store` is usually safest; tailor caching policies per feature. Setting `Vary: Authorization` alone is insufficient if CDNs/proxies misconfigure shared caching. Tests must observe live responses while varying caller and tenant.

## 7. Testing Purpose Limitation, Consent, Objection, and Withdrawal

Consenting to appointment reminders **does not equal** consenting to send visit behavior to ad systems. For endpoints with side effects, tests must inspect processing purposes and outbound streams.

### 7.1. Privacy State Matrix

| Hypothetical State | Action | Expected Result per Policy |
|---|---|---|
| No choice made for consent-based analytics | Call endpoint triggering analytics event | Do not emit analytics event requiring consent |
| Analytics permitted | Call within disclosed purpose scope | May process allowed fields/events without pulling extra data |
| Analytics consent withdrawn | Repeat the same action | Halt new events under withdrawn purpose |
| Active marketing objection | Complete transaction or book appointment | Transaction workflow may proceed under valid basis; emit no marketing events violating choice |
| Objection request under review | Trigger processing dependent on objected purpose | Apply appropriate restriction/pause while awaiting decision |
| Profile has eligible deletion request | Call data export/sync API | Do not spawn new copies violating deletion flow and active policy |

**Objection**, **consent withdrawal**, and **initial opt-out** are not identical. Processing scope must reflect subject rights, legal basis, and applicable law. Do not write tests assuming every event must stop if it serves another valid essential purpose; equally, never cite "essential" to preserve advertising pipelines.

### 7.2. Testing the Full Processing Path

1. Set User A's marketing preference to blocked.
2. Call `POST /v1/appointments` to book a new appointment under Account A.
3. Verify the booking succeeds normally if operational functionality remains valid.
4. Inspect the event broker, queue workers, and partner API channels: no blocked marketing event exists for A.
5. Flip the preference just as the worker prepares to send; verify the worker **re-reads current status** per policy.
6. Verify audits hold only metadata needed to prove the decision, not full patient data.

An easily missed flaw is **server-side tracking**: the browser fires no pixels, yet the backend still pushes events to a vendor. Pure UI tests miss this gap entirely.

## 8. Testing Data Subject Rights

For endpoints enabling users to view, rectify, download copies, request deletion, or restrict processing of data, testing must cover **the right requester**, **the right data scope**, and **post-execution data lifecycle**.

| Workflow | Test Case | Expectation |
|---|---|---|
| Data access | A requests own information | Delivered in exact scope over appropriately authenticated channel |
| Another person's data | A swaps `subjectId` to B | Denied; avoid enumeration via errors/metadata |
| Rectification | A updates own contact info | Only permitted fields change; related copies and indexes update per policy |
| Export copy | A requests personal data export | Strong risk-appropriate identity checks, bounded contents, timed URLs, recipient limits |
| Deletion request | A submits eligible request | Logged and executed per workflow; never declare complete before evidence exists |
| Consent withdrawal | A withdraws consent via API | Blocks future processing in scope; handles historical data per policy |
| Data stored elsewhere | Caches, queues, BI, partners, backups exist | Trace impact and time-bound/approved handling mechanisms per location |

Never treat `DELETE /users/{id}` alone as proof all data was deleted. Asynchronous jobs, retention holds under valid obligations, index/cache cleanup, partner coordination, and progress tracking may all be required.

### 8.1. Asynchrony and Honest Status Reporting

For example, a deletion request endpoint returns **202 Accepted** and a **requestId**:

~~~json
{
  "requestId": "privacy_req_803",
  "status": "accepted",
  "statusUrl": "/v1/privacy-requests/privacy_req_803"
}
~~~

Tests must distinguish **accepted**, **in_progress**, **completed**, **partially_completed**, and **exception_review**. Status queries must authenticate the proper subject or authorized representative; request IDs must never act as unauthenticated public access keys.

If the system reports `completed`, verify evidence across in-scope storage locations and verify no new copies spawn after deletion. Never equate "not found in the UI" with system-wide deletion.

## 9. Testing Logs, Tracing, Audits, and Error Messages

Logs can become unintended plaintext stores. Endpoint privacy testing must check what the system **records** when requests succeed, fail, or are denied.

### 9.1. Places to Inspect

- Gateway/reverse proxy and WAF access logs.
- Application logs, exception handlers, HTTP request/response debugging.
- Distributed tracing, span attributes, baggage, and APM.
- Audit trails for personal data access and preference changes.
- Message brokers, dead-letter queues, retry logs.
- Alerting, reports, dashboards, customer support tools, and error tracking.

Never log full bodies or `Authorization` headers just for easier debugging. To correlate events, log request IDs, protected actor/tenant references, purpose codes, event types, and authorization outcomes. Even those fields can constitute personal data and require access controls, retention limits, and deletion/de-identification mechanisms.

### 9.2. Log Test Suite

| Case | How to Trigger | What to Verify |
|---|---|---|
| 400 with sensitive data | Send malformed payload with synthetic canary strings | Logs/errors contain no canary values in sensitive fields |
| 401/403 | Use wrong, expired, or unauthorized token | Does not log tokens or requested profile details |
| 500/timeout | Trigger controlled fault in test environment | Stack traces omit internal sensitive info to clients; logs filtered |
| Cross-service tracing | Call chain A → B → C | Spans never copy emails, phone numbers, sensitive raw URLs, or payloads |
| Retry/queue failure | Create rejected event then retry | Dead-letter queues do not hold payloads past policy |
| Subject rights audit | Submit access/deletion request | Minimal metadata exists for accountability without creating new raw data stores |

**Canary** here means a test string belonging to no real person, such as a fake email in a test domain. Use only in authorized environments with a test-data cleanup plan; never deliberately spray sensitive payloads through production systems.

## 10. Testing Caches, Pagination, Search, and Inference

Privacy leaks do not require direct data fields; subtle side signals can still disclose information.

### 10.1. Multi-Tenant and Multi-Role Caching

Test scenario:

1. A accesses `GET /v1/appointments/apt_901`; the response passes through configured cache layers.
2. B from another tenant sends the exact URL or an endpoint sharing a potential cache key.
3. A support agent with different permissions requests that record.
4. Compare payloads, cache headers, ETags, and data persistence after permission changes.

Expectation: B or a lower-privilege agent never receives A's data due to cache keys missing tenant, identity, purpose, or authorization context. For sensitive endpoints, consider `no-store`; where caching remains enabled, design and test keys explicitly.

### 10.2. Enumeration and Metadata Leaks

Test these scenarios:

- Searching by name, phone, or email prefix to determine if someone exists in the system.
- Sending sequential IDs and comparing 403/404 statuses, error text, response lengths, and counts.
- Trying **sort**, **filter**, **aggregate**, **facets**, or total counts across unauthorized datasets.
- Inspecting pagination cursors for user data, sequential IDs, or unprotected query predicates.
- Repeating queries while adding/removing one record to infer attributes of small-group members.

Mitigations include enforcing query permissions at the **data source**, restricting filter/sort fields, omitting sensitive counts when unneeded, minimizing results, and assessing inference risk. Rate limiting only helps; it cannot fix an endpoint fundamentally allowing searches across other people's data.

## 11. Technology-Specific Testing: REST, GraphQL, gRPC, and Event Streams

| Technology | Easily Missed Point | Example to Test |
|---|---|---|
| REST | Serialization, query params, nested resources, PATCH/PUT | Overfetching, mass assignment, swapping URL IDs |
| GraphQL | Nested resolvers, aliases, fragments, deep queries | Sensitive fields fetched via child resolver even when parent resolver checked permissions |
| gRPC | Protobuf fields, metadata, streaming calls, service perms | New fields appearing in messages; streams continuing after permission revocation |
| WebSocket/SSE | Long-lived sessions, topic or room subscriptions | User losing permissions still receives another object's events |
| Webhooks | Recipients, signatures, retries, expanded payloads | Adding unneeded sensitive attributes; resending after consent withdrawal |
| Event brokers | New consumers, DLQs, schema evolution, replays | Replaying old events for a purpose no longer valid |

### 11.1. GraphQL: Permissions Must Reach Fields and Resolvers

If GraphQL lets callers query an authorized object with nested fields fetched from another service, tests must request that exact nested field with a low-privilege actor. For example:

~~~graphql
query {
  appointment(id: "apt_901") {
    id
    patient {
      contact {
        phone
      }
      sensitiveNotes
    }
  }
}
~~~

Expectation: resolvers enforce field-level permissions per policy; never expose `phone` or `sensitiveNotes` just because the parent route succeeded. Test aliases and fragments to ensure field restrictions do not rely on naive query string checks. Query complexity/depth limits are needed for operational safety, yet **do not replace** field-level authorization.

### 11.2. gRPC, Streaming, and WebSockets

For long-lived streams, permissions may be revoked while the connection stays open. Tests must verify: auth on connect, authorization on subscribe, periodic/event-driven re-evaluation, and halting events after policy changes. Check buffered data sent late and reconnect attempts using stale session credentials.

### 11.3. Events and Webhooks Must Minimize Data

An event like `AppointmentCreated` typically needs only appointment ID, tenant reference, and event type for most consumers. Publishing the entire patient profile to a shared topic hands sensitive data to unrelated consumers. Test **event schemas**, subscriber permissions, retries, dead-letter queues, retention schedules, and replay behavior under permission/purpose changes.

## 12. Automating Tests With Permission Matrices and Contracts

An effective test suite relies on **synthetic fixtures**, expected permissions defined independently of production code, and checks for forbidden data. Below is a Python example using **pytest + httpx** in a test environment. Environment variables hold only test URLs, test tokens, and synthetic data IDs supplied securely by the pipeline. Endpoints, fixtures, and contracts below are **hypothetical** and must be adapted to real products.

~~~python
import os

import httpx
import pytest

BASE_URL = os.environ["TEST_API_URL"].rstrip("/")
TOKEN_A = os.environ["TEST_TOKEN_A"]      # user A, tenant A
TOKEN_B = os.environ["TEST_TOKEN_B"]      # user B, tenant B
OWN_APPOINTMENT = "apt_qa_owner_a"        # fixture owned by A
ALLOWED_FIELDS = {
    "id", "startsAt", "status", "clinicName", "contactMasked"
}
FORBIDDEN_FIELDS = {
    "nationalId", "rawPhone", "sensitiveNotes",
    "internalDoctorNotes", "patientRiskFlag"
}


def get_appointment(token, appointment_id):
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(timeout=10.0, follow_redirects=False) as client:
        return client.get(
            f"{BASE_URL}/v1/appointments/{appointment_id}",
            headers=headers,
        )


def test_owner_receives_only_allowed_fields():
    response = get_appointment(TOKEN_A, OWN_APPOINTMENT)
    assert response.status_code == 200
    data = response.json()
    assert set(data).issubset(ALLOWED_FIELDS)
    assert not FORBIDDEN_FIELDS.intersection(data)
    assert data["id"] == OWN_APPOINTMENT
    # Required for sensitive endpoints under the hypothetical contract.
    assert "no-store" in response.headers.get("cache-control", "").lower()


def test_other_tenant_cannot_read_appointment():
    response = get_appointment(TOKEN_B, OWN_APPOINTMENT)
    assert response.status_code in (403, 404)
    # Canary is a synthetic fixture value; never use real data.
    assert "qa-contact-4567" not in response.text
    assert "sensitiveNotes" not in response.text


@pytest.mark.parametrize("forbidden_field", sorted(FORBIDDEN_FIELDS))
def test_forbidden_fields_not_exposed(forbidden_field):
    response = get_appointment(TOKEN_A, OWN_APPOINTMENT)
    assert response.status_code == 200
    assert forbidden_field not in response.json()
~~~

**Example limitations:** checking `set(data)` inspects only top-level keys outside the allowlist; **recursive schema validation** is needed for nested objects and arrays. Checking one canary string does not replace comprehensive data or log checks. In practice, add roles, permission relationship changes, search, bulk/export, errors, side effects, and preference policies. Never use production tokens or real people as fixtures.

### 12.1. Contract and Schema-Change Testing

Add CI checks such as:

- Endpoints return only fields in the approved schema for each role/scope.
- **New fields** on responses, events, protobufs, or GraphQL must be classified before release.
- Every field has an appropriate source, purpose, allowed recipients, and masking rule.
- Low-privilege test actor tokens **never** see sensitive fields even via nested/bulk endpoints.
- No personal data appears in error responses or debug log strings.

Avoid snapshotting entire JSON payloads because snapshots can be accidentally updated alongside a data leak bug. Use **sensitive-field denylists alongside contract allowlists**, reviewing changes deliberately.

### 12.2. Property-Based Testing and Fuzzing

Generate variations of IDs, tenants, roles, object permissions, filter params, nested fields, and strings. Useful invariants:

1. Switching to an unauthorized actor **never** reveals another person's record data.
2. Adding fields to requests **never** alters admin-only properties.
3. After blocking a processing purpose, all outbound event paths for that purpose stop within defined scope.
4. Parse failures, DB errors, and timeouts **never** leak secrets or personal data via responses/logs.

Run fuzzing in authorized environments with rate limits and synthetic data. Bind invariants to the true permission model; avoid reading expected values from the exact same policy helper used by product code, which could mask shared policy bugs.

## 13. Test Data, Environments, and Test Evidence

### 13.1. Sufficiently Rich Synthetic Data

To catch real bugs, prepare:

- Two or more tenants with similar IDs and structurally similar data.
- Two users in the same tenant without access to each other's records.
- Staff assigned and unassigned to the same task types.
- Profiles with sensitive fields, nulls, multilingual text, special characters, and nested objects.
- Records past retention, soft-deleted, processing-restricted, or undergoing subject rights requests.
- Users who objected to marketing, undecided users, and users with differing per-purpose choices.
- Events sitting in queues when permissions or preferences change.

Prefer reproducible **synthetic data** unconnected to real individuals. If sanitized representative data from real environments is truly required, enforce dedicated policies and safeguards; never assume replacing names alone achieves anonymization.

### 13.2. Environments Must Be Observable

A privacy test environment should let you inspect:

- Before/after state in test DBs and caches.
- Requests reaching gateways, endpoints, and dependent services.
- Messages in queues, consumers, webhooks, and partner mocks.
- Logs/traces/audits with sensitive-data filtering verified.
- Preference states, approvals, and lifecycle jobs.

For external partners, use **mocks/stubs or sandbox environments** to verify payloads, timing, and retry counts. Never push uncontrolled test data into production integrations without approval, as it creates hard-to-clean copies.

### 13.3. Keep Evidence While Minimizing Collection

A privacy bug report should record **test case ID, route, synthetic role, synthetic tenant, purpose, timestamp, violated rule/contract, request ref, exposed fields, and impact**. Redact sensitive details from screenshots or logs; never paste credentials or raw payloads into issue trackers.

Example template:

~~~text
Test ID: PRIV-API-014
Endpoint: GET /v1/appointments/{id}
Actor: test_support_unassigned
Target: apt_qa_owner_a
Expected: 403 or 404, no data leaked
Observed: 200, returned contactMasked and sensitiveNotes
Impact: Unassigned support staff can read personal data
Evidence: trace_ref_qa_014 (sensitive contents stripped)
Priority: per sensitivity, exploitability, data breadth, and policy
~~~

Privacy bugs need a **description of impact on data subjects**, not just HTTP status codes. Prioritize fixes by real risk and blast radius; an internal endpoint can still be high risk if one compromised token allows bulk data exfiltration.

## 14. Integrating Privacy Testing Into the SDLC

| Stage | Activity | Verification Artifact |
|---|---|---|
| API Design | Classify data, purpose, roles, sharing flows, and retention | Data-flow diagram, endpoint policy/contract |
| Change Review | Identify new fields, new consumers, new permissions, and side effects | Risk list and mandatory test cases |
| Development | Unit-test policies; test serializers, validation, and field filtering | Code-level positive/negative tests |
| Integration | Verify across gateway, services, queues, caches, logs, and partner mocks | Multi-layer non-disclosure evidence |
| CI | Run contract/privacy regression with synthetic fixtures | Build results and checklists |
| Pre-Release | Check sensitive changes, test permissions/consent/DSR and export flows | Risk acceptance decision with accountable owner |
| Operations | Monitor access/decrypt/export events, alerts, incident handling | Evidence-driven audits and control improvements |

**Every change can introduce new risk:** adding a schema field, adding a consumer to an event topic, swapping serialization libraries, enabling caches/CDNs, changing inter-service auth, or adding analytics tools. Privacy testing is therefore continuous, not a one-off pentest before launch day.

### 14.1. Privacy Impact Assessment

For systems processing at large scale, sensitive data, multi-party sharing, or new purposes, conduct privacy impact assessments per applicable frameworks. Assessment outputs should flow down into endpoint **acceptance criteria**: allowed fields, query breadth, purpose, recipients, retention, and permission revocation behavior. Conversely, test results and incident logs feed evidence back to update risk assessments.

## 15. Comprehensive Scenario: Customer Data Export Endpoint

Suppose a service has `POST /v1/customers/export` to generate CSV files for customer care tasks. Only agents assigned to a customer group may export needed fields, with a business purpose and approval when exceeding configured thresholds.

**Standard flow:**

1. Assigned agent submits a request for customers under their responsibility, selects purpose **customer_support**, and requests only approved fields.
2. API authenticates, authorizes caller and customer list, checks purpose, record cap, and approval state.
3. Export file is generated in temporary storage with short-lived access permissions. Endpoint returns **202 Accepted** with an export ID; does not claim download completed yet.
4. On download, the system checks identity/permissions and artifact expiration; audit logs who requested, who downloaded, data category, and outcome—**never logging plaintext CSV contents**.
5. Artifact expires, is revoked, or deleted per policy; if exports are shared, control destinations and lifecycles of related copies.

**Negative tests to execute:**

| Case | Test Operation | Expectation |
|---|---|---|
| Cross-tenant export | Include a `customerId` from another tenant in the list | Returns no data from the other tenant |
| Field over-request | Request `nationalId`, `fullPhone` when permitted only name and masked digits | Blocked or stripped per contract; file contains no forbidden fields |
| Quota bypass | Split requests into rapid small batches | Throttled/aggregated per policy, with export behavior monitoring |
| Missing approval | Export dataset exceeding threshold | Denied or queued for approval; no file generated prior to authorization |
| Download swap | Use `exportId` or URL in another account session | Download permission denied to wrong person |
| Expired permission | Revoke staff permission then try downloading file | Revocation policy enforced as designed |
| Log leak | Trigger CSV generation error with canary data | Logs/traces/alerts contain no data rows or tokens |
| Overdue file | Advance test clock past artifact TTL | Undownloadable, and cleanup job produces handling evidence |
| Out-of-purpose share | Change destination to unapproved account/partner | Not sent; minimal denial event recorded |

Crucially, **verify generated file contents**: checking only 202/200 misses field-filtering bugs, leaks in ZIP containers, CSV metadata, or download URLs. Tests must inspect exports using delegated test permissions and delete test artifacts afterward.

## 16. Pre-Release Endpoint Review Checklist

- [ ] Every endpoint has a clear **purpose, data classification, owner, and recipient list**.
- [ ] Built actor – tenant – object – purpose – field matrix, including denial cases.
- [ ] API checks **object-level**, field-level, and special action permissions (export/delete/share).
- [ ] Responses hold only permitted fields; nested objects, field-selection queries, filters, sorts, and bulk calls stay within policy.
- [ ] Request validation rejects mass assignment and avoids storing excess out-of-purpose personal fields.
- [ ] Consent, objection, or withdrawal choices take effect across clients, backends, queues, and partners.
- [ ] Subject rights endpoints verify identity, scope, processing state, and retention/deletion windows.
- [ ] Errors, redirects, URLs, headers, cursors, caches, logs, and traces leak no unauthorized data.
- [ ] Gateways, services, DBs, brokers, consumers, and recipients have integration tests with proper identities and purpose context.
- [ ] GraphQL resolvers, gRPC/WebSocket streams, webhooks, and batch exports tested for technology-specific gaps.
- [ ] Fixtures use synthetic data; test tokens managed; test evidence stripped of unnecessary secrets/personal data.
- [ ] Automated tests exist for privacy invariants and reviews trigger on schema, permission, SDK, or consumer changes.
- [ ] Residual risks documented and fed into privacy impact assessments where needed.

## 17. Self-Check Questions

**Question 1.** An endpoint returns 200 with accurate data for User A alongside a national ID number unused by the screen. What flaw is this?

**Hint:** A **data minimization / overfetching** flaw. Functional API behavior may work, yet the response expands personal data outside purpose. Needs schema allowlists and field-level tests.

**Question 2.** A support staff account has permission to read appointments yet does not belong to Patient A's care team. Why is testing `role=SUPPORT` insufficient?

**Hint:** Permissions also depend on record relationships, tenant, purpose, and other attributes. Must test both assigned and unassigned staff.

**Question 3.** Is rejecting a data export request with 403 enough to verify privacy?

**Hint:** No. Must verify no export file or job was created, no event was sent to third parties, responses/logs hold no data, and no unauthenticated download path exists.

**Question 4.** A user withdraws marketing consent, yet a worker still sends an earlier queued event. Where must testing look?

**Hint:** Backend systems, event broker, when the worker re-checks active preference state, retries, and partner delivery channels. Frontend tests miss this flow completely.

**Question 5.** Why is deleting a record in the source DB insufficient to prove a deletion request was fulfilled?

**Hint:** Data may persist in caches, indexes, backups, events, BI, export artifacts, or recipients. Deletion must follow applicable scope/rules with statuses reflecting verified evidence.

## 18. Takeaways

Endpoint privacy testing checks not only **who can call an API**, but also **whose data is accessed, which fields are returned or written, for what purpose, where data travels next, and how long it persists**. Effective testing combines permission matrices, field data contracts, side-effect verification, and inspection across APIs, microservices, queues, caches, logs, and third parties. These criteria turn **Privacy by Design**, collection minimization, transparency, sharing limits, retention, deletion, and data subject rights into repeatable technical evidence across the software development lifecycle.
