# Delegation vs. Impersonation

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, a service often needs to call another API to fulfill a request originating from a user. For example, an order management application receives an employee's request and then calls an invoicing service. The invoicing service needs to know **which user is the subject of the action** and **which service is making the call**. These two identities are related, but they are not the same.

**Delegation** preserves the distinction between subject and actor: the subject is the person or workload whose permissions are being represented; the actor is the service actually performing the action on behalf of the subject. **Impersonation** causes the target token to present the subject's identity as if the requester were acting under that identity, while the actor's identity may not be explicitly represented in the target token. Impersonation should only be used when authorization server policy explicitly permits it, because it reduces the ability to distinguish who actually performed the action.

OAuth 2.0 Token Exchange under RFC 8693 provides a protocol for exchanging one security token for another, potentially changing the audience, scope, or subject/actor context per policy. The RFC defines how to exchange tokens and related claims; it does not automatically grant delegation or impersonation rights to every client. The authorization server must verify the incoming tokens, the relationship between subject and actor, the target resource, and the policy before issuing a new token.

The scope of this lesson covers OAuth 2.0 and OpenID Connect security at the protocol, architectural, and operational levels for web, mobile, and service applications. These principles apply independently of programming language; no Java, Spring, or Spring Security framework is required.

## 1. Subject and Actor Are Two Distinct Roles

- **Subject:** the entity that the token represents or on whose behalf the action is performed. In delegated user access flows, the subject is typically a user.
- **Actor:** the application, service, or workload actually performing the action on behalf of the subject.
- **Client:** the OAuth client sending the request to the authorization server. The client may also be the actor, but this must be determined by the system's semantics.
- **Resource server:** the API receiving the target token and enforcing permissions.
- **Authorization server:** verifies incoming tokens, evaluates policy, and issues the new token.

Example: employee Linh requests to create an invoice. `user-42` is the subject; `orders-service` is the actor; `billing-api` is the resource server. Billing API needs to know both the user involved and the calling service in order to enforce policy, audit, and restrict permissions.

Do not infer the subject from a service name or `client_id`. Nor should you treat the actor as the subject simply because the actor has valid credentials. Each role requires a verified identity source.

## 2. What Is Delegation?

Delegation allows an actor to perform a set of actions on behalf of a subject within a granted scope. The target token preserves the distinction between the two parties so the resource server can verify both the subject's permissions and the actor's permissions/conditions.

Examples:

- A user asks the app to export a report; `report-service` calls `analytics-api` on behalf of the user.
- An employee requests to create an invoice; `orders-service` calls `billing-api` on behalf of the employee.
- An API gateway forwards an authenticated request to a specialized service with a token restricted by audience and scope.

Delegation does not mean the actor inherits all of the subject's permissions. The authorization server can restrict permissions to the intersection of policies: what the subject is allowed to do, what the actor is allowed to do, what the target resource accepts, and whether the current context satisfies conditions.

A delegated token should keep the actor identifiable. During auditing, the system must be able to answer "who is the person involved?" and "which service performed it?".

## 3. What Is Impersonation?

Impersonation allows an authorized client to act as the subject. In this model, the target token may represent the subject without explicitly representing the actor in the token data received by the resource server. Consequently, a downstream service might process the request as if it came directly from the subject.

Impersonation may be needed in certain legacy systems or integrations with explicit contracts, but the risk is higher if auditing and policy do not store the actor in a trusted location. If the actor is obscured, incident investigation may fail to determine which service performed the operation.

If a product must support impersonation:

- Allow only dedicated, approved roles/services.
- Constrain the subject, resource, action, and duration.
- Require a reason or reference ticket when appropriate.
- Log the actual actor in an immutable audit log or trusted audit system.
- Display the impersonation status in the admin UI if a human operator is interacting.
- Do not let impersonated tokens live long or be used for out-of-scope APIs.
- Provide a mechanism to terminate and revoke impersonation sessions.

Do not treat impersonation as an easy way to "pass a user ID." It is a special privilege that can blur the boundary between actor and subject.

## 4. Comparing Delegation and Impersonation

