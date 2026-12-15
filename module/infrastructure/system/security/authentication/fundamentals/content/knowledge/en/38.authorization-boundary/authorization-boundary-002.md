# Principal propagation

> **Chapter:** Authorization boundary  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Propagating user identity, service identity, and delegation context across multiple components while preserving origin, permission scope, tenant, and auditability.

## 1. What is principal propagation?

**Principal propagation** is how a system forwards information about an authenticated subject and their authorization to act across service boundaries. When a request traverses an API gateway, backend, business services, and data systems, each component needs to know who the subject is, which service is directly calling, what scope the action is authorized under, and how that identity was verified.

For example, Alice signs in to an order management portal. The gateway validates Alice's access token and forwards the request to the Order Service. The Order Service needs to call the Billing Service to create a payment. Billing needs to understand that the operation is performed on behalf of Alice, while also knowing that the Order Service is the direct caller. If Billing sees only a shared API key of the Order Service, it may lose information about the originator; if the Order Service simply sends an `X-User: alice` header that Billing trusts immediately, an attacker could spoof the principal.

Principal propagation answers the question: how do we preserve identity and delegation context as a request traverses multiple components? It does not mean forwarding passwords or copying every user credential to all backends. Each hop must verify the source, audience, permissions, and appropriate purpose.

### Learning outcomes

After this lesson, learners can:

- Distinguish principal, subject, actor, client, and service identity.
- Describe how identity is propagated across gateways, service-to-service calls, and asynchronous queues.
- Choose between token forwarding, token exchange, and identity assertions.
- Preserve delegation semantics and avoid confusing them with impersonation.
- Validate tokens for issuer, audience, lifetime, signature, and permissions.
- Prevent identity header spoofing, confused deputy, and tenant isolation failures.
- Design authorization, auditing, privacy, and testing for each hop.

## 2. Principal, subject, actor, and service identity

Distributed systems must distinguish the entity whose permissions are being exercised from the component directly sending the request.

| Concept | Meaning | Example |
|---|---|---|
| **Principal** | Identity used as the subject in security decisions | Alice, service order-api, workload invoice-worker |
| **Subject** | Identity to which an action or permission is being applied | Alice in a request to view an order |
| **Actor** | Subject or component directly executing the action at a hop | Order Service calling Billing on behalf of Alice |
| **Client** | Application or party requesting a token/sign-in | Web app, mobile app, backend client |
| **Service identity** | Dedicated identity of a workload/service in machine-to-machine communication | workload order-api in the production environment |
| **Delegator** | Subject granting or delegating authority to act | Alice authorizing an app to access her calendar |
| **Delegate** | Party receiving authority to act within the delegated scope | Calendar app or authorized service |

A single request can carry multiple layers of identity. In the example of Alice creating a payment, the subject may be Alice, the direct actor is the Order Service, the initiating client is the web application, and the Billing Service is the resource server. Do not collapse these layers into a single ambiguous user field.

### Why preserve both actor and subject?

If Billing only logs "Alice created a transaction," audits cannot distinguish whether Alice called directly or the Order Service automatically created the transaction as part of a workflow. If it only logs "Order Service created a transaction," investigators do not know which user's request triggered the action.

A useful audit event can store:

- Subject: the user or workload to which the action applies.
- Actor: the service or person directly performing the current hop.
- Delegation context: granted permissions, source of grant, and constraints.
- Client/request context: application, session, or correlation ID.
- Resource, action, tenant, and authorization outcome.

## 3. Principal propagation in a multi-service architecture

In a distributed system, identity can traverse multiple hops:

~~~mermaid
flowchart LR
    U["Alice / User"] --> C["Web or Mobile Client"]
    C --> G["API Gateway"]
    G --> O["Order Service"]
    O --> B["Billing Service"]
    O --> N["Notification Service"]
    B --> D["Payment Provider Adapter"]
    O --> Q["Message Queue"]
    Q --> W["Background Worker"]
    O -. "Per-hop context" .-> B
    Q -. "Protected context" .-> W
~~~

At each boundary, the receiving component must determine:

1. Who authenticated the incoming request?
2. Which service is directly calling?
3. Is the original principal preserved?
4. Which permissions are delegated for the current hop?
5. Was the token/assertion issued for the right audience?
6. Do the tenant and resource match the context?
7. Can the origin and delegation chain be audited?

