# Schema Errors, Required Fields, Nulls, and Argument Conversion

In **SPRING_AI_TOOL_CALLING**, the language model does not call a Java method directly. The model sees a tool name, description, and **JSON Schema**; it generates a tool call containing a name and JSON arguments. The Spring AI application locates the corresponding `ToolCallback`, converts those arguments into Java parameters, and then executes the `@Tool` method or business function.

A small mistake—such as a mismatched field name, marking a field required even though the user cannot know the value, passing `null` into an `int` parameter, or sending a JSON string instead of a number—can cause the tool to fail before any business code runs. The model replying "unable to look that up" does not tell you whether the failure occurred in the schema, JSON parsing, mapper, reflection, authorization, or downstream API.

This lesson focuses on **diagnosing at the right layer**, reproducing bugs with tests that require no live LLM, and fixing the tool contract without accidentally weakening validation or authorization. Examples use Spring AI 2.x APIs: `@Tool`, `@ToolParam`, `ToolCallback`, `ToolContext`, `MethodToolCallback`, `FunctionToolCallback`, and `ToolExecutionExceptionProcessor`. Version-specific differences must be verified against your project's actual dependencies.

## 1. Place the Failure on the Execution Path

~~~mermaid
flowchart TD
    U[User sends request] --> CLIENT[ChatClient + ToolCallingAdvisor]
    CLIENT --> DEF[ToolDefinition: name, description, inputSchema]
    DEF --> MODEL[ChatModel selects tool and generates JSON arguments]
    MODEL --> RESOLVE[ToolCallingManager resolves ToolCallback]
    RESOLVE --> PARSE[Parse JSON syntax]
    PARSE --> BIND[Match field names and Java parameter types]
    BIND --> VALIDATE[Application validation and authorization]
    VALIDATE --> EXEC[Method/Function executes]
    EXEC --> CONVERT[Convert tool result to String]
    CONVERT --> CLIENT

    PARSE -- Malformed JSON --> ERR1[JSON error]
    BIND -- Missing/wrong type --> ERR2[Argument binding error]
    VALIDATE -- Rule violated --> ERR3[Business/authorization error]
    EXEC -- Downstream failure --> ERR4[External service error]
~~~

When encountering a stack trace or error result, ask first:

1. **Is the tool name right?** If not, this is a tool resolution issue, not a schema error.
2. **Does the JSON parse?** If not, execution never reached Java type conversion.
3. **Do argument names and data types match the schema/method?** If not, this is a binding/conversion error.
4. **Did arguments convert to Java cleanly yet violate business rules?** This is a validation/domain error.
5. **Did it pass validation and authorization yet fail in REST/SDK calls?** This is an integration error.
6. **Did the method finish running yet the model never got the result?** Inspect the result converter and tool-message protocol.

This classification avoids fixing the wrong layer—such as tweaking a prompt to tell the model "never send null" when the server must enforce null validation before calling an API.

## 2. Three Contracts Must Agree

| Contract Layer | Where Declared | Role |
|---|---|---|
| **Tool definition** | `ToolDefinition.name()`, `description()`, `inputSchema()` | Tells the model the tool name, when to use it, and what fields to send |
| **Java signature / DTO** | `@Tool` method or `FunctionToolCallback.inputType(...)` | Defines the exact types received by the callback |
| **Business validation** | Application service, Bean Validation/validator, authorization | Defines valid values and what the user is permitted to do |

**JSON Schema is not a trustworthy business validator.** It helps the model produce better arguments; a model or provider can still emit invalid or incomplete JSON. Nor do Spring AI and all providers enforce schema constraints identically.

Example tool:

~~~java
public final class OrderTools {

    private final OrderService service;

    public OrderTools(OrderService service) {
        this.service = service;
    }

    @Tool(
        name = "get_order_status",
        description = """
            Look up the status of an order you are authorized to view.
            Use when the user asks what stage an order is in.
            Do not use to modify or cancel an order.
            """
    )
    public OrderStatusResult getOrderStatus(
            @ToolParam(description = "Order ID, e.g. ORD-8F31A2")
            String orderNumber,
            @ToolParam(
                description = "Response language, vi or en",
                required = false
            )
            String language,
            ToolContext context) {

        Actor actor = requireServerActor(context);
        return service.getAuthorizedStatus(
            actor,
            requireOrderNumber(orderNumber),
            normalizeLanguage(language)
        );
    }
}
~~~

`OrderService`, `Actor`, `requireServerActor(...)`, `requireOrderNumber(...)`, and `normalizeLanguage(...)` are application code. The order number comes from the model, while actor/tenant must be supplied by the server via `ToolContext`.

## 3. Inspect the Actual `inputSchema` Instead of Guessing From Annotations

When the model produces bad arguments, the first diagnostic step is inspecting the **exact schema Spring AI sends to the model**, rather than reading Java source code and guessing.

~~~java
OrderTools tools = new OrderTools(orderService);

ToolCallback callback = Arrays.stream(
        ToolCallbacks.from(tools)
    )
    .filter(it -> it.getToolDefinition().name()
        .equals("get_order_status"))
    .findFirst()
    .orElseThrow();

