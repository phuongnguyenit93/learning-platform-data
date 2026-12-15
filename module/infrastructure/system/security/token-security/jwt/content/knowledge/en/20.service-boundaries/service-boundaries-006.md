# Cross-Service Delegation and Preserving Subject Context

## 1. Why is cross-service delegation harder than authenticating a single request?

In a multi-service architecture, a request often traverses several components before completing the business flow. For example, a user requests to create an order; the API gateway forwards the request to the order service, the order service calls the inventory service to reserve stock, and then calls the payment service to process payment.

Each service needs to know at least two things:

- **Who is the subject?** The user or principal on whose behalf the action is being performed.
- **Who is the actor?** The client or service executing the action at the current hop.

If only a user ID string is passed via a header, the downstream service has no reliable proof that the user ID was authenticated. If only the service identity is passed, downstream may know the order service is calling, but will not know which user's request the operation belongs to or what permissions that user holds.

If the user's raw access token is passed verbatim through every service, the token may carry an overly broad audience, scopes larger than needed, and a lifetime longer than necessary. A compromised service could then reuse the token elsewhere.

Cross-service delegation design must preserve subject context, record the actor, restrict permissions per hop, and maintain clear trust boundaries. **Never lose the user's identity, and never turn the user's identity into unlimited authority for every service.**

This lesson belongs to the **Service Boundaries** chapter of the **Security - JSON Web Token (JWT)** module. Content applies generally to OAuth 2.0, JWT, API gateways, microservices, and background processing systems; it is independent of Java or any framework.

## 2. Subject and actor are two distinct identities

### 2.1. Subject: the party whose permissions are represented

The subject is the principal whose access permissions the token represents. In a logged-in user flow, the subject is typically the end user. In some system flows, the subject may be a workload or service principal.

Example:

- User `user-42` requests to view their order.
- Service `order-service` handles that request.
- Service `inventory-service` checks stock availability.

Here, the subject of the business request is `user-42`, even though the inventory service did not directly receive the request from the browser.

### 2.2. Actor: the component performing the action

The actor is the client or service executing the operation at a given point. In the example:

- First hop: the actor may be `web-client` or BFF.
- Next hop: the actor is `order-service`.
- Subsequent hop: the actor is `inventory-service` if it calls another service.

The actor is not necessarily the subject. A service can act on behalf of a user without becoming that user.

### 2.3. Why should the subject not be overwritten with the service identity?

If the order service calls the inventory service using its own credential and downstream only sees `sub=order-service`, the user context `user-42` has vanished. The inventory service cannot enforce policies based on user, tenant, or data ownership.

Conversely, if the order service merely forwards the user's access token without actor information, the system loses the ability to audit which service performed the operation. During investigations, it becomes hard to distinguish the user directly calling an API from an internal service exercising permissions on their behalf.

A sound model keeps subject and actor separate, while clearly defining which permissions belong to the user and which belong to the service.

## 3. Delegation context to preserve across hops

### 3.1. Important information

A cross-service delegation context typically includes:

| Component | Meaning | Example |
| --- | --- | --- |
| Subject | Principal whose permissions are represented | `user-42` |
| Actor/client | Component performing the action | `order-service` |
| Issuer | System that issued the token | `https://identity.example` |
| Audience/resource | Service permitted to receive the token | `https://inventory.internal` |
| Scope/permission | Permissions granted for this hop | `inventory.reserve` |
| Tenant | Organization/customer boundary | `tenant-7` |
| Token/session ID | Identifier for auditing or revocation | `jti`, session ID |
| Lifetime | Validity window of the credential | `exp`, `nbf` |
| Delegation chain | Sequence of participating actors | gateway → order → inventory |
| Request context | Business correlation identifier | correlation ID |

Not all information needs to live inside a JWT. Include only the claims needed for downstream to verify and decide permissions. Correlation IDs, trace IDs, and observability data should usually be passed via a dedicated tracing mechanism.

### 3.2. Preserving subject does not mean keeping all permissions

The subject can remain `user-42` across multiple hops, while scopes must be narrowed per task:

~~~text
User request:
  subject = user-42
  requested action = create order

Order service:
  needs orders.create

Inventory service:
  needs inventory.reserve

Payment service:
  needs payments.authorize
~~~

The inventory service does not need the `payments.authorize` permission. The payment service does not need permission to read the entire user profile. Preserving the subject tells downstream policies who is represented; restricting scope ensures each service performs only its assigned work.

### 3.3. Context is not a credential

