# Separating Preparation, Validation, and Execution of Actions

When a language model invokes a tool, it is **a proposal from the model**. Execution still belongs to the Spring AI application and the backing business services. This distinction is especially critical for tools with real-world impact: canceling orders, issuing refunds, transferring funds, sending emails, changing access permissions, or deleting data. A request like "Please cancel order ORD-742" should not immediately turn into a write command against the system.

A safe design separates the workflow into **prepare → validate → execute**. Preparation builds a reviewable plan; validation determines whether the plan is valid, authorized, and requires human confirmation; only execution produces business side effects. This architecture is owned by the application, not three mandatory Spring AI APIs.

This lesson uses order cancellation as an illustrative example. The same principles apply to tools declared with `@Tool`, `FunctionToolCallback`, `ToolCallback`, or dynamically resolved tools. In all cases, `ToolContext`, authorization checks, multi-turn orchestration, error handling, and testing help preserve the boundary between the model and business services.

## 1. Why Not Execute Immediately When the Model Requests It?

The model can misunderstand a request, supply incomplete arguments, rely on stale information, or be influenced by untrusted content in documents, websites, or tool results. Even when the request is accurate, the underlying resource may have changed since the last read.

For example, a user says: "Check order ORD-742; if it hasn't shipped yet, cancel it for me." The model might propose `cancelOrder("ORD-742")`. Yet the application still needs to know:

- Does the order belong to the currently authenticated user and tenant?
- Is the order still in a cancelable state, or has it already been handed off to the carrier?
- Does canceling trigger a refund, inventory release, or customer notifications?
- Has the user seen the actual impact and confirmed it?
- Was this request already processed earlier or currently being processed by another request?

If a callback executes before those questions are resolved, the system risks performing the wrong action or executing it twice. Simply instructing "ask the user first" in a system prompt is insufficient: prompts do not replace backend checks.

## 2. Three Phases and Responsibility Boundaries

| Phase | Goal | Trusted Inputs | Output | Allowed to Create Business Side Effects? |
| --- | --- | --- | --- | --- |
| **Prepare** | Normalize proposal, read state, build preview | Parsed arguments; actor/tenant from application | Draft/action plan with ID, details, version, expiration | No for target systems; may persist an internal draft |
| **Validate** | Check schema, permissions, domain rules, version, and confirmation requirement | Server-stored draft, authenticated actor, latest business state | Allow, deny, stale, or awaiting approval | Does not execute the proposed action |
| **Execute** | Commit the action once all conditions are satisfied | Valid draft/approval, idempotency key, locked/re-verified state | Durable outcome, event/outbox, audit | Yes; only here |

In systems with external impact, prepare and validate should be treated as **preconditions**; only execute performs the final state change. If preparation persists a draft in an internal database table, that is orchestration data—it does not mean the order has been canceled.

```mermaid
flowchart TD
    A[User states intent] --> B[Model proposes tool call]
    B --> C[Prepare: parse, normalize, create draft]
    C --> D[Read state and build preview]
    D --> E[Validate: schema, permissions, state, policy]
    E --> F{Valid?}
    F -- No --> G[Reject / ask to revise proposal]
    F -- Yes --> H{Human confirmation required?}
    H -- Yes --> I[Display details and impact]
    I --> J{Authorized user agrees?}
    J -- No --> K[Close draft, do not execute]
    J -- Yes --> L[Transition to approved state]
    H -- No --> L
    L --> M[Execute: recheck inside transaction]
    M --> N{Conditions still hold?}
    N -- No --> O[Stale/conflict, requires re-preparation]
    N -- Yes --> P[Commit changes and outbox]
    P --> Q[Return result and record audit]
```

In this flow, every rejection or expiration branch stops before commit. An automated path without confirmation is appropriate only when business policy permits it; model confidence is never grounds to skip confirmation.

## 3. What Must a Trustworthy Draft Carry?

