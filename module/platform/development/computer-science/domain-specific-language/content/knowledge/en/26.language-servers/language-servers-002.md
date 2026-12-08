# Session Initialization

In a **Language Server** architecture, the client and server are two processes collaborating to provide language features such as code completion, diagnostics, symbol navigation, rename, formatting, and refactoring support. Before exchanging these requests, both sides need to agree on the working environment and the capabilities each side supports. That initial exchange is called **session initialization**.

With the Language Server Protocol (LSP), the client sends a JSON-RPC request whose method is **initialize**. This request carries information about the client, the workspace, and the capabilities supported by the client. The server reads that information, prepares the necessary state, and returns **InitializeResult**, which advertises the server's capabilities. After receiving the result, the client sends the **initialized** notification to indicate that initialization is complete and the session can transition to exchanging normal messages.

Session initialization is not merely opening a socket or spawning a process. It is the initial contract that determines what environment the server will operate in, which features it supports, how it manages the workspace, and how it handles the session lifecycle. An improperly initialized server might still run but fail to provide the right features, send messages the client cannot understand, or use the wrong project directory.

## 1. What is session initialization?

**Initialization** is the first phase of an LSP session lifecycle. The client and server exchange information to establish context and negotiate capabilities before handling language requests.

This process typically consists of three main messages:

1. The client sends the **initialize** request.
2. The server returns a response containing **InitializeResult**.
3. The client sends the **initialized** notification.

Diagram:

~~~mermaid
sequenceDiagram
    participant C as Language Client
    participant S as Language Server
    C->>S: initialize request
    Note over S: Read client capabilities, workspace, and options
    S-->>C: InitializeResult + server capabilities
    C->>S: initialized notification
    Note over C,S: Session is ready for normal exchanges
    C->>S: textDocument/didOpen
    S-->>C: publishDiagnostics
~~~

In LSP, `initialize` is the first request the client sends to the server after establishing transport. The server must obey initialization state rules: do not process regular business requests as if the session were ready before completing the handshake. The `initialized` notification marks the point at which the client has received and applied the server's capabilities.

### 1.1. Why is a handshake necessary?

Client and server can differ in:

- Supported LSP versions.
- Features the editor can display.
- How workspaces and multiple folders are managed.
- Ability to send progress, diagnostics, or semantic tokens.
- How text positions are represented.
- Server-specific options or extensions.

The handshake prevents either side from assuming the other supports every feature. The client advertises its capabilities; the server advertises the capabilities it will provide in the current session.

### 1.2. LSP session and server process

A language server process may serve one session or multiple sessions depending on the client and server architecture. Many implementations spawn one process per workspace or group of workspaces. Regardless of process count, each connection or session must maintain its own initialization state and must not mix capabilities, workspaces, or documents across sessions.

## 2. Role of initialize in the LSP lifecycle

An LSP session lifecycle typically has the following phases:

1. The client launches the server or connects to a running server.
2. Both sides establish transport, typically stdio or socket.
3. The client sends the `initialize` request.
4. The server returns `InitializeResult`.
5. The client sends the `initialized` notification.
6. Both sides exchange requests, responses, and notifications.
7. The client sends a `shutdown` request when it wants to end cleanly.
8. The client sends an `exit` notification after shutdown is processed.
9. The process or session terminates.

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Initializing: initialize
    Initializing --> AwaitingInitialized: InitializeResult
    AwaitingInitialized --> Running: initialized
    Running --> ShuttingDown: shutdown
    ShuttingDown --> Exiting: shutdown response
    Exiting --> [*]: exit
~~~

The server should represent the lifecycle with explicit states, for example:

| State | Meaning | Typically valid messages |
|---|---|---|
| Starting | Process or transport has just been created | Waiting for `initialize` |
| Initializing | Processing `initialize` | `initialize` is in progress |
| AwaitingInitialized | `initialize` result returned, awaiting client confirmation | `initialized` |
| Running | Session is ready | Negotiated LSP requests/notifications |
| ShuttingDown | Processing `shutdown` | `shutdown` and completion |
| Exiting | Waiting to terminate process/session | `exit` |

State names are implementation details, not mandatory LSP enums. What matters is that the server enforces proper state transition rules.

## 3. Initialize request

The client sends a JSON-RPC request with the method `initialize`. The request includes an ID so the client can match the response to the original request.

Simplified example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "processId": 12345,
    "rootUri": "file:///projects/shop",
    "capabilities": {}
  }
}
~~~

