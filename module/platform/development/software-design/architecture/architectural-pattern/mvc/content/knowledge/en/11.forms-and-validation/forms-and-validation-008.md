# Mapping Errors to Individual Fields and Global Messages

In the **MODEL_VIEW_CONTROLLER** module, the Controller receives form data, validates input, and orchestrates the use case. When data is invalid or business logic rejects the operation, the application must help users understand what needs fixing. An error tied to a specific field should appear right beside that field; an error relating to the entire form or overall operation should be presented as a global message.

Mapping errors to the right place helps users fix mistakes quickly, reduces repeated form submissions, and keeps business rules consistent. In Spring MVC applications, **BindingResult** stores binding and validation errors; **FieldError** describes an error on a single field; **ObjectError** describes an error on the entire form object. The View receives these errors and presents them clearly, while the Controller remains responsible for connecting validation outcomes to responses.

## 1. Distinguishing Field Errors from Global Errors

A form may have multiple types of errors:

- **Field error:** an individual value is malformed, missing, too long, or violates a field constraint—such as an invalid email or a password that is too short.
- **Global/object error:** an error spanning multiple fields or the whole form object—such as an end date that must come after a start date.
- **Operation business error:** data is well-formed, yet the action cannot proceed in the current state—such as an expired promo code or a fully booked time slot.
- **System error:** an infrastructure failure or unexpected fault. Users should receive a safe message, while technical details are logged server-side.

Example booking form with start date, end date, and notes:

| Error | Appropriate Display Location |
|---|---|
| Invalid start date format | Directly beneath the start date field |
| End date left blank | Directly beneath the end date field |
| End date earlier than start date | Global form message, or attached to the end date field if that makes the fix clearer |
| Time slot already full | Global message explaining the operation cannot be completed |
| Booking service temporarily unavailable | Global error message without exposing server details |

Do not lump every error into one generic paragraph. When the user can fix a specific field, point directly to that field. Conversely, do not attach an overall error to an arbitrary field when the condition involves multiple values.

## 2. Creating a Form Input Object

Use a dedicated form object or request DTO rather than binding directly into a domain entity. The form object defines which fields users are allowed to send and their basic input constraints.

Example registration form:

~~~java
public class RegistrationForm {
    @NotBlank
    @Email
    private String email;

    @NotBlank
    @Size(min = 10, max = 72)
    private String password;

    @NotBlank
    private String displayName;

    // getters and setters
}
~~~

Annotations such as **@NotBlank**, **@Email**, and **@Size** describe single-field conditions. When Spring MVC binds form data and runs Bean Validation, errors are recorded in **BindingResult**.

Form objects help control input data. They do not replace authorization checks or business rules. For example, if the form omits a **role** field, clients cannot request a role change via standard binding; the use case must still verify which roles are allowed to perform the operation.

## 3. `BindingResult` and Reading Errors

In Spring MVC, a Controller method can accept the form object alongside **BindingResult**:

~~~java
@PostMapping("/registrations")
public String register(
        @Valid @ModelAttribute("form") RegistrationForm form,
        BindingResult result,
        Model model) {

    if (result.hasErrors()) {
        return "registrations/new";
    }

    registrationService.register(form);
    return "redirect:/registrations/complete";
}
~~~

**BindingResult** must immediately follow the bound parameter to receive its errors. If errors exist, the Controller returns the form View so the user can correct them. If there are no errors, the Controller proceeds to invoke the use case.

Commonly used methods:

| Method | Meaning |
|---|---|
| **hasErrors()** | At least one binding or validation error exists |
| **hasFieldErrors("email")** | The `email` field has errors |
| **getFieldErrors("email")** | Retrieves errors for the `email` field |
| **hasGlobalErrors()** | Errors exist applying to the entire object |
| **getGlobalErrors()** | Retrieves global errors |
| **rejectValue("email", code)** | Adds an error to a specific field |
| **reject(code)** | Adds a global error to the object |

Binding errors and validation errors can occur together. For example, a user enters text in an integer field; the framework fails to convert the value and records a binding error. Once conversion succeeds, Bean Validation evaluates constraints such as minimum or maximum bounds.

## 4. Displaying Field Errors in the View

With Thymeleaf, **th:field** binds an input to a form object property and **th:errors** renders that field's errors. Example:

~~~html
<form th:action="@{/registrations}"
      th:object="${form}"
      method="post">
  <div>
    <label for="email">Email</label>
    <input id="email"
           type="email"
           th:field="*{email}"
           th:attr="aria-invalid=${#fields.hasErrors('email')}" />
    <p th:if="${#fields.hasErrors('email')}"
       th:errors="*{email}"
       id="email-error"></p>
  </div>

  <div>
    <label for="displayName">Display Name</label>
    <input id="displayName"
           type="text"
           th:field="*{displayName}" />
    <p th:if="${#fields.hasErrors('displayName')}"
       th:errors="*{displayName}"></p>
  </div>

  <button type="submit">Register</button>
</form>
~~~

When the email is malformed or left blank, the message appears directly beneath the email field. Users immediately recognize which field needs fixing rather than guessing from a list at the top of the page.

