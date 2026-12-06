# Describing a Self-Service Action by Conditions, Inputs, and Results

In an **Internal Developer Platform (IDP)**, developers often want to perform a specific task: create a new service, provision a database, spin up a test environment, or deploy a release. If every task requires opening a ticket and coordinating manually with the infrastructure team, wait times increase and each team may end up doing things differently. An IDP solves this with a **self-service action**: an operation with a clear contract, invoked from a portal, CLI, or API, and executed through a standardized path (*golden path*).

The **Request Workflows** chapter focuses on a core question: **who is allowed to request which action, what information must be provided, and how do we know whether the result succeeded or failed?** Clearly describing the three parts—**conditions, inputs, and results**—helps users know upfront what they will get, while enabling the platform team to automate, govern, and operate requests consistently.

## 1. Treating a Self-Service Action as a Contract

A self-service action is not just a "Create" button in a UI or a script running in the background. It is a **contract between the requester and the platform**, comprising:

| Component | Question to Answer | Example: Provisioning PostgreSQL |
|---|---|---|
| Identifier and owner | What is this action, which version, and who maintains it? | `database.postgresql.create`, v1, Platform Team |
| Requester | Who has permission to initiate it? | Authorized member of the service in the catalog |
| Pre-execution conditions | When is a request valid and executable? | Service exists, environment is valid, resource quota is available |
| Inputs | What must the user select or declare? | Service ID, environment, resource name, size plan |
| Policies and approvals | Which rules must be followed? | Large size on staging requires approval from an authorized approver |
| Execution mode | Does the work run synchronously or asynchronously, and who handles it? | Workflow provisions the DB and registers the resource, running asynchronously |
| Success results | What evidence proves the goal was achieved? | Ready DB, connection reference, owner, and catalog record |
| Failure results | How does the user know why it failed and what to do next? | Error code, failed step, retryability, or support escalation |
| Lifecycle | How is it tracked, cancelled, cleaned up, and audited? | Request ID, status, audit log, expiration policy |

An action may appear across multiple channels, but **the same contract and the same execution rules** must apply to the portal, CLI, and API. The UI only assists with input entry; the backend must still validate permissions and policies.

Actions are linked to the **service catalog** to know the service, owner, and related resources; to **templates** to use standardized configurations; to the **self-service API** to receive requests; and to **policies/guardrails** to prevent invalid choices. As a result, the IDP operates like an internal product with a predictable experience.

## 2. Describing Conditions: When Is Execution Allowed?

"Conditions" are not a generic list of errors. Three verification layers must be distinguished:

1. **Identity and permission conditions:** the caller is authenticated, has permissions for the target service or environment, and does not exceed their authorized scope.
2. **Business and infrastructure conditions:** the service exists in the catalog, the environment is supported, resource quota is available, dependencies are ready, and the resource name does not collide.
3. **Policy conditions:** the configuration meets security, cost, data partitioning, and approval workflow requirements. For example, a small configuration in `dev` is provisioned automatically, while a large configuration in `staging` requires approval.

Conditions must be described as verifiable rules rather than vague statements such as "appropriate user" or "sufficient resources." A good description specifies the **subject**, **check**, **data source**, **evaluation timing**, and **message when unmet**.

| Condition Code | Illustrative Rule | Where Verified | If Unmet |
|---|---|---|---|
| `SERVICE_EXISTS` | `serviceId` is an active service | Service catalog | Ask user to select or register a service |
| `OWNERSHIP_VERIFIED` | Caller has permission to create resources for the service | IAM and ownership records | Return permission denied without leaking sensitive data |
| `ENV_ALLOWED` | Environment belongs to the supported list | Platform configuration | Suggest valid environments |
| `QUOTA_AVAILABLE` | Total demand after provisioning does not exceed quota | Quota service | Display quota limit and suggest a smaller plan |
| `APPROVAL_REQUIRED` | Configuration falls under an approval-required group | Policy engine | Transition to pending approval state |

