# Testing API Contracts, Schemas, and Data Validation Rules

## Learning Objectives

After this lesson, you can:

1. Explain **API contract**, **schema contract**, **consumer/provider contract**, and **data validation rules**; distinguish them from unit, integration, and end-to-end testing.
2. Design contracts for REST/HTTP and event-driven APIs; describe requests, responses, errors, authentication, authorization, idempotency, and versioning.
3. Use OpenAPI, JSON Schema, or AsyncAPI as an automatically verifiable specification source; understand the role of contract-first and generated clients.
4. Evaluate **backward compatibility**, **forward compatibility**, and schema evolution capabilities when consumers and providers are deployed at different times.
5. Design consumer-driven contract tests, provider verification, schema conformance, compatibility tests, and negative tests.
6. Build data validation rules across multiple layers: syntactic, structural, semantic, business, access control, and storage constraints.
7. Integrate contract checks into CI/CD and the Internal Developer Platform; manage the contract registry, owners, versions, drift, and change processes.
8. Measure contract quality using defect leakage, compatibility failures, consumer breakage, validation effectiveness, and developer feedback time.

## 1. Context: The API Still Returns HTTP 200, Yet the System Is Broken

A platform team releases an API to create workspaces for service teams. The API accepts a request, returns HTTP 200, and provides a workspace ID. However, after deployment, the portal fails to display the status; a new client cannot read a response field; a consumer misinterprets the `QUEUED` state as `READY`; or an event schema renames a field, causing old workers to fail when processing messages.

A few other examples:

- The provider changes the `owner` field from a string to an object. The JSON remains valid, but consumers calling string methods fail.
- The API changes an error code from `QUOTA_EXCEEDED` to `RESOURCE_LIMIT` without notice. Clients no longer display the right remediation.
- A previously optional field becomes required; older applications do not send the new field, so requests are rejected.
- An event adds a field with a default on the producer side, but the consumer uses a strict schema and rejects the entire message.
- API validation only checks data types, skipping domain conditions such as `expiry` having to be after `createdAt`.
- The database allows storing two resources with the same external ID because a unique constraint is missing; the API still returns success, but data is duplicated.
- The portal validates the request before sending, yet another client calls the API directly and bypasses validation.
- The documented schema states a field can be null, whereas the runtime serializer omits the field when null; consumers do not distinguish absent from explicit null.
- A migration changes a column type while old workers are still running, causing read/write failures during a rolling deployment.

These bugs do not necessarily appear in each service's unit tests. They lie at the **boundaries between components** and in the **meaning of the exchanged data**. That is why testing API contracts, schemas, and data validation rules is essential.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform is designed as an internal product that helps developers self-create services, provision resources, and deploy via standardized paths. The service catalog, templates, and self-service APIs all rely on contracts among the portal, control plane, provisioner, resource providers, and other consumers. Clear, tested contracts allow the platform team to iterate quickly without breaking developer workflows.

> **Principle:** an API is not considered compatible merely because it returns a syntactically valid response. The contract must accurately describe the behavior, semantics, permissions, and invariants that consumers actually depend on.

## 2. Distinguishing Contract, Schema, and Validation Rule

These three concepts are related but not identical.

| Concept | Question Answered | Example |
|---|---|---|
| **API contract** | What can a consumer call, what does it send, what does it receive, and what behavior is promised? | POST to create a workspace returns 202 and an operation ID |
| **Schema** | Which fields, types, formats, and constraints make up the data structure? | `workspaceId` is a string; `state` belongs to an enum |
| **Validation rule** | Is the data valid in the current business context and state? | `expiryAt` must be after `createdAt` |
| **Consumer expectation** | Which parts of the contract does a specific consumer actually use? | The Portal reads `operationId`, `state`, and `statusUrl` |
| **Provider behavior** | How does the service enforce the contract? | Checks quota before provisioning |
| **Data invariant** | Which conditions must always hold in the data? | One idempotency key never creates two workspaces |
| **Compatibility policy** | Which changes are permitted without breaking consumers? | Adding an optional response field |

### 2.1. An API Contract Is Broader Than an OpenAPI Schema

An OpenAPI document can describe paths, HTTP methods, request/response schemas, status codes, and security schemes. However, many behavioral commitments must be documented explicitly:

- Is a resource creation request synchronous or asynchronous?
- Is idempotency supported?
- Does retrying on a timeout create a second resource?
- When a resource is not yet ready, what state does the client receive?
- Does pagination use cursors or offsets?
- What stable structure and codes do error responses follow?
- Is a request authorized by user, team, project, or resource owner?
- Is event ordering guaranteed?
- Can a terminal state transition back to an active state?
- What are the retention period and deletion semantics?

**A valid schema does not prove correct behavior.** Contract testing must verify both the structure and the behavior that consumers rely on.

### 2.2. Data Validation Is More Than Type Checking

A request can be valid JSON yet invalid in business terms:

~~~json
{
  "workspaceName": "checkout-dev",
  "region": "restricted-region",
  "profile": "gpu-large",
  "maxLifetimeHours": -12,
  "ownerTeam": "team:unknown"
}
~~~

A JSON parser can read this. A schema can confirm all fields are strings/numbers. Yet business rules should reject it because `maxLifetimeHours` is negative or exceeds profile limits; the team does not exist or the user lacks permission to request on behalf of the team; the region is disallowed for the data classification; the GPU profile requires separate approval/quota; or the workspace name collides within a scope requiring uniqueness.

Therefore, validation should be layered and tested at each layer.

## 3. Contract Participants

In a distributed system, consumer and provider are relative roles. A service can be a consumer of one API while simultaneously serving as a provider to a downstream service.

| Component | Example Role | Contract to Test |
|---|---|---|
| Developer Portal | Consumer of Workspace API | Request, response, operation state, errors |
| Workspace API | Provider to Portal; consumer of Policy API | API contract and policy result contract |
| Provisioner | Consumer of Compute/Storage providers | Resource request, status, idempotency |
| Service catalog | Consumer of metadata API | Entity schema, owner, lifecycle |
| CI workflow | Consumer of Artifact/Build API | Build status, digest, provenance |
| Event worker | Consumer of `WorkspaceReady` event | Event schema, ordering, duplicate delivery |
| Database | Provider to persistence layer | Column constraints, transaction semantics |
| External resource provider | Provider for cloud/cluster operations | API version, errors, eventual consistency |

### 3.1. Consumer Contract and Provider Contract

