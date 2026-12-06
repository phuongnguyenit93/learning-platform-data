# Opening multiple independent flows in the same HTTP session

A user can open two browser tabs, navigate both to a multi-step registration form, and enter **two different sets of data**. Both tabs typically share the login cookie and the same **HTTP session**. However, they do not necessarily share the same **flow execution**. If an application conflates these two concepts, data from the first tab can appear in the second tab, or confirming one form can accidentally submit the wrong draft.

This lesson belongs to the **Browser History** chapter of the **SPRING_WEB_FLOW** module. Spring Web Flow models multi-step journeys with **states, events, transitions, and subflows**, manages data through scopes, integrates with Spring MVC for **form binding and validation**, and supports handling cases where a session or execution is no longer valid. Here we focus on designing and testing **multiple independent flow executions in the same HTTP session**, along with the consequences when users open new tabs, duplicate tabs, use Back/Refresh, or send near-concurrent requests.

## 1. Scenario: two appointment-booking tabs in one login session

Suppose a staff member is creating two appointment requests:

- **Tab A:** booking for customer An, email `an@example.test`.
- **Tab B:** booking for customer Binh, email `binh@example.test`.

Both tabs access the `appointment` flow, logged in under the same account, and may be at different steps. We want:

1. Tab A and Tab B to have **separate flow executions**.
2. Editing `draft.email` in Tab A **does not alter** `draft.email` in Tab B.
3. Each tab resumes its corresponding execution when clicking `next`, `back`, or `confirm`.
4. The system does not save duplicates when the user confirms multiple times.
5. If an execution expires, the application has a way to explain the error and recover in a controlled manner.

```mermaid
flowchart TD
    S["HTTP session S\nlogged in with same account"] --> A["Tab A"]
    S --> B["Tab B"]
    A --> EA["Execution A\nflow ID: appointment"]
    B --> EB["Execution B\nflow ID: appointment"]
    EA --> DA["flowScope.draft\nemail=an@example.test"]
    EB --> DB["flowScope.draft\nemail=binh@example.test"]
    EA --> SA["State: review"]
    EB --> SB["State: contact"]
```

**Point to remember:** same HTTP session **does not mean** same flow execution. Whether two tabs keep data isolated depends on how the flow is launched, the execution continuation URL, repository configuration, and where the application stores the draft.

## 2. Distinguishing identifier and state layers

| Concept | Example | Purpose | Can it be the same between two tabs? |
|---|---|---|---|
| HTTP session | Session cookie `JSESSIONID` | Associates HTTP requests with the user's web session | **Yes**, for two tabs in the same browser/profile |
| Flow definition ID | `appointment` | Selects the registered flow blueprint | **Yes** |
| Flow execution | Run A, Run B | Maintains the state and data of a journey | **No**, if two new executions are truly opened |
| Execution key | Dedicated key issued by SWF | Locates an execution/snapshot to resume | Must use each request's exact key |
| State ID | `contact`, `review` | Current screen/state in the flow | **May be** the same or different |
| Event ID | `next`, `back` | Requests a transition | **May be** the same |
| Conversation | Context of a top-level journey | Scope shared with subflows in the same journey | Isolated between independent journeys under standard SWF model |

Example of two continuation URLs issued for the same flow:

```text
/appointment?execution=<key-A>
/appointment?execution=<key-B>
```

This is only **illustrative**; actual keys are opaque data, and their format and parameter placement depend on `FlowUrlHandler`/execution repository. Do not hardcode values such as `e1s1` and do not take Tab A's key to POST from Tab B.

A system may issue a **new snapshot key** after a transition or manage execution history differently depending on the repository. Therefore, neither tests nor JavaScript should infer keys by incrementing numbers or editing characters. **Each tab must read its continuation URL from that tab's own most recent appropriate response.**

### A flow execution differs from a step within a flow

Tab A transitioning from `contact` to `review` can still be in **the same execution A**. There is no reason to create a new execution for each state. Conversely, if the user clicks "Create new appointment" and opens a **flow entry URL without carrying an old execution key**, the application can create a new execution B according to the configuration's launch rules.

## 3. Scopes determine which data is shared

Distinguish **data storage scope** from variable names and Java object types. Spring Web Flow provides these familiar scopes:

| Scope | Typical lifecycle | Shared between independent executions A and B? | Used for |
|---|---|---|---|
| `requestScope` | A single flow-processing request | No | Temporary values for the current request |
| `flashScope` | Responses across a short navigation span per SWF mechanism | Not by default | Short-lived messages/results |
| `viewScope` | One view-state within one execution | No | Data serving a single screen |
| `flowScope` | One run of the corresponding flow | **No**, if two separate executions | Drafts, selections across steps |
| `conversationScope` | Top-level conversation and related subflows | **No**, between two independent top-level conversations | Information shared across a flow/subflow tree |
| `sessionScope` | HTTP session | **Yes** | General session info, not per-tab drafts |

Diagram:

```text
HTTP session S
├── sessionScope: userPreferences, localeHint, ...
├── Top-level conversation A
│   ├── flowScope of appointment A
│   │   └── draft A
│   └── subflow (if any)
│       └── subflow's own flowScope
└── Top-level conversation B
    ├── flowScope of appointment B
    │   └── draft B
    └── subflow (if any)
        └── subflow's own flowScope
```

In a standard SWF configuration, a top-level journey's `conversationScope` is visible to **subflows belonging to that same conversation**. It is not a global data store for every flow in the same HTTP session. Conversely, `sessionScope` is visible across multiple executions in the same HTTP session; overwriting a shared key here easily causes multi-tab bugs.

### A quick test for choosing a scope

Ask: **"Is this value specific to a single appointment draft?"**

- If **yes**, choose `flowScope` or conversation-level storage matching the running flow/subflow tree.
- If it is a shared value like a user's UI preference for the session, `sessionScope` may be reasonable.
- If the value must survive timeouts or work across multiple devices, you need durable storage with authorization; do not treat `sessionScope` as a database.
- If it is state specific to a single view, consider `viewScope`; do not put the entire business draft there and expect it to survive across all steps.

**Do not use `sessionScope.draft` per tab** simply because the user is logged in under the same session.

## 4. An XML flow creating a separate draft on launch

Suppose the application registers a flow with ID `appointment`. Simple definition:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft"
         class="com.example.appointment.AppointmentDraft"/>

    <view-state id="contact"
                view="appointment/contact"
                model="draft">
        <binder>
            <binding property="customerName" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review"
                view="appointment/review"
                model="draft">
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="confirm" to="persist"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="persist">
        <evaluate expression="appointmentService.save(draft)"
                  result="flowScope.appointmentId"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed"
               view="appointment/completed"/>
    <end-state id="cancelled"
               view="appointment/cancelled"/>
</flow>
```

`<var name="draft" .../>` declares a flow variable; when **a new execution** starts, the model is initialized in that flow's scope. Starting execution B does not mean "resuming" A's draft variable. Transitioning from `contact` to `review` in A also does not mean creating a new draft on every render.

JavaBean model:

```java
package com.example.appointment;

import java.io.Serializable;

public class AppointmentDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String customerName;
    private String email;

    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) {
        this.email = email;
    }
}
```

`Serializable` helps maintain compatibility with serialization-based snapshot/session storage configurations, though by itself it does not replace data lifecycle design. If a draft holds non-serializable resources, huge objects, or deeply nested entities, the execution repository may struggle to save/restore it; keep drafts as compact DTOs, and re-fetch and verify sensitive business data in the service when needed.

### Conditions for the example to work properly

The XML only illustrates creating a draft and navigating. A real project also needs:

- Flow registry, executor, and Spring MVC handler mapping/adapter.
- View templates for `contact`, `review`, and end pages.
- An `appointmentService` bean with an appropriate `save` method.
- View-state validation to prevent invalid data from advancing.
- Exception/business-outcome handling when saving fails; an exception **does not automatically** become a `failure` event.

It is the **fresh launch** behavior at the entry URL—not merely the presence of `<var>`—that determines whether two tabs have two separate executions.

## 5. How to open a new execution vs. resume an old execution

The two actions must use URLs with different meanings.

### 5.1. Opening a new flow from the entry URL

In the example, the application exposes the entry point:

```http
GET /appointment
```

If the application's URL handler interprets `/appointment` as flow ID `appointment` and the request **carries no execution key to resume**, it normally launches a new execution. Opening the same entry URL in Tab B while keeping the same HTTP session will create a new journey, provided repository configuration allows it and no custom controller redirects into an old execution.

A JSP link that launches a new journey might look like:

```jsp
<a href="${pageContext.request.contextPath}/appointment"
   target="_blank"
   rel="noopener">
    Open a new appointment
