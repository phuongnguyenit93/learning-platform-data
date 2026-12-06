# Validating Data and Providing Error Feedback at the Step Where Users Need to Act

## 1. The Problem: Detecting an Error Is Not Enough—Users Must Be Able to Fix It

When developers use an **Internal Developer Platform (IDP)** to scaffold a service, provision a database, or deploy an application, they often move through several steps: browsing the service catalog, choosing a template, entering requirements, previewing changes, submitting a request, awaiting approval, and tracking provisioning. Errors can occur at any step.

A platform may validate data very strictly yet deliver a poor experience if feedback arrives at the wrong time or in the wrong place. For example:

- Before a developer finishes typing a service name, red "Invalid name" warnings flash on every keystroke.
- A form says only "Submission failed" after the user fills in 20 fields, even though the team lacked permission to create production resources from the start.
- The API accepts the request, yet the portal says "Completed" while the database provisioning job is still running.
- GitOps fails to deploy after merge, yet the error message lives only in a controller log the user lacks permission to open.
- When quota is insufficient, the UI says "Request invalid" instead of explaining to reduce size or request a limit increase.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP is designed as an **internal product** helping developers self-create services, request resources, and deploy along golden paths. Consequently, **validation** and **error feedback** are integral to self-service: users must know *what is wrong, why, where to fix it, and what comes next*.

**Guiding principle: detect errors as early as reasonably possible, but only surface information the user can act upon at that corresponding step.** Not every error is a form error; some can only be known when checking live quota, waiting for approval, or observing a rollout.

After this lesson, you will be able to:

1. Distinguish data-type checks, business validity, permissions/policies, resource feasibility, and operational outcomes.
2. Choose appropriate validation timing and presentation across portal, CLI, API, and Git.
3. Design an error contract with stable codes, context, remediation, and traceability.
4. Handle asynchronous validation, data shifting between preview and submit, partial failures, and retries.
5. Verify the experience by users' ability to self-complete and recover from errors.

## 2. How Is "The Right Step" Determined?

Every error has an **earliest point at which it can be accurately detected** and a **point in the journey where the user can resolve it**. Those two points can differ.

For example, a service name breaking naming rules can be checked right at the input field. Whether the staging cluster still has enough capacity can only be evaluated once profile and environment are known—and must still be rechecked at provisioning time because capacity shifts.

| Journey Step | What Is the User Deciding? | Checks That Should Run | Most Helpful Feedback |
| --- | --- | --- | --- |
| **Discover** | Which capability/template fits? | Is capability available for team/environment? | Hide or explain ineligible choices with alternatives |
| **Select context** | Which service, owner, environment? | Exists, active lifecycle, within permission scope? | Warning at selection step, service link, or access-request path |
| **Enter data** | Name, scale, TTL, data class... | Types, format, simple bounds | Inline error next to the field once editable/complete |
| **Complete field group** | Do selections combine validly? | Cross-field constraints, dependencies | Name the two or more related fields and how to adjust |
| **Preview (plan)** | Is request valid, feasible, impactful? | Full schema, quota, policy, pricing, feasibility | Prioritized issue list linking back to fields or steps to fix |
| **Submit request** | Can an operation be created? | Permissions, idempotency, live state, is plan still valid? | Request ID or specific error; preserve entered inputs |
| **Wait for approval** | Who must approve and why? | Policy and reviewer decision | Pending status, handler group, denial reason and adjustment path |
| **Provision/deploy** | Is the resource being created or updated? | Dependencies, cloud/runtime, rollout, health | Operation status, failing step, created resources, retry/rollback path |
| **After READY** | Is the outcome usable? | Connectivity/health, ownership, usage guides | Resource links, secure connection info, dashboard, and runbook |

**Decision rule:** if an error belongs to user-entered input, point to the field to fix. If it relates to permissions, budget, or capability eligibility, point to that decision. If it occurs inside system execution, direct the user to the **operation and recovery actions**—do not blame the form.

### Feedback Channel Decision Diagram

~~~mermaid
flowchart TD
    E["Issue detected"] --> A{"Related to user input fixable right now?"}
    A -- "Yes" --> B{"Single field or multiple fields?"}
    B -- "Single field" --> C["Inline message next to field"]
    B -- "Multiple fields" --> D["Message at field group + links"]
    A -- "No" --> F{"Not yet submitted?"}
    F -- "Yes" --> G["Plan/policy feedback and alternatives"]
    F -- "No" --> H{"Is it an approval decision?"}
    H -- "Yes" --> I["Approval status + reason + revise request"]
    H -- "No" --> J["Operation status + step error + recovery"]
    C --> K["Clear message and next action"]
    D --> K
    G --> K
    I --> K
    J --> K
~~~

This diagram illustrates UX principles. The backend must still perform final validation on every entry path, even when the portal catches errors early.

## 3. Classifying Errors by Root Cause and Remediation Ownership

If every failure turns into `VALIDATION_ERROR`, developers cannot tell whether to edit input or wait for platform recovery.

