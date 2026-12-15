# Distributed Identity

> **Chapter:** Authentication in Distributed Systems  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Learners will understand how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Modeling user, workload, and service identities when requests traverse multiple components, trust domains, or organizations; designing how identity context is verified, linked, propagated, and revoked; ensuring subject, actor, issuer, audience, tenant, and permissions are never confused in distributed systems.

## Learning Objectives

After this lesson, learners can:

1. Explain distributed identity and distinguish between identity, authentication, federation, delegation, and authorization.
2. Model principals for users, workloads, service accounts, clients, and external systems.
3. Design trust domains, issuers, subject identifiers, and stable identity linking rules.
4. Analyze how identity context flows through gateways, service meshes, APIs, and message brokers.
5. Choose appropriate identity propagation mechanisms: access tokens, token exchange, mTLS, workload identity, or signed assertions.
6. Verify issuer, audience, subject, actor, tenant, scope, expiration, and token profile.
7. Prevent confused deputy, identity spoofing, cross-tenant access, and privilege escalation during delegation.
8. Manage identity lifecycle, provisioning, deprovisioning, credential rotation, and revocation across multiple services.
9. Evaluate consistency, caching, event propagation, clock skew, and failure modes of identity state.
10. Build a test matrix for federation, propagation, revocation, tenant isolation, and distributed failures.

## 1. What is Distributed Identity?

**Distributed identity** is the way an entity's identity is represented, verified, and used when requests or operations traverse multiple services, applications, platforms, and trust domains.

In a simple application, a single server can both authenticate users and check permissions within the same process. In a distributed system, a request may pass through:

- A browser or mobile application.
- An Identity Provider (IdP) and Authorization Server.
- An API Gateway or edge proxy.
- Backend services and a service mesh.
- Message brokers, workers, and scheduled jobs.
- Databases or resource servers.
- Partner systems belonging to other organizations.

Each component may have its own principal representation, its own state cache, and different timing for receiving information. Without a unified identity model, one service might treat a user ID as a verified identity while another treats it merely as caller-asserted data.

### Example

A learner logs into the Learning Portal using their school's IdP. The Portal calls the Enrollment Service to enroll in a course. The Enrollment Service then calls the Billing Service to check payment obligations.

In this chain, it is necessary to distinguish:

- The learner is the business subject.
- The Learning Portal is the workload making the request.
- The IdP is the issuer that authenticates the user.
- The Enrollment Service is the service receiving the request.
- The Billing Service is the downstream resource server.
- The school's tenant defines the data scope and policy.

The Billing Service needs to know that the request from the Enrollment Service has a valid identity, while also knowing which learner the request is acting on behalf of and whether querying fees for the corresponding tenant is permitted.

### Identity is Not Just a Username

Usernames, emails, or display names can change, collide, or be reused. An identity model requires a stable identifier within the proper namespace, along with an issuer/trust domain and clear linking rules.

## 2. Distinguishing Identity, Authentication, Federation, Delegation, and Authorization

These concepts are related but not interchangeable:

| Concept | Question | Example |
| --- | --- | --- |
| **Identity** | Which entity is being represented? | User ID, workload ID, service principal. |
| **Authentication** | What evidence verifies the entity? | Password, passkey, certificate, signed token. |
| **Federation** | Why does this system trust an identity verified by another system? | RP trusts an assertion/token from a partner IdP. |
| **Identity linking** | Do two identifiers across systems belong to the same entity? | A school account is linked to a Learning Platform account. |
| **Delegation** | Which actor is permitted to act on behalf of which subject? | Learning API calls Enrollment API on behalf of a learner. |
| **Authorization** | What can the principal do on which resource? | Read-only access to enrollments belonging to the granted tenant. |
| **Provisioning** | How are identities and permissions created, updated, or revoked? | Synchronizing memberships from a directory/HR system. |

A valid token does not automatically prove that every claim inside has the same meaning across every system. Resource servers must understand their own issuer, subject namespace, audience, actor, and policies.

### Successful Authentication Does Not Mean Permission is Granted

