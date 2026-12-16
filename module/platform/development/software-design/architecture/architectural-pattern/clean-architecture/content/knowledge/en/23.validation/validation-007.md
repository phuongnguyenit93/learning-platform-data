# Representing Multiple Input Errors and Deciding When to Fail Fast for Usability

## 1. Choosing error-reporting strategies by context

A learner creates a study plan with a weekly target, start date, end date, and note. If the target is not a number, both dates are malformed, and the note is too long, the API could stop at the first error. The user would fix one field, resubmit, and only then see the next error. For forms with multiple independent fields, this creates unnecessary round trips.

Conversely, trying to collect every possible error in every situation is also wrong. Malformed JSON, an unauthenticated caller, missing access permissions, or a failed prerequisite step can make subsequent checks meaningless, waste resources, or leak data.

Three common strategies:

- **Fail fast:** stop at the first meaningful error when continuing is impossible or undesirable.
- **Collect errors:** gather multiple independent errors so the user can fix them in one pass.
- **Hybrid:** split the flow into stages; collect errors within a safe stage, but stop before a dependent stage if prerequisites fail.

**Principle:** Collect errors when checks are independent, cheap, and safe. Stop when the next step requires a valid result from the previous step, when continuing is unsafe, or when further errors add no value for the user.

## 2. Decision matrix

| Context | Strategy | Reason |
| --- | --- | --- |
| Form with multiple independent fields | Collect errors | Users fix multiple fields at once |
| Multi-row import | Bounded collection | Report per-row errors without unbounded responses |
| Unparseable JSON | Fail fast | No reliable structure to inspect further |
| Missing identity or permission | Fail fast | Do not execute use case or leak resource errors |
| Checking end date relative to start date | Run only when both dates parse | Avoid cascading false errors |
| Required external service timeout | Fail fast at dependent step | Cannot evaluate conditions needing that result |
| Multiple independent business rules | Collect errors | Can return the list of unmet conditions |
| Database write or side effects | Stop if validation failed | Avoid partial state |

Before choosing a strategy, ask:

1. Are the checks independent?
2. Is continuing safe and authorized?
3. Does the error list help the caller act?
4. Are cost and error count bounded?

## 3. Placing validation by boundary

```mermaid
flowchart TD
    A["HTTP request / UI input"] --> B["Protocol parsing"]
    B --> C{"Valid structure?"}
    C -- "No" --> E["400: syntax error"]
    C -- "Yes" --> F["Authentication / authorization"]
    F --> G{"Authorized?"}
    G -- "No" --> H["401 / 403"]
    G -- "Yes" --> I["Application validation"]
    I --> J{"Conditions met?"}
    J -- "No" --> K["Validation result: multiple issues"]
    J -- "Yes" --> L["Domain operation / persistence"]
    L --> M{"Commit succeeded?"}
    M -- "No" --> N["Conflict / infrastructure error"]
    M -- "Yes" --> O["Presenter / response"]
```

### 3.1. Transport validation

The HTTP adapter checks whether JSON parses, required fields are present with the right types, query parameters convert to numbers/dates/enums, and body or file uploads stay within size limits.

Syntactically invalid JSON usually cannot return per-field errors because the parser cannot build a structured object. The adapter returns a protocol error and stops.

Spring Bean Validation can be used on HTTP DTOs. Keep annotations and framework error types inside the adapter; do not let the use case depend on `BindingResult`, `ConstraintViolation`, or Spring exceptions.

### 3.2. Application validation

The application checks preconditions needed to run the use case: whether the caller has permission to create a plan for the learner, whether the weekly target is within product bounds, whether the date range is valid, and whether current state permits the operation.

Independent rules can return multiple issues. However, you must authenticate and check authorization before returning errors that could reveal information about an object the caller is not allowed to access.

### 3.3. Domain invariants

The domain should not assume every caller passed through an HTTP validator. Entities/value objects must protect core invariants upon creation or mutation. Adapter validation improves feedback; the application orchestrates the use case; the domain protects valid state. One layer cannot replace the responsibilities of the other two.

## 4. Representing errors with stable data

A validation issue should include:

- `code`: stable machine-readable code for clients.
- `fieldPath`: location such as `startDate` or `items[2].email`.
- `messageKey`: localization key for the presenter/UI.
- `parameters`: safe display parameters, such as maximum limits.

