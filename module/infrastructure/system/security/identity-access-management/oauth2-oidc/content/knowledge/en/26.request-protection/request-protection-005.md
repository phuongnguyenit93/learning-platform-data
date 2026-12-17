# Resource Indicators and Target API Binding

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and then explore authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, and revocation. This lesson focuses on how a client specifies the target API when requesting an access token, enabling the authorization server to issue a token appropriate for the resource server to be accessed.

OAuth 2.0 Resource Indicators are standardized in RFC 8707. The `resource` parameter allows a client to indicate the protected resource for which the access token is being requested. This is part of least-privilege design: which API a token is meant for must be explicitly specified, and the API receiving the token must check whether the token was truly issued for it.

The principles in this lesson apply across all languages, frameworks, and providers. Not every authorization server supports Resource Indicators; you must check system capabilities and policies before implementing.

## Problem: Valid Token, Different API

Suppose an application needs to access two services:

- Orders API managing orders.
- Billing API managing invoices and payments.

If the authorization server issues an access token with overly broad usability, multiple APIs might inadvertently accept that same token. This increases the blast radius if a token leaks, scopes are misconfigured, or one service is compromised. A valid JWT signature only shows that the token was signed by the corresponding issuer and has not been altered; it does not prove the token was intended for the API receiving the request.

Resource Indicators allow the client to explicitly state the target API when requesting a token. The authorization server can use that information to apply token issuance policies, restrict audience, and bind the token to the appropriate resource. The resource server continues checking audience or equivalent binding mechanisms before accepting the token.

## What Is a Resource Indicator?

A Resource Indicator is an identifier of the protected resource the client wants to access. In OAuth, the client passes this identifier using the `resource` parameter in the authorization request or token request as supported by the authorization server. The value is an absolute URI and must not contain a fragment.

Example:

```text
resource=https://api.example.test/orders
```

This URI identifies the Orders API within the OAuth system. It does not necessarily have to be the URL of a specific endpoint, does not mean the client will call that exact URI to fetch data, and is not a URL that the authorization server needs to access. Use a stable identifier agreed upon among client, authorization server, and resource server.

A resource indicator typically represents a protected resource or logical API. Do not accept an arbitrary URL entered by a user or supplied by an untrusted request. The authorization server must check whether the requested resource is valid and whether the client is permitted to request tokens for that resource.

## Distinguishing Resource, Scope, and Audience

These three concepts are related but answer different questions:

| Concept | Question | Example |
|---|---|---|
| Resource Indicator (`resource`) | Which API or resource does the client want the token for? | `https://api.example.test/orders` |
| Scope (`scope`) | Which permissions does the client want to exercise on that resource? | `orders.read orders.update` |
| Audience (`aud`) | Which recipient(s) was the token issued for? | `https://api.example.test/orders` |

Resource Indicator is an input to the token request. Audience is information inside the token or introspection result that the resource server uses to determine whether the token is meant for it. The two values may be identical by design, but you must not assume every provider maps them the same way.

Scope describes permissions. The scope `orders.read` does not by itself state whether the token is meant for the Orders API or another API. A token with valid scope but the wrong audience must still be rejected by the API. Conversely, the right audience without sufficient scope also does not authorize the operation.

For example, a client may request:

```text
resource=https://api.example.test/orders
scope=orders.read
```

This expresses the intent to receive a token for the Orders API with read permission on orders. The authorization server still decides whether to issue the token based on client, user, consent, grant, policy, and allowed permissions.

## Resource Indicators in the Authorization Code Flow

For web or native apps, the client typically uses Authorization Code Flow with PKCE. The Resource Indicator can be sent in the authorization request to explicitly specify the target API right at the authorization request step.

Abbreviated authorization request example:

```http
GET /authorize?
  response_type=code&
  client_id=web-client&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&
  scope=orders.read&
  resource=https%3A%2F%2Fapi.example.test%2Forders&
  code_challenge=<S256-challenge>&
  code_challenge_method=S256&
  state=<random-state>
```

In this example, the client requests order-reading permission for the identified resource. The authorization server authenticates the user, checks whether the client is permitted to request that resource, handles consent, and issues an authorization code per policy. The client must still verify `state` upon callback and use the corresponding `code_verifier` when exchanging the code.

