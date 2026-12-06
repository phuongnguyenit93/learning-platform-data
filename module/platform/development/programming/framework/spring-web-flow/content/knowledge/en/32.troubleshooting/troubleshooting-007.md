# Validation Not Running or Blocking Back Events Unintentionally

A booking wizard has steps for selecting a room, entering guest details, and confirming. Users click **Continue** to validate input and move to review, or click **Back** to change their selection. If validators do not run, bad data leaks through. If validation runs even on Back, users get stuck on the current screen because an optional or unfinished field is incomplete.

In Spring Web Flow, form validation is tied to postbacks from a **`view-state` declaring a `model`**. Web Flow binds request data into the model first and then runs configured validators, unless the event/transition instructs it to skip validation. During diagnosis, determine the submitted event, active state, bound model, discovered validator, and the transition's **`validate`** or **`bind`** attributes.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_WEB_FLOW** module, focusing on two symptoms: validation not running and validation blocking Back/Cancel unexpectedly.

After this lesson, you will be able to:

- Distinguish binding/conversion errors from model validation errors.
- Inspect the `view-state`, `model` expression, and submitted event.
- Fix `LocalValidatorFactoryBean` wiring in `flow-builder-services`.
- Verify `validate<StateId>` naming conventions and `<model>Validator` beans.
- Use `ValidationContext`, `MessageContext`, and validation groups properly.
- Configure `validate="false"` for Back and `bind="false"` for Cancel.
- Spot when Back is still blocked by binding errors or transition actions.
- Build a test matrix covering Next, Back, Cancel, and invalid input.

## 1. Identify Symptoms Before Editing Configuration

Not every form error comes from the same validator. Classify what you observe first:

| Symptom | First Possibility to Check |
| --- | --- |
| Clicking Next does not enforce `@NotBlank` or `@Size` | Bean Validation validator is not wired into flow builder, or validation is suppressed |
| Model defines `validateEnterDetails()`, yet method never runs | `view-state` ID, model, or method signature does not match convention |
| Validator bean is never invoked | Wrong bean name, bean outside flow's Spring context, or unrecognized method signature |
| Clicking Back still shows business errors | Back transition lacks `validate="false"` or submitted event is not actually Back |
| Back has `validate="false"`, yet user stays on form | Binding/conversion/required check or transition action is still blocking |
| Server records errors, yet page shows none | View fails to render field errors/`MessageContext` or message code is missing |
| Only some steps get validated | State-specific validation method, validation group, or `validation-hints` mismatch |
| Validator runs twice | Both Bean Validation and convention validation run, or both default and state-specific methods fire |

**Never start by disabling all validation.** First pinpoint whether the issue sits in binding, model validation, transition actions, or error message rendering.

## 2. Understand the Exact `view-state` Processing Order

For a `view-state` with a `model`, an event postback typically follows these steps:

1. Web Flow receives the request and resolves the active execution and state.
2. The view adapter decodes the event, e.g., `next`, `back`, or `cancel`.
3. Unless binding is suppressed, Web Flow binds permitted request fields into the model.
4. Binding performs type conversion and binder `required` checks.
5. Unless validation is suppressed, Web Flow runs configured model validators.
6. If binding/validation produces errors, the `view-state` re-renders for the user to correct.
7. If allowed to proceed, Web Flow processes the matching transition; transition actions may accept or reject leaving the state.
8. Once accepted, the flow moves to the target state.

```mermaid
flowchart TD
    A["POST from view-state"] --> B["Resolve event and model"]
    B --> C{"Transition has bind=false?"}
    C -->|Yes| H["Skip binding and model validation"]
    C -->|No| D["Bind request into model"]
    D --> E{"Binding / conversion / required pass?"}
    E -->|No| R["Record binding error, re-render view"]
    E -->|Yes| F{"Transition has validate=false?"}
    F -->|Yes| H
    F -->|No| G["Run model validation"]
    G --> I{"Any validation errors?"}
    I -->|Yes| R
    I -->|No| J["Process transition for event"]
    H --> J
    J --> K["Execute transition actions"]
    K --> L{"Action allows leaving state?"}
    L -->|No| R
    L -->|Yes| M["Move to target state"]
```

