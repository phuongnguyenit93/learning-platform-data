# Limiting Executions with `max-executions`

## 1. Why Limit the Number of Flow Executions?

In Spring Web Flow (SWF), a flow execution holds the runtime state of a multi-step web journey. A user might open a checkout page, navigate back in a form, open a registration flow, or start another workflow within the same session. Executions waiting for the next request must remain stored so the engine can resume them when the user fires an event.

If a user session spawns many executions and abandons old tabs, the repository may have to keep numerous unused conversations and snapshots. This increases the amount of state retained in the session, heap memory, or configured store.

The **`max-executions`** attribute sets a cap on how many flow executions a single user session can retain. When the execution count exceeds the limit, Spring Web Flow evicts the oldest execution. This puts a clear upper bound on managed journeys per session.

For example, set the limit to 3. A user currently has three executions: `checkout`, `registration`, and `search`. When the user opens a fourth execution, the oldest execution is evicted from the repository to make room for the new one.

## 2. What Does `max-executions` Limit?

According to the Spring Web Flow 2.5.1 documentation, `max-executions` limits the number of flow executions created **per user session**. This quota is shared across instances of all flow definitions.

This means:

- The limit applies to executions launched within the same session.
- Different flow definitions share that session's quota.
- A user can open multiple tabs, each launching its own execution; all of them consume the same quota.
- Two independent HTTP sessions have separate quotas.
- When the threshold is exceeded, the oldest execution is evicted.

In standard Servlet applications, "user session" corresponds to the HTTP session. `SessionBindingConversationManager` stores conversations inside the session's attribute map. Thus, the limit is not per user account across all devices or browsers; it is tied to the session holding the conversations.

## 3. Distinguishing `FlowExecution`, `FlowSession`, and HTTP Session

To count accurately, distinguish these three concepts:

| Concept | Meaning | Role Regarding `max-executions` |
|---|---|---|
| `FlowExecution` | One complete runtime execution of a root flow | The unit being capped |
| `FlowSession` | One entry into a flow definition inside an execution; may be root or subflow | Not a separate execution when it is only a child session |
| HTTP session | Web session managed by the application | Scope of the quota in the default configuration |

One execution can contain multiple flow sessions. For instance, the `checkout` flow calls a `payment` subflow; the subflow creates an additional `FlowSession` inside the running execution. This is still a single root flow execution, not two independent executions counted separately toward `max-executions`.

```mermaid
flowchart TD
    H["User's HTTP session"] --> E1["FlowExecution A"]
    H --> E2["FlowExecution B"]
    H --> E3["FlowExecution C"]
    E1 --> R1["Root FlowSession: checkout"]
    R1 --> S1["Subflow FlowSession: payment"]
    E2 --> R2["Root FlowSession: registration"]
    E3 --> R3["Root FlowSession: search"]
    N["max-executions = 3"] -.-> E1
    N -.-> E2
    N -.-> E3
```

When `checkout` calls `payment`, the child session is managed inside the same execution. When the user opens a new checkout in another tab and launches the flow again, the engine creates a new execution; that new execution consumes another slot in the quota.

## 4. What Happens When the Limit Is Exceeded?

Suppose `max-executions = 3` and the same HTTP session has created three executions:

| Creation Order | Flow Definition | Execution Key | Status |
|---:|---|---|---|
| 1 | `checkout` | `K-A` | Waiting at review |
| 2 | `registration` | `K-B` | Waiting for email confirmation |
| 3 | `search` | `K-C` | Waiting for results |
| 4 | `checkout` | `K-D` | Just created |

When the fourth execution is created, the oldest execution `K-A` is evicted. The three remaining executions are `K-B`, `K-C`, and `K-D`.

```mermaid
flowchart TD
    A["Before launching execution D"] --> B["K-A checkout"]
    A --> C["K-B registration"]
    A --> D["K-C search"]
    E["Launch execution D"] --> F["Exceeds limit 3"]
    F --> G["Evict oldest execution K-A"]
    G --> H["K-B registration"]
    G --> I["K-C search"]
    G --> J["K-D new checkout"]
```

Eviction happens at the repository-managed execution/conversation level. It does not mean the flow transitions to a business `end-state` like `cancelled` or `completed`. The old execution is simply no longer retained by the repository to resume with the old key.

## 5. Impact on Multiple Tabs and Old Execution Keys

A browser tab can still display HTML from a previously rendered view even after its corresponding execution has been evicted from the repository. When the user submits the form from that tab, the request carries the old execution key. The repository can no longer find the execution, so the request cannot resume the flow normally.

