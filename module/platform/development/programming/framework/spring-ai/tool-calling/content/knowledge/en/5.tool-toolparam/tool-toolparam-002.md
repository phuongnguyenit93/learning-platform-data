# Writing Descriptions That State Functionality, Usage Conditions, and Limitations

When Spring AI exposes a Java method to a language model, the tool's name and description become part of the contract that the model uses to decide whether to call that tool. The model cannot see the developer's full intent. It relies on the tool name, tool description, and parameter schema sent in the request to distinguish between similar capabilities.

Therefore, a good description must clearly state what the tool does, when it should be used, and what its limitations are. Parameter descriptions also need to explain the data the application expects, such as identifiers, units, time formats, or valid value sets. `@Tool` and `@ToolParam` allow placing this information right next to the Java method and its parameters.

Descriptions help the model select tools and construct appropriate requests; they do not enforce business rules, authenticate users, or guarantee the model will always choose correctly. The application must still validate inputs, verify access permissions, and enforce business conditions when the callback executes.

## What Does the Model Need to Know Before Calling a Tool?

A tool definition typically provides three groups of information:

| Component | Question to Answer | Example |
|---|---|---|
| Tool name | Which capability is this? | `getOrderStatus` |
| Tool description (`@Tool`) | What does the tool do, when should it be used, and what does it not handle? | Look up the current order status; use when the user asks about the progress of an existing order; does not update or cancel orders. |
| Parameter schema and descriptions (`@ToolParam`) | Which arguments are needed, and what are their meanings and formats? | `orderId` is the system-assigned order ID, not the buyer's name. |

The tool description helps the model choose among tools. Parameter descriptions help the model populate each field accurately after selecting the tool. These two parts complement each other; do not cram all details into one long tool description while leaving parameters with only technical names.

For example, in an e-commerce application with `getOrderStatus`, `searchProducts`, and `cancelOrder`, the phrase "Process order" is far too generic. The model cannot tell whether the tool reads status, searches products, or cancels a transaction. A description stating the specific action and usage conditions reduces ambiguity.

## Writing Descriptions for `@Tool`

In Spring AI, `@Tool` marks a method that can be exposed as a tool. You can declare the name and description in the annotation, for example:

```java
@Tool(
    name = "getOrderStatus",
    description = """
        Look up the current status of an order.
        Use when the user asks about processing or delivery progress of an existing order.
        Only reads status and last updated timestamp; does not modify, cancel,
        or create orders.
        """
)
public OrderStatusView getOrderStatus(
        @ToolParam(description = "System-assigned order ID") String orderId) {
    return orderQueryService.getStatus(orderId);
}
```

This example uses a Java text block for readability. If the project's Java version or code formatting style does not support text blocks, use regular strings. Check the annotation attributes and framework behavior against the Spring AI version your project uses.

A useful tool description usually has four parts:

1. **Functionality:** start with a verb and clearly name the object being handled, such as "Look up order status" or "Search products by name and price range."
2. **Usage conditions:** describe the type of question or need the tool addresses, such as "Use when the user asks about the status of an existing order."
3. **Scope:** state the type of data or objects the tool operates on, such as "Searches only within the active product catalog."
4. **Limitations:** explicitly state actions the tool does not perform or conditions where it is inappropriate, such as "Does not update inventory or create orders."

Not every description needs four separate sentences. For a simple tool, one or two sentences may suffice. The goal is to help the model distinguish the tool from other options using concrete facts, not to write a long essay.

### Comparing Vague and Actionable Descriptions

| Poor Description | Issue | Clearer Description |
|---|---|---|
| `Process order` | Does not clarify whether the action is read or write. | `Look up the current status of an order by order ID.` |
| `Find data` | Does not specify data type or usage conditions. | `Search active products by name keyword and price range.` |
| `Update account` | Does not state which fields are modified or what the limits are. | `Update the default shipping address of the current account; does not change email or credentials.` |
| `Check delivery` | Does not specify which ID is required or what data is returned. | `Look up the latest transit milestones for an order already handed over to the carrier.` |

