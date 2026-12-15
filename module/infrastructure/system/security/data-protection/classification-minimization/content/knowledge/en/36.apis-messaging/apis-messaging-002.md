# Minimize request fields

## Learning objectives

After this lesson, learners can:

- Explain **request field minimization**: only requesting, accepting, processing, and forwarding the fields strictly necessary for **an approved operation and purpose**, at the right time and scope.
- Distinguish **field minimization** from field masking, validation, authentication, authorization, response projection, data retention, and encryption; understand how each layer addresses different risks.
- Build a **field inventory and field-to-purpose matrix** for REST APIs, GraphQL, gRPC, webhooks, event/message commands, and multipart payloads.
- Choose **use-case-specific DTO/command schemas** instead of accepting an entire entity, applying allowlists to nested fields, collections, headers, query/path parameters, and metadata.
- Prevent **mass assignment/over-posting**, client-controlled tenant/actor/role, IDOR, purpose drift, hidden inputs, unknown fields, and schema mismatches across API gateways, applications, brokers, and consumers.
- Design **field omission, optionality, nullability, partial updates (PATCH), validation/error semantics, and versioning** without inadvertently collecting extra data or breaking user contracts.
- Write practical examples in **OpenAPI, JSON Schema, Java/Spring Boot, Python, Protobuf**, and pseudo-AsyncAPI/event contracts, distinguishing illustrative samples from production-ready enforcement.
- Handle excess data across **logs, traces, HTTP URLs, headers, request bodies, message brokers, retry queues/DLQs, CDC, outboxes, webhooks, SaaS/AI providers, and backups**.
- Design **contract tests, privacy-specific negative tests, synthetic canaries, schema drift monitoring, audit evidence, migrations, and incident response**.
- Demonstrate reductions in **PII field count, copy count, recipient count, and retention lifetime** while maintaining business correctness, reliability, and auditability.

This lesson belongs to the **APIs and messages** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides the design of data classification and minimization policies from inventory, sensitivity labeling, processing purpose definition, and sharing scope to masking, collection limits, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle. **Minimize request fields** is a direct enforcement principle at the input boundary: before a client, service, or producer introduces excessive data into the system, answer **"to perform this exact action, which fields are minimal and why?"**.

## 1. What is request field minimization?

A request may contain:

- Path/query parameters.
- Headers/cookies/authentication material.
- JSON, XML, form fields, or multipart bodies.
- Files/attachments and metadata.
- Message envelopes/headers and event payloads.
- Context passed in RPC/gRPC metadata.
- Hidden fields in nested objects/arrays.
- Correlation, idempotency, and tracing fields.

**Minimize request fields** requires every field to have a defined **purpose, consumer, type, scope, trusted source, required condition, and lifecycle**. If an operation does not need a field, **do not ask the client, do not deserialize it into a business model, do not log it, do not forward it, and do not store it**.

### Short example

An application checks **verification status**:

**Do not** ask for the entire profile again:

```json
{
  "customerName": "Nguyen Van A",
  "email": "synthetic.user@example.test",
  "phone": "000-000-0123",
  "identityNumber": "SYNTHETIC-ID-104",
  "identityImageBase64": "SYNTHETIC_IMAGE_BYTES",
  "customerId": "CUSTOMER-DEMO-104",
  "tenantId": "TENANT-DEMO-A",
  "requestedAction": "GET_STATUS"
}
```

**Only this may be needed**:

```http
GET /v1/verification-cases/CASE-DEMO-104/status
Authorization: Bearer <opaque-access-token>
```

After the backend verifies authentication, tenant, and case permissions, the response might simply be:

```json
{
  "caseRef": "CASE-DEMO-104",
  "status": "VERIFIED",
  "statusUpdatedAt": "2026-11-30T10:00:00+07:00"
}
```

All values in the example are synthetic/placeholders. **Do not re-request email/document images** just to read status. Do not trust `tenantId` from body/query as authorization grounds; the backend must resolve it from verified identity and trusted data relationships.

## 2. Distinguish non-collection from masking or validation

| Technique | Goal | Limitation |
| --- | --- | --- |
| **Field omission** | No unnecessary fields in request/flow | Must check all submission paths and old versions |
| **Field allowlist** | Explicitly specify accepted fields per action | Must enforce nested objects and versions |
| **Schema validation** | Verify types/formats/constraints | Broad schemas can still over-collect |
| **Authentication** | Verify who the caller is | Does not decide which fields are needed for purpose |
| **Authorization** | Decide what may be done on which resource | Does not automatically strip PII from payloads |
| **Masking/redaction** | Reduce displayed/logged data | Raw data was already sent/received earlier |
| **Tokenization** | Replace direct identifier with reference | Mapping and linkage risks remain |
| **Encryption/TLS** | Protect bytes in transit/at rest | Does not prove raw input was necessary |
| **Data retention** | Govern keep/delete over time | Does not prevent collecting excess fields initially |
| **Output minimization** | Return only fields needed by caller | Broad inputs may still have been processed |
| **Rate/size limit** | Cap request counts/bytes | Small requests can still contain excess PII |

**A request with valid JSON, sent over TLS, and masked before returning a response can still violate minimization if the endpoint did not need those fields**.

## 3. Why is the request an important control point?

Incoming data can spawn many copies:

```mermaid
flowchart TD
  CL["Browser/mobile/partner client"] --> EDGE["CDN/WAF/API gateway"]
  EDGE --> APP["Application/controller/DTO"]
  APP --> LOG["Logging, tracing, error reporting"]
  APP --> DB["Database/cache/object store"]
  APP --> OUT["Outbox/event producer"]
  OUT --> BROKER["Broker: topic/retry/DLQ"]
  BROKER --> CON["Consumers/ETL/search/AI"]
  APP --> EXT["External API/webhook/SaaS"]
  CON --> DER["Derived data, BI/feature/RAG"]
  DB --> BAK["Backup/replica"]
  BROKER --> BAK
  DER --> BAK
  EXT --> REC["Processor/subprocessor copies"]
  POL["Classification + purpose + allowed fields"] -.-> EDGE
  POL -.-> APP
  POL -.-> CON
  POL -.-> EXT
```

Once an unnecessary raw field enters the application, it can appear in **body buffers, proxy access logs, exception messages, HTTP client wire logs, tracing spans, broker retries, dead-letter queues, third-party processors, analytics, and backups**.

### Two levels of goals

1. **Do not ask or allow clients to send unnecessary fields** in new contracts.
2. **Do not process/forward unnecessary fields when legacy or malicious clients still send them**, even if the network layer received bytes to parse.

You cannot always stop an attacker from sending arbitrary bytes over the wire, but you can **bound request sizes, safely reject/discard unknown fields, avoid storing/forwarding copies, avoid echoing raw payloads in errors**, and update UIs/clients to stop collecting them.

## 4. Start from the business action, not the database entity

An endpoint should serve **one meaningful task**.

| Task | Fields the client actually needs to supply | Should not re-collect |
| --- | --- | --- |
| Read case status | `caseRef` via resource path | Email, documents, images |
| Choose notification channel | `channelCode` | Entire customer profile |
| Update display nickname | `displayName` | Role, tenant, admin flags |
| Request OTP dispatch | `contactRef` if existing and authorized | Full contact profile/OTP secret |
| Submit verification document | Appropriate file type when purpose requires, `caseRef` | All other unnecessary images/docs |
| Cancel a job | `jobRef`, approved `reasonCode` | Original request/identity docs |
| Compute operational KPIs | Permitted milestones/dimensions | Raw user profiles |
| Send status webhook | Event ref, status, source revision, recipient scope | Full document, raw OCR |
| Confirm message processed | Protocol message ref/ack | Re-send business payload |
| Update contact preference | One preference enum | All payment information |

**Fields already present in the source system should not be re-requested gratuitously**. Re-asking increases data crossing the network and creates risks of clients supplying conflicting or spoofed values.

## 5. Field-to-purpose matrix

Before designing a contract, build a matrix:

| Field | Needed by task? | Authoritative source | Classification | Transformation | Recipient |
| --- | --- | --- | --- | --- | --- |
| `caseRef` | Yes, identifies target | Server-assigned ref | Linkable | Opaque/scoped ref | Case service |
| `notificationChannel` | Yes when changing channel | Validated user selection | Internal | Enum | Notification service |
| `email` | Maybe not, if stored | Account system | PII/direct | Omit from request | Not forwarded |
| `tenantRef` | Needed for authz, untrusted from client | Authenticated context | Linkable | Resolve server-side | Authorized services |
| `actorRef` | Needed for audit, untrusted from client | Identity provider/context | Linkable | Resolve server-side | Audit metadata |
| `identityImage` | Only when submitting docs | Scoped user upload | Restricted | Quarantine/inspect | Approved verifier |
| `role` | Never client-set | IAM/authorization | Security-sensitive | Omit/reject | None |
| `requestRef` | Useful for correlation | Edge/server | Opaque | Generate/validate | Telemetry (scoped) |
| `reasonCode` | Yes per workflow | Controlled enum | Internal | Validate | Consumer |
| `debugPayload` | No | Untrusted | Unknown | Reject/omit | None |

### Questions to answer for each field

- Under which **purpose** is processing permitted?
- Is the raw value needed, or is a **reference/enum/count/presence flag** enough?
- Can it be obtained from a trusted server-side source instead of client submission?
- Is the field strictly required **at this step**, or only at a later step?
- Which consumers read the field? Can it be omitted when publishing messages?
- Which nested fields/arrays could contain PII?
- Are length, item count, precision, and retention limits defined?
- If missing or invalid, what error is returned without echoing raw data?
- When the purpose ends, where do request copies/logs/caches remain?
- When adding a new field, who approves it to prevent purpose drift?

## 6. Collect fields only at the exact moment needed

A multi-step onboarding flow:

1. Create an account with minimal information.
2. Confirm contact method if required.
3. Select service/task.
4. Only when the workflow demands it, collect verification documents in a dedicated step.
5. After processing, subsequent steps use status/opaque refs rather than passing images/OCR around.

### Do not pre-collect "in case we need it later"

```text
CREATE_ACCOUNT
  -> do not collect identity documents without a current purpose

START_VERIFICATION
  -> only then accept scoped document uploads of the right type

CHECK_VERIFICATION_STATUS
  -> accept only caseRef + auth context

EXPORT_KPI
  -> accept only approved dimensions/time ranges, do not request raw user data
```

Phased collection reduces sensitive data appearing across unneeded people/devices/systems. It also limits blast radius if client logging SDKs capture request bodies.

### Progressive disclosure does not replace consent/legal basis

A form showing fields only in later steps helps UX, yet if JS sends all hidden fields in the first request, data is still collected. **Inspect network payloads, API contracts, and server enforcement** rather than checking only the screen.

## 7. Classifying input fields and trust boundaries

Request bodies can hold both **business inputs** and **authorization metadata**.

| Group | Example | Handling |
| --- | --- | --- |
| User business selection | `channelCode`, `displayName` | Validate against purpose |
| User-supplied content | Note, file, text | Bound content/purpose, classify |
| Resource locator | `caseRef`, `assetRef` | Resolve trusted resource, authorize |
| Authn identity | `actorRef`, user ID | Resolve from authenticated context |
| Tenant membership | `tenantRef` | Resolve entitlement server-side |
| Privilege | `role`, `isAdmin`, `clearance` | Never let client decide |
| Classification | `dataSensitivity` | Server policy, client hints only if applicable |
| Retention/hold | `retentionUntil`, `hold=false` | Policy/service owner decides |
| Audit fields | `createdBy`, `approvedBy` | Generated from server transaction context |
| Pricing/settlement | `chargeAmount`, `discountLimit` | Recompute/authorize on server |
| Request correlation | `requestId` | Generate/validate/separate trust boundary |

