# Flow-Specific Resource Bundles

> **Chapter:** Messages and Internationalization  
> **Goal:** Organize UI strings, validation messages, and business feedback in a resource bundle dedicated to a single Spring Web Flow; understand naming, locale resolution, coordination with shared message sources, passing arguments, testing, and deploying translations without leaking content across flows.

## 1. Why Does a Flow Need Its Own Resource Bundle?

An application can have multiple journeys:

- `booking`: consultation scheduling.
- `checkout`: order payment.
- `profile`: personal information updates.
- `support`: support agents looking up and handling requests.

Each flow has distinct terminology and messages. For example, "slot" in `booking` means an appointment time slot, whereas "delivery slot" in `checkout` can mean a shipping window. If all strings live in one application-wide file, teams can accidentally reuse a key in the wrong context or edit one translation and break multiple screens.

A **flow-specific resource bundle** groups messages meaningful only within one journey into a resource set attached to that flow. Spring Web Flow supports per-flow message resources; in the standard configuration, the bundle is placed in the flow definition's resource directory and named after the **flow ID**.

Example:

~~~text
flows/
  booking/
    booking-flow.xml
    booking.properties
    booking_vi.properties
    booking_en.properties
    views/
      choose-slot.html
      review.html
  checkout/
    checkout-flow.xml
    checkout.properties
    checkout_vi.properties
    checkout_en.properties
~~~

In this example, `booking.properties` belongs to the `booking` flow; `checkout.properties` belongs to the `checkout` flow. Locale-specific files supply the corresponding translations.

**Primary benefits:** clear message scoping, contextual keys, translations managed alongside the flow, and fewer collisions with messages from other workflows.

## 2. What Is a Resource Bundle?

A resource bundle is a key/value resource set that separates display text from code and flow definitions. In Java/Spring, the common format is `.properties` files:

~~~properties
booking.title=Book a consultation
booking.slot.required=Please choose a time slot.
booking.slot.unavailable=The selected time slot is no longer available.
booking.review.heading=Review booking details
booking.confirm=Confirm booking
~~~

Code and XML reference **keys**:

~~~java
new MessageBuilder()
        .error()
        .source("slotId")
        .code("booking.slot.unavailable")
        .defaultText("Time slot is no longer available.")
        .build();
~~~

Views can use keys for headings, labels, buttons, or guidance. When the locale changes, the message source finds the matching value without changing navigation logic.

### 2.1. Separating Meaning from Wording

Do not write:

~~~java
messages.addMessage(new MessageBuilder()
        .error()
        .defaultText("The selected time slot is no longer available.")
        .build());
~~~

if the application needs multi-language support and centralized translation management. Attach a stable code:

~~~java
messages.addMessage(new MessageBuilder()
        .error()
        .source("slotId")
        .code("booking.slot.unavailable")
        .defaultText("The selected time slot is no longer available.")
        .build());
~~~

`code` identifies the content; `defaultText` is the fallback when the code cannot be resolved by the configured mechanism. Do not use a full UI sentence as the key, because editing wording would force changes across Java code, XML, or templates.

## 3. Naming Bundles by Flow ID

In Spring Web Flow's standard flow resource layout, **the flow-specific message bundle is named after the flow ID** and sits next to the flow definition/resources.

Example when the flow ID is `booking`:

~~~text
booking/
  booking-flow.xml
  booking.properties
  booking_vi.properties
  booking_en.properties
~~~

The Flow ID is the logical name registered in `FlowRegistry`, while the XML filename is part of the resource structure. In the example above, both use `booking` for easy recognition.

### 3.1. Paths Must Match Flow Resource Locations

Another layout:

~~~text
src/main/resources/
  flows/
    appointment/
      appointment-flow.xml
      appointment.properties
      appointment_vi.properties
    account/
      account-flow.xml
      account.properties
      account_vi.properties
~~~

If `appointment` and `account` are two distinct flow IDs, each flow has an independent message set. Do not drop all files into an unrelated directory and assume Web Flow will automatically find them.

