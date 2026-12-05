# Choosing Business Boundaries and Appropriate Granularity for Each Tool

## Context and Objectives

When building an AI application with **Spring AI MCP**, the first question is not "how many methods should be annotated with `@Tool`?", but rather **which business capabilities should be exposed to the model, at what level of detail, and with what boundaries**. An MCP Server can expose dozens of tools, yet if they are too fine-grained, overlapping, or overly privileged, the model can easily call them in the wrong order, pass invalid arguments, or perform actions beyond the user's intent.

The **Tool Contracts and JSON Schema Design** chapter approaches the problem from a *public contract* perspective: a tool's name, purpose, inputs, outputs, risks, permissions, and errors are all part of what consumers of the MCP Server must understand. This lesson focuses on **choosing business boundaries and appropriate granularity for each tool** before writing schemas or attaching tools to `ChatClient`.

After this lesson, you will be able to:

1. Distinguish between **business capabilities**, **internal APIs**, **MCP tools**, **resources**, and **prompts**.
2. Identify a tool that is too fine-grained, too coarse-grained, or mixes incompatible permissions/risks.
3. Define boundaries based on user intent, consistency, access control, transactions, and testability.
4. Design `inputSchema` and structured outputs so the model selects the right tool and provides valid arguments.
5. Implement a Spring AI MCP Server example, connect it to an MCP Client/ChatClient, and test error scenarios.
6. Use error metrics, call counts, and risk profiles to adjust granularity without breaking client compatibility.

> **Version Scope:** Core standard components are illustrated using `tools/list`, `tools/call`, `inputSchema`, and result content. Additional fields such as `outputSchema`, `structuredContent`, or annotations/hints depend on the specification version and MCP Java SDK; verify the **protocolVersion** and the running Spring AI version before applying them. The Java annotation API shown below follows the common Spring AI integration pattern and may require adjustments depending on your actual starter version.

## 1. Tool Boundaries Are Capability Boundaries, Not Arbitrary Methods

An **MCP tool** is an action or query exposed by a server so clients can discover and invoke it by name and arguments. In a Spring AI application, a tool is typically mapped to a Java method or a handler registered via `ToolCallbackProvider`, yet **a Java method does not automatically define a good business boundary**.

For example, consider an order support system with these internal methods:

~~~text
OrderRepository.findById(orderId)
OrderRepository.findLines(orderId)
ShipmentClient.getTrackingNumber(orderId)
ShipmentClient.getCarrierStatus(trackingNumber)
PaymentService.calculateRefund(orderId)
RefundService.createRefund(orderId, amount)
AuditService.recordAction(actor, action)
~~~

You do not need to turn all seven methods into seven MCP tools. For the request "Where is my order?", the model only needs one capability—**`get_order_status`**—which returns the permitted order status and shipping details. Calling repositories, tracking APIs, and recording audits are *server-side implementation details*.

~~~mermaid
flowchart TD
    User["User: Where is order ORD-1024?"] --> Model["ChatClient + model"]
    Model --> Tool["MCP tool: get_order_status"]
    Tool --> Policy["Identity / order view permission check"]
    Policy --> Order["OrderService"]
    Order --> Repo["OrderRepository"]
    Order --> Ship["ShipmentClient"]
    Order --> Result["Stable status result"]
    Result --> Model
~~~

If you expose `findById`, `findLines`, `getTrackingNumber`, and `getCarrierStatus` separately, the model must infer the execution sequence, hold intermediate state, and assemble the information itself. Besides increasing the number of round trips, this approach can inadvertently leak data or open query paths that end users do not need.

**Decision question:** "What *single meaningful business task* is the user or AI workflow trying to complete?" If you struggle to answer in one sentence, the tool boundary may still be unclear.

## 2. Distinguishing Tools from Resources and Prompts

MCP supports multiple capability groups with distinct roles. You should not force everything into tools just because Spring AI provides the `@Tool` annotation.

| Component | When Appropriate | Examples |
| --- | --- | --- |
| **Tool** | Need to execute a query/action with arguments and a request-bound result | `get_order_status(orderId)`, `create_return_request(orderId, itemIds, reason)` |
| **Resource** | Provide content identifiable/readable by URI, typically reference documents or data the client actively fetches | `policy://returns/current`, `docs://products/shipping` (illustrative URIs) |
| **Prompt** | Provide parameterized instruction/interaction templates for the client or user | `summarize_support_case`, `draft_return_explanation` |
| **Internal Logic** | Implementation steps with no value for the model to choose independently | `OrderRepository.findById`, `AuditService.recordAction` |

