# Meaningful and Unique Tool Naming Within the Provided Set

A tool name is the identifier that the model sees when selecting an operation. In Spring AI, this name is included in the tool definition along with the description and input schema. When the model requests a tool call, the application relies on the name to look up the corresponding `ToolCallback` and dispatch the request to the Java execution code.

Therefore, a tool name needs to express both the action and the business object, while also being unique within the tool set that the application provides for a conversation request. If a prompt exposes two tools with the same name such as `getStatus`, the model has no reliable way to distinguish order status from payment status. Meaningful names help the model choose the right tool, help Spring AI map callbacks accurately, and make it easier for developers to read logs, write tests, and trace behavior.

In the `SPRING_AI_TOOL_CALLING` module, `@Tool` and `ToolCallback` are the two ways to expose executable capabilities. Whether using annotations or building callbacks programmatically, the tool name remains part of the contract between the application and the model. Design names like an intentional public API: stable, easy to understand, independent of per-request data, and free of authorization semantics.

## 1. Where Is the Tool Name Used in the Tool Calling Flow?

The application registers a set of tools for a prompt. Spring AI generates tool definitions from the name, description, and input schema, then sends these definitions to the model provider. The model selects a tool and returns a tool call containing the name and arguments. Spring AI uses that name to look up the callback, executes the Java code, and puts the result back into the conversation history.

```mermaid
sequenceDiagram
    autonumber
    participant A as Application
    participant S as Spring AI
    participant M as Model
    participant C as ToolCallback
    participant B as Business Service
    A->>S: Register tool set for prompt
    S->>S: Build tool definitions from name, description, schema
    S->>M: Send prompt and tool definitions
    M-->>S: Tool call {name, arguments, id}
    S->>S: Look up callback by tool name
    S->>C: Execute callback with arguments
    C->>B: Invoke business logic
    B-->>C: Result
    C-->>S: Tool result
    S-->>M: Result linked to tool call
```

In this sequence, the tool name serves two closely related roles:

- **For the model:** the name is a label for selecting the capability that matches the user's intent.
- **For the application:** the name is an identifier key for mapping the invocation request to a registered callback.

The name is not a display name for end users. It is part of the technical interface that the model uses. You can use developer-friendly names such as `getOrderStatus`, while the final response is expressed by the model in natural user-facing language.

## 2. Scope Where Uniqueness Must Be Guaranteed

The critical requirement is that the name must be unique within the **set of tools provided in the same model request**. This is the set from which the model can choose at that moment.

For example, an application has `OrderTools`, `PaymentTools`, and `ShippingTools` classes. Each class may have its own method to look up status, but if all three tools are registered for the same prompt, a generic name like `getStatus` creates ambiguity in both meaning and mapping.

| Provided Tool Set | Name | Assessment |
|---|---|---|
| `OrderTools` | `getStatus` | Understandable in a scope that only contains order tools |
| `PaymentTools` | `getStatus` | Understandable in a scope that only contains payment tools |
| Both groups in the same prompt | `getStatus` and `getStatus` | Duplicate name; does not clearly indicate which tool should be chosen |
| Both groups in the same prompt | `getOrderStatus` and `getPaymentStatus` | Clearly distinguishes the business objects |

Not every name across the entire codebase must be globally unique if tools belong to completely separate sets and are never exposed together. However, adopting a consistent naming convention across the whole application reduces risk when tool groups are combined in new use cases.

Do not rely on callback registration order to resolve duplicate names. Whether an implementation overwrites, rejects registration, or picks a specific callback may depend on the mechanism and version; in all cases, the application should never let outcomes depend on that behavior. Ensure uniqueness before sending tool definitions to the model.

## 3. Naming Formula: Action + Business Object

A practical rule is to name tools using a verb describing the action combined with the object that the action operates on. When needed, add a scope to distinguish them more clearly.

```text
<action><businessObject><scopeOptional>
```

Examples:

| Recommended Name | Meaning |
|---|---|
| `getOrderStatus` | Get the status of an order |
| `findCustomerProfile` | Find a customer profile |
| `checkProductAvailability` | Check product availability |
| `calculateShippingFee` | Calculate shipping fee |
| `requestOrderCancellation` | Submit an order cancellation request |
| `listRecentInvoices` | List recent invoices |

