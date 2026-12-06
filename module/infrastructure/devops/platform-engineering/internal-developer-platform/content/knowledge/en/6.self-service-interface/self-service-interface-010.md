# Providing Stable APIs for Automation Without UI Dependencies

## 1. From "Clicking a Portal Button" to an Automatable Contract

A developer opens an **Internal Developer Platform (IDP)**, chooses "Create database" in the portal, fills a few fields, and clicks Submit. The experience feels self-service. Yet when the team tries to spin up 20 test environments from CI, they discover the action works only inside a browser session: there is no published endpoint, payloads depend on UI state, and automation would have to simulate clicks or call unsupported internal APIs.

That is an **architectural limitation**, not merely a missing CLI. A feature that works reliably only through a UI cannot serve pipelines, templates, GitOps, or cross-team integrations.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP is built as an **internal product** helping developers scaffold services, provision resources, and deploy along *golden paths*—uniting a service catalog, templates, self-service APIs, guardrails, platform operations, and DX metrics. Consequently, the API must be a **contracted product interface**, not private endpoints hidden behind a button.

**Goal:** the exact same intent—such as "provision a relational database for `orders-api` in staging"—can be sent from the portal, CLI, CI pipelines, Git reconcilers, or internal integrations **without changing semantics, bypassing guardrails, or relying on browser sessions**.

A reliable API must answer:

1. **Which capabilities can I request?** Discoverable schemas, versions, permissions, and limits.
2. **How do I submit requests?** Documented, stable requests, responses, and errors.
3. **What happens for long-running work?** Operation IDs, statuses, outputs, and recovery paths.
4. **Is retrying safe?** Idempotency and conflict handling.
5. **When might changes break automation?** Versioning, compatibility policies, and deprecation schedules.
6. **Can I operate, observe, and support integrations?** Audits, correlation IDs, SLOs, and remediation paths.

### Learning Objectives

After this lesson, you will be able to design **capability-oriented APIs**, decouple control-plane APIs from portals, use schemas and OpenAPI for integrations, handle asynchronous operations, enforce auth/policy/idempotency/concurrency, preserve cross-version compatibility, run contract tests, and measure API reliability as a product.

## 2. "API-First" Is a Contract Mindset, Not Adding Endpoints Late

**API-first** in an IDP does not mean every interaction must be REST. It means core actions are modeled as **UI-independent domain contracts** with testable identifiers, statuses, policies, and semantics.

### Three Common Approaches

| Approach | Consequence for Automation |
| --- | --- |
| **UI-first without a contract:** frontend calls screen-specific ad-hoc endpoints | CLI has to mimic browser requests; UI refactors break pipelines |
| **API wrapper around scripts:** each endpoint runs an infrastructure script | Hard to standardize, inconsistent errors, weak retry/partial-failure handling |
| **Capability contract + control plane:** portal/CLI/API/Git send uniform intent to a domain layer | Keeps schemas, policies, statuses, and versions stable across channels |

**UI independence** does not mean everyone must use the API directly. The portal remains essential for discovery, guided forms, and previews. Yet **business logic, permissions, and operation tracking must never live solely in the frontend**.

### Architecture Diagram

~~~mermaid
flowchart TD
    Portal["Developer Portal"] --> API["Public Internal Platform API"]
    CLI["CLI / SDK"] --> API
    CI["CI / Automation"] --> API
    Git["GitOps Adapter / PR workflow"] --> API
    API --> Auth["Authentication + Authorization"]
    Auth --> Domain["Capability contract / validation"]
    Domain --> Policy["Policy + quota + approval"]
    Policy --> Plan["Plan / diff / cost"]
    Plan --> Workflow["Durable workflow orchestrator"]
    Workflow --> Adapters["Resource adapters / deployment controllers"]
    Adapters --> Infra["Cloud / Kubernetes / services"]
    Workflow --> Store["Operation / resource status"]
    API --> Store
    Store --> Portal
    Store --> CLI
    Store --> CI
~~~

This is a **logical reference architecture**. Components can deploy together in one service or separately by scale. What is mandatory is **clear contracts and responsibilities**, not microservice count.

## 3. Distinguishing Product APIs From Infrastructure Provider APIs

An IDP may use Kubernetes, Terraform, cloud APIs, or SaaS to fulfill capabilities. Never copy those underlying parameters verbatim into the self-service API without strong justification.

| Developer Wants | Capability-Oriented API | Infrastructure-Leaking API |
| --- | --- | --- |
| Database usable by a service | `managed-database` with `serviceRef`, `size`, `dataClass` | `instanceClass`, `subnetGroupId`, `iamRoleArn`... |
| Preview environment for a PR | `preview-environment`, `sourceRef`, `ttlHours` | Namespace YAML, ingress controller, Helm release |
| Deploy an application version | `deployment`, `artifact`, `environment`, `strategy` | Driving disconnected controller APIs manually |
| Let app publish events | `event-publisher-binding` with principal and topic | Arbitrary broad JSON IAM policy |

The **Capability API** accepts developer-meaningful intent and constraints; **adapters** resolve implementation details aligned with golden paths and policies.

Still, do not pretend infrastructure differences vanish entirely. Capabilities may offer governed extensions, environment profiles, or reviewed exceptions. Good abstractions **hide needless complexity without hiding important limits and consequences**.

## 4. Defining the Domain Contract for a Request

A request contract should include:

- **Capability ID and version:** specifies which capability and semantics are requested.
- **Target and owner:** service, team, environment, or resource being altered.
- **Intent:** desired outcome and business parameters.
- **Constraints:** data classification, availability tier, TTL, policy tier.
- **Source reference:** commit/PR/artifact for deployments.
- **Lifecycle:** persistent vs. temporary, expiration, management mode.
- **Controlled metadata:** labels/annotations within permitted bounds.
- **Request identity:** idempotency key, actor from auth context, correlation ID.
- **Output contract:** operation/status/resource references upon acceptance.

**Illustrative** database manifest example:

~~~yaml
apiVersion: idp.example.internal/v1
kind: CapabilityRequest
metadata:
  name: orders-db
spec:
  capability: managed-relational-database
  capabilityVersion: v1
  serviceRef: team-commerce/orders-api
  environment: staging
  intent:
    workload: transactional
    size: standard
    storageGiB: 20
    dataClass: internal
  lifecycle:
    mode: persistent
~~~

The YAML above is not a specific product's API. It shows how developers specify **the database they need** instead of VPC layouts or Terraform modules.

### Never Trust Actor Identity From the Request Body

Actor identity must derive from trusted authentication (tokens, workload identity, mTLS, or organization-approved auth). Even if a payload includes `requestedBy` for convenience display, **never substitute it for authenticated identity** in authorization decisions.

## 5. Building a Machine-Discoverable Capability Catalog

Automation needs to discover which capabilities exist and which schemas are valid. If users must read a wiki or scrape HTML to find profiles, the API is not self-service enough.

A discovery layer can publish:

| Capability | Example API | Meaning |
| --- | --- | --- |
| List capabilities | `GET /v1/capabilities` | Capabilities visible to the caller |
| Capability detail | `GET /v1/capabilities/{id}` | Description, versions, ownership, outputs |
| Request schema | `GET /v1/capabilities/{id}/schemas/{version}` | Fields, enums, constraints |
| Supported profiles | Via detail/schema or dedicated endpoint | Size, region, backup tier, TTL |
| Policy/eligibility summary | Check endpoint by actor/target | Published permissions and limits |
| Examples/docs | Versioned links | Sample requests for CLI/CI/Git |

