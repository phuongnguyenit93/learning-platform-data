# Inserting a Policy Check or User Confirmation Step

In a tool-calling flow, the model may propose impactful actions: transferring funds, cancelling an order, sending an email, deleting a document, or updating a record. The model's request is merely a proposal with arguments. Before calling a business service, the application must decide whether the action complies with policy and whether human confirmation is required.

In Spring AI, you can place this check inside an application-controlled loop using `ChatModel` and `ToolCallingManager`. Starting in Spring AI 2.1.0, the framework also provides Tool Call Confirmation: `ToolCallConfirmationPolicy` identifies which calls require confirmation, `ToolCallingManager` pauses the entire batch before execution, and the application resumes via `ToolCallDecisions` once a decision is received.

Keep three distinct decisions clearly separated:

- **Validation:** do the arguments conform to the schema, data types, and domain rules?
- **Authorization/policy:** do the current principal and tenant have permission to perform the operation on this resource; does business state allow it?
- **Human confirmation:** has an authorized person reviewed the exact action about to happen and consented?

Human confirmation never replaces authorization. Clicking “Approve” cannot grant access rights that the user's account does not possess.

## 1. Where the Policy Gate Sits in a Manual Tool Loop

When driving the loop manually, the application sees each `ChatResponse` before deciding to invoke `ToolCallingManager`. This is the ideal point to insert a policy service, request confirmation, check budgets, or halt the workflow.

```mermaid
flowchart TD
    A[ChatModel returns ChatResponse] --> B{Has tool calls?}
    B -- No --> Z[Return final answer]
    B -- Yes --> C[Read tool names and arguments]
    C --> D[Validate schema and data]
    D --> E{Valid?}
    E -- No --> F[Reject safely / end turn]
    E -- Yes --> G[Policy service: principal, tenant, business rules]
    G --> H{Allowed?}
    H -- No --> I[Deny and write audit]
    H -- Yes --> J{Human confirmation needed?}
    J -- Yes --> K[Save pending approval, pause]
    K --> L[Authorized user decides]
    L --> M{Approved?}
    M -- No --> N[Create deny decision]
    M -- Yes --> O[Create allow decision]
    J -- No --> P[Allow execution per policy]
    N --> Q[ToolCallingManager]
    O --> Q
    P --> Q
    Q --> R[Execute permitted calls]
    R --> S[ToolExecutionResult.conversationHistory]
    S --> A
```

For an `AssistantMessage` with multiple tool calls, evaluate all calls before executing the batch. Spring AI 2.1.0's confirmation mechanism halts all calls in the same response if at least one call requires confirmation; none of that response's calls execute before the application supplies decisions. Tool calls from prior rounds may already have run, so the pause scope is the current batch, not the entire user turn.

## 2. Policy Checks vs. User Confirmation

`ToolCallConfirmationPolicy` answers a narrow question: “Does this tool call require a human decision before running?”. The policy receives `AssistantMessage.ToolCall` and `ToolMetadata`; it does not receive `ToolContext`, principal, or tenant.

An application's business policy must answer different questions:

- Is the current user allowed to invoke this tool?
- Is the user authorized to access the specific record or resource named in the arguments?
- Does the account have sufficient limits, does order state allow cancellation, or does the transaction exceed thresholds?
- Does policy require a manager or another role to approve?

Identity-dependent checks must use verified credentials supplied by the application, such as principal and tenant from the security context or `ToolContext`. Never take identity, role, or permissions from model-generated arguments.

| Mechanism | Input Data | Output | Where to Use |
| --- | --- | --- | --- |
| JSON Schema / validation | Arguments sent by the model | Valid or input error | Tool and service boundaries |
| `ToolCallConfirmationPolicy` | Tool call and metadata | Whether human confirmation is needed | Confirmation policy by tool or arguments |
| Policy/authorization service | Principal, tenant, tool, arguments, business state | Allow, deny, or require approval | Application and business services |
| `ToolCallDecision` | Tool call key and recorded decision | Permit execution or return rejection result to model | Resuming a paused batch |

Never use `ToolCallConfirmationPolicy` for authorization. Because this policy lacks principal and tenant information, it cannot verify whether the caller has rights on a specific resource.