The example above only illustrates the basic structure. In real LSP traffic, `params` has many fields depending on the protocol version and client. The server must parse according to the schema of the supported protocol version while properly handling optional fields or `null` values.

The `initialize` request typically carries these groups of information:

- Client process information.
- Workspace or root directory.
- Client capabilities.
- Custom initialization options.
- Locale and trace level if provided.
- Token for work-done progress if supported.

The server should not treat every field as mandatory. For instance, the client might not provide `processId` or a workspace root; some clients do not support workspace folders.

## 4. InitializeParams

In LSP, initialize parameters are represented by the **InitializeParams** structure. Common fields include:

| Field | Purpose |
|---|---|
| processId | Client process ID, or `null` if unknown |
| clientInfo | Client name and version |
| locale | Client locale if provided |
| rootPath | Legacy root path, deprecated |
| rootUri | Legacy workspace root URI, deprecated |
| initializationOptions | Custom options intended for the server |
| capabilities | Capabilities supported by the client |
| trace | Desired trace level |
| workspaceFolders | List of workspace folders if supported by the client |
| workDoneToken | Token used for progress of the initialization process |

Specific fields depend on the LSP version. A server should choose a clear protocol version, read fields according to the corresponding specification, and not assume every client sends the exact same dataset.

### 4.1. processId

`processId` indicates the client's process ID if the client can provide it. The value can be `null` when the client does not know or cannot provide this information.

The server can use this information for process management or operational diagnostics, but should not depend on it to determine the workspace or access permissions. A process ID is meaningful only within a specific OS and environment; it is not a stable identifier for a user or project.

### 4.2. clientInfo

`clientInfo` can contain the client's name and version. Example:

~~~json
{
  "name": "Example Editor",
  "version": "8.2.1"
}
~~~

The server can use this information for compatibility diagnostics or logging. Do not use the client name as a security mechanism or assume two clients with the same name always share identical capabilities.

### 4.3. locale

`locale` indicates the language or locale the client prefers to use if supported. The server can use it to select the language for messages or displayed content. Locale codes and fallbacks must be handled consistently; if a locale is unsupported, the server should use a defined fallback.

### 4.4. rootPath and rootUri

`rootPath` is a legacy field representing the workspace path and is deprecated. `rootUri` is also a legacy field for the root URI; newer LSP versions recommend using `workspaceFolders` to describe the workspace.

The server may still need to support older clients. In that case, a clear fallback policy is needed:

1. Use `workspaceFolders` if provided and appropriate.
2. Otherwise, consider `rootUri` according to the protocol version.
3. Only use `rootPath` for legacy client compatibility when necessary.
4. If no workspace root is present, switch to workspace-less mode or request separate configuration.

Never assume `rootUri` is always a valid URI or always points to an existing directory.

### 4.5. initializationOptions

`initializationOptions` is custom data sent from the client to the server. This is where a client can pass custom settings such as:

~~~json
{
  "settingsProfile": "strict",
  "enableExperimentalRules": true,
  "libraryPaths": ["./dsl-libs"],
  "analysisMode": "workspace"
}
~~~

The actual content depends on the contract between client and server. LSP does not impose a universal schema for `initializationOptions`.

The server should:

- Validate the type and value of each field.
- Provide default values.
- Ignore or explicitly report unsupported fields according to a defined policy.
- Not treat client data as inherently trustworthy.
- Document the schema and version of custom options.

Do not confuse `initializationOptions` with workspace configuration fetched via configuration requests after the session is running. Initialization options are suitable for data needed immediately during the handshake; settings that can change mid-session generally need a dedicated configuration mechanism.

### 4.6. trace

The `trace` field lets the client request a tracing level. Common levels are:

- `off`: do not trace messages at the protocol level.
- `messages`: record messages.
- `verbose`: record more detailed information.

Tracing is useful for debugging the handshake and LSP communication. The server must control log volume and avoid inadvertently writing sensitive document or configuration data to logs.

### 4.7. workDoneToken

`workDoneToken` links the initialization process to the progress mechanism. If the server performs long-running initialization work such as workspace indexing, it can report progress according to the capabilities advertised by the client.

The token is an identifier for the progress operation, not data for authentication or access control.

## 5. Workspace and workspaceFolders

The workspace defines the project scope that the language server analyzes. For a DSL, a workspace can contain source files, modules, schemas, libraries, configuration, and imported files.

In LSP versions supporting workspace folders, the client can send a list of folders:

~~~json
{
  "workspaceFolders": [
    {
      "uri": "file:///projects/shop",
      "name": "shop"
    },
    {
      "uri": "file:///projects/shared-rules",
      "name": "shared-rules"
    }
  ]
}
~~~