### Illustrative Capability Metadata

~~~json
{
  "id": "managed-relational-database",
  "version": "v1",
  "displayName": "Managed Relational Database",
  "lifecycle": "supported",
  "profiles": ["small", "standard", "high-availability"],
  "environments": ["dev", "staging", "production"],
  "requestSchemaRef": "/v1/capabilities/managed-relational-database/schemas/v1",
  "documentation": "/docs/capabilities/managed-database/v1",
  "owner": "platform-data",
  "supports": ["plan", "provision", "update", "decommission"]
}
~~~

Values are examples; profiles, owners, and environments must come from the live catalog. Discovery can **filter or redact attributes** by permission, while the backend still enforces final authorization on incoming requests.

## 6. Clear Schemas So Humans and Tools Share One Understanding

Publish standardized request/response schemas: JSON Schema, OpenAPI, or equivalent in your ecosystem. Useful schemas specify:

- Data types, required fields, nullable/optional flags, enums, and value bounds.
- Units: GiB vs. GB, seconds vs. hours, currency and billing period.
- Server-applied defaults and how normalized values are returned.
- Cross-field constraints; enforce domain validation separately where schemas fall short.
- Extensibility and unknown-field rules.
- Read-only, server-generated, and user-writable fields.
- Versions and compatibility policies.
- Valid and invalid examples.

Hypothetical JSON Schema excerpt:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DatabaseIntent",
  "type": "object",
  "additionalProperties": false,
  "required": ["size", "storageGiB", "dataClass"],
  "properties": {
    "size": {
      "type": "string",
      "enum": ["small", "standard", "high-availability"]
    },
    "storageGiB": {
      "type": "integer",
      "minimum": 1
    },
    "dataClass": {
      "type": "string",
      "enum": ["public", "internal", "confidential"]
    }
  }
}
~~~

Schemas validate shape and basic invariants only. **Permissions, quotas, feasibility, and dynamic policies** must be verified contextually by the backend—never rely on schema validation as a security boundary.

### Never Silently Ignore Misspelled Fields

If a client sends `storagGiB` instead of `storageGiB`, quietly falling back to defaults can provision the wrong capacity and cost. On input contracts, reject unknown fields on sensitive payloads (or enforce equivalent strictness) with field path and fix guidance. On responses, clients should generally tolerate new additive fields per compatibility policy.

## 7. OpenAPI as a Testable Contract

OpenAPI cleanly describes paths, operations, parameters, schemas, responses, security schemes, and error shapes—powering docs, SDKs, and contract verification tests.

Minimal **illustrative** OpenAPI snippet:

~~~yaml
openapi: 3.1.0
info:
  title: Internal Developer Platform API
  version: 1.0.0
paths:
  /v1/capability-requests:
    post:
      operationId: createCapabilityRequest
      summary: Submit a capability request
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CapabilityRequest"
      responses:
        "202":
          description: Request accepted for asynchronous processing
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/AcceptedOperation"
        "422":
          description: Domain validation failed
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CapabilityRequest:
      type: object
      required: [capability, serviceRef, environment, intent]
      properties:
        capability: {type: string}
        serviceRef: {type: string}
        environment: {type: string}
        intent: {type: object}
    AcceptedOperation:
      type: object
      required: [requestId, operationId, state]
      properties:
        requestId: {type: string}
        operationId: {type: string}
        state: {type: string}
~~~

This snippet omits full policy, status, and error schemas. Production specs must define those and test spec accuracy continuously. **Having an OpenAPI file does not mean the API obeys it** unless backend, gateway, and SDKs run contract compatibility checks.

## 8. Core Operations: Discovery, Plan, Request, Status, Lifecycle

Never force automation through artificial UI steps. Model complete journeys as crisp API operations.

| Group | Operations | Commitments Needed |
| --- | --- | --- |
| **Discover** | List/detail capabilities, profiles, templates | Versioned metadata and clear access scoping |
| **Validate/Plan** | Check request, compute expected impact | Zero side effects beyond explicitly documented ones |
| **Submit** | Create request/change operation | Idempotency, returns operation ID |
| **Status** | Read state, steps, errors, and links | Durable state, timestamps |
| **Events** | Query history or subscribe | Ordering/dedup/replay semantics where applicable |
| **Inspect resource** | Read spec and observed readiness | Separates desired vs. actual |
| **Update** | Request config change | Concurrency control, preview, versioning |
| **Decommission** | Request teardown | Policy, retention, approval, cleanup outcome |

APIs need not cram every capability into one giant endpoint. You can offer resource-specific endpoints or a capability-request API, provided each defines **explicit ownership, schemas, and lifecycles**. Generic contracts accepting arbitrary untyped JSON sacrifice validation and versioning.

## 9. Complete Automation Journey: Provisioning a Database From CI

Consider a CI pipeline needing a test database for `orders-api` in staging. Recommended flow:

1. CI acquires a **workload identity** scoped to that service/environment.
2. Looks up discovery/schema or pins to a known contract version.
3. Builds intent from reviewed configuration; never pulls secrets from repo files.
4. Calls **plan** if needed to inspect validation, quota, policy, cost, and diffs.
5. Submits request with an **intent-stable idempotency key**.
6. Receives `requestId` and `operationId`; never treats HTTP `202` as database `READY`.
7. Tracks operation with timeout/backoff; records pending state if approval is triggered.
8. Runs migrations/tests only after **completion contract** and resource readiness pass.
9. Tears down test resources per lifecycle/TTL/policy.
10. Records operation ID, resource ID, and results in access-controlled CI logs.

~~~mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant API as IDP API
    participant Policy as Policy / Quota
    participant WF as Workflow
    participant DB as Resource Provider
    CI->>API: POST plan (intent)
    API->>Policy: Validate request and permissions
    Policy-->>API: Decision + constraints
    API-->>CI: Plan + assumptions
    CI->>API: POST request + idempotency key
    API-->>CI: 202 + operationId
    CI->>API: GET operation status
    API-->>CI: RUNNING / NOT_READY
    WF->>DB: Provision + bind + verify
    DB-->>WF: Observed results
    CI->>API: GET operation status
    API-->>CI: SUCCEEDED + resource READY
    CI->>DB: Run migration / integration test
~~~

This is an **illustrative** journey. Real CI scripts must also handle `REJECTED`, `WAITING_APPROVAL`, `FAILED`, timeouts, shifting quotas, and network errors—never assume every operation succeeds.

## 10. HTTP Semantics: Accepting a Request Differs From Completing Work

For async tasks, a clean pattern uses `POST` returning `202 Accepted` with a tracking URL.

~~~http
POST /v1/capability-requests
Authorization: Bearer <workload-token>
Idempotency-Key: build-184-orders-db-staging
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "capabilityVersion": "v1",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "name": "orders-db-pr-184",
  "intent": {
    "size": "small",
    "storageGiB": 10,
    "dataClass": "internal"
  }
}
~~~

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-2042
Retry-After: 3
Content-Type: application/json

{
  "requestId": "req-2042",
  "operationId": "op-2042",
  "state": "RECEIVED",
  "resourceReady": false,
  "links": {
    "status": "/v1/operations/op-2042",
    "service": "/v1/services/team-commerce/orders-api"
  }
}
~~~

`202` reflects **accepted for processing**, with zero guarantee of success. `Retry-After: 3` hints at polling cadence—it **never** guarantees readiness after three seconds.

### When to Use 200 / 201 / 202

