# Distinguishing Service Identity and End-User Identity

## 1. Why Do APIs Need to Distinguish Both Identity Types?

A request to an API can be sent by a user interacting with an interface or by an application/service automatically calling another system. In many business flows, both participate: a user requests an action, the frontend sends a request to the backend, the backend calls a payment service, and the payment service calls an external payment gateway.

If the system records only a generic identity like "backend-service", it is hard to tell who requested the action. If the system records only the user ID and ignores the service that actually sent the request, it is hard to identify which technical component made the call. The two pieces of information answer different questions:

- **Service identity** identifies the workload, application, or service that is connecting and making the technical call.
- **End-user identity** identifies the end user who has logged in or been authorized to perform the business action.

A request may have a service identity without an end-user identity, such as a scheduled synchronization job. Another request may have both, such as a backend calling an invoicing service on behalf of a customer. Some requests only carry an end-user identity at the first application tier, yet as they traverse internal services, each network call still needs to be authenticated with a workload identity.

Within **SECURITY_API_SECURITY**, properly distinguishing these two identity types is foundational for designing authentication, endpoint/object/tenant authorization, validation, data protection, testing, and monitoring. The fact that a service is authenticated does not mean the user is allowed to perform every action that the service can perform.

After this lesson, learners will be able to:

1. Distinguish service identity, end-user identity, and client/application identity.
2. Choose appropriate authentication mechanisms for users and workloads.
3. Model requests involving users, services, and delegation relationships.
4. Propagate identity across multiple services without trusting self-asserted caller headers.
5. Design authorization to prevent confused deputy, privilege escalation, and cross-tenant access.
6. Audit, test, and monitor so both the initiator and the executing service can be identified.

## 2. Two Identity Types Answer Two Different Questions

### 2.1. Service Identity

Service identity is the identity representing a workload or software component when it communicates with another system. Examples:

- order-api calling inventory-service.
- invoice-worker running a scheduled invoice generation task.
- payment-orchestrator calling a payment service.
- A partner application calling the organization's API.
- A job in Kubernetes calling an internal API.

Service identity is typically bound to a workload, deployment, service account, or registered client. It answers "which component is connecting?", enabling the system to enforce service-call permissions, network policies, resource limits, and auditing.

Common mechanisms include:

- OAuth 2.0 Client Credentials for services to obtain access tokens via client authentication.
- Mutual TLS (mTLS) to authenticate workloads via client certificates.
- Cloud or orchestration platform workload identity.
- Signed requests using HMAC or asymmetric signatures within a well-defined protocol.
- API keys for certain simple integrations, if managed with proper lifecycle and authorization.

Service identity must be backed by verifiable credentials. A self-asserted `X-Service-Name: order-api` header sent by the caller does not prove the caller is actually order-api.

### 2.2. End-User Identity

End-user identity represents an individual using the product or authorized to act within the system. Examples:

- A customer viewing their own orders.
- A support agent looking up an assigned order.
- An administrator approving a transaction.
- An enterprise user accessing data belonging to their organization's tenant.

User identity is typically established through login and session mechanisms, such as OpenID Connect, OAuth 2.0 authorization code flow, session cookies, or an authentication mechanism suited to the application.

User identity may include attributes such as:

- subject (sub) or user identifier issued by the identity provider.
- The tenant or organization in which the user is operating.
- Granted roles, groups, or permissions.
- Account status and verification level.
- Additional authentication context such as MFA or assurance level, if required by policy.

Do not treat a client-supplied email or username as proof of identity. Those values can change, may not be globally unique, or can be spoofed. The system must use a stable subject from a trusted issuer and verify the corresponding token/session.

### 2.3. Distinguishing Client Identity from Service Identity

In OAuth, `client_id` identifies a registered OAuth client. Depending on the architecture, that client may represent an application or a workload. However, `client_id` is only an identifier within the authorization system; sending it unverified in a request does not prove ownership of the client.

Service identity is typically a broader concept that can be bound to a specific workload, deployment environment, service account, certificate, or workload attestation. A single client registration may be used by multiple instances; if individual workloads must be distinguished, a finer-grained identity mechanism is required.

