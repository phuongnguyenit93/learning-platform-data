# OAuth 2.0 Token Exchange under RFC 8693

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and understand authorization code, PKCE, scope, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and defense against attacks in web, mobile, and service applications.

This lesson covers OAuth 2.0 Token Exchange under RFC 8693. This mechanism allows a client to send an existing security token to the authorization server and request another token suitable for a new usage context, such as a different audience, a narrower scope, or a more explicitly represented actor identity.

Token Exchange frequently appears in multi-service systems: an API receives a token from a user and then needs to call a downstream API on the user's behalf; a gateway needs to exchange an external token for an internal token; or a workload needs to exchange an assertion from a trusted environment for an access token targeting a specific resource.

After this lesson, learners will be able to:

- Explain the purpose of Token Exchange and distinguish it from refresh token, client credentials, and authorization code grants.
- Identify `subject_token`, `actor_token`, `subject_token_type`, `actor_token_type`, and `requested_token_type`.
- Distinguish impersonation from delegation.
- Understand the role of `act` and `may_act` in JWTs.
- Restrict the new token by audience/resource, scope, lifetime, and policy.
- Design an on-behalf-of workflow across services without losing user context.
- Verify incoming tokens, authenticate the client, and protect the newly issued token.
- Prevent confused deputy, token substitution, privilege escalation, and credential leakage.

The scope covers general protocol and security architecture for web apps, BFFs, mobile apps, API gateways, workloads, and distributed systems. Do not use guidance specific to Java, Spring, or Spring Security.

## 2. What Problem Does Token Exchange Solve?

An access token is typically issued for a specific resource server and a specific set of permissions. When service A calls service B, the original token might:

- Have an audience intended for API A, not API B.
- Have a scope too broad for the operation service B needs to perform.
- Represent a user, while service B needs to know both the user and the acting service.
- Have been issued by an external system, whereas internal APIs only accept tokens from the internal authorization server.
- Have a different format or trust domain than the token supported by the downstream API.

You should not forward the original token unchanged to every service. Doing so can lead to the token being used with the wrong audience, over-broad privilege propagation, and allowing a compromised service to use the token in many places.

Token Exchange allows a client to ask the authorization server to issue a new token based on an accepted incoming token. The authorization server validates the incoming token, client, actor, and target; it then applies policy to decide whom the new token can represent and where it can be used.

Example:

1. Alice logs in to the application and receives an access token intended for `portal-api`.
2. `portal-api` needs to call `orders-api` to read an order.
3. The original token does not have `orders-api` as its audience.
4. `portal-api` sends the incoming token to the token endpoint using Token Exchange.
5. The authorization server verifies the token and the client, then issues a new token with audience `orders-api` and scope `orders.read`.
6. `portal-api` calls `orders-api` using the new token.

The new token can preserve Alice as the subject and record `portal-api` as the actor if the delegation model is used. As a result, downstream services can check both the user identity and the acting service.

## 3. Token Exchange Is an OAuth Grant

RFC 8693 defines Token Exchange as an OAuth 2.0 extension grant type:

    urn:ietf:params:oauth:grant-type:token-exchange

The client sends a request to the authorization server's token endpoint. This is a transaction between the client and the authorization server; the end user does not necessarily need to open a browser or interact directly at the time of exchange.

Token Exchange does not automatically:

- Log the user into the application.
- Replace the OIDC Authorization Code Flow.
- Create an RP session or OP session.
- Grant new user consent.
- Guarantee that the new token has the same permissions as the incoming token.
- Guarantee that every authorization server supports every type of subject/actor token.

The authorization server must support this grant and clearly define which clients are allowed to use it, which incoming token types are accepted, which targets can be requested, and which policies apply.

## 4. The Concepts of Subject and Actor

Token Exchange distinguishes two important roles:

- **Subject:** the user, workload, or entity whose permissions are being represented.
- **Actor:** the client or service performing the action on behalf of the subject.

For example, Alice is the subject; `order-gateway` is the actor when the gateway calls `orders-api` on Alice's behalf.

A request may carry:

| Component | Meaning |
|---|---|
| subject_token | Security token describing the subject or subject context |
| subject_token_type | Type of token sent in `subject_token` |
| actor_token | Token identifying the actor if the actor needs to be explicitly specified |
| actor_token_type | Type of token sent in `actor_token` |
| Client authentication | Verification of the client requesting the exchange |