An action plan is a **description of the intended operation**, not proof of permission to execute. Store the canonical copy on the server; the client references it only by `draftId`.

Example order cancellation draft:

```json
{
  "draftId": "dft_8Qk2",
  "actionType": "CANCEL_ORDER",
  "orderId": "ORD-742",
  "reason": "Customer requested cancellation before shipping",
  "orderVersion": 18,
  "estimatedImpact": {
    "inventoryRelease": true,
    "refundRequired": false,
    "notificationWillBeSent": true
  },
  "status": "PREPARED",
  "expiresAt": "2026-11-27T15:00:00Z"
}
```

This is illustrative data. The server must also store internal fields such as owner, tenant, creator, session/conversation, policy version, hash of confirmed content, timestamps, and audit metadata; there is no need to expose all sensitive fields to the model or UI.

| Field | Why It Is Needed |
| --- | --- |
| `draftId` | Server-issued ID to look up the plan, not a model-generated ID |
| `actionType` | Identifies the side-effect type, selecting rules and allowed callbacks |
| Normalized arguments | Exact target: order, reason, amount, or recipient |
| `resourceVersion` | Detects whether the resource changed since preparation |
| Impact summary | Basis displayed to the approver |
| Owner/tenant | Prevents another account from using the draft |
| Expiry/status | Prevents stale drafts from executing past expiration or multiple times |
| Approval fingerprint | Binds consent to the exact content reviewed |

Do not create a draft solely as a paragraph written by the model and then use that prose to trigger execution. Normalize arguments into structured types, persist the plan server-side, and construct the preview from verified data.

## 4. Prepare: Let the Model Propose and Build a Preview

In Spring AI, you can expose a tool dedicated solely to preparation. This tool is permitted to read information, estimate impact, and create a draft, without invoking the real cancellation operation.

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.stereotype.Component;

record CancelOrderRequest(String orderId, String reason) { }

record CancellationPreview(
        String draftId,
        String orderId,
        String currentStatus,
        String impactSummary,
        String expiresAt) { }

@Component
class CancellationPreparationTools {

    private final CancellationDraftService draftService;
    private final ActorResolver actorResolver;

    CancellationPreparationTools(
            CancellationDraftService draftService,
            ActorResolver actorResolver) {
        this.draftService = draftService;
        this.actorResolver = actorResolver;
    }

