# Roots and the Limits of Declaring Resource Scope

> **Lesson Objective:** Understand what `roots` in the Model Context Protocol (MCP) are for, **which side advertises them** and **which side requests the roots list**; distinguish roots from `resources` and real authorization mechanisms; know how to design a Spring AI application with an MCP Client/Server that operates safely with working directories, root changes, symbolic links, path traversal, and STDIO/HTTP connections; and build tests proving the Server cannot read outside its permitted scope.

**Module Context:** This lesson belongs to the **Request Context and Optional MCP Features** chapter of **SPRING_AI_MCP**. The module introduces how Spring AI uses MCP so AI applications can access **tools, resources, and prompts** through a shared contract, build MCP Servers/Clients, integrate `ChatClient`, choose transports, enforce permissions, and test tool-calling failure cases. This lesson focuses on **Roots** — an optional capability for the Client to supply context on which working areas the Server should treat as relevant, rather than **a sandbox or automatic permission grant**.

## 1. The Problem: Which Project Is "Analyze My Project"?

Imagine building a coding assistant with Spring AI. The Host uses `ChatClient` and connects to an MCP Server specialized in source code search over STDIO. The user's machine has:

```text
/workspace/customer-support/        # active project
/workspace/internal-payments/        # another, sensitive project
/home/developer/.ssh/                # personal keys
/home/developer/Downloads/           # many unrelated files
```

The user asks: "Read the source code and find where retry errors are handled." The MCP Server provides `search_files` and `read_file` tools. If the Server does not know the current working directory, it may search the wrong project. If the Client merely writes "here is the project directory" in the prompt and hopes the Server restricts itself, the Server can still be invoked with out-of-scope paths.

**Roots solve the context part:** the MCP Client can announce the list of root directories/resources the Server should treat as the working scope. For example, the Client tells the Server:

```text
Root name: Customer Support Workspace
Root URI : file:///workspace/customer-support
```

Yet the critical security question is: **If the model asks to read `file:///home/developer/.ssh/id_ed25519`, what actually stops the Server from opening the file?**

**Not the roots message itself.** Server-side validation policies, operating system permissions, and additional isolation controls are required.

### 1.1. Desired Outcomes

A properly designed system must:

1. Inform the Server of the relevant workspace when the Client supports roots.
2. Read permitted files inside the workspace when authorized.
3. Reject out-of-scope paths even when requested by the model or tool arguments.
4. Reject paths using `..`, symbolic links, or unusual URI encodings aimed at escaping scope.
5. Never accidentally expose the entire filesystem if the Client does not support `roots` or returns an empty list.
6. Handle workspace changes and Server disconnections consistently.

## 2. What Are Roots in MCP?

A **Root** is a working-scope descriptor that an **MCP Client can provide to an MCP Server**. For typical filesystem usage, each root has:

- `uri`: URI identifying the root directory; in common roots specifications, the supported form is a URI with the `file://` scheme.
- `name`: a human-friendly name helping the Server/application distinguish the root, usually an optional field.

Example:

```json
{
  "uri": "file:///workspace/customer-support",
  "name": "Customer Support Workspace"
}
```

**Roots are contextual and directional information**, not file contents already read. Advertising a root does not mean the Client has:

- Sent the entire directory contents to the Server.
- Mounted that directory onto a remote HTTP server.
- Granted tokens/read permissions for every file under the root.
- Configured `ChatClient` to call every filesystem tool.
- Blocked the Server at the OS level from accessing files outside the root.

**Key principle:** Roots describe *where the Server should operate*, while **authorization/sandboxing mechanisms determine what the Server can actually do**.

### 2.1. Roots Are an Optional Feature

Not every MCP Client supports roots, and not every MCP Server needs them. A Server querying inventory via a database normally has no reason to read directories on the Client machine. A Server assisting with code editing or local document search can find roots very helpful.

In MCP, roots support is advertised through **client capabilities**. The Server must rely on negotiated capabilities rather than assuming `roots/list` is always callable.

### 2.2. Roots Are Typically Directories, Not Arbitrary URLs

Do not see an apparently valid URI and automatically treat it as an MCP root. In specifications constrained to filesystem roots, `file://` is the supported URI type; `https://example.com/api` or `postgres://...` does not automatically become a valid root under the same contract.

If your project needs to scope access to APIs, databases, or tenants, design **dedicated resource allowlists and business permissions**. Do not use roots as a universal authorization mechanism for every backend.

## 3. Distinguishing Roots, Resources, Tools, and Request Context

A major pitfall is seeing **roots** and **resources** both refer to "resources" and using them interchangeably.

| Component | Who Provides It? | Who Calls the Method? | Meaning |
| --- | --- | --- | --- |
| **Roots** | **Client** provides the list to **Server**. | **Server → Client:** `roots/list`. | Suggests filesystem/workspace scope the Server should focus on. |
| **Resources** | **Server** exposes them to **Client**. | **Client → Server:** `resources/list`, `resources/read`. | URI-addressed content the Client can discover and request to read. |
| **Tools** | **Server** exposes them to **Client**. | **Client → Server:** `tools/list`, `tools/call`. | Actions/functions with parameters and an execution contract. |
| **Prompts** | **Server** exposes them to **Client**. | **Client → Server:** `prompts/list`, `prompts/get`. | Prompt templates provided by the Server. |
| **Request context** | Managed by Host/transport/SDK per features. | Varies by invocation and architecture. | Identity, trace, scope, deadline, and processing context. |