An internal context object or headers like `X-User-Id`, `X-Tenant-Id`, or `X-Actor-Service` can be useful for logging and routing. However, if a client can send or modify them, those values are not authentication evidence.

Use identity information to make security decisions only when it comes from a verified token, a token exchange issued by a trusted authorization server, an assertion signed and verified under an explicit contract, or an authenticated workload identity channel bound to the service.

Never turn correlation headers or tracing metadata into a source of authority.

## 4. Example architecture: from user to multiple services

### 4.1. Business flow

Suppose an e-commerce application has the following components:

~~~text
Browser
   |
   v
API Gateway / BFF
   |
   v
Order Service
   |-------------------|
   v                   v
Inventory Service   Payment Service
   |                   |
   v                   v
Warehouse Service   Payment Provider
~~~

User `user-42` creates an order. The order service needs to reserve inventory and process payment. Each downstream service has its own data and permission boundaries:

- Order service can create orders for a valid subject.
- Inventory service may only reserve item quantities for that order.
- Payment service may only authorize the amount per order and policy.
- Warehouse service may only create a pick request once business conditions pass.

### 4.2. Identity and permissions at each hop

| Hop | Subject | Actor | Audience | Required permissions |
| --- | --- | --- | --- | --- |
| Browser → Gateway | `user-42` | `web-client` | `orders-api` | `orders.create` |
| Gateway → Order | `user-42` | `api-gateway` or BFF | `order-service` | `orders.create` |
| Order → Inventory | `user-42` | `order-service` | `inventory-service` | `inventory.reserve` |
| Order → Payment | `user-42` | `order-service` | `payment-service` | `payments.authorize` |
| Inventory → Warehouse | `user-42` if business logic requires preserving subject | `inventory-service` | `warehouse-service` | `warehouse.pick` |

The subject can be preserved end-to-end, while audience and scope change according to the receiving service. The actor also changes at each hop.

### 4.3. Services must verify independently

Every downstream service must verify the token or credential sent to it. Never assume that because the gateway verified a request, downstream services need no verification; that requests from an internal network are inherently trustworthy; that a token with a valid signature is acceptable for any audience; or that an upstream service is permitted to call every downstream API.

The gateway is an important control layer, but it does not replace authentication and authorization at each resource server boundary.

## 5. Token forwarding and token exchange

### 5.1. What is token forwarding?

Token forwarding is when an upstream service passes an existing access token along to a downstream service:

~~~text
Client -- user access token --> Order Service
Order Service -- same token --> Inventory Service
~~~

This approach is simple and can be suitable when the original token was explicitly issued for multiple resources that need to receive it. However, verify:

- Does `aud` include the downstream service?
- Is scope restricted to match downstream needs?
- Does downstream accept the same token profile and issuer?
- Is the token sender-constrained or client-bound?
- Is the token exposed to services that do not need those permissions?

If the token only has audience `orders-api`, the inventory service must not accept it just because the order service forwarded it. Never edit the `aud` claim inside a signed token; changing the audience requires a new token issued by a trusted issuer.

### 5.2. Risks of forwarding the raw token

Broad token forwarding can result in tokens with overly wide audiences becoming multi-service credentials, scopes exceeding what downstream needs, multiple services reusing the token throughout its remaining lifetime, difficulty identifying the acting actor, a compromised service replaying the token at other resources, or unnecessary claims/data being widely distributed.

Do not treat a user token as a "context header" to be broadcast freely.

### 5.3. What is token exchange?

**OAuth 2.0 Token Exchange** per RFC 8693 allows a client to send an existing token to the authorization server to obtain another token tailored to a new resource, audience, or purpose.

~~~text
User access token for Order API
            |
            v
      Order Service
            |
            | subject token + authenticated actor
            v
   Authorization Server
            |
            | issue token for Inventory API
            v
  Inventory-scoped access token
~~~

Token exchange allows the authorization server to enforce centralized policy:

- Verify the subject token and actor/client.
- Check whether the actor is permitted to represent the subject.
- Determine the target audience/resource.
- Narrow scopes to the downstream task.
- Set an appropriate lifetime.
- Record the actor in the delegation context when supported by the profile.

Token exchange does not automatically make a system secure. The authorization server must enforce strict policies; if it lets any service exchange tokens for arbitrary privileges, token exchange merely shifts the risk to a central endpoint.

### 5.4. When to choose which?