| Criterion | Delegation | Impersonation |
|---|---|---|
| Subject | Retained as the entity being represented | Target token usually presents the subject as the acting identity |
| Actor | Represented separately, e.g., via the `act` claim | May be absent from the target token |
| Downstream visibility | Can distinguish subject and actor | May only see the subject |
| Auditing | Can record both subject and actor from the token | Requires out-of-band auditing or trusted context to retain the actor |
| Authorization | Can combine subject and actor permissions | Easily mistaken for full subject permissions |
| Primary risk | Actor granted permissions beyond delegation scope | Loss of actor trail, confused deputy, and difficult traceability |
| Usage | Suitable when service-chain transparency is needed | Only use when semantics and policy explicitly require it |

Terminology may vary across products. What needs to be verified is how the target token represents the subject and actor, whether the resource server can distinguish them, and what information auditing preserves.

RFC 8693 does not define a universal request parameter such as `mode=delegation` or `mode=impersonation`. The authorization server determines the semantics of the issued token based on incoming tokens, client registration, policy, and the implemented profile. The client must rely on the agreed contract and not attempt to pick semantics via an arbitrary parameter.

## 5. Token Exchange under RFC 8693

Token Exchange allows a client to send an existing token to the token endpoint to request a new token. The new token may have a different token type, audience, resource, scope, or actor context, depending on authorization server policy.

The grant type is identified by:

~~~text
urn:ietf:params:oauth:grant-type:token-exchange
~~~

A request typically contains the following parameters:

| Parameter | Role |
|---|---|
| grant_type | Specifies the Token Exchange grant |
| subject_token | Token representing the subject |
| subject_token_type | Type of the subject token |
| actor_token | Token representing the actor, if any |
| actor_token_type | Type of the actor token, if any |
| requested_token_type | Target token type the client wants to receive |
| audience | Identifier of the token recipient, if supported |
| resource | Target resource per the resource indicators mechanism, if supported |
| scope | Scope the client requests for the target token |

The authorization server verifies the incoming tokens, the client calling the token endpoint, the subject/actor relationship, and policy. Sending `subject_token` or `actor_token` does not by itself prove the client is permitted to use them.

`actor_token` is an optional parameter in the protocol. If no actor token is provided, the authorization server must apply the semantics defined for the client/requester; it must not infer another actor from caller-supplied data. The client and actor may be the same component, but the system must define that relationship clearly.

## 6. Example Token Exchange Request

The following example illustrates a service exchanging a user's access token for a target token intended for `billing-api`, while providing the service's own actor token:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTHENTICATION

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=USER_ACCESS_TOKEN&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
actor_token=ORDERS_SERVICE_TOKEN&
actor_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=billing-api&
scope=invoices.create
~~~

This is a conceptual example; a provider may require different client authentication, resource identifiers, token types, or custom parameters. Clients must not send tokens via URL/query strings. All tokens and credentials must be protected over HTTPS and redacted from logs.

The authorization server must verify that `ORDERS_SERVICE_TOKEN` actually represents an actor permitted to operate with the corresponding subject. If the actor token belongs to another service or has an inappropriate audience, the request should be rejected.

## 7. Example Token Exchange Response

A response may look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "DOWNSTREAM_ACCESS_TOKEN",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoices.create"
}
~~~

`issued_token_type` indicates the type of token issued. `access_token` is the target token the client sends to the resource server. The internal claim structure depends on the token format and the issuer's profile.

The target token should be constrained by audience/resource, scope, and required lifetime. Do not assume the new token has permissions as broad as the subject token or actor token. The authorization server may downscope or reject if policy does not permit it.

## 8. Representing the Actor in JWTs with the `act` Claim

RFC 8693 defines the `act` claim to represent the actor in a JWT. This claim is a JSON object; the `sub` field inside identifies the actor. Illustrative example:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "billing-api",
  "scope": "invoices.create",
  "act": {
    "sub": "orders-service"
  },
  "exp": 1790000000
}
~~~

In this example:

- Top-level `sub` is the subject `user-42`.
- `act.sub` is the actor `orders-service`.
- `aud` restricts the token to `billing-api`.
- `scope` restricts the granted operations.

The resource server must verify the signature, issuer, audience, lifetime, and profile before trusting any claim. Do not accept `act` from a caller-supplied HTTP header or an unverified JWT payload.