Do not include rejected sensitive values in responses or logs. Never echo back passwords, tokens, or full personal data just to point out an error.

### 4.1. ValidationIssue

```java
// application/validation/ValidationIssue.java
package vn.edu.learning.validation;

import java.util.Map;

public record ValidationIssue(
        String code,
        String fieldPath,
        String messageKey,
        Map<String, String> parameters) {
    public ValidationIssue {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code is required");
        }
        fieldPath = fieldPath == null ? "" : fieldPath;
        if (messageKey == null || messageKey.isBlank()) {
            throw new IllegalArgumentException("messageKey is required");
        }
        parameters = parameters == null ? Map.of() : Map.copyOf(parameters);
    }
}
```

An empty `fieldPath` can be used for form-level errors. `messageKey` keeps messages language-independent; the presenter translates it to the appropriate language.

### 4.2. ValidationResult

```java
// application/validation/ValidationResult.java
package vn.edu.learning.validation;

import java.util.List;
import java.util.Optional;

public record ValidationResult<T>(
        Optional<T> value,
        List<ValidationIssue> issues) {
    public ValidationResult {
        value = value == null ? Optional.empty() : value;
        issues = issues == null ? List.of() : List.copyOf(issues);
        if (value.isPresent() && !issues.isEmpty()) {
            throw new IllegalArgumentException(
                    "A valid result cannot contain issues");
        }
        if (value.isEmpty() && issues.isEmpty()) {
            throw new IllegalArgumentException(
                    "An invalid result must contain an issue");
        }
    }

    public static <T> ValidationResult<T> valid(T value) {
        return new ValidationResult<>(Optional.of(value), List.of());
    }

    public static <T> ValidationResult<T> invalid(
            List<ValidationIssue> issues) {
        return new ValidationResult<>(Optional.empty(), issues);
    }
}
```

This type allows only two states: present value with no issues, or empty value with at least one issue. Sealed result types can be used instead; the goal is preventing a result from being both valid and containing errors.

## 5. Example: collecting independent parse errors for a form

Suppose the study-plan creation form sends the weekly target and two dates as strings. Parse each field independently so one error does not mask errors in other fields.

### 5.1. Raw request and command

```java
// adapters/http/RawCreateStudyPlanRequest.java
package vn.edu.learning.plans.adapters.http;

public record RawCreateStudyPlanRequest(
        String weeklyTarget,
        String startDate,
        String endDate,
        String note) {}
```

```java
// application/plans/CreateStudyPlanCommand.java
package vn.edu.learning.plans.application;

import java.time.LocalDate;
import java.util.Objects;

public record CreateStudyPlanCommand(
        int weeklyTarget,
        LocalDate startDate,
        LocalDate endDate,
        String note) {
    public CreateStudyPlanCommand {
        Objects.requireNonNull(startDate);
        Objects.requireNonNull(endDate);
        note = note == null ? "" : note.strip();
    }
}
```

The raw request belongs to the adapter; the command belongs to the application. The use case does not accept unparsed dates or framework request objects.

### 5.2. Error-collecting parser

```java
// adapters/http/CreateStudyPlanRequestParser.java
package vn.edu.learning.plans.adapters.http;

import vn.edu.learning.validation.ValidationIssue;
import vn.edu.learning.validation.ValidationResult;
import vn.edu.learning.plans.application.CreateStudyPlanCommand;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

final class CreateStudyPlanRequestParser {
    ValidationResult<CreateStudyPlanCommand> parse(
            RawCreateStudyPlanRequest raw) {
        List<ValidationIssue> issues = new ArrayList<>();
        Integer target = parseInteger(
                raw.weeklyTarget(), "weeklyTarget", issues);
        LocalDate start = parseDate(
                raw.startDate(), "startDate", issues);
        LocalDate end = parseDate(
                raw.endDate(), "endDate", issues);
        String note = raw.note() == null ? "" : raw.note().strip();

        if (!issues.isEmpty()) {
            return ValidationResult.invalid(issues);
        }
        return ValidationResult.valid(
                new CreateStudyPlanCommand(target, start, end, note));
    }

    private static Integer parseInteger(
            String raw, String field, List<ValidationIssue> issues) {
        if (raw == null || raw.isBlank()) {
            issues.add(issue("REQUIRED", field, "validation.required"));
            return null;
        }
        try {
            return Integer.valueOf(raw);
        } catch (NumberFormatException ex) {
            issues.add(issue("INVALID_INTEGER", field, "validation.integer"));
            return null;
        }
    }

    private static LocalDate parseDate(
            String raw, String field, List<ValidationIssue> issues) {
        if (raw == null || raw.isBlank()) {
            issues.add(issue("REQUIRED", field, "validation.required"));
            return null;
        }
        try {
            return LocalDate.parse(raw);
        } catch (DateTimeParseException ex) {
            issues.add(issue("INVALID_DATE", field, "validation.isoDate"));
            return null;
        }
    }

    private static ValidationIssue issue(
            String code, String field, String messageKey) {
        return new ValidationIssue(code, field, messageKey, Map.of());
    }
}
```

