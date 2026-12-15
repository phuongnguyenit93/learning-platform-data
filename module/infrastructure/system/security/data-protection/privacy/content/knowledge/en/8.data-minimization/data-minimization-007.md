# Data Minimization in API Requests

When a learner clicks **"Save progress"**, the app might send an API request containing only the lesson ID and current position. Yet an uncontrolled implementation sends name, email, date of birth, IP address, location, device info, and the learner profile. The server may ignore most of those fields, yet the data **was already transmitted and may be processed, logged, copied, or forwarded**.

**Data minimization** in API requests means designing requests to collect and transmit only **data that is adequate, relevant, and genuinely necessary** for the defined processing purpose. This lesson belongs to the **Data Minimization** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Its content connects API design to privacy responsibilities across the entire personal data lifecycle: purpose limitation, transparency, data subject rights, *Privacy by Design*, sharing controls, retention, deletion, and impact assessments.

The goal is not to starve the API of information it needs to function. The goal is **a request that is just sufficient to perform the operation, while limiting personal data from entering systems that have no need to receive it**.

## 1. Learning Objectives

After this lesson, you can:

1. Identify personal data across every part of a request: **URL path, query, headers, cookies, body, attachments, and metadata**.
2. Distinguish data needed to execute a business purpose from data transmitted out of convenience, structure reuse, or future analytics wishes.
3. Design API contracts with explicit input field lists, preferring **server-side resolution from authentication context** when appropriate.
4. Enforce schema validation, field allowlists, granularity limits, size/frequency caps, and handling rules for excess fields.
5. Control copies of request data across API gateways, logs, traces, error messages, retry queues, vendors, and test environments.
6. Analyze an over-collecting request and convert it into a verifiable minimal design.

## 2. Why Are API Requests a Critical Control Point?

An API request is the boundary between applications, infrastructure, and processing services. Data sent in a request can traverse **browser or mobile app → network → gateway → service → queue → log → storage or third parties**. Each hop carries different access settings, retention durations, and risks.

~~~mermaid
flowchart LR
    A["Client: form, app, SDK"] --> B["API Gateway / Proxy"]
    B --> C["API service"]
    C --> D["Business storage"]
    C --> E["Queue / downstream service"]
    B -.-> F["Access log / observability"]
    C -.-> F
    E -.-> F
    G["Minimization controls"] -.-> A
    G -.-> B
    G -.-> C
    G -.-> E
~~~

Even when an excess field **is not written to the primary database**, it can still appear in request tracing, WAF audits, error messages, diagnostic records, or requests placed into retry queues. Therefore, dropping fields only at the final step inside a service is insufficient.

### 2.1. Distinguishing Purpose from Convenience

Suppose an API has the purpose **"save lesson completion status for the logged-in account"**:

| Data Item | Needed in Request? | Reason |
|---|---|---|
| Lesson ID | Usually needed | Identifies which lesson to save. |
| Completion status | Usually needed | Identifies the state change to record. |
| Client-supplied learner ID | May not be needed | Backend can derive it from the authenticated login session. |
| Full name, email | Not needed for this purpose in typical designs | Display or contact info does not participate in recording status. |
| GPS location | Not needed if feature is not location-based | Having device location permission available creates no collection need. |
| Every mouse click in lesson | Not needed if saving only final status | Behavioral data finer than the stated purpose. |
| UI language | Only if logic truly needs it | Do not pass all profile attributes in every request by default. |

This is an illustrative assessment. Workflows with different business requirements or legal obligations must be analyzed separately; **there is no universal minimum field set for every API**.

## 3. Six Places Where a Request Can Carry Personal Data

### 3.1. URL Path

URLs often enter access logs, monitoring tools, browser history, screenshots, network dashboards, or analytics systems. Therefore, avoid putting high-sensitivity personal data into paths.

Example to reconsider:

~~~http
GET /v1/users/learner@example.invalid/progress HTTP/1.1
Host: api.example.invalid
~~~

A corresponding design can use an endpoint fetching progress for the current account:

~~~http
GET /v1/me/progress HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <access-token>
~~~

The token in the example is a **placeholder value, not a real secret**. The backend identifies the subject from verified authentication credentials and returns only data within permitted scope. If business logic requires querying another account, an appropriate internal identifier and authorization checks can be used; internal IDs **can still be personal data** when linkable to a specific person.

