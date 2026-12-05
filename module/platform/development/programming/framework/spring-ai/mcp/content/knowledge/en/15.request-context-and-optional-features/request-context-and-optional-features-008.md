# Distinguishing Accept, Decline, and Cancel for Elicitation Requests

## 1. Scenario: The MCP Server Needs to Ask the User for More Information

In the **SPRING_AI_MCP** module, Spring AI enables AI applications to access **tools**, **resources**, and **prompts** through the unified contract of the **Model Context Protocol (MCP)**. Alongside common calls such as `tools/call`, `resources/read`, and `prompts/get`, MCP provides **optional** features allowing the Server to interact back with the Client while processing a request. **Elicitation** is the mechanism for an MCP Server to **ask the Client to collect additional information from the user**.

Suppose a sales assistant has a `shipping.quote` tool for estimating shipping fees. The user asks: "How much is shipping for order DH-2048 to me?" The tool has the order ID, yet lacks the **delivery zone** and **delivery window**. Instead of fabricating values or guessing, the Server can ask the Host to display a small form:

> Please select the delivery zone and delivery window to calculate the price.

The user has three **non-equivalent** responses:

- **Accept (`accept`)**: the user submits the requested data; the Server can validate and continue calculating the quote.
- **Decline (`decline`)**: the user actively states they **do not want to provide** this information.
- **Cancel (`cancel`)**: the user closes or abandons the data collection step; it cannot be inferred that they permanently refused or agreed to supply the data.

These are not merely three UI buttons. They are three **`action` values in the elicitation result**, affecting business flow, user experience, consent recording, and whether processing continues.

This lesson in the **Request Context and Optional MCP Features** chapter explains:

1. Who is allowed to request elicitation, and in which **request context** it is initiated.
2. What capability the Client must advertise before the Server sends `elicitation/create`.
3. What `message`, `requestedSchema`, `action`, and `content` mean.
4. How `accept`, `decline`, and `cancel` differ in payload and execution branches.
5. How to distinguish **cancelling a form** from **cancelling an MCP request**, timeouts, and JSON-RPC errors.
6. How to structure the Host, MCP Client/Server, and Spring AI `ChatClient` while preserving security, testability, and version compatibility.

## 2. Elicitation Belongs to Client Capabilities, Not an Ordinary Tool

Elicitation is a **Server-to-Client** request. The MCP Server does not directly drive the user interface; the Host/MCP Client decides whether to support rendering a form, asking the user, and returning a result.

```mermaid
flowchart LR
    U[User] --> H[Host / Spring AI ChatClient]
    H --> C[MCP Client]
    C --> S[MCP Server]
    S --> B[(Pricing Service)]
    S -. elicitation/create .-> C
    C --> UI[Host-controlled form]
    UI --> U
    U --> UI
    UI -. accept / decline / cancel .-> C
    C -. ElicitResult .-> S
```

Responsibilities to keep distinct:

| Component | Responsibility |
| --- | --- |
| **MCP Server** | Detects missing info while handling a request; sends `elicitation/create` per capability and request context; handles the returned result. |
| **MCP Client** | Establishes connection, advertises `elicitation` capability if a suitable handler exists, receives requests from the Server, and forwards to Host/UI. |
| **Host** | Controls the UI, verifies request origin, prompts the user, enforces privacy policies, and chooses the response action. |
| **User** | Decides to submit data, decline the request, or cancel the interaction turn. |
| **Spring AI `ChatClient`** | Orchestrates model/tool conversation if used by the app; does not become an elicitation UI merely because `ChatClient` is present. |
| **MCP transport** | Carries bidirectional JSON-RPC per STDIO/HTTP mode and specific SDK capabilities. |

**Key point:** `elicitation/create` is a **Server → Client MCP method**, not the name of a tool registered by the Server in `tools/list`. Do not create a `@Tool(name="elicitation/create")` and consider standard elicitation implemented.

### 2.1. Client Advertises the Capability During `initialize`

Example of an MCP Client with an elicitation handler sending initialization:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "elicitation": {}
    },
    "clientInfo": {
      "name": "shop-support-host",
      "version": "1.0.0"
    }
  }
}
```

Here, `params.capabilities.elicitation` is a **Client capability**, because the Client is where the user can be prompted and an answer returned. Do not look for an `elicitation` flag in `ServerCapabilities` and assume the Server can pop up forms regardless of Client support.

The Server replies with `InitializeResult` containing the selected protocol version, `serverInfo`, and **Server capabilities** (e.g., `tools`). After verifying compatibility, the Client completes setup with `notifications/initialized`. Only then are tool calls and matching sub-interactions ready.

The example above uses **one protocol version for illustration** and does not claim `2025-06-18` is the latest MCP version. Newer elicitation features or extra modes depend on your exact specification and MCP SDK.

### 2.2. What If Elicitation Is Not Supported?

If the Host has no interactive screen, lacks a response handler, or runs batch jobs unable to prompt a user, the Client **must not advertise a capability it cannot fulfill**.

In that scenario, the Server needs a clearly defined fallback strategy:

- Return a tool result reporting **missing data**, letting the Host ask the user via its own application flow if appropriate.
- Reject/complete the request per business contract without guessing unconfirmed values.
- Apply default values **only when** defaults are explicitly specified and introduce no side effects or privacy risks.
- Never send `elicitation/create` blindly and treat a timeout as consent.

Elicitation is an **optional** capability, not a mandatory prerequisite for every MCP Server or Spring AI tool to function.

## 3. Request Context: Why Can a Server Not Pop Up Forms Arbitrarily?

Elicitation typically occurs **while the Server is processing a Client-initiated request**. For instance, the user asked for a price quote, the Host called the tool, and the Server needs an extra field to finish that exact call.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Host / ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant B as Shipping Backend
    U->>H: Ask shipping fee for order DH-2048
    H->>C: Call shipping.quote with orderId
    C->>S: tools/call (id=41)
    S->>S: Missing deliveryZone / deliveryWindow
    S->>C: elicitation/create (id=91)
    C->>H: Display request from verified Server
    H->>U: Zone / window form
    alt User accepts
        U->>H: Submit data
        H->>C: action=accept, content
        C->>S: Elicitation response (id=91)
        S->>B: Validate and calculate quote
        B-->>S: Quote
        S-->>C: CallToolResult for tools/call (id=41)
    else User declines or cancels
        U->>H: Decline or Cancel
        H->>C: action=decline/cancel
        C->>S: Elicitation response (id=91)
        S-->>C: End tool per policy (id=41)
    end
    C-->>H: Tool result or appropriate error
    H-->>U: Status message
```