Not every delegated token is required to follow this exact illustrative structure; you must comply with the configured issuer profile and contract. If the issuer does not provide an actor claim, the API must not infer the actor from a client-supplied header.

## 9. The `may_act` Claim and Limiting Who May Become an Actor

RFC 8693 also defines the `may_act` claim to indicate a party permitted to become an actor on behalf of the subject under policy. Conceptual example:

~~~json
{
  "sub": "user-42",
  "may_act": {
    "sub": "orders-service"
  }
}
~~~

This claim does not mean any client claiming to be `orders-service` is automatically allowed delegation. The authorization server must verify the token containing the claim, its issuer, the subject, the requested actor, and other policies.

`may_act` can help express granted delegation rights, but it does not replace checks on audience, scope, lifetime, tenant, or account state. If policy requires limiting the actor by resource or action, the authorization server must enforce those constraints when issuing the target token.

Do not trust `may_act` in an unverified token or in client-supplied data. The claim is meaningful only when inside a verified token from a trusted issuer and interpreted according to the proper profile.

## 10. Delegation Chains Across Multiple Services

In a multi-tier system, an actor may ask the next service to perform an action, and that service in turn calls another service. Example:

~~~mermaid
flowchart LR
    U[User: user-42] --> A[orders-service]
    A --> B[billing-service]
    B --> C[ledger-api]
    A -. subject=user-42, actor=orders-service .-> B
    B -. subject=user-42, actor=billing-service .-> C
~~~

A delegation chain must clearly preserve the original subject and current actor per the token semantics. RFC 8693 allows nesting actors inside `act` to represent the delegation chain, but the system must define how it is interpreted and limit its depth.

For example, the target token at `ledger-api` could represent the subject as `user-42`, the current actor as `billing-service`, and nest the previous actor `orders-service`. The exact representation must follow the RFC and issuer profile; do not invent an arbitrary structure and expect every resource server to understand it the same way.

The more delegation tiers there are, the more important it is to limit chain length, audience, scope, and lifetime. Do not let services fabricate actor chains or inject fake actors without an incoming token proving them.

## 11. Impersonation Changes How Downstream Sees the Subject

In impersonation, the target token may be issued as if the client were acting under the subject's identity. For example, a support tool is granted permission to impersonate `user-42` to reproduce a bug within a support scope.

If the target token only contains `sub=user-42` with no actor context, downstream services may record the operation as performed by `user-42`. This is a serious audit risk if the system does not record the actor elsewhere.

If the product must support impersonation:

- Allow only dedicated, approved roles/services.
- Constrain the subject, resource, action, and duration.
- Require a reason or reference ticket when appropriate.
- Log the actual actor in an immutable audit log or trusted audit system.
- Display the impersonation status in the admin UI if a human operator is interacting.
- Do not let impersonated tokens live long or be used for out-of-scope APIs.
- Provide a mechanism to terminate and revoke impersonation sessions.

Do not treat impersonation as an easy way to "pass a user ID." It is a special privilege that can blur the boundary between actor and subject.

## 12. What Must the Authorization Server Check?

Before issuing a target token, the authorization server must evaluate at least:

1. Is the client authenticated and authorized to use the Token Exchange grant?
2. Does the subject token have a valid signature/state, and are its issuer and audience accepted?
3. Is the subject still active and permitted to perform the requested type of action?
4. Is the actor token valid and does it represent the right actor?
5. Is the actor permitted to act on behalf of the subject?
6. Is the actor-subject relationship constrained by tenant, organization, or resource?
7. Is the target audience/resource allowed?
8. Is the requested scope within the maximum grantable permissions?
9. Is the target token type supported by the client and resource server?
10. Are there any MFA, consent, approval, or step-up requirements to satisfy?

If any required condition fails, the authorization server must reject the request. Do not issue a token merely because the client sent a subject token with a valid signature.

## 13. Downscoping and Restricting the Target Token

Token exchange is often used to reduce permissions before calling a downstream service. For example, the subject token has scopes `orders.read orders.write invoices.create`, while `billing-api` only needs `invoices.create`. The target token should only contain the required scope.

Restrictions to consider:

- Audience/resource targeting only the destination API.
- Scope containing only the operations that need to be performed.
- Short lifetime suited to the task.
- Subject and actor preserved with proper semantics.
- Specific tenant or resource constrained if policy supports it.
- Sender constraint such as mTLS or DPoP if required by the system.

