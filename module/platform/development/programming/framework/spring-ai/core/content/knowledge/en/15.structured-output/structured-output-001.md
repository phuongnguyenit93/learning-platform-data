# When Structured Data Is Needed Instead of Free Text

## Learning Objectives

After this lesson, you can:

- Distinguish free-text output from structured output.
- Recognize when an application needs explicit data fields for downstream processing.
- Choose between plain text, JSON, and Java types based on the intended use.
- Use Spring AI `ChatClient` to convert responses into Java objects.
- Design schemas, validate data, and handle invalid or missing information.
- Evaluate the benefits and limitations of structured output in business workflows.

## Two Output Types Serving Two Different Needs

When a user asks "What is dependency injection in Spring?", a natural-language explanation is usually the right result. The reader needs an understandable answer with examples and the ability to ask follow-up questions. There is no need to force the answer into an object with multiple fields.

Conversely, if an application needs to classify a ticket for routing to a support queue, a paragraph like "This looks like a billing issue and has high priority" is difficult to process automatically. The system needs explicit values such as `category=BILLING`, `urgency=HIGH`, and `needsReview=false`.

Free text fits when the output is mainly meant for human reading. Structured output fits when software needs to read, validate, store, compare, or pass the result into the next step.

Structured output does not automatically make a model reason more accurately. It defines the shape of the result and simplifies conversion, but the application must still verify whether the data is accurate and grounded.

## When Should Free Text Be Used?

Free text is usually a good choice when:

- Users need explanations, guidance, brainstorming, or multi-turn conversations.
- The answer has a flexible structure that is hard to predefine as fixed fields.
- The main value lies in phrasing, reasoning, or examples.
- The result is read directly and does not drive an automated operation.
- A rigid schema would strip away context or make the content feel unnatural.

Example:

```java
String explanation = chatClient.prompt()
    .system("Explain technical concepts clearly in English, with a short example.")
    .user("Why does Spring commonly recommend constructor injection?")
    .call()
    .content();
```

Here, a string is enough. Trying to turn every answer into JSON with fields like `title`, `summary`, `example`, and `warning` can overcomplicate an inherently simple task.

## When Should Structured Data Be Used?

Structured output is useful when the result needs to pass through a stable data contract:

- **Routing:** select a group, status, or request type from a set of allowed values.
- **Extraction:** pull names, dates, amounts, reference codes, or attributes from text/documents.
- **Workflow automation:** generate input fields for the next processing step.
- **Storage:** write data to a database by column or entity.
- **API integration:** return a response with a well-defined schema to another system.
- **Evaluation:** compare result fields against labels or test criteria.
- **Aggregation:** combine results from multiple documents or multiple calls under the same structure.

For example, a system receives a support request and needs a result to select a queue:

```json
{
  "category": "BILLING",
  "urgency": "HIGH",
  "needsReview": true,
  "summary": "The customer reported having paid, but the order has not yet been confirmed."
}
```

The application can validate `category` and `urgency` before routing. The `needsReview` field makes it possible to pause automation when the facts are insufficient.

## Choosing the Right Output Shape

Not every structured output needs the same representation. You can choose from simpler to stricter options:

| Shape | Suitable When | Key Considerations |
|---|---|---|
| Free text | Users read and continue the conversation. | Hard to parse reliably in code. |
| Templated text | A few sections with fixed headings are needed. | Parsers can still break due to wording variations. |
| JSON | Systems need to exchange key/value data. | Valid JSON does not guarantee valid schema or business logic. |
| Java object | Services need to work directly with typed data. | Requires a converter and post-conversion validation. |
| Provider-constrained schema | The provider/model supports constrained JSON or schema formatting. | Capabilities and compliance levels vary across providers/models. |

If only a single value is needed—such as a classification label—you can use an enum or a single field. There is no need to create a complex object if the workflow only consumes one result.

## Designing Schemas Around Business Needs

A schema should reflect what the next step actually needs, not everything the model could possibly say. A good schema typically has:

- Field names that clearly convey their meaning.
- Appropriate data types: string, number, boolean, enum, list, or nested object.
- Clearly defined required fields.
- Allowed value sets for fields with finite domains.
- Rules for handling insufficient data.
- Length, element count, or numeric range limits when needed.

