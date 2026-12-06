# Splitting a Large Journey into Flows with Explicit Contracts

A multi-step web journey often starts simple: render a form, receive data, validate it, and move to the next screen. As the system grows, a registration journey might need to collect profile details, verify an email address, select a service plan, and confirm payment. If all steps are placed in a single flow with dozens of states and transitions, back, cancel, error, and retry branches quickly become hard to control.

**Spring Web Flow (SWF)** lets you organize a journey into a **parent flow** that orchestrates the main business process and **subflows** that handle sub-processes with clear responsibilities. Each subflow publishes its *input data*, *ending outcomes*, and *returned output data*. The parent only needs to know that contract, without knowing the screens or internal state storage inside the child.

This lesson guides you through identifying subflow boundaries, designing input/output contracts, and connecting flows using `<subflow-state>`, along with Spring Web Flow XML examples, error scenarios, and testing strategies.

## 1. When Does a Large Flow Become Hard to Maintain?

Suppose an application has an account registration journey:

1. Receive an invitation code and create a registration draft.
2. Enter account information.
3. Verify a phone number or email address.
4. Review the details and confirm.
5. Create the official account and display the result.

If everything is crammed into one flow, the state diagram balloons as the verification step adds more branches: sending a code, expiration, entering an invalid code, resending, and cancelling. Even though the parent journey only cares **whether verification succeeded or not**, it still has to directly maintain all the fine-grained transitions of the child step.

This situation leads to several problems:

| Problem | Symptom | Subflow Solution |
| --- | --- | --- |
| Main flow has too many states | Hard to locate the responsible step when an error occurs | Encapsulate a group of states into a sub-process |
| Same process repeated | Registration, email change, and account recovery all have a verification step | Create one reusable verification subflow |
| Internal logic leaks | Parent flow knows the names of every verification state | Parent only knows `verified` and `cancelled` |
| Implicit data dependencies | Child states directly read/modify many out-of-scope variables | Pass named inputs and emit explicit outputs |
| Tests hard to isolate | Testing the registration path requires setting up the entire verification flow | Test the child contract and parent transitions separately |

The goal of splitting flows is to establish a **meaningful business boundary**, not to turn every view-state into a subflow.

## 2. Roles of Parent Flow, Subflow, and Data Contracts

The parent flow owns the **overall goal** and decides the order in which sub-processes execute. A subflow owns the **internal states, forms, transitions, and error handling** of a single sub-task.

For example, the `registration` flow needs a contact verification result to finish registering. It calls the `contact-verification` flow and only needs to know:

```text
Subflow name: contact-verification

INPUT
  draftId: long, required

OUTCOME
  verified
    OUTPUT verifiedContactId: long
  cancelled
    no required output

SEMANTICS
  verified  = service verified a valid contact method
  cancelled = user abandoned the verification step
```

Two parts are commonly confused:

- **Outcome** is the `end-state` name at which the subflow terminates, such as `verified`. The parent flow uses the outcome to choose a transition.
- **Output** is the set of attributes exported by that `end-state`, such as `verifiedContactId`. The parent flow reads the output from the corresponding event.

The contract can be visualized with a diagram:

```mermaid
flowchart LR
    C["Launch registration<br/>invitationCode"] --> P["Parent flow: registration"]
    P -->|"input: draftId"| S["Subflow: contact-verification"]
    S -->|"verified + verifiedContactId"| P
    S -->|"cancelled"| P
    P -->|"registered + accountId"| F["Parent flow caller"]
    P -->|"cancelled"| F
```

The success path and the cancellation path are **two distinct outcome contracts**. You cannot assume `verifiedContactId` is always present when the subflow ends.

## 3. Choosing Subflow Boundaries Based on Responsibility

A segment of a journey is a good candidate for extraction into a subflow when it has the following characteristics:

1. **Distinct goal:** Can be described with a clear verb and object, such as "verify contact", "select shipping address", or "accept terms".
2. **Well-defined entry point:** Known required data to start, such as `draftId` or `orderId`.
3. **Finite exit points:** A small set of clear outcomes, such as `verified`, `cancelled`, or `expired`.
4. **Independent internal state:** Forms, attempt counters, or auxiliary screens that do not need to be exposed to the parent flow.
5. **Ability to evolve or be reused independently:** Internal logic can change while the communication contract stays stable.

Conversely, keep a step in the parent flow if it is just a simple navigation step with a single view and does not form its own business boundary. Splitting too finely creates unnecessary inputs/outputs and makes the journey harder to follow.

### 3.1. Comparing Organization Options

| Option | When Appropriate | Characteristics |
| --- | --- | --- |
| Add a `view-state` | Only a new screen is needed within the same process | Same flow scope, direct navigation |
| Add an `action-state` or `decision-state` | Calling a service or branching on a condition | Does not necessarily create a new UI view |
| Create a `subflow-state` | Multi-step sub-process with its own outcomes and returned data | Parent waits for subflow to end, receives event/output |
| Create an independent top-level flow | User starts another journey via a separate URL or feature | Independent start/end lifecycle |
| Put logic in a Spring service | Business rules, permission checks, database access | Reusable outside web flow, owns no screens |

A subflow can call underlying services; services should not depend on Web Flow state names. That way, code verification can also be reused by an API or background job if needed.

## 4. Declaring Inputs at the Flow Boundary

Each flow can declare `<input>` elements at the root level. This is the list of data that callers are allowed and/or required to provide when starting the flow.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="draftId" type="long" required="true" />

    <on-start>
        <evaluate expression="verificationService.prepare(draftId)"
                  result="flowScope.contactForm" />
    </on-start>

    <!-- Internal states go here. -->
</flow>
```

Meaning of the key attributes:

| Attribute | Usage | Effect |
| --- | --- | --- |
| `name` | `name="draftId"` | Public input name; must match the name passed by the caller |
| `type` | `type="long"` | Requires a value of the appropriate type or convertible to that type |
| `required` | `required="true"` | Input must be present and satisfy the required constraint |
| `value` | `value="flowScope.draftId"` | When declared inside the flow, specifies the **target** expression receiving the input |

If no target expression is specified, the named input is stored in `flowScope` of the started flow. For example, `draftId` can be read via `draftId` or `flowScope.draftId`.

**Distinction:** `required="true"` and `type="long"` check presence and data type; they do not verify that this ID belongs to the logged-in user. The service must verify ownership, draft status, and authorization before sending a verification code.

## 5. Calling a Child Flow with `<subflow-state>`

The parent flow uses `<subflow-state>` to temporarily hand navigation control to the child flow:

```xml
<subflow-state id="verifyContact" subflow="contact-verification">
    <input name="draftId" value="flowScope.draft.id" />

    <transition on="verified" to="review">
        <evaluate expression="registrationService.attachContact(
                  flowScope.draft.id,
                  currentEvent.attributes.verifiedContactId)" />
    </transition>

    <transition on="cancelled" to="editProfile" />
</subflow-state>
```

Reading the XML step by step:

1. When the parent flow transitions to state `verifyContact`, Spring Web Flow locates and launches the flow definition with ID `contact-verification`.
2. `<input name="draftId" value="flowScope.draft.id" />` evaluates the expression in the **parent flow** and passes the value to the child flow under the name `draftId`.
3. The parent flow pauses at the subflow-state while the child flow executes its internal states.
4. When the child flow reaches an `end-state`, the ID of that end-state becomes the event returned to the parent flow.
5. If the event is `verified`, the parent reads the `verifiedContactId` output via `currentEvent.attributes.verifiedContactId`, then proceeds to `review`.
6. If the event is `cancelled`, the parent returns to `editProfile`, without requiring any verification output.

**Common confusion:** `value` inside `<input>` *of a subflow-state* is the **outbound source** expression from the parent; whereas `value` inside `<input>` *of the child flow* is the **inbound target** expression. Both places share the same tag name but play opposite roles.

### 5.1. State Name vs. Flow Name

In `<subflow-state id="verifyContact" subflow="contact-verification">`:

- `id="verifyContact"` is the internal state name of the **parent flow**. Transitions within the parent flow can target this ID.
- `subflow="contact-verification"` is the **child flow** definition ID registered in `FlowDefinitionRegistry`.

The two names do not have to match. In practice, name the state to reflect its **role in the parent journey**, and name the child flow to reflect its **reusable capability**.

## 6. Exporting Results When a Subflow Ends

The child flow defines each exit branch via `<end-state>`. Add `<output>` if that branch needs to return data:

```xml
<end-state id="verified">
    <output name="verifiedContactId"
            value="flowScope.verificationResult.contactId" />
