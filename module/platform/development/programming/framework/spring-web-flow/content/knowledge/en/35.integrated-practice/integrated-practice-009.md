# Recovering the User Experience After Session or Execution Expiration

During a multi-step checkout journey, users may leave a screen open for too long, sign in again, return to a stale tab, or submit a form after the execution has already ended. A technical error page disorients them; silently restarting the flow and replaying the final confirmation command can trigger unintended business outcomes.

This exercise belongs to the **Integrated Practice** chapter of the **SPRING_WEB_FLOW** module. You will design a recovery path spanning Spring MVC, the flow handler, authentication, CSRF, durable drafts, and testing. The goal is for users to see what data remains, choose their next step, and never accidentally re-execute the final operation.

## 1. Problem Statement and Experience Contract

Build a checkout journey consisting of:

```text
edit → review → submit → completed
  └──────── cancel ─────→ cancelled
```

The application supports user accounts and persists drafts outside the HTTP session. When an old execution can no longer be resumed, the product adopts this contract:

| Situation | What the User Receives |
| --- | --- |
| Execution lost while still logged in | Notice page stating the current journey cannot resume; offers a link to drafts |
| Session/authentication lost | Recovery path routes through login, then to the account's drafts or results list |
| Valid draft exists | User explicitly launches a new execution from saved data |
| Order already created from draft | Redirects to the existing result; does not ask to recreate the order |
| No saved draft | Explains recovery limits and lets the user start a fresh journey |
| Storage error or unknown deserialization failure | Handled as a technical error, preserving a correlation ID for investigation |

In this exercise, "expired execution" is a UX-level term for an execution that can no longer be used. The root cause may be session expiration, execution eviction from the repository, or a missing history snapshot; they do not necessarily share a single timer.

### Key Acceptance Criteria

1. Requests from a stale page never present a stack trace to the user.
2. The recovery path never replays an old confirmation POST.
3. Persisted data is clearly distinguished from unsaved text sitting only in the browser UI.
4. Re-authenticating does not blindly redirect back to a URL carrying a lost execution key.
5. An already-completed order request never creates a second order when the user recovers or retries.
6. Read permissions on drafts and orders are checked against the currently authenticated user.

This is the contract of this practice exercise, not fully automatic behavior provided out of the box by Spring Web Flow.

## 2. Separating Session, Execution, Draft, and Business Outcome

| Component | Lifecycle | Role During Recovery |
| --- | --- | --- |
| HTTP session | Governed by the active session/auth mechanism | May be lost along with conversation data stored in session |
| Flow execution | A single run of the journey | Once lost, cannot be assumed reconstructible from its key alone |
| Snapshot | A saved state checkpoint for an execution | May be evicted even while the execution remains active |
| Draft | Governed by the application's durable persistence policy | Data source for starting a fresh execution |
| Order/business command | Governed by the business contract | Authoritative proof of whether side effects already occurred |

[NoSuchFlowExecutionException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/NoSuchFlowExecutionException.html) indicates the execution was not found. [SnapshotNotFoundException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/snapshot/SnapshotNotFoundException.html) indicates the snapshot was not found. Do not collapse both into a definitive conclusion that the user's login session timed out.

Desired recovery flow:

```mermaid
flowchart TD
    A[Request from stale screen] --> B{Can still resume?}
    B -->|Yes| C[Resume current execution]
    B -->|No| D[Neutral recovery page]
    D --> E{Still authenticated?}
    E -->|No| F[Sign in]
    E -->|Yes| G[Look up drafts and results]
    F --> G
    G --> H{Business state}
    H -->|Already completed| I[Open existing order]
    H -->|Valid draft| J[User chooses to resume]
    J --> K[New execution from draft]
    H -->|Not recoverable| L[Start fresh per user choice]
```

The new execution receives a new key and initializes via valid input. It is not an old snapshot revived by rewriting keys in the URL.

## 3. Preparing Durable Data for the Exercise

Design a draft with minimal fields:

```text
CheckoutDraft
    draftId
    ownerId
    status: EDITABLE | SUBMITTED | EXPIRED
    version
    recipientName
    deliveryAddress
    submitRequestId
    orderId once order is created
    savedAt
    expiresAt per application policy
```

The statuses and field names above are an illustrative application model.