ToolDefinition definition =
    callback.getToolDefinition();

System.out.println(definition.name());
System.out.println(definition.description());
System.out.println(definition.inputSchema());
~~~

Abbreviated sample output illustrating the idea:

~~~json
{
  "type": "object",
  "properties": {
    "orderNumber": {
      "type": "string",
      "description": "Order ID, e.g. ORD-8F31A2"
    },
    "language": {
      "type": "string",
      "description": "Response language, vi or en"
    }
  },
  "required": ["orderNumber"]
}
~~~

The real schema may include additional metadata or structure depending on how Spring AI generates schemas and handles annotations. Do not treat the sample JSON above as an immutable output; snapshot or assert the key parts of `getToolDefinition().inputSchema()`.

Cross-check three things:

1. **Published schema**: what is the model instructed to send?
2. **Actual JSON returned by the model**: what did the model send?
3. **Java signature and mapper**: which names and types is the callback trying to read?

You do not need to write raw prompts or sensitive data into production logs for diagnostics; use redacted JSON fixtures plus the tool name and schema version.

## 4. Distinguish JSON Syntax Errors From Schema Errors

A JSON payload can be **syntactically** invalid:

~~~text
{"orderNumber":"ORD-8F31A2",}
~~~

A trailing comma is illegal in standard JSON. Or:

~~~text
{orderNumber:"ORD-8F31A2"}
~~~

Unquoted keys are not valid JSON either.

Conversely, the following JSON is syntactically valid yet **fails the schema**:

~~~json
{
  "orderNumber": 12345,
  "language": ["vi", "en"]
}
~~~

If the schema specifies `orderNumber` and `language` as strings, this JSON has mismatched types. A model can emit syntactically valid JSON that the method callback still cannot bind to arguments.

| Error Class | Example | Action |
|---|---|---|
| Parsing | JSON missing brace or comma | Check payload/model/provider and parser |
| Shape | Top-level array instead of object | Check JSON Schema `type: object` |
| Property name | `order_number` instead of `orderNumber` | Align contract / field name mapping |
| Requiredness | Missing `orderNumber` | Supply field or ask the user |
| Type | Number/array instead of string | Fix DTO/schema and validation |
| Range/enum | `priority: "critical"` absent from enum | Constrain allowed value domain clearly |
| Domain | Valid order ID format, does not exist | Return safe business error |

Your diagnosis must specify **which layer failed**. Do not lump every error under "model hallucination."

## 5. What Does `required` Mean in JSON Schema?

In JSON Schema, the `required` keyword on **an object** lists **property names that must be present**.

~~~json
{
  "type": "object",
  "properties": {
    "orderNumber": { "type": "string" },
    "language": { "type": "string" }
  },
  "required": ["orderNumber"]
}
~~~

Examples:

~~~json
{"orderNumber":"ORD-8F31A2"}
~~~

Valid under the schema for required field presence.

~~~json
{"language":"vi"}
~~~

Invalid under the schema because `orderNumber` is missing.

However, `required` **only governs key presence**; it does not automatically forbid a `null` value. For instance, the JSON below has the `orderNumber` key with a `null` value:

~~~json
{"orderNumber": null}
~~~

If the schema declares `"type":"string"`, then `null` violates the type. If the schema allows `null`, behavior differs. That is why your tests must **separate "missing key" from "key with null value."**

## 6. Required/Optional in Spring AI

In Spring AI 2.x `@Tool` methods, parameters are **required by default**. You can mark them optional with:

- `@ToolParam(required = false)`.
- Jackson's `@JsonProperty(required = false)`.
- Swagger's `@Schema` with the version-appropriate non-required setting.
- Spring Framework or JSpecify `@Nullable`.

Precedence follows Spring AI's rules; documentation gives `@ToolParam` high priority. When combining multiple annotations that may conflict, do not guess the outcome: **inspect the generated schema**.

Example:

~~~java
@Tool(description = "Search orders with an optional status filter")
public List<OrderSummary> searchOrders(
        @ToolParam(description = "Search keyword")
        String query,
        @ToolParam(
            description = "Status filter, can be omitted",
            required = false
        )
        OrderStatus status) {
    return orderService.search(query, status);
}
~~~

`query` is required; `status` is optional. If the model omits `status`, the method may receive `null` depending on binding and version. Even when optional in the schema, your code must clearly define what `null` means.

**Never mark a field required if the model has no way to know it.** Values like `tenantId`, tokens, user roles, or approval state must come from the server—never ask the model to "guess" them to satisfy a schema.

## 7. Missing Field, Explicit Null, Empty String, and Blank String

Four distinct cases:

| JSON | Interpretation | Recommended Policy |
|---|---|---|
| `{}` | Property absent | Reject if required |
| `{"language":null}` | Property present, value null | Accept only if business logic permits |
| `{"language":""}` | Empty string | Substitute default or reject |
| `{"language":"   "}` | Whitespace only | Trim/normalize, then validate |
| `{"language":"vi"}` | Meaningful value | Validate domain, then process |

