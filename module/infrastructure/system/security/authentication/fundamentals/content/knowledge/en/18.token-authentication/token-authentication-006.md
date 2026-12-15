# Token Scope: Designing and Enforcing Least-Privilege Access

> **Chapter:** Token authentication  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson explains scopes in access tokens, how to constrain permissions per API and resource, how to distinguish scope from role/audience, and how to validate token permissions safely at the resource server.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what scope is and where scopes are requested/granted/issued/used in OAuth 2.0.
2. Distinguish scope from authentication, role, permission, audience, resource indicator, and client identity.
3. Design action- and resource-based scopes following the principle of least privilege.
4. Understand the relationship between user consent, client permissions, delegated access, and service-to-service access.
5. Properly verify scopes in JWT or opaque access tokens while also validating audience and token status.
6. Design downscoping, token exchange, token lifetimes, revocation, and policies when scopes change.
7. Implement scope checks in Java/Spring and build a test matrix to prevent privilege escalation.

## 2. What is Token Scope?

In OAuth 2.0, **scope** is how a client expresses the access boundaries it wants granted for an access token. The authorization server decides the actual scopes granted based on the client, resource owner, policies, consent, and other conditions.

For example, a calendar app wants to read a user's events:

~~~text
Client requests:
scope = calendar.events.read

Authorization server evaluates:
- Is the client allowed to request this scope?
- Does the user consent or does organizational policy permit it?
- Does the scope match the resource/audience?
- Are there additional limits by tenant, account, or time?

Access token issued:
scope = calendar.events.read
~~~

The resource server receives the access token and checks whether the scope suffices for the current endpoint/action. If the token only has `calendar.events.read`, the API must not permit creating, modifying, or deleting events.

**Scope is not a password, not an identity, and does not itself prove the user authenticated with MFA.** Scope expresses the delegated authorization boundaries carried by the token under the authorization server's model.

## 3. Scope Answers "What Can Be Done?", Not "Who?" or "Where?"

Related concepts must be kept separate:

| Concept | Question | Example |
|---|---|---|
| **Subject** | Who is the principal represented by the token? | `sub = user-104` |
| **Client** | Which application requested the token? | `client_id = calendar-web` |
| **Scope** | Which action boundaries were granted to the token? | `calendar.events.read` |
| **Audience** | Which resource server was the token issued for? | `aud = calendar-api` |
| **Role** | What role does the principal hold in the organization/tenant? | `EDITOR`, `BILLING_ADMIN` |
| **Permission** | Which action is the principal allowed on which resource? | `invoice:read` on `INV-42` |
| **Authentication assurance** | At what level/method was the identity authenticated? | MFA/passkey per policy |
| **Resource indicator** | Which resource does the client want the token targeted to? | URI identifying the API or resource |

A token with scope `invoices.read` but audience `profile-api` must not be accepted at `billing-api`. Likewise, a token with the right audience and scope `invoices.read` does not automatically allow reading every invoice; authorization may still need to verify tenant, ownership, status, and relationship to the object.

Scope is typically one part of an authorization decision, not the entire policy. The API must interpret scopes according to the contract between client, authorization server, and resource server.

## 4. Scope Lifecycle in OAuth 2.0

Scopes appear across multiple steps:

1. **Client registration:** authorization server defines which scopes a client is allowed to request.
2. **Authorization request:** client requests one or more scopes for the transaction.
3. **Authorization/consent:** authorization server evaluates policy, user consent, and organizational constraints.
4. **Token issuance:** authorization server issues an access token containing the approved scope set.
5. **Resource access:** client sends the access token to the resource server.
6. **Token validation:** resource server verifies the token, audience/resource, expiration, status, and scope.
7. **Authorization:** API evaluates scope alongside principal, action, resource, tenant, and policy.
8. **Change/revocation:** permissions may change; tokens may expire, be revoked, or require re-issuance with updated scopes.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Resource owner
    participant Client as OAuth client
    participant AS as Authorization server
    participant API as Resource server

    Client->>AS: Authorization request + requested scope
    AS->>AS: Check client, resource, policy and consent
    AS-->>User: Consent / authorization step if required
    User-->>AS: Approve or deny
    AS-->>Client: Authorization code
    Client->>AS: Exchange code (PKCE/client authentication as applicable)
    AS-->>Client: Access token with granted scope
    Client->>API: Request + access token
    API->>API: Validate token, audience, expiry and scope
    API->>API: Check object/tenant authorization
    API-->>Client: Allowed response or access denied
