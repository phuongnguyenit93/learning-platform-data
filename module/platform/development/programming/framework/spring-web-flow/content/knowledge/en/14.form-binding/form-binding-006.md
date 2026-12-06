# Checkboxes, Omitted Fields, and Empty Values

A multi-step HTML form often includes checkboxes, radio buttons, select boxes, and optional text fields. When a user submits a form, **browsers do not submit every control the same way**: an unchecked checkbox normally sends no parameter; an empty text input may send a parameter with an empty string; a disabled control is usually omitted; a checkbox group may send multiple values under the same name.

Without understanding these rules, a Spring Web Flow (SWF) application can retain stale selections after the user unchecks a box, accidentally wipe data from another step, or trigger unexpected required errors. This lesson explains how browsers build requests, how SWF's binder handles **field markers**, how to distinguish missing parameters from empty values, and how to test those cases in a multi-step flow.

This lesson belongs to the **Form Binding** chapter of the **SPRING_WEB_FLOW** module. SWF models a web journey through states, events, transitions, and subflows; the binder connects HTTP data to the model in each `view-state`, validation checks values after binding, and `flowScope` holds the draft across steps. When designing checkboxes and optional fields, align the contract across HTML, binder, model, and validation.

## 1. Which Controls Does the Browser Submit?

An HTML form submits only **successful controls**: named controls active in the form that satisfy browser submission rules. Important rules:

- A checked checkbox sends its name and value.
- An unchecked checkbox normally **sends no parameter**.
- A radio group sends only the selected option's value; if none is selected, the parameter may be absent.
- A single-select sends the chosen option; an option with an empty value sends an empty string.
- A multi-select sends the selected values; if none are chosen, the parameter may be absent.
- An empty text input usually sends the parameter with an empty string, such as **nickname=**.
- A control with the **disabled** attribute is normally not submitted.
- Hidden inputs are still submitted, yet their values remain client-controlled and untrustworthy for authorization.

The table below illustrates data the server can receive:

| Control | State | Example parameter |
|---|---|---|
| Checkbox **newsletter** | Checked | **newsletter=true** |
| Checkbox **newsletter** | Unchecked | No **newsletter** parameter |
| Text **nickname** | Left blank | **nickname=** |
| Text **nickname** | Not in form/request | No **nickname** parameter |
| Radio **deliveryMode** | **PICKUP** selected | **deliveryMode=PICKUP** |
| Radio **deliveryMode** | None selected | No **deliveryMode** parameter |
| Select **city** | Empty option selected | **city=** |
| Multi-select **amenities** | Two items chosen | **amenities=POOL&amenities=GYM** |
| Input **comment** | Disabled | No **comment** parameter |

The easiest point to confuse is that **no parameter** and **present parameter with empty value** are two distinct requests:

~~~http
# Field nickname completely absent
_eventId_save=&newsletter=true

# Field nickname present but empty
_eventId_save=&nickname=&newsletter=true
~~~

In the first case, the server receives no **nickname** key. In the second, the server receives the key with an empty string value. The binder can handle these two cases differently depending on `view-state` and field marker configuration.

## 2. Why Do Unchecked Checkboxes Cause Problems?

Suppose a draft model has:

~~~java
public class PreferenceDraft {
    private boolean newsletter;
    private String nickname;

    public boolean isNewsletter() {
        return newsletter;
    }

