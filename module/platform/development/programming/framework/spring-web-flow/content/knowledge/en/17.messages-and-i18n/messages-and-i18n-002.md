# MessageContext and Message Severity Levels in Spring Web Flow

> **Chapter:** Messages and Internationalization  
> **Goal:** Understand how Spring Web Flow collects and passes messages from processing steps to the UI; know when to use info, warning, error, and field-attached messages; organize message codes for internationalization (i18n); and test the user experience when forms or business operations fail.

## 1. Why Does a Multi-Step Flow Need a Unified Messaging Mechanism?

A service enrollment process typically has steps **enter contact → choose plan → review → confirm**. Within the same flow, users can encounter multiple types of feedback:

- **Info:** the system has saved a draft, though enrollment is not yet complete.
- **Warning:** the selected plan is nearly full or has a condition worth noting.
- **Input error:** the email is empty or malformed.
- **Business rejection:** a plan ran out of capacity before confirmation.
- **Technical error:** the booking service temporarily stopped responding, leaving the transaction state uncertain.

If each controller puts an arbitrary text string into the session and each view picks its own way to render it, messages can appear on the wrong step, get lost on redirect, or persist after the user has already fixed the issue. In a multilingual application, hardcoding strings also makes translation difficult.

**MessageContext** is part of the messaging mechanism in **Spring Web Flow**: actions, validators, and participating components can add messages to the active context for the view to display. A message has a **severity**, can have a **source** representing a field, a **code** for looking up translations, and **fallback text** when needed.

MessageContext cleanly separates three responsibilities:

| Responsibility | Typical component | Example |
| --- | --- | --- |
| Determine what happened | Validator or business service | Empty email, plan sold out |
| Create the appropriate message | MessageBuilder / MessageContext | ERROR for email, WARNING for plan |
| Display in the right language and location | View + message source | Error next to email box, warning banner on review page |

**A message is not a state-transition event.** Events and transitions decide where the flow goes; messages explain to the user why the flow took that branch and what to do next.

## 2. What Is MessageContext?

In Web Flow, **org.springframework.binding.message.MessageContext** is the interface that manages messages collected while processing a flow. From a **RequestContext**, processing code can access:

~~~java
MessageContext messages = context.getMessageContext();
~~~

Here **context** is the **org.springframework.webflow.execution.RequestContext** of the current execution step. MessageContext can be used by validation, actions, or Web Flow integration code.

A message can carry the following properties:

| Property | Meaning | Example |
| --- | --- | --- |
| Severity | Level of importance | INFO, WARNING, ERROR |
| Source | Component/field the message relates to | email, packageCode |
| Code | Key for looking up a localized message | enrollment.email.required |
| Arguments | Parameter values substituted when formatting text | Remaining seats, expiration date |
| Default text | Fallback content if the code cannot be resolved | Please enter your email |

**Source** is usually a property name on the form object, such as **email** or **packageCode**. A message without a specific source is usually suitable as a **page-level (global) message**.

### 2.1. Where Does MessageContext Sit Relative to flowScope?

Do not confuse MessageContext with a variable in **flowScope**:

- **flowScope** typically holds in-progress business data, such as a registration draft.
- **MessageContext** collects messages for feedback within Web Flow's processing/rendering context.
- **viewScope** can hold data specific to the active view-state.
- **flashScope** can suit short-lived data/messages carried across a transition, depending on the design.

When a message is displayed, retained, or cleared across state transitions or redirects depends on the view lifecycle, rendering mechanism, and configuration of the version in use. **Do not assume a message added to MessageContext will survive forever across every state, or automatically appear on the final screen.** Messages that must live longer need an explicitly designed lifecycle and real tests.

### 2.2. MessageContext Does Not Store Operational Logs

A message like "Please enter your email address" is data for **user experience**. Logs, metrics, traces, and incident reports belong to separate observability mechanisms. Never put stack traces, sensitive data, or internal technical error details into messages rendered to the browser.

## 3. Message Severity Levels: INFO, WARNING, ERROR, and FATAL

Spring Web Flow's message system classifies severity to convey the required level of attention. The three most common levels for forms are **INFO**, **WARNING**, and **ERROR**; some Spring Binding APIs also include **FATAL** for especially critical errors.