| Error Category | IDP Example | Who Can Usually Fix It? | Best Feedback Location |
| --- | --- | --- | --- |
| **Syntax / format** | Service name has invalid spaces, TTL is non-numeric | Developer | At the field, after an appropriate input pause |
| **Single-field constraint** | `storageGiB` exceeds profile max | Developer | At the field + valid range suggestion |
| **Cross-field constraint** | Production requires backups; TTL only valid in preview | Developer | At field group or review step |
| **Context / reference** | Service does not exist, template deprecated | Developer or owner | At service/template picker and before plan |
| **Permissions / policy** | Missing team permission, data class banned in region | Developer/owner or reviewer | At context selection and in plan; backend denies |
| **Quota / budget** | Team out of CPU or storage quota | Developer or quota manager | Plan; rechecked at submit/provision |
| **Conflict / concurrency** | Resource name taken; manifest version stale | Developer | On duplicate check, submit, or PR check |
| **Approval** | Security denies sensitive data access | Developer, reviewer | Review timeline and shareable reason |
| **Transient / dependency** | Provider timeout, artifact registry outage | Platform; may retry | Operation timeline, retry status |
| **Partial failure** | Database created but secret config failed | Platform/workflow owner | Operation details + cleanup guidance |
| **Post-deploy health** | Rollout finished but readiness probe fails | Service owner/platform | Deployment health, logs, runbook |
| **Status unreachable** | Portal lost connection to status API | Platform | Status panel, clearly stating "unable to verify" |

**Classifying by actionability** is more useful than classifying by internal exceptions. An "HTTP 500" may belong to the platform; an "HTTP 409" may stem from a developer picking an existing name. Both need business meaning and remediation guidance.

### Four Questions to Design Every Error

1. **What happened?** State the exact unmet condition.
2. **What is the impact?** Request blocked, resource not yet created, or rolling back?
3. **What can the user do?** Edit a field, change profile, open a PR, request access, retry, or contact owner.
4. **If self-service fails, where to look?** Operation ID, service ID, docs, runbook, or support contact.

Never expose raw stack traces or internal hostnames to developers when they do not help fix the error.

## 4. Multi-Layer Validation: Fewer Round Trips While Keeping Backend Authoritative

A validation pipeline should have multiple layers, each returning results with explicit **confidence and scope**.

~~~mermaid
flowchart LR
    UI["Portal form / CLI / manifest"] --> F["Field checks"]
    F --> S["Schema and cross-field checks"]
    S --> C["Context and catalog lookup"]
    C --> P["Permission and policy"]
    P --> Q["Quota and feasibility plan"]
    Q --> R["Submit / revalidate"]
    R --> W["Provisioning and rollout"]
    W --> H["Post-provision verification"]
    R --> O["Operation status"]
    W --> O
    H --> O
~~~

### 4.1. Immediate UI Checks

Checks needing no secrets and not depending on volatile state can run on the client:

- Required inputs after the user has had a chance to type.
- Data types, enums, length, naming format, and static value bounds.
- Easy-to-explain constraints across entered fields.
- Values dependent on changed choices, e.g., clearing stale TTL when switching from preview to persistent.

The benefit is fast feedback, though client input **cannot be trusted for security decisions**.

### 4.2. Backend Schema/Domain Checks

The system receives a normalized payload and runs schema validation and domain invariants. This is the source of truth for validity regardless of API, CLI, portal, or Git submission. Examples:

- Service ID and template version conform to the same schema.
- Two resources cannot share the same canonical ID.
- Production enforces supported recovery profiles only.
- Unrecognized fields are caught instead of silently ignored.

### 4.3. Context, Policy, and Quota Checks

This layer requires actor identity, owner, environment, data class, current quota, and organizational rules. Run once sufficient data exists; avoid making users fill out an entire form before telling them they lack permission for an environment.

Early checks in the portal/plan are **advisory**; the backend must revalidate at submission and sensitive workflow milestones. Plan outputs can expire when quotas, policies, or resource states shift.

### 4.4. Feasibility and Real Outcome Checks

A plan can confirm a profile is supported without guaranteeing the cloud provider currently has capacity. Certain network, capacity, dependency, or rollout errors only surface at execution. Post-execution, run health verification before declaring the capability `READY`.

**Not all runtime errors can be pulled back to the input step.** Good UX warns users of uncertainties upfront, then provides status and recovery paths when actual outcomes diverge from forecasts.

## 5. Timing Error Display: Do Not Interrupt Users Mid-Thought

Before triggering validation, distinguish **typing**, **interacted**, **left field**, and **attempted to proceed**.

| Situation | Recommended Check/Feedback | Why |
| --- | --- | --- |
| Form just opened, inputs blank | Mark required fields neutrally; avoid red alerts everywhere | Avoid making users feel wrong before starting |
| Typing a long name | Display naming rule hints; avoid per-keystroke errors on incomplete input | Reduces noise and flickering states |
| User leaves field (blur) | Validate format and clear limits | They just finished an input unit |
| One field change affects another | Re-evaluate conditions and explain dependent value changes | Prevents invalid stale data |
| Clicking "Next"/"Preview" | Validate entire step, summarize errors, navigate to first error | Enables systematic fixing |
| Submitting plan/request | Show checking indicator and surface backend results | Dynamic rules must be verified |
| Provisioning resource | Track via operation, update status and step errors | User can no longer edit the form directly |

There is no universal "validate every keypress" or "validate only on submit" rule. Duplicate-name checks requiring API calls can be debounced or run on blur, while handling race conditions when responses arrive.

### Avoiding Premature Errors

Suppose a service name must be 3–40 characters, starting with a lowercase letter. The user intends to type `orders-api`.

**Avoid:** showing "name too short" immediately after typing `o`, repeating on `or`.

**Prefer:** state the convention upfront; show an error after blur or clicking Next if still invalid. If checking while typing, show non-intrusive helper status while the user is mid-input.

### Avoiding Late Errors

If a user picks `production` without permissions to manage that environment, notify early at environment selection or via eligibility checks. Do not let them fill out every configuration detail only to hit `FORBIDDEN` on submit.

