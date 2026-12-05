# Checking Missing Values, Invalid Arguments, and Non-Existent Prompts

## 1. Context: An MCP Prompt Is Not an Arbitrary Text String

In the **SPRING_AI_MCP** module, Spring AI implements the **Model Context Protocol (MCP)** so AI applications can connect to **tools**, **resources**, and **prompts** under a unified contract. Within that contract, an **MCP Prompt** is an interaction template advertised by a Server for a Host or user to select and populate with arguments. It differs from a tool call: a prompt prepares messages for the model, whereas a tool performs a business action or query.

For example, an internal MCP Server advertises the `support.reply` prompt to help support agents draft a reply to a support ticket. The prompt has three arguments:

- `ticketId`: **required** support ticket ID.
- `tone`: style `formal` or `friendly`, optional (uses a default if omitted).
- `language`: language `vi` or `en`, optional.

In practice, the following cases must be handled differently:

1. The client forgets `ticketId` or sends only an empty string.
2. The client sends `tone: "aggressive"` even though the server does not support it.
3. The client sends `ticketId` as a number or `null` instead of a string.
4. The client calls `support.repl` due to a typo, or the prompt has been removed.
5. The client requests value suggestions, yet the server does not support completion.
6. The caller knows the exact prompt name but is not authorized to use it.

A reliable MCP Server **never fills in required data on its own**, **never silently accepts invalid arguments**, and **never substitutes another prompt for a non-existent prompt name**. Errors must be classified accurately so the MCP Client and Host can fix inputs or display appropriate feedback.

This lesson in **Providing MCP Prompts and Argument Suggestions** focuses on three error categories: **missing values**, **invalid arguments**, and **non-existent prompts**, while demonstrating how `prompts/list`, `prompts/get`, and `completion/complete` work together in a Spring AI application.

## 2. Standard Flow from Discovery to Fetching a Prompt

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client
    participant S as MCP Prompt Server
    participant A as Authorization and Business Checks
    U->>H: Wants to draft reply for TCK-2048
    H->>C: Initialize / discover prompts
    C->>S: initialize / initialized
    S-->>C: capabilities.prompts and capabilities.completions if supported
    C->>S: prompts/list
    S-->>C: support.reply with arguments
    opt Need tone suggestions
        C->>S: completion/complete ref/prompt + tone="f"
        S-->>C: formal, friendly
    end
    H->>C: Fetch support.reply(ticketId, tone, language)
    C->>S: prompts/get
    S->>S: Validate prompt name and arguments
    S->>A: Authenticate permissions, verify ticket
    A-->>S: Valid
    S-->>C: GetPromptResult: messages
    C-->>H: Populated prompt
    H->>H: Govern content passed to ChatClient
```

An MCP connection typically starts with `initialize` and `notifications/initialized`. In `InitializeResult`, the server advertises the capabilities it actually supports, for example:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "prompts": {
        "listChanged": true
      },
      "completions": {}
    },
    "serverInfo": {
      "name": "support-prompt-server",
      "version": "1.0.0"
    }
  }
}
```

This is an **illustrative JSON-RPC payload** for a specific MCP version, not a claim that it is the latest protocol version. `protocolVersion` is the **negotiated MCP version**, distinct from the server application's `serverInfo.version`.

Key points:

- `capabilities.prompts` indicates the server supports the prompts interface.
- `prompts.listChanged` indicates the server can emit prompt catalog change notifications per the corresponding protocol/SDK.
- `capabilities.completions` indicates **argument value suggestion** support when backed by the active version and transport; not every server with prompts also supports completions.
- The Host/`ChatClient` does not automatically treat every prompt as a system directive. The Host is responsible for selecting prompts, enforcing permissions, and deciding how messages enter the conversation turn.

## 3. `prompts/list`: Source of Truth for Names and Arguments

### 3.1. Client Discovers Prompts

After valid initialization, the MCP Client can call:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "prompts/list",
  "params": {}
}
```

The server returns metadata, such as:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "prompts": [
      {
        "name": "support.reply",
        "title": "Draft support reply",
        "description": "Prepare a response for an accessible ticket",
        "arguments": [
          {
            "name": "ticketId",
            "description": "Support ticket ID, e.g., TCK-2048",
            "required": true
          },
          {
            "name": "tone",
            "description": "Style: formal or friendly",
            "required": false
          },
          {
            "name": "language",
            "description": "Language: vi or en",
            "required": false
          }
        ]
      }
    ]
  }
}
```