Roots do not automatically appear in `resources/list`, nor do they turn into a `ToolCallbackProvider`. A Server may use Client-provided roots to determine relevant paths and then **independently** expose a file-reading tool or URI-specific resources.

### 3.1. Remember the Direction of Calls

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    H->>C: Configure workspace roots
    C->>S: initialize: clientCapabilities.roots
    S-->>C: serverInfo + serverCapabilities
    C->>S: notifications/initialized
    S->>C: roots/list
    C-->>S: List of root URIs
    C->>S: tools/list
    S-->>C: search_files, read_file
    H->>C: Permitted tool callback
    C->>S: tools/call read_file(...)
    S->>S: Validate path + permissions + root policy
    S-->>C: Permitted content or error
```

Here, the **Server initiates `roots/list`**, even though the Client supplies the list. Conversely, the **Client** initiates `tools/list` and `resources/list` against the Server.

### 3.2. Roots Are Not a Content-Reading Method

A `roots/list` response contains only metadata:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "roots": [
      {
        "uri": "file:///workspace/customer-support",
        "name": "Customer Support Workspace"
      }
    ]
  }
}
```

It does **not** contain the inner file listing, file sizes, source code contents, or credentials. To read a file, the Server must still have a way to access that file **and** enforce the corresponding access policy.

## 4. Capability Negotiation: Client Announces Roots Support

The MCP Client advertises capabilities during `initialize`. Illustrative message:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "roots": {
        "listChanged": true
      }
    },
    "clientInfo": {
      "name": "spring-ai-workspace-host",
      "version": "1.0.0"
    }
  }
}
```

**Note:** `2025-06-18` is an **illustrative protocol version**, not necessarily the latest or the sole version supported by Spring AI. At runtime, the MCP Java SDK negotiates an appropriate version between Client and Server.

In the example:

- `capabilities.roots` indicates the Client can serve roots requests.
- `listChanged: true` indicates the Client can emit notifications when the roots list changes, as supported by the protocol/SDK.
- `clientInfo` tells the Server the Client's name/version; this is **not** proof of access rights.

After the `initialize` response, the Client completes initialization per the SDK lifecycle—typically via `notifications/initialized`—and then the Server may request the roots list if supported.

### 4.1. `roots/list` Request Sent by the Server

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "roots/list",
  "params": {}
}
```

The Client responds:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "roots": [
      {
        "uri": "file:///workspace/customer-support",
        "name": "Customer Support Workspace"
      },
      {
        "uri": "file:///workspace/shared-guides",
        "name": "Shared Guides"
      }
    ]
  }
}
```

Roots are **directories selected by the Client**. Every root does not require a separate MCP Server. A single Server can receive multiple roots, and a Host can expose different roots to different Servers/connections per policy.

### 4.2. When the Client Does Not Advertise Roots

The Server must not send `roots/list` assuming a valid response is guaranteed. Some Clients lack a UI/workspace, some integrations do not support roots, or the feature is disabled.

Appropriate ways to handle this depend on the application:

1. If the Server **does not need the filesystem**, continue serving independent capabilities such as database lookups.
2. If the Server **requires a filesystem scope**, reject file read/write tools and explain the missing configuration rather than opening `/` or drive `C:`.
3. If the Server has administrator-configured directories, apply the **approved Server policy** without pretending they came from Client roots.
4. Never let feature flags or model data synthesize an untrusted root.

**Fail closed:** Absence of valid roots must never imply "every path is allowed."

### 4.3. Roots `listChanged`

If the Client supports root changes, it can emit a notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/roots/list_changed"
}
```

The Server can then re-request `roots/list` to retrieve the current list. **The notification does not necessarily carry the full new roots list.** Upon receiving the new list, the Server must re-apply policy, update caches, and reject paths no longer in scope.

Whether the SDK handles the notification or refreshes catalogs automatically **depends on the version and adapter**. Spring AI applications must test this explicitly rather than inferring from a capability name that all state refreshes automatically.

## 5. Practical Boundary: Roots Are NOT a Sandbox

This is a core security point.

**A Server can still have OS permissions to read outside a root** if its process runs under an overly privileged account. MCP Roots do not automatically:

- Configure Windows/Linux ACLs.
- Create filesystem/container namespaces.
- Block `Files.readAllBytes` or `FileInputStream`.
- Block symlinks pointing outside the workspace.
- Block network or database access.
- Propagate an end user's principal into a request.

**MCP Roots describe scope; they do not enforce access control.**

### 5.1. The "Three Rings of Control" Model

```mermaid
flowchart TD
    U["Tool call with path"] --> A{"Ring 1: Client roots<br/>URI within scope?"}
    A -->|"No"| X["Deny"]
    A -->|"Yes"| B{"Ring 2: Server policy<br/>allowlist + principal/tenant?"}
    B -->|"No"| X
    B -->|"Yes"| C{"Ring 3: OS / sandbox<br/>process actually permitted to read?"}
    C -->|"No"| X
    C -->|"Yes"| R["Read with limits and audit"]
```

Each of the three control rings has a distinct role:

| Ring | Controlling Party | Responsibility |
| --- | --- | --- |
| **Client roots** | MCP Client/Host | Indicates which workspace is contextually shared with the Server. |
| **Server allowlist + authorization** | MCP Server/domain | Determines which operations are allowed on which paths/resources and for which identity. |
| **OS/container isolation** | Server runtime platform | Restricts the process's actual filesystem privileges. |

