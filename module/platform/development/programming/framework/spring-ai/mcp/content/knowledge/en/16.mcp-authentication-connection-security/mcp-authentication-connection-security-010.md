# Evaluating the Community MCP Security Library by Version Support

In the **Spring AI MCP** (**Model Context Protocol**) ecosystem, securing an MCP Server or MCP Client is not as simple as adding a security dependency and putting `authenticated()` on an HTTP endpoint. A security library must simultaneously understand the **Spring AI version**, **MCP Java SDK**, **MCP specification**, **transport**, and **authorization mechanism** used by the application. If these layers are incompatible, the system may compile yet fail to perform OAuth discovery properly, miss authenticating an HTTP method, pass wrong-audience tokens, or fail to handle asynchronous clients.

This lesson belongs to the **MCP Authentication and Connection Security** chapter in the **SPRING_AI_MCP** module. We learn how to **evaluate a community-maintained MCP Security library by version support level**, using **spring-ai-community/mcp-security** as the concrete example. The workflow covers consulting official sources, building an evidence-backed compatibility matrix, assessing security boundaries, testing on the exact stack, and deciding whether to **adopt / pilot / use Spring Security directly / hold off**.

Business scope of the module: MCP enables AI applications to access tools, resources, and prompts through a unified contract, with MCP Server/Client, ChatClient integration, STDIO or HTTP selection, permission control, and error testing on tool calls. Security must be evaluated across that entire flow, not solely at one `SecurityFilterChain`.

**Key point:** **a library release supporting Spring AI 2.0.x does not prove it supports the 2026-07-28 MCP specification**; a release with OAuth for WebMVC does not automatically provide OAuth for WebFlux; a release with synchronous OAuth client support does not imply async OAuth support. Every conclusion must state **the exact version, deployment model, and level of evidence**.

> **Reference baseline:** Specific version facts in this lesson were cross-checked against public community project documentation and the MCP specification as of **November 28, 2026**. Release details can change; when implementing, re-verify the repository, tags, dependency graph, and integration tests. Configuration examples apply only if the chosen dependency actually supports those APIs.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **MCP protocol revision**, **Spring AI release**, **MCP Java SDK version**, **Spring Boot/Security version**, and **community security module version**.
2. Verify **spring-ai-community/mcp-security** compatibility per Spring AI branch and identify published limitations.
3. Distinguish **MCP Server Security**, **MCP Client Security**, and **MCP Authorization Server** components.
4. Evaluate support across **STDIO/Streamable HTTP**, **WebMVC/WebFlux**, **SYNC/ASYNC**, and **OAuth/API key** axes.
5. Understand security-impacting differences across MCP specifications **2025-06-18**, **2025-11-25**, and **2026-07-28**.
6. Inspect **Protected Resource Metadata**, OAuth discovery, PKCE, resource indicators, audience, scope step-up, and client registration mechanisms.
7. Build an **evidence-backed feature matrix** rather than relying on artifact names or an untagged README.
8. Create integration tests verifying 401/403, issuer, audience, Origin/Host, sessions, method routing, and business permissions.
9. Build upgrade, rollback, and operational plans for a community dependency not guaranteed to match every release.
10. Choose safe alternatives when a library covers only part of your requirements.

## 2. Scenario: Securing a Multi-MCP-Server Assistant

A team building **warehouse-assistant** has three components:

- **inventory-mcp**, Spring Boot WebMVC, exposing **get_stock** and **reserve_stock** over Streamable HTTP.
- **docs-mcp**, Spring Boot WebFlux, serving documents via **resources/read**.
- **warehouse-host**, a Spring AI ChatClient integrating MCP Clients to call both servers, with both logged-in users and background jobs.

The team plans to add a dependency named **mcp-security** and expects OAuth to work automatically on both servers and all clients.

Questions to clarify before choosing the library:

1. Is the project running **Spring AI 1.1.x or 2.0.x**? Which Spring Boot and Spring Security lines are in use?
2. Does the library support **WebMVC servers** only or also **WebFlux**? Does it validate only Origin or also handle JWTs in WebFlux?
3. Are MCP Clients auto-configured as **SYNC** or **ASYNC**? Does transport use HttpClient, WebClient, STDIO, or legacy SSE?
4. Is the target protocol **2025-11-25** or **2026-07-28**? Do all parties support that revision?
5. Do user logins use **authorization_code + PKCE**, background jobs use **client_credentials**, or must both be supported?
6. To what extent does the library implement **OAuth resource indicators**, **audience** validation, metadata discovery, and scope step-up?
7. Are side-effecting tools protected inside **services/handlers**, or do they merely require a token to enter **/mcp**?
8. If a feature is unsupported, do we use Spring Security directly, adjust the architecture, or wait for an upgrade?

Without answering with evidence, the risk is **having the dependency on the classpath while lacking essential protections**, or upgrading the library and breaking every MCP connection.

## 3. Five Independent Version Axes

An "MCP Security version" cannot stand on its own.

| Axis | Examples | Impact on Library Selection |
|---|---|---|
| **MCP protocol revision** | 2025-06-18, 2025-11-25, 2026-07-28. | Handshake, HTTP headers, authorization discovery, sessions, and interoperability. |
| **Spring AI** | 1.1.x, 2.0.x. | Auto-configuration, client/server starters, ToolCallbackProvider, integration APIs. |
| **MCP Java SDK** | Version pulled in by Spring AI via BOM/dependencies. | Client types, transport builders, authorization hooks, protocol revision support. |
| **Spring Boot/Spring Security** | Actual versions resolved by BOM/Gradle. | Filter chains, OAuth client/resource server, servlet/reactive stacks, authorization managers. |
| **Community MCP Security** | 0.0.6, 0.1.x per project docs. | Compatible Spring AI branch, included modules, and published limitations. |

There is no rule requiring these numbers to align. For example, Spring AI **2.0.x** pulls in a Spring AI-managed MCP Java SDK; adding MCP Security **0.1.x** may align per the project README, yet you still must verify which **protocol revision** the SDK/client/server actually negotiates.

### 3.1. Protocol Version Is Not Implementation Version

**MCP protocolVersion** defines the message-exchange contract. **Spring AI version** defines framework APIs. **MCP Java SDK version** defines the concrete implementation. **mcp-security version** refers only to the security add-on module. You cannot infer:

~~~text
mcp-security 0.1.x
    → definitely supports MCP protocol 2026-07-28
    → definitely supports async clients
    → definitely supports WebFlux JWT
~~~

Those implications are **invalid** without corresponding tests and documentation.

### 3.2. Inspect the Actually Resolved Dependencies

A dependency declared in Gradle/Maven does not reveal the final versions on the classpath. BOMs, dependency management, transitive dependencies, and overrides can pull in a different MCP SDK or Spring Security version from what the community project tested against.

Each evaluation should record a **dependency baseline**:

~~~text
Spring AI          : resolved version
MCP Java SDK       : resolved version
Spring Boot        : resolved version
Spring Security    : resolved version
mcp-security       : resolved version
Transport          : Streamable HTTP / STDIO
Server runtime     : WebMVC / WebFlux
Client mode        : SYNC / ASYNC
MCP protocol target: wire-verified revision
~~~

Never use **latest** or `+` dynamic version ranges in production so builds cannot silently jump to a new binary API.

## 4. Specific Community Library: spring-ai-community/mcp-security

Verification sources:

- [spring-ai-community/mcp-security Repository](https://github.com/spring-ai-community/mcp-security)
- [MCP Security docs in Spring AI Reference](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html)
- [Spring introductory blog post, Sept 30, 2025](https://spring.io/blog/2025/09/30/spring-ai-mcp-server-security/)

Spring AI docs classify this as a **community-driven** project whose APIs are still evolving and **not officially guaranteed as a fully maintained Spring AI/MCP core module**. That does not mean the library is insecure; it means adopting teams must independently verify **release support, maintenance, security advisories, upgrade paths, and fallback options**.

At the time of lookup, the repository README described these main groups:

| Component | Role | What Needs Testing |
|---|---|---|
| **mcp-server-security** | Integrates authentication and security filters for HTTP MCP Servers. | HTTP endpoints, resource metadata, token validation, authorization. |
| **mcp-server-security-spring-boot** | Auto-configuration for MCP Server. | Boot wiring and whether filter chains truly protect endpoints. |
| **mcp-client-security** | OAuth integration for synchronous MCP Clients over supported HTTP transports. | Token acquisition, DCR/CIMD, scope step-up, request headers. |
| **mcp-client-security-spring-boot** | Auto-configuration for the client. | Client initialization, OAuth flows, and Spring Security beans. |
| **mcp-authorization-server** | Adds MCP-aligned OAuth authorization server components. | Metadata, client registration, resource indicators, and issuer. |
| **mcp-authorization-server-spring-boot** | Auto-configuration for the authorization server. | Endpoint registration, key management, security policies. |

These module names come from the **README**, not a guarantee that every module works with every stack version.

### 4.1. Key Compatibility Finding

The repository README explicitly states:

- **mcp-security 0.1.x** targets only the **Spring AI 2.0.x** branch.
- For **Spring AI 1.1.x**, the project directs users to **mcp-security 0.0.6**.

This is a **branch support statement** from the maintainers. Never assume `0.1.x` is backward compatible with `1.1.x` simply because both are Java/Spring. Nor does listing a branch mean every **patch/minor version** in that branch was tested individually.

In dependency examples at the time of inspection, the README used **0.1.14**. **This is an illustrative version from the reviewed docs, not a claim that it is "forever latest."** When picking a real release, prioritize tags, release notes, compatibility guidance, and security advisories as of deployment date.

## 5. Support Matrix by Runtime and Transport

Always read **Known limitations** alongside Getting Started. Per the project README at the time of inspection:

| Capability | Status Described by Project | What Must Not Be Inferred |
|---|---|---|
| **MCP Server OAuth2** | Supported on **Spring WebMVC**. | Does not automatically work with reactive WebFlux servers. |
| **MCP Server API key** | Basic support on **WebMVC**. | Not automatically suited to all production API-key policies. |
| **Origin validation** | Supported on **WebMVC and WebFlux**. | Does not mean WebFlux includes the module's full OAuth2/filter chain. |
| **HTTP Streamable** | README lists **STREAMABLE**. | Does not imply 2026-07-28 protocol compatibility merely from transport name. |
| **Spring AI stateless HTTP** | README lists **STATELESS**. | Does not equate to implementing full 2026-07-28 stateless-core. |
| **Legacy HTTP+SSE** | README states legacy SSE transport is **unsupported**. | Do not apply new server/client examples to legacy SSE. |
| **Opaque access tokens** | README states **unsupported** in documented server security; uses JWT. | Do not assume introspection works just because core Spring Security supports it. |
| **Client OAuth** | Supports **McpSyncClient**. | Does not automatically support McpAsyncClient. |
| **Client HTTP transport** | Docs mention HttpClient-based and WebClient-based MCP clients. | Does not mean OAuth on STDIO or arbitrary custom transports. |
| **Authorization Server** | Dedicated module and Boot starter available. | Does not automatically fit every enterprise issuer/AS deployment. |

**Terminology warning:** A **WebClient-based client** does not mean a **WebFlux-based MCP Server**. An app may use WebClient to call an HTTP server while the server OAuth module is confirmed only on WebMVC.

### 5.1. Decision Scenario Table

| System to Build | Can mcp-security Be Evaluated? | Additional Evidence Needed |
|---|---|---|
| Spring AI 2.0.x + WebMVC MCP Server + JWT OAuth | **Yes, strong candidate** per 0.1.x README. | Exact patch versions, PRM, audience, method security, and wire tests. |
| Spring AI 1.1.x + WebMVC Server | **Yes, evaluate 0.0.6 branch**. | Check API/README at the exact tag for features present in 0.0.6. |
| Spring AI 2.0.x + WebFlux MCP Server + OAuth | **No evidence of server OAuth support** per README. | Use Spring Security WebFlux directly or verify newer releases before choosing. |
| Spring AI 2.0.x + WebFlux Server needing only Origin validation | **Supported basis per README**. | Verify auto-config/filter matches endpoints and origin policy. |
| Async MCP Client needing automatic OAuth | **Treat as unsupported** in reviewed README version. | Write a tested adapter or choose another release/library with proof. |
| Server using opaque tokens | **Unsupported per published limits**. | Build Spring Security introspection yourself or pick another solution. |
| Legacy SSE client/server | **Unsupported per published limits**. | Upgrade to a supported transport or maintain separate legacy security. |
| MCP protocol 2026-07-28 on Java | **Cannot conclude from README alone**. | Verify SDK + mcp-security + 2026-07-28 wire behavior. |

Here **"supported basis" does not mean production PASS**. It means the need aligns with documented scope; real implementation and testing are still required.

## 6. Protocol Differences to Evaluate by Year Milestone

An MCP Security library depends deeply on the authorization flow and transport protocol. Because MCP has evolved, evaluating by artifact name alone is insufficient.

### 6.1. Milestone 2025-06-18

The **2025-06-18** HTTP authorization spec uses **OAuth 2.0 Protected Resource Metadata** per RFC 9728. Authorization server discovery relies on the protected resource's metadata, requiring an appropriate **401** advertising resource metadata via **WWW-Authenticate**. The MCP Client must use **RFC 8707 resource indicators** when requesting tokens, and the MCP Server must verify **token audience**.

Checkpoints:

- Missing token → HTTP 401 with challenge matching the active version.
- Resource metadata contains valid **authorization_servers**.
- Client discovers AS metadata per standard.
- Authorization/token requests carry **resource** pointing to the MCP Server.
- Access token carries the right issuer/audience/scopes.
- Never pass through tokens issued for another downstream API.

### 6.2. Milestone 2025-11-25

The **2025-11-25** MCP spec retains Protected Resource Metadata with an important change in **discovery**: servers may point clients to metadata via **WWW-Authenticate** or serve a well-known path per rules; clients must implement version-appropriate fallback logic. This milestone also strengthens **OIDC discovery**, adds **Client ID Metadata Documents (CIMD)**, and adds **incremental scope consent**.

This creates a concrete test: **does an older client that only reads `WWW-Authenticate` work against a newer server that only serves well-known PRM?** If not, both sides may claim "OAuth support" yet fail to discover each other.

### 6.3. Milestone 2026-07-28

The **2026-07-28** specification is officially published, no longer merely a proposal. It makes deeper changes to HTTP core and authorization:

- **Stateless core**: removes the **initialize/initialized** handshake and **Mcp-Session-Id** at the new protocol revision level; capability discovery has dedicated paths such as **server/discover** when needed.
- Requests are self-describing with version/client info in metadata.
- HTTP requests carry routing info via **Mcp-Method** and **Mcp-Name** headers where applicable under the new rules.
- Authorization strengthens **issuer validation per RFC 9207**.
- **Dynamic Client Registration (DCR)** is marked **deprecated**, kept for compatibility; **CIMD** is preferred where registration strategy fits.
- Updates cover caching, extension methods, and interoperability.

This is **impossible to ignore** when a library hooks directly into the MCP Java SDK or assumes a legacy session lifecycle. A security module written around legacy `initialize`/`Mcp-Session-Id` must be live-tested before being labeled 2026-07-28 compatible.

**Note:** the **STATELESS** keyword in earlier Spring AI configs **does not automatically mean** support for the 2026-07-28 core protocol. They belong to two different version contexts.

### 6.4. Change Matrix and Matching Tests

| Checkpoint | 2025-06-18 | 2025-11-25 | 2026-07-28 |
|---|---|---|---|
| PRM / RFC 9728 | Mandatory for HTTP authorization per spec. | Retained, adds fallback discovery path. | Retained per updated authorization revision. |
| 401 and metadata location | Relies on `WWW-Authenticate` per version rules. | Header or matching well-known fallback. | Test discovery per 2026 spec; do not extrapolate from older clients. |
| OAuth resource indicator | Verify **resource** in auth/token flow. | Retained. | Retained with related hardening. |
| OAuth client registration | DCR supported as an option. | CIMD introduced as recommended mechanism. | CIMD preferred; DCR deprecated, not necessarily removed. |
| Issuer validation | Normal issuer/token checks. | Per flow and actual library. | Adds strict RFC 9207 requirement on authorization response. |
| Handshake / session | Corresponding `initialize` and session model. | Corresponding `initialize`/session model. | New stateless core; does not rely on `Mcp-Session-Id`. |
| HTTP method headers | Per prior Streamable HTTP contract. | Per that revision's contract. | Verify `Mcp-Method`/`Mcp-Name` per new rules. |
| Passing condition | Wire test on exact revision. | Wire test on exact revision. | Dedicated 2026-07-28 wire tests; never substitute legacy tests. |

Do not read this table as a list of every MCP change; these are **the differences directly affecting security library evaluation**. Always check protocol and SDK changelogs as well.

## 7. Support Evidence Must Be Tiered

When evaluating a library, "it supports feature X" can mean four very different things.

| Level | Name | Evidence | Reliability |
|---|---|---|---|
| **E0** | Guesswork | Based on dependency name, old blog posts, or out-of-context snippets. | Insufficient to adopt. |
| **E1** | Published docs | README/changelog explicitly describes X on that version/tag. | Basis to pilot. |
| **E2** | Source and tests | Implementation and tests exist in the pinned tag. | Better, but may not match your stack. |
| **E3** | Application integration test | Passes against target stack, transport, and identity provider. | Basis for deployment. |
| **E4** | Production validation | Regression suite, telemetry, security review, rotate/revoke/rollback drills. | Basis for long-term operations. |

A library earns **SUPPORTED** in production decisions only when it meets **E3** for critical requirements; **E4** provides stronger assurance for live operations.

### 7.1. Compatibility Matrix Notations

Use four distinct states:

- **DOC**: maintainer documents support; needs verification.
- **TESTED**: application ran tests under defined conditions.
- **UNSUPPORTED**: maintainer states unsupported or proven unsupported.
- **UNKNOWN**: insufficient evidence; **never equals SUPPORTED**.

Example:

~~~text
MCP Security 0.1.x + Spring AI 2.0.x: DOC
MCP Security 0.1.x + Spring AI 1.1.x: UNSUPPORTED per README
Module's WebFlux server OAuth in reviewed README: UNSUPPORTED
WebFlux Origin validation: DOC
Module's Async MCP Client OAuth in reviewed README: UNSUPPORTED
2026-07-28 full protocol compatibility: UNKNOWN until tested
~~~

A team should also record **evidence URL**, **tag/commit**, **test date**, and **owner** so evaluations never degrade into rumor.

## 8. Method for Gathering Version Evidence

You cannot simply read docs on `main` and apply them to an older release. Follow this evaluation sequence:

1. Record **functional requirements** and exact version combination.
2. Record the **MCP specification** needed for target clients/servers.
3. Identify the exact **tag or release** of `mcp-security` to evaluate.
4. Read the **README/changelog/limitations at that exact tag**, not just `main`.
5. Inspect **pom/Gradle module metadata, dependency management, and Java baseline** for that release.
6. Review tests covering OAuth, PRM, Origin, tokens, transport, and startup.
7. Inspect your application's **resolved dependency tree**.
8. Run **compile + integration tests** on the exact Boot/Security/SDK/transport stack.
9. Archive the **compatibility record** and upgrade/rollback plan.
10. Repeat whenever upgrading Spring AI, MCP SDK, security modules, or IdPs.

In this lesson, the YAML manifest below is **team-managed evaluation data**, not a standard Spring AI config file:

~~~yaml
security-compatibility-review:
  review-date: 2026-11-28
  project: warehouse-assistant
  spring-ai-line: "2.0.x"
  mcp-security-line: "0.1.x"
  mcp-protocol-target: "2025-11-25"
  server-runtime: "webmvc"
  client-mode: "SYNC"
  transport: "streamable-http"
  auth-profile: "oauth2-jwt"
  evidence:
    support-branch: "DOC"
    issuer-audience: "PENDING_TEST"
    metadata-discovery: "PENDING_TEST"
    tool-authorization: "PENDING_TEST"
  decision: "PILOT_ONLY"
~~~

Never use this template to claim a release is tested prematurely. Keep **PENDING_TEST** until test results and evidence exist.

### 8.1. Record Actual Classpath and APIs

If a README example uses **McpSyncClient** while your app injects **McpAsyncClient**, flag the gap. If sample code imports a Configurer missing from the resolved tag, treat it as a **binary/source compatibility failure**, not a minor config tweak to skip over.

If your app runs Spring Boot 4 / Spring Security 7 or a Spring AI release newer than the library's documented branch, **never assume compatibility**. Conclude compatibility only after proving linkage, dependency alignment, and runtime behavior.

## 9. Evaluating MCP Server Security

On the server side, an HTTP MCP Server is normally an **OAuth Resource Server** when OAuth authorization is enabled. Not every server is an **Authorization Server**. Server configuration must ensure:

1. Only valid tokens issued for the **exact MCP resource** are accepted.
2. **Issuer, audience, expiry**, and matching claims/roles are verified.
3. HTTP routes, methods, and metadata endpoints are protected per policy.
4. **401/403** and **WWW-Authenticate** are returned per specification.
5. Permissions on **tools/call**, **resources/read**, and **prompts/get** are checked per subject/object.
6. Tokens, stack traces, and raw backend data never leak in tool results.
7. Rate limits, payload budgets, and streaming limits are enforced.

### 9.1. Conditional Boot Starter Example

Per the README, an example release uses these artifacts:

~~~gradle
// ONLY an example of the README version reviewed;
// before copying, verify actual compatible dependencies.
dependencies {
    implementation("org.springaicommunity:mcp-server-security-spring-boot:0.1.14")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
~~~

With example properties:

~~~properties
spring.ai.mcp.server.name=warehouse-inventory-mcp
spring.ai.mcp.server.protocol=STREAMABLE
spring.security.oauth2.resourceserver.jwt.issuer-uri=https://identity.example.internal
~~~

This property combination is **described for the reviewed library branch**, not guaranteed for every Spring AI release or sufficient for full security. Verify:

- `ApplicationContext` actually builds the right **SecurityFilterChain**.
- Missing/invalid tokens never reach handlers.
- Audience is validated, since `issuer-uri` alone **does not guarantee** business audience enforcement in every setup.
- Public metadata/discovery routes are permitted/protected strictly per spec.
- Write tools enforce explicit policies rather than just `authenticated()`.
- Custom filter chains in the app do not **override/skip** the intended chain.

### 9.2. WebMVC vs. WebFlux

In the referenced README:

- **OAuth2 resource server / API key**: documented for **WebMVC**.
- **Origin validation**: documented for both **WebMVC and WebFlux**.

Therefore, for a **WebFlux + OAuth** server, never drop in the dependency and claim safety without a real implementation. Options:

1. Use Spring Security **SecurityWebFilterChain** and reactive JWT validation directly.
2. Write guards for MCP routes, method/object authorization, Origin/Host, and metadata.
3. Test HTTP 401/403/PRM per protocol.
4. Use only the parts of the library backed by evidence, such as Origin validation, avoiding mixing servlet and reactive security filters.

### 9.3. API Keys Do Not Replace OAuth

API keys may suit closed internal systems with dedicated trust boundaries, yet **they do not equal MCP OAuth authorization**. Clients expecting protected resource metadata, authorization server discovery, and user-grant flows cannot treat a static API key as an OAuth access token.

If using API keys:

- Send keys in TLS-protected HTTP headers.
- Never place them in URIs, prompts, or logs.
- Enforce rotation, revocation, scopes, or permission mappings.
- Separate client identity from end users.
- Enforce independent object-level authorization.
- State clearly that this is an **application-specific mechanism**, not claiming full OAuth spec compliance.

### 9.4. Opaque Tokens

Core Spring Security supports opaque token introspection, yet the referenced community module README states **opaque tokens are unsupported** in the documented server security scope—use JWTs. If your enterprise IdP issues only opaque tokens, never assume the community module works just because **Spring Security has built-in introspection**.

You can build a dedicated introspection setup, provided it satisfies PRM, audience, per-request auth, method/tool authorization, and transport security; test it independently.

## 10. Evaluating MCP Client Security

On the client side, security requirements include **finding the Authorization Server**, **client registration**, **acquiring tokens**, **refreshing tokens**, **attaching tokens to the right requests**, and **handling scopes**.

Per the reviewed project README, MCP Client Security supports **McpSyncClient** over HttpClient-based or WebClient-based transports with these flows:

- **authorization_code**: with interactive user login.
- **client_credentials**: machine-to-machine, not representing an end user.
- **hybrid**: uses client identity during discovery/startup and user identity when a user request arrives, per policy.
- **DCR**: supported, and disabled by default in the starter.
- **CIMD**: integration mechanism exists, though docs require manual setup in examples rather than full automatic defaults.
- **Scope step-up**: supports requesting additional scopes when challenged appropriately by the server.

**Do not assume any of these apply to `McpAsyncClient`**, since the reviewed README states client security supports sync clients only.

### 10.1. Choosing the Right Grant Flow

| Scenario | Option to Evaluate | Notes |
|---|---|---|
| `ChatClient` serving logged-in users | `authorization_code` + PKCE per profile. | Token bound to user and exact MCP resource. |
| Internal batch job without user | `client_credentials`. | Application rights only; never impersonate users. |
| Startup needs `tools/list` before user arrives, then `tools/call` per user | `hybrid` or redesigned discovery/registration. | Never let startup app-level tokens run tools on behalf of users. |
| Desktop public client | Authorization code with PKCE, CIMD/pre-registration per spec. | Never embed static client secrets in publicly distributed apps. |
| Async MCP Client | Do not treat the sync module as async-capable. | Pick an implementation with proof or build a tested custom adapter. |

### 10.2. Conditional Sync Client Configuration Example

~~~properties
# Example following the referenced mcp-security README branch.
spring.ai.mcp.client.type=SYNC
spring.ai.mcp.client.initialized=false
spring.ai.mcp.client.streamable-http.connections.inventory.url=https://inventory.example.internal

# Enable DCR only when AS/policy supports it and risks are assessed.
spring.ai.mcp.client.authorization.dynamic-client-registration.enabled=false
~~~

**Never carry these properties into another Spring AI version without verifying property names and types.** Newer versions may use different initialization mechanics (especially MCP protocol 2026-07-28); a client property `initialized=false` does not mean every protocol dropped handshakes.

### 10.3. DCR and CIMD by Protocol Version

The **2026-07-28** spec marks DCR as **deprecated while preserving compatibility**, favoring Client ID Metadata Documents when conditions are met. Thus a community project with DCR does not immediately become useless; however, new designs should:

1. Check the target protocol's **client registration priority**.
2. Check whether the AS supports **CIMD, pre-registration, or DCR**.
3. If using DCR, verify allowed scope, URL validation, auto-registration abuse risks, and issuer policies.
4. If using CIMD, verify client metadata URLs, ownership, TLS, SSRF protections, metadata contents, and auth flow.
5. Test against your target AS, not merely a demo auth server bundled with the same library.

### 10.4. SSRF Risks in OAuth Discovery

An MCP client receives metadata URLs and `authorization_server` URLs from servers that may not be fully trusted. Blindly fetching arbitrary URLs creates **SSRF** risks against localhost, cloud metadata, internal services, or redirect targets.

The README describes a **UrlValidator** for DCR restricting to HTTPS with a dev option to allow loopback. That is helpful, yet **does not replace a comprehensive SSRF assessment**:

- Validate URL/host/scheme and redirect chains.
- Inspect DNS/IP resolution, blocking private/link-local/loopback addresses per policy.
- Allow only approved AS/domains or trusted discovery paths.
- Bound response bytes, timeouts, and redirect hops.
- Never enable HTTP loopback in production just for testing convenience.
- Never send bearer tokens to URLs with the wrong audience.

## 11. Authorization Server: Choosing the Right Role

An OAuth-protected MCP Server **does not have to issue tokens itself**. Standard architectures separate:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as MCP Client / Host
    participant M as MCP HTTP Resource Server
    participant A as OAuth Authorization Server
    U->>C: Request using privileged tool
    C->>M: MCP HTTP request missing token
    M-->>C: 401 + PRM pointer per contract
    C->>M: Fetch Protected Resource Metadata
    M-->>C: authorization_servers
    C->>A: OAuth discovery + client registration/proof
    A-->>C: Authorization endpoints / metadata
    C->>U: Consent / login when required by flow
    U-->>C: Complete authorization
    C->>A: Token request with resource
    A-->>C: Access token for MCP Server
    C->>M: Request with Bearer token
    M->>M: Check issuer, audience, scope, object policy
    M-->>C: MCP result or security error
~~~

The community project provides **mcp-authorization-server** and a starter, which does not mean every team should run a new Authorization Server. If your organization already operates a compatible IdP, configure it to meet the MCP contract and policy.

Questions when evaluating an authorization server module:

- Does the AS publish **RFC 8414/OIDC metadata** for the target revision?
- Does it support **RFC 8707 resource indicators**?
- Does it support **2026-07-28** client registration strategies, especially CIMD?
- Does it enforce **PKCE** and required issuer validation?
- Does it support key rotation, signing key management, token revocation, or equivalent policies?
- Does it support per-tenant identity, consent, and proper auditing?

Never pick an AS merely because a sample generates valid demo tokens. A production AS is an independent security component requiring auditing and operations.

## 12. OAuth Discovery: Where Version Differences Commonly Break Integration

"Client supports OAuth" plus "server supports OAuth" does not guarantee interoperability. Test on the wire.

### 12.1. Challenges and PRM

Example response from a protected MCP Server under a profile using `WWW-Authenticate`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://inventory.example.internal/.well-known/oauth-protected-resource/mcp",
                  scope="stock:read"
~~~

Illustrative Protected Resource Metadata document:

~~~json
{
  "resource": "https://inventory.example.internal/mcp",
  "authorization_servers": [
    "https://identity.example.internal"
  ]
}
~~~

This is a minimal example. Production deployments must use standard-compliant URIs per the negotiated revision, follow discovery/metadata URL rules, and never invent or trust third-party-injected URLs.

### 12.2. Comparing 2025-06-18 and 2025-11-25

Compatibility testing requires at least two server fixtures:

- **Fixture A:** server returns PRM URL inside **WWW-Authenticate** per the 2025-06-18 profile.
- **Fixture B:** server publishes PRM at well-known per the 2025-11-25 fallback; the header may omit `resource_metadata` under that revision's rules.

A client supporting only A cannot be assumed to support B. Compatibility must be proven by **live connection tests**. For 2026-07-28, build dedicated fixtures for the new revision rather than simply swapping the version string in an old request.

### 12.3. Issuer and Authorization-Code Mix-Up

The 2026-07-28 spec emphasizes **RFC 9207 issuer validation** in authorization responses. A client must never obtain an authorization code from a rogue/mismatched issuer and forward it to another token endpoint. Test:

- Metadata issuer matches authorization response issuer.
- Abnormal or mismatched **`iss`** → reject.
- When metadata advertises issuer responses, missing **`iss`** is handled per spec requirement.
- Never leak codes/tokens in logs, unknown URIs, or untrusted endpoints.
- Enforce **`state` + PKCE** throughout the flow.

An MCP Security module implementing OAuth flows or CIMD does not automatically prove full 2026 compliance; run version-matched integration tests.

## 13. Resource Indicators, Audience, and Tool Permissions

This matters even more than getting a clean build.

### 13.1. Tokens Must Be Issued for the Exact Target Resource

Suppose an app connects to two MCP Servers:

~~~text
inventory-mcp: https://inventory.example.internal/mcp
shipping-mcp : https://shipping.example.internal/mcp
~~~

An inventory token must never work at shipping by default. Clients must request tokens bound to the target resource per **RFC 8707**, and the MCP Server must verify the token was **issued for itself**.

Illustrative token request parameters:

~~~text
grant_type=authorization_code
code=<authorization-code>
code_verifier=<pkce-verifier>
resource=https://inventory.example.internal/mcp
~~~

This is a **parameter illustration**, not a complete payload for every token endpoint. Token requests require additional fields depending on the grant and authorization server.

### 13.2. Authorization Header on Every HTTP Request

~~~http
POST /mcp HTTP/1.1
Host: inventory.example.internal
Authorization: Bearer <access-token-for-inventory>
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-11-25
~~~

For **2026-07-28**, requests must also conform to the self-describing structure and **Mcp-Method/Mcp-Name** per the new contract; never use older payloads as 2026 examples.

**Never place Bearer tokens in URI query strings**, log them raw, or forward them to downstream services with a different audience. An HTTP MCP session in legacy protocols never replaces the Authorization header.

### 13.3. Scopes Do Not Replace Object Authorization

A token holding **stock:read** must still be blocked when requesting another tenant's inventory. The **reserve_stock** tool needs its own policy such as **stock:reserve**, checking `warehouseCode`, limits, and idempotency; checking only that the caller is logged in is insufficient.

~~~text
Tool: reserve_stock
Arguments: sku=SKU-18, warehouseCode=HCM, amount=20
Token: stock:read
Outcome: FORBIDDEN — missing write permission

Tool: get_stock
Arguments: warehouseCode=HAN
Token: stock:read, subject belongs to tenant HCM
Outcome: FORBIDDEN — out-of-scope object
~~~

These **403** responses must never trigger circuit-breaker outages or retries with a higher-privilege credential.

## 14. Scope Step-Up and Version-Specific 401/403 Handling

An MCP Server may request additional scopes when a user tries calling a higher-privilege tool. Some MCP auth versions support **incremental authorization** via appropriate challenges.

Conceptual example:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="stock:reserve",
                  resource_metadata="https://inventory.example.internal/.well-known/oauth-protected-resource/mcp"
~~~

The client may initiate an authorization flow for the extra scope if:

1. The protocol revision and client/server libraries support it.
2. An interactive user is present or an authorized grant flow applies.
3. The user is permitted to request that scope; the AS may deny it.
4. The operation has not executed yet or has idempotency/reconciliation.
5. **Re-authorization/retry counts are bounded** to prevent infinite loops.

Never turn **401** into "retry with an admin token." Never preemptively request every scope for a client merely to reduce consent prompts. For write tools, after a timeout or network error, distinguish **UNKNOWN** state before retrying.

### 14.1. DCR and Step-Up Can Be Independent

The community module README notes **DCR is off by default** in Boot auto-config, while **scope step-up** can still operate with pre-registered clients. Never claim "you must enable DCR to use scope step-up." Verify client registration and authorized client manager configuration for your exact version.

## 15. Testing WebMVC, WebFlux, Sync, and Async Boundaries

These tests are frequently missed because API names look similar.

### 15.1. WebMVC Server

With WebMVC, **SecurityFilterChain** handles HTTP requests. An MCP starter may register dedicated endpoints; the filter chain must match exact paths, methods, and order. If a chain permits `/mcp` and delegates tool checks to only a few handlers, verify other methods like `resources/read` or `prompts/get` are not left open.

Questions to verify:

- Are all HTTP requests genuinely credential-checked per policy?
- Do legacy GET/stream/DELETE protocol requests have matching policies?
- Do PRM metadata / public discovery routes enforce exact permissions?
- Is tool/resource authorization placed in services rather than relying on LLM descriptions?
- Is a user with a wrong-audience token rejected before reaching handlers?

### 15.2. WebFlux Server

With WebFlux, use **SecurityWebFilterChain**, reactive authentication contexts, and handlers that never block the event loop. If the community module supports only Origin validation on WebFlux per its README, **Spring WebFlux JWT OAuth must be integrated separately** or use a release with proven support.

Never copy Servlet **HttpSecurity** configs into a reactive server expecting them to work automatically.

### 15.3. Sync MCP Client

A sync client may include OAuth error handlers, transport customizers, and per-request context propagation. In multi-user apps, verify:

- User principals stay accurate across threads and callbacks.
- Startup `tools/list` never accidentally reuses the last logged-in user's token.
- Every MCP Server keeps isolated audiences and credentials.
- Token refreshes and `client_credentials` include the right `resource` parameter.
- Authorization-code callbacks/redirects stay valid when the host sits behind a proxy.

### 15.4. Async MCP Client

If using reactive **McpAsyncClient**, never drop sync-specific error handlers into the pipeline as a shortcut. Ensure the implementation supports:

- Non-blocking auth discovery and token acquisition where compatible.
- Principal context propagation.
- Retries/step-up that never duplicate write-tool requests.
- Proper backpressure, timeouts, and cancellation.
- Token isolation across subscribers and tenants.

If no library meets these needs, **run sync clients inside a controlled boundary** with a dedicated thread pool, or build and test a custom adapter rather than claiming async security is supported.

## 16. Evaluating a Community Project as a Security Dependency

Compiling and running is only half the story. Security libraries require **supply-chain and operational** evaluation.

| Criterion | Evidence to Collect | Decision Impact |
|---|---|---|
| **Maintainers and governance** | Contributors, review ownership, level of Spring AI endorsement. | Long-term maintenance risk. |
| **Release cadence** | Tags, changelogs, hotfixes, and security-issue turnaround. | Delayed-patching risk. |
| **CVEs / advisories** | GitHub advisories, dependency vulnerabilities, disclosure policy. | Production eligibility. |
| **License** | License file at the exact tag, copyright obligations. | Legal compliance. |
| **CI/CD** | Tests, build matrix, published artifacts, and provenance. | Quality and supply-chain evidence. |
| **Dependency tree** | Actual Spring Boot/Security and SDK versions pulled in. | Binary compatibility and transitive CVEs. |
| **Test coverage** | Negative tests for OAuth/Origin/audience/metadata/refresh. | Uncovered security risks. |
| **Backward compatibility** | Breaking changes between 0.0.x and 0.1.x. | Upgrade planning. |
| **Operational hooks** | Logs/metrics, key/token rotation, session cleanup. | Operability. |
| **Architecture scope** | MVC/Flux, SYNC/ASYNC, HTTP/STDIO, JWT/opaque. | Fit for use cases. |

**Never use GitHub stars or download counts as proof of security.** Stars reflect community interest, not verified audience validation, SSRF guards, or race-free token refreshes.

### 16.1. Dependency Conflict Risks

A project may compile yet fail at runtime with linkage errors or altered Spring Security behavior when paired with another BOM. Check for:

- Duplicate auto-configurations or bean definitions.
- Mismatched Spring Security major versions.
- Jackson/Reactor/Netty conflicts.
- Changed signatures on SDK client/server classes.
- Filter chain ordering and implicit defaults.
- Dependencies pinned by the Spring AI BOM or overrides.
- Modules pulling in unwanted transitive dependencies.

When dependency conflicts arise, never force mismatched library versions just to get past compilation. That creates subtle runtime security bugs.

### 16.2. Exit Plan If Community Support Stops

A security module without strong support guarantees needs an exit strategy:

1. Wrap direct usage behind an application **McpSecurityAdapter** interface.
2. Document required behaviors: PRM, token issuer/audience, Origin, tool authorization.
3. Maintain implementation-independent integration tests.
4. Keep the option to swap `mcp-security` for direct Spring Security config or another library.
5. Audit token/config handling so it never depends on deprecated beans with no replacement.

This limits **community-module lock-in**, especially while the MCP protocol evolves rapidly.

## 17. Choosing a Solution: Library, Direct Integration, or Layered Split

Base practical decisions on documented support and risk profile:

| Need | Preliminary Decision | Condition for Production |
|---|---|---|
| WebMVC + JWT + documented Spring AI branch | Pilot the community module. | E3 tests PASS for OAuth, PRM, audience, fine-grained policies. |
| WebFlux server + OAuth | Consider direct Spring Security WebFlux. | Tests for PRM, JWT/issuer/audience, tool/resource auth, Origin validation. |
| Async MCP Client + OAuth | Do not rely on a sync-only module. | Async adapter/toolkit proven by integration tests. |
| Opaque tokens | Build dedicated introspection integration if policy requires. | Explicit JWT/opaque policy, audience/scope tests, and token lifecycle. |
| STDIO local MCP Server | OS sandbox / process permissions are primary defense. | Tests for child process, env, file access, tool authorization. |
| Legacy SSE transport | Do not adopt a module stating unsupported. | Upgrade transport or maintain separate legacy security. |
| MCP protocol 2026-07-28 | Check protocol support in Java SDK and community module. | Self-describing headers, auth discovery/issuer, no session assumptions, conformance PASS. |

**Not every system needs the community MCP Security add-on.** For HTTP servers with focused needs or framework constraints, standard Spring Security can handle authentication/authorization while the app implements version-matched MCP-specific rules. What matters is **never omitting MCP-specific requirements** like PRM or resource indicators.

### 17.1. Do Not Conflate Server Security with Client Security

Suppose `inventory-mcp` uses the server OAuth module while `warehouse-host` uses a separate client OAuth stack; they still must interoperate. The server might return valid PRM while the client lacks discovery fallback, causing failures even though each side uses a library "with OAuth."

Therefore **integration tests must run real client ↔ real server ↔ real or compatible test AS** on the exact protocol revision.

## 18. Minimum Test Suite for the Compatibility Matrix

Every test case must record one of three outcomes: **PASS**, **FAIL**, or **NOT_SUPPORTED/NOT_APPLICABLE**. Never convert skipped tests into PASS.

### 18.1. Test Matrix

| ID | Test Case | Expected Result |
|---|---|---|
| **V01** | Spring AI 2.0.x + mcp-security 0.1.x, exact tag. | Classpath and auto-config initialize; E2/E3 aligned. |
| **V02** | Spring AI 1.1.x + mcp-security 0.1.x. | Do not treat as supported; blocked by compatibility policy. |
| **V03** | Spring AI 1.1.x + mcp-security 0.0.6. | Verify features on exact tag rather than assuming 0.1.x docs. |
| **V04** | WebMVC MCP Server JWT. | Proper 401/403; valid Bearer token reaches handler. |
| **V05** | WebFlux MCP Server with server OAuth module. | Mark unsupported without evidence; never fake PASS. |
| **V06** | WebFlux server Origin validation. | Rejects disallowed Origins per config. |
| **V07** | `McpSyncClient` + HttpClient transport. | Auth flow runs and attaches tokens to every request. |
| **V08** | `McpSyncClient` + WebClient transport. | Auth flow works without losing security context. |
| **V09** | `McpAsyncClient`. | Mark unsupported / PASS only when newer release proves support. |
| **V10** | Legacy SSE transport. | Do not claim support per current README. |
| **V11** | Streamable HTTP and Spring AI STATELESS. | Test each mode and auth boundary independently. |
| **V12** | HTTP request without Bearer token. | 401 before tool handler when endpoint requires auth. |
| **V13** | Wrong-issuer token. | Rejected. |
| **V14** | Valid issuer but wrong audience/resource. | Rejected. |
| **V15** | Expired token / forged signature. | Rejected. |
| **V16** | User with `stock:read` calls `reserve_stock`. | 403; zero side effects. |
| **V17** | HCM user reads HAN tenant document. | Denied at `resources/read`. |
| **V18** | Server uses 2025-06-18 `WWW-Authenticate` PRM. | Client discovery succeeds if target supports it. |
| **V19** | Server uses 2025-11-25 well-known PRM fallback. | Client discovery works if target supports it. |
| **V20** | PRM points to disallowed AS URL or internal redirect. | Client blocks SSRF per policy. |
| **V21** | Authorization code response issuer mismatch. | Client rejects per RFC 9207 when 2026 target requires it. |
| **V22** | Refresh/`client_credentials` token request omits `resource`. | Test catches missing RFC 8707 when profile requires it. |
| **V23** | 403 `insufficient_scope`. | Step-up follows policy, bounded retries, no self-escalation. |
| **V24** | Invalid HTTP Origin/Host. | Rejected per policy, including localhost deployments. |
| **V25** | Valid Session ID with another user's token (older protocol). | No permission/session-binding bypass. |
| **V26** | HTTP MCP 2026-07-28 request. | Verifies new headers, self-describing metadata, no initialize/session assumptions. |
| **V27** | Tool result contains prompt injection. | No privilege escalation from tool output. |
| **V28** | OAuth metadata/cache/refresh after token rotation. | No stale tokens retained; no cross-tenant leaks. |
| **V29** | App with multiple `SecurityFilterChain`s. | `/mcp` and metadata routes never hit out-of-policy `permitAll`. |
| **V30** | Dependency upgrade/rollback. | Test suite PASS with zero silent auth bypasses. |

### 18.2. Sample HTTP Test Without a Real Backend

A core negative test can verify missing tokens:

~~~http
POST /mcp HTTP/1.1
Host: inventory.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-11-25

{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
~~~

**Expectation** for a protected MCP Server: HTTP 401 and a challenge/metadata matching the target protocol, without returning sensitive tool lists. If a system intentionally permits public `tools/list` and guards only `tools/call`, document **that policy explicitly** and test that no bypass can reach write tools; never generalize a protect-everything example to all deployments.

### 18.3. Wrong-Audience Token Test

~~~text
JWT:
  issuer   = https://identity.example.internal
  audience = https://shipping.example.internal/mcp
  scope    = stock:read

Request:
  POST https://inventory.example.internal/mcp

Expected:
  401/invalid_token or matching error per security profile;
  inventory tool handler is never invoked.
~~~

A token from the same issuer can still carry the wrong audience. Checking only signature and issuer is insufficient.

### 18.4. Write-Tool Protection Test

~~~text
User subject: staff-hcm
Token scopes: stock:read
Request: tools/call reserve_stock(warehouseCode=HCM, amount=5)

Expected:
  DENIED per authz policy,
  no database reservation created,
  not retried using an admin credential,
  audit event includes correlation ID without logging token.
~~~

Inspect DB state and external side effects rather than only the HTTP status. For critical write tools, also test idempotency when an MCP request times out and retries.

## 19. Lab: Completing an Evaluation Record and Running a Pilot

Build a small test harness for **warehouse-inventory-mcp** and **warehouse-host** without production data.

### 19.1. Hypothetical Setup

- Server: Spring Boot WebMVC exposing **get_stock** and **reserve_stock** over HTTP MCP.
- Client: Spring AI **McpSyncClient** with both user login and service-to-service jobs.
- Test IdP: supports JWT issuer/audience/scopes.
- Candidate library: a specific tag of **spring-ai-community/mcp-security** matching your Spring AI branch.
- Protocol target: pick **2025-11-25** or **2026-07-28** explicitly; never mix older revision handshakes with new headers.
- Write tool: **reserve_stock** must verify permissions and idempotency.

### 19.2. Steps

1. Record all actual versions: Spring AI, SDK, Boot, Security, `mcp-security`.
2. Pull the README/changelog **at the exact tag** and draft a DOC/UNKNOWN compatibility matrix.
3. If Spring AI is on 1.1.x, check the 0.0.6 line; if 2.0.x, evaluate the 0.1.x line per README.
4. Check WebMVC/WebFlux, SYNC/ASYNC client, and transport.
5. Configure protected resource metadata and OAuth issuer/audience per protocol.
6. Connect the client, run discovery, and acquire tokens.
7. Confirm every HTTP request to the MCP Server carries an appropriate token per profile.
8. Test 401/403, scope step-up, wrong issuer, wrong audience, and expired tokens.
9. Call `reserve_stock` lacking scope or on a wrong tenant; confirm zero side effects.
10. Test malicious metadata URLs and disallowed Origins.
11. Test AS restarts, key rotation, token refresh, and MCP Client reconnects.
12. If targeting 2026-07-28, run dedicated conformance tests for stateless self-describing requests, new headers, and issuer validation.
13. Audit dependencies/vulnerabilities and verify rollback to a vetted baseline.
14. Promote entries from **DOC** to **TESTED** only once integration tests pass.
15. Document **UNSUPPORTED** features explicitly instead of disabling security to make the app run.

### 19.3. Sample Decision Record

~~~yaml
# Team evaluation record, not a direct Spring AI config file.
decision-record:
  candidate: spring-ai-community/mcp-security
  candidate-version: "chosen-tag"
  spring-ai-version: "resolved-version"
  sdk-version: "resolved-version"
  protocol-target: "2025-11-25"
  server-stack: "WebMVC"
  client-mode: "SYNC"
  token-type: "JWT"
  must-have-tests:
    - audience-validation
    - issuer-validation
    - protected-resource-metadata
    - authorization-code-pkce
    - resource-indicator
    - tool-object-authorization
    - origin-validation
  unsupported-features: []
  evidence-level: "E1"
  decision: "PILOT_PENDING_E3"
  rollback-plan: "Use tested Spring Security configuration"
~~~

**Never record evidence-level E3 before tests actually run.** If APIs/SDKs lack support for the 2026 protocol, narrow the target scope by agreement or defer rollout rather than bolting on headers to "look like 2026."

### 19.4. Acceptance Criteria

~~~text
Condition                                             | Met When
------------------------------------------------------+------------------------
Every dependency has version and source evidence      | Yes
README/tag compatibility has no contradictions        | Yes
WebMVC/WebFlux, SYNC/ASYNC, transport explicit        | Yes
2026 protocol not conflated with legacy sessions      | Yes
401/403 and PRM match target revision                 | Test PASS
Token issuer, audience, resource indicator            | Test PASS
Write tools check user/object authorization           | Test PASS
Client refresh and scope step-up cap retries          | Test PASS
Origin/Host and metadata SSRF controlled              | Test PASS
No wrong-audience token passthrough                   | Test PASS
Dependency upgrades have tests and rollback           | Yes
UNKNOWN/UNSUPPORTED never mislabeled SUPPORTED        | Yes
~~~

## 20. Self-Check Questions and Summary

### Question 1

**The project README says 0.1.x targets Spring AI 2.0.x. Can we use 0.1.x on Spring AI 1.1.x just because Maven resolves it cleanly?**

No. **Successful dependency resolution does not prove binary/API compatibility.** The project docs specify the 0.0.6 line for 1.1.x; pick the right tag, check limitations, and run integration tests.

### Question 2

**A WebFlux MCP Server already has Origin validation. Can we conclude OAuth Server Security also works on WebFlux?**

No. The README distinguishes **WebMVC/WebFlux Origin validation** from **WebMVC-only OAuth/API-key** in its documented scope. A reactive security setup requires independent proof.

### Question 3

**An MCP Client supports OAuth, but only on `McpSyncClient`. Can we swap in `McpAsyncClient` without changing security?**

Not by default. Verify error handlers, token acquisition, refresh, context propagation, and transport hooks are async-compatible.

### Question 4

**Does configuring `STATELESS` on a Spring AI server guarantee support for MCP protocol 2026-07-28?**

No. A stateless flag in an older implementation **does not mean** it supports the new stateless-core protocol without handshakes/sessions and with the new HTTP headers.

### Question 5

**Is having Spring Security JWT in the library enough?**

No. You also need **audience/resource validation**, MCP-compliant OAuth discovery, per-tool/object authorization, Origin/Host checks, and request bounds. Valid tokens with the wrong audience must still be rejected.

### Question 6

**DCR is marked deprecated in 2026-07-28. Does that mean every server using DCR is immediately forbidden?**

No. DCR remains for compatibility, though it is no longer the preferred choice for new designs. Check AS support for CIMD/pre-registration and plan migration.

### Question 7

**A library README advertises OAuth2, yet the app has not tested 401/403, PRM, or scope step-up. Can it be marked `PRODUCTION_READY`?**

No. That is only **DOC/E1** evidence. Run integration tests against the exact version, transport, issuer, and user policies to reach **TESTED/E3**.

### Question 8

**If a community module lacks a mandatory requirement, should we temporarily disable auth on `/mcp`?**

No. Use a tested direct Spring Security setup, change architecture/version, or defer the feature. **Missing features never justify leaving endpoints open.**

### Summary

1. **Evaluate MCP Security by version combination**, never by a single version number.
2. **spring-ai-community/mcp-security** is a community project referenced in Spring AI docs that still requires independent verification of support and operational risks.
3. **The referenced README distinguishes 0.1.x for Spring AI 2.0.x and 0.0.6 for Spring AI 1.1.x.**
4. **WebMVC OAuth/API-key**, **WebFlux Origin validation**, **SYNC-only client**, **JWT rather than opaque**, and **legacy SSE unsupported** are the documented limits in the reviewed docs version.
5. **MCP 2025-06-18, 2025-11-25, and 2026-07-28 introduce major authorization/protocol changes**, requiring separate wire tests.
6. **MCP 2026-07-28 removes initialize/Mcp-Session-Id in the new core**; older stateless configurations are not automatically compatible.
7. **Core OAuth security includes PRM, resource indicators, issuer/audience, scopes, PKCE, registration, and SSRF-safe discovery.**
8. **Tool authorization and data access policies must live in handlers/services**, never assuming authenticated HTTP is enough.
9. **Published docs are only one tier of evidence**; production requires real integration and negative security tests.
10. **Maintain a fallback/rollback plan**, especially with community libraries and a fast-evolving protocol.

Applying this workflow lets a **SPRING_AI_MCP** team choose the right security layer for its Spring AI, MCP Java SDK, ChatClient, transport, and real business requirements. The goal is not merely connecting to an MCP Server, but **proving every permission, every OAuth flow, and every supported feature on the exact running versions**.

## 21. References and Keeping Evaluations Current

These links are **reference sources**, not substitutes for checking tags or running application integration tests:

1. [Spring AI Community MCP Security — Repository and README](https://github.com/spring-ai-community/mcp-security): branch matrix, artifacts, server/client/auth-server features, and Known limitations.
2. [Spring AI Reference — MCP Security](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html): Spring AI guide noting evolving APIs and community-driven status.
3. [Spring Blog — Securing MCP Servers with Spring AI (Sept 30, 2025)](https://spring.io/blog/2025/09/30/spring-ai-mcp-server-security/): project introduction context.
4. [MCP Specification — Authorization 2025-06-18](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-06-18/basic/authorization.mdx): protected resource metadata, WWW-Authenticate, and resource indicators.
5. [MCP Specification — Authorization 2025-11-25](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-11-25/basic/authorization.mdx): metadata discovery and OAuth client registration updates.
6. [MCP Specification — Authorization 2026-07-28](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/authorization/index.mdx): updated authorization mechanics.
7. [MCP Official Blog — The 2026-07-28 Specification](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/blog/content/posts/2026-07-28-spec-ga/index.md): stateless core, new headers, security hardening, and changelog.
8. [RFC 9728 — OAuth 2.0 Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728): metadata structure and discovery.
9. [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding access tokens to target resources.
10. [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): validating issuer in authorization responses.

**Long-term practice:** on every Spring AI, MCP SDK, or `mcp-security` bump, update your compatibility record with **date, tag, dependency graph, and test results**. Never copy conclusions from an older version to a new one without verifying OAuth, transport, and tool authorization paths.