**Permission note:** the UI may indicate permitted environments, but hiding/locking UI controls never replaces backend authorization.

## 6. Crafting an Actionable Error Message

A clear message typically follows:

> **[Specific issue]** + **[Cause or limit]** + **[How to fix right here]**.

Examples:

| Poor Message | Actionable Message |
| --- | --- |
| "Invalid input" | "Service name must start with a lowercase letter and contain only lowercase letters, numbers, or hyphens." |
| "Quota exceeded" | "Team `team-commerce` has 2 GiB staging storage left; 20 GiB requested. Reduce storage or request a quota increase." |
| "Forbidden" | "Current account lacks permission to provision production resources for `orders-api`. View the access request process." |
| "Conflict" | "Resource `orders-db` already exists in staging. Open the existing resource or pick another name." |
| "Deploy failed" | "Rollout `orders-api` failed readiness after config was applied. Open deployment health checks and logs." |
| "Something went wrong" | "Request accepted, but pipeline creation failed. Operation ID `op-1042`; you can retry this step from the status page." |

Names and figures above are examples only; the real product must pull quotas, IDs, health outcomes, and remediation from live data.

### Key Components of an Error System

- **Stable domain code:** `SERVICE_NAME_INVALID`, `QUOTA_EXCEEDED`, `POLICY_DENIED`, `RESOURCE_ALREADY_EXISTS`.
- **Short user-facing message:** displayed in the interface language.
- **Field/step linkage:** path like `spec.resources.storageGiB` or step ID like `review.capacity`.
- **Severity and blocking status:** blocking error, warning, info; never misuse "warning" when progression is actually blocked.
- **Remediation:** edit directly, switch profile, request permission, wait, retry, or open runbook.
- **Request/operation ID:** for looking up the event and getting technical support.
- **Retryability:** whether retry makes sense and under what conditions; avoid unconditional retry advice.
- **Relevant links:** docs, policies, existing resources, approvals, or permitted logs.

Not every technical field belongs on one line. The portal can show a concise message and action button, while the API returns full machine-readable codes, paths, and metadata.

## 7. Unified Error Data Model Across Portal, CLI, API, and Git

If each channel writes its own errors, definitions quickly diverge. Maintain a shared **error contract** per domain error.

Illustrative response schema example:

~~~json
{
  "code": "QUOTA_EXCEEDED",
  "message": "Storage quota is insufficient for this request.",
  "severity": "error",
  "blocking": true,
  "target": {
    "step": "review.capacity",
    "field": "spec.resources.storageGiB"
  },
  "context": {
    "requestedGiB": 20,
    "availableGiB": 2,
    "environment": "staging"
  },
  "retryable": false,
  "actions": [
    {
      "id": "reduce-request",
      "label": "Reduce requested storage",
      "kind": "edit-field"
    },
    {
      "id": "request-quota",
      "label": "Request quota increase",
      "kind": "open-policy-guide",
      "href": "/docs/quotas"
    }
  ],
  "requestId": "req-1042",
  "correlationId": "trace-abc"
}
~~~

This is an **illustrative contract**; field names, action kinds, and routing mechanisms must be versioned in real systems. Certain context fields may be filtered according to caller permissions.

Key point: **`code` is the constant for integrations**, whereas `message` may be localized or refined. Never write scripts that parse human prose in `message` to classify errors.

### Channel Presentation Matrix

| Scenario | Portal | CLI | API | Git/PR |
| --- | --- | --- | --- | --- |
| Invalid field format | Inline error and focus on field | Stderr + field + exit code | Validation response with field path | Check points to manifest path/line |
| Policy denial | Banner in preview and access path | Error code + policy link | Structured error code and HTTP status | Required check states violated policy |
| Insufficient quota | Suggests smaller size | Current value + relevant command | Permitted context/limits | Comment/check summarizes impact |
| Needs approval | Pending timeline and review link | Operation ID + `WAITING_APPROVAL` | `202` + operation status | PR shows reviewers/required checks |
| Provisioning error | Operation page + failed step | `operations get` / `logs` | Operation status + failure details | Links to check/deployment status |
| Stale status data | "Last updated at..." | Timestamp, status source | `updatedAt`, `observedAt` | Check reflects last sync |

API clients use JSON; terminal users need concise text. Consistency lies in **error codes, causes, and recovery paths**, not identical formatting.

## 8. End-to-End Walkthrough: Creating a Database for a Service

Suppose a developer wants to provision a PostgreSQL database for `team-commerce/orders-api` in staging.

### 8.1. Selecting Service and Capability

The user chooses "Managed Relational Database." The portal uses the service catalog to filter services they can edit, explaining supported templates and ineligible environments.

Request payload example:

~~~yaml
apiVersion: idp.example.internal/v1
kind: CapabilityRequest
metadata:
  name: orders-db
spec:
  serviceRef: team-commerce/orders-api
  environment: staging
  capability: managed-relational-database
  intent:
    workload: transactional
    size: standard
    dataClass: internal
    storageGiB: 20
    backupRetentionDays: 7
~~~

This is an **illustrative manifest**, not a specific IDP's live API.

If `orders-api` is already decommissioned, the error should appear right at service selection: "This service is no longer accepting new resources," with links to service status and owner.

### 8.2. Entering Data: Fix Field Errors at the Field

Suppose the user enters `storageGiB = -10`. This is a field-level error; no cloud provider call is needed to catch it. The storage field should show:

> Storage must be greater than 0 GiB. Pick a value between 1 and the profile limit.

If the `standard` profile has environment-specific thresholds, the UI can load bounds from the capability catalog. When the user switches profiles, recalculate validation; do not silently retain invalid values.

