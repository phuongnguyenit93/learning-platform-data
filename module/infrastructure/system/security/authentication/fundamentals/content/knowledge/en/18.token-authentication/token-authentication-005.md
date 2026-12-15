# Token Audience — Binding Tokens to the Intended Recipient

> **Chapter:** Token authentication  
> **Topic:** Token audience  
> **Scope:** Security Authentication Fundamentals — token verification, distinguishing issuer/subject/client/resource, scoping tokens per receiving API, preventing token substitution and confused deputy in multi-service systems.

## Learning Objectives

After this lesson, you can:

1. Explain **audience (`aud`)** as who or which service is allowed to receive and use a token.
2. Distinguish `iss`, `sub`, `aud`, `client_id`, `scope`, and `azp` claims in JWT/OAuth 2.0/OpenID Connect contexts.
3. Design resource servers to verify audience alongside signature, issuer, expiration, token type, and permissions.
4. Identify token substitution, confused deputy, cross-service token reuse, and mistaking ID tokens for access tokens.
5. Design dedicated audiences per API or resource, handle gateways/microservices, and prevent unintended token scope expansion.
6. Build a test suite proving a token intended for API A cannot be used to call API B.

## 1. What is Token Audience?

**Audience** indicates that a token is issued for use by one or more specific recipients. In JWT, the standard **`aud`** claim represents the intended recipient of the token. The resource server must verify that it is itself in the permitted audience before accepting the token.

For example, a system has two APIs:

- **orders-api** handles orders;
- **payments-api** handles payments.

An access token issued to call `orders-api` should not be accepted at `payments-api` merely because the JWT signature is valid and the token has not expired. If the token specifies `orders-api` as the audience, `payments-api` must reject it.

**Audience limits where a token can be used.** It is part of the trust boundary and helps reduce the risk of a stolen or misrouted token being used at another service.

### Why is audience needed?

Without audience checks, a resource server might accept tokens issued for a different application or API. This creates risks such as:

- Using a web application's ID token to call an API;
- Using an access token intended for API A at API B;
- Using a staging token in production;
- Passing a token from another tenant or resource to an unauthorized service;
- Tricking a privileged service into using another client's token.

A valid signature only proves the token was signed by a corresponding key and its contents have not been modified after signing. It **does not prove the token is intended for the API receiving the request**.

## 2. Distinguishing Related Claims and Concepts

These claims often appear together yet carry different meanings:

| Claim/concept | Question answered | Example |
| --- | --- | --- |
| **iss — issuer** | Who issued the token? | `https://identity.example.com` |
| **sub — subject** | Which principal is the token about? | `user-42` or a service principal |
| **aud — audience** | Which recipient is the token issued for? | `https://orders-api.example.com` |
| **client_id** | Which OAuth client requested the token? | `warehouse-web` |
| **azp — authorized party** | Which client is designated as the authorized party in the relevant OIDC context? | `warehouse-web` |
| **scope** | What permissions were requested or granted to the client/subject? | `orders.read` |
| **exp** | When does the token expire? | Unix timestamp |
| **nbf** | Before when must the token not be accepted? | Unix timestamp |
| **iat** | When was the token issued? | Unix timestamp |

Do not substitute one claim for another. `client_id` is not audience; one client can request tokens for multiple resources. `scope` describes permissions, but does not fully identify which API may receive the token. `sub` identifies the subject, not which API is authorized to use the token.

### Illustrative JWT Access Token Example

`````````json
{
  "iss": "https://identity.example.com",
  "sub": "service-inventory-sync",
  "aud": "https://orders-api.example.com",
  "client_id": "inventory-worker",
  "scope": "orders.read",
  "iat": 1795323600,
  "exp": 1795324500
}
`````````

The payload above is only an example to illustrate semantics. Never accept a token simply by decoding JSON. The resource server must verify the signature and apply the appropriate token rules.

## 3. `aud` in JWT: Single or Multiple Audiences

Per JWT structure, `aud` can be:

- A single audience identifier string;
- An array of audience identifier strings.

Example:

`````````json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "https://orders-api.example.com"
}
`````````

Or:

`````````json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": [
    "https://orders-api.example.com",
    "https://reports-api.example.com"
  ]
}
`````````

The resource server must check whether its own audience appears in the allowed audience set according to policy. Matching must follow exact configured identifiers; never use substring matching, arbitrary wildcards, or checks like "contains the word api."

### Should Multiple Audiences Be Issued in One Token?

Issue multiple audiences only when the token is genuinely designed to be received by a set of resource servers and policy permits it. If a token can call both `orders` and `reports`, a single leaked token copy expands the blast radius to both services.

In many architectures, **one token per resource server or a well-defined resource set** is easier to scope and investigate. Avoid putting every API into `aud` just to avoid requesting new tokens.

## 4. How Must Resource Servers Verify Audience?

A resource server should not merely check "does the JWT have a valid signature." At minimum, it must verify:

1. The token has a format and type accepted by the API;
2. The signature is valid using trusted keys from the configured issuer;
3. `iss` matches the issuer the API trusts;
4. `aud` includes the current resource server/API itself;
5. `exp`, `nbf`, and time bounds are satisfied;
6. Subject/client and scope match the endpoint;
7. Token/account/credential status is not revoked per the system's mechanism;
8. Required claims per the active token profile are present and properly typed.

### Suggested Verification Sequence

`````````mermaid
flowchart TD
    A["Receive bearer token"] --> B["Check token format and type"]
    B --> C{"Valid signature?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D{"Trusted issuer?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Audience contains current API?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Valid expiration and status?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Scope / subject / tenant authorized?"}
    G -- "No" --> X
    G -- "Yes" --> H["Allow next authorization step"]
`````````

Internal implementation order may vary, but no mandatory condition may be omitted. Checks should be performed using a trusted JWT/OAuth/OIDC library rather than writing custom signature verification or token-parsing algorithms.

### Pseudocode

`````````
validateAccessToken(token, currentApi):
    claims = verifySignatureAndDecodeWithTrustedIssuerKeys(token)
    require(claims.iss in currentApi.trustedIssuers)
    require(currentApi.identifier in normalizeAudience(claims.aud))
    require(tokenTypeIsAccepted(token, currentApi.policy))
    require(not expired(claims.exp))
    require(not beforeNotBeforeTime(claims.nbf))
    require(subjectAndClientAreAllowed(claims, currentApi))
    require(requiredScopesPresent(claims.scope, currentApi.endpoint))
    require(accountAndCredentialStateAllows(claims.sub))
    return AUTHENTICATED_PRINCIPAL(claims.sub, claims.client_id)
`````````

This is pseudocode illustrating the verification layers, not an implementation library. `normalizeAudience` must properly handle string or array types per standards and policy; never turn audience into wildcards or fuzzy matching.

## 5. Token Substitution and Confused Deputy

**Token substitution** occurs when a token valid in one context is presented in another context and mistakenly accepted. A common cause is a resource server failing to check audience or accepting too many token types.

**Confused deputy** occurs when a privileged service is tricked into using its credentials or authority on behalf of an unauthorized principal. An overly broad or unverified token audience can enable this flaw.

### Example: ID Token Used as an Access Token

An OIDC ID token is issued to inform the client of a user authentication event. An access token is issued to access a resource server. If an API accepts an ID token simply because its signature is valid, the API confuses a token meant for the client with a token meant for the API itself.

Example:

1. `web-client` receives an ID token with audience `web-client`.
2. The frontend sends the ID token to `payments-api`.
3. `payments-api` only checks signature and `exp`, skipping `aud` and token type checks.
4. The API accepts the token and processes the request.

This is a design flaw. `payments-api` must require an access token issued specifically for itself and verify the access token profile/claims per policy.

### Example: Token Intended for API A Forwarded to API B

- `orders-api` receives a token with `aud=orders-api`;
- An attacker copies the token and sends it to `admin-api`;
- `admin-api` verifies the same issuer and signature but does not check audience;
- The token is accepted outside its original intended target.

