# Form Fails to Update Model Due to Binding and Conversion in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), user input on a `view-state` passes through several stages before updating a JavaBean: the browser sends HTTP parameters, Web Flow restores the flow execution, the binder selects permitted properties, the conversion service converts strings into Java types, and validation checks the data. If any link breaks, the screen may echo back what the user typed while the server-side model remains unchanged.

Belonging to the **Troubleshooting** chapter, this lesson walks through finding the root cause when a form fails to update the model due to binding and conversion. We trace the request, field names, `view-state` model, binder, getters/setters, converters, validation, and events; then apply a step-by-step diagnostic process and regression tests for a multi-step form. Examples use Spring Web Flow XML and JSP; the same principles apply to other view technologies, though field and error rendering syntax differs.

## 1. Follow the Exact Data Path

Suppose a profile-editing flow uses model `profileForm`. The user enters a display name and age, then clicks **Continue** to review.

```mermaid
sequenceDiagram
    participant U as Browser
    participant W as Spring Web Flow
    participant E as Flow execution
    participant B as View-state binder
    participant C as Conversion service
    participant M as ProfileForm
    participant V as Validator

    U->>W: POST execution URL + form fields + event
    W->>E: Restore execution and current state
    E->>B: Bind permitted properties
    B->>C: Convert request string to Java type
    C-->>B: Converted value or conversion error
    B->>M: Set property via bean accessor
    B->>V: Validate bound data
    V-->>E: MessageContext / validation errors
    alt Has binding or validation errors
        E-->>U: Re-render current view with errors
    else Valid data
        E->>E: Process event and transition
        E-->>U: Render next view-state
    end
```

Failures fall into four diagnostic questions:

1. **Did the request send the right field?** If the parameter is missing or misnamed, the binder has nothing to assign.
2. **Does the binder allow the field?** A property omitted from an explicit `<binder>` declaration is ignored.
3. **Can the value convert to the target Java type?** For example, `"abc"` cannot convert to `Integer` with the default numeric converter.
4. **Can the model accept the value, and does the event follow the right path?** Missing setters, wrong model references, or transitions with binding disabled all alter the outcome.

Never conclude "the model didn't update" solely from the returned HTML. Observe the **actual outgoing request, binding errors, server-side model state, and active state**.

## 2. Check the Model Declared on `view-state`

The `model` attribute on `view-state` identifies the object the binder targets. That name must point to a variable in flow scope or another scope reachable by flow expressions.

Example flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd"
      start-state="editProfile">

    <var name="profileForm"
         class="com.example.profile.ProfileForm" />

    <view-state id="editProfile"
                view="profile/edit"
                model="profileForm">
        <binder>
            <binding property="displayName" />
            <binding property="age" />
        </binder>
        <transition on="continue" to="reviewProfile" />
    </view-state>

    <view-state id="reviewProfile" view="profile/review" />
</flow>
```

In this example:

- `<var name="profileForm".../>` creates the model variable when the flow starts.
- `model="profileForm"` instructs the `view-state` to bind data into that variable.
- `displayName` and `age` are properties of `ProfileForm`.
- Event `continue` runs after the `view-state`'s binding/validation step according to the transition configuration.

Common configuration pitfalls:

| Configuration | Likely Consequence | How to Check |
| --- | --- | --- |
| `model="profile"` while variable is named `profileForm` | Declared model cannot be found | Compare `model` attribute with variable names in flow |
| Model created in another state that was skipped | Model does not exist when binder runs | Check initialization state and path into `view-state` |
| Model reassigned in `on-render` | Newly bound values get overwritten on render | Check actions and model initialization timing |
| Model is `null` | No target object to set properties on | Check constructors, flow inputs, and service return values |
| `view-state` binds to the wrong model | Fields bind to a different object than later states read | Check expressions in downstream views and actions |

If the model is loaded from a service, create or assign it before the `view-state` needs binding. Never recreate the model on every render if the goal is preserving user input.

## 3. Match Request Field Names with Java Properties

Binding needs to know which request parameter maps to which property. HTML field names, Spring form tag paths, and model properties must align.

JavaBean:

```java
package com.example.profile;