| Response | Typical Usage | What to Avoid |
| --- | --- | --- |
| `200 OK` | Reads or synchronous operations returning complete results | Mistaking HTTP success for resource health |
| `201 Created` | Resource created under a synchronous create contract, with resource URL | Returning `201` when only enqueuing a job without stating the created object is an operation |
| `202 Accepted` | Request will execute asynchronously | Calling it provisioning completed |
| Structured `4xx` | Input, auth, conflict, policy, quota, or client preconditions | Returning a generic "Bad request" for everything |
| `5xx` | Server/dependency failures | Advising blind retries when requests carry side effects |

APIs need not use every code; **consistent semantics and complete documentation** matter most.

## 11. Operation Contract for Long-Running Tasks

An API is truly reliable for automation only when callers can **observe and recover** post-submit. Operation payloads should expose:

- `operationId`, `requestId`, `type`, and target.
- `state` using published status enums.
- `currentStep`, attempt history, meaningful progress.
- `resourceRefs` and `result` when available.
- `error.code`, failed step, and remediation on failure.
- `createdAt`, `updatedAt`, `completedAt`, and source freshness.
- `nextActions` matching current state and caller permissions.
- `links` to resource, docs, logs, support/PR.
- Version/schema and correlation IDs for integration.

Query example:

~~~http
GET /v1/operations/op-2042
Authorization: Bearer <workload-token>
Accept: application/json
~~~

In-progress payload:

~~~json
{
  "operationId": "op-2042",
  "requestId": "req-2042",
  "type": "managed-database.provision",
  "state": "RUNNING",
  "stateVersion": 12,
  "currentStep": {
    "id": "configure-service-binding",
    "state": "RUNNING",
    "attempt": 1
  },
  "resource": {
    "id": "team-commerce/staging/orders-db-pr-184",
    "readinessState": "NOT_READY"
  },
  "updatedAt": "2026-12-01T08:05:00Z",
  "links": {
    "self": "/v1/operations/op-2042",
    "history": "/v1/operations/op-2042/events"
  }
}
~~~

### Operation Status Is Not Resource Status

| Operation | Resource | Meaning |
| --- | --- | --- |
| `RECEIVED` | Does not exist | Request recorded; no resource yet |
| `WAITING_APPROVAL` | Unchanged | Needs review prior to execution |
| `RUNNING` | `PROVISIONING` | Workflow creating/configuring |
| `VERIFYING` | `NOT_READY` | Usability criteria not yet satisfied |
| `SUCCEEDED` | `READY` | For provisioning ops, criteria passed |
| `FAILED` | `PARTIAL` | Partial resources exist, capability unusable |
| `SUCCEEDED` | Later `DEGRADED` | Historical op finished; live health degraded |

**Key condition:** what `SUCCEEDED` guarantees depends on **operation type**. A `SUCCEEDED` PR-creation operation proves only that the PR exists; deployment/runtime follow separate lifecycles.

## 12. Idempotency: Retries Must Never Duplicate Resources

CI runners restart, networks drop after backend intake, and SDKs auto-retry. If every `POST` creates another database, the API is unsafe for automation.

### Idempotency Contract Rules

1. Clients pass an `Idempotency-Key` representing a **specific intent**.
2. Backend stores key scoped to actor/tenant/action alongside payload fingerprint and outcome.
3. Retrying with **same key and same payload** within retention returns the existing request/operation.
4. **Same key with different payload** fails per contract; never silently alter the original request.
5. Guard **concurrent identical requests** via atomic locks/uniqueness constraints rather than check-then-insert.
6. Publish **key retention TTL**; past expiry, clients must not assume deduplication holds.
7. On provider timeouts, workflows must reconcile real resources before retrying side-effecting steps.
8. Audit and correlate all replays/retries without turning retries into duplicate resources.

### Timeout Retry Illustration

~~~text
CI sends POST (key=build-184-orders-db-staging)
        |
        +-- Backend stores req-2042 / op-2042
        |
        +-- Response lost on network
        |
CI retries POST with same key and payload
        |
        +-- Backend returns existing op-2042
        |
        +-- No second database created
~~~

**Disabling a Submit button in the portal does not replace backend idempotency.** CI has no button; two runners can fire simultaneously, and lost responses cause retries from other clients.

### Key by Intent or by Build Run?

If CI reruns are meant to ensure **the same target resource**, keys must reflect that resource's deduplication boundary. If each build expects an **isolated** environment, choose distinct resource IDs and keys intentionally. Never slap a random timestamp on every retry while expecting backend deduplication.

## 13. Retries, Timeouts, Rate Limits, and Backoff

Not all failures are retryable. Separate **transport**, **request**, **operation**, and **provider step** failures.

| Situation | Interpretation | Appropriate Action |
| --- | --- | --- |
| HTTP connect timeout on submit | Unclear if request reached backend | Query by key/request ID or retry idempotently |
| HTTP `429` | API rate limit hit | Respect `Retry-After` if present; apply backoff |
| HTTP `503` | Transient server/dependency outage | Retry per contract; keep same idempotency key for same intent |
| HTTP `422` | Input/domain validation error | Fix payload; do not retry unchanged |
| `WAITING_APPROVAL` | Awaiting human review | Monitor/add context; do not spam `POST` |
| `RUNNING` | Workflow executing | Poll with limits; do not send new requests |
| `FAILED` retryable step | Workflow error with recovery path | Call authorized, idempotent action; do not create anew |
| Client `wait` timeout | Tool stopped waiting | Operation may keep running; retain ID |
| Provider timeout | Uncertain if side effect landed | Reconcile resource before retrying |

### Polling Policy

Well-behaved clients:

- Follow API `Retry-After`/polling hints.
- Use bounded exponential backoff with jitter to avoid CI thundering herds.
- Enforce an overall wait deadline rather than polling forever.
- Handle `401`/`403` through auth flows instead of blind retries.
- At deadline, **return the operation ID and last observed status**.
- Stop polling at terminal operation states defined for that operation type.
- Never treat "waited 15 minutes" as workflow failure while the backend runs.
- If status becomes unreachable, report **unable to verify** rather than guessing outcomes.

A CLI/SDK offering `waitUntilReady` must **check the true readiness contract**, not merely HTTP `200` from the status endpoint.

## 14. HTTP Errors and Structured Domain Error Codes

Automation branches on stable error codes, never parsed localized sentences.

Example response when storage exceeds quota:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://idp.example.internal/problems/quota-exceeded",
  "title": "Quota exceeded",
  "status": 422,
  "detail": "Storage request exceeds available team quota.",
  "code": "QUOTA_EXCEEDED",
  "instance": "/v1/requests/req-2042",
  "errors": [
    {
      "path": "intent.storageGiB",
      "requestedGiB": 20,
      "availableGiB": 10
    }
  ],
  "requestId": "req-2042"
}
~~~

This illustrates an **extended Problem Details format**, not a mandatory template. `code`, `errors`, and `requestId` are API extensions; if blocked before persistence, never fabricate a stored request ID. Quota figures may need filtering by viewer permissions.

### Pragmatic Error Table

| Common HTTP Status | Example Domain Code | What the Client Should Do |
| --- | --- | --- |
| `400` | `REQUEST_MALFORMED` | Fix syntax/schema |
| `401` | `AUTHENTICATION_REQUIRED` | Obtain valid token via published auth flow |
| `403` | `PERMISSION_DENIED` | Request access or switch target |
| `404` | `TARGET_NOT_FOUND` | Verify ID/permissions; do not probe other resources |
| `409` | `RESOURCE_CONFLICT` | Read current state, revise intent, or resolve conflict |
| `412` | `PRECONDITION_FAILED` | Refresh version/plan before updating |
| `422` | `QUOTA_EXCEEDED` or `POLICY_VALIDATION_FAILED` | Fix payload or limits |
| `429` | `RATE_LIMITED` | Back off per guidance |
| `500` / `503` | `PLATFORM_DEPENDENCY_UNAVAILABLE` | Check retryability; retain same idempotency key |

