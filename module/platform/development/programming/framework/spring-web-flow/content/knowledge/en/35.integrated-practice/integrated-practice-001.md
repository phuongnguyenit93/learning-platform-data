# Multi-Step Registration Form with Per-Screen Validation

A multi-step registration form (*wizard*) is more than just pages with "Next" and "Back" buttons. The application needs to know what data is entered at each step, when a screen transition is allowed, which data must be retained, and when the business outcome should be persisted. **Spring Web Flow** models this journey using **states**, **events**, and **transitions**, while providing mechanisms for binding, validation, and scope per execution.

In the **Integrated Practice** chapter, this guide builds a workshop registration flow consisting of three screens:

1. **Contact details:** enter full name and email, validating only these two fields.
2. **Workshop selection:** choose a workshop and number of seats, validating only these two fields in the second step.
3. **Review and confirm:** display the entire draft, allow editing information, and invoke the persistence service only after the user confirms.

This exercise ties together the concepts from the **SPRING_WEB_FLOW** module: state/event/transition design, form binding, per-screen validation, flow scope, Spring MVC integration, and error recovery. Examples illustrate an XML flow definition, JavaBeans, a validator, and JSPs. Application classes/services and views must be registered, and compatibility with the Spring MVC/Spring Web Flow version in use must be verified.

## 1. Defining Business Criteria

The flow accepts the fields `fullName`, `email`, `workshopId`, and `seats`. They are collected at different points in time:

| Screen | Data Entered | Condition to Proceed |
| --- | --- | --- |
| Contact details (`contactDetails`) | Full name, email | Full name non-empty within length limit; valid email |
| Workshop selection (`workshopSelection`) | Workshop ID, seats | Valid workshop; seats from 1 to 5 |
| Review (`review`) | Draft is not re-entered | Display, edit, or confirm only |
| Confirm (`submitRegistration`) | No direct form | Service re-validates permissions, business rules, integrity, and persists data |

The key rule is **to validate only the fields the user can enter on the current screen**. At the contact step, it is completely normal for `workshopId` to still be empty. If the validator forces this field to be valid at the first step, the user will be blocked before having a chance to select a workshop.

Scenarios to design for from the start: the user going back to edit, cancelling while the form is invalid, the workshop selling out while on the review screen, temporary save failures, and duplicate confirmation submissions due to lost responses.

## 2. Designing the State and Event Diagram

| State | Type | Responsibility |
| --- | --- | --- |
| `contactDetails` | `view-state` | Bind/validate full name and email |
| `workshopSelection` | `view-state` | Bind/validate workshop and seats |
| `review` | `view-state` | Display the entered draft |
| `submitRegistration` | `action-state` | Invoke the service to create the registration |
| `soldOut` | `view-state` | Allow changing selection if sold out |
| `temporaryFailure` | `view-state` | Guide recovery on temporary failures |
| `completed` | `end-state` | End successfully |
| `cancelled` | `end-state` | End due to cancellation |

```mermaid
stateDiagram-v2
    [*] --> contactDetails
    contactDetails --> workshopSelection: next [contact validation passed]
    contactDetails --> cancelled: cancel
    workshopSelection --> review: next [workshop validation passed]
    workshopSelection --> contactDetails: back
    workshopSelection --> cancelled: cancel
    review --> contactDetails: editContact
    review --> workshopSelection: editWorkshop
    review --> submitRegistration: confirm
    review --> cancelled: cancel
    submitRegistration --> completed: success
    submitRegistration --> soldOut: soldOut
    submitRegistration --> temporaryFailure: retryableFailure
    soldOut --> workshopSelection: changeWorkshop
    soldOut --> cancelled: cancel
    temporaryFailure --> submitRegistration: retry
    temporaryFailure --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

The `next` button can appear on two screens, but **the current state** determines which validation suite runs and what the target state is. When binding or validation fails, Web Flow stays on the view-state to display errors. This is not an `error` event that developers have to invent for every invalid input.

`review` only reads data; the save command belongs to `submitRegistration`. When a user is on `contactDetails`, trying to send `confirm` cannot succeed if that state has no matching transition. However, transition control does not replace permission and data checks in the service.

## 3. Sample Source Code Organization

A project layout using JSPs can look like:

```text
src/main/java/com/example/registration/
  RegistrationDraft.java
  RegistrationValidator.java
  RegistrationAction.java
  RegistrationOutcome.java
  RegistrationService.java