## 3. Marking Tools That Require Confirmation

Starting in Spring AI 2.1.0, you can mark a `@Tool` method directly with `requiresConfirmation = true`. Read-only tools that do not need confirmation can keep the default `false`.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.stereotype.Component;

@Component
class PaymentTools {

    private final PaymentService paymentService;
    private final ActorResolver actorResolver;

    PaymentTools(PaymentService paymentService, ActorResolver actorResolver) {
        this.paymentService = paymentService;
        this.actorResolver = actorResolver;
    }

    @Tool(description = "Look up account balance")
    Balance getBalance(
            @ToolParam(description = "Account ID") String accountId,
            ToolContext toolContext) {
        return paymentService.getBalance(accountId, actorResolver.from(toolContext));
    }

    @Tool(
            description = "Transfer funds between two accounts; execute only after user confirmation",
            requiresConfirmation = true)
    TransferReceipt transferMoney(TransferRequest request, ToolContext toolContext) {
        return paymentService.transfer(request, actorResolver.from(toolContext));
    }
}
```

`ToolContext` is created by the application from the authenticated security context; it does not appear in the JSON schema sent to the model. `ActorResolver` and `AuthenticatedActor` are application-defined types. `PaymentService` still verifies account ownership and tenant permissions before executing.

For tools built with `FunctionToolCallback`, set the flag in `ToolMetadata`:

```java
import org.springframework.ai.chat.model.ToolContext;

ToolCallback transferTool = FunctionToolCallback
        .builder("transferMoney", (TransferRequest request, ToolContext toolContext) ->
                paymentService.transfer(request, actorResolver.from(toolContext)))
        .description("Transfer funds between two accounts")
        .inputType(TransferRequest.class)
        .toolMetadata(ToolMetadata.builder()
                .requiresConfirmation(true)
                .build())
        .build();
```

Tool metadata signals the default policy to require confirmation. It does not validate limits, account permissions, or transaction validity; those checks remain the responsibility of the application and `PaymentService`.

## 4. Creating a ToolCallConfirmationPolicy by Metadata and Arguments

The default policy is `ToolCallConfirmationPolicy.fromToolMetadata()`. You can add tools requiring confirmation by name using `forTools(...)`, or write a custom policy inspecting arguments.

Example requiring confirmation for transfers over 1,000,000 VND and all record-deletion operations:

```java
import java.math.BigDecimal;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.model.tool.ToolCallConfirmationPolicy;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ToolConfirmationConfiguration {

    @Bean
    ToolCallConfirmationPolicy largeTransferPolicy(ObjectMapper objectMapper) {
        return (toolCall, toolMetadata) -> {
            if (!"transferMoney".equals(toolCall.name())) {
                return false;
            }

            try {
                JsonNode arguments = objectMapper.readTree(toolCall.arguments());
                JsonNode amount = arguments.get("amountVnd");

                // Fail safe by requiring confirmation if amount cannot be parsed.
                if (amount == null || !amount.isNumber()) {
                    return true;
                }

                return amount.decimalValue()
                        .compareTo(new BigDecimal("1000000")) > 0;
            }
            catch (JsonProcessingException exception) {
                return true;
            }
        };
    }

    @Bean
    ToolCallingManager toolCallingManager(
            ToolCallConfirmationPolicy largeTransferPolicy) {
        ToolCallConfirmationPolicy policy =
                ToolCallConfirmationPolicy.fromToolMetadata()
                        .or(ToolCallConfirmationPolicy.forTools("deleteCustomer"))
                        .or(largeTransferPolicy);

        return ToolCallingManager.builder()
                .toolCallConfirmationPolicy(policy)
                .build();
    }
}
```

In this example, `toolCall.arguments()` is model-generated JSON. The policy uses those values solely to decide whether human review is warranted; it neither validates the transaction nor performs the transfer. If JSON is malformed or `amountVnd` is missing, the policy requires confirmation; schema validation and the service must still reject invalid inputs.

You can wire this manager into `ToolCallingAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.model.ChatModel;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ToolCallingAdvisor.builder()
                .toolCallingManager(toolCallingManager)
                .build())
        .defaultTools(new PaymentTools(paymentService, actorResolver))
        .build();