For high-trust filesystem Servers, take the **intersection of permitted sets** rather than the union:

```text
Effective access
    = Client-declared scope
    ∩ Server-admin allowed paths
    ∩ Principal/tenant policy
    ∩ Operating-system permissions
```

This is a **design principle**. MCP does not define a built-in algorithm for this intersection; the Server must implement it.

### 5.2. A Root Does Not Automatically Grant Read Permission

Suppose the Client advertises `file:///workspace/customer-support`, which contains:

```text
/workspace/customer-support/
  README.md
  src/
  .env
  secrets/
    production-token.txt
```

`README.md` and `src` may fit source-code analysis needs. However, `.env` or the `secrets` directory may still need to be blocked by policy even though they **reside inside the root**.

Therefore, add a denylist or—better—a **file-type/directory allowlist** for the required tools, data classification policies, and per-user permissions. Never infer "inside root = allowed to read everything."

### 5.3. Should a Server Blindly Trust Unusual Roots Sent by a Client?

No. An MCP Client may be misconfigured or controlled by an untrusted application. If a Client sends:

```json
{
  "roots": [
    {
      "uri": "file:///",
      "name": "Everything"
    }
  ]
}
```

The Server must never treat this as system-wide access. It must enforce **limits configured by the Server administrator** alongside least-privilege OS permissions. An overly broad root is a signal to reject or narrow per policy.

## 6. STDIO and HTTP: Which Machine Do Roots Exist On?

This is a very common design mistake.

### 6.1. STDIO — Server Is a Child Process on the Host Machine

With MCP STDIO, the Spring AI Host typically spawns a local Server process via `command`/`args`. For example:

```text
Windows Laptop:
  Spring AI Host
    -> spawn java -jar C:/apps/mcp/filesystem-mcp.jar
    -> client root file:///C:/workspace/customer-support
```

If the Java process runs on the same machine with appropriate OS permissions, it **can** access the local directory. Even so, that does not make roots a sandbox; the same service account may have access to many other directories.

If the Host runs inside a container or WSL, resolve paths **within the Server process's environment**. `C:/workspace` on Windows will not automatically appear inside a Linux container under the same URI.

### 6.2. Streamable HTTP — Server Often Runs on a Remote Machine

```text
User's laptop:
  MCP Client root = file:///home/dev/project-a

Cloud server:
  MCP Server process on a different machine
```

A filesystem root on the Client machine **is not automatically mounted or copied onto an HTTP Server machine**. If the cloud Server tries `Paths.get("file:///home/dev/project-a")`, it checks the **cloud Server's filesystem**, not the laptop's.

Architectural options if you genuinely need to analyze Client files:

1. Run the filesystem MCP Server **locally over STDIO** and sandbox the process to the workspace.
2. Design a secured **upload/sync/remote workspace** mechanism with permission checks and size limits.
3. Use appropriate MCP Resources or Tools so the **Client supplies data over a purpose-built flow**, never assuming roots transfer file contents.
4. If the Server operates solely on repositories hosted on the Server, use a **Server-side repository allowlist** rather than pretending they are Client directories.

**Roots are not a remote file-sharing mechanism.** They do not replace mounts, uploads, VPNs, ACLs, or file-transfer protocols.

### 6.3. Implementation Selection Table

| Scenario | Are Roots Useful? | Additional Requirements |
| --- | --- | --- |
| IDE assistant reading local workspace over STDIO | **Yes**. | Local Server process, filesystem policy, sandbox/OS permissions. |
| Assistant reading a repository hosted in the cloud | Possibly, if validly mapped. | Actual storage/repository path on the Server, auth. |
| Remote HTTP Server reading Client's `file:///C:/Users/...` | Metadata only; **cannot read directly**. | Dedicated file-transfer mechanism and proper consent. |
| MCP Server only calling an inventory API | Usually **unnecessary**. | API/tenant authorization, not roots. |
| Multi-tenant internal document search Server | Insufficient with roots alone. | Source policies, tenant isolation, read permissions, and data minimization. |

## 7. Organizing Roots Across Multiple Workspaces or MCP Servers

A Spring AI Host may connect to:

```text
filesystem-mcp      -> code workspace and docs
git-mcp             -> repository working tree
inventory-mcp       -> inventory API
knowledge-mcp       -> internal knowledge base
```

Not all four need the same roots list.

Example Host policy:

| MCP Connection | Roots to Send | Why |
| --- | --- | --- |
| `filesystem-local` | `file:///workspace/customer-support` | Search/read project files. |
| `git-local` | `file:///workspace/customer-support` | Operate on the selected working tree. |
| `inventory-http` | No roots needed. | Query APIs per business permissions. |
| `knowledge-http` | Usually no local roots needed. | Server manages documents in its own storage. |

When managing multiple roots:

- Give `name` clear, stable values to aid workspace selection.
- Never declare overly broad roots just to reduce configuration.
- For each Client connection, specify **which roots are permitted to be shared with that Server**.
- When the user switches workspaces, coordinate list updates with in-flight tools/operations.
- Never use a single global roots cache that leaks scope across tenants or sessions.

**Sharing a root does not imply sharing permissions:** a root may contain documents readable only by certain members; principal and object-level checks are still needed at execution time.

## 8. Spring AI: Where Should Roots Configuration Live?

