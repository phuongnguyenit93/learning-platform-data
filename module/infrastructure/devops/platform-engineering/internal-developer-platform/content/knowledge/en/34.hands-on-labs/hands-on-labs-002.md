# Designing a Self-Service Contract with Inputs, Permissions, and Readiness Criteria

## 1. Lab: turning a "Create Resource" button into a verifiable contract

A developer needs a PostgreSQL database for a new service. They open the portal, select "Create database", enter a name, and click Submit. However, this request is missing crucial information: which service/team owns the database, which environment it belongs to, whether the data is sensitive, what size is appropriate, whether backups are needed, which workload identity is allowed to connect, who bears the cost, and when the resource expires?

If the portal guesses or grants broad permissions, the developer might accidentally create a database in the wrong environment, exceed quotas, open unnecessary network paths, or receive overly privileged credentials. If the platform asks for every detail without explanation, self-service becomes a long, hard-to-use form. A self-service contract must clearly define input data, caller permissions, policies to enforce, returned results, and criteria to confirm the operation has completed.

In this lab, you will design a contract for a database provisioning request serving the sample service `order-status-api`. You will model the request, define validation and authorization, describe asynchronous states, create an error contract, and write readiness criteria. Then you will test the contract against valid cases, missing fields, insufficient permissions, quota breaches, duplicate retries, and provisioning failures.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is an internal product enabling developers to self-serve service creation, resource provisioning, and deployment through standardized paths. A self-service contract is the boundary between developer needs and the platform's privileged execution capabilities. It needs to be easy enough for developers to self-serve, clear enough for the policy engine to evaluate, and strict enough for platform operations to remain predictable.

**Objective:** design a contract that answers four questions: what is the developer requesting, which identity is permitted to request it, which policies will the platform enforce, and what evidence proves the result is ready.

## 2. Learning outcomes

After the lab, you will be able to:

1. Distinguish user inputs, server-derived context, policy-controlled values, and secrets.
2. Design a schema with explicit data types, required/optional fields, constraints, and defaults.
3. Standardize naming, ownership, environment, resource profiles, and lifecycle.
4. Separate authentication from authorization and define permissions by action/resource/environment.
5. Apply quotas, policies, and approvals at the right steps of the request lifecycle.
6. Design an operation API for asynchronous tasks with idempotency and retry semantics.
7. Standardize responses, error codes, and correlation/operation IDs.
8. Define readiness criteria using observable state instead of relying solely on the provider returning success.
9. Maintain identical semantics across portal, API, CLI, and GitOps.
10. Write positive/negative acceptance tests for the contract.
11. Record audit, ownership, and evidence to support operations.
12. Evaluate usability and reduce the number of times developers have to ask the platform team.

## 3. Scope and conventions

The lab designs a contract for a specific capability: **a managed PostgreSQL database provisioning request in the sandbox** for the `order-status-api` service. The same approach can apply to queues, caches, buckets, namespaces, secret bindings, or service scaffolds.

Endpoints, fields, and commands in this article are vendor-neutral examples. They illustrate contract semantics; map them to your environment's actual portal/API/CLI. Do not assume a specific IDP supports the exact field names or routes below.

### Permitted scope

- `development` and `staging` environments in the sandbox.
- Small database within the quota published by the lab.
- Workload identity binding.
- Internal network profile.
- Default lab backup profile if supported.
- Operation status and audit records.

### Out of scope

- Creating a production database or accessing production data.
- Granting cloud administrator roles or database superuser to developers.
- Entering secret values directly in the request.
- Public exposure without a use case and approval.
- Modifying global policies, quotas, or trust roots.
- Deleting shared resources or resources outside the lab.

### Placeholders

| Placeholder | Meaning |
| --- | --- |
| `<IDP_PORTAL>` | Portal of the lab environment |
| `<IDP_API>` | Base URL of the self-service API |
| `<TEAM>` | Team assigned in the lab |
| `<SERVICE>` | `order-status-api` |
| `<ENVIRONMENT>` | `development` or `staging` |
| `<NAMESPACE>` | Sandbox namespace/project |
| `<LAB_ID>` | Lab session ID |
| `<OPERATION_ID>` | Asynchronous task ID |
| `<IDEMPOTENCY_KEY>` | Key preventing duplicate request creation |
| `<WORKLOAD_IDENTITY>` | Service runtime principal |

Do not put access tokens, passwords, private keys, or secret values into examples, tickets, or lab journals.

## 4. Prerequisites and required environment

### Background knowledge

- Basic JSON/YAML and schema validation.
- HTTP methods, status codes, and REST APIs.
- Conceptual understanding of authentication, RBAC, and service identity.
- Resource quotas, provisioning, and asynchronous jobs.
- Ability to read operation logs and policy decisions.

### Environment components

| Component | Role in the lab | Minimum permissions |
| --- | --- | --- |
| IDP portal | Discover capabilities and submit requests | Create sandbox requests |
| Self-service API | Receive/validate requests | Call permitted endpoints |
| Identity provider | Authenticate users/workloads | Lab role |
| Policy engine | Evaluate authorization, quota, guardrails | Evaluate-only |
| Provisioning broker | Create database via provider identity | Sandbox scope |
| Resource provider | Provision database | Lab project/namespace |
| Secret manager | Store and issue secret references | Do not read secret values |
| Operation store | Track job status | Read team operations |
| Audit service | Record actor, decision, and resource | Read lab records |

If the environment only has a simulated portal, you can still complete the schema design, decision table, and test cases on paper or in lab files. Clearly note which capabilities were not actually executed.

### Pre-start checks

1. Sign in with the assigned identity.
2. Confirm team, namespace, and environment are sandbox.
3. Read the lab's database/CPU/storage quotas.
4. Confirm you have permission to create requests and read operation status.
5. Identify the owners of the policy and provisioning capabilities.
6. Confirm the lab has a cleanup/expiry process.

**Checkpoint:** you know the actor, resource scope, quota, support owner, and where to view operations. If the environment or permissions are unclear, stop before submitting a request.

## 5. Architecture of a self-service contract

A contract is not just a JSON schema. It encompasses the request model, identity/authorization, policies, operation lifecycle, response/error semantics, and readiness criteria.

~~~mermaid
flowchart TD
    Actor["Developer / automation"] --> AuthN["Authenticate identity"]
    AuthN --> Context["Resolve team, roles, service ownership"]
    Context --> Schema["Validate request schema"]
    Schema --> AuthZ["Authorize action and resource scope"]
    AuthZ --> Policy["Evaluate quota and guardrails"]
    Policy --> Decision{"Decision"}
    Decision -->|Deny| Error["Structured error response"]
    Decision -->|Review| Approval["Approval workflow"]
    Decision -->|Allow| Operation["Create operation"]
    Approval -->|Approved| Operation
    Approval -->|Rejected| Error
    Operation --> Broker["Provisioning broker"]
    Broker --> Provider["Resource provider"]
    Provider --> Verify["Verify observed readiness"]
    Verify --> Ready["Ready response + resource reference"]
    Verify --> Failed["Failed / remediation state"]
    Ready --> Audit["Audit and catalog update"]
    Failed --> Audit
~~~

