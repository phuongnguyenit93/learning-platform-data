# Managing Pending Confirmation and Long-Running Task States

When a model requests a business action, the outcome is not always available immediately within a single tool call. Submitting a wire transfer, canceling an order, or deleting a document may require prior confirmation from an authorized person. Exporting a large report, synchronizing data, or running a multi-step workflow can take minutes to hours. If an application treats every tool call like a synchronous function returning a final outcome, it risks timeouts, duplicate operations on retry, and leaving users unsure of request status.

In the Spring AI Tool Calling module, the model only proposes actions via `@Tool`/`ToolCallback`. **The application is responsible for holding state, checking permissions, handling confirmation, executing, and reporting outcomes.** This lesson covers two related yet distinct flows: *waiting for confirmation before a tool executes* and *a tool accepting a long-running job and returning a job ID*. Both require durable state so processing can resume after HTTP requests end, users close the UI, or an application instance restarts.

## 1. Distinguishing Pending Confirmation from Pending Task Completion

| Scenario | Has the Tool Executed Side Effects Yet? | Status to Display | Next Step |
| --- | --- | --- | --- |
| Model proposes deleting a file, not yet approved | No | `WAITING_APPROVAL` | Authorized person allows or denies |
| User denies the delete command | Must not run | `REJECTED` | Return denial result to model/caller |
| User agrees; system enqueued the request | Command accepted, not yet completed | `QUEUED` | Worker picks up and executes |
| Worker is generating the report | Running | `RUNNING` | Track progress, await result |
| Report has been generated | Completed | `SUCCEEDED` | Provide authorized file/result |
| Worker fails after bounded retries | May have partially executed | `FAILED` | Reconcile and handle errors safely |
| User requests cancellation | May not stop immediately | `CANCEL_REQUESTED` | Worker checks and confirms actual state |

A tool call returning `ACCEPTED` or `QUEUED` does not mean the business operation succeeded. Separate **request acceptance outcome** from **execution outcome**. Similarly, clicking "Confirm" only grants permission to run a specific operation; it does not guarantee the operation already ran or committed.

For example: "Book 200 tickets for the event" needs approval before calling the ticketing API. Meanwhile, "Generate a 12-month sales report" can be enqueued and return `jobId` immediately. For "Approve and export the report," both phases chain together: `WAITING_APPROVAL → QUEUED → RUNNING → SUCCEEDED`.

## 2. State Architecture Lives in the Application

The model's `ChatResponse` is data from a single interaction turn. `ToolContext` carries application identity and parameters to callbacks during that execution turn. Neither **replaces a durable business state store**. In particular, a `ToolCallingAdvisor` awaiting human confirmation does not hold a Java thread blocked indefinitely.

A practical architecture includes:

- **Chat controller/orchestrator**: invokes the model, detects tools needing confirmation, returns status to the UI.
- **Approval store**: persists approval requests, original tool calls, caller, deadline, status, and decision; disallows client tampering with tool calls.
- **Policy/authorization service**: authenticates approvers and re-checks permissions at execution time.
- **Job store + queue/outbox**: manages long-running jobs and reliably hands off work to workers.
- **Worker/business service**: executes side effects idempotently, updating progress and outcomes.
- **Status API/notification**: lets users inspect progress, request cancellation, or retrieve final results.

```mermaid
flowchart TD
    U["User requests action"] --> M["ChatClient + ToolCallingAdvisor"]
    M --> Q{"Tool requires confirmation?"}
    Q -->|Yes| A["Save approval record and paused reply"]
    A --> W["WAITING_APPROVAL"]
    W --> D{"Authorized person decides"}
    D -->|Deny| X["REJECTED + safe tool response"]
    D -->|Allow| R["Resume exact paused reply via ToolCallingManager"]
    Q -->|No| R2["Tool callback"]
    R --> R2
    R2 --> J{"Long-running task?"}
    J -->|No| F["Business outcome"]
    J -->|Yes| P["Write job + outbox, return jobId"]
    P --> B["Worker: QUEUED → RUNNING"]
    B --> C{"Outcome"}
    C -->|Success| S["SUCCEEDED"]
    C -->|Error| E["FAILED / bounded retry"]
    S --> N["Status API / notification"]
    E --> N
    F --> N
    X --> N
```