This diagram explains why `validate="false"` does not always unblock Back: it skips **model validation**, while binding still runs. If a date/number string fails to parse or a `required="true"` binding receives an empty string, the request still stops at the binding stage.

## 3. Why Validation Fails to Run

### 3.1. `view-state` Does Not Declare `model`

Web Flow does not automatically run model validation just because an HTML page has inputs. The state must specify an object as `model`:

```xml
<var name="booking" class="com.example.booking.Booking" />

<view-state id="enterBookingDetails"
            view="booking/enterDetails"
            model="booking">
    <transition on="next" to="reviewBooking" />
</view-state>
```

Check:

- Does `model="booking"` match an existing variable/attribute?
- Is the model created before the `view-state` receives a postback?
- Is the model the exact type expected by constraints/validators?
- Does the view post to the current execution URL and signal a real event?

Without a `model` on the state, model-bound validation in the `view-state` lifecycle will not trigger automatically. Declare `model` or handle request validation explicitly in an action.

### 3.2. Bean Validation Validator Not Configured for the Flow

Putting annotations on the model class is not enough. Spring Web Flow needs a validator wired into `flow-builder-services`. XML configuration usually wires `LocalValidatorFactoryBean`:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location
            id="booking"
            path="/WEB-INF/flows/booking/booking.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services id="flowBuilderServices"
                               validator="validator" />

<bean id="validator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean" />
```

Once configured, the validator runs on the model after data binding. Check:

- Does `flow-registry` reference the declared `flow-builder-services`?
- Is the `validator` bean created in the Spring context used by `FlowBuilder`?
- Is a Bean Validation provider on the classpath?
- Do constraint imports match the namespace of your application version?

With Spring Web Flow 3.x on Spring Framework 6, use Jakarta Validation (`jakarta.validation.*`). Legacy Web Flow 2.x apps may use Java EE Validation (`javax.validation.*`). Never mix `javax.validation` annotations with a `jakarta.validation`-only provider, or vice versa.

Example model:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

public class Booking {
    @NotBlank
    private String guestName;

    @Positive
    private Integer guestCount;

    // Getters and setters
}
```

If the provider ignores annotations due to a namespace/version mismatch, the model binds normally yet constraints never fire.

### 3.3. Convention Validation Method Has Wrong Name or Signature

Web Flow supports validation methods directly on the model. The method name combines prefix `validate` with the **current `view-state` ID**.

Example state:

```xml
<view-state id="enterBookingDetails"
            model="booking"
            view="booking/enterDetails">
    <transition on="next" to="reviewBooking" />
</view-state>
```

The method on the model must be named `validateEnterBookingDetails`:

```java
import org.springframework.binding.validation.ValidationContext;
import org.springframework.binding.message.MessageBuilder;

public class Booking {
    private LocalDate checkIn;
    private LocalDate checkOut;

    public void validateEnterBookingDetails(ValidationContext context) {
        if (checkIn == null || checkOut == null) {
            return;
        }
        if (!checkOut.isAfter(checkIn)) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .source("checkOut")
                    .defaultText("Check-out date must be after check-in date.")
                    .build()
            );
        }
    }
}
```

Common mistakes:

- Naming it `validateBookingDetails` when the state ID is `enterBookingDetails`.
- Wrong casing on the state ID portion of the method name.
- Non-public method visibility.
- Placing the method on another class while expecting Web Flow to discover it on the model.
- Using parameter types Web Flow does not recognize.
- Having multiple objects in scope and placing the method on an object other than the `view-state`'s `model`.

The method name depends on the **state receiving the postback**, not the event (`next`, `back`) or the target state. If the user clicks Back from `chooseAmenities`, any convention method invoked corresponds to `chooseAmenities`, not the state the transition returns to.

### 3.4. Validator Bean Misnamed or Not Managed by Spring

Validation logic can be separated from the model into a validator bean. For model expression `booking`, the convention bean name is `bookingValidator`:

```java
import org.springframework.stereotype.Component;
import org.springframework.binding.validation.ValidationContext;
import org.springframework.binding.message.MessageBuilder;

@Component("bookingValidator")
public class BookingValidator {

    public void validateEnterBookingDetails(
            Booking booking, ValidationContext context) {
        if (booking.getGuestCount() != null
                && booking.getGuestCount() > 8) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .source("guestCount")
                    .defaultText("Each booking allows at most 8 guests.")
                    .build()
            );
        }
    }
}
```