Conditions must be **re-checked at execution time or before mutating provisioning operations**, because quota, ownership, and system state can change after a form is opened. For shared quota and resource checks, reservation or appropriate consistency mechanisms are needed to avoid two requests both "seeing" the same remaining quota.

Further distinguish:

- **Validation:** input data has the right type, required fields, and valid format.
- **Authorization:** the caller has permission to make the request.
- **Policy/admission:** whether the action with these inputs is allowed or requires approval.
- **Precondition:** the actual state of dependent systems permits execution.

These layers may run at different steps, but each must produce an explicit result. Never assume that "passing form validation" equates to "being authorized to provision."

## 3. Describing Inputs: Minimal Yet Complete Requirements

Inputs must be sufficient to execute the action **without follow-up questions over chat**, while avoiding forcing users to decide underlying infrastructure details that can already be standardized.

For each field, define: name and meaning, data type, required vs. optional, default value, allowed value set, constraints, data source, sensitivity level, and relationships with other fields.

| Example Field | Type / Constraint | Rationale |
|---|---|---|
| `serviceId` | Required; selected from the service catalog | Associates the resource with a service and owner |
| `environment` | Required; `dev` or `staging` | Limits provisioning scope |
| `resourceName` | Required; normalized and unique within appropriate scope | Identifies the resource and prevents collisions |
| `plan` | `small` or `medium`; default `small` | Uses standard configurations instead of arbitrary CPU/RAM inputs |
| `retentionDays` | Integer 1–30; default 7 | Enforces cleanup expiration for test resources |
| `reason` | Short string; required only if policy mandates approval | Explains the purpose for review |

**Input design principles:**

- Prefer **controlled selections** (from catalog, environment lists, configuration plans) and **safe defaults** to reduce errors.
- Only ask for information that genuinely affects the outcome; pull team name, owner, or default network settings from trusted systems.
- Preview the blast radius: target environment, size, expiration, estimated cost if calculable, and approval requirements.
- Do not collect passwords, tokens, or private keys directly through forms or request bodies when secret management and secure references can be used.
- Clearly define the difference between "field omitted" and "empty value passed"; publish defaults per contract version.
- Cross-field compatibility checks may be applied, for example `plan=medium` with `environment=staging` must follow the approval branch.

A good UI helps users spot errors immediately, but **the API must re-validate all inputs** so that CLI and automation calls are equally safe.

## 4. Describing Results: Success Must Be Verifiable

Results must state both the **request status**, the **actual resource or change**, and **how the user can consume or remediate it**. Separate two milestones:

- **Accepted:** the platform has accepted a valid request for processing; the resource may **not yet exist**.
- **Succeeded:** post-execution conditions (*postconditions*) have been verified—for example, the database is in a ready state, an owner is attached, and the connection reference is accessible under configured permissions.

| Outcome | Information to Return | User's Next Step |
|---|---|---|
| Accepted | `requestId`, status, creation timestamp, tracking URL | Monitor progress or wait for notification |
| Pending approval | Approver role/person, status, policy reason | Provide additional justification if requested |
| Succeeded | Resource ID, environment, owner, endpoint/secret reference, expiration, catalog link | Use or manage the resource |
| Rejected | Violated condition code and appropriate guidance | Fix the request or request permissions |
| Failed during execution | Error code, failed step, `retryable`, cleanup progress, support ID | Controlled retry or contact operations |
| Cancelled | Cancellation status and number of resources reclaimed/being reclaimed | Check impact and create a new request if needed |

A `FAILED` status **does not automatically mean all side effects were rolled back**. A workflow may have finished creating the database but failed when updating the catalog or configuring networking. Therefore, the contract must declare how **compensation/cleanup** works, the state of remaining resources, and operational ownership. Never promise "atomicity" across multiple systems unless that property is genuinely guaranteed.