`subject_token` is required. `subject_token_type` is also required. `actor_token` is optional; if an actor token is sent, `actor_token_type` must be sent.

If `actor_token` is not sent, the authorization server may still identify the actor from client authentication or internal policy. Do not assume that the absence of `actor_token` means there is no actor; you must understand the authorization server's model.

The subject and actor can be two different entities or the same entity depending on the use case. The crucial point is that the authorization server must accurately determine who is being represented and who is performing the action.

## 5. Impersonation and Delegation

Token Exchange can support two different authorization models.

### 5.1. Impersonation

In impersonation, the actor performs actions under the subject's identity. The new token represents the subject, and downstream services typically process the request as if the subject were acting directly.

Example: an internal administration system has an operations support service allowed to impersonate a user account in an approved workflow.

Risks:

- Downstream services might not know which service actually initiated the action.
- Audit logs might only record the subject, losing track of the actor.
- An actor with broad impersonation privileges can exceed the user's permissions.

If impersonation is used, there must be clear authorization policies, actor auditing through a trusted channel, and restrictions on targets/scopes/duration. Do not grant impersonation privileges merely because a client holds a valid subject token.

### 5.2. Delegation

In delegation, the actor retains its own identity and acts on behalf of the subject. The new token can represent both the subject and the actor so the resource server knows who is being represented and who is executing the call.

Example:

- Subject: `user:alice`
- Actor: `service:order-gateway`
- Resource: `orders-api`
- Scope: `orders.read`

`orders-api` can verify whether Alice has permission to read the order while recording the gateway as the service that called the API.

Delegation generally fits microservice chains that need to preserve user context. However, the actor claim does not grant permissions by itself; the resource server must still enforce policy and check scope, audience, tenant, and object ownership.

### 5.3. Comparison

| Criterion | Impersonation | Delegation |
|---|---|---|
| Primary identity represented in token | Subject | Subject and actor |
| Does the actor have a distinct identity in the token? | Usually not represented as a separate actor | Can be represented via `act` |
| Does downstream know who is acting? | May only see the subject without external audit | Can see both subject and actor |
| Prominent risks | Loss of actor trail, overly broad impersonation rights | Complex delegation chains, uncontrolled actor chains |
| Required controls | Strict impersonation policy and separate auditing | Delegation policy, actor trust, and chain limits |

Do not choose a model purely for convenience. Determine the audit requirements, subject permissions, actor permissions, and verification capabilities of downstream APIs.

## 6. Request Parameters under RFC 8693

A Token Exchange request typically includes the following parameters:

| Parameter | Required? | Meaning |
|---|---|---|
| grant_type | Yes | Must be the token-exchange grant URN |
| subject_token | Yes | Incoming token representing the subject |
| subject_token_type | Yes | Token type identifier of the subject token |
| actor_token | No | Incoming token identifying the actor |
| actor_token_type | When `actor_token` is present | Token type identifier of the actor token |
| requested_token_type | No | Type of token the client wants to receive |
| audience | No | Desired target audience |
| resource | No | Desired resource identifier per the resource indicators mechanism |
| scope | No | Desired permissions on the new token |

The authorization server may support a subset of token types, audiences, resources, and scopes. The fact that a client sends a value does not mean the server must accept that value.

### 6.1. Example Request

Example of a gateway exchanging Alice's token for a token intended for the Orders API:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Authorization: Basic BASE64(client_id:client_secret)
    Content-Type: application/x-www-form-urlencoded

    grant_type=urn:ietf:params:oauth:grant-type:token-exchange
    &subject_token=SUBJECT_ACCESS_TOKEN
    &subject_token_type=urn:ietf:params:oauth:token-type:access_token
    &actor_token=GATEWAY_IDENTITY_TOKEN
    &actor_token_type=urn:ietf:params:oauth:token-type:jwt
    &requested_token_type=urn:ietf:params:oauth:token-type:access_token
    &audience=orders-api
    &scope=orders.read

This is an illustrative example. The client authentication method, subject/actor token types, audience, and scope must match the actual registration and policy. Do not send a client secret if the client uses another authentication method such as `private_key_jwt` or mTLS.

### 6.2. Token Type Identifiers

RFC 8693 defines URN-formatted token type identifiers. Common values include:

| Token type | Identifier |
|---|---|
| Access token | urn:ietf:params:oauth:token-type:access_token |
| Refresh token | urn:ietf:params:oauth:token-type:refresh_token |
| ID token | urn:ietf:params:oauth:token-type:id_token |
| JWT | urn:ietf:params:oauth:token-type:jwt |
| SAML 1.1 assertion | urn:ietf:params:oauth:token-type:saml1 |
| SAML 2.0 assertion | urn:ietf:params:oauth:token-type:saml2 |

A token type identifier describes the type of security token; it does not prove that the token is valid. The authorization server must still verify the content, signature or corresponding validation mechanism, and issuer trust policy.

Do not infer the token type solely from the string format. A JWT could be an ID token, an access token, a client assertion, or a token for another profile; you must rely on the configured type identifier, issuer, audience, and profile.

## 7. Token Response

When the exchange succeeds, the authorization server returns a token response per RFC 8693. The response contains the required fields of an OAuth token response plus the Token Exchange extension field:

| Field | Meaning |
|---|---|
| access_token | Required; contains the issued token, even when the issued token type is not an access token in the traditional sense |
| issued_token_type | Required; token type identifier of the issued token |
| token_type | Required; token type used in the authorization scheme, typically `Bearer` when appropriate |
| expires_in | Optional; remaining lifetime in seconds |
| scope | Optional; actual granted scope if different or needed in the response |

The client must read `issued_token_type` to know the actual token type received. Do not rely solely on the field name `access_token` to infer the token type. Do not assume the server always returns the exact type the client requested.

Example:

    {
      "access_token": "EXCHANGED_ACCESS_TOKEN",
      "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
      "token_type": "Bearer",
      "expires_in": 300,
      "scope": "orders.read"
    }

An actual response may contain other fields depending on the profile and implementation. The client must protect the response as a credential and never write tokens to logs or URLs.

## 8. Audience, Resource, and Scope of the New Token

A key purpose of Token Exchange is issuing a token tailored to the target resource with the minimum required permissions.

### 8.1. Audience

`audience` specifies the target audience for which the client wants the new token issued. The authorization server decides which audiences are allowed based on the client, subject, actor, and policy.

The resource server must verify that the new token's audience matches its own API. Do not accept a token intended for `orders-api` at `billing-api` just because both trust the same issuer.

### 8.2. Resource

`resource` identifies the target resource server per Resource Indicators for OAuth 2.0 (RFC 8707). A request may use `audience`, `resource`, or both depending on what the server supports.

The client should specify a concrete target rather than requesting a token usable across multiple APIs. The authorization server must verify that the resource identifier is allowed and issue the token according to the corresponding policy.

### 8.3. Scope

`scope` describes the permissions the client wants on the new token. The authorization server may:

- Grant the exact requested scope.
- Grant a narrower subset.
- Reject the request if the scope is not allowed.
- Apply policies based on subject, actor, client, audience, resource, or context.

Do not treat the requested scope as granted permission. The client must read the actual scope in the response or token according to the profile; the resource server must check permissions when processing requests.

### 8.4. Downscoping

Downscoping means reducing permissions when exchanging a token. For example, the incoming token has `orders.read`, `orders.write`, `payments.read`, while the gateway only needs to read orders. The new token should only have `orders.read` and audience `orders-api`.

Token Exchange does not automatically force every server to reduce permissions in all cases. This is a policy that must be designed and verified at the authorization server. A client cannot remove scopes from a JWT payload itself to create a less-privileged token, because doing so invalidates the signature.

## 9. `act` and `may_act` in JWTs

RFC 8693 defines JWT claims that help represent the actor and the permission for an actor to act on behalf of a subject.

### 9.1. The `act` Claim

`act` represents the current actor in a delegation context. Example:

    {
      "iss": "https://as.example.com",
      "sub": "user:alice",
      "aud": "orders-api",
      "scope": "orders.read",
      "act": {
        "sub": "service:order-gateway"
      },
      "exp": 1796382300
    }

In this example, the subject is Alice and the actor is `order-gateway`. The resource server can log audit records for both identities.

If the actor chain has multiple layers, the `act` claim can be nested to represent previous actors. You must limit nesting depth and verify semantics according to the profile to avoid creating ambiguous or untrusted actor chains.