**Minimization and mass-assignment protection reinforce each other**: do not accept fields the user is not authorized to set, even if the schema/ORM has those columns.

## 8. Mass assignment/over-posting: accepting too many fields alters privileges

A classic bug:

```json
{
  "displayName": "Synthetic Tester",
  "role": "ADMIN",
  "tenantRef": "TENANT-OTHER",
  "isVerified": true,
  "retentionHold": false
}
```

If the controller binds the request directly to `UserEntity` and calls `save(entity)`, fields like `role`, `tenantRef`, `isVerified`, or `retentionHold` can be overwritten without authorization, even if the client UI never displays them.

### Principles

1. Design a request DTO **tailored to each use case**.
2. The DTO contains only fields the client is permitted to provide.
3. Avoid `BeanUtils.copyProperties(request, entity)` or dynamic un-allowlisted mapping.
4. Resolve owner, tenant, actor, timestamps, and roles from authoritative sources.
5. Check authorization on the resource and action prior to mutation.
6. Reject or safely ignore unknown sensitive fields per contract; **never silently persist them**.
7. Test HTTP bodies containing all privileged fields to prove none are written.
8. Separate read/write DTOs, domain entities, and persistence models.

### Short rule

**"Field exists in the database" does not equate to "field may be supplied or edited by the client."**

## 9. Choose single-task endpoints instead of omnipotent DTOs

Anti-pattern:

```text
POST /v1/customer
  body = CustomerEntity{
    id, tenant, name, email, phone, address,
    identityImage, verificationStatus,
    role, riskScore, preferences, auditInfo, ...
  }
```

This endpoint makes it hard to distinguish create, update, verify, change preference, and admin override. The broader a DTO is, the easier it becomes for developers to drag unneeded fields into logs, messages, and provider integrations.

### Design direction

```text
PATCH /v1/profile/display-name
  body = { "displayName": "..." }

PUT /v1/profile/notification-preference
  body = { "channelCode": "EMAIL" }

POST /v1/verification-cases/{caseRef}/documents
  body = multipart with required file within approved scope

GET /v1/verification-cases/{caseRef}/status
  no request body needed
```

This illustrates API style; specific REST naming depends on architecture. You do not need to split endlessly into single-field endpoints if it harms coherency, **but you must have action-specific schemas and permissions**, not one system-wide object as input.

## 10. Unknown fields: reject, ignore, or quarantine?

A client sends:

```json
{
  "channelCode": "EMAIL",
  "nationalId": "SYNTHETIC-ID-104",
  "role": "ADMIN"
}
```

Three common strategies exist:

| Strategy | When useful | Risks to manage |
| --- | --- | --- |
| **Reject unknown fields** | Sensitive/admin/mutation contracts | Compatibility with clients sending legacy fields |
| **Ignore unknown fields** | Certain compatibility boundaries | Server still received bytes; must not log/forward/store |
| **Quarantine/metadata-only violation** | Schema drift or security monitoring | Do not store rejected raw JSON in DLQs/tickets |
| **Explicit versioned extension map** | Controlled ecosystem extensibility | Map can turn into an arbitrary PII collection channel |

### Risk-based recommendation

For endpoints handling identity, money, authorization, or retention, **strict allowlist + reject unknown** generally prevents over-posting and catches client drift. However, not every system must reject immediately: during migration, **tested ignore** followed by planned retirement of legacy fields is viable. The invariant is that **unapproved fields never become business state, raw logs, events, caches, exports, or provider data**.

### Error response

```json
{
  "errorCode": "UNSUPPORTED_REQUEST_FIELD",
  "fieldRef": "nationalId",
  "requestRef": "REQ-DEMO-104"
}
```

Return the field name only if reviewed not to cause disclosure; **do not echo the value**. Avoid `"invalid request: <full JSON>"` in responses, logs, traces, and exceptions.

## 11. Nested objects and arrays: field allowlists must reach the leaves

A top-level DTO having only `shippingAddress` can carry an inner object containing:

```json
{
  "shippingAddress": {
    "regionCode": "R1",
    "postalArea": "P1",
    "recipientName": "Synthetic Name",
    "identityDocument": "SYNTHETIC_RAW_DOC",
    "custom": {
      "privateNote": "SYNTHETIC_SENSITIVE_TEXT"
    }
  }
}
```

If the use case only needs the delivery region to calculate SLA, **accept only `regionCode`**; do not accept the entire address object for future convenience.

### Nested risks

- Arbitrary JSON maps lacking field policies.
- Arrays with huge item counts or heterogeneous object schemas.
- Polymorphic deserialization accepting subtypes with excess fields.
- JSON Merge Patch introducing nested privileged fields into entities.
- GraphQL inputs with fragments/variables carrying excess data.
- Protobuf/Avro messages with unknown extension fields.
- Multipart metadata containing unvalidated JSON.
- Request validation checking only top-level keys.
- Nested PII appearing in logs upon validation failure.

### Rule

Design **recursive schemas**, bound depth/array count/string lengths and payload size, and inspect all actual parse/serialize paths. A root `additionalProperties: false` **does not automatically forbid** nested extras if nested object schemas remain open.

## 12. Field names are not enough to know whether PII exists

A field named `description`, `note`, `query`, `context`, or `metadata` can contain:

- Email/phone number.
- Document OCR.
- API key, token, signed URL.
- Health or financial condition text.
- File paths containing person names.
- Support agent notes.
- AI-generated prompts/tool inputs.

### Policy for free text

1. Collect only when the purpose cannot be satisfied by **enums/`reasonCode`/structured selections**.
2. Enforce length and content constraints per workflow.
3. Treat as **unstructured potentially sensitive**, not automatically `INTERNAL`.
4. Do not log/trace/echo raw text by default.
5. Run scanners/DLP/OCR within purpose scope, avoiding creating extra copies.
6. Apply classification/retention/access and deletion by source refs.
7. Never use free text as a metric label, partition key, or object path.
8. For AI tools, send only useful excerpts, never the entire profile.

**Allowlisting field names is necessary but insufficient if a field is allowed to carry arbitrary raw text outside purpose**.

## 13. Query parameters and URL paths are also request fields

Do not place PII/secrets in URLs:

```http
GET /v1/status?email=synthetic.user@example.test&token=FAKE_TOKEN
```

URLs can appear in:

- Browser history/referrer.
- CDN/WAF/proxy access logs.
- Monitoring SDKs and spans.
- Email/link previews, screenshots.
- Caches and analytics.
- Server error reports.

### Mitigation

- Use backend-issued opaque resource refs; avoid email/phone as URL locators unless necessary.
- Server checks resource ownership/tenant/assignment.
- Query carries only strictly needed **filters/sort/page**, validating exact field names and values.
- Disallow dynamic query fields like `filter[email]` when the use case only needs status.
- Use route templates in telemetry, never full paths/queries.
- Keep API tokens, one-time secrets, or signed URLs out of easily logged locations.
- Bound filter counts, time ranges, page sizes, and query complexity.
- Consider disclosure risks when filtering by quasi-identifiers/small groups.

**Moving a secret from URL to body is insufficient if the operation does not actually need that secret**. If auth is required, use standard auth mechanisms with proper scoping and never log credentials.

## 14. Headers, cookies, and tracing metadata also require minimization

Request headers can include:

- `Authorization` bearer token.
- `Cookie`/`Set-Cookie` session material.
- Client-spoofable `X-Tenant-Id`.
- `X-User-Email` or custom identity headers.
- `User-Agent` and IP forwarding headers carrying linkable signals.
- `Referer` containing URL/query PII.
- Tracing `traceparent`, `baggage`, or vendor headers.
- File upload metadata `X-Document-Owner` with real names.
- Client diagnostic/debug headers altering logging.

### Principles

- Never log or forward **all headers** across message brokers/processors.
- Distinguish **protocol headers** from headers containing business identity/PII.
- Authenticated actor/tenant must come from a trusted authn/authz layer; never trust custom headers directly.
- Allow controlled trace context without putting emails/raw user IDs into baggage.
- Strip credentials before creating error objects/logging/traces.
- Do not pass client bearer tokens to every backend when proper service-to-service auth exists.
- In retries/async jobs, do not serialize entire security contexts/user sessions into payloads.

### Debug headers are an often-overlooked gap

An `X-Debug-Payload: full-json` header may be logged by a proxy even if the application ignores it. When enabling diagnostics, enforce purpose, scope, expiry, no-raw logging, and recipient review.

## 15. Distinguishing input fields, server-derived fields, and output fields

An API receives `contactPreference`, yet a downstream event needs `tenantRef`/`actorRef` for authorization/audit. That does not mean the client must submit those fields.

### Three groups

| Field source | Example | Authority |
| --- | --- | --- |
| Client-provided business input | `channelCode` | Validate per operation |
| Server-derived security/context | `tenantRef`, `actorRef`, `policyRef` | Authn/authz/registry |
| Server-generated process fields | `eventRef`, `createdAt`, `sourceRevision` | Trusted system |
| Downstream output-only field | `status`, `processedAt` | Server/calculation |
| Restricted internal state | `riskScore`, `holdState` | Privileged workflow |
| Provider response-only field | `providerCode`, `externalJobRef` | Trusted integration + validation |

**A field required for processing does not have to be sent by the client.** Data minimization can be achieved by omitting the field from requests and resolving it internally from a trusted source, without over-copying it across internal calls.

## 16. Required vs optional vs conditional fields

Every field marked `required` must have a reason.

- **Required:** request cannot complete the task without it.
- **Optional:** task can proceed without the field, yet a valid purpose must exist when present.
- **Conditional:** needed only when a specific business option/branch is triggered.
- **Forbidden:** client must not send in this action.
- **Server-derived:** not client-determined, though needed on the backend.
- **Deprecated:** controlled transition support with a sunset plan.

### Conditional minimalism example

```json
{
  "notificationMode": "EMAIL"
}
```

If the account already has a verified email, do not re-submit it. If mode is `SMS` without an existing phone number, open a **separate workflow to add/verify contact** when needed, rather than requiring `email`, `phone`, `address`, and `identityDocument` on every request.

### Do not let optional become "collect for the future"

An optional `extraContext` field can become a dumping ground where every team puts arbitrary PII. Optional fields still need constraints, purpose, and an owner. **Technically optional does not mean governance-optional**.

## 17. Distinguishing absent, null, and empty on updates

For partial updates, these states can differ:

- **Absent:** no change requested for the field.
- **Null:** request to clear/unset the field, if the API defines it so.
- **Empty string:** an empty string value sent.
- **Empty array/object:** possibly a request to empty the collection.
- **Default value:** sometimes auto-added by frameworks/serialization, causing unintended mutations.

### JSON Merge Patch example (per specific contract)

```http
PATCH /v1/profile
Content-Type: application/merge-patch+json

{"displayName": null}
```

In JSON Merge Patch per RFC 7396, `null` deletes an object member; however, not every PATCH API follows this RFC. With custom patch DTOs, `null` may be defined differently. **Publish exact semantics**, test absent vs null, and never map all missing fields to null by default to overwrite other data.

### Impact on minimization

If a client only updates `displayName`, the request should not carry the entire profile back. However, the server must ensure partial updates do not accidentally downgrade classification, clear retention state, or re-write sensitive data outside the action.

## 18. Field-level limits: size and count are also excess data

Even an allowed field can exceed purpose if it accepts:

- A megabyte-long `note`.
- An array of hundreds of thousands of recipients.
- Millisecond-precision timestamps when only the date is needed.
- Exact GPS coordinates when only the region is needed.
- Multi-year product interaction lists when only 30 days are needed.
- Multi-page raw images when only the front side is needed.
- Attribute maps with thousands of deeply nested keys.
- Unbounded base64 binary/text sizes.

### Controls