src/main/webapp/WEB-INF/
  flows/registration/registration-flow.xml
  views/registration/contact.jsp
  views/registration/workshop.jsp
  views/registration/review.jsp
  views/registration/sold-out.jsp
  views/registration/retry.jsp
  views/registration/completed.jsp
  views/registration/cancelled.jsp
```

File placement is only an organizational choice; **FlowDefinitionRegistry** determines where flow definitions are loaded from, while the Spring MVC `ViewResolver` maps view names to JSPs. Spring Web Flow uses `FlowExecutor` to create/resume executions and `FlowHandlerMapping` along with `FlowHandlerAdapter` to integrate request handling.

Distinguish between the `registration` flow definition and each user's flow execution. Two users can run the same definition concurrently, while their drafts must be managed separately.

## 4. Model Carrying Data Across Screens

Create a JavaBean with getters/setters so Spring binding updates form fields. `requestId` is generated on the server and used to protect the confirm operation against duplicate submissions.

```java
package com.example.registration;

import java.io.Serializable;
import java.util.UUID;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String fullName;
    private String email;
    private String workshopId;
    private int seats = 1;

    private final String requestId = UUID.randomUUID().toString();

    public RegistrationDraft() {}

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getWorkshopId() { return workshopId; }
    public void setWorkshopId(String workshopId) {
        this.workshopId = workshopId;
    }

    public int getSeats() { return seats; }
    public void setSeats(int seats) { this.seats = seats; }

    public String getRequestId() { return requestId; }
}
```

In the flow XML, declare:

```xml
<var name="registration" class="com.example.registration.RegistrationDraft"/>
```

The `registration` variable lives in the execution's **flow scope**. When `contactDetails` transitions to `workshopSelection`, full name and email remain intact. Similarly, when returning from `review` to the workshop selection screen, the user still sees their previous choices.

Do not store an execution's draft in a fixed-name session attribute shared across all tabs. If the process needs to survive after the flow expires, you can persist the draft in a database and let the flow hold a reference key, while re-checking permissions and validity upon restoration.

**Do not bind `requestId` from the form:** users should not submit the business request identifier themselves. In the example, this field only has a getter and does not appear in `<binder>`.

## 5. Per-View-State Validation

Spring Web Flow has a mechanism to invoke a validator corresponding to the model and view-state. With a model named `registration`, you can register a `registrationValidator` bean and provide the methods:

- `validateContactDetails(RegistrationDraft, ValidationContext)` for the contact step.
- `validateWorkshopSelection(RegistrationDraft, ValidationContext)` for the workshop selection step.

The examples below use Spring Binding's `ValidationContext` and `MessageBuilder`. Make sure the bean naming conventions and validation activation match the configured Spring Web Flow version.

```java
package com.example.registration;

import java.util.Set;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.validation.ValidationContext;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

@Component("registrationValidator")
public class RegistrationValidator {
    private static final Set<String> WORKSHOP_IDS =
        Set.of("SPRING-INTRO", "SPRING-ADVANCED");

    public void validateContactDetails(
            RegistrationDraft draft, ValidationContext context) {
        MessageContext messages = context.getMessageContext();

        if (!StringUtils.hasText(draft.getFullName())) {
            error(messages, "fullName", "Full name must not be blank.");
        } else if (draft.getFullName().trim().length() > 100) {
            error(messages, "fullName", "Full name must be at most 100 characters.");
        }

        String email = draft.getEmail();
        if (!StringUtils.hasText(email)) {
            error(messages, "email", "Email is required.");
        } else if (!looksLikeEmail(email)) {
            error(messages, "email", "Email format is invalid.");
        }
    }

    public void validateWorkshopSelection(
            RegistrationDraft draft, ValidationContext context) {
        MessageContext messages = context.getMessageContext();

        if (!StringUtils.hasText(draft.getWorkshopId())) {
            error(messages, "workshopId", "Please select a workshop.");
        } else if (!WORKSHOP_IDS.contains(draft.getWorkshopId())) {
            error(messages, "workshopId", "Invalid workshop.");
        }

        if (draft.getSeats() < 1 || draft.getSeats() > 5) {
            error(messages, "seats", "Number of seats must be between 1 and 5.");
        }
    }

    private static void error(
            MessageContext messages, String field, String text) {
        messages.addMessage(new MessageBuilder()
            .error().source(field).defaultText(text).build());
    }

