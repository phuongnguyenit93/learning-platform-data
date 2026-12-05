# Converting Results to a Class or Record with entity

## Learning Objectives

After this lesson, you can:

- Explain why applications should map model responses to structured Java data types.
- Use `ChatClient` and `.entity(...)` to convert results into a class or record.
- Map lists and generic types using `ParameterizedTypeReference`.
- Understand the role of `BeanOutputConverter` and format instructions.
- Validate data after conversion, handle parse errors, and protect business boundaries.
- Distinguish DTOs received from the model from entities persisted in a database.

## 1. Why Convert Results into Java Types?

When calling a model with `.content()`, the application receives a plain string. This string is suitable for direct display or reading, but hard to use safely in business logic. If you need to extract a product name, price, list of benefits, or request classification, manually splitting strings with text-search operations easily breaks when wording changes.

Structured output lets the application describe the desired data shape and convert the response into a Java type. Instead of parsing raw text, services can work with strongly typed getters or accessors.

For example, an application needs to receive a product proposal containing:

- Product name.
- Short summary.
- Estimated price.
- List of benefits.

A Java `record` expresses this contract more clearly than free-form prose. After conversion, the application must still validate the values and verify authorization before saving or taking action.

## 2. Declaring the Target Data Type with a Record

A Java record fits output data well because it represents an immutable set of values with an automatically generated constructor and accessors.

```java
import java.math.BigDecimal;
import java.util.List;

public record ProductBrief(
        String name,
        String summary,
        BigDecimal estimatedPrice,
        List<String> benefits) {
}
```

In this example:

- `name` and `summary` are strings.
- `estimatedPrice` uses `BigDecimal` to avoid binary floating-point rounding errors when representing decimals.
- `benefits` is a list of strings.

A record does not automatically guarantee that values make business sense. The model can still return an empty name, a negative price, an overly long list, or ungrounded information. The data type only enforces shape and value conversion; validation must be performed separately.

If the project uses a Java class instead of a record, you can declare a POJO with constructors, getters/setters, and appropriate Jackson rules. The target type must be compatible with the converter being used.

## 3. Converting Results with ChatClient.entity()

Spring AI `ChatClient` provides the `.entity(...)` method on synchronous call results to map generated model content to the desired Java type.

Example service asking the model to generate product information:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductBriefService {

    private final ChatClient chatClient;

    public ProductBriefService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public ProductBrief createBrief(String productData) {
        return chatClient.prompt()
                .system("""
                        You are an assistant that standardizes product information.
                        Use only the provided data.
                        Do not guess prices or features that are not present in the data.
                        """)
                .user(user -> user
                        .text("""
                              Convert the following product data into structured information:
                              {productData}
                              """)
                        .param("productData", productData))
                .call()
                .entity(ProductBrief.class);
    }
}
```

`entity(ProductBrief.class)` tells Spring AI the target data type. In the standard conversion flow, Spring AI uses an appropriate output converter, generates format instructions for the model, and converts the returned content into an instance of the target type.

This is a synchronous operation: `.call()` executes the model request and `.entity(...)` retrieves the converted result. If you need to keep metadata such as usage or finish reason, use the corresponding response API of your Spring AI version instead of fetching only the entity.

Package names, overloads, and converter behavior may change across Spring AI versions. Check the Javadoc of the dependency in your project before applying.

## 4. What Happens During Conversion?

The process can be pictured in the following steps:

1. The application declares the target class or record.
2. The output converter analyzes the target type and generates format instructions, usually describing the required JSON structure.
3. Spring AI includes the format instructions along with the business request in the prompt.
4. The model generates content in the requested format.
5. The converter reads the response content, parses the data, and maps it into the class or record.
6. The application validates the result against business rules before using it.

```mermaid
flowchart TD
    A[Target class or record] --> B[Output converter generates format instructions]
    C[System instruction and user request] --> D[Build Prompt]
    B --> D
    D --> E[ChatClient calls model]
    E --> F[Model generates structured content]
    F --> G[Converter parses and maps]
    G --> H{Conversion succeeded?}
    H -- No --> I[Handle formatting error]
    H -- Yes --> J[Validate data]
    J --> K{Business-valid?}
    K -- No --> L[Reject or trigger controlled reprocessing]
    K -- Yes --> M[Use DTO in application]
```

The key point is that the converter handles structural conversion. It does not prove that the model-generated content is accurate, business-valid, or backed by a trustworthy source.

## 5. Converting to Nested Classes or Records

A target type can contain nested objects, enums, or lists. Example:

```java
import java.util.List;