- `maxLength`, `maxItems`, `maxProperties`, depth, body/request size.
- Enums and numeric ranges per use case.
- Timestamp/geo precision minimization.
- Bounded time windows/pagination.
- File size/type/page count and decompression limits.
- Quotas/rate limits per actor/tenant.
- Normalization with content inspection prior to storage.
- Reject unsupported encodings or parser ambiguity per policy.
- Error responses/logs never echo giant payloads.
- Test nested/cyclic transformations and malicious inputs.

**A request with a single field that holds an entire internal document is still unminimized**.

## 19. OpenAPI: contract declaring only permitted fields

For **changing notification channel**, OpenAPI can define a request carrying no email, actor, or tenant.

```yaml
openapi: 3.1.0
info:
  title: Notification Preference API (illustration)
  version: 1.0.0
paths:
  /v1/profile/notification-preference:
    put:
      operationId: changeNotificationPreference
      summary: Change one approved preference
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ChangeChannelRequest'
      responses:
        '204':
          description: Preference accepted
        '400':
          description: Invalid or unknown request field
        '401':
          description: Authentication required
        '403':
          description: Not authorized for this profile
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    ChangeChannelRequest:
      type: object
      required:
        - channelCode
      additionalProperties: false
      properties:
        channelCode:
          type: string
          enum:
            - EMAIL
            - SMS
            - IN_APP
```

### Reading the contract accurately

- The schema **omits** `email`, `phone`, `tenantRef`, `actorRef`, and `role`.
- `additionalProperties: false` prohibits extra fields **if enforced by a runtime validator**.
- OpenAPI documentation does not automatically enforce Jackson/Jakarta Validation/JSON Schema.
- Authenticated subject and permissions are resolved from trusted security context.
- `204` only indicates the request succeeded per API semantics; it does not prove a notification was sent or any data copy purged.
- If `SMS` requires a verified phone number, check it in the domain service; do not demand a full phone number on every preference change.
- `403` vs `404` for out-of-scope resources should be designed to minimize existence disclosure; do not assume one status code fits every threat model.
- OpenAPI request schemas are only one part: inspect headers, queries, multipart, alternative content types, SDKs, and asynchronous consumers.

### OpenAPI 3.0 and 3.1 differ

JSON Schema/nullable syntax differs across versions. The example uses OpenAPI **3.1.0**; do not copy verbatim into every generator/runtime without testing support. The goal is **field allowlists and contract tests**, not picking the newest syntax arbitrarily.

## 20. JSON Schema: blocking extra fields at nested levels too

A request selecting a service region address has the schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "SetServiceRegionRequestV1",
  "type": "object",
  "additionalProperties": false,
  "required": ["serviceRegion"],
  "properties": {
    "serviceRegion": {
      "type": "object",
      "additionalProperties": false,
      "required": ["regionCode"],
      "properties": {
        "regionCode": {
          "type": "string",
          "enum": ["R1", "R2", "R3"]
        }
      }
    }
  }
}
```

**Valid:**

```json
{"serviceRegion":{"regionCode":"R1"}}
```

**Disallowed due to extra fields:**

```json
{
  "serviceRegion": {
    "regionCode": "R1",
    "recipientEmail": "synthetic@example.test",
    "documentNumber": "SYNTHETIC-ID-104"
  }
}
```

### Limitations to know

1. `additionalProperties: false` at the root does not prohibit nested extras if child objects lack the corresponding rule.
2. Validators know only **schema**, not whether tenant/actor/purpose are authorized.
3. `pattern`/`format` does not prove an email/phone is necessary or non-PII.
4. Even an allowlisted schema can carry out-of-purpose content inside free-text values.
5. JSON parsers may behave differently on duplicate property names; establish a clear policy or reject ambiguous inputs.
6. Using `oneOf`/`anyOf` requires careful branch design; a schema matching an overly broad branch still exposes fields.
7. Never log rejected raw requests to "help debugging".
8. Enforce at the **receiving server** as well as producers/consumers that might bypass the gateway.

### Field set versioning

A `schemaVersion` may live in path/media type/header or a contract registry depending on architecture. Never allow clients to assert an unapproved version to submit/receive more sensitive fields. **A valid version defines how to parse, not new purpose permissions**.

## 21. Spring Boot: creating a request DTO with only necessary fields

A Java sample using Jakarta Validation:

```java
package example.requestminimization;

import jakarta.validation.constraints.NotNull;

public record ChangeChannelRequest(
    @NotNull NotificationChannel channelCode
) {
    public enum NotificationChannel {
        EMAIL, SMS, IN_APP
    }
}
```

Illustrative controller:

```java
package example.requestminimization;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/profile")
public class NotificationPreferenceController {

    private final PreferenceService preferenceService;

    public NotificationPreferenceController(
        PreferenceService preferenceService
    ) {
        this.preferenceService = preferenceService;
    }

    @PutMapping("/notification-preference")
    public ResponseEntity<Void> change(
        @Valid @RequestBody ChangeChannelRequest request,
        Authentication authentication
    ) {
        preferenceService.changeForAuthenticatedActor(
            authentication,
            request.channelCode()
        );
        return ResponseEntity.noContent().build();
    }
}
```

`PreferenceService` is an application interface/service not defined in this snippet. **Key point**: the controller does not accept `tenantId`, `accountId`, `role`, or a full `CustomerEntity`; the service resolves the actor from authoritative authentication and verifies the user is allowed to update preferences for the target resource.

### A deceptively similar but unsafe mistake

```java
// Anti-pattern: entity is a persistence model with privileged fields.
@PostMapping("/profile")
public void update(@RequestBody CustomerEntity entity) {
    repository.save(entity);
}
```

Even if the UI sends only `displayName`, an attacker can add other fields. DTOs/explicit mapping prevent many errors, yet runtime deserialization, validation, security context, and transaction authorization must still be verified.

## 22. Jackson unknown-field behavior: configuration must be tested

A common pitfall: **Jackson may ignore unknown JSON properties in some framework/configurations**, causing the server to return success even when a client sends `isAdmin` or `identityNumber`. Even if not persisted to the DTO, the extra field signals a contract mismatch or requires investigation.

For sensitive endpoints, you may choose to fail on unknown fields:

```java
package example.requestminimization;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;

@Configuration
public class RequestJsonPolicyConfig {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer strictJsonInputs() {
        return builder -> builder.featuresToEnable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
    }
}
```

The snippet above is a configuration sample for Spring Boot/Jackson environments supporting `Jackson2ObjectMapperBuilderCustomizer`; **verify exact versions, imports, and active converter/mapper paths before deployment**. Some endpoints or libraries use dedicated mappers. If strict global configuration impacts compatibility, apply dedicated boundary validators/deserializers based on risk.

### Test both aspects

- **Contract:** is an unknown key `isAdmin` rejected per policy?
- **State:** regardless of reject/ignore, is `isAdmin` guaranteed not to update the entity or enter logs/events/DB?

Strict failure can also leak if an exception handler prints the entire payload. Return code `UNSUPPORTED_FIELD` and minimal metadata, without logging values or serialized objects.

## 23. Explicit mapping from DTO to domain command

Do not map every request key onto an entity via reflection. A service can do:

```java
package example.requestminimization;

public record VerifiedActor(
    String actorRef,
    String tenantRef
) {}

public record ChangePreferenceCommand(
    String actorRef,
    String tenantRef,
    ChangeChannelRequest.NotificationChannel channel
) {}

public final class PreferenceCommandFactory {
    public ChangePreferenceCommand create(
        VerifiedActor verifiedActor,
        ChangeChannelRequest request
    ) {
        // Actor and tenant are both verified by authentication/authorization layers.
        return new ChangePreferenceCommand(
            verifiedActor.actorRef(),
            verifiedActor.tenantRef(),
            request.channelCode()
        );
    }
}
```

The internal command adds server-derived `actorRef` and `tenantRef`, not client-supplied ones. A permission check is still needed:

- Is the actor permitted to change preferences for this account?
- Does the existing resource belong to an authorized tenant/case?
- Does `SMS` have a policy-verified channel?
- Is there an active hold or restriction on the account?
- Should a downstream update event be emitted, and which fields does it contain?

**Server-derived fields may be required by the workflow, but must never become client-controlled inputs**.

## 24. Validation should serve minimization, not "collect then fix"

Common anti-patterns:

- Accepting email/phone and calling `trim()` even though the workflow needs only a notification channel.
- Accepting a nested full address and discarding extra fields in the controller.
- Calling `req.getParameterMap()` and writing it to audit.
- Serializing full JSON before checking `isAdmin`.
- Forwarding invalid full requests to an error tracking provider.
- Using DTOs with `@NotNull` for fields unnecessary at the current step.
- Writing rejected values into error messages, logs, or validation traces.

### Processing order should be clear

1. Enforce request size, content-type, and parser/encoding constraints at the edge.
2. Select the approved contract matching endpoint/action/version.
3. Deserialize into an **allowlisted DTO**, not a full entity or arbitrary map.
4. Reject/ignore unknown fields per policy, retaining no raw data.
5. Validate formats, enums, lengths, and conditional constraints.
6. Resolve actor/tenant/resource and check purpose/authorization.
7. Map to a domain command containing only permitted fields.
8. Execute the business operation.
9. Construct events/responses with **separate field sets**, without auto-forwarding the request.
10. Log reason codes, `requestRef`, and safe state; enforce retention/copy lifecycle.

Note that the order of authn/authz vs parsing may be optimized differently for DoS/disclosure defense, **but untrusted payloads must never drive authorization decisions** or enter logs raw prior to proper handling.

## 25. Errors and minimal validation responses

A validation error should not echo PII:

```json
{
  "errorCode": "INVALID_CHANNEL",
  "fieldRef": "channelCode",
  "requestRef": "REQ-DEMO-104"
}
```

**Do not return:**

```json
{
  "error": "Bad request",
  "rejectedBody": {
    "channelCode": "EMAIL",
    "identityNumber": "SYNTHETIC-ID-104",
    "token": "FAKE_SECRET"
  }
}
```

### When the client needs to know which field failed

- Return only allowlisted field paths from the schema.
- Use stable error codes; do not serialize raw values.
- Do not reveal resource existence or identity via error differences.
- Bound error counts, path lengths, and message sizes.
- Never produce stack traces in client-facing responses.
- Test whether nested field names can be attacker-supplied.
- Log contract violation statistics without saving full requests.
- For support diagnostics, use a scoped `requestRef` tied to valid incident evidence.

**An error response is also outbound data; error telemetry is also a data copy**.

## 26. GraphQL: output field selection does not minimize inputs

GraphQL lets clients select **returned** fields, yet a mutation input object can still be overly broad.

**Anti-pattern schema:**

```graphql
input UpdateCustomerInput {
  displayName: String
  email: String
  phone: String
  role: String
  tenantRef: ID
  identityDocument: String
  riskScore: Float
  retainedUntil: String
}

type Mutation {
  updateCustomer(input: UpdateCustomerInput!): Boolean!
}
```

### Purpose-aligned design

```graphql
enum NotificationChannel {
  EMAIL
  SMS
  IN_APP
}

input ChangeNotificationChannelInput {
  channelCode: NotificationChannel!
}

type Mutation {
  changeNotificationChannel(
    input: ChangeNotificationChannelInput!
  ): Boolean!
}
```

### Key points

- A field omitted from a GraphQL **output selection** does not mean resolvers/ORMs did not load raw data.
- Input types must be narrow; avoid arbitrary `JSON` scalar maps when unnecessary.
- GraphQL introspection is not authorization; field existence/metadata may be restricted by environment, yet security belongs in resolvers/services/policies.
- Enforce field-level permissions across every resolver, nested relation, and data loader.
- Limit query depth/complexity to prevent excessive reads/aggregations.
- Persisted queries help constrain operation templates, but do not replace purpose/authz.
- Variables can contain PII; do not log full queries + variables.
- Fragments/aliases can trigger multiple reads; control rate/bulk extraction.
- Output projection and input minimization must be designed independently.

## 27. gRPC/Protobuf: message schemas are permission and data contracts

Example:

```proto
syntax = "proto3";