    private static boolean looksLikeEmail(String email) {
        int at = email.indexOf('@');
        int dot = email.lastIndexOf('.');
        return at > 0 && dot > at + 1 && dot < email.length() - 1;
    }
}
```

The `looksLikeEmail` helper only illustrates where the check lives and is not a full email validator. In a real application, use Bean Validation `@Email` or a suitable validation library. The list of workshops should also come from an authorized data source; the persistence service needs to re-verify instead of trusting the form selection.

### Be Careful When Combining Bean Validation with State-Based Validators

If you put `@NotBlank` on **every** field of `RegistrationDraft` and the system runs Bean Validation's Default group on **every** screen transition, an empty `workshopId` can block the user right at the contact step. The solution is to use **per-screen validation groups/hints**, or rely on `validate<StateId>` methods according to your project's setup and avoid whole-model validation loops that cause conflicts.

The example above intentionally omits required annotations on fields to focus on the state-based validator. For projects using multiple mechanisms, verify exactly which one is invoked on each transition.

### Binding vs. Validation

When a user submits `seats=abc`, Spring cannot convert that string to `int`. This is a **binding/conversion error**. When a user submits `seats=8`, conversion succeeds but violates the 1–5 rule; this is a **validation error**. Both should be displayed on the `workshopSelection` screen next to the `seats` field.

## 6. Complete Flow XML Definition

Below is the sample flow. It assumes the `registrationAction`, `registrationValidator` beans and the views are configured. Class and event names are application-defined.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="contactDetails">

    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <!-- Screen 1: only allow binding fullName, email -->
    <view-state id="contactDetails"
                view="registration/contact"
                model="registration">
        <binder>
            <binding property="fullName"/>
            <binding property="email"/>
        </binder>

        <transition on="next" to="workshopSelection"
                    bind="true" validate="true"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <!-- Screen 2: only allow binding workshopId, seats -->
    <view-state id="workshopSelection"
                view="registration/workshop"
                model="registration">
        <binder>
            <binding property="workshopId"/>
            <binding property="seats"/>
        </binder>

        <transition on="next" to="review"
                    bind="true" validate="true"/>
        <transition on="back" to="contactDetails"
                    bind="false" validate="false"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <!-- Review screen only reads the draft -->
    <view-state id="review" view="registration/review">
        <transition on="editContact" to="contactDetails"/>
        <transition on="editWorkshop" to="workshopSelection"/>
        <transition on="confirm" to="submitRegistration"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <!-- Only this action calls the registration persistence service -->
    <action-state id="submitRegistration">
        <evaluate expression="registrationAction.submit(registration)"/>
        <transition on="success" to="completed"/>
        <transition on="soldOut" to="soldOut"/>
        <transition on="retryableFailure" to="temporaryFailure"/>
    </action-state>

    <view-state id="soldOut" view="registration/sold-out">
        <transition on="changeWorkshop" to="workshopSelection"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="temporaryFailure" view="registration/retry">
        <transition on="retry" to="submitRegistration"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" view="registration/completed"/>
    <end-state id="cancelled" view="registration/cancelled"/>
</flow>
```

Key takeaways to read:

1. `<var>` creates a model that persists across screens of a flow execution.
2. Both `view-state`s use `model="registration"`, yet each `<binder>` lists only the properties that screen is permitted to modify.
3. `next` sets `bind="true" validate="true"` to update and check before transitioning.
4. `back` and `cancel` on the workshop screen set `bind="false" validate="false"` so the user can leave the screen even with partially entered data.
5. `review` does not re-bind all data from the browser.
6. `submitRegistration` returns categorized events from the action; do not let the form emit `success` directly.
7. `completed` and `cancelled` end the flow with different outcomes.

**Consequence of `bind="false"` on the Back button:** if the user modified selections on the workshop screen without clicking "Review", the new form values **are not saved into the draft** when clicking "Back". If product requirements demand keeping even invalid in-progress input when going back, design separate back-navigation binding behavior and decide how type-conversion errors are resolved.

## 7. Creating the Contact Details JSP

In `contact.jsp`, use Spring Form Tags to bind and display errors for each field:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Contact Details</h1>

<form:form modelAttribute="registration"
           action="${flowExecutionUrl}"
           method="post">

    <div>
        <label for="fullName">Full Name</label>
        <form:input path="fullName" id="fullName"/>
        <form:errors path="fullName" cssClass="field-error"/>
    </div>

    <div>
        <label for="email">Email</label>
        <form:input path="email" id="email" type="email"/>
        <form:errors path="email" cssClass="field-error"/>
    </div>

    <button type="submit" name="_eventId_next">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
