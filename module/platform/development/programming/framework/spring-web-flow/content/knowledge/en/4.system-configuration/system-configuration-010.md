# Shared ApplicationContext Scope and Per-Flow Context

## 1. Why Must You Distinguish These Two Contexts?

In Spring Web Flow (SWF), a web application typically serves many users, many browser sessions, and many business journeys concurrently. One user may open two browser tabs to create two orders; multiple users may walk through the same booking flow at the same time. Those journeys need to share application business services and configuration, yet the in-progress data of each journey must remain isolated.

Spring addresses these two needs at two separate layers:

- **Spring ApplicationContext** is the container that configures and manages application beans. It supplies shared components such as services, repositories, gateways, validators, and infrastructure beans.
- **Flow context** is the runtime state of a single flow execution. It holds the data and progress of one specific journey, such as an order draft, current selections, form inputs, and active state.

In the **SPRING_WEB_FLOW** module, the goal is to model multi-step web journeys using states, events, transitions, and subflows. Separating these contexts ensures each flow retains its own state while business logic is delivered through shared beans. This forms the foundation for Spring MVC integration, form binding and validation, session management, testing, and flow error recovery.

An easy rule of thumb: **ApplicationContext manages application components; flow context manages the data and progress of a single flow run.** Never use a singleton bean to store per-user input data.

## 2. Spring ApplicationContext: The Shared Container

### 2.1. Role and Lifecycle

`ApplicationContext` is Spring's central container. When the application starts, the container reads configuration, creates or registers beans, injects dependencies, and manages their lifecycles. Flows can invoke these beans via Spring Web Flow's expression and integration mechanisms.

For example, an ordering application may contain beans such as:

- `orderService`: executes rules for creating, pricing, and confirming orders.
- `inventoryService`: checks stock availability.
- `orderRepository`: reads and writes order data.
- `addressValidator`: validates shipping addresses.
- `paymentGateway`: integrates with the payment provider.

These beans usually live in Spring's default singleton scope. Singleton means one instance per bean definition within a single `ApplicationContext`. It does not mean one instance across the entire JVM: if an application creates two independent containers, each container can have its own instance.

Singleton beans are shared across requests and flows accessing the same container. Therefore, service beans should hold stable dependencies and configuration, while per-user data should be passed via parameters or stored in the appropriate state store.

Example of a service that does not store per-flow data in fields:

~~~java
@Service
public class OrderService {

    public OrderDraft createDraft(String customerId) {
        OrderDraft draft = new OrderDraft();
        draft.setCustomerId(customerId);
        return draft;
    }

    public Quote calculateQuote(OrderDraft draft) {
        // Compute from the supplied input data.
        return new Quote();
    }
}
~~~

`OrderService` can be invoked by many flows concurrently. Each call receives its own draft via method parameters. Never add a field like `private OrderDraft currentDraft;` to a singleton service and store the active draft there. Concurrent requests will overwrite one another's data, causing data leaks or cross-user corruption.

### 2.2. Root and Child WebApplicationContext Relationship

In a traditional Spring MVC application, web configuration may construct a `WebApplicationContext` hierarchy:

- **Root WebApplicationContext** typically holds services, repositories, data configuration, and shared components.
- **Child WebApplicationContext**, managed by `DispatcherServlet`, typically holds controllers, view resolvers, and that servlet's MVC configuration.

A child context can see beans in its parent context. The reverse is not true: the root context cannot automatically see beans declared only in a child context. When multiple `DispatcherServlet`s exist, each servlet can have its own child context while sharing the same root context.

This arrangement lets business services be shared while presentation and routing settings remain per-servlet. With Spring Web Flow, ensure integration beans such as the flow handler mapping, flow handler adapter, and flow registry configuration live in a context accessible to the `DispatcherServlet` handling those requests.

Not every project must have exactly two contexts. Smaller applications may use a simpler single-context layout. What matters is knowing which container registers each bean and which components need to see it.

### 2.3. What Belongs and Does Not Belong in ApplicationContext

| Put in ApplicationContext | Do Not Use ApplicationContext to Hold |
| --- | --- |
| Services, repositories, integration clients | One user's form draft |
| Configuration, serializers, mappers | Current step of a flow |
| Shared validators, shared policies | Temporary selections inside a wizard |
| Concurrency-safe infrastructure components | Mutable fields representing the current user |

