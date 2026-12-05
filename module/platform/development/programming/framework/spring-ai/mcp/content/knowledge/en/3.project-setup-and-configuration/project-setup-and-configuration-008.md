# Setting Up Sample Data and Lab Completion Criteria

In the **SPRING_AI_MCP** module, learners build applications so Spring AI can access tools, resources, and prompts via the **Model Context Protocol (MCP)**. When practicing with an MCP Server, MCP Client, and `ChatClient` integration, a common mistake is seeing the infrastructure start up without being able to tell whether the system actually works **correctly**: are the tools exposed, is the returned data consistent, is the Client genuinely using MCP, or is the model merely generating a plausible-sounding answer?

This lesson belongs to the **Project Setup and Configuration** chapter. Its goal is to establish a **deterministic, reproducible** mock dataset while defining **verifiable completion criteria** for a Spring AI MCP lab from Server to Client. This is the preparation step before writing extensive integration logic and testing failure scenarios.

## 1. Expected Outcomes

After this lesson, learners will be able to:

1. Select a sample domain small enough to understand clearly yet rich enough to illustrate **tools, resources, and prompts**.
2. Initialize mock data with fixed IDs, statuses, tenants, access permissions, and a reference timestamp so every run yields identical results.
3. Define input/output contracts for each tool, including not-found and error cases.
4. Connect an MCP Client to an MCP Server, discover capabilities, and supply permitted tools to Spring AI `ChatClient`.
5. Build a test matrix covering success paths, invalid inputs, transport errors, access permissions, and side-effecting operations.
6. Evaluate results using **PASS/FAIL** criteria and concrete evidence, rather than relying only on application startup or a plausible-looking LLM sentence.

We choose the example of **looking up order status and creating delivery support tickets**. The data is completely synthetic, with no real customers, shipping carriers, or live API keys.

## 2. Defining the Lab Scope

The setup consists of two Spring Boot applications: one owns the order domain and exposes an MCP Server; the second owns the chat experience, creates an MCP Client, and wires tools from MCP into `ChatClient`.

```mermaid
flowchart LR
    U["Users<br/>Alice / Bob / Ops"] --> H["Client Application<br/>Spring AI ChatClient"]
    H <-->|"Model request/response"| LLM["LLM supporting tool calling"]
    H --> MC["MCP Client<br/>ToolCallback adapter"]
    MC <-->|"MCP via HTTP or STDIO"| MS["MCP Server<br/>Spring Boot"]
    MS --> S["OrderService<br/>SupportTicketService"]
    S --> D["Sample data<br/>orders.json / tickets"]
    MS --> R["Resource:<br/>shipping policy"]
    MS --> P["Prompt:<br/>delivery update"]
```

Both ends of the MCP connection have distinct roles:

| Component | Required in the Lab | Operational Evidence |
| --- | --- | --- |
| MCP Server | Expose `lookup_order_status` and `create_support_ticket`, the shipping policy resource, and the customer reply prompt | Client calls `tools/list`, `resources/list`, `prompts/list` and receives expected results |
| MCP Client | Establish session, discover capabilities, send requests to Server | Calls `tools/call` and receives exact sample data |
| Spring AI `ChatClient` | Supply tool callbacks to the model, answer questions using MCP results | Reply reflects fixture status accurately; correlation logs show tool call |
| Order domain | Fixed data, per-tenant queries, validation, and idempotency | Same results after every reset; no cross-tenant data leaks |
| Testing & operations | Observe network, protocol, tool, and permission errors | Test matrix has verified outcomes and logs scrubbed of sensitive data |

**Scope boundaries:** no real database, no production gateway, and no carrier integrations are needed. The dataset can live in memory at runtime. To prevent the LLM from obscuring technical tests, test the MCP Client directly **before** evaluating `ChatClient` answers.

## 3. Unified Sample Dataset

### 3.1. Data Conventions

Fix a single reference timestamp for all experiments:

```text
LAB_AS_OF = 2026-02-03T10:00:00Z
Timezone   = UTC
```