Do not write `if (value == null)` and assume every missing-input edge case is covered: empty strings, whitespace-only strings, empty arrays, and empty objects need explicit rules.

In particular, **optional does not mean nullable** in every design. A field may be "allowed to be omitted, but if present must be a valid string." JSON Schema expresses those two constraints independently.

Schema example:

~~~json
{
  "type": "object",
  "properties": {
    "language": {
      "type": "string",
      "enum": ["vi", "en"]
    }
  },
  "required": []
}
~~~

This schema allows `language` to be **omitted**, yet `"language":null` fails type checking.

If you genuinely want to allow `null`:

~~~json
{
  "type": "object",
  "properties": {
    "language": {
      "type": ["string", "null"],
      "enum": ["vi", "en", null]
    }
  }
}
~~~

Do not add `"null"` to a schema just to make tests pass; decide its business meaning and ensure the Java method handles that value safely.

## 8. Avoid Optional Primitives: `null` Cannot Bind to `int`/`boolean`

This is one of the easiest pitfalls with method tools:

~~~java
@Tool(description = "List orders")
public List<OrderSummary> listOrders(
        @ToolParam(required = false)
        int pageSize) {
    return service.list(pageSize);
}
~~~

The model may omit `pageSize` because the schema marks it optional. When binding produces `null` and invokes reflection on a primitive `int` parameter, Java cannot unbox `null` into `int`. Depending on the version, this can raise `IllegalArgumentException` inside `Method.invoke(...)`, potentially bypassing the tool exception processor as expected.

**Solution:** use wrapper types `Integer`/`Boolean`/`Long` for optional parameters, then validate/default explicitly:

~~~java
@Tool(description = "List orders by page")
public List<OrderSummary> listOrders(
        @ToolParam(
            description = "Record count, 1 to 100; omit for 20",
            required = false
        )
        Integer pageSize,
        ToolContext context) {

    Actor actor = requireServerActor(context);

    int effectivePageSize =
        pageSize == null ? 20 : pageSize;

    if (effectivePageSize < 1 ||
        effectivePageSize > 100) {
        throw new InvalidToolInputException(
            "pageSize must be between 1 and 100"
        );
    }

    return service.listAuthorized(
        actor, effectivePageSize
    );
}
~~~

Even if a field is truly required and uses a primitive, still test the model omitting it or sending `null`; never assume the schema prevents it completely. For critical business actions, a DTO with explicit validation is usually easier to maintain than relying on reflection unboxing.

An issue in Spring AI 2.0.0 documented a case where an omitted primitive tool parameter let `IllegalArgumentException` escape rather than wrapping it in `ToolExecutionException`. **Do not generalize that all versions share the same bug or already have the fix**: test behavior on your exact version.

## 9. Type Mismatches: String, Number, Boolean, Enum, Date

The model can emit values whose types differ from what the method expects.

| Java Target | Type-Valid JSON | Invalid / Risky JSON |
|---|---|---|
| `String` | `"ORD-8F31A2"` | `123`, array, object |
| `Integer` | `10` | `"ten"`, `10.8`, object |
| `BigDecimal` | `12.50` (number) | `"twelve"`, boolean |
| `Boolean` | `true` / `false` | `"yes"` or `1` |
| `Status enum` | `"SHIPPED"` | `"shipped now"` if enum does not match |
| `LocalDate` | `"2026-11-27"` (properly formatted string) | `"tomorrow"` without a custom parser |
| `List<String>` | `["A","B"]` | `{"one":"A"}` |
| Nested DTO | object matching fields | escaped JSON string or array |

Some mappers automatically coerce `"42"` into the number `42` depending on Jackson settings. **Do not rely on implicit coercion** for security- or finance-sensitive fields. Define clear contracts and validate business rules after binding.

Date example:

~~~java
@Tool(description = "Schedule an appointment by ISO-8601 date")
public AppointmentResult schedule(
        @ToolParam(description = "Date in yyyy-MM-dd format")
        String date,
        ToolContext context) {

    LocalDate parsed;
    try {
        parsed = LocalDate.parse(
            date, DateTimeFormatter.ISO_LOCAL_DATE
        );
    }
    catch (DateTimeParseException ex) {
        throw new InvalidToolInputException(
            "Date must use yyyy-MM-dd format"
        );
    }

    return service.schedule(
        requireServerActor(context),
        parsed
    );
}
~~~

Accepting `String` and parsing explicitly is a good choice when you need tight control over error messages and time zones. You can accept `LocalDate` directly if your mapper supports it, but still test the exact format the provider sends.

## 10. Enums: Schema Lists Values, Yet Model Sends Another Variant

Example:

~~~java
public enum OrderStatus {
    CREATED, PAID, SHIPPED, DELIVERED
}

@Tool(description = "Filter orders by status")
public List<OrderSummary> filter(
        @ToolParam(description = "Order status")
        OrderStatus status) {
    return service.filter(status);
}
~~~

If the model sends:

~~~json
{"status":"shipped"}
~~~

