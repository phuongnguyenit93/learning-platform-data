# Ordering Security, Persistence, and Custom Listeners

## 1. Why Does Listener Order Matter?

In **Spring Web Flow**, a flow execution goes through many stages: creating a flow session, checking authorization, handling events and transitions, opening or reattaching a persistence context, rendering a view, and pausing or ending. Cross-cutting concerns such as security, persistence management, and auditing can be hooked into that lifecycle via **`FlowExecutionListener`**.

An application commonly has three groups of listeners:

- **Security listener:** checks whether the user is authorized to launch a flow, enter a state, or execute a transition.
- **Persistence/data listener:** opens, binds, unbinds, and closes the JPA `EntityManager` or Hibernate `Session` along the flow lifecycle.
- **Custom listeners:** record audits, emit metrics, track navigation history, attach correlation IDs, or observe outcomes.

Listeners can receive the same callback. Therefore, registration order determines which listener runs before another changes state, commits data, or throws an exception. For example:

- An audit listener running before authorization checks might record a transition the user is not allowed to perform.
- A custom listener reading the persistence context after the JPA listener has closed the `EntityManager` can fail.
- A listener sending a success notification before commit completes might announce a result that was never saved.

This lesson focuses on **registration order and coordination** among `SecurityFlowExecutionListener`, `JpaFlowExecutionListener`/`HibernateFlowExecutionListener`, and application-written custom listeners.

## 2. Where Are Listeners Called in the Flow Lifecycle?

`FlowExecutionListener` is an extension point observing a flow execution's lifecycle. Listeners are attached to an execution when it is created or restored from the repository. Listeners registered on the executor are applied to flow definitions matching their criteria.

Commonly needed callbacks:

| Callback | Timing | Suitable Work |
| --- | --- | --- |
| `requestSubmitted` | Request starts interacting with the execution | Create observation context for the request |
| `sessionCreating` | Before creating a flow session | Check permission to launch the flow |
| `sessionStarting` | Session created, before the flow runs | Initialize session-bound data |
| `resuming` | Execution restored, before processing events | Rebind resources needed for the request |
| `eventSignaled` | Event signaled before transition runs | Record received event |
| `transitionExecuting` | Transition matched, before execution | Check permission on transition, audit intent |
| `stateEntering` | Before entering the target state | Check permission to enter the state |
| `stateEntered` | After entering the state | Record entered state |
| `viewRendering` / `viewRendered` | Before/after Web Flow renders a view | Measure render duration |
| `paused` | Execution pauses to wait for next interaction | Unbind thread-bound resources |
| `sessionEnding` | Session about to end, before termination | Process data prior to commit/resource close |
| `sessionEnded` | After session has ended | Record final outcome |
| `exceptionThrown` | When an exception occurs, before flow exception handlers | Record failure, unbind resources appropriately |
| `requestProcessed` | Request processing completed | Finish request-level measurement |

Not every listener implements every callback. For example, `SecurityFlowExecutionListener` focuses on `sessionCreating`, `transitionExecuting`, and `stateEntering`; the JPA listener focuses on `sessionStarting`, `resuming`, `paused`, `sessionEnding`, `sessionEnded`, and `exceptionThrown`.

```mermaid
sequenceDiagram
    participant MVC as Spring MVC
    participant WF as FlowExecutor
    participant SEC as Security listener
    participant DATA as Persistence listener
    participant CUSTOM as Custom listener
    MVC->>WF: Launch or resume execution
    WF->>SEC: sessionCreating / transitionExecuting / stateEntering
    WF->>DATA: sessionStarting or resuming
    WF->>CUSTOM: Observation callbacks
    WF->>WF: Execute actions, states, and transitions
    WF->>DATA: paused or sessionEnding
    WF->>CUSTOM: sessionEnded / requestProcessed
    WF-->>MVC: Flow execution result
```

This diagram summarizes the responsibility groups; actual callbacks fire stage by stage and only invoke listeners that implement the corresponding callback. For example, the security listener does not necessarily handle `sessionEnding`, and the JPA listener does not perform state authorization checks.

## 3. Registration Ordering Rules

### 3.1. Configuration Order Becomes Dispatch Order