Actual status mappings may vary, provided conventions stay **consistent**. Never return `200 OK` with `{"error":"failed"}` as the sole error signal. Never expose stack traces or secrets in error payloads.

## 15. Authentication and Identity Designed for Automation

Portals typically authenticate humans via SSO; headless CI/CD needs **workload identities**. Storing browser cookies or personal user credentials inside pipelines creates severe security and operational risks.

### Authentication Patterns

- **OIDC/OAuth workload identity** integrated with your identity provider, scoped by audience, lifetime, subject, and permissions.
- **Federated identity** between CI and cloud/IDP, eliminating long-lived static secrets.
- **mTLS/service identity** inside infrastructure where appropriate.
- **Short-lived access tokens** with documented issuance/rotation flows.
- **User-delegated auth** for interactive CLIs via approved flows (e.g., browser/device auth).
- **Service accounts** with explicit ownership and auditing rather than shared human accounts.

Specific choices depend on IAM, gateways, and threat models. Never assume a **Bearer token** is secure unless scoping, lifetimes, and storage are designed cleanly.

### Claims and Attributes to Validate

| Attribute | Meaning |
| --- | --- |
| `issuer`, `audience` | Token issued by trusted authority for this API |
| `subject` | Distinct human or workload identity |
| Scope/role | Limits permitted actions |
| Team/service binding | Which resources identity may touch |
| Environment | Strictly separates dev/staging/production |
| Expiry/revocation | Bounded lifetime and revocable access |
| Provenance | Originating pipeline/repo/branch or workload |
| Audit correlation | Links requests to real actor and operation |

**Never trust self-asserted identity headers** like `X-User: admin` unless an upstream gateway cryptographically authenticates and overwrites them. Validate claims and policies against trusted sources on the backend.

## 16. Unified Authorization, Policy, Quota, and Approval Across Channels

Automation must never become a guardrail bypass simply because it skips the portal.

Policy evaluations typically combine:

~~~text
Decision = evaluate(
  authenticatedActor,
  action,
  targetService,
  environment,
  capability,
  dataClassification,
  requestIntent,
  organizationPolicy,
  quotaAndBudgetContext
)
~~~

Examples:

- The `orders-api` pipeline can auto-create TTL-bound preview databases in staging.
- The same pipeline **cannot** auto-create production databases without review.
- Developers can submit change requests without holding direct production apply privileges.
- Every request satisfies encryption, backup, network isolation, and data policies.
- Permission to view an operation does not automatically grant permission to retry or cancel it.

### Possible Policy Decisions

| Decision | Meaning | How Automation Handles It |
| --- | --- | --- |
| `ALLOWED` | Permitted under current conditions | Proceed with plan/submit |
| `DENIED` | Prohibited | Surface structured error and remediation |
| `REQUIRES_APPROVAL` | Request accepted pending reviewer decision | Receive operation/PR awaiting review |
| `BLOCKED_BY_QUOTA` | Exceeds technical limits | Adjust profile/TTL or request quota |
| `UNKNOWN` | Could not verify decision | Never bypass guardrails; return clear status |

The backend must **revalidate** before sensitive apply steps; policies or quotas may change after planning or approval. A valid token signature never grants blanket rights across all services.

## 17. Plans and Dry-Runs Need Real Semantics

A `plan` step lets clients/CI retrieve **validation, policy, quota, cost estimates, and resource impact** before triggering side effects.

~~~http
POST /v1/capability-requests:plan
Authorization: Bearer <workload-token>
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "intent": {
    "size": "small",
    "storageGiB": 10,
    "dataClass": "internal"
  }
}
~~~

Example response:

~~~json
{
  "planId": "plan-2042",
  "status": "READY_TO_SUBMIT",
  "expiresAt": "2026-12-01T09:30:00Z",
  "authorization": {
    "decision": "ALLOWED"
  },
  "policyChecks": [
    {"code": "ENCRYPTION_REQUIRED", "status": "PASS"},
    {"code": "NETWORK_PRIVATE", "status": "PASS"}
  ],
  "cost": {
    "currency": "USD",
    "period": "month",
    "estimateType": "SCENARIO",
    "amount": null,
    "unknowns": ["No current pricing data for this profile"]
  },
  "impact": {
    "creates": ["managed-database", "service-binding"],
    "updates": [],
    "deletes": []
  }
}
~~~

Data above is **illustrative**. `amount: null` shows **pricing unavailable**, never to be mistaken for zero cost.

### Questions Plans Must Answer

- **Are there side effects?** Explicitly disclose any reservations, quota locks, or temporary objects.
- **How long is the plan valid?** Include `expiresAt`, revision/hash if needed.
- **As of when were policies/costs evaluated?** Include timestamps and assumptions.
- **What is certain vs. variable?** Provider capacity and usage charges may vary.
- **When is re-review required?** Whenever payload, policy, desired revision, or impact changes.
- **Does submit accept a `planId`?** Document binding and invalidation rules clearly.

Never treat a passing plan as permanent permission to execute.

## 18. Concurrency Control: Two Clients Editing the Same Resource

Automated workflows can race against portal users or concurrent pipelines. For example, CI scales replicas from 2 to 3 while a developer changes profiles in the portal, both reading the same base version.

### Common Strategies

- **Optimistic concurrency:** resources expose versions/ETags; updates require `If-Match` or `expectedVersion`.
- **Per-resource serialization:** serialize conflicting operations touching the same resource.
- **Conflict-aware merges:** merge only fields with crisp non-overlapping semantics; never blindly merge IAM or storage settings.
- **Leases/locks:** use sparingly with bounded TTLs and crash recovery.
- **Reconciliation:** detect desired/actual drift after failed steps or late callbacks.

Update example:

~~~http
PATCH /v1/resources/team-commerce%2Fstaging%2Forders-db
Authorization: Bearer <workload-token>
If-Match: "resource-version-17"
Content-Type: application/merge-patch+json

{
  "spec": {"size": "standard"}
}
~~~

Path encoding and media types are illustrative; production APIs must adopt unambiguous **resource identifiers and patch semantics**, especially when IDs contain slashes (`/`). If the resource version advanced, return `412 Precondition Failed` so the client re-reads state and creates a fresh plan.

**Never auto-retry a stale `PATCH` as a transient error**: it represents a business conflict needing re-evaluation.

## 19. Pagination, Filtering, Ordering, and Repeatable Listings

Automation frequently enumerates matching services, resources, or operations. Unpaginated or non-deterministically ordered list endpoints cause scripts to skip or double-count items.

### Contract Details to Publish

- Default and maximum page sizes.
- Opaque cursors or page tokens.
- Deterministic sort ordering matching pagination semantics.
- Supported filters (service, environment, status, owner) and exact semantics.
- Field selection rules if offered; omit sensitive metadata.
- Behavior when items mutate mid-pagination.
- Item counts, `nextCursor`, and end-of-list indicators.
- Retention/visibility bounds and caller permissions.

Example:

~~~http
GET /v1/operations?serviceRef=team-commerce%2Forders-api&state=RUNNING&limit=50
Authorization: Bearer <workload-token>
Accept: application/json
~~~

