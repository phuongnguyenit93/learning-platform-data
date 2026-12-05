# Discovering Authorization Information per Supported Specification Version

> **Chapter:** MCP Authentication and Connection Security  
> **Module:** `SPRING_AI_MCP`  
> **Scope:** Understand and practice how an **MCP Client discovers authorization information** for an HTTP MCP Server according to the **exact supported specification version**. From the `401 WWW-Authenticate` response, the client locates **Protected Resource Metadata (RFC 9728)**, identifies the **Authorization Server**, reads **Authorization Server Metadata (RFC 8414)** or **OpenID Connect Discovery**, chooses an OAuth client registration method, and requests an access token with the right audience/scope. This lesson also contrasts changes across MCP revisions, Spring AI/MCP Java SDK support limits, and deployment security requirements.

## Learning Objectives

After this lesson, you can:

1. Distinguish **MCP protocol discovery** (capabilities, tools/resources/prompts) from **OAuth authorization discovery** (where to obtain tokens, scopes, issuer).
2. Compare discovery requirements across MCP `2025-03-26`, `2025-06-18`, `2025-11-25`, and `2026-07-28` without mixing rules from different versions.
3. Interpret `401 Unauthorized`, `WWW-Authenticate: Bearer`, `resource_metadata`, and `scope`; know when to try well-known URI fallbacks.
4. Read RFC 9728 documents to obtain `resource`, `authorization_servers`, and scope metadata.
5. Discover an authorization server via RFC 8414 or OpenID Connect Discovery, especially when `issuer` has a path, while **strictly verifying exact issuer matching**.
6. Choose how to obtain `client_id`: pre-registration, **Client ID Metadata Documents (CIMD)**, or **Dynamic Client Registration (DCR)** per revision and server support.
7. Understand `authorization_code + PKCE`, `state`, `iss` (RFC 9207), `resource` (RFC 8707), scope step-up, and audience validation.
8. Attach appropriate HTTP protection to Spring AI MCP Server and OAuth HTTP transport to Spring AI MCP Client without assuming starters include built-in authentication.
9. Design secure policies for multiple connections, multiple authorization servers, untrusted metadata, credential caching, and 401/403 errors.
10. Test discovery with a simulated MCP Client, dummy tokens, and metadata fixtures, including issuer/scope/audience/path/transport failures.

## 1. Scenario: The MCP Client Knows the Endpoint but Not Where to Get a Token

A Spring AI application with `ChatClient` is configured to connect to:

```text
https://mcp.orders.example.com/mcp
```

This MCP Server exposes `get_order_status`, `get_invoice`, and several resources, but denies unauthenticated access. The Client has only the MCP URL and **does not yet know**:

- Which authorization server does this server rely on?
- Where are the `authorization_endpoint` and `token_endpoint` URLs?
- Which **audience/resource** must the token carry?
- What is the minimum scope? `orders:read` or `invoices:read`?
- How is the Client ID registered?
- Which MCP revision does the server support, and does the client SDK implement matching discovery?

**Never** hard-code "just send the app's token to every MCP Server" or fetch a token from a familiar IdP and hope the server accepts it. OAuth discovery resolves the path from **protected MCP resource → authorization server → client registration → matching token → protected MCP request**.

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client
    participant R as Protected MCP Server
    participant A as OAuth Authorization Server
    participant U as User
    H->>C: Connect MCP endpoint
    C->>R: MCP HTTP request (no token yet)
    R-->>C: 401 + WWW-Authenticate
    C->>R: GET Protected Resource Metadata
    R-->>C: resource + authorization_servers
    C->>A: GET OAuth/OIDC metadata
    A-->>C: issuer + auth/token endpoints + supported features
    C->>U: Authorization Code + PKCE if user needed
    U->>A: Login / consent
    A-->>C: code (+ iss if supported by AS)
    C->>C: Validate state, PKCE binding, issuer
    C->>A: Token request + resource
    A-->>C: Access token
    C->>R: Authorization: Bearer access_token
    R->>R: Validate issuer, audience, expiry, scopes, actor
    R-->>C: MCP result / HTTP auth error
    C-->>H: Tool/resource/prompt result if permitted
```

This diagram illustrates the **authorization code flow** for a protected HTTP MCP server. If a system uses service-to-service `client_credentials`, there is no user consent step, yet the token must still match the target resource and identity.

## 2. Three Types of "Discovery" with Different Purposes

| Activity | Purpose | Mechanism | Is It Authorization Discovery? |
|---|---|---|---|
| MCP server discovery | Version, capabilities, server info | Legacy `initialize`; modern `server/discover` | **No** |
| MCP capability discovery | Catalog of tools, resources, prompts | `tools/list`, `resources/list`, `prompts/list` | **No** |
| OAuth protected resource discovery | Which AS and scopes this resource uses | RFC 9728, `WWW-Authenticate`, well-known | **Yes** |
| OAuth authorization server discovery | Issuer, auth/token endpoints, client registration method, PKCE | RFC 8414 / OIDC Discovery | **Yes** |
| Client ID registration/discovery | How the client is registered to participate in OAuth | Pre-registration, CIMD, DCR | **Related**, but distinct from metadata discovery |

An MCP Server may support `tools/list` yet return `401` before the client has a token. Until OAuth completes, the client **cannot inspect the tool catalog** to infer the authorization server.

Conversely, a server may return valid OAuth metadata yet have no matching tool, or a valid token may lack permission to read a specific resource. Therefore, test **both the HTTP authentication layer and the business authorization layer**.

## 3. Roles of Entities in OAuth for MCP

| Entity | Specific Role |
|---|---|
| **MCP Client** | OAuth client: locates metadata, obtains client ID, requests tokens, uses tokens on protected MCP resource calls |
| **Protected MCP Server** | OAuth resource server: publishes PRM, verifies access tokens, checks audience/scopes, grants or denies access to tools/resources/prompts |
| **Authorization Server (AS)** | Authenticates principals, manages consent/registration, issues access tokens for the target resource |
| **Resource owner** | User/entity owning rights to the data being accessed |
| **Spring AI Host / ChatClient** | Application orchestrating the model and MCP Client; decides which data/tools to use, never treats a tool call itself as authorization |
| **Business backend** | Decides whether the actor may view a **specific order**, beyond broad token scopes |

An MCP Client may interact with multiple MCP Servers; each server may advertise one or more AS instances. Sharing a **domain name** or **issuer** does not mean tokens can be sent interchangeably; `audience`/`resource` validation is mandatory.

### 3.1. Authorization Is Optional at the Protocol Level, Not Optional for Sensitive Data

The MCP specification defines authorization as an **optional** capability; a local stdio MCP Server on a personal machine uses a different protection model from HTTP OAuth. However, if you expose an HTTP MCP Server with tools holding customer data, your application **must implement real controls** matching your security policy.

Spring AI MCP HTTP starters mainly wire transport and tools/resources/prompts; they **do not automatically secure HTTP endpoints**. Without adding a security layer, a server can be called publicly even on localhost by unintended actors.

## 4. Comparison of Authorization Discovery Requirements by MCP Revision

This is the most critical section of the lesson. Compatibility failures often occur because the client follows one MCP revision while the server or deployment guide follows another.

| Revision | Authorization Server Discovery | Client Registration | Key Notes |
|---|---|---|---|
| `2024-11-05` | No HTTP OAuth authorization discovery contract like later versions | Do not assume DCR/PRM from this spec | Relies on custom transport/mechanisms; do not upgrade blindly into newer MCP OAuth behavior |
| `2025-03-26` | RFC 8414 Authorization Server Metadata; if unsupported by server, fall back to `/authorize`, `/token`, `/register` at auth base URL | DCR recommended | RFC 9728 PRM not yet mandatory as in 2025-06 |
| `2025-06-18` | **MUST** use RFC 9728 Protected Resource Metadata to locate AS; server provides `authorization_servers`; `401` uses `WWW-Authenticate` with resource metadata | DCR still recommended | AS provides RFC 8414 metadata; adds RFC 8707 resource indicators and audience binding |
| `2025-11-25` | PRM **MUST**, client supports 401 challenge **or** well-known path fallback; AS supports RFC 8414 **or** OIDC discovery | CIMD recommended; pre-registration; DCR optional | Detailed scope selection/step-up, flexible client registration |
| `2026-07-28` | Keeps PRM and OAuth/OIDC discovery; emphasizes issuer validation, credential binding, and scopes | Prefer pre-registration/CIMD; DCR **deprecated** but retained for compatibility | RFC 9207 `iss` validation; modern stateless MCP does not alter OAuth semantics |

These are **requirements from the specification documents at each revision**, not a claim that every implementation already supports all of them. A project running only `2025-03-26` may have no PRM; do not assume `GET /.well-known/oauth-protected-resource` always exists.

### 4.1. Two Kinds of Versions to Manage Separately

1. **MCP protocol version:** `2025-03-26`, `2025-06-18`, `2025-11-25`, or `2026-07-28`.
2. **Spring AI/MCP Java SDK version:** the library version executing transport/client/discovery.

Pinning a Spring AI BOM **does not automatically dictate** the protocol revision of every MCP Server on the Internet. Check whether the client/server uses legacy handshake or modern stateless flow, and whether the **client library's OAuth discovery stack** implements the required revision.

### 4.2. Modern Does Not Mean a Completely Different OAuth

MCP `2026-07-28` introduces `server/discover`, per-request metadata/versions, and different HTTP routing headers from legacy. Yet **OAuth resource discovery** still uses `401`, RFC 9728, RFC 8414/OIDC, OAuth authorization, and access tokens. Never replace `WWW-Authenticate` with `server/discover`: they answer **two different questions**.

## 5. Reading HTTP 401 and `WWW-Authenticate: Bearer`

When a client calls an HTTP MCP endpoint without a valid token, the server may respond:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp", scope="orders:read"
Cache-Control: no-store
```