The server needs to distinguish between:

- The client does not support workspace folders.
- The client supports them, but no workspace folder is currently open.
- The client provides one or more workspace folders.

Do not assume there is always only a single root. A client can open multiple projects or related folders in the same window.

### 5.1. URIs and system paths

LSP uses URIs to identify resources. The server must convert URIs to system paths using a proper URI library rather than naively stripping the `file://` prefix.

Example:

~~~text
file:///C:/work/shop
file:///home/dev/shop
~~~

These two URI forms illustrate paths on different operating systems. Percent-encoding decoding, spaces, Unicode characters, and case sensitivity must be handled using a URI parser and platform filesystem rules.

### 5.2. A workspace is not a sandbox

The workspace root indicates the project scope; it does not automatically grant safe access to every nested file or file outside the workspace. When the server reads files, resolves imports, or runs tools, it must enforce appropriate access policies and path validation.

### 5.3. Workspace changes after initialization

The client can add or remove workspace folders mid-session if both client and server support this capability. The server must register or advertise the corresponding workspace folder capability, then handle change notifications according to the protocol.

Initialize only sets the initial state; it does not imply the workspace is immutable for the entire session lifetime.

## 6. Client capabilities

The `capabilities` field in `InitializeParams` describes the features the client can handle. The server uses this information to decide which capabilities to provide and how to format responses.

Simplified example:

~~~json
{
  "capabilities": {
    "textDocument": {
      "completion": {
        "completionItem": {
          "snippetSupport": true,
          "documentationFormat": ["markdown", "plaintext"]
        }
      },
      "hover": {
        "contentFormat": ["markdown", "plaintext"]
      },
      "publishDiagnostics": {
        "relatedInformation": true
      }
    },
    "workspace": {
      "workspaceFolders": true,
      "configuration": true
    }
  }
}
~~~

This example only shows a few fields. The actual capability tree is broad and has expanded across LSP versions.

### 6.1. Why must the client advertise capabilities?

A server may support more data formats than the client can display. For instance:

- A client might support Markdown in hover or only plaintext.
- A client might display completion items as snippets or only plain text.
- A client might accept diagnostics with related information or only basic messages.
- A client might support dynamic registration or only static capabilities.
- A client might support workspace folders, configuration, or progress.

The server must respond in a format compatible with the advertised capabilities.

### 6.2. Capabilities are not user feature settings

Capabilities describe what the client can technically handle, not necessarily whether the user has enabled every one of those features. For example, a client may support semantic tokens while the user disabled semantic highlighting in the UI. User configuration and protocol capabilities are distinct concepts.

### 6.3. Nested capabilities

Capabilities are organized into groups such as `general`, `textDocument`, `workspace`, and `experimental`. The server must read fields at their exact locations according to the LSP schema. Do not check a boolean at the wrong nesting level or infer a capability merely because a parent object exists.

## 7. Server capabilities

The server returns the capabilities it will provide for the current session. The result usually resides in the `capabilities` field of `InitializeResult`.

Example:

~~~json
{
  "capabilities": {
    "textDocumentSync": {
      "openClose": true,
      "change": 2
    },
    "hoverProvider": true,
    "definitionProvider": true,
    "completionProvider": {
      "resolveProvider": true,
      "triggerCharacters": [".", ":"]
    }
  },
  "serverInfo": {
    "name": "Example DSL Language Server",
    "version": "1.4.0"
  }
}
~~~

This is a simplified example. The server should only advertise capabilities it genuinely implements and can sustain throughout the session.

Some common capability groups:

| Group | Example |
|---|---|
| Text synchronization | `textDocumentSync` |
| Navigation | `definitionProvider`, `referencesProvider`, `implementationProvider` |
| Contextual information | `hoverProvider`, `signatureHelpProvider` |
| Completion | `completionProvider` |
| Analysis and code fixes | `codeActionProvider`, `renameProvider` |
| Document structure | `documentSymbolProvider`, `foldingRangeProvider` |
| Formatting | `documentFormattingProvider`, `documentRangeFormattingProvider` |
| Advanced analysis | `semanticTokensProvider`, `inlayHintProvider` |
| Workspace | `workspaceSymbolProvider`, `executeCommandProvider` |

This list only gives examples of common capabilities, not a mandatory set.

### 7.1. Advertising capabilities accurately

If the server declares `hoverProvider` as `true`, the client may send `textDocument/hover`. If the server has no corresponding handler yet still advertises the capability, the client will send requests the server cannot handle properly.

