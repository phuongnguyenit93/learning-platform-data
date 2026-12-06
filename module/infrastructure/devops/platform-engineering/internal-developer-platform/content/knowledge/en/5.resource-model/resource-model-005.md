# Designing Request Input, Output Results, and Error State Contracts

In an **Internal Developer Platform (IDP)**, developers can request service creation, database provisioning, queue setup, new version deployments, or teardown of temporary environments. Those actions are executed across multiple systems: service catalog, policy engine, workflow controller, CI/CD, Kubernetes, and cloud providers. Completion times can range from seconds to many minutes; one part of a request can succeed while another fails.

Therefore, a solid self-service API must specify three things **explicitly and verifiably**:

1. **Input contract:** what can users request, which fields are required, and which constraints must hold?
2. **Output contract:** has the system accepted the request, which logical entity was created, how is progress tracked, and when is the result actually usable?
3. **Error contract:** why was the request rejected or left incomplete, is the error retryable, and what should the user do next?

This lesson belongs to the **Resource Model** chapter within **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: designing an internal developer platform as a product so developers can create services, provision resources, and deploy along golden paths. Consistent contracts connect the **service catalog, templates, self-service APIs, guardrails, operations**, and **developer experience metrics**.

The APIs, field names, and code snippets below are **design examples for a hypothetical IDP**, not official APIs of Kubernetes, Backstage, Terraform, or any cloud provider.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the data needed when a developer requests a resource or deploys a component.
2. Distinguish **intent-declaring inputs** from provider implementation parameters.
3. Distinguish **synchronous HTTP responses** from **asynchronous operation outcomes**.
4. Design responses returning stable IDs, status details, tracking links, and safely consumable outputs.
5. Define **phases**, **conditions**, **reason codes**, and a **structured error model**.
6. Design retries/idempotency, concurrent updates, validation, authorization, and sensitive data controls.
7. Map provider errors to meaningful platform-product API errors without losing diagnostic visibility.
8. Construct contract test scenarios and metrics for measuring self-service ergonomics.

## 2. Running Scenario: Provisioning a Database for Booking

A rental product team owns **System** <code>rental-core</code>, **Service** <code>booking</code>, and **Component** <code>booking-api</code>. A developer wants to provision PostgreSQL in staging to test the API.

Request from the developer's perspective:

> “I need PostgreSQL compatible with version 16, minimum 20 GiB capacity, provisioned for the booking service in staging; booking-api should be allowed to use it. Let me know when the database and binding are ready.”

Behind the scenes, the platform may need to verify owner, access permissions, quotas, classification, region, service class, backups, networking, secret manager, cloud APIs, and connection checks. Developers do not need to supply every infrastructure parameter, yet they must **know whether their requirement is genuinely satisfied**.

Suppose the API only returns:

~~~json
{"success": true}
~~~

This response leaves unclear whether it means **valid input**, **queued**, **instance created**, or **ready to use**. If a permission-granting step fails, the developer will not know whether to retry and risks provisioning duplicate databases.

A stronger contract separates several distinct concepts:

| Concept | Meaning in the scenario | Managed by |
| --- | --- | --- |
| **Resource claim** | Declaration that “booking staging needs a database” | Created by developer, managed by registry |
| **Operation** | Single requested change execution with its own ID and progress | Self-service API/workflow |
| **Resource instance** | Actual database created by the provider | Controller/provider |
| **Binding** | Access permissions configured between workload and database instance | Platform controller |
| **Observed status** | Conditions verified from live systems | Controller/observation source |
| **Error record** | Reason execution cannot proceed or contract is unmet | Detecting component, normalized by API |

A claim can outlive a single operation. A claim can go through multiple operations—provisioning, expanding storage, upgrading versions, or decommissioning. Likewise, one operation may create auxiliary instances, while explicitly recording which entity is being tracked.

## 3. Setting Contract Boundaries Before Designing JSON

An API model can be split into four layers:

~~~mermaid
flowchart TD
    CLIENT["Developer / Portal / CI / Template"] --> API["Self-service API"]
    API --> VALID["Schema + Authorization + Policy"]
    VALID --> DESIRED["Resource Claim / Desired State"]
    DESIRED --> OP["Operation + Workflow"]
    OP --> ADAPTER["Provider Adapter / IaC / CI-CD"]
    ADAPTER --> ACTUAL["Resource Instance / Deployment"]
    ACTUAL --> OBS["Observed Status + Conditions"]
    OBS --> API
    API --> CLIENT
~~~

The **public contract** is what clients are permitted to rely on long term. **Internal contracts** cover details between the API, controllers, provider adapters, and operational systems. When cloud accounts or Kubernetes clusters change, a sound public contract avoids forcing every developer to rewrite templates as long as equivalent capabilities remain.

### 3.1. Separating User Decisions from Platform Decisions

| Data | Usually part of input contract | Usually part of implementation/status |
| --- | --- | --- |
| Target service and environment | Yes: <code>serviceRef</code>, <code>environmentRef</code> | Mapping to account, namespace, cluster |
| Capability type | Yes: PostgreSQL, queue, HTTP workload | Specific provider product name |
| Application-required version | Yes, if compatibility depends on it | Internal provider images/runtimes |
| Tier/class and minimums | Yes: <code>class</code>, <code>minStorageGiB</code> | Selected SKU, instance size, storage class |
| Data and consumers | Yes: classification and consumer refs | Specific IAM role, security group, secret path |
| Cost limits / TTL | Yes when supported by product | Placement decisions and quota checks |
| Provider external ID | Not required from developers | Included in observed status with proper authz |
| Progress and provisioning results | Never declared by developers | Updated by controllers from authoritative sources |

Certain constraints like region or engine type may **need** to live in intent when compliance or compatibility depends on them. There is no rule that “every technical field must be hidden”; the deciding factor is **who owns the choice and its impact on the application**.

### 3.2. Separating Three Questions the API Must Answer

- **Is the request accepted?** Results of validation, authentication, authorization, and admission policy.
- **How far along is execution?** Operation phase, pending work, retries, and reasons/conditions.
- **Is the capability ready?** Instance and binding status, runtime configuration meeting contract, and passing checks.

All three must be represented explicitly; never overload a single <code>success</code> flag for all of them.

## 4. Input Contract: Minimal Yet Semantically Complete

