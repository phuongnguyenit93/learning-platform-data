# `view-state` `model` Attribute and the Postback Lifecycle in Spring Web Flow

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish `id`, `view`, and `model` in a `view-state`, and identify which Java object receives form data.
- Explain each step from rendering the form to receiving an HTTP postback, binding, type conversion, validation, event handling, and transition.
- Build a multi-step form that preserves data across views using `flowScope` and returns errors to the right screen when input is invalid.
- Control per-event binding/validation with `bind="false"` and `validate="false"`, and restrict editable properties using `<binder>`.
- Diagnose common issues: lost flow execution, null/empty model, type mismatch on input, transitioning when invalid, reset data, or unintended property modification.

**Context:** In Spring Web Flow, a journey such as registration, booking, or checkout is modeled as **state → event → transition**. Users may submit forms across multiple HTTP requests, yet Web Flow continues the same *flow execution*, manages state, and decides the next step. Therefore, postback handling differs from how a standalone Spring MVC controller receives a `@ModelAttribute` and chooses a redirect/view URL on its own.

## 2. What Does `view-state` `model` Actually Mean?

A `view-state` is a state with a UI that renders and pauses the flow while waiting for the user to signal an event. Consider these three attributes:

```xml
<view-state id="enterDetails" view="enterDetails" model="registration">
    <transition on="next" to="review" />
</view-state>
```

| Component | Answers the question | Role |
|---|---|---|
| `id="enterDetails"` | Which step is the flow currently on? | State name, used to define transitions and state-based validation conventions. |
| `view="enterDetails"` | Which UI is rendered? | View name used by the presentation technology and `ViewResolver` to locate the template. |
| `model="registration"` | Where will the postback write data? | Expression pointing to the **model object** used for data binding and validation. |

`model` is **not** an HTML filename, nor does it automatically instantiate a new object on every incoming request. The object must already exist in a scope accessible to the flow. For example, declaring:

```xml
<var name="registration" class="com.example.flow.RegistrationForm" />
```

creates the `registration` variable in `flowScope` when the flow starts. `model="registration"` resolves the variable using the scope resolution mechanism; you can also write `model="flowScope.registration"` explicitly to make the intent clear. A model can also belong to `viewScope` if the data is only needed for a single screen.

When a `view-state` has a `model` and a view event requiring form processing occurs, Web Flow provides a default workflow: **read request parameters → bind to model properties → convert types → validate → evaluate transition**. When binding or validation errors occur, Web Flow keeps the user on the current view to fix them and displays error messages.

> Distinguish the **flow model** from the **MVC model**: the object referenced by the `model` expression is the flow's business/form data; when integrated with Spring MVC, the view can see that object under the corresponding attribute name to render and receive input values. `model` in XML configures state behavior—it is not a per-request `Model.addAttribute(...)` call inside a controller.

## 3. Lifecycle from Initial Request to Postback

### 3.1. Execution Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant Flow as Web Flow
    participant Model as registration (flowScope)
    participant View as enterDetails
    User->>Browser: Open /registration
    Browser->>Flow: GET launch flow
    Flow->>Model: Create variable, enter view-state
    Flow->>View: on-render, render form
    View-->>Browser: Form + flowExecutionUrl
    User->>Browser: Fill form, click Continue
    Browser->>Flow: POST _eventId_next + fields
    Flow->>Model: Bind and convert data types
    Flow->>Model: Validate by state/event
    alt Binding or validation errors exist
        Flow->>View: Stay in state, prepare messages
        View-->>Browser: Re-render form and errors
    else Valid
        Flow->>Flow: Select transition next → review
        Flow-->>Browser: Transition to next view
    end