public class ProfileForm {
    private String displayName;
    private Integer age;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }
}
```

Binder:

```xml
<binder>
    <binding property="displayName" />
    <binding property="age" />
</binder>
```

JSP with Spring form tags:

```jsp
<form:form modelAttribute="profileForm"
           method="post"
           action="${flowExecutionUrl}">
    <form:input path="displayName" />
    <form:input path="age" />
    <button type="submit"
            name="_eventId_continue"
            value="1">Continue</button>
</form:form>
```

Equivalent plain HTML at the field-name level:

```html
<form method="post" action="${flowExecutionUrl}">
    <input type="text" name="displayName" />
    <input type="text" name="age" />
    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
</form>
```

Compare accurately:

| Request Parameter | Binder Property | JavaBean Property |
| --- | --- | --- |
| `displayName` | `displayName` | `getDisplayName()/setDisplayName(...)` |
| `age` | `age` | `getAge()/setAge(...)` |

Minor differences such as `display_name`, `displayName`, `profile.displayName`, or `profileForm.displayName` do not automatically resolve to the same property. The binder expects the exact name/path configured on the `view-state`.

With Spring form tags, `path` specifies the property path and generates the matching `name` attribute. With plain HTML, developers must write `name` themselves. Never confuse `id` (used for labels/CSS/JavaScript) with `name` (sent in the request).

## 4. Inspect the Real Request in the Network Tab

When the model stays unchanged, first inspect what the browser actually sent—not only the template source.

In DevTools:

1. Open the **Network** tab and enable Preserve Log if redirects occur.
2. Submit the form using Continue.
3. Select the matching POST request.
4. Check whether the URL includes the current flow execution key.
5. Check Form Data/Payload for the expected fields.
6. Check the event parameter, e.g., `_eventId_continue`.
7. Check whether the response re-renders the current `view-state` with errors or transitions to the next state.

Minimal request example:

```http
POST /app/booking?execution=e1s1
Content-Type: application/x-www-form-urlencoded

displayName=Lan+Nguyen&age=29&_eventId_continue=1
```

If `displayName` does not appear in the payload, the binder cannot bind it. Possible causes:

- The input sits outside the submitted `<form>`.
- The field lacks a `name` attribute.
- The input is `disabled`; browsers do not submit disabled fields.
- JavaScript renamed, cleared, or partially serialized the form.
- The field sits outside the form or was replaced by another UI component.
- An unchecked checkbox sends no value; handle unchecked state per your form design.

`readonly` differs from `disabled`: `readonly` inputs usually submit, while `disabled` inputs usually do not. Even so, never rely on `readonly` or `hidden` inputs to protect sensitive fields; clients can still forge requests.

## 5. Verify the Binder Allows Updating the Property

When `<binder>` is declared, check whether the target property is listed.

Example binder:

```xml
<binder>
    <binding property="displayName" />
    <binding property="age" />