### Six parts of the contract

1. **Input contract:** which fields are sent, types/formats, required/optional, constraints, and defaults.
2. **Identity contract:** who is calling, which team/service they represent, and which roles are used.
3. **Authorization contract:** which actions/resources/environments are permitted.
4. **Policy contract:** quotas, networking, data classification, approvals, and guardrails.
5. **Operation contract:** operation ID, states, retries, idempotency, cancellation.
6. **Outcome contract:** resource reference, readiness evidence, error reasons, and audit correlation.

## 6. Sample problem and actors

A team wants a database for `order-status-api`. The data is purely simulated order status. The team can request a small profile in development or staging. The IDP will create the database, configure internal networking, and bind a workload identity so the service can connect.

### Actors

| Actor | Goal | Expected permissions |
| --- | --- | --- |
| Developer | Create resource for the team's service | Request resource within quota |
| Service owner | Responsible for the service and its needs | Confirm ownership/criticality |
| Platform API | Validate and orchestrate requests | Create operations |
| Policy engine | Evaluate conditions | Allow/review/deny |
| Provisioning broker | Call providers | Scoped resource creation permission |
| Resource provider | Create database | Sandbox/project scope |
| Workload identity | Connect to the database at runtime | Necessary DB permissions |
| Approver | Review special requests | Approve within delegated authority |
| Operator | Support operational failures | Read/operate per role |

### Resource identity

A resource requires a stable identifier and metadata:

- Resource ID issued by the provider/platform.
- Service/team/environment owner.
- Resource type/profile.
- Region/zone or placement if applicable.
- CreatedAt/expiry.
- Operation ID that created the resource.
- Policy evaluation/approval reference.
- Connection/secret reference, not the secret value.

## 7. Step 0 — Write the user story and define outcomes

Write the user story:

> As a developer on team `<TEAM>`, I want to request a small PostgreSQL database for the `order-status-api` service in the sandbox, so that the service can store test data via workload identity without having to manage cloud credentials myself.

### Initial acceptance criteria

- Requests may only be created for services with a valid owner.
- Environment must be in the lab allowlist.
- Resource profile must belong to the catalog.
- Quota must be checked prior to provisioning.
- Developers must not specify arbitrary provider accounts/roles.
- Secrets are delivered via secret manager/workload identity.
- Operation returns an ID for tracking.
- `Ready` only when database/network/identity binding is verified.
- All decisions and side effects have audit correlation.

### Execution steps

1. Write the actor and need in one sentence.
2. Identify the resource to be created and which consumers will use it.
3. Specify the environment and simulated data.
4. Write observable success conditions.
5. List conditions that must be denied.

### Expected

You have a user story and at least eight clear acceptance criteria. Avoid vague criteria like "the database works well"; replace them with endpoint/connection checks, identity bindings, and provider states.

### Evidence 0

Save the user story, resource type, actor, environment, and acceptance criteria.

## 8. Step 1 — Classify input fields

Not all data should be sent by the developer. Classify fields by source and trust level.

| Group | Example | Source | Handling |
| --- | --- | --- | --- |
| User input | Description, service, environment | Developer | Validate schema and allowlist |
| Identity-derived | Subject, team, role | Identity provider | Server resolves; do not trust body |
| Catalog-derived | Owner, supported profile, template | Catalog | Resolve from source-of-truth |
| Policy-derived | Quota, network profile, approval requirement | Policy engine | Server decides |
| Provider-generated | Resource ID, endpoint reference, timestamps | Provider/broker | Server records |
| Secret/reference | Secret path, binding ID | Secret manager | Expose reference only |
| Observed state | Connection test, health, readiness | Runtime/provider | Measure and verify |

### Principles

- Do not allow clients to send `requesterRole`, `isAdmin`, `approved`, or `quotaLimit`.
- Do not trust `ownerTeam` in the body if identity/catalog already holds the source-of-truth.
- Clients can select a service/environment within permitted scope; the server must re-verify ownership.
- Do not return secret values in responses.
- Do not let clients choose provider credentials, raw IAM roles, or arbitrary network IDs.
- If overriding a default is allowed, specify who is permitted and which policy validates it.

### Expected

Every field of the request is assigned a trusted source. You can explain why that field is entered by the client or derived by the server.

## 9. Step 2 — Design the request schema

Design the schema for the database request. The schema describes structure and syntax; authorization, quota, and policy must still be checked server-side.

### Proposed fields

| Field | Required | Source | Constraint |
| --- | --- | --- | --- |
| serviceRef | Yes | User input, server verifies | Catalog entity exists and caller has permission |
| environment | Yes | User input | Enum allowlist |
| resourceProfile | Yes | User input | Currently supported profile |
| dataClassification | Yes | User input/owner confirms | Enum per taxonomy |
| backupProfile | No | Policy default or user choice | Only profiles published in catalog |
| networkProfile | No | Policy default | No arbitrary networks |
| workloadIdentityRef | Yes | Catalog/identity | Principal belongs to service |
| purpose | Yes | User input | 20–300 characters |
| expiry | Per lab policy | Server default or user choice | Cannot exceed max lifetime |
| costCenter | Yes if policy requires | Catalog/team | Must belong to permitted team |
| idempotencyKey | Yes for create API | Client header | Opaque, bounded length |
| requester | No | Identity provider | Server-derived |
| ownerTeam | No | Catalog/identity | Server-derived |
| quota | No | Policy engine | Server-derived |
| providerAccount | No | Broker configuration | Client does not control |
| secretValue | Never | Secret manager | Not in payload |

### Illustrative YAML schema

~~~yaml
apiVersion: platform.example.internal/v1
kind: DatabaseRequest
metadata:
  name: order-status-db
spec:
  serviceRef: order-status-api
  environment: development
  resourceProfile: postgres-small
  dataClassification: internal-test
  purpose: "Store simulated order status for the lab"
  workloadIdentityRef: order-status-api
  backupProfile: lab-default
  expiry: "2026-12-08T00:00:00Z"
~~~

`metadata.name` is the display name/identifier within the team's scope. The platform must still check for naming collisions and ownership.

### Condensed JSON Schema

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["serviceRef", "environment", "resourceProfile", "dataClassification", "purpose", "workloadIdentityRef"],
  "properties": {
    "serviceRef": {
      "type": "string",
      "minLength": 3,
      "maxLength": 80,
      "pattern": "^[a-z][a-z0-9-]+$"
    },
    "environment": {
      "type": "string",
      "enum": ["development", "staging"]
    },
    "resourceProfile": {
      "type": "string",
      "enum": ["postgres-small"]
    },
    "dataClassification": {
      "type": "string",
      "enum": ["public-test", "internal-test"]
    },
    "purpose": {
      "type": "string",
      "minLength": 20,
      "maxLength": 300
    },
    "workloadIdentityRef": {
      "type": "string",
      "minLength": 3,
      "maxLength": 120
    },
    "backupProfile": {
      "type": "string",
      "enum": ["lab-default", "none"]
    },
    "expiry": {
      "type": "string",
      "format": "date-time"
    }
  }
}
~~~

This is a sample schema for learning contract design. A production schema needs versioning, documentation, compatibility rules, and validation suited to the implementation. Disabling `additionalProperties` helps detect out-of-contract fields instead of silently ignoring them.