```

**Step 1 — Launch and enter state.** A request is received by `FlowHandlerAdapter`/Web Flow mapping, the flow is created, and flow-level `<var>` variables are initialized. Upon entering `enterDetails`, Web Flow allocates a `viewScope` for this state. `on-entry` (if present) runs when entering the state; `on-render` runs before the initial render and before every re-render.

**Step 2 — Render the form.** The view reads the current model and renders its values. The form submission URL must point to the **current flow execution** (for example, using the `flowExecutionUrl` variable provided by Web Flow). The execution key lets the server resume the exact flow rather than starting a new journey.

**Step 3 — User triggers an event.** In an HTML view integrated with Spring MVC, a button with `name="_eventId_next"` is interpreted as the `next` event. Another option is a hidden field `name="_eventId" value="next"` when the form has only one event. The event name must match `on="next"` in a transition.

**Step 4 — Resume flow and bind.** Web Flow restores the current execution/state, reads submitted parameters, assigns allowed fields to the model, and converts HTTP strings into the target Java types (`String`, numbers, `LocalDate`, enum, etc.). Binding errors—such as submitting `"tomorrow"` for a `LocalDate` without a matching converter—are recorded so messages can be displayed.

**Step 5 — Validation.** If binding applies and the transition does not disable validation, configured rules (Bean Validation or Web Flow convention validators) are applied. Validation errors prevent the user from advancing through a transition that requires valid data.

**Step 6 — Handle transition.** When data is valid, Web Flow selects the transition whose `on` matches the event and satisfies any conditions, executes transition actions (if any), and changes state. Leaving `enterDetails` destroys that state's `viewScope`; `flowScope.registration` remains available for the `review` step.

**Step 7 — Render the next state.** In standard web setups, Web Flow uses a redirect around rendering the state (**Post/Redirect/Get**) so refreshing the page does not replay the POST request. This is default behavior that can be affected by rendering/Ajax configuration; you should not assume the execution URL stays constant.

### 3.2. When the User Enters Invalid Input, What Is Preserved?

Suppose the user enters an invalid email:

1. The corresponding field is bound to the model if type conversion succeeds.
2. The validator records an error for the `email` field.
3. The transition `next → review` **is not executed**; the current view re-renders with the entered values and errors.
4. Because the flow has not left the state, the state's `viewScope` continues serving updates within the same state, and `flowScope.registration` remains part of the active flow.

Some fields may fail type conversion, so do not assume every submitted value has been successfully written to the Java object. Rely on form data and messages provided by the view's binding mechanism to redisplay invalid input.

## 4. End-to-End Example: Two-Screen Appointment Registration

Scenario: the customer enters full name, email, and appointment date; selects **Continue** to review; **Back** to edit; **Cancel** to exit. The example below focuses on navigation and binding; `completed` illustrates ending the flow and does not yet persist data to a database.

### 4.1. Form Object in Java

```java
package com.example.flow;

import java.io.Serializable;
import java.time.LocalDate;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Future;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.format.annotation.DateTimeFormat;

public class RegistrationForm implements Serializable {
    private static final long serialVersionUID = 1L;

    @NotBlank
    private String fullName;

    @NotBlank
    @Email
    private String email;

    @NotNull
    @Future
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate appointmentDate;

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public LocalDate getAppointmentDate() { return appointmentDate; }
    public void setAppointmentDate(LocalDate appointmentDate) {
        this.appointmentDate = appointmentDate;
    }
}
```

This is a form object with a default no-arg constructor and getters/setters suitable for binding. `@DateTimeFormat` specifies the ISO format such as `2027-01-15`. Bean Validation annotations define constraints on the model; for them to actually run, the flow must have a Bean Validation validator configured. With Spring Web Flow 3.x, the example uses the `jakarta.validation` namespace; older 2.x projects may use `javax.validation`, depending on the Spring/Jakarta version.

### 4.2. Flow XML Definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow">

    <!-- Create one object shared across the entire flow. -->
    <var name="registration" class="com.example.flow.RegistrationForm" />

    <view-state id="enterDetails" view="enterDetails" model="registration">
        <binder>
            <binding property="fullName" required="true" />
            <binding property="email" required="true" />
            <binding property="appointmentDate" required="true" />
        </binder>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="completed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

**How to read it:** `<var>` ensures form data does not disappear when moving from `enterDetails` to `review`. `<binder>` allows only three fields to be updated on the input screen. `next` binds and validates by default; `cancel` skips both. The `review` screen only displays data (it does not declare `model` to bind a form there). `confirm` ends the flow; in a real application, persisting the record should happen at the appropriate business step, with access control checks and protection against duplicate creation on resubmission.

### 4.3. Input View: Illustrated with Spring MVC JSP Form Tags

The JSP snippet below assumes Web Flow is already integrated with Spring MVC, the view resolver points to the right JSP, and a form model named `registration` exists. This is the view body; configuring `FlowHandlerMapping`, `FlowHandlerAdapter`, and CSRF depends on the application.

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="registration">

    <label for="fullName">Full Name</label>
    <form:input id="fullName" path="fullName" />
    <form:errors path="fullName" cssClass="error" />

    <label for="email">Email</label>
    <form:input id="email" path="email" />
    <form:errors path="email" cssClass="error" />

    <label for="appointmentDate">Appointment Date (yyyy-MM-dd)</label>
    <form:input id="appointmentDate" path="appointmentDate" />
    <form:errors path="appointmentDate" cssClass="error" />

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel" formnovalidate>Cancel</button>
</form:form>
```