~~~

Just because a client requests a scope does not mean the authorization server must grant all of it. Nor should the resource server trust scopes sent separately in the request body/headers alongside the token.

## 5. How Scopes Are Represented

OAuth 2.0 core defines the `scope` parameter as a list of ASCII space-delimited scope strings. The exact meaning of each string is agreed upon by the authorization server and resource server.

Example in an authorization request:

~~~http
GET /authorize?
  response_type=code&
  client_id=calendar-web&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&
  scope=openid%20profile%20calendar.events.read&
  state=opaque-state
~~~

Example JWT access token with a `scope` claim:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-104",
  "aud": "calendar-api",
  "scope": "calendar.events.read calendar.settings.read",
  "exp": 2000000000
}
~~~

In JWT access token profiles, scopes can be represented per profile conventions; some authorization servers use a string `scope` claim, while some internal systems may use another format. The resource server must follow the exact token contract rather than guessing the structure.

### Scopes Are Not Arbitrary URLs or Endpoint Names

Scopes should form a stable, documented permission vocabulary. Avoid generating scopes for every dynamic URL/ID such as `GET:/invoices/INV-42` or `read:user-104`. Specific object conditions should be checked in the authorization layer or expressed through appropriate resource-specific authorization mechanisms.

## 6. Designing Scopes with Least Privilege

A good design grants the exact actions a client needs, for the right API and required duration.

Example for an invoice management API:

| Scope | Illustrative boundary |
|---|---|
| `invoices.read` | Read invoices permitted by policy |
| `invoices.create` | Create invoices per business rules |
| `invoices.update` | Update permitted fields |
| `invoices.submit` | Submit invoices into the approval workflow |
| `invoices.approve` | Perform approval actions if the principal has sufficient authority |
| `invoices.export` | Export invoice data; may require additional assurance and policy |

Avoid creating a single `invoices.full_access` scope for all applications when they only need read or create access. Overly broad scopes increase blast radius when a token is stolen or a client is compromised.

### Separating Read and Write Permissions

Distinguishing read/write ensures clients receive only necessary permissions:

- A dashboard app only needs `invoices.read`.
- An invoice-creation worker may only need `invoices.create`.
- An approval app needs `invoices.approve`, while still checking whether the approver is permitted for the specific invoice.
- A support tool may need limited read access and should not have delete or modify rights.

Name scopes clearly, with versioning and ownership. When semantics change, never silently reuse an old scope name with broader privileges.

## 7. Scopes Bounded by Resource/Audience

Scope answers the action boundary, while audience/resource specifies where the token may be used. These two dimensions complement each other.

~~~text
Access token:
  subject = user-104
  audience = billing-api
  scope = invoices.read

Meaning:
  Token is intended for billing-api.
  Carries invoice-reading scope per policy.
  Must not be used at identity-api or admin-api.
~~~

If multiple APIs share one authorization server, avoid creating an overly broad token audience for all services when per-resource tokens can be issued. A token intended for API A must not be accepted by API B simply because the same issuer's signature is valid.

### Resource Indicators

OAuth Resource Indicators (RFC 8707) allow clients to explicitly indicate the resource they want the access token targeted toward. The authorization server can use this information to mint a resource-appropriate token rather than relying solely on generic scopes.

Resource indicators do not replace audience validation. The resource server must still verify that the token is actually intended for it per the agreed profile/issuer.

## 8. Scope, Role, and Permission in Multi-Tenant Systems

Scope generally expresses what a client/token is permitted to exercise; role is an attribute or relationship of a principal within an organization; permission is the concrete decision for an action/resource.

