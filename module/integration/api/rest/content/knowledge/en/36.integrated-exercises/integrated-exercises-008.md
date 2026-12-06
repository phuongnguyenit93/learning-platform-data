# Integrated Exercise: Modeling Approval and Cancellation Workflows Using Business Resources

## 1. Context and Objectives

An internal procurement system lets employees create **purchase requests**, submit them for approval, have managers approve them, and let creators cancel requests when no longer needed. Every decision must be auditable: who acted, when, on which version of the request, and why.

Your task is to design a REST API around **business resources**, instead of merely appending verbs to URLs. This is an **Integrated Exercise** in module **INTEGRATION_API_REST**: connecting resource/URI identification, HTTP methods, and status codes with **OpenAPI contracts, authentication/authorization, idempotency, error handling, concurrency control, and testing in Java/Spring**.

After this exercise, you should be able to explain and implement:

1. **Which resources exist**: purchase request, submission, approval decision, cancellation request; which data represents current state vs. immutable history.
2. **Who is allowed to create which resources**, in which states, and what HTTP status codes the system returns when requests succeed or are rejected.
3. **How to prevent duplicate processing and races** when two actors approve and cancel nearly simultaneously.
4. **How to author API contracts and tests** that integrators can execute independently.

> Exercise scope: a **single-level approval** workflow; once approved, requests cannot be cancelled via this workflow. Real systems may have multi-level approvals, approval revocations, compensations, or post-approval cancellation flows; those are separate rules requiring separate design.

## 2. Business Specification

The system has two primary roles:

- **Requester**: employee who creates and edits draft requests, submits them for approval, and cancels their own requests before approval.
- **Approver**: authorized user who approves pending requests; may not self-approve their own request.

Each purchase request has `requestId`, organization `tenantId`, `requesterId`, item details, amount, currency, status, and `version`. An approval decision or cancellation request must record the actor, timestamp, and reason/comment. History must never be deleted when state changes.

Rules to satisfy:

| Code | Rule |
| --- | --- |
| BR-01 | The creator can edit or submit while the request is `DRAFT`. |
| BR-02 | Only an Approver may approve a `PENDING_APPROVAL` request; cannot self-approve their own request. |
| BR-03 | The Requester may cancel `DRAFT` or `PENDING_APPROVAL` requests and must provide a reason. |
| BR-04 | `APPROVED` and `CANCELLED` are terminal states within this exercise's scope. |
| BR-05 | A request has at most one submission, one successful approval decision, **or** one successful cancellation record in this single-stage flow. |
| BR-06 | Approval and cancellation must be **mutually exclusive** changes, even when invoked concurrently. |
| BR-07 | Retrying the same command with a valid `Idempotency-Key` must not create additional decisions or cancellations. |
| BR-08 | Resources belonging to other organizations cannot be accessed; users must be authenticated and authorized on the specific object. |

Distinguish two concepts: the *status* of a purchase request shows where it currently stands; the *business event/resource* `ApprovalDecision` or `Cancellation` records which decision triggered the state change. Storing only a `status` field loses audit context.

## 3. Identifying Resources Before Designing URLs

A sound model is:

| Resource | Key attributes | Role |
| --- | --- | --- |
| `PurchaseRequest` | `id, tenantId, requesterId, items, amount, currency, status, version` | Main aggregate, showing current state. |
| `Submission` | `id, requestId, submittedBy, submittedAt` | Proof that the request was submitted for approval. |
| `ApprovalDecision` | `id, requestId, decision=APPROVE, decidedBy, comment, decidedAt` | Immutably persisted approval decision. |
| `Cancellation` | `id, requestId, reason, cancelledBy, cancelledAt` | Cancellation record with reason and actor. |

Here `Submission`, `ApprovalDecision`, and `Cancellation` are **child resources with identities**, not just alternative names for `submit()`, `approve()`, and `cancel()` methods. Each `POST` creates a new business record inside the same transaction that updates the aggregate.