Each `path` must match the Java property name; submitting either button causes Web Flow to receive the corresponding event from `_eventId_...`. `formnovalidate` only affects browser-side validation; `bind="false"` in XML is the server-side rule that keeps the Cancel button from being blocked by invalid input. When Spring Security CSRF is enabled, the POST request must also include a valid token according to the security configuration.

The `review` screen can read `registration.fullName`, `registration.email`, and `registration.appointmentDate` for display, and then submit the `back` or `confirm` event to the flow execution URL. Because `registration` lives in `flowScope`, the entered fields are retained when transitioning to the confirmation screen.

## 5. Controlling Postback Per Event

Not every button on a form needs the same policy. That is why `bind` and `validate` are placed on **transitions**.

```xml
<view-state id="enterDetails" model="registration">
    <transition on="next" to="review" />

    <!-- Do not read/write POSTed form values, and do not validate. -->
    <transition on="cancel" to="cancelled" bind="false" />

    <!-- Accept entered values even if not yet valid enough to save a draft. -->
    <transition on="saveDraft" validate="false">
        <evaluate expression="draftService.saveDraft(registration)" />
    </transition>
</view-state>
```

`saveDraft` is a **separate** example: a transition without `to` can execute an action and re-render the current view; to use it in production, `draftService` must be configured and must check permissions/conditions for saving a draft. Do not enable draft saving if the domain rules forbid storing unvalidated data.

| Transition configuration | Postback binding? | Automatic validation? | When to use |
|---|---|---|---|
| `<transition on="next" to="review" />` | Yes (default) | Yes (default) | Proceed after valid input. |
| `<transition on="cancel" to="cancelled" bind="false" />` | No | No | Cancel/exit, ignoring current form input. |
| `<transition on="back" to="previous" validate="false" />` | Yes | No | Preserve partial input when going back or saving a draft. |

Two common misconceptions to avoid:

- `validate="false"` does **not** disable binding. A request with bindable fields can still mutate the model even when constraint validation is skipped.
- `bind="false"` skips binding and validation for **that event**, but it does not roll back data saved by earlier postbacks. For actions that terminate the flow, handle business side effects according to actual requirements.

## 6. Type Conversion, Field Restrictions, and Validation

### 6.1. Binding Is Not Just String Assignment

All HTTP parameters are client-supplied data. For example:

```text
_eventId_next=Continue
fullName=Nguyen Van A
email=a@example.com
appointmentDate=2027-01-15
```

`_eventId_next` triggers the event; `fullName`, `email`, and `appointmentDate` are the values intended for binding. Web Flow must convert `"2027-01-15"` into a `LocalDate` before calling the setter. If the client sends `"tomorrow"` without a matching formatter, binding produces a `typeMismatch` error and the current state re-renders. You can use `@DateTimeFormat`, a formatter/converter registered with `ConversionService`, or `converter` on a specific `<binding>`.

### 6.2. Why Declare `<binder>`?

By default in Web Flow, if no `<binder>` element is declared, writable public properties of the model can be targeted by binding. This creates a *mass assignment* risk if a client crafts parameters outside the form, such as `approved=true` or `role=ADMIN`. Hiding fields in the UI is not enough because users can construct arbitrary HTTP requests.