</binder>
```

If the form also sends `email` while `<binder>` omits `email`, that property is not updated through this `view-state` binder. That behavior is usually intentional: `<binder>` restricts which fields may come from the client.

Cross-check:

| Field Sent by Browser | Listed in Binder? | Outcome to Check |
| --- | --- | --- |
| `displayName` | Yes | Binds if conversion and property access succeed |
| `age` | Yes | Binds if the string converts to the target type |
| `email` | No | Not updated by this declared binder |
| `accountId` | No | Client cannot assign it via binder |
| `paid` | No | Payment status stays backend-controlled |

Do not add every entity property to `<binder>` just to "make the form work". Bind only fields the user is authorized to edit. For sensitive data, use a dedicated form DTO and update entities in a service with authorization checks.

If a legitimate field is skipped, check `<binder>` before writing a custom converter. A converter cannot help a property excluded from binding.

## 6. JavaBean Properties Must Have a Valid Write Path

Spring Binding updates JavaBeans through a property accessor. Check these conditions:

- Property name matches getter/setter conventions.
- A matching setter exists or the property uses a supported write mechanism.
- The setter accepts the exact type produced by conversion.
- Intermediate objects on nested property paths are initialized.
- Nothing replaces the model object after binding writes to it.

Broken example missing a setter:

```java
public class ProfileForm {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    // Missing setDisplayName(...)
}
```

Correct example:

```java
public class ProfileForm {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

If a setter exists yet ignores the incoming value, normalizes it back to an old value, or throws an exception, binding still cannot produce the expected result. Place a breakpoint inside the setter to confirm whether it is called and what value arrives.

### Nested Properties

Suppose the form submits `address.city`. The model needs a valid traversal path:

```java
public class ProfileForm {
    private AddressForm address = new AddressForm();

    public AddressForm getAddress() {
        return address;
    }

    public void setAddress(AddressForm address) {
        this.address = address;
    }
}

public class AddressForm {
    private String city;

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

If `address` is `null`, the binder cannot write `address.city` until the intermediate object is initialized or supplied appropriately. Verify getters, setters, and nested object initialization before suspecting conversion.

## 7. Conversion: Request Strings Must Fit the Target Java Type

HTML forms transmit text strings. Models may declare `Integer`, `Long`, `BigDecimal`, `LocalDate`, or enums. Spring Binding requires an appropriate converter to transform values.

Examples:

| Request Value | Property Type | Outcome |
| --- | --- | --- |
| `"29"` | `Integer` | Normally converts cleanly |
| `"abc"` | `Integer` | Conversion failure |
| `"125000"` | `Long` | Normally converts cleanly |
| `"1250.50"` | `BigDecimal` | Depends on converter/locale |
| `"2026-12-25"` | `LocalDate` | Requires converter/formatter matching version and pattern |
| `"EXPRESS"` | `ShippingMethod` | Requires enum converter or matching converter |

Example error:

```text
Failed to convert property value of type 'java.lang.String'
to required type 'java.lang.Integer' for property 'age';
nested exception: NumberFormatException
```

This error shows the binder found `age` and attempted conversion, yet the string could not parse into an `Integer`. That differs from an unsubmitted field or a missing setter.

When encountering a conversion error:

1. Record the **source format** and **target type** (without logging personal user values).
2. Identify which converter is currently active.
3. Check the format sent by the view, including decimal separators, thousands separators, timezone, and locale.
4. Confirm **Spring Web Flow's** own conversion service has the required converter; do not assume a converter registered only for Spring MVC applies everywhere in Web Flow.
5. Register a converter/formatter matching your project's library version and configuration API.
6. Test valid, empty, and malformed inputs.

## 8. Checking Dates, Numbers, and Enums

Common data types require consistent formatting agreements between browser and server.

### Dates

If the model uses `LocalDate`, the form may send `2026-12-25` from a date input. The converter must understand that pattern. If the view sends `25/12/2026`, the converter needs the matching day/month/year pattern and locale.

Do not change the model field to `String` just to dodge conversion errors if downstream steps need dates for comparisons or calculations. Convert to domain types at the binding boundary or use a DTO with an explicit format contract.

### Decimals and Currency

For `BigDecimal`, `"1250.50"` and `"1.250,50"` mean different things depending on locale. Enforce one consistent request format and configure the converter/formatter accordingly. Never use `Double` for money merely to simplify parsing, since floating-point rounding errors corrupt financial math.

### Enums

If the model declares:

```java
public enum ShippingMethod {
    STANDARD,
    EXPRESS
}
```

the request value must match the enum converter's rules. Lowercase `express` can fail if the converter matches constant names case-sensitively. If the UI displays localized text like "Express Delivery", never submit that display label as the enum value; submit a stable code such as `EXPRESS`.

## 9. Empty Strings, Missing Parameters, and Default Values

These three states behave differently:

| Request | Meaning | What to Check |
| --- | --- | --- |
| `age=29` | Parameter present with value | Conversion to target type |
| `age=` | Parameter present with empty string | Empty-to-null/conversion and required policy |
| No `age` | Parameter omitted | How binder handles absent parameters vs. existing model value |
| `age=0` | Numeric zero submitted | Required does not automatically mean positive |

Primitive types like `int` cannot hold `null`; wrapper `Integer` can represent an unset value. Choose primitives vs. wrappers based on business semantics and verify how your converter handles empty strings.

When a field is omitted from the request, the binder may preserve the existing model value rather than clearing it; never assume an omitted parameter sets the property to null. For checkboxes, distinguish unchecked from omitted fields and use hidden markers or your view technology's mapping conventions.

For mandatory fields, you can set `required="true"` on the binding. That checks presence/requiredness at the binding layer; it does not replace validators enforcing positive numbers, email formats, or domain rules.

## 10. Check Events, `bind`, and `validate` on Transitions

Binding normally executes when the user triggers an event from a `view-state`. Check whether a transition unintentionally disables binding or validation.

Example:

```xml
<view-state id="editProfile"
            view="profile/edit"
            model="profileForm">
    <binder>
        <binding property="displayName" />
        <binding property="age" />
    </binder>