Do not assume every service shares the same trust level just because they run in the same VPC, cluster, or internal network. A service can be compromised; internal credentials can be stolen; a request can arrive from the wrong workload.

## 4. Models of principal propagation

No single mechanism fits every architecture. Three common models are token forwarding, token exchange, and protected identity assertions.

### Forwarding access tokens

The gateway or service forwards the original access token to the next service. This model is simple when the token is issued for the right API or a clearly designed set of audiences.

Limitations:

- The token may have an audience unsuitable for the receiving service.
- The token may carry broader permissions than the hop needs.
- Multiple services receiving the same bearer token increases the blast radius if one service is compromised.
- The token may be logged, cached, or leaked through error handling.

Forward only when the issuer, audience, scope, and trust model allow it. Do not forward a token merely because it happens to be present in the request.

### Token exchange / delegated token

A service uses the incoming token and its own service identity to request a new token from the authorization server for a downstream service. The new token can restrict audience, scope, lifetime, and delegation semantics.

For example, the Order Service receives a token intended for orders-api, then exchanges it per policy to obtain a token intended for billing-api with the payment:create permission on behalf of Alice. Billing validates the new token, sees subject Alice and actor Order Service, and independently decides whether to allow creating the payment.

OAuth Token Exchange (RFC 8693) is a standard model that can be used when supported by the authorization server and participating parties. Specific claim structures and semantics must follow an implementation profile; do not invent custom claims and assume resource servers interpret them identically.

### Identity assertion or signed context

A gateway/identity service can issue a signed assertion containing the principal and necessary attributes for the backend. The assertion must have an issuer, audience, lifetime, replay protection, and a schema agreed upon by all parties. It must not be plain JSON sent by the gateway in a header that the receiving service blindly trusts.

Signed context requires key management, rotation, revocation, and issuance authorization. If standard verified tokens can be used, avoid inventing a custom assertion protocol.

## 5. Forwarding tokens properly

If the architecture allows forwarding access tokens, verify:

- The token was issued by a trusted issuer.
- The token is intended for the receiving API/service, or the profile explicitly permits multiple audiences.
- Scopes/permissions are sufficient for the action without being overly broad.
- The token has not expired and is not outside nbf if that claim is used.
- The signature is verified using an allowed algorithm and appropriate key.
- The calling client/service is authorized by policy to forward the token.
- The token is not placed into URLs, logs, tracing tags, or unprotected messages.

### Do not forward ID tokens as access tokens

An ID token in OpenID Connect is issued to the client to describe the user authentication result in a sign-in context. It is not by default a credential for calling APIs. Backends need an access token with an audience and permissions suited to the resource server.

### Opaque tokens and introspection

Access tokens can be self-contained JWTs or opaque tokens. For opaque tokens, resource servers typically require introspection through the authorization server or an agreed state-checking mechanism. Do not assume a token is a JWT merely because the string contains dots; nor decode a JWT and trust its claims before verifying the signature.

## 6. Token exchange and delegation

Token exchange enables issuing an appropriately scoped token for a downstream service rather than sending a broad token across every hop.

~~~mermaid
sequenceDiagram
    participant U as Alice
    participant G as API Gateway
    participant O as Order Service
    participant AS as Authorization Server
    participant B as Billing Service
    U->>G: Request + access token for orders-api
    G->>G: Verify incoming token
    G->>O: Request + verified context
    O->>AS: Token exchange + service authentication
    AS->>AS: Check subject, actor, audience, and policy
    AS-->>O: Scoped token for billing-api
    O->>B: Create payment + delegated token
    B->>B: Verify token and authorization
    B-->>O: Result
    O-->>U: Business result
~~~

### Downstream tokens should restrict

- **Audience:** only the intended receiving service.
- **Scope/permissions:** only the required actions.
- **Lifetime:** short enough for the work, accounting for processing time.
- **Subject:** the principal on whose behalf the action is performed.
- **Actor/delegation:** the service or client exercising that permission.
- **Tenant/resource context:** restricted to the right organization and object.

