# API data contract

In the **APIs and messages** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, an **API data contract** is a verifiable agreement between the provider (producer/provider) and the consumer (consumer/client) regarding the **structure, semantics, quality, handling rules, access permissions, versioning, and lifecycle** of data exchanged over an API or message. This contract does not merely state whether a field is a string or an integer; it must also define **which fields are actually necessary, for what purpose they are used, whether they are sensitive, which raw/masked/aggregate representation the recipient is allowed to see, and what obligations must follow the data when the schema changes**.

For example, a delivery application provides an API that returns an order status. The user only needs the status code and estimated time, but the service returns the entire entity including name, phone number, address, support notes, and payment token. Even though the UI only displays two fields, the raw payload has crossed the boundary to the browser or another system. A good API contract defines the **returned projection** and enforces runtime checks to prohibit unapproved fields. The same principle applies to a message broker: an event that only needs to notify a status change should not broadcast the entire customer profile to every subscriber.

This lesson follows the module's objective: **data classification and minimization from inventory, sensitivity labeling, and processing purpose to sharing scope; applying masking, collection reduction, retention, data deletion, and protecting logs, backups, copies, and test data throughout the lifecycle**. The OpenAPI, JSON Schema, AsyncAPI, Protocol Buffers, Java/Spring Boot, SQL, and YAML templates below are educational examples; they must be verified against actual framework versions, tooling, policies, and obligations before deployment.

> **Core rule:** **A contract must describe the data permitted to be produced/received/shared, not merely the data that can be serialized.** Schema validation, authorization, purpose controls, field projection, event delivery, and retention are complementary controls; a syntactically valid OpenAPI file does not by itself guarantee privacy or access permissions at runtime.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **API data contract, interface schema, transport protocol, data product contract, access policy, business workflow, and retention schedule**.
2. Define data fields at the level of **name, type, format, constraints, units, nullability, semantics, classification, purpose, source, owner, and lifecycle**.
3. Design request/response DTOs following **allowlist, strict validation, output projection, least privilege, and separation of concerns**.
4. Use **OpenAPI/JSON Schema**, and understand options with **GraphQL, gRPC/Protocol Buffers, AsyncAPI, and event schemas**.
5. Review **PII, secrets, regulated fields, tenant/record/field permissions, masking, pseudonymization, inferred data, and unknown labels**.
6. Distinguish **authentication, authorization, consent/legal basis where applicable, purpose limitation, and data minimization**.
7. Handle **required/optional/nullable, defaults, unknown fields, nested objects, polymorphism, timestamps, money, enums, identifiers, and pagination**.
8. Design **schema evolution, backward/forward compatibility, expand–migrate–contract, API versions, and consumer-driven tests**.
9. Govern **message contracts**, DLQs, retry/replay, idempotency, webhook recipients, schema registry, tombstones, and deletion propagation.
10. Control data in **errors, debug logs, API gateways, telemetry, caches, exports, test fixtures, backups, and external vendors**.
11. Apply **Java/Spring Boot DTO/controller/service, SQL safe projection, OpenAPI, JSON Schema, YAML policy, Mermaid, and pseudocode**.
12. Build **CI/CD quality gates, integration/contract tests, negative authorization tests, privacy regressions, monitoring, and runbooks** for contract changes.

## 2. What is an API data contract?

An API contract describes a **versioned commitment** regarding the behaviors a producer must fulfill and a consumer is permitted to expect. A sufficient data contract may include:

- **Operation**: endpoint, method, message topic/event type, or RPC method.
- **Identity/tenant**: principal, resource scope, and authorization mechanism.
- **Payload schema**: fields, type/format, required/nullability, range, enum, and nested shapes.
- **Semantic contract**: meaning, units, timezone, status transitions, and business invariants.
- **Sensitive data profile**: label, C/I/A levels, masking, and allowed representation.
- **Purpose/recipient**: permitted purposes, consumer categories, and sharing boundaries.
- **Quality/freshness**: source of truth, update timestamp, consistency, and completeness.
- **Behavior**: error responses, pagination, filtering, idempotency, and concurrency rules.
- **Lifecycle**: event retention, cache, deletion/correction, version deprecation, and evidence.
- **Governance**: owner, approvals, exception process, and review triggers.

### 2.1. A contract is a promise at the boundary

The fact that a field exists in the database does not mean it belongs in the API. A field belonging to a public API does not automatically have permission to appear in debug logs. A field sent to partner A is not automatically allowed to be sent to partner B.

### 2.2. A contract does not only describe data types

String does not say whether it is a phone, email, opaque reference, secret, or free-text note. Integer does not say whether it is VND, seconds, milliseconds, or epoch. Business semantics and data classification must be defined.

### 2.3. A contract requires enforcement

OpenAPI/AsyncAPI is an artifact for alignment and testing support; runtime authorization, validation, field omission, rate/resource controls, and lifecycle enforcement are what determine which data actually crosses the boundary.

### 2.4. Do not over-engineer every endpoint

A health endpoint returning status may only need a simple schema. For customer data, payments, regulated data, or partner APIs, details on permissions, purpose, masking, and lifecycle are required. Contract depth must be commensurate with risk.

## 3. Common types of API/message contracts

| Type | Interface | Data unit | Common failure points |
|---|---|---|---|
| REST/HTTP JSON | GET/POST/PATCH + JSON | Request/response | Overposting, overfetching |
| GraphQL | Query/mutation/subscription | Selected fields/resolvers | Nested authorization, introspection/data graph |
| gRPC/Protocol Buffers | RPC + typed messages | Protobuf fields | Unknown fields, field numbers, default semantics |
| Webhook | Outbound HTTP event | Event payload | Recipient auth, replay, secrets |
| Event bus/Kafka | Pub/sub asynchronous | Event envelope/payload | Multiple consumers, retention/DLQ/replay |
| Queue/workflow | Command/job message | Work item | Duplicate execution, stale authorization |
| Data export API | Download/report | File/object | Bulk PII sharing, TTL/copies |
| Streaming API | SSE/WebSocket | Sequence of updates | Long-lived subscriptions, tenancy drift |
| AI/tool API | Tool schema/prompts | Context/result | Raw context leakage, provider recipients |

### 3.1. Sharing via API and events differs

Request/response typically has a specific requester at the time of invocation. Pub/sub events can be stored in topics, replicated across brokers, and delivered to multiple consumers later; publishing an event must evaluate both current and future recipient scope.

### 3.2. Transport encryption does not determine purpose

TLS protects data in transit, but it does not by itself restrict who may subscribe to a topic, call a download endpoint, or use data for another purpose.

### 3.3. Both synchronous and asynchronous contracts require versioning

An old consumer may still read events from a DLQ or replay months later. Structural changes must account for historical data, not just new producers.

## 4. Producer – contract – consumer – policy model

~~~mermaid
flowchart LR
    A["Authoritative business data"] --> B["Producer/application"]
    B --> C["Allowed field projection + sanitization"]
    C --> D["API or event contract validation"]
    D --> E{"Identity, tenant, purpose, action allowed?"}
    E -->|No| F["Denied + minimal audit"]
    E -->|Yes| G["API response / broker publish"]
    G --> H["Approved consumer / recipient"]
    H --> I["Authorized use + retention + deletion"]
    J["Data inventory + classification"] --> C
    K["Access/purpose policy"] --> E
    L["Schema registry + version tests"] --> D
    M["Copy/recipient inventory"] --> I
~~~

### 4.1. Producer is responsible for output minimization

A client may request a field subset, but the producer must restrict fields by policy on its own. Do not rely on the frontend not rendering an attribute.

### 4.2. Consumer has independent responsibilities

Receiving valid data from an API does not automatically permit using it outside purpose, retaining it indefinitely, or sharing it with subrecipients. The contract must clearly specify obligations and data flows.

### 4.3. Schema registry does not replace a policy engine

A schema registry helps manage types/versions; it does not automatically verify whether a user is authorized to read raw phone numbers. Similarly, an IAM role does not guarantee that a payload contains only approved fields.

## 5. Data inventory: know which fields exist before contracting

Before defining an API, inventory the data sources used:

| Asset | Example field | Risk/obligation |
|---|---|---|
| orders | orderRef, status, completedAt | Linkability, Integrity |
| recipient_contact | phone, address | Personal contact/Confidential |
| payments | credentialRef, paymentStatus | High sensitivity/Integrity |
| support_cases | noteText, orderRef | Unstructured/Unknown |
| delivery_events | time, route, outcome | Location/time inference |
| session_identity | subjectRef, tenantRef, scopes | Authentication/authorization |
| export_registry | recipient, fileVersion, expiresAt | Data sharing/retention |
| logs/backups | request bodies/snapshots | Secondary copies |

### 5.1. Field-level classification

Do not just put Confidential on an entire API. A single response can have `routeName` as Internal, `customerPhone` as Confidential, and `paymentCredential` as Restricted. A contract should include a field profile and a mechanism to reject unapproved fields.

### 5.2. Unknown is a state that requires handling

A free-text support note may contain identity documents or secrets. Do not automatically assign Public just because a PII scanner did not detect a pattern. Separate unstructured data handling with default deny or scoped review.

### 5.3. Source truth and data lineage

A response field should link to an authoritative `sourceAssetRef`/`sourceFieldRef` and `transformationRef`. This helps detect where sensitive fields have been copied across multiple APIs, events, BI exports, and AI/RAG connectors.

### 5.4. Metadata also carries risk

Schema names, resource keys, tenant IDs, or sensitive field names can reveal business architecture. The contract repository and schema registry also require access control, audit, and retention.

## 6. Designing data fields: schema and semantics

Define fields according to the **business contract**, not merely Java types.

| Attribute | Question |
|---|---|
| Name/path | Are the field name and JSON path stable? |
| Type | String, integer, decimal, boolean, object, array? |
| Required/optional | Is it required in this operation? |
| Nullable | Are null values allowed? |
| Format | Date-time, UUID, opaque ID, URI, email? |
| Range/length | Min/max and byte/depth limits? |
| Unit/currency | Milliseconds, seconds, VND, decimal scale? |
| Enumeration | How are unknown/future enum values handled? |
| Default | Is the default when omitted different from null? |
| Semantics | Does "Completed" mean reconciled or merely dispatched? |
| Classification | Internal/Confidential/Restricted/Unknown? |
| Purpose/recipient | Who may view which representation? |
| Source/provenance | Which source and version does the value come from? |
| Lifecycle | May it be cached/logged/exported/retained? |
| Evolution | How will compatibility work when renaming or changing types? |

### 6.1. Required differs from nullable

A field may be required to be present while its value is permitted to be null; or it may be optional to appear and when absent must not be inferred as null. Clients need to know the difference, especially on PATCH.

### 6.2. Timestamps with timezone

A time field should use an unambiguous format such as RFC 3339 date-time and specify timezone/precision/time meaning; note that `eventTime` differs from `receivedAt` or `processedAt`. Do not silently change units from seconds to milliseconds.

### 6.3. Money and decimals

Do not use binary floating point for exact monetary amounts without an appropriate rounding policy. A contract should include a currency code and integer minor units or a decimal string with an approved scale; define rounding/overflow.

### 6.4. Identifiers are not secrets

An `orderRef` can be an opaque reference used for lookup, but it is not proof of ownership. The API must authorize resource lookup by verified identity/tenant; do not rely on "anyone who knows `orderRef` can read it".

## 7. Required, optional, null, empty, and PATCH

Differences among these states can lead to privilege or data discrepancies.

