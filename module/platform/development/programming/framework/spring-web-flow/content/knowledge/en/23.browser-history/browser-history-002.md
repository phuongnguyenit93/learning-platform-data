# Refresh at a view-state and the impact of redirect policies in Spring Web Flow

In a multi-step checkout workflow, the user enters contact information, moves to the review page, and then clicks **Refresh (F5)**. Is the page reinitialized? Does the browser resubmit the form? If the user just clicked **Confirm**, does Refresh create an additional order? To answer accurately, you need to examine **view-state**, **flow execution key**, HTTP method, browser history, and Spring Web Flow's **redirect policy** together.

This lesson belongs to the **Browser History** chapter of the `SPRING_WEB_FLOW` module. Web Flow manages multi-step journeys through states, events, transitions, and subflows in Spring MVC integration. Meanwhile, the browser manages URLs, history, and page reloads. These two lifecycles intersect at HTTP request/response; how Web Flow redirects determines which request the browser repeats when the user clicks Refresh.

After this lesson, you will be able to:

- Distinguish **Refresh**, **launch execution**, **resume execution**, and **transition**.
- Explain the **Post/Redirect/Get (PRG)** pattern and why it limits POST resubmissions.
- Analyze the impact of redirects on URLs, validation messages, Back/Forward history, and view-states.
- Place logic in the right places across `on-start`, `on-entry`, `on-render`, and transition actions.
- Handle Refresh after confirmation, expired keys, two tabs, and duplicate requests with appropriate business checks.
- Test using the browser's Network panel and tests at the Web Flow, MVC, and service layers.

## 1. Refresh is an HTTP request, not a flow event

Once a flow has entered a `view-state`, Web Flow typically **pauses execution** to wait for user interaction. An event such as `next`, `back`, `cancel`, or `confirm` can cause execution to resume and execute a transition. **Refresh does not automatically emit any business event**; it asks the browser to reload the currently displayed resource.

| Concept | Nature | Example |
| --- | --- | --- |
| Refresh/Reload | The browser reloads a history entry using the request appropriate for the current page | F5 on the `review` page |
| Launch | Starts a new run of a flow definition | Opening `/checkout?cartId=42` |
| Resume | Restores an execution by key and continues processing the request | POST with `execution` and `_eventId_next` |
| Transition | Rule for changing state upon receiving an event/condition | `contact → review` |
| Redirect | Server returns a response instructing the browser to make a request to another URL | POST → redirect → GET |

To determine the impact of Refresh, ask: Is the URL in the address bar a **launch** URL or an **execution** URL? Was the current page returned from a GET or rendered directly from a POST? Did the last response redirect? Is the key/snapshot in the URL still valid?

A typical execution URL looks like:

```http
GET /checkout?execution=e1s1
```

`e1s1` is an **illustrative value**, not an invariant format. The parameter name, how the execution key is generated, and snapshot restoration capability depend on the URL handler and execution repository. Do not manually construct, edit, or reuse keys based on assumptions about their format.

## 2. How does a POST directly returning HTML differ from POST/Redirect/Get?

Suppose the user is in the `contact` state, enters the recipient, and clicks **Continue**:

```http
POST /checkout?execution=e1s1
Content-Type: application/x-www-form-urlencoded

_eventId=next&recipient=Lan
```

If the server processes the transition and returns the **HTML of the review page directly in the POST response**, Refresh may cause the browser to ask whether to resubmit the form data. When the user agrees, the browser replays the old POST request. Since the state, key, or data has changed, the result can be an invalid transition, an old snapshot, an error, or the business action being called again.

With **Post/Redirect/Get (PRG)**, after the POST is processed and the flow pauses at a view-state, the server returns a redirect to the URL displaying the execution. The browser GETs that URL and treats the GET as the request for the open page; a subsequent F5 primarily reloads the GET:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as FlowHandlerAdapter
    participant F as Flow execution
    U->>B: Click Continue
    B->>A: POST execution URL + _eventId=next
    A->>F: Resume, bind/validate, transition
    F-->>A: Pause at view-state review
    A-->>B: 302/303 Redirect to new execution URL
    B->>A: GET execution URL after redirect
    A-->>B: 200 HTML review
    U->>B: Refresh
    B->>A: GET current URL again
    A-->>B: Appropriate HTML view
