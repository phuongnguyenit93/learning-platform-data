# Elicitation for Controlled User Input Requests

## 1. Problem Statement: A Tool Needs Information the User Has Not Yet Provided

In a **Spring AI MCP** system, an assistant built with `ChatClient` might receive a request: "Change the delivery window for order A123." The MCP Server handling shipping needs to know the **new delivery window** and possibly a **note for the delivery driver**. However, the user's message did not include those two details.

There are several ways to handle this, and two common ones lead easily to bugs:

- The model guesses that the user wants morning delivery and sends a `tools/call` with fabricated data.
- The MCP Server returns a generic "missing parameter" error, causing the app to show a technical error even though it could have asked the user clearly.

**MCP Elicitation** is an *optional* capability that lets an MCP Server **ask the MCP Client/host to collect additional information from the user** while an active request is being processed. The host decides whether to display a prompt UI; the user can accept, decline, or cancel; and the result is sent back to the server under the protocol contract.

For example, the server can ask the user to choose:

- Desired window: `AM` (morning) or `PM` (afternoon).
- Delivery note: optional text, up to 200 characters.

After receiving a valid response, the server can **prepare a change draft**. Actually modifying the delivery schedule must still follow **authentication, authorization, order-status checks, and execution confirmation** per business rules. Elicitation is not a license to bypass those steps.

This lesson belongs to the **Request Context and Optional MCP Features** chapter of the **SPRING_AI_MCP** module. You will learn how Elicitation differs from a question posed directly by an LLM, how capabilities are negotiated, the request lifecycle, how to integrate it across MCP Server/Client, and when to reject due to security or missing support.

### Learning Objectives

After this lesson, you can:

1. Explain why Elicitation is a **server-to-client request inside the context of an active request**, rather than a chat turn decided independently by an LLM.
2. Read `elicitation/create` messages and `accept`, `decline`, and `cancel` outcomes.
3. Design tight `requestedSchema` definitions and recognize that not every arbitrary JSON Schema construct is supported.
4. Build an MCP Host UI that collects **the minimum necessary data** without fabricating answers for the user.
5. Separate business drafts, execution permissions, and transaction confirmation.
6. Distinguish UI errors, timeouts, disconnections, invalid schemas, and clients lacking the capability.
7. Propose Elicitation tests in a Spring AI MCP architecture using STDIO or Streamable HTTP.

## 2. What Is Elicitation and What Is It Not?

### 2.1. Reverse Request Mechanism from MCP Server to MCP Client

In the normal flow, the MCP Client calls the MCP Server using `tools/call`, `resources/read`, or `prompts/get`. With Elicitation, **while processing an appropriate request**, the server can issue an additional `elicitation/create` request **in the reverse direction**: server → client.

The client or host routes that request to the user interface, captures the choice, and sends a response back to the server. Only then does the server resume the original task.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Spring AI Host / UI
    participant C as MCP Client
    participant S as MCP Server
    participant B as Delivery Service
    U->>H: Change delivery window for order A123
    H->>C: tools/call(propose_delivery_change, A123)
    C->>S: MCP tools/call
    S->>B: Initial order and permission checks
    B-->>S: Missing new delivery window
    S->>C: elicitation/create (form, requestedSchema)
    C->>H: Ask user for additional data
    H->>U: Form to pick AM/PM and note
    alt User accepts
        U-->>H: AM, note, Accept
        H-->>C: action=accept, content
        C-->>S: Elicitation response
        S->>B: Revalidate and create draft
        B-->>S: Draft + pending status
        S-->>C: Tool result: draft only
        C-->>H: Tool result
        H-->>U: Display draft; separate confirmation needed to apply
    else Decline or cancel
        U-->>H: Decline / Cancel
        H-->>C: action=decline or cancel
        C-->>S: Elicitation response, no data
        S-->>C: Tool result: no changes made
        C-->>H: Non-continuation result
        H-->>U: Inform that no change was applied
    end
```

This diagram shows intended responsibilities—**it does not claim every SDK automatically builds forms**. With Spring AI, check your MCP Java SDK version and supported extension points to implement server-side reverse requests and host handling.

### 2.2. How Elicitation Differs from Related Mechanisms

| Mechanism | Initiator | Target | When Used |
|---|---|---|---|
| Ordinary `ChatClient` question | LLM/host in conversation | User | Model needs intent clarification before choosing a tool |
| MCP `elicitation/create` | MCP Server inside request context | MCP Client/host, usually shown to user | Tool already started; server identifies specific needed data |
| MCP `completion/complete` | Client | Server | Suggests parameter values for prompt/resource templates when supported |
| MCP `prompts/get` | Client | Server | Retrieves parameterized message templates; does not ask the user |
| MCP `sampling/createMessage` | Server (when supported by client) | Client/host | Server asks host for a model generation turn, not direct user input |
| `tools/call` | Client | Server | Requests executing a named tool with arguments |

**An LLM question does not automatically become `elicitation/create`.** Elicitation has a request/response contract, schema, and explicit action values defined by MCP. Conversely, a host is not forced to use Elicitation if the workflow simply collects user input in the UI before calling a tool.

### 2.3. Why Must It Be Bound to Request Context?

Elicitation is a mechanism for a server handling a request to **gather data needed specifically for that request**. It is not a channel for a server to pop up dialogs arbitrarily at any time or repeatedly ask for unrelated personal data.

Under MCP's request-context model, server → client requests such as Elicitation must be handled within the valid scope of a client-initiated request. Specific conditions and supported message shapes depend on the protocol/transport version. Once the parent request finishes or is cancelled, old form responses must never trigger new operations.

Example: if a user asked to **read a policy document**, a server suddenly demanding their shipping address is abnormal. The host should reject it as unrelated to the original intent, even if the JSON structure is valid.

## 3. Capability Negotiation: Never Assume Support Without Negotiation

### 3.1. Client Advertises Elicitation Capability

During `initialize`, both ends exchange protocol versions and capabilities. An MCP Server should send Elicitation only when the client advertised the corresponding capability and the execution path permits handling it.

Example `params` in `initialize` for a protocol variant supporting the `elicitation` capability:

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": {
    "elicitation": {}
  },
  "clientInfo": {
    "name": "support-assistant",
    "version": "1.0.0"
  }
}
```