| Criterion | Forward existing token | Token exchange |
| --- | --- | --- |
| Implementation simplicity | Usually simpler | Requires authorization server support |
| Downstream audience | Token must already include the matching audience | Can issue a token for the target audience per policy |
| Scope | Uses current scope, which may be too broad | Can narrow scope per hop |
| Actor chain | May be missing or unclear | Can represent actor/delegation more clearly |
| Lifetime | Uses original token lifetime | Can issue a shorter lifetime |
| Revocation and audit | Depends on original token and logs | Can be managed per token exchange and policy |
| Best suited for | Tokens intentionally designed for the exact resource set | Multiple services, dedicated audiences, and explicit delegation |

Choose forwarding only when the token was intentionally issued for the receiving resource. When changing audience, reducing privileges, or recording the actor is needed, token exchange is usually more suitable.

## 6. OAuth 2.0 Token Exchange per RFC 8693

### 6.1. Components of a token exchange request

RFC 8693 defines the grant type:

`urn:ietf:params:oauth:grant-type:token-exchange`

The request can include `subject_token`, `subject_token_type`, `actor_token`, `actor_token_type`, `requested_token_type`, target `audience` or `resource`, and desired `scope` in the new token.

Illustrative example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<USER_ACCESS_TOKEN>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&audience=https%3A%2F%2Finventory.internal
&scope=inventory.reserve
~~~

This is a conceptual request. Client authentication, token types, audience, scope, and how `actor_token` is sent must follow the authorization server's configuration and policy. Not every authorization server supports all parameters or all token types.

### 6.2. What must the authorization server verify?

Before issuing a new token, the authorization server must:

1. Authenticate the client/service requesting the exchange.
2. Verify the subject token: issuer, signature/introspection, expiration, audience, and status.
3. Verify the actor token if provided in the request.
4. Check that the actor is authorized to act on behalf of the subject in this context.
5. Check that the target resource/audience is registered and permitted.
6. Compute the intersection of subject permissions, actor permissions, client policy, and resource needs.
7. Restrict the lifetime and type of the issued token.
8. Log the outcome and delegation context for auditing.

Never issue a token simply because the subject token is valid. A valid user token does not mean every service is allowed to exercise the user's authority.

### 6.3. What should the new token contain?

The new token must be issued according to an access-token profile understood by the resource server. A token might contain:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://inventory.internal",
  "client_id": "order-service",
  "scope": "inventory.reserve",
  "iat": 1760000000,
  "exp": 1760000300,
  "jti": "exchanged-token-unique-id",
  "act": {
    "sub": "order-service"
  }
}
~~~

This is an illustrative claims example, not a mandatory template for every deployment. `client_id` and `act` have profile-dependent semantics; the resource server must know the exact issuer and profile issuing the token. `sub` preserves the subject, and `act` represents the actor under the RFC 8693 model.

### 6.4. Token exchange is not re-logging in the user

Token exchange is typically a server-to-server operation based on an existing subject token and the privileges of the exchanging client. It does not mean a service is permitted to impersonate users or fabricate arbitrary `sub` values.

If the subject token is invalid, expired, or lacks sufficient privileges, the authorization server must reject the exchange. If the actor is not allowed to represent the subject, it must also reject.

## 7. Representing subject and actor in JWTs

### 7.1. The sub claim

The `sub` claim identifies the subject of the token per issuer and token profile. For delegated access tokens, the subject usually remains the end user whose authority is represented, even while the request is processed by services.

Do not overwrite `sub` with the service name at each hop if the goal is to preserve user context. If a service needs a credential for its own authority, use a separate service identity token or a token model with clearly defined subject and actor.

### 7.2. The act claim in RFC 8693

RFC 8693 defines the `act` claim to represent the actor to whom authority has been delegated:

~~~json
{
  "sub": "user-42",
  "act": {
    "sub": "order-service"
  }
}
~~~

In this example, the subject remains `user-42`, while the current actor is `order-service`. The resource server can use both for auditing or enforcing policies—for example, allowing only the order service to perform delegated inventory operations.

### 7.3. Nested actor chains

When delegation passes through multiple actors, the `act` claim can contain the preceding actor inside a nested `act`:

~~~json
{
  "sub": "user-42",
  "act": {
    "sub": "inventory-service",
    "act": {
      "sub": "order-service",
      "act": {
        "sub": "api-gateway"
      }
    }
  }
}
~~~

The outermost actor is the current actor being represented; nested actors record the prior delegation chain per RFC 8693 structure. Establish how the chain is interpreted and limit nesting depth to avoid token bloat or unwieldy audit data.

### 7.4. Do not invent custom actor claims without a contract

