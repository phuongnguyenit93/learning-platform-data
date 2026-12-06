# Disabling Validation for an Event with validate=false

> **Chapter:** Data Validation  
> **Module:** SPRING_WEB_FLOW

In the **SPRING_WEB_FLOW** module, you learn how to model multi-step web journeys with states, events, transitions, and subflows; organize form binding, validation, scopes, and sessions; integrate Spring Web Flow with Spring MVC; and test and recover flows on errors. In the **Data Validation** chapter, this lesson focuses on a common scenario: a user is filling out a form and wants to leave the screen via an action like Cancel or Back, even though the current fields are invalid.

Spring Web Flow lets you configure **validate="false"** on a `view-state` transition to skip the validation step associated with that transition. This allows a navigation event such as `cancel` to proceed without requiring the form to be valid. Disabling validation must be tied to the right event and intent; operations that save or confirm business data must still validate data at the proper place.

## Objectives

After this lesson, you will be able to:

- Explain what `validate` on a `view-state` transition does.
- Configure `validate="false"` for a specific event such as `cancel` or `back`.
- Distinguish skipping validation for an event from the overall binding and business-check processes.
- Design separate branches for saving data and leaving the form.
- Test valid data, invalid data, and cancellation scenarios.
- Avoid using `validate="false"` to hide errors or bypass business invariants.

## 1. Why disable validation for an event?

Imagine a user opens a booking edit screen. They change a date, clear a required field, and then realize they want to cancel. When they click Cancel, the application needs to return to the previous screen or discard the edits in progress.

If the Cancel event triggers validation just like the Save event, the user gets stuck on the form because the required field is empty. That makes for a poor experience: cancelling does not need newly entered data to satisfy validation rules to execute.

We must distinguish the intent of each event:

| Event | Intent | Does the form need validation? |
|---|---|---|
| **save** | Save changes | Yes, because data must be valid before saving. |
| **continue** | Move to the next step | Usually yes, if the next step depends on the entered data. |
| **cancel** | Discard changes and leave form | Usually no form validation is needed. |
| **back** | Return to the previous step | Depends on business rules; validation may be unnecessary when simply leaving the screen. |
| **preview** | Preview data | Depends on whether previews allow incomplete data. |

Validation checks data against rules configured for the `view-state` or model. It fits events that use that data to continue the business workflow. An event whose sole purpose is leaving the screen can be designed to skip this validation step.

## 2. Configuring validate="false" on a transition

The **validate** attribute is placed directly on a `view-state` transition. Example:

~~~xml
<view-state id="editBooking" model="booking">
    <transition on="save" to="reviewBooking"/>
    <transition on="cancel" to="bookingDetails" validate="false"/>
</view-state>
~~~

In this example:

- When receiving **save**, the flow takes the default transition with `view-state` validation. If data is invalid, the flow keeps the user on the edit screen and shows errors.
- When receiving **cancel**, the transition has **validate="false"**, so validation for this transition is skipped and the flow moves to **bookingDetails**.

This attribute belongs to a transition. Do not put it on HTML buttons, do not put it on an `action-state`, and do not treat it as a global flag turning off validation for the entire flow.

If `validate` is omitted, the transition uses the default validation behavior of the `view-state` and related configuration. In the snippet above, we only specify an exception for `cancel`; `save` continues following normal validation rules.

### Form sending the corresponding event

The view must send the exact event ID declared in the flow:

~~~html
<form method="post">
    <label for="date">Booking date</label>
    <input id="date" name="date" type="date"/>

    <label for="guestCount">Guest count</label>
    <input id="guestCount" name="guestCount" type="number"/>

    <button type="submit" name="_eventId_save" value="save">
        Save
    </button>

    <button type="submit" name="_eventId_cancel" value="cancel">
        Cancel
    </button>
</form>
~~~

The HTML snippet is simplified to illustrate the two events. In a real application, the form submits to the current flow execution URL and fields bind per the `view-state` setup. What matters is that the event ID sent by the button matches the **on** value in the flow definition.

If the Cancel button accidentally sends `save`, the validated transition is selected instead. When troubleshooting, inspect the request payload in Developer Tools to verify the actual event sent.

## 3. What does validate="false" affect?

Understand the exact scope of this attribute to avoid wrong assumptions.

**validate="false" instructs Spring Web Flow to skip the validation step tied to that transition.** It does not disable all data processing during the request.

| Mechanism | Automatically disabled by validate="false"? | Explanation |
|---|---|---|
| Validation of `view-state`/transition | Yes, for the marked transition | This is the primary effect of the attribute. |
| Form submission and request handling | No | The browser still submits a request to trigger the event. |
| Form binding / type conversion | Do not assume it is disabled | Binding depends on the binder and view lifecycle; check separately if inputs have type conversion errors. |
| Validation in business services | No | Services still run any checks called by code. |
| Access permission checks | No | Authorization must still execute on the server. |
| Database constraints | No | Constraints and transactions still apply per persistence configuration. |