### Action items

1. Choose the minimum fields to describe the need.
2. Mark the trusted source of each field.
3. Define required/optional and enums.
4. Set length/range/format constraints.
5. Remove fields the client is not authorized to control.
6. Define defaults and where defaults are applied.
7. Check whether the schema can evolve in future versions.

### Expected

You have a request schema with clear fields, containing no self-declared permissions or secrets from the client.

### Evidence 2

Save the schema version, field table, JSON/YAML examples, and rationale for constraints.

## 10. Step 3 — Normalize inputs and defaults

Schema validation does not replace normalization. Two requests might express the same intent written differently; the contract must define how they are handled.

### Normalization rules

- Trim leading/trailing whitespace on strings.
- Normalize casing for slugs according to naming conventions.
- Reject disallowed characters rather than silently transforming them in ways that confuse resources.
- Normalize timestamps to UTC and require explicit timezones.
- Parse enums by exact value; do not guess synonyms.
- Normalize units to an internal representation.
- Do not silently replace invalid values with defaults.
- Do not truncate purpose/description and proceed.

### Defaults

| Field | Suggested default | Who decides |
| --- | --- | --- |
| backupProfile | lab-default | Policy/platform |
| networkProfile | internal-only | Policy/platform |
| expiry | Lab maximum lifetime | Server/policy |
| region | Default approved region | Policy/platform |
| resource size | No auto-upgrade; require profile | Catalog/user |
| replicas/HA | Per profile | Catalog/policy |
| owner | Resolved from catalog | Server |
| tags | lab-id, team, service, environment | Server |

Defaults must appear in the request summary/operation result so developers understand how the resource will be created. If a user omits backup profile, the server can select `lab-default` but should record the effective value in the resolved request.

### Invalid inputs must return clear errors

For example, the `production` environment is not in the sandbox enum. The API should return the field path, code, and allowed values rather than silently switching to `staging`.

## 11. Step 4 — Define authentication and identity context

Authentication answers **who is calling**. Authorization answers **what that actor may do to which resource**.

### Identity context to resolve

- Subject/user ID from the identity provider.
- Team/group membership.
- Role/entitlement.
- Service ownership from the catalog.
- Environment and tenant/project scope.
- Authentication method and token audience.
- Workload identity if the request is called by automation.

### Do not trust these fields in the request body

- requesterId
- requesterRole
- team
- isOwner
- isAdmin
- approvedBy

The server obtains these from the verified token, group/role mapping, and catalog source-of-truth. If a user selects a team/service, the server verifies the caller has membership and authority to represent that team.

### Expected

You have an identity resolution diagram indicating which data the identity provider, catalog, and policy engine supply. Requester identity is audited alongside the operation.

## 12. Step 5 — Design authorization by action and resource

Do not simply ask "does the user have the developer role?". Permissions must be bound by action, service, environment, resource type, and team scope.

### Permission model

| Action | Developer | Service owner | Platform operator | Approver |
| --- | --- | --- | --- | --- |
| View catalog/profile | Yes | Yes | Yes | Yes |
| Create request | Team scope | Team scope | Per support role | No by default |
| Read own/team operation | Team scope | Team scope | Per support role | Per approval scope |
| Cancel pending request | Request owner/team | Team scope | Per support role | No by default |
| Approve special request | No | Per delegated role if granted | No by default | Within authority |
| Change global policy | No | No | Policy owner only | Per governance |
| Read secret value | Not via API | Not via API | No by default | No |
| Delete shared resource | No | No | Per change control | No |

This table is an example. Actual role mappings must be based on the organization's identity groups and governance.

### Authorization decision

Every request must check at minimum:

1. Caller is authenticated and token audience is correct.
2. Caller has the `database:create` action.
3. Caller belongs to the team owning the service.
4. Service exists and its lifecycle allows provisioning.
5. Environment is within the caller's scope.
6. Workload identity belongs to that service.
7. Resource profile is permitted in the environment.
8. Caller did not self-grant approval via a body field.

### Deny by default

If identity/context cannot be determined, the policy engine errors, or the service owner is unclear, do not infer an allow decision. Return an appropriate outcome (`UNAUTHENTICATED`, `FORBIDDEN`, or `CONTEXT_UNAVAILABLE`) and audit the decision.

### Expected

You have an action/resource matrix and can explain the difference between HTTP 401 and 403 in the contract.

## 13. Step 6 — Attach quota, policy, and approval to the request

Quotas and policies are server-side constraints. Do not allow clients to send quota limits or request arbitrary provider accounts.

### Policy evaluation inputs

- Verified caller/team/service ownership.
- Environment and tenant/namespace.
- Resource profile and requested count/size.
- Current usage and quota.
- Data classification.
- Network/backup profile.
- Workload identity scope.
- Cost center/budget if applicable.
- Lifecycle, expiry, and approval requirements.

### Decision outcomes

| Outcome | Meaning | Action |
| --- | --- | --- |
| ALLOW | Request satisfies policy | Create operation |
| DENY | Violates hard control | Do not provision; return reason code |
| REVIEW | Requires approval | Create approval workflow, do not provision yet |
| UNKNOWN | Missing context or policy service unavailable | Do not treat as allow; require retry/review |
| NOT_APPLICABLE | Rule does not apply under verified context | Record evidence/rationale |

### Example policy decision table

| Condition | Outcome | Reason |
| --- | --- | --- |
| Caller belongs to owner team, profile within quota | ALLOW | Valid request |
| Caller does not belong to service team | DENY | Ownership boundary |
| Environment is production in the lab | DENY | Out of scope |
| Requested size exceeds quota | DENY or REVIEW per policy | Quota/cost |
| Data classification not supported by profile | DENY | Data policy |
| Special backup profile | REVIEW | Requires owner approval |
| Policy engine unavailable | UNKNOWN | Cannot verify guardrails |
| Service lifecycle deprecated | DENY/REVIEW | Lifecycle policy |

### Expected

You identify which step evaluates policy, which step creates approvals, and ensure the broker runs only after a valid decision is obtained.

## 14. Step 7 — Handle secrets and workload identity

Database provisioning typically requires creating credentials or connection bindings. The contract must keep secret values out of requests/responses and bind permissions to workload identity.

### Suggested flow

1. Developer selects a workload identity registered for the service.
2. Server verifies the identity belongs to the service and environment.
3. Broker creates a database role/user with least privilege.
4. Secret manager stores the credential or issues dynamic credentials.
5. Platform creates a binding/reference for the workload.
6. Runtime retrieves credentials via identity/secret integration.
7. Rotation/revocation is managed by the secret manager/platform.

### Contract fields

| Field | Returned? | Notes |
| --- | --- | --- |
| workloadIdentityRef | Yes | Verified identity reference |
| secretBindingId | Yes | Binding ID/reference |
| secretPath | Possibly | Only if caller is authorized to view metadata |
| username | Per policy | Can be non-sensitive metadata |
| password/token | No | Never returned via self-service response |
| rotationPolicy | Yes | Describes TTL/rotation behavior |
| connectionEndpoint | Yes per access policy | Does not imply a public endpoint |