### 3.2. Query String

Query parameters routinely appear in URLs and many log types. Avoid placing tokens, emails, national IDs, private response text, or sensitive data into query strings.

~~~http
GET /v1/search?email=learner@example.invalid&phone=0123456789 HTTP/1.1
Host: api.example.invalid
~~~

If a search feature genuinely needs to process identifying info, re-assess **purpose, access control, precision, transport protection, and logging**. Moving data into a request body reduces certain URL leakage paths, yet does not make data inherently safe or valid; bodies can still be logged or forwarded.

### 3.3. HTTP Headers, Cookies, and Credentials

Headers can carry access tokens, session cookies, client info, device identifiers, and values auto-added by SDKs. Tokens or cookies are typically **security secrets** and can also link to a specific person or usage session.

Items to verify:

- Send credentials only to the intended service and scope.
- Do not forward `Authorization`, `Cookie`, or device-identifier headers to recipients that do not need them.
- Audit whether SDKs, proxies, and middleware auto-inject identifiers or profile attributes into every request.
- Do not log raw tokens, cookies, or sensitive headers in logs or error messages.
- Limit claims inside tokens to what receiving services need; avoid embedding the full personal profile in a token merely for reading convenience.

**Note:** a JWT packed with user claims can still expose information to any service or component able to decode that token. Signing a token does not mean its contents are encrypted or readable only by the intended recipient.

### 3.4. JSON, Form Body, and Event Payloads

This is where excess data commonly appears because the client sends **the screen's entire object** rather than an operation-specific structure.

Unminimized example:

~~~json
{
  "action": "save_progress",
  "lesson_id": "PRIVACY-007",
  "progress_percent": 65,
  "learner": {
    "id": "L-481",
    "full_name": "Simulated Learner",
    "email": "learner481@example.invalid",
    "birth_date": "1990-01-01",
    "home_address": "Hypothetical Address",
    "department": "Training"
  },
  "device": {
    "device_id": "DEVICE-481",
    "latitude": 10.8,
    "longitude": 106.7
  },
  "recent_clicks": ["play", "pause", "seek"]
}
~~~

For the stated purpose, this can be reduced to:

~~~http
PATCH /v1/me/lessons/PRIVACY-007/progress HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "progress_percent": 65
}
~~~

The server associates the request with the authenticated learner, enforces access permissions, and updates only the corresponding progress field. Progress values must be range-validated, e.g., 0 to 100. When a specific design requires another status or timestamp, justify why the extra field is needed.

### 3.5. Attachments and Multipart Requests

APIs accepting images, PDFs, spreadsheets, or audio can ingest personal data **within file contents and metadata**. A bug screenshot may contain names or third-party details, a spreadsheet may hold hidden sheets, and a photo may carry location metadata.

Minimization measures include: guiding users to send only the relevant image region, cropping/redacting unrelated data; accepting only file types needed for the task; capping file sizes; restricting access; stripping metadata where appropriate; and setting retention and protecting file stores. Automated detection tools can assist yet do not guarantee catching every identifying detail.

### 3.6. Metadata Generated During Transport

Request timestamps, source IPs, user agents, request IDs, route names, network addresses, and diagnostic info may be auto-recorded by infrastructure. Certain fields are needed for security, operations, or compliance; define separate purposes and retention limits rather than copying them into every analytics warehouse.

**You cannot minimize by inspecting JSON bodies alone.** Designs must account for data produced by **clients, SDKs, proxies, gateways, and observability infrastructure**.

## 4. Selecting Data by Business Purpose

### 4.1. Write Purposes as Verifiable Sentences

A good purpose answers: **what input is used to produce which outcome, for whom, and at which step?**

| Vague Description | Description That Guides Request Design |
|---|---|
| "Improve learning experience" | "Save current lesson position so the user can resume from that spot." |
| "Understand customers" | "Aggregate error counts by app version over a defined time window." |
| "Support troubleshooting" | "Receive error code and reproduction steps to identify the cause of a support ticket." |
| "Strengthen security" | "Check signs of anomalous login using evaluated necessary signals." |