`submitRequestId` is a stable identifier for the business request being confirmed. When opening a new execution to continue **that same request**, the service reuses the server-stored identifier rather than generating a new deduplication key on every Confirm click or every resume callback.

If the user alters content enough to form a distinct business request, rules for issuing a new identifier must be explicitly designed. Never reuse the same key across different payloads and silently return an old result.

### Draft Save Checkpoints

In this exercise, the draft is persisted when the user submits valid data from `edit` to `review`. Text typed after the last save checkpoint is not guaranteed to exist on the server.

Appropriate notice:

> You can continue from your last saved checkpoint. Unsaved changes may need to be re-entered.

Never promise full form restoration if the system only saves at explicit checkpoints. If you want autosave, define a separate contract for save acknowledgments, versioning, save failures, and when to display "Saved".

The draft should not store request/context objects, connections, or sensitive payment details unnecessary for recovery. Keep only the data needed to resume the task per product requirements.

## 4. Designing HTTP Routes

Choose illustrative routes:

| Route | Responsibility |
| --- | --- |
| `/checkout?draftId=...` | Launches flow with draft input, verifies permissions server-side |
| `/journey-unavailable` | Neutral recovery page, independent of any old execution |
| `/account/drafts` | List of drafts/results belonging to the authenticated account |
| `POST /account/drafts/{id}/resume` | Re-checks status and selects the continuation path |
| `/orders/{orderId}` | Displays existing order result, checks read permissions |

The recovery page does not need to keep the execution key in the query string. Nor does it need to know which draft belongs to the viewer if the session is gone.

A flash attribute stored in the old session is not a reliable sole source for post-timeout notices. The neutral recovery page must render cleanly even when no message survives from the prior session.

### Recovery Page Content

Example copy aligned with the exercise contract:

```text
Unable to Continue This Journey

The page you are viewing is no longer linked to an active journey.
You can view your saved drafts and completed orders.
Unsaved changes may need to be re-entered.

[View Drafts and Results]
[Start a New Order]
```

The first button leads to an authenticated account area. If the user needs to sign in, the post-login destination is this valid lookup area—never the old confirmation POST or stale execution URL.

Do not surface exception class names, snapshot terminology, or repository internals in the main screen copy. A correlation ID can be displayed when support needs to trace incidents.

## 5. Handling Execution Access Errors in the Flow Handler

[FlowHandlerAdapter API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html) includes default restart handling when encountering `NoSuchFlowExecutionException`. In this exercise, we need a recovery route with explicit user choices, so the handler redirects to the neutral page.

Handler example with Jakarta Servlet:

```java
package example.checkout;

import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.webflow.core.FlowException;
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.execution.repository.NoSuchFlowExecutionException;
import org.springframework.webflow.execution.repository.snapshot.SnapshotNotFoundException;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public final class CheckoutFlowHandler extends AbstractFlowHandler {

    @Override
    public String getFlowId() {
        return "checkout";
    }

    @Override
    public String handleException(FlowException exception,
                                  HttpServletRequest request,
                                  HttpServletResponse response) {
        if (isUnavailableExecution(exception)) {
            return "contextRelative:/journey-unavailable";
        }
        return null;
    }

    @Override
    public String handleExecutionOutcome(FlowExecutionOutcome outcome,
                                         HttpServletRequest request,
                                         HttpServletResponse response) {
        if ("completed".equals(outcome.getId())) {
            Long orderId = outcome.getOutput().getRequired("orderId", Long.class);
            return "contextRelative:/orders/" + orderId;
        }
        if ("cancelled".equals(outcome.getId())) {
            return "contextRelative:/account/drafts";
        }
        throw new IllegalStateException("Unsupported checkout outcome");
    }

    private boolean isUnavailableExecution(Throwable failure) {
        Set<Throwable> visited = Collections.newSetFromMap(
                new IdentityHashMap<Throwable, Boolean>());
        for (Throwable current = failure;
             current != null && visited.add(current);
             current = current.getCause()) {
            if (current instanceof NoSuchFlowExecutionException
                    || current instanceof SnapshotNotFoundException) {
                return true;
            }
        }
        return false;
    }
}
```

Key points to understand:

- It walks the cause chain to recognize snapshot errors wrapped inside restoration failures.
- Never assume every `FlowExecutionRestorationFailureException` is an expiration; deserialization or repository failures need technical investigation.
- The handler never calls the order-creation service, never replays the old POST to continue, and never forwards confirmation events to a new execution.
- The success outcome routes to a durable result; the order page controller must still verify read permissions.
- `return null` delegates handling to the adapter or downstream error mechanism; it does not mean all other errors are automatically resolved.

Register the handler under the flow ID matching your application's mapping, for example configuring `FlowHandlerMapping` with a bean named `checkout`:

```xml
<bean name="checkout" class="example.checkout.CheckoutFlowHandler" />
```

You also need the flow registry, executor, handler mapping/adapter, and view resolver active in MVC. [AbstractFlowHandler API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/AbstractFlowHandler.html) is the reference for customizable methods.

The handler above does not catch errors at every layer. If a security filter rejects the request before invoking the flow adapter, configure an appropriate policy at the security layer.

## 6. Handling Lost Sessions, Authentication, and CSRF

Two paths require separate testing:

```text
Request reaches flow adapter → execution lookup failure → flow handler.
Request blocked by security filter → security entry point / access-denied handler.
```

[Spring Security — CSRF and Session Timeouts](https://docs.spring.io/spring-security/reference/7.0/servlet/exploits/csrf.html) explains cases where session-bound tokens become invalid and how to customize CSRF error handling. Thus, adding Web Flow's `handleException` alone does not cover POSTs from stale forms after session timeout.

In this exercise, the security configuration must satisfy the contract:

- Unauthenticated: direct the user through the login flow designed for recovery.
- Unverified CSRF: block write actions; give feedback so the user can reopen a fresh page.
- Insufficient permissions: enforce the appropriate access-denied policy rather than labeling everything "session expired".

A CSRF failure does not prove the session timed out. A neutral message such as "Unable to verify the request from the current page" is more accurate when the only evidence is an invalid token.

### Do Not Replay Confirmation Commands After Login

Check whether a request cache, success handler, or frontend code saves and automatically replays the stale request. The post-login destination in the recovery scenario should be a chosen GET page, such as `/account/drafts`, letting the user decide the next step.

If the application has multiple login paths, apply this rule to the recovery flow and verify other paths against their own contracts. Avoid accidentally redirecting every unrelated login in the system back to drafts.

With Ajax, recovery responses must be understood clearly by the frontend. An HTTP client silently following a redirect to the login page does not mean the browser window navigated; avoid injecting login HTML into a form container and continuing to submit with stale keys.

## 7. Serving the Recovery Page via Flow-Independent MVC

Minimal controller:

```java
package example.checkout;

import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public final class JourneyRecoveryController {

    @GetMapping("/journey-unavailable")
    public String unavailable() {
        return "recovery/journey-unavailable";
    }
}
```

The `recovery/journey-unavailable` view is an application resource resolved by the view resolver. This page must not call `getFlowScope()` or read an active flow session because the old execution may no longer exist.

Access rules on the neutral notice page must allow users to reach the recovery path per contract while exposing no account data prior to authentication. Drafts and orders are loaded only through authenticated, authorized routes.

If the target page itself requires an old session that no longer exists, users can get trapped in a redirect loop. Tests must follow the full redirect chain until reaching a usable screen.

## 8. Deciding How to Resume from Server-Side Data

After the user opens the list and selects a draft, the resume endpoint must reload data scoped to the current account. Never trust `draftId`, `orderId`, `status`, or `ownerId` from a form submission alone.

Application service pseudocode:

```text
assessResume(currentUser, draftId):
    load draft within currentUser's access scope
    if unauthorized or not found:
        return application not-found/access-denied policy
    if completed order already exists:
        return SHOW_EXISTING_ORDER(orderId)
    if command is in-flight with no final result yet:
        return SHOW_PROCESSING_STATUS
    if draft has expired:
        return SHOW_EXPIRED_DRAFT
    if still editable:
        return START_NEW_EXECUTION(draftId, currentVersion)
```

`SHOW_PROCESSING_STATUS` is needed if the business operation is asynchronous or in an indeterminate state. Never route the user back to Confirm merely because an earlier response was lost.

Based on the service decision, the MVC layer routes to the matching internal destination. The decision target must never be an arbitrary URL supplied by the client.

### Re-Checking at Launch Time

Between viewing the list and launching the flow, another tab may have created the order or modified the draft. The service invoked in the flow's `on-start` must re-verify permissions and status as well.

If the state changed in the meantime, return the outcome or route matching business rules. Never treat an earlier controller check as proof that subsequent actions remain valid.

## 9. Launching a New Execution from a Draft

Illustrative XML for the main path once the service confirms the draft is still editable:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="edit">

    <input name="draftId" type="string" required="true" />

    <on-start>
        <evaluate expression="draftService.openForCurrentUser(draftId)"
                  result="flowScope.checkoutForm" />
    </on-start>

    <view-state id="edit" model="checkoutForm">
        <binder>
            <binding property="recipientName" />
            <binding property="deliveryAddress" />
        </binder>
        <transition on="next" to="review">
            <evaluate expression="draftService.saveForCurrentUser(checkoutForm)"
                      result="flowScope.checkoutForm" />
        </transition>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="review" model="checkoutForm">
        <transition on="revise" to="edit"
                    bind="false" validate="false" />
        <transition on="confirm" to="submit" bind="false" />
    </view-state>

    <action-state id="submit">
        <evaluate expression="checkoutService.placeOrderForCurrentUser(checkoutForm.draftId, checkoutForm.draftVersion)"
                  result="flowScope.orderId" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed">
        <output name="orderId" value="flowScope.orderId" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

This is a flow definition example, not a complete application. You must supply views, forms, validators, both services, MVC configuration, and error/business-outcome handling. Service contracts in the example:

| Method | Required Responsibility |
| --- | --- |
| `openForCurrentUser(draftId)` | Verify current user, permissions, and status; return form populated from persisted data |
| `saveForCurrentUser(form)` | Re-check permissions/version, persist valid data, and return form with updated version |
| `placeOrderForCurrentUser(draftId, draftVersion)` | Use server-side data and request key; return `Long orderId` under deduplication rules |

Resolving the current user in the service requires a concrete implementation, such as via the application's security mechanism; it is not a built-in Spring Web Flow API.

The binding whitelist in `edit` prevents clients from overwriting properties such as `draftId`, version, or request keys. Nevertheless, permission and consistency checks in the service layer remain mandatory.

Input, scope, binding, and output mechanisms are documented in the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html). Here, the draft serves as the initialization source; scopes retain the new execution's state across subsequent steps.