| JSON state | Possible meaning in a PATCH contract | Risk |
|---|---|---|
| Field absent | No change | Mapper code may assign null |
| Field null | Clear value if operation permits | Accidental deletion or validation bypass |
| Empty string | Valid/invalid empty value depending on field | Incorrect overwrite |
| Empty array | Replace list with empty | Loss of permissions/recipients |
| Unknown field | Reject or ignore per policy | Mass assignment/shadow data |
| Duplicate JSON key | Parser-dependent | Inconsistent behavior between gateway/app |

### 7.1. Merge Patch vs JSON Patch

If using JSON Merge Patch or JSON Patch, the corresponding standard semantics, operation authorization, and field allowlist must be clearly defined. Do not consider a generic object mapper updating an entity from JSON to be safe.

### 7.2. Optional does not mean unvalidated

An optional email/phone when present still requires format/length/allowed purpose validation and appropriate sanitization. Phone should not be accepted at all if the workflow does not need it.

### 7.3. Clearing a value has its own obligations

A DELETE or PATCH null for customer data may trigger a data correction/deletion workflow, audit, and downstream propagation, not merely setting a database column to null and assuming all copies have vanished.

## 8. Safe contracts: allowlist instead of entity serialization

### 8.1. Entity-as-DTO risk

An ORM entity may have new columns added such as `internalRiskScore`, `paymentToken`, or `recipientPhone`. If a controller returns the entity directly, new fields automatically appear in JSON and are written into client caches/logs even if the frontend ignores them.

### 8.2. Operation-specific DTOs

- OrderStatusView: `orderRef`, `status`, `estimatedDeliveryAt`.
- SupportOrderView: `orderRef`, `maskedPhone`, `deliveryStatus` within an assigned case.
- DeliveryPartnerTask: `taskRef`, contact scoped strictly to authorized purpose and expiry.
- OrderExportProfile: approved fields only; bulk export is a separate action.
- OrderUpdateRequest: only fields the caller is actually authorized to edit; do not accept `ownerRole` or `tenantRef`.

### 8.3. Do not trust an annotation hiding one field as complete protection

A serialization annotation may hide a field in one DTO, yet another endpoint, Map/JSON conversion, logging, events, GraphQL resolver, or export still exposes it raw. Data contracts plus runtime tests are needed for each sharing path.

### 8.4. Accept only approved fields

Unknown fields should be rejected on sensitive requests to detect client drift or injection. For public APIs needing forward compatibility, an explicit extension namespace with separate validation and classification may be used; do not automatically merge arbitrary extensions into an entity.

## 9. Guidance on data classification and obligations

### 9.1. Security labels

Confidentiality indicates the impact of disclosure; Integrity indicates the impact of unauthorized modification; Availability indicates the impact of deletion/loss. An EXPORT action emphasizes C, a PATCH `paymentStatus` emphasizes I, and a DELETE backup action can affect A.

### 9.2. Obligation metadata

In addition to labels, review `purposeRef`, approved recipients, region/contract restrictions, consent/legal basis where applicable, `retentionRuleRef`, `activeHoldRef`, `redactionProfile`, and data subject rights.

### 9.3. Classification propagation

If a Confidential field is copied verbatim into an event, the output typically requires corresponding protection. Aggregation/masking/tokenization **does not automatically downgrade a label**; linkability/inference and authorized declassification must be evaluated.

### 9.4. Put policy into enforcement

A contract can declare `x-sensitive-data: Confidential` (organization-defined metadata), but code/gateway/broker must enforce projection, auth, and retention. Do not rely on a custom schema extension as the sole security control.

## 10. Purpose limitation and recipient scope

An API may authenticate the right client yet still collect or transmit beyond purpose.

### 10.1. Producer contract

Define which workflow each operation serves and which fields are minimal. For example, `GET /orders/{orderRef}/status` does not need full address/`paymentCredential`.

### 10.2. Consumer contract

A shipping partner may need contact details to deliver goods, whereas a BI consumer only needs aggregates. A consumer cannot unilaterally change purpose to advertising or AI training.

### 10.3. Data sharing review

When adding a partner/SaaS connector/webhook consumer, evaluate receiver identity, country/region, fields, purpose, retention, and downstream copies. "Using TLS" does not resolve recipient obligations.

### 10.4. Do not pass raw identity solely for correlation

Use a controlled opaque `eventRef`/`orderRef` when linking is needed; linkability, access, and retention must also be assessed. Do not use a phone number as a correlation ID.

## 11. Authentication, authorization, and tenancy

An API data contract must describe action permissions, **but does not itself replace authorization implementation**.

### 11.1. Authentication

Verify the caller/workload using an appropriate method: session, OIDC/OAuth access token, mTLS, or workload identity. Token audience, issuer, expiration, and scope must be validated against the provider context.

### 11.2. Authorization

Determine whether an actor is permitted to READ/UPDATE/EXPORT/DELETE a specific resource based on tenant, case assignment, purpose, field visibility, and current policy version.

### 11.3. Tenant and IDOR/BOLA

`GET /orders/12345` must not return another tenant's order merely because the ID is valid. The backend must scope queries by verified `tenantRef` and authorize the record before returning.

### 11.4. Field-level authorization/BOPLA

An actor authorized to read order status does not automatically have permission to read `supportNote`, `rawPhone`, or `internalRiskScore`. Field projection must be enforced even for GraphQL nested fields and bulk exports.

### 11.5. Mass assignment

A JSON request such as `{"status":"DELIVERED","ownerRole":"ADMIN"}` must be unable to modify attributes outside the allowlist, even if an object mapper could bind them when code accepts a generic entity. Test prohibited privilege and lifecycle fields.

### 11.6. Do not take `tenantRef` directly from payload and trust it

If an API needs tenant context, derive it from verified authentication/authorized routing. Path/body `tenantRef` is merely input to check against authorized scope; it must not become authority.

## 12. Controlling overfetching, overposting, and bulk access

### 12.1. Overfetching

An API returns an entire entity instead of status; the client receives extra unnecessary data. Mitigations: DTO projection, explicit fields, and data classification review.

### 12.2. Overposting

A client sends fields it is not permitted to edit; the backend binds them to the entity. Mitigations: separate input DTOs, strict validation, service authorization, and explicit mutation logic.

### 12.3. Bulk export

Even if individual records are authorized to read, downloading millions of records carries distinct risks. Contracts for bulk endpoints require an EXPORT action, scope/row limits, purpose, request approval, rate/budget, destination, audit, and TTL.

### 12.4. Pagination

Define limit caps, cursors, stable sorting, filtering, and tenant scope. Do not allow clients to use unbounded `pageSize` or arbitrary filters to scan other users' data.

### 12.5. Filter and sort fields

Sorting/filtering on a Restricted field can disclose values through ordering/results, even if the field is absent from the response. Authorization must apply to predicates, joins, and derived outputs, not only JSON fields.

## 13. Error contract must not leak data

When a request fails, servers often tend to return stack traces, SQL, raw input, or provider exceptions.

### 13.1. Minimal error schema

- `code`: stable error code (e.g., `ORDER_NOT_ACCESSIBLE`).
- `message`: generic description appropriate for the caller.
- `correlationRef`: opaque reference.
- `retryable` or `retryAfter` if needed.
- `fieldErrors` with allowlisted field names, without echoing raw input verbatim.
- Must not contain tokens, secrets, raw SQL, phone numbers, or internal infrastructure paths.

### 13.2. Do not aid unauthorized record enumeration

An API may use the same response for a non-existent ID and an unauthorized ID when anti-enumeration is required. Balance usability and threat model; do not automatically return customer content if unauthorized.

### 13.3. Validation errors

An exception like "email invalid: value X" can reflect PII into responses/logs. Return code `FIELD_FORMAT_INVALID` and a safe field name; do not echo raw data.

### 13.4. Trace/correlation identifiers

`CorrelationRef` is useful, but it is not a secret or authorization. Do not encode phone numbers, `customerRef`, or access tokens into trace IDs.

## 14. Input validation and output validation

### 14.1. Request validation

Check type/required/format/length/range/enum/nesting/array size, business invariants, tenant context, and content type. Validate at the boundary, but authorize in the service/domain.

### 14.2. Response validation

Equally important: a producer may inadvertently return a new field or higher-sensitivity label due to entity serialization. Use response schema contract tests, golden fixtures, and restricted-field detectors with synthetic canaries.

### 14.3. Unknown fields

In requests containing sensitive data, rejecting unknown fields prevents shadow processing and detects incompatibilities. In responses, consumers should explicitly decide how to handle forward-compatible unknowns, but must not store/share them arbitrarily.

### 14.4. Defense against size/depth abuse

Deep JSON, large arrays, uploads, recursive GraphQL, or compressed payloads can cause resource exhaustion. Contracts should bound request size, nesting, pagination, and GraphQL complexity.

### 14.5. Runtime mismatch

Schemas in a repository may differ from the running binary, API gateway, or broker mapping. Runtime contract checks and integration tests in appropriate environments are required.

## 15. Contracts for masked and raw outputs must be separated

### 15.1. Masking differs from anonymization

A `MaskedPhone` like `"+84******123"` may still be linkable or infer an individual. The contract states the representation and allowed viewers; do not declare it Public because a few characters are masked.

### 15.2. Raw data access must be a separate action

If support needs a raw phone number in an exceptional case, use a separate endpoint and `RAW_CONTACT_READ` permission, purpose/time-bound and audited. Do not return raw by default and mask on the frontend.

### 15.3. Partner profiles

A delivery partner may need contact details during task execution, whereas an analytics partner does not. Producers build approved projections per recipient instead of leaving each consumer to strip fields.

### 15.4. Tokenization

Tokenization can replace raw identifiers while the key map is held in a permissioned vault; do not treat tokens as anonymous by default. The API contract describes token scope, linkability/expiry, and rules of use.

## 16. Contract review: roles and responsibilities

| Role | Approval questions | Responsibilities |
|---|---|---|
| API product owner | Are operation and business semantics correct? | Purpose, SLA/version |
| Data owner | Which fields need to be shared? | Classification, permitted scope |
| Consumer owner | Which fields are needed to perform the task? | Data use, retries/copies |
| API developer | Does runtime implementation match the schema? | DTO/projection/validation |
| Security reviewer | AuthN/Z, BOLA/BOPLA, abuse/capability? | Threat modeling |
| Privacy/compliance where applicable | Purpose, consent/obligations/retention? | Context-based review |
| Data steward | Are catalog/labels/lineage accurate? | Metadata/quality |
| SRE/operations | Limits, reliability, monitoring? | Runtime behavior |
| Event platform owner | Topic/registry/consumer scope? | Messaging controls |
| External sponsor | Partner identity, contract/expiry? | Recipient accountability |

### 16.1. Approval does not replace testing

A schema approved by the data owner still requires validation, negative authorization tests, and producer/consumer contract tests. Code passing a linter does not prove data minimization.

### 16.2. When conflicts arise

A consumer wants to add phone "for convenience", but the data owner only approves the masked form. Seek an alternative solution or an authorized use-case review; do not add a field simply because a consumer requests it.

### 16.3. Assign an owner for every version

When a service is decommissioned, contract artifacts/consumers and retained message copies have separate lifecycles. Do not leave old API versions emitting sensitive data because nobody remains responsible.

## 17. OpenAPI 3.1: contract for an order status lookup API

OpenAPI describes HTTP APIs using operations, parameters, responses, components, and security requirements. The following example **intentionally returns only status**, preventing raw `recipientPhone` or `paymentCredential` from passing through this operation. Validate in tooling supporting OpenAPI 3.1 and verify runtime implementation.