For tools calling payment services or shipping carriers, there is always a chance an external outcome committed before the caller received a response. Therefore, never rely on an in-memory boolean to assert whether an operation has or has not executed.

## 3. Designing a Clear State Machine

Statuses should be stable enums/codes governed by transition rules. Never use arbitrary strings emitted by the model as execution states.

```java
public enum WorkflowStatus {
    WAITING_APPROVAL,
    APPROVED,
    REJECTED,
    EXPIRED,
    QUEUED,
    RUNNING,
    SUCCEEDED,
    FAILED,
    CANCEL_REQUESTED,
    CANCELLED
}
```

| Current Status | Valid Transitions | Condition |
| --- | --- | --- |
| `WAITING_APPROVAL` | `APPROVED`, `REJECTED`, `EXPIRED` | Valid decision within deadline |
| `APPROVED` | `QUEUED` | Permissions re-verified and execution command durably persisted |
| `QUEUED` | `RUNNING`, `CANCEL_REQUESTED` | Worker claims job or cancellation requested |
| `RUNNING` | `SUCCEEDED`, `FAILED`, `CANCEL_REQUESTED` | Based on actual worker execution outcome |
| `CANCEL_REQUESTED` | `CANCELLED`, `SUCCEEDED`, `FAILED` | Cancellation may arrive too late after side effect occurred |
| `REJECTED`, `EXPIRED`, `SUCCEEDED`, `FAILED`, `CANCELLED` | Terminal | Do not auto-rerun; business retry creates a new attempt/job appropriately |

You can add `FAILED_RETRYABLE` or `TIMED_OUT` if operations need finer distinction. What matters is defining **which states are mutable, which are terminal, who is allowed to transition them, and what evidence justifies a transition**. An HTTP request timing out does not necessarily mean the background task failed.

Minimum durable fields for a job:

```java
public record WorkflowView(
        String operationId,
        WorkflowStatus status,
        String action,
        String resourceId,
        Instant createdAt,
        Instant updatedAt,
        Instant expiresAt,
        Integer progressPercent,
        String resultReference,
        String errorCode) {
}
```

`operationId` identifies the business workflow. It differs from `conversationId`, `requestId`, and an individual tool-call ID. You can store those IDs for audit correlation, but never use a tool-call ID as a business deduplication key across requests.

## 4. Spring AI 2.1: Requiring Confirmation Directly on Tools

Starting in Spring AI **2.1.0**, Tool Call Confirmation is a built-in mechanism. Side-effecting tools are annotated with `requiresConfirmation = true`. When the model proposes calling one, `ToolCallingManager` checks `ToolCallConfirmationPolicy` **before execution**.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class ReportTools {

    private final ReportJobService reportJobService;

    public ReportTools(ReportJobService reportJobService) {
        this.reportJobService = reportJobService;
    }

    @Tool(
        description = "Start generating a revenue report after user confirmation.",
        requiresConfirmation = true,
        returnDirect = true
    )
    public JobAccepted requestRevenueReport(
            @ToolParam(description = "Reporting period code, format yyyy-MM") String period,
            ToolContext context) {

        CallerContext caller = requireCaller(context);
        return reportJobService.submitIdempotent(caller, period);
    }
}
```

This example assumes `JobAccepted`, `ReportJobService`, `CallerContext`, and `requireCaller` are application-defined types/methods. The tool is **invoked only after an allow decision**; when executed, it persists the job durably and immediately returns the acceptance receipt. `returnDirect = true` can return the `JobAccepted` result directly to the caller without an extra model round-trip. If a single model reply contains multiple tool calls, `returnDirect` takes effect only when **all** tools invoked in that turn are configured for return-direct.

Tools without `requiresConfirmation` can still require approval via policy:

```java
ToolCallConfirmationPolicy policy =
        ToolCallConfirmationPolicy.fromToolMetadata()
            .or(ToolCallConfirmationPolicy.forTools("deleteFile", "transferMoney"));

