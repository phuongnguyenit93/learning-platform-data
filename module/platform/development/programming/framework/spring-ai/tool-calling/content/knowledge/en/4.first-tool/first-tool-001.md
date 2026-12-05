# Building a Read-Only Tool with Simple Input and Output

An approachable way to get started with tool calling is to begin with a read-only tool: receive an identifier, look up business data, and return a short result. The example in this lesson is a tool that looks up a product by SKU. The user asks about price or stock availability; the model can choose the tool, send the SKU, receive the product information, and then formulate the answer.

In Spring AI, we can mark a Java method with **@Tool**, describe its parameters with **@ToolParam**, and provide the object containing that method to **ChatClient**. Spring AI publishes the tool definition to the model, receives the call request, and orchestrates method execution. The Java code still calls the existing business service to read the data.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify a business operation suitable for a read-only tool.
- Write a Java method that accepts a simple parameter and returns an easy-to-understand result.
- Use **@Tool** to name the tool, describe its purpose, and expose the method.
- Use **@ToolParam** to describe the data the model needs to provide.
- Pass the tool object into a **ChatClient** request and understand how the result flows.
- Validate inputs, access permissions, and returned data on the application side.

The example uses an existing product catalog service. The tool only looks up a product by SKU; it does not create orders, update prices, or change inventory counts.

## 2. Choose a Clear Read Operation

A first tool should have a small scope and results that can be inspected visually. We choose the following operation:

| Component | Example Value |
| --- | --- |
| Tool name | **lookup_product** |
| Purpose | Look up a product by SKU |
| Input | A **sku** string |
| Output | Code, name, price, and stock availability |
| Data impact | Read-only |

The model does not need to know how the application queries the database, calls a repository, or uses a cache. The model only needs to understand that it can request a product lookup by SKU. The Java method is responsible for calling the business service and returning the required data.

Do not start with a tool that has many optional parameters, complex business branches, or data write operations. A small read tool makes it easier to verify each link in the chain individually: whether the model chooses the right tool, whether the arguments are right, whether the Java code reads the right data, and whether the result is clear enough for the model to answer.

## 3. Prepare the Business Data

Suppose the application already has a product lookup service. A minimal contract could be:

~~~java
import java.math.BigDecimal;
import java.util.Optional;

public record Product(
    String sku,
    String name,
    BigDecimal priceVnd,
    boolean inStock
) {}

public interface ProductCatalogService {
    Optional<Product> findBySku(String sku);
}
~~~

In a Java project, place **Product** and **ProductCatalogService** in two separate files matching their type names. The snippet above presents the two related contracts in the same example for easy reading.

In a real application, the **findBySku** method might call a repository or another catalog service. This lesson focuses on the tool layer, so it does not depend on a specific storage mechanism.

The key point is that the tool calls the business service rather than embedding data queries directly into the AI integration layer. This separation allows the same lookup rules to be reused across REST APIs, user interfaces, background jobs, and model tools. The business service is also the right place to enforce data scoping, permission checks, and system rules.

## 4. Write the First Tool Method

Create a Spring bean class containing the method to expose to the model. The following example accepts a string parameter and returns a short descriptive string:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class ProductLookupTools {

    private final ProductCatalogService productCatalogService;

    public ProductLookupTools(ProductCatalogService productCatalogService) {
        this.productCatalogService = productCatalogService;
    }

    @Tool(
        name = "lookup_product",
        description = """
            Look up basic information for a product by SKU.
            Use when the user asks for a product's name, price, or stock
            availability. This tool is read-only; it does not create orders
            or update product information.
            """
    )
    public String lookupProduct(
            @ToolParam(
                description = "Product SKU code, for example SKU-100"
            ) String sku) {

        return productCatalogService.findBySku(sku)
            .map(product ->
                "SKU: " + product.sku()
                    + "\nName: " + product.name()
                    + "\nPrice: " + product.priceVnd().toPlainString() + " VND"
                    + "\nIn stock: " + (product.inStock() ? "Yes" : "No")
            )
            .orElse("No product found with SKU " + sku + ".");
    }
}
~~~

There are three parts to note:

1. **@Tool** marks the method as a tool that the model can request to call. The **name** attribute is a stable identifier; **description** explains when the tool is appropriate and what side effects it has.
2. **@ToolParam** describes the input parameter. In the example, the model needs to provide an SKU string. Spring AI uses the method signature and annotations to generate the tool's input schema.
3. The method body calls **ProductCatalogService** and converts the result into concise information. It does not decide the final answer for the user itself; the model will receive the tool result and generate the response.

