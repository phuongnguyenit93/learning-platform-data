# Audience, Resource, and Scope During Token Exchange

OAuth 2.0 Token Exchange allows a client to send an existing token to an Authorization Server (AS) to obtain a new token suited to a target service or subsequent call context. This mechanism frequently appears in multi-service architectures: an API receives an access token from a client and then needs to call another API on behalf of the user or as a workload. Instead of forwarding the original token unchanged through every service, the client can request that the AS issue a new token with audience, resource, and scope restricted to the next step.

These three attributes answer three different questions. **Audience** indicates which recipient the new token is intended for. **Resource** points to the protected resource the client wants to access. **Scope** describes the permissions or operations requested at that resource. Choosing these three attributes properly ensures the token can only be used at the intended service and can only perform the necessary operations.

## 1. When Is Token Exchange Used?

RFC 8693 defines OAuth 2.0 Token Exchange. A client sends an existing token (subject token), optionally a token representing the actor (actor token), along with target and desired permission details to the token endpoint. The AS verifies the incoming tokens, applies policy, and may issue a new token.

For example, an order management application has the following flow:

1. The user logs in to the application and receives an access token intended for the API Gateway.
2. The API Gateway receives a request to read an order.
3. The Gateway needs to call the backend Orders API.
4. The Gateway sends the subject token to the AS to exchange for a token intended for the Orders API.
5. The AS verifies the incoming token, determines whether the gateway is permitted to act in that context, and issues a new token with audience/resource as Orders API and scope `orders.read`.
6. The Gateway calls the Orders API using the new token.

A token intended for the Gateway is not necessarily suitable for calling the Orders API. Exchanging the token lets the AS issue credentials matched to the exact resource and permissions of the next step.

~~~text
Client / user
       |
       | access token for Gateway
       v
API Gateway
       |
       | subject_token + target resource/audience + requested scope
       v
Authorization Server
       |
       | new token restricted to Orders API
       v
API Gateway ----------------------> Orders API
               new access token
~~~

Token Exchange is not a way to decode and modify claims in a JWT. The client does not change audience, subject, or scope itself. The AS decides whether a new token can be issued, and the new token's contents must reflect policy.

## 2. Core Parameters of RFC 8693

Token Exchange is sent to the token endpoint using the grant type:

~~~text
urn:ietf:params:oauth:grant-type:token-exchange
~~~

Key parameters:

| Parameter | Role |
|---|---|
| grant_type | Specifies the Token Exchange grant under RFC 8693. |
| subject_token | Token representing the subject or context being exchanged. |
| subject_token_type | URI identifying the type of `subject_token`, e.g., access token. |
| actor_token | Optional; token representing the actor performing the exchange or acting on behalf of the subject. |
| actor_token_type | URI identifying the type of `actor_token`. |
| audience | Optional; recipient or target service for which the new token is requested. |
| resource | Optional; protected resource the client wants to access, per Resource Indicators. |
| scope | Optional; permissions the client requests in the new token. |
| requested_token_type | Optional; output token type desired by the client. |

Concise example request:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<subject-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&resource=https%3A%2F%2Fapi.example.net%2Forders
&audience=orders-api
&scope=orders.read
~~~

A confidential client must authenticate at the token endpoint using its registered method. Incoming tokens are credentials, so send them only over TLS and never write them to URLs or logs.

## 3. Audience: Who Is the Token Intended For?

Audience identifies the recipient permitted to use the token. For JWT access tokens, the audience is typically expressed via the `aud` claim. The Resource Server must check whether the token was issued for the specific API receiving the request.

Example:

| Token | Audience | Accepting API |
|---|---|---|
| Token for Gateway | gateway-api | API Gateway |
| Token exchanged for Orders API | orders-api | Orders API |
| Token exchanged for Billing API | billing-api | Billing API |

If the Orders API receives a token intended only for `gateway-api`, the API must reject that token even if the signature is valid and the token has not expired. The signature only verifies that the token was signed by the issuer; audience determines which resource the token was issued for.