### Do Not Jump Straight to the Final State

After recovery, the user needs to review data and conditions that may have changed, such as prices, inventory, or delivery terms. The draft reduces re-typing; it does not blindly preserve every business condition from when the previous session was active.

If product requirements allow resuming at a step other than `edit`, define and test an explicit initialization rule. Never accept `stateId=submit` from a URL and bypass earlier checks.

## 10. Handling Orders Created When the Response Was Lost

This is the most critical scenario in the exercise:

```text
Client submits confirm.
Server creates the order and records the outcome.
Response is lost or navigation state fails to persist.
User returns to the old form and hits an execution error.
```

A sound recovery path never claims "order was not created" merely because the flow could not be restored.

Illustrative rules for the order-creation service:

| Server State | Behavior |
| --- | --- |
| Request already has a valid outcome | Return the same `orderId` after verifying permissions and request identity |
| Draft valid, version matches, not yet processed | Execute inside a transaction and record the deduplication outcome |
| Version or payload conflict | Reject with conflict error, instruct user to reload data |
| External payment outcome unknown | Reconcile/display processing status per design; never auto-charge again |

Unique constraints or idempotency mechanisms must live at the corresponding business entity level. A `boolean alreadySubmitted` in a singleton, a session attribute, or disabling the Confirm button is insufficient across multiple tabs, restarts, and lost sessions.

Draft and outcome records must update consistently according to your persistence strategy. When external services are involved, define explicit in-progress recording, reconciliation, and completion semantics; never assume a local database transaction wraps remote network calls.

## 11. Simulating Lost Sessions and Lost Executions Separately

Prepare test fixtures with distinct IDs:

```text
User U1 owns D1: saved EDITABLE draft.
U1 owns D2: SUBMITTED draft with orderId.
User U2 owns D3.
D4 is expired per draft policy.
```

