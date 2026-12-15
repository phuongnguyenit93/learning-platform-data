# Accessing Applications — Using Authentication Context to Control Access

## 1. What Is Accessing Applications in Authentication Context?

In the **Authentication context** lesson, an "accessing application" is an application or API that receives a request from an authenticated user and must decide whether to allow that request to proceed. The application does not just need to know who the user is; it also needs to understand **under what circumstances the user was authenticated**, by which method, at what time, and with what assurance level.

For example: an employee logs in to the internal portal using a password and TOTP in the morning. In the afternoon, they open the HR application to view personal information. The current login session may suffice for read operations. Yet when they request to change their payroll bank account, the application requires fresher authentication or a stronger factor such as a passkey. The application uses the authentication context verified by the IdP, combined with policy and business permissions, to decide whether the request is permitted.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, authentication context connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. The goal is to help learners model trust boundaries, understand how authentication information is conveyed to applications, and design access decisions resistant to phishing, replay, login abuse, and unauthorized privilege escalation.

**Authentication context does not equal access permissions.** Context describes verified authentication evidence and circumstances; authorization policy decides which actions a principal may perform on which resources. Someone may have authenticated strongly yet still lack permission to read another person's profile.

## 2. Authentication, Authentication Context, and Authorization

Three concepts must be kept distinct:

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the subject and how did they prove it? | User verifies with a passkey or password + TOTP. |
| **Authentication context** | Under what circumstances and assurance level did the authentication event occur? | Authenticated with a passkey at 09:15 at a specific IdP under an agreed assurance class. |
| **Authorization** | What is the subject allowed to do on which resource in the current context? | Employee may view their own profile; only HR may edit contract details. |

The application must verify the authentication context before using it. A client-sent string such as `mfa=true` or `device_trusted=true` is not evidence. Context has value when it originates from a trusted issuer/source, has integrity protection, and is bound to the exact principal, client, audience, and transaction.

### What Can Authentication Context Contain?

- **Principal:** verified subject/user/service identity.
- **Issuer:** IdP or authorization server that issued the evidence.
- **Authentication time:** when the user most recently actually authenticated, if supplied by the protocol.
- **Authentication methods:** methods used, such as password, OTP, passkey, or client certificate.
- **Assurance context:** authentication level or class achieved under the agreement between the IdP and the application.
- **Session context:** session creation time, expiry, status, and session-bound assurance level.
- **Client/resource context:** receiving application, audience, scope, and tenant.
- **Risk signals:** risk indicators such as new device, anomalous location, or login behavior; used only when sources and evaluation methods are trustworthy.

Not every protocol or IdP provides all of these fields. The application must specify which data is required, which source provides it, and the agreed interpretation.

## 3. Trust Boundaries When an Application Receives Authentication Context

An application typically receives context via OIDC, SAML, an access token, or a local session created after verifying a federation response:

~~~mermaid
flowchart LR
    U["User"]
    I["IdP / Authorization server<br/>verifies credentials"]
    B["Browser / native client"]
    A["Application / relying party<br/>verifies context"]
    P["Policy engine<br/>authentication + authorization"]
    R["Resource / API"]
    U --> B
    B <--> I
    B -->|"OIDC / SAML response"| A
    I -->|"Signed token/assertion"| A
    A -->|"Verified principal + context"| P
    P -->|"Allow / deny / step-up"| A
    A -->|"Permitted request"| R
~~~

The IdP is responsible for verifying credentials and issuing authentication information. The application is responsible for checking signatures or protocol rules, issuer, audience, expiry, transaction binding, and required claims. The policy engine or the application's authorization layer combines the verified context with business data to reach a decision.

Browsers and clients are not authoritative sources for authentication context. Headers like `X-User`, `X-Auth-Level`, `X-MFA`, or `X-Device-Trusted` can be spoofed if the backend accepts them directly from clients. Trust headers generated by a verified proxy/gateway only when the backend authenticates the proxy, the internal channel is protected, and the proxy strips all identically named client-sent headers.

## 4. Applications Receiving Context via OIDC

