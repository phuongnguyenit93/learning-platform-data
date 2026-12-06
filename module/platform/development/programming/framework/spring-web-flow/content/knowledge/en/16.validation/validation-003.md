# Field, Object, and Nested Data Constraints in Spring Web Flow

In a multi-step form, invalid data is not limited to a single input box. An email address may be malformed; a booking object may violate the rule "if home delivery is chosen, an address is required"; a list of attendees may contain an entry missing a full name. These errors have **different scopes**, so you need to define constraints at the field level, object level, or nested data level, and then display messages at the right step of **Spring Web Flow (SWF)**.

This lesson belongs to the **Data Validation** chapter of the **SPRING_WEB_FLOW** module. SWF models a web journey through **states, events, transitions, and subflows**, preserving a draft across screens using appropriate scopes while collaborating with Spring MVC for **form binding** and **validation**. In this lesson, we design a realistic data model, declare constraints with Bean Validation, validate only the rules needed at each step, perform a final full validation before saving data, and test nested structure errors as well.

## 1. Three scopes of a constraint

Consider a consultation booking form:

- **contact** step: enter full name and email.
- **delivery** step: choose the document delivery method (ship to an address or pick up at a location), requested date, and related details.
- **review** step: review, go back to edit, or confirm submission.

Data model:

```text
BookingDraft
├── contact: ContactData
│   ├── fullName
│   └── email
└── delivery: DeliveryData
    ├── mode: DELIVERY | PICKUP
    ├── requestedDate
    ├── pickupPointId
    └── address: Address
        ├── street
        └── city
```

Three scopes to distinguish:

| Scope | Question answered | Example |
|---|---|---|
| **Field (field/property)** | Is the field's individual value valid? | `email` matches format, `fullName` is non-empty, date is in the future |
| **Object (object/class)** | Are multiple fields on the **same object** consistent? | Choosing `DELIVERY` requires an address; choosing `PICKUP` requires a pickup point |
| **Nested data (nested/graph)** | Have child objects throughout the draft been properly validated? | `contact.email`, `delivery.address.city`, and each element in an attendees list |

When a field is invalid, attach the error to a specific **property path** so the user knows where to fix it. A rule spanning multiple fields can produce an object-level error or intentionally attach to an appropriate field. In a nested model, field paths are a crucial part of the contract between the **validator**, **SWF message context**, and **view**.

## 2. Distinguishing type conversion, binding, and validation

Before business constraints are checked, data from HTTP must be placed into the model.

```mermaid
flowchart LR
    A["HTTP POST\n_eventId_next + fields"] --> B["view-state binder"]
    B --> C{"Type conversion succeeds?"}
    C -->|"No"| E["Binding/conversion error message"]
    C -->|"Yes"| D["Step validation"]
    D --> F{"Constraints valid?"}
    F -->|"No"| G["Errors attached to field/object"]
    F -->|"Yes"| H["Transition to next state"]
    E --> I["Re-render current view"]
    G --> I
```

For example, `requestedDate=not-a-date` cannot be converted to `LocalDate`; that is a **conversion/binding** error. A value of `requestedDate=2020-01-01` converts to `LocalDate` successfully, yet violates the rule that **the date must be in the future**.

Another case: a request injects `adminApproved=true` even though the form has no such input. This is an issue of **bindable fields and authorization**, which cannot be solved with `@NotNull` or `@Email`. SWF can use `<binder>` to restrict which properties can be modified per view-state; the service must still check permissions when saving.

| Layer | Example error | How to handle |
|---|---|---|
| Binding/conversion | `requestedDate=abc` | Report data-type error, stay on view |
| Field validation | `contact.email=abc` | Report format error next to email |
| Object validation | Chose `DELIVERY` without `address.street` | Report contextual error, preferably pointing to the field to fix |
| Nested validation | `contact.email` of child object is invalid | Route error to the exact property path |
| Authorization/business | User is not authorized to choose a pickup point | Check in service, return safe business error |

**Do not assume successful binding means valid data**, and do not assume view-state validation can replace authorization checks or business invariants before saving.

## 3. Building a multi-step model with nested objects

The examples use **Jakarta Bean Validation** (`jakarta.validation.*`), suited to the corresponding Jakarta ecosystem. For projects using Bean Validation 2.x / older Spring, the package may be `javax.validation.*`. Use **one consistent API family** matching your project's Spring Framework, Spring Web Flow, Bean Validation provider, and servlet API versions.

### 3.1. Step-based constraint groups

In a multi-step form, if every rule ran at `contact`, the user would be blocked because they have not yet entered an address from a later step. We define **validation groups**:

```java
package com.example.booking.validation;

public final class ValidationSteps {
    private ValidationSteps() {}

    public interface ContactStep {}
    public interface DeliveryStep {}
}
```

`ContactStep` is for the contact info step, and `DeliveryStep` is for the delivery method step. These are application-defined **marker interfaces**; SWF does not invoke them automatically on its own. We need to configure a validator to invoke the right group at each state.

### 3.2. Root model BookingDraft

```java
package com.example.booking;

import com.example.booking.validation.ValidationSteps;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

import java.io.Serializable;

public class BookingDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    @NotNull(groups = ValidationSteps.ContactStep.class)
    @Valid
    private ContactData contact = new ContactData();

    @NotNull(groups = ValidationSteps.DeliveryStep.class)
    @Valid
    private DeliveryData delivery = new DeliveryData();

    public ContactData getContact() { return contact; }
    public void setContact(ContactData contact) { this.contact = contact; }

    public DeliveryData getDelivery() { return delivery; }
    public void setDelivery(DeliveryData delivery) { this.delivery = delivery; }
}
```

Both child objects are pre-initialized, allowing the binder to traverse paths like `contact.email` or `delivery.address.street`. `@Valid` **triggers cascading validation down into child objects**. Placing `@Email` inside `ContactData` without cascading means validating **only the root model** may skip email checks.

`@NotNull` serves a different purpose: requiring the child object to exist. **`@Valid` does not treat `null` as an error**; a `null` value is simply not traversed for validation. Therefore, if a child object is required, explicitly add `@NotNull` on the appropriate group.

`Serializable` is useful when session/execution repository configurations require serialization. Do not store Spring services, DB connections, request/response objects, or large uploaded payloads inside the draft.

### 3.3. Constraints on ContactData

```java
package com.example.booking;

import com.example.booking.validation.ValidationSteps;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.io.Serializable;

public class ContactData implements Serializable {
    private static final long serialVersionUID = 1L;

    @NotBlank(
        message = "{booking.contact.fullName.required}",
        groups = ValidationSteps.ContactStep.class
    )
    @Size(
        max = 80,
        message = "{booking.contact.fullName.max}",
        groups = ValidationSteps.ContactStep.class
    )
    private String fullName;

    @NotBlank(
        message = "{booking.contact.email.required}",
        groups = ValidationSteps.ContactStep.class
    )
    @Email(
        message = "{booking.contact.email.invalid}",
        groups = ValidationSteps.ContactStep.class
    )
    private String email;

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Different annotations address different requirements:

- `@NotBlank` rejects `null` and whitespace-only strings; suited for required `String` fields.
- `@Size(max = 80)` limits length; it does **not** require the string to have content.
- `@Email` checks format per the Bean Validation provider's rules; it does **not** guarantee the email address exists or is verified.
- `message = "{...}"` points to an internationalizable message key; the validator returns errors that the view can render in the active locale.

With both `@NotBlank` and `@Email`, an empty email should primarily be handled by `@NotBlank`; a non-empty but malformed email violates `@Email`.

### 3.4. Delivery model

```java
package com.example.booking;

public enum DeliveryMode {
    DELIVERY, PICKUP
}
```

```java
package com.example.booking;

import com.example.booking.validation.ValidationSteps;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Future;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.io.Serializable;
import java.time.LocalDate;

@ValidDelivery(groups = ValidationSteps.DeliveryStep.class)
public class DeliveryData implements Serializable {
    private static final long serialVersionUID = 1L;

    @NotNull(groups = ValidationSteps.DeliveryStep.class)
    private DeliveryMode mode;

    @NotNull(groups = ValidationSteps.DeliveryStep.class)
    @Future(groups = ValidationSteps.DeliveryStep.class)
    private LocalDate requestedDate;

    @Size(max = 40, groups = ValidationSteps.DeliveryStep.class)
    private String pickupPointId;

    @Valid
    private Address address = new Address();

    public DeliveryMode getMode() { return mode; }
    public void setMode(DeliveryMode mode) { this.mode = mode; }

    public LocalDate getRequestedDate() { return requestedDate; }
    public void setRequestedDate(LocalDate requestedDate) {
        this.requestedDate = requestedDate;
    }

    public String getPickupPointId() { return pickupPointId; }
    public void setPickupPointId(String pickupPointId) {
        this.pickupPointId = pickupPointId;
    }

    public Address getAddress() { return address; }
    public void setAddress(Address address) { this.address = address; }
}
```

```java
package com.example.booking;

import com.example.booking.validation.ValidationSteps;
import jakarta.validation.constraints.Size;
import java.io.Serializable;

public class Address implements Serializable {
    private static final long serialVersionUID = 1L;

    @Size(max = 120, groups = ValidationSteps.DeliveryStep.class)
    private String street;

