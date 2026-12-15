# Integrating MCP or New Protocols Based on Versioned Documentation

## 1. Objectives and Scope

Model Context Protocol (MCP) enables AI applications to access tools and data sources over a common protocol. Once an MCP server can read customer records, look up orders, or issue refunds, establishing connectivity is only the first step. The system must also determine who grants permissions, which service a token is intended for, which tools a user may invoke, and when those permissions expire.

In this architecture, Keycloak provides the centralized identity foundation: realms, users, groups, roles, login, MFA, and sessions. This lesson focuses on placing that foundation into MCP's authorization flow over HTTP while building a methodology to evaluate emerging protocols accurately by version. Examples use HTTP, JSON, and pseudocode, independent of application language or framework.

After this lesson, learners will be able to:

- Divide responsibilities among the MCP client, MCP server, and Keycloak.
- Read compatibility matrices, distinguishing official support from experimental features.
- Design discovery, Authorization Code with PKCE, audience, and scopes for an MCP server.
- Choose appropriately among pre-registered clients, Client ID Metadata Documents, or Dynamic Client Registration.
- Build interoperability tests and operational plans before exposing real tools.

**Documentation baseline:** This lesson references official documentation as of 2026-11-30; release notes currently list Keycloak 26.8.0. Examples target MCP `2026-07-28`. This is the lesson's reference point, not a promise that every Keycloak 26.x release or every MCP client shares identical capabilities. In deployment, record the exact verified Keycloak version, SDKs, clients, and feature flags. [Keycloak Release Notes](https://www.keycloak.org/docs/latest/release_notes/index.html)

## 2. Clearly Defining Roles

| Component | Responsibility in example | Do not infer |
|---|---|---|
| User | Logs in and authorizes the app to act within granted scope | Successful login does not imply all business permissions |
| MCP client | Discovers authorization mechanisms, initiates OAuth flows, holds tokens, calls MCP server | Desktop apps cannot reliably protect a shared client secret |
| Keycloak | Authenticates identities, enforces login policies, issues tokens | Enabling a feature flag does not create business tool endpoints |
| MCP server | Exposes tools, verifies tokens, enforces permissions and data ownership | Receiving a validly signed JWT is not enough to permit action |
| Backend APIs | Protect business-domain data and actions | Must not blindly accept tokens meant only for the MCP server |

A protected MCP server acts as an OAuth resource server; the MCP client is an OAuth client; Keycloak serves as the authorization server. MCP's authorization specification applies to HTTP. For `stdio`, credential provisioning belongs to the local execution environment and the HTTP OAuth diagram must not be copied verbatim onto it. [MCP Authorization Roles and Scope](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

```mermaid
sequenceDiagram
    participant U as User
    participant C as MCP client
    participant M as MCP server
    participant K as Keycloak
    C->>M: Protected request without token
    M-->>C: 401 + resource metadata location
    C->>M: Fetch Protected Resource Metadata
    M-->>C: Resource URI + authorization_servers
    C->>K: Fetch authorization server metadata
    K-->>C: Issuer, endpoints, and OAuth capabilities
    C->>K: Authorization Code + PKCE + resource + scope
    K->>U: Login, MFA, and consent per config
    K-->>C: Authorization code via registered redirect
    C->>K: Exchange code with code_verifier and resource
    K-->>C: Access token
    C->>M: MCP request + Bearer access token
    M->>M: Verify token and business permissions
    M-->>C: Result within permitted scope
```

The diagram omits MCP initialization messages to highlight authorization. In implementation, SDKs must still run lifecycle and transport exchanges matching the selected MCP version.

## 3. Reading the Version Matrix Before Configuring

A statement like "Keycloak supports MCP" is insufficient for deployment decisions. Ask: which MCP version, which mandatory requirements, which Keycloak capabilities are enabled, and can the real client actually use them?

At this lesson's documentation baseline, the Keycloak guide classifies:

| MCP version | Compatibility level published by Keycloak guide |
|---|---|
| `2025-03-26` | Supported |
| `2025-06-18` | Experimental |
| `2025-11-25` | Experimental |
| `2026-07-28` | Experimental |