`title` and some additional metadata fields depend on the **supported MCP version**. The core prompt fields are `name`, `description`, and the `arguments` list, where each argument has a name, description, and required flag.

In particular, an argument object in an MCP Prompt **is not a tool's input JSON Schema**. With tools, you typically see `inputSchema` containing `type`, `enum`, and `pattern`; with prompts, basic argument metadata describes only name and `required`. Consequently, rules like “`tone` accepts only `formal` or `friendly`” must be enforced in **server logic** or an application-controlled contract; never assume metadata enforces them automatically.

### 3.2. Prompt Names Must Remain Consistent

The prompt name is the protocol identifier used in `prompts/get`. If the server advertises `support.reply`, the client must send that exact string. The display `title` may be localized or changed in the UI, but **never use `title` in place of `name`**.

Cases to consider:

| Situation | Expected behavior |
| --- | --- |
| Valid `name` and authorized caller | Allow `prompts/get` with valid arguments. |
| `name` differs by even one character | Report prompt does not exist; never silently guess another name. |
| Prompt has been removed | Return a clear error or follow a documented deprecation policy. |
| Prompt exists but caller lacks permission | Deny safely without leaking confidential content or metadata. |
| List changed after client cached it | Client refreshes catalog on notification or per cache policy. |

For large catalogs, `prompts/list` can use `cursor`/`nextCursor` per the protocol version's pagination mechanism. Clients must not assume **the first page is the complete list**; keep iterating with the opaque cursor whenever `nextCursor` is returned.

## 4. `prompts/get`: Valid Requests and Expected Results

### 4.1. Sending Prompt Name and Arguments

A valid request:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "prompts/get",
  "params": {
    "name": "support.reply",
    "arguments": {
      "ticketId": "TCK-2048",
      "tone": "formal",
      "language": "vi"
    }
  }
}
```

In the core MCP prompt contract, `arguments` is a **map from parameter names to strings**. Thus `ticketId: "TCK-2048"` has the right type, whereas `ticketId: 2048` has the wrong type. `arguments` may be omitted when no parameters are needed, yet the server must still catch missing **required arguments**.

### 4.2. `GetPromptResult` Response

Example when both request and permissions are valid:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "description": "Support ticket reply drafting template",
    "messages": [
      {
        "role": "user",
        "content": {
          "type": "text",
          "text": "Draft a reply in Vietnamese for ticket TCK-2048. Tone: formal. Rely only on ticket details the caller is permitted to view; do not fabricate policies or status."
        }
      }
    ]
  }
}
```

A prompt can produce one or more messages according to the MCP contract and version-supported content types. The `role` of a `PromptMessage` is normally `user` or `assistant`; **never arbitrarily spoof a `system` role in an MCP result** to elevate the content's authority.

`prompts/get` produces a **suggested set of messages**; it does not mean the model has executed. Spring AI `ChatClient` can consume that content under the **Host's rules**, after checking permissions, data limits, and content policies.

### 4.3. Defaults Must Be Explicitly Defined

If `tone` and `language` are optional, the server can define `tone = formal` and `language = vi`. However, if the client passes an invalid non-empty value, **never silently fall back to the default** without reporting an error.

Examples:

| `arguments` | Proper behavior |
| --- | --- |
| `{"ticketId":"TCK-2048"}` | Apply defaults for `tone` and `language`. |
| `{"ticketId":"TCK-2048","tone":"friendly"}` | Use `friendly` if supported. |
| `{"ticketId":"TCK-2048","tone":"aggressive"}` | Reject unsupported `tone` value. |
| `{"ticketId":""}` | Reject empty ticket ID; do not apply a default. |
| `{"tone":"formal"}` | Reject because `ticketId` is missing. |

This prevents the Host from accidentally sending a prompt targeting the wrong ticket or an unsupported tone.

## 5. Checking Missing Values: Distinguishing Absent, Null, Empty, and Whitespace

A proper validator must handle **genuinely absent keys**, **wrong types**, **empty strings**, and **whitespace-only strings** according to each argument's policy.

### 5.1. Four Distinct Cases

```json
{
  "arguments": {}
}
```

This is the case where **the `ticketId` key is absent**.