When configuring with Java, `addFlowExecutionListener(...)` calls append listeners to the executor's list. When a callback fires, Web Flow iterates through the listener list in **registration order**. In the XML namespace, the order of `<webflow:listener>` elements inside `<webflow:flow-execution-listeners>` defines the corresponding list order.

Example:

```java
return getFlowExecutorBuilder(flowRegistry)
        .addFlowExecutionListener(securityListener)
        .addFlowExecutionListener(persistenceListener)
        .addFlowExecutionListener(auditListener)
        .build();
```

With this configuration, a shared callback is dispatched to `securityListener`, then `persistenceListener`, then `auditListener`. If a callback throws an exception that escapes the listener dispatcher, subsequent listeners may not receive that callback.

**Do not confuse this with Spring's `@Order`.** When you invoke the builder explicitly in order as shown above, treat the builder call order itself as the source of truth. Putting `@Order` on a listener class will not automatically reorder explicit `addFlowExecutionListener` calls. Likewise, do not assume teardown callbacks automatically run in reverse order.

### 3.2. Ordering Applies Per Callback

Registration order does not mean the first listener always runs before all work of other listeners across the entire flow. Each callback is dispatched separately:

- `sessionCreating` fires when a new flow session is about to be created.
- `sessionStarting` fires afterward, when the session exists but has not yet started.
- `sessionEnding` fires before the session ends.
- `sessionEnded` fires after the session has ended.

A listener may implement only one of these callbacks. Always check **which specific callbacks** each listener uses before deciding on ordering.

### 3.3. Criteria Scope Listeners by Flow

Not every listener needs to run for every flow. `FlowExecutorBuilder` supports registering a listener with criteria as a comma-separated list of flow IDs; the XML namespace provides the `criteria` attribute.

```java
return getFlowExecutorBuilder(flowRegistry)
        .addFlowExecutionListener(securityListener)
        .addFlowExecutionListener(
                auditListener, "checkout,applicationReview")
        .addFlowExecutionListener(
                jpaListener, "checkout")
        .build();
```

In this example:

- The security listener is attached to every flow in the executor.
- The audit listener observes only `checkout` and `applicationReview`.
- The JPA listener is attached only to `checkout`, which is configured to use a flow-managed persistence context.

Criteria match **flow definition IDs**, not state IDs, event IDs, or browser URLs. The value `*` can be used to match all flows per the corresponding version's criteria API.

## 4. Security Listener: Checking Before Letting the Flow Proceed

### 4.1. What Does `SecurityFlowExecutionListener` Do?

`SecurityFlowExecutionListener` integrates security rules declared in flows with Spring Security. The listener can check:

- **Flow:** whether the user is permitted to launch the flow (`sessionCreating`).
- **Transition:** whether the user is permitted to execute the chosen transition (`transitionExecuting`).
- **State:** whether the user is permitted to enter the target state (`stateEntering`).

Example rule declarations:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <secured attributes="ROLE_USER"/>

    <view-state id="review" view="application/review">
        <transition on="approve" to="approved">
            <secured attributes="ROLE_REVIEWER"/>
        </transition>
    </view-state>

    <end-state id="approved">
        <secured attributes="ROLE_REVIEWER"/>
    </end-state>
</flow>
```

`<secured>` in a flow definition only declares the rule. **You must register `SecurityFlowExecutionListener` on `FlowExecutor` for those rules to be enforced.** Writing `<secured>` in XML without registering the listener provides no runtime protection.

### 4.2. Registering the Security Listener

```java
@Bean
public SecurityFlowExecutionListener securityFlowExecutionListener() {
    return new SecurityFlowExecutionListener();
}