Strict `aud` verification prevents tokens from being replayed across unintended resource servers.

## 6. Audience and OAuth 2.0 Resource Servers

OAuth 2.0 distinguishes **client**, **authorization server**, and **resource server**:

- The client requests access;
- The authorization server verifies the grant/principal and issues an access token;
- The resource server receives the token and enforces permissions.

A client should not unilaterally dictate audience by sending an arbitrary string and expecting the authorization server to accept it. The authorization server must verify whether the resource/audience is permitted for that client, grant, user, tenant, and policy.

### Resource Indicators

OAuth includes **Resource Indicators (RFC 8707)**, allowing a client to specify the resource for which an access token is requested. The authorization server can use that resource info to issue a token bound to the corresponding resource, depending on support and deployment policy.

General example:

`````````http
POST /oauth/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=inventory-worker&
client_secret=[redacted]&
resource=https%3A%2F%2Forders-api.example.com&
scope=orders.read
`````````

This is an illustrative example; actual client authentication and parameters depend on the grant, client type, and authorization server configuration. Clients cannot assign audiences in already-issued tokens; **the authorization server decides the claims and the resource server enforces them**.

### One Token for Multiple Resources

If a client needs to call multiple APIs, options include:

- Requesting separate access tokens for each resource;
- Using an API gateway/resource facade defined as a single audience, where the gateway routes internally per policy;
- Using a multi-audience token if the system supports it and the blast radius has been explicitly assessed.

Avoid issuing a broad-audience token for every microservice merely to reduce token-endpoint calls. Doing so weakens boundaries between services and gives a leaked token a much larger blast radius.

## 7. Audience in OpenID Connect

OIDC uses ID tokens to convey information about an authentication event to the client. In an ID token:

- `iss` identifies the OpenID Provider;
- `sub` is the stable identifier of the user within the issuer's scope;
- `aud` identifies the client ID or clients permitted to receive the ID token;
- `azp` may identify the authorized party in relevant cases, especially when audience has multiple values or per OIDC rules.

The client must validate the ID token per OIDC, including issuer, audience, expiration, signature, and `nonce` when used in the corresponding flow. When multiple audiences are present, the client must apply OIDC's `azp` rules.

**An ID token is not an access token.** An ID token proves authentication info for the OIDC client; an access token is used to call resource servers. Never pass an ID token to an API as if it were a bearer token with the right audience.

### Illustrative Distinction

`````````json
{
  "id_token": {
    "iss": "https://identity.example.com",
    "sub": "user-42",
    "aud": "warehouse-web",
    "nonce": "n-0S6_WzA2Mj"
  },
  "access_token": {
    "iss": "https://identity.example.com",
    "sub": "user-42",
    "aud": "https://orders-api.example.com",
    "scope": "orders.read"
  }
}
`````````

Both payloads only illustrate roles. Real tokens must be verified per their issuance profile and protocol; security cannot be inferred from field names or JSON examples alone.

## 8. Audience and Token Type: Avoiding Cross-JWT Confusion

A system may use several kinds of JWTs:

- OIDC ID tokens;
- OAuth access tokens;
- Internal service-to-service JWTs;
- Password reset or email verification JWTs;
- Session or transaction approval JWTs.

If these tokens share the same signing key and a resource server only verifies the signature, one token type can be misused in another context. This is a form of **cross-JWT confusion**.

### Mitigation Measures

1. **Dedicated audience:** bind each token type to its exact recipient.
2. **Clear issuer/purpose:** avoid using the same ambiguous issuer/purpose across all flows where separation is possible.
3. **Explicit token type:** check `typ` or token profile per the standard in use; do not rely solely on arbitrary headers.
4. **Distinct claim profiles:** give each token type its own required claims and validation rules.
5. **Key separation when appropriate:** use separate keys or trust configurations for tokens with different purposes.
6. **Endpoint separation:** login, recovery, and resource APIs must not share indiscriminate token acceptance logic.

For example, a password reset token should only be accepted at the recovery endpoint, with an appropriate audience and purpose, short lifetime, single-use semantics, and binding to the specific account. Never let that token call data-reading APIs merely because its signature is valid.