Audience helps prevent token substitution and reduces the likelihood of a token being used at another API. If every API in a system accepts tokens signed by the same issuer while ignoring `aud`, a token stolen at one service can be tried against others.

Audience should be defined using a stable identifier of the resource server rather than a client-supplied display name. The AS and RS must agree on matching rules, including when multiple audiences exist.

## 4. Resource: Which Resource Does the Client Want to Access?

The `resource` parameter identifies the protected resource the client wants to access. RFC 8707 defines Resource Indicators for OAuth 2.0 and allows a client to specify the resource URI in an authorization request or token request under supported flows.

Example:

~~~text
resource=https://api.example.net/orders
~~~

The resource URI tells the AS which API or resource group the token is requested for. The AS can use that information to choose the audience, policy, permitted scopes, and token type. The `resource` value must be matched against resources registered with or trusted by the AS; do not accept arbitrary URIs merely because the client sent them.

Some systems use the resource URI directly as the audience, while others map the resource URI to an internal audience. This is an AS decision and part of the contract between the AS and RS. Do not assume every implementation turns `resource` into `aud` the same way.

`resource` and `audience` are related but not synonymous:

| Attribute | Primary question | Example |
|---|---|---|
| resource | Which protected resource does the client want to access? | https://api.example.net/orders |
| audience | For which recipient/service is the new token issued? | orders-api |
| scope | Which operations does the client want to perform at that resource? | orders.read |

`resource` usually describes the target resource as a URI; `audience` describes the token recipient per the issuer's semantics and token profile. The AS can map between them, but clear rules are required.

## 5. Scope: What Does the New Token Allow?

Scope describes the permissions the client requests for the new token. Scopes must be defined according to the resource server and AS policy. OAuth 2.0 does not mandate a universal business scope set for all APIs.

Example with Orders API:

| Scope | API-defined meaning |
|---|---|
| orders.read | Read orders within the subject/tenant's permitted scope. |
| orders.update | Update certain order attributes. |
| orders.cancel | Cancel an order if business policy allows. |
| orders.admin | Perform restricted administrative operations. |

The client should request only the minimum scope for the next step. If a service only needs to read order status, it should not request `orders.update` or `orders.admin`.

The AS may grant fewer scopes than requested or reject the entire request. The RS must rely only on the actual permissions in the verified token, not on the scope the client sent in the initial request.

Scope does not by itself prove the user has permission on every order. The Orders API must still check subject, tenant, ownership, membership, order status, and business policy. Scope generally authorizes calling a capability; permissions on individual objects must be evaluated separately.

## 6. Combining Audience, Resource, and Scope

A Token Exchange request should specify both target and permissions:

- `resource`: the protected resource the client wants to call.
- `audience`: the recipient of the new token.
- `scope`: the operations to be performed at the resource.

Example of a gateway needing to read order information:

~~~text
resource = https://api.example.net/orders
audience = orders-api
scope    = orders.read
~~~

The AS checks:

1. Is the subject token valid and issued by a trusted issuer?
2. Does the subject token represent a subject allowed to access the Orders API?
3. Is the client requesting the exchange allowed to obtain a token for the Orders API?
4. Is the resource URI in the list of registered/permitted resources?
5. Does the audience match the resource and policy?
6. Is the requested scope within the source permissions and authorization policy?
7. Is the actor permitted to act on behalf of the subject?

If all conditions pass, the AS issues a new token with the audience/resource and scope allowed by policy. If the requested scope exceeds source permissions, the AS may narrow the scope or reject; it must not escalate permissions.

## 7. Scope Downscoping During Token Exchange

Downscoping means issuing a new token with fewer permissions than the source token. This is an important goal of Token Exchange in multi-service architectures.

Example:

| Attribute | Source token | New token |
|---|---|---|
| Audience | gateway-api | orders-api |
| Scope | orders.read orders.update billing.read | orders.read |
| Lifetime | 30 minutes remaining | 5 minutes |
| Purpose | Call Gateway API | Read order data only |

