# Service identity propagation

## 1. What is service identity propagation?

**Service identity propagation** is how a system preserves context about subjects and authority as a request traverses multiple services. When Service A calls Service B, and B then calls Service C, each service must know which workload is calling, whom the request is acting on behalf of if an end user is involved, and which resources those permissions are scoped to.

For example: an employee signs in to a payment portal, the portal calls the Order Service, and the Order Service calls the Risk Service and Payment Service. The Payment Service must verify that the request originates from a trusted Order Service workload, while also potentially needing to know which user initiated the transaction and in which tenant. If it knows only that the request came from a shared service account, the system loses user context. If the raw user bearer token is forwarded verbatim across every service, the token may be used against the wrong audience or leak across trust boundaries.

Service identity propagation is not simply adding an `X-User-Id` header to a request. Identities must be authenticated through trusted mechanisms, bound to the right request or token, and verified by each service before making authorization decisions.

In the SECURITY_AUTHENTICATION_FUNDAMENTALS module, this topic bridges authentication, workload identity, OAuth tokens, sessions, federation, and authorization boundaries. Every hop in the architecture must have a clear identity, least privilege, and verifiable evidence.

## 2. Identities to distinguish

In an inter-service request, multiple distinct entities may exist simultaneously:

| Identity | Meaning | Example |
| --- | --- | --- |
| **End-user identity / subject** | User or principal whom the business action represents. | Employee creating a payment request. |
| **Workload identity** | Identity of the process, service, pod, or workload executing the request. | Order Service running in Kubernetes. |
| **Client identity** | Application or OAuth client initiating the token flow. | Backend web portal registered with the IdP. |
| **Actor identity** | Intermediary subject actually executing the action on behalf of the subject. | Order Service calling Payment Service under delegation. |
| **Tenant identity** | Organizational scope to which the request and resources belong. | Tenant of the enterprise making the payment. |
| **Resource identity** | Service or resource for which the token/permission was granted. | Payment API or a specific payment record. |

A service can be both an actor and a workload. The user is the subject, while the workload service is the actor making the technical call. Never collapse these roles into a single `userId` field.

### 2.1. Subject and actor

**Subject** answers "whom does this action represent?". **Actor** answers "which component is executing the action?". Along a delegation chain, the actor can change at each hop while the subject remains the original user.

For example:

- Subject: `user-42`.
- First actor: `web-portal`.
- Next actor: `order-service`.
- Resource server: `payment-service`.

The Payment Service may need both subject and actor to enforce business permissions and workload policies. If it trusts only the subject, it may miss that the caller is an unauthorized service for that endpoint. If it trusts only the actor, it may lose track of which user a given action is being performed on behalf of.

## 3. Authentication, propagation, and authorization

These three activities address different questions:

| Activity | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller and is the evidence valid? | Payment Service verifies workload certificate or access token. |
| **Identity propagation** | How is subject/actor/tenant context carried across hops? | Order Service exchanges a token to call Payment API on behalf of user. |
| **Authorization** | What is the caller allowed to do on this resource? | Payment Service checks scope, tenant, ownership, and transaction state. |

A valid token only proves the issuer issued a token with specific claims. It does not automatically prove the request is allowed to perform any operation. The resource service must verify the token and enforce authorization at its own boundary.

Similarly, trace IDs, request IDs, or headers naming a user are not proof of authentication. They are useful for observability, never as substitutes for verified tokens or workload identities.

## 4. Common identity propagation models

No single model suits every architecture. Choose a model based on whether the target service needs to know the workload, the end user, or both.

| Model | Propagated context | When appropriate | Risks to control |
| --- | --- | --- | --- |
| **Service identity only** | Identity of the calling workload. | Background jobs or service-owned tasks not representing a specific user. | Shared service accounts with overly broad privileges. |
| **Delegated user token** | Delegated user identity and rights passed to target API. | Service calls an API on behalf of a user within granted scope. | Broad audience/scope or relaying tokens to unrelated services. |
| **Token exchange / on-behalf-of** | New token for the next resource/audience, potentially preserving subject and recording actor. | Microservice chains requiring distinct permissions per API. | Wrong subject/actor, unconstrained token exchange, or unchecked delegation chains. |
| **Trusted identity context** | Internal signed/integrity-protected assertion or context. | Internal systems with an explicit trust broker and context protocol. | Forged headers if the gateway fails to strip and regenerate context. |
| **Workload-to-workload identity** | Workload identity proven by certificates or short-lived tokens. | Service-to-service calls not needing end-user context. | Stolen certificates/keys or overly broad trust domains. |