### 8.3. Previewing: Business and Quota Checks

The request passes schema validation, yet the team has only 10 GiB quota remaining. Preview returns:

~~~json
{
  "planId": "plan-1042",
  "status": "BLOCKED",
  "errors": [
    {
      "code": "QUOTA_EXCEEDED",
      "target": {
        "step": "capacity",
        "field": "spec.intent.storageGiB"
      },
      "context": {
        "requestedGiB": 20,
        "availableGiB": 10
      },
      "retryable": false
    }
  ]
}
~~~

The UI directs the user back to the storage field, suggesting lowering the request or starting a quota increase flow—not merely saying "Plan failed" at the bottom of the page.

### 8.4. Submitting: Revalidating Conditions

The developer lowers storage to 8 GiB, and preview succeeds. While they review the preview, another request consumes the remaining quota.

On submit, the backend **must not blindly trust the prior plan**. It must recheck permissions, quotas, and time-sensitive conditions. If quota is insufficient, return the same domain error and refresh the preview while preserving form inputs.

### 8.5. Provisioning: Operational Errors Do Not Become Input Errors

If the database is created but setting up the service binding fails, the initial submit response was not a "field error." It is an operation failure; status should explain:

> Database was created, but connection permissions for `orders-api` could not be configured. Status: `FAILED_PARTIAL`. Open operation `op-1042` to view the failed step and recovery procedure.

The workflow must decide whether the binding step alone can be retried, resources must be cleaned up, or a platform operator must intervene. Developers should never be forced to refill the entire form to "try again from scratch."

### 8.6. Handover: Verifying Actual Usability

Only when published criteria pass should the capability be reported as `READY`. The result screen should include the database resource ID, secure secret reference, connection guide, dashboard, and lifecycle controls—never plaintext passwords.

## 9. Validation Design for Dynamic Forms and Cross-Field Constraints

IDP forms often contain **conditional fields**: showing TTL only for ephemeral environments, replication choices when HA is selected, or data classification when creating data-bearing storage.

### Key Rules

1. **Constraints belong in the domain schema/policy**, not only in UI components.
2. When a controlling field changes, the UI must re-evaluate dependent fields and clearly announce what was reset.
3. Hidden fields must never silently submit outdated values that no longer apply.
4. Cross-field errors belong at the **decision group**, not pinned arbitrarily to the first field.
5. Dynamic rules tied to environment/owner must refresh from the backend with a "checking" state.
6. When required prerequisites are missing, report missing prerequisites before cascading dependent errors.

Example: production requires backup retention per organizational policy. If a user changes environment from dev to production and their old value falls below the minimum, the form should state:

> Production mode requires backup retention compliant with policy. Choose a valid backup profile or switch back to dev.

Also explain the profile's proposed value—**never silently alter** a cost- or retention-impacting choice without informing the user.

### Distinguishing Field Validation States

~~~text
PRISTINE:   Not yet interacted with, showing hints
EDITING:    User is typing, prioritize help over warnings
CHECKING:   Evaluating rules requiring backend lookup
VALID:      Valid given currently available info
INVALID:    Has a specific error to fix
STALE:      Previous check result no longer applies after input changed
~~~

These are **UI validation states**, not the provisioning request state machine. Do not confuse `CHECKING` in a form with `PROVISIONING` in an operation.

## 10. Asynchronous Validation: Duplicate Names, Quotas, and Permissions

Some checks cannot complete instantly. Checking if a service name exists queries the catalog; checking quota queries resource management.

### Avoiding Out-of-Order Responses

Suppose a user types `orders`, triggering a backend check; immediately afterward they type `orders-api`. The first request might return after the second. If the UI unconditionally renders whichever response arrives last, the new name could get flagged with the old name's error.

Illustrative pseudocode:

~~~text
onNameChanged(newName):
    currentName = newName
    markAvailabilityAsStale()
    scheduleDebouncedCheck(newName)

async checkAvailability(name, generation):
    result = await api.lookupAvailability(name)

    if generation != latestGeneration:
        return  # Stale result; ignore

    if name != currentName:
        return  # Input changed while waiting

    renderAvailability(result)
~~~

Use cancellation signals or generation numbers. **Debouncing** reduces request volume but does not solve out-of-order responses alone; always verify the result still matches current input.

### Expected Availability vs. Guaranteed Reservation

Seeing "Name is available" during input **does not reserve that name**. The backend needs unique-creation atomicity/transactions or explicit reservations on submit to handle races.

Similarly, "quota currently sufficient" in preview does not guarantee quota will not change before provisioning. If quota is contended, consider TTL-bound reservations or transactions; otherwise, revalidation and actionable errors are mandatory.

### When Validation Services Are Unavailable

Do not turn network errors into "Name already taken." Distinguish clearly:

> Unable to check name availability because the catalog service is temporarily unavailable. You can retry the check; if you continue submitting, the backend will still validate before creation.

Whether to allow proceeding or block depends on risk and backend capability. For critical permission/policy checks, never skip simply because a validation service is temporarily unreachable.

## 11. API Contract: Validation, Structured Errors, and Async Operations

Because portal, CLI, Git, and CI can all call the IDP, **the backend must own the standard error contract**.

### Validation Error Response

Example invalid API request:

~~~http
POST /v1/capability-requests
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "intent": {
    "storageGiB": -5
  }
}
~~~