The verb should accurately reflect the effect:

- `get`, `find`, `list`, `search` are generally suited for read or lookup operations.
- `check`, `validate`, `calculate`, `estimate` express verification or computation operations.
- `create`, `submit`, `request`, `update`, `cancel` express actions that may mutate state or produce side effects.

This is a semantic convention, not an automatic security classification. A method named `getOrderStatus` must still check read permissions on the data; a method named `requestOrderCancellation` must still enforce appropriate confirmation and business controls.

When multiple domains share the same verb, include the object in the name. `getOrderStatus` and `getPaymentStatus` are clearer than two functions both named `getStatus`. If an object has multiple types of data, you can specify the scope: `getCustomerBillingAddress`, `getCustomerSupportHistory`.

## 4. Naming Rules to Apply

A good name should satisfy the following criteria:

1. **Self-explanatory on its own:** a developer can guess the action and object accurately without opening the method body.
2. **Uses a specific action:** avoid vague verbs such as `handle`, `process`, `do`, or `execute` unless the operation is made explicit.
3. **Distinct from other tools in the same set:** names must not collide or be so similar that they cause confusion.
4. **Stable:** do not vary names per user, tenant, conversation session, or input data.
5. **Concise enough:** do not cram descriptions, conditions, or long sentences into the name; details belong in `description` and the schema.
6. **Consistent:** follow one casing style, typically lower camel case for tool names in Java examples.
7. **Provider-compatible:** check the character and length rules supported by the model provider in use. Different providers may enforce different limits.

Avoid spaces, diacritics, natural-language sentences, decorative characters, and names that only make sense within a small team. Names like `look_up_my_order_status_today` are both too long and tied to the phrasing of one specific query. `getOrderStatus` is a more stable identifier; any needed time or user information should be represented in appropriate parameters or context.

Do not embed dynamic data in names. For example, do not create names like `getOrderStatusForUser123` or `getOrderStatusTenantA`. The user and tenant are identified from the authenticated session, typically passed via `ToolContext`; the order ID is an argument of the tool call. The tool name only identifies the operation type.

## 5. Meaningful Naming in `@Tool`

Spring AI allows marking Java methods with `@Tool`. You can specify the tool name explicitly in the annotation to decouple the public contract from the Java method name:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    @Tool(
            name = "getOrderStatus",
            description = "Look up the current status of an order by order ID.")
    public OrderStatusView loadStatus(
            @ToolParam(description = "Order ID to look up") String orderId) {
        return orderQueryService.findStatus(orderId);
    }
}
```

In this example, the Java method name is `loadStatus`, while the exposed tool name is `getOrderStatus`. This is useful when you want to keep method names aligned with internal conventions or refactor code organization without changing the identifier the model sees. If the `name` attribute is omitted, Spring AI may use the method name as the default tool name; verify the behavior for your version and specify the name explicitly whenever the name is part of a contract that must remain stable.

Example with two tool groups:

```java
@Component
public class OrderTools {

    @Tool(name = "getOrderStatus",
          description = "Look up the status of an order by order ID.")
    public OrderStatusView getStatus(String orderId) {
        // Delegate to OrderQueryService
        return orderQueryService.findStatus(orderId);
    }
}

@Component
public class PaymentTools {

    @Tool(name = "getPaymentStatus",
          description = "Look up the payment status of an order.")
    public PaymentStatusView getStatus(String orderId) {
        // Delegate to PaymentQueryService
        return paymentQueryService.findStatusByOrderId(orderId);
    }
}
```

Two Java methods sharing the name `getStatus` do not cause an issue merely because their Java method names match. The names seen by the model are `getOrderStatus` and `getPaymentStatus`, so they are distinguishable within the same tool set.

## 6. Naming When Creating ToolCallback Programmatically

For callbacks created from functions, the name is passed when building the callback. This name must follow the same conventions as tool names from `@Tool`:

```java
ToolCallback availabilityCallback = FunctionToolCallback
        .builder("checkProductAvailability", inventoryService::checkAvailability)
        .description("Check whether a product is available at the specified warehouse.")
        .inputType(AvailabilityQuery.class)
        .build();