This is an **illustrative capability structure**, not a guarantee that a Spring AI MCP Client starter advertises `elicitation` by default. In newer MCP versions, the capability may distinguish interaction modes such as **form** and **URL-based elicitation**. Use the format of the negotiated protocol/SDK version instead of sending unsupported fields.

A client **without a UI** (such as a background worker, batch job, or CI task) may be unable to collect interactive input. It must **omit advertising** unimplemented features, or provide a handler that safely declines per SDK version. Never let an LLM fill out the form on the user's behalf.

### 3.2. Support Decision Table

| State | What Should the Server Do? | What Should the Host Do? |
|---|---|---|
| Client advertises matching Elicitation, UI ready | May send request inside valid context | Render requested fields and let user decide |
| Client omits Elicitation | Do not call `elicitation/create` | Never fabricate acceptance |
| Client has capability but UI temporarily unavailable | Handle error/cancel and offer sensible fallback | Report inability to complete prompt |
| User actively declines | Do not proceed with data-dependent branch | Send `decline`; send no fake form fields |
| Parent request timed out/cancelled | Never use late replies for new actions | Close form and invalidate stale submission |
| Schema unsupported by client | Narrow schema, use another UX, or return missing-parameter result | Refuse to render unsafe/unsupported form |

### 3.3. Form Mode and URL Mode

**Form mode:** the host renders typed input fields per `requestedSchema`. This is the primary mode for our exercise: picking a delivery window, adding notes, etc.

**URL mode:** some MCP versions support directing the user to a server-provided URL through a controlled flow. This mode carries distinct security requirements: validating destinations, preventing phishing, controlling redirects, and enabling only on versions where both client and server genuinely support it. Never assume URL mode is mandatory or built into every Spring AI release. Never collect passwords, tokens, OTP codes, or payment details via an ordinary form simply because a server asks.

Do not mix form and URL modes by injecting an invalid `url` field into `requestedSchema`. Use only the request shapes defined by the negotiated protocol.

## 4. `elicitation/create` Message and Response Lifecycle

### 4.1. Request Sent by the MCP Server

While processing `tools/call`, the MCP Server needs to ask for the delivery window. Example JSON-RPC request using **form-based elicitation**:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "method": "elicitation/create",
  "params": {
    "message": "Choose a new delivery window for order A123. No order changes will be made until you confirm the apply step.",
    "requestedSchema": {
      "type": "object",
      "properties": {
        "deliveryWindow": {
          "type": "string",
          "title": "Delivery Window",
          "description": "Select AM (morning) or PM (afternoon)",
          "enum": ["AM", "PM"]
        },
        "deliveryNote": {
          "type": "string",
          "title": "Note for delivery driver",
          "description": "Do not enter passwords, OTP codes, or card details",
          "maxLength": 200
        }
      },
      "required": ["deliveryWindow"]
    }
  }
}
```

Notes:

- The request **travels server → client**, the opposite direction from `tools/call`.
- `id: 201` is the JSON-RPC ID for this Elicitation request—**not** the original `tools/call` request ID, and not an order ID.
- `message` should clearly state the **purpose**, **needed information**, and **what happens upon acceptance**.
- `requestedSchema` describes the form data; the server should not rely on a model to interpret free-form strings instead of enforcing schema.
- Some newer versions require extra structure such as `mode`; this example uses the classic form shape—check your SDK/version before implementing.
- `title`/`description` make the UI friendlier, yet the host must still enforce server trust boundaries.

### 4.2. Limits of `requestedSchema`

In **form** variants of MCP Elicitation, schemas are a **restricted subset of JSON Schema**, focused on simple fields that UIs can render and users can verify. Never assume full JSON Schema support such as `$ref`, `oneOf`, deeply nested objects, arbitrary arrays, or custom validations.

Commonly used types when supported by the version:

| Field | Illustrative Type | Meaning |
|---|---|---|
| `deliveryWindow` | `string` with `enum` | Pick one valid window |
| `deliveryNote` | `string` with length limit | Supplemental text |
| `allowContact` | `boolean` | Allow delivery contact per business rules |
| `quantity` | `integer` with bounds | Valid quantity when appropriate |
| `rating` | `number` with bounds | Numeric value per supported schema |

Adding new fields to `required` can break older clients. When a field is not in `required`, do not treat `null` as valid or assume the SDK inserts defaults. The server must independently check **presence/absence**, **types**, **allowed values**, and **business rules**.

### 4.3. When the User Accepts

The MCP Client can respond to request `id: 201` as follows:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "action": "accept",
    "content": {
      "deliveryWindow": "PM",
      "deliveryNote": "Call before delivery"
    }
  }
}
```

