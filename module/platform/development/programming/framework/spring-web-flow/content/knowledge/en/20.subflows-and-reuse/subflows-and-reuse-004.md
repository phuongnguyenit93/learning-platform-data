# Parent Flow Pauses While Child Flow Is Active in Spring Web Flow

Suppose a user is completing a service registration form. After entering contact details, the system requires verifying their email address with an OTP code. While the user enters the code, the registration wizard **must not automatically advance** to the payment screen; yet the data already entered in the wizard must not vanish either. After successful verification or cancellation, the user must return to the exact spot where the parent flow was waiting.

This is the core behavior of a **subflow** in Spring Web Flow (`SPRING_WEB_FLOW`): when a `subflow-state` invokes a child flow, **the parent flow pauses at the calling state**, the child flow becomes the active flow, and then returns a result so the parent flow can resume. This mechanism models multi-step web journeys using clear states, events, and transitions, while reusing verification, address selection, terms acceptance, or approval workflows across multiple flows.

This lesson belongs to the **Subflows and Reuse** chapter and focuses directly on when the parent pauses, how events are dispatched to the child, scope management, and the lifecycle of returning to the parent; the examples tie into form binding, validation, Spring MVC, security, and execution recovery.

**Learning outcomes:** After this lesson, you will be able to:

- Explain why the parent flow **pauses** while `FlowExecution` remains running.
- Describe the `FlowSession` stack when pushing a subflow and popping it upon completion.
- Write `<subflow-state>`, pass `<input>`, and receive outcomes and `<output>` via parent transitions.
- Distinguish events belonging to the child flow from events/transitions of the parent flow.
- Preserve the parent's form model across multiple requests without confusing the two flows' `flowScope`s.
- Design success, cancel, reject, error, and timeout branches without leaking data or repeating operations.
- Test the active state, back/refresh behavior, multiple tabs, and access permissions.

## 1. What Does "Pausing the Parent Flow" Mean Exactly?

When a parent flow enters a regular state such as `view-state contact`, it waits for the user to submit the next event. If a transition leads to a **`subflow-state`**, Web Flow starts a **child flow session** within the same logical execution.

At this point, three things must be distinguished:

1. **The parent flow still exists:** data such as the partially filled form and the parent's `verifyContact` state remain stored in the execution context.
2. **The parent flow does not advance its own transitions:** it is waiting for the child flow to terminate and return a matching outcome.
3. **The child flow is active:** subsequent events are resolved inside the state machine of the child flow at the top of the stack.

Therefore, **pausing the parent flow does not pause the entire web application, block an HTTP thread, or hold a database transaction open**. While the user sees the code-entry form in the child flow, the server can still return the HTTP response and finish the request normally. The next HTTP request will resume `FlowExecution` and continue the active flow session.

| Concept | Before Calling Subflow | While Child Flow Is Active | After Child Completes |
| --- | --- | --- | --- |
| `FlowExecution` | Running parent flow | Still the same logical execution | Continues running parent |
| Active `FlowSession` | Parent session | Child session | Parent session |
| Parent state | `contact` or prior state | `subflow-state verifyContact` | Target state of the outcome transition |
| Child state | No child session yet | For example `enterCode` | Child session ends |
| Parent's `flowScope` | Holds parent data | Remains intact, not automatically cleared | Preserved to continue the wizard |
| Child's `flowScope` | Does not exist yet | Holds child-specific data | Ends with child session lifecycle |

### Diagram of a Call and Return Cycle

```mermaid
flowchart LR
    A["Parent: view-state contact"] -->|Event next| B["Parent: subflow-state verifyContact"]
    B -->|Push child FlowSession| C["Child: view-state enterCode"]
    C -->|Event verify| D["Child: check code"]
    D -->|Invalid| C
    D -->|Valid| E["Child: end-state verified"]
    C -->|Event cancel| F["Child: end-state cancelled"]
    E -->|Output + pop| G["Parent: transition on=verified"]
    F -->|Pop| H["Parent: transition on=cancelled"]
    G --> I["Parent: view-state review"]
    H --> A
```