while the mapper accepts only `SHIPPED`, binding can fail. Do not blindly enable permissive enum coercion and treat every close value as valid.

Approaches to fix:

1. Describe allowed enum values clearly.
2. Verify the generated schema lists the enum values.
3. If the domain uses natural-language variants, write an **adapter** mapping a permitted alias set to the enum.
4. If no match exists, return a structured input error instead of guessing another status.
5. For fields affecting transactions or money, reject unclear values and ask for confirmation.

Example alias normalization in the application service:

~~~java
static OrderStatus parseStatus(String value) {
    if (value == null) {
        throw new InvalidToolInputException(
            "Missing status"
        );
    }

    return switch (value.trim().toUpperCase(Locale.ROOT)) {
        case "CREATED" -> OrderStatus.CREATED;
        case "PAID" -> OrderStatus.PAID;
        case "SHIPPED" -> OrderStatus.SHIPPED;
        case "DELIVERED" -> OrderStatus.DELIVERED;
        default -> throw new InvalidToolInputException(
            "Unsupported status"
        );
    };
}
~~~

This adapter is safe when business logic allows case-insensitive values; never normalize arbitrarily if enum distinctions carry legal or sensitive weight.

## 11. Nested Objects and Collections

When a tool uses nested objects, ensure the schema and Java types describe the **exact same structure**.

Request example:

~~~java
public record Address(
    String city,
    String postalCode
) {}

public record DeliveryQuoteRequest(
    String orderNumber,
    Address destination,
    List<String> services
) {}
~~~

Function-style tool:

~~~java
@Bean
ToolCallback deliveryQuoteTool(
        DeliveryQuoteService service) {

    return FunctionToolCallback
        .builder(
            "estimate_delivery",
            (DeliveryQuoteRequest request) ->
                service.estimate(request)
        )
        .description(
            "Estimate delivery cost for an order and address."
        )
        .inputType(DeliveryQuoteRequest.class)
        .build();
}
~~~

Type-valid input:

~~~json
{
  "orderNumber": "ORD-8F31A2",
  "destination": {
    "city": "Da Nang",
    "postalCode": "550000"
  },
  "services": ["STANDARD", "EXPRESS"]
}
~~~

Common failures:

- `destination` is sent as the string `"Da Nang"` instead of an object.
- `services` is a single string `"EXPRESS"` instead of an array.
- `postalCode` is emitted as a number, stripping leading zeros.
- A required nested field is marked optional or vice versa.
- A DTO record has constructors or annotations not recognized by the configured mapper.
- The model sends unexpected properties that the mapper silently ignores.

Do not try to work around this with an unconstrained `Map<String,Object>` when the workflow needs a stable contract. Concrete DTOs make testing nested schemas and validation much cleaner.

## 12. Extra Fields and `additionalProperties`

Suppose the schema has only `orderNumber` and `language`. Yet the model returns:

~~~json
{
  "orderNumber": "ORD-8F31A2",
  "language": "vi",
  "tenantId": "tenant-b",
  "debug": true
}
~~~

If the mapper ignores unknown fields, the method may still run, leading developers to think the schema blocked those fields. If the mapper rejects unknown properties, a mapping exception occurs.

For sensitive business tools:

- Inspect `additionalProperties` in the generated schema.
- Verify the policy for accepting or rejecting extra fields at the **application boundary**.
- Never treat `tenantId`, roles, or tokens sent by the model as authentication/authorization data.
- If augmentation is needed, use a dedicated augmentation tool with a separate contract; never merge arbitrary model-supplied fields into service input.
- Test both unknown fields and near-miss keys like `orderID` or `order_id`.

**Do not assume field-naming annotations automatically update every binding path.** A JSON Schema whose property names differ from Java method parameter names can desynchronize the parser and reflection; verify with a callback test.

## 13. Java Parameter Names and Compiler `-parameters`

For method tools, Spring AI must map JSON object keys to Java parameters. If parameter names are absent from bytecode metadata due to compiler or reflection settings, the schema may show generic names or fail to match as expected. In Java, preserving real parameter names for reflection generally requires compiling with the `-parameters` flag.

Method example:

~~~java
@Tool(description = "Calculate shipping cost")
public Quote quote(String postalCode, Integer quantity) {
    return service.quote(postalCode, quantity);
}
~~~

The model needs to generate:

~~~json
{
  "postalCode": "550000",
  "quantity": 2
}
~~~

If the callback looks for `arg0`/`arg1` in JSON instead, binding breaks.

### Gradle

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
~~~

### Maven

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <parameters>true</parameters>
  </configuration>
</plugin>
~~~

When diagnosing:

1. Check whether the Java compiler emitted parameter metadata.
2. Print `method.getParameters()[i].getName()` in a test.
3. Inspect `definition.inputSchema()`.
4. Call `ToolCallback.call(...)` directly with JSON using the exact keys.
5. For methods in external dependencies whose compiler flags you cannot control, consider a DTO/function tool wrapper with an explicit contract.

There is no need to overhaul the entire build system over one tool error; check metadata and versions first.