Example:

~~~text
Access token:
  sub = user-104
  aud = billing-api
  scope = invoices.read

Application state:
  account = A-104
  tenant = T1
  role = VIEWER

Request:
  GET /tenants/T1/invoices/INV-42

Authorization:
  1. Token is valid and audience matches.
  2. Scope invoices.read is present.
  3. Principal is a member of tenant T1.
  4. Role/policy allows reading INV-42.
  5. Resource is not restricted by business state.
~~~

If the scope matches yet the user does not belong to the tenant, the API still denies access. If the user has role `ADMIN` yet the token lacks the required scope or is meant for another API, the API must not escalate permissions either.

Do not stuff the entire object permission matrix into scopes. Overly granular, rapidly changing scopes bloat tokens, complicate consent management, and cause errors when permission data changes.

## 9. Scope in Delegated Access and Service-to-Service

### 9.1. Delegated access — client acting on behalf of a user

In the authorization code flow, a client can receive an access token with scopes granted per the resource owner's consent/policy. The resource server must understand whom the token represents, which client holds it, and the scope of delegation.

Example:

~~~text
User: An
Client: report-portal
Resource: document-api
Granted scope: documents.read

Meaning:
report-portal can request to read documents on An's behalf,
but the API still checks whether An has permission on the specific document.
~~~

### 9.2. Client credentials — service calling an API itself

In the Client Credentials Grant, the client represents itself with no end-user resource owner involved in that grant. Granted scopes belong to the client/service per authorization server policy.

Example:

~~~text
Client: nightly-report-worker
Audience: reporting-api
Scope: reports.generate
Subject/client identity: service principal
~~~

Never record a service token as if it proves a specific human user logged in. If a service must act on behalf of a user, use an appropriate delegation/token exchange mechanism and explicitly preserve both the actor service and the represented subject.

## 10. User Consent Is Not Always the Only Grant Source

The authorization server can determine scopes based on:

- The list of scopes registered for the client.
- User consent or previously granted consent.
- Organizational/admin consent policies.
- User groups, tenants, account types, and status.
- Resource/audience and token purpose.
- Session assurance, authentication timestamp, and risk.
- Time-based, quota, or business-condition constraints.

A client requesting `admin.users.write` does not mean a user has authority to grant that scope. The authorization server must validate client registration and policy. For enterprise accounts, an administrator may grant or revoke tenant-wide consent; regular users cannot override this policy.

### Requested Scope vs. Granted Scope

Always distinguish:

- **Requested scope:** what the client asks to be granted.
- **Granted scope:** what the authorization server actually issues.
- **Effective permission:** what the resource server decides for a specific request after evaluating scope, principal, resource, and policy.

Clients should never assume every requested scope was granted. After receiving a token, the client must properly handle reduced or denied permissions.

## 11. Scopes in JWT and Opaque Access Tokens

### 11.1. JWT access tokens

A JWT can carry scopes in a claim. The resource server typically verifies:

1. Signature under trusted algorithms and keys from the issuer.
2. Issuer matches the configured authorization server.
3. Audience/resource matches the API handling the request.
4. `exp`, `nbf`, and related time bounds.
5. Token type/profile and required claims.
6. Presence and proper semantics of the scope for the endpoint.
7. Account/token status if the system has additional status checks.

Never merely Base64-decode the payload and trust the scope. A parseable JWT does not mean the signature is valid.

### 11.2. Opaque access tokens

An opaque token is a string without directly readable claims in the way JWTs are used. The resource server can validate it via an introspection endpoint or server-side lookup mechanism.

Introspection results can indicate whether the token is active, along with scope, client, subject, audience, or expiration depending on profile. The resource server must authenticate to the introspection endpoint, protect cached/returned results, and trust only the configured authorization server.

### 11.3. Never Guess Token Types

ID tokens, access tokens, refresh tokens, and API keys serve different purposes. A resource server must not accept any valid JWT as an access token. It must verify the exact token type, issuer, audience, and profile.

