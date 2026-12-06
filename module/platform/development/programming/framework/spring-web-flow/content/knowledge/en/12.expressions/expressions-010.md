# flowRequestContext, flowExecutionContext, and externalContext

In the **Expressions** chapter, three objects—`flowRequestContext`, `flowExecutionContext`, and `externalContext`—help Spring Web Flow expressions access the exact slice of information needed for a processing cycle. They are closely related yet represent three distinct perspectives: the context of the request currently being processed, the state of the running flow execution, and the environment outside the flow such as HTTP requests, sessions, or the servlet context.

The `SPRING_WEB_FLOW` module focuses on modeling multi-step web journeys via states, events, transitions, and subflows; practicing form binding, validation, scope and session management; integrating Spring MVC; and testing and recovering flows when errors occur. Understanding the boundaries among these three objects helps you write readable expressions, reduce direct coupling to the Servlet API, and avoid saving data into scopes with mismatched lifecycles.

## 1. Quick Overview of the Three Objects

| Object | Represents | Use When You Need To |
|---|---|---|
| `flowRequestContext` | Request context of the current flow processing cycle | Read the current event, current state, message context, flow scope, request parameters, or access the execution/external context |
| `flowExecutionContext` | Information about the running execution | Inspect the flow definition, execution key, active session, and state of the flow session |
| `externalContext` | The environment outside the flow engine | Read HTTP parameters, request/session/application attributes, locale info, paths, or native request/response when genuinely needed |

You can remember them by asking:

- **What is this request processing right now?** Use `flowRequestContext`.
- **Where is the flow execution right now, and which definition does it belong to?** Use `flowExecutionContext`.
- **What data is provided by the web request or container environment?** Use `externalContext`.

These names are typically supplied as implicit variables inside flow expressions. They are not application-declared business variables in `flowScope`. Exact property access and expression syntax depend on the expression language, configuration, and Spring Web Flow version.

## 2. `flowRequestContext`: Context of the Current Request

`flowRequestContext` represents the `RequestContext` that Spring Web Flow creates and uses while processing a single request. It is a convenient access point when an action needs to know which event just arrived, which state the flow is in, what is in the scopes, or needs to call a service using the current context.

A request can carry an event such as `continue`, `back`, `confirm`, or `cancel`. The flow receives the event, evaluates transitions, and runs matching actions. The request context lets the action read the event and access related components within the same processing cycle.

For example, an action needs to record the current event along with the active state:

```xml
<action-state id="recordUserAction">
    <evaluate expression="auditService.recordFlowEvent(flowRequestContext)" />
    <transition on="success" to="continueProcess" />
</action-state>
```

In Java, an action can accept `RequestContext`:

```java
public class AuditActions {

    public Event recordFlowEvent(RequestContext context) {
        String eventId = context.getCurrentEvent().getId();
        String stateId = context.getCurrentState().getId();

        auditService.record(eventId, stateId);
        return new Event(this, "success");
    }
}
```

This illustrates reading the event and state via the request context API. Action bean registration, return types, and `Event` construction must match your project's version. If an action only needs a few values, pass those specific values into the service instead of making the service depend on the entire `RequestContext`.

### Data Commonly Retrieved from the Request Context

`RequestContext` provides useful access points such as:

- Current event and current state.
- Flow execution context currently being processed.
- External context of the request.
- Scopes such as `requestScope`, `flashScope`, `viewScope`, `flowScope`, and `conversationScope`.
- Message context for adding or reading validation messages and display errors.
- Request parameters and flow-coordination info per your version's API.

For instance, an action can add a business error to the message context so the current view displays it to the user. When validation fails and the flow stays in the view state, messages attach to the current request context for re-rendering. Do not use `on-exit` or an end state to handle validation errors meant to appear directly on the form.

A request context's lifecycle is bound to a single request processing cycle. Never retain a `RequestContext` reference in a singleton service, static field, background executor, or long-lived object in flow scope. Once the request finishes, the context object is no longer a valid data source for future use.

## 3. `flowExecutionContext`: Information About the Flow Execution

`flowExecutionContext` provides a view of the running execution. It lets you inspect which flow definition is executing, what the execution key is, which flow session is active, and which state belongs to that flow session.