### Setting Boundaries Between Similar Tools

When multiple tools have similar names or functions, descriptions must highlight the distinction. For example:

```java
@Tool(
    name = "getOrderStatus",
    description = "Look up the current processing status of an order by order ID. "
            + "Use for questions about whether the order is confirmed, being prepared, or completed. "
            + "Does not return detailed shipping transit routes."
)
public OrderStatusView getOrderStatus(
        @ToolParam(description = "System-assigned order ID") String orderId) {
    return orderQueryService.getStatus(orderId);
}

@Tool(
    name = "getShipmentTracking",
    description = "Look up transit milestones and estimated delivery time "
            + "for an order already handed over to the carrier. "
            + "Use when the user asks about shipment location or delivery progress; "
            + "does not change order status."
)
public ShipmentTrackingView getShipmentTracking(
        @ToolParam(description = "Tracking number issued by the carrier") String trackingNumber) {
    return shipmentQueryService.getTracking(trackingNumber);
}
```

Here, the first tool handles business-level order status; the second handles shipping transit details. Explicitly stating this difference helps the model select the right capability far better than two descriptions that both say "Check order."

## Writing Parameter Descriptions with `@ToolParam`

`@ToolParam` adds meaning to each parameter the model must provide. A parameter description should help answer:

- What does the value represent in business terms?
- Where does the value come from, or what identification rule does it follow?
- What format, unit, time zone, or accepted set of values applies?
- Under what circumstances can this field be omitted?

Example:

```java
@Tool(
    name = "searchProducts",
    description = "Search active products by name and price range. "
            + "Use when the user wants to explore or compare products; "
            + "does not create orders."
)
public List<ProductSummary> searchProducts(
        @ToolParam(description = "Product name keyword; not a SKU code") String keyword,
        @ToolParam(description = "Minimum price, in VND") BigDecimal minPrice,
        @ToolParam(description = "Maximum price, in VND") BigDecimal maxPrice) {
    return productService.search(keyword, minPrice, maxPrice);
}
```

The `minPrice` and `maxPrice` descriptions specify the currency unit. Without stating the unit, the model might generate values in another currency or misunderstand the scale. For date/time parameters, state the format and time zone; for enums, explain the meaning of each value if the technical names are not self-explanatory.

Avoid descriptions that merely repeat the variable name. "Minimum price" is more helpful than "minPrice is minPrice." If a parameter has special business rules, describe those rules briefly and still validate them in the execution code.

## Required, Optional Parameters, and Null Values

In the current Spring AI API, `@ToolParam` has a `required` attribute; the default is `true`. When a parameter can be omitted, you can declare `required = false` and clearly describe when it may be skipped. Verify the annotation signature of your project's release line if using a different version.

```java
@Tool(
    name = "searchProducts",
    description = "Search active products by keyword and optional filters."
)
public List<ProductSummary> searchProducts(
        @ToolParam(description = "Product name or feature keyword") String keyword,
        @ToolParam(
            description = "Maximum price in VND; omit if the user did not state a budget",
            required = false
        ) BigDecimal maxPrice) {

    return productService.search(keyword, maxPrice);
}
```

When designing optional parameters, distinguish three situations:

| Situation | Meaning | Application Handling |
|---|---|---|
| Required field | Without a value, the request cannot be fulfilled. | Mark as required and reject if the data is missing. |
| Optional field omitted | The user did not specify a filter or does not need that condition. | Apply a default value or skip the filter according to defined rules. |
| Field sent with null value | The field is present in the payload, but its value is absent. | Explicitly define whether null is treated like omission or as invalid data. |

`required = false` describes optionality in the schema. It does not determine Java default values, does not guarantee every provider sends the same representation for missing fields versus null fields, and does not replace null checks inside the method. Design parameter types and missing-value handling to match the converter, schema, and Spring AI version in use.

For optional parameters, consider:

- If the field is omitted, could the method execute an overly broad query? Is a default limit needed to avoid returning too much data?
- If two parameters must appear together, does the application validate that relationship? For example, `minPrice` must not exceed `maxPrice`.
- If a null field means something different from a missing field, can the schema or DTO represent that distinction?
- Should one tool be split into two simpler tools if too many optional parameters make it hard for the model to construct arguments?

## Naming Tools and Parameters

A name is a brief signal helping the model recognize a function; the description provides fuller context. Use names that are specific, stable, and unique within the tool set provided for a request.

| Recommended | Avoid | Reason |
|---|---|---|
| `getOrderStatus` | `processOrder` | The first clearly indicates reading status; the second is ambiguous between read and write. |
| `searchProducts` | `doSearch` | The first specifies the object being searched. |
| `cancelOrder` | `updateOrder` | The first states the exact action with business impact. |
| `trackingNumber` | `value` | The first specifies the type of identifier to pass. |

When you need to keep the contract stable across Java method renames, declare `name` explicitly in `@Tool`. Names sent to a model provider may be subject to specific character or length rules; check your provider's and Spring AI version's limits instead of assuming all providers share the same rules.

Do not use names or descriptions to embed per-user dynamic data, API keys, credentials, secret prompts, or private data. Tool definitions are typically sent to the model provider as part of the conversation request. Include only the information needed for the model to understand how to use the tool.

## Descriptions Do Not Replace Validation and Authorization

This is the most critical boundary when writing tools for business systems.

Suppose a description says "Only looks up orders belonging to the current user." This sentence helps the model understand the scope, yet the model could still send an `orderId` belonging to another account. The method must retrieve user identity from trusted context passed in by the application, and the service must verify permissions on that specific order.

```java
@Tool(
    name = "getMyOrderStatus",
    description = "Look up the status of an order belonging to the current user's account. "
            + "Use when the user asks about progress on an existing order; "
            + "does not query other accounts' orders and does not modify data."
)
public OrderStatusView getMyOrderStatus(
        @ToolParam(description = "System-assigned order ID") String orderId,
        ToolContext toolContext) {

    String userId = (String) toolContext.getContext().get("userId");
    return orderQueryService.findStatusForUser(orderId, userId);
}
```

In this example, `orderId` is the argument proposed by the model. `userId` comes from `ToolContext`, populated by the application from the authenticated identity and not a field the model is allowed to choose. The service must still check access permissions; never rely on the description having stated the scope.

Similarly, the following limits must be enforced in code:

- Limits on result count, date ranges, monetary amounts, and payload sizes.
- Checks on format, value domains, resource existence, and cross-parameter relationships.
- Permission checks by user, tenant, role, and specific resource.
- Confirmation requirements for impactful actions such as payments, order cancellation, or modifying critical data.
- Limits on timeouts, invocation counts, rate, and concurrency.

Descriptions are guidance for the model; schemas are structural contracts; validation and authorization in the application are what actually protect the system.

## Limitations of Tool Descriptions

Even with clear descriptions, there are limitations to account for:

1. **The model may choose not to call the tool.** The model might answer directly, ask the user a clarifying question, or select another tool. The application must not assume every request leads to execution.
2. **The model may misinterpret a description.** Two similar tools, conflicting descriptions, or unclear names increase the risk of misselection.
3. **Schemas cannot express all business rules.** Conditions depending on system state, user permissions, or complex relationships across fields must usually be checked in code.
4. **Providers may interpret schemas differently.** Support for data types, optional fields, enums, nested objects, and name/description limits depends on the model provider and version.
5. **Descriptions consume context.** Overly long descriptions increase the payload sent to the model and make key points harder to stand out. Keep information concise, structured, and non-repetitive.
6. **Descriptions are not a security boundary.** Users can ask the model to ignore instructions or generate invalid arguments; callbacks must treat every argument from the model as untrusted input.

