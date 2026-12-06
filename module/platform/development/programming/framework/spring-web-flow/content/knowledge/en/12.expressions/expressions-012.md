# Handling Missing Values, Nulls, and Expression Evaluation Errors

In the **Expressions** chapter, this article addresses common situations when Spring Web Flow reads data from forms, scopes, or services: a property not yet created, a present value that is `null`, an empty string, or an expression that fails to evaluate. Properly distinguishing these cases lets a flow branch intentionally, display fitting feedback, and avoid letting runtime errors disrupt the entire journey.

Spring Web Flow uses expressions to read and write scope data, invoke business beans, check conditions, and pass results into subsequent states. In modern configurations, Spring Expression Language (SpEL) is commonly used; the parser can be configured, and exact syntax must match your application's Spring Web Flow / Spring Framework version.

## 1. Distinguishing Missing, Null, Empty, and Invalid

The following states are not identical and should not be handled with a single catch-all default:

| State | Meaning | Example |
| --- | --- | --- |
| Missing | Property or key was never supplied, initialized, or present in input data. | Form omitted `phone`; map lacks key `email`. |
| `null` | Reference or key exists, yet its current value is `null`. | `flowScope.booking` was set to `null`; `form` has key `email` mapped to `null`. |
| Empty | Value exists, yet its content is empty or has zero elements. | `""`, whitespace-only string, empty list. |
| Invalid | Value exists, yet violates format, type, or business rules. | Date `31/02`, malformed email, nonexistent booking ID. |
| Evaluation error | The expression itself cannot be parsed or executed. | Syntax error, calling a nonexistent method, accessing a property on a null object. |

For example, `email == null` does not mean the same thing as `email == ''`. An empty email might be acceptable if the field is optional, whereas a malformed email requires reporting an error. Similarly, an omitted `bookingId` may require restarting the flow; a submitted ID whose record is absent may route to a "not found" state.

Before writing expressions, define the business meaning of each field: required or optional, allowed to be absent or not, whether empty values are valid, and how the user can edit or retry when invalid.

## 2. Detecting Missing Values in Map-Based Data

Spring Web Flow scopes expose data by property name. For a `Map` stored in scope by the application, distinguish an absent key from a key mapped to `null` using `containsKey`.

Suppose `flowScope.form` is a `java.util.Map`:

```xml
<decision-state id="checkEmailInput">
    <if test="flowScope.form != null and flowScope.form.containsKey('email')"
        then="emailWasSubmitted"
        else="emailWasOmitted" />
</decision-state>
```

The first condition ensures the map exists. The second checks only whether the `email` key was submitted/stored. If the key is present with a `null` value, the expression still chooses `emailWasSubmitted`; that state can inspect the value separately.

You can read the value by key:

```xml
<evaluate expression="flowScope.form['email']"
          result="flowScope.emailInput" />
```

Checking only `flowScope.form['email'] != null` cannot separate a missing key from a key holding `null`. When that distinction matters, check `containsKey` first. For ordinary objects, accessing a nonexistent property can trigger an expression evaluation error; `Map.containsKey` is not a mechanism for masking misspelled property names on a JavaBean.

## 3. Using Guards to Avoid Null Dereferences

A common mistake is accessing nested properties before parent objects are created:

```text
flowScope.booking.customer.email
```

If `booking` or `customer` is `null`, the expression can throw an error when accessing the next property. First check each required object using short-circuiting conditions:

```xml
<decision-state id="checkBooking">
    <if test="flowScope.booking != null and flowScope.booking.customer != null"
        then="showCustomer"
        else="collectBooking" />
</decision-state>
```

The `and` operator evaluates the right-hand side only when the left-hand side is true. Thus, when `booking` is `null`, `booking.customer` is never evaluated. Guards explicitly state the preconditions for the next state to use the data.

SpEL also supports the safe navigation operator `?.` in compatible versions:

```xml
<evaluate expression="flowScope.booking?.customer?.email"
          result="flowScope.customerEmail" />
```

If `booking` or `customer` is `null`, the safe chain returns `null` rather than dereferencing a null object. Place `?.` at every segment that can be `null`. For example, `booking?.customer.email` can still fail if `customer` is `null`, because `.email` afterward is unguarded. Safe navigation only handles null receivers; it does not fix misspelled property names, missing methods, or exceptions thrown inside called methods.

For branching conditions, explicit guards are often easier to read than cramming everything into one long expression. When there are many optional nesting levels, split into small decision states or call a dedicated validator bean to keep logic testable.

## 4. Providing Intentional Default Values

When a value is genuinely optional, you can use SpEL's Elvis operator `?:` to provide a default if the left-hand expression is `null`:

```xml
<evaluate expression="flowScope.booking?.customer?.email ?: 'No email provided'"
          result="flowScope.emailLabel" />
```

In this example, the email is used if present; if the access chain yields `null`, the default label is assigned. Defaults suit display labels, optional filters, or parameters with explicit fallback rules.