@Bean
public FlowExecutor flowExecutor(
        FlowDefinitionRegistry flowRegistry,
        SecurityFlowExecutionListener securityFlowExecutionListener,
        JpaFlowExecutionListener jpaFlowExecutionListener,
        AuditFlowExecutionListener auditFlowExecutionListener) {

    return getFlowExecutorBuilder(flowRegistry)
            .addFlowExecutionListener(securityFlowExecutionListener)
            .addFlowExecutionListener(jpaFlowExecutionListener)
            .addFlowExecutionListener(auditFlowExecutionListener)
            .build();
}
```

Placing the security listener first in the list is sensible when custom listeners sharing the same callback might log audit records or trigger side effects. Authorization checks should run before custom observers process a rejected transition or state.

In Spring Web Flow 3.0.1, `SecurityFlowExecutionListener` can use `AuthorizationManager` via `setAuthorizationManagerInitializer(...)`. Older `AccessDecisionManager` APIs are deprecated in this line; when upgrading, use the authorization mechanism matching your running Spring Security and Web Flow versions.

### 4.3. Do Not Swallow `AccessDeniedException`

When access is denied, the security listener can throw `AccessDeniedException` or a related exception. That exception must propagate up to Spring Security so the application handles authentication/authorization as configured.

Custom audit listeners or exception listeners must never catch all exceptions and convert them into success outcomes, ordinary redirects, or cancellation end-states. Doing so can bypass security decisions. If you need to log denied access, log it and **let the exception continue propagating**.

Web Flow's security listener also does not replace the Spring Security filter chain, method security, or service-layer authorization checks. Endpoints and business data still need protection at their respective layers.

## 5. Persistence Listeners: JPA and Hibernate

### 5.1. Role of `JpaFlowExecutionListener`

`JpaFlowExecutionListener` implements the **Flow Managed Persistence Context (FMPC)** model. For flows configured to use a persistence context, the listener manages the `EntityManager` lifecycle along the flow:

1. When the flow session starts, create a persistence context and bind it to flow scope.
2. Before processing a resumed request, bind the flow's context to the current thread.
3. When the execution pauses, unbind the context from the thread.
4. When the flow ends, if the end-state is a commit state (`commit="true"`), commit changes in a transaction; then unbind and close the context.
5. When an exception occurs, unbind the context from the thread during appropriate error handling.

Example flow using a persistence context:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context/>

    <view-state id="review" view="checkout/review">
        <transition on="confirm" to="completed"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" commit="true"/>
    <end-state id="cancelled" commit="false"/>
</flow>
```

This is an illustrative excerpt: the `completed` end-state requests a commit; `cancelled` terminates without committing the persistence context under flow-managed persistence. Separate service transactions must still obey their own transaction boundaries.

### 5.2. The JPA Listener Is Not an Audit Listener

`JpaFlowExecutionListener` manages resources and transactions. It is not responsible for:

- Authenticating or authorizing users.
- Recording business audit history per product requirements.
- Sending emails, publishing messages, or calling external services.
- Choosing the next state or deciding business outcomes.

Do not modify or subclass the JPA listener just to add business logging. Use a separate custom listener to observe the lifecycle, and keep data mutations inside services/actions with explicit transactions.

If the project uses Hibernate directly, there is a corresponding `HibernateFlowExecutionListener`. **Pick the listener matching how the application accesses persistence**; never register both Hibernate and JPA listeners for the same persistence context "just to be safe," as that can create two overlapping session/context managers.

### 5.3. Why Does the JPA Listener's Position Matter?

In the `sessionEnding` callback, the JPA listener can:

- Check whether the `end-state` has `commit="true"`.
- Perform the final commit in the transaction.
- Unbind and close the `EntityManager`.

Listeners are invoked in registration order. Therefore, a custom listener running in **the same `sessionEnding` callback** after the JPA listener may find the persistence context already closed. If a custom listener needs to inspect managed data right before commit, it must run before the JPA listener and must not mutate transactions arbitrarily.

Conversely, if the custom listener only needs to know the session has ended and what the final outcome was, use `sessionEnded`. This callback runs after `sessionEnding`; the JPA listener has already performed commit/close work beforehand. Never access a closed `EntityManager` from `sessionEnded`.

## 6. Choosing the Order Among Security, Persistence, and Custom Listeners

There is no single order that fits every custom listener. Decide based on which callbacks your custom listener participates in.

### 6.1. Default Setup for Auditing After the Session Ends

If the custom listener only records states/outcomes and does not need to access the persistence context, you can register:

```text
1. SecurityFlowExecutionListener
2. JpaFlowExecutionListener or HibernateFlowExecutionListener
3. Custom audit/metrics listener
```

Rationale:

- Security checks run before custom listeners that might produce side effects in the same callback.
- The persistence listener manages context binding and handles commit/close.
- The custom listener records the outcome in `sessionEnded`, or metrics in other observation callbacks.

XML example:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityListener"/>
        <webflow:listener ref="jpaListener" criteria="checkout"/>
        <webflow:listener ref="auditListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