</end-state>

<end-state id="cancelled" />
```

On the `verified` branch, the parent flow receives an event equivalent to:

```text
event.id = "verified"
event.attributes = {
    "verifiedContactId": 712L
}
```

This is a conceptual value model for illustration. In the parent flow's transition, use the EL expression `currentEvent.attributes.verifiedContactId` instead of trying to access the child's `flowScope.verificationResult` directly.

If `verifiedContactId` is actually produced when the service succeeds, declaring the output on the end-state forms an easily testable contract. If verification might not yet be complete, the flow must not transition to `verified`.

Useful output design guidelines:

- Export only the data the caller needs for its next decision, usually an ID or a small result DTO.
- Do not export passwords, OTP codes, secrets, internal tokens, or entire form objects just for convenience.
- Output names should express business meaning; avoid names coupled to internal classes or fields.
- Specify which outputs appear on each outcome; avoid an ambiguous list of "optional/maybe" outputs.
- Keep data types and semantics stable when multiple parent flows reuse the same subflow.

## 7. Complete Example: registration Calling contact-verification

Let's build both flows in XML. This is an illustrative Spring Web Flow example; the application needs to provide the corresponding `registrationService`, `verificationService` beans, form objects, and views.

### 7.1. Parent Flow `registration-flow.xml`

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Input for the registration journey. -->
    <input name="invitationCode" required="true" />

    <on-start>
        <evaluate expression="registrationService.begin(invitationCode)"
                  result="flowScope.draft" />
        <evaluate expression="registrationService.newProfileForm(draft.id)"
                  result="flowScope.profileForm" />
    </on-start>

    <view-state id="editProfile" model="profileForm">
        <transition on="next" to="saveProfile" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <action-state id="saveProfile">
        <evaluate expression="registrationService.saveProfile(
                  draft.id, profileForm)" />
        <transition on="success" to="verifyContact" />
    </action-state>

    <!-- Delegate the entire verification operation to the child flow. -->
    <subflow-state id="verifyContact" subflow="contact-verification">
        <input name="draftId" value="draft.id" />

        <transition on="verified" to="review">
            <evaluate expression="registrationService.attachContact(
                      draft.id,
                      currentEvent.attributes.verifiedContactId)" />
        </transition>

        <transition on="cancelled" to="editProfile" />
    </subflow-state>

    <view-state id="review">
        <transition on="confirm" to="activateAccount" />
        <transition on="back" to="editProfile" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="activateAccount">
        <evaluate expression="registrationService.activate(draft.id)"
                  result="flowScope.accountId" />
        <transition on="success" to="registered" />
    </action-state>

    <!-- Parent journey outcome for MVC/caller. -->
    <end-state id="registered">
        <output name="accountId" value="flowScope.accountId" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

The key point of this example is that `registration` contains no states for sending OTPs, entering OTPs, or handling invalid OTPs. All of those steps belong to `contact-verification`. When verification business rules change, the parent can still keep its `on="verified"` transition and the `verifiedContactId` output name unchanged.

The example assumes successful service calls produce the standard `success` event. A full implementation needs exception handling, validation, and business error states, especially in `saveProfile` and `activateAccount`.

### 7.2. Child Flow `contact-verification-flow.xml`

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Contract published by the child flow. -->
    <input name="draftId" type="long" required="true" />

    <on-start>
        <evaluate expression="verificationService.newContactForm(draftId)"
                  result="flowScope.contactForm" />
    </on-start>

    <view-state id="enterContact" model="contactForm">
        <transition on="sendCode" to="sendChallenge" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <action-state id="sendChallenge">
        <evaluate expression="verificationService.sendCode(
                  draftId, contactForm)"
                  result="flowScope.challengeId" />
        <evaluate expression="verificationService.newCodeForm()"
                  result="flowScope.codeForm" />
        <transition on="success" to="enterCode" />
    </action-state>

    <view-state id="enterCode" model="codeForm">
        <transition on="verify" to="checkCode" />
        <transition on="resend" to="sendChallenge"
                    bind="false" validate="false" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <action-state id="checkCode">
        <evaluate expression="verificationService.checkCode(
                  draftId, challengeId, codeForm)"
                  result="flowScope.verificationResult" />
        <transition on="success" to="decideVerification" />
    </action-state>

    <decision-state id="decideVerification">
        <if test="verificationResult.valid"
            then="verified"
            else="enterCode" />
    </decision-state>

    <end-state id="verified">
        <output name="verifiedContactId"
                value="verificationResult.contactId" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

The child flow decides on its own when to send a code, create the code entry form, and verify the result. In this example, `checkCode` returns a result with `valid` and `contactId` properties. If the code is wrong, `decision-state` returns to `enterCode` to retry; if valid, it transitions to `verified`. In a production environment, the service must manage attempt limits, expiration times, resend throttling, and anti-abuse policies.

### 7.3. Data Progression Across the Two Boundaries

| Milestone | Source | Target | Meaning |
| --- | --- | --- | --- |
| Start registration | Request/input map | `registration.invitationCode` | Authorization to open the journey from an invitation code |
| Enter subflow | `registration.draft.id` | `contact-verification.draftId` | Pass only the ID of the draft to be verified |
| Verification succeeds | `contact-verification.verificationResult.contactId` | Event `verified`, output `verifiedContactId` | Publish the verification result |
| Receive result | `currentEvent.attributes.verifiedContactId` | `registrationService.attachContact` | Attach the verified contact to the draft |
| Finish registration | `registration.accountId` | Output `accountId` of `registered` | Caller receives the account ID |
| Cancel subflow | End-state `cancelled` | Parent's `cancelled` transition | Return to profile editing, do not read `verifiedContactId` |

Here we have **two layers of contracts**: `registration` has its own inputs and outputs with its caller, while `contact-verification` has its own contract with `registration`. A flow can act as a subflow in a larger journey and also be reused by another flow through the same interface.

## 8. Scopes and Lifecycle When Entering a Subflow

Web Flow manages multiple scopes to store state. Extracting subflows makes data ownership boundaries clearer:

| Data Scope | Lifecycle / Visibility | Examples |
| --- | --- | --- |
| `requestParameters` and `requestScope` | Current HTTP request | Button just clicked, query parameter |
| `viewScope` | Data bound to the current view-state | Information serving only one screen |
| Parent's `flowScope` | Belongs to parent flow, not public variables of child flow | `draft`, `profileForm`, `accountId` |
| Child's `flowScope` | Belongs to child flow, created when subflow starts | `contactForm`, `challengeId`, `verificationResult` |
| `conversationScope` | Shared across the entire conversation including related flows | Context genuinely shared across flows |
| `flashScope` | Short-lived data for the next render/interaction | Notification after a state transition |

**Do not use shared `conversationScope` as a default substitute for input/output contracts.** When every component reads from the same global map, it becomes hard to know who creates, modifies, or is required to provide each value. Only data truly belonging to the entire conversation should live there.

For instance, the parent flow has `flowScope.draft` and the child flow has `flowScope.contactForm`. The parent should not reference `contactForm` directly; the child should not rely on fields inside `draft` that the parent has not published. Instead, the parent passes `draftId` and receives `verifiedContactId`.

Beyond access scope, pay attention to data lifecycle: objects in flow scope may be saved and restored across multiple requests. Avoid storing database connections, streams, EntityManagers, or objects unsuitable for snapshot/serialization mechanisms. If a journey must recover across session expiration, persist business state in a service/database rather than relying solely on in-memory flow state.

## 9. Distinguishing Subflow Cancellation from Journey Cancellation

An outcome with the same name `cancelled` has different meanings depending on the flow level:

```text
User cancels on the code entry screen:
  contact-verification -> end-state cancelled
  registration -> transitions back to editProfile
  The overall registration journey is still running.