| Concept | Question | Example |
|---|---|---|
| End-user identity | Who is the user? | user-4821 |
| OAuth client identity | Which OAuth application is registered? | billing-portal-client |
| Service/workload identity | Which workload is calling? | spiffe://prod.example/ns/payments/sa/payment-api |
| Tenant identity | Within which organization is the request operating? | tenant-77 |
| Resource identity | Which object is being accessed? | invoice-9001 |

A system can carry all of these identities in the same request context, but it must establish the source of trust and role of each value.

## 3. Authentication and Authorization in a Dual-Identity Context

Authentication verifies an identity or credential. Authorization decides which actions a verified identity is permitted to perform, on which resources, and under what conditions.

| Question | Handling Layer | Example |
|---|---|---|
| Which workload is connecting? | Service authentication | order-api has a valid certificate or token |
| Which user requested the operation? | User authentication | User token has a valid signature |
| Is the service allowed to call the internal endpoint? | Service authorization | order-api is allowed to call inventory:reserve |
| Is the user allowed to view this order? | User/object authorization | User is the order owner or is assigned to it |
| Is the service allowed to act on behalf of the user? | Delegation authorization | order-api is allowed to forward the view-order request |
| Is the action valid in the current state? | Business authorization | Only paid orders can be refunded |

A request may undergo authentication at multiple layers. For example, a gateway authenticates the user token, and then the backend uses mTLS to call an internal service. The service receiving the request must verify the calling workload and, if acting on behalf of a user, verify the user delegation information passed via a trustworthy mechanism.

Do not collapse everything into a single `isAuthenticated` flag. An authenticated service does not automatically make the user authenticated; a logged-in user does not automatically permit all internal services to call one another.

## 4. Three Common Request Models

### 4.1. Service Calling on Its Own Behalf

A scheduled data-sync job has no logged-in user. The request carries only a service identity.

Example: inventory-reconciliation-worker calls an endpoint to read stock levels for reconciliation.

In this case:

- The caller is an authenticated workload.
- There is no end-user identity.
- Permissions are tied to the workload's responsibility.
- Object and tenant scope must be restricted by configuration.
- Audit records the service/client identity and job/correlation ID.

Do not create a fake user like `system-admin` and share that account across all jobs. Shared accounts obscure accountability and easily accumulate excessive privileges. Create dedicated workload principals with least privilege.

### 4.2. Service Calling on Behalf of a User

A customer logs into the application and requests to view an invoice. web-api receives the request and calls invoice-service.

In this case there are at least two identities:

- End-user identity: the logged-in customer.
- Service identity: web-api calling invoice-service.

Authorization must answer both questions: is web-api allowed to call this operation, and does the user have permission to view that specific invoice? The fact that web-api has permission to read invoices does not mean every user going through it has permission to read every invoice.

### 4.3. Service Performing a System Task Related to a User

A worker sends an order confirmation email after a transaction completes. The worker is authenticated by its service identity. A user ID or customer ID may appear in the event to identify the recipient, but that event does not turn the worker into the user.

The system must verify that the event comes from a trusted producer, that the event data has integrity, and that the worker only performs actions within its assigned task. If the worker calls another API, it uses its own service identity and only passes user context when there is a business purpose along with an appropriate verification mechanism.

## 5. End-to-End Model: Keeping Both Caller and Subject

A useful model separates:

- **Caller/actor:** the workload directly sending the request to the current service.
- **Subject:** the user or principal on whose behalf the action is being performed.
- **Delegation:** evidence indicating the scope within which the actor is permitted to act on behalf of the subject.
- **Resource context:** tenant, object, and business state being accessed.

Example request across three services:

```mermaid
sequenceDiagram
    participant U as End user
    participant W as Web API
    participant O as Order Service
    participant P as Payment Service

    U->>W: Request + user access token
    W->>W: Verify user token and permissions
    W->>O: mTLS/service token + user delegation
    O->>O: Verify workload and delegation
    O->>P: mTLS/service token + required context
    P->>P: Verify caller and payment permissions
    P-->>O: Result
    O-->>W: Order result
    W-->>U: Response
```

