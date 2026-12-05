# Confirming Sensitive Operations with Specific, Verifiable Details

A language model may propose calling a tool to issue a refund, cancel an order, change access permissions, or send data externally. Yet a model's proposal is neither user consent nor proof that the action complies with business policy. The application must present a confirmation request with concrete details, let an authorized person inspect the exact action about to happen, and only then execute.

In Spring AI, `@Tool`, `ToolCallback`, and JSON Schema help the model formulate tool call requests. Spring AI 2.1.0 adds **tool call confirmation** to pause before executing tools that require approval. However, the framework does not generate a business approval screen on its own, authenticate the approver, guarantee that data is still valid, or prevent decision replay. Those responsibilities belong to the application.

This lesson focuses on building a **verifiable action summary**: who is acting, which resource is affected, what will change, for what amount, under what current state, and which exact version of the request the approver is approving.

## Why Asking "Do You Agree?" Is Not Enough

Compare two ways of requesting confirmation for a refund operation.

**Vague:**

> The assistant wants to issue a refund. Do you agree?

The approver cannot see which transaction, how much money, which customer receives the funds, or whether current state still permits a refund. Clicking "Agree" leaves no audit trail of what they actually approved.

**Concrete and verifiable:**

| Confirmation field | Illustrative value | Trusted source |
|---|---|---|
| Action | Refund transaction | Tool name mapped to an allowed business operation |
| Transaction ID | `PMT-4085` | Validated argument cross-checked with backend |
| Order | `ORD-2048` | Payment service |
| Refund amount | `450,000 VND` | Requested amount and remaining refundable limit |
| Recipient | Payment account ending in `4832` | Payment service, masked appropriately |
| Current status | Paid, `450,000 VND` refundable remaining | Current transaction record |
| Impact | Creates a refund transaction; bank processing may take time | Business rules |
| Confirmation expiry | In 5 minutes | Application policy |

Values are illustrative. A production system must read data from verified records rather than merely echoing the model's words. If `amount` in arguments is `450000` while the payment service allows refunding only `300000`, never display a `450000` transaction as valid; reject it or require a new proposal.

**Core principle:** the approver must see the exact same business meaning as the call the system will execute. Never alter account names, amounts, currencies, resource IDs, recipient sets, or granted roles after approval.

## Determining Which Operations Require Confirmation

Not every tool call needs to pause for permission. Looking up public data or reading the state of an authorized resource can usually run directly; mutating data or causing sensitive side effects requires a stricter policy.

| Operation type | Examples | Suggested policy |
|---|---|---|
| Authorized data reads | `getOrderStatus` | No separate confirmation required once authorized |
| Low-impact, reversible writes | `updateDraftTitle` | Optional confirmation per product requirements or risk tier |
| Refunds / payments | `refundPayment`, `transferMoney` | Confirm amount, currency, source, and recipient |
| Data deletion | `deleteCustomerRecord` | Confirm resource type, ID, scope, and recoverability |
| External transmission | `sendEmail`, `publishDocument` | Confirm recipients, subject, actual content, or preview |
| Permission changes | `grantRole` | Confirm principal, resource, role, duration, and impact |
| Bulk operations | `cancelOrders` | Confirm exact count, frozen ID list, or frozen criteria |

For bulk operations, a prompt like "Delete unused records" is too generic. Display the exact count, query scope, sample records, and—where appropriate—an immutable ID list or manifest. The approved count must match the executed count; if the dataset changes, issue a new confirmation request.

## Confirmation Flow in Spring AI 2.1.0

Tool call confirmation runs inside `ToolCallingManager`. When the model returns one or more tool calls, the manager evaluates `ToolCallConfirmationPolicy` **before running any call in the batch**. If a call requires confirmation without an existing decision, the manager throws `ToolCallConfirmationRequiredException`. `ToolCallingAdvisor` catches that signal, pauses the tool loop, and returns a `ChatResponse` containing the tool calls to the application along with metadata about pending calls.