### Expected

The response includes bindings/references and instructions on how runtime uses them. No secret values appear in responses, events, audits, or logs.

## 15. Step 8 — Design the API contract for requests and operations

A provisioning job usually takes longer than a single HTTP request. The API should accept the request, authenticate/authorize, create an operation, and return an ID for the client to track.

### Reference endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /v1/resource-profiles | List permitted profiles |
| POST | /v1/database-requests | Create database request |
| GET | /v1/operations/{operationId} | Read operation status |
| POST | /v1/operations/{operationId}:cancel | Request cancellation if still feasible |
| GET | /v1/services/{serviceRef}/resources | List resources in scope |
| GET | /v1/resources/{resourceId} | Read resource metadata |
| POST | /v1/requests/{requestId}:validate | Validate-only/dry-run if supported |

Route/action syntax is illustrative. REST resources, RPC, or GraphQL can be used, provided semantics and authorization remain consistent.

### Submit response

If the request is accepted and the operation starts, return HTTP 202 Accepted:

~~~json
{
  "requestId": "req-lab-001",
  "operationId": "op-lab-001",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-lab-001",
  "submittedAt": "2026-12-01T10:00:00Z",
  "correlationId": "corr-lab-001"
}
~~~

If the synchronous request is rejected by validation/authorization, return the corresponding error and do not create a provisioning operation.

### Operation response

~~~json
{
  "operationId": "op-lab-001",
  "requestId": "req-lab-001",
  "kind": "DATABASE_PROVISION",
  "status": "PROVISIONING",
  "progress": {
    "currentStep": "CREATE_DATABASE",
    "completedSteps": 2,
    "totalSteps": 5
  },
  "createdAt": "2026-12-01T10:00:00Z",
  "updatedAt": "2026-12-01T10:01:30Z",
  "statusUrl": "/v1/operations/op-lab-001",
  "correlationId": "corr-lab-001"
}
~~~

Progress is observational information, not a guarantee of exact percentages if the workflow cannot measure them.

### Expected

You distinguish request submission from operation execution. Clients can receive 202 and then poll operation status without holding a connection open.

## 16. Step 9 — Define idempotency and retries

A client might time out after the server has already received the request. If the client resends it, the platform must not inadvertently create a second database.

### Idempotency contract

- Client sends `Idempotency-Key` for create operations.
- Key is scoped by caller/team and endpoint/action.
- Server stores the key alongside the request fingerprint and operation ID.
- Same key + same semantic payload returns the existing operation.
- Same key + different payload returns a conflict.
- Key has a published retention window.
- After retention expires, clients must not assume the key still prevents duplicates.
- Server handles race conditions via atomic reservation/unique constraints.

### Retry behavior

| Scenario | Behavior |
| --- | --- |
| Client timeout, request already received | Retry with same key returns existing operation |
| Same key, different body | 409 IDEMPOTENCY_KEY_REUSED |
| 429 rate limited | Retry after Retry-After with backoff |
| Temporary 5xx before creating operation | Retry per guidance |
| Operation currently provisioning | Do not create a second operation |
| Operation terminal FAILED | New retry per retry policy/new key or explicit retry action |
| Provider timeout, outcome unknown | Reconcile provider state before retrying create |

Do not blindly retry on provider timeouts: the resource may have been created while the response was lost. The broker needs reconciliation via provider request ID/resource tags.

### Expected

You can describe the outcome of at least four retry scenarios and distinguish idempotent replay from a new retry creation.

## 17. Step 10 — Model the operation lifecycle

Operation statuses must have clear meanings and valid transitions. Do not use a single `RUNNING` status if clients need to know whether the operation is awaiting approval or already provisioning.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> VALIDATING
    VALIDATING --> DENIED
    VALIDATING --> AWAITING_APPROVAL
    AWAITING_APPROVAL --> DENIED
    AWAITING_APPROVAL --> PROVISIONING
    VALIDATING --> PROVISIONING
    PROVISIONING --> CONFIGURING
    CONFIGURING --> VERIFYING
    VERIFYING --> READY
    VERIFYING --> FAILED
    PROVISIONING --> FAILED
    CONFIGURING --> FAILED
    PENDING --> CANCELLED
    VALIDATING --> CANCELLED
    AWAITING_APPROVAL --> CANCELLED
    FAILED --> RECONCILING
    RECONCILING --> READY
    RECONCILING --> FAILED
~~~

### Status definitions

| Status | Meaning | Client action |
| --- | --- | --- |
| PENDING | Request received, validation not finished | Poll |
| VALIDATING | Checking schema, identity, policy | Poll |
| AWAITING_APPROVAL | Waiting for required approval | Display approver/status |
| PROVISIONING | Broker is calling provider | Poll; do not submit duplicates |
| CONFIGURING | Configuring network/identity/binding | Poll |
| VERIFYING | Checking readiness | Poll |
| READY | All readiness criteria met | Use resource reference |
| DENIED | Request rejected by policy | Read reason/remediate |
| FAILED | Operation failed | Read failure stage and remediation |
| RECONCILING | Reconciling unknown provider outcome | Do not create a new request |
| CANCELLED | Successfully cancelled before irreversible side effects | Do not use resource |

### Terminal vs non-terminal

Terminal states in the example: `READY`, `DENIED`, `FAILED`, `CANCELLED`. `RECONCILING` is non-terminal because the platform still has to determine provider state. If a resource was created but configuration failed, it must not report `CANCELLED`; it must record the resource/partial side effects and remediation path.

### Expected

You have a state machine with valid transitions and corresponding client actions. Operation status includes timestamps and failure details.

## 18. Step 11 — Design the error contract

A helpful error response must tell where the request went wrong, why it was rejected, what can be fixed, and who to contact. Do not return stack traces or provider credentials.

### Illustrative error shape

~~~json
{
  "error": {
    "code": "QUOTA_EXCEEDED",
    "message": "Requested profile exceeds the team's sandbox quota.",
    "field": "spec.resourceProfile",
    "details": {
      "requested": "postgres-small",
      "availableProfiles": []
    },
    "retryable": false,
    "remediation": "Choose a supported profile or request quota review.",
    "owner": "platform-resource-governance"
  },
  "correlationId": "corr-lab-002"
}
~~~

Details contain only safe-to-display data. Do not return internal stacks, SQL, sensitive secret paths, or raw provider responses.

### Error code catalog

| HTTP | Code | When used | Retryable |
| --- | --- | --- | --- |
| 400 | INVALID_ARGUMENT | Invalid JSON/schema/format | Not before fixing |
| 401 | UNAUTHENTICATED | Missing/invalid/expired token | After re-authenticating |
| 403 | FORBIDDEN | Caller lacks action/scope | Not unless permissions change |
| 404 | NOT_FOUND | Resource/operation does not exist in scope | No |
| 409 | CONFLICT | State conflict or idempotency key reused | Depends on code |
| 422 | POLICY_DENIED | Request violates policy | Not before remediating |
| 429 | RATE_LIMITED | Exceeded request rate | Yes, per Retry-After |
| 503 | DEPENDENCY_UNAVAILABLE | Policy/provider dependency unavailable | Conditionally |
| 500 | INTERNAL | Unexpected error | Retry only per guidance |