In this diagram, each service authenticates the workload calling it directly. User identity can be passed via an audience-restricted token, token exchange, or a defined delegation mechanism. Do not assume every service should receive and trust the same `X-User-Id` header.

### 5.1. Request Context Is Not Self-Proving Evidence

An in-memory object may hold `userId`, `serviceName`, `tenantId`, and `roles`, but those fields are trustworthy only when constructed from verified information. If a gateway or middleware builds the context from unauthenticated client headers, every downstream authorization decision can be forged.

Key rules:

- Obtain service identity only from verified mTLS, access tokens, or workload identity.
- Obtain user identity only from tokens/sessions with valid signatures and issuers.
- Tenant context must be derived from or checked against identity and policy.
- Object IDs from requests still require object-level authorization.
- Never allow clients to set role, scope, actor, or `isAdmin` themselves.

## 6. Mechanisms for Authenticating Service Identity

### 6.1. OAuth 2.0 Client Credentials

The Client Credentials flow is generally suitable when a workload needs an access token to call an API using its own application identity.

General flow:

1. The service authenticates to the authorization server using client authentication.
2. The authorization server checks the client and policy.
3. The service receives an access token with the appropriate audience and scope.
4. The service sends the token to the resource server.
5. The resource server verifies the token and enforces authorization.

A service-to-service token should not be treated as a user token. In the client credentials flow, the principal usually represents the client/application; there is no end-user identity unless a separate delegation mechanism is used.

Client authentication methods may include `client_secret_basic`, `private_key_jwt`, or mTLS depending on the authorization server configuration. Do not use a static client secret as a shared password across all workloads when a safer workload identity mechanism is available.

### 6.2. Mutual TLS

mTLS requires both client and server to validate certificates during the TLS handshake. A service can use a certificate bound to its workload identity to prove identity at the connection layer.

Checks required:

- Does the certificate chain lead to an accepted trust anchor?
- Is the certificate still valid and unrevoked per policy?
- Which service principal does the SAN/URI or subject map to?
- Is that workload allowed to call the target service?
- Does the proxy or service mesh propagate the verified identity in a trustworthy manner?

Checking only that a certificate was signed by a trusted CA is insufficient if that CA issues certificates for many workloads with different permissions. Explicit identity mapping and authorization are required.

### 6.3. Platform Workload Identity

Cloud providers, Kubernetes, or service meshes can issue workload identities based on service accounts, metadata, or automatically issued tokens. The advantage is reducing the need to store long-lived client secrets in configuration files.

However, you must constrain trust domains, namespaces, service accounts, audiences, and token exchange permissions. A workload in an untrusted namespace must not automatically inherit production workload privileges just because it runs in the same cluster.

### 6.4. API Keys and HMAC

API keys can identify clients in some integrations. HMAC request signing adds request integrity checking if the signature covers necessary components such as method, path, body digest, timestamp, and nonce.

These mechanisms do not inherently provide an end-user identity. If an API key represents a partner, the system only knows the partner made the call; if the partner's end user must be known, a separate authorized and verifiable token or assertion is required.

## 7. Mechanisms for Authenticating End-User Identity

### 7.1. OpenID Connect and User Sessions

OIDC is commonly used to authenticate users and provides an ID Token containing information about the login event. The ID Token is primarily meant for the OIDC client to verify authentication results; it should not automatically be used as an access token to call arbitrary APIs.

APIs typically receive an access token issued for a specific resource server. The resource server must verify the signature, issuer, audience, expiration, and required claims according to the token profile.