Do not try to solve every limitation by piling more sentences into the description. Simplify the tool set, pick distinct names, separate responsibilities, and move critical rules into application code.

## Testing Description Quality

Descriptions must be tested alongside tool-calling behavior. A unit test for a Java method only verifies Java logic; it does not prove the model will pick the right tool based on the description.

Build a representative set of test prompts for each tool:

| Scenario Type | Example Question | What to Observe |
|---|---|---|
| Matching usage condition | "What is the status of order DH-100?" | The model selects `getOrderStatus` and generates the right `orderId`. |
| Similar intent belonging to another tool | "Where is my order in transit?" | The model selects the shipment tracking tool instead of only checking business order status. |
| Out of scope | "Please cancel this order." when only lookup tools are provided | The model does not pretend the order was canceled and does not misuse a read tool. |
| Missing required data | "Check my order for me." without an order ID | The model asks for the order ID or does not call the tool with missing arguments. |
| Optional field | "Find products under 500,000 VND." | The model supplies the appropriate filter and validly omits unmentioned fields. |
| Invalid argument | Malformed order ID or negative price range | The application rejects the data and returns a controlled error. |
| Unauthorized access | Order ID belonging to another user | The application rejects the call even though the model generated a tool call. |

During evaluation, record the prompt, the provided tool set, the tool call generated by the model, the arguments, the execution result, and the final answer. Track tool selection accuracy, clarification rate, schema errors, and business errors. Test against the actual model provider because tool selection behavior can vary across models.

If two tools are repeatedly confused, revisit their functional boundaries and test prompts. You may need to rename them, rewrite usage conditions, clarify limitations, or split a tool that is doing too much.

## Workflow for Writing and Reviewing a Tool Definition

Before adding a method to a tool set, walk through these steps:

1. Identify a single clear business action that the method performs.
2. Choose a unique name and write a concise description of its function and calling conditions.
3. State important limitations to distinguish it from similar tools.
4. For each parameter, describe its meaning, format, unit, and whether it is required.
5. Identify which information must come from `ToolContext` or another trusted source rather than from the model.
6. Implement validation and authorization in execution code for every condition affecting data or business logic.
7. Test in-scope, out-of-scope, missing-data, and easily confused prompts.
8. Inspect the actual generated schema and behavior on the target model provider.

## Practice Exercise

Suppose you are building two tools for an e-commerce system: one to look up order status and one to search products.

1. Write `@Tool` for each method with distinct names and descriptions covering functionality, usage conditions, and limitations.
2. Use `@ToolParam` to describe order ID, search keyword, and price range; specify currency units.
3. Mark the price filter as optional if business rules allow, then handle missing or null fields in the method.
4. Add a prompt that could cause the model to confuse order status with shipment tracking; refine descriptions to sharpen the boundary.
5. Enforce order access permissions in the service using identity retrieved from context.
6. Run your test prompts and record the tool, arguments, and results produced by the model.

You are done when someone else can read the name, description, and parameter descriptions to understand what the tool does, when to call it, what data it needs, and where its limits lie—while the application still rejects invalid inputs or unauthorized requests.

## Checklist

- [ ] The tool name expresses one specific action and is unique within the provided set.
- [ ] The description states functionality, usage conditions, and important limitations.
- [ ] Similar tools have distinguishable descriptions.
- [ ] Each `@ToolParam` explains business meaning, format, and units when needed.
- [ ] Required and optional fields are declared accurately; code handles missing and null values.
- [ ] No secrets, private data, or security rules rely solely on the description.
- [ ] Validation, authorization, and resource limits are enforced in the application.
- [ ] Tests cover in-scope, out-of-scope, missing-data, and easily confused prompts.
- [ ] Schema and behavior have been verified against the Spring AI version and model provider in use.

A good tool definition is a concise, distinguishable, and verifiable contract. `@Tool` helps the model understand the capabilities the application provides; `@ToolParam` helps the model produce meaningful arguments. The application's execution layer remains the place that decides which data is accepted and which actions are permitted.