    @Size(max = 80, groups = ValidationSteps.DeliveryStep.class)
    private String city;

    public String getStreet() { return street; }
    public void setStreet(String street) { this.street = street; }

    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }
}
```

In this example, address fields have length constraints but are **not unconditionally required**: a user choosing `PICKUP` might not need a shipping address. The conditional rule "DELIVERY requires an address, PICKUP requires a pickup point" belongs at the **object** level, implemented next.

Note on dates/times: `@Future` requires a date **after the current instant** according to the clock/provider. If business rules allow today as well, consider `@FutureOrPresent`. Test with controlled clocks and time zones when logic depends on locality.

## 4. Object-level constraints: validating relationships across multiple fields

A field may be valid in isolation while the whole object is invalid. Examples:

- `mode = DELIVERY`, `address.street = null`: nowhere to deliver the documents.
- `mode = PICKUP`, `pickupPointId = null`: no pickup point selected yet.
- `mode = PICKUP`, `address.street = null`: completely valid if picking up at a counter.

Do not force `@NotBlank` onto `address.street` in all cases and block counter pickups. Instead, create a **custom class-level constraint**.

### 4.1. Defining the @ValidDelivery annotation

```java
package com.example.booking;

import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = DeliveryDataConstraintValidator.class)
public @interface ValidDelivery {
    String message() default "{booking.delivery.inconsistent}";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

The annotation sits on **class `DeliveryData`** because it reads multiple fields to make a single decision. `groups` and `payload` follow the Bean Validation contract; do not alter their signatures when creating a constraint.

### 4.2. Creating the ConstraintValidator

```java
package com.example.booking;

import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class DeliveryDataConstraintValidator
        implements ConstraintValidator<ValidDelivery, DeliveryData> {

    @Override
    public boolean isValid(
            DeliveryData value,
            ConstraintValidatorContext context) {

        if (value == null || value.getMode() == null) {
            // @NotNull on mode handles the case where mode is not chosen yet.
            return true;
        }

        if (value.getMode() == DeliveryMode.DELIVERY) {
            String street = value.getAddress() == null
                    ? null
                    : value.getAddress().getStreet();

            if (street == null || street.trim().isEmpty()) {
                context.disableDefaultConstraintViolation();
                context.buildConstraintViolationWithTemplate(
                        "{booking.delivery.address.street.required}")
                    .addPropertyNode("address")
                    .addPropertyNode("street")
                    .addConstraintViolation();
                return false;
            }
        }

        if (value.getMode() == DeliveryMode.PICKUP) {
            String pointId = value.getPickupPointId();

            if (pointId == null || pointId.trim().isEmpty()) {
                context.disableDefaultConstraintViolation();
                context.buildConstraintViolationWithTemplate(
                        "{booking.delivery.pickupPoint.required}")
                    .addPropertyNode("pickupPointId")
                    .addConstraintViolation();
                return false;
            }
        }

        return true;
    }
}
```

The two `addPropertyNode(...)` calls attach the error to the **right property**, even though the rule is evaluated at the object level. When validating from `BookingDraft`, a violation on `address.street` carries property path `delivery.address.street`; for PICKUP, the path is `delivery.pickupPointId`.

**If you omit `addPropertyNode(...)`**, a class-level violation typically attaches to the `delivery` object path instead of a specific input field. That is still a valid error and can be shown in a general message area. Choose where to attach errors based on which field the user can fix—never arbitrarily attach a business error to `email` or an unrelated field.

### 4.3. Should multi-field rules live on entities?

With multi-step forms, there are two kinds of checks:

1. **Draft input constraints**: is the entered data consistent and sufficient to advance to the next step?
2. **Write-time business invariants**: is the user allowed to use this pickup point, is the slot still open, does the request state still allow saving?

Custom constraints on the draft provide early, clear feedback. The service still needs to re-verify business conditions at transaction execution time. Never rely on UI validation to guarantee permissions, integrity, or protection against forged requests.

## 5. Nested validation: @Valid is the essential link

When the application calls:

```java
Set<ConstraintViolation<BookingDraft>> violations =
        validator.validate(draft, ValidationSteps.ContactStep.class);
```

Bean Validation starts at **`BookingDraft`**. Because of `@Valid` on `contact`, it descends into `ContactData` and applies constraints in the `ContactStep` group. An email error appears with path **`contact.email`**.

Similarly:

```java
Set<ConstraintViolation<BookingDraft>> violations =
        validator.validate(draft, ValidationSteps.DeliveryStep.class);
```

`@Valid` on `delivery` carries validation down into `DeliveryData`. `@Valid` on `address` continues checking `Address`. The class-level `@ValidDelivery` detects rules dependent on `mode`.

```mermaid
flowchart TD
    A["validator.validate(BookingDraft, DeliveryStep)"] --> B["BookingDraft"]
    B -->|"@Valid"| C["DeliveryData"]
    C --> D["mode / requestedDate / pickupPointId"]
    C --> E["@ValidDelivery: multi-field rules"]
    C -->|"@Valid"| F["Address"]
    F --> G["street / city"]
    E --> H["ConstraintViolation path"]
    D --> H
    G --> H
```

Key notes:

- `@Valid` is **cascading**. It does not replace `@NotNull`, `@NotBlank`, or class-level constraints.
- If a nested property is `null`, cascading does not descend; add `@NotNull` when the child object itself is required.
- If `@Valid` is placed on `DeliveryData.address` but forgotten on `BookingDraft.delivery`, validating from the root may never reach the address.
- Each constraint runs only when its declared group is selected (or included via group inheritance/hierarchy).
- `@Valid` on nested associations propagates the active group down to child objects according to Bean Validation rules. If you need to switch groups during cascade, examine `@ConvertGroup` when a clear design reason exists.

### 5.1. Constraints on lists of child objects

When a flow allows registering multiple attendees:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import java.util.ArrayList;
import java.util.List;

public class BookingDraft {
    @Size(min = 1, groups = ValidationSteps.DeliveryStep.class)
    private List<@Valid AttendeeData> attendees =
            new ArrayList<>();

