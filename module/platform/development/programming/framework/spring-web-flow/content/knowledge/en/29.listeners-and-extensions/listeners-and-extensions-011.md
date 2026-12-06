# Keeping Singleton Components Safe When Serving Multiple Executions

In Spring Web Flow, an ordering journey can walk through `cart → address → payment → confirmation`. Each launch of the journey creates its own flow execution, yet the listeners, actions, validators, and services invoked by those executions are typically shared singleton beans. Therefore, cleanly separating per-journey data from shared components is essential for states, events, transitions, and subflows to behave correctly with multiple users.

Belonging to the **Listeners and Extensions** chapter of the **SPRING_WEB_FLOW** module, this lesson focuses on designing extension points so they never mix forms, validation results, navigation history, or audit records across executions, even when integrated with Spring MVC and error recovery.

## 1. Objectives and Execution Model

After this lesson, you will be able to:

- Identify which data belongs to shared beans versus individual executions.
- Write singleton listeners and actions that do not store caller state in instance fields.
- Choose scopes for forms, subflow data, and single-pass processing metadata.
- Distinguish protecting a single execution from protecting shared business resources.
- Design tests that detect data leakage when callbacks interleave concurrently.

Distinguish four objects:

| Object | Role | Relationship to Mutable Data |
| --- | --- | --- |
| Flow definition | Describes states, transitions, and rules of a flow | Reused; holds no per-user form data |
| Flow execution | A single run of a journey | Has its own state and flow sessions |
| Flow session | One invocation of the root flow or a subflow within an execution | Has its own flow scope |
| Singleton bean | Listener, action, or service shared by the container | Must not use instance fields to hold per-execution data |

Spring defines singletons per **bean and container**. That determines how instances are reused—it does not automatically add locking to your methods. A prototype bean injected directly into a singleton is also resolved only once when the singleton is constructed; that setup does not supply a fresh instance per invocation. See [Spring Framework Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html).

Flow definitions and flow executions are also distinct objects. The [Flow API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/Flow.html) emphasizes that a definition is a singleton object that must remain thread-safe under shared use, whereas an execution models one concrete run.

```mermaid
flowchart LR
    A[Execution A: Order A] --> L[Singleton Listener]
    B[Execution B: Order B] --> L
    A --> X[Singleton Action]
    B --> X
    A --> SA[Execution A Scopes]
    B --> SB[Execution B Scopes]
    X --> S[Service and Data Store]
```

Two executions can belong to two different users, or two independent journeys launched inside the same HTTP session. Never equate an execution with a user, browser tab, or thread.

## 2. Classic Bug: Instance Fields Meaning "Current"

Consider a listener recording state transition history:

```java
// Incorrect example: per-call data stored in shared instance fields.
public final class UnsafeNavigationListener implements FlowExecutionListener {
    private String journeyId;
    private String stateId;

    @Override
    public void stateEntered(RequestContext context,
                             StateDefinition previousState,
                             StateDefinition state) {
        journeyId = (String) context.getConversationScope().get("journeyId");
        stateId = state.getId();
        writeAudit(journeyId, stateId);
    }

    private void writeAudit(String journey, String state) {
        // Write record to audit store.
    }
}
```

This simplified snippet uses Spring Web Flow's `FlowExecutionListener`, `RequestContext`, and `StateDefinition` types. The bug strikes when field writes and reads interleave:

| Step | Thread A | Thread B |
| --- | --- | --- |
| 1 | Writes `journeyId = A` | |
| 2 | Writes `stateId = address` | |
| 3 | | Writes `journeyId = B` |
| 4 | | Writes `stateId = payment` |
| 5 | Reads fields and writes audit | |

The record emitted by A can carry B's data—or even combine one execution's journey ID with another execution's state. In a live system, audits can become corrupted without throwing a single exception.

Suspicious field names include `currentForm`, `lastEvent`, `currentUser`, `errors`, `activeContext`, `startTime`, and `lastResult`. A field's name does not determine safety, yet such names often reveal a singleton holding caller data.

### Why Quick Fixes Do Not Solve the Root Cause

- `volatile` ensures visibility of a single field; it does not turn multiple updates into one consistent transaction.
- `AtomicReference<Form>` protects swapping the reference; all executions still share one form slot.
- `ConcurrentHashMap` protects the operations guaranteed by the map's contract; it does not fix picking the wrong key, sharing mutable values, or forgetting to clean up entries.
- `synchronized` on a single callback stops interleaving within that callback, yet data still breaks if written in an earlier callback and read in a later callback across two requests.