```

Here `302/303` illustrates common redirect status codes; it does not guarantee a specific code for every version/configuration. When testing, observe whether the browser **actually sends a GET after the redirect**.

### Comparing the two request sequences

```text
Without redirect:
  POST /checkout?execution=...  _eventId=next
  200 HTML review
  F5 → browser may prompt to resubmit POST

With PRG:
  POST /checkout?execution=...  _eventId=next
  302/303 Location: /checkout?execution=...
  GET /checkout?execution=...
  200 HTML review
  F5 → GET /checkout?execution=...
```

**PRG only reduces the browser replaying a POST on Refresh after a successful navigation.** It does not strictly prevent double-clicking a button, two concurrent POSTs, or a client intentionally resending a request. Actions such as placing an order or charging payment require idempotency and transactions in the service.

## 3. Common Refresh scenarios

| State before Refresh | Request or behavior that may occur | What to check |
| --- | --- | --- |
| Browser is at launch URL `/checkout?cartId=42` | A new GET may launch another execution | Does `on-start` run again, and does newly created data duplicate? |
| Browser is at a GET URL containing a valid execution key | GET to the execution URL | Web Flow can restore/display the view; no `next` event needed |
| The view page is a direct HTML response from a POST | Browser may ask to resubmit POST | Is binding/event repeated or does it report an error? |
| Browser already went through redirect then GET | Refresh usually reloads GET | Does not automatically resend the previous POST event |
| POST validation failed, staying in the same view-state | Depends on policy: render directly or redirect | Are error messages and form values still preserved? |
| Execution key or snapshot in history has expired | Cannot restore old state | Is there a sensible path to restart or recover draft? |
| Page updated via AJAX/fragment | JavaScript and adapter may use a different processing path | Do not assume PRG/full-page redirect |

Two important conclusions:

1. **Refresh does not mean returning to an old state.** The state machine does not interpret F5 as a `back` event.
2. **Refresh also does not guarantee the view stays completely unchanged.** Render hooks, fresh queries, caches, snapshots, or session expiration can cause the content to differ.

If the user opens the initial launch URL again instead of Refreshing the GET of the execution URL, that may be a **new execution**. Place safe read/initialization logic in `on-start`, avoiding creating an official order just because the URL is opened.

## 4. Illustrative flow: editing information and reviewing an order

The `checkout` flow receives `cartId`, lets the user enter contact info in `contact`, review in `review`, and then emit the `confirm` event to invoke the order-creation service.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="cartId" type="java.lang.Long" required="true" />
    <var name="checkoutForm" class="com.example.checkout.CheckoutForm" />

    <on-start>
        <evaluate expression="checkoutService.requireAccessibleCart(cartId)"
                  result="flowScope.cart" />
    </on-start>

    <view-state id="contact" view="checkout/contact" model="checkoutForm">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="checkout/review">
        <on-entry>
            <evaluate expression="checkoutService.preview(cart.id, checkoutForm)"
                      result="viewScope.preview" />
        </on-entry>
        <transition on="back" to="contact" />
        <transition on="confirm" to="placingOrder" />
    </view-state>

    <action-state id="placingOrder">
        <evaluate expression="checkoutService.placeOrder(cart.id, checkoutForm)" />
        <transition on="success" to="completed" />
        <transition on="rejected" to="review" />
    </action-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" view="checkout/cancelled" />
</flow>
```

`CheckoutForm` and the methods `requireAccessibleCart`, `preview`, and `placeOrder` **are custom-built by the application**. This example needs beans, views, validation, and exception handling added for a production environment. `placeOrder` is designed to return `success`/`rejected` outcomes corresponding to transitions; the service must verify permissions, prices, and cart status at the time of finalization.

The JSP form sends events to the execution URL of the current run:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="recipient">Recipient</label>
    <input id="recipient" name="recipient"
           value="${checkoutForm.recipient}" />
    <button type="submit" name="_eventId_next" value="1">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel" value="1">
        Cancel
    </button>
