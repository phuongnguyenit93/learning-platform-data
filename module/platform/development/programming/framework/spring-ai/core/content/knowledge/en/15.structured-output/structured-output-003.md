# Representing Lists and Nested Types with Appropriate Java Types

When a model needs to return multiple items or a multi-level structure, the target Java type must accurately describe the data shape the application expects. A list can be represented with `List<T>`, a structured item with a record/DTO, and nested data by combining those types. For generic types such as `List<TicketItem>`, full type information must be preserved during response mapping; passing only `List.class` loses element type details due to Java type erasure.

Spring AI supports mapping structured output from model responses to Java types through `ChatClient` and converters. A successful mapping only confirms that the data could be converted according to the configured mechanism. The application must still validate item counts, required fields, nested types, enums, numeric values, and business rules before using the result.

## 1. From Desired JSON to Java Types

Before choosing Java types, define the data shape required by the task. For example, a ticket analysis result may be an object containing a list of items:

```json
{
  "ticketId": "T-1042",
  "category": "technical",
  "items": [
    {
      "title": "Unable to sign in",
      "priority": "HIGH",
      "tags": ["login", "account"],
      "evidence": {
        "source": "ticket_text",
        "quote": "I cannot log in after resetting my password"
      }
    }
  ]
}
```

Such a structure has a root object, a list of child objects, an enum, a list of strings, and a deeper nested object. The corresponding Java model could be:

```java
public record TicketAnalysis(
        String ticketId,
        String category,
        List<TicketItem> items) {}

public record TicketItem(
        String title,
        Priority priority,
        List<String> tags,
        Evidence evidence) {}

public record Evidence(
        String source,
        String quote) {}

public enum Priority {
    LOW, MEDIUM, HIGH
}
```

Each JSON component has a matching Java type. Nested structures directly express data relationships and make calling code easier to read than accessing multi-level `Map<String, Object>` entries.

## 2. Choosing Java Types for Each Data Shape

| Data Shape | Typical Suitable Java Type | Notes |
|---|---|---|
| Single object with fixed fields | `record` or DTO class | Use when the schema is known and has a clear contract |
| List of same-type elements | `List<T>` | Validate count and each element |
| Set of unique values | `Set<T>` | JSON usually represents this as an array; handle duplicates intentionally |
| Nested lists | `List<List<T>>` | Use only when each group is genuinely an independent list |
| Nested object | Record/DTO containing another record/DTO | Validate every level, including null objects |
| Value with finite options | `enum` | Define rules for unrecognized values |
| Dynamic keys, homogeneous values | `Map<String, T>` | Bound key count and validate key names |
| Decimals requiring precision | `BigDecimal` | Suitable for currency or quantities avoiding binary rounding errors |
| Date without time | `LocalDate` | Specify format, typically ISO `yyyy-MM-dd` |
| Timestamp with timezone | `OffsetDateTime` or `Instant` | Define timezone conventions explicitly |

Prefer types that accurately reflect business meaning. Do not pick `Object` for every field just for easy mapping; overly broad types delay errors until code casts or processes the data.

## 3. Mapping a List of Elements with ParameterizedTypeReference

Because Java uses type erasure, at runtime both `List<TicketItem>` and `List<String>` have the runtime class `List`. If you only pass `List.class`, the converter lacks enough information to know whether elements should map to `TicketItem` or `String`.

With `ChatClient`, use `ParameterizedTypeReference<T>` to retain generic type information:

```java
List<TicketItem> items = chatClient.prompt()
        .system("""
                Extract the issues mentioned in the ticket.
                Return a JSON array; each element has title, priority, tags, and evidence.
                priority may only be LOW, MEDIUM, or HIGH.
                Use only evidence found in the ticket content.
                """)
        .user("Ticket: The app shows a login error after changing my password.")
        .call()
        .entity(new ParameterizedTypeReference<List<TicketItem>>() {});
```

`ParameterizedTypeReference` retains the type argument via an anonymous subclass. This allows the converter to know the list elements are `TicketItem`. This API overload must exist in the Spring AI version you use; verify exact method signatures when upgrading dependencies.