Some systems use custom claims like `service`, `caller`, `client`, `delegated_by`, or header `X-Actor`. These names do not carry standardized semantics on their own.

If using custom claims, define their schema and semantics, specify who may issue them, define verification rules and delegation ordering, distinguish current actors from prior actors, and set versioning and compatibility policies.

Do not use `azp` in ID Tokens as a general substitute for actor claims across all access tokens. `azp` has OpenID Connect semantics and must be used in its proper context.

## 8. Restricting audience and scope at each hop

### 8.1. Audience identifies the resource receiving the token

The `aud` claim indicates the intended recipient of the JWT. A resource server must verify its own audience per policy. A token intended for the order service is not automatically valid at the inventory service.

~~~text
Token A:
  aud = order-service
  scope = orders.create

Token B:
  aud = inventory-service
  scope = inventory.reserve
~~~

Never edit `aud` on Token A and send it to the inventory service. Only a trusted issuer may issue Token B after checking delegation.

### 8.2. Narrow audiences reduce blast radius

Multi-audience tokens may be needed in certain profiles, but the more resources that accept the same bearer token, the greater the impact if that token leaks.

Prefer one clear audience per resource server or resource group sharing the same trust boundary; split tokens when permissions and resources differ; avoid generic audiences like `internal` across all services if that erases recipient distinction; verify exact audience at every service.

### 8.3. Scope must be narrowed, never self-escalated

The downstream token's scope must remain within what policy permits. Conceptually:

~~~text
effective scopes =
    subject permissions
  ∩ actor permissions
  ∩ client policy
  ∩ target resource policy
  ∩ requested scopes
~~~

This is a mental model of permission intersection, not a mandatory OAuth formula. The authorization server needs to enforce specific policies and never grant scopes solely because the client requested them.

For example, a user may create orders, yet the order service may only request inventory reservation for the order being processed. Token exchange should not grant extra `inventory.admin` or full-warehouse read permissions.

### 8.4. Scope does not replace resource checks

The `orders.read` scope may permit calling the read-orders capability, but does not necessarily permit reading every order. The resource server still needs to check object-level authorization:

- Does the subject have permission on this order ID?
- Does the order belong to the right tenant?
- Is the actor permitted to read data on behalf of the subject?
- Is the action appropriate for the business state?

Do not use a broad scope to skip ownership checks or tenant isolation.

## 9. Service identity and user delegation

### 9.1. Service-to-service authentication

Service identity proves which workload is connecting. It can be authenticated via mTLS, workload identity, client credentials, or an equivalent mechanism.

~~~text
order-service -- mTLS/workload identity --> inventory-service
~~~

Service identity answers: "Who is connecting to me?" It does not necessarily answer: "Which user requested this action?".

### 9.2. User delegation

User delegation carries the subject's permission context and indicates that the actor is permitted to act on behalf of the subject:

~~~text
subject = user-42
actor = order-service
audience = inventory-service
scope = inventory.reserve
~~~

### 9.3. Both layers may be required simultaneously

A downstream service may need to verify simultaneously:

1. The caller's workload identity via mTLS or client authentication.
2. A delegated access token with matching subject, actor, audience, and scope.

This ensures the token cannot be stolen and used by a different workload. If the token is sender-constrained with mTLS or DPoP, verify the binding according to the profile.

### 9.4. Separating service authority from acting on behalf of a user

A service may require two kinds of authority:

- **Service authority:** operational workload permissions, such as reading configuration or writing metrics.
- **Delegated user authority:** permissions to perform business operations on behalf of a user, such as reserving stock for an order created by that user.

Never merge both kinds of authority into a single broad token. Separating credentials and policies prevents a service from accidentally using system privileges to bypass user permissions.

## 10. Preventing confused deputy and ambient authority

### 10.1. What is a confused deputy?

A confused deputy occurs when a component with high privileges is persuaded to exercise that privilege on behalf of a party that lacks corresponding authority.

For example, the order service holds a service credential with permission to call the payment service; a user sends a request asking to pay for a charge that does not belong to their order; the order service fails to check the relationship between subject, order, and payment, and uses its broad service authority to execute the payment on the user's behalf.

Downstream sees a trusted service, yet the service exercised privileges beyond the subject's intent and permissions.

### 10.2. Risk-reduction principles

- Keep subject and actor separate.
- Bind tokens to the target audience.
- Narrow scopes per task.
- Downstream checks whether the actor is permitted to perform that action.
- Check subject-resource-tenant relationships.
- Never allow upstream to self-assert subjects via headers.
- Separate service authority from delegated user authority.
- Never use an admin service credential to execute all user operations.

