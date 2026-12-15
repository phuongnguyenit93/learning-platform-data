# Authentication boundary

## 1. What is an authentication boundary?

An **authentication boundary** is the boundary at which a component decides whether to accept a piece of identity evidence and establish an authenticated context for use. Before the boundary, data such as usernames, tokens, cookies, headers, or certificates are merely inputs to be checked. Only after passing checks per contract may the system use the identity along with the defined trust conditions.

For example, an API receives a request with an `Authorization` header. The presence of the header does not prove the caller is authenticated. The API or a component it trusts must verify the credential type, issuer, audience, validity, and required constraints before creating a security context.

An authentication boundary is a **logical and trust-authority boundary**, not merely a network line. It can sit at an IdP, an SSO callback, a gateway, a security filter in a service, an admin endpoint, or a message consumer. A single request may cross multiple boundaries, each checking a different kind of evidence.

What matters is identifying accurately **what has been authenticated, by whom, for which recipient, and up to what validity**. Saying "the request came internally" or "the user already logged in somewhere" does not answer these questions sufficiently.

## 2. Distinguishing from related boundaries

| Concept | Core question | Does not prove on its own |
|---|---|---|
| Network boundary | From which network zone to which zone did packets travel? | That the caller has a valid identity |
| Authentication boundary | Which identity evidence is accepted? | That the identity has permission to perform the operation |
| Authorization boundary | Is the subject allowed to perform this action on this resource? | That the initial credential was checked properly |
| Session boundary | How is login state created, continued, and terminated? | That the user recently re-authenticated for a sensitive operation |
| Administrative boundary | Who has permission to change trust, credentials, or auth methods? | That the requested change is valid merely because the account is logged in |

Authentication and authorization often sit next to each other yet require separated responsibilities. A user holding a valid API token can still be denied when modifying another tenant's resource. Conversely, checking `role=admin` from an unverified payload does not produce a trustworthy permission decision.

A protected transport does not replace all authentication either. TLS can protect the channel and authenticate the server; mTLS can authenticate the connection endpoint identity per trust configuration. That neither identifies the represented end user nor authorizes every application action.

## 3. What must a boundary contract state?

Each authentication boundary should have a clear contract between the receiving component and evidence-providing parties.

| Contract element | Example questions to answer |
|---|---|
| Recipient | Is this a login callback, resource API, or admin endpoint? |
| Evidence type | Session cookie, access token, assertion, certificate, or workload credential? |
| Trust source | Which issuer, IdP, CA, session store, or proxy is configured as trusted? |
| Usage scope | For which client, API, tenant, or environment is the credential intended? |
| Mandatory checks | Integrity, lifetime, transaction bindings, status, and protocol conditions |
| Output context | Subject, namespace, actor, authentication method/freshness, and relevant scope |
| Failure behavior | Deny or require additional auth; distinguish missing credential from dependency error |
| Lifecycle | Creation, replacement, expiration, revocation, logout, and handling old credentials |
| Owner | Which team administers configuration, operations, and incident response? |

Do not select a trust source solely from self-declared request data. For example, reading an unverified `iss` can serve to route to an **already-permitted** configuration, but must not turn any submitted issuer or key URL into a new trust source.

Handling multiple simultaneous credentials must also be specified. If a request carries both a cookie and a bearer token, do not let the system silently pick the higher-privileged identity or merge attributes from two identities. Selection or rejection behavior must be explicit per endpoint.

## 4. From untrusted input to security context

A conceptual processing path:

```text
Untrusted request
  → determine endpoint contract and allowed credential types
  → parse input in supported format
  → verify credential against configured trust sources
  → check scope, validity, and required constraints
  → create security context with clear semantics
  → check permissions on actual action/resource
  → enforce and record required evidence
```

### 4.1. Parsing does not mean verifying

Decoding a JWT to read JSON only shows the payload can be parsed. It does not prove the signature is valid, the token was issued for this API, or it is still allowed for use. Likewise, reading a SAML assertion or a session ID does not mean its content has been accepted.

Security components must verify according to the actual credential type and protocol. Do not write a single generic checker relying only on `sub` and `exp` and reuse it across all ID tokens, access tokens, and assertions.

### 4.2. Identity needs a namespace

A subject string only has meaning within the namespace of the issuing source or corresponding management system. The same `sub` from two different issuers does not by default indicate the same person.