Common scenario:

1. The user opens tab A and starts checkout.
2. The user opens tab B and starts registration.
3. The user continues opening other flows until the quota is exceeded.
4. The oldest checkout execution is evicted.
5. The user returns to tab A and clicks Continue.
6. The request carrying the old key cannot resume the evicted execution.

The application should handle missing executions with a clear message, such as: "This journey is no longer valid. Please start again." You can offer a link to launch a fresh flow. Never tell the user they cancelled the order if they simply lost an execution due to the quota.

**An execution key is not a backup.** Saving a URL or continuation key in bookmarks, emails, or open browser tabs does not guarantee the execution still exists in the repository.

## 6. Configuring `max-executions` in XML

The limit is configured inside `flow-execution-repository` within `flow-executor`:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
            max-executions="5" />
</webflow:flow-executor>
```

This example allows up to five flow executions per user session. When a sixth execution is created in the same session, the oldest one is evicted.

If you also need to configure snapshot history limits, declare that separately:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
            max-executions="5"
            max-execution-snapshots="30" />
</webflow:flow-executor>
```

The two attributes control two different dimensions:

- `max-executions`: number of executions retained per user session.
- `max-execution-snapshots`: number of historical snapshots per execution.

Do not set `max-execution-snapshots` as a substitute for limiting execution count. One session can hold multiple executions, and each execution has its own snapshot history.

## 7. Configuring in Java

When using Java configuration, `FlowExecutorBuilder` provides `setMaxFlowExecutions(int)`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry())
                .setMaxFlowExecutions(5)
                .build();
    }

    // flowRegistry() is declared in the same configuration
    // or provided from another Spring configuration.
}
```

`setMaxFlowExecutions(5)` serves the same purpose as `max-executions="5"` in XML. Apply this configuration to the builder creating the `FlowExecutor` actually wired into Spring MVC or your web integration.

A common configuration mistake is declaring a second `FlowExecutor` bean with the new limit while `FlowController` still injects the old executor. In that case, the change has no effect on live requests.

## 8. Default Values and `SessionBindingConversationManager`

In the default Web Flow 2.5.1 configuration, `SessionBindingConversationManager` stores conversations in the session attribute map and caps active conversations via the `maxConversations` property. The implementation's API documents a default of 5; a value of `-1` means unlimited when configuring the manager directly.

Thus, in typical setups, applications start with a default limit of five conversations/executions per session. If you plug in a custom `ConversationManager`, check the limit policy enforced by that manager; never assume it shares the same default or eviction behavior as the standard manager.

Example configuring the manager directly in Java:

```java
import org.springframework.webflow.conversation.impl.SessionBindingConversationManager;