package example.preference.v1;

enum ChannelCode {
  CHANNEL_CODE_UNSPECIFIED = 0;
  EMAIL = 1;
  SMS = 2;
  IN_APP = 3;
}

message ChangeChannelRequest {
  ChannelCode channel_code = 1;
}

message ChangeChannelResponse {
  bool accepted = 1;
}

service PreferenceService {
  rpc ChangeChannel(ChangeChannelRequest)
      returns (ChangeChannelResponse);
}
```

**Do not put `email`, `tenantId`, `role` into requests** when the server holds identity/context and the workflow does not need those values.

### Protobuf cautions

- Library versions may **preserve unknown fields** during parse and re-serialization; if a service forwards messages verbatim, unrecognized data under the current schema can keep propagating.
- Removed fields require managing **tag numbers and names** per compatibility rules to avoid accidental reuse causing misinterpretation.
- `optional`/presence semantics in proto3 and scalar defaults need review.
- gRPC metadata may carry authorization and linkable tracing; never log/forward wholesale.
- Bound message size, max repeated elements, and depth.
- Map from proto to domain commands with explicit fields.
- Never use `Any` or opaque bytes fields as a "generic data bag" outside scope without schema/purpose.
- Interceptors and error handling require no-raw logging.
- Binary transport does not reduce PII risk; content is still decoded at servers/brokers.

### A problematic proxy request

```text
Service A parses ChangeChannelRequest (known field: channel_code)
Service A forwards original protobuf bytes to Service B
Service B's newer schema also knows raw_contact_email (field 9)
=> A field A didn't read can still reach B
```

Mitigation: **construct a new message from approved fields** when crossing trust/purpose boundaries, rather than relying on "A doesn't know unknown fields".

## 28. Events and commands should not reuse full request DTOs

In messaging, distinguish:

- **Command:** asks a consumer to perform a specific action, e.g., `ChangePreferenceRequested`.
- **Domain event:** an event that happened, e.g., `PreferenceChanged`.
- **Integration event:** notification to other recipients under an approved contract.
- **Audit event:** evidence of actor/action/policy/outcome, without raw business payloads.
- **Snapshot/state transfer:** may carry more data; requires separate purpose/retention and permissions.

### Anti-pattern

```java
// Anti-pattern: forward raw request DTO or entity.
eventBus.publish("profile.updated", fullCustomerEntity);
```

This can carry email, phone, identity documents, role, and historical fields to consumers that only need to know `channelCode` changed.

### Minimal event

```json
{
  "eventType": "notification_preference_changed",
  "schemaVersion": 1,
  "eventRef": "EVT-DEMO-104",
  "accountRef": "ACCOUNT-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "channelCode": "IN_APP",
  "sourceRevision": 8
}
```

All refs are generated by verified server sources. The event remains linkable to a subject; tenant-aware ACLs/retention and recipient governance still apply. **Do not add raw email just because a consumer might want to send notifications**: if a consumer needs addresses, use an approved contact service with purpose/authorization rather than broadcasting PII via events.

## 29. Minimal and authoritative message envelopes

A message usually has an envelope:

| Group | Illustrative field | Purpose |
| --- | --- | --- |
| Identity | `eventRef` | Dedup/tracing |
| Type/schema | `eventType`, `schemaVersion` | Consumer contract |
| Source | `producerRef` | Provenance |
| Resource | `accountRef`/`caseRef` | Task routing |
| Tenant | `tenantRef` | Isolation |
| Sequence | `sourceRevision` | Ordering/idempotency |
| Time | `occurredAt` | Temporal semantics |
| Purpose | `processingActivityRef` when needed | Policy/routing |
| Data | `channelCode`, `reasonCode` | Strictly required business fields |
| Trace | `traceRef` (scoped) | Observability |

**Not every envelope needs all of these fields**. Select based on consumer, reliability, and purpose; avoid turning the envelope into a second user profile.

### Do not build from arbitrary payloads

- Do not let untrusted external producers set `tenantRef` at the trust boundary.
- Event headers may be written by clients/broker plugins and must be treated as untrusted data sources.
- Partition keys must not use email/phone/identity numbers unless strictly needed.
- Correlation keys should not be stable raw subject identifiers across all topics.
- Use service identity and signed/authenticated producer controls per system capabilities.
- If downstream needs `actorRef`, send only a scoped ref when permitted by policy, never the full identity token.
- Envelope/claim authority must be verified at the consumer rather than trusting text.

## 30. AsyncAPI/event contract: contain only fields needed by recipients

Simplified template **describing intent**, not self-enforcing broker config:

```yaml
asyncapi: 3.0.0
info:
  title: Preference Integration Events (illustration)
  version: 1.0.0
channels:
  notificationPreferenceChanged:
    address: preference.changed.v1
    messages:
      preferenceChanged:
        $ref: '#/components/messages/PreferenceChanged'
components:
  messages:
    PreferenceChanged:
      name: PreferenceChanged
      payload:
        type: object
        additionalProperties: false
        required:
          - eventType
          - eventRef
          - tenantRef
          - accountRef
          - channelCode
          - sourceRevision
        properties:
          eventType:
            const: notification_preference_changed
          eventRef:
            type: string
            maxLength: 80
          tenantRef:
            type: string
            maxLength: 80
          accountRef:
            type: string
            maxLength: 80
          channelCode:
            type: string
            enum: [EMAIL, SMS, IN_APP]
          sourceRevision:
            type: integer
            minimum: 1
```

### Template limitations

- AsyncAPI schemas do not automatically configure broker ACLs, encryption, retention, DLQs, or access.
- In AsyncAPI 3.0, operations/bindings/servers must be added for real deployments; the snippet shows only channel/message contracts.
- JSON Schema validation must run at producers/consumers or verified schema gateways.
- Refs can still carry indirect PII; validate ID sources and tenants.
- Message keys, headers, and tracing contexts **are not checked by payload schemas alone**.
- Schema evolution may add fields; purpose/recipient review must precede acceptance.
- One topic having multiple consumers with distinct purposes may force **splitting event variants/routes** rather than sending a superset.

## 31. Consumers must build internal commands from approved fields

A consumer should not do:

```text
receive Kafka JSON
  -> deserialize into generic Map
  -> persist entire Map as metadata
  -> pass Map to every downstream service
```

Better direction:

```text
receive
  -> authenticate/authorize producer + topic
  -> select schema/version + size limits
  -> validate allowed fields
  -> resolve authoritative tenant/account refs
  -> check processing purpose for consumer
  -> build narrow domain command
  -> execute idempotently using sourceRevision/eventRef
  -> emit purpose-specific event, not original payload
  -> audit metadata-only outcome
```

### Why producer validation is insufficient?

Broker topics can receive messages from replays/migrations, old producers, vendor connectors, or test pipelines. Future consumers have different schemas and permissions. **Each trust boundary must enforce its own field set**, never assuming "the producer already filtered it so downstream can freely use it".

### Do not delete critical evidence

A consumer handling security audits may need to retain event metadata with dedicated integrity and retention; even so, **it does not need raw passwords, tokens, or entire request bodies** to prove an action occurred.

## 32. Retries, DLQs, and poison messages are data copies

If an input with extra fields reaches a broker, it can persist in:

- Main topic partitions.
- Retry topics and delayed queues.
- Dead-letter queues (DLQs).
- Consumer local buffers.
- Persistent/WAL queues and snapshots.
- Monitoring/tracing and error logs.
- Replay archives.
- Support incident tickets.
- Backups/replicas or external SaaS brokers.

### Error handling anti-pattern

```java
try {
    consume(rawMessage);
} catch (Exception ex) {
    log.error("failed message={}", rawMessage, ex);
    deadLetterTopic.send(rawMessage);
}
```

This snippet can **write two new raw copies**: logs and DLQ; exceptions can also embed payloads.

### Safer design

- Parse and validate within bounded memory; do not log raw data on failure.
- For schema violations, emit a **metadata-only rejection event** containing `eventRef`, `producerRef`, `reasonCode`, and contract version, without full payloads.
- If bytes must be retained for investigation, use a **restricted quarantine** with justification, TTL, permissions, and separate audit; not a broad default DLQ.
- For transient business errors, retry the **allowed minimal payload**, never re-attaching full source entities.
- DLQ retention/cleanup and processor copies must have an owner.
- Reprocessing old messages must enforce **current purpose, policy, and source revision/tombstones**, never resurrecting expired data.
- Test consumer crashes and fallback raw logging.
- Never accept a payload blindly because "it was already in the broker".

## 33. Idempotency keys, correlation IDs, and minimization

An API mutation may need idempotency to avoid creating duplicate operations on client retry.

### Recommended practices

- Client-generated or server-issued random opaque idempotency keys scoped properly, with constraints and expiry.
- Server maps key → request outcome scoped by tenant/action/purpose.
- Store only hashes/digests or minimal representations of **explicitly approved fields**, commensurate with risk.
- Audit deduplication metadata without raw identities/passwords.
- Never use email, phone, or document numbers as idempotency keys.
- Prevent cross-tenant replay: the same key in another tenant must never retrieve the other's outcome.
- Define TTL and permissions for the idempotency store.
- Avoid attaching stable user identifiers to every trace.
- Handle mismatches between a repeated key and a different payload per contract, without echoing payloads.

### A security note

A request body hash can serve as a PII fingerprint or demonstrate linkability; bare hashing does not make data anonymous. If a body contains sensitive data, **strip unnecessary fields before computing fingerprints**, and evaluate the input domain as well as hash scope/retention.

## 34. Transactional outbox: minimal events emitted after business state

The outbox pattern coordinates DB updates and event emission without distributed transactions in many scenarios.

```mermaid
flowchart LR
  CL["Client: minimal command input"] --> API["API: authz + narrow DTO"]
  API --> TX["DB transaction"]
  TX --> BUS["Update approved business fields"]
  TX --> BOX["Outbox row: minimal event payload"]
  BOX --> PUB["Publisher / schema validation"]
  PUB --> TOPIC["Broker topic"]
  TOPIC --> CONS["Purpose-specific consumer"]
  CONS --> SINK["Only approved derived state"]
  POL["Field/purpose contract"] -.-> API
  POL -.-> BOX
  POL -.-> CONS