In OpenID Connect, an RP typically receives an ID token from the authorization server after the Authorization Code Flow. The ID token is authentication evidence intended for the client/RP; the access token is intended for the resource server per its audience and scope.

Claims commonly related to authentication context:

| Claim | Meaning | How the Application Uses It |
| --- | --- | --- |
| `iss` | Issuer of the ID token. | Match exactly against the configured IdP. |
| `sub` | Unique subject within the issuer scope. | Serves as user identifier via the `issuer + subject` pair; do not default to email. |
| `aud` | Token audience. | Verify the application's client ID is included in the valid audience. |
| `exp` / `iat` | Token expiration / issuance time. | Verify the token is still valid and issued within reasonable time bounds. |
| `auth_time` | Time when the user was authenticated. | Evaluate authentication age; do not substitute token issuance time. |
| `acr` | Authentication Context Class Reference. | Map authentication class/level per contract with the IdP. |
| `amr` | Authentication Methods References. | Interpret methods used per agreed values and semantics. |
| `nonce` | Value binding the ID token to the OIDC request. | Match against transaction `nonce` to prevent replay/injection. |

The application must verify the ID token signature with the issuer's trusted keys, and check issuer, audience, expiry, and `nonce` per OIDC. Never read claims from an unverified JWT and use them to grant access. Likewise, never extract the issuer or key-fetching URL from untrusted token contents.

### ACR and AMR Are Not Self-Interpreting Conventions

`acr` can represent an assurance class agreed upon by the IdP and RP. `amr` describes the authentication methods used. An `amr` value like `otp` or `pwd` does not inherently denote a specific assurance level across all systems. The application must maintain an explicit mapping that is tested and updated whenever the IdP changes policies.

If the IdP does not provide `acr`/`amr` or the claims fail the contract, the application must not guess that the user achieved MFA. It can require step-up, deny sensitive actions, or apply an approved alternative policy.

## 5. Applications Receiving Context via SAML

With SAML, the application (Service Provider) receives an assertion from the IdP. The authentication statement can carry Authentication Context, such as `AuthnContextClassRef` and `AuthnInstant`.

The application must verify:

- Assertion/response signatures per profile and trust configuration.
- Issuer, destination, recipient, and audience restriction.
- `NotBefore`/`NotOnOrAfter` validity window.
- `InResponseTo` if the response corresponds to an SP-initiated request.
- Assertion ID and a replay cache so the same assertion is never accepted twice.
- `Subject`/`NameID` and mapping to the internal account.
- `AuthnInstant` and `AuthnContextClassRef` per contract with the IdP.

`AuthnContextClassRef` does not carry universally identical meaning unless both parties agree on the profile and semantics. Do not see a URI or string containing "MFA" and assume it satisfies policy. Configure an explicit allowlist of accepted classes and concrete mappings.

### OIDC and SAML Represent Context Differently

| Item | OIDC | SAML |
| --- | --- | --- |
| Authentication evidence | ID token | SAML assertion |
| Authentication time | `auth_time` | `AuthnInstant` |
| Authentication context/class | `acr` | `AuthnContextClassRef` |
| Authentication methods | `amr` if supplied | `AuthnContext` and related info per profile |
| Transaction binding | `state`, `nonce`, PKCE, and token validation | `InResponseTo`, request/response binding, assertion ID, and replay checks |

Applications may normalize OIDC/SAML data into an internal model, but must preserve provenance, issuer, and semantics so assurance meaning is not lost.

## 6. From Authentication Context to Access Decisions

A secure access decision typically combines at least four factors:

1. **Identity:** Which principal has been verified?
2. **Authentication context:** Is the evidence sufficiently fresh and strong?
3. **Authorization:** Does the principal have permission on the resource/action?
4. **Runtime context:** Does the request fit the tenant, account state, device, and active policy?

~~~mermaid
flowchart TD
    A["Request arrives at application"] --> B["Verify session/token/federation"]
    B --> C{"Valid authentication context?"}
    C -->|"No"| X["401 / require login"]
    C -->|"Yes"| D["Evaluate auth_time, acr, amr, session"]
    D --> E{"Context sufficient for action?"}
    E -->|"Not yet"| F["Require step-up / re-auth"]
    E -->|"Sufficient"| G["Check principal, tenant, role, resource"]
    F --> H{"Step-up completed?"}
    H -->|"No"| Y["Deny"]
    H -->|"Yes"| G
    G --> I{"Authorization policy allows?"}
    I -->|"No"| Y
    I -->|"Yes"| J["Execute and audit"]