@Bean
public SessionBindingConversationManager conversationManager() {
    SessionBindingConversationManager manager =
            new SessionBindingConversationManager();

    manager.setMaxConversations(5);
    return manager;
}
```

You can pass the custom manager into the builder:

```java
@Bean
public FlowExecutor flowExecutor() {
    return getFlowExecutorBuilder(flowRegistry())
            .setConversationManager(conversationManager())
            .build();
}
```

When using a custom manager, the manager itself dictates how conversations are stored and governed. Read the implementation's contract, configure its corresponding limits, and test behavior when limits are exceeded. Never configure both mechanisms expecting them to stack or synchronize automatically.

## 9. Choosing a Limit Matched to User Behavior

A low limit keeps leftover state down, yet can cause users to lose an active journey open in an older tab. A higher limit preserves more parallel journeys, in exchange for the repository managing more conversations.

Choose the number based on real usage patterns:

| Application Type | Typical Behavior | How to Weigh It |
|---|---|---|
| Simple registration form | Usually one primary journey | Can use a low limit |
| Admin portal | Users open many screens and tabs | Needs enough headroom for parallel tasks |
| Ticket/room booking | Users may compare options and open multiple bookings | Measure concurrent journeys before lowering the limit |
| E-commerce | Checkout, login, search, and promotions across tabs | Test multiple flow definitions sharing one quota |
| Multi-step internal workflows | Staff may open several case files simultaneously | Measure actual executions per session |

For example, if support agents routinely open four case files plus a search flow in one session, setting a limit of 3 will evict an active case they are still editing. Observe real concurrent execution counts before choosing a limit.

Do not set an unlimited cap just to avoid every stale-tab case. Balance memory resources against user experience.

## 10. `max-executions` Is Not the Same as Other Limits

The following limits are frequently confused:

| Mechanism | Scope | What It Controls |
|---|---|---|
| `max-executions` | Per user session | Number of retained flow executions |
| `max-execution-snapshots` | Per flow execution | Number of history snapshots to restore earlier steps |
| `maxConversations` | Per session in `SessionBindingConversationManager` | Number of concurrent conversations managed by the manager |
| HTTP session timeout | HTTP session | How long the web session stays valid |
| Conversation lock timeout | Single conversation lock acquisition | How long to wait for an execution/conversation lock |

`max-execution-snapshots` uses `0` to disable snapshot history and `-1` for unlimited snapshots. Those are not the value rules for `max-executions`. With `SessionBindingConversationManager`, `maxConversations=-1` is documented by the API as unlimited; when using standard executor configuration, prefer `max-executions` and do not guess undocumented magic values across different settings.

HTTP session timeout is also distinct: when a session expires, the conversation container attached to that session expires with it. This makes all executions in that session unrecoverable regardless of `max-executions`.

## 11. Evicting an Execution Does Not Clean Up Business Data

`max-executions` manages flow state in the repository. It does **not** automatically:

- Cancel a reservation or release held tickets in business systems.
- Delete an order already written to the database.
- Refund payments or roll back committed transactions.
- Delete uploaded files or resources outside the session.
- Send cancellation notifications to the customer.
- Trigger a transition to a `cancelled` end-state in the flow definition.

For example, a booking flow creates a temporary reservation, and then the user opens enough other flows to evict that oldest booking execution. The reservation may still remain in the database. The application must implement its own business expiration mechanism, such as reservation TTLs, scheduled cleanup jobs, or services auditing unconfirmed reservations.

If resources must be released immediately when the user explicitly cancels, call the business service in the flow's cancel branch. Never rely on `max-executions` for cleanup because quota eviction is not a controlled business transition.

## 12. Monitoring and Handling Expired Executions

To evaluate whether your limit fits real traffic, monitor:

- How often users launch flow executions per session.
- How often users return to a tab with an invalidated execution key.
- Rate of failed resume requests due to missing executions/conversations.
- Which flow definitions are commonly opened in parallel.
- How often users have to restart journeys.
- State size in the session or conversation store, if infrastructure exposes metrics.

You can use `FlowExecutionListener` to observe lifecycle events such as session start, session end, and execution end. Combine this with application logging at launch/resume points to tell normal execution completion apart from requests carrying stale keys. Lifecycle listeners do not automatically reveal whether an execution was evicted due to quota; for exact attribution, add telemetry in the conversation manager or repository layer.

In the UI, when resumption fails because the execution no longer exists:

1. Explain clearly that the journey has expired.
2. Preserve any user data already saved durably in business systems, if applicable.
3. Provide an action to restart or reopen the existing business record.
4. Never automatically re-submit payment, order creation, or confirmation simply because the user reopened an old page.

## 13. Testing Execution Limits

Test per-session scope, sharing across multiple flow definitions, and stale-key behavior.

| Test Case | How to Execute | Expected Result |
|---|---|---|
| At the limit | Launch exactly N executions in one session | All N executions can still resume |
| Over the limit | Launch the (N+1)th execution | Oldest execution is evicted |
| Multiple flow definitions | Launch `checkout`, `registration`, `search` in one session | All consume the same shared quota |
| Multiple tabs | Each tab launches an execution in one session | Executions share the quota |
| Independent sessions | Launch flows in two separate HTTP sessions | Each session has its own quota |
| Subflow | Root flow calls one or more subflows | Subflows create `FlowSession`s inside the current execution, not extra root executions |
| Old key | Resume with the key of an evicted execution | Repository cannot restore that execution |
| Normal execution end | Reach the root flow's end-state | Execution finishes and conversation is removed |
| Session expiration | Expire HTTP session then resume key | Conversation container no longer exists |
| Custom manager | Swap `SessionBindingConversationManager` for a custom manager | Quota and eviction follow the new manager |

### 13.1. Integration Test Scenario

You can test using a single `FlowExecutor` and shared session context:

1. Configure `max-executions=2`.
2. Launch `checkout` and keep execution key A.
3. Launch `registration` in the same session and keep key B.
4. Launch `search` and keep key C.
5. Attempt to resume key A; verify the oldest execution is no longer in the repository.
6. Resume keys B and C; verify they are still managed as long as no newer execution evicted them.
7. Repeat in a second HTTP session to verify quotas are independent.

When writing tests, do not create a brand-new `MockExternalContext` per launch if your goal is simulating the same session. Share the same session map or use test context helpers that preserve session attributes. Conversely, to test two independent sessions, create two separate session maps.

Do not assert only on `launchExecution` call counts. Verify resumption using execution keys and confirm the old key is invalidated.

## 14. Common Configuration Mistakes

**Mistake 1 — Assuming the quota applies separately per flow definition.** The documentation confirms the quota is per user session and shared across all flow definitions. Test launching different flows in the same session.

**Mistake 2 — Assuming every subflow consumes another execution slot.** Subflows create a `FlowSession` inside the current `FlowExecution`. Distinguish child sessions from launching a new root execution.

**Mistake 3 — Setting the snapshot limit instead of the execution limit.** `max-execution-snapshots` controls history depth per execution, not concurrent execution count.

**Mistake 4 — Configuring the wrong `FlowExecutor`.** Verify that the executor used by your controller/adapter is actually the bean you configured.

**Mistake 5 — Lowering the limit without testing multi-tab UX.** Users may be entering data in an older tab whose execution key gets invalidated when another tab launches new flows.

**Mistake 6 — Assuming eviction triggers a `cancel` end-state.** The repository simply drops the execution; there is no guarantee any business transition or cleanup runs. Manage reservations/external resources separately.

**Mistake 7 — Using a custom `ConversationManager` without setting its limit.** A new manager may have different semantics. Read its API and test conversation storage/eviction policies.

**Mistake 8 — Confusing HTTP session timeout with `max-executions`.** One caps execution count; the other expires the entire web session.

## 15. Hands-On Exercise

Build an application with three flow definitions:

- `checkout`: enters order info and waits for confirmation.
- `registration`: enters account details.
- `search`: enters search criteria and waits for results.

Configure `max-executions="2"`. Use the same HTTP session to launch `checkout`, `registration`, and `search` sequentially.

Requirements:

1. Save the execution key from each launch.
2. After launching `search`, attempt to resume the `checkout` key.
3. Verify the `checkout` key can no longer be restored.
4. Verify `registration` and `search` can still resume.
5. Create a second HTTP session and launch two flows; verify quotas are not shared between sessions.
6. Replace `checkout` with a flow that calls a `payment` subflow and verify the subflow does not increment root execution count.
7. Try configuring a custom manager and verify that manager's conversation policy.

Self-check questions:

- Is `max-executions` counted per flow definition or per user session?
- When the quota is exceeded, which execution is evicted?
- Is a subflow an independent `FlowExecution`?
- What happens when a user returns to a tab whose execution key was evicted?
- Does eviction automatically cancel reservations in the database?
- Can `max-execution-snapshots` replace `max-executions`?

**Hints:** the quota is shared per session; the oldest execution is evicted; a subflow is a child session within the current execution; old keys cannot resume; business cleanup requires dedicated services; the snapshot cap controls history per execution.

## 16. Key Takeaways

`max-executions` limits how many flow executions are kept in a user session. The quota is shared across flow definitions; when exceeded, the oldest execution is evicted. In the default setup using `SessionBindingConversationManager`, conversations are stored in the HTTP session and the manager defaults to allowing five concurrent conversations.

Distinguish root executions from subflow `FlowSession`s, and distinguish the execution cap from the snapshot history cap. Pick a limit based on how many tabs and journeys users genuinely keep open concurrently. When an old execution key expires, the UI should guide the user to restart cleanly; business data such as reservations or orders must have its own lifecycle management.

### References

- [Spring Web Flow 2.5.1 — System Setup: Tuning FlowExecution persistence](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html) — meaning and scope of `max-executions`, oldest-execution eviction, and XML/Java configuration.
- [Spring Web Flow 2.5.1 — FlowExecutorBuilder API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/config/FlowExecutorBuilder.html) — `setMaxFlowExecutions(int)` and `setConversationManager(...)`.
- [Spring Web Flow 2.5.1 — SessionBindingConversationManager API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html) — session-backed conversations, `maxConversations`, default 5, and `-1` for unlimited.
- [Spring Web Flow 2.5.1 — ConversationContainer API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/conversation/impl/ConversationContainer.html) — session-stored conversation container expiring with the session.
- [Spring Web Flow 2.5.1 — FlowSession API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/execution/FlowSession.html) — single instantiation of a flow definition inside a flow execution.
- [Spring Web Flow 2.5.1 — RequestControlContext API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/RequestControlContext.html) — how subflows start a new session inside the current execution.
