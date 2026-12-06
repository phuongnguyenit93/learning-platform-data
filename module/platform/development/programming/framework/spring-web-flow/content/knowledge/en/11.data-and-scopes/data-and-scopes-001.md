# Data Modeling for Multi-Step Forms in Spring Web Flow

A multi-step form usually cannot be handled cleanly by treating each screen as an independent form submission. For example, a registration flow has three steps: entering contact information, entering an address, and confirming. Users may go back to a previous step to fix data, encounter a field error, reload the page, or cancel partway through. All of those actions must operate on **the same draft data**; only when confirmation succeeds should the system create the business record.

In **Spring Web Flow (SWF)**, `view-state` elements represent screens, `event`s represent user actions, `transition`s decide the next step, and the **model** holds the data that those screens edit together. Designing the model properly keeps navigation logic inside the flow definition instead of scattering it across multiple Spring MVC controllers.

## 1. Objectives and Mental Model

After this lesson, you will be able to:

- Create a shared **draft/form backing object** across multiple steps and distinguish it from the database entity.
- Bind each `view-state` to the model, allowing binding only for the fields belonging to the current step.
- Distinguish data that should stay in `flowScope` from short-lived data in `requestScope`, `viewScope`, and other scopes.
- Place validation at the right moment, allowing backward navigation without being blocked by errors on the next step.
- Handle final confirmation, persistence failures, repeated submissions, and flow expiration.

Picture the registration flow like this:

```mermaid
flowchart LR
    A[Contact] -->|next: valid| B[Address]
    B -->|back| A
    B -->|next: valid| C[Confirm]
    C -->|back| B
    C -->|confirm| D[Save to system]
    D -->|success| E[Completed]
    A -->|cancel| F[Cancel]
    B -->|cancel| F
    C -->|cancel| F
```

The diagram describes **state**; the `RegistrationDraft` object below describes **data**. The two structures work together, but they should not be merged: the draft does not need a `currentPage` field to decide page transitions, because the flow itself already manages the current state.

## 2. Designing a Single Draft for the Entire Form

Instead of creating a `ContactForm` on step 1 and an `AddressForm` on step 2 and manually stitching data from the session, we use one parent object containing both sections:

```text
RegistrationDraft
├── contact: Contact
│   ├── fullName
│   └── email
└── address: Address
    ├── street
    ├── city
    └── postalCode
```

A simple JavaBean implementation:

```java
package com.example.registration;

import java.io.Serializable;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private Contact contact = new Contact();
    private Address address = new Address();

    public Contact getContact() { return contact; }
    public void setContact(Contact contact) { this.contact = contact; }

    public Address getAddress() { return address; }
    public void setAddress(Address address) { this.address = address; }

    public static class Contact implements Serializable {
        private static final long serialVersionUID = 1L;

        private String fullName;
        private String email;

        public String getFullName() { return fullName; }
        public void setFullName(String fullName) { this.fullName = fullName; }
        public String getEmail() { return email; }
        public void setEmail(String email) { this.email = email; }
    }

    public static class Address implements Serializable {
        private static final long serialVersionUID = 1L;

        private String street;
        private String city;
        private String postalCode;

        public String getStreet() { return street; }
        public void setStreet(String street) { this.street = street; }
        public String getCity() { return city; }
        public void setCity(String city) { this.city = city; }
        public String getPostalCode() { return postalCode; }
        public void setPostalCode(String postalCode) { this.postalCode = postalCode; }
    }
}
```

In this example, `Contact` and `Address` are pre-initialized. This matters when the binder receives a nested path such as `contact.email`: if `getContact()` returns `null`, binding can fail or depend on how the binder is configured to auto-create intermediate objects. A no-arg constructor with explicit getters and setters also makes JavaBean binding behavior predictable.

`Serializable` is useful when the environment stores execution snapshots or the session requires object serialization. It is not required for every JavaBean to be bound, but it is a practical choice to verify when deploying with distributed sessions or session recovery.

### How Does a Draft Differ from a Business Entity?

| `RegistrationDraft` in the flow | Business entity/record |
|---|---|
| May have incomplete data before the user finishes all steps | Saved only when integrity rules are satisfied |
| Serves binding, error display, and form editing | Serves persistence, querying, and data relationships |
| Exists temporarily within a single flow execution | Persists after the save transaction succeeds |
| Contains only fields the user is allowed to enter | May contain ID, approval status, created timestamp, owner |

Do not let clients bind directly onto an entity that has fields such as `id`, `status`, `approved`, or `ownerId`. At the final step, the service layer validates the draft and maps valid fields onto the entity; system-determined values must come from the server side.