Do not assume the target token inherits all permissions from the incoming token. Nor should you allow the client to escalate scopes by sending additional scope parameters in the token exchange request. The authorization server decides what permissions are granted.

## 14. Do Not Confuse Token Exchange with User Login

Token Exchange is not a login screen and does not prove that a user just entered a password. The subject token may represent a user, workload, or other type of security principal depending on the profile. The actor token may represent a service or client.

If an application needs to authenticate a user via OIDC, it must run an appropriate OIDC flow such as Authorization Code Flow with PKCE for native/public clients. Afterward, the system can use Token Exchange to obtain target tokens for downstream APIs per policy.

Do not use a target token from Token Exchange as proof that the user just performed a fresh login. Do not inject an ID token into the flow merely to create the appearance of user authentication; adhere to the issuer's token types and semantics.

## 15. Confused Deputy and Privilege Escalation Risks

A confused deputy occurs when a broadly privileged service is induced by a caller to misuse those privileges. In delegation, an actor can be exploited to request a target token with greater permissions than the subject or actor is allowed.

For example, `orders-service` is only permitted to create invoices for orders in its own tenant, but an attacker alters an order ID or tenant ID to request a token exchange to `billing-api` with broader scopes.

Controls:

- Verify subject and actor separately.
- Bind actor-subject pairs via policy.
- Check tenant/resource at both the authorization server and resource server.
- Downscope and restrict audience.
- Do not trust tenant, subject, or actor from caller-supplied headers.
- Do not let the actor arbitrarily choose an issuer or resource URL.
- Re-check object-level permissions at the downstream API.
- Limit delegation chain length and token lifetime.
- Audit subject, actor, client, audience, scope, and transaction ID.

Token exchange does not replace authorization at the resource server. Downstream services must still verify the token and check permissions on specific resources.

## 16. Token Type, Issuer, and Audience Must Be Explicit

Token exchange can accept multiple types of security tokens, but the authorization server should only accept configured token types. `subject_token_type` and `actor_token_type` describe the incoming token types; they do not make the tokens trustworthy.

Required checks:

- Issuer belongs to the trust configuration.
- Token type is allowed in the grant.
- Incoming token's audience matches the exchange purpose.
- Token is not expired and not revoked per policy.
- Client is authorized to exchange that token.
- Actor token represents a registered/authorized actor.
- Target token has the exact audience of the resource server.

Do not pass tokens from arbitrary issuers into the token endpoint. Do not accept an ID token as a subject token merely because it is a JWT; an explicit profile and policy must allow it. Do not send a target token to an API with a different audience.

## 17. Auditing and Traceability

With delegation, audits must retain both the subject and the actor. An event can record:

| Field | Example |
|---|---|
| subject | user-42 |
| actor | orders-service |
| client_id | orders-service-client |
| audience | billing-api |
| scope | invoices.create |
| resource reference | invoice-request-991 |
| decision | allow or deny |
| token exchange ID | correlation reference |
| policy version | applied policy version |
| timestamp | time of decision |

Do not log raw access tokens, refresh tokens, subject tokens, or actor tokens. Use a correlation ID or safe fingerprint to link events between the authorization server and resource server.

With impersonation, if the actor is not in the target token, auditing must obtain the actor from authorization server context or an authenticated internal channel. If the actor cannot be traced, impersonation should not be enabled for sensitive operations.

## 18. Revoking and Terminating Delegation

The target token may outlive a state change of the subject or actor. The system must define how revocation works:

- Revoke the subject grant or token family.
- Revoke the actor's credentials/permissions.
- Disable the delegation relationship.
- Expire target tokens quickly.
- Use introspection or a denylist at the resource server if near-real-time revocation is needed.
- Cancel jobs or sessions spawned from a revoked delegation.

Do not assume revoking the subject token automatically revokes all issued target tokens. With self-contained JWT access tokens, resource servers may continue accepting them until `exp` unless revocation status is checked. Design appropriate lifetimes, introspection, and propagation.

## 19. Common Mistakes in Token Exchange

