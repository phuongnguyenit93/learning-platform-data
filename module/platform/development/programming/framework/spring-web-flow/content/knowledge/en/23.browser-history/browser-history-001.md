# Back, Forward Buttons, and Resuming from an Old Snapshot

> **Chapter:** Browser History  
> **Context:** Spring Web Flow (SWF) orchestrates multi-step web journeys using states, events, transitions, subflows, and flow executions. This lesson explains what happens when a user uses browser history to go back to an old screen and then continues interacting.

## 1. Scenario: the user goes back, but the server has moved forward

A ticket booking process consists of three pages:

1. **passenger**: enter passenger information.
2. **seat**: select a seat.
3. **review**: review the information and click confirm.

The user has reached `review`, then clicks **Back** in the browser to return to `seat`. The seat selection page appears as before. The question is: **is the flow on the server still at review, or has it returned to seat?**

This cannot be answered merely by observing the browser page. Back may display a page stored in browser history or cache. To process a new request, Spring Web Flow also needs to know the **flow execution** and **snapshot/continuation** that the request references, if the execution storage mechanism allows restoring that snapshot.

This is a common source of bugs: the user thinks they have gone back a step, but the subsequent request may use an old context, an expired one, or one that is no longer consistent with the current business data.

## 2. Three types of history to distinguish

| Component | Who manages it? | What does it contain? | Does it automatically undo business operations? |
| --- | --- | --- | --- |
| **Browser history** | The browser | Navigation history entries, URLs, and potentially cached page state | No |
| **Flow execution** | Spring Web Flow | Current state, scoped data, navigation context of a single run | No |
| **Execution snapshot/continuation** | Web Flow's repository mechanism, depending on configuration | An execution state saved at a point in time so it can be resumed | No |

One **flow definition** can be used for multiple executions. Each execution can also have multiple snapshots if the repository supports and retains them. Meanwhile, browser history is a history of **HTTP navigations**, not a database transaction log.

Suppose:

~~~text
Open tab:
  Page passenger  ->  Page seat  ->  Page review
                     [Back]         [Current]

In Web Flow:
  Execution E, snapshot S1: passenger
  Execution E, snapshot S2: seat
  Execution E, snapshot S3: review
~~~

This diagram illustrates a repository capable of retaining multiple snapshots. Not every configuration retains S1, S2, and S3. Some old execution keys may no longer be restorable.

**Foundational conclusion:** Browser Back/Forward changes history and the displayed document. They **do not automatically send** a `back` or `forward` event to Spring Web Flow.

## 3. How a request resumes a flow execution

A Spring MVC application integrated with Spring Web Flow typically routes flow requests through **FlowHandlerMapping**, **FlowHandlerAdapter**, and **FlowExecutor**. The executor creates or restores an execution and then processes the event corresponding to the current state.

For example, a request from the form on the seat selection page might look like:

~~~http
POST /booking?execution=e1s2 HTTP/1.1
Content-Type: application/x-www-form-urlencoded

_eventId=next&seatCode=12A
~~~

In the example:

- `/booking` is the flow endpoint.
- `execution=e1s2` is an **illustrative key** for Web Flow to locate the execution/snapshot, not an application-generated ID.
- `_eventId=next` indicates the event triggered by the user.
- `seatCode=12A` is the form data requiring binding and validation before being accepted.

Common notation such as `e1s2` helps visualize the conversation/execution and snapshot, but **you should not parse the key string to infer step order**. The actual value, where the key is placed in the URL/form, and whether the snapshot changes on every request all depend on Web Flow and its configuration.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant M as Spring MVC
    participant E as FlowExecutor
    participant R as Execution Repository
    U->>B: Click Next on seat page
    B->>M: POST execution key + event + seatCode
    M->>E: Resume booking flow
    E->>R: Look up/restore execution
    R-->>E: Seat state and saved data
    E->>E: Binding, validation, transition next
    E->>R: Save state/snapshot per configuration
    E-->>M: View/redirect for review
    M-->>B: HTTP response
    B-->>U: Review page
~~~

When processing a request, Web Flow must evaluate the event **in the restored state**, and must not assume that the page name open in the browser always reflects the latest state on the server.

## 4. Browser Back/Forward differs from the Back/Next buttons in a flow

Two buttons labeled "Back" can carry completely different meanings.

### 4.1. Browser Back