**Version/configuration note:** how Web Flow discovers resource bundles depends on the resource loader, flow location, and application message source configuration. When a flow definition does not sit next to its bundle under the standard convention, consult your version's documentation or configure the message source explicitly. Do not simply rename a file and assume every classpath layout is scanned automatically.

### 3.2. Do Not Confuse Flow ID with View-State Names

Suppose:

~~~xml
<flow id="booking">
    <view-state id="chooseSlot" view="booking/choose-slot"/>
    <view-state id="review" view="booking/review"/>
</flow>
~~~

`booking` is the flow scope; `chooseSlot` and `review` are state IDs. The flow bundle is normally `booking.properties`, without requiring `chooseSlot.properties` and `review.properties`.

If a state has lots of specialized terminology, organize keys by prefix:

~~~properties
booking.chooseSlot.title=Choose a time slot
booking.chooseSlot.help=Select a time that fits your schedule.
booking.review.title=Review appointment
booking.review.confirm=Book appointment
~~~

Prefixes group messages by state while keeping **one dedicated bundle per flow**.

## 4. Flow-Specific Bundles vs. Shared Message Sources

Not every message belongs duplicated across every flow. An application typically has two groups:

| Scope | Example | Appropriate home |
| --- | --- | --- |
| Application-wide | "Save", "Cancel", "Required field", generic system errors | Application-wide MessageSource |
| Single-flow only | "Consultation slot sold out", "Invalid booking confirmation code" | Flow-specific resource bundle |

Global example:

~~~properties
# messages.properties
common.save=Save
common.cancel=Cancel
common.back=Back
common.next=Continue
common.required=This field is required.
common.unexpected=An error occurred. Please try again later.
~~~

Booking-specific example:

~~~properties
# booking.properties
booking.title=Book a consultation
booking.slot.required=Please choose a time slot.
booking.slot.unavailable=The selected time slot is no longer available.
booking.confirmation.pending=Checking booking status.
~~~

### 4.1. Resolving Messages by Scope

In a typical configuration, Web Flow can resolve messages within flow-bound resources while coordinating with a parent/application-wide message source. The goals are:

1. A flow finds its own domain-specific content.
2. Shared content can be reused from the application message source.
3. If a key is missing, the application has an intentional fallback instead of rendering a blank string.

**Exact precedence and fallback order depend on version and message source configuration.** Never assert that a flow bundle always overrides the global bundle in every setup, or vice versa. If the same key exists in both places, write an integration test to confirm which source wins in your actual configuration.

### 4.2. Rules for Deciding Where a Key Belongs

- If a message only has meaning in `booking`, use the `booking.` prefix and the booking bundle.
- If multiple flows genuinely share the same meaning and wording, use a global `common.` key.
- If two flows use similar wording with different business meanings, keep separate keys so they can be translated independently.
- Avoid copying the entire global bundle into every flow; that creates duplicate translations that quickly drift out of sync.

## 5. Localization by Locale

Java resource bundles support locale-based filenames. Example:

~~~text
booking.properties       # Default bundle
booking_vi.properties    # Vietnamese
booking_en.properties    # English
booking_vi_VN.properties # Vietnamese, Vietnam
booking_en_US.properties # English, United States
~~~

The active locale can come from:

- Request locale resolved by Spring MVC.
- Cookie/session or user profile per application policy.
- Browser `Accept-Language` header.
- An explicit language switcher in the UI.

Resource bundles only supply translations. **They do not decide which locale a user is using**; the application must determine and pass the locale into message resolution.

### 5.1. Bilingual Example

**booking_vi.properties**

~~~properties
booking.title=Đặt lịch tư vấn
booking.chooseSlot.title=Chọn khung giờ
booking.chooseSlot.required=Vui lòng chọn khung giờ.
booking.slot.unavailable=Khung giờ vừa chọn không còn trống.
booking.review.title=Kiểm tra thông tin đặt lịch
booking.review.confirm=Đặt lịch
booking.success=Bạn đã đặt lịch thành công.
booking.pending=Chúng tôi đang xác nhận lịch hẹn của bạn.
~~~

**booking_en.properties**