Conceptual entity-relationship diagram:

```mermaid
erDiagram
    PURCHASE_REQUEST ||--o| SUBMISSION : "at most one"
    PURCHASE_REQUEST ||--o| APPROVAL_DECISION : "at most one"
    PURCHASE_REQUEST ||--o| CANCELLATION : "at most one"
    PURCHASE_REQUEST {
      uuid id PK
      uuid tenant_id
      uuid requester_id
      string status
      long version
    }
    APPROVAL_DECISION {
      uuid id PK
      uuid request_id FK
      uuid decided_by
      datetime decided_at
    }
    CANCELLATION {
      uuid id PK
      uuid request_id FK
      string reason
      datetime cancelled_at
    }
```

**Design question:** Why not use `POST /requests/{id}/approve` and `POST /requests/{id}/cancel`?

Action-style endpoints can work in practice if clearly documented, but `POST`ing to `/approval-decisions` or `/cancellations` collections explicitly models **the newly created resource**, identifies the outcome via `Location`, enables querying history, tracks who made the decision, and maintains a consistent resource model. No REST rule forces every state transition into a subresource; pick the approach that reflects the domain and stays consistent across the API.

## 4. Drawing the State Machine and Transition Constraints

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create request
    DRAFT --> PENDING_APPROVAL: Create Submission
    DRAFT --> CANCELLED: Create Cancellation
    PENDING_APPROVAL --> APPROVED: Create ApprovalDecision
    PENDING_APPROVAL --> CANCELLED: Create Cancellation
    APPROVED --> [*]
    CANCELLED --> [*]
```

| Current state | Command | Preconditions | Next state | Result if preconditions fail |
| --- | --- | --- | --- | --- |
| `DRAFT` | Edit | Owning Requester, matching version, valid data. | `DRAFT`, version incremented. | 403 / 412 / 422 depending on cause. |
| `DRAFT` | Submit | Requester, matching version, at least one item, valid total amount. | `PENDING_APPROVAL`. | 403 / 412 / 422. |
| `DRAFT` | Cancel | Requester, reason provided, matching version. | `CANCELLED`. | 403 / 412 / 422. |
| `PENDING_APPROVAL` | Approve | Valid Approver, not self-approving, matching version. | `APPROVED`. | 403 / 412 / 409. |
| `PENDING_APPROVAL` | Cancel | Requester, reason provided, matching version. | `CANCELLED`. | 403 / 412 / 409. |
| `APPROVED` | Cancel in this workflow | Disallowed per BR-04. | Unchanged. | 409. |
| `CANCELLED` | Approve | Disallowed per BR-04. | Unchanged. | 409. |

Distinguish two conflict types:

- **`412 Precondition Failed`**: request sends `If-Match: "v2"` while the current version is `"v3"`. The client is acting on a stale copy.
- **`409 Conflict`**: the client holds the latest version yet tries to approve a cancelled request or cancel an approved request; the transition violates business rules.

If the API requires `If-Match` and the client omits it, **`428 Precondition Required`** can express that contract clearly (with corresponding error handling configured). **`403 Forbidden`** indicates missing permissions on the action/resource; never use 409 to mask authorization failures.

## 5. Designing URIs and HTTP Methods

Assuming public prefix `/v1`:

| Method and URI | Meaning | Success result |
| --- | --- | --- |
| `POST /v1/purchase-requests` | Create a purchase request in `DRAFT` state. | 201 + `Location` of new aggregate. |
| `GET /v1/purchase-requests/{id}` | Read status and version. | 200 + body + `ETag`. |
| `GET /v1/purchase-requests?status=PENDING_APPROVAL&limit=20&cursor=...` | Query permitted requests, cursor-paginated. | 200 + `items, nextCursor`. |
| `PATCH /v1/purchase-requests/{id}` | Edit allowed fields while `DRAFT`. | 200 + updated copy or 204. |
| `POST /v1/purchase-requests/{id}/submissions` | Create submission and move to `PENDING_APPROVAL`. | 201 + `Location` of Submission. |
| `POST /v1/purchase-requests/{id}/approval-decisions` | Record approval decision and move to `APPROVED`. | 201 + `Location` of ApprovalDecision. |
| `POST /v1/purchase-requests/{id}/cancellations` | Create cancellation record and move to `CANCELLED`. | 201 + `Location` of Cancellation. |
| `GET /v1/purchase-requests/{id}/approval-decisions/{decisionId}` | Read recorded decision. | 200 if authorized. |
| `GET /v1/purchase-requests/{id}/cancellations/{cancellationId}` | Read cancellation reason and actor. | 200 if authorized. |

Child resources do not expose `DELETE` endpoints because they serve as audit evidence. `DELETE /purchase-requests/{id}` is ill-suited for expressing **business cancellation**: HTTP DELETE removes the association of the target URI per HTTP semantics, whereas cancellation must preserve the aggregate, reason, and audit trail.

For APIs handling confidential data, consider `Cache-Control: private, no-store` on sensitive responses. `ETag` here serves primarily as a precondition to prevent overwriting concurrent updates, not as permission for intermediaries to cache payloads.

## 6. Designing Request/Response Contracts

### 6.1. Creating and Reading a Purchase Request

```http
POST /v1/purchase-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "items": [
    {"sku": "LAPTOP-01", "quantity": 2, "unitPrice": 15000000}
  ],
  "currency": "VND",
  "purpose": "Trang bị máy cho nhóm dự án"
}
```

Illustrative response:

```http
HTTP/1.1 201 Created
Location: /v1/purchase-requests/req-1001
ETag: "v1"
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "req-1001",
  "requesterId": "user-17",
  "status": "DRAFT",
  "version": 1,
  "totalAmount": 30000000,
  "currency": "VND"
}
```

`totalAmount` should be calculated on the server from verified catalog/pricing data; clients must not determine total amounts or `requesterId`. Specify rounding rules and money types (e.g., integer minor units or fixed-scale decimals), avoiding `double` for financial values.

### 6.2. Submitting for Approval

```http
POST /v1/purchase-requests/req-1001/submissions HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "v1"
Idempotency-Key: submit-req-1001-2026-01
Content-Type: application/json