## 3. Attaching the Model to View-States

The XML flow example below illustrates an SWF 2.x flow with three screens and one action-state that saves data. The view paths and service bean names are placeholders for the sample app; a real project must configure the view resolver, flow registry, and flow executor for Spring MVC.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Variable sharing the lifecycle of this flow. -->
    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="contact"
                view="registration/contact"
                model="registration">
        <binder>
            <binding property="contact.fullName" required="true"/>
            <binding property="contact.email" required="true"/>
        </binder>
        <transition on="next" to="address"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="address"
                view="registration/address"
                model="registration">
        <binder>
            <binding property="address.street" required="true"/>
            <binding property="address.city" required="true"/>
            <binding property="address.postalCode"/>
        </binder>
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review"
                view="registration/review"
                model="registration">
        <transition on="back" to="address"
                    bind="false" validate="false"/>
        <transition on="confirm" to="persist"
                    bind="false" validate="false"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="persist">
        <evaluate expression="registrationService.save(registration)"
                  result="flowScope.registrationId"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed" view="registration/completed"/>
    <end-state id="cancelled" view="registration/cancelled"/>
</flow>
```

`<var>` creates the `registration` object in flow scope. All three `view-state`s reference the **same object** via `model="registration"`; when step 1 binds `contact.email`, that value remains in the draft when step 2 or the confirmation step is displayed. Users returning to the contact step will see the value they entered earlier.

`<binder>` acts as a per-state binding allowlist. The address step only accepts the declared `address.*` paths; a request that injects a `contact.email` parameter when submitting the address step cannot use this step to alter the email. A binder list narrows the data accepted from requests, but it **does not replace** server-side authorization and business rule checks.

The `back` and `cancel` transitions set `bind="false" validate="false"`: because these are navigation actions, the application should not force users to complete missing fields just to go back or cancel. Conversely, the `next` transition keeps the `view-state`'s binding and validation behavior to process the entered fields before moving to the next step. In `review`, `confirm` does not re-bind any fields because this view only displays and confirms existing data; the service still needs to validate the entire draft before saving.

Note: an action-state follows the `success` event only when expression evaluation succeeds. If the service throws an exception, the exception **does not automatically** become an `error` event; a real flow must define how errors are handled, such as returning a strongly typed business result, using a flow exception handler, or transitioning to a controlled error state.

## 4. Submitting Forms and Receiving Events from Spring MVC Views

When integrating SWF with Spring MVC, views can still use familiar rendering and form-binding mechanisms. JSP example for the contact step:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="registration">
    <label>Full Name</label>
    <form:input path="contact.fullName" />
    <form:errors path="contact.fullName" cssClass="error" />

    <label>Email</label>
    <form:input path="contact.email" />
    <form:errors path="contact.email" cssClass="error" />

    <button type="submit" name="_eventId_next">Next</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

Here, `flowExecutionUrl` directs the POST to the active flow execution, while the button names `_eventId_next` or `_eventId_cancel` signal the corresponding event. The flow receives the event, performs binding/validation according to the transition, and decides the next view or state. The application must maintain CSRF protection appropriate to the Spring Security configuration and form rendering approach in use.

If you switch to Thymeleaf, tag syntax and URL expression resolution will differ, but the core idea stays the same: **submit to the current flow execution, pass the event, bind the right model**. You do not need a new controller endpoint for every step just to decide the next screen.

### Data Lifecycle When the User Clicks "Next"

1. The browser submits the current step's fields along with the `next` event to the flow execution.
2. SWF locates the current `view-state` and uses the binder to update the allowed fields on `registration`.
3. Type conversion or validation errors are recorded so the form can be re-rendered if needed; the transition proceeds only when conditions allow.
4. When valid, the flow changes state; the next view reads back the updated `registration` object.
5. At the confirmation step, the service performs final validation, creates the entity in a transaction, and returns a result so the flow can finish.

For example, entering email `lan@example.com` in the `contact` state and moving to `address` **does not create a new `RegistrationDraft`**. The system edits the same draft until the flow finishes, is cancelled, or expires.

## 5. Per-Step Validation and Cross-Flow Validation

Multi-step forms have two distinct validation layers:

| Validation layer | Examples | When executed |
|---|---|---|
| Current step constraints | Valid email format; non-empty full name; city required | When submitting `next` from the corresponding step |
| Cross-step and business constraints | Address eligible for delivery; email not already registered; user authorized | At the appropriate step and **re-checked before saving** |

In SWF, you can use the framework's model validation mechanism, a dedicated validator, or Bean Validation depending on the version and integration setup. For instance, using validation named after the `view-state`, the model can declare a validation method for the `contact` step:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.validation.ValidationContext;

// This method lives inside RegistrationDraft.
public void validateContact(ValidationContext context) {
    String email = contact.getEmail();
    if (email == null || !email.matches("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")) {
        context.getMessageContext().addMessage(
            new MessageBuilder()
                .error()
                .source("contact.email")
                .defaultText("Please enter a valid email address")
                .build()
        );
    }
}
```