### Error design rules

- Include a stable machine-readable code.
- Include a field path when the error is tied to an input.
- Include a human-readable message and remediation.
- Include a `retryable` flag, though clients must still honor `Retry-After`/backoff.
- Include a correlation ID so support can find logs.
- Do not reveal resources belonging to other teams.
- Do not over-distinguish between "resource exists" and "no permission to view" if doing so leaks information.
- Do not turn provider errors into HTTP 200 with a body status of `FAILED`.

### Expected

You have an error catalog for schema, auth, policy, conflict, rate limit, and dependency failure.

## 19. Step 12 — Define observable readiness criteria

`READY` is a platform promise that the resource can be used by consumers according to the contract. The provider API returning "create succeeded" is not enough.

### Readiness dimensions

| Dimension | Observable condition | Evidence |
| --- | --- | --- |
| Resource existence | Provider resource ID exists and state is active | Provider describe/read |
| Network | Endpoint route/firewall/profile applied properly | Network policy/config read |
| Identity | Workload identity binding exists with correct scope | IAM/binding inspection |
| Secret delivery | Reference/binding ready; secret not exposed | Secret manager metadata |
| Connectivity | Consumer identity can connect | Connection test from test workload |
| Database | Basic database/user/schema created | Read-only smoke query |
| Ownership | Owner/service/environment tags are accurate | Resource metadata |
| Policy | Final policy checks pass | Evaluation record |
| Observability | Audit/operation/resource metrics are traceable | Correlation/audit event |

### Readiness checklist

- [ ] Database provider state is active/available.
- [ ] Endpoint reference created and matches network profile.
- [ ] Workload identity belongs to the right service/environment.
- [ ] Binding/secret reference exists and consumer can resolve it.
- [ ] Connection test succeeds using workload identity.
- [ ] Database role has only necessary permissions.
- [ ] Resource tags/owner/`LAB_ID` are accurate.
- [ ] Policy finalization passes.
- [ ] Operation/audit record written.
- [ ] Catalog/resource inventory updated if supported by the capability.

### Readiness vs liveness

- **Readiness** indicates whether a resource/service can receive workload traffic or be used by consumers.
- **Liveness** indicates whether a process is alive and may need a restart if unhealthy.
- **Provider state** is the status reported by the provider, which does not replace end-to-end readiness.
- **Business health** is actual functional quality, which may require separate smoke tests.

### Expected

You define which conditions must pass before the operation transitions to `READY`. If a condition is not yet observable, the status must remain `VERIFYING`/`UNKNOWN` or `FAILED` per policy, rather than prematurely marking `READY`.

## 20. Step 13 — Keep semantics identical across portal, API, CLI, and GitOps

A capability can have multiple interfaces, but it should not have multiple sets of rules. The portal must not allow what the API denies; the CLI must not have shortcuts bypassing policy.

### Contract parity

| Behavior | Portal | API | CLI | GitOps |
| --- | --- | --- | --- | --- |
| List profiles | Catalog view | GET profiles | list profiles | Docs/reference |
| Create request | Form submit | POST request | create request | Commit manifest |
| Validate-only | Preview | validate endpoint | validate command | PR check |
| View operation | Operation page | GET operation | get operation | Status/check |
| Cancel request | Cancel action | cancel endpoint | cancel command | Revert/desired-state update per semantics |
| View errors | Inline reason | Error response | Exit code + message | PR/status condition |
| Approval | Approval workflow | Approval resource | Approval link/action | Protected approval/check |

### Parity principles

- Same schema/version and server-side validation.
- Same identity resolution and authorization.
- Same policy engine/rules; do not duplicate policy logic in the frontend.
- Same operation lifecycle and error codes.
- Same idempotency semantics for create actions.
- Same readiness criteria.
- Same audit fields and correlation IDs.
- UI may improve UX but must not expand permissions.

### Hands-on steps

1. Choose a valid request.
2. Validate via portal/API/CLI if supported by the lab.
3. Compare the resolved request and policy result.
4. Submit the same request through two interfaces with the same idempotency key in a test environment.
5. Confirm no duplicate resources are created.
6. Compare error codes when using invalid input.

### Expected

You have a parity matrix and identify which interfaces are simply clients of the same contract and which interfaces still lack capabilities.

## 21. Step 14 — Versioning and schema evolution

Contracts evolve as the platform adds resource profiles, fields, or policies. Versioning must avoid breaking active clients.

### Compatibility rules

- Adding an optional field with a safe default is usually backward-compatible.
- Adding a new required field is usually breaking if older clients do not send it.
- Changing data types, enum semantics, or default behavior can be breaking.
- Removing a field or changing its meaning requires a deprecation period.
- Changing authorization/policies can alter behavior even if the schema stays unchanged.
- Responses should indicate the API/contract version and operation schema version.
- Clients should ignore unknown response fields if allowed by policy/SDK conventions.
- Servers should not silently ignore unknown request fields if the schema requires strict validation.

### Versioning strategy

You can use URL versions, media type versions, or separate schema versions. What matters is defining:

- Version support window.
- Deprecation notice and sunset date.
- Migration guide.
- Contract tests between client/server.
- Compatibility matrix.
- How to migrate in-flight operations when the server is upgraded.

### Deprecation example

The `backupProfileLegacy` field is marked deprecated with a sunset date and replacement `backupProfile`. During the transition period, the server may accept both, but must define precedence and clear warnings. It must never pick randomly when two fields conflict.

### Expected

You distinguish additive changes from breaking changes and have a plan to upgrade contracts without losing in-flight requests.

## 22. Step 15 — Audit, ownership, and traceability

Every request must link actor → request → decision → operation → provider resource → readiness result. If a single link is missing, the platform becomes difficult to investigate or hold accountable.

### Minimum audit record

- Request ID and operation ID.
- Correlation/trace ID.
- Actor subject and authenticated client.
- Team/service/environment scope.
- Request schema/API version.
- Request fingerprint or sanitized payload reference.
- Policy bundle version and rule outcomes.
- Approval ID/approver if applicable.
- Broker/provider operation reference.
- Resource ID and metadata.
- State transitions, timestamps, and failure reasons.
- Readiness evidence and final outcome.

### Ownership

- Requester: person/automation submitting the request.
- Service owner: accountable for the need and consumers.
- Resource owner: team/service owning the resource after creation.
- Platform capability owner: accountable for the API/broker.
- Policy owner: accountable for guardrails.
- Operator: handles stuck operations/partial failures.

### Audit security

- Do not record tokens, passwords, secret values, or private keys.
- Sanitize payloads before logging.
- Restrict who can view requests/operations of other teams.
- Protect audit logs from modification/deletion by requesters.
- Follow retention policies.
- Record both denied requests and successful operations.
- Correlation ID must not be used in place of authorization.

### Expected

You have a traceability diagram and clearly identify the owner of each failure domain.

## 23. Step 16 — Handle partial failures, cancellation, and compensation

Provisioning often involves multiple side effects: creating a database, network rule, role, secret binding, and catalog entry. One step failing does not mean all preceding steps automatically roll back cleanly.

### Partial failure example