~~~json
{
  "items": [
    {
      "operationId": "op-2042",
      "state": "RUNNING",
      "updatedAt": "2026-12-01T08:05:00Z"
    }
  ],
  "nextCursor": "opaque-cursor-example"
}
~~~

When lists mutate continuously, cursors guarantee only what the **published contract promises**; never imply snapshot consistency unless supported. Audit/reconciliation jobs may need snapshot tokens or watermarks to avoid missing records.

### Never Allow Cross-Scope Enumeration

Pagination and filtering never override authorization. APIs must prevent a client from probing another team's services by tweaking `owner` filters or bumping page size.

## 20. Webhooks and Event Subscriptions for Asynchronous Workflows

Polling is a simple starting point; across many pipelines or long workflows, webhooks/event streams cut polling load and let consumers react promptly.

Illustrative event:

~~~json
{
  "eventId": "evt-2042-ready",
  "eventType": "platform.operation.completed",
  "operationId": "op-2042",
  "operationType": "managed-database.provision",
  "state": "SUCCEEDED",
  "resourceId": "team-commerce/staging/orders-db-pr-184",
  "resourceReadiness": "READY",
  "occurredAt": "2026-12-01T08:08:00Z",
  "version": 1
}
~~~

### Delivery Contract Commitments

1. **At-least-once or best-effort?** Consumers must never assume exactly-once delivery.
2. **Ordering:** per-operation/resource ordering or explicitly unordered.
3. **Event IDs and deduplication:** consumers deduplicate safely.
4. **Replay or cursors:** how offline consumers catch up.
5. **Retry/delivery policy:** handling slow or erroring consumer endpoints.
6. **Security:** HMAC signatures or approved auth, secret rotation, replay checks.
7. **Authorization:** which services/operations a subscription can observe.
8. **Schema versioning:** how consumers handle additive fields and new event types.
9. **Fallback:** status API lookup when events arrive late, go missing, or fail delivery.

An `operation.completed` event could come from a PR-creation operation rather than a `READY` resource. Consumers must inspect **operationType** and **readiness** per contract before running dependent steps.

## 21. API, CLI, and SDK Must Be Interfaces to the Same Product

A great CLI acts as an **official API client**: calling the exact same endpoints, error codes, auth flows, operation states, and schemas—never running side scripts that bypass guardrails.

Example commands (illustrative only):

~~~bash
idp capabilities describe managed-relational-database
idp resources plan --file database-request.yaml --output json
idp resources request --file database-request.yaml --idempotency-key build-184-db
idp operations get op-2042 --output json
idp operations wait op-2042 --until ready --timeout 15m
~~~

CLI requirements:

- Clear `--help` with examples and explicit units.
- Human-readable default output **plus** stable JSON for scripts.
- Documented exit codes; diagnostic logs never corrupt stdout JSON.
- Non-interactive CI mode requiring no browser prompts.
- Separates **submission succeeded** from **operation reached outcome**.
- Supports retrieving operation IDs after timeouts/retries.
- Never prints secrets, tokens, or sensitive config.
- Exposes version, compatibility matrix, and upgrade path.

SDKs for Go, TypeScript, Python, or other languages can generate from OpenAPI, wrapped with helpers for **idempotent submits, pagination, polling, retry-safe errors, and typed operation results**. A buggy timeout wrapper inside an SDK can break automation even when OpenAPI is accurate.

### Coupling CLI Versions With API Compatibility

Avoid forcing a strict 1:1 lockstep between CLI and backend versions. Publish a **compatibility matrix** and test supported client versions against live backends.

## 22. GitOps and APIs Should Never Compete as Dual Control Planes

GitOps stores desired state in Git; APIs accept direct requests. If both mutate the same resource without ownership boundaries, the platform suffers drift and overwrite wars.

### Consistent Integration Patterns

| Pattern | API Role | Git Role |
| --- | --- | --- |
| **API opens PRs** | Validates/plans requests and generates change proposals | Reviewed source applied by reconciler |
| **Git as source of truth** | Discovery, plan, status, PR creation; never directly overwrites Git-managed resources | Desired state governed via commits/reviews |
| **API manages resources directly** | Control plane applies and owns state | Holds app code consuming resources, not desired infra specs |
| **Partitioned ownership** | API owns designated resources/fields; Git owns others per contract | Prevents two writers on identical attributes |

### API-to-Git Change Journey

1. Developer/CI sends intent via API.
2. API validates, runs policy checks, and computes a plan.
3. API returns an operation or change request that opens a PR.
4. PR carries diff, cost/impact, owners, and required checks.
5. Post-approval and merge, the GitOps reconciler applies the desired revision.
6. Runtime health/readiness is observed and linked back to the request/operation.
7. API status distinguishes `PR_CREATED`, `MERGED`, `RECONCILING`, and `READY`.

**Never report deployment succeeded merely on PR merge.** Just like the portal, GitOps requires operation tracking and completion contracts.

## 23. Versioning: Protecting Running Pipelines From Surprise Breakage

Automation differs from portal users: jobs run overnight, pin older clients, and sit in rarely touched repositories. A minor field or enum change can break hundreds of pipelines.

### Types of API Changes

| Change | Risk Level | Handling |
| --- | --- | --- |
| Add optional response field | Low for tolerant clients | Document; verify clients ignore unknown fields |
| Add optional request field | Compatible if defaults/behavior stay identical | Test defaults and validation |
| Change meaning of existing field | **Semantically breaking** | New version or explicit migration |
| Change field type/unit | Breaking | Never silently switch GiB to GB |
| Make previously optional field required | Breaking | Transition via warnings/adapters |
| Remove or rename endpoint/field | Breaking | Deprecation window, dual support/migration |
| Add enum value in response | Potentially breaking for exhaustive switches | Compatibility policy and tests |
| Tighten auth scope/policy | Can break automation despite unchanged schema | Transition period, notices, and review |
| Change error code/HTTP status | Can break retry branches | Keep codes stable or version |
| Change ordering/pagination | Can break reconciliation scripts | Define contract and migration cleanly |
| Add webhook event type | Can affect strict consumers | Version/event subscription filtering |

**Structural compatibility is not enough.** Changing default backup retention from 7 days to 1 day breaks business expectations even with zero schema diff. Evaluate **semantic compatibility** alongside OpenAPI diffs.

### Versioning Strategies

- **Major version in path** like `/v1`, `/v2` for breaking changes.
- **Separate capability versions** when one endpoint manages diverse resource types.
- **Event schema versions** since consumers evolve independently.
- **Template/golden-path versions** keeping provisioning behavior predictable.
- **Media type/header versioning** if justified and well-supported by tooling.

Not every version counter must increment simultaneously. Document clearly **which version governs request semantics, schemas, workflow outputs, and lifecycles**.

## 24. Deprecation and Migration as Product Lifecycle

When retiring an old API, never simply delete the endpoint and wait for support tickets.

### Recommended Process

1. **Publish support policy:** expected lifetimes, what constitutes breaking changes, announcement channels.
2. **Emit warnings:** docs, CLI notices, SDK logs, response metadata/headers.
3. **Provide migration guides:** field mappings, before/after examples, semantic shifts.
4. **Run versions in parallel where feasible:** `v1` and `v2` overlap during migration windows.
5. **Measure version usage:** identify which clients/apps still call legacy contracts within privacy/auth bounds.
6. **Test against real consumers:** canary/contract tests and sandboxes.
7. **Prepare rollout/rollback plans:** in case severe regressions emerge.
8. **Enforce sunset dates per internal agreement:** verify migration rather than guessing.
9. **Preserve historical operation records and links** when resource/operation lifespans outlast an API version.

