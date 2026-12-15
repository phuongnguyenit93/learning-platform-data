# API Privacy Contract

An API can have valid JSON structure, return the correct HTTP status code, and pass all functional tests while still exposing more personal data than necessary. For example, an ordering service only needs to know whether a user wants to receive notifications by email or through the app, yet the API returns the email address, phone number, date of birth, and home address as well. That behavior may be "schema-valid," but it violates the principles of **data minimization** and **purpose limitation**.

In the **API and Microservices** chapter of the **Data Protection and Privacy** module, an *API privacy contract* is a set of **verifiable** commitments regarding what types of personal data are allowed to pass through an interface, the processing purpose, authorized actors, recipients, protection mechanisms, processing/retention periods, and responsibilities when a data subject's rights change. This concept supports implementing **Privacy by Design** at service boundaries, where data can easily be copied or reused beyond its original intent.

After this lesson, learners will be able to:

1. Distinguish between a **technical API contract**, a **privacy contract**, and related legal/organizational obligations.
2. Describe privacy details in API documentation and data flow diagrams between microservices.
3. Design endpoints, payloads, access control, and data lifecycles around specific purposes.
4. Test privacy contract enforcement during development, deployment, and API versioning changes.

## 1. What is a Privacy Contract?

A **technical API contract** typically defines paths, methods, request/response schemas, error codes, authentication, and API behavior. A **privacy contract** adds critical constraints: *for what purpose, whose data, which fields are actually needed, who may use it, to whom it may be transferred, for how long, and what must happen when permissions or purposes change?*

A privacy contract can be expressed through multiple coordinated layers:

- **Human-readable documentation:** specification of purposes, appropriate legal basis for processing, data categories, data subjects, recipients, retention periods, transparency notice requirements, and how rights are exercised.
- **Machine-readable metadata:** extension fields in OpenAPI/AsyncAPI, schema definitions, references to data catalogs, and approved policies.
- **Enforcement policies:** authorization checks by role, object, purpose, and context; field filtering; retrieval restrictions; transport and logging protection.
- **Control evidence:** contract tests, audits, authorization decision logs, change history, and accountable owners.

This is a **technical and operational contract between data processing components**; by itself, it does not replace a legal data processing agreement, privacy notice, valid consent where required, or a data protection impact assessment under applicable regulations. A clearly written specification without enforcement and monitoring mechanisms is still insufficient.

### Four Questions at Every Service Boundary

| Question | Example of a Focused Answer | Risk if Ignored |
|---|---|---|
| **Which data?** | Only `preferredChannel` and `locale`; raw email/phone number not needed. | Redundant fields exposed via responses, logs, or caches. |
| **For what purpose?** | Displaying and updating the account holder's own notification channel preference. | Another service reuses it for advertising without authorization. |
| **Who can do what?** | The account holder can read their own preference; internal services only use the portion authorized for the business workflow. | Cross-account access, over-privileged tokens or service accounts. |
| **What must happen after processing?** | Retain information only under the appropriate retention schedule; stop using it when preferences/permissions change; fulfill deletion requests according to procedure. | Copies persist in queues, caches, exports, or downstream services. |

## 2. Mandatory Components to Define

A privacy contract should cover the items below; not every API requires every data field, but every item must be **assessed and documented**, even when the conclusion is "not applicable."