Check:

- Is the model expression `booking`? If the model is `bookingForm`, the convention bean name follows that model expression.
- Is the bean picked up by component scanning or declared in XML?
- Does the bean name follow lower-camelCase convention, e.g., `bookingValidator`?
- Is the method `public` and accepting the model plus `ValidationContext`?
- Is the validator's package covered by component scanning?

If a validator class exists in source code without being registered as a Spring bean, Web Flow cannot discover it by convention.

### 3.5. Placing Validators in the Wrong Layer or Confusing with Transition Actions

Model validation and transition actions serve different roles:

| Component | When It Runs | Purpose |
| --- | --- | --- |
| Bean Validation / method validator | During `view-state` postback lifecycle | Validate model before transition |
| Transition action | When an event matches the transition | Perform checks/actions tied to leaving the state |
| `action-state` | When flow enters `action-state` | Execute business logic and route by outcome |
| Client-side validation | In the browser | UX convenience; never replaces server checks |

If logic lives only inside a transition action, do not expect it to run as a validator across all events. Conversely, validators only execute during postbacks; they do not run on an initial GET render or when no view event is signaled.

### 3.6. Mismatched Validation Groups or `validation-hints`

Bean Validation can use groups to check only fields belonging to the current step. If constraints belong to a specific group and the flow does not pass that group, those constraints do not run.

```java
import jakarta.validation.constraints.NotBlank;

public class CheckoutForm {
    public interface ContactStep {}
    public interface PaymentStep {}

    @NotBlank(groups = ContactStep.class)
    private String email;

    @NotBlank(groups = PaymentStep.class)
    private String cardHolder;
}
```

The flow specifies hints per state:

```xml
<view-state id="contact"
            model="checkoutForm"
            validation-hints="'ContactStep'">
    <transition on="next" to="payment" />
</view-state>

<view-state id="payment"
            model="checkoutForm"
            validation-hints="'PaymentStep'">
    <transition on="confirm" to="completed" />
</view-state>
```

`validation-hints` is an expression resolved by `ValidationHintResolver` into validation groups. The default resolver can locate inner classes on the model or resolve fully qualified class names. Check:

- Does the constraint declare the right `groups`?
- Does `validation-hints` resolve to the intended group?
- Are there casing or package typos in the group name?
- Are you expecting the `Default` group to run when constraints only belong to a custom group?

Constraints without `groups` belong to `Default`. Passing only a custom group without `Default` skips default constraints. Design groups and hints around each step's contract and test every state.

### 3.7. Validation Ran, Yet Errors Do Not Appear on the View

Sometimes validators do execute and record errors in `MessageContext`, yet the UI displays nothing:

- The JSP lacks `<form:errors>` for the field.
- The view only displays global errors while the validator attached the error to a specific property.
- The message code is missing from the message bundle.
- The view renders a different model than the one validated.
- An Ajax fragment re-renders, and the error banner sits outside that fragment.

Example JSP:

```jsp
<form:form modelAttribute="booking">
    <form:input path="guestName" />
    <form:errors path="guestName" cssClass="error" />
    <form:input path="guestCount" />
    <form:errors path="guestCount" cssClass="error" />
</form:form>
```

For global errors added to `MessageContext`, the view also needs a global message summary block. Inspect `MessageContext`/binding results before concluding the validator never ran.

## 4. Why Does Validation Block Back?

By default, transitions from a `view-state` with a `model` execute binding and validation. If the user clicks Back while a field is incomplete, validation can block leaving the state.

Configuration that blocks Back:

```xml
<view-state id="chooseAmenities"
            view="booking/chooseAmenities"
            model="booking">
    <transition on="proceed" to="reviewBooking" />
    <transition on="back" to="enterBookingDetails" />
</view-state>
```

The `back` transition does not suppress validation. If the model fails constraints, the user cannot navigate back.

### 4.1. Use `validate="false"` When Back Must Keep Input

Standard configuration for a Back button:

```xml
<view-state id="chooseAmenities"
            view="booking/chooseAmenities"
            model="booking">
    <transition on="proceed" to="reviewBooking" />
    <transition on="back"
                to="enterBookingDetails"
                validate="false" />
</view-state>
```