</form>
```

If using Spring Security, the POST must also send an appropriate CSRF token. Displayed data in the view must be escaped; the example above illustrates events and does not replace safe template rendering.

### Sequence when clicking Continue then Refresh

1. The browser POSTs `_eventId_next=1` and `recipient` to `flowExecutionUrl`.
2. Web Flow restores the execution and binds/validates `checkoutForm` per the `view-state` configuration.
3. If valid, the `next` transition leads to the `review` state; `on-entry` in `review` computes the preview.
4. If the policy applies a redirect after the flow pauses, the server returns a redirect and the browser GETs the `review` page.
5. Refreshing at `review` sends a new GET; it **does not implicitly emit `confirm`** and does not automatically call `placeOrder`.

The URL after redirect may carry an updated execution/snapshot key. Do not assume the key before and after redirect are identical; always use the URL returned by Web Flow.

## 5. Redirect policy at the Spring MVC integration layer

In Spring MVC-integrated Web Flow, `FlowHandlerAdapter` connects requests to `FlowExecutor` and participates in handling redirects to views. In Spring Web Flow 2.x versions that support `redirectOnPause`, you can configure redirecting when an execution pauses, for example:

```xml
<bean id="flowHandlerAdapter"
      class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="redirectOnPause" value="true" />
</bean>
```

This is an example for bean configuration matching the corresponding version's API. You must check the documentation for your **exact Web Flow version** and actual adapter configuration before applying; property names, default values, or handling of certain cases may differ.

Enabling redirect when a flow pauses **does not mean every request will always redirect**. Distinguish:

| Request | What typically needs to be checked |
| --- | --- |
| Launch flow and enter start view-state | Whether the configuration redirects to the execution URL so the browser Refreshes the current run properly |
| Valid POST transitioning to another view-state | Whether PRG is performed so the browser does not Refresh with the old POST |
| POST failing due to binding/validation, staying in same view-state | Whether it renders directly to keep error messages or redirects within the same state |
| Request only re-rendering the current view | Whether a redirect is needed or it is already an appropriate GET |
| AJAX/partial render request | Whether it follows the same policy as full-page flows |

Some configurations support tuning **redirect while remaining in the same view-state** separately from redirecting after transitioning to a new state. When validation fails, rendering the POST response directly can preserve the message context more easily; if redirecting to GET, ensure error messages and user-entered values are properly preserved.

**Practical consequence:** a flow with PRG for successful step transitions can still display a resubmit warning on Refresh **after submitting invalid data**. This is a scenario that must be tested separately; it should not be treated as a bug in the `next` transition if the flow is intentionally staying in the same view-state.

## 6. Do `on-start`, `on-entry`, and `on-render` re-run on Refresh?

Refresh is not a dedicated lifecycle hook of Spring Web Flow. Which hooks run depends on whether the request creates a new flow, enters a new state, or merely re-renders the view.

| Hook or action | When it runs | What to note regarding Refresh |
| --- | --- | --- |
| `<on-start>` | When a new flow session begins | Does not automatically run when resuming an execution; may run if the user Refreshes a launch URL creating a new flow |
| `<on-entry>` | When the flow actually enters a state | Does not implicitly run merely from re-rendering the same view; runs if there is re-entry |
| `<on-render>` | When a view-state is rendered per lifecycle | Can run again across multiple renders, even while remaining in the same state |
| `<transition>` action | When an event selects the corresponding transition | Does not automatically run on a GET refresh; can be invoked again if the POST event is resent |
| Action in `action-state` | When the state machine enters the action-state | Be careful with write operations when events are emitted repeatedly |

For example, if the order preview must refresh every time the `review` view is rendered, you can place a **read-only** action inside `on-render`:

```xml
<view-state id="review" view="checkout/review">
    <on-render>
        <evaluate expression="checkoutService.preview(cart.id, checkoutForm)"
                  result="viewScope.preview" />
    </on-render>
    <transition on="back" to="contact" />
    <transition on="confirm" to="placingOrder" />