The system does not spawn a separate thread for a subflow. A child flow is still **part of the same journey**, simply isolated by definition, session, state, and data contract.

## 2. The `FlowSession` Stack: Who Is Entitled to Receive Events?

Spring Web Flow distinguishes:

- **Flow definition:** the reusable blueprint of states/transitions.
- **FlowExecution:** a specific run with an execution key and state spanning multiple HTTP requests.
- **FlowSession:** an active instance of a flow definition inside an execution.
- **Flow-session stack:** a stack of nested flow sessions; the session at the top is the active one.

Before calling the child flow:

```text
FlowExecution X
  conversationScope
  stack (bottom → top):
    [registration]  ← active; state = contact
```

While calling the child flow:

```text
FlowExecution X
  conversationScope
  stack (bottom → top):
    [registration]        state = verifyContact; waiting
    [contactVerification] state = enterCode; active
```

After the child flow finishes with `verified`:

```text
FlowExecution X
  conversationScope
  stack (bottom → top):
    [registration]  ← active; state = review
```

**Push:** Web Flow enters `subflow-state`, evaluates inputs, starts the child session, and places that session on top of the stack.

**Pop:** The child flow reaches an `end-state`; outputs/outcome are returned, the child session ends and is removed from the stack. The parent session becomes active again to process the transition matching that outcome.

This model follows **LIFO — last in, first out**. If `contactVerification` in turn calls a `captchaCheck` flow, the stack becomes `[registration, contactVerification, captchaCheck]`. `captchaCheck` must complete before `contactVerification` can resume normally and eventually return a result to `registration`.

### Not Two Flows Handling Two Events Simultaneously

Suppose `registration` has a `on="pay"` transition in state `review`. While the active session is `contactVerification.enterCode`, a client attempting to send `_eventId=pay` does not cause the parent flow to bypass the subflow and jump to payment. Web Flow processes events in the context of the **active state**; a valid transition must exist in that state.

Accordingly, do not design the front end to fire parent events while a subflow is waiting for a code. Let the child flow return an explicit **outcome**; the parent then decides the next step.

## 3. Parent Flow Example: Pausing at `subflow-state`

Suppose parent flow `registration` receives `registrationId`, loads the draft, collects contact info, and starts the `contactVerification` child flow.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="registrationId" type="java.lang.Long" required="true" />
    <var name="contactForm" class="com.example.registration.ContactForm" />

    <on-start>
        <evaluate expression="registrationService.requireEditableDraft(registrationId)"
                  result="flowScope.draft" />
    </on-start>

    <view-state id="contact"
                view="registration/contact"
                model="contactForm">
        <binder>
            <binding property="email" required="true" />
            <binding property="phone" />
        </binder>

        <transition on="next" to="verifyContact" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <subflow-state id="verifyContact" subflow="contactVerification">
        <input name="email" value="contactForm.email" />

        <transition on="verified" to="review">
            <set name="flowScope.verificationReceipt"
                 value="currentEvent.attributes.verificationReceipt" />
        </transition>

        <transition on="cancelled" to="contact" />
    </subflow-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="contact" />
        <transition on="submit" to="persistRegistration" />
    </view-state>

    <action-state id="persistRegistration">
        <evaluate expression="registrationService.submit(
                                registrationId,
                                contactForm,
                                verificationReceipt)" />
        <transition on="success" to="completed" />
        <transition on="rejected" to="review" />
    </action-state>

    <end-state id="completed" view="registration/completed" />
    <end-state id="cancelled" view="registration/cancelled" />