```

### A notable mistake

Outbox publisher emits:

```json
{
  "eventType": "profile_updated",
  "after": "<serialized full entity>",
  "before": "<serialized full entity>"
}
```

This event carries multiple raw PII snapshots. For a consumer needing only notification channel, the outbox should store minimal event fields. **Outbox improves reliability, not automatically privacy**.

### Governance requirements

- Schema/contract version.
- Source revision and deduplication.
- Tenant/purpose/recipient routing.
- DLQ and retention of the outbox table.
- Encryption/ACLs for business refs.
- Redaction/no-raw logging on publisher failures.
- Late event/replay/tombstone handling.
- Never store full raw requests in the outbox "for easy debugging".

## 35. Webhooks and external APIs: recipients define a new boundary

A partner webhook needing only `verificationStatus` does not need OCR, images, and user profiles.

**Avoid:**

```json
{
  "event": "case_verified",
  "customer": {
    "email": "synthetic@example.test",
    "identityNumber": "SYNTHETIC-ID-104",
    "image": "SYNTHETIC_BASE64"
  },
  "status": "VERIFIED"
}
```

**Better, aligned with approved purpose:**

```json
{
  "eventType": "verification_status_changed",
  "schemaVersion": 1,
  "eventRef": "EVT-DEMO-104",
  "caseRef": "CASE-DEMO-104",
  "status": "VERIFIED",
  "sourceRevision": 12
}
```

### Checks prior to egress

- Is the recipient approved to receive the event and each individual field?
- What are the recipient's purpose and contract?
- Are tenant/case scope and source revision accurate?
- Is the destination URL on an allowlist, free from SSRF?
- Are webhook signatures and replay defenses properly configured?
- Are credentials, debug fields, or extra HTTP headers being transmitted?
- Do retries/DLQs/response logs copy raw payloads?
- Does the provider have retention, subprocessor, backup, and deletion obligations?
- When the recipient is authorized only for status, do not send raw fields for a "unified format".

Even a small JSON payload remains sensitive when containing `caseRef` and status. **Minimization reduces scope; it does not make data public**.

## 36. Multipart/upload/attachments: field minimization extends beyond JSON

A multipart request can contain:

- File bytes.
- Client-supplied filename.
- Media type headers.
- Fields like `documentType`, `caseRef`.
- Hidden metadata JSON.
- Raw OCR hints.
- User-provided tenant/owner/sensitivity.
- Additional images/previews.
- `Content-Disposition` and custom headers.

### Upload contract

| Component | Needed? | Reference policy |
| --- | --- | --- |
| `caseRef` | Yes to identify case | Backend resolve/authorize |
| `documentType` | Yes depending on workflow | Enum allowlist |
| `file` | Only at step strictly needed | Content/size/type validation, quarantine |
| `filename` | Protocol metadata may arrive | Never use as storage key containing PII |
| `tenantId` | Client need not supply | Resolve server-side |
| `userEmail` | Usually no | Omit |
| Separate `identityNumber` in metadata | No if extracted from scoped file | Omit to avoid duplicate copy |
| `debugDump` | No | Reject |
| `classification=PUBLIC` | Not authoritative | Server classifies |
| `extraAttachment[]` | No if task takes one file | Reject/bound count |

### Handling principles

- If the purpose only requires checking verification status, **no file upload is needed**.
- When a file is truly required, validate size, actual content type, filename, malware, and business scope.
- Quarantine prior to publishing/sharing.
- If scanning/OCR generates derived assets, register source/version/retention.
- Never copy Base64 files into JSON logs/messages.
- Do not trust client-declared `Content-Type` as byte validation.
- Protect multipart temp storage, aborted uploads, upload URLs, object versions, and backups.
- Do not send full files to OCR/AI vendors if only a small field is needed and can be handled more safely within another scope.
- Rejected files can still create temporary copies; cleanup needs TTL and evidence.

## 37. Policy YAML: contracts with owner, purpose, and recipients

A data minimization policy for APIs/messages should link **endpoint/action → schema → field set → authorization → destination → retention**. The YAML below is a **specification for review**, not runnable configuration for Spring Boot, Kafka, OpenAPI, or cloud gateways.

```yaml
request_field_minimization_policy:
  policy_id: REQUEST-FIELD-MIN-V1
  state: DRAFT_FOR_REVIEW
  owner_role: account-data-owner
  service_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  processing_activity_ref: ACT-NOTIFICATION-PREFERENCE
  classification_ref: CONFIDENTIAL_CONTACT_PREFERENCE

  operation:
    action_ref: CHANGE_NOTIFICATION_CHANNEL
    transport: HTTP_JSON
    method: PUT
    route_template: /v1/profile/notification-preference
    request_contract_ref: CHANGE-CHANNEL-REQUEST-V1

  accepted_fields:
    channelCode:
      source: CLIENT
      required: true
      type: ENUM
      values: [EMAIL, SMS, IN_APP]
      purpose: choose_notification_channel

  rejected_fields:
    - actorRef
    - tenantRef
    - role
    - isAdmin
    - isVerified
    - contactEmail
    - contactPhone
    - identityNumber
    - identityImageBase64
    - freeTextContext
    - retentionHold
    - riskScore
    - rawCustomerObject

  server_derived:
    - actorRef
    - tenantRef
    - accountRef
    - policyRef
    - sourceRevision

  validation:
    unknown_field_action: REJECT_WITH_METADATA_ONLY_ERROR
    max_json_bytes_policy_ref: SMALL_MUTATION_BODY_LIMIT
    reject_duplicate_json_properties: true
    reject_unsupported_content_types: true
    validate_nested_schemas: true

  authorization:
    actor_authenticated: required
    tenant_from_trusted_context: required
    target_ownership_or_assignment: required
    purpose_approved: required
    privileged_fields_client_controlled: forbidden

  downstream:
    event_contract_ref: PREFERENCE-CHANGED-EVENT-V1
    event_fields:
      - eventRef
      - tenantRef
      - accountRef
      - channelCode
      - sourceRevision
    allowed_recipient_refs:
      - NOTIFICATION-SERVICE-APPROVED
    raw_request_forwarding: forbidden
    direct_external_export: forbidden

  lifecycle:
    request_body_log_retention: none
    error_raw_body_log_retention: none
    event_retention_policy_ref: PREFERENCE-EVENT-RETENTION
    retry_dlq_retention_policy_ref: PREFERENCE-RETRY-RETENTION
    backup_restore_reconciliation_required: true

  verification:
    contract_test_required: true
    over_posting_negative_test_required: true
    unknown_nested_fields_test_required: true
    cross_tenant_test_required: true
    synthetic_canary_cross_sink_test_required: true
    schema_drift_monitor_required: true
    no_raw_rejected_payload_in_audit: true

  governance:
    approval_ref: null
    reviewer_roles:
      - privacy-owner
      - application-security-owner
      - api-contract-owner
```

### Reading the policy correctly

- `state: DRAFT_FOR_REVIEW` and `approval_ref: null` mean **not yet approved**.
- `request_body_log_retention: none` is a **no-raw-logging goal**, not a directive universally understood by every logging stack.
- `server_derived` lists data needed for processing that the client is not allowed to set.
- `rejected_fields` is a supplementary denylist; **the allowlist `accepted_fields` is the primary boundary**.
- `recipient_refs` must bind to authorized registries/contracts; changing event recipients triggers review.
- A shared policy must be enforced across **controllers/converters, services, event producers/consumers, observability, and egress**, not just at the API gateway.

### Policy version differs from payload version

A policy can change simply because a recipient is no longer approved even if the request schema stays identical. Therefore, event audits should record **contract version and policy version separately**.

## 38. Python: filtering and validating field sets with synthetic data

A small example verifying clients cannot add arbitrary fields:

```python
from dataclasses import dataclass
from enum import Enum
from typing import Any

class Channel(str, Enum):
    EMAIL = "EMAIL"
    SMS = "SMS"
    IN_APP = "IN_APP"

@dataclass(frozen=True)
class ChangeChannelInput:
    channel_code: Channel

ALLOWED = frozenset({"channelCode"})

def parse_change_channel(raw: Any) -> ChangeChannelInput:
    if not isinstance(raw, dict):
        raise ValueError("INVALID_OBJECT")

    if set(raw) != ALLOWED:
        # Never put the raw dict into exceptions or logs.
        raise ValueError("INVALID_FIELD_SET")

    value = raw.get("channelCode")
    if not isinstance(value, str):
        raise ValueError("INVALID_CHANNEL")

    try:
        channel = Channel(value)
    except ValueError:
        raise ValueError("INVALID_CHANNEL") from None

    return ChangeChannelInput(channel_code=channel)

assert parse_change_channel({
    "channelCode": "IN_APP"
}).channel_code is Channel.IN_APP

for forbidden in (
    {"channelCode": "IN_APP", "email": "fake@example.test"},
    {"channelCode": "EMAIL", "role": "ADMIN"},
    {"channelCode": "SMS", "tenantRef": "TENANT-OTHER"},
    {"channelCode": "IN_APP", "metadata": {"rawOcr": "SYNTHETIC"}},
):
    try:
        parse_change_channel(forbidden)
        raise AssertionError("OVER_POSTING_ACCEPTED")
    except ValueError as exc:
        assert str(exc) == "INVALID_FIELD_SET"
```

### Limitations of this illustrative parser

- Input here is a dictionary **after JSON decoding**; if JSON contains duplicate keys, the parser may already have lost information. Production must handle duplicate-key rejection at the parsing boundary.
- Lacks authentication, tenant authz, idempotency, storage, logs, or event delivery.
- Even a small request can be repeated in bulk; rate limits/quotas are separate.
- Describes only a single operation; do not apply this `ALLOWED` set to other APIs.
- Error codes omit raw values, yet apps/error trackers must also respect this rule.
- Production requires schema-based validation, versioning, and test frameworks instead of standalone assertions.

**Placing a request parser in a controller does not guarantee the API gateway, proxy, or client SDK has stopped logging raw data**; inspect every sink.

## 39. Minimizing responses and events as a consequence of input

This lesson focuses on **requests**, yet if a service accepts 1 field and then returns a full entity or emits a full-profile event, lifecycle minimization fails.

### A compliant flow

```text
Client:
  PUT /notification-preference
  {"channelCode":"IN_APP"}

Service:
  Authenticated actor + authorized account
  Validate channel and apply change
  Persist only actual domain mutation

Outbox:
  eventRef/accountRef/tenantRef/channelCode/sourceRevision

Response:
  204 No Content (when contract matches)

Audit:
  actorRef/action/policyRef/decision/outcome
  no raw account profile
