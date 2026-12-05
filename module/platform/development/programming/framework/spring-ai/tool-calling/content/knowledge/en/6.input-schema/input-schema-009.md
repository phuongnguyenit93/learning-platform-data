# Distinguishing Schema Constraints from Runtime Data Validation

In Spring AI tool calling, the input schema describes the data a model needs to send when requesting a tool invocation. The schema helps the model understand field names, data types, required fields, and certain format or value constraints. However, an argument that satisfies the schema can still be invalid under business rules, reference a nonexistent record, or exceed the user's permissions.

Therefore, distinguish two responsibilities:

- **Schema constraints** describe the input contract so the model produces well-structured call requests.
- **Runtime validation** verifies real data, business rules, and access permissions before the application performs the operation.

The schema is a guidance and data-shape layer. The application must still validate data at the execution boundary before calling business services.

## 1. Two Distinct Layers of Control

Suppose an application has a tool to look up inventory by SKU code. The schema asks the model to send a string formatted as a SKU. The model sends **SKU-100**; this value may have the right type and format, yet the product might not exist, might belong to a different tenant, or the user might lack permission to view it.

| Question | Input Schema | Runtime Validation |
| --- | --- | --- |
| Which fields must be sent? | Described via **required** | Checks whether received data is missing fields |
| Is the value the right type? | Declared via **type** | Verified after parsing/binding |
| Does the string match the format? | Can be described with **pattern** | Validated against actual rules |
| Is the quantity within limits? | Can describe **minimum**, **maximum** | Enforced against active business limits |
| Does the SKU exist? | Schema cannot verify stored data | Service queries the data source |
| Is the user authorized to view the SKU? | Schema does not establish trusted identity | Application authenticates and authorizes |
| Is the result still valid at processing time? | Schema has no visibility into system state | Service verifies current state |

For example, **SKU-100** may be syntactically valid yet not exist in inventory. **SKU-101** may exist yet belong to another tenant. Both cases must be handled on the application side.

## 2. What Does the Input Schema Describe?

Schemas are commonly represented with JSON Schema. A schema for an inventory lookup tool might look like this:

~~~json
{
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "description": "SKU code, e.g. SKU-100",
      "minLength": 7,
      "maxLength": 16,
      "pattern": "^SKU-[A-Z0-9]+$"
    },
    "includeWarehouse": {
      "type": "boolean",
      "description": "Whether to include warehouse names in the result"
    }
  },
  "required": ["sku"],
  "additionalProperties": false
}
~~~

Meaning of the components:

- **type** specifies the data type of the object or property.
- **properties** lists valid fields of the object.
- **description** explains a field's meaning so the model produces appropriate values.
- **required** lists the names of fields that must be present in the object.
- **minLength**, **maxLength**, **minimum**, **maximum**, **minItems**, and **maxItems** express basic bounds.
- **pattern** describes a string pattern via regular expression.
- **enum** restricts values to a known set of choices.
- **additionalProperties: false** requires the object to contain no properties outside the declared list, if the schema processor enforces that constraint.

The schema above tells the model that **sku** is a required string formatted starting with **SKU-**, while **includeWarehouse** is an optional boolean. It does not verify that the SKU exists in the database or that the user has permission to inspect that warehouse.

### required Does Not Mean Non-Null

In JSON Schema, **required** requires the property to appear in the object. That is distinct from requiring the property to have a non-null value. For instance, a field can appear with a null value if the schema allows the null type.

~~~json
{
  "type": "object",
  "properties": {
    "note": {
      "type": ["string", "null"]
    }
  },
  "required": ["note"]
}
~~~

In this example, **note** must be present, yet a null value is still accepted. If a field is optional and omitted, the application must define a default. If a field appears with null, the application must handle it explicitly per the data contract. Do not treat an omitted field and null as identical by default.

### enum, pattern, and format

**enum** is useful when a field accepts only a known set of options, for instance:

~~~json
{
  "type": "string",
  "enum": ["AVAILABLE", "OUT_OF_STOCK", "DISCONTINUED"]
}
~~~