Illustrative response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "REQUEST_VALIDATION_FAILED",
  "message": "One or more fields are invalid.",
  "errors": [
    {
      "code": "STORAGE_OUT_OF_RANGE",
      "path": "intent.storageGiB",
      "message": "Storage must be greater than zero.",
      "allowed": {"minExclusive": 0}
    }
  ],
  "requestId": "req-2042"
}
~~~

In practice, choose consistent HTTP status and response conventions and document them clearly in the API reference. This example uses `422` for syntactically valid payloads violating domain constraints; another system might intentionally use `400`, as long as it does not vary by channel.

### Distinguishing Request Errors From Accepted Operations

When valid but requiring provisioning time, the API can return:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-2042
Content-Type: application/json

{
  "operationId": "op-2042",
  "status": "QUEUED",
  "links": {"self": "/v1/operations/op-2042"}
}
~~~

If provisioning fails later, the error belongs to the **operation**:

~~~json
{
  "operationId": "op-2042",
  "status": "FAILED",
  "step": "configure-service-binding",
  "error": {
    "code": "SERVICE_BINDING_FAILED",
    "message": "Unable to configure access for the target service.",
    "retryable": true,
    "remediation": "Retry the binding step from this operation if authorized."
  },
  "resourceId": "db-2042",
  "updatedAt": "2026-12-01T08:24:30Z"
}
~~~

Errors must not be pushed back onto form input fields merely because the operation started from a form.

### HTTP Statuses and Domain Error Codes

| Common HTTP Status | Meaning at API Boundary | Additional Information Needed |
| --- | --- | --- |
| `400` | Request violates syntax/protocol per API convention | Field or structure to fix |
| `401` | No valid authentication | How to sign in / refresh token |
| `403` | Authenticated but unauthorized | Restricted action/target and documented access request path |
| `404` | Not found or existence cannot be disclosed | Resource path, option to fix ID if appropriate |
| `409` | Conflict with current state | Duplicate resource, current version, or how to re-read |
| `412` | Precondition/version no longer matches | Refresh state/ETag and resend safely |
| `422` | Syntactically valid payload violating domain rules | Domain error code, field path, valid values |
| `429` | Rate limit exceeded | Retry timing guidance when available |
| `500`/`503` | System or dependency failure | Request/correlation ID, retryability, and incident page if any |

These are **reference conventions**; not all APIs use every code. Maintain consistency across docs, client SDKs, CLI, portal, and automated consumers. Never disclose sensitive resources through `403`/`404` messages if policy forbids it.

### Idempotency: Avoiding Duplicates on Network Errors

If a user clicks Submit and the network times out, they may not know whether the request was accepted. The portal should maintain a stable submission ID; the API can accept an `Idempotency-Key` with defined lifetime and scope; the CLI can supply keys on retry. Sending the same key and valid payload returns the existing operation instead of provisioning a duplicate resource.

**Never infer operation failure from a client timeout.** When uncertain, the UI should state "Submission outcome unconfirmed" and provide a way to look up the request/operation or safely retry.

## 12. CLI Feedback: Fast, Readable, Automation-Friendly

The CLI should provide concise interactive output while keeping machine-readable output for scripts:

~~~bash
# Illustrative commands only
idp resources plan --file database-request.yaml
idp resources create --file database-request.yaml
idp operations get op-2042 --output json
~~~

Interactive error example:

~~~text
ERROR QUOTA_EXCEEDED
Cannot create database "orders-db" in staging.
Requested storage: 20 GiB; available quota: 10 GiB.

Remediation:
  - Update intent.storageGiB in database-request.yaml.
  - Or request a quota increase per /docs/quotas.

Request ID: req-2042
~~~

Ensure:

- Blocking errors exit **non-zero** when no operation was created; status command outcomes are documented clearly.
- `--output json` has stable error codes and field paths so scripts do not parse human prose.
- Use `stderr` appropriately for diagnostics and `stdout` for structured output.
- Require no interactive prompts in CI when non-interactive mode is active.
- Never print access tokens, secrets, or sensitive payloads in stack traces.
- If an operation was created and is still running, the CLI must state **accepted**, not "success" implying resource readiness.
- Provide `operations wait` to await terminal state; on wait timeout, still print the operation ID for the user.

The CLI must never bypass the same validation and policies simply because its users are experienced.

## 13. Git and PR Feedback: Pinpoint the Exact File, Line, and Change

For GitOps resources, developers usually submit manifests via PRs. Good UX catches issues **during review**, attaching messages to the exact file and field before merge.

Manifest example:

~~~yaml
apiVersion: idp.example.internal/v1
kind: Database
metadata:
  name: orders-db
spec:
  serviceRef: team-commerce/orders-api
  environment: production
  size: large
  backupRetentionDays: 0
~~~

If policy requires production backups, the check can report:

> `POLICY_BACKUP_REQUIRED` in `services/orders-api/database.yaml`, field `spec.backupRetentionDays`: production profile requires valid backup retention. Choose a policy-compliant value or switch to an eligible profile.

Surface messages directly in **PR checks/annotations** with links to policies and plans. A red status check without explanation forces developers to dig through long CI logs manually.

### Two Key Validation Layers

1. **PR validation:** schema, policy, diff, estimated impact, reviewer permissions, and quota where possible.
2. **Reconciler/runtime validation:** revalidates manifest/policy at apply time, handles live capacity, drift, rollout, and health.

A merged PR only means the change **was accepted into the desired-state source**; it does not guarantee infrastructure has synced or the app is ready. When reconciliation or rollout fails, link the failure back to the PR, commit, and corresponding operation/deployment.

If policies change while a PR awaits review, re-run checks per process; never let an old approval apply a manifest under outdated safety assumptions.