The parser creates the command only when every required field has parsed. If the weekly target is malformed while both dates are valid, the user still receives the number error alongside any date syntax errors. Do not check the relationship between the two dates when either date failed to parse.

This example is for a small form. For large files, limit the number of issues, row count, and validation duration.

## 6. Collecting independent business errors

Once a typed command exists, the application can check these rules: weekly target from 1 to 7; start date not in the past; end date not before start date; note at most 200 characters.

These rules do not require database calls, so they can run together. Today's date should be passed via a `Clock`/context so tests remain deterministic.

```java
// application/plans/CreateStudyPlanRules.java
package vn.edu.learning.plans.application;

import vn.edu.learning.validation.ValidationIssue;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class CreateStudyPlanRules {
    public List<ValidationIssue> validate(
            CreateStudyPlanCommand command, LocalDate today) {
        List<ValidationIssue> issues = new ArrayList<>();

        if (command.weeklyTarget() < 1 || command.weeklyTarget() > 7) {
            issues.add(new ValidationIssue(
                    "WEEKLY_TARGET_OUT_OF_RANGE", "weeklyTarget",
                    "studyPlan.weeklyTarget.range",
                    Map.of("min", "1", "max", "7")));
        }
        if (command.startDate().isBefore(today)) {
            issues.add(new ValidationIssue(
                    "START_DATE_IN_PAST", "startDate",
                    "studyPlan.startDate.notPast", Map.of()));
        }
        if (command.endDate().isBefore(command.startDate())) {
            issues.add(new ValidationIssue(
                    "END_BEFORE_START", "endDate",
                    "studyPlan.endDate.afterStart", Map.of()));
        }
        if (command.note().length() > 200) {
            issues.add(new ValidationIssue(
                    "NOTE_TOO_LONG", "note",
                    "studyPlan.note.maxLength", Map.of("max", "200")));
        }
        return List.copyOf(issues);
    }
}
```

The validator returns all errors determinable from the command. It does not touch HTTP, JPA, Bean Validation, or the database. Critical invariants must still be protected in entities/value objects so other callers cannot produce invalid state.

### 6.1. Stopping before side effects

The use case should check permissions and validation before writing:

```java
// Pseudocode: ports/results are abbreviated to focus on ordering.
CreateStudyPlanResult execute(
        AuthenticatedActor actor,
        CreateStudyPlanCommand command) {

    if (!authorization.canCreateFor(actor, actor.learnerId())) {
        return CreateStudyPlanResult.forbidden();
    }

    List<ValidationIssue> issues =
            rules.validate(command, LocalDate.now(clock));
    if (!issues.isEmpty()) {
        return CreateStudyPlanResult.rejected(issues);
    }

    StudyPlan plan = StudyPlan.create(actor.learnerId(), command);
    StudyPlan saved = repository.save(plan);
    return CreateStudyPlanResult.created(saved.id());
}
```

This is orchestration pseudocode; real results and ports must be defined in the actual application. Authorization is checked before returning detailed business errors to avoid turning validation responses into an information-probing oracle. Never write partial data while still collecting errors.

## 7. When must we fail fast?

Fail fast means stopping at the first meaningful error in a dependent chain, not throwing an exception on any single invalid field.

### 7.1. Unrecoverable structure

- Unparseable JSON/XML.
- Missing required message envelope or version.
- An ID that cannot parse into a valid type, preventing querying the target object.
- A check that depends on an unparsed result.

Independent syntax errors can be collected if the parser recovers safely; when the overall structure is untrustworthy, stop.

### 7.2. Security and permissions