The database was created, but network binding failed. The operation cannot report `CANCELLED` as if nothing happened. It needs to report `FAILED`/`RECONCILING`, list the created resources, and trigger a remediation/compensation operation.

### Compensation contract

- Each step records its provider operation ID and resource ID.
- Step retries must be idempotent.
- Compensation actions are predefined for each side effect.
- Do not delete resources if ownership/identity cannot be verified.
- If rollback is unsafe, keep the resource in a quarantined/needs-attention state and open a ticket.
- Operation responses expose partial resource metadata only according to permissions.
- Final status becomes terminal only after reconciliation/compensation meets conditions.

### Cancellation

- Cancel is only a request, not a guarantee that all side effects vanish.
- Before provisioning, cancellation is straightforward.
- While a provider operation is running, cancellation may not be supported.
- After a database is created, a separate deprovision workflow is needed.
- Response must state whether cancellation is accepted, rejected, or pending.
- Clearly note which resources remain after cancellation.

### Expected

You can describe the behavior when each provisioning step fails and distinguish cancel requests from deprovisioning.

## 24. Step 17 — Rate limits, abuse protection, and cost guardrails

Self-service does not mean unlimited requests. The contract must protect the API and shared resources.

### Controls

- Rate limits by subject/team/client.
- Concurrency limits for provisioning operations.
- Quotas by resource type/profile/environment.
- Maximum resource lifetime in the lab.
- Budget/cost thresholds and approval triggers.
- Anti-automation abuse and anomaly signals.
- Backpressure when providers/queues are overloaded.
- Pagination/filter limits for list operations.
- Request body size limits.
- Timeouts and retry budgets.

### Rate-limit response

When limits are exceeded, return 429, a stable error code, and `Retry-After`. Discourage continuous client retries. Use exponential backoff with jitter per client guidance.

### Cost visibility

The resolved request should show profile, size, estimated cost band if reliable pricing data exists, owner/cost center, and expiry. Do not provide estimated figures if the system lacks a suitable pricing source.

### Expected

You identify who is limited, along which resource dimensions, and what clients should do upon receiving 429 or a quota deny.

## 25. Step 18 — Design an OpenAPI outline

Below is an illustrative outline for a create endpoint and operation lookup. This is a reference contract document; complete schema/component/security definitions according to your API implementation.

~~~yaml
openapi: 3.1.0
info:
  title: IDP Database Self-Service API
  version: 1.0.0
paths:
  /v1/database-requests:
    post:
      operationId: createDatabaseRequest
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
              $ref: '#/components/schemas/DatabaseRequest'
      responses:
        '202':
          description: Request accepted as an asynchronous operation
        '400':
          description: Invalid request
        '401':
          description: Authentication required
        '403':
          description: Action or scope not permitted
        '409':
          description: Conflict or idempotency mismatch
        '422':
          description: Policy denied
        '429':
          description: Rate limit exceeded
  /v1/operations/{operationId}:
    get:
      operationId: getOperation
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: operationId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Current operation state
        '404':
          description: Operation not found in caller scope
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    DatabaseRequest:
      type: object
      additionalProperties: false
      required:
        - serviceRef
        - environment
        - resourceProfile
        - dataClassification
        - purpose
        - workloadIdentityRef
      properties:
        serviceRef:
          type: string
        environment:
          type: string
          enum: [development, staging]
        resourceProfile:
          type: string
          enum: [postgres-small]
        dataClassification:
          type: string
          enum: [public-test, internal-test]
        purpose:
          type: string
          minLength: 20
          maxLength: 300
        workloadIdentityRef:
          type: string
~~~

This OpenAPI outline does not yet fully describe response bodies, error schemas, server-derived context, policy outcomes, or the operation state machine. Add those to the complete contract.

### Expected

You have an OpenAPI outline consistent with the request schema, authentication, idempotency, and async operation model.

## 26. Step 19 — Create a resolved request and separate client input from server context

After validation, the server should create a resolved request snapshot. The snapshot records both sanitized original inputs and server-resolved/defaulted values so the broker executes consistently.

### Resolved request example

~~~yaml
requestId: req-lab-002
schemaVersion: v1
actor:
  subject: user-lab-014
  team: team-orders
  roles:
    - developer
service:
  ref: order-status-api
  owner: team-orders
  lifecycle: experimental
target:
  environment: development
  namespace: lab-team-orders
resource:
  type: managed-postgresql
  profile: postgres-small
  dataClassification: internal-test
  networkProfile: internal-only
  backupProfile: lab-default
identity:
  workloadIdentityRef: order-status-api-dev
policy:
  outcome: ALLOW
  bundleVersion: policy-lab-3
  evaluationId: eval-lab-002
limits:
  expiry: "2026-12-08T00:00:00Z"
  costCenter: training
~~~

The identities, owner, namespace, network profile, backup profile, policy outcome, and expiry in the example are illustrative data resolved by the server. Clients must not self-assert these values.

### Action items

1. Take the request body from the schema step.
2. Resolve actor/team/service from the identity provider and catalog.
3. Apply defaults from policy/catalog.
4. Compute quota availability from server-side usage.
5. Create a policy evaluation record.
6. Create an immutable snapshot for the operation.
7. Ensure the broker reads only the authorized snapshot.

### Expected

The resolved request can be replayed/audited and does not mutate if the client sends a different request body again. Every important value has an attributable source.

## 27. Step 20 — Run positive test and verify contract

Use a sandbox or mock provider. Do not create databases outside lab scope.

### Positive test

1. Caller authenticated with lab identity.
2. Caller belongs to the service's owner team.
3. Service exists and lifecycle permits provisioning.
4. Environment is `development`.
5. Resource profile is in the catalog and within quota.
6. Data classification matches the profile.
7. Workload identity belongs to the service/environment.
8. Purpose meets length requirements and contains no secrets.
9. Idempotency key is valid.
10. Policy outcome is `ALLOW`.
11. API returns 202 and an operation ID.
12. Operation transitions through valid states.
13. Provider resource exists.
14. Network/identity/secret binding is configured.
15. Readiness checks pass.
16. Operation transitions to `READY` and returns resource references.

### Expected final response

~~~json
{
  "operationId": "op-lab-002",
  "status": "READY",
  "resource": {
    "resourceId": "db-lab-002",
    "type": "managed-postgresql",
    "profile": "postgres-small",
    "endpointRef": "endpoint://lab/db-lab-002",
    "secretBindingId": "binding-lab-002"
  },
  "readiness": {
    "providerActive": true,
    "networkVerified": true,
    "identityVerified": true,
    "connectionTest": "PASSED",
    "policyFinalized": true
  },
  "completedAt": "2026-12-01T10:05:00Z",
  "correlationId": "corr-lab-002"
}
~~~

Endpoint/secret binding IDs here are simulated references, not credentials.

### Evidence 20

Save the request ID, operation ID, resolved request reference, policy evaluation ID, resource ID, and readiness report.

## 28. Step 21 — Run negative tests and check deny behavior

The goal is to prove the contract rejects safely when inputs or context are invalid. Use validate-only/mock mode; create no real side effects.