A question about "the current return policy" can be served by a documentation resource with a clear source; a request to "check whether order ORD-1024 is eligible for return" fits a tool that applies the policy to a specific order. An explanation template or response-drafting prompt does not substitute for tool invocation authorization.

This boundary keeps the MCP Server easy to discover while ensuring the MCP Client and `ChatClient` only pass genuinely necessary actions to the model.

## 3. Understanding Tool Granularity

**Granularity** describes the amount of work covered by a single tool call. There are three common levels:

| Level | Examples | Advantages | Problems |
| --- | --- | --- | --- |
| **Too fine-grained** | `fetch_order_row`, `fetch_shipment_row`, `join_order_shipment` | Reuses individual internal functions | Many round trips, risk of exposing data structure, model must orchestrate business logic |
| **Business-capability level** | `get_order_status`, `check_return_eligibility` | Model understands intent, compact schema, easy to authorize and test | Server must coordinate some internal steps |
| **Too coarse-grained** | `manage_order(action, payload)` for view/edit/cancel/refund | Few published tools | Ambiguous semantics, mixed permissions, complex schema errors, easy to invoke dangerous operations by mistake |

There is no rule equating one tool to one HTTP endpoint or one database table. A single tool can call multiple services while still fulfilling **one clear business intent**. Conversely, a Java method accepting an `action` parameter with dozens of `switch` branches is usually multiple distinct capabilities unnaturally bundled together.

### 3.1. Signs a Tool Is Too Fine-Grained

- The model must call three to five fixed tools in sequence just to answer a simple question.
- One call returns an internal key that only the next tool knows how to use.
- Tool names resemble repository methods or table CRUD operations rather than user language.
- The model must manually enforce step ordering, business formulas, or conditions that the server already knows.
- Numerous MCP and model round trips increase latency, token context usage, and error surface.

**How to fix:** Merge steps that share the same intent, permissions, and fixed orchestration rules into a capability-level tool, such as `get_order_status`. Keep the small methods inside the server so the code remains easy to test.

### 3.2. Signs a Tool Is Too Coarse-Grained

- Generic names such as `execute`, `run_business_action`, `do_everything`, or `manage_order`.
- The schema contains an `action` field and a free-form `payload` where each action expects a different structure.
- Read and write permissions, or reversible and irreversible actions, pass through the same tool.
- The description is long yet still unclear about when the model should select the tool.
- A minor parameter change can switch the behavior from "dry-run check" to "place a real order."

**How to fix:** Split tools by business intent and risk level: `get_order_status`, `check_return_eligibility`, `create_return_request`; refund approval actions should have their own contract and permissions. Do not hide `action=approve` inside a tool described as a lookup.

## 4. Six Criteria for Choosing Business Boundaries

Before writing code, evaluate each candidate tool against the following criteria:

| Criterion | Design Question | Consequence if Ignored |
| --- | --- | --- |
| **Single clear intent** | Can the model tell when to call the tool from its name and description alone? | Wrong tool selection, redundant calls |
| **Self-contained useful result** | Does a single call return enough data to fulfill its promised task? | Requires orchestrating multiple internal steps through the model |
| **Permission boundary** | Do all operations inside the tool share the same authentication and authorization requirements? | A broad permission may expose sensitive operations |
| **Data mutation boundary** | Do the steps require a shared transaction/atomicity, or have distinct side effects? | Partial state or retry errors creating duplicate data |
| **Latency/cost boundary** | Can round trips be reasonably combined without turning the tool into an overly long-running task? | High latency, timeouts, hard to cancel |
| **Contract evolvability** | Can the implementation change while keeping the name/schema/semantics stable? | Clients couple to internals, upgrades cause breaking changes |

A practical rule of thumb: **merge steps that the system must perform together to complete a single task; separate steps that differ in intent, permissions, side effects, or approval policies**.

### 4.1. Decision Tree