## 12. Token Scope Does Not Replace Object-Level Checks

A scope like `documents.read` usually only permits the read action category within an API. It does not automatically state that the user may read every document.

For example, the API receives:

~~~http
GET /api/tenants/T1/documents/DOC-42
Authorization: Bearer <access-token>
~~~

The resource server must verify:

- Is the token valid, targeting the right audience, and unexpired?
- Does the token have scope `documents.read`?
- Which account does the verified subject map to?
- Does that account hold membership in tenant `T1`?
- Does `DOC-42` belong to tenant `T1` and is it shared with this account?
- Are there any data-masking policies, legal holds, or lock states?

This prevents **Broken Object Level Authorization (BOLA/IDOR)**. If an API checks only scope without object-level authorization, a token with read scope becomes a master key to read data across all tenants.

## 13. Downscoping: Issuing Narrower Tokens

**Downscoping** means reducing the permission scope of a new token relative to the original permissions. For example, a backend holds a document read/write token, while a subtask only needs to read metadata; the backend can request a new token carrying only `documents.metadata.read` if supported by the authorization server.

~~~text
Original token:
  aud = document-api
  scope = documents.read documents.write documents.delete

Downscoped token:
  aud = document-api
  scope = documents.metadata.read

Effect:
  Limits impact if the token used for the secondary task leaks.
~~~

Downscoping must be controlled by the authorization server. A client cannot edit a scope out of a token string itself and claim the new token has lower privileges; signed tokens or server-managed state must be re-issued through the proper flow.

### Token Exchange and Delegation

OAuth Token Exchange (RFC 8693) can support exchanging an input token for a new token with appropriate subject/actor, audience, and scope per policy. The resource server must understand who the actor is, who the represented subject is, and which resource the new token targets.

Token exchange is not automatically secure merely by using the RFC; client authentication, restrictions on exchangeable tokens, confused deputy prevention, and clear delegation logging are required.

## 14. Scope Changes, Token Lifetime, and Revocation

Scopes recorded in an access token typically reflect the decision at issuance time. If user permissions are revoked afterward, a self-contained token may remain accepted until expiration unless the resource server has a mechanism to check fresh state.

Management approaches:

- **Short-lived access tokens:** shrink the window during which old tokens remain valid.
- **Refresh token rotation/revocation:** control ability to mint new tokens; protect refresh tokens strictly.
- **Introspection:** resource server queries token status on demand or uses short-lived caches.
- **Revocation endpoint:** client or admin system requests token revocation per RFC 7009; effectiveness at resource servers depends on architecture and state synchronization.
- **Event-driven revocation:** publish revocation/account-disable events to services; handle dropped events and resynchronization.
- **Policy re-evaluation:** check object/tenant permissions on every request or via short-lived cache.

Avoid setting overly long token lifetimes merely to reduce refresh calls. Conversely, overly short tokens can increase load and degrade UX; choose lifetimes based on risk, revocation capability, and client type.

## 15. Scope Naming and Change Governance

A scope set needs a consistent, readable, testable vocabulary with clear ownership.

Naming example:

~~~text
resource.action

invoices.read
invoices.create
invoices.update
invoices.approve
users.profile.read
users.profile.update
reports.generate
~~~

This is a design convention, not mandatory OAuth syntax. Some systems use URI scopes or custom namespaces; what matters is that semantics are published and consistent.

Governance rules:

- Each scope has a description, owner, resource server, and mapped endpoints/actions.
- Never reuse an old scope name with broader permissions without an explicit migration.
- Separate user-delegated scopes from machine/service scopes when policies differ.
- Maintain versioning or a deprecation strategy when semantics change.
- Never grant overly broad default scopes just to keep legacy clients working.
- Monitor rarely used scopes, unowned scopes, or scopes no longer used by any endpoint.
- Document consent screens in user-understandable language rather than showing only technical strings.

## 16. Java/Spring: Enforcing Scopes at the Resource Server