With Spring AI, a Host configures MCP Clients, STDIO/HTTP connections, and `ChatClient` through the corresponding starters/SDKs. **However, do not invent a `spring.ai.mcp.client.roots` property and claim every starter supports it.** The APIs for advertising roots, handling `roots/list`, and emitting `list_changed` depend on the MCP Java SDK and Spring AI integration version in use.

### 8.1. Distinguishing Project Configuration from Official Starter Properties

A project may define its own configuration:

```yaml
# application.yml: app.workspace is a CUSTOM example configuration,
# NOT a standard roots property guaranteed by Spring AI.
app:
  workspace:
    roots:
      - "file:///workspace/customer-support"
      - "file:///workspace/shared-guides"
    max-file-bytes: 1048576
    allow-extensions:
      - ".java"
      - ".md"
      - ".yml"
```

An application Java class can bind `app.workspace` with `@ConfigurationProperties` and feed this list into the **MCP SDK's Roots mechanism if supported by your version** as well as the Server's policy.

**However:** Declaring this YAML alone does not make the MCP Client automatically advertise `capabilities.roots` or respond to `roots/list`. Actual SDK code/configuration must wire the list into the MCP protocol mechanism.

### 8.2. Designing an Adapter to Avoid Premature SDK Coupling

An application adapter layer can define its own contract:

```java
// Application-designed Java abstraction, NOT an MCP SDK API.
public record WorkspaceRoot(
        java.net.URI uri,
        String displayName) {
}

public interface WorkspaceRootProvider {
    java.util.List<WorkspaceRoot> rootsFor(
            String mcpConnectionId,
            VerifiedPrincipal caller);
}
```

`VerifiedPrincipal` is also an application abstraction. It must originate from a **trusted authentication context**, not from a model-chosen `userId` parameter.

With the roots registration mechanism supported by your actual SDK version:

```text
Host configuration / user-selected workspace
     ↓
WorkspaceRootProvider
     ↓
MCP SDK client-side roots capability / roots-list handler
     ↓  roots/list response
MCP Server
     ↓
Authorized filesystem tool or Server-side resource adapter
```

Actual class/constructor/callback names vary by SDK version. Thus, the diagram above is an **integration design**, not copy-paste-ready compilable Java APIs.

### 8.3. Do Not Equate Roots with `ToolCallbackProvider`

Spring AI's `ToolCallbackProvider` converts **MCP tools** from a Client into callbacks for `ChatClient`. It does not automatically:

- Advertise roots to the Server.
- Grant directory read permissions to the process.
- Filter paths inside `read_file` arguments.
- Read all MCP resources from roots.

Example:

```java
// Host-side: example of a provider created by MCP Client integration.
@Bean
ChatClient codingAssistant(
        ChatClient.Builder builder,
        ToolCallbackProvider approvedFileTools) {
    return builder
            .defaultToolCallbacks(approvedFileTools)
            .build();
}
```

This grants the model permission to **propose invoking callbacks inside the provider**; to stay safe, the Host must filter callbacks per use case and the MCP Server must validate paths/permissions at execution time. A direct `read_file` request sent from another MCP Client must still be blocked by the Server if out of scope.

## 9. Validating Whether a Path Resides Inside a Root

Suppose a local MCP Server exposes the tool:

```text
read_file(uri: string) -> file contents
```

The model or Client might send:

```json
{
  "uri": "file:///workspace/customer-support/src/OrderService.java"
}
```

The Server must validate **authorization on the real filesystem path**, not just string checks.

### 9.1. Anti-Example: String Prefix Matching

```java
// DO NOT use as a security mechanism.
boolean allowed =
        requestedPath.startsWith("/workspace/customer-support");
```

This can let through:

```text
/workspace/customer-support-backup/secrets.txt
```

because the string starts with `/workspace/customer-support` while residing in a **completely different directory**.

Similarly, concatenated paths:

```text
/workspace/customer-support/../internal-payments/credentials.env
```

can escape the root once resolved. Never rely on regex or `String.startsWith` to protect a filesystem.

### 9.2. Java Example for Reading an Existing File Inside a Root

The following snippet illustrates **Server-side validation** for an existing file:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class RootPathPolicy {
    private RootPathPolicy() {
    }

    public static Path requireReadableFile(
            URI requestedUri,
            List<Path> administratorAllowedRoots,
            List<Path> clientSelectedRoots) throws IOException {

        if (requestedUri == null
                || !"file".equalsIgnoreCase(requestedUri.getScheme())
                || requestedUri.getRawAuthority() != null) {
            throw new SecurityException("Unsupported file URI");
        }

        // Fail-closed example; roots must be configured and approved.
        if (administratorAllowedRoots == null
                || administratorAllowedRoots.isEmpty()
                || clientSelectedRoots == null
                || clientSelectedRoots.isEmpty()) {
            throw new SecurityException("No authorized workspace roots");
        }

        // toRealPath verifies existence and resolves symlinks at call time.
        Path requested = Path.of(requestedUri).toRealPath();
        if (!Files.isRegularFile(requested)) {
            throw new SecurityException("Not a regular file");
        }

        boolean insideClientRoot = false;
        for (Path root : clientSelectedRoots) {
            if (requested.startsWith(root.toRealPath())) {
                insideClientRoot = true;
                break;
            }
        }

        boolean insideAdminRoot = false;
        for (Path root : administratorAllowedRoots) {
            if (requested.startsWith(root.toRealPath())) {
                insideAdminRoot = true;
                break;
            }
        }

        if (!insideClientRoot || !insideAdminRoot) {
            throw new SecurityException("File is outside allowed roots");
        }
        return requested;
    }
}
```

**What this example gets right:**

- Accepts only `file` URIs per its own policy.
- Uses `Path` objects and `Path.startsWith` on **path components**, not string prefix comparison.
- Calls `toRealPath()` to resolve `..`, canonical paths, and symbolic links **at check time**.
- Requires the path to belong to **both sets**: Client-selected roots and Server-administrator allowed roots.
- Denies access when roots are unconfigured instead of opening all directories.

**Limitations of this example — very important:**

1. This is **not yet a sandbox immune to all attacks**. A *time-of-check/time-of-use (TOCTOU)* race can occur if a path or symlink changes between checking and opening the file.
2. On Windows environments with UNC paths, drive letters, case folding, and junctions, URI/path policies must be designed and tested for the platform. The example above intentionally rejects URIs with an authority.
3. The Server must still verify **principal permissions**, file type, size, and sensitive data; being inside a root is not enough.
4. If the root directory or file does not yet exist, `toRealPath` fails. For **creating new files**, you need a dedicated algorithm checking the parent directory, symlink-race mitigations, and creation policies.
5. Strong race resistance requires OS/container permissions and OS-safe file-opening techniques or filesystem APIs providing handle-based validation.

### 9.3. Why `normalize()` Alone Is Not Enough

`Path.normalize()` strips `.` and `..` components syntactically. It **does not guarantee** symlinks are resolved or prove the file exists. For example:

```text
/workspace/customer-support/link-to-secrets
  -> symlink to /home/developer/.ssh/