~~~

Outcomes may be:

- **Allow:** both context and permissions pass.
- **Deny:** invalid evidence, inactive account, or insufficient permissions.
- **Step-up required:** the user needs additional or renewed authentication.
- **Challenge/consent required:** another policy-driven interaction is needed, such as selecting a tenant or granting consent.

Do not collapse all failures into "MFA not enabled." Invalid token signatures, wrong issuer, wrong audience, revoked sessions, and missing business permissions are distinct scenarios that require tailored handling and auditing.

## 7. Freshness: Is Recent Authentication Still Sufficient?

Strong authentication from hours or days ago is not necessarily sufficient for every current operation. Applications must evaluate **authentication age** using the actual authentication time, typically `auth_time` or `AuthnInstant`, rather than token `iat` or refresh token timestamps.

Policy examples:

| Action | Illustrative Context Requirement |
| --- | --- |
| View public content | Valid session, active principal. |
| View personal profile | Valid session and resource ownership. |
| Download internal data | More recent authentication and appropriate scope/role. |
| Add passkey or MFA | Step-up using an existing factor and transaction binding. |
| Change payroll account | Recent authentication using a strong method; may require passkey/MFA. |
| Administer tenant permissions | High assurance, fresh session, admin role, and potentially additional approval. |

These are examples only. Time thresholds and methods must reflect risk, regulations, and IdP capabilities. Avoid setting a single expiration window for all actions.

### OIDC `max_age` and `prompt`

An RP can request recent authentication via `max_age` in the authorization request. The IdP returns `auth_time` in the ID token for the RP to verify authentication timing. `prompt=login` can instruct the IdP to display a login interaction per OIDC semantics, yet does not replace risk or policy evaluation.

The application must validate the response and check `auth_time` against its own threshold. If `auth_time` is missing when required by policy, never treat token issuance time as substitute evidence.

## 8. Step-Up Authentication from the Application

When the current context is insufficient, the application can initiate step-up:

1. The application identifies that the action requires higher assurance.
2. Creates a step-up transaction bound to the principal, session, resource/action, and expiration.
3. Redirects the user to the IdP with appropriate authentication requirements, such as `max_age` or `acr_values` per contract.
4. The IdP evaluates the current IdP session; if insufficient, requires a passkey, MFA, or re-authentication.
5. The IdP returns a response bound to the transaction; the application verifies `state`, `nonce`, issuer, audience, signature, and context.
6. The application re-checks permissions and resource state before executing the action.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant I as IdP
    U->>A: Request sensitive operation
    A->>A: Policy requires higher assurance
    A->>A: Create step-up transaction
    A-->>U: Redirect to IdP with appropriate requirements
    U->>I: Re-authenticate / passkey / MFA
    I->>I: Verify and record authentication event
    I-->>A: OIDC/SAML response
    A->>A: Verify response and context
    A->>A: Re-check authorization
    A-->>U: Allow or deny operation
~~~

Do not treat merely returning from the IdP as sufficient to authorize the action. The callback could belong to another transaction, the returned context might fall short, or permissions might have changed. Step-up transactions must have dedicated `state`/`nonce`, be single-use, and be bound to the pending action.

## 9. Authentication Context in Local Sessions

After verifying OIDC/SAML, applications typically establish a local session. The session record can retain a controlled copy of the context:

~~~text
ApplicationSession
  session_id_verifier: <opaque ID verifier>
  principal_id:        user-1024
  issuer:              https://id.example.org
  subject:             00u-a82f
  tenant_id:           org-27
  authenticated_at:    <verified auth_time>
  authentication_methods: [passkey]
  assurance_class:     <mapped value>
  created_at:          <local session creation time>
  idle_expires_at:     <timestamp>
  absolute_expires_at: <timestamp>
  status:              active | revoked | expired
~~~

