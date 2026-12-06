# Execution Keys and Identifying Saved State in Spring Web Flow

## 1. Why Does Spring Web Flow Need an Execution Key?

Spring Web Flow (SWF) is designed to model a **multi-step web journey** using states, events, and transitions. For example, when booking an appointment, a user selects a service, picks a time, enters contact details, and confirms. The server needs to know which step the user is on, what data they have entered, and which journey a `next` or `confirm` event applies to.

HTTP is a request/response protocol. After the server returns an input page, another request may arrive seconds or minutes later. Spring Web Flow therefore needs a mechanism to **save the execution** and **identify the exact execution when the next request arrives**. The centerpiece of that mechanism is the **execution key**.

Consider two requests:

```http
GET /app/booking HTTP/1.1
Host: example.test
```

```http
POST /app/booking?execution=e1s1 HTTP/1.1
Host: example.test
Content-Type: application/x-www-form-urlencoded

_eventId=next&serviceId=42
```

The first request typically asks to **launch a new flow**. The second request carries an `execution` parameter so Spring Web Flow can **identify which execution to resume**, along with the `next` event and form data. The value `e1s1` is an **illustrative example of a key format you might see**; the actual format and generation strategy depend on the version, URL handler, and execution repository.

> **An execution key references a flow execution managed by the repository, and in some storage strategies it also identifies a snapshot of that execution.** Do not treat the key as an order ID, session ID, status code, or durable URL.

## 2. Distinguishing Types of Identifiers

Many operational incidents start from confusing `flow id` with `execution key`, or `snapshot id` with `session id`. The table below separates these concepts:

| Concept | What Does It Identify? | Example | Lifecycle |
| --- | --- | --- | --- |
| **Flow definition ID** | Registered flow blueprint | `booking` | Exists while the application has the definition |
| **Flow execution** | A specific running instance of a definition | A booking run currently at `selectTime` | From launch until end/eviction |
| **Execution key** | Saved execution, possibly including a snapshot depending on repository | `e1s1` (illustrative) | Meaningful only while the repository recognizes it |
| **Snapshot identifier** | A saved state checkpoint in a snapshot-enabled strategy | Snapshot portion inside the key (if any) | Follows repository retention/cleanup |
| **HTTP session ID** | Browser/client HTTP session | Session cookie issued by container | Follows session timeout or invalidation |
| **Event ID** | Requested action on the current state | `next`, `back`, `confirm` | Tied to a request/transition |
| **Business ID** | Existing business entity | `bookingId=BK-1042` | Follows business data lifecycle |

Two users can open the same `booking` flow definition and create **two different flow executions**. One user can also have two executions across two tabs. Knowing only the flow ID is therefore not enough to identify a specific journey.

An execution moving through different states still belongs to the **same journey**, though the repository may issue a **new key** when saving a new snapshot. Conversely, a business ID such as `BK-1042` can be queried the next day without needing an active Web Flow execution.

### 2.1. Is Execution Key Synonymous with Conversation ID?

Do not equate the two concepts. In some execution-storage implementations, a key can encode both **conversation** and **snapshot** information. For example, documentation or examples often illustrate formats like `e1s1`, `e1s2`, where the letters and numbers suggest execution/conversation and snapshot.

However, that is **not a stable format contract for the application to parse on its own**. A custom repository or a different version may format keys differently. Applications should treat the execution key as an **opaque token**: take the exact value from the framework, pass the exact value back to the framework, and let the framework decide how to interpret it.

### 2.2. An Execution Key Is Not Authentication

Even if a key looks hard to guess, it does not replace login checks, access control, or CSRF protection. With an HTTP-session-backed repository, the key must also be resolved within the right session. If someone sends the key from another browser, there is no guarantee the repository will find the execution.

Permission to confirm an order or view customer data must still be checked in the business layer. **Possessing a key does not mean the sender is authorized for all data the execution references.**

## 3. Components Involved in Identifying Saved State

To understand the key, look at the relationships among the following components:

1. **Flow registry:** knows which definition corresponds to a flow ID.
2. **Flow executor:** launches, resumes, ends, and coordinates executions.
3. **Flow execution repository:** issues/interprets keys, saves and restores executions or snapshots according to the chosen strategy.
4. **Execution state:** includes active state, scopes, model data, transition context, and what is needed to resume.
5. **External context/HTTP request:** carries route info, the `execution` parameter, event, and the matching session.