~~~properties
booking.title=Book a consultation
booking.chooseSlot.title=Choose a time slot
booking.chooseSlot.required=Please choose a time slot.
booking.slot.unavailable=The selected time slot is no longer available.
booking.review.title=Review your booking
booking.review.confirm=Confirm booking
booking.success=Your booking has been confirmed.
booking.pending=We are checking the status of your booking.
~~~

The same key expresses the same meaning. When the locale is `vi`, Vietnamese text is chosen; when the locale is `en`, English text is chosen per locale resolution rules.

### 5.2. Fallback When a Translation Is Missing

Suppose `booking_vi.properties` lacks `booking.pending`. Java/Spring may fall back to a less specific resource such as `booking.properties` or a parent message source, depending on configuration.

A safe strategy:

1. Maintain a default bundle containing all required keys.
2. Add translations for every supported locale.
3. Allow intentional fallbacks when a translation is missing.
4. Add tests to catch missing keys before release.
5. Never expose internal keys such as `booking.pending` to end users.

Do not use default text in the wrong language to hide missing translations. A technical fallback avoids blank screens, but language quality still needs oversight.

## 6. Locale Can Change Between Requests in One Flow

Multi-step flows span multiple HTTP requests. A user may switch languages while on `review` and then return to `chooseSlot`.

A sound structure:

~~~text
FlowExecution:
  flowScope.booking = bound business data
  current state = review

Request 1:
  locale = vi
  render booking_vi.properties

User changes locale

Request 2:
  locale = en
  render booking_en.properties
  flowScope.booking retains business values
~~~

**Do not store translated sentences as business data in `flowScope`.** Store service codes, quantities, dates/times, or IDs; let the view re-resolve messages for the current locale.

### 6.1. Message Locale and Data Formatting Are Related Concerns

A Vietnamese page may display `1.234,50`, while English displays `1,234.50`. Message bundles translate labels and sentences; formatters/converters handle locale-specific formatting of numbers, dates, and currencies.

Do not hardcode pre-formatted number strings in resource bundles when an appropriate formatter can be used. Likewise, do not infer from a message's locale that all form inputs were parsed using that same locale; conversion/binding must be configured separately.

## 7. Resource Bundles for Validation

Spring Web Flow supports validation through its binding/message mechanism. Validators can add messages by code:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

public class BookingValidator {

    public void validateChooseSlot(
            BookingDraft draft, ValidationContext context) {

        if (draft.getSlotId() == null) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .source("slotId")
                            .code("booking.chooseSlot.required")
                            .defaultText("Please choose a time slot.")
                            .build());
        }
    }
}
~~~

Bundles:

~~~properties
# booking_vi.properties
booking.chooseSlot.required=Vui lòng chọn khung giờ.
booking.attendees.range=Số người phải từ {0} đến {1}.
~~~

~~~properties
# booking_en.properties
booking.chooseSlot.required=Please choose a time slot.
booking.attendees.range=Attendees must be between {0} and {1}.
~~~

In this example, `source("slotId")` identifies the related field; `code(...)` is the key for looking up the translation. The view must render field-attached messages in the right place. Actual code generation and resolution also depend on the configured validator, binding, and message source.

### 7.1. Conversion Errors Can Have Different Codes

If a request sends `attendees=abc` when the target property is `Integer`, the error happens during conversion/binding before the validator ever sees an integer to check range.

Do not assume the auto-generated conversion error code is `booking.attendees.range`. Inspect the codes produced by Web Flow/Spring Binding in your active version and provide matching mappings if you want exact localization.

### 7.2. Avoid Emitting Two Messages for One Failure

If the binder already reported a conversion error, the validator should not add a second error saying "attendees must be between 1 and 8" when no numeric value exists yet. Distinguish:

- **Conversion error:** cannot construct a Java value.
- **Validation error:** Java value exists, but violates a constraint.
- **Business outcome:** value is valid, but the resource is no longer available.

The resource bundle can hold keys for all three, while each message-emitting layer stays within its responsibility.

## 8. Resource Bundles for View Labels, Guidance, and Buttons

Beyond errors, a flow bundle can hold UI copy:

~~~properties
booking.chooseSlot.title=Choose a time slot
booking.chooseSlot.description=Select a time that fits your schedule.
booking.chooseSlot.slotLabel=Time slot
booking.chooseSlot.attendeesLabel=Number of attendees
booking.actions.back=Back
booking.actions.next=Continue
booking.actions.cancel=Cancel
booking.review.title=Review booking details
booking.review.confirm=Book appointment
~~~

Grouping keys by state and role helps translators understand context. A key like `booking.actions.back` can be shared across states in the same flow, while `booking.chooseSlot.slotLabel` is dedicated to the slot-selection screen.

### 8.1. View Templates Only Reference Keys

Template pseudocode example:

~~~html
<h1>#{booking.chooseSlot.title}</h1>
<p>#{booking.chooseSlot.description}</p>
<label for="slotId">#{booking.chooseSlot.slotLabel}</label>
<button type="submit" name="_eventId_next">
  #{booking.actions.next}
</button>
~~~

This is **conceptual illustration**; exact syntax differs across JSP, Thymeleaf, or whichever view technology your app uses. Do not assume `#{...}` works in every template engine.

If views are rendered by an engine integrated with Spring `MessageSource`, configure view resolvers/message expressions per that engine and test with real locales.

## 9. Messages in Actions: Localized Business Outcomes

Suppose the user picked a type-valid `slotId`, but someone else just booked that slot. The service returns `SLOT_UNAVAILABLE`; the action emits a message:

~~~java
context.getMessageContext().addMessage(
        new MessageBuilder()
                .error()
                .source("slotId")
                .code("booking.slot.unavailable")
                .defaultText("The selected time slot is no longer available.")
                .build());

return new Event(this, "slotUnavailable");
~~~

Flow:

~~~xml
<action-state id="reserve">
    <evaluate expression="bookingAction.reserve(requestContext)"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

Bundles:

~~~properties
# booking_vi.properties
booking.slot.unavailable=Khung giờ vừa chọn không còn trống. Vui lòng chọn lại.
~~~

~~~properties
# booking_en.properties
booking.slot.unavailable=The selected time slot is no longer available. Please choose another.
~~~

**Messages and events have distinct roles:** the message explains to the user; the `slotUnavailable` event selects the transition. Resource bundles do not control flow execution.

### 9.1. Message Lifecycle Across State Transitions

A message added in an `action-state` may need to appear on the subsequent `view-state`. Verify how Web Flow and your view engine preserve and display messages, especially across redirects or paused executions.

If a message must outlive the `MessageContext` lifecycle, keep an **outcome code** in an appropriate scope and resolve it again on the target view. Avoid storing translated sentences in the general HTTP session because:

- Users may switch locales.
- Multiple tabs may display the wrong message.
- Stale messages may linger after the user already corrected the issue.

## 10. Parameterized Messages and Formatting

A key can include parameters:

~~~properties
# booking_vi.properties
booking.attendees.range=Số người phải từ {0} đến {1}.
booking.slot.remaining=Khung giờ này còn {0} chỗ.
booking.fee=Phí tư vấn: {0}
~~~

~~~properties
# booking_en.properties
booking.attendees.range=Attendees must be between {0} and {1}.
booking.slot.remaining=This time slot has {0} places remaining.
booking.fee=Consultation fee: {0}
~~~

Code can pass arguments to `MessageBuilder`:

~~~java
context.getMessageContext().addMessage(
        new MessageBuilder()
                .warning()
                .code("booking.slot.remaining")
                .args(2)
                .defaultText("Few places remain in this time slot.")
                .build());
~~~

Argument formatting depends on the message source/`MessageFormat` and locale. For currencies, dates/times, or plurals, use meaningful data types and proper formatters instead of manual string concatenation.

### 10.1. Quotes and Braces in Properties Files

Java-style resource bundles use `MessageFormat` escaping and formatting rules when a message has arguments. Single quotes, curly braces, or backslashes may require escaping depending on the text.

Example:

~~~properties
booking.welcome=Hello {0}, you selected package {1}.
~~~

If content includes literal `'` or `{`, test the message after resolution rather than merely reading the properties file. A syntactically valid properties file does not guarantee the formatted string renders properly for all arguments.

### 10.2. Plurals and Language Differences

Not every language follows English pluralization rules. A simple template:

~~~properties
booking.slot.count=You have {0} slots.
~~~

may be insufficient for languages needing multiple plural forms. When copy requires complex plural rules, use your application's pluralization/i18n mechanism or split messages by explicit outcomes; never append `"s"` in Java.

## 11. Resource Bundles for Subflows

A parent flow `booking` can call a subflow `verifyContact`. The subflow owns its own copy:

~~~text
flows/
  booking/
    booking-flow.xml
    booking.properties
    verifyContact/
      verifyContact-flow.xml
      verifyContact.properties
      verifyContact_vi.properties
~~~

Example:

**booking.properties**

~~~properties
booking.title=Book a consultation
booking.confirm=Book appointment
booking.contact.verified=Contact information has been verified.
~~~

**verifyContact.properties**

~~~properties
verifyContact.title=Verify contact information
verifyContact.code.required=Please enter the verification code.
verifyContact.code.invalid=Incorrect verification code.
verifyContact.code.expired=Verification code has expired.
~~~

The subflow owns screens and messages specific to verification. The parent flow owns messages for the booking journey.

### 11.1. The Parent Flow Should Not Depend on Subflow Internal Keys

If the parent flow wants to show verification results, receive an **outcome or structured data** from the subflow and create a parent-flow message when needed.

~~~xml
<subflow-state id="verifyContact" subflow="verifyContact">
    <input name="email" value="flowScope.booking.email"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="contact"/>
</subflow-state>
~~~

The subflow can end with `verified`; the parent flow decides to emit `booking.contact.verified` if the user needs confirmation on the review screen.

Never assume a subflow's `MessageContext` will always render inside the parent flow, or that the subflow's bundle will automatically resolve keys in parent views.

## 12. Reusing Keys and Avoiding Collisions

Two flows might accidentally both define a `title` key with different meanings. When resources resolve across multiple message sources, generic keys make tracing difficult.

Use namespaced keys:

~~~properties
booking.title=Book a consultation
checkout.title=Order checkout
profile.title=Personal profile
support.title=Customer support
~~~

Even inside a flow-specific bundle, prefixing with the flow ID remains helpful even though the bundle is already scoped:

- Easier to promote a key to the global bundle later if needed.
- Easier to grep, review, and locate usages.
- Reduces collisions if multiple message sources are combined.
- Helps translators understand context when keys are exported to translation tools.

### 12.1. When to Promote a Key from a Flow to Global

Move a key only when flows truly share **the exact same meaning and translation requirements**. For example, `common.cancel` can be shared. By contrast, "Cancel booking" and "Cancel payment transaction" may carry different policies, so keep separate keys.

Do not move keys to global merely to reduce file count; content ownership boundaries matter more than file count.

## 13. Message Source Configuration and Spring Integration

Spring Framework provides the `MessageSource` abstraction to resolve messages by code, arguments, and locale. An application can configure an application-wide source using `ResourceBundleMessageSource` or `ReloadableResourceBundleMessageSource` depending on the environment.

Example Spring XML configuration for shared bundles:

~~~xml
<bean id="messageSource"
      class="org.springframework.context.support.ResourceBundleMessageSource">
    <property name="basenames">
        <list>
            <value>messages</value>
            <value>validation</value>
        </list>
    </property>
    <property name="defaultEncoding" value="UTF-8"/>
</bean>
~~~

This is an illustrative **application-wide** configuration. It does not prove Web Flow has discovered all flow-specific bundles. Flow resource bundles and parent message sources must be configured and wired according to your version.

### 13.1. Flow-Specific Resources Are Not Always Global Basenames

One option is adding every flow bundle to the global basename list:

~~~xml
<property name="basenames">
    <list>
        <value>messages</value>
        <value>flows.booking.booking</value>
        <value>flows.checkout.checkout</value>
    </list>
</property>
~~~

That approach **turns flow bundles into application-wide message source resources** and can cause key collisions or break isolation. Use it only if the architecture deliberately wants one shared message source and you clearly understand basename precedence.

If you want Web Flow's flow-specific mechanism, keep the per-flow resource layout and configure `FlowBuilderServices`/message sources per your version. Do not simultaneously register the same bundle in multiple places without testing precedence.