~~~yaml
openapi: 3.1.0
info:
  title: Governed Order Status API
  version: 1.0.0
  description: Status lookup with explicit minimal field profile
servers:
  - url: https://api.example.invalid
paths:
  /v1/orders/{orderRef}/status:
    get:
      operationId: getOrderStatus
      summary: Read an authorized order status
      security:
        - bearerAuth: []
      parameters:
        - name: orderRef
          in: path
          required: true
          description: Opaque reference, not an authorization token
          schema:
            type: string
            pattern: '^[A-Za-z0-9_-]{8,80}$'
      responses:
        '200':
          description: Status projection; no personal contact fields
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderStatusView'
        '400':
          description: Invalid request
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProblemView'
        '401':
          description: Authentication required
        '403':
          description: Access denied
        '404':
          description: Not found or not visible under policy
        '429':
          description: Rate limited
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    OrderStatusView:
      type: object
      additionalProperties: false
      required:
        - orderRef
        - status
      properties:
        orderRef:
          type: string
          description: Controlled opaque reference
          maxLength: 80
          x-classification: INTERNAL
        status:
          type: string
          enum: [CREATED, IN_TRANSIT, DELIVERED, CANCELLED]
          x-classification: INTERNAL
        estimatedDeliveryAt:
          type:
            - string
            - 'null'
          format: date-time
          description: UTC-aware date-time when known
          x-classification: INTERNAL
    ProblemView:
      type: object
      additionalProperties: false
      required: [code, correlationRef]
      properties:
        code:
          type: string
          enum:
            - INVALID_REQUEST
            - ACCESS_DENIED
            - ORDER_NOT_ACCESSIBLE
            - RATE_LIMITED
        correlationRef:
          type: string
          maxLength: 128
        message:
          type: string
          maxLength: 200
~~~

### 17.1. Schema is an output boundary, not authorization

A security scheme specifies how authentication is performed; it does not determine which tenant's `orderRef` a user may read. The controller/service still needs to check record ownership/case purpose.

### 17.2. Field classification extension

Properties like `x-classification` are **custom organizational metadata**, not a standard OpenAPI enforcement capability. A policy engine, code projection, and CI tests must understand the extension.

### 17.3. `additionalProperties: false`

This mechanism helps contract tests detect extra response fields in objects. However, a serializer/service can still return improper data if runtime does not validate output; tests must send real requests.

### 17.4. JSON Schema in OpenAPI 3.1

OpenAPI 3.1 uses a dialect based on JSON Schema 2020-12; `null` types use the `type` array as shown. For OpenAPI 3.0 or older generators, syntax and support differ; do not copy blindly across versions.

### 17.5. Safe hypothetical domain example

`orderRef` is a linkable reference, so even if labeled Internal it may still require binding to tenant/record. Do not use UUID formatting as a reason to skip authorization.

## 18. JSON Schema: validation of a allowlisted request

A PATCH endpoint updating **non-sensitive delivery notes** may permit only a small set of fields, preventing clients from modifying `ownerRef` or `paymentStatus`.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/order-status-update-v1",
  "title": "OrderStatusUpdateRequest",
  "type": "object",
  "additionalProperties": false,
  "minProperties": 1,
  "properties": {
    "estimatedDeliveryAt": {
      "type": ["string", "null"],
      "format": "date-time"
    },
    "deliveryNoteCategory": {
      "type": "string",
      "enum": ["CUSTOMER_UNAVAILABLE", "ADDRESS_CLARIFICATION", "OTHER"]
    }
  }
}
~~~

### 18.1. Schema does not express all business rules

A status update may only be allowed after a specific event. JSON Schema does not automatically validate workflow transitions, actor, tenant, or retention/holds; the domain service must enforce them.

### 18.2. `minProperties` differs from `required`

`minProperties: 1` requires the object to have at least one accepted property. If a property allows `null`, the domain must define whether `null` means clear value, unknown, or set to null.

### 18.3. Format validation depends on the validator

In JSON Schema 2020-12, `format` behavior can vary across validators/assertion modes. Test real date-time strings, limits, and timezones rather than assuming every tool rejects all invalid formats.

### 18.4. Reject unknown properties on sensitive mutations

A request containing `role:"ADMIN"` or `tenantRef` outside the allowlist should be rejected, not silently bound to an entity. This protection combines with service-layer authorization.

## 19. GraphQL data contract: field selection does not equal read permission

GraphQL lets consumers request specific fields, but if a resolver can return raw phone or support notes, the UI asking only for status **does not** prevent another client from querying those fields.

### 19.1. Illustrative schema

~~~graphql
type OrderStatus {
  orderRef: ID!
  status: DeliveryStatus!
  estimatedDeliveryAt: DateTime
}

enum DeliveryStatus {
  CREATED
  IN_TRANSIT
  DELIVERED
  CANCELLED
}

type Query {
  orderStatus(orderRef: ID!): OrderStatus
}
~~~

### 19.2. Field-level authorization

Every resolver needs to enforce authorized tenant/resource/field and verified context. A `rawContact` field needs a dedicated resolver/operation with purpose and grants, rather than placing it on a generic `Order` entity for all users.

### 19.3. Nested access and batching

A GraphQL query can traverse multiple relations from an object; dataloader/batching must preserve tenant/authorization context for every fetched record. Avoid a global cache returning a previous tenant's data to a subsequent tenant.

### 19.4. Depth, complexity, and introspection

Limit query depth/complexity, pagination, and sensitive introspection per the threat model. GraphQL introspection reveals schema rather than opening data directly; however, the schema itself can expose sensitive metadata.

### 19.5. Subscription security

Long-lived subscriptions must check membership/token expiry and tenant/permission changes over time, not just at the initial handshake. Event payloads and client caches also have separate lifecycles.

## 20. gRPC/Protocol Buffers contract: field numbers and presence

Protocol Buffers has a strongly typed schema suitable for RPC/messaging, but compatibility requires understanding **field numbers, reserved IDs, unknown fields, and default/presence**.

~~~proto
syntax = "proto3";
package delivery.contract.v1;

option java_package = "example.delivery.contract.v1";

message OrderStatusRequest {
  string order_ref = 1;
}

message OrderStatusView {
  string order_ref = 1;
  DeliveryStatus status = 2;
  optional string estimated_delivery_at = 3;
}

enum DeliveryStatus {
  DELIVERY_STATUS_UNSPECIFIED = 0;
  CREATED = 1;
  IN_TRANSIT = 2;
  DELIVERED = 3;
  CANCELLED = 4;
}

service OrderStatusService {
  rpc GetOrderStatus(OrderStatusRequest) returns (OrderStatusView);
}
~~~

### 20.1. Do not reuse old field numbers for new meanings

When removing a field, consider reserving the field number/name during schema evolution so the number is not accidentally reused with different semantics. Renaming while keeping a number has implications during JSON conversion; review both representations.

### 20.2. Unspecified enum value

Protobuf enums have a zero value. Consumers must handle unspecified/future values properly and not confuse the default with a business state like `DELIVERED`.

### 20.3. `optional` and presence

Proto3 `optional` provides presence tracking for scalar fields where supported; missing differs from an empty string. For PATCH, represent update semantics carefully (field masks or separate messages) and do not let default values overwrite data.

### 20.4. gRPC metadata

Authentication tokens in gRPC metadata must not be logged to tracing. Call credentials, deadlines, tenant context, and service authorization still require enforcement and are not replaced by typed schemas.

### 20.5. Unknown fields and privacy

A new/old consumer may transmit or store unknown fields depending on runtime/serialization paths. Do not let a gateway proxy-forward unclassified fields to another recipient merely because the protobuf parser supports unknown fields.

## 21. API contracts for messages/events and AsyncAPI

An event contract typically includes **envelope**, **business payload**, **schema version**, **authorization/recipient scope**, and **delivery semantics**.

### 21.1. Recommended event envelope

- `eventRef`/uniqueness key.
- `eventType` and `eventSchemaVersion`.
- `aggregateRef`/`subjectRef` in opaque form.
- `tenantScopeRef` and origin service.
- `occurredAt` (business event) and `publishedAt`.
- `correlationRef`/`causationRef` if needed.
- `classification`/`purposeRef` and policy version.
- `payload` following an allowlisted event schema.
- `retentionTopicRef`/expiry policy.

### 21.2. AsyncAPI 2.x-style example

~~~yaml
asyncapi: 2.6.0
info:
  title: Delivery Status Events
  version: 1.0.0
channels:
  delivery.status.changed.v1:
    publish:
      operationId: publishDeliveryStatusChanged
      message:
        $ref: '#/components/messages/DeliveryStatusChanged'
components:
  messages:
    DeliveryStatusChanged:
      name: DeliveryStatusChanged
      contentType: application/json
      payload:
        type: object
        additionalProperties: false
        required:
          - eventRef
          - eventType
          - schemaVersion
          - orderRef
          - deliveryStatus
          - occurredAt
        properties:
          eventRef:
            type: string
            maxLength: 128
          eventType:
            type: string
            enum: [DELIVERY_STATUS_CHANGED]
          schemaVersion:
            type: string
            enum: [1]
          orderRef:
            type: string
            maxLength: 80
          deliveryStatus:
            type: string
            enum: [CREATED, IN_TRANSIT, DELIVERED, CANCELLED]
          occurredAt:
            type: string
            format: date-time
~~~

### 21.3. Tooling limits and versions

The example is AsyncAPI 2.6-style, where publish/subscribe operations are viewed from the perspective of the described application. AsyncAPI 3.x has a different operations structure; use specifications and tooling matching your actual version. The schema here illustrates content and does not yet configure complete security, broker bindings, or delivery policies.

### 21.4. Do not emit full entities

An event that only needs to notify a status change generally does not need `customerPhone`/address/`supportNote`. Consumers genuinely needing contact details for an approved purpose can call an authorized API or receive a dedicated event profile with recipient controls.

### 21.5. A topic is a sharing boundary

A topic has multiple consumers, including future consumers. Broker ACLs and the consumer registry must govern access and retention for each dataset/event class. Published events can be copied across mirrors, DLQs, and data lakes.

## 22. Message payload contracts: envelopes and privacy boundaries

An envelope aids diagnostics but does not make a payload safe by itself.

### 22.1. Sample JSON event

~~~json
{
  "eventRef": "evt-demo-9001",
  "eventType": "DELIVERY_STATUS_CHANGED",
  "schemaVersion": "1",
  "aggregateRef": "ORDER-OPAQUE-REF",
  "tenantScopeRef": "TENANT-SCOPE-APPROVED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "correlationRef": "CORRELATION-OPAQUE",
  "payload": {
    "deliveryStatus": "IN_TRANSIT",
    "routeCategory": "LOCAL"
  }
}
~~~

### 22.2. Envelope fields also require protection

`tenantScopeRef`, `aggregateRef`, and `correlationRef` can be linkable. Do not place raw phone numbers in event keys or correlation logs; broker headers also need classification and redaction.

### 22.3. Retention of event payloads

Events can persist longer than a request/response, including replicas, compacted topics, streams, and mirrors. Contracts must reference retention schedules, purpose, and event deletion/tombstone handling at consumers.

### 22.4. Trace context and credentials

Correlation context serves tracing, not granting authority. Do not put bearer tokens, passwords, or raw PII into messaging headers/baggage "for consumer convenience".

## 23. Command vs event and why data minimization differs

### 23.1. Command

A command instructs a party to perform an action (e.g., `AssignDeliveryTask`). It needs enough data for the authorized recipient to carry out the task, but must enforce receiver authorization, idempotency, expiry, and ownership.