```

`flowExecutionUrl` is the URL tied to the current execution provided by Web Flow. A parameter/button named `_eventId_next` fires the `next` event, and `_eventId_cancel` fires `cancel`. Keep names consistent between JSP and XML.

`<form:errors>` renders errors for the exact property when the validation context is attached to the form model in the view. HTML `type="email"` only assists the browser; the server must still validate because an HTTP client can bypass browser validation.

## 8. Creating the Workshop Selection and Review JSPs

In `workshop.jsp`:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Select Workshop and Seats</h1>

<form:form modelAttribute="registration"
           action="${flowExecutionUrl}"
           method="post">

    <div>
        <label for="workshopId">Workshop</label>
        <form:select path="workshopId" id="workshopId">
            <form:option value="" label="-- Select workshop --"/>
            <form:option value="SPRING-INTRO"
                         label="Spring Web Flow Basics"/>
            <form:option value="SPRING-ADVANCED"
                         label="Spring Web Flow Advanced"/>
        </form:select>
        <form:errors path="workshopId" cssClass="field-error"/>
    </div>

    <div>
        <label for="seats">Seats (1–5)</label>
        <form:input path="seats" id="seats"
                    type="number" min="1" max="5"/>
        <form:errors path="seats" cssClass="field-error"/>
    </div>

    <button type="submit" name="_eventId_next">
        Review
    </button>
    <button type="submit" name="_eventId_back">
        Back
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
```

If the user enters `seats=8` and clicks "Review", `validateWorkshopSelection` raises an error on `seats`. The flow remains in `workshopSelection`; the message appears next to the seats input. If they click "Back", the `back` transition skips validation to return to `contactDetails`.

In `review.jsp`, render data with JSTL instead of submitting hidden fields containing the entire draft:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<h1>Review Registration</h1>

<dl>
    <dt>Full Name</dt>
    <dd><c:out value="${registration.fullName}"/></dd>

    <dt>Email</dt>
    <dd><c:out value="${registration.email}"/></dd>

    <dt>Workshop</dt>
    <dd><c:out value="${registration.workshopId}"/></dd>

    <dt>Seats</dt>
    <dd><c:out value="${registration.seats}"/></dd>
</dl>

<form action="${flowExecutionUrl}" method="post">
    <c:if test="${not empty _csrf}">
        <input type="hidden"
               name="${_csrf.parameterName}"
               value="${_csrf.token}"/>
    </c:if>

    <button type="submit" name="_eventId_editContact">
        Edit Contact
    </button>
    <button type="submit" name="_eventId_editWorkshop">
        Edit Workshop
    </button>
    <button type="submit" name="_eventId_confirm">
        Confirm Registration
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form>
```

`<c:out>` escapes dynamic content to reduce XSS risk. When using Spring Security CSRF protection, a POST form requires a valid token; the template uses `_csrf` when Security provides that attribute. `form:form` can automatically integrate token injection when an appropriate `RequestDataValueProcessor` is configured.

### Why Not Use Hidden Fields for All Review Data?

If you resubmit `email`, `workshopId`, and `seats` from hidden inputs and treat them as trusted data, a user can manually tamper with the request. On the review screen, the flow already holds `registration` in flow scope; it only needs to send the confirmation event. Even so, the service still re-validates data when executing the business operation.

## 9. Business Outcomes and Technical Failures at Confirmation

Example of a service contract with two business outcomes:

```java
package com.example.registration;

public enum RegistrationOutcome {
    CONFIRMED,
    SOLD_OUT
}
```

```java
package com.example.registration;

public interface RegistrationService {
    RegistrationOutcome registerOnce(
        String requestId,
        String fullName,
        String email,
        String workshopId,
        int seats
    );
}
```

`RegistrationAction` translates the service outcome into an event that `action-state` can consume:

```java
package com.example.registration;

import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.Event;

@Component("registrationAction")
public class RegistrationAction {
    private final RegistrationService service;

    public RegistrationAction(RegistrationService service) {
        this.service = service;
    }