</flow>
```

**Example scope:** `ContactForm`, the `registrationService` bean, and methods `requireEditableDraft`/`submit` are application-provided components. Validation, authorization on `registrationId`, transactions, and exception handling must be implemented. `submit` is illustrated to return `success` or `rejected` outcomes handled by the `action-state`; do not assume every exception automatically becomes a `rejected` event.

### Key Elements in the Parent Flow

| Configuration | Responsibility |
| --- | --- |
| `<view-state id="contact" model="contactForm">` | Binding/validation of data entered in the contact step |
| `<transition on="next" to="verifyContact" />` | Leaves parent's view-state to call the child flow |
| `<subflow-state id="verifyContact" subflow="contactVerification">` | **Point where parent pauses** and child session is activated |
| `<input name="email" value="contactForm.email" />` | Passes required data to the child flow |
| `<transition on="verified" to="review">` | Runs only when the child flow ends with outcome `verified` |
| `currentEvent.attributes.verificationReceipt` | Reads child flow output from the subflow completion event |
| `<transition on="cancelled" to="contact" />` | Lets parent flow return to the form when child is cancelled |

The parent's state **does not jump straight to `review` when `contact` fires the `next` event**. The parent flow first enters `verifyContact` and waits for the child flow to finish. Only after the `verified` outcome comes back is the parent's transition selected.

When the child flow is cancelled, the parent returns to `contact` and can preserve the entered `contactForm.email` in flow scope. Retaining this data **does not depend** on whether the child returns any output.

## 4. Child Flow Example: Receiving Events Until Completion

The `contactVerification` flow is responsible for taking an email address and validating a verification code. It has its own states, form, validation, and outcomes.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="email" type="java.lang.String" required="true" />
    <var name="codeForm" class="com.example.verification.CodeForm" />

    <on-start>
        <evaluate expression="verificationService.prepareChallenge(email)"
                  result="flowScope.challengeHint" />
    </on-start>

    <view-state id="enterCode"
                view="verification/enterCode"
                model="codeForm">
        <binder>
            <binding property="code" required="true" />
        </binder>

        <transition on="verify" to="checkCode" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="checkCode">
        <evaluate expression="verificationService.verify(email, codeForm.code)"
                  result="flowScope.verificationResult" />
        <transition on="success" to="decideResult" />
    </action-state>

    <decision-state id="decideResult">
        <if test="verificationResult.accepted"
            then="verified" else="enterCode" />
    </decision-state>

    <end-state id="verified">
        <output name="verificationReceipt"
                value="verificationResult.receipt" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

Types `CodeForm`, `VerificationResult`, and methods `prepareChallenge`, `verify` are defined by the application. The example assumes `verify` returns an object with getters `isAccepted()` and `getReceipt()`; if the code is wrong, `accepted=false`; if valid, `receipt` is a server-issued proof of verification. Technical failures require dedicated exception handling rather than assuming actions always return `success`. The code check path must enforce attempt limits, code expiration, resend throttling, and brute-force protection.

### While `enterCode` Is Displayed

- The active `FlowSession` is `contactVerification`, **not** `registration`.
- Form model `codeForm` belongs to the child flow's session.
- Event `verify` is resolved in the child flow's `enterCode` state.
- If form validation fails, the user stays on `enterCode`; the parent remains paused.
- If `verify` goes through `checkCode` and the result is not accepted, the decision-state routes the user back to `enterCode`; the parent **still** remains paused.
- Only when reaching `end-state verified` or `cancelled` does the child session end, allowing the parent to resume.

**Note on `prepareChallenge`:** this may be an action with side effects such as generating or sending a verification code. If the user returns to the parent flow and re-enters the subflow, `on-start` of the **new child session** may run again. The service needs idempotency/rate limiting and must not send unlimited codes just because the client repeats events.

### Child's Form Submits to the Same Active Execution

In the JSP belonging to the child flow:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="code">Verification Code</label>
    <input id="code" name="code"
           autocomplete="one-time-code" />

    <button type="submit" name="_eventId_verify" value="1">
        Verify
    </button>
    <button type="submit" name="_eventId_cancel" value="1">
        Cancel Verification
    </button>
</form>
```

`flowExecutionUrl` continues the **current `FlowExecution`**, which has the child session active. There is no need—and it would be wrong—to construct a separate launch URL for `contactVerification` to submit the code from this form. If a child flow is also designed to run standalone, its input contract and separate launch mechanism must still be managed explicitly.

With Spring Security, POST requests require a CSRF token per configuration, and verification codes must never be written to logs or URL query strings. Client-side validation only assists UX; the service must perform true code validation.

## 5. When the Child Finishes, Its Outcome Becomes a Parent Event

An `end-state` in the child flow acts as the **return point**. When the child session ends, Web Flow passes completion details up to the waiting `subflow-state` in the parent flow.

