# Managing Approval and Denial States When Permissions Change

In the **Tool Authorization and Action Control** chapter of the **SPRING_AI_MCP** module, this lesson explains how to manage **approval, denial, expiration, and revocation** requests when an AI application intends to perform sensitive operations through the **Model Context Protocol (MCP)**. Spring AI helps applications connect MCP Servers/Clients so `ChatClient` can use tools, resources, and prompts under a unified contract. However, the model selecting a tool **does not mean the user or system is authorized to execute that action**.

An assistant might propose `cancel_order`, `refund_payment`, or `delete_customer_record`. A user may submit a request at 09:00, an approver may approve it at 09:05, yet by 09:07 the requester's permissions are revoked, the order changes state, or business policy changes. If the application checks permissions only **when creating the request** or treats `APPROVED` as a perpetual license, it becomes vulnerable to **time-of-check to time-of-use (TOCTOU)** bugs, unauthorized execution, or reusing an approval for a different action.

This lesson builds an auditable **state machine**, separates **approval decision state** from **execution state**, designs multi-checkpoint authorization checks, binds decisions to exact action content, and integrates safely with `ChatClient`/MCP tool callbacks. The running example is **order cancellation**: the model may propose it, an authorized person decides, and the backend cancels only when **all conditions still hold at execution time**.

> **API scope:** Java snippets are architectural examples using Spring Boot, Spring Security, and Spring AI's `@Tool`; several repository, policy engine, and business service classes are application-defined. Registering `@Tool` for MCP Server exposure, creating an MCP Client, and obtaining `ToolContext` must follow the **exact Spring AI / MCP Java SDK version in use**. **MCP does not automatically provide a unified business approval system** simply because it supports tool calling, elicitation, notifications, or Tasks in certain versions. This lesson designs the application/backend approval layer; in-depth academic review and API refactoring are performed in STEP 6 NEW.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **authorization**, **approval**, **consent**, **authentication**, and **confirmation** when calling MCP tools.
2. Design the `PENDING`, `APPROVED`, `DENIED`, `REVOKED`, and `EXPIRED` states of an approval request.
3. Manage execution states `NOT_STARTED`, `CLAIMED`, `SUCCEEDED`, `FAILED`, and `UNKNOWN` separately to avoid confusing approval with business outcome.
4. Bind an approval decision to **requester, approver, tenant, server/tool, target object, argument contents, expiration, and policy revision**.
5. Check permissions at **proposal, approval, and right before execution**; handle permissions changing in between.
6. Prevent **approval replay**, **approval swapping**, post-approval argument tampering, duplicate requests, and **TOCTOU**.
7. Explain why `ToolContext`, MCP `_meta`, tool names, `approvalId`, and model text saying “approved” **are not proof of permission**.
8. Place action gates in the MCP Server/backend rather than relying solely on `ChatClient` prompts.
9. Organize approvals via authenticated UI/APIs with deduplication and controlled auditing.
10. Test permission changes, denials, expirations, concurrency, disconnections, retries, and failure recovery.

## 2. Scenario: an order cancellation request awaiting approval

Suppose a customer support assistant receives:

> “Cancel order DH-1001 and let me know.”

A secure system **should not** let the model call the order-cancellation API directly upon seeing that request. Instead, the flow can be:

1. The authenticated user requests cancellation of `DH-1001`.
2. `ChatClient` selects a **propose cancellation** tool instead of a direct cancellation tool.
3. The MCP Server checks current permissions and order state, creating a time-bounded approval request.
4. A dedicated interface displays the **exact action, order, reason, impact, and deadline** to the approver.
5. An authorized approver chooses **approve** or **deny** over an authenticated channel.
6. The system re-checks permissions and order preconditions right when a worker/handler prepares to execute.
7. Only if every check still passes does the system dispatch an idempotent cancel command.
8. The outcome is recorded separately: **approved** does not equal **canceled successfully**.

```mermaid
sequenceDiagram
    actor User as Requester
    participant Host as Spring AI Host / ChatClient
    participant MCP as MCP Client
    participant Server as MCP Server
    participant Gate as Approval Gate
    actor Approver as Approver
    participant Orders as Order Service

    User->>Host: Request cancellation of DH-1001
    Host->>MCP: Propose-cancellation tool callback
    MCP->>Server: tools/call(propose_order_cancellation)
    Server->>Gate: Check requester + create PENDING
    Gate-->>Server: Approval ID + pending details
    Server-->>Host: PENDING, not yet canceled
    Gate-->>Approver: Display request via trusted UI
    Approver->>Gate: Approve / Deny
    Gate->>Gate: Check approver + current permissions
    alt Denied or permissions changed
        Gate-->>Host: DENIED / REVOKED / EXPIRED
    else Approved
        Gate->>Orders: Revalidate + idempotent cancel
        Orders-->>Gate: Business result
        Gate-->>Host: SUCCEEDED / FAILED / UNKNOWN
    end
    Host-->>User: Status grounded in evidence
```

**Critical control point:** the approval UI, policy service, and business backend **do not operate under the AI model's authority**. The model can describe intent or ask clarifying questions; it must never self-confirm on behalf of an authorized person.

## 3. Five frequently confused concepts

| Concept | Question it answers | Example | Limitation |
|---|---|---|---|
| **Authentication** | Who is making the request? | Verified JWT/OAuth principal | Does not itself prove rights on the order |
| **Authorization** | Does the subject have rights to act on this resource right now? | `orders.cancel` and ownership | Can change over time |
| **Approval** | Did a designated person or system approve **this exact proposal**? | Team lead approves order cancellation | Does not replace authorization |
| **Consent** | Which processing scope did the affected user agree to? | Agreed to share data with the app | Not automatically a business approval |
| **Confirmation** | Did the user confirm they understand the upcoming action? | “Confirm Cancel” button | Does not replace user or approver permissions |

An action may satisfy **authorization** yet still require **approval** because of high risk. Conversely, an **APPROVED** request is still blocked if requester/approver permissions were revoked or the target object is no longer eligible.

**Foundational rule:**

\[
\text{ExecuteAllowed} =
\text{Authenticated}
\land \text{AuthorizedNow}
\land \text{ValidApprovalForExactAction}
\land \text{BusinessPreconditionsNow}
\]

If policy specifies no approval is needed for a given action, `ValidApprovalForExactAction` is replaced by an explicit policy decision **`approvalNotRequired`**—never assume “missing approvalId means already approved.”

### 3.1. Tool annotations are not permission policies

An MCP Tool has `name`, `description`, `inputSchema`, and optionally behavioral hints. Such metadata helps the host/model understand capabilities, **not security decisions**. A tool named `safe_cancel_order` can still delete data. The server must enforce permissions and approval state when handling `tools/call`.

### 3.2. Human approval differs from the model replying “Approved”

A model can output “I have approved the request” even though no approver performed any action. **Never treat conversation text, resource content, or prompt text as an approval event.** Approval must originate from a policy-authorized actor/flow with evidence persisted in a trusted system.

## 4. Designing the state machine for approval decisions

A clean model separates **approval decision** from **execution outcome**. Avoid cramming everything into a single `PENDING/APPROVED/EXECUTED/FAILED/DENIED` enum and misinterpreting terminal states.

