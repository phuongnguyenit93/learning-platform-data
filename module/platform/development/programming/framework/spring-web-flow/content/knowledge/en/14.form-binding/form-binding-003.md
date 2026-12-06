# Binder and the Allowed Property List in Spring Web Flow

A multi-step form may hold dozens of properties: contact name, email, shipping address, service choices, and notes. Yet the Java object serving as the model sometimes also contains internal fields like `accountId`, `role`, `approved`, `price`, or a data version. If the application automatically copies every HTTP parameter onto the model, a user could send extra properties absent from the UI and alter data unintentionally. Spring Web Flow provides a **binder** to explicitly declare which properties of a `view-state` are allowed to receive request data.

In this **Form Binding** chapter of `SPRING_WEB_FLOW`, we focus on **`<binder>`** and **`<binding>`**, and how they coordinate with `model`, events, transitions, validation, and scopes across a multi-step journey. This is a key layer of input control; authorization checks and business rules must still be enforced in services.

After this lesson, you will be able to:

- Explain **data binding** and why an allowlist of bindable properties is necessary.
- Configure `<binder>` inside `<view-state>` and declare specific `<binding property="...">` entries.
- Distinguish binding's `required` from validation like `@NotBlank`, `@Email`, and business rules.
- Design a DTO/form model independent of persisted entities, including nested properties.
- Choose `bind="false"` or `validate="false"` for Cancel/Back events when appropriate.
- Test requests containing unauthorized extra fields, type errors, invalid forms, and behavior across multiple states.

## 1. Where Does the Binder Sit in Form Processing?

In Web Flow, a `view-state` typically declares `model` as the target object receiving user-submitted data. For example:

```xml
<view-state id="editProfile" view="profile/edit" model="profileForm">
    <transition on="next" to="review" />
</view-state>
```

When a request carrying the `next` event arrives for an execution currently in `editProfile`, Web Flow can perform **binding**: reading values from the request, locating properties on `profileForm`, converting types, and writing valid values into the model. Configured validation/transition logic then determines whether to leave the state or redisplay errors.

Without restricting bindable properties, a field absent from the HTML can still be submitted via an HTTP client. The browser is just a client; "hiding an input" or "not rendering an edit button" does not guarantee the client will not append parameters.

```mermaid
flowchart TD
    A["POST flowExecutionUrl + event + form fields"] --> B["Restore flow execution"]
    B --> C["Identify view-state and model"]
    C --> D["Binder: allow only declared fields"]
    D --> E["Convert types / write to model"]
    E --> F["Validation"]
    F --> G{"Data valid?"}
    G -->|Yes| H["Take transition to next state"]
    G -->|No| I["Stay in view-state, display errors"]
    H --> J["Service verifies permissions and rules when saving"]
```

The diagram shows the **typical submit path** from a `view-state` with a model. Specific binding/validation policies can be adjusted on transitions; not every event must bind—for example, Cancel can use `bind="false"`.

## 2. `<binder>` and `<binding>`: The Allowlist

How to restrict fields directly in flow XML:

