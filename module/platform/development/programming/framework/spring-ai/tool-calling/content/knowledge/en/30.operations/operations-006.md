# Controlling Enablement or Revocation of Failing Tools

> **Chapter:** Operations  
> **Module:** `SPRING_AI_TOOL_CALLING` — integrating business tools with Spring AI  
> **Focus version:** Spring AI **2.1.0**. Specific mechanisms of providers or MCP tools may differ; examples in this lesson use `ChatClient`, `@Tool`, `ToolContext`, and `ToolCallingAdvisor`.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **pausing**, **disabling advertisement**, and **revoking execution permissions** for a tool when an external service fails or the tool is no longer safe.
2. Design a **kill switch** that takes effect both in the tool list sent to the model and at the point where the Java application is about to execute.
3. Explain the execution paths that can cause a tool disabled at the prompt layer to still run—especially `defaultTools`, `ToolCallbackResolver`, in-flight requests, and application nodes that have not yet received the new configuration.
4. Implement a Spring AI 2.1.0 example featuring per-request tool configuration, a status gate check, and safe degradation messaging.
5. Establish an incident response, blocking verification, controlled recovery, and incident recording workflow.

## 1. Operational Scenario: Tool Still Registered While External Service Fails

A shipment-tracking assistant is granted `getShipmentStatus` to query current status from a carrier. During peak hours, the carrier's system repeatedly returns HTTP 503 or times out. The model still sees the tool description, keeps trying to invoke it, and hits errors; users wait longer and token budgets inflate due to repeated model → tool → model rounds.

Worse still, a data-mutating tool can cause unintended side effects if a downstream service is returning inconsistent data. In scenarios involving leaked credentials or suspected unauthorized use, **hiding the tool in the prompt is not enough**: requests already started before the change may still be preparing to execute.

The goals of operational controls are:

- Stop **new** requests to the failing tool as early as possible.
- Block execution **right at the application boundary** for tool calls already produced, including calls originating from in-flight requests.
- Keep capabilities that do not depend on that tool working; clearly communicate that current data cannot be verified right now.
- Record who changed the state, reason, scope, timestamp, outcome, and reopening conditions.
- For security incidents, revoke credentials/permissions on the target service and handle already-launched tasks.

**Principle:** The model **proposes** calling a tool; the Spring AI application is responsible for executing it. Telling the model "do not call it anymore" is guidance, whereas the decision "may it run or not" must live in Java code or the target system's policy.

## 2. Properly Understanding the Three Levels of Control

| Action | Effect | When to Use | How It Can Be Restored |
|---|---|---|---|
| **Disable advertisement** (hide/disable discovery) | Omit `ToolCallback` from new requests' tool set | Tool is malfunctioning; need to reduce model call proposals | Re-enable after sufficient health signals |
| **Pause execution** (pause) | Handler rejects new calls in Java even if the model already emitted a tool call | High timeouts, overloaded downstream; need to block in-flight calls at the execution boundary | Run health checks, reopen gradually by scope |
| **Revoke** (revoke) | Block at handler and revoke permissions downstream (e.g., credentials/tokens, network policies, or service permissions) | Secret leak, suspected unauthorized access, tool corrupting data | Issue new credentials/permissions, security approval, and testing before reopening |

The first two actions are typically used together. **Disabling advertisement** reduces the likelihood of the model generating tool calls; **pausing execution** protects the system for requests that already sent tool descriptions earlier. **Revocation** is a higher emergency level that must take effect in the external execution system outside the application.

Minimal state model example:

```mermaid
stateDiagram-v2
    [*] --> ENABLED
    ENABLED --> PAUSED: timeouts / errors spike
    ENABLED --> REVOKED: security threat detected
    PAUSED --> REVOKED: incident escalated
    PAUSED --> ENABLED: verified and reopened with controls
    REVOKED --> PAUSED: new credentials issued / threat resolved
    note right of REVOKED
        Never auto-recover to ENABLED
        just because downstream returns 200
    end note
```

The `ENABLED/PAUSED/REVOKED` states here are an **application design**, not three built-in states in the Spring AI API. State-transition actions must go through an authorized and audited operational workflow.

## 3. Where Should the Switch Live to Actually Take Effect?