    <transition on="continue"
                to="reviewProfile"
                bind="true"
                validate="true" />

    <transition on="cancel"
                to="cancelled"
                bind="false" />
</view-state>
```

- `bind="true"` enables binding for that transition.
- `validate="true"` triggers validation according to the `view-state` setup.
- `bind="false"` on Cancel skips binding, suitable when leaving an incomplete form.
- Setting `bind="false"` on Continue prevents new form inputs from updating the model.

If a special transition should bind fields without triggering full validation, consider `validate="false"` as supported by your Web Flow version. Never disable validation on critical confirmation transitions unless equivalent service-layer checks exist.

The event parameter must also match. With JSP/Spring form tags, the form action usually uses `${flowExecutionUrl}` and the submit button sends `_eventId_continue`. If the request hits the wrong execution or the event ID mismatches the transition, the flow will not follow the expected path even when fields bind cleanly.

## 11. Model Overwritten After Binding

A subtle failure occurs when the binder writes the right values, yet a subsequent action reloads or recreates the model and overwrites them.

Consider this case:

```xml
<view-state id="editProfile"
            view="profile/edit"
            model="profileForm">
    <transition on="continue" to="reviewProfile" />
</view-state>

<view-state id="reviewProfile" view="profile/review">
    <on-entry>
        <evaluate expression="profileService.load(profileId)"
                  result="flowScope.profileForm" />
    </on-entry>
</view-state>
```

If `on-entry` reloads data into the same model variable, newly submitted edits disappear. Clarify your intent:

- To review what the user just submitted, keep using the bound model directly.
- To load separate reference data, store it in a different variable or merge only permitted fields.
- To check for fresher database state, compare versions and report a conflict instead of silently overwriting.

Set breakpoints right after binding and in the next state's `on-entry` to catch where the value changes. Check setters and any service invoked in transition actions as well.

## 12. Read Errors from the Right Layer

Different failures leave distinct clues:

| Symptom / Log | Likely Layer | Investigation Focus |
| --- | --- | --- |
| Request lacks parameter | HTML/JavaScript/browser | Form tags, `name` attribute, `disabled`, Network payload |
| Field in request, model unchanged | Binder/model mapping | Model name, `<binding property>`, setter |
| `NotWritablePropertyException` | Property accessor | Wrong property name, missing setter, or null nested object |
| `TypeMismatchException` | Conversion/binding | Target type, converter, source format |
| `NumberFormatException` | Numeric parsing | Submitted string, locale, format |
| Date parsing error | Date conversion | Pattern, timezone, locale, converter |
| Binding error exists, view hides it | Error rendering | Error source, message tags, and `modelAttribute` |
| Model valid right after submit, wrong in next state | Flow action/state lifecycle | `on-entry`, actions, service reloads, scope |
| State does not advance on submit | Event/validation/transition | Event ID, validation errors, `bind`/`validate` flags |
| Sensitive field unexpectedly updated | Binder whitelist/security | Properties listed in `<binder>` and backend authorization |

Read the deepest exception in `Caused by`. For example, `TypeMismatchException` often wraps `NumberFormatException`; the root cause is that the request string could not parse into the target type.

Never fix errors by catching and swallowing exceptions. If conversion fails and the flow advances anyway, downstream states operate on stale or null values and cause harder-to-trace business bugs.

## 13. Step-by-Step Diagnostic Workflow

Apply this workflow to one specific field, such as `age`:

```mermaid
flowchart TD
    A["Model lacks new value"] --> B{"Request has field age?"}
    B -->|No| C["Check form, name, disabled, and JavaScript"]
    B -->|Yes| D{"Binder lists age?"}
    D -->|No| E["Update binder whitelist if permitted"]
    D -->|Yes| F{"Model valid and property writable?"}
    F -->|No| G["Check model name, getter/setter, nested object"]
    F -->|Yes| H{"Conversion succeeds?"}
    H -->|No| I["Check target type, locale, and converter"]
    H -->|Yes| J{"Binding/validation disabled or errored?"}
    J -->|Yes| K["Check bind/validate flags and MessageContext"]
    J -->|No| L{"Overwritten afterward?"}
    L -->|Yes| M["Check on-entry, actions, and services"]
    L -->|No| N["Check scope and state after transition"]
```

Follow in order:

1. Focus on **one failing field**; do not edit multiple fields simultaneously.
2. Inspect the request payload to confirm the field is present and named accurately.
3. Compare the request parameter against `<binding property="..."/>`.
4. Confirm `view-state` uses the right model and the model is non-null.
5. Check JavaBean getters/setters or nested properties.
6. Check the target Java type and conversion errors; test with a minimal valid value.
7. Check `bind`/`validate` settings on the transition and errors in `MessageContext`.
8. Set breakpoints after binding, after transition actions, and on entry to the next state to catch overwrites.
9. Add a regression test reproducing the bug before wrapping up the fix.

This sequence separates **field never sent**, **field ignored by binder**, **conversion failed**, and **model overwritten**—four causes requiring completely different fixes.

## 14. Complete Example: Fixing an `age` Field That Won't Update

Suppose a form sends `age` as a string while the model uses `Integer`:

```java
package com.example.profile;

public class ProfileForm {
    private String displayName;
    private Integer age;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }
}
```

Flow:

```xml
<var name="profileForm"
     class="com.example.profile.ProfileForm" />