Example:

```xml
<!-- Inside child flow -->
<end-state id="verified">
    <output name="verificationReceipt"
            value="verificationResult.receipt" />
</end-state>
```

```xml
<!-- Inside parent flow -->
<subflow-state id="verifyContact" subflow="contactVerification">
    <input name="email" value="contactForm.email" />
    <transition on="verified" to="review">
        <set name="flowScope.verificationReceipt"
             value="currentEvent.attributes.verificationReceipt" />
    </transition>
    <transition on="cancelled" to="contact" />
</subflow-state>
```

Distinction:

| Element | What Information Does It Provide? |
| --- | --- |
| `end-state id="verified"` | **Outcome ID**: name of the child flow's termination result |
| `<output name="verificationReceipt" ...>` | **Output data**: proof or detailed result returned |
| `transition on="verified"` in parent | Rule selecting the next step when child returns that outcome |
| `currentEvent.attributes.verificationReceipt` | Returned data readable by the parent transition's actions |

Receiving output **does not happen by having the parent directly read the child's `flowScope` after the child has been popped**. Use explicit output contracts or intentional shared variables/context rather than relying on internal data of a terminated session.

### Timeline Before and After Child Completion

```mermaid
sequenceDiagram
    actor U as User
    participant E as FlowExecution
    participant P as Registration session (parent)
    participant C as ContactVerification session (child)
    U->>E: Event next on contact
    E->>P: Enter subflow-state verifyContact
    P->>C: Push child session, pass email
    C->>C: on-start then enterCode
    U->>E: Event verify + code
    E->>C: Bind/validate and check code
    C->>C: End-state verified + output receipt
    C-->>P: Pop child session, outcome verified
    P->>P: Receive receipt in transition
    P->>P: Move to view-state review
    E-->>U: Render review
```

This diagram is at the **lifecycle** level and does not imply every arrow is a separate HTTP request. Within a single request, Web Flow can traverse action-state/decision-state and finish the subflow before pausing at a parent view-state.

## 6. Why Must the Parent Wait Instead of Running in Parallel?

This is not merely an implementation detail; it is the subflow **orchestration contract**:

1. **Preserve business ordering:** payment cannot happen before verification finishes.
2. **Isolate logic:** the child flow handles sending codes, receiving codes, displaying errors, and retries on its own.
3. **Preserve parent context:** parent forms and data are not re-initialized just because verification is running.
4. **Receive explicit outcomes:** parent branches on `verified`/`cancelled` or other declared outcomes.
5. **Reuse:** the same verification flow can be invoked from registration, email change, or checkout if the input/output contract fits.

A subflow is **not** a mechanism for running two asynchronous tasks in parallel. If the business process needs background emails, multi-day third-party approvals, or independent callbacks, the application needs a queue/job/event architecture and persisted workflow state; never hold an HTTP thread or database transaction open waiting for a result just because of a `subflow-state`.

Similarly, the child flow's screens can let the user navigate back and forth across multiple view-states; this is still activity **within the child session**, not the parent resuming.

## 7. Scopes and Data While the Parent Is Paused

This is where most bugs occur. A single execution can contain multiple flow sessions, each with its own `flowScope`.

| Scope | Where Managed | Examples While Child Is Active |
| --- | --- | --- |
| `requestScope` | Single request processing | Temporary info of the submitted event |
| `viewScope` | Currently active view-state | Error messages on `enterCode` |
| Parent's `flowScope` | `registration` session | `contactForm`, `draft`, later `verificationReceipt` |
| Child's `flowScope` | `contactVerification` session | `codeForm`, `challengeHint`, `verificationResult` |
| `conversationScope` | Conversation containing related flow sessions | Correlation ID genuinely needing shared access |
| HTTP session | Servlet/security layer | HTTP session context, may hold multiple executions |
| Database | Committed business data | Registration record, audit record |

### Stack with Isolated Scopes

```text
FlowExecution X
│
├─ conversationScope
│  └─ correlationId
│
├─ FlowSession registration          (waiting)
│  └─ flowScope
│     ├─ contactForm.email
│     ├─ contactForm.phone
│     └─ draft
│
└─ FlowSession contactVerification   (active)
   └─ flowScope
      ├─ codeForm.code
      ├─ challengeHint
      └─ verificationResult
```