The View only presents errors provided by the Controller and validation layer. Do not rewrite business rules inside templates or rely solely on JavaScript to determine data validity.

## 5. Displaying Global Form Messages

Global errors are typically added when a condition spans multiple fields or an operation cannot be completed. In Spring MVC, **BindingResult.reject(...)** adds an object-level error:

~~~java
if (form.getEndDate() != null
        && form.getStartDate() != null
        && form.getEndDate().isBefore(form.getStartDate())) {
    result.reject(
            "booking.dateRange.invalid",
            "End date must be after start date."
    );
}
~~~

Thymeleaf can render the global error block at the top of the form:

~~~html
<div th:if="${#fields.hasGlobalErrors()}"
     role="alert"
     aria-live="polite">
  <p th:each="error : ${#fields.globalErrors()}"
     th:text="${error}"></p>
</div>
~~~

A form can have multiple global errors. Displaying them as a list informs the user of all unmet conditions. Even when there is only one message, maintain a consistent structure so the UI scales cleanly.

## 6. Mapping Business Errors to Appropriate Fields

Not every error is detected before invoking the use case. Some errors are only discovered when checking current state or system data—for example, an email already in use, an expired promo code, or a time slot just booked by someone else.

If the error can be resolved by changing a specific field, the Controller can call **rejectValue**:

~~~java
try {
    registrationService.register(form);
} catch (EmailAlreadyUsedException exception) {
    result.rejectValue(
            "email",
            "registration.email.taken",
            "This email is already in use."
    );
    return "registrations/new";
}
~~~

If the error applies to the whole operation, call **reject**:

~~~java
try {
    bookingService.create(form.toCommand());
} catch (BookingUnavailableException exception) {
    result.reject(
            "booking.slot.unavailable",
            "This time slot is no longer available. Please choose another time."
    );
    return "bookings/new";
}
~~~

These examples show the Controller translating business errors into UI errors. The rules determining whether an email is taken or a slot is available still belong to the use case/Model and must execute server-side. Do not rely solely on browser checks because state can change between form display and form submission.

For public flows, consider whether overly specific messages could enable account enumeration. If confirming whether an email exists is sensitive, use a neutral message aligned with product policy.

## 7. Errors Spanning Multiple Fields

Some conditions do not belong to a single field alone. Examples:

- End date must be after start date.
- Password confirmation must match password.
- At least one of email or phone number must be provided.
- Minimum quantity must be less than or equal to maximum quantity.

Two common presentation approaches exist:

1. **Global error:** used when the condition involves multiple fields and no single field bears sole responsibility.
2. **Error attached to a representative field:** used when there is a specific field the user should adjust, such as an end date invalid relative to the start date.

Bean Validation supports class-level constraints to check multiple properties. For instance, you can create a **@ValidDateRange** annotation on the form and a validator comparing the two dates. When a class-level constraint fails, Spring normally records an object-level error. To attach the error to a specific field instead, the validator can build a violation targeting the corresponding property node.

Avoid creating duplicate errors for the same condition—such as showing a global "invalid dates" message plus two separate errors on both start date and end date if that leaves users unsure which field to edit. Messages should guide one concrete action.

## 8. Using Error Codes and `MessageSource` for Consistent Messages

Do not scatter hardcoded messages across every Controller and template. Using message keys enables reuse, wording updates, and multilingual support.

For example, the Controller adds an error by code:

~~~java
result.rejectValue(
        "email",
        "registration.email.taken"
);
~~~

In a Vietnamese message bundle file, you can declare:

~~~properties
registration.email.taken=Email này đã được sử dụng.
booking.dateRange.invalid=Ngày kết thúc phải sau ngày bắt đầu.
booking.slot.unavailable=Khung giờ này vừa hết chỗ. Vui lòng chọn thời gian khác.
~~~

Spring uses **MessageSource** and message code resolution to find matching messages. Locale-specific bundles can be provided, such as **messages_vi.properties** and **messages_en.properties**. The View displays the message resolved for the active locale.

Error codes should be stable and describe the cause, while wording can evolve with language and product UX. Never expose internal database or exception error codes as public messages.

## 9. Preserving User-Entered Data

When a form has errors, users should not have to retype every field. `BindingResult` and the form object allow the View to re-display successfully bound values.

However, not every field should be pre-filled:

- Name, email, category selections, and non-sensitive notes can be preserved.
- Passwords, verification codes, tokens, or sensitive data should not be re-displayed after errors.
- Rejected values or untrusted input must never be inserted into raw HTML.
- Do not log the entire form object if it contains secret information.

With Thymeleaf, **th:field** typically pulls values from `BindingResult` and the form object to repopulate inputs. For sensitive fields like passwords, leave the input empty when re-rendering the form and ask the user to re-enter it if needed.

## 10. Combining Field Errors, Global Errors, and Accessibility

Error messages must be perceivable by users relying on a mouse, keyboard, or assistive technologies:

- Place messages beside the invalid field and use specific wording.
- Mark invalid fields with **aria-invalid="true"** when errors exist.
- Link fields to their messages with **aria-describedby** where appropriate.
- Show a summary of global errors at the top of the form when there are multiple errors or form-wide failures.
- Use semantic live regions such as **role="alert"** or **aria-live** so assistive technologies announce updates.
- Never use red color alone to signal errors; include text or meaningful icons.
- On failed submission, consider moving focus to the error summary or the first invalid field.

Example of a field linked to its error message:

~~~html
<label for="email">Email</label>
<input id="email"
       name="email"
       aria-invalid="true"
       aria-describedby="email-help email-error" />
<small id="email-help">Use an email address you can access.</small>
<p id="email-error">Please enter a valid email address.</p>
~~~

When having both an error summary and inline field errors, avoid overly repetitive announcements. The summary can briefly list the fields needing attention and link directly to each field.

## 11. Re-Render Form or Redirect on Error?

When a form is invalid, the standard approach is to re-render the same View in the current response to keep `BindingResult`, errors, and entered data. Redirecting immediately on error does not automatically preserve `BindingResult` in the next request; preserving it requires flash attributes or a dedicated temporary storage mechanism.

After successfully processing a POST operation, **Post/Redirect/Get** can send the browser to a result page. Thus:

| Outcome | Typical Response |
|---|---|
| Form invalid | Re-render form with errors |
| Business rule rejected, user can fix | Re-render form with appropriate errors |
| Operation succeeded | Redirect to completion or detail page |
| System error | Generic error page or appropriate error response |

Do not follow a rigid rule to redirect on every error. Choose the response based on whether the user needs to keep editing the form and what kind of client sent the request.

## 12. Distinguishing Form Errors from API Errors

HTML forms typically need field-attached errors and global messages so users can make edits directly. APIs usually return a machine-readable error structure containing an error code, message, and list of errors by field path.

Example JSON structure:

~~~json
{
  "code": "VALIDATION_FAILED",
  "message": "Submitted data is invalid.",
  "fieldErrors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Please enter a valid email."
    }
  ],
  "globalErrors": [
    {
      "code": "DATE_RANGE_INVALID",
      "message": "End date must be after start date."
    }
  ]
}
~~~

This is an illustrative contract, not a mandatory HTTP format. **400 Bad Request** or **422 Unprocessable Content** can be used according to your published API convention. Clients can map **fieldErrors** to corresponding inputs and show **globalErrors** at the top of the form.

Never return stack traces, SQL statements, class names, or raw exception messages in API errors. Public error codes should be stable so clients do not have to parse prose to decide behavior.

## 13. Testing Error Mapping

Tests must verify not only that the form was rejected, but also that errors were attached in the right place and the View received all required data.

Cases worth testing:

- Blank email creates a field error on **email**.
- Malformed email produces the appropriate message on the email field.
- End date before start date creates a global error or an error on the designated field.
- Full time slot creates a global business error.
- Form re-renders with preserved non-sensitive values.
- Password field is not pre-filled after an error.
- System errors do not disclose internal details.
- API responses return error codes and field paths matching the contract.

Spring MVC test example:

~~~java
@WebMvcTest(RegistrationController.class)
class RegistrationControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    RegistrationService registrationService;

    @Test
    void emptyEmailIsMappedToFieldError() throws Exception {
        mvc.perform(post("/registrations")
                        .param("email", "")
                        .param("password", "long-enough-password")
                        .param("displayName", "Lan"))
                .andExpect(status().isOk())
                .andExpect(view().name("registrations/new"))
                .andExpect(model().attributeHasFieldErrors("form", "email"));
    }
}
~~~

This example demonstrates asserting that a validation error maps to the right form property. Depending on Spring Security configuration, POST tests may need a CSRF token. For global or business errors, mock the use case to throw the corresponding exception and assert that **BindingResult** contains the global or field error as designed.

## 14. Form Error Handling Workflow

When implementing a new form, follow this sequence:

1. Identify fields, data types, and input constraints.
2. Create a dedicated form object with appropriate validation.
3. Classify which conditions are field errors, multi-field errors, or global business errors.
4. In the Controller, accept the form alongside `BindingResult` and check for errors after binding/validation.
5. If the use case detects a business error, map it to a field using **rejectValue** or to the form using **reject**.
6. On error, reload auxiliary data needed by the View and render the form.
7. Use message codes to support localization and consistent wording.
8. Display errors prominently, bound to inputs, and accessible to assistive technologies.
9. Never re-fill sensitive fields or expose technical details.
10. Test field errors, global errors, preserved data, and final responses.

For instance, a booking form can validate date formats per field, validate the date range at the form level, and check slot availability inside the use case. The Controller maps each error type into an appropriate response; the View presents errors right where the user can take action.

## Conclusion

Field errors should appear beside inputs so users know exactly which value to correct; global errors fit conditions spanning multiple fields or the entire operation. In Spring MVC, `BindingResult`, `FieldError`, `ObjectError`, `rejectValue`, and `reject` represent these error types. When the Controller maps errors accurately, the View presents clear messages, and tests verify both errors and preserved data, MVC forms become easier to use and more reliable.