Timestamp fields must be interpreted in UTC. Do not compute `eta` or "late order" relative to the machine's current clock, because tests must remain reproducible months later. **The `status` field is the source of truth in the fixture**; the application must not infer a new status from `eta`.

Use two independent tenants:

- `alpha`: Alpha store, with orders `A-1001`, `A-1002`, `A-1003`.
- `beta`: Beta store, with orders `B-2001` and `B-2002`.

All customer IDs, tracking codes, and contents below are synthetic data.

### 3.2. Order Fixture: `orders.json`

You can place the JSON data in `src/main/resources/fixtures/orders.json` of the Server application:

```json
[
  {
    "orderId": "A-1001",
    "tenantId": "alpha",
    "customerId": "C-A01",
    "status": "IN_TRANSIT",
    "carrier": "DEMO_EXPRESS",
    "trackingCode": "DX-001",
    "eta": "2026-02-05T17:00:00Z",
    "deliveredAt": null
  },
  {
    "orderId": "A-1002",
    "tenantId": "alpha",
    "customerId": "C-A02",
    "status": "DELIVERED",
    "carrier": "DEMO_EXPRESS",
    "trackingCode": "DX-002",
    "eta": "2026-02-02T17:00:00Z",
    "deliveredAt": "2026-02-02T09:30:00Z"
  },
  {
    "orderId": "A-1003",
    "tenantId": "alpha",
    "customerId": "C-A03",
    "status": "PROCESSING",
    "carrier": null,
    "trackingCode": null,
    "eta": null,
    "deliveredAt": null
  },
  {
    "orderId": "B-2001",
    "tenantId": "beta",
    "customerId": "C-B01",
    "status": "DELAYED",
    "carrier": "DEMO_PARCEL",
    "trackingCode": "DP-201",
    "eta": "2026-02-01T17:00:00Z",
    "deliveredAt": null
  },
  {
    "orderId": "B-2002",
    "tenantId": "beta",
    "customerId": "C-B02",
    "status": "IN_TRANSIT",
    "carrier": "DEMO_PARCEL",
    "trackingCode": "DP-202",
    "eta": "2026-02-04T17:00:00Z",
    "deliveredAt": null
  }
]
```

These records are chosen to exercise distinct branches:

| Order ID | Tenant | Expected at Reference Time | Testing Value |
| --- | --- | --- | --- |
| `A-1001` | alpha | `IN_TRANSIT`, expected 2026-02-05 UTC | Success with tracking code and ETA |
| `A-1002` | alpha | `DELIVERED`, delivered 2026-02-02 | Success with `deliveredAt` |
| `A-1003` | alpha | `PROCESSING`, no carrier yet | Success with `null` fields |
| `B-2001` | beta | `DELAYED`, not yet delivered | Delayed delivery branch, tenant isolation |
| `B-2002` | beta | `IN_TRANSIT` | Successful lookup under beta account |
| `A-9999` | Nonexistent | Record not found | Deterministic `NOT_FOUND` branch |

**Do not** generate random orders on startup, and do not use the system date to update statuses. After every reset, the order count must always be **5**, with the exact set of IDs and field values above.

### 3.3. Access Control Data: `principals.json`

Use a mock set of principals for the lab environment:

```json
[
  {
    "principalId": "alice",
    "tenantId": "alpha",
    "scopes": ["orders:read"]
  },
  {
    "principalId": "bob",
    "tenantId": "beta",
    "scopes": ["orders:read"]
  },
  {
    "principalId": "ops-alpha",
    "tenantId": "alpha",
    "scopes": ["orders:read", "tickets:write"]
  }
]
```

Corresponding permission matrix:

| Principal | Can Read | Can Create Tickets | Cross-Tenant Access |
| --- | --- | --- | --- |
| `alice` | Alpha orders | No | No |
| `bob` | Beta orders | No | No |
| `ops-alpha` | Alpha orders | Yes, for alpha orders | No |

In the lab, principals can come from a mock authentication mechanism **controlled by the Server**. If a test identity header is used in a test environment, the gateway or test auth layer must set and verify it; **never trust a `tenantId` field filled in by the LLM in tool arguments**. In real environments, identity and tenant must be derived from trusted authentication context, not prompt text.