**pattern** suits strings with structural conventions such as SKUs, postal codes, or reference codes. **format** can express semantic formats such as **date**, **date-time**, or **email**. However, how strictly format is enforced depends on the JSON Schema validator and its configuration; many systems treat format as an annotation or hint. Never treat format as sole proof that a value has been validated.

## 3. How Spring AI Embeds Schemas into Tool Definitions

For method-declared tools, Spring AI can generate the input schema from parameter types, the method signature, and annotation metadata. Example:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class InventoryTools {

    private final InventoryQueryService inventoryQueryService;

    public InventoryTools(InventoryQueryService inventoryQueryService) {
        this.inventoryQueryService = inventoryQueryService;
    }

    @Tool(
        name = "lookup_inventory",
        description = "Look up inventory by SKU code. Read-only tool."
    )
    public String lookupInventory(
            @ToolParam(
                description = "SKU code to look up, e.g. SKU-100"
            ) String sku,
            @ToolParam(
                description = "Whether to include warehouse names",
                required = false
            ) Boolean includeWarehouse) {

        return inventoryQueryService.lookup(sku, includeWarehouse);
    }
}
~~~

In this example:

- The **String** type of **sku** is used to describe a string value.
- The **Boolean** type of **includeWarehouse** is used to describe a boolean value.
- **@ToolParam** provides descriptions and marks optional parameters.
- **@Tool** provides the tool's name and purpose description.

**@ToolParam** is not a general-purpose business validator. Its attributes supply parameter metadata that Spring AI uses to construct the tool definition. Do not assume that every Bean Validation annotation on a parameter automatically turns into JSON Schema or runs automatically when the callback executes.

When finer control over the schema is needed, the application can supply an explicit schema in **ToolDefinition**, or configure the input type/schema on the corresponding callback. Exact APIs and schema generation capabilities depend on the Spring AI version. Whether generated automatically or declared manually, the application must still validate data at runtime.

## 4. Why Schema Alone Cannot Protect the Application

There are several fundamental limitations:

1. **The model can still generate bad data.** Schemas guide generation, yet not all providers or tool-calling modes enforce every keyword identically.
2. **Schemas cannot query business state.** They do not know whether a SKU exists, what current stock is, or whether an order has been cancelled.
3. **Schemas do not authenticate identity.** A **userId** or **tenantId** sent by the model remains untrusted input data.
4. **Schemas do not replace authorization checks.** A structurally valid value can still point to a resource the user is not permitted to access.
5. **State can change after the tool call is generated.** An item may be in stock when the model generates the request and out of stock when the service executes.
6. **Schemas do not replace side-effect controls.** A type-valid request can still represent an action disallowed in the current workflow.

Even when a provider supports strict mode or constrained tool schemas, the application must still verify inputs, permissions, and business state before execution. Strict mode reduces structural errors, yet it cannot verify a database fact or decide whether a user is authorized on a resource.

## 5. Runtime Validation Workflow

A safe execution workflow can be broken into stages:

~~~mermaid
flowchart TD
    A[Receive tool call] --> B[Parse and bind arguments]
    B --> C{Structurally valid?}
    C -->|No| X[Return safe input error]
    C -->|Yes| D[Validate format and bounds]
    D --> E{Inputs valid?}
    E -->|No| X
    E -->|Yes| F[Get trusted identity and context]
    F --> G{Authorized on resource?}
    G -->|No| Y[Deny access]
    G -->|Yes| H[Check business rules]
    H --> I{Allowed by business rules?}
    I -->|No| Z[Return appropriate business result]
    I -->|Yes| J[Execute service]
    J --> K[Limit and normalize result]
    K --> L[Return tool result]
~~~

### Step 1: Parse and Bind

JSON arguments must be parsed into the data types expected by the callback or tool method. Malformed JSON, unconvertible types, or missing required fields can fail immediately at this step.

The application must handle binding failures in a controlled way. Never assume every string can convert into a number, date, or enum. If a value fails to parse, do not invoke the business service with an arbitrary fallback.

### Step 2: Validate Structure and Format

Check for nulls, empty strings, lengths, regular expressions, numeric bounds, and cross-field relationships. Some constraints may intentionally mirror the schema via Bean Validation or custom validators. That duplication is deliberate: the schema helps the model produce inputs; the server-side validator verifies the actual payload received.