| Component | Must Be Defined in the Contract | Example |
|---|---|---|
| **Owner and version** | API owning team, data owner, policy approver, specification version. | `profile-service`, `privacy-policy-v3`. |
| **Processing purpose** | Specific purpose code, supported business workflow, unacceptable use cases. | `manage_notification_preferences`, no expansion to `marketing_profiling`. |
| **Data subjects and objects** | Whose data it is, relationship between caller and subject, organization/tenant scope. | Users can only read their own preferences. |
| **Data categories and fields** | Every request, response, event, header, path/query field; sensitivity level, mandatory status. | `preferredChannel`, `locale`; do not collect date of birth. |
| **Processing basis and conditions** | Basis aligned with the purpose under applicable policy/law; when choices or consent must be checked. | Send marketing notifications only if applicable conditions are met. |
| **Access control** | Authentication, permission scopes, object-level checks, context, and service account policies. | `preferences.read` combined with account holder verification. |
| **Recipients and onward transfer** | Systems/third parties receiving data, recipient purpose, sharing and transfer conditions. | Notification service receives only information needed for delivery. |
| **Retention and deletion** | Storage purpose, duration/termination conditions, caches, logs, backups, queues, justified exceptions. | Reference organization-managed `RETENTION-PREF-01`. |
| **Security and observability** | Encryption, masking, export controls, logging rules, anomaly alerting, and traceability. | Log only correlation IDs, not personal payloads. |
| **Data subject rights** | How to exercise access, rectification, deletion, objection/consent withdrawal where applicable, and propagating requests to recipients. | Sync rectification requests to services holding copies. |
| **Error and incident handling** | Missing permissions/context, purpose violation, data delivery failure, anomalous access detection. | Reject the request; do not return data for "temporary recovery." |

**Data classification must be contextual.** A seemingly low-sensitivity `locale` or notification preference can still be linked to a specific individual. Pseudonymized or tokenized data still requires protection if it can be linked back to identify someone. Do not equate the absence of a name or email in a payload with complete anonymization.

## 3. From Business Purpose to Minimal Endpoint Design

Suppose an application needs to display a user's notification channel preference.

**Non-private design:** `GET /v1/customers/{id}` returns an aggregated profile containing name, email, phone number, address, date of birth, and preferences. The UI uses only two fields, yet all of that data has traversed the API gateway, client memory, error tracking tools, and potentially caches.

**Design with a privacy contract:** `GET /v1/me/notification-preferences` returns only `preferredChannel` and `locale`. The subject identifier is obtained from the authenticated session; it does not accept an arbitrary `customerId`, reducing cross-object access risk. If another service needs to send a notification, consider an action-oriented API such as "send a notification for this order" so a dedicated service verifies the recipient internally instead of broadcasting contact addresses to every consumer.

```http
GET /v1/me/notification-preferences HTTP/1.1
Authorization: Bearer <access_token>
Accept: application/json
```

```json
{
  "preferredChannel": "push",
  "locale": "vi-VN"
}
```

**Note:** the token in the example is an illustrative placeholder; never put real tokens into documentation or logs. Response codes, field counts, and channel options are examples; the actual contract must be agreed upon with the data owner and functional requirements.

### Attaching Metadata to OpenAPI

OpenAPI describes the HTTP interface; properties starting with `x-` are **organization-defined extensions**, not standard privacy keywords automatically enforced by OpenAPI. The abbreviated example below shows how to attach a privacy contract to an endpoint:

```yaml
openapi: 3.1.0
info:
  title: Notification Preferences API
  version: 1.0.0
paths:
  /v1/me/notification-preferences:
    get:
      operationId: getMyNotificationPreferences
      summary: Read the authenticated user's preferences
      security:
        - oauth2: [preferences.read]
      x-privacy:
        purposeCode: manage_notification_preferences
        dataSubject: authenticated_account_holder
        subjectBinding: self
        fields:
          - name: preferredChannel
            category: notification_preference
            requiredForPurpose: true
          - name: locale
            category: language_preference
            requiredForPurpose: true
        recipientPolicyRef: RECIPIENT-NOTIFY-01
        retentionPolicyRef: RETENTION-PREF-01
        processingPolicyRef: PURPOSE-PREF-01
        auditMode: metadata_only
        owner: profile-service
      responses:
        '200':
          description: Minimal preference data for the account holder
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [preferredChannel, locale]
                properties:
                  preferredChannel:
                    type: string
                    enum: [email, push, none]
                  locale:
                    type: string
                    example: vi-VN
        '401':
          description: Authentication required
        '403':
          description: Access forbidden
components:
  securitySchemes:
    oauth2:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://auth.example.test/authorize
          tokenUrl: https://auth.example.test/token
          scopes:
            preferences.read: Read own notification preferences
```