</a>
```

This example assumes `DispatcherServlet` is mapped so `/appointment` is the actual entry URL; when the application uses a servlet prefix or custom `FlowUrlHandler`, build the URL per that configuration. `target="_blank"` is just a UI choice; **it does not create a separate execution if the href already contains an old execution key**.

### 5.2. Resuming the current execution with the URL issued by SWF

Tab A's form must post back to A's own continuation URL:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="draft">

    <label for="customerName">Customer name</label>
    <form:input id="customerName" path="customerName"/>
    <form:errors path="customerName" cssClass="field-error"/>

    <label for="email">Email</label>
    <form:input id="email" path="email"/>
    <form:errors path="email" cssClass="field-error"/>

    <button type="submit" name="_eventId_next">
        Continue
    </button>
</form:form>
```

Similarly, Tab B uses the `flowExecutionUrl` rendered **for B**. The URL and event parameter mechanism depends on SWF/Spring MVC configuration; the example uses the `_eventId_next` convention. If Spring Security enables CSRF, the form needs a token in the manner provided by the framework.

```mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant MVC as Spring MVC
    participant SWF as FlowExecutor
    participant S as HTTP session S

    A->>MVC: GET /appointment
    MVC->>SWF: Launch appointment flow
    SWF->>S: Store execution A per repository
    SWF-->>A: Contact + continuation URL A

    B->>MVC: GET /appointment (same cookie)
    MVC->>SWF: Launch appointment flow
    SWF->>S: Store execution B per repository
    SWF-->>B: Contact + continuation URL B

    A->>MVC: POST URL A + next + email An
    MVC->>SWF: Resume execution A
    SWF-->>A: Review data A

    B->>MVC: POST URL B + next + email Binh
    MVC->>SWF: Resume execution B
    SWF-->>B: Review data B
```

**Do not use Tab A's continuation URL as an "Open new flow" href.** When duplicating a tab or copying an address containing an execution key, both tabs may reference **one execution or snapshots of the same journey**, even though they look like two separate tabs.

## 6. Opening a new tab vs. duplicating a tab

This is an important distinction for browser history.

| Action | URL information used | Behavior that can occur |
|---|---|---|
| Open entry URL `/appointment` a second time | No key being resumed | Launches a new execution if configuration permits |
| Duplicate a tab containing `?execution=...` | Carries existing key | Both tabs may point to the same execution/snapshot |
| Open a "Continue draft" link | May contain a key or draft ID | Must clearly define resume semantics |
| Click Back in one tab | May return to a prior URL/snapshot | Depends on repository and history strategy |
| Refresh the review page | May repeat render or redirect | Must not assume re-running business logic is safe |

**A tab is not a server-side storage boundary.** SWF has no built-in way to know whether a request came from "Tab A" or "Tab B"; it identifies executions based on the URL/key, repository, session, and corresponding context data.

An implementation that wants to ensure each tab is an independent journey must **create a new execution from the entry URL** and preserve the exact key for each run. If the product has a "Clone record" button, that is a **business operation to create a new draft**: copy allowed fields into a new draft/execution via an explicit mechanism, rather than blindly duplicating an execution key.

## 7. Common anti-pattern: a shared draft in sessionScope

Suppose flows A and B both place their draft into the same HTTP session key:

```xml
<!-- ANTI-PATTERN example: two executions writing to the same key -->
<on-start>
    <set name="sessionScope.appointmentDraft"
         value="flowScope.draft"/>
</on-start>
```

Within the same session, when B starts it can **overwrite the `appointmentDraft` reference** pointing to A with B's draft. The consequence becomes even harder to spot if a later action reads:

```text
sessionScope.appointmentDraft.email
```

instead of the `draft` object residing in the current execution.

The right approach is usually:

```xml
<var name="draft" class="com.example.appointment.AppointmentDraft"/>
```

And services/actions only receive the model belonging to the running execution:

```xml
<evaluate expression="appointmentService.save(draft)"
          result="flowScope.appointmentId"/>
```

If you genuinely need to save a **durable** draft, the service can store the draft by a **unique draft ID** with owner and access permission info. Each execution holds its own draft ID; the session is only used for login context or general preferences.

### A singleton service is also not the place to hold a draft