The Back button on the browser toolbar goes to the **previous history entry**. Behavior depends on navigation type, HTTP cache, Back/Forward Cache (bfcache), redirects, and browser-specific characteristics:

- The browser may immediately display a page stored in bfcache.
- The browser may issue a GET to reload the page.
- The browser may warn when a POST must be resubmitted.
- An old page may retain **a URL containing an old execution key** or a form with an action/hidden field from the previous render.

Only when a new request is sent to the server does Web Flow have the opportunity to restore the execution and process the event. The fact that an old page appears on the screen is **not enough** to confirm that the flow state has changed.

### 4.2. Application Back button

A Back button defined by the flow usually sends an explicit event, such as `back`:

~~~xml
<view-state id="seat" view="booking/seat" model="booking">
    <transition on="back" to="passenger" bind="false"/>
    <transition on="next" to="review"/>
</view-state>
~~~

When the flow is in `seat` and receives a valid `back` event, the transition goes to `passenger`. This button operates according to the application's **state map**, even if browser history contains many unrelated pages.

An illustrative form showing how events are emitted:

~~~html
<!-- The actual action and execution key must be rendered from the current Web Flow context. -->
<form method="post" action="/booking?execution=CURRENT_EXECUTION_KEY">
  <button type="submit" name="_eventId_back">Go back to previous step</button>
  <button type="submit" name="_eventId_next">Continue</button>
</form>
~~~

The example uses placeholders to express the idea, **not a complete template**. In a real product, use the current URL provided by Web Flow and a CSRF token according to Spring Security.

| Action | What determines the next page? | Is it guaranteed to update the flow execution? |
| --- | --- | --- |
| Browser Back | The browser's navigation history | No; it depends on whether a request reaches the server |
| Browser Forward | The next history entry | No; same limitation as Back |
| Flow Back button | The `on="back"` transition of the current state | Yes, when the request and execution are valid |
| Flow Next button | The `on="next"` transition, binding/validation, and conditions | Yes, if the transition is accepted |

Do not equate `window.history.back()` with the business meaning of "go to the previous state." That is only a browser history operation.

## 5. What is a snapshot and when is an old snapshot still usable?

A snapshot or continuation represents the state of **a flow execution at a point in time**: the active state, scoped data, and context needed to resume. If the repository still retains that snapshot, a request referencing the old key can restore that exact state.

Example progression:

~~~mermaid
flowchart LR
    A["S1: passenger"] -->|"next"| B["S2: seat"]
    B -->|"next"| C["S3: review"]
    C -.->|"Browser Back: redisplays seat page"| V["Old seat page"]
    V -.->|"submit with key S2"| R{"Does repository still have S2?"}
    R -->|"Yes"| Y["Restore S2 then process event"]
    R -->|"No"| N["Cannot resume from S2"]
~~~

These are **two possibilities**, not a single behavior across all applications.

If snapshot S2 is still valid, the request can resume from the `seat` state at time S2. If the snapshot has been evicted, the execution has ended, the session has expired, or the key is invalid, Web Flow may report an error that the execution cannot be found/resumed. Exception names, error page rendering, and recovery policies depend on the version and configuration.

### 5.1. A snapshot is not a point-in-time copy of the database

Suppose S2 contains `seatCode=12A`, but someone else booked seat 12A before the user clicked Next from the old page. Restoring S2 **does not restore seat 12A to an available state** in the database.

A booking service must recheck inventory/seat availability right at write time. If the final operation was already committed from a previous request, restoring S2 also **does not roll back** that operation.

**A snapshot preserves the state of the flow, not the system's transaction history.**

### 5.2. An old snapshot can create a new branch

A user can:

1. Select seat 12A → reach review with snapshot S3.
2. Go Back to the seat selection page carrying key S2.
3. Select seat 12B → submit and create another snapshot, e.g., S4.

S3 and S4 can represent two branches from an earlier point if the repository mechanism permits it. Browser history may still have the review page showing 12A; this page **should not be treated as the source of truth** for the current selection.

Do not assume "a snapshot with a higher number is correct" or "only the latest snapshot is accepted." You must rely on the contract of the configured repository and consistency rules at the business layer.

## 6. Understanding the Back-then-Forward scenario correctly

Suppose the browser has the history:

~~~text
[Passenger K1] -> [Seat K2] -> [Review K3]
                                     ^
                                  current
