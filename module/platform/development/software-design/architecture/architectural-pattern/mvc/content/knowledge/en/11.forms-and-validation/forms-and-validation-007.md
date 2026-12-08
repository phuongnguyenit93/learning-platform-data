# Preserving User-Entered Data on Error

When users submit a web form, they expect the application to keep what they already entered if an error occurs. If the form clears completely when one field has an invalid format or a rule is not met, the user must start over from scratch. For long forms—such as account registration, checkout, or profile updates—this creates frustration and increases the chance of new mistakes.

In the **Model–View–Controller (MVC)** pattern, preserving form data is part of the request–response flow. The Controller receives the data, performs binding and validation, and returns the View along with the entered values and appropriate error messages. When valid, the Controller invokes business logic and moves to the next step.

Preserving data does not mean trusting or storing every value sent by the client. The application must distinguish between data allowed to be re-displayed, sensitive data that must be cleared, reference data that must be reloaded, and data written to the business Model only after verification.

## 1. Why Preserve Data When a Form Has Errors?

Consider an account creation form with full name, email, date of birth, and password. The user fills out all fields and submits. The server discovers the email is already in use. If the page renders an empty form, the user has to retype their full name, date of birth, and other fields even though those had no errors.

Preserving entered data ensures:

- Users only need to fix the erroneous field.
- Valid values are not lost when another field fails.
- Error messages can appear directly next to their corresponding fields.
- A more consistent experience across long or multi-step forms.
- Fewer repeated requests just to recover lost input.

For server-rendered HTML MVC applications, form data can be kept in the form object or request model and passed back to the View. For APIs, the server typically returns error details per a JSON contract; the client retains the current form state and displays field-level errors.

## 2. Form Processing Flow in MVC

A common flow when a user submits a form is:

1. The View displays the form and initial values.
2. The user enters data and sends a POST request.
3. The Controller receives the request and binds data into an input object.
4. The application checks data types, formats, and input constraints.
5. If errors exist, the Controller returns the View along with the entered object and error list.
6. The View re-displays preservable values while highlighting invalid fields and explaining how to fix them.
7. If data is valid, the Controller invokes the use case or business service.
8. When the operation succeeds, the application redirects or returns an appropriate result.

~~~mermaid
flowchart TD
    U[User fills out form] --> V[View sends POST]
    V --> C[Controller receives request]
    C --> B[Binding and validation]
    B -->|Has errors| E[Keep form data and errors]
    E --> R[Re-render View]
    R --> U
    B -->|Valid| A[Invoke use case / Model]
    A -->|Success| S[Redirect or success response]
    A -->|Fixable business error| E
~~~

The Controller coordinates the response. Business rules are still verified in the Model or business service. For instance, binding may confirm that quantity is a positive integer, while the Model must still verify whether that quantity can be supplied.

## 3. Using a Dedicated Form Object for Input Data

Do not bind all request fields directly into a persistence entity by default. An entity may contain status, ownership, prices, internal IDs, or fields the client must not modify.

Create a form object or request DTO containing only the fields users are allowed to submit.

Example registration form:

~~~java
public class RegistrationForm {
    @NotBlank
    @Size(max = 100)
    private String fullName;

    @NotBlank
    @Email
    @Size(max = 254)
    private String email;

    @NotNull
    @Past
    private LocalDate birthDate;

    @NotBlank
    @Size(min = 12, max = 100)
    private String password;

    // Getters and setters
}
~~~

These annotations illustrate input format constraints. Actual rules for minimum age, password length, email domains, or account policies must reflect product requirements and may be checked further in business logic.

A form object offers several benefits:

- Explicitly states which fields the client is allowed to submit.
- Decouples the form contract from the entity structure.
- Supports field-by-field binding and validation.
- Easily retains entered values when returning to the View.
- Reduces mass assignment risk, where clients send extra fields to alter internal state.

With Spring MVC, bindable fields can be restricted via binder configuration when needed. Even when using a dedicated DTO, define clearly which fields may come from the client; do not treat a DTO as an automatic authorization mechanism.

## 4. Binding and Validation in Spring MVC

Spring MVC binds request parameters into a form object and stores binding/validation errors in `BindingResult`.

