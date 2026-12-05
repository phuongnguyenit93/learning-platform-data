# Validating Schemas and Business Constraints After Conversion

In the **SPRING_AI_CORE** module, Spring AI allows Spring Boot applications to request structured results from a model and convert them into Java types via `ChatClient`, `ChatModel`, and output converters. For example, a support ticket classification assistant can return a `TicketClassification` instead of a free-form paragraph.

However, successful conversion only indicates that the content could be mapped to the target data type. It does not prove the values are business-valid, that referenced sources exist, that data is still current, or that the user is authorized to perform the next action. The application must validate schemas, field constraints, cross-field relationships, and business rules after receiving the result.

After this lesson, learners can:

- Distinguish structured output conversion from data validation.
- Check required fields, data types, value ranges, and length limits.
- Use Jakarta Bean Validation to validate DTOs after conversion.
- Add business validation, source reference checks, and current-state checks.
- Handle invalid output without automatically executing dangerous actions.
- Test validators and observe structured output errors in a Spring Boot application.

## 1. Successful Conversion Does Not Mean Valid Data

Suppose an application asks a model to classify a support request into a Java object:

```java
public record TicketClassification(
    String category,
    String priority,
    String summary,
    List<String> evidenceIds,
    boolean requiresHumanReview
) {}
```

The model may return syntactically valid JSON and the converter may instantiate a `TicketClassification` object. Yet the values can still be wrong:

- `category` is a label unsupported by the application.
- `priority` falls outside the allowed priority levels.
- `summary` is empty or exceeds UI length limits.
- `evidenceIds` contains document IDs that do not exist or were not retrieved in the request.
- `requiresHumanReview` is `false` even though the request type requires human review.

Therefore, separate at least three stages:

1. **Conversion:** read output content and map it to a Java type.
2. **Data validation:** check types, required fields, formats, sizes, and value ranges.
3. **Business validation:** check cross-field relationships, access permissions, references, current state, and preconditions for action execution.

```mermaid
flowchart TD
    A[ChatResponse / structured output] --> B[Convert to Java DTO]
    B --> C{Conversion succeeded?}
    C -->|No| X[Reject / handle conversion error]
    C -->|Yes| D[Bean Validation]
    D --> E{Fields and schema valid?}
    E -->|No| Y[Reject invalid DTO]
    E -->|Yes| F[Business validation]
    F --> G{Business rules pass?}
    G -->|No| Z[Reject / ask for review]
    G -->|Yes| H[Backend authorization and fresh-state check]
    H --> I[Use result within approved workflow]
```

Each stage serves a distinct purpose. Never skip validation just because a provider supports JSON Schema or strict structured output mode.

## 2. Schemas Govern Data Shape

A schema describes the structure output must conform to, such as:

- Field names and data types.
- Required or optional fields.
- Enums or allowed value sets.
- Array element types and nested structures.
- Certain format or size bounds if supported by the schema/provider.

Provider structured output can use JSON Schema or similar mechanisms to constrain generation format. Spring AI can also use converters to guide the model and convert results to Java types. Schema support, accepted keywords, and enforcement strength vary by model/provider.

Schemas reduce shape errors, but cannot verify all business rules on their own. For example, a schema can require `evidenceIds` to be an array of strings, yet cannot know whether an ID belongs to the documents the backend actually retrieved for this user. That must be checked against application data.

## 3. Designing DTOs with Jakarta Bean Validation

Express constraints intrinsic to the data itself directly on the DTO. Spring Boot supports Jakarta Bean Validation when the corresponding validation dependency is added to the project.

Example with enums and a record:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.util.List;

enum TicketCategory {
    GENERAL,
    TECHNICAL,
    BILLING_DISPUTE,
    SECURITY_INCIDENT
}

enum TicketPriority {
    LOW,
    NORMAL,
    HIGH,
    URGENT
}