## 14. Approval Is a Separate Step, Not a "Form Error"

A production request may exceed routine permissions while remaining completely valid in data. The platform can accept it and transition to `WAITING_APPROVAL`.

Distinguish:

- **Invalid:** violates schema/domain rules; should not create a provisioning operation.
- **Denied:** policy forbids the action under current conditions; requires adjusting needs, requesting permissions, or an exception.
- **Needs approval:** policy allows proceeding after reviewer approval; user should track progress.
- **Approved but not yet executed:** approval completed while provisioning is still queued/running.
- **Rejected by reviewer:** reviewer denied with a shareable reason; user can revise or close.

The portal timeline should answer: pending whom/which group, why, created when, where the review link is, and what can be changed. CLI/API should return corresponding status and links. In Git, the PR displays required reviewers/checks.

Never show "Invalid request" just because approval is pending, and never imply "Approval complete" equals "Deployment ready."

## 15. Asynchronous Operations: Feedback at Recoverable Points

A service provisioning workflow has multiple steps:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Invalid / denied
    VALIDATING --> WAITING_APPROVAL: Needs review
    VALIDATING --> QUEUED: Allowed
    WAITING_APPROVAL --> QUEUED: Approved
    WAITING_APPROVAL --> REJECTED: Review denied
    QUEUED --> RUNNING
    RUNNING --> VERIFYING: Steps completed
    VERIFYING --> READY: Health checks passed
    RUNNING --> FAILED: Provision step failed
    VERIFYING --> FAILED: Verification failed
    FAILED --> RETRYING: Authorized retry
    RETRYING --> RUNNING
    READY --> [*]
    REJECTED --> [*]
~~~

Production systems may add `CANCELLING`, `CANCELLED`, `PARTIAL`, or `ROLLING_BACK`. Transition rules and `READY` criteria must be published.

### Partial Failure Cases

A workflow creating a database, secret reference, and service binding has three steps. If the database is created but binding fails, surface:

| Component | Status | Meaning |
| --- | --- | --- |
| Database instance | `CREATED` | Physical resource exists, may incur cost |
| Secret reference | `CREATED` | Reference exists, access remains controlled |
| Service binding | `FAILED` | Application not yet authorized to connect |
| Overall operation | `FAILED/PARTIAL` | Capability is not usable yet |

Depending on the workflow, the platform can **retry the binding step**, **compensate and clean up**, or **escalate to an operator**. Avoid creating a second database when the user clicks "Retry" on the result screen.

### Displaying Error Provenance

Alongside the error code, attach its source:

~~~json
{
  "operationId": "op-2042",
  "state": "FAILED",
  "failedStep": "configure-service-binding",
  "component": "service-binding-controller",
  "error": {
    "code": "TARGET_IDENTITY_NOT_READY",
    "retryable": true,
    "userMessage": "Service workload identity is not ready yet.",
    "nextAction": "Verify identity status and retry the binding step."
  },
  "links": {
    "service": "/services/team-commerce/orders-api",
    "runbook": "/runbooks/service-bindings"
  }
}
~~~

Technical component names can appear in expandable details for authorized viewers. The default view should prioritize understandable messages and relevant actions.

## 16. Data Shifting Between Steps: Preventing Decisions on Stale Info

In an IDP, users may leave a form open for a long time; templates, quotas, policies, owners, or capacity can change meanwhile.

**Time-of-check to time-of-use (TOCTOU):** validity at time A does not guarantee validity at time B.

A solid design requires:

1. A **plan ID or snapshot/version** bound to inputs, templates, and key conditions.
2. Published **plan expiration** if applicable.
3. Marking old plans `STALE` when the user edits fields and requiring a fresh preview before submission.
4. Backend revalidation of policy, authorization, quota, and feasibility at submit or right before sensitive execution steps.
5. If state changed, returning a reasoned error with a **refresh plan** action while retaining user inputs.
6. Using reservations/transactions or synchronization for contended resources; never promise capacity solely from read queries.
7. Storing applied policy and template versions/traces for future auditability.

Example:

~~~json
{
  "code": "PLAN_OUTDATED",
  "message": "Preview no longer matches current quota and policy.",
  "retryable": false,
  "actions": [
    {"id": "refresh-plan", "label": "Refresh preview"}
  ],
  "affectedFields": ["spec.intent.size", "spec.environment"]
}
~~~

This is **different** from a "user entered bad data" error. The user was right at the time of the earlier plan; the platform must explain the new conditions.

### Status Consistency Across Channels

If the API says `WAITING_APPROVAL` while the portal shows `READY` from stale cache, a user might start using a nonexistent resource. Every channel should show `updatedAt`/`observedAt`, status source, and refresh capability. When the status API fails, report "unable to verify status" instead of assuming success.

## 17. Distinguishing Warnings, Errors, and Informational Notices

Not every notice warrants red text or blocking progression.

| Level | Example | Appropriate Behavior |
| --- | --- | --- |
| **Information** | This template automatically creates a dashboard and service account | Aids understanding without blocking |
| **Recommendation** | Standard profile usually fits staging and can scale later | Suggests without forcing |
| **Warning** | This profile may raise cost or cause downtime when modified | States impact clearly; requires confirmation if policy mandates |
| **Blocking error** | Missing permission, policy violation, invalid input | Cannot submit/apply; pinpoints where to fix |
| **System failure** | Cloud adapter unresponsive | Tracks operation, guides retry/escalation |

Many designs make two opposite mistakes:

- **Overusing warnings:** red banners everywhere train users to ignore them.
- **Downgrading blocking errors:** showing a mild "Minor issue" toast while letting invalid production changes proceed.