<view-state id="editProfile"
            view="profile/edit"
            model="profileForm">
    <binder>
        <binding property="displayName" required="true" />
        <binding property="age" />
    </binder>
    <transition on="continue" to="reviewProfile" />
</view-state>

<view-state id="reviewProfile" view="profile/review" />
```

JSP:

```jsp
<form:form modelAttribute="profileForm"
           method="post"
           action="${flowExecutionUrl}">
    <form:input path="displayName" />
    <form:errors path="displayName" />

    <form:input path="age" />
    <form:errors path="age" />

    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
</form:form>
```

If the request submits `age=29`, conversion to `Integer` succeeds and `setAge(29)` is invoked. If the request submits `age=twenty-nine`, conversion fails; Web Flow records a binding error and re-renders the `view-state` along the error path.

If `age` is absent from the request, check the input `name`, whether it is `disabled`, or whether it sits outside `<form>`. If the field is present yet remains unbound, check `<binder>`, `model`, and setter. There is no need to write a custom converter for plain integer strings when the default converter already handles them.

## 15. Protecting the Model and Preventing Mass Assignment

A binding error sometimes hints that `<binder>` exposes too many properties. Binding directly onto a domain entity carrying `accountId`, `role`, `approved`, or `paid` invites clients to submit those fields.

Safer design:

- Use a form DTO containing only user-editable fields.
- Declare an explicit `<binder>` whitelist for accepted properties.
- Never trust hidden inputs, disabled fields, or read-only display values.
- Verify in the backend that the user is authorized to edit the target record.
- Copy only permitted fields from the DTO to the entity inside the service.
- Compute prices, payment states, and permissions server-side.

Example binder:

```xml
<binder>
    <binding property="displayName" />
    <binding property="age" />