At the token endpoint, the client sends the authorization code along with the verifier. RFC 8707 also defines using the `resource` parameter in token requests and refresh token requests. How `resource` interacts across the authorization request, token request, and granted authorization must follow the authorization server's rules; if the client specifies `resource` at the token or refresh step, the server must check that the resource falls within the grant's allowed scope and client policy. Do not arbitrarily switch to another API and assume old permissions still apply.

Illustrative token request example when the authorization server supports Resource Indicators at the token endpoint:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-client&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&
code_verifier=<original-verifier>&
resource=https%3A%2F%2Fapi.example.test%2Forders
```

This is a protocol example. Public clients do not send a client secret; confidential clients authenticate using their registered method. Specific token endpoints and resource policies depend on the authorization server.

## Token Issuance Flow by Resource

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant RS as Orders API
    C->>AS: Authorization request: scope + resource + PKCE
    AS->>AS: Authenticate user, consent, check client/resource
    AS-->>C: Authorization code
    C->>AS: Token request: code + verifier (+ resource if used)
    AS->>AS: Verify grant and determine audience/resource
    AS-->>C: Access token for Orders API
    C->>RS: API request with access token
    RS->>RS: Verify issuer, audience, expiry, and scope
    RS-->>C: Accept or reject request
```

Resource Indicators do not replace PKCE, `state`, token verification, or permission checks. They supplement the flow with destination information so the authorization server and resource server can enforce clearer access bindings.

## What Must the Authorization Server Validate?

The authorization server should not issue a token merely because a client sends a `resource` string. The server needs to:

1. Check that the resource URI is a valid absolute URI without a fragment.
2. Determine whether the resource is in the supported resource list or policy.
3. Verify that the client is allowed to request that resource.
4. Check user grant, consent, scope, and permission limits applicable to the resource.
5. Bind the access token to the approved resource according to the token format and issuance policy.
6. When receiving `resource` in a token request or refresh request, verify the request remains within the grant's bounds and does not unintentionally escalate privileges.
7. Reject unsupported resources, resources not requested by the client, or resources not allowed by the grant.

A resource URI is a logical identifier, not an instruction for the authorization server to fetch the URL or call that host. Never automatically use this value as a fetch URL, webhook, or introspection target; doing so can create SSRF or cause the server to access unintended resources.

If the client sends multiple `resource` parameters, the authorization server must apply a clear policy for multiple protected resources. Some systems may reject multi-resource requests or issue tokens specifically; others may allow a token covering multiple resources. The client must not assume the outcome unless documented by the authorization server.

## How Does the Resource Server Verify Tokens?

The resource server must determine its own resource identifier from trusted configuration. Never take an API identifier from an incoming request header or arbitrary client-sent parameter and use it as the criterion to accept a token.

For JWT access tokens, the resource server typically checks:

- Valid signature using the issuer's trusted key and an allowlisted algorithm.
- `iss` matches the configured issuer.
- `aud` contains the current resource server identifier or a policy-permitted audience. Per the JWT format, `aud` can be a string or an array; the verification library must handle the data type properly and match the exact identifier.
- `exp`, `nbf`, and relevant time conditions.
- Scope or permissions sufficient for the operation being performed.
- Additional policy claims such as client, subject, token type, or sender constraint if the system uses them.

A token with a valid signature whose `aud` is intended for the Billing API must not be accepted by the Orders API. Having two APIs trust the same issuer does not mean they should accept each other's tokens.

For opaque access tokens, the resource server can use introspection via trusted configuration. Beyond `active` status, it must check audience or equivalent resource information if provided by the authorization server and required by policy. Never treat `active=true` as sufficient if the token is not meant for the called API.

Conceptual verification logic example:

```text
token = receiveBearerToken(request)
claims = verifyTokenUsingTrustedIssuer(token)

require(claims.iss == configuredIssuer)
require(audienceContains(normalizeAudience(claims.aud), configuredResourceId))
require(tokenIsCurrentlyValid(claims))
require(requiredScope in tokenScopes(claims))

processOrdersRequest()
```

Function names and structure are illustrative only. `normalizeAudience` represents handling `aud` as a string or array depending on library and token format. In actual implementations, use a vetted access token verification library and apply audience rules according to the token format and authorization server contract. In OIDC, the ID token's `aud` identifies the client receiving the authentication result; it is not an API resource indicator.

## Binding Tokens per API

In a multi-API architecture, each API should have a stable resource identifier and its own audience policy. Example:

| API | Resource Indicator | Example Scopes |
|---|---|---|
| Orders API | `https://api.example.test/orders` | `orders.read`, `orders.update` |
| Billing API | `https://api.example.test/billing` | `billing.read`, `billing.pay` |
| Profile API | `https://api.example.test/profile` | `profile.read`, `profile.update` |

A client should request a token only for the API it is about to call. If the application needs to call the Orders API and then the Billing API, it may need two access tokens with different audiences. Do not forward a token meant for the Orders API to the Billing API simply because both tokens are issued by the same authorization server.

Binding audiences per API helps:

- Reduce impact if an access token leaks at one service.
- Limit misuse of tokens across APIs sharing the same issuer.
- Allow each resource server to enforce separate scopes and policies.
- Support log analysis and incident investigation per target resource.
- Reduce coupling across APIs when permissions or token lifecycles change.

If an API gateway fronts multiple backend services, clearly identify which resource server the token actually targets. The gateway can act as the resource server at the outer boundary; internal services should have downstream authorization mechanisms and not implicitly trust a token merely because a request came from the gateway.

## Resource Indicators with Refresh Tokens

When a client uses a refresh token to request a new access token, RFC 8707 allows sending `resource` in the refresh token request if supported by the authorization server. This is useful when the client needs an access token for a resource already permitted by the grant.

A refresh token is not a license to arbitrarily expand privileges. The authorization server must check whether the requested resource falls within the grant and applicable policy. The client should request only the scopes and resources needed for the current task, while handling errors if the authorization server rejects the resource.

Illustrative example:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
client_id=web-client&
refresh_token=<refresh-token>&
resource=https%3A%2F%2Fapi.example.test%2Fbilling
```

The example is only valid when the Billing API is within the scope of the grant and the authorization server supports this usage. Never log refresh tokens or put them in URLs. If the server issues a new access token, the client must use the token strictly for the granted resource and the resource server still verifies audience.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing `resource` with `scope` | Knows permissions without binding the target API. | Specify resource and scope as two independent dimensions. |
| Thinking a valid JWT signature is enough | An API might accept a token intended for another service. | Check the audience of the specific API receiving the request. |
| Using one shared audience for all APIs | A token leaked at one API can be used at other APIs. | Define distinct resource identifiers and issue per-API tokens where appropriate. |
| Client sends user-supplied arbitrary resource | May request tokens for unintended resources. | Use a configured resource allowlist and validate at the authorization server. |
| Treating resource URI as a URL for the server to fetch | Can cause SSRF or unintended outbound connections. | Treat resource as a logical identifier, not a fetch target. |
| Requesting multiple resources without understanding policy | Token may be rejected or broader than intended. | Request only needed resources and confirm AS behavior. |
| Using refresh token to request a resource outside the grant | Can create the misconception that refresh tokens allow privilege escalation. | Authorization server must verify the grant; client handles rejection safely. |
| Resource server checks only `active=true` | Opaque token is active but may be meant for another API. | Check audience/resource per introspection contract. |
| Using ID token for APIs | Confuses OIDC authentication token with access token. | Use access tokens for resource servers; ID tokens are for OIDC clients. |

## Implementation Checklist

- [ ] Confirm the authorization server supports Resource Indicators per RFC 8707.
- [ ] Define stable resource URIs for each protected resource/API.
- [ ] Clients send only configured resources required for the task.
- [ ] Scopes describe permissions; resources describe target APIs; do not conflate the two concepts.
- [ ] The authorization server validates client, resource, grant, consent, and scope before issuing tokens.
- [ ] Resources sent in token/refresh requests match the grant and AS policy.
- [ ] Access tokens are bound to audience/resource per the issuance contract.
- [ ] Resource servers verify issuer, signature/status, audience, expiration, and scope.
- [ ] APIs reject tokens with valid signatures whose audience is meant for another API.
- [ ] Opaque tokens are introspected at a trusted endpoint with audience/resource checked if present.
- [ ] Never use resource URIs as fetch URLs or accept them from untrusted input.
- [ ] Test per-API tokens, multi-resource requests, refresh tokens, and out-of-grant resources.
- [ ] Never log access tokens, refresh tokens, authorization codes, or sensitive data.

Resource Indicators allow a client to clearly state which API an access token is requested for; audience binding allows an API to confirm a token is truly intended for it. Combining resource, scope, PKCE, and token verification at the resource server reduces misdirected token usage and narrows the impact if credentials are compromised.