```mermaid
sequenceDiagram
    actor U as User / Approver
    participant A as Application
    participant M as ChatModel
    participant G as ToolCallingManager
    participant S as Business Service
    U->>A: Business request
    A->>M: Prompt and tool definitions
    M-->>A: Tool calls
    A->>G: Run tool loop
    G->>G: Evaluate confirmation policy
    G-->>A: Pause entire batch, no tools invoked
    A->>A: Persist paused reply and build confirmation view
    A-->>U: Display exact target, parameters, and impact
    U->>A: Approve or deny by call key
    A->>A: Verify approver, expiry, and state
    A->>G: executeToolCalls(prompt, reply, decisions)
    G->>S: Invoke approved callback
    S-->>G: Business outcome
    G-->>A: ToolExecutionResult
    A->>M: Resume from conversationHistory
    M-->>A: Final answer
    A-->>U: Executed or denied outcome
```

By default, if a batch contains both `getOrderStatus` (read) and `refundPayment` (sensitive), both pause before execution. When resuming, the application must supply a decision for **every** call in the batch, including calls not flagged by the policy. Automatically allowing read-only tools after passing application rules must be an intentional policy choice.

The framework does not hold an in-memory "approval session" while waiting. The pause is an ordinary response; the application must persist the prompt, model reply, and pending state in durable, trusted storage so it can resume across reloads or restarts.

## Marking Tools That Require Confirmation

For Java methods, use `@Tool(requiresConfirmation = true)`:

```java
@Component
public class PaymentTools {

    private final RefundService refundService;

    public PaymentTools(RefundService refundService) {
        this.refundService = refundService;
    }

    @Tool(
            description = "Refund a paid transaction in the specified currency amount",
            requiresConfirmation = true)
    public RefundReceipt refundPayment(
            @ToolParam(description = "Payment ID to refund") String paymentId,
            @ToolParam(description = "Amount in the currency's smallest minor unit")
                    long amountMinor,
            @ToolParam(description = "ISO 4217 currency code") String currency,
            ToolContext toolContext) {

        String tenantId = requireTrustedTenant(toolContext);
        return refundService.refundIdempotently(
                tenantId, paymentId, amountMinor, currency);
    }
}
```

`RefundService`, `RefundReceipt`, and `requireTrustedTenant(...)` are illustrative business components. `amountMinor` represents the amount in the currency's minor unit (VND uses whole VND units). The service must enforce authorization, state, limits, and idempotency. `ToolContext` carries application-verified tenant/user info; never trust values sent by the model in arguments.

For `FunctionToolCallback`, use metadata:

```java
ToolCallback callback = FunctionToolCallback
        .builder("refundPayment", refundService::refund)
        .description("Refund an authorized transaction")
        .inputType(RefundRequest.class)
        .toolMetadata(ToolMetadata.builder()
                .requiresConfirmation(true)
                .build())
        .build();
```

If tools come from MCP or an external provider where annotations cannot be edited, configure the exact tool names seen by the model:

```properties
spring.ai.tools.confirmation.enabled=true
spring.ai.tools.confirmation.tools=deleteFile,transferMoney
```

`spring.ai.tools.confirmation.enabled` defaults to `true`. Names in `tools` must exactly match the tool names exposed to the model, including any adapter prefixes. Auto-configuration combines metadata, property tool lists, and `ToolCallConfirmationPolicy` beans using logical OR: any policy can add calls requiring permission.

## Argument-Aware Confirmation Policies

Sometimes only operations exceeding a threshold require approval. Spring AI allows policies inspecting tool name, JSON arguments, and `ToolMetadata`:

```java
@Bean
ToolCallConfirmationPolicy highValueTransfers(ObjectMapper mapper) {
    return (toolCall, metadata) -> {
        if (!"transferMoney".equals(toolCall.name())) {
            return false;
        }
        try {
            JsonNode args = mapper.readTree(toolCall.arguments());
            return args.path("amountMinor").asLong(Long.MAX_VALUE) > 100_000;
        }
        catch (JsonProcessingException ex) {
            // Unparseable arguments must never fall through the approval-free path.
            return true;
        }
    };
}
```