Token exchange does not automatically make a request safe. The authorization server must verify that the caller is permitted to exchange the token; the resource server must validate the new token; services must avoid requesting broad scopes purely for implementation convenience.

### Delegation is not impersonation

**Delegation** preserves the fact that the action is performed on behalf of the subject while recording the delegate/actor. **Impersonation** typically causes the system to process the request as if the actor were the subject itself, which can lose visibility into the acting party. Impersonation should be used only in explicitly designed, approved, and audited scenarios.

For example, a support agent opens a customer's record under support permissions. Audits should record the agent as the actor and the customer as the subject/resource context. Do not record every action as though the customer performed it themselves.

## 7. Service-to-service identity

Each service needs its own identity so the resource server knows which workload is the direct caller. Options include:

- OAuth client credentials or workload identity.
- mTLS with client certificates issued by a trusted CA.
- SPIFFE/SPIRE or an equivalent workload identity mechanism.
- Short-lived credentials issued by the platform.

Do not use a single shared API key across all backends when per-workload identities can be issued. When a service is compromised, dedicated identities and least privilege help limit the blast radius.

### Two layers of authentication in one request

A delegated request may need to prove both:

1. **Service identity:** Order Service is the direct caller and is allowed to call Billing.
2. **User/delegated identity:** the action is being performed on behalf of Alice within the delegated scope.

Service authentication and user delegation answer two different questions. mTLS authenticates the connection/workload under a trust model, but does not by itself prove Alice requested a payment. Conversely, a user access token does not necessarily prove the direct workload is an authorized service caller.

## 8. Identity headers and trust boundaries

Some systems use headers such as X-Authenticated-User, X-Principal, X-Tenant-ID, or X-Forwarded-Client-Cert to pass context. Headers are sender-supplied data; the header name itself creates no trust.

### Header spoofing risks

If an API Gateway receives an Internet request already containing X-Authenticated-User: admin and passes the header unchanged to the backend, an attacker can self-assert an identity. The backend will trust it falsely if it does not verify the source.

### Protection rules

1. Edge gateways strip or overwrite all client-sent identity headers.
2. Only authenticated gateways/services may create identity context.
3. Backends accept requests only over permitted network paths or authenticated mTLS identities.
4. If signed assertions are used, backends verify signature, issuer, audience, expiry, and nonce/context.
5. Never use self-asserted headers as the sole basis for authorization.
6. Have explicit rules for proxy chains and header forwarding; do not trust every hop.

### Boundary example

~~~text
Internet client
  X-Authenticated-User: administrator   <- untrusted
        |
        v
Trusted API Gateway
  - remove incoming identity headers
  - validate access token
  - create trusted downstream context
        |
        v
Backend service
  - accept only authenticated gateway/service
  - validate delegated token or signed assertion
  - authorize the requested action
~~~

Even when the gateway is trusted, the backend must still validate the token/assertion and check permissions for its resources. Do not make the gateway the sole decision point for all authorization when backends hold their own business context.

## 9. Claims and context to preserve

Not every service needs the user's entire profile. Principal context should be minimal yet sufficient for authorization and auditing.

| Component | Meaning | Notes |
|---|---|---|
| iss | Issuer that issued the token/assertion | Match against issuer allowlist |
| sub | Subject represented by the token | Scoped by namespace/issuer; do not assume email |
| aud | Intended audience | Resource server must validate exact audience |
| exp / nbf / iat | Token lifetime and timestamps | Handle clock skew per bounded policy |
| scope / permissions | Granted permissions | Check permissions for specific action/resource |
| client_id / azp | Client issued the token or authorized party | Semantics depend on profile |
| act / actor context | Actor information in certain delegation models | Use only when defined and verified by issuer/profile |
| tenant_id | Tenant scope | Must be bound to principal and resource per policy |
| jti / token ID | Token identifier | Can support auditing or replay protection by design |
| acr / amr | Authentication context/methods if issued | Do not infer assurance beyond definitions |

Claims do not carry the same meaning across all systems. Use an agreed schema and profile; do not extract a field named role or tenant from an arbitrary token and trust it without verifying the issuer and policy.

### Avoid using email as a stable identifier