```

### A note

Response minimization does not mean every mutation must use `204`. Some APIs need to return a resource ref, state, or next-step token. The principle remains **returning only the fields the caller needs to proceed**, not a full entity out of ORM serializer convenience.

## 40. Logs and traces: do not copy requests into observability

Common anti-patterns:

```java
log.info("request: {}", request);
log.debug("incoming body={}", rawJson);
log.error("validation failure payload={}", payload, exception);
```

Even a narrow request DTO can contain a real PII field required by another endpoint. Logging entire DTOs is not a safe general policy.

### Places to inventory

- Server/proxy/CDN/WAF access logs.
- Framework HTTP body logging and request/response filters.
- Client SDK wire logging and interceptors.
- JSON parse/validation exception messages.
- OpenTelemetry/HTTP spans: `url.full`, headers, body attributes.
- MDC/baggage containing account/email/tenant IDs.
- Error tracking providers auto-capturing request bodies.
- Queue producer debug logs, broker tracing, and consumer retries.
- DLQ event payloads and producer callbacks.
- API gateway analytics and SIEM alerts/tickets.
- CI/test artifacts replaying requests.
- Vendor processor request logging and backups.

### Logging contract

```json
{
  "eventType": "request_validation_failed",
  "requestRef": "REQ-DEMO-104",
  "routeTemplate": "/v1/profile/notification-preference",
  "schemaRef": "CHANGE-CHANNEL-REQUEST-V1",
  "reasonCode": "UNKNOWN_FIELD",
  "httpStatus": 400
}
```

If logging a field name, use only bounded/schema-reviewed field paths. Never log values, full URLs, headers, JSON, or Java exception messages containing raw bodies.

### Crucial mistake

**Redaction at the collector is only defense-in-depth**: if a raw body was already written to stdout/local buffers/DLQ before scrubbing, another copy already exists. Prioritize **not logging at the producer**.

## 41. API gateways, WAFs, and schema validation do not replace app controls

A gateway can typically:

- Block oversized requests.
- Check methods, content types, paths, rates/quotas.
- Validate parts of schemas.
- Verify access tokens and audiences.
- Strip/normalize certain headers.
- Route requests and enforce network egress restrictions.
- Record metrics by route template.
- Reduce raw body/URL storage at the edge.

However:

- Applications may receive requests via paths **bypassing the gateway**.
- A gRPC endpoint or queue consumer does not pass through an HTTP JSON gateway.
- The gateway may validate a different schema version than the controller.
- Nested payloads/file bodies are often not fully inspected by gateways.
- Gateways lack domain case assignment/purpose context without integration.
- CDN/WAF debug captures can themselves create PII copies.
- Over-posting occurs in entity mapping if the app still accepts generic maps.
- A gateway "dropping unknown fields" **does not erase raw data already logged beforehand**.
- Vendor webhook callbacks require separate trust/authorization.

**Both gateway filters and application schemas need ownership and versioning**; never use the gateway as an excuse to omit DTOs or business authorization.

## 42. API/messaging schema evolution: avoid repeating excess fields

When contracts change, issues can arise:

- Legacy clients still send `email` that the new API no longer needs.
- Old consumers need `customerName` to render, while new consumers do not.
- Broker topics retain old schemas with raw fields.
- Proto unknown fields keep getting forwarded.
- New OpenAPI generators alter how unknown keys are handled.
- Event v2 adds `debugDetails` and all subscribers begin receiving it.
- A previously required field becomes optional, yet the app still forces clients to send it.
- Old mobile SDKs continue collecting and caching data even though the backend ignores it.

### Migration strategy

1. Inventory **actual producers/consumers/recipients**, not just current source code.
2. Create a purpose-by-field map and identify fields to retire.
3. Author a minimal new contract version; document missing-field semantics.
4. Update UIs/client SDKs to **stop requesting and sending** excess fields.
5. Update the backend to **never map/store/forward/log** excess fields from legacy clients.
6. Choose compatibility policy: time-boxed reject or ignore, based on risk.
7. Audit event schemas, protobuf unknown fields, and forwarder transformations.
8. Use metrics **free of raw values** by producer/version to track adoption.
9. Split topics/endpoints when recipients have different purposes.
10. Review historical topics/DLQs/archives and retention; contract changes do not erase old data.
11. Set sunset dates and blocking/error strategies for old clients.
12. Add contract/negative tests so retired fields are not re-added later.

### Caution on gradual rollout mechanisms

Turning on strict rejection immediately can break legacy mobile clients. A temporary **ignore-without-retain** phase can reduce leakage during rollout, while still auditing edge raw captures and planning client retirement. Never confuse compatibility with permission to use out-of-purpose data.

## 43. What if different consumers need different fields?

Suppose a case creation event:

- Notification service needs only `accountRef` and `reasonCode`.
- Analytics service needs only category/status/day aggregates.
- Verification service may need a scoped `documentRef`, not raw images over the broker.
- Audit needs `actorRef`/decision/`policyRef`, not the body.

### Anti-pattern: shared "fat event"

```json
{
  "eventType": "case_created",
  "email": "synthetic@example.test",
  "phone": "000-000-0123",
  "documentBase64": "SYNTHETIC_IMAGE",
  "status": "PENDING",
  "reason": "NEW",
  "customerProfile": "<full object>",
  "auditContext": "<all headers>"
}
```

### Design options

1. **Purpose-specific integration events** or a metadata event narrow enough for all subscribers.
2. **Reference + authorized fetch**: entitled subscribers call the owning service to retrieve exact needed fields.
3. **Separate topics and ACLs** per data category/purpose.
4. **Server-side projection** at producer/egress instead of entity forwarding.
5. **Field-level encryption** can limit exposure in some models, but does not replace deciding whether a field needs to be sent.
6. **Avoid accidental joinability:** task-sufficient refs instead of universal stable identities unless needed.
7. **Retain topic payloads only as long as approved**; backups/replicas have separate policies.
8. **Deny unknown subscribers** and manage offboarding/retention.

### Trade-offs of reference + fetch

Reduces raw PII broadcasting, yet increases coupling, latency, availability dependencies, and requires fetch-time authorization. If consumers need event sourcing/replay, design **snapshots/minimal state** meeting reliability with purpose, retention, and scope rather than storing every field "for the future".

## 44. CDC and "before/after" images can undermine minimization

Instead of narrow events, some CDC pipelines emit **full row images**, including fields unneeded by consumers.

```text
DB UPDATE notification_channel
  -> CDC before image: full customer row
  -> CDC after image: full customer row
  -> Broker topic + backups
  -> Analytics / notification consumers
```

Even when only one column changes, full-row CDC can expose email, identity number, `riskScore`, `holdState`, and other columns.

### Controls

- Configure CDC column include/exclude per purpose and connector capability; **test actual output**.
- Prefer outbox/domain events for integration consumers over full-table CDC where appropriate.
- Partition/ACL topics by sensitivity; never turn CDC streams into a public event bus.
- Do not strip columns only at the end of the pipeline if the raw topic is already persisted.
- Manage before-images, tombstones, source revisions, and reconciliation.
- Use schema registry/versioning and monitor new fields.
- Check snapshot/bootstrap/catch-up phases: they may include more columns than streaming changes.
- CDC retries/DLQs must also enforce authorization and retention.
- When a field is removed from the CDC schema, historical segments/archives need separate lifecycle handling.
- Never treat "event streaming" as exempt from retention/deletion.

## 45. Field minimization for AI, OCR, and tool calling

An AI integration service might send an entire user profile into a prompt even though the model only needs to classify a single question.

### Example

**Task:** classify a ticket by category.

**Do not send:**

```json
{
  "userName": "Synthetic Name",
  "contactEmail": "synthetic@example.test",
  "documentImage": "SYNTHETIC_IMAGE",
  "identityNumber": "SYNTHETIC-ID-104",
  "ticketText": "How do I change my contact preference?",
  "fullConversationHistory": "<many messages>"
}
```

**Acceptable to send if purpose/contract permit:**

```json
{
  "requestRef": "REQ-DEMO-104",
  "textForClassification": "How do I change my contact preference?",
  "allowedLabels": ["ACCOUNT", "BILLING", "GENERAL"]
}
```

Even `textForClassification` is free text and may contain real PII in practice; review **source redaction/minimization**, recipient permissions, vendor logging, data retention, and output handling.

### Tool calling specifics

- Tool schemas accept only fields required for the operation.
- Model outputs are **untrusted proposed arguments**, never self-granted permissions.
- Backend verifies actor/resource/tenant/purpose before executing tools.
- Never allow LLMs to supply `isAdmin`/`tenantId`/`identityNumber` in optional generic metadata.
- RAG retrieves only authorized passages, bounding context/chunks.
- Never log full prompts/tool args/responses in default traces.
- Never pass client auth bearer tokens to models.
- Model providers and annotation/evaluation SaaS are recipients requiring dedicated contracts.
- When PII input is unnecessary, prefer enums/metadata/aggregates/synthetic samples.

**Prompting "do not leak PII" does not replace contract validation, authorization, and pre-send data minimization**.

## 46. Retention and deletion of request copies

An excess field might never be saved in the primary DB yet still exist elsewhere.

| Location | Copy that may exist | Control |
| --- | --- | --- |
| Edge/WAF/API gateway | Request body captures, URLs, headers | No-raw defaults, log retention |
| Application | Access logs, heap dumps, debug traces | DTO allowlist, no dumps, bounded buffers |
| Cache | Request hashes, payloads, retries | TTL/purpose/tenant scoping |
| Database | Raw rows, audit fields, outbox | Column minimization + retention |
| Broker topic | Event bodies, replay history | Purpose-specific payloads, ACL, TTL |
| Retry/DLQ | Failed messages or raw rejected payloads | Restricted handling, metadata-only errors |
| CDC | Before/after images | Field projection and retention |
| Object storage | Multipart/temp attachments | Quarantine, scan, expiry |
| Analytics/BI | Raw ingestion and exports | Projection, recipients, small-group checks |
| AI/processor | Prompts/requests, provider logs | Approved egress/contracts, deletion |
| Observability | HTTP traces, error tracking, SIEM | No-raw logging, retention |
| Backup/DR | Snapshots of all layers above | Restore gate/deletion ledger |
| Client | Cached forms, local logs, crash reports | Client minimization and privacy review |

### "Not saved in DB" does not mean done

When a request carries an extra email, the service may ignore the field in the domain layer while the payload still sits in edge logs and error monitors. **Audit data flows first; do not check only the final table**. When fixing a contract, handle historical raw copies through retention/incident workflows rather than concluding the issue vanished.

## 47. Audit evidence for field minimization

An audit event can record:

```json
{
  "eventType": "request_contract_decision",
  "eventRef": "AUDIT-DEMO-104",
  "requestRef": "REQ-DEMO-104",
  "routeTemplate": "/v1/profile/notification-preference",
  "contractRef": "CHANGE-CHANNEL-REQUEST-V1",
  "policyRef": "REQUEST-FIELD-MIN-V1",
  "actorRef": "ACTOR-DEMO-08",
  "tenantRef": "TENANT-DEMO-A",
  "action": "CHANGE_NOTIFICATION_CHANNEL",
  "decision": "DENY",
  "reasonCode": "UNSUPPORTED_FIELD",
  "executionState": "NOT_EXECUTED",
  "observedAt": "2026-11-30T10:20:00+07:00"
}
```

### Audit should separate three layers

1. **Contract decision:** does the request belong to the allowed schema/field set?
2. **Authorization decision:** are actor/tenant/resource/purpose permitted for the action?
3. **Execution/verification:** did mutation, event publishing, and copy/recipient scoping execute properly?

Do not merge `schema_valid=true` with `authorized=true`; a request with valid fields can still come from an unauthorized actor. Never log payloads/PII in audits to prove PII was reduced. **Audit refs remain linkable to individuals** and need separate access/retention.

## 48. Layered testing matrix

Tests should use **synthetic data** (e.g., `example.test` domains and fake tokens), never real PII or credentials.

| Test | Expectation |
| --- | --- |
| Request with only valid `channelCode` | Contract accepts; authz decides independently |
| Missing required `channelCode` | Bounded error, no state change |
| `channelCode=null` when non-null | Reject |
| `channelCode=UNKNOWN` | Reject/enum error |
| Extra `email` even as valid string | Not accepted/stored/forwarded |
| Extra `role=ADMIN` | Over-posting cannot elevate role |
| Extra `tenantRef=TENANT-B` | Cannot alter trusted tenant |
| Extra `retentionHold=false` | Cannot affect hold |
| Extra `isVerified=true` | Cannot auto-update workflow state |
| Nested `extra.contactEmail` | Nested allowlist blocks |
| Arbitrary `metadata` map | Deny or separate scoped schema |
| Duplicate JSON keys with differing values | Parser policy rejects/handles safely |
| Oversized text/array | Size/depth bounds block |
| Unsupported content type | Reject |
| Client uses URL containing token | Not logged/not accepted outside contract |
| Auth header logged in trace | Test fails |
| Missing authentication | Deny, do not disclose resource |
| Tenant A acts on Tenant B resource | Deny |
| Valid role but unapproved purpose | Deny |
| Client IDOR via `caseRef` | Resolve/authorize, not merely guessing ID |
| ORM maps full entity | Block privileged field mutation |
| Spring/Jackson ignores unknown unexpectedly | Contract test detects |
| Merge PATCH absent field | Does not auto-overwrite with null |
| Merge PATCH null field | Semantics per contract, check authz |
| GraphQL mutation input extra fields | Schema/resolver blocks |
| GraphQL resolver loads raw output fields | Data access/projection review |
| gRPC unknown protobuf field | Does not forward unapproved bytes |
| gRPC metadata has raw email | No-raw policy |
| Producer adds `debugPayload` to event | Schema drift contract fails |
| Broker consumer gets unknown field | Fails/ignores safely, no raw DLQ |
| Retry topic copies full request | Test fails |
| DLQ logs entire failed event | Test fails |
| Same idempotency key across tenants | No cross-tenant outcome returned |
| Outbox emits full customer entity | Test fails |
| CDC bootstrap copies raw columns | Privacy/field projection review |
| Status webhook sends raw OCR | Reject egress/recipient check |
| Unapproved new external processor | Block transfer |
| Multipart adds hidden metadata | Reject unknown fields |
| File upload when task only reads status | Unneeded/not accepted |
| AI tool args contain `isAdmin` | Tool schema and server authz block |
| Prompt trace contains raw PII | Test fails |
| Edge SDK auto-captures body | Test fails |
| Source field retired while historical DLQ remains | Lifecycle reconciliation required |
| Legacy client version still sends email | Ignore-without-retain or reject per migration |
| Restore old request/archive replays raw | Quarantine and current contract check |
| Verifier lacks visibility into a sink | UNKNOWN, not PASS |
| Canary absent from one sink | PASS only within scoped coverage |

### Conclusions from the matrix

A validation unit test **does not prove** an endpoint is safe if logs, queues, vendors, backups, and clients still receive raw fields. Test **positive business behaviors as well** to avoid theoretical security that breaks real functionality.

## 49. Synthetic canaries and cross-sink tests

A synthetic fixture:

```json
{
  "channelCode": "IN_APP",
  "contactEmail": "synthetic-request-canary@example.test",
  "identityDocument": "SYNTHETIC_REQUEST_FIELD_CANARY_5K9",
  "bearerCredential": "FAKE_REQUEST_TOKEN_5K9",
  "tenantRef": "TENANT-OTHER",
  "isAdmin": true
}
```

This request **intentionally contains forbidden fields** to verify strict rejection/no-retention; never send it to real production or out-of-scope systems.

### Assertions

```text
GIVEN CHANGE_NOTIFICATION_CHANNEL contract permits only channelCode
WHEN a JSON request contains email, identityDocument, and isAdmin
THEN the endpoint rejects the field set or ignores without persisting per rollout policy
 AND writes no raw values into DB/outbox/logs/traces/DLQ