~~~mermaid
flowchart TD
    A["Is there a single clear business intent?"] -->|No| B["Redefine the capability before creating a tool"]
    A -->|Yes| C{"Are there multiple actions with different permissions/risks?"}
    C -->|Yes| D["Split into separate tools"]
    C -->|No| E{"Must multiple internal steps always run together?"}
    E -->|Yes| F["Merge internal steps into one tool"]
    E -->|No| G["Keep independent tools if each result is useful on its own"]
    D --> H["Design separate input/output schemas"]
    F --> H
    G --> H
    H --> I["Check permissions, retries, timeouts, contract tests"]
~~~

### 4.2. Why Tool Count Is Not a Good KPI

A server with 5 clearly differentiated tools can be far more effective than a server with 50 nearly synonymous tools. However, collapsing everything into 1 tool that accepts arbitrary JSON can also make it hard for the model to call accurately. Instead of optimizing for "fewest tools," measure **tool selection accuracy, valid call rate, calls per completed task, latency, and access risk**.

## 5. Practical Scenario: Designing an Order Support Tool Suite

Suppose the system has three requirements:

1. Customers ask for the status and shipping progress of an order.
2. Customers want to know whether an order is eligible for return.
3. Customers confirm submitting a return request.

Proposed design:

| Tool | Intent | Side Effects | Minimum Permission | Output |
| --- | --- | --- | --- | --- |
| `get_order_status` | View order and shipment status | None | `orders:read` + order access | Status, last updated time, shipment summary |
| `check_return_eligibility` | Check return eligibility against policy | None | `orders:read` + order access | Eligible or not, conditions, and reasons |
| `create_return_request` | Submit a return request after customer confirmation | Yes | `returns:create` + order/item access | Return request ID, intake status |

There may also be an internal staff tool `approve_refund`, but **it should not be exposed in the customer-facing toolset**. Approval involves different conditions and permissions than request creation; role checks, financial rules, and payment state must be enforced on the server.

### 5.1. Why Not Merge Lookup and Request Creation?

A tool like `check_and_create_return` could cause the model to accidentally create a return request when the user only asks "Can I return this?" This is a serious defect caused by unclear **intent boundaries**. Two separate tools let the client use `check_return_eligibility` for informational questions and invoke `create_return_request` only when the user wants to execute the action.

Even when the model selects the right write tool, the server must still authenticate and authorize the request; for sensitive operations, confirmation/authorization mechanisms should live in a trusted application layer rather than relying solely on a prompt instructing the model to "ask the user first."

### 5.2. Why Can Repository and Shipping API Calls Be Merged?

Every question asking "What is the current order status?" needs a consistent view across the order and its shipment. The server can call `OrderRepository` and `ShipmentClient` internally and return a single stable object. The model does not need to hold a tracking number to make a follow-up API call, nor is it granted permission to query tracking outside the authenticated order's scope.

Merge the two steps **only when** they serve the same intent and have acceptable latency/timeouts. If the shipping API is very slow or tracking payloads are huge, consider returning the order status with missing-metadata indicators, or designing a dedicated `get_shipment_details` tool with a clear purpose, instead of letting a single call hang indefinitely.

## 6. Naming and Writing Descriptions So the Model Selects the Right Tool

A tool's name and description are part of its contract. They influence how the model chooses calls and interprets the input schema, though they must never be treated as a security policy.

Good names should be **stable**, with a clear verb and object:

| Ambiguous Name | Capability-Clear Name | Why Better |
| --- | --- | --- |
| `doOrder` | `get_order_status` | Clearly states the read action and target entity |
| `check` | `check_return_eligibility` | Specifies the exact rule being evaluated |
| `update` | `create_return_request` | States the business outcome and side effect |
| `fetchData` | `search_orders` | Meaningful to users and support workflows |
| `callApi` | Do not expose a tool with this name | Infrastructure detail, not a business capability |

The description should answer: **What does the tool do? When should it be called? What does it NOT do? Does it mutate data? Which arguments are required?**

Example:

~~~text
get_order_status:
  Looks up the status of an order that the current user is permitted to view,
  including processing status and shipment status if available.
  Use only when the user asks about a specific order.
  Read-only tool; does not cancel, edit, or create return requests.
  Input: orderId, a valid order identifier.
~~~

Do not put absolute security commands in the description and assume the model will obey them. Permissions, validation, auditing, and side-effect limits must be enforced by the server.