| Mistake | Consequence | Remediation |
|---|---|---|
| Failing to distinguish subject and actor | Incorrect audits, misassigned permissions | Define separate semantics and claims |
| Actor granted all subject permissions | Privilege escalation | Downscope and check two-sided policy |
| Using impersonation to simplify integration | Loss of actor trail | Prefer delegation or independent actor auditing |
| Trusting actor/subject from headers | Identity spoofing | Obtain from verified tokens |
| Not restricting audience | Token usable on unintended APIs | Bind audience/resource |
| Long TTL on target tokens | Increased exploitation window | Short TTL and revocation policy |
| Unlimited delegation chains | Hard-to-audit actor chains | Limit depth and verify each link |
| Treating token exchange as user login | Wrong authentication semantics | Use OIDC flow for login |
| Not auditing exchanges | Difficult to investigate downstream actions | Log subject, actor, scope, audience, and decision |

## 20. End-to-End Example: `orders-service` Calling `billing-api` on Behalf of an Employee

Employee `user-42` logs in to the application and receives an access token intended for `orders-api`. The application sends a request to create an invoice. `orders-service` verifies the token, confirms the employee is permitted to create an invoice for that order, and determines the task requires calling `billing-api`.

`orders-service` authenticates itself to the authorization server, sends the subject token of `user-42` along with an actor token representing `orders-service`, and requests a target token with audience `billing-api` and scope `invoices.create`.

The authorization server verifies both tokens, checks whether the service is permitted to act on behalf of `user-42` within the relevant tenant and resource, and issues a target token with subject `user-42` and actor `orders-service`. `billing-api` verifies the token, checks audience/scope, and verifies the order/invoice belongs to the appropriate tenant. Audits record both subject and actor.

If the system uses impersonation, `billing-api` might only see subject `user-42`. In that case, the authorization server and audit pipeline must reliably preserve the actor `orders-service`. If that cannot be ensured, transparent delegation is a more controllable choice.

## 21. Delegation and Impersonation Design Checklist

Before deploying Token Exchange, confirm:

- [ ] Subject, actor, client, and resource server are clearly defined.
- [ ] The semantics by which the target token represents subject/actor are established.
- [ ] The client is authenticated and authorized to use the Token Exchange grant.
- [ ] Subject token and actor token are verified for issuer, audience, expiry, and token type.
- [ ] The authorization server verifies the actor-subject relationship and delegation policy.
- [ ] `act` and `may_act` are trusted only after the token containing them has been verified.
- [ ] Audience/resource and scope of the target token are minimally restricted.
- [ ] Target token has an appropriate TTL and a clear revocation process.
- [ ] Resource servers still verify permissions on object, tenant, and action.
- [ ] Delegation chains have depth limits and consistent semantics.
- [ ] Impersonation is enabled only for approved use cases, clients, subjects, and actions.
- [ ] Audits preserve subject, actor, client, audience, scope, decision, and correlation ID.
- [ ] Raw tokens or credentials are never written to logs.
- [ ] Tests cover unauthorized actors, locked subjects, wrong tenants, wrong audiences, scope escalation, expired tokens, and overly deep chains.
- [ ] Revocation procedures exist when subject, actor, or delegation relationships change.

## 22. Key Takeaways

- Subject is the entity being represented; actor is the party actually acting on its behalf.
- Delegation preserves the distinction between subject and actor; impersonation may cause downstream services to see only the subject.
- RFC 8693 defines the Token Exchange protocol and related claims; authorization server policy decides who can exchange tokens and which permissions are granted.
- `subject_token` and `actor_token` are inputs requiring verification; their presence alone does not grant permission.
- `act` represents the actor in a JWT; `may_act` can indicate a party permitted to become an actor per policy.
- Target tokens require minimum audience, scope, and lifetime.
- Token Exchange is not OIDC login and does not by itself prove the user just authenticated.
- Downstream APIs must still verify tokens and enforce permissions on specific resources.
- Impersonation requires auditing the actor through a trusted channel if the actor is absent from the target token.
- Revoking a subject token does not necessarily revoke all issued target tokens automatically.

When a service must call an API on behalf of a user, keep separate answers to two questions: **whose permissions are being represented (subject)** and **who is actually making the call (actor)**. Delegation keeps both identities visible across the processing chain; impersonation is suitable only when semantics, scope, and auditing are explicitly controlled.