Example PostgreSQL provisioning request using a **hypothetical IDP schema**:

~~~http
POST /api/v1/resource-claims HTTP/1.1
Content-Type: application/json
Idempotency-Key: booking-db-staging-create-001
Authorization: Bearer <access-token>

{
  "apiVersion": "platform.example/v1",
  "kind": "DatabaseClaim",
  "metadata": {
    "tenant": "org-rental",
    "name": "booking-data-staging"
  },
  "spec": {
    "serviceRef": "service:org-rental/booking",
    "environmentRef": "environment:org-rental/staging",
    "engine": {
      "family": "postgresql",
      "majorVersion": "16"
    },
    "class": "standard",
    "capacity": {
      "minStorageGiB": 20
    },
    "data": {
      "classification": "internal"
    },
    "consumers": [
      "component:org-rental/booking-api"
    ],
    "deletionPolicy": "retain-until-approved"
  }
}
~~~

This is an illustrative payload. The token in the header is a placeholder only; never place real credentials in documentation or request logs.

### 4.1. Input Field Classification

| Category | Example fields | Validation needed |
| --- | --- | --- |
| **Identity and schema version** | <code>apiVersion</code>, <code>kind</code> | Supported values, interpretation rules |
| **Request scope** | <code>tenant</code>, <code>serviceRef</code>, <code>environmentRef</code> | Existence, caller permissions, scope consistency |
| **Logical name** | <code>metadata.name</code> | Syntax, length, uniqueness within scope |
| **Capability/compatibility** | Engine family and major version | Actually supported by providers/capabilities |
| **Product quality** | <code>class</code> | Class allowed in the environment |
| **Capacity** | <code>minStorageGiB</code> | Positive integer, quota/class bounds |
| **Data governance** | <code>classification</code>, <code>deletionPolicy</code> | Policy, retention, approval rules |
| **Relationships** | <code>consumers[]</code> | Valid components, same tenant, permitted bindings |
| **Retry safety** | <code>Idempotency-Key</code> | Scope, length, key/payload conflicts |

**Required fields** do not automatically mean “the user must type them manually”. The portal or template can populate <code>tenant</code> from auth context, suggest owner/serviceRef, and offer valid class choices. The server must still validate every value; UI-submitted data is no more trustworthy than script-submitted data.

### 4.2. Four Layers of Validation

1. **Syntax and schema:** valid JSON, data types, enums, lengths, minimums, array bounds.
2. **Semantics and references:** service/environment/component exist; engine/version are valid; consumers are in permitted scopes.
3. **Permissions and policy:** can the caller create a claim for this service; are classification, residency, retention, and quotas satisfied?
4. **Feasibility:** does at least one approved backend meet class, version, placement, and capacity; if availability fluctuates quickly, re-check at runtime.

Distinguish **requests invalid upfront** from **external conditions changing after acceptance**. For example, the same PostgreSQL 16 request may be schema-valid yet lack a supporting backend in an approved region; that is a capability error, not a JSON syntax error.

### 4.3. Defaults and Omitted Fields

Defaults are part of the contract, not invisible side decisions. For example, if a user omits <code>deletionPolicy</code> and the server applies <code>retain-until-approved</code>, the response should show the **effective spec** with the chosen value.

Publish clearly:

- Which fields have defaults and whether defaults depend on environment or class.
- Whether unknown fields are rejected or tolerated for forward compatibility.
- Whether <code>null</code>, omitted fields, and empty strings carry distinct meanings.
- Whether the server normalizes aliases, names, or list ordering.
- If a default changes across versions, whether existing resources get updated.

For fields affecting data or cost, safe defaults and transparency usually matter more than saving a single click.

## 5. Designing Machine-Checkable Schemas

Input schemas can be expressed in OpenAPI/JSON Schema and shared across the portal, SDKs, CI, and server validation. The simplified example below uses **JSON Schema Draft 2020-12** for structural validation:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DatabaseClaimCreate",
  "type": "object",
  "additionalProperties": false,
  "required": ["apiVersion", "kind", "metadata", "spec"],
  "properties": {
    "apiVersion": { "const": "platform.example/v1" },
    "kind": { "const": "DatabaseClaim" },
    "metadata": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name"],
      "properties": {
        "name": {
          "type": "string",
          "pattern": "^[a-z][a-z0-9-]{2,62}$"
        },
        "tenant": { "type": "string", "minLength": 1 }
      }
    },
    "spec": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "serviceRef",
        "environmentRef",
        "engine",
        "class",
        "capacity",
        "consumers"
      ],
      "properties": {
        "serviceRef": { "type": "string", "minLength": 1 },
        "environmentRef": { "type": "string", "minLength": 1 },
        "engine": {
          "type": "object",
          "required": ["family", "majorVersion"],
          "additionalProperties": false,
          "properties": {
            "family": { "const": "postgresql" },
            "majorVersion": { "type": "string", "pattern": "^[0-9]+$" }
          }
        },
        "class": {
          "type": "string",
          "enum": ["sandbox", "standard", "business-critical"]
        },
        "capacity": {
          "type": "object",
          "required": ["minStorageGiB"],
          "additionalProperties": false,
          "properties": {
            "minStorageGiB": { "type": "integer", "minimum": 1 }
          }
        },
        "consumers": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": { "type": "string", "minLength": 1 }
        },
        "data": {
          "type": "object",
          "properties": {
            "classification": {
              "type": "string",
              "enum": ["synthetic", "internal", "confidential"]
            }
          },
          "additionalProperties": false
        },
        "deletionPolicy": {
          "type": "string",
          "enum": ["delete-when-unused", "retain-until-approved"]
        }
      }
    }
  }
}
~~~

**Important limitation:** the JSON Schema above only checks **data shape**. It does not verify that <code>serviceRef</code> exists, the caller has permission, or the cloud has quota. Those belong to the registry, policy engine, capability discovery, and workflow. Furthermore, allowing <code>tenant</code> in the payload does not mean the server trusts caller-asserted tenants; it must validate against authenticated identity.

### 5.1. Keep Provider Details Out of the Schema

If developers cannot choose subnets, VPCs, or security groups, those fields should not appear in the public schema. You can expose **read-only status/diagnostics** to authorized operators, or a separate exception workflow.

A good schema describes “which capabilities can be requested,” while provider adapters decide “how to implement that capability at the chosen placement.”

