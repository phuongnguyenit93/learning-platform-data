# Resource Indicators and Identifying the Target API

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and then covers authorization code, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and defense against attacks. The knowledge applies to web, mobile, and service applications.

This lesson focuses on the question: **which API is the client requesting an access token to call?** In systems with multiple APIs, explicitly identifying the target resource helps the authorization server issue a token with the appropriate audience and helps the resource server reject tokens issued for other services.

Resource indicators per RFC 8707 provide a standard way for a client to indicate the protected resource where the access token will be used. Learners need to distinguish resource indicator from scope, audience, issuer, and endpoint; know how to select the target API from trusted configuration; understand how the resource server verifies tokens; and recognize risks when a token is used at the wrong API.

The scope is protocol security and general architecture, independent of Java, Spring, or specific frameworks. After this lesson, learners can:

- Explain what a resource indicator is and when it is necessary to specify the target API.
- Distinguish resource URI, scope, audience claim, issuer, and endpoint.
- Describe how to send a resource indicator in authorization requests and token requests.
- Explain how the authorization server binds an access token to the intended resource.
- Verify audience and permissions at the resource server for JWT or opaque tokens.
- Design secure target resource selection for web, mobile, and workload applications.

## 2. Why Must the Target API Be Identified?

Suppose an enterprise application has three APIs:

- Orders API managing orders.
- Payments API processing payments.
- Profile API managing user information.

A user logs in to the application and agrees to let the client read orders. The client receives an access token and sends it to the Orders API. If this token is also accepted by the Payments API merely because the signature is valid or because the token was issued by the same authorization server, the boundary between APIs is broken.

Every access token needs a clear usage boundary. The resource server must know who issued the token, which API it is intended for, whether it is still valid, and what permissions it carries. If the client does not specify the target API, the authorization server may lack sufficient context to restrict the audience; the client can also easily send the token to the wrong service.

An access token may be issued by the same authorization server yet be dedicated to a single API. Having multiple APIs share an issuer does not mean they should accept the same token.

## 3. What Is a Resource Indicator?

A **resource indicator** is a URI identifying a protected resource that the client wants to access. OAuth Resource Indicators for Access Tokens (RFC 8707) defines the **resource** parameter for clients to pass this information in the authorization request and/or token request, depending on the flow and authorization server policy.

For example, a client wants to request permission to read orders from the Orders API:

    resource=https://api.example.com/orders

Or the client wants to access the payments API:

    resource=https://api.example.com/payments

The resource value is the identifier of the target resource. It is usually represented as an absolute URI without a fragment. A resource URI may be an identifier URI for an API or protected resource under the system contract; one should not assume it must be the URL of each individual HTTP endpoint the client will call.

For example, a resource indicator may identify the Orders API at the service level, while the actual request is sent to a route such as **/v1/orders/123**. A resource indicator does not create routes by itself, does not perform DNS lookups, and is not an instruction telling the backend to fetch that URL.

Key point: **a resource indicator is information in the authorization protocol to identify which resource a token is intended for**. It is not an arbitrary URL for the client to send tokens to, nor does it by itself prove the corresponding resource server is trustworthy.

### 3.1. The Resource Parameter per RFC 8707

The client passes the resource indicator using the **resource** parameter. There may be multiple resource values in a single request if the authorization server supports it and policy permits. Each value must follow the URI rules of RFC 8707.

The resource parameter may appear in:

- The authorization request to the authorization endpoint to state the target API right from the permission request and consent step.
- The token request to the token endpoint to specify the resource for the requested access token.
- Both requests if the flow and authorization server require or support binding at both steps.

The client must follow the authorization server's contract. With the authorization code flow, the selected resource must be linked to the authorization transaction; when the token request also needs to specify the resource, the client must send the exact value permitted in the transaction. Do not change the resource during code exchange to try to obtain a token for another API outside the granted scope.

If the authorization server does not support resource indicators, the client must use a mechanism documented by the provider, such as a custom audience parameter. Do not assume all authorization servers understand the resource parameter or map it in the same way.

If the resource indicator is invalid or unacceptable, the authorization server may return an **invalid_target** error per RFC 8707. The client needs to handle errors explicitly rather than dropping the resource parameter and retrying for a token with a broader audience.