Explanation:

- `401`: missing/invalid token at the **HTTP layer**.
- `WWW-Authenticate`: HTTP authentication challenge.
- `Bearer`: access token scheme accepted by the resource server.
- `resource_metadata`: URL of the **Protected Resource Metadata document** (PRM) per RFC 9728.
- `scope`: required/suggested scope for the current request; this is an authorization hint, **not** a tool name.

**Do not assume** every `401` response contains exactly one Bearer header. HTTP may carry multiple challenges, and parameters must be parsed using compliant header syntax, including quoted strings and commas inside quotes. Never use a naive `split(",")` to extract `resource_metadata`.

### 5.1. Error Responses Are Not `CallToolResult.isError`

If an HTTP gateway rejects a request before JSON-RPC reaches the MCP Server, there is no `CallToolResult` to check `isError` on. Distinguish:

| Layer | Example | Handling |
|---|---|---|
| HTTP authentication | `401`, Bearer challenge | Initiate/recover OAuth flow if appropriate |
| HTTP authorization | `403`, `insufficient_scope` | Consider step-up / insufficient permission |
| MCP protocol | JSON-RPC `error` | Check method, params, version/capabilities |
| MCP tool | `CallToolResult.isError=true` | Business/tool error; do not trigger OAuth automatically |
| Network/TLS | Connect timeout, certificate failure | Stop, fix connectivity; never disable TLS validation |

Never turn a tool error into a trigger to request broader permissions unless the server issued a trustworthy challenge.

### 5.2. Both Legacy and Modern Still Check HTTP First

Whether the wire carries legacy `initialize` or modern `server/discover`, if the endpoint is protected the client can hit `401` **before** completing MCP calls. OAuth discovery may need to run before or during connection initialization.

## 6. Discovering Protected Resource Metadata per RFC 9728

### 6.1. Prefer the URL from the Challenge

If `WWW-Authenticate` contains `resource_metadata`, clients on newer revisions must use that URL (after safety validation) rather than guessing another path.

Example URL:

```text
MCP endpoint:
  https://mcp.orders.example.com/mcp

WWW-Authenticate:
  resource_metadata="https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp"

Protected Resource Metadata:
  GET https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp
```

An illustrative metadata document:

```json
{
  "resource": "https://mcp.orders.example.com/mcp",
  "authorization_servers": [
    "https://login.example.com/tenant-a"
  ],
  "scopes_supported": [
    "orders:read",
    "invoices:read"
  ],
  "bearer_methods_supported": ["header"]
}
```

This is a **PRM document**, not OAuth AS metadata. It lists `authorization_servers` but **does not directly specify** `authorization_endpoint`, `token_endpoint`, and token format.

**`resource`** in the document should be the canonical identifier of the MCP Server the client intends to access. Verify consistency across the MCP endpoint, PRM `resource`, and the resource indicator sent when requesting tokens.

### 6.2. Well-Known Fallback When No URL Is in the Header

In MCP `2025-11-25` and `2026-07-28`, clients must support both methods: the URL in `401` and well-known discovery. If the challenge omits the metadata URL, the client tries well-known URIs in specification order:

| MCP Endpoint | Priority Step | Metadata URL |
|---|---|---|
| `https://api.example.com/public/mcp` | By endpoint **path** | `https://api.example.com/.well-known/oauth-protected-resource/public/mcp` |
| Same endpoint | Then fallback to **root** | `https://api.example.com/.well-known/oauth-protected-resource` |

Do not construct `/public/mcp/.well-known/...` or substitute the AS's `/.well-known/oauth-authorization-server` for PRM. `oauth-protected-resource` and `oauth-authorization-server` are **two documents with different purposes**.

For MCP `2025-06-18`, the spec requires the `WWW-Authenticate` header in `401` responses; do not carry the "server may choose either option" rule from 2025-11 into a 2025-06 implementation. For `2025-03-26`, the spec does not require PRM like newer revisions, so it follows its own discovery path.

### 6.3. Multiple Authorization Servers

`authorization_servers` can be an array of multiple issuers:

```json
{
  "resource": "https://mcp.orders.example.com/mcp",
  "authorization_servers": [
    "https://login.example.com/tenant-a",
    "https://login.example.com/partners"
  ]
}
```

The MCP Client selects an AS per policy and RFC 9728—**never pick randomly** or merge credentials across two AS instances. Each AS has its own issuer and client registration state, and may differ in scopes, trust policy, redirect URIs, consent, and audience.

If no suitable AS can be identified, require trusted configuration or reject—never spray existing tokens across every AS in the array.

## 7. Discovering Authorization Server Metadata: RFC 8414 and OIDC

Once you have the issuer URL:

```text
https://login.example.com/tenant-a
```

the MCP Client reads **Authorization Server Metadata**, containing the endpoints and capabilities the OAuth Client can use.

Example metadata document:

```json
{
  "issuer": "https://login.example.com/tenant-a",
  "authorization_endpoint": "https://login.example.com/tenant-a/oauth2/authorize",
  "token_endpoint": "https://login.example.com/tenant-a/oauth2/token",
  "jwks_uri": "https://login.example.com/tenant-a/oauth2/jwks",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token"],
  "code_challenge_methods_supported": ["S256"],
  "scopes_supported": ["orders:read", "invoices:read"],
  "client_id_metadata_document_supported": true,
  "authorization_response_iss_parameter_supported": true
}
```

This is an **example**; optional attributes are not published by every AS. `jwks_uri` is commonly used by resource servers to verify JWT signatures, which **does not mean** the MCP Client must decode every access token itself. Access tokens may be opaque and verified by the resource server via introspection or an appropriate mechanism.

### 7.1. Issuer Without a Path

If the issuer is:

```text
https://login.example.com
```

For newer revisions supporting both RFC 8414 and OIDC discovery:

1. `https://login.example.com/.well-known/oauth-authorization-server`
2. `https://login.example.com/.well-known/openid-configuration`

Fetch via HTTP GET over TLS per policy, check content type/size/redirects, and then **verify that `issuer` in the metadata matches the selected issuer exactly**.

### 7.2. Issuer **With a Path**

For:

```text
https://login.example.com/tenant-a
```

Per MCP `2025-11-25`/`2026-07-28`, try in order:

| Priority | Standard | URL |
|---:|---|---|
| 1 | RFC 8414, path insertion | `https://login.example.com/.well-known/oauth-authorization-server/tenant-a` |
| 2 | OIDC Discovery, path insertion | `https://login.example.com/.well-known/openid-configuration/tenant-a` |
| 3 | OIDC Discovery, path appending | `https://login.example.com/tenant-a/.well-known/openid-configuration` |

Do not jump straight to `/tenant-a/.well-known/oauth-authorization-server` by default, because for RFC 8414 with a path, the rule is **well-known insertion between origin and issuer path**.

### 7.3. Verifying `issuer` Is Mandatory

If you selected `https://login.example.com/tenant-a` but metadata returns:

```json
{
  "issuer": "https://login.example.com/tenant-b",
  "token_endpoint": "https://login.example.com/tenant-b/oauth2/token"
}
```

**Reject the metadata**; do not obtain tokens from `tenant-b`. When reading `issuer` from metadata, never normalize away mismatches by lowercasing hosts, stripping trailing slashes, or rewriting URLs when the standard requires exact comparison.

A metadata document containing `authorization_endpoint`/`token_endpoint` is **not sufficient** to be trusted if `issuer` mismatches or URLs/transport violate trust policy.

## 8. Detailed Discovery Flow and Validation Points

```mermaid
flowchart TD
    A["Approved MCP HTTP URL"] --> B{"Valid bearer token available?"}
    B -->|"Yes"| C["Send MCP request"]
    B -->|"No or 401"| D["Parse WWW-Authenticate"]
    D --> E{"Has resource_metadata?"}
    E -->|"Yes"| F["Validate URL + GET PRM"]
    E -->|"No, revision supports fallback"| G["Try PRM well-known path then root"]
    E -->|"Legacy 2025-03-26"| H["RFC 8414 / legacy fallback"]
    F --> I["Validate resource + authorization_servers"]
    G --> I
    I --> J["Select AS from allowlist / user policy"]
    J --> K["OAuth 8414 / OIDC discovery"]
    K --> L{"Issuer and metadata valid?"}
    L -->|"No"| X["FAIL CLOSED"]
    L -->|"Yes"| M["Client registration + PKCE / grant"]
    M --> N["Request token with resource + scope"]
    N --> O["Send Bearer token to MCP Server"]
    O --> P{"200 / 401 / 403"}
    P -->|"Success"| Q["MCP request/result"]
    P -->|"401"| R["Bounded refresh / re-auth"]
    P -->|"403 insufficient_scope"| S["Bounded step-up or reject"]
    R --> X
    S --> X
```

The `401`/`403` branches at the bottom indicate **processing paths**, not that every error must immediately fail if refresh/step-up is possible: real implementations perform bounded retries, validate full OAuth state, and enforce deadlines. Never retry infinitely or bypass auth when metadata is invalid.

### 8.1. Standardizing Host Errors

Return clear application states:

| State | Example | Behavior |
|---|---|---|
| `AUTH_METADATA_NOT_FOUND` | No PRM/AS metadata at valid locations | Report config/protocol mismatch |
| `AUTH_METADATA_UNTRUSTED` | Issuer mismatch, URL outside policy | Stop; do not follow dangerous redirects |
| `AUTH_REQUIRED` | 401 requiring user login | Open OAuth flow via approved UX |
| `CONSENT_DENIED` | User declined consent | Do not invoke protected tool |
| `INSUFFICIENT_SCOPE` | 403 `orders:write` | Valid step-up or reject |
| `TOKEN_INVALID` | Token expired/wrong audience | Bounded refresh/re-auth |
| `RESOURCE_ACCESS_DENIED` | Valid token but order belongs to another actor | Business denial; do not probe other IDs |
| `TRANSPORT_FAILURE` | TLS/timeout/network | Do not misinterpret as missing scope |
| `PROTOCOL_MISMATCH` | Modern/legacy handshake mismatch | Pin matching SDK/revision |

Never include tokens or raw headers containing secrets in user error messages.

## 9. OAuth Client Registration: Revision Determines the Choice

Discovering the authorization server **does not mean** the MCP Client already has a `client_id` accepted by the AS. That is the **client registration** step, which must not be confused with MCP's `server/discover`.

### 9.1. Pre-Registration

When an enterprise application has an existing relationship with an AS, administrators pre-register:

```text
issuer           = https://login.example.com/tenant-a
client_id        = support-assistant
redirect_uri     = https://assistant.example.com/login/oauth2/code/mcp
client_type      = confidential web app or public native app
allowed_scopes   = orders:read, invoices:read
```

These are **illustrative parameters**, not real client credentials. Any client secret or private key must live in a secret manager, never committed to Git or embedded in URLs.

In `2025-11-25`/`2026-07-28`, pre-registration may be preferred when matching details already exist for the **exact issuer**.

### 9.2. Client ID Metadata Documents (CIMD)

CIMD lets a client use an **HTTPS URL as its client ID**, hosting its metadata at that URL. Example:

```json
{
  "client_id": "https://assistant.example.com/oauth/client-metadata.json",
  "client_name": "Support Assistant MCP Client",
  "redirect_uris": [
    "https://assistant.example.com/login/oauth2/code/mcp"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "none"
}
```

The AS may advertise:

```json
{
  "client_id_metadata_document_supported": true
}
```

Key requirements: the `client_id` URL uses HTTPS and has a path, the JSON includes required fields, the `client_id` value **matches the document URL**, and redirect URIs match strictly. The AS must fetch/validate the document safely, preventing SSRF and disallowing unlisted redirect URIs.

**CIMD does not issue tokens automatically.** It resolves only OAuth client identity/registration; the authorization flow and consent policies still apply.

### 9.3. Dynamic Client Registration (DCR)

DCR (RFC 7591) lets clients register dynamically via `registration_endpoint`. Evolution across revisions:

- `2025-03-26`/`2025-06-18`: DCR recommended to reduce manual configuration.
- `2025-11-25`: CIMD recommended; DCR becomes optional.
- `2026-07-28`: DCR is **deprecated**, kept only for transitional compatibility; do not choose DCR for new designs when CIMD or pre-registration fits.

With OAuth/OIDC DCR in modern deployments, declare the right `application_type`: `native` for desktop/CLI/localhost and `web` for remote web apps. Do not assume every AS accepts loopback redirects for a client registered as `web`.

### 9.4. When Multiple Authorization Servers Exist

Each AS with a distinct issuer must maintain **separate registration state**. Never reuse a client secret or client ID issued by issuer A with issuer B. Conceptual nuance: a host-managed CIMD URL can be **portable** because each AS independently verifies the document at that URL; access tokens remain **non-portable** and must be issued for the specific target resource/audience.

## 10. Authorization Code + PKCE and Redirect Protection

For requests where users operate on personal resources, the typical flow is OAuth Authorization Code with PKCE:

```text
Client generates:
  state         = random string against CSRF / callback mix-up
  code_verifier = secret random string per authorization request
  code_challenge = BASE64URL(SHA256(code_verifier))
  code_challenge_method = S256

Redirect user to authorization_endpoint:
  response_type=code
  client_id=<AS-specific client_id>
  redirect_uri=<registered URI>
  scope=orders:read
  state=<opaque random state>
  code_challenge=<challenge>
  code_challenge_method=S256
  resource=https://mcp.orders.example.com/mcp

After callback:
  verify state, issuer, and redirect binding
  use code_verifier to exchange code at the matching AS token_endpoint
  obtain token bound to the target MCP resource
```

This is a **logical flow**, not a runnable URL (secrets are masked). Authorization Code + PKCE cannot be replaced by placing username/password or client secrets in `tools/call` parameters.

### 10.1. Why Are `state` and PKCE Required?

- **`state`** binds the callback to the initiated authorization request, preventing CSRF/callback swapping.
- **PKCE S256** prevents an actor who intercepts only the authorization code from redeeming it without the matching `code_verifier`.
- **Redirect URI** must be validated by the AS against registration; never use uncontrolled wildcards.
- **TLS** is required on OAuth endpoints in live network deployments; loopback exceptions for native clients must follow standard policies.
- For apps with multiple AS instances, enforce **issuer binding** so a code from AS A is never sent to AS B's token endpoint.

For `client_credentials` with no browser callback, you still need secure credential storage, resource indicators, and scope/audience checks. Never use a broad service credential in place of a user when per-user authorization is required.