### 23.2. Event

An event describes something that occurred (`DeliveryStatusChanged`). It should not carry all attributes of the source entity; the publisher may not know all future subscribers.

### 23.3. Query/request

The consumer actively fetches data when needed while the producer enforces current permissions; appropriate when sharing raw contact with a narrower purpose/scope than broadcasting.

### 23.4. Tradeoff

Events carrying only references require consumers to call an API for details when needed; this incurs network cost and availability dependencies, but centralizes current field permissions. Balance integrity/availability rather than forcing every use case to be reference-only regardless of performance.

### 23.5. Sensitivity by audience

An internal analytics event and a command sent to a shipping partner have different audiences. Do not share a full entity schema while merely documenting fields as "do not read" without separating topics/recipients.

## 24. Schema evolution and backward/forward compatibility

A change can be compatible at the **wire format** level yet incompatible regarding **business semantics, privacy, or consumer assumptions**.

| Change | Risk | Mitigation |
|---|---|---|
| Add optional field | Old consumers ignore it, but may leak PII | Contract/privacy review + tests |
| Add required request field | Old clients fail | Default/migration/version |
| Remove response field | Dependent clients fail | Deprecation + migration |
| Change type | Decode/validation errors | New field/version |
| Change enum values | Consumer exhaustiveness breaks | Unknown fallback/version tests |
| Change units/timezone | Silent business corruption | New name/semantic version |
| Change nullability | Client null handling breaks | Clear semantics/migration |
| Increase maxLength | Storage/validation/risk | Review storage and sanitization |
| Change field classification | Recipients/permissions change | Impact analysis + policy |
| Add nested PII object | Expands sharing | Hard gate |
| Change event key/partition | Order/replay/correlation changes | Migration plan |
| Change retention | Old copies still exist | Lifecycle review |
| Add OAuth scope | Broadens recipient access | Explicit approval |

### 24.1. Compatibility is bidirectional

Backward-compatible producer output allows old consumers to read new versions; forward-compatible consumers can understand new output within limits. Depending on tooling/semantics, these two terms are used differently; always document a producer/consumer version matrix and run tests rather than debating labels.

### 24.2. Data minimization is a compatibility constraint

Adding a raw phone number is wire-compatible if optional, **but not privacy-compatible** with consumers unauthorized to receive phone numbers. Do not approve automatically because a schema registry reports compatibility.

### 24.3. Do not turn unknown fields into a container for new data

An old consumer may store raw JSON for replay; when a producer adds a sensitive field, the new data leaks into the consumer's backups/logs. Enforce data profiles, projection/field allowlists, and compatibility reviews per recipient.

### 24.4. Semantic versioning must bind to behavior

Merely changing 1.0 to 2.0 does not guarantee migration. Define breaking changes, deprecation windows, feature flags, consumer readiness, and rollback/forward strategies.

## 25. Expand–migrate–contract for API schema changes

~~~mermaid
flowchart TD
    A["Change proposal + data classification"] --> B["Consumer impact and schema diff"]
    B --> C{"Compatible + privacy-approved?"}
    C -->|No| D["Versioned endpoint/event or redesign"]
    C -->|Yes| E["Expand: support old+new formats"]
    D --> E
    E --> F["Migrate consumers, contract tests"]
    F --> G["Measure old field/version usage"]
    G --> H{"All consumers ready?"}
    H -->|No| I["Continue support within approved window"]
    I --> G
    H -->|Yes| J["Contract: remove deprecated fields"]
    J --> K["Reconcile old copies, logs, DLQ, exports"]
~~~

### 25.1. Renaming a field

Sometimes producers emit old and new fields in parallel during migration. If both contain PII, this creates duplicate exposure; time-box it, audit recipients, and do not keep both longer than necessary.

### 25.2. API major version

URI/header/media type versioning may be used. Contracts need explicit rules for versions, deprecation, supported clients, and data handling; do not treat `/v2` itself as a security guarantee.

### 25.3. Event schema version

A v1 topic retains historical messages; a consumer replaying after deployment may encounter both v1 and v2. Validation/adapters and handling for payload fields prohibited under current policy are required.

### 25.4. Contract removal

Removing an old field from the schema does not remove it from gateway caches, retained events, file exports, BI/reports, or logs. Contract retirement requires a lifecycle/cleanup audit.

## 26. Compatibility matrix and consumer-driven contract tests

A producer may have dozens of consumers, each deploying on a different schedule.

### 26.1. Minimum matrix

| Producer | Consumer | Expectation | Result |
|---|---|---|---|
| API v1 | Web v1 | Status fields v1 | Test pass/fail |
| API v2 | Mobile v1 | Optional field behavior | Validate |
| API v2 | Partner v1 | No new PII fields | Privacy gate |
| Event v2 | Warehouse consumer v1 | Enum fallback | Validate |
| Event v2 | DLQ replay worker v1 | Historical schema handling | Validate |
| gRPC v2 | gRPC client v1 | Reserved/unknown behavior | Validate |

### 26.2. Consumer-driven contracts

Consumer tests record real expectations for fields, errors, status codes, and semantics. Do not allow consumers to demand sensitive data contrary to policy; need-to-know remains governed by the data owner/governance.

### 26.3. Producer verification

Run contract tests against the real build, not just YAML comparisons. Test auth scopes, field omission, and negative responses from the backend/policy layer.

### 26.4. Contract drift

An API gateway, feature flag, serializer, or dependency may diverge from the spec. Monitor runtime/probes in synthetic environments to detect fields outside the allowlist.

### 26.5. Version retirement

Collect evidence on migrated consumers, lingering tokens, old-topic retention, and approved deadlines. Do not retire an endpoint merely because no requests appear in logs with incomplete coverage.

## 27. Data contracts for streaming/webhooks

Webhooks push events to recipient-registered URLs; they differ from internal request/response because the sender must manage recipient identity and delivery retries.

### 27.1. Webhook authentication

Use mechanisms such as HMAC signatures or mTLS as agreed, verifying timestamps/replay windows and secret rotation. Do not send raw secrets in bodies/logs; a signature authenticates sender/integrity by design, not making the payload safe on its own.

### 27.2. Event-level authorization

Do not let a subscriber receive another tenant's events through weak topic/subscription filtering. Check recipient/tenant scope at registration **and at publish time** when policies may change.

### 27.3. Payload minimization

A webhook needing only `eventRef`, `taskRef`, `status`, and timestamp may not need a full customer address. If a partner requires the address, use an authorized scoped fetch or an event variant with explicit obligations.

### 27.4. Retries and retention

A webhook delivery queue holds payload copies, attempts, and dead-letter state. Retention/TTL, access, encryption, and deletion must align. Retries after contract/consent revocation require current policy checks and exception handling.

### 27.5. At-least-once delivery

Webhooks/events may arrive multiple times; consumers deduplicate using `eventRef`/idempotency keys and handle side effects idempotently in a controlled manner. Do not claim end-to-end exactly-once merely because a broker provides a feature.

## 28. Idempotency, ordering, replay, and corrections

### 28.1. Idempotency key

A retried POST can create duplicate records or send duplicate emails if not idempotent. Define key scope by verified tenant/actor/operation, TTL, request fingerprint, and conflict behavior. Do not use raw phone numbers or passwords as keys.

### 28.2. Message ordering

Events for the same aggregate may require ordering. Contracts document `aggregateRef`, sequence/version, and replay semantics; when a consumer sees version 7 after version 9, it must not overwrite newer state with older data.

### 28.3. Outbox pattern

To avoid a database transaction succeeding while event publishing fails, transactional outbox and relay can be used. The outbox table is a payload copy and must have access/retention/sanitization controls.

### 28.4. Dead letter queues

DLQs may retain raw events longer than the main topic and be viewed by broader operators. Minimize DLQ payloads/evidence, enforce TTLs and repair workflows; do not copy secrets into exception records.

### 28.5. Deletion tombstones

When the source processes deletion, downstream consumers must apply the current deletion/correction registry before replay/rebuild. A `DELETE_REQUESTED` event does not prove all copies were deleted; record per-copy actual outcomes.

### 28.6. Backfill and batch reprocessing

Reprocessing historical events can reintroduce fields removed from the contract or data subject to deletion back into indexes. Backfill gates must revalidate purpose/labels/retention/tenant and tombstones under current policy.

## 29. Java/Spring Boot: request/response DTOs per contract

A Spring Boot service should maintain **API DTOs separate from persistence entities**, and separate business authorization in the service from JSON binding.

### 29.1. Order status DTOs

~~~java
import java.time.OffsetDateTime;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record OrderStatusLookupRequest(
    @NotBlank
    @Pattern(regexp = "^[A-Za-z0-9_-]{8,80}$")
    String orderRef
) {}

public enum DeliveryStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED
}

public record OrderStatusView(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}
~~~

### 29.2. Do not put raw entities into response DTOs

There are no `recipientPhone`, `shippingAddress`, `supportNote`, `paymentCredential`, or `userRole` fields in `OrderStatusView`. Adding new fields to ORM entities does not automatically alter the response.

### 29.3. Required, null, and schema alignment

If `estimatedDeliveryAt` can be null, the OpenAPI contract must state so explicitly; nullable Java `OffsetDateTime` is not automatically emitted properly in generated schemas. Test actual producer JSON output and real OpenAPI schemas.

### 29.4. Input validation is insufficient for authorization

A syntactically valid `OrderRef` does not mean the caller is permitted to read the order. Tenant/record/purpose authorization must happen in the service; do not trust query parameters or `PathVariable` as credentials.

## 30. Java/Spring Boot: controller and authorization by tenant/record

The example below uses illustrative interfaces; the provider identity resolver must rely on verified authentication, not trusting arbitrary client-supplied tenants from body/path.

~~~java
import java.time.OffsetDateTime;
import jakarta.validation.constraints.Pattern;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

public record VerifiedCaller(
    String actorRef,
    String authorizedTenantRef,
    String purposeRef
) {}

public record OrderStatusRow(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}

interface VerifiedCallerResolver {
    VerifiedCaller requireAuthenticatedCaller();
}

interface ScopedOrderStatusRepository {
    OrderStatusRow findWithinTenant(String tenantRef, String orderRef);
}

interface OrderAuthorization {
    void requireStatusRead(
        VerifiedCaller caller, String orderRef, String purposeRef
    );
}

@Validated
@RestController
@RequestMapping("/v1/orders")
public final class OrderStatusController {
    private final VerifiedCallerResolver identity;
    private final ScopedOrderStatusRepository repository;
    private final OrderAuthorization authorization;

    public OrderStatusController(
        VerifiedCallerResolver identity,
        ScopedOrderStatusRepository repository,
        OrderAuthorization authorization
    ) {
        this.identity = identity;
        this.repository = repository;
        this.authorization = authorization;
    }

    @GetMapping("/{orderRef}/status")
    public ResponseEntity<OrderStatusView> getStatus(
        @PathVariable
        @Pattern(regexp = "^[A-Za-z0-9_-]{8,80}$")
        String orderRef
    ) {
        VerifiedCaller caller =
            identity.requireAuthenticatedCaller();

        authorization.requireStatusRead(
            caller, orderRef, caller.purposeRef()
        );

        OrderStatusRow row = repository.findWithinTenant(
            caller.authorizedTenantRef(), orderRef
        );

        if (row == null) {
            return ResponseEntity.notFound().build();
        }

        OrderStatusView output = new OrderStatusView(
            row.orderRef(),
            row.status(),
            row.estimatedDeliveryAt()
        );
        return ResponseEntity.ok(output);
    }
}
~~~