Email addresses can change, be reassigned, or be shared. Use a stable subject identifier per issuer/tenant or an immutable internal ID. When mapping an external subject to an internal principal, control identity linking and handle cases where a subject is unlinked/relinked.

## 10. Authorization at each hop

Principal propagation does not mean that once a gateway allows a request, every downstream service must execute it. Each service is responsible for authorization over the resources and actions it controls.

For example:

- Gateway validates the incoming access token and general API access permission.
- Order Service checks that Alice has permission to view or create orders in her tenant.
- Billing Service checks that the token has Billing's audience, the payment creation scope, and that the order belongs to the right tenant.
- Payment adapter checks service identity and provider communication limits.

### Check both subject and actor

A service may be allowed to call Billing yet lack permission to execute every transaction on behalf of every user. Billing must check:

- Is the subject permitted to act on the resource?
- Is the actor/service permitted to perform this action?
- Does the delegation cover the specific action?
- Does the resource belong to the subject's tenant?
- Are there additional conditions such as step-up, approval, or transaction limits?

### Preventing confused deputy

Confused deputy occurs when a highly privileged service is exploited to perform an action for an under-privileged caller. For example, an Export Service has permission to read all tenants; an attacker sends a request with a chosen tenant_id, and the service uses its own broad privileges to retrieve the data.

Defenses:

- Bind subject, tenant, and resource in authorization.
- Do not let callers pick tenant/resource solely via untrusted headers.
- Use appropriate token audience/scope and delegation context.
- Restrict service permissions by workload and task.
- Enforce permissions at the data-owning service, not just at the gateway.
- Audit both subject and actor.

## 11. Tenant isolation and principal binding

In multi-tenant systems, the same person can belong to multiple tenants with different roles. Principal propagation must preserve tenant context from a trusted source and prevent a request from switching tenants by modifying a header.

### Rules

- Tenant must be determined from verified token/identity mapping or membership.
- Verify that the principal has membership and permissions in the requested tenant.
- Bind resources to tenants at the database/service layer.
- Do not trust client-sent X-Tenant-ID without verification.
- Downstream tokens carry only the tenant needed for the current hop.
- Audits record tenant context to investigate cross-tenant access.

A user with admin rights in Tenant A is not automatically an admin in Tenant B. Do not use global roles when actual permissions are tenant-dependent.

### External identity mapping

When a token from an identity provider is mapped to an internal user, the link key should include the issuer and stable subject. Automatically merging accounts solely by email can lead to account linking takeover if an email changes or is reassigned.

## 12. Principal propagation across queues and asynchronous jobs

Synchronous requests can typically hold short-lived tokens. For queues/jobs running minutes or hours later, the original token may have expired, been revoked, or become invalid.

### Do not store long-lived bearer tokens in messages

A message should not contain a raw access token just for a worker to reuse later. Messages may be persisted for long periods, replayed, copied to dead-letter queues, or accessed by multiple operational components.

Instead, a message can contain:

- Job ID and correlation ID.
- Verified subject reference.
- Initiating actor/service.
- Necessary tenant and resource references.
- Requested action and delegation/policy reference.
- Creation time, expiry, or deadline.
- Producer signature or integrity/authentication mechanism.

The worker uses its own service identity to authenticate downstream and obtain short-lived tokens at execution time. If it needs to continue acting on behalf of a user, the worker must verify that the delegation remains valid per policy, or use a granted authorization grant/job context with explicit lifetime and scope.

### Authorization decisions at execution time

A job queued while a user still had permission might run after the user is offboarded or permissions are revoked. For sensitive actions, the worker should recheck permissions or delegation state at execution time. Do not assume permissions at enqueue time stay valid indefinitely.

### Replay protection and message tampering prevention

- Authenticate the message producer.
- Use message IDs/idempotency keys.
- Bind messages to the intended queue/topic and consumer.
- Enforce timestamps/expiry and stale-message handling policies.
- Protect integrity via broker ACLs, signatures, or appropriate mechanisms.
- Prevent undetected modification of subject/tenant/action.

## 13. Context propagation and tracing

Distributed tracing typically propagates trace IDs, span IDs, baggage, or metadata across services. This is an operational observability tool, not automatically a trusted source of identity.

### Do not put credentials in trace context

Do not place access tokens, refresh tokens, cookies, recovery codes, or raw identity assertions into:

- Trace baggage.
- Span attributes.
- Log messages.
- Error reports.
- Metrics labels.
- URLs or query strings.

A trace ID only links events; it does not prove which user was authenticated. If audits need to link with traces, use a normalized and approved principal reference, not secrets.

### Distinguish correlation from trust

A traceparent or correlation ID may be supplied by a client. The system can generate a new internal ID at the trust boundary and store the association with the external ID if needed. Do not use client-supplied correlation IDs to decide permissions or identify a principal.

## 14. Common mistakes in principal propagation

| Mistake | Consequence | Defense |
|---|---|---|
| Trusting X-User/X-Role from clients | Principal spoofing or privilege escalation | Strip headers, authenticate source, use signed tokens/assertions |
| Forwarding tokens with wrong audience | Token used at unintended services | Token exchange or issue proper audience |
| Forwarding ID tokens to APIs | Confusing sign-in tokens with API access tokens | Use resource-appropriate access tokens |
| Using one service account for all workloads | Poor accountability, wide compromise blast radius | Dedicated workload identities and least privilege |
| Losing actor during delegation | Audits cannot tell which service acted | Preserve actor/delegation context |
| Collapsing actor into subject | Masks impersonation or automated actions | Record both subject and actor |
| Trusting tenant from request body/header | Cross-tenant access | Verify membership and resource ownership |
| Overly long-lived tokens | Larger abuse window if leaked | Short lifetimes, appropriate revocation/introspection |
| Logging tokens in logs/traces | Bearer credential exposure | Redaction, field allowlists, and log testing |
| Storing raw tokens in queues | Tokens can be replayed much later | Minimal job context, worker identity, and short-lived tokens |
| Gateway making all authorization decisions | Backend suffers confused deputy | Authorization at resource-owning services |
| Failing open on identity service errors | Unverified requests still execute | Fail closed for protected actions; bounded fallback |

## 15. Design example: Order Service calling Billing on behalf of Alice

**Context:** Alice signs in to an ordering application and requests payment for order ORD-184. Order Service needs to call Billing Service. Billing must know the request comes from Order Service, is performed on behalf of Alice, and belongs to Tenant A.

### Recommended flow

1. Gateway validates the incoming access token: issuer, signature/introspection, audience, expiry, and permission to call the Order API.
2. Gateway forwards the request to Order Service over an authenticated service-to-service channel.
3. Order Service verifies Alice has permission on ORD-184 and that the order belongs to Tenant A.
4. Order Service authenticates its own service identity to the authorization server.
5. Order Service performs token exchange per policy to obtain a token with audience billing-api, scope restricted to creating a payment, and subject Alice.
6. Token/delegation context preserves actor Order Service according to the agreed profile.
7. Billing Service verifies the token, calling service, audience, scope, expiry, subject, actor, and tenant.
8. Billing checks the order, amount, status, and its own business limits.
9. Billing writes an audit record with subject Alice, actor Order Service, resource ORD-184, tenant, and result.
10. Order Service returns the result to the application.

### What happens if Alice loses permissions mid-flow?

For short synchronous requests, policy may rely on the issued token/delegation and its lifetime. For delayed or high-value transactions, Billing or the workflow needs to recheck permission/delegation status at execution time. The decision point and revocation policy must be clearly defined.

### What happens if Order Service is compromised?

An attacker can use Order Service's service identity within its granted permissions. Reduce impact by:

- Restricting token exchange scopes and audiences.
- Scoping service identities by workload/environment.
- Binding delegation to subject, resource, and action when supported by the profile.
- Monitoring transaction volume and types.
- Using approval/transaction limits for sensitive actions.
- Revoking credentials/service grants and investigating issued tokens.

## 16. Context payload example

The example below illustrates only the semantics of an authenticated context. In real implementations, do not trust plain JSON sent over the network unless it is protected by a token/assertion or an authenticated service channel.

~~~json
{
  "subject": {
    "issuer": "https://identity.example.org",
    "id": "user-7f31"
  },
  "actor": {
    "type": "service",
    "id": "order-api"
  },
  "tenant": "tenant-a",
  "action": "payment.create",
  "resource": "order:ORD-184",
  "audience": "billing-api",
  "issued_at": "2026-11-22T08:30:00Z",
  "expires_at": "2026-11-22T08:35:00Z",
  "correlation_id": "req-9b20"
}
~~~