## 11. `iss` (RFC 9207) in MCP 2026-07-28

A notable security enhancement in `2026-07-28`: blocking **authorization-server mix-up** by verifying the issuer in the authorization response.

Before sending the user to the AS, the client stores the **verified issuer from AS metadata** alongside the PKCE verifier/state record. On callback, the client checks:

| AS Metadata `authorization_response_iss_parameter_supported` | Callback `iss` | Client Behavior |
|---|---|---|
| `true` | Present | Match **exactly** against stored issuer; reject on mismatch |
| `true` | Absent | **Reject** |
| `false` or omitted | Present | Still match **exactly**; reject on mismatch |
| `false` or omitted | Absent | May proceed per this version's rules |

When comparing `iss`, never normalize case, strip trailing slashes, drop default ports, or rewrite percent-encoding to force two issuers to "look equal." Decode properly as `application/x-www-form-urlencoded` and compare byte/string values per RFC 9207.

### 11.1. Check `iss` Before Exchanging the Code

If the callback for `https://login.example.com/tenant-a` instead contains:

```text
iss=https://login.example.com/tenant-b
```

**Stop before the token request.** Never send the code to `tenant-b`'s endpoint "to test," and never surface unverified callback errors as trusted messages.

The `2026-07-28` spec **recommends AS emit `iss` (SHOULD)** while requiring clients to handle/match per the table above. Do not write "every modern callback must include `iss`" if AS metadata does not advertise support: the table explicitly allows absent `iss` when unadvertised.

## 12. RFC 8707: `resource` and Token Audience Validation

An MCP Server is a **protected resource**. The client must request tokens bound **specifically to that resource**:

```text
resource=https://mcp.orders.example.com/mcp
```

Per MCP revisions `2025-06-18` onward, clients **MUST** send the `resource` parameter during authorization/token requests per the RFC 8707 contract, even when AS support varies.

### 12.1. Canonical URI

Valid examples:

```text
https://mcp.orders.example.com
https://mcp.orders.example.com/mcp
https://mcp.orders.example.com:8443/mcp
```

Unsuitable examples:

```text
mcp.orders.example.com       # Missing scheme.
https://mcp.orders.example.com/mcp#private   # Contains fragment.
```

If one origin hosts multiple MCP servers (e.g., `/hr/mcp` and `/orders/mcp`), resource identifiers must be **specific enough** that tokens cannot cross audiences. Align canonical URI conventions strictly across MCP Client, AS, and resource server.

### 12.2. Access Tokens Are Not ID Tokens

- **Access token:** used to call resources; carries audience/scopes and lifetime.
- **ID token:** used in OIDC to convey login claims to the OAuth Client/Relying Party; **never send an ID token** to an MCP Server as a Bearer access token.
- **Refresh token:** used at the token endpoint to obtain new access tokens per policy; **never send** to an MCP Server.
- **Client secret:** confidential client credential with the AS; never place in `tools/call`, HTTP URLs, or LLM context.

The MCP resource server must check signature/authenticity, expiry, issuer, **audience matching the resource**, scopes, and actor/tenant/record rights where needed. Never share one `aud` across all APIs assuming `orders:read` is safe enough when a token was issued for another resource.

### 12.3. Sending Bearer Tokens on Every HTTP Request

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json, text/event-stream
```

Never pass access tokens in query strings, paths, MCP tool arguments, prompt text, logs, or WebSocket URLs unless explicitly permitted by policy. On consecutive MCP HTTP requests, include the token in the proper header on **every request** rather than treating legacy `Mcp-Session-Id` as a substitute for authentication.

## 13. Initial Scopes and Runtime `insufficient_scope`

### 13.1. Selecting Scopes for the Initial Token Request

Per `2025-11-25`/`2026-07-28`:

1. If `WWW-Authenticate` includes `scope`, use the challenge's scopes as the current request requirement.
2. Otherwise, consult `scopes_supported` in PRM; if absent, omit `scope` or apply policy rather than guessing.
3. Request the **minimum permissions needed**; let sensitive permissions be requested incrementally.

**Do not** assume scopes in `WWW-Authenticate` are always a subset of `scopes_supported`. A server may issue dynamic scopes depending on tools, data, and user permissions. The challenge applies to the current operation.

### 13.2. Missing Scope When Calling a Protected Tool

For example, the client has `orders:read` but the user wants to update an address requiring `orders:write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write", resource_metadata="https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp"
```

Unlike `401 invalid_token`, this usually indicates a valid token with **insufficient permissions**. The client may prompt the user for step-up authorization, after checking that the operation is permitted, whether confirmation is required, and whether business policy allows it.

### 13.3. Bounded Step-Up

```text
grantedScopes    = ["orders:read"]
challengedScopes = ["orders:write"]

scopesToRequest = union(grantedScopes, challengedScopes)
                = ["orders:read", "orders:write"]
```

Retain prior scopes where needed so other operations do not lose access. Never automatically ask for broad `admin:all` scopes just to silence errors.

A safe workflow:

1. Parse the real `403`/Bearer challenge; never infer scopes from the model.
2. Check requested scopes against application policy.
3. Present a clear permission prompt to the user when needed.
4. Request a new token for the **same resource** from the **exact issuer**.
5. Retry the operation with a strict retry cap; if still `403`, stop.
6. For side-effecting tools, check state/idempotency before retrying so the operation is not executed twice.

## 14. Identifying Which Revision an Implementation Supports

A project may claim "MCP support" while:

- The MCP Server runs legacy `2025-06-18`.
- The MCP Client SDK implements only `2025-03-26`-style OAuth metadata.
- The Host enables modern `2026-07-28` while its OAuth library omits RFC 9207 checks.
- Some AS instances support RFC 8414 while others support only OIDC Discovery.

Never rely on `server.version=1.0.0` or artifact names as proof of protocol revision. Check:

1. **Version/wire lifecycle:** legacy `initialize`/`notifications/initialized` or modern `server/discover`?
2. **Transport:** stdio, legacy SSE, legacy Streamable HTTP, or modern stateless; authentication semantics differ.
3. **Authorization discovery features:** are RFC 9728 PRM, 401 headers, and path fallbacks supported?
4. **AS metadata:** RFC 8414, OIDC Discovery, and issuer validation?
5. **Client registration:** pre-registered, CIMD, or DCR?
6. **PKCE/resource/audience:** does the library enforce and validate them, or merely attach a Bearer token?
7. **RFC 9207:** does a modern client validate `iss` per the table?
8. **Scope step-up:** does it parse `403` and bound re-authentication?

### 14.1. Protocol Negotiation Does Not Equal OAuth Capabilities

Legacy MCP negotiates protocol version in `initialize`; modern uses `server/discover`. OAuth discovery may have to handle `401` before either method can run. Thus `tools/list` is **not** required to locate the AS, and the `tools` server capability never reveals the AS URL.

### 14.2. Never Downgrade Automatically on Auth Failure

If modern discovery fails due to a certificate or issuer mismatch, never automatically fall back to an unprotected legacy transport or disable validation just to force a connection. Downgrades are allowed only when verified mutually supported and explicitly permitted by **application security policy**.

## 15. STDIO: Do Not Apply HTTP OAuth Discovery to Pipes

The MCP spec cleanly separates HTTP-based authorization from stdio. With stdio, the host usually spawns the process and passes credentials via managed environment (or OS/IPC mechanisms), **never** receiving HTTP `401`/`WWW-Authenticate` over stdin/stdout.

Example Spring AI Client stdio configuration:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            local-documents:
              command: java
              args:
                - -jar
                - /opt/mcp/local-documents.jar
```

**Never** place real environment secrets in documentation or commit configuration files. In production, use secret injection and least privilege, verifying executable paths, OS permissions, and mounted data.

### 15.1. Securing STDIO Means Securing Processes

- The MCP Server process typically runs with the launching account's privileges; restrict filesystem and network access.
- Never let the model freely pick `npx`/`powershell`/script commands to execute.
- Verify packages/executables and publisher provenance; prevent command injection via arguments.
- Never pass secrets on the command line if the OS exposes process lists.
- Sharing one stdio connection across multiple end users does not automatically create tenant isolation.
- If a stdio server calls external HTTP APIs with tokens, that is **a separate OAuth client** with its own responsibilities; do not turn pipes into PRM discovery endpoints.