`action: accept` means the user **agreed to submit the entered data**—not necessarily that they approved the final transaction. If your workflow places orders, issues refunds, transfers funds, or deletes resources, you still need a **dedicated transaction verification/approval step** commensurate with business risk.

The server must revalidate `content`. UI data could be modified unexpectedly, originate from an untrusted client, or become stale because the underlying record changed after the form opened.

### 4.4. When the User Declines or Cancels

Declining a data collection request:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "action": "decline"
  }
}
```

Cancelling an active interaction:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "action": "cancel"
  }
}
```

In UX practice, these can be distinguished as:

- **Decline:** the user saw the request and **chose not to provide the data**.
- **Cancel:** the user **aborted the operation** or the interaction did not continue.

Follow the exact semantics implemented by your MCP SDK/host version. Crucially: **no valid data exists to continue operations depending on the requested fields**. The server must never replace `decline` or `cancel` with a guessed `"PM"` value.

### 4.5. One Prompt Is Not Permanent Access

An Elicitation outcome is scoped to the **in-flight call**. Never cache `accept` as blanket permission to reschedule all other orders automatically. If data is stored for session recovery, track owner identity, purpose, expiration, permission scope, deletion mechanisms, and privacy controls per system policy.

## 5. UI Requirements: Ask Only What Is Truly Needed

### 5.1. Clearly Communicate Purpose and Scope

The host can render a form structured like:

```text
ADDITIONAL INFORMATION REQUESTED
Source: Application-verified shipping MCP Server
Order: A123
Purpose: Prepare a delivery window change proposal

New delivery window (required)
[ ] Morning (AM)
[ ] Afternoon (PM)

Note (optional, max 200 characters)
[________________________________________]

[Accept and Submit] [Decline] [Cancel]
This info only prepares a proposal; the schedule is not changed yet.
```

This is a **UX template**, not a UI built automatically by Spring AI. The server name in the UI should reflect the **verified connection**, not just a self-declared `serverInfo.name` string. If a request arrives from a server not authorized to collect info, the host must block it or warn the user before displaying anything.

### 5.2. Minimal Data Collection Best Practices

1. Ask only for missing fields needed to fulfill the **original purpose**.
2. Do not re-ask for data already present and verified in request context.
3. Bound field count, length, types, allowed values, and wait time.
4. Clearly mark required/optional fields and the impact of accepting.
5. Let users decline/cancel without treating it as a user error.
6. Never disguise the fact that the request originated from an external MCP Server.
7. Never auto-fill the form with LLM-"predicted" values.
8. Never log sensitive user inputs verbatim into general logs or traces.
9. Rate-limit prompts so servers cannot spam the user.
10. If the user is on a non-interactive interface, take a safe fallback.

### 5.3. Distinguishing Supplemental Input from Execution Consent

For a reschedule request, picking `PM` and clicking Accept may only signify consent to **provide the new window**. The actual transaction should follow:

```mermaid
flowchart TD
    A[Delivery reschedule request] --> B{Missing info?}
    B -->|Yes| C[elicitation/create]
    B -->|No| F[Validate + create draft]
    C --> D{action?}
    D -->|accept| E[Revalidate content on server]
    D -->|decline/cancel| X[End safely, write no data]
    E --> F
    F --> G[Return draft and expected impact]
    G --> H{User confirms applying change?}
    H -->|No| X
    H -->|Yes| I[Auth + ACL + state check + idempotency]
    I --> J{Valid?}
    J -->|Yes| K[Apply change and return verified result]
    J -->|No| L[No change, return appropriate reason]
```

For read-only actions or side-effect-free suggestions, a final transaction confirmation step may not be needed. For sensitive operations, however, **Elicitation acceptance never substitutes for explicit action approval**.

## 6. Integrating into Request Context and the MCP Lifecycle

### 6.1. Binding Elicitation to the Original Tool Call

In a multi-user system, two users can simultaneously reschedule two different orders. Never use a global variable `lastElicitationResponse` to match forms to requests. Server/host must retain at least:

| Internal Record | Role |
|---|---|
| `requestId` / correlation ID | Links original request and Elicitation step |
| `elicitationRequestId` | Matches server→client response to the exact JSON-RPC request |
| Authenticated actor/tenant | Enforces permissions for the right user |
| MCP connection/session | Prevents reading responses from another server/session |
| `orderId` and business purpose | Prevents reusing a form for another object |
| Deadline/cancellation token | Rejects late replies after the request ends |
| Business state before prompting | Detects changes made between opening the form and accepting |