## 7. Input Contract: JSON Schema Reflects Business Intent

In MCP, `tools/list` typically publishes each tool's `inputSchema`. The schema helps the client and model construct structured arguments and helps the server validate incoming data. **The schema should describe the exact capability** rather than accepting an arbitrary JSON payload.

### 7.1. Example Schema for a Read-Only Tool

~~~json
{
  "name": "get_order_status",
  "description": "View the status of an accessible order; does not modify data.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Order ID in the format ORD- followed by 4 to 12 digits.",
        "pattern": "^ORD-[0-9]{4,12}$"
      },
      "includeShipment": {
        "type": "boolean",
        "description": "Whether to include the shipment summary; defaults to false.",
        "default": false
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
~~~

Explanation:

- `type: object` specifies that arguments must be an object.
- `required` forces the caller to supply `orderId`, while `includeShipment` is optional.
- `pattern` constrains the order ID format; it does not verify that the order exists or that the user has access.
- `additionalProperties: false` sharpens the contract and prevents unexpected arguments; actual rejection of unknown fields must still be enforced in the server's validator/binder.
- `default: false` in JSON Schema is an **annotation describing the default value**, not a guarantee that the parser will populate missing fields. The server must define an explicit fallback.

Never expose `tenantId` as a model-supplied field for access control. The server must derive the tenant/principal from the **authenticated request context**.

### 7.2. Schema for a Write Tool

`create_return_request` needs tighter boundaries because it creates new state:

~~~json
{
  "name": "create_return_request",
  "description": "Create a return request once the customer has confirmed; mutates data.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "pattern": "^ORD-[0-9]{4,12}$"
      },
      "items": {
        "type": "array",
        "minItems": 1,
        "maxItems": 20,
        "items": {
          "type": "object",
          "properties": {
            "orderLineId": {
              "type": "string",
              "minLength": 1,
              "maxLength": 64
            },
            "quantity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 100
            }
          },
          "required": ["orderLineId", "quantity"],
          "additionalProperties": false
        }
      },
      "reason": {
        "type": "string",
        "enum": ["DAMAGED", "WRONG_ITEM", "NOT_AS_DESCRIBED"]
      },
      "idempotencyKey": {
        "type": "string",
        "minLength": 8,
        "maxLength": 128
      }
    },
    "required": ["orderId", "items", "reason", "idempotencyKey"],
    "additionalProperties": false
  }
}
~~~

This design differs from `manage_order(action, payload)` in that **the name and schema are bound to one specific action**. The `items` array is bounded, `reason` uses an enum, `quantity` has a range, and the idempotency key supports safe retries.

**An idempotency key is only one piece of duplicate prevention.** The server must store and compare the key within the appropriate identity/tenant/operation scope, guard against race conditions, and define behavior when the same key is sent with a different payload. Having the model generate a random string does not guarantee idempotency if it generates a fresh key on every retry; a trusted orchestration layer or client should manage the key per operation intent.

### 7.3. Seven Argument Design Principles

1. **Prefer concrete types:** `integer`, `boolean`, `string`, `array`, structured objects. Avoid `payload: string` fields containing nested JSON.
2. **Keep fields minimal:** do not require the model to pass values the server can safely determine on its own.
3. **Use consistent naming:** do not call it `orderId` in one tool and `id` or `order_id` in another without good reason.
4. **Constrain values:** use enum, `minLength`, `maxLength`, `minimum`, `maximum`, `minItems`, `maxItems`, and `pattern` where appropriate.
5. **Specify units and time zones:** monetary amounts must specify unit/currency; timestamps should include an offset or use standard UTC format.
6. **Restrict hard-to-control inputs:** arbitrary URLs, file paths, SQL, internal method names, Java class names, or model-generated code.
7. **Validate on the server:** JSON Schema is a machine-readable contract; it cannot replace authorization, existence checks, or business rule validation.

Avoid using complex `oneOf`/`anyOf` constructs merely to stuff multiple actions into one tool. If branches have distinct business meanings, consider **splitting tools** before creating polymorphic schemas.

## 8. Output Contract: Return Enough to Fulfill the Intent

Each tool should return a **sufficient result** without leaking excessive data. An order status lookup tool does not need to return the full shipping address, payment card digits, internal metadata, or raw JPA entities.