- Unauthenticated: do not run the use case.
- Insufficient permissions: do not return errors revealing resource state or data.
- Do not let callers pick another tenant/learner simply by changing a field.
- Do not invoke validators that query sensitive data before verifying authorization scope.

Middleware may parse the body before authentication, but the application should not return detailed resource errors before authorization. Depending on the API, 401/403 or 404 to hide existence may be the appropriate contract.

### 7.3. Subsequent steps need previous results

Do not check `endDate >= startDate` if either date failed to parse; do not calculate taxes if transaction type is undetermined; do not check resource permissions when the ID could not be parsed; do not continue a workflow when a required service errors.

Independent errors can be collected within the current stage, then fail fast before the next dependent stage.

### 7.4. Cost and side effects

Do not execute hundreds of queries/remote calls just to assemble a complete error list if an initial condition already proves the request cannot proceed. Never send emails, charge money, create files, or write partial data while validation is still incomplete.

If multiple checks require external data, bound concurrency, timeouts, and call counts. External service failures are infrastructure errors, not field errors.

## 8. Staged hybrid strategy

| Stage | Strategy | On failure |
| --- | --- | --- |
| Parse envelope/body | Fail fast or collect independent field parses | Protocol error, do not call use case |
| Authentication/authorization | Fail fast | Stop, do not reveal resource validation |
| Independent field/cross-field | Collect errors | Return safe issues for the stage |
| Domain/application rules | Collect independent rules | Return validation result, no side effects |
| Read required state | Follow dependencies; may batch reads | Stop if dependency is unavailable |
| Commit transaction | Roll back when invariants no longer hold | Conflict or infrastructure error |
| Post-commit side effects | Outbox/retryable workflow | Reconcile, do not masquerade as validation |

### 8.1. Distinguishing validation from contention errors

Two requests can both pass the "plan does not exist yet" check and then both write. Pre-checks do not replace unique constraints or transactions. If the database detects a collision, that is a **conflict due to changed state**, not an input syntax error.

Do not turn a database timeout into `FIELD_INVALID` or `NOT_FOUND`. Validation results represent evaluated conditions; infrastructure errors need a separate error type so callers know whether to retry or reconcile.

## 9. Presenters and user experience

The application should not decide HTTP statuses or hardcode prose directly in exceptions. The presenter/controller translates neutral results into the response contract.

Example:

```json
{
  "type": "VALIDATION_FAILED",
  "errors": [
    {
      "code": "WEEKLY_TARGET_OUT_OF_RANGE",
      "field": "weeklyTarget",
      "messageKey": "studyPlan.weeklyTarget.range",
      "parameters": { "min": "1", "max": "7" }
    },
    {
      "code": "END_BEFORE_START",
      "field": "endDate",
      "messageKey": "studyPlan.endDate.afterStart",
      "parameters": {}
    }
  ]
}
```

HTTP mapping depends on the contract:

| Case | Example mapping | Meaning |
| --- | --- | --- |
| Unparseable JSON/body/query | 400 | Request syntax/shape is invalid |
| Parsed input violates validation | 400 or 422 | Cannot process current input |
| Unauthenticated | 401 | Valid identity required |
| Insufficient permissions | 403 or 404 per policy | Action denied / hide resource |
| Current state conflicts | 409 | Must reload or resolve state |
| Dependent service unavailable | Appropriate 5xx | Operational failure, not validation |

422 is often used for syntactically valid content that fails semantic processing; 400 is also a common choice. Pick consistently and document the contract.

The UI uses `field`, `code`, and `messageKey` to place messages next to fields, highlight inputs, display an accessible summary for keyboard/screen-reader users, preserve valid entered values, and translate message keys by locale.

Error ordering should be stable, such as matching form field order. If a field failed to parse, skip rules depending on that field to avoid cascading errors.

## 10. Bounded batch validation

For a 50,000-row import file, keeping every error in memory can produce an oversized response. Policy should specify:

- Validate in batches/streams.
- Cap returned errors, e.g., at most the first 100 errors in row order.
- Clearly indicate omitted errors with a `truncated` flag.
- Identify locations by row number and field path.
- Never log raw sensitive data verbatim.
- Commit valid rows only if business allows partial imports; if all-or-nothing is required, staging and commit must be designed separately.

```json
{
  "type": "IMPORT_VALIDATION_FAILED",
  "errorsReturned": 100,
  "truncated": true,
  "errors": [
    {
      "row": 12,
      "field": "email",
      "code": "INVALID_EMAIL"
    }
  ]
}
```