### 13.2. Do Not Guess Configuration APIs from Another Version

Projects may use:

- Spring Web Flow 2.x with XML namespaces.
- Spring Web Flow configured via Java configuration.
- Separate Spring MVC and `MessageSource` setups.
- JSP/Thymeleaf view engines or another rendering stack.

Class names, extension points, how flow-specific message sources are created, and configuration syntax can vary across versions. Before applying, verify your actual dependencies and corresponding APIs. This lesson focuses on **resource organization models and resolution principles**, rather than guaranteeing a single XML snippet runs verbatim across every version combination.

## 14. Encoding and Properties File Rules

Resource bundle files containing Vietnamese characters must be saved with the right encoding. With Spring `MessageSource`, configuring UTF-8 encoding prevents garbled diacritics.

Example content:

~~~properties
booking.title=Đặt lịch tư vấn
booking.error=Không thể hoàn tất yêu cầu.
~~~

### 14.1. Checking Encoding at Build and Runtime

- Save files in UTF-8 according to project conventions.
- Configure the message source with the matching encoding if the API supports it.
- Verify how the Java runtime reads resource bundles for your JDK/version.
- Do not assume a file looking right in your editor means runtime reads it properly.
- Add an integration test retrieving a Vietnamese message and asserting exact diacritics.

Different JDK versions have different histories regarding default resource bundle encoding. Therefore, **explicitly declaring encoding and testing at runtime** is less environment-fragile.

### 14.2. Special Characters

In `.properties` files, `=`, `:`, leading whitespace, backslashes, and newlines have specific escaping rules. If translated sentences include special characters, test properties parsing and resolved messages after loading.

Never insert manual newlines into message values purely for file formatting. If line breaks are needed in the UI, let the view control layout or use separate keys per paragraph.

## 15. Testing Flow-Specific Bundles

Tests must prove **the right bundle is selected**, with the right locale and fallback. Checking file existence alone is not enough.

| Test level | Scenario | Expected outcome |
| --- | --- | --- |
| Resource test | `booking` flow with `vi` locale | Resolves `booking` keys in Vietnamese |
| Resource test | `booking` flow with `en` locale | Resolves the same keys in English |
| Isolation test | `checkout` flow resolves its own key | Does not accidentally pull `booking` text |
| Fallback test | Key missing in locale-specific bundle | Uses configured fallback |
| Validation test | Empty `slotId` | Message code `booking.chooseSlot.required` |
| Action test | Slot already taken | Message `booking.slot.unavailable` and event `slotUnavailable` |
| View integration | Render `chooseSlot` in Vietnamese | Title, labels, buttons, and errors in Vietnamese |
| View integration | Render `chooseSlot` in English | English text, no raw keys |
| Subflow test | `verifyContact` subflow | Verification messages come from subflow bundle |
| Parent flow test | Receives `verified` outcome | Parent flow renders its own message if needed |
| Encoding test | Read Vietnamese accented strings | No mojibake corruption |
| Missing-key test | Use untranslated key | Test catches missing key per locale |

### 15.1. Testing Isolation Between Two Flows

Suppose both bundles define a `title` key:

~~~properties
# booking.properties
title=Đặt lịch tư vấn
~~~

~~~properties
# checkout.properties
title=Thanh toán đơn hàng
~~~

Test within each flow's context:

~~~text
resolve(flow="booking", key="title")  -> "Đặt lịch tư vấn"
resolve(flow="checkout", key="title") -> "Thanh toán đơn hàng"
~~~

This is pseudocode. If the system only uses a global `MessageSource` without flow-specific resolution, the test will reveal that the two colliding keys are no longer isolated. In that case, switch to namespaced keys or reconfigure message sources.

### 15.2. Testing Precedence and Fallback Order

Place a key in both the flow bundle and the global bundle:

~~~properties
# booking.properties
common.cancel=Cancel booking
~~~

~~~properties
# messages.properties
common.cancel=Cancel
~~~

In your actual setup, check which source takes precedence. Then remove the key from the flow bundle and verify fallback. **Do not treat assumptions about precedence as a contract without version-specific tests.**