### Unsafe Change Example

In `v1`, `size: "standard"` maps to a defined resource allocation and cost. For `v2`, you want a larger standard tier. Silently changing the behavior behind `standard` without notifying users causes pipelines to provision unexpectedly costly resources. Version **profile semantics** or publish migrations with impact previews instead of assuming unchanged schemas are safe.

## 25. Contract Tests and Consumer-Driven Tests

An OpenAPI spec plus a handful of unit tests cannot prove an API is automation-safe. Test both **external contracts** and **domain invariants**.

### Testing Layers

| Test Type | Focus |
| --- | --- |
| Schema validation | Requests/responses match format and static bounds |
| API contract tests | Status codes, headers, field types, error structures, links |
| Consumer contract tests | CLI, SDK, CI, GitOps adapters parse responses cleanly |
| Authorization/policy tests | Human/CI actors properly restricted by service/environment |
| Idempotency tests | Repeated key+payload never duplicates, including concurrent races |
| Concurrency tests | ETag/`If-Match`/versioning prevents lost updates |
| Workflow/operation tests | Valid transitions, history, retries, completion criteria |
| Failure injection | Provider timeouts, queue crashes, network drops, partial effects |
| Compatibility diffs | Catch breaking schema/semantic changes pre-release |
| Load/rate-limit tests | Pagination, polling, throughput, `429`/backoff |
| Security tests | IDOR, token scopes, secret leakage, webhook replay, injection |
| Docs/example tests | Published commands and snippets pass against test environments |

### Given–When–Then for Idempotency

**Given** a client submits a database request with key `ci-run-184-db` recorded as `op-2042`, **when** the client resends the exact same payload and key within validity bounds, **then** the API returns the original operation without creating a second resource.

**Given** a key was used with 10 GiB storage, **when** the client reuses that key with 50 GiB storage, **then** the API rejects with a conflict per contract rather than mutating the original request.

### Given–When–Then for Auth and Policy

**Given** a workload identity permitted only to create staging previews, **when** it submits a production request via API, **then** the backend denies or routes to approved review regardless of portal buttons.

### Given–When–Then for Async

**Given** `POST` returns `202`, **when** CI polls `GET /operations/{id}`, **then** it receives trackable state and history; dependent steps launch only after `READY` criteria pass.

## 26. Mock Test Environments Must Not Skip Hard Behaviors

A mock API that always returns `202` followed immediately by `SUCCEEDED` hides the most common production bugs.

### Scenarios Your Test Harness Should Simulate

- API returns `429` with retry hints.
- Submit response drops after backend persisted the operation.
- `GET operation` temporarily returns `503` while workflow keeps running.
- Internal step retries multiple times before succeeding.
- Partial workflow failure leaving partial resources behind.
- Pending approval followed by reviewer denial.
- Expired plan or shifting quota/policy before submit.
- Two clients concurrently updating a stale resource version.
- Duplicate or out-of-order webhook deliveries.
- Response schema introducing a new additive field/enum.
- Resource transitioning `READY` then `DEGRADED`.
- Git PR merged while runtime fails health checks.
- TTL cleanup failure leaving billable resources alive.

**Mocks verify contracts; they never replace real provider integration tests** where practical. Keep mocked vs. real operational testing distinct.

## 27. Observing the API as a Product: SLIs, SLOs, and Telemetry

An automation API is unreliable if it frequently times out, conflates errors, or lags on status. Measure reliability by **consumer experience**.

| Metric Group | Example SLI | Meaning |
| --- | --- | --- |
| **Availability** | Share of valid requests receiving contract-compliant responses | Is the API reachable and responsive? |
| **Latency** | Percentiles for discovery, plan, submit, status | Can clients complete calls promptly? |
| **Error classification** | Client `4xx`, `429`, server `5xx` per endpoint | Caller issues vs. platform failures? |
| **Idempotency correctness** | Duplicate resources after retried submits | Is retrying truly safe? |
| **Operation completion** | Share meeting completion contracts per capability | Is self-service dependable? |
| **Time to usable resource** | From request to `READY`, split across queue/approval/provision | How long do developers wait for usability? |
| **Status freshness** | Lag from event source to snapshot/webhook | Does automation see fresh state? |
| **Webhook delivery** | Delivery success rate, retries, DLQs | Are event consumers reliable? |
| **Compatibility** | Contract breaks or consumer failures across releases | Does the API stay stable across versions? |
| **Adoption** | Workflows/channels using published contracts | Does the API power real automation? |
| **Support burden** | Tickets per 1,000 operations by error code | Are self-recovery paths clear? |

### Never Count Valid 4xx Denials as Availability Outages

If the backend properly denies `403` per policy or `422` per validation, that is **correct API behavior**, not an availability outage. Define SLIs over **valid requests** and classify errors properly rather than blindly aggregating status codes.

### Tracing and Correlation

Propagate request ID, operation ID, target service, capability type, and trace context across the API gateway, workflow engine, and adapters under privacy controls. Never log tokens or sensitive payloads. Long workflows typically span multiple traces linked by operation ID—never assume one HTTP trace covers an entire multi-hour workflow.

## 28. Operating the API: Owning Contracts, Migrations, and Incidents

A stable API needs explicit owners and operational processes like any product.

| Role | Responsibility |
| --- | --- |
| **IDP product owner** | Developer needs, UX, end-to-end outcomes |
| **API owner** | Contract governance, versioning, reviews, compatibility |
| **Capability owner** | Domain schemas, defaults, outputs, readiness |
| **Workflow/platform owner** | Operation store, retries, idempotency, reconciliation |
| **Security/IAM owner** | Identity, RBAC/ABAC, tokens, auditing, threat model |
| **FinOps/policy owner** | Quotas, budgets, cost models, approval guardrails |
| **Observability/on-call** | API SLIs/SLOs, incidents, logs/traces, runbooks |
| **Developer enablement** | SDKs/CLIs, examples, sandboxes, migration guides |

### API Incident Runbooks Needed

Define clear procedures for:

- **Submit API down:** how clients retry safely; whether in-flight operations continue.
- **Status API stale:** how clients distinguish "unverifiable" from `FAILED`.
- **Queue backlog:** lag thresholds, visibility, prioritization.
- **Provider outage:** timeouts/partial provisioning, circuit breakers, reconciliation.
- **Webhook delivery failure:** retries and status API reconciliation.
- **Breaking release:** spotting impacted consumers, rolling back, or running dual versions.
- **Auth token compromise:** revocation, rotation, auditing without leaking secrets in logs.

Without durable status endpoints and operation IDs, platform teams cannot effectively support automated clients hitting timeouts.

## 29. End-to-End Implementation Pattern: API Plan → Submit → Wait

An SDK or pipeline can follow this pattern (**language-agnostic pseudocode**, not runnable production code):