This illustrates a policy; thresholds, currencies, and parsing must match business rules. In multi-currency systems, never compare raw `amountMinor` values across different currencies to decide thresholds. Missing or invalid values must be rejected by validation rather than defaulting to numbers that skip confirmation.

To combine rules on a custom manager:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .toolCallConfirmationPolicy(
                ToolCallConfirmationPolicy.fromToolMetadata()
                        .or(ToolCallConfirmationPolicy.forTools("deleteFile")))
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(ToolCallingAdvisor.builder()
                .toolCallingManager(manager)
                .build())
        .defaultTools(paymentTools)
        .build();
```

Use the **same manager** for both the tool calling loop and the resume step. Never disable `spring.ai.tools.confirmation.enabled` to bypass confirmation in production. A custom `ToolCallingManager` must enforce the full confirmation policy itself; do not assume a custom delegate blocks calls unless it implements that logic.

## Detecting Paused Responses Awaiting Approval

`ToolCallingAdvisor` returns a `ChatResponse` holding the tool calls and the pending call keys in metadata. Retrieve the full response:

```java
ChatResponse reply = chatClient.prompt()
        .user("Refund transaction PMT-4085")
        .tools(paymentTools)
        .call()
        .chatResponse();

List<String> awaiting = ToolCallDecisions.awaitingDecision(reply);

if (!awaiting.isEmpty()) {
    AssistantMessage assistant = reply.getResult().getOutput();
    List<AssistantMessage.ToolCall> calls = assistant.getToolCalls();
    List<String> keys = ToolCallDecisions.toolCallKeys(assistant);

    for (int i = 0; i < calls.size(); i++) {
        AssistantMessage.ToolCall call = calls.get(i);
        String key = keys.get(i);
        // Look up policy, cross-check backend, and build approval description.
    }
}
```

Do not call `.content()` alone to detect a paused state: the text content of a paused reply may be empty. In streaming mode, pending keys appear on the **final chunk** of `.stream().chatResponse()`; an aggregated response may omit this metadata. Store that final chunk and all metadata needed to resume.

### Tool Call Keys and Missing IDs

`ToolCallDecisions.toolCallKeys(assistant)` returns keys for each call in order:

- If a call's ID is present and unique, the key is that ID, e.g. `call_1`.
- If IDs are missing or duplicated, keys are positional such as `#0`, `#1`.

Never construct keys from tool names, because one batch can invoke the same tool multiple times with different arguments. Never reorder stored tool calls when keys are positional. The confirmation UI should show a distinct approval item for each call key.

## What Must an Approval Request Contain?

Each confirmation item should include at least:

1. **Concrete action:** "Refund transaction" instead of "Run tool".
2. **Affected target:** verified resource ID, tenant, account, or recipient group.
3. **Changed values:** amount and currency; role being granted; email content; list of deleted IDs; before/after values.
4. **Current conditions:** record status, data version, quotas, effective timestamps—fetched from authoritative services.
5. **Consequences and reversibility:** fees, processing latency, recipient impact, irreversible effects.
6. **Approval scope:** exact call being approved, expiration window, and who is authorized to approve.
7. **Two explicit choices:** confirm execution or reject; never treat non-response as consent.

Approvers may expand normalized JSON details for inspection, yet should never have to read raw JSON to understand a decision. Critical fields must carry clear business labels. Specifically, `sendEmail` must show exact recipients, CC/BCC, subject, and body preview; `grantRole` must show principal, permission, resource, and duration.

### Distinguishing Three Data Sources

| Source | Example | How to handle |
|---|---|---|
| Model proposal | `refundPayment("PMT-4085",450000,"VND")` | Proposal only; parse and validate |
| Authoritative backend | Transaction owner, refundable amount, status, version | Used to verify scope and current state |
| Approver | Approve/deny against preview and call key | Bind decision to that specific proposal |