A **consumer contract** records what a consumer needs from a provider. It should focus on the parts actually used rather than copying the entire provider schema.

A **provider contract** describes the behaviors a provider commits to. The provider must verify that its actual implementation satisfies the published contract.

For example, the Portal needs to:
- Send a workspace creation request with a profile and repository reference.
- Receive an operation ID.
- Poll the status endpoint.
- Display `READY`, `FAILED`, or `WAITING_FOR_CAPACITY`.
- Read a stable error code to display remediation.

The Portal may not need to read every internal field of the provisioner. If a consumer depends on an uncommitted field, that is coupling that must be identified.

### 3.2. Contract Ownership

Every contract should have a provider owner, consumer owners, a schema/contract owner, a version/revision, a compatibility policy, test evidence, and a deprecation policy. Never leave a contract as an unowned OpenAPI file in a repository. A contract must have an owner and lifecycle just like a product.

## 4. Contract-First vs. Code-First

### 4.1. Contract-First

Contract-first starts by designing the schema and behavior, reviewing with consumers, and then implementing the provider and clients.

Benefits:
- Consumers can build mocks/clients before the provider is ready.
- API design is reviewed independently of implementation.
- Schemas and error semantics can be standardized.
- CI can detect breaking changes early.
- Documentation and generated clients share an authoritative source.

Risks:
- The contract may describe something the provider has not yet implemented.
- Overly rigid contract-first processes can slow down experimentation.
- Without runtime verification, the document easily drifts.

### 4.2. Code-First

Code-first starts from the implementation and generates the schema and documentation. This works well when frameworks accurately generate OpenAPI/JSON Schema from annotations or type definitions.

Risks:
- The contract may expose implementation details that should not be public.
- Annotations can be missing or carry inaccurate semantics.
- Small code changes can accidentally alter the API.
- A generated schema does not by itself prove behavior.

### 4.3. Combining Both Approaches

1. Consumers and providers agree on API behavior and schema.
2. The contract is reviewed and version-controlled.
3. The implementation generates or validates the contract from source.
4. CI compares the generated contract against the approved version.
5. Provider tests verify runtime behavior.
6. Consumer tests verify actual expectations.

**The source of truth must be explicitly designated.** Do not allow OpenAPI, generated TypeScript types, and the README to act as independent sources of truth.

## 5. REST API Contracts with OpenAPI

OpenAPI describes HTTP APIs in a machine-readable format. It supports paths, operations, parameters, request bodies, responses, schemas, authentication, and metadata.

### 5.1. Example Workspace Creation API

This is a **condensed OpenAPI 3.1 example** for a hypothetical IDP API. It illustrates a contract, not an existing endpoint in a specific system.

~~~yaml
openapi: 3.1.0
info:
  title: Internal Developer Platform Workspace API
  version: 1.0.0
paths:
  /platform/v1/workspaces:
    post:
      operationId: createWorkspace
      summary: Request a development workspace
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 16
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateWorkspaceRequest'
      responses:
        '202':
          description: Request accepted for asynchronous provisioning
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/WorkspaceOperation'
        '400':
          description: Invalid request
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '403':
          description: Caller is not allowed to request this workspace
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '409':
          description: Idempotency conflict or incompatible current state
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Request quota exceeded
          headers:
            Retry-After:
              schema:
                type: integer
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '500':
          description: Unexpected provider failure
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateWorkspaceRequest:
      type: object
      additionalProperties: false
      required:
        - componentRef
        - repository
        - ref
        - profile
      properties:
        componentRef:
          type: string
          minLength: 1
        repository:
          type: string
          minLength: 1
        ref:
          type: string
          minLength: 1
        profile:
          type: string
          minLength: 1
        region:
          type: string
    WorkspaceOperation:
      type: object
      additionalProperties: false
      required:
        - operationId
        - workspaceId
        - state
        - statusUrl
      properties:
        operationId:
          type: string
        workspaceId:
          type: string
        state:
          type: string
          enum:
            - VALIDATING
            - PROVISIONING
            - READY
            - FAILED
        statusUrl:
          type: string
          format: uri-reference
    Problem:
      type: object
      required:
        - code
        - title
      properties:
        code:
          type: string
        title:
          type: string
        detail:
          type: string
        correlationId:
          type: string
~~~

In this example, the request does not accept `ownerTeam` or `trustLevel` from the client as verified truth. The provider determines the principal/team from identity and policy. A `202` response only indicates the request was accepted for processing; it does not mean the workspace is `READY`.

### 5.2. Request/Response Contract Tests

Useful assertions include:
- POST path and method are correct.
- `Idempotency-Key` header is required.
- Valid requests are accepted and return `202`.
- Response includes `operationId`, `workspaceId`, `state`, and `statusUrl` with correct types and formats.
- Invalid requests return `400` matching the `Problem` schema.
- Callers without sufficient permissions receive `403`.
- Quota denial returns a stable error contract.
- Retrying with the same idempotency key does not create two workspaces.
- Polling the status URL returns valid states according to the state machine.
- A terminal state never transitions back to an invalid state.

### 5.3. HTTP Semantics Are Part of the Contract

| Code | Common Meaning | Consumer Handling |
|---|---|---|
| 200 | Request succeeded, representation returned | Read response body per schema |
| 201 | Resource created | Process `Location`/resource identity |
| 202 | Accepted for asynchronous processing | Poll/subscribe to status |
| 204 | Success, no body | Do not parse JSON |
| 400 | Invalid request | Display field errors/remediation |
| 401 | Unauthenticated or invalid credential | Sign in/refresh per policy |
| 403 | Authenticated but unauthorized | Do not retry indefinitely |
| 404 | Resource/route does not exist or is not disclosed | Distinguish per contract |
| 409 | Conflict with state or idempotency | Refresh state or handle conflict |
| 422 | Request understood but violates business rules if API chooses to use it | Display validation errors |
| 429 | Rate/quota limit | Respect `Retry-After`/backoff |
| 5xx | Provider/gateway failure | Retry conditionally using idempotency |

Not every API has to use `422`; the organization must pick consistent semantics. Never return `200` for an operation that has already failed merely because the request was enqueued.

### 5.4. Error Schemas Must Be Stable

Error responses should contain a stable machine-readable code; a human-readable title/detail free of secrets; field-level violations where appropriate; a correlation/request ID; retryability or retry guidance if supported by the contract; and a documentation link or remediation code.

Clients should branch on `code`, not parse the `detail` string to drive logic. The `detail` text may be rewritten or localized.

## 6. Contracts for Event-Driven APIs with AsyncAPI