If using session cookies, the server must validate the session on every request, protect cookies with appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite`, and apply CSRF defenses when required by the cookie model.

### 7.2. User Access Tokens

A user access token can carry subject, audience, scope, role, or tenant context. The resource server must verify the token against its trust configuration:

- Signature and algorithm are in the allowlist.
- Issuer matches an accepted identity provider.
- Audience includes the target API.
- `exp`, `nbf`, and related timestamps are valid.
- Subject maps properly to a user record.
- Scopes/roles match the operation.
- Account status or revoked permissions are handled according to policy.

Do not just decode a JWT and trust its claims. Decoding only reads the payload; it does not verify the signature or issuer.

### 7.3. User Identity Context Can Vary by Tenant

A user may belong to multiple tenants and hold different roles in each tenant. Therefore, a global user ID is not enough to make authorization decisions.

For example, user `u-123` is a viewer in tenant A but an approver in tenant B. The request must establish the tenant context and verify membership, role, and object ownership within that tenant. Do not trust a client-supplied `tenantId` without verifying valid user membership.

## 8. Delegation: Services Acting on Behalf of Users

Delegation is a mechanism allowing an actor to perform actions within a scope authorized by a subject or authority. In APIs, delegation enables a backend to call another service on behalf of a user without turning the service into the user and without sharing user passwords.

### 8.1. Delegation vs. Impersonation

- **Delegation:** the service keeps its own identity and holds proof that it is permitted to perform certain actions on behalf of the user.
- **Impersonation:** the system behaves as if the service itself were the user; this can lose information about the actual actor if auditing does not record it separately.
- **Service autonomy:** the service performs a system task on its own, with no user subject.

Delegation is usually easier to audit because both actor and subject can be recorded. If a framework requires creating a security context representing the user, retain the actor identity in the context/audit and clearly constrain the scope of impersonation.

### 8.2. Token Exchange and Delegated Tokens

OAuth 2.0 Token Exchange (RFC 8693) defines how to exchange an input token for another token for a specific target. Depending on the authorization server and deployment profile, the new token can express the subject, actor, audience, or narrowed scope.

Conceptual example:

1. web-api receives a user access token intended for web-api.
2. web-api authenticates itself to the authorization server.
3. web-api requests a new token for order-service with the required scopes.
4. The authorization server evaluates policy and issues an appropriate token.
5. order-service verifies the token, audience, and actor/subject relationship.
6. order-service checks permissions on the specific order.

Not every authorization server supports token exchange; how actor and subject are represented depends on the profile and configuration. Do not mint your own JWT with arbitrary claims and treat it as standard token exchange.

### 8.3. Narrowing Scope and Audience

Forwarded or exchanged tokens should have:

- An audience strictly for the target service.
- Minimal scopes for the operation to be performed.
- A short lifetime appropriate to the flow.
- Subject and actor clearly represented per the profile.
- Tenant or context constraints if required by policy.

Do not issue a token with a broad audience for all microservices if each service can receive a token tailored to itself. This reduces the risk of a token stolen at one service being used at another.

### 8.4. Do Not Unconditionally Forward User Tokens

Forwarding the raw user access token across multiple services can create a bearer token with inappropriate scope and audience. Before forwarding, verify whether the token was issued for the receiving service and whether policy permits delegation.

If a token is intended only for web-api, order-service should not accept it as a token for order-service. Use token exchange, delegated tokens, or a signed and appropriately scoped identity propagation mechanism.

## 9. Risks of Merging or Confusing Identities

### 9.1. Confused Deputy

Confused deputy occurs when a service with broad privileges is persuaded by a caller to exercise its own privileges for a purpose the caller is not permitted to perform.

Example:

- document-service has permission to read all documents.
- web-api calls document-service and passes `X-User-Id: user-A`.
- document-service trusts the header and returns user A's document.
- An attacker modifies the header to user B and receives B's document.

document-service authenticated web-api, but failed to verify that user B had permission on the document. The service became an over-privileged deputy that was misused.

Mitigations:

- Verify the calling service.
- Verify user/delegation context with a trusted token or assertion.
- Enforce object authorization at the service owning the data.
- Restrict service permissions to required operations and scopes.
- Do not trust user IDs or tenant IDs in unsigned/unverified headers.
- Record actor and subject separately in audit logs.

### 9.2. Privilege Escalation via Service Accounts

If multiple workloads share a single service account with administrative privileges, compromising one workload can escalate to access across all workloads.

Best practices:

- Use separate identities for each service or workload group sharing the same responsibilities.
- Restrict scopes and audiences.
- Separate production identities/permissions from staging/development.
- Limit which components can mint or exchange tokens.
- Monitor which workloads exercise sensitive permissions.
- Rotate and revoke credentials throughout their lifecycle.

### 9.3. Trusting Client-Supplied Identity Headers

Headers like `X-User-Id`, `X-Role`, `X-Tenant-Id`, `X-Service-Name`, and `X-Authenticated-User` can be useful metadata once a trusted gateway has verified and overwritten them. However, if a public client can send those same headers and the gateway passes them through unmodified to the backend, an attacker can spoof identity.

If propagating identity via internal headers:

1. The gateway must strip any same-named headers sent by the client.
2. The gateway verifies the identity source.
3. The gateway creates new headers from the verified context.
4. The backend only accepts headers from the gateway over a protected and authenticated channel.
5. Service-to-service trust must be constrained by mTLS, network policy, or tokens.
6. Ensure no direct access path bypasses the gateway while still trusting those headers.

In multi-service architectures, signed tokens or token exchange usually establish clearer trust boundaries than a set of free-form headers.

### 9.4. Using User Tokens as Service Credentials

A user token typically has an audience, scope, lifetime, and policies tied to the user. Using it as a general service credential can blur identities and broaden exposure if the token is stored or reused.

Services should authenticate themselves using workload identity. When user context is needed, pass it separately via delegation. The two credential layers serve different purposes.

### 9.5. Using Service Tokens to Bypass User Permissions

A backend permitted to read all invoices must not automatically exercise that privilege for every user request. If a user may only view their own invoices, the backend must perform user/object authorization or use a delegated token with matching scopes and policies.

If a service checks only "valid internal token", an attacker can abuse a public endpoint as a proxy to access data the service can reach but the user cannot.

## 10. Designing Authorization with Actor, Subject, and Resource

A complete authorization decision requires at least:

- Actor: the workload directly calling the service.
- Subject: the user or principal being represented, if any.
- Action: the operation to be performed.
- Resource: the involved object and tenant.
- Context: state, time, origin, assurance level, or business conditions.
- Delegation: proof and bounds of delegation when the actor acts on behalf of the subject.

This can be modeled as:

\[
Decision = Policy(Actor, Subject, Action, Resource, Context)
\]

Not every request has a human user subject. For system jobs, the subject may be absent and the policy permits only a defined set of actions for the service principal.

### 10.1. Policy Examples

| Actor/service | Subject/user | Action | Resource | Decision |
|---|---|---|---|---|
| order-api | User A | Read | Order belonging to A | Allow if user has permission |
| order-api | User A | Read | Order belonging to B | Deny |
| invoice-worker | None | Generate | Assigned batch | Allow within job scope |
| payment-api | User A via delegation | Charge | Payment intent of A | Allow if delegation and state are valid |
| report-worker | None | Export | Different tenant | Deny |
| admin-api | Admin B | Approve | Assigned transaction | Allow if separation of duties is met |

### 10.2. Do Not Union Actor and Subject Permissions by Default

A common mistake is merging service and user permissions into one set and allowing an action if either has permission. That easily lets broader service privileges override user restrictions.

Policies must explicitly define the model:

- Whether the service is permitted to call the operation.
- Whether the user is permitted to request the action.
- Whether delegation permits the service to perform that exact action on behalf of the user.
- Whether the object falls within the subject's or client's scope.
- Whether business conditions are satisfied.

In many flows, both service permission and user/delegation permission must be satisfied simultaneously. Do not use an arbitrary logical OR to merge the two principals.

### 10.3. Object- and Tenant-Level Permissions

Even when both service and user are authenticated, the server must still check the object. For example, invoice-service receives an `invoiceId` and a delegated user token. The service must verify that the invoice belongs to a tenant the user may access and that the user is authorized to read that type of invoice.

Do not rely on hard-to-guess IDs, UUIDs, or the fact that an API Gateway already authenticated the user to replace checks at the resource-owning service. This is essential for preventing BOLA and tenant isolation failures.

## 11. Identity Data Models in Applications

You can define an explicit request context instead of passing separate raw ID strings around.

Illustrative Java example:

```java
public record ServicePrincipal(
        String serviceId,
        String clientId,
        Set<String> scopes
) {}