public record SupportAnalysis(
        String category,
        String priority,
        String summary,
        CustomerAction customerAction,
        List<String> missingInformation) {

    public record CustomerAction(
            String title,
            String description) {
    }
}
```

The prompt should describe the meaning of each field and the allowed values. For `category` or `priority`, if the value domain is finite, use an enum for stricter control:

```java
public enum SupportPriority {
    LOW,
    NORMAL,
    HIGH,
    URGENT
}
```

When using an enum, the model must return a value that can be mapped accurately. If the provider or converter cannot map an invalid value, conversion may fail. Instruct the model to use exact enum names and still validate the parsed result.

Avoid creating overly deep target types or unnecessary fields. The clearer and leaner the contract, the easier it is for the model to generate matching data and for the application to validate it.

## 6. Converting Lists or Generic Types

For simple types like `ProductBrief`, you can pass `Class<T>`. For generic types such as `List<ProductBrief>`, Java type erasure causes `List.class` to lose element type information. Use `ParameterizedTypeReference` to supply the full target type:

```java
import java.util.List;

import org.springframework.core.ParameterizedTypeReference;

List<ProductBrief> products = chatClient.prompt()
        .user("Create a list of three product proposals from the following data: " + catalogData)
        .call()
        .entity(new ParameterizedTypeReference<List<ProductBrief>>() {});
```

`ParameterizedTypeReference` preserves generic type information at runtime so the converter knows each element should be mapped to `ProductBrief`.

For maps or complex generic structures, specify explicit key/value types and test the converter in the version you are using. Avoid using `Map<String, Object>` everywhere when the application needs a stable contract; a class or record catches type errors earlier.

## 7. Using BeanOutputConverter Directly

When you need finer control over format instructions or want to separate prompt rendering from model invocation, you can use `BeanOutputConverter` directly.

```java
import org.springframework.ai.converter.BeanOutputConverter;

BeanOutputConverter<ProductBrief> converter =
        new BeanOutputConverter<>(ProductBrief.class);

String formatInstructions = converter.getFormat();

String rawContent = chatClient.prompt()
        .user(user -> user
                .text("""
                      Generate product information from the following data:
                      {data}

                      {format}
                      """)
                .param("data", productData)
                .param("format", formatInstructions))
        .call()
        .content();

ProductBrief result = converter.convert(rawContent);
```

`getFormat()` provides the format instructions the converter expects. `convert(...)` parses and maps the output string into the target type. This approach is useful when the application needs to log raw content, control prompt placement directly, or reuse the same converter in multiple places.

For standard tasks, `.entity(ProductBrief.class)` is more concise because Spring AI combines generating format instructions and converting within the `ChatClient` API. `BeanOutputConverter` is a lower-level option when explicit step-by-step control is required.

## 8. Adding Validation to Records

After the converter creates an object, the application needs to validate the data. Jakarta Bean Validation constraints can be placed directly on record components:

```java
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.util.List;

public record ValidatedProductBrief(
        @NotBlank @Size(max = 120) String name,
        @NotBlank @Size(max = 500) String summary,
        @NotNull @DecimalMin("0.0") BigDecimal estimatedPrice,
        @NotEmpty @Size(max = 5) List<@NotBlank String> benefits) {
}
```

Annotations only declare the rules. Calling `.entity(...)` does not mean Bean Validation runs automatically. A service can inject `jakarta.validation.Validator` and validate after conversion:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.util.Set;

public ValidatedProductBrief createAndValidate(String productData) {
    ValidatedProductBrief result = chatClient.prompt()
            .user("Standardize the following product data: " + productData)
            .call()
            .entity(ValidatedProductBrief.class);

    Set<ConstraintViolation<ValidatedProductBrief>> violations =
            validator.validate(result);

    if (!violations.isEmpty()) {
        throw new IllegalArgumentException("Model-generated data is invalid");
    }

    return result;
}
```

The application must include an appropriate Bean Validation implementation, typically provided via Spring Boot's validation dependency. Do not expose internal violation details to users if that information reveals data or system internals.

Beyond Bean Validation, business rules still need checking—such as whether the price falls within an allowed range, the product code exists, the category is valid, and the data belongs to the current tenant.

## 9. Distinguishing DTOs from Persistent Entities

In this lesson, the word `entity` in `.entity(ProductBrief.class)` refers to the target Java type used to map structured output. It does not have to be a JPA `@Entity` or an object persisted in a database.

