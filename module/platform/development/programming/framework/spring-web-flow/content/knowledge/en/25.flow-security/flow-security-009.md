# Restricting Bindable Properties per Screen

Spring Web Flow organizes a web journey into view-states, action-states, and transitions. At each view-state, users can submit a form to update part of the flow's data. **Binding** converts request parameters into property values on the model used by that view-state.

If the model contains both user-editable fields and server-managed fields, overly broad binding can create a mass assignment vulnerability. For example, a booking form may only need the guest name and check-in date, while the model also holds **ownerId**, **status**, **totalPrice**, and **approved**. If requests can write to those properties, a user could attempt to change ownership, self-approve an order, or alter prices by submitting parameters not shown in the UI.

Spring Web Flow lets you declare bindable properties via the **binder** element inside each view-state. Treat this list as an allowlist: each screen accepts only the fields users are allowed to update at that step. Combining allowlists with dedicated form models, validation, and business-layer permission checks makes flow data much safer.

## 1. Where Does Binding Happen in a Flow?

A view-state typically declares a model and a view. When the user submits an event from the screen, Spring Web Flow processes the request, binds allowed data onto the model, runs validation if the transition requests it, and then decides whether to transition states.

~~~text
Browser sends form + event
          |
          v
      View-state
          |
          v
   Binder allowlist
          |
          v
 Type conversion
          |
          v
      Validation
          |
     +----+-----+
     |          |
     v          v
   Errors     Valid
     |          |
     v          v
  Stay on    Transition
   view         |
                v
          Next state
~~~

The **model** attribute identifies the object used as the view-state's model. The **binder** element specifies which properties on that model the screen's request is allowed to bind. Without explicit restriction, default binding may allow more model properties to be bound than that screen needs.

Binding and validation solve two different problems:

- **Binding allowlist** determines which properties a request is allowed to update.
- **Validation** determines whether bound values satisfy data rules.

A validly formatted value can still belong to a property the user is not permitted to modify. Conversely, a property allowed to bind still needs validation before use.

## 2. Declaring an Allowlist in Each View-State

In Spring Web Flow, declare bindable properties inside the view-state's **binder** element. For instance, a booking details screen allowing updates only to guest name, check-in date, and check-out date:

~~~xml
<var name="booking" class="com.example.booking.BookingDraft"/>

<view-state id="enterBookingDetails"
            view="booking/details"
            model="booking">
    <binder>
        <binding property="guestName" required="true"/>
        <binding property="checkInDate" required="true"/>
        <binding property="checkOutDate" required="true"/>
    </binder>

    <transition on="continue" to="enterContact" validate="true"/>
</view-state>
~~~

In this example:

- The screen's model is the **booking** variable.
- Only the three listed properties belong to this screen's allowlist.
- **required="true"** requires that binding's value to be present in the request; omitting it produces a binding error.
- The **continue** transition requests validation before the flow advances to the next step.

If the model also has properties like **ownerId**, **status**, **totalPrice**, **approved**, or **paymentReference**, they are excluded from this screen's allowlist. A request injecting parameters with those names cannot use the binder to update excluded properties.

Property names must match JavaBean properties on the model and property paths supported by Spring binding. Verify spelling, getters/setters, and types when configuring flows; an invalid property path can cause binding failures at runtime.

## 3. Different Allowlists per Step

A multi-step journey typically spans multiple groups of data. Never reuse one broad binding list across all screens just because they share the same draft object.

Example booking flow with three input screens:

~~~xml
<view-state id="enterBookingDetails"
            view="booking/details"
            model="booking">
    <binder>
        <binding property="guestName" required="true"/>
        <binding property="checkInDate" required="true"/>
        <binding property="checkOutDate" required="true"/>
    </binder>
    <transition on="continue" to="enterGuestCount" validate="true"/>
</view-state>

<view-state id="enterGuestCount"
            view="booking/guests"
            model="booking">
    <binder>
        <binding property="adults" required="true"/>
        <binding property="children"/>
    </binder>
    <transition on="continue" to="enterContact" validate="true"/>
</view-state>

<view-state id="enterContact"
            view="booking/contact"
            model="booking">
    <binder>
        <binding property="email"/>
        <binding property="phone"/>
    </binder>
    <transition on="review" to="reviewBooking" validate="true"/>
</view-state>
~~~

Each screen can update only the fields listed in its own binder. For example, a request from the contact screen cannot alter guest counts or stay dates by injecting extra **adults** or **checkInDate** parameters.

When reaching a read-only review screen, omit bindable models if the screen only displays existing data. The view can read flow data for display; the confirm transition invokes an action or service reading data already stored in the flow. If the review screen genuinely allows editing certain fields, declare a model and an allowlist containing only those fields.

## 4. Using Dedicated Form Models