```mermaid
flowchart LR
    B["Browser"] -->|"request + execution key + event"| H["Spring MVC / Web Flow handler"]
    H --> X["Flow executor"]
    X --> R{"Execution repository"}
    R -->|"look up key"| S["Saved execution/snapshot"]
    S --> X
    X -->|"apply event/transition"| N["Next state"]
    N -->|"save again, issue appropriate key"| R
    X -->|"view / redirect + continuation URL"| B
```

In practice, the URL handler, repository, and flow executor coordinate through different internal calls depending on the version. The diagram shows the **conceptual processing flow**, not a fixed API sequence.

### 3.1. What State Gets Restored?

When the repository restores an execution, Spring Web Flow needs at least:

- Which flow definition is running, and which state is the current **active state**.
- Data held by the execution in `flowScope`, `viewScope`, and related scopes.
- Control metadata needed to continue transitions or subflows.
- Objects saved/restored by the repository under the specific snapshot strategy.

Not everything visible in an HTTP request lives inside the execution. For instance, new request parameters exist only in the new request, database records must be queried by a service if not stored in scope, and Spring singleton beans belong to the application context.

### 3.2. Key Finds State; Event Changes State

These two roles are independent:

```text
execution=e1s1   -> Which execution/snapshot am I referring to?
_eventId=next     -> What action do I want to perform in that state?
serviceId=42      -> What data am I sending to bind/validate?
```

If the `next` event has no valid transition in the active state, the server does not jump to a state named `next` on its own. Conversely, if the event is valid but the key is wrong or expired, the framework cannot know which journey the request applies to.

## 4. Lifecycle: launch → save → resume → save → end

Imagine a registration flow with three states: `enterDetails`, `review`, and `completed`.

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as Flow executor
    participant R as Execution repository

    U->>F: GET /registration (launch)
    F->>F: Initialize execution at enterDetails
    F->>R: Save execution/snapshot
    R-->>F: Key A
    F-->>U: Form + continuation URL with Key A
    U->>F: POST Key A, event next
    F->>R: Restore from Key A
    R-->>F: Execution at enterDetails
    F->>F: Binding, validation, transition to review
    F->>R: Save new state
    R-->>F: Key B (may differ from A)
    F-->>U: Review view + continuation URL with Key B
    U->>F: POST Key B, event confirm
    F->>R: Restore execution
    F->>F: Execute business logic and reach completed
    F->>R: Finalize/release execution
    F-->>U: Redirect or end view
```

The names **Key A** and **Key B** are illustrative labels. Do not assume every request creates a new key, every state retains a new snapshot, or an old snapshot remains usable after moving to the next state; it all depends on the repository, redirect policy, and retention settings.

### 4.1. Launch

The user opens a route such as:

```http
GET /app/registration
```

Spring MVC/`FlowHandlerMapping` resolves the `registration` definition; the flow executor creates a new execution and runs startup logic such as `<on-start>` if declared. When the flow reaches a view-state where it can pause, the repository saves the state it needs to resume.

A start URL usually **does not need an execution key** because its goal is to start a new journey. A start URL can carry `campaign` or `productId`, but those values are input data, not substitutes for a key.

### 4.2. Save and Building the Continuation URL

After the execution pauses at a view-state, Web Flow prepares a URL so the next submission routes back to the same execution. In typical Spring MVC/JSP integration, the view can access `flowExecutionUrl`:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="email">Email</label>
    <input type="email" id="email" name="email" required>
    <button type="submit" name="_eventId_next" value="next">
        Continue
    </button>
</form>
```

The `flowExecutionUrl` variable is provided by the framework for compatible view contexts and typically includes the `execution` parameter. If your application uses JSF or another view integration, event submission and action URL generation may differ; do not assume the JSP pattern applies unchanged.

### 4.3. Resume

On the subsequent POST request, the dispatch layer uses the key from the URL so the repository can locate the right execution/snapshot. The framework then binds form data, validates, and processes the `next` event in the active state.

Example input state:

```xml
<view-state id="enterDetails"
            view="registration/details"
            model="registrationForm">
    <binder>
        <binding property="email" required="true" />
        <binding property="fullName" required="true" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

If validation fails, the flow can stay on the current view and show errors; sending an event **does not guarantee** a transition occurred. If valid, the execution transitions to `review` and is saved again by the repository according to its policy.

### 4.4. End

When the execution reaches an `end-state` and finishes, the repository can release the state data tied to that journey. An old execution key **must not be treated as a link that can be resumed forever**.

If users need to revisit the created result, direct them to a **business URL** such as `/registrations/1042` and load the data from an authorization-checked service rather than relying on `?execution=...`.

## 5. The Execution Repository Determines What a Key Means

Spring Web Flow supports different repository strategies. Two behavioral groups are important conceptually:

| Storage Strategy | Meaning on Resume | Using Old Keys |
| --- | --- | --- |
| Keep only the active/current execution state | Key targets the managed execution | Does not retain history by default to revert to old snapshots |
| Keep multiple snapshots/continuations | Key may reference a saved state version | Can restore an old snapshot **if still retained and valid** |

Exact class names, defaults, and storage mechanisms depend on the SWF version. In documentation or source across versions, you may see terms such as **simple repository**, **continuation repository**, **flow execution key**, **execution snapshot**, and **conversation manager**. You cannot infer from generic names alone that every project retains multiple snapshots.

### 5.1. Why Can a Key Change Between Steps?

If the repository captures a new snapshot after a state transition, it may issue a key pointing to that checkpoint. Thus, a newly rendered `review` page displays a different continuation URL than the earlier `enterDetails` page.

This helps with navigation history handling, but has a trade-off: keeping many snapshots consumes memory or storage space. When snapshot counts are capped, older keys can no longer be restored.

### 5.2. How Long Can a Key Be Used?

There is no fixed lifetime that applies to every execution key. Resumability depends simultaneously on:

1. Whether the HTTP session is still valid, if the repository is session-backed.
2. Whether the execution has ended, been cancelled, or been evicted by the repository.
3. Whether the corresponding snapshot is still retained under the retention policy.
4. Whether the request reaches the right repository/cluster/session holding the state.
5. Whether serialization format, application version, and objects inside the execution can still be restored.

A 30-minute session **does not mean** every key in that session is guaranteed to live 30 minutes. An execution can finish earlier, or its snapshots can be evicted sooner.

### 5.3. Storing in Session vs. Outside the JVM

In HTTP-session-based storage, the repository typically stores or manages execution data under the user's session. However, **where the HTTP session lives** may be node heap, session replication, or an external store like Redis depending on infrastructure architecture.

With an external store, passing a key still requires proper configuration to restore state from that store. Do not assume the key itself contains all execution data. It is usually only a **lookup handle**, while the object graph/snapshot is held by the repository/session store.

## 6. Booking Flow Example and Execution Keys

Suppose the application has a `BookingForm` class and a `bookingService` bean. The flow allows picking a time, entering contact info, and confirming:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="bookingForm"
         class="com.example.booking.BookingForm" />

    <view-state id="selectTime"
                view="booking/select-time"
                model="bookingForm">
        <transition on="next" to="enterContact" />
    </view-state>

    <view-state id="enterContact"
                view="booking/contact"
                model="bookingForm">
        <transition on="back" to="selectTime" />
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review"
                view="booking/review"
                model="bookingForm">
        <transition on="back" to="enterContact" />
        <transition on="confirm" to="completed">
            <evaluate
                expression="bookingService.create(bookingForm)"
                result="flowScope.createdBooking" />
        </transition>
    </view-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/booking/success" />
</flow>
```

The example assumes `bookingService` is registered, `BookingForm` has appropriate properties, and the application has configured the flow registry/executor, handler, view resolver, and result route. Binding/validation checks and service error handling must be added in a real application.

### 6.1. What Might the Requests Look Like?

| Moment | Illustrative Request / URL | What Is Identified |
| --- | --- | --- |
| Start | `GET /app/booking` | Selects `booking` definition, creates execution |
| Select time | `POST /app/booking?execution=KEY_A`, event `next` | Finds execution at `selectTime`, binds data |
| Enter contact | `POST /app/booking?execution=KEY_B`, event `next` | Finds execution saved at `enterContact` |
| Review | `POST /app/booking?execution=KEY_C`, event `confirm` | Restores exact state then invokes service |
| Complete | Redirect to `/app/booking/success` | Navigates to business result |