In security, anti-fraud, or legal obligation scenarios, data needs may differ from simple business APIs. Those needs must be **defined separately**, with suitable processing bases, bounds, access permissions, and retention periods.

### 4.2. Checking Each Field's Necessity

For each API attribute, ask:

1. In which exact processing step is this field **directly used**?
2. Without this field, does the feature still meet requirements?
3. Can it be **reliably derived from information the backend already holds** without client transmission?
4. Can a lower-detail value be used: status instead of history, region instead of coordinates, group instead of individual?
5. Can the data be sent **only when need arises** rather than on every request?
6. Is this field copied into logs, queues, analytics warehouses, or partners?
7. Does the data belong to third parties or groups requiring heightened protection?

Document these answers in API specs so that whenever a new field is proposed, teams can test it against the defined purpose.

### 4.3. Minimizing Across Four Dimensions

| Dimension | Question | Example |
|---|---|---|
| **Field count** | Which attributes are sent? | Only `progress_percent`, not the entire learner profile. |
| **Granularity** | How precise? | Send `completed` status instead of every video seek when unneeded. |
| **Record scope** | How many people/events' data is sent? | Update only the current account's lesson, not the whole class roster. |
| **Frequency and timing** | When and how often is it sent? | Save at necessary milestones; avoid continuous telemetry without purpose. |

Sending fewer fields thousands of times a day can still build a highly detailed behavioral profile. Hence, evaluate **data volume over time**, not just single-request size.

## 5. Designing API Contracts to Curb Excess Data

### 5.1. Separate DTOs per Operation

Do not use a `UserProfile` object with dozens of fields as the request body for every API. Each operation needs its own **input type** (*request DTO*) reflecting its concrete purpose.

Example:

~~~typescript
// Illustrative data types; not complete implementation code.
type UpdateLessonProgressRequest = {
  progressPercent: number;
};

type UpdateContactPreferenceRequest = {
  receiveCourseUpdates: boolean;
};

// Avoid reusing one large UserProfile as the request
// for two completely different processing purposes.
~~~

This makes it obvious to engineering teams if someone proposes adding `birthDate`, `phone`, or `location` to the progress-saving endpoint: the new field must justify itself against the active feature.

### 5.2. Resolving Authentication Context on the Backend Where Appropriate

If the action is **"update my own progress"**, the client may not need to send `learner_id`. The server can identify the account from the authenticated session, verify permissions, and map to the record to update.

However, omitting IDs from the body does not replace authorization checks. For instructor APIs viewing other learners' progress, the backend must verify **the instructor is authorized to access that specific learner and course**. Never trust a client-supplied ID solely because it matches the expected format.

### 5.3. Allow Only Declared Fields

APIs should define explicit input schemas and rules for out-of-schema fields. Some systems reject extra fields so clients fail fast; others need version-compatibility rules. Either way, never **silently persist, forward, or use fields outside approved purposes**.

Illustrative OpenAPI example:

~~~yaml
paths:
  /v1/me/lessons/{lessonId}/progress:
    patch:
      summary: Update current learner's progress
      parameters:
        - in: path
          name: lessonId
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
                - progress_percent
              properties:
                progress_percent:
                  type: integer
                  minimum: 0
                  maximum: 100
      responses:
        "204":
          description: Updated successfully
~~~

Schemas bound structure, yet **do not verify legal bases, access permissions, or purpose on their own**. Moreover, `additionalProperties: false` must actually be enforced by the framework or runtime validator; merely writing it in docs does not guarantee server compliance.

### 5.4. Allowlist Instead of Copying Whole Objects

Example validating and picking fields inside a service:

~~~typescript
type Input = Record<string, unknown>;

function parseProgressRequest(body: Input): { progressPercent: number } {
  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "progress_percent") {
    throw new Error("Invalid request shape");
  }
  const value = body.progress_percent;
  if (!Number.isInteger(value) || (value as number) < 0 || (value as number) > 100) {
    throw new Error("Invalid progress value");
  }
  return { progressPercent: value as number };
}
~~~

This example targets **a flat JSON body already decoded and type-checked as an object by the framework**; production code also needs body-size caps, handling unusual types, authentication/authorization, error formatting, and other edge cases. The key takeaway is **explicitly selecting fields to process**, rather than passing raw client inputs straight into storage models.

