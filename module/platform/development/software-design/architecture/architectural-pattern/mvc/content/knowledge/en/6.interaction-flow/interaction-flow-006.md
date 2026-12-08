# Responding When Input Data Is Invalid

In an MVC application, users frequently submit data through forms to create, update, or search for information. Data may be missing, malformed, out of bounds, or no longer valid given the system's current state. How the application responds to these situations directly impacts task completion, data reliability, and system security.

A helpful response explains what needs to be fixed, places the message directly next to the relevant location, preserves valid data the user already entered, and helps them continue. In MVC, the Controller receives and orchestrates validation, the Model protects business rules, and the View presents errors in a way users can understand and act on.

This lesson explains how to design the form lifecycle, divide validation responsibilities, map errors into the UI, build API error contracts, protect data, and test the feedback flow.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish syntax errors, single-field constraint errors, cross-field errors, and business rule errors.
- Explain the roles of browser-side checks, Controller, use case, and Domain Model.
- Design the form submission and re-render flow when input data is invalid.
- Display field-level errors and global errors while preserving valid entered data appropriately.
- Write clear error messages accessible via keyboard and assistive technologies.
- Design consistent error responses for HTML forms and APIs.
- Test both business rules and how Controllers and Views handle errors.

## 2. Why Invalid Input Feedback Matters

A form is the communication interface between user intent and application rules. Users may interpret a field differently from the system, omit required information, or enter a value that used to be valid but is no longer eligible.

For example, a reservation form includes name, email, number of guests, and arrival date. Possible cases include:

- Name is left blank.
- Email is improperly formatted.
- Number of guests is 0 or exceeds the limit.
- Arrival date is in the past.
- Remaining availability changed after the user opened the form.
- Email was already used for another registration.

These errors are not of the same kind and should not be handled with a generic message like "Invalid data". Users need to know which field to fix, what values are accepted, and whether they need to repeat another step.

A well-designed feedback flow should achieve these goals:

1. **Detect the exact issue.** Checks must reflect real rules and avoid false error reports.
2. **Pinpoint the location.** A field error should appear next to that field; overall errors belong in a summary.
3. **Guide action.** Messages describe how to fix it, allowed bounds, or next steps.
4. **Preserve user effort.** Valid fields remain intact when the form is re-displayed.
5. **Protect data.** Untrusted data must be validated on the server; errors must not leak internal details.
6. **Support every interaction mode.** Keyboard users, screen readers, mobile devices, and API clients all receive structured feedback.

## 3. Types of Input Errors

Classifying errors helps choose the right validation layer and response approach.

| Error Type | Example | Typical Detection Point |
|---|---|---|
| Missing data | Leaving required name blank | Browser and server-side validation |
| Wrong type or format | Invalid email, unparseable date | Browser, data binder, and DTO |
| Field constraint violation | Negative quantity, note too long | DTO and Domain Model |
| Cross-field inconsistency | End date before start date | Object-level validator or use case |
| Business rule violation | Insufficient capacity, account not allowed to book | Use case and Domain Model |
| State conflict | Data modified by someone else | Use case, persistence layer |
| Technical failure | Database connection lost | Infrastructure and error-handling layer |

### 3.1. Syntax and Format Errors

Syntax errors occur when data cannot be interpreted as the expected type. For example, the string "five people" cannot parse into an integer; a malformed date string may fail to parse into `LocalDate`.

These are errors at the data ingestion boundary. The Controller or binder must recognize them and return the form with an appropriate message. Never allow conversion failures to become unhandled server errors.

### 3.2. Single-Field Constraint Errors

A value may have the right type yet still be invalid. Guest count is an integer but equals 0; an email string is non-empty but malformed; a name exceeds the allowed length.

Constraints such as required, length, range, and format are typically declared on the request DTO or form model using Bean Validation. The Domain Model must still guard business invariants that every caller must uphold.

### 3.3. Cross-Field Errors

Some rules can only be evaluated by inspecting multiple fields together. For example, check-out date must be after check-in date; password confirmation must match password; booking quantity must not exceed a product group limit.

You can use a class-level constraint or a dedicated validator for the form object. When displayed, the error should attach to the field the user can edit or be presented as a global form error.

### 3.4. Business Rule Errors

Data may be structurally valid yet disallowed under current state. A booking date may be in the future but have no remaining capacity; a promo code may be properly formatted but expired.