Severity must reflect actual impact. Permissions, data protection, and rollback policies cannot be downgraded to mere "informational warnings" when they are mandatory guardrails.

## 18. Accessibility, Language, and Error Discoverability

Accurate error content still fails UX if it is hard to locate or unusable via keyboard.

### In the Portal

- Show errors near affected fields, plus an **error summary at the top of the step** when multiple fields fail.
- When the user tries to advance with errors, move focus appropriately to the summary or first failing field; ensure full keyboard operation.
- Associate labels, help descriptions, and error messages with inputs via standard accessibility attributes.
- Announce asynchronous validation status to assistive tech without spamming announcements per keystroke.
- Never rely solely on color or icons to distinguish errors; include explicit text.
- On long pages, link every summary item directly to the location to fix.
- Preserve entered inputs on validation or submit failure; maintain scroll and step context where possible.
- For post-submit failures, never rely solely on auto-dismissing toasts; persist details on the operation page.

### In CLI and API

The CLI needs color-independent messages readable in narrow terminals that do not break when piped; JSON output serves automation. The API should provide stable **code, field path, and request ID**. Never force clients to parse localized prose in `message`.

### Localization

Labels and advice can be translated, while error codes, canonical IDs, schema paths, and machine-readable states must stay stable. Avoid packing excessive internal jargon into primary messages; tuck technical details into expandable sections for those who need them.

For instance, say "You do not have permission to deploy to production" instead of "RBAC denied by policy evaluator," while keeping `POLICY_DENIED` in the structured error.

## 19. Security and Privacy in Error Messages

Error messages are an easy surface for accidental information disclosure. Checking database name availability, for instance, could reveal whether another team owns a database if the API returns detailed metadata to unauthorized users.

Rules to apply:

1. **Do not expose unauthorized data:** resource IDs, owners, configs, quotas, or detailed policies of other teams appear only when authorized.
2. **Never print secrets:** tokens, passwords, credentialed connection strings, keys, or sensitive payloads must never appear in error messages, CLI logs, PR checks, or the portal.
3. **Do not return internal stack traces to regular users:** use correlation IDs so operators can locate full logs in secured channels.
4. **Distinguish `403`/`404` per security model:** sometimes object existence must be hidden; stay consistent with published policy.
5. **Rate-limit availability/duplicate checks:** avoid creating endpoints abusable to enumerate private resources.
6. **Store minimum necessary history:** request ID, code, target, timestamp, and state; scrub sensitive data from telemetry.
7. **Tailor help by role:** developers see self-fix steps; operators can inspect deeper logs when authorized.

Actionable specificity does not require exposing underlying infrastructure internals.

## 20. Measuring Error Feedback as a Product Feature

If you only measure successful requests, the platform team will miss users retrying repeatedly, asking peers, or filing tickets just to move forward.

| Metric | Suggested Measurement | Question Answered |
| --- | --- | --- |
| **Validation failure rate** | Requests hitting validation errors per interactions, by step and code | Which fields cause the most confusion? |
| **First-pass valid submission** | Ratio of submissions valid on the first try | Are forms and defaults intuitive? |
| **Time to resolve validation** | From first error to passing that same step | Do messages help users fix quickly? |
| **Error recovery rate** | Ratio of failed operations recovered via controlled retry/edit | Are recovery paths actually usable? |
| **Abandonment after error** | Drop-off rate after errors, by code/step | Which errors leave users stuck? |
| **Duplicate operation rate** | Duplicate resources from resubmits or retries | Are idempotency and submit feedback clear enough? |
| **Support tickets per 100 requests** | Tickets related to validation/approval/provisioning | Is self-service reducing reliance on the platform team? |
| **Time to usable capability** | Time from start to `READY` | Are users reaching real outcomes? |
| **Status mismatch rate** | Cases where portal/CLI/API disagree beyond lag thresholds | Are there status synchronization bugs? |
| **Developer satisfaction** | Post-error surveys and journey interviews | Are messages trustworthy and clear? |

For journey analysis, emit events containing `serviceId`, `requestId`/`operationId`, `stepId`, `errorCode`, `entryChannel`, `outcome`, and timestamp. Minimize personal data and secrets; deduplicate when an error renders multiple times in one attempt.

**How to iterate:** group top error codes, observe where users stall, refine labels/defaults/messages or fix backend rules, then re-measure. A high error rate might mean a confusing form, or it might mean overly restrictive policies or a missing catalog capability—never draw conclusions from numbers alone.

## 21. Stage-by-Stage Acceptance Testing Matrix

Before releasing a capability for self-service, test scenarios across both UI and backend.

| Stage | Test Scenario | Expected Outcome |
| --- | --- | --- |
| Select capability | Environment unsupported | Explains right at selection, suggests suitable capabilities |
| Select service | User lacks permissions on service | Cannot proceed improperly; API also denies |
| Data entry | Bad name, negative number, blank required field | Inline error near field, preserves other inputs |
| Dynamic input | Changing environment invalidates old TTL/profile | Recalculates, notifies dependent fields, drops stale hidden values |
| Async check | Fast entry of two names returning out of order | Does not show error from old value |
| Preview | Insufficient quota or policy block | Issues include code, reason, field link, or quota-request path |
| Submit request | Plan expired | Allows refreshing plan while keeping inputs |
| Submit request | Network timeout after backend accepted | Queryable/recoverable without creating duplicate resources |
| Approval | Review required | Shows `WAITING_APPROVAL` and review status/link |
| Approval | Reviewer denies | Contextual message with shareable reason |
| Provision | Transient dependency error | Operation ID, failed step, retryability, and remediation |
| Provision | Partial resource creation | Displays created parts, cleanup/retry per policy |
| Verify | Readiness unmet | Never reports `READY`; links health/logs |
| Multi-channel | Same error triggered via CLI, API, portal, Git | Same domain code and cause, channel-appropriate presentation |
| Security | User lacks access to view resource | No resource/secret leakage in errors |
| Accessibility | Form with multiple field errors | Moves focus, provides text feedback, works via keyboard |