A user may be successfully authenticated by an IdP yet no longer hold membership in a tenant. A service may hold a valid certificate yet lack permission to call a refund endpoint. Federation only establishes a trust relationship regarding evidence and issuer; authorization is still decided by the resource owner.

## 3. Types of Principals in Distributed Systems

A system typically has multiple types of principals:

| Principal | Represents | Identifier Example |
| --- | --- | --- |
| Human user | End user. | Subject ID issued by an IdP. |
| Workload | Running process, pod, VM, or service. | SPIFFE ID or cloud workload identity. |
| OAuth client | Application registered at an Authorization Server. | Client ID. |
| Service account | Machine identity provisioned within a platform. | Namespace/service-account pair. |
| Organization/tenant | Organizational or customer scope. | Tenant ID within the platform's namespace. |
| External partner | Federated system or organization. | Partner principal mapped from an external issuer. |
| Device | Device with a managed identity. | Device certificate or managed device ID. |

Do not use a single generic principal ID field while ignoring principal type and issuer. The value `user-123` from IdP A does not necessarily represent the same entity as `user-123` from IdP B.

### Principals Need Namespaces

A semantically safe identifier usually requires at least:

- Principal type.
- Issuer or trust domain.
- Subject identifier.
- Environment or tenant context when required.
- Status and validity period.

For example, an issuer + subject pair is typically more stable than an email. In OIDC, the subject is defined within the scope of the issuer; `sub` values from two different issuers should never be compared as if they shared the same namespace.

## 4. Trust Domain and Issuer Models

A **trust domain** is the scope within which a system defines its identity sources, issuers, and trust policies. An organization may have multiple trust domains for production, staging, partners, or environments with different assurance levels.

~~~mermaid
flowchart TD
    U["User"] --> IDP["School IdP"]
    W["Workload identity provider"] --> AS["Authorization Server"]
    IDP --> AS
    AS --> T["Token / assertion"]
    T --> G["API Gateway"]
    G --> A["Enrollment API"]
    A --> B["Billing API"]
    P["Partner IdP"] --> F["Federation trust"]
    F --> AS
~~~

### Trust Must Not Be Inferred From Names

An issuer should only be trusted when explicitly configured and managed. Never trust an issuer simply because its hostname contains a brand name or its certificate chain leads to a public CA.

Trust configuration must specify:

- Exact issuer identifier.
- Metadata/JWKS or signing key source.
- Allowed audience/resource servers for the token.
- Token/assertion type and profile.
- Subject namespace and mapping rules.
- Attributes permitted for use in authorization.
- Lifetime, key rotation, and trust revocation mechanisms.

### Separating Trust by Environment

Staging tokens should never be accepted in production just because they share a CA or issuer family. Separating issuers, audiences, keys, and trust bundles by environment reduces confusion and blast radius.

## 5. Stable Identifiers and Identity Linking

Identity linking connects two verified accounts or identifiers. For example, a learner links their school IdP account to an existing Learning Platform account.

### Linking Principles

- Use stable identifiers with an explicit issuer, not just email or display name.
- Require proof of control over both accounts according to policy.
- Do not automatically merge solely because email addresses match.
- Record who initiated the link, timestamp, source, and verification method.
- Provide notifications and unlink/recovery workflows.
- Protect against account takeover during linking or unlinking.
- Handle cases where an external subject is mistakenly linked to multiple local accounts.

### Why Email is Not Enough

Emails can change, be reassigned to someone else, or follow different aliasing rules across providers. If a system uses email as a permanent identity key, changing an email or reusing an address can lead to account takeover or mislinking.

### Linking Model

An identity link table might store:

~~~sql
CREATE TABLE external_identity_link (
    local_subject_id VARCHAR(200) NOT NULL,
    issuer VARCHAR(500) NOT NULL,
    external_subject VARCHAR(300) NOT NULL,
    linked_at TIMESTAMP NOT NULL,
    link_status VARCHAR(30) NOT NULL,
    PRIMARY KEY (issuer, external_subject),
    UNIQUE (local_subject_id, issuer)
);
~~~

This schema is illustrative only. Production systems need policies for multiple external identities per issuer, tenant-scoped linking, auditing, encryption, deletion, and appropriate unique constraints. Do not store tokens or credentials in the link table.