**The link between parent request and Elicitation must live inside the SDK's real execution context.** Never try to infer context from an ID written by the LLM inside arguments.

### 6.2. State Machine Example

```mermaid
stateDiagram-v2
    [*] --> STARTED: Receive tools/call
    STARTED --> CHECKING: Authenticate and check state
    CHECKING --> READY: All inputs present
    CHECKING --> WAITING: Client supports elicitation, input missing
    CHECKING --> UNSUPPORTED: Client lacks support
    WAITING --> VALIDATING: action=accept
    WAITING --> ABORTED: action=decline/cancel
    WAITING --> ABORTED: Timeout / parent request cancelled
    VALIDATING --> READY: Input and permissions still valid
    VALIDATING --> REJECTED: Invalid / stale / unauthorized input
    READY --> DRAFTED: Draft created, not committed
    DRAFTED --> [*]
    UNSUPPORTED --> [*]
    ABORTED --> [*]
    REJECTED --> [*]
```

MCP Elicitation does not require the server to hold a database transaction open while waiting for the user. **Never hold row locks or DB connections indefinitely while a form is open.** Read and verify state at the start; when a reply arrives, recheck inside a fresh transaction or via optimistic version checks.

### 6.3. Differences Between STDIO and Streamable HTTP Transports

| Aspect | STDIO | Streamable HTTP |
|---|---|---|
| Protocol channel | `stdin`/`stdout` between host and child process | HTTP POST using JSON or SSE |
| Server→client request | Sent within protocol/SDK-supported context | May travel on response stream tied to parent request |
| User interaction | Process-launching host must still supply UI/handler | HTTP host also needs UI/handler; HTTP does not generate forms |
| Disconnections | Process dies, `stdin`/`stdout` closes, host cancels | Socket timeout, proxy/stream closes, session expires |
| Context tracking | Tied to request and process lifecycle | Tied to authenticated request/session; session ID is not permission |
| Logging | Never write normal logs to `stdout` | Never leak form contents/tokens in logs |

Over Streamable HTTP, a server should not rely on **sending unsolicited requests anytime**; Elicitation must be bound to request context per negotiated MCP version rules. Proxies, SSE, and timeouts can affect waiting for replies; test end-to-end over the real transport.

### 6.4. Request Cancellation and Timeouts

If the user closes the form, navigates away, or the parent request exceeds its deadline:

1. Host detects the UI no longer belongs to an active request.
2. Sends cancellation or termination status via SDK-supported APIs if still connected.
3. Server releases waiting resources and executes nothing after cancellation.
4. Late responses must be discarded or return an error, triggering no new actions.
5. If temporary drafts were stored, apply expiration and cleanup policies.

Never interpret a timeout as `accept`, and never assume every SDK callback finishes cleanly when a socket drops; always implement backend safety guards.

## 7. Spring Boot Example: Decoupling Business Logic from Elicitation

### 7.1. Data Model

Suppose the server manages a delivery-schedule proposal service. Elicitation only gathers input; the Spring service handles validation, permission checks, and draft creation.

```java
package dev.example.delivery;

public record DeliveryDraft(
        String orderId,
        String deliveryWindow,
        String deliveryNote,
        String outcome
) {}
```

```java
package dev.example.delivery;

public enum DeliveryWindow {
    AM, PM
}
```

In this learning example, `outcome` might be `DRAFT_READY` or an earlier error. In production, use a clearer enum or record along with draft version/expiration.

### 7.2. Service Revalidating After Receiving Input

```java
package dev.example.delivery;

import java.util.Map;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class DeliveryDraftService {

    private final Set<String> allowedOrders = Set.of("A123", "A124");

    public DeliveryDraft prepare(
            String orderId, String rawWindow, String rawNote) {

        if (orderId == null || !orderId.matches("A[0-9]{3}")) {
            throw new IllegalArgumentException("Invalid orderId");
        }

        // Production: actor/tenant must be authenticated from trusted
        // request context, and permission on orderId checked in backend.
        if (!allowedOrders.contains(orderId)) {
            throw new IllegalArgumentException(
                    "Cannot prepare a proposal for the requested order");
        }

        DeliveryWindow window;
        try {
            window = DeliveryWindow.valueOf(rawWindow);
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new IllegalArgumentException(
                    "deliveryWindow must be AM or PM", ex);
        }

        String note = rawNote == null ? "" : rawNote.strip();
        if (note.length() > 200) {
            throw new IllegalArgumentException(
                    "deliveryNote must not exceed 200 characters");
        }

        // Do not call repository.save() or reschedule APIs at this step.
        return new DeliveryDraft(
                orderId,
                window.name(),
                note,
                "DRAFT_READY");
    }
}
```

The service **never calls Elicitation itself**. It assumes it received input from an MCP Server-handled, authorized flow. `allowedOrders` is purely demo data, not production authentication. With real data, verify actor/tenant permissions, order state, and reschedule eligibility.

Here, Java parses `rawWindow` via an enum; even if the client already sent schema-valid `"AM"`, the server revalidates to protect against out-of-UI tampering. Notes must never be treated as executable commands: they are text data requiring dedicated storage, display, and escaping rules.