Spring Security OAuth2 Resource Server can verify JWTs and map scopes to authorities using the default `SCOPE_` prefix. Example:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("SCOPE_invoices.read")
            .requestMatchers(HttpMethod.POST, "/api/invoices/**")
                .hasAuthority("SCOPE_invoices.create")
            .requestMatchers(HttpMethod.PATCH, "/api/invoices/**")
                .hasAuthority("SCOPE_invoices.update")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}
~~~

The configuration above is an example; the application must still configure issuer/JWK and validate the API's audience. Enabling only a JWT decoder without validating the proper audience can cause the API to accept tokens issued for another resource.

A controller/service should still enforce object-level permissions:

~~~java
@PreAuthorize("hasAuthority('SCOPE_invoices.read')")
InvoiceView readInvoice(UUID invoiceId, UUID tenantId) {
    Account account = currentPrincipal.requireAccount();
    Tenant tenant = tenants.requireMembership(account.id(), tenantId);
    Invoice invoice = invoices.findByIdAndTenant(invoiceId, tenant.id())
        .orElseThrow(ResourceNotFoundException::new);

    if (!policy.canReadInvoice(account, tenant, invoice)) {
        throw new AccessDeniedException("Access denied");
    }
    return InvoiceView.from(invoice);
}
~~~

Components like `currentPrincipal`, repositories, and `policy` are illustrative application-defined abstractions. Never take scopes from client-supplied query parameters/bodies/headers. Scopes must come from verified access tokens or trusted introspection results.

### Audience Validation

Depending on the Spring Security version, add a validator to verify the `aud` claim alongside issuer/time validation. Conceptual example:

~~~java
OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
    jwt.getAudience().contains("billing-api")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Invalid audience", null)
        );
~~~

This validator must be combined with existing decoders/validators, not replace issuer, timestamp, and signature validation. Exact configuration depends on the framework version and authorization server token profile.

## 17. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Treating scope as role | Client/token privileges confused with user business role | Separate scope, role, and object permissions |
| Checking only scope, ignoring audience | Tokens meant for another API may be accepted | Verify audience/resource per API |
| Granting full access to every client | Leaked tokens cause massive impact | Split scopes by action and follow least privilege |
| Assuming requested scope equals granted scope | Client assumes ungranted permissions | Read granted scopes from token/response per profile |
| Trusting scopes in body/headers | Caller self-asserts permissions | Use claims only from verified tokens/introspection |
| Skipping tenant/object checks | BOLA/IDOR despite valid scope | Verify principal, tenant, ownership, and policy |
| Using access tokens as ID tokens or vice versa | Confuses purpose and target resource | Verify token type, issuer, audience, and profile |
| Overly long token lifetimes | Revoked permissions remain usable | Short lifetimes, introspection/revocation, and policy refresh |
| Downscoping by editing JWT payload | Invalid signature or spoofed semantics | Request a new token from the authorization server |
| Using client credentials while logging user consent | Misattributed actor and permissions | Separate service principals from user delegation |
| Changing scope semantics without versioning/deprecation | Legacy clients unexpectedly receive broader privileges | Govern scopes and perform controlled migrations |

## 18. Token Scope Test Matrix

| Test | Expected outcome |
|---|---|
| Valid token with `invoices.read` calling GET with right audience | Passes scope check; proceeds to object/tenant check |
| Token with only `invoices.read` calling POST to create invoice | Reject |
| Token with right scope but audience of another API | Reject |
| Expired token or invalid signature | Reject |
| Client requests broad scope but server grants narrow scope | Client has permissions only for granted scopes |
| Caller sends `scope=admin` in body/header | Does not alter token permissions |
| User has `ADMIN` role but token lacks required scope | Reject per token policy |
| Token has read scope but user does not belong to tenant | Reject |
| User has read scope and tenant membership but lacks object permission | Reject |
| Client credentials token calling delegated-user-only endpoint | Reject or apply separate service policy |
| Downscoped token calling write endpoint | Reject |
| Scope revoked while old access token still alive | Behavior matches designed revocation/lifetime strategy |
| Introspection endpoint unreachable | Fallback per policy; do not assume token active |
| Token exchange requests disallowed audience/scope | Authorization server rejects |
| Deprecated scope | New clients not granted it; legacy clients handled per deprecation plan |
| Scope claim malformed relative to profile | Fail safely; do not loosely parse arbitrarily |