### 15.3. Testing Locale Changes Across Requests

A browser/MockMvc scenario:

1. Open the `booking` flow in locale `vi`.
2. Choose a slot and proceed to `review`.
3. Change locale to `en` using the application's mechanism.
4. Continue rendering the next `view-state`.
5. Verify draft data did not change while copy resolves in the new locale.

If the application locks a locale for the entire conversation, results may differ. What matters is **a clear locale policy backed by tests**.

## 16. Managing Translations as Flows Evolve

When changing a flow definition or validator, keys get added, renamed, or deleted. Manage resource bundles as part of the UI contract:

- Every key referenced in flows/views/validators must have a default entry.
- All supported locales must be updated together.
- Obsolete keys must be found and removed during review.
- Do not change the meaning of a key shared in multiple places without auditing usages.
- Translators need context and placeholder explanations, not just raw key/value lists.

### 16.1. Key Tracking Table

| Key | Where used | VI | EN | Status |
| --- | --- | --- | --- | --- |
| booking.chooseSlot.title | `chooseSlot` view | Yes | Yes | Complete |
| booking.chooseSlot.required | Validator | Yes | Yes | Complete |
| booking.slot.unavailable | `reserve` action | Yes | Yes | Complete |
| booking.status.unknown | `pending` view | Yes | Missing | Needs translation |

This table illustrates a review workflow, not a metadata file generated by Web Flow.

### 16.2. Avoid Arbitrary Key Renames

A key may be referenced from:

- Java `MessageBuilder.code(...)`.
- Validators.
- JSP/Thymeleaf templates.
- XML expressions or actions.
- Automated tests.

When renaming `booking.slot.unavailable` to `booking.slot.taken`, update every reference and translation bundle. Searching the repository for keys and running missing-key tests prevents messages from silently falling back to default text.

## 17. Messages Must Never Become Business Truth

Resource bundles hold only **display text**, never the true state of a booking.

For example, `booking.success=Your booking has been confirmed` must only be shown after the service confirms the transaction committed. If the service times out after sending a write command and the outcome is unknown, use a message like `booking.pending` and allow reconciliation by request ID.

~~~mermaid
flowchart TD
    A["BookingService.reserveOnce(requestId)"] --> B{"Outcome known?"}
    B -->|"Confirmed"| C["Event booked"]
    C --> D["Resolve booking.success by locale"]
    B -->|"Slot unavailable"| E["Event slotUnavailable"]
    E --> F["Resolve booking.slot.unavailable"]
    B -->|"Commit uncertain"| G["Event statusUnknown"]
    G --> H["Resolve booking.pending"]
    H --> I["Look up by requestId"]
~~~

### 17.1. Never Drive Flow Logic from Translated Text

Wrong:

~~~java
if (messageText.equals("Booking confirmed")) {
    // ...
}
~~~

Right: use typed enums/outcomes/events from the service, and use message codes solely for display:

~~~java
if (outcome.isBooked()) {
    return new Event(this, "booked");
}
~~~

Translated text can vary by locale, phrasing tweaks, or product copy; control logic must stay independent of display strings.

### 17.2. Never Put Sensitive Data into Properties Files

Bundles are static resources packaged into artifacts and readable by anyone with repository access. Never put tokens, passwords, customer data, or secret configuration in resource bundles.

Arguments passed to messages must also be safely escaped when rendering HTML. A translation is not implicitly trusted HTML.

## 18. Common Mistakes

**Placing bundles in the wrong location.** The flow cannot find its private messages because the files sit outside the resource layout expected by the loader. Verify flow ID, location, and resource resolver.

**Naming files after state IDs instead of the flow ID.** Violates the standard flow-specific convention, so the bundle is not discovered. Identify the flow ID and basename clearly.

**Putting every key into the global bundle.** Flows easily misuse terminology, collide on keys, and break each other on edits. Move flow-specific keys to their own bundles.

**Copying the entire global bundle into every flow.** Creates duplicate translations that drift apart. Keep only flow-specific keys in flow bundles.

**Assuming precedence order.** The same key exists in both flow and global bundles without testing which source wins. Test precedence/fallback against your real configuration.

