# Check Order, Fail-Fast, and Accumulating Multiple Errors

A contract specifies the conditions that data or an operation must satisfy. Validation is the process of checking those conditions before the system accepts data, performs an action, or publishes results. When multiple conditions exist, the question is not only what to check, but also **in what order to check, when to stop, and when to return multiple errors at once**.

Stopping at the very first error saves some work and avoids continuing to process invalid data. However, users may have to fix errors one by one across multiple submissions. Running every check unconditionally may waste resources, make unnecessary external service calls, or produce cascading errors from data that does not yet meet prerequisites. A practical design often combines both approaches: accumulating independent errors within a layer, and stopping before the next layer if the data fails prerequisite conditions.

This is also an example of declarative thinking. We describe the contract and the conditions to satisfy; the validation layer determines which checks apply, how results are aggregated, and whether data qualifies to proceed.

## 1. Validation in Data Contracts

A data contract describes what is accepted at the boundary between two components. Contracts can apply to:

- Requests sent to an API.
- Data read from configuration files.
- Records imported from CSV or spreadsheets.
- Messages received from a queue.
- Responses returned from a dependent service.
- Objects passed between layers in an application.

For example, an account registration request might specify these conditions:

- Email must be provided and match a supported format.
- Password must meet the length policy.
- Confirmation password must match.
- Age must fall within the allowed range.
- The user must accept the terms.
- The email must not already be used by another account.

These conditions are not all of the same kind. Some only need to inspect local data; some compare multiple fields; some require querying a database. Check order should reflect their dependencies and costs.

### 1.1. Design by Contract

Design by Contract describes the behavior of an operation via three groups of conditions:

- **Precondition:** what must be true before the operation is called.
- **Postcondition:** what must be true after the operation completes successfully.
- **Invariant:** what must always remain true for an object or state throughout its defined lifecycle.

Example of a withdrawal operation:

- Precondition: the account exists, the caller has permission to act, and the amount is greater than 0.
- Postcondition: if the transaction succeeds, the new balance equals the old balance minus the withdrawn amount and the transaction is recorded.
- Invariant: the balance is non-negative if the product does not allow overdrafts.

Validation typically checks preconditions and input invariants. The system must also ensure postconditions after execution. Checking the request before processing is not enough to prove the operation completed properly.

## 2. Why Does Check Order Matter?

Suppose a request contains 20 fields, format checks, cross-field checks, and three calls to external services. If `email` is missing, calling an external service to check email status is pointless. If JSON fails to parse, type and business checks relying on an unconstructed object cannot be trusted.

A sound order helps:

- Avoid running checks that depend on already invalid data.
- Reduce unnecessary database queries and network calls.
- Prevent cascading errors or misleading root-cause messages.
- Keep validation outcomes predictable.
- Improve the error-fixing experience.
- Place security checks at the proper boundaries.

A useful principle is **check foundational conditions first, dependent conditions later**. Among independent checks in the same layer, multiple errors can be accumulated so the user can address them together.

## 3. Common Validation Layers

There is no single mandatory pipeline for every application, but validation can be divided into the following layers:

| Layer | Purpose | Example |
|---|---|---|
| 1. Input parsing | Determine whether data can be read and decoded | Valid JSON, proper encoding |
| 2. Structure and schema | Check required fields, types, and structure | `email` field is a string, `items` is an array |
| 3. Per-field | Check independent values | Email syntax valid, age within range |
| 4. Cross-field | Check relationships across multiple values | Password and confirmation match |
| 5. Business rules | Check domain rules | Order can be placed in current state |
| 6. External state | Cross-check data or permissions with other systems | Email not yet registered, credit limit sufficient |
| 7. Storage constraints | Ensure invariants at the data-write boundary | Unique constraint, foreign key; transactions protect atomicity of changes |

### 3.1. Parsing and Schema

If a request sends invalid JSON:

~~~json
{
  "email": "a@example.test",
  "age":
}
~~~

the parser cannot construct a complete request object. This is an input-parsing error. The system usually must stop the pipeline here and return a syntax or structural error, because later steps do not have reliable data to work with.

If the JSON is valid but `age` is a string when the schema expects an integer, that is a type or schema error. Depending on the parser and framework, this error may occur during deserialization or in the schema validation step.

### 3.2. Per-Field Checks

Per-field checks do not need other fields' values:

- Email must not be empty.
- Age must be an integer within the allowed range.
- Postal code must match the format of a supported market.
- Quantity must be greater than 0.

These independent checks can usually run together in a single pass and accumulate errors.

### 3.3. Cross-Field Checks

Cross-field validation requires multiple values:

- End date must be after start date.
- Confirmation password must match password.
- If TLS is enabled, a certificate must be present.
- Sum of line items must match order total under rounding rules.

Run these only after the involved input fields have been parsed and have appropriate types. If the start date is invalid, comparing the end date against the start date can create an extra noisy error.

### 3.4. Business and External Checks

Some conditions require business context or data outside the request:

- Does the account have permission to order in this region?
- Is the product still allowed for sale?
- Is the discount code still valid?
- Has the email already been registered?
- Is the credit limit sufficient?

These checks can be time-consuming, require network access, or depend on mutable state. Run them after the necessary local conditions are valid.

## 4. Representing Order and Dependencies

The pipeline can be visualized as a dependency graph:

~~~text
Parse request
     |
     v
Validate schema
     |
     v
Validate individual fields
     |
     v
Validate cross-field rules
     |
     v
Validate business rules
     |
     v
Check external state
     |
     v
Execute operation / persist data
~~~

This is a general ordering. In practice, some checks are independent and can run in parallel; some security checks must run before revealing information about resources.

A check should explicitly declare or convey:

- Input data it requires.
- Prerequisite checks.
- Estimated cost or type of resources used.
- Whether it has side effects or is read-only.
- Which checks it can run alongside in parallel.
- Severity of the error if the condition fails.

When dependencies are explicit, ordering checks is much easier than calling a scattered sequence of validation functions without a contract.

## 5. Early Stopping (Fail-Fast)

Fail-fast is a strategy that stops processing immediately upon encountering an error that makes subsequent steps meaningless or unsafe.

Example:

~~~java
if (request == null) {
    throw new IllegalArgumentException("Request must not be null");
}

if (request.email() == null || request.email().isBlank()) {
    throw new IllegalArgumentException("Email is required");
}

if (!isValidEmail(request.email())) {
    throw new IllegalArgumentException("Email is invalid");
}

if (!accountService.canRegister(request.email())) {
    throw new RegistrationException("Cannot register this email");
}

accountService.register(request);
~~~

The code illustrates stopping condition by condition. When `email` is missing, the program does not proceed to check format or call `accountService`.

### 5.1. When Fail-Fast Fits

- Data cannot be parsed or converted into required types.
- A mandatory precondition is not met.
- Subsequent actions are expensive and depend on the earlier result.
- Continuing could cause side effects or leave inconsistent state.
- The system needs to return the first error to halt an automated pipeline.
- A security check fails and no further information may be disclosed.

### 5.2. Advantages and Limitations

Advantages:

- Easy-to-understand control flow.
- Reduces work after an error.
- Avoids unnecessary service calls.
- Fits sequential or risky operations.

Limitations:

- Users may have to resubmit multiple times to fix errors one by one.
- Independent errors remain hidden until the next run.
- If the first error is not the most important one, the returned information may be less helpful.
- Long `if`/`throw` chains can scatter validation rules.

Fail-fast does not mean always returning only one error. You can stop between layers while accumulating all independent errors within a layer before deciding whether to proceed.

## 6. Accumulating Multiple Errors (Collect-All)

Collect-all is a strategy that continues checking independent conditions after finding an error and returns a list of errors in one pass.