```xml
<view-state id="editProfile"
            view="profile/edit"
            model="profileForm">
    <binder>
        <binding property="displayName" required="true" />
        <binding property="contactEmail" required="true" />
        <binding property="address.city" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

| Component | Meaning |
| --- | --- |
| `model="profileForm"` | Selects the form object as the binding target in this view-state |
| `<binder>` | Defines the bindings allowed in this state |
| `<binding property="displayName" />` | Allows the request to set `profileForm.displayName` |
| `<binding property="contactEmail" />` | Allows the request to set `profileForm.contactEmail` |
| `<binding property="address.city" />` | Allows setting a nested property when the path and intermediate object are valid |
| `required="true"` | Marks the binding as required during bind; does not replace value validation |

When using a binder with an explicit list, fields **not on the list** are not written to the model by this view-state's binder. For example, a request containing `role=ADMIN` or `enabled=true` will not automatically bind those properties through this configuration.

**Safety rule:** list the exact fields permitted for input rather than iterating over all request parameters and copying them via reflection or auto-mapping. When product requirements change, update the allowlist intentionally alongside the UI and tests.

### Is Required Binding the Same as `@NotBlank`?

No. A `<binding>`'s `required` attribute focuses on **the property's participation in the binding operation**. It does not prove a string has meaningful content, a number falls within range, or an email address is well-formed. Those checks belong to validators and services:

| Control | Question to answer | Example |
| --- | --- | --- |
| Binder allowlist | Is the client allowed to submit this field? | Accept only `displayName`, `contactEmail`, `address.city` |
| Binding `required` | Must this field be supplied in this bind pass? | `contactEmail` must have data to bind |
| Type conversion | Can the HTTP string convert to the property's type? | `age=abc` cannot convert to `Integer` |
| Form validation | Does the value satisfy format/constraints? | Valid email, non-empty name |
| Service/domain validation | Is the user authorized and is data business-valid? | Can edit only their own profile; cannot escalate privileges |

Depending on version and binding setup, missing required fields or conversion errors are surfaced via appropriate messages/binding errors. Do not build security solely on view error messages: services must still validate inputs at write boundaries.

## 3. Practical Example: Contact Information Edit Wizard

Suppose a user navigates to `/profile/edit?accountId=42`, updates their name, email, and city, reviews them, and then clicks Save. The application must retain data across states without letting the client modify `accountId`, `role`, or `emailVerified`.

### 3.1. Create a Separate Form Model

```java
package com.example.profile;

import java.io.Serializable;

public class ProfileEditForm implements Serializable {
    private String displayName;
    private String contactEmail;
    private AddressForm address = new AddressForm();

    // Server-managed fields; the binder must never modify these.
    private Long loadedVersion;
    private boolean emailVerified;

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { this.displayName = value; }

    public String getContactEmail() { return contactEmail; }
    public void setContactEmail(String value) { this.contactEmail = value; }

    public AddressForm getAddress() { return address; }
    public void setAddress(AddressForm value) { this.address = value; }

    public Long getLoadedVersion() { return loadedVersion; }
    public void setLoadedVersion(Long value) { this.loadedVersion = value; }

    public boolean isEmailVerified() { return emailVerified; }
    public void setEmailVerified(boolean value) { this.emailVerified = value; }

    public static class AddressForm implements Serializable {
        private String city;

        public String getCity() { return city; }
        public void setCity(String value) { this.city = value; }
    }
}
```

In a real application, the model should only hold data needed for the journey; sensitive fields like `emailVerified` can be omitted from the form object entirely to shrink the attack surface. Here, server-managed fields are kept in the example to illustrate why the binder **must not** be permitted to write them.

For the nested path `address.city`, `getAddress()` must return a valid object. The example initializes `AddressForm` directly in the class so binding does not depend on a `null` reference. When a model has lists or dynamic structures, bound indices, sizes, and valid entries; never open an unbounded binder over a large object graph.

### 3.2. Flow XML with an Explicit Allowlist

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="accountId" type="java.lang.Long" required="true" />

    <on-start>
        <evaluate expression="profileService.loadEditableForm(accountId)"
                  result="flowScope.profileForm" />
    </on-start>

    <view-state id="edit" view="profile/edit" model="profileForm">
        <binder>
            <binding property="displayName" required="true" />
            <binding property="contactEmail" required="true" />
            <binding property="address.city" />
        </binder>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="profile/review">
        <transition on="back" to="edit" />
        <transition on="save" to="persist" />
    </view-state>

    <action-state id="persist">
        <evaluate expression="profileService.saveChanges(accountId, profileForm)" />
        <transition on="success" to="saved" />
        <transition on="conflict" to="review" />
    </action-state>

    <end-state id="saved" view="profile/saved" />
    <end-state id="cancelled" view="profile/cancelled" />
</flow>
```

`profileService` is an application-authored bean. In this example, `loadEditableForm` checks permissions and returns `ProfileEditForm`, while `saveChanges` returns an appropriate outcome such as `"success"`/`"conflict"` if expected business errors are handled via transitions. Security exceptions or system errors must be handled explicitly; never assume an exception automatically becomes a `conflict` event.

**Why isn't `accountId` in the binder?** `accountId` is an input determined when launching the flow, used to look up the business object in the service. The `edit` screen's form is only authorized to modify the fields the user is permitted to edit. Even if a client sends `accountId=999` in a POST, the persistence action must use the authenticated context and re-verify authorization in the service.