    @Tool(description = "Prepare a preview for canceling an order; does not cancel yet")
    public CancellationPreview prepareCancellation(
            CancelOrderRequest request,
            ToolContext toolContext) {

        AuthenticatedActor actor = actorResolver.require(toolContext);
        return draftService.prepare(actor, request);
    }
}
```

`CancellationDraftService`, `ActorResolver`, `AuthenticatedActor`, and the business records are application-defined components. `ToolContext` is supplied by the application, not a field filled by the model in the JSON schema. `ActorResolver` must reject requests missing an authenticated actor/tenant; never accept a `userId` inside arguments as a substitute for the actor.

The `prepare(...)` service can perform these steps in order: validate argument syntax, normalize the order ID, read resource details under the actor's permissions, compute estimated impact, create a draft with a TTL, and return a safe preview. **Do not** call `orderService.cancel(...)`, issue refunds, send emails, or emit business events during preparation.

### Should Prepare Write Data?

Persisting a draft in an orchestration table helps support confirmation across multiple HTTP requests or across application restarts. Writing a draft differs from the final action's business side effects. Even so, enforce draft creation limits, TTLs, quotas, and cleanup for expired drafts so repeated model calls to the preparation tool cannot cause overload.

A preview can also be computed purely in memory when the workflow occurs within a single short request. For flows with human approval, durable server-side storage handles restarts, retries, and auditing much better.

## 5. Validate: Multi-Layer Checks Before Allowing Execution

Validation should happen at least twice: first when creating or viewing the draft, and second immediately before creating side effects. The first pass ensures a valid plan is presented; the second handles resources and policies that may have changed in the meantime.

| Validation Layer | Order Cancellation Example | On Failure |
| --- | --- | --- |
| Input/schema | `orderId` non-empty; reason meets length and format rules | Return input error, no side effects |
| Resource ownership | Order belongs to the authenticated principal/tenant | Reject without leaking out-of-scope order state |
| Authorization | Current role is permitted to cancel orders | Reject and audit |
| Business state | Order is still in a cancelable state | Mark `STALE` or `STATE_CONFLICT` |
| Policy/risk | Monetary threshold, item category, refund workflow | Require appropriate approval or reject |
| Human confirmation | Authorized person confirmed the exact preview | Wait for confirmation or reject |
| Concurrency/expiry | Draft is unexpired, unused, and resource version matches | Block execution, require re-preparation |

Schema validation only verifies that data has a valid shape; it does not prove the user is authorized or the resource is eligible. Even `@Tool(description = "Admin only")` does not replace service-level authorization.

Example business rules inside an application service:

```java
public ValidationOutcome validateCancellation(
        AuthenticatedActor actor,
        CancellationDraft draft,
        Order order) {

    authorizationService.assertMayReadAndCancel(actor, order);

    if (draft.isExpired()) {
        return ValidationOutcome.stale("Preparation draft has expired.");
    }
    if (order.version() != draft.orderVersion()) {
        return ValidationOutcome.stale("Order has changed. Please check again.");
    }
    if (!order.isCancelable()) {
        return ValidationOutcome.denied("Current status does not allow cancellation.");
    }
    if (cancellationPolicy.requiresApproval(actor, order)) {
        return ValidationOutcome.awaitingApproval();
    }

    return ValidationOutcome.allowed();
}
```

`ValidationOutcome`, `CancellationDraft`, and `Order` are illustrative application types. In production, permission and state checks must be repeated inside the execution transaction; an `allowed()` outcome never becomes an indefinite permit.

## 6. Bind User Confirmation to the Exact Plan

The confirmation screen must display the preview constructed by the backend, for example:

> **Do you want to cancel order ORD-742?** The order is currently awaiting packing. If confirmed, the order status will change to canceled, reserved stock will be released, and the customer may receive a notification. This action cannot be directly undone once recorded.

An "Approve" button is meaningful only if the backend knows **which action** the user viewed. Approval must be bound to `draftId`, action type, normalized arguments, resource version, actor/tenant, policy version, expiration, and key impact-preview details.

Avoid this flow: model proposes amount A → UI displays A → client submits amount B with `approved: true` → backend executes B. Once a preview has been confirmed, disallow editing arguments and reusing the old approval. To change details, create a new draft and confirm again.

You can compute a hash over a canonical representation with stable ordering (action type + resource + normalized arguments + version + key impacts). The backend computes the hash; the client has no authority to choose what gets hashed. Hashing only detects content tampering—it does not replace signature, identity, or approver permission checks.

### Distinguishing User Consent from Execution Permission

Someone without permission to cancel an order cannot gain permission simply by clicking "Approve". Likewise, someone who previously had permission may have it revoked while the draft awaits confirmation. The backend must authenticate the decision maker and re-check execution permissions immediately before any side effect.

## 7. Manage Draft State as a State Machine

The workflow should maintain durable states, valid transitions, and clear rules on who may trigger each transition:

```mermaid
stateDiagram-v2
    [*] --> PREPARED: prepare
    PREPARED --> AWAITING_APPROVAL: validation passed and confirmation needed
    PREPARED --> APPROVED: policy allows automatic approval
    PREPARED --> REJECTED: policy rejects
    AWAITING_APPROVAL --> APPROVED: valid approver confirms
    AWAITING_APPROVAL --> REJECTED: denied
    AWAITING_APPROVAL --> EXPIRED: timed out
    APPROVED --> EXECUTING: atomic claim
    APPROVED --> STALE: revalidation failed
    EXECUTING --> SUCCEEDED: commit completed
    EXECUTING --> FAILED: classified failure
    EXECUTING --> UNKNOWN: external outcome undetermined
    UNKNOWN --> SUCCEEDED: reconciliation confirms completed
    UNKNOWN --> FAILED: reconciliation confirms not executed