```

With Spring Boot auto-configuration, the default manager already honors `requiresConfirmation`. Additional tools can be added by name via configuration:

```properties
spring.ai.tools.confirmation.enabled=true
spring.ai.tools.confirmation.tools=deleteFile,transferMoney
```

Names in the property must match the names visible to the model, including any prefixes added by the application or an MCP provider. Policy beans, properties, and metadata are combined with OR semantics: any policy requiring confirmation stops the call. To take full control of policy composition, declare your own `ToolCallingManager` bean.

## 5. Manual Orchestration with ChatModel and ToolCallingManager

When you need to insert a policy service, record progress, halt on a side channel, or manage approvals outside an HTTP request, drive each round manually with `ChatModel`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolCallConfirmationRequiredException;
import org.springframework.ai.model.tool.ToolCallDecisions;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.tool.ToolCallback;

public LoopOutcome runTurn(
        ChatModel chatModel,
        ToolCallingManager toolCallingManager,
        ToolCallback[] callbacks,
        String question) {

    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(callbacks)
            .toolContext(Map.of(
                    "principalId", authenticatedPrincipalId,
                    "tenantId", authenticatedTenantId))
            .build();

    List<Message> conversation = new ArrayList<>();
    conversation.add(new UserMessage(question));

    Prompt prompt = new Prompt(conversation, options);
    ChatResponse reply = chatModel.call(prompt);

    while (reply.hasToolCalls()) {
        ToolExecutionResult execution;
        try {
            execution = toolCallingManager.executeToolCalls(prompt, reply);
        }
        catch (ToolCallConfirmationRequiredException exception) {
            AssistantMessage assistant = reply.getResult().getOutput();
            List<String> allCallKeys = ToolCallDecisions.toolCallKeys(assistant);
            // Save original prompt/reply, all keys, and pending subset server-side.
            return LoopOutcome.awaitingApproval(
                    pendingApprovalStore.save(prompt, reply,
                            allCallKeys, exception.getToolCallIds(), authenticatedPrincipalId));
        }

        if (execution.returnDirect()) {
            return LoopOutcome.completedWithToolResult(execution);
        }

        prompt = new Prompt(execution.conversationHistory(), options);
        reply = chatModel.call(prompt);
    }

    return LoopOutcome.completedWithAssistantReply(reply);
}
```

This is an orchestration skeleton; `LoopOutcome`, `pendingApprovalStore`, and `authenticatedPrincipalId` are application-defined components. Inject the authenticated principal into the service rather than using global variables or reading principal from the prompt. In each round, `ToolCallingManager` executes tool calls not blocked by policy; if confirmation is required, the exception is thrown before any call in that response runs.

`ToolExecutionResult.conversationHistory()` contains history through the tool responses. The application uses this list to build the prompt for the next round. If `returnDirect()` is `true`, tool results return straight to the caller instead of going back to the model; this holds only when all permitted calls share appropriate `returnDirect` metadata.

### Inserting Application-Owned Business Policy

If policy depends on principal, tenant, or resource state, evaluate each call at the application layer with a policy service. Use `ToolCallDecisions.toolCallKeys(...)` to match evaluation outcomes to each call. The flow can be expressed as:

```text
For each tool call in the original AssistantMessage:
    get the positional key from ToolCallDecisions.toolCallKeys(...)
    outcome = policyService.evaluate(authenticated actor, tool name, arguments)

    if outcome is DENY:
        record a deny decision with a safe message
    if outcome is REQUIRE_APPROVAL:
        save the call in pending state; do not execute the batch yet
    if outcome is ALLOW:
        mark the call as having passed application policy

if at least one call is pending:
    wait for an authorized user's decision
else:
    continue only when every call has a final decision
```

In Spring AI 2.1.0, represent each call's final outcome via `ToolCallDecision.deny(...)` or `ToolCallDecision.allow(...)`, then pass the complete list to the resume overload. When using your own policy service, never pass `allow` on resume for a call awaiting approval. A call denied by policy must retain a deny decision even if the user wants to proceed with other calls.

## 6. Detecting a Response Awaiting Confirmation

When using `ChatClient` with `ToolCallingAdvisor`, the advisor catches `ToolCallConfirmationRequiredException` and returns the `ChatResponse` containing the assistant tool calls. Detect this state using `ToolCallDecisions.awaitingDecision(...)`.