| Level | When to use | User-facing content | Typical response |
| --- | --- | --- | --- |
| **INFO** | Provide status or confirm an operation without issues | Draft has been saved | Display info, allow continuing |
| **WARNING** | Something to note that does not necessarily stop the process | Your selected plan has few seats left | Display prominently, can allow continuing |
| **ERROR** | Invalid data or an operation that has not been accepted | Invalid email | Ask to fix or move to an error-handling state |
| **FATAL** | Situation requiring stopping processing per app policy/supported version | Unable to complete request right now | Route to safe error handling by design |

Severity is **not an automatic business policy**. For example:

- A warning "2 seats left" should not block the user if two seats are still valid.
- An error "selected 5 seats but only 2 remain" must be enforced by booking rules, regardless of which banner the UI renders.
- A critical technical failure should not be described like a routine input error.

For Web Flow validation, error-level messages can participate in the decision to **keep the view so the user can fix inputs** via binding/validation mechanics. However, progression out of action-states must be driven by events/transitions or explicit handlers. **Merely adding an ERROR message inside an action does not mean the framework will automatically pick an arbitrary error branch.**

### 3.1. Do Not Use ERROR for Every "Unsuccessful" Situation

These three situations must be distinguished:

1. User leaves email blank: form error, attached to source **email**.
2. User entered valid input, but the plan is out of capacity: unaccepted business outcome, potentially a page-level message and a **planUnavailable** event.
3. Service times out after calling create-enrollment: the outcome state may be unknown; display a neutral message and do not claim "enrollment failed" if it might already have committed.

Message severity expresses how you communicate with the user; **the service must still reliably report business outcomes or technical status**.

## 4. Building Messages with MessageBuilder

Spring Binding provides **MessageBuilder** to construct a **MessageResolver** containing severity, source, code, and fallback text, then add it to MessageContext.

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.webflow.execution.RequestContext;

public class EnrollmentFeedback {

    public void addFeedback(RequestContext context) {
        MessageContext messages = context.getMessageContext();

        messages.addMessage(new MessageBuilder()
                .info()
                .code("enrollment.draft.saved")
                .defaultText("Your draft has been saved.")
                .build());

        messages.addMessage(new MessageBuilder()
                .warning()
                .source("packageCode")
                .code("enrollment.package.lowCapacity")
                .defaultText("This package is almost full.")
                .build());

        messages.addMessage(new MessageBuilder()
                .error()
                .source("email")
                .code("enrollment.email.invalid")
                .defaultText("The email address is invalid.")
                .build());
    }
}
~~~

This is an example of **how to construct messages**, not a production action: three messages are added at once solely so learners can compare syntax. In real processing, only add the message matching the determined outcome.

**Step-by-step explanation:**

1. Obtain the MessageContext of the active request/flow.
2. Pick severity with **info()**, **warning()**, or **error()**.
3. Set **source()** when the message directly relates to a field.
4. Set a stable **code()** so the app can look up content by locale.
5. Set **defaultText()** to provide readable fallback text when no translation exists yet.
6. Call **build()** and pass the resolver to **addMessage()**.

**Do not manually instantiate a new MessageContext** inside a normal action; use the MessageContext belonging to RequestContext so it integrates with the Web Flow lifecycle.

### 4.1. Message Codes Should Describe Business Meaning

Prefer:

- **enrollment.email.required**
- **enrollment.package.lowCapacity**
- **enrollment.submit.unavailable**
- **enrollment.draft.saved**

Avoid codes tied to UI layout positions such as **page2.text3**, because when screen layouts change, readers and translators cannot tell which scenario the message serves.

### 4.2. Source Is a Location, Not a Translation Key

In the message:

~~~java
new MessageBuilder()
    .error()
    .source("email")
    .code("enrollment.email.required")
    .defaultText("Please enter your email.")
    .build();
~~~

**email** is where the error is displayed (source), while **enrollment.email.required** is the content lookup key (code). Changing source to **packageCode** while keeping the same code creates a message whose location and meaning mismatch.

## 5. Field-Attached Messages and Page-Level Messages