The new token has a smaller scope, shorter lifetime, and is restricted to the target service. If the new token is compromised, the expected impact is smaller than using a broadly privileged source token.

Downscoping must be enforced by the AS. The client cannot delete scopes from a JWT payload and treat the token as narrowed. If the JWT is signed, editing claims invalidates the signature; if it is an opaque token, the client cannot alter permissions on the AS side either.

Not every AS automatically grants an exact subset of scopes. The AS must have a clear policy governing the relationship between source scopes, requested scopes, and granted scopes. Some scopes may be granted based on application permissions, consent, or additional policy—not just simple string intersection.

## 8. Subject Token and Actor Token

Token Exchange distinguishes subject and actor:

- **Subject token** carries context about the subject toward whom or on whose behalf the action is directed.
- **Actor token** is optional and represents the actor requesting or performing the action in a delegation context.

Example:

- Alice is the subject.
- API Gateway is the actor directly calling the AS to exchange the token.
- Orders API is the resource server receiving the new token.

The AS needs to know whether Alice has permission to read orders and whether the Gateway is permitted to represent Alice in this flow. Holding a subject token must not automatically allow any client to exchange tokens on behalf of the subject.

In a JWT profile, the `act` claim can represent actor context in a defined format. Some implementations also use nested actor information to represent a delegation chain. The RS must interpret these claims only according to the profile committed to by the issuer; it must not infer semantics from an arbitrary field.

Subject and actor should not be collapsed into a single user ID. If the gateway calls an API on Alice's behalf, audit logs need to record Alice as the subject and Gateway as the actor. If a workload makes an app-only API call, do not fabricate a user to make the token look like a delegated token.

## 9. Impersonation and Delegation

Token Exchange can be used in impersonation or delegation models, but RFC 8693 does not force every AS to implement the same business interpretation. Policy must clearly define:

| Model | Meaning | Required controls |
|---|---|---|
| Impersonation | Actor is allowed to act with the subject's identity per specific policy. | Explicit impersonation permission, actor auditing, tight scope and lifetime. |
| Delegation | Actor acts on behalf of subject while actor remains identifiable. | Subject and actor kept distinct; actor permissions constrained by grant/policy. |
| App-only | Client/workload acts on its own using application permissions. | Do not simulate a user subject; constrain client, resource, and scope. |

Impersonation carries high risk because downstream systems may see the action as if the subject performed it directly if actor context is omitted. If the business requires delegation, preserve the actor trail in the token or audit logs. Do not silently convert a delegated request into a broader app-only request.

## 10. Example Request and Response

Example of a gateway requesting a token for the Orders API on Alice's behalf:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <gateway-client-auth>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<alice-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&actor_token=<gateway-actor-token>
&actor_token_type=urn:ietf:params:oauth:token-type:access_token
&resource=https%3A%2F%2Fapi.example.net%2Forders
&audience=orders-api
&scope=orders.read
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
~~~

The AS may return:

~~~json
{
  "access_token": "<new-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

The response indicates the issued token type, token type, lifetime, and granted scope. The client must use the new token for the Orders API and stop sending the original subject token if that token is not intended for this resource.

This example illustrates the protocol. How the AS maps audience/resource, requires an actor token, and structures claims in the access token depends on the deployed policy and profile.

## 11. Verifying the New Token at the Resource Server

The Orders API must treat the new token as an independent access token and verify it completely. The fact that the token was created via Token Exchange does not reduce verification requirements.

The RS should check:

1. Signature or token status per the issuer's mechanism.
2. Whether the issuer is on the trusted list.
3. Whether the audience includes the Orders API.
4. Whether the token type and profile match an API access token.
5. Whether `exp`, `nbf`, and time conditions are valid.
6. Whether the scope contains `orders.read` or the permission required by the endpoint.
7. Whether the subject and actor are interpreted correctly per profile.
8. Whether the subject has permissions on the specific order/tenant.
9. Whether the client/actor is still permitted to operate if policy requires status checks.

Do not accept an ID token as a token to call the Orders API. Do not verify only the signature and skip the audience check. Do not trust an actor or subject sent by the Gateway in HTTP headers if they are not proven by a token or trusted delegation mechanism.

## 12. Constraining Resource and Audience to Prevent Confused Deputy

A confused deputy occurs when a broadly privileged service is exploited by a client to perform an action the client is not allowed to perform itself. In Token Exchange, a Gateway may be permitted to call multiple APIs. If the Gateway accepts arbitrary resource URIs and scopes from external requests and exchanges tokens without applying policy, the Gateway can become a confused deputy.

Countermeasures:

- Allowlist the resources/audiences that a client is permitted to request.
- Bind the client ID to specific resources and scopes.
- Verify the subject token before exchanging.
- Verify that the actor/client is allowed to represent the subject.
- Constrain the new scope according to policy and source permissions.
- Do not let external clients arbitrarily specify an audience.
- Audit subject, actor, target resource, requested scope, and granted scope.
- The Resource Server must still perform object-level authorization.

The AS should treat resource/audience as inputs requiring policy checks, not parameters to echo verbatim into the token. A client authorized to call the Orders API does not automatically have permission to request a token for the Admin API.

## 13. Controlling the Delegation Chain

In a multi-service architecture, a request may pass through multiple actors:

~~~text
Alice
  |
  v
Web application
  |
  v
API Gateway
  |
  v
Order orchestration service
  |
  v
Orders API
~~~

Each token exchange must clearly retain the original subject, current actor, and target resource. If the new token is exchanged further, the AS must apply policy to the actor chain and prevent the delegation chain from escalating permissions at each step.

Some principles:

- Each service may only exchange tokens for authorized downstream resources.
- Do not allow an actor to add another actor to the chain if the AS does not permit it.
- Do not lose the original subject when business logic requires user-based auditing.
- Limit actor chain depth/length by policy if supported by the system.
- Resource Servers trust only actor claims issued and verified by the issuer.
- Audits must maintain a correlation ID across all exchanges.

Token Exchange is not a mechanism for carrying full request history. If multi-step tracing is needed, use separate audit/correlation metadata and avoid stuffing unnecessary data into the token.

## 14. Scope and Source Permissions When Exchanging Tokens

The AS must define the relationship between permissions in the subject token, permissions of the actor/client, and permissions requested for the new token. This can be viewed as multiple conditions that must all be satisfied:

- The subject has the necessary permissions or consent for the operation.
- The client/actor is permitted to perform the exchange and call the target resource.
- The requested resource is within the scope the client is allowed to access.
- The requested scope is permitted by policy.
- Additional conditions such as tenant, transaction, risk level, or lifetime are all met.

Do not assume the subject token's scope alone is sufficient. A gateway may have application permissions to call an API without permission to represent every user. Conversely, a user may have permission on a resource while the calling client is not authorized to use that delegation flow.

Example: Alice has `orders.read`, but the client is only registered for `billing-api`. The client cannot ask the AS to exchange the token for `orders-api` merely because Alice's subject token contains `orders.read`. The AS must check both client permissions and the target resource.

## 15. Lifetime and Lifecycle of the New Token

The new token should generally have a lifetime suited to the downstream task and no longer than necessary. The AS may issue a shorter-lived token than the source token to reduce impact if the token leaks.

Factors to consider:

- Time required to complete the downstream task.
- Remaining lifetime of the subject token.
- Client and resource policies.
- Sensitivity of the scope.
- Ability to revoke or check token status.
- Actor chain and potential token caching across multiple services.

Do not assume token exchange always extends the source token's lifetime or always preserves `exp`. The AS must apply policy to decide the new token's lifetime.

If the new token is a bearer token, protect it as a sensitive credential: send only over TLS, restrict storage locations, avoid logging, and do not forward it to other resources. If the ecosystem supports sender-constrained tokens, consider binding the token to the client in accordance with the threat model.

## 16. Common Mistakes When Choosing Audience, Resource, and Scope

| Mistake | Consequence | Prevention |
|---|---|---|
| Ignoring audience | Token may be usable at another API. | Bind `aud` to the receiving resource server. |
| Using arbitrary resource URI from request | AS may issue tokens for out-of-policy resources. | Allowlist and register resources; check client-resource relationship. |
| Treating resource and audience as one field | Incorrect mapping of token recipient or resource. | Define resource URI and audience identifier clearly; configure mapping at AS. |
| Requesting overly broad scope | New token has more privileges than downstream needs. | Least privilege and policy-enforced downscoping. |
| Trusting client-requested scope as granted scope | RS permits operations not present in the token. | Use only actual scopes in the token/introspection response. |
| Checking only subject permissions | Unauthorized client/actor can exchange tokens on subject's behalf. | Check subject, actor/client, and delegation policy. |
| Merging actor with subject | Loss of audit trail of who performed the action. | Keep actor context and separate audits. |
| Gateway exchanges tokens using any caller-sent parameters | Gateway becomes a confused deputy. | Allowlist resource/audience/scope policy and verify subject token. |
| Forwarding source token unchanged to every downstream API | Token has overly broad audience or wrong resource. | Exchange separate tokens for each required resource. |
| RS checks only signature | Valid token with wrong audience/scope is still accepted. | Verify issuer, audience, token type, scope, and resource policy. |
| Assuming token exchange automatically downscopes | New token may retain unexpectedly broad permissions. | AS must enforce scope-issuance policy; client verifies returned scope. |

## 17. Token Exchange Design Checklist

Before deployment, verify:

- The AS supports RFC 8693 and clearly publishes accepted subject/actor token types.
- The client authenticates at the token endpoint per registration.
- The subject token is verified for issuer, signature/status, audience, lifetime, and token type.
- The actor token is verified if the flow requires actor context.
- The resource URI is on the AS's trusted resource list.
- The new audience accurately identifies the receiving resource server.
- Requested scope is minimal and checked by the AS against source permissions, client, actor, and policy.
- The AS can reject or grant fewer permissions when the request exceeds policy.
- The new token has a lifetime and token type suited to the task.
- The Resource Server verifies issuer, audience, token type, scope, and permissions on the resource.
- Actor and subject are kept distinct in the token profile and audits.
- Controls exist against confused deputy, token substitution, and actor-chain abuse.
- Input/output tokens never appear in logs, URLs, or telemetry.
- Tests cover disallowed resources, wrong audiences, over-privileged scopes, unauthorized actors, and expired subject tokens.

## 18. Principles to Remember

1. Token Exchange under RFC 8693 exchanges a source token for a new token per Authorization Server policy.
2. The subject token represents the subject; the optional actor token represents the actor acting in the exchange context.
3. Audience identifies the token recipient; Resource specifies the requested protected resource; Scope describes the permissions needed at the resource.
4. The AS may map a resource URI to an audience, but explicit rules are required.
5. Requested scope does not equal granted scope; clients and RSs must rely on actual permissions in the new token.
6. Downscoping limits the new token's permissions, but must be enforced by the AS.
7. The client must be authorized to exchange tokens for a specific resource/audience; holding a subject token does not grant permission to represent the subject at every API.
8. Keep actor and subject separate to avoid losing delegation and audit trails.
9. The Resource Server must verify audience, scope, and per-resource permissions; a valid signature is not enough.
10. Resource allowlisting, client/actor checks, and scope restriction help prevent confused deputy and privilege escalation.

Token Exchange is valuable when a request must traverse multiple services with different permission boundaries. Choosing the right resource and audience ensures the token reaches the right destination; choosing minimal scope limits operations; keeping subject and actor distinct helps downstream services understand who is being represented and which service performed the action. The AS must enforce all of these policies before issuing a new token.