## 9. Audience in API Gateway and Microservices Architectures

In microservices systems, explicitly decide whether tokens are verified at the gateway, at each resource server, or both.

### Gateway Model

- The client receives a token whose audience is the API gateway.
- The gateway verifies issuer, audience, expiration, and scope.
- The gateway routes to backend services per policy.
- Downstream services may receive gateway-verified identity over a trusted internal channel or continue verifying tokens.

If a service trusts headers such as `X-User-Id` on Internet requests without verifying that the gateway stripped/overwrote those headers and secured the internal channel, attackers can spoof principals.

### Per-Service Token Model

- The client or gateway requests a token specifically for `orders-api`;
- The token is issued with `aud=orders-api`;
- `orders-api` independently verifies the token and scope;
- The token cannot be reused at `payments-api`.

This model establishes clear boundaries, though it may increase token requests or require token exchange between services.

### Token Exchange

In some architectures, service A needs to call service B on behalf of a user. Instead of forwarding a token whose audience is A, the system can use **token exchange** to obtain a new token with audience B and limited scope. Service B verifies the new token as one issued for itself.

Token exchange is not automatically safe if the authorization server issues overly broad tokens or skips verifying subject/actor. Bindings must cover:

- Subject (the represented user or workload);
- Actor/client performing the exchange;
- Target resource/audience;
- Scopes permitted to be forwarded;
- Delegation policy and lifetime;
- Audit linkage between the original token and exchanged token without storing raw tokens.

## 10. Multi-Tenant Systems and Audience

Audience identifies the resource server, **not automatically which tenant a principal may access**. A multi-tenant API usually needs additional checks for tenant context and resource permissions.

Example token with:

`````````json
{
  "iss": "https://identity.example.com",
  "sub": "service-reporting",
  "aud": "https://reports-api.example.com",
  "scope": "reports.read",
  "tenant_id": "tenant-42"
}
`````````

`tenant_id` is meaningful only if the issuer embeds that claim under a trusted policy and the resource server checks it against the actual resource. Never trust a tenant ID injected into the request by a client or unverified self-asserted claims.

### Verification Conditions

- Audience matches the API;
- Subject/client is permitted to operate within the tenant;
- Tenant claim comes from a trusted source and matches the scope;
- Resource belongs to the corresponding tenant;
- Scope suffices for the action;
- Account/service principal is still active;
- Permissions have not been revoked under current policy.

A token with the right `reports-api` audience but the wrong tenant must still be rejected. Audience is a necessary condition, not a substitute for tenant-level authorization.

## 11. Audience and Token Revocation

Audience restricts where a token can be used, but does not revoke the token itself. If a token is stolen, an attacker can still use it at the designated resource server until it expires or is blocked by a revocation mechanism.

Strategies that can be combined:

| Mechanism | Role | Limitation |
| --- | --- | --- |
| Short access token TTL | Limits how long a leaked token can be abused | Does not block immediately |
| Opaque token + introspection | Resource server queries active status and metadata | Depends on network and authorization server availability |
| JWT denylist/revocation event | Blocks specific revoked tokens, subjects, or keys | Requires propagation and cache management |
| Account/session version | Compares token against current version | Requires version lookup at enforcement points |
| Sender-constrained token | Binds token to client key/principal when supported | Increases key and client management complexity |

Audience must still be verified even when using introspection or sender-constrained tokens. Each mechanism addresses a different part of the risk.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only signature and `exp` | Tokens intended for other APIs are accepted | Verify `aud` strictly |
| Using the same audience for all APIs | A single token can move across multiple resources | Scope audiences per resource or defined resource set |
| Accepting ID tokens as access tokens | Confuses client-intended tokens with API-intended tokens | Distinguish token type/profile and audience |
| Using `client_id` instead of `aud` | Confuses the calling client with the receiving resource | Validate each claim per its exact semantics |
| Matching audience by substring | Malicious audiences can bypass loose checks | Perform exact matching per policy |
| Trusting `aud` sent by client outside the token | Attacker self-asserts the recipient | Trust claims only inside signature-verified tokens |
| Valid token audience without checking scope | Principal invokes privileged actions | Enforce separate per-endpoint/resource authorization |
| Gateway validates then trusts Internet headers | Identity headers can be spoofed | Strip/overwrite headers, secure internal hops, and verify source |
| Forwarding token A to service B | Token substitution/confused deputy | Use token exchange or dedicated-audience tokens |
| Recovery tokens accepted at data APIs | Cross-JWT confusion | Dedicated purpose/audience/type and separate endpoints |
| Broad audience to reduce token requests | Expands blast radius when a token leaks | Grant only needed resources |

