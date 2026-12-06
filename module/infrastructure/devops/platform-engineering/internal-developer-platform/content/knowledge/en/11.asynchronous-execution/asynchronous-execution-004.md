# Distinguishing Transient Errors from Input or Policy Errors Users Must Fix

An **Internal Developer Platform (IDP)** lets developers create services, provision resources, and deploy applications through golden paths. Because these operations are typically asynchronous, a portal request may pass through an API, queue, worker, service catalog, policy engine, and downstream systems like Kubernetes, Git providers, or cloud APIs before completing.

When a job fails, how the failure is handled directly determines reliability and user experience: **transient network errors can retry automatically; an invalid image digest must be fixed by the user; a resource request violating policy must remain blocked until permissions or approvals are satisfied**. Retrying every error turns the queue into a futile loop, risks creating duplicate resources, adds load to providers, and masks security issues.

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the goal is building the IDP as **an internal product**: errors must be clearly categorized, developer-facing results must include next actions, workers must act only within authorized scope, and platform operators must separate infrastructure outages from user-fixable configuration or policy blocks.

## 1. Categorizing by *root cause and remediation action*

A generic `"deploy failed"` message cannot decide whether to retry or escalate. Model failures along these dimensions:

| Dimension | Question | Example values |
| --- | --- | --- |
| **Source** | At which step and system did the error occur? | Intake API, image registry, policy engine, Kubernetes, cloud provider |
| **Nature** | Can the error resolve on its own without changing intent? | `TRANSIENT`, `INVALID_INPUT`, `POLICY_DENIED`, `PLATFORM_DEFECT`, `UNKNOWN_OUTCOME` |
| **Remediation** | Who can act to move forward? | Worker retry, developer fixes input, authorized approver, platform operator |
| **Certainty** | Is it known whether external effects occurred? | Not executed, confirmed failed, verified succeeded, unknown |
| **Bounds** | Is repeating safe, and do retry quota and deadline remain? | Idempotent or not, `attempts`, `deadlineAt`, target verification required |

In practice, an operational taxonomy like this works well:

| Category | Common signals | Default action | Suggested job status |
| --- | --- | --- | --- |
| **Transient error** (`TRANSIENT`) | Flaky network, rate limit, overloaded dependency | Automatic retry with backoff, jitter, and deadline | `RETRY_SCHEDULED` |
| **Invalid input** (`INVALID_INPUT`) | Schema mismatch, missing image tag/digest, missing required fields | Stop attempt, surface field errors and fix guidance | `ACTION_REQUIRED` or `FAILED` |
| **Policy/permission violation** (`POLICY_DENIED`) | Not permitted to deploy production, quota exceeded, missing approval | Do not retry to bypass policy; require permission/approval or valid scope | `BLOCKED_POLICY` or `FAILED` |
| **Platform operation/config defect** (`PLATFORM_DEFECT`) | Misconfigured worker RBAC, broken platform template, wrong catalog mapping | Stop/escalate to platform team; do not ask developers to change code they do not control | `NEEDS_PLATFORM_ACTION` |
| **Unknown outcome** (`UNKNOWN_OUTCOME`) | Timeout after sending database-create or Deployment-patch command | Reconcile actual state before retrying | `VERIFYING` |

**Important:** `TRANSIENT` and `UNKNOWN_OUTCOME` are not synonymous. An API timeout may be network-related while the **side effect already happened**. Repeat only if idempotency exists or safety is verified.

## 2. A deploy request crossing multiple checkpoints

Suppose a developer requests deploying `orders-api` to `dev` using a specific OCI image digest:

~~~http
POST /v1/deployments HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: deploy-orders-20261201-01
Content-Type: application/json

{
  "service": "orders-api",
  "environment": "dev",
  "image": "registry.example.internal/orders-api@sha256:<valid-digest>"
}
~~~

`<valid-digest>` is an example placeholder for a valid digest, not a literal deployable string. The platform may run these steps:

1. **API authentication and pre-validation:** is the caller allowed to request deploys for this service/environment? Is the `image` field formatted correctly?
2. **Service catalog target resolution:** does the service belong to the team, namespace, and configured golden path? Does the request exceed quota?
3. **Policy engine guardrails:** is the registry approved, does the image meet supply-chain requirements, is approval required?
4. **Worker artifact verification and prep:** does the image digest exist and is the registry reachable?
5. **Worker infrastructure execution:** patch the Deployment or update desired state using least-privilege credentials.
6. **Outcome reconciliation:** has the Deployment observed the image and reached `Ready`?
7. **Operation update:** persist the outcome durably and surface error codes and next actions on the portal.