REST is not the only boundary. The platform may emit events such as `WorkspaceRequested`, `WorkspaceReady`, `WorkspaceFailed`, or `ResourceExpired`. Consumers need to know the channel, message name, payload schema, headers, delivery semantics, and version.

### 6.1. Example Event Schema

~~~yaml
asyncapi: 3.0.0
info:
  title: Workspace Lifecycle Events
  version: 1.0.0
channels:
  workspaceLifecycle:
    address: platform.workspace.lifecycle
    messages:
      WorkspaceReady:
        $ref: '#/components/messages/WorkspaceReady'
operations:
  publishWorkspaceReady:
    action: send
    channel:
      $ref: '#/channels/workspaceLifecycle'
    messages:
      - $ref: '#/channels/workspaceLifecycle/messages/WorkspaceReady'
components:
  messages:
    WorkspaceReady:
      name: WorkspaceReady
      contentType: application/json
      payload:
        type: object
        additionalProperties: false
        required:
          - eventId
          - eventType
          - occurredAt
          - workspaceId
          - operationId
          - profile
        properties:
          eventId:
            type: string
          eventType:
            const: WorkspaceReady
          occurredAt:
            type: string
            format: date-time
          workspaceId:
            type: string
          operationId:
            type: string
          profile:
            type: string
~~~

This is an illustrative example; AsyncAPI syntax and capabilities must be verified with the toolchain version used by the organization.

### 6.2. Event Semantics to Document

- **Delivery:** at-most-once, at-least-once, or broker-specific behavior.
- **Ordering:** is ordering within a partition/key guaranteed?
- **Duplication:** can a consumer receive the same event multiple times?
- **Idempotency:** how does the consumer handle duplicate events?
- **Schema evolution:** how do older consumers handle new fields?
- **Retry/dead-letter:** how are transient and permanent errors distinguished?
- **Event time:** `occurredAt` differs from when the consumer receives the event.
- **Correlation:** which request/operation does the event link to?
- **Security:** does the event contain PII, credentials, or internal details?

Never assume a message broker always delivers events exactly once or in global order. The contract must reflect the actual guarantees of the transport and consumer logic.

### 6.3. Testing Event Consumers

Consumer tests should verify that valid messages are parsed and processed; optional absent/null/default fields are interpreted properly; duplicate events do not produce duplicate side effects; late-arriving events do not roll back state; unknown event types are handled per policy; malformed payloads are rejected/quarantined with observability; and the consumer does not use the event payload as a source for authenticating principals or permissions.

## 7. Schema Contracts: JSON Schema, Databases, and Message Formats

Schemas can describe JSON payloads, database records, event messages, protobuf messages, or import/export files.

### 7.1. JSON Schema

JSON Schema validates types, required fields, formats, min/max, lengths, patterns, enums/consts, nested objects and array items, additional properties, conditional schemas, and composition.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["workspaceId", "createdAt", "expiresAt", "state"],
  "properties": {
    "workspaceId": {
      "type": "string",
      "minLength": 1
    },
    "createdAt": {
      "type": "string",
      "format": "date-time"
    },
    "expiresAt": {
      "type": "string",
      "format": "date-time"
    },
    "state": {
      "type": "string",
      "enum": ["PROVISIONING", "READY", "FAILED", "SUSPENDED"]
    },
    "labels": {
      "type": "object",
      "additionalProperties": {
        "type": "string"
      }
    }
  }
}
~~~

JSON Schema checks structure and some constraints. It does not automatically verify that `expiresAt` is after `createdAt` unless the validator has a corresponding custom rule; nor can it know whether the caller is authorized to create a workspace.

### 7.2. Absent, Null, and Default

Three states must be distinguished:
- **Absent** field: not sent or not returned.
- **Null** field: explicitly sent with a `null` value if allowed by the schema.
- **Default** field: the consumer/provider applies a value according to defined semantics.

Not every JSON Schema validator automatically populates defaults. Defaults in a schema are often annotations unless the implementation actively applies them. The contract must clarify whether the provider applies the default or the consumer must send it.

### 7.3. Database Schema Contracts

A database schema includes column types, nullability, defaults, primary/foreign keys, unique/check constraints, indexes and query behavior, transaction/isolation expectations, migration order, and compatibility windows.

Database constraints protect invariants at the storage tier even when multiple APIs or jobs write concurrently. API-level validation is still needed to return user-friendly errors; database constraints are the final line of defense protecting correctness against race conditions.

### 7.4. Other Schema Formats

| Format | Common Use | Compatibility Notes |
|---|---|---|
| JSON Schema | JSON APIs/payloads | Draft/version, `required`, `additionalProperties` |
| OpenAPI schemas | REST request/response | Tooling may interpret formats/nullability differently |
| AsyncAPI | Event APIs | Message/channel/operation and payload schema |
| Avro | Event/data serialization | Compatibility via reader/writer schema and registry |
| Protocol Buffers | RPC/event/binary messages | Field numbers, reserved fields, wire compatibility |
| SQL schema | Persistent data | Expand/contract migrations, constraints |
| GraphQL schema | Query/mutation APIs | Field deprecation, nullability, resolver behavior |

Do not apply a single compatibility rule across all formats. Protobuf field numbers must never be reused; JSON consumers may be strict or tolerant; database migrations must account for multiple app versions running concurrently.

## 8. Schema Evolution and Backward/Forward Compatibility

### 8.1. Definitions by Direction of Change

Suppose a producer/provider evolves a schema from V1 to V2:

- **Backward compatibility (old reader reads new writer):** old consumers can still read data produced by the new producer.
- **Forward compatibility (new reader reads old writer):** new consumers can still read old data.
- **Full compatibility:** satisfies both directions according to the format/registry policy.
- **Breaking change:** a change that prevents one or more valid consumers from continuing to operate.

The terms backward/forward may be defined from different perspectives in some schema registries; always specify the **writer/reader direction** when describing policy.

### 8.2. Common Change Rules for JSON APIs

| Change | Risk | Handling Approach |
|---|---|---|
| Add optional response field | Low for tolerant readers; potentially high for strict schemas | Verify consumer behavior |
| Add required request field | Breaking for old clients | Default/optional transition or version |
| Remove response field | Breaking if consumers still use it | Deprecation, usage check, version |
| Change field type | Usually breaking | New field + migration |
| Change enum value | May break exhaustive switches | Unknown value handling or version |
| Narrow accepted range | May break previously valid requests | Version/rule migration |
| Change meaning while keeping name | Very dangerous, silent semantic break | New field/explicit version |
| Change absent/null/default behavior | Can break business logic | Specific contract tests |
| Change error code | Breaks client branching | Keep code or deprecate with notice window |