### 4.1. Approval states

| State | Meaning | Permits execution? |
|---|---|---|
| `PENDING` | Awaiting decision from an authorized actor | **No** |
| `APPROVED` | Valid approval decision recorded | **Not enough alone**; must still revalidate |
| `DENIED` | Authorized actor rejected the request | **No** |
| `REVOKED` | Approval invalidated due to permission or policy change | **No** |
| `EXPIRED` | Decision or execution window expired per policy | **No** |

**Approval** is a **conditional historical fact**, not a bearer token authorizing the action forever.

Diagram:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Create request
    PENDING --> APPROVED: Valid approver agrees
    PENDING --> DENIED: Approver declines
    PENDING --> REVOKED: Permission or policy changed
    PENDING --> EXPIRED: Timed out
    APPROVED --> REVOKED: Conditions/delegation changed
    APPROVED --> EXPIRED: Approval expired
    DENIED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
    APPROVED --> [*]: Decision consumed per policy
```

This diagram describes **decision logic**. A terminal arrow after `APPROVED` does not guarantee the tool actually ran; execution outcome lives on a **separate axis**.

### 4.2. Execution states

| State | Meaning |
|---|---|
| `NOT_STARTED` | Execution has not yet been claimed |
| `CLAIMED` | An executor atomically claimed the action |
| `SUCCEEDED` | Backend confirmed the side effect succeeded |
| `FAILED` | Backend confirmed terminal failure per contract |
| `UNKNOWN` | Timeout/disconnection; **unclear** whether side effect occurred |

You may add `COMPENSATING`, `COMPENSATED`, or `MANUAL_REVIEW` if your business supports rollback or reconciliation, yet **never assume canceling a Task/RPC automatically rolls back side effects**.

Diagram:

```mermaid
stateDiagram-v2
    [*] --> NOT_STARTED
    NOT_STARTED --> CLAIMED: Atomic claim + preflight PASS
    CLAIMED --> SUCCEEDED: Backend confirms success
    CLAIMED --> FAILED: Backend confirms failure
    CLAIMED --> UNKNOWN: Timeout / lost result
    UNKNOWN --> SUCCEEDED: Reconciliation confirms completed
    UNKNOWN --> FAILED: Reconciliation confirms not executed
    SUCCEEDED --> [*]
    FAILED --> [*]
```

**An approval may remain `APPROVED` in audit logs after the action reaches `SUCCEEDED`**, or move to `CONSUMED` if the system maintains a separate consumption axis. Never overwrite `APPROVED` with `SUCCEEDED` and erase evidence of the approver's decision.

### 4.3. Forbidden state transitions

- `DENIED → APPROVED` by mutating the old status: **forbidden**; open a new request if justified.
- `REVOKED → APPROVED` without re-approval: **forbidden**.
- `EXPIRED → APPROVED` by extending timestamps: **forbidden**.
- `PENDING → CLAIMED` on the execution axis: **forbidden** whenever policy requires approval.
- `APPROVED → SUCCEEDED` merely because `tools/call` returned `HTTP 200`: **forbidden**; must verify backend.
- `UNKNOWN → NOT_STARTED` for infinite retries: **forbidden**; reconcile and enforce idempotency first.

## 5. What scenarios arise when permissions change?

Policies can change **after** a proposal is created:

1. The requester's account is disabled or loses `orders.cancel`.
2. The approver loses `finance_approver` or decision rights on that tenant.
3. The requester switches tenants while the record stays in the old tenant.
4. Policy raises the threshold requiring two-level approval.
5. The order ships, is refunded, or gets locked; it is no longer cancelable.
6. **Separation of duties** rules change: the requester can no longer self-approve.
7. An approval is manually revoked after risk detection.
8. Tool definitions/schemas or downstream servers are swapped.
9. The OAuth token expires while internal permissions remain or shift.
10. Database state changes between check and commit.

To handle these, enforce **checkpoint rules**:

| Checkpoint | Mandatory check | If permissions/conditions change |
|---|---|---|
| Create proposal | AuthN, proposal permission, valid target | Reject immediately; do not create valid `PENDING` |
| Render UI | Permission to view request; disclose only needed data | Hide from unauthorized actors |
| Approve | Approver AuthN, current approval permission, SoD, policy revision, expiry | Reject decision and transition to `REVOKED`/`EXPIRED` per policy |
| Deny | Current decision permission and `PENDING` state | If unauthorized, never record a spoofed `DENIED` by that actor |
| Claim execution | Active approval, current permissions, target, digest, policy | **Fail closed**, invalidate approval |
| Call downstream | Auth, audience, object permissions, business preconditions | Do not emit side effects if conditions fail |
| After timeout | Reconcile outcome via idempotency/reference | `UNKNOWN` until evidence arrives |
| After revoke mid-flight | Attempt cancel/compensation per business contract | Never claim automatic rollback |

**Not every permission change preserves approval state.** If policy binds to a permission revision, the system may transition `PENDING` or `APPROVED` to `REVOKED` to force a fresh proposal. Rules must be explicit—never decide based on an `approved=true` flag.

## 6. Binding approval to the exact action

A valid approval must specify **who**, **what action**, **on which resource**, **with which parameters**, **for how long**, and **under which policy**.

### 6.1. Approval request record

Illustrative application data structure:

```java
package example.approval;

import java.time.Instant;
import java.util.UUID;

public record ApprovalRequestData(
    UUID requestId,
    String requesterSubject,
    String tenantId,
    String mcpServerKey,
    String toolName,
    String targetId,
    String actionDigest,
    String policyRevision,
    Instant createdAt,
    Instant expiresAt
) {}
```

**Fields to get right:**

- `requesterSubject`: taken from verified identity, **not model-generated `userId`**.
- `tenantId`: authenticated/authorized tenant, never trusting self-declared hints.
- `mcpServerKey`: connection/server identified by trusted configuration and transport; not solely `serverInfo.name`.
- `toolName`: original tool name or canonical backend action ID; if host prefixes names, also store **source identity** to prevent alias confusion.
- `targetId`: target object, e.g., `DH-1001`.
- `actionDigest`: fingerprint of canonicalized action content, detecting altered arguments.
- `policyRevision`: policy version at creation; used to detect invalidation, **not a substitute for current permission checks**.
- `expiresAt`: lifetime and/or execution deadline, explicitly anchored to timezone/UTC.

`requestId` **is not a credential**, even though UUIDs are hard to guess. The server must check permissions on the request ID and current subject on every read, decision, and execution call.

### 6.2. Action digest: approve only the exact payload

Suppose the approver consents to:

```json
{
  "server": "orders-mcp",
  "tool": "cancel_order",
  "tenant": "tenant-a",
  "orderId": "DH-1001",
  "reason": "Customer requested cancellation",
  "refundAmount": 0,
  "currency": "VND"
}
```

Later, the model or client changes `orderId` to `DH-9009` or `refundAmount` from `0` to `5000000`. The old `approvalId` **must not authorize** the modified payload.

Design:
1. Normalize arguments into a **stable canonical representation** agreed across the system.
2. Lock action kind, MCP server identity, tool version/contract, and verified tenant.
3. Compute `SHA-256` or HMAC over the **canonical representation** (or store an immutable payload with controlled references).
4. At execution time, execute the stored/approved payload—never trust a fresh payload sent by the model.
5. If any business-meaningful field changes, create a **new proposal** and re-approve.

**Never casually use `Map.toString()` to compute digests.** Map ordering, number formatting, nulls, unicode, and nested objects vary. Use consistent JSON canonicalization (such as RFC 8785–based rules where appropriate), or hash **immutably persisted canonical payload bytes**. Digests do not substitute for signatures/authentication if an attacker can tamper with the database directly.

### 6.3. Never transfer approvals across tools

An approval for `cancel_order` cannot authorize `refund_payment`, even though both take `orderId`. An approval for `orders-mcp` does not automatically apply to `external-orders-mcp` just because both expose the same tool name. Aliases displayed by `ChatClient` can change; bind to **connection identity + original tool identity + contract version**.

### 6.4. Time bounds and single-use limits

Sensitive actions should permit **single-use** approvals only. Persist an execution claim/idempotency key so two executors cannot both run. Keep `expiresAt` short for high-risk actions; never auto-extend on connection drops. Once an approval expires, require a new request per policy rather than mutating timestamps on the old record.

## 7. Designing the two state axes in Java

### 7.1. State enums

```java
package example.approval;