```

`APPROVED` differs from `SUCCEEDED`: approval is merely a precondition for execution, not proof that the order was canceled. Terminal states `EXPIRED`, `REJECTED`, and `STALE` must not transition back to `APPROVED` via an old request. To try again, prepare a new draft.

Do not store this state solely in the model's conversation history. Chat context can be truncated, modified via prompt injection, or summarized; the authoritative source of state must be the application's business data store.

## 8. Execute: Revalidate and Commit Changes in a Transaction

A check that passed during preparation may no longer hold seconds later. For example, a warehouse worker moves an order from `PENDING` to `SHIPPED` while the user is reading the confirmation screen. This is a **time of check to time of use (TOCTOU)** bug.

Therefore, execute must re-read the resource and verify conditions under appropriate synchronization: database row locking, optimistic locking, or a conditional update statement. Commit the effect only if conditions still hold.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CancellationExecutionService {

    private final CancellationDraftRepository drafts;
    private final OrderRepository orders;
    private final CancellationGuard guard;
    private final IdempotencyStore idempotency;
    private final OutboxRepository outbox;

    CancellationExecutionService(
            CancellationDraftRepository drafts,
            OrderRepository orders,
            CancellationGuard guard,
            IdempotencyStore idempotency,
            OutboxRepository outbox) {
        this.drafts = drafts;
        this.orders = orders;
        this.guard = guard;
        this.idempotency = idempotency;
        this.outbox = outbox;
    }

    @Transactional
    public CancellationReceipt executeApproved(
            String draftId,
            AuthenticatedActor actor,
            String idempotencyKey) {

        CancellationDraft draft = drafts.lockById(draftId);
        guard.assertOwnedByActor(draft, actor);

        // Check replay only after verifying ownership on the draft.
        // claimOrReplay uses a unique key and transaction to prevent concurrent execution.
        IdempotencyClaim claim = idempotency.claimOrReplay(
                actor.tenantId(), draftId, idempotencyKey);
        if (claim.isCompleted()) {
            return claim.savedReceipt();
        }

        guard.assertApprovedForActor(draft, actor);
        guard.assertNotExpiredOrConsumed(draft);

        Order order = orders.lockById(draft.orderId());
        guard.assertCanCancelNow(actor, order, draft);
        guard.assertPreviewStillMatches(draft, order);

        order.cancel(draft.reason());
        drafts.markSucceeded(draftId);

        // External Notification/ERP events are dispatched from the outbox after commit.
        outbox.addOrderCancelledEvent(order.id(), draftId);

        CancellationReceipt receipt = new CancellationReceipt(order.id(), "CANCELLED");
        idempotency.complete(claim, receipt);
        return receipt;
    }
}
```

This code is an explanatory skeleton, not a standalone compilable implementation: `IdempotencyStore`, `CancellationGuard`, repositories, entities, and locking strategies are defined by your application. The key point is that **permissions, state, approval content, and idempotency are all re-checked before writing**, within the same transaction boundary for local data changes. Draft access permission is checked even before the retry-receipt branch so another user's outcome is never leaked.

With JPA, you can use a pessimistic lock when loading if appropriate; with optimistic locking, use `@Version` and handle conflicts; or execute `UPDATE orders SET status = ... WHERE id = ? AND version = ? AND status = ?` and check the updated row count. Never check `isCancelable()` outside a transaction and then issue an unconditional `save()`.

### What If the Operation Calls an External API?