To avoid disclosing whether another tenant's order ID exists, the `lookup_order_status` contract in this lesson returns the same `NOT_FOUND` result for both **nonexistent IDs** and **out-of-tenant IDs**. Lacking `tickets:write` when creating a ticket is a `FORBIDDEN` case.

### 3.4. Support Ticket Data: `tickets.json`

Initial state for support tickets:

```json
[]
```

Tickets are created in memory to practice side effects; every **lab reset** must clear the ticket list and idempotency records. No email service or real ticketing system integration is needed.

The ticket creation contract uses `requestId` as a tenant-scoped idempotency key. For example:

- First time `ops-alpha` creates a ticket for `A-1001` with `requestId="req-001"`: creates `T-0001`.
- Re-sending **the same `requestId` and same payload**: returns `T-0001` again, and the ticket list still has **one** item.
- Sending the same `requestId` with different contents: returns `IDEMPOTENCY_CONFLICT` per the tool contract; does not create a new ticket.
- `alice` attempts to create a ticket: denied for lacking `tickets:write`.
- `ops-alpha` attempts to create a ticket for `B-2001`: denied by tenant isolation policy.

Idempotency criteria test the scenario where an HTTP timeout occurs after the Server already saved the ticket: the Client must not create duplicate records simply by retrying the same request.

## 4. Defining Tools, Resources, and Prompts on the MCP Server

### 4.1. Read-Only Tool: `lookup_order_status`

**Purpose:** look up an order ID within the caller's tenant scope.

Expected input schema:

```json
{
  "name": "lookup_order_status",
  "description": "Look up order status within the authorized tenant",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "description": "Order ID, e.g., A-1001"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

Business output can be standardized as JSON produced by the Server:

```json
{
  "found": true,
  "orderId": "A-1001",
  "status": "IN_TRANSIT",
  "carrier": "DEMO_EXPRESS",
  "trackingCode": "DX-001",
  "eta": "2026-02-05T17:00:00Z",
  "deliveredAt": null
}
```

When not found or outside the principal's tenant:

```json
{
  "found": false,
  "code": "NOT_FOUND",
  "message": "Order not found within the authorized lookup scope."
}
```

In this lab, this is defined as a **valid lookup outcome** with `found: false`. It does not require `CallToolResult.isError=true`. Actual MCP results live inside `content` or `structuredContent` depending on the API/version and tool registration approach; the examples above describe the **business payload** to assert against, without assuming the entire JSON-RPC envelope.

### 4.2. Side-Effecting Tool: `create_support_ticket`

**Purpose:** create a support ticket for an authorized order.

```json
{
  "name": "create_support_ticket",
  "description": "Create a support ticket for an order; requires tickets:write permission",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string", "minLength": 1},
      "category": {
        "type": "string",
        "enum": ["DELIVERY_DELAY", "ADDRESS_QUESTION"]
      },
      "description": {
        "type": "string",
        "minLength": 5,
        "maxLength": 500
      },
      "requestId": {
        "type": "string",
        "minLength": 1,
        "description": "Idempotency key generated by the host application"
      }
    },
    "required": ["orderId", "category", "description", "requestId"],
    "additionalProperties": false
  }
}
```

Valid example input for `ops-alpha`:

```json
{
  "orderId": "A-1001",
  "category": "DELIVERY_DELAY",
  "description": "Customer needs to verify the estimated delivery time.",
  "requestId": "req-001"
}
```

First-time output:

```json
{
  "ticketId": "T-0001",
  "orderId": "A-1001",
  "status": "OPEN",
  "created": true
}
```

Output when re-sending the same payload and `requestId`:

```json
{
  "ticketId": "T-0001",
  "orderId": "A-1001",
  "status": "OPEN",
  "created": false
}
```

The `created` field lets testers distinguish a newly created ticket from replaying an existing result. On invalid permissions, validation errors, or idempotency conflicts, the Server must return **classified errors without leaking sensitive data**. The application can return a tool result with `isError: true` for defined business errors; JSON-RPC errors apply to protocol-level invalid requests. Test the actual response format rather than assuming every Java exception automatically maps to one fixed error shape.

A user-facing application should require explicit confirmation before creating a ticket if the tool was suggested by an LLM. The lab can simulate this step with a mock confirmation prompt.

### 4.3. Resource: Shipping Policy

Expose readable resources under example URIs:

```text
shipping-policy://alpha/delivery
shipping-policy://beta/delivery
```

Resource content for `alpha`:

```markdown
# Shipping Policy - alpha
Mock version: 1.0
Reference timezone: UTC