Controller example:

~~~java
@Controller
@RequestMapping("/registrations")
public class RegistrationController {
    private final RegistrationService registrationService;

    public RegistrationController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("form", new RegistrationForm());
        return "registrations/new";
    }

    @PostMapping
    public String submit(
            @Valid @ModelAttribute("form") RegistrationForm form,
            BindingResult bindingResult,
            Model model
    ) {
        if (bindingResult.hasErrors()) {
            // Do not keep authentication secrets in data used for re-rendering.
            form.setPassword(null);
            loadReferenceData(model);
            return "registrations/new";
        }

        try {
            RegistrationCommand command = new RegistrationCommand(
                    form.getFullName(),
                    form.getEmail(),
                    form.getBirthDate(),
                    form.getPassword()
            );
            registrationService.register(command);
            form.setPassword(null);
            return "redirect:/registrations/success";
        } catch (EmailAlreadyRegisteredException ex) {
            form.setPassword(null);
            bindingResult.rejectValue(
                    "email",
                    "email.alreadyRegistered",
                    "This email is already in use."
            );
            loadReferenceData(model);
            return "registrations/new";
        }
    }

    private void loadReferenceData(Model model) {
        model.addAttribute("countries", registrationService.getCountries());
    }
}
~~~

The use case accepts a dedicated command structure instead of depending directly on the web-layer form object:

~~~java
public record RegistrationCommand(
        String fullName,
        String email,
        LocalDate birthDate,
        String rawPassword
) {}
~~~

One important detail: the `BindingResult` parameter must immediately follow the parameter validated with `@Valid` or `@Validated`. That way, the Controller receives the corresponding binding and validation errors.

When errors occur, the method returns the View name directly. The form object and `BindingResult` stay in the current request, allowing the View to read the entered values and per-field errors. Do not instantiate a new form object in the error branch, as doing so wipes out bound data.

In the example, the Controller also reloads the country list. Reference data such as selection lists, categories, or dropdown options generally must be reloaded whenever rendering the form, including on error.

## 5. Re-Displaying Values and Errors in the View

With Thymeleaf, bind the form object via `th:object`, individual fields via `th:field`, and errors via `th:errors`.

~~~html
<form th:action="@{/registrations}" th:object="${form}" method="post">
    <div>
        <label for="fullName">Full Name</label>
        <input id="fullName" type="text" th:field="*{fullName}">
        <small th:if="${#fields.hasErrors('fullName')}"
               th:errors="*{fullName}"></small>
    </div>

    <div>
        <label for="email">Email</label>
        <input id="email" type="email" th:field="*{email}">
        <small th:if="${#fields.hasErrors('email')}"
               th:errors="*{email}"></small>
    </div>

    <div>
        <label for="birthDate">Birth Date</label>
        <input id="birthDate" type="date" th:field="*{birthDate}">
        <small th:if="${#fields.hasErrors('birthDate')}"
               th:errors="*{birthDate}"></small>
    </div>

    <div>
        <label for="password">Password</label>
        <input id="password" name="password" type="password">
        <small th:if="${#fields.hasErrors('password')}"
               th:errors="*{password}"></small>
    </div>

    <button type="submit">Create Account</button>
</form>
~~~

Thymeleaf uses `BindingResult` to retrieve bound values and rejected values when type conversion fails. Thus, if a user enters a string that cannot convert to a number or date, binding error info can be shown alongside the value so they can fix it. The password field is rendered using an input without a `value` attribute; this preserves the error message without reflecting the rejected value back into HTML.

For plain text fields, `th:field` retains the entered value. For select, checkbox, or radio inputs, bind the right data type and supply the choice list so the View knows which item is selected. Never build HTML manually from user-submitted strings while bypassing the template engine's escaping mechanism.

## 6. Distinguishing Binding, Validation, and Business Errors

Not all errors arise at the same step. Distinguishing them helps decide what data to keep and how to display it.

| Error Type | Example | Where Detected | How to Respond |
|---|---|---|---|
| Binding/conversion | Malformed date; text in quantity field | MVC binding layer | Keep rejected value and display field error |
| Input validation | Blank email, name too long, invalid birth date | Validator on form DTO | Return form with errors |
| Business rule | Email already registered; promo code expired; product discontinued | Model or business service | Attach appropriate field error or global message |
| Technical error | Database unavailable | Infrastructure | Safe message; log details and correlation ID |