## 14. `FunctionToolCallback` and `MethodToolCallback` Have Different Binding Errors

Both implement `ToolCallback`, yet accept arguments differently.

| Type | Input Style | What to Inspect |
|---|---|---|
| `MethodToolCallback` | Parameters of a Java method | Parameter names, ordering, wrappers/primitives, reflection |
| `FunctionToolCallback` | Single input type / DTO of a function | JSON ↔ DTO, record/class constructors, nested fields |
| Custom `ToolCallback` | Raw JSON String and context directly | Parser/custom validation owned by the application |

`FunctionToolCallback`:

~~~java
public record InventoryQuery(
    String sku,
    Integer maxResults
) {}

@Bean
ToolCallback inventoryTool(InventoryService inventory) {
    return FunctionToolCallback.builder(
            "lookup_inventory",
            (InventoryQuery query) ->
                inventory.lookup(query)
        )
        .description("Look up inventory by SKU")
        .inputType(InventoryQuery.class)
        .build();
}
~~~

`MethodToolCallback` built from a method:

~~~java
Method method = ReflectionUtils.findMethod(
    OrderTools.class,
    "getOrderStatus",
    String.class,
    String.class,
    ToolContext.class
);

MethodToolCallback callback = MethodToolCallback.builder()
    .toolDefinition(
        ToolDefinitions.builder(method)
            .description("Look up order status")
            .build()
    )
    .toolMethod(method)
    .toolObject(orderTools)
    .build();
~~~

For `MethodToolCallback`, `toolObject` must be supplied for instance methods, whereas static methods need no instance. `ToolContext` is a special parameter excluded from the model-facing JSON Schema.

Do not use `Optional`, `CompletableFuture`, `Future`, `Mono`, `Flux`, or functional types as method tool parameters or return types and expect the framework to serialize them like synchronous DTOs. Spring AI has documented limitations with those types; use wrapper/nullable types or appropriate adapters.

## 15. DTO Record and Constructor Deserialization Errors

A Java `record` is usually ideal as a function tool input, yet code can still fail if:

- JSON keys do not match record component names.
- A DTO has a nested record, yet JSON omits the parent object.
- Jackson does not know how to deserialize a custom type.
- Date/time fields lack the needed module or format.
- A customized mapper uses a naming strategy that differs from the tool contract.
- Input contains a number outside the Java type's range, e.g., an oversized `long`.
- Required fields in the generated schema differ from what the constructor or service expects.

Example:

~~~java
public record TransferRequest(
    String sourceAccount,
    String destinationAccount,
    BigDecimal amount
) {}
~~~

Fields must be validated by the service before any real transaction runs. Structurally valid JSON such as:

~~~json
{
  "sourceAccount": "A-001",
  "destinationAccount": "B-009",
  "amount": -100.00
}
~~~

deserializes cleanly yet is **business-invalid**. Never confuse "mapping passed" with "transfer permitted."

For tools with side effects, currency validation, idempotency, and per-account authorization must reside on the server. Choosing a default `amount` when missing is a dangerous design.

## 16. Bean Validation Does Not Automatically Replace Tool Argument Validation

Jakarta Validation annotations help declare rules:

~~~java
public record SearchQuery(
    @NotBlank
    String query,
    @Min(1)
    @Max(100)
    Integer limit
) {}
~~~

However, do not assume Spring AI automatically triggers validation like Spring MVC `@RequestBody @Valid` across every `ToolCallback.call(...)` path. To be certain, invoke the validator explicitly or enforce rules in the application service:

~~~java
public List<SearchResult> searchAuthorized(
        SearchQuery input,
        Actor actor) {

    Set<ConstraintViolation<SearchQuery>> violations =
        validator.validate(input);

    if (!violations.isEmpty()) {
        throw new InvalidToolInputException(
            "Invalid search parameters"
        );
    }

    authorization.requireCanSearch(actor);
    return repository.search(
        actor.tenantId(),
        input.query(),
        input.limit()
    );
}
~~~

Note: an optional `limit` left as `null` will not fail `@Min(1)` as if a value were present. Choose a default before validating or use appropriate validation groups.

**Validation and authorization must fail closed.** When `ToolContext` lacks an actor, never "allow it anyway because the model picked the right tool."

## 17. `ToolContext` Is Not a Field in JSON Arguments

When testing missing-field failures, avoid confusing `ToolContext` with model-supplied JSON fields.

~~~java
@Tool(description = "View order status")
public OrderStatusResult getStatus(
        String orderNumber,
        ToolContext context) {

    Actor actor = requireActor(context);
    return service.getStatus(actor, orderNumber);
}
~~~

The model should send:

~~~json
{"orderNumber":"ORD-8F31A2"}
~~~

Not:

~~~json
{
  "orderNumber":"ORD-8F31A2",
  "context": {
    "actor":"admin",
    "tenantId":"tenant-b"
  }
}
~~~

On the server:

~~~java
Actor actor = actorFactory.fromAuthentication(authentication);

String answer = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .toolContext(Map.of("actor", actor))
    .call()
    .content();