### 4.1. Service identity only

If a scheduled job aggregates system metrics with no specific user behind it, it can call Analytics Service using its own workload identity. The target service checks client/workload, audience, scope, and policy.

Do not assign a fake user such as `admin` to machine tasks. Doing so distorts audits and grants unnecessary user privileges to workloads.

### 4.2. Delegated user identity

If a user requests to view their own order data, downstream services may need the subject to verify ownership. The token must represent the proper user context and permit the target resource to execute only delegated operations.

Do not use powerful service credentials to bypass user authorization. Simply because a service has technical privileges to read the entire database does not mean every user request may read every record.

### 4.3. Token exchange and on-behalf-of

When Service A receives a token intended for A yet needs to call Service B, A can use token exchange or an IdP-supported on-behalf-of flow to obtain a new token intended for B. The new token can preserve the original subject, restrict audience and scope to the target API, and express the actor per the profile used.

Token exchange avoids sending a bearer token with API A's audience to API B. However, exchange is safe only when the authorization server verifies the caller, subject token, actor token if present, requested resource/audience, scope, and delegation policy.

## 5. Workload identity for service-to-service communication

A workload identity is an identity assigned to a running workload independent of interactive human sign-in. It can be provisioned by cloud IAM, Kubernetes workload identity, SPIFFE/SPIRE, or an internal certificate system.

A good workload identity should:

- Have a stable identifier within a trust domain, e.g., service, namespace, environment, and workload.
- Be issued via workload attestation rather than self-declared names in requests.
- Have short-lived credentials or automated rotation.
- Be granted rights only to call the exact required services/resources.
- Have a technical owner and revocation process when a workload is retired or compromised.
- Be recorded in audits to trace service callers.

### 5.1. Certificates and mTLS

With mutual TLS (mTLS), both client and server verify certificates during TLS establishment. The server can use the client certificate to identify the calling workload and then map the verified identity to policy.

mTLS protects the channel and proves possession of the private key matching the certificate. It does not by itself decide which APIs the caller may invoke. Services still need authorization based on identity, endpoint, resource, and policy.

Do not accept arbitrary certificates issued by a broad CA. Trust configuration must constrain CA, trust domain, SAN/URI identities, lifetime, key usage, and revocation status per the PKI architecture.

### 5.2. SPIFFE and workload identity

In SPIFFE-enabled environments, workloads can receive a SPIFFE ID and SVID to prove identity within a trust domain. A SPIFFE ID typically encodes a workload identity following an organization-defined namespace/path.

Target services must verify the SVID against the trust bundle and policy, then map the SPIFFE ID to concrete permissions. Never assume every workload in the same cluster or trust domain is allowed to call every service.

### 5.3. Avoid static shared secrets

A static API key shared across multiple services destroys caller attribution and prevents targeted revocation. If one workload is compromised, an attacker can use the same key to impersonate other services.

Prefer workload identities with short-lived, automatically issued and rotated credentials. If secrets must be used, each workload needs its own narrowly scoped secret stored in a secret manager with an owner, rotation, and revocation process.

## 6. OAuth access tokens and audience

OAuth access tokens are issued to be accepted by specific resource servers per policy. The `aud` claim or an equivalent audience mechanism restricts tokens to the right resource/API.

For example:

- Token A: `aud = orders-api`, scope `orders.read`.
- Token B: `aud = payments-api`, scope `payments.create`.

Never send Token A to Payments API simply because both APIs belong to the same system. Payments API must reject tokens not intended for it, even when signatures are valid.

For JWT access tokens, the resource server must verify signature, issuer, audience, lifetime, token type, and claims per the agreed profile. For opaque tokens, the resource server can use introspection or an equivalent state check.