For example, a registration form has email, password, age, and terms. If both email syntax is wrong and age is out of range, the user can fix both immediately without submitting the form multiple times.

~~~text
Input
  |
  +--> Email validation ------> EMAIL_INVALID
  |
  +--> Password validation ---> PASSWORD_TOO_SHORT
  |
  +--> Age validation ---------> AGE_OUT_OF_RANGE
  |
  +--> Consent validation -----> CONSENT_REQUIRED
                 |
                 v
          Aggregate errors
                 |
                 v
          Return one response
~~~

### 6.1. When Collect-All Fits

- Forms with multiple independent fields.
- Checking configuration files with many keys.
- Bulk imports requiring row-by-row error reporting.
- Checking schemas or data before publishing.
- CLI tools needing to report multiple errors in one run.
- Users needing an actionable checklist of fixes.

### 6.2. Advantages and Limitations

Advantages:

- Reduces submit/fix round trips.
- Gives users a fuller picture.
- Fits validation reports and authoring tools.
- Allows grouping errors by field, row, or rule.

Limitations:

- Can consume more CPU, queries, or network calls.
- An initial error can cause multiple secondary errors.
- Results can be confusing if not grouped and prioritized.
- Some errors are unsafe to disclose to the caller.
- Excessively long error lists can bloat responses and complicate handling.

Collect-all should apply to independent, meaningful checks. Do not run every possible check at all costs.

## 7. Combining Both Strategies with Stage Barriers

An often effective design is **accumulating errors within each layer, but stopping before the next layer if the current layer fails**. This can be called a stage barrier.

Example:

1. Parse the request. If parsing fails, stop.
2. Check all independent fields. Collect errors from this layer.
3. If there are blocking errors, return the list and stop.
4. Check relationships among already valid fields.
5. If there are errors, return the list and stop.
6. Invoke required business or external checks.
7. Execute the action only when all mandatory conditions pass.

~~~text
Parse
  |
  +-- error --> Stop and return parse error
  |
  v
Independent field checks
  |
  +-- has errors --> Return all field errors
  |
  v
Cross-field checks
  |
  +-- has errors --> Return all cross-field errors
  |
  v
Business / external checks
  |
  +-- has errors --> Return business error
  |
  v
Execute operation
~~~

This balances user experience with processing cost. It also clarifies that an error may block a later layer from running without necessarily blocking every check inside the same layer.

## 8. Example: Registration Form Validation

Suppose a request:

~~~json
{
  "email": "not-an-email",
  "password": "123",
  "confirmPassword": "456",
  "age": 14,
  "acceptedTerms": false
}
~~~

Rules:

- Email is required and must have valid syntax.
- Password must have at least 12 characters.
- Confirmation password must match.
- Minimum age is 18.
- Terms must be accepted.
- Email must not already be used by another account.

We can split into:

**Independent-fields layer**

- Is email present and syntactically valid?
- Does password meet length?
- Is age valid?
- Are terms accepted?

**Cross-field layer**

- Do password and confirmation match? Check only if both values are present and password meets basic requirements.

**External layer**

- Is the email already in use? Query only after email has a valid format and the request passes prerequisite checks.

The response accumulating field errors can be:

~~~json
{
  "errors": [
    {
      "path": "email",
      "code": "EMAIL_INVALID",
      "message": "Email format is invalid."
    },
    {
      "path": "password",
      "code": "PASSWORD_TOO_SHORT",
      "message": "Password must be at least 12 characters."
    },
    {
      "path": "age",
      "code": "AGE_BELOW_MINIMUM",
      "message": "You must be at least 18 years old."
    },
    {
      "path": "acceptedTerms",
      "code": "TERMS_REQUIRED",
      "message": "You must accept the terms."
    }
  ]
}
~~~