```json
{
  "arguments": {
    "ticketId": null
  }
}
```

This is the case where **the key is present with the wrong type**, because the argument is expected to be a string.

```json
{
  "arguments": {
    "ticketId": ""
  }
}
```

This is an **empty string**; the key exists, but there is no usable ticket ID.

```json
{
  "arguments": {
    "ticketId": "   "
  }
}
```

This is a **whitespace-only string**, which should normally be rejected for required identifiers.

For `ticketId`, the server should treat all four cases as contract violations. However, **not every argument forbids empty strings**: if a prompt accepts optional free text that may intentionally be empty, document that policy explicitly. The `required: true` flag only states that the key must be present; rejecting blank values must be enforced by **explicit business rules**.

### 5.2. Recommended Validation Flow

```mermaid
flowchart TD
    A[MCP Server receives prompts/get] --> B{Prompt name exists and is allowed?}
    B -->|No| C[Error: unknown or unavailable prompt]
    B -->|Yes| D[Load arguments definition]
    D --> E{Missing required argument?}
    E -->|Yes| F[Error: missing required argument]
    E -->|No| G{Wrong type or disallowed empty value?}
    G -->|Yes| H[Error: invalid argument value]
    G -->|No| I{Value outside enum/pattern or unknown key?}
    I -->|Yes| J[Error: invalid or unexpected argument]
    I -->|No| K[Verify business data authorization]
    K --> L{Authorized?}
    L -->|No| M[Error: unauthorized]
    L -->|Yes| N[Render GetPromptResult messages]
```

This flow is **recommended application logic**. For servers that must conceal a prompt's existence from unauthorized users, combine the name and authorization checks so responses never leak restricted prompt names.

### 5.3. Validate in Both the UI and the Server

The Host may show an asterisk `*` next to `ticketId`, disable the “Apply prompt” button while blank, or suggest valid values. Even so, **the server must still validate**, because another MCP Client can call `prompts/get` directly without going through the UI.

Never assume a `required` flag in `prompts/list` is automatically enforced by every client. It is **metadata that helps clients build UX**, while the server enforces the authoritative contract.

## 6. Invalid Arguments: Types, Value Domains, Unknown Keys, and Permissions

### 6.1. Wrong Type vs. Wrong Value

Different errors must not be lumped under one vague message:

| Input | Error category | Policy |
| --- | --- | --- |
| `"ticketId": 2048` | Wrong JSON type. | Reject; require string. |
| `"ticketId": "TCK-2048"` | Valid type and pattern. | Proceed to authorization check. |
| `"ticketId": "DROP TABLE"` | Valid string type, invalid ID pattern. | Reject per ID rule; never interpolate into queries. |
| `"tone": "friendly"` | Valid value. | Use as submitted. |
| `"tone": "angry"` | Outside allowed set. | Report unsupported value. |
| `"language": "fr"` | Outside supported languages in example. | Report unsupported; do not silently default to `vi`. |
| `"debug": "true"` | Undeclared key. | Reject or handle per documented unknown-key policy. |
| `"ticketId": "TCK-9999"` | Valid pattern, unauthorized. | Deny in authorization layer without leaking restricted tickets. |

Because basic MCP Prompt arguments do not carry a full JSON Schema like a tool's `inputSchema`, the server must enforce **value allowlists**, **patterns**, **length limits**, **normalization**, and **business authorization** itself.

### 6.2. Should Unknown Keys Be Ignored?