Conversely, if the server implements a feature without advertising the capability as required by the protocol, the client may never invoke that feature.

### 7.2. Static capabilities and dynamic registration

Some features can be advertised immediately in `InitializeResult`. Other features can be registered dynamically later if the client supports dynamic registration.

For example, the server might register a formatter for a specific document type or workspace after receiving configuration. The client must advertise the corresponding `dynamicRegistration` support; the server must not unilaterally send registrations the client does not support.

### 7.3. Workspace-dependent capabilities

A server might have general capabilities but only enable certain features when the workspace contains matching configuration or dependencies. When a capability is statically advertised, it must work properly for the session. If per-document or per-workspace toggling is needed, dynamic registration can be an appropriate representation when supported.

## 8. InitializeResult

After reading `InitializeParams` and preparing state, the server returns **InitializeResult**. Its primary component is `capabilities`; the server may also include `serverInfo` and `experimental` data according to the protocol schema.

Example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "capabilities": {
      "textDocumentSync": 2,
      "hoverProvider": true,
      "definitionProvider": true
    },
    "serverInfo": {
      "name": "Example DSL Server",
      "version": "1.0.0"
    }
  }
}
~~~

### 8.1. capabilities

This is the most critical part of `InitializeResult`. It informs the client which requests, notifications, or behaviors the server supports in the session.

The server must ensure advertised capabilities align with:

- Registered handlers.
- Protocol version.
- Client capabilities.
- Runtime configuration.
- Successful initialization state.

### 8.2. serverInfo

`serverInfo` can provide the server name and version. It is useful for diagnostics, logs, error reporting, and compatibility support. It is identifying metadata, not the sole mechanism for version negotiation.

### 8.3. experimental

Some implementations may use the `experimental` field for experimental features. Client and server must agree on a custom schema. Core features or stable contracts should not be placed in this field if standard capabilities already exist for them.

### 8.4. positionEncoding

In newer LSP versions, the server can negotiate how text positions are represented via `positionEncoding`. If no other encoding is negotiated, UTF-16 is the default according to the LSP specification. Server and client must agree on offset counting so ranges, diagnostics, and edits target the right characters, especially for Unicode characters outside the Basic Multilingual Plane.

## 9. The initialized notification

After receiving `InitializeResult` and applying server capabilities, the client sends the notification:

~~~json
{
  "jsonrpc": "2.0",
  "method": "initialized",
  "params": {}
}
~~~

This notification has no response because it is a JSON-RPC notification, not a request.

The server can use this moment to:

- Start background work that did not need to complete before `InitializeResult`.
- Register dynamic capabilities if supported by the client.
- Send status notifications or progress according to the protocol.
- Request workspace configuration if appropriate.
- Start workspace indexing or analysis.

Messages that rely on the client supporting a capability should not be sent before the handshake completes and the relevant capability has been negotiated.

### 9.1. Initialization work before and after initialized

Some work must complete before returning `InitializeResult`, for example:

- Reading essential configuration to determine capabilities.
- Selecting the DSL target or dialect.
- Creating services needed for the first request.
- Determining encoding and protocol behavior.

Time-consuming tasks such as indexing the entire workspace can continue after `initialized` if the architecture allows. In that case, the server can report progress or handle requests while indexing is incomplete, provided the not-ready behavior is well-defined.

## 10. Dynamic registration after initialization

Some capabilities can be registered dynamically after the session is initialized. The client must advertise that it supports dynamic registration for the corresponding group.

Conceptual example:

~~~text
client capabilities:
    textDocument.completion.dynamicRegistration = true

server:
    client/registerCapability(
        method = "textDocument/completion",
        registerOptions = ...
    )
~~~

Dynamic registration is useful when:

- Capabilities depend on file types.
- A workspace enables or disables features.
- The server loads extensions after initialization.
- Certain documents have different language modes.
- The server needs to register or unregister providers based on project state.

The server must store registration IDs so it can unregister them at the right time. If the client does not support dynamic registration, the server must choose static capabilities or omit the feature.

## 11. Negotiating position encoding

Positions in LSP are represented by `line` and `character`. How `character` is counted affects ranges in diagnostics, completion, text edits, and selections.

In protocol versions with position encoding negotiation:

- The client can advertise the encodings it supports.
- The server selects a compatible encoding and announces it in `InitializeResult`.
- If no other choice is negotiated, UTF-16 is the default per protocol.

Example:

~~~json
{
  "capabilities": {
    "general": {
      "positionEncodings": ["utf-8", "utf-16"]
    }
  }
}
~~~

The server can pick an encoding supported by both sides. The same encoding must be used in every message containing a position or range during the session.

### 11.1. Why does Unicode make this important?

A visible character on screen can occupy multiple code units or bytes. For example, an emoji or a character outside the BMP has different lengths when counted in UTF-8, UTF-16, and Unicode scalar values. If the server and client use different counting methods, a text edit can modify the wrong location.

### 11.2. Avoid calculating offsets directly in bytes

Do not use UTF-8 byte indices as character offsets if the session uses UTF-16. The server should have a position conversion abstraction and test it with strings containing Vietnamese diacritics, combining marks, and emojis.

## 12. Initial configuration and changing configuration

`InitializeParams` provides `initializationOptions` for custom settings. However, many settings can change while the session is active and require `workspace/configuration` or `didChangeConfiguration` depending on client capabilities.

Initial options example:

~~~json
{
  "dialect": "strict",
  "enableExperimentalParser": false
}
~~~

Workspace configuration example that may be requested later:

~~~json
{
  "dsl": {
    "validation": "strict",
    "maxDiagnostics": 100
  }
}
~~~

The server should distinguish between:

- Configuration required to set up the session.
- Configuration that can be read after `initialized`.
- Configuration that can change and requires refreshing analysis.
- Configuration specific to each workspace folder.
- Configuration specific to individual documents if the DSL permits.

When configuration changes, the server must determine which documents or caches are affected and re-run the corresponding analysis.

## 13. Workspace initialization and indexing

A language server for a DSL often needs to locate modules, schemas, imports, and dependencies in the workspace. This work can begin during initialization or after `initialized`.

A possible sequence:

1. Read workspace folders.
2. Load workspace-level configuration.
3. Determine file patterns and dialect.
4. Build the project model.
5. Scan manifests and module metadata.
6. Index symbols.
7. Analyze dependencies.
8. Become ready to provide full navigation and completion.

### 13.1. Indexing should not block the handshake for too long

If the workspace is large, indexing everything before returning `InitializeResult` can make the client wait too long or time out. The server should do only what is necessary to determine capabilities and initial configuration, then run indexing in the background if possible.

### 13.2. Requests arriving while indexing is incomplete

The client may send `didOpen` or other requests immediately after `initialized` while indexing is still running. The server needs a policy:

- Return local results from the current document.
- Wait for the needed portion of the index within a time limit.
- Return partial results if the feature allows.
- Send progress so the client knows the status.
- Update results once indexing completes.

Avoid returning incorrect results simply because the index is not ready yet.

### 13.3. Multiple workspace folders

Each folder may have its own configuration, module roots, or dialect. The server must manage project context by URI and not use a single global root if the client opens multiple workspaces.

## 14. Initialization and capabilities of a DSL Language Server

A server for a DSL may provide the following features:

| Feature | Corresponding LSP capability |
|---|---|
| Source text synchronization | `textDocumentSync` |
| Keyword and symbol completion | `completionProvider` |
| Type and documentation display | `hoverProvider` |
| Go to declaration | `definitionProvider` |
| Find usages | `referencesProvider` |
| Rename symbol | `renameProvider` |
| Display diagnostics | `publishDiagnostics` via text synchronization/analysis |
| Quick fixes | `codeActionProvider` |
| File/module structure | `documentSymbolProvider` |
| Formatting | `documentFormattingProvider` |
| Semantic highlighting | `semanticTokensProvider` |
| Inlay hints | `inlayHintProvider` |

The server does not have to support all of them. The capability set should reflect the actual implementation and maturity of each feature.

### 14.1. Capabilities by document type

A DSL may have several file types:

- Primary source files.
- Schema files.
- Manifest files.
- Template files.
- Generated or embedded DSL files.

The server needs to identify the appropriate language IDs and file schemes. Capabilities can be applied via selectors or registration options depending on the feature and protocol version.

### 14.2. Extension-dependent capabilities

If a plugin adds completion or semantic tokens, the server can add the corresponding capability once the plugin is loaded. If plugin loading happens after `initialized`, dynamic registration is required when the client supports it.

## 15. Error handling during initialization

Initialization can fail due to:

- Invalid `InitializeParams`.
- Client using an unsupported protocol version or structure.
- Custom options having invalid types or values.
- Unreadable essential configuration.
- Invalid workspace URI.
- Missing runtime dependency.
- Server unable to initialize a mandatory service.

The server must return an appropriate JSON-RPC error response instead of silently closing the connection or returning an inconsistent `InitializeResult`.