Never use an OIDC ID Token as an access token for APIs. ID Tokens carry authentication information for clients; access tokens carry resource access permissions under OAuth.

## 7. Token exchange and actor chains

OAuth 2.0 Token Exchange (RFC 8693) defines how a client exchanges one security token for another per requested resource, audience, or scope. This mechanism is useful when a service chain needs dedicated tokens for each downstream API.

A conceptual flow:

1. Web Portal authenticates the user and obtains an appropriate token for the first API.
2. Order Service verifies the token and calling workload.
3. Order Service asks the authorization server to exchange the subject token for a token intended for Payment API.
4. The authorization server verifies delegation rights, caller, requested resource/audience, scope, and policy.
5. Order Service calls Payment API using the new token.
6. Payment API verifies the token, subject, actor, and permissions on the specific transaction.

In token exchange models, `sub` typically represents the subject, while an actor claim such as `act` can represent the current actor per profile. Exact structures depend on the specification and authorization server; do not invent claim meanings outside an agreed profile.

### 7.1. Token exchange is not privilege escalation

Token exchange must never turn a low-privilege token into a stronger token merely because an intermediate service requested it. The authorization server must enforce delegation policies and never issue permissions exceeding what the subject is allowed to delegate, what the actor may exercise, and what resource policy permits.

The new token generally needs narrowed scopes, a concrete audience, and an appropriate lifetime. If a request is invalid, the server must reject it instead of issuing broad default tokens.

### 7.2. Choosing token exchange over relaying tokens

Relaying the original bearer token can work in simple architectures if audience, scope, trust boundaries, and resource servers are designed for it. However, when the initial token is intended for service A, forwarding it to B risks confused deputy or token leakage.

Token exchange is useful when:

- Downstream APIs have distinct audiences.
- Each service requires different scopes.
- Actor chains or delegation must be recorded.
- Privileges should be narrowed deeper into the system.
- Workload privileges need separation from user privileges.

Do not exchange tokens blindly at every hop. Each exchange adds complexity and dependency on the authorization server; use it when it resolves a clear trust boundary or policy need.

## 8. Do not trust client-supplied identity headers

Headers like `X-User-Id`, `X-Role`, `X-Tenant-Id`, `X-Authenticated-User`, or `X-Forwarded-User` can be forged by clients if services trust them directly.

If an architecture uses internal identity headers:

1. The edge/gateway must strip external client-sent identity headers.
2. The gateway verifies the token or certificate per policy.
3. The gateway reconstructs identity context from verified data.
4. The gateway-to-service channel must be protected, e.g., via mTLS or dedicated network identity.
5. Target services trust context only from authenticated gateways in the right trust domain.
6. Context must have integrity protection or binding to the trusted channel, with bounded lifetime and replay controls.

A header is just plain text. TLS between services protects transport yet does not make headers sent by arbitrary upstreams trustworthy. Caller authentication and restrictions on which services may mint context are required.

Do not allow intermediate services to arbitrarily overwrite `sub`, `tenant`, or `roles` inside identity context. Subject/actor changes must be endorsed by an authoritative authorization server or trust broker.

## 9. Propagation across multiple services

Every service in the chain must establish:

- Which workload is the direct caller?
- Who is the original subject, if the request carries user context?
- Which service is the current actor?
- Which resource is the token intended for?
- Are scopes and permissions properly narrowed?
- Are tenant/resource IDs checked against target data?
- Does the request belong to a still-valid delegation chain?

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Web Portal
    participant O as Order Service
    participant Z as Authorization Server
    participant P as Payment API
    U->>W: Request to create payment
    W->>O: Token intended for Orders API
    O->>O: Verify user context and calling workload
    O->>Z: Token exchange: subject token + audience Payments
    Z->>Z: Verify delegation, actor, scope, and policy
    Z-->>O: Access token intended for Payments API
    O->>P: Request + new token
    P->>P: Verify issuer, audience, actor, subject, and scope
    P->>P: Check tenant, ownership, and transaction policy
    P-->>O: Result
    O-->>W: Business result
    W-->>U: Response