~~~text
function provisionDatabase(intent, stableIntentKey, deadline):
    actor = obtainWorkloadIdentity()
    plan = api.plan(intent, actor)

    if plan.hasBlockingErrors:
        raise ActionableValidationError(plan.errors)

    if plan.requiresApproval:
        return PendingReview(plan.reviewLink)

    operation = api.submit(
        intent = intent,
        planId = plan.id,
        idempotencyKey = stableIntentKey,
        actor = actor
    )

    while now() < deadline:
        status = api.getOperation(operation.id)

        if status.state == "REJECTED":
            raise RequestRejected(status.error)

        if status.state == "FAILED":
            raise OperationFailed(
                operationId = operation.id,
                resourceRefs = status.resourceRefs,
                remediation = status.nextActions
            )

        if status.state == "SUCCEEDED":
            resource = api.getResource(status.resourceId)
            if resource.readinessState == "READY":
                return resource
            raise CompletionContractMismatch(operation.id)

        if status.state == "WAITING_APPROVAL":
            return PendingReview(status.reviewLink)

        sleep(withBackoffAndJitter(status.pollingHint))

    return StillRunning(
        operationId = operation.id,
        lastKnownState = status.state
    )
~~~

### Production Hardening Notes

- If the **submit response drops**, retry using **the exact same key**, never a fresh key.
- If the status API hits a transient transport error, catch and retry with limits rather than treating it as `FAILED`.
- If a plan lacks reliable cost/impact data, follow policy—never default to allow.
- For non-provisioning ops (like PR creation), `SUCCEEDED` does not mean resource `READY`.
- If a step has partial effects, never blindly submit a fresh creation request.
- When the deadline expires, return the operation ID without cancelling the workflow.
- Refresh expired tokens via published workload identity flows.
- Strip credentials/secrets from CI artifacts storing operation IDs.
- Handle `UNKNOWN`/`DEGRADED` readiness explicitly per capability contract.

This pseudocode illustrates core logic; it does not replace battle-tested SDK handling for retries, auth, pagination, timeouts, and policy edge cases.

## 30. Example Completion Criteria Across Capabilities

Automation wants **verified usable outputs**, not merely a 2xx endpoint response.

| Capability | When Operation Can Complete | What Automation Should Wait For |
| --- | --- | --- |
| **Service template scaffold** | Repository/pipeline/catalog entry satisfies op scope | For subsequent deploys, wait on deployment op |
| **Database for service** | Provider resource + bindings + mandatory checks pass | Database capability `READY` |
| **Queue/topic** | Resource exists, required ACLs/bindings applied | Producer/consumer access confirmed |
| **Preview environment** | Commit deployed, endpoint/health pass, TTL recorded | Usable URL per completion contract |
| **Production release** | Reconcile, rollout, and health/smoke checks verified | Applied revision and release `READY` |
| **IAM access grant** | Approval and policy applied with exact scope | Effective grant verified within permitted checks |
| **Decommission** | Cleanup/retention contract met | Resource actually reclaimed, not merely request accepted |

When verification covers only part of the stack, publish **the exact scope of `READY`**. Never promise every business test passed solely on container readiness.

## 31. Anti-Patterns That Make APIs Untrustworthy for Automation

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| **CLI calls portal-internal endpoints** | UI changes break CI | Versioned, contracted product API |
| **Arbitrary untyped JSON for all resources** | Impossible to validate or version | Capability schemas and domain invariants |
| **`200` means success for everything** | Clients cannot distinguish states or errors | Proper HTTP semantics + structured errors |
| **Treating `202` as `READY`** | CI proceeds before resources are usable | Operation status + completion contracts |
| **Non-idempotent `POST`** | Retries mint duplicate resources | Idempotency keys + atomic deduplication |
| **Clients blindly retry all errors** | Multiplies side effects, hides input bugs | Explicit retryability by status/domain code |
| **Personal tokens stored in CI secrets** | Over-scoped access, painful rotation | Short-lived workload identities |
| **Portal enforces policy, API does not** | Automation bypasses guardrails | Backend authorization and policy everywhere |
| **Missing optimistic concurrency** | Lost updates and drift | Versioning/ETags and conflict errors |
| **Breaking changes without migration** | Scripts break en masse | Compatibility policies, dual versions, guides |
| **Fire-and-forget webhooks with zero retry** | Consumers silently drop events | Delivery contracts + status API fallback |
| **Unpaginated list endpoints** | Timeouts and scaling failures | Cursor pagination and bounded filters |
| **Operation status held only in worker memory** | Restarts erase active tracking | Durable state and reconciliation |
| **Cost/policy info hidden in UI only** | API consumers stay blind to risks | Shared plan/preview contract |
| **SDKs parse human prose messages** | Localization breaks automation | Typed error codes and fields |
| **Missing actor/operation correlation** | Uninvestigable incidents and weak audits | End-to-end tracing and audit IDs |

API-first never eliminates UX needs. On the contrary, **clean APIs make portals and CLIs simpler, more consistent, and easier to recover** because clients no longer guess domain rules.

## 32. Pre-Release Acceptance Matrix for Automation APIs

| Test Group | Scenario | Expected Outcome |
| --- | --- | --- |
| Discovery | Client queries capability/version/schema | Complete contract to construct and validate requests |
| Validation | Bad types, unknown fields, cross-field conflicts | Clear path/code error; creates zero resources |
| Authentication | Missing, wrong-audience, or expired token | Access denied cleanly; zero secret leakage |
| Authorization | Staging CI requests production | Denied or routed to proper approval path |
| Plan | Destructive resource change | Surfaces `CREATE`/`REPLACE`/`DELETE` and guardrails |
| Plan freshness | Quota/policy shifts between plan and submit | Revalidates, returns stale-plan or clear error |
| Async | `POST` returns `202` | Returns operation ID and status endpoint |
| Readiness | Provider created yet binding missing | Never marks capability `READY` |
| Idempotency | Retry with same key and payload | Returns original operation, zero duplicates |
| Idempotency conflict | Same key, altered payload | Structured conflict error |
| Concurrency | Two clients patch same version | Prevents silent overwrite |
| Rate limiting | Client hits `429` | Returns clear backoff hints |
| Pagination | Large list mutating mid-scan | Respects documented order/cursor guarantees |
| Webhooks | Duplicate or out-of-order events | Consumer deduplicates and checks snapshot |
| Partial failure | DB created yet binding fails | `FAILED`/`PARTIAL` operation + resource refs |
| Client disconnect | Submit response dropped | Safe lookup via key or operation query |
| GitOps | PR merged while rollout unhealthy | Status separates merge from `READY` |
| Compatibility | Additive response field/enum per policy | Supported clients keep working |
| Audit | CI/service-account request | Actor, target, policy, operation traceable |
| Security | Tampered `resourceRef` probing other teams | `403`/`404` per policy, zero data leaks |
| SDK/CLI | Headless CI run with JSON output | Zero portal interaction; clean stdout JSON |
| Docs | Running documented examples verbatim | Passes against sandbox/contract test suite |

### Given–When–Then for UI Independence

**Given** a pipeline holding a workload identity authorized for staging databases, **when** the portal is down while the Platform API and workflow engine remain healthy, **then** the pipeline plans, submits, tracks the operation, and receives the ready resource per contract with zero browser login.

**Given** an accepted request, **when** the client restarts, **then** it recovers status, history, and outputs via operation ID or idempotency key within permissions.

**Given** a `202 Accepted` response, **when** the client wants to run migrations, **then** it waits until the completion contract confirms the database capability is `READY` rather than proceeding on HTTP status alone.

**Given** the API bumps versions, **when** supported CLI/SDK versions run contract tests, **then** compatible changes pass seamlessly while breaking regressions fail pre-deploy.

**Given** an actor without production rights, **when** submitting via portal, CLI, API, or Git adapter, **then** the backend enforces identical policy with zero bypasses.

## 33. Case Study: Removing Portal Dependencies From Automation