</binder>
```

Never add `role` or `paid` just to suppress an "unknown field" warning. Out-of-contract fields should be ignored or handled per your application's security policy.

## 16. Regression Test Matrix

After fixing the bug, test across multiple layers rather than checking only one rendered value.

| Scenario | Request | Expected Result |
| --- | --- | --- |
| Valid string | `age=29` | Model receives `Integer(29)` |
| Invalid string | `age=abc` | Binding/conversion error recorded; flow does not advance as valid |
| Missing field | `age` omitted | Model follows missing-parameter policy; not blindly nulled |
| Empty string | `age=` | Handled as empty/null per target type and required policy |
| Field omitted from binder | `email` sent outside whitelist | Property is not updated via binder |
| Wrong property name | `display_name` sent instead of `displayName` | Test catches mapping mismatch |
| Missing setter | Model lacks matching setter | Property access error detected |
| Null nested object | `address.city` sent when `address` is null | Intermediate object initialized or controlled error reported |
| Disabled field | Browser omits field | Missing-parameter handling verified |
| Cancel event | `_eventId_cancel` sent | Binding skipped when transition configures `bind="false"` |
| Overwritten value | Binding succeeds, later action reloads model | Test catches which value the next state sees |
| Sensitive field | Extra `paid=true` submitted | Backend rejects/ignores unauthorized update |

In integration tests, assert:

- The request contains the expected parameters and event.
- Model property values immediately after binding.
- Binding/validation error messages.
- Resulting state after the event.
- Model values inside the next state.
- Zero database writes when binding/conversion fails.

A test that only checks whether the response HTML contains the submitted string does not prove the server-side object actually updated.

## 17. Practice Exercise: Form Shows New Value, Next State Still Shows Old Value

A flow uses this model:

```java
public class CustomerForm {
    private Integer loyaltyPoints;

    public Integer getLoyaltyPoints() {
        return loyaltyPoints;
    }

    public void setLoyaltyPoints(Integer loyaltyPoints) {
        this.loyaltyPoints = loyaltyPoints;
    }
}
```

Binder:

```xml
<view-state id="editCustomer"
            view="customer/edit"
            model="customer">
    <binder>
        <binding property="loyaltyPoints" />
    </binder>
    <transition on="continue" to="reviewCustomer" />
</view-state>
```

Form:

```html
<form method="post" action="${flowExecutionUrl}">
    <input name="loyaltyPoints" value="120" />
    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
</form>
```

The user changes the value from 100 to 120. Network tools confirm `loyaltyPoints=120` was submitted, yet `reviewCustomer` still shows 100.

**Questions:**

1. Which conditions must be verified before concluding conversion failed?
2. If `<binder>` omits `loyaltyPoints`, what happens?
3. If the setter receives `120`, yet `on-entry` on the next state reloads the customer from the database, where does the root cause lie?
4. If the property changes to `String` while the form submits `abc`, is conversion still the culprit?
5. Which assertions distinguish a binding bug from a model-overwrite bug?

**Suggested solution:**

- Confirm `editCustomer` uses model `customer`, `<binder>` includes `loyaltyPoints`, the JavaBean has a setter, and the transition does not disable binding.
- If the property is excluded from the binder whitelist, the request field never updates the model via that binder.
- If the setter receives `120` yet an `on-entry` action loads a fresh object holding 100 and overwrites the variable, the bug lives in flow lifecycle/actions or service logic.
- With a `String` property, `abc` binds directly without numeric conversion; check target type contract and business validation instead.
- Assert `120` immediately after binding and again on entry to `reviewCustomer`. If the first assertion passes and the second fails, look for an action or model replacement between those two points.

**Key takeaway:** When a form fails to update the model, trace the data in order: **request → binder → property access → conversion → validation → transition → next state**. Align field names, model names, and binder declarations; configure converters for your target Java types; and verify nothing overwrites the model after binding. Inspecting the request, `MessageContext`, and model values at each checkpoint locates the exact fault instead of guessing in views or services.

## References

- [Spring Web Flow 2.5.x Reference Guide — Rendering Views](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/views.html)
- [Spring Web Flow 2.5.x Reference Guide — Binding and Validation](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/views.html)
- [Spring Binding API — Binding](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/binding/Binding.html)
- [Spring Binding API — BindingResult](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/binding/BindingResult.html)

Always cross-check documentation for your exact Web Flow and conversion service version, especially when custom binders, custom converters, or specialized view technologies are used.