When linking accounts, rely on trusted sources and controlled mapping. Email or display name is usually insufficient evidence to merge two accounts. A mapping error at an authentication boundary can give a user someone else's account or history.

### 4.3. Security context is not a copy of the entire credential

Post-authentication context should hold verified information needed for processing: subject reference, issuer, principal type, verified tenant scope when applicable, supported freshness/assurance info, and delegation relationships if any.

There is no need to store raw tokens, passwords, or full profiles in every context object. Even a signed claim is only trustworthy within the scope of meaning the issuer is authorized to assert; for example, a partner IdP does not inherently have authority to grant internal admin roles.

Security context must be bound to the exact request or task. Do not use global variables, uncleaned thread-local state, or URL-only caches that cause a previous request's identity to be reused on a later request.

## 5. Login boundary and session usage boundary

### 5.1. Initial authentication

In the login flow, the system checks evidence provided by the user or orchestrates authentication with the IdP. This may involve multiple steps and MFA as required. Only when the flow reaches a valid result is an authenticated session state created.

Do not create a full-privilege session after verifying only one step if the flow still requires another factor. Intermediate states such as "correct password entered, awaiting MFA" must be distinct from completed login and must not access protected endpoints as a full session.

### 5.2. Session verification on subsequent requests

On subsequent requests, the application typically checks a session credential rather than asking for the password again. The boundary now accepts evidence of an established session, subject to expiration, revocation, and session bindings.

Session cookies remain client-supplied input. If using a session store, determine whether the session exists, is still valid, and which account state it is tied to. If using self-contained session tokens, understand the verification mechanism and revocation limits of that design.

Creating or upgrading a session must address session fixation risks per framework design. Cookie protection attributes and CSRF defenses for applicable operations are also part of the session protection path; they cannot be replaced by saying "the cookie was created after login."

### 5.3. Fresher authentication for sensitive operations

A valid session from several hours ago may suffice for reading ordinary pages yet not suffice for adding an MFA method, changing recovery addresses, or creating privileged credentials. Sensitive endpoints may require re-authentication or step-up per policy.

Check freshness and assurance level from verified data or trusted server state. Do not trust an `mfa=true` field sent by the client. Having two registered methods does not mean both were just used in the current transaction.

An authentication boundary does not necessarily require users to re-enter credentials at every service hop. It requires each recipient to hold evidence suited to its trust level and action; SSO UX can be preserved while those constraints remain satisfied.

## 6. Federation boundary: from IdP to application

With SSO, two distinct things occur:

1. The IdP authenticates the user according to its policy.
2. The application verifies the result provided by the IdP and decides whether to create a local session.

Successful MFA at the IdP does not automatically make any callback valid at the application. The RP/SP must check trust, audience, integrity, lifetime, and correlation bindings per supported flow.

```text
User ── login evidence ──> IdP
                            │
                protocol-compliant result
                            │
                            v
                 Boundary at RP/SP
                            │
          verify + map + establish session
```

With OIDC, distinguish the roles of ID tokens, access tokens, and transaction-binding mechanisms like `state`, `nonce`, and PKCE according to the actual flow and library. Do not treat these mechanisms as one generic field that can be arbitrarily swapped; nor use an application's ID token as evidence to access every API.

With SAML, assertion verification must follow the supported profile/flow, including trust conditions and relevant bindings. Do not accept an assertion merely because it contains a username or was posted to a known callback URL.

Failures in correlation, signature, or audience checks must block creating a security context. Do not fall back to mapping accounts by email when protocol verification fails.

## 7. Boundary between gateway and service

### 7.1. Gateway authenticates, service accepts internal assertion

A common pattern is a gateway verifying external credentials and forwarding identity context to services. Services still need to know why they can trust that information.

Typical design conditions required:

- Only permitted proxies/gateways can inject identity assertions onto the corresponding path.
- Channels or messages between gateway and service are protected so the service verifies origin and integrity per design.
- External identity data is not preserved as a trusted internal assertion.
- Services have no accessible bypass paths skipping the verification mechanism.
- Assertions have clear audience, lifetime, and semantics if the architecture uses a custom assertion format.

Simply renaming a header to `X-Authenticated-User` is insufficient. Clients can send the same header name if the system fails to strip or handle it properly at the boundary. A service exposed directly accepting that header can still be spoofed even when the main gateway path is secure.