This is an **illustration of a validation rule**, not a complete standard email validator. In a production system, use an appropriate validator or validation library and test against your exact SWF version. A state-based validator method must be recognized by SWF through the configured validation mechanism; merely defining an arbitrary method does not guarantee it will be invoked.

`required="true"` on a binder checks that the required field is bound in the request, but it is not enough to express rules like "must not be empty after trimming", "valid email format", or "valid postal code for the country". Those rules should be checked with dedicated validation and attach errors to the exact property path.

One especially important principle: **never assume data stays valid just because the user passed an earlier step**. Data can become invalid due to server-side changes, multiple open tabs, tampered requests, or changing business rules while the form is being filled out. `registrationService.save(...)` must re-verify business invariants and permissions before writing data.

## 6. Choosing the Scope for the Needed Lifecycle

Spring Web Flow provides multiple scopes to place data at the right lifetime. Not every object should be kept in a shared session:

| Scope | Effective lifetime | Suitable data |
|---|---|---|
| `requestScope` | A single flow-processing request | Immediate request parameters and processing results |
| `flashScope` | Short-lived data for the next transition/render | Post-action messages, temporary feedback |
| `viewScope` | While the current view-state remains active | Selection lists or temporary presentation data for one screen |
| `flowScope` | Within one flow execution; bound to the owning flow | `RegistrationDraft`, flow progress data |
| `conversationScope` | Within the conversation containing the flow and related subflows | Shared data that must survive across multiple linked flows |

A few common design decisions:

- Use `flowScope.registration` for the draft because it must travel from step 1 to step 3, even when the user navigates back.
- Use `viewScope` for data that only supports rendering a single view; once transitioning to another state, do not assume that data still exists.
- Use `flashScope` for short-lived messages, not as the primary storage for form data.
- Use `conversationScope` only when multiple flows/subflows truly need a shared piece of data. Overusing broad scopes increases the risk of collisions and retains data longer than necessary.

For example, in XML, `<var name="registration" .../>` creates a flow variable, while the statement:

```xml
<evaluate expression="registrationService.save(registration)"
          result="flowScope.registrationId"/>
```

places the saved result into `flowScope.registrationId` for use during the rest of the execution. Objects kept in scope are **temporary navigation state**, not a database transaction held open across multiple requests.

If a step uses a **subflow** to verify an address, explicitly define the inputs passed into the subflow and the outputs returned to the parent flow. Each flow can have its own `flowScope`; do not assume a parent flow's variables automatically appear in a child flow's `flowScope`. Explicit data passing makes subflows easier to reuse and test independently.

## 7. Designing Models for Real-World Forms

### 7.1. Structure Data Clearly, but Avoid Holding Too Much

Group fields by business area (`contact`, `address`, `paymentDetails`, ...) so per-step binders and validation stay meaningful. For dynamic lists, bound their size, validate indices, and control which fields may be bound. Do not put large JPA entity graphs, database connections, file streams, request/response objects, or unnecessary sensitive data into flow scope.

For file uploads, process the file at the upload step and store only a **temporary reference ID** or needed metadata in the draft; do not keep the full file contents in the session. Cleanup of temporary resources on cancellation or timeout must also be planned.

### 7.2. Handling Derived Data and System-Owned Fields

Suppose the form displays a 50,000 VND service fee on the final step. A user can modify values in the HTML or request. Therefore, the official price must be recalculated from trusted data in the service rather than taking the value directly from a hidden `totalPrice` field in the draft.

Similarly, `registrationId`, `verified`, `ownerId`, and `approvalStatus` should be set by the server. A per-step binder allowlist narrows the input surface, while the service remains responsible for final authorization and validity checks.

### 7.3. Distinguishing "Not Entered" from "Entered as Empty"

For optional fields, `null`, empty strings, and default values can carry different meanings. Standardize your normalization strategy (`trim`, converting empty strings to `null` where appropriate), validate after normalization, and avoid silently turning "unanswered" into a specific business choice. Pay special attention to checkboxes, enums, and dates/times because invalid input can trigger type-conversion errors right during binding.

### 7.4. Compatibility When Users Open Multiple Tabs