## 6. Identity Context and Propagation Across Multiple Services

When a request traverses multiple services, each hop must know which identity is preserved, which identity is newly created, and who is responsible for verification.

### Minimal Context

Depending on the architecture, context may include:

- Issuer.
- Subject/principal.
- Actor or client making the request.
- Audience/resource.
- Tenant.
- Scope/permission.
- Authentication context/assurance when required.
- Token ID or correlation reference.
- Issued-at and expiration timestamps.
- Delegation chain or actor context.

Do not pass all user information to every service. Share only the attributes needed for downstream decisions, following the principle of data minimization.

### Multi-Hop Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Learner
    participant P as Learning Portal
    participant AS as Authorization Server
    participant E as Enrollment Service
    participant B as Billing Service
    U->>P: Request with authenticated session
    P->>AS: Request token for Enrollment API
    AS-->>P: Access token audience Enrollment
    P->>E: Request + access token
    E->>E: Verify issuer, audience, subject, actor
    E->>AS: Token exchange for Billing API if needed
    AS-->>E: Token audience Billing, narrow permissions
    E->>B: Request + new token
    B->>B: Verify token and tenant/resource
    B-->>E: Result
    E-->>P: Business result
~~~

### Do Not Forward Every Token

A token with the Enrollment API audience should not be sent verbatim to the Billing API. Token exchange or an appropriate delegation mechanism creates a new token for the exact downstream audience and scope.

If user delegation is not needed, a service can use its own workload identity. The decision depends on whether the downstream service needs to know the end actor or only the calling service.

## 7. Subject, Actor, and Delegation Chain

One of the most serious mistakes is confusing the calling service with the user the service represents.

- **Subject:** the entity to whom the permissions or data pertain.
- **Actor:** the principal performing the action.
- **Client/workload:** the application or service sending the request.
- **Issuer:** the party issuing the evidence.
- **Audience:** the resource server intended to receive the token.

For example, a learner requests a transcript export. The Learning API is the actor making the request to the Transcript Service; the learner is the subject. The Transcript Service needs to verify that the Learning API is allowed to perform this type of export and that the learner has rights to that record.

### Delegation Must Be Bounded

- The subject must be verified from a trusted token or context.
- The actor must be authenticated independently.
- The audience must be the specific downstream API.
- The scope must not exceed the permissions the subject/actor is allowed to delegate.
- Delegation must not automatically pass on the service's admin privileges.
- The chain must limit depth and lifetime.
- The resource server must check tenant and ownership.

### Confused Deputy

A confused deputy occurs when a service with broad privileges is tricked into using its privileges for an insufficiently privileged caller. For example, a Reporting Service has permission to read all tenants but accepts an arbitrary tenant ID from the request. Without binding the tenant to the token/policy, a caller could instruct the service to read another tenant's data.

The mitigation is to check actor, subject, tenant, and resource server-side; never trust client-supplied tenant IDs or roles.

## 8. Tokens as a Vehicle for Identity Context

An access token can carry identity context and access permissions. A token is not the original identity; it is evidence issued by an issuer according to a specific profile and purpose.

### Important Claims

- `iss`: issuer.
- `sub`: subject within the issuer's namespace.
- `aud`: audience/resource server.
- `exp`, `nbf`, `iat`: time bounds.
- `client_id` or `azp`: client/application depending on profile.
- `scope` or `permission`: granted permissions.
- `tenant`/`org` claim: organizational scope if the issuer is authoritative to issue it.
- `act` or actor-related claim: delegation information depending on profile.
- `jti`: token identifier if used.
- `cnf`: confirmation/binding claim in certain sender-constrained tokens.

Not every token contains all of these claims. Resource servers must adhere to the agreed token contract and profile.

### Token Checks at Each Trust Boundary

1. Verify the signature or introspect via a trusted issuer.
2. Check the exact issuer.
3. Check that the audience matches the API.
4. Check expiration and clock skew.
5. Check the token type/profile.
6. Identify the subject and client/actor according to the schema.
7. Check scope/permission for the action.
8. Check tenant and resource ownership.
9. Check revocation or sender binding if required.
10. Construct an immutable request principal for downstream processing.