Singleton does not mean strictly immutable. A bean may maintain caches or technical state if designed to be thread-safe under concurrent access. However, business data specific to a single flow execution does not belong on a singleton bean.

## 3. Spring Web Flow Runtime Context

### 3.1. Flow Definition vs. Flow Execution

Distinguish two concepts:

- **Flow definition** describes the structure of a journey: states, events, transitions, actions, view-states, and subflows. Definitions are typically registered in `FlowRegistry` and used by `FlowExecutor`.
- **Flow execution** is a concrete run of a flow definition. It holds the current state and runtime data for that specific run.

One flow definition can spawn many flow executions. For example, the `checkout` definition is used by many customers concurrently. Each time a customer starts checkout, a separate execution is created, ensuring Customer A's draft and progress never mix with Customer B's.

On every request, Spring Web Flow creates or restores a request-processing context. `RequestContext` exposes information about the active flow execution, the event being processed, the external context, and the scopes accessible to the flow. This is Web Flow's per-request processing context, not Spring's `ApplicationContext`.

You can visualize the relationship as follows:

~~~mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["Shared bean: OrderService"]
    A --> C["FlowRegistry and FlowExecutor"]
    C --> D["Flow definition: checkout"]
    D --> E["Customer A flow execution"]
    D --> F["Customer B flow execution"]
    E --> G["RequestContext for request A"]
    F --> H["RequestContext for request B"]
    G --> I["Scopes and state of flow A"]
    H --> J["Scopes and state of flow B"]
~~~

Both executions can call the same `OrderService`, yet each owns its own flow state. This is how shared services and configuration combine with isolated per-journey state.

### 3.2. Spring Web Flow Scopes

Spring Web Flow provides multiple scopes to control how long data lives. Choose a scope based on the business lifetime of the data, not merely where it feels convenient to access.

| Scope | Lifetime | Appropriate Example |
| --- | --- | --- |
| `requestScope` | During a single HTTP request being processed | Temporary value needed only for the current request |
| `flashScope` | Briefly across a transition into the next view-state | "Saved successfully" notification |
| `viewScope` | While the flow remains in the same view-state | Auxiliary data supporting only the current screen |
| `flowScope` | From when the flow starts until the flow ends | Order draft inside a checkout flow |
| `conversationScope` | For the lifetime of the top-level conversation; shared across parent flow and subflows | Reference ID or data shared across steps/subflows of the same journey |

`flowScope` is the usual choice for temporary business data belonging to one flow. Data in this scope survives transitions within that flow and is released when the flow ends.

`conversationScope` has a broader lifetime than `flowScope`. When a parent flow invokes a subflow, the subflow has its own `flowScope` yet can access the shared `conversationScope` of that conversation. When the top-level flow terminates, the conversation ends and conversation-scoped data is no longer needed.

`flashScope` is suited only for short-lived transitional data. Never store an important business object there expecting it to survive the entire flow. Similarly, `requestScope` is unsuitable for multi-step data because each user event can arrive in a separate request.

### 3.3. Scope Lifecycle Diagram

~~~mermaid
flowchart TD
    A["HTTP request begins"] --> B["requestScope"]
    B --> C["Process event in flow"]
    C --> D["Transition"]
    D --> E["flashScope carries short-lived info"]
    E --> F["Next view-state"]
    F --> G["viewScope for the view-state"]
    C --> H["flowScope persists across states"]
    H --> I["Flow ends"]
    I --> J["flowScope is terminated"]
    H --> K["conversationScope persists across conversation"]
    K --> L["Top-level flow ends"]
    L --> M["conversationScope is terminated"]
~~~

This diagram emphasizes relative lifetimes. A single request may resume an existing execution, process an event, and finish while the flow itself continues. Thus, the end of a request does not mean the end of a flow.

## 4. How ApplicationContext and Flow Scope Work Together

Suppose a checkout flow has steps for entering shipping details, viewing a quote, and confirming the order. The service creating the draft is a shared bean; the resulting draft belongs to the active flow execution.

Illustrative flow XML:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <var name="orderDraft" class="com.example.order.OrderDraft"/>

    <on-start>
        <evaluate
            expression="orderService.createDraft(customerId)"
            result="flowScope.orderDraft"/>
    </on-start>

    <view-state id="shipping" view="checkout/shipping">
        <transition on="continue" to="review"/>
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="confirm" to="complete"/>
        <transition on="editShipping" to="shipping"/>
    </view-state>

    <end-state id="complete"/>