ToolCallingManager manager = ToolCallingManager.builder()
        .toolCallConfirmationPolicy(policy)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                ToolCallingAdvisor.builder()
                    .toolCallingManager(manager)
                    .build())
        .defaultTools(new ReportTools(reportJobService))
        .build();
```

With Spring Boot auto-configuration, the default manager already honors `requiresConfirmation`. You can add tool names via `spring.ai.tools.confirmation.tools`; custom policy beans are merged as well. Example:

```yaml
spring:
  ai:
    tools:
      confirmation:
        enabled: true
        tools: deleteFile,transferMoney
```

The APIs in this section belong to **Spring AI 2.1.0**. When using Spring AI 1.x or 2.0.x, build an application-managed approval gate instead of copying `requiresConfirmation` or `ToolCallDecisions` as if they existed in every version.

## 5. Where Does the Framework Pause When Confirmation Is Needed?

In Spring AI 2.1, when any tool call in **the same model reply** requires confirmation:

1. `ToolCallingManager` evaluates the policy before executing any tool in that reply.
2. If confirmation is required, it throws `ToolCallConfirmationRequiredException`; **no tool in that reply executes**.
3. `ToolCallingAdvisor` stops the loop and returns a `ChatResponse` containing the pending tool calls.
4. Metadata holds the keys of the calls awaiting a human decision.
5. The application persists the paused reply and displays the intended action.

Do not use `.content()` to detect a pause: the reply's text is usually empty. Inspect `.chatResponse()` or `.chatClientResponse()`, and check `ToolCallDecisions.awaitingDecision(reply)`.

```java
ChatResponse reply = chatClient.prompt()
        .user("Generate the revenue report for November 2026.")
        .call()
        .chatResponse();

List<String> awaiting = ToolCallDecisions.awaitingDecision(reply);

if (!awaiting.isEmpty()) {
    AssistantMessage assistant = reply.getResult().getOutput();
    List<String> keys = ToolCallDecisions.toolCallKeys(assistant);

    // Application: persist original reply in a trusted store and generate approvalId.
    // Use keys to map each tool call accurately to the approver's decision.
    approvalService.persistPause(
            conversationId, callerContext, reply, keys, awaiting);
}
```

This illustration assumes an application-defined `approvalService` bean. When streaming, pending-decision metadata appears on the **final chunk** carrying tool calls; standard aggregated text may drop this metadata. Streaming UIs must inspect the final chunk rather than only rendering text tokens.

Decision keys are normally the tool call IDs, though if the model omits IDs or emits duplicates, Spring AI falls back to positional keys like `#0`, `#1`. Never reconstruct keys solely from tool names: the same tool can appear multiple times with different arguments.

## 6. Persisting an Approval Request That Survives Restarts

For asynchronous approval, store state in the application's database/transactional store. It can be modeled as:

```java
public record PendingApproval(
        String approvalId,
        String operationId,
        String conversationId,
        String initiatorSubjectId,
        String tenantId,
        Instant createdAt,
        Instant expiresAt,
        long version,
        String displaySummary,
        String callDigest,
        WorkflowStatus status) {
}
```

Alongside these fields, persist the **original paused `ChatResponse`**, prompt/conversation, and tool callbacks needed to resume in an access-controlled store. When serializers cannot store Java objects directly, define an application serialization format and test exact round-tripping of tool-call IDs, names, arguments, call ordering, and message metadata. Never store credentials inside arguments.

Store a canonical display summary alongside it:

- Business action name: "Delete documents", "Send payment", "Export report".
- Affected resource: order ID, record count, or date range.
- Expected impact and reversibility.
- Caller, tenant, creation timestamp, and confirmation deadline.
- Resource version or action hash if details might change.