## 4. Distinguishing Resource, Scope, Audience, Issuer, and Endpoint

These terms often appear close together, yet serve different functions.

| Component | Question answered | Example |
|---|---|---|
| Issuer (**iss**) | Who issued the token? | **https://login.example.com/tenant-a** |
| Resource indicator (**resource**) | Which protected resource is the client requesting a token to access? | **https://api.example.com/orders** |
| Scope (**scope**) | Which permissions does the client need on that resource? | **orders.read**, **orders.write** |
| Audience (**aud**) | Which intended recipient was the token issued for? | **https://api.example.com/orders** |
| Endpoint | Which specific HTTP address does the client send the request to? | **https://api.example.com/orders/v1/items** |
| Client ID (**client_id**) | Which application is requesting permissions? | **orders-web-client** |

### 4.1. Resource Indicator and Scope

Resource indicator selects the **target API**; scope describes the **required permissions on that API**.

For example:

    resource=https://api.example.com/orders
    scope=orders.read

This request means the client wants an access token intended for the Orders API and needs permission to read orders. If the client needs to update orders, it can request an appropriate scope such as **orders.write**, if the authorization server and API define that permission.

Scope does not identify the target API by itself. Two APIs may both use the scope string **read**, yet the actual meaning and permissions differ by resource. Therefore, the system needs to clearly define which API a scope belongs to, and the resource server must apply its own policies.

Overly broad scopes should not be requested to avoid access errors. Request the exact permissions needed for the feature and let the resource server check permissions on each resource and each action.

### 4.2. Resource Indicator and Audience

Resource indicator is information sent by the client to indicate the resource to access. Audience is an attribute of the token issued by the authorization server to indicate the intended recipient of the token. In a JWT access token, audience is typically represented by the **aud** claim.

The authorization server can use the resource indicator to decide the access token's audience. However, the client must not assume every provider maps the two values identically; it must follow the issuer's contract and inspect the actual issued token.

The resource server must verify that the audience includes that API itself per the agreed identifier. If a token intended for the Orders API is sent to the Payments API, the Payments API must reject it even if the token has a valid signature and is unexpired.

### 4.3. Resource Indicator and Issuer

Issuer identifies the authorization server or OpenID Provider issuing the token. Resource indicator identifies the protected resource the token targets. One issuer can issue tokens for multiple resources; one resource can accept tokens from one or more trusted issuers per policy.

Do not take a resource URI to arbitrarily infer an issuer. Nor should the issuer be treated as the audience of every API. Clients and resource servers need separate trust configurations for issuers, resources, and the relationships between them.

### 4.4. Resource Indicator and Endpoint

A resource URI can represent an API at the service level, while an endpoint is a specific HTTP address used to make a request. A resource URI is not necessarily a URL the client must fetch. Calling the API still relies on trusted service endpoint configuration and routing mechanisms.

Do not take an endpoint from token contents or user-supplied parameters and automatically send a bearer token there. Nor does a resource indicator replace TLS, hostname verification, or egress policies.

## 5. Authorization Code Flow with Resource Indicator

Suppose a user wants an application to read orders. The client has trusted configuration:

- Issuer: **https://login.example.com/tenant-a**
- Orders resource: **https://api.example.com/orders**
- Required scope: **orders.read**
- Redirect URI: **https://app.example.com/oauth/callback**

The client initiates an authorization code flow with PKCE. Illustrative request:

    GET /authorize?
      response_type=code
      &client_id=orders-web-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
      &scope=openid%20orders.read
      &resource=https%3A%2F%2Fapi.example.com%2Forders
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &code_challenge=BASE64URL_CHALLENGE
      &code_challenge_method=S256

The authorization server authenticates the user, handles consent, and applies grant policies. If approved, the server returns an authorization code to the redirect URI. The client verifies state before proceeding.

At the token endpoint, the client exchanges the code. Depending on issuer policy, the resource may be sent again in the token request:

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &code_verifier=CODE_VERIFIER
    &resource=https%3A%2F%2Fapi.example.com%2Forders