These values are illustrative mock data. correlation_id is used only to correlate events; it is not a credential. If context is signed, the verifier must check signature, issuer, audience, expiry, and integrity. If token exchange is used, the token schema must follow the authorization server's profile.

## 17. Testing principal propagation

Test in authorized environments with simulated principals, tokens, and service identities:

| Case | Expected result |
|---|---|
| Client sends X-Authenticated-User: admin | Gateway strips/overwrites; backend does not trust client value |
| Token with untrusted issuer | Rejected |
| Token with Order API audience sent to Billing | Billing rejects due to audience mismatch |
| ID token sent as access token | API rejects per profile |
| Token expired or before nbf | Rejected per clock policy |
| Token with invalid signature or disallowed algorithm | Rejected |
| Token missing required scope | Authorization denies |
| Service identity not allowed to call Billing | Connection/request rejected |
| Token exchange requests broader scope than policy | Authorization server denies or downscopes |
| Actor lost in delegation | Audit detects missing context; action not misattributed to subject |
| Subject lacks permission on resource | Resource-owning service denies |
| Tenant header modified | Backend verifies membership/resource; no cross-tenant access |
| Queue message subject/action tampered | Integrity verification fails |
| Message replayed | Idempotency/expiry prevents duplicate execution |
| User offboarded before job runs | Worker rechecks permissions per policy |
| Token appears in logs/traces | Secret scanning/redaction detects and prevents exposure |
| Authorization server unavailable | Protected actions do not fail open |
| One service compromised | Workload permissions and token scopes limit blast radius |
| Token revoked while cache still valid | Check cache/introspection and revocation propagation time |
| Impersonation requested | Allowed only per policy, with actor, reason, and audit |

### Operational metrics

- Percentage of downstream requests using tokens with exact audience.
- Number of token exchanges rejected due to scope/audience/delegation.
- Number of requests blocked due to forged identity headers.
- Percentage of services with dedicated workload identities.
- Number of authorization failures due to tenant mismatch.
- Propagation time of token/grant revocation to resource servers.
- Number of events missing subject/actor or audit context.
- Number of secrets detected in logs, traces, or message queues.

## 18. Principal propagation design checklist

- [ ] Distinguish principal, subject, actor, client, and service identity.
- [ ] Preserve delegation origin and do not confuse actor with subject.
- [ ] Choose forwarding, token exchange, or signed assertion based on the trust model.
- [ ] Do not forward ID tokens as access tokens.
- [ ] Every downstream token has an appropriate audience, scope, and lifetime.
- [ ] Tokens/assertions are verified for issuer, signature, expiry, and profile.
- [ ] Every workload has a dedicated service identity and least privilege.
- [ ] Do not trust client-supplied identity headers.
- [ ] Gateway strips forged headers before creating trusted context.
- [ ] Resource-owning services perform authorization checks at each hop.
- [ ] Tenant context is verified from membership and resource ownership.
- [ ] Do not use email or correlation ID as the sole principal identifier.
- [ ] Queue messages do not contain long-lived bearer tokens.
- [ ] Async workers recheck delegation/permissions at execution time when needed.
- [ ] Replay protection, idempotency, and integrity are enforced for messages/context.
- [ ] Do not log tokens, cookies, or recovery secrets in logs/tracing.
- [ ] Audit subject, actor, tenant, action, resource, and outcome.
- [ ] Have safe fallbacks when issuer/introspection/identity services fail.
- [ ] Test confused deputy, spoofing, cross-tenant access, and token audience.

## Key takeaways

Principal propagation preserves identity and authorization context as a request moves across multiple services. You must distinguish the subject being acted on behalf of from the actor/service directly executing; preserve delegation context; and validate tokens/assertions against issuer, audience, lifetime, scope, and trust model.

Do not trust client-supplied identity headers, do not use ID tokens in place of access tokens, do not put long-lived bearer tokens into queues, and do not let the gateway replace authorization at resource-owning services. Every hop needs its own service identity, least privilege, tenant isolation, and traceable auditing.