Avoid the following approach when typed elements are needed:

```java
// Insufficient element type information for a generic collection
List<?> items = chatClient.prompt()
        .user("Extract the ticket issues as a JSON array.")
        .call()
        .entity(List.class);
```

A `List.class` result may become a list of maps or generic types depending on the converter. Calling code then has to cast manually and risks runtime errors. Using a type reference makes mapping explicit and reduces manual casting.

## 4. Representing an Object Containing a List

In many APIs, an outer wrapper object containing a list is more useful than a root-level JSON array. An outer object can carry an identifier, status, source, and the list of results.

```java
public record TicketAnalysis(
        String ticketId,
        String category,
        List<TicketItem> items,
        List<String> missingInformation) {}
```

You can then map directly using the class:

```java
TicketAnalysis analysis = chatClient.prompt()
        .system("""
                Analyze the ticket and return an object with ticketId, category,
                items, and missingInformation. Do not invent missing facts.
                """)
        .user("Ticket T-1042: Unable to log in after resetting password.")
        .call()
        .entity(TicketAnalysis.class);
```

Because the root type is a concrete record, `TicketAnalysis.class` already provides full class information. Internal generic fields such as `List<TicketItem>` can be resolved from the record declaration and Jackson/converter metadata. Still verify how your version's converter handles nested generic structures.

### 4.1. Choosing Between a Root Array and an Object Envelope

| Form | When Appropriate | Limitations |
|---|---|---|
| Root JSON array | Only a uniform list is needed | Hard to add result-level metadata without changing the schema |
| Object containing a list | Need ID, status, summary, or aggregate metadata | Adds an extra object layer and fields to validate |

If the result will be persisted, traced, or extended later, an object envelope usually keeps the contract more stable. If the task truly only returns a simple list, a root array remains appropriate.

## 5. Representing Multi-Level Nested Types

Nested types should reflect business structure rather than mechanically mirroring every possible JSON depth. For example, a product analysis result containing general information, feature groups, and observations:

```java
public record ProductAnalysis(
        String productName,
        List<FeatureGroup> groups) {}

public record FeatureGroup(
        String groupName,
        List<ProductFeature> features) {}

public record ProductFeature(
        String name,
        String value,
        Evidence evidence) {}

public record Evidence(
        String source,
        String quote) {}
```

The matching JSON has a `ProductAnalysis` object, a `groups` array, each group with a `features` array, and each feature containing an `evidence` object. When mapping, the converter must instantiate the right type at each level.

After mapping, check for nulls and validate collections at every layer:

```java
void validate(ProductAnalysis result) {
    if (result == null || result.productName() == null || result.productName().isBlank()) {
        throw new IllegalArgumentException("Missing product name");
    }

    if (result.groups() == null || result.groups().isEmpty()) {
        throw new IllegalArgumentException("Must have at least one feature group");
    }

    for (FeatureGroup group : result.groups()) {
        if (group == null || group.groupName() == null || group.groupName().isBlank()) {
            throw new IllegalArgumentException("Invalid feature group");
        }
        if (group.features() == null || group.features().isEmpty()) {
            throw new IllegalArgumentException("Group must have at least one feature");
        }
        for (ProductFeature feature : group.features()) {
            if (feature == null || feature.name() == null || feature.name().isBlank()) {
                throw new IllegalArgumentException("Feature has no name");
            }
            if (feature.evidence() == null) {
                throw new IllegalArgumentException("Missing evidence for feature");
            }
        }
    }
}
```

This example intentionally validates every level to show that a non-null outer object can still contain a null group, a null list, or an item missing fields. Requiring evidence is a business choice in this example; other tasks may allow evidence to be absent.

## 6. Nested Lists and Compound Generic Structures

Some problems genuinely require nested lists, such as a schedule matrix or excerpts grouped by topic:

```java
List<List<String>> groupedQuotes = chatClient.prompt()
        .user("Group the quotes by topic and return a list of groups.")
        .call()
        .entity(new ParameterizedTypeReference<List<List<String>>>() {});
```