The example omits the password-mismatch error at the cross-field layer because the primary password already failed the length check. That is a choice to avoid secondary errors. Another product might decide to report both errors if users benefit from that information; the rule must be consistent and tested.

## 9. Structured Error Model

Do not return only an unstructured free-text string. A validation error can include:

| Field | Purpose |
|---|---|
| path | Location of the offending field or object |
| code | Stable machine-readable error code |
| message | Human-readable description |
| severity | Level such as `error` or `warning` |
| source | Layer or rule that detected the error |
| rejected value | Rejected value, used only when safe |

Example:

~~~json
{
  "path": "database.pool.maximumSize",
  "code": "POOL_SIZE_OUT_OF_RANGE",
  "message": "Maximum connections must be within the allowed range.",
  "severity": "ERROR",
  "source": "CROSS_FIELD"
}
~~~

### 9.1. Stable Error Codes, Mutable Messages

Clients can rely on `code` to highlight the right field, classify errors, or pick the next action. `message` can be localized or reworded without breaking integrations.

Do not force clients to parse `message` text to determine error types.

### 9.2. Error Paths

For nested objects, `path` should pinpoint the location:

~~~text
items[2].quantity
users[4].email
database.pool.maximumSize
~~~

Clear paths help UIs highlight the right input or import tools point to the exact line and column.

### 9.3. Do Not Expose Sensitive Data

Do not put passwords, tokens, private keys, or full payloads into errors. Even `rejected value` can contain sensitive data. Store values only if necessary, safe, and appropriately bounded or masked.

## 10. Java Implementation Example

The following example uses Java 16+ records to hold request data and errors. The idea can be adapted to regular classes if the project uses an older Java version.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

record RegistrationInput(
    String email,
    String password,
    String confirmPassword,
    Integer age,
    Boolean acceptedTerms
) {}

record ValidationError(
    String path,
    String code,
    String message
) {}

class RegistrationValidator {
    private static final Pattern EMAIL_PATTERN =
        Pattern.compile("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$");

    List<ValidationError> validateLocal(RegistrationInput input) {
        List<ValidationError> errors = new ArrayList<>();

        if (input == null) {
            errors.add(new ValidationError(
                "$", "REQUEST_REQUIRED", "Request is required."
            ));
            return List.copyOf(errors);
        }

        if (input.email() == null || input.email().isBlank()) {
            errors.add(new ValidationError(
                "email", "EMAIL_REQUIRED", "Email is required."
            ));
        } else if (!EMAIL_PATTERN.matcher(input.email()).matches()) {
            errors.add(new ValidationError(
                "email", "EMAIL_INVALID", "Email is invalid."
            ));
        }

        if (input.password() == null || input.password().isBlank()) {
            errors.add(new ValidationError(
                "password", "PASSWORD_REQUIRED",
                "Password is required."
            ));
        } else if (input.password().length() < 12) {
            errors.add(new ValidationError(
                "password", "PASSWORD_TOO_SHORT",
                "Password must be at least 12 characters."
            ));
        }

        if (input.age() == null) {
            errors.add(new ValidationError(
                "age", "AGE_REQUIRED", "Age is required."
            ));
        } else if (input.age() < 18 || input.age() > 120) {
            errors.add(new ValidationError(
                "age", "AGE_OUT_OF_RANGE",
                "Age must be between 18 and 120."
            ));
        }

        if (!Boolean.TRUE.equals(input.acceptedTerms())) {
            errors.add(new ValidationError(
                "acceptedTerms", "TERMS_REQUIRED",
                "You must accept the terms."
            ));
        }

        return List.copyOf(errors);
    }