### 8.3. Additive Changes Are Not Always Safe

Adding a field can break consumers using strict schemas with `additionalProperties=false`; generated clients using exhaustive enums/unions; signature/hash logic computed over the entire payload; consumers that re-serialize payloads to providers that reject unknown fields; or data pipelines with strict schema registries.

Therefore, never assume "adding a field is always backward compatible." Verify actual consumers and compatibility policies.

### 8.4. Expand-and-Contract Migration

When a field needs to change, you can:
1. **Expand:** add the new field; the provider supports both old and new.
2. **Dual-read/write:** read new and old data; write in sync if needed.
3. **Migrate consumers:** move each consumer to the new field.
4. **Observe:** verify no consumers still use the old field.
5. **Deprecate:** announce the removal deadline.
6. **Contract:** remove the old field after the compatibility window closes.

For databases:
- Add a nullable column or appropriate default.
- Deploy app code that reads both forms.
- Backfill data in batches.
- Switch writers to the new field.
- Add constraints once existing data is valid.
- Stop reading the old field, then drop the column.

Never deploy a destructive migration alongside new code if old instances remain running during a rolling deployment.

## 9. Multi-Layer Testing of Data Validation Rules

Validation should be layered so rules live in the right place and cannot be bypassed.

| Layer | Checks | Example |
|---|---|---|
| **Transport/parsing** | Whether body parses and content type is valid | Malformed JSON returns `400` |
| **Structural/schema** | Type, required, length, enum, format | `profile` is a valid string |
| **Semantic** | Relationships between fields | `expiresAt > createdAt` |
| **Domain/business** | Business rules | GPU profile requires entitlement |
| **Authorization** | Does principal have permission on resource? | User only creates workspaces in allowed teams |
| **State transition** | Is operation valid in current state? | Cannot suspend a `DELETED` workspace |
| **Persistence** | Invariants protected under concurrent writes | Unique idempotency key |
| **Cross-service** | Relationships with other systems | Region matches data classification |

### 9.1. Where to Validate?

- **Client/UI:** fast feedback and input guidance; not a security boundary.
- **API edge:** parsing, request size, basic schema, rate limits.
- **Application/domain layer:** business rules, authorization, state transitions.
- **Database:** unique, foreign key, check constraints, transaction invariants.
- **Async consumer:** validate event/schema and check state before side effects.
- **Downstream provider:** verify resource-specific rules at the target system.

Do not duplicate every business rule into the frontend. The server/provider must be the final authority.

### 9.2. Example Domain Rules

A workspace request may need:
- The profile exists and is currently supported.
- The user belongs to the component's owner team or has delegated permission.
- The region is within the allowed set for the classification.
- The requested lifetime does not exceed the profile maximum.
- The team has sufficient quota and budget policy allowance.
- The repository/ref is permitted for use.
- The resource class is compatible with the project type.
- The idempotency key is not reused for a different payload.

### 9.3. Cross-Field Validation

Examples: `expiresAt` must be after `createdAt`; `minReplicas` is not greater than `maxReplicas`; `storageGiB` is not below the profile minimum; `startDate` is before `endDate`; currency matches amount; event sequence/version is valid for the operation state.

Schemas can validate individual fields; domain validators must check relationships and semantics.

### 9.4. Structured Validation Errors

~~~json
{
  "code": "VALIDATION_FAILED",
  "title": "Workspace request is invalid",
  "violations": [
    {
      "field": "maxLifetimeHours",
      "rule": "MAXIMUM_EXCEEDED",
      "message": "Requested lifetime exceeds the selected profile limit"
    },
    {
      "field": "region",
      "rule": "REGION_NOT_ALLOWED",
      "message": "Selected region is not allowed for this project"
    }
  ],
  "correlationId": "req-7f32"
}
~~~

Clients should use `code` and `rule` to determine behavior; human-facing `message` text may change or be translated. Never include internal policy secrets, SQL details, or stack traces in responses.

## 10. Consumer-Driven Contract Testing

Consumer-driven contract testing (CDCT) captures the expectations a consumer actually needs and verifies that the provider satisfies them.

### 10.1. Workflow

1. The consumer writes tests describing the requests it sends and the responses it expects.
2. Tests generate a contract artifact.
3. The contract is published to a registry or versioned shared location.
4. The provider runs verification against contracts from relevant consumers.
5. Results are tagged with the provider version/build.
6. The pipeline decides deployment eligibility based on compatibility policy.

### 10.2. Why Consumer-Driven?

A provider may expose a large API with many fields and behaviors. Each consumer depends on only a subset. CDCT detects changes that break the exact parts consumers use, avoiding the need to spin up a full integration environment for every combination.

### 10.3. Limitations

- Does not automatically test every consumer if consumers do not publish contracts.
- Does not prove all end-to-end business flows.
- Contracts can become stale if consumers do not update them.
- Provider verification does not prove production deployment configuration is correct.
- Secrets, test data, and endpoint interactions must be managed safely.

### 10.4. Consumer Expectation Pseudocode

~~~typescript
// Illustrative pseudocode, not tied to a specific Pact library.
const expectedRequest = {
  method: "POST",
  path: "/platform/v1/workspaces",
  headers: {
    "Content-Type": "application/json",
    "Idempotency-Key": "test-request-000001"
  },
  body: {
    componentRef: "component:default/checkout-api",
    repository: "scm-repo-415",
    ref: "refs/heads/feature/test",
    profile: "node-medium"
  }
};

const expectedResponse = {
  status: 202,
  body: {
    operationId: "operation-example",
    workspaceId: "workspace-example",
    state: "PROVISIONING",
    statusUrl: "/platform/v1/operations/operation-example"
  }
};
~~~

Pseudocode illustrates expectations, not a directly runnable test. An actual contract framework creates interactions, mocks the provider, and publishes artifacts in its own way.

## 11. Provider Verification and Schema Conformance

### 11.1. Provider Verification

The provider runs its real implementation or a test instance against interactions from consumer contracts. It must verify endpoint/method/path; header/query/body parsing; response status/body/headers; error behavior; auth behavior per principal/test fixture; state transitions and idempotency; and that the provider does not return out-of-contract data that leaks information.

### 11.2. Schema Conformance