**Locale not propagated properly.** `booking_vi.properties` exists, yet requests still resolve the default locale. Check `LocaleResolver`/`LocaleContext` and how the flow resumes requests.

**Using translated sentences as keys.** Copy edits break code references. Use stable semantic keys.

**Missing translations going unnoticed.** Some screens show raw keys or wrong-language default text. Add missing-key tests for every locale.

**Using `MessageContext` as a long-term message store.** Messages follow the processing lifecycle; to carry feedback across broader transitions, pass outcome codes or structured data.

**Formatting numbers/dates inside properties.** Message bundles do not replace converters/formatters. Use locale-aware formatters for dynamic data.

**Displaying success messages too early.** A message does not commit a transaction. Show success only after the service confirms a durable outcome.

## 19. Practice Exercise: Splitting Messages for Booking and Checkout

An application currently has one `messages.properties` containing all copy for both the booking and checkout flows. Sample keys:

~~~properties
title=Book appointment
confirm=Confirm
unavailable=No longer available
pending=Processing
~~~

The team wants to split copy by flow and support Vietnamese/English.

**Requirements:**

1. Create resource layouts for `booking` and `checkout`; name bundles by flow ID and create files for supported locales.
2. Move flow-specific keys such as `booking.slot.unavailable` and `checkout.stock.unavailable` into their respective bundles.
3. Keep shared keys like `common.cancel` in the application-wide bundle if both flows truly share the same meaning.
4. Write VI/EN translations with matching keys and meanings.
5. Update the booking validator to use `booking.chooseSlot.required`.
6. Update the booking action to emit `booking.slot.unavailable` when the service returns a sold-out outcome.
7. Ensure booking views reference keys only, without hardcoding Vietnamese or English copy.
8. Add tests proving the same `title` key resolves appropriately per flow if flow-specific resolution is enabled.
9. Add precedence tests when a key exists in both a flow bundle and the global bundle.
10. Switch locales between two requests of the flow and verify the draft stays intact while copy changes.
11. Add missing-key tests to catch untranslated EN keys.
12. Verify the "booked successfully" message appears only after the service confirms commit.

**Suggested structure:**

~~~text
flows/
  booking/
    booking-flow.xml
    booking.properties
    booking_vi.properties
    booking_en.properties
  checkout/
    checkout-flow.xml
    checkout.properties
    checkout_vi.properties
    checkout_en.properties
messages.properties
messages_vi.properties
messages_en.properties
~~~

This is an illustrative layout. Adjust it to match your project's actual flow locations and resource loaders.

**Acceptance criteria:** flow-specific messages do not leak across flows; shared messages are not duplicated; locale is resolved consistently; every key has clear fallback; views, validators, and actions share the same key contract; business state never depends on translated text.

## 20. Summary and Self-Check Questions

Flow-specific resource bundles help manage **language and UI copy along the boundaries of a single journey**. In Spring Web Flow's standard structure, the bundle shares the flow ID name and sits alongside the flow definition's resources; locale files provide translations. Shared message sources remain the right place for genuinely cross-cutting copy.

Flow-specific bundles can supply headings, labels, instructions, validation errors, and business feedback. **Message codes** must remain stable, while locale and message sources determine the resolved wording. Precedence between flow bundles and global sources, resource discovery, encoding, and view syntax must all be verified against your actual version and configuration.

**Self-check questions:**

1. Why might the `booking` flow need its own `booking.properties` instead of placing every key in `messages.properties`?
2. How does a flow ID differ from a state ID when naming bundles?
3. When the same key exists in both a flow-specific bundle and a global bundle, why must you test precedence?
4. Do resource bundles automatically choose the locale for a request?
5. If locale changes between two requests, why should you keep typed data in `flowScope` instead of translated sentences?
6. How do the roles of `MessageBuilder.code(...)` and `defaultText(...)` differ?
7. Do conversion errors and validation errors necessarily use the same message code?
8. Why should a subflow's messages not be treated by the parent flow as internal resources accessible by default?
9. Do resource bundles replace formatters for currency and dates?
10. Why must a success message depend on the service/transaction outcome rather than merely reaching a view named `completed`?