## 6. Response Contract: Separating Acceptance from Final Outcome

Two execution patterns are common:

**Synchronous:** registering a simple catalog entity or updating metadata can finish in a short transaction. The server can return <code>201 Created</code> or <code>200 OK</code> with the updated entity.

**Asynchronous:** provisioning databases, creating cluster namespaces, releasing containers, updating DNS, or deleting data takes time. The server typically returns <code>202 Accepted</code> once the operation is recorded, allowing clients to track progress.

There is no single HTTP code for every endpoint; what matters is **consistent, published semantics**.

### 6.1. Example 202 Accepted

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-01JBOOKINGDB001
Retry-After: 5
X-Request-Id: req-7f2a

{
  "operationId": "op-01JBOOKINGDB001",
  "requestId": "req-7f2a",
  "resource": {
    "kind": "DatabaseClaim",
    "id": "claim-7f2a",
    "name": "booking-data-staging"
  },
  "phase": "Accepted",
  "createdAt": "2026-12-01T08:00:00Z",
  "links": {
    "operation": "/api/v1/operations/op-01JBOOKINGDB001",
    "resource": "/api/v1/resource-claims/claim-7f2a"
  }
}
~~~

This response only confirms the request was accepted and provides tracking links. <code>Location</code> points to the operation resource for polling; <code>Retry-After</code> suggests a polling interval, not a guaranteed completion estimate.

In this example, <code>claim-7f2a</code> is created as a **logical entity** on admission. The physical database need not exist yet when returning 202. If an alternative design mints the claim ID only after planning, the response must clarify how to retrieve that ID upon completion.

### 6.2. Operation Read Contract

~~~http
GET /api/v1/operations/op-01JBOOKINGDB001 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "operationId": "op-01JBOOKINGDB001",
  "type": "ProvisionDatabase",
  "targetRef": {
    "kind": "DatabaseClaim",
    "id": "claim-7f2a"
  },
  "phase": "Configuring",
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-01T08:03:00Z",
  "progress": {
    "step": "ConfigureConsumerBinding",
    "completedSteps": 3,
    "totalSteps": 4
  },
  "conditions": [
    {
      "type": "Provisioned",
      "status": "True",
      "reason": "ProviderConfirmed"
    },
    {
      "type": "ConsumerAccessReady",
      "status": "False",
      "reason": "BindingPending"
    }
  ],
  "result": null,
  "error": null
}
~~~

At this point, the provider has created the database, but the component's access permissions are not ready yet. **Never return Ready** just because the resource instance appeared.

If the endpoint exposes progress, step counts must carry clear meaning: <code>3/4</code> means workflow steps finished, not necessarily 75% of wall-clock time. Without reliable progress estimates, prefer showing the current step name and observation timestamp.

### 6.3. Completed Operation

~~~json
{
  "operationId": "op-01JBOOKINGDB001",
  "phase": "Succeeded",
  "targetRef": {
    "kind": "DatabaseClaim",
    "id": "claim-7f2a"
  },
  "finishedAt": "2026-12-01T08:06:00Z",
  "result": {
    "claimRef": "claim:org-rental/claim-7f2a",
    "resourceInstanceRef": "resource-instance:org-rental/ri-a125",
    "bindingRef": "binding:org-rental/bnd-91f0",
    "readiness": "Ready"
  },
  "error": null
}
~~~

Here <code>Succeeded</code> is the **terminal state of the operation**; <code>Ready</code> is the **usability state of the claim/resource** at verification time. Later on, the database might degrade or change state without flipping the historical provisioning operation back to <code>Failed</code>.

### 6.4. Distinguishing Four Types of Identifiers

| ID | Represents | When does it change? |
| --- | --- | --- |
| <code>requestId</code> | A single HTTP request/intake for tracing | Can differ on every request, including retries |
| <code>operationId</code> | A single recorded workflow change | Stable for the same action, returned via idempotency |
| <code>claimId</code> | Registered logical requirement | Kept across renames or backend moves while claim exists |
| <code>resourceInstanceId</code> | A specific physical resource allocation | New when an old instance is destroyed and recreated |

Never use a provider resource ID as the sole ID of a logical claim. When switching backends, the service still needs to look up the same requirement in the catalog while preserving instance history.

## 7. State Models: Operation, Claim, and Health Are Not the Same

Contracts should separate **request execution state** from **post-execution resource state**.

### 7.1. Operation Phase

A reference state machine for operations:

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Planning
    Planning --> Provisioning
    Provisioning --> Configuring
    Configuring --> Succeeded
    Planning --> Failed: Unsatisfiable constraints
    Provisioning --> Failed: Unrecoverable error
    Configuring --> Failed: Binding / verification failed
    Accepted --> Cancelling: Cancellable
    Planning --> Cancelling: Cancellable
    Provisioning --> Cancelling: If backend supports
    Cancelling --> Cancelled: Cancellation confirmed
    Cancelling --> Failed: Cancellation failed
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

This state machine illustrates a **baseline set of phases** without requiring every operation to traverse each one. Some systems include <code>WaitingForApproval</code>, <code>Retrying</code>, or <code>Compensating</code>. If used, explicitly define whether they are standalone phases or auxiliary conditions so clients never have to guess.

**Terminal operations** (such as <code>Succeeded</code>, <code>Failed</code>, <code>Cancelled</code>) mark the final outcome of one execution. To retry a terminal failure with a new workflow, create a **new operation with a new ID** or publish explicit retry semantics; never silently reuse a terminal operation for a different run.

### 7.2. Resource Claim Phase

A resource claim can maintain its own phases:

| Phase | Meaning |
| --- | --- |
| **Pending** | Declared, insufficient observations to conclude |
| **Provisioning** | Provisioning or configuring in progress |
| **Ready** | Contracted usability conditions verified |
| **Degraded** | Exists, but some operational conditions are no longer met |
| **Blocked** | Cannot proceed due to policy, quota, or dependency needing action |
| **Deleting** | Deprovisioning per lifecycle |
| **Deleted** | Deprovisioning completed per product definition |

A claim can become <code>Ready</code> right after its initial operation, then shift to <code>Degraded</code> if backups break or a network binding drifts. That **does not alter** the historical outcome of the succeeded operation.

### 7.3. Runtime Health Is Yet Another Layer