In a real product, the `x-privacy` schema, list of purpose codes, and policy references should be published in a centrally managed location. Codes like `PURPOSE-PREF-01` / `RETENTION-PREF-01` / `RECIPIENT-NOTIFY-01` are examples; final values must point to active decisions. In particular, declaring `subjectBinding: self` is **merely descriptive** until the handler code actually verifies that the returned data belongs to the caller.

### Why Declaring an OAuth Scope Alone Is Not Enough

The `preferences.read` scope states that a token has permission to read preferences; the scope **does not by itself prove** that every object the token might request belongs to that user. For an API like `/customers/{customerId}`, the server must still check subject ownership or business relationships on **each object**. Similarly, service accounts must be checked for both technical permissions and processing purpose and scope; never blindly trust a `purpose=...` parameter self-asserted by the client.

## 4. Enforcing the Privacy Contract in the Processing Flow

A processing flow should place controls where data is retrieved and used, rather than relying solely on the API gateway:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Profile Service
    participant P as Policy Service
    participant D as Data Store
    C->>G: GET /v1/me/notification-preferences
    G->>G: Verify token, rate limits
    G->>S: Authenticated identity context
    S->>P: Subject, purpose, action, context
    P-->>S: Allow/Deny and field restrictions
    alt Allowed
        S->>D: Query only required fields
        D-->>S: Minimal preferences
        S-->>C: Response matching approved schema
    else Denied
        S-->>C: 403 + non-disclosing error
    end
    S->>S: Audit decision metadata
```

In microservices implementations, clearly separate the layers of responsibility:

1. **Caller authentication**: verify credentials, signatures, expiration, and token audience; for service-to-service connections, add appropriate service authentication.
2. **Subject binding**: determine who owns the requested resource or record and whether it belongs to the caller's tenant/processing scope. Avoid trusting a client-supplied `userId` or tenant.
3. **Purpose and processing condition verification**: cross-check the task, role, active policy, and consent/preference conditions where applicable. A different purpose requires appropriate approval and controls.
4. **Data minimization at the source**: query only the exact fields needed, cap results, and paginate; use explicit projections/DTOs instead of directly serializing full database entities.
5. **Response and side-effect controls**: return only approved attributes, handle caching appropriately, and control exports, webhooks, retries, and logs. A valid response does not authorize a consumer to use data outside the contracted purpose.
6. **Protected traceability**: record allow/deny decisions, purpose code, policy version, correlation ID, and minimized identity; do not log requests/responses containing personal data by default.

If mandatory conditions cannot be verified, the system should **fail closed on sensitive data operations** and return an error message sufficient only to fix the request. Avoid revealing whether an account exists or not in error messages if that creates an object enumeration risk; error code choices must align with the specification and threat model.

## 5. Privacy Contracts Between Microservices

In distributed systems, data often flows through synchronous APIs, asynchronous events, webhooks, caches, and analytics pipelines. The privacy contract must also specify **consumer responsibilities after receiving the data**.

```mermaid
flowchart LR
    A[Order Service] -->|orderId + notificationType| B[Notification Service]
    B -->|Authorized lookup| C[Contact Store]
    B -->|Controlled minimal info| D[Delivery Provider]
    E[Privacy / Consent Service] -->|Permission / preference changes| B
    F[Data Rights Workflow] -->|Rectify, delete where applicable| B