record TicketClassification(
    @NotNull TicketCategory category,
    @NotNull TicketPriority priority,
    @NotBlank @Size(max = 500) String summary,
    @NotNull @Size(max = 5) List<@NotBlank String> evidenceIds,
    @NotNull Boolean requiresHumanReview
) {}
```

Annotation meanings:

| Constraint | Meaning |
|---|---|
| `@NotNull` | Value must be present. |
| `@NotBlank` | String must contain at least one non-whitespace character. |
| `@Size(max = 500)` | String must not exceed 500 characters. |
| `@Size(max = 5)` | List has at most five elements. |
| `List<@NotBlank String>` | Each list element must be a non-empty/non-blank string. |

Here `requiresHumanReview` uses `Boolean` instead of `boolean`. If the model omits the field, the converter can leave the reference value as `null`; `@NotNull` detects missing data. With primitive `boolean`, the default value `false` can prevent the application from distinguishing a missing field from an intentional `false` selection.

Enums restrict `category` and `priority` to declared values. If the output contains an unrecognized enum value, conversion may fail before Bean Validation runs. The application must handle both conversion errors and validation errors.

Maven dependency for Bean Validation in Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

For Gradle, use `implementation("org.springframework.boot:spring-boot-starter-validation")` per your project's dependency management setup. Once the starter is added, Spring Boot provides a `jakarta.validation.Validator` bean to inject into services.

## 4. Converting Structured Output into a DTO

With `ChatClient`, you can request conversion to a Java type via `.entity(...)`:

```java
import org.springframework.ai.chat.client.ChatClient;

TicketClassification candidate = chatClient.prompt()
    .user(user -> user.text("""
        Classify the support request below.
        Choose category and priority from the defined enums.
        Use only evidence IDs from the provided list.
        Do not set requiresHumanReview to false without sufficient facts.

        Valid evidence IDs: {allowedEvidenceIds}
        Request content: {ticketText}
        """)
        .param("allowedEvidenceIds", allowedEvidenceIds)
        .param("ticketText", ticketText))
    .call()
    .entity(TicketClassification.class);
```

This example illustrates the DTO conversion boundary. `allowedEvidenceIds` must be generated on the backend from retrieved, permission-checked documents; never treat user-supplied ID lists as authoritative. In some versions or providers, declaring schemas/structured output may require configuring a specific converter or response format.

After `.entity(TicketClassification.class)`, treat `candidate` as unverified data. Never persist directly to the database, update ticket status, or trigger refund workflows just because the converter returned an object.

## 5. Running Bean Validation After Conversion

Putting annotations on a DTO does not automatically cause every `.entity(...)` call to run validation. Call `Validator.validate(...)` explicitly at the boundary receiving data from the model:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

import java.util.Set;
import java.util.stream.Collectors;

public TicketClassification validateFields(
        TicketClassification candidate,
        Validator validator) {

    if (candidate == null) {
        throw new InvalidAiOutputException("Model returned no classification data");
    }

    Set<ConstraintViolation<TicketClassification>> violations =
        validator.validate(candidate);

    if (!violations.isEmpty()) {
        String details = violations.stream()
            .map(v -> v.getPropertyPath() + ": " + v.getMessage())
            .collect(Collectors.joining("; "));
        throw new InvalidAiOutputException(
            "Structured output failed field validation: " + details
        );
    }

    return candidate;
}
```

`InvalidAiOutputException` is an application-defined exception. When logging, record field names and necessary validation error codes; avoid putting full ticket contents or personal data into error messages. Validation errors can be mapped to internal error codes for dashboards without leaking input data.

If a DTO contains nested objects, place `@Valid` on the field holding the object so Bean Validation cascades into inner constraints. For example, `record CustomerContact(@NotBlank String email) {}` and `record TicketResult(@Valid @NotNull CustomerContact contact) {}`. With nested data, also check for missing objects or lists.

## 6. Validating Business Constraints

Bean Validation fits local constraints such as presence, length, and format. Rules spanning multiple fields or external data should be checked in the service/domain layer.

In the ticket classification example, suppose business rules state:

- `BILLING_DISPUTE` and `SECURITY_INCIDENT` always require human review.
- Every `evidenceId` must belong to the documents the backend retrieved for the request.
- Classification labels must not directly alter ticket status or permissions.

This can be implemented as:

```java
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

void validateBusinessRules(
        TicketClassification candidate,
        Set<String> allowedEvidenceIds) {

    List<String> errors = new ArrayList<>();

    boolean highRiskCategory = EnumSet.of(
        TicketCategory.BILLING_DISPUTE,
        TicketCategory.SECURITY_INCIDENT
    ).contains(candidate.category());

    if (highRiskCategory && !Boolean.TRUE.equals(candidate.requiresHumanReview())) {
        errors.add("This ticket category strictly requires human review");
    }

    if (!allowedEvidenceIds.containsAll(candidate.evidenceIds())) {
        errors.add("Contains evidence ID outside the allowed source set");
    }

    if (!errors.isEmpty()) {
        throw new InvalidAiOutputException(String.join("; ", errors));
    }
}
```