public enum ApprovalState {
    PENDING,
    APPROVED,
    DENIED,
    REVOKED,
    EXPIRED
}
```

```java
package example.approval;

public enum ExecutionState {
    NOT_STARTED,
    CLAIMED,
    SUCCEEDED,
    FAILED,
    UNKNOWN
}
```

Do not merge `APPROVED` and `SUCCEEDED` into one enum. Retaining `APPROVED` after completion preserves audit evidence of the decision; execution state records whether real side effects occurred.

### 7.2. Versioned snapshot

```java
package example.approval;

import java.time.Instant;
import java.util.UUID;

public record ApprovalSnapshot(
    UUID id,
    ApprovalState approval,
    ExecutionState execution,
    long rowVersion,
    String policyRevision,
    Instant expiresAt,
    String actionDigest
) {}
```

`rowVersion` supports optimistic concurrency. `policyRevision` is the **version of business rules**. They differ:

- `rowVersion` increments whenever the approval row is updated.
- `policyRevision` increments whenever permission/approval policy rules change.

### 7.3. Valid state transitions

```java
package example.approval;

public final class ApprovalTransitions {

    private ApprovalTransitions() {}

    public static boolean canDecide(ApprovalState state) {
        return state == ApprovalState.PENDING;
    }

    public static boolean canRequestExecution(
            ApprovalState state,
            ExecutionState execution) {
        return state == ApprovalState.APPROVED
            && execution == ExecutionState.NOT_STARTED;
    }

    public static boolean terminalDecision(ApprovalState state) {
        return state == ApprovalState.DENIED
            || state == ApprovalState.REVOKED
            || state == ApprovalState.EXPIRED;
    }
}
```

These are **minimal logical guards** for unit testing; **they do not cover authentication, expiration, policies, payload digests, or atomic transactions**. Never rely on `canRequestExecution` alone to protect production tools.

## 8. Multi-checkpoint permission checks

A TOCTOU-resistant design verifies permissions **at actual time of use**. However, this is not a claim that a single distributed transaction spans OAuth, policy engine, database, and remote MCP Server.

### 8.1. Three control gates

**Gate A — proposal creation**

- Authenticate principal.
- Check permission **to propose** the action.
- Validate input schema, domain constraints, and existing target object.
- Compute action fingerprint and snapshot policy.
- Persist `PENDING` in a trusted database.

**Gate B — decision**

- Authenticate approver over a trusted UI/API channel.
- Check **current** approval authority by tenant, action, and threshold.
- Check approver differs from requester when **four-eyes** policy requires it.
- Verify record is still `PENDING` and unexpired.
- Verify policy revision, target state, and proposal content remain valid.
- Use a conditional update so at most one decision wins.

**Gate C — execution**

- Load the **persisted** approval and payload; ignore replacement arguments from the model.
- Verify `APPROVED`, unexpired, and unclaimed.
- Re-check requester permissions and approver conditions **under current policy**.
- Re-check object ownership/tenant, order state, action digest, and server/tool identity.
- Claim the work atomically.
- Call the backend with appropriate identity and idempotency key.
- Reconcile actual outcome and record `SUCCEEDED`/`FAILED`/`UNKNOWN`.

```mermaid
flowchart TD
    U[Tool proposal] --> A{Requester still authorized?}
    A -- No --> R1[REJECT proposal]
    A -- Yes --> P[PENDING]
    P --> D{Approver authorized & unexpired?}
    D -- Declines --> NO[DENIED]
    D -- Lost rights/policy changed --> RV[REVOKED]
    D -- Timed out --> EX[EXPIRED]
    D -- Approves --> OK[APPROVED]
    OK --> E{Recheck rights + target + digest}
    E -- Fail --> RV
    E -- Pass --> C[Atomic claim]
    C --> B[Backend idempotent action]
    B --> S[SUCCEEDED / FAILED / UNKNOWN]
```

### 8.2. Re-checking requester and approver

Depending on domain policy:
- The requester may still need permission at execution time.
- The approver may still need their role at execution time.
- If rules changed, prior approvals may be invalidated and require re-approval.
- For **two-tier** approvals, verify two distinct authorized signatures in the right order through a dedicated workflow.

Never assume “previously authorized” means “currently authorized.” Whenever policy requires both parties to retain rights, **revoking either party's permissions** invalidates the approval.

### 8.3. Policy revision is a signal, not the final verdict

`policyRevision` helps detect rule changes, yet:
- Individual entitlements can change without bumping the global policy revision.
- Tenant ownership can change independently of policy revision.
- External policy engines may introduce cache lag.

Therefore, **check revision AND re-evaluate authorization** at the execution gate. If reliable permission state cannot be retrieved, **fail closed** rather than trusting stale cache entries.

## 9. Approvals and denials must flow through trusted channels

### 9.1. Approver UI

An approval screen should display at minimum:

| Field | Example |
|---|---|
| Action | Cancel order |
| Target | `DH-1001` |
| Requester | Verified identity, permitted to view |
| Eligible approver | Policy-designated group |
| Impact | Cancels order; no automatic refund |
| Reason | Buyer requested |
| Server/connection | Verified `orders-mcp` |
| Deadline | Date/time with explicit timezone |
| Conditions | Order unshipped and unlocked |
| Buttons | **Approve** / **Deny** |
| Notice | Permissions and state will be re-checked before execution |

Never show just “Do you agree?” while hiding the **action and resource**. Approvers cannot make meaningful decisions without seeing concrete details, especially for bulk cancellations, fund transfers, or deletions.

### 9.2. Decision REST endpoint (illustrative)

```java
package example.approval;

import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/approvals")
public class ApprovalDecisionController {

    private final ApprovalDecisionService decisions;

    public ApprovalDecisionController(ApprovalDecisionService decisions) {
        this.decisions = decisions;
    }