In a multi-step form, distinguish messages belonging to **an input field** from messages belonging to the **overall state of the journey**.

| Case | Source | Appropriate display location |
| --- | --- | --- |
| Invalid email | email | Under the email input |
| No plan selected | packageCode | Near the plan selector |
| Discount expiring soon | May omit source | Warning banner on the review page |
| Draft saved successfully | No source needed | Info banner |
| System could not confirm transaction | No source needed | Page-level status area |

This distinction affects usability: field errors belong near the field to fix, whereas page-level warnings can sit at the top of the content area. **Attaching a source to a message does not mean every template engine automatically places it in the right spot**; the view must use compatible rendering and binding mechanisms.

### 5.1. Avoid Producing Duplicate Messages

If both the form validator and a business action emit **email.required**, the user may see two identical errors. Define clear ownership:

- **Binding/validation**: bad format, missing required fields, step-level data.
- **Business service**: plan sold out, ineligible to enroll, stale/changed data.
- **Technical error-handling layer**: unable to verify outcome, infrastructure outage.

Each category of feedback should have one primary producer responsible for emitting its messages.

## 6. MessageContext in the Binding and Validation Lifecycle

Consider the **contact** view-state, where the user must enter a valid email before reaching **review**. Logical processing flow:

~~~mermaid
flowchart TD
    A["Browser: submit next event and form"] --> B["Web Flow: restore contact"]
    B --> C["Bind data into model"]
    C --> D["Validation of contact"]
    D --> E{"Valid?"}
    E -->|"No"| F["MessageContext: field-attached ERROR"]
    F --> G["Re-render contact with errors"]
    E -->|"Yes"| H["Transition next to review"]
~~~

Inside **ValidationContext**, a validator can retrieve the MessageContext for that validation pass:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.validation.ValidationContext;

public class EnrollmentDraftValidator {

    // Illustrative method; the validator must be registered according to
    // conventions/configuration matching the Spring Web Flow version in use.
    public void validateContact(
            EnrollmentDraft draft, ValidationContext context) {

        MessageContext messages = context.getMessageContext();
        String email = draft.getEmail();

        if (email == null || email.trim().isEmpty()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("email")
                    .code("enrollment.email.required")
                    .defaultText("Please enter your email.")
                    .build());
        }
    }
}
~~~

**EnrollmentDraft** is a custom model class; **validateContact** merely illustrates the validation rule. How Web Flow discovers and invokes state-based validation methods or validator beans must be configured and verified for your exact version. Beyond blank checks, applications also need proper validators for email format and business rules.

### 6.1. Do Error Messages Block Transitions?

In a form flow with validation enabled, validation errors typically cause Web Flow to stay on the current view-state to display errors. Still, examine three cases separately:

1. **Binding error**: request data cannot be converted to the model's type.
2. **Validation error**: data bound successfully but violates a constraint.
3. **Failed business outcome in an action-state**: the service returns a rejection outcome after the form was already valid.

The first two are usually handled within the form cycle. The third requires an explicit **event/transition path**, such as **planUnavailable** returning to the plan selection screen. Do not use an ERROR message as a substitute for navigation design.

### 6.2. Do Back and Cancel Need Validation?

On the **contact** form, the **next** event must validate before moving to review. However, **back** or **cancel** buttons may need to work even when the email is not yet valid.

~~~xml
<view-state id="contact" view="enrollment/contact" model="draft">
    <binder>
        <binding property="email" required="true"/>
        <binding property="phone"/>
    </binder>

    <transition on="next" to="review"/>
    <transition on="back" to="profile" bind="false"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
~~~

**bind="false"** fits navigation buttons that do not need to accept form data. Keep in mind that when binding is skipped, **values the user just typed that have not yet been saved to the model may not be preserved**. Choose how to handle this based on the desired user experience rather than blindly putting bind="false" on every event.

## 7. i18n: How Are Messages Localized?

**Internationalization (i18n)** separates message meaning from display strings. Java code only emits a **message code**; the system resolves that code into appropriate text for the user's locale using the configured message source.

A common file layout in Spring is:

~~~text
src/main/resources/
  messages.properties
  messages_vi.properties
  messages_en.properties
~~~

Example contents:

**messages_vi.properties**

~~~properties
enrollment.email.required=Vui lòng nhập địa chỉ email.
enrollment.email.invalid=Địa chỉ email không hợp lệ.
enrollment.draft.saved=Bản nháp của bạn đã được lưu.
enrollment.package.lowCapacity=Gói bạn chọn sắp hết chỗ.
enrollment.submit.unavailable=Gói này không còn chỗ. Vui lòng chọn lại.
~~~

**messages_en.properties**

~~~properties
enrollment.email.required=Please enter your email address.
enrollment.email.invalid=The email address is invalid.
enrollment.draft.saved=Your draft has been saved.
enrollment.package.lowCapacity=This package is almost full.
enrollment.submit.unavailable=This package is no longer available. Please select another.
~~~

When a validator adds a message with code **enrollment.email.required**, the view can show the Vietnamese or English sentence depending on the locale and how Spring Web Flow integrates with **MessageSource**.

### 7.1. Code, Locale, Fallback

Ideal resolution flow:

~~~mermaid
flowchart TD
    A["MessageResolver: code + arguments + defaultText"] --> B["Request Locale"]
    B --> C["MessageSource looks up resource bundle"]
    C --> D{"Code found?"}
    D -->|"Yes"| E["Format string for locale"]
    D -->|"No"| F["Use defaultText/configured fallback"]
    E --> G["Message ready for view rendering"]
    F --> G
~~~

Do not assume the application automatically detects the right locale just because **messages_vi.properties** exists. Verify **MessageSource**, the locale resolution mechanism in Spring MVC, Web Flow integration, and how views render messages.

### 7.2. How Should defaultText Be Written?

**defaultText** provides readable feedback when a message code does not yet have a translation; however, it must not be an excuse to neglect resource file management:

- During early development, defaultText helps avoid blank screens.
- Once a product supports multiple languages, official translations belong in message bundles.
- Tests should catch **missing message codes**, preventing one locale from silently displaying Vietnamese text in an English UI.

Never use an uncontrolled technical error string as defaultText and expose it directly to users.

## 8. Parameterized Messages: Counts, Dates, and Dynamic Data

Text like "Only 2 seats left" contains per-request data. You do not need separate message codes for each value; use **message arguments** with a formatting syntax compatible with MessageSource.

Resource bundle example:

~~~properties
# messages_vi.properties
enrollment.package.remaining=Gói này chỉ còn {0} chỗ.

# messages_en.properties
enrollment.package.remaining=Only {0} seats remain in this package.
~~~

A parameterized message can be constructed along these lines:

~~~java
int remainingSeats = 2;

context.getMessageContext().addMessage(new MessageBuilder()
        .warning()
        .code("enrollment.package.remaining")
        .args(remainingSeats)
        .defaultText("Few seats remain in this package.")
        .build());
~~~

**Note:** formatting functions, apostrophe/quote handling, pluralization, and data types must be verified against MessageSource/MessageFormat and the active locale. For counts, currencies, dates/times, or proper names, avoid concatenating strings directly in Java and translating fragments separately.

### 8.1. Arguments Must Never Become Trusted HTML

If an argument comes from user input, the system must still safely encode output in the view to prevent XSS. When rendering HTML, **escape content according to output context** and never treat translated text or arguments as trusted HTML merely because they passed through MessageContext.

## 9. Displaying Messages in the View

Spring Web Flow typically runs alongside Spring MVC, so rendering can use the project's template engine and form binding library, such as JSP or Thymeleaf. However, **automatic propagation of MessageContext into template error attributes varies across integrations**.

The target layout of a contact screen should be:

~~~text
Contact Information

Email
[________________________]
  ! Please enter your email address.    <-- ERROR, source=email

Phone number
[________________________]

  [Back] [Continue]
~~~

On the review page, it might look like:

~~~text
Review Enrollment

  ! Only 2 seats remain in this package.  <-- Page-level WARNING

Full name: ...
Email: ...
Plan: ...

  [Edit Details] [Confirm]
~~~

In terms of presentation:

- **Field errors** belong near the field and should link to the input using an appropriate accessibility attribute (such as aria-describedby).
- **Global errors** should have clear headings/wording, avoiding forcing the user to hunt for the problem.
- **Warnings** should differ from errors in both text and icon; color alone is insufficient for accessibility.
- **Info** messages should be concise and accurate; for instance, "Draft saved" is different from "Enrollment complete".

### 9.1. View Pseudocode Example

~~~text
messages = messagesFromFlowContext()

renderGlobalMessages(messages without source)
renderInput("email")
renderFieldMessages(messages with source == "email")
renderInput("packageCode")
renderFieldMessages(messages with source == "packageCode")
~~~

This is **pseudocode**, not a built-in Web Flow template API. How messages are fetched and grouped depends on the UI stack, Spring MVC binding, and view components. The key point is **not losing source and severity** when passing messages to the view.

## 10. Messages in an action-state: Feedback and Navigation Outcomes

Suppose the user selects the **STANDARD** plan and clicks **confirm**. The service checks the plan and returns **AVAILABLE** or **SOLD_OUT**. When sold out, we must both route back to re-selection and explain why.

~~~mermaid
flowchart LR
    R["view-state review"] -->|"event confirm"| C["action-state checkAvailability"]
    C -->|"event available"| S["action-state save"]
    C -->|"event soldOut"| P["view-state choosePlan"]
    P --> M["Display plan sold-out message"]
~~~

In Java, processing code can add the message **before returning the event**:

~~~java
public Event checkAvailability(RequestContext context) {
    if (availabilityService.isSoldOut(getSelectedPackage(context))) {
        context.getMessageContext().addMessage(new MessageBuilder()
                .error()
                .source("packageCode")
                .code("enrollment.submit.unavailable")
                .defaultText("This package is no longer available. Please select another.")
                .build());

        return new Event(this, "soldOut");
    }
    return new Event(this, "available");
}
~~~

This snippet illustrates **how to separate messages and events**; helpers like **getSelectedPackage**, services, imports, and actual action configuration are supplied by the application.

A flow can define the paths:

~~~xml
<action-state id="checkAvailability">
    <evaluate expression="enrollmentAction.checkAvailability(requestContext)"/>
    <transition on="available" to="save"/>
    <transition on="soldOut" to="choosePlan"/>
</action-state>
~~~

**What to test:** MessageContext just received a message inside the action-state, but whether it reaches the **choosePlan** view-state after the transition/redirect as expected depends on Web Flow's message lifecycle. If a message must survive across multiple steps, design explicit state passing. Do not assume MessageContext acts as a durable message queue.

## 11. Message, Event, and Exception Are Three Distinct Concepts

| Concept | Role | Example |
| --- | --- | --- |
| **Message** | Explains to the user | "Package is no longer available" |
| **Event** | Guides the flow to pick a transition | soldOut |
| **Exception** | Represents a failure when code/infrastructure does not behave as expected | Database timeout |

A service can **work properly** and still return **SOLD_OUT**; the action emits a **soldOut** event and an explanatory message. Conversely, if the database times out, the system might not know whether the record was written. Do not catch every exception and emit a "sold out" message.

**An exception does not automatically become an error event**, and **an ERROR message does not automatically become an exception**. Exception handling and retry mechanisms must be designed separately to avoid re-executing write operations when the outcome is uncertain.

### 11.1. Technical Error Messages Without Leaking Details

Users should see a sentence such as:

> We have not been able to confirm the result yet. Please check your request status or try again as instructed.

Operations teams need logs/traces with appropriate technical error details and correlation IDs. Never put table names, internal URLs, stack traces, tokens, or sensitive identifiers into UI-facing messages.

## 12. MessageContext and Subflows

A parent flow can call a subflow to verify a phone number. The subflow can:

- Display a verification code entry error on the **verificationCode** field.
- Emit a WARNING when few attempts remain.
- Return outcome **verified**, **cancelled**, or **locked** to the parent flow.

Diagram example:

~~~mermaid
flowchart TD
    P["Parent flow: review"] --> V["subflow-state verifyPhone"]
    V --> I["Subflow: enterCode"]
    I -->|"wrong code"| E["ERROR on verificationCode, stay on enterCode"]
    I -->|"valid code"| S["end-state verified"]
    S -->|"outcome verified"| C["Parent flow: confirm"]
    I -->|"too many attempts"| L["end-state locked"]
    L -->|"outcome locked"| R["Parent flow: recovery guidance"]