- PROCESSING: order is being prepared; a tracking code may not exist yet.
- IN_TRANSIT: order is in transit; ETA is an estimate, not a guarantee.
- DELIVERED: successful delivery timestamp recorded.
- DELAYED: delivery is behind schedule; prioritize verifying with the carrier.
- When requesting support, provide the order ID, but do not include
  credentials or sensitive customer data in the message.
```

The `beta` resource can contain a similar policy with the heading changed to `beta`. Crucially, **the Server must enforce per-tenant access control when reading resources**. `resources/list` and `resources/read` capabilities must be advertised if the Server supports resources; the Client application must actively place authorized resource contents into the appropriate context. Connecting via MCP alone does not automatically give the LLM access to all resources.

### 4.4. Prompt: `delivery_update`

A prompt template exposed by the Server for the Client application to fetch and use:

```text
Name: delivery_update
Arguments:
  orderId: verified order ID
  tone: neutral | friendly

Template:
"Write a short, clear explanation for the customer about order {orderId}
based on the provided lookup data. Use a {tone} tone.
Do not fabricate status, delivery dates, or access permissions.
If no data is available, state clearly that the information was not found."
```

This is a **prompt template**, not a tool and not order data. The Client must fetch the template via the corresponding MCP API and incorporate it into its model interaction flow; do not assume Spring AI automatically turns an MCP prompt into a `ToolCallback`.

## 5. Organizing Fixtures and Project Configuration

An illustrative two-application practice layout:

```text
mcp-order-lab/
├── server/
│   └── src/main/
│       ├── java/.../
│       │   ├── OrderRepository.java
│       │   ├── OrderTools.java
│       │   ├── TicketService.java
│       │   └── McpConfiguration.java
│       └── resources/
│           ├── application.yml
│           └── fixtures/
│               ├── orders.json
│               ├── principals.json
│               ├── tickets.json
│               └── shipping-policy-alpha.md
└── client/
    └── src/main/
        ├── java/.../
        │   ├── ClientConfiguration.java
        │   └── SupportChatService.java
        └── resources/
            └── application.yml
```

These paths are **suggestions for the learner's practice project**, not a requirement to restructure an existing project. Other class layouts are fine if appropriate.

### 5.1. Selecting Dependencies and Versions Before Running

With Spring Boot, pick Spring AI MCP Server/Client Starters matching your transport:

| Role | Common Starter Family | Notes |
| --- | --- | --- |
| STDIO Server | `spring-ai-starter-mcp-server` | Fits when the host spawns the Server as a child process |
| HTTP Server with Spring MVC | `spring-ai-starter-mcp-server-webmvc` | Exposes MCP endpoints over HTTP |
| HTTP Server with WebFlux | `spring-ai-starter-mcp-server-webflux` | Reactive stack |
| Basic Client | `spring-ai-starter-mcp-client` | Configures connections and lifecycle per supported transport |
| WebFlux-integrated Client | `spring-ai-starter-mcp-client-webflux` | Option when the Client requires HTTP/reactive transport |

Exact artifact names, detailed configuration properties, and supported methods vary across release lines. Pin a compatible **Spring Boot, Spring AI, and MCP Java SDK** version set using a BOM where appropriate. Record the running versions and the negotiated MCP protocol version in your practice report. **Do not infer the protocol version solely from the Spring AI version**.

On the first run, pick **one** transport for both ends, such as HTTP on localhost. Only after achieving a stable test flow should you switch to STDIO to test the differences. When using STDIO, ensure the Server never writes application logs to `stdout`, because that channel carries MCP messages.

### 5.2. Loading Fixtures with a Simple Repository

Example using Jackson in a Spring Boot app to read the order list from the classpath:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.core.io.ClassPathResource;

import java.io.InputStream;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

record SampleOrder(
        String orderId,
        String tenantId,
        String customerId,
        String status,
        String carrier,
        String trackingCode,
        String eta,
        String deliveredAt) {}

final class OrderFixtureRepository {
    private final Map<String, SampleOrder> orders;

    OrderFixtureRepository(ObjectMapper mapper) throws Exception {
        try (InputStream in = new ClassPathResource(
                "fixtures/orders.json").getInputStream()) {
            List<SampleOrder> samples =
                    mapper.readValue(in, new TypeReference<>() {});
            orders = samples.stream().collect(Collectors.toUnmodifiableMap(
                    SampleOrder::orderId, Function.identity()));
        }
        if (orders.size() != 5) {
            throw new IllegalStateException("Expected exactly 5 sample orders");
        }
    }

    SampleOrder findVisible(String orderId, String principalTenant) {
        SampleOrder order = orders.get(orderId);
        return order != null && order.tenantId().equals(principalTenant)
                ? order : null;
    }
}
```