When an approver sees "Delete 3 documents", the application must bind the decision to those exact three documents. Never allow the frontend to submit modified arguments or swap resource IDs at confirmation time. If action/arguments change, create a new approval request.

**An approval ID is not an access credential.** Even if the ID is unguessable, the backend must still authenticate the approver and check tenant, role, and resource policy at approval time.

## 7. Receiving Decisions Safely

An API can accept a compact payload like:

```json
{
  "approvalId": "apr_7a4f2c",
  "decision": "APPROVE",
  "expectedVersion": 3
}
```

The frontend never submits the original tool call, JSON arguments, or conversation history for the backend to execute. The backend loads the paused reply **from its trusted store**, checks expiration, permissions, and current status, and builds decisions corresponding to each call.

For a reply with multiple calls, Spring AI requires **every call to have a decision**, including calls the policy did not initially flag for confirmation. For example:

```java
ToolCallDecisions decisions = ToolCallDecisions.of(
        ToolCallDecision.allow("call_1"),
        ToolCallDecision.deny("call_2"),
        ToolCallDecision.deny("call_3", "User declined.")
);
```

`allow(key)` permits the call to run; `deny(key)` generates a denial tool result without invoking the callback. The deny message is sent to the model as a tool result: sanitize it and never leak internal reasons or secrets. If your system supports only "approve all or deny all," supply matching decisions for **every** call without skipping unflagged calls.

After confirmation, re-check business policies such as resource permissions, limits, and transaction state. Approval neither bypasses authorization nor waives subsequent confirmation if an operation triggers new side effects.

## 8. Resuming the Exact Tool Calls and Conversation History

Spring AI 2.1 provides the `ToolCallingManager.executeToolCalls(prompt, reply, decisions)` overload. The prompt must carry the tool definitions/callbacks the original reply was permitted to call; `reply` is the stored copy untouched by the client.

Example when **the application owns full conversation history**:

```java
// Execute on the backend after the decision is verified and durably persisted.
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(reportTools))
        .toolContext(Map.of("caller", callerContext))
        .build();

Prompt originalPrompt = new Prompt(storedConversation, options);
ChatResponse storedReply = approvalStore.loadPausedReply(approvalId);

ToolExecutionResult executed = toolCallingManager.executeToolCalls(
        originalPrompt, storedReply, decisions);

if (executed.returnDirect()) {
    // Application converts tool results directly into a caller response.
    // Spring AI also provides ToolExecutionResult.buildGenerations(executed).
    return respondWithDirectResult(executed);
}

ChatResponse continued = chatClient.prompt()
        .messages(executed.conversationHistory())
        .call()
        .chatResponse();

return respondWithChatResponse(continued);
```

`storedConversation`, `approvalStore`, and `respondWith...` are application-implemented here. When using a memory/session advisor instead of managing history manually, pass tool responses in a way compatible with the advisor to avoid duplicating history messages. Spring AI documents for `MessageChatMemoryAdvisor`: after `executeToolCalls`, send only the **latest `ToolResponseMessage`** with the right `conversationId` so memory supplies the prior turns.

**Never call `executeToolCalls(prompt, reply)` without decisions to "bypass" a confirmation pause.** Every call requires a decision. Also ensure resumption executes at most once at the application layer: the framework does not automatically prevent replays. Submitting the same decision twice will run side effects twice unless the application guards against it.

## 9. Blocking Double Approvals, Replays, and Race Conditions

Two approvers clicking "Approve" simultaneously or a frontend retrying a POST on network drop are normal events. Use atomic state transitions such as optimistic locking/compare-and-swap:

```sql
UPDATE approval_request
SET status = 'APPROVED', version = version + 1,
    decided_by = :approver, decided_at = :now
WHERE approval_id = :approvalId
  AND status = 'WAITING_APPROVAL'
  AND version = :expectedVersion
  AND expires_at > :now;
```

Check the updated row count:

- `1`: transition succeeded; create the execution command/outbox **in the same transaction**.
- `0`: already processed, expired, or version mismatched; return current state without re-running the tool.

Do not treat changing `APPROVED` in the database as proof the tool already executed. After commit, a worker/dispatcher picks up the execution command. Bind the command to a stable `operationId`/idempotency key and persist each attempt's result. Using a transactional outbox prevents losing commands if the process crashes between committing approval and enqueuing to a broker.

To stop retries from identical user submissions (e.g., repeating "Generate November report"), enforce a unique constraint on `(tenantId, actorId, action, businessKey)` within an active window. Sharing a tool call ID only correlates tool responses in one turn; it does not ensure exactly-once transactions.

## 10. Designing Tools That Return Immediately Upon Accepting Long Jobs

A tool should not keep an LLM/HTTP connection open until a long-running job finishes. The callback can validate, create a durable job, and return an **acceptance receipt**:

```java
public enum JobStatus {
    QUEUED, RUNNING, SUCCEEDED, FAILED, CANCEL_REQUESTED, CANCELLED
}

public record JobAccepted(
        String jobId,
        JobStatus status,
        Instant acceptedAt,
        String statusHint) {
}

public record JobProgress(
        String jobId,
        JobStatus status,
        int completedUnits,
        int totalUnits,
        Instant updatedAt,
        String resultReference,
        String errorCode) {
}
```

Launcher tools (services are application components):

```java
@Tool(description = "Start report export. Returns a jobId for tracking without waiting for the file.")
public JobAccepted startExport(
        @ToolParam(description = "Report month in yyyy-MM format") String month,
        ToolContext context) {

    CallerContext caller = requireCaller(context);
    return exportService.validateAndEnqueue(caller, month);
}

@Tool(description = "Check report export job status by jobId.")
public JobProgress getExportStatus(
        @ToolParam(description = "Job ID returned upon creation") String jobId,
        ToolContext context) {

    CallerContext caller = requireCaller(context);
    return exportService.findVisibleJob(caller, jobId);
}
```

Example acceptance tool result:

```json
{
  "jobId": "job_e528",
  "status": "QUEUED",
  "acceptedAt": "2026-11-27T09:00:00Z",
  "statusHint": "Use getExportStatus with jobId to check progress."
}
```

The response should state "Request accepted" rather than "Report created." Never expose public file URLs, credentials, or internal paths in the result; once finished, return an opaque reference and enforce permissions at the download endpoint.

`startExport` is a brief entry point; durability lives in `exportService`, the job store, and the worker. Using `CompletableFuture.runAsync(...)` inside the request process without persistence is suitable only for demos because restarts drop jobs and lack retry/reconciliation mechanisms.

## 11. Workers, Outbox, and Recoverability

A long-running job pipeline typically follows these steps:

1. **Validate** inputs/permissions and check business idempotency keys.
2. **Persist** a `QUEUED` job alongside an outbox event in one transaction.
3. **Dispatch** the outbox to the broker; apply bounded retries on publish failure.
4. **Claim** the job via a lease or atomic state transition so only one worker owns the active attempt.
5. **Execute** business steps, persisting progress/checkpoints durably.
6. **Finish** with the final outcome or normalized error code, record audits, and emit notifications.

```mermaid
sequenceDiagram
    actor U as User
    participant API as Spring API / Tool
    participant DB as Job Store + Outbox
    participant Q as Broker
    participant W as Worker
    U->>API: Start export
    API->>DB: Save QUEUED job + event in transaction
    DB-->>API: jobId
    API-->>U: 202 Accepted / JobAccepted
    DB->>Q: Outbox dispatcher publishes
    Q->>W: Deliver job
    W->>DB: Claim attempt + RUNNING
    W->>W: Process + checkpoint
    W->>DB: SUCCEEDED / FAILED
    W-->>U: Notification or UI update
```

Brokers generally provide **at-least-once** delivery; workers can receive the same job multiple times. Preventing duplicate execution requires idempotency keys, unique constraints, lease/claim logic, and reconciliation when an external step commits before local state updates.