Parameter names and descriptions should state exactly what data is required. If the parameter is an SKU code, do not describe it vaguely as “product information”. Format examples like **SKU-100** help the model understand the shape of the value it needs to generate.

### Why Choose a String Result?

A string is an easy return type to inspect in a first lesson. It lets us directly observe the information that the tool sends back to the model. For larger structured data, you can return a DTO or record so that Spring AI converts the result according to the application's converter configuration. Whichever type you use, only return the fields needed for the current request.

The example above formats the price with **toPlainString()** to preserve the decimal representation and explicitly specifies the VND unit. It also returns a clear message when the SKU is not found. In a real system, currency formatting, language, and error representation should be consistent across other tools.

## 5. Pass the Tool into a ChatClient Request

Having a method annotated with **@Tool** does not mean every chat request automatically sees it. The application needs to supply the tool object to the current request. With **ChatClient**, you can use the **tools(...)** method:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductAssistant {

    private final ChatClient chatClient;
    private final ProductLookupTools productLookupTools;

    public ProductAssistant(
            ChatClient.Builder chatClientBuilder,
            ProductLookupTools productLookupTools) {
        this.chatClient = chatClientBuilder.build();
        this.productLookupTools = productLookupTools;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(productLookupTools)
            .call()
            .content();
    }
}
~~~

When a user asks “How much is product SKU-100 and is it in stock?”, the application calls **answer(...)**. The **productLookupTools** object is attached to the prompt so Spring AI can publish the corresponding tool definition in the request sent to the model.

If the model sees that the question matches the description of **lookup_product**, it can generate a tool call with arguments similar to:

~~~json
{
  "sku": "SKU-100"
}
~~~

This is illustrative data for the call. In the application, Spring AI handles mapping the arguments to the method parameters. The model does not send a Java snippet to execute; it sends the tool name and input data according to the published schema.

## 6. Trace an End-to-End Call

The basic flow of the example can be described as follows:

~~~mermaid
sequenceDiagram
    actor User as User
    participant App as Application / ChatClient
    participant Model as Model
    participant Tool as ProductLookupTools
    participant Service as ProductCatalogService

    User->>App: Ask for price and stock status of SKU-100
    App->>Model: Prompt with tool definition
    Model-->>App: Tool call lookup_product(sku)
    App->>Tool: Execute method with SKU
    Tool->>Service: findBySku(sku)
    Service-->>Tool: Product or not found
    Tool-->>App: String result
    App->>Model: Send tool result back
    Model-->>App: Answer for the user
    App-->>User: Display response content
~~~

Distinguish between the two responses:

- **Tool result** is the data returned by the Java method, such as the product name, price, and stock availability.
- **Final answer** is the content generated by the model after receiving the tool result, such as “Product SKU-100 is currently in stock and costs 125000 VND.”

A chat request can finish without calling a tool if the model judges the tool to be unsuitable or unnecessary. Whether the model calls a tool depends on the question content, tool description, tool choice configuration, and the tool calling capability of the model being used. If you need to force a tool in a specific situation, look up the model's tool choice mechanism and the corresponding Spring AI API for your project version.

In the flow orchestrated by **ChatClient**, the application receives the final content via **.call().content()**. At a lower integration level, if handling messages and tool calls manually, the application must implement the loop itself: receiving the request, invoking the callback, putting the tool result back into the conversation, and continuing the model request.

## 7. Validate Inputs and Limit Read Permissions

JSON Schema helps the model produce arguments in the expected structure. It does not guarantee that the data is valid for the business domain. The method and service must still validate inputs before querying.

For an SKU, the application can verify:

- The value is non-empty and does not contain only whitespace.
- The length and format match the system's SKU conventions.
- The product falls within the data scope that the current user is permitted to view.
- The service handles non-existent SKUs consistently.

For example, if the SKU has a fixed format, it can be validated using Bean Validation at the boundary layer or through rules in the business service. Do not rely on **@ToolParam** as a complete data validator. The annotation mainly helps describe the schema to the model; server-side validation remains mandatory.

For multi-tenant or private data, the service needs to identify the current user and the permitted access scope. If contextual information such as tenant ID, user ID, or authenticated roles must be passed, retrieve it from the security context or an application-controlled context mechanism such as **ToolContext**. Do not ask the model to choose a tenant or user ID to make access control decisions.

A read-only tool can still leak data. Therefore:

1. Only expose the tool to requests that the user is authorized to perform.
2. Check resource permissions at the service layer or security layer.
3. Return only the required fields, not the entire entity or sensitive information.
4. Do not include credentials, tokens, stack traces, or internal queries in the tool result.
5. Log enough to trace lookups, without logging unnecessary sensitive data.

## 8. Handle Common Cases

| Situation | How to Handle |
| --- | --- |
| SKU not found | Return a clear result stating there is no matching product; do not fabricate replacement data |
| Empty or malformed SKU | Reject the input at the application layer and return an understandable error |
| User lacks permission to view the product | Deny according to access policy; do not disclose out-of-scope data |
| Catalog service temporarily fails | Use the application's error-handling mechanism; do not pretend the product does not exist |
| Model does not call the tool | Verify the tool is attached to the prompt, the description is clear, and the model supports tool calling |
| Model sends incorrect arguments | Improve parameter descriptions and schema while keeping server-side input validation |

Do not turn every system error into a “not found” string. Those two situations mean different things: a non-existent SKU is a valid business outcome; an unreachable database is an operational error that must be recorded and handled according to application policy.

## 9. Test the Tool Before Connecting the Model

You can test the tool method directly like an ordinary Java method. This verifies that the business logic works before introducing the model's tool selection factor.

A minimal test suite should include:

| Case | Expected Result |
| --- | --- |
| Valid and existing SKU | Returns the right SKU, name, price, and stock status |
| Valid but non-existent SKU | Returns a not-found message |
| Empty SKU | Rejected according to input validation rules |
| Out-of-scope user | Returns no product data |
| Catalog service throws an error | Error is handled per application policy, not disguised as a lookup result |

Next, test integration with a model that supports tool calling:

- Ask a question with a clear SKU and content matching the tool description.
- Inspect logs or traces to confirm the model requests **lookup_product**.
- Check that the arguments passed down contain the right SKU.
- Confirm the method performs only a read operation.
- Confirm the model uses the tool result data in its final answer.

Do not check the final answer solely against a fixed string, as the model's phrasing can vary. Verify key facts and observe tool execution on the application side.

## 10. Common Design Mistakes

**Descriptions that are too vague.** If the description only says “Find product”, the model has trouble distinguishing this tool from tools that search by name, category, or keyword. State clearly that the tool looks up by SKU and which fields it returns.

**Putting too many parameters into the first tool.** An SKU lookup tool does not need to accept customer name, shipping address, order ID, and payment options. Every parameter should directly serve the lookup purpose.

**Letting the tool return the entire entity.** Entities can contain internal data or unnecessary relationships. Convert them into a compact result containing only the needed fields.

**Putting business rules in the prompt.** Prompts and descriptions help the model choose tools; they do not replace backend validation, authorization, and business rules.

**Confusing a tool call with an answer.** When the model sends a tool call, the application must execute the callback and return the result into the conversation flow. A tool call is not yet the final answer for the user.

## 11. Expand After the First Tool

Once the SKU lookup tool works reliably, you can expand step by step:

1. Add optional parameters like **includeDescription**, while clearly describing the default.
2. Return a small DTO instead of a string when the application needs structured results.
3. Add pagination or filters if the business case genuinely requires them.
4. Pass authenticated tenant and user context using an application-controlled mechanism.
5. Create a second tool with a different purpose and verify the model selects the right tool.

Only add complexity when there is a concrete requirement. Each tool should have one easily explainable purpose, minimal inputs, and clear output.

## 12. Practice Exercise

Create another read-only tool named **lookup_book** that takes an ISBN and returns the book title, author, and stock availability.

Requirements:

- Declare the method with **@Tool** using a specific name and description.
- Use **@ToolParam** to describe the ISBN and provide a valid format example.
- Call an existing book lookup service.
- Return a clear result both when found and when not found.
- Pass the tool object into the prompt using **ChatClient.tools(...)**.
- Test invalid input, non-existent books, and data read permissions.

When finished, answer for yourself: what does the model need to know to select the tool; what is the application responsible for during execution; and what data is allowed to be returned to the model?

## Key Takeaways

A first read-only tool can require just one Java method, one string parameter, and one short result. **@Tool** publishes the tool's purpose; **@ToolParam** describes the input; **ChatClient.tools(...)** supplies the tool object to the current request. Spring AI orchestrates the call to the method, while the application remains responsible for reading data, authorizing access, validating inputs, and restricting returned results.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