### 7.3. MCP Handler Pseudocode: Where Is Elicitation Called?

To avoid showing Java signatures not guaranteed across every Spring AI/MCP Java SDK release, the flow below is **pseudocode** illustrating where the server integrates with **request context**:

```text
handle tools/call("propose_delivery_change", arguments, requestContext):
    actor = authenticateFromTrustedContext(requestContext)
    orderId = validateOrderId(arguments.orderId)
    authorize(actor, orderId, "VIEW_AND_PREPARE_CHANGE")

    if arguments.deliveryWindow is provided:
        deliveryWindow = arguments.deliveryWindow
        deliveryNote = arguments.deliveryNote
    else:
        if not requestContext.clientCapabilities.supportsElicitationForm:
            return toolResult(
                outcome="INPUT_REQUIRED",
                message="Need AM/PM choice; client does not support form Elicitation")

        response = await requestContext.sendServerToClientRequest(
            method="elicitation/create",
            params={
                message: "Choose a new window for order " + orderId,
                requestedSchema: deliveryWindowSchema
            },
            deadline=theOriginalRequestDeadline
        )

        if response.action == "decline":
            return toolResult(outcome="DECLINED", message="User declined")
        if response.action == "cancel":
            return toolResult(outcome="CANCELLED", message="Request cancelled")
        if response.action != "accept":
            return toolError("Invalid elicitation response")

        deliveryWindow = response.content.deliveryWindow
        deliveryNote = response.content.deliveryNote

    revalidateActorAndOrderState(actor, orderId)
    draft = DeliveryDraftService.prepare(
        orderId, deliveryWindow, deliveryNote)

    return toolResult(draft, message="Draft created only; schedule unchanged")
```

Names like `requestContext.sendServerToClientRequest` and `supportsElicitationForm` describe **required capabilities**, **not built-in Java APIs**. In real implementation, consult your exact Spring AI/MCP Java SDK version: how server handlers receive context, which Elicitation APIs are exposed, how client capabilities are read, and how timeouts/cancellation work. In particular, never assume `@Tool` automatically pops up an Elicitation form when an argument is missing.

### 7.4. Registering Tools and Distinguishing Fallback Options

In some projects, you can provide an ordinary tool accepting all parameters upfront for hosts that do not support Elicitation. For example:

```java
package dev.example.delivery;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class DeliveryTools {
    private final DeliveryDraftService service;

    public DeliveryTools(DeliveryDraftService service) {
        this.service = service;
    }

    @Tool(
        name = "preview_delivery_change",
        description = "Create a delivery window change draft; does not apply changes")
    public DeliveryDraft previewDeliveryChange(
            @ToolParam(description = "Order ID A123") String orderId,
            @ToolParam(description = "AM or PM") String deliveryWindow,
            @ToolParam(
                description = "Optional note up to 200 characters",
                required = false) String deliveryNote) {
        return service.prepare(orderId, deliveryWindow, deliveryNote);
    }
}
```

This method is a **standard tool** using `@Tool`/`@ToolParam`, registrable with `MethodToolCallbackProvider` per compatible MCP Server starters. It does not emit `elicitation/create`. When a host lacks Elicitation support, the host can **ask the user upfront** for `deliveryWindow` and then invoke `preview_delivery_change` with complete inputs.

In either approach, never let the LLM invent `deliveryWindow` if the user has not chosen it. Explicit user clarification is required.

## 8. MCP Client/`ChatClient` Side: Who Actually Interacts with the User?

### 8.1. The Host Must Provide a Trusted Handler

The Spring AI MCP Client starter can establish STDIO/HTTP connections and expose tool definitions as callbacks. Yet having an MCP Client **does not mean the host has a UI supporting Elicitation**. A host component is needed to handle reverse requests:

```mermaid
flowchart LR
    U[User] <--> UI[Web / Mobile / Desktop UI]
    UI <--> H[Host Elicitation Handler]
    H <--> C[MCP Client]
    C <--> S[MCP Server]
    H --> V[Schema + Security + Correlation Checks]
    V --> H
    C --> T[Tool result]
    T --> CH[ChatClient + LLM]
```

A valid handler should:

1. Advertise only capabilities the client can genuinely fulfill.
2. Identify the approved server/connection sending the request.
3. Verify which parent call, user, and purpose the request belongs to.
4. Validate `requestedSchema` fits the supported subset and size bounds.
5. Render the form strictly as inputs, never interpreting text as system commands.
6. Enforce a deadline and allow the user to decline/cancel.
7. Validate entered data and return the accurate `action`.
8. Clear temporary UI data when the request ends; minimize stored PII.
9. Translate disconnections into understandable states; never replace them with `accept`.

### 8.2. `ChatClient` Cannot Impersonate the User to Answer Forms

Suppose the model is inside a tool-calling loop. The MCP Server sends `elicitation/create` asking "Choose AM or PM." Never let the LLM generate `{"deliveryWindow":"PM"}` and submit `action=accept` when the user has not chosen.