```java
import java.util.Map;
import java.util.List;

import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.model.tool.ToolCallDecisions;

ChatResponse reply = chatClient.prompt()
        .user("Transfer 2,500,000 VND from account A to account B")
        .toolContext(Map.of(
                "principalId", authenticatedPrincipalId,
                "tenantId", authenticatedTenantId))
        .call()
        .chatResponse();

List<String> awaitingKeys = ToolCallDecisions.awaitingDecision(reply);
if (!awaitingKeys.isEmpty()) {
    // Transition to the confirmation prompt UI flow.
}
```

Inspect `chatResponse()` or `chatClientResponse()` to read metadata. `content()` may be empty when the loop pauses and does not indicate that a response is awaiting confirmation. With streaming, awaiting-confirmation metadata resides on the final chunk; an aggregated response does not retain this list of keys.

To display each tool call, extract the message and keys in matching order:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.model.tool.ToolCallDecisions;

AssistantMessage assistant = reply.getResult().getOutput();
List<String> allKeys = ToolCallDecisions.toolCallKeys(assistant);

for (int i = 0; i < assistant.getToolCalls().size(); i++) {
    AssistantMessage.ToolCall toolCall = assistant.getToolCalls().get(i);
    String key = allKeys.get(i);

    // Build a safe summary for the UI from toolCall.name() and arguments.
    // Never use the key as proof of identity or approval authority.
}
```

The key is typically the tool-call ID. If the provider omits IDs or returns duplicate IDs within the same response, Spring AI uses positional keys like `#0`, `#1`. When resuming, you must use the exact stored reply and preserve the order of tool calls.

## 7. Presenting Confirmation Details

Users must understand precisely what will happen when they approve. A confirmation screen should present:

- The action name in business terminology, not just a Java method name.
- Affected resources or accounts.
- Critical values such as amount, currency, recipient, deadline, or outgoing content.
- Impact of the operation and whether it is reversible.
- Which tool calls require confirmation and which were denied by policy.
- Approval expiration and who is authorized to approve.

Never render raw JSON as though it were verified content. Parse arguments, validate against the schema, and build a structured summary from normalized data. If arguments are invalid, do not render an “Approve” button; return an error to the orchestrator to ask the model to regenerate or halt.

Never let users edit arguments directly in the approval UI and resubmit with the same tool-call ID. If they want to change an amount or recipient, require a new tool call so policy re-evaluates the entire action.

## 8. Resuming a Batch with ToolCallDecisions

Once an authorized user decides, the application builds a `ToolCallDecision` for **every** tool call in the response, not only those listed in `awaitingDecision`.

```java
import org.springframework.ai.model.tool.ToolCallDecision;
import org.springframework.ai.model.tool.ToolCallDecisions;

// Illustrative keys; the application extracts real keys from ToolCallDecisions.toolCallKeys(reply.getResult().getOutput()).
ToolCallDecisions decisions = ToolCallDecisions.of(
        ToolCallDecision.allow("call_transfer"),
        ToolCallDecision.deny("call_delete", "The approver rejected the delete operation."));

ToolExecutionResult result = toolCallingManager.executeToolCalls(
        pending.prompt(),
        pending.reply(),
        decisions);
```

`allow(key)` lets the callback run. `deny(key)` returns a default rejection message to the model; `deny(key, message)` returns an application-supplied message as the tool call's result. Because rejection messages go back to the model as tool output, never include internal policy details, sensitive data, or security internals in them.

The manager verifies three conditions before executing:

1. Every tool call in the reply has exactly one decision, including calls that did not require confirmation.
2. Every decision references a key present in the reply.
3. Allowed calls run only against callbacks present in the resuming `Prompt`; no name-based fallback resolution occurs during resume.

Policies are not re-evaluated on the resume overload. This is intentional so configuration changes while waiting cannot let a tool call slip through without a decision. The application must still recheck permissions and business rules in the service immediately before side effects.

If the application implements its own `ToolCallingManager`, override/delegate the `executeToolCalls(Prompt, ChatResponse, ToolCallDecisions)` overload as well. The interface's default method throws `UnsupportedOperationException`; a wrapper delegating only the two-argument overload cannot resume a paused confirmation batch.

