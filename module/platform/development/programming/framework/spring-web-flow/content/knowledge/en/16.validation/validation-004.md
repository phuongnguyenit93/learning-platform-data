# Validation Hints and Step-by-Step Validation Groups in Spring Web Flow

In a multi-screen registration form, the user enters an email on step one, a shipping address on step two, and accepts terms on the final step. If **all** registration fields are validated on step one, the system reports errors for an address that has not even been requested yet. Conversely, if each step only validates its own fields and skips a final full check, stale or tampered data can slip into the save operation.

**Spring Web Flow (SWF)** helps solve this with **validation hints** combined with **Bean Validation groups**: declaring which rule set runs at each `view-state` or `transition`. This ties state/event/transition navigation logic directly to validation at the right time; drafts can live in `flowScope`, bind partially per screen, integrate with Spring MVC to render errors, and be revalidated by the service at persistence time.

This lesson belongs to the **Data Validation** chapter and focuses on `validation-hints` syntax, defining groups, differences between view-level and transition-level hints, relationships with `bind`/`validate`, common pitfalls, testing, and a complete wizard example.

## 1. Why split validation into groups?

Consider a delivery registration wizard:

1. `enterContact`: enter full name and email.
2. `enterAddress`: enter shipping address.
3. `review`: review details, check terms agreement, and confirm.
4. `submit`: service checks permissions, validity, and persists the registration.

One `RegistrationDraft` object holds all fields. On step one, however, only two fields have been filled by the user; checking the address and terms then would fail **too early**.

| Step | Newly entered data | Group(s) to run | Expected outcome |
|---|---|---|---|
| `enterContact` → Next | `fullName`, `email` | `Contact` and general rules | If name/email is invalid, stay on the contact step |
| `enterAddress` → Next | `shippingAddress` | `Address`, plus recheck `Contact` if desired | If address is missing, stay on the address step |
| `review` → Confirm | `acceptedTerms` | `Contact`, `Address`, `Confirm`, and general rules | Block confirmation if any part fails |
| `enterAddress` → Back | Address does not need to be complete | Skip validation | Allow returning to edit email |
| Any view with Cancel button | Valid form not required | Skip binding/validation | End flow without saving |

Two key ideas apply:

- **Grouping** decides which constraints run at a given moment.
- **Full validation before saving** is an extra line of defense; per-step groups do not replace service-side business checks.

## 2. How do validation hints work?

In Spring Web Flow versions supporting partial Bean Validation (since **2.4**), the `validation-hints` attribute can be declared on a `view-state` or `transition`:

~~~xml
<view-state id="enterContact"
            model="registration"
            validation-hints="'default,Contact'">
    <transition on="next" to="enterAddress" />
</view-state>
~~~

When the user triggers the `next` event, SWF binds inputs into the `registration` model and then runs configured model validation with the corresponding hints. If the validator produces errors, the flow normally stays on the current view and re-renders the screen with messages.

`validation-hints` is **an expression**, not the name of a Java annotation. In the example:

- The outer XML attribute string is enclosed in `"..."`.
- The inner expression `'default,Contact'` evaluates to a string of two comma-separated hints.
- The default `BeanValidationHintResolver` resolves these hints into **Java classes representing groups**.
- The hint `default` has a special meaning: Bean Validation's `Default` group; `Contact` is an application-defined group.

### 2.1. What does ValidationHintResolver do?

The flow works as follows:

~~~mermaid
flowchart LR
    A["Form POST + event next"] --> B["SWF binds data into model"]
    B --> C["Read validation-hints on transition or view-state"]
    C --> D["ValidationHintResolver"]
    D --> E["Bean Validation with resolved groups"]
    E --> F{"Any errors?"}
    F -->|"Yes"| G["Re-render view + messages"]
    F -->|"No"| H["Proceed along transition"]
~~~