</view-state>
```

This is an **alternative** to `on-entry` in the previous example if you want to compute the preview on every render; there is no need to call the same service in both hooks. `preview` must be safe to call repeatedly. If it depends on price/inventory, recheck one final time in the confirmation service.

**Do not place** payment charging, completion email sending, or official order creation inside `on-render`. Refreshes and validation errors can cause a view to render multiple times. Also avoid resetting the form in `on-entry` if users are allowed to go back and edit data: re-entering the state could wipe out what they entered.

### When submitting invalid data

1. User POSTs `_eventId_next` but a required field is missing.
2. Binding or validation blocks moving forward; the execution stays in the `contact` view-state.
3. The system renders errors directly or redirects to the view depending on policy.
4. If the current page is tied directly to a POST, Refresh may ask to resend POST; if via PRG, the browser usually sends GET.

The design must ensure validation errors display properly, entered data remains intact appropriately, and **the database has no business changes yet**. If changing the same-state redirect policy, reverify the mechanism for preserving/displaying messages and form fields, not just the HTTP status.

## 7. Redirects and Back/Forward history

Browser history contains the URL/page entries known to the browser. Web Flow's execution repository stores or restores the states/snapshots permitted by the server. **These two histories are not the same.**

| Action | Deciding component | Guaranteed to execute the `back` event? |
| --- | --- | --- |
| In-app **Back** button sending `_eventId=back` | Web Flow processes state/transition | Yes, if the transition is valid and execution is still active |
| Browser **Back** button | Browser's URL/cache history | No |
| Browser **Forward** button | Browser's URL/cache history | No |
| Refresh on a GET URL | Browser re-GETs or applies cache | No |

For example, a user views `contact → review`, then clicks browser Back. Depending on redirects, cache, and snapshot policy, the browser may display the old `contact` page, restore a snapshot, or send a request to an expired URL. Seeing the old form again **does not guarantee** the server is in the old state along the expected business branch.

Things to account for:

- Old snapshots may be evicted due to memory limits, time-to-live, or history policies.
- An old URL in the browser does not prove the current execution key is still valid.
- The browser may use cache to display an old page without sending a request to the server.
- A POST from an old page may use outdated data/versions.
- Redirects can add/modify entries in history; measure with a real browser.

For payment or data-update workflows, the service must verify permissions, business status, and the latest version upon commit. Limiting execution history helps control backward navigation but **does not replace** data validation and duplicate-operation prevention.

## 8. Refresh after confirmation and the risk of duplicate writes

Suppose the user clicks `confirm` from `review`, the flow enters `placingOrder`, and the service writes the order. Ending the execution does not mean the completion page automatically has a durable GET URL. Refresh outcomes depend on how the application navigates after `end-state`:

- If redirecting to a page that reads committed data, e.g. `GET /orders/123`, Refresh reloads the order status and does not need the finished execution.
- If the final page still relies on the URL of the finished execution, that key may not be restorable on reload.
- If two `confirm` POSTs arrive nearly concurrently before the redirect, PRG alone does not guarantee the service writes only once.

A safe business design:

```mermaid
flowchart TD
    A["POST confirm + execution key"] --> B["Service verifies permissions, current data"]
    B --> C{"Request already recorded?"}
    C -->|Yes| D["Return created order ID"]
    C -->|No| E["Transaction writes order + anti-duplicate lock"]
    E --> D
    D --> F["Redirect to GET /orders/{id}"]
    F --> G["Confirmation page from committed data"]
    G --> H["Refresh → GET /orders/{id}"]