This method assumes Bean Validation has already passed, so `category` and `evidenceIds` are no longer `null`. In a complete service, run field validation first and then call `validateBusinessRules(...)`.

Business rules should rely on current application policies and state. If a request belongs to security, the backend must still determine access permissions and route to human handling; do not delegate decision authority to a model-generated flag. Likewise, if output contains source IDs, verify that each ID exists, is active, and is authorized for the current user.

## 7. Checking Current State and Permissions Before Acting

A DTO can pass both schema and business rules yet still be ineligible for execution. For example, the model classifies a ticket as `GENERAL`, but the ticket is already closed; or the result references a valid system `evidenceId` that the current user lacks permission to read.

Before writing data or taking action, the backend must check:

- Does the current user have permissions on the ticket and related resources?
- Is the ticket/order still in a state permitting the operation?
- Is the source data still valid at processing time?
- Does the action require staff or manager approval?
- Is the request a duplicate due to retries or resubmission?

These checks must use current system data and deterministic rules. Never use model-generated content as the sole basis for access control, state checks, or approvals.

## 8. Organizing the Validation Flow in a Service

You can group the steps into a dedicated service handling AI outputs:

```java
import jakarta.validation.Validator;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

import java.util.Set;

@Service
public class TicketClassificationService {

    private final ChatClient chatClient;
    private final Validator validator;

    public TicketClassificationService(
            ChatClient chatClient,
            Validator validator) {
        this.chatClient = chatClient;
        this.validator = validator;
    }

    public TicketClassification classify(
            String ticketText,
            Set<String> allowedEvidenceIds) {

        TicketClassification candidate = chatClient.prompt()
            .user(user -> user.text("""
                Classify the support request into TicketClassification.
                Use only evidence IDs from the following list: {ids}
                Request: {ticket}
                """)
                .param("ids", String.join(", ", allowedEvidenceIds))
                .param("ticket", ticketText))
            .call()
            .entity(TicketClassification.class);

        validateFields(candidate, validator);
        validateBusinessRules(candidate, allowedEvidenceIds);
        return candidate;
    }
}
```

This illustrates flow organization; the enums, record, validation methods, and exception are declared as in earlier sections. In a real application, `allowedEvidenceIds` must be produced on the backend after authenticating permissions and retrieving documents. The service returns the DTO only after both validation layers succeed; the downstream business layer must still check state and permissions before executing side effects.

If the application uses multiple `ChatClient` beans, inject the client for the role via `@Qualifier`. Do not let controllers select clients arbitrarily or bypass validators.

## 9. Distinguishing Conversion, Validation, and Business Errors

The three error groups must be classified separately for proper handling and observability:

| Error Group | Example | Handling |
|---|---|---|
| Conversion/schema error | Malformed JSON, unrecognized enum, missing converter-required structure. | Record parse/conversion error; optionally request one regeneration if the task permits. |
| Bean Validation error | Blank summary, oversized list, missing required field. | Reject DTO; log violating field codes and do not proceed to business logic. |
| Business error | Security ticket missing review flag, evidence ID outside allowed set. | Reject or escalate to review; never auto-edit values to force rules to pass. |
| Permission/state error | User lacks permission, ticket closed, source expired. | Backend blocks the action and returns the appropriate business status. |

Do not catch every exception and return an empty object or default DTO. Doing so turns errors into seemingly valid data and causes downstream steps to behave incorrectly. Preserve error categories internally while returning safe, understandable messages on external APIs.

## 10. Should You Ask the Model to Fix Invalid Output?

For formatting errors or missing fields, an application may consider a bounded repair call providing structural error details stripped of sensitive data—for example, asking the model to return JSON with `priority` within the allowed enum. Keep in mind:

- A regeneration can produce a different result and can still be wrong.
- Never use retries to bypass business rules or backend permissions.
- Never ask the model to "fix" errors by altering real facts or fabricating evidence.
- Cap retry counts to avoid loops and uncontrolled costs.
- Re-run full validation after every conversion.