`resource-indicators` and `cimd` are marked experimental in Keycloak's MCP guide. RFC 9728 is the MCP server's responsibility. [Keycloak–MCP Compatibility Matrix](https://www.keycloak.org/securing-apps/mcp-authz-server)

Read normative keywords accurately:

- **MUST**: mandatory requirement of that protocol version.
- **SHOULD**: strong expectation; understand reasons and consequences before choosing an exception.
- **MAY**: optional capability; cannot assume both products implement it.

A test proving a user can sign in and invoke a tool does not prove all protocol requirements are satisfied. Conversely, an experimental capability does not mean a test flow is doomed to fail; it changes assurance levels and change-management practices.

When using feature flags, enable only required features and store configuration alongside the deployment. Keycloak allows specifying versioned feature names; unversioned names may map differently after upgrades. Never bulk-enable preview features as a workaround for an unidentified missing capability. [Feature Mechanism and Versioning](https://www.keycloak.org/server/features)

## 4. Sample Scenario: Order Lookup Assistant

An enterprise wants an assistant application for support agents to look up orders. Some agents also have refund authority. Infrastructure runs Keycloak for identity, while the business team operates the MCP server.

Hypothetical identifiers for the lesson:

| Property | Sample value | Meaning |
|---|---|---|
| Realm | `workforce` | Employee identity domain |
| Issuer | `https://sso.example.com/realms/workforce` | Trusted token issuer |
| MCP resource URI | `https://orders-tools.example.com/mcp` | Resource the client requests access to |
| Client representing resource server | `orders-mcp-resource` | Configuration object in Keycloak |
| Pre-registered MCP client | `support-assistant` | Application initiating OAuth |
| Redirect URI | `https://assistant.example.com/oauth/callback` | Destination receiving authorization code |
| Read scope | `orders:read` | Scope requesting data reads |
| Refund scope | `orders:refund` | Scope requesting refund operations |

These are names designed for the sample system, not mandatory standard MCP scopes. Keycloak client names, resource URLs, and audiences are distinct concepts even though they can be linked through configuration.

Initial authorization design:

| Action | Minimum condition in example |
|---|---|
| `get_order` | Token intended for the MCP server, carries `orders:read`, user allowed to view orders in the corresponding tenant |
| `refund_order` | Valid identity checks, carries `orders:refund`, business role allows refunds, order meets financial rules |

Groups help administer sets of employees; roles represent business permissions; scopes express the grant requested for an application session. Do not treat them as completely interchangeable. A scope present in a token does not by itself prove the user may refund any order.

## 5. Discovery Involves Two Types of Metadata

### 5.1. Resource Metadata at the MCP Server

Example Protected Resource Metadata document served by the MCP server or a protective layer in front of it:

```http
GET /.well-known/oauth-protected-resource HTTP/1.1
Host: orders-tools.example.com
```

```json
{
  "resource": "https://orders-tools.example.com/mcp",
  "authorization_servers": [
    "https://sso.example.com/realms/workforce"
  ],
  "scopes_supported": [
    "orders:read",
    "orders:refund"
  ],
  "bearer_methods_supported": ["header"]
}
```

URLs in this document are design examples. `resource` must match the protected resource consistently; `authorization_servers` holds accepted issuers, not token endpoints or login pages. Public metadata describes how to request authorization; it contains no credentials and grants no data access. [OAuth Protected Resource Metadata, RFC 9728](https://datatracker.ietf.org/doc/html/rfc9728)

A challenge helping the client locate metadata:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://orders-tools.example.com/.well-known/oauth-protected-resource", scope="orders:read"
Cache-Control: no-store
```

For resources with paths, do not naively append `/.well-known` to the end of the URL. Discovery must follow the rules of the MCP version and corresponding RFC. MCP currently describes discovery via both headers and well-known URIs; clients must process them in the specified order. [MCP Authorization Server Discovery](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/authorization-server-discovery)

### 5.2. Authorization Server Metadata at Keycloak

Keycloak provides per-realm OIDC Discovery:

```text
https://sso.example.com/realms/workforce/.well-known/openid-configuration
```

The client reads fields such as `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, supported token endpoint authentication methods, and advertised PKCE methods. Avoid hardcoding endpoints by guessing from internal URLs, especially behind reverse proxies or custom root paths. [Keycloak OIDC Endpoints](https://www.keycloak.org/securing-apps/oidc-layers)

Authorization Server Metadata per RFC 8414 describes authorization server endpoints and capabilities. When an issuer includes a path, RFC 8414 well-known placement follows its own rules; do not assume it matches the OIDC well-known path. [OAuth Authorization Server Metadata, RFC 8414](https://datatracker.ietf.org/doc/html/rfc8414)

For the sample deployment, verify three things separately:

1. The resource document points to the right public issuer.
2. The issuer document returns the expected `issuer` and endpoints reachable from the MCP client's location.
3. The MCP client supports the discovery mechanism required by the protocol version.

Successful discovery does not make a newly read issuer trusted across all systems. The environment's trust policy must still restrict which servers and resources may be contacted.

## 6. Sample Configuration with a Pre-Registered Client

Pre-registration fits internal pilots with a known application. It isolates discovery, token, and authorization bugs from dynamic client registration failures.

### 6.1. Preparing the Realm and Application

In realm `workforce`, create an OIDC client `support-assistant` using Authorization Code. Register the exact sample redirect URI; require PKCE `S256`. If the app has a confidential backend, configure appropriate client authentication and keep credentials on the backend. If it is a desktop app or runs entirely on the user's device, choose the corresponding public client model.

Create the needed client scopes, attach them to the client, and inspect what appears in the access token. For optional scopes, the client must request them. Request only necessary scopes per access; separate routine reads from refund authority if app UX allows.

Keycloak's client scopes and protocol mappers control data emitted in tokens. An Audience mapper can add the service audience; the resource server must still validate the received audience itself. You can use the Evaluate tool to preview the expected token for a user, client, and scope combination. [Keycloak Client Scopes and Audience](https://www.keycloak.org/docs/latest/server_admin/index.html#_client_scopes)

### 6.2. Handling `resource` per Version Guide

The example below only adds the feature to an environment that already has appropriate database, hostname, and TLS configuration:

```text
bin/kc.sh start --features=resource-indicators
```

On Windows, use `bin\kc.bat` accordingly. This is a test configuration per documentation baseline, not a command to stand up a full production system.

In the client configuration representing the MCP server, the attribute to verify is:

```json
{
  "clientId": "orders-mcp-resource",
  "protocol": "openid-connect",
  "attributes": {
    "resource_url": "https://orders-tools.example.com/mcp"
  }
}
```

This is a ClientRepresentation snippet illustrating configuration, not a complete realm import file. With pre-registered clients, configure an Audience mapper on the calling client pointing to the resource-server client. When processing `resource`, Keycloak checks the configured URI; an invalid URI yields `invalid_target`. `resource` in the token request must match the authorization request. [Configuring Resource Indicators in Keycloak](https://www.keycloak.org/securing-apps/mcp-authz-server)

Do not assume enabling the flag automatically configures all audience/scope relationships or mandates `resource` on every request. The team must inspect actual requests and actual tokens.

### 6.3. If the Version Does Not Yet Handle Resource Indicators

You can design a client scope with a fixed audience so tokens work only at the chosen MCP server. This is a useful token-restriction measure, though note its limitation: mapping a scope to an audience does not prove the authorization server enforces RFC 8707.

If the MCP version in use requires clients to send `resource`, do not strip the parameter on the client just to make an older integration work. Nor should you skip `aud` verification at the MCP server. Options to consider include upgrading, introducing an authorization broker layer that genuinely implements the missing piece, or restricting the system to a test environment with a documented exception. A broker adds a trust boundary and operational work; evaluate it as an identity component.

## 7. Observing the Authorization Code Flow with PKCE

### 7.1. Authorization Request

Example parameters before URL encoding:

```text
response_type=code
client_id=support-assistant
redirect_uri=https://assistant.example.com/oauth/callback
scope=openid orders:read
state=<random-value-bound-to-initiation>
code_challenge=<BASE64URL-SHA256-of-code_verifier>
code_challenge_method=S256
resource=https://orders-tools.example.com/mcp
```

`openid` is included because the sample app also needs OIDC login. Protected MCP access uses the access token; the ID token serves application login and must never substitute for the resource server's access token.

With PKCE, the client generates a per-transaction `code_verifier`, sends the transformed challenge during authorization, and proves possession of the verifier when exchanging the code. PKCE reduces the risk of another party intercepting an authorization code and exchanging it for tokens. It does not replace callback checks, login transaction state management, or post-issuance token protection. [PKCE, RFC 7636](https://datatracker.ietf.org/doc/html/rfc7636)

### 7.2. Token Request

The HTTP sample omits dynamic data and wraps form lines for readability; real requests must be properly form URL-encoded:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

 grant_type=authorization_code
 &client_id=support-assistant
 &code=<authorization-code>
 &redirect_uri=https%3A%2F%2Fassistant.example.com%2Foauth%2Fcallback
 &code_verifier=<verifier-for-same-transaction>
 &resource=https%3A%2F%2Forders-tools.example.com%2Fmcp
```

The example illustrates a public client; a confidential client must include its registered token endpoint authentication mechanism. Never copy a client secret into user-distributed MCP configs.

`resource` answers which resource the token intends to access; `scope` describes the requested access scope. These are two orthogonal axes. A valid `resource` does not grant refund rights, and `orders:read` does not specify which service receives the token. [Resource Indicators, RFC 8707](https://datatracker.ietf.org/doc/html/rfc8707)

### 7.3. Expected Access Token

The payload below is illustrative data after JWT verification, not a usable token:

```json
{
  "iss": "https://sso.example.com/realms/workforce",
  "sub": "user-42",
  "aud": "https://orders-tools.example.com/mcp",
  "scope": "openid orders:read",
  "tenant_id": "tenant-a"
}
```

A real token also contains expiration, signature, and configured claims. `tenant_id` is a claim designed for the sample system; it requires a trusted data source and a governed mapper. Never let a client self-submit a tenant and turn it into a trusted claim without checking membership rights.

Do not assess security merely by decoding the payload and seeing fields that look right. Decoding only inspects; verification is a separate step.

## 8. The MCP Server Must Verify Both Token and Action

Processing can be structured into two clear steps:

```text
verify_access_token(request):
    extract Bearer token from Authorization header
    verify with a maintained OAuth/JWT library
    use only trusted issuer and key sources from configuration
    check allowed algorithm, signature, exp, and nbf if present
    verify iss equals configured issuer
    verify aud contains the exact resource URI of the MCP server
    return verified identity context

authorize_tool(identity, tool_name, arguments):
    look up policy for tool_name from server-side config
    check granted scopes and required business roles
    determine tenant and object permissions from trusted data
    verify business state of the operation
    execute only if all conditions pass
```

This is architectural pseudocode, not instructions to hand-roll cryptographic verification. JWKS caching must handle key rotation and rate-limit refreshes; never fetch keys from an arbitrary URL inside an unverified token. Clocks and clock skew tolerance must be controlled.

Key decisions in the sample system:

- `aud` can be a string or an array; the library must verify the expected values per contract. `azp` or `client_id` does not replace audience.
- Tool names and required scopes are mapped by the server; a client-supplied `required_scope` argument must not decide authorization.
- A call to `get_order(order_id=...)` must check authorization on the specific order, even when `orders:read` is present.
- An MCP session identifier manages transport state; it does not replace an access token.
- Tokens must be verified on protected HTTP requests, not only when establishing the initial connection.

Missing or invalid tokens typically yield `401`; a valid identity lacking scope can yield `403` with an appropriate Bearer challenge. For tool-level errors, use response formats supported by the MCP version and SDK. Clients should not loop logins infinitely when the cause is denied business permission. [MCP Token Usage and Error Handling](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

OAuth only bounds what an application is permitted to request. It does not guarantee an AI model interprets user intent accurately. For actions such as refunds, transaction limits, input validation, and business confirmations must exist at the application layer commensurate with product risk.

## 9. Choosing an MCP Client Identification and Registration Mechanism

### 9.1. Pre-Registration

Suitable when the organization controls the application and already knows redirect URIs, client authentication method, and access scopes. In exchange, each new app enters an administrative onboarding flow. This is usually the easiest approach to observe during initial integration testing.

### 9.2. Client ID Metadata Documents — CIMD

With CIMD, `client_id` is an HTTPS URL of a metadata document. The authorization server uses that document to obtain client configuration instead of requiring a pre-created internal client ID name. This URL is not an access token, and a public document alone does not prove the app is granted any permissions. [MCP Client Registration](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration)

Example document published by a sample application:

```json
{
  "client_id": "https://assistant.example.com/oauth/client-metadata.json",
  "client_name": "Support Assistant",
  "redirect_uris": [
    "https://assistant.example.com/oauth/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "none"
}
```

This is a public client example, appropriate only when both the app and authorization server support the exact chosen CIMD contract. Verify mandatory draft fields and server-side policy on the deployed version.

In Keycloak, the CIMD integration path requires the `cimd` feature and a matching client policy/profile; the executor name is `client-id-metadata-document`. With Resource Indicators, configure the permitted resource URI list in the executor. [CIMD Configuration in the Keycloak Guide](https://www.keycloak.org/securing-apps/mcp-authz-server)

The deployment team should document separately:

| Policy | Question to answer |
|---|---|
| Trusted URLs | From which publishers does the organization accept metadata documents? |
| Redirect URIs | Do callbacks match metadata and the application model? |
| Metadata fetching | Are connections to internal networks, sensitive addresses, and out-of-policy redirects blocked? |
| Caching | When metadata or redirects change, how quickly is new configuration visible? |
| Resources | For which MCP servers may the client request tokens? |
| Scopes | Which permissions may the app request, and which users actually receive them? |

For desktop apps with loopback callbacks, the callback hostname may differ from the metadata document hostname. Read client-specific guidance and verify callback mechanics; never open the entire trusted URL allowlist to fix an unexplained redirect error.

### 9.3. Dynamic Client Registration — DCR

DCR sends a registration request to the registration endpoint to receive client configuration. This differs from CIMD. MCP `2026-07-28` retains DCR for backward compatibility and marks it deprecated. Do not automatically choose DCR simply because an older SDK does. [MCP Client Registration Options](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration)

If DCR is still needed, define who may register, which scopes are permitted, client count limits, and cleanup of unused clients. Fixing CORS can let browsers send requests, yet does not replace registration authorization policy. Observe browser errors, registration policy errors, and authorization errors separately to avoid fixing the wrong layer.

## 10. Connecting to Downstream APIs and Multiple Tenants

### 10.1. Do Not Forward the Same Token to Every Service

Suppose a token only carries audience `https://orders-tools.example.com/mcp`. The MCP server must not treat that token as authority to call a payment API with a different audience. The payment API must likewise reject tokens not intended for it.

An architecture can use token exchange or a dedicated downstream authorization mechanism to obtain tokens intended for the target API. Before choosing, check Keycloak version, exchange type, permitted clients, scopes, and how user identity is preserved. If using a service account, recognize that effective permissions may be the service's own and must be explicitly constrained against the originating user.

Never turn a powerful admin credential into a catch-all fix for token errors in an MCP server. The boundary between an order-lookup tool and realm administration must stay clear in design.

Token passthrough and confused deputy are MCP risks analyzed in official documentation. An MCP server receiving client requests must enforce both client and user permissions before exercising its own privileges on another system. [MCP Security Best Practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)

### 10.2. Choosing Tenant Boundaries

If multiple tenants share one realm, determine the tenant from a trusted source and check membership per action. Never treat a `tenant_id` tool argument as an authenticated tenant.

If each tenant has its own realm, each realm has its own issuer. The MCP server must map allowed issuers to the right policy and key source. Never read an arbitrary `iss` from a token and auto-fetch discovery from whatever URL appears there.

The advanced challenge lies in aligning three layers:

```text
trusted issuer
    -> verified identity and tenant
        -> permission on the specific business resource
```

Separating two issuers while sharing one data table does not automatically isolate tenants. Conversely, a shared realm can still provide business isolation when policies and object-level checks are thoroughly designed, enforced, and tested.

## 11. Interoperability Testing Against Invariants

Do not test only the happy path. Use a test tenant and synthetic data to verify invariants the system must always uphold.

| Scenario | Outcome to observe |
|---|---|
| Missing Bearer token | Protected request rejected; client discovers metadata from challenge |
| Bad signature or expired token | Rejected before any tool executes |
| Issuer from another realm | Rejected if that issuer is not in the resource's policy |
| Token for MCP server A sent to server B | Rejected by B due to audience mismatch |
| Unconfigured `resource` | Active Resource Indicators path returns appropriate error; no token issued for arbitrary URL |
| Authorization request and token request differ on `resource` | Code exchange fails per configured contract |
| Client omits `resource` | Flagged as non-compliant with chosen MCP profile; do not look only at whether login runs |
| Missing `orders:refund` | Refund tool is blocked |
| Valid scope but order belongs to another tenant | Blocked by data policy |
| Reused code or wrong PKCE verifier | Cannot exchange code for token |
| Redirect URI outside registration/metadata | No authorization code issued to that address |
| Out-of-policy client metadata URL | Cannot be used to expand trust scope |
| Signing key rotation | Valid tokens continue verifying within defined rotation window and policy |
| User permissions revoked | Measure how long old permissions remain accepted per token and session design |

The last row is especially easy to misunderstand. Locally verified JWT access tokens can continue being accepted until expiration. Logging out or editing roles does not automatically notify every resource server to purge all issued JWTs. If the product requires faster revocation, design token lifetimes, status checks, or appropriate revocation mechanisms and measure real behavior.

Record test evidence using error codes, versions, relevant configuration, and correlation IDs. Never include access tokens, refresh tokens, authorization codes, client secrets, or full customer records in logs or reports.

## 12. Operations and Diagnostics

| Symptom | First area to inspect |
|---|---|
| Client repeatedly prompts to sign in | Discovery, challenge, callback, and client token cache |
| Login succeeds but MCP returns `401` | Issuer, audience, lifetime, key source, and token type |
| Returns `invalid_target` | `resource` URI, resource server config, and consistency between the two OAuth requests |
| Reads work but sensitive actions are blocked | Issued scopes, roles, object permissions, and business rules |
| Fails only in browsers | CORS at exact endpoints and real origin; do not misdiagnose as JWT failure |
| CIMD rejected | Feature, policy/profile, metadata URL, and trust conditions |
| Fails only after upgrade | Feature flags, changed defaults, SDK versions, and cached metadata |
| Fails only on one node | Clock sync, issuer/hostname config, keys, and network path on that node |

Monitoring should answer "which step failed" without exposing credentials: discovery, authorization, code exchange, token verification, or tool authorization. For state-modifying tools, log verified identity, client, tenant, operation name, target object, and outcome per organizational retention policy.

MFA belongs to the authentication flow enforced by Keycloak. The MCP server may rely on authentication assurance only when an explicit claim contract and policy exist; never assume MFA happened merely because Keycloak issued the token. When step-up authentication is needed for sensitive actions, define how the application re-initiates the flow and what the server verifies.

Before upgrading an environment with experimental features, rebuild the compatibility matrix, run the invariant test suite, and test rollback paths. Backups or configuration exports must match the running version's capabilities; never treat a partial client export as a full identity system backup.

## 13. Applying the Method to Other Emerging Protocols

MCP is one example of version-evidenced integration. Follow this sequence whenever Keycloak adds a new standard:

1. **Define roles.** Is Keycloak issuer, broker, resource server, or decision provider? Which component enforces final policy?
2. **Pin the specification.** Record RFC number, spec version, or draft; extract mandatory requirements affecting the system.
3. **Verify implementation.** Read documentation and release notes for the exact Keycloak version; record supported, preview, experimental, or deprecated status.
4. **Cross-check participants.** Check capabilities of clients, SDKs, gateways, and target services. One party supporting it does not create interoperability.
5. **Build a minimal test.** One issuer, one client, one resource, and one read action; observe actual requests.
6. **Test rejections.** Test wrong audience, wrong issuer, missing permissions, untrusted metadata, and protocol-specific edge cases.
7. **Operate under control.** Document configuration, bound privileges, monitor errors, manage upgrades, and define clear rollback criteria.

For example, a credential issuance protocol requires examining credential lifecycles; an authorization decision protocol requires examining who supplies decision inputs; a provisioning protocol requires examining admin permissions and synchronization. Do not force every protocol into a single "OIDC login then call API" template.

## 14. Practice Exercise

Design a pilot test for the described order-lookup assistant without using production data:

1. Build a table listing issuer, resource URI, client, redirect URI, scopes, and tenant.
2. Create or mock the MCP server's Protected Resource Metadata and challenge.
3. Choose a pre-registered client for the first run; explain why public or confidential client was selected.
4. List required Keycloak configurations for your real version, including experimental capabilities if used.
5. Trace an Authorization Code flow with PKCE; match `resource` across authorization request, token request, and issued audience.
6. Allow `get_order` on matching-tenant data; reject an order from another tenant and an unauthorized `refund_order` request.
7. If extending to CIMD, add a trust policy for metadata URLs and demonstrate out-of-policy URLs are blocked.
8. Write test results with credentials redacted, explicitly noting any capabilities not yet verified.

A satisfactory design must explain why tokens work only at the intended resource, why users can perform only authorized actions, and which exact component versions proved it. That foundation enables expanding integrations while keeping Keycloak as an identity platform with clear boundaries.