public record UserPrincipal(
        String issuer,
        String subject,
        String tenantId,
        Set<String> authorities
) {}

public record DelegationContext(
        String actorServiceId,
        String subjectUserId,
        String audience,
        Instant expiresAt
) {}

public record RequestIdentity(
        ServicePrincipal caller,
        UserPrincipal subject,
        DelegationContext delegation
) {}
```

This is a conceptual model; you need to add validation, nullability handling, and representation for requests without a user. Never construct these records from JSON sent by a public client. They must be built from a verified security context and a trusted delegation token.

### 11.1. Separate Authentication Material from Business Data

Do not place raw access tokens, API keys, or certificate private keys into `RequestIdentity`. The context should contain only the verified attributes needed for authorization and auditing. Original credentials should stay in the authentication layer and not leak into business services.

### 11.2. Avoid Generic String Principals

A string-based `Principal` can cause confusion if a user's `sub` and a service name share the same format. Using distinct types such as `ServicePrincipal` and `UserPrincipal` lets the compiler and code reviewers catch accidental mix-ups.

If a framework provides only a single generic principal interface, use explicit type/claim fields or typed wrappers to distinguish them. Do not infer principal type from string prefixes or email formats.

## 12. Spring Security Examples

Spring Security can authenticate various request types, but application architecture must decide explicitly which principal types are accepted at each endpoint.

### 12.1. Endpoint for End Users

A resource server can verify a JWT access token. After verification, the application retrieves the subject and authorities from the framework-created authentication object.

Conceptual example:

```java
@GetMapping("/v1/me/invoices")
public List<InvoiceDto> myInvoices(
        @AuthenticationPrincipal Jwt jwt
) {
    String issuer = jwt.getIssuer().toString();
    String subject = jwt.getSubject();

    return invoiceService.findVisibleToUser(issuer, subject);
}
```

This example only extracts the subject from a JWT already verified by the resource server. `invoiceService` must still check tenant, permissions, and object scope; never return all invoices based solely on the presence of a subject.

### 12.2. Endpoint for Service Principals

An internal endpoint can accept an access token issued via client credentials or an identity verified via mTLS. Authorization must check the service principal and granted scopes.

Logic example:

```java
public ReportResult generateReport(
        ServicePrincipal caller,
        ReportRequest request
) {
    if (!caller.scopes().contains("reports:generate")) {
        throw new AccessDeniedException("Insufficient service permission");
    }

    return reportService.generateForAllowedScope(caller, request);
}
```

This illustrates policy logic, not a complete Spring Security configuration. `ServicePrincipal` must be constructed from a verified token/certificate, not from arbitrary headers.

### 12.3. Endpoint Requiring Both Service and User Delegation

For internal endpoints receiving requests on behalf of a user, you can simultaneously require:

- An authenticated workload caller.
- A verified delegated subject token or assertion.
- Audience matching the receiving service.
- Scopes matching the operation.
- Object belonging to the subject's scope.
- Service permitted to perform that delegation.

Do not inspect only a single `Authentication` and infer both identities if the framework or a custom filter merged them. Keep both caller and subject in a clearly structured context.

## 13. Propagating Identity Through Message Queues and Background Jobs

Not all flows are synchronous HTTP requests. Events or messages may be emitted after a request finishes and processed later by another worker.

### 13.1. An Event Containing a User ID Does Not Authenticate the User

Example event:

```json
{
  "eventId": "evt-9001",
  "eventType": "InvoiceRequested",
  "requestedBy": "user-4821",
  "tenantId": "tenant-77",
  "invoiceId": "invoice-9001"
}
```

The `requestedBy` field is just data inside the event. The worker must not treat it as proof that the user is logged in or authorized. The worker must trust the producer through message broker authentication, signatures, or an appropriate trust boundary, and then verify that the event is valid according to business rules.

### 13.2. Recording Actor and Subject in Events

If auditing who requested and which service processed an action is needed, events should record:

- `actorServiceId`: service emitting the event.
- `subjectUserId`: originating user, if any.
- `tenantId`: verified tenant.
- `delegationReference`: reference to delegation proof if needed.
- `correlationId` and `causationId`: links in the processing chain.
- `eventId`, timestamp, and version.
- Minimal business data needed by the consumer.

Do not store access tokens or API keys inside events. Credentials have dedicated lifetimes and scopes; messages can persist long-term in queues, DLQs, backups, or logs. If a consumer must continue acting on behalf of a user, design background delegation separately with appropriate permissions and lifetimes.

### 13.3. Background Jobs May Outlive User Sessions

A job may run after a user token has expired or a login session has ended. Do not extend user tokens indefinitely just so jobs can finish. You can persist the approved request and grant a scoped job/service authority while keeping subject and actor attribution in audit logs.

## 14. Auditing and Accountability

A good audit event distinguishes who requested, which service executed, and which object was affected.

| Audit Field | Meaning |
|---|---|
| `actor_service_id` | Workload directly performing the call |
| `subject_user_id` | User being represented, if any |
| `issuer` | Issuer of the user token or delegated token |
| `client_id` | Verified OAuth client or integration |
| `tenant_id` | Verified tenant context |
| `action` | Business action |
| `resource_type`, `resource_id` | Object accessed or modified |
| `authorization_result` | Allow/deny and appropriate policy reason code |
| `correlation_id` | Links requests across multiple services |
| `delegation_id` | Delegation reference if applicable |
| `timestamp` | Time of event |

Do not log raw tokens, API keys, private keys, session cookies, or full sensitive payloads. Logs must have restricted access, appropriate retention, and integrity protection.

During incident investigation, you should be able to answer:

- Which user initiated the action?
- Which service directly called the API?
- Which services subsequently called other services?
- Which token or delegation was used?
- Which objects and tenants were affected?
- Which policy drove the authorization decision?
- Did any service exercise privileges broader than the user's scope?

If only user ID is logged, compromised workloads are hard to identify. If only service ID is logged, it is hard to trace which user originated the action.

## 15. Identity Lifecycle and Governance

### 15.1. Service Identity Lifecycle

Service identities should be managed across the workload lifecycle:

1. Register the service or workload with a clear owner.
2. Issue appropriate identity and credentials.
3. Attach minimal audience, scope, and policy.
4. Provision the identity to the correct deployment/environment.
5. Monitor usage and permission changes.
6. Rotate certificates/secrets or refresh tokens per mechanism.
7. Revoke when the workload is decommissioned, compromised, or no longer needs access.

Do not reuse production identities in test environments. Do not share one service account across multiple independent applications if separation of permissions and auditing is needed.

### 15.2. End-User Identity Lifecycle

User identity can change with account state:

- Login, logout, and session expiration.
- Account locked or deleted.
- Tenant membership revoked.
- Roles or permissions changed.
- Sessions or tokens revoked.
- MFA or assurance level changed.

APIs must define acceptable propagation delay when permissions change. Self-contained JWTs may remain valid until expiration without revocation/introspection or additional state checks. Do not assume a role change in a database immediately updates every already-issued token.

### 15.3. Delegation Lifecycle

Delegation requires:

- Granting user or policy.
- Actor permitted to act.
- Subject being represented.
- Resource/action scope.
- Audience and expiration.
- Ability to revoke or invalidate.
- Audit trail.

Delegation should never be broader than the subject's needed permissions or what policy permits. When a user is locked or permissions are revoked, the system must determine how long delegated tokens remain valid and how to block further calls.

## 16. Security Testing for Service and User Identities

Testing must verify both caller and subject identities as well as the relationship between them.

| Category | Test Scenario | Expected Result |
|---|---|---|
| Service authentication | Missing service token/certificate | Denied |
| Service authentication | Certificate with wrong trust domain or token with wrong issuer | Denied |
| Service authorization | Valid service lacking required scope | Denied |
| User authentication | Expired user token or wrong audience | Denied |
| User authorization | User lacks tenant membership | Denied |
| Object authorization | User A accesses object belonging to B | Denied |
| Delegation | Token lacks valid actor/delegation | Denied |
| Audience | Token for service A sent to service B | Denied |
| Header spoofing | Client sends `X-User-Id` or `X-Service-Name` | Header not trusted |
| Confused deputy | Broadly privileged service asked by unprivileged user to access data | Denied |
| Background job | Spoofed event or untrusted producer | Denied |
| Revocation | Workload/user/delegation revoked | Denied within revocation SLA |
| Audit | Request across multiple services | Contains actor, subject, and correlation chain |

### 16.1. Actor-Subject Matrix Testing

Test multiple combinations:

- Service A + User A + Object A.
- Service A + User A + Object B.
- Service A + User B + Object A.
- Service B + User A + Object A.
- Service A without user + object within job scope.
- Service A with user delegation but insufficient scope.

Cross-cutting combinations help catch bugs where only one principal or only a generic role is checked.

### 16.2. Trust Boundary Testing

Test gateways and services directly:

- Identity headers from public clients must be stripped or overwritten.
- Services cannot call backends directly and spoof trusted headers.
- Tokens must carry the right audience.
- Services trust only configured issuers/certificates.
- Staging tokens cannot be used in production.
- Delegation cannot escalate scope across services.

## 17. Common Design Mistakes

1. **Treating service identity as user identity.** An authenticated service does not prove the end user has permission.
2. **Logging only service ID.** Fails to trace which user initiated the action.
3. **Logging only user ID.** Fails to trace which workload actually made the call.
4. **Trusting `X-User-Id` or `X-Tenant-Id`.** Client-supplied headers can be spoofed.
5. **Using a shared service account.** One compromised workload can seize privileges of many services.
6. **Using client credentials as user login.** Client credentials authenticate applications, not end users.
7. **Forwarding user tokens to every service.** Tokens may have wrong audiences and excessive privileges.
8. **Not using token exchange/delegation when needed.** The receiving service lacks clear evidence of actor and subject.
9. **Using service permissions to bypass user permissions.** This is a form of confused deputy.
10. **Combining actor and subject permissions with OR.** Broad service privileges can override user restrictions.
11. **Skipping object checks at the data-owning service.** Gateway authentication does not replace BOLA protection.
12. **Skipping tenant context checks.** Valid users can still access another tenant's data.
13. **Skipping audience and issuer checks.** A token valid at one service can be misused at another.
14. **Putting tokens into message queues.** Credentials can persist long-term in queues, DLQs, and backups.
15. **Lacking a revocation plan.** Old certificates, tokens, or delegations continue working after permissions change.

## 18. Design Checklist

Before releasing an API or service-to-service flow, confirm:

- [ ] The direct calling service/workload is clearly identified.
- [ ] Whether an end-user subject exists or this is an independent system task is determined.
- [ ] Service identity is authenticated with a trusted mechanism.
- [ ] User identity is verified from a token/session with appropriate issuer and audience.
- [ ] Public-client-supplied headers are never used as proof of identity.
- [ ] Services only have permissions to call required operations.
- [ ] Users are authorized on specific objects and tenants.
- [ ] When acting on behalf of a user, delegation clearly specifies actor, subject, audience, scope, and expiry.
- [ ] Tokens are restricted in audience and scope per target service.
- [ ] Service tokens are never used to bypass user authorization.
- [ ] Events/messages contain no raw credentials and enforce proper producer trust.
- [ ] Audit logs record service actor, user subject, resource, and correlation ID separately.
- [ ] Tests cover confused deputy, header spoofing, audience mismatch, and cross-tenant scenarios.
- [ ] Provisioning, rotation, revocation, and ownership lifecycle exist for every identity.
- [ ] Monitoring tracks anomalous service behavior, delegation failures, and out-of-scope access.

## 19. Conclusion

Service identity and end-user identity represent two distinct roles in a request. Service identity identifies which workload is connecting and making the technical call; end-user identity identifies which user is being represented in the business action. A request may have only a service identity when it is a system task; requests on behalf of a user must preserve both the workload caller and the subject along with delegation proof.

Secure design requires authenticating services and users with appropriate mechanisms, keeping actor and subject distinct, constraining tokens by audience/scope, checking permissions by object and tenant, and never trusting self-declared headers. When a service holds broader privileges than a user, authorization must prevent the service from becoming a confused deputy.

Finally, auditing and testing must preserve the link among initiator, executing workload, delegation, resource, and policy decision. In doing so, the system can control permissions at every endpoint, investigate incidents, and reduce the risk of a legitimate service being abused to bypass user permissions.