### 10.3. Avoid ambient authority

Ambient authority is authority present in the environment that code can use without being explicitly granted it for each action—for example, a service holding a system-wide admin token in an environment variable and using it for every request.

Prefer credentials with specific audience and scope, short lifetimes, obtained when needed, and bound to the operation. Never pass broad admin tokens across hops just for convenience.

## 11. Trust boundaries and each service's responsibilities

### 11.1. Each service is an independent resource server

A service receiving a delegated token must verify that the issuer is on the trusted list, signature and algorithm comply with policy, audience matches the current service, token is active, subject format and issuer context are valid, actor is permitted to call this resource, scope/permissions satisfy the endpoint, tenant and object-level constraints pass, and sender constraints pass if required by the token.

Never trust claims just because they appear inside a JWT. Signatures must be verified and the agreed profile/token contract applied.

### 11.2. Upstream cannot self-issue downstream permissions

The order service can request a token exchange with `audience=inventory-service`, yet the authorization server decides whether to grant it. The order service must not sign an internal JWT itself and expect the inventory service to trust it, unless the architecture has a clearly governed internal issuer and explicit policy.

### 11.3. Downstream must check object-level authorization

Even when the token is valid and scope matches, the inventory service must verify that the reservation request belongs to a valid order, the tenant matches, the quantity is allowed, and the order state permits it.

Never let a delegated token become blanket access to every object in a resource server.

### 11.4. Do not rely on the internal network

A private network, service mesh, or firewall reduces attack surface, but does not prove every request is legitimate. An internal service can be compromised or misconfigured. Authentication and authorization must still be enforced at service boundaries.

## 12. Context in asynchronous systems

### 12.1. Queues and background jobs

Not all business operations finish inside a single HTTP request. The order service may emit an event for the inventory service to process seconds or minutes later.

Do not store a short-lived user access token in a message queue expecting it to remain valid when the worker runs. The token can expire before the message is processed; persisting bearer tokens in queues also widens where credentials can leak.

### 12.2. Separating business context from bearer credentials

An event might carry:

~~~json
{
  "event_id": "evt-1001",
  "order_id": "order-900",
  "requested_by": "user-42",
  "tenant_id": "tenant-7",
  "operation": "reserve-inventory",
  "correlation_id": "trace-abc"
}
~~~

This is business/correlation data, not proof of authority. The consumer must authenticate the message source and check permissions per policy. If delegated authorization is required at execution time, the worker can exchange a still-valid delegation assertion or obtain a fresh token from the authorization server under job policy.

### 12.3. Long-running jobs

For long-running jobs, record who requested the job and which service initiated it; store the approved tenant, resource, and action; decide whether permissions are evaluated at job creation or re-evaluated at execution; avoid persisting raw bearer tokens long-term unnecessarily; issue short-lived credentials for the worker and target audience; provide a mechanism to cancel jobs upon user/session revocation if business logic requires; audit actor and subject at both request and execution time.

If user permissions change after a job is created, policy must specify whether the job continues with the locked-in decision or is re-evaluated. Never let behavior depend accidentally on whether an old token happens to remain unexpired.

### 12.4. Events are not authorization assertions

The `requested_by` field in a JSON message is just data. A compromised producer can emit fake events with any user ID. If the consumer must trust subject/actor, authenticate the producer using workload identity, protect message integrity and provenance, use tokens or assertions signed by a trusted issuer, bind assertions to audience/operation/lifetime, and check message IDs to prevent business replay.

Never use correlation IDs or trace baggage as delegation evidence.

## 13. Trace context and authorization context

### 13.1. Trace IDs are not identities

Distributed tracing typically propagates trace IDs, span IDs, and baggage across services. They help correlate logs and measure latency, but they are not credentials.

Never place `sub`, roles, or sensitive permissions in baggage and trust them downstream. Trace context can pass through proxies, queues, or observability systems outside the authorization trust boundary.

### 13.2. Correlation IDs should stay separate from JWTs

A correlation ID can be generated at the gateway or ingress and passed across services to link logs. It does not need to reside inside a JWT and should not determine permissions.

If a token must be bound to a specific request, use an appropriate standard sender-constraint or proof mechanism; a self-asserted trace ID does not cryptographically bind a token to a request.

### 13.3. Logging subject and actor

Audit logs should separately record the verified subject, current actor, issuer and audience, requested resource/action, authorization decision, safe token ID/fingerprint when needed, and correlation/trace ID.