The default `BeanValidationHintResolver` can locate group names matching **nested types inside the model** (or superclass), or accept fully qualified class names. For example, if the model has nested interfaces `Contact` and `Address`, you can use hints `'Contact'` and `'Address'`. If a group name cannot be resolved, a flow execution error may occur; **that is not a user input error**.

| Hint | Meaning | Notes |
|---|---|---|
| `'Contact'` | Group class `RegistrationDraft.Contact` | Short name resolved inside the model |
| `'Address'` | Group class `RegistrationDraft.Address` | Runs constraints declared for this group |
| `'Confirm'` | Group class `RegistrationDraft.Confirm` | Applied at the final acceptance step |
| `'default'` | Bean Validation `Default` group | Constraints without `groups` belong here by default |
| `'default,Contact,Address,Confirm'` | Validates all four groups | Commonly used before an important action |

If a group is declared in another class, use its fully qualified class name instead of relying on nested-type resolution. In applications upgrading from `javax.validation` to `jakarta.validation`, choose compatible versions of Spring Web Flow, Spring Framework, the Bean Validation provider, and the Servlet API; never mix the two annotation/library ecosystems unchecked.

### 2.2. Do not confuse a hint with an event

`next` is an **event ID** matching `<transition on="next">`. `Contact` is a **validation group** passed by SWF to the validator. They serve different purposes.

There is no requirement that event IDs match group names; a `proceed` event can trigger hints `'default,Contact,Address'`. Conversely, a view can have `next`, `back`, and `cancel`, each with a different binding/validation policy.

## 3. Declaring a model with Bean Validation groups

This example uses Bean Validation with standard annotations in `javax.validation.constraints`, matching a Java EE–based Spring Web Flow 2.x setup. Jakarta EE–compatible projects use `jakarta.validation.constraints` and the corresponding SWF libraries.

~~~java
package com.example.registration;

import java.io.Serializable;
import javax.validation.constraints.AssertTrue;
import javax.validation.constraints.NotNull;
import javax.validation.constraints.Pattern;
import javax.validation.constraints.Size;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    // Marker interfaces for individual validation groups.
    public interface Contact {}
    public interface Address {}
    public interface Confirm {}

    @NotNull(groups = Contact.class)
    @Size(min = 3, max = 80, groups = Contact.class)
    private String fullName;

    @NotNull(groups = Contact.class)
    @Size(min = 5, max = 120, groups = Contact.class)
    @Pattern(regexp = ".+@.+\\..+")
    private String email;

    @NotNull(groups = Address.class)
    @Size(min = 10, max = 200, groups = Address.class)
    private String shippingAddress;

    @AssertTrue(groups = Confirm.class)
    private boolean acceptedTerms;

    public RegistrationDraft() {}

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) {
        this.email = email;
    }

    public String getShippingAddress() { return shippingAddress; }
    public void setShippingAddress(String shippingAddress) {
        this.shippingAddress = shippingAddress;
    }

    public boolean isAcceptedTerms() { return acceptedTerms; }
    public void setAcceptedTerms(boolean acceptedTerms) {
        this.acceptedTerms = acceptedTerms;
    }
}
~~~

This is an illustrative DTO with getters/setters so Spring Form binding can access its properties. The `@Pattern` email constraint is a **simple format check for this lesson**; in a real system, email rules should match product requirements and may require ownership verification via a separate flow.

**Easy-to-miss detail:** `@Pattern` above does not declare `groups`, so it belongs to **`Default`**. If `enterContact` uses only `validation-hints="'Contact'"`, that `@Pattern` constraint will not run. That is why the example uses `'default,Contact'` to execute both default and Contact constraints.

### 3.1. Groups do not automatically inherit all constraints

When validating with the `Address` group, constraints belonging only to `Contact` normally do **not** run. That is the whole purpose of partial validation.

Example:

| Field | Constraint | Group |
|---|---|---|
| `fullName` | `@NotNull`, `@Size` | `Contact` |
| `email` | `@NotNull`, `@Size` | `Contact` |
| `email` | `@Pattern` | `Default` |
| `shippingAddress` | `@NotNull`, `@Size` | `Address` |
| `acceptedTerms` | `@AssertTrue` | `Confirm` |

If a constraint must run in multiple groups, declare `groups = {Contact.class, Address.class}` or select multiple groups during validation. Avoid putting every constraint into every group, as that recreates the too-early validation problem.

### 3.2. Groups and full-model validation

Group-based checks let you reuse **the same `RegistrationDraft` model** across multiple states while validating only what applies at each point. Upon reaching the save step, the service should still validate all required parts and enforce database, user-permission, session-state, and transaction rules.

Bean Validation groups do not automatically make client data trustworthy; fields like `approved`, `price`, or `ownerId` should not be bound from requests merely because they have valid annotations.

## 4. Configuring Bean Validation for Spring Web Flow

For SWF to apply Bean Validation to models, the application needs an appropriate validator, such as `LocalValidatorFactoryBean` in SWF 2.4/2.5–style XML configuration:

~~~xml
<!-- Snippet inside a Spring application context with the webflow namespace. -->
<bean id="validator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean" />

<webflow:flow-builder-services id="flowBuilderServices"
                               validator="validator" />

<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location id="registration"
                           path="/WEB-INF/flows/registration/registration-flow.xml" />
</webflow:flow-registry>
~~~

This is a **condensed configuration snippet**; a working setup requires `beans` and `webflow-config` namespaces/XSDs, a Bean Validation provider dependency, and appropriate FlowExecutor/MVC configuration. Declaring a validator for Spring MVC controllers does not guarantee every SWF version uses the same instance unless `flow-builder-services` is wired properly.

When a custom hint-resolution convention is needed, supported versions allow configuring `validation-hint-resolver`:

~~~xml
<webflow:flow-builder-services
    id="flowBuilderServices"
    validator="validator"
    validation-hint-resolver="myValidationHintResolver" />
~~~

The snippet above is an **alternative configuration** replacing the previous `flowBuilderServices` bean, not a duplicate bean with the same ID. `myValidationHintResolver` must implement `ValidationHintResolver`; typical applications do not need customization when groups are clearly declared and recognized by the default resolver.

## 5. Flow XML: per-screen and per-transition validation

The sample flow has three views and an action to save the registration:

~~~mermaid
flowchart TD
    A["enterContact: email, fullName"] -->|"next + Contact/Default OK"| B["enterAddress: address"]
    A -->|"Contact error"| A
    A -->|"cancel"| X(["cancelled"])
    B -->|"next + Contact/Address/Default OK"| C["review: terms"]
    B -->|"Address error"| B
    B -->|"back"| A
    B -->|"cancel"| X
    C -->|"confirm + all groups OK"| D["submit: service saves"]
    C -->|"Confirm error"| C
    C -->|"back"| B
    C -->|"cancel"| X
    D -->|"success"| E(["completed"])
    D -->|"invalid"| A
    D -->|"failure"| F["submitError"]
~~~