When the child session is active, `flowScope` expressions do not automatically point to the parent's scope. If the child needs the email, pass `<input name="email" value="contactForm.email" />` from the parent and declare `<input name="email" ... />` in the child. To send data back, use `<output>` and a parent transition.

**Be careful with mutable objects:** separate parent and child scopes **do not guarantee a deep copy** of objects passed as inputs. If you pass a mutable `ContactForm` and the child directly mutates its properties, the parent may observe the change through the same reference even before the child ends. When draft isolation matters:

- Pass IDs or immutable/copied DTOs.
- Put only genuinely needed fields into inputs instead of passing a massive entity.
- Return approved data via outputs.
- Import returned data into the parent only after the appropriate outcome arrives.

`conversationScope` can share context within the same conversation, but should not be used to bypass input/output contracts. Sharing too much data makes subflows hard to reuse, hard to test, and prone to unintended side effects.

## 8. Form Binding and Validation Do Not "Wake Up" the Parent

In the child's `enterCode` state, a form submitting `_eventId_verify` binds into the **child's** `codeForm`. If validation fails:

1. The child model receives type-valid data allowed by the binder.
2. The validator detects bad formatting or missing data.
3. Web Flow keeps the user on `enterCode` or handles it per error configuration.
4. The parent continues waiting at `verifyContact`.

If the code is well-formed but rejected by the verification service, the decision-state can loop back to `enterCode`. This is an **internal child transition**, not an outcome sent to the parent. The parent only resumes when the child actually enters an `end-state`.

### Child's Cancel Button Differs from Parent's Cancel Button

In the XML example, the `cancel` button in the child flow goes to `end-state id="cancelled"`. The parent receives outcome `cancelled` and transitions back to `contact`: **the overall registration has not been cancelled**.

If the business rule requires cancelling the entire journey when the user cancels verification, the parent simply defines it differently:

```xml
<transition on="cancelled" to="cancelled" />
```

Here the target `cancelled` is the **parent flow's** `end-state`. This illustrates the difference between **ending a subflow** and **ending the root execution**: the final decision belongs to the parent's transition when handling the child's outcome.

If the user needs to skip validation to cancel, `bind="false"` on the transition in the **child's** view-state is appropriate. However, when going back while preserving an entered code, distinguish `bind="false"` from `validate="false"`; disabling binding prevents capturing newly submitted values into the model.

## 9. Repeating a Subflow and the Impact of Going Back

Suppose verification succeeds and the parent moves to `review`. The user clicks `back` to `contact`, changes the email address, and clicks `next` again:

- The parent **re-enters** `subflow-state verifyContact`.
- Web Flow starts a **new child `FlowSession`** of `contactVerification`.
- The child's `on-start` may run again, creating a new code challenge.
- The old verification result in the parent's `flowScope.verificationReceipt` must be **invalidated** if the email or business conditions changed.

Do not treat the mere presence of `verificationReceipt` in the parent's scope as proof that the user just verified the **new email**. Tie the receipt to the specific target/value, expiration time, and server-verified status.

A clear way to express the policy is:

```text
contact(email=A)
  → verifyContact(A)
  → verified(A), receipt-A
  → review
  → back, change to email=B
  → verifyContact(B)
  → verified(B), receipt-B
  → review
  → submit: service verifies receipt-B applies to email=B
```

If business rules allow retaining a verification result when the user goes back **without changing the email**, the service can check whether the existing receipt is still valid instead of sending a new code. Make this decision intentionally; do not depend on whether the front end displays a `back` button.

### Browser Back vs. Flow Back Event

- The application's **Back** button fires an event matching the current transition.
- The browser's **Back/Forward** buttons move through URL history or cache; they are not `back` events automatically inferred by Web Flow.
- Refreshing a child flow's view-state normally re-renders the active URL without pushing another child session—unless the request triggers **launching a new flow** or another journey per configuration.
- Execution/snapshot keys can expire; having an old URL in the browser does not guarantee Web Flow can restore the stack.