Multiple layers must be accounted for, because no single layer covers every point in time and every execution path.

| Layer | Decision | Typical Control Point | Limitation |
|---|---|---|---|
| **Model advertisement** | Which tools does the model see on a new request? | `chatClient.prompt().tools(...)` via allowlist after reading incident status | Cannot retract tool definitions already sent in an in-flight request |
| **Resolution and orchestration** | Which tools is the model allowed to invoke from received names/callbacks? | `ToolCallingManager` / `ToolCallbackResolver`, per-request tool grant policy | Fallback settings can expose execution paths outside the request list |
| **Java handler** | May a specific call begin? | Status guard check right inside the `@Tool` method or `ToolCallback` adapter | Commands already past the guard and running need separate handling |
| **External service** | Do credentials/tenant/network rules permit the operation? | IAM, ACL, API gateway, token revocation, stopping workers/queues | Propagation lag exists, and committed mutations may be irreversible |
| **Operational control** | Who may re-enable, at what scope, and when? | Central feature flag, ops dashboard, audit trail, canary | Distributed config can skew across nodes without synchronization |

### Spring AI 2.1.0 Behaviors That Easily Cause Confusion

**1. `.tools(...)` does not remove `.defaultTools(...)`.** `ChatClient` documentation confirms the two sets are **merged**. If you configured `defaultTools(failingTool)`, omitting `failingTool` on a subsequent request **does not make it disappear**. For tools needing incident control, avoid registering them as always-on defaults; use a per-request allowlist or build a dedicated `ChatClient` without that default tool.

**2. Name-based resolution has a fallback path.** According to Spring AI 2.1.0 docs, `spring.ai.tools.resolution.fallback.enabled` defaults to `false`. If set to `true`, a tool absent from the request yet present in `ToolCallbackResolver` can still be resolved by name and executed when the model calls it. Therefore, in systems requiring strong revocation, keep fallback off or constrain the resolver with an allowlist and mandatory guards. Never treat hiding a tool from the request list as a complete authorization mechanism.

**3. Disabling `ToolCallingAdvisor` is not equivalent to revoking a tool.** Setting `spring.ai.chat.client.tool-calling.enabled=false` disables `ChatClient`'s **automatic execution loop**, yet tool definitions may still be sent to the model. The application would then have to handle tool-call responses manually if it uses tools. This is an orchestration toggle, **not a kill switch for a single tool**.

**4. Low-level `ChatModel` returns tool calls without auto-executing them.** In Spring AI 2.1.0, calling `ChatModel` directly requires the application to orchestrate the loop and check tools itself before invoking `ToolCallingManager`. Do not copy a "the framework already blocked it" assumption from `ChatClient` into a custom orchestrator.

**5. Tools from MCP or dynamic registries must also be checked.** Disabling a provider/registry, invalidating cached tool lists, and blocking at the execution gate are distinct actions. If a tool can still be resolved through an in-memory cached callback, removing it from an admin screen is insufficient proof that it is fully blocked.

## 4. Spring AI 2.1.0 Example: Two Checks Around a Tool

Suppose `getShipmentStatus` is a **read-only** tool querying downstream through `ShipmentQueryService`. The application wants to pause the tool without redeploying the entire assistant.

The design includes:

1. Checking status **before building the request**, adding the tool to `ChatClient` only when `ENABLED`.
2. Re-checking inside the `@Tool` method itself, in case the switch flipped to `PAUSED/REVOKED` after the request was already sent to the model.
3. Obtaining real identity via `ToolContext` from the server and authorizing inside the domain service. The model only supplies the tracking ID, never access rights.
4. Returning a predetermined degraded message when the system knows the tool is unavailable, instead of asking the model to guess the status.

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

// Application-defined state model.
enum ToolMode { ENABLED, PAUSED, REVOKED }

@Component
final class ShipmentToolGate {
    private final AtomicReference<ToolMode> mode =
            new AtomicReference<>(ToolMode.ENABLED);

    boolean availableForNewRequests() {
        return mode.get() == ToolMode.ENABLED;
    }