```

The example above intentionally avoids passing email/phone numbers from `Order Service` to all services. `Notification Service` verifies the purpose, notification permission, and related conditions before using the address from a controlled store. If an external delivery provider is involved, the contract and related agreements must specify what data is transferred, why, safeguards, and recipient obligations.

### Event Contracts Also Need Privacy Constraints

Instead of publishing a `CustomerUpdated` event containing the entire profile, publish a **need-to-know minimal event** with a defined schema and authorized consumers:

```json
{
  "eventType": "notification.preference.changed",
  "eventVersion": 2,
  "subjectRef": "subj_pseudonymous_81d2",
  "changedFields": ["preferredChannel"],
  "occurredAt": "2026-11-30T02:00:00Z",
  "policyVersion": "PREF-2026-11"
}
```

This is a *change notification* event and does not necessarily need to carry the new value. Authorized consumers can query the current state through an access-controlled API. If business logic strictly requires including values in the event, each field must be documented and approved. `subjectRef` can still constitute pseudonymous personal data because it can be linked to an individual through another system.

An event contract should specify:

- **Authorized producers and consumers**; the purpose for receiving the event and the schema owner.
- **Fields and sensitivity levels**, whether full values or only change notifications are included.
- **Policies on brokers, topics, DLQs, and retries**: access control, encryption, retention limits, copy controls, and data viewing permissions.
- **Idempotency, ordering, and versioning** to prevent stale events from restoring modified/deleted values or overwriting newer preferences.
- **How to revoke or halt processing** when data usage conditions change; propagating necessary signals to consumers and verifying execution confirmation.

**Note on data deletion:** deleting from the primary database does not guarantee deletion from caches, search indexes, exports, consumer stores, queues, or partner systems. The privacy contract must state *who is responsible*, *deletion conditions*, *verification methods*, and *valid retention exceptions*. Backups need lifecycle policies and mechanisms to prevent deleted data from being reactivated after a restore, in accordance with applicable regulations and technical feasibility.

## 6. Common Risks and How to Turn Them Into Constraints

| Risk at API Boundary | Manifestation | Clause/Control in Privacy Contract |
|---|---|---|
| **Excessive data exposure** | Endpoint returns the full profile even though UI needs one attribute. | Field allowlist, schema forbidding extra fields (`additionalProperties: false` on response), payload tests. |
| **BOLA/IDOR** | Changing `customerId` in URL to read another person's profile. | Object-level and tenant-relationship authorization checks at the service holding the data. |
| **Mass assignment** | Update API accepts extra `consentStatus` or `isVerified` beyond allowed fields. | Writable field allowlist; separate endpoints and permissions for sensitive operations. |
| **Purpose creep** | Analytics service repurposes email from a support API for ad segmentation. | Purpose codes, processing conditions, approved consumer list, and usage monitoring. |
| **Exposure via logs/URL/cache** | Sensitive data appears in query strings, traces, exceptions, shared caches. | Keep sensitive data out of URLs; mask fields; configure cache and telemetry by data category. |
| **Over-retention** | Events, DLQs, exports, test copies persist unchecked. | Retention periods and ownership per storage location; controls on deletion, copying, and test environments. |
| **Stale permissions after preference change** | User withdraws applicable consent, yet queued jobs keep sending. | Re-verify conditions at action time; propagate changes; handle stale queue items. |
| **Unapproved schema drift** | New release adds `phoneNumber` to response. | Schema and metadata diff checks; require review before release. |

**Especially for personal data:** do not put emails, phone numbers, addresses, ID document numbers, or access tokens in the path/query when an opaque reference or properly protected payload can be used. URLs easily end up in access logs, browser history, proxies, and telemetry systems. HTTPS protects data in transit but does not prevent over-collection or improper logging.

## 7. Versioning and Change Governance

An API change that **does not break consumer schemas** can still be a *privacy-breaking* change. For example, adding `dateOfBirth` to a JSON response might be ignored by many clients, yet it increases the categories of shared data and alters processing risk.

Every proposed change should answer:

1. Does it add new personal data fields, purposes, recipients, storage locations, or data flows?
2. Does it change who has access, subject scope, consent conditions, or processing basis?
3. Does it require updating transparency notices, privacy impact assessments, or vendor agreements?
4. Until when can legacy consumers continue using the current contract, and how must old data be deleted?
5. If deployment fails or rolls back, how will data already sent to recipients and permission changes be handled?

Purpose codes, data categories, policies, and the `x-privacy` extension should be managed in the same version control system as the API specification, preserving approval history and accountable owners. Unsupported versions must have a deprecation plan, consumer notifications, and lifecycle handling for data copies.

## 8. Automated Testing and Enforcement Evidence

The privacy contract should become a verification criterion in CI/CD and operations:

| Test Layer | Scenario to Test | Pass Criteria |
|---|---|---|
| **Contract lint** | Endpoint processing personal data lacks purpose code, owner, field classification, or retention reference. | Fails check/requires approval; metadata conforms to conventions. |
| **Schema/response test** | Response includes `email` even though schema only permits `preferredChannel` and `locale`. | Detected and blocks out-of-contract release. |
| **Authorization negative test** | User A requests User B's resource; token has scope but wrong object. | Denied without leaking B's data. |
| **Purpose/condition test** | Consumer calls API with an unauthorized purpose; user changes preference before processing time. | Denied or job halted according to active policy. |
| **Log/telemetry test** | Trigger an error with a payload containing synthetic personal info. | Logs/traces/error messages contain no forbidden values. |
| **Retention/right-to-delete test** | Execute a valid deletion request covering caches, events, and consumers. | Execution confirmed across accountable locations; exceptions clearly documented. |
| **Schema-diff review** | Adding a personal field or data-receiving partner in a new version. | Privacy review completed, approval recorded, and contract updated. |
| **Runtime drift monitor** | Live service emits payloads or receives consumer calls not documented. | Drift detected, alert generated, and remediation workflow triggered. |

Note: automated tests can verify **schemas, control conditions, and parts of the data flow**, but they cannot fully determine the validity of a processing basis, necessity, or legal requirements on their own. Those aspects require contextual evaluation by data/privacy owners.

### Behavioral Test Example

```text
Given:
  Account A is logged in with scope preferences.read
  Policy requires subjectBinding=self