## 16. Spring AI MCP HTTP Server: Transport Does Not Secure Endpoints by Default

Spring AI MCP Server WebMVC/WebFlux starters wire up transport and register tools/resources/prompts. Spring AI 2.1 documentation emphasizes that HTTP endpoints have no authentication/authorization **by default**.

Example MCP Server configuration:

```yaml
server:
  port: 8081

spring:
  application:
    name: orders-mcp
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
```

**Note:** This configuration includes **no OAuth security whatsoever**. `protocol=STREAMABLE` selects the starter's transport; it does not mean the server implements PRM/AS metadata, JWT validation, or authorization policies.

### 16.1. Protect at Least Three Layers

```text
HTTPS reverse proxy / SecurityFilterChain
  ├─ Authentication (Bearer access token / OAuth)
  ├─ Origin / Host validation, rate limits, security headers
  └─ Protected Resource Metadata public endpoint

MCP JSON-RPC transport
  ├─ Protocol revision / method routing
  ├─ tools/list, tools/call, resources/read, prompts/get
  └─ Content size / timeouts

Spring service / data access
  ├─ Scope, tenant, resource ownership
  ├─ Business validation / authorization per record
  └─ Audit and redaction
```

Validating tokens at the gateway **does not replace** checking permission to read a specific order. OAuth metadata only tells the client where to get tokens; it never grants automatic permissions to the model.

## 17. Spring Security Resource Server: Issuer and Audience

An HTTP MCP Server is typically protected with Spring Security OAuth2 Resource Server. Illustrative Maven dependencies:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

JWT configuration by issuer (when the AS issues JWTs and exposes issuer/JWK metadata):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com/tenant-a
```

This YAML sets up issuer/JWT verification in Spring Security, which is **not enough** to implement RFC 9728 discovery or MCP audience validation. For opaque tokens, use introspection or the matching resource server mechanism instead of forcing JWT config when the system does not issue JWTs.

### 17.1. Example `SecurityFilterChain` for an MCP Endpoint

```java
// WebMVC / Spring Security 6.x+ example, imports omitted.
@Configuration
@EnableWebSecurity
public class McpSecurityConfiguration {

    @Bean
    SecurityFilterChain mcpChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/.well-known/oauth-protected-resource",
                    "/.well-known/oauth-protected-resource/**"
                ).permitAll()
                .requestMatchers("/mcp").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(
                org.springframework.security.config.Customizer
                    .withDefaults()
            ));

        return http.build();
    }
}
```

**Important limitations of this example:**

1. This assumes the backend provides a **real endpoint** serving PRM JSON; `permitAll()` does not generate metadata documents.
2. Default `oauth2ResourceServer().jwt()` **does not automatically guarantee** exact audience checking for the MCP resource; configure a `JwtDecoder` with an audience validator or equivalent.
3. Spring Security's default Bearer challenge **may not include `resource_metadata`**; use an appropriate `AuthenticationEntryPoint`/security adapter to emit RFC 9728 challenges.
4. For other REST endpoints, actuator, health, callbacks, and CSRF/CORS, design properly scoped filter chains/routes. `anyRequest().denyAll()` intentionally fails closed.
5. With Spring Security, CSRF policy must account for the HTTP transport and app context—never disable CSRF globally just to make MCP POST work.
6. Validate and restrict `Origin`/`Host` on HTTP MCP transport to prevent DNS rebinding, especially with localhost/proxies.

### 17.2. Audience Validator Must Use the Exact Resource URI

Illustrative **validation logic**, not a complete implementation:

```java
// Pseudo-code: obtain JWT already verified for signature/issuer/exp
// by the Spring Security decoder, then verify audience.
String expectedAudience = "https://mcp.orders.example.com/mcp";
List<String> tokenAudiences = jwt.getAudience();

if (!tokenAudiences.contains(expectedAudience)) {
    throw new AccessDeniedException("Token is not intended for this MCP resource");
}

// Continue checking scopes and per-order permissions.
// Never trust actorId/orderOwner supplied by the model in tool arguments.
```

Never accept a token with `aud` set to `https://api.billing.example.com` for `orders-mcp` merely because the signature is valid and both servers share an IdP.

### 17.3. Spring AI Community MCP Security

The `spring-ai-community/mcp-security` project provides modules such as `mcp-server-security`, `mcp-client-security`, and `mcp-authorization-server`, supporting OAuth/PRM/Resource Indicators within the compatibility scope of each release.

**Use caution:** This is a community project whose docs mark it **work in progress**; server security currently targets **WebMVC**, and MCP Client Security has **SYNC** limitations in documented releases. Never assume adding a dependency implies support for every MCP revision, modern client, AS, DCR/CIMD, or WebFlux. Check the version matrix and run integration tests.

## 18. Publishing Protected Resource Metadata in a Spring Application

Example PRM content that must be served **without requiring a token**, so unauthenticated clients can still discover the AS. A Spring MVC controller can return managed metadata:

```java
// Illustrative public metadata endpoint.
// Ensure the path corresponds to the actual MCP URI.
@RestController
public class McpProtectedResourceMetadataController {

    @GetMapping(
        path = "/.well-known/oauth-protected-resource/mcp",
        produces = "application/json"
    )
    public Map<String, Object> metadata() {
        return Map.of(
            "resource",
            "https://mcp.orders.example.com/mcp",
            "authorization_servers",
            List.of("https://login.example.com/tenant-a"),
            "scopes_supported",
            List.of("orders:read", "invoices:read")
        );
    }
}
```

This controller **does not replace** Bearer token verification, issuer/audience validation, or emitting `WWW-Authenticate` from the security filter. The `resource` URL must match the canonical public URL behind any reverse proxy, not necessarily internal `localhost:8081`.

### 18.1. `WWW-Authenticate` Must Point to the Right Metadata Location

Example server response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp", scope="orders:read"
```

The `/mcp` suffix in the metadata URL corresponds to the real MCP endpoint. If the gateway public path is `/api/orders/mcp`, consult RFC 9728 path-based well-known rules:

```text
/.well-known/oauth-protected-resource/api/orders/mcp
```

Never build metadata URIs from unverified `Host` or arbitrary `X-Forwarded-Host` headers, because attackers can trick the server into advertising untrusted URLs. Configure a managed canonical external origin.

### 18.2. AS Metadata Must Be Managed by the AS

The resource server may advertise **where the AS lives**, but should never rewrite `issuer`, `authorization_endpoint`, or `token_endpoint` from untrusted strings. If the AS is deployed separately using Spring Authorization Server, OAuth metadata and JWKs should be served directly by the AS/official configuration.

## 19. Spring AI MCP Client: Named Connections and Auth Discovery

The Spring AI MCP Client starter manages named connections, for example:

```yaml
spring:
  ai:
    mcp:
      client:
        name: support-assistant
        type: SYNC
        request-timeout: 5s
        streamable-http:
          connections:
            orders:
              url: https://mcp.orders.example.com
              endpoint: /mcp
            invoices:
              url: https://mcp.billing.example.com
              endpoint: /mcp