~~~mermaid
flowchart TD
    A["Deploy request"] --> V{"Schema and input valid?"}
    V -->|No| I["INVALID_INPUT: specify fields to fix"]
    V -->|Yes| P{"Permissions and policy valid?"}
    P -->|No| D["POLICY_DENIED: adjust scope or request approval"]
    P -->|Yes| W["Worker executes with limited privilege"]
    W --> E{"Outcome backed by evidence?"}
    E -->|Succeeded| S["SUCCEEDED"]
    E -->|Transient error, no side effect| T["Bounded RETRY_SCHEDULED"]
    E -->|Outcome unclear| U["VERIFYING: inspect target system"]
    E -->|Platform config defect| O["NEEDS_PLATFORM_ACTION"]
    U --> C{"Reconcile outcome"}
    C -->|Completed| S
    C -->|Not completed, safe to repeat| T
    C -->|Unverifiable, deadline expired| O
    T --> W
~~~

At every step, **a status code from a target system is a signal**, not the final classification. For instance, HTTP `403` can mean the user lacks production permission (**policy/user action**) or the worker's ServiceAccount lacks Kubernetes RBAC permissions due to a platform config bug (**platform action**).

## 3. Transient errors: when does retrying help?

A genuinely transient error is likely to clear **without modifying the request**, such as:

- Brief connectivity interruption to the image registry or Kubernetes API.
- Cloud API returning `429 Too Many Requests` due to temporary rate limits.
- Downstream service returning `503 Service Unavailable` during maintenance or overload.
- A read temporarily missing a newly created resource due to synchronization lag; retry only if the system's contract explicitly documents eventual consistency.
- Worker losing network before initiating a side effect or finding the target temporarily unready without a configuration error.

A retry policy should specify **error conditions, attempt cap, delay between attempts, total deadline, and concurrency limits**. Example:

~~~yaml
retryPolicy:
  retryableErrorCodes:
    - DEPENDENCY_UNAVAILABLE
    - RATE_LIMITED
    - TEMPORARY_NETWORK_FAILURE
  maxAttempts: 5
  initialBackoff: 2s
  multiplier: 2
  maxBackoff: 30s
  fullJitter: true
  totalDeadline: 5m
~~~

This is an **illustrative** configuration, not a mandatory schema for any specific queue/workflow tool. With exponential backoff, the base wait before jitter can be computed as:

\[
b_n = \min(b_{\max}, b_0 \times 2^{n-1})
\]

where `n` is the 1-based retry index. **Full jitter** picks uniformly in `[0, b_n]` to keep thousands of workers from retrying at the exact same instant. If the server returns a valid `Retry-After`, honor the indicated time within system deadlines and quotas; do not always assume it is an integer number of seconds, as HTTP also allows a date/time.

### Retries must be bounded and budgeted

A transient outage can turn into a **prolonged incident**. Once `maxAttempts` or `totalDeadline` is exhausted, do not let the job run indefinitely. Mark a terminal failure or move to an intervention queue while preserving error codes, attempt history, and verification evidence. Developers should see a message like: "Kubernetes API did not respond within the allowed window; the IDP stopped automatic retries and the platform team is investigating."

The retry count is **not** a count of guaranteed-failed side effects. Each attempt may die at different points. Idempotency and external state inspection are required before repeating.

### Retry at the right scope

If repository creation succeeded but deployment failed due to a registry `503`, retry **the image-lookup/deploy step**, rather than restarting the entire service-creation flow from scratch. Step dependencies must be durably persisted so only the necessary steps unlock while verified results remain intact.

## 4. Input errors: when must the user fix the request?

Input errors share one trait: given the same request, environment, and policy, re-running will fail the same way. Examples:

| Situation | Why retrying won't fix it | What the developer can fix |
| --- | --- | --- |
| Missing `service` or invalid environment enum | Fails API schema | Supply valid field/value |
| Malformed image digest | Invalid OCI reference | Provide a valid digest from a real build |
| Image digest missing in approved registry | Artifact not pushed or deleted | Push image, choose an existing digest |
| Template parameters missing required field | Cannot render template config | Fill parameters matching schema |
| Service name already taken by another team | Business identifier collision | Pick a different name or resolve ownership via process |
| Invalid CPU/memory request | Violates schema rules or limits | Adjust resource request within allowed bounds |
| DB config selects unsupported region | Value outside allowed set | Select a supported region |

**Distinguishing invalid data from permissions:** a **non-existent** image is usually an artifact/input error; an image that **exists in an unapproved registry** is a policy error. A registry returning `401/403` during image verification could mean bad worker credentials (platform error) or out-of-scope registry access (policy); inspect the auth source to classify accurately.

A well-designed API checks as many conditions **as early as possible** at intake: schema, enums, template version, ownership, and synchronous policies. For errors caught immediately without creating a job, return `400 Bad Request` or `422 Unprocessable Content` per API contract; crucially, return **machine-readable error codes and exact field paths to fix**.