Full illustrative flow XML:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <var name="registration"
         class="com.example.registration.RegistrationDraft" />

    <!-- Step 1: validate Default + Contact. -->
    <view-state id="enterContact"
                view="registration/contact"
                model="registration"
                validation-hints="'default,Contact'">
        <binder>
            <binding property="fullName" />
            <binding property="email" />
        </binder>
        <transition on="next" to="enterAddress"
                    bind="true" validate="true" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <!-- Step 2: default to validating Default + Address. -->
    <view-state id="enterAddress"
                view="registration/address"
                model="registration"
                validation-hints="'default,Address'">
        <binder>
            <binding property="shippingAddress" />
        </binder>
        <!-- Override hints on transition to review:
             revalidate previous steps as well. -->
        <transition on="next" to="review"
                    validation-hints="'default,Contact,Address'"
                    bind="true" validate="true" />
        <transition on="back" to="enterContact"
                    bind="false" validate="false" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <!-- Final step: bind only the terms checkbox. -->
    <view-state id="review"
                view="registration/review"
                model="registration"
                validation-hints="'default,Confirm'">
        <binder>
            <binding property="acceptedTerms" />
        </binder>
        <transition on="confirm" to="submit"
                    validation-hints="'default,Contact,Address,Confirm'"
                    bind="true" validate="true" />
        <transition on="back" to="enterAddress"
                    bind="false" validate="false" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <!-- Service is responsible for business checks and persistence. -->
    <action-state id="submit">
        <evaluate expression="registrationService.submit(flowScope.registration)" />
        <transition on="success" to="completed" />
        <transition on="invalid" to="enterContact" />
        <transition on="failure" to="submitError" />
    </action-state>

    <view-state id="submitError" view="registration/submit-error">
        <transition on="back" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" view="registration/completed" />
    <end-state id="cancelled" />
</flow>
~~~

The views, DTO classes, Spring beans, validators, and schemas must be provided by the real application. `registrationService.submit(...)` in this example assumes a return outcome mapped to `success`, `invalid`, or `failure`; exceptions thrown by the service **do not automatically** turn into `failure`.

### 5.1. Hint on view-state vs. hint on transition: which takes precedence?

In SWF versions supporting this feature, when a transition specifies its own `validation-hints`, those hints are used for that transition; if the transition has no hints, validation uses the hints on the corresponding `view-state`.

That is why in `enterAddress`:

- The `view-state` declares `'default,Address'`.
- The `next` transition declares `'default,Contact,Address'` to **revalidate** the contact fields before moving to review.
- The `back` transition uses `validate="false"` so validation does not block going back.

Similarly, in `review`, the default hint is only `'default,Confirm'`, whereas the `confirm` transition explicitly uses `'default,Contact,Address,Confirm'`.

**Note:** overriding does **not** automatically **append** transition groups to view groups. Always list every group that must run on the transition; omitting `Contact` in the final step's string can skip constraints belonging only to `Contact`.

### 5.2. Why restrict binding per view?

`<binder>` restricts updates to the properties matching the current view. The review screen can only bind `acceptedTerms` from the request; it is not allowed to alter `email` or `shippingAddress` directly during the confirmation POST.

Without restricting binding, a client could submit altered "already reviewed" fields in the `confirm` request to bypass review. Validation hints do not replace a **binding allowlist**, and neither replaces service-side authorization checks.

### 5.3. Where do validation errors appear?

If a constraint in the selected group detects an error, SWF adds messages to the message/binding context and re-renders the current `view-state`. In JSP using Spring Form tags, errors can be displayed:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="registration">
    <form:label path="email">Email</form:label>
    <form:input path="email" />
    <form:errors path="email" cssClass="error" />
    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel" formnovalidate>Cancel</button>
</form:form>
~~~

This form snippet is for `enterContact`; `enterAddress` and `review` must render their own corresponding fields. `${flowExecutionUrl}` in a real JSP evaluates the `flowExecutionUrl` expression supplied by SWF. Use the actual execution URL and a valid CSRF token according to your Spring Security configuration.

The `review` page must also render errors from the `Confirm` group. Condensed JSP example:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<h2>Review registration</h2>
<p>Full name: <c:out value="${registration.fullName}" /></p>
<p>Email: <c:out value="${registration.email}" /></p>
<p>Address: <c:out value="${registration.shippingAddress}" /></p>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="registration">
    <label for="acceptedTerms">I agree to the terms</label>
    <form:checkbox path="acceptedTerms" id="acceptedTerms" />
    <form:errors path="acceptedTerms" cssClass="error" />

    <button type="submit" name="_eventId_confirm">Confirm</button>
    <button type="submit" name="_eventId_back" formnovalidate>Back</button>
    <button type="submit" name="_eventId_cancel" formnovalidate>Cancel</button>