**Context:** `team-commerce` currently creates PR preview environments manually via the portal. A new pipeline needs to automate creation and teardown, yet the portal calls UI-step endpoints: `/ui/preview/start-wizard`, `/ui/preview/next`, and `/ui/preview/finish`.

Current flaws:

- Auth relies on human browser session cookies.
- Cluster and namespace names are computed in frontend JavaScript.
- No discovery or schema API exists.
- Submit timeouts cause CI retries that create duplicate environments.
- Portal says "Success" the instant the job is enqueued.
- No endpoint exists to look up operations after pipeline restarts.
- No deprecation notices exist when UI steps change.

### 33.1. Redesigning the Contract

Intent-based request:

~~~yaml
apiVersion: idp.example.internal/v1
kind: PreviewEnvironmentRequest
metadata:
  name: orders-pr-184
spec:
  serviceRef: team-commerce/orders-api
  sourceRef:
    pullRequest: 184
    commit: abc123
  profile: standard
  ttlHours: 24
  visibility: team-only
  testData: synthetic
~~~

The backend selects cluster/namespace, GitOps template, network policies, and cleanup rules via the golden path. Intent fields are versioned and contracted; UI wizard endpoints cease serving as public APIs.

### 33.2. Redesigning the Pipeline

1. CI fetches a workload identity token scoped to the repository/branch/team.
2. Discovery verifies preview capability and TTL profiles.
3. Plan returns cost/impact/quota and policy decision.
4. CI submits with a stable key tied to `PR 184 + commit abc123` matching the target resource.
5. Server returns an operation ID without claiming the environment is `READY`.
6. CI polls status with backoff and wait limits.
7. Once `READY`, CI posts the preview URL onto the PR per permissions.
8. When the PR closes or TTL expires, tracked cleanup tears down the environment.
9. If cleanup is `FAILED`, lingering billable resources are flagged loudly.

### 33.3. Compatibility Transition

- Version API and capability cleanly; migrate the portal itself onto the new API.
- Publish a migration guide off legacy wizard endpoints.
- Run contract tests covering portal, CLI, and CI consumers.
- Use feature flags, dual runs, or shadow validation where helpful to compare outputs.
- Announce deprecation windows and sunset dates for legacy endpoints.
- Preserve existing operation and PR links across the cutover.

### 33.4. Self-Assessment Questions

1. Why is putting a thin HTTP wrapper around `kubectl apply` insufficient as a product API?
2. Should the idempotency key represent the **PR**, **commit**, or **a single long-lived env per PR**? What are the consequences of each?
3. When CI times out after submit, what prevents creating a second preview?
4. If the PR merges while rollout is unhealthy, what must the API status show?
5. How do you guarantee CLI and portal share identical TTL and quota policies?
6. If `v2` changes TTL units from hours to seconds, is that a breaking change?
7. How should CI fetch 10,000 preview operations without hitting single-response size limits?
8. If a webhook delivers the `READY` event twice, what must the consumer do?
9. When preview cleanup fails, how must resource, cost, and operation history reflect it?
10. Which metrics prove the new automation is more reliable than legacy portal steps?

## 34. Roadmap for Rolling Out Stable IDP APIs

Platform teams do not need to build every capability at once. Roll out in phases:

### Phase 1 — Pick One High-Value Journey

Select a frequent need like preview environments or staging databases. Define user intent, profiles, permissions, `READY` outcomes, and lifecycles.

### Phase 2 — Contracts and Identity

Define schemas, OpenAPI, error codes, human and workload auth, policies/quotas, and request/operation/resource IDs. Extract domain logic out of the portal.

### Phase 3 — Async Execution and Durability

Build durable operation stores, status endpoints, event history, idempotency, retries/reconciliation, and readiness checks. Test disconnects, worker crashes, and partial effects.

### Phase 4 — Tooling and Integrations

Migrate the portal onto the official API. Add CLI, SDK/examples, webhooks/events if needed, GitOps PR flows, and versioned docs. Avoid forcing every client to reimplement retry and status logic.

### Phase 5 — Compatibility and Operations

Establish version/deprecation policies, contract tests, consumer compatibility matrices, SLIs/SLOs, telemetry, audits, runbooks, and owners. Use developer feedback to retire confusing endpoints and broken journeys.

### Phase 6 — Controlled Expansion

Add capabilities across service catalogs, template scaffolding, IAM grants, deployments, and decommissioning. Preserve the core guarantees: **identity, validation, policy, plan, operation, idempotency, status, compatibility**.

A smaller API with rock-solid contracts and ownership beats a sprawling endpoint catalog with unclear compatibility.

## 35. API Design Checklist for Automation

- [ ] Business tasks have portal-independent contracts; CLI/CI/Git never simulate UI clicks.
- [ ] Capability IDs, versions, schemas, profiles, and discovery endpoints exist.
- [ ] API requests ask for intent/constraints rather than exposing raw infrastructure variables.
- [ ] Schemas specify units, defaults, required/optional fields, unknown-field rules, and examples.
- [ ] OpenAPI/docs are tested against live implementations alongside SDK/CLI examples.
- [ ] Auth supports non-interactive workload identities, short-lived tokens, and least privilege.
- [ ] Policies, authorization, quotas, and approvals enforce identically on the backend across all channels.
- [ ] Plans/previews cover impact, cost estimates, uncertainties, and freshness.
- [ ] Async submissions return `202`, operation ID, status URL, and clear non-ready semantics.
- [ ] Operation state, resource readiness, and deployment health are clearly separated.
- [ ] Operation stores persist across refreshes/restarts with audits, errors, and resource refs.
- [ ] Idempotency keys handle submit retries and concurrent duplicates with explicit TTL/scope.
- [ ] Retries/backoff/rate limits are contracted; client timeouts never auto-cancel workflows.
- [ ] Updates enforce versions/ETags or concurrency controls instead of silent overwrites.
- [ ] List endpoints document filters, ordering, cursor pagination, limits, and permission bounds.
- [ ] Webhooks/events carry IDs, schema versions, auth, retry/dedup rules, and status fallback.
- [ ] GitOps and APIs establish crisp ownership so two control planes never overwrite each other.
- [ ] Error responses carry domain codes, field paths, remediation, and request/correlation IDs.
- [ ] Zero secrets, credentials, or unauthorized metadata leak in APIs, logs, or events.
- [ ] Compatibility policies cover fields, enums, statuses, units, defaults, and error codes.
- [ ] Breaking changes ship with deprecation windows, migration guides, and consumer tests.
- [ ] Test suites include contract, integration, idempotency, security, concurrency, and failure injection.
- [ ] APIs define SLIs/SLOs, observability, runbooks, owners, and contextual support.
- [ ] Sandboxes or test harnesses let consumers integrate safely.
- [ ] Metrics measure time to `READY`, not merely `202` counts.
- [ ] Developers can keep working via API/CLI/Git even when the portal is unavailable.

## 36. Conclusion

An **Internal Developer Platform** truly supports automation only when its **API is a stable contracted product**, not an accidental protocol wired between frontend and backend. That contract must express capabilities and intent, enforce consistent policies and permissions, return trackable operations, support safe retries, and commit to compatibility so pipelines do not break unexpectedly when UIs or implementations evolve.

When portal, CLI, CI, SDKs, and GitOps all consume **a single foundation of capabilities, status, and guardrails**, developers can pick whichever tool fits their job without mastering underlying infrastructure. The platform also becomes far easier to operate, audit, and measure—from request intake and operation reliability to **time to genuinely usable resources**—fulfilling the promise of a self-service API managed **as an internal product**.
