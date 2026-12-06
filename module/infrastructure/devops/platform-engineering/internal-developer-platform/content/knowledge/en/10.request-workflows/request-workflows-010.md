# Keeping Approvals and Sensitive Information Consistent Across Portal, CLI, and API

An **Internal Developer Platform (IDP)** typically lets developers scaffold services, provision resources, and deploy through multiple channels: a **developer portal**, a **CLI**, and a **self-service API**. These three channels serve different workflows yet can trigger the exact same action, such as "Provision PostgreSQL for `billing-api` in `staging`."

A dangerous design flaw occurs when the portal displays "Budget approval required," the CLI runs immediately because it skips that check, and the API returns full approval reasons or password-bearing connection strings to anyone who knows a request ID. The experience becomes contradictory, policies are bypassed, and sensitive data leaks across UIs, terminals, automation, or logs.

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the IDP is built as **an internal product**: the service catalog identifies owners, templates/golden paths standardize operations, the self-service API enforces centralized control, and the workflow engine executes and records outcomes. The **Request Workflows** chapter relies on a foundational principle: **approval decisions, request status, and information access must stay consistent regardless of whether users choose the portal, CLI, or API**.

This article covers the data model and trust boundaries, API contracts, role-based display, protecting secrets, handling concurrent state changes, cross-channel testing, and quality metrics. API names, error codes, YAML, and CLI commands below are **design examples**, not official interfaces of a specific IDP product.

## 1. What Does "Cross-Channel Consistency" Really Mean?

**Business consistency does not mean everyone sees the exact same payload.** Requesters, approvers, and platform operators hold different read rights. What must remain identical is **business truth**: which request is pending, what content is being reviewed, who may approve it, when a job may be issued, and what the final outcome is.

| Invariant to Preserve | What May Differ Across Channels |
|---|---|
| Same action, effective inputs, and requester apply the same admission rules | Portal uses forms, CLI uses commands, API uses JSON |
| `PENDING_APPROVAL` never emits an executable provisioning job | How icons, tables, and text statuses are rendered |
| Approval is valid only for the exact request/digest, role, scope, and deadline | Portal Approve button, CLI approve command, API endpoint |
| Approval/denial/expiration decisions are stored and queried from one authoritative source | Short messages vs. detailed JSON fields per permissions |
| No channel receives secrets without authorization | Authorized users get references; others see filtered metadata |
| A request and job keep their IDs across retries | Portal deep link, CLI prints ID, API returns `Location` |
| State transitions obey the same concurrency and idempotency rules | Polling, SSE, or webhooks may have different latencies |

Consistency can be viewed in three layers:

1. **Decision consistency:** all state-mutating commands pass through the same backend authorization, policy, and approval rules.
2. **Data consistency:** one request record and approval evidence have an authoritative source, version, and history; screens never invent separate "real statuses."
3. **Authorized display consistency:** data exposed to each actor is filtered by one shared policy; nothing leaks simply because one client skips hiding a field.

Some views or notifications may update with **eventual consistency**. The API should disclose potential lag while guaranteeing that **Approve/Execute commands decide solely on the latest server-checked state**, never stale portal snapshots.

## 2. Three Channels, One Server-Side Contract

The portal, CLI, and automation systems are **untrusted clients by default**. They can have altered payloads, run outdated versions, hit endpoints directly, or issue concurrent calls.

| Channel | Strength | Characteristic Risk | Proper Responsibility |
|---|---|---|---|
| **Portal** | Guided forms, visual status, approve buttons, explanations | Hiding fields only in frontend; cached stale state; XSS; assuming approver still has rights | Render filtered data, assist preflight, never perform authorization alone |
| **CLI** | Fast interactive work and scripting on laptops | Shell history, terminal recordings, tokens in flags, retries with new keys | Call API with same contract, manage tokens safely, output redacted results |
| **API/SDK** | Large-scale CI/CD and automation integration | Arbitrary payloads, UI bypass, over-privileged service tokens, logging sensitive responses | Authenticate workloads, share schema/decision engine, read only permitted fields |
| **Notification/webhook** | Alerts on changes and external tool integration | Forwarded links, misrouted payloads, duplicate callbacks | Send minimal metadata only; viewers re-authenticate on open |

Architecture must avoid three separate implementations:

~~~text
Portal policy check A
CLI policy check B
API policy check C
~~~

Instead, use:

~~~text
Portal ─┐
CLI    ─┼─> Self-service API / BFF
SDK/CI ─┘      │
               ├─ Authentication + Authorization
               ├─ Action schema + normalization
               ├─ Policy/approval decision
               ├─ Request/approval state store
               ├─ Field-level projection + audit
               └─ Orchestrator / worker / service catalog
~~~

A **Backend-for-Frontend (BFF)** can help the portal manage sessions and presentation, but must never become a bypass around checks enforced on the CLI/API. Both BFF and API gateway must funnel into the same decision authority.

## 3. Who Needs to See What: Roles and Data Classification

A self-service request mixes multiple data types. Do not slap a single "sensitive" label on the entire request and either return everything or block everything.

### 3.1. Classifying by Sensitivity and Purpose

| Information Group | Examples | Handling Rule |
|---|---|---|
| **Business status** | `requestId`, `status`, `actionId`, `submittedAt` | Viewable by relevant actors after authorization |
| **Standard technical parameters** | Environment, resource plan, template version, TTL | Returned within service/tenant scope |
| **Approval reasons and budget** | Cost estimates, data classification tags, exception reasons | Shown only to people with appropriate purpose and authority |
| **Participant identities** | Requester, approver, owning team, personal comments | Filter by role, data minimization, and privacy policy |
| **Internal connection info** | Private endpoint, project/account ID, internal host | Never assume public; authorize by object and sensitivity |
| **Credentials/secrets** | Passwords, tokens, private keys, password-bearing connection strings | **Never store/display in request state, approval payloads, logs, or notifications** |
| **Operational and security data** | Stack traces, cloud principals, permission audits, incident metadata | Only authorized support/investigation roles view needed parts |