Accordingly, Back/Refresh tests must observe HTTP requests, execution keys, active session/state, and form data in both parent and child.

## 10. Errors, Cancellation, and Recovery Before the Child Returns an Outcome

Not every failure is a normal completion result. Distinguish **controlled business outcomes** from **technical exceptions**.

| Scenario | Design Approach | Impact on Parent |
| --- | --- | --- |
| Wrong code, retries allowed | Child stays on `enterCode`, shows error and enforces attempt limit | Parent stays paused |
| User clicks Cancel Verification | Child enters `end-state cancelled` | Pop child session; parent follows `on="cancelled"` |
| Verification succeeds | Child enters `end-state verified` with output | Pop child; parent receives `verificationReceipt` and advances |
| Cannot send code due to temporary service failure | Explicit retry/expected-error branch or clear exception handling | Do not infer outcome `cancelled` automatically |
| Insufficient permission for email/account | Service denies; handle security exception | Do not allow unauthorized registration to continue |
| Execution/session expired | Request cannot resume; need recovery path | Cannot arbitrarily pop an unrecoverable stack |
| Invalid input sent by parent | Check input contract, validation, and service | Do not create a child session with guessed context |

For instance, when an explicit named business error must be returned, the child flow can define `end-state id="unavailable"`. The parent flow then defines:

```xml
<subflow-state id="verifyContact" subflow="contactVerification">
    <input name="email" value="contactForm.email" />
    <transition on="verified" to="review" />
    <transition on="cancelled" to="contact" />
    <transition on="unavailable" to="verificationUnavailable" />
</subflow-state>
```

This is a **snippet variant**; you must add `end-state unavailable` in the child flow and state `verificationUnavailable` in the parent. An unhandled exception does not automatically become an `unavailable` event; the application needs mapping/routing logic or appropriate exception handling.

### Should Service Errors Automatically "Return to Parent"?

Not always. If the error is transient and the user can retry, keeping the child flow in a retryable state preserves their intent. If the input is no longer valid, let them fix it in the parent flow. If it is a security or critical state error, reject explicitly instead of silently bypassing verification.

Give each outcome clear semantics: `verified` cannot mean "the service didn't throw an error"; `cancelled` should not be used to swallow arbitrary exceptions.

## 11. Impact on Transactions and Idempotency

Users may sit on a child flow screen for minutes. **Never hold a database transaction, lock, or connection open while waiting for code entry.** Each service operation should use short transactions when reading or writing, while draft data lives in the appropriate scope or repository.

Example business boundaries:

| Moment | Work | Transaction / Side Effect |
| --- | --- | --- |
| Parent launch | Load registration draft | Read-only or short transaction |
| Child `on-start` | Prepare/send challenge | Controlled side effect, rate limit, avoid duplicate sends |
| Child `verify` | Check code and issue receipt | Short operation; receipt bound to email and expiration |
| Child `end-state verified` | Return output to parent | Popping itself is not a database commit of the whole wizard |
| Parent `review` | Show preview | Does not finalize data |
| Parent `submit` | Re-check permission, receipt, and data, then persist | Write transaction and duplicate-submission protection |

Just because Web Flow persists `FlowExecution` across multiple HTTP requests does not mean state inside `flowScope` has been **committed in the database**.

When registration creates an official record, the service should verify:

- The current user has permission on `registrationId`.
- The submitted email matches the email verified by the receipt.
- The receipt is not expired, revoked, or reused outside its intended scope.
- The draft has not already been submitted successfully.
- Unique constraints and optimistic locking are enforced properly by the database.

**Preventing duplicate submits:** Post/Redirect/Get (PRG) or disabling the submit button only reduces UX risk; they do not replace idempotency/unique constraints when two requests arrive nearly simultaneously.

## 12. Security While the Parent Waits for the Child

A child flow can be reused across journeys with different privilege levels. Never treat permission to open the **parent flow** as a reason to skip checks in the **child flow**.