Java example:

```java
@Bean
public FlowExecutor flowExecutor(
        FlowDefinitionRegistry flowRegistry,
        SecurityFlowExecutionListener securityListener,
        JpaFlowExecutionListener jpaListener,
        AuditFlowExecutionListener auditListener) {

    return getFlowExecutorBuilder(flowRegistry)
            .addFlowExecutionListener(securityListener)
            .addFlowExecutionListener(jpaListener, "checkout")
            .addFlowExecutionListener(auditListener)
            .build();
}
```

### 6.2. When a Custom Listener Needs to Observe Before Commit

If a custom listener implements `sessionEnding` and needs to read persistence context state before JPA commits/closes, place it **before** the JPA listener:

```java
return getFlowExecutorBuilder(flowRegistry)
        .addFlowExecutionListener(securityListener)
        .addFlowExecutionListener(preCommitAuditListener, "checkout")
        .addFlowExecutionListener(jpaListener, "checkout")
        .build();
```

In the `sessionEnding` callback, `preCommitAuditListener` runs before `jpaListener`. It can gather needed details while the context is still active, but should avoid:

- Calling `commit()` or `flush()` manually outside the flow policy.
- Writing uncontrolled business mutations to managed entities.
- Sending emails/messages as though the commit were already guaranteed to succeed.
- Retaining the `EntityManager` or entity proxies after the callback returns.

If you need to persist durable audits in the same business transaction, prefer writing the audit/outbox record inside the service transaction. Listeners should only coordinate or observe; they do not replace business transactions.

### 6.3. When a Custom Listener Needs the Parent Context After a Subflow Ends

Another specific scenario arises when a parent flow uses a persistence context but a subflow does not. The JPA listener unbinds the parent's context when starting a non-persistence-context subflow, then rebinds the parent's context in `sessionEnded` when the subflow finishes.

If a custom listener needs access to the parent context inside `sessionEnded`, register it **after** the JPA listener so the JPA listener has a chance to rebind the context first. Use this approach only when the custom listener genuinely depends on the parent context; otherwise, avoid accessing the persistence context from listeners.

### 6.4. Ordering Selection Table by Need

| Custom Listener Need | Appropriate Callback | Position Relative to JPA Listener |
| --- | --- | --- |
| Record states/transitions permitted by security | `stateEntered` or corresponding observation callback | After security; position relative to JPA usually does not matter |
| Inspect ending intent before commit | `sessionEnding` | Before JPA |
| Read outcome after session ends | `sessionEnded` | After JPA if needing the restored parent context |
| Measure request/view timing | `requestSubmitted`, `requestProcessed`, `viewRendering`, `viewRendered` | Usually independent of JPA order |
| Send notification only when data committed | Prefer outbox/transactional events in service; can observe `sessionEnded` | Do not rely solely on a listener when delivery guarantees matter |

## 7. Writing a Custom `FlowExecutionListener`

### 7.1. Choosing Callbacks Matching Responsibilities

Example audit listener recording only flow and outcome, without touching entities or sensitive data:

```java
package com.example.webflow.audit;

import org.springframework.webflow.execution.AttributeMap;
import org.springframework.webflow.execution.FlowSession;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.execution.StateDefinition;
import org.springframework.webflow.execution.FlowExecutionListener;

public final class AuditFlowExecutionListener
        implements FlowExecutionListener {

    private final AuditService auditService;

    public AuditFlowExecutionListener(AuditService auditService) {
        this.auditService = auditService;
    }

    @Override
    public void stateEntering(
            RequestContext context, StateDefinition state) {
        String flowId = context.getActiveFlow().getId();
        auditService.recordStateAttempt(flowId, state.getId());
    }

    @Override
    public void sessionEnded(
            RequestContext context,
            FlowSession session,
            String outcome,
            AttributeMap<?> output) {

        if (!session.isRoot()) {
            return;
        }

        auditService.recordFlowOutcome(
                session.getDefinition().getId(), outcome);
    }
}
```

`AuditService` is an application-defined service. The example deliberately avoids logging the entire `output`, `flowScope`, request parameters, or execution keys; those values may contain personal data, tokens, or sensitive business details.

