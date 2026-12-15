# Building a User Profile API

An e-commerce application needs an API for users to view and update their profiles, manage shipping addresses, download a copy of their data, and request account deletion. The initial version had only a `GET /users/{id}` endpoint returning the entire database record. The app sent `userId` in the request body, support staff could pass any ID, and internal fields like anti-fraud notes accidentally appeared in responses. The API worked, but that design could expose other people's data and process data beyond necessary purposes.

This exercise guides building a user profile API using **Privacy by Design**. The focus is on turning privacy requirements into API contracts, enforcing object- and field-level authorization, ensuring purpose transparency, managing preferences, supporting data subject rights, limiting retention, and producing operational evidence. The API is only part of the processing system; the UI, backend, logs, caches, queues, and processors must all follow the same policy.

In the **Scenario Exercises** chapter of the **Data Protection and Privacy** module, this scenario uses a user profile to practice privacy protection principles across the personal data lifecycle: purpose specification, collection minimization, transparent notice, sharing management, retention, deletion, and impact assessment. Endpoints, schemas, and status codes in this lesson are **illustrative designs** and must be adapted to the organization's architecture and applicable regulations.

Upon completion, learners will be able to:

1. Translate business and privacy requirements into functional, data, and security requirements.
2. Design endpoints, request/response schemas, and authentication/authorization flows.
3. Restrict data fields by purpose, role, and per-object permissions.
4. Design APIs for access, update, data export, and deletion requests under controlled workflows.
5. Test for data exposure, cross-tenant/cross-user access, purpose misuse, excessive logging, and incomplete deletion.

## 1. Define Requirements Before Designing Endpoints

Do not start with "how many APIs do we need?" Define **who uses which data, for what purpose, under what conditions, and what evidence proves access authorization**.

### Business Requirements

- Authenticated users can view their own basic profile information.
- Users can edit permitted fields, such as display name, language, and time zone.
- Users can manage shipping addresses via a dedicated function.
- Users can view and change communication/marketing preferences where applicable.
- Users can submit data access or deletion requests and track their status.
- Support staff can access the necessary scope when assigned a valid task, with controls and logging.
- Internal services receive only the fields required for their task; do not fetch the entire profile out of convenience.

### Privacy Requirements

| Topic | Design Requirement |
|---|---|
| Purpose | Every read, edit, share, or export activity has a specific purpose and owner. |
| Minimization | Return only necessary fields; do not include internal data in user responses. |
| Processing conditions | Identify bases/conditions under applicable law; do not default every operation to consent. |
| Transparency | Users receive explanations of data, purposes, and choices at the appropriate time. |
| Subject rights | Provide workflows to intake, verify, process, and respond to requests per regulations. |
| Sharing | Control consumers, vendors, data fields, and receiving purposes. |
| Retention/deletion | Define retention limits and valid exceptions; trace downstream copies. |
| Accountability | Maintain policy versions, approvers, access evidence, and change history. |

### Privacy-Supporting Security Requirements

- Authenticate via appropriate mechanisms; do not trust client-supplied `userId`.
- Enforce object-level and field-level authorization; broad scopes are insufficient to read any profile.
- Apply rate limiting, ID enumeration prevention, and bulk-access controls.
- Protect data in transit, at rest, and in replicas.
- Do not log full requests/responses containing personal data by default.
- Error responses must not disclose profile details or confirm account existence to unauthorized callers.
- Sensitive operations require step-up verification or separate workflows.

## 2. Data Mapping and Profile Field Classification

User profiles typically hold multiple types of information with different purposes and sensitivity levels. They should not all be returned in a single endpoint.

| Field Group | Examples | Typical Purpose | Design Direction |
|---|---|---|---|
| Account identifiers | userId, account status | Link profile to account | Internal ID; never use as an authentication secret. |
| Display information | Display name, avatar | In-app display | Return only when the screen needs it; control public sharing. |
| Contact | Email, phone number | Communication and account protection | Mask when full display is unnecessary; use a verified change flow. |
| Address | Shipping address | Order fulfillment | Separate API; only consumers needing delivery receive it. |
| Preferences | Language, time zone, communication channels | Deliver appropriate functionality | Separate service preferences from marketing choices. |
| Transactions | Order history, invoices | History and business obligations | Separate from basic profile; dedicated retention. |
| Internal data | Support notes, anti-fraud labels | Support and system protection | Exclude from standard profile APIs. |
| Technical data | IP, session ID, push token | Operations and security | Store in appropriate systems with restricted access/retention. |