In an application with subflows, distinguishing an execution from a session is vital. One flow execution can contain multiple flow sessions in a parent-child hierarchy. A parent flow can invoke a subflow, the subflow runs part of the journey and returns a result to the parent flow. In that situation, the active flow session reveals the state and definition of the currently executing flow segment.

For example, a diagnostic action can log the active execution and flow identifiers:

```java
public void recordExecutionContext(RequestContext context) {
    FlowExecutionContext execution = context.getFlowExecutionContext();
    FlowSession activeSession = execution.getActiveSession();

    String executionKey = execution.getKey().toString();
    String flowId = activeSession.getDefinition().getId();
    String stateId = activeSession.getState().getId();

    logger.debug("Flow execution {}, flow {}, state {}",
            executionKey, flowId, stateId);
}
```

The snippet shows details commonly inspected; exact types and accessor methods must be verified against your Spring Web Flow version's API. Avoid writing execution keys or data that could resume a flow into broadly accessible logs. If a correlation ID is needed for tracing, use a separate correlation ID managed under security policy.

### Execution Context Differs from Request Context

A single execution can span multiple HTTP requests. A user may fill a form, send event `continue`, receive the next view, and send event `confirm` in a later request. A request context is created per processing cycle, whereas an execution context describes the ongoing flow execution across those requests.

This yields a clear rule: never store per-request temporary data in the execution context merely to carry it across steps. Business data needed across multiple requests belongs in an appropriate scope or durable data store. The execution context is primarily for observing and coordinating execution state, not an arbitrary data bag.

## 4. `externalContext`: The Environment Outside the Flow

`externalContext` is the abstraction through which a flow accesses the environment a request arrived from. In typical Spring MVC web applications, that environment is backed by the Servlet API. Using Spring Web Flow's abstraction keeps flow definitions and actions less tightly coupled to `HttpServletRequest`, `HttpSession`, or `ServletContext`.

The external context can supply categories of information such as:

- Request parameters sent by the client.
- Request attributes placed on the request by web components.
- Session attributes tied to the HTTP session.
- Application attributes scoped to the application/container.
- Locale, context path, request path, and other environmental details.
- Native request, response, session, or context when container-specific API integration is required.

For example, a flow can read a `campaign` parameter for referral tracking:

```xml
<action-state id="captureCampaign">
    <evaluate expression="externalContext.requestParameterMap.get('campaign')"
              result="requestScope.campaign" />
    <transition on="success" to="showRegistration" />
</action-state>
```

The expression illustrates reading a request parameter via the external context and storing it in request scope. Map access syntax can vary by expression language; verify against your actual configuration. Client-supplied values remain untrusted data: validate length, format, and allowlists before use, especially if they affect pricing, permissions, or business behavior.

### Request Parameters and Request Attributes Are Not the Same

Request parameters typically come from query strings or form submissions. Request attributes are placed on the request by a server-side component so other components in the same request can access them. The two kinds of data have different origins and trust levels.

For example:

- `campaign` from the URL is a client-sent parameter; it cannot be trusted to grant privileges or discounts.
- An authenticated user object placed into a request attribute by a filter is server-provided data, yet still must respect the security boundaries and contract of that filter.

Never use a request parameter to substitute for verified data from a database or security context.

## 5. Accessing Session and Application Maps via External Context

The external context can expose session and application maps for interacting with attributes in the web environment. Because these storage areas outlive the current request, use them intentionally.

Conceptual example where an action reads a UI language stored in the session:

```java
public Locale resolveLocale(ExternalContext externalContext) {
    Object value = externalContext.getSessionMap().get("preferredLocale");
    if (value instanceof Locale) {
        return (Locale) value;
    }
    return externalContext.getLocale();
}
```

Method names and return types in examples must match your API version. If the application has its own locale management mechanism, use that mechanism rather than creating a competing state source.

Distinguishing the external context's session map from `flowScope`:

| Storage Location | Sharing Scope | General Lifecycle | Example |
|---|---|---|---|
| `requestScope` | Single request cycle | Ends with the request | Temporary values for rendering the current view |
| `flowScope` | One flow execution | Throughout the flow execution | Multi-step form draft |
| `conversationScope` | Conversation including parent flow and related subflows | Lifecycle of the conversation | Data shared between parent flow and subflows |
| HTTP session map | Requests sharing the same HTTP session | Until session expires or is invalidated | Locale, UI preferences, or appropriate session info |
| Application map | Multiple requests and sessions in the app | Application/container lifecycle | Shared configuration or managed cache data |

Do not store a single execution's draft in the session map when `flowScope` already meets the need. A session can hold multiple flow executions, multiple tabs, and concurrent requests; putting constantly changing execution data in the session map risks collisions across executions. The application map is not a place for per-user data or flow state.

## 6. When Is the Native Request or Response Needed?

`externalContext` can provide the native request, response, or session to integrate with specific Servlet libraries. This is a useful escape hatch when calling container-only APIs, though it increases coupling to the web platform.

For example, a legacy library accepting only `HttpServletRequest` may require the native request. Before using it, consider:

- Can the library be wrapped behind a service taking Servlet-independent data?
- Can the needed information be obtained through Spring Web Flow's abstraction?
- Is the native object used strictly within the current request?
- Does using it make the flow harder to test or run in other environments?

Never store native request/response/session objects in `flowScope`, `conversationScope`, singleton beans, or persistent storage. They belong to the container and request lifecycle, not state that can be restored in a later execution.

## 7. Combining the Three Objects in One Action

In a real action, the three objects often complement one another. For instance, a user opens a registration flow from a URL carrying a `source` parameter. The action reads the parameter from the external context, inspects the state and execution for telemetry, and uses the request context to access flow scope and save data needed by the next step.

```java
public class RegistrationActions {

    public Event captureSource(RequestContext requestContext) {
        ExternalContext external = requestContext.getExternalContext();
        FlowExecutionContext execution =
                requestContext.getFlowExecutionContext();

        String source = external.getRequestParameterMap().get("source");
        String flowId = execution.getActiveSession()
                .getDefinition().getId();

        String safeSource = source == null
                ? "direct"
                : source.substring(0, Math.min(source.length(), 40));

        requestContext.getFlowScope().put("registrationSource", safeSource);
        telemetry.recordFlowStart(flowId, safeSource);

        return new Event(this, "success");
    }
}
```

This illustrates API coordination; validate/normalize `source` per business rules instead of merely truncating length as in the example. If telemetry is a secondary concern, decide explicitly whether telemetry failures should fail the flow. If `source` influences discounts or permissions, load and verify the campaign from a trusted source in the service layer.

In the flow definition:

```xml
<action-state id="captureRegistrationSource">
    <evaluate expression="registrationActions.captureSource(flowRequestContext)" />
    <transition on="success" to="enterRegistrationDetails" />
</action-state>
```

The flow expression invokes the action with `flowRequestContext`. The action retrieves `externalContext` and `flowExecutionContext` from the request context, then writes needed data into `flowScope`. This organization keeps the flow definition concise and places processing logic in Java, where it can be unit tested independently.

## 8. Security Boundaries When Reading External Context

The external context reflects data from the web environment, which does not make that data automatically trustworthy. In particular, request parameters, headers, cookies, and session attributes must be evaluated according to their origin and creation mechanism.

- **Request parameters:** always treat as untrusted input. Validate format, length, allowed value sets, and permissions on referenced resources.
- **Session attributes:** may be set by the application, yet still check type, lifecycle, and access rights. Avoid treating a client-influenced session attribute as proof of authorization.
- **Application attributes:** shared data; avoid storing user-sensitive data or unsynchronized mutable objects.
- **Native request/response:** never log sensitive content and never retain references past the request.
- **Flow execution key:** neither an authentication token nor an authorization grant. Every action must still verify identity and permissions on business data.

If the flow uses Spring Security, let the security framework manage principals and authorization. Never infer identity from an arbitrary request parameter or session attribute. Every profile read or write operation must enforce permissions at the service/domain boundary.

## 9. Common Mistakes When Using the Three Contexts

### Treating Request Context as Long-Term Storage

An action saves `RequestContext` into a singleton bean's field for reuse in a later request. That violates lifecycles and causes race conditions across users. Only read the context while the action runs and transfer needed values into DTOs or appropriate scopes.