- **Logical lifecycle:** Service <code>booking</code> is <code>active</code>.
- **Operation:** Recent database provisioning <code>Succeeded</code>.
- **Claim status:** Database claim is currently <code>Ready</code>.
- **Runtime health:** Production booking API is returning <code>5xx</code> errors.

Four pieces of information answer four different questions. Merging everything into one <code>status</code> prevents the service catalog from accurately serving deployments, incidents, and lifecycle governance.

### 7.4. Conditions and Reasons

A single high-level phase rarely explains failures well. Return structured conditions alongside it:

~~~yaml
status:
  observedGeneration: 4
  phase: Degraded
  lastObservedAt: "2026-12-01T08:15:00Z"
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderResourceExists
    - type: BackupPolicySatisfied
      status: "False"
      reason: BackupConfigurationDrift
    - type: ConsumerAccessReady
      status: "True"
      reason: AccessBindingVerified
~~~

Values <code>True</code>, <code>False</code>, and <code>Unknown</code> separate **verified**, **unmet**, and **no evidence yet**. Depending on the schema, conditions can also carry <code>message</code>, <code>lastTransitionTime</code>, observation source, and incident links.

Only authoritative components may modify <code>status</code>. Clients declare <code>spec</code>; controllers/providers update observed fields. <code>observedGeneration</code> indicates whether status reflects the latest spec or an older request.

## 8. Error Contract: From HTTP Status to Remediation Actions

An answer like “500 Internal Server Error” fails to tell developers whether to edit a manifest, wait for quota, or contact the platform team. A structured error contract lets the **API**, **CLI**, **portal**, **SDK**, and **support** classify failures identically.

### 8.1. Sample Error Envelope

~~~json
{
  "error": {
    "code": "CAPABILITY_UNAVAILABLE",
    "message": "No approved backend supports PostgreSQL 16 in this staging scope.",
    "category": "capability",
    "retryable": false,
    "fieldErrors": [
      {
        "path": "spec.engine.majorVersion",
        "code": "UNSUPPORTED_VALUE",
        "message": "The requested version currently has no matching backend."
      }
    ],
    "nextActions": [
      {
        "action": "VIEW_SUPPORTED_CAPABILITIES",
        "label": "View supported engines and versions"
      },
      {
        "action": "REQUEST_EXCEPTION",
        "label": "Request an exception review"
      }
    ],
    "requestId": "req-7f2a",
    "operationId": null
  }
}
~~~

Each field serves a specific purpose:

- <code>code</code>: machine-readable identifier, stable across wording changes.
- <code>message</code>: concise human explanation.
- <code>category</code>: error group for aggregation and guidance.
- <code>retryable</code>: whether the server recommends retrying at this time; can pair with <code>retryAfterSeconds</code>.
- <code>fieldErrors</code>: pinpoints exact input fields to fix instead of forcing developers to parse a long string.
- <code>nextActions</code>: concrete suggestions such as viewing capabilities, reducing storage, requesting quota, or opening a runbook.
- <code>requestId</code>: identifier for tracing logs and audits; must never contain PII or secrets.

**Do not rely solely on HTTP status names to classify errors**. Two <code>422</code> errors may demand completely different actions: one caused by semantically invalid input, another by a backend unable to satisfy constraints. Clients should branch on published <code>code</code> values.

### 8.2. HTTP Status Mapping Table

| HTTP status | Typical scenario | What the developer should do |
| --- | --- | --- |
| **400 Bad Request** | Unparseable JSON, malformed headers | Fix request syntax |
| **401 Unauthorized** | Missing or invalid authentication credentials | Sign in / refresh valid credentials |
| **403 Forbidden** | Authenticated caller lacks permission for the action | Check permissions and request required approval |
| **404 Not Found** | Resource does not exist or hidden per policy | Check ref and permissions without guessing unauthorized info |
| **409 Conflict** | Duplicate slug, idempotency key mismatch, incompatible revision | Resolve conflict or fetch prior operation |
| **412 Precondition Failed** | <code>If-Match</code> header mismatches current ETag | Read latest state and reconsider update |
| **422 Unprocessable Content** | Valid syntax, but spec semantics/policies cannot be met | Adjust fields or choose another class/capability |
| **429 Too Many Requests** | Rate/request limit hit | Respect <code>Retry-After</code> and back off |
| **500 Internal Server Error** | Unclassified internal error | Reference requestId; escalate to support if persistent |
| **502 Bad Gateway** | Invalid response from upstream dependency | Back off / query operation; avoid creating duplicates |
| **503 Service Unavailable** | Platform or dependency temporarily unavailable | Retry controllably per guidance |
| **504 Gateway Timeout** | API gateway timed out waiting for upstream | Check operation or idempotency before resending |

This table is a **reference mapping**; an organization must standardize exact semantics per endpoint. For example, a policy block may use <code>403</code> when the caller lacks authority, or <code>422</code> when the caller is authorized yet violates a business constraint. Specific codes and remediation steps matter most.

### 8.3. Three Error Lifecycles

**Errors at intake:** invalid schema, unauthorized caller, bad ref, or disallowed class. The API returns 4xx and creates no provisioning operation. Audit logs record the denial without storing secrets.

**Errors after operation acceptance:** backend quota exhausted, provider timeout, database created without binding, expired approval. The initial HTTP intake succeeded; the operation moves to <code>Failed</code> or retrying with appropriate <code>error</code>/<code>conditions</code>.

**Operational errors after becoming Ready:** backup drift, network outage, degraded database. Update **resource health/conditions** and incidents without rewriting history on past succeeded operations.

Separating these prevents the portal from labeling runtime failures as “request validation failed” and prevents clients from treating a completed intake as an anonymous HTTP error.

## 9. Defining a Stable Error Code Catalog

An internal error catalog should document name, meaning, retryability, support owner, and remediation hints. For example:

| Error code | Category | Retry? | Remediation |
| --- | --- | --- | --- |
| <code>INVALID_SCHEMA</code> | Validation | No, if payload unchanged | Fix field type or missing required field |
| <code>UNKNOWN_SERVICE_REF</code> | Reference | No, until ref fixed | Select an existing, viewable service |
| <code>ENVIRONMENT_BINDING_DENIED</code> | Policy | No, until request/perms change | Do not bind staging to a production database |
| <code>CLASS_NOT_ALLOWED</code> | Policy | No | Choose an allowed class or request an exception |
| <code>CAPABILITY_UNAVAILABLE</code> | Capability | Usually no with same constraints | Choose a supported version/region/class |
| <code>QUOTA_EXCEEDED</code> | Capacity/policy | Conditional | Reduce capacity or request quota increase |
| <code>PROVIDER_RATE_LIMITED</code> | Transient | Yes | Back off per retry policy |
| <code>PROVIDER_TIMEOUT</code> | Unknown outcome | Controlled | Inspect instance/operation before retrying |
| <code>BINDING_FAILED</code> | Provisioning | Depends on cause | Check IAM/network, consult runbook |
| <code>RESOURCE_HAS_ACTIVE_CONSUMERS</code> | Lifecycle | No, until dependencies handled | Remove bindings or migrate consumers |
| <code>STALE_RESOURCE_VERSION</code> | Concurrency | Yes, after re-reading | Fetch latest ETag and apply compatible change |
| <code>INTERNAL_ERROR</code> | Platform | Depends on classification | Use requestId to investigate |

Never assume every transient error is safe to retry blindly. On a provider timeout, it is **uncertain** whether the provider created the resource. The platform must verify via operation ID/external resource ID or run idempotent reconciliation.

### 9.1. Normalizing Adapter Errors

Cloud providers emit diverse errors: raw codes, verbose messages, internal endpoints, regions, identities, or sensitive details. Adapters should translate those into meaningful platform codes while keeping **diagnostic details** in permission-scoped logs/traces.

Example:

~~~text
Provider returns: Throttling / TooManyRequests
       ↓
Adapter: PROVIDER_RATE_LIMITED, retryable=true
       ↓
Operation: phase=Provisioning, condition=RetryScheduled
       ↓
Portal: "The platform is retrying on schedule; you do not need to submit a new request."
~~~

Conversely, an upstream <code>AccessDenied</code> from a provider may stem from a **misconfigured adapter role**, not missing developer permissions. Never pass <code>403 Forbidden</code> directly to a developer simply because upstream returned 403; separate caller permissions from internal platform faults.

## 10. Idempotency: Retried Requests Must Never Create Duplicate Resources

Suppose a client sends a database creation request, the server accepts and stores the operation, and the HTTP connection drops before the response arrives. The client **does not know** whether the request was accepted.

Resending the identical payload without protection can produce:

- Two claims for a single logical requirement.
- Two database instances and two bills.
- Two bindings pointing to different instances.
- Catalog state that is difficult to reconcile.

### 10.1. The Idempotency-Key Contract

A solid convention:

1. Clients send a unique <code>Idempotency-Key</code> representing **the intent to perform one operation**.
2. The server scopes the key by published tenant, caller, or resource/action rules, storing a fingerprint of the normalized request.
3. **Same key + same payload** within the key retention window returns the same operation or equivalent result.
4. **Same key + different payload** is rejected with a specific conflict error.
5. Once keys expire, the server still relies on unique constraints/reconciliation to prevent duplicate logical records.
6. Workers/adapters use dedicated operation IDs or tokens to prevent duplicate provider resources on internal retries.

Example client retry:

~~~http
POST /api/v1/resource-claims HTTP/1.1
Idempotency-Key: booking-db-staging-create-001
Content-Type: application/json

{ "...": "same request sent previously" }
~~~

The server returns operation <code>op-01JBOOKINGDB001</code> or the matching resource result per contract. The abbreviated body only illustrates retry mechanics; real payloads must preserve exact schema and original content.

### 10.2. Operation ID Differs from Request ID

A retried HTTP request can receive a new <code>requestId</code> for tracing while resolving to the **same operation ID** when idempotency matches. Systems should never conflate these two IDs or treat <code>requestId</code> as a long-lived task identifier.

### 10.3. When Provider Outcomes Are Uncertain

If a provider times out mid-operation:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Store as Operation Store
    participant Ctrl as Controller
    participant Prov as Provider
    Dev->>API: Create claim + idempotency key
    API->>Store: Persist claim and operation
    API-->>Dev: 202 Accepted
    Ctrl->>Prov: Create database with operationId
    Prov--xCtrl: Timeout, outcome uncertain
    Ctrl->>Prov: Lookup by tag/operationId/external ID
    Prov-->>Ctrl: Database already exists
    Ctrl->>Store: Link instance, continue binding
    Dev->>API: Retry with same key
    API->>Store: Read existing operation
    API-->>Dev: Return same operationId + current status
~~~

The key principle is **reconcile before recreating**. A cloud <code>create</code> call may not be natively idempotent. Adapters need provider-supported tokens, external IDs/labels, inventory checks, and internal transactions to reduce duplicate-provisioning risk.

## 11. Conditional Updates and Concurrency Control

Self-service APIs do more than create; developers also increase storage, add consumers, or change deletion policies. Two users updating concurrently can overwrite each other.

API pattern:

~~~http
GET /api/v1/resource-claims/claim-7f2a HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
ETag: "claim-generation-4"
Content-Type: application/json

{
  "id": "claim-7f2a",
  "metadata": {
    "generation": 4
  },
  "spec": {
    "capacity": { "minStorageGiB": 20 },
    "deletionPolicy": "retain-until-approved"
  },
  "status": {
    "observedGeneration": 4,
    "phase": "Ready"
  }
}
~~~

The client then updates:

~~~http
PATCH /api/v1/resource-claims/claim-7f2a HTTP/1.1
If-Match: "claim-generation-4"
Content-Type: application/json

{
  "spec": {
    "capacity": { "minStorageGiB": 40 }
  }
}
~~~

If the current generation has changed, the server returns <code>412 Precondition Failed</code> with <code>STALE_RESOURCE_VERSION</code> rather than silently overwriting. The server must also define PATCH semantics—merge patch, JSON Patch, or full replacement; the snippet above follows a custom convention and **does not automatically match every PATCH standard**.

Updating the desired spec does not mean the instance has finished resizing. The API can return a separate update operation for the client to track until <code>observedGeneration</code> catches up.

### 11.1. Changes Requiring Plans, Not Just PATCH

- Changing engine family or major version.
- Changing data residency region.
- Downgrading class from business-critical to sandbox.
- Modifying production data retention/deletion policies.
- Migrating a resource to a new backend.
- Adding consumers outside the original service/tenant scope.