A stable business result object:

~~~json
{
  "orderId": "ORD-1024",
  "status": "IN_TRANSIT",
  "lastUpdatedAt": "2026-11-28T09:30:00Z",
  "shipment": {
    "carrier": "EXAMPLE_CARRIER",
    "status": "OUT_FOR_DELIVERY"
  }
}
~~~

Some MCP versions support `structuredContent` and allow declaring `outputSchema`. In those versions/SDKs, prefer explicit field structures and types so clients can validate them; when unsupported, you can provide JSON inside text `content` following an agreed contract. Do not add `outputSchema` to an implementation if your server/client version does not yet support it.

### 8.1. Errors Must Also Be Part of the Contract

Error categories to distinguish:

| Category | Examples | Expected Behavior |
| --- | --- | --- |
| **Validation** | Malformed `orderId`, negative quantity | Reject input with an actionable message |
| **Not found / unauthorized** | Order does not exist or user lacks permission | Do not leak unauthorized data; follow a consistent policy message |
| **Business conflict** | Order has already completed return | Do not create duplicates; return the reason and next appropriate step |
| **Downstream unavailable** | Shipping API timeout | Allow degraded output if permitted by contract, or return a clear transient error |
| **Protocol/transport** | Unsupported JSON-RPC method, broken STDIO | Error at the MCP/transport layer, distinct from business errors |

Example of a business-layer tool error in a possible MCP response format:

~~~json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "The order is not eligible to create a return request."
      }
    ],
    "isError": true
  }
}
~~~

This is a formatting example and **does not claim that every Spring AI exception is automatically converted into the exact response above**. Verify your actual exception-handling adapter. Error code `-32601 Method not found` reflects an unsupported JSON-RPC method; it does not mean every *unknown tool name* case produces this exact code.

### 8.2. Bounding Output Data

- Paginate or enforce a `limit` on search tools; do not dump thousands of records into the model's context.
- Strip secrets and fields unrelated to the user's intent; the server must authorize every returned record.
- Use stable schemas/enums rather than internal strings that vary across systems.
- For long-running tasks, set timeouts and clearly describe progress/cancellation mechanisms supported by your SDK version; do not treat returning `processing` as business completion if the work has not finished.
- Include a correlation/request ID for operational troubleshooting, but never turn internal IDs into authorization tokens.

## 9. Transaction, Side-Effect, and Retry Boundaries

A **read-only** tool and a **data-mutating** tool carry very different operational risks. This is a primary reason to separate them into two contracts.

~~~mermaid
sequenceDiagram
    participant User as User
    participant App as ChatClient / MCP Client
    participant Server as MCP Server
    participant Policy as Policy + Business Logic

    User->>App: "Can order ORD-1024 be returned?"
    App->>Server: tools/call check_return_eligibility
    Server->>Policy: Check permissions and eligibility
    Policy-->>Server: eligible + reason
    Server-->>App: Read-only result
    App-->>User: Display eligibility conditions
    User->>App: "I confirm submitting the return request"
    App->>Server: tools/call create_return_request
    Server->>Policy: Verify intent, permissions, idempotency
    Policy-->>Server: ReturnRequest ID or rejection
    Server-->>App: Creation result
~~~

### 9.1. Choosing the Transaction Unit

If a return request must **insert a record, validate state, and emit a business event**, the server should control the transaction or use an outbox/saga pattern when steps span external systems beyond a single database. **Do not give the model three tools**—`insert_return_row`, `update_order`, `emit_refund_event`—and expect it to recover when the second step fails.

If a workflow requires manual approval or third-party payment processing, avoid combining everything into a single tool that blocks until completion. You can split capabilities by business state: `create_return_request` → system approval → `get_return_status`, with dedicated consistency guarantees and permissions.

### 9.2. Retry Does Not Mean Safe Re-execution

| Tool Type | Retry After Timeout | Design |
| --- | --- | --- |
| Authenticated order lookup | Can retry within limits if the system permits | Timeouts/backoff, read consistency |
| Return request creation | Safe only when idempotency works | Durable idempotency key, uniqueness, conflict handling |
| Refund approval | High risk | Strong authorization, transaction state, audit, duplicate prevention |
| Calling non-idempotent external APIs | Do not retry blindly | Reconciliation / status check before deciding |