```

For callbacks created from methods or custom callbacks, set the name when creating the `ToolDefinition` or corresponding builder. Do not use Java class names, package names, or Spring bean names as default identifiers if they do not describe the business action.

When combining multiple callback sources—such as `@Tool` callbacks, function callbacks, and `ToolCallbackProvider`—verify the names after the callback set is assembled. Each callback needs a unique name in the final set registered for the prompt. Having no duplicates within each individual group does not guarantee the combined set is free of collisions.

## 7. Name, Description, and Schema Are Three Distinct Parts

The name identifies the tool concisely. The `description` explains the purpose and usage conditions. The schema describes the input data. These three parts complement each other, and one should not be used to replace the others.

| Component | Answers the Question | Example |
|---|---|---|
| Name | Which operation is this? | `getOrderStatus` |
| Description | When and why should it be called? | Look up current status by order ID |
| Input schema | What data must be provided? | `orderId: string` |

A good name cannot compensate for an overly vague description. For instance, `searchCustomer` still does not specify whether searching is by email, phone number, or name. The description can state the supported criteria, while the schema represents the corresponding input fields.

Do not pack all business rules into the name. If a tool only looks up orders belonging to the current user, the description should state that limitation clearly. User identity must still come from server context, and the service must enforce authorization.

## 8. Writing Descriptions So the Model Chooses the Right Tool

A description should explain concisely yet concretely:

- What the tool does and what kind of data it returns.
- In which situations it should be called.
- What data it requires or any important limitations.
- Whether it has side effects or is read-only, if that influences selection.

Poor example:

```java
@Tool(description = "Process an order.")
public OrderResult processOrder(String value) { ... }
```

Neither the description nor the name clarifies the operation. The model might pick this tool for looking up, updating, canceling, or creating an order.

Clearer example:

```java
@Tool(
    name = "getOrderStatus",
    description = "Look up the current status of an order by order ID. "
            + "Use when the user asks whether an order is being processed, shipped, "
            + "or delivered. This tool only reads data and does not modify the order.")
public OrderStatusView getOrderStatus(
        @ToolParam(description = "Order ID, for example ORD-2048") String orderId) {
    return orderQueryService.findStatus(orderId);
}
```

The description must match actual behavior. Do not describe a tool as read-only if it can mutate data. Do not promise that a tool returns information the service does not have. Do not use the description to hide side effects or ask the model to decide access permissions on its own.

If two tools have similar purposes, describe the boundary clearly. For example, `getOrderStatus` returns order processing status, whereas `getShipmentTracking` looks up shipping transit tracking from the logistics provider. That helps the model choose the right data source.

## 9. Parameter Names Must Match Business Meaning

The input schema is the data contract that the model must populate. Parameter names need to be clear and consistent with the tool name. Avoid overly generic names like `value`, `data`, `input`, `arg1`, or `type` when domain-specific names can be used.

```java
@Tool(
    name = "calculateShippingFee",
    description = "Calculate the shipping fee for an order by destination address.")