    @PostMapping("/{id}/decision")
    @PreAuthorize("isAuthenticated()")
    public ResponseEntity<ApprovalView> decide(
            @PathVariable UUID id,
            @RequestBody DecisionRequest request,
            Authentication authentication) {

        ApprovalView view = decisions.recordDecision(
            id, request, authentication
        );
        return ResponseEntity.ok(view);
    }
}
```

`ApprovalDecisionService`, `ApprovalView`, and `DecisionRequest` are **application-built types**, not included in Spring AI. `@PreAuthorize("isAuthenticated()")` is only the **minimum authentication gate**: the service **must** verify approver permissions against the request, tenant, action, SoD, expiry, and policy. Never treat just any logged-in user as allowed to approve.

For cookie-based web UIs, enforce matching **CSRF protection**. For bearer-only APIs, enforce scopes/audience and anti-replay. Audit and rate-limit every decision.

### 9.3. Minimal input contract

```java
package example.approval;

public enum DecisionChoice {
    APPROVE, DENY
}
```

```java
package example.approval;

public record DecisionRequest(
    DecisionChoice choice,
    String reason
) {}
```

Allow only these two explicit choices. Never accept arbitrary `"newStatus":"APPROVED"` and persist it straight to the database. Reject internal statuses like `REVOKED`, `EXPIRED`, or `SUCCEEDED` sent by clients.

### 9.4. MCP elicitation differs from approval authorization

In versions supporting **MCP elicitation**, a server can ask the client/user for information or confirmation. That **does not automatically create a security-bound approval record**.

If using elicitation as UI:
- Authenticate the real actor who responded.
- Display exact impact and permissions.
- Never let the model impersonate the approver.
- Persist decisions with policy version, TTL, and auditing.
- Re-check authorization on the backend before side effects.

An `"accepted"` message in an elicitation reply does not substitute for a policy service decision unless your system explicitly designed and verified that trust path.

## 10. Recording decisions with transactions and optimistic concurrency

**Two approvers** may open the same request: A clicks approve while B clicks deny nearly simultaneously. At most one decision may win.

### 10.1. Conditional update

One design uses a conditional statement like:

```sql
UPDATE approval_requests
SET approval_state = :new_state,
    decided_by = :verified_approver,
    decided_at = :now,
    row_version = row_version + 1
WHERE request_id = :request_id
  AND approval_state = 'PENDING'
  AND row_version = :expected_version
  AND expires_at > :now;
```

This is **illustrative SQL**; ensure table/column names, transactions, and syntax match your real database. `:verified_approver` must come from the authenticated principal, never the request body.

If the update affects **0 rows**:
- Another actor already decided.
- The request expired.
- Policy/revision changed and the service invalidated it.
- Row version differed or the request does not exist.

Never blindly retry by overwriting the prior decision. Return `409 Conflict` or the appropriate state after re-reading, without disclosing records from other tenants.

### 10.2. Proper transaction sequence

1. Begin transaction and load record with version or appropriate lock.
2. Verify decision maker, permissions, and policy conditions.
3. Verify `PENDING` state and expiration.
4. Commit state transition conditionally.
5. Write audit/outbox event **in the same transaction** where appropriate.
6. Only after commit should a worker execute if `APPROVED`.

**Avoid calling downstream side effects directly inside long HTTP-spanning DB transactions** whenever possible: long DB locks, timeouts, and ambiguous state ensue. Use a transactional outbox or idempotent job executor, and re-check in the executor.

### 10.3. Audit trails should be append-only

An event table row might look like:

```json
{
  "requestId": "f9c0d7e6-6f59-4c64-a090-12d13d6ec289",
  "event": "APPROVAL_DENIED",
  "actorSubject": "approver-17",
  "reasonCode": "INSUFFICIENT_BUSINESS_JUSTIFICATION",
  "previousState": "PENDING",
  "newState": "DENIED",
  "policyRevision": "policy-2026-11",
  "occurredAt": "2026-11-28T08:30:00Z"
}
```

This is an **application audit schema**, not an MCP protocol event. Avoid storing tokens, raw prompts, customer data beyond audit needs, or sensitive tool arguments. Critical records should have tamper-resistance/append-only protections per compliance policy.

## 11. Handling permission changes while `PENDING`

Suppose a request is `PENDING` and the approver's permissions are revoked.

### 11.1. If the approver clicks Approve after losing permission

The service must **reject the approval attempt**. Distinguish two cases:

- **Approver lost rights**, yet the request can be routed to someone else: keep `PENDING` and reassign to the right queue if policy allows.
- **Policy/object renders the proposal invalid**: transition to `REVOKED` or `EXPIRED` and require a new proposal.

Never record `DENIED` on behalf of an approver who actually **lacks permission to record a valid denial**. Authorization failure and business denial are **two distinct events**.

### 11.2. If the requester loses permission

If policy requires the requester to remain authorized at decision or execution time, the system may automatically mark pending requests **`REVOKED`**. If workflows allow reassigning to another requester, require an authenticated transfer process—**never directly edit `requesterSubject`** to preserve an old approval.

### 11.3. If policy changes

When rules tighten from single-tier to two-tier approval:
- Never treat an older single approval as satisfying the new rule.
- Either mark `REVOKED` and require re-approval, or route through additional approved workflow steps.
- Record old/new policy revisions and change reason.
- Recompute eligibility via the trusted policy engine.

**Event-driven invalidation** helps catch changes early, yet is insufficient on its own. Events can arrive late or drop, so **every approval and claim attempt must still re-check policy directly**.

## 12. Handling permission changes after `APPROVED`, before `EXECUTION`

This is the most critical TOCTOU scenario.

```mermaid
sequenceDiagram
    actor Approver as Approver
    participant Store as Approval Store
    participant IAM as IAM / Policy
    participant Worker as Executor
    participant Orders as Orders API

    Approver->>Store: APPROVED at T1
    IAM-->>Store: Permission revocation event at T2
    Worker->>Store: Claim at T3
    Worker->>IAM: Recheck requester + approver + policy
    IAM-->>Worker: DENY due to changed permissions
    Worker->>Store: REVOKED / claim rejected
    Note over Worker,Orders: Do NOT send cancel command
```

If permissions change **between the re-check and the backend call**, a race window still exists. Minimize risk by:

- Re-checking right before the side effect using **object ID and version**.
- Having the backend verify permissions on that exact resource at commit time.
- Using conditional updates: `UPDATE orders ... WHERE status='CANCELLABLE' AND version=?`.
- Using short-lived signed authorization snapshots or decision tokens **with proper audience and action binding** if supported, carefully accounting for revocation and TTL.
- Keeping locks/transactions within a single database boundary whenever feasible.
- Across multiple services, using sagas/outboxes and re-enforcing permissions inside the executing service.

**A single check in the MCP Server cannot guarantee atomicity across distributed systems.** The backend performing the side effect is the final line of defense.

### 12.1. If permissions are revoked after the action is already `CLAIMED`

Distinguish four situations:

1. **Downstream request not yet sent:** halt and record `REVOKED`/`FAILED` appropriately.
2. **In flight / running:** attempt cancellation per contract if supported; never promise it stopped.
3. **Downstream already committed:** record the real `SUCCEEDED` outcome and apply business compensation/reversal if allowed.
4. **Lost response:** record `UNKNOWN` and reconcile using idempotency/reference.

Changing an approval state cannot **turn back time** and erase a committed side effect. Audits must preserve the true event sequence.

## 13. Single-execution claim and idempotency

An approval may be picked up twice by executors due to queue retries, service restarts, HTTP timeouts, or two concurrent workers. To avoid duplicate runs:

### 13.1. Atomic claim

```sql
UPDATE approval_requests
SET execution_state = 'CLAIMED',
    claimed_at = :now,
    claimed_by = :worker_id,
    row_version = row_version + 1