Never decode a JWT and trust its claims without verifying the signature and issuer. Never accept an ID token as an access token merely because both use the JWT format.

## 9. Federation Across Multiple IdPs and Organizations

Federation allows a system to trust authentication results or attributes issued by another IdP under an agreement.

For example, the Learning Platform accepts logins from multiple university IdPs. Each IdP has a different issuer, subject namespace, signing keys, and attributes.

### Federation Trust Must Define

- Accepted issuers.
- How metadata/signing keys are distributed and updated.
- Audience and recipient.
- Subject mapping.
- Authentication context and assurance.
- Attribute release policy.
- Tenant mapping and membership source.
- Key rotation, incident response, and trust termination.

### Do Not Treat Assertions Identically Across IdPs

A `role=student` claim from IdP A does not necessarily have the same meaning as `role=student` from IdP B. Mapping must be done by issuer, tenant, attribute semantics, and contract. Do not trust arbitrary attributes simply because they appear in a validly signed assertion.

### OIDC and SAML

- OIDC typically uses an ID token for authentication results at the client and an access token for resource APIs.
- A SAML assertion carries subject, conditions, audience, and attributes per the protocol.
- Both require verifying issuer, signature, audience, time, and transaction binding.
- State/nonce/InResponseTo and replay detection help bind responses to the right flow.
- Federation does not replace internal authorization by the resource owner.

## 10. Workload Identity in Distributed Systems

Workload identity represents a process, pod, VM, job, or service account. It enables services to authenticate one another without relying on dynamic IPs or long-lived shared secrets.

Sources may include:

- Kubernetes service accounts and projected identity tokens.
- Cloud workload identity or managed identity.
- SPIFFE/SPIRE.
- Certificates issued by an internal CA.
- OAuth client registration combined with `private_key_jwt` or mTLS.

### Identifying Workloads

A workload identity can be represented by a URI SAN/SPIFFE ID or a subject issued by a cloud identity provider. The identity must be mapped to a clear service principal and policy.

Do not issue the same workload identity to all pods merely because they share a namespace. If one workload is compromised, a shared identity increases the blast radius and obscures accountability.

### Authentication and Authorization

mTLS verifies the peer on the connection. An access token can carry audience/scope for the API. A policy engine or resource server decides which actions the service may invoke. These layers complement each other; they do not replace one another.

## 11. Gateways, Service Meshes, and Identity Propagation

Gateways and service meshes can verify identity at one hop and then propagate context downstream. This is a critical trust boundary.

### Gateway Pattern

- The gateway verifies the token from the client.
- The gateway authenticates to the backend via mTLS.
- The backend authenticates the gateway on the internal hop.
- Identity context is propagated via token exchange or integrity-protected metadata.
- The backend does not trust headers from the Internet or requests that do not pass through an authenticated gateway.

### Header Forwarding

Headers such as `X-User`, `X-Principal`, or `X-Client-Cert` can be spoofed if the backend trusts them directly from the caller. If using headers:

- The proxy strips inbound headers of the same name.
- The proxy regenerates the values from the verified identity.
- The backend accepts traffic only from the authenticated proxy.
- Integrity protection and versioning/schema conventions are enforced.
- The backend has no uncontrolled bypass paths.

### Service Mesh

A service mesh typically uses mTLS to authenticate workloads between sidecar/ambient proxies. Authorization policies can be based on service identity, namespace, and service account. However, mesh identity does not automatically prove the user subject or delegation. Applications need a separate mechanism to propagate user context when required by business logic.

## 12. Identity Propagation via Message Brokers and Events

Not every request is synchronous. A service may publish an event to Kafka, RabbitMQ, or a queue, with a worker processing it later.

### Questions to Answer

- Which workload published the event?
- Which actor/subject does the event represent?
- Which issuer verified the identity?
- Is the consumer authorized to execute the action from the event?
- Could the event be replayed or tampered with?
- Is the identity context still valid when the consumer processes it minutes or hours later?

### Illustrative Event Envelope