The values `KEY_A`, `KEY_B`, `KEY_C` represent **keys issued by the framework at each moment**. There is no requirement that they must be distinct; obtain the key from the actual view/response instead of guessing it from step counts.

If the user clicks `back` from `review`, the framework handles a **flow-declared `back` event**. That differs from the browser's Back button, which may send a request using an older key and is governed by the snapshot policy.

### 6.2. Why Not Put the State ID Directly in the URL?

Suppose an application uses:

```text
/booking?state=review&serviceId=42
```

The state `review` is only a **state name in the definition**; it does not indicate which `BookingForm` values were entered, which instance is running, or which snapshot to restore. Trusting a client-supplied `state` parameter could also let users skip validation steps.

Spring Web Flow identifies state through the **saved execution**, then applies events according to declared transitions. Client URLs or inputs must never arbitrarily force the active state forward.

## 7. Stale Keys, Back/Refresh, and Multiple Tabs

### 7.1. What Is a Stale Key?

A **stale key** is a key that can no longer resolve to a valid execution/snapshot in the current request context. Common situations include:

- The session expired or was invalidated on logout.
- The execution finished or was evicted due to storage limits.
- An older snapshot was evicted because the snapshot count exceeded the configured limit.
- The request carries a key belonging to a different session.
- The repository/session store failed, or a new deployment cannot deserialize old data.

Do not lump all of these errors into a single "Invalid URL" message. Different causes require different recovery paths and sometimes point to infrastructure issues.

### 7.2. Browser Back Button

The browser may retain an old continuation URL in history. If the user presses Back and submits the form on the old page:

- Repository supports snapshots and still holds that checkpoint: it may restore the old state.
- Repository only holds the current state or evicted the snapshot: it may report a restoration failure.
- Flow had earlier side effects: restoring an old state **does not undo** operations already committed to the database.

To let users go back and edit a form, design an explicit `back` transition in the flow and test it. Do not rely on browser history as a substitute for business undo logic.

### 7.3. Refresh After POST

Refreshing a POST can cause the browser to prompt to resend the request. Web Flow's redirect/PRG mechanism can reduce duplicate-submit risk, depending on configuration.

However, even while a key remains valid, **duplicate requests can still happen** due to double-clicks, retries, flaky networks, or multiple tabs. Services like `createBooking` therefore need business-appropriate duplicate-execution protection, such as uniqueness constraints, idempotency keys, or confirmed-state checks.

### 7.4. Two Tabs Sharing an HTTP Session

When opening two separate start URLs:

```text
Tab A: GET /booking -> execution A
Tab B: GET /booking -> execution B
```

With a repository allowing multiple executions, the two tabs can operate independently despite sharing a session. However, if you **duplicate a tab that already has a continuation URL**, both tabs may use the same key or snapshot:

```text
Tab A: /booking?execution=KEY_A
Tab B: /booking?execution=KEY_A
```

When events are submitted nearly simultaneously, the two requests can contend on the same execution. Locking/concurrency behavior, snapshot restoration, and duplicate handling depend on the implementation. Test this explicitly because there is no guarantee that duplicating a tab automatically spawns two separate executions.

## 8. Execution Keys, Sessions, and Distributed Infrastructure

In a single-node setup, many applications store executions alongside that node's HTTP session. In multi-node systems, you need to understand **where the key is looked up**:

```mermaid
flowchart TD
    U["Request: execution=KEY"] --> L["Load balancer"]
    L --> A["Node A"]
    L --> B["Node B"]
    A --> SA["Session / repository A"]
    B --> SB["Session / repository B"]
    SA --> K{"Has state for KEY?"}
    SB --> K
    K -->|Yes| OK["Resume execution"]
    K -->|No| ERR["Restoration error / session expired"]
```

Common architectural options:

| Option | What to Watch Out For |
| --- | --- |
| Local session + sticky session | Requests must return to the node holding the session; losing a node loses active executions |
| Session replication | State must replicate properly; object graphs need serialization support and proper synchronization |
| External session store | Nodes fetch state from the external store; monitor serialization, TTL, latency, and concurrent update contention |
| Custom repository | Must thoroughly verify the contract for key issuance, restoration, locking, snapshot limits, and failure handling |

Across all options, a key does not guarantee state exists. If the HTTP session or snapshot store is lost, the application needs a sensible recovery path. For long flows, a **draft ID in the database** can let a new flow recover important data after the old session expires.