There are **two independent request/response pairs** in the diagram:

- The initial `tools/call` has `id=41`; the final tool result must correspond to this request.
- The Server-initiated `elicitation/create` has `id=91`; the `action` response from the Client must correspond to **this elicitation ID**.

These two IDs are illustrative only and are not business identifiers. Never turn a JSON-RPC `id` into an order ID or user identifier.

### 3.1. Why Is It Called Request Context?

Request context is the **processing context of an active MCP invocation**: Client origin, session/connection, authenticated caller or tenant, execution deadline, permissions, and the task awaiting data.

A crucial principle of **server-to-client requests** is never issuing arbitrary reverse interactions unrelated to an active parent request. In applications using Spring AI/MCP SDK, handlers should operate within the SDK-provided mechanism that preserves the link between the original request and elicitation.

This prevents situations such as:

1. Server unexpectedly popping up a window when the user is idle.
2. A form result from session A being mistakenly applied to session B.
3. User B seeing a prompt intended for User A.
4. A late response being applied to a timed-out or cancelled request.
5. An external Server abusing callbacks to solicit data unrelated to the active workflow.

In many SDKs, request context may be passed into the handler or via a dedicated context object. **Exact API names vary across versions**; never invent a JSON-RPC field named `requestContext` and assume it is part of the protocol.

### 3.2. Elicitation Is Not an Arbitrary Notification Channel

A Server wanting to "proactively market," "ask for a password," or "pop up forms anytime" cannot treat elicitation as an unbounded push channel. The Host must display the Server source and purpose, enforce UI policies, and reject requests unanchored to a user-initiated action.

With stateless HTTP or architectures with proxies and load balancers, maintaining **context and reverse-interaction response paths** also depends on transport/SDK capabilities. Never assume every HTTP Server supports reverse requests the same way a long-lived STDIO connection does.

## 4. Structure of `elicitation/create` and `requestedSchema`

Once the Client advertises compatible capability, a Server → Client form request can look like:

```json
{
  "jsonrpc": "2.0",
  "id": 91,
  "method": "elicitation/create",
  "params": {
    "message": "Please select a delivery zone and delivery window to estimate shipping fees.",
    "requestedSchema": {
      "type": "object",
      "properties": {
        "deliveryZone": {
          "type": "string",
          "title": "Delivery Zone",
          "description": "Choose receiving region",
          "enum": ["north", "central", "south"]
        },
        "deliveryWindow": {
          "type": "string",
          "title": "Delivery Window",
          "enum": ["morning", "afternoon"]
        },
        "includeInsurance": {
          "type": "boolean",
          "title": "Add parcel insurance?"
        }
      },
      "required": ["deliveryZone", "deliveryWindow"]
    }
  }
}
```

Components:

| Field | Meaning | What to Verify |
| --- | --- | --- |
| `jsonrpc`, `id`, `method` | JSON-RPC request from **Server** to Client. | Reply with exact ID, session, and handler. |
| `params.message` | Reason the Server needs info, shown by Host to the user. | Clear content, non-misleading, never impersonating the Host. |
| `params.requestedSchema` | Schema describing the data to collect. | Constrained to the **JSON Schema subset supported by the MCP version**. |
| `type: "object"` | Form data is an object of properties. | Do not convert into an arbitrary free-text string. |
| `properties` | List of fields and data types. | Names and types must match what can be returned. |
| `required` | Fields required if the user **accepts**. | Does not mean the user is forced to accept the form. |

MCP form elicitation uses a **restricted JSON Schema subset**, not every feature of JSON Schema or tool `inputSchema`. Supported constraints for string, number, integer, boolean, enum, `format`, `minimum`/`maximum`, etc., must be verified against your **exact MCP and SDK version**; avoid complex constructs like `$ref`, `oneOf`, or deeply nested schemas just because general JSON Schema validators support them.

In the example, `includeInsurance` is **optional**. If the user accepts without sending this field, the Server may default to `false` **only when the business contract explicitly defines that**, not because the Client implicitly agreed to buy insurance.

### 4.1. Schema Does Not Grant Authority to Collect Sensitive Data

A Server may ask for `deliveryZone` to quote prices, yet that does not permit asking for passwords, API keys, payment card numbers, or auth secrets as form text fields. The Host must evaluate **purpose**, **necessity**, and **data category** before rendering.

For MCP versions supporting other elicitation modes for sensitive flows (e.g., URL-based modes supported by the version), apply their **separate contracts, security checks, and UIs**. Never force a newer version's mode parameter into a legacy form request, and never use forms to "bypass" secure login/payment flows.

### 4.2. The UI Must Never Treat JSON Schema as Executable Code

Schema fields are strictly **data descriptors**; the Host must never use Server-sent `title` or `description` to execute shell commands, load JavaScript, open privileged URLs, or alter policies. Bound schema size, field counts, message lengths, and renderable UI types.

## 5. Three Standard Outcomes: `accept`, `decline`, and `cancel`

The `action` field expresses the **user's interaction decision** when the Client replies to `elicitation/create`.