</flow>
~~~

This is a condensed example to highlight the boundary of responsibilities; bean names, inputs, and views must be adapted to your real application. `orderService` is a Spring-managed bean callable by the flow. The return value of `createDraft` is stored in `flowScope.orderDraft`, meaning the draft belongs to the current execution.

When another user runs the same flow definition, Web Flow creates another execution with its own `flowScope.orderDraft`. Both executions still share the same `orderService` bean.

In real projects, let services handle business rules and durable data access. Let the flow route the journey and orchestrate service calls. Avoid embedding pricing logic, authorization rules, or database updates directly inside navigation expressions in flow XML.

## 5. Partitioning Data Between Parent Flow and Subflow

Subflows extract reusable sub-journeys, such as selecting a shipping address or verifying identity. When a parent flow invokes a subflow:

- The parent flow retains its own flow scope.
- The subflow gets its own flow scope while it runs.
- Flows within the same conversation can share `conversationScope`.
- When the subflow finishes, control returns to the parent flow; data residing solely in the subflow's flow scope should not be treated as long-lived parent data.

Make data exchange explicit. Subflow inputs can be passed via input mapping; return values should be returned via output mapping or subflow end-state outputs. If data truly needs to be shared throughout the conversation, use `conversationScope` intentionally.

Scope decision examples:

| Data | Appropriate Location | Reason |
| --- | --- | --- |
| Checkout draft being edited | `flowScope` of checkout | Belongs only to the active checkout journey |
| Temporary result from address-selection subflow | Output mapping back to parent flow or suitable scope | Parent flow needs the result after the subflow finishes |
| Reference ID used across parent flow and subflow | `conversationScope` if lifecycle matches | Both flows in the same conversation need the value |
| Shared list of provinces/cities | Service/cache or application data | Independent of any single flow run |

Do not reach for `conversationScope` just because you want data to "live longer." Once data becomes a confirmed record or order, the source of truth should be the database or a business service. Flow scopes fit temporary orchestration state, not durable persistence.

## 6. Context, HTTP Session, and Flow State Persistence

A flow typically spans multiple HTTP requests. As users move from screen to screen, Web Flow must identify which execution is continuing and restore its state. `FlowExecutor` coordinates with the flow execution repository to manage starting, resuming, and ending executions. Continuation requests typically carry an execution identifier so the system locates the right state.

Distinguish three concepts:

1. **HTTP session** is the server-side web session tied to a user/browser.
2. **Flow execution** is a specific run of a flow, potentially spanning multiple requests.
3. **Conversation scope** is the data region belonging to a Web Flow conversation, which may span a parent flow and subflows.

One HTTP session can hold or manage multiple flow executions. Consequently, Spring's session scope and Web Flow's conversation scope are not interchangeable. A user may open multiple tabs, each continuing a different execution. Placing the active draft in a shared session bean lets tabs overwrite each other's data.

Snapshot storage, repository implementation, and limits on retained executions depend on configuration and Web Flow version. During deployment, check the configured repository, session timeout policy, resource limits, and behavior when an execution key is no longer valid. Never assume flow state lives indefinitely.

Also consider what goes into flow state. Keep only the minimum data needed to continue the journey. Never place passwords, secret tokens, or sensitive credentials into scopes that may be stored or serialized. Large payloads should live in an appropriate store and be referenced by ID.

## 7. Integration with Spring MVC and Bean Placement

In a Spring MVC application, requests enter `DispatcherServlet`. Web Flow integration components route flow requests to the matching flow and pass events to the active execution. At configuration level, pay attention to:

- `FlowRegistry`: registers and locates flow definitions.
- `FlowExecutor`: coordinates launching, resuming, and ending flow executions.
- Flow handler mapping: determines which requests belong to a flow.
- Flow handler adapter: bridges Spring MVC requests to the flow executor.

These components must be configured consistently and be visible to MVC request processing. Shared business services normally live in the root context; MVC configuration and web components can live in the child context. If a flow cannot locate a bean, check which context registered it and whether the context executing the flow can see it.

Do not work around bean visibility bugs by creating ad-hoc copies of a service inside individual flows. First inspect the context hierarchy, component scanning, and dependency injection configuration. Multiple instances can lead to inconsistent settings or unintended extra resource connections.