{}
```

```http
HTTP/1.1 201 Created
Location: /v1/purchase-requests/req-1001/submissions/sub-51
Content-Type: application/json

{
  "submissionId": "sub-51",
  "requestId": "req-1001",
  "status": "PENDING_APPROVAL",
  "version": 2
}
```

`version: 2` in the response indicates the updated version of the `PurchaseRequest` aggregate. To get the `ETag` for subsequent `If-Match` calls, the client can `GET /v1/purchase-requests/req-1001` and read `ETag: "v2"` from the **aggregate's representation**. Any `ETag` emitted on creating a `Submission` describes the `Submission` resource itself, not automatically the aggregate's ETag.

### 6.3. Successful Approval

```http
POST /v1/purchase-requests/req-1001/approval-decisions HTTP/1.1
Authorization: Bearer <approver-token>
If-Match: "v2"
Idempotency-Key: approve-req-1001-2026-01
Content-Type: application/json

{"comment": "Chi phí phù hợp ngân sách"}
```

```http
HTTP/1.1 201 Created
Location: /v1/purchase-requests/req-1001/approval-decisions/dec-81
Content-Type: application/json

{
  "decisionId": "dec-81",
  "requestId": "req-1001",
  "decision": "APPROVE",
  "status": "APPROVED",
  "version": 3,
  "decidedBy": "manager-9"
}
```

The API takes `decidedBy` from the authenticated identity, ignoring any value sent in JSON. To record accurate timestamps, the server writes `decidedAt` in the same transaction as the state transition.

### 6.4. Cancelling Another Request While Pending Approval

```http
POST /v1/purchase-requests/req-1002/cancellations HTTP/1.1
Authorization: Bearer <requester-token>
If-Match: "v4"
Idempotency-Key: cancel-req-1002-2026-01
Content-Type: application/json