~~~

If Order Service also calls Inventory Service, it must decide whether Inventory needs the user subject or only Order Service's workload identity. Do not propagate full user claims and permissions to every service merely because they are available.

## 10. Propagation in message queues and asynchronous tasks

Not every call happens synchronously over HTTP. A service may enqueue a message that a worker processes seconds or hours later.

Messages may need to carry:

- Event ID and correlation ID.
- Principal/subject ID as an internal identifier if business tracing requires it.
- Verified tenant ID.
- Producer workload identity or broker-authenticated message origin.
- Actor/service that initiated the action.
- Minimal required resource/action and policy context.
- Creation timestamp, expiry, or permission version if required by policy.

Do not place bearer access tokens, refresh tokens, passwords, or session cookies in message bodies for long-term worker reuse. Tokens can expire, leak via queue retention, or be replayed by other consumers.

Two common models exist:

1. **Service-owned job:** the worker runs under its own workload identity, performing only granted system tasks. The message retains a subject reference for auditing, without the worker impersonating the user.
2. **Delegated user action:** if the worker must continue acting on behalf of a user, the system needs an explicit delegation/job authorization mechanism, short-lived tokens, or scoped capabilities with expiry, audience, and one-time/idempotent semantics.

Workers must verify producer/message integrity, tenant, event schema, and authorization at processing time. Never assume permissions valid at enqueue time remain valid when the job runs; for sensitive actions, recheck account, grant, and resource state.

## 11. Limiting privileges and preventing confused deputy

**Confused deputy** occurs when a broadly privileged service is tricked into exercising its own rights to perform an action the caller is not permitted to perform. For example, Report Service can read every tenant, whereas a user may only view reports of their own tenant. If the service reads `tenantId` from the request without checking subject and permissions, an attacker can make the service read another tenant.

Measures:

- Verify calling workload permissions and delegated subject permissions separately.
- Bind tenant/resource to verified identities rather than reading them solely from the request body.
- Restrict audience and scope for each downstream API.
- Never use broad service credentials to bypass business authorization.
- Check ownership and resource state at the target service.
- Prevent callers from arbitrarily choosing subject or actor.
- Enforce explicit delegation policies and audit the chain.

A service may hold technical permissions to read data to execute business logic, yet must filter the data it reads based on request context and policy.

## 12. Authorization at every trust boundary

Every service receiving a request must perform at least:

1. Authenticate channel/calling workload.
2. Verify access token or assertion against configured issuer and profile.
3. Verify audience targets this specific service/resource.
4. Check expiry, not-before, token type, and revocation status where applicable.
5. Check subject, actor, tenant, and delegation chain.
6. Check scope/role/permission matches the endpoint.
7. Check resource ownership, relationships, and state.
8. Enforce extra policies such as step-up, transaction limits, or separation of duties.

Do not rely on network location as sole proof. A service inside a private subnet or the same cluster can still be compromised; zero-trust principles require authentication and authorization at appropriate boundaries.

### 12.1. Tenant isolation

Tenant IDs must be bound to principals and resources. Even if a token carries a tenant claim, the service must verify the resource belongs to that tenant. Never trust client-sent `tenantId` or unverified headers.

If a workload is permitted to process multiple tenants, scopes must be tightly constrained and audits must record the actual tenant of every action. Never use a single multi-tenant service identity with global privileges when workloads can be partitioned into narrower identities.

## 13. Token binding and channel protection

Bearer tokens can be used by anyone holding them during their validity window. If a token is logged, exposed via proxies, or extracted from memory, an attacker can replay it.

Risk mitigations:

- Use TLS on all hops; verify server identity and protect certificate chains.
- Use mTLS when mutual workload authentication and client certificate binding are needed.
- Consider sender-constrained tokens such as mTLS-bound tokens or DPoP where supported by the authorization server/resource server.
- Keep access tokens short-lived with narrow audiences.
- Never log tokens or put tokens in URLs.
- Protect secrets/keys using KMS, HSM, or a secret manager.
- Rotate and revoke credentials when a workload is compromised or decommissioned.