~~~

The user clicks Back to view Seat K2, then Forward to return to Review K3:

~~~text
Back:     [Passenger K1] -> [Seat K2] <- [Review K3]
                                  ^
                               viewing

Forward:  [Passenger K1] -> [Seat K2] -> [Review K3]
                                               ^
                                            viewing
~~~

If both pages are served from cache, **no request may have reached the server at all**. If the browser reloads, the request may carry K2 or K3, and the outcome depends on whether the repository still retains the corresponding snapshot.

Therefore, when the user has just clicked Forward back to Review K3:

- The displayed data may be stale.
- Prices, seat availability, or confirmation permissions may have changed.
- Snapshot K3 may no longer exist.
- Another branch of the flow may have already completed the business transaction.

Do not use the reappearance of a review page as proof that the user can safely `confirm`. At the confirmation step, the service must reverify all critical conditions.

### 6.1. Why does Forward sometimes have no entry left to go to?

Browser history is a navigation list. When at an older entry and performing **a new navigation**, the browser typically discards the Forward history that is no longer on the new branch. This is browser behavior, **not necessarily related to whether the repository has deleted the corresponding snapshot**.

An old page can still exist in cache, bookmarks, or another tab. Therefore, "Forward has disappeared" also does not prove that an old execution cannot be resubmitted.

## 7. State transitions via events and browser history: XML example

Consider the `booking` flow below. It highlights the events `next`, `back`, `edit`, `confirm`, and `cancel`. Java components, views, and MVC integration are not shown in full.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.BookingDraft"/>

    <view-state id="passenger" view="booking/passenger" model="booking">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="next" to="seat"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="seat" view="booking/seat" model="booking">
        <binder>
            <binding property="seatCode" required="true"/>
        </binder>
        <transition on="back" to="passenger" bind="false"/>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="seat" bind="false"/>
        <transition on="confirm" to="reserve" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="bookingService.reserveOnce(booking)"/>
        <transition on="success" to="completed"/>
        <transition on="unavailable" to="seat"/>
    </action-state>

    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

**How to apply the example:**

- If the user wants to go back from `seat` to `passenger`, the Back button in the application should send the `back` event. The flow uses the declared transition to update the state.
- If the user wants to edit from `review`, the `edit` event leads to `seat`; this is a valid path in the flow definition.
- If the user clicks browser Back, there is no guarantee that the `back` or `edit` event is sent.
- `reserveOnce` is an illustrative service name for an operation capable of preventing duplicate calls. The example assumes the service/adapter returns outcomes `success` or `unavailable` respectively; during implementation, specific outcomes and exceptions must be configured.

Note: `bind="false"` skips binding when the action is purely navigational, but **it also means newly typed unsubmitted form data may not be saved**. If the product needs to preserve unconfirmed changes when clicking Back, design appropriate binding and validation rather than mechanically adding `bind="false"`.

## 8. When should you use a Back event instead of History Back?

For an ordered business wizard, **an application Back button with an explicit event and transition is usually easier to control**. Especially when:

- Steps have branches; the business "previous step" may not be the previous HTTP page.
- There are action-states or decision-states that do not render a page.
- The user might open another tab, access a URL directly, or pass through redirects.
- You need to keep a draft and decide whether to bind data from the current form.
- You need to test the `next → back → next` path consistently with the flow definition.

However, users will still use the browser's Back/Forward buttons. The application needs to **handle** old requests and screens rather than expecting all users to only click the navigation buttons you provide.

### 8.1. Do not synchronize the two types of Back by blindly firing events

For example, listening for the browser returning to an old page and then **automatically sending a `back` event** can move the flow back an extra unintended step. The browser may have restored an old snapshot, or merely displayed a cached page while the server flow is still in the new state.

Instead of automatically duplicating actions, design a recovery path for old pages by execution key, check the appropriate state on submit, and guide the user to a valid state if the key is no longer usable.

## 9. Is a flowScope draft the same as persisted data?

Between flow steps, `flowScope` typically holds draft data such as name, email, and selected seat. In an old snapshot, `flowScope.booking.seatCode` might be `12A`; in a new branch, it is `12B`.

This is completely different from a **durable booking** committed in the database:

| Data | Typical management location | Impact when restoring an old snapshot |
| --- | --- | --- |
| Draft being entered | `flowScope` | Can revert to the value in the snapshot if the repository supports it |
| Messages displayed in the view | `flashScope`/`viewScope` | Depends on scope lifecycle and snapshot |
| Current available seat list | Service/database | Does not automatically revert to a past state |
| Successfully booked ticket | Database/external transaction | Not automatically canceled or recreated just because of Back |
| Login session | Spring Security/session | Depends on the current session and authentication policy |

**Do not store whole attached JPA entities, JDBC connections, or large data in flowScope.** Use compact DTOs, IDs, and necessary selections; before commit, re-fetch source data and verify business invariants.

### 9.1. Business conditions change after the snapshot was created

Suppose a user has an old snapshot with a ticket price of 1,200,000 VND. Later, the price changes. If they confirm from an old page, the system must use the **current pricing policy or a durably stored contractually locked price**. Do not default to taking the number displayed in HTML or the snapshot draft as the price to be paid.

Similarly, access permissions, remaining seat counts, booking quotas, and user data must be revalidated at the write point.

## 10. What does the snapshot storage repository determine?

In Spring Web Flow, **FlowExecutionRepository** manages saving, retrieving, and resuming flow executions. Repository/snapshot configuration affects:

1. Whether execution can resume using an **old key** or only the current state.
2. How many snapshots are retained per execution.
3. How the system limits the number of executions/conversations in a session.
4. Behavior when an execution ends, times out, or has an invalid key.
5. Memory, serialization, and concurrency overhead when multiple flows coexist.

A repository with a **continuation** mechanism can store historical snapshots to support Back/Forward. However, capacity is not infinite: old snapshots can be evicted when limits are exceeded. Repository types and default values vary by version/configuration; **do not rely on an unverified default number**.

### 10.1. Must test with the exact deployed configuration

If the development environment uses a repository supporting multiple snapshots while production is configured differently, Back behavior may differ. Verify:

- The actual repository and snapshot policy.
- Session storage, replication, or session affinity mechanisms in a multi-node environment.
- Timeout durations and execution storage limits.
- Behavior when the user logs out or changes permissions.
- Locking/concurrency mechanisms when two requests simultaneously resume the same execution.

A test that only clicks next in a single tab is not enough to verify the experience with old snapshots.

## 11. Post/Redirect/Get and old pages appearing in history

In the **Post/Redirect/Get (PRG)** pattern, after a POST processes a form, the server redirects to a GET displaying the next page. As a result, refreshing the GET usually avoids an immediate POST resubmission warning.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as FlowExecutor
    B->>F: POST next (snapshot S1)
    F->>F: Binding, validate, new state
    F-->>B: Redirect to new execution URL
    B->>F: GET redirected URL
    F-->>B: New HTML view
~~~

Spring Web Flow has navigation/redirect mechanisms when a flow pauses in a view-state, but the specific use of redirects and URLs must be verified according to configuration.

**PRG improves browser history; it does not make old snapshots safe and does not prevent duplicate writes.** Two parallel POSTs or a retry after timeout can still invoke the business operation multiple times.

### 11.1. Cache, bfcache, and pages with sensitive data

Browser Back/Forward Cache can restore the entire page state directly in the browser, including input values in some cases. For sensitive data, the application needs appropriate cache policies and must not assume a restored old page has been re-authenticated.

Cache headers and bfcache behavior differ across browsers/versions; you must test on target browsers. Even if old HTML remains visible, server-side APIs or actions must still require current authentication and authorization.

## 12. Submitting from an old snapshot: three outcomes to design for

Consider a user clicking Back to return to an old `seat` page and then submitting `next`.

| Scenario | What can happen | What the application design should do |
| --- | --- | --- |
| **Snapshot is still retained** | Web Flow restores `seat`, binds the new seatCode, chooses the `next` transition | Validate data according to the state and verify business conditions on write |
| **Snapshot was evicted or execution is gone** | The request cannot resume the old flow | Display an expiration/cannot-continue message; allow restarting or recovering a durable draft |
| **Snapshot remains but business data changed** | The old form may pass a few syntactic checks | The service reconciles against the latest data, returns fixable errors, or asks the user to reconfirm |

Do not silently take an old submit request and **create a new execution at the final step**, because doing so loses the conditions and permissions established by the old flow.

### 12.1. Why not just compare for the "latest" key?