### When Multiple Tool Calls Appear in One Response

Suppose the model proposes three actions:

| Tool Call | Policy | Final Decision |
| --- | --- | --- |
| Look up order status | Allowed automatically | `allow` |
| Transfer funds | Requires human confirmation | `allow` or `deny` per user decision |
| Delete record | Forbidden by policy | `deny` with safe message |

If one call requires confirmation, no call in that batch executes until the batch resumes. Upon resume, the application supplies all three decisions. The manager runs only the two allowed calls and returns the rejection result for the denied call. Calls from earlier rounds of the same turn, if already executed, are not automatically rolled back.

## 9. Persisting Pending State and Resuming Safely

Spring AI does not hold approval-wait state on the framework side. A pause is a normal response; resume is another normal call. Therefore, the application must store the required state server-side.

A pending approval record may include:

| Field | Purpose |
| --- | --- |
| `approvalId` | Random ID for clients to reference the approval request |
| `sessionId` / `conversationId` | Identifies the conversation to resume |
| `principalId`, `tenantId` | Requesting actor and verified data scope |
| `prompt` or conversation snapshot | Original context along with tool callbacks/options needed to resume |
| `pausedReply` | Unmodified `ChatResponse` returned by the model, immutable to clients |
| `toolCallKeys` | Key list in original order |
| `awaitingKeys` | Calls awaiting confirmation |
| `policySnapshot` | Policy evaluation results and applied policy version |
| `expiresAt`, `status` | Approval expiration and processing state |

Status can follow a lifecycle:

```text
PENDING_POLICY
    -> WAITING_FOR_APPROVAL
    -> APPROVED / DENIED / EXPIRED
    -> EXECUTING
    -> COMPLETED / FAILED
```

When the user submits a decision, the backend must:

1. Load the pending record from server-side storage by `approvalId`.
2. Authenticate the decision maker and verify they have permission to approve this action.
3. Verify the pending record is not expired, not yet processed, and belongs to the right user/tenant.
4. Claim the state via an atomic update or compare-and-set to prevent two concurrent requests from resuming simultaneously.
5. Build complete `ToolCallDecisions` from policy outcomes and the approver's decisions.
6. Invoke `ToolCallingManager` with the stored prompt and reply to execute.
7. Persist results, mark state completed, and continue the conversation.

Never accept `ChatResponse`, `AssistantMessage`, tool names, or arguments from a client request and pass them directly to `executeToolCalls`. A user could alter the response and forge tool calls with arbitrary arguments. Use only the original reply read from storage that end users cannot modify.

## 10. Continuing the Model After Tools Run

Once the manager executes the decisions, `ToolExecutionResult.conversationHistory()` ends with the assistant reply and the `ToolResponseMessage` containing results for each call in order. If the application manages the conversation manually, use that history as the prompt for the next round:

```java
ToolExecutionResult result = toolCallingManager.executeToolCalls(
        pending.prompt(), pending.reply(), decisions);

if (result.returnDirect()) {
    return result;
}

Prompt nextPrompt = new Prompt(result.conversationHistory(), pending.chatOptions());
ChatResponse nextReply = chatModel.call(nextPrompt);
```

If `nextReply` still contains tool calls, repeat policy checking and execution. A single turn can pause for approval multiple times.

If using a memory/session advisor to maintain conversation history, resume according to that storage model. With `Session Memory`, ensure the session ID is authorized and tool results are appended to the proper session. If the turn ran multiple rounds before pausing, the paused reply only contains the stopping round; prior rounds must be stored in memory inside the tool loop or in the application's conversation store so the model does not lose context.

## 11. Verifying Permissions at Execution Time

Approval is a point-in-time decision. Between user consent and tool execution, resource state or policy may change. Thus, callbacks and services must re-verify decision conditions immediately before any side effect:

- The principal still holds permission to perform the operation.
- The account, order, or resource remains in an eligible state.
- Limits, balances, or transaction amounts remain valid.
- Normalized arguments still match what the user approved.
- Policy version or mandatory constraints have not changed in a way that invalidates the approval.