### 5.5. Preventing Overposting / Mass Assignment

If a backend binds raw JSON onto internal objects, clients can inject attributes like `role`, `isAdmin`, `ownerId`, or unexpected private fields. This is both a security vulnerability and expands what the API ingests and potentially records.

Minimal API contracts combine **schema validation, writable-field allowlists, attribute/resource-level authorization, and purpose checks**. Do not treat hiding a field in the client UI as protection because clients can craft requests directly.

## 6. API Design Choices That Commonly Cause Over-Collection

### 6.1. Sending the Full Profile on Every Operation

A form may hold many attributes for display, yet an endpoint needs only one or two fields. Build payloads from operation schemas rather than `JSON.stringify(userProfile)` on the entire object.

### 6.2. "Store It Now to Analyze Later"

Adding `device_id`, location, or action history "just in case it's useful" inflates collection scope. Document the new purpose, lower-data options, retention, and processing conditions before adding.

### 6.3. Sending Identifiers at Every Layer

Client sends ID, gateway attaches email, service attaches profile, queue carries the full object, and downstream uses just one field. When designing flows, define **what each hop needs to know**—do not broadcast full context to all hops.

### 6.4. Auto-Injected Info from SDKs

Analytics or crash-reporting SDKs may send device parameters, IPs, routes, session IDs, input values, or other data. Inspect docs and live configs; capture and inspect requests prior to release. Never assume "only sends click events" from an SDK call's function name.

### 6.5. Accepting Overly Broad Files

Support APIs may allow uploading full memory dumps, spreadsheets, or tall screenshots when only an error code is needed. Provide guidance to trim content, restrict file types/sizes, and govern storage, access, and deletion.

### 6.6. GraphQL and Flexible Query APIs

GraphQL lets clients pick returned fields, yet does not automatically limit what the server accesses or what enters input variables. Enforce **allowed selectable fields**, resolver-level authorization, query depth/cost caps, and inspect variable logging. An admin-only field must never be retrievable by ordinary users merely because a client knows its name.

### 6.7. Batch and Multi-Action Requests

A batch API may transport hundreds of records for many individuals just to update a few items. Limit item counts, allowed operations, authorized callers, and required fields; verify partial error reporting does not dump entire payloads.

## 7. Minimal Requests That Remain Purposeful, Secure, and Reliable

Minimization does not mean stripping data genuinely needed for security or business integrity. For instance, a financial operation may need reference IDs, fraud-check data, or transaction evidence per applicable requirements. However, each category must have **its own purpose and bounds**, rather than becoming a blanket excuse to collect everything available.

### 7.1. Default Values and Optional Data

- **Required** fields must have clear business justification.
- **Optional** fields should be sent only when a real need exists; avoid sending `null`, empty strings, or placeholder profiles merely because the client constructs a fixed object if avoidable.
- If a value can be reliably determined server-side, consider not asking the client to resubmit it.
- Avoid stuffing unrelated data into `metadata`, `context`, `extras`, or `debug` to bypass schema checks.

### 7.2. Idempotency and Retries

Retriable requests can carry idempotency keys to avoid duplicate execution. Never use email, phone number, or national ID numbers as idempotency keys. Use random values suited to the task mechanism and lifecycle.

When requests fail, retry queues can **persist payload copies**, altering where data resides and how long it survives. Inspect fields stored in queues, access permissions, retry limits, dead-letter queues, and cleanup mechanisms.

### 7.3. Data Needed for Operations and Security

Systems may need IPs, timestamps, session IDs, or diagnostic traces. Separate operational/security purposes from product purposes, limiting granularity, access, retention, and exports. For example, attack-detection logs need not store raw request bodies containing private responses.

### 7.4. Sending Over HTTPS Is Not Enough

HTTPS protects data in transit under proper conditions. It **does not** decide whether data should be collected, nor prevent authorized servers, proxies, logs, or partners from storing excess data. Minimization must pair with encryption, access control, purpose governance, and lifecycle management.

## 8. Reducing Data in Server-Side Processing Flows

### 8.1. Hop-by-Hop Minimization