### Scenario A: Session No Longer Valid

1. U1 logs in, opens D1, and advances to `review`.
2. Verify data is durably persisted.
3. Test infrastructure invalidates the server-side session.
4. Stay on the stale page and click Confirm.
5. Follow the actual security/flow response to the recovery path.
6. Log in if prompted, open the drafts list.
7. Select D1 and launch a new execution.
8. Verify saved data and confirm no order was created before the user confirms again.

Controlled invalidation tests the consequences of an invalid session. If you need to test real idle timeouts, add a test allowing the container/session store to expire naturally; do not treat both tests as identical.

### Scenario B: Execution Lost While Still Logged In

1. U1 opens D1 in a flow.
2. Test infrastructure removes the corresponding execution while keeping authentication valid.
3. Submit from the stale page.
4. Verify arrival at the recovery page without forcing an uncontracted re-login.
5. Open D1 in a new execution and verify saved data.

Manipulate the repository only via proper fixtures or test tools. Never forge arbitrary keys in a string and treat that as reproducing an expired execution.

### Scenario C: Stale Snapshot Missing

Configure a fixture where an older history point is evicted or invalidated, then submit a request from that screen. Verify the chosen recovery experience triggers, and confirm telemetry distinguishes snapshot loss from session loss.

### Scenario D: Outcome Already Exists

Let the order-creation service succeed, then simulate a lost response. When the user follows the recovery path, open D2's result or query by recorded request; confirm the same order is shown and no duplicate payment command is issued.

## 12. Test Suite from Unit to Browser

| Layer | What to Verify |
| --- | --- |
| Handler unit tests | Recognizes `NoSuchFlowExecution`/snapshot causes without misclassifying unrelated technical errors |
| Unit/service | Permissions, draft status, version, and resume-vs-existing-outcome decisions |
| Flow tests | Input loads form properly, binding/validation, final outcomes/outputs |
| MVC & security integration | Filters, handler, recovery page, post-login redirect, and CSRF |
| Browser | Stale forms, Back/Refresh, new tabs, and user genuinely reaching a usable screen |
| Business/data | Zero duplicate outcomes; data and permissions remain valid after recovery |

Pseudocode for a successful recovery test:

```text
given D1 owned by U1, saved recipient = "An Nguyễn"
and U1 is reviewing D1 in execution E1
when U1's session is invalidated
and U1 submits confirm from the stale form
then the UI follows the chosen recovery path
and the order count for D1's request remains 0

when U1 logs in and chooses to resume D1
then a new execution E2 starts independently of E1
and the form shows recipient = "An Nguyễn" from saved data
and the submit action has not run yet

when U1 reviews and confirms along the new valid flow
then E2 ends with outcome completed
and output contains the expected orderId
and the order count for this request equals 1
```

Implement the pseudocode above using your project's test tools. Never try to prove E1 differs from E2 solely because the snapshot portion of the key changed; obtain proof via execution inspection or actual fresh launches.

### Rejection Cases That Must Not Be Skipped

- U1 supplies D3's ID owned by U2: cannot read that draft's data.
- D1 updated in another tab: stale version never overwrites newer changes.
- D4 expired: never silently turns back into a valid draft.
- Deserialization error is not snapshot loss: stays on technical error handling path.
- Draft store temporarily unavailable: never creates an order from unverified data.
- Stale CSRF token: write remains blocked and user has a path to open a fresh page.

Examples in this guide have not been executed against your repository. When implementing the exercise, use your project's test runner, Servlet namespace, and Spring version.

## 13. Back, Refresh, and Multiple Tabs After Recovery

A solid recovery path must behave properly even when users act out of sequence.

| Action | Expected Behavior per Contract |
| --- | --- |
| Refresh recovery page | Page continues rendering cleanly without the old execution |
| Back from recovery page to old form and submit | Handled safely without replaying business actions |
| Open recovery link in a new tab | Reaches valid list after authentication |
| Two tabs open D1 simultaneously | Version/deduplication rules enforced in service regardless of tab count |
| One tab created the order, second tab clicks resume | Receives existing order or conflict per contract |
| Logout then log in as another account | Never restores the previous account's drafts |