A similar bug occurs when a singleton bean holds mutable fields:

```java
// Anti-pattern: do not store a user's draft inside a singleton service.
@Service
public class AppointmentService {
    private AppointmentDraft currentDraft;
}
```

A singleton bean can be called across many requests, many tabs, and many different users. Data like `currentDraft` is easily overwritten, creating business logic errors and data exposure risks. Services should receive drafts/IDs via parameters and only persist data via a mechanism with clear keys, owners, transactions, and permission checks.

## 8. Which types of data should and should not be shared between two executions

Not all data in the session needs to be separated. For example:

**Can be shared**, depending on security design:

- Login identity/session managed by Spring Security.
- Shared UI preferences for the user.
- Current locale if application policy keeps it at the session level.
- Operational flags that do not hold per-tab drafts.

**Should not be placed under a shared session key:**

- `currentAppointmentDraft` if users can open multiple records.
- `selectedCustomerId` if each flow picks a different customer.
- `currentReviewStep` or `lastValidationErrors` of a specific flow.
- `currentSubflowResult` if multiple parent flows call the subflow together.
- An idempotency value for a save operation if multiple executions will confirm independently.

If using a cache or an external draft table outside SWF, you can key it by a dedicated identifier per draft/execution and owner. However, **do not treat the execution key as authentication** or the sole secret protecting data. The service still needs to verify the current user's permissions.

## 9. Back, Forward, and Refresh when multiple flows are active

Browser history is the history of **URLs and documents per tab**, whereas SWF is a **server-side state machine**. These two histories must be integrated intentionally.

### 9.1. Back in Tab A is not Tab B's back event

Flow A may have the transition:

```xml
<transition on="back" to="contact"
            bind="false" validate="false"/>
```

Form A's `back` event runs inside execution A. Flow B is unaffected if B is using a separate execution.

Meanwhile, the **browser's Back button** may return to a previous URL or an earlier execution snapshot; the result depends on the repository and redirect/history strategy. You cannot assume the browser's Back button is always equivalent to the `back` event in XML. Both must be tested.

### 9.2. Snapshot history is not immutable data

In some SWF configurations, resuming an execution with an old snapshot key can restore a prior state; in other configurations, the old key may no longer be valid. The repository, snapshot limit, session, and redirect mode affect the outcome.

Never assert:

- "Clicking Back always works."
- "Using an old execution key is always rejected."
- "Flow B cannot be affected by A's Back" **if the two tabs are actually sharing the same execution key**.

First prove A and B are launched independently; then test the application's actual history policy.

### 9.3. Refresh after Confirm and post/redirect/get

If the confirmation page receives a POST that persists data, a user Refresh may resend the request depending on navigation style. SWF has redirect/render mechanisms to mitigate risk, but **you should not use redirects as the sole duplicate-save prevention**.

You must handle:

1. Identifying a business write request with an appropriate idempotency key or unique constraint.
2. Having the service verify status and transactions before creating a record.
3. Ensuring the result page does not require re-POSTing to view details.
4. Returning a controlled response when a request is repeated or a snapshot is stale.

**Two independent executions** can still target the same business resource, such as booking the same time slot. Separating drafts with `flowScope` does not replace transaction locks and conflict checks in the database.

## 10. Subflows and conversationScope in multi-tab scenarios

A top-level flow can invoke an address-verification subflow:

```xml
<subflow-state id="verifyAddress"
               subflow="address-verification">
    <input name="address"
           value="draft.address"/>
    <transition on="verified" to="review">
        <set name="draft.address"
             value="currentEvent.attributes.verifiedAddress"/>
    </transition>
</subflow-state>
```

Here the parent flow **passes input** via `<input>` and **receives the result** from the `verified` event via `currentEvent.attributes.verifiedAddress`. The child flow must declare the corresponding input and emit the result from its end-state, such as `<end-state id="verified"><output name="verifiedAddress" value="flowScope.verifiedAddress"/></end-state>`. This pattern assumes the child flow actually provides the `verifiedAddress` attribute; variable names, model structure, and schemas must match your SWF version and project input/output contract.

To understand isolation, consider:

```text
HTTP session S
├── Conversation A / appointment A
│   ├── flowScope of appointment A
│   ├── conversationScope A
│   └── subflow address-verification A
└── Conversation B / appointment B
    ├── flowScope of appointment B
    ├── conversationScope B
    └── subflow address-verification B
```