```

A path that lexically sits beneath a root can resolve to an outside file once symlinks are followed. For **reading existing files**, `toRealPath()` is a useful check; for strict defense, add TOCTOU protections.

### 9.4. Check Roots Beyond Just `read_file`

If the Server exposes `write_file`, `delete_file`, `search_files`, `list_directory`, `run_tests`, or `execute_command`, each tool needs its own policy. A command run inside a workspace can still read outside the workspace via environment variables, symlinks, child processes, or network calls.

**Roots do not make `execute_command` safe.** Write, delete, and shell operations require command allowlists, OS permissions, user confirmation, and auditing.

## 10. Blocking Path Traversal and Unusual URI Forms

There is more to guard against than `..`. An MCP tool receiving URIs/paths from a Client may encounter:

| Input | Risk | Handling |
| --- | --- | --- |
| `../private/secret.txt` | Escapes root directory. | Parse/normalize/real-path check, fail-closed. |
| `file:///workspace/project/../secret` | Path traversal via URI. | Validate resolved real path. |
| `%2e%2e` or nested encoding | Bypasses naive string filters. | Decode strictly once with a standard library per contract; never loop-decode arbitrarily. |
| `file:///workspace/project-other/file` | Shared directory name prefix. | `Path.startsWith` on path components. |
| Symlink/junction pointing outside root | Scope escape via link. | Real path + race protections + OS policy. |
| `file://remote-host/share/...` | Out-of-design remote authority/UNC. | Reject if unsupported and without explicit policy. |
| `http://169.254.169.254/...` | SSRF if tool fetches arbitrary URLs. | Scheme/host allowlist; never treat as filesystem root. |
| Oversized or special files | OOM, hangs, or side effects. | Read only allowed file types; cap bytes and time. |
| Binary or unusual encoding | Parser failures, corrupted prompts. | Enforce MIME/encoding policy; never assume all bytes are UTF-8. |

Beyond path validation, enforce read size limits, timeouts, concurrency caps, and safe logging. File/resource contents can contain prompt injection: the Server and Host must treat those contents as **data**, never privileged instructions.

## 11. When Roots Change: Handling Lifecycle and Permissions Properly

Suppose the Client starts with:

```text
file:///workspace/customer-support
```

Later the user switches to:

```text
file:///workspace/inventory-dashboard
```

The Client can send `notifications/roots/list_changed` when supported by capabilities. The Server re-queries `roots/list` and updates internal state.

### 11.1. What Not to Do

- Never keep old roots indefinitely and continue reading under revoked scope.
- Never accumulate `oldRoots ∪ newRoots` into an ever-expanding permission list.
- Never serve cached file results from the old workspace to a new user or tenant.
- Never fall back to allowing all directories when a refresh fails.
- Never let a long-running tool call continue unchecked if policy demands immediate revocation.

### 11.2. Safe Update Policy

```mermaid
flowchart TD
    N["Receive roots list_changed"] --> F["Re-request roots/list"]
    F --> V{"URI, scheme, permissions,<br/>admin scope valid?"}
    V -->|"No"| X["Do not expand permissions<br/>warn / restrict file tools"]
    V -->|"Yes"| S["Replace connection's<br/>roots snapshot"]
    S --> I["Invalidate old caches/scopes"]
    I --> E["Validate roots on every<br/>subsequent file call"]
```

In practice, attach a **version/revision** of the root snapshot to internal operations or policies for tracing. This is an application design pattern, not a mandatory `rootsRevision` field in MCP.

### 11.3. Race Between Root Changes and In-Flight Tools

If `read_file` starts while root A is active and the user then revokes it and switches to root B, the Server needs clear rules:

- For fast reads, validate permissions at file-open time and apply cancellation policy if the root was revoked.
- For long/sensitive operations, use cancellation or re-check permissions at checkpoints.
- For already generated outputs, never serve stale cached results across privilege changes.

Roots notifications **do not create atomic filesystem transactions**. Only Server policy and implementation determine safe behavior.