Do not assume every batch is all-or-nothing or partial. That is a business decision that must be communicated clearly to users.

## 11. Testing collect-errors and fail-fast policies

Tests must verify both **the returned errors** and **the steps that were not executed**.

| Scenario | What to verify |
| --- | --- |
| Multiple independent malformed fields | Returns issues for all affected fields |
| One unparseable date | No spurious date-relationship error; other fields still checked |
| Multiple failing independent business rules | Returns multiple issues with stable codes/paths |
| Unauthorized caller | Stops before validation that could leak data; repository not called |
| Validation has errors | Repository save and side effects are not called |
| Dependency timeout | Infrastructure error, not disguised as validation issue |
| Database unique conflict | Conflict, not disguised as field error |
| Batch exceeds error cap | Stops collecting at cap and sets `truncated` |
| Error list | Stable order, no raw secrets leaked |

Example unit test for the validator:

```java
@Test
void reportsIndependentBusinessIssuesTogether() {
    var command = new CreateStudyPlanCommand(
            9,
            LocalDate.of(2026, 1, 1),
            LocalDate.of(2025, 12, 1),
            "x".repeat(201));

    var issues = new CreateStudyPlanRules().validate(
            command, LocalDate.of(2026, 6, 1));

    assertThat(issues)
            .extracting(ValidationIssue::code)
            .containsExactly(
                    "WEEKLY_TARGET_OUT_OF_RANGE",
                    "START_DATE_IN_PAST",
                    "END_BEFORE_START",
                    "NOTE_TOO_LONG");
}
```

Example using JUnit/AssertJ with a fixed date for deterministic tests. This test verifies the pure validator; a separate use case test must verify authorization runs first and the repository does not save when issues exist.

## 12. Anti-patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Fail fast for every field | Users must submit repeatedly | Collect independent form errors |
| Collect everything at all costs | Wastes resources, cascading errors, potential data leaks | Split into stages and set stop conditions |
| Run cross-field rules on unparsed fields | Generates bogus errors | Run only when prerequisites are valid |
| Return one generic error string | UI does not know which field to fix | Error code + field path + message key |
| Application returns HTTP status | Core depends on protocol | Presenter/controller mapping |
| Pass Bean Validation types into use case | Core depends on framework | Neutral validation model |
| Write database before finishing validation | Partial side effects | Validate before commit; transactions protect invariants |
| Use validation instead of unique constraints | Race conditions still create duplicates | Constraints/transactions at data source |
| Return raw rejected values | Can leak secrets/PII | Return only codes and safe parameters |
| Collect errors without bounds | Unbounded memory/response growth | Cap, stream, and truncate |
| Lump timeouts into validation errors | Clients handle retries incorrectly | Separate business validation and infrastructure errors |

## 13. Implementation workflow

1. Determine whether users need to fix one field or multiple fields in a single pass.
2. List validations: parsing, field-level, cross-field, business rules, authorization, and stored state.
3. Mark dependencies between checks; run subsequent steps only when prerequisites are valid.
4. Choose collect or fail fast for each stage.
5. Define error codes, field paths, message keys, and error count caps.
6. Place validation in adapter/application/domain according to responsibility.
7. Guarantee failed validation causes no side effects.
8. Use transactions/constraints to protect invariants against contention.
9. Map results to HTTP/UI; keep error ordering stable and avoid leaking sensitive data.
10. Test both returned errors and dependencies not invoked when stopping early.

## 14. Conclusion

Collect errors and fail fast complement each other. **Collect errors** fits when multiple independent checks can run safely and the error list helps users fix issues immediately. **Fail fast** fits when structure cannot continue, permissions are invalid, a result is a prerequisite for the next step, or continuing is expensive and unsafe. A well-designed flow usually combines both across stages.

In Clean Architecture, the adapter handles syntax and protocol; the application orchestrates validation and returns meaningful results; the domain protects invariants; and the presenter turns errors into an appropriate experience. The error model should be stable, include codes and field paths, and avoid framework types or sensitive data. Validation runs before side effects; transactions and constraints remain necessary to protect state against contention.

**Self-assessment question:** For each error, can I explain why it should be collected with others or stop immediately, do users know how to fix it, and is the system guaranteed to execute no side effects on invalid input? If yes, the validation policy serves both correctness and usability.