Never log raw bearer tokens. Minimize PII and apply retention/access policies to audit logs.

## 14. Tenant isolation in delegated authorization

### 14.1. Tenant is a permission constraint

In multi-tenant systems, a subject may belong to multiple tenants or hold different roles per tenant. Tokens must carry or link to a verified tenant context per profile.

Downstream must verify whether the tenant in the token is valid for the issuer and subject, whether the resource belongs to that tenant, whether the actor/service is allowed to operate within that tenant, and whether the request attempts to alter the tenant ID to access other data.

Never trust `X-Tenant-Id` from a client unless verified against identity and authorization policies.

### 14.2. Tenants in token exchange

The authorization server can issue downstream tokens bound to a specific tenant when policy allows. If a subject has permission in tenant A but not tenant B, an exchange for a tenant B resource must be rejected.

Never let clients arbitrarily request a tenant and inject that value into a token. Tenant must be verified from subject permissions and trusted business context.

### 14.3. Preventing cross-tenant confused deputy

A service authorized to access data across multiple tenants can accidentally use service authority to cross a user's tenant boundary. Therefore, downstream must simultaneously check:

`subject permission + actor permission + tenant boundary + resource ownership`

A generic scope like `orders.read` does not inherently permit reading every order across every tenant.

## 15. Lifetime, revocation, and delegation lifecycle

### 15.1. Downstream tokens should be short-lived

Token exchange typically creates new tokens with lifetimes matching the downstream hop. There is no need to keep an inventory service token alive as long as a user session's refresh token.

Lifetimes should cover the needed work, accounting for clock skew and processing time, without lasting longer than necessary. Long-running jobs should obtain fresh credentials per policy rather than using a single long-lived bearer token.

### 15.2. Revoking original and exchanged tokens

Revoking a subject token does not automatically ensure every issued exchanged token is invalidated immediately. If downstream verifies JWTs strictly statelessly, an exchanged token may remain valid until `exp`.

Depending on requirements, use short TTLs, token introspection or revocation state, session/family versions, denylists for specific tokens, or revocation notifications to resource servers.

Trade-offs between immediate revocation, latency, fault tolerance, and lookup cost must be explicitly designed.

### 15.3. Delegation must not outlive subject lifetime

The authorization server should not issue downstream tokens with lifetimes exceeding the policy bounds of the subject token or source session if that allows permissions to persist beyond the original intent.

A prudent rule is capping the new token's lifetime by the remaining lifetime of the source credential, client policy, resource policy, and maximum delegation lifetime. This is a common safety policy, not a uniform mandatory calculation across all profiles.

## 16. Sender-constrained tokens and per-hop protection

### 16.1. Bearer token risks

A bearer token can be used by anyone possessing the token. As tokens are forwarded across multiple services, the number of places able to read or log the token grows.

### 16.2. Binding tokens to clients

Mechanisms such as mTLS or DPoP can bind tokens to clients/keys:

- mTLS binds an access token to a client certificate per the applicable profile.
- DPoP uses proof-of-possession tied to the client's key and the request.

Downstream must verify sender constraints strictly according to the profile. Simply adding a `cnf` or `jkt` claim without performing proof validation is insufficient.

### 16.3. Sender constraint does not replace audience/scope

A token bound to a client key still requires the right audience, minimal scope, valid lifetime, and clear subject/actor. Sender constraints reduce the chance of stolen tokens being used from another client; they do not grant extra business permissions.

## 17. Cross-service delegation design workflow

### 17.1. Step 1: identify subject and actor

For each operation, answer who requested the action, who is executing at the current hop, which services are allowed to act on behalf of the subject, whether an actor chain is needed for auditing, and which services only need their own workload permissions.

### 17.2. Step 2: identify per-hop resources and permissions

List every downstream resource, audience, and minimal scope. Never grant aggregate scopes simply because upstream involves multiple business steps.

### 17.3. Step 3: choose how permissions are conveyed

- Forward tokens if the original token was issued for the exact resource and permissions.
- Use token exchange when a new audience, narrower scope, or actor chain is needed.
- Use client credentials/service identity for pure service operations not representing a user.
- Use custom assertions only with an explicit contract, issuer, and validation policy.

### 17.4. Step 4: define authorization server policies

Specify which clients may exchange, which subject token types are accepted, which actors may represent subjects, which audiences may be requested, and which scopes may be granted. Enforce allowlists and lifetime limits.

### 17.5. Step 5: verify downstream