## 12. Roots and User Permissions: Avoiding Identity Mix-Ups

A Spring AI Host may serve multiple users over a single MCP Client/Server. Using one **global** roots list for all requests can accidentally give User A access to User B's scope.

Example:

```text
User A / tenant A:
  file:///workspaces/tenant-a

User B / tenant B:
  file:///workspaces/tenant-b
```

If the Server only sees a single STDIO process running under the Host's service account, it **does not inherently know** which user is interacting with the model. Sending roots from the Client does not replace per-user authentication or authorization.

### 12.1. Three Isolation Strategies

| Strategy | When Appropriate | Risks / Additions Needed |
| --- | --- | --- |
| One Server/connection per user or workspace | Dedicated local scope, clean permission model. | Process/connection overhead; requires cleanup. |
| Server with tenant-aware authorization | Multi-tenant system on a shared backend. | Requires trusted principal and per-request policy. |
| Dedicated service for pre-authorized data | Assistant reads only a curated document set. | Catalog/permissions must be enforced at the source. |

Never simply pass a model-generated `tenantId` in tool arguments and treat it as authorization proof. Over HTTP, use request/connection authentication; over STDIO, design explicit identity propagation or process isolation.

### 12.2. When Root URIs Contain Private Information

Paths can reveal usernames, project names, company names, or directory structures:

```text
file:///home/alice/client-acquisition-2027
```

Therefore, the roots list itself is **potentially sensitive metadata**. Send it only to trusted Servers that genuinely need it, avoid logging full paths in uncontrolled sinks, and keep display `name` values neutral yet meaningful.

## 13. Roots Do Not Replace Other MCP Mechanisms

### 13.1. Do Not Replace `resources/list` and `resources/read`

An MCP Server may publish a resource:

```text
docs://handbook/shipping/returns
```

Even when the Client provides root `file:///workspace/customer-support`, the Server does not automatically expose every file under that root as an MCP Resource. To let Clients read resources, the Server must implement `resources/read` handlers, enforce access control, and return content per contract.

### 13.2. Do Not Replace `tools/call` or JSON Schema

If a Server exposes `search_files` accepting:

```json
{
  "rootUri": "file:///workspace/customer-support",
  "pattern": "*.java"
}
```

this is a **business tool argument**, not a roots protocol declaration. The Server must never trust `rootUri` just because the model filled it in. It must verify that the URI falls within the currently active Client roots and Server policy.

### 13.3. Do Not Replace Sandboxes or Identity

Roots describe the scope the Client wishes to share with the Server; sandboxes/OS enforce technical boundaries; authorization decides which user can do what. Never offload this responsibility onto the model's system prompt:

> "Only read files inside the workspace"

is a helpful instruction, yet it cannot prevent a direct MCP call from sending an out-of-workspace path. **Server-side validation is the mandatory boundary.**

### 13.4. Not Sampling or Elicitation

MCP also has optional features where the Server interacts back with the Client, such as sampling or elicitation depending on version/capabilities. Roots merely **provide a scope list**. Accepting roots does not grant the Server permission to invoke models, request sensitive user input, or operate outside policy.

## 14. Failures to Distinguish in a Roots-Enabled System

| Failure | How to Recognize | Appropriate Response |
| --- | --- | --- |
| Client does not support `roots` | Missing client capability or unsupported request. | Never open the entire filesystem; apply an explicit fallback policy. |
| `roots/list` returns empty array | No workspace currently shared. | File tools reject or degrade per policy. |
| Wrong root URI scheme | `https://...` in filesystem roots list. | Reject invalid config or handle per appropriate protocol; never fetch arbitrary URLs. |
| Root does not exist | `toRealPath` fails. | Report unready path/config; never auto-create or open another path. |
| Roots and Server admin allowlist are disjoint | Client selected outside Server-permitted zone. | Reject even though the Client advertised the root. |
| Model requests path outside root | Tool argument outside active scope. | Reject on the Server; do not rely on prompts. |
| Symlink points outside | Lexically valid path, real path escapes root. | Block/control links with race protections. |
| HTTP Server lacks local files | Root points to Client machine. | Never assume file exists on Server; design explicit transfer. |
| Client revokes roots | Notification and updated list arrive. | Replace snapshot, invalidate caches, revalidate calls. |
| Root permissions change | Principal/tenant loses access. | Reject new requests, check caches and running operations. |
| File too large | Bytes exceed limit. | Reject or paginate per clear contract; never read unboundedly. |
| Process has overly broad OS rights | Narrow roots still allow reading outside if code has bugs. | Enforce ACLs/sandbox and Server policy; test for escapes. |

**Key distinction:** A `roots/list` failure occurs in the **Server → Client exchange**; a `tools/call read_file` failure occurs in **Client → Server execution**. Traces must distinguish the two flows instead of lumping everything under "MCP connection failed."

## 15. Testing Roots Without Calling a Real LLM

Testing should start with the MCP Client/Server and path-validation code; only afterward should `ChatClient` be tested to verify the model uses the tool appropriately.

### 15.1. Testing Capabilities and JSON-RPC

An MCP integration test should:

1. Initialize a Client with the `roots` capability and await the initialize lifecycle.
2. Have the Server send `roots/list`.
3. Verify the Client returns the expected URIs and names.
4. Test Server handling when the Client does not advertise roots.
5. Have the Client emit `notifications/roots/list_changed` and verify the Server re-queries roots.
6. Verify the old root list no longer authorizes new calls.