### Step 3: Authentication and Authorization

Obtain user identity from the application's authentication mechanism. Verify permissions on the specific resource and tenant scope before querying or mutating data. Never derive permissions from tool descriptions or model-selected fields.

### Step 4: Validate Business Rules

Verify conditions depending on persisted data and current state, such as product existence, end date not before start date, sufficient sellable stock, or whether the record is in an actionable state.

### Step 5: Execute and Normalize the Result

Invoke the business service only after these checks pass. The result sent back to the model should be concise, factual, and free of sensitive data or unnecessary internal details.

## 6. Example of Data Validation Using Bean Validation

Suppose a SKU must follow **SKU-** followed by 3 to 12 uppercase letters or digits. You can express the rules using an input record:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record SkuQuery(
    @NotBlank
    @Size(min = 7, max = 16)
    @Pattern(regexp = "^SKU-[A-Z0-9]{3,12}$")
    String sku
) {}
~~~

Then invoke **jakarta.validation.Validator** explicitly in the tool or service class:

~~~java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.util.Set;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class InventoryTools {

    private final InventoryQueryService inventoryQueryService;
    private final Validator validator;

    public InventoryTools(
            InventoryQueryService inventoryQueryService,
            Validator validator) {
        this.inventoryQueryService = inventoryQueryService;
        this.validator = validator;
    }

    @Tool(description = "Look up inventory by SKU code.")
    public String lookupInventory(
            @ToolParam(description = "SKU code, e.g. SKU-100") String sku) {

        Set<ConstraintViolation<SkuQuery>> violations =
            validator.validate(new SkuQuery(sku));

        if (!violations.isEmpty()) {
            return "Invalid SKU code. Please provide a code formatted like SKU-100.";
        }

        return inventoryQueryService.lookup(sku);
    }
}
~~~

Here, the validator is called explicitly. The application needs a Bean Validation provider on the classpath so Spring supplies a **Validator** bean; with Spring Boot, use the validation starter matching your project version. Placing **@NotBlank**, **@Size**, or **@Pattern** on a record does not mean Spring AI automatically triggers Bean Validation during tool calls. If you want to use Spring method validation, configure the proper beans, proxies, and validation setup; for tool flows, explicitly verify that the validation step actually runs. Never rely on assumptions.

The returned message is limited to what is needed for the caller to fix the input. Do not leak full **ConstraintViolation** objects, internal class names, or stack traces to the model when those details are unnecessary.

## 7. Validating Business Rules and Access Permissions

Syntactically valid input does not guarantee business validity. For example, **SKU-100** may pass regex validation yet not exist in inventory. The service must query actual state and return the corresponding outcome.

For multi-tenant data, the tenant ID must come from trusted application-supplied context:

~~~java
import org.springframework.ai.chat.model.ToolContext;

@Tool(
    description = "Look up inventory of a SKU in the current tenant."
)
public String lookupInventory(
        @ToolParam(description = "SKU code to look up") String sku,
        ToolContext toolContext) {

    String tenantId =
        (String) toolContext.getContext().get("tenantId");

    return inventoryQueryService.lookupForTenant(sku, tenantId);
}
~~~

The application populates the context from the authenticated login session:

~~~java
import java.util.Map;

return chatClient.prompt()
    .user(question)
    .tools(inventoryTools)
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
~~~

In this example, **tenantId** is not a field in the model's input schema. The application extracts it from the authenticated identity and passes it into execution. The service must still verify permissions on the SKU and tenant under active policies. Never treat **ToolContext** as self-proving that data is authenticated; trustworthiness depends on where the application retrieves values and how it constructs the context.

**ToolContext** is a special context parameter passed by Spring AI into the tool method; it is not a business field for the model to populate in JSON arguments. The schema in this example still only needs to describe **sku**.

## 8. Missing Fields, Null, and Default Values

For optional fields, define clear behavior when:

- The field does not appear in JSON.
- The field appears with value `null`.
- The field appears with an empty string or a default value.
- The field has the wrong type or an out-of-set value.

For instance, an optional **includeWarehouse** flag can default to **false** when omitted. If the field appears as **null**, the application must decide whether to accept null or reject it. Avoid accidentally converting null into false if doing so distorts data semantics.