### 15.1. Retryable errors

The protocol has a mechanism for representing initialization errors and retry information in defined cases. The server should only allow retries when state can be cleaned up and re-sending `initialize` is valid under the contract. Do not use retry as a way to hide permanent configuration errors.

### 15.2. Do not leave half-initialized state

If initialization fails after opening files, spawning threads, or allocating resources, the server must release them. A retry must not inherit caches or corrupt transaction contexts from the previous attempt.

### 15.3. Diagnostics and logs

Logs should record:

- Client name/version if available.
- Supported protocol mode or version.
- Accepted workspace URIs.
- Reason `initialize` failed.
- Services or dependencies that failed to initialize.

Do not log the entirety of `initializationOptions` if they may contain sensitive paths, tokens, or credentials.

## 16. State rules before and after initialize

The server must handle out-of-order messages properly.

For example:

- A hover request before initialization completes: cannot be processed as if in the `Running` session state.
- An `initialized` notification before `InitializeResult`: out of order.
- Repeated `initialize` requests on the same session: must be handled according to protocol rules and session architecture without creating overlapping states.
- Regular requests after `shutdown`: must not be processed as an active session.

LSP defines error codes and JSON-RPC rules for such invalid protocol cases. Implementations should use specification-compliant error handling rather than inventing non-standard responses.

### 16.1. A state machine in code

Pseudocode example:

~~~text
onMessage(message):
    switch session.state:
        case Starting:
            require message.method == "initialize"
            handleInitialize(message)

        case AwaitingInitialized:
            require message.method == "initialized"
            session.state = Running

        case Running:
            dispatchNegotiatedMessage(message)

        case ShuttingDown:
            handleShutdownStateMessage(message)

        case Exiting:
            rejectOrIgnoreAccordingToProtocol(message)
~~~

This is an outline. A real server must distinguish requests, responses, and notifications, as well as special messages permitted by the protocol in each state.

## 17. Complete initialize handshake example

### 17.1. Client sends initialize

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "processId": 12345,
    "clientInfo": {
      "name": "Example Editor",
      "version": "8.2"
    },
    "rootUri": "file:///workspace/inventory",
    "capabilities": {
      "textDocument": {
        "completion": {
          "completionItem": {
            "snippetSupport": true
          }
        },
        "hover": {
          "contentFormat": ["markdown", "plaintext"]
        }
      },
      "workspace": {
        "workspaceFolders": true
      }
    },
    "initializationOptions": {
      "dialect": "inventory-v2"
    },
    "trace": "off"
  }
}
~~~

### 17.2. Server returns InitializeResult

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "capabilities": {
      "textDocumentSync": {
        "openClose": true,
        "change": 2
      },
      "completionProvider": {
        "triggerCharacters": [".", ":"]
      },
      "hoverProvider": true,
      "definitionProvider": true,
      "documentSymbolProvider": true
    },
    "serverInfo": {
      "name": "Inventory DSL Language Server",
      "version": "1.2.0"
    }
  }
}
~~~

### 17.3. Client sends initialized

~~~json
{
  "jsonrpc": "2.0",
  "method": "initialized",
  "params": {}
}
~~~

Afterward, the client can open a document:

~~~json
{
  "jsonrpc": "2.0",
  "method": "textDocument/didOpen",
  "params": {
    "textDocument": {
      "uri": "file:///workspace/inventory/rules.dsl",
      "languageId": "inventory-dsl",
      "version": 1,
      "text": "rule stock-check { ... }"
    }
  }
}
~~~

The server uses the document text along with the initialized workspace model to analyze it and can send `publishDiagnostics` if capabilities and state allow.

## 18. Example initialize handling in the server

The following pseudocode illustrates the handler's responsibilities:

~~~text
handleInitialize(params):
    assert session.state == Starting
    session.state = Initializing

    clientCaps = parseClientCapabilities(params.capabilities)
    workspace = resolveWorkspace(
        params.workspaceFolders,
        params.rootUri,
        params.rootPath
    )
    options = validateInitializationOptions(
        params.initializationOptions
    )
    encoding = negotiatePositionEncoding(clientCaps)

    services = createRequiredServices(workspace, options)
    serverCaps = computeServerCapabilities(
        clientCaps,
        services,
        encoding
    )

    session.clientCapabilities = clientCaps
    session.workspace = workspace
    session.services = services
    session.positionEncoding = encoding
    session.state = AwaitingInitialized

    return InitializeResult(
        capabilities = serverCaps,
        serverInfo = currentServerInfo()
    )