    void requireExecutionAllowed() {
        if (mode.get() != ToolMode.ENABLED) {
            // Do not include internal details or secrets in the error message.
            throw new IllegalStateException("SHIPMENT_TOOL_UNAVAILABLE");
        }
    }

    // Only an authenticated/authorized and audited control plane may call this.
    void setModeFromTrustedControlPlane(ToolMode next) {
        mode.set(next);
    }
}

record ShipmentStatus(String trackingId, String state, String updatedAt) {}

// Domain service must verify the user actually owns the tracking ID.
interface ShipmentQueryService {
    ShipmentStatus findVisibleShipment(String userId, String trackingId);
}

@Component
final class ShipmentTools {
    private final ShipmentToolGate gate;
    private final ShipmentQueryService shipments;

    ShipmentTools(ShipmentToolGate gate, ShipmentQueryService shipments) {
        this.gate = gate;
        this.shipments = shipments;
    }

    @Tool(
        name = "getShipmentStatus",
        description = "Look up current shipment status by tracking ID, " +
                      "read-only; does not create or cancel shipments."
    )
    public ShipmentStatus getShipmentStatus(
            @ToolParam(description = "Specific shipment tracking ID") String trackingId,
            ToolContext toolContext) {

        // Block calls chosen by the model BEFORE the switch was lowered.
        gate.requireExecutionAllowed();

        Object actor = toolContext.getContext().get("authenticatedUserId");
        if (!(actor instanceof String userId) || userId.isBlank()) {
            throw new AccessDeniedException("Missing valid identity");
        }

        return shipments.findVisibleShipment(userId, trackingId);
    }
}

@Service
final class ShipmentAssistant {
    private final ChatClient chatClient;
    private final ShipmentToolGate gate;
    private final ShipmentTools tools;

    ShipmentAssistant(
            ChatClient.Builder builder,
            ShipmentToolGate gate,
            ShipmentTools tools) {
        this.gate = gate;
        this.tools = tools;
        // Ensure this builder does not configure defaultTools for managed tools.
        this.chatClient = builder
            .defaultSystem("""
                You assist with looking up shipment statuses.
                Only call getShipmentStatus when current status is needed
                and a specific tracking ID is provided; if missing, ask for it.
                Never guess statuses and never promise edits/cancellations.
                """)
            .build();
    }