{"reason": "Không còn nhu cầu mua hàng"}
```

```http
HTTP/1.1 201 Created
Location: /v1/purchase-requests/req-1002/cancellations/can-63
Content-Type: application/json

{
  "cancellationId": "can-63",
  "requestId": "req-1002",
  "status": "CANCELLED",
  "version": 5,
  "reason": "Không còn nhu cầu mua hàng"
}
```

IDs like `req-1001`/`dec-81`/`can-63` and small version numbers are sample data. Use UUID/ULID or your organization's consistent ID scheme in real implementations.

## 7. Preventing Duplicate Retries with `Idempotency-Key`

`POST` is not inherently idempotent in HTTP. If a client submits an approval, times out, yet the transaction actually committed, retrying `POST` must not create a second decision. An idempotency design can include:

1. Require `Idempotency-Key` on commands creating Submission, ApprovalDecision, and Cancellation.
2. Store the key scoped by `tenant + authenticated actor + method + route/target resource` along with a request **fingerprint**; choose a retention TTL per API policy and document it.
3. For a new key, run business checks inside the transaction; create the resource and store its response/`Location` atomically for that key.
4. For the same key and **same payload**, after authenticating/authorizing, return the stored result (e.g., same `201`, `Location`, `version`), even if the purchase request later changed state.
5. For the same key with a **different payload**, return `409` with a dedicated error type; never treat two distinct commands as one.

Deduplication must **not** rely solely on in-memory keys in one instance: multiple replicas require a shared store with unique constraints or equivalent transactional coordination. Retain keys for the documented window; after expiry, state rules and unique constraints still prevent duplicate decisions.

**Evaluation order must be deliberate:** authenticate → authorize → check valid replay by key/fingerprint → if new command, check `If-Match` and state machine → commit. Do not require the client to supply a newer version when merely retrying **the exact same already-committed command**; never skip authorization or allow another user's key to replay their response.

## 8. Handling Concurrent Approval and Cancellation

Suppose request `req-1003` is `PENDING_APPROVAL` at `version=7`. The Approver submits approval and the Requester submits cancellation nearly simultaneously, both carrying `If-Match: "v7"`.

```mermaid
sequenceDiagram
    participant A as Approver
    participant S as Workflow service
    participant R as Requester
    participant DB as Database
    A->>S: POST approval-decisions; If-Match "v7"
    R->>S: POST cancellations; If-Match "v7"
    S->>DB: Approval tx: lock/check version
    DB-->>S: PENDING_APPROVAL, v7
    S->>DB: Insert decision + update APPROVED, v8
    DB-->>S: Commit
    S-->>A: 201 Created; version=8 in body
    S->>DB: Cancellation tx: lock/check version
    DB-->>S: APPROVED, v8
    S-->>R: 412 Precondition Failed
```

When cancellation wins, approval must fail correspondingly; **which side wins depends on which transaction commits first**, not the arrival order at the gateway.

Implementations may choose either mechanism:

- **Optimistic locking**: `version` column with conditional update `WHERE id=? AND version=? AND status=?`; if 0 rows match, re-read state and classify as `412` or `409`.
- **Pessimistic row lock**: `SELECT ... FOR UPDATE` on the aggregate, verify version/status inside the transaction, then insert the event and update status/version before commit.

Either way, **creating ApprovalDecision/Cancellation, updating the aggregate, and recording the idempotency result must share the same transaction boundary** (or equivalent atomic mechanism). Never allow a state where a decision is saved while the aggregate status stays un-updated.

Important database constraints are unique `approval_decisions(request_id)`, unique `cancellations(request_id)`, and unique `submissions(request_id)` in this single-stage model. These backstop application checks rather than replacing the state machine. Do not rely on separate unique constraints alone to make *two different event tables* mutually exclusive; atomic aggregate state updates or row locking are still required.

## 9. Standardized Error Handling

Use `application/problem+json` per RFC 9457 so clients can distinguish validation, permission, and state errors.

Example when a client uses a stale version:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/stale-version",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "The request has changed from version v7 to v8.",
  "instance": "/v1/purchase-requests/req-1003",
  "requestId": "trace-abc"
}
```