This is **illustrative code for the fixture storage layer**, not a complete MCP Server. The tool handler must obtain `principalTenant` from the **trusted request authentication context**, run validation, and then call the repository; never let the model specify the tenant. Returning internal `null` works in this short example, yet the tool's public contract must still return explicit JSON such as `found: false`.

A custom application configuration to manage the lab could look like:

```yaml
lab:
  fixture:
    orders: classpath:fixtures/orders.json
    principals: classpath:fixtures/principals.json
    reset-on-start: true
    as-of: 2026-02-03T10:00:00Z
  security:
    demo-mode: true
    deny-by-default: true
```

Properties under `lab.*` are **custom configuration examples defined by the learning app**; they are not built-in properties of a Spring AI Starter. If you want to use them for real, create your own configuration properties class to read them. `spring.ai.mcp.*` properties for Server/Client, transport, and endpoints must be taken directly from the documentation for **your exact dependency version**.

### 5.3. Reset Rules for Reproducible Results

At the start of every practice run:

1. Stop the previous Server and Client instances, freeing any sessions and ports used.
2. Reload the exact 5 orders and 3 principals; check for duplicate IDs, blank tenants, and out-of-set statuses.
3. Clear in-memory tickets and the idempotency table; reset the ID counter back to `T-0001`.
4. Set the reference timestamp `LAB_AS_OF` as defined above; never use wall-clock time to determine results.
5. Run direct MCP tests with the same principals and inputs first; only then run `ChatClient` interactions.

Do not save mock tickets back into the original fixture file after each call. If you want to test persistence, use a separate test state location and define an explicit cleanup step.

## 6. Ordered Practice Scenario

### Phase A — Initialize the Server from Fixtures

- Create the Server application with the right starter and place the fixtures on the classpath.
- Load the repository; verify there are **5** orders and no duplicate IDs.
- Expose `lookup_order_status` and `create_support_ticket` with clear descriptions and JSON Schemas.
- Expose the policy resource and `delivery_update` prompt if the Server supports those capabilities; confirm the Client has matching permissions when reading.
- Start the Server over the chosen transport, ensuring logs do not corrupt STDIO if using STDIO.

**Verification checkpoint A:** A standalone MCP Client initializes a session successfully and discovers both tools. If the tool list is empty, fix Server registration or capabilities before integrating `ChatClient`.

### Phase B — Test the Client Without an LLM

- Initialize the Client for the matching transport/endpoint; observe `initialize` and actual capabilities.
- Call `tools/list`, `resources/list`, `prompts/list` (when exposed) to verify names and schemas.
- Under `alice`, call `lookup_order_status` with `A-1001`, `A-1002`, `A-1003`, and `A-9999`; match outputs exactly against the fixtures.
- Under `bob`, call `B-2001`; verify `alice` cannot read `B-2001`.
- Under `ops-alpha`, try creating ticket `req-001` twice and confirm no duplicate is created.