~~~

`ToolContext` is not sent to the model as a JSON Schema field. A `Missing authenticated actor` error must never be "fixed" by putting `tenantId` in `@ToolParam`; fix the server-side context propagation instead.

## 18. Distinguish Returned Errors From Thrown Exceptions

A callback can fail before the method runs, inside the method, or while serializing its output. How errors surface depends on the Spring AI version, callback implementation, and processor configuration.

In Spring AI 2.x:

- When tool execution throws an exception, the framework provides `ToolExecutionException` and `ToolExecutionExceptionProcessor`.
- The processor can convert the error into a tool result for the model to handle or propagate the exception to the caller.
- Not every parsing, binding, or reflection failure enters the same processor by default; failures before method invocation may behave differently from failures inside the method body.
- `DefaultToolExecutionExceptionProcessor` has specific policies for `RuntimeException` and other errors; verify against your version and configuration.

Therefore, when writing error handling, **do not just catch `ToolExecutionException`** and declare all schema failures handled. Explicitly test `callback.call(...)` on your exact version with missing and wrong-type payloads.

### Two Error Response Strategies

1. **Fail to caller:** permission errors, unrecoverable system errors, or schema misconfigurations; return a safe HTTP/application error.
2. **Structured recoverable tool error:** fixable input errors giving the model or user a chance to supply the missing field, within a bounded retry budget.

Example safe error result:

~~~json
{
  "ok": false,
  "code": "INVALID_TOOL_ARGUMENT",
  "field": "orderNumber",
  "message": "Order ID must match format ORD-..."
}
~~~

Never put stack traces, raw SQL, credentials, customer data, or internal payloads into tool results. Even when an error is returned to the model, the model still cannot grant itself permissions.

## 19. Diagnose With a Decision Table

| Symptom | Likely Cause | First Check |
|---|---|---|
| Model does not call tool | Vague tool description, tool not registered | `getToolDefinition()` and `.tools(...)` |
| "No tool found" | Different tool name, resolver/allowlist | Tool name and request callback list |
| JSON parse error | Arguments are not valid JSON | Save redacted fixture, check syntax |
| Java field is always `null` | JSON key differs from parameter name | Generated schema and parameter metadata |
| "Missing required field" | Schema marks field required, model lacks data | `required` flag and prompt/user input |
| `IllegalArgumentException` on invoke | `null` passed to primitive or mismatched type | Method signature and JSON payload |
| `InvalidFormatException` | Wrong enum/date/number format | Target type and Jackson configuration |
| `MismatchedInputException` | Wrong array/object/string shape | Nested DTO and schema |
| Unexpected default values | Mapper ignored field or primitive default applied | DTO constructor, mapper, service |
| Tool runs but returns wrong tenant | Authorization bug, not schema | Actor from `ToolContext`, repository filter |
| Tool returns raw error to model | Unsafe error processor/mapping | Exception message, redaction |
| `ChatClient.stream()` fails mid-stream | Partial tool-call arguments processed early or publisher cancelled | Streaming path and complete tool calls |
| Tool result fails to serialize | Unsupported return type / converter failure | Result converter and DTO output |

Jackson exception names may appear wrapped inside other exceptions; inspect the **cause chain** safely rather than only the outermost message.

## 20. Layer-by-Layer Reproduction Workflow

A repeatable debugging workflow:

1. **Pin the environment:** Java version, Spring AI version, provider/model, mapper configuration, and compiler flags.
2. **Record tool identity:** name, description, and schema version; verify the tool is attached to the request.
3. **Extract failing JSON with sensitive data removed:** preserve shape, types, and field names; replace secrets with fixtures.
4. **Check JSON syntax:** parse with an independent JSON parser.
5. **Check JSON Schema:** required fields, types, enums, nested objects, and additional properties.
6. **Call `ToolCallback` directly:** eliminate model variance to isolate binding.
7. **Place a spy on the service:** determine whether the method ran and what types/values it received.
8. **Check authorization and validation:** did failure occur after binding?
9. **Check output converter:** is the result serialized accurately and safely?
10. **Add a regression test:** keep the failing payload as a fixture after fixing.

These steps are usually much faster than tweaking prompts at random and calling the model repeatedly.

## 21. Test `ToolCallback` Directly Without an LLM

This is the single most important way to separate framework binding bugs from model JSON generation errors.

~~~java
@ExtendWith(MockitoExtension.class)
class OrderToolsCallbackTest {

    @Mock
    OrderService orderService;

    private ToolCallback callback;
    private Actor actor;

    @BeforeEach
    void setup() {
        OrderTools tools = new OrderTools(orderService);

        callback = Arrays.stream(
                ToolCallbacks.from(tools)
            )
            .filter(it -> it.getToolDefinition()
                .name().equals("get_order_status"))
            .findFirst()
            .orElseThrow();

        actor = new Actor("user-1", "tenant-a");
    }