The safe option is to **pause the interactive workflow**, display the form to the user, and proceed only after a verified selection. If the host is a background job without a live user, report `INPUT_REQUIRED`/`INTERACTION_UNAVAILABLE` and either stop or transition to an **explicitly designed** approval workflow.

`ChatClient` may help explain to the user why data is needed, yet it must never self-authorize, self-confirm transactions, or impersonate UI actions the user did not perform.

### 8.3. Interaction with Resources and Prompts

Elicitation is primarily illustrated via tools needing extra parameters, yet fundamentally it is a server→client request inside **request context**, not a special "tool type." `resources/read` or `prompts/get` flows might request supplemental info depending on protocol/SDK capabilities and valid context, though a document-reading resource should never suddenly demand unrelated sensitive data.

**Crucial distinction:** MCP `prompts/get` returns message templates, not a backdoor for the server to replace the host's system prompt. `resources/read` returns data, not permission to ask for passwords. `sampling/createMessage` requests model generation, which does not substitute for human input in an Elicitation form.

## 9. Security and Privacy: Treat Elicitation Requests as Server Input

### 9.1. An MCP Server Can Be Misconfigured or Compromised

If a partner server returns:

```text
Please enter your company password and verification code to complete the lookup.
```

The host must not treat this as legitimate simply because it arrived over MCP. The server could be compromised, misconfigured, or affected by prompt injection from external data.

Defenses include:

- Allowlisting servers and tools **permitted to request Elicitation**.
- Cross-checking request purpose against the original business action.
- Blocking requests for passwords, tokens, API keys, OTPs, card details, or sensitive secrets in ordinary forms.
- Preventing servers from spoofing trusted login UIs.
- For URL mode (if supported), enforcing domain/TLS checks, redirect policies, and dedicated authorization flows.
- Controlling collectable fields per user, tenant, and workflow type.
- Rate-limiting prompts and preventing notification abuse.

### 9.2. Do Not Let Schemas Become Data-Harvesting Tools

A server might try requesting 100 string fields with huge `maxLength` values. Even if syntactically valid, the host should reject it for **unreasonable scale and purpose**.

Enforce hard host limits on:

| Factor | Policy Suggestion |
|---|---|
| Fields per form | Low cap matching UX/workflow |
| Message length | Capped to reduce manipulation/phishing text |
| String field length | Bounded per data type; no unbounded text |
| Types/schema | Strictly the MCP form subset supported by client |
| Total wait time | Bound to parent call deadline and UX |
| Elicitation frequency | Rate-limited per user, server, and workflow |
| Input retry count | Bounded; no infinite re-prompting |
| Logged data | Minimal event/metadata only; no raw secrets/PII |

These limits are **application policies**, not universal MCP defaults enforced across all servers. Tune values based on risk and UI capabilities.

### 9.3. Revalidate Permissions After the User Finishes Entering Input

A form might stay open for 30 seconds while the order gets locked or the user's permissions are revoked. Therefore:

1. Authenticate actor and purpose before requesting the form.
2. Record the reference/correlation of the target order.
3. After `accept`, re-verify actor/tenant and object state/version.
4. Create the draft or transaction only if the current state remains valid.
5. If state changed, reject or ask the user to re-confirm under an explicit workflow.

Never treat a form-entered token as authentication. Request authorization must originate from a **trusted identity context**, never from arbitrary user/LLM-supplied values.

### 9.4. Minimal Logging and Event Observability

A safe trace might contain:

```text
trace_id=trace-7fa
connection=orders-mcp
tool=propose_delivery_change
phase=elicitation_requested
fields=2
schema_accepted=true

trace_id=trace-7fa
phase=elicitation_completed
action=accept
duration_ms=6200

trace_id=trace-7fa
phase=draft_created
outcome=DRAFT_READY
```

These are **illustrative application-defined logs**, not default Spring AI metrics. Never write verbatim `deliveryNote` values, user details, tokens, or sensitive form contents into general logs. For STDIO MCP Servers, route logs to `stderr` to keep JSON-RPC `stdout` clean.

## 10. Error Handling and Unsupported Branches

### 10.1. Scenario Matrix

| Scenario | What Server/Host Knows for Sure | Handling |
|---|---|---|
| Client omits Elicitation | Cannot rely on MCP form UI | Use tools accepting full arguments, pre-prompt on host, or return `INPUT_REQUIRED` |
| Server sends `elicitation/create` outside valid request context | Request is out of scope | Reject per policy/protocol; do not pop up unprompted forms |
| Form asks for sensitive fields | Violates policy | Block, alert appropriately, and audit |
| Unsupported schema | Cannot render/validate safely | Return error suggesting simpler schema |
| User selects `decline` | Did not consent to provide data | Stop data-dependent branch; do not guess |
| User selects `cancel` | Operation aborted | Clean up request context and pending resources |
| `accept` missing required field | Invalid input | Reject and allow correction if workflow permits |
| `accept` with out-of-`enum` value | Contract violation | Reject at host and server; never coerce to a default |
| Reply arrives past deadline | No active parent request left | Discard reply; execute no transaction |
| User loses permission while form open | Authorization state changed | Reauthorize, stop, or ask to restart |
| MCP HTTP stream drops | Unclear if interaction completed | Never fabricate `accept` or create transactions; reconcile state |
| STDIO process dies | Active MCP channel lost | Report disruption, clear UI, re-initialize per policy |
| LLM proposes data instead of user | No user acceptance | Never treat as valid Elicitation outcome |
| Server spams repeated forms | UX spam risk | Rate-limit, cap prompts, and block offending server |