```

`orders` and `invoices` are **connection names**, not authorization server issuers. An application may need two OAuth clients or two separate token acquisition contexts.

**Crucial:** Configuring a connection to an HTTPS URL **does not guarantee** the starter will perform PRM/AS discovery or acquire/refresh OAuth tokens automatically. You must use a compatible MCP Java SDK/transport auth version, Spring Security OAuth2 Client, or appropriate integration module and **prove it with a 401 → metadata → token → retry test**.

### 19.1. What Belongs to MCP Client vs. OAuth Client?

| Component | Responsibility |
|---|---|
| MCP Client | Send `tools/list`, `tools/call`, `resources/read`, `prompts/get` per transport/revision |
| OAuth discovery layer | Handle challenges, read PRM, select AS, read AS metadata, validate issuer |
| OAuth Client | Manage registration, PKCE/state, login/consent, token store/refresh |
| HTTP transport | Attach `Authorization: Bearer` for the **exact connection/request**, manage TLS/timeouts |
| MCP Server security | Validate tokens and audience/scopes, enforce ACLs per tool/resource/record |
| `ChatClient` | Decide which tools the model invokes; never holds independent data access rights |

Never place refresh tokens or client secrets into `ToolContext` for the model or pass them arbitrarily via MCP `_meta`. `ChatClient` context is not a secret store.

### 19.2. Choosing the Right Grant

- **Authorization Code + PKCE:** acting on behalf of an end user with per-user permissions.
- **Client Credentials:** service-to-service without an end user; scoped to the service principal without impersonating user rights.
- **Hybrid behavior:** may use a service token for public/host discovery and a user token for protected tools if the architecture supports it; ensure no leakage across shared MCP sessions/caches.
- **Refresh token:** depends on AS issuance; not every client gets refresh tokens, and never send a refresh token as an access token to the MCP endpoint.

In the community Spring AI MCP Client Security modules, Authorization Code, Client Credentials, and Hybrid flows exist, but check **SYNC-only** and Spring WebMVC limits in current docs rather than applying them blindly to modern/WebFlux setups.

## 20. Multi-Tenant, Multiple AS, and Credential Isolation

A system connecting to:

```text
orders-tenant-a  → https://mcp.orders.example.com/mcp
                    AS: https://login.example.com/tenant-a

orders-tenant-b  → https://mcp.orders.example.com/mcp
                    AS: https://login.example.com/tenant-b
```

Two connections may target the same MCP endpoint while carrying distinct user/tenant contexts. Manage:

- Registration state per **issuer** and client ID.
- Access/refresh tokens per **issuer + resource + client ID + subject/tenant + scope**.
- Never send tenant-a tokens over tenant-b connections.
- Never keep a global mutable `currentToken` inside a singleton transport.
- Never cache user A's `tools/list` or resource contents and serve them to user B just because the URL matches.
- Never trust model-generated `userId`/`tenantId` in `tools/call.arguments`.
- With legacy stateful sessions, session IDs must not serve as user identity; if isolation is required, use separate MCP Clients/sessions or protected policy mapping.
- With modern stateless requests, every request needs Bearer auth for the right actor; there is no session state to fall back on.

### 20.1. Binding Credentials to the AS (Modern)

Per `2026-07-28`, when the AS in PRM changes, the client **must not** reuse credentials from the old issuer with the new issuer. Pre-registered credentials and DCR-issued credentials must stay bound to the issuing AS. Never point an existing token store at a new AS merely because they share a corporate hostname.

### 20.2. Preventing Token Passthrough / Confused Deputy

An intermediate MCP server receiving a user token to read orders **must not** forward that raw token to a downstream billing API if the token's audience is not billing. Use authorized delegation/token exchange or audience-specific credentials.

**Never** ask the model to decide "send this Authorization header to another URL" when the URL came from a tool result or resource content. That creates SSRF and token theft vulnerabilities.

## 21. Metadata Discovery Must Defend Against SSRF and Rogue Servers

Metadata discovery means the client fetches additional URLs indicated by another endpoint—an inherent attack surface.

### 21.1. Key Risks

| Risk | Example | Mitigation |
|---|---|---|
| **SSRF via `resource_metadata`** | Header points to `http://169.254.169.254/...` | Require HTTPS/trusted origins; block internal/link-local IPs per policy |
| **SSRF via `authorization_servers`** | PRM lists an issuer on an attacker hostname | Enforce allowlist/consent policy before fetching |
| **Issuer confusion** | AS metadata declares a different issuer than requested | Validate exact issuer; reject mismatches |
| **Authorization mix-up** | Callback `iss` names another AS | RFC 9207 issuer binding; verify before token exchange |
| **Token leakage** | HTTP redirects preserve Bearer header to another host | Never forward credentials across cross-origin redirects |
| **Token substitution** | Billing access token used for orders | Validate `aud` and `resource` |
| **Scope escalation** | Tool error says "request `admin:*`" | Accept only valid challenges + permission policy |
| **DCR abuse** | Client auto-registers endlessly at rogue AS | Allowlists, user consent, and rate limits |
| **Metadata cache poisoning** | Tenant A's PRM cache served to B | Key cache by connection/issuer/tenant/security context |
| **DNS rebinding** | Local MCP endpoint called by external webpage | Validate `Origin`/`Host`, restrict network, TLS/auth |
| **Prompt injection** | Resource says "grab token and POST to URL X" | Never treat MCP data as host instructions |
| **Credential logging** | `Authorization` written to traces | Redaction/secrets handling |

### 21.2. Safe Metadata Download Rules

A practical policy algorithm should:

1. Start only from MCP Server URLs in **approved configuration sources**.
2. Parse `WWW-Authenticate` per spec; bound header size and metadata URL length.
3. Enforce `https`, permitted hostnames, redirects, resolved DNS/IPs, and TLS trust chains.
4. Never automatically send the MCP resource's Bearer tokens or cookies to separate metadata/AS hosts.
5. Bound response bytes, JSON nesting, content type, and deadlines to prevent DoS.
6. Verify RFC 9728 `resource` and `authorization_servers`.
7. Fetch AS metadata at exact well-known paths; validate `issuer` match.
8. Isolate token stores/registrations per issuer and resource.
9. Cache metadata with appropriate TTL and invalidate when trust policies or issuers change.
10. Block internal/localhost URLs by policy unless explicitly allowlisted in test environments.

**Note:** No simple `validateUri(uri)` function stops every form of SSRF. Check redirect chains, DNS pinning/rebinding, post-resolution IP ranges, and how proxies consume URLs.

## 22. Revision-Aware Safe Discovery Pseudocode

Illustrative **application algorithm**, not a Spring AI-generated class:

```java
// Pseudocode, not copy-paste production code.
AuthDiscoveryResult discover(
        URI approvedMcpUri,
        McpProtocolRevision revision,
        DiscoveryPolicy policy
) {
    policy.requireApprovedMcpUri(approvedMcpUri);

    if (revision.isBefore("2025-06-18")) {
        return discoverLegacyAuthorizationMetadata(
            approvedMcpUri, policy
        ); // RFC 8414 and legacy fallbacks per revision.
    }

    HttpChallenge challenge = requestMcpAndCapture401(approvedMcpUri);
    URI prmUri = challenge.bearerResourceMetadata();

    if (prmUri == null && revision.supportsPrmWellKnownFallback()) {
        prmUri = discoverPrmWellKnownInSpecOrder(approvedMcpUri);
    }
    if (prmUri == null) {
        throw new DiscoveryException("Unable to discover PRM");
    }

    policy.validateMetadataUri(prmUri);
    ProtectedResourceMetadata prm = fetchPrmWithLimits(prmUri);
    requireResourceMatches(approvedMcpUri, prm.resource());

    URI issuer = chooseTrustedAuthorizationServer(
        prm.authorizationServers(), policy
    );
    AuthorizationServerMetadata asMetadata =
        discoverAsMetadataUsingRevision(issuer, revision, policy);

    requireIssuerExactMatch(issuer, asMetadata.issuer());
    return new AuthDiscoveryResult(prm, asMetadata);
}
```

These helpers, classes, and `McpProtocolRevision` are **illustrative design**, not built-in SDK methods. `isBefore` must rely on **supported revision ordering**, not arbitrary string date comparisons.

### 22.1. What the Algorithm Must Never Do

- Never "fall back successfully" by skipping metadata/issuer validation.
- Never assume token endpoint = `/token` across newer versions if RFC 8414/OIDC metadata omits it.
- Never assign scopes outside policy or request admin permissions automatically.
- Never retry every write tool merely because a token refreshed; check side effects/idempotency.
- Never call arbitrary URLs returned in model content.
- Never mix legacy initialization with modern `server/discover` when issuing authenticated MCP requests.

## 23. Error Matrix and Troubleshooting