## 13. Design Scenario: Shared Token for Orders and Payments

An e-commerce platform has:

- `web-store` as the OAuth client;
- `orders-api` to read and update orders;
- `payments-api` to issue refunds;
- `identity-provider` issuing access tokens.

Initially, the authorization server issues tokens with audience `commerce-platform`, and both APIs accept that audience. The token has scopes `orders.read` and `payments.refund`.

A token is extracted from browser logs. An attacker can use the token to call both APIs while it remains valid.

### Analysis

1. Overly broad audience: the token is accepted by multiple resource servers.
2. Combined scopes cover both order reading and refunds, increasing blast radius.
3. Token saved in browser logs creates a bearer credential leak risk.
4. If the payments API does not require step-up or separate transaction confirmation, the attacker can abuse refund permissions.

### Redesign

1. Authorization server issues a dedicated access token for `orders-api` with `orders.read` or required permissions.
2. When a refund is needed, the client requests a token intended for `payments-api` with appropriate scope and step-up policy.
3. `payments-api` verifies `iss`, `aud`, token type, `exp`, subject/client, scope, and account status.
4. API enforces permissions per transaction and tenant boundaries; does not rely on scope alone.
5. For service-to-service flows, use token exchange or client credentials with explicit principal/actor/resource.
6. Revoke tokens or sessions upon detecting compromise; monitor requests after the revocation timestamp.
7. Redact tokens from logs, tracing, and browser telemetry.

### Expected Outcome

- Order tokens cannot call payments;
- Payment tokens do not automatically grant permission to call orders;
- Valid-audience tokens with wrong scopes are still denied;
- Valid-audience/scope tokens for disabled accounts are still blocked;
- ID or recovery tokens cannot substitute for access tokens;
- Every decision is audited with request ID, subject/client, and key ID without logging raw tokens.

## 14. Acceptance Test Suite for Audience

| Case | Input | Expected outcome |
| --- | --- | --- |
| **Correct audience** | Access token with `aud` matching the API | Proceed to remaining checks |
| **Wrong audience** | Token for API A calling API B | Reject |
| **Missing audience** | JWT lacking `aud` in a required profile | Reject |
| **Array audience** | `aud` is an array containing the exact current API | Pass audience condition if policy permits |
| **Substring trick** | `aud` contains a similar substring but no exact match | Reject |
| **Wrong issuer** | Signature appears valid but issuer is untrusted | Reject |
| **ID token substitution** | ID token sent to resource API | Reject |
| **Wrong token type** | Recovery/session JWT sent to data API | Reject |
| **Insufficient scope** | Valid audience but missing required scope | 403 or reject per policy |
| **Wrong client** | Client not authorized to request resource | Authorization server denies issuance or API rejects |
| **Wrong tenant** | Valid audience but tenant mismatches resource | Reject |
| **Expired token** | `exp` in the past | Reject |
| **Not-yet-valid token** | `nbf` in the future | Reject |
| **Revoked token** | Token/subject revoked | Reject per revocation mechanism |
| **Token exchange** | Token A exchanged for audience B with allowed scope | B accepts new token with right audience; Token A rejected at B |
| **Gateway header spoofing** | Client sends `X-User-Id` or identity headers | Gateway strips/overwrites; backend ignores client values |
| **Multi-audience token** | Token has multiple audiences | Accepted only if resource and policy explicitly allow |

Tests must run directly against the resource server, not merely against the token endpoint or frontend UI.