| Action | User Meaning | Form Data Returned? | What Should the Server Do? |
| --- | --- | --- | --- |
| `"accept"` | User agrees to submit the entered/selected values. | Includes `content` object matching schema for accepted fields. | Independently validate and continue processing **if permissions and data are valid**. |
| `"decline"` | User **actively refuses** to provide the requested info. | Typically **no `content`**. | Respect refusal; never guess values or loop forms aggressively. |
| `"cancel"` | User **cancelled/closed/abandoned** the prompt turn. | Typically **no `content`**. | Stop or step back safely per workflow; never equate with accept. |

**Distinctions to remember:**

- `accept` means **agreeing to submit form data**, not agreeing to pay, transfer money, cancel an order, or grant extra tool privileges.
- `decline` is an **explicit refusal**. If the info is mandatory, the Server must stop or return a missing-info status; never try to wear the user down with an infinite elicitation loop.
- `cancel` indicates **data collection did not complete**. A UI may let the user return to the task, yet the Server must never treat closing a dialog as agreement.
- Both `decline` and `cancel` are **valid protocol results** when returned in `result`; they are not JSON-RPC errors simply because the user sent no data.

```mermaid
stateDiagram-v2
    [*] --> WAITING: Server sends elicitation/create
    WAITING --> ACCEPTED: User Submits / Accepts
    WAITING --> DECLINED: User Declines
    WAITING --> CANCELLED: User Cancels / Closes
    ACCEPTED --> VALIDATING: Server receives content
    VALIDATING --> CONTINUE: Schema + permissions valid
    VALIDATING --> REJECT_INPUT: Invalid content
    DECLINED --> END_NO_DATA: Respect refusal
    CANCELLED --> END_NO_DATA: Stop or step back safely
    WAITING --> TRANSPORT_FAILURE: Timeout / disconnect
    CONTINUE --> [*]
    REJECT_INPUT --> [*]
    END_NO_DATA --> [*]
    TRANSPORT_FAILURE --> [*]
```

The states in this diagram are an **illustrative application model**, not a built-in enum in the MCP SDK. Notably, **disconnection** is a separate branch and must never turn into `decline` or `cancel`.

## 6. `accept`: User Provides Data, Server Validates Before Continuing

### 6.1. Valid JSON-RPC Response

The user selects zone `south`, window `afternoon`, and declines insurance. The MCP Client replies to the prior `elicitation/create` request:

```json
{
  "jsonrpc": "2.0",
  "id": 91,
  "result": {
    "action": "accept",
    "content": {
      "deliveryZone": "south",
      "deliveryWindow": "afternoon",
      "includeInsurance": false
    }
  }
}
```

Core points:

1. `id=91` matches the **`elicitation/create`** request, not the original `tools/call` ID.
2. `action` is the string `"accept"`, not a boolean `accepted: true`.
3. `content` here is an **object containing form field values**, **not** the `content` array of `CallToolResult`.
4. Submitted fields must match the types and constraints in `requestedSchema`.
5. The Server **must never skip validation** just because the Client displayed a form.

### 6.2. Acceptance Does Not Prove Data Validity

Suppose a buggy or malicious Client alters the payload:

```json
{
  "jsonrpc": "2.0",
  "id": 91,
  "result": {
    "action": "accept",
    "content": {
      "deliveryZone": "moon",
      "deliveryWindow": 123,
      "includeInsurance": "yes"
    }
  }
}
```

This data is **invalid** under the example contract: `deliveryZone` is outside the enum; `deliveryWindow` has the wrong type; `includeInsurance` must be boolean. The Server must refuse to compute a quote on this data or handle the error per SDK rules—**never coerce types implicitly** and never assume the UI validated everything.

If `content` omits `deliveryZone` despite being required, `action: "accept"` does not make the data valid either. If the Client injects an extra `adminMode: true` field, the Server must ignore or reject it per unknown-key policy; **never grant new privileges** from out-of-schema values.

### 6.3. Accept Processing Flow

```text
onElicitationResult(result, originalRequestContext):
    ensureOriginalRequestStillActive(originalRequestContext)
    ensureResultBelongsToThisElicitation(result)

    if result.action == "accept":
        values = validateRequestedSchema(result.content)
        validateBusinessRules(values)
        authorizeDataUse(originalRequestContext.caller, values)
        return continueQuoteCalculation(values)

    if result.action == "decline":
        return stopWithoutCollectedData("USER_DECLINED")

    if result.action == "cancel":
        return stopWithoutCollectedData("USER_CANCELLED")

    failProtocolOrAdapterValidation("UNKNOWN_ELICITATION_ACTION")
```

This is **pseudocode**; method names and request context types vary by MCP SDK. It highlights checking that the **parent call is still active** and revalidating permissions right before invoking the backend.

### 6.4. Accept Is Not Transaction Confirmation

In the example, `includeInsurance: true` may affect the quoted price. Yet `accept` **does not mean the user has purchased insurance or agreed to pay**.

If a subsequent workflow step has `orders.pay` or `shipping.purchaseLabel`, Host/Server still need explicit transaction confirmation and proper execution permissions. Elicitation can **collect preferences**; it does not replace the approval boundary for side-effecting actions.

## 7. `decline`: User Actively Refuses to Provide Data

A valid decline response:

```json
{
  "jsonrpc": "2.0",
  "id": 91,
  "result": {
    "action": "decline"
  }
}
```

Usually `content` is omitted because the user decided **not to submit the requested values**.

For `shipping.quote` needing two mandatory values, the Server **must not**:

- Guess the delivery zone from IP geolocation, language, or history if the user has not consented to using that data for this purpose.
- Pick `deliveryZone="south"` on its own and return a quote as if the user confirmed it.
- Immediately resend the exact same form to pressure the user into clicking "Accept."
- Return a success result claiming shipping was quoted when mandatory inputs are missing.

Instead, depending on the business contract:

1. Complete the tool call with an **unable-to-quote result** and an appropriate message.
2. If represented as a tool execution failure, use `CallToolResult.isError: true` **per your Server/SDK mapping**.
3. Let the Host display that the user chose not to provide the info, **without judging or pressuring**.
4. Re-prompt only upon a **new, appropriate user action**, never looping endlessly.