If screen details conflict with tool parameters, never ask users to approve while hiding the discrepancy. Reject the proposal or build a newly verified one.

## Freezing the Proposal Before Displaying It

A preview must correspond to an **immutable snapshot** held on the server. Define a business data model:

```java
public record ApprovalPreview(
        String pauseId,
        String callKey,
        String action,
        String targetId,
        String amount,
        String currency,
        String displaySummary,
        String expectedResourceVersion,
        Instant expiresAt) {
}
```

`ApprovalPreview` is for the UI, while the server separately retains `Prompt`, the original `ChatResponse` with tool calls, call keys, tenant, authorized requester, resource version, and pause status. Never send the entire `Prompt` or `ChatResponse` to the client and accept it back upon confirmation. The client sends only `pauseId`, `callKey`, `decision`, and a server-verified snapshot token/digest.

Pause states may include:

| Status | Meaning |
|---|---|
| `PENDING` | Preview created, no decision yet |
| `RESUMING` | Decision accepted and server started execution |
| `COMPLETED` | All outcomes recorded |
| `DENIED` | Approver rejected |
| `EXPIRED` | Expired, cannot execute |
| `FAILED_RECONCILIATION` | Needs status reconciliation after error/timeout |

Before transitioning `PENDING` to `RESUMING`, the server must verify an authorized approver, non-expired pause, valid tenant/session, and that the resource state still matches what was displayed. Use conditional updates (compare-and-set or optimistic locking) so two concurrent confirmation requests cannot resume the same pause together.

### Binding Decisions to the Exact Displayed Content

An `approval digest` may cover:

```text
sessionId
pauseId
callKey
toolName
canonicalJsonArguments
resolvedTenantId
validatedTargetId
validatedAmountAndCurrency
expectedResourceVersion
expiresAt
```

Compute an HMAC-SHA-256 over the canonical representation using a server-managed secret. HMAC verifies the approved snapshot as data passes between components; never store the key on the client. Inside a trusted transactional datastore, you can store the immutable proposal + version and compare directly instead of rolling your own HMAC. Either way, never accept fresh arguments from the confirmation payload to overwrite the stored tool call.

If the order, amount, or recipient changes after display, the old approval request expires. The user must inspect the updated details and issue a fresh decision. A simple "I agree" checkbox does not protect against data changing between check and write (TOCTOU).

## Resuming the Exact Paused Reply with ToolCallDecisions

Spring AI provides `ToolCallDecision.allow(key)` and `deny(key[,message])`. Inputs to `ToolCallingManager.executeToolCalls(prompt, reply, decisions)` are:

- `prompt` containing history and **authorized tool callbacks** from the turn that produced the proposal;
- `reply` being the **original model reply stored server-side**;
- `decisions` containing one decision for **every** tool call in the reply.

Example for a verified two-call batch where the approver allows only the first call:

```java
ToolCallDecisions decisions = ToolCallDecisions.of(
        ToolCallDecision.allow("call_1"),
        ToolCallDecision.deny("call_2", "This action was denied."));

ToolExecutionResult result = toolCallingManager.executeToolCalls(
        savedPrompt, savedPausedReply, decisions);

if (result.returnDirect()) {
    List<Generation> generations = ToolExecutionResult.buildGenerations(result);
    // Convert generations into application response.
}
else {
    String answer = chatClient.prompt()
            .messages(result.conversationHistory())
            .call()
            .content();
}
```

`savedPrompt` and `savedPausedReply` must be restored from server-side storage; `savedPrompt` must hold valid tool callbacks at resume time. If Java callbacks cannot be serialized across restarts, persist metadata and rebuild callbacks from an authorized registry scoped to principal/tenant, then verify the same permitted tool set applies.

The manager validates decision count and alignment with call keys before executing: missing a call, extra keys, or mismatched keys throw `IllegalArgumentException`. On resume, the confirmation policy **does not re-run**; the manager runs every call marked allow if the prompt holds the matching callback. Consequently, the application must verify permissions, policy, and current data itself prior to resuming. Never assume the lingering `requiresConfirmation` marker will block a forged decision.