Example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://platform.example.internal/problems/invalid-image",
  "title": "Image reference is invalid",
  "status": 422,
  "code": "INVALID_IMAGE_REFERENCE",
  "fieldErrors": [
    {
      "path": "image",
      "message": "Use an OCI image by digest from a supported registry."
    }
  ],
  "retryable": false,
  "action": "EDIT_REQUEST"
}
~~~

The JSON above is an **illustrative custom contract** modeled after Problem Details; `code`, `fieldErrors`, `retryable`, and `action` are IDP-defined extensions. When an error surfaces only inside a worker, the operation status API should map it into the same taxonomy so developers never have to decipher a stack trace.

### How to revise a request consistently

Never silently mutate `request_snapshot` on a job that has already run and produced side effects. A clean approach is:

1. The old operation ends in `ACTION_REQUIRED`, preserving error details and already-created artifacts.
2. The developer submits the corrected request via the official endpoint; the platform creates a **new operation** with a new idempotency key or an explicit **revision**.
3. The system re-validates schema, permissions, quota, and policies.
4. Any reusable steps must be verified via resource identifiers/versions rather than blindly trusting that a prior step once `SUCCEEDED`.
5. The portal links the revised operation to the previous one so developers keep full history.

If editing payload inline on a paused operation is supported, enforce state transitions, versioning/concurrency, re-authorization, and an audit log of **who changed which field**; never let an active worker read half-old, half-new config.

## 5. Policy errors: never let retries bypass guardrails

IDPs enforce policies on environments, ownership, quotas, templates, registries, vulnerability thresholds, approvals, and resource provisioning rights. These policies are part of **governed golden paths**, not infrastructure glitches to retry past.

Examples:

- A user on team `orders` only has deploy rights to `dev`, yet requests `production`.
- A service requests a production database without a valid approval.
- CPU request exceeds the team's quota.
- Artifact comes from an unapproved registry.
- Image fails security policy; the developer must rebuild and sign the artifact per org standards.
- A team tries to provision resources into an unmanaged cloud account/region.

### Point to the valid path forward

| Error code | Policy outcome | Appropriate action |
| --- | --- | --- |
| `APPROVAL_REQUIRED` | Execution blocked pending approval | Show approval requirement, authorized approvers/gate, and deadline |
| `ENVIRONMENT_FORBIDDEN` | Caller lacks permission on environment | Pick an allowed environment or request access via process |
| `TEAM_QUOTA_EXCEEDED` | Request exceeds current quota | Reduce request size or apply for quota increase |
| `REGISTRY_NOT_ALLOWED` | Artifact source blocked by policy | Build/push to an approved registry |
| `IMAGE_POLICY_FAILED` | Image fails signing/vulnerability criteria | Fix artifact per policy and resubmit |
| `TENANT_RESOURCE_DENIED` | Attempts to access another tenant's resource | Stop and reject; never suggest ways around authorization |

**Some blocks can be fixed by the user**, such as lowering memory requests. Others require an authorized approver, such as granting production access. Some are hard denials with no "click retry to bypass" option. UX must reflect this distinction rather than turning every `403` into a `Retry` button.

### Permissions can change between intake and execution

A job may sit in a queue for a while. A user was permitted to deploy at `10:00`, had permission revoked at `10:05`, and a worker picked up the job at `10:10`. A decision made at `10:00` cannot stay valid forever.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Store as Job store
    participant Policy as Policy/approval
    participant Worker as Least-privilege worker
    participant Target as Kubernetes / cloud

    Dev->>API: Deploy request
    API->>Policy: Check intake permission
    Policy-->>API: Request allowed
    API->>Store: Persist job/outbox
    API-->>Dev: 202 Accepted + operationId
    Note over Policy: Permissions or policy change while queued
    Worker->>Store: Claim job and load saved intent
    Worker->>Policy: Recheck right before side effect
    alt No longer allowed
        Policy-->>Worker: DENY + reason
        Worker->>Store: BLOCKED_POLICY/FAILED
    else Still allowed
        Policy-->>Worker: ALLOW + decision
        Worker->>Target: Execute via limited workload identity
        Worker->>Store: Persist outcome
    end
~~~

The intake API validates permission to **propose** the operation; the worker validates permission to **execute** it. Check expiration, scope, and approver validity; log policy version and decision in the audit trail. `POLICY_DENIED` must never morph into `TRANSIENT` simply because a developer clicks retry repeatedly.

## 6. Same HTTP status, different actions

Classifying retries solely by HTTP status or exception class is error-prone. Evaluate **operation, failure source, context, and side-effect evidence**.