Example when a client holds the **latest** version yet breaks state rules:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-transition",
  "title": "Conflict",
  "status": 409,
  "detail": "Cannot cancel a request that has already been approved.",
  "currentStatus": "APPROVED"
}
```

Expected status mapping table:

| Scenario | HTTP code | What the client should do |
| --- | --- | --- |
| Request/record created successfully | **201 Created** | Record `Location` and resource ID. |
| Authorized read of request | **200 OK** | Display state and version; `ETag` if provided. |
| Missing or invalid token | **401 Unauthorized** | Re-authenticate per `WWW-Authenticate` if appropriate. |
| Valid token lacking permission / self-approval | **403 Forbidden** | Do not retry verbatim; display accurate reason/permission error. |
| Resource not found | **404 Not Found** | Check ID; can use 404 to conceal cross-tenant resources per policy. |
| Unsupported HTTP method | **405 Method Not Allowed** | Check `Allow` header and route contract. |
| Invalid state transition | **409 Conflict** | Reload resource and guide user on next valid business action. |
| `If-Match` mismatch | **412 Precondition Failed** | Reload representation/version before deciding again. |
| Missing required `If-Match` | **428 Precondition Required** | Supply precondition per contract. |
| Valid syntax failing business validation | **422 Unprocessable Content** | Fix input, e.g., empty cancellation reason. |
| Rate limit exceeded | **429 Too Many Requests** | Respect `Retry-After` if provided; retry with control. |

Include `requestId`/trace ID for log correlation; never expose stack traces, tokens, other tenants' info, or private history in `detail`. When a caller has a valid `If-Match` yet lacks permission, the server must still reject the action; never let precondition checks bypass authorization.

## 10. Spring Boot / Spring MVC Implementation Pattern

The code below illustrates the HTTP layer contract. It is **not a complete application**: `WorkflowService` must enforce authorization, idempotency, and transactions in the business layer as described above.

```java
import java.net.URI;
import java.security.Principal;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/purchase-requests")
class WorkflowController {
    private final WorkflowService service;

    WorkflowController(WorkflowService service) {
        this.service = service;
    }

    @PostMapping("/{id}/approval-decisions")
    ResponseEntity<ApprovalReceipt> approve(
            @PathVariable UUID id,
            @RequestHeader("If-Match") String ifMatch,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @RequestBody ApproveInput input,
            Principal principal) {

        ApprovalReceipt result = service.approve(
                id, principal.getName(), ifMatch, idempotencyKey, input);

        URI location = URI.create("/v1/purchase-requests/" + id
                + "/approval-decisions/" + result.decisionId());
        return ResponseEntity.created(location).body(result);
    }

    record ApproveInput(String comment) {}
    record ApprovalReceipt(
            UUID decisionId, UUID requestId,
            String decision, String status, long version) {}

    interface WorkflowService {
        ApprovalReceipt approve(
                UUID id, String actor, String ifMatch,
                String idempotencyKey, ApproveInput input);
    }
}
```

Note: the request/response examples above used readable IDs like `req-1001`, whereas the controller uses `UUID`. Choose **one** ID format in your real implementation and reflect it accurately in OpenAPI. Spring by default may return **400** when a required header is absent; to return **428** per this contract, configure an exception handler classifying missing `If-Match` and converting it to Problem Details. Domain errors like stale versions, invalid transitions, and missing permissions also need explicit mappings.

### Service-Layer Transaction Pseudocode

```text
approve(requestId, actor, ifMatch, key, comment):
  authenticate(actor)
  authorize(actor, "APPROVE", requestId)       // check role, tenant, ownership

  if idempotencyStore.hasCommittedResult(key, requestFingerprint):
      return exactPreviouslyCommittedResponse() // same resource and Location

  begin transaction
    request = repository.lockById(requestId)

    if request.version != parseStrongETag(ifMatch):
        fail 412
    if request.status != PENDING_APPROVAL:
        fail 409
    if request.requesterId == actor.id:
        fail 403

    decision = approvalDecisionRepository.insert(
        requestId, actor.id, comment, now()
    )
    request.status = APPROVED
    request.version += 1
    repository.save(request)
    idempotencyStore.recordSuccessAtomically(key, fingerprint, response)
  commit

  return 201 Created + Location(decision.id) + version in response body