These changes may require migrations, backups, change windows, approvals, and rollback plans. Contracts should expose **preview/plan** steps and required approvers so users do not assume editing JSON is always instantaneous.

## 12. Deletion Contract: Safety Across Relationships and Data

A developer wants to delete a staging database. The system must check: does it still have consumers, data retention rules, or shared usage?

Never expose a raw <code>DELETE /instances/{providerId}</code> that destroys immediately. The recommended contract targets the **logical claim** with permission and dependency checks.

### 12.1. Example Deprovision Request

~~~http
POST /api/v1/resource-claims/claim-7f2a:deprovision HTTP/1.1
Content-Type: application/json
Idempotency-Key: deprovision-booking-db-staging-001

{
  "reason": "Staging testing completed",
  "retainSnapshot": true
}
~~~

This is a **custom-designed API route**; the <code>:</code> in the path is optional. You can use <code>DELETE</code> if semantics fit. What matters is that deprovisioning has validation and dedicated state tracking.

### 12.2. Error Contract When Consumers Remain

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": {
    "code": "RESOURCE_HAS_ACTIVE_CONSUMERS",
    "category": "lifecycle",
    "message": "Cannot deprovision database while workloads are still using it.",
    "retryable": false,
    "details": {
      "activeBindingCount": 2
    },
    "nextActions": [
      {
        "action": "REVIEW_BINDINGS",
        "label": "Review bindings to remove or migrate"
      }
    ],
    "requestId": "req-delete-01"
  }
}
~~~

Only return specific consumer details if the caller is authorized to view them. Never enumerate another tenant's workloads just to explain a conflict.

If conditions pass, return <code>202 Accepted</code> with a **deprovision operation**. Even after acceptance, the instance may remain in <code>Deleting</code> until provider confirmation; backups/retention may outlive workload lifecycles.

### 12.3. Avoid Indiscriminate Cascade Deletes

For instance, a queue may serve both booking and notification; a database may hold data governed by retention policies. Deleting a Service entity from the catalog must not automatically wipe all provider resources. Checking **reverse dependencies**, owners, data classification, and policies belongs inside the contract—not as manual cleanup after an outage.

## 13. Security in Requests, Responses, and Errors

A convenient contract becomes risky if it leaks unauthorized data. Apply these principles consistently:

1. **Authentication:** identify the caller; distinguish human users, CI pipelines, and controllers.
2. **Authorization:** enforce permissions on service, environment, resource, and action; never infer access from knowing an ID.
3. **Tenant isolation:** resolve all refs and lookups within authorized boundaries, including idempotency stores and operation lookups.
4. **Never return secrets in status:** return secret references or access methods authorized via a proper secret manager.
5. **Filter errors:** prevent raw provider errors from leaking credentials, sensitive account IDs, private network details, or other tenants' data.
6. **Audit:** log who requested what, target entity, policy decision, operation ID, and timestamp; redact sensitive payloads.
7. **Rate limiting and abuse protection:** safeguard endpoints that create costly resources.
8. **Least privilege:** controllers/adapters run with minimal required backend permissions.

### 13.1. 404 or 403 When Callers Lack View Permissions?

Both can be valid depending on information disclosure policies. A tenant should generally not discover whether a service ID in another tenant exists; returning <code>404</code> uniformly hides existence. However, for resources the caller can read but cannot deploy to, <code>403</code> with a clear error code is more helpful.

Keep this behavior consistent between the API and portal while preserving detailed internal audit logs for support investigations.

### 13.2. Data That Must Never Appear in Public Responses

Never return database passwords, signing keys, raw cloud credentials, deployment tokens, full provider requests containing secrets, or irrelevant internal infrastructure metadata. Endpoints/addresses or binding references can be returned to authorized callers, while credentials flow via secret managers or workload identity.

## 14. Observing State and Reconciliation

Self-service APIs can accept requests cleanly, yet backends continue changing afterward. Reliable status requires **reconciliation**:

~~~mermaid
flowchart TD
    DES["Desired spec + generation"] --> CTRL["Controller / Reconciler"]
    CTRL --> BACK["Provider / Runtime"]
    BACK --> OBS["Observed instance, health, binding"]
    OBS --> COMP{"Matches current contract?"}
    COMP -->|"Yes"| READY["Ready + observedGeneration"]
    COMP -->|"Not yet"| RETRY{"Safe to auto-remediate?"}
    RETRY -->|"Yes"| PLAN["Reconcile with backoff"]
    PLAN --> CTRL
    RETRY -->|"No"| COND["Blocked / Degraded + reason"]
    READY --> VIEW["Catalog / API / Portal"]
    COND --> VIEW
~~~

Minimum fields to consider for status:

| Field | Purpose |
| --- | --- |
| <code>phase</code> | High-level summary of overall state |
| <code>conditions[]</code> | Detailed breakdown of met/unmet/unknown conditions |
| <code>observedGeneration</code> | Which spec version the status reflects |
| <code>lastObservedAt</code> | Whether the observation data is fresh |
| <code>resourceInstanceRef</code> | Traceability to the concrete instance if created |
| <code>bindingRefs[]</code> | Which workloads have authorized, verified access |
| <code>reasonCode</code> | Machine-readable error classification |
| <code>source</code> | Which controller/provider confirmed the state |
| <code>links</code> | Permission-scoped dashboards, logs, runbooks |

The **consistency model** is also part of the contract. Responses may reflect the latest snapshot synced into the catalog rather than instantaneous provider truth. Document when data should be treated as stale or lacking sufficient evidence.

### 14.1. Ready Is a Verifiable Commitment

For a DatabaseClaim, the Ready definition may require:

- An instance exists and has reached the necessary provider state.
- Actual engine/version and class satisfy the contract.
- Required backup/network/security settings are verified.
- Authorized consumers have bindings and matching secret/workload identities.
- Platform connection/integration checks pass, if guaranteed by the class.

If the provider API merely reports <code>available</code> while clients still fail to connect because IAM has not propagated, the claim must not be marked Ready under a full usability contract.

## 15. Shared Contract Across Templates, Portal, CLI, and CI/CD

Different access channels must share the **same semantics**, regardless of interface.

**Portal:** generates forms from schemas, uses capability APIs to filter classes, validates fields early, and displays operations and remediation paths.