A subflow belonging to A can share A's `conversationScope` by SWF design, without sharing B's `conversationScope`. Conversely, a singleton bean or a shared `sessionScope.address` key can still create unintended conflicts.

**Key point:** do not use `sessionScope` as a workaround to pass data between parent and child flows. Define explicit input/output contracts and test across two independent executions.

## 11. Multiple executions can consume session resources

Separating executions does not mean an application can store unlimited drafts in a single HTTP session.

Depending on the execution repository type, flow conversation manager, and configuration:

- Each execution/snapshot can consume server-side memory.
- There may be a limit on active executions or conversations.
- There may be a limit on historical snapshots retained.
- Session timeout or eviction can render old execution keys unusable.
- When a flow ends, associated resources may be released per lifecycle/repository.

**Do not assert a default maximum number** without checking the SWF version and actual configuration. Properties controlling limits and storage strategies can differ by version or implementation. Setting limits too high risks growing session size; setting them too low can cause users opening just a few tabs to hit expiration errors.

### Multi-node application deployments

If the backend is deployed across multiple instances, two requests in the same HTTP session may hit different nodes. Check sticky-session or session sharing/replication strategies compatible with the repository in use. Keeping the same cookie does not guarantee node B can read an execution saved by node A.

When using distributed sessions, pay attention to draft serializability, session distribution, concurrent updates, and compatibility across deployments. Testing only a single local node will not prove a flow can resume reliably under load balancing.

## 12. Near-concurrent requests from the same execution and from two executions

There are two distinct cases:

1. **Two independent executions:** A and B have separate drafts; however, they can compete for the same booking slot or the same business record.
2. **Two requests to one execution:** the user clicks Next twice, duplicates a tab, or a script sends duplicate requests; both requests may reference the same execution/snapshot.

In the second case, the repository/engine may apply locking/synchronization when resuming an execution depending on implementation, yet the application must still handle repeated requests, exceptions, stale execution keys, and side effects. Do not build concurrency assumptions solely on "SWF will surely lock everything for me."

For business persistence:

```java
@Service
public class AppointmentService {

    public Long save(AppointmentDraft draft, String requestId) {
        // Verify identity/business conditions, then process
        // requestId per the system's idempotency mechanism.
        // Requires appropriate persistence transactions and constraints.
        throw new UnsupportedOperationException(
            "Service contract example; must be implemented in project."
        );
    }
}
```

The snippet above only describes **the contract**: each write request can carry a server-managed `requestId` to prevent duplicates. Do not use this stub as a production service. The XML flow in section 4 illustrates `save(draft)`; when applying idempotency, update the service signature and flow action **consistently**.

If two executions A and B book the same time slot, the database must have appropriate constraints/conflict resolution. Scope separation solves "draft data not mixing together"; it does not automatically solve "whether the same resource can be booked twice."

## 13. Testing two independent flows in the same HTTP session

A **flow execution test** can verify each execution creates a separate draft. However, the most serious bugs usually appear at the HTTP layer when tabs accidentally share a URL or session attribute. Therefore, add **HTTP integration tests** with Spring MVC/SWF genuinely configured.

### 13.1. Scenario to prove

| Step | Action | Expectation |
|---|---|---|
| 1 | Create HTTP session S; GET flow entry URL | Produces execution A |
| 2 | GET the same entry URL, using **the same S** | Produces a new, independent execution B |
| 3 | Submit A's `next` with email An | A's review displays An |
| 4 | Submit B's `next` with email Binh | B's review displays Binh |
| 5 | Go back in A, edit name | Only draft A changes |
| 6 | Check B | Draft B still keeps Binh |
| 7 | Confirm A then continue B | B is not automatically terminated because of A |
| 8 | Refresh/Back in each tab | Behavior matches snapshot/history policy |

In particular, step 2 must use **the same session S**. Two requests using two different `MockHttpSession` instances do not prove parallel execution within the same session.

### 13.2. HTTP test pseudocode

You can use `MockMvc` with `@SpringBootTest` and `@AutoConfigureMockMvc` when the project loads full SWF, MVC, view, and security beans. In traditional Spring MVC applications, use the equivalent web application context. Below is **pseudocode illustrating the test contract**, not a Java class runnable out of the box without building helpers:

```java
@Test
void twoFreshLaunchesInSameSessionKeepDraftsSeparate() {
    MockHttpSession sharedSession = new MockHttpSession();

    // launchFreshFlow performs a GET to the entry URL WITHOUT an execution key.
    // It follows redirects if any and reads the continuation URL from the real view.
    FlowPage a0 = launchFreshFlow(
        "/appointment", sharedSession
    );
    FlowPage b0 = launchFreshFlow(
        "/appointment", sharedSession
    );

    // These are two separate executions, not just two windows.
    assertThat(a0.executionKey())
        .isNotEqualTo(b0.executionKey());

    FlowPage a1 = submit(
        a0.actionUrl(),
        sharedSession,
        "_eventId_next",
        Map.of(
            "customerName", "An",
            "email", "an@example.test"
        )
    );

    FlowPage b1 = submit(
        b0.actionUrl(),
        sharedSession,
        "_eventId_next",
        Map.of(
            "customerName", "Binh",
            "email", "binh@example.test"
        )
    );

    assertThat(a1.body()).contains("an@example.test");
    assertThat(a1.body()).doesNotContain("binh@example.test");

    assertThat(b1.body()).contains("binh@example.test");
    assertThat(b1.body()).doesNotContain("an@example.test");
}
```

`FlowPage`, `launchFreshFlow`, and `submit` are **project-built test helpers** that must handle GET/POST, redirects, parsing form actions, sessions, CSRF tokens, and extracting execution keys per the actual renderer. Some configurations place the execution key in a query string, others use different URL schemes; assertions should follow the active `FlowUrlHandler` contract.

If using JSPs, remember `MockMvc` may only simulate forwarding to a JSP **without rendering the JSP to HTML**. When you want to extract form actions and inspect final HTML, you need a suitable integrated servlet environment or a renderer capable of rendering directly in tests.

### 13.3. Additional tests to have

- **Same flow, two different sessions:** data is isolated and not leaked to another account.
- **Same session, two different flow IDs:** e.g. `appointment` and `registration`, without overwriting drafts.
- **Same session, two executions of the same ID:** the core scenario of this lesson.
- **Duplicated tab using the same key:** verify the system follows snapshot/stale-execution policy rather than pretending these are two new flows.
- **A ends, B stays open:** B's state continues if the repository/session still supports it.
- **A times out or gets evicted:** controlled response, without silently routing requests to B.
- **One tab logs out:** the shared session may lose authentication or be invalidated; all tabs must handle this properly.
- **Two near-concurrent POSTs:** do not create duplicate data; handle business conflicts.
- **Proxy/multi-node:** if production deployment requires it, test execution restoration across different nodes.

## 14. Common bugs encountered in real testing

### 14.1. Tab B always shows A's data

**Likely cause:** B was opened by copying a URL with `execution=<key-A>`, or an action/view reads a shared `sessionScope.draft`, or a singleton holds the draft.

**Check:** compare execution keys, how the entry URL is opened, the scope holding the draft, and service calls. If B has the same key as A, they are not yet two independent executions.

### 14.2. Clicking Next in B modifies A

**Likely cause:** B's form uses A's action URL; frontend code stores a continuation URL in a global variable; a template/cache reused the wrong URL.

**Check:** in the Network tab, inspect **B's actual request URL** and the form action rendered in B. Do not share a single execution URL variable across the entire session.

### 14.3. Two tabs have different keys yet still mix data

**Likely cause:** the problem is no longer in the URL but in shared data: `sessionScope`, a mutable singleton field, a cache not keyed by draft ID, or a database record fetched by a shared key.

**Check:** find all places reading/writing the draft outside `flowScope`, then check what they key the data by. Do not conclude "SWF broke isolation" merely because the keys differ.

### 14.4. New tab opens fine, but old tab expires

**Likely cause:** the repository caps active executions/snapshots, session timeout, or cleanup policy; or an old request carries a stale execution key.

**Check:** actual limit configuration, execution lifecycle, sessions, and controlled logs. Do not raise the execution limit indefinitely just to mask the issue.

### 14.5. Fails only in production, works locally

**Likely cause:** load balancing, session distribution, sticky sessions, serialization, proxy rewrites, or multiple application versions running simultaneously.

**Check:** session routing, backend health, execution storage mechanism, URLs, and query strings. Do not log full cookies or user keys into public logs.