    public void setNewsletter(boolean newsletter) {
        this.newsletter = newsletter;
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

The user opens the form with the newsletter checkbox checked. The model has **newsletter=true**. Then they uncheck it and click Save.

By HTML rules, an unchecked checkbox sends no **newsletter** parameter. Without some signal in the request showing that the control appeared on the form, the binder cannot reliably tell these two situations apart:

1. The user unchecked the checkbox.
2. The current request does not include the newsletter field because the form sent only partial data.

If the binder does not update the property, the old **true** value can stay in the model. That causes a business bug: the UI showed the user unchecked the option, yet persisted data still says subscribed.

**Field markers** solve this by sending an extra parameter indicating that the checkbox belongs to the current form, even when unchecked.

## 3. Spring Web Flow Field Markers

For Spring Web MVC views in Spring Web Flow 2.5.x, **AbstractMvcView** supports a **field marker prefix**. The default prefix is an underscore **_**.

If a field is named **newsletter**, its corresponding marker is:

~~~text
_newsletter
~~~

The binder checks for the marker's presence; the marker value carries no business meaning. For instance, **visible**, **1**, or an empty string can serve as the marker value as long as the request contains the parameter matching the convention.

HTML can be written as:

~~~html
<form method="post">
    <input type="hidden"
           name="_newsletter"
           value="visible">

    <label>
        <input type="checkbox"
               name="newsletter"
               value="true">
        Receive newsletter by email
    </label>

    <button type="submit" name="_eventId_save" value="">
        Save preferences
    </button>
</form>
~~~

Two cases:

| Checkbox state | Request parameters |
|---|---|
| Checked | **_newsletter=visible**, **newsletter=true** |
| Unchecked | **_newsletter=visible** |

When the checkbox is unchecked, the marker is still present. The binder recognizes that **newsletter** was rendered on the form with no value chosen, and **resets the property to an appropriate empty value** per the binding mechanism. Verify the exact resulting value against your property type, conversion setup, and SWF version rather than assuming every type gets the same value.

### 3.1. Markers Are Checked by Presence

Markers are not a security flag. SWF checks whether the marker parameter exists; its value can be any string.

~~~text
_newsletter=visible
_newsletter=1
_newsletter=
~~~

All three signify the marker's presence. Never use marker content to decide user permissions or agreement with terms.

### 3.2. Configuring the Prefix

In the Spring Web Flow 2.5.x API, **AbstractMvcView#setFieldMarkerPrefix(...)** allows changing the prefix. **MvcViewFactoryCreator** also exposes matching configuration for the MVC view factory.

For example, if an application chooses the prefix **__**, the **newsletter** field needs marker:

~~~text
__newsletter
~~~

HTML and server configuration must use the same prefix. If you change the server prefix while templates still emit **_newsletter**, the binder will fail to recognize markers under the new convention.

Setting the prefix to **null** disables field marker checking. Only do so when the application uses another mechanism to represent unchecked state and all forms with optional checkboxes/selects have been tested.

## 4. Single Checkboxes and Checkbox Groups

### 4.1. Boolean Checkboxes

For a true/false choice, use a stable field name and clear value:

~~~html
<input type="hidden" name="_marketingOptIn" value="visible">

<label>
    <input type="checkbox"
           name="marketingOptIn"
           value="true">
    I agree to receive marketing information
</label>
~~~

The model can use **boolean** or **Boolean**:

~~~java
public class ContactPreferences {
    private boolean marketingOptIn;

    public boolean isMarketingOptIn() {
        return marketingOptIn;
    }

    public void setMarketingOptIn(boolean marketingOptIn) {
        this.marketingOptIn = marketingOptIn;
    }
}
~~~

With primitive **boolean**, Java's default is **false**. With wrapper **Boolean**, the model can represent **null**, **true**, and **false**. Which empty value the binder resets to depends on property type and conversion. If domain rules need to distinguish "not yet answered" from "selected no", a wrapper or enum may fit better; verify with tests instead of guessing.

**Do not use required="true" to force the user to tick a checkbox.** Required binding checks that a value is bound under binder rules; Boolean **false** is still a Boolean value. If the business rule requires consent, check **marketingOptIn == true** explicitly in a validator or service.

### 4.2. Multiple Checkboxes Sharing One Property

Suppose the user picks amenities they want. The model uses a collection:

~~~java
public class PreferenceDraft {
    private Set<String> amenities = new LinkedHashSet<>();

    public Set<String> getAmenities() {
        return amenities;
    }

    public void setAmenities(Set<String> amenities) {
        this.amenities = amenities;
    }
}
~~~

Form:

~~~html
<input type="hidden" name="_amenities" value="visible">

<label>
    <input type="checkbox" name="amenities" value="POOL">
    Swimming pool
</label>

<label>
    <input type="checkbox" name="amenities" value="GYM">
    Gym
</label>

<label>
    <input type="checkbox" name="amenities" value="BREAKFAST">
    Breakfast
</label>
~~~

If the user picks pool and gym, the request may contain:

~~~text
_amenities=visible
amenities=POOL
amenities=GYM
~~~

If the user unchecks all of them, the request still has:

~~~text
_amenities=visible
~~~

Thanks to the marker, the binder knows the checkbox group was present on the form and can clear the previous selection rather than keeping stale items.

**Only one marker is needed for an entire checkbox group sharing a property name**—you do not need a marker per option. If each checkbox maps to a separate property, each property needs its own marker.

### 4.3. Do Not Reuse the Same Name Across Different Groups

If two independent checkbox groups both use the name **options**, the binder cannot tell which group produced which values. Use distinct property paths:

~~~text
contactChannels
bookingAmenities
notificationTypes
~~~

Each group gets its own marker and maps to the right collection on the model.

## 5. Explicitly Configured Binders and Omitted Fields

In SWF, a **view-state** can declare **<binder>** to restrict allowed properties:

~~~xml
<view-state id="preferences"
            view="booking/preferences"
            model="draft">
    <binder>
        <binding property="newsletter"/>
        <binding property="amenities"/>
        <binding property="nickname"/>
    </binder>

    <transition on="save" to="review"/>
    <transition on="back"
                to="contact"
                bind="false"
                validate="false"/>
</view-state>
~~~

An explicit binder serves two purposes:

1. Permit only declared properties to be updated from the view.
2. Clearly define the properties managed by this `view-state`.

Per the SWF 2.5.x **AbstractMvcView** API, when a view has a binder configuration, declared bindings are evaluated while constructing mappings. If a request lacks the corresponding parameter, SWF creates a special mapping that sets the property to an empty value (typically **null**). Therefore, **a field declared in the binder but absent from the request can be reset**.

This matters greatly for partial form submissions:

- If the `view-state` owns all declared fields, resetting omitted fields may be the intended behavior.
- If an Ajax request sends only part of the form, unsent fields may be wiped unintentionally.
- If a field is conditionally hidden or disabled, the binder can still treat the declared property as part of the view and reset it when no value arrives.

**A binder allowlist is not automatic PATCH semantics.** Design binders per `view-state` and clarify whether each request represents the entire form or a partial update.

### 5.1. When No Binder Is Declared

If a view has no binder configuration, SWF's MVC view creates default mappings from request parameters to matching model properties. Parameters with the marker prefix are excluded from ordinary mapping and handled as field markers.

This is flexible, yet may expose more public model properties to binding than intended. For business forms, an explicit binder usually tightens input boundaries and reduces over-posting risks.

### 5.2. Behavior Comparison

| Case | Explicit binder | No binder declared |
|---|---|---|
| Field sent with a value | Mapped per declared binding | Mapped if name matches property |
| Field has no request parameter | Empty-value mapping created for declared binding | Ordinarily no normal mapping created for that property |
| Field marker present | Represents empty/unchecked field per configuration | Excluded from normal mapping and handled as marker |
| Field outside allowlist | Not bound | May bind if parameter matches public property |
| Partial/Ajax submit | Watch out for declared fields omitted from payload | Only received parameters map, aside from markers |

Exact details vary by view type, binder implementation, and SWF version. Use HTTP integration tests with your application's actual renderer and view factory to confirm behavior.

## 6. Distinguishing Missing, Empty, and Blank

Handle these three states according to field semantics:

| State | Example request | Meaning |
|---|---|---|
| Missing | No **nickname** | Request did not send the field |
| Empty | **nickname=** | Field was sent as an empty string |
| Blank | **nickname=+++** or whitespace-only value | Field contains a string with no meaningful content |
| Explicit false | **newsletter=false** | An explicit false value was submitted |
| Marker only | **_newsletter=visible** | Field was on the form, but no selection was submitted |
| Disabled | Disabled control | Browser did not submit that control |

### 6.1. Empty Text Input

HTML:

~~~html
<label for="nickname">Display Name</label>
<input id="nickname"
       name="nickname"
       type="text"
       value="">
~~~

On submit, the browser normally sends **nickname=**. For a **String** property, the binder may assign an empty string; for numeric/date properties, conversion results depend on converters/formatters and configuration. Do not assume every empty string automatically becomes **null**.

### 6.2. Whitespace-Only Strings

Request:

~~~text
nickname=%20%20%20
~~~

This is a three-space string, distinct from an omitted parameter. If domain rules treat whitespace-only strings as empty, apply trimming/normalization and validation such as **@NotBlank**.

Do not rely on **required="true"** as the sole guard against whitespace strings if the binder does not trim values per configuration. Required binding focuses on null/empty in mapping semantics; "must contain meaningful characters" belongs to validation.

### 6.3. Explicit False vs. Unsent Parameter

For a checkbox:

~~~text
newsletter=false
~~~

is an explicitly sent parameter. Meanwhile:

~~~text
_newsletter=visible
~~~

is a marker indicating the field was on the form but unchecked. Both requests may yield the same final model state, yet their request semantics differ and may be processed differently depending on conversion.

## 7. Optional Fields vs. Required Fields

Not every omitted field is an error. Classify by business rules:

- **Mandatory input:** e.g., contact email.
- **Optional:** e.g., nickname.
- **Mandatory consent checkbox:** e.g., accepting terms of service.
- **Optional checkbox:** e.g., newsletter subscription.
- **Conditionally required field:** e.g., street address required only when choosing home delivery.
- **Fields outside the current form:** should not be bound or reset during another `view-state`'s request.

Example:

~~~xml
<view-state id="contact"
            view="booking/contact"
            model="draft">
    <binder>
        <binding property="email" required="true"/>
        <binding property="nickname"/>
        <binding property="termsAccepted"/>
        <binding property="newsletter"/>
    </binder>
    <transition on="next" to="review"/>
</view-state>
~~~

Here **email** is marked required. The remaining fields may receive empty values. However, if **termsAccepted** must be true, validate that condition in validation/service logic. **required="true" does not mean a checkbox must be checked.**

Validator example:

~~~java
public void validateContact(
        BookingDraft draft,
        ValidationContext context) {

    if (!draft.isTermsAccepted()) {
        context.getMessageContext().addMessage(
            new MessageBuilder()
                .error()
                .source("termsAccepted")
                .defaultText("You must agree to the terms to continue.")
                .build()
        );
    }
}
~~~

This follows SWF's validator convention; register the validator or validation method per your application's model/`view-state` setup. For mandatory checkboxes, check **that the business value is true**, not merely parameter presence.

## 8. Disabled, Hidden, or Conditionally Rendered Fields

### 8.1. Disabled Controls

A control with the **disabled** attribute is generally omitted from form submission. For example:

~~~html
<input type="checkbox"
       name="newsletter"
       value="true"
       disabled>
~~~

If the model currently holds **newsletter=true**, the request lacks that field. If an explicit binder manages **newsletter**, an empty-value mapping can reset the property. If the intent is to preserve the old value, avoid including that field in the current request's binding; adjust your `view-state`/binder or handling logic accordingly.

Never use `disabled` to protect sensitive values. Users can tamper with requests and inject arbitrary parameters; prices, owner IDs, and approval statuses must be fetched or verified server-side from trusted sources.

### 8.2. Fields Hidden with CSS

An input hidden via CSS that remains enabled and named is normally still submitted. This differs from a `disabled` input. Never assume a field cannot be altered merely because users cannot see it on screen.

### 8.3. Conditional Rendering

Suppose a **hasCompany** checkbox toggles visibility of a **companyName** field. When **hasCompany=false**, the UI may omit rendering the companyName input. If the `view-state` binder always declares **companyName**, the field may be set to an empty value when absent from the request.

Two design choices:

1. If **companyName** is meaningless when **hasCompany=false**, clear/reset it deliberately and enforce that invariant in the service.
2. If you want to retain the draft in case the user re-checks the box, do not let an omitted parameter wipe it automatically; use an appropriate binder/transition or partial-update pattern.

Never let data deletion depend accidentally on whether a template rendered an input tag.

## 9. Multi-Step Flows and Submit Variants

In a multi-step flow, one model can span multiple `view-state`s where each screen edits only its slice:

~~~xml
<view-state id="contact"
            view="booking/contact"
            model="draft">
    <binder>
        <binding property="email" required="true"/>
        <binding property="nickname"/>
    </binder>
    <transition on="next" to="preferences"/>
</view-state>

<view-state id="preferences"
            view="booking/preferences"
            model="draft">
    <binder>
        <binding property="newsletter"/>
        <binding property="amenities"/>
    </binder>
    <transition on="save" to="review"/>
    <transition on="back"
                to="contact"
                bind="false"
                validate="false"/>
</view-state>
~~~

Each `view-state` has its own binder managing only that screen's fields. This reduces the risk of a preferences-step request altering the email entered on the contact step.

### 9.1. Distinguishing `bind=false` from `validate=false`

These two attributes behave differently:

- **bind="false"**: skips model binding for that transition; without binding, model validation via the normal binding path also does not run.
- **validate="false"**: skips validation while **binding can still run**.

Example:

~~~xml
<transition on="back"
            to="contact"
            bind="false"
            validate="false"/>
~~~

Use this when Back purely navigates and should not bind incomplete values from the current screen. If you want to keep in-progress edits without blocking the user on validation, consider setting only **validate="false"** so binding still occurs.

Choose based on what the button means. Do not blindly skip binding on every Back event, as users may expect their typed changes to persist.

### 9.2. Save Draft Submission

A Save Draft button may allow incomplete fields. Define a dedicated transition:

~~~xml
<transition on="saveDraft"
            to="draftSaved"
            validate="false">
    <evaluate expression="draftService.saveDraft(draft)"/>
</transition>
~~~

This still permits binding because **bind** is not disabled; validation is skipped. The service must recognize this as an incomplete draft, enforce permissions, and save only valid fields per the draft contract. Never use **validate="false"** to bypass security checks or invariants required for final submission.

## 10. Markers with Select and Radio Controls

Field markers are not only for checkboxes. The **AbstractMvcView** API describes markers for fields that can be empty, including checkboxes and select options.

### 10.1. Single-Select

~~~html
<input type="hidden" name="_deliveryMode" value="visible">

<select name="deliveryMode">
    <option value="">-- Choose delivery mode --</option>
    <option value="DELIVERY">Home delivery</option>
    <option value="PICKUP">Counter pickup</option>
</select>
~~~

If the user picks the empty option, the request includes **deliveryMode=**. If the control sends no parameter, a marker lets the binder detect the field was present and reset it. Distinguish an empty option from a field never rendered at all.

### 10.2. Radio Group

~~~html
<input type="hidden" name="_contactMethod" value="visible">

<label>
    <input type="radio" name="contactMethod" value="EMAIL">
    Email
</label>

<label>
    <input type="radio" name="contactMethod" value="PHONE">
    Phone
</label>
~~~

If no radio button is chosen, the marker can still be submitted to show the field appeared with no choice selected. If a radio choice is mandatory, validation must require a valid value.

### 10.3. Multi-Select

A multi-select may send no values when the user deselects everything. A marker distinguishes "opened form and deselected all" from "field excluded from request." Test against your actual renderer, browser, and binder configuration before relying on it for persisted state.

## 11. Security Notes When Binding Checkboxes and Hidden Fields

Checkboxes represent user choices, **not authorization mechanisms**.

Never treat the following fields as trustworthy proof:

- **isAdmin**
- **approved**
- **ownerId**
- **tenantId**
- **price**
- **isPaid**
- **termsAcceptedAt** if the timestamp is client-supplied

Users can append parameters or alter hidden inputs. A binder allowlist only restricts which properties bind from the view; services must still verify identity, permissions, and data state.

Example of what NOT to declare:

~~~xml
<binder>
    <binding property="customerName"/>
    <binding property="adminApproved"/>
    <binding property="price"/>
</binder>
~~~

if the last two fields are server-determined. Separate form DTOs from domain entities and bind only fields users are authorized to edit.

For terms consent, record both the **terms version** and a server-generated timestamp upon confirmation. Do not trust **termsAccepted=true** unless the request passes proper verification and server-side recording.

## 12. Testing Checkboxes and Empty Field States

Testing only a checked checkbox is not enough. You must test unchecking after the model already holds `true`, as that is where stale data bugs hide.

| ID | Initial value | Request | Expectation to verify |
|---|---|---|---|
| C01 | **newsletter=false** | Marker + **newsletter=true** | Property becomes true |
| C02 | **newsletter=true** | Only marker **_newsletter** | Property resets to type's empty value |
| C03 | **newsletter=true** | No marker, no field | Follows binder config; do not assume user unchecked |
| C04 | **nickname="Lan"** | **nickname=** | Property receives empty value per converter/binder |
| C05 | **nickname="Lan"** | Missing **nickname**, explicit binder declares it | Verify SWF empty-value mapping |
| C06 | **nickname="Lan"** | Missing **nickname**, no binder config | Property usually not mapped from missing param |
| C07 | **newsletter=true** | Disabled field, no marker | Check reset/retention risk per binder |
| C08 | **amenities={POOL,GYM}** | Marker **_amenities** without **amenities** | Collection resets per binder mechanism |
| C09 | **termsAccepted=false** | Marker present, checkbox unchecked | Validation must reject if terms are mandatory |
| C10 | **newsletter=true** | Ajax sending only email | Must not accidentally wipe newsletter |
| C11 | Field outside allowlist | Extra **adminApproved=true** sent | Property is not bound |
| C12 | Whitespace-only field | **nickname=%20%20** | Validation enforces app's blank rules |

### 12.1. Flow Tests

Use flow execution tests to verify how the binder handles events:

1. Start the flow and enter the preferences `view-state`.
2. Initialize the model with **newsletter=true**.
3. Signal the `save` event with request parameters containing only **_newsletter=visible**.
4. Verify the property resets per the binder's empty-value policy.
5. Repeat with **newsletter=true** and marker to verify the checked state.
6. Repeat with a request lacking both marker and field to observe differences between explicit and default binders.
7. Verify validation messages when **termsAccepted** is unchecked.

Never call setters directly and conclude checkbox binding works. You must send **request parameters through flow view binding**.

### 12.2. HTTP Integration Tests

Use Spring MVC tests or servlet integration tests with a real session and flow execution URL:

~~~java
// Pseudocode: helpers must extract the action URL from the SWF-rendered view.
MvcResult page = mvc.perform(get("/booking/preferences"))
        .andReturn();

MockHttpSession session = sessionOf(page);
String actionUrl = flowExecutionUrlFrom(page);

// User unchecks newsletter: marker is present,
// checkbox value is absent.
MvcResult response = mvc.perform(
        post(actionUrl)
            .session(session)
            .param("_newsletter", "visible")
            .param("_eventId_save", ""))
        .andReturn();
~~~

This is pseudocode showing the request shape; **sessionOf** and **flowExecutionUrlFrom** are application helpers you write. If CSRF is enabled, include a valid CSRF token. With JSP, **MockMvc** may not render full HTML; when verifying that hidden markers actually render, use a servlet test environment with view rendering or browser tests.

### 12.3. Inspecting Rendered HTML

Open DevTools → Network and inspect request payloads when:

- A checkbox is checked.
- A checkbox is unchecked.
- All checkboxes in a group are unchecked.
- A control is disabled.
- A field is conditionally hidden.
- An Ajax request submits only a subset of fields.

Do not judge solely by control states on screen. The **actual HTTP payload** reveals what parameters the server receives.

## 13. Common Errors and How to Handle Them

### 13.1. Unchecking a Checkbox Leaves the Model `true`

**Likely causes:** HTML omits the marker, field marker prefix mismatches, marker is disabled, or hidden marker is outside the form.

**Fix:** confirm **_field** is in the request, check the view factory's prefix, and re-test starting from `true` in the model.

### 13.2. Checkbox Gets Reset Even Though the User Didn't Touch It

**Likely causes:** explicit binder manages the field while the current request omits it; partial submit or disabled control.

**Fix:** split binders by `view-state`, keep non-form fields out of the current binder, or design an explicit partial-update contract. Never remove a field from the binder solely to mask a bug without checking security/allowlist rules.

### 13.3. Marker Binds to the Model as an Ordinary Field

**Likely causes:** custom view factory disabled field markers, changed prefix, or view does not use the expected SWF MVC view implementation.

**Fix:** inspect **fieldMarkerPrefix** and view factory; add tests verifying markers never populate unintended properties.

### 13.4. Required Checkbox Passes When Unchecked

**Cause:** **required="true"** is not equivalent to requiring Boolean `true`. `false` is still non-null.

**Fix:** use a validator checking `true`, attach a field message, and test marker-only requests.

### 13.5. Previous Selections Remain After Unchecking Every Box

**Likely causes:** checkbox group lacks a marker, binder does not see the group was submitted empty, or template emits the marker only when an option is selected.

**Fix:** place one marker for the entire group outside the options loop so it is always submitted with the form.

### 13.6. Ajax Wipes Fields Omitted from the Payload

**Likely cause:** explicit binder creates empty-value mappings for declared bindings absent from the request.

**Fix:** bind only fields included in the partial request, use an appropriate transition, or separate the `view-state`/binder for Ajax actions. Avoid reusing a full-form binder for partial-payload requests.

### 13.7. Disabled Field Treated as User Unchecking It

**Likely cause:** control submits no value, yet binder still manages the property or a marker is still sent.

**Fix:** decide explicitly whether disabled means retain value, clear value, or forbid changes. Enforce that decision server-side rather than relying on browser omission.

## 14. Practice Exercise: Service Preferences Form

Build a two-step service registration flow:

~~~text
contact → preferences → review → submitted
~~~

Model:

~~~java
public class ServiceDraft implements Serializable {
    private String email;
    private boolean newsletter;
    private Set<String> channels = new LinkedHashSet<>();
    private String nickname;
    private boolean termsAccepted;

    // Getters/setters for properties.
}
~~~

Requirements:

1. On the **preferences** state, render the newsletter checkbox.
2. Use marker **_newsletter** so the server detects when the user unchecks it.
3. Build a **channels** checkbox group with EMAIL, SMS, and APP using a single **_channels** marker.
4. Make nickname optional; test **nickname=**, whitespace strings, and a request omitting the parameter.
5. Require **termsAccepted** to be true using a validator rather than only **required="true"**.
6. Configure the binder to allow only properties belonging to the preferences screen.
7. Send a partial request containing only newsletter and observe which fields reset when the binder declares multiple bindings.
8. Add a Back button with **bind="false" validate="false"** and a Save Draft button with binding enabled and validation disabled.
9. Write a test where the model starts with `newsletter=true` and a marker-only request resets it.
10. Try disabling the field marker prefix in a test environment and note the difference.
11. Confirm the server never relies on hidden inputs to decide permissions or approval status.

### Review Questions

**1. Why do unchecked checkboxes normally omit their request parameter?** Because per HTML rules, checkboxes are submitted only when checked.

**2. What problem do field markers solve?** They inform the binder that the field belonged to the current form even when no checkbox value was sent, allowing the property to reset.

**3. What is the default marker prefix in SWF MVC 2.5.x?** An underscore **_**, e.g. **_newsletter**.

**4. Must a marker's value be `true`?** No. The binder checks marker existence and does not treat its value as a business selection.

**5. Is `nickname=` the same as omitting `nickname`?** No. One request carries the parameter with an empty string; the other lacks the key.

**6. Why is `required="true"` not enough to force a checkbox to be checked?** Because Boolean `false` is not null; validation must check the `true` condition.

**7. Why can an explicit binder erase fields in an Ajax partial submit?** Because the SWF MVC view can create empty-value mappings for declared bindings whose parameters are absent from the request.

**8. Are hidden fields more trustworthy than checkboxes?** No. Users can modify any client-side parameter; the server must verify data and authorization.

## 15. Pre-Deployment Checklist

- [ ] Identified which fields are single checkboxes, checkbox groups, radios, selects, and optional text inputs.
- [ ] Distinguished missing, empty, blank, explicit false, and marker-only.
- [ ] Checkboxes that need uncheck detection have matching field markers.
- [ ] HTML marker prefixes match the SWF MVC view factory configuration.
- [ ] Markers are submitted even when all checkboxes in a group are unchecked.
- [ ] Only one marker is used per collection property shared by multiple checkboxes.
- [ ] Binder allowlist contains only properties permitted for updates in that `view-state`.
- [ ] Checked the impact of explicit binding when fields are omitted from requests.
- [ ] Partial/Ajax submissions do not accidentally wipe fields outside the payload.
- [ ] Disabled/hidden fields have clear retain, clear, or ignore policies.
- [ ] `required="true"` is not confused with validating Boolean `true`.
- [ ] Model uses appropriate types when needing to distinguish null, false, and unanswered.
- [ ] Validation handles whitespace strings and conditional rules.
- [ ] Back/Cancel/Save Draft use suitable `bind`/`validate` settings.
- [ ] Tests cover checked, unchecked, marker-only, missing, empty, blank, and partial requests.
- [ ] Services do not trust hidden fields or client data as authorization proof.

**Remember:** Unchecked checkboxes normally **send no parameter**; field markers let SWF recognize that a control was rendered with no selection. An empty parameter, a completely absent parameter, and a marker-only field are three distinct requests. Combining matching-prefix markers, per-`view-state` binders, and business validation prevents checkbox data from sticking or wiping unexpectedly across multi-step Spring Web Flow journeys.

### References

- [Spring Web Flow 2.5.1 Reference — Binding to a model, specifying bindings and required checks](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/)
- [Spring Web Flow 2.5.x API — AbstractMvcView#setFieldMarkerPrefix](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/mvc/view/AbstractMvcView.html)
- [Spring Web Flow 2.5.1 API — MvcViewFactoryCreator](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html)
- [Spring Framework API — WebDataBinder field markers](https://docs.spring.io/spring-framework/docs/6.0.21/javadoc-api/org/springframework/web/bind/WebDataBinder.html)