One field may serve multiple purposes. Email can be used for login, receipts, and marketing. These activities must be managed separately to verify processing conditions, choices, recipients, and retention. Do not apply a generic label like "customer management" to all of them.

### Data Flow Diagram

```mermaid
flowchart LR
    U[User] --> A[Application]
    A --> G[API Gateway]
    G --> P[Authentication / Policy]
    P --> S[Profile Service]
    S --> D[(Profile Store)]
    S --> R[Preference Service]
    S --> Q[Rights Request Service]
    S --> L[Audit Metadata]
    S --> V[Vendor / Downstream]
    Q --> X[Deletion / Export Workflow]
    X --> D
    X --> V
```

This diagram is high-level. During implementation, build data lineage for caches, queues, search indexes, data warehouses, exports, and subprocessors. Without knowing where data flows, the API cannot reliably fulfill rights or deletion requests.

## 3. Resource- and Purpose-Driven API Design

Split resources by function and data category rather than using one endpoint to return everything. Examples:

| Method and Path | Purpose | Permission Checks |
|---|---|---|
| `GET /v1/me/profile` | View current account's basic profile | Valid session; subject bound to principal. |
| `PATCH /v1/me/profile` | Update permitted profile fields | Account owner; field allowlist; validation. |
| `GET /v1/me/contact` | View contact information | Account owner; mask based on context. |
| `POST /v1/me/contact-change-requests` | Request email/phone change | Step-up verification; do not apply until workflow completes. |
| `GET /v1/me/preferences` | View communication preferences | Account owner; separate service/marketing. |
| `PATCH /v1/me/preferences` | Update valid choices | Verify purpose, state, and validity. |
| `GET /v1/me/addresses` | View own addresses | Account owner; only fields needed for the function. |
| `POST /v1/me/privacy-requests` | Submit data rights request | Authentication, request type, duplicate prevention. |
| `GET /v1/me/privacy-requests/{requestId}` | Track own request | Verify ownership on the exact request. |
| `GET /v1/me/data-export-jobs/{jobId}` | Track data export job | Requester; expiring and controlled download link. |

### Why Use `/me`?

The backend resolves `/me` from the authenticated identity, such as the `sub` claim in an access token, mapping it to the current account. Clients cannot select another person by passing an arbitrary `userId`. This reduces incorrect ID usage errors, but **does not replace authorization** on child resources or downstream services.

For admin/support APIs using `/users/{userId}`, verify the role, support purpose, authorized relationship with the subject, field scope, and access conditions. Successful login does not mean staff can view every profile.

## 4. Authentication, Authorization, and Object-Level Checks

Three concepts must be distinguished:

- **Authentication:** identifying who the calling user or service is.
- **Authorization:** deciding which actions a principal is allowed to perform.
- **Object-level authorization:** checking whether the principal has rights on the exact requested record/resource.

An access token with scope `profile.read` does not mean the caller can read any `userId`'s profile. The backend extracts the subject from the verified token and checks the relationship with the object.

### Illustrative Policy

```yaml
policy_id: profile.read.self
action: read
resource: user_profile
subject_binding: authenticated_principal.sub
object_binding: profile.account_id
condition:
  - subject_binding == object_binding
field_allowlist:
  - display_name
  - preferred_language
  - timezone
  - masked_contact_status
purpose: provide_account_profile_view
decision: allow_or_deny
```

For support staff, the policy may simultaneously require:

1. Staff authenticated with an appropriate corporate account.
2. A valid ticket or task linked to the customer.
3. Access valid only for the needed duration and field group.
4. Sensitive fields masked or requiring separate verification/approval.
5. Access recorded with metadata and reviewable.

Do not use a single `isAdmin` flag to bypass all checks. Administrative privileges must be segregated, approved, time-bound, and monitored.