Do not hold a database transaction open while waiting on an HTTP call to a partner. Persist local state and an outbox event in the same transaction, then let a worker deliver the event to the partner. If the partner supports an idempotency key, send a stable key for safe retries after network errors. If the external state is uncertain, mark `UNKNOWN`/`PENDING_RECONCILIATION` and query status before retrying.

Never promise "exactly once" solely from a retry or a local transaction. Achieving that behavior typically requires combining unique constraints, idempotent consumers, an outbox, and real reconciliation.

## 9. Prevent Duplicate Execution with an Idempotency Key

Two events commonly cause duplicate execution: a user clicking confirm twice, and the application retrying after a timeout without knowing whether the first attempt succeeded. Therefore, execution must be idempotent by action identity, not just by HTTP request.

The key design can be `tenantId + actionType + draftId`, or a client-issued key bound server-side to the draft/actor and enforced with a unique constraint. If using an `Idempotency-Key` header, verify the same key cannot be applied to a different payload.

| Situation | Desired Behavior |
| --- | --- |
| First request, valid draft | Atomic claim then execute |
| Retry with same key, action already succeeded | Return stored receipt, do not repeat side effect |
| Two requests with same key arrive concurrently | Only one claims; the other waits or receives in-progress status |
| Same key with different draft/payload | Reject with idempotency conflict |
| Timeout after sending partner command | Query status by action/key; do not blindly resend |
| Draft expired or already consumed | Reject or return prior result if authorized |

The tool-call ID provided by the model/provider is only an identifier within one conversational response. It may be absent, duplicated, or change if the model regenerates the call. Never use a tool-call ID as the sole idempotency key for business side effects; use a backend-issued action identifier.

## 10. Integrating with Spring AI: Expose Only the Preparation Tool

The easiest path to control for sensitive operations is letting the model call `prepareCancellation`, while execution resides exclusively in a protected application service or HTTP endpoint. With that design, the model has no `executeCancellation` tool to invoke before the user agrees.

Example confirmation handler on the backend:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record ConfirmCancellationRequest(String approvalFingerprint) { }

@RestController
@RequestMapping("/api/cancellation-drafts")
class CancellationApprovalController {

    private final CancellationApplicationService service;
    private final ActorResolver actorResolver;

    CancellationApprovalController(
            CancellationApplicationService service,
            ActorResolver actorResolver) {
        this.service = service;
        this.actorResolver = actorResolver;
    }

    @PostMapping("/{draftId}/confirm")
    ResponseEntity<CancellationReceipt> confirm(
            @PathVariable String draftId,
            @RequestBody ConfirmCancellationRequest request,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            Authentication authentication) {

        AuthenticatedActor actor = actorResolver.from(authentication);
        CancellationReceipt receipt = service.confirmAndExecute(
                draftId, request.approvalFingerprint(), actor, idempotencyKey);
        return ResponseEntity.ok(receipt);
    }
}
```

The application must verify CSRF protection according to its auth scheme, approver permissions, TTL, draft status, fingerprint, and business preconditions before the service executes. The snippet above shows the HTTP/application boundary; `confirmAndExecute` must implement those checks before calling `executeApproved`. Never treat `@PostMapping` or the mere presence of an `approvalFingerprint` as proof of user authentication.

A user may ask to adjust the plan after seeing the preview. In that case, the backend should create a new draft. Do not reuse a confirmed draft and swap `reason`, `orderId`, amount, or recipient.

## 11. Alternative: Built-in Tool Call Confirmation from Spring AI 2.1.0

If the application wants the model to propose an execution tool directly while keeping a confirmation gate before running, Spring AI 2.1.0 provides `@Tool(requiresConfirmation = true)` and `ToolCallConfirmationPolicy`.

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;

class CancellationExecutionTools {

    private final CancellationApplicationService service;
    private final ActorResolver actorResolver;

    CancellationExecutionTools(
            CancellationApplicationService service,
            ActorResolver actorResolver) {
        this.service = service;
        this.actorResolver = actorResolver;
    }

    @Tool(
            description = "Request execution to cancel a prepared and valid draft",
            requiresConfirmation = true)
    CancellationReceipt executeCancellation(
            String draftId,
            ToolContext toolContext) {

        AuthenticatedActor actor = actorResolver.require(toolContext);
        return service.executeApprovedDraft(actor, draftId);
    }
}
```