~~~json
{
  "event_id": "evt-8f21",
  "event_type": "enrollment.requested",
  "issuer": "https://id.example.edu",
  "subject": "learner-204",
  "actor": "workload:learning-api",
  "tenant": "university-a",
  "issued_at": "2026-11-22T09:15:00Z",
  "correlation_id": "corr-72a1",
  "data": {
    "course_id": "course-18"
  }
}
~~~

This is an illustrative envelope. Events should not contain bearer tokens, session cookies, passwords, OTPs, or recovery secrets. Consumers must verify the message source via broker ACLs, signatures, or transport identity per the architecture, then validate the schema, event ID, tenant, and business permissions.

### Identity Context in Events is Not an Infinite Credential

If an event stores subject and actor, that is descriptive context from the time of emission. The consumer must decide by policy whether to use that snapshot or re-check membership/account status at processing time. For sensitive operations, re-authorization or current state verification may be required.

## 13. Identity Lifecycle and Distributed Provisioning

The identity lifecycle encompasses creating, activating, updating, suspending, restoring, and deleting identities as well as their associated permissions.

In a multi-service system, state can be synchronized via provisioning protocols, event buses, or APIs.

### Common Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: Verify and provision
    Active --> Suspended: Security or lifecycle decision
    Suspended --> Active: Review and reinstate
    Active --> Deprovisioned: Membership or employment ends
    Suspended --> Deprovisioned: Approved removal
    Deprovisioned --> [*]
~~~

### SCIM and Provisioning

SCIM can help synchronize user/group lifecycles between an identity system and an application. However, each consumer must verify the provisioning source and handle event versions/ordering. Do not treat a valid SCIM request as runtime access permission for arbitrary APIs.

### Deprovisioning

When a user leaves an organization:

- Revoke tenant-level memberships/roles.
- Invalidate sessions and refresh tokens according to policy.
- Handle API keys, passkeys, devices, and external identity links.
- Synchronize to RPs and downstream services.
- Retain audit logs and data per retention policy.
- Do not delete business history if regulatory retention requires keeping it.
- Verify no shadow accounts or forgotten service credentials remain.

### Partial Failure

One service may receive a deprovision event while another has not yet received it. Systems need propagation SLAs, retries, dead-letter queues, reconciliation, and fast deny mechanisms for sensitive operations. Never assume an event bus guarantees all services update simultaneously.

## 14. Consistency, Caching, and Revocation

Distributed identity can experience temporary inconsistency if tokens, memberships, or account states are cached across multiple nodes.

### Types of State

- Token validity and revocation.
- Account active/suspended/deprovisioned status.
- Tenant membership and roles.
- Workload identity and certificate status.
- Federation metadata and signing keys.
- Delegation grants and consent.

### Cache Trade-offs

Caching reduces latency and dependencies, but delays the effect of changes. Systems must define:

- TTL by data type and sensitivity level.
- Event invalidation upon changes.
- Version or epoch to recognize newer state.
- Fail-open/fail-closed behavior when the identity provider is unavailable.
- Reconciliation to detect drifted consumers.
- Emergency deny mechanisms when an account or workload is compromised.

Do not use a single uniform TTL for all identity data. Memberships may change less frequently than session revocations; certificate compromise requires faster containment than routine caching.

### Already-Issued Tokens

JWT access tokens can be verified offline until `exp` if APIs do not check online status. Deprovisioning a user or revoking a grant does not automatically invalidate already-issued JWTs at every resource server.

Options include:

- Short access token TTLs.
- Introspection or online status checks.
- Denylists by `jti`/session reference.
- Subject/client version.
- Event-driven cache invalidation.
- Sender-constrained tokens.
- Revoking the refresh token family to prevent issuing new tokens.

The actual revocation SLA must be clearly stated. Never claim immediate revocation if APIs only verify signatures locally.

## 15. Tenant Isolation and Cross-Domain Mapping

In SaaS or multi-organization systems, the same person may hold memberships in multiple tenants. One external identity may map to a local subject, yet permissions and data must still remain isolated.

### Principles