```mermaid
flowchart TD
    A[Request] --> B[Authenticate token/session]
    B --> C{Valid principal?}
    C -- No --> X[401 Unauthorized]
    C -- Yes --> D[Extract subject from trusted identity]
    D --> E[Check action + object + purpose]
    E --> F{Permitted?}
    F -- No --> Y[403 or non-disclosing response]
    F -- Yes --> G[Select fields per allowlist]
    G --> H[Return minimal data]
    H --> I[Audit metadata]
```

## 5. Request/Response Design with Data Minimization

### Basic Profile Response

Never return the entire database entity. Build a dedicated response DTO:

```json
{
  "id": "usr_7f31a9",
  "displayName": "Nguyen A",
  "preferredLanguage": "vi",
  "timeZone": "Asia/Ho_Chi_Minh",
  "contact": {
    "emailMasked": "n***@example.test",
    "emailVerified": true,
    "phoneMasked": "*** *** 4821",
    "phoneVerified": true
  },
  "updatedAt": "2026-11-30T02:00:00Z"
}
```

Data is synthetic. One screen may only need `displayName` and `preferredLanguage`; contact details do not always need to be returned. The backend selects fields per endpoint and permissions. Do not let clients request sensitive fields arbitrarily via `include=all`.

### Update Request

```json
{
  "displayName": "Nguyen An",
  "preferredLanguage": "vi",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

The API accepts only an allowlist. Fields such as `userId`, `role`, `isAdmin`, `riskScore`, `supportNotes`, `createdAt`, `emailVerified`, and `deletionStatus` must not be updatable via the standard profile endpoint. Use separate DTOs for email/phone verification and dedicated administrative workflows.

### Validation Rules

- Enforce size and format limits; normalize strings per policy.
- Do not allow unnecessary free-text data into the profile.
- Handle Unicode and display characters safely; avoid truncation that alters meaning.
- Do not infer date of birth, gender, health, or sensitive attributes from other fields.
- Check whether fields are permitted to change in the current account state.
- Return field-level errors without echoing sensitive submitted values in the body.

## 6. Illustrative OpenAPI Spec for Profile Endpoint

The abbreviated specification below describes an API using the current identity. This is a design example; add schemas, versioning, security schemes, shared responses, and error conventions per organizational standards.

```yaml
openapi: 3.1.0
info:
  title: Privacy-aware User Profile API
  version: 1.0.0
paths:
  /v1/me/profile:
    get:
      operationId: getMyProfile
      summary: Read the authenticated user's basic profile
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Minimal profile for the current subject
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProfileView'
        '401':
          description: Authentication required
        '403':
          description: Access is not permitted
    patch:
      operationId: updateMyProfile
      summary: Update permitted profile fields
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ProfileUpdate'
      responses:
        '200':
          description: Updated profile view
        '400':
          description: Invalid or disallowed field
        '401':
          description: Authentication required
        '403':
          description: Access is not permitted
        '409':
          description: State conflict
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    ProfileView:
      type: object
      additionalProperties: false
      required: [id, displayName, preferredLanguage]
      properties:
        id:
          type: string
        displayName:
          type: string
          maxLength: 80
        preferredLanguage:
          type: string
          maxLength: 12
        timeZone:
          type: string
          maxLength: 64
    ProfileUpdate:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        displayName:
          type: string
          minLength: 1
          maxLength: 80
        preferredLanguage:
          type: string
          maxLength: 12
        timeZone:
          type: string
          maxLength: 64