```

This is a conceptual algorithm, not directly runnable code. Idempotency storage needs uniqueness constraints and handling for **two concurrent requests arriving with the same key** (e.g., inserting the key inside the transaction before processing, or locking by key), not merely checking `hasCommittedResult`. In distributed systems, post-commit notifications should use a transactional outbox or equivalent; never publish an "approved" event to a message broker before the transaction durably commits.

## 11. Learner Assignment

Work through the design on paper, in OpenAPI, and in your Java/Spring project in order:

1. **Modeling:** diagram the relationships among `PurchaseRequest`, `Submission`, `ApprovalDecision`, and `Cancellation`. Explain why the aggregate and cancellation record are retained after cancellation.
2. **Contract design:** define JSON schemas, methods/URIs, `201`/`Location`, `ETag`/`If-Match`, `Idempotency-Key`, and at least 5 Problem Details cases.
3. **State machine implementation:** implement the 4 states, 4 actions (edit draft, submit, approve, cancel), and permitted roles.
4. **Transactional guarantees:** add version/locking and unique constraints; prove approval and cancellation cannot both succeed.
5. **Contract testing:** write API integration tests with MockMvc or an equivalent HTTP client, running across distinct test principals and tenant datasets.
6. **Operational discussion:** document safe audit logging, correlation IDs, transition-failure metrics, and retry/timeout handling.

### Minimal OpenAPI Skeleton to Extend

```yaml
openapi: 3.0.3
info:
  title: Purchase Request Workflow
  version: "1.0"
paths:
  /v1/purchase-requests/{id}/approval-decisions:
    post:
      summary: Create an approval decision
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
        - name: If-Match
          in: header
          required: true
          schema:
            type: string
          example: '"v2"'
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                comment:
                  type: string
                  maxLength: 1000
      responses:
        '201':
          description: Approval decision created
          headers:
            Location:
              description: URI of the new decision
              schema:
                type: string
        '401':
          description: Unauthenticated
        '403':
          description: Not authorized to approve
        '404':
          description: Visible request not found
        '409':
          description: Invalid state transition or payload-conflicting key
        '412':
          description: Version has changed
        '428':
          description: Missing required If-Match
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

This is a **skeleton** for adding full `requestBody`/`response` schemas and errors, not a complete system OpenAPI specification. In a real spec, detail `application/problem+json`, token rules, pagination, caching, and idempotency key TTLs. `bearerFormat: JWT` only describes the expected token format; the app must still validate signatures, issuer, audience, expiry, and enforce policy-based authorization.