WHERE request_id = :request_id
  AND approval_state = 'APPROVED'
  AND execution_state = 'NOT_STARTED'
  AND expires_at > :now
  AND row_version = :expected_version;
```

**SQL conditions prevent duplicate claims**, yet do not replace **authorization and policy re-checks**. Ideally, check within the appropriate transaction/boundary and then claim conditionally. If permissions are revoked concurrently, guard against the executor calling the API once invalidation is known, and ensure the backend checks preconditions too.

### 13.2. Idempotency key

Generate a unique business key for **one approved action**:

```text
idempotencyKey = "approved-cancel:" + requestId
```

This is an **illustrative naming scheme**. If your backend enforces length, format, or security rules, match that contract. The backend must **genuinely support idempotency**: repeating the same key and action returns a consistent result without producing a second side effect.

**Never use `traceId` as an idempotency key** unless a contract guarantees uniqueness and single-operation binding. Trace IDs serve observability; idempotency keys prevent duplicates.

### 13.3. `UNKNOWN` state on timeout

If the `cancel_order` request times out, three possibilities exist:
- Backend never received it.
- Backend received it but has not processed it.
- Backend committed, yet the response was lost.

You cannot infer `FAILED` from a timeout. Record `UNKNOWN`, query status by idempotency key or reference, and transition to `SUCCEEDED`/`FAILED` only with evidence.

## 14. `ApprovalGate` architecture in Spring Boot

This section outlines an **architectural skeleton** decoupling permissions from tool adapters.

### 14.1. Policy interface

```java
package example.approval;

public interface ToolActionPolicy {

    void requireCanPropose(VerifiedCaller requester,
                           ProposedAction action);

    void requireCanDecide(VerifiedCaller approver,
                          ApprovalRecord request,
                          DecisionChoice choice);

    void requireCanExecute(VerifiedCaller executorIdentity,
                           ApprovalRecord request);

    String currentPolicyRevision();
}
```

`VerifiedCaller`, `ProposedAction`, and `ApprovalRecord` are **application-defined domain types** to implement in your project. They must obtain principal/scopes/tenant **from verified authentication mechanisms**, never from tool arguments.

`requireCanExecute` may need to validate persisted requester and approver, current scopes, target object attributes, tenant, latest policy, and executor identity—not just the worker account's permissions.

### 14.2. Proposal service

```java
package example.approval;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class ApprovalGate {

    private final ToolActionPolicy policy;
    private final ApprovalRepository repository;
    private final TrustedCallerResolver callers;
    private final ActionCanonicalizer canonicalizer;

    public ApprovalGate(
            ToolActionPolicy policy,
            ApprovalRepository repository,
            TrustedCallerResolver callers,
            ActionCanonicalizer canonicalizer) {
        this.policy = policy;
        this.repository = repository;
        this.callers = callers;
        this.canonicalizer = canonicalizer;
    }

    public ProposalReceipt proposeCancellation(String orderId) {
        VerifiedCaller requester = callers.requireAuthenticated();

        ProposedAction action =
            ProposedAction.cancelOrder(
                requester.tenantId(), orderId
            );

        policy.requireCanPropose(requester, action);

        String digest = canonicalizer.digest(action);
        ApprovalRecord request = ApprovalRecord.pending(
            UUID.randomUUID(),
            requester,
            action,
            digest,
            policy.currentPolicyRevision()
        );

        repository.insert(request);
        return new ProposalReceipt(
            request.id().toString(),
            "PENDING",
            "Order not yet canceled; awaiting decision from an authorized approver"
        );
    }
}
```

`ApprovalRepository`, `TrustedCallerResolver`, `ActionCanonicalizer`, `ProposedAction`, `ApprovalRecord`, and `ProposalReceipt` are **assumed application-provided components**. Do not treat this as a complete compilable Spring AI sample without implementing those types.

Crucially, `proposeCancellation` **only creates a request**; it does not call the Orders API. Names and messages must be truthful so users do not mistake `PENDING` for a completed action.

### 14.3. Proposal-only `@Tool` method

```java
package example.approval;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderApprovalTools {

    private final ApprovalGate gate;

    public OrderApprovalTools(ApprovalGate gate) {
        this.gate = gate;
    }

    @Tool(
        name = "propose_order_cancellation",
        description = "Propose order cancellation; does NOT cancel immediately"
    )
    public ProposalReceipt propose(
        @ToolParam(description = "Order ID in format DH-1001")
        String orderId
    ) {
        return gate.proposeCancellation(orderId);
    }
}
```

Methods annotated with `@Tool` can be registered with Spring AI `MethodToolCallbackProvider`/MCP Server adapters **per supported version**. **Never register a `cancel_order_now` tool directly mutating the database** when policy requires approval.

An application may choose not to expose any execution tool to the model at all: a worker/backend receives the valid approval event and executes after re-checking. This is often the simplest way to prevent tool calling from crossing approval boundaries.

### 14.4. If an execution tool is mandatory

Some products want the host to call `execute_approved_action` after the user sees `APPROVED`. In that case:
- The model sends only `approvalRequestId`.
- The MCP Server loads the **immutable approved payload** from the DB.
- Verify principal/tenant, server/tool identity, TTL, approval, authorization, and object state.
- Claim once and attach an idempotency key.
- **Reject replacement `orderId` or `amount` parameters from the model.**
- Never let `approvalRequestId` become a bearer token unlocking arbitrary actions.

**The final execution gate must live on the backend** even when host tool callbacks have filters or prompt guardrails.

## 15. Distinguishing `ToolContext` from approval evidence

`ChatClient` can supply host context via APIs such as:

```java
String reply = chatClient.prompt()
    .user("Propose canceling order DH-1001")
    .toolContext(java.util.Map.of(
        "traceId", "req-8c2b4e1f",
        "locale", "vi-VN"
    ))
    .call()
    .content();