    public Event submit(RegistrationDraft draft) {
        try {
            RegistrationOutcome outcome = service.registerOnce(
                draft.getRequestId(),
                draft.getFullName(),
                draft.getEmail(),
                draft.getWorkshopId(),
                draft.getSeats()
            );

            if (outcome == RegistrationOutcome.CONFIRMED) {
                return new Event(this, "success");
            }
            if (outcome == RegistrationOutcome.SOLD_OUT) {
                return new Event(this, "soldOut");
            }
            throw new IllegalStateException("Unexpected outcome");

        } catch (TemporaryRegistrationException ex) {
            // Only catch failure types that the application classifies as recoverable.
            return new Event(this, "retryableFailure");
        }
    }
}
```

`TemporaryRegistrationException` is an application-defined exception; compiling the example requires this class and a service implementation. Events such as `soldOut` or `retryableFailure` are **application-defined** names; Spring Web Flow does not automatically classify SQL errors or timeouts into those events.

A real service must perform the following:

- Verify participation permissions and re-validate all data before writing.
- Check that the workshop is still open and enough seats remain at the transaction boundary, handling concurrent registrations.
- Apply the idempotency key `requestId` so two confirm/retry attempts for the same logical request do not create two records.
- Distinguish the **`SOLD_OUT` business outcome** from **technical failures**; a timeout does not mean the workshop is sold out.
- When a commit may have succeeded while the response was lost, look up the outcome by request key before allowing a retry.

This example uses `temporaryFailure` for classified technical failures with a recovery policy. Programming bugs, configuration errors, or unrecognized exceptions do not automatically become a `retryableFailure` event; they must go through the application's exception-handling mechanism. Clicking "Cancel" on the retry screen only stops the flow and cannot guarantee that the transaction did not occur if the commit outcome is unknown.

## 10. Understanding the Processing Order of a "Continue" Event

```mermaid
flowchart TD
    A["POST to flowExecutionUrl"] --> B["Resolve flow execution and state"]
    B --> C["Read event next"]
    C --> D["Bind fields allowed by the state"]
    D --> E{"Binding succeeded?"}
    E -->|No| F["Stay on view and display errors"]
    E -->|Yes| G["State-specific validation"]
    G --> H{"Any errors?"}
    H -->|Yes| F
    H -->|No| I["Transition to next state"]
```

Examples:

1. `email=abc` at `contactDetails` binds as a String, but the validator returns a format error.
2. `seats=abc` at `workshopSelection` causes a conversion error when binding to `int`.
3. `seats=9` binds successfully, but the validator reports an out-of-range error.
4. `back` and `cancel` skip binding/validation due to transition configuration.
5. `confirm` from `review` invokes the action, while `next` on input screens does not write data directly.

**Every critical business constraint must be re-checked in the service.** Whether a workshop still has seats available can change after the user opens the review screen; form validation does not guarantee transactional consistency.

## 11. Scopes, Back Navigation, and Session Expiration

| Scope or Storage | Example Data | Lifecycle |
| --- | --- | --- |
| `requestScope` | Intermediate values of a single request | One request processing cycle |
| `viewScope` | Auxiliary display state of one screen | One view-state |
| `flashScope` | Short-lived messages across transitions | Short-lived across Web Flow steps |
| `flowScope` | `registration` draft and `requestId` | Entire flow execution |
| Database | Committed registration or long-lived draft | Independent of the flow |

A form "Back" button is a **Web Flow event**, distinct from the browser's Back button. The browser may display a cached HTML page or resubmit a URL containing an old execution key; snapshot/history behavior depends on Web Flow's repository configuration.

When an execution expires or has already ended, the application should present a clear notice page and a way to restart. If data recovery is desired, load a durable draft subject to access permissions; never reuse events from an expired execution to perform a new transaction.

## 12. Integration Test Scenarios for the Journey

Tests should observe **the current state, per-field errors, data in scope, and the number of service invocations**.

| Scenario | Action | Expected Result |
| --- | --- | --- |
| Start flow | Start `registration` | State `contactDetails` |
| Missing full name | `next` with blank full name | Stay in `contactDetails`, error on `fullName` |
| Invalid email | `next` with invalid email | Stay in `contactDetails`, error on `email` |
| Step 1 valid | Enter valid contact → `next` | Move to `workshopSelection` even though workshop is unselected |
| No workshop selected | `next` | Stay in `workshopSelection`, error on `workshopId` |
| Invalid seat type | `seats=abc` → `next` | Binding error at `workshopSelection` |
| Too many seats | `seats=9` → `next` | Validation error at `workshopSelection` |
| Cancel while invalid | `cancel` | `cancelled`, service not called |
| Go back | `back` | `contactDetails`, preserves saved full name/email |
| Review screen | Valid workshop → `next` | `review`, no write operation yet |
| Edit contact | `editContact` from `review` | `contactDetails`, preserves workshop and seats |
| Edit workshop | `editWorkshop` | `workshopSelection`, preserves contact details |
| Confirm | `confirm`, returns `CONFIRMED` | `completed`, writes exactly one request |
| Sold out | `confirm`, returns `SOLD_OUT` | `soldOut`, offers another choice |
| Temporary failure | Service throws classified exception | `temporaryFailure`, commit not assumed |
| Retry | `retry` with same `requestId` | Consistent result, no duplicate write |
| Wrong-state event | Send `confirm` from `contactDetails` | Cannot bypass input screens |
| Expired execution | Submit old execution key | Handled as expired session, no new transaction created |

Pseudocode for a success path with back-editing:

```text
startFlow("registration")
  -> currentState == "contactDetails"