### 8.1. How Can Re-Deploying the Application Impact Executions?

When a deployment changes class versions, flow structure, or serializers, old executions may become incompatible even if the key still exists in the session store. Risk-mitigation strategies include:

- Testing state restoration after rollout with test session records.
- Defining a policy for in-flight executions during deploy, such as prompting users to finish before switching versions.
- Persisting critical business data in a database/draft store rather than relying solely on flow scope.
- Monitoring resume error rates by version, node, and deploy window.

## 9. Security Principles When Handling Execution Keys

Execution keys often appear in URLs, so they can end up in browser history, logs, analytics, or referer headers in some cases. Treat the key as session-related navigation info and apply proper safeguards:

1. **Use HTTPS** and secure session cookie settings; avoid exposing session-tied info over unencrypted connections.
2. **Never allow users to pick state/snapshot directly** by trusting arbitrary URL parameters. The framework must validate the key against the repository and flow.
3. **Never parse/modify the key** to use as business data or a data-access key; pass the key intact back to Web Flow.
4. **Do not treat the key as an authorization token.** Services must enforce ownership/permissions on bookings/orders/customers for the current account.
5. **Keep CSRF protection enabled** on state-changing POST forms; a `confirm` event does not provide CSRF protection on its own.
6. **Minimize logging** of query parameters containing execution keys and form data if logs may be shared; use a separate trace ID for correlation.
7. **Do not build long-lived shareable links** out of continuation URLs; use secure, authenticated business URLs instead.

Renaming or partially masking keys in logs is no substitute for proper session management, access control, and CSRF protection.

## 10. Troubleshooting When an Execution Cannot Be Restored

| Symptom | Likely Cause | Check Step |
| --- | --- | --- |
| Clicking Next returns to the first state | Form submits to the **start URL** without a key | Check form `action` and `flowExecutionUrl` in the view |
| Server reports execution not found | Key invalidated, session lost, or repository lacks the snapshot | Check session, execution lifecycle, retention, and repository logs |
| Key is valid but event does not advance state | Wrong event ID, missing transition, or validation failure | Check `_eventId`, active state, binder/validator |
| Error after pressing Back and submitting | Old snapshot was evicted or repo lacks required history | Check repository type and snapshot limits |
| Errors occur only after deploy | Flow/serialized object mismatch or lost sessions | Check deploy version, compatibility, session migration |
| Errors occur only on one node | Sticky session, replication, or session store inconsistency | Compare receiving node, session ID, and store state |
| Two tabs behave inconsistently | Both tabs share key/snapshot or exceed execution limit | Test new tab vs. duplicated tab and concurrent resume |
| Confirm creates two orders | Retry or two events triggered side effects concurrently | Add idempotency/unique constraint protection in service |

To trace a failure, record **flow ID, trace/correlation ID, state, event, and repository lookup status** at a diagnostic level, while limiting raw execution keys and personal data in general logs.

### 10.1. Separating "Execution Not Found" from "Did Not Advance"

These two situations are frequently confused:

**Execution not found:** the request could not restore an execution object to process. Investigate key handling, session, repository, snapshots, or compatibility.

**Restored, but did not advance:** the framework found the execution and active state, yet the event was invalid, binding/validation failed, or an action threw an exception. Investigate events, transitions, form model, services, and exception handling.

Separating these categories keeps you from tweaking snapshot settings when the real issue is validation, or editing transitions when the session expired.

## 11. Testing Execution Keys Systematically

Test both the **valid lifecycle** and **state-loss conditions**:

| Test Case | Action | Expected Behavior |
| --- | --- | --- |
| Fresh launch | Hit start URL with no key | Creates a new execution at initial state |
| Valid resume | Use URL/key from view, send `next` event | Restores right execution, binds/validates, and transitions |
| Two executions | Open two start URLs in one session | Each flow keeps separate data per repository capabilities |
| Non-existent key | Send a fake or unissued key | Fails cleanly in a controlled way, never picks another execution |
| Expired session | Launch, clear/expire session, submit old key | No data leak; offers restart or draft recovery path |
| Old snapshot | Keep URL from earlier view, advance multiple steps, re-submit | Matches configured retention policy |
| Flow completion | Confirm to end-state then try old key | Cannot depend on resuming after execution ends |
| Race condition | Send two near-simultaneous events with same key | No business corruption or unintended duplicate data |
| Rolling deploy | Create execution then switch version in staging | Loss/recovery matches chosen compatibility policy |