**CLI:** submits manifests to the same endpoints, prints <code>operationId</code>, and supports <code>--wait</code> per contract without assuming every request finishes within a fixed timeout.

**Templates:** generate consistent serviceRef, owner, environment, and resource intents; avoid hardcoding provider settings into repositories when the platform manages them.

**CI/CD:** authenticates with pipeline identity, scoped permissions, scoped idempotency keys, and proceeds to dependent steps only after readiness is verified. CI must never infer “202 means Ready”.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant CLI as Portal / CLI
    participant API as Self-service API
    participant Store as Operation Store
    participant Ctrl as Platform Controller
    Dev->>CLI: Request staging PostgreSQL
    CLI->>API: POST DatabaseClaim
    API->>Store: Save claim/operation
    API-->>CLI: 202 + operationId
    CLI-->>Dev: Accepted, provisioning
    Ctrl->>Store: Update phase/conditions
    CLI->>API: GET /operations/{operationId}
    API-->>CLI: Configuring
    Ctrl->>Store: Succeeded + Ready
    CLI->>API: GET /operations/{operationId}
    API-->>CLI: Result + resource/binding refs
    CLI-->>Dev: Database ready to use
~~~

If callbacks/webhooks are supported, publish event authentication, duplicate delivery handling, out-of-order events, and fallback operation polling. Polling remains an essential safety net if webhooks drop.

## 16. Versioning and Compatibility

The API is an **internal product with long-lived clients**. Renaming fields or changing error semantics can break templates, CI scripts, and SDKs.

### 16.1. Elements That Must Be Treated as Contract

- Paths, HTTP methods, status codes, and key headers.
- Request/response schemas, defaults, enums, and <code>null</code> handling.
- Meanings of phases, conditions, and terminal states.
- Error codes and <code>retryable</code>, <code>fieldErrors</code> fields.
- Idempotency, concurrency, and operation retention rules.
- Permission scopes, ref resolution, and tenant boundaries.
- Readiness guarantees per product class.
- Policy/placement capabilities and limits.

Never silently change <code>class=standard</code> to meaningfully different behavior without versioning, migrations, or clear announcements. Conversely, upgrading a backend provider **does not require** bumping the API major version if developer-facing guarantees remain intact.

### 16.2. Schema Evolution Strategy

1. Maintain explicit versions, e.g., <code>platform.example/v1</code>.
2. When adding fields with defaults, evaluate whether legacy client semantics change.
3. When adding new phase/error enum values, clients should handle unknown values per published fallback rules.
4. Avoid abruptly removing active fields; measure usage first.
5. Provide migrations/conversions and overlapping support windows for breaking changes.
6. Run **contract tests** across portal, CLI, SDK, and adapters—especially covering errors and retries.

### 16.3. Error Codes Are More Stable Than Error Messages

Clients should never match localized strings like “Database is not ready” to decide whether to retry. Wording tweaks or localization will break scripts. Branch on <code>error.code</code> and standardized flags/statuses instead.

## 17. Contract Test Suite Scenarios

High-value checks before opening self-service APIs to product teams:

| Scenario | Expected result |
| --- | --- |
| Malformed JSON | 400 + clear code, no operation created |
| Missing <code>spec.environmentRef</code> | 422 or published validation code + field error |
| ServiceRef exists, caller lacks access | 403/404 per policy, no unauthorized info leaked |
| Duplicate slug in scope | 409 with reason and remediation guidance |
| Valid engine/version, no matching backend | Capability error with code and valid alternatives |
| Quota exhausted before intake | Quota error, no instance created |
| Quota exhausted after Accepted | Operation reports error/blocked/retry, never fake success |
| Same idempotency key and payload | Returns same operation or result per contract |
| Same key, different payload | 409, no second operation created |
| Provider timeout after create | Reconciles before retrying, prevents duplicate instances |
| Database instance exists, binding fails | Operation not Succeeded, claim not Ready |
| Two callers PATCH same generation | One succeeds; stale update gets 412 |
| Claim Ready, health later degrades | Claim shifts to Degraded; historical Succeeded operation stays unchanged |
| Request to delete instance with consumers | 409 + reason, no deprovisioning |
| RequestId or error message contains secrets | Sensitive values never logged or returned |
| Query operation belonging to another tenant | Denied per policy, no progress/resource leakage |
| New schema version adds unknown enum | Client handles fallback per contract without crashing |

Organize testing into **consumer-driven contract tests**, controller/adapter tests, staging integration tests, and end-to-end golden path journeys. For multi-provider backends, run conformance tests proving all providers meet baseline contract guarantees.

## 18. Measuring Contract Quality Through Developer Experience

If a contract looks pristine on paper yet developers still ask the platform team “what does this error mean?”, the model falls short as an internal product.

| Metric | Reference measurement | Meaning |
| --- | --- | --- |
| **First-time request success** | % of valid requests requiring no repeated edits | Clarity and usability of the contract |
| **Time to usable resource** | From Accepted to claim genuinely Ready | Actual self-service speed |
| **Operation failure transparency** | % of failed operations with code, remediation, and correlation ID | Diagnostic quality |
| **Self-service recovery rate** | % of errors resolved by developers without filing tickets | Error UX effectiveness |
| **Duplicate provisioning rate** | Duplicate resources caused by retries/workflows | Idempotency/reconciliation quality |
| **Unknown-status rate** | % of operations lacking progress/conditions past threshold | Observability quality |
| **Support escalations per 100 requests** | Requests requiring platform team assistance | Operational and developer burden |
| **Policy-block clarity** | % of policy blocks with clear field and reason | Friction along golden paths |
| **Contract compatibility incidents** | Client failures after API/schema updates | Versioning quality |
| **Developer satisfaction** | Survey feedback right after create/provision/deploy | Real user perception |