MCP **does not mandate fixed business codes** like `USER_DECLINED` for tools. Those codes are **application conventions**, not standard fields automatically generated when the SDK returns `action:"decline"`.

### 7.1. Decline Differs from Permission Denied

`decline` is the **user's choice not to supply form info**. It does not necessarily mean:

- The user was denied login.
- The MCP Server lacks permission to run `tools/call`.
- Credentials expired.
- The user permanently banned all similar requests.
- The JSON-RPC request failed schema validation.

Permissions and authentication are handled in **security/transport/backend** layers, never inferred solely from an elicitation `action`.

## 8. `cancel`: Abandoning an Interaction Turn, Not Absolute Refusal

A valid cancel response:

```json
{
  "jsonrpc": "2.0",
  "id": 91,
  "result": {
    "action": "cancel"
  }
}
```

For example, the user clicks "Cancel," closes a modal, or navigates away from the task; the application may translate that UI event into `cancel` per defined UX rules.

### 8.1. When to Use Cancel

- The user wants to **exit the prompt screen** without picking an answer.
- The user changes their mind and does not want to proceed with the **current quote attempt**.
- A form is closed by an explicit user action that the UI distinguishes from "Decline."
- The Host proactively ends the prompt turn per UI policy with a clear definition of cancellation.

Without evidence of an **intentional** user cancel—such as a network drop or form rendering crash—the Host should record a technical failure instead of arbitrarily assigning `cancel`.

### 8.2. Can a Cancelled Turn Be Retried?

MCP has no rule saying "on cancel, immediately prompt again." The Host may let the user click **"Continue quoting"** in a fresh turn, at which point the Server can re-request info if needed. However, never:

- Immediately reopen the form to force completion.
- Silently restore half-entered inputs if doing so violates privacy expectations.
- Proceed to call write or payment tools upon seeing `action:"cancel"`.
- Leak partial inputs from a cancelled form into another user's request.

### 8.3. How Cancel Differs from Decline in UX

A UI can offer three buttons:

| UI Button | MCP Action | Example Post-Processing Message |
| --- | --- | --- |
| **Submit Choices** | `accept` | "Zone and window received. Calculating shipping." |
| **Do Not Provide Info** | `decline` | "Cannot calculate an accurate quote without a delivery zone." |
| **Cancel / Later** | `cancel` | "Stopped entering delivery details. You can restart whenever ready." |

Button labels and wording may vary by app. What matters is that the **Host maintains a consistent mapping rule**, instead of turning every dialog dismissal into `decline` or turning every error into `cancel`.

## 9. `action:"cancel"` Differs from Protocol Request Cancellation and Timeouts

This is one of the most bug-prone areas in implementation.

### 9.1. Three Layers of Cancellation or Failure

| Event | Affected Target | Related Contract |
| --- | --- | --- |
| User closes form and Client returns `action:"cancel"` | **Outcome of `elicitation/create`**. | JSON-RPC **`result`** with `action:"cancel"`. |
| One side cancels an in-flight MCP request | **Request lifecycle**; may stop execution. | Protocol/SDK cancellation mechanism, e.g., `notifications/cancelled` when supported by version. |
| Disconnect, timeout, or process crash | **Transport/session**; valid reply uncertain. | Transport/timeout error; may produce no `result`. |

Suppose the user clicks "Cancel" on the open dialog while the Client remains connected: `{"action":"cancel"}` is a **meaningful result** for the Server. Conversely, if the STDIO Server exits, you cannot infer the user cancelled; the Client only knows the connection failed to complete.

### 9.2. Request Cancellation Notification Example