A confidential client authenticates itself using its registered method; a public client does not use a client secret and relies on PKCE to bind the code. The authorization server verifies the code, client, redirect URI, verifier, resource, and consent before issuing tokens.

Diagram:

    Client             Authorization server            Orders API
       |                         |                           |
       |-- authorize + resource ->|                           |
       |   + scope + PKCE         |                           |
       |                         |                           |
       |<-- authorization code --|                           |
       |                         |                           |
       |-- code + verifier ------>|                           |
       |   + resource (if needed)|                           |
       |                         |                           |
       |<-- access token ---------|                           |
       |   audience=Orders API   |                           |
       |                         |                           |
       |-- Bearer access token -------------------------------->|
       |                         |              check aud,    |
       |                         |              scope, policy |
       |<------------------------- data if allowed -----------|

The diagram illustrates the meaning of the flow. Access token format, how resource maps to audience, whether resource is sent in the token request, and consent policies depend on the authorization server.

## 6. Audience Binding and Access Token Verification

A resource indicator only provides protective value when both the authorization server and resource server enforce resource binding. The client cannot decide the audience claim inside a token on its own; the authorization server issues tokens per policy.

### 6.1. JWT Access Tokens

If the access token is a JWT, the resource server needs to check at least:

1. Signature is valid using keys fetched from a configured trusted issuer.
2. Algorithm is in an allowlist; do not accept disallowed algorithms or **none**.
3. **iss** matches an issuer trusted by the API.
4. **aud** includes the identifier of the API/resource server receiving the request.
5. **exp** is still valid and **nbf**, if present, has reached its valid time; handle clock skew within a small margin.
6. Scope, role, or business permissions satisfy the requested endpoint and action.
7. Other binding claims such as tenant, subject, client, or confirmation claims are checked if required by API policy.

Do not accept a token merely because its payload can be decoded. Do not skip audience checks because the API and authorization server belong to the same organization. Do not use an ID token in place of an access token.

For example, a token has:

    iss = https://login.example.com/tenant-a
    aud = https://api.example.com/orders
    scope = orders.read

The Orders API can proceed to verify signature, expiration, and the **orders.read** permission. The Payments API must reject this token because the audience is not intended for the Payments API, even though both trust the same issuer.

### 6.2. Opaque Access Tokens

OAuth does not require access tokens to be JWTs. With opaque tokens, the resource server typically calls a configured trusted introspection endpoint to query token status and information.

The resource server needs to check:

- The token is active according to the introspection response.
- The issuer or authorization server belongs to the trust configuration.
- Audience or resource matches the current API if the response/mechanism provides that field.
- Scope, client, subject, and expiration per policy.
- The token has not been revoked or expired per the status returned by the authorization server.

Do not parse an opaque string to guess the audience. If the introspection mechanism does not provide enough information to determine which API the token is for, the token issuance contract or resource server verification method must be adjusted.

### 6.3. Audience Does Not Replace Authorization

Audience determines where the token is used; scope and policies determine which actions the token permits. A token with the right audience can still lack sufficient permissions.

For example, a token intended for the Orders API that only has **orders.read** is not permitted to update or delete orders. The API may also need to check the order owner, tenant, order state, and business rules. A matching audience should not be treated as the final allow decision.

## 7. One Client Accessing Multiple APIs

An application can call multiple resource servers. There are two common design approaches:

- Request separate tokens for each API/resource. Each token has a narrow audience and scope, helping limit impact if a token is compromised.
- Request a token for multiple resources in one request if the authorization server supports it and there is a clear business reason. In that case, one must understand exactly how the server handles multiple resource indicators and token audience.

For new systems, prefer per-API tokens when APIs have different security boundaries or owners. Avoid issuing a single bearer token capable of calling every API just to reduce the number of token requests.

Example:

| Feature | Resource indicator | Scope | Token sent to |
|---|---|---|---|
| View orders | **https://api.example.com/orders** | **orders.read** | Orders API |
| Update orders | **https://api.example.com/orders** | **orders.write** | Orders API |
| View payments | **https://api.example.com/payments** | **payments.read** | Payments API |
| View profile | **https://api.example.com/profile** | **profile.read** | Profile API |