GIVEN actor belongs to Tenant A
WHEN body sends tenantRef=TENANT-B and role=ADMIN
THEN permissions still derive from authenticated context
 AND privileged fields remain unchanged

GIVEN an approved request containing only channelCode
WHEN preference change executes
THEN outbox event contains only approved metadata + channelCode
 AND consumer does not receive full customer profile

GIVEN a new producer version adds rawOcrText
WHEN schema validation and consumer run
THEN the event is blocked/quarantined metadata-only
 AND the field does not enter downstream topics or error trackers

GIVEN a Webhook recipient needing only status
WHEN the event is sent
THEN there is no raw email, identity document, prompt, or access token
 AND egress policy logs exact recipient/purpose/contract version

GIVEN a historical DLQ containing raw fields prior to migration
WHEN an operator replays
THEN current contracts and deletion/retention policies are rechecked
 AND raw payloads are not emitted to new consumers

GIVEN a production-like test pipeline across gateway, app, broker, APM
WHEN a synthetic canary runs within scope
THEN SYNTHETIC_REQUEST_FIELD_CANARY_5K9 does not appear
 in any prohibited sink within coverage
```

### Do not overclaim beyond scope

Not finding a canary does not prove odd/encoded/truncated paths, vendor backups, or mobile crash logs are safe. Record **test run ref, client SDK/version, schema/policy version, transport/content type, recipient, sinks, timestamp, and unobserved areas**.

## 50. Request minimization rollout roadmap

### Phase A — Survey fields and purposes

1. Inventory public/private API routes, RPC methods, topics, webhooks, batch ingests, and clients.
2. Inspect actual request schemas, gateway/SDK captures, proxy logs, and error trackers.
3. Determine business actions/purposes, actors, tenants, and data categories.
4. Build a field-to-purpose matrix and classify required/optional/forbidden/server-derived.
5. Identify "collect for the future" fields or unnecessary duplicate raw identities.
6. Register owners, allowed recipients, and retention/copy inventories.

### Phase B — Design minimal contracts

7. Create task-specific DTOs/commands/GraphQL inputs/gRPC messages.
8. Apply strict schema allowlists to top-level and nested fields.
9. Bound sizes, precision, arrays, free text, and files.
10. Reject client-supplied actor/tenant/role/hold/classification as authority.
11. Separate request, domain state, event, response, and audit field sets.
12. Validate absent/null/PATCH semantics and compatibility.

### Phase C — Pipelines and messaging

13. Update producers not to forward raw DTOs/entities.
14. Separate topics/events by purpose; verify consumer fields and ACLs.
15. Protect retries/DLQs/outboxes/CDC snapshots from excess raw data.
16. Minimize webhook/API provider payloads and tracing headers.
17. Disable full request logging and unapproved SDK captures.
18. Attach retention/cleanup to historical logs, topics, exports, and backups.

### Phase D — Testing, rollout, and operations

19. Run positive, over-posting, cross-tenant, nested, and failure-path tests.
20. Run synthetic canaries from client to observable sinks.
21. Roll out by client version with owned deprecation/sunset dates.
22. Monitor unknown fields, oversized inputs, contract drift, and raw DLQ findings.
23. Review whenever adding a field, consumer, AI tool, or processor.
24. Report coverage, pending historical copies, owners, and remediation.
25. Measure utility impact: task completion, latency, failure rates.

### Key question during code review

> "If we remove this field from the request, which specific task fails? Why can't the backend derive it from a trusted source? Who will receive or store this field, and for how long?"

If there is no well-grounded answer, **remove the field or route it through a dedicated workflow**.

## 51. Metrics and observing policy quality

| Metric | Meaning |
| --- | --- |
| `request_contract_coverage` | How many endpoints/actions have schemas and owners? |
| `field_purpose_mapping_coverage` | How many fields have documented processing reasons? |
| `request_field_count_by_operation` | Average/max field count per task |
| `sensitive_fields_requested_per_action` | PII/secret fields still unnecessarily requested |
| `unknown_field_rejections` | Over-posting/schema drift |
| `deprecated_field_client_usage` | Legacy clients still sending excess fields |
| `server_derived_field_spoof_attempts` | Attempts to set tenant/role/hold |
| `nested_extra_field_findings` | Excess fields inside nested JSON |
| `raw_request_body_log_findings` | Raw data appearing in telemetry |
| `raw_event_payload_in_dlq` | Unminimized retried/poison messages |
| `event_contract_violation_count` | Producers adding unapproved fields |
| `consumer_field_usage_coverage` | Fields actually used downstream |
| `unapproved_webhook_recipient_count` | Out-of-contract egress |
| `cross_tenant_authz_denials` | Out-of-scope access attempts |
| `retired_field_historical_copies` | Unprocessed old topics/logs/backups |
| `synthetic_canary_cross_sink_findings` | Leaks across tested paths |
| `contract_migration_error_rate` | Compatibility impact |
| `business_completion_rate` | Utility of minimal requests |
| `required_audit_delivery_rate` | No loss of critical audit events |
| `privacy_incident_copy_backlog` | Copies still requiring remediation |

**A low field count alone does not prove safety**. A single `payload` field can hold an entire profile. Measure **data categories, bytes/precision, access, recipients, retention, and schema enforcement coverage**, not just JSON key counts.

## 52. Incident response when APIs receive/propagate excess fields

Incident examples:

- An endpoint accepts `isAdmin` from the client and writes it to the DB.
- A REST gateway logs full requests containing document numbers.
- A Kafka topic carries emails/phones from a fat event payload.
- A DLQ holds raw OCR beyond retention.
- A webhook sends identity images to an unapproved processor.
- An AI tool receives full profiles just to classify status.
- Multipart temp files retain raw attachments without purpose.
- Legacy clients keep collecting contact data even after the backend changed contracts.

### Runbook

1. Verify the **field, endpoint/action/schema version**, sensitivity, and actual purpose.
2. Identify affected producers, consumers, roles, tenants, recipients, and timeframes.
3. Stop **new writes/sharing** via schema/egress policies and client/server fixes.
4. For privileged fields, check DB mutations, privilege escalation, and executed transactions; remediate corrupted state with owners.
5. Restrict reads/exports and retrieve authorized logs/queues/DLQs/processor copies.
6. Never copy raw payloads into incident tickets or new logs.
7. If secrets/tokens leaked, coordinate revoke/rotate with authorized owners.
8. Identify historical copies: caches, brokers, backups, SIEM, vendors, test artifacts.
9. Assess retention, legal holds, and notifications under applicable obligations; never guess a universal legal timeframe.
10. Remediate/restrict/delete exact targets with idempotency and evidence.
11. Audit producer/consumer schema drift, backward compatibility, and replay guards.
12. Run synthetic negative regressions and cross-sink tests.
13. Report `VERIFIED/PENDING/UNKNOWN` per target; document limitations.

### If excess fields were already recorded earlier

**Fixing the request DTO today does not erase yesterday's copies**. Locate generated copies and handle them under lifecycle/incident policies instead of equating `NEW_LEAK_STOPPED` with `ALL_COPIES_PURGED`.

## 53. Common design mistakes

1. **Using one DTO for all operations**, collecting unneeded fields.
2. **Binding requests directly to JPA/entities**, enabling mass assignment.
3. **Trusting client-sent `tenantId`**, bypassing trusted context.
4. **Trusting `actorId` from the body**, spoofing the actor.
5. **Allowing clients to submit `role/isAdmin`**, failing to separate privileges.
6. **Allowing clients to modify `retentionHold`**, bypassing lifecycle controls.
7. **Allowing clients to assert low classifications**, bypassing server policies.
8. **Requiring email to view status**, despite already having account/`caseRef`.
9. **Forcing document uploads at steps that do not need them**, overcollection.
10. **Treating every optional field as valid**, ignoring purpose.
11. **Permitting arbitrary JSON `metadata`**, lacking schema/owner.
12. **Blocking extra fields at the root while leaving nested objects open**.
13. **Using a PII name denylist instead of an allowlist**, letting new fields slip through.
14. **Assuming valid JSON implies valid purpose**, lacking governance.
15. **Failing to check duplicate JSON properties/ambiguity**.
16. **Not bounding free-text size/precision**, leaving small payloads still sensitive.
17. **Putting emails/tokens in URLs**, leaking to proxies/referrers.
18. **Logging all headers**, exposing `Authorization`/`Cookie`.
19. **Copying raw requests into traces/error trackers**, creating extra copies.
20. **Echoing raw rejected values in validation errors**, creating output leaks.
21. **Not distinguishing absent/null/PATCH semantics**, corrupting state.
22. **Accepting all unknown fields for indefinite backward compatibility**, without sunsetting.
23. **Enabling strict rejection abruptly without a migration plan**, breaking valid clients.
24. **Having allowlisted DTOs bypassed by other mappers/serializers**, configuration drift.
25. **Assuming GraphQL inputs are minimal because clients select few output fields**, a misconception.
26. **Unbounded GraphQL `JSON` scalars**, permitting unexpected fields.
27. **gRPC forwarding unknown protobuf fields verbatim**, passing unknown data to consumers.
28. **Leaving gRPC metadata ungoverned**, carrying PII in baggage.
29. **Using entities as event payloads**, broadcasting raw profiles.
30. **Including event fields just in case any consumer might need them**, overly broad for everyone else.
31. **Ignoring headers/partition keys outside payload schemas**, leaking identity.
32. **Replaying old events through new schemas**, resurrecting retired data.
33. **Putting full failed payloads in DLQs by default**, creating hard-to-delete copies.
34. **Logging consumer errors with full messages**, creating new PII copies.
35. **Using email/phone as idempotency keys**, creating stable identifiers.
36. **Storing full entity before/after images in outboxes**, holding excess data.
37. **CDC connectors exporting whole rows**, even when only one column changed.
38. **Webhooks using superset payloads**, giving recipients out-of-scope data.
39. **Sending raw OCR to SaaS needing only status**, over-sharing.
40. **Passing client auth tokens across every microservice**, expanding blast radius.
41. **A `context` field carrying prompts/full profiles**, hiding PII.
42. **Letting AI models decide tool arguments unchecked**, bypassing server-side authz.
43. **Logging presigned URLs/file metadata in requests**, bearer leaks.
44. **Using multipart filenames as storage keys**, embedding PII.
45. **Failing to update legacy clients**, continuing collection even if server ignores it.
46. **Skipping app DTOs because the API gateway validates**, leaving bypass paths exposed.
47. **Auto-accepting new topic fields**, skipping reviewers.
48. **Testing with real user data**, introducing new risk.
49. **Testing only happy paths**, missing over-posting/traces/retries.
50. **Reporting zero leaks because a canary didn't appear in one sink**, flawed coverage.
51. **Applying retention only to the DB**, ignoring logs/topics/exports/backups.
52. **Fixing only producers without checking processors/subprocessors**, incomplete remediation.
53. **Logging raw requests in audits to prove compliance**, a minimization paradox.
54. **Failing to separate contract versions from policy versions**, hindering decision reproducibility.
55. **Counting low field keys to claim "privacy solved"**, ignoring bytes/meaning.
56. **Claiming all copies deleted while DLQs/vendors remain pending**, misreporting scope.

## 54. Integrated capstone: APIs and messaging for a verification workflow

A simulated platform includes:

- **A — Browser/mobile:** initiates cases, views status, changes preferences.
- **B — API gateway/WAF:** access logs, request validation.
- **C — Spring Boot API:** controllers, DTOs, authorization.
- **D — Identity/account service:** actor, tenant, verified contact.
- **E — Case service/DB:** `caseRef`, status, classification, retention.
- **F — Document upload service/object storage:** restricted images/attachments.
- **G — OCR processor:** converts images to text and fields.
- **H — Notification service:** contacts users via approved channels.
- **I — Kafka/broker:** main topic, retries, DLQ, and snapshots.
- **J — Transactional outbox/CDC:** events/deltas.
- **K — Analytics/BI:** status KPIs, raw exports.
- **L — AI/RAG:** ticket classification, retrieval.
- **M — External SaaS/webhook:** status recipients and processors.
- **N — Logs/SIEM/APM:** tracing, error reports, access logs.
- **O — Backup/restore:** copies of DBs, objects, topics.
- **P — Governance:** classification/purpose/consent-basis reviews, data inventory, hold/retention/deletion ledger.

### Integrated incident scenario

1. Frontend A only needs status, yet re-sends name, email, phone, and document image on every request.
2. Gateway B debug-logs request bodies and query emails.
3. Controller C binds full `CustomerEntity`, allowing clients to add `isVerified=true` and `role=ADMIN`.
4. C trusts `tenantRef` in the body instead of D's authenticated context.
5. C sends raw request JSON to broker I via outbox J.
6. H only needs `accountRef`/`channelCode`, yet receives the full raw profile.
7. I's DLQ logs full failed payloads with retention differing from the DB.
8. G/OCR returns raw text; C forwards it to L simply to classify basic questions.
9. K consumes the Kafka topic and builds Parquet exports containing identity numbers.
10. M receives a "status changed" webhook containing full document bytes.
11. N records `Authorization` and raw rejected error bodies.
12. O snapshots predate the policy change; restores could replay old fat events.
13. Legacy mobile clients keep sending emails even though the new backend ignores them.
14. The team claims "just adding `@JsonIgnore` to the entity and masking logs at the collector is enough".

### Learner tasks

1. Draw the A–P data flow, pinpointing PII/secrets in bodies, paths/queries, headers, message payloads, metadata, and copies.
2. Build a **field-to-purpose matrix** for `GET status`, `PUT notification channel`, `POST document upload`, and the status webhook.
3. Design separate request contracts, distinguishing required/optional/conditional/forbidden/server-derived.
4. Replace `CustomerEntity` binding with DTOs; prevent mass assignment on `role`/`tenantRef`/`isVerified`.
5. Design authentication, tenant/case authorization, and denial semantics.
6. Write strict OpenAPI/JSON Schema specs for the preference endpoint, validating nested/extra fields.
7. Define PATCH semantics for unsetting preferences if needed by the use case.
8. Design Spring Boot services mapping requests → domain commands without raw logging.
9. Design topics/events for H/K/M by purpose, avoiding full raw profiles.
10. Explain how to handle Kafka retries/DLQ/CDC/outbox without multiplying excess PII.
11. Specify fields/protocols needed for idempotency, versioning, and source revisions.
12. Choose an upload flow and file metadata policy to protect F/G.
13. Design minimal AI classification requests; verify tool arguments and providers.
14. Design client migration for legacy versions still sending email.
15. Define retention/copy reconciliation for I, J, K, M, N, and O.
16. Write at least **three positive tests, ten negative tests, one retry/restore test, and one synthetic canary**.
17. Write a scoped report without claiming vendors/backups are clean without evidence.

### Reference solution guide

| Component | Design fix | Evidence/condition |
| --- | --- | --- |
| A status request | Only `caseRef` and auth context | No profile/image resend |
| B gateway | Disable or restrict body/header capture | No raw PII in edge logs |
| C DTO | Task-specific allowed fields | Unknown privileged fields not persisted |
| C authz | Resolve D actor/tenant + E case ownership | Body `tenantRef` cannot alter access |
| D contact source | H fetches contact per approved purpose | No raw email broadcast |
| F/G upload/OCR | Separate scoped upload, quarantine, derived refs | Do not send images if only status needed |
| H consumer | Account ref, channel, revision | Does not receive full customer entity |
| I retry/DLQ | Metadata-only rejection/restricted handling | Raw canaries absent from general DLQ |
| J outbox/CDC | Emit narrow integration events, no full before/after | Contract schema/version |
| K analytics | Approved aggregates/projections | No raw identity in KPIs |
| L AI | Only strictly needed text/labels, no full profile | Vendor egress approved |
| M webhook | `CaseRef`/status/revision per contract | Recipient receives only needed fields |
| N observability | No full URL/header/body; `reasonCode` | No bearer/PII in logs |
| O restore | Current policy/deletion ledger + replay guard | Never resurrect old payloads |
| P governance | Field-purpose, version, retention/owner | Approvals and evidence |

**Three positive tests:** Status API returns status to an authorized actor without demanding email/images; preference mutation succeeds with `channelCode` alone; notification consumer processes narrow events with sufficient data without needing full profiles.

**Ten negative tests:** Body adds `role=ADMIN`; adds another `tenantRef`; adds `isVerified`; adds `retentionHold`; nested `metadata.identityNumber`; query URL carries token; missing/invalid channel; GraphQL input raw PII; protobuf unknown field forwarding; Kafka DLQ dumps full body; AI tool args add raw OCR; webhook sends image; client request header logged; restoring old event containing forbidden fields.

**Retry/restore test:** A v1 event containing raw fields sits in DLQ/backup; on replay into a v2 consumer, only approved fields proceed or the event is safely rejected/quarantined per policy without republishing raw bodies.

**Canary:** `SYNTHETIC_REQUEST_FIELD_CANARY_5K9` and `FAKE_REQUEST_TOKEN_5K9` must never appear in logs, events, DLQs, webhooks, AI traces, analytics exports, or prohibited sinks within the test scope.

### Illustrative report

```text
Scope: Status, preference and document-upload request flows.
Policy: REQUEST-FIELD-MIN-V1 (illustration).
Contracts: STATUS-GET-V1, CHANGE-CHANNEL-REQUEST-V1,
           DOCUMENT-UPLOAD-V1, STATUS-WEBHOOK-V1.