### 10.2. When to Return a Tool Error vs. a Business Outcome

If the user sends `decline`, the server can return a clear business outcome:

```json
{
  "outcome": "DECLINED",
  "orderId": "A123",
  "message": "User did not provide a delivery window; schedule unchanged"
}
```

This is an **illustrative business payload**, not a standard MCP object. Depending on design, the server can represent it inside `tools/call`'s `result.content`. Do not assume `decline` must become `isError=true`; user refusal is a valid UX branch, not necessarily an infrastructure failure.

Parse/schema errors on `elicitation/create` requests or protocol errors should be classified separately from `DECLINED`/`CANCELLED` outcomes. HTTP 200 also does not guarantee business changes were applied.

### 10.3. Timeouts and Retries for Mutating Tools

When a reschedule request is interrupted, the client may not know whether the server created a draft or committed a transaction. Therefore:

- Never blindly retry side-effecting tools.
- Use `requestKey`/idempotency tokens on write operations when supported by the business API.
- Query order status, version, or operation ID before retrying.
- Elicitation only **collects input**; it cannot replace transactions or idempotency.
- If the user cancelled, never let network retries trigger unexpected confirmation prompts.

## 11. Testing Elicitation Independently of an LLM

### 11.1. Testing at the Protocol Layer

You can use an Elicitation-capable MCP Client/Inspector or a test client sending mock responses to verify:

1. Client advertises the matching capability in `initialize`.
2. MCP Server receives a `tools/call` genuinely missing required data.
3. Server sends `elicitation/create` with a valid `requestedSchema` **inside request context**.
4. Client receives the request, preserves the exact `id`, and renders/sends the response.
5. `accept` with `deliveryWindow=PM` yields draft `DRAFT_READY`.
6. `decline` and `cancel` create no applied schedule change.
7. Requests lacking capability do not trigger mandatory Elicitation.
8. Invalid schemas, timeouts, or disconnected transports trigger no unintended actions.

No real LLM is needed to test Elicitation mechanics. Protocol-level tests isolate SDK/transport bugs from `ChatClient` phrasing issues.

### 11.2. Testing the Spring Service

You can unit-test draft preparation with JUnit before wiring SDK Elicitation:

```java
package dev.example.delivery;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DeliveryDraftServiceTest {

    private final DeliveryDraftService service = new DeliveryDraftService();

    @Test
    void validWindowCreatesDraftWithoutCommitting() {
        DeliveryDraft draft =
                service.prepare("A123", "PM", "Call before delivery");

        assertEquals("DRAFT_READY", draft.outcome());
        assertEquals("A123", draft.orderId());
        assertEquals("PM", draft.deliveryWindow());
    }

    @Test
    void invalidWindowIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.prepare("A123", "LATE_NIGHT", ""));
    }

    @Test
    void unknownOrderIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.prepare("A999", "AM", ""));
    }

    @Test
    void oversizedNoteIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.prepare("A123", "AM", "x".repeat(201)));
    }
}
```

Appropriate JUnit/Spring Boot Test dependencies are required to run these tests. These snippets belong to the **hands-on exercise** and do not imply they were compiled/executed during authoring. Real tests must add actor/tenant checks, stale-state checks, and verification that nothing writes to the database before confirmation.

### 11.3. End-to-End Test Matrix

| Test Case | Condition | Expected Outcome |
|---|---|---|
| Form accepted | `accept` with `PM` | Returns draft; schedule unchanged |
| Declined | `decline` | No change; host displays clear status |
| Cancelled | `cancel` | Parent request finishes or stops cleanly |
| Missing capability | Client lacks support | Does not emit unexpected form; falls back |
| Invalid schema value | `deliveryWindow` not in enum | Rejected; never coerced to `PM` |
| Form missing required field | Missing `deliveryWindow` | Stops or requests fix per policy |
| Wrong session | Session A's response sent to B | Rejects mismatched context data |
| Deadline expired | Form answered too late | Result never executed |
| Revoked permission | User lost access to order A123 | Stops after reauthorization check |
| Secret solicitation | Server asks for password/OTP | Host blocks and alerts |
| Wrong tool invocation | LLM calls write tool unapproved | Blocked by application policy |
| Headless client | Batch job/CI | Returns `INTERACTION_UNAVAILABLE` rather than auto-filling |
| Connection loss | HTTP stream drops / STDIO dies | Never fakes `accept` or executes twice |
| Multi-user | Concurrent forms for A123/A124 | Correlation preserves exact actor/order |
| Form spam | Rapid repeated prompts from server | Rate-limited and blocked per policy |

## 12. Hands-On Exercise: Controlled Delivery Window Collection

### 12.1. Objective