Do not send the same access token to every API out of habit. The client needs to know which token belongs to which resource and select the token based on the API being called. The resource server must verify its own audience to detect misdirected requests.

### 7.1. When Calling Downstream Services

Suppose the Orders API needs to call the Inventory API to check stock. It should not simply forward the raw access token intended for the Orders API to the Inventory API if that token lacks the appropriate audience.

Options to consider:

- The Orders API uses its own workload identity to obtain a token intended for the Inventory API.
- Use OAuth Token Exchange per policy if user context needs to be propagated and the authorization server supports it.
- Design an API gateway or service identity so that each hop has credentials with the right audience and least privilege.

In all cases, tokens for downstream services need to clearly reflect the represented subject, calling client/workload, target audience, and granted permissions. Do not turn a broadly scoped token into a shared credential across all services.

## 8. Protected Resource Metadata and API Discovery

RFC 9728 defines **OAuth 2.0 Protected Resource Metadata**. A resource server can publish metadata so clients learn information about the protected resource, authorization servers that can protect it, and certain related capabilities.

Metadata may contain fields:

| Field | Meaning |
|---|---|
| **resource** | Protected resource identifier |
| **authorization_servers** | List of issuers/authorization servers designated by the resource |
| **scopes_supported** | Scopes supported by the resource |
| **bearer_methods_supported** | How the resource accepts bearer tokens |
| **resource_signing_alg_values_supported** | Token signing algorithms supported by the resource per metadata |
| **resource_documentation** | Documentation about the resource |
| **resource_policy_uri** | Policy of the resource |
| **resource_tos_uri** | Terms of service of the resource |
| **dpop_bound_access_tokens** | Info on support for DPoP-bound access tokens |
| **tls_client_certificate_bound_access_tokens** | Info on support for TLS client-certificate-bound tokens |

Protected Resource Metadata differs from Authorization Server Metadata and OIDC Provider Configuration:

| Metadata type | Which component it describes? | Purpose |
|---|---|---|
| OIDC Provider Configuration | OpenID Provider | Publishes issuer, authorization endpoint, token endpoint, JWKS, and OIDC features |
| OAuth Authorization Server Metadata (RFC 8414) | Authorization server | Publishes endpoints and OAuth capabilities |
| OAuth Protected Resource Metadata (RFC 9728) | Resource server | Publishes resource info and authorization servers that can protect that resource |

Resource Metadata can help clients discover the appropriate authorization server when the client only knows the resource. However, this metadata does not create trust on its own. The client must still verify the metadata source, resource identifier, listed issuers, and endpoints according to trust policy. Do not take arbitrary URLs from metadata and send tokens there.

### 8.1. Discovery Is Not a Permission Check

Metadata states which authorization server may protect a resource and which scopes are supported. It does not prove the user has consented, the client has been granted that scope, or the current token has access rights.

After discovery, the client must still request tokens via a valid OAuth/OIDC flow. The resource server must still verify tokens and apply policies. Discovery only helps find configuration information; it does not replace authorization.

## 9. Selecting Resources Safely

### 9.1. Obtain Resources from Trusted Configuration

Clients should obtain resource indicators from application configuration, a service registry, or verified metadata. For example, the "View Orders" feature is mapped to the Orders API in the application's configuration.

Do not take resources directly from:

- User-controlled query parameters or fragments.
- Unauthenticated HTTP headers, request bodies, or message queues.
- Unchecked URLs in import files, QR codes, or deep links.
- Unverified JWT claims or headers.
- An endpoint returned by another service without a trust policy.

If a user selects a tenant or service, the application needs to map that selection to a registered and permitted resource for the tenant. Do not turn user-entered strings into a resource indicator and send it directly to the authorization server.

### 9.2. Validate URIs and Resource-Issuer Relationships

When receiving a resource URI from a registry or metadata:

- Validate the URI against system syntax and policies.
- Preserve the resource identifier per contract; do not arbitrarily strip paths or normalize in a way that merges two distinct resources into one.
- Associate the resource with issuers permitted to protect it.
- Identify valid scopes for the resource.
- Determine actual API endpoints from separate trusted configuration.
- If metadata or a resource URI changes, require an update and re-verification process.