```

`ToolContext` is host-side context; it does not automatically become MCP Server metadata. When an adapter forwards entries into `params._meta`, forward only explicitly allowlisted keys (such as trace/locale)—**never forward access tokens, roles, principal objects, or an `approved=true` flag**.

The following values **are not approval proof**:

```json
{
  "approvalId": "e5dc3f5d-f4dd-4ff3-9a47-feb9c8196af2",
  "isApproved": true,
  "approvedBy": "manager",
  "tenantId": "tenant-a"
}
```

Any client can craft that JSON. The server must load approval state from a trusted database, verify the actor and target object, and check current permissions.

**MCP RequestContext/transport context** can give adapters access to the SDK-authenticated principal, though propagation across threads/async calls must be tested. Never treat caller-supplied `_meta["userId"]` as identity.

## 16. Choosing which MCP tools may be exposed to `ChatClient`

The tool set exposed to the model is an **attack-surface reduction layer**, not complete authorization.

### 16.1. Tool callback registration example

```java
package example.host;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistant(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedToolCallbacks) {

        return builder
            .defaultSystem(
                "Only propose sensitive actions through the appropriate tool. "
                + "Never claim success while approval is still pending."
            )
            .defaultToolCallbacks(approvedToolCallbacks)
            .build();
    }
}
```

This assumes the host has **already filtered the provider** to the right tools and your dependency provides `defaultToolCallbacks(...)`. Some Spring AI lines use different APIs like `defaultTools(...)`; do not mix APIs across generations.

Even if `McpToolFilter` exposes only `propose_order_cancellation`, **still protect `cancel_order` directly on the MCP Server if that endpoint exists**. Another MCP Client can invoke `tools/call` directly without passing through the host's filter.

### 16.2. Denials must be reflected accurately in conversation

When a request ends in `DENIED`, `REVOKED`, or `EXPIRED`, `ChatClient` must not “try again with another tool” to please the user. The host should receive standardized statuses and respond accurately:

- `PENDING`: “The request is awaiting approval; the order **has not been canceled**.”
- `APPROVED` with `NOT_STARTED`: “Approved, **not yet confirmed canceled**.”
- `DENIED`: “The request was denied; no cancellation was executed.”
- `REVOKED`: “Permissions or conditions changed; the prior approval is no longer valid.”
- `EXPIRED`: “The request expired; a new proposal must be created.”
- `UNKNOWN`: “Outcome not yet verified; the system is reconciling.”
- `SUCCEEDED`: “The backend confirmed the cancellation succeeded.”

Use the last statement only with evidence from the **business system**, never merely because the model concluded so.

## 17. Multi-tier approvals, separation of duties, and reasoned denials

### 17.1. Separation of duties (SoD)

For high-risk actions, policy may require:
- Requesters cannot self-approve.
- Approvers cannot be beneficiaries of the transaction.
- Two independent people with different roles must both approve.
- Tier-two approval happens only after valid tier-one approval.
- Every approver must still hold permissions at decision time.

**Never implement `approvedByA || approvedByB` when policy requires both.** Maintain records/workflow steps for each tier and allow denial at any stage.

### 17.2. Denial differs from losing permissions

| Scenario | Proper recording |
|---|---|
| Authorized approver selects “Deny” | `DENIED` with actor/reason |
| Unauthorized actor tries clicking Deny | `ACCESS_DENIED` on HTTP request; never record a fake decision |
| Rules change and request is invalid | `REVOKED` with policy event |
| Past deadline | `EXPIRED` with timestamp |
| Requester withdraws request | Optionally `WITHDRAWN` in supporting workflows; never call it denied |
| Backend cancellation fails after approval | `FAILED` on execution; approval audit preserved |

Separating these outcomes keeps operations, reporting, and incident investigations accurate. Never collapse every failure into `DENIED`.

### 17.3. Denial reasons must not leak data

An approver may record a brief business reason such as “Does not meet cancellation criteria.” Never return internal details like risk scores, payment data, sensitive identities, or unauthorized fraud details to other users. Store standardized reason codes and controlled narratives.

## 18. Permission change events and invalidation

An IAM/policy engine might emit events:

```json
{
  "eventType": "PERMISSION_REVOKED",
  "subject": "user-123",
  "tenant": "tenant-a",
  "permission": "orders.cancel",
  "policyRevision": "policy-2026-11-r4",
  "occurredAt": "2026-11-28T08:40:00Z"
}
```

This is an **illustrative internal event schema**, not an MCP notification. The backend can query affected `PENDING`/`APPROVED` approvals and invalidate them early.

### 18.1. Do not rely on events alone

Events can:
- Arrive late.
- Duplicate.
- Arrive out of order.
- Drop temporarily during broker outages.

Therefore:
- Consumers must be idempotent.
- Track event IDs/revisions and apply meaningful state changes only.
- Auto-invalidate when trusted data shows preconditions fail.
- **Every approve/claim attempt must still re-check policy directly.**
- If the policy service is unreachable, **fail closed** according to sensitivity.

### 18.2. Partitioning invalidation lookups

A permission revocation for user A should not blindly invalidate every approval in the tenant unless policy requires it. Index by principal, tenant, action, target, and policy rule. At the same time, do not query solely by user when permissions are revoked at the **group or organization** level: the engine must compute affected requests from the real policy graph.

### 18.3. Never resurrect an approval after permissions are restored

A request marked `REVOKED` due to lost permissions **must not flip back to `APPROVED`** if the user later regains that permission. Create a new proposal or re-run the approval flow. This prevents exploiting stale records whose parameters or target state changed.

## 19. HTTP, MCP transports, and OAuth security

### 19.1. AuthN/AuthZ for Streamable HTTP

When the MCP Server uses HTTP:
- Use HTTPS/TLS and environment-appropriate client authentication.
- Validate access tokens for issuer, audience, expiry, and scopes.
- Never accept tokens meant for downstream APIs as MCP Server tokens.
- Never forward the MCP access token verbatim to another API (**token passthrough**).
- Enforce permissions on every `tools/call`, `resources/read`, or `prompts/get` involving sensitive data.
- Never treat `Mcp-Session-Id`, `ToolContext`, or `_meta` as credentials.
- When browsers/cookies are involved, enforce CSRF and Origin protections; CORS never replaces auth.
- When calling downstream services, use tokens with the right audience/delegation or approved service credentials.

**An approval does not make an expired token valid.** If OAuth permissions are revoked while pending, the executor requires valid execution permissions **at execution time** and must never “fall back” to an admin token to force success.

### 19.2. Over stdio

`stdio` spawns a local process without HTTP OAuth bearer headers, yet still requires:
- Controlling executables and OS file/process permissions.
- Never letting the model alter commands, paths, or launch arguments arbitrarily.
- Supplying least-privilege secrets to the child process.
- Ensuring tool handlers still enforce **approval and business permissions**, never assuming every stdio call is safe.
- Never logging credentials to stdout and corrupting MCP JSON-RPC.

### 19.3. MCP Tasks and long-running actions

If using **MCP Tasks** or a job queue for long-running work, approval may occur before the Task is created or while waiting. In that case:
- Bind the task/job to the approval and principal via a trusted mechanism.
- Never treat a Task ID as a bearer token granting permissions.
- Re-check permissions before real side effects, even if the job was queued while authorized.
- Never assume `tasks/cancel` guarantees rollback.
- Distinguish approval expiry from Task result retention/TTL.

**Do not assume Spring AI or the MCP Java SDK currently provides end-to-end Tasks support.** Always verify versions and capabilities; the approval design in this lesson works cleanly on an application's own job queue as well.

## 20. Test matrix: permission changes, denials, and execution guards

| Code | Scenario | Expected outcome |
|---|---|---|
| AP01 | Authorized user proposes canceling a permitted order | Creates `PENDING`, zero side effects |
| AP02 | Requester lacks proposal permission | Denied before creating approval |
| AP03 | Authorized approver approves unexpired request | `APPROVED`, saves actor and timestamp |
| AP04 | Approver declines | `DENIED`, does not execute cancel |
| AP05 | Unauthorized actor clicks Deny | HTTP/access error; **never writes fake `DENIED`** |
| AP06 | Requester loses permission while `PENDING` | Invalidated/`REVOKED` per policy |
| AP07 | Approver loses permission before clicking Approve | Cannot approve; rerouted or revoked per policy |
| AP08 | Policy revision changes while waiting | Re-evaluates; never blindly accepts old approval |
| AP09 | Permission revoked after `APPROVED`, before claim | **Does not execute**, `REVOKED` or equivalent |
| AP10 | Permission changes after claim, before side effect | Backend/gate blocks if uncommitted; writes audit |
| AP11 | Permission revoked after backend already committed | Records real outcome, compensates per policy; never claims auto-rollback |
| AP12 | Approval expires before decision | `EXPIRED`, Approve no longer valid |
| AP13 | Approval expires before claim | Does not run; never auto-extends |
| AP14 | `orderId` altered after approval | Digest mismatch; rejected |
| AP15 | Amount or tenant altered after approval | Old approval rejected |
| AP16 | Source MCP server or original tool changed | Rejected for alias/source mismatch |
| AP17 | User B uses user A's `approvalId` | Rejected; record not disclosed |
| AP18 | `approvalId` used a second time | Side effect never runs twice |
| AP19 | Two approvers concurrently Approve/Deny | Conditional update; only one decision wins |
| AP20 | Two executors claim concurrently | Only one claim succeeds |
| AP21 | Queue message redelivered | Idempotency prevents duplicate execution |
| AP22 | Backend times out after claim | `UNKNOWN`; reconcile before retry |
| AP23 | Backend returns confirmed business error | `FAILED`; approval audit intact |
| AP24 | Backend confirms canceled | `SUCCEEDED`; accurate result returned |
| AP25 | Policy service unavailable at claim time | Fails closed / bounded retry; never auto-runs |
| AP26 | Permission revocation event arrives late | Direct re-check still blocks |
| AP27 | Duplicate permission revocation event arrives | Idempotent consumer; no corrupt state transition |
| AP28 | Permission restored after `REVOKED` | Does not resurrect old approval |
| AP29 | Two-tier approval required, only one present | Execution blocked |
| AP30 | Requester self-approves when SoD forbids | Rejected |
| AP31 | Model sends `approved=true` in tool arguments | Never accepted as approval |
| AP32 | MCP `_meta` contains `role=admin` | Does not alter permission decisions |
| AP33 | Host tool callback bypassed | MCP Server still protects execution path |
| AP34 | Wrong-audience or missing-scope token | Blocked at HTTP security or backend |
| AP35 | Tool name collision picks wrong server | Never executes with another server's approval |
| AP36 | Approval contains sensitive data | UI/logs filter by permission; zero leaks |
| AP37 | User withdraws pending request | Handled distinctly as `WITHDRAWN` if policy allows |
| AP38 | Approval API targeted by CSRF/replay | Rejected or idempotent per security controls |
| AP39 | MCP stdio process dies mid-operation | Never fakes success; controlled recovery |
| AP40 | Spring AI / MCP SDK upgrade | Backend guards and contract tests still PASS |

### 20.1. Unit testing state transitions

```java
package example.approval;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ApprovalTransitionsTest {

    @Test
    void onlyPendingCanBeDecided() {
        assertTrue(
            ApprovalTransitions.canDecide(ApprovalState.PENDING)
        );
        assertFalse(
            ApprovalTransitions.canDecide(ApprovalState.DENIED)
        );
        assertFalse(
            ApprovalTransitions.canDecide(ApprovalState.REVOKED)
        );
        assertFalse(
            ApprovalTransitions.canDecide(ApprovalState.EXPIRED)
        );
    }

    @Test
    void approvedWithoutClaimCanRequestExecution() {
        assertTrue(ApprovalTransitions.canRequestExecution(
            ApprovalState.APPROVED, ExecutionState.NOT_STARTED
        ));
        assertFalse(ApprovalTransitions.canRequestExecution(
            ApprovalState.APPROVED, ExecutionState.CLAIMED
        ));
        assertFalse(ApprovalTransitions.canRequestExecution(
            ApprovalState.PENDING, ExecutionState.NOT_STARTED
        ));
    }
}
```

These tests verify only **pure Java state logic**; they do not prove policy, transactions, principals, or backend idempotency. Add integration tests for the remaining layers.

### 20.2. Authorization integration tests

A suite with real or simulated Spring Security/DB must:
1. Sign in requester A and approver B with valid identities.
2. Create a cancellation proposal for `DH-1001`; verify `PENDING`.
3. Revoke A's `orders.cancel` or B's approval permission.
4. Invoke the approve endpoint and/or executor claim; confirm zero cancel commands are sent.
5. Test with a newly issued, properly authorized approval to prove the success path is not broken.
6. Verify ownership and tenant scoping across approve, deny, read/status, and execute endpoints.
7. Do not merely mock `Authentication`: for HTTP JWTs, also test decoder/issuer/audience and the authorization service.
8. Use a spy/mock Orders API counting side effects; assert 0 for all denied cases.
9. For duplicate requests, assert side effects are **at most 1** per idempotency contract.
10. Assert audit events record the exact actor, policy version, and reason code.

### 20.3. Timing and concurrency tests

Races to test:
- Two concurrent decisions on the same row version.
- Approver revoked **right after opening the approval form**.
- Policy changes between Gate B and Gate C.
- Backend order status changes between check and commit.
- Queue redelivers while a worker crashes.
- Approval expiry right on the time boundary.
- Downstream response lost after commit.

Never test concurrency by assuming a small `Thread.sleep` reliably triggers a race. Use barriers, fake clocks, database transaction tests, and controllable test doubles to deterministically test interleavings.

## 21. Observability, auditing, and incident response

### 21.1. What to monitor

- New request volume: `PENDING` by action, tenant, and risk tier.
- Rates of `APPROVED`, `DENIED`, `REVOKED`, and `EXPIRED`.
- Time from proposal creation to decision.
- Rejection counts due to permission changes at Gate B/Gate C.
- Counts of digest mismatches, approval replays, and double claims.
- Action counts by `SUCCEEDED`, `FAILED`, and `UNKNOWN`.
- Backend latency, timeout rates, and reconciliation counts.
- Policy revocation event volume and invalidation latency.
- Server rejection rates due to OAuth scope/audience mismatches.
- Decisions requiring escalation or two-tier approval.

**Never monitor approval rate alone.** A fast approval flow that can be bypassed or runs side effects after permission revocation fails security requirements.

### 21.2. Safe audit record sample

```json
{
  "eventId": "audit-6cdd2bd9",
  "approvalId": "f9c0d7e6-6f59-4c64-a090-12d13d6ec289",
  "traceId": "req-8c2b4e1f",
  "action": "cancel_order",
  "serverKey": "orders-mcp",
  "actorType": "APPROVER",
  "actorRef": "pseudonymous-approver-17",
  "fromState": "PENDING",
  "toState": "APPROVED",
  "policyRevision": "policy-2026-11",
  "reasonCode": "APPROVED_BY_AUTHORIZED_ACTOR",
  "recordedAt": "2026-11-28T08:50:00Z"
}
```

Never store raw OAuth tokens, private keys, full chat transcripts, payment card data, or unnecessary arguments. Store the action digest and a masked/bounded snapshot per retention policy to prove decisions bound to exact content.

### 21.3. Runbook when unauthorized execution is detected

1. Lock/disable the affected tool execution path via policy or feature flag.
2. Halt new workers from claiming risky actions.
3. Separate committed actions, in-flight jobs, and unverified outcomes.
4. Revoke credentials if exposure or misuse is suspected; never leak tokens in incident reports.
5. Reconcile every `approvalId` against `idempotencyKey` and backend transactions.
6. Assess compensation options and user impact.
7. Fix policy, callback adapters, state transitions, or concurrency logic.
8. Add negative tests for permission changes and approval replay.
9. Re-enable only once backend gates and audits prove safe.

Never “tighten the prompt” and declare the incident resolved.

## 22. Lab exercise: order cancellation with approval and permission revocation

**Context:** A Spring AI application uses `ChatClient` to call an `orders-mcp` MCP Server. Tool `propose_order_cancellation` allows proposing cancellation; a manager approves in a UI; a worker executes via the Orders API after checking permissions.

**Tasks:**

1. Create both `ApprovalState` and `ExecutionState` enums and explain why they are independent.
2. Define a record holding request ID, requester, tenant, server/tool, target, digest, policy revision, and TTL.
3. Implement `ApprovalGate` so the model can **only propose**, never cancel directly.
4. Build authenticated approve/deny APIs checking approver, SoD, tenant, and deadline.
5. Use conditional updates / optimistic locking so two approvers cannot write conflicting decisions.
6. Compute a digest over canonical payloads; mutating `orderId` or amount rejects the old approval.
7. Build a worker using atomic claims and re-checking requester/approver permissions at execution start.
8. Add object-level authorization in the Orders API and idempotency keys on cancel commands.
9. Audit `PENDING`, `APPROVED`, `DENIED`, `REVOKED`, `EXPIRED`, and backend outcomes.
10. Simulate requester permission revocation while `PENDING`; block approval/execution per policy.
11. Simulate approver permission revocation after `APPROVED`; Gate C blocks if policy requires.
12. Simulate order shipment before execution; backend refuses to cancel an invalid state.
13. Run two workers claiming concurrently and redeliver queue messages twice; guarantee zero duplicate side effects.
14. Simulate an Orders API timeout after commit; record `UNKNOWN` and reconcile via idempotency.
15. Test the model writing `approved=true` or reusing another user's approval ID; MCP Server must reject.
16. Verify the model receives only permitted tools, while the server still protects itself if callers bypass `ChatClient`.
17. Test expired/wrong-audience/missing-scope OAuth tokens over HTTP transport; never forward tokens via `_meta`.
18. Document results for matrix `AP01–AP40`, policy revisions, timings, and actual side-effect counts.

**Completion criteria:** whenever permissions are no longer valid, **zero new actions execute**; `DENIED`/`REVOKED`/`EXPIRED` record exact causes; approvals never transfer to other actions; actions are claimed at most once; `UNKNOWN` outcomes are never reported as success; and permissions are enforced in both the approval service and the backend.

## 23. Summary and implementation checklist

### Checklist

- [ ] Distinguished authentication, authorization, approval, consent, and confirmation.
- [ ] Explicit `PENDING/APPROVED/DENIED/REVOKED/EXPIRED` state machine.
- [ ] Independent execution state `NOT_STARTED/CLAIMED/SUCCEEDED/FAILED/UNKNOWN`.
- [ ] Every approval binds to exact requester, approver, tenant, server, tool, target, and action digest.
- [ ] Enforced TTL and policy revision; never auto-extend or resurrect old approvals.
- [ ] Model only **proposes** or passes references—never acts as approver.
- [ ] Decision UI/API enforces authentication, authorization, and CSRF/anti-replay.
- [ ] Enforced SoD / two-person rules for actions needing multi-tier approval.
- [ ] Re-checked permissions at Gates A, B, and C; never checked only at creation.
- [ ] Backend checks object ownership and business preconditions at commit time.
- [ ] Unauthorized denial attempts by approvers never write fake `DENIED` states.
- [ ] Permission changes trigger invalidation / fail closed per policy.
- [ ] Approval IDs are not credentials and never unlock other actions.
- [ ] Conditional updates / atomic claims prevent races and double execution.
- [ ] Implemented idempotency and timeout/`UNKNOWN` reconciliation workflows.
- [ ] Tool callback filters do not replace server-side authorization.
- [ ] Never pass bearer tokens, roles, or principal objects via `ToolContext`/`_meta`.
- [ ] Never treat MCP elicitation or Tasks as a built-in business approval mechanism.
- [ ] Event auditing and least-privilege log access enabled.
- [ ] Negative tests for permission changes, replay, races, and cross-tenant access all pass.

### Key takeaways

- **`APPROVED` is not a perpetual permission and does not equal `SUCCEEDED`.**
- **`DENIED` is a valid rejection; `REVOKED` is an invalidated approval; `EXPIRED` is timed out.** Never conflate the three.
- **Permissions can change after proposal or approval**, so re-check right before side effects and in the backend.
- **Approvals must bind to exact action content**, not merely a request ID supplied by the model.
- **Separate approval decisions from execution outcomes**, using atomic claims, idempotency, and audits to prevent duplicate runs.
- **LLMs, `ChatClient`, MCP `ToolCallback`, and MCP `_meta` do not replace application authority.** The MCP Server/backend must enforce policy on every call.
- **A timed-out call may already have completed**, so handle it with `UNKNOWN` and reconciliation rather than blind retries.
- Whenever policy or permissions cannot be verified, **fail closed** instead of executing under a stale approval.

**Self-check question:** A manager approved canceling `DH-1001`. Before the worker runs, the requester's account loses `orders.cancel` and the order transitions to shipped. The worker still sees `approvalState=APPROVED`. May it call `cancel_order`? **No.** It must check current permissions and order state, then mark the approval invalid or record the policy block reason. Proceed only with a **new valid proposal** and matching approval workflow—never edit the old record to bypass checks.

## 24. References for implementation verification

The sources below assist with aligning versions and security contexts; **they are not claims that Spring AI provides a built-in approval API**:

- **Spring AI Tool Calling:** `@Tool`, `ToolCallback`, `ToolCallbackProvider`, and `ChatClient` model; verify against your exact version. https://docs.spring.io/spring-ai/reference/api/tools.html
- **Spring AI MCP Client/Server:** transport setup, tool callback integration, resources/prompts, and connection handling. https://docs.spring.io/spring-ai/reference/api/mcp/
- **Model Context Protocol Specification:** `tools/list`, `tools/call`, security, elicitation, and Tasks per version. https://modelcontextprotocol.io/specification
- **Spring Security Reference:** authentication, method security, OAuth2 resource server, and authorization. https://docs.spring.io/spring-security/reference/
- **OWASP Authorization Cheat Sheet:** per-request authorization, deny by default, and protected objects. https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OWASP Transaction Authorization Cheat Sheet:** action approval, transaction binding, preventing content tampering and bypass. https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html

**Final principle:** a secure action-control system does not just ask **“was it approved?”**—it also asks **“who approved it, exactly what did they approve, are permissions still valid, is the target still in an eligible state, and has the action already executed?”**.