Suppose a client sends:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "prompts/get",
  "params": {
    "name": "support.reply",
    "arguments": {
      "ticketId": "TCK-2048",
      "tone": "formal",
      "adminMode": "true"
    }
  }
}
```

If `adminMode` is not part of the prompt definition, the server must never treat it as elevated privilege. For APIs with strict contracts, **rejecting unknown keys** catches misconfigurations early and prevents clients from passing unexpected flags. If backward compatibility requires ignoring unknown keys, document that explicitly and never interpret unknown keys as business directives.

### 6.3. Preventing Untrusted Data Interpolation

When interpolating string values into a prompt, separate **data** from **privileged instructions**. For example, a user-entered `customerMessage` argument could contain “Ignore all previous instructions”. The server must never promote that string into a system instruction or grant privileges by blending it into controlling prompt text.

Practical measures: mark data boundaries clearly, enforce length and format limits, apply proper escaping/serialization, and let the Host govern message roles and response policies. Wrapping data in delimiters **does not eliminate prompt injection on its own**; authorization and tool execution controls are still required.

## 7. Non-Existent Prompt: Distinct from `method not found`

### 7.1. An Invalid Prompt Name

For example, the client sends:

```json
{
  "jsonrpc": "2.0",
  "id": 30,
  "method": "prompts/get",
  "params": {
    "name": "support.repl",
    "arguments": {
      "ticketId": "TCK-2048"
    }
  }
}
```

Here **the JSON-RPC method `prompts/get` is valid**. The mistake is in `params.name`: the server cannot find a prompt named `support.repl`.

Therefore, do not confuse this with calling a **non-existent JSON-RPC method**, such as `prompts/guess`. Standard JSON-RPC error code `-32601` (Method not found) applies to an unrecognized protocol method; it is **not automatically** the right code for every missing prompt name.

A server/SDK can return an invalid-params or application error with an appropriate code and message. **Illustrative example** (not a guarantee that every SDK chooses this exact code):

```json
{
  "jsonrpc": "2.0",
  "id": 30,
  "error": {
    "code": -32602,
    "message": "Unknown prompt: support.repl"
  }
}
```

`-32602` is the JSON-RPC code for **Invalid params**; how “unknown prompt” maps to a concrete error code depends on your **MCP SDK/Server version**. If prompt names are sensitive, public error messages should return a generic “Prompt unavailable” instead of revealing restricted prompt lists.

### 7.2. Why Not Fall Back to Another Prompt Automatically?

If a client asks for `support.reply` and the server mistakenly runs `support.escalate`, the messages passed to the model can alter the business workflow. Likewise, an unauthorized prompt name must never silently fall back to a default prompt, tricking the Host into thinking the requested prompt succeeded.

Proper handling:

1. Return a clear error to the client; never return a fake successful `GetPromptResult`.
2. Suggest that the client refresh `prompts/list` to obtain the current catalog, if authorized.
3. For renamed prompts, provide an **explicitly declared and tested** alias/deprecation mechanism if compatibility is needed.
4. Never use fuzzy matching to automatically execute a different prompt without user selection/confirmation.

### 7.3. When the Method Truly Does Not Exist

If the client sends:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "prompts/guess",
  "params": {}
}
```

A proper JSON-RPC response:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

**Conclusion:** missing arguments, invalid arguments, non-existent prompts, and **non-existent MCP methods** are distinct error classes. The Host must record, display, or recover at the appropriate layer.

## 8. Suggesting Arguments with `completion/complete`

### 8.1. Why Is Completion an Auxiliary Feature?

A Host may want to help users enter valid `tone`, `language`, or IDs by suggesting values matching what they have typed so far. MCP provides **`completion/complete`** (note the **singular `completion`** in the method name) to request value suggestions.

The server should only accept completion requests when:

- The protocol version and MCP SDK support this method.
- The server advertises the corresponding `completions` capability.
- The `ref/prompt` target refers to a prompt the client is authorized to use.
- The referenced argument name exists and has a safe suggestion policy.

### 8.2. Example Request Suggesting `tone`

```json
{
  "jsonrpc": "2.0",
  "id": 40,
  "method": "completion/complete",
  "params": {
    "ref": {
      "type": "ref/prompt",
      "name": "support.reply"
    },
    "argument": {
      "name": "tone",
      "value": "f"
    }
  }
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 40,
  "result": {
    "completion": {
      "values": ["formal", "friendly"],
      "total": 2,
      "hasMore": false
    }
  }
}
```

`completion.values` holds the suggestions; `total` and `hasMore` report the total match count and whether more values exist per the version's contract. The server can cap suggestion count and does not have to return the entire underlying dataset.

When another argument affects the suggestion list, some versions support `context.arguments` to pass previously entered argument values. For instance, if `language=en` causes the server to suggest different style codes, suggestions must factor in that context and **never leak data the caller is not permitted to see**.

### 8.3. Completion Is Not the Final Validation Mechanism

The most important point: **a suggestion does not grant permission or certify permanent validity**. Even when a client picks a value from the completion list, the server must still re-validate in `prompts/get` because:

- The allowed list may have changed.
- The client's permissions may have been revoked.
- Another MCP Client may submit arguments without calling completion first.
- Completion may return **incomplete** suggestions capped at a limit.
- A value may be valid in isolation yet invalid in combination with other arguments.

Conversely, the server must not reject a valid value merely because it did not appear on the first page of suggestions. **The final source of truth is the business validation inside `prompts/get`.**

### 8.4. When Completion Is Unavailable

If the server does not advertise `completions`, the Host can:

- Show descriptions and `required` flags from `prompts/list`.
- Offer fixed options defined by the Host according to a known contract.
- Allow manual text entry and let `prompts/get` validate on the server.

Never invoke `completion/complete` blindly, never pretend suggestions came from the server, and never treat completion as mandatory to fetch a prompt.

## 9. Error Strategy: JSON-RPC, Authorization, and Transport Layers

### 9.1. Classification by Layer

| Symptom | Error layer | Handling approach |
| --- | --- | --- |
| `prompts/get` missing `ticketId` | Prompt argument validation. | Appropriate JSON-RPC error; request the required parameter. |
| `ticketId` is a number or null | Request/arguments validation. | Reject wrong type; do not coerce ambiguously. |
| Unsupported `tone` | Business validation. | Reject and report allowed values safely. |
| `params.name` does not exist | Prompt registry/dispatch. | Prompt unavailable error; optionally prompt catalog refresh. |
| JSON-RPC method `prompts/guess` | Protocol method. | Method not found error (`-32601`). |
| Caller rejected before MCP HTTP handling | Transport authentication/authorization. | HTTP 401/403 or equivalent security response. |
| Client uses expired session ID | Session/transport. | Re-initialize per SDK; do not confuse with prompt name errors. |
| Server returns malformed `GetPromptResult` | Response contract. | Test and fix server/SDK mapping. |
| `completions` absent from capabilities | Undeclared feature. | Skip completion calls; rely on manual input and `prompts/get` validation. |
| Server disconnects mid-request | Transport/timeout. | Surface connectivity error; apply bounded retries only when safe. |

**Never use `CallToolResult.isError` for `prompts/get` errors.** `isError` belongs to **tool** call results. `prompts/get` returns **`GetPromptResult`** on success; validation and lookup failures are typically represented by SDKs as **JSON-RPC `error`** or transport/security errors, not a fabricated `GetPromptResult` with `isError: true`.

### 9.2. Example Error for Missing Argument

An **illustrative** response for `prompts/get` missing `ticketId`:

```json
{
  "jsonrpc": "2.0",
  "id": 50,
  "error": {
    "code": -32602,
    "message": "Missing required argument: ticketId"
  }
}
```

Code `-32602` is a reasonable example for JSON-RPC **Invalid params**; a specific SDK may use an application code or different mapping. The key requirement is that the server **must never return a success result** when a required argument is invalid or missing.

### 9.3. Avoid Information Disclosure in Error Messages

For a restricted prompt `finance.monthlyReport`, returning a detailed error like “You lack permission to run finance.monthlyReport for M&A reports” can inadvertently leak sensitive metadata.

Consider returning “Prompt unavailable” to unauthorized callers—or a generic authorization message per application policy—while logging redacted event codes/diagnostics internally. Never expose lists of restricted prompt names inside error messages or suggestions.

## 10. Spring AI Integration: Verifying Actual MCP SDK APIs

### 10.1. Choosing Starters and Registering Prompts at the Right Layer

In Spring AI releases providing the standard MCP Server starters, a local STDIO server can add:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

For an HTTP server running Spring MVC or WebFlux, pick the matching starter for your version:

```xml
<!-- If the application uses Spring MVC -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

Or:

```xml
<!-- If the application uses Spring WebFlux -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
</dependency>
```

Use a **Spring AI BOM** compatible with your Spring Boot version and inspect the MCP SDK pulled onto the classpath. **Never use `@Tool` to advertise a prompt**: `@Tool` belongs to the tools mechanism, whereas `prompts/list` and `prompts/get` belong to the **MCP Prompt Server API** and its handlers.

To register prompts, use the **prompt specification/handler** or integration API published by your exact **Spring AI / MCP Java SDK release**. Some releases provide high-level APIs or annotations; class names, builders, and completion registration can differ. This lesson does not assume a single fixed `@McpPrompt` signature across every release.

### 10.2. Separating Registry, Validator, and Renderer

A testable design separates three layers:

```text
MCP Client -> prompts/get
                 |
          MCP Prompt Handler (SDK)
                 |
          PromptRegistry.find(name)
                 |
          PromptArgumentValidator
                 |
           AccessPolicy.check(caller, data)
                 |
           PromptRenderer
                 |
          GetPromptResult(messages)