</form:form>
~~~

The EL expressions read the `registration` object already in `flowScope`; `<c:out>` escapes displayed output. The `review` binder only allows updating `acceptedTerms`, so even if a client injects other fields into the POST, they cannot be modified under the declared binding rules. For real POSTs, include a CSRF token when required by Spring Security.

## 6. Separating bind, validate, and validation-hints

These three settings have distinct responsibilities:

| Attribute | Question answered | Example |
|---|---|---|
| `bind` | Should request data be extracted and applied to the model? | `bind="false"` for Cancel |
| `validate` | Should model validation run for this event? | `validate="false"` for Back |
| `validation-hints` | If validation runs, which groups/hints apply? | `validation-hints="'Address'"` |

### 6.1. Back and Cancel must work even when the form is invalid

Recommended pattern:

~~~xml
<transition on="back" to="enterContact"
            bind="false" validate="false" />
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
~~~

`bind="false"` skips updating the model from the submitted request. `validate="false"` skips model validation for that event. Do not equate the two attributes: setting only `validate="false"` allows binding **to still execute**; half-entered data could overwrite the draft before the user goes back.

In some UIs, product requirements call for **saving partial data when going back**; in that case you can keep binding enabled while turning off validation if appropriate and well tested. For Cancel, disabling both binding and validation is the clearest choice.

### 6.2. Setting hints alone does not enable validation

If you write:

~~~xml
<transition on="cancel" to="cancelled"
            validation-hints="'Contact,Address'"
            validate="false" />
~~~

specifying hints does not cause SWF to ignore `validate="false"`; a cancel transition still skips validation. Avoid placing hints on events that do not validate, as it misleads readers.

### 6.3. Binding errors differ from constraint errors

Even without running the `Address` Bean Validation group, a request can still fail **type conversion** during binding (for example, submitting text into a numeric field). Therefore:

- Group validation determines which constraints run **after binding**.
- Binding/conversion has its own error-reporting mechanism.
- To ignore all invalid form fields on cancel, you generally need `bind="false"`, not just `validate="false"`.

## 7. Combining group validation with programmatic validators

Bean Validation annotations work well for structural constraints: required fields, lengths, patterns, agreement checkboxes. Rules involving multiple fields, external services, or business policies often require a Java validator or service.

In SWF, one organization pattern is defining a validator bean named after the model—for a model named `registration`, the bean can be `registrationValidator`. The validator has state-named methods:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;
import org.springframework.stereotype.Component;

@Component("registrationValidator")
public class RegistrationValidator {

    public void validateEnterAddress(
            RegistrationDraft registration,
            ValidationContext context) {

        String address = registration.getShippingAddress();
        if (address != null && address.trim().length() < 10) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .source("shippingAddress")
                    .defaultText("Address must contain at least 10 meaningful characters.")
                    .build());
        }
    }
}
~~~

SWF can call `validateEnterAddress(...)` by convention when `view-state` `enterAddress` handles a validated event. This example adds a rule for **trimming and meaningful length**, unlike raw character counting with `@Size`. The bean must be picked up by Spring component scanning or registered explicitly.

`ValidationContext` provides `getMessageContext()` to add messages, along with details such as the triggering user event (`getUserEvent()`) and principal. **Do not use a hypothetical `ValidationContext.getValidationHints()` API**: in standard SWF APIs, resolving hints belongs to the validation helper/resolver mechanism, while `ValidationContext` provides the message context and user event.

### 7.1. Annotation groups and convention validators can run together

If an application configures both Bean Validation and a convention-based validator, both can run together. This is useful, but avoid duplicate checks:

| Check type | Recommended placement |
|---|---|
| Simple email format | Bean Validation constraint, `Default` group |
| Valid lengths for name and address | Bean Validation `Contact`/`Address` groups |
| Address has content after trimming | Dedicated validator for the address step |
| Promo code is still valid | Controlled service or action |
| User is authorized to register | Service with trusted principal details |
| Order/registration state unchanged | Service at write time |