These rules must be checked inside the use case or Domain Model, where complete data and business context are available. Do not validate them solely with JavaScript or rely on stale data loaded in the browser, as state may change before the server processes the request.

### 3.5. Business Errors vs. Technical Failures

A business error is a predictable outcome of a disallowed operation, such as no capacity or invalid state. A technical failure occurs when the system cannot finish processing, such as the database going down.

Never display a technical failure as if the user entered bad data. If the database disconnects, the request may need a message like "Unable to save information right now. Please try again later", instead of asking the user to fix a field that has no issue.

## 4. Placing Validation at the Right Boundaries in MVC

Validation is not a single step. A system can validate data across multiple layers, each serving a distinct purpose.

### 4.1. Browser-Side Validation

HTML provides attributes such as `required`, `type`, `min`, `max`, `minlength`, and `maxlength`. JavaScript can add instant checks, such as confirming two fields match or displaying remaining character counts.

Benefits of browser-side validation:

- Users receive immediate feedback before sending a request.
- Reduces obviously invalid form submissions.
- Can guide expected formatting while typing.
- Creates a convenient experience on mobile devices.

However, the browser and JavaScript execute in a user-controlled environment. Users can disable JavaScript, alter HTML, call APIs directly, or send requests with other tools. Therefore, browser-side validation only assists UX; the server must still validate all data.

### 4.2. Structural Validation in Controller and Form Model

The Controller receives the request, binds data into a form model or request DTO, and triggers Bean Validation. Rules such as required, length, type, and format are appropriate here.

If data cannot be converted, such as a malformed date string, Spring MVC records a binding error. If data converts properly but violates validation annotations, errors are recorded in `BindingResult`.

The Controller is responsible for choosing the communication response: re-rendering the View, returning an API error, or redirecting upon success.

### 4.3. Business Rule Validation

The use case and Domain Model check conditions dependent on business logic, persisted data, caller permissions, or current state.

Examples:

- A user may cancel an order only while the order is in an eligible state.
- Reserved quantity does not exceed allocatable inventory.
- A promo code is valid for this product and customer.
- The user has permission to edit the requested resource.

These conditions cannot be guaranteed by an HTML attribute. They must be re-verified on the server within the same execution flow.

### 4.4. Database Constraints

The database must enforce integrity constraints such as unique keys, foreign keys, and data bounds. This is the final defense against concurrent operations or bugs in the application layer.

For example, two requests might simultaneously check that an email does not exist yet and both attempt to create an account. Pre-save checks alone are insufficient to prevent race conditions. A unique constraint in the database remains necessary; the application layer translates unique constraint violations into an appropriate response.

### 4.5. Responsibility Assignment Table

| Layer | Question to Answer | Example |
|---|---|---|
| Browser | Can the user fix obvious errors immediately? | Required field, minimum number |
| Controller / DTO | Does the request match structure and contract? | Valid email format, parseable date |
| Use case | Is the action allowed in the current context? | Capacity available, user authorized |
| Domain Model | Does the operation preserve object invariants? | Cannot confirm an empty order |
| Database | Does persisted data maintain integrity under contention? | Unique constraint, foreign key |

There is no need to duplicate the exact same validation expression at every layer. Place each rule where sufficient context exists to decide, and ensure critical rules are enforced on the server side.

## 5. Form Feedback Flow

A common MVC flow includes receiving, binding, validating, business processing, and presenting results.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as Controller
    participant Validator as Binding / Validation
    participant UseCase as Use Case
    participant Model as Domain Model
    participant View as View

    User->>Browser: Enter data and submit form
    Browser->>Browser: HTML / JavaScript checks
    alt Fails browser validation
        Browser-->>User: Show field hint
    else Request submitted
        Browser->>Controller: POST form data
        Controller->>Validator: Binding and validation
        alt Binding or validation errors
            Validator-->>Controller: BindingResult with errors
            Controller->>View: Return form and errors
            View-->>Browser: HTML with messages
            Browser-->>User: Display errors and preserved inputs
        else Structure valid
            Validator-->>Controller: Valid data
            Controller->>UseCase: Invoke use case
            UseCase->>Model: Enforce business rules
            alt Business rule violation
                Model-->>UseCase: Business error result
                UseCase-->>Controller: Handleable error
                Controller->>View: Attach errors and return form
                View-->>Browser: HTML with messages
            else Success
                Model-->>UseCase: Valid state
                UseCase-->>Controller: Success outcome
                Controller-->>Browser: Redirect to result page
            end
        end
    end
~~~

There are two main response modes:

- When data is invalid, return the form so the user can correct it.
- When the operation succeeds, typically use Post/Redirect/Get (PRG) to transition to the result page.

For server-rendered HTML forms, validation error responses usually re-render the View with HTTP 200 because the server successfully processed the request and returned the form page. This is a common UI convention; status codes for APIs or other protocols should follow their specific contracts.

## 6. Designing Form Models and Input Constraints

A form model describes the data accepted by a form. It may partially resemble the Domain Model, yet should contain only fields the user is permitted to submit.

For example, a reservation form accepts name, email, guest count, arrival date, and note. The illustrative code below uses Jakarta Bean Validation and Spring MVC:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.format.annotation.DateTimeFormat;

import java.time.LocalDate;

public class BookingForm {
    @NotBlank(message = "{booking.name.required}")
    @Size(max = 80, message = "{booking.name.tooLong}")
    private String fullName;

    @NotBlank(message = "{booking.email.required}")
    @Email(message = "{booking.email.invalid}")
    @Size(max = 254, message = "{booking.email.tooLong}")
    private String email;

    @NotNull(message = "{booking.guests.required}")
    @Min(value = 1, message = "{booking.guests.min}")
    @Max(value = 8, message = "{booking.guests.max}")
    private Integer guests;

    @NotNull(message = "{booking.date.required}")
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate arrivalDate;

    @Size(max = 500, message = "{booking.note.tooLong}")
    private String note;

    // Getters and setters for fields.
}
~~~

Several design choices here are noteworthy:

- `Integer` is used instead of `int` for guest count to distinguish an unsubmitted field (`null`) from the value `0`.
- `@NotNull` ensures the field has a value; `@Min` and `@Max` check the value range.
- `@NotBlank` suits required strings because whitespace-only strings are also treated as blank.
- Length limits help bound data and reduce the risk of storing or processing oversized payloads.
- Messages use message keys so they can be localized by language.

These represent structural form checks. Whether the arrival date has availability or the requester is permitted to use the service must be checked in the use case.

Never use a Domain Entity directly as the binding target for the entire request. A dedicated request DTO controls bindable fields and mitigates mass assignment, where a user injects sensitive fields such as `role`, `status`, `ownerId`, or `price` to attempt overwriting internal state.

## 7. Error Handling in Spring MVC

Spring MVC supports Bean Validation and `BindingResult` so the Controller receives binding or validation errors alongside the form object.

### 7.1. Controller Receives Data and Returns the Form

Example:

~~~java
@Controller
@RequestMapping("/bookings")
public class BookingController {
    private final BookingService bookingService;

    public BookingController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("bookingForm", new BookingForm());
        return "bookings/new";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("bookingForm") BookingForm form,
            BindingResult bindingResult,
            Model model) {

        if (bindingResult.hasErrors()) {
            populateFormOptions(model);
            return "bookings/new";
        }

        try {
            BookingCommand command = new BookingCommand(
                form.getFullName(),
                form.getEmail(),
                form.getGuests(),
                form.getArrivalDate(),
                form.getNote()
            );

            BookingConfirmation result = bookingService.create(command);
            return "redirect:/bookings/" + result.id();

        } catch (EmailAlreadyUsedException ex) {
            bindingResult.rejectValue(
                "email",
                "booking.email.alreadyUsed"
            );
            populateFormOptions(model);
            return "bookings/new";

        } catch (BookingRuleViolationException ex) {
            bindingResult.reject(
                "booking.rule.invalid",
                "Unable to complete booking request."
            );
            populateFormOptions(model);
            return "bookings/new";
        }
    }

    private void populateFormOptions(Model model) {
        // Reload selection lists required for the form.
    }
}
~~~

Several rules are critical:

1. `@Valid` triggers validation on the form model.
2. `BindingResult` must appear immediately after the validated parameter so Spring attaches errors to the right object.
3. On error, the Controller returns the same View while keeping the form object in the model.
4. If the View requires selection lists, auxiliary data must be repopulated before rendering.
5. Business errors can be mapped to a specific field or global error using `rejectValue` and `reject`.
6. Upon success, the Controller redirects to avoid the browser re-submitting POST when the user reloads the result page.

In this example, `BookingCommand`, `BookingConfirmation`, getters/setters, and service implementation are omitted to focus on the feedback flow. In production systems, map only categorized errors that can be safely presented as user messages. Unexpected errors must go through centralized error handling and be logged on the server.

### 7.2. Distinguishing Field Errors and Global Errors