| Signal | What could it mean? | Handling direction |
| --- | --- | --- |
| `400` / `422` at IDP API | Schema or business-rule violation | Identify exact fields and stop; rarely auto-retry the same payload |
| `401` | Expired user token or broken worker credential | Client re-authenticates if client error; operator fixes workload identity if worker error |
| `403` | User policy denial or broken worker RBAC | If policy: guide approval; if worker RBAC: alert platform |
| `404` | Artifact truly missing, or cross-system sync lag | Classify per API contract and stage; never retry every `404` |
| `409` | Name collision, version conflict, or existing job | Check owner and idempotency; sometimes fix input, sometimes re-read and retry |
| `412 Precondition Failed` | Version/ETag precondition no longer matches | Fetch fresh state, decide whether to update or report conflict |
| `429` | Temporary rate limit | Usually retry honoring `Retry-After` and overall budget |
| `500` / `502` / `503` / `504` | Target system error, gateway error, or timeout | Retry after verifying side effects if safe; escalate on repeated failure |
| Timeout creating resource | May have succeeded while response was lost | `UNKNOWN_OUTCOME`; look up by operation key/resource ID before repeating |
| Kubernetes rollout deadline exceeded | Deployment may already be patched; Pods just not Ready | Inspect Deployment/conditions/image; do not blindly re-patch |
| Persistent invalid TLS certificate | Misconfigured trust or wrong endpoint | Usually a platform/security fix, not endless retries |
| Persistent DNS error for bad hostname | Bad endpoint config or network issue | Separate bad hostname from temporary DNS infra outage using evidence |

You cannot conclude "5xx = retry forever" or "4xx = developer fixes it" in every context. `403` may be policy or platform RBAC; `404` may be eventual consistency or a missing digest; `409` may be a safe-retry conflict. **Per-dependency and per-operation policy** must make the final call.

## 7. Timeouts and unknown outcomes: verify before replaying side effects

Suppose a worker calls `CreateDatabase(serviceId, requestKey)`, the cloud provider creates the database, and the connection drops right before the response arrives. The worker does not know whether the call succeeded. Retrying `CreateDatabase` with a new random name can create two databases and double costs.

~~~mermaid
flowchart TD
    A["Worker calls CreateDatabase"] --> B{"Definitive result received?"}
    B -->|Confirmed success| S["Save resource ID, SUCCEEDED"]
    B -->|Confirmed input/policy error| F["Stop: ACTION_REQUIRED/BLOCKED_POLICY"]
    B -->|Timeout/lost response| U["UNKNOWN_OUTCOME"]
    U --> R["Look up by stable operation key / resource ID"]
    R --> C{"Evidence from target system"}
    C -->|Resource exists matching intent| S
    C -->|Absent, confirmed safe to retry| T["Retry with idempotency, backoff, and deadline"]
    C -->|Indeterminate| H["VERIFYING or NEEDS_PLATFORM_ACTION"]
    T --> A
~~~

Practical rules:

1. Give every operation a **stable operation key**, such as `operationId:stepKey` or a checkable resource name.
2. If the provider supports idempotency keys, reuse the same key across all attempts **for the same intent** and know its retention TTL.
3. If unsupported, perform `get/describe/list` checking ownership/tags, or use `create-or-update` where the API permits.
4. Do not trust an immediate `404` from `get` if the provider is eventually consistent; allow appropriate wait/confirmation windows.
5. Lookup results must match **tenant, service, resource type, and configuration**; finding a same-named resource with a different owner must never be "adopted."
6. When safety cannot be established, stop in `VERIFYING`/`NEEDS_PLATFORM_ACTION` and route to controlled handling instead of retrying endlessly.

The goal is **idempotent business effects**, never assuming a queue or workflow engine makes external APIs exactly-once.

## 8. Designing an explainable failure classifier

A worker should return a **structured result** rather than throwing arbitrary raw exceptions to the portal.

Example internal taxonomy:

~~~yaml
error:
  code: REGISTRY_RATE_LIMITED
  category: TRANSIENT
  source: artifact_registry
  operation: ResolveImageDigest
  retryable: true
  retryAfterSeconds: 20
  outcomeKnown: true
  userAction: NONE
  publicMessage: "Registry is rate-limiting requests; the platform will retry automatically."
  correlationId: "corr_7b2a"
~~~

`outcomeKnown: true` applies here to a **read** digest lookup rate-limited before any write occurred. For timed-out write operations, use `UNKNOWN_OUTCOME` and a dedicated reconciliation path.

### Context-aware classifier pseudocode

The types and adapters below are **pseudocode**, not a specific library API. Production classification tables should be maintained per dependency.