### 7.2. Service verifies credentials itself

Another option is the gateway performing initial checks while services still independently verify tokens intended for them. This can reduce dependence on passing principals via headers, yet requires consistent trust configuration, audience handling, and lifecycle management.

Do not assume a token valid at the gateway is valid for every service. Credentials must fit the recipient and intended usage. Each service must also check resource permissions, tenants, and business conditions once a valid identity exists.

### 7.3. Network boundaries do not replace contracts

Network policies help restrict bypass paths, yet misconfiguration or a compromised internal service remains a scenario to consider. Define both who may connect and who may assert identity, rather than using either alone as proof for the entire chain.

If using a proxy to supply client certificate details or source addresses, forwarded headers also need trust rules. An IP address forwarded in a header is neither a user identity nor strong authentication evidence.

## 8. Service-to-service boundaries and delegation relationships

### 8.1. Workload identity differs from user identity

A service can prove it is `report-service` using a workload credential. That tells which workload the caller is per trusted source, not automatically which user requested the report or whether the workload is authorized to represent that user.

If an action runs in a user context, the design must represent both subject and actor, plus delegation scope if any. Do not allow callers to send an arbitrary `userId` in the body and treat it as an authenticated subject.

```text
User → service A → service B

At B, distinguish:
  actor: workload A
  subject: represented user, if valid evidence exists
  permissions: operations B is permitted to execute in that relationship
```

If this is a system background job, there may be no end user. Then an appropriate workload permission model is needed, rather than arbitrarily assigning a personal admin account as the subject for every task.

### 8.2. Do not transfer trust beyond scope

Service A being permitted to read profiles does not automatically authorize it to mint an assertion claiming a user is an administrator for service B to accept. The ability to issue or represent identity must be explicitly granted and bounded by recipient, action, and context.

Token mechanisms for downstream calls or workload credentials must follow supported contracts. Do not forward a token bearing A's audience to B just because B also understands JWT, and do not issue one omnipotent shared secret to all services to simplify authentication.

### 8.3. Workload authentication also has a lifecycle

Workload keys, certificates, and tokens have issuers, lifetimes, and revocation/rotation mechanisms. Accepting any certificate signed by a CA without checking specific identity and appropriate policy can expand trust beyond intended bounds.

When credentials expire or verification sources fail, do not fall back to a higher-privileged default identity. Failure behavior must be designed clearly just as for human users.

## 9. Asynchronous boundaries and long-lived connections

### 9.1. Messages and background jobs

A broker authenticating a producer does not automatically prove every `subject`, `role`, or `tenant` field inside the message is accurate. Consumers need to know which context the producer is permitted to assert, and how message integrity, recipient scope, and processing lifecycle are protected.

For queued jobs, a long gap may exist between request creation and execution. Determine when permissions are checked, whether re-checks are required before effects occur, and what happens if the user was disabled or lost permissions while waiting.

Do not embed refresh tokens or personal credentials inside messages so consumers can act long-term. Pass job references and protected minimal context, then use workload identity and appropriate delegation mechanisms at processing time.

### 9.2. WebSockets and streams

Authenticating upon opening a connection does not automatically guarantee an indefinitely long connection continues to meet access conditions. Designs must consider credential expiration, session status, revocation, and permissions per message type or subscribed resource.

If updating credentials over the connection is supported, that update is also an authentication boundary to verify. Do not let clients switch subjects via an arbitrary message after the connection has been accepted.

## 10. Paths that can alter identity

### 10.1. Recovery and authenticator enrollment

Endpoints for resetting passwords, adding passkeys, changing MFA, or modifying recovery details can decide who controls the account afterward. They require appropriate verification and anti-abuse controls, and must not be treated as low-sensitivity profile features.

A weak recovery flow can bypass the strength of primary authentication. Limit recovery evidence lifetimes, bind them to the right target, and prevent reuse per design. Do not log recovery material or confirmation tokens.

### 10.2. Account linking and new federation

Adding an IdP or linking accounts alters which sources can be used to sign in. This requires proof of control and risk-appropriate linking rules, rather than auto-merging merely because emails match.

Switching tenants, switching accounts, or elevating privileges must not happen by modifying a client-controlled field in the security context. If a user selects a tenant, the server must verify that choice against membership/permissions; selection is input, not evidence.