For required fields, the schema should mark them **required** and runtime code must still check null/blank per application rules. When a field comes from internal data such as tenant ID, user ID, or role, never expose it as a model-supplied field.

## 9. Handling Validation Errors

Not all errors should be handled identically. Distinguish:

| Error Category | Examples | Handling Approach |
| --- | --- | --- |
| Parse/binding | Malformed JSON, unparseable number string | Reject arguments, do not call service |
| Structure/format | Blank SKU, pattern mismatch, negative number | Return guidance to fix input |
| Business | SKU does not exist, warehouse out of stock | Return clear business outcome |
| Authorization | User lacks permission for tenant or product | Deny access without leaking data |
| Infrastructure | Database or inventory API error | Log technical error and apply retry/fallback policy |

Never turn a database error into "SKU does not exist." Doing so misleads both the model and the user about the real state. Likewise, never return raw exceptions, stack traces, SQL queries, or internal configuration details in a tool result. Use an application error handler or Spring AI's configured tool error handling to translate failures into safe, appropriate responses.

## 10. Differences Between Provider Schemas and Application Validators

The tool definition is sent to the provider/model as a contract. A provider may support only a subset of JSON Schema, interpret certain keywords differently, or offer its own strict mode. Therefore:

- Do not assume all providers support full JSON Schema.
- Inspect the actual outgoing schema when switching models or providers.
- Keep schemas simple, easy to generate, and easy to read unless complex constraints are required.
- Verify behavior with the exact Spring AI version and model deployed.
- Keep server-side validation active even when a provider claims schema compliance.

JSON Schema validators and Bean Validation also serve different goals. JSON Schema describes JSON document structure; Bean Validation checks Java objects after binding. They may express overlapping rules, yet neither fully replaces the other. Business rules and authorization usually require dedicated services or policies.

## 11. Test Matrix

Test schemas, validation, and authorization independently:

| Case | Schema/Binding Check | Runtime Check | Expected Result |
| --- | --- | --- | --- |
| Valid format and existing SKU | Arguments have string **sku** field | Service finds record and verifies access | Returns inventory details |
| SKU fails pattern | Schema describes pattern | Validator rejects actual value received | Service is not called |
| Blank SKU | Describes required string | **@NotBlank** or validator rejects | Returns input correction guidance |
| Valid format but nonexistent SKU | Schema remains valid | Service lookup finds nothing | Returns not-found result |
| SKU belongs to another tenant | Schema remains valid | Policy denies access | Does not leak data |
| Optional field omitted | Binding receives absent state | Configured default applied | Consistent behavior |
| Inventory service fails | Schema remains valid | Service raises infrastructure error | Handled as technical failure, never faked as missing data |

Unit tests should verify that validators and services are invoked—or skipped—as expected. Integration tests should verify that the callback receives arguments, context is forwarded, permissions are checked, and results return to the conversation. Contract tests can check published schemas to catch accidental shifts when refactoring method signatures.

## 12. Tool Input Design Checklist

- Schema has clear field names and appropriate data types.
- Required, optional, and null states are clearly distinguished.
- Descriptions include formats, units, and examples where helpful.
- Enums, patterns, and bounds are used only when they reflect real rules.
- User IDs, tenant IDs, roles, and secrets are never exposed as model-decided inputs.
- Runtime validation executes before calling services.
- Services check existence, state, and active business rules.
- Authorization checks permissions on specific resources.
- Errors are categorized and converted into safe responses.
- Tool results include only necessary data.
- Tests cover valid inputs, structural errors, business errors, unauthorized access, and infrastructure failures.

## Key Takeaways

The input schema helps the model understand the expected shape of outgoing data and reduces structural errors. It cannot verify whether data exists, remains valid under current state, or falls within the user's permitted scope. In Spring AI, treat the input schema as a contract between model and application; parse, validate, authorize, and check business rules at runtime before calling services. That is the real protective boundary of your system.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [JSON Schema — Understanding JSON Schema](https://json-schema.org/understanding-json-schema/)
- [Jakarta Bean Validation](https://jakarta.ee/specifications/bean-validation/)