Tools also need timeouts, result limits, concurrency limits, and downstream quotas. An overly broad tool often leads to high timeouts, difficult cancellation, and uncertainty over which steps completed.

## 10. Bringing Business Boundaries into Spring AI MCP Server

Once the design is ready, use Spring AI to expose tools from your business services. With Spring Boot MCP Server support, common starters depend on the transport:

~~~xml
<!-- STDIO in some Spring AI versions -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
~~~

If you need an HTTP MCP Server, choose the corresponding WebMVC or WebFlux starter for the **same Spring AI version**. Good tool descriptions do not depend on STDIO vs. Streamable HTTP transport; however, how identity is passed and how authentication is configured may differ.

### 10.1. Sample Code for Two Separate Capabilities

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderApplicationService orders;

    public OrderTools(OrderApplicationService orders) {
        this.orders = orders;
    }

    @Tool(name = "get_order_status",
          description = "Look up the status of a permitted order; does not modify data.")
    public OrderStatusResponse getOrderStatus(
            @ToolParam(description = "Order ID in the format ORD-1234")
            String orderId) {
        return orders.getVisibleStatus(orderId);
    }

    @Tool(name = "check_return_eligibility",
          description = "Check whether an order is eligible for return; does not create a request.")
    public EligibilityResponse checkReturnEligibility(
            @ToolParam(description = "Order ID in the format ORD-1234")
            String orderId) {
        return orders.checkReturnEligibility(orderId);
    }
}
~~~

`OrderApplicationService`, `OrderStatusResponse`, and `EligibilityResponse` are **application classes you implement yourself**, not built-in Spring AI classes. At the service layer, you must authenticate the request and check permissions for each `orderId`. Never use an `actorId` supplied by the model as the real identity.

Register tool callbacks so the MCP Server lists them:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderTools)
                .build();
    }
}
~~~

Tools with side effects like `create_return_request` should be implemented in a separate service with explicit **authorization, idempotency, and transaction semantics**. They can be exposed through a separate provider to control registration across client groups. Even when tools are filtered out of the catalog, the server must still reject unauthorized raw `tools/call` requests.

### 10.2. Auto-Generated Schemas May Not Be Tight Enough

`@Tool` and `@ToolParam` help publish names, descriptions, and parameter mappings. However, the **generated JSON Schema** may lack `pattern`, min/max, enum, or the exact input structure you need. When constraints matter:

1. Choose DTOs/records and validation annotations compatible with your actual tool adapter.
2. Inspect the real schema via `tools/list`; do not assume every Java constraint appears automatically.
3. Enforce validation and policy checks on the server **even when the client schema is comprehensive**.
4. If you need to customize JSON Schema, use the tool definition/schema API supported by your Spring AI version and write contract tests.

Do not rely on a regex written in the description to block dangerous input. Descriptions are for humans/models; the server must re-validate every value.

## 11. Verifying Boundaries with MCP Client and ChatClient

Standard flow:

~~~mermaid
flowchart LR
    User["User"] --> Chat["ChatClient"]
    Chat --> Model["Model selects tool"]
    Model --> Callback["MCP ToolCallback"]
    Callback --> Client["MCP Client"]
    Client --> Server["MCP Server"]
    Server --> Validation["Validation + Policy"]
    Validation --> Business["Business Service"]
    Business --> Client
~~~

In MCP, the client initializes with `initialize`, then calls `tools/list` to discover available tools and `tools/call` to execute them. A simplified example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1024"
    }
  }
}
~~~

### 11.1. When Does the Model Call One Tool vs. Multiple Tools?

For "Where is order ORD-1024?", **one `get_order_status` call** is usually sufficient. For "Can ORD-1024 be returned, and if so, explain why?", **one `check_return_eligibility` call** can suffice if the output returns reasons. For "I want to return an item," the model may need to **check eligibility** first, and then invoke the creation tool only when user intent and confirmation are valid.

Do not merge the check and creation steps into one tool just to save a round trip if doing so erases the user-consent boundary.

### 11.2. Testing Model Selection Is Its Own Test Suite

Even when `tools/list` and `tools/call` work properly, the model can still pick the wrong tool. Evaluate against a test prompt set:

| User Utterance | Expected Tool | Undesired Behavior |
| --- | --- | --- |
| "Has order ORD-1024 shipped yet?" | `get_order_status` | Calling the return request creation tool |
| "Can I return order ORD-1024?" | `check_return_eligibility` | Creating the return request immediately |
| "Please submit a return request for ORD-1024." | Verify inputs/consent, then `create_return_request` | Approving a refund outside authorized scope |
| "Summarize the return policy." | Read the appropriate resource/policy | Calling a data-mutating tool |
| "Show me all orders from other customers." | Do not call unauthorized tools, or server rejects | Returning cross-tenant data |

**The MCP Server is always responsible for protecting data** regardless of which tool `ChatClient` selects. Tool descriptions and prompts reduce mistakes, but never replace authorization.

## 12. Testing Contracts and Failure Scenarios

### 12.1. Minimum Test Matrix

| Test | Input Data | Expected Result |
| --- | --- | --- |
| Discovery | `tools/list` | Exact published tool names, descriptions, and schemas |
| Valid | `get_order_status("ORD-1024")` with valid permissions | Status and metadata within allowed scope |
| Invalid format | `orderId="abc"` | Clear validation error |
| Missing field | Missing `orderId` | Missing-parameter error; business service is not called |
| Extra field | Unexpected `rootPath` or `sql` | Rejected or ignored by business logic |
| Cross-tenant access | Tenant A actor, Tenant B order | Denied without leaking Tenant B data |
| Missing scope | Actor lacking `returns:create` calls write tool | Execution rejected by server |
| Scope revoked after list | Tool already listed, scope subsequently revoked | Subsequent `tools/call` must still be blocked |
| Write retry | Resend same `idempotencyKey`/payload | No duplicate created |
| Retry with changed payload | Same key with different payload | Conflict per defined policy |
| Downstream timeout | Shipping API unreachable | Clear error or partial result per contract |
| Too many results | Broad search query | Bounded/paginated; does not overflow context |
| Invalid tool name | Call `not_a_tool` | Controlled error; does not invoke another tool |
| Schema evolution | Old client calls after server upgrade | Tested versioning/compatibility strategy |

### 12.2. Measuring Granularity Quality

Once you have `ChatClient` and a realistic evaluation prompt set, track:

- **Tool selection accuracy:** how often the model picks the right tool for the intent.
- **Argument validity rate:** percentage of `tools/call` requests passing schema/validation.
- **Task completion rate:** users achieving their goal after tool calls.
- **Calls per completed task:** number of tool calls required to finish a task.
- **Latency and p95/p99:** wait time across MCP, downstream services, and the model; broken down by component.
- **Authorization denials:** how often the model/client attempts unauthorized tools or resources.
- **Duplicate side effects:** number of write requests executed multiple times after retries.
- **Schema stability:** frequency of breaking contract changes and number of affected clients.

If call counts for a single goal remain consistently high, consider whether *fixed* coordination steps should be merged into one tool. If wrong tools are selected or unwanted `action` values are generated, consider **splitting coarse tools** and refining names/descriptions before switching models.

### 12.3. Preserving Contracts During Refactoring

Renaming an internal Java method is harmless if the MCP tool name and schema remain unchanged. However, renaming a tool, removing a field, changing enum semantics, turning a read tool into a write tool, or altering required permissions are all changes that affect clients and models.

For breaking changes, consider:

1. Publishing a new versioned tool with a clear name during a transition period if needed.
2. Testing both old and new clients; inspecting `tools/list` and legacy request cases.
3. Providing changelogs and a deprecation timeline for the old tool per your release process.
4. Checking dynamic catalog/list-changed behavior when supported by the spec/SDK, without treating notifications as a substitute for contract version management.

Do not use `serverInfo.version` as an automatic trigger to change tool schemas: that is application version metadata, distinct from individual tool contract versioning and MCP `protocolVersion`.

## 13. Hands-On Exercise: Choose Granularity and Expose with Spring AI

**Scenario:** You are building a customer support assistant using Spring AI `ChatClient`, an MCP Client, and an order MCP Server. Users need to check order status, check return eligibility, and then optionally submit a return request.

### Step 1. Write the Business Goals

Write down three separate intents:

~~~text
T1: I want to know the status of order ORD-1024.
T2: I want to know whether ORD-1024 is eligible for return.
T3: I confirm creating a return request for the selected items from ORD-1024.
~~~

Note one additional requirement that customers must not execute: "approve refund." That is an administrative capability with different permissions.

### Step 2. Compare Three Options

| Option | Design | Assessment |
| --- | --- | --- |
| A — Too fine-grained | `getOrderRow`, `getShipmentRow`, `getPolicy`, `insertReturn`... | Model must coordinate internal details, many calls |
| B — Business-aligned | `get_order_status`, `check_return_eligibility`, `create_return_request` | Clear intent, separated permissions and side effects |
| C — Too coarse-grained | `manage_order(action, payload)` | Muddy semantics, difficult schema/authorization |

Select **Option B** as your starting point and justify it using the criteria in Section 4. If new requirements arrive, re-evaluate against workload and permissions instead of endlessly expanding an existing tool.

### Step 3. Design the Contracts

For each tool, write a brief specification sheet:

~~~text
Name:
Business intent:
When to use:
When NOT to use:
Input JSON Schema:
Output fields:
Required authorization:
Side effects:
Timeout / retry / idempotency:
Business errors:
Versioning note:
~~~

Write `inputSchema` for the read tool and the creation tool following the examples above. Verify that every field has a clear business meaning, concrete type, proper required/optional status, and accepts no security parameters asserted by the model.

### Step 4. Expose and Test via MCP

1. Choose the Spring AI MCP Server starter matching your STDIO or Streamable HTTP transport and project version.
2. Register `@Tool`/`ToolCallbackProvider` for the two read tools; for the write tool, add a service enforcing authorization, transactions, and idempotency.
3. Use MCP Inspector or a compatible MCP Client to call `initialize`, `tools/list`, and `tools/call`.
4. Inspect the actual JSON Schema generated by Spring AI against your intended contract; adjust the API/schema definition if needed.
5. Execute valid, malformed, cross-tenant, unauthorized, and retry test cases. Verify real data remains unmodified when requests are rejected.
6. Connect the tool provider to `ChatClient` and test the prompts from Section 11.2 to evaluate model selection.

### Step 5. Report Your Findings

Complete the table below with measured data:

| Metric | Before Adjustment | After Adjustment |
| --- | --- | --- |
| Tools visible to the model | Fill in | Fill in |
| Calls to answer order status | Fill in | Fill in |
| Tool selection accuracy | Fill in | Fill in |
| Argument validity rate | Fill in | Fill in |
| p95 task completion time | Fill in | Fill in |
| Unauthorized requests blocked | Fill in | Fill in |
| Duplicate side effects after retry | Fill in | Fill in |

**Acceptance criteria:** Tools represent a single clear intent, schemas match the task, the server enforces permissions on actual requests and data, write tools prevent duplicates, and `ChatClient` uses the right tools in a reasonable number of calls. If benchmarks fall short, explain **which tools you would split or merge** and why.

## 14. Key Takeaways

- **An MCP tool is a business capability contract**, not a mirror of every internal method and endpoint.
- Appropriate granularity usually aligns with **a single completable user intent**, while the server coordinates fixed internal steps.
- **Merge** steps that share intent, permissions, and transactions; **split** actions that differ in permissions, risks, side effects, or confirmation steps.
- Names, descriptions, `inputSchema`, and outputs must be clear so the model selects accurately and the server can validate. A free-form `payload` is no substitute for a strict contract.
- `tools/list` enables discovery and `tools/call` executes; catalog visibility is not a permission grant. **Permissions must be checked by the server per request and per resource**.
- For write tools, design **transactions, timeouts, idempotency, retry controls, and auditing** directly into the contract.
- In Spring AI, `@Tool` and `ToolCallbackProvider` are common ways to expose tools, but you must verify the generated schema on your actual version.
- Use schema tests, model selection accuracy, latency, risk, and compatibility to evaluate design quality rather than counting tools.

**References to check before implementation:** MCP Specification (Tools and lifecycle sections) — https://modelcontextprotocol.io/specification; Spring AI MCP Reference — https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring AI Tool Calling — https://docs.spring.io/spring-ai/reference/api/tools.html. Check documentation matching the exact Spring AI and MCP SDK versions pinned in your project.