`validate="false"` means:

- Binding still runs.
- Model validation is skipped for the `back` event.
- The Back transition succeeds unless binding or downstream steps report an error.

This is the right choice when users go back and expect values already typed on the current screen to be retained.

### 4.2. Use `bind="false"` When Cancel Should Discard In-Progress Input

If the user clicks Cancel and partial input should not update the model, use:

```xml
<transition on="cancel"
            to="bookingCancelled"
            bind="false" />
```

`bind="false"` skips both binding and model validation for that event. Unfinished form values in the request are not bound into the model on that transition.

| Setting | Binding | Model Validation | When to Use |
| --- | --- | --- | --- |
| Default | Yes | Yes | Next / Submit |
| `validate="false"` | Yes | No | Back while keeping entered data |
| `bind="false"` | No | No | Cancel discarding partial input |

Do not use `bind="false"` on Back if users expect their newly typed entries to be preserved. Conversely, do not use `validate="false"` on Cancel when you also want to ignore binding errors on half-typed fields.

### 4.3. `validate="false"` Does Not Bypass Binding, Conversion, or `required`

This is a major reason Back stays blocked even with `validate="false"`.

Suppose the model has:

```java
private Integer guestCount;
private LocalDate checkIn;
```

The user enters `guestCount=abc` or an unparseable date and clicks Back. Because binding still executes, conversion fails before model validation is skipped. Similarly, a binding marked `required="true"` still fails when empty.

If Back must always work regardless of half-entered fields, evaluate:

- Does Back truly need to bind fields?
- Which `required="true"` bindings are unnecessary when navigating backward?
- Can formatters/converters reject partially entered strings?
- Should Cancel use `bind="false"` instead?

Never weaken validation on Next just to let Back work. Configure each event independently.

### 4.4. `validate="false"` Does Not Disable Transition Actions

A transition action can still run and reject leaving the state:

```xml
<transition on="back"
            to="enterBookingDetails"
            validate="false">
    <evaluate expression="bookingPolicy.canReturnToDetails(booking, messageContext)" />
</transition>
```

If `bookingPolicy.canReturnToDetails` denies the transition, the flow stays in the current state even with model validation suppressed. Inspect actions inside the transition and any global transitions.

`validate="false"` only controls `view-state` model validation. It does not bypass Spring Security authorization, service-layer state/permission checks, intentional transition actions, or invariants required for data integrity.

## 5. Check Whether the Back Event Was Actually Sent

An easily overlooked bug is the button sending the wrong event ID. The transition expects `on="back"`, while the form submits `next`, `cancel`, or no event at all.

Example JSP:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_next" value="1">
        Continue
    </button>
    <button type="submit" name="_eventId_back" value="1">
        Back
    </button>