Each service verifies signature, issuer, audience, expiration, token type/profile, actor, scope, tenant, and object-level permissions before performing the operation.

### 17.6. Step 6: design auditing and revocation

Log subject, actor, audience, action, outcome, and correlation ID. Define TTL, revocation, job cancellation, and handling of exchanged credentials.

## 18. Reference flow: Order service calling Inventory

### 18.1. Overall flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant G as API Gateway
    participant O as Order Service
    participant AS as Authorization Server
    participant I as Inventory Service
    U->>G: Create order request + user access token
    G->>G: Verify issuer, audience, signature, claims
    G->>O: Forward request per policy
    O->>O: Identify subject=user-42, actor=order-service
    O->>AS: Token exchange for inventory audience/scope
    AS->>AS: Verify subject token and actor authorization
    AS-->>O: Token aud=inventory, scope=inventory.reserve, act=order-service
    O->>I: Reserve item + exchanged access token
    I->>I: Verify token, audience, actor, scope, and tenant
    I-->>O: Reservation result
    O-->>G: Order result
    G-->>U: Response
~~~

### 18.2. Tokens at each hop

User token arriving at the gateway:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders.create orders.read",
  "exp": 1760000300
}
~~~

Exchanged token for inventory:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "inventory-service",
  "client_id": "order-service",
  "scope": "inventory.reserve",
  "act": {
    "sub": "order-service"
  },
  "exp": 1760000150
}
~~~

The example shows that subject remains unchanged, audience and scope are restricted to inventory, and the actor is recorded. Actual values must follow the system's token profile and policies.

### 18.3. Inventory service decision

The inventory service does not merely check `scope=inventory.reserve`. It must also verify issuer and signature, that audience is the inventory service, that the token is unexpired and the right token type, that actor `order-service` is allowed to call this operation, that subject/tenant matches the order, item/quantity/state/business limits, and log both subject and actor.

If any required condition fails, do not reserve stock.

## 19. Common mistakes and mitigations

| Mistake | Cause | Consequence | Mitigation |
| --- | --- | --- | --- |
| Passing only user ID via header | No trusted proof | Callers spoof subject | Use verified tokens/assertions |
| Overwriting `sub` with service | Conflates subject with actor | Loses user context | Keep subject and represent actor separately |
| Forwarding tokens to all services | Unbounded audience | Tokens used outside intended resource | Token exchange or clearly designed `aud` |
| Sharing one `internal` audience for all | Blurred resource boundaries | Leaked tokens have large blast radius | Narrow audiences per resource |
| Overly broad upstream scope | Failure to narrow permissions | Downstream receives excess permissions | Compute permissions per subject/actor/client/resource |
| Blindly trusting the gateway | Downstream skips verification | Lateral movement | Verify at every service boundary |
| Service credential instead of user token | Knows only actor, loses subject | Cannot enforce user permissions | Combine workload identity and delegated tokens |
| Trusting `requested_by` in events | Message data can be forged | User impersonation in jobs | Authenticate producer and delegation assertions |
| Using trace baggage as permission | Mixing observability with security | Headers edited into permissions | Keep trace context separate |
| Using ID Token to call APIs | Token type confusion | Wrong semantics/audience | Use profile-compliant access tokens |
| Token exchange granting arbitrary scopes | Overly permissive exchange policy | Escalation | Allowlist audiences and allowed permissions |
| Skipping downstream tenant checks | Trusting tenant from upstream | Cross-tenant access | Check tenant-resource-subject |
| Not recording actor chains | Missing audit trail | Hard to investigate | Use `act` or explicit delegation schema |
| Revoking subject token while forgetting exchanged tokens | Thinking only of source token | Downstream permissions persist | Short TTLs and revocation strategies |

## 20. Implementation checklist

### 20.1. Identity model

- [ ] Defined subject and actor separately.
- [ ] Subject is preserved across necessary hops.
- [ ] Current actor and delegation chain have clear semantics.
- [ ] Service identity is distinguished from delegated user authority.
- [ ] Never trust `X-User-Id`, `X-Tenant-Id`, or trace baggage from unauthenticated sources.

### 20.2. Tokens and policy

- [ ] Tokens have issuers and profiles trusted by downstream.
- [ ] Audience matches the token-receiving resource.
- [ ] Scope contains only minimal permissions for the current hop.
- [ ] Authorization server checks permissions of subject, actor, client, and resource during exchange.
- [ ] Never modify `aud`, `sub`, or scope on signed tokens.
- [ ] Never use ID Tokens in place of access tokens.
- [ ] Actor chains stay bounded and omit unnecessary sensitive data.