    // This endpoint only handles current status lookup requests.
    String answerStatusQuestion(String question, String authenticatedUserId) {
        if (authenticatedUserId == null ||
                authenticatedUserId.isBlank()) {
            throw new AccessDeniedException("Unauthenticated");
        }

        if (!gate.availableForNewRequests()) {
            return "Shipment status lookup is temporarily unavailable. " +
                   "Please try again later or contact support.";
        }

        return chatClient.prompt()
            .user(question)
            .tools(tools)
            .toolContext(Map.of(
                "authenticatedUserId", authenticatedUserId))
            .call()
            .content();
    }
}
```

### Explaining the Limits of This Example

- `AtomicReference` creates an **in-single-JVM** switch so the logic is easy to see; it is not a synchronization solution across multiple pods, containers, or regions. In production, use a reliable control plane/feature flag service, synchronize state across instances, control propagation latency, and default to **fail closed** when state cannot be confirmed.
- The example only allows the tool to be advertised on new requests if state is `ENABLED`. It also blocks a tool call **before entering the handler** after the state changes. If work inside `ShipmentQueryService` has already begun, checking beforehand cannot retract the running call; timeouts, cancellation, downstream rejection, or active task management are required.
- `setModeFromTrustedControlPlane(...)` is an illustrative hook, **not a public admin REST API**. In real use, authenticate operators, authorize state changes, log actor/reason/ticket/timestamp, and restrict restoring from `REVOKED`.
- `ShipmentQueryService` and `ChatClient.Builder` configuration are application dependencies, not standalone runnable code. Enforce tenant/user ownership checks, `trackingId` format validation, and timeouts at the query layer.
- The outage message branch is the policy for **the status lookup endpoint**. Other capabilities like explaining shipping procedures should go through a separate route/assistant that keeps operating. Never let one failing tool halt the entire assistant if the remaining parts do not depend on it.
- Reopening should only happen via an approved operational workflow. Never schedule an automatic flip from `REVOKED` to `ENABLED` upon receiving a single HTTP 200 response.

### Option When Dynamic Tool Decisions Are Needed Across Multiple Rounds

A single request can span multiple model → tool → model turns. If the application needs to change the tool set **between rounds**, Spring AI 2.1.0 provides `ToolCallingAdvisor.doBeforeCall(...)` / `doBeforeStream(...)` hooks in a custom advisor to adjust the request before each turn. This is an advanced option for multi-tool products; the **handler** guard remains necessary for requests already past request construction. When orchestrating via `ChatModel` directly, enforce this policy inside the application-managed loop.

## 5. What to Do When a Tool Fails Yet the Model Keeps Trying to Call It?

Errors mean different things: service overload, insufficient user permissions, bad schema, a paused tool, or a prior write that succeeded with a lost response. Never treat all of them as "retry immediately".

| Scenario | Appropriate Operational Action | Appropriate User Response |
|---|---|---|
| Sustained downstream HTTP 429/503 | Pause, cap concurrency, increase backoff, or trip circuit breaker | Lookup service is temporarily unavailable |
| Tool failing for specific tenants | Disable for affected tenants; keep healthy scope if policy permits | Only explain that the feature is disrupted for that tenant |
| Exposed API key / suspected unauthorized access | Revoke credentials; block at handler, gateway, and advertisement list | Never expose confidential reasons; provide support channel |
| Tool returns conflicting data | Pause until source is verified and data integrity checked | Never infer status from model history |
| Tool called without authorization | Block at domain layer, record appropriate security event | Notify insufficient permissions, without confirming resource ownership |
| Write tool timed out after sending | Check business state/idempotency key before retrying | Acknowledge uncertain outcome, avoid promising success or failure |

### How Does Spring AI Handle Exceptions?

Spring AI 2.1.0 docs describe `ToolExecutionExceptionProcessor` handling exceptions from tools. Under default configuration, `RuntimeException` messages may be sent back to the model for it to respond; other errors are thrown to the application. You can choose to handle errors at the application boundary via configuration:

```properties
# Application-scoped option: evaluate impact before enabling.
spring.ai.tools.throw-exception-on-error=true