### 11.1. Manual Browser Walkthrough

1. Open incognito window A and visit `/booking`; note the continuation URL provided in the form.
2. Enter data and submit `next`; verify the next page retains the prior data.
3. Open a new tab using the **start URL** in the same window; confirm the new journey does not accidentally reuse data from the old execution.
4. Copy window A's continuation URL into incognito window B with a **different session**; observe how the application refuses to continue when the repository does not recognize the key/session.
5. Return to A and finish the flow; try submitting an event from the old form to verify the app handles invalidated keys safely.

Never hardcode `e1s1` in tests; capture the key just generated by the system. In automated tests, separate flow-execution testing from HTTP session/cookie and URL testing so failures are easy to isolate.

### 11.2. Testing Post-Error Data Recovery

Suppose a registration flow has 6 steps and the user loses their session at step 5. If all data lived only in `flowScope`, once the key becomes invalid you cannot assume the data reappears on its own. A recovery design might:

- Save valid drafts through a service into a database at business milestones, with an ID and owner.
- After session expiration, let the user re-authenticate and open a **new flow** taking the draft ID as input.
- Reload the saved data and verify ownership and version before resuming.
- Guard final confirmation against duplicates using data constraints/idempotency.

This preserves durable business state without requiring execution keys to live forever.

## 12. Practice Exercises

### Exercise 1 — Classify Identifiers

An application has `flowId=checkout`, session cookie `JSESSIONID=ABC`, continuation URL `/checkout?execution=e3s4`, event `confirm`, and order `ORD-501`.

Identify:

- Value selecting the **blueprint**: `checkout`.
- Value identifying the **HTTP session**: cookie `JSESSIONID=ABC`.
- Value used by the framework to locate the **saved execution/snapshot**: `e3s4`.
- Value selecting the **transition**: `confirm`.
- Value used to query the **durable order**: `ORD-501`.

Do not infer a `review` state or order ownership from the string `e3s4`.

### Exercise 2 — Spot the Bug in the Form

The flow is at state `review`, but the JSP view uses:

```jsp
<form method="post" action="/app/checkout">
    <button type="submit" name="_eventId_confirm">
        Confirm
    </button>
</form>
```

**Question:** Why does this risk launching a new flow, and how should it be fixed?

**Answer:** `/app/checkout` may be the start URL and carries no key to resume the execution currently at `review`. In a JSP integration where the framework variable is available, use:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_confirm">
        Confirm
    </button>
</form>
```

Also include CSRF tokens, validation, and authorization checks per application configuration. Never hardcode `execution=e3s4`.

### Exercise 3 — Old Snapshot

A user is at step 4, clicks the browser Back button to step 2's page, and submits `next`. What can happen?

**Answer:** If the repository still holds a snapshot for step 2 and allows restoring it, the request may be processed from that older state. If the snapshot was evicted or the repository does not support it, the request may error. Never rely on browser Back to undo already-committed transactions.

### Exercise 4 — Multi-Node Deployment

A flow launches on node A and saves its execution in node A's local HTTP session. A subsequent request carrying the same execution key hits node B, which does not have that session.

**Question:** Is the execution key enough for node B to reconstruct the data on its own?

**Answer:** No. Node B must have access to the repository/session holding the state, via session affinity, replication, or a suitable shared store. The key string by itself does not typically carry the full execution object graph.

## 13. Key Takeaways

- **Flow definition ID** selects the blueprint; **execution key** lets the framework find the saved run; **event ID** selects an action in the active state.
- Keys typically appear in continuation URLs as the `execution` parameter, but **format and interpretation depend on implementation**. Treat keys as opaque tokens—do not parse or forge them.
- A repository may keep only the current execution or multiple snapshots. **Old keys work only while the execution/snapshot remains valid** in the corresponding session and repository.
- State restored from an execution includes active state, scopes, and resume metadata; a **business ID** should be stored independently if results must be accessed long-term.
- When troubleshooting, separate **execution not found** errors from **resumed but event/binding/validation failed** errors.
- Designing multi-step flows requires considering session timeouts, Back/Refresh, multiple tabs, clustering, retries, authorization, CSRF, and business recovery after an execution is gone.