Example Java type definitions:

```java
public enum TicketCategory {
    BILLING,
    LOGIN,
    DELIVERY,
    OTHER
}

public enum Urgency {
    LOW,
    MEDIUM,
    HIGH
}

public record TicketClassification(
    TicketCategory category,
    Urgency urgency,
    boolean needsReview,
    String summary
) {}
```

Enums explicitly represent the set of values the application accepts. The record describes the result contract. When data is insufficient to classify, `needsReview` lets the model express a state requiring human review rather than picking an ungrounded label.

Avoid using a generic string like `status` for multiple distinct concepts. Use specific names such as `paymentStatus`, `reviewStatus`, or `deliveryStatus` to prevent ambiguity.

## Using Spring AI to Receive Results as Java Types

`ChatClient` provides the `entity(...)` API to convert model response content into a Java type. Example:

```java
TicketClassification classification = chatClient.prompt()
    .system("""
        Classify the customer support ticket.
        category may only be BILLING, LOGIN, DELIVERY, or OTHER.
        urgency may only be LOW, MEDIUM, or HIGH.
        If facts are missing or contradictory, set needsReview=true.
        summary must only summarize information stated in the ticket.
        """)
    .user("I already paid, but the order still shows unpaid.")
    .call()
    .entity(TicketClassification.class);
```

Spring AI uses an appropriate output conversion mechanism to map the result to `TicketClassification`. The exact conversion approach depends on the converter, model, and provider. Some configurations may inject format instructions into the prompt; some providers support JSON/schema mode at the API level.

`entity(...)` lets code work with objects instead of manually slicing JSON strings. However, it does not guarantee that every value in the object satisfies business rules. The application must validate after conversion.

## Valid JSON Does Not Mean Accurate Data

There are multiple distinct layers of verification:

1. **Syntactically valid:** the content parses into JSON or an object.
2. **Schema-compliant:** required fields, data types, and nested structures match.
3. **Domain-valid:** enums, quantities, dates, and bounds fall within allowed ranges.
4. **Business-valid:** data makes sense and is consistent within the system.
5. **Grounded:** the result is actually supported by the source data.

For example, the following JSON may be syntactically valid:

```json
{
  "category": "BILLING",
  "urgency": "HIGH",
  "needsReview": false,
  "summary": "The customer has been refunded 10 million VND."
}
```

But if the ticket only said "paid but order not yet confirmed", the summary fabricated the refund. A schema cannot detect this on its own. Grounding checks or cross-referencing against an authoritative payment system is required.

## Validating After Conversion

You can use Bean Validation or domain logic to check the object. Example:

```java
public record TicketClassification(
    @NotNull TicketCategory category,
    @NotNull Urgency urgency,
    boolean needsReview,
    @NotBlank @Size(max = 300) String summary
) {}
```

After receiving the object, invoke the application's validator:

```java
Set<ConstraintViolation<TicketClassification>> violations =
    validator.validate(classification);

if (!violations.isEmpty()) {
    throw new InvalidAiOutputException("Invalid classification result");
}
```

Beyond Bean Validation, cross-field rules may also need checking. For instance, if `needsReview=true`, the workflow must not automatically route the ticket to the final processing queue. If the category is `BILLING`, payment data must be verified from the source system before drawing conclusions about the transaction.

Never pass structured output directly into SQL, account operations, or system commands. Model-generated data must go through validation and authorization just like any external data.

## When Is Provider-Constrained Schema Needed?

Some providers/models support JSON mode or JSON Schema mode to constrain output shape directly at the API level. This mechanism can reduce formatting errors compared to only instructing the model to "reply in JSON" in the prompt.

However, it is important to distinguish:

- **Prompt instructions:** asking the model to follow a format on its own.
- **JSON mode:** the API instructs the output content to be JSON according to the provider's capability.
- **Schema-constrained output:** the API accepts a schema and restricts the output structure according to the model/provider's level of support.
- **Application validation:** checking structure, value domains, business relationships, and grounding after receiving the data.