You can store a hash of the tool name plus normalized arguments in the pending record. On resume, recompute and compare the hash before execution. Do not compare tool names alone: two calls with the same name but different recipient accounts or amounts are completely different actions.

Example service continuing to enforce permissions and state:

```java
public TransferReceipt transfer(
        TransferRequest request,
        AuthenticatedActor actor,
        String idempotencyKey) {

    authorizationService.assertCanTransfer(actor, request.sourceAccountId());
    accountService.assertOwnedByTenant(request.sourceAccountId(), actor.tenantId());
    transferPolicy.assertAllowed(request, actor);

    return transferService.execute(request, idempotencyKey);
}
```

`AuthenticatedActor` must be built from a trusted security context. `idempotencyKey` must be tied to a server-issued approval/action ID. Never use a model-supplied tool-call ID as the sole business idempotency key if retry lifecycles or providers can produce different IDs.

## 12. Timeouts, Rejections, and Abandoned Requests

An approval must never wait indefinitely. Define clear behaviors for:

- **Rejection:** create a deny decision and return a safe message to the model if you want the model to respond or suggest alternatives.
- **Expiration:** mark the approval `EXPIRED` and never auto-allow. You may synthesize deny results before accepting a new turn so the transcript does not leave unresolved tool calls.
- **User cancellation:** mark cancelled and treat like rejection; do not invoke the tool.
- **Policy change:** re-evaluate policy. If the action is no longer valid, reject or require a fresh tool call.
- **Failure on resume:** distinguish failures before side effects from uncertain outcomes after side effects. Use idempotency and execution state to avoid duplicate execution.

If a user sends a new question while the session has pending tool calls, resolve or reject the stale calls before appending the new message. Providers typically reject transcripts containing assistant tool calls without matching tool results. With Session Memory, `SessionTurnAdvisor` may insert a neutral result (“No result was recorded for this tool call.”) when starting a new turn; if the model needs to know the user explicitly rejected, record an explicit deny result instead of relying on the neutral fallback.

## 13. Protecting Approvals Against Replay and Tampering

Spring AI neither authenticates approvers nor prevents replay automatically. Submitting the same `ToolCallDecisions` twice can execute the tool twice. The application must enforce the following controls:

- Permit only authenticated users authorized to approve that specific action category.
- Bind the approval to a specific `approvalId`, session, tenant, tool call keys, and argument hash.
- Use an atomic transition `WAITING_FOR_APPROVAL -> EXECUTING`; only one request can claim it successfully.
- Audit who decided, what they decided, timestamp, policy version, and execution outcome.
- Use an idempotency key for write operations; store results by key so retries never produce new side effects.
- Prevent clients from altering the paused reply, tool names, or arguments.
- Sanitize deny messages since they become tool results read by the model.
- Never log raw prompts, access tokens, or sensitive payloads in default audit/metrics.

If the system requires mandatory pre-operation auditing, write the audit record prior to the side effect or use a transactional outbox. Never treat post-execution telemetry logs as valid approval evidence.

## 14. When to Use Automatic ChatClient vs. Manual Orchestration

Disabling the automatic loop is not always necessary. Spring AI 2.1.0's built-in confirmation integrates directly with `ToolCallingAdvisor`:

| Need | Best Approach |
| --- | --- |
| Only pause marked tools for user confirmation | Use `requiresConfirmation` and `ToolCallConfirmationPolicy` with default `ChatClient` |
| Confirm based on arguments like amount or operation type | Use a custom policy on `ToolCallingManager` |
| Require principal/tenant policy, external approval workflow, or custom pending state storage | Use manual orchestration or an application layer before invoking the manager |
| Require step-by-step approval, progress events, budgets, or custom stop conditions | Drive the loop manually with `ChatModel` and `ToolCallingManager` |
| Only need logging or UI progress updates | Consider hooks or a custom `ToolCallingAdvisor` before writing the whole loop yourself |

Driving the loop manually shifts responsibility for conversation history, round limits, `returnDirect`, errors, timeouts, and resume onto the application. Choose this approach when your control step genuinely needs to intervene in every iteration.

### Version Differences