If a convention-based validator defines a default `validate(...)` method, SWF may invoke it in addition to state-specific methods. Know exactly which checks run at each step to avoid duplicate error messages or checking fields not yet entered.

### 7.2. Field errors vs. model-wide errors

Messages from Bean Validation or custom validators should specify the field so the view displays them beside the right input. For errors not tied to a single property, create a general error message. Never expose infrastructure errors or stack traces directly to users; log root causes as needed and show a recoverable message.

## 8. End-of-flow strategy: revalidate before saving

Even after `enterContact` and `enterAddress` pass validation, `review` should still revalidate all required groups.

Reasons:

- Data may have changed via actions, subflows, or backward navigation.
- Users may submit requests out of order, replay old snapshots, or alter payloads.
- Database/permission rules may change between entry and confirmation.
- New constraints may have been added to a step not fully re-covered after config edits.

In the example, `transition on="confirm"` applies `'default,Contact,Address,Confirm'`. Even so, `registrationService.submit(...)` must still verify conditions meaningful to the real transaction: ownership, permissions, duplicate email, quantity limits, system state, and idempotency.

**Do not** use a Bean Validation group like `Confirm` to grant permissions or prove prices, inventory, or policies are guaranteed. Those are business checks that may need to re-run inside a transaction.

## 9. Common mistakes

| Symptom | Possible cause | How to fix |
|---|---|---|
| Contact step complains about missing address | Running all constraints on the first step | Select the appropriate `Contact`/`Default` groups |
| Invalid email format passes Contact | `@Pattern` is in `Default`, hint lacks `default` | Use `'default,Contact'` or regroup |
| Address step does not run `Address` group | Typo in `validation-hints` or resolver cannot find class | Check nested class name, expression, and config |
| Next checks only Address and forgets Contact | Hint on transition overrode view hint | List all groups to run on the transition |
| Cancel blocked by missing fields | Set hints without disabling binding/validation | Use `bind="false" validate="false"` |
| Back saves partial input into draft | `validate="false"` while binding still runs | Consider `bind="false"` |
| Conversion error occurs even with validation groups off | Binding is still running | Distinguish `bind` from `validate` |
| Confirm group does not run on Confirm click | Transition chose wrong hint or no model to validate | Verify view has `model`, binder, and valid hints |
| Hints throw exception at runtime | Group class cannot be resolved | Use fully qualified name, configure resolver if needed |
| Error rendered on wrong field | Wrong `MessageBuilder.source(...)` property | Match field names in model and view |
| Same error appears twice | Annotation and custom validator both check it | Separate responsibilities cleanly |
| Confirm submitted with forged payload | Binder/properties not restricted | Bind only the view's fields; service revalidates |

## 10. Testing group and transition coverage

Do not test only a single valid submission. Build test cases that clearly show **which group runs at which state**.

| Test case | Data / event | Expected outcome |
|---|---|---|
| Valid Contact, empty Address | `next` at `enterContact` | Moves to `enterAddress`; no Address errors yet |
| Contact missing email | `next` at `enterContact` | Stays at Contact with Contact error |
| Email fails pattern | `next` at `enterContact` | Stays at Contact via `Default` hint |
| Address shorter than 10 characters | `next` at `enterAddress` | Stays at Address |
| Contact tampered invalid before Next at Address | `next` at `enterAddress` | Blocked because transition revalidates Contact |
| Incomplete address, click Back | `back` at `enterAddress` | Goes to Contact without requiring valid Address |
| Invalid form data, click Cancel | `cancel` at input view | Flow ends without calling submit service |
| Review without checking terms | `confirm` at `review` | Stays at Review, Confirm error |
| Fully valid Review | `confirm` at `review` | Proceeds to submit action |
| Submit service rejects on business rule | Service returns `invalid` | Returns to view per policy, does not persist |
| Hint names nonexistent group | Configured `'NoSuchGroup'` | Configuration error caught in integration test |
| Two independent flow executions | Open wizard in two tabs with two executions | Models/validation do not overwrite each other |