mTLS protects the channel and can bind tokens to certificates under supported profiles; simply enabling TLS does not turn a bearer token into a sender-constrained token. DPoP likewise requires verifiers to validate proof and binding properly rather than trusting the mere presence of a DPoP header.

## 14. Token claims and identity context

An illustrative JWT access token may contain:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "payments-api",
  "azp": "order-service-client",
  "scope": "payments.create",
  "tenant_id": "tenant-a",
  "act": {
    "sub": "spiffe://example.test/ns/prod/sa/order-service"
  },
  "iat": 1795341600,
  "exp": 1795341900
}
~~~

This is a conceptual example; claims and actor structures depend on the token profile, issuer, and inter-service agreement. Never invent `act` or `tenant_id` claims and assume every resource server interprets them identically.

Fields commonly needing attention:

- `iss`: issuer that issued the token.
- `sub`: subject per issuer/profile definition.
- `aud`: resource server or audience permitted to accept the token.
- `scope`/roles: permissions granted per profile.
- `act`: actor context if supported by the profile.
- `azp` or client identifier: authorized client per profile.
- `iat`, `nbf`, `exp`: issued-at, not-before, and expiration timestamps.
- `cnf`: confirmation/binding claim if token is bound to a key/certificate.
- Tenant/resource claims: use only when verified by the issuer and explicitly defined by policy.

Do not use `email`, `name`, or display name as stable principal keys. For federation, use issuer/subject identifiers per verified account linking rules.

## 15. Auditing and observability across service chains

To investigate actions, systems must correlate logs without turning trace metadata into identity proof.

Record:

- Request ID/correlation ID and trace ID.
- Verified calling workload identity.
- Subject/tenant where policy and privacy allow.
- Actor chain or delegation reference.
- Audience, scope, and non-sensitive token/client references.
- Resource/action and authorization decision.
- Timestamp, service version, and downstream outcome.

Do not log access tokens, refresh tokens, session cookies, private keys, or secrets. If referencing tokens is required, use token ID/JTI or an appropriately designed hash, never the bearer value.

Trace context like `traceparent` links requests across services, yet can be provided by external callers. Gateways can generate or validate trace context per policy; never use trace IDs to infer user identity or permissions.

## 16. Pseudocode example for verifying propagation context

Conceptual code in a resource service:

~~~ts
async function authorizePaymentRequest(request) {
  const workload = await authenticateWorkload(request.tlsPeer);
  const token = await verifyAccessToken(request.authorizationHeader, {
    expectedIssuer: "https://identity.example.test",
    expectedAudience: "payments-api"
  });

  const subject = token.subject;
  const actor = token.actor;
  const tenantId = token.tenantId;

  if (!subject || !actor || !tenantId) {
    throw new UnauthorizedError();
  }

  if (!policy.isAllowedActor(workload, actor)) {
    throw new ForbiddenError();
  }

  if (!token.scopes.includes("payments.create")) {
    throw new ForbiddenError();
  }

  const payment = await payments.load(request.paymentId);
  if (payment.tenantId !== tenantId) {
    throw new ForbiddenError();
  }

  await policy.assertCanCreatePayment({
    subject,
    actor,
    tenantId,
    payment
  });

  return payments.createAuthorized(request, payment);
}
~~~

This is pseudocode, not a production verifier. `verifyAccessToken` must check signature or introspection, issuer, audience, expiry, not-before, token type, and binding per profile. `authenticateWorkload` must verify mTLS/SVID or the chosen workload identity mechanism. Never trust subject, actor, or tenantId fields taken solely from client-sent headers.

## 17. Example: Order Service calling Payment Service on behalf of an employee

An employee in tenant A creates a payment request:

1. The user signs in with a passkey to Web Portal.
2. Web Portal obtains a token suited for Orders API and sends a create-order request.
3. Order Service verifies token, calling workload, subject, tenant, and permission to create orders.
4. Order Service needs to call Payment Service; it asks the authorization server for a token exchange with the verified subject token, Order Service's actor identity, audience `payments-api`, and scope `payments.create`.
5. The authorization server verifies delegation policy, client/workload, subject, tenant, audience, and scope. If valid, it issues a short-lived token for Payments API.
6. Order Service calls Payment Service over mTLS and sends the new token.
7. Payment Service verifies issuer, audience, token binding, actor, and subject; then checks tenant, ownership, transaction status, limits, and approval authority.
8. Payment Service writes an audit event showing the employee as subject, Order Service as actor, and the transaction belonging to tenant A as resource.
9. The result returns to Order Service and Web Portal.