Binding and validation errors can usually be fixed directly on the form. Business errors can also be presented for the user to adjust, though not always tied to a single field. For instance, an order that cannot be created because an item just went out of stock may need a global banner at the top of the form.

Technical errors like a lost database connection should never expose stack traces or infrastructure details to users. Non-sensitive form data can still be preserved during transient failures, but design carefully so you never accidentally retain secrets or repeat write operations.

## 7. Preserving Data on Business Errors

A form may pass input validation yet fail during business execution. For example, an email is properly formatted but already used by another account.

The Controller can add an error to `BindingResult`:

~~~java
bindingResult.rejectValue(
        "email",
        "email.alreadyRegistered",
        "This email is already in use."
);
return "registrations/new";
~~~

Or add a global error for the entire form:

~~~java
bindingResult.reject(
        "registration.notAvailable",
        "Unable to create account right now. Please review your information."
);
return "registrations/new";
~~~

The View can render global errors:

~~~html
<div th:if="${#fields.hasGlobalErrors()}">
    <p th:each="error : ${#fields.globalErrors()}"
       th:text="${error}"></p>
</div>
~~~

Business errors should be mapped to stable error codes or meaningful messages. Do not let the View infer meaning from raw technical exception strings. In multilingual systems, error codes can be resolved to locale-specific messages.

## 8. When to Return the View Directly vs. Redirect?

This distinction is crucial when preserving form data.

### 8.1. When Validation Fails: Typically Return the View Directly

After a POST with binding or validation errors, the Controller usually re-renders the View within the current request:

~~~java
if (bindingResult.hasErrors()) {
    return "registrations/new";
}
~~~

This retains the form object, `BindingResult`, and rejected values. Redirecting immediately starts a new request that will not automatically carry this data.

### 8.2. When the Operation Succeeds: Use Post/Redirect/Get

After successfully persisting data, the application usually redirects to a result page:

~~~java
registrationService.register(form);
return "redirect:/registrations/success";
~~~

The Post/Redirect/Get (PRG) pattern ensures refreshing the result page reloads the GET request rather than resubmitting the POST form, reducing duplicate submissions caused by refresh.

### 8.3. If Redirecting on Error Is Unavoidable

In some designs, redirecting after POST may be required even on error. In that case, you must explicitly carry the necessary data into the next request, usually via flash attributes or a server-side draft.

With Spring MVC, `RedirectAttributes` can be used:

~~~java
redirectAttributes.addFlashAttribute("form", form);
redirectAttributes.addFlashAttribute(
        "formErrors",
        validationMessages
);
return "redirect:/registrations/new";
~~~

Flash attributes are stored temporarily for the next request and then discarded. However, they do not automatically reconstruct a full `BindingResult` if the application needs exact field errors and rejected values. To preserve binding errors, you must store and restore the corresponding error information as well, or use a dedicated structured error model.

Do not place sensitive or full form data into URL query strings. URLs can appear in browser history, server logs, analytics, and referrer headers.

## 9. Fields That Should Not Be Pre-Filled

Preserving user input does not mean pre-filling every field. Certain data must be cleared or re-entered for security reasons.

| Field Type | Should Re-Fill? | Reason |
|---|---|---|
| Full name, address, notes | Usually yes | Not authentication secrets; avoids retyping |
| Email, phone number | Usually yes | User needs to fix typos or confirm |
| Password and password confirmation | No | Never store or reflect authentication secrets into HTML |
| OTP codes, recovery codes | No | Short-lived, sensitive, and possibly expired |
| Card number, CVV, or secret payment info | No | Sensitive financial data; follow payment gateway procedures |
| CSRF, session, or access tokens | Never put in form object | Managed by dedicated security mechanisms |
| File uploads | Cannot pre-fill | Browsers forbid setting file input values via HTML |

Specifically, never write passwords or OTPs into flash attributes, logs, session drafts, or error messages. In the Controller example, the password is cleared from the form object before re-rendering the error form; the View also leaves the password input blank. When the use case succeeds, raw passwords must follow the application's authentication policy (e.g. hashing with a password-hashing algorithm) and never be stored in plaintext. If the user enters a sensitive field incorrectly, prompt them to re-enter it.