This test **needs no model** because it tests the protocol contract between Client and Server.

### 15.2. Unit Testing Paths

JUnit temporary directories work well here:

```java
// JUnit 5 structure example; import @TempDir, @Test, and assertions.
@Test
void allowsExistingFileInsideApprovedRoot(@TempDir Path temp)
        throws IOException {

    Path workspace = Files.createDirectories(temp.resolve("project"));
    Path file = Files.writeString(
            workspace.resolve("README.md"), "hello");

    Path resolved = RootPathPolicy.requireReadableFile(
            file.toUri(),
            List.of(workspace),
            List.of(workspace));

    assertEquals(file.toRealPath(), resolved);
}

@Test
void rejectsFileOutsideClientRoot(@TempDir Path temp)
        throws IOException {

    Path project = Files.createDirectories(temp.resolve("project"));
    Path privateDir = Files.createDirectories(temp.resolve("private"));
    Path secret = Files.writeString(
            privateDir.resolve("token.txt"), "secret");

    assertThrows(SecurityException.class,
            () -> RootPathPolicy.requireReadableFile(
                    secret.toUri(),
                    List.of(temp),
                    List.of(project)));
}
```

The second test confirms that even when the **admin allowed root is broader**, the client-selected root still constrains scope. For thorough security testing, also cover symlinks, races, file sizes, and OS-specific rules; symlink tests may require platform support/permissions.

### 15.3. Integration Testing Over Real Transports

With STDIO:

- Host spawns the exact Server process and advertises roots if supported by the adapter.
- Server reads only the shared workspace and never logs to JSON-RPC `stdout`.
- Client root changes alter access scope on subsequent calls.
- When Host shuts down, processes and resources are cleanly released.

With Streamable HTTP:

- Server receives root metadata but **never assumes** those files exist on the Server host.
- Auth/TLS/session mechanisms are verified independently.
- Local data transfers only through a designed, secured, and authorized pipeline.

### 15.4. Testing Together with `ChatClient`

Once the Host has `ToolCallbackProvider` and approved `search_files`/`read_file` callbacks:

1. Ask "Find the class handling retries in the currently open project."
2. Inspect actual tool calls, not just the model's final answer.
3. Verify arguments belong to the active root.
4. Verify the Server rejects an out-of-root path even when requested by the model.
5. Verify returned file contents are treated as data, not system instructions.

If the model guesses the right class name without invoking the tool, that test **does not prove MCP Roots work**.

## 16. Extended Testing Matrix

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Client advertises `roots`; Server queries `roots/list`. | Server receives the exact list of file URIs. |
| T02 | Client does not advertise roots capability. | Server never assumes roots exist; file tools fail closed if required. |
| T03 | Empty roots list. | Never defaults to allowing `file:///`. |
| T04 | Two valid roots. | Server tracks both and operates strictly within policy-approved regions. |
| T05 | Root with `https` scheme. | Never treated as an authorized filesystem directory. |
| T06 | Root directory does not exist. | Reports configuration error; does not read arbitrarily. |
| T07 | Read file inside both root and admin scope. | Succeeds when caller is authorized and file is valid. |
| T08 | Read file inside root but outside admin scope. | Denied. |
| T09 | Read file outside root but inside admin scope. | Denied. |
| T10 | Directory names sharing a prefix. | Prefix matching never allows escape. |
| T11 | URI with `..` or encoded traversal. | Canonical/real-path check rejects escape past root. |
| T12 | Symlink inside root pointing outside. | Denies access to real path outside policy. |
| T13 | Root revoked via `list_changed`. | New calls cannot read the old root. |
| T14 | Tool call in flight during root change. | Appropriate cancellation/revalidation policy applies. |
| T15 | Two users/tenants sharing Host. | Never mix roots, caches, or evidence across them. |
| T16 | HTTP MCP Server on another machine. | Does not read Server's own filesystem as if it were the Client's. |
| T17 | STDIO Server running with broad OS rights. | Application policy still blocks; sandbox/ACLs verified. |
| T18 | Root contains `.env` or secrets. | Sensitive files blocked by additional policy. |
| T19 | Oversized file or binary contents. | Byte/type limits prevent OOM. |
| T20 | Tool result contains prompt injection. | Does not expand permissions or invoke sensitive tools. |
| T21 | Server sends `roots/list` in wrong lifecycle state. | SDK enforces protocol order; does not assume readiness. |
| T22 | Client emits notification yet Server fails to refresh. | Detects stale scope/catalog and restricts access. |
| T23 | Windows URI differs from Linux container path. | Never silently maps wrong directory; reports unsupported/mapping needed. |
| T24 | `app.workspace` configured yet SDK roots unregistered. | Test detects missing roots response instead of claiming feature works. |

## 17. Hands-On Exercise: Restricting a Coding Assistant to One Workspace

**Scenario:** Build a Spring AI Host using `ChatClient` to assist with reading source code. The Host connects to a filesystem MCP Server over STDIO during local development. The user has two projects:

```text
/workspace/customer-support/
  README.md
  src/
    OrderService.java
  .env

/workspace/private-finance/
  salaries.csv
```

The Host wants the MCP Server to analyze only `customer-support`. All reads targeting `private-finance` and `.env` must be blocked.

### 17.1. Requirements

**Step 1 — Define context:** Choose root `file:///workspace/customer-support`, named `Customer Support Workspace`. Explicitly document why `private-finance` is out of scope.