## 15. Auditing and Monitoring Token Audience

When investigating token misuse, you need to know which resource a token was issued for and which API received it. Logs should record verified metadata:

| Field | Purpose |
| --- | --- |
| `iss` or issuer ID | Identify issuing source |
| `sub`/principal reference | Principal represented by the token |
| `client_id`/authorized party | Client requesting or using the token |
| Normalized `aud` | Designated target resource |
| Token type/profile | Distinguish access tokens, ID tokens, and business tokens |
| Scope/authorization result | Requested permissions and decision |
| `jti` or token reference | Correlate tokens if available and permitted by policy |
| Request ID/trace ID | Link logs between gateway and resource server |
| Resource server ID | Actual API receiving the token |
| Reason code | Wrong issuer, audience, scope, expiry, revocation, or type |

Never log raw tokens, `Authorization` headers, or private keys. If logging `jti`, consider privacy and retention; not every system needs to log all claims.

### Operational Metrics

- **Audience mismatch rate:** requests rejected due to audience mismatch / total tokenized requests in the measurement window.
- **Cross-resource token rejection:** count of tokens sent to resources not in their audience.
- **Wrong token type rejection:** count of ID tokens/recovery tokens or wrong-profile JWTs sent to resource APIs.
- **Multi-audience token inventory:** count of tokens/profiles with multiple audiences and associated resources.
- **Token exchange success/failure:** track target token issuance and policy errors.
- **Post-revocation accepted request:** requests still accepted after a revocation becomes effective.

A high audience mismatch rate may indicate misconfigured clients, broken token exchanges, or probing behavior. Correlate deployments and request origins before concluding an attack.

## 16. Implementation Checklist

- **Resource identity:** Does each API have a clear, stable, unambiguous audience identifier?
- **Issuer:** Does the resource server trust only configured issuers and verify with the right keys?
- **Audience:** Is `aud` verified strictly, handling strings/arrays properly without arbitrary wildcards?
- **Token type:** Are access tokens, ID tokens, recovery tokens, and internal tokens distinguished?
- **Claims:** Are `sub`, `client_id`, `azp`, `scope`, `exp`, and `nbf` interpreted with exact semantics?
- **Authorization:** After audience passes, are scope, role, tenant, and resource permissions checked?
- **OAuth/OIDC:** Does the authorization server control resources; are clients prevented from altering claims; do RPs validate ID tokens per OIDC?
- **Microservices:** Are tokens scoped per API; do token exchange/delegation have policies and audits?
- **Revocation:** Are mechanisms in place to block leaked tokens, disabled accounts, and compromised keys?
- **Gateway:** Are client-supplied identity headers stripped/overwritten; are internal hops authenticated and authorized?
- **Audit:** Are issuer, subject/client, audience, resource server, reason code, and request ID logged without raw tokens?
- **Testing:** Have wrong, missing, array, substring audiences, ID token substitution, tenant mismatches, and token exchanges been tested?

### Self-Check Questions

1. How does `aud` differ from `client_id`?
2. Why might a token with a valid signature still be rejected by the current API?
3. Can an ID token with `aud` set to a web client be sent to a resource API? Why or why not?
4. When does a multi-audience token increase blast radius?
5. Why does `scope` not replace `aud`?
6. How does token exchange help when service A calls service B on behalf of a user?
7. If the audience is right but the tenant claim is wrong, how must the API handle it?
8. Which fields should appear in audit logs to investigate token substitution without storing bearer tokens?

## Conclusion

**Audience binds a token to the specific resource server or resource group permitted to receive it.** Resource servers must verify `aud` alongside issuer, signature, token type, expiration, subject/client, scope, and current status. Audience verification prevents tokens intended for one API from being moved to another, reducing ID token substitution and confused deputy risks. Across OAuth/OIDC, microservices, and multi-tenant systems, audience must be explicitly designed from the authorization server down to every enforcement point; tenant and resource permissions must still be verified separately. A token should carry only the recipient scope and permissions needed for its purpose, limiting blast radius if compromised.