User cancels on the profile entry screen:
  registration -> end-state cancelled
  The entire registration journey ends.
```

The child flow cannot infer on its own that "cancel verification" means "cancel registration". **The parent flow owns the policy after the subflow finishes.** Another parent, such as `change-email`, can receive the same `cancelled` outcome and navigate back to the account settings page instead of a profile form.

This is one of the benefits of reuse: the subflow only guarantees its own business result. The next decision is managed by the caller.

## 10. How to Reuse a Subflow Across Multiple Journeys

Suppose the `contact-verification` flow needs to be used from both `registration` and `change-email`. There are two common approaches:

**Approach 1 — Keep the contract phrased in general terms.** The subflow accepts `subjectId` and `verificationPurpose`, though this should only be used if the service genuinely handles subjects uniformly with clear policies. Do not use a generic `payload: Object` input to hide incompatible data types.

**Approach 2 — Use a core contract and adapters at each caller.** For example, the subflow accepts a `verificationRequestId` pre-created by the service. Both the registration flow and the email-change flow create an appropriate request, then pass the ID. The subflow does not need to know whether the ID belongs to registration or email change:

```xml
<!-- Caller A: registration. -->
<subflow-state id="verifyContact" subflow="contact-verification">
    <input name="verificationRequestId"
           value="flowScope.registrationVerificationRequestId" />
    <transition on="verified" to="review">
        <evaluate expression="registrationService.attachContact(
                  draft.id, currentEvent.attributes.verifiedContactId)" />
    </transition>
    <transition on="cancelled" to="editProfile" />