```xml
<view-state id="enterDetails" model="registration">
    <binder>
        <binding property="fullName" required="true" />
        <binding property="email" required="true" />
        <binding property="appointmentDate" required="true" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

When an explicit binder is defined, only the listed properties are allowed to bind in that view-state. `required="true"` creates an error if a required value is blank/not properly provided; it does not replace all business rules or annotations like `@Email` and `@Future`. A form should only include fields the user is actually allowed to edit; fields like roles, approval status, or final pricing must be determined server-side.

### 6.3. Two Common Validation Layers

**Bean Validation:** place constraints such as `@NotBlank`, `@Email`, and `@Future` on the model and ensure a `LocalValidatorFactoryBean` (or equivalent validator) is wired into flow builder services. In traditional Spring XML configuration, for example:

```xml
<webflow:flow-registry flow-builder-services="flowBuilderServices" />

<webflow:flow-builder-services id="flowBuilderServices"
                               validator="validator" />

<bean id="validator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean" />
```

This is a **configuration snippet** placed in a Spring bean file with the appropriate `webflow` and `beans` namespaces, not tags inside the flow XML shown earlier. Depending on the application/version, the validator may already be configured via Java config; check the actual integration.

**State-based validation:** Spring Web Flow also supports a state-based method convention. For the `enterDetails` state, you can create a `registrationValidator` bean with a `validateEnterDetails(...)` method to check step-specific business rules:

```java
import java.time.DayOfWeek;
import org.springframework.stereotype.Component;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.validation.ValidationContext;

@Component("registrationValidator")
public class RegistrationValidator {