A view-state allowlist is an important control, yet model design also directly impacts safety. Avoid using persistence entities as form models if the entity contains administrative fields or sensitive attributes.

For example, a booking entity might contain:

~~~java
public class Booking {
    private Long id;
    private Long ownerId;
    private String guestName;
    private LocalDate checkInDate;
    private LocalDate checkOutDate;
    private String status;
    private BigDecimal totalPrice;
    private boolean approved;
    private String paymentReference;

    // Getters and setters
}
~~~

The details screen does not need direct access to all these properties. Create a form model containing only values the user is allowed to propose:

~~~java
public class BookingDetailsForm {
    private String guestName;
    private LocalDate checkInDate;
    private LocalDate checkOutDate;

    // Getters and setters
}
~~~

The service loads the entity from the database, checks ownership, and applies only allowed values from the form:

~~~java
public void updateBookingDetails(
        Long bookingId,
        Long currentUserId,
        BookingDetailsForm form) {

    Booking booking = bookingRepository.findById(bookingId)
            .orElseThrow(BookingNotFoundException::new);

    if (!booking.getOwnerId().equals(currentUserId)) {
        throw new AccessDeniedException("You do not have permission to edit this booking");
    }

    booking.setGuestName(form.getGuestName());
    booking.setCheckInDate(form.getCheckInDate());
    booking.setCheckOutDate(form.getCheckOutDate());

    bookingValidator.validate(booking);
    bookingRepository.save(booking);
}
~~~

This is intentional updating: the service copies only the values permitted by the use case. Fields such as **status**, **ownerId**, **approved**, **totalPrice**, and **paymentReference** remain strictly backend-managed.

Inside the flow, the form model can be declared in flow scope or another scope suited to the journey lifecycle. When transitioning steps, the service receives the form model and current user info from a trusted security context, then applies updates per business rules.

## 5. Binding Nested Properties

A form may need to update part of a child object, such as a contact address. Specify exact property paths:

~~~xml
<view-state id="enterAddress"
            view="booking/address"
            model="booking">
    <binder>
        <binding property="address.city" required="true"/>
        <binding property="address.postalCode" required="true"/>
    </binder>
    <transition on="continue" to="reviewBooking" validate="true"/>
</view-state>
~~~

This list exposes only the two child properties the screen may update. Avoid placing the entire **address** object on the allowlist if the form only needs city and postal code. If the model contains fields like **addressId**, **verified**, **countryPolicy**, or internal control metadata, keep them managed by the service.

Before using nested property paths, ensure the parent object is initialized and provides proper getters/setters. Also verify type conversion, length, format, and value-range rules for each field.

With collections or complex structures, avoid broad wildcard bindings or letting clients pick arbitrary indices without clear necessity. Restrict allowed elements and operations, validate collection sizes, verify each element belongs to the proper aggregate, and enforce edit permissions in the service.

## 6. Required, Conversion, and Validation

The **required** attribute on a binding verifies that a value is present in that screen's request. It does not replace business rules:

| Mechanism | Checks | Example |
|---|---|---|
| Allowlist | Is the request allowed to bind this property? | Contact screen binds only email and phone. |
| Required binding | Did the request provide a value for a mandatory binding? | Stay dates screen must supply `checkInDate`. |
| Conversion | Can the request value convert to the model's type? | Date string converts to `LocalDate` via configured converter. |
| Validation | Are post-binding values valid? | Check-out date must be after check-in date. |
| Authorization | Does the current user have permission to make the change? | Only the booking owner or authorized staff can update the record. |

For example, a date string might convert successfully into `LocalDate` yet still lie in the past. Binding does not check that rule; a validator must inspect it after binding completes.

Similarly, a property being on the allowlist does not mean the user can edit every record having that property. The service must still verify the user holds permission on the target object.

## 7. Do Not Trust Hidden Fields or Out-of-Form Parameters

Hiding a field with CSS, omitting an input, or using HTML hidden inputs provides no security. Users can edit the DOM or craft requests containing any parameter names they choose.

Example valid form:

~~~jsp
<form:form method="post" modelAttribute="booking">
    <label for="guestName">Guest Name</label>
    <form:input id="guestName" path="guestName"/>

    <label for="checkInDate">Check-in Date</label>
    <form:input id="checkInDate" path="checkInDate"/>

    <label for="checkOutDate">Check-out Date</label>
    <form:input id="checkOutDate" path="checkOutDate"/>

    <button type="submit" name="_eventId_continue">Continue</button>
</form:form>
~~~

A tampered request could send extra parameters:

~~~text
guestName=Nguyen Van A
checkInDate=2026-12-10
checkOutDate=2026-12-12
status=APPROVED
ownerId=999
totalPrice=1
approved=true
~~~

If the binder permits only the first three properties, the extra parameters will not be bound onto the model through that view-state. Nonetheless, still protect all other update paths and never use raw unvalidated request parameters directly inside actions or services.