When multiple executions point to the same draft, flow scope isolates navigation models but does not coordinate concurrent writes to shared durable data. Versioning or equivalent concurrency control must live at the draft persistence layer.

Closing a browser tab is not a reliable signal to clean up all server resources. Execution, session, and draft lifecycles each require explicit eviction policies.

## 14. Observing Recovery Quality

Record events per application conventions, for example:

```text
flow_unavailable_detected
recovery_page_shown
recovery_login_completed
draft_resume_requested
new_execution_started_from_draft
existing_order_shown
recovery_failed
```

These are illustrative event names, not built-in framework callbacks.

Each event should include a correlation ID and failure category when identified. Avoid using raw keys/session IDs as metric labels or logging full forms.

Metrics to monitor include the rate of users entering the recovery page who complete their task, recovery failure rates by cause, and prevented duplicate business outcomes. Never treat fewer exceptions via silent restarts as success if users silently lose data.

Displaying the last-saved timestamp helps users understand where they are resuming from. That timestamp must come from the confirmed server save, not merely page render time or last keystroke.

## 15. Exercise Implementation Roadmap

### Step 1: Define the Contract

Document outcomes for lost sessions, lost executions, missing snapshots, expired drafts, and existing orders. Lock down post-login destinations and data-recovery guarantees.

### Step 2: Design the Draft Service

Implement access checks, versioned saves, checkpoints, and resume decisions. Define the business request key, existing-result lookup, and in-progress handling.

### Step 3: Build an Independent Recovery Page

Ensure the page renders with no active flow and no stale-session data. Subsequent links route through server-verified data.

### Step 4: Wire the Error Boundaries

Register the flow handler and configure auth/CSRF handling for stale forms. Check whether any filter intercepts requests before the handler and how Ajax frontends interpret responses.

### Step 5: Launch Fresh Executions from Saved Data

Have the flow accept draft inputs, reload and re-verify data server-side. Users review current conditions before confirming.

### Step 6: Complete the Regression Suite

Run Scenarios A–D plus Back, Refresh, multi-tab, and cross-account tests. Verify views, state/outcome/output, and business records at every layer.

In a real application, completion requires evidence from passing integration tests covering both user journeys and business outcomes.

## 16. Evaluation Criteria

| Criterion | Passing Evidence |
| --- | --- |
| Clear UX | User understands the old journey cannot continue and sees next actions |
| Clean boundary | Recovery page requires no active execution or old session |
| Accurate data | Restores only from persisted checkpoints within current permissions |
| No replay | Login/recovery never auto-resends stale confirm commands |
| Business deduplication | Existing outcomes are recognized; zero duplicate side effects |
| Full integration | Security, MVC, flow handler, and Ajax tested end-to-end |
| Concurrency | Versioning and multiple tabs never drop updates or leak data |
| Debuggability | Preserves distinction between lost state and technical failures |

## 17. Self-Check Questions

**Why shouldn't the recovery page read flow scope?**

Because the execution or active flow session may be gone. The recovery page must work independently of lost state.

**Does logging in again bring the old execution back?**

Not by default. This exercise launches a new execution from a durable draft after checking permissions and status.

**Why check existing business outcomes before letting the user confirm again?**

Because the earlier request may have already created the order or payment even though the client lost the response and the flow could not continue.

**Can every CSRF error be classified as a session timeout?**

No. Unverified CSRF and expired sessions are related signals, not identical causes.

**Does an old form still visible on screen prove its data was saved?**

No. You must distinguish local browser state from checkpoints confirmed and persisted by the server.

## 18. Reference Documentation

- [FlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html): handling flows and lookup failures at the MVC boundary.
- [AbstractFlowHandler](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/AbstractFlowHandler.html): customizing exceptions and outcomes.
- [NoSuchFlowExecutionException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/NoSuchFlowExecutionException.html): execution not found.
- [SnapshotNotFoundException](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/snapshot/SnapshotNotFoundException.html): snapshot no longer present.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/7.0/servlet/exploits/csrf.html): CSRF handling and session timeout behavior.
- [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html): input/output, scopes, binding, validation, and MVC integration.

Links using `current` may shift across releases. The service, route, and data structures here are illustrative designs; align them with your actual dependency versions, security contracts, and repository configuration.