For multi-step operations that cannot roll back atomically, use workflows/sagas and compensation steps when supported by the domain. Never claim "exactly once" simply because an in-memory consumer processed a message once.

## 12. Retries, Timeouts, Progress, and Cancellation

Design retries by error category:

| Error | Appropriate Action |
| --- | --- |
| HTTP 503 or transient timeout reading data | Bounded retry with exponential backoff + jitter |
| Validation error or missing approval | No automatic retry; require correction/confirmation |
| Insufficient permissions | Stop, return generic error; do not let model probe IDs |
| Payment API times out after sending command | Query status by idempotency key; do not blindly send another command |
| Overall workflow deadline exceeded | Mark `FAILED`/`TIMED_OUT` per contract and reconcile external state |

Persist `attemptCount`, `nextRetryAt`, `deadlineAt`, `lastHeartbeatAt`, and `errorCode` on the job. Use heartbeat/lease timeouts to detect disconnected workers, and reassign work only when idempotency allows.

Progress should reflect meaningful business units: `completedUnits/totalUnits`, pages exported, or stage "aggregating data." Never fabricate percentages merely to make the UI look active.

Job cancellation is **cooperative**:

- `CANCEL_REQUESTED` means the system accepted the request; workers must check it at checkpoints.
- `CANCELLED` is recorded only after confirming no work remains active or execution stopped safely.
- If an external operation already completed, final status can still be `SUCCEEDED` despite a late cancellation request. Display the true outcome and any available compensation options.
- For multi-step writes, never arbitrarily kill a thread while a transaction is committing.

Bound the overall workflow deadline, per-dependency timeouts, and retry counts. An enqueued command must remain managed even if the user closes the tab or disconnects SSE.

## 13. Status Tracking: REST Polling, SSE, WebSocket, and Webhooks

For APIs, you can use:

```http
POST /api/report-jobs
202 Accepted
Location: /api/report-jobs/job_e528

GET /api/report-jobs/job_e528
200 OK
Content-Type: application/json
```

Status payload:

```json
{
  "jobId": "job_e528",
  "status": "RUNNING",
  "progress": {
    "completedUnits": 35,
    "totalUnits": 100
  },
  "updatedAt": "2026-11-27T09:02:00Z",
  "resultReference": null
}
```

- **REST polling**: simple; use backoff intervals and stop on terminal states or deadline expiry.
- **SSE**: streams one-way progress with monotonically increasing event IDs, supporting reconnect and state reload from the store.
- **WebSocket**: suited for UIs sending/receiving multiple event types; still enforce per-channel and per-job authorization.
- **Webhook**: suited for service-to-service; sign with HMAC/signatures, verify timestamps, prevent replays, and use idempotent delivery retries.

Prefer letting the UI/status API track jobs directly instead of having the model call `getExportStatus` every few seconds, which wastes tokens and risks infinite tool-call loops. If the model must summarize progress, invoke the tool only when the user asks or on major milestones, with polling/round caps.

When a job finishes, notifications must not expose sensitive data or overly permissive links. The result download endpoint must re-verify permissions at download time rather than relying on possession of `jobId`.

## 14. Confirmation Deadlines and Abandoned Pauses

Every confirmation request needs an explicit `expiresAt`. On expiration, transition `WAITING_APPROVAL → EXPIRED` via an atomic update; never execute the tool. Cases to handle include:

- User denies: generate a denial tool result, record audit, and report outcome.
- User never responds: expire and close the pause per policy.
- User sends a new message in the same conversation: resolve/cancel the pending pause before accepting a new turn.
- Approver approves after permissions were revoked: reject at execution time.
- Client submits a decision a second time: return the already-processed state without re-running.

In Spring AI 2.1, a paused reply may contain assistant tool calls **without a corresponding `ToolResponseMessage`**. Many providers reject conversation histories containing unanswered tool calls. With legacy Chat Memory, the application must close abandoned calls with denial decisions before accepting new input. With Session Memory, `SessionTurnAdvisor` can record neutral results for abandoned calls when a new turn begins to keep history valid. Once new input is accepted, **never resume** the old pause.