If Order Service held a client credential permitted to create all payments, it could become a confused deputy. Both the authorization server and Payment Service must constrain delegation by user context and business policy.

## 18. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Passing only `X-User-Id` | Callers can spoof subjects. | Use verified tokens/assertions or integrity-protected trusted identity context. |
| Relaying the same bearer token across all APIs | Token can be used with wrong audience or leaked across multiple trust boundaries. | Use audience-specific tokens or token exchange when appropriate. |
| Checking only user subject, ignoring workload actor | Rogue service can impersonate a valid flow. | Authenticate workload and check actor/delegation. |
| Checking only service identity, ignoring user context | Broad service accesses data for under-privileged users. | Check both workload permissions and delegated subject authorization. |
| Overly broad token audience | One leaked token accesses multiple APIs. | Narrow audiences, minimal scopes, and short TTLs. |
| Trusting every service on a private network | Compromised workload moves laterally. | mTLS/workload identity and authorization at each boundary. |
| Accepting tenant ID from request body | Cross-tenant data access. | Bind tenant to verified token/identity and resource. |
| Using ID Token to call APIs | Wrong token type and audience. | Use access tokens intended for resource servers. |
| Putting bearer tokens in queues | Tokens persist long-term, get replayed, or leak to consumers. | Use workload identity and scoped, expiring job delegation/capabilities. |
| Not checking token exchange policies | Intermediate services can escalate privileges. | Authorization server checks actor, subject, audience, and delegation rights. |
| Trusting identity headers from arbitrary upstreams | Forged headers cross trust boundaries. | Gateway strips external headers, verifies caller, and creates fresh context. |
| Logging tokens in traces/logs | Access secrets leak through observability. | Redact secrets, use token references and audit metadata. |
| Failing to revoke old workload credentials | Decommissioned services can still call APIs. | Workload identity lifecycle, rotation, and revocation. |
| Failing to recheck permissions in async workers | Jobs execute using expired or revoked privileges. | Recheck policy/resource when executing sensitive jobs. |

## 19. Service identity propagation design checklist

Before taking a service chain to production, check:

1. Does every service have its own workload identity, owner, and clear trust domain?
2. Are subject, actor, client, workload, tenant, and resource distinguished?
3. Does the target service verify callers via tokens, mTLS/SVID, or trusted assertions?
4. Do tokens match expected issuer, audience, token type, lifetime, and binding?
5. Are access tokens used instead of ID Tokens when calling resource APIs?
6. When user context is needed, is delegation granted per policy with minimal scope?
7. Does token exchange/OBO verify actor, subject, audience, and tenant without escalating privileges?
8. Does each downstream API have dedicated audiences/scopes when needed?
9. Are client-sent identity headers stripped at the edge and regenerated from verified context?
10. Does the target service independently verify tenant, ownership, role, scope, and resource state?
11. Do queues/workers avoid storing long-lived bearer tokens and recheck permissions at execution time?
12. Are workload credentials short-lived with proper rotation, revocation, and secret storage?
13. Are replay, confused deputy, cross-tenant access, and token leakage prevented?
14. Do audits connect actor chains to requests/resources without logging secrets/tokens?
15. Are wrong-audience tokens, invalid actors, tenant mismatches, revoked workloads, expired tokens, forged headers, and retries tested?

**Conclusion:** Service identity propagation preserves workload identity, user subject, and intermediate actors as a request moves across services. Safe designs authenticate each caller, distinguish subject from actor, scope tokens by audience/scope, use policy-governed delegation or token exchange when needed, and enforce authorization at every resource boundary. Never treat headers, trace context, or private networks as proof of identity. For asynchronous tasks, pass only minimal context and recheck permissions when the worker executes.