    public void validateEnterDetails(RegistrationForm form,
                                     ValidationContext context) {
        if (form.getAppointmentDate() != null &&
            form.getAppointmentDate().getDayOfWeek() == DayOfWeek.SUNDAY) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .source("appointmentDate")
                    .defaultText("Appointments are not accepted on Sunday.")
                    .build()
            );
        }
    }
}
```

The bean name and method name must follow Web Flow's validator discovery convention; naming them arbitrarily and expecting automatic invocation will not work. Errors from binding and validation can be displayed by Spring form tags via `<form:errors>`. When multiple steps require different rule sets, Web Flow supports `validation-hints`/Bean Validation groups per state or transition.

**Useful debugging order when errors occur:** check binding/conversion first, check whether the validator is wired and enabled, and then check whether the transition enables validation. If a field failed to convert to its Java type, business rules depending on that field must handle `null` safely.

## 7. Relationship Between Model and Scopes

| Scope | Starts/Ends | Best suited for | Risk when misused |
|---|---|---|---|
| `requestScope` | Within the current request | Ephemeral derived data. | Does not automatically survive to the next postback. |
| `viewScope` | On entering a `view-state` / on leaving the state | Temporary UI state, Ajax selections, pagination within the same screen. | Lost when transitioning to another state. |
| `flowScope` | When the flow starts / when it ends | Multi-step forms, aggregated data for review/confirm. | Storing overly large or non-serializable objects causes flow persistence/restoration issues. |
| `conversationScope` | Within the conversation containing related flows | Data shared across a conversation, including subflows where appropriate. | Lifetime broader than needed for a short form. |

For `registration` in the example, `flowScope` is the natural choice because the form must persist on the review screen and when going back to edit. `viewScope` is only suitable if the object does not need to follow across states. In a flow execution, data often needs to be preserved across multiple HTTP requests; with default execution storage, use serializable objects and avoid storing open resources (connections, streams), heavy payloads, or unnecessary sensitive data in the flow.

`on-render` can run **multiple times** within the same state, including after validation errors. Do not place operations like `registration = new RegistrationForm()` or order-creation calls in `on-render`: each re-render could wipe entered data or create duplicate records. Initialize data cleanly when the flow/state starts or via clearly guarded actions.

## 8. Analyzing Key Postback Scenarios

| Scenario | Expected behavior | Checkpoint |
|---|---|---|
| Submit `next` with all valid fields | Bind + validate succeed, transition to `review`. | Next state sees the same `flowScope.registration`. |
| Submit `next` with invalid email | Stay in `enterDetails`, display email error. | Validator is triggered; error is displayed in the view. |
| Submit `next` with unparseable date | Binding fails, no state transition. | `@DateTimeFormat`/converter and `typeMismatch` message. |
| Submit `cancel` even when form has invalid values | End via `cancelled`. | `bind="false"` avoids being blocked by binding/validation. |
| Submit `next` with forged field `approved=true` | Prevent this field from participating in binding. | Allowed field list in `<binder>`. |
| Go back from `review` to `enterDetails` | Previous data reappears in the form. | Model uses `flowScope`, not `requestScope`. |
| Browser refresh or Back button | Depends on flow execution and history; does not automatically re-save business state. | Redirect, history policy, execution key validity. |
| Postback with stale/expired execution key | Do not assume it can resume normally. | Flow execution repository configuration and error/recovery handling. |

If an HTTP POST targets a URL other than `flowExecutionUrl` or lacks execution information, the handler may fail to locate the running flow, and binding for the expected view-state will not occur. For applications with multiple tabs, stale requests, or expired sessions, test how the app reports errors and lets the user safely restart the journey.

## 9. How to Test a Postback Cycle

An integration test suite is more valuable than only unit-testing DTO setters:

1. **Start the flow:** call the launch URL, verify the response renders the input view and contains a valid flow execution.
2. **Valid data:** POST to the execution URL with `_eventId_next` and the three fields; verify the `review` state and preserved data.
3. **Data syntax error:** submit an unparseable date; verify the flow stays in `enterDetails` with a field error.
4. **Business rule error:** submit a syntactically valid Sunday date; verify the validator returns an error and no transition to `review` happens.
5. **Cancel with invalid data:** submit `_eventId_cancel` along with invalid fields; verify it reaches the `cancelled` outcome.
6. **Protect the model:** intentionally submit a property outside the binder (such as `approved` if the DTO has a setter); verify unlisted fields remain unchanged.
7. **Go back and continue:** from `review`, send the `back` event, edit data, and resubmit `next`; verify updated values remain consistent.
8. **Invalid execution:** test an expired session or stale execution key; verify errors are handled per application policy without creating duplicate business actions.

You can implement these using Spring Web Flow's flow execution test utilities or web integration tests appropriate to your stack. For the final action that creates an order/appointment, add *idempotency* tests at the service or database layer: Web Flow assists with navigation, but does not replace protection against duplicate writes.

## 10. Misconceptions to Check Yourself On

- **“Having `model="registration"` makes Web Flow automatically create the model on every GET/POST.”** No. You must initialize the object in the appropriate scope; `<var>` creates a flow variable when the flow starts.
- **“On postback, as long as a field name exists, its setter will be called.”** Only if the field is allowed to bind and type conversion succeeds. `<binder>` helps restrict this.
- **“`validate="false"` prevents accepting any client data.”** False: it only disables validation for that event; binding can still update the model.
- **“Validation errors transition to another state and then come back.”** By default, errors block the transition, and the current view-state re-renders the messages.
- **“Storing the model in `viewScope` is always right because the form is on one page.”** Only when data does not need to move to another state; multi-step flows usually require `flowScope`.
- **“I need to call `bindAndValidate()` manually on every submit.”** With modern `view-state model="..."`, binding/validation is coordinated automatically by Web Flow; `FormAction` is a different API/approach seen in older examples, and the two mechanisms should not be mixed mechanically.
- **“Simply adding `@Email` makes validation run automatically in every project.”** You need a Bean Validation provider and validator properly wired into the flow configuration.

## 11. Practice Exercise

Extend the appointment registration example to three states: `enterContact` (full name, email), `chooseDate` (appointment date), and `review`. The same `RegistrationForm` resides in `flowScope`. Each state declares a `<binder>` allowing only its corresponding fields. Design `next`, `back`, and `cancel` events where going back keeps entered data without forcing validation on fields belonging to a later step.

Verify with three specific checks: (1) entering an invalid email prevents moving to the next step; (2) on `chooseDate`, clicking Back while the date is still blank still returns to `enterContact` without losing the email; (3) submitting `role=ADMIN` on any postback never modifies properties outside the binder list. If you can explain each request's outcome using **event → binding → conversion → validation → transition → render**, you have mastered the mechanism.

## 12. References

- [Spring Web Flow 3.0.x Reference Guide — Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — sections *Binding to a Model*, *Suppressing Binding*, *Specifying Bindings Explicitly*, *Validating a Model*, *Suppressing Validation*.
- [Spring Web Flow 3.0.x Reference Guide — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — section *Signaling an Event from a View*, including `_eventId`, `_eventId_*`, and `flowExecutionUrl`.