~~~python
def classify_failure(error, context):
    # Known denial from the policy engine.
    if error.kind == "PolicyDenied":
        return Decision(
            category="POLICY_DENIED",
            retry=False,
            action=error.approved_user_action,  # e.g., REQUEST_APPROVAL.
            code=error.safe_code,
        )

    # Validation confirmed the request is invalid.
    if error.kind == "ValidationError":
        return Decision(
            category="INVALID_INPUT",
            retry=False,
            action="EDIT_REQUEST",
            code=error.safe_code,
            field_errors=error.safe_field_errors,
        )

    # Same HTTP status can carry different meanings.
    if error.http_status == 403:
        if context.caller == "worker" and context.target == "kubernetes":
            return Decision(
                category="PLATFORM_DEFECT",
                retry=False,
                action="CONTACT_PLATFORM",
                code="WORKER_RBAC_DENIED",
            )
        return Decision(
            category="POLICY_DENIED",
            retry=False,
            action="REQUEST_ACCESS",
            code="ACCESS_DENIED",
        )

    # Write sent to external system then response lost: effect unknown.
    if error.kind in ("Timeout", "ConnectionLost") and context.may_have_sent_write:
        return Decision(
            category="UNKNOWN_OUTCOME",
            retry=False,           # Do not retry side effect immediately.
            action="VERIFY_EFFECT",
            code="WRITE_OUTCOME_UNKNOWN",
        )

    # Retry only when justified and safe.
    if error.http_status in (429, 502, 503) and context.effect_is_retry_safe:
        return Decision(
            category="TRANSIENT",
            retry=True,
            action="BACKOFF",
            code="DEPENDENCY_TEMPORARY_FAILURE",
            retry_after=error.retry_after,
        )

    return Decision(
        category="NEEDS_TRIAGE",
        retry=False,
        action="CONTACT_PLATFORM",
        code="UNCLASSIFIED_DEPENDENCY_FAILURE",
    )
~~~

In production code, avoid misclassifying **every** Kubernetes `403` as a platform defect. If a worker is intentionally scoped **not** to have access outside its target, a `403` may be defense-in-depth working as intended. Record the job type, allowed target, ServiceAccount, policy decision, and expected RBAC to distinguish "misconfiguration" from "denied request." The pseudocode is intentionally simplified to show why `context` matters.

### Two decision stages

Separate:

- **Root-cause classification:** source, original error code, verifiable evidence, whether side effect occurred.
- **Operational decision:** whether to retry, when, who acts next, what status to show, whether a new revision is allowed.

A `TRANSIENT` error whose **retry budget is exhausted** must stop automatic retries and escalate to the platform; the root cause may remain transient, while the operational decision changes. That keeps reporting accurate ("prolonged registry outage") instead of turning it into "user input error."

## 9. Connecting error classification to the job state machine

For asynchronous operations, `RUNNING/FAILED` alone is insufficient. A clean state machine models both **automatic retries** and **waiting for human action**:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING: Worker claim
    RUNNING --> SUCCEEDED: Result verified
    RUNNING --> RETRY_SCHEDULED: Transient error, retry budget left
    RETRY_SCHEDULED --> RUNNING: Retry time reached
    RUNNING --> VERIFYING: Side-effect outcome unclear
    VERIFYING --> SUCCEEDED: Expected result found
    VERIFYING --> RETRY_SCHEDULED: Verified safe to retry
    VERIFYING --> NEEDS_PLATFORM_ACTION: Unverifiable within deadline
    RUNNING --> ACTION_REQUIRED: Input needs fixing
    RUNNING --> BLOCKED_POLICY: Missing permission or approval
    RUNNING --> NEEDS_PLATFORM_ACTION: Platform defect or retries exhausted
    ACTION_REQUIRED --> FAILED: Close current revision
    BLOCKED_POLICY --> FAILED: Final denial/expired
    BLOCKED_POLICY --> RUNNING: New valid approval, recheck
    SUCCEEDED --> [*]
    FAILED --> [*]
    NEEDS_PLATFORM_ACTION --> FAILED: Closed after investigation
~~~

Here `ACTION_REQUIRED` and `BLOCKED_POLICY` can be intermediate states in an **operation supporting revisions/approvals**, or terminal outcomes for an attempt whose correction opens a separate revision. Pick one consistent contract. Once a job is `FAILED`, never silently move it back to `RUNNING` without an explicit request, version, and audit record.

Crucially, **do not hold a worker idle** while waiting for a user to edit configuration or approve a request. Persist the wait condition, responsible party, and deadline, and return the worker to the pool. When a new fix or approval event arrives, re-authenticate and re-evaluate policy before unlocking the step.

### Persisting decisions to the durable store

Facts to record per step/attempt:

~~~json
{
  "operationId": "op_9c14",
  "step": "resolve_image",
  "attempt": 3,
  "status": "RETRY_SCHEDULED",
  "failure": {
    "category": "TRANSIENT",
    "code": "REGISTRY_RATE_LIMITED",
    "source": "artifact_registry",
    "outcome": "KNOWN_NO_WRITE"
  },
  "nextRunAt": "2026-12-01T09:05:00Z",
  "retryBudgetRemaining": 2,
  "correlationId": "corr_7b2a"
}
~~~

When a worker decides `RETRY_SCHEDULED`, durably persist **the status and retry timestamp** before acking the message. Use a transactional outbox or state-scanning scheduler so retry turns are not lost if the process dies after commit. Consumers must tolerate duplicate deliveries, perform conditional claims, and apply side-effect idempotency. Mark a job succeeded only with execution evidence.

## 10. Designing developer-facing error messages

The platform team should not expect developers to debug stack traces or raw cluster logs. The self-service UI should present **business language, responsible party, and actionable steps**.

| Situation | Message to display | Available action |
| --- | --- | --- |
| Registry rate-limited, retries left | "Registry is temporarily rate-limiting requests; the platform will retry on schedule." | Monitor progress; no need to resubmit |
| Image digest does not exist | "The selected digest was not found in a supported registry." | Select/push a valid image and submit a new revision |
| Missing production deploy permission | "Your team does not have permission to deploy to production." | View access request process or select `dev` |
| Missing approval | "Request is awaiting approval from an authorized role." | View approval status; cannot bypass |
| Worker Kubernetes RBAC misconfigured | "Platform could not execute the request; the platform team received the incident ID." | Track status / link ticket if needed |
| Timeout after DB creation, outcome unclear | "Verifying provisioning outcome to prevent duplicate resources." | Monitor status; avoid re-clicking create |
| Retry budget exhausted | "Dependent service did not recover within the allowed time." | View incident code and next steps from platform |

A standardized error response might look like:

~~~json
{
  "operationId": "op_9c14",
  "status": "ACTION_REQUIRED",
  "error": {
    "code": "INVALID_IMAGE_REFERENCE",
    "category": "INVALID_INPUT",
    "message": "Invalid image digest. Select a digest from a published build.",
    "fieldErrors": [
      {"path": "image", "reason": "EXPECTED_IMMUTABLE_DIGEST"}
    ],
    "retryable": false,
    "action": "EDIT_REQUEST",
    "documentationUrl": "/docs/deployment-images",
    "correlationId": "corr_7b2a"
  }
}
~~~

This is an illustrative API schema. `documentationUrl` should point to real internal documentation in production rather than copying this example verbatim. Never expose sensitive internal hostnames, raw provider exceptions, tokens, secret-containing manifests, or stack traces in user responses.

**UX design rule:** if the IDP knows for sure the user must fix something, the primary button is **Edit request** or **Request approval**, not **Retry**. If the platform is retrying automatically, state when the next attempt is scheduled. If the platform owns the fix, display investigation status and a single tracking ID.

## 11. Who owns the next action?

When classifying errors, shift from "what exception was thrown?" to **"who owns the next step?"**.

| Role | Responsibility | Should not have to do |
| --- | --- | --- |
| **Developer** | Fix parameters, supply valid artifacts, follow access request processes | Read privileged cluster logs to guess infrastructure failures |
| **Approver/owner** | Decide exception/quota requests within delegated scope | Approve via unaudited side channels |
| **Worker/scheduler** | Retry transient errors, reconcile uncertain outcomes, persist state | Bypass policies through repeated retries |
| **Platform operator** | Fix identity/RBAC, catalog mappings, template/platform defects, prolonged provider outages | Tell developers to "just retry until it works" |
| **Security/policy owner** | Clarify denial reasons and governed exception workflows | Downgrade security controls to transient errors for convenience |

A `NEEDS_PLATFORM_ACTION` event should trigger an alert or operations backlog item **through established workflows**, complete with logs/correlation ID and runbook links. Do not automatically email the entire team on every platform error; group by impact and prevent alert storms.

For example, when policy rejects a request due to quota, the developer can request a quota increase. **Granting the new quota** must be a new audited decision—not flipping `retryable=true` and re-running under old authorization. User-fixable policy errors can sometimes be resolved by changing parameters, whereas others are hard stops; the UX must make that difference clear.

## 12. Stopping harmful retry loops and "retry storms"

Automatic retries aid recovery, yet cause secondary outages when misused. Layer your safeguards:

1. **Attempt caps and deadlines:** a job must never occupy workers indefinitely. Size retry budgets per operation type.
2. **Backoff + jitter:** spread retries to avoid hammering a recovering dependency simultaneously.
3. **Honor rate limits:** parse valid `Retry-After` signals and enforce concurrency caps per provider/team.
4. **Per-tenant fairness:** cap concurrent jobs/attempts so one team cannot starve all others.
5. **Circuit breakers or dependency pauses:** when a provider suffers widespread errors, shed load and announce disruption instead of firing millions of retries.
6. **Step-scoped retries:** preserve succeeded steps instead of re-running an entire provisioning chain.
7. **Re-classify before every retry:** if a failure turns out unrecoverable or policy was revoked, stop auto-retrying.
8. **Reconciliation on uncertain side effects:** confirm target state before permitting re-execution.

### A conditional retry policy

~~~python
def should_retry(decision, attempt, operation):
    if decision.category == "UNKNOWN_OUTCOME":
        return False  # Prioritize verify/reconcile.

    if decision.category != "TRANSIENT":
        return False

    if not operation.side_effect_is_retry_safe:
        return False

    if attempt.number >= operation.max_attempts:
        return False

    if operation.deadline_expired:
        return False

    if operation.canceled or not operation.policy_still_allows_execution:
        return False

    return True
~~~

This pseudocode merely separates **retry policy** from failure classification. In production, `policy_still_allows_execution` must query the live policy/approval system and caller permissions rather than reading a stale flag from the payload.

Never "dump errors into a DLQ and forget them." A DLQ or terminal-failure store needs an owner, alerting, retention, failure reasons, inspection tooling, and a **re-drive process that re-validates inputs, policy, and idempotency**. Re-driving after the platform team fixes RBAC can be valid; re-driving a job denied production access without approval is wrong.

## 13. Logging, metrics, and root-cause analysis

Because an IDP serves many teams, one aggregate error rate hides where problems occur. Break metrics down by **category, normalized error code, source, operation type, and environment**; avoid putting high-cardinality labels like `operationId` or `userId` on metrics.

Useful signals:

| Metric/log | What does it show? | Suggested action |
| --- | --- | --- |
| `idp_job_failures_total{category,source,operation}` | How transient, input, policy, and platform failure rates shift | Prioritize real root causes |
| `idp_retry_attempts_total{source,code}` | Is the system hammering a dependency with retries? | Tune backoff/circuit breakers |
| `idp_retry_exhausted_total{operation}` | How many jobs burned through budget without finishing? | Investigate provider and runbooks |
| `idp_unknown_outcome_jobs` | How many writes have unconfirmed side effects? | Reconcile and prevent duplicates |
| `idp_action_required_age_seconds` | Are developers stuck because errors/fixes are unclear? | Improve UX/documentation |
| `idp_policy_denials_total{policy_code}` | Are guardrails causing unnecessary friction? | Review policies and approval paths |
| `idp_platform_action_age_seconds` | How long do platform defects take to resolve? | Improve on-call routing and ownership |
| `idp_job_success_rate` | Are golden paths reliable? | Measure developer impact |

Separate **valid denials** from **service incidents**. A request blocked for exceeding quota must not count the same as an API server outage in platform reliability metrics—though an unusually high policy-denial rate is an important product signal about templates, documentation, or defaults.

Structured logs should include `operationId`, `stepKey`, `attempt`, `correlationId`, `source`, `errorCode`, `category`, `outcomeCertainty`, `policyDecisionId`, and `retryAt` where applicable. Never log tokens, kubeconfigs, secret-bearing bodies, or sensitive exception details; enforce role-based log access.

### Example breakdown

In one week, 500 deploy requests arrive:

- 45 requests are rejected because images live outside approved registries. **Product/policy or build-pipeline issue**: improve templates and docs, do not increase retries.
- 30 requests time out waiting for production approval. **Approval workflow issue**: review ownership, SLAs, and notifications.
- 20 requests hit registry `503` and self-heal within two retries. **Retries delivering value**: track actual added latency.
- 10 requests fail because workers lack scoped Deployment-patch permissions. **Platform issue**: audit RBAC and regression tests.
- 5 requests time out during database creation with unknown outcome. **Side-effect safety issue**: reconcile before re-driving.

These numbers are illustrative. Lumping them together as "110 errors needing retries" misallocates platform effort and risks duplicate resource creation.

## 14. Verifying with realistic scenarios

Tests should validate **action routing**, not merely assert a specific exception type.