- A tenant is a namespace/policy boundary, not merely a client-supplied filter.
- Tokens must carry tenant context issued by a trusted issuer or determined server-side from membership.
- APIs verify that resources belong to the permitted tenant.
- Do not use email domains to automatically grant tenant permissions.
- Identity linking must specify tenant scope.
- Federation mapping does not automatically grant membership.
- An admin of tenant A must not modify identities/roles in tenant B without explicit cross-tenant permissions.
- Audit logs must record tenant and principal context.

### Example

An instructor has accounts at two universities. The IdP subject may be identical or different depending on the system, but the Learning Platform must represent separate memberships for University A and University B. Permission to view transcripts in tenant A does not automatically grant permission to view transcripts in tenant B.

## 16. Threat Model and Common Pitfalls

| Risk | How It Happens | Mitigation |
| --- | --- | --- |
| **Issuer confusion** | A token from an unexpected issuer is accepted. | Exact issuer allowlist and per-environment trust configuration. |
| **Subject collision** | Identical `sub`/email from two IdPs treated as the same user. | Namespace subjects by issuer and use verified linking. |
| **Audience confusion** | A token intended for API A is used at API B. | Audience validation at every resource server. |
| **Identity spoofing header** | Caller sends `X-User`/`X-Principal` to impersonate. | Header sanitization and authenticated proxy hops. |
| **Confused deputy** | Broadly privileged service acts on behalf of an under-privileged caller. | Actor/subject separation, delegation, and resource authorization. |
| **Tenant confusion** | Client-asserted tenant ID is trusted directly. | Server-side tenant mapping and resource ownership checks. |
| **Privilege escalation** | Role/group claims from an external issuer are mapped too broadly. | Per-issuer attribute mapping and least privilege. |
| **Stale identity cache** | User is suspended but node still uses old state. | Versioning, invalidation, TTLs, and emergency deny. |
| **Token replay/theft** | Bearer token is reused from elsewhere. | TTL, audience, revocation, and mTLS/DPoP binding when appropriate. |
| **Delegation chain abuse** | Actor forwards permissions beyond the initial scope. | Limit scope, audience, depth, and expiry. |
| **Event spoofing** | Consumer trusts unauthenticated events. | Broker ACLs, producer identity, signatures, and schema validation. |
| **Out-of-order provisioning** | Old event overwrites newer state. | Monotonic versions, idempotency, and reconciliation. |
| **Over-sharing attributes** | Identity context contains unnecessary personal data. | Data minimization, claim allowlists, and privacy policies. |
| **Federation key compromise** | IdP signing key is leaked. | Key rotation, trust suspension, token/session response, and incident runbook. |
| **Shadow identity** | Account or credential persists after deprovisioning. | Inventory, periodic reconciliation, and deprovision checks. |

## 17. Privacy and Data Minimization in Identity Propagation

Identity context can contain personal data such as email, name, groups, roles, organization, device, or authentication history. Propagating all data to every service increases risk and complicates control.

### Principles

- Propagate only claims required for downstream decisions.
- Prefer opaque subject references over email when the service does not need email.
- Use narrow audiences so tokens are not shared broadly.
- Do not place credentials, OTPs, session cookies, or private keys in events.
- Set retention policies for identity logs and events.
- Pseudonymize identifiers in analytics where appropriate.
- Restrict read access to audit logs and telemetry.
- Maintain workflows for access requests, correction, and deletion per policy.

### A Token is Not a User Profile

Access tokens should carry the context needed for authorization, not a copy of the entire user profile. If a service needs additional data, use an appropriate API with separate authorization instead of stuffing sensitive claims into the token.

## 18. Real-World Example: Learning Platform

The Learning Platform serves multiple universities and includes Portal, Enrollment, Billing, Transcript, and Notification services.

### Login and Identity Linking

1. The learner logs in via their school's IdP.
2. The Learning Portal verifies issuer, signature, audience, nonce, and expiration.
3. The Portal links the external subject to a local subject using a verified workflow.
4. Tenant membership is obtained from a trusted provisioning source.
5. The Portal creates a session and stores the appropriate authentication context.

### Course Enrollment