In the Spring Web Flow 3.x API, `FlowExecutionListener` has default methods, so you can implement only the callbacks you need directly. Some older examples use `FlowExecutionListenerAdapter`; when working with newer versions, check the deprecation status in your project dependency's Javadoc.

### 7.2. Listeners Are Usually Shared Beans

A listener registered on the executor is typically reused across many concurrent flow executions. Therefore:

- Keep the listener stateless or hold only thread-safe dependencies.
- Never store `RequestContext`, `FlowSession`, mutable entities, or user-specific state in fields.
- Never use a shared `currentFlowId` or `currentEntityManager` field to pass data between callbacks.
- If data must be shared across callbacks, store it in the proper flow/request scope or use a controlled correlation mechanism.
- Never make synchronous network service calls inside callbacks just to emit metrics.

A custom listener can receive multiple concurrent callbacks from different requests. Local transient data belongs in callback local variables; long-lived data belongs in the appropriate service/repository.

## 8. Complete Configuration Example Across All Three Listener Groups

Suppose the application has:

- Flow `checkout` using `<persistence-context/>`.
- Flow `applicationReview` with security rules, without a flow-managed JPA context.
- An audit listener observing both flows.

### 8.1. Bean Declarations

```java
@Configuration
public class WebFlowListenerConfiguration
        extends AbstractFlowConfiguration {

    @Bean
    public SecurityFlowExecutionListener securityListener() {
        return new SecurityFlowExecutionListener();
    }

    @Bean
    public JpaFlowExecutionListener jpaListener(
            EntityManagerFactory entityManagerFactory,
            PlatformTransactionManager transactionManager) {
        return new JpaFlowExecutionListener(
                entityManagerFactory, transactionManager);
    }

    @Bean
    public AuditFlowExecutionListener auditListener(
            AuditService auditService) {
        return new AuditFlowExecutionListener(auditService);
    }

    @Bean
    public FlowExecutor flowExecutor(
            FlowDefinitionRegistry flowRegistry,
            SecurityFlowExecutionListener securityListener,
            JpaFlowExecutionListener jpaListener,
            AuditFlowExecutionListener auditListener) {

        return getFlowExecutorBuilder(flowRegistry)
                .addFlowExecutionListener(securityListener)
                .addFlowExecutionListener(jpaListener, "checkout")
                .addFlowExecutionListener(
                        auditListener, "checkout,applicationReview")
                .build();
    }
}
```

The persistence imports in this example correspond to Spring Web Flow 3.x/Jakarta Persistence. Projects using older Servlet/JPA versions must adjust `javax.*`/`jakarta.*` packages according to actual dependencies. Do not declare a second `FlowExecutor` if the application already has one; add listeners to the existing executor's builder.

### 8.2. Flow Definitions

The `checkout` flow enables a persistence context:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context/>

    <view-state id="review" view="checkout/review">
        <transition on="confirm" to="completed"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" commit="true"/>
    <end-state id="cancelled" commit="false"/>
</flow>
```

The `applicationReview` flow can declare its own security rules:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <secured attributes="ROLE_REVIEWER"/>

    <view-state id="review" view="application/review">
        <transition on="approve" to="approved">
            <secured attributes="ROLE_REVIEWER"/>
        </transition>
    </view-state>

    <end-state id="approved"/>
</flow>
```

Security rules are only enforced when `securityListener` is attached to `FlowExecutor`. `jpaListener` applies only to flow ID `checkout`; the audit listener applies to the two flows listed in its criteria.

## 9. Testing Listener Ordering

Do not merely look at bean order in a configuration file and assume the application behaves properly. Write a listener that records callback order in an integration test.

### 9.1. Simple Recorder

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.binding.collection.AttributeMap;
import org.springframework.binding.collection.MutableAttributeMap;
import org.springframework.webflow.execution.FlowExecutionListener;
import org.springframework.webflow.execution.FlowSession;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.execution.StateDefinition;