### 30.1. Authorization should bind to resource and tenant

The example checks `statusRead` before querying, yet production must guarantee record ownership/authorized case rather than basing checks solely on `orderRef` across tenants. Authorization can be moved into the domain query/service to avoid TOCTOU; the snippet only illustrates control boundaries.

### 30.2. Repository projections must be narrow

Do not `SELECT *` the entire orders table hoping the DTO prevents entity logging. Queries should fetch only required fields scoped by tenant/ref and policy.

### 30.3. Do not return raw exceptions

Unauthorized/NotFound/error mappings need a safe error contract (`401`/`403`/`404` depending on threat model) that does not leak unauthorized record existence. API gateways, proxies, and service logs must also sanitize.

### 30.4. Output field scope is not self-declared by users

A separate `rawContact` endpoint must have distinct permissions and purpose; do not merely add `includeSensitive=true` in a URL to return raw values.

### 30.5. Production components omitted from snippet

Authentication configuration, Spring Security, DB implementations, transaction boundaries, rate limits, error mapping, tenant integrity, and negative tests must all be built. Do not treat the snippet as a complete production service.

## 31. Java/Spring Boot: update input DTO and mass assignment prevention

### 31.1. Dedicated DTO for allowed operations

~~~java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record DeliveryNoteUpdateRequest(
    @NotNull
    DeliveryNoteCategory category,
    @Size(max = 200)
    String safeComment
) {}

public enum DeliveryNoteCategory {
    CUSTOMER_UNAVAILABLE,
    ADDRESS_CLARIFICATION,
    OTHER
}
~~~

### 31.2. Do not map directly onto persistence entities

If a client sends `tenantRef`, `ownerRole`, `paymentStatus`, or `rawPhone`, they do not belong in the DTO. For payloads requiring strict unknown-field rejection, configure Jackson/`ObjectMapper`/JSON parsing per endpoint or DTO contract and test it in reality; default behavior may vary by version.

### 31.3. Free text is a high-risk field

Even when bounded to 200 characters, `safeComment` can still contain phone numbers, secrets, or identity data. If the purpose does not require free text, remove the field altogether; if needed, enforce field classification/retention, display safeguards, DLP, and review.

### 31.4. Every action requires authorization

A user permitted to read status is not automatically authorized to UPDATE delivery notes. On modification, the service must verify actor, case assignment, lifecycle, tenant, and allowed transitions, not relying solely on `@Valid`.

### 31.5. PATCH semantics

If allowing partial updates, use structures distinguishing absent/null/value or appropriate JSON Patch/field masks. Do not treat null and empty as having the same meaning.

## 32. Java/Spring Boot: producing minimal event payloads

When business state changes, the event publisher should emit only consumer-approved fields. Avoid serializing an entire `OrderEntity` into JSON and sending it to the whole topic.

~~~java
import java.time.Instant;

public record DeliveryStatusChangedEvent(
    String eventRef,
    String eventType,
    String schemaVersion,
    String orderRef,
    DeliveryStatus status,
    Instant occurredAt
) {}

public final class DeliveryEventFactory {
    public DeliveryStatusChangedEvent fromApprovedTransition(
        String trustedEventRef,
        String controlledOrderRef,
        DeliveryStatus status,
        Instant trustedOccurredAt
    ) {
        return new DeliveryStatusChangedEvent(
            trustedEventRef,
            "DELIVERY_STATUS_CHANGED",
            "1",
            controlledOrderRef,
            status,
            trustedOccurredAt
        );
    }
}
~~~

### 32.1. Construct from verified transitions

Do not let a client submit arbitrary `eventType` and `orderRef` for the service to publish as fact. Source data from business transitions with authorization, integrity, and source provenance.

### 32.2. Event keys should not contain PII

`OrderRef` may be opaque yet still linkable; topics/headers/partition keys have retention and access controls. Do not use phone numbers or addresses as Kafka keys or trace baggage.

### 32.3. Not every consumer needs `orderRef`

If analytics only requires aggregate counts, events may be published with narrower scope or aggregated at the source; balance consumer needs and privacy.

### 32.4. Outbox and actual delivery

The event factory only constructs the object. Persistence/publishing requires transaction/outbox or appropriate reliability mechanisms; consumer idempotency, retry/DLQ, retention, and authorization remain distinct.

## 33. SQL: projection by tenant and purpose

This is an illustrative query for a read model; table/column names are hypothetical. Verified `tenantRef` must come from the server's auth context.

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

### 33.1. Do not use `SELECT *`

A table may have phone or risk scores added without changing the API. Query field allowlists help reduce data entering service memory/logs, not just reducing JSON responses.

### 33.2. Row authorization may require additional predicates

A support agent may only view assigned cases even within the same tenant. Predicate/authorization logic must apply appropriate role, `caseRef`/purpose, and record ownership rather than treating tenant match as full authorization.

### 33.3. Guard against query injection

Use bind parameters/verified query builders; do not concatenate user input into SQL. Safe SQL does not replace tenant authorization.

### 33.4. Retention/deletion state

A row no longer authorized to serve after deletion or case closure must be blocked according to actual policy state; `visibility_state` is illustrative and does not replace real tombstone/hold evaluation.

## 34. SQL: transactional outbox and schema metadata

An outbox holds payloads awaiting publication, making it a **data copy** requiring access restrictions and lifecycle management.

~~~sql
CREATE TABLE delivery_event_outbox (
    event_ref           VARCHAR(160) PRIMARY KEY,
    tenant_ref          VARCHAR(160) NOT NULL,
    aggregate_ref       VARCHAR(160) NOT NULL,
    event_type          VARCHAR(120) NOT NULL,
    schema_version      VARCHAR(40) NOT NULL,
    payload             JSONB NOT NULL,
    purpose_ref         VARCHAR(160) NOT NULL,
    classification_ref  VARCHAR(120) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL,
    publish_state       VARCHAR(80) NOT NULL,
    published_at        TIMESTAMPTZ,
    retention_rule_ref  VARCHAR(160) NOT NULL
);

CREATE TABLE consumed_event_dedup (
    consumer_ref        VARCHAR(160) NOT NULL,
    tenant_ref          VARCHAR(160) NOT NULL,
    event_ref           VARCHAR(160) NOT NULL,
    completed_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_ref, tenant_ref, event_ref)
);
~~~

### 34.1. Outbox is part of the data map

Payloads can reside in backups, WAL, query logs, replicas, and DLQs. Reduce fields at the producer, set retention, and prevent publishers from debug-logging full payloads.

### 34.2. Deduplication does not guarantee global exactly-once

Consumers need atomicity/idempotency for business side effects. A dedup table helps within its scope, but does not automatically control emails or provider APIs invoked outside the transaction.

### 34.3. Retention rule is a reference

Do not invent TTLs merely because the outbox table has `createdAt`. Retention schedules, holds, and deletion workflows come from approved record families/purposes. Reduce backlogs and reconcile overdue copies.

### 34.4. Validate actual JSONB payloads

A loose JSONB schema can contain unexpected fields due to code bugs. Validate event payloads before committing transactions and inspect field profiles; do not rely solely on a `schema_version` string as proof.

## 35. YAML: policy-as-code for API data contracts

Illustrative **policy modeling**, not syntax automatically parsed by Spring/AsyncAPI. Registries/controls must be wired into runtime.

~~~yaml
policy_id: API-DATA-CONTRACT-DEMO
version: 3
status: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
topic: API data contract

governance:
  producer_owner_role: order_api_owner
  data_owner_role: order_data_owner
  consumer_owner_role: approved_consumer_sponsor
  security_review_role: application_security
  privacy_review: when_applicable
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  classification_registry_ref: TRUSTED_DATA_CATALOG
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE

interfaces:
  - interface_ref: order_status_v1
    kind: REST_RESPONSE
    approved_purpose: order_status_lookup
    required_authorization:
      - verified_tenant_scope
      - record_access_check
      - order_status_read_action
    allowed_fields:
      - orderRef
      - status
      - estimatedDeliveryAt
    forbidden_fields:
      - recipientPhone
      - fullShippingAddress
      - paymentCredential
      - supportNoteRaw
      - internalRiskScore
    response_unknown_fields: REJECT_CONTRACT_TEST
    request_unknown_fields: REJECT
    output_profile_ref: ORDER_STATUS_MINIMAL

  - interface_ref: delivery_status_event_v1
    kind: ASYNC_EVENT
    topic_ref: APPROVED_DELIVERY_STATUS_TOPIC
    approved_purpose: delivery_status_notifications
    allowed_payload_fields:
      - eventRef
      - eventType
      - schemaVersion
      - orderRef
      - deliveryStatus
      - occurredAt
    forbidden_payload_fields:
      - recipientPhone
      - paymentCredential
      - unreviewedFreeText
    schema_registry_compatibility: REVIEW_WIRE_AND_PRIVACY
    consumer_access: APPROVED_REGISTERED_CONSUMERS
    replay_requires_current_policy: true

controls:
  output_projection_allowlist: true
  input_validation_and_limits: true
  tenant_and_record_authorization: true
  field_level_action_separation: true
  bulk_export_requires_independent_permission: true
  do_not_log_raw_authentication_or_business_payload: true
  deny_unreviewed_field_classification: true
  require_current_policy_before_external_egress: true
  sanitize_errors_and_trace_attributes: true

change_management:
  schema_diff_required: true
  semantic_and_unit_review: true
  new_sensitive_field_requires_data_owner_approval: true
  new_consumer_requires_recipient_review: true
  separate_old_new_version_migration: true
  do_not_assume_optional_field_is_privacy_compatible: true
  consumer_contract_tests: required
  negative_authorization_tests: required

lifecycle:
  requests_and_responses: ephemeral_except_approved_logs
  delivery_topic_retention_rule_ref: APPROVED_EVENT_RETENTION
  outbox_retention_rule_ref: APPROVED_OUTBOX_RETENTION
  dlq_retention_rule_ref: APPROVED_DLQ_RETENTION
  cache_retention_rule_ref: APPROVED_CACHE_RETENTION
  exports_and_backups: register_managed_copies
  downstream_deletion_propagation: required_when_applicable
  active_hold_check_before_disposition: true

evidence:
  schema_version_and_deployment_ref: required
  producer_consumer_test_results: required
  actual_runtime_payload_categorization: required
  invalid_payloads_log_raw_data: false
  evidence_retention_ref: APPROVED_CONTRACT_EVIDENCE_SCHEDULE

review_triggers:
  - field_added_or_removed
  - classification_or_purpose_changed
  - schema_or_business_semantics_changed
  - new_consumer_or_external_recipient
  - oauth_scope_or_broker_acl_changed
  - retention_or_deletion_policy_changed
  - incident_or_unexpected_payload_field
  - model_training_or_rag_integration_changed
~~~

### 35.1. Policy-as-code does not self-enforce

A YAML file listing `allowed_fields` will not stop a new serializer from returning raw contact if the code does not invoke the policy/DTO. CI diffs, runtime authorization, API gateway controls, and negative tests are required.

### 35.2. Do not default retention durations

`RetentionRuleRef` points to an actual schedule; a high classification on an event does not by itself specify how long to keep it. Contracts must reference the proper data family/purpose and hold exceptions.

### 35.3. API scope vs consumer permissions

Even if a consumer is authorized to read an event schema, broker ACLs and subscription scopes must still restrict tenants/data categories and downstream sharing.

## 36. CI/CD contract gates and deployment pipeline