    // Other fields and getters/setters...
}
```

If `AttendeeData` has `@NotBlank(groups = DeliveryStep.class)` on `name`, an element error carries a path containing the element index, such as **`attendees[0].name`** depending on the provider and `PropertyPath` representation. When integrating with Spring form binding, match the **actual field names accepted by the binder** and how the view renders errors so you do not point to the wrong row.

`@Size(min=1)` ensures the list has elements, whereas `@Valid` validates **each child object**. Those two purposes are distinct. For mutable lists bound from requests, limit list size/element count and control indices to avoid letting clients submit huge arrays or invalid indices.

### 5.2. Deep nesting and cyclic references

Models can go deeper than one level, but deeper nesting makes paths and lifecycles harder to manage. If an object graph contains cyclic references, design clear data boundaries and rely on the Bean Validation provider's cycle handling; do not place an entire JPA entity graph into flow scope just for binding convenience.

A **small, structured draft/DTO** is generally much easier to test and validate safely than an entity with many bidirectional associations.

## 6. Why is step-by-step validation needed?

Suppose the user has only entered full name and email at `contact`. Address and requested date are still empty because they have not reached `delivery`. If all constraints ran when clicking `next` at `contact`, the user could get an error on `delivery.requestedDate` even though the date field has not appeared yet.

With defined groups, we can explicitly choose:

| View-state / action | Group or rules to run | Should not be blocked by |
|---|---|---|
| `contact` + `next` | `ContactStep` | Data belonging to `DeliveryStep` |
| `delivery` + `next` | `DeliveryStep` | Lack of final confirmation |
| `delivery` + `back` | Usually skip binding/validation for navigation | Incomplete delivery fields |
| `review` + `confirm` | Revalidate **both ContactStep and DeliveryStep**, plus business invariants | Do not skip data entered in earlier steps |

Note that **Bean Validation groups do not activate automatically just because they match state names**. SWF must be configured with a validator/hook or explicit action to pick the group at the right step. Do not assume adding `groups=...` to annotations makes the flow infer groups from the URL.

### 6.1. Example view-state with binder whitelist

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="bookingDraft"
         class="com.example.booking.BookingDraft"/>

    <view-state id="contact"
                view="booking/contact"
                model="bookingDraft">
        <binder>
            <binding property="contact.fullName" required="true"/>
            <binding property="contact.email" required="true"/>
        </binder>
        <transition on="next" to="delivery"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="delivery"
                view="booking/delivery"
                model="bookingDraft">
        <binder>
            <binding property="delivery.mode" required="true"/>
            <binding property="delivery.requestedDate" required="true"/>
            <binding property="delivery.pickupPointId"/>
            <binding property="delivery.address.street"/>
            <binding property="delivery.address.city"/>
        </binder>
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review"
                view="booking/review"
                model="bookingDraft">
        <transition on="back" to="delivery"
                    bind="false" validate="false"/>
        <transition on="confirm" to="persist"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="persist">
        <evaluate expression="bookingService.save(bookingDraft)"
                  result="flowScope.bookingId"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
```

Here `<binder>` limits which properties can be updated **per view**. A user on `contact` cannot use that step's request to modify `delivery.mode` or internal fields outside the whitelist.

However, this XML only illustrates **binding scope and transitions**. To execute the `ContactStep`/`DeliveryStep` groups, register a validation mechanism compatible with your SWF version. In addition, `confirm` is configured with `bind="false" validate="false"`, so **the service must validate the entire draft before saving**; never rely on assuming `confirm` will automatically run `review` view validation.

### 6.2. The required binding trap

`required="true"` inside `<binder>` is a **binding-stage** constraint. It does not replace rules such as non-blank strings after trimming, valid email format, or fields required only when `mode=DELIVERY`.

Specifically for conditional fields `delivery.pickupPointId` and `delivery.address.street`, we do not mark both as required in the binder because only **one** of them is needed depending on `mode`. Only a custom object-level validator has enough context to decide.

## 7. Connecting Bean Validation to Spring Web Flow's MessageContext

Bean Validation returns a set of `ConstraintViolation`s. SWF needs to reflect errors into **`MessageContext`** so the view can display them and state transitions can be blocked when appropriate.

A Spring-managed adapter can validate a group and convert violations into messages:

```java
package com.example.booking.validation;

import com.example.booking.BookingDraft;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.validation.ValidationContext;
import org.springframework.stereotype.Component;
import java.util.Set;

@Component("bookingDraftValidator")
public class BookingDraftValidator {

    private final Validator beanValidator;

    public BookingDraftValidator(Validator beanValidator) {
        this.beanValidator = beanValidator;
    }

    public void validateContact(BookingDraft draft,
                                ValidationContext context) {
        addViolations(
            beanValidator.validate(draft, ValidationSteps.ContactStep.class),
            context
        );
    }

    public void validateDelivery(BookingDraft draft,
                                 ValidationContext context) {
        addViolations(
            beanValidator.validate(draft, ValidationSteps.DeliveryStep.class),
            context
        );
    }

    public void validateAll(BookingDraft draft,
                            ValidationContext context) {
        addViolations(
            beanValidator.validate(
                draft,
                ValidationSteps.ContactStep.class,
                ValidationSteps.DeliveryStep.class
            ),
            context
        );
    }

    private void addViolations(
            Set<ConstraintViolation<BookingDraft>> violations,
            ValidationContext context) {

        for (ConstraintViolation<BookingDraft> violation : violations) {
            String propertyPath =
                    violation.getPropertyPath().toString();

            MessageBuilder message = new MessageBuilder()
                    .error()
                    .defaultText(violation.getMessage());

            if (!propertyPath.isEmpty()) {
                message.source(propertyPath);
            }

            context.getMessageContext().addMessage(message.build());
        }
    }
}
```

This snippet illustrates **the bridge between Bean Validation groups and SWF `MessageContext`**. Ensure the project provides a Bean Validation provider, `Validator` is registered as an injectable bean, and SWF actually **discovers and invokes the model validator per state**. Spring Web Flow supports convention/state-name validation and validator beans; method/bean discovery details can depend on version and configuration. When integrating, verify with real tests that `next` passes through `validateContact` or `validateDelivery`, rather than assuming `@Component` automatically creates the full wiring.

If the system does not use convention-based bean validators, you can write explicit validation on the model using `ValidationContext` or configure an action/hook calling the adapter at the right time, with the contract "if errors exist, do not advance". Avoid invoking two mechanisms simultaneously without control, since the same violation could appear twice.

### 7.1. How are nested field paths mapped?

For an invalid email, `ConstraintViolation#getPropertyPath()` yields `contact.email`. The adapter builds:

```java
new MessageBuilder()
    .error()
    .source("contact.email")
    .defaultText("Invalid email address")
    .build();
```

When the delivery method is `DELIVERY` without a street name, the class-level error with added property nodes creates the path `delivery.address.street`.

For an object-level constraint **that creates no property node**, the path may stay at the object level such as `delivery`. The application must choose to render it in a general area for that step, rather than expecting the `delivery.address.street` input tag to automatically display it.

### 7.2. Message codes and i18n

You can define resource bundles:

```properties
# ValidationMessages_vi.properties
booking.contact.fullName.required=Vui lòng nhập họ tên.
booking.contact.fullName.max=Họ tên quá dài.
booking.contact.email.required=Vui lòng nhập email.
booking.contact.email.invalid=Địa chỉ email không hợp lệ.
booking.delivery.inconsistent=Thông tin nhận tài liệu chưa nhất quán.
booking.delivery.address.street.required=Vui lòng nhập tên đường giao tài liệu.
booking.delivery.pickupPoint.required=Vui lòng chọn điểm nhận.
```

```properties
# ValidationMessages_en.properties
booking.contact.fullName.required=Please enter your full name.
booking.contact.fullName.max=Your full name is too long.
booking.contact.email.required=Please enter an email address.
booking.contact.email.invalid=Please enter a valid email address.
booking.delivery.inconsistent=Delivery details are inconsistent.
booking.delivery.address.street.required=Please enter a delivery street.
booking.delivery.pickupPoint.required=Please select a pickup point.
```

The Bean Validation provider needs to know how to resolve the message bundle per configuration. Spring MVC/SWF may also use its own `MessageSource` and locale resolver. When forwarding `getMessage()` as in the example, the string has already been interpolated by Bean Validation; if the project needs to preserve **message codes** so SWF resolves them by locale at render time, design the adapter to retain the template/code and unify resolver configuration. Do not assume both message systems share a single source or locale just because files share similar names.

## 8. Displaying field errors, object errors, and nested errors in the view

The contact step form can use Spring MVC form tags:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form id="contactForm"
           method="post"
           action="${flowExecutionUrl}"
           modelAttribute="bookingDraft">