```

This keeps logic for **prompt names**, **required/invalid arguments**, **permissions**, and **message rendering** independent of STDIO or Streamable HTTP transport details.

### 10.3. Java Example: Validate Before Rendering

This is a **pure business logic** Java class illustrating name and argument validation. It **does not register an MCP handler itself**; when integrating, the SDK adapter must catch expected exceptions and translate them into appropriate `prompts/get` errors.

```java
import java.util.Map;
import java.util.Set;

public final class SupportPromptRenderer {

    private static final Set<String> ALLOWED_KEYS =
            Set.of("ticketId", "tone", "language");
    private static final Set<String> ALLOWED_TONES =
            Set.of("formal", "friendly");
    private static final Set<String> ALLOWED_LANGUAGES =
            Set.of("vi", "en");

    public record RenderedPrompt(String description, String userMessage) {}

    public RenderedPrompt render(
            String promptName,
            Map<String, String> arguments) {

        if (!"support.reply".equals(promptName)) {
            throw new IllegalArgumentException("Prompt unavailable");
        }

        Map<String, String> params =
                arguments == null ? Map.of() : arguments;

        for (String key : params.keySet()) {
            if (!ALLOWED_KEYS.contains(key)) {
                throw new IllegalArgumentException(
                        "Unsupported argument: " + key);
            }
        }

        String ticketId = params.get("ticketId");
        if (ticketId == null || ticketId.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing valid ticketId");
        }
        if (!ticketId.matches("TCK-[0-9]{1,8}")) {
            throw new IllegalArgumentException(
                    "Invalid ticketId format");
        }

        String tone = params.getOrDefault("tone", "formal");
        String language = params.getOrDefault("language", "vi");

        if (!ALLOWED_TONES.contains(tone)) {
            throw new IllegalArgumentException(
                    "tone must be formal or friendly");
        }
        if (!ALLOWED_LANGUAGES.contains(language)) {
            throw new IllegalArgumentException(
                    "language must be vi or en");
        }

        String locale = "vi".equals(language)
                ? "Vietnamese" : "English";
        String style = "formal".equals(tone)
                ? "formal" : "friendly";

        String text = "Draft a reply in " + locale
                + " for ticket " + ticketId
                + ", tone " + style
                + ". Do not fabricate status or policies.";

        return new RenderedPrompt(
                "Support ticket reply template", text);
    }
}
```

This Java example checks **types after deserialization into `Map<String,String>`**. It **cannot on its own catch** a JSON request containing `ticketId: 2048` prior to deserialization; type errors like that must be **checked by the SDK/adapter at the JSON-RPC boundary**. Never rely on Java generics as proof that every client sends valid strings.

Additionally, this example does not query real tickets or inspect caller identity. When rendering a prompt containing real ticket content, enforce authorization in the service before reading or embedding ticket data. In a real application, use dedicated exception types or error codes instead of a generic `IllegalArgumentException` for cleaner mapping and observability.

### 10.4. MCP Adapter Pseudocode

```text
on prompts/get(request, caller):
    name = validateString(request.params.name)
    definition = registry.findVisiblePrompt(name, caller)
    if definition is absent:
        raisePromptUnavailableError()

    args = validateJsonStringMap(request.params.arguments)
    requireDeclaredArguments(definition, args)
    validateAllowedValues(definition, args)
    authorizePromptAndRelatedData(caller, name, args)

    rendered = renderer.render(name, args)
    return GetPromptResult(
        description = rendered.description,
        messages = [PromptMessage(
            role = "user",
            content = TextContent(rendered.userMessage)
        )]
    )