    List<ValidationError> validateRelationships(
        RegistrationInput input
    ) {
        List<ValidationError> errors = new ArrayList<>();
        boolean passwordUsable =
            input.password() != null && input.password().length() >= 12;
        boolean confirmationPresent =
            input.confirmPassword() != null
                && !input.confirmPassword().isBlank();

        if (passwordUsable && !confirmationPresent) {
            errors.add(new ValidationError(
                "confirmPassword", "CONFIRM_PASSWORD_REQUIRED",
                "Please re-enter your password."
            ));
        } else if (passwordUsable
                && !Objects.equals(
                    input.password(), input.confirmPassword()
                )) {
            errors.add(new ValidationError(
                "confirmPassword", "PASSWORD_MISMATCH",
                "Confirmation password does not match."
            ));
        }

        return List.copyOf(errors);
    }
}
~~~

Here, `validateLocal` checks independent fields and returns all errors from that layer. `validateRelationships` is called after the local layer passes; it only compares passwords when the password meets basic requirements and confirmation has a value. If the password qualifies but confirmation is missing, it returns a distinct required error. Separating methods clarifies which layer owns which rules.

An orchestrating service can apply stage barriers:

~~~java
List<ValidationError> errors = validator.validateLocal(input);
if (!errors.isEmpty()) {
    return errors;
}

errors = validator.validateRelationships(input);
if (!errors.isEmpty()) {
    return errors;
}

// Only call repositories or external services after local layers pass.
if (accountRepository.existsByEmail(normalizeEmail(input.email()))) {
    return List.of(new ValidationError(
        "email", "EMAIL_ALREADY_USED",
        "Email cannot be used for registration."
    ));
}

accountService.register(input);
return List.of();
~~~

The orchestration snippet is illustrative code; return types and dependencies must be defined in the application. What matters is the order: local checks first, cross-field checks next, external state queries afterward, and only then performing account creation.

### 10.1. Note on the Email Example

The regular expression above is only a simple syntax check to illustrate the pipeline. It does not prove an email address exists, receives mail, or complies with every case in email standards. If business logic needs to verify address ownership, use a workflow that sends a verification link or code.

## 11. Fail-Fast and Collect-All at the Expression Level

Programming languages also have short-circuit evaluation. For example, in Java:

~~~java
if (request != null
        && request.email() != null
        && isValidEmail(request.email())) {
    // Can continue processing email.
}
~~~

The `&&` operator does not evaluate the right-hand side if the left-hand side is `false`. This fits when the later check depends on the earlier result or would throw an error if data is `null`.

Conversely, if you write:

~~~java
boolean valid = checkEmail(input)
    & checkAge(input)
    & checkConsent(input);
~~~

the Boolean `&` operator evaluates both sides; it does not short-circuit like `&&`. However, do not rely on this trick to accumulate errors if functions only return Booleans without supplying structured error details.

A collect-all validator should call each independent validator and append error lists:

~~~java
List<ValidationError> errors = new ArrayList<>();
errors.addAll(validateEmail(input));
errors.addAll(validateAge(input));
errors.addAll(validateConsent(input));
~~~

This states intent clearly rather than relying on side effects or Boolean operators.

## 12. Independent Checks vs. Dependent Checks

Before parallelizing or accumulating errors, classify checks:

**Independent:** one check's outcome does not need another check's outcome. For example, checking whether email is empty and whether age is within range.

**Dependent:** needs earlier data or results. For example, comparing end date against start date, only once both parsed cleanly.

**Side-effecting or state-mutating:** e.g., booking a slot, reserving inventory, or deducting credit limits. This is no longer pure validation and requires transaction handling, idempotency, or compensation mechanisms.

A good validator should be as pure as possible:

- Same input produces same output.
- Does not write data.
- Does not send emails or create transactions.
- Does not mutate shared state.
- Can run repeatedly for testing.

Externally dependent checks should be cleanly separated from structural and local value checks.

## 13. Ordering by Cost and Failure-Detection Likelihood

Within the same layer, if checks are independent, order can be optimized by cost and failure-detection value.

Example:

| Check | Relative Cost | Should Run |
|---|---|---|
| Null/empty check | Very low | Early |
| Number parsing and bounds check | Low | Early |
| Regex or local format | Low to medium | Before network checks |
| Cross-field check | Low to medium | After parsing involved fields |
| Database query | Higher | After local checks |
| External service call | High and potentially unstable | Only when truly needed |

If the goal is fail-fast, prioritize cheap checks with high likelihood of catching errors. However, do not order purely by cost when dependencies or security requirements apply.

With collect-all, independent checks can run within one layer. If running in parallel, aggregate results in a deterministic order so responses do not vary randomly across runs.

## 14. Security Checks and Avoiding Information Leakage

Validation order can affect what callers infer from responses.

For example, an account-lookup API should not return overly detailed messages to unauthenticated callers, as that could help probe whether an email or username exists.

A workflow might need:

1. Check that the request is structurally sound enough to process.
2. Authenticate identity.
3. Check authorization for the operation or resource.
4. Only then return detailed info the caller is permitted to see.

In some public APIs, returning format errors before authentication is acceptable; in others, security policy may require uniform responses. There is no single ordering suitable for every system.

In addition:

- Do not return secrets or tokens in `rejected value`.
- Do not reveal whether an account exists if anti-enumeration policy requires hiding it.
- Cap request size before deep parsing to reduce resource-exhaustion risk.
- Cap the number of errors returned for large payloads.
- Do not use validation messages as a channel to leak stack traces or internal details.

## 15. External Checks Do Not Replace Final Constraints

Suppose an application checks that an email does not exist yet:

1. Request A queries the database and sees the email is unused.
2. Request B also queries and sees the email is unused.
3. Both attempt to create the account.

Relying only on the pre-read validation step allows both requests to pass. This is a race condition.

A unique constraint in the database is the final mechanism guaranteeing no two records share an email. Pre-query validation only improves messages; it does not replace constraints at the storage layer.

Similarly:

- Checking stock beforehand does not guarantee items remain available when deducting stock.
- Checking credit limit beforehand does not guarantee another transaction has not used the limit.
- Checking order status beforehand does not replace conditional updates or transactions.

When data can change concurrently, use transactions, locking, compare-and-set, or appropriate constraints. After write operations, still handle conflicts that may arise.

## 16. Accumulating Errors in Bulk Imports

For files with thousands of rows, stopping at the first error is rarely helpful. Users need to know which rows failed so they can fix many rows in one pass.

Example:

~~~text
row 2: invalid email
row 5: age out of range
row 8: missing customer ID
row 8: end date before start date
~~~

You can process row by row:

- Parse the file and identify line/column positions.
- Validate each field in the row independently.
- Validate cross-field rules if involved data is valid.
- Accumulate errors for the row.
- Move to the next row if there is no structural error causing the parser to lose synchronization.
- Cap error counts and report size.

Not every parse error allows continuing. If delimiters or encoding are corrupted so row/column boundaries cannot be determined, stop or apply a recovery strategy with explicit rules.

### 16.1. Capping Error Counts

For huge files, returning millions of errors can exhaust memory or create oversized responses. You can:

- Cap at a maximum of N errors.
- Report total rows checked.
- Report valid and invalid row counts.
- Write detailed errors into a paginated result file.
- Include a `truncated` flag when the report limit is reached.

Capping the report does not necessarily mean stopping checking. The system must state clearly whether it stopped collecting errors or checked everything while returning only part of the results.

## 17. Warnings, Errors, and Severity Levels

Not every suboptimal condition must block an operation.

- **Error:** mandatory contract violation; cannot proceed.
- **Warning:** can proceed, though operators should review.
- **Info:** supplementary information, indicating no violation.

Configuration file example:

- Port outside valid range: error.
- Valid timeout that exceeds recommendations: warning.
- An optional key using a default value: info.

Policy must specify whether warnings fail a pipeline. Some CI systems allow thresholds that promote warnings to errors when needed.

## 18. Validation Results and Operation Status

Distinguish between:

- Validation failed: data does not satisfy the contract.
- Validation succeeded: data passed the executed checks.
- Operation failed after validation: e.g., database lost connection or transaction conflicted.
- Operation succeeded: postconditions are guaranteed per the contract.

Validation success does not guarantee operation success. External state can change after checking, networks can fail, or a storage-layer constraint can reject the write.

Therefore, APIs should distinguish input errors from state conflicts, permission errors, and infrastructure failures. This helps clients know whether to fix the request, retry, or ask the user to take another action.

## 19. Testing Ordering and Stopping Policies

Do not test only each individual validator. Test orchestration as well.

### 19.1. Testing Error Accumulation

Make multiple independent fields invalid simultaneously. Verify all expected errors appear, each with the right path and code.

### 19.2. Testing Stage Barriers

Introduce an error in the field layer. Verify cross-field validators and repositories are not called. This confirms the system truly stops at the designed boundary.

### 19.3. Testing Dependencies

Provide an unparseable start date. Verify the end-date comparison does not produce spurious extra errors.

### 19.4. Testing Ordering

Use mocks or spies to verify:

- Parser runs before validators.
- Local validators run before external queries.
- No write calls occur when validation fails.
- Parallel checks do not alter error return order when the contract requires deterministic ordering.

### 19.5. Testing Concurrency

Send two concurrent requests competing for one unique resource. Verify constraints or transactions at the write boundary ensure only one operation succeeds per the rules.

### 19.6. Testing Limits and Security

Test very large payloads, excessive errors, invalid secrets, unauthorized callers, and data with special characters. Verify the system does not leak information or consume resources beyond limits.

## 20. Common Design Mistakes

**Stopping immediately on every minor error.** Users must fix fields one by one across multiple submissions even when errors are completely independent.

**Always running every validator.** The system queries databases or external services even when input data is unusable.

**Running cross-field checks when data is not yet valid.** This produces confusing secondary errors.

**Lumping all errors into one string.** Clients cannot highlight exact fields or handle errors by code.

**Checking uniqueness only before writing.** Concurrent requests can still create duplicate data if the database lacks a constraint.

**Putting side effects into validators.** Re-running validation may send emails, reserve slots, or mutate data multiple times.

**Returning unfiltered rejected values.** Responses or logs can leak passwords and tokens.

**Not capping error counts.** A large file or malicious payload can generate an oversized response.

**Depending on random execution order.** When running in parallel, error lists may vary across runs and complicate testing.

**Equating validation pass with operation success.** State can change after checking; errors must be handled where the transaction executes.

## 21. Validation Design Process

A practical process can follow these steps:

1. Define input, output, precondition, postcondition, and invariant contracts.
2. Partition rules into parse, schema, per-field, cross-field, business, and external state.
3. Document data dependencies and prerequisite order for each validator.
4. Classify checks as independent, dependent, expensive, or side-effecting.
5. Choose fail-fast, collect-all, or stage barriers for each layer.
6. Define the error structure with path, code, message, and severity.
7. Specify error count limits, sorting order, and sensitive-data masking.
8. Place security checks at proper boundaries, avoiding information leakage.
9. Use transactions and write-boundary constraints for concurrent invariants.
10. Test individual validators, orchestration order, and error behavior.

## 22. Conclusion

Validation order should reflect dependencies among conditions, execution cost, and security requirements. Fail-fast fits when data cannot continue being processed or further actions are unsafe. Collect-all is useful when multiple independent rules can be checked together and users need to fix multiple errors in one pass.

Stage barriers combine both approaches: accumulating errors within each layer while stopping before the next layer when prerequisites are unmet. Validation results should have a stable structure, avoid exposing sensitive data, and clearly separate input errors from execution errors. For concurrently mutable data, pre-checks do not replace transactions or constraints at the write boundary. When contracts, ordering, and stopping policies are clearly described, systems become easier to test, easier to explain, and more reliable.