This tool must still verify inside the service that the draft is approved, authorized, matches version, is unexpired, and satisfies idempotency. `requiresConfirmation` is a pause gate to ask the user; it does not replace validation. `executeApprovedDraft` is an application-defined business method; the service must use the draft's action ID for deduplication and persist approval state server-side instead of trusting model arguments.

When `ToolCallingManager` encounters a call requiring confirmation, **the entire batch of tool calls in that response pauses before any call executes**. `ToolCallingAdvisor` returns a response with pending-decision metadata; the application must store the prompt/reply where the client cannot tamper with it and collect decisions for every call.

```java
import java.util.List;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.model.tool.ToolCallDecisions;

ChatResponse reply = chatClient.prompt()
        .user("Prepare to cancel order ORD-742 and ask for confirmation")
        .call()
        .chatResponse();

List<String> awaitingKeys = ToolCallDecisions.awaitingDecision(reply);
if (!awaitingKeys.isEmpty()) {
    // Save the original response server-side and display details for confirmation.
}
```

After authenticating the approver, the backend persists the decision to the draft (including transitioning to `APPROVED` when appropriate) via a controlled state transition. Next, the backend creates `ToolCallDecision.allow(key)` or `deny(key, message)` for **every** call in the response, then resumes via `ToolCallingManager.executeToolCalls(savedPrompt, savedReply, decisions)`. Do not supply decisions only for calls in `awaitingKeys`; Spring AI requires a decision per call. On deny, the tool does not run and the deny message is fed back to the model as a tool result, so always use safe messages. Framework-collected approvals must be reconciled against server-side draft state before the callback runs.

`ToolCallConfirmationPolicy` only receives the tool call and metadata, without principal/tenant or full business state. Authorization, ownership, and revalidation still belong in the application. Nor does Spring AI automatically authenticate the approver or prevent replay; the application must store approval state and idempotency.

**Version note:** the built-in confirmation mechanism above is available starting in Spring AI **2.1.0**. For Spring AI 1.x or 2.0.x, place the approval gate in your application/manual tool loop; do not copy `ToolCallDecisions` and `requiresConfirmation` into unsupported versions.

## 12. Interaction Between Multiple Tool Calls and Multiple Model Turns

One model turn may invoke both a status-reading tool and a cancellation proposal tool. Never assume calls inside one response execute in the order the author expects. In Spring AI 2.1.0, if any call requires confirmation, the whole batch pauses. After resuming, allowed calls execute and results return to the model for further reasoning.

When using the prepare → validate → execute strategy, separate data-dependent actions into explicit steps: the model calls `prepare...`, receives the preview/draft ID, the user confirms, the backend executes, and the model receives the receipt. If the model tries to emit both prepare and execute in the same batch, execute must reject because no valid draft/approval exists yet.

If managing the loop manually with `ChatModel` and `ToolCallingManager`, the application must preserve the exact `AssistantMessage` containing tool calls and the `ToolResponseMessage` mapping results to each tool-call ID. A pause must not allow deleting or editing arguments inside the paused reply to alter intent. Prior turn history must be kept in an appropriate conversation store or session memory so the model resumes with accurate context.

Do not expose a generic tool like `executeSql(String sql)` or `callUrl(String url)` in place of dedicated, permissioned tools for business actions. Defining specific tools makes validation and auditing much clearer.

## 13. Designing Errors and Recovery by Phase

Errors from each phase must be classified so the frontend, model, and operators know how to proceed:

| Code | Common Phase | Meaning | How to Proceed |
| --- | --- | --- | --- |
| `INVALID_ARGUMENT` | Prepare | Missing or invalid arguments | Ask to fix inputs |
| `RESOURCE_NOT_FOUND` | Prepare/validate | Not found within permitted scope | Check ID; do not probe out-of-scope data |
| `ACCESS_DENIED` | Validate/execute | Actor lacks permission | Stop and audit |
| `APPROVAL_REQUIRED` | Validate | No valid approval yet | Show preview, await decision |
| `DRAFT_EXPIRED` | Validate/execute | Draft past expiration | Prepare a new draft |
| `STALE_PLAN` | Execute | Resource/version/impact changed | Re-read and confirm updated plan |
| `ALREADY_EXECUTED` | Execute | Same action already executed | Return prior receipt if same idempotency key |
| `DEPENDENCY_TIMEOUT` | Execute | External outcome unknown | Reconcile before retrying |
| `INTERNAL_ERROR` | Any | Unexpected system failure | Safe message, internal log |

Model-facing messages should only contain code, sanitized business description, and `nextAction`; omit SQL, stack traces, secrets, internal accounts, or authorization details. For security errors, sometimes return a generic message rather than disclosing whether a resource exists.

A timeout during prepare can be retried according to policy since no final side effect occurred. A timeout after execute begins **does not prove the action failed**; query by action ID or idempotency key before repeating a write operation.

## 14. User Experience Impact

Separating phases also makes the UI clearer: users see "Checking order" → "Cancellation plan prepared" → "Awaiting confirmation" → "Executing" → "Canceled" or "Cannot cancel because status changed". Never display "Successfully canceled" just because the model made a promise or when the draft transitions to `APPROVED`.

A preview should show: action name, target object, current state, changes that will occur, payment/notification effects, reversibility, confirmation deadline, and cases requiring reconciliation. If an external outcome is still pending, the UI displays `PENDING`/`UNKNOWN` rather than fake success.

Avoid unnecessary confirmation steps for read-only actions, while keeping explicit confirmation for irreversible or high-impact operations. Policies must be grounded in business risk and user roles, not model confidence.

## 15. Common Implementation Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Model has direct access to ungated execution tool | May write data without checks | Expose only prepare, or use confirmation + service guard |
| Putting authorization in the prompt | Can be bypassed or prompt-injected | Enforce permissions in backend |
| Trusting `approved=true` from model JSON | Model fabricates approval proof | Approval must be server-persisted from real user action |
| Validating only once at preview | Conditions change between check and execute | Revalidate inside transaction using version/locks |
| Using `draftId` as sole access credential | Guessed or leaked IDs can be abused | Verify actor, tenant, expiry, and status |
| Running external HTTP call before recording idempotency | Crash between steps causes duplicate sends | Atomic claim, outbox, partner-side idempotency |
| Using tool-call ID as unique key | Model may generate a new ID on retry | Server-issued action ID with unique constraint |
| Modifying arguments after confirmation | User approved one action while another executes | Bind approval to canonical data; new draft on edit |
| Swallowing timeout errors and returning success | Model/UI reports wrong status | Distinguish `SUCCEEDED`, `FAILED`, `UNKNOWN` |
| Testing only the happy path | Replay/race/expiry bugs go undetected | Test against state machine and concurrency |

## 16. Testing from Proposal to Side Effect

End-to-end tests must prove side-effecting callbacks never execute before all policies and approvals are valid. You can mock model/tool responses, services, and repositories; test with a fake clock and concurrency primitives instead of arbitrary `Thread.sleep()` calls.