A user may open two flow executions in parallel. If the entire draft is stored under a fixed key in `HttpSession`, two tabs can easily overwrite each other. Attaching the draft to **each flow execution** provides better isolation; however, opening the same execution in two tabs can still run into stale snapshots or concurrent actions. The application needs a strategy to report stale data, redirect, or handle conflicts if that scenario is supported.

## 8. Saving Data and Recovering from Errors

Navigation flow and data-persistence transactions have two different lifecycles. Keeping a draft in `flowScope` across three screens **does not mean** holding a DB transaction open across three requests. Only at the `persist` step does the service validate data, map to an entity, and execute the required transaction.

A save service can follow this sequence:

```java
// Sketch of server-side logic; repository and entity types depend on the application.
@Transactional
public Long save(RegistrationDraft draft) {
    validateEntireDraft(draft);      // Final checks and business rules
    ensureCallerIsAuthorized();      // Based on authenticated identity

    Registration entity = new Registration();
    entity.setFullName(draft.getContact().getFullName());
    entity.setEmail(draft.getContact().getEmail());
    entity.setStreet(draft.getAddress().getStreet());
    entity.setCity(draft.getAddress().getCity());
    entity.setPostalCode(draft.getAddress().getPostalCode());

    return registrationRepository.save(entity).getId();
}
```

This is pseudo-code illustrating service responsibilities; bean registration, repositories, and imports depend on the specific application. To avoid creating duplicate records when users click confirm multiple times or resubmit requests, use an idempotency key, appropriate unique constraints, or detection of an already-completed operation. Do not assume that reaching an `end-state` automatically protects against duplicate requests.

Error scenarios to handle intentionally:

| Scenario | Expected behavior |
|---|---|
| Missing or invalid email when clicking `next` | Stay in `contact`, show error on `contact.email`, preserve valid values |
| Clicking `back` when address is incomplete | Return to `contact` without being blocked by `address` validation |
| Save fails because email already exists | Report business error, allow editing data and retrying along the designed error branch |
| Session or flow execution expires | Inform user the session expired, redirect to a safe starting point; do not promise draft recovery without a draft-persistence mechanism |
| Tampered request with disallowed fields | Binder does not update fields outside the allowlist; service still validates and checks authorization |
| Save succeeds but user clicks `confirm` again | Do not create a duplicate record; return the already-processed result per idempotency policy |

If business requirements demand **resuming hours later or from another device**, `flowScope` alone is usually insufficient. In that case, design server-side draft storage with an ID, access control, expiration, and a clear recovery policy, then reload the draft when starting a new flow.

## 9. Testing Model Behavior in the Flow

Do not test only the getters/setters of `RegistrationDraft`. The real value of the design shows up when binding, validation, and transitions coordinate properly as the user changes direction.

Minimum test scenarios:

1. **Happy path:** start the flow, submit valid `contact`, submit valid `address`, confirm; verify the service is called only at `confirm` and receives accurate data from both screens.
2. **Per-step validation:** submit an invalid email then fire `next`; remain in `contact`, record the expected error, and do not invoke the save service.
3. **Go back and edit:** complete address, fire `back`, change email, proceed; the draft retains the previous address and the new email.
4. **Over-posting protection:** at the `address` step, also send a `contact.email` parameter; the email in the draft is not updated outside the binder allowlist.
5. **Cancellation and expiration:** ensure no entity is created on cancel; once the execution is no longer valid, the app handles it explicitly instead of treating an old request as a new flow.
6. **Save error and resubmission:** simulate business errors, repeated requests, and two tabs to verify safe responses without creating duplicate data.

You can use SWF's flow testing suite (such as the flow execution test classes matching your project version) to start the flow, fire events, and assert the current state, while testing the service separately to verify transactions, business validation, and authorization checks. In hands-on practice, start with the three cases **success – step 1 error – go back and edit**, then expand to harder scenarios.

## 10. Pre-Deployment Checklist

- [ ] One clearly structured draft holds all data needed across steps.
- [ ] Each `view-state` specifies the right `model` and its binder allows only that step's fields.
- [ ] `next` triggers binding/validation; `back` and `cancel` do not force form completion.
- [ ] The draft lives in the right scope; temporary display data is not retained longer than needed.
- [ ] The server re-validates data, permissions, and business invariants before saving.
- [ ] Branches exist for persistence errors, timeouts, and duplicate confirmation submissions.
- [ ] Flow tests cover going back, updating the draft, and blocking unintended binding.

**Takeaway:** A good multi-step form has **one consistent temporary data source**, while **each step owns only the fields it is permitted to edit**. Spring Web Flow manages states and transitions; the model holds the draft; the binder and validation control input; and the service is responsible for creating the business data at the end of the journey.