### 3.3. JSP Submitting Form and Events to the Active Execution

Example view using Spring form tags (ensure the `form` taglib is declared in the JSP):

```jsp
<form:form method="post" modelAttribute="profileForm"
           action="${flowExecutionUrl}">
    <label for="displayName">Display Name</label>
    <form:input path="displayName" id="displayName" />
    <form:errors path="displayName" />

    <label for="contactEmail">Contact Email</label>
    <form:input path="contactEmail" id="contactEmail" />
    <form:errors path="contactEmail" />

    <label for="city">City</label>
    <form:input path="address.city" id="city" />
    <form:errors path="address.city" />

    <button type="submit" name="_eventId_next" value="1">
        Review
    </button>
    <button type="submit" name="_eventId_cancel" value="1">
        Cancel
    </button>
</form:form>
```

`${flowExecutionUrl}` submits the form to **the active execution**, while `_eventId_next` and `_eventId_cancel` trigger their respective events. Event parameters are not properties to add to `<binder>`. With Spring Security, send the CSRF token as configured; displayed data and HTML attributes must be properly escaped. This JSP snippet illustrates binding and events, not a complete production page.

## 4. What Happens If the Client Sends Disallowed Fields?

Suppose the UI only lets the user edit name and email, yet someone opens DevTools or sends a crafted request:

```http
POST /profile/edit?execution=e1s1
Content-Type: application/x-www-form-urlencoded

_eventId_next=1
&displayName=An
&contactEmail=an@example.com
&address.city=HaNoi
&emailVerified=true
&loadedVersion=999
&role=ADMIN
```

Line breaks before `&...` in the example are for readability; real URL-encoded forms send key/value pairs on one line. The binder allowlist in `edit` accepts only `displayName`, `contactEmail`, and `address.city`. The other fields are not used by this binder to update the model.

However, understand the limits of this layer of protection:

- The binder controls **properties updated during a binding pass in a view-state**, not general business authorization.
- Other APIs or controllers that update the entity must have their own protections.
- Clients can still modify **allowed** fields (such as email), so value and permission checks are still needed.
- Never read `requestParameters.role` in another action to update permissions; that bypasses the binder.
- A form object may have sensitive fields mistakenly updated elsewhere in Java code; the allowlist does not prevent that logic bug.

For sensitive data, the safe pattern is **small DTO + binder allowlist + service copying only permitted properties** onto a freshly loaded, authorization-checked entity. Avoid exposing a full domain entity directly as an editable model unless necessary.

### Does the Binder Sanitize Dangerous Content Inside Strings?

No. An allowlist is not an XSS filter, SQL injection defense, or content validator. A `displayName` string can still contain special characters, HTML markup, or excessive length. The view layer must escape output; services/validators enforce constraints; the data access layer uses parameterized queries or proper ORM usage.

## 5. Required, Type Conversion, and Validation

Once a field is allowed to bind, Web Flow still has to convert HTTP data into Java types. For example, `age=abc` cannot convert to `Integer`; dates may need locale-aware converters/formatters; ID lists may require a configured converter.

A layered control model:

| Step | Responsibility | Example |
| --- | --- | --- |
| Binder allowlist | Choose properties the client may assign | `contactEmail` is on the list |
| Required binding | Require the field to participate in binding | Missing `contactEmail` triggers a binding error per configuration |
| Type conversion | Convert string to the model's data type | `age="21"` → `Integer 21` |
| Bean Validation / Web Flow validation | Validate model values | `@Email`, `@NotBlank`, max length |
| Business validation | Check state, permissions, and data relationships | Email allowed, account editable, non-stale version |

Illustrative form model variant using Jakarta Bean Validation:

```java
public class ProfileEditForm implements java.io.Serializable {
    @jakarta.validation.constraints.NotBlank
    @jakarta.validation.constraints.Size(max = 100)
    private String displayName;

    @jakarta.validation.constraints.NotBlank
    @jakarta.validation.constraints.Email
    private String contactEmail;

    // Other fields and getters/setters.
}
```