Sound design starts with the question: **Who owns this data, and how long must it live?**

## 3. Singleton Design Rules

A well-behaved singleton typically holds only fields like these:

```java
private final CheckoutService checkoutService;
private final AuditSink auditSink;
private final String applicationName;
```

Dependencies themselves must support concurrent usage. `final` only prevents reassigning the reference; a `final ArrayList<?>` can still be mutated and suffer race conditions.

Per-invocation data should flow through method parameters or local variables:

```java
String journeyId = (String) context.getConversationScope().get("journeyId");
String stateId = state.getId();
auditSink.accept(journeyId, stateId);
```

If a local variable points to a mutable DTO retrieved from a scope, that DTO has not magically become immutable. In particular, never hand that reference to an asynchronous worker and continue mutating it on the flow thread. Extract the needed values into an independent message.

The [Action API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/Action.html) requires singleton actions to process data locally or rely on thread-safe internal services. That recommendation serves as a sound rule for other shared extension points as well.

## 4. Choosing Scopes by Data Lifetime

| Need | Appropriate Place | Notes |
| --- | --- | --- |
| Intermediate value within one method | Local variable | Do not let the reference escape to background tasks unexpectedly |
| Data shared between actions in one flow pass | `requestScope` | Do not rely on it to persist across the next form post |
| State specific to the current screen | `viewScope` | Access only while in a `view-state` |
| Form of the current flow | `flowScope` | Root flow and subflows each have their own flow scope |
| Correlation ID shared by root flow and subflows | `conversationScope` | Shared within the same execution |
| Preferences truly belonging to login session | HTTP session or appropriate session-scoped bean | May be accessed concurrently by multiple requests and executions |
| Saved orders, inventory, deduplication locks | Business and persistence layers | Requires dedicated concurrency rules and durability |

