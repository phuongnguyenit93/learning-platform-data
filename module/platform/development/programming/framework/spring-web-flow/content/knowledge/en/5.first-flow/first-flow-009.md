# Creating Forms or Links That Emit Events

In the **First Flow** chapter, we need a way for users to interact with each state of the flow. With **SPRING_WEB_FLOW**, forms and links can emit events so Spring Web Flow selects the matching transition. Organizing things this way models multi-step web journeys using states, events, transitions, and subflows instead of placing all navigation logic in controllers.

This lesson focuses on binding a form or a link to a `view-state`'s events while passing form data into the flow's model.

## 1. From user interaction to an event

A `view-state` renders a screen. When the user submits a form or clicks a link, the request returns to the flow execution URL carrying an event ID. Spring Web Flow reads that event, finds a `<transition>` with a matching `on` attribute, and transitions to the target state if that transition exists.

For example, a booking input screen can accept two events:

- `continue`: the user submits information to move to the review screen.
- `cancel`: the user cancels and terminates the booking flow.

The event name in the request must match the `on` value in the flow definition. An event ID is an action name within the flow, not a URL or a controller method name.

## 2. Declaring the model and transitions in the flow

We declare a `contact` object in flow scope. Spring Web Flow instantiates the object when the flow begins and preserves it throughout the current flow execution. The `view-state`'s `model` attribute links this object to the screen so form data can bind into it.

```xml
<var name="contact" class="com.example.web.ContactForm" />

<view-state id="contactDetails" model="contact">
    <binder>
        <binding property="fullName" />
        <binding property="email" />
    </binder>

    <transition on="continue" to="reviewContact" />
    <transition on="cancel" to="cancelled" validate="false" />
</view-state>

<view-state id="reviewContact" />
<end-state id="cancelled" />
```

In this example:

- `<var>` declares a flow variable named `contact`. The `ContactForm` class needs a suitable constructor and JavaBean getters/setters for the properties to bind.
- `model="contact"` designates the object serving as the model for the current view-state.
- `<binder>` restricts which properties may receive data from the request. Only `fullName` and `email` are bound in this example.
- The `continue` transition leads to `reviewContact`; the `cancel` transition leads to end-state `cancelled`.
- `validate="false"` on the cancel transition lets the user leave the form without being blocked by validation errors on incomplete input.

`reviewContact` and `cancelled` are target states declared within the same flow. When applying this in an application, add the review screen content and appropriate end handling for your business logic.

## 3. Creating a form to send an event

With JSP, the Spring MVC Form Tag Library provides tags that bind input fields to model properties. The form must submit to `${flowExecutionUrl}` to continue the right active flow execution.

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h2>Contact Information</h2>

<form:form modelAttribute="contact"
           method="post"
           action="${flowExecutionUrl}">
    <div>
        <form:label path="fullName">Full Name</form:label>
        <form:input path="fullName" />
        <form:errors path="fullName" cssClass="error" />
    </div>

    <div>
        <form:label path="email">Email</form:label>
        <form:input path="email" type="email" />
        <form:errors path="email" cssClass="error" />
    </div>

    <button type="submit" name="_eventId_continue">
        Continue
    </button>
</form:form>
```

Key points to note:

1. `modelAttribute="contact"` must match the model variable name used by the `view-state`.
2. `path="fullName"` and `path="email"` must match accessible properties on `ContactForm` that are allowed in the binder.
3. `action="${flowExecutionUrl}"` posts the request to the flow execution URL. This URL carries information identifying the current execution; do not assemble a static controller URL as a replacement.
4. The button name `_eventId_continue` tells Spring Web Flow to emit event `continue`. The suffix after `_eventId_` is the event ID matched against `on="continue"`.

When the request is processed, submitted data binds into `contact`. If model validation is configured and finds errors, the view-state re-renders the form with the corresponding errors; `<form:errors>` tags display errors per property. When data is valid, event `continue` triggers the transition to `reviewContact`.

## 4. Creating a link to send an event

Not every action requires a form. A link can send an event directly via the `_eventId` parameter on the flow execution URL:

```jsp
<a href="${flowExecutionUrl}&amp;_eventId=cancel">Cancel</a>
```

Here, `_eventId=cancel` emits event `cancel`, matching `on="cancel"`. Use `&amp;` inside HTML attributes to represent `&` syntactically cleanly. `${flowExecutionUrl}` already holds the flow execution information, so the link stays bound to the right flow instance.

Links suit simple navigation such as going back, cancelling, or picking a branch without submitting form data. For operations that submit or mutate business data, use a `POST` form and configure CSRF protection matching your application's Spring Security setup. Avoid turning a `GET` link into an action with side effects such as creating an order or processing payment.

## 5. Tracing an interaction

With the form above, the processing sequence runs as follows:

```mermaid
sequenceDiagram
    actor User as User
    participant View as contactDetails.jsp
    participant Flow as Spring Web Flow
    User->>View: Enter full name, email
    User->>View: Click Continue
    View->>Flow: POST flowExecutionUrl + _eventId_continue
    Flow->>Flow: Bind data into contact
    Flow->>Flow: Validate model
    alt Valid data
        Flow->>Flow: Select continue transition
        Flow-->>View: Render reviewContact
    else Validation errors
        Flow-->>View: Re-render contactDetails with errors
    end
```

When the user selects the Cancel link, the request carries `_eventId=cancel`; the flow selects the `cancel` transition and moves to the end-state. Because this transition sets `validate="false"`, incomplete data does not block the user from exiting the screen.

## 6. Common mistakes

| Symptom | Cause to check |
|---|---|
| Clicking button does not switch state | `_eventId_<id>` name does not match `on="<id>"`, or the transition is not inside the active view-state. |
| Form does not show entered data | `modelAttribute`, `model`, or `path` property name mismatch; check getters/setters and binder. |
| Flow does not resume the right execution | Form or link does not submit to `${flowExecutionUrl}`. |
| A property is not bound | Property is not declared in `<binder>` or property name is misspelled. |
| Cancel button is also blocked by validation | Check the cancel transition and set `validate="false"` if business rules allow leaving the form when data is invalid. |

When multiple submit buttons are needed in the same form, each button can use a distinct event name, such as `_eventId_saveDraft` and `_eventId_continue`. Declare matching transitions for each event so the flow can distinguish user actions.

## 7. Practice

Create a contact information entry screen with two fields, `fullName` and `email`.

1. Declare flow variable `contact` and attach it to `view-state` with `model="contact"`.
2. Create a form POSTing to `${flowExecutionUrl}`; have the Continue button emit `_eventId_continue`.
3. Add a Cancel link sending `_eventId=cancel`.
4. Declare two matching transitions: `continue` to the review screen, `cancel` to the end-state. Allow the cancel transition to skip validation if appropriate.
5. Test submitting the form with valid data, missing data, and cancelling when the form is empty. Observe which event is emitted, how the model changes, and which state the flow is in.

You complete this lesson when you can explain why the event name in the request must match the transition's `on` attribute, how a form binds data into a flow model, and how a link emits an event without submitting a form.