### 10.3. Trust administration

Changing trusted issuers, client registrations, CAs, or verification keys alters the authentication boundary. Permissions to make changes must be protected, controlled, and audited because they can cause a new source to be accepted for many accounts.

Key rotation must address trust lifecycles, caches, and revoked material. Do not fetch or trust keys from an arbitrary address in an unverified credential just to make verification "succeed."

## 11. Errors, observability, and data protection

### 11.1. Without valid evidence, do not create a privileged identity

Missing credentials, invalid credentials, insufficient freshness, and dependency failures are distinct scenarios. Systems must differentiate them for proper handling, and must never treat verification failure as success or assign a higher-privileged default principal.

For HTTP APIs, responses typically distinguish unauthenticated/rejected credentials from authenticated but unauthorized. However, exact status codes depend on protocol and resource-hiding policies; infrastructure errors should not be logged internally as "user entered wrong password" either. Maintaining accurate semantics in operational data is key.

Messages to clients should suffice for safe handling without disclosing secrets, sensitive trust details, or account existence unnecessarily. Support teams can use reference codes to look up authorized event logs.

### 11.2. Record which boundary produced the outcome

An illustrative event:

```json
{
  "event_type": "authentication_boundary_result",
  "service": "course-api",
  "boundary": "api_bearer_validation",
  "credential_type": "access_token",
  "trust_profile": "corporate-production",
  "result": "rejected",
  "reason_class": "audience_mismatch",
  "request_ref": "request-example-71",
  "timestamp": "2026-01-15T08:30:00Z"
}
```

Events do not need raw tokens, authorization codes, cookies, passwords, or MFA secrets. If information is read from a rejected credential for diagnostics, mark it clearly as unverified data, sanitize and bound it before logging; never use it as a trusted identifier in audits.

Metrics should use bounded labels such as service, boundary type, and outcome. User ID, email, request ID, or tokens are unsuitable as aggregation labels. Monitor successes, rejections, and dependency errors together to spot incidents or bypass paths.

## 12. Illustrative scenario: identity header crossing a boundary

A learning portal has a gateway that verifies tokens and sends `X-Authenticated-User` to the course service. Initially, the service simply read the header to build a principal. The primary path worked, yet an internal endpoint could still be called directly by a workload not authorized to assert user identities.

The flaw lay at the boundary between gateway and service: the service did not verify the assertion origin or bypass paths. The fact that the gateway authenticated users on some requests did not protect requests bypassing that mechanism.

The design was clarified: the service only accepts contracted assertions from permitted sources over protected paths, or verifies credentials meant for it directly. The gateway strips forged external identity data and prevents client-sent headers from becoming internal assertions. Internal paths and jobs also receive corresponding authentication mechanisms.

After establishing a trusted principal, the service still checks tenant and course permissions. A valid caller cannot swap the subject via a `userId` in the body, nor use another application's role to escalate privileges.

Tests must verify both sides: valid requests succeed; forged headers, wrong-audience credentials, unauthorized callers, and cross-tenant resources are handled properly. Testing only "login succeeded" will not uncover this boundary flaw.

## 13. Questions to answer during design

| Question | Significance |
|---|---|
| Which inputs remain externally controlled? | Prevents self-declared data from being elevated to verified identity |
| Which components are permitted to verify or assert identity? | Defines authoritative parties and trust scope |
| Is the credential intended for this recipient? | Avoids misusing tokens, environments, or audiences |
| Where are subject, actor, and tenant determined? | Prevents mixing identities, arbitrary delegation, and cross-tenant access |
| Do any access paths bypass the boundary? | Covers internal endpoints, batches, messages, and alternate data paths |
| When is re-authentication or step-up required? | Satisfies freshness and assurance for sensitive operations |
| How are expired or revoked sessions/credentials handled? | Preserves authentication meaning across the lifecycle |
| What happens when verification sources are unavailable? | Avoids turning dependency failures into permitted access |
| What data enters context, logs, and downstream calls? | Reduces leakage of credentials and identity attributes |

A clear authentication boundary lets the system know precisely when an identity assertion is accepted and its trust scope. From there, sessions, delegation, and access controls can rest on verified context rather than assumptions about networks, headers, or having signed in elsewhere.