</subflow-state>
```

```xml
<!-- Caller B: change-email, using the same subflow with a standardized input. -->
<subflow-state id="verifyNewEmail" subflow="contact-verification">
    <input name="verificationRequestId"
           value="flowScope.emailChangeVerificationRequestId" />
    <transition on="verified" to="applyChange">
        <evaluate expression="accountService.acceptVerifiedContact(
                  accountId, currentEvent.attributes.verifiedContactId)" />
    </transition>
    <transition on="cancelled" to="settings" />
</subflow-state>
```

The two snippets above illustrate **an alternative contract design** to the `draftId` example in Section 7: if you choose `verificationRequestId`, the child flow definition must also update its input accordingly. You must not mix these two caller snippets with the original child flow expecting `draftId` without updating the contract.

The benefit is that the subflow neither knows nor depends on the parent journey type. However, the service must be responsible for verifying authorization on the verification request and the semantics of `verifiedContactId` before publishing the result.

### 10.1. Avoid Creating a "Do-Everything" Subflow

Do not bundle unrelated processes together simply because they happen to have input screens. A subflow with dozens of `mode` flags like `isRegistration`, `isPayment`, and `isPasswordReset` usually turns into another large flow that is even harder to test than before splitting.

Prefer stable boundaries like `verify-contact` or `choose-shipping-address`. If two journeys only share a small piece of logic, extract the shared part into a service rather than forcing both flows to share a subflow.

## 11. Managing Errors, Timeouts, and Transactions

A flow boundary is a **navigation and data** boundary; it does not automatically create a database transaction boundary:

| Scenario | Handling Approach |
| --- | --- |
| Missing input or wrong type | Reject launch; display an appropriate error at the request/exception handling layer |
| Valid input type but unauthorized | Service validates permission and resource state; deny access |
| Invalid subflow form | Stay in the view-state, show binding/validation errors |
| Wrong verification code | Use a decision-state or dedicated business event for limited retries |
| Code expired | Define an explicit `expired` outcome or a resend-code flow if the caller needs to know |
| User cancels inside subflow | Return `cancelled` outcome; parent decides whether to continue or terminate everything |
| Service error, flaky network | Define retry policy, recovery state, and user-facing message |
| Session/flow execution expired | Provide a return path or recover from persisted data |
| User submits confirmation twice | Service must guard against duplicate results; design for idempotency where appropriate |

For example, `registrationService.activate(draft.id)` should guarantee atomicity and prevent creating duplicate accounts for the same draft. Extracting a `subflow-state` does not by itself provide transactions, locking, or idempotency.

When verification errors need to be handled at the parent level, you can publish a dedicated `expired` outcome from the child:

```xml
<!-- Defined in the child flow. -->
<end-state id="expired" />
```

```xml
<!-- Additional transition in the parent's subflow-state. -->
<transition on="expired" to="verificationExpired" />
```

The parent can then display instructions or create a new verification request. If you add an outcome to a child flow, you must check whether all existing callers need to handle the new outcome.

## 12. File Organization and Flow Discovery Configuration

One way to organize definitions by purpose might look like this:

```text
src/main/webapp/WEB-INF/flows/
├── registration/
│   ├── registration-flow.xml
│   ├── editProfile.jsp
│   └── review.jsp
└── contact-verification/
    ├── contact-verification-flow.xml
    ├── enterContact.jsp
    └── enterCode.jsp