Returned results should provide **references** to secrets in a secret management system rather than returning passwords in responses, logs, or notifications. Users can check status and access resources through existing access-control mechanisms.

## 5. End-to-End Example: Requesting PostgreSQL for a Service

Suppose the IDP provides a **"Provision PostgreSQL for Service"** action for `dev` and `staging` environments. The user selects a registered service, chooses a standard plan, and submits the request. The platform team defines the following illustrative contract.

> **Note:** The YAML below is a **conceptual specification** to illustrate the contract, not an official schema directly applicable to a specific IDP tool.

~~~yaml
action:
  id: database.postgresql.create
  version: 1
  title: "Provision PostgreSQL for Service"
  ownerTeam: platform-team
  execution: asynchronous
  idempotency: client-request-key

conditions:
  - code: SERVICE_EXISTS
    rule: "serviceId exists in the service catalog"
  - code: OWNERSHIP_VERIFIED
    rule: "caller is authorized for serviceId"
  - code: ENV_ALLOWED
    rule: "environment is dev or staging"
  - code: QUOTA_AVAILABLE
    rule: "remaining quota is sufficient for the selected plan"

inputs:
  serviceId:
    type: string
    required: true
    source: service-catalog
  resourceName:
    type: string
    required: true
    pattern: "^[a-z][a-z0-9-]{2,30}$"
  environment:
    type: string
    required: true
    enum: [dev, staging]
  plan:
    type: string
    enum: [small, medium]
    default: small
  retentionDays:
    type: integer
    minimum: 1
    maximum: 30
    default: 7

policies:
  - rule: "plan == medium && environment == staging"
    decision: require-approval
  - rule: "every resource must have an owner and cleanup expiration"
    decision: enforce

execution:
  steps:
    - validate-and-authorize
    - evaluate-policy-and-approval
    - reserve-quota
    - provision-database
    - configure-access-and-backups
    - register-resource-in-catalog
    - verify-postconditions
  onFailure: "record created resources; attempt compensation or escalate for handling"
  onCancel: "stop cancellable steps, handle remaining resources"

results:
  success:
    - resourceId
    - environment
    - endpointRef
    - secretRef
    - catalogUrl
    - expiresAt
  failure:
    - errorCode
    - message
    - retryable
    - cleanupStatus
~~~

### 5.1. Requests from Portal or API

A request can be created via an equivalent API (paths and payloads are illustrative only):

~~~http
POST /v1/actions/database.postgresql.create/requests
Authorization: Bearer <access-token>
Idempotency-Key: 0f7b8d9c-request-unique
Content-Type: application/json

{
  "serviceId": "billing-api",
  "resourceName": "billing-report-db",
  "environment": "dev",
  "plan": "small",
  "retentionDays": 7
}
~~~

The server verifies identity from the access token; **it does not trust a client-supplied field claiming ownership**. For an asynchronous workflow, the API can respond:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_1042
Content-Type: application/json

{
  "requestId": "req_1042",
  "status": "QUEUED",
  "statusUrl": "/v1/requests/req_1042"
}
~~~

`202 Accepted` only confirms that the request was received for processing. After the workflow finishes and checks the resource state, querying `GET /v1/requests/req_1042` may return:

~~~json
{
  "requestId": "req_1042",
  "status": "SUCCEEDED",
  "result": {
    "resourceId": "pg_billing_report_dev",
    "serviceId": "billing-api",
    "environment": "dev",
    "endpointRef": "catalog://resources/pg_billing_report_dev",
    "secretRef": "secrets://billing-api/dev/report-db",
    "expiresAt": "2027-01-15T00:00:00Z"
  }
}
~~~

The expiration date above only illustrates the **result format**; a real system must compute `expiresAt` from provisioning time, retention policy, and a defined time zone. To support investigation, the request needs a correlation ID in logs/traces; audit data captures the caller, action, contract version, timestamp, policy decision, and outcome without exposing secrets.