An endpoint may need certain fields to authenticate or process, yet downstream services do not necessarily need all of them. Define minimal data at **each transfer hop**:

| Component | Data Potentially Needed | What to Avoid |
|---|---|---|
| Gateway | Route, needed auth data, suitable security metadata | Logging full URLs with private info or bodies into all access logs. |
| Business service | Fields serving the operation and needed internal ID | Ingesting and storing the entire profile object. |
| Task queue | Task ID, execution attributes, bounded data | Passing raw requests and tokens if downstream does not need them. |
| Notification service | Recipient address and message content to send | Receiving full profile, behavioral history, or learning scores. |
| Analytics | Events and granularity approved for analytics purpose | Ingesting every business request field by default. |
| Observability | Error code, operation type, latency, suitable correlation ID | Logging tokens, form contents, or personal data unneeded for diagnostics. |

### 8.2. Selective Logging

Risk-prone log example:

~~~text
ERROR saveProgress failed:
requestBody={"full_name":"Simulated Learner","email":"learner481@example.invalid",
"progress_percent":65,"access_token":"<token>"}
~~~

A more targeted logging pattern:

~~~json
{
  "event": "learning_progress_update_failed",
  "route": "/v1/me/lessons/{lessonId}/progress",
  "error_code": "PROGRESS_CONFLICT",
  "correlation_id": "req-demo-7f2",
  "retryable": false
}
~~~

Correlation IDs still require proper governance if linkable to an individual or their activity. Never write raw bodies into error logs. Where investigating sensitive data is mandatory, use a dedicated diagnostic workflow with separate access control and retention.

### 8.3. Do Not Echo Excess Data in Error Responses

A `400 Bad Request` response can name the invalid field without echoing all sensitive values the user sent. Example:

~~~json
{
  "error": "INVALID_FIELD",
  "field": "progress_percent",
  "message": "Value must be an integer between 0 and 100"
}
~~~

Avoid messages like "Invalid: value you sent was [full JSON]", especially when error responses feed into client error-monitoring tools.

## 9. Data Minimization in Partner Integrations

API integrations with email, notification, payment, analytics, or AI providers move data outside direct organizational control. Evaluate data reduction **before calling recipient APIs**.

### Example: Sending a Course Completion Notification

Suppose a vendor only needs the recipient address and template ID. Unminimized request:

~~~json
{
  "email": "learner481@example.invalid",
  "full_profile": {
    "full_name": "Simulated Learner",
    "department": "Training",
    "learning_history": ["PRIVACY-001", "PRIVACY-007"],
    "last_login_ip": "192.0.2.10"
  },
  "template": "course_completed"
}
~~~

Lower-data design, if aligned with notification functionality:

~~~json
{
  "recipient": "learner481@example.invalid",
  "template_id": "course_completed",
  "template_parameters": {
    "course_label": "Privacy Course"
  }
}
~~~

Email remains personal data; dropping fields **does not waive responsibilities** to establish legal basis, vendor roles, contract terms, processing locations, retention, subject rights support, and transfer obligations where applicable.

### Pre-Transmission Checkpoints

1. Define purpose and recipient role.
2. Cross-check exact fields the partner API requires; do not append full business objects.
3. Verify whether the partner reuses data for its own purposes or transfers to subprocessors.
4. Protect auth secrets and restrict integration access scope.
5. Inspect recipient logs, error handling, retries, sandbox systems, and retention limits.
6. Establish coordination mechanisms for rectification, erasure, restriction, or offboarding.

## 10. Controlling Purpose Creep in APIs

A request serving purpose A can be expanded to serve B without anyone changing the UI. For example, a progress-saving API begins accepting `engagement_score`, `device_fingerprint`, and full interaction histories to score learners.

That signals a need for **new-purpose assessment**, not merely adding fields to a schema. Questions to clarify:

- Why is the current purpose insufficient for the need?
- Is the new data truly needed, or can less-identifying aggregate results work?
- Are affected individuals appropriately informed and given choice/rights where needed?
- Does it add inferred scores, automated decisions, or sharing with managers?
- Does it change risk levels or trigger privacy impact assessment requirements?
- Is someone accountable for updating data maps, retention, permissions, and integration contracts?

**Do not use a field's presence in another API as default justification to add it to the current API.** Purpose limitation applies per processing activity.