public final class RecordingFlowListener
        implements FlowExecutionListener {

    private final String name;
    private final List<String> calls;

    public RecordingFlowListener(String name, List<String> calls) {
        this.name = name;
        this.calls = calls;
    }

    @Override
    public void stateEntering(
            RequestContext context, StateDefinition state) {
        calls.add(name + ".stateEntering");
    }

    @Override
    public void sessionEnding(
            RequestContext context,
            FlowSession session,
            String outcome,
            MutableAttributeMap<?> output) {
        calls.add(name + ".sessionEnding");
    }

    @Override
    public void sessionEnded(
            RequestContext context,
            FlowSession session,
            String outcome,
            AttributeMap<?> output) {
        calls.add(name + ".sessionEnded");
    }
}
```

In the test, create two recorders and register them in order:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.webflow.executor.FlowExecutor;

List<String> calls = new ArrayList<>();

RecordingFlowListener first =
        new RecordingFlowListener("first", calls);
RecordingFlowListener second =
        new RecordingFlowListener("second", calls);

FlowExecutor executor = getFlowExecutorBuilder(flowRegistry)
        .addFlowExecutionListener(first)
        .addFlowExecutionListener(second)
        .build();
```

Launch the test flow, send events to enter the next state, and end the flow. For each shared callback, assert that `first` is recorded before `second`, for example:

```java
import static org.assertj.core.api.Assertions.assertThat;

assertThat(calls).containsSubsequence(
        "first.stateEntering",
        "second.stateEntering");

assertThat(calls).containsSubsequence(
        "first.sessionEnding",
        "second.sessionEnding");
```

This tests dispatcher ordering using observing listeners. For real listeners, add integration tests verifying critical conditions:

- Unauthorized users are blocked before custom listeners cause side effects.
- `JpaFlowExecutionListener` opens the context on flow start and unbinds it on pause.
- A `commit="true"` end-state commits data; a cancellation end-state does not commit flow-managed changes.
- Custom listeners do not access `EntityManager` after the JPA listener closes it.
- A subflow without a persistence context restores access to the parent context at the right time.
- Exceptions in the security listener still propagate to Spring Security; audit listeners never swallow exceptions.

### 9.2. Testing Criteria

If a listener is registered with criteria `checkout,applicationReview`, launch another flow as well, such as `signup`, and verify that the listener receives no callbacks. This prevents accidentally writing audits or opening persistence contexts for unrelated flows.

### 9.3. Testing Listener Errors

A listener can throw an exception in a callback. Test at least:

- Security listener denies access: the execution does not proceed into the protected state/transition.
- Persistence listener fails on commit: a success outcome is not faked if the transaction did not commit.
- Audit/metrics listener hits an auxiliary failure: define a clear policy; normally a metrics recording failure should not break the business flow.

Never wrap an entire listener in `try/catch (Exception)` to swallow all errors. For security and persistence, exceptions can be an essential part of the contract.

## 10. Common Mistakes When Ordering Listeners

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Flow has `<secured>` yet still allows entering state | `SecurityFlowExecutionListener` is not registered | Add the listener to the executor serving the flow |
| Audit records a transition even though user was denied | Custom listener registered before security and writes in the same-phase callback | Put security before side-effecting listeners; audit confirmed outcomes where appropriate |
| `EntityManager` is already closed when custom listener reads data | Custom `sessionEnding` runs after JPA listener | Place pre-commit custom listener before JPA, or move processing to `sessionEnded`/service |
| Subflow ends yet parent lacks persistence context | Custom `sessionEnded` runs before JPA listener rebinds parent context | If parent context is truly needed, place custom callback after JPA and test |
| Listener runs on unrelated flows | Missing criteria or misspelled flow ID | Set criteria by flow ID and test both included and excluded flows |
| Metrics/logging breaks the flow | Listener throws exception when auxiliary backend fails | Prevent telemetry failures from blocking business flows; handle auxiliary errors per policy |
| Audit recorded twice | Same action recorded in transition, `sessionEnded`, and service | Pick one source of truth; use idempotency/correlation |
| Request data from two executions mixes | Singleton listener stores execution state in a mutable field | Keep listeners stateless; store data in proper flow/request scope |
| `AccessDeniedException` turns into generic error page | Custom exception handler catches and swallows security exception | Let the exception propagate to Spring Security |
| Commit happens even when user cancels | Cancellation end-state configured to commit, or a service committed its own transaction | Check commit flags and service transaction boundaries |

## 11. Operational Principles