    @Test
    void validArgumentsCallService() {
        when(orderService.getAuthorizedStatus(
                eq(actor), eq("ORD-8F31A2"), eq("vi")))
            .thenReturn(new OrderStatusResult(
                "ORD-8F31A2", "SHIPPED"
            ));

        callback.call(
            """
            {"orderNumber":"ORD-8F31A2","language":"vi"}
            """,
            new ToolContext(Map.of("actor", actor))
        );

        verify(orderService).getAuthorizedStatus(
            actor, "ORD-8F31A2", "vi"
        );
    }
}
~~~

`Actor`, `OrderStatusResult`, `OrderService`, and helper methods on `OrderTools` must be defined consistently in your test project; this snippet does not replace a compiling test in your repository. The goal is confirming `callback.call(String, ToolContext)` exercises the exact parse/bind path Spring AI uses when the model invokes the tool.

For negative tests, **avoid hardcoding every exact exception type** if the project has not pinned its version: some versions throw the underlying exception while others wrap it in `ToolExecutionException`. Assert the invariant that the service is not invoked on invalid inputs, and confirm the exact exception class against your actual dependencies.

## 22. Matrix Tests for Missing, Null, and Wrong-Type Inputs

Create cases with distinct inputs:

| Case | JSON Arguments | Expected at Business Boundary |
|---|---|---|
| Valid required | `{"orderNumber":"ORD-8F31A2"}` | Runs using default language |
| Missing required | `{}` | Business service is not invoked |
| Null required | `{"orderNumber":null}` | Rejected |
| Empty required | `{"orderNumber":""}` | Rejected |
| Blank required | `{"orderNumber":"   "}` | Rejected |
| Wrong type | `{"orderNumber":100}` | Rejected or normalized per explicit policy |
| Optional missing | `{"orderNumber":"ORD-8F31A2"}` | Uses default for language |
| Optional explicit null | `{"orderNumber":"ORD-8F31A2","language":null}` | Accepted only per defined policy |
| Optional wrong type | `{"orderNumber":"ORD-8F31A2","language":[]}` | Rejected |
| Extra field | `{"orderNumber":"ORD-8F31A2","role":"admin"}` | Must not escalate privileges |
| Nested mismatch | `{"destination":"Da Nang"}` | Rejected when destination is an object |
| Enum mismatch | `{"status":"SHIP NOW"}` | Rejected or mapped via explicit contract alias |

Assert at two levels:

- **Schema-level test:** does the JSON match the published definition?
- **Runtime-level test:** do the callback and service handle inputs safely and accurately?

A test may prove "the backend did not execute" without proving the framework emitted a clean message; also verify the error contract if the product relies on model self-recovery.

## 23. Test JSON Schema Without Full-String Equality

Comparing `inputSchema()` as a raw string creates brittle false failures when property order or formatting changes. Parse into a `JsonNode` and assert key structural properties:

~~~java
@Test
void toolSchemaMarksRequiredCorrectly() throws Exception {
    ToolDefinition definition =
        callback.getToolDefinition();

    JsonNode root = new ObjectMapper()
        .readTree(definition.inputSchema());

    assertThat(root.path("type").asText())
        .isEqualTo("object");

    List<String> required = new ArrayList<>();
    root.path("required").forEach(node ->
        required.add(node.asText())
    );

    assertThat(required).contains("orderNumber");
    assertThat(required).doesNotContain("language");
    assertThat(root.path("properties").has("orderNumber"))
        .isTrue();
}
~~~

Additional assertions to include:

- `ToolContext` does not appear in `properties`.
- Required fields remain marked properly after annotation changes.
- Enum values and field types did not shift unintentionally.
- Sensitive fields like `tenantId` or tokens are not exposed.
- Nested input DTOs retain expected types and required flags.
- Tool name and description were not lost during refactoring.

When intentionally changing a schema, update contract tests and evaluate the impact on models/providers together.

## 24. Test Null Primitives as a Dedicated Regression

Add a dedicated test ensuring Java signature edits do not reintroduce the bug:

~~~java
@Tool(description = "Search orders")
public List<OrderSummary> find(
        @ToolParam(required = false)
        Integer limit) {

    int safeLimit = limit == null ? 20 : limit;

    if (safeLimit < 1 || safeLimit > 100) {
        throw new InvalidToolInputException(
            "Invalid limit"
        );
    }

    return service.find(safeLimit);
}
~~~

Test:

~~~java
@Test
void absentOptionalLimitUsesDefault() {
    ToolCallback callback = Arrays.stream(
            ToolCallbacks.from(new SearchTools(service))
        )
        .filter(it -> it.getToolDefinition()
            .name().equals("find"))
        .findFirst()
        .orElseThrow();

    callback.call("{}");

    verify(service).find(20);
}
~~~

For production code, also test `{"limit":null}`, `{"limit":0}`, `{"limit":101}`, and `{"limit":"large"}`. If specific behavior is desired on null, implement it explicitly in the method or adapter instead of relying on primitive defaults.

This test should also fail if someone refactors `Integer` back to `int` without updating the schema and validation.

## 25. Streaming and Partial Tool-Call Fragments Are Not Complete JSON

When using `chatClient.stream()`, some providers send argument fragments chunk by chunk:

~~~text
part 1: {"order
part 2: Number":"ORD
part 3: -8F31A2"}
complete: {"orderNumber":"ORD-8F31A2"}
~~~

An individual chunk is often invalid JSON. **Never call `ToolCallback.call(...)` on a fragment** or deserialize individual deltas as complete calls.

Spring AI 2.x provides `ToolCallPart` and `StreamingParts` to distinguish partial tool-call arguments. `ToolCallingAdvisor` executes only once a complete tool call arrives per the model/provider protocol.

If orchestrating streaming manually, you must:

1. Accumulate fragments by matching **tool call ID**.
2. Never mix arguments from different tool calls in the same response.
3. Wait for the completion event defined by the provider/framework.
4. Once complete JSON is assembled, validate/bind and execute.
5. Attach `ToolResponseMessage` with the matching ID and order.
6. Avoid writing sensitive raw arguments to default telemetry.

An "Unexpected end-of-input" error may stem from parsing a **partial chunk**, rather than the model intentionally sending truncated JSON.

## 26. Observe Errors Without Exposing Data

When production encounters argument errors, log minimal metadata:

~~~text
toolName=get_order_status
toolCallId=<opaque-id>
schemaVersion=v3
failureStage=BINDING
failureCode=ARGUMENT_TYPE_MISMATCH
field=orderNumber
expectedType=string
actualType=number
model=provider/model-family
traceId=<opaque-trace-id>
~~~

Avoid logging:

~~~text
rawPrompt=<user content>
rawToolArguments=<PII, tokens, addresses>
rawToolResult=<business data>
stackTrace=<uncontrolled internals>
~~~

In Spring AI, the tool observation is named `spring.ai.tool`; exporting arguments and results as span attributes is typically disabled by default for sensitivity. Never enable raw tracing to fix an issue without redaction, access controls, and retention policies.

Define low-cardinality failure codes: `JSON_PARSE_ERROR`, `MISSING_REQUIRED`, `NULL_REQUIRED`, `TYPE_MISMATCH`, `ENUM_INVALID`, `VALIDATION_FAILED`, and `AUTHORIZATION_DENIED`. Never use raw user input values as metric tags.

## 27. Troubleshooting Checklist

- [ ] Confirmed Spring AI version, model/provider, and `call()`/`stream()` mode.
- [ ] Know the exact tool name, `inputSchema()`, and Java signature running.
- [ ] Validated JSON syntax independently of the model.
- [ ] Distinguished missing key, explicit `null`, empty string, and blank string.
- [ ] Required/optional flags are generated properly from annotations without conflicts.
- [ ] No optional primitive `int`/`boolean` parameters that could receive `null` when omitted.
- [ ] Verified enum, number, date, array, and nested DTO shapes.
- [ ] Checked Java parameter names and compiler `-parameters` for method tools.
- [ ] Verified `ToolContext` originates from the server, never from model arguments.
- [ ] Verified Bean Validation and authorization execute in the application service.
- [ ] Separated callback binding failures from REST/SDK/domain failures.
- [ ] No stack traces, secrets, or raw PII sent in tool errors/results.
- [ ] Direct `ToolCallback.call(...)` tests cover valid, missing, null, and wrong-type inputs.
- [ ] Contract tests parse `inputSchema()` instead of full-string comparisons.
- [ ] Streaming never executes partial tool-call arguments.
- [ ] Retry counts, timeouts, and tool-call limits prevent infinite self-correction loops.
- [ ] Write tools enforce proper authorization, confirmation, and idempotency.
- [ ] Added a regression fixture after fixing and verified on the active dependency version.

## References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `@ToolParam`, JSON Schema, `ToolCallback`, `ToolContext`, `MethodToolCallback`, `FunctionToolCallback`, limits, and exception handling.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): tool loop, results, errors, and sync/streaming paths.
- [Spring AI 2.1 — Tool Specification Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/reference.html): schema generation, required/optional, annotations, and versioned tool contracts.
- [JSON Schema — Understanding JSON Schema](https://json-schema.org/understanding-json-schema/): object `required`, nullable types, arrays, enums, and validation.
- [Jackson — Databind](https://github.com/FasterXML/jackson-databind): mapping JSON objects to Java types, mismatch/invalid-format errors.
- [Java Reflection — Parameter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/reflect/Parameter.html): parameter metadata, bytecode names, and reflection.
- [Spring AI issue #6723](https://github.com/spring-projects/spring-ai/issues/6723): report of missing primitive tool parameters in Spring AI 2.0.0 causing `IllegalArgumentException`; verify fix status on your project's version.

**Key takeaway:** distinguish **the schema guiding the model**, **the JSON the model actually produces**, **the Java types the callback receives**, and **application validation**. `required` does not mean non-`null`, `optional` does not mean primitives accept `null`, and JSON-to-Java mapping succeeding does not mean execution is authorized. The most reliable debugging approach is reading the generated schema, reproducing the JSON against `ToolCallback.call(...)`, and checking service invariants before changing prompts or upgrading versions.