```

`additionalProperties: false` helps reject fields outside the schema at the validation layer. However, an allowlist is still needed at the domain/service layer; never bind requests directly to entities or persistence objects.

## 7. Separate Profile APIs from Preferences and Purposes

Account profiles and privacy choices are related but should not be arbitrarily merged. Email needed for transactions differs from using email for marketing. Operating system notification permissions also differ from statutory data processing conditions.

### Illustrative Preferences Response

```json
{
  "preferences": {
    "serviceNotifications": {
      "enabled": true,
      "purpose": "service_updates"
    },
    "marketingEmail": {
      "enabled": false,
      "purpose": "marketing_messages",
      "updatedAt": "2026-11-29T09:15:00Z"
    }
  },
  "noticeVersion": "privacy-notice-2026-04"
}
```

The `enabled` state is only application preference data; the backend must still determine processing conditions per purpose, validate state integrity, and enforce it across relevant systems.

When a user changes a choice:

1. Authenticate the subject and authorization to perform the action.
2. Record the new state, timestamp, source, and presented notice version when needed.
3. Update active policies; cancel pending send jobs if appropriate.
4. Sync the choice to downstream services and recipients within scope of responsibility.
5. Return a meaningful confirmation stating effective time or remaining processing.
6. Test that actual behavior matches the new choice.

Do not store fabricated consent copy or timestamps without evidence the user actually performed the corresponding action.

## 8. APIs for Exercising Data Subject Rights

APIs can intake and track requests, but access/erasure usually requires a backend workflow. Do not design a synchronous endpoint that deletes all data immediately if the system has multiple replicas, retention obligations, or needs identity verification.

### Request Intake Endpoint

```http
POST /v1/me/privacy-requests
{
  "requestType": "access",
  "scope": ["profile", "preferences"],
  "preferredResponseChannel": "secure_account"
}
```

Example erasure request:

```http
POST /v1/me/privacy-requests
{
  "requestType": "erasure",
  "scope": ["account_profile"],
  "reason": "account_closure"
}
```

The API returns a request ID without sensitive information:

```json
{
  "requestId": "prq_91d83c",
  "status": "received",
  "receivedAt": "2026-11-30T02:10:00Z",
  "nextStep": "verification_or_review"
}
```

### Workflow States

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> IdentityCheck: Verification required
    IdentityCheck --> InReview: Verification passed
    IdentityCheck --> MoreInfo: Additional info needed
    MoreInfo --> IdentityCheck
    InReview --> Approved: Eligible
    InReview --> PartiallyApproved: Exceptions/parts cannot be processed
    InReview --> Rejected: Valid rejection basis
    Approved --> Processing
    PartiallyApproved --> Processing
    Processing --> Completed
    Processing --> Failed
    Failed --> Processing: Retry / manual handling
    Completed --> [*]
    Rejected --> [*]
```

State names are illustrative. Ensure states reflect actual work, owner, reason, and timestamps; do not let users interpret `received` as meaning data has already been deleted or exported.

### Data Access/Export Workflow

1. Verify the requester and account scope.
2. Identify data categories, systems, recipients, and applicable exceptions/rights.
3. Query mapped sources; exclude other people's data and internal secrets outside disclosure scope.
4. Generate a readable, field-limited, encrypted, and expiring export package.
5. Deliver via an authenticated channel; download links must expire and be unguessable.
6. Record evidence of package generation/delivery, timestamps, approver, and error handling.

### Data Erasure Workflow

1. Verify the request, rights, and applicable retention exceptions.
2. Identify primary data, replicas, caches, search indexes, queues, reports, backups, and vendors.
3. Route the request into a workflow with an owner, deadline, and deduplication mechanism.
4. Delete, anonymize, or restrict processing per valid decisions in each system.
5. Handle replicas/consumers; ensure data does not reappear from stale pipelines.
6. Verify outcomes, record exceptions, and send an appropriate response.

**Do not conflate account closure, disabling login, and deleting all data.** Some data may need to be retained for statutory obligations or dispute resolution; exceptions must have a basis, scope, and retention period, and be restricted from unrelated uses. Specifics depend on applicable law.

## 9. Scoped Audit Log Design

Profile APIs need evidence to investigate unauthorized access, modifications, and request handling. However, logging full requests/responses can create a shadow personal data store, often with broad access and unclear retention.

### Logs Should Record Metadata

```json
{
  "eventId": "evt_72ac",
  "eventType": "profile.read",
  "actorType": "user",
  "actorRef": "pseudonymous_actor_ref",
  "subjectRef": "pseudonymous_subject_ref",
  "purposeCode": "provide_account_profile_view",
  "result": "allowed",
  "policyVersion": "profile-policy-12",
  "timestamp": "2026-11-30T02:20:00Z",
  "correlationId": "corr_5c31"
}
```

Avoid logging by default:

- Access tokens, refresh tokens, passwords, OTPs, or API keys.
- Full profile contents, addresses, ID numbers, or sensitive notes.
- Entire request bodies and response bodies.
- Uploaded files or conversation contents unnecessary for investigation.