1. The Portal receives the learner's request and identifies the subject/tenant.
2. The Portal calls the Enrollment API with a token whose audience matches that service.
3. The Enrollment API verifies the token, actor, subject, scope, and tenant.
4. The Enrollment API checks membership and course status.
5. If Billing needs to be checked, Enrollment exchanges the token or uses its service identity according to policy.
6. The Billing API verifies permission to query fees for the exact tenant.
7. The result is returned; correlation IDs link audit logs across hops.

### Learner Leaves the School

1. The Directory/SCIM source emits a versioned deprovision event.
2. The Identity service updates membership and status per policy.
3. Sessions/refresh tokens are revoked or restricted.
4. Enrollment and Transcript receive the event; caches are invalidated.
5. Billing retains transaction records per retention policy but denies new unauthorized access.
6. Reconciliation detects any service that missed the event.
7. Audit logs record actor, source, version, and per-consumer results.

### A Service is Compromised

If the Notification Worker is compromised, its workload identity is revoked. Other services reject connections/tokens from that principal. The Notification Worker cannot use this identity to read Transcripts or perform Billing actions because authorization policies isolate permissions by service, action, and resource.

## 19. Testing Distributed Identity

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Valid issuer | Use a token from a configured issuer. | Token is verified per profile. |
| Fake issuer | Use a token signed by a key outside the trust set. | Resource server rejects it. |
| Subject collision | Use the same `sub` from two issuers. | Both identities are distinguished by issuer namespace. |
| Duplicate identity link | Link an external subject already belonging to another local account. | Rejected or requires a verified merge workflow. |
| Email changed | Change email while keeping the external subject. | Identity link is not transferred to someone else. |
| Wrong audience | Use API A's token at API B. | API B rejects it. |
| Actor/subject mismatch | Valid actor service but unauthorized subject. | Authorization denies it. |
| Confused deputy | Caller asks a broadly privileged service to read another tenant. | Tenant/resource policy denies it. |
| Header spoofing | Send fake `X-User`/`X-Principal` to gateway/backend. | Headers are stripped/overwritten; principal is not spoofed. |
| Gateway bypass | Call backend directly bypassing gateway. | Network/authentication policy blocks it if architecture requires. |
| Federation attribute abuse | IdP sends unmapped role/group. | Claim is not elevated into internal permissions. |
| Token exchange audience | Exchange token for an allowed downstream API. | New token has the exact audience and scope. |
| Token exchange escalation | Request scope exceeding subject/actor permissions. | Authorization Server denies or issues narrowed permissions. |
| Delegation chain depth | Create an actor chain exceeding limits. | Request is denied per policy. |
| Workload identity mismatch | Pod/service account outside allowlist requests token. | Broker/AS does not issue token. |
| mTLS peer identity | Connect with valid and invalid workload certificates. | Only trusted principals complete the handshake. |
| Event producer spoofing | Send event from an unauthorized producer. | Consumer rejects or quarantines the event. |
| Duplicate event | Send the same event ID multiple times. | Consumer is idempotent; side effects happen only once. |
| Out-of-order event | Send an older version after a newer version. | Newer state is not overwritten. |
| Deprovision propagation | Suspend user then call APIs across multiple nodes. | Permissions are revoked within the defined SLA. |
| Stale cache | Retain old membership cache in test. | Invalidation/version/TTL brings state to correct value within SLA. |
| IdP outage | Disconnect IdP while new requests arrive. | No new identities created without evidence; existing sessions behave per policy. |
| Revocation outage | Make introspection/status service unavailable. | Clear risk-based fail policy; checks are not silently skipped. |
| Multi-tenant access | User in tenant A accesses tenant B resources. | API denies unless separate membership/permission exists. |
| Privacy review | Inspect tokens/events/logs. | No secrets or unnecessary personal claims present. |
| Key rotation | Rotate signing keys or federation metadata. | New key accepted on time; old key retired per overlap policy. |

## 20. Distributed Identity Design Checklist