```

This is only an example directory layout; view names and folders depend on `FlowViewResolver` and the application's view configuration. What matters is that the registry can locate the flow with the ID used in `subflow="contact-verification"`.

In a Spring MVC integrated application, `FlowHandlerMapping` and `FlowHandlerAdapter` support launching and resuming flows from HTTP requests. Top-level flows are typically opened via URL; subflows are launched from a parent's `subflow-state` within the same execution. Having a flow XML file on disk is not enough for it to be callable if `FlowDefinitionRegistry` has not registered the right ID.

Keep a flow's name stable once it is called from multiple places, and move business logic into Spring services so the XML focuses solely on navigation, binding, events, and data mapping.

## 13. Independent Testing of Contracts and Orchestration

Extracting a subflow enables testing at **three levels**:

1. **Child flow:** verify input requirements, internal states, cancel/invalid-code branches, and the output values of the success end-state.
2. **Parent flow:** mock the subflow to return `verified` or `cancelled` to verify the parent's transitions and service actions.
3. **Integration:** run the real flow across multiple steps from request/flow execution, verifying data passed from parent, returned to parent, and behavior with session/validation.

Spring Web Flow provides testing utilities such as `AbstractXmlFlowExecutionTests` and `MockExternalContext`. A test skeleton might start like this:

```java
// Inside a test class extending AbstractXmlFlowExecutionTests.
MutableAttributeMap input = new LocalAttributeMap();
input.put("invitationCode", "INVITE-123");