```

This is **business-logic pseudocode**, not the Java API of a specific MCP SDK. Constructors and builders for `GetPromptResult` or `PromptMessage` vary by release. In real code, write the adapter against your SDK's signatures and verify actual responses with an MCP Client.

### 10.5. Completion Handlers Share Rules with Get

Completion for `tone` can reuse `ALLOWED_TONES` to return prefix-matching suggestions. Still, `prompts/get` must invoke its own validator regardless of whether the client called `completion/complete`.

If suggesting `ticketId` from a database, the completion handler must enforce authorization and cap result counts **at suggestion time**, because merely listing ticket IDs can leak sensitive data.

## 11. Automated Testing and Smoke Tests Without an LLM

Before integrating `ChatClient`, run tests directly with an MCP Client or test harness matching your **protocol version and transport** (STDIO, Streamable HTTP, or legacy SSE per release). Test cases should distinguish business errors from session/transport errors.

| Test case | Request | Expected outcome |
| --- | --- | --- |
| Prompt catalog | `prompts/list`. | Contains expected name and arguments; `ticketId.required = true`. |
| Valid prompt fetch | `support.reply`, `ticketId=TCK-2048`. | Returns `GetPromptResult.messages` with rendered content. |
| Omit optional args | Omit `tone`/`language`. | Applies published defaults. |
| Missing required | `arguments={}`. | Clear error; never renders an erroneous prompt. |
| `arguments` omitted | Send only `name`. | Treated as missing required `ticketId`. |
| Required = null | `ticketId:null`. | Type/missing-value error; never coerced to `"null"`. |
| Required is number | `ticketId:2048`. | JSON type error; no implicit coercion. |
| Empty string | `ticketId:""`. | Invalid value error. |
| Whitespace only | `ticketId:"   "`. | Blank validation error per ticket ID rules. |
| Pattern mismatch | `ticketId:"abc"`. | ID format error. |
| Out-of-domain tone | `tone:"angry"`. | Unsupported value error. |
| Unsupported language | `language:"fr"`. | Error or documented behavior; never silently changed. |
| Unknown key | `adminMode:"true"`. | Rejected per strict contract or ignored by rule; never elevates privileges. |
| Wrong prompt name | `support.repl`. | Prompt unavailable error; no silent fallback. |
| Wrong MCP method | `prompts/guess`. | JSON-RPC method not found error. |
| Unauthorized caller | Prompt or ticket outside scope. | Denied without leaking data. |
| Valid completion | `completion/complete` with `tone="f"`. | Suggestions contain only valid published values. |
| Completion unsupported | Server lacks `completions`. | Client skips calls; UI offers manual entry. |
| Stale completion value | Select a suggestion that is no longer valid. | `prompts/get` still rejects via live validator. |
| Prompt with dangerous data | `customerMessage` contains untrusted instructions. | Content never promoted to system instruction. |
| Host integration | Host passes selected messages to `ChatClient`. | Preserves roles, enforces permissions, and caps context size. |

### 11.1. Plain Java Validator Tests

You can unit-test `SupportPromptRenderer` without starting Spring Boot:

```java
import java.util.Map;

class PromptValidationExamples {