Never let an approval request stay open indefinitely. Enforce TTLs, periodic expiration sweeps, audit retention, and deletion policies per business requirements.

## 15. Chat Memory, Sessions, and Job State Are Two Separate Stores

Spring AI 2.1 recommends Session Memory for multi-step conversation history. `SessionAdvisors` maintain tool-call/tool-response transcripts per turn, while the **job store** remains responsible for active job state.

| Data | Where to Store | Why |
| --- | --- | --- |
| User/assistant/tool messages | Session Memory or conversation store | Gives the model accurate conversational context |
| Paused reply awaiting approval | Trusted approval store/session event | Resumes exact calls, IDs, and arguments |
| Decision of who approved and when | Approval/audit database | Accountability and replay prevention |
| `QUEUED/RUNNING/SUCCEEDED`, progress, result | Job database | Readable across instances; survives restarts |
| Retry attempts, leases, outbox | Worker/queue infrastructure | Ensures progress and reconciliation |
| Output documents | Authorized object storage | Keeps large files out of model context |

When a turn invokes read tools first and only pauses on a tool needing confirmation, memory outside the tool loop may miss intermediate turns before the pause. To resume with complete context, use in-loop memory or Session Memory to preserve the tool transcript. Never store only the last assistant reply and assume earlier context remains intact.

Versions 1.x and 2.0.x lack 2.1's Tool Call Confirmation API. On those versions, build the approval gate in the application orchestration layer: intercept raw tool calls via user-controlled execution, persist pending requests, and invoke callbacks only when policy allows. State databases, outboxes, and authorization principles remain identical.

## 16. Security Rules for Approvals and Jobs

Approval requests can be abused if the application trusts model arguments or display text instead of inspecting the canonical execution record:

- **Trusted identity:** `subjectId`, `tenantId`, and roles come from authentication/application-created `ToolContext`, never from model arguments.
- **Scoped permissions:** confirm the specific action and resource; verify permissions both when creating the request and when executing after approval.
- **Immutable request:** backend keeps the original paused reply in a store clients cannot modify; checksums/hashes guard integrity.
- **No replay:** each approval resolves at most once; commands carry stable idempotency keys.
- **Proper scoping:** knowing `jobId` grants no right to view status/results; every request checks tenant, owner, and ACLs.
- **No data leakage:** denial messages, status APIs, and notifications never include sensitive raw arguments, exception messages, credentials, or stack traces.
- **Prompt injection:** tool outputs or user inputs can never self-approve a tool. Approval requires an authorized human decision through a trusted interface.
- **Sensitive data in audits:** minimize stored fields, encrypt if needed, and enforce retention and read ACLs.

When a user approves a high-risk side effect, the UI should display amounts, units, recipients, resources, and expected impacts from backend-normalized data. Never use model-generated prose as the sole representation of impact.

## 17. Testing the State Machine and Resumption

Tests should verify both state transitions and the actual count of executed side effects.

| Scenario | Expected Behavior |
| --- | --- |
| Tool requires confirmation | `ToolCallingAdvisor` pauses; callback has not run |
| Reply has two tools, one requires confirmation | No call in the reply runs before a decision |
| User denies | Denied tool does not run; model receives a safe denial result |
| Missing decision for one call | Manager rejects resumption before execution |
| Client constructs its own paused reply | Backend rejects; loads only server-stored copy |
| Two approvers submit decisions simultaneously | Only one CAS succeeds; zero duplicate executions |
| Approval expires | Not dispatched; `EXPIRED` persisted durably |
| App restarts while awaiting approval | Approval remains visible and processable |
| Job enqueued then HTTP connection drops | `jobId` remains queryable; worker keeps running |
| Broker delivers duplicate | Only one business effect via idempotency/claim |
| Worker crashes mid-task | Lease/reconciliation recovers without duplicating side effects |
| User requests cancel after commit | Shows actual status; never falsely claims rollback |
| Status API called for another tenant's job | Rejects without leaking data |
| Dependency failure | Bounded retries; never lets model loop infinitely on tool calls |
| Pause abandoned then user sends new turn | Closes pause; history has no dangling unanswered tool calls |