MockExternalContext context = new MockExternalContext();
startFlow(input, context);
assertCurrentStateEquals("editProfile");
```

This is an illustrative skeleton: real tests must load the corresponding XML and mock the services. For the child flow, use an input map containing `draftId`. For the parent flow, use Web Flow's subflow mocking mechanism when you need to isolate child behavior, then assert the received events and outputs.

Recommended test matrix:

| Test | Data / Action | Expected Result |
| --- | --- | --- |
| Missing child input | Omit `draftId` | Child flow fails to start |
| Wrong input type | `draftId="abc"` | Type conversion fails |
| Start child | `draftId=100L` | Service prepares the form for the right draft |
| Wrong verification | `checkCode` returns `valid=false` | Returns to `enterCode`, no success output yet |
| Valid verification | `checkCode` returns `valid=true` with `contactId=712L` | End-state `verified`, output `verifiedContactId=712L` |
| Cancel child flow | `cancel` event | End-state `cancelled`, no `verifiedContactId` |
| Parent calls child | Parent has `draft.id=100L` | Subflow input is `draftId=100L` |
| Parent receives result | Subflow returns `verified` + `verifiedContactId=712L` | Calls `attachContact(100L, 712L)`, goes to `review` |
| Parent receives cancel | Subflow returns `cancelled` | Returns to `editProfile`, does not call `attachContact` |
| Parent finishes registration | Service returns `accountId=500L` | End-state `registered`, output `accountId=500L` |

**Do not check only the end-state name.** A common bug is a subflow reaching `verified` while forgetting to export `verifiedContactId`, leaving the parent with the right event but null data.

## 14. Common Design Mistakes

### 14.1. Reading Across Each Other's Scopes

**Symptom:** the child flow demands the parent's `flowScope.draft`, or the parent depends on the child's `flowScope.contactForm`.

**Fix:** declare inputs/outputs with clear business meaning. Use `conversationScope` only when it is an intentional shared context.

### 14.2. Confusing Outcome with Output

**Symptom:** declaring `<end-state id="verified">` and assuming the parent automatically gets `verifiedContactId`, or adding `<output name="verified">` instead of an outcome.

**Fix:** outcome is the end-state ID; output is an `<output>` tag inside the end-state; the parent handles the event with `on="verified"` and reads data via `currentEvent.attributes`.

### 14.3. Mismatched Input Names

**Symptom:** the parent passes `<input name="draftId".../>` while the child declares `<input name="registrationId".../>`.

**Fix:** treat the child's input list as a public contract. When renaming, update all callers and tests before deploying.

### 14.4. Using Output on the Cancellation Branch

**Symptom:** the `cancelled` transition still accesses `currentEvent.attributes.verifiedContactId`, resulting in a missing value.

**Fix:** define outputs per outcome; only read an output on branches guaranteed to provide it.

### 14.5. Subflow Directly Navigating to a Parent Screen

**Symptom:** the child knows the URL or `review` state of each parent flow and tries to control navigation itself.

**Fix:** the child emits an outcome; the parent chooses the next state. This is the prerequisite for subflow reuse.

### 14.6. Dumping All Data into a Shared Map

**Symptom:** every flow knows `conversationScope.registration` with dozens of fields and mutates it freely.

**Fix:** minimize data passed across boundaries, choose only the necessary IDs/DTOs, and let services manage persistent data.

### 14.7. Treating a Subflow as a Transaction

**Symptom:** assuming that ending at `verified` guarantees prior database operations committed atomically with the parent's operations.

**Fix:** design transactions in the service layer and handle retries/idempotency separately.

## 15. Practice Exercise

Design a `checkout` flow with steps to review the cart, select a shipping address, choose a payment method, and confirm the order.

**Requirements:**

1. Extract `select-shipping-address` into a subflow that accepts `cartId` and returns outcome `selected` with output `addressId`; outcome `cancelled` has no output.
2. The `checkout` flow passes `cartId` and only updates the cart when it receives `selected`.
3. Choose another reusable boundary, such as `apply-coupon`, and explain why it should or should not be a subflow.
4. Design at least three error branches: cart does not belong to the user, address was deleted, session expired.
5. Write a test matrix for missing input, successful selection, cancellation, and retry after an error.

Self-check prompts: does the parent flow know the internal states of `select-shipping-address`? Does the subflow redirect itself to the parent's "order placed" page? Does the address ID travel through a declared output? Is permission to use the address checked before linking it to the cart?

## 16. Takeaways for Designing Large Flows

- Only extract a subflow at a **meaningful work boundary** with a clear input/output contract.
- `<subflow-state id="..." subflow="...">` is where the parent calls the child; `<input>` here maps a value from the parent to the child's input name.
- `<input>` in the child flow defines the data the child needs to start; `<output>` on each `<end-state>` defines the data the child publishes when ending.
- The `end-state` name becomes the event for the parent's transition; the child's output is read by the parent via `currentEvent.attributes.<outputName>` on that transition.
- The parent decides navigation after `verified`, `cancelled`, or `expired`; the child is only responsible for its own task.
- Keep parent and child flow scopes contractually independent; use services for authorization checks, transaction management, persistence, and recovery support.
- Test both **outcomes and outputs**, especially cancellation branches and every place a subflow is reused.

**Reference:** Spring Web Flow Reference Guide (sections on flow definition, subflows, input/output mapping, scopes, and testing flows) and the `org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests` API.