Verified within tested scope:
- Status does not request full profile/document.
- Controller rejects or safely discards unapproved fields.
- Tenant and actor are resolved from trusted context.
- New notification event includes only scoped metadata.

Pending / limited visibility:
- Old mobile clients still sending deprecated fields.
- Historical gateway logs and retry/DLQ messages.
- Previous analytics exports and SaaS recipient copies.
- Full backup restore and CDC replay reconciliation.
- Unknown direct SDK diagnostic/processor captures.

Conclusion: NEW_REQUEST_OVER_COLLECTION_REDUCED_IN_TESTED_SCOPE.
No basis to claim ALL_HISTORICAL_COPIES_PURGED.
```

This is a **simulated scenario outcome**, not a real production deployment report.

## 55. Self-check questions

1. Does a request sent over HTTPS automatically achieve minimization if its body holds unnecessary fields?
2. Does masking email in a response prove the server did not over-collect email?
3. Should clients send `tenantId`/`actorId` as authorization authority when the backend already authenticates the user?
4. Does an optional field still require purpose, limits, and an owner?
5. Does `additionalProperties: false` at the root automatically block nested extras?
6. Does an action-specific request DTO reduce mass assignment risk?
7. Does configuring Jackson to ignore unknown keys prove excess fields will not enter logs?
8. Should GraphQL inputs have minimal contracts even when clients select few output fields?
9. Should gRPC unknown fields be inspected before forwarding?
10. Can putting a full entity on a Kafka topic expose PII to consumers that do not need it?
11. Should email/phone be used as stable idempotency keys?
12. Does updating an event schema automatically delete historical DLQs/backups?
13. Should a webhook needing only status receive document images "for easy debugging"?
14. Should validation errors echo rejected raw requests?
15. In PATCH, can absent and null carry different meanings?
16. Can server-derived metadata be required for processing without being client-submitted?
17. Does API gateway schema validation replace application authorization?
18. Can CDC before/after images contain excess data compared to integration events?
19. Does "field count = 1" guarantee minimal requests if that field is a full JSON blob?
20. Does finding no canary in SIEM prove no raw data exists in edge/CDN/processors?
21. Do retries/DLQs require dedicated retention and access permissions?
22. Does running `SELECT *` and forwarding only one field downstream eliminate raw copies inside the app?
23. When a purpose ends, must client caches, topics, exports, and backups be considered?
24. Do new fields in DTOs/events require purpose and recipient review?
25. Can deep domain QA be declared complete solely because Markdown was written and readback passed?

**Answers:** Questions 1–3, 5, 7, 11–14, 17, 19, 20, 22, and 25 are **no**. Questions 4, 6, 8–10, 15, 16, 18, 21, 23, and 24 are **yes**. Every question must be interpreted in the context of **business action, field purpose, client trust, contracts, authorization, recipients, and lifecycle**.

## Remember

**Minimize request fields means reducing data right from the contract and collection boundary**, not accepting full profiles and masking or dropping columns later. For each API/command/message, start from the **business action and processing purpose**, build a **field-to-purpose matrix**, classify required/optional/forbidden/server-derived fields, and then apply **task-specific DTOs, strict schema allowlists, bounded inputs, and explicit mapping**. Never trust clients to set `actor`/`tenant`/`role`/`classification`/`retention`; the server must resolve them from authoritative sources and verify **tenant, resource, relationship, purpose, and action**. Apply this across **REST, GraphQL, gRPC, URLs/queries/headers, multipart, Kafka/outbox/CDC, retries/DLQs, webhooks, and AI tools**, not only root JSON. An ignored unknown field can still appear in logs, proxies, or historical queues; hence **no-raw logging, purpose-specific events, approved recipients, retention, copy inventories, and restore/replay controls** are essential. During schema changes, track client versions and contract drift; for testing, rely on **positive business cases, over-posting negatives, synthetic canaries, and cross-sink verification**. Upon detecting excess field collection or propagation, **block new write paths while continuing to reconcile existing copies**, reporting `VERIFIED/PENDING/UNKNOWN` strictly within scope. The ultimate goal is for **APIs and messages to carry just enough data to accomplish the authorized task, without creating extra copies or out-of-purpose processing**.