## 11. API Requests and Data Subject Rights

When someone requests access, rectification, deletion, or other rights under applicable law, the organization must know where their data traveled. If raw requests are copied across logs, queues, analytics, and partners, lookup and erasure grow far more complex.

Minimization helps:

- Reduce copies holding personal data.
- Reduce chances of third-party data appearing unintentionally in payloads.
- Limit data sources needing review on valid requests.
- Lower risks of retries or restores resurrecting deleted data.
- Clarify recipients and processing activities in privacy notices.

However, "storing minimal data" does not by itself complete data subject rights duties. You still need intake workflows, proportionate verification, data discovery, rights and exception handling, timely responses, and proper evidence logs.

For requests carrying **third-party data**—such as a buyer entering a recipient's delivery address—recognize the recipient may also be a data subject. Minimization design must account for individuals who did not directly submit the request.

## 12. Tying Minimization to Retention and Deletion

APIs should accept only necessary data, yet organizations still need lifecycle policies for **the fields actually received**. A single request can persist across multiple copies:

~~~mermaid
flowchart TD
    A["API request"] --> B["Processing service"]
    B --> C["Business DB"]
    B --> D["Log / trace"]
    B --> E["Retry / dead-letter queue"]
    B --> F["Vendor"]
    C --> G["Purpose ends / handle expiry"]
    D --> G
    E --> G
    F --> G
    G --> H["Delete, anonymize, or retain restricted where valid basis exists"]
~~~

Each store may need distinct retention periods or criteria based on operational, security, and legal obligations. No single day count fits every system. Specify **owner, expiry condition, deletion/anonymization method, copy scope, and verification**.

Deleting from the database does not automatically purge payloads in logs or queues. If backups cannot be edited directly in place, address access limits, backup lifecycles, and risks of deleted records reappearing after recovery.

## 13. Embedding Controls Across the API Development Lifecycle

### 13.1. During Requirements Analysis

Write the processing purpose in one sentence; identify data subjects, triggering action, candidate fields, authorized callers, and impact. Map each field to a concrete need.

### 13.2. During Contract Design

Define dedicated DTOs, explicit schemas, required/optional fields, length/count/frequency limits, rules for excess inputs, and server-side derivation options. Document security-specific fields separately if needed.

### 13.3. During Implementation

Use proper validators, resource-level authorization, strict field mapping, and avoid copying raw bodies downstream. Audit SDKs, middleware, gateways, and logs.

### 13.4. During Testing

Inspect **live requests over the network**, not solely mocks or TypeScript types. Test scenarios:

| Test Scenario | Expected Result |
|---|---|
| Valid request with only required fields | Operation succeeds. |
| Request with extra email and profile | Excess fields are neither stored nor forwarded; handled per API contract. |
| Request containing `ownerId` or `role` outside schema | Client cannot alter permissions or ownership. |
| Wrong data type or out-of-range value | Safely rejected; error message does not echo personal data. |
| Failing request triggering retry | Queues and logs do not retain excess payloads beyond need. |
| Traversing gateway and observability tools | Confirm routes, headers, and sensitive bodies are not over-logged. |
| File upload with metadata or third-party info | Guidance/limits enforced and handled per file policy. |
| Client using a new SDK | Does not auto-send extra identifiers or unlisted events. |
| Different user permissions | API neither returns nor writes another person's data without permission. |

### 13.5. During Release and Operations

Compare live payloads against schemas and purpose documentation. Enforce review gates when adding fields, endpoints, integrations, analytics features, or access rights. Detect drift and audit data lingering past retention limits.

## 14. End-to-End Scenario: Designing a Learning Progress API

### 14.1. Context

Developers built `POST /v1/learning-events`. The client sends a large object because the frontend already holds full learner and device info.

~~~json
{
  "event_type": "lesson_progress",
  "user_id": "L-481",
  "user_email": "learner481@example.invalid",
  "user_name": "Simulated Learner",
  "lesson_id": "PRIVACY-007",
  "progress_percent": 65,
  "events": [
    {"action": "play", "at": "10:00:01"},
    {"action": "pause", "at": "10:02:12"}
  ],
  "gps": {"lat": 10.8, "lon": 106.7},
  "device_fingerprint": "device-demo",
  "profile_snapshot": {"department": "Training"}
}
~~~