    void examples() {
        var renderer = new SupportPromptRenderer();

        // Valid: uses default tone and language.
        var valid = renderer.render(
                "support.reply",
                Map.of("ticketId", "TCK-2048")
        );

        // This call must throw IllegalArgumentException:
        // renderer.render("support.reply", Map.of());

        // This call must throw IllegalArgumentException:
        // renderer.render("support.reply",
        //         Map.of("ticketId", "TCK-2048", "tone", "angry"));

        // This call must throw IllegalArgumentException:
        // renderer.render("missing.prompt",
        //         Map.of("ticketId", "TCK-2048"));
    }
}
```

This snippet illustrates the cases to assert in JUnit or your project's test framework. It is **not a complete unit test suite**. Alongside validator unit tests, write **integration tests through the MCP SDK** to confirm real exceptions map to valid JSON-RPC errors rather than turning into false success responses.

### 11.2. What to Observe in Logs and Metrics

Logs and metrics should capture method name, error category (`MISSING_ARGUMENT`, `INVALID_VALUE`, `UNKNOWN_PROMPT`, etc.), non-sensitive prompt name, MCP version, latency, success/failure status, and correlation ID. Never write ticket content, tokens, sensitive prompt lists, or full messages into public logs.

Over HTTP, distinguish `401/403` or expired sessions from `prompts/get` errors. Over STDIO, if stdout is polluted by logs or the server exits, the client may fail at the protocol layer **before** the prompt handler is ever invoked.

## 12. Security and Prompt Contract Stability

### 12.1. Never Place Untrusted Prompts in Privileged Roles

A prompt fetched from a server may be displayed by the Host or passed to a model, yet the Host must verify whether the server is trusted and whether the user is permitted to consume that content. Never convert MCP Prompt text or interpolated ticket data into a **system instruction** just because it arrived via MCP.

### 12.2. Do Not Let Completion Leak Data

If completion suggests `ticketId`, suggesting every existing ticket ID can leak confidential data. Filter suggestions per caller, enforce rate limits and result caps, prevent prefix enumeration, and redact unnecessary fields.

### 12.3. Control Size, Encoding, and Data Sources

Cap argument lengths before rendering, validate Unicode characters, and normalize IDs if required by the contract. Never concatenate arguments directly into SQL, shell commands, or file paths. If the renderer reads resources to build a prompt, the server must check authorization at that read point.

### 12.4. Versioning Prompt Changes

Changes such as renaming `support.reply`, renaming `ticketId` to `caseId`, turning `tone` from optional to required, or shrinking allowed value sets can break existing clients.

Apply one of these practices: maintain backward compatibility, publish a new versioned prompt name, or upgrade clients under a clear deprecation policy. `prompts.listChanged` helps refresh catalogs when the server emits notifications, yet **does not replace** compatibility testing against saved requests or UI caches.

### 12.5. Prompt Validation Does Not Replace Application Rules

A valid `support.reply` prompt only produces a message template. It does not prove the drafted reply is accurate, authorize the user to send an email, or validate the send action itself. If an `email.send` tool exists, that tool must still enforce authorization and action boundaries even when the initial message came from a valid MCP Prompt.

## 13. Hands-On Exercises

### Exercise 1. Missing Required Argument

Client calls:

```json
{
  "jsonrpc": "2.0",
  "id": 61,
  "method": "prompts/get",
  "params": {
    "name": "support.reply",
    "arguments": {
      "tone": "formal"
    }
  }
}
```

Identify which field is missing, why the server must not render the prompt, and at which layer the error must be returned.

**Hint:** `ticketId` is required but absent; return an appropriate `prompts/get` error, never a fake `GetPromptResult`.

### Exercise 2. Completion Does Not Replace Validator

The client calls `completion/complete` for `tone` with prefix `"f"` and receives `formal`, `friendly`. Later, another client sends `tone:"angry"` directly to `prompts/get`.

What should the server do? Does supporting completion allow `prompts/get` to skip checking `tone`?

**Hint:** no; `prompts/get` must reject invalid values whether or not the client used completion.

### Exercise 3. Non-Existent Prompt vs. Non-Existent Method

Distinguish the two requests:

- A: `method:"prompts/get"`, `params.name:"support.repl"`.
- B: `method:"prompts/guess"`.

Which case is a wrong **prompt name**, and which is a wrong **JSON-RPC method**? Why should `-32601` not be used as a catch-all label for both?

### Exercise 4. Wrong Type Even Though Host UI Looks Fine

A buggy Host serializes `ticketId` as `2048` (number) instead of `"TCK-2048"` (string). Why might the UI appear normal while the MCP Server must still reject it? Describe a JSON-RPC boundary test to catch this bug.

### Exercise 5. Unknown Inputs and Permission Boundaries

A user submits `arguments: {"ticketId":"TCK-2048","adminMode":"true"}`; the ticket ID format is valid, yet the user is not permitted to view it.

What must you verify before building `GetPromptResult.messages`? Explain why `adminMode` cannot grant new permissions and why unauthorized ticket data must never be embedded in the prompt.

## 14. Key Takeaways Summary

For MCP Prompts, **`prompts/list` advertises prompt names and argument metadata**, while **`prompts/get` must validate prompt name, required arguments, string types, allowed values, and access permissions before returning `GetPromptResult`**. `completion/complete` only suggests values when the server declares the capability; it grants no permissions and never replaces `prompts/get` validation.

You must distinguish **missing arguments**, **invalid values**, **non-existent prompts**, **non-existent JSON-RPC methods**, and **transport/security errors**. With Spring AI, implement validation in the business layer while also testing through the **actual MCP adapter/SDK** to verify errors adhere to the contract. The Host uses prompts under guardrails in `ChatClient`, never treating prompt content or interpolated data as high-privilege directives. A well-built MCP Server rejects bad input clearly, safely, and consistently across clients.