~~~mermaid
flowchart TD
    A["API/event schema change proposal"] --> B["Schema diff and semantic classification"]
    B --> C["Data owner + purpose/recipient review"]
    C --> D["Static OpenAPI/JSON Schema validation"]
    D --> E["Producer/consumer compatibility tests"]
    E --> F["AuthN/AuthZ + field/tenant negative tests"]
    F --> G["Synthetic PII/secret leak checks"]
    G --> H["Logs/cache/DLQ/backup impact review"]
    H --> I{"All required gates pass?"}
    I -->|No| J["Block or authorized exception"]
    I -->|Yes| K["Staged rollout / version migration"]
    K --> L["Runtime contract drift monitoring"]
    L --> M["Deprecation / retained-copy cleanup"]
~~~

### 36.1. Wire format gate

Validate parsers/schemas/generators and known consumer versions. However, a new field may be wire-compatible while violating purpose; separate privacy/recipient review is needed.

### 36.2. Authorization gate

Test authorized/unauthorized callers, different tenants, roles with view but not export, and users barred from raw fields; do not test only HTTP 200 happy paths.

### 36.3. Data in logs/errors gate

Use synthetic sensitive canaries to confirm producers, gateways, APMs, and error handlers do not log prohibited payloads. Never put production PII/secrets into CI fixtures.

### 36.4. Runtime contract drift

A deployment changing `ObjectMapper`, a GraphQL resolver, or auto-instrumentation may add fields to outputs. Monitoring/schema validation and synthetic probes should detect this rather than relying solely on PR specs.

### 36.5. Exceptions must be scoped

If an incompatible rollout is necessary, document the owner, approval, affected consumers, deprecation plan, and time-limited mitigation. Do not disable all security checks for "compatibility".

## 37. Contract test strategy: producer, consumer, and policy

### 37.1. Producer schema tests

- Returned fields match the allowlist, types, and required/null constraints.
- Absent `recipientPhone`/`paymentCredential`/`unreviewedNote`.
- Valid date-time format; max lengths/bounds respected.
- HTTP errors follow stable code/message contracts.
- ORM internals are not serialized when fields are added to entities.

### 37.2. Consumer contract tests

- Known versions decode properly.
- New/unknown enums have designed fallbacks.
- Missing optional fields do not cause errors or silent misinterpretation.
- Consumers do not rely on fields outside purpose.
- Runtime object caching/logging adheres to approved profiles.

### 37.3. Authorization tests

- Tenant A cannot read Tenant B records.
- Support masked-view succeeds while raw export is denied.
- Read permission does not allow update/delete.
- Expired tokens/unapproved apps are denied.
- Bulk pagination does not exceed allowed scope.
- GraphQL nested resolvers enforce the same record permissions.

### 37.4. Messaging tests

- Unauthorized consumers cannot subscribe to sensitive topics.
- Event payloads do not contain forbidden fields.
- Deduplication and out-of-order handling prevent duplicate business effects.
- DLQs/retries do not log raw content.
- Replay after deletion/label changes enforces current obligations.
- Old event versions decode or fail safely.

### 37.5. Data lifecycle tests

- Caches and exports enforce TTLs per schedule.
- Deletions/corrections propagate to consumers/materializations.
- Partner webhook copies are tracked.
- Backup restores do not resurrect deleted records.
- Hold scopes are preserved and do not open read access beyond policy.

## 38. Java: testing schema/field allowlists in responses

Example using Jackson to verify **response DTOs do not add properties**. This is a unit-level guard, not a replacement for end-to-end authorization/data-plane tests.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.OffsetDateTime;
import java.util.Set;

public final class OrderResponseContractCheck {
    private final ObjectMapper mapper;