~~~

The subflow is responsible for messages on its own screens. When it ends, the parent flow should receive the **outcome and required result data** through a clear input/output contract. If a specific reason needs to be shown in the parent flow, pass a **result code or structured data** and construct the appropriate message in the parent flow's view; do not assume every subflow view message automatically appears on the parent screen.

## 13. Lost Messages, Duplicate Messages, and Stale Messages

Messages are valuable only when they have the right **timing**, **location**, and **context**.

| Problem | Typical cause | Fix |
| --- | --- | --- |
| Message never appears | Template does not render message source/severity or transition loses context | Check view integration, message lifecycle, and redirect path |
| Error remains after fixing | Old message not updated/cleared in validation cycle | Check MessageContext lifecycle and re-validation |
| Same error shown twice | Multiple components add the message or UI renders both field and global | Assign message ownership and filter by source |
| Only raw code appears instead of translation | Missing message source, missing code, or locale mismatch | Add bundle entries, test fallback |
| Message appears in wrong state | Stored in shared session or carried manually across states | Choose exact data scope; avoid raw session for banners |
| Warning looks like error | UI uses identical styling for all severities | Distinguish via label, icon, semantics, and accessibility attributes |
| "Success" message shown despite failure | Added message before service commit or ignored uncertain state | Confirm success only after durable result is known |

### 13.1. Watch Out for Multiple Tabs and Old Snapshots

Because a single HTTP session can contain multiple flow executions, messages from tab A must not accidentally bleed into tab B's form. If you implement custom banner storage in session, key it by execution context or use an appropriate scope.

When a user clicks Browser Back to view a cached page, it may be a **stale page** carrying previously rendered messages. That does not mean the current MessageContext still contains those same messages. Test Browser Back/Forward and submissions using old execution keys if your product supports resuming from snapshots.

## 14. Testing Messages by Context and Locale

A good test checks **exact severity, source, code, and flow state**.

| Scenario | Expected message | Expected flow behavior |
| --- | --- | --- |
| Blank email on contact | ERROR, source=email, code enrollment.email.required | Stay on contact |
| Valid email | Old email error gone | Can advance to review |
| Plan nearly full | WARNING, source=packageCode or global by design | Allow continuing if business rules permit |
| Plan sold out at confirm | Business ERROR, code enrollment.submit.unavailable | Transition to state allowing re-selection |
| Draft saved successfully | INFO, code enrollment.draft.saved | Display in appropriate view |
| Vietnamese locale | Lookup VI translation | Vietnamese text |
| English locale | Lookup EN translation | English text |
| Missing translation key | Intentional fallback, test catches missing bundle | No cryptic display error |
| Service timeout after write | Do not assert transaction failed | Report uncertain status / check outcome |

### 14.1. Testing Separately at Three Layers

**Validator unit tests:** invoke the validator method with invalid data, verify the message has the right source, code, and severity, and is absent when data is valid.

**Flow tests:** start the flow at a view-state, trigger `next` with invalid data, verify the state does not change; simulate a business outcome to confirm the transition and message. You can use Spring Web Flow's test infrastructure corresponding to your library version.

**MVC/browser integration tests:** actually submit the form, verify messages render in the right location, in the right locale, across redirects/Back/Forward, using the active view technology. Pure flow tests do not replace rendering tests.

### 14.2. Test Pseudocode

~~~text
flow = start("enrollment")
assertCurrentState(flow, "contact")

submit(flow, event="next", form={ email: "" })
assertCurrentState(flow, "contact")
assertMessage(severity="ERROR",
              source="email",
              code="enrollment.email.required")

submit(flow, event="next", form={ email: "an@example.com" })
assertCurrentState(flow, "review")

render(locale="vi")
assertLocalizedText("Vui lòng nhập địa chỉ email.")
~~~

This is **pseudocode**, not runnable Java API code. When implementing, separate the two translation test scenarios: an invalid submission and a valid submission, rather than expecting the email error to remain visible after it has been fixed.