    <label for="fullName">Full name</label>
    <form:input id="fullName" path="contact.fullName"/>
    <form:errors path="contact.fullName"
                 cssClass="field-error"/>

    <label for="email">Email</label>
    <form:input id="email" path="contact.email"/>
    <form:errors path="contact.email"
                 cssClass="field-error"/>

    <button type="submit" name="_eventId_next">
        Continue
    </button>
</form:form>
```

Paths in the **view** must match the paths used by the **binder** and **validator**: `contact.email`. For nested input `delivery.address.street`, `path` must also match the exact property path on the model.

Important condition: `MessageContext` and form errors used by the Spring MVC renderer must be **properly integrated**. For example, `<form:errors>` does not mean any message added to the context is automatically rendered by every view engine. With Thymeleaf or custom renderers, error retrieval differs; write integration tests to confirm `source`/property path maps to the right HTML.

### Object-level messages

A rule like "start date must be before end date" may not point to a single field. In that case, place an object-level error and display it in the screen's summary area:

```html
<div class="form-summary" role="alert">
  End date must be after start date.
</div>
```

When a specific error is identified on `delivery.address.street`, displaying it right next to that input is much more helpful. With multiple errors, you can show a summary linking to fields; avoid repeating identical error sentences back-to-back where it hurts readability.

### Accessibility and sensitive data

Invalid fields should have clear labels, messages linked to inputs via `aria-describedby`, `aria-invalid="true"` where appropriate, and understandable text that does not rely solely on color. When rendering messages, escape any user-sourced content to mitigate XSS risks.

Never include stack traces, SQL queries, tokens, private data, or secret values inside `ConstraintViolation`s or UI messages.

## 9. Validating the entire draft on confirmation

Step-by-step validation gives fast feedback, but is **not enough** to guarantee data remains valid at save time. Users can keep multiple tabs open, replay old requests, or business state may have changed.

When `review` fires the `confirm` event, the service should:

1. Revalidate field and object constraints across **all required groups**.
2. Verify the current caller's identity and authorization for the pickup point/service.
3. Check the latest system state (for example, whether the pickup point is active or the slot is still available).
4. Normalize data, map to entities, and persist within an appropriate transaction.
5. Guard against duplicate confirmations using an idempotency key or appropriate unique constraint.

Example service-layer outline:

```java
@Transactional
public Long save(BookingDraft draft) {
    Set<ConstraintViolation<BookingDraft>> violations =
        beanValidator.validate(
            draft,
            ValidationSteps.ContactStep.class,
            ValidationSteps.DeliveryStep.class
        );

    if (!violations.isEmpty()) {
        throw new InvalidBookingDraftException(violations);
    }

    ensureCallerCanUseSelectedServiceAndPickupPoint(draft);
    ensureBookingStillAvailable(draft);

    Booking entity = mapAllowedFieldsToEntity(draft);
    return bookingRepository.save(entity).getId();
}
```

Methods `ensureCallerCanUseSelectedServiceAndPickupPoint`, `mapAllowedFieldsToEntity`, and the exception are **illustrative business-contract code** that must be implemented for the actual application. The flow must have a designed error-handling branch to return the user to the proper step without losing the draft. If the service throws an exception, **SWF does not automatically generate a `failure` event in every case**; use an action returning a business outcome or an appropriate exception handler.

Also note that `validate(draft, ContactStep.class, DeliveryStep.class)` runs only the listed groups; constraints only in the `Default` group will **not automatically** execute if `Default` is not included under Bean Validation rules. Design groups and final checks so every mandatory invariant is covered.

## 10. Common design mistakes

### 10.1. Forgetting @Valid at one level

Having `@Email` on `ContactData.email` while missing `@Valid` on `BookingDraft.contact` means validating the root model may never reach the email field. Verify the cascade path from the root to every object needing validation.

### 10.2. Putting @NotBlank on an object or enum

`@NotBlank` is for character strings. For `DeliveryMode` or nested objects, use `@NotNull` to require presence. For collections, consider `@NotEmpty` or `@Size(min=...)` according to semantics.

### 10.3. Running all constraints on the first step

This produces errors for fields not yet displayed and traps the user at `contact`. Use state-specific validation or controlled groups, and run all required checks before saving.

### 10.4. Turning every message into a page-wide error

If `contact.email` is wrong, the message should retain its property path so it renders next to email. Page-wide errors suit whole-form rules or business errors not tied to a single field.

### 10.5. Attaching a class-level error to an arbitrary field

A rule depending on two fields can produce a general error or point to the field actually needing edits. Do not attach "pickup point not selected" to `contact.email` just because the email box happens to exist.

### 10.6. Assuming @Valid enforces non-null

Cascading cannot descend into a `null` reference. If `delivery` must exist, add `@NotNull` for the appropriate group; if it can be `null`, object-level validator code must handle `null` safely.

### 10.7. Trusting data because the user completed earlier steps

Requests can be tampered with, session state can change, or business rules can update. Revalidate on the server before committing and verify permissions against the authenticated user.

### 10.8. Creating validators with side effects

Validation should **inspect and report errors**, not write to the database, mutate the draft in unpredictable ways, or send emails/payments. Place side effects in services/actions at the proper step for transaction, rollback, and testability support.

### 10.9. Leaving nested lists unbounded

For `List<@Valid AttendeeData>`, limit element counts and bindable fields. Do not allow clients to send thousands of indices or inflate huge object graphs via the binder.

## 11. Testing field, object, and nested constraints

A good test suite verifies **error content, property path, and selected group**, in addition to whether an error exists.

| Test | Input | Expectation |
|---|---|---|
| T01 | `contact.email=""` | `contact.email` error in `ContactStep` |
| T02 | `contact.email="abc"` | Email format error at `contact.email` |
| T03 | Valid `contact.email`, empty delivery, validate ContactStep | ContactStep PASS; delivery errors not triggered |
| T04 | `delivery.mode=DELIVERY`, empty street | `delivery.address.street` error |
| T05 | `delivery.mode=PICKUP`, empty pickupPointId | `delivery.pickupPointId` error |
| T06 | Valid PICKUP, empty address | No required street error from DELIVERY rule |
| T07 | `delivery.requestedDate` in the past | `delivery.requestedDate` field error |
| T08 | `delivery=null` in DeliveryStep group | `delivery` error from `@NotNull` |
| T09 | Nested `attendees[0].name` empty | Error on the right element and field |
| T10 | POST `next` from contact with invalid email | SWF stays at contact, shows error, preserves full name |
| T11 | POST `back` on incomplete delivery | Returns to contact if transition skips binding/validation |
| T12 | Confirm after business data changed | Service rejects cleanly without creating a bad record |

### 11.1. Bean Validation unit tests

Example using JUnit 5 with a configured Bean Validation provider:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolation;
import org.junit.jupiter.api.Test;

class BookingDraftValidationTest {

    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void missingStreetIsReportedAtNestedPath() {
        BookingDraft draft = new BookingDraft();
        draft.getDelivery().setMode(DeliveryMode.DELIVERY);
        draft.getDelivery().setRequestedDate(
            java.time.LocalDate.now().plusDays(2)
        );
        draft.getDelivery().getAddress().setStreet("");

        Set<ConstraintViolation<BookingDraft>> errors =
            validator.validate(
                draft, ValidationSteps.DeliveryStep.class
            );

        assertTrue(errors.stream()
            .anyMatch(error -> error.getPropertyPath()
                .toString().equals("delivery.address.street")));
    }

    @Test
    void contactStepDoesNotRequireDeliveryData() {
        BookingDraft draft = new BookingDraft();
        draft.getContact().setFullName("Linh");
        draft.getContact().setEmail("linh@example.test");

        Set<ConstraintViolation<BookingDraft>> errors =
            validator.validate(
                draft, ValidationSteps.ContactStep.class
            );

        assertTrue(errors.isEmpty());
    }
}
```

The test above illustrates validator behavior without simulating SWF binding/requests. To verify exact events/states, add **flow execution tests**; to prove the view shows messages beside the right inputs and session retains the draft, add **HTTP integration tests** through Spring MVC.

In real projects, manage `ValidatorFactory` lifecycles cleanly (e.g., shared in a test fixture and closed on teardown), control `ClockProvider` when testing dates/times, and confirm the Bean Validation provider is supplied by the proper dependency.

### 11.2. Testing through the flow

A test calling only `beanValidator.validate(draft, ...)` **does not prove** SWF invokes the validator when the user clicks `next`. Add scenarios:

1. Start the flow at `contact`, submit invalid email via request parameters; confirm flow stays at `contact` with an error sourced at `contact.email`.
2. Fix email then `next`; confirm transition to `delivery`, with `contact` values preserved.
3. Choose `DELIVERY` leaving street blank; `next` stays at `delivery` with error attached to `delivery.address.street`.
4. Click `back`; not blocked by incomplete delivery validation, and entered values remain in flow scope.
5. Choose `PICKUP` with valid pickup point; no spurious street error appears.
6. At `review`, confirm when system state changes; service rejects safely without misattributing it to an arbitrary field error.

### 11.3. Testing over HTTP

With `MockMvc` or a full servlet container environment:

- Submit `_eventId_next` with form data to the **SWF-generated flow execution URL**, without hardcoding execution keys.
- Preserve session/cookies and CSRF tokens if security requires them.
- Verify form field paths, rendered messages, non-cleared inputs, and correct state transitions.
- Attempt requests with extra non-whitelisted fields to catch over-posting.
- If using JSP with `MockMvc`, remember `MockMvc` may only verify forwarding to the JSP without rendering full HTML; use an appropriate runtime when verifying actual rendered HTML.

## 12. Extended practice exercise

Build a **course enrollment** flow with three steps:

- **student**: full name, email, phone number.
- **course**: participation mode `ONLINE` or `OFFLINE`; if OFFLINE, must select a campus; if ONLINE, must provide a contact email.
- **review**: summary and confirmation.

Requirements:

1. Create an `EnrollmentDraft` with two child objects `StudentData` and `CourseSelection`.
2. Add field constraints for full name, email, phone number, and start date.
3. Create a class-level constraint to validate dependencies on `ONLINE/OFFLINE`.
4. Add `@Valid` at all required levels; try removing one `@Valid` deliberately to observe the difference.
5. Split validation by step using groups or an appropriate SWF state-specific mechanism.
6. Attach messages to paths like `student.email` or `course.campusId` when the field to fix is known.
7. Configure a binder whitelist per view-state.
8. Revalidate the entire draft and business permissions in the service before saving.
9. Write at least three validator unit tests, two flow tests, and one HTTP happy path with one error case.

### Review questions

**1. Why can't `@NotNull` on `BookingDraft.contact` replace `@Valid`?** Because `@NotNull` only checks whether the reference exists; `@Valid` instructs Bean Validation to cascade into `ContactData` constraints.

**2. When should you use an object-level constraint?** When validity depends on relationships across multiple fields, such as `DELIVERY` requiring an address while `PICKUP` requires a pickup point.

**3. Why not validate `DeliveryStep` right at `contact`?** Because the user has not yet had a chance to enter delivery-step data; each view-state should validate the constraints appropriate to that step.

**4. How do you make an error from a class-level constraint appear on `delivery.address.street`?** Use the `ConstraintValidatorContext` API to add the corresponding property nodes, then preserve the property path when forwarding the error to message/view.

**5. Does `@Valid` treat a `null` child object as an error?** No. If the child object is required, also declare `@NotNull`.

**6. Can data validation be performed only at the `review` step?** It should not. Each step needs early feedback so the user can correct mistakes, and the service must still revalidate all data and business invariants at save time.

## 13. Project application checklist

- [ ] The draft is a DTO suitable for multi-step forms without exposing internal entities.
- [ ] Field constraints use the right types (`@NotBlank`, `@Email`, `@NotNull`, `@Size`, `@Future`).
- [ ] Multi-field relationships are checked via clear object-level rules.
- [ ] `@Valid` is placed on every edge of the object graph requiring validation.
- [ ] Required child objects declare separate null checks if needed.
- [ ] Validation groups apply per state, with full validation before saving.
- [ ] `<binder>` restricts updates to fields belonging to the current view-state.
- [ ] Error sources/property paths match actual form field paths.
- [ ] Error messages are internationalized and rendered in the proper locations.
- [ ] `back`/`cancel` navigation is not blocked by unnecessary validation.
- [ ] The service verifies permissions, business rules, and fresh data before persisting.
- [ ] Tests cover field, object, nested paths, conversion, scope, HTTP binding, and save behavior.

**Remember:** **Field** constraints validate individual values; **object** constraints validate relationships across multiple fields; `@Valid` propagates validation through **nested data**. Combining them with per-step groups, view-state binders, and Spring Web Flow's `MessageContext` gives users errors at the right time and place, while the service retains final responsibility for business data.