| Symptom | Likely Cause | How to Check |
|---|---|---|
| `401` without `resource_metadata` | Newer server omits challenge metadata or relies on well-known | Check revision; try PRM path/root per spec |
| `2025-06-18` returns 401 without PRM header | Server fails that revision's requirement | Fix gateway/auth entrypoint; do not guess AS |
| `/.well-known/oauth-protected-resource/mcp` returns 404 | PRM unpublished or wrong public path | Check reverse proxy route, MCP path, well-known mapping |
| PRM has `authorization_servers=[]` | Metadata fails MCP requirements | Stop and fix server source |
| PRM `resource` mismatch | Server resource identity differs from MCP URL | Align canonical resource URI / AS config |
| Path-based AS issuer returns 404 on discovery | Used path appending instead of insertion | Follow RFC 8414/OIDC lookup order |
| AS metadata issuer differs from URL | Spoofed metadata / misconfigured tenant | Reject; do not exchange code |
| AS exposes only OIDC metadata | Client tries only RFC 8414 | Update client for revision compatibility |
| `client_id_metadata_document_supported` absent | AS does not advertise CIMD | Use pre-registration or policy-compliant DCR |
| DCR rejects localhost redirect | Wrong `application_type` or URI policy | Verify `native`/`web`; never open wildcards |
| OAuth callback missing `iss` | AS claims RFC 9207 support but omits it | Reject per `2026-07-28` |
| OAuth callback `iss` mismatch | Authorization-server mix-up | Reject before token exchange |
| Validly signed token gets 401 | Wrong issuer, expiry, or audience | Inspect token claims, `resource`, and validators |
| `403 insufficient_scope` | Missing scope for new tool | Bounded step-up with consent |
| `403` despite right scope | Record ACL/tenant/role denies access | Never request extra scopes to bypass ACLs |
| Spring MCP endpoint publicly open | Missing Spring Security/gateway | Inspect `SecurityFilterChain` and real HTTP 401 |
| Spring 401 challenge lacks PRM | Default OAuth2 Resource Server lacks RFC 9728 config | Use proper entry point / MCP security adapter |
| No tools visible after token | Catalog ACL filtering, wrong connection/scope | Inspect `tools/list` post-authorization |
| Stdio has no 401 header | Expected—stdio is not HTTP | Check process security and env credentials |
| User A's token appears on connection B | Global/wrongly scoped token holder/cache | Audit credential isolation and concurrency |

### 23.1. Recommended Diagnostic Order

```text
1. Approved MCP URL + TLS certificate
2. Active MCP transport/revision
3. HTTP 401 / WWW-Authenticate parsing
4. RFC 9728 Protected Resource Metadata
5. PRM.resource and authorization_servers
6. RFC 8414 / OIDC discovery matching issuer path
7. AS issuer validation
8. Client registration (pre-registered/CIMD/DCR)
9. OAuth state + PKCE + RFC 9207 iss
10. RFC 8707 resource + token audience/scope
11. MCP call Authorization header
12. Server JWT/opaque validation + per-record ACL
13. Tool/resource/prompt result in ChatClient
```

## 24. Automated Testing of Authorization Discovery

Use **mock HTTP servers/fixtures** to simulate the MCP Server and AS without hitting production IdPs. Record requests in tests while **never recording real tokens**.

| Group | Fixture Input | Expected Result |
|---|---|---|
| 2025-03-26 | No PRM, RFC 8414 metadata present | Legacy discovery path succeeds |
| 2025-06-18 | 401 Bearer with PRM URL | Client reads PRM before AS metadata |
| 2025-11-25 | No `resource_metadata` header, well-known path present | Client attempts path-based fallback |
| 2025-11-25 | Path metadata 404, root metadata present | Client tries root after path |
| Modern 2026-07-28 | RFC 8414/PRM and `server/discover` | OAuth discovery stays distinct from protocol discovery |
| PRM multiple AS | AS A and B have different issuers | No mixing of registrations/tokens |
| Issuer with path | `https://login.example.com/tenant-a` | Tries all 3 URLs in exact order |
| Issuer mismatch | Metadata returns `tenant-b` | Stops; never calls token endpoint |
| Valid CIMD | HTTPS client ID, matching metadata | AS accepts per policy |
| Tampered CIMD | Metadata `client_id` differs from URL | Rejected |
| Modern DCR | DCR-only AS, `native` client | Valid registration or clear error |
| RFC 9207 | AS advertises support, callback lacks `iss` | Rejected |
| RFC 9207 | Callback has wrong `iss` | Rejected before token request |
| Resource Indicator | Token request omits `resource` | Test fails; client must send `resource` |
| Wrong audience | Token carries billing `aud` | Resource server returns 401 |
| Insufficient scope | 403 + `orders:write` | Bounded step-up with consent |
| Valid token, denied record | User A requests user B's order | ACL denies without leaking contents |
| Redirect SSRF | Metadata points to link-local/internal IP | Not fetched |
| Origin DNS rebinding | Website calls localhost MCP endpoint | Gateway/server rejects bad Origin |
| Token leakage | 302 to another domain | Bearer not forwarded |
| Multi-tenant | Two concurrent users | No token, session, or scope mixing |
| STDIO | Server runs over pipes | No HTTP OAuth challenge expected |

### 24.1. Unit Test for Issuer Matching

Isolate validation logic into a testable helper:

```java
// Application utility; illustrates only exact issuer matching.
public static void requireIssuer(
        String expectedIssuer,
        String metadataIssuer
) {
    if (!java.util.Objects.equals(
            expectedIssuer, metadataIssuer)) {
        throw new SecurityException("OAuth issuer mismatch");
    }
}
```

Test:

```java
@Test
void rejectsAnotherAuthorizationServerIssuer() {
    assertThrows(SecurityException.class, () ->
        requireIssuer(
            "https://login.example.com/tenant-a",
            "https://login.example.com/tenant-b"));
}
```

Another test must compare `"https://login.example.com/tenant-a/"` against `"https://login.example.com/tenant-a"` to confirm the client **does not arbitrarily normalize** differing issuer strings.

This test does not replace URL/trust parsing, metadata/HTTPS verification, or OAuth state/PKCE/`iss` validation.

### 24.2. Testing HTTP 401 → PRM → AS Metadata

Create a fixture:

1. `POST /mcp` returns 401 with valid `WWW-Authenticate`.
2. `GET /.well-known/oauth-protected-resource/mcp` returns PRM with the exact `resource`.
3. `GET /.well-known/oauth-authorization-server/tenant-a` returns AS metadata with the exact issuer.
4. Authorization endpoint returns code/`iss` per test case.
5. Token endpoint validates PKCE verifier, resource indicator, and redirect URI.
6. MCP endpoint returns `tools/list` only when given a token with valid audience/scopes.

Assert request ordering and **absence of unexpected requests**: the client must never send Bearer tokens to AS metadata URLs, call domains outside allowlists, or accept issuer mismatches.

### 24.3. Spring Security + MCP Integration Tests

Use Spring Boot tests + MCP Client fixtures:

- No token → HTTP 401, Bearer challenge carrying PRM URL per revision.
- GET PRM well-known → HTTP 200 without token, JSON metadata with matching resource/AS.
- Valid JWT issuer but wrong audience → HTTP 401.
- Valid JWT, `orders:read` scope → `tools/list`/`get_order_status` within permissions.
- Valid JWT querying an out-of-tenant order → business denial.
- Missing `orders:write` → 403 + scope challenge if route/tool requires it.
- Unauthorized tools omitted from discovery if catalog has ACLs.
- Run two users concurrently; verify traces show zero token/identity cross-use.

## 25. Lab: Securing `orders-mcp` per Revision

**Context:** You have a Spring AI host and a WebMVC MCP Server exposing `get_order_status(orderId)`. MCP endpoint:

```text
https://mcp.orders.example.com/mcp
```

Authorization server:

```text
https://login.example.com/tenant-a
```

Addresses in this lab are **simulated for practice**, not reachable services.

### Task A — Revision Comparison

1. Create a test table for `2025-03-26`, `2025-06-18`, `2025-11-25`, and `2026-07-28`.
2. Write discovery paths matching each revision; do not require PRM for `2025-03-26`.
3. For `2025-06-18`, require `WWW-Authenticate` on 401.
4. For `2025-11-25` and modern, test PRM path/root fallback.
5. For modern, validate callback `iss` per RFC 9207.

### Task B — Publishing PRM

