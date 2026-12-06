# Handling Data Errors and Re-Rendering the View

In the **View-state** chapter, each screen represents a user interaction point within a flow. With **SPRING_WEB_FLOW**, a `view-state` can receive form data, bind that data to a model, and validate it before executing a transition. When data is invalid, the flow keeps the user on the current screen and displays error messages so they can correct it. This mechanism lets multi-step web journeys be governed by states, events, transitions, and subflows instead of having controllers coordinate each screen manually.

This lesson uses a booking form to illustrate three tasks: identifying binding errors, validating business rules, and re-rendering the view with appropriate messages.

## 1. Distinguishing Binding Errors from Validation Errors

Two error groups commonly arise when a user submits a form:

| Error type | Example | How it is handled |
|---|---|---|
| Binding/conversion | The user types letters into a guest count field of type `Integer`; an entered date cannot parse into the model's date type. | The binder cannot convert the value. The error is recorded so the view can re-render with the submitted data and an error message. |
| Validation | Guest count is a valid number but equals `0`; email is blank; check-in date is in the past. | A validator or validation method checks the bound values and adds error messages to the message context. |

Binding answers the question: "Can the submitted value be converted into the model's data type?" Validation answers: "Does the received value satisfy the application's rules?" A value can bind successfully and still be invalid under business rules.

Never rely solely on browser-side checks. Requests can be crafted directly or client-side data tampered with, so critical rules must be validated on the server.

## 2. Declaring the Model and `view-state`

The example below uses `BookingForm` as the input screen's model. It defines `fullName`, `email`, and `guestCount` properties with matching JavaBean getters and setters.

```xml
<var name="booking" class="com.example.booking.BookingForm" />

<view-state id="enterDetails" model="booking">
    <binder>
        <binding property="fullName" />
        <binding property="email" />
        <binding property="guestCount" />
    </binder>

    <transition on="submit" to="review" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>

<view-state id="review" />
<end-state id="cancelled" />
```

`<var>` creates a `booking` variable in flow scope. `model="booking"` binds that object to `enterDetails`; the binder lists the properties permitted from the form. When the `submit` event is sent, Web Flow binds the data and runs validation before transitioning to `review`.

The two attributes on the `cancel` transition serve distinct roles:

- `validate="false"` skips validation for the cancel action. The user can exit the form even when required fields are blank.
- `bind="false"` skips binding submitted form data on this transition. This is useful when form values do not need to be saved in the flow model upon cancellation.

On the `submit` transition, binding and validation are enabled by default. Only declare `validate="false"` on actions legitimately allowed to bypass checks, such as canceling or stepping back per application rules.

## 3. Writing Validation Logic for a `view-state`

Spring Web Flow supports state-named validation methods on the model. For state `enterDetails`, you can define `validateEnterDetails` accepting a `ValidationContext`.

```java
package com.example.booking;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.validation.ValidationContext;

public class BookingForm {
    private String fullName;
    private String email;
    private Integer guestCount;

    public void validateEnterDetails(ValidationContext context) {
        MessageContext messages = context.getMessageContext();

        if (fullName == null || fullName.trim().isEmpty()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("fullName")
                    .defaultText("Please enter your full name.")
                    .build());
        }

        if (email == null || email.trim().isEmpty()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("email")
                    .defaultText("Please enter your email.")
                    .build());
        }

        if (guestCount == null || guestCount < 1 || guestCount > 8) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("guestCount")
                    .defaultText("Guest count must be between 1 and 8.")
                    .build());
        }
    }

    // Add getters and setters for fullName, email, guestCount.
}
```

In this example, `ValidationContext` provides a `MessageContext` for adding messages. Each message specifies a property name as its `source`, allowing the view to attach errors to the matching input field. `defaultText` supplies fallback text if no message key is resolved from a message bundle.

The validation method name must match the state ID using the convention `validate` + PascalCase state name. If you rename `id="enterDetails"`, rename the method accordingly. Required getters and setters must be implemented on the model class.

If your application integrates Bean Validation or a Spring `Validator`, you can also use constraints such as `@NotBlank`, `@Email`, `@Min`, and `@Max` per the application's validator setup. Regardless of approach, enforce checks on the server and ensure errors flow back to the active view-state.

## 4. Displaying Errors in JSP

The Spring MVC Form Tag Library binds inputs to the model and renders property-specific errors. The form must submit to `${flowExecutionUrl}` so the request resumes the active flow execution.

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h2>Booking Details</h2>

<form:form modelAttribute="booking"
           method="post"
           action="${flowExecutionUrl}">

    <div class="error-summary">
        <form:errors path="*" />
    </div>

    <div>
        <form:label path="fullName">Full Name</form:label>
        <form:input path="fullName" />
        <form:errors path="fullName" cssClass="field-error" />
    </div>

    <div>
        <form:label path="email">Email</form:label>
        <form:input path="email" type="email" />
        <form:errors path="email" cssClass="field-error" />
    </div>

    <div>
        <form:label path="guestCount">Number of Guests</form:label>
        <form:input path="guestCount" type="number" />
        <form:errors path="guestCount" cssClass="field-error" />
    </div>

    <button type="submit" name="_eventId_submit">Next</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