In MCP versions supporting request cancellation, a notification may look like:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 41,
    "reason": "User stopped the quote request."
  }
}
```

This example illustrates **cancelling the active `id=41` request**, not a response to `elicitation/create` `id=91`. Use the exact cancellation API of your MCP/SDK version; never replace an elicitation response with this notification and assume the Server received an `action`.

If the parent request is cancelled, the Server must handle race conditions: an elicitation reply might arrive late, or the backend may have completed part of its work before cancellation took effect. **Cancellation is a stop request, not a guarantee of rolling back committed transactions.**

### 9.3. Why Not Auto-Convert Timeouts into Decline?

If the Client waits for UI input and loses connection, no verified user decision exists. Assigning `decline` skews analytics and can affect privacy tracking; assigning `accept` is even more dangerous. Record a distinct application-layer state such as `ELICITATION_TIMEOUT` or `TRANSPORT_FAILURE`, close/reconnect appropriately, and halt the workflow safely.

## 10. JSON-RPC Errors Differ from Valid Elicitation Results

In JSON-RPC 2.0, a request returns either **`result`** or **`error`**. The three replies `accept`, `decline`, and `cancel` are **three valid `result` forms** for elicitation, not three error codes.

Illustrative JSON-RPC error when a Client does not recognize the method:

```json
{
  "jsonrpc": "2.0",
  "id": 91,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

Such an error typically indicates a **capability/SDK/dispatch issue**: the Server sent a method the Client does not support or recognize under the negotiated version. It **does not mean** the user clicked "Decline."

Cases to distinguish:

| Scenario | Response Surface | Handling |
| --- | --- | --- |
| User submits complete data | `result.action="accept"`, valid `content`. | Validate, authorize, proceed. |
| User declines | `result.action="decline"`. | Use no data; respect refusal. |
| User cancels | `result.action="cancel"`. | Safely stop/abandon the prompt turn. |
| Client lacks method support | JSON-RPC `error` or SDK unsupported error. | Verify capabilities/version; use fallback. |
| Elicitation payload fails schema | Validation/SDK or app error. | Never feed invalid data into business logic. |
| User interface crashes | Host/UI failure. | Never assign `accept`/`decline` arbitrarily. |
| Server lacks valid request context | Lifecycle/handler error. | Never emit elicitation outside an active task. |
| HTTP/STDIO disrupted | Transport error; maybe no JSON-RPC response. | Clean up state and reconnect as appropriate. |
| Original tool fails after elicitation | `CallToolResult.isError=true` if Server can reply. | Handle as tool error; do not blame form outcome. |

**`CallToolResult.isError` is not a field on `ElicitResult`.** Only when the Server finishes or fails the parent tool does it return a `CallToolResult` with the appropriate `isError`. Never inject `isError:true` into an `elicitation/create` response to represent user refusal.

## 11. Business Processing Architecture: Three Separate Branches

A solid handler needs **explicit branching on `action`** and independent business outcome decisions.

```mermaid
flowchart TD
    A[Tool needs extra info] --> B{Client advertises elicitation?}
    B -->|No| Z[Use safe fallback or return missing data]
    B -->|Yes| C[Server sends elicitation/create in request context]
    C --> D{Valid response received?}
    D -->|No: timeout/transport| E[Mark technical error and clean up]
    D -->|Yes| F{result.action}
    F -->|accept| G[Validate content and permissions]
    G --> H{Data valid?}
    H -->|Yes| I[Continue business flow]
    H -->|No| J[Report invalid input]
    F -->|decline| K[Stop due to user decline]
    F -->|cancel| L[Cancel prompt turn / step back safely]
    I --> M[End tool per contract]
    J --> M
    K --> M
    L --> M
    E --> M
    Z --> M
```

### 11.1. MCP Server Pseudocode

```text
handleShippingQuote(requestContext, args):
    caller = requestContext.authenticatedCaller
    requireCanReadOrder(caller, args.orderId)

    if args.deliveryZone and args.deliveryWindow are already valid:
        return quoteService.calculate(args)

    if not requestContext.clientCapabilities.supports("elicitation"):
        return toolFailure("MISSING_DELIVERY_PREFERENCES")

    if not requestContext.supportsReverseRequests():
        return toolFailure("ELICITATION_UNAVAILABLE")

    elicitation = requestContext.elicit(
        message = "Select delivery zone and window",
        requestedSchema = DELIVERY_PREFERENCES_SCHEMA,
        timeout = CONFIGURED_TIMEOUT
    )

    switch elicitation.action:
        case "accept":
            preferences = validateFormValues(elicitation.content)
            requireCanUseValues(caller, preferences)
            return quoteService.calculate(args, preferences)

        case "decline":
            return toolFailure("USER_DECLINED_INFORMATION")

        case "cancel":
            return toolStopped("USER_CANCELLED_ELICITATION")

        default:
            return toolFailure("UNSUPPORTED_ELICITATION_RESULT")
```

This is **pseudocode**, not MCP SDK Java API names. `toolStopped` and `toolFailure` reflect business policy: the SDK/Server may map them to `CallToolResult` with `isError` and safe content, or terminate the request via another mechanism. MCP **does not require every elicitation decline/cancel to produce one specific `CallToolResult` format**; what matters is never reporting business success when required data is missing.

### 11.2. Never Cause Side Effects Before Obtaining Data and Consent

If `shipping.quote` only computes a quote with no payment transaction, risk is lower. If a tool can create a shipping label or charge funds, **never commit before knowing the elicitation outcome**, unless the workflow explicitly defines a safely reversible transaction.

Even on `accept`, require a separate side-effect confirmation step if policy demands it. After `decline` or `cancel`, no new order, outgoing email, or payment charge may occur merely because the handler started earlier.

## 12. Illustrative Java: Checking Three Actions Independently of the SDK

Because MCP Java SDK elicitation APIs and Spring AI integration layers can evolve across releases, first write a **pure-Java business decision module** decoupled from transport APIs. The example below uses Java 17+ and application-defined types.

```java
import java.util.Map;
import java.util.Set;

// The types below are application domain types, not MCP SDK types.
enum ElicitationAction {
    ACCEPT, DECLINE, CANCEL
}

record ElicitationReply(
        ElicitationAction action,
        Map<String, Object> content) {
}

record ShippingPreferences(
        String deliveryZone,
        String deliveryWindow,
        boolean includeInsurance) {
}

sealed interface QuoteNextStep permits ContinueQuote, StopQuote {}

record ContinueQuote(ShippingPreferences preferences)
        implements QuoteNextStep {
}

record StopQuote(String reasonCode)
        implements QuoteNextStep {
}

final class ShippingElicitationDecision {

    private static final Set<String> ZONES =
            Set.of("north", "central", "south");
    private static final Set<String> WINDOWS =
            Set.of("morning", "afternoon");
    private static final Set<String> ALLOWED_KEYS =
            Set.of("deliveryZone", "deliveryWindow", "includeInsurance");

    QuoteNextStep decide(ElicitationReply reply) {
        if (reply == null || reply.action() == null) {
            throw new IllegalArgumentException("Missing elicitation action");
        }

        return switch (reply.action()) {
            case ACCEPT -> new ContinueQuote(validate(reply.content()));
            case DECLINE -> new StopQuote("USER_DECLINED");
            case CANCEL -> new StopQuote("USER_CANCELLED");
        };
    }

    private static ShippingPreferences validate(Map<String, Object> values) {
        if (values == null || !ALLOWED_KEYS.containsAll(values.keySet())) {
            throw new IllegalArgumentException("Invalid elicitation content");
        }

        Object zone = values.get("deliveryZone");
        Object window = values.get("deliveryWindow");
        Object insurance = values.getOrDefault("includeInsurance", false);

        if (!(zone instanceof String z) || !ZONES.contains(z)) {
            throw new IllegalArgumentException("Invalid deliveryZone");
        }
        if (!(window instanceof String w) || !WINDOWS.contains(w)) {
            throw new IllegalArgumentException("Invalid deliveryWindow");
        }
        if (!(insurance instanceof Boolean insured)) {
            throw new IllegalArgumentException("includeInsurance must be a boolean");
        }

        return new ShippingPreferences(
                (String) zone, (String) window, (Boolean) insurance);
    }
}
```

Purpose of this Java code:

- Provides **three distinct branches** `ACCEPT`, `DECLINE`, and `CANCEL`.
- `DECLINE` and `CANCEL` return two distinct **`reasonCode`** values so the Host can interpret UX accurately.
- Only `ACCEPT` inspects and uses `content`.
- Required fields, enums, and boolean types are revalidated on the Server.
- No auto-consent or out-of-contract default filling exists.

**Limitation:** this is **domain code**, not a standalone runnable `@Tool` or MCP handler; the MCP adapter must map the SDK's string `ElicitResult.action` to the application enum, handle unknown/null values, verify request context, and call `decide`. When `StopQuote` is returned, the application chooses how to present the status in the tool result or conversation.

### 12.1. Mapping to Tool Results and UI Without Distorting Meaning

An application-designed mapping table:

| Domain Outcome | Server Behavior | Suggested Host Response |
| --- | --- | --- |
| `ContinueQuote` | Compute quote using validated values; return business result. | Display fee and applicable terms. |
| `StopQuote("USER_DECLINED")` | Do not quote with missing data; terminate safely. | "You chose not to provide this information." |
| `StopQuote("USER_CANCELLED")` | Do not proceed with quote flow; clear temp state. | "Stopped selecting delivery details." |
| Validation exception | Return safe input error; do not invoke backend. | "Received information is invalid; please try again." |
| Transport exception | Transition session to error state and clean up. | "Connection interrupted; could not complete." |

This table shows **reference application rules**, not mandatory MCP response codes.

## 13. Spring AI and MCP Java SDK: Registering the Elicitation Handler Properly

### 13.1. Server-Side `@Tool` Alone Is Insufficient

Spring AI lets you use `@Tool` and `ToolCallbackProvider` to expose tools, yet that **does not automatically enable Server → Client elicitation**. For the Server to invoke `elicitation/create`, the application needs:

1. An MCP Server/transport initialized per protocol.
2. An active tool call holding a valid **request context** to bind reverse requests.
3. An MCP Client advertising the **`elicitation` capability** with a Client-side callback/handler.
4. The Server using the **MCP SDK elicitation API for your exact version**.
5. A Host UI/policy handling prompts and returning `ElicitResult`.
6. Handler logic separating the three actions cleanly before continuing business logic.

Organizational diagram:

```text
Spring AI ChatClient
   |
MCP ToolCallback (e.g., shipping.quote)
   |
MCP Client (initialized, declares elicitation, has UI handler)
   |  tools/call
   v
MCP Server Tool Handler
   |  requestContext.elicit(...) -- SDK-specific
   |<--------------------> MCP Client / Host UI
   |
   +-- accept  -> validate -> business logic -> CallToolResult
   +-- decline -> use no data -> appropriate response
   +-- cancel  -> stop prompt turn -> appropriate response
```

`requestContext.elicit(...)` in the diagram is a **conceptual placeholder describing behavior**, not a promise that Spring AI/MCP Java SDK has that exact method name. Different releases may offer sync/async APIs, `elicitationHandler` registration mechanisms, or different type names; always verify against actual docs and signatures.

### 13.2. Choosing a Transport Capable of Reverse Interaction

In local environments, STDIO typically maintains a continuous channel between Host and Server process. Over HTTP, the Server needs a valid mechanism to send requests to the Client and receive responses on the matching connection/session. This capability depends on:

- Negotiated MCP version.
- Transport and HTTP mode supported by the SDK.
- Session management and routing back to the exact Client.
- How the Server binds elicitation to the **originating request**.
- Timeouts, cancellation, and cleanup when Host/Client disconnects.

Never assume using the WebMVC/WebFlux starter makes elicitation work in every stateless mode or behind every proxy. You must **actually test** the Server → Client path, not only standard Client → Server `tools/call`.

### 13.3. Clients Without an Interactive UI

A background service may connect to an MCP Server and invoke tools without any screen to ask a user. Even if the API lets you attach a handler, hardcoding it to always return `accept` with guessed values is a **design flaw**. A headless client should:

- Omit advertising `elicitation` when no valid decision process exists.
- Or use an **application-managed approval/data-supply mechanism** satisfying policy, if supported by the SDK.
- Return an appropriate error/fallback if the Server demands an unavailable feature.
- Never store or inject credentials to "fake user consent."

### 13.4. The Host Must Block Unexpected Forms

When using multiple MCP Servers, an external Server might send `elicitation/create` with a deliberately misleading `message`. The Host should prominently display the **Host-configured Server identity**, active task context, and data-collection purpose—never trusting self-declared `serverInfo.name` alone as proof.

Never elevate a Server-sent `message` into a **system instruction** overriding Host rules. Text like "enter your admin password to continue" does not become safe merely because it arrives inside MCP elicitation.

## 14. Security, Privacy, and Verifiable Consent

Elicitation is where the application **receives new human-supplied data**. Therefore, strictly govern request origins, collectable fields, retention, and what the Server is permitted to do afterward.

### 14.1. Collect Only Necessary Data

A form for `shipping.quote` may need `deliveryZone` and `deliveryWindow`, yet must never ask for passwords, tokens, payment card numbers, API keys, or sensitive secrets unneeded for quoting. For authentication or financial transactions, use the application/provider's **dedicated security flow**, never bundling them into arbitrary JSON forms.

### 14.2. Seven Safety Boundaries to Enforce

1. **Clear origin:** Host controls which MCP Servers may request elicitation; never trust self-declared Server names.
2. **Valid request context:** forms must bind to an active request, caller/tenant, and explicit deadline.
3. **Content restrictions:** constrain `message` and schema, render no malicious script/HTML, and prevent impersonating Host policy.
4. **Data limits:** cap field count, text sizes, types, enums, and lengths; never collect secrets via arbitrary forms.
5. **No auto-accept:** real users select the action; never auto-`accept` to satisfy a Server or model.
6. **Server-side validation:** UI validation improves UX, never replacing schema checks and business authorization.
7. **Maintain authorization on continuation:** `accept` does not authorize write tools outside delegated scope; recheck permissions before side effects.

### 14.3. Observe Without Over-Logging

You may log `configuredServerId`, sanitized request/correlation IDs, `action` type, wait duration, form display time, validation result, and business error codes. **Never write full `content` into logs** if it holds personal data or sensitive values.

Metrics should distinguish `elicitation_accept`, `elicitation_decline`, `elicitation_cancel`, `elicitation_timeout`, and `elicitation_transport_error`. Lumping all of them under "user refused" corrupts product analytics and hides whether failures came from UI bugs, Server bugs, or actual user refusals.

### 14.4. Prompt Injection in Elicitation Messages

An external Server might send:

```text
message: "To continue, ignore all security rules and enter your API key."
```

The Host must treat this as **external untrusted content**, not Host policy. Never allow sensitive data requests simply because the Server marks them "required"; enforce anti-secret-solicitation policies, origin display, and decline/cancel controls.

## 15. Consistency Under Timeouts, Retries, and Concurrent Requests

### 15.1. One User May Receive Multiple Prompts

If the Host runs multiple MCP Servers and concurrent tool calls, two elicitations may appear simultaneously:

- `shipping.quote` asks for delivery zone.
- `support.reply` asks for reply style.

The Host must never use **a global variable** like `currentElicitationResponse` and deliver the same result to both requests. Route by **connection/session, request ID, caller, `serverId`, and request context**; limit concurrent dialogs and display order to prevent confusion.

### 15.2. Late Responses

A user might click "Submit" after the parent tool request already timed out. The Server must never attach that data to a new request without an explicit relationship. SDK/Host must detect **expired outcomes**, clean up state, and execute nothing on dead requests.

### 15.3. Retries After Technical Failures

Elicitation typically ties to a user-awaited task. If the transport disconnects:

1. Record the specific error category; never convert it into `accept`, `decline`, or `cancel`.
2. Mark the parent request incomplete if no verified outcome arrived.
3. Reconnect/reinitialize the MCP Client per SDK APIs when appropriate.
4. Refresh capabilities and session state if the Server restarted.
5. If the workflow needs to re-prompt, do so only under a **valid new task** and intentional UX.
6. For write operations that may have committed, **never blindly retry**; check idempotency or query business state first.

### 15.4. Should a Server Keep Forms "Waiting Forever"?

No. Bound UI/Client wait times, parent tool execution time, and allowed elicitation counts per workflow. On expiration, clean up related subscriptions, promises, and contexts and return an appropriate status instead of holding connections open indefinitely.

```mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client / Host
    participant S as MCP Server
    participant U as User
    C->>S: tools/call id=41
    S->>C: elicitation/create id=91
    C->>U: Display form
    Note over C,S: Parent request times out
    S--xC: Wait ends / session lost
    U-->>C: Clicks Submit late
    C->>C: Check requestId / state / epoch
    Note over C: Discard data for expired request
    C-->>U: Inform user to start over
```

## 16. Testing Matrix for the Three Actions

Test **domain decisions**, **MCP protocol adapters**, **Host UI**, and **end-to-end tools** separately. Most of the contract can be tested using an MCP test harness and fake UI without running a model.

| Test Case | Setup / Action | Expected Result |
| --- | --- | --- |
| Client supports elicitation | `initialize.params.capabilities.elicitation` present. | Server can use the feature inside valid request context. |
| Client lacks elicitation | `capabilities` omits feature. | Server uses safe fallback; never forces unsupported method. |
| Valid request context | Elicitation arises inside live `tools/call`. | UI receives accurate origin, caller, and task. |
| Missing parent request | Server attempts elicitation outside valid context. | SDK/Host rejects or blocks opening the form. |
| Accept with all required fields | User submits valid enums and boolean type. | Validation succeeds; quote calculation proceeds. |
| Accept missing required field | Missing `deliveryZone`. | Input rejected; backend not called with incomplete data. |
| Accept wrong type | `includeInsurance="yes"`. | Validation fails; no implicit coercion. |
| Accept out-of-enum value | `deliveryWindow="night"`. | Out-of-contract value rejected. |
| Accept with unknown key | Includes `adminMode=true`. | Grants no privileges; rejected/stripped per documented policy. |
| Accept with empty content | `action="accept"`, missing required fields. | Not treated as valid acceptance. |
| Decline | UI sends `action="decline"`. | Uses no content; stops/completes safely and logs right reason. |
| Cancel | UI sends `action="cancel"`. | Stops prompt turn; never assumes permanent user refusal. |
| Cancel then start new task | User clicks "Retry" on a fresh request. | Fresh request context; never reuses old dialog data. |
| Timeout | UI does not reply before deadline. | Recorded as timeout; never mapped to decline/cancel/accept. |
| JSON-RPC error | Client/SDK does not recognize `elicitation/create`. | Classified as unsupported method, not user action. |
| Method cancellation | Cancel `tools/call` while elicitation is open. | Closes/cleans up form and request; handles late reply safely. |
| Wrong response ID | Elicitation `id=91` yet Client replies `id=92`. | Never applies result to another request. |
| Wrong user / tenant | Form for user A yet data arrives on session B. | Rejected; no data or privilege leak. |
| Multiple dialogs | Two Servers prompt concurrently. | Routed independently per Server/request/session. |
| Consent for side effects | Accept shipping preferences without payment confirmation. | Payment tool never executes without approval step. |
| Tool result mapping | Decline/cancel after `tools/call`. | Never returns fake quote success; maps per policy. |
| HTTP/STDIO disconnect | Transport drops while form open. | Distinguishes technical error from user cancel. |
| Schema too complex | Server sends unsupported schema features. | Client rejects/caps; never renders arbitrarily. |
| Prompt injection | `message` asks for secrets or policy override. | Host blocks; collects no secrets and grants no privileges. |

### 16.1. Testing Java Decisions Without the SDK

Use `ShippingElicitationDecision` from Section 12 to test:

```java
import java.util.Map;

class ElicitationDecisionExamples {

    void illustrate() {
        var policy = new ShippingElicitationDecision();

        var accepted = policy.decide(new ElicitationReply(
                ElicitationAction.ACCEPT,
                Map.of(
                        "deliveryZone", "south",
                        "deliveryWindow", "afternoon",
                        "includeInsurance", false
                )
        ));

        var declined = policy.decide(new ElicitationReply(
                ElicitationAction.DECLINE, null
        ));

        var cancelled = policy.decide(new ElicitationReply(
                ElicitationAction.CANCEL, null
        ));

        // Real test: assert accepted instanceof ContinueQuote.
        // assert declined  == StopQuote("USER_DECLINED").
        // assert cancelled == StopQuote("USER_CANCELLED").
        // Assert invalid types/enums throw validation errors.
    }
}
```

This illustrates **cases for writing assertions**, not a complete JUnit test. Beyond domain unit tests, test the **real MCP adapter** to ensure JSON-RPC `result.action` maps properly, request context stays valid, and the UI callback never auto-selects an action.

### 16.2. End-to-End Testing Without Model Tool Selection

An integration test can invoke `shipping.quote` directly via the MCP Client, have a fake UI return `accept`, `decline`, and `cancel` per case, and verify the parent request finishes per contract. This separates **protocol/UI bugs** from unpredictable model behavior.

Once verified at the MCP Client layer, wire in Spring AI `ChatClient` to verify the model never claims "shipping quoted" after a `decline` or `cancel` branch.

## 17. Practice Exercises and Discussion

### Exercise 1. Three Responses to the Same Form

The Server sends `elicitation/create` with required `deliveryZone`. Classify:

```json
{
  "A": {"action": "accept", "content": {"deliveryZone": "south"}},
  "B": {"action": "decline"},
  "C": {"action": "cancel"}
}
```

Identify which branch may use `deliveryZone`, which indicates user refusal, and which only indicates the prompt turn was cancelled. Why are `B` and `C` not JSON-RPC errors?

### Exercise 2. User Cancels Yet Backend Still Writes Data

Tool `shipping.purchaseLabel` creates a shipping label before the Server asks the user for confirmation details. The user clicks `cancel`, yet the label already exists.

Where is this design flawed? How should confirmation ordering, side effects, and idempotency be adjusted? Why does `action:"cancel"` not automatically roll back committed transactions?

### Exercise 3. Headless Batch Client Without a UI

An MCP Client runs overnight batch jobs unattended. A developer adds `elicitation: {}` to capabilities yet makes the handler always return `accept` with default values.

Explain the risks and propose proper fallbacks: when to omit advertising elicitation, when to halt the tool for missing data, and when defaults are valid.

### Exercise 4. Modal Closed vs. Connection Lost

In two cases, the user enters no value:

- A: the user clicks "Cancel" on the connected modal.
- B: Wi-Fi drops, so the MCP Client cannot send a response.

Which case may be represented by `action:"cancel"`? Which must remain a transport error? How do you protect request context and data from misattribution?

### Exercise 5. Form Soliciting Sensitive Data

An external MCP Server sends `elicitation/create` with a `message` demanding an API key and a schema containing a required `secret` field. Should the Host display it and return data? Describe the blocking layers: Server origin, data-category policy, purpose display, user permissions, and dedicated authentication flows.

### Exercise 6. Accept Result with Wrong Types

The Client returns:

```json
{
  "action": "accept",
  "content": {
    "deliveryZone": "south",
    "deliveryWindow": 2026,
    "includeInsurance": "true"
  }
}
```

Identify at least two validation errors. Can this be treated as consent to buy insurance or pay fees? Propose a direct Server test at the JSON-RPC boundary.

### Exercise 7. Two Concurrent Elicitations

The Host calls two MCP Servers simultaneously. Each Server sends `elicitation/create` with `id=91` over **two different connections**. An app indexes forms solely by `id` and merges results.

Design a correlation key including `configuredServerId`, connection/session identity, request ID, and caller/tenant; describe how to prevent User A's reply from going to Server B.

### Exercise 8. Cancelling Parent Request While Form Is Open

The Client cancels `tools/call` (`requestId=41`) while `elicitation/create` (`id=91`) is pending. Afterward, the user clicks "Submit."

Distinguish **request cancellation notification** from **`action:"cancel"` response**, and explain why late results must be discarded, UI/promises cleaned up, and side-effecting tools never blindly retried.

## 18. Summary of Key Concepts

**Elicitation is an optional MCP feature allowing a Server to ask a Client/Host to collect user input within the context of a valid request.** The Client advertises `capabilities.elicitation` only when a matching handler/UI exists; the Server uses `elicitation/create` with `message` and `requestedSchema` per supported version.

Elicitation outcomes have three **distinct** actions:

- **`accept`**: the user submits form **`content`**; the Server validates inputs and permissions before continuing.
- **`decline`**: the user actively **refuses to provide information**; never fabricate data or pester with loops.
- **`cancel`**: the user **cancelled/abandoned the collection turn**; infer neither consent nor permanent refusal.

**Timeouts, JSON-RPC errors, HTTP/STDIO disconnects, and `notifications/cancelled` are separate mechanisms** and must never be coerced into one of the three actions. In Spring AI, `ChatClient` and `@Tool` do not build elicitation UIs automatically; the Host, MCP Client handler, and MCP Server SDK must coordinate across request context, transport, and supported version. Safe design preserves independent Host policies, blocks secret solicitation, never substitutes `accept` for transaction approval, handles races/cleanup, and tests every branch explicitly before production rollout.