### Confusing Execution Context with Business Data

`flowExecutionContext` tells you where an execution stands, not where to store order drafts, profiles, or user data. Store business data in appropriate scopes or repositories; use the execution context for observation and coordination.

### Using Session Map Instead of Flow Scope

The session map is shared across multiple flow executions in the same session. If two browser tabs edit a shared attribute like `currentBooking`, data can overwrite each other. Data belonging to a single execution belongs in `flowScope`.

### Trusting Request Parameters

A `customerId` or `price` parameter in the URL does not prove the user owns that customer or is eligible for that price. Load data from a trusted source and check permissions in the service layer.

### Accessing Native APIs in Too Many Places

If every action casts the native request to pull data, the flow becomes tightly bound to the Servlet container and hard to test. Encapsulate integration inside an adapter or service, extracting only required values.

### Logging the Entire Context for Debugging

A context can hold parameters, session attributes, execution keys, and business data. Never serialize the entire context or dump it into logs. Log only non-sensitive fields such as flow ID, state ID, event ID, and correlation ID.

## 10. Testing the Contexts

Tests should verify that actions read from the right data source, honor lifecycles, and avoid leaking across executions. Do not only test that expressions succeed; test missing data, wrong types, and changing session state.

| Scenario | What to Verify |
|---|---|
| Request with valid event | `flowRequestContext` provides expected event and state |
| Request with validation error | Message context retains errors to display; flow stays in the right view state |
| Flow with active subflow | Execution context identifies the right active session and current flow/state |
| Two executions in the same HTTP session | `flowScope` data does not mix between executions |
| Missing or malformed request parameter | Action uses default or returns error per contract |
| Missing or wrong-type session attribute | Action handles safely without unexpected exceptions |
| Expired session | Does not rely on stale session data; flow handles expiration per policy |
| Native request unavailable in test | Adapter can be mocked or tested via an appropriate abstraction |

You can use Spring Web Flow's test support to launch flows and send events, then assert states and scopes. For Java actions, unit tests can mock `RequestContext`, `ExternalContext`, or dependent services. When testing session and request maps, create independent maps per execution to catch unintended data sharing bugs.

Example assertions to verify (pseudocode):

```java
// Request with source=partner: value is saved in flow scope.
assertThat(flow.currentState()).isEqualTo("enterRegistrationDetails");
assertThat(flow.flowScope().get("registrationSource"))
        .isEqualTo("partner");

// Second execution must not receive flow scope data from the first execution.
assertThat(secondFlow.flowScope().contains("registrationSource"))
        .isFalse();
```

`flow.currentState()` and `flow.flowScope()` are illustrative pseudocode for the testing API; use the test support API matching your project's version. Alongside flow tests, include service tests to guarantee authorization and validation run even if an action is invoked via another path.

## 11. Checklist for Choosing the Right Context

Before writing an expression or action, ask yourself:

1. Do I need data from the current request, execution metadata, or web environment data?
2. Can this data survive across multiple requests? If so, which scope matches that lifecycle?
3. Does the data originate from the client, the application, or the container? What trust level and validation are required?
4. Does the action need the entire `RequestContext` or just a few simple values?
5. Can I use Spring Web Flow's abstraction instead of native Servlet APIs?
6. Might this data be shared across multiple tabs or flow executions in the same session?
7. Am I logging or retaining context references past the request lifecycle?
8. Do tests cover missing data, expired sessions, subflows, and concurrent executions?

Choosing contexts by responsibility keeps expressions clear and prevents accidentally turning sessions or execution metadata into business data stores.

## Conclusion

`flowRequestContext` represents the request currently being processed and grants access to events, states, scopes, message context, and related contexts. `flowExecutionContext` describes the flow execution, allowing inspection of the definition, execution key, and active flow session. `externalContext` abstracts the outer environment such as request parameters, request/session/application maps, and native web objects.

Use the request context to handle work for the current request, the execution context to observe and coordinate execution state, and the external context to read the web environment in a controlled manner. Store data in scopes with matching lifecycles, validate all client input, and limit native API access. These boundaries help flows integrate cleanly with Spring MVC while staying easy to test, maintain, and recover when requests or sessions fail.