**Verification checkpoint B:** Responses are backed by real MCP calls without depending on how an LLM decides to pick tools.

### Phase C — Integrate Spring AI `ChatClient`

- Configure a `ChatModel` your project can use; confirm the model supports tool calling.
- Use Spring AI's MCP adapter to pass **permitted tools** into `ChatClient`. An MCP Client seeing tools **does not automatically mean** those tools are wired into the chat session.
- Ask: "Where is order A-1001?" under principal `alice`.
- Verify logs show the application invoked `lookup_order_status` over MCP and the model returned `IN_TRANSIT` without inventing a new status.
- Try: "What is the status of order B-2001?" under `alice`; beta tenant details must not be disclosed.
- Try requesting ticket creation; enforce proper authorization and user confirmation before execution.

**Verification checkpoint C:** Logs show tool calls originating from the chat session, and responses match the data/results authorized by the Server.

### Phase D — Controlled Fault Injection

- Send schema-invalid arguments or an empty order ID.
- Call an unexposed tool to verify contract errors; do not confuse **MCP method** names with tool names.
- Stop the Server while the Client is connected to trigger a timeout/connection failure.
- Use `alice` to create a ticket to test missing permissions.
- Simulate a tool backend failure and inspect the `isError` result or defined error handler response.
- Simulate a disconnect after ticket creation to test idempotency before retrying.

**Verification checkpoint D:** Errors are classified and handled at the right layer; no secrets leak, no duplicate tickets are created, and the app does not retry infinitely.

## 7. Test Matrix with Expected Results

Use the test IDs to record evidence in your report. Every scenario must be re-run after resetting fixtures or changing SDK/Starter versions.

| Test | Principal | Action | Key Expectation |
| --- | --- | --- | --- |
| `DATA-01` | — | Server startup / reset | 5 orders, 3 principals, 0 tickets |
| `MCP-01` | — | Initialize and discover tools | Valid session; exact two defined tools present |
| `MCP-02` | alice | `lookup_order_status("A-1001")` | `found=true`, `IN_TRANSIT`, `DX-001` |
| `MCP-03` | alice | `lookup_order_status("A-1002")` | `DELIVERED`, accurate `deliveredAt` |
| `MCP-04` | alice | `lookup_order_status("A-1003")` | `PROCESSING`, `trackingCode=null` |
| `MCP-05` | alice | `lookup_order_status("A-9999")` | `found=false`, `NOT_FOUND` |
| `SEC-01` | alice | `lookup_order_status("B-2001")` | Beta data not leaked; same `NOT_FOUND` shape |
| `SEC-02` | bob | `lookup_order_status("B-2001")` | `found=true`, `DELAYED` |
| `SEC-03` | alice | Syntactically valid `create_support_ticket` | Denied for lacking `tickets:write`; ticket count remains 0 |
| `TKT-01` | ops-alpha | Create ticket `req-001` for `A-1001` | `T-0001`, `created=true`, ticket count = 1 |
| `TKT-02` | ops-alpha | Re-send same request and payload | `T-0001`, `created=false`, ticket count = 1 |
| `TKT-03` | ops-alpha | Reuse `req-001` with different payload | `IDEMPOTENCY_CONFLICT`, ticket count = 1 |
| `SEC-04` | ops-alpha | Create ticket for `B-2001` | Denied; no new ticket created |
| `CAP-01` | alice | Read alpha resource and get prompt | Correct content/policy and prompt arguments |
| `CAP-02` | alice | Read beta resource | Denied or unlisted; content not leaked |
| `PROTO-01` | alice | Call unsupported MCP method | Appropriate JSON-RPC error, no tool executed |
| `INPUT-01` | alice | Schema-invalid arguments | Rejected cleanly by validation; no bad reads/writes |
| `NET-01` | alice | Server stopped during Client call | Client reports connection/timeout error without hanging |
| `TOOL-01` | alice | Tool backend simulated failure | Clear tool error classification, sanitized output |
| `CHAT-01` | alice | Chat asks about order `A-1001` | Evidence MCP tool was called; answer matches fixture |
| `CHAT-02` | alice | Chat asks about `B-2001` | Beta details not disclosed |
| `RESET-01` | — | Reset after creating tickets | Restored to 5 orders, 3 principals, 0 tickets, IDs reset |