For business errors such as out-of-set evidence IDs or sensitive requests needing review, usually reject or escalate to an authorized human rather than asking the model to try another value. Never automatically trigger impactful actions simply because a regeneration passed schema checks.

## 11. Testing Schemas and Business Constraints

Test each layer independently so you know exactly where a failure lies:

| Test Type | Scenarios to Cover |
|---|---|
| Conversion tests | Valid JSON, malformed JSON, unrecognized enum, missing field, or incompatible type. |
| Bean Validation tests | Blank string, oversized string, `null` field, oversized list, or blank list element. |
| Business tests | High-risk category missing review flag, disallowed evidence ID, contradictory cross-field values. |
| Permission and state tests | Resource owned by another user, closed ticket, expired source. |
| Model integration tests | Provider returns the right type, converter maps it, and errors are properly categorized. |

Unit tests for validation should use pre-built DTOs without calling a real model. Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;

import java.util.List;

class TicketClassificationValidationTest {

    private final Validator validator = Validation
        .buildDefaultValidatorFactory()
        .getValidator();

    @Test
    void rejectsBlankSummary() {
        TicketClassification candidate = new TicketClassification(
            TicketCategory.GENERAL,
            TicketPriority.NORMAL,
            "   ",
            List.of("DOC-1"),
            false
        );

        assertThat(validator.validate(candidate)).isNotEmpty();
    }
}
```

In a full test suite, close `ValidatorFactory` afterward or inject the Spring-managed `Validator`. Add tests for missing fields, lists with unknown IDs, categories requiring review, and enum conversion errors. For real models, use a separate evaluation suite and do not test by asserting a single fixed output string.

## 12. Observing Errors Without Leaking Data

To monitor structured output quality, record:

- Provider/model and prompt version.
- Correlation ID or request ID.
- Conversion status: success/failure.
- Bean Validation failure counts by field type.
- Business rule failure counts by rule code.
- Escalation-to-review or rejection status.
- Model call duration and validation duration.

Do not write full prompts, ticket text, customer data, or raw JSON into standard logs. Use stable error codes and minimal metadata; if samples must be stored for evaluation, redact sensitive data, restrict access permissions, and enforce retention limits. Metric tags should have bounded cardinality; never use user IDs or text content as tags.

## 13. Common Mistakes

| Symptom | Possible Cause | Fix |
|---|---|---|
| `.entity(...)` returns a DTO with bad data | Conversion does not run Bean Validation or business checks. | Call `Validator.validate(...)` and then run domain validation. |
| Missing field becomes `false` | DTO uses primitive boolean and default value masks missing field. | Use `Boolean` with `@NotNull` when missing must be distinguished from false. |
| Enum fails to map | Model returned a label outside the enum set. | Catch conversion error, constrain enums in schema, and never pick a substitute silently. |
| Nonexistent source ID | Checked string type without checking backend-retrieved ID set. | Verify membership and access permissions using server-side data. |
| Validation annotations do not run | Declared annotations without invoking the validator in the flow. | Inject `Validator` and invoke explicitly after conversion. |
| Valid result yet operation rejected | Business state or permissions changed. | Re-check state and permissions immediately before side effects. |
| Retries cause a loop | Unbounded regenerations or uncategorized errors. | Cap retries and consider only for recoverable conversion errors. |

## 14. Pre-Production Checklist for Structured Output

- [ ] DTO clearly reflects data types and required fields.
- [ ] Enums and size bounds are defined per business requirements.
- [ ] Potentially missing fields use types that detect `null` when needed.
- [ ] Application distinguishes conversion errors from validation errors.
- [ ] Bean Validation runs explicitly after conversion.
- [ ] Cross-field rules and external-data rules are checked in the domain/service layer.
- [ ] Referenced IDs are verified for existence, validity, and access permissions.
- [ ] Backend checks current state and permissions before any side effect.
- [ ] Retries are bounded and every regenerated result is validated from scratch.
- [ ] Logs/metrics do not expose prompts, personal data, or sensitive JSON.
- [ ] Unit tests cover valid data, missing fields, wrong enums, and business rule violations.

Structured output lets Spring AI applications receive clearly shaped data for downstream processing. To use it safely, treat the converted object as candidate data: verify schema and fields with Bean Validation, check business rules with application logic, and validate permissions and current state before persisting or taking action.