Do not store full tokens/assertions unnecessarily. Store only attributes needed for policy, with clear provenance and expiration. If tokens must be stored, protect them with proper secret storage and never write raw tokens to logs.

### Two Different Timestamps

- **`authenticated_at`:** when the IdP authenticated the user.
- **`session_created_at`:** when the application created the local session.

These two timestamps can differ. If the RP creates a new session after a refresh or a silent SSO callback, do not update `authenticated_at` to the current time if the user did not actually re-authenticate.

### Session Rotation and Assurance

After successful step-up, the application may rotate the session ID to bind the new state and prevent session fixation. Updating assurance must rely on the verified response; never accept a client-sent flag. If step-up fails or is canceled, the old session retains its previous assurance level.

## 10. Device Context and Risk Signals

Applications may consider device, network, location, behavior, and endpoint posture to assess risk. However, these signals are not automatically authentication factors.

| Signal | How Can It Help? | Limits |
| --- | --- | --- |
| Registered device | Recognizes a previously linked device. | Cookies/device IDs can be copied; requires trusted device evidence. |
| Hardware/device-bound key | Proves key control on the device. | Compromised runtime or device still poses risk. |
| IP/ASN/geolocation | Detects unusual changes. | VPNs, roaming, NAT, and mobile networks introduce discrepancies. |
| User agent/browser | Helps spot client changes. | Easily spoofed and not a reliable device identifier. |
| Time/behavior | Detects anomalous patterns. | Has false positives; requires tuning and privacy protection. |
| Endpoint posture | Evaluates whether the device meets management policy. | Trustworthy only when posture source and transport are verified. |

Do not use IP or user agent as the sole factor to allow or deny access. If receiving device posture through a gateway, verify the gateway and metadata integrity. Applications must balance security, accessibility, privacy, and the risk of locking out legitimate users.

## 11. Multi-Tenancy and Identity Linking

In multi-tenant applications, the same subject may be linked to different organizations or roles. Applications must bind authentication context to the exact issuer, subject, tenant, and client.

Principles:

- Use the `issuer + subject` pair as the stable federated identifier per contract; email addresses can change or collide.
- Verify tenant membership from a trusted provisioning/authorization source.
- Never treat a browser-sent tenant ID as proof of access permission.
- Verify audience/client and resource so tokens intended for other applications are rejected.
- Isolate roles/scopes per tenant; never inherit permissions across tenants simply because the user is the same.
- Require appropriate authentication and clear auditing when linking or unlinking accounts.

Example: a consultant holds accounts in two organizations. The IdP can authenticate the same person, yet the RP must determine which tenant they are operating in and which permissions apply in that tenant. Successful authentication does not automatically grant read access across both organizations.

## 12. Risks When Applications Misinterpret Context

| Risk | Example Mistake | Control |
| --- | --- | --- |
| **Claim spoofing** | Client sends header `mfa=true`. | Use only claims from verified tokens/assertions or trusted proxy metadata. |
| **Issuer confusion** | Accepting a token from a different IdP. | Issuer allowlist and binding issuer to client/transaction. |
| **Audience confusion** | Token for another API accepted by the application. | Exact audience/resource checks. |
| **Authentication age confusion** | Using `iat` instead of `auth_time`. | Check actual authentication time per protocol semantics. |
| **ACR/AMR overclaim** | Inferring strong MFA from an unagreed AMR string. | Contracted mapping, testing, and fail closed when evidence is missing. |
| **Tenant confusion** | Principal from tenant A accesses tenant B. | Server-side issuer/subject/tenant binding and authorization. |
| **Session fixation** | Keeping old session ID after login/step-up. | Regenerate ID and revoke old ID. |
| **Step-up response injection** | Using a response from another transaction to elevate assurance. | Transaction ID, `state`, `nonce`, one-time use, and action binding. |
| **Stale context** | Permissions or credentials revoked yet session retains old context. | TTL, revalidation, session revocation, and policy versioning. |
| **Risk signal overtrust** | Allowing access solely due to familiar IP. | Combine multiple signals; never treat IP/UA as proof of identity. |
| **Authorization bypass** | User has MFA yet lacks business permissions and still gains access. | Separate authentication decisions from authorization policy. |