### 5.2. Lifecycle of a Request

~~~mermaid
flowchart TD
    A["RECEIVED: Request received"] --> B["VALIDATING: Check inputs, permissions, quota"]
    B -->|Invalid| R["REJECTED: Error code and fix guidance"]
    B -->|Valid| C{"Approval required?"}
    C -->|Yes| D["WAITING_APPROVAL"]
    D -->|Denied or expired| R
    D -->|Approved| E["QUEUED"]
    C -->|No| E
    E --> F["RUNNING: Provision and register"]
    F -->|Postconditions passed| G["SUCCEEDED"]
    F -->|Error| H["FAILED: Record error, handle compensation"]
    E -->|Valid cancel| I["CANCELLED"]
    F -->|Cancel requested and stoppable| I
~~~

This is a **reference state model**, not a mandatory state set for every platform. In a real implementation, you must define valid state transitions, cancellation permissions, approval expiration times, and cases where an in-flight execution cannot stop immediately.

Operational points to document directly in the contract:

- **Idempotency:** resending the same `Idempotency-Key` with the same payload within the key retention scope must return the same request/result; reusing the key with a different payload must report a conflict. This guarantee depends on the key store and its published scope/validity window.
- **Retry:** transient errors can be retried with backoff and attempt limits; every mutating step must also guard against duplicate creation. Permission, policy, or bad-input errors are generally not suitable for automatic retries.
- **Timeout:** distinguish between acceptance wait time, approval deadline, and maximum workflow runtime. Timeouts must report state accurately enough to indicate whether resources were partially provisioned.
- **Concurrency:** prevent two requests from creating the same resource or contending for the same quota using locks, state versions, or appropriate reservation mechanisms.
- **Cancellation and cleanup:** cancellation may require reclaiming provisioned resources, but must be handled carefully if there is risk of deleting data already in use; maintain logs and manual remediation procedures when compensation fails.

### 5.3. Success Measured by Postconditions

Transition to `SUCCEEDED` only when all mandatory criteria are verified, for example:

1. PostgreSQL exists in the requested environment and has passed readiness checks.
2. Standard access policies, network boundaries, and backups have been successfully applied.
3. The resource is tagged with the right `serviceId`, owner, and expiration; the service catalog record is discoverable.
4. Endpoint/secret references are valid and properly permissioned; no secret values are leaked.
5. The system records the request ID, check results, requester, and state timestamps for traceability.

"The resource creation command returned a success code" is only **one step** and does not prove all postconditions have been met. In an eventually consistent system, the workflow must wait/poll state up to a reasonable threshold before deciding `SUCCEEDED` or reporting an in-progress/error status.

## 6. From Contract to User Experience

A well-designed self-service action has three moments where information must be communicated:

| Moment | What the User Needs to See | What the Platform Must Guarantee |
|---|---|---|
| **Before submission** | Purpose, conditions, permissions, input fields, defaults, impact, approvals | Documentation and forms consistent with policy and API |
| **During processing** | Request ID, stage-by-stage status, timestamps, wait reason, cancel permissions | Durable workflow state, logs/traces, and retry handling |
| **After processing** | Resource, catalog link, how to connect, error code or recovery options | Verified postconditions, complete audit, clear ownership |

The portal can help users select `serviceId` from the service catalog, initialize forms from templates, and link to the result management page. The CLI and API must return equivalent information so automation or pipelines can still consume it. When changing required inputs or result semantics, **version the contract**, maintain backward compatibility when possible, and communicate migration notices to users.

## 7. Writing Acceptance Criteria and Contract-Based Tests

Conditions, inputs, and results can be turned into verifiable test criteria:

| Scenario | Conditions / Inputs | Expected Outcome |
|---|---|---|
| Standard flow | Valid owner, `dev`, `small`, sufficient quota | Request is tracked; after execution, resource meets postconditions and appears in catalog |
| Invalid input | `retentionDays = 90` | Rejected with field-specific error; no resource provisioned |
| Unauthorized | Caller does not own the service | Permission denied; provisioning task does not run |
| Approval required | `staging` and `medium` | `WAITING_APPROVAL`; nothing provisioned prior to approval |
| Quota exceeded | Demand exceeds limit at provisioning time | Does not provision over quota; displays limit and remediation guidance |
| Duplicate submission | Resent with same key and same payload | Does not create a second database; references prior request |
| Mid-flight failure | DB created successfully but catalog write fails | Reports failure/remediation; has cleanup status and data for handling |
| Completion check | Provisioning API returns success but DB not ready | Does not report `SUCCEEDED` until postconditions pass |
| Request cancellation | Cancelled in a cancellable state | Status and cleanup/impact are accurately reported |

Testing should cover **the same policy across portal, CLI, and API**, race conditions, connection drops and retries, and auditability. Every test case should assert against the published contract rather than relying on how a particular UI happens to render.

## 8. Operating and Improving as an Internal Product

A self-service action is a capability **owned and maintained by the platform team**. To know whether it truly reduces developer friction, measure:

- **Success completion rate** by action, version, and environment; distinguish input/permission/policy errors from infrastructure failures.
- **Time from request submission to resource readiness** (e.g., p50/p95), separating approval wait time from execution time.
- **Manual intervention rate**, abandonment rate, retry counts, and incomplete cleanup counts.
- **Adoption and experience quality:** how many teams use templates/golden paths, whether users can find actions and understand error messages.
- **Guardrail effectiveness:** count of legitimate policy rejections and prevented misconfigurations, while also tracking policies causing unnecessary friction.

Metrics must have clear definitions and scope. For instance, a "99% success rate" is misleading if it excludes all permission errors or ignores stuck workflows. Combine system telemetry with developer feedback to prioritize improvements to contracts, forms, templates, and workflows.

## 9. Common Design Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Only writing a "click button and wait" guide | No test criteria or API contract | Specify preconditions, input schema, postconditions, and states |
| Only checking permissions in the portal | CLI/API can bypass guardrails | Enforce permissions and policies in the backend at the right time |
| Exposing every infrastructure knob as input | Complexity, lack of standardization, easy policy violations | Provide standard plans and clear limits |
| Returning `success` as soon as the job is enqueued | Users assume the resource is ready | Separate `ACCEPTED/QUEUED` from `SUCCEEDED` |
| Retries creating additional resources | Duplicates and extra cost | Idempotency keys and safely repeatable execution steps |
| Grouping all failures into "Internal error" | Unclear whether to fix input, request access, or page ops | Stable error codes, actionable details, and tracking IDs |
| Ignoring partially provisioned resources | Resource leaks and runaway costs | Track side effects, compensation, alerts, and cleanup |
| Not attaching owner/catalog on provisioning | Resources become orphaned | Require catalog registration and ownership verification |

## 10. Short Description Template for Other Actions

When building actions like "Create service from template," "Provision namespace," "Create preview environment," or "Deploy to staging," start from the following framework:

~~~text
Action name and version:
User goal:
Owning team / support channel:
Who is allowed to request:
Pre-submission and pre-execution conditions:
Inputs (type, required, default, constraints):
Approval / cost / security rules:
Execution steps and dependencies:
Possible states and transition conditions:
Success results and verification method:
Failure results, error codes, retry method:
Idempotency, timeout, cancellation, cleanup:
Result links in service catalog and audit:
Experience and operational tracking metrics:
~~~

A **clear self-service contract** lets developers predict how their request will behave, while allowing the platform team to roll out the same standardized workflow across many teams. Only when **conditions are enforced**, **inputs have schemas and sensible defaults**, and **results are verifiable** can an IDP truly deliver reliable, continuously improvable self-service.