Schema conformance tests check runtime payloads against the published schema:
- Valid requests are accepted.
- Requests violating the schema are rejected.
- Responses/events emitted by the provider conform to the schema.
- Unknown fields are handled according to policy.
- Optional/nullable/default semantics are accurate.
- Format validators are properly enabled.

A schema validator may ignore certain formats if assertions are not configured on. You must verify validator behavior and version, not just inspect the schema file.

### 11.3. Contract Drift

Contract drift occurs when documentation, generated clients, and runtime behavior fall out of sync. Detect it via:
- Generating OpenAPI from implementation and diffing against the committed version.
- Validating sampled runtime requests/responses.
- Provider verification in CI.
- Consumer contract verification.
- API inventory and runtime telemetry.
- Reviewing changes with impact analysis.

Never auto-commit every generated diff. CI should display the diff, require owner review, and classify breaking, additive, and metadata-only changes.

## 12. Schema Compatibility Testing

### 12.1. Compatibility Matrix

| Producer | Consumer | Check |
|---|---|---|
| V1 | V1 | Baseline behavior |
| V2 | V1 | Can old readers read new payloads? |
| V1 | V2 | Can new readers read old payloads? |
| V2 | V2 | Is new behavior correct? |
| Old app + new DB | Rolling deployment compatibility |
| New app + old DB | Deploy ordering compatibility |
| Old event + new consumer | Event replay/backfill compatibility |
| New event + old consumer | Consumer rollout window |

Not every pair needs testing for every service. Select the matrix based on deployment strategy, retention, rollback needs, and format semantics.

### 12.2. Database Expand-Contract Test

A useful migration test:
1. Create the database at schema revision N.
2. Run the old application version and confirm behavior.
3. Apply migration N→N+1 using the production strategy.
4. Run the old application within the compatibility window.
5. Run the new application.
6. Verify reads/writes and constraints.
7. Backfill sample data.
8. Verify rollback/forward recovery per policy.

Not every migration can be rolled back safely. If a destructive migration has already deleted data, rollback requires backup/restore or a forward fix; contract tests must reflect that reality.

### 12.3. Event Schema Compatibility

For event streams, consumers may read long-lived messages in topics or archives. New schemas must be tested against new events from new producers; old stored events; new consumers reading both; old consumers during rolling deployment; unknown fields and enum values; and replay plus duplicate/out-of-order events.

Schema registry compatibility modes can help partially, but business semantics and consumer behavior still require testing.

## 13. Negative Testing, Boundary Testing, and Property-Based Testing

### 13.1. Negative Tests

Verify invalid data, unauthorized access, and invalid states:
- Missing required fields.
- Wrong type/format.
- Overly long strings or out-of-range numbers.
- Unknown enum values.
- Null when disallowed.
- Disallowed fields sent.
- Non-existent resource ID.
- Unauthorized principal.
- Duplicate idempotency key with a different payload.
- Invalid state transition.
- Rate/quota exceeded.
- Malformed event or unsupported version.

### 13.2. Boundary Tests

Test at boundaries:
- `minLength-1`, `minLength`, `maxLength`, `maxLength+1`.
- Lifetime equal to 0, equal to max, exceeding max.
- Timestamps close together, equal, and reversed.
- Integer min/max and overflow.
- Empty array, single item, max items, exceeding max.
- Unicode, whitespace, case sensitivity.
- Decimal precision and rounding.
- Expired or invalid pagination cursor.

### 13.3. Property-Based Tests

Property-based testing generates many inputs and verifies invariants rather than relying solely on fixed examples.

Example properties:
- For every valid request, the response operation ID is non-empty.
- Idempotency retries with the same key and payload do not create additional resources.
- For any negative lifetime, validation rejects the request.
- A `DELETED` workspace cannot transition back to `READY`.
- Duplicate events do not increase side-effect counts.
- A user cannot read resources outside their authorized scope.

Property-based testing is useful for parsers, serializers, date/range logic, and state machines. Keep seeds/replay to reproduce failures.

### 13.4. Fuzz Testing

Fuzzing can uncover parser edge cases, malformed payloads, and crashes. Run it in a sandboxed environment with resource limits and no real data. Fuzz tests do not replace contract tests or business examples; they complement coverage for unexpected inputs.

## 14. Data Rules and Database Constraints

### 14.1. API Validation and Database Constraints Complement Each Other

For example, a workspace name must be unique within a project:
- The API validator checks first and returns a friendly error.
- A database unique constraint protects against two concurrent requests checking and inserting simultaneously.
- Conflict mapping translates the DB constraint error into a `409` or validation response per contract.
- Telemetry records the constraint code and correlation ID without leaking SQL.

If you only validate at the API, race conditions can create duplicates. If you only rely on DB constraints, consumers receive cryptic errors.

### 14.2. Invariants to Protect

| Invariant | Appropriate Enforcement Layer |
|---|---|
| Unique workspace ID | Database primary key |
| One idempotency key does not create multiple operations within scope | Unique constraint + transaction |
| Owner must exist | Foreign key or domain lookup depending on ownership model |
| Expiry after creation | Domain validation and DB check if feasible |
| Valid resource state transition | Domain state machine + concurrency control |
| Quota not exceeded by concurrent requests | Atomic reservation/transaction |
| Event side effect applied only once per event ID | Consumer idempotency store |
| Referential integrity of resource mappings | Foreign keys/reconciliation |

Some invariants spanning multiple systems cannot rely solely on database constraints; they require workflows, sagas, reconciliation, and compensating actions.

### 14.3. Transaction and Concurrency Tests

Tests should simulate two requests concurrently creating a resource with the same idempotency key; two requests concurrently consuming the last unit of quota; a delete concurrent with an update; duplicate events arriving while a consumer retries; and a migration running while old workers still process messages.

Verify transaction isolation, unique constraints, optimistic locking/version fields, and retry semantics.

## 15. Testing API Security and Authorization Contracts

### 15.1. Authentication and Authorization Differ

- **Authentication:** who is calling?
- **Authorization:** what action is that principal permitted to perform on which resource?
- **Validation:** is the request valid per schema and domain rules?
- **Audit:** how are decisions and actions recorded?

A schema-valid request from an unauthorized user must still be rejected. Never treat client-sent `ownerTeam` or `projectId` as proof of authorization.

### 15.2. Principal Test Matrix