### When a Batch Contains Multiple Tools

Suppose the model returns three calls: `lookupOrder`, `refundPayment`, and `sendEmail`. Even if policy flags only `refundPayment` and `sendEmail`, resuming still requires three decisions. If the UI allows per-item approval, build decisions matching the original keys; if business policy requires atomic approval, require all items to be approved or deny the whole batch.

For denied calls, the manager skips the callback and passes the denial message back to the model as a tool result. Because that message may come from an approver, bound its length, strip sensitive data, and treat it as untrusted input; never echo raw secrets or injected instructions into model context.

`ToolExecutionResult.returnDirect()` is `true` only when every call is allowed and every callback has `returnDirect = true`. Whenever any call is denied, return the result to the model so it can respond appropriately to the denial.

## Designing a Safe Confirmation Endpoint

The HTTP layer should accept only a minimal payload:

```json
{
  "pauseId": "p-2026-0091",
  "decisions": [
    {"callKey": "call_1", "allow": true},
    {"callKey": "call_2", "allow": false}
  ]
}
```

The server must execute these steps in sequence:

1. Authenticate the user session and verify CSRF/session tokens per active HTTP security mechanisms.
2. Load the pause by `pauseId` from a tenant-scoped datastore; never accept `Prompt`, `ChatResponse`, or arguments from the client.
3. Atomically claim/lock the pause once and verify `PENDING` status, authorized approver, expiration, and matching call keys.
4. Re-verify the proposal against current data and the version the user saw; abort execution on material changes.
5. Re-run service-layer authorization for each resource and operation.
6. Build `ToolCallDecisions` for every call; for calls not explicitly approved by the user, `allow` only according to server-defined policy.
7. Resume with the manager and stored paused reply, record results, and mark the pause complete.
8. On error, persist state for reconciliation; never mark failed and blindly resend the same command.

To prevent replay, persist `pauseId`, processing state, and idempotency keys. If a user submits the same approval twice, the second response must return the processed status or stored result without re-running callbacks. `executeToolCalls(..., decisions)` does not prevent replay on its own.

## Authorization Still Runs at Execution Time

Confirmation answers "Did an authorized person approve this content?". Authorization answers "Do that person and the application currently hold permission to perform this action?". These are two distinct checks, and both are mandatory.

For example, User A has authority to approve refunds up to 5,000,000 VND in Tenant X. They approve a 450,000 VND request, yet while waiting, A's privileges are revoked or someone else already refunded the transaction. The service must deny on resume even though the UI still shows the old confirmation.

Never take `tenantId`, `userId`, `role`, or an `isAdmin` flag from model-generated JSON. Derive them from the verified principal, server-constructed `ToolContext`, and business policy. When using step-up authentication (re-entering password, OTP, WebAuthn), bind the auth proof to the same session, proposal, and appropriate timeout.

### Preventing Data Changes Between Check and Write

The preview flow might read `order.version = 7`. Before cancelling or refunding, the service performs a conditional update `WHERE version = 7` or uses proper locking/transactions. If version is already 8, the operation fails and requires fresh confirmation. Never check version only in the UI while omitting the check inside the write transaction.

For outbound emails or notifications, bind the exact content digest, recipient addresses, CC/BCC, and attachment IDs/versions; if a draft is edited after approval, never send the modified draft under the old approval.

## Abandoned Pauses and Calls Without Results

If the user never approves, a pause does not turn into a tool result automatically. When a conversation contains an unanswered assistant tool call followed by a new user message, many providers reject the history. The application should enforce timeouts, close out pending calls with a neutral denial message, and complete the tool call/result pair before accepting new turns.

With Spring AI Session Memory, `SessionTurnAdvisor` may insert a neutral tool result such as `No result was recorded for this tool call.` when a new turn starts. That is a log state marker, not proof that callbacks never ran. When the model must know the user explicitly declined, persist an explicit deny decision.