Do not treat `act` as self-sufficient proof that the actor is allowed access. The resource server must trust the issuer, verify the token, check the audience, and enforce actor/subject policies.

### 9.2. The `may_act` Claim

`may_act` may appear in a subject token to indicate which actor is allowed to act on behalf of the subject under the model supported by the issuer.

Conceptual example:

    {
      "sub": "user:alice",
      "may_act": {
        "sub": "service:order-gateway"
      }
    }

The authorization server can use this claim as a policy input when deciding whether to allow delegation. The claim must come from a trusted issuer and be verified according to the subject token's profile.

`may_act` does not replace authorization server policy. Do not allow a client to add this claim to a token itself or self-declare an authorized actor.

## 10. Token Exchange in the On-Behalf-Of Model

A common use case is an API calling a downstream service on behalf of a user:

    User
      |
      | logs in via OIDC
      v
    Client / Frontend
      |
      | access token for API A
      v
    API A / Gateway
      |
      | Token Exchange:
      | subject_token = user access token
      | actor = API A
      | audience = API B
      | scope = minimum permissions
      v
    Authorization Server
      |
      | exchanged access token
      v
    API A
      |
      | Authorization: Bearer exchanged token
      v
    API B

API B receives a token issued specifically for it and verifies the issuer, audience, expiration, signature, and scope. If the token represents delegation, API B can check both the subject and the actor according to policy.

### 10.1. Do Not Forward Incoming Tokens Indiscriminately

If API A forwards the user's original access token directly to API B, that token might have the wrong audience or broader permissions than needed. If the token leaks at API B, the blast radius can include other APIs.

Token Exchange helps issue a token with an audience and scope tailored to the downstream service. It does not guarantee by itself that the new token is always less privileged; policy must explicitly enforce that.

### 10.2. Preserve User Context

If API B needs to check Alice's permissions on an order, the new token needs to retain the subject or provide a trusted mechanism for API B to identify the user context. If only API A's client credentials are used, API B only sees the service identity and may not know on whose behalf the action is taken.

Do not pass `user_id` through a header sent by the frontend and treat it as a verified identity. If context must be passed outside the token, there must be a mechanism to authenticate the sender, protect integrity, and bind it to the token exchange transaction.

## 11. Exchanging Tokens from External Systems

Token Exchange can also be used when a system receives a security token from another trust domain and needs an internal token.

Examples:

- A partner sends a SAML 2.0 assertion; the authorization server exchanges the assertion for an access token for an internal API.
- A workload platform issues a JWT identity assertion; the authorization server exchanges it for an access token targeting a specific resource.
- A legacy system issues tokens in a proprietary format; a gateway exchanges the token via a configured exchange mechanism to obtain an internal token.

Important conditions:

- The issuer of the incoming token must be trusted and explicitly configured.
- The incoming token type must be declared with the appropriate token type identifier.
- The token must be fully verified according to its format and profile.
- Subject, actor, audience, and lifetime must be mapped in a controlled manner.
- Do not accept an assertion merely because it was sent over TLS; verify the signature or corresponding trust mechanism.

Token Exchange is not an automatic federation link between two systems. Trust relationships, identity mapping, tenants, issuers, and policies must be configured across parties.

## 12. Verifying the Incoming Token

The authorization server must not exchange a token merely because a client sent it to the token endpoint. It must verify the incoming token according to its token type and trust configuration.

Typical checks include:

1. Whether the declared token type is supported.
2. Whether the token was issued by a trusted issuer.
3. Whether the signature or token protection mechanism is valid.
4. Whether the incoming token's audience is appropriate for the exchange purpose.
5. Whether the token is still valid per `exp`, `nbf`, and time policies.
6. Whether the token has been revoked, expired, or invalidated if the server tracks such state.
7. Whether the subject exists and is allowed to participate in the transaction.
8. Whether the actor token, if present, is valid and authorized to act.
9. Whether the authenticated client is authorized to exchange this token type.
10. Whether the target audience/resource/scope falls within the allowed policy.

For JWTs, verify the signature, issuer, audience, lifetime, and token profile. For opaque tokens, use introspection or a state-checking mechanism supported by the issuer. For SAML assertions, verify the signature, issuer, recipient/audience, conditions, and lifetime per the SAML profile.

Do not dynamically fetch metadata or public keys from a URL supplied by an unverified token. Trust configuration must be established beforehand.