~~~

The handler should not simply return a static capability object without checking the environment. If the parser, indexer, or provider has not been created, the server could advertise a non-functional capability.

### 18.1. Separating responsibilities in implementation

The responsibilities can be split into:

- Protocol decoder validating the JSON-RPC envelope.
- Initialize handler reading `params`.
- Capability negotiator computing the intersection of client/server capabilities.
- Workspace manager building the project context.
- Configuration loader validating options.
- Service container instantiating required services.
- Session manager storing state and metadata.

Separating responsibilities helps test each piece individually and prevents one handler from initializing too much unrelated logic.

## 19. Capability negotiation as an intersection

A useful way to think about capabilities used in a session is that they must simultaneously satisfy:

1. The server has an implementation.
2. The client is capable of receiving it.
3. The protocol version permits it.
4. Current configuration and workspace enable the feature.

This can be described as:

\[
C_{\text{session}} =
C_{\text{server}}
\cap C_{\text{client}}
\cap C_{\text{protocol}}
\cap C_{\text{configuration}}
\]

This is a conceptual model, not a literal operation in the protocol. Some capabilities are advertised in specific structures, and some can be dynamically registered. However, this model emphasizes that the server should not advertise a feature merely because handler code exists.

For example, the server has a semantic tokens provider, but the client does not support the required token types or registration mode. The server must choose a compatible configuration or leave the provider disabled for the session.

## 20. Multi-root workspaces and session context

With clients supporting multiple workspace folders, the server needs to design project contexts so requests can be routed accurately.

Example:

~~~text
Session
├── WorkspaceFolder: /workspace/app
│   ├── dialect: app-dsl
│   └── project index
└── WorkspaceFolder: /workspace/shared
    ├── dialect: shared-schema
    └── project index
~~~

When an open document's URI belongs to a folder, the server must determine the corresponding project context. If a file lies outside all folders, the server can handle it in standalone mode or according to a defined policy.

### 20.1. Duplicate files or modules

Two workspace folders might both contain the same module name or file name. The server must identify resources by URI and project context, not by basename alone.

### 20.2. Workspace folder changes

When the client adds or removes folders, the server must update the index, module resolution, and diagnostics. Open documents may need to be re-resolved if the dependency graph changes.

## 21. Security and trust boundary during initialization

`InitializeParams` originates from the client and must be treated as input requiring validation. Fields may contain untrusted URIs, paths, options, or metadata.

Principles:

- Validate URI schemes and paths.
- Do not execute commands merely because options request them.
- Do not load arbitrary plugins from paths sent by the client.
- Limit size and depth of options data.
- Do not log secrets or tokens.
- Enforce process filesystem and network permissions.
- Check for symlinks and path traversal if the server reads files in the workspace.
- Do not treat the workspace root as an absolute security boundary.

If the server supports extensions or command execution, that capability must be controlled separately. Session initialization should not become an avenue for a client to send configuration that causes the server to execute arbitrary code.

## 22. Performance and resilience during initialization

Initialization needs to be fast enough that the editor does not hang, while still establishing a consistent state.

### 22.1. Distinguishing the critical path from background work

The critical path typically includes:

- Parsing and validating params.
- Selecting protocol behavior.
- Loading mandatory configuration.
- Creating minimal required services.
- Computing server capabilities.

Background work can include:

- Scanning the entire workspace.
- Indexing symbols.
- Computing large dependency graphs.
- Loading optional metadata.
- Building caches.

### 22.2. Progress

If the client supports work-done progress, the server can report indexing or setup progress. Progress should reflect actual work rather than emitting fake notifications just to keep the UI looking busy.

### 22.3. Cache

The server can reuse caches across sessions if the cache is keyed by workspace identity, configuration, compiler version, and dependencies. Do not reuse stale caches when the dialect or project configuration has changed.

### 22.4. Recovery when auxiliary services fail

If the indexer fails to start while the parser and basic diagnostics still work, the server can run in a degraded mode if the contract allows. In that case, `InitializeResult` must accurately reflect the actual capabilities. If an essential service cannot be initialized, the server should return an `initialize` error.

## 23. Testing the initialization process

Initialization testing focuses on the handshake, state machine, and capability negotiation.

### 23.1. Valid params tests

- Client provides one workspace folder.
- Client provides multiple workspace folders.
- Client provides no workspace root.
- `processId` is `null`.
- `clientInfo` or `locale` is missing.
- `initializationOptions` is empty or contains valid values.

### 23.2. Capability tests