The business purpose is defined as **"save current study position so the learner returns to the right lesson"**.

### 14.2. Per-Field Analysis

| Field | Preliminary Decision | Reason |
|---|---|---|
| `lesson_id` | Keep in path or body | Needed to know which lesson is updated. |
| `progress_percent` | Keep, validate allowed range | Outcome that needs saving. |
| `user_id` | Omit from body if server derives from valid session | Prevents clients from manipulating target user identity. |
| `user_email`, `user_name` | Remove | Unneeded to save progress. |
| detailed `events` | Remove for this endpoint | Stated purpose does not require play/pause history. |
| `gps` | Remove | Unrelated to saving progress. |
| `device_fingerprint` | Remove from business payload | If a separate security purpose exists, assess in appropriate flow. |
| `profile_snapshot` | Remove | Does not serve updating study position. |

### 14.3. Proposed Request

~~~http
PATCH /v1/me/lessons/PRIVACY-007/progress HTTP/1.1
Host: api.example.invalid
Content-Type: application/json
Authorization: Bearer <access-token>

{"progress_percent":65}
~~~

The server validates session and lesson ownership/enrollment before updating. In this model, the request need not carry a copy of the learner profile. When building a **learning behavior analytics** feature, the product team must describe and assess the new purpose instead of appending events into the progress-saving endpoint.

### 14.4. Verification Outside the Database

To ensure the design applies in practice, check:

1. Does the live client send the exact payload, or do SDKs inject extra data?
2. Does the gateway log raw request bodies, tokens, or URLs?
3. Does the service forward raw `req.body` to queues or analytics?
4. Do retry / dead-letter queues retain requests too long?
5. Do validation errors echo emails or out-of-schema values?
6. Do QA dashboards store screenshots/logs with real learner info?
7. When a learner requests deletion, which data copies must be reviewed?

Verification outcomes must be recorded at relevant processing points. An API **returning 200/204** is a functional check, not proof that the request is minimized end-to-end.

## 15. Additional Scenarios

### A. Bug Report Form Attaching Screenshot with Colleague's Phone Number

The `POST /support/tickets` API accepts screenshots to reproduce bugs. The image also shows a chat window with someone else's phone number. Guide users to crop/redact areas outside the error before sending; if already received, restrict access and handle unneeded parts per workflow. Not all info in an uploaded file belongs to the sender.

### B. Sending Full Class Roster to Mark Attendance

An instructor wants to mark one learner complete, yet the frontend submits the entire class list. The API can accept just the target learner ID and status, then verify instructor authorization. If bulk updates are genuinely a business workflow, design a dedicated batch endpoint with bounded fields and record limits.

### C. APM Tool Capturing Request Contents on Error

Even with trimmed bodies, some support requests with private text may get captured verbatim upon exceptions. Check tool capture settings, access permissions, retention, and field redaction/removal; test both error and timeout branches.

### D. GraphQL Query Requesting Every Personal Attribute

A client displays a list of course titles, yet the query requests email, date of birth, and learning history. Restrict client field selections while enforcing schema/resolver controls and access permissions. Having one client select fewer fields is **insufficient** if another client can still request unauthorized data.

### E. Using Real User Requests as AI Test Data

Engineering wants to paste real failing requests into an AI tool to generate test cases. If requests hold personal data, examine approved tools, purpose, minimal data, vendor terms, retention, and output memorization/leak risks. Start from synthetic requests or suitably minimized versions.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Backend doesn't save extra fields, so there's no privacy issue." | Data was already transmitted and can traverse gateways, logs, queues, or other tools. |
| "Request body is always safer than query string." | Bodies appear less in URL logs yet can still be logged, forwarded, or accessed. |
| "We use HTTPS, so sending extra fields is fine." | Transport security does not establish necessity or processing purpose. |
| "Internal IDs are not personal data." | IDs can link back to specific individuals. |
| "Data is optional, so just send `null` or full objects." | Send only truly needed fields and design schemas per operation. |
| "Hiding fields in frontend prevents overposting." | Clients can craft requests directly; backend must validate schemas and enforce authorization. |
| "Signed JWTs keep claims unreadable." | Signatures provide authenticity/integrity under usage rules, not encryption of claims. |
| "Logs aid debugging, so full payloads can stay indefinitely." | Define necessary data levels, access control, retention, and copy handling. |
| "Changing names to codes makes data anonymous." | Pseudonymization can still permit linking back to people. |
| "Adding fields to the same API doesn't change purpose." | Purpose must be assessed by actual processing activity, not endpoint name. |