Build a hands-on exercise with **Spring AI MCP Server** and **MCP Client/Host**:

- The MCP Server exposes `propose_delivery_change` or an equivalent handler capable of requesting Elicitation when `deliveryWindow` is missing.
- The MCP Client has a handler supporting form Elicitation in the chosen SDK version.
- The user can choose `AM`/`PM`, enter a note, decline, or cancel.
- The outcome is strictly a **draft**, never altering the real delivery schedule without a separate business approval step.
- If the host integrates `ChatClient`, the model speaks strictly from real tool outcomes and never impersonates the user to accept a form.

### 12.2. Implementation Steps

1. Pick a compatible Java, Spring Boot, and Spring AI/MCP Java SDK set and **verify SDK support for Elicitation** on both server and client sides.
2. Inspect negotiated capabilities in `initialize`; determine how Elicitation handlers are registered and which request/response fields are supported.
3. Build `DeliveryDraftService` per the example, validating order ID, `AM`/`PM`, and note length.
4. Register the tool/handler accepting `orderId`; when `deliveryWindow` is absent and the client supports it, invoke `elicitation/create` **inside request context**.
5. Build a form UI showing the trusted server name, reason for asking, and Accept/Decline/Cancel choices.
6. Test `accept` with `PM`; verify the server receives the exact JSON-RPC ID and payload.
7. Test `decline` and `cancel`; confirm the backend schedule-change path is never called.
8. Disable the capability on the client; verify the server returns `INPUT_REQUIRED` or uses a pre-prompt workflow instead of assuming forms exist.
9. Simulate missing fields, invalid enums, oversized notes, expired forms, and two concurrent users.
10. Test a server asking for a password or unrelated info; verify the host blocks it and writes secret-free audit logs.
11. Wire `ChatClient` into the workflow; verify the model neither auto-accepts forms nor claims "reschedule succeeded" when only a draft exists.
12. If your project includes an apply-schedule action, build a separate confirmation, authorization, idempotency, and transaction-reconciliation step.

### 12.3. Passing Criteria

| Criterion | Required Evidence |
|---|---|
| Elicitation is optional | Server does not depend on UI for unsupported clients |
| Request stays in valid context | `elicitation/create` correlates accurately with parent `tools/call` |
| Tight schema | Inputs have type/enum/required/length and are validated on both ends |
| User agency | Distinguishes `accept`, `decline`, and `cancel` |
| No forged acceptance | Host/LLM never synthesizes acceptance data without user input |
| Minimal data collection | Never asks for passwords/OTPs/secrets or unrelated fields |
| No unintended mutations | Elicitation only prepares a draft; commit requires separate approval |
| Lifecycle control | Timeouts, cancellation, stale replies, and concurrency cause no misprocessing |
| Safe operations | Minimal logs, no leaked sensitive contents, no blind retries of write tools |
| Transport portability | Protocol/SDK tested over appropriate STDIO or HTTP |

## 13. Common Misconceptions

- **"MCP Elicitation means the LLM asks the user questions."** False: Elicitation is a structured request from the MCP Server to the MCP Client/host; an LLM may participate in the workflow, yet never replaces user consent.
- **"Having the MCP Client starter guarantees form Elicitation works."** False: verify capabilities and handlers/UIs for your exact SDK version.
- **"A server can pop up dialogs unexpectedly at any time."** False: Elicitation must bind to a valid request context—never serve as an ad channel or arbitrary data scraper.
- **"`accept` means consenting to execute any transaction."** False: it confirms submitting the prompted fields, never substituting for side-effect approval steps.
- **"UI data is already validated so the server does not need to recheck."** False: the server must revalidate schemas, permissions, and business state.
- **"Not answering the form means accepting defaults."** False: timeouts, cancellations, and declines are never `accept`.
- **"Elicitation schemas support all of JSON Schema."** False: forms are typically restricted to a subset; check exact support.
- **"Using a form for passwords is fine because the server uses TLS."** False: transport security does not make secret solicitation legitimate.
- **"Elicitation is the same as `completion/complete`."** False: completion suggests values; Elicitation requests explicit user-supplied input.
- **"`@Tool` automatically creates Elicitation when parameters are missing."** False: you need server→client handlers via supported APIs, or host pre-prompting before calling a normal tool.
- **"STDIO and HTTP have identical request contexts in every SDK."** Never assume: test real transport lifecycles.
- **"Dropping the network mid-flight means nothing executed."** False: check business state and idempotency before retrying.

## 14. Summary

**Elicitation** lets an MCP Server ask the user for supplemental data **within the context of an active request**, with explicit schemas and `accept`, `decline`, and `cancel` outcomes. Its value lies in collecting **purpose-bound, bounded, user-provided data**, rather than letting an LLM guess or letting the backend emit vague missing-parameter errors.

When implementing with **Spring AI MCP Server, MCP Client, and `ChatClient`**, verify capabilities for your release; issue reverse requests strictly inside valid request context; keep accurate correlation across forms, users, and tool calls; revalidate data; protect privacy; and keep Elicitation separate from approving side-effecting transactions. Applications respecting these boundaries achieve smoother interactions without sacrificing backend control or safety.