## 15. Common Design Mistakes

**Hardcoding all messages in actions.** This makes translations, terminology consistency, and missing-locale checks hard to manage. Prefer stable codes and message bundles.

**Using WARNING to mask business errors that must block progress.** Severity is only a display property; service invariants must be enforced independently.

**Putting every message on an empty source.** Users struggle to know which field to fix. Attach a source for field errors and use page-level messages for overall outcomes.

**Treating MessageContext as a permanent message store.** MessageContext serves the flow's processing/rendering cycle; if business requirements need feedback history, store data separately in an appropriate layer.

**Catching technical exceptions as validation messages.** A database timeout is not an email error, and showing "please fix your email" is wrong. Classify incidents accurately.

**Assuming every template automatically renders messages.** Integration between MessageContext and JSP/Thymeleaf/Spring MVC must be configured and tested; pay special attention to field/global messages.

**Using a message as the source of business truth.** "Enrolled successfully" may only be emitted once the service confirms success; a message does not guarantee the transaction committed.

**Ignoring languages other than the default.** A code missing a translation may fall back to a defaultText in another language or display an unfriendly raw key.

## 16. Practice Exercise: Feedback in a Consultation Booking Flow

Suppose a **consultationBooking** flow consists of **contact → chooseSlot → review → reserve → completed**. Business requirements:

1. On **contact**, email is required and must be properly formatted.
2. On **chooseSlot**, if fewer than three time slots remain, display a warning while still allowing selection.
3. On **review**, if the time slot was already booked by someone else, return to chooseSlot with an explanation.
4. After saving a draft successfully, show an info message.
5. On database timeout, neither claim the booking was rejected nor confirmed; provide a way to re-check status.
6. The interface supports Vietnamese and English.

**Implementation tasks:**

- Draw the flow diagram and indicate which event picks the transition when the slot is unavailable.
- Design a message table with **severity**, **source**, **code**, and **VI/EN text**.
- Write a validator method using **ValidationContext.getMessageContext()** for email.
- Write an action snippet returning outcome **slotUnavailable** when the service rejects the request; show the message on the re-selection step.
- Describe how messages are preserved across transitions/redirects under your actual configuration.
- Write at least five test cases covering field error, warning, two locales, business outcome, and technical timeout.

A suggested starter message table:

| Code | Severity | Source | Message text |
| --- | --- | --- | --- |
| booking.email.required | ERROR | email | Please enter your email. |
| booking.slot.limited | WARNING | slotId or global | Only a few time slots remain. |
| booking.slot.unavailable | ERROR | slotId | This time slot has already been booked. Please choose another. |
| booking.draft.saved | INFO | Global | Draft has been saved. |
| booking.submit.unknown | ERROR or suitable status message | Global | Unable to confirm result yet. Please check your request status. |

For the last case, the choice of severity, event, and retry capability must follow a defined recovery policy; do not use a generic error as justification to resubmit a write operation without idempotency.

## 17. Summary and Review Questions

**MessageContext** collects messages during Web Flow processing. **MessageBuilder** helps declare severity, source, code, arguments, and fallback text. **INFO** provides status, **WARNING** highlights things to note, and **ERROR** represents issues to fix or rejected operations; **FATAL** is reserved for especially critical cases if used by the application.

In a multi-step journey, let **binding/validation** produce form errors on the right fields, **services** determine business outcomes, **events/transitions** coordinate states, and **MessageContext** provide explanatory text to the user. **i18n** lets the same code be translated per locale via a message source. Views must render source/severity accurately and be tested across submissions, redirects, locale changes, and flow recovery.

**Review questions:**

1. How does MessageContext differ from flowScope?
2. Does severity WARNING automatically block a transition? Why or why not?
3. In MessageBuilder, how do the roles of **source("email")** and **code("enrollment.email.required")** differ?
4. If an action adds an ERROR message but still returns event `success`, does the flow automatically pick an error branch?
5. When a user switches locale from VI to EN, which components must work together so messages translate properly?
6. Why should a "saved successfully" message never be emitted before the service knows the transaction outcome?
7. When transitioning from a subflow back to a parent flow, why should you not assume subflow messages will always appear on the parent screen?