Use a dedicated DTO or record to receive data from the model:

```text
Model response
      |
      v
ProductBrief DTO / record
      |
      v
Parse and validation
      |
      v
Authorization and business rule checks
      |
      v
Mapping to ProductEntity
      |
      v
Repository persists data
```

Never map an unverified response directly to a JPA entity and save it. The model could fabricate an invalid ID, status, price, or ownership field. The application must determine sensitive fields such as tenant ID, user ID, approval status, and audit metadata on its own.

If persistence is needed, construct the entity from the DTO only after verifying permissions, looking up required references, and checking all constraints. Model-suggested values are merely input candidates for the application to inspect.

## 10. Handling Conversion Errors

Structured output can fail even when the HTTP request to the provider succeeds. Common cases include:

| Error | Possible Cause | Mitigation |
| --- | --- | --- |
| Invalid JSON | Model added explanations, markdown fences, or syntax errors like trailing commas. | Clarify format instructions; inspect redacted raw output. |
| Missing required field | Model did not generate all record properties. | State required fields clearly, add validation, and evaluate the prompt. |
| Type mismatch | Numeric value returned as a string or object returned with wrong structure. | Use explicit target types, format guidance, and test the converter. |
| Invalid enum | Model returned a value outside the enum domain. | List allowed values and handle mapping errors. |
| Truncated response | Output token limit reached or provider stopped generation. | Check finish reason, token limits, and schema size. |
| Empty content | Provider returned an empty response or model did not complete. | Classify the error and retry with limits if the cause is transient. |
| Structurally valid but business-wrong | Model generated plausible-looking values not grounded in the source. | Enforce business validation and cross-check authoritative data. |

Distinguish provider invocation errors from conversion errors. Network, authentication, or rate-limit errors happen at the call layer; parse errors usually happen after a response body is received. Do not retry indefinitely on a recurring JSON/schema failure with the same prompt.

If there is a repair mechanism or retry asking the model to regenerate output, cap the number of attempts and send back only the necessary error details. Never include exception stack traces, internal details, or sensitive data in repair prompts.

## 11. Structured Output Does Not Guarantee Correctness

Successfully converting into a record only proves the data could be mapped into a Java type. It does not prove:

- Whether the values match reality.
- Whether the model has grounding for each field.
- Whether the user is authorized to view or use that data.
- Whether the values comply with policies and business rules.
- Whether the model omitted critical information.

For retrieved data, keep source metadata on the application side and ask the model to return a list of reference IDs. However, the application must verify those sources against server-managed mappings rather than trusting a URL or document ID fabricated by the model.

For critical data such as prices, order statuses, or access permissions, fetch authoritative values from business systems. The model can summarize or explain data, but should not serve as the sole source of truth.

## 12. Testing Structured Output

A test suite should include multiple layers:

| Test Level | Scope |
| --- | --- |
| DTO unit tests | Verify validation, enums, value ranges, and business rules. |
| Converter tests | Convert valid JSON, missing fields, wrong types, unknown enums, and malformed JSON into records. |
| Service tests | Mock `ChatClient` or the model layer to verify the service requests the right target type and handles errors. |
| Integration tests | Test prompts, converters, and a test provider together. |
| Evaluation tests | Measure accuracy and completeness across representative datasets over multiple generations. |

Do not rely on a single fixed response as the measure of model quality. For non-deterministic outputs, evaluate schema validity, field-level accuracy, missing-field rate, source grounding, and business rules. For critical fields, include negative test cases and contradictory inputs.

## 13. Key Takeaways

Spring AI `ChatClient` can convert results into a class or record via `.entity(...)`. The target type defines the data structure; `BeanOutputConverter` helps generate format instructions and parse responses into objects. For generic lists, use `ParameterizedTypeReference` to preserve element type information.

A converter does not replace validation. After mapping, verify Java constraints, business rules, access permissions, and data sources. Use a DTO/record to receive output, and only map to a persistent entity after verification. Structured output makes data easier to process, but does not guarantee the model generates the truth.

## Self-Check Questions

1. Why is converting a response into a record safer and easier to maintain than manually splitting strings?
2. What step does `.entity(ProductBrief.class)` handle in a `ChatClient` call?
3. Why is `ParameterizedTypeReference` needed when converting to `List<ProductBrief>`?
4. What capabilities does `BeanOutputConverter` provide?
5. Why does Bean Validation not run automatically just by calling `.entity(...)`?
6. Why should a model response not be persisted directly into a JPA entity?