Beyond status codes, verify that actual data is neither returned nor modified without authorization. Test both JWT and opaque tokens if the system supports both formats.

## 19. Analysis Scenarios

### Scenario A: Read-only dashboard granted full access

A dashboard only displays invoices, yet the authorization server grants `invoices.full_access` for simpler client configuration. If the token leaks, an attacker can modify or delete invoices.

**Analysis:** scope exceeds need. Create a dedicated read scope, issue least-privilege tokens, and restrict modify/delete rights to separate clients/workflows with explicit justification.

### Scenario B: Right scope but wrong audience

An access token with `invoices.read` was issued for `reporting-api`. `billing-api` checks only signature and scope, so it accepts the token.

**Analysis:** missing audience validation. `billing-api` must reject tokens not intended for it, even if issuer and signature are valid.

### Scenario C: User reading another tenant's data

An's token has `documents.read` and the right audience. An alters the tenant ID and document ID in the URL to retrieve Binh's document.

**Analysis:** scope only grants the action type, not object-level rights. The API must verify membership, tenant, ownership/sharing, and policy for the specific document.

### Scenario D: Permission revoked before JWT expires

An admin removes a user's scope/role, but an older self-contained JWT remains valid for 30 minutes.

**Analysis:** claims inside a token are a snapshot at issuance time. The system must decide whether to accept a short validity window or add introspection, denylist/event revocation, or server-side policy checks.

### Scenario E: Worker calling on behalf of a user

A worker uses client credentials with scope `documents.read` to read documents. Audit logs record the request as if An had logged in and initiated it.

**Analysis:** wrong actor attribution. The token represents a service principal; if the task requires An's permissions, use proper delegation/token exchange per profile, and log both the service actor and user subject.

## 20. Design and Operations Process

Before issuing or modifying scopes, determine:

1. Which resource server does the scope belong to and which actions does it protect?
2. Which clients may request this scope; how do public/confidential and delegated/service cases differ?
3. What consent, admin policy, tenant, and assurance does the authorization server evaluate to grant it?
4. How does the client handle requested scope vs. granted scope?
5. How is the token bound to audience/resource?
6. How does the resource server verify issuer, signature, token type, expiration, audience, and scope?
7. Are additional checks required for object, tenant, owner, or business state?
8. How are token lifetime, refresh, introspection, revocation, and downscoping designed?
9. Do scope changes/deprecations have an owner, versioning, migration, and audit trail?
10. Are there tests for scope escalation, audience confusion, token replay, and cross-tenant access?
11. Do logs avoid recording tokens/secrets; can client, subject, scope, and resource be traced safely?
12. When a client or user loses access, what is the maximum time before resource servers stop accepting old tokens?

## 21. Key Takeaways

- **Scope expresses the authorization boundaries of an access token**, not identity, role, or proof of MFA.
- **Requested scope differs from granted scope.** The authorization server decides actual permissions based on client, user consent, and policy.
- **Scope and audience/resource must be validated together.** Tokens intended for another API must not be accepted merely for having matching scope names.
- **Least privilege:** separate read/write/admin rights, issue only what is needed, and constrain time and resources.
- **Scope does not replace object authorization.** APIs must still verify principal, tenant, ownership, and per-resource permissions.
- **Distinguish delegated user tokens from client credentials/service tokens.** Audits and policies must accurately identify both actor and subject.
- **Token scopes can become stale after permission changes.** Design lifetimes, introspection, revocation, and policy refreshes accordingly.
- **Downscoping must involve the authorization server issuing a new token**, not editing claims in an existing token.

Scopes are useful when they form a clear permission contract between client, authorization server, and resource server. Combining narrow scopes, exact audiences, thorough token verification, and object-level authorization limits the impact of leaked tokens or compromised clients while keeping integrations manageable.