Do not assume every resource URI shares the same origin as the issuer. One authorization server can issue tokens for multiple APIs across different hostnames. Trusted relationships must be established via verified configuration and metadata.

### 9.3. Handling Disallowed Resources

If the client requests a resource outside its registered scope or the authorization server rejects the target, the client needs to halt the flow and display a controlled error. Do not automatically drop the resource parameter, substitute another API, or request a broader audience.

The resource server must also reject tokens missing an audience, having the wrong audience, or having an untrusted issuer. Do not "test" a token across multiple APIs to find where it is accepted.

## 10. Risks of Misidentifying the Target API

| Risk | How it occurs | Mitigation |
|---|---|---|
| Token substitution | A token intended for API A is sent to or accepted by API B | Check **aud** at each resource server |
| Confused deputy | A gateway/service uses its own credentials to perform actions exceeding the caller's permissions | Bind subject, client, audience, scope, and delegation policy |
| Over-broad audience | One token is accepted across multiple unnecessary APIs | Separate tokens per resource, narrow audience, least privilege |
| Scope confusion | Same scope name has different meanings across APIs | Define scopes per resource; check in API context |
| SSRF via resource URL | Backend fetches a user-supplied URL or uses it for discovery | Resource registry, URL validation, egress policy, and do not arbitrarily fetch resource indicators |
| Token leakage | Bearer token is sent to the wrong host/endpoint | Endpoints from trusted configuration; TLS; do not follow redirects to other hosts |
| Cross-tenant access | One tenant's token or resource is used for another tenant | Bind tenant, issuer, audience, and subject; partition caches/policies |
| Token replay | Bearer token is copied and reused within its lifetime | Short-lived tokens, storage/transport protection, DPoP or mTLS where appropriate |

A bearer token is a credential: anyone holding the token can use it within the permissions it allows if there is no sender-constraining mechanism. Restricting audience reduces the usage scope, but does not prevent a stolen token from being replayed at the right target API. Combine token protection, short lifetimes, rotation/revocation, and DPoP or mutual TLS when appropriate.

## 11. Applying by Architecture

### 11.1. Web App with Backend

The backend typically manages the authorization code flow and tokens for multiple APIs. There should be a registry mapping features to corresponding resource URIs, scopes, and endpoints. The backend requests a token for the exact API before calling that API; do not use a single token for the entire system if APIs have distinct permission boundaries.

The backend must verify token issuer and audience if it acts as a resource server itself; when calling another API, the target API must verify the token independently. Do not forward the Authorization header to hosts outside configuration.

### 11.2. Single-Page Application

An SPA is a public client, typically using authorization code with PKCE. The list of target APIs and resource indicators should be configured alongside the application or retrieved from a trusted backend. Do not allow JavaScript to send bearer tokens to URLs provided by users or external content.

When calling multiple APIs, the SPA needs to select access tokens according to the corresponding resource and scope. If using a Backend for Frontend, the BFF can manage tokens server-side and only provide sessions to the browser; the BFF must still maintain clear resource/API mappings and not send tokens to disallowed endpoints.

### 11.3. Mobile/Native Applications

Native applications use authorization code with PKCE via the system browser. Resource indicators should come from application configuration or verified metadata. When calling APIs, the application selects the token for the right resource, sends it over TLS, and stores credentials in the OS secure storage.

Do not let deep links or QR codes alter the target API and cause the app to send tokens to an untrusted server. If the app supports multiple tenants or APIs, the resource-issuer-scope mapping must be verified and updated in a controlled manner.

### 11.4. Services and Workloads

Workloads typically use client credentials or workload identity to request an access token for a specific API. A resource indicator helps state the target resource explicitly; the token should have the right API audience and minimal permissions for the job.

When service A calls service B, service B verifies the token intended for itself. If user context needs to be passed, use an appropriate delegation/token exchange mechanism and preserve subject, actor, audience, and permission limits. Do not forward service A's token to service B just because both trust the same issuer.

## 12. Resource and Audience Design Workflow