</form>
```

With named submit buttons, the browser submits only the clicked button's name. If a hidden input is present:

```jsp
<input type="hidden" name="_eventId" value="next" />
```

every submission can send `next` even when clicking Back, unless JavaScript updates the hidden field accurately. On multi-action forms, named submit buttons are far less error-prone.

Event checklist:

- Does `transition on="back"` match the exact event ID?
- Does the Back button carry `name="_eventId_back"`?
- Is there a hidden `_eventId` hardcoded to `next`?
- Does the form submit to the current execution URL?
- Which event does the browser Network tab show in the actual payload?
- Does JavaScript intercept submit before the Back button's event is included?

If the `back` event is never sent, `validate="false"` on the `back` transition has no effect because that transition was never selected.

## 6. Using `ValidationContext` to Distinguish Events

`ValidationContext` provides the triggering event and current principal. You can call `getUserEvent()` to tell which button the user clicked:

```java
public void validateChooseAmenities(ValidationContext context) {
    String event = context.getUserEvent();

    if ("back".equals(event)) {
        return;
    }

    if ("proceed".equals(event) && selectedAmenities.isEmpty()) {
        context.getMessageContext().addMessage(
            new MessageBuilder()
                .error()
                .source("selectedAmenities")
                .defaultText("Please select at least one amenity.")
                .build()
        );
    }
}
```

This is one way to implement event-conditional validation. However, when Back should always skip all model validation, `validate="false"` on the transition remains clearer and easier to maintain. Reserve `ValidationContext` for cases where an event needs selective validation or principal-dependent rules.

Never rely on `getUserEvent()` as a substitute for authorization. Event IDs come from the client; services must still enforce permissions and business state.

## 7. Distinguish Missing Validation from Binding Errors

Binding and validation are distinct phases. An error message on the form does not automatically come from Bean Validation.

| Error Type | Example | Where to Check |
| --- | --- | --- |
| Type conversion | `guestCount=abc` for an `Integer` property | `ConversionService`, formatters/converters, request value |
| Required binding | Field with `required="true"` is empty | Binder and request parameter |
| Bean Validation | `@NotBlank`, `@Positive`, `@Size` fails | `LocalValidatorFactoryBean`, provider, validation group |
| Convention validation | `validateChooseAmenities` adds a message | State name, method signature, model |
| External validator | `bookingValidator` adds a message | Bean name, component scan, method signature |
| Transition action | Service rejects Back/Next event | Transition actions, global transitions |
| View message rendering | Errors exist on server, missing on page | JSP/Thymeleaf/JSF error tags, message bundle |

When you see an error, check its message code and source/property. An error like `booking.checkIn.typeMismatch` strongly indicates binding/conversion, whereas `"Check-in date must be in the future"` likely comes from a business validator.

## 8. Checklist for Verifying Bean Validation Is Applied

For Bean Validation, check in order:

1. `model` is properly bound to the `view-state`.
2. Constraints sit on the bound properties.
3. `flow-builder-services` declares the `validator` attribute.
4. The validator bean is `LocalValidatorFactoryBean`.
5. The validation provider matches the `jakarta.validation` or `javax.validation` namespace.
6. Constraints are not restricted to another validation group.
7. The active transition does not set `validate="false"` or `bind="false"`.

Minimal constraint example:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class GuestForm {
    @NotBlank
    @Size(max = 80)
    private String guestName;

    // Getters and setters
}
```

When a model spans multiple steps, not every constraint should run on every screen. Use validation groups so each state validates only the slice of data entered up to that point.

## 9. Checking Convention-Based Validators

With model expression `booking` and state ID `chooseAmenities`, a valid method on the model is:

```java
public void validateChooseAmenities(ValidationContext context) {
    // Add messages to context.getMessageContext()
}
```

This method must reside on the model object. Web Flow invokes it during the `view-state` postback lifecycle unless validation is suppressed.

With a separate validator bean, the bean is discovered by convention as `bookingValidator`:

```java
@Component("bookingValidator")
public class BookingValidator {

    public void validateChooseAmenities(
            Booking booking, ValidationContext context) {
        // Validate booking at state chooseAmenities
    }

    public void validate(Booking booking, ValidationContext context) {
        // Default rules applied whenever the model is validated
    }
}
```

If both a state-specific method and a default `validate` method exist, the state-specific method runs first, followed by the default method. Consequently, a validator can run two sets of checks within one postback. That is not necessarily a framework bug; check whether you duplicated the same constraint in both methods.

## 10. Using Validation Groups for Multi-Step Forms

A wizard may share a single model while each screen completes only part of it. Running all constraints on the first screen would block Next due to fields appearing on later screens.

```java
public interface GuestDetails {}
public interface PaymentDetails {}

public class CheckoutForm {
    @NotBlank(groups = GuestDetails.class)
    private String guestName;

    @NotBlank(groups = PaymentDetails.class)
    private String cardHolder;

    @NotBlank(groups = PaymentDetails.class)
    private String paymentToken;
}
```

Flow:

```xml
<view-state id="guestDetails"
            model="checkoutForm"
            validation-hints="'GuestDetails'">
    <transition on="next" to="paymentDetails" />
</view-state>

<view-state id="paymentDetails"
            model="checkoutForm"
            validation-hints="'PaymentDetails'">
    <transition on="confirm" to="completed" />
    <transition on="back" to="guestDetails" validate="false" />
</view-state>
```

If hints fail to resolve, Web Flow may throw an exception during validation or silently apply the wrong groups. Use fully qualified group names if the resolver cannot locate inner types; check `ValidationHintResolver` when customization is needed.

## 11. Diagnosing with Logs and Breakpoints

When it is unclear where validation stops, inspect in this order:

1. **View adapter:** did the request reach the right execution and state?
2. **Event:** is the event ID really `next`, `back`, or `cancel`?
3. **Model:** does the model expression resolve to an object?
4. **Binder:** is the request parameter in the allowlist?
5. **Conversion:** does the string convert to the Java target type?
6. **Validation suppression:** does the selected transition have `validate="false"` or `bind="false"`?
7. **Validator:** which Bean Validation, model method, or validator bean ran?
8. **MessageContext:** were any error messages recorded?
9. **Transition action:** did an action return an error outcome or throw an exception?
10. **View:** are errors rendered in field tags or message summaries?

Log safe metadata: flow ID, state ID, event ID, failing property names, error category, and correlation ID. Never log full forms, passwords, payment tokens, session IDs, or sensitive data just to debug validation.

### Quick Decision Table

| Observation | Preliminary Conclusion | Next Step |
| --- | --- | --- |
| Never enters validator; request lacks event | No view postback event | Check form, buttons, and `_eventId` |
| Event present, state lacks `model` | No automatic model validation | Declare `model` or validate explicitly |
| Model present, Bean Validation skipped | Validator unwired or group mismatch | Check `flow-builder-services`, provider, and hints |
| Model method never called | Method name mismatches state ID | Fix `validate<StateId>` |
| Validator bean never called | Wrong bean name or registration | Check `<model>Validator` |
| Back has `validate="false"`, `typeMismatch` persists | Binding still executes | Fix converter/input or use `bind="false"` to skip binding |
| Back has `validate="false"`, action returns error | Transition action blocks | Inspect transition action and business rules |
| Server records messages, UI stays blank | Rendering or message-lookup bug | Check error tags and message bundle |

## 12. Essential Test Matrix

For a booking flow containing `chooseRoom`, `enterGuestDetails`, `chooseAmenities`, and `reviewBooking`, cover these cases:

| Test Case | Event / Input | Expectation |
| --- | --- | --- |
| Next with valid data | `next`, valid guest name and count | Validator passes; transitions to next state |
| Next missing required field | `next`, empty `guestName` | Binding/validation error; stays in `view-state` |
| Next with invalid type | `guestCount=abc` | Type conversion error displayed |
| Next violates constraint | `guestCount=0` | Bean Validation rejects |
| Convention method | State ID `enterGuestDetails` | `validateEnterGuestDetails` runs |
| External validator | Bean `bookingValidator` exists | Validator bean discovered and invoked |
| Default `validate` method | Both state-specific and `validate` exist | State-specific runs first, default runs second |
| Back with invalid model | `back`, `validate="false"` | Model validation skipped; binding still runs |
| Back with unparseable string | `back`, `guestCount=abc` | Binding/conversion can still block |
| Cancel with partial form | `cancel`, `bind="false"` | Skips both binding and model validation |
| Back sends wrong event name | Browser submits `next` | Back transition is not selected |
| Valid validation group | `GuestDetails` | Only constraints in matching group run |
| Invalid validation group | Unresolved hint | Test detects broken group configuration |
| Transition action rejects | Service returns error | Flow holds state despite passing model validation |
| Message rendering | Validator adds field error | View renders the expected field/message |

### Testing Back Behavior

In a flow execution test based on `AbstractXmlFlowExecutionTests`, verify in order:

1. Start the flow and advance to `chooseAmenities` using valid preceding events.
2. Populate the model so it violates a constraint on this state.
3. Fire event `back` using your version's external context/test API while submitting a valid field value to verify binding.
4. Assert execution moves to `enterBookingDetails`.
5. Assert the submitted field value updated the model.
6. Assert the `chooseAmenities` validator did not run for the Back event.

APIs for setting request parameters and resuming executions vary across test harnesses and Web Flow versions; use your project dependency's exact API rather than copying hypothetical helpers. To verify event names, form parameters, CSRF, and HTTP redirects, add an MVC integration test through `FlowHandlerAdapter`.

## 13. Common Configuration Mistakes and Fixes