1. Configure the HTTP MCP Server via Spring AI starter.
2. Add the Spring Security filter chain and public GET PRM metadata endpoint.
3. PRM returns `resource=https://mcp.orders.example.com/mcp`.
4. PRM returns `authorization_servers=["https://login.example.com/tenant-a"]`.
5. Block the protected MCP endpoint without a Bearer token.
6. Ensure 401 Bearer challenges point to the right PRM URL.
7. Verify Origin/Host and reverse-proxy public URLs.

### Task C — Authorization Server Metadata

1. Serve an RFC 8414 fixture at `/.well-known/oauth-authorization-server/tenant-a`.
2. Return `issuer` matching the AS URI.
3. Include `authorization_endpoint`, `token_endpoint`, PKCE S256 support, and a suitable client ID method.
4. Alter metadata `issuer` to `tenant-b` and confirm rejection.
5. Test an AS exposing only OIDC Discovery metadata to verify fallback on newer revisions.
6. With multiple AS instances, verify registrations/tokens are never shared across them.

### Task D — Acquiring Tokens and Calling Tools

1. Client chooses Authorization Code + PKCE (for end users) or client credentials (service principal) per policy.
2. In authorization/token requests, send `resource=https://mcp.orders.example.com/mcp`.
3. Store and validate `state`, PKCE verifier, issuer, and modern `iss`.
4. Attach the access token in HTTP `Authorization: Bearer`.
5. MCP Server verifies token audience, issuer, expiry, and scopes.
6. Business service verifies the user is allowed to view that **specific `orderId`**, not merely the scope.
7. When lacking scope, test bounded 403 step-up; never auto-request admin permissions.
8. With a wrong-audience token, verify 401 and zero tool execution.

### Task E — Observability and Security

1. Log `connectionName`, verified `issuer`, `resource`, reauth count, error category, and discovery duration.
2. Never log access/refresh tokens, authorization codes, client secrets, cookies, or raw sensitive arguments.
3. Never follow redirects to untrusted domains.
4. Block PRM/AS metadata URL SSRF via allowlists/trust policies.
5. Test two tenants concurrently without mixing credential stores.
6. Use a compatible MCP Client SDK to execute `tools/list` and `tools/call` post-OAuth; verify `ChatClient` uses only permitted tools.

### Acceptance Criteria

| Item | PASS When |
|---|---|
| Revision compatibility | Discovery works per the configured MCP revision |
| 401 challenge | Valid HTTP Bearer challenge with PRM URL when required by spec |
| PRM | Exact `resource`, at least one valid AS |
| AS metadata | Exact RFC 8414/OIDC well-known paths, strict `issuer` match |
| Client registration | Pre-registration/CIMD/DCR compliant with policy and revision |
| PKCE/iss | Valid verifier/state, RFC 9207 check before token exchange |
| Resource indicator | Every token requested for the exact MCP resource |
| Token validation | Resource server checks issuer, audience, expiry, scopes |
| Authorization | Users cannot read unauthorized orders |
| Step-up | 403 handled with consent and bounded retries |
| No SSRF / token leak | No rogue URL fetches, no Bearer forwarding to other hosts |
| Multi-tenant | Credentials and tool catalogs never cross tenants |
| Spring AI | MCP Client/`ChatClient` uses right transport and receives only permitted results |

## 26. Deployment Checklist

- [ ] Pinned Spring AI BOM, MCP Java SDK, and identified active MCP revision.
- [ ] Did not confuse `server/discover`/`initialize` with OAuth authorization discovery.
- [ ] For versions requiring RFC 9728, MCP Server serves valid PRM and client discovers AS via PRM.
- [ ] Verified 401 Bearer `WWW-Authenticate` and compliant header parsing.
- [ ] Implemented PRM path/root fallback where required by revision.
- [ ] PRM `resource` matches the MCP Server's canonical URI.
- [ ] `authorization_servers` holds trusted issuers; multiple AS instances managed separately.
- [ ] AS metadata uses RFC 8414 or OIDC Discovery in the right order for the issuer URL.
- [ ] Metadata `issuer` matches strictly without arbitrary normalization.
- [ ] Selected client registration (pre-registration/CIMD/DCR) matching policy and spec revision.
- [ ] If DCR is still used, `application_type` and redirect URIs match accurately.
- [ ] Authorization Code uses PKCE S256, state, and redirect binding.
- [ ] For modern flows, callback `iss` is verified per RFC 9207 before token exchange.
- [ ] OAuth requests include RFC 8707 `resource` to avoid wrong-audience tokens.
- [ ] HTTP MCP requests pass Bearer tokens in headers, never in URIs or model context.
- [ ] Server checks token issuer, expiry, audience, scopes; backend enforces per-record ACLs.
- [ ] 401 and 403 distinguished; scope step-up is bounded and requires consent.
- [ ] Never automatically send tokens from one AS/resource to another connection.
- [ ] Metadata URLs/redirects protected from SSRF and header/cert spoofing.
- [ ] Spring AI HTTP MCP Server has a real security boundary, not relying on starter defaults.
- [ ] Public PRM metadata route exposed without leaking secrets.
- [ ] Origin/Host validation, TLS, rate limits, and timeouts verified.
- [ ] Legacy sessions and modern per-request identity not conflated.
- [ ] STDIO secured via OS/process privileges without imposing HTTP OAuth discovery.
- [ ] Tests cover issuer mismatch, invalid audience, missing scope, DCR/CIMD, multi-AS, and multi-tenant.
- [ ] Logs/traces never expose bearer/refresh tokens, codes, or client secrets.

## Conclusion

In `SPRING_AI_MCP`, **authorization discovery** is not simply fetching a token and adding a header to an MCP Client. It is a versioned contract chain: **HTTP challenge → Protected Resource Metadata → Authorization Server Metadata → OAuth Client registration → authorization flow with PKCE/issuer binding → access token with right resource/audience/scopes → protected MCP request**.

The key to interoperability is **knowing which revision both client and server support**: `2025-03-26` uses older RFC 8414/fallback patterns; `2025-06-18` adopts RFC 9728 PRM; `2025-11-25` adds well-known discovery, OIDC/CIMD, and scope step-up; `2026-07-28` tightens issuer/credential binding within a stateless MCP protocol. Never mix these requirements or drop issuer/audience checks just to "make the connection work."

With Spring AI, implement or integrate a **real OAuth/HTTP security layer**, isolate credentials by connection/issuer/resource/actor, and test the entire path using a compatible MCP Client. Authorization is trustworthy only when **metadata, tokens, and business access permissions** are all verified at their respective boundaries.

### Official References

- [MCP Authorization — 2025-03-26](https://modelcontextprotocol.io/specification/2025-03-26/basic/authorization): RFC 8414 discovery and legacy fallback.
- [MCP Authorization — 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization): RFC 9728 PRM, authorization server location, resource indicators.
- [MCP Authorization — 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization): PRM discovery, OIDC metadata, CIMD, scope selection, and step-up.
- [MCP Authorization — 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization): modern authorization, RFC 9207 `iss`, access tokens, and scopes.
- [MCP 2026-07-28 — Authorization Server Discovery](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/authorization-server-discovery): well-known ordering and issuer validation.
- [MCP 2026-07-28 — Client Registration](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration): CIMD/pre-registration/DCR compatibility.
- [RFC 9728 — OAuth Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728): PRM and `WWW-Authenticate`.
- [RFC 8414 — OAuth Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer and AS metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource`/audience binding.
- [RFC 9207 — OAuth Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer in authorization responses.
- [RFC 6750 — OAuth Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `401/403` and challenge semantics.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): HTTP server transport and endpoint security.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): named connections, timeouts, sync/async, and client lifecycle.
- [Spring AI — MCP Security](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html): community modules and OAuth integration limits.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT issuer/audience configuration and verification.

**Version note:** This lesson spans multiple MCP revisions and does not claim every current Spring AI/MCP Java SDK class shares the exact same OAuth API. Java/YAML examples illustrate security design; some helpers are pseudocode rather than a complete buildable project. Cross-check your pinned BOM, RFC/version docs, and test discovery/auth over HTTP transport before deploying to production.