## 10. Protecting Data When Re-Rendering Forms

Preserving data also requires ensuring that user input cannot become executable content in the browser.

### 10.1. Output Escaping

If a user enters a string containing HTML or JavaScript, the View must escape it appropriately for the output context. For example, a display name containing HTML tags must be treated as plain text, not rendered as arbitrary markup.

With Thymeleaf, use `th:text` for normal text rather than `th:utext` unless displaying sanitized, controlled HTML is specifically needed. Proper escaping mitigates cross-site scripting (XSS).

### 10.2. Do Not Trust Hidden Fields

A hidden field can hold a value such as a draft ID or return path, yet users can still modify it. Never use hidden fields as the source of truth for prices, roles, owners, order statuses, or permissions.

If an identifier must be preserved, the server must verify that the current user is authorized to act on that resource.

### 10.3. Restricting Bindable Fields

A dedicated Form DTO is the first line of defense. In Spring MVC, `WebDataBinder` can further restrict allowed fields:

~~~java
@InitBinder("form")
public void configureBinder(WebDataBinder binder) {
    binder.setAllowedFields(
            "fullName",
            "email",
            "birthDate",
            "password"
    );
}
~~~

The object name in `@InitBinder` must match the name used in `@ModelAttribute`. Verify framework binding behavior and do not treat allowed-field lists as a substitute for authorization or business rules.

### 10.4. Keeping CSRF Tokens via Security Mechanisms

POST forms must submit a CSRF token if the application uses CSRF protection. Frameworks typically expose the token via the model or integrate automatically with templates. Do not store tokens in business DTOs or flash data solely to recover forms; let the security layer issue and verify tokens according to their lifecycle.

## 11. Select, Checkbox, Radio, and Reference Data

Selection fields must be rendered with both the submitted value and the current list of available options.

Example country selection form:

~~~html
<select th:field="*{countryCode}">
    <option value="">-- Select country --</option>
    <option th:each="country : ${countries}"
            th:value="${country.code}"
            th:text="${country.name}">
    </option>
</select>
<small th:if="${#fields.hasErrors('countryCode')}"
       th:errors="*{countryCode}"></small>
~~~

The Controller must reload `countries` when rendering an error form. If the choice list is missing from the model, the View cannot show the previously selected option even though the form object still holds the value.

For multi-select checkboxes, align the data type as a list of codes, a set, or a boolean. For radio buttons, each choice must share the same field name and use a stable value. Do not submit translated display labels as values; submit stable codes and map them to display labels.

## 12. File Uploads and Multi-Step Forms

### 12.1. File Uploads

Browsers do not allow servers to pre-fill `input type=file` values. If an image upload form fails validation on a description field, the user may have to re-select the file.

Ways to reduce inconvenience:

- Clearly display which file was already chosen if the request uploaded it to a secure temporary area.
- Track temporary files via a random identifier bound to the authenticated session or user.
- Enforce size limits, content-type restrictions, and retention lifetimes on temporary files.
- Delete temporary files upon completion, expiration, or user cancellation.
- Never trust client-declared filenames, extensions, or content types.

If temporary uploads are used, file identifiers must be ownership-checked and must never allow another user to access the file.

### 12.2. Multi-Step Forms

A workflow such as checkout may span shipping address, delivery method, and payment. When each step is a separate request, incomplete data can be kept in a server-side draft or temporary store.

Guidelines to apply:

- Bind the draft to the authenticated user or session.
- Enforce an expiration time and clean up stale data.
- Re-validate data at each step and before final confirmation.
- Never store secrets like CVVs or OTPs in drafts.
- Never trust hidden fields sent back by the client; verify against the server-side draft.
- Create or update official business state only when the final use case confirms successfully.

For sensitive payment data, use tokens or references issued by the payment system instead of holding raw card details directly.

## 13. Preserving Data When Using JSON APIs

With APIs, the server does not render HTML, yet it still needs to return structured errors so the client knows which fields are invalid.

Example validation response:

~~~json
{
  "type": "validation_error",
  "message": "Please review your information.",
  "fieldErrors": {
    "email": "This email is already in use.",
    "birthDate": "Birth date is invalid."
  }
}
~~~

The client retains its current form state, highlights fields listed in `fieldErrors`, and lets the user make corrections. The server does not need to echo back all sensitive data submitted by the client.

API error contracts should have stable codes, consistent field names, and helpful messages. Never require clients to parse exception strings or stack traces to identify errors.

## 14. Testing Form Data Preservation

Tests should verify both the errors and the preserved data, rather than checking only the HTTP status code.

### Testing the Controller

- When email is malformed, the Controller returns the expected View.
- The form object still holds valid entered fields.
- `BindingResult` contains an error on the expected field.
- Business errors are attached to the right field or as global errors.
- Reference lists like `countries` are reloaded.
- On success, the Controller redirects per PRG.

### Testing the View

- Text fields re-display entered values.
- Selects, checkboxes, and radio buttons retain selections.
- Errors appear beside the field or at the top of the form.
- User-entered values are properly escaped.
- Passwords, OTPs, and secret payment data do not appear in HTML.

### Security Testing

- Fields outside the allowlist cannot bind into the input object.
- Modified hidden fields do not bypass permission or rule checks.
- CSRF tokens are enforced per security configuration.
- Temporary files cannot be accessed by other users.

### Integration Testing

Submit a request with several valid fields and one invalid field, then inspect the HTML or JSON response. Verify valid data is preserved, sensitive data is not echoed, and mutating business logic is not executed when validation fails.

## 15. Common Design Mistakes

### Instantiating a New Form Object on Error

If the Controller creates an empty object before returning the View, bound data is lost. Reuse the object received from the request and its `BindingResult`.

### Redirecting Immediately on Validation Error Without Carrying Data

A redirect creates a new request. The POST request's form object and `BindingResult` do not automatically exist in the GET request. Only redirect when a clear flash or draft mechanism is implemented.

### Preserving Values While Forgetting to Reload Choice Lists

The form object may still hold `countryCode`, yet the View lacks the `countries` list to render. Reload reference data every time the form is returned.

### Binding Directly to Entities

Clients can submit extra fields absent from the UI such as `status`, `ownerId`, or `price`. Use a field-restricted form DTO and verify permissions on the server.

### Re-Populating Secret Fields

Never put passwords, OTPs, CVVs, or tokens into HTML, logs, flash data, or drafts. Prompt the user to re-enter them when needed.

### Rendering Raw Technical Error Strings in the View

Exceptions may expose internal details or confuse users. Map them to appropriate error codes and messages.

### Treating Unvalidated Form Data as Official Business State

Holding form data in a request or draft does not mean it has been accepted into the business Model. Only update official state after the use case confirms validity.

## 16. Form Review Checklist

- [ ] Form binds to a form object or DTO with allowed fields.
- [ ] Controller preserves the form object and `BindingResult` on error.
- [ ] `BindingResult` immediately follows the `@Valid` or `@Validated` parameter.
- [ ] View binds fields using the appropriate binding mechanism and displays per-field errors.
- [ ] Reference option lists are reloaded when rendering errors.
- [ ] Binding, validation, business, and technical errors are distinguished.
- [ ] Redirects are used on error only when a proper data/error transfer mechanism exists.
- [ ] PRG is applied after successful operations where appropriate.
- [ ] Passwords, OTPs, CVVs, and tokens are neither re-filled nor logged.
- [ ] Dynamic data is escaped on render.
- [ ] Hidden fields and client-submitted data are still verified server-side.
- [ ] File uploads and multi-step drafts enforce access control, expiration, and cleanup.
- [ ] Tests verify both preserved values and non-echoed sensitive data.

## Conclusion

Preserving user-entered data when reporting errors makes forms easier to fix and reduces repetitive typing. In MVC, the Controller should retain the form object with binding/validation errors and return the View within the current request; the View binds fields to display previous values and corresponding errors. On success, PRG prevents duplicate POST submissions on page refresh. Preserving data requires clear boundaries: use dedicated DTOs, reload reference data, escape output, never pre-fill secret fields, and validate all values server-side before updating the business Model.