public ShippingFeeView calculateShippingFee(
        @ToolParam(description = "Order ID to calculate the fee for") String orderId,
        @ToolParam(description = "Destination province or city code") String destinationCode,
        @ToolParam(description = "Package weight in grams") int weightGrams) {
    return shippingService.calculate(orderId, destinationCode, weightGrams);
}
```

Names like `orderId`, `destinationCode`, and `weightGrams` convey both meaning and units. If you only use `id`, `location`, and `weight`, the model may struggle to distinguish identifiers or measurement units. Parameter descriptions should clarify format, units, value ranges, and valid examples when needed.

Do not ask the model to supply data that the application already has from the security context or session. Fields such as `userId`, `tenantId`, `role`, `isAdmin`, and access tokens generally do not belong in the tool schema. Pass them via `ToolContext` or another trusted context mechanism, and validate them in the service.

## 10. Avoiding Collisions When Composing Tool Groups

As an application grows, multiple groups may be registered together in a single prompt. Some common collision patterns include:

| Group A | Group B | Collision | Resolution |
|---|---|---|---|
| `OrderTools.getStatus` | `PaymentTools.getStatus` | Same name `getStatus` if using default method names | Name them `getOrderStatus` and `getPaymentStatus` |
| `CustomerTools.search` | `ProductTools.search` | Same name `search` | Name them `searchCustomers` and `searchProducts` |
| `ShippingTools.calculate` | `TaxTools.calculate` | Same name `calculate` | Name them `calculateShippingFee` and `calculateOrderTax` |
| Dynamic callback for tenant A | Dynamic callback for tenant B | Same name in one callback set | Select the right callback per request; do not register two with the same name |

A preventive measure is to check callback names when building the tool list:

```java
static void assertUniqueToolNames(List<ToolCallback> callbacks) {
    Set<String> names = new HashSet<>();

    for (ToolCallback callback : callbacks) {
        String name = callback.getToolDefinition().name();
        if (!names.add(name)) {
            throw new IllegalStateException(
                    "Tool name is duplicated in the current tool set: " + name);
        }
    }
}
```

This is an illustrative check; metadata accessors may vary across Spring AI versions. The idea is to validate the set of names after aggregating all callbacks and reject duplicate configurations before sending a request to the model.

If the application selects tools dynamically by role or tenant, build the callback set from a server-defined allowlist. Never let the model send a class name or method name to ask the application to locate and invoke an arbitrary bean.

## 11. Tool Names Are a Stable Contract, Not an Authorization Mechanism

Renaming a tool can affect how the model selects it and how the application maps callbacks. When renaming, update definitions, test tool selection, and monitor logs to detect any flows still referencing the old name. Do not rename tools arbitrarily just to tidy up source code.

If a significant behavioral change is needed, treat it as a contract change. You can introduce a new tool name during a transition period, provide controlled compatibility if necessary, and remove the old name after updating prompts and tests. Avoid exposing two nearly identical tools at the same time if the model lacks clear criteria to choose between them.

A clear name does not grant permissions to the model. A tool call named `getOrderStatus` is still untrusted input. The application must:

- Provide only tools appropriate for the current use case.
- Verify that the tool name belongs to the request's allowlist.
- Validate the schema, format, and bounds of arguments.
- Obtain user identity and tenant from a trusted server source.
- Check resource permissions in the business service.
- Apply confirmation, transactions, and idempotency for write operations.

Do not encode permissions into names, such as `getAdminOrderStatus`, and then treat the model selecting that name as proof that the user has admin rights. Permissions must be verified from the principal and security policies.

## 12. Testing Tool Names and Contracts

Tool names should be tested as part of the API. Useful checks include:

1. The name exposed by `@Tool` matches the chosen contract name, even when the Java method name differs.
2. Callbacks created from functions have the exact name passed to the builder.
3. The callback set registered for each use case has no duplicate names.
4. Tool names comply with the limits of the configured model provider.
5. Descriptions distinguish similar tools and do not contradict actual behavior.
6. Parameter names and schemas have clear meanings, data types, required fields, and appropriate descriptions.
7. Renaming a tool causes contract tests to be updated intentionally.
8. Callbacks outside the allowlist cannot be invoked merely by the model fabricating a name in its response.

You can test metadata by extracting `ToolDefinition` from the constructed callbacks or providers, then comparing names, descriptions, and schemas against expectations. For integration tests, use a mock model that returns tool calls to verify that the name maps to the right callback and service. Testing with a real model adds insight into selection quality, but does not replace deterministic tests for uniqueness and authorization.

## 13. Pre-Release Naming Checklist

- The name starts with a verb that accurately describes the action and clearly specifies the business object.
- The name does not collide with any other tool in the set registered for the prompt.
- The name contains no per-user, tenant, session, or input value data.
- Naming conventions are consistent and comply with provider limits.
- `description` explains when to use the tool, what data it returns, and read/write effects.
- Parameter names are clear; descriptions clarify format, units, and constraints.
- `@Tool` or the `ToolCallback` builder exposes the exact contract name.
- The final callback set is checked for duplicate names before sending to the model.
- Renaming is treated as a contract change and accompanied by tests.
- Access permissions are still enforced in the application and business services.

A good tool name reduces ambiguity in model selection and establishes a stable mapping point for Spring AI. Combining clear names with clear descriptions and schemas helps the model request the right operation; the application remains responsible for validation, authorization, and deciding whether to execute the callback.