## 8. Testing Context and Scope Boundaries

Tests should prove both sides: shared services behave properly and per-execution data remains isolated.

### 8.1. Testing Shared Beans

- Start the application context and confirm required services are registered.
- Verify flows can invoke business beans by the configured names/expressions.
- Verify services do not retain prior request data in mutable fields.
- If root and child contexts are used, verify the child accesses root beans and the configuration does not depend on reverse visibility.

### 8.2. Testing Multiple Flow Executions

Create two executions from the same flow definition. Populate different data into each execution's flow scope, execute transitions, and assert that data never leaks across executions. A practical case is two order drafts with different customer IDs: after both pass through the review step, each execution must display its own draft.

### 8.3. Testing Subflows and Flow Termination

- Verify the parent flow passes the right inputs to the subflow.
- Verify the subflow returns the right outputs to the parent flow.
- Verify data in the subflow's flow scope does not linger after the subflow ends.
- Verify `conversationScope` data remains usable in the parent flow while the conversation continues.
- Verify ending the top-level flow releases temporary state per the expected lifecycle.

You can use Spring Web Flow's test support to run flows with a mock external context, send events, and inspect states/scopes. For real HTTP integration, add Spring MVC tests verifying that handler mapping, adapter, session, and views work together.

## 9. Common Design Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Two users see the same form data | Per-user data stored in a singleton field | Move data into the corresponding execution's flow scope |
| Two tabs overwrite each other's draft | Single session attribute holds all state | Let each tab continue its own execution; use flow scope |
| Subflow cannot read required data | Missing input mapping or wrong scope choice | Declare input/output mappings or use `conversationScope` deliberately |
| Business bean cannot be found | Bean lives in a context invisible to the flow/MVC context | Check root-child hierarchy and bean registration |
| Data vanishes after one transition | Placed in request or flash scope when longer lifetime is needed | Move to view, flow, or conversation scope matching lifetime |
| Temporary data persists after journey completes | Overly broad scope or flow never ended properly | Choose the narrowest scope fitting business needs and end the flow on time |
| Flow cannot resume after session expires | Execution state or key is no longer available | Handle expired executions with clear messaging and a safe restart path |

When investigating bugs, check in order: which `ApplicationContext` owns the bean, which execution the request resumes, which scope holds the data, and whether that scope's lifecycle has already ended. These four questions usually narrow down the root cause quickly.

## 10. Process for Choosing the Right Context for New Data

When adding a new variable or component to a flow, follow this checklist:

1. **Identify the nature of the data.** Is it a shared service/configuration, temporary journey data, or durable business data?
2. **Identify the owner.** Does it belong to the whole application, a flow execution, a conversation, or a single request?
3. **Determine the required lifetime.** Must it survive one request, one view-state, the whole flow, or across parent flow and subflows?
4. **Choose storage.** Shared beans live in `ApplicationContext`; temporary orchestration state lives in Web Flow scopes; durable business data lives in a persistent store.
5. **Check concurrency.** For shared beans, verify no mutable per-user state is inadvertently shared.
6. **Write isolation tests.** Run at least two independent executions and verify transitions, subflows, and flow termination.

For example: `OrderService` is a singleton bean in `ApplicationContext`; `orderDraft` lives in `flowScope`; the address selection from a subflow returns to the parent flow; the confirmed order is persisted via a repository. This separation makes data ownership and cleanup timing crystal clear.

## 11. Self-Check

Before finalizing configuration, answer these questions:

- Can a singleton bean in `ApplicationContext` be called by multiple flow executions concurrently? Yes. Therefore, beans must never use mutable fields to hold data belonging to a single execution.
- Do two flow executions of the same flow definition share `flowScope`? No. Each execution has its own flow state.
- How can a subflow share data with its parent flow? Pass explicit inputs/outputs, or use `conversationScope` when the data genuinely belongs to the same conversation.
- Where should data needed only for the current request live? `requestScope`.
- Where should data needed across multiple states of the same flow live? Usually `flowScope`.
- Does `ApplicationContext` replace a database for confirmed orders? No. `ApplicationContext` manages beans; durable business data must be saved through repositories or data services.

When this boundary is clear, Spring Web Flow handles state and transition orchestration while Spring `ApplicationContext` supplies shared components. As a result, many users and journeys can run concurrently while each flow's state stays isolated with a predictable lifecycle.