This is an **illustrative variant**, not a second class declaration to duplicate under the same name in the project. Depending on the Spring/Bean Validation version, the namespace may be `jakarta.validation` or `javax.validation`; configure a compatible validator. Adding annotations alone does not guarantee every save path is validated if the application skips validation at the service layer.

**Do not equate `required="true"` with `@NotBlank`**: even when the request includes the property, its value can be empty, whitespace-only, or invalidly formatted. Additionally, unchecked HTML checkboxes usually **send no parameter**; mechanically marking every checkbox binding as required can cause unexpected errors. Define the semantics of `false`, default values, and how your view technology emits field markers.

## 6. `bind="false"` and `validate="false"`: Not the Same Thing

When a user triggers an event, the transition configuration can alter whether data is bound and validated.

```xml
<view-state id="edit" view="profile/edit" model="profileForm">
    <binder>
        <binding property="displayName" required="true" />
        <binding property="contactEmail" required="true" />
    </binder>

    <transition on="next" to="review" />
    <transition on="back" to="previous" validate="false" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

This snippet is an **excerpt**: the `previous` state must be defined in a real flow. Meaning:

| Event | Binding | Validation | When to use |
| --- | --- | --- | --- |
| `next` | Normal per configuration | Normal per configuration | Advance after form is valid |
| `back` with `validate="false"` | Still attempts to bind allowed fields | Skips transition validation | Keep draft input even if validation rules are not yet met |
| `cancel` with `bind="false"` | Skips binding | Skips model validation for this submit | Exit regardless of currently entered data |

If a user on step two has edited `contactEmail` and clicks `back`, `validate="false"` can be appropriate to retain the newly submitted change. By contrast, `bind="false"` skips receiving those values altogether, so newly typed unbound input will not be kept.

**Note on conversion errors:** disabling validation does not mean every HTTP string converts cleanly. If data cannot bind to a Java property, the system still has to handle the binding error appropriately. Never use `validate="false"` as a substitute for data checks or authorization.

## 7. Each `view-state` Has Its Own Binding Rights

In a wizard, screens can share **the same form model** while each screen allows editing only a subset of properties.

Suppose a booking flow has three steps: `selectSlot`, `enterContact`, and `review`.

```xml
<view-state id="selectSlot" view="booking/slot" model="bookingForm">
    <binder>
        <binding property="slotId" required="true" />
    </binder>
    <transition on="next" to="enterContact" />
</view-state>

<view-state id="enterContact" view="booking/contact" model="bookingForm">
    <binder>
        <binding property="customerName" required="true" />
        <binding property="phone" required="true" />
    </binder>
    <transition on="next" to="review" />
    <transition on="back" to="selectSlot" validate="false" />
</view-state>

<view-state id="review" view="booking/review">
    <transition on="confirm" to="saveBooking" />
    <transition on="back" to="enterContact" />
</view-state>
```

In `selectSlot`, the client may only bind `slotId`. In `enterContact`, only `customerName` and `phone` are bindable. `review` does not need to resubmit all data via hidden fields; it renders what is already stored in `flowScope.bookingForm` from prior steps. The `saveBooking` state and service must be defined in the complete flow.

The strength of this design is **state-scoped** write permission on the model. If a user submits `phone` in a request to `selectSlot`, that state's binder does not allow editing `phone`; changes must occur at the proper step in the flow.

Even so, a flow state is not an absolute security boundary. A forged request might attempt a hidden event, replay an old execution key, or hit backend APIs directly. The booking service must still verify permissions, slot availability, contact data, and duplicate-booking prevention.

## 8. Which Scope Holds the Data?

The binder only knows **the object selected as `model`**. How long that model lives depends on scope and how the flow initializes it.

| Scope | Lifetime | Use with forms |
| --- | --- | --- |
| `viewScope` | Within one active view-state | Screen-only data that can be recreated when entering the state |
| `flowScope` | Within the flow session across multiple states | Wizard models kept as the user moves forward/back |
| `conversationScope` | Across flow sessions in the same conversation | Only when sharing between parent flow and subflow is needed |
| `requestScope` | Within the current request | Ephemeral single-use data |
| Database | After transaction commit | Accepted/persisted business data |

In the profile example, `profileForm` is placed in `flowScope` when `on-start` runs. When the user moves `edit → review → edit`, the same model preserves bound changes as long as the execution stays valid and other code does not overwrite it.

Do not confuse **execution persistence** with **database persistence**. Web Flow can snapshot/restore the model to continue the workflow, but user-entered data is not committed until a service write succeeds. With JPA, avoid keeping managed entities, ORM proxies, or a persistence context open across multiple requests just to serve as a form model; keep a standalone DTO and reload the entity inside a transaction when saving.

### Subflows Have Their Own Binders

If a main flow calls an address-entry subflow, forms/contexts are passed into the subflow via declared inputs. A `view-state`'s binder inside the subflow controls only the properties bound in that state; it does not automatically grant permission to modify every property of the parent form. Design parent/child inputs and outputs deliberately, avoiding shared mutable objects containing uneditable fields without additional checks.

## 9. The Service Remains the Boundary for Persisted Updates

Even when the binder has restricted fields, the save action must still re-verify identity and current state. A common save workflow:

```mermaid
sequenceDiagram
    actor U as User
    participant W as Web Flow
    participant S as ProfileService
    participant DB as Database
    U->>W: POST edit + next
    W->>W: Bind 3 allowed properties
    W->>W: Validate form
    W-->>U: Review page
    U->>W: POST review + save
    W->>S: saveChanges(accountId, profileForm)
    S->>DB: Load current entity and check permissions/version
    S->>DB: Update allowed fields in transaction
    DB-->>S: Commit succeeds
    S-->>W: success
    W-->>U: Saved page