### 14.6. A confirmed, yet B also saved A's data

**Likely cause:** the service layer uses a shared `currentDraft`, the confirmation API lacks a draft ID, or the request reused the same write key.

**Check:** actual inputs to the service, idempotency key, owner, and transaction. You must fix business identification and permission checks, not just UI buttons.

## 15. Practice: building two order forms in the same session

Build an `order-wizard` flow with three steps:

```mermaid
stateDiagram-v2
    [*] --> customer
    customer --> items: next
    items --> customer: back
    items --> review: next
    review --> items: back
    review --> submitted: confirm
    submitted --> [*]
```

Each execution holds:

```java
public class OrderDraft implements java.io.Serializable {
    private String customerEmail;
    private Integer quantity;
    private String productCode;
    // Getters/setters and serialVersionUID...
}
```

**Practice requirements:**

1. Create `<var name="draft" .../>` at flow level; do not put the entire draft into a shared `sessionScope` key.
2. Create a "New order" link pointing to **the entry URL without carrying an old execution key**.
3. Open **two flow executions** from the same session; in A enter `customerEmail=a@example.test`, in B enter `customerEmail=b@example.test`.
4. Click Next/Back alternately in both tabs; ensure drafts are not overwritten.
5. Intentionally open a copy of Tab A using the same URL with key, and compare with opening a new flow.
6. Try replacing B's action URL with A's key in a test environment; note why this is a risk and verify the application's security/validation mechanisms.
7. Add an address-confirmation subflow; verify data belongs only to the corresponding conversation.
8. Confirm each flow and verify the service writes the exact draft without duplicates.
9. Use the test environment's session timeout/repository limits to observe how invalid executions are handled.
10. Write an HTTP integration test following the A/B scenario; do not rely solely on tests using two separate independent sessions.

**Self-check questions:**

**1. Must two tabs sharing a session cookie share the same flow execution?** No. One HTTP session can contain multiple independent flow executions.

**2. Are two tabs using the same `flow ID` considered a single execution?** No. Flow ID is the definition; an execution is identified by its key/actual storage context.

**3. If Tab B is created by copying the URL `?execution=<key-A>`, does it automatically create a new execution?** You cannot assume so. This URL usually asks to resume the referenced execution/snapshot.

**4. Should per-tab drafts be placed in `sessionScope` or `flowScope`?** Usually in `flowScope` of the corresponding execution.

**5. Is `conversationScope` shared across all flows in the same HTTP session?** No. It is scoped to the conversation of one top-level journey and its related subflows, not the global session.

**6. Why is a test using two different `MockHttpSession` instances insufficient for this lesson?** Because it does not test **two executions sharing one HTTP session**, where shared session-attribute bugs easily occur.

**7. Why is separating flowScope not enough to prevent double-booking a single slot?** Because that is contention over a business resource; the service and database must check transactions/conflicts.

## 16. Checklist before shipping multi-tab support

- [ ] "Open new" links use the flow launch URL, not an old execution URL.
- [ ] Each new tab genuinely gets its own execution if the product requires independence.
- [ ] Each form uses the continuation URL rendered for its own execution.
- [ ] `flowScope` or the right execution's conversation holds separate drafts.
- [ ] No `sessionScope.currentDraft` is unintentionally shared.
- [ ] No mutable singleton field stores state belonging to a single form/user.
- [ ] Subflows exchange data via explicit input/output contracts.
- [ ] Back/Forward/Refresh are tested against the snapshot/history policy.
- [ ] Session timeouts, execution limits, and old-key handling display clear messages.
- [ ] Session memory and multi-node distribution mechanisms are accounted for if applicable.
- [ ] Services enforce permissions, business integrity, transactions, and idempotency.
- [ ] HTTP tests exist covering **same session, two executions, different data**.
- [ ] Tests exist for duplicated tabs using the same execution key and near-concurrent requests.
- [ ] Execution keys, cookies, and sensitive data are not exposed in public logs.

**Key takeaway:** An HTTP session is the browser's shared context, whereas **each flow launch is a stateful journey of its own**. To keep two tabs independent, you must **launch two genuine executions**, hold drafts in the appropriate scope, and use **each tab's own execution URL**. Browser Back, snapshot history, session timeouts, and repeated requests still require separate testing; isolating flow executions only solves journey isolation, not security or transaction consistency.