## 8. Binding Allowlists Do Not Replace Other Security Layers

Restricting property binding protects the model against unintended field updates. It does not authenticate users, verify record access rights, or protect every request type.

Security layers must work together:

- **Authentication:** establishes the current user from a trusted login mechanism.
- **Authorization:** checks whether the user may view, edit, or confirm the business object.
- **Binding allowlist:** limits which properties each view-state's form may update.
- **Validation:** checks field values, cross-field relationships, and business invariants.
- **CSRF protection:** guards state-changing requests per Spring Security configuration and the app's form token mechanism.
- **Transactions and concurrency control:** protects data when multiple requests update the same object.

Never take **ownerId**, **role**, **userId**, or admin privileges from forms to decide request permissions. Those values must come from the principal or a verified server-side data source.

Events are also request data. Users may submit an event different from the displayed buttons. Flows should declare only valid transitions; target actions and services must still check business conditions and permissions before causing side effects.

## 9. Common Configuration Mistakes

### Omitting `binder` on Screens with Sensitive Models

If a view-state uses a large model without an allowlist, many properties may be eligible for binding under default behavior. Declare explicit `binder` elements for screens accepting user input.

### Reusing One Broad Allowlist Across All Steps

A contact form does not need permission to update stay dates or payment status. Create per-view-state binders listing only that step's fields.

### Using Persistence Entities as Form Models

Entities typically contain IDs, owners, statuses, computed totals, and audit fields. Use DTOs/form models with minimal field sets to reduce mass assignment risk and decouple UI from persistence structure.

### Treating `required` as Complete Validation

`required` only enforces presence of a binding value. Format, value ranges, cross-field constraints, and business rules still need validation.

### Treating Hidden Inputs as Trusted Data

Hidden inputs can be altered. Never use hidden values as authority for permissions, prices, approval status, or ownership.

### Protecting Only the Flow While Forgetting Services

A service may be invoked from controllers, batch jobs, or other APIs. Rules governing which fields may change and who may change them must be enforced at the business layer, not only in flow XML.

### Overly Broad Nested Property Paths

Allowing an entire child object or collection to bind can expose fields outside the screen's scope. Enumerate each required property individually and validate structures before binding.

## 10. Testing Per-Screen Allowlists

Tests must confirm both valid submissions and requests deliberately injecting extra properties. Important cases include:

1. **Bind allowed fields.** Submit guest name and stay dates; confirm the model receives the exact values.
2. **Inject forbidden fields.** Add `status`, `ownerId`, `approved`, and `totalPrice`; confirm server-managed values remain unchanged.
3. **Cross-screen parameter injection.** Send a property allowed only on the dates step from the contact screen; confirm the contact screen's binder does not update that property.
4. **Missing required field.** Omit a mandatory parameter; confirm binding errors display and the transition halts.
5. **Invalid format.** Send an unparseable date; confirm conversion errors are handled cleanly.
6. **Valid type but invalid business rule.** Send check-out date before check-in date; confirm the validator rejects it.
7. **Nested properties.** Submit valid city and postal code while also injecting `verified`; only listed properties update.
8. **Forged identifiers.** Alter `ownerId` or `bookingId` in the request; the service still checks permissions against the principal and real record.
9. **Unexpected events.** Send an event lacking a transition; the flow executes no unauthorized actions.
10. **Other call paths.** Call the service outside the flow; business rules still apply.

At the integration level, launch the real flow, send requests with both valid and forged parameters, and inspect the model, message context, current state, and database records. Do not stop at checking whether HTML hides the inputs.

## 11. Safe Binding Design Workflow

When adding a data-entry view-state, follow these steps in order:

1. Identify exactly which fields the user needs to edit on that screen.
2. Use a form model or DTO containing the field set suited to that use case.
3. Declare **model** on the view-state and configure a `binder` listing only allowed properties.
4. Mark mandatory bindings with **required** when the request must supply them.
5. Configure converters and validators to check types, formats, and cross-field conditions.
6. Keep server-managed fields such as owner IDs, roles, statuses, prices, and payment results outside the allowlist.
7. Verify record permissions and apply updates via a business service.
8. Test forged requests, per-screen binding, and alternative service call paths.

When screen requirements change, update the allowlist alongside the form model and tests. Never widen a `binder` just to silence a binding error before confirming the user truly has permission to edit that field.

## 12. Key Takeaways

The **binder** element in a view-state restricts which properties are bound on each screen. Declare separate allowlists per step, bind only user-editable fields, and prefer dedicated form models over full entities. The **required** attribute checks data presence; converters and validators handle types, formats, and business rules.

Allowlists do not replace authentication, authorization, CSRF protection, or transaction control. Services must still verify record permissions and apply only business-permitted updates. Testing with requests that inject forbidden fields is how you verify the binder genuinely protects the model rather than relying on the UI.