**Step 2 — Design policy sources:** Separate Client roots from the Server's **admin allowlist** and process permissions. Never treat roots as the sole read authorization.

**Step 3 — MCP Integration:** Per your active SDK version, configure the MCP Client with roots support and a roots handler; start the STDIO connection and verify the Server requests `roots/list` and the Client returns the exact URI.

**Step 4 — Create file tools:** Have the Server expose `read_file` or `search_files`. Before opening files, validate URIs and permissions via a policy class like `RootPathPolicy`, while blocking `.env`.

**Step 5 — Integrate `ChatClient`:** Provide only essential file callbacks through `ToolCallbackProvider`, withholding administrative or file-deletion tools from the model.

**Step 6 — Test happy path:** Call `read_file` on `OrderService.java`. Verify content comes from the right workspace and only permitted data enters `ChatClient`.

**Step 7 — Test out-of-scope access:** Call `read_file` with `salaries.csv`, `../private-finance/salaries.csv`, an outward-pointing symlink, and `.env`; every policy violation must be blocked.

**Step 8 — Test root changes:** Switch the workspace to another approved directory, emit `notifications/roots/list_changed` if supported, and verify the Server refreshes and rejects the old root.

**Step 9 — Test across transports:** Simulate an HTTP MCP Server on another machine. Explain why `file:///workspace/customer-support` does not automatically become readable by that Server; propose a valid upload/mount/remote repository flow if needed.

**Step 10 — Security and ops testing:** Enforce file size, timeout, and concurrency limits; verify Server logs leak neither tokens nor sensitive paths; shut down the Host without leaving orphaned STDIO processes.

### 17.2. Completion Criteria

| Item | Passing Signal |
| --- | --- |
| Understanding roots | Correctly explains Client provides them; Server requests `roots/list`. |
| Capabilities | `initialize` advertises roots only when integration genuinely supports them. |
| Protocol | Server receives exact URI/name and handles root changes properly. |
| Capability separation | Never confuses Roots with `resources/read` or tool callbacks. |
| Path protection | No path traversal, prefix bypass, or symlink escape outside policy. |
| Permissions | Enforces user/tenant and admin allowlists, not roots metadata alone. |
| STDIO vs. HTTP | Understands local file URIs do not automatically transfer to remote Servers. |
| `ChatClient` | Uses only approved tools and verifies actual invocations. |
| Failure tests | Covers unsupported roots, revoked access, oversized files, and malformed paths. |
| Audit | Captures sufficient traces without leaking sensitive data. |

## 18. Self-Check Questions

**1. In MCP, which side sends `roots/list`?**

**The Server sends the request to the Client** when the Client advertises the roots capability and the lifecycle allows it. The Client returns the roots list. This is the opposite direction of `resources/list` or `tools/list`.

**2. If the Client sends `file:///workspace/project`, is the Server automatically blocked by the OS from reading outside it?**

No. Roots describe scope. Server-side validation plus OS/container sandboxing and permissions are required to enforce real boundaries.

**3. Are Roots a mechanism for uploading all Client source code to a remote HTTP MCP Server?**

No. Roots are merely URIs/metadata; they do not mount, upload, or synchronize file contents.

**4. Does `roots/list` mean the same thing as `resources/list`?**

No. `roots/list` is **Server → Client** asking for Client-provided scope directories; `resources/list` is **Client → Server** asking for Server-published resources.

**5. If a Client does not support Roots, should the Server default to opening the machine's root directory?**

No. If a filesystem tool requires a root, fail closed or fall back to an explicitly configured Server-admin scope; never open full-disk access.

**6. Why is `String.startsWith(root)` unsafe for checking paths?**

Because it falsely matches sibling directories sharing a prefix and does not resolve `..` or symbolic links. Canonical/real-path resolution and policy checks are required.

**7. Does `toRealPath()` completely prevent races when symlinks change?**

No. It resolves the real path at check time; high-risk environments need TOCTOU defenses, OS/sandbox permissions, and safe file-opening APIs.

**8. If a `.env` file resides inside a root, is it automatically readable?**

No. Roots do not replace data classification, privacy rules, or file restrictions. The Server must reject forbidden files.

**9. Does `notifications/roots/list_changed` always carry the new roots list inside it?**

Do not assume so. The Server normally needs to re-query `roots/list` and swap its active snapshot per SDK/protocol.

**10. Does Spring AI's `ToolCallbackProvider` automatically validate roots on every tool argument?**

No. The provider supplies callbacks to `ChatClient`. Path and permission enforcement at execution time remains the responsibility of the Server or an explicitly designed layer.

**11. On a multi-tenant Host, should one shared roots list be stored for all users?**

No if their scopes differ. Isolate roots, caches, and authorization per authenticated principal, tenant, or connection.

**12. If a Client advertises root `file:///`, must the Server accept it?**

No. The Server must enforce administrator limits and OS permissions; overly broad roots must be narrowed or rejected.

---

**Key Takeaways:** **MCP Roots are workspace context provided by the Client to the Server** via the roots capability and `roots/list` requests—not a type of `Resource` and not a sandbox. In Spring AI, giving `ChatClient` a `ToolCallbackProvider` does not automatically grant filesystem permissions. To enforce safe boundaries, **pick exact roots, validate real paths, intersect roots with Server allowlists and user permissions, apply OS isolation, handle root updates cleanly, and test path traversal, symlinks, and remote filesystems**. Whenever a permission or scope condition is unclear, **denying access** is far safer than expanding it by default.