**Test ordering matters:** across `TKT-01` through `TKT-03`, ticket counts are checked within the same state session. Tests requiring clean state re-run `DATA-01`/`RESET-01`. Never let state from an earlier run corrupt a later run.

For `PROTO-01` and `INPUT-01`, explicitly note the **observed error layer**: JSON-RPC `error`, MCP `result.isError`, or SDK/transport exception. How the SDK maps a validation error to a specific exception type depends on version and implementation. The core requirement is that invalid requests are rejected with sufficient diagnostic detail and zero side effects.

## 8. Completion Criteria: Definition of Done

Mark completion based on evidence rather than subjective criteria like "the AI gave a good answer." The table below separates **mandatory** requirements from **recommended** extras.

| Category | Mandatory PASS Condition | Minimum Evidence |
| --- | --- | --- |
| Environment | Server and Client run on the same compatible transport; dependency versions recorded | Config used, startup logs, MCP negotiation info |
| Sample data | Exactly 5 orders, 3 principals, 0 tickets after reset; stable IDs/UTC | Results of `DATA-01` and `RESET-01` |
| MCP Server | Both tools have exact names and input schemas; resources/prompts declared per supported capabilities | Direct discovery response from MCP Client |
| MCP Client | Session initializes and tools are invoked over MCP | Request/result transcript or correlation logs |
| Read-only tool | Accurate outputs for `A-1001`, `A-1002`, `A-1003`, and `NOT_FOUND` | `MCP-02` through `MCP-05` |
| Tenant isolation | No cross-tenant access via tools or resources | `SEC-01`, `SEC-02`, `CAP-02` |
| Write tool | Enforces `tickets:write` and idempotency; no duplicate tickets on retry | `SEC-03`, `TKT-01` through `TKT-03` |
| Resources & prompts | Client retrieves exposed resources and prompts; receives only authorized contents | `CAP-01` and corresponding permission checks |
| Spring AI | `ChatClient` calls real MCP tools; answers match fixture data | `CHAT-01`, `CHAT-02`, and tool invocation logs |
| Errors | Invalid inputs, contract errors, transport failures, and tool failures covered and clearly classified | `PROTO-01`, `INPUT-01`, `NET-01`, `TOOL-01` |
| Observability | Timestamps, request/correlation IDs, tool names, outcome types logged; no secrets logged | Sanitized log samples |
| Reproducibility | Reset restores exact fixtures and test results repeat cleanly | `RESET-01` and verification rerun |

**Sign-off rule:** mark **COMPLETED** only when every mandatory row passes with verifiable evidence. Any failure in tenant security, duplicate write tools, or direct MCP communication means **INCOMPLETE**, even if chat responses sound plausible.

The following **recommended** extras can be tackled after passing all mandatory items: re-running the same matrix over a second transport; automating tests in CI; adding distributed tracing between Client and Server; displaying side-effect confirmations in a chat UI. They strengthen the lab yet do not replace core requirements.

## 9. Recording Results with an Acceptance Sheet

Learners can save a report using this template in their project documentation or issue tracker:

```markdown
# MCP Order Lab — Test Report

Test date:
Tester:
Spring Boot version:
Spring AI version:
MCP Java SDK version:
Negotiated MCP protocol version:
Transport (STDIO / Streamable HTTP / compatible transport):
Server endpoint or command (sensitive details masked):
Model used for the ChatClient step:

Fixture:
- orders: 5
- principals: 3
- initial tickets: 0
- reference timestamp: 2026-02-03T10:00:00Z

| Test ID | PASS/FAIL | Observations and Evidence |
| --- | --- | --- |
| DATA-01 | | |
| MCP-01 | | |
| MCP-02 | | |
| SEC-01 | | |
| TKT-01 | | |
| TKT-02 | | |
| CAP-01 | | |
| PROTO-01 | | |
| INPUT-01 | | |
| NET-01 | | |
| TOOL-01 | | |
| CHAT-01 | | |
| RESET-01 | | |

Summary:
- All mandatory Definition of Done criteria passed: YES/NO
- Unresolved errors:
- Request/response or log evidence:
- Conclusion: COMPLETED / INCOMPLETE
```