`BindingResult` can contain:

- `FieldError`: an error tied to a specific field, such as a malformed email.
- `ObjectError`: an error applying to the whole object, such as end date must follow start date.

Use `rejectValue("email", ...)` when the user can fix a specific field. Use `reject(...)` when the error involves multiple fields or the entire operation. Avoid attaching an error to an arbitrary field just to make a message appear on the page.

### 7.3. Data Conversion Errors

A date field may receive a string that cannot parse into `LocalDate`. In that case, Spring records a binding error. This is not necessarily a `@NotNull` failure; conversion failed before validation completed.

The message should guide the format the user must enter, such as "Enter date in DD/MM/YYYY format". Never display Java class names, stack traces, or internal conversion details.

### 7.4. Never Swallow Errors

Never catch every exception and convert it into "Invalid data". Doing so misleads users about the cause and makes it harder for developers to detect system failures.

Classify clearly:

- Validation errors that can be fixed directly on the form.
- Business errors that can be explained while asking the user to choose another action.
- Conflict errors requiring reloading data or confirming new state.
- Technical failures requiring a generic message, a support reference ID if appropriate, and internal logging.

## 8. Displaying Errors in the View

The View must help users understand errors without guessing. A form page can use two display locations:

- An error summary at the top of the form so users know there is an issue and can jump to fields needing fixes.
- Messages next to each field explaining the specific issue.

Do not rely solely on a single general message at the top of the page if users must hunt for which field is wrong.

### 8.1. Error Summary and Field Links

Thymeleaf example:

~~~html
<form th:action="@{/bookings}"
      th:object="${bookingForm}"
      method="post">

    <div th:if="${#fields.hasErrors('*')}"
         id="error-summary"
         class="error-summary"
         role="alert"
         tabindex="-1">
        <h2>Please review the entered information</h2>
        <ul>
            <li th:if="${#fields.hasErrors('fullName')}">
                <a href="#fullName"
                   th:text="${#fields.errors('fullName')[0]}">
                    Check full name
                </a>
            </li>
            <li th:if="${#fields.hasErrors('email')}">
                <a href="#email"
                   th:text="${#fields.errors('email')[0]}">
                    Check email
                </a>
            </li>
            <li th:if="${#fields.hasErrors('guests')}">
                <a href="#guests"
                   th:text="${#fields.errors('guests')[0]}">
                    Check guest count
                </a>
            </li>
            <li th:if="${#fields.hasErrors('arrivalDate')}">
                <a href="#arrivalDate"
                   th:text="${#fields.errors('arrivalDate')[0]}">
                    Check arrival date
                </a>
            </li>
            <li th:each="err : ${#fields.globalErrors()}"
                th:text="${err}">
                Global form error
            </li>
        </ul>
    </div>

    <!-- Form fields -->
</form>
~~~

The summary uses links targeting field `id`s. Users can select a message to jump to the field needing correction. In a form with many fields, the error list can be generated dynamically using a helper or presenter rather than writing every field manually.

When the page renders errors after a POST, consider moving focus to the error summary in a manner consistent with page structure. Do not hijack focus arbitrarily on every page load; ensure predictable behavior that does not disrupt users.

### 8.2. Displaying Errors Next to Fields

Example for the email field:

~~~html
<div class="form-field">
    <label for="email">Email address</label>

    <input id="email"
           type="email"
           th:field="*{email}"
           autocomplete="email"
           required
           th:attr="
             aria-invalid=${#fields.hasErrors('email')} ? 'true' : null,
             aria-describedby=${#fields.hasErrors('email')} ? 'email-error' : null">

    <p id="email-error"
       class="field-error"
       th:if="${#fields.hasErrors('email')}"
       th:errors="*{email}">
        Please enter a valid email.
    </p>
</div>
~~~

An error message should:

- Sit close to the associated field.
- Have a stable `id` so the field can reference it via `aria-describedby`.
- Be semantically linked to the field.
- Have clear content stating how to fix it.
- Not rely solely on color or icons.

`aria-invalid="true"` indicates the field is currently invalid. `aria-describedby` associates the field with its message. When there is no error, omit these attributes instead of attaching empty error references.

### 8.3. Preserving User-Entered Data

When a form is invalid, users should not have to re-enter all information. Spring MVC keeps the form object and bound values in the model; Thymeleaf's `th:field` uses those values to re-render fields.

Example:

~~~html
<label for="fullName">Full name</label>
<input id="fullName"
       type="text"
       th:field="*{fullName}"
       autocomplete="name"
       maxlength="80"
       required>

<p th:if="${#fields.hasErrors('fullName')}"
   id="fullName-error"
   th:errors="*{fullName}">
    Please enter your full name.
</p>
~~~

Never construct a fresh form object after validation failure, because doing so wipes out entered values and error states. Return the already-bound form object.

Certain sensitive inputs must not be pre-filled back into HTML after an error, such as passwords, one-time verification codes, sensitive payment data, or secrets. For these fields, clear the sensitive value and ask the user to re-enter if needed. Similarly, do not arbitrarily echo uploaded contents or large payloads onto error pages.

### 8.4. Preserving Auxiliary Form Data

A form may contain lists of countries, categories, time slots, or other reference data. When re-rendering the View, the Controller must repopulate this data. Otherwise, the error page may lack options or fail to render.

Centralize shared reference data loading in a helper method or appropriate model attribute so error branches do not forget any subset of data.

## 9. Writing Helpful Error Messages

Error messages are part of the interaction contract. A good message helps users understand the issue and how to resolve it.

### 9.1. Message Structure

A message should answer two questions:

- What is wrong?
- What should the user do next?

Examples:

| Vague Message | More Helpful Message |
|---|---|
| Invalid value | Enter between 1 and 8 guests |
| Email error | Enter an email address like name@example.com |
| Wrong date | Choose an arrival date from today onward |
| Cannot process | Check-out date must be after check-in date |
| Failed | This time slot just filled up. Please choose another slot |

Avoid blaming the user, using technical jargon, or showing messages that give no clue how to recover.

### 9.2. Using Message Codes and Localization

Do not hardcode every message inside Controllers or templates. Use message keys so text can be translated and managed centrally.

Example in `messages.properties`:

~~~properties
booking.name.required=Please enter your full name.
booking.name.tooLong=Full name must not exceed 80 characters.
booking.email.required=Please enter an email address.
booking.email.invalid=Email address format is invalid.
booking.email.tooLong=Email address is too long.
booking.guests.required=Please select number of guests.
booking.guests.min=Minimum number of guests is 1.
booking.guests.max=Maximum number of guests is 8.
booking.date.required=Please select an arrival date.
booking.note.tooLong=Note must not exceed 500 characters.
booking.email.alreadyUsed=This email address is already in use.
booking.rule.invalid=Unable to complete booking request.
~~~

Corresponding files can be provided per language. The application selects the locale based on configuration, user preference, or the `Accept-Language` header, depending on product policy.

When calling `rejectValue` or `reject`, pass a stable message code. The View and `MessageSource` will resolve the message for the active locale. This enables the same business error to be presented across multiple languages.

### 9.3. Avoiding Information Disclosure

Messages must be helpful without exposing internal details. For example, instead of displaying an SQL statement or table name, use a business message. In some authentication flows, a message like "Email does not exist" can allow attackers to enumerate accounts; choose neutral phrasing aligned with security requirements.

Never include stack traces, server file paths, class names, connection details, or another user's personal data on error pages. Log technical details in access-controlled logs and avoid logging passwords, tokens, or sensitive data.

## 10. Error Responses for APIs

JSON APIs also require a clear error contract. Clients cannot rely on HTML visual placement; they need HTTP status codes and machine-readable data structures.

A validation response might look like:

~~~json
{
  "type": "https://example.com/problems/validation",
  "title": "Invalid data",
  "status": 422,
  "errors": [
    {
      "field": "email",
      "code": "booking.email.invalid",
      "message": "Email address format is invalid."
    },
    {
      "field": "guests",
      "code": "booking.guests.max",
      "message": "Maximum number of guests is 8."
    }
  ]
}
~~~

This is an example contract; field names and status codes must be standardized across the system's API.

Common conventions:

- `400 Bad Request`: malformed request syntax or unable to bind per contract.
- `401 Unauthorized`: unauthenticated.
- `403 Forbidden`: authenticated but lacks permission.
- `404 Not Found`: resource does not exist or is concealed.
- `409 Conflict`: current state conflicts with the operation, e.g., stale data version.
- `422 Unprocessable Content`: request syntax is valid, but content fails semantic validation, if the API adopts this convention.
- `500 Internal Server Error`: unexpected server-side error.

There is no single mandatory classification across all APIs. What matters is documenting and applying it consistently so clients can handle responses reliably.

### 10.1. Separating Error Codes and Messages

Clients should rely on `code` or `field` to decide where to display errors instead of parsing message strings. Messages may be translated or reworded; stable error codes decouple clients from prose phrasing.

For example, a client can map `booking.email.invalid` to the email field and show a localized message. For global errors, the client places the message in the form's status banner.

### 10.2. Never Return Internal Details

APIs must not return stack traces, queries, file paths, hostnames, or sensitive information. If a support reference ID is needed, generate a trace ID that discloses no internal data and log it correspondingly on the server.

### 10.3. Asynchronous UI Updates

For forms submitted via `fetch` or `XMLHttpRequest`, the client must handle both success and failure responses. Upon receiving validation errors, the UI should:

1. Clear stale errors that no longer apply.
2. Read the list of field errors and global errors.
3. Attach messages to the corresponding fields.
4. Mark fields invalid and link them to their messages.
5. Update the error summary.
6. Move focus to the error summary or first invalid field per designed behavior.

Do not show only a toast notification and force the user to search for the wrong field. If a request fails due to network loss or temporary server unavailability, that is a technical state distinct from validation and needs an appropriate message.

## 11. Accessibility and User Experience

Error feedback must work with mice, keyboards, screen readers, and varied screen sizes.

### 11.1. Clear Labels and Descriptions

Every field needs a `<label>` linked via `for` and `id`. Placeholders do not replace labels because placeholders vanish once users start typing and often have low contrast.

If a field has hint text, link the hint via `aria-describedby`. When an error occurs, include the error message's `id` in the description relationship so assistive technologies read both hint and error.

### 11.2. Do Not Rely on Color Alone

If an invalid field gets a red border, also include descriptive text or an icon. Users who cannot distinguish colors or use high-contrast modes must still recognize the invalid field.

Illustrative CSS:

~~~css
.field-error {
    margin-top: 0.35rem;
    color: #b42318;
    font-size: 0.95rem;
}

input[aria-invalid="true"],
select[aria-invalid="true"],
textarea[aria-invalid="true"] {
    border: 2px solid #b42318;
}

.error-summary {
    border: 2px solid #b42318;
    padding: 1rem;
    margin-bottom: 1.5rem;
}
~~~

In real interfaces, check text, border, and focus contrast ratios against the project's accessibility standards.

### 11.3. Keyboard Navigation and Focus

After submitting an invalid form, users need to locate the first error easily. Focus can be moved to the error summary heading or the first invalid field. Links inside the summary should move focus directly to the target field.

Do not alter tab order unpredictably. Avoid positive `tabindex` values; rely on logical DOM order and use `tabindex="-1"` only for containers receiving programmatic focus or active navigation.

### 11.4. Dynamic Announcements

For UIs updating errors without a full page reload, an `aria-live="polite"` region can announce outcomes to screen readers. Use `role="alert"` for messages needing immediate announcement, but avoid attaching too many alerts that interrupt users.

If the page fully re-renders after POST, heading structure, error summary, and focus management may already suffice for users to perceive changes. Test with actual screen readers rather than relying solely on ARIA attributes.

### 11.5. Input Assistance

Use appropriate input types and supportive attributes:

- `type="email"` for email addresses.
- `type="date"` for dates where device and formatting fit.
- `inputmode="numeric"` for numeric inputs on mobile keyboards.
- `autocomplete` for name, email, address, and relevant fields.
- `min`, `max`, `maxlength` to declare immediately checkable limits.

These attributes improve UX but never replace server-side validation.

## 12. Security When Handling Invalid Data

Requests from the browser must always be treated as untrusted data. Error flows can also introduce vulnerabilities if an application echoes unsanitized user data or messages.

### 12.1. Bind Only Permitted Fields

Use a dedicated form model or DTO with an explicit list of fields. Never bind requests directly onto entities containing sensitive fields such as roles, approval states, prices, owners, or permissions.

When using Spring `DataBinder`, allowed binding fields can be restricted as an extra safeguard. Nonetheless, dedicated DTOs remain the clearest way to define the input contract.

### 12.2. Escape Content When Rendering

Error messages may include values submitted by the user. Never insert such data into HTML using unescaped rendering. With Thymeleaf, prefer `th:text` for text content and `th:field` for form binding; avoid `th:utext` on untrusted data.

For example, never concatenate raw input directly into HTML:

~~~java
String html = "<p>Value " + userInput + " is invalid</p>";
~~~

Let the template engine perform context-aware output escaping. Output escaping mitigates Cross-Site Scripting (XSS) risks.

### 12.3. CSRF Protection and Access Control

Data-mutating forms must be protected by CSRF tokens when the app uses session/cookie authentication. Authorization checks must execute on the server for each resource and action; never rely on hiding buttons or fields in the UI.

A request may pass validation yet remain unauthorized. When that happens, respond with an appropriate authorization error rather than disguising it as a data entry error.

### 12.4. Never Write Sensitive Data to Logs

Never write passwords, tokens, OTP codes, card details, or sensitive contents to validation logs. When logging errors for diagnostics, log only error codes, correlation IDs, and minimal sanitized details.

## 13. Tricky Edge Cases and How to Handle Them

### 13.1. State Changes After Opening the Form

A user opens a form while spots are available, but someone else books before the first request is processed. Checks performed during form rendering are no longer valid.

The use case must re-check availability at execution time and persist within an appropriate transaction. If spots are gone, return the form with a specific message while keeping non-sensitive fields. If state conflicted, prompt the user to reload options.

### 13.2. Multiple Errors on One Field

A single field may violate multiple constraints—for example, both blank and failing format checks. Showing every message at once can overwhelm users. Prioritize rules or display only the most helpful message at that moment.

For example, if email is blank, "Please enter an email" is more helpful than "Invalid email format". Avoid showing contradictory messages for the same value.

### 13.3. Cross-Field Errors

If an end date must follow a start date, the message should clarify the relationship between the two fields. Display a global error at the top of the form linked to the fields to adjust. If one field is clearly the cause, attach the error to it so users do not have to guess.

### 13.4. Multi-Step Forms

In multi-step forms, decide whether an error on the current step discards data from previous steps. Store temporary state on the server or in a controlled session. Never trust multi-step data merely because it was submitted in an earlier step; re-verify permissions and critical rules upon final completion.

### 13.5. Repeated Form Submissions

Users may click submit multiple times or browsers may retry requests. For transaction-creating actions, consider idempotency keys or duplicate-prevention mechanisms. PRG helps avoid some re-submissions from refreshing result pages, though it does not solve every duplicate request or network retry scenario.

### 13.6. Network Errors and Timeouts

When a request receives no response, the client cannot know for sure whether the server processed it. Never force users to re-type all data without explaining the status. For operations capable of creating duplicate records, use idempotency keys or provide a way to look up request status.

### 13.7. File Upload Errors

Uploads can fail due to size, file type, content, or storage failure. Responses should state understandable limits and specify which file needs re-selection. Client-side MIME type and extension checks are only advisory; the server must validate content, size limits, storage filenames, and permissions. Never expose internal storage paths in messages.

## 14. Testing the Feedback Flow

Testing must verify both validation rules and observable user behavior.

### 14.1. Unit Tests for Form Validation and Domain Model

Form models can be tested with Jakarta Validator:

~~~java
ValidatorFactory factory = Validation.buildDefaultValidatorFactory();
Validator validator = factory.getValidator();

BookingForm form = new BookingForm();
form.setFullName("");
form.setEmail("not-an-email");
form.setGuests(0);

Set<ConstraintViolation<BookingForm>> violations =
    validator.validate(form);

assertFalse(violations.isEmpty());
~~~

Illustrative examples require appropriate imports and project fixtures. Beyond form models, Domain Model unit tests should check critical invariants and edge cases such as negative quantities, disallowed states, or missing data.

### 14.2. Controller Testing with MockMvc

An MVC test can send invalid data and assert that the Controller returns the expected View and errors:

~~~java
mockMvc.perform(post("/bookings")
        .param("fullName", "An")
        .param("email", "invalid-format")
        .param("guests", "0")
        .param("arrivalDate", "2030-04-20"))
    .andExpect(status().isOk())
    .andExpect(view().name("bookings/new"))
    .andExpect(model().attributeHasFieldErrors(
        "bookingForm", "email", "guests"
    ));
~~~

In real tests, configure the security context or CSRF token if Spring Security is enabled. Mock service dependencies to verify the use case is not called when binding or validation errors reject the request.

### 14.3. Business Logic Testing

Test scenarios such as:

- Capacity sells out after the user opens the form.
- Email already exists.
- User lacks permission to perform the action.
- Resource state has changed.
- Unique constraint violated during persistence.

These tests confirm errors translate cleanly from the use case or storage layer into handleable outcomes.

### 14.4. View and Accessibility Testing

Verify that:

- Fields have proper labels.
- Errors appear beside relevant fields.
- The error summary links to fields.
- Invalid fields have `aria-invalid` and reference their error messages.
- Non-sensitive entered data is preserved after errors.
- Secret data is not re-rendered.
- Errors are not communicated by color alone.
- The form can be navigated and corrected via keyboard.

Automated HTML and accessibility checks can supplement testing, yet manual checks with keyboard and screen readers remain necessary for critical flows.

### 14.5. Scenario Matrix

| Scenario | Expected Outcome |
|---|---|
| Required field left blank | Field error shown, other values preserved |
| Invalid email format | Clear formatting message |
| Unparseable date string | Binding error, form re-rendered |
| Cross-field rule violated | Global error or attached to appropriate field |
| Sold out at submission time | Business message shown, no booking created |
| Unauthorized request | Appropriate access error response |
| Database failure | Safe system error message |
| Resubmitting a succeeded request | No unintended duplicate record created |

## 15. Common Design Mistakes

### Validating Only in the Browser

JavaScript can be disabled or bypassed. If the server assumes data is valid just because the UI sets `required`, the app can store corrupted data or be exploited. Validate on the server side and enforce invariants in the Model.

### Putting All Validation in the Controller

Controllers easily become bloated with every rule, making logic hard to reuse and test. Keep request contract checks at the boundary; move business rules into use cases or the Domain Model.

### Showing a Generic Error for Everything

A message like "An error occurred" gives users no guidance on what to fix. Distinguish field errors, global errors, business errors, and system failures for tailored presentation.

### Clearing All Data After an Error

Constructing a new form object or redirecting without preserving state forces users to re-enter everything. Return the bound form object and retain safe inputs for reuse.

### Only Highlighting Invalid Fields in Red

Color alone is insufficient to convey information. Use text, semantic associations, and states perceivable by assistive technologies.

### Displaying Technical Messages

Exception names, stack traces, SQL statements, or server details are not user guidance. Map errors to safe business messages; keep technical details in controlled logs.

### Catching All Exceptions as Validation Errors

Doing so hides system failures and misleads users into editing unrelated inputs. Separate predictable errors, conflicts, and technical failures.

### Binding Entities Directly

Clients can submit extra unexpected fields to alter permissions, status, or internal state. Use form models or DTOs containing only permitted fields.

### Duplicating Validation Without a Clear Source of Truth

The same limit can drift across JavaScript, DTOs, and the Domain Model. Define authoritative rules in the appropriate layer, then keep client-side display hints aligned. Security and business constraints must still be enforced on the server.

## 16. Process for Designing Error Feedback

When building a new form or endpoint, follow this sequence:

1. **Define the input contract.** List permitted fields, data types, limits, and sensitive fields.
2. **Classify rules.** Determine which checks belong to structure, single-field, cross-field, business logic, or storage.
3. **Choose enforcement points.** Use HTML/JavaScript for UX assistance; use DTOs, use cases, and the Domain Model for server-side protection.
4. **Define error codes.** Create stable message codes and global error conventions.
5. **Design HTML responses.** Include error summary, field-adjacent errors, preserved inputs, and clear navigation.
6. **Design API responses.** Standardize status codes, error codes, field names, and payload structure.
7. **Handle sensitive data.** Clear or omit secret values on re-render; escape content when rendering.
8. **Check accessibility.** Ensure labels, focus, announcements, and keyboard navigation work.
9. **Test edge cases.** Cover binding, validation, business errors, conflicts, and technical failures.
10. **Review consistency.** Ensure identical errors are interpreted consistently across entry points and supported languages.

Before finishing, ask yourself:

- Does the server re-validate all untrusted data?
- Do users know which field to fix and how to fix it?
- Is entered data preserved safely?
- Are business errors ever confused with technical failures?
- Do messages leak any sensitive or internal information?
- Can keyboard and screen reader users locate the errors?
- Can API clients handle errors via stable codes without parsing prose?

## 17. Conclusion

Responding to invalid input is a core part of MVC interaction flows. The browser catches obvious errors early; the Controller and form model validate the input contract; the use case and Domain Model enforce business rules; and the database preserves data integrity under concurrent operations. The View presents field-level and global errors, retains valid inputs appropriately, and guides users forward.

When these responsibilities sit in the right places, the application both protects data and delivers a clear user experience. A well-designed error flow helps users fix the exact problem, enables API clients to handle outcomes consistently, and allows developers to test behavior at every boundary.