A token with a valid signature only shows that the token was issued by that issuer and has not been altered. The application must still verify that it is intended for the current application/resource, remains valid, and meets policy.

## 13. Pseudocode: Evaluating Context Before Allowing an Action

This is conceptual pseudocode illustrating policy logic; it does not replace tested OIDC/SAML libraries or authorization frameworks:

~~~text
authorizeSensitiveAction(request, localSession):
    session = requireActiveSession(localSession)
    require accountIsActive(session.principalId)

    context = session.verifiedAuthenticationContext
    require context exists
    require context.issuer in configuredTrustedIssuers
    require context.subject == session.federatedSubject
    require context.tenant == request.tenant

    policy = loadPolicy(request.resource, request.action)
    require policy.version is current

    if context.authenticationTime is missing:
        return requireStepUpOrDeny()

    if now - context.authenticationTime > policy.maxAuthenticationAge:
        return requireStepUp()

    if not policy.acceptedAssuranceClasses.contains(context.assuranceClass):
        return requireStepUpOrDeny()

    if not policy.requiredMethodsSatisfied(context.authenticationMethods):
        return requireStepUpOrDeny()

    if not authorizationAllows(
        principal = session.principalId,
        tenant = request.tenant,
        resource = request.resource,
        action = request.action
    ):
        return forbidden()

    return allowAndAudit(policy.version, safeContextMetadata(context))
~~~

In real implementations:

- Context must come from verified tokens/assertions/sessions, never arbitrary request bodies/headers.
- Check `auth_time` using a trusted clock; handle clock skew per policy.
- ACR/AMR mappings must be configured from the IdP contract, not inferred freely.
- For step-up, create a new transaction bound to the principal, session, action, and resource; update context only after the new response is verified.
- Re-check authorization immediately before performing sensitive operations to avoid TOCTOU when permissions or resources change.
- Audit only necessary metadata; never log raw tokens, cookies, or assertions.

## 14. Real-World Scenario: Changing Payroll Information

An employee is logged into the HR application via OIDC. The local session holds context from the IdP: authenticated with password and TOTP at 08:30. At 14:00, the employee wants to change their payroll deposit account.

The application has a policy requiring authentication within 5 minutes using a phishing-resistant method, alongside appropriate HR self-service permissions. The current context fails because it is stale and the method does not meet the action's assurance policy.

### Decision

| Check | Current Context | Result |
| --- | --- | --- |
| Principal/tenant | Matches employee and organization | Pass |
| Session | Active | Pass |
| Authentication age | 5 hours 30 minutes | Fail |
| Assurance/method | Password + TOTP | Fails action policy |
| Authorization | Employee allowed to edit own details | Pass |
| Decision | Step-up required | Update not yet permitted |

The application redirects the user to the IdP requesting re-authentication via passkey. Upon receiving the callback, the application verifies `state`, `nonce`, issuer, audience, signature, `auth_time`, and `acr` per contract. It rotates the session ID, updates the session context, and re-verifies profile ownership and request state before committing the change.

If the passkey prompt is canceled or the IdP returns insufficient context, the application does not update the payroll account. The user may retry or follow an approved recovery flow; never auto-fallback to a single password.

## 15. Testing Applications Using Authentication Context

| Scenario | Expected Result |
| --- | --- |
| ID token with valid signature, correct issuer/audience | May proceed to context and authorization checks. |
| Issuer not in trust configuration | Rejected. |
| Audience does not contain expected client/resource | Rejected. |
| Expired token or mismatched `nonce` | Callback rejected; no session created. |
| `auth_time` older than policy max age | Step-up required or action denied. |
| `auth_time` missing when required by policy | Never inferred from `iat`; step-up or deny. |
| `acr` not in accepted mapping | Not treated as sufficient assurance. |
| `amr` contains values undefined by contract | Never auto-infer MFA; handle per policy. |
| Client sends `mfa=true` header | Ignored or rejected; trust only verified context. |
| Tenant ID mismatches principal membership | Rejected. |
| Step-up response belongs to another transaction | Rejected; assurance not elevated. |
| Session revoked after context was created | Subsequent requests denied per authoritative state. |
| Permissions revoked while waiting for step-up | Re-check authorization before commit; deny if no longer authorized. |
| IP/UA changes while credentials/context remain valid | Evaluate per risk policy; do not auto-treat as a different identity. |
| IdP or session store unavailable | Handle per availability/risk policy; never default to trusting unverified context. |