This type is valid when the data only needs groups of strings. If each group has a name, order, or metadata, create an explicit record:

```java
public record QuoteGroup(
        String topic,
        List<String> quotes) {}

List<QuoteGroup> groups = chatClient.prompt()
        .user("Group the quotes by topic; each group has topic and quotes.")
        .call()
        .entity(new ParameterizedTypeReference<List<QuoteGroup>>() {});
```

`List<QuoteGroup>` is easier to extend than `List<List<String>>` when the domain later needs sources, confidence scores, or ordering. However, only add nesting levels when meaningful; overly deep structures lengthen prompts, complicate schemas, and make validation harder to maintain.

## 7. Using Enums for Fields with Finite Value Sets

If a field only has allowed values, an enum constrains the data domain in code:

```java
public enum TicketCategory {
    BILLING,
    TECHNICAL,
    ACCOUNT,
    UNKNOWN
}

public record TicketClassification(
        TicketCategory category,
        boolean urgent,
        String summary) {}
```

State enum values clearly in the prompt and schema. Models may return lowercase values, alternative labels, or nonexistent values. Jackson/converters map enums according to their configuration and naming rules; on mismatch, conversion can fail.

Do not rely on overly permissive Jackson settings to silently map arbitrary unknown strings to a default enum. If aliases need support, define an explicit mapping and test each alias. Unrecognized values should be treated as data errors or converted to `UNKNOWN` via an explicit rule in the conversion layer.

## 8. Using Maps When Keys Are Truly Dynamic

`Map<String, T>` fits when key names cannot be known in advance while value types are relatively uniform, such as metrics extracted by the model:

```java
public record MetricValue(
        BigDecimal value,
        String unit) {}

public record MetricReport(
        Map<String, MetricValue> metrics) {}
```

If metric names are known—like `latency`, `throughput`, and `errorRate`—a record with concrete fields is safer than a map because the compiler and validation can check field names. Use a map when keys genuinely expand with the data.

With maps, bound the number of entries, key length, valid characters, and allowed key set if applicable. Never use model-generated keys directly as database column names, file paths, or security property names without validation.

## 9. Choosing Numeric, Date, and Optional Types

Java types should reflect meaning and precision:

- Use `Integer`/`Long` for integer counts, choosing bit width according to the value domain.
- Use `BigDecimal` for money, ratios, or decimals requiring precision control.
- Use `Double` when floating-point rounding error is acceptable, such as certain scientific measurements.
- Use `LocalDate` for calendar dates without time.
- Use `OffsetDateTime` or `Instant` for instants in time, with clear timezone conventions.
- Use wrapper types like `Integer` instead of `int` when distinguishing a missing field from `0`.

Do not use primitives if `0` is a valid value and must be distinguished from "the model did not provide the field". Primitives cannot hold null; converters may assign default values or fail depending on configuration. Wrappers allow representing absence so validation can decide.

For dates, specify an exact format, such as `yyyy-MM-dd` for `LocalDate` or ISO-8601 with offset for timestamps. Validate calendar validity and business range; a string that parses is not necessarily a valid business date.

`Optional<T>` can be useful in the service layer, but is not the default choice for every deserialized DTO field. Verify support in the Jackson/converter setup you use. In input DTOs from the model, nullable wrappers or explicit fields are usually easier to control; convert to `Optional` after validation if appropriate.

## 10. Designing DTOs for Structured Output

DTOs/records intended for the model should be small, clear, and include only fields the model is permitted to propose. Do not use persistence entities directly as target types because entities may hold IDs, permissions, lazy relationships, or internal fields.

A good DTO should:

- Have clear field names consistent with the prompt.
- Use concrete types, avoiding `Object` and raw collections.
- Split out nested records when field groups have distinct meaning.
- Use enums for finite value sets.
- Establish clear conventions for required, optional, and null fields.
- Bound nesting depth, element counts, and string lengths.
- Exclude fields the model is not authorized to decide.