**Redaction differs from omission.** Disallowed fields should generally be **omitted from the response** or replaced by a non-revealing status flag. Masks like `****` can inadvertently reveal existence or length if used inconsistently; choose safe, predictable behavior and publish the contract.

### 3.2. Illustrative View Permission Matrix

Assume `billing-api` is an internal service. This table illustrates **configurable permissions**, not a universal rule for every organization:

| Data / Operation | Authorized Requester on Service | Scoped Budget Approver | Authorized Platform Operator | Out-of-Scope User |
|---|---|---|---|---|
| Status, request ID, action | View | View if involved in approval | View per duty | No |
| Normalized config, environment | View permitted fields | View fields needed to decide | View fields needed for support | No |
| Cost estimate / approval reason | View per policy | View decision-relevant parts | View if assigned | No |
| Detailed approver comments | May see summary only | View if authorized by policy | View if assigned | No |
| Error codes / technical progress | View actionable details | Relevant parts only | View authorized logs | No |
| Secret / token values | **Never via request endpoint** | **Never via approval endpoint** | **Never via general audit/GET** | No |
| Submit approval decision | No, unless actor also holds valid authority and policy allows | Yes, after role and separation-of-duties checks | Only if holding matching approval authority | No |
| Export full audit | Not by default | Not by default | Only under dedicated investigation role | No |

Separate three permissions: **create request**, **view request**, and **approve request**. Someone who created a request might lose service permissions; a new manager may gain read access. The API must evaluate current object-level policy rather than treating `requestedBy == currentUser` as the sole rule everywhere.

### 3.3. Field-Level Authorization Is a Backend Policy

Classic mistake:

~~~text
API returns everything: password, privateEndpoint, approvalNotes
Portal hides password via CSS
CLI / curl still reads the entire JSON
~~~

Proper design: the backend constructs a **projection per actor and purpose** before serializing the response. For instance, the requester sees progress, the approver sees `approvalSummary` and costs needing approval, and the operator sees cloud reference IDs for debugging—yet nobody receives passwords via request history endpoints.

Never trust a client-supplied `role=approver` parameter to pick the projection. Actor, role, tenant, and service relationship must come from **trusted sources**.

## 4. Canonical Request Data: Same Intent Regardless of Entry Channel

The portal may auto-fill defaults, the CLI may omit fields, and API clients may send JSON keys in any order. Without backend normalization, the three channels can display or approve different effective content.

Example PostgreSQL provisioning action with effective parameters:

| Field | Value | Source |
|---|---|---|
| `actionId` | `database.postgresql.provision` | Platform registry |
| `actionVersion` | `2` | Published contract version |
| `serviceId` | `billing-api` | Selected by user; backend verifies catalog |
| `environment` | `staging` | Schema and policy |
| `plan` | `medium` | Input, normalized |
| `networkMode` | `private` | Default enforced by action/policy |
| `ownerTeam` | `payments-team` | Pulled from service catalog; client untrusted |
| `estimatedCost` | Backend-calculated value | Cost service; client untrusted |
| `requestDigest` | Hash of normalized intent | Computed and stored by server |

### 4.1. Normalization Invariants

1. **Versioned schemas:** action versions are pinned, with identical validation across portal/CLI/API.
2. **Server-defined defaults:** the portal may preview `private` early, yet the backend enforces and verifies the same default.
3. **Canonical representation:** normalize types, defaults, names, IDs, and outcome-affecting fields before computing the digest.
4. **Enriched metadata:** owner, policy, quota, and cost come from trusted services; never replace outcomes with client-claimed fields.
5. **No silent edits post-approval:** if effective configuration changes, re-evaluate or create a new request/approval version.

Do not include non-intent fields like request timestamp, correlation ID, or JSON key order in fingerprints in ways that trigger false conflicts. Conversely, if `plan` or `environment` changes, **it must register as a different intent**.

### 4.2. How Do Secrets Enter Actions?

Some workflows need credentials to access registries or config managers. Never let users type passwords straight into a form and attach them to `approval.reason` or job payloads. Prefer:

- Scoped **secret references**, e.g., `credentialRef`, authorized and resolved by workers just in time.
- If collecting a new secret is unavoidable, route it into a dedicated secret manager with minimal transit through portal/BFF; the request stores **only the reference**.
- Never treat a masked string `******` as a real value resent when editing a form; model "keep existing secret / replace secret" explicitly.
- Never show secrets to approvers to decide. They need **risk metadata**, not credential contents.

## 5. Single Authority for Approvals and State

Approvals must be governed server-side as a **decision on an explicit request**, never as a local UI flag.

~~~mermaid
flowchart TD
    A["Portal / CLI / SDK"] --> B["Authenticated self-service API"]
    B --> C["Normalize input + version action"]
    C --> D["IAM + service catalog + policy + quota"]
    D -->|DENY| X["Reject + audit reason"]
    D -->|REQUIRE_APPROVAL| E["Save request PENDING_APPROVAL"]
    E --> F["Approval service: approver authentication/authorization"]
    F -->|Deny / expire| G["Terminal state + audit"]
    F -->|Approve| H["Record decision bound to request digest"]
    H --> I["Revalidate current IAM/policy/quota/approval"]
    D -->|ALLOW_AUTO| I
    I -->|Invalid / extra approvals| J["Block, reject or require reapproval"]
    I -->|Admitted| K["Durably store job + outbox"]
    K --> L["Trusted worker identity + provider"]
    L --> M["Postconditions + catalog + audit"]
    E -.-> N["GET request with role-aware projection"]
    K -.-> N
    M -.-> N
    N --> O["Portal view / CLI output / API JSON"]
    P["Secret manager"] -.->|authorized references only| L
~~~

In real systems, there may be a separate BFF, policy engine, or read model, yet **there must never be three independent decision engines** for portal, CLI, and API.

### 5.1. Request Records Must Hold Enough Data to Reconcile

A request should link at minimum:

- Stable `requestId` and scoped `idempotencyKey`.
- Authenticated actor, tenant, service, and action/version.
- Canonical request digest; sourced and versioned metadata as needed.
- `status`, `statusVersion`, created/updated timestamps, and deadlines.
- `policyVersion`, admission result, triggering rules, and reason codes.
- Approval records or references plus required criteria.
- `jobId` only once eligible to create an executable job.
- Results/resource refs, errors, cleanup, and audit/correlation IDs.

### 5.2. Separating Admission from Approval

A request may satisfy baseline permissions yet require human sign-off for cost or data. That does not authorize immediate provisioning job creation.

| Evaluation Result | Request State | Executable Job? |
|---|---|---|
| `ALLOW_AUTO` and mandatory conditions met | `QUEUED` | Yes, after durable persistence |
| `REQUIRE_APPROVAL` | `PENDING_APPROVAL` | **No** |
| `DENY` | `REJECTED` or intake error per contract | No |
| `INDETERMINATE` (transient IAM/policy error) | Not authorized | No |

Clicking Approve fulfills **just one condition**. Before moving `PENDING_APPROVAL → QUEUED`, the platform must re-check the approver, requester permissions, policy, quota, target, and deadlines. No channel may pass `approved=true` to bypass that check.

### 5.3. Illustrative Policy and Projection Contract

One way to prevent client drift is publishing **one shared action, approval, and field-classification model** across backend layers. The YAML below illustrates the concept and is **not an executable schema** for a specific policy engine:

~~~yaml
action:
  id: database.postgresql.provision
  version: 2
  normalization: server-owned
  admission:
    authorization: database.create
    resourceScope: service-and-environment
    policyEngine: central
    approvalRules:
      - reasonCode: STAGING_COST_APPROVAL
        when: "environment == staging && plan == medium"
        approverRole: service-budget-owner
        forbidSelfApproval: true
        bindTo: [requestId, canonicalDigest, approvalScope]
    revalidateBeforeJob:
      - requesterAuthorization
      - serviceOwnership
      - currentGuardrails
      - approvalEvidence
      - quotaAndTarget
      - requestDeadline

requestProjection:
  requester:
    allow: [requestId, status, safeInputs, approvalSummary, resultRef]
  approver:
    allow: [requestId, status, requestDigest, costEstimate, policyReason]
  platformOperator:
    allow: [requestId, status, jobRef, auditRefs, diagnosticSummary]
  otherTenant:
    allow: []

secrets:
  neverReturnFromRequestAPI: [password, accessToken, privateKey]
  workerResolution: authorized-secret-manager-reference
  forbidIn: [approvalPayload, auditLogs, notifications, traceAttributes]
~~~

`allow` lists are only **candidate field scopes**: the backend must still verify tenant, object, purpose, and actor authority on every response. Never assume every platform operator can inspect every diagnostic or that holding a role bypasses object-level authorization.

## 6. Approval Evidence Bound to Immutable Content

Suppose the budget owner approved `medium` PostgreSQL in `staging`, then the requester edits it to `large` or switches the target to production. If approval only recorded `requestId` and a boolean flag, it could be misapplied to unreviewed content.

A trustworthy approval record should contain:

| Field | Example | Meaning |
|---|---|---|
| `approvalId` | `appr_1010` | Unique decision identifier |
| `requestId` | `req_1010` | Links to original intent |
| `requestDigest` | `sha256:...` | Exact content approved |
| `decision` | `APPROVED` or `DENIED` | Outcome |
| `approverPrincipal` | `idp-user-205` | Authenticated identity |
| `approverRole`, `approvalScope` | `budget-owner`, `service/billing-api` | Authority matching risk type |
| `ruleId`, `policyVersion` | `STAGING_COST_APPROVAL`, `p-2026-12` | Why approval was required |
| `decidedAt`, `expiresAt` | UTC timestamps | Prevents using stale decisions |
| `commentRef` or sanitized comment | Reference/metadata | Explains decision when needed |
| `actorAuthContext` (if needed) | Auth event reference | Supports assurance-level auditing |

### 6.1. Approval Rules Applied Across Every Channel

- Approvers must be **authenticated** and hold valid role/scope at decision time.
- For risk types requiring separation of duties, **forbid self-approval**, including via CLI or automation tokens.
- Forbid approving requests that are `REJECTED`, `CANCELLED`, `EXPIRED`, `SUCCEEDED`, or whose payload changed outside contract.
- Approvals must bind to a **server-verified request digest**; client-sent hashes are solely for verification.
- With multiple approvers, store separate evidence per role rather than a single `approved=true`.
- If permissions/ownership or policies change while waiting, re-evaluate—potentially resulting in `REAPPROVAL_REQUIRED`, `REJECTED`, or temporary blocking if dependencies fail.
- Callbacks and approve clicks may repeat; only one effective decision applies under state rules and idempotency.

### 6.2. What Appears on the Approval Screen?

Approvers need sufficient context to decide, yet **never need raw secret values**:

~~~text
Action: Provision PostgreSQL
Service: billing-api
Environment: staging
Plan: medium
Network: private
Estimated monthly cost: backend-computed, with source/timestamp
Request reason: sanitized business context
Policy reason: STAGING_COST_APPROVAL
Deadline: 2026-12-02T09:00:00Z
Canonical request version / digest: displayed for verification
Sensitive credentials: DO NOT DISPLAY
~~~

If sensitive attachments exist, use separate references and read permissions. **Approval emails or chat messages should carry only a minimal summary and a link requiring authentication**, never embedding full payloads or one-click tokens that bypass permission checks.

## 7. Shared API Contract for All Three Channels

A common pattern has all clients call equivalent endpoints:

| Action | Illustrative Endpoint | Mandatory Conditions |
|---|---|---|
| Submit request | `POST /v1/actions/{actionId}/requests` | Authn, normalization, authz, policy, idempotency |
| View status | `GET /v1/requests/{requestId}` | Object-level read rights and projection |
| View history | `GET /v1/requests/{requestId}/events` | Event/field filtering by role |
| View approval context | `GET /v1/requests/{requestId}/approval-context` | Approval rights or appropriate viewing purpose |
| Approve/deny | `POST /v1/requests/{requestId}/decisions` | Approval rights, status/version, deadline, digest |
| Cancel request | `POST /v1/requests/{requestId}/cancel` | Cancel rights, state guard, cleanup tracking |
| Get resource metadata | `GET /catalog/resources/{resourceId}` | Resource-level authorization |
| Access credentials | Secret manager API / dedicated flow | **Independent authorization**, never inferred from viewing request |

Paths are illustrative; a platform could use an API gateway, GraphQL, or separate services. What matters most is **identical business and permission contracts**, not every client hitting the same internal URL.

### 7.1. Creating a Request via API

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 1cd2485b-7254-47dc-b44b-8a680adbc19d
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "staging",
  "resourceName": "billing-report-db",
  "plan": "medium",
  "networkMode": "private",
  "credentialRef": "secret://billing-api/staging/db-bootstrap"
}
~~~

The backend authenticates the actor, verifies `serviceId` against the catalog, authorizes the secret reference by permission/namespace, and evaluates policies. It rejects arbitrary `ownerTeam`, `budgetApproved`, or `isAdmin` fields in the body.

When approval is needed, response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_1010
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_1010",
  "status": "PENDING_APPROVAL",
  "statusVersion": 3,
  "jobId": null,
  "statusUrl": "/v1/requests/req_1010",
  "approval": {
    "reasonCode": "STAGING_COST_APPROVAL",
    "requiredRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  }
}
~~~

Because it is not yet approved, **no executable provisioning job is created**. This state is identical across portal, CLI, and SDK despite presentation differences.

### 7.2. Role-Filtered Status Lookup

~~~http
GET /v1/requests/req_1010
Authorization: Bearer <access-token>
Accept: application/json
~~~

If the requester has view rights, the API may return:

~~~json
{
  "requestId": "req_1010",
  "status": "PENDING_APPROVAL",
  "statusVersion": 3,
  "actionId": "database.postgresql.provision",
  "serviceId": "billing-api",
  "inputs": {
    "environment": "staging",
    "resourceName": "billing-report-db",
    "plan": "medium",
    "networkMode": "private"
  },
  "approval": {
    "status": "PENDING",
    "reasonCode": "STAGING_COST_APPROVAL",
    "requiredRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  },
  "jobId": null,
  "links": {
    "self": "/v1/requests/req_1010"
  }
}
~~~

Omit `credentialRef` from the projection if the viewer does not need to know the secret identifier. If the requester needs confirmation that a secret reference was linked, return `credentialConfigured=true` or credential type without leaking sensitive paths. **Never rely on a frontend "hidden" attribute to protect data already sent to the client.**

### 7.3. Approver Views Filtered Context

~~~http
GET /v1/requests/req_1010/approval-context
Authorization: Bearer <approver-access-token>
~~~

~~~json
{
  "requestId": "req_1010",
  "requestDigest": "sha256:illustrative-digest",
  "status": "PENDING_APPROVAL",
  "statusVersion": 3,
  "decisionContext": {
    "serviceId": "billing-api",
    "environment": "staging",
    "plan": "medium",
    "networkMode": "private",
    "estimatedMonthlyCost": {
      "amount": 180,
      "currency": "USD",
      "estimateVersion": "est-1010"
    },
    "reasonCode": "STAGING_COST_APPROVAL"
  },
  "approval": {
    "requiredRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  }
}
~~~

Costs here are strictly **hypothetical to illustrate the schema**, not real cloud prices. Production systems must use sourced, timestamped estimates since pricing can change while waiting.

### 7.4. Submitting a Decision Against the Reviewed Version

~~~http
POST /v1/requests/req_1010/decisions
Authorization: Bearer <approver-access-token>
Idempotency-Key: 78bc524d-5e3f-426b-9894-4b2d59ba83a5
Content-Type: application/json

{
  "decision": "APPROVE",
  "expectedStatusVersion": 3,
  "requestDigest": "sha256:illustrative-digest",
  "comment": "Fits within current staging budget."
}
~~~

The server enforces `expectedStatusVersion` via **optimistic concurrency**, verifies the actual request digest, approver rights, deadline, and separation-of-duties rules. Clients never decide on their own just because they rendered an Approve button.

If the decision persists successfully:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_1010
Content-Type: application/json

{
  "requestId": "req_1010",
  "approvalId": "appr_1010",
  "status": "REVALIDATING",
  "statusVersion": 4,
  "message": "Decision recorded; re-evaluating conditions before execution."
}
~~~

**Approving does not mean the job runs immediately.** If IAM, quota, policy, or ownership changed, the request may still be blocked, denied, or require re-approval.

Using `If-Match`/ETag instead of `expectedStatusVersion` in JSON is also sensible. On version mismatch, return `409 Conflict` or `412 Precondition Failed` per contract; clients must **reload status before deciding**, never retrying by dropping the guard.

### 7.5. API Never Leaks Out-of-Scope Requests

An actor from another tenant hitting the same endpoint must get `403` or `404` per existence-concealment policy. Never return full details hoping the CLI/portal will hide them. Transient policy errors like `POLICY_UNAVAILABLE` should never be disguised as permanent `NOT_AUTHORIZED` denials.

## 8. Handling Sensitive Information Across the Request Lifecycle

A well-built IDP restricts **where secrets travel**, not just encrypting database columns.

### 8.1. At Input Time

- Portal avoids collecting raw credentials whenever secret references or federated identities work.
- When sensitive inputs are unavoidable, govern DOM handling, autofill, frontend telemetry, validation errors, and session-replay tools.
- CLI avoids `--password mysecret` due to shell history, process lists, and terminal logs; prefer secret references or secure input prompts.
- API/SDK never places secrets in URLs/query strings; enforce TLS, limit request body logging, and validate size/schema.
- Inform users across all channels that sensitive fields will not reappear in history or approval screens.

### 8.2. During Review

Approvers see **business impact and risk**, never secret values. For example, "uses a managed credential in a verified namespace" suffices to decide; printing tokens for approvers is unnecessary.

Never copy the whole form into approval emails or comments. If a user types a secret into `reason`, apply validation, restrict log/notification exposure, and follow sensitive-content handling procedures—never rely solely on regex redaction to catch all secrets.

### 8.3. Inside Workflows/Workers

- Job records store **references and usage scope**, never plaintext credentials.
- Workers verify identity, action/target, and independent secret access rights.
- Resolve secrets only when needed, with **least privilege**, and never emit them to stdout/stderr, traces, message queues, or build artifacts.
- Secrets may need rotation/revocation when jobs cancel or fail; audit those actions without logging values.
- Never assume platform operators may **view** secrets simply because they can **run/troubleshoot** workflows.

### 8.4. In Results and Notifications

A `SUCCEEDED` result should return `resourceId`, catalog URL, and authorized metadata. Credentials use a separate path:

~~~json
{
  "requestId": "req_1010",
  "status": "SUCCEEDED",
  "result": {
    "resourceId": "pg_billing_staging_01",
    "catalogUrl": "/catalog/resources/pg_billing_staging_01",
    "credentialAvailable": true
  }
}
~~~

If a product includes `credentialRef` in results, determine whether that reference itself is sensitive and who may see it. **A reference is not access permission**; the secret manager must still authenticate and authorize when a user or worker retrieves it.

## 9. Portal: Convenient Without Creating Security Bypasses

The portal is how many developers discover golden paths. It should clarify approval reasons and outcomes without serving as the final authority.

### 9.1. Before Submission

Forms should be generated from the **same versioned action schema** used by the CLI/API. Read-only fields and defaults only reduce mistakes; the backend enforces them. If calling `preflight` for quota, permissions, or approval requirements, label it as a **pre-submit estimate** that may change upon actual intake.

Example portal summary:

~~~text
Service: billing-api
Environment: staging
Plan: medium
Connectivity: private
Approval needed: service-budget-owner
Reason: exceeds automatic threshold
Credential: managed reference selected (value hidden)
[Check] [Submit Request]
~~~

### 9.2. After Submission

The portal receives `requestId` and status from the API, rendering a timeline:

~~~text
req_1010
09:00  PENDING_APPROVAL — awaiting budget owner
09:05  APPROVAL_GRANTED — decision recorded
09:05  REVALIDATING — re-checking policy/quota
09:06  QUEUED — execution authorized
09:07  RUNNING — configuring database
09:11  SUCCEEDED — view resource in catalog
~~~

Approver names, costs, or reason text appear only if the actor is permitted to see them. The portal never jumps from "clicked Approve" to `QUEUED`. After a page refresh, fetch live state from the API instead of trusting stale browser state.

### 9.3. Protecting the UI and Login Sessions

- BFF/sessions use secure cookies and proper **CSRF** defenses on state-changing actions.
- Guard against **XSS** and injection when rendering user-entered comments, template metadata, and resource names.
- Never store access tokens, secrets, or sensitive payloads in `localStorage`, URLs, analytics, or crash reports.
- Control caching, browser history, clipboard, and exports; "Copy JSON" must use the **filtered projection**.
- When an actor's permissions change, refresh authorization; never keep showing buttons or sensitive fields from stale role caches. The server remains the mandatory gatekeeper.
- Every approval link opening a screen must **re-authenticate the approver and check current permissions**.

## 10. CLI: Same Policy, Safe in the Terminal

The CLI often runs from laptops, scripts, or CI jobs. A creation command might look like:

~~~text
$ idp db request create \
    --service billing-api \
    --environment staging \
    --plan medium \
    --credential-ref secret://billing-api/staging/db-bootstrap

Accepted: req_1010
Status: PENDING_APPROVAL
Required role: service-budget-owner
Track: https://idp.example.internal/requests/req_1010

$ idp request get req_1010
Status: PENDING_APPROVAL
Deadline: 2026-12-02T09:00:00Z
Job: not started

$ idp request get req_1010 --output json
{ "requestId": "req_1010", "status": "PENDING_APPROVAL", "...": "role-filtered fields" }
~~~

These commands are **hypothetical**, not a verified existing CLI. The CLI must call the same API/SDK rather than bypassing admission or talking directly to workers.

### 10.1. Auth and Tokens

- Use appropriate login flows interactively and workload identity in CI/CD, with properly scoped/audienced tokens.
- Never ask users to pass access tokens via command-line flags, which leak via process lists/history.
- Never print tokens when running `--debug` or when HTTP requests fail.
- Any CLI credential cache must use OS-appropriate secure storage, expirations, and company policies.
- Scripts using automation tokens still require per-action/service/environment authorization; never treat every CI runner as platform admin.

### 10.2. Exit Codes and Status

Avoid confusing "CLI submitted successfully" with "job succeeded":

| Command | Command Success Means | Do Not Infer |
|---|---|---|
| `idp request create` | API accepted request, issued ID | Resource is ready |
| `idp request get` | Status queried and parsed | Job could not have `FAILED` |
| `idp request wait` | Tracked to terminal state per contract | Client timeout means job failed |
| `idp request approve` | Decision recorded by API | Job already passed revalidation and started |
| `idp request cancel` | Cancel request accepted | Cleanup already finished |

CLI `wait` should map exit codes to terminal outcomes with a distinct code for client timeout, always reprinting `requestId` for follow-up. For JSON outputs consumed by scripts, keep field names and statuses stable per contract; **never let `--verbose` dump secrets or full audits**.

### 10.3. Avoiding Secret Leaks in Scripts

Never use `--password` or `--token` with raw values when references exist. Even when reading from files or stdin, check file permissions, CI logs, redirections, and secure deletion; stdin **does not automatically make data secure**. Command histories, pipeline artifacts, and terminal session recorders often retain copies longer than expected.

## 11. API and Automation: No Implicit Privileges

A trustworthy backend subjects CLI, curl, SDK, CI, and portal requests to the exact same policies. **Caller identity** may differ: an authorized workload can trigger certain automated actions, yet cannot act as an approver without explicit delegation rules.

### 11.1. Distinguishing Human Requesters from CI Workloads

| Scenario | Actor to Record | What to Verify |
|---|---|---|
| Developer clicks in portal | Human principal from IdP | Service owner, action, environment |
| Developer uses CLI | Human principal from IdP | Equivalent permissions for same principal/context |
| GitHub/GitLab pipeline calls API | Verified workload identity | Repository, ref, service, environment, scopes |
| Operator acts for another team | Actual operator + delegation context | Delegation rights, scope, expiration |
| Workflow engine provisions resource | Worker workload identity/role | Job passed admission and target valid |

A webhook from a chat tool reporting Approve **does not automatically prove** the person clicking the link is authorized. Route approvers to an authenticated channel or use a callback protocol verifying identity, scope, and anti-replay.

### 11.2. Direct Requests Must Never Bypass the UI

A caller can craft JSON containing `approved=true`, `skipPolicy=true`, or `userRole=admin`. The backend must ignore or reject unknown schema fields and never use them to route execution. Every mutating action must go through the shared **admission gate and state machine**.

When the policy engine is temporarily down, the API must **fail closed** on creating executable jobs: return `POLICY_UNAVAILABLE` or an appropriate wait state, never flipping to `ALLOW_AUTO` just so a CLI script runs uninterrupted.

## 12. Concurrency, Deadlines, and Idempotency Across Channels

A request might sit open in the portal while an approver approves via CLI and an API integration sends cancel. If each channel updates its own cached copy, state diverges.

### 12.1. Same Request: Preserve `requestId` and `statusVersion`

Suppose the portal displays `statusVersion=7`. An approver clicks Approve via CLI, advancing the API to `statusVersion=8`. Moments later, the portal sends a conflicting decision with version 7; the backend must **reject the conflict or require reloading**.

Simplified SQL example:

~~~sql
UPDATE self_service_requests
SET status = 'REVALIDATING',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'PENDING_APPROVAL'
  AND status_version = :expected_status_version
  AND approval_due_at > statement_timestamp();
~~~

This is only **one piece** of the approval operation. Real implementations verify the approver, request digest, deadline, permissions, and persist approval evidence within the proper consistency boundary. Check updated row count; if zero, reload current state and explain the error—**never strip guards to force retries**.

### 12.2. Same Intent: Use Idempotency Keys

If the portal succeeds in sending a request yet loses the HTTP response, retrying with the same `Idempotency-Key` and fingerprint must return **the same request ID** without spawning two approval flows. If a user switches to the CLI to check progress instead of resubmitting, expose `idp request get` with the existing ID.

| Case | Expected Outcome |
|---|---|
| Same key, same actor/scope, same normalized payload | Same request ID and current state |
| Same key but changed `plan`/target | `409 IDEMPOTENCY_KEY_REUSED` |
| Different key but same logical target | Unique target/reservation or reconciliation blocks duplicates |
| Repeated approve callback | Single valid decision/evidence per rules |
| Repeated cancel command | Single cancel/cleanup flow per state machine |
| Late queue event | Never reverts terminal state back to running |

When multiple clients try to "continue the same request," they must operate on **the same ID** and state rather than spawning three independent requests just because UIs differ.

### 12.3. Handling Late Approvals and Policy Changes

Every channel obeys the same deadlines. If the portal still displays an Approve button past `approvalDueAt` due to stale cache, the backend must still reject it. If service ownership changes or policy adds a new approver, the server can mandate re-approval rather than relying on stale `preflight` results.

An approval tied to an older digest/version must never run a modified payload. Separate **policy snapshots for audit** from **active policy enforced at execution time**.

## 13. Caches, Events, and Display Lag

The portal may poll, the CLI may use `GET`, and notifications receive asynchronous messages. They can observe states a few seconds apart. That is not necessarily a bug, provided the contract is clear.

### 13.1. One Write Source, Many Read Views

- **Request state store** is the authority for state transitions.
- **Read models/indexes** can serve fast search; if they lag, expose lag/`lastUpdatedAt` and never use them as the final source for approvals.
- **Outbox/event bus** broadcasts post-commit updates; consumers handle duplicate or out-of-order events.
- **Portal/CLI** execute decisions only against fresh backend-verified versions; client state is purely visual.
- **Audit store** can keep independent retention, yet key events maintain durable links to requests and decisions.

### 13.2. Versioning Prevents UI "Time Travel"

~~~text
Event 1: req_1010 RUNNING, statusVersion=10
Event 2: req_1010 SUCCEEDED, statusVersion=13

If SSE/WebSocket receives Event 2 then Event 1:
  client ignores version 10,
  or refreshes current GET snapshot.
~~~

If a view lags right after a user clicks Approve, return **a post-commit response** containing the new request/status version or offer read-your-writes consistency so clients don't think the decision vanished. Never regress `SUCCEEDED` down to `RUNNING` on a stale event.

### 13.3. Caching Sensitive Data

- For responses holding internal metadata or sensitive approval info, `Cache-Control: no-store` is a clear safe default.
- When using ETag/conditional GET with `private, no-cache` on less sensitive data, the server still verifies authorization **before returning `304 Not Modified`**.
- Never let CDNs/shared caches store one person's view and serve it to another just because `requestId` matches.
- Per-viewer projections require appropriate ETag/cache keys; one request ID does not yield identical representations across roles.
- SSE/webhook pushes should carry only IDs and minimal status; users open authenticated links to fetch filtered projections.

**Never store secrets in browser caches to speed up page loads.** Separating cacheable metadata from independently lifecycle-managed credentials is a vital architectural choice.

## 14. Audit: Proving Decisions Without Exposing Data

Cross-channel consistency requires investigability: who submitted from which channel, who decided, which policy ran, and which worker executed—without dumping secrets into audits.

Illustrative audit event:

~~~json
{
  "eventId": "evt_1010_04",
  "eventType": "APPROVAL_GRANTED",
  "schemaVersion": 1,
  "requestId": "req_1010",
  "approvalId": "appr_1010",
  "actor": {
    "principalId": "idp-user-205",
    "identitySource": "corporate-idp",
    "channel": "cli"
  },
  "action": {
    "actionId": "database.postgresql.provision",
    "serviceId": "billing-api",
    "requestDigest": "sha256:illustrative-digest"
  },
  "decision": {
    "value": "APPROVED",
    "policyVersion": "p-2026-12",
    "ruleId": "STAGING_COST_APPROVAL"
  },
  "occurredAt": "2026-12-01T09:05:00Z",
  "correlationId": "corr_1010"
}
~~~

**`channel=cli` merely notes the entry path**, neither altering authority nor turning the actor into someone else. Post-approval, the job records the requester actor, approval evidence, and executor workload identity separately. Cloud audits may show only the worker service account; the IDP links provider operations/resources back to the origin request.

### 14.1. What to Record vs. Never Record Directly

| Record | Never Record Directly |
|---|---|
| Request ID, action/version, service/tenant, authenticated actor | Raw bearer tokens, cookies, refresh tokens |
| Policy decision/version, reason codes | Secret values, private keys, passwords |
| Approval ID, role/scope, timestamps, request digest | Unfiltered approval comments containing sensitive data |
| Job/step/attempt, worker identity, provider operation ref | Full unfiltered HTTP bodies/headers |
| Resource ID, postconditions, cleanup status | Credentials or secret-bearing connection strings |
| Status/version, event ID, correlation ID | Unnecessary private ticket/document contents |

For investigations, store sensitive documents in a protected vault referenced from audit events rather than copying them across logs. Enforce access controls, exports tracking, retention, alerts, and tamper protection on audits.

### 14.2. Channels May Know Different Identities, Yet Audits Must Stay Truthful

If an operator performs remediation for a requester, audit must record **the operator as actor of the new action**, linked to the original request and delegation scope. Never overwrite `requestedBy` with the operator or claim the requester called the cloud directly when a worker did.

## 15. Common Pitfalls Across Multiple Clients

| Mistake | Consequence | Fix |
|---|---|---|
| Portal requires approval, CLI skips it | Policy bypass | Single server-side admission/policy engine |
| Hiding secrets with CSS while API returns raw values | CLI/curl reads secrets | Backend field-level projection |
| API returns identical objects to every role | Leaks comments, costs, sensitive metadata | Object + field-level authorization |
| Storing `approved=true` locally and issuing job | Missing valid approval evidence | Immutable approval record verified by server |
| Binding approval only to request ID, not digest | Payload mutated post-approval | Bind to canonical request/version |
| Approving from email without re-auth | Forwarded link causes unauthorized approval | Authenticate, check scope, anti-replay |
| CLI passes tokens/secrets as flags | Exposed in process list/history/logs | Workload identity or secret references |
| Automation API defaults to admin rights | CI exceeds service permissions | Scoped tokens and action/resource authz |
| User sees stale data when events arrive late | Portal shows wrong status | `statusVersion`, snapshots, and event ordering |
| Each client computes defaults differently | Approving wrong effective config | Backend normalization and schema versioning |
| Same key, different payload edits old request | Approval reused for new intent | Fingerprinting and `409` |
| Expired approval still enqueues due to UI cache | Executes out of window | Server/worker deadline guards |
| Shared cache keyed only by request ID | Tenant A sees tenant B data | No-store/private, projection-aware authz |
| Full request body enters tracing | Leaks secrets to telemetry | Attribute allowlist and proper redaction |
| GET request advances workflow | Polling causes side effects | Pure read GET; dedicated commands |
| Reporting "Approve succeeded" as resource created | Wrong status | Separate decision, revalidation, queued, running, succeeded |

## 16. Cross-Channel Consistency and Security Test Suite

Manually testing the portal alone is insufficient. Test the same action across **different actors, channels, timing windows**, and sensitive data variants.

### 16.1. Key Test Matrix

| Test Case | Portal | CLI | API/SDK | Mandatory Outcome |
|---|---|---|---|---|
| Same actor creates valid `dev/small` | Submits form | Runs create | POSTs same schema | Same auto decision given equivalent context |
| `staging/medium` exceeds auto threshold | Shows pending approval | Prints `PENDING_APPROVAL` | `202 + jobId=null` | **No** executable job created |
| Actor lacks service permission | Blocked from creating | Command rejected | `403/404` per contract | No channel bypasses |
| Out-of-tenant user GETs request ID | Cannot view page | Cannot fetch | API denies | Zero info leaked |
| Requester views approval context | Appropriate summary | Filtered JSON | Requester projection | No unauthorized notes/secrets leaked |
| Right-role approver views context | Filtered form | Show-approval command | GET approval context | Enough metadata to decide, zero secrets |
| Unauthorized user POSTs decision | Button hidden | Command rejected | `403` | Backend blocks direct calls |
| Self-approval when policy forbids | Blocked | Blocked | Blocked | Unified separation-of-duties rule |
| Payload changed after approval recorded | Form warns | API/CLI reports conflict | Digest mismatch | Stale approval rejected |
| Approval expired while page unrefreshed | Stale button visible | Approve rejected | Server returns error | Not enqueued |
| Concurrent Approve from portal and CLI | One valid transition | Reloads new state | CAS/version | Never emits two jobs |
| Requester retries POST with same key | Returns existing ID | Returns existing ID | Same request ID | No duplicate request/approval |
| Worker receives duplicate event | Final display unaffected | Same status | Job idempotent | No duplicate resource |
| Debug/verbose mode enabled | Not in browser console | Not in stdout | Not in response/logs | Zero secrets leaked |
| GET served via CDN/cache | No tenant mixing | No role mixing | Authz before `304` | No projection leaked |
| Policy engine temporarily errors | Transient notice | Retryable error code | Never auto-allows | No job emitted |
| Secret manager denies access | Safe error shown | Secret not printed | Worker audits error | No alternate-privilege bypass |
| Request transitions `SUCCEEDED` | Valid catalog link | Output includes ID | Filtered JSON result | Secret accessed via separate flow |
| Permissions revoked while waiting | Portal refreshes rights | CLI gets `403` or filtered status | Revalidation blocks | Doesn't run on stale approval |

**"Same decision" assumes actor, target, action version, and policy context are truly equivalent.** A CI workload differs from a human actor and may legitimately get a different decision due to differing permissions; that is not inconsistency.

### 16.2. Testing Data Boundaries

1. **Contract tests:** shared schemas and versions, server defaults, field classification, and stable error codes.
2. **Authorization tests:** object-level and field-level across multi-role requests; zero raw paths bypassing projection.
3. **Approval tests:** right person, scope, digest, deadlines, separation of duties, multi-approvers, and policy changes.
4. **Concurrency tests:** simultaneous approve/cancel calls, optimistic concurrency, duplicate events, and late callbacks.
5. **Secret leakage tests:** scan HTTP responses, CLI stdout/stderr, portal analytics, notifications, and traces/logs for canary secret strings.
6. **Integration tests:** request store, approval store, outbox, workers, and secret manager all obey the same state machine.
7. **End-to-end tests:** permissioned resource access, catalog updates, and audits linking requester–approver–executor.

Use **distinct canary dummy secrets** in test environments to verify they never surface in disallowed channels. Never put real credentials in test fixtures, logs, or report screenshots.

## 17. Measuring Experience Quality and Control Effectiveness

An IDP must measure both **developer experience** and guardrails. Useful metrics:

| Metric | Question to Answer |
|---|---|
| Rate of identical decisions for equivalent inputs/context across clients | Is any client enforcing divergent rules? |
| `PENDING_APPROVAL` rate and p50/p95 approval time | Are approvals creating bottlenecks? |
| Approvals rejected due to stale version/digest | Are clients frequently approving stale data? |
| Jobs blocked by failed revalidation | Are permission/policy changes caught properly? |
| Sensitive field access denials | Are projections and authz enforced accurately? |
| Incidents of secrets appearing in logs/notifications/CLI | Are sensitive data flows leaking? |
| Lag from state commit → visible in portal/CLI/API | How long do cross-channel discrepancies last? |
| Cross-tenant/role cache-mixing incidents | Is read authorization airtight? |
| Duplicate requests created by retries | Is idempotency working? |
| Tickets asking "who needs to approve / what was approved" | Are UI and audits clear enough? |

Break metrics down by action/template version, environment, and actor kind where appropriate, while limiting sensitive metadata and avoiding turning telemetry into an uncontrolled PII store. High stale-approval rejections aren't necessarily bad—they may prove guardrails work; examine UX causes before tuning.

## 18. Rollout Checklist for a New Golden Path

Before adding "Create service," "Provision namespace," "Provision database," or "Create preview environment" to the service catalog, Platform Engineering should verify:

1. **Single authority:** Do portal, CLI, and API share the same backend admission, policy, approval, and state machine?
2. **Action contract:** Are input schemas/versions, defaults, canonical digests, error codes, and statuses unified?
3. **Identities:** Are human principals, CI workloads, approvers, and executors authenticated and recorded separately?
4. **Approvals:** Do approvals bind to request/digest, role, scope, deadline, and policy, blocking self-approval?
5. **Sensitive data:** Which fields represent credentials, costs, private endpoints, private comments, or technical logs?
6. **Projections:** Which fields does each role see across portal, CLI, API, and notifications, and which layer filters them?
7. **Secrets:** Are secret managers/references and separate retrieval flows used to keep secrets out of requests/jobs/audits?
8. **Idempotency:** Do same-key retries return existing requests, reject changed payloads, and protect target uniqueness?
9. **Concurrency:** Do simultaneous approvals, cancellations, and revalidations enforce `statusVersion`/CAS and event dedup?
10. **Latency:** How do caches, ETags, SSE, webhooks, and read models handle stale events?
11. **User-facing API:** Does `GET` enforce object and field authorization, stay side-effect-free, and return clear state/results?
12. **Audit and retention:** Who did what, via which channel, under which policy and worker; how long and securely is data kept?
13. **Tests:** Do suites cover cross-channel matrices, roles, secret leaks, late callbacks, job retries, and policy changes?
14. **DX:** Do errors include codes and remediation steps; do users know where approvals live, when jobs start, and where catalog outcomes reside?

### Applied Exercise: One Request Across Three Channels

An IDP has **"Create preview environment for pull request,"** using mock data, private networking, and a 48-hour TTL. If the request exceeds automatic quota, budget owner approval is required. CI can submit the request, the portal displays it, and the approver decides via CLI or API.

Design a contract for these scenarios:

- **A.** CI submits an over-threshold request; API returns `PENDING_APPROVAL` and `jobId=null`. The service owner's portal must display the same status yet include only fields they are permitted to view.
- **B.** Approver opens the portal and inspects configuration, cost estimate, policy reason, and digest. The same approver's CLI fetching context must receive **identical normalized business content**, without secrets.
- **C.** While the approver reviews, the requester alters `plan` or repository ownership changes. The approve command must validate **current version and active eligibility**, never blindly accepting a stale digest/authorization.
- **D.** An API client in another tenant guesses `requestId` and calls `GET`. The response reveals neither status, comments, private endpoints, nor credentials.
- **E.** The job succeeds; CLI outputs JSON for automation and portal displays the catalog link. Both return **verified resource ID and status**, while secrets are retrieved via an independently authorized flow.

Build an **actor × action × field × channel** matrix, write API examples for `POST`, `GET`, and `approve`, list at least eight cross-channel tests, and explain how to handle notifications arriving with an older version than the current `statusVersion`.

**Maintaining consistency does not mean forcing the portal, CLI, and API to return identical raw screens.** It means preserving **the same business truth, the same approval controls, and the same data-protection policies**, while safely adapting presentation to identity and purpose. When an IDP uses a single authority, immutable request digests, field-level authorization, proper secret management, and versioned state, developers can switch seamlessly across channels without losing context or weakening guardrails.