submit("next", fullName="Lan", email="lan@example.com")
  -> currentState == "workshopSelection"
  -> service.callCount == 0

submit("next", workshopId="SPRING-INTRO", seats=2)
  -> currentState == "review"

submit("editContact")
  -> currentState == "contactDetails"
  -> draft.workshopId == "SPRING-INTRO"

submit("next", fullName="Lan Anh", email="lan@example.com")
submit("next", workshopId="SPRING-INTRO", seats=2)
  -> currentState == "review"

mockServiceOutcome(CONFIRMED)
submit("confirm")
  -> currentState == "completed"
  -> service.callCount == 1
```

The snippet above is **pseudocode**, not a runnable test API. In practice, you can use Spring Web Flow's flow testing utilities combined with a mock service. Specifically, verifying idempotency/concurrency requires integration tests against real storage and transactions or an equivalent environment.

## 13. Common Mistakes

**Validator runs on the entire model at the first step.** The user hasn't picked a workshop yet, but gets a workshop error on the contact screen. Check Bean Validation configuration and apply per-state/per-group validation at the right step.

**Forgetting `<binder>` on each screen.** A request might mutate properties outside the current step. Restrict fields with a whitelist and verify permissions in the service.

**Cancel button getting blocked.** If the cancel transition still binds/validates the form, invalid input can trap the user inside the flow. Use `bind="false" validate="false"` for buttons that must leave a screen unconditionally.

**Draft lost on back navigation.** Ensure the model stays in flow scope; avoid instantiating a fresh object on each screen or using a shared session key.

**Review page saving data on its own.** Refreshes or re-renders can trigger side effects. Persist only inside the action-state reached after the confirmation event, backed by idempotency in the service.

**Assuming validation guarantees seat availability.** Remaining seats can change after form validation; the service must re-check inside the transaction.

**Confusing sold-out outcomes with timeouts.** The service must return a clear business outcome or a classified technical error; a timeout may have happened after commit.

**Mismatching state IDs and view names.** `view="registration/workshop"` is the template name, whereas `id="workshopSelection"` is the state ID. Transition `to` targets reference state IDs, not JSP paths.

## 14. Extended Practice and Completion Checklist

After building the flow above, try adding:

1. A `paymentMethod` screen before `review`, with validation strictly for payment methods on that screen.
2. A cross-screen condition: the advanced workshop requires an email from an allowed domain. Choose the appropriate place to validate and re-verify in the service.
3. An optional `coupon` screen; an invalid discount code must display an error without losing the draft.
4. A `subflow-state` for email verification, clearly defining input, outcomes, output, and data belonging to the parent flow.

To evaluate your solution, verify all of these criteria:

- [ ] Each screen binds and validates only the fields designed for that screen.
- [ ] Type-conversion errors and rule errors are attached to the right fields.
- [ ] `next` advances only when the current step is valid.
- [ ] `back` and `cancel` are not blocked by an invalid form.
- [ ] The draft is preserved when reviewing and going back to edit.
- [ ] The review screen only reads server-side data.
- [ ] Only the confirmation event leads to the persistence action.
- [ ] The service checks permissions, re-validates conditions, and guards the transaction.
- [ ] Retries keep the same `requestId` and do not create duplicate registrations.
- [ ] Tests cover the happy path, per-step errors, technical failures, and session expiration.

A well-designed multi-step form must guarantee both **navigation consistency** and **data consistency**. Spring Web Flow captures states, events, and transitions in a clear specification; the developer's responsibility is to define binding, per-screen validation, draft scope, and business handling upon confirmation accurately.