| Principal | Action | Expected Outcome |
|---|---|---|
| Developer on right team | Create workspace in allowed project | Allow |
| Developer on other team | Create workspace in private project | Deny |
| Workspace workload identity | Poll operation within scope | Allow |
| Workspace workload identity | Call cluster-admin provisioning API | Deny |
| Untrusted CI job | Request release credential | Deny |
| Protected CI job | Publish artifact per policy | Scoped allow |
| Expired service account | Create new resource | Deny |
| Platform operator | Break-glass operation | Approval/audit per policy |

### 15.3. Do Not Leak Data in Validation Errors

Responses should not reveal whether a private resource exists if disallowed by policy; SQL queries, internal schemas, or stack traces; secrets, tokens, or connection strings; sensitive policy details that aid bypassing; or another tenant's data.

The contract must define error behavior and be tested per principal.

## 16. Contract Testing in CI/CD

### 16.1. Reference Pipeline

~~~mermaid
flowchart TD
    Change["API/schema change"] --> Lint["Lint OpenAPI / schema"]
    Lint --> Diff["Breaking-change analysis"]
    Diff --> Consumer["Consumer contract tests"]
    Consumer --> Provider["Provider verification"]
    Provider --> Data["Validation / migration / invariant tests"]
    Data --> Security["AuthZ and negative tests"]
    Security --> Review["Owner review and compatibility decision"]
    Review --> Publish["Publish versioned contract"]
    Publish --> Deploy["Deploy with rollout policy"]
    Deploy --> Observe["Observe errors and consumer behavior"]
~~~

### 16.2. Recommended CI Gates

| Gate | When Run | Condition |
|---|---|---|
| Schema lint | Every pull request | Valid schema, naming/conventions |
| OpenAPI diff | When API contract changes | No unapproved breaking changes |
| Consumer contract | When provider changes or on schedule | Consumer expectations satisfied |
| Provider verification | Provider PR/build | Implementation meets active contracts |
| Schema compatibility | Schema/event changes | Reader/writer compatibility per policy |
| Migration tests | Database changes | Old/new app and schema rollout compatible |
| Validation tests | Business rule changes | Positive, negative, boundary cases |
| Security contract | Auth/policy changes | Principal matrix passes |
| Runtime smoke/conformance | After deploy | Runtime responses/events match contract |
| Deprecation check | Before removing field/endpoint | No active consumers or migration window elapsed |

### 16.3. Branch Protection and Exceptions

A breaking change may be approved if there is justification and a migration plan; consumer owners have confirmed; a versioning/endpoint/event strategy exists; a compatibility window and rollback plan are in place; test evidence and release sequencing are prepared; and any temporary exception has an approver and expiration.

Never leave an `allow-breaking=true` flag enabled indefinitely in CI. Every exception needs an owner, scope, and deadline.

### 16.4. Deployment Ordering

For independently deployed services:
1. Expand the provider to accept both old and new forms.
2. Deploy the compatible provider version.
3. Migrate consumers in waves.
4. Observe usage/error telemetry.
5. Deprecate the old form.
6. Remove it after the notice period and verification.

For event-driven systems, consumers typically need to be tolerant before producers emit new payloads. Account for replay and retention since old messages still exist.

## 17. Contract Registry and Version Management

A contract registry can be a schema registry, artifact repository, policy-enforced Git repository, or platform catalog. Regardless of the tool, manage the contract identifier/version, format/specification version, provider/service owner, consumer references, compatibility mode, schema fingerprint/hash, approval/changelog, deprecation/sunset dates, test verification status, and immutable artifact revisions.

### 17.1. Versioning Strategy

Options include:
- API major version in path or header for breaking behavioral changes.
- Minor/additive changes per compatibility policy.
- Separate schema revisions for event payloads.
- SemVer for client SDKs/libraries where appropriate.
- Immutable contract artifacts for each release.

Do not bump a major version for a description typo fix; equally, do not keep the same version when semantics change in ways that break consumers.

### 17.2. Deprecation

When retiring an endpoint/field:
1. Notify consumer owners.
2. Provide a replacement and migration guide.
3. Add deprecation metadata/headers where appropriate.
4. Monitor runtime usage.
5. Set a sunset date and assist with migration.
6. Confirm no valid consumers remain.
7. Remove and retain changelog/audit records.

Runtime telemetry may miss offline consumers or scheduled batch jobs. Combine inventory, owner confirmation, and logs before removal.

## 18. Contract Tests for IDP Self-Service APIs

A self-service API typically covers creating workspaces/services/databases/namespaces; checking operation status; provisioning or revoking resource bindings; resizing or suspending/resuming; deleting resources; and retrieving catalog/template metadata.

### 18.1. Asynchronous Operation Contracts

A create request returns an operation ID. The operation may transition through `ACCEPTED`, `VALIDATING`, `PROVISIONING`, `READY`, `FAILED`, and `CANCELLED`.

The contract must specify:
- Poll interval/rate limit.
- Terminal states.
- Error object when `FAILED`.
- Retry/cancel semantics.
- Idempotency scope and retention.
- Operation expiry.
- Authorization to read the operation.
- Event notifications if any.

### 18.2. Idempotency Tests

1. Send request with key `K` and payload `P`.
2. Retry `K`/`P` due to client timeout.
3. Confirm the same operation/resource is returned.
4. Send `K` with a different payload `P2`.
5. Confirm conflict per contract.
6. Send a new key `K2`.
7. Confirm a new operation if policy allows.

Idempotency keys need clear scope by principal/endpoint and a retention window. Never assume every POST is automatically idempotent.

### 18.3. Quota and Reservation Tests

Two concurrent requests might both observe remaining quota of 1 and both attempt to provision. Test atomic reservation so only one succeeds while the other receives a quota error or is queued per policy. Verify reservation cleanup/release when provisioning fails.

### 18.4. Delete and Eventual Consistency Tests

Deletion can be asynchronous. The contract should distinguish delete accepted; resource no longer available to user; provider cleanup completed; retained data remaining; and final state confirmed.

Do not return `DELETED` before the contract's cleanup conditions are satisfied. If the provider is eventually consistent, document the pending state and retry/polling behavior.

## 19. Test Data Governance and Privacy

Contract tests often use representative payloads; avoid putting sensitive production data into fixtures.

- Use synthetic data and deterministic IDs.
- Never commit access tokens, secrets, or connection strings.
- Redact PII in snapshots, logs, and failure outputs.
- Do not copy raw production responses verbatim into test fixtures.
- Fixture data needs an owner, classification, and retention policy.
- Contract examples should use fake emails/domains following internal conventions.
- Authorization tests use synthetic principals with defined scopes.
- Verify validators do not echo raw sensitive inputs in errors.