### 20.3. Service boundaries

- [ ] Every downstream service verifies tokens independently.
- [ ] Caller workload identity is authenticated.
- [ ] Actor is permitted to call the endpoint.
- [ ] Object-level and tenant-level authorization are enforced.
- [ ] Never rely on a private network as proof of permission.
- [ ] Service authority and delegated user authority are separated.

### 20.4. Operations

- [ ] Audit subject, actor, resource, action, and outcome.
- [ ] Keep correlation/trace IDs separate from credentials.
- [ ] Never log raw tokens.
- [ ] Maintain TTL and revocation strategies for exchanged tokens.
- [ ] Asynchronous jobs do not store long-lived bearer tokens unnecessarily.
- [ ] Tests exist for audience mismatch, scope escalation, actor mismatch, and tenant crossing.

## 21. Security testing

Negative cases that should be tested:

1. Token with order service audience sent to inventory service.
2. Token with `orders.read` scope used to request `inventory.reserve`.
3. Another service spoofing `X-User-Id=user-42`.
4. Actor not permitted by policy attempting token exchange.
5. Valid subject token paired with invalid actor token.
6. Token exchange requesting an unregistered audience.
7. Client requesting scopes higher than subject or actor permissions.
8. Malformed actor chain or chain exceeding depth limits.
9. Token with valid `sub` but mismatched tenant/resource.
10. Event queue containing spoofed `requested_by`.
11. Trace baggage modified to inject roles or scopes.
12. Expired or revoked exchanged token.
13. Access token of one type misused at an endpoint of another type.
14. Valid service identity paired with insufficient delegated user permission.

Passing criteria:

- Subject cannot be altered via untrusted headers.
- Tokens cannot be used with the wrong audience.
- Scopes cannot be escalated by tampering with exchange requests.
- Downstream knows which actor is acting on behalf of the subject.
- One service's privileges do not automatically become every service's privileges.
- Asynchronous jobs/events do not turn metadata into authorization assertions.

## 22. Common misconceptions

**"Just passing the user ID across services preserves identity."** False. A user ID in a header is just raw data without a trusted authentication source and integrity protection.

**"Any service can use the user's access token."** False. Tokens must have an audience and scope matching the receiving resource.

**"Preserving the subject means keeping all permissions."** False. The subject can stay constant while scopes are narrowed for each hop.

**"Service identity replaces user delegation."** False. Workload identity shows which service is calling; it does not prove the end user has permission to execute the action.

**"If the gateway verifies, downstream does not need to verify."** False. Each resource server must enforce its own trust policy.

**"Token exchange is always automatically safer than forwarding."** False. Exchange is only safe when the authorization server verifies subject, actor, audience, and scope under strict policies.

**"Trace IDs can be used as delegation identifiers."** False. Trace context serves observability, not credentials.

**"Revoking the source token immediately revokes all exchanged tokens."** Not necessarily. Exchanged JWTs may remain valid until expiry if downstream verifies statelessly.

**"A service with admin rights can use those rights on behalf of any user."** False. That creates confused deputy and ambient authority vulnerabilities.

## 23. Self-check questions

1. Distinguish subject and actor in a request traversing three microservices.
2. Why should `sub` not be overwritten with the service identity at each hop?
3. How does token forwarding differ from token exchange?
4. Which conditions must be verified by the authorization server before exchanging?
5. Why should `aud` be restricted per resource server?
6. Which permissions and policies should govern downstream scopes?
7. What does the `act` claim in RFC 8693 represent?
8. Why might both service identity and delegated user authority need simultaneous verification?
9. How does a confused deputy arise when the order service uses an overly broad service credential?
10. Why is `requested_by` in a queue message not an authorization assertion?
11. How do trace IDs and trace baggage differ from authorization context?
12. Does revoking a subject token immediately invalidate stateless exchanged access tokens?
13. When can token forwarding be acceptable?
14. Which checks must happen at a downstream service before performing an action?

## 24. Standards and references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), access tokens, client authorization, and token grants.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693), subject tokens, actor tokens, token exchange, and `act` claim.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), JWT access token profile.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), `sub`, `aud`, `iss`, `exp` claims, and JWT structure.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707), identifying target resources in token requests.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700), protecting OAuth tokens and trust boundaries.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449), binding access tokens to client keys.
- [OWASP Microservices Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Microservices_Security_Cheat_Sheet.html), authentication, authorization, and protecting boundaries between microservices.