Evaluate quantitative metrics alongside qualitative feedback. High request success rates can mask developers abandoning forms halfway; measure the entire journey from start until the resource is actually usable.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning <code>success: true</code> on enqueue | Developers use unready resources | Separate Accepted from Ready |
| Sharing one <code>status</code> across service, operation, resource | Loses lifecycle and operational meaning | Separate state machines per layer |
| Returning raw cloud errors to clients | Internal leaks, confusing errors | Error catalog and adapter mapping |
| Undocumented validation/defaults | Portal diverges from templates, unpredictable behavior | Explicit schemas, versions, defaults |
| Letting clients pick VPC/subnet on all requests | High cognitive load, provider lock-in | Intent contracts and policy/placement |
| Returning 202 with no operation URL | Developers cannot track progress | Stable IDs and status endpoints |
| Using HTTP 500 for everything | Clients cannot tell if fixable or retryable | Structured codes, retryable/nextActions |
| Retrying create without idempotency | Duplicate resources created | Idempotency keys and reconciliation |
| Treating provider timeouts as definitive failure | Retries create duplicates | Check external IDs and operations |
| Ignoring generation on updates | Concurrent edits overwrite each other | ETag/If-Match/optimistic concurrency |
| Letting clients self-write Ready | Catalog drifts from infrastructure | Controllers own observed status |
| Deprovisioning without checking bindings/retention | Breaks active services or loses data | Dependency checks and policies |
| Keeping operations indefinitely with no retention | Storage bloat, ungoverned audit logs | Publish retention and store minimal evidence |
| Frequently changing error codes | String-dependent SDKs/CI break | Versioning and conformance tests |

## 20. Practice: Designing API Contracts for a Database and Deployment

**Context:** team-rentals owns service <code>booking</code> and component <code>booking-api</code>. The platform lets them create a staging database, grant bindings, and deploy containers from templates. Database provisioning uses a managed provider; creation takes time, and providers occasionally time out or run out of quota.

### 20.1. Tasks

1. Write a minimal **request schema** for <code>DatabaseClaim</code> covering serviceRef, environmentRef, engine/version, class, capacity, classification, and consumers.
2. Classify which fields belong to **intent** and which are managed by **adapters/providers**.
3. Design a **202 Accepted** response with <code>operationId</code>, <code>claimId</code>, and tracking links.
4. Define separate **operation phases** and **claim phases**; specify when Ready is reached.
5. Write error envelopes for three cases: unauthorized ref, quota exceeded, and provider timeout.
6. Describe retry rules with the same idempotency key; how should a second request with a different payload be handled?
7. Design a capacity-update API using ETag or generation; show the response on a stale version.
8. Outline mandatory checks before deprovisioning a database with one active binding.
9. Define the condition ensuring CI deploys booking-api only once the database claim/binding is Ready.
10. Pick three metrics to evaluate whether the self-service API reduces lead time and support load.

### 20.2. Reference Approach

**Input:** select class <code>standard</code>, PostgreSQL 16, 20 GiB, booking staging, internal classification, and consumer booking-api. Disallow arbitrary cloud account/subnet submission in standard flows.

**Accepted response:** return <code>202</code> with <code>claimId=claim-7f2a</code>, <code>operationId=op-01JBOOKINGDB001</code>, <code>Location</code> pointing to the operation resource, and an appropriate <code>Retry-After</code>.

**Readiness:** report Ready only after provider instance confirmation, contract compliance, and applied/verified consumer bindings.

**Errors:** <code>RESOURCE_ACCESS_DENIED</code> for permissions; <code>QUOTA_EXCEEDED</code> for limits; <code>PROVIDER_TIMEOUT</code> for uncertain upstream outcome. Timeouts occurring after Accepted appear on the operation, with reconciliation before retry.

**Idempotency:** same key + same payload returns the same operation; same key with different payload returns 409; adapters protect creation via external IDs/tags to prevent duplicates.

**Concurrency:** update desired spec with <code>If-Match</code>; generation mismatch returns 412. Once an update is accepted, controllers still track observedGeneration and live status.

**Deprovision:** check owner, tenant, retention, permissions, and all bindings; block while consumers exist or start a policy-compliant migration workflow.

**CI/CD:** pipelines poll the claim status or completed operation and verify readiness before continuing—never infer readiness from HTTP 202.

**Metrics:** time to usable resource, self-service recovery rate, and duplicate provisioning rate make a strong initial trio.

### 20.3. Self-Check Questions

**Question 1.** An API returns <code>202 Accepted</code>. Can you conclude the database is ready to use?  
**Hint:** No. The request is recorded, and you must track the operation and readiness status.

**Question 2.** An operation <code>Succeeded</code> yesterday; today the database is Degraded. Should you change the operation to Failed?  
**Hint:** No. Operations are historical records of a single change; current health belongs on the claim/resource.

**Question 3.** The API receives a valid request, yet the provider does not support the requested major version. Is this a JSON error or a capability error?  
**Hint:** A capability/semantic error, warranting a clear code and remediation options.

**Question 4.** A client retries after a timeout without knowing whether the database was created. What is the safe approach?  
**Hint:** Reuse the same idempotency key, query the operation/external resource, and reconcile before creating again.

**Question 5.** A staging component wants to connect to the production database. Is knowing a valid database ID enough?  
**Hint:** No. Tenant, environment, permissions, data policies, and bindings must all be checked.

**Question 6.** Why should you not expose a provider's raw “AccessDenied” message as a public error code?  
**Hint:** It might stem from an internal adapter role misconfiguration; clients need properly categorized platform errors without leaking internal details.

**Question 7.** Why is <code>observedGeneration</code> needed?  
**Hint:** To know whether observed status reflects the latest desired spec or an earlier version.

**Question 8.** Is having <code>resourceInstanceRef</code> in status enough to report Ready?  
**Hint:** Not yet. The contract may also require backups, IAM, networking, bindings, and connection checks.

**Question 9.** If <code>If-Match</code> does not match, should the server silently accept the new update?  
**Hint:** No. Return a precondition failure so the client re-reads first and avoids lost updates.

**Question 10.** How do error messages and error codes differ?  
**Hint:** Messages help humans understand and may be localized; codes drive automated software decisions and must stay stable.

## 21. Key Takeaways

A **trustworthy self-service contract** clearly specifies **what users request**, **how the platform responds**, **observable states**, and **error handling**. It must tie together stable IDs for claims/operations/instances, relationships across services, components, environments, and resources, permission/capability/quota policies, and readiness verified by controllers and providers.

When request schemas are explicit, responses separate **Accepted** from **Ready**, error codes provide remediation paths, retries are idempotent, and state is reconcilable, developers can create services, provision resources, and deploy along golden paths without guessing provider behaviors. This forms the foundation for a cohesive **service catalog, templates, self-service APIs, and operations**, while delivering meaningful telemetry to continuously improve developer experience.