Elvis does not replace validation. An empty string is still a non-null value; if empty or whitespace-only strings should count as missing, check separately:

```xml
<decision-state id="checkEmailValue">
    <if test="flowScope.emailInput != null and !flowScope.emailInput.trim().isEmpty()"
        then="validateEmail"
        else="emailOptionalOrMissing" />
</decision-state>
```

This condition assumes `emailInput` is a string. If the data type is uncertain, convert and type-check at the binding/service layer before calling `trim()`. Never use defaults like `0`, `false`, or an empty string to mask a missing required value; doing so can let the flow proceed with wrong yet seemingly valid data.

You can use the ternary operator when picking between two values:

```xml
<evaluate expression="flowScope.booking != null ? flowScope.booking.id : null"
          result="flowScope.bookingId" />
```

If a condition or expression grows complex, extract it into a result variable or dedicated bean. Flow expressions should describe routing decisions and data transfers, not encapsulate full business rules.

## 5. Distinguishing Binding, Validation, and Expression Errors

Three error groups have different origins and handling:

| Group | Occurs When | Resolution |
| --- | --- | --- |
| Binding/conversion error | Request provides data that cannot convert to the model property's type. | Show field error, stay on the view state so user can fix it. |
| Validation error | Data bound cleanly yet violates input or business rules. | Add message to `MessageContext`, return to form or transition to an explanatory state. |
| Expression evaluation error | Expression fails to parse or execute at runtime. | Fix config/expression; for anticipated runtime failures, catch at an appropriate boundary with a safe branch. |

For example, a user entering `abc` into a `LocalDate` field can trigger a conversion error before the flow invokes the validator. A date `2026-02-31` may fail conversion or become a binding error depending on the converter. A syntactically valid date outside the booking window is a business validation error. Meanwhile, an expression accessing `flowScope.booking.customer.emial` with a typo is an expression evaluation error, not a user form input error.

Never catch all errors and display them as "Invalid data." Users can only fix input errors; configuration or programming mistakes must be logged and handled as system errors.

## 6. Recognizing Parse Errors vs. Evaluation Errors

Expressions can fail at two stages:

**Parse errors** occur when the parser cannot understand the syntax—for instance, missing quotes, unbalanced parentheses, or operators unsupported by the parser version. Errors usually surface when loading the flow or parsing the expression for the first time. Inspect the flow XML, quotation marks inside XML attributes, and Spring EL version.

**Evaluation errors** occur when syntax is valid, yet runtime objects or data fail to satisfy the expression. Common causes include:

- Null receiver at a property access or method call segment.
- Missing property or method on the actual runtime object type.
- Referenced bean is unregistered or misspelled.
- Invoked method throws an exception.
- Return value cannot convert to the target type of `result` or a model property.
- Scope data is no longer present when the expression evaluates.

Example action invoking a service:

```xml
<action-state id="loadBooking">
    <evaluate expression="bookingService.findById(flowScope.bookingId)"
              result="flowScope.booking" />
    <transition to="checkBookingResult" />
</action-state>
```

The expression can be syntactically valid yet still fail if `bookingService` is missing from the Spring context, `bookingId` has the wrong type, or the method throws an exception. If the service returns `null` when no record is found, that is a data outcome to branch on; it is not automatically an expression evaluation error.

## 7. Turning Business Outcomes into Clear Branches

Anticipated outcomes such as "not found", "expired", or "ineligible" should be modeled as business states. Avoid throwing exceptions for every non-success outcome.

A service facade can return explicit outcomes:

```java
public class BookingLookupService {

    public BookingLookupResult find(String bookingId) {
        if (bookingId == null || bookingId.trim().isEmpty()) {
            return BookingLookupResult.missingId();
        }

        return repository.findById(bookingId)
                .map(BookingLookupResult::found)
                .orElseGet(BookingLookupResult::notFound);
    }
}
```

`BookingLookupResult` is an application-defined result type that can hold a `status` and the record when found. Flow XML saves the result and branches:

```xml
<action-state id="lookupBooking">
    <evaluate expression="bookingLookupService.find(flowScope.bookingId)"
              result="flowScope.lookupResult" />
    <transition to="decideLookup" />
</action-state>

<decision-state id="decideLookup">
    <if test="flowScope.lookupResult.status == 'FOUND'"
        then="reviewBooking"
        else="bookingNotFound" />
</decision-state>
```

The Java snippet assumes `repository` is injected and `BookingLookupResult` exposes the factory methods. If the system has additional statuses like `EXPIRED` or `FORBIDDEN`, model separate branches whenever users need distinct behavior. For infrastructure errors like an unreachable database, the service should throw an appropriate exception or return a technical error result per application convention; never disguise infrastructure errors as `NOT_FOUND`.

## 8. Handling Exceptions at the Right Boundary

A helpful guideline is classifying exceptions by predictability:

- Anticipated business outcomes should become named results or events so the flow transitions cleanly.
- Input mistakes should become validation/binding messages attached to the form.
- Transient technical errors can be handled at the service/action boundary to permit retries or route to an informational state.
- Unexpected programming or configuration bugs must be logged and routed to a general error handler.

If an external call can fail transiently, create a dedicated facade to classify errors. For instance, the facade can return `SUCCESS`, `RETRYABLE_FAILURE`, or `REJECTED`; the flow uses a `decision-state` to move to completion, retry, or rejection explanation. Never let a long SpEL expression catch and interpret multiple exception types.

Spring Web Flow provides flow-execution exception handling via `FlowExecutionExceptionHandler` and application-appropriate exception handler configuration. Handlers should log flow ID, current state, execution/correlation ID, and technical cause, then safely terminate or display an error page. Avoid logging personal data, tokens, or full form payloads. Never catch `Throwable` or swallow exceptions and pretend the operation succeeded.

For runtime errors recoverable directly inside an action, catch the specific exception type in the service facade and return a domain result. This lets the flow handle expected situations with normal transitions. Global exception handlers fit errors unrecoverable within a single state or requiring flow-wide policy.

## 9. Keeping Expressions Short and Easy to Diagnose

Expressions in XML usually live inside attributes, so adhere to both SpEL syntax and XML escaping rules. Use `and` and `or` inside expressions to avoid writing `&&` or `||` and escaping them as `&amp;&amp;` or `||` in XML.

Example of a long, hard-to-read expression:

```xml
<evaluate expression="flowScope.booking != null and flowScope.booking.customer != null and flowScope.booking.customer.email != null and !flowScope.booking.customer.email.trim().isEmpty() ? flowScope.booking.customer.email.trim() : 'Not provided'"
          result="flowScope.emailLabel" />
```

You can split conditions and values:

```xml
<decision-state id="checkCustomerEmail">
    <if test="flowScope.booking != null and flowScope.booking.customer != null"
        then="checkEmailValue"
        else="emailUnavailable" />
</decision-state>

<decision-state id="checkEmailValue">
    <if test="flowScope.booking.customer.email != null and !flowScope.booking.customer.email.trim().isEmpty()"
        then="emailAvailable"
        else="emailUnavailable" />
</decision-state>
```

In `checkEmailValue`, the flow already confirmed `booking` and `customer` exist in the prior branch. If data structures can mutate between states or across multiple update points, re-verify conditions or consolidate reading into a dedicated bean. State names like `checkCustomerEmail`, `emailAvailable`, and `emailUnavailable` make logs and tests much easier to read.

Move non-trivial logic into a Java bean when it needs multiple steps, accesses several services, classifies errors, or warrants standalone unit tests. Flow XML should show navigation paths; Java beans hold data-processing rules.

## 10. Testing Missing Values, Nulls, and Errors

Build test datasets per state rather than testing only a single happy path:

| Data | Expected Outcome |
| --- | --- |
| Key `email` absent from map | Flow recognizes omitted input and routes to the optional/required branch. |
| Key `email` present with `null` value | Flow recognizes key exists with null value if business rules distinguish it. |
| `email = ""` or whitespace-only | Flow treats as blank or follows defined normalization rules. |
| Malformed email | Validator reports field error; user returns to form. |
| `booking` is null | Guard or safe navigation prevents dereference; flow routes to initialization/recovery branch. |
| Misspelled property name | Test catches configuration/expression error instead of hiding behind defaults. |
| Service bean throws exception | Exception is classified and handled per error policy. |
| Service returns not found | Flow routes to business state `notFound`, not treated as a parser error. |

In flow execution tests, start the flow with mock data, send events via `MockExternalContext`, and verify the current state and scope data after transitions. Test null, missing, and empty branches individually to ensure they do not accidentally fall into the same branch when business logic distinguishes them.

For binding, submit an unconvertible value for a typed model field and confirm the view displays a field error. For runtime expressions, mock services to return `null` or throw exceptions, then verify the flow handler or error state. A test with a misspelled property name helps catch config errors early; never test only the success path.

## 11. Checklist Before Adding Expressions to a Flow

- Have you checked whether the property can be missing, `null`, empty, or invalid?
- When using a `Map`, do you need `containsKey` to distinguish an absent key from a `null` value?
- Have you guarded nullable receivers before accessing nested properties?
- Are `?.` and `?:` supported by your active parser and Spring EL version?
- Does the default value fit business rules rather than masking missing required data?
- Are binding, validation, and expression evaluation errors handled separately?
- Are anticipated business outcomes mapped to clear states/events?
- Do technical exceptions log sufficient context while rendering safely to users?
- Do tests cover missing, `null`, empty, invalid, service exceptions, and broken expressions?

Following these steps ensures Spring Web Flow expressions clearly describe how data is read and decisions are made. Missing values follow business rules, nulls avoid unexpected dereferences, and runtime errors are diagnosed and routed to proper recovery mechanisms.