| Error | Why It Happens | Fix |
| --- | --- | --- |
| Missing `model` on `view-state` | No object to bind/validate | Declare the `model` expression |
| Bean Validation never runs | `flow-builder-services` lacks `validator` | Wire `LocalValidatorFactoryBean` |
| Using `javax.validation` on Jakarta stack | Provider ignores legacy namespace annotations | Align dependencies and `jakarta.validation` imports |
| Validation method misnamed | Name does not match state ID | Use `validate` + exact state ID |
| Validator bean undiscovered | Wrong bean name or outside component scan | Register `<model>Validator` properly |
| Group never runs | Constraint vs. `validation-hints` mismatch | Align group and `validation-hints` |
| Back fails `required` check | Binding runs despite `validate="false"` | Review `required`; use `bind="false"` if discarding edits |
| Back hits `typeMismatch` | Conversion still runs | Fix input/formatter or skip binding if business allows |
| Back rejected by action | Transition action still runs | Inspect action logic rather than blaming validator |
| Back accidentally sends `next` | Hidden `_eventId` or wrong button name | Inspect request payload and event ID |
| Messages never appear | View skips error rendering or missing key | Add error tags and verify message bundle |
| Validator runs twice | Bean Validation + convention or default + state-specific | Audit each mechanism and remove duplicate checks |

## 14. Practice Exercise: Fix a Booking Wizard

Build a `booking` flow with `enterBookingDetails`, `chooseAmenities`, `reviewBooking`, and `bookingCancelled`.

1. Declare `model="booking"` on both input `view-state`s.
2. Wire `LocalValidatorFactoryBean` via `flow-builder-services`.
3. Add `@NotBlank` on guest name and `@Positive` on guest count.
4. Implement `validateEnterBookingDetails(ValidationContext)` to verify check-in/check-out dates.
5. Create `bookingValidator` and confirm Spring registers the bean.
6. Add a default `next` transition with validation enabled.
7. Add a `back` transition with `validate="false"` to keep data while allowing backward navigation.
8. Add a `cancel` transition with `bind="false"` to cancel without binding incomplete data.
9. Test submitting an invalid date format on Back and observe the remaining binding error.
10. Test submitting `guestCount=0` on Next and verify validation keeps the user on the state.
11. Create separate validation groups for guest details and amenities.
12. Write flow tests and MVC integration tests verifying event IDs, binding, validation, and message rendering.

**Self-Assessment Questions:**

- Why might `@NotBlank` fail to run even when present on the model?
- Is `validateEnterBookingDetails` named after the event or the state ID?
- How must `bookingValidator` be registered for Web Flow to discover it automatically?
- Which steps does `validate="false"` skip, and which does it keep?
- Why can Back still hit `typeMismatch` even with `validate="false"`?
- When should you use `bind="false"` instead of `validate="false"`?
- How can `ValidationContext.getUserEvent()` help a validator distinguish Back from Next?
- Why can a transition action still block Back?
- How can a misconfigured validation group prevent constraints from executing?
- How do you tell a silent validator apart from an error that simply failed to render?

## 15. References

- [Spring Web Flow 3.0.2 Reference — Validating a Model](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#validating-a-model): Bean Validation, validation groups, model methods, validator beans, and `ValidationContext`.
- [Spring Web Flow 3.0.2 Reference — Suppressing Validation](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#suppressing-validation): using `validate="false"` to skip model validation for a view event while binding still runs.
- [Spring Web Flow 3.0.2 Reference — Suppressing Binding](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#suppressing-binding): using `bind="false"` to skip both model binding and validation for an event.
- [Spring Web Flow 3.0.2 Reference — Specifying Bindings Explicitly](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#specifying-bindings-explicitly): binder allowlist and `required` checks.
- [Spring Web Flow 3.0.2 API — ValidationContext](https://docs.spring.io/spring-webflow/docs/3.0.2/api/org/springframework/binding/validation/ValidationContext.html): current event, principal, user value, and `MessageContext`.
- [Spring Framework — Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): Bean Validation integration and `LocalValidatorFactoryBean`.

## Key Takeaways

When validation fails to run, inspect from the outside in: did the request emit an event, does the `view-state` declare a `model`, did binding succeed, is the validator configured/registered, does the method match the state name, and do validation groups align? When Back is blocked, remember that `validate="false"` skips only **model validation** while still running data binding; conversion errors or required bindings can still stop the request, and transition actions can still refuse to leave the state. `bind="false"` skips both binding and validation, making it ideal for Cancel when discarding incomplete edits. Configure Next, Back, and Cancel intentionally, test real browser event IDs, and keep authorization and business rules enforced in the service layer.