```

This is an illustrative architecture: redirecting to `/orders/{id}` must be configured appropriately by the application and is **not an automatic behavior of every end-state**. The service must have a genuine idempotency mechanism, such as a unique request identifier and a database unique constraint, protecting even concurrent requests.

Do not merely disable the Confirm button in the browser and consider that safe enough: clients can resend requests, networks can retry, or users can open multiple tabs.

## 9. Expired executions, multiple tabs, and security

A user can open two tabs and launch two independent executions: each flow's `flowScope` should hold separate data. However, if they copy **the same URL with an execution key** to another tab, two tabs may operate on the same execution or related snapshots.

| Scenario | Possible consequence | How to handle |
| --- | --- | --- |
| Refresh tab A after tab B changed state with same key | A's URL or snapshot is stale | Handle invalid state/restore per repository policy |
| Refresh launch URL multiple times | Multiple new executions | Avoid irreversible side effects in `on-start` |
| Refresh execution URL after timeout | Key is no longer available | Guide user to restart or recover a separately saved draft |
| Browser Back to old form then submit | Event/data no longer matches state | Verify transition, permissions, version, and business conditions |
| Submit `confirm` twice | Two near-concurrent requests | Idempotency at service and database |
| Refresh private data page | Browser cache or URL may store content | HTTPS, cache-control, and proper authorization |

The execution key serves to route/restore a run, **not as an authorization credential**. The service must still determine whether the user has permission to view/update the order. For POSTs, protect against CSRF according to Spring Security configuration; redirects do not automatically replace CSRF. Do not put credentials, sensitive tokens, or full form data into query strings.

## 10. Testing redirect policies and Refresh

UI tests that only verify a page appeared are not enough. You must inspect **the HTTP request/response sequence, status, Location, method, execution URL, state, and database changes**.

| Test case | How to execute | Expectation |
| --- | --- | --- |
| Launch and Refresh | Open launch URL, observe redirect/URL, F5 | Clearly understand whether a new execution is created or the current one is reloaded |
| Valid POST changing state | POST `next` from `contact` | With PRG: redirect then GET `review`; model retains bound data |
| Refresh after PRG | F5 at `review` | Browser sends GET, does not automatically emit `next` or `confirm` |
| Invalid form POST same state | Submit missing/invalid `recipient` | Displays error; does not change state and does not write data |
| Refresh after validation error | F5 on form with errors | GET/POST behavior matches policy; messages and form data are preserved |
| In-app Back button | Emit `_eventId=back` | Transition is handled per state machine |
| Browser Back/Forward | Use browser history | Do not assume equivalence to transition; handle old keys/snapshots |
| Refresh after confirmation | Complete order then reload | Does not create an extra order; result page reads committed data |
| Double submit | Two close `confirm` POSTs | Service processes once or returns idempotent result |
| Two tabs different executions | Launch two flows | Forms and states are independent |
| Two tabs same key | Copy execution URL | Concurrency and snapshot behavior handled clearly |
| Expired execution | F5 on old URL | Notification/restart path; no erroneous business writes |
| AJAX/fragment | Send asynchronous event | Do not infer full PRG if stack handling differs |

### Inspecting directly in Developer Tools

1. Open **Network**, enable **Preserve log** to see the redirect sequence.
2. From the launch URL, record the request, status code, `Location`, and final URL.
3. Submit `next`, confirm it is a POST; observe whether the response redirects with a following GET or returns HTML directly.
4. Press F5, check whether the new request is GET or POST and whether the URL has a valid execution key.
5. Test invalid forms, in-app Back, browser Back, two tabs, and expired sessions.
6. Count how many times the order-creation service is called and inspect the database to prove there are no duplicate writes.

To automate, combine flow tests for states/scopes, Spring MVC integration tests for status/`Location`/method, and service/database tests for transactions/idempotency. Web Flow tests that do not simulate browser redirects are **not sufficient** to conclude F5 will send GET in every situation.

Example desired sequence when PRG is enabled:

```text
POST /checkout?execution=...  _eventId=next
302 Location: /checkout?execution=...
GET /checkout?execution=...
200 OK (review)
GET /checkout?execution=...  [Refresh]
200 OK (review)
```

This sequence is illustrative only and does not guarantee unchanging status codes or execution keys. If actual behavior differs, check the adapter configuration, validation, flow URL handler, repository, and the application's security/redirect layers.

## 11. Practice exercise: multi-step appointment scheduling

Create an `appointment` flow consisting of `chooseSlot → enterContact → review → placeBooking → completed`:

1. Declare a model holding the time slot and contact info across multiple view-states.
2. Have the form POST the `next` event via `flowExecutionUrl` and enable a redirect policy matching your Web Flow version.
3. Observe POST → redirect → GET via Network; then Refresh at `review` and verify the booking service is not called.
4. Trigger a validation error to remain in `enterContact`, noting direct render versus redirect and error message display.
5. Compare the in-app `back` event with browser Back; record URL, state, and form data.
6. Try Refreshing the launch URL and a URL with an expired execution key; describe how to guide the user to restart.
7. Click `confirm` twice, open two tabs with the same execution and two independent executions; ensure the service prevents duplicate bookings.
8. After completion, navigate to a URL reading the persisted result so a GET Refresh does not require restoring the old execution.

**Self-check questions:**

- Why doesn't F5 on a view-state automatically emit the `next` event?
- How does a POST returning HTML directly differ from POST/Redirect/GET when the browser Refreshes?
- When validation fails while remaining in the same view-state, why can a form resubmission warning still appear?
- In what cases can `on-render` run repeatedly? Why shouldn't payment logic be placed here?
- Why is the browser's Back button not equivalent to the `on="back"` transition?
- Does PRG prevent two concurrent confirmation POSTs? If not, which layer owns that responsibility?

## Key takeaways

**Refresh** is a browser reload behavior, whereas a **transition** is a Web Flow state change when handling an event. Redirecting per the **Post/Redirect/Get** pattern typically causes Refresh after a successful POST to reload a GET instead of resending the POST. However, launch URLs, validation errors in the same view-state, Back/Forward, expired keys, and AJAX can behave differently. Redirect policies must be tested against the exact Web Flow configuration; critical data and transactions must still be protected with validation, authorization, transactions, and idempotency. Browser history and flow execution snapshots are related via URLs, but they are not a single unified mechanism.