| Test | Input/context changed | Expected outcome |
| --- | --- | --- |
| Missing required field | Omit `serviceRef` | 400 INVALID_ARGUMENT |
| Unknown field | Add `requesterRole` | Schema reject |
| Invalid environment | `production` | 400/422 per contract; no operation |
| Invalid slug | Name with spaces/disallowed chars | 400 INVALID_ARGUMENT |
| Purpose too short | 3 characters | 400 INVALID_ARGUMENT |
| Unauthenticated | No token | 401 UNAUTHENTICATED |
| Wrong team | Caller does not own service | 403 FORBIDDEN |
| Wrong workload identity | Identity belongs to another service | 403/POLICY_DENIED |
| Profile unsupported | Profile not in catalog | 422 POLICY_DENIED |
| Quota exceeded | Profile exceeds quota | DENY or REVIEW per policy |
| Policy unavailable | Policy engine timeout | UNKNOWN; no provisioning |
| Duplicate idempotency | Same key, same body | Return existing operation |
| Key payload mismatch | Same key, different body | 409 IDEMPOTENCY_KEY_REUSED |
| Rate limit | Exceed limit | 429 + Retry-After |
| Provider timeout | Outcome unknown | RECONCILING; reconcile before retry |
| Readiness failed | Connection test fails | Not READY |
| Unauthorized operation read | Read another team's operation | 403/404 per anti-enumeration policy |
| Expired request | Expiry exceeds maximum | Reject or require fix |
| Secret in payload | Contains `password` field | Reject and do not log value |

### Verify side effects

For each negative case, verify:

- No unexpected new databases.
- No out-of-scope secret bindings or IAM grants.
- No provisioning operations if preflight denied.
- An audit record of the denial exists.
- Reason codes do not leak sensitive information.
- The client knows the remediation or next owner.

### Expected

All negative tests have deterministic results. No case turns `UNKNOWN` or `DENY` into `ALLOW` due to timeout/default.

## 29. Step 22 — Test idempotency, concurrency, and partial failure

Run these tests in a dedicated mock/sandbox.

### Idempotency tests

- Send two concurrent requests with the same key and same payload.
- Confirm only one logical operation/resource exists.
- Send the same key with a different payload and confirm conflict.
- Time out the client after submission, then retry with the same key.
- Retry after operation `FAILED` strictly per policy.

### Concurrency tests

- Two requests with different keys simultaneously consume the last unit of quota.
- Confirm quota reservation is atomic; do not provision over quota.
- Inspect operation queue and rate limits.
- Confirm rejected requests leave no orphaned reservations.

### Partial failure tests

Simulate the provider creating the database, followed by network binding failure:

1. Operation transitions to `FAILED` or `RECONCILING`, not `READY`.
2. Provider resource ID is recorded in the operation.
3. Reconciliation confirms the resource exists.
4. Compensation/deprovision is called if permitted by policy.
5. If cleanup is unsafe, create a needs-attention state/ticket.
6. Resource inventory reflects actual state.
7. Retry does not create a second database.

### Expected

You prove create requests are safe against timeouts, concurrency, and provider partial failures.

## 30. Step 23 — Verify readiness and operation terminal states

Reconcile operation status with actual evidence.

| Condition | Permitted status |
| --- | --- |
| Validating schema/identity | VALIDATING |
| Needs approval | AWAITING_APPROVAL |
| Provider creating database | PROVISIONING |
| Network/identity binding incomplete | CONFIGURING |
| Running connection test | VERIFYING |
| All readiness criteria pass | READY |
| Policy hard deny | DENIED |
| Provider/config error confirmed | FAILED |
| Provider outcome unknown | RECONCILING |
| Cancelled cleanly before side effects | CANCELLED |

### Hands-on exercise

1. Capture operation status at each stage.
2. Link state transitions to event/audit records.
3. Verify timestamps do not move backward and states do not skip approval.
4. Verify `READY` always has a readiness report.
5. Verify terminal states do not change automatically unless there is an explicit reconciliation/reopen event per contract.
6. Verify resource responses appear only when the caller is authorized to view them.

### Expected

Each state has clear semantics, events, and client actions. `READY` is always tied to evidence of the exact resource.

## 31. Step 24 — Write Given–When–Then acceptance tests

The following tests can be converted into automated contract tests.

**Given** a developer belongs to the owner team and sends a valid request, **when** schema, authorization, quota, and policy all pass, **then** the API returns 202 with a request ID/operation ID and only one provisioning operation is created.

**Given** a caller does not belong to the team owning the service, **when** the caller sends a create request, **then** the API returns `FORBIDDEN` and creates no resource or secret binding.

**Given** a client retries with the same idempotency key and payload, **when** the previous request was already received, **then** the API returns the existing operation without creating a second database.

**Given** the same idempotency key is used with a different payload, **when** the second request arrives, **then** the API returns conflict with a stable error code.

**Given** the policy engine is unavailable, **when** a request requires policy evaluation, **then** the outcome is `UNKNOWN`/`DEPENDENCY_UNAVAILABLE` and provisioning does not start.

**Given** the provider has created the database but network configuration fails, **when** the operation reconciles, **then** the resource is recorded, the operation does not report `READY`, and compensation/remediation is triggered.

**Given** the database is active but workload identity is not yet bound, **when** readiness checks run, **then** the operation remains `CONFIGURING`/`VERIFYING` or `FAILED` per policy, and does not return `READY`.

**Given** all readiness criteria are met and final policy passes, **when** the operation completes, **then** the response contains the resource reference, readiness evidence, and correlation ID, without secret values.

**Given** a request exceeds quota, **when** policy evaluates, **then** the operation is `DENY`/`REVIEW` per rule and no provider side effects occur before approval.

**Given** a requester attempts to send `requesterRole` or `approvedBy`, **when** strict schema validation runs, **then** the field is rejected and the server uses only verified identity/approvals.

## 32. Troubleshooting — diagnosing contract failures

| Symptom | Check | Resolution |
| --- | --- | --- |
| 400 INVALID_ARGUMENT | Field path, schema version, enum | Fix payload per schema |
| 401 UNAUTHENTICATED | Token expiry/audience/issuer | Sign in again via identity provider |
| 403 FORBIDDEN | Team/service ownership and action scope | Request proper membership/role |
| 404 operation | Operation ID and caller scope | Verify ID and read permissions |
| 409 idempotency mismatch | Key fingerprint and prior request | Use a new key for a new payload |
| 422 POLICY_DENIED | Rule ID and policy version | Remediate or follow approval process |
| 429 RATE_LIMITED | Retry-After and team limit | Back off, reduce concurrency |
| 503 dependency unavailable | Policy/provider/secret manager health | Wait for dependency recovery; do not bypass |
| Operation stuck | Last state transition, queue/provider events | Find capability owner; do not submit duplicates |
| RECONCILING for too long | Provider request ID/resource tags | Reconcile inventory before retrying |
| READY but app cannot connect | Network/identity/binding/readiness evidence | Check consumer identity and endpoint |
| Secret binding missing | Secret manager events and workload principal | Fix binding via platform workflow |
| Resource exceeds quota | Current usage and reservations | Clean up lab resources or request review |
| Duplicate resource | Idempotency store/provider tags | Stop retrying; reconcile and notify owner |
| Cancel does not delete resource | Operation side effects | Run separate deprovision workflow |
| Audit lacks correlation | Request/operation context propagation | Fix trace propagation and test |