An old snapshot can validly be used to edit a step in the flow, depending on the repository. Blocking every old key can break the Back/Forward experience. Conversely, allowing every old key is dangerous if business data changes.

The typical solution is: **let the repository decide whether a snapshot can be restored**, while the service enforces durable data and business invariants. If the product requires a workflow that allows only the "latest version," design a durably stored business token/version and check it explicitly in the service.

### 12.2. Friendly recovery messages

Instead of displaying an internal exception or sending the user to a blank page, an error flow can display:

> The session for this operation has expired. You can start over or continue from the most recent draft if saved.

Only offer the "continue from draft" option when there is genuinely a durable draft storage mechanism and it is verified that the user has permission to access that draft.

## 13. Do not let Back repeat a committed transaction

The most critical risk of old snapshots is **re-executing side effects**. A user who completes a booking and then goes back to the old review page may submit `confirm` again. The flow may refuse to resume a finished execution, but **you must not rely solely on that** to protect the business logic.

Design an **idempotent** booking service keyed by a unique request ID:

~~~text
reserveOnce(requestId, bookingDraft):
  authenticate and authorize caller
  begin transaction
  find existing booking with requestId
  if already exists:
      return existing booking / processed result
  verify price, quota, seat availability, and current data
  create new booking attached to requestId
  commit
  return new booking
~~~

The pseudocode illustrates the principle. You must add a **unique constraint** on requestId (properly scoped to user/operation), concurrency control, and transaction conflict handling: a query checking "does not exist yet" followed by an INSERT is not enough to prevent two concurrent requests.

The requestId must be generated per business intent and have an appropriate lifecycle; do not use the **execution key** as an idempotency key because the snapshot or execution instance may change while still tied to the same booking intent.

### 13.1. Canceling a flow does not automatically cancel a booking

If a user has already committed a booking and then goes Back to click Cancel on an old page, the `cancel` transition **only ends/navigates the flow**. Actually canceling a booking requires a separate `cancelBooking` business operation that checks permissions, status, and refund policies.

For multiple steps that have already created durable resources, undo mechanisms must be designed at the service/transaction/saga layer, without expecting snapshots or the Back button to have the ability to "turn back time."

## 14. Two tabs sharing the same flow execution

A user can open two tabs by duplicating the same review page. If both tabs use the **same execution key**, they may reference the same snapshot. Tab A clicks Confirm; tab B still displays the old review and then also clicks Confirm.

~~~mermaid
flowchart TD
    E["Execution/snapshot review K3"] --> A["Tab A: Confirm"]
    E --> B["Tab B: Confirm"]
    A --> S["Service reserveOnce"]
    B --> S
    S --> D[("Unique requestId in DB")]
    D --> R["At most one booking for the same intent"]
~~~

Web Flow/repositories have their own concurrency mechanisms depending on configuration, but they cannot replace unique constraints and transactions when two requests execute a business operation together.

Unlike two tabs having **two independent flow executions**, sharing one execution can create conflicts when restoring snapshots and processing events. You must test this case to decide whether to display the existing result, warn of a stale page, or invite a refresh.

## 15. Testing Browser Back/Forward and old snapshots

Testing should combine **flow-level tests** with **integration/browser tests**. Flow tests that send events typically do not simulate the browser's full history and cache.

| Scenario | Action | Expected outcome |
| --- | --- | --- |
| Back inside the flow | At `seat`, send `back` event | Transitions to `passenger` and preserves the draft appropriately |
| Browser Back | Reach `review`, click Browser Back | May see old `seat`; do not assume the server rolled back state |
| Browser Forward | After Back, click Forward | Does not auto-confirm business action; stale data is handled safely |
| Submit valid old key | From old `seat` page, send `next` | Depending on repository, restores the right state then revalidates |
| Snapshot evicted | Use a very old key after exceeding snapshot limit | Reports inability to continue, produces no side effects |
| Session expired | Submit old form after timeout | Prompts to start over or recover draft with proper authorization |
| Back after completed | Finish then return to old review and confirm | Does not create a second booking |
| Two tabs one execution | Both submit confirm nearly simultaneously | One intent does not create two bookings |
| External data changed | Seat was already taken by someone else | Service reports no seat available, lets user choose again |
| CSRF/auth changed | Log out, then submit old form | Rejects action per current security policy |