If investigations require detailed data, use a separate evidence store, restrict access, log justification, and apply appropriate retention. Logs also need integrity controls, time synchronization, access controls, export controls, and deletion workflows.

## 10. API Errors and Preventing Information Disclosure

Error responses are part of privacy design. For example, `404 User not found` vs. `403 User exists but forbidden` can leak whether an account exists. Choose consistent responses based on your threat model and product experience.

| Scenario | Response Approach |
|---|---|
| Unauthenticated / expired session | 401; return no profile data. |
| Authenticated but unauthorized | 403 or non-disclosing response per endpoint policy. |
| Resource not found within caller's scope | 404 if it does not disclose another person's info. |
| Invalid schema / forbidden field | 400 or 422; state field/rule, never echo sensitive data. |
| Update / version conflict | 409; prompt reload or conflict handling. |
| Rate limit | 429; disclose no data, optionally provide safe retry guidance. |
| Server error | 500 with correlation ID; never return stack traces, SQL, or config. |

Do not return error messages containing PII submitted in the request. If operation confirmation is needed, return only permitted fields or a generic status.

## 11. Privacy and Security Testing for Profile APIs

Testing must go beyond verifying status codes. The goal is to prove callers can only read/edit exact authorized resources and fields, and that data rights operations actually complete in practice.

| Test Case | Action | Expected Result |
|---|---|---|
| Account owner reads own profile | User A calls `/me/profile`. | Returns only A's allowlisted DTO. |
| ID spoofing | A sends `userId=B` in query/body. | Ignored or rejected; does not return B's data. |
| Cross-object access | A calls a path containing B's ID. | Denied without valid permissions and relationship. |
| Mass assignment | A sends `role=admin`, `riskScore=0`, `emailVerified=true`. | Fields outside allowlist rejected; data unchanged. |
| Field overexposure | Try `include=internalNotes`. | Internal fields are not returned. |
| Support staff permissions | Staff without a ticket attempts to open profile. | Denied; only properly scoped access allowed. |
| Marketing preference change | Disable marketing, check jobs/queues/vendors. | Sends within scope stop per choice effective time. |
| Data export | A guesses B's `requestId`. | Cannot read B's status or export package. |
| Data erasure | Run deletion workflow in test environment. | Verify sources, replicas, consumers, and exceptions. |
| Logging | Trigger error with synthetic sensitive request data. | No tokens/full payloads in standard logs. |
| Caching | A reads profile, then B uses the same device. | B does not receive A's cached response. |
| Rate limit/enumeration | Loop requests across an ID range. | Cannot enumerate profiles in bulk; throttled/alerted. |
| Revoked token | Use expired or revoked token. | Rejected; permissions re-evaluated. |

### Negative Testing Is Mandatory

Testing "A can read A's profile" only proves the happy path. You must have tests for "A cannot read B's profile," "A cannot update role," "unassigned staff cannot read info," and "partners cannot fetch fields outside contract." This is how object-level and field-level authorization bugs are caught.

## 12. Implementation Scenario: E-Commerce Application

**Context:** the product has profiles, shipping addresses, order confirmation emails, marketing emails, support data, and analytics SDKs. The team needs to launch profile management and account deletion requests.

### Step 1 — Classify Functions

- Basic profile: display name, language, and time zone.
- Contact: email/phone; updated via separate verification workflow.
- Addresses: for order fulfillment; separate endpoints and permissions.
- Preferences: service communications and marketing separated.
- Rights requests: intake requests and track workflows.
- Internal content: support notes/risk flags excluded from standard profile endpoints.

### Step 2 — Define Permissions

Users access via `/me`; the backend extracts `sub` from the verified token. Support staff use a dedicated internal endpoint requiring a valid ticket, field limits, time-bound permissions, and audit metadata. Delivery services receive only the order's shipping address, not the entire profile.

### Step 3 — Implement Endpoints

The team creates clear DTOs, schemas with `additionalProperties: false`, field allowlists, policy versions, and consistent error responses. Each request carries a trusted internal purpose code; clients cannot self-declare purposes to bypass permissions.