## 17. Self-Check Exercises

**Question 1.** A progress-saving API already has an authenticated session, yet the client still sends `full_name`, `email`, and `learner_id`. What should be assessed first?

**Hint:** Define purpose and truly needed fields; consider resolving the account server-side and dropping name/email from the body; still verify authorization.

**Question 2.** Why is moving email from query string to JSON body insufficient for privacy?

**Hint:** Email is still collected and processed, and can be logged or forwarded. Evaluate purpose, basis, necessity, rights, destinations, and retention.

**Question 3.** A valid API request has `progress_percent`, yet the client adds `role=admin`. What must the server do?

**Hint:** Never trust or map out-of-schema fields onto privilege attributes. Enforce allowlists, input validation, and server-side authorization.

**Question 4.** Why inspect error and retry branches when assessing minimization?

**Hint:** Those branches can record raw payloads, tokens, or create copies in queues, logs, and artifacts with retention differing from the primary database.

**Question 5.** A system needs only course completion rates by department. Must individual study histories be sent to an analytics partner?

**Hint:** Not by default. Compute at source and share suitable aggregates; check small-group identification risks and sharing conditions.

**Question 6.** Should all IP addresses and security logs be dropped for data minimization?

**Hint:** Not always. Clarify security/operational purposes, assess necessity, and choose proportionate detail, access control, and retention.

**Question 7.** A new API lets learners upload bug screenshots. What data can appear beyond JSON fields?

**Hint:** Image contents, third-party data, metadata, session details, headers, logs, thumbnails/previews, and intermediate storage files.

**Question 8.** When adding a new telemetry field for lesson recommendations, why not simply append it to the existing DTO?

**Hint:** Must assess the new purpose, necessity, impact, recipients, notice, rights, retention, and actual processing scope.

## 18. Minimal API Request Implementation Checklist

Before releasing or modifying an API handling personal data, confirm:

- [ ] Endpoint purpose and processing activity are specifically described.
- [ ] Each request field has a necessity justification and suitable granularity.
- [ ] Checked URL path, query, headers, cookies, body, files, and generated metadata.
- [ ] Evaluated resolving info from server context instead of resending profiles.
- [ ] Request DTOs, schemas, and field bounds are defined per operation.
- [ ] Verified allowlists, data types, lengths, counts, resource-level authorization, and out-of-schema fields.
- [ ] Raw requests are not copied to downstream services, queues, or vendors if unneeded.
- [ ] Audited logs, traces, errors, retries, dead-letter queues, CI artifacts, and SDKs.
- [ ] Evaluated security/operational fields under separate purposes and retention limits.
- [ ] Considered all affected individuals, including third parties, and related transparency/rights requirements.
- [ ] Reviewed recipients, sharing conditions, and data protections.
- [ ] Defined storage locations, retention, copies, and deletion/anonymization mechanisms.
- [ ] Evaluated purpose changes, inferences, or risks needing impact assessment when arising.
- [ ] Inspected live requests and recorded suitable evidence before enabling the feature.

Checklists support design and review; they are **not legal compliance certifications**. High-risk cases or specific obligations must be evaluated under applicable law.

## 19. Conclusion

**Data minimization in API requests begins before the client sends data.** It requires clearly defining purposes, picking only necessary fields, lowering granularity and frequency, designing strict API contracts, enforcing access control, and auditing every intermediate point that can record or forward data.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, this control connects directly to *Privacy by Design*, purpose limitation, transparency, data subject rights, sharing governance, retention, deletion, and privacy impact assessments. When requests carry fewer unjustified fields, systems hold fewer copies to protect and can explain how data is processed far more clearly.

**Before adding a field to an API, ask: "Which decision in the current task does this field serve, who genuinely needs to receive it, and what happens if we do not send it?"**