- **Security before side effects:** register `SecurityFlowExecutionListener` early; protect flows, states, and transitions as needed.
- **One persistence mechanism per persistence context:** choose the appropriate JPA or Hibernate listener and scope it to the flows that need it.
- **Place custom listeners by callback:** pre-commit work must run before the persistence listener; observing outcomes after session termination uses `sessionEnded`.
- **Do not rely on ordering beyond callback semantics:** if work must happen strictly after commit, prefer transactional events/outboxes rather than assuming any callback is post-commit.
- **Do not hold resources across pauses:** let the persistence listener unbind contexts from threads; custom listeners must never store `EntityManager`, connections, or request contexts in fields.
- **Keep listeners lightweight and thread-safe:** never use callbacks for synchronous remote API calls, heavy work, or storing sensitive payloads.
- **Test real configurations:** verify ordering, criteria, exceptions, and subflow lifecycles; re-verify registration order after upgrading Spring Web Flow.

## 12. Practice Exercise

An application has two flows, `checkout` and `loanReview`:

- `checkout` uses a JPA flow-managed persistence context.
- `loanReview` requires `ROLE_LOAN_REVIEWER` to enter the `decision` state.
- Both flows need outcome auditing and state-visit counting.

Perform the following:

1. Declare `SecurityFlowExecutionListener`, `JpaFlowExecutionListener`, and `AuditFlowExecutionListener`.
2. Register the security listener before custom listeners with side effects.
3. Restrict the JPA listener to `checkout` only.
4. Write a custom `sessionEnded` to record outcomes without logging sensitive outputs.
5. Write an experimental custom `sessionEnding` to observe state before commit; register it before the JPA listener and explain why.
6. Create a subflow without a persistence context inside `checkout`; verify which callback unbinds and rebinds the parent context.
7. Write integration tests confirming unauthorized users are blocked, checkout commits on the right end-state, cancellation does not commit, and listener criteria do not accidentally apply to `loanReview`.
8. Swap the order of the custom listener and JPA listener, and observe the difference in `sessionEnding` and `sessionEnded`.

**Success criteria:** able to explain dispatch order based on registration order, distinguish `sessionEnding` from `sessionEnded`, know when a custom listener belongs before vs. after the persistence listener, and prevent custom listeners from weakening authorization checks or transactions.

## 13. Takeaways

- `FlowExecutionListener` observes the flow lifecycle; listeners are registered on `FlowExecutor` and can be scoped by flow ID.
- Callbacks are dispatched in **the order listeners were registered**; the order of `addFlowExecutionListener(...)` calls in Java or `<webflow:listener>` elements in XML must be managed intentionally.
- `SecurityFlowExecutionListener` enforces `<secured>` rules on flows, states, and transitions; declaring `<secured>` without registering the listener is insufficient.
- `JpaFlowExecutionListener`/`HibernateFlowExecutionListener` manages the persistence context; choose exactly one matching mechanism and scope it to flows that use it.
- `sessionEnding` happens before the session ends; the JPA listener may commit and close the context at this stage. `sessionEnded` happens afterward.
- A custom listener needing to inspect data before commit must run before the JPA listener in `sessionEnding`; a listener needing only the outcome can use `sessionEnded`.
- With a non-persistence-context subflow inside a parent flow that has a JPA context, `sessionEnded` callback order can determine whether a custom listener sees the parent context already rebound.
- Listeners are typically shared concurrently; never store request/execution state in mutable fields and never let telemetry errors break the flow.
- Always test ordering, criteria, exceptions, commit/cancel behavior, and subflow behavior on your actual Web Flow version.

### References

- [Spring Web Flow 3.0 Reference Guide – Attaching Flow Execution Listeners](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#flow-execution-listeners): configuring listeners with XML, Java, and per-flow criteria.
- [FlowExecutorBuilder Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowExecutorBuilder.html): `addFlowExecutionListener` and criteria.
- [FlowExecutionListener Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionListener.html): lifecycle callbacks and invocation timing.
- [SecurityFlowExecutionListener Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityFlowExecutionListener.html): authorization checks on flows, transitions, and states.
- [Spring Web Flow Security Reference](https://docs.spring.io/spring-webflow/docs/3.0.1/reference/#security): requirement to register the listener to enforce security rules.
- [JpaFlowExecutionListener Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/persistence/JpaFlowExecutionListener.html): persistence context lifecycle, pause/resume, and commit states.
- [FlowExecutionListenerLoader Javadoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/factory/FlowExecutionListenerLoader.html): loading listeners appropriate for each flow definition.