Example test verifying no execution before confirmation:

```java
@Test
void shouldNotExecuteToolBeforeConfirmation() {
    ChatResponse paused = chatClient.prompt()
            .user("Delete file report-42")
            .call()
            .chatResponse();

    assertThat(ToolCallDecisions.awaitingDecision(paused)).isNotEmpty();
    verify(fileService, never()).delete(anyString());
}
```

This test assumes a stub model returning a `deleteFile` tool call configured with `requiresConfirmation`. Concurrency tests should hit the decision endpoint in parallel to confirm only one transition succeeds, while mocking downstream to verify actual execution counts. Use integration tests with real databases/brokers when idempotency, outboxes, or transaction boundaries are critical.

## 18. Observability and Operational Criteria

So users and operators know whether tasks are healthy or stuck, monitor:

- Rate of requests stuck in `WAITING_APPROVAL`, p50/p95 approval wait times, and expiration rates.
- Latency from `APPROVED` to `QUEUED`, `QUEUED` to `RUNNING`, and `RUNNING` to terminal states.
- Counts of retries, timeouts, dead letters, lost heartbeats, and jobs needing reconciliation.
- Successful cancellation rate vs. too-late cancellation rate after side effects occurred.
- Blocked duplicate/replay decisions and authorization-denied requests.
- Duplicate jobs deduplicated via idempotency keys.

Correlate using `approvalId`, `operationId`, `jobId`, `conversationId`, and trace IDs without putting raw arguments into metric labels. Alert when `RUNNING` jobs miss heartbeats or `WAITING_APPROVAL` exceeds SLAs. An API timeout alone never proves a job failed; cross-check the job store and external systems.

## 19. Implementation Checklist

- [ ] Distinguish pending-confirmation state from long-running job state.
- [ ] Define a clear state machine and transition rules, including expiration and cancellation.
- [ ] Annotate side-effecting tools needing approval with `requiresConfirmation` on Spring AI 2.1, or build an explicit approval gate on older versions.
- [ ] Inspect `ChatResponse` and `ToolCallDecisions.awaitingDecision`; never rely on `content()` to detect pauses.
- [ ] Persist paused replies and prompt/tool definitions in a trusted store; never accept them from clients on resume.
- [ ] Provide one decision per tool call; preserve tool call IDs and ordering.
- [ ] Authenticate approver, tenant, permissions, resource version, deadline, and action digest before running.
- [ ] Use CAS/optimistic locking and a transactional outbox to prevent double approvals or lost commands.
- [ ] Side effects and retries use business idempotency keys, not tool call IDs.
- [ ] Long-running tools return `jobId` with `QUEUED/ACCEPTED` quickly; never keep LLM calls open until completion.
- [ ] Workers enforce claims/leases, deadlines, bounded retries, checkpoints, and outcome reconciliation.
- [ ] Status APIs, SSE, and webhooks enforce authentication and per-job authorization.
- [ ] Job cancellation is cooperative; never promise rollback once external side effects commit.
- [ ] Resolve abandoned pauses before new turns so tool-call/tool-result history stays valid.
- [ ] Separate Session Memory/conversation stores from the business job store.
- [ ] Test pause/resume, duplicate decisions, restarts, broker duplicates, cross-tenant access, and late cancellations.

## References

- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — ChatClient Session Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)

A safe tool-calling system does not hold model connections open waiting for human approval or long-running background jobs. The model proposes actions; the application pauses, persists state, and requests authorized decisions; then dispatchers/workers execute idempotently while status APIs report real progress. Separating **decision**, **work acceptance**, and **business completion** ensures users always know what happened and lets the system recover cleanly from errors or restarts.