When:
  A calls GET /v1/me/notification-preferences

Then:
  API returns only A's preferredChannel and locale
  Does not return email, phoneNumber, or attributes outside the schema
  Audit records only necessary metadata

And when:
  Another service tries to retrieve B's preferences via an arbitrary path/ID

Then:
  Cannot obtain B's data without proper authorization
  Denial event is logged for monitoring
```

Testing practices should use synthetic or mock data with realistic characteristics; avoid putting real profiles into fixtures, CI logs, screenshots, or bug reports.

## 9. Case Study: Reusing an API for Analytics

**Context:** `Customer Support Service` has an API that reads a customer's phone number when handling an approved support ticket. `Analytics Service` wants to call that same API to extract all phone numbers for campaign analysis.

**Privacy contract evaluation:**

1. The original purpose is handling a specific support request; campaign analysis is a different purpose and must be assessed separately for necessity, processing conditions, and data subject rights.
2. Having an API and a valid token to call it does not mean the new consumer is permitted to use the data for a new purpose.
3. Does the analytics data truly need raw phone numbers? Many problems can be solved with aggregate counts or appropriately anonymized metrics.
4. If personal data is still required, minimal scope, permissions, recipients, retention, protections, and how subject rights are reflected must be defined before allowing integration.
5. The integration may only be released after policies, API specifications, tests, and related governance are updated and approved according to procedure.

**Sound design decision:** do not open bulk access on the existing support endpoint. Design a separate analytics flow using aggregated/minimal data if that meets the goal; only enable personal data processing when there is an approved basis, scope, and safeguards.

## 10. Pre-Release Checklist for an API Processing Personal Data

- [ ] Processing purpose, data subjects, owner, consumers, and recipients are clearly documented.
- [ ] All data fields across requests, responses, headers, URLs, events, and logs are inventoried; each field has a necessity rationale.
- [ ] Appropriate processing conditions are defined, including preferences/consent where genuinely applicable.
- [ ] Checked **object-level**, tenant, purpose, and permission scopes; not just tokens/scopes.
- [ ] Storage locations for copies, caches, queues, retries, DLQs, backups, and processing/deletion timelines are documented.
- [ ] Workflows exist to fulfill data subject rights and propagate changes to relevant consumers.
- [ ] No unnecessary personal data appears in errors, URLs, logs, traces, dashboards, or alert messages.
- [ ] Versioned schema/metadata, enforcement policies, negative tests, and change checks are in place.
- [ ] An accountable owner, approval records, and post-deployment monitoring mechanisms exist.

A good **API privacy contract** starts with the question "is this data field truly needed for this purpose?" and ends with evidence that every consumer only receives, uses, retains, and deletes data within the defined scope. When the contract is embedded into design, source code, testing, and operations, Privacy by Design becomes part of how microservices exchange personal data every day.