| Check Layer | What to Protect |
| --- | --- |
| Spring Security authentication/CSRF | Requests resuming executions and POST submissions |
| Web Flow `<secured>` when integrated | Permission to enter the right flow, state, and transition |
| Subflow input contract | Data types, required fields, and trusted data sources |
| Child view-state binder/validation | Bind only `code`; prevent requests from setting `verified=true` |
| Verification service | Attempt limits, expiration, email/account ownership, true verification |
| Parent submit service | Draft authorization, receipt validity, fresh data, and transaction |

An execution key routes a single run; it is **not an authorization certificate**. If a role is revoked or registration details change while the user is entering the code, the service on the next request must re-verify. Never read `requestParameters.approved` or `requestParameters.verified` to bypass the subflow result.

If the child holds OTP codes or tokens, avoid writing them into URL query strings, access logs, or flow objects retained longer than needed. The child's output should be a server-controlled proof or short-lived ID, never raw secrets exposed to the client.

## 13. Testing That the Parent Flow Pauses Properly

Seeing the `review` page at the end is not enough to prove parent–child mechanics work properly. You must observe **which flow session is active, which state is waiting, scope contents, and outcomes**.

| Test Case | Steps | Expected Behavior |
| --- | --- | --- |
| Launch parent | Open `registration` with valid ID | Active session is `registration`, state `contact` |
| Start child | From `contact`, send valid `next` | Parent at `verifyContact` and paused; active session switches to `contactVerification` |
| Pass input | Parent passes `contactForm.email` | Child receives the declared `email` input |
| Child form | Submit missing `code` | Binding/validation error shown; parent has not moved to `review` |
| Wrong code | `verify` returns rejection | Returns to `enterCode`; parent keeps waiting |
| Valid code | `verify` accepted | Child reaches `end-state verified` and returns `verificationReceipt` |
| Resume parent | Receive `verified` outcome | Child session pops, parent receives output and enters `review` |
| Cancel child | From `enterCode`, send `cancel` event | Child ends with `cancelled`; parent returns to `contact` |
| Parent data intact | Verification fails/cancels and returns to parent | Bound `contactForm.email` and `phone` remain intact |
| Scope isolation | Child creates `flowScope.challengeHint` | Does not appear automatically in parent's `flowScope` |
| Re-enter subflow | Parent goes back, changes email, calls child again | New child session created; challenge/receipt bound to new email |
| Child calls grandchild | `contactVerification` calls another subflow | Stack pushes another session and pops in LIFO order |
| Unhandled exception | Verification service throws error | Does not assume `cancelled` event; follows clear recovery policy |
| Refresh child view | F5 at `enterCode` on valid execution URL | Does not re-initialize parent; renders per configuration |
| Multiple independent executions | Launch wizard twice in two tabs | Independent scopes and stacks, no data mixing |
| Two tabs sharing key | Copy execution URL to another tab | Snapshot/concurrency handled per repository |
| Expired execution | Submit event using old key | Does not resume out of context; provides restart path |
| Authorization and revoked role | Change authority while child is open | Service rejects no-longer-permitted action |
| Duplicate submit | Two concurrent parent submit requests | Does not create two official registrations |

### How to Test at Each Layer

**Flow tests:** use Web Flow testing tools to launch, signal events, inspect active state/session, and verify parent data stays intact while the child is active. If using mocked services, simulate `verificationResult.accepted=false` first, then `true`.

**Spring MVC / Web Flow integration tests:** verify execution continuation URLs, POST events, CSRF, binding/validation messages, and returning to the parent view after the child's end-state. Do not assume redirect counts or key formats are identical across versions.

**Service / database tests:** invoke `verify` and `submit` directly with wrong codes, expired codes, receipts belonging to another email, missing roles, or duplicate submit requests. Ensure stored data is not corrupted and transactions behave correctly.

### Debugging Tips

1. Log **flow definition ID, state ID, and correlation ID** (never log OTPs, tokens, or active keys).
2. Before entering `verifyContact`, verify `registration` is the active session.
3. After calling the subflow, verify the active session is `contactVerification`.
4. After an invalid `verify`, confirm the parent is still waiting at `verifyContact`.
5. After `end-state verified`, confirm the active session returns to `registration` and both outcome and output are received accurately.
6. Correlate HTTP requests during Refresh/Back to distinguish browser history from the state machine.