An expired, cancelled, or superseded pause cannot be resumed later with an old decision. Run TTLs and cleanup jobs for unresolved pauses. Once expired, return status `EXPIRED` to the UI and require creating a new proposal.

## Preserving Tool-Calling Rounds Before a Pause

A single turn may execute `getAccount` or `lookupOrder` before the model requests a confirmation-gated tool. The paused reply holds only the latest response that triggered the pause; earlier rounds may reside inside the advisor's internal history. If the application saves only the paused reply and resumes without earlier rounds, the model may lose context on why it proposed the action.

With `ChatClient`, use Session Memory or configure a memory advisor inside the tool loop so assistant tool calls and tool results from every round are preserved. When orchestrating `ChatModel` manually, save the entire `ToolExecutionResult.conversationHistory()`, keeping every assistant/tool pair. On resume, continue with valid history and the exact allowed tool set.

Spring AI 2.1.0 provides tool confirmation and Session Memory in core. Some community projects build park/resume abstractions atop Session Memory, so do not confuse third-party utilities with core API guarantees when designing applications.

## Limiting Risks from Retries and Irreversible Actions

Confirmation does not imply exactly-once execution. A write operation may succeed downstream and then time out on response. If the server automatically retries `refundPayment` because no tool result returned, duplicate refunds can occur.

Apply:

- Stable idempotency keys tied to the approved business command, never tool call IDs that can change across model regenerations.
- A transaction state table and correlation IDs; reconcile upstream/downstream before retrying.
- For writes, distinguish `FAILED`, `SUCCEEDED`, and `UNKNOWN` so you never claim failure or success without evidence.
- Deadlines, tool call count caps, API timeouts, and reconciliation policies.
- When a batch has multiple side effects, define explicit atomicity or saga/compensation; the manager does not provide distributed transactions.

For irreversible actions like sending emails, granting system permissions, or permanent deletion, accurate previews and approver authentication matter far more than a frictionless one-click UX.

## UX Practices to Reduce Accidental Approvals

Confirmation screens should display a verb-specific title such as **"Confirm 450,000 VND Refund"**, and show status as **"Not yet executed"**. Explicit buttons should read **"Confirm Refund"** and **"Deny"** instead of context-free "OK"/"Cancel". After approval, show "Refunded" only once the backend confirms execution succeeded; beforehand, show "Processing".

When approving multiple calls in a batch, separate each call's status, showing which tools are approved and which will run if all conditions remain valid. For high-value writes, allow expanding full details or require step-up authentication; avoid pre-checking all "Approve" boxes by default.

Mask sensitive details on screen just enough for the approver to identify the resource without exposing full card numbers or personal data. Never display raw prompts, chain-of-thought, or access tokens as part of an approval record.

## Logging and Audit Evidence

For every decision, persist an audit event containing at least:

| Field | Purpose |
|---|---|
| `pauseId` / `callKey` | Trace the exact proposal and call |
| `actionType` / `resourceId` | Identify the operation and resource |
| `proposalDigest` / version | Prove displayed content was not altered |
| `approverId` / tenant | Approver identity and permission scope |
| `decision` / timestamp | Allowed or denied, and when |
| `authorizationResult` | Permission check outcome at resume time |
| `executionId` / idempotencyKey | Link to business transaction |
| `finalStatus` | Succeeded, denied, expired, or needs reconciliation |

Do not log full JSON arguments, account numbers, PII, tokens, or sensitive email bodies unless necessary under an explicit retention policy. Use controlled HMACs or digests to link audit records to snapshots stored securely. Audits must distinguish **approved** from **successfully executed**.

## Testing Confirmation Against Real Values

A test asserting only that `@Tool(requiresConfirmation = true)` was called is insufficient. Prove that zero side effects happen before an authorized person approves the exact content, and that old decisions cannot execute new proposals.