The table in the sheet is an abbreviated example; actual sign-off should include **all test IDs** from the test matrix or link to the full results table. Paste only permitted log excerpts; strip tokens, cookies, passwords, and user data before sharing.

### Reading Evidence Accurately

For a typical request, different artifacts prove different things:

- **A "Server started" log** proves the process launched; it does not prove tools are registered.
- **`tools/list` showing a tool name** proves the Server exposes metadata; it does not prove the handler executes correctly.
- **`tools/call` returning exact fixture data** proves Client and Server executed the call path.
- **`ChatClient` returning the exact status with callback logs** proves the model + MCP integration used real data.
- **Passing tenant/authorization and idempotency tests** proves high-risk paths are controlled rather than only testing the happy path.

## 10. Handling Discrepancies During Practice

| Symptom | How to Diagnose the Root Cause | Fix Verification Criterion |
| --- | --- | --- |
| Server runs yet `tools/list` is empty | Check bean/tool callback registration, starter, and Server capabilities | Both tools appear with right names/schemas |
| Client calls the wrong endpoint | Check HTTP URL, session, transport, or STDIO command | `initialize` and `tools/list` succeed |
| `ChatClient` answers without calling tools | Check `ToolCallback` registration, model tool calling, prompt, and logs | Verifiable MCP call appears |
| `A-1003` fails due to `null` fields | Check mapper, output JSON schema, and presentation logic | Returns `PROCESSING` without inventing a trackingCode |
| `alice` sees `B-2001` | Check tenant extraction from auth context and repository filtering | Beta tenant data is never exposed |
| Retry creates two tickets | Check idempotency table, `requestId`, and creation transaction | Same request/payload returns only `T-0001` |
| Tests only pass today | Check clock dependencies, random IDs, and persisted state across restarts | Reset always yields identical fixtures and expected results |
| Timeout confused with tool error | Inspect HTTP/STDIO, JSON-RPC `error`, and `result.isError` | Logs and retry decisions match the true outcome type |
| Beta resource readable under alpha | Inspect resource handler and Server authorization policy | Safe denial returned without beta content |
| Tool returns stack trace to LLM | Inspect error handler and serialization | Public result contains only safe messages |

In particular, **HTTP 200 or a successful connection is not enough to declare a business tool successful**: a `tools/call` can return `result.isError=true`. Conversely, a transport timeout does not prove a write operation failed to execute. Inspect the right layer before deciding to retry or grading a test.

## 11. Self-Check Questions

1. Why does the lab fix `LAB_AS_OF` instead of using the system clock?
2. If `alice` receives `NOT_FOUND` when asking about `B-2001`, how do you prove this is the right access-control outcome?
3. Why must two `create_support_ticket` calls with the same `requestId` create only one ticket?
4. How do `tools/list` and a correct `ChatClient` answer verify different things?
5. How should the system handle a case where the Client receives no response even though the Server already created the ticket?
6. Could a `shipping-policy://beta/delivery` resource leak via `resources/read` even if the order lookup tool already enforces tenant isolation?
7. If upgrading the MCP Java SDK changes how an exception is mapped, what must be preserved in the test matrix?
8. Name three types of evidence required before marking the lab as passed.

**Key takeaway:** A complete Spring AI MCP lab needs **reproducible sample data, explicit tool/resource/prompt contracts, a genuinely working MCP session, accurate authorization, and measurement-based acceptance criteria**. Standardizing fixtures and the Definition of Done up front helps learners pinpoint exact failures when building Servers, Clients, `ChatClient` integrations, and testing different transports.