These modes are not equivalent. A constrained schema can guarantee shape better, but it does not guarantee truthfulness in the fields. A schema-compliant object can still contain wrong or fabricated values.

Spring AI can map structured output via converters or provider options. Specific APIs and support levels vary by Spring AI version, adapter, and model. Before relying on JSON schema mode, verify whether the endpoint in use supports the required schema, what its schema limitations are, and whether the adapter passes the configuration properly.

## When Should Structure Not Be Forced?

Avoid complex schemas when:

- Users only need a natural-language answer.
- The task is open-ended and the output is hard to predefine.
- Fields have no clear business meaning.
- Parsing into an object does not make the next step simpler or safer.
- The schema forces the model to fill in fake values just to satisfy required fields.

If only part of the result needs structure, use a hybrid design: machine-readable fields alongside a short explanation. For example, `category`, `urgency`, `needsReview`, and `reason` allow the application to process by code while staff still understand the basis of the recommendation.

## Designing States for Missing or Ambiguous Data

A schema should not force a model to always reach a conclusion. For business tasks, there must be a clear way to represent cases with insufficient information.

Example:

```java
public enum ExtractionStatus {
    COMPLETE,
    INCOMPLETE,
    AMBIGUOUS
}

public record InvoiceExtraction(
    ExtractionStatus status,
    String invoiceNumber,
    BigDecimal totalAmount,
    String currency,
    List<String> missingFields,
    List<String> notes
) {}
```

If an invoice image is blurry and the total amount cannot be read, the result should record `status=INCOMPLETE` and list `missingFields`, rather than guessing a number. The application can then ask for a clearer image or escalate to human review.

Avoid using empty strings, `0`, or an `OTHER` enum to represent every unknown state if those values carry real business meaning. Distinguish `unknown`, `not provided`, `not applicable`, and `invalid` when the workflow requires different handling paths.

## Example: Choosing Between Text and Structured Output

| Requirement | Choice | Reason |
|---|---|---|
| "Explain why constructor injection is needed." | Free text | Content is aimed at human readers and benefits from flexible phrasing. |
| "Select a category for the ticket." | Enum or small object | The application needs a stable label for routing. |
| "Extract date and total amount from an invoice." | Schema-backed object | Fields need to be stored and reconciled. |
| "Suggest ways to improve architecture." | Text or lightly structured list | Options require explanation and may vary. |
| "Generate input data for the next workflow step." | Structured output | The next step requires an explicit data contract. |
| "Summarize along with retrieved sources." | Object combining summary and source list | Readers need prose, while the application needs a list of references. |

The decision should be based on how the output is used. If a downstream system has to parse, route, or persist fields, structure is usually beneficial. If a user reads and continues the conversation, free text is usually more natural.

## Testing Structured Output

Do not test only the case where the model returns a valid schema. A test suite should cover:

- Valid output with all fields present.
- Missing required fields or null values.
- Enum values outside the allowed set.
- Wrong data types or invalid date/number formats.
- Strings exceeding length limits.
- Ambiguous or contradictory source data cases.
- Input content attempting to make the model ignore the schema or fabricate data.
- Provider returning invalid JSON, rejecting the request, or not supporting schema mode.

Unit tests can use fixed fixtures to test validators and workflows. Integration tests with real providers help verify actual converter/schema mode behavior. Evaluation tests should measure parse success rate, domain-valid rate, per-field accuracy, and review rate.

Because model outputs are non-deterministic, do not compare JSON verbatim alone. Parse the output and assert the required properties. Whenever changing prompts, models, or providers, re-run the same test suite to detect regressions.

## Key Takeaways

- Use free text when the output is meant for human reading and requires flexible expression.
- Use structured output when systems need stable data fields to validate, store, route, or pass to the next step.
- Design schemas around business needs: data types, required fields, enums, and missing-information states.
- Spring AI `ChatClient.entity(...)` can convert responses into Java types, but does not prove the data is business-valid.
- Distinguish valid JSON, schema compliance, domain validity, and grounding.
- Provider JSON/schema mode can constrain shape better, but applications still need validation and authorization.
- Choose just enough structure; machine-readable fields can be combined with user-facing explanations.