| Scenario | What to Verify |
| --- | --- |
| Model proposes cancel without a draft | Does not execute; requires prepare |
| Valid prepare | Preview and draft created; `orderService.cancel` not yet called |
| Invalid input/schema | No executable action persisted |
| Cross-tenant actor | Cannot view or confirm draft |
| Policy rejects | Draft moves to rejected; zero side effects |
| User has not confirmed | Stays waiting; no execution |
| User confirms exact preview | Proceeds with the exact persisted action |
| Tampered preview or mismatched fingerprint | Rejects; requires re-preparation |
| Order changed after preview | Returns `STALE_PLAN`; does not cancel |
| Two concurrent confirm requests | Only one claims; one side effect |
| Retry with same idempotency key | Returns saved receipt; cancellation count stays 1 |
| Partner timeout | Pending/unknown state with reconciliation |
| 2.1.0 tool call awaiting confirmation | No call in the batch runs before decision |
| Batch with allow and deny | Exactly one decision per call; denied call does not run |
| Memory/session resumes after pause | Tool results match tool-call IDs with intact history |

Example service-level assertion:

```java
CancellationPreview preview = preparationTools.prepareCancellation(
        new CancelOrderRequest("ORD-742", "Customer request"),
        trustedToolContext);

verify(outbox, never()).addOrderCancelledEvent(anyString(), anyString());

CancellationReceipt receipt = approvalService.confirmAndExecute(
        preview.draftId(), verifiedFingerprint, authenticatedActor, "idem-742");

assertThat(receipt.status()).isEqualTo("CANCELLED");
verify(outbox, times(1)).addOrderCancelledEvent(eq("ORD-742"), eq(preview.draftId()));

// Retry with the same key must return the stored receipt.
approvalService.confirmAndExecute(
        preview.draftId(), verifiedFingerprint, authenticatedActor, "idem-742");
verify(outbox, times(1)).addOrderCancelledEvent(eq("ORD-742"), eq(preview.draftId()));
```

This test illustrates verification intent: `outbox` is a mock of `OutboxRepository`, showing no cancellation event during prepare and only one event after retry. Adapt fixtures, collaborators, and transactions to your real implementation while verifying order state transitions. With real persistence, add integration tests for unique constraints, optimistic locking, two concurrent requests, outbox delivery, and crash/retry behavior.

## 17. Checklist for Designing Business-Impactful Tools

- [ ] Distinguish read-only/prepare tools from actions with final side effects.
- [ ] Normalize arguments into DTOs with explicit schemas and validation.
- [ ] Read actor/tenant from application-supplied security context/`ToolContext`, never from the model.
- [ ] Build previews reflecting verified resources and impacts; store drafts server-side.
- [ ] Bind drafts to owner, resource version, expiry, policy version, and fingerprint.
- [ ] Enforce permissions, ownership, domain state, and risk checks.
- [ ] When human confirmation is needed, persist approval state durably and bind approval to exact content.
- [ ] Disallow editing arguments after confirmation; changes must create a new draft.
- [ ] Revalidate preconditions inside a transaction immediately before side effects.
- [ ] Use optimistic/pessimistic locking or conditional updates to prevent TOCTOU.
- [ ] Use server-bound idempotency keys, unique constraints, and stored receipts.
- [ ] Use outbox/reconciliation for effects sent to external systems.
- [ ] Distinguish `PREPARED`, `APPROVED`, `EXECUTING`, `SUCCEEDED`, `FAILED`, `UNKNOWN`.
- [ ] When using Spring AI 2.1.0 confirmation, verify the approver and properly resume the entire batch.
- [ ] Maintain audits recording who proposed, who approved, which action, when, and what outcome.
- [ ] Test denied, stale, expired, replay, concurrency, timeout, and partial-failure paths.

Separating preparation, validation, and execution keeps the model in the proposer role while decision authority and side effects stay inside the application. A draft clearly surfaces impacts to the user; validation enforces permissions and domain rules; execution commits using fresh data, valid approval, transactions, and idempotency. This forms the foundation for building safe Spring AI tool calling with real-world business consequences.

## References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Tool Call Confirmation (since 2.1.0)](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — ChatModel Tool Calling and manual loop](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI — ToolCallDecisions API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallDecisions.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Data JPA — Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html)