A good fixture covers edge cases while remaining safe to share in the repository without data leakage risks.

## 20. Observability: Detecting Contract Drift in Runtime

CI cannot cover every consumer, every version, and every production configuration. Runtime observability should add:
- Selective request/response schema validation at boundaries.
- Error rates by API version, operation, and error code.
- Unknown enum/field observations where appropriate.
- Consumer version/user-agent/service identity.
- Event deserialization failures and dead-letter counts.
- Provider verification status and deployed contract revision.
- Deprecated field/endpoint usage.
- Correlation IDs linking requests, operations, and events.

Do not log full payloads by default; they may contain PII, secrets, or business data. Telemetry should capture needed field/rule/error metadata with redaction and access controls.

### 20.1. Meaningful Alerts

Alert when contract validation failures spike after a deploy; consumers receive unknown enums/states; dead-letter queues grow due to schema mismatches; deprecated API versions still receive traffic; a provider's deployed revision differs from the approved contract revision; validation rejections jump after a rule change; or consumer contract verification fails on a release candidate.

Alerts need an owner and a runbook; do not alert on every ordinary invalid request if that represents normal user error.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Only linting OpenAPI | Pretty schema that runtime does not follow | Provider verification and runtime conformance |
| Only testing provider unit logic | Unaware of which fields consumers depend on | Consumer-driven contracts |
| Assuming adding fields is always safe | Strict clients/schemas can fail | Compatibility tests and tolerant-reader policy |
| Validating only in the frontend | Other clients bypass | Server/domain/database validation |
| Relying only on DB constraints | Cryptic errors, late feedback | API validation + DB invariants |
| Changing enum values arbitrarily | Consumer exhaustive switches fail | Unknown-value strategy/versioning |
| Removing fields without tracking usage | Old consumers break | Deprecation and inventory |
| Using production payloads as fixtures | Data leakage | Synthetic data |
| Testing only the happy path | Misses quota, auth, conflicts, invalid states | Negative/boundary matrix |
| Not testing concurrent requests | Duplicate resources/quota oversubscription | Race/transaction tests |
| Unowned contract registry | Schema drift and stale versions | Ownership/governance |
| Ignoring event replay | New consumers fail to read old messages | Compatibility/replay tests |

## 22. KPIs for Evaluating Contract Quality

| KPI | Suggested Definition | Meaning |
|---|---|---|
| **Contract verification pass rate** | Provider builds passing active consumer contracts / total checked provider builds | Does provider keep its promises? |
| **Breaking change escape rate** | Breaking changes found post-deploy / total breaking changes | Do gates catch breaks early? |
| **Consumer breakage incidents** | Incidents caused by API/schema incompatibility per period | Real-world impact |
| **Schema validation failure rate** | Payloads failing schema / total validated payloads | Drift or producer bug |
| **Business validation rejection rate** | Requests rejected by domain rules / structurally valid requests | Are rules clear and appropriate? |
| **Unknown enum/field rate** | Values consumer does not recognize / total corresponding values | Evolvability |
| **Deprecated API usage** | Requests to endpoints/fields slated for sunset | Remaining migration work |
| **Contract coverage** | Consumer/provider integrations with contract tests / total in-scope integrations | Testing gaps |
| **Mean time to compatibility fix** | Time from detection to compatible provider/consumer | Responsiveness |
| **Validation defect leakage** | Rule/data defects escaping to staging/production | Validation effectiveness |
| **Consumer onboarding time** | Time from contract access to first successful integration | DX |
| **Contract feedback latency** | Time from PR to compatibility result | Developer speed |

### 22.1. Example Breaking Change Escape Rate

In one quarter, a team detects 12 breaking changes:
- 10 are blocked in PR/CI.
- 2 are discovered only after deployment.

~~~
Breaking change escape rate = 2 / 12 × 100% = 16.7%
Pre-deploy detection rate = 10 / 12 × 100% = 83.3%
~~~

These are hypothetical numbers. Agree on how breaking changes are classified and avoid double-counting a single incident. A low rate does not guarantee safety if contract coverage is low.

### 22.2. Contract Coverage Is Not Schema File Count

An API with an OpenAPI document but no consumer verification or provider conformance may still be inadequately tested. Measure by **integration boundaries** and critical consumer flows, not by counting YAML/JSON files.

## 23. Implementation Roadmap for Platform Teams

1. **Inventory:** list self-service APIs, events, consumers, schemas, data stores, and owners.
2. **Pick a critical path:** start with workspace create/status/delete or the service provisioning API.
3. **Write the contract:** OpenAPI/AsyncAPI/schema covering request, response, errors, states, auth, and idempotency.
4. **Define validation:** structural, semantic, domain, authorization, and persistence invariants.
5. **Add consumer tests:** record real expectations of the portal/CLI/automation.
6. **Add provider verification:** run contract artifacts against the provider implementation.
7. **Schema compatibility:** test old/new readers/writers and database migration windows.
8. **CI gates:** lint, diff, breaking-change checks, negative tests, migration tests.
9. **Registry/ownership:** version, owner, consumers, deprecation, changelog.
10. **Runtime observation:** error taxonomy, schema failures, unknown enums, and deprecated usage.
11. **Expand:** apply to catalog metadata, templates, resource bindings, CI events, and service APIs.

### 23.1. A Useful MVP

An MVP can start with one self-service REST API with OpenAPI; one primary consumer such as the portal or CLI; one provider verification suite; a clear error schema and idempotency behavior; schema validation plus a few business invariants; compatibility diffing in CI; a contract owner and version; and a basic contract/validation error dashboard.

You do not need a full contract registry across the entire system from day one. Prove one critical boundary has a clear contract, tests, owner, and change process, then expand.

## 24. Case Study: Changing the Workspace API Without Breaking Portal and CLI

**Context:** The IDP has a Workspace API used by the Developer Portal, CLI, and an automation service. API V1 returns:

~~~json
{
  "workspaceId": "ws-123",
  "state": "READY",
  "owner": "team:commerce",
  "expiresAt": "2026-12-15T10:00:00Z"
}
~~~

The provider team wants to release V2:
- `owner` changes to an object containing `teamId` and `displayName`.
- `state` adds the value `WAITING_FOR_CAPACITY`.
- `expiresAt` can be `null` for workspaces without an expiration.
- `POST` create changes from a synchronous `201` response to an asynchronous `202`.
- The API adds quota validation and an idempotency key.
- A database migration alters the `owner` column and splits out an `operation` table.
- A `WorkspaceReady` event is emitted after provisioning finishes.