### Triage rules

1. Start with the request ID, operation ID, and correlation ID.
2. Identify the last valid state.
3. Read the specific error code and stage.
4. Identify the failure domain: identity, schema, policy, broker, provider, or readiness.
5. Check resource inventory before retrying.
6. Do not directly modify provider resources if the platform owns the lifecycle.
7. Record the remediation and owner.

## 33. Lab evaluation rubric

Suggested total score: 100.

| Category | Points | Criteria |
| --- | ---: | --- |
| User story/outcome | 10 | Clear actor, resource, environment, and measurable criteria |
| Input schema | 15 | Accurate required/optional, constraints, defaults, and field sources |
| Identity/authorization | 15 | Authentication separated from authorization; clear action/scope matrix |
| Policy/quota/secrets | 15 | Server-side controls, least privilege, and secret boundary |
| Operation/error contract | 15 | Async lifecycle, idempotency, retries, and error codes |
| Readiness criteria | 10 | Observable evidence, no premature READY marking |
| Tests | 10 | Positive, negative, concurrency, partial failure |
| Audit/UX/parity | 10 | Traceability, reason codes, and interface parity |

### Mandatory requirements

The lab fails if:

- Clients can self-declare roles, approvals, or quotas.
- Secret values appear in requests/responses/logs.
- Callers outside the team can create resources for the service.
- Policy timeouts default to ALLOW.
- Retries can create duplicate databases.
- Operations return READY before identity/network/connectivity are verified.
- Cancel reports success while resources still exist unrecorded.
- Error responses expose credentials or other teams' resources.

### Completion levels

- **90–100:** Clear contract, positive/negative tests, and readiness evidence.
- **75–89:** Most of the contract is solid, missing some tests or audit fields.
- **60–74:** Basic schema and flow exist, but authorization/idempotency/readiness are unproven.
- **Below 60:** Need to rework input model and trust/permission boundaries.

## 34. Extension exercises and reflection questions

Perform only in a sandbox/mock environment.

### Exercise A — Extend to queues

Design a contract for creating a message queue. Define retention, throughput profile, producer/consumer identities, encryption, DLQ, and quota. Keep identity/policy/operation semantics consistent.

### Exercise B — Create a bucket request

Design a contract for creating an object storage bucket. Add data classification, public access prohibition, lifecycle/retention, encryption profile, and workload access binding. Write negative tests for public ACLs and cross-team access.

### Exercise C — Compare sync and async

Pick one fast-completing action and one long-running provisioning action. Decide when to use synchronous responses vs returning a 202 operation. State timeout, idempotency, and retry implications.

### Exercise D — Design version migration

Assume an old resource profile is deprecated. Write a deprecation notice, migration path, compatibility window, and tests ensuring in-flight operations do not break.

### Exercise E — Evaluate form UX

Have a new developer review the request form. Measure completion time, misunderstood fields, times help was needed, and ability to understand policy denials. Propose ways to reduce cognitive load without removing guardrails.

### Reflection questions

1. Which fields do developers actually need to enter and which can the platform resolve?
2. At which boundaries is authorization checked?
3. When the policy engine is unavailable, why must it not default to allow?
4. How are idempotency keys scoped and for how long are they retained?
5. How can a provider timeout create duplicate resources?
6. What proves a resource is `READY`?
7. How does a cancel request differ from deprovisioning?
8. Which error messages might leak another team's information?
9. Do the portal, API, and CLI use the exact same contract?
10. Which schema changes would be breaking for older clients?
11. Does the operation contain enough audit detail for support to find root causes?
12. How can developers understand denial reasons and next steps?

## 35. Self-service contract handoff checklist

- [ ] User story includes actor, need, resource, and outcome.
- [ ] Lab scope/environment/quota are defined.
- [ ] Fields classified by user input, identity, catalog, policy, provider, and secret.
- [ ] Schema specifies required/optional, types, enums, ranges, formats, and additional-field behavior.
- [ ] Defaults are defined, owned, and visible in the resolved request.
- [ ] Identity is sourced from verified tokens/providers.
- [ ] Authorization binds action, service, team, environment, and resource type.
- [ ] Deny-by-default applies when identity/context/policy cannot be verified.
- [ ] Quotas and policies are checked server-side prior to provisioning.
- [ ] Approvals cannot be self-declared in the request body.
- [ ] Secret values do not appear in requests/responses/logs.
- [ ] Workload identity bindings have least-privilege scope.
- [ ] API contract distinguishes requests from asynchronous operations.
- [ ] Idempotency key, fingerprint, and retention window are defined.
- [ ] Retry behavior includes backoff and provider reconciliation.
- [ ] Operation state machine has clear transitions/terminal states.
- [ ] Error contract includes stable code, field, remediation, and correlation ID.
- [ ] Readiness criteria include evidence from provider, network, identity, and connectivity.
- [ ] READY does not rely solely on provider create success.
- [ ] Portal/API/CLI/GitOps share consistent semantics.
- [ ] Versioning/deprecation has a compatibility window.
- [ ] Partial failures/cancellation/compensation are described.
- [ ] Rate limits, concurrency, and cost guardrails are defined.
- [ ] Audit records link actor, request, decision, operation, resource, and readiness.
- [ ] Positive/negative/concurrency/partial-failure tests have been executed.
- [ ] Handoff includes owner, support path, and known limitations.

### Handoff record

Summarize when transferring the contract to the implementation owner:

- API/schema version and link to the contract.
- Supported resource profiles and environments.
- Identity/authorization matrix and policy owner.
- Operation state machine, retry/idempotency rules.
- Readiness checklist and evidence sources.
- Error code catalog and support/escalation owner.
- Acceptance test results.
- Known limitations, unsupported capabilities, and follow-up owner.

Do not record secrets, access tokens, or raw provider credentials in the handoff.

## 36. Conclusion

The lab **"Designing a Self-Service Contract with Inputs, Permissions, and Readiness Criteria"** turns an apparently simple request — creating a database for a service — into an end-to-end verifiable contract. Developers only declare needs within their scope. The platform resolves identity, ownership, and defaults; validates the schema; authorizes actions/resources/environments; evaluates quotas and policies; and only then creates an operation for the provisioning broker to execute.

A good contract does not end at HTTP 202 or the provider returning create success. It defines idempotency so retries do not create duplicate resources, a state machine so clients know where the operation stands, error codes so developers fix the exact issue, and readiness criteria so `READY` is reported only when database, network, identity binding, connectivity, policy, and audit all pass. When partial failures occur, the contract must record side effects and specify compensation/reconciliation.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, identical semantics must hold across portal, API, CLI, and GitOps. Developers need to see which fields are required, which permissions are used, which profiles are permitted, why requests are denied, and who owns the next step. Platform teams need operable schemas/versions, policies, operations, audits, and readiness evidence.

**A good self-service contract clarifies inputs, bounds permissions, and defines readiness evidence.** When these three parts align, developers can self-serve within granted boundaries while the platform executes requests safely, repeatably, and traceably.