For example, suppose the user enters text in a numeric field and clicks Cancel. `validate="false"` skips validation on the Cancel transition, but you should not assume all type-conversion errors during binding vanish. Exact binding behavior depends on how the `view-state` and binder handle the request.

Similarly, if an action on the Cancel transition invokes a delete service, permission checks and business rules inside that service must still run. `validate="false"` is neither a security mechanism nor a way to bypass data invariants.

## 4. Separating Save and Cancel branches in the same view-state

A sound design clearly separates two intents:

- Save: data must be valid before invoking persistence logic.
- Cancel: leave the form or restore prior state without requiring current inputs to be valid.

Example flow:

~~~xml
<view-state id="editProfile" model="profile">
    <transition on="save" to="saveProfile"/>
    <transition on="cancel" to="profileDetails" validate="false"/>
</view-state>

<action-state id="saveProfile">
    <evaluate expression="profileService.save(flowScope.profile)"/>
    <transition on="success" to="profileDetails"/>
    <transition on="error" to="editProfile"/>
</action-state>
~~~

Execution flow:

1. The user opens `view-state` **editProfile**.
2. The user edits fields.
3. If they click **save**, the `view-state` runs configured validation. When valid, the flow transitions to `action-state` **saveProfile**.
4. The action calls the service to save data and returns an outcome.
5. If they click **cancel**, the transition marked `validate="false"` lets the flow leave the form without running validation for that transition.

This example illustrates the control structure. Managing the `profile` object, transactions, and restoring data on cancel must be implemented per application requirements. In particular, if the form directly mutates an object shared in flow scope, Cancel might not automatically restore old values. To cancel cleanly, use a form/model copy or restore initial state to discard unsaved edits.

### Cancelling does not mean deleting saved data

A `cancel` event usually means discarding unsaved edits from the current session. It should never call the same persistence action as `save`. If business logic needs to delete an existing record, model a separate event and delete action with proper confirmation and authorization checks.

## 5. Using validate="false" for back or close

Some multi-step flows allow returning to a previous step even when the current form is incomplete. For example, a user entering a shipping address wants to go back to change the delivery method.

~~~xml
<view-state id="enterAddress" model="addressForm">
    <transition on="continue" to="reviewAddress"/>
    <transition on="back" to="chooseDelivery" validate="false"/>
</view-state>
~~~

The `back` event is exempted from transition validation because its goal is navigation. However, whether to retain already-entered data must be decided explicitly.

Two common behaviors exist:

- **Keep draft:** retain temporary inputs so the user can return to the form and continue.
- **Discard changes:** restore data from the original record or create a fresh form when returning.

Do not let `validate="false"` implicitly dictate data lifecycle behavior. Explicitly define model lifecycle, scope, and write boundaries.

## 6. Avoid disabling validation for events needing valid data

Do not put `validate="false"` on every transition just so users see fewer error messages. The following example can be dangerous:

~~~xml
<view-state id="editPayment" model="paymentForm">
    <transition on="submit" to="chargePayment" validate="false"/>
</view-state>
~~~

If the `chargePayment` action relies on entered fields without validating them itself, missing or malformed data can enter the payment pipeline. `view-state` validation is a valuable safeguard; bypassing it requires an explicit alternative validation design.

For events performing business operations, keep validation enabled or explicitly invoke the matching validator before executing the action. Critical rules must be protected in the service layer, because clients can send requests outside the expected UI flow.

A useful categorization:

| Event group | Examples | Design approach |
|---|---|---|
| Leaving the form | `cancel`, `close`, `back` | Can use `validate="false"` if form data is not needed. |
| Submitting data for processing | `save`, `submit`, `confirm` | Keep validation and business checks enabled. |
| Decisions on incomplete data | `preview`, `calculateDraft` | Define which fields are required; consider dedicated validators or draft branches. |
| Sensitive actions | `pay`, `approve`, `delete` | Enforce data validity, permissions, and business conditions on the server. |

## 7. Handling data and recovery when the user cancels

A common pitfall is that form data is already bound into the model before the flow executes a transition. If the user clicks Cancel, unsaved data may remain inside the object held by the flow.

Suppose flow scope holds a `Booking` object:

~~~java
Booking booking =
    (Booking) context.getFlowScope().get("booking");
~~~

If the view binds directly to `booking`, user-entered values can mutate this object during form processing. On cancel, merely transitioning back to an earlier state does not restore previous values.

A safer design uses a dedicated form object:

~~~java
Booking original =
    bookingService.findById(bookingId);

BookingForm form = BookingForm.from(original);

context.getFlowScope().put("originalBooking", original);
context.getFlowScope().put("bookingForm", form);
~~~

On save, the service receives the form, revalidates data, and updates the record in a transaction. On cancel, the flow can drop `bookingForm` or recreate it from `originalBooking`. Never overwrite a business record solely because a user edited fields in the UI.

Example cancellation handling inside an action:

~~~java
public Event cancelEdit(RequestContext context) throws Exception {
    context.getFlowScope().remove("bookingForm");
    return success();
}
~~~

This illustrates removing a draft from scope. Exact APIs and where actions live depend on your application's flow definition. If the form lives in view scope or conversation scope, clean up the scope holding the data.

## 8. Testing transitions with validate="false"

Test each event's behavior—do not merely check that XML contains `validate="false"`.

| Scenario | Action | Expected result |
|---|---|---|
| Save with valid data | Fill all fields and click Save | Validation passes; flow moves to save action. |
| Save with invalid data | Leave a required field blank and click Save | Flow stays on form and displays errors. |
| Cancel with invalid data | Leave a required field blank and click Cancel | Cancel transition executes without running validation for that transition. |
| Back with incomplete data | Click Back | Flow returns to previous state per design. |
| Cancel after editing form | Edit fields then click Cancel | Saved record is not unintentionally updated; draft is kept or discarded as required. |
| Request sends wrong event | Form sends event not matching transition | Flow does not follow expected cancel branch; inspect event name and request payload. |
| Unauthorized user | Send cancel or save from an unauthorized account | Permission checks still execute on the server. |

### Checking in the browser

Open Developer Tools and select the Network tab. For each action, verify:

1. The request targets the current flow execution URL.
2. The payload contains the expected event ID, such as **_eventId_cancel** or **_eventId_save**.
3. The response and resulting page match the intended transition.
4. On Cancel, no unintended save action runs.
5. On Save, validation errors display when data is invalid.

If Cancel is still blocked, verify the transition has the right event ID and belongs to the right `view-state`. If Cancel succeeds yet data still mutates, inspect binding, the model, and scopes. If Save proceeds despite invalid data, inspect default validation, configured validators, and whether the action/service checks business rules.

### Flow integration testing

Use the Spring Web Flow test fixtures for your project version to start the flow, send events, and inspect the resulting state. A thorough test should verify both whether the validator ran and the target state after the event.

Do not assert only that `cancel` reaches the next state. Populate invalid data that would trigger the validator, send `cancel`, and assert the flow still leaves the `view-state`. Then send `save` with the same invalid data to confirm validation still blocks moving forward.

## 9. Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cancel still shows validation errors | Submitted event is not the one with `validate="false"` | Check event name in form and transition `on` attribute. |
| Added `validate="false"` with no effect | Attribute placed on wrong transition or wrong `view-state` | Place attribute on the exact transition handling the exempted event. |
| Save no longer validates data | `validate="false"` accidentally applied to save transition | Re-enable validation for save and check validator. |
| Data still changed after Cancel | Form binding updated shared model | Use a dedicated form object or restore a snapshot on cancel. |
| Cancel still hits conversion errors | Binding/conversion can run independently of validation | Check binder, data types, and `view-state` request handling. |
| Service still saves on Cancel | Both events call write logic or wrong action invoked | Separate cancel branch from save action and inspect logs. |
| Users can bypass business rules | Relying solely on view validation | Enforce invariants and permissions in server-side services. |

When investigating, trace in order: actual event submitted, selected transition, `view-state` validation, model binding, and invoked action/service. This pinpoints which processing stage caused the wrong behavior.

## 10. Design checklist

- [ ] Place `validate="false"` only on transitions that genuinely need to skip validation.
- [ ] Event IDs in views match `on` attributes on transitions.
- [ ] `save`/`submit`/`confirm` events remain appropriately validated.
- [ ] `cancel`/`back` events only navigate and never invoke write actions by mistake.
- [ ] Validation is clearly distinguished from form binding and type conversion.
- [ ] Draft retention or discard behavior when leaving the form is explicitly defined.
- [ ] Services still validate data, permissions, and business invariants.
- [ ] Tested `cancel` with invalid data.
- [ ] Tested `save` with invalid data to confirm validation still works.
- [ ] Verified requests, responses, states, and data effects in a browser or integration test.

## Conclusion

**validate="false"** lets a `view-state` transition skip the validation step tied to that transition. It is the right choice for navigation events such as `cancel` or `back` when form data is incomplete. Scope it to the right events, keep validation on actions requiring valid data, manage drafts explicitly on cancel, and always enforce business checks and authorization on the server.