## 13. Client Authentication and Authorization Policy

A client requesting Token Exchange must authenticate with the token endpoint using its registered method. This can be a client secret, `private_key_jwt`, mutual TLS, or a workload identity mechanism supported by the authorization server.

The authorization server needs to base its decision on multiple factors:

- Which client is requesting the exchange?
- Whom does the subject token represent and which issuer issued it?
- Is the actor token valid and is the actor allowed?
- Is the client permitted to use the Token Exchange grant?
- Does the subject allow or have permission to perform the operation?
- Is the client allowed to access the target audience/resource?
- Does the requested scope exceed the permissions of the subject or actor?
- Are there other tenant, device, risk, or contextual requirements?

Client authentication only verifies the client. It does not automatically grant permission to impersonate any user. Likewise, a valid subject token does not mean the client is allowed to exchange the token for any audience.

## 14. Preventing Privilege Escalation and Confused Deputy

A confused deputy occurs when a more-privileged component is tricked into performing an action beyond the caller's permissions.

Example:

1. `portal-api` has permission to call Token Exchange.
2. Alice sends a request asking to read Bob's document.
3. `portal-api` sends Alice's subject token but requests an overly broad audience and scope.
4. The authorization server issues a new token without checking the subject's or actor's permissions.
5. The downstream API receives a token with permissions exceeding Alice's.

Countermeasures:

- Restrict which clients can use Token Exchange.
- Verify the subject token and actor token independently.
- Bind the actor to the subject via policy.
- Do not issue scopes broader than what both the subject and actor are permitted to use.
- Restrict to a specific audience/resource.
- Preserve tenant context from a verified source.
- Enforce object-level authorization at the downstream API.
- Audit the subject, actor, client, and target resource.
- Limit the lifetime of the new token.

Do not allow a client to arbitrarily choose a subject by sending another user's token. The authorization server must verify that the token belongs to the client/context and that policy permits delegation.

## 15. How Does Token Exchange Differ from Other OAuth Mechanisms?

| Mechanism | Primary input | Token represents | Use case |
|---|---|---|---|
| Authorization Code | Authorization code + PKCE/client authentication | Permissions granted through interactive user authorization | User-facing login/authorization |
| Client Credentials | Confidential client identity | Client/workload | Service-to-service without representing a user |
| Refresh Token | Refresh token | Previously granted permissions for a grant/session | Obtaining a new access token when the old one expires |
| Token Exchange | Subject token and optional actor token | Subject, actor, or workload per policy | Exchanging a token for a target, scope, or delegation context |

Token Exchange is not an "upgraded refresh token." Refresh typically extends permissions already granted within the current grant. Token Exchange creates a new token under a new policy and target, potentially changing the audience, scope, token type, or actor context.

Token Exchange also does not replace the Authorization Code Flow when an application needs the user to authenticate and grant consent. If user login is needed, perform the appropriate OIDC flow first and then use token exchange for downstream calls.

## 16. Token Response and Error Handling

Clients must handle token endpoint errors according to OAuth and extension semantics:

| Error | Common meaning | Action |
|---|---|---|
| invalid_request | Missing parameter, malformed structure, or invalid parameter | Fix the request; do not retry verbatim |
| invalid_client | Client authentication failed | Check registration/credentials; do not tight-loop |
| invalid_grant | Subject/actor token or grant is invalid | Stop the exchange and inspect the token/policy |
| unauthorized_client | Client is not permitted to use the grant | Update client permissions via administrative workflow |
| unsupported_grant_type | Server does not support the grant or wrong grant type | Check server capabilities and configuration |
| invalid_scope | Requested scope is not allowed or invalid | Request a scope compliant with policy |
| invalid_target | Target audience/resource is invalid or not permitted | Check registered targets and policy |

Do not retry indefinitely with the same subject/actor token. When an incoming token is expired or revoked, obtain a new incoming token through the appropriate flow or terminate the transaction.

Do not return internal details of policy or token validation to the end client. Internal logs should include a correlation ID and error code, without logging raw subject tokens, actor tokens, access tokens, or client secrets.

## 17. Protecting the New Token

The new token is still a credential. After receiving the response:

- Read `issued_token_type` and confirm it is the expected token type.
- Check the actual scope and related metadata.
- Store the token in memory or a secure store appropriate for the environment.
- Restrict the token by audience and lifetime.
- Do not write the token to logs, URLs, telemetry, crash reports, or unprotected messages.
- Send the token only to the resource server with the matching audience.
- Do not forward the new token to another service without an authorization policy.
- Evict the token from cache when it expires or is revoked per the supported mechanism.

The resource server receiving the new token must still verify the token independently. Do not trust a token merely because it was forwarded by an internal service.

## 18. JWT Access Tokens After Token Exchange

If the authorization server issues a JWT access token, the token may contain:

- `iss`: issuer.
- `sub`: subject.
- `aud`: target resource server.
- `scope` or an equivalent permission claim.
- `client_id`: client to which the token was issued.
- `act`: actor in delegation, if applicable.
- `exp`, `iat`, `jti`: time claims and token identifier.

Example:

    {
      "iss": "https://as.example.com",
      "sub": "user:alice",
      "aud": "orders-api",
      "client_id": "order-gateway",
      "scope": "orders.read",
      "act": {
        "sub": "service:order-gateway"
      },
      "iat": 1796382000,
      "exp": 1796382300,
      "jti": "exchanged-token-123"
    }

This is an illustrative example. The claim set and semantics must follow the token profile agreed upon by the authorization server and resource server. Do not assume every JWT access token contains `act` or `client_id`.

The resource server must verify the signature, issuer, audience, lifetime, token type/profile, and authorization policy. If opaque tokens are used, the resource server can use introspection instead of decoding a JWT directly.

## 19. Auditing and Tracing the Delegation Chain

In a multi-service system, it is necessary to know who the subject is, which service is the actor, and which components the request passed through.

Audit events should record:

- Verified subject reference.
- Actor/client reference.
- Issuer and audience.
- Granted scope.
- Token exchange correlation ID.
- Policy decision result.
- Target resource and operation.
- Timestamp and executing service.

Do not log raw tokens or secret authentication data. Subject identifiers may constitute personal data; apply appropriate pseudonymization, retention, and access controls.

If a token contains a nested actor chain, the system must limit the depth, verify the claim source, and avoid accepting client-crafted actor chains. Downstream services only trust actor chains signed by a trusted issuer under an agreed profile.

## 20. Architecture Examples

### 20.1. API Gateway Exchanging Tokens by Audience

    Mobile / Web Client
        |
        | user access token (aud = gateway-api)
        v
    API Gateway
        |
        | token exchange:
        | subject_token = user token
        | audience = orders-api
        | scope = orders.read
        v
    Authorization Server
        |
        | exchanged token
        v
    API Gateway
        |
        | Bearer exchanged token
        v
    Orders API

The gateway does not send the incoming token to every downstream API. Each API receives a token with its own audience and scope.

### 20.2. Delegation Across Multiple Services

    User Alice
       |
       v
    Frontend -> API A -> API B -> API C
                  |       |       |
                  +-------+-------+
                          |
                     Authorization Server

Each step must identify the current actor, the represented subject, the next audience, and the minimum scope. API A should not issue a token usable across every service in the entire chain.

### 20.3. Exchanging an Assertion from an External Trust Domain

    External Identity / Workload
        |
        | signed JWT or SAML assertion
        v
    Trusted Token Exchange Client
        |
        | subject_token + subject_token_type
        v
    Authorization Server
        |
        | validate issuer, signature, audience, conditions
        | map identity and apply policy
        v
    Internal Access Token
        |
        v
    Internal Resource API

Trust mappings must be explicitly managed. Do not map a subject from an external system to an internal account solely based on an email address or unverified identifier string.

## 21. Common Implementation Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Forwarding incoming token to every API | Wrong audience and overly broad permissions | Exchange tokens per target resource |
| Trusting `subject_token` without verification | Forged tokens or tokens from untrusted issuers get exchanged | Verify by token type and issuer |
| Ignoring actor identity | Audits cannot tell which service acted | Use actor token or client identity with explicit policy |
| Treating actor token as permission to impersonate any subject | Privilege escalation | Bind actor-subject pairs via policy |
| Letting the client pick any audience | Tokens issued for unauthorized resources | Allowlist targets and enforce policy |
| Granting every requested scope | Downstream receives more privilege than needed | Downscoping and least privilege |
| Using client credentials instead of delegated tokens | Loss of user context; confused deputy | Use Token Exchange or appropriate delegated flow |
| Confusing ID tokens with access tokens | Misuse of login assertion as API credential | Separate validators and audiences by token type |
| Trusting `act`/`may_act` from unverified tokens | Spoofed actor or forged delegation | Verify issuer/signature/profile first |
| Failing to limit token lifetime | Leaked tokens remain usable for too long | Short-lived tokens and revocation policy |
| Not auditing actor and subject | Hard to investigate actions taken on a user's behalf | Audit both identities and target |
| Logging full token requests/responses | Leakage of subject/actor/access tokens | Redact credentials and restrict logs |