- [ ] Principal types defined: user, workload, client, tenant, and partner.
- [ ] Subjects namespaced by issuer/trust domain.
- [ ] Email or display name never used as the sole identity key.
- [ ] Trust domains, issuers, audiences, and token profiles explicitly configured.
- [ ] Identity linking requires appropriate proof and is audited.
- [ ] Subject, actor, client/workload, and issuer separated.
- [ ] Delegation has bounded audience, scope, expiry, and chain depth.
- [ ] Each resource server verifies tokens at its own trust boundary.
- [ ] Bearer tokens are not forwarded to downstream APIs with the wrong audience.
- [ ] Gateway headers are sanitized and trusted only from authenticated proxies.
- [ ] Separate workload identities per service/environment where needed.
- [ ] Event envelopes contain no credentials or tokens; producers are verified.
- [ ] Provisioning includes versioning, idempotency, retries, and reconciliation.
- [ ] Deprovisioning handles sessions, refresh tokens, memberships, API keys, and external links.
- [ ] Caches have TTLs/invalidation aligned with sensitivity.
- [ ] Revocation SLA and fail-open/fail-closed behavior are defined.
- [ ] Tenant/resource authorization is enforced server-side.
- [ ] Claims are minimized according to privacy policy.
- [ ] Audit correlation spans hops without logging secrets.
- [ ] Runbooks exist for compromised IdP, CA, signing keys, brokers, or workload identities.
- [ ] Tests cover issuer/subject collision, audience, delegation, tenant isolation, event ordering, and outages.

## 21. Self-Check

**Question 1.** What is distributed identity?

**Answer:** It is the way identity is represented, verified, linked, and propagated across multiple services, applications, trust domains, and organizations in a distributed system.

**Question 2.** Why must subjects be namespaced by issuer?

**Answer:** Because the same subject string from two IdPs can represent two different people. The issuer defines the namespace to which the subject belongs.

**Question 3.** Does federation automatically grant internal permissions to a user?

**Answer:** No. Federation establishes trust in the issuer and evidence/attributes; the resource owner must still map claims and make authorization decisions.

**Question 4.** Why should email not be used as the sole identity key?

**Answer:** Emails can change, be reused, or have aliases. Using a stable issuer + subject and verified identity linking prevents mislinking.

**Question 5.** How do subject and actor differ?

**Answer:** The subject is the entity the request or permissions represent; the actor is the principal performing the action. A service can act as an actor on behalf of a user subject.

**Question 6.** Why do tokens need an audience?

**Answer:** Audience restricts which resource servers are permitted to accept the token, preventing a token meant for one API from being used at another API.

**Question 7.** When a gateway terminates mTLS, does the backend automatically know the original client?

**Answer:** No. The backend authenticates the gateway on the internal hop. The original client should only be trusted if the gateway propagates the verified identity via an integrity-protected mechanism and the backend blocks bypasses.

**Question 8.** How do you prevent confused deputy in a broadly privileged service?

**Answer:** Keep actor/subject distinct, bind tenant/resource, limit scope/audience, and enforce authorization based on the caller rather than blindly using the service's own privileges.

**Question 9.** Why do deprovision events need versioning and reconciliation?

**Answer:** Events can be duplicated or arrive out of order, and consumers can fail or go offline. Versioning/idempotency prevents old state from overwriting new state; reconciliation finds unsynchronized services.

**Question 10.** If an issued JWT is still unexpired when a user is deprovisioned, will every API reject it immediately?

**Answer:** Not necessarily. APIs that verify signatures offline may continue accepting it until `exp`. Short TTLs, introspection, denylists, versioning, or event invalidation are needed, along with publishing the revocation SLA.

## Key Takeaways

**Distributed identity** is the identity model spanning multiple services and trust domains. Systems must distinguish user subject, workload/client actor, issuer, audience, tenant, and delegation; never treat usernames/emails or caller-sent headers as identity proof. Federation and identity linking require clear namespaces, trust configurations, and verification workflows.

Identity context must be propagated minimally, with the right audience and integrity across gateways, service meshes, and message brokers. Provisioning, deprovisioning, token revocation, and caching require versioning, retries, reconciliation, and realistic SLAs. Every resource server must still enforce authorization by action, resource, and tenant. **An identity is meaningful only when issuer, subject, actor, trust boundaries, and permissions are understood consistently everywhere it is used.**