```

Illustrative service logic:

```java
@Transactional
public String saveChanges(Long accountId, ProfileEditForm form) {
    Account account = requireEditableAccountForCurrentUser(accountId);
    validateBusinessRules(form, account);

    if (!java.util.Objects.equals(
            account.getVersion(), form.getLoadedVersion())) {
        return "conflict";
    }

    // Copy only the properties permitted to be edited:
    account.setDisplayName(form.getDisplayName());
    account.setContactEmail(form.getContactEmail());
    account.getAddress().setCity(form.getAddress().getCity());

    // Do not update account.role, account.id, account.enabled...
    return "success";
}
```

`Account`, `requireEditableAccountForCurrentUser`, `validateBusinessRules`, and the getters/setters represent application components. With JPA, use `@Version` to catch update conflicts on flush/commit; an early version comparison is only an extra guard. Transaction errors can surface after the method returns but before the `@Transactional` proxy finishes committing; error-to-outcome mapping must respect that boundary.

If the application does not need a `conflict` outcome from an action-state, you can design domain exceptions and a dedicated error handler instead. **Never** turn arbitrary technical exceptions into a success event.

## 10. Common Binder Mistakes

| Symptom | Likely cause | How to check and fix |
| --- | --- | --- |
| Submit succeeds but field stays unchanged | `property` in `<binding>` does not match input `name` or getter/setter | Compare request, XML binder, and JavaBean properties |
| Field treated as missing | `required="true"` when browser did not send the parameter | Inspect `Form Data`, especially checkboxes and `disabled` inputs |
| Nested property binding fails | `address` is `null` or path is wrong | Initialize intermediate objects; verify getters/setters and converters |
| Type conversion failure | `age=abc`, malformed ID, wrong locale | Configure formatter/converter and display binding errors |
| Cancel button blocked by invalid form | Transition still binds/validates the model | Consider `bind="false"` on the Cancel event |
| Back button loses unsubmitted input | Misusing `bind="false"` | Use `validate="false"` when draft input should be bound |
| User modifies sensitive field | Missing allowlist or another action reads raw request parameters | Declare explicit binder, audit controllers/actions, enforce in service |
| Returning to state resets the form | `on-entry` recreates the model on every entry | Load the initial form once or initialize conditionally |
| Request from old tab is rejected | Execution key/snapshot is stale or expired | Handle recovery cleanly; never persist data from a failed request |
| Ajax form behaves differently from regular submit | Client omits field/event/CSRF or uses partial render | Compare actual requests and integration configuration |

### Debugging Binding

Open browser Developer Tools and inspect **Network → Request URL, Method, Form Data**. Compare parameter names with `<binding property="...">`, the form model, and transition events. Check which state is actually active and inspect error messages. If using breakpoints, place them on form setters, validators, and the save service to distinguish:

1. Did the request contain the field?
2. Did the binder allow that field?
3. Did conversion succeed?
4. Did validation block the transition?
5. Did the service save after checking permissions and transaction state?

Never write CSRF tokens, personal data, passwords, or entire forms into shared logs.

## 11. Testing Allowlists and Edge Cases

A strong test suite proves that **the right fields bind**, **disallowed fields do not bind**, and **business logic does not trust the client**.

| Test case | Request or action | Expectation |
| --- | --- | --- |
| Valid binding | POST `displayName`, `contactEmail`, `address.city` with `next` event | Model updates properly and transitions `edit → review` when valid |
| Field outside allowlist | Include `emailVerified=true` or `loadedVersion=999` | Internal properties are not altered by the binder |
| Unknown field | Submit `role=ADMIN` | Grants no new privilege and calls no unintended setter |
| Missing required field | Omit a required parameter | Binding/validation error per configuration; nothing saved |
| Invalid email format | `contactEmail=abc` | Validation error; stays in view-state to fix |
| Wrong data type | Submit invalid string for a numeric property | Reports conversion error; does not proceed as valid data |
| Nested property | Submit `address.city=Hanoi` | Only `city` is bound; other `address` fields are untouched |
| Cancel button | POST `_eventId_cancel=1` while form is invalid | Not blocked by validation if transition has `bind="false"` |
| Back keeping draft | POST `back` with `validate="false"` | Bound data is kept as designed even before passing validation |
| Event in wrong state | Send `save` while flow is still in `edit` | Does not bypass valid state progression |
| Unauthorized user | Submit valid form for someone else's account | Service rejects; database unchanged |
| Version conflict | Another session already updated the profile | Conflict detected; newer data is not overwritten |
| Multiple tabs | Two independent executions editing concurrently | Scopes and bindings do not mix models across executions |

Combine **flow tests** (verifying states/scopes and binding), **integration tests** with MVC/Web Flow (requests/events/validation/CSRF), and **service/database tests** (authorization, transactions, optimistic locking). A unit test exercising `ProfileEditForm` alone cannot prove the Web Flow allowlist is configured correctly.

## 12. Practice Exercise

Build a `registration` flow consisting of `accountInfo`, `contactInfo`, `review`, `persist`, and `completed`:

1. Create `RegistrationForm` with `username`, `contactEmail`, `phone`, and `address.city`; use a dedicated DTO rather than binding directly to a `User` entity.
2. In `accountInfo`, use `<binder>` to allow only `username` and `contactEmail`; mark truly required bindings.
3. In `contactInfo`, allow only `phone` and `address.city`. Keep the model across multiple states.
4. Add `next`, `back`, and `cancel` buttons; pick `validate="false"` or `bind="false"` based on whether you want to preserve or discard input.
5. In `review`, display data from the bound model; do not let the client resubmit the entire form to alter data right on the confirmation step.
6. In the account-saving service, validate username/email rules, duplicates, permissions, and database constraints; write only allowed fields.
7. Use an HTTP client to append `role=ADMIN`, `enabled=true`, and `userId=1`; verify these fields are not used by the binder to update the model or database.
8. Test form errors, conversion errors, omitted checkbox parameters, two independent tabs, and an expired execution key.

**Self-assessment questions:**

- Why does hiding a `role` input in the UI fail to stop a client from sending `role=ADMIN`?
- Once a binder allowlist is in place, why must the service still check permissions and restrict which fields are written?
- How does `required="true"` differ from `@NotBlank`?
- If a user clicks Cancel while the form has errors, which transition attribute should you consider?
- When going back while keeping invalid input, how does `validate="false"` differ from `bind="false"`?
- With three states sharing one form model, should you declare one shared binder accepting all fields or per-state binders?

## Remember

`<binder>` and `<binding property="...">` let you **precisely restrict which properties a `view-state` may accept from a request**. This is a vital mechanism for reducing over-posting and mass-assignment risks in multi-step Spring Web Flow forms. Yet an allowlist is only one control layer: data types, required bindings, validation, authorization, transactions, and persisted records must be checked at their proper layers. Use small DTO/form models, define per-state binders, design Cancel/Back events deliberately, and let services govern final business updates.