| Scenario | Expected classification | What to verify |
| --- | --- | --- |
| Brief registry `503` on read-only digest check | `TRANSIENT` | Backoff applied, retried within deadline, no duplicate request created in portal |
| Registry `429` with `Retry-After` | `TRANSIENT` | Honors schedule, quota, jitter, and concurrency limits |
| Image digest violates schema | `INVALID_INPUT` | Rejected upfront or stopped immediately; `image` field highlighted |
| Image does not exist | `INVALID_INPUT` / `ARTIFACT_NOT_FOUND` | Does not retry endlessly over missing digest |
| Unapproved registry | `POLICY_DENIED` | Does not elevate privileges to pull; shows valid remediation path |
| Developer lacks production permission | `POLICY_DENIED` | Never retries to bypass policy; never leaks other tenants' info |
| Production approval expires while queued | `POLICY_DENIED` | Worker rechecks; refuses execution under expired approval |
| Worker RBAC broken and returns `403` | `PLATFORM_DEFECT` | Alerts platform team; does not tell developer to change image |
| Timeout after DB creation command | `UNKNOWN_OUTCOME` | Lookup by operation key/owner; no duplicate DB created |
| Worker lease expires mid-operation | Needs reconciliation/fencing | Old worker cannot overwrite job store; side effect is idempotent |
| Job exhausts retries past deadline | `NEEDS_PLATFORM_ACTION` or terminal failure | Retries stop; reason surfaced; runbook takes ownership |
| Input edited and resent with old idempotency key | `CONFLICT` per API contract | Never silently mutates payload of an already committed job |
| Provider returns `404` due to sync lag | Context-dependent | Retries only when endpoint contract allows eventual consistency |
| Persistent invalid TLS certificate error | `PLATFORM_DEFECT` | Does not flood failing endpoint with thousands of retries |
| Policy engine unresponsive | `TRANSIENT`/`DEPENDENCY_UNAVAILABLE` fail-closed | Never infers `ALLOW` when authorization cannot be verified |

### Scenario exercises

**Scenario A:** The portal reports `"Create database failed: timeout"`. The developer clicks **Retry** three times, producing four identical databases. Identify the design flaw and fix.

**Hint:** A timeout after a write command is `UNKNOWN_OUTCOME`, not proof nothing was created. Use a stable operation key, provider idempotency where available, resource lookup by tenant/service/owner, attempt caps, and surface `VERIFYING`. The UI must discourage resubmitting identical create requests while outcome is indeterminate.

**Scenario B:** A team gets `403` on every `dev` deploy. The developer has proper portal permissions, yet a new worker ServiceAccount lacks `patch deployments`. Who fixes this?

**Hint:** Compare caller policy against workload permissions. This is an execution-plane configuration defect owned by the platform team, not an image error or developer-fixable issue. Operators must inspect expected RBAC and restore least-privilege permissions—never grant `cluster-admin` as a quick fix.

**Scenario C:** A production database request waited two days for approval. By the time approval arrives, the team's permission to provision production resources was revoked. Can provisioning proceed?

**Hint:** No. Policy and approval conditions must be verified right before the side effect. Prior request acceptance does not grant permanent execution rights; transition the operation to blocked and guide the user through the valid process.

**Scenario D:** The image registry occasionally returns `503`; the platform retries automatically and most jobs succeed within minutes. Yet developers keep filing tickets because the portal flashes `FAILED` after the first failed attempt.

**Hint:** Separate **attempt** state from **operation** state. While retry budget remains, the operation should display `RETRY_SCHEDULED` with the next attempt time; report terminal failure only after recovery paths are exhausted.

## 15. IDP implementation checklist

1. **Stable error taxonomy:** (`TRANSIENT`, `INVALID_INPUT`, `POLICY_DENIED`, `PLATFORM_DEFECT`, `UNKNOWN_OUTCOME`) with normalized dependency codes.
2. **Rich classification context:** operation, step, caller/worker identity, policy, target system, and whether a write may have been sent.
3. **Per-step retry policies:** error allowlist, attempt/deadline limits, backoff + jitter, concurrency caps, and rate-limit compliance.
4. **Deduplication controls:** stable operation keys/idempotency, leases/fencing, post-timeout reconciliation, and no blind write replay.
5. **Timely authorization gates:** check at intake and recheck before side effects; never convert policy denials into auto-retries.
6. **Developer error contract:** safe codes, plain messages, fields to fix, next owner, and actionable guidance.
7. **Durable state:** persist attempt, category, next retry, deadline, audit, and outbox signals before ack; survive restarts.
8. **Platform triage workflow:** identity/RBAC bugs, broken templates, prolonged provider outages, and unknown outcomes have owners, alerts, and runbooks.
9. **Metrics by category/source:** separate platform outages from valid policy denials and developer UX friction.
10. **Boundary testing:** lost responses after side effects, revoked approvals, provider rate limits, bad inputs, duplicate messages, and worker restarts.

### Key takeaways

**Retries help only when the original intent stays valid, the error can recover on its own, and repeating is safe.** For bad inputs, the IDP must pinpoint what the developer needs to fix. For policy rejections, the IDP must protect authorization boundaries and show valid approval or scope changes. For uncertain write outcomes, reconcile before re-executing. Proper failure classification makes golden paths **reliable, understandable, and operable** without turning least-privilege guardrails into an uncontrolled retry loop.