`modelAttribute="booking"` must match the model name in `view-state`. Every `path` must match a Java property declared in the binder. `form:errors path="*"` renders a general error list; `form:errors path="email"` renders errors specific to the email field.

When binding or validation fails, the `submit` transition does not execute. The flow remains in `enterDetails`, the view re-renders, and the `form:errors` tags display messages. Successfully bound values remain in the model so the user does not have to re-enter the entire form. On a type conversion error, the offending field may retain its previous value or fail to update because the raw string could not convert to the property's type.

## 5. Processing Flow When Errors Occur

```mermaid
flowchart TD
    A[enterDetails: render form] --> B[User submits form]
    B --> C[Bind data into booking]
    C --> D{Binding and validation succeed?}
    D -->|Yes| E[Transition to review]
    D -->|No| F[Keep errors in message context]
    F --> G[Re-render enterDetails and form:errors]
    G --> A
    A -->|Event cancel, bind=false, validate=false| H[End state cancelled]
```

The sequence works as follows:

1. The user opens `enterDetails`; the view receives the `booking` model.
2. The user sends the `submit` event along with form inputs.
3. Web Flow binds the properties permitted by the binder. If conversion or binding errors occur, they are recorded.
4. When binding allows continuing, validation checks model rules and adds errors to the message context if needed.
5. If errors exist, the flow stays in the current state and re-renders the view. If there are no errors, `submit` transitions the flow to `review`.

Re-rendering the view is therefore a built-in part of the `view-state` lifecycle. There is no need to write a separate controller just to redirect users back to the same screen when input is invalid.

## 6. Handling Business Error Messages

Not all errors can be caught during form validation. For example, an email may have a valid format yet already belong to another account. Such rules usually require calling a service or querying a database.

When a flow action detects a business error and needs to return to the form, it can add a message to `RequestContext`'s message context and return an event so the flow follows a transition back to `enterDetails`. Example of adding the message:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.RequestContext;

public void addDuplicateEmailMessage(RequestContext context) {
    context.getMessageContext().addMessage(new MessageBuilder()
            .error()
            .source("email")
            .defaultText("This email is already in use. Please enter a different email.")
            .build());
}
```

This snippet illustrates funneling a business error into the same form error display mechanism. In a real action, call this method when the service reports a duplicate email and configure the action's transition back to the input view. Avoid letting ordinary business exceptions bubble out as unhandled server errors.

If an error is not tied to a single field, add a message without a `source` to show it as a form-level error. To preserve user-entered values, ensure the flow model remains in the appropriate scope when returning to the view.

## 7. Skipping Validation at the Right Time

Some events do not require valid data. For example, the user chooses Cancel before filling out required fields. If the cancel transition still runs validation, the user gets stuck on the form due to blank required fields.

```xml
<transition on="submit" to="review" />
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

The `cancel` transition bypasses binding and validation so it can end the flow even with an incomplete form. Never apply this setting to save or confirm transitions, as doing so could let invalid data continue into business processing.

## 8. Common Errors When Re-Rendering Views

| Symptom | Cause to check |
|---|---|
| Flow transitions to next state despite invalid data | Validation was not invoked, transition sets `validate="false"`, or validation logic did not add messages to `MessageContext`. |
| Flow stays on form but no message appears | `source` mismatches property name, view lacks `form:errors`, or message was not added to the current request's message context. |
| Entered values disappear on re-render | Mismatched `modelAttribute`, `model`, or property names; check scope and model re-creation logic. |
| One field does not bind values | Property missing from binder, missing setter, or submitted value fails conversion to the Java type. |
| Cannot cancel when form is empty | Cancel transition lacks `validate="false"`; consider adding `bind="false"` if input is unneeded on cancel. |
| Business error does not appear next to field | Message lacks `source` matching property name, or action failed to add message to `RequestContext.getMessageContext()`. |

When debugging, determine whether the failure happened during binding, validation, or a business action. Then inspect the message context and property names before modifying transitions. This breakdown prevents changing navigation config when the real bug lies in the model or view.

## 9. Practice

Complete the booking screen with the three fields `fullName`, `email`, and `guestCount`.

1. Create the `BookingForm` model, declare the `booking` variable, and attach it to `view-state` `enterDetails`.
2. Restrict the binder to the three form properties.
3. Implement `validateEnterDetails(ValidationContext context)` to validate full name, email, and guest count from `1` to `8`.
4. Build a JSP using `form:form`, `form:input`, and `form:errors` to show both summary errors and field errors.
5. Submit the form with guest count `0`; confirm the flow stays in `enterDetails` and the error appears beside the field.
6. Enter letters into the guest count field to observe type conversion errors.
7. Click Cancel on an empty form; verify the cancel transition skips binding and validation as configured.

You have completed this lesson when you can distinguish binding errors from validation errors, explain why a flow stays in its `view-state` when data is invalid, and route error messages to the right form fields.