For example, the model can return `category`, `summary`, and `suggestedPriority`. The backend assigns `ticketId`, `ownerId`, `createdAt`, and approval status itself. Never let the model generate system-owned fields.

## 11. Describing Structure in Prompts and Schemas

When requesting lists or nested types, specify clearly:

1. Whether the root is an object or an array.
2. Field names and expected data types.
3. Which fields are required and which may be null or omitted.
4. Element type of each array.
5. Allowed enum value sets.
6. Minimum/maximum element counts and length limits.
7. How to represent missing data.

Example instruction:

```text
Return a JSON object with the following fields:
- ticketId: string
- category: one of BILLING, TECHNICAL, ACCOUNT, UNKNOWN
- items: array of at most 10 items
  - title: non-empty string
  - priority: LOW, MEDIUM, or HIGH
  - tags: array of strings, at most 5 items
  - evidence: object with source and quote
- missingInformation: array of strings; use [] if no information is missing

Do not add fields outside the schema. Do not invent facts not present in the ticket.
```

If the provider/model supports JSON Schema-based structured output, supply the corresponding schema through the mechanism provided by Spring AI/the provider. Schemas can constrain data shape, but do not prove content accuracy. If relying solely on text instructions, prepare for cases where the model returns malformed structure.

## 12. Mapping Generic Types with a Converter

Beyond `.entity(...)`, Spring AI provides structured output converters to transform response content into target types. `BeanOutputConverter<T>` is a common option when you want to explicitly generate format instructions or convert text yourself.

Illustrative example with a generic type:

```java
ParameterizedTypeReference<List<TicketItem>> targetType =
        new ParameterizedTypeReference<>() {};

BeanOutputConverter<List<TicketItem>> converter =
        new BeanOutputConverter<>(targetType);

String format = converter.getFormat();

String raw = chatClient.prompt()
        .system("Extract the ticket into a list of items. " + format)
        .user(ticketText)
        .call()
        .content();

List<TicketItem> items = converter.convert(raw);
```

Check constructor signatures taking `ParameterizedTypeReference` and converter methods against your Spring AI version. The example illustrates how the converter provides format instructions and converts text into a generic type. When using `.entity(...)`, Spring AI handles conversion via the response specification; there is no need to invoke the converter again manually.

Conversion can fail if the output cannot be parsed or does not match the type. Catch conversion errors at the appropriate layer, record the error category, and do not use partial data.

## 13. Recursive Validation After Mapping

Mapping JSON to objects is syntactic conversion. Validation must check both structure and semantics:

- Does the root object exist?
- Is any list null, empty, or over capacity?
- Are any elements null or duplicated?
- Do nested objects contain all required fields?
- Are enums within the allowed set?
- Are numbers, dates, and strings within valid bounds?
- Are fields mutually consistent?
- Are facts supported by the input/authorized sources?

You can use Jakarta Bean Validation with `@Valid`, `@NotNull`, `@NotBlank`, `@Size`, `@DecimalMin`, and appropriate constraints. For records, place annotations on the corresponding components and ensure validation is invoked after mapping. When cross-field rules or evidence verification are needed, add custom business validators.

Example:

```java
public record TicketAnalysisDto(
        @NotBlank String ticketId,
        @NotNull TicketCategory category,
        @NotNull @Size(max = 10) List<@NotNull @Valid TicketItemDto> items) {}

public record TicketItemDto(
        @NotBlank @Size(max = 120) String title,
        @NotNull Priority priority,
        @Size(max = 5) List<@NotBlank String> tags,
        @NotNull @Valid EvidenceDto evidence) {}

public record EvidenceDto(
        @NotBlank String source,
        @NotBlank @Size(max = 500) String quote) {}
```

This snippet requires the Jakarta Validation dependency and a validation provider in the application. `@Valid` cascades validation down to child objects; without it, nested constraints may not execute. Invoke the validator explicitly after mapping or integrate it with Spring's validation flow.

## 14. Handling Mapping Errors and Missing Data

Common errors:

| Error | Possible Cause | Mitigation |
|---|---|---|
| Failed to parse JSON | Model added markdown or prose outside JSON | Use appropriate structured output/schema; record conversion error |
| List contains wrong element type | Unclear schema or instructions | Check type reference and element type |
| Unrecognized enum | Model returned a label outside the enum | Reject or define explicit alias mapping |
| Null nested object | Model omitted field or data was insufficient | Determine whether field is required; validate per business rules |
| Malformed numeric field | Model returned a string or invalid value | Use appropriate type and properly configured converter |
| List too long | Prompt did not cap element count | Enforce `@Size`/business limits |
| Inconsistent fields | Values contradict each other semantically | Run cross-field checks or compare against input |

Do not silently replace every error with an empty list or default object. Doing so can mislead the application into thinking the model succeeded and found nothing. Use a dedicated error state, bounded retries when appropriate, or escalate to human handling.

If a field may legitimately be missing, represent that explicitly in the DTO and define how to handle it. For example, `missingInformation` can be an empty list; `evidence` may be nullable only if business rules allow. Avoid using the same value for both "no data exists" and "the model failed to produce data".

## 15. Testing Collections and Nested Types

Split tests into multiple layers:

1. **Mapping tests:** use JSON fixtures to verify the converter maps lists and nested objects to the right types.
2. **Generic type tests:** verify `ParameterizedTypeReference<List<T>>` preserves element types and nested structures.
3. **Validation tests:** test null/empty/oversized lists, null elements, missing nested fields, unknown enums, and invalid numeric values.
4. **Prompt/schema tests:** verify instructions accurately state the root type, field names, element types, and limits.
5. **Integration tests:** call a real provider in a controlled setup to confirm structured output works on the target model/endpoint.
6. **Evaluation tests:** measure accuracy and completeness of each item across representative input sets.

JSON fixtures should include normal cases, empty lists, multiple elements, multi-level nested objects, absent optional fields, and invalid data. Unit tests for mapping/validation require neither API keys nor network access.

Because outputs are non-deterministic, do not compare entire JSON strings if key order or whitespace is irrelevant. Parse into objects and assert values, element counts, enums, required fields, and business rules. For free-text fields inside items, use rubrics or content criteria.

## 16. Practice Exercise: Analyzing Tickets into Nested Items

Build a support ticket analysis feature returning `TicketAnalysis`:

1. Create a root record with `ticketId`, `category`, `items`, and `missingInformation`.
2. Create `TicketItem` with `title`, enum `priority`, `tags`, and nested `Evidence`.
3. Write a prompt specifying the root object, each field's type, a maximum of 10 items, and at most 5 tags per item.
4. Use `.entity(TicketAnalysis.class)` to map the result.
5. Validate the root object, each item, enum, evidence, and collection bounds.
6. Add tests with valid JSON, unknown enums, null evidence, null items, and oversized lists.
7. Add a separate test mapping `List<TicketItem>` with `ParameterizedTypeReference`.
8. Run integration tests against a configured model/provider and evaluate list accuracy on a sample ticket suite.

The exercise is complete when the application receives the properly structured Java type, detects missing or invalid data at every level, and only uses the result after validation passes.

## 17. Self-Assessment Checklist

- [ ] I can convert JSON objects/arrays into appropriate records, DTOs, Lists, and nested types.
- [ ] I understand why raw `List.class` does not preserve generic element types.
- [ ] I use `ParameterizedTypeReference` when mapping generic collections if the API supports it.
- [ ] I can distinguish a root array from an object envelope containing a list.
- [ ] I choose enums, Maps, BigDecimal, and date types according to data semantics.
- [ ] I design dedicated DTOs for the model instead of using persistence entities.
- [ ] I clearly specify the schema, element types, limits, and representation of missing data.
- [ ] I validate collections and nested objects recursively.
- [ ] I distinguish parse errors, mapping errors, and business errors.
- [ ] I have mapping, generic type, validation, integration, and evaluation tests.

Once this checklist is complete, learners can represent lists and nested structures using meaningful Java types, map generics accurately, and validate data at every level before bringing structured output into business workflows.