1. **List protected resources.** Identify which APIs, gateways, or services actually validate access tokens.
2. **Identify each resource.** Choose stable, unique URIs per system contract; specify tenant or environment if needed.
3. **Associate resources with issuers.** Determine which authorization servers are permitted to issue tokens for that resource.
4. **Define scopes per resource.** Describe required actions and permissions; avoid vague or shared contextless scope names.
5. **Select endpoints separately.** Store actual API addresses in trusted configuration; do not infer endpoints from resource URIs or request inputs.
6. **Request tokens for the right target.** Use the resource parameter per RFC 8707 if supported by the issuer; verify the returned token has the right audience.
7. **Verify at the resource server.** Check issuer, audience, signature/status, expiration, scope, and business policies.
8. **Test wrong targets.** Send an Orders API token to the Payments API, wrong-tenant tokens, missing-scope tokens, and expired tokens; all must be rejected.

## 13. Implementation Checklist

- [ ] Each protected resource/API has a clear and stable identifier.
- [ ] Resource indicators are retrieved from trusted configuration or a registry.
- [ ] Arbitrary resource URIs are not accepted from query strings, headers, payloads, QR codes, or unverified tokens.
- [ ] Resource, scope, audience, issuer, and endpoint are distinguished in documentation/configuration.
- [ ] Clients request only minimal scopes for the resource being accessed.
- [ ] Authorization server supports the resource parameter per RFC 8707 or has a documented alternative contract.
- [ ] Authorization requests and token requests use resources consistently per issuer policy.
- [ ] Clients verify that the actual token is issued for the expected audience.
- [ ] Resource servers verify issuer, audience, expiration, signature/status, and permissions.
- [ ] Opaque tokens are checked via introspection or a trusted status mechanism; do not decode/guess contents.
- [ ] Tokens per API are separated when security boundaries differ.
- [ ] Service-to-service calls have dedicated audiences and workload identities; do not forward tokens to wrong targets.
- [ ] Resource and authorization server metadata are verified; discovery is not treated as a trust anchor.
- [ ] Bearer tokens do not appear in URLs, logs, or requests sent to disallowed hosts.
- [ ] Tests exist for rejecting tokens with wrong audience, wrong tenant, missing scope, expired, and revoked states.

## 14. Practice Exercises

1. A system has Orders API, Payments API, and Profile API. Propose resource URIs and scopes for each API; explain why a single access token with a broad audience should not be shared.
2. A client sends **resource=https://api.example.com/orders** yet receives a token with the Payments API audience. Identify the component that must reject it and steps to investigate configuration.
3. Two APIs both use the **read** scope. Analyze why identical scope names do not mean equivalent permissions and how to define contextual scopes.
4. An SPA receives an API URL from a query parameter and sends an access token to that URL. State the risks and redesign it using a resource registry.
5. Orders API calls Inventory API. Compare obtaining a dedicated workload token versus token exchange with delegation context.
6. A resource server uses opaque tokens. Build an introspection checklist including active, audience/resource, scope, expiration, and issuer.
7. An application only knows a resource URI and wants to discover the authorization server. Explain the role of Protected Resource Metadata per RFC 9728 and trust verification steps.

## 15. Key Terms to Remember

| Term | Meaning |
|---|---|
| Protected resource | An API or resource protected by an access token |
| Resource indicator | A URI identifying the protected resource the client wants to access |
| Resource parameter | The **resource** parameter per RFC 8707 |
| Scope | Permissions or group of actions requested/granted |
| Audience (**aud**) | The intended recipient of a token |
| Issuer (**iss**) | The authorization server or OpenID Provider issuing a token |
| Endpoint | An HTTP address performing a specific function |
| Resource server | The component protecting an API and verifying access tokens |
| Introspection | Mechanism for querying the authorization server about token status |
| Protected Resource Metadata | Metadata of a resource server per RFC 9728 |
| Token Exchange | Mechanism for exchanging a security token for another token per policy |
| Sender-constrained token | A token bound to the key or certificate of the presenting party |

When a client requests an access token, clearly identify **which API the token is for**, **what it is permitted to do on that API**, and **which conditions the resource server will check**. Resource indicators help state the target API in the OAuth flow; audience binding and permission checks at the resource server enforce that boundary when the token is used.