## 12. Acceptance Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| TC-01 | Requester creates a valid request. | 201, new `Location`, `DRAFT`, version = 1. |
| TC-02 | Requester edits while `DRAFT` with valid `If-Match`. | 200, data updated, version incremented. |
| TC-03 | Submit `DRAFT` and retry with same key/payload. | First call 201; retry returns same stored result, only one Submission. |
| TC-04 | Approver (not requester) approves `PENDING_APPROVAL`. | 201, one ApprovalDecision, status `APPROVED`. |
| TC-05 | Requester attempts to self-approve their own request. | 403, no Decision created. |
| TC-06 | Requester cancels `PENDING_APPROVAL` with reason. | 201, one Cancellation, `CANCELLED`. |
| TC-07 | Requester cancels after `APPROVED` using latest version. | 409, no Cancellation created. |
| TC-08 | Approver approves after `CANCELLED` using latest version. | 409, no Decision created. |
| TC-09 | Approve with stale `If-Match`. | 412, state unchanged. |
| TC-10 | Omit `If-Match` when creating Decision. | 428 per designed contract. |
| TC-11 | Two clients concurrently approve/cancel at same old version. | Only one command wins; the other gets 412 or 409 depending on whether precondition or state is checked. |
| TC-12 | Retry with same key but altered payload. | 409 with error type `idempotency-key-reused`; no new record created. |
| TC-13 | Missing token / token lacking permission. | 401 / 403; no cross-tenant data leaked. |
| TC-14 | `GET` resource of another tenant. | 404 or 403 per published policy, no data leaked. |
| TC-15 | Requester submits cancellation with empty reason. | 422, state unchanged. |
| TC-16 | 20 concurrent requests with same key across multiple instances. | One creation succeeds and others replay/respond per contract; only one business record created. |

For TC-11, do not assert only the response status: reload the aggregate, count decisions/cancellations in the database, and verify the audit trail. TC-16 must run as an integration test against a shared idempotency store, not a unit test mocking keys in memory.

## 13. Design Anti-Patterns to Catch

**Allowing `PATCH /purchase-requests/{id} {"status":"APPROVED"}` for all clients.** This lets clients arbitrarily drive state while bypassing roles, transition checks, and audit records. If exposing PATCH, restrict it to allowed fields per status/actor; route business state transitions through dedicated verified commands/resources.

**Using `DELETE` as "cancel" and wiping the record.** Loses audit history and causes confusing 404s for integrating systems referencing the old request. Cancellation in this exercise creates a Cancellation record and updates state.

**Checking status only in the frontend.** Two users can click approve and cancel concurrently; UI checks cannot enforce BR-06. Server-side validation and transactions are required.

**Using an idempotency key without fingerprinting and uniqueness.** Reusing a key with different payloads can return the wrong result, and multiple replicas can still create duplicates. Key storage needs proper scoping and synchronization.

**Trusting actor/tenant fields sent by the client.** Derive actor from the authenticated identity, tenant from access context, and check permissions per aggregate. Never rely solely on coarse roles to allow reading/editing arbitrary requests.

**Returning 400 or 500 for every error.** Clients cannot distinguish bad payloads, missing permissions, stale versions, or invalid states. Use appropriate HTTP status codes and consistent Problem Details.

## 14. Self-Assessment Guide

| Criterion | Max points | Passing condition |
| --- | ---: | --- |
| Resources, URIs, HTTP semantics | 20 | Resources have clear identities; sensible methods/statuses/`Location`. |
| State machine & business rules | 20 | Complete transition coverage and forbidden-case enforcement. |
| Security & auditing | 15 | Owner/tenant checks, approval segregation, actor/timestamp/reason stored. |
| Idempotency & concurrency | 20 | Zero duplicate processing; concurrent approve/cancel cannot both win. |
| OpenAPI & error contract | 15 | Clients understand requests/responses and distinguish 409/412/428/401/403. |
| Integration tests | 10 | Covers happy paths, concurrency, cross-tenant, and retries. |
| **Total** | **100** | **Provable via HTTP exchanges and persisted database state.** |

A strong design for this exercise answers the core question: **"Who did what to the purchase request, under what conditions, and had that command already been processed?"** If you only inspect the current `status` without proving those answers, the model is missing critical business integrity.

## References

- [RFC 9110 — HTTP Semantics (Methods, Status Codes, Conditional Requests)](https://www.rfc-editor.org/rfc/rfc9110).
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
- [RFC 6585 — HTTP 428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585#section-3) *(428 is defined in RFC 6585, section 3)*.
- [OpenAPI Specification 3.0.3](https://spec.openapis.org/oas/v3.0.3.html).
- [Spring Framework — REST Controllers](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller.html).