| Spring AI Version | How to Handle |
| --- | --- |
| 1.x and 2.0.x | Lacks built-in `ToolCallConfirmationPolicy`, `ToolCallDecisions`, and resume overload. Implement the gate at the application layer before calling `ToolCallingManager.executeToolCalls(...)`; store prompt/reply and manage pending state yourself. If policy denies, do not invoke the tool; return a rejection via an application-owned flow or end the turn safely. |
| 2.1.0 and later | Includes `requiresConfirmation`, `ToolCallConfirmationPolicy`, `ToolCallConfirmationRequiredException`, `ToolCallDecisions`, and `executeToolCalls(prompt, reply, decisions)`. Works with `ToolCallingAdvisor` or a manual loop. |

Do not use 2.1.0 API examples against 1.x/2.0.x dependencies without upgrading. On older versions, never call the tool manager before the application gate permits it; the application itself must guarantee no execution path bypasses the wait state.

## 15. Testing Policy Gates and Confirmation Flows

Test policy evaluation, approval state transitions, and tool execution independently. A test verifying only that the UI shows an “Approve” button does not prove the tool is blocked before a decision.

| Scenario | Expected Result to Verify |
| --- | --- |
| Tool without confirmation | Manager executes normally if policy/authorization permits |
| Tool with `requiresConfirmation` | Manager pauses; no call in the response runs |
| Transaction above threshold | Policy requires confirmation |
| Malformed arguments or missing `amountVnd` | Fails safe; never silently skips confirmation or validation |
| Missing principal/tenant permission | Service denies even if user clicked approve |
| User allows | Permitted call runs exactly once |
| User denies | Callback does not run; model receives deny message |
| Batch with multiple calls | One decision per call; denied calls do not run |
| Non-existent key or missing decision | Manager rejects before execution |
| Prompt missing matching callback | Call is not resolved via fallback on resume |
| Expired approval | Does not execute |
| Replay of two concurrent approve requests | Only one request claims the state successfully |
| Crash after side effect | Retry uses idempotency to avoid creating a second transaction |
| Tool call without ID | Resume uses positional keys `#0`, `#1` from original reply |
| Session with pending pause | New turn does not append onto an unresolved transcript |

An integration test should simulate the full flow: model returns a money-transfer tool call, manager requires confirmation, application persists the pending reply, unauthorized approver is rejected, authorized approver proceeds, service re-checks limits, transaction executes once, result is appended to conversation history, and model generates the final answer.

## 16. Implementation Checklist

- [ ] Separate validation, authorization/business policy, and human confirmation.
- [ ] Mark tools with side effects using `requiresConfirmation` or an equivalent policy.
- [ ] Define explicit confirmation thresholds and rules; fail safe when arguments cannot be parsed.
- [ ] Enforce principal, tenant, and resource permissions inside the service.
- [ ] Use `chatResponse()` and `ToolCallDecisions.awaitingDecision(...)` to detect pauses.
- [ ] Present exact actions, resources, and critical values to the approver.
- [ ] Persist original prompt/reply server-side; never accept a paused reply from clients.
- [ ] Supply one `ToolCallDecision` for every call in the response.
- [ ] Verify approver, expiration, policy version, and pending status before resuming.
- [ ] Prevent replay using atomic state transitions and idempotency keys.
- [ ] Reuse a prompt containing the proper tool callbacks when calling `executeToolCalls` to resume.
- [ ] Feed `ToolExecutionResult.conversationHistory()` into the next call round, except for `returnDirect`.
- [ ] Resolve abandoned pending approvals before accepting new turns.
- [ ] Test multi-tool batches, denials, timeouts, replays, policy changes, and post-side-effect failures.

Inserting a policy check or user confirmation step means the application retains authority over when tools execute. The model may propose an operation, but the application validates inputs, checks permissions and business state, requests approval when necessary, and only then passes decisions to `ToolCallingManager`. This structure allows manual orchestration to guard side effects while preserving a valid tool call/result chain for the model.

## References

- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — User-Controlled Tool Execution](https://docs.spring.io/spring-ai/reference/api/tools.html#_user_controlled_tool_execution)
- [ToolCallingManager API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallingManager.html)
- [ToolCallDecisions API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallDecisions.html)
- [ToolCallDecision API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallDecision.html)
- [ToolCallConfirmationPolicy API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallConfirmationPolicy.html)