Current state:
- The Portal treats `owner` as a string and uses an exhaustive switch for `state`.
- The CLI parses responses using a strict schema.
- Automation retries `POST` on timeouts without an idempotency key.
- The worker consumes events assuming events always arrive exactly once.
- Some integration tests use a shared database and reset data via script.

### Practical Requirements

1. **Consumer inventory:** identify which fields/behaviors each consumer depends on.
2. **Breaking change analysis:** classify each change and explain the risk.
3. **Migration plan:** propose an expand-and-contract approach to support V1/V2 during rolling deployment.
4. **OpenAPI:** write request/response/error schemas for `POST` `202` and operation status.
5. **Consumer contract:** describe the Portal and CLI expectations.
6. **Provider verification:** select positive/negative cases.
7. **Schema evolution:** test old readers with new events and new readers with old events.
8. **Idempotency:** design tests for retry with the same key, different payload, and concurrency.
9. **Data rules:** define what nullable `expiresAt` means, quota reservation, and owner validation.
10. **Database migration:** design a migration compatible with old and new app versions coexisting.
11. **Event semantics:** handle duplicates, out-of-order delivery, and replay.
12. **Security:** verify `owner`/team cannot be spoofed via request body.
13. **CI gates:** define required checks before merge and deploy.
14. **Observability:** select metrics/alerts to detect contract drift post-deploy.
15. **Developer experience:** design error messages and a migration guide for consumer owners.

### Solution Guidance

Do not change `owner` and `state` directly in place if Portal/CLI have not yet migrated. You can add an owner object or new field alongside the old field during a compatibility window. When adding `WAITING_FOR_CAPACITY`, consumers must handle unknown states per policy instead of assuming a closed enum. For nullable `expiresAt`, the contract must explicitly state whether `null` means no expiry, unknown, or not applicable; do not overload one `null` for three meanings.

`POST` `202` requires an operation endpoint and idempotency semantics. The provider must atomically reserve quota and return the same operation on retries with the same key/payload. Database migrations use expand-and-contract so old and new apps operate together. Event consumers need an idempotency store keyed by `eventId` and must verify state transitions before side effects. Contract CI requires consumer verification, provider verification, schema compatibility, migration tests, authorization matrix checks, and negative tests.

### Evaluation Criteria

| Criterion | Passing Standard |
|---|---|
| **Consumer inventory** | Identifies who uses the contract and which fields/behaviors |
| **Compatibility** | Classifies breaking/additive changes and provides a migration plan |
| **API semantics** | `202`, operation status, errors, and idempotency are clear |
| **Schema evolution** | Old/new readers and writers are tested |
| **Data correctness** | Cross-field, quota, owner, and state invariants are protected |
| **Persistence** | Migration supports rolling deployment |
| **Event reliability** | Duplicate/replay/out-of-order cases are handled |
| **Security** | Authorization relies on trusted principals, not request body |
| **Operations** | Metrics, alerts, owners, and rollback/remediation are clear |
| **Developer Experience** | Consumers receive clear guidance and understandable feedback |

## 25. Self-Check Questions

1. How does an API contract differ from a schema?
2. Does a valid schema prove business behavior is correct?
3. How do a consumer contract and a provider contract differ?
4. What are the benefits and risks of contract-first?
5. Why is OpenAPI linting insufficient to verify runtime behavior?
6. How does HTTP `202` differ from `201` in asynchronous APIs?
7. What scope and retention should an idempotency key have?
8. Why are stable error codes more important than clients parsing error messages?
9. How do absent, `null`, and default differ?
10. Does JSON Schema automatically enforce all business rules?
11. How must reader/writer directions be specified for backward and forward compatibility?
12. Under what circumstances can adding an optional field break a consumer?
13. Why can a new enum value break a generated client?
14. How does expand-and-contract help rolling deployments?
15. What does consumer-driven contract testing detect, and what does it not prove?
16. How should provider verification test requests, responses, and auth?
17. Why is a DB unique constraint still needed even when the API already validates?
18. How do you protect quota when two concurrent requests both see remaining quota?
19. How should an event consumer handle duplicates and out-of-order events?
20. When should you use JSON Schema, AsyncAPI, Avro, or Protobuf?
21. Can UI validation replace server-side validation?
22. How do you prevent error responses from leaking another tenant's resources or data?
23. Why do migration tests need both old and new apps within the same compatibility window?
24. Should contract coverage be measured by schema file count or integration boundaries?
25. Does passing a schema compatibility check prove every business flow is safe?

## Reference Glossary

| Term | Meaning |
|---|---|
| **API contract** | Commitment covering requests, responses, behavior, errors, and semantics |
| **Schema** | Structure, types, and constraints of data |
| **Validation rule** | Condition determining whether data is valid in context |
| **Consumer** | Component using an API, event, or data |
| **Provider** | Component supplying an API, event, or data |
| **Consumer-driven contract testing** | Testing a provider against actual consumer expectations |
| **Provider verification** | Verifying that an implementation satisfies its contract |
| **Schema conformance** | Checking that runtime payloads conform to the schema |
| **Backward compatibility** | Old readers can process data from new writers per policy |
| **Forward compatibility** | New readers can process data from old writers per policy |
| **Contract drift** | Documentation, generated clients, and runtime behavior fall out of sync |
| **Expand-and-contract** | Expanding compatibility, migrating consumers, then removing old parts |
| **Idempotency** | Repeating a request per contract does not create duplicate side effects |
| **Data invariant** | Condition that must always remain true in data/systems |
| **Contract registry** | Place managing contract/schema versions, owners, and compatibility |
| **Deprecation** | Notice and roadmap for retiring an old API, field, or schema |

## Conclusion

**Testing API contracts, schemas, and data validation rules** enables components to evolve independently while still communicating accurately. API contracts must describe requests, responses, errors, authentication, authorization, states, and retry semantics; schemas define data structure; validation rules protect semantics and invariants across domain and database layers. Consumer-driven tests, provider verification, schema conformance, compatibility tests, negative/boundary tests, and migration tests reinforce one another.

In an **Internal Developer Platform**, critical contracts sit across the service catalog, template metadata, self-service APIs, workspace/resource lifecycles, CI events, and provider integrations. Putting contracts under version control, assigning owners, checking compatibility in CI, and monitoring drift after deployment lets platform teams evolve safely. Developers get APIs with predictable behavior, structured errors, and clear remediation; the platform retains its ability to evolve without breaking consumer workflows.