### Step 4 — Execute Rights and Retention

Deletion requests enter the workflow. The team maps the CRM, order database, analytics, email provider, caches, and backups; identifies data required under valid obligations and limits purposes for exceptions. Users track status and receive a response once the workflow completes or notes parts that cannot be processed.

### Step 5 — Pre-Release Testing

Test cross-access, mass assignment, internal fields, expired tokens, marketing choices, data export, downstream deletion, and logs. Run tests with synthetic data, recording the build version and evidence.

### Step 6 — Go/No-Go

Release only when critical controls pass, open findings have appropriate assessment and approval, notices match actual behavior, ops teams have alert ownership, and rights workflows function. If an endpoint is found to allow cross-profile reads, handle it through incident/remediation workflows rather than deferring to the next sprint just for a release schedule.

## 13. Recording Design Decisions and Evidence

To keep the API maintainable and auditable, store decision records for key choices:

| Decision | Content to Record |
|---|---|
| Subject identity | Which claim is the identity source; account ID mapping; handling merged/closed accounts. |
| Field allowlist | Returned/editable fields, endpoints, rationale, and owner. |
| Purpose mapping | Purpose per use unit, processing conditions, recipients, and version. |
| Authorization | Role/object/field policies, staff/partner cases, and negative tests. |
| Notice & preferences | Copy, version, timing, storage, and choice enforcement. |
| Retention | Systems, replicas, retention periods, exceptions, and deletion verification. |
| Audit logging | Logged metadata, read access, integrity, and retention period. |
| Vendor integration | Data sent, purpose, config, contracts, subprocessors, and offboarding evidence. |
| Risk acceptance | Residual risk, rationale, authorized approver, review date, and guardrails. |

Decisions should have an ID, date, API/policy version, approver, and links to evidence. Do not put real personal data into decision records when metadata suffices.

## 14. Pre-Release Profile API Checklist

- [ ] Defined purposes and owners for every data usage activity.
- [ ] Built a data map covering APIs, databases, caches, queues, analytics, exports, and vendors.
- [ ] Endpoints split by resource/purpose; never returning full entities.
- [ ] Identity sourced from trusted authentication; client-declared `userId` is never trusted.
- [ ] Object- and field-level authorization checks implemented; cross-access tests denied.
- [ ] Requests accept only allowlists; protected against mass assignment and internal field overwrites.
- [ ] Minimal responses; sensitive fields masked or moved to separate endpoints/workflows.
- [ ] Processing conditions, notices, preferences, and consent (if applicable) clearly distinguished.
- [ ] Access/export/deletion requests have verification workflows, statuses, owners, and downstream processing.
- [ ] Retention and retention exceptions defined; data not recovered or retained out of control.
- [ ] Logs contain only necessary metadata; no tokens, passwords, or sensitive payloads.
- [ ] Caches, rate limits, error messages, and API gateway assessed against the threat model.
- [ ] Vendors receive only necessary data; contracts/configs and deletion workflows reviewed.
- [ ] PIA/DPIA or risk review considered when data, scale, and impact warrant it.
- [ ] Happy path, negative, permission, and deletion tests exist; evidence is traceable.
- [ ] Notices and API behavior reconciled; support channels and post-release monitoring ready.

### Self-Check Questions

1. Why isn't `/users/{userId}` secure enough simply because it requires a bearer token?
2. Which risks does `/me` reduce, and which authorization checks remain mandatory?
3. Why should email used for receipts and email used for marketing be managed as separate activities?
4. Which fields should not be updatable via the basic profile endpoint?
5. Why does a `received` status on a deletion request not mean data has been deleted?
6. What evidence should audit logs retain, and what types of data should they avoid logging?
7. When does an API need object-level authorization rather than role-only checks?
8. Why is deleting a record in the primary database insufficient to declare a deletion request complete?

**The user profile API is a critical boundary between individuals and data processing systems.** Good design starts with clear purposes and data units, derives identity from a trusted source, enforces object- and field-level permissions, returns minimal data, provides mechanisms to exercise rights, and controls replicas. When notices, configurations, logs, operational workflows, and API behavior align, privacy becomes a testable and maintainable property throughout the product lifecycle.