Flow scope and conversation scope lifecycles are documented in the [Spring Web Flow Reference Guide, Variable Scopes section](https://docs.spring.io/spring-webflow/docs/current/reference/index.html). Under snapshot/session storage, data retained across requests must satisfy serialization requirements; avoid placing connections, requests, threads, or executors in scopes.

A common mistake is putting `currentCheckoutForm` in the HTTP session. Two independent executions for the same user see the same attribute, so a second tab can overwrite the form the first tab is editing. Moving the form to flow scope solves per-journey ownership; it does not automatically prevent two journeys from updating the same order in the database.

### Subflows Need Explicit Data Contracts

If `checkout` calls the `chooseAddress` subflow, pass inputs and receive outputs explicitly. Never assume a subflow automatically shares flow scope with its parent flow.

`conversationScope` fits when two flows need a shared journey identifier. For business DTOs, decide explicitly whether you are passing a copy, an immutable value, or a shared mutable reference. Two variables in two scopes can still point to the same mutable object.

## 5. A Singleton Listener That Holds No Execution Data

The example below uses callbacks to initialize a journey correlation ID and record every state entry. Implementing `FlowExecutionListener` directly works with API versions providing default methods; if your project uses another version, check the locked dependency's API before applying.

```java
package example.checkout;

import java.util.UUID;

import org.springframework.stereotype.Component;
import org.springframework.webflow.definition.StateDefinition;
import org.springframework.webflow.execution.FlowExecutionListener;
import org.springframework.webflow.execution.FlowSession;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.core.collection.MutableAttributeMap;

@Component("journeyAuditListener")
public final class JourneyAuditListener implements FlowExecutionListener {

    private static final String JOURNEY_ID = "journeyId";

    private final AuditSink auditSink;

    public JourneyAuditListener(AuditSink auditSink) {
        this.auditSink = auditSink;
    }

    @Override
    public void sessionStarting(RequestContext context,
                                FlowSession session,
                                MutableAttributeMap<?> input) {
        MutableAttributeMap<Object> scope = context.getConversationScope();
        if (scope.get(JOURNEY_ID) == null) {
            scope.put(JOURNEY_ID, UUID.randomUUID().toString());
        }
    }

    @Override
    public void stateEntered(RequestContext context,
                             StateDefinition previousState,
                             StateDefinition state) {
        String journeyId = (String) context.getConversationScope()
                .get(JOURNEY_ID);
        String flowId = context.getActiveFlow().getId();
        String previousId = previousState == null
                ? null : previousState.getId();
        String stateId = state.getId();

        auditSink.accept(journeyId, flowId, previousId, stateId);
    }

    public interface AuditSink {
        void accept(String journeyId, String flowId,
                    String previousStateId, String stateId);
    }
}
```

In this example:

1. The listener holds only the `auditSink` dependency—no form, context, or execution key in instance fields.
2. The journey ID lives in conversation scope and stays preserved when a subflow starts.
3. Each callback extracts data into local variables; the sink receives context-independent `String` values.
4. The sink must support concurrent calls and define a policy when writing an audit fails. It is an application-provided component, not a built-in Spring Web Flow API.

The `get`-then-`put` when initializing the ID is not a general-purpose atomic operation. It relies on the configured runtime/repository serializing access to the same execution. Never invoke callbacks manually from multiple threads on the same scope assuming this initialization is self-locking.

Per the [FlowExecutionListener API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionListener.html), `sessionStarting` runs before the flow session starts, and `stateEntered` runs after entering a state. Entering a state does not mean a business transaction committed; a navigation observation record must never substitute for proof of successful payment.

### Attaching the Listener to the Flow Executor

With a flow registry and sink bean configured, you can register the listener using the XML snippet below. This is an excerpt from application config, not an entire Spring context file.

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="journeyAuditListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

The `webflow` prefix must declare namespace `http://www.springframework.org/schema/webflow-config`. The listener bean must be component-scanned or declared explicitly; the application must also supply a bean implementing `JourneyAuditListener.AuditSink`.

With Spring MVC integration, many HTTP requests pass through the same flow executor and listener. MVC resolving the right execution per request does not turn the singleton listener into a per-request instance.

## 6. Singleton Action: Passing Forms via Parameters

Actions should pull execution data from context, call services, and store results back into that execution's scope.

```java
package example.checkout;

import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public final class QuoteAction implements Action {

    private final QuoteService quoteService;

    public QuoteAction(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @Override
    public Event execute(RequestContext context) {
        String cartId = (String) context.getFlowScope().get("cartId");
        String quoteId = quoteService.createQuote(cartId);
        context.getFlowScope().put("quoteId", quoteId);
        return new Event(this, "success");
    }

    public interface QuoteService {
        String createQuote(String cartId);
    }
}
```

This assumes `cartId` was initialized and validated by the flow. `QuoteService` is an illustrative application contract; a real implementation must verify cart access rights and quote-creation rules. Never treat a journey ID or execution key as proof that the caller is authorized to access a resource.

The flow decides state transitions from the `success` event. The action never stores `lastQuoteId` or picks a view based on leftover data from a previous caller.

### Form Binding and Validation

You can create a per-flow form with this declaration in the flow definition:

```xml
<var name="checkoutForm" class="example.checkout.CheckoutForm" />

<view-state id="address" model="checkoutForm">
    <transition on="next" to="payment" />
</view-state>
```

`CheckoutForm` must fit the state creation and storage mechanism used by the project. Never share one singleton form bean across all executions.

Singleton validators must also operate on the passed-in form and write errors into the current invocation's error container. Fields like `lastErrors`, `validatedForm`, or `currentMessageContext` recreate the same bug seen in the broken listener at the start of the lesson. Storing `MessageContext` in a field also extends request data past its valid lifetime.

## 7. Locking an Execution Is Not Locking the Whole Application

Distinguish three cases of contention:

| Contention | Example | Where to Solve |
| --- | --- | --- |
| Two requests operate on the same execution | Double-clicking submit on one journey | Execution repository/lock mechanism and appropriate request handling |
| Two executions call the same singleton | Two users enter `payment` simultaneously | Stateless bean fields; thread-safe dependencies |
| Two executions update the same business resource | Two journeys buy the last item in stock | Transactions, data constraints, version checks, or domain coordination |

The [FlowExecutionLock API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionLock.html) defines an exclusive lock to avoid conflicts when concurrent requests manipulate the same execution. That lock does not span across all executions invoking a shared bean.

For instance, A and B both call `inventoryService.reserve(productId)`. Even though A and B have separate scopes and completely stateless listeners, inventory reservation still must protect stock counts. Across multiple application instances, a Java lock only applies inside the JVM process holding it; database locking or distributed coordination must match your deployment topology.

Never mark an entire listener `synchronized` just to protect a field that could simply live in scope. Coarse locking forces unrelated journeys to wait on each other and holds threads even longer if a callback calls an external service.

## 8. Why Doesn't ThreadLocal Replace Flow Scope?

An execution routinely pauses to wait for the user, then resumes on a later request. The later request can run on a different thread; a thread from the pool can also serve a different user immediately after the previous request ends.

Therefore, a `ThreadLocal<CheckoutForm>` does not match the lifetime of a multi-step form. It easily causes two bugs: losing data when switching threads, and leaking stale data to another task if not cleaned up properly.

The [RequestContext API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/RequestContext.html) describes the context for one invocation into an execution, held thread-locally by the runtime during processing. That is not a license to keep the context in a field, in the HTTP session, or use it after the processing pass ends.

For logging MDC, bind details only for the current unit of work and restore prior values in a `finally` block when an outer context exists. Never set MDC once when a flow starts and wait until the flow ends to clear it: those two milestones can belong to two different requests and two different threads.

## 9. Asynchrony, Snapshots, and Error Recovery

Avoid dispatching background tasks like this:

```java
// Wrong: closure captures context for use past the current request lifetime.
executor.execute(() -> publish(context.getFlowScope().get("checkoutForm")));
```

Instead, extract an immutable message during the valid processing pass:

```java
String journeyId = (String) context.getConversationScope().get("journeyId");
String orderId = (String) context.getFlowScope().get("orderId");

// Capture only extracted Strings, never RequestContext or the form.
executor.execute(() -> publisher.publish(journeyId, orderId));
```

`executor` and `publisher` here are application-supplied dependencies; the snippet only illustrates data handoff. A production system must specify when messages are published relative to commits, retry behavior, and background error handling. Going asynchronous does not by itself guarantee durable message delivery.

When a flow is restored from a snapshot, navigation state and external data may not rewind together. For example, a user may return to an older confirmation screen even though an earlier payment charge already succeeded. Never rely on an `alreadyPaid` field in a singleton to stop double charging; use a stable business key and idempotency checks in the payment processor.

`journeyId` in the example helps correlate logs. It is not automatically a deduplication key for every operation: one journey may spawn multiple distinct business commands, each needing its own identifier and rules.

If you only need statistics, listeners can apply an error-ignoring policy for observability failures. If auditing is a mandatory business requirement, design durable persistence and explicit failure handling. Never catch all exceptions and ignore them without knowing what data is lost.

## 10. When Shared State Is Genuinely Needed

Some singletons need to hold a cache or counters. Separate such data from execution state and keep only data intentionally meant to be shared.

Example counting state entries:

```java
private final ConcurrentMap<String, LongAdder> entries =
        new ConcurrentHashMap<>();

public void recordEntry(String flowId, String stateId) {
    String key = flowId + ":" + stateId;
    entries.computeIfAbsent(key, ignored -> new LongAdder()).increment();
}
```

These types come from `java.util.concurrent` and `java.util.concurrent.atomic`. The example assumes `flowId` and `stateId` belong to a finite configured set, not arbitrary user-supplied strings.

This design accepts counts for observation, not for deciding whether stock remains or whether payment is allowed. Values read mid-update are not a system-wide transactional snapshot. Counters also reflect only the current application instance unless aggregated externally.

For maps keyed by execution ID, you must answer further questions: when are entries removed, what happens when a user abandons a flow, what happens on process restart, does data accumulate forever, and do two nodes see the same values? If the data belongs only to a journey, Web Flow scopes usually fit its lifecycle better than a hand-rolled map.

## 11. Testing to Detect Cross-Contamination

A sequential test only proves behavior for that execution order. To test singletons, use **the exact same instance** across multiple independent contexts.

### 11.1. Minimal Scenario

Set up two simulated executions:

- A has `journeyId = journey-A` and enters state `address`.
- B has `journeyId = journey-B` and enters state `payment`.
- Both invoke the same `JourneyAuditListener`.
- A test sink records entries into a concurrency-safe collection.

Every record for `journey-A` must carry `address`; every record for `journey-B` must carry `payment`. Simply asserting total record count misses swapped-data bugs.

You can structure a test with JUnit and mocks following this pseudocode:

```text
sink := thread-safe collection
listener := single JourneyAuditListener sharing sink
contextA := separate context with conversationScope holding journey-A
contextB := separate context with conversationScope holding journey-B

create barrier for two workers
worker A: await barrier, call stateEntered(contextA, null, address)
worker B: await barrier, call stateEntered(contextB, null, payment)

wait for both workers to finish with timeout
assert exact record (journey-A, address) exists
assert exact record (journey-B, payment) exists
assert neither (journey-A, payment) nor (journey-B, address) exists
shutdown executor in finally
```

A barrier increases the chance calls actually overlap; a timeout fails the test cleanly if hung. Never use `Thread.sleep` as proof of execution ordering.

Running many iterations increases the odds of catching races, yet cannot prove a design race-free. With a buggy implementation, if you need deterministic reproduction, introduce a coordination point in a minimal reproducer to pause A after writing fields, let B overwrite them, and only then let A read. Keep such coordination hooks strictly inside test code.

### 11.2. Cases to Cover

| Scenario | What to Verify |
| --- | --- |
| Two executions from two HTTP sessions | Forms and audits are never swapped |
| Two separate executions in the same HTTP session | No accidental sharing of a `currentForm` attribute |
| Two requests hitting the same execution | Repository/locking behavior matches deployment config |
| Root flow calling a subflow | Conversation keeps shared ID; separate forms obey input/output contracts |
| Going back to a previous screen and resubmitting | Business side effects do not execute twice unexpectedly |
| Listener/sink throws an error | Application handles per chosen observability or audit policy |
| Resuming execution after pause | Does not depend on fields or threads retaining earlier request data |

Testing the listener directly does not verify listener registration config, MVC binding, or repository locking. Those require integration tests running through a real flow executor. Examples in this lesson are guides for building tests, not a claim that tests have been run on your project.

## 12. Practice: Fixing an Extension with Misplaced State

Suppose a singleton action contains three fields:

```java
private CheckoutForm currentForm;
private List<String> validationErrors;
private String currentJourneyId;
```

Perform the following steps:

1. Move the form into flow scope and ensure the `view-state` binding targets the current execution's form.
2. Create a fresh error list per validation run, or record errors into the current invocation's error container per your validation API.
3. Put the journey ID in conversation scope if it needs to be shared with subflows.
4. Replace helpers reading instance fields with methods accepting form, journey ID, and error data as parameters.
5. Check whether any sink, formatter, cache, or client inside the extension supports concurrent usage.
6. Run the same action/listener instance across scenarios A and B to confirm zero data cross-contamination.

Completion criteria: A always observes A's data, B always observes B's data, and shared business data still respects its constraints.

## 13. Self-Check Questions

**Is a bean without its own mutable fields guaranteed to be thread-safe?**

Not yet. The bean might call a non-thread-safe dependency, hold a reference to a shared mutable object, or execute a sequence of operations on a shared resource without proper synchronization.

**Does one user opening two tabs always mean two executions?**

No. Two tabs can submit the same execution key, or each tab can launch its own execution. You must inspect how launches and request routing work; browser tab names create no server-side data boundary.

**Should every listener be changed to prototype scope?**

There is no guarantee that changing the scope alone will supply a fresh listener per execution. It depends on when the container resolves dependencies and how listener registration works. Stateless listeners that hold no per-execution data are usually much simpler.

**Does storing a DTO in flow scope automatically make it safe for background tasks?**

No. Scope boundaries define lifetime and access points; if you pass the same mutable reference to another thread, you must still handle shared access separately.

**What should you check before adding a field to a singleton?**

Determine whether the field holds caller-specific data. If so, choose parameters, local variables, or lifecycle-appropriate scopes instead. If the data is intentionally shared, specify concurrency semantics, eviction/cleanup, and multi-instance implications.

## 14. References

- [Spring Framework — Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html): bean lifecycles, singletons, and limits when injecting prototypes.
- [Spring Web Flow — Flow](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/Flow.html): boundary between definition and execution.
- [Spring Web Flow — Action](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/Action.html): action execution and caller data.
- [Spring Web Flow — FlowExecutionListener](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionListener.html): listener callback contract.
- [Spring Web Flow — RequestContext](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/RequestContext.html): per-pass context and scope access.
- [Spring Web Flow — FlowExecutionLock](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionLock.html): locking operations on an execution.
- [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html): scopes, flow executor, and listener configuration.

The `current` documentation links may change across releases. When applying examples to an application, verify against the documentation for the exact Spring Web Flow and Spring Framework versions your project uses.