- Client supports snippets and server advertises completion accordingly.
- Client supports plaintext only and hover does not send or advertise Markdown.
- Client does not support dynamic registration.
- Server does not advertise capabilities when a provider is not ready.
- Position encoding is negotiated consistently.

### 23.3. Lifecycle tests

- `initialize` is the first request.
- `initialized` is only processed after `InitializeResult`.
- Regular requests before `Running` are handled according to protocol error policy.
- `shutdown` and `exit` follow the proper sequence.
- `initialize` failure releases resources.
- Retries occur only when permitted.

### 23.4. Workspace tests

- URIs with spaces and Unicode.
- URIs on Windows and Unix.
- Multiple roots with identically named modules.
- Workspace folders added or removed.
- Files located outside the workspace.

### 23.5. Integration tests with a client

An integration test should start the server over a real transport, send an `initialize` request, verify the response, send `initialized`, and invoke at least one advertised feature. This test confirms the handshake is not only correct at the object level but also works over framing and JSON-RPC.

## 24. Common design mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Handling business requests before `initialized` | Session in unready state | Use a state machine and enforce lifecycle |
| Assuming `rootUri` always has a value | Fails when client has no open workspace | Support `null` and `workspaceFolders` |
| Supporting only one workspace root | Mis-analyzes multi-root projects | Manage context per workspace folder |
| Advertising all server capabilities | Client invokes unimplemented providers | Compute capabilities from implementation and client support |
| Ignoring client capabilities | Responses incompatible with editor | Negotiate capabilities before returning results |
| Using unvalidated `initializationOptions` | Invalid config or dangerous data enters runtime | Validate schema and constrain values |
| Running heavy indexing before response | Editor waits too long on `initialize` | Separate critical setup and background indexing |
| Using wrong position encoding | Diagnostics and edits misaligned on Unicode | Negotiate and use a single consistent encoding |
| Loading plugins from untrusted paths | Arbitrary code execution risk | Enforce trust policy and allowlist |
| Failing to clean up on `initialize` error | Leaks threads, file handles, or caches | Use cleanup path on failure state |
| Logging entire options | May leak sensitive information | Redact and log only needed metadata |
| Treating `initialized` as a request | Server waits for a non-existent response | Handle properly as a notification |

## 25. Designing initialization for a DSL Language Server

When implementing session initialization, you can follow these steps:

1. **Choose the LSP version:** define the protocol version and target feature set.
2. **Define the session lifecycle:** `Starting`, `Initializing`, `Running`, `ShuttingDown`, and required states.
3. **Read InitializeParams:** validate process metadata, workspace, locale, trace, and options.
4. **Design the workspace model:** support `workspaceFolders`, legacy client fallbacks, and workspace-less mode.
5. **Build a capability negotiator:** match client capabilities against actual providers.
6. **Choose position encoding:** apply default or negotiate per protocol.
7. **Create essential services:** parser, project model, configuration, and session providers.
8. **Build InitializeResult:** advertise only ready and compatible capabilities.
9. **Handle initialized:** start permitted background work and dynamic registrations.
10. **Manage configuration changes:** determine what needs refreshing after the handshake.
11. **Design error handling and cleanup:** error classification, retry policy, and resource release.
12. **Test transport and lifecycle:** verify real requests/notifications, workspaces, and Unicode positions.

An initialization specification should document custom options schemas, supported capabilities, protocol versions, workspace behavior, encoding, and server state after each message.

## 26. Criteria for a good session initialization process

A good initialization process completes the handshake quickly, clearly establishes the workspace environment, negotiates capabilities accurately, and brings the server into a predictable ready state. When errors occur, it must return sufficiently clear information and release allocated resources.

Key questions:

- Is the `initialize` request handled before any business requests?
- Does the server understand the exact `InitializeParams` version and schema?
- How are `workspaceFolders`, `rootUri`, and workspace-less cases handled?
- How are client capabilities used to determine server capabilities?
- Does `InitializeResult` advertise only features that genuinely work?
- Is the `initialized` notification handled properly as a notification?
- Is dynamic registration used only when the client supports it?
- Is position encoding consistent across all ranges and text edits?
- Is indexing decoupled from the critical path when needed?
- Are initialization failures backed by clear cleanup and retry policies?

Session initialization establishes the initial contract between the Language Client and Language Server. When `InitializeParams`, workspace context, capability negotiation, `InitializeResult`, and the `initialized` notification are handled properly, the server can provide DSL features tailored to the client and project environment while maintaining a clear, controllable session lifecycle.