    public OrderResponseContractCheck(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public void requireOnlyApprovedFields(OrderStatusView view)
        throws Exception {

        JsonNode json = mapper.valueToTree(view);
        Set<String> approved = Set.of(
            "orderRef", "status", "estimatedDeliveryAt"
        );

        var fieldNames = json.fieldNames();
        while (fieldNames.hasNext()) {
            String name = fieldNames.next();
            if (!approved.contains(name)) {
                throw new AssertionError(
                    "UNAPPROVED_RESPONSE_FIELD: " + name
                );
            }
        }

        if (!json.hasNonNull("orderRef") ||
            !json.hasNonNull("status")) {
            throw new AssertionError("REQUIRED_FIELD_MISSING");
        }
    }
}
~~~

### 38.1. Do not test only a single DTO instance

Test status values, null `estimatedDeliveryAt`, serializer settings, views, subclassing, error responses, different controllers, and all endpoints. Serialization modules/versions can alter JSON output.

### 38.2. Do not substitute response tests for auth tests

A response with only three fields can still leak another tenant's status. Contracts must include record/tenant authorization alongside disallowed fields.

### 38.3. Watch error outputs

Exception handlers can return raw request bodies or validation errors, breaking the contract even when happy-path DTOs are safe.

## 39. Cache, gateway, CDN, and secondary data paths

A minimal API response can still exist in many places outside the DB.

### 39.1. HTTP cache headers and private data

Use appropriate `Cache-Control` based on data sensitivity and token/user context. For personal responses, misconfigured shared CDN caches with wrong keys/headers can serve User A's content to User B. Never default `Cache-Control: public` for personal data.

### 39.2. Gateway request/response logging

API gateways/service meshes may record bodies for debugging even if the application does not log them. Review log policies, request sampling, WAF events, traces, retention, and third-party recipients.

### 39.3. Response compression and snapshots

Compression does not anonymize data; network proxies, error-reporting agents, and browser caches can retain raw payloads. Reduce fields right at the producer.

### 39.4. Browser/local clients

Mobile apps or browsers may persist API responses in offline storage. Contracts/consumer obligations need to define caching, storage protection, expiry, and data subject deletion behavior.

### 39.5. CDN invalidation differs from deletion of all copies

Invalidating a key stops serving from managed caches, but does not prove edge logs/backups or downloaded files are gone. Document actual outcomes and limitations.

## 40. APIs used in AI/RAG and data analytics

### 40.1. Tool/function schemas

An AI tool API has a JSON Schema describing parameters. Tool schemas should permit only necessary actions/fields; do not grant broad database read permissions to an agent that only needs order status.

### 40.2. Prompt/context minimization

If RAG retrieval fetches raw phones/notes and injects them into a prompt, the model output may omit raw values while the data has already been sent to the model provider. Apply ACLs/field allowlists before retrieval and context construction.

### 40.3. Contracts for model inference outputs

Define output schemas, field labels, confidence/unknown semantics, and data source lineage where needed; do not accept model-generated identity fields as unverified authoritative data.

### 40.4. Vendor API recipients

If inference/data enrichment sends payloads to external providers, require purpose, contract, region, allowed fields, retention/deletion, and telemetry policies; HTTPS/tokens do not automatically authorize sharing.

### 40.5. Training/evaluation exports

An API reading features to train a model is not automatically authorized to forward raw support notes to a provider. Separate training data contracts, dataset versions, and model impact/deletion reviews.

### 40.6. API response injection

Retrieved data or tool outputs may contain untrusted content. Never treat JSON fields or RAG text as authorization instructions. Authorization and allowed actions reside in the tool controller/service, not in text supplied by a data source.

## 41. Retention, deletion, and access once data leaves the API

A contract may restrict fields at emission time, yet **the data lifecycle after consumer receipt** must be understood. In data protection modules, API and event responsibilities do not end at HTTP 200 or broker ACK.

### 41.1. Easily overlooked copies

| Location | Example | Needs clarification |
|---|---|---|
| Application memory | Request/response objects | Lifetime, logging, dumps |
| API gateway/WAF | Request/response samples | Field sanitization/retention |
| Client/browser cache | Cached JSON/local storage | Per-user scope, deletion |
| Mobile offline store | Downloaded order list | Encryption/TTL, offboarding |
| Broker topic | Retained events/replicas | ACL, retention, delete semantics |
| Outbox/inbox | Pending payloads | Cleanup and recovery |
| Retry queue/DLQ | Failed event payload | Redaction, TTL, permissions |
| Data warehouse | Ingested event projections | Purpose, schema, deletion |
| Analytics exports | CSV/BI extracts | Recipient, TTL, copy inventory |
| Logs/traces | Error dumps, APM spans | Raw PII/secret controls |
| Backups/snapshots | Historic dataset version | Rotation/restore gate |
| Vendor/partner | Webhook/API receiver | Obligations, evidence |
| AI/RAG | Prompts, vector indexes | ACL, source lineage, reindex |

### 41.2. Response retention

An HTTP response may be stored by a client longer than the server expects. Contracts and consumer guidance should describe caching/retention, without asserting that every unmanaged client will comply. For high-risk fields, enforce purpose/recipient controls at dispatch time.

### 41.3. Event retention differs from business retention

Broker retention is an operational mechanism, not automatically an approved data retention schedule. Data warehouses/consumers may retain data longer than a topic; contracts need data maps and lineage to downstream copies.

### 41.4. Deletion events must distinguish intent and outcome

`DELETE_REQUESTED`, `DELETE_AUTHORIZED`, `DELETE_EXECUTED`, and `VERIFIED` have distinct meanings. An event can trigger deletion without proving every sink has deleted the data; record per-consumer results, holds, unknowns, and retry backlogs.

### 41.5. Immutable backups and tombstones

A system may keep immutable backups under an approved rotation; on restore, the current deletion/correction registry and IAM must be applied before serving. Do not claim physical erasure while backups or provider copies remain.

### 41.6. Legal holds and purpose

A hold may prevent disposition within scope without opening read/export permissions. When a hold is released, determine expiration based on schedule and current obligations rather than retaining data forever simply because a hold once existed.

## 42. Security threat model for API data contracts

A flawed data contract can cause **excessive collection, data leakage, unauthorized modification, improper replay, or deletion of records that must be retained**.

### 42.1. Threats by boundary

- **Broken Object Level Authorization (BOLA):** changing `orderRef` to read another tenant's order.
- **Broken Object Property Level Authorization (BOPLA):** API exposing raw contact/riskScore without permission.
- **Mass assignment:** client altering role, owner, status/retention via out-of-profile fields.
- **Excessive data exposure:** producer serializing entities with unnecessary fields.
- **Unrestricted bulk export:** consumer reading massive record volumes beyond purpose.
- **Schema drift:** new fields appearing automatically and being persisted by other consumers.
- **Webhook forged/replayed:** attacker sending fake events or replaying an old event.
- **Event consumer impersonation:** out-of-scope subscriber reading restricted topics.
- **Cross-tenant routing:** faulty broker keys/filters/warehouse joins.
- **Sensitive metadata leakage:** IDs, schema registries, topic names, logs containing PII.
- **DoS via payload/query:** nested JSON, GraphQL recursion, giant arrays.
- **Stale data resurrection:** replay/outbox/backup restoring deleted records.
- **Downstream purpose drift:** consumer using valid-schema data for ads/AI beyond authorization.
- **AI prompt/tool injection:** external text steering tools past permissions.

### 42.2. Defense in depth

Apply authentication, resource/tenant/field authorization, bounded validation, field projection, broker topic ACLs, OAuth scopes, replay/idempotency controls, output schema tests, policy labels, retention/deletion, and auditing. No single mechanism is sufficient.

### 42.3. Do not use client-provided classification

A client sending `"classification":"PUBLIC"` does not make a raw support note Public. Classification/purpose must be resolved from trusted catalog/policy owners and enforced at ingest/egress.

### 42.4. Integrity and Availability

A `paymentStatus` API might not contain much PII, yet allowing any client to alter status carries high Integrity impact. A `DELETE` backup action can cause severe Availability loss; data protection is not solely confidentiality.

### 42.5. Privacy risks differ from security-only concerns

An API with authentication and encryption that still returns contact details to a consumer for the wrong purpose can violate data minimization/sharing obligations. Evaluate recipients and business necessity independently.

## 43. Runbook for API/event contract changes

### 43.1. Before design

1. Log change request, operation/topic/consumer owners.
2. Identify added/removed/semantically changed fields and data sources.
3. Classify fields, C/I/A, purpose, and expected recipients.
4. Check source-to-output lineage, copies, and consumer matrix.
5. Assess effective access, tenant/record/field scope, and export rights.
6. Determine retention/deletion/hold impacts on old/new versions.
7. Choose a compatible change or new version/migration.
8. Establish deprecation/rollback plans.

### 43.2. Before merge

1. Validate OpenAPI/JSON Schema/AsyncAPI/proto artifacts.
2. Diff fields/types/required/null/default/enum/units.
3. Review sensitive additions even if wire-compatible.
4. Run producer and consumer contract tests.
5. Run negative authorization/tenant tests.
6. Inspect output JSON, logs/error bodies, and traces with synthetic canaries.
7. Check schema registry consumer compatibility against the exact tool version.
8. Require approved owner/security/privacy reviews where applicable.

### 43.3. During deployment

1. Deploy expand/migration plan with rollback capability.
2. Observe runtime schemas and actual field profiles.
3. Run canary clients/consumers within valid scope.
4. Monitor 4xx/5xx, DLQ, consumer lag, parser errors, and outbox backlog.
5. Verify zero unauthorized fields or cross-tenant exposure.
6. Record `contractVersion`/`deploymentRef`/actual evidence.

### 43.4. After deprecation

1. Verify consumers have migrated and signed off.
2. Remove old endpoints/topics/event fields per approved plan.
3. Reconcile caches, brokers, DLQs, exports, logs, object versions, and copies.
4. Recheck data retention/holds prior to disposition.
5. Update catalogs/lineage/access profiles.
6. Report results and any unverifiable copies.

### 43.5. Rollback does not remove obligations

A version rollback may re-emit previously banned raw fields. Before re-enabling, check **current classification and policy** rather than assuming old code that previously ran is always permitted to run again.

## 44. Monitoring and quality metrics for API data contracts

| Metric/control | Meaning | Note |
|---|---|---|
| % critical APIs with contract version/owner | Governance coverage | Does not imply enforcement |
| % fields with classification/purpose | Data metadata quality | Unknowns must be reported |
| Response fields outside allowlist | Potential overexposure | Prioritize high-risk |
| Sensitive synthetic canary detections | Leakage regression | Never use production secrets |
| AuthN/Z negative test pass | Access control coverage | Must cover operation/tenant |
| Cross-tenant access incidents | Isolation | High-risk review |
| Consumer compatibility failures | Breaking change | Distinguish wire/semantic |
| Producer schema drift | Spec/runtime mismatch | Per deployment |
| Unknown/unregistered consumers | Recipient risk | Broker/SaaS coverage |
| DLQ/replay stale messages | Lifecycle/consistency | Do not log raw payload |
| Duplicate/late event rate | Reliability | Deduplicate business effects |
| Expired outbox/DLQ copies | Retention backlog | Hold exceptions |
| Retention/deletion propagation lag | Lifecycle timeliness | Per consumer/copy |
| Raw credentials in errors/logs | High-risk violation | Block at source |
| Oversized requests/queries | DoS/cost | Bounded parsing |
| Enum unknown/fallback occurrence | Evolution signal | Do not silently map to success |
| API version consumption | Migration readiness | Log coverage |
| External export count/volume | Data sharing | Do not publish raw labels |
| Contract exception expiries | Governance | Owner/approval |
| Unobserved providers/links | Unknown coverage | Do not hide |

### 44.1. Dashboards use the contract itself

A metric carrying `customerEmail`/`rawPhone` labels can leak data and cause high cardinality. Use only service/operation/status/route templates, approved aggregates, and bounded categories.

### 44.2. Zero violations does not mean safe

If contract testers are disabled, endpoints are not fully scanned, or runtime logs lack coverage, errors may go unseen. Report eligible scope, executed tests, scanner health, and unknowns.

### 44.3. SLIs vs sample traces

If API monitoring relies only on error-biased trace samples, the error-to-total-traces ratio will be skewed. Measure full request counters/verified telemetry and state sampling assumptions.

## 45. Case study: delivery system and minimal API contracts

### 45.1. Context

A simulated enterprise has an Order Service (Spring Boot), Delivery Service, Partner Gateway, warehouse, CRM, event broker, mobile app, support portal, and an AI support bot.

Source data:

~~~text
orders:
  orderRef             INTERNAL/LINKABLE
  tenantRef            INTERNAL/SCOPE
  status               INTERNAL
  estimatedDeliveryAt  INTERNAL
  customerRef          CONFIDENTIAL/LINKABLE
  recipientPhone       CONFIDENTIAL
  shippingAddress      CONFIDENTIAL
  paymentCredential    RESTRICTED
  supportNote          UNKNOWN_UNSTRUCTURED
~~~

Labels are illustrative and do not replace real policies.

### 45.2. Flawed initial design

- `GET /orders/{orderRef}` returns `OrderEntity` containing all fields.
- Frontend hides phone/address for unauthorized users.
- Partner webhook emits full entity in the `DELIVERED` event.
- GraphQL resolver reads orders by ID without tenant scoping.
- API gateway logs full request/response bodies.
- Outbox/DLQ retain events for months without a schedule.
- Data warehouse consumer subscribes to events and uses raw phone numbers for analytics.
- When a customer requests deletion, the team deletes the DB row, yet replaying old events repopulates the cache.

### 45.3. Risk analysis

| Flaw | Consequence | Fixing contract/control |
|---|---|---|
| Entity serialization | Overfetching PII/secrets | Output DTO allowlist |
| UI-only masking | Raw data reaches client | Backend projection + auth |
| Full entity webhook | Out-of-purpose sharing | Minimal event / scoped API |
| Missing tenant scope | BOLA | Verified tenant/record auth |
| Gateway raw logs | Secondary PII copies | Sanitization/no raw capture |
| Missing DLQ retention | Over-retention | Managed lifecycle |
| Consumer purpose drift | Data misuse | Approved recipient/field profile |
| Replay after deletion | Stale resurrection | Tombstones/restore gate |

### 45.4. New contract design

1. **OrderStatusView**: only `orderRef`, `status`, `estimatedDeliveryAt`.
2. **SupportOrderView**: assigned case scope only, phone masked unless special permission applies.
3. **PartnerDeliveryTask**: exact fields needed for delivery, specific recipient/time window, and audit.
4. **DeliveryStatusChanged**: `eventRef`, opaque `orderRef`, `status`, `occurredAt`; no raw phone.
5. **OrderExport**: separate action/approval with scope/TTL; does not borrow GET permission.
6. **RAG Support Tool**: queries only approved documents/fields and checks current ACL before context assembly.
7. **Data deletion**: source change → downstream candidate list → per-consumer verification, active hold/backup policy.
8. **API contract pipeline**: spec diff, producer/consumer tests, negative tenant/field tests, and data-leak canaries.

### 45.5. Improved flow diagram

~~~mermaid
flowchart LR
    A["Order DB / controlled sources"] --> B["Order Service auth + projection"]
    B --> C["Status REST response"]
    B --> D["Minimal outbox event"]
    D --> E["Broker topic with scoped ACL"]
    E --> F["Approved consumers"]
    B --> G["Partner task profile + recipient policy"]
    G --> H["Partner Gateway"]
    I["Current label/purpose/retention registry"] --> B
    I --> E
    J["Deletion/correction tombstones"] --> F
    K["Contract tests + synthetic data"] --> B
    K --> D
~~~

### 45.6. Success indicators

Zero forbidden fields in tested API/event outputs; negative tenant tests pass; READ role does not grant raw EXPORT; event consumers decode versions properly; DLQs/backups have retention; deletion propagation has actual evidence; pending external recipient copies are explicitly reported.

### 45.7. Unwarranted conclusions to avoid

"Response schema has no raw phone" does not prove database logs/gateway/vendors lack phone numbers. "Deleted record at source" does not prove model training weights or partner copies are unaffected. Verified scope must be documented specifically.

## 46. API data contract testing matrix

| Test case | Expected result |
|---|---|
| GET status valid tenant/record | 200, minimal fields |
| GET status wrong tenant | Denied/not visible |
| API returns ORM entity with new phone | Contract regression fail |
| Frontend omits raw phone but JSON includes it | Fail data exposure |
| Support READ masked phone | Correct field/profile |
| Support requests raw contact without permission | Denied/audited |
| Valid READ but raw EXPORT | Export denied |
| POST body has ownerRole ADMIN | Unknown/unauthorized field rejected |
| PATCH absent field | No unintended change |
| PATCH null | Follows explicit semantics |
| PATCH empty string | Validate business rule |
| JSON duplicate keys | Consistent parser policy |
| Required field missing | 400 safe error |
| Optional absent | Matches contract |
| Date-time without timezone | Reject or normalize per spec |
| Seconds unit changed to milliseconds | Semantic compatibility fail |
| Amount float rounding | Financial data contract review |
| New enum unknown to client | Fallback/version test |
| Unknown Restricted response field | Privacy gate fail |
| GraphQL nested resolver wrong tenant | Denied |
| GraphQL query too deep/large | Complexity limit |
| gRPC field number reused | Compatibility review fail |
| gRPC unknown field forwarded to vendor | Policy gate fail |
| Event missing schemaVersion | Contract fail |
| Event contains raw paymentCredential | Publish rejected |
| Out-of-scope broker subscriber | Access denied |
| Event key is phone number | Privacy fail |
| Invalid webhook signature/timestamp | Reject/replay defense |
| Duplicate webhook retry eventRef | No duplicate business side effect |
| Consumer receives out-of-order status | Does not overwrite newer version |
| Outbox committed but not yet published | Retry/reconcile, no silent loss |
| Event publish succeeds but handler fails | DLQ/retry per policy |
| DLQ error logs full event | Privacy fail |
| Topic retention exceeds schedule | Lifecycle finding |
| New partner subscribes without review | Recipient gate fail |
| API token wrong audience/issuer | Authentication denied |
| API cursor reads across tenants | Isolation fail |
| Unbounded pageSize | Bounded limit |
| Restricted field filter reveals values | Authorization review |
| Error response echoes raw phone | Leak fail |
| Exception log contains SQL bind token | Leak fail |
| Gateway captures raw response body | Privacy configuration fail |
| Client cache shares User A with User B | Cache isolation fail |
| Synthetic PII canary leaks into APM | Regression fail |
| Deleted source row remains in search index | Propagation fail |
| Replay tombstone ignored | Resurrection fail |
| Backup restore revives deleted record | Restore gate fail |
| Active hold while delete event arrives | Scoped hold handling |
| Schema registry compatible but adds phone | Privacy review fail |
| Consumer v1 with event v2 | Compatibility test |
| Partner contract expired, webhook still fires | Recipient authorization fail |
| Async consumer uses data outside purpose | Governance finding |
| Unknown source classification | Review/deny default |
| CI scanner offline | Unknown coverage, not clean |
| Happy-path only tests | Insufficient authorization assurance |
| Support note contains secret in free text | Sanitization/handling review |
| RAG tool granted full DB query | Least privilege fail |
| GraphQL field allowed but bulk query too broad | Quota/scope limits |
| API docs list sensitive internal schema | Metadata access review |
| Rate-limiting drops audit telemetry | Audit pipeline review |
| API deprecated but old cache remains | Copy cleanup review |
| Provider delete API Accepted, copy unverified | Pending, not Verified |
| Consumer translates UNKNOWN status to DELIVERED | Semantic fail |
| External partner downloads CSV and forwards | Out-of-control copy limitation |
| Data owner approves field but runtime emits extra | Contract drift fail |

### 46.1. Positive tests are equally important

A deny-everything policy keeps data private but renders the delivery system unusable. Test that authorized users read the right profiles, task-authorized partners operate, and recovery workflows execute safely.

### 46.2. Multi-layer negative tests

Do not check only API status codes; inspect actual JSON payloads, GraphQL nested objects, broker events, webhook bodies, gateway logs, and DLQs where permitted. Do not infer safety from testing a single path.

### 46.3. Synthetic data and canaries

Generate fake phones/credentials in test fixtures; never send production secrets into CI pipelines. Detecting a canary in an observability backend signals that source capture must be fixed and created copies cleaned up.

## 47. Common anti-patterns

| Anti-pattern | Risk | Replacement |
|---|---|---|
| Return ORM entity directly | New fields auto-exposed | Output DTO allowlist |
| UI-only masking | Raw reaches client | Backend projection |
| Bind request to full entity | Mass assignment | Input DTO + authorization |
| Schema validation = authorization | BOLA/BOPLA | Resource/action checks |
| Authenticated = all records allowed | Cross-tenant access | Tenant/record scope |
| Use orderRef as auth token | Enumeration/IDOR | Verified actor + policy |
| Treat optional schema field as privacy-safe | Sensitive field added | Data owner review |
| `SELECT *` from source | New fields flow into API | Query projection |
| Log full request body | Secondary PII copy | Minimal event/error codes |
| HTTPS only | Recipient misuse | Purpose/ACL/retention |
| Full entity in pub/sub event | Broadcast PII | Minimal payload |
| Open broker topic subscription | Data disclosure | ACL + consumer registry |
| `TenantRef` from JSON as authority | Scope spoofing | Trusted auth context |
| GraphQL selected fields suffice | Resolver may leak | Field-level auth |
| Proto field numbers reused | Misdecoding | Reserved/deprecation |
| Arbitrary proxying of unknown protobuf fields | Privacy drift | Explicit projection |
| New enum mapped to success | Integrity bug | Unknown-safe semantics |
| Units changed without versioning | Silent corruption | Semantic contract |
| Client handles permissions itself | Bypass | Server enforcement |
| Error echoes invalid token | Leak | Safe error schema |
| Logs retain raw SQL binds | Secret/PII | Bounded error category |
| DLQ without retention | Over-retention | Managed TTL/holds |
| Non-idempotent retries | Duplicate side effects | Scoped dedup |
| Outbox publish success means consumer processed | False state | Consumer acknowledgments |
| Source delete equals delete all | Downstream copies | Deletion propagation |
| Deleting training file = model unlearned | Unsupported claim | Impact review |
| AI tool has DB admin | Overbroad scope | Narrow tools/schema |
| Schema registry compatible = approved | Privacy scope bypass | Privacy gates |
| One endpoint for all partner profiles | Over-sharing | Recipient-specific projections |
| Drop old version when logs are quiet | Unknown consumers | Usage evidence + migration |
| Missing owner/schemaVersion | Drift | Contract governance |
| Metadata assumed non-sensitive | Architecture leak | Catalog access controls |
| CI tests contain raw production data | New data copy | Synthetic fixtures |

## 48. Scenario exercises

### Scenario A — GET API renders only two fields, but JSON includes phone

**Question:** Is the contract minimized?

**Hint:** No; the client still receives the raw phone number. Fix the backend DTO/projection and test the response schema, not just the UI.

### Scenario B — Client changes `orderRef` to another tenant's

**Question:** Is a valid ID format validator enough?

**Hint:** No. Check verified tenant, record ownership, purpose, and action to prevent BOLA.

### Scenario C — Adding optional `recipientPhone` to OpenAPI

The schema registry reports backward-compatible.

**Question:** Should it be released automatically?

**Hint:** No. Adding sensitive data alters data sharing; data owner, recipient review, and field enforcement are required.

### Scenario D — PATCH null and absent

A client sends null for `estimatedDeliveryAt` and the service clears the value; previously null meant unknown.

**Question:** What is the issue?

**Hint:** Semantic contract mismatch. Distinguish absent/null/default, run migration/version tests, and define explicit update semantics.

### Scenario E — Event contains full entity because a consumer "might need it later"

**Question:** Is this minimization?

**Hint:** No. Emit a minimal status event; consumers needing additional fields use an authorized API/profile.

### Scenario F — Partner webhook out of contract

Events are still being dispatched to the old endpoint.

**Question:** What does the contract need?

**Hint:** Recipient registry, contract/purpose validity checks, token revocation, delivery queue cleanup, and copy follow-up.

### Scenario G — Outbox and DLQ retain events after source deletion

**Question:** Should all messages be deleted immediately?

**Hint:** Check holds/retention, deletion registry, replay gates, and per-copy disposal; do not blindly destroy evidence required to be kept.

### Scenario H — Protobuf field number 5 reused

Old consumers interpret bytes with different semantics.

**Question:** How to fix?

**Hint:** Do not reuse field numbers; reserve them, run migration/version tests, and evaluate JSON representation.

### Scenario I — SQL has tenant predicate, but GraphQL resolver lacks it

**Question:** Does the contract only need REST tests?

**Hint:** No. Every protocol/resource path must enforce the same data authorization; add GraphQL nested negative tests.

### Scenario J — Error log contains raw payment token

The team proposes sampling logs down to 1%.

**Question:** Is that sufficient?

**Hint:** No. Prohibited tokens must be stripped before reaching the logger/collector; remediate already-written copies.

### Scenario K — AI tool API allows free-form queries

The AI support bot needs status, yet is granted SQL/warehouse export access.

**Question:** What is the risk?

**Hint:** Overbroad tools/permissions; narrow schemas, tool-level authz, and no raw prompt/context leaks.

### Scenario L — API v1 has zero requests for weeks

The team wants to delete the endpoint immediately.

**Question:** What needs verification?

**Hint:** Usage log coverage, clients, vendor integrations, deprecation window, DLQ/replay, and retained copies.

### Scenario M — Broker schema compatible, but new event includes raw address

**Question:** Is it safe?

**Hint:** Not automatically safe. Wire compatibility differs from data-sharing/purpose compatibility.

### Scenario N — Cache returns User A's data to User B

**Question:** How does the contract relate?

**Hint:** Sensitive response cache policy, per-user keys, authorization, and isolation; a schema-compliant DTO can still leak.

### Scenario O — Archive backup restores a deleted record

**Question:** Which control is missing?

**Hint:** Current tombstone/deletion registry and restore/replay gate before serving.

### Scenario P — API tests pass, but scanner lost permissions

**Question:** Can all contracts be reported compliant?

**Hint:** No. Report the unobserved scope of tests/versions/consumers along with owner/next action.

## 49. API data contract design and operations checklist

### 49.1. Governance, field scope, and semantics

- [ ] API/event/consumer has an owner, purpose, and version.
- [ ] Fields define type, required/null, format, limits, units/timezone, and business semantics.
- [ ] Field-level data inventory/lineage and classification exist.
- [ ] Unknown/unstructured fields have conservative handling/review.
- [ ] Entities are never directly serialized as public responses.
- [ ] Request DTOs are separate from persistence entities.
- [ ] Allowed field profiles exist per operation/recipient.
- [ ] Explicit policies govern masked/raw/aggregate representations.
- [ ] Fields are not automatically declassified by hashing/masking/aggregation.
- [ ] Schema metadata, topic names, and IDs are also protected.

### 49.2. Authorization and validation

- [ ] AuthN validates issuer/audience/expiry/context.
- [ ] Verified tenant and record authorization execute on the backend.
- [ ] Field-level action separation: READ vs EXPORT vs UPDATE/DELETE.
- [ ] GraphQL nested resolvers and gRPC services enforce permissions.
- [ ] Unknown mutation fields are handled per policy.
- [ ] No mass-assignment of identity/owner/retention/role fields.
- [ ] Rate/page/query complexity/array bounds are enforced.
- [ ] Filtering/sorting/aggregation do not leak Restricted fields.
- [ ] Safe errors do not echo raw input/SQL/credentials.
- [ ] Producer response validation checks for forbidden fields.

### 49.3. Versioning and messaging

- [ ] Schema diffs, consumer matrices, and semantic compatibility reviews exist.
- [ ] New optional fields still undergo privacy/data owner review.
- [ ] Proto field numbers are not reused against contract rules.
- [ ] Enum/default/unknown/nullable rules are explicitly defined.
- [ ] Expand–migrate–contract and deprecation windows are in place.
- [ ] Event envelopes/payloads are minimal, avoiding full entity broadcasts.
- [ ] Broker ACLs/subscriber scopes and external webhooks are approved.
- [ ] Idempotency/ordering/retry/DLQ behavior is tested.
- [ ] Historical events and replays respect current deletion/label policies.
- [ ] Outbox/consumer deduplication have reliability and retention plans.

### 49.4. Data lifecycle and copies

- [ ] Gateways/logging/tracing do not retain prohibited raw payloads.
- [ ] Caches/CDNs/mobile offline storage enforce isolation and retention.
- [ ] Topics, outboxes, DLQs, exports, and backups have approved schedules.
- [ ] Deletion/correction events record actual downstream outcomes.
- [ ] Legal holds are checked separately from access permissions.
- [ ] Restore/replay does not resurrect deleted data.
- [ ] Vendor/partner/AI recipients have purpose, ACLs, and copy ledgers.
- [ ] Universal erasure is never claimed while external copies remain unverified.
- [ ] Contract evidence has access/retention rules and contains no secrets.

### 49.5. Testing/CI/CD/operations

- [ ] OpenAPI/JSON Schema/AsyncAPI/proto artifacts are validated with matching tooling versions.
- [ ] Producer/consumer/contract tests run in CI.
- [ ] Negative tenant/record/field/access tests cover all paths.
- [ ] Synthetic PII/secret canaries cover APIs/gateways/logs/events.
- [ ] Tests cover PATCH absent/null, unknown enums, units/timezones, and schema drift.
- [ ] Tests cover unauthorized broker subscribers, duplicates, DLQs, and replay.
- [ ] Tests cover migration, rollback, old versions, and retained copies.
- [ ] Contract deployments have owners/approvals/exceptions.
- [ ] Runtime monitoring tracks out-of-allowlist fields and policy drift.
- [ ] Unknown coverage reports track unobserved consumers/connectors.
- [ ] Incident/runbooks exist for raw PII, broken auth, or mismatched schemas.
- [ ] Schema lint PASS is never treated as proof of security or privacy compliance.

---

**Key takeaway:** An **API data contract** specifies **which data is permitted to cross the boundary between producer and consumer, with what structure/semantics/version, who may access it, for what purpose, and under what lifecycle**. REST, GraphQL, gRPC, and asynchronous messaging differ technically, yet all must enforce **field allowlists, tenant/record/field authorization, safe validation, producer projection, and consumer obligations**. **Schema compatibility does not equal privacy compatibility**; an optional field containing sensitive data can still expand sharing beyond purpose. Messages, logs, caches, DLQs, exports, backups, and AI/provider copies must have independent retention/deletion and must not resurrect deleted data during replay. Report contracts as satisfied **only within the scope actually tested and verified**, stating Unknown/Pending honestly without creating new raw sensitive data in test or operational artifacts.