# Prevent the resolver from executing tools outside the request list:
spring.ai.tools.resolution.fallback.enabled=false
```

When the application catches errors itself, map `SHIPMENT_TOOL_UNAVAILABLE` to a controlled user response and log an operational event with correlation ID; never pass stack traces, tokens, customer data, or raw downstream exceptions to the model. Never blindly retry every `ToolExecutionException`: first classify whether it is **retryable**, **idempotent**, and whether a prior operation might already have committed.

**Note:** Editing a property in a config file does not automatically guarantee immediate updates in running processes. For an instant kill switch, use a dedicated state-distribution mechanism with bounded propagation delay and verify effectiveness across all instances.

## 6. Incident Runbook: Isolate, Verify, Recover

### Step 1 — Scope the Incident

Gather tool name, application version, provider, tenant, region, error/timeout counts, latency, tool call counts, data type, and impact level. Distinguish model errors (picking the wrong tool) from Java handler, MCP server, or downstream service errors. Assign an incident ID and start timestamp.

**Example:** `getShipmentStatus` timeout rate rises from normal baseline past the ops-defined alert threshold over 5 minutes, while policy Q&A tools remain healthy.

### Step 2 — Reduce Exposure Immediately

In the control plane, switch `getShipmentStatus` from `ENABLED` to `PAUSED`; new requests omit the tool from the model, and the handler rejects calls arriving after the switch. If the risk involves credentials or data-mutating operations, switch to `REVOKED`, revoke credentials/permissions, and close invocation paths from workers/task queues.

In distributed systems, reconcile the state received at each instance and gateway. If control-plane state is out of sync, block at a centralized orchestration point or downstream so older nodes cannot keep executing.

### Step 3 — Verify Enforcement

Run checks on both the **advertisement path** and the **execution path**:

- New requests do not see `getShipmentStatus` in tool definitions when `PAUSED/REVOKED`.
- Tool calls generated before the toggle yet reaching the Java handler afterward are rejected during processing.
- Direct calls into the tool callback/endpoint or via the registry cannot bypass the gate.
- If `resolution.fallback.enabled=true` in a legacy environment, verify and eliminate out-of-allowlist execution paths.
- Zero new requests reach the external service after the confirmed cutoff timestamp; distinguish requests launched beforehand.
- The assistant informs users current data is unavailable, **without fabricating statuses**; other tools keep operating within their scopes.

Do not rely solely on a "feature flag updated" notification. What matters is that **a new tool call cannot trigger a prohibited side effect**.

### Step 4 — Stabilize and Investigate

Inspect logs/traces/metrics for the incident; investigate connection failures, provider limits, incompatible schemas, permissions, recent releases, credential changes, or model changes. If failures stem from missing user input, fix tool descriptions/prompts and validation rather than leaving the entire tool off long-term.

For data-mutating tools, evaluate in-flight/past tasks: transaction states, idempotency keys, automatic retries, audit/outbox records, pending queues, and compensation options. A kill switch only blocks subsequent steps; it does not automatically roll back committed changes.

### Step 5 — Partial Recovery

Consider recovery only when the root cause is resolved, permissions and credentials are valid, health signals are stable, the original failing case is re-verified, and a rollback mechanism is ready. Reopen in staging first, then a single tenant/small cohort, observing before expanding. If `REVOKED`, require explicit approval to reissue new credentials/permissions; never let the switch auto-reenable from error counters.

### Step 6 — Close the Incident and Improve

Record detection time, disable decision, operator, state propagation lag, slipped calls, blast radius, recovery proof, and preventive actions. Update alert thresholds and test scenarios based on the real incident.

## 7. What to Monitor to Prove Blocking Worked?

Spring AI 2.1.0 emits Micrometer observations for tool calls under **`spring.ai.tool`**. Use execution duration, tool name, and tracing context to correlate model requests with Java handlers and downstream services. Tool arguments and results can be sensitive; default documentation omits them from span attributes.

An operational metric set should include:

| Metric / Event | What It Answers |
|---|---|
| `tool_mode{tool,instance,tenant}` | Have all nodes received the right state? |
| `tool_call_attempts_total{tool}` | Is the model still proposing the tool after disabling? |
| `tool_call_blocked_total{tool,reason}` | Is the gate actually blocking calls, and for which reason? |
| `downstream_requests_total{tool,result}` | Are any new queries escaping downstream after the cutoff? |
| `tool_inflight{tool}` | Were tasks still running at revocation time? |
| `tool_latency` and `tool_errors_total` | Is downstream healthy enough to reopen? |
| `tool_control_audit{actor,action,ticket}` (audit event) | Who changed and approved the state? |

Names starting with `tool_mode`, `tool_call_blocked_total`, etc. are **application-designed metrics/events**, not default Spring AI metric names. Avoid putting tracking IDs, user IDs, tokens, or full tool inputs into metric labels; they carry high sensitivity and high cardinality. Correlate traces via random IDs and redacted logs.

Alerts are meaningful when combining **error rates**, **latency**, **call attempts after blocking**, **state transitions**, and **cross-node state drift**. Never treat "the model stopped calling the tool" as sole proof because in-flight requests can still reach downstream.

## 8. Operational Testing Scenarios

You do not need a real model to test a kill switch: use fake callbacks or a mocked `ShipmentQueryService` to verify the execution boundary; add conversation tests to confirm user messaging and model behavior.

| Case | State and Condition | Expected Result |
|---|---|---|
| K1 | `ENABLED`, valid user and tracking ID provided | Tool is advertised; handler checks permissions and queries |
| K2 | `PAUSED` before request is constructed | Tool omitted from request; outage notice returned |
| K3 | Advertised while `ENABLED`, switched to `PAUSED` before handler runs | Handler rejects; downstream not called |
| K4 | `REVOKED`, legacy model/system still proposes tool name | Rejected at handler or resolver; credentials already revoked |
| K5 | Multi-instance: one node receives flag late | Gateway/downstream protection still blocks; state-skew alert fires |
| K6 | HTTP 503 error, repeated retries | Bounded backoff/limits; no infinite loop, no fabricated status |
| K7 | Unauthorized tenant request | Even with tool `ENABLED`, resource authorization rejects |
| K8 | Write tool times out after sending command | Check idempotency and state before retry; no duplicate execution |
| K9 | Restored for small cohort, then errors return | Quickly flip back to `PAUSED`; never auto-open globally |
| K10 | While tool is off, assistant policy Q&A works | Independent features continue operating normally |

If the application uses feature flags, also test unreadable flags, lost control-plane connectivity, pod restarts, cache TTL expiry, and state changes between two tool-calling turns. Define explicitly which cases **fail closed** vs. reject with a notice, avoiding accidental `ENABLED` defaults.

## 9. Common Mistakes

**Only editing the system prompt: "Do not call tool X anymore."** The model may ignore it or still emit calls from existing context; that is an instruction, not capability revocation. Update the allowlist and enforce checks inside the handler.

**Only dropping `.tools(failingTool)` on new requests.** If the tool remains in `defaultTools` or a fallback resolver can resolve it, the application still has an execution path. Audit both base configuration and registries.

**Disabling `ToolCallingAdvisor` and assuming permissions are revoked.** That alters how tool calls are processed without eliminating the application's ability to execute callbacks itself; it can also make the model return unprocessed tool calls. To block a tool, put the rule at that tool's execution gate.

**Only placing an `AtomicBoolean` inside a single pod.** Other pods may keep running it, and state is lost on restart. Production requires a distributed control plane, config versioning, rollout confirmation, and downstream blocking for severe incidents.

**Immediately retrying every failed tool call.** Read tools may use bounded retries; for write tools, a timeout does not reveal whether the command committed. Idempotency keys and state verification are required.

**Re-enabling as soon as error rate dips.** After `REVOKED`, service health does not equal security. Credentials/permissions must be resolved and reopening approved; monitor after canary rollout.

## 10. Implementation Checklist

1. **Identify the tool accurately:** name, read/write impact, users/tenants, callback, resolver/MCP, credentials, and external services.
2. **Choose action level:** `PAUSED` to contain errors, `REVOKED` when permissions must be revoked; record reason and timestamp.
3. **Block at two points:** before sending tool definitions to the model and before handler execution; add downstream blocking when needed.
4. **Audit other paths:** `defaultTools`, resolver fallback, tool search, cached callbacks, in-flight requests, worker queues, and slow-updating nodes.
5. **Maintain degraded behavior:** state clearly that the tool is temporarily unavailable, never guess current data, keep independent features working.
6. **Limit blast radius:** timeouts, circuit breakers, concurrency caps, call limits, conditional retries, idempotency, and authorization checks.
7. **Observe and verify:** traces, blocked call counts, downstream traffic, multi-node state, in-flight tasks, and state-change audits.
8. **Reopen with evidence:** root cause fixed, regression case tested, canary run, post-recovery monitoring, and rollback ready.

## Self-Check Questions

1. Why is removing `getShipmentStatus` from `.tools(...)` **not enough** to guarantee the tool cannot execute?
2. If a request already sent tool definitions before the switch flipped to `PAUSED`, where do you check to stop the upcoming Java call?
3. What is the operational difference between `PAUSED` and `REVOKED` when external credentials have been compromised?
4. Why should `spring.ai.chat.client.tool-calling.enabled=false` not be used as a kill switch for an individual tool?
5. When a data-mutating tool times out, why can enabling automatic retries cause duplicate side effects?
6. What evidence must be collected to confirm all nodes and all execution paths have blocked a tool?

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): defining `@Tool`, passing tools to `ChatClient`, `ToolContext`, callback resolution, error handling, and call loop limits.
- [Spring AI 2.1.0 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): auto-registered `ToolCallingAdvisor` and options for toggling orchestration.
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): before/after hooks per turn, loop orchestration, stop conditions.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): using the low-level model and manual orchestration responsibilities.
- [Spring AI 2.1.0 — Tool Call Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observation integration and monitoring/sensitive-data masking principles.

*Note:* this is an operational design guide based on Spring AI 2.1.0; `ShipmentToolGate`, authorization rules, distributed feature flags, metrics, and runbooks are **application-implemented components**, not a built-in kill switch service from Spring AI. This lesson does not replace implementing a real control plane, load testing, or real incident response procedures.