## 22. Implementation Checklist

- [ ] Authorization server supports the Token Exchange grant and the client is explicitly authorized.
- [ ] Client authenticates using its registered method.
- [ ] `subject_token` and `subject_token_type` are provided accurately.
- [ ] If `actor_token` is present, `actor_token_type` is also provided.
- [ ] Subject token is verified for issuer, signature/introspection, audience, lifetime, and profile.
- [ ] Actor token is independently verified and bound to the client/subject by policy.
- [ ] Impersonation and delegation are clearly distinguished in the design.
- [ ] `act`/`may_act` are only trusted when coming from a trusted issuer and verified.
- [ ] Audience/resource points only to the necessary target API.
- [ ] Scope is downscoped following least privilege.
- [ ] Token response is checked for `issued_token_type`, `token_type`, expiry, and actual scope.
- [ ] New token is stored and transmitted as a sensitive credential.
- [ ] Resource server independently verifies the new token.
- [ ] API still enforces tenant and object-level authorization.
- [ ] Confused deputy and privilege escalation controls are in place.
- [ ] Audit records include subject, actor, client, audience, scope, and correlation ID.
- [ ] Token lifetime limits and revocation handling procedures exist.
- [ ] Tokens, assertions, or client credentials are never written to logs.
- [ ] Tests cover wrong issuer/type/audience tokens, unauthorized actors, over-privileged scopes, and invalid targets.

## 23. Practice Exercises

1. API A receives Alice's access token intended for API A, but needs to call API B. Design a Token Exchange request with the appropriate subject, actor, audience, and scope.
2. Distinguish impersonation and delegation using the example of `user:alice` and `service:gateway`.
3. A subject token contains `may_act` for `service:gateway`. List the checks the authorization server must still perform before issuing a token.
4. A client requests audience `billing-api` even though its registration only permits calling `orders-api`. Determine the expected outcome and the reason.
5. A new token has scopes `orders.read orders.write`, whereas the task only requires reading. Propose a downscoping policy.
6. API B receives a token with a valid signature, but its audience is API A. Explain why it must be rejected.
7. Design an audit record to trace the subject, actor, and delegation chain without storing raw tokens.
8. An external system sends a SAML assertion. List what must be verified before exchanging it for an internal access token.

## 24. Key Terms

| Term | Meaning |
|---|---|
| Token Exchange | OAuth grant that exchanges one security token for another according to policy |
| RFC 8693 | OAuth 2.0 Token Exchange specification |
| Subject | Entity whose permissions or actions are being represented |
| Actor | Client/service performing the action on behalf of the subject |
| subject_token | Incoming token representing the subject |
| actor_token | Incoming token identifying the actor |
| requested_token_type | Type of token the client wants to receive |
| issued_token_type | Type of token the authorization server actually issued |
| Impersonation | Actor acts under the subject's identity |
| Delegation | Actor retains its own identity and acts on behalf of the subject |
| act | Claim representing the actor in a JWT |
| may_act | Claim that can designate an actor authorized to act on behalf of a subject |
| Audience | Intended recipient resource server for the token |
| Resource indicator | Identifier of the target resource server |
| Downscoping | Reducing scope/permissions in the issued token |
| On-behalf-of | Pattern where a service calls a downstream service on behalf of a user |
| Confused deputy | A more-privileged component exploited to exceed the caller's permissions |

Token Exchange enables converting an existing security token into a token suited to a new target and context. Its value lies in restricting audience and scope and explicitly representing subject/actor when delegation is needed. Security depends on verifying incoming tokens, authenticating the client, checking actor-subject permissions, and enforcing policy at the authorization server. The new token must still be verified and authorized by the resource server by tenant, object, and operation; a successful exchange must never be treated as unlimited access.