Tests should combine three layers:

**Bean Validation unit tests:** use `Validator.validate(draft, Group.class)` to prove `Contact` constraints do not trigger `Address` checks; run `Default.class` alongside when needed.

**Flow tests:** start the flow, send `next`/`back`/`cancel` events, inspect state and `MessageContext`. Explicitly test `validation-hints` on transitions, not just on `view-state`.

**MVC integration tests:** use an application context with full SWF + Spring MVC + validator; use real execution URLs and session cookies across POSTs, verifying error pages and back-navigation behavior. `MockMvcBuilders.standaloneSetup(controller)` does not create a `FlowExecutor`.

### 10.1. Standalone group unit test example

The code below illustrates JUnit + `javax.validation.Validator`. The validator must be initialized with an appropriate Bean Validation provider:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import javax.validation.Validation;
import javax.validation.Validator;
import org.junit.jupiter.api.Test;

class RegistrationDraftValidationTest {

    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void contactGroupDoesNotRequireAddressYet() {
        RegistrationDraft draft = new RegistrationDraft();
        draft.setFullName("Nguyen An");
        draft.setEmail("an@example.org");
        // shippingAddress is still null; acceptedTerms defaults to false.

        assertTrue(validator.validate(
            draft,
            javax.validation.groups.Default.class,
            RegistrationDraft.Contact.class
        ).isEmpty());

        assertTrue(validator.validate(
            draft, RegistrationDraft.Address.class
        ).stream().anyMatch(v ->
            v.getPropertyPath().toString().equals("shippingAddress")
        ));
    }
}
~~~

In real projects, close `ValidatorFactory` according to the test resource lifecycle and add assertions for each constraint. The goal of this snippet is to illustrate **group selection**, not to claim a standalone unit test replaces XML syntax or flow runtime testing.

## 11. Practice exercise

Design a "conference registration" flow with three screens: `participantDetails` (full name/email), `sessionSelection` (choose sessions), and `reviewRegistration` (review and accept policies). Share data in `flowScope.registrationDraft`.

Requirements:

1. Create marker interfaces `Participant`, `Session`, and `Consent`; declare Bean Validation constraints for each group.
2. Configure `LocalValidatorFactoryBean` in `flowBuilderServices`.
3. On the participant view, use `validation-hints="'default,Participant'"`.
4. On the session view, use the `Session` group; the Next transition revalidates `Participant` + `Session`.
5. On the review view, allow binding only the consent checkbox; the Confirm transition revalidates all groups.
6. Back and Cancel skip validation; Cancel must not update the model with partially entered data.
7. Add a state-specific custom validator to check a multi-field condition and report errors via `MessageContext`.
8. Write a test table with at least 8 cases, covering premature group checks, misspelled hint names, missing data, Cancel, Confirm, and service rejection on save.

**Completion criteria:** you can explain which **group** a constraint belongs to, why it does or does not run at a specific **state/transition**, the difference between `bind`, `validate`, and `validation-hints`, how errors reach the view, and why the service must still revalidate data before persisting. When groups are designed well, the wizard validates just enough at each step without missing critical checks at confirmation.

## References

- Spring Web Flow 2.5, *Rendering views* — sections **JSR-303 Bean Validation**, **Partial Validation**, **ValidationContext**, and **Suppressing validation**: https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/views.html
- Spring Web Flow API — `ValidationHintResolver` and `BeanValidationHintResolver`: https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/validation/ValidationHintResolver.html

*Compatibility note:* Syntax and API packages depend on Spring Web Flow and Bean Validation versions. Examples follow SWF 2.4/2.5 style with `javax.validation`; for newer versions supporting `jakarta.validation`, verify actual APIs and dependencies rather than only changing import strings.