### 15.1. Flow transition test (pseudocode)

~~~text
execution = startFlow("booking")
assertState(execution, "passenger")

execution = send(execution, "next", validPassenger)
assertState(execution, "seat")

execution = send(execution, "back")
assertState(execution, "passenger")
assertFlowData(execution, "booking.email", validPassenger.email)
~~~

This is **pseudocode**, not Java API code that compiles verbatim. It tests the flow's `back` event; **it does not yet prove Browser Back works properly**.

### 15.2. Real browser testing

With Playwright, Selenium, or whichever browser testing tool the project uses, you need to:

1. Open the flow and step through to review.
2. Record the current URL and rendered state without hardcoding execution keys.
3. Use real browser **Back/Forward** actions.
4. Submit from the old page and check the response according to the repository configuration.
5. Repeat with cache/bfcache, timeout, logout, multiple tabs, and changed database data.
6. Verify the actual record count after double-submit/Back-confirm.

**"Displays the right UI" and "does not write duplicate data" must be verified separately.**

## 16. Design checklist for interactive flows supporting browser history

Before releasing a multi-step flow to production, be able to answer these questions:

1. Does every view-state have clear `back`/`edit` events? Do return paths match the business process?
2. Should the `back` event preserve newly entered data or skip binding?
3. Does the repository in use support snapshots/continuations, what is the limit, and what is the timeout?
4. What cache returns or GET/POST requests might Browser Back/Forward trigger? Are there cases where a form keeps an old key?
5. When a snapshot cannot be restored, what is the user told and how do they proceed?
6. Can any business data change between render and confirm? Does the service recheck it?
7. Do write actions have a dedicated idempotency key and appropriate unique constraint?
8. When a user logs out or loses permissions, can an old form still perform operations?
9. When a session expires, is there a durable draft allowing recovery with proper authorization?
10. Has it been tested on target browsers and with a repository/session configuration equivalent to production?

## 17. Practice exercise: one old page, two different outcomes

Given the `hotelReservation` flow:

~~~mermaid
flowchart LR
    D["dates"] -->|next| R["room"]
    R -->|next| V["review"]
    V -->|confirm| C["createReservation"]
    C -->|success| E((completed))
    C -->|unavailable| R
    R -->|back| D
    V -->|edit| R
~~~

The user selects room A on the room page, reaches review, and then clicks Browser Back. The old room page appears.

**Exercises:**

1. Describe precisely what Browser Back did in the browser and what **cannot yet be concluded** about the flow execution on the server.
2. Assume the repository **still has the snapshot** of room. If the user selects room B and clicks Next from the old form, draw the new execution branch and indicate which data is updated.
3. Assume the room snapshot has been evicted. State an appropriate message and how the user can restart or recover a draft.
4. If the user clicks Forward back to the review of room A and then clicks Confirm, what conditions need to be rechecked?
5. After booking successfully, the user goes Back and submits Confirm again. Design a requestId/unique constraint so two reservations are not created.
6. Test the case of two tabs using the same execution key. Separate navigation testing from actual database record count testing.
7. Explain why the `edit` event in the flow is safe in terms of modeling paths yet still insufficient to protect room rates and room availability.

**Hint:** Create a four-column table: `Browser page`, `Execution key`, `State restored by repository`, `Business state in database`. For each action, clearly note what is known for sure and what still depends on configuration.

## 18. Self-check questions and summary

**Self-check:**

1. Why is Browser Back not synonymous with firing a `back` event?
2. What conditions allow an old execution key to be restored, and what conditions cause it to be rejected?
3. Does an old snapshot containing `seatCode=12A` restore seat 12A to available in the database?
4. Why might an old Forward page no longer be trustworthy after going Back and creating a new branch?
5. What problem does PRG help avoid, and why is idempotency still required at confirm?
6. When a user has already paid and then clicks Cancel from an old page, what must be handled by the business service?
7. Is testing the `back` event with FlowExecutor sufficient to replace Browser Back/Forward testing?

**Back/Forward** buttons control **browser page history**, whereas **states/events/transitions** control **the Web Flow business journey**. A request sent from an old page may resume from a previous snapshot if the repository still supports it, or it must be handled as an unrecoverable request. In both cases, **scopes and snapshots only preserve flow context**; data validity, execution permissions, transactions, and idempotency must be enforced at the service/database layer.