| Scenario | What to verify |
|---|---|
| Single tool needing confirmation | Manager pauses; callback does not run |
| Batch with read-only and sensitive tools | No callback in the batch runs before a decision |
| UI displays proposal | Action name, ID, amount, currency, and recipient come from trusted sources |
| Model arguments differ from backend | Refuses to build a valid approval; discrepancies are never hidden |
| Unauthorized approver | Cannot approve even with link or `pauseId` |
| Client tampers with tool name/arguments | Server ignores tampered fields and uses stored paused reply |
| Call key missing ID or duplicate ID | `toolCallKeys` generates `#index` keys and preserves order |
| Missing one decision in batch | Manager rejects before executing |
| Extra or wrong decision key | Manager rejects before executing |
| Denied call | Callback does not run; model receives safe deny message |
| Resource version changed while waiting | Old approval is invalidated; action does not run |
| Pause expired | Resumption blocked |
| Two concurrent approve requests | Only one request claims the pause |
| Resubmitting the same approval | Downstream is not called again; returns already-processed status |
| Timeout after write | Reconciles state via idempotency before retrying |
| No decision received and new user turn arrives | Pending calls closed per policy; old pause never resumed |
| `returnDirect = true` | Returns directly only when all tools are allowed and direct |
| Streaming pause | Reads `awaitingDecision` from final chunk, not empty text |

An integration test can use a fake callback incrementing an `AtomicInteger` on invocation. Trigger a confirmation-required tool call, assert the counter is 0 before approval, 1 after valid approval, and still 1 when the same approval is submitted again. Add tests modifying `amountMinor` from the client and changing resource version before resume to prove the frozen boundary.

## Implementation Checklist

1. Mark `requiresConfirmation` or policy rules for every tool with sensitive side effects.
2. Use `ChatResponse` and `ToolCallDecisions.awaitingDecision(...)` to detect pauses.
3. Extract `toolCallKeys` from the original reply, distinguishing each call in a batch.
4. Build previews from validated arguments and authoritative backend data.
5. Display exact action, resource, changed values, consequences, and expiry.
6. Persist prompt, paused reply, call keys, version, and status immutably on the server.
7. Bind approvals to specific snapshots; never let clients resend arguments to alter proposals.
8. Verify identity, authorization, tenant, expiry, and resource state right before execution.
9. Allow only one request to claim/resume a pause; implement idempotency and reconciliation.
10. Supply decisions for every call in the batch, including calls not flagged by policy.
11. Call `executeToolCalls(prompt, reply, decisions)` with a valid tool callback set.
12. On denial, expiration, or changed requests, close unresolved tool calls per policy.
13. Preserve tool-call/result rounds prior to pauses so the model keeps full context.
14. Record audits capturing approved content, approver, and actual outcome.

## Conclusion

Confirming sensitive operations is meaningful only when the approver sees the exact content about to execute and can verify it against trusted business data. Spring AI 2.1.0 supplies the tool-loop pause mechanism, `ToolCallDecisions`, and resume APIs for building human-in-the-loop flows. The application must keep proposals immutable, bind decisions to call keys and data versions, authenticate approvers, re-verify permissions, prevent replay, and record execution evidence. That way, the model can propose tools while authority over sensitive actions remains with authorized humans and business services.

## References

- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html) — confirmation policy, pause, decision keys, resume, streaming, security, and abandoned pauses.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — `@Tool`, `ToolCallback`, `ToolContext`, managing the tool calling loop.
- [Spring AI 2.1.x — ToolCallDecisions API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallDecisions.html) — `awaitingDecision`, `toolCallKeys`, and decision validation.
- [Spring AI 2.1.x — ToolCallDecision API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallDecision.html) — `allow`, `deny`, and denial messages.
- [Spring AI 2.1.x — ToolCallConfirmationPolicy API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallConfirmationPolicy.html) — `fromToolMetadata`, `forTools`, and composition.
- [Spring AI — Human in the Loop with Spring AI 2.1: Tool Calls That Survive a Restart](https://spring.io/blog/2026/11/24/spring-ai-tool-call-confirmation-park-resume/) — practical example of pending state, session logs, and application responsibility boundaries.