### Operational and Privacy Testing

- Log verification events and allow/deny/step-up decisions with policy version codes.
- Never log access tokens, ID tokens, refresh tokens, assertions, cookies, or secrets.
- Limit storage of IPs, locations, fingerprints, and device metadata with clear retention and access controls.
- Test ACR/AMR mapping updates when the IdP changes policies.
- Test signing key/JWKS rotation and cache durations.
- Measure step-up, denial, false-positive, and integration-error rates.

## 16. Design Checklist for Applications Enforcing Authentication Context

- [ ] Distinguish authentication, authentication context, and authorization.
- [ ] Accept context only from trusted IdPs/issuers and verified responses.
- [ ] Verify issuer, audience, signature, expiration, `nonce`/`state`, and transaction binding.
- [ ] Use issuer-scoped stable subjects; do not use email as the sole identifier without a contract.
- [ ] Define semantics and mappings for `acr`/`amr` or `AuthnContextClassRef`.
- [ ] Use `auth_time`/`AuthnInstant` to assess freshness; never substitute token `iat`.
- [ ] Enforce per-resource/action policies for assurance and authentication age.
- [ ] Bind step-up transactions to principal, session, action, resource, and expiration.
- [ ] After step-up, verify the response before updating context/session; rotate session ID as appropriate.
- [ ] Check tenant membership and authorization independently from authentication.
- [ ] Never trust client-sent headers/context; protect proxy-to-backend channels when using verified headers.
- [ ] Treat device/risk signals as supplementary indicators, never treating IP/UA as authentication factors.
- [ ] Implement TTLs, revalidation, and revocation when credentials/sessions/accounts change.
- [ ] Re-verify permissions immediately before sensitive operations.
- [ ] Audit decisions without logging raw tokens, cookies, or credentials.
- [ ] Test issuer/audience confusion, replay, stale context, tenant confusion, and step-up injection.

## 17. Self-Check Questions

**Q1.** How does authentication context differ from authorization?

**Hint:** Context describes verified authentication evidence and circumstances; authorization determines what a principal can do on a specific resource.

**Q2.** Why should an application not trust an `mfa=true` header sent by the browser?

**Hint:** Clients can tamper with headers. Use context only from verified tokens/assertions or metadata from a trusted proxy over a protected channel.

**Q3.** Why does `auth_time` differ from `iat`?

**Hint:** `auth_time` is when the user was authenticated; `iat` is when the token was issued. A new token can be minted from an older session.

**Q4.** Can `acr` and `amr` be interpreted arbitrarily?

**Hint:** No. They require a contract and mapping with the IdP; the same value may not convey the same assurance level across systems.

**Q5.** If a user authenticated with a passkey, can the application skip authorization?

**Hint:** No. A passkey verifies the subject; the application must still check tenant, role, scope, ownership, and resource/action.

**Q6.** After step-up succeeds, why must permissions be re-checked before execution?

**Hint:** Permissions or resource state may have changed while the user was re-authenticating; avoid TOCTOU and enforce current policy.

**Q7.** Does a familiar IP prove a device or user is trustworthy?

**Hint:** No. IP is a risk signal that can change or be shared; combine it with authentication evidence and other verified signals.

## 18. Key Takeaways

**Applications use authentication context to understand the authentication circumstances under which a session or token was created, then combine that information with authorization policy.** Trusted context must come from a verified issuer and bind to the right principal, client, audience, tenant, and transaction; fields like `auth_time`, `acr`, `amr`, or `AuthnContextClassRef` carry meaning only under an explicit contract. Applications must assess freshness, require step-up when needed, re-check resource permissions, and revoke sessions when state changes. Strong authentication does not grant permissions by itself, and a self-asserted client header can never replace verified authentication evidence.