### Given–When–Then Criteria Examples

**Given** a new developer opens a service creation form, **when** typing the first character into the name field, **then** the UI surfaces naming rules helpfully without flashing red errors on incomplete input.

**Given** a user selects `production` without permission, **when** selecting the environment, **then** the UI explains early; **when** sending the equivalent request via API, **then** the backend still denies under the same policy.

**Given** a plan created when 20 GiB quota remained, **when** quota drops prior to submit, **then** the backend denies or requires refreshing the plan with a specific error code; the form retains entered values.

**Given** the API returned `202 Accepted`, **when** provisioning continues, **then** portal and CLI both show the operation is not `READY` rather than claiming the capability is usable.

**Given** a database was created but binding failed, **when** the user opens the operation, **then** they see the failed step, partially created resources, and permitted retry/cleanup actions.

**Given** a user lacks access to view another team's resource, **when** the API denies the request, **then** no sensitive details leak in message/context while audit logs capture a traceable correlation ID.

## 22. Case Study: Fixing a "Submit Failed" Experience

**Context:** a developer creates a preview environment from the portal for an `orders-api` PR. The form has fields for service, PR, environment, TTL, and size profile. They pick PR #184, 72-hour TTL, and `large` profile.

After clicking Submit, the portal flashes a "Submit failed" toast and disappears. The developer clicks three more times. In reality:

- The platform caps the `large` profile at a 24-hour max TTL.
- Two requests were accepted by the backend before final checks ran.
- One request began creating a namespace but failed at quota allocation.
- The user has no idea which operations exist.

### Design Flaw Analysis

1. The **TTL-by-profile** rule should have been caught when both values were selected, or at latest in preview.
2. The short toast was unattached to any field, offering no way to fix it.
3. Missing idempotency/operation feedback caused the user to resubmit and create duplicates.
4. Quota failures inside the workflow must appear on the operation, never disguised as a generic submit failure.
5. A partial namespace already exists; the system needs clear cleanup or retry workflows.

### Flow Redesign

**Input step:** once `large` is picked, TTL options restrict to permitted values or display inline right at the TTL group:

> The "large" profile supports preview environments for up to 24 hours. Select a shorter TTL or use the standard profile.

**Preview step:** backend validates quota, service/PR permissions, image dependency, and data policy, then summarizes resources to create.

**Submit step:** creates or retrieves the operation via idempotency key; immediately redirects to the status page with the operation ID and an "Accepted" notice.

**Provision step:** if quota shifts and causes failure, status shows the failed step, created resources, owner, and recovery actions. The UI prevents blind resubmission.

**Outcome step:** when `READY`, returns preview URL, health status, TTL, and early-delete options. When not `READY`, never assumes completion merely because the namespace exists.

### Self-Assessment Questions

1. Which errors can be caught immediately on the client without calling the backend?
2. Which errors can only be caught during plan or provisioning?
3. How would you design the error code and field path for the TTL violation?
4. If quota drops after preview, what should the UX status and actions be?
5. When the user clicks Submit a second time after a timeout, how do you prevent creating two environments?
6. Which details should never appear in error messages for security reasons?

## 23. IDP Error Feedback Implementation Checklist

- [ ] A **journey → check point → fix point** map exists for each capability.
- [ ] Field validation appears when the user can act, without premature red errors.
- [ ] Cross-field rules attach messages to the full decision group and manage hidden fields properly.
- [ ] Client validation aids UX only; backend enforces schema, permissions, policies, and quotas.
- [ ] Plan/preview surfaces business errors early with fixes and expiration when needed.
- [ ] Submissions return operation/request IDs, clear status, and support safe retry/idempotency.
- [ ] Every error has a stable domain code, cause, target, severity, and recovery action.
- [ ] Network/validation outages are not misrepresented as invalid user input.
- [ ] Approvals are presented as pending states or decisions, never as form errors.
- [ ] Provision/rollout failures surface via the operation, failed step, and created resources.
- [ ] `READY` only triggers when real criteria pass; stale data carries timestamps/sources.
- [ ] Portal, CLI, API, and Git convey identical error semantics in channel-appropriate formats.
- [ ] Notifications work via keyboard, screen readers, and do not rely solely on color.
- [ ] No secrets, sensitive stack traces, or unauthorized data appear in errors.
- [ ] Tests cover race conditions, shifting quotas, policy updates, retries, partial failures, and disconnects.
- [ ] Telemetry measures fix time, abandonment rate, and post-error self-recovery rate.

## 24. Conclusion

An **effective self-service interface** cannot merely classify inputs as "valid" or "invalid." It must guide users through a clear chain of decisions: choosing the right capability, entering valid needs, understanding limits before submitting, tracking status after acceptance, and having clear recovery paths if provisioning fails.

In an IDP operated as an **internal product**, well-designed errors are themselves a form of guidance. **Validating at the layer with reliable data, feeding back at the step where users can act, and preserving shared meaning across portal, CLI, API, and Git** cuts down trial-and-error, duplicate resources, support tickets, and developer wait time to real outcomes.