## 14. Common Misconceptions

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| "Pausing the parent flow means suspending the HTTP thread" | Holding transactions/resources open unnecessarily | Execution pauses between requests; no thread is held waiting for the user |
| "A child flow is a totally separate execution with its own URL" | Launching a new flow by mistake, losing parent–child link | `subflow-state` creates a child session inside the existing execution |
| "While child is active, parent transitions still receive events directly" | Potential verification bypass bugs | Events are handled in the active session; parent waits for outcome |
| "Cancelling the child always cancels the whole wizard" | Losing user data | Outcome `cancelled` is handled by the parent's transition |
| "Child automatically sees parent's `flowScope`" | Null errors or leaking dependencies | Pass explicit inputs and return explicit outputs |
| "Separate flow scopes mean input objects are deep-copied" | Side effects through shared mutable references | Use IDs/immutable DTOs or copy explicitly as needed |
| "Every refresh pushes another child session" | Misunderstanding the lifecycle | A push only occurs when the flow enters `subflow-state` to call the child |
| "Ending the child means the database committed" | Confusing drafts with official records | Transactions are controlled by services |
| "If receipt is still in parent, the new email is verified" | Ignoring post-verification data edits | Bind receipt to the value, expiration, and current permissions |
| "Having an execution key grants authorization" | Risk of unauthorized resource access | Authenticate and authorize on the server/service |
| "Exceptions automatically turn into `cancelled` outcome" | Swallowing security or technical errors | Exception handling is distinct from business end-states |

## 15. Exercise: Appointment Booking Wizard with Phone Verification Subflow

Design a parent flow `appointment` containing `chooseSlot`, `contact`, `verifyPhone`, `review`, and `saveAppointment`. The child flow `phoneVerification` contains `requestCode`, `enterCode`, `checkCode`, and two outcomes `verified`/`cancelled`.

1. At `contact`, bind name and phone number into the parent's form model; on `next`, transition to `subflow-state verifyPhone`.
2. Pass `phone` to the child using `<input>`; do not pass all appointment data if the child does not need it.
3. The child creates a challenge with attempt and time limits, receives `code` via its own form model, and retries on wrong codes.
4. Declare `<end-state id="verified">` with output `verificationReceipt`; in the parent, read the output inside the `on="verified"` transition.
5. When the child returns `cancelled`, return the parent to `contact` and preserve the form. Explain why this is not an end-state of the parent flow.
6. Create an expired-code branch allowing controlled resending; do not use technical exceptions as fake outcome names.
7. From `review`, go back to `contact`, change the phone number, and re-enter the subflow; ensure the old receipt is no longer valid for the new number.
8. Write tests for the `[appointment, phoneVerification]` stack, active session, inputs/outputs, two independent executions, browser Refresh, and expired execution.
9. Only when the user confirms in the parent, call the transactional `saveAppointment` service that validates time slot, authorization, receipt, and prevents double booking.

**Self-check questions:**

- While the child is at `enterCode`, which state is the parent in, and which session receives dispatched events?
- If the child returns `cancelled`, must the entire execution terminate?
- How does the parent receive `verificationReceipt` without accessing the child's `flowScope` after popping?
- Why is `conversationScope` not the best default for parent–child data exchange?
- If the user goes back and changes email/phone number, how should the old receipt be handled?
- Does refreshing a child flow's view-state automatically re-run the child's `on-start`?
- Why should a database transaction not stay open while the user is entering an OTP?

## Summary

In Spring Web Flow, when a parent flow enters a **`subflow-state`**, the parent **pauses at the calling point**, and the child flow becomes the **active `FlowSession` at the top of the stack** within the same `FlowExecution`. Subsequent events are handled inside the child flow; the child's binding, validation, and internal transitions **do not advance the parent automatically**. When the child enters an `end-state`, Web Flow returns the **outcome/output**, pops the child session, and the parent selects the corresponding transition and continues the journey. Effective subflow design relies on clear input/output contracts, properly scoped lifecycles, separate handling of cancellation and errors, and services that enforce authorization, transactions, and idempotency when data is actually persisted.
