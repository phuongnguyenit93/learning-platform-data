# Authentication Context for Authorization — Using Authentication Context in Access Control Decisions

> **Chapter:** Authorization boundary  
> **Topic:** Authentication context for authorization  
> **Scope:** A lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module, exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson explains how to turn verified authentication results into a trustworthy context for authorization decisions, including authentication time and method, assurance level, session state, device, environment, tenant, and the requested action.

## 1. What is authentication context for authorization?

An **authentication context** is the set of attributes describing an authentication event and the current authentication state of a principal. It may include the issuer, subject, authentication time, methods used, contracted assurance level, user verification result, session age, and certain verified environmental signals.

**Authorization** decides whether a principal is permitted to perform an action on a specific resource in the current context. A policy may need to know whether the user just authenticated with a passkey, how long ago the most recent authentication occurred, whether the session has been revoked, whether the device satisfies management requirements, and which tenant/resource the request targets.

For example, Mai signed in to an administration system with a passkey. She has permission to manage members, but granting the Owner role to another person is high risk. A policy may require that the most recent authentication be sufficiently fresh, that the method satisfy the organization's approved phishing-resistant level, and that the device satisfy the posture policy. If the current context is insufficient, the system requires step-up authentication before re-evaluating permissions.

Authentication context helps the policy answer the question **"Under what authentication conditions is the principal requesting the action?"**. It does not by itself answer the question **"Is the principal permitted to perform this action?"**.

### Learning objectives

After this lesson, learners can:

1. Distinguish authentication context from identity, session, authorization, and risk score.
2. Identify authentication attributes that can be used in policy.
3. Understand the semantics and limitations of auth_time, acr, amr, and User Verification.
4. Bind verified context to a server-side principal and session.
5. Design policies based on action, resource, tenant, freshness, and assurance.
6. Distinguish authentication attributes from device, network, and behavioral signals.
7. Use PDP/PEP and ABAC to evaluate context in a controlled manner.
8. Prevent spoofing, stale context, downgrade, confused deputy, and cross-tenant leakage.
9. Design step-up authentication, auditing, and testing for context-dependent authorization.

## 2. Authentication, authentication context, and authorization

Three related steps have different goals:

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Has the subject proven control over a valid credential? | A passkey assertion is verified successfully. |
| **Authentication context** | When, by what method, and at what assurance level was authentication performed? | auth_time, acr/amr per issuer semantics, verified UV flag. |
| **Authorization** | Is the principal permitted to perform this action on this resource? | Mai can grant the Editor role in tenant A but cannot grant Owner in tenant B. |

A successful authentication only establishes the principal and the authentication result according to policy. Authorization also needs to check permissions, scope, resource relationships, account state, tenant, business conditions, and environmental attributes.

For example, a user having a valid session does not imply they may read every record. A user having MFA does not automatically make them an administrator. Roles in a token or context should not be trusted if the issuer, audience, issuing source, and mapping rules have not been verified.

## 3. Components that can form an authentication context

Depending on the application and protocol, the context may include:

| Attribute | Meaning | Source to trust |
| --- | --- | --- |
| Principal | Identified internal account | Authentication service or verified federation mapping |
| Issuer | System that issued the assertion/token | Trusted issuer configuration and signature verification |
| Subject | User identifier within the issuer | Verified claim; mapped by issuer + subject |
| Authentication time | Time when the user was actually authenticated | Verified claim/protocol or internal event |
| Authentication method | Method or group of methods used | Authenticator/verifier result and agreed semantics |
| Authentication context class | Authentication class/context defined by the issuer | ACR contract and issuer configuration |
| User verification | Whether the authenticator performed UV per the protocol | Verified WebAuthn authenticator data |
| Session state | Whether the session is active, revoked, or expired | Authoritative session store |
| Session age | Time since the most recent authentication or activity | Server timestamp and session policy |
| Device posture | Device state reported by a management source | Authenticated MDM/attestation connector with freshness |
| Network context | Network attributes and risk signals | Trusted ingress/proxy infrastructure |
| Request context | Action, resource, tenant, and transaction | API/backend-determined and verified |

Not every application needs every attribute. Collecting and propagating more context increases complexity, privacy risk, and the likelihood that policies accidentally depend on untrusted signals.

## 4. Authentication context is not a risk score

Authentication context contains verified facts about an authentication event or related state. A risk score is an inferred output from one or more signals.

For example:
- auth_time is the verified authentication timestamp;
- the UV flag is a result from verified authenticator data;
- device posture is a state reported by MDM;
- "risk = high" is the output of a risk engine based on multiple data points.

Do not record a risk score as if it were an authentication factor. Do not elevate assurance solely because an IP is familiar or a browser fingerprint matches a previous visit. A risk engine can require additional evidence, restrict actions, or route to review; it cannot turn an invalid signature into a valid one.

Separating factual sources from inferred results keeps policies explainable as to why a decision was made and allows changing the risk model without altering authentication history.

## 5. OIDC claims: auth_time, acr, and amr

OpenID Connect provides useful claims for authentication context:

- **auth_time:** time when the End-User was authenticated. This is not the time the ID Token was issued, nor necessarily the time a refresh token was used.
- **acr:** Authentication Context Class Reference, a value identifying the authentication class/context according to semantics defined by the OpenID Provider (OP).
- **amr:** Authentication Methods References, typically a list of authentication methods reported by the OP according to its own semantics.

These claims are only meaningful when the RP verifies the ID Token and understands the contract with the issuer. There is no global mapping guaranteeing that every OP uses the same acr/amr strings for the same level of assurance.

For example, two OPs may use the same amr value with different implementations. One OP may issue an acr for MFA with a phishing-resistant policy; another OP may use a similar acr for a weaker flow. The RP needs documentation and testing with each issuer before using claims to grant sensitive permissions.

### Do not infer assurance from claim names

Do not automatically conclude:
- amr containing the string "mfa" means phishing-resistant MFA;
- amr containing "otp" means the method is strong enough for every action;
- acr having the string "high" means it achieves a standard AAL;
- a recent auth_time means every credential is still secure.

If a policy requires specific assurance, the organization must define an explicit mapping from issuer/credential profile to policy class, backed by evidence and a change process.

## 6. Authentication freshness and auth_time

A session may remain active for hours or days, yet some actions require the user to reauthenticate close to the time of execution.

Freshness can be evaluated using:
- time elapsed since auth_time;
- time elapsed since the most recent step-up;
- session idle time and absolute lifetime;
- credential or account state change events;
- sensitivity of the action/resource;
- tenant or organizational policy.

For example:
- Viewing a normal profile page: an active session may suffice.
- Changing a recovery email: requires recent reauthentication within a short window.
- Granting administrative privileges: requires step-up reaching a specified assurance level.
- Changing a payout key: requires transaction confirmation bound to the change content.

Do not use iat in place of auth_time. iat indicates when the token was issued; a new token may be issued from an old authenticated session. If the OP supports max_age, the RP can request freshness via the protocol and must still check auth_time in the ID Token according to OIDC rules.

## 7. ACR, AMR, and assurance levels

An organization may define internal policy classes, for example:

| Internal policy class | General meaning | Example requirements |
| --- | --- | --- |
| BASIC | Authentication suitable for ordinary access | Valid credential and active session |
| MFA_REQUIRED | Multiple factors required by policy | Two verified independent factors |
| PHISHING_RESISTANT | Phishing-resistant method required per organizational criteria | Properly configured passkey/WebAuthn or security key |
| HIGH_ASSURANCE | Especially sensitive actions | Authenticator, user verification, freshness, device/context, and additional risk-based controls |

These are example internal policy classes, not global ACR standards or automatic mappings to NIST AAL. If an organization applies NIST SP 800-63 AAL, it must evaluate the full requirements of that level and deployment conditions; an AAL cannot be inferred solely from an amr claim.

### Issuer mapping

For each OP:
1. Verify issuer and metadata.
2. Identify the acr/amr values the OP actually issues.
3. Understand how the OP handles enrollment, MFA, user verification, and recovery.
4. Verify how the OP handles reauthentication and max_age.
5. Map values to internal policy classes via reviewed configuration.
6. Fail closed or require step-up if values are unknown or lack sufficient evidence.

Do not use substrings such as acr.contains("strong") to decide permissions. Mapping should be an explicit allowlist by issuer and exact value.

## 8. WebAuthn User Verification in context

WebAuthn distinguishes User Presence (UP) and User Verification (UV):
- UP indicates user interaction/presence per the ceremony;
- UV indicates the authenticator performed user verification according to the authenticator's capabilities and policy.

The RP must verify the assertion before using the flags. Do not infer from the browser UI that the user used a fingerprint or face; the authenticator may have used a PIN or another method. The server does not receive biometric templates in standard WebAuthn.

The context may record:
- credential ID reference;
- verified RP ID and origin;
- UP/UV flags;
- assertion timestamp;
- authenticator metadata if policy and privacy permit;
- credential status.

Do not treat UV alone as proof that the device is free of malware, or that the user approved transaction details. If transaction signing is needed, appropriate binding and transaction display mechanisms are required.

## 9. Binding verified context to principal and session

After authentication completes, the server should create an authenticated principal/session with verified context.

Conceptual structure example:

~~~json
{
  "principal": {
    "accountId": "acct-1842",
    "issuer": "https://id.example.edu",
    "subject": "student-8821",
    "tenantId": "campus-a"
  },
  "authentication": {
    "authenticatedAt": "2026-11-22T09:40:00Z",
    "methods": ["webauthn"],
    "contextClass": "PHISHING_RESISTANT",
    "userVerified": true,
    "credentialRef": "cred-opaque-71"
  },
  "session": {
    "sessionRef": "session-opaque-22",
    "createdAt": "2026-11-22T09:40:01Z",
    "expiresAt": "2026-11-22T17:40:01Z",
    "status": "ACTIVE"
  }
}
~~~

This example is not a standard schema. Do not store raw assertions, private keys, OTPs, token secrets, or biometric data in the context. Data must be protected like authentication material and shared only with services that need it.

Session context needs:
- source and timestamp of each attribute;
- issuer/client/tenant binding;
- policy mapping version;
- status and expiry;
- how it is updated on step-up;
- how it is revoked when a credential/account is revoked.

Do not let the client send a JSON context on subsequent requests and have the backend trust it directly. Context must be kept server-side or carried in a signed token/service assertion with proper audience verification.

## 10. How PDP, PEP, and ABAC use context

In an authorization architecture:
- **PEP (Policy Enforcement Point):** intercepts the request, collects required context, and enforces the allow/deny/challenge decision.
- **PDP (Policy Decision Point):** evaluates policy based on principal, action, resource, and environment.
- **PIP (Policy Information Point):** attribute sources such as account status, membership, device posture, or resource metadata.
- **PAP (Policy Administration Point):** where policies are administered.

**ABAC (Attribute-Based Access Control)** makes decisions based on attributes of the subject, resource, action, and environment. Authentication context can supply part of the subject/session attributes.

~~~mermaid
flowchart LR
    C["Client request"] --> PEP["PEP / API gateway"]
    PEP --> AUTH["Verify session / token"]
    AUTH --> CTX["Verified authentication context"]
    PEP --> PIP["PIP: account, tenant, resource, device"]
    CTX --> PDP["PDP / Policy engine"]
    PIP --> PDP
    PEP --> PDP
    PDP --> DEC{"Decision"}
    DEC -->|Permit| APP["Execute action"]
    DEC -->|Deny| DENY["Reject"]
    DEC -->|Step-up required| STEP["Start step-up flow"]
~~~

The PEP should not guess assurance from request headers. The PDP needs to receive attributes with clear provenance, timestamp, and scope. Decisions should include reason codes for auditing and operational support.

## 11. Policies must combine subject, action, resource, and environment

An authorization policy may consider:

- **Subject:** account ID, role, group, tenant membership, authentication context.
- **Action:** read, update, export, approve, grant-role, delete.
- **Resource:** resource type, owner, tenant, sensitivity label.
- **Environment:** time, device posture, network risk, session state, transaction context.

For example, Mai has the MembershipAdmin role in tenant A:
- viewing the member list: role and membership may suffice;
- adding a member: may require an active session and MFA;
- granting the Owner role: requires phishing-resistant context and fresh authentication;
- acting on tenant B: denied due to missing membership, despite a strong authentication context.

Authentication context is one condition in policy, not a replacement for permissions on a resource. A strongly authenticated principal still cannot access a tenant or resource they have no permission for.

## 12. Example policy based on freshness and assurance

Illustrative policy:

~~~text
POLICY: grant_role

REQUIRE:
  principal.status == ACTIVE
  session.status == ACTIVE
  principal has TENANT_ADMIN in resource.tenant
  action == GRANT_ROLE
  resource.tenant == request.tenant
  authentication.contextClass in approved_classes
  authentication.authenticatedAt >= now - 5 minutes
  authentication.userVerified == true

IF all requirements hold:
  PERMIT
ELSE IF identity and membership are valid
        AND only freshness/assurance is insufficient:
  STEP_UP_REQUIRED
ELSE:
  DENY
~~~

This is an illustrative example. A real policy must specify:
- who is permitted to grant which roles;
- whether one can grant a role equal to or higher than one's own;
- tenant/resource binding;
- which context classes are accepted per issuer;
- freshness window and clock-skew;
- how to handle missing or stale device posture;
- whether step-up was performed using a sufficiently strong credential.

Do not turn "context class satisfied" into permission to grant any role. Authorization must still check separation of duties, approval workflows, and business constraints.

## 13. Step-up when context is insufficient

If the principal is valid but the context does not satisfy policy, the PDP may return a step-up requirement instead of permit.

For example:
1. Mai has an active session, but auth_time is too old.
2. She requests to change her recovery email.
3. The PDP determines the action requires fresh authentication within 5 minutes.
4. The PEP initiates a step-up transaction bound to the account, session, action, and resource.
5. The user completes an appropriate passkey/MFA challenge.
6. The server verifies the proof and updates the authentication context.
7. The PDP re-evaluates the original request with the new context.
8. The action executes only if all authorization conditions still hold.

Step-up must not grant permissions by itself. It only adds authentication evidence for the PDP to re-evaluate. The challenge must be bound to the right account/session/action, have an expiry, and prevent replay. If the resource or action changes, context and policy must be re-evaluated.

## 14. Context must be bound to the right tenant and resource

In a multi-tenant system, an authenticated context does not automatically create permissions across all tenants. A principal can belong to multiple tenants with different roles.

Checks needed:
- the tenant is determined from the resource or verified routing;
- the principal has active membership in that tenant;
- the role/grant lies within the proper tenant scope;
- context is not taken from a session belonging to another tenant;
- token audience and client match the service;
- the resource ID belongs to the selected tenant;
- delegated/admin access has explicit scope and expiry.

Do not trust a client-supplied tenant ID without checking resource ownership and membership. Do not use a global role or token claim to bypass a tenant boundary when policy requires tenant-scoped authorization.

## 15. Device and network signals in authorization context

Device posture, network location, IP reputation, browser fingerprint, and behavior can support risk-based authorization, but they have varying reliability and freshness.

| Signal | Can support | Does not prove by itself |
| --- | --- | --- |
| MDM compliant | Device reports meeting management policy | Current user is account owner or all apps are safe |
| Device certificate | Client controls the corresponding private key | User operating the device is a specific person |
| Known device cookie | Browser previously completed a remember flow | Device is not stolen or cookie was not copied |
| IP/network risk | Request originates from a network with certain characteristics | User's identity or exact physical location |
| Browser fingerprint | Certain client characteristics are similar | Durable device identity or spoofing resistance |
| Geolocation estimate | Regional signal can assist anomaly detection | Authentication evidence or access permission |

Each signal needs a source, timestamp, confidence, and policy when unavailable. Do not use IP or fingerprint as an authentication factor. Do not deny users solely because a VPN or mobile network changes their IP without supporting signals.

## 16. Provenance, integrity, and freshness of context

Each context attribute should be able to answer:
- who/which system issued it;
- how it was verified;
- which principal, session, client, and tenant it is bound to;
- when it was issued and when it expires;
- which service may modify it;
- which policy mapping version interpreted it.

For example:
- auth_time from a verified ID Token of a specific issuer;
- userVerified from a WebAuthn assertion checked by the verifier;
- deviceCompliant from an authenticated MDM connector;
- sessionStatus from an authoritative session store;
- tenantMembership from an entitlement service.

Do not take context from headers like X-Auth-Method, X-User-Role, or X-MFA-Verified if the client can set them itself. If an API gateway adds internal headers, the gateway must strip matching headers sent by the client, authenticate the downstream channel, and the service must trust only the configured gateway.

Old context can become invalid after:
- the account is disabled;
- the credential is revoked;
- the session is logged out;
- the user is removed from the tenant;
- the device is marked lost/non-compliant;
- the issuer key is compromised;
- the policy mapping changes.

Therefore, context is not an immutable snapshot to be trusted forever. Freshness and current state must be checked at decision time.

## 17. Tokens and claims: verify before using for authorization

If authentication context is passed in a JWT or other token, the consumer must verify the token according to protocol:
- signature and allowed algorithms;
- exact issuer;
- audience intended for the current service;
- exp/nbf/iat validity windows per policy;
- subject and client binding;
- nonce or transaction binding when required by protocol;
- agreed claim schema and semantics;
- revocation/session/account state if the action requires a fresh check.

Do not treat a decodable JWT as a valid token. Do not accept a token intended for API A at API B simply because they share an issuer. Do not use an ID Token in place of an Access Token or vice versa.

For Access Tokens, the authorization server may issue scope/role/claims per audience. The resource server still needs to validate the token and local policy. Authorization claims can become stale before token expiry; for sensitive permissions, introspection, short TTL, version checks, or querying current entitlements is needed depending on architecture.

## 18. Session context and reauthentication

A session can store references to the authentication event and verified context. However, session lifetime is not the same as authentication freshness.

Timestamps to distinguish:
- **authenticatedAt:** most recent user authentication per semantics;
- **sessionCreatedAt:** when the session was created;
- **lastActivityAt:** most recent activity;
- **sessionExpiresAt:** absolute expiration of the session;
- **lastStepUpAt:** most recent step-up;
- **credentialChangedAt:** time a credential changed.

Refresh tokens or silent token renewal do not automatically refresh auth_time. A session may remain active yet require step-up for sensitive actions. When a credential/account is revoked, the session needs to be revoked or re-evaluated per policy.

## 19. Context downgrade and confused deputy

Several design flaws cause a policy to accept a weaker context than intended:

- client self-asserting acr/amr or MFA results;
- overly broad or substring-based issuer mapping;
- service A verifying a token without binding audience for service B;
- a session from tenant A used to access a resource in tenant B;
- step-up completed for action X having its proof reused for action Y;
- gateway forwarding forged headers from a client;
- stale role/context cached after an account is deprovisioned;
- a privileged service using a user's token for an out-of-scope action.

Defenses:
- exact issuer/claim mapping allowlists;
- audience and client binding;
- context provenance and expiry;
- step-up transactions bound to action/resource;
- independent tenant/resource authorization;
- PEP at every trust boundary;
- service identity and least privilege;
- revoke/version checks;
- auditing of decisions and reason codes.

## 20. Deny, step-up, and fail-safe behavior

A PDP may return:
- **Permit:** all required conditions are met.
- **Deny:** the principal lacks permission or a mandatory condition cannot be satisfied.
- **Step-up required:** the principal may be valid, but the current context is insufficient.
- **Indeterminate:** the policy engine or attribute source cannot make a reliable decision.

Do not turn Indeterminate into Permit for sensitive actions. If the session store, entitlement service, or context provider is unavailable, policy must specify fail closed or an approved degraded mode. Low-risk actions may have narrow fallbacks; administrative, financial, or irreversible actions require full verification.

Do not infinitely request step-up when the actual problem is that the account lacks permission. If membership is wrong, the system must deny or require a separate entitlement request process; stronger authentication cannot fix an authorization failure.

## 21. Auditing authorization decisions that use context

Audits should record:
- principal/account reference;
- issuer/client and authentication event reference;
- auth_time, mapped context class/method;
- policy version and mapping version;
- action, resource, and tenant;
- context attributes used and their provenance;
- decision (permit/deny/step-up/indeterminate);
- reason code;
- PDP/PEP request correlation ID;
- decision timestamp and session status;
- step-up transaction reference if applicable.

Do not log raw tokens, session cookies, passwords, OTPs, or private keys. Avoid storing fingerprints, exact IPs, or detailed device data unless needed for a defined purpose. Protect audits with access control, retention, and integrity controls.

## 22. PDP pseudocode example

Conceptual Java example:

~~~java
AuthorizationDecision evaluate(
        VerifiedPrincipal principal,
        AuthenticationContext authContext,
        Action action,
        Resource resource,
        EnvironmentContext environment) {

    accountPolicy.requireActive(principal.accountId());
    sessionPolicy.requireActive(authContext.sessionRef());

    if (!tenantPolicy.hasMembership(
            principal.accountId(), resource.tenantId())) {
        return AuthorizationDecision.deny("TENANT_MEMBERSHIP_REQUIRED");
    }

    if (!entitlementPolicy.permits(
            principal.accountId(), action, resource)) {
        return AuthorizationDecision.deny("ENTITLEMENT_REQUIRED");
    }

    if (policy.requiresRecentAuthentication(action)
            && !authContext.isFreshWithin(policy.maxAuthAge(action))) {
        return AuthorizationDecision.stepUp("AUTHENTICATION_TOO_OLD");
    }

    if (policy.requiresContextClass(action)
            && !policy.approvedContextClasses(action)
                    .contains(authContext.contextClass())) {
        return AuthorizationDecision.stepUp("ASSURANCE_INSUFFICIENT");
    }

    if (policy.requiresUserVerification(action)
            && !authContext.userVerified()) {
        return AuthorizationDecision.stepUp("USER_VERIFICATION_REQUIRED");
    }

    if (policy.requiresManagedDevice(action)
            && !environment.devicePostureIsFreshAndCompliant()) {
        return AuthorizationDecision.denyOrStepUp(
            "DEVICE_POSTURE_NOT_SATISFIED");
    }

    return AuthorizationDecision.permit();
}
~~~

This is illustrative pseudocode, not a complete policy engine. In production:
- pass only VerifiedPrincipal/AuthenticationContext created by the verifier;
- do not accept a context object from the request body as a trusted source;
- policy mapping must bind issuer and version;
- check resource ownership, tenant, and action constraints;
- distinguish insufficient context from missing entitlement;
- check current state for sensitive actions;
- log reason codes without storing secrets;
- define behavior when PIP/PDP is unavailable.

## 23. Testing authentication context for authorization

| Test case | Expected result |
| --- | --- |
| ID Token with valid signature, correct issuer, correct audience | Claims are used in context only after validation. |
| Issuer not in trust configuration | Reject token/context. |
| Audience intended for another API | Reject at the current service. |
| Old auth_time but recent iat | Do not treat the new token as fresh authentication. |
| Unmapped acr | Do not elevate assurance; step-up or deny. |
| amr contains unagreed value | Do not infer MFA/phishing resistance. |
| Valid WebAuthn UV flag | Context records UV true per verifier result. |
| UV required but flag missing | Step-up or deny per policy. |
| Client sends X-MFA-Verified=true | Ignored/rejected; trust only verifier context. |
| Session revoked | Authorization denied even if old token is still sent. |
| Account disabled | Do not permit based on old context. |
| Tenant membership removed | Deny in that tenant. |
| Principal has role in tenant A but requests tenant B | Deny if there is no membership/grant in B. |
| Stale device posture | Do not treat as compliant; apply fallback policy. |
| Device fingerprint matches known device | Do not elevate assurance or bypass MFA. |
| Context class sufficient but no entitlement | Deny. |
| Entitlement sufficient but auth freshness lacking | Step-up if policy permits. |
| Step-up for action X replayed into action Y | Reject due to transaction/action binding. |
| Policy mapping version changes | Cache/context is re-evaluated per migration policy. |
| PIP unavailable | Do not fail open for sensitive actions. |
| Gateway receives forged header from client | Header is stripped; service trusts only authenticated internal context. |
| Expired JWT or nbf not yet reached | Reject. |
| Token has role claim not in allowlist | Do not grant role from that claim. |
| Logout all devices completed | Old session/context is rejected per revocation policy. |
| Audit decision | Records policy version, context source, action/resource, and reason code. |

## 24. Scenario exercise

A multi-tenant platform uses OIDC. After sign-in, the API gateway creates headers X-User, X-MFA-Verified, and X-Tenant from fields sent by the client. The backend trusts these headers to allow the user to export data. The ID Token has acr="2" and amr=["pwd","otp"], yet the organization has no mapping documentation between the issuer and these values. Tokens are refreshed every 10 minutes, so the development team assumes auth_time is always fresh. A user has the Exporter role in tenant A but sends a request to tenant B.

**Analysis prompts:**

1. Why are the current headers not a trustworthy authentication context?
2. How should the ID Token and issuer be verified before mapping claims?
3. Why can assurance not be inferred solely from acr/amr without semantics?
4. Why do iat/refresh time not replace auth_time?
5. How should verified context be bound to principal/session?
6. What attributes beyond context must the PDP check?
7. How should tenant A/B and device posture be handled?
8. When context is insufficient, when should step-up be used versus deny?

**Analysis guide:** The gateway must strip client-sent headers and create context from verified tokens/sessions. Verify signature, issuer, audience, exp, and claims per OIDC. Mapping acr/amr requires a per-issuer contract; if unclear, do not elevate assurance. Refreshing a token is not a new authentication, so auth_time retains the semantics of the authentication event. The PDP checks account, session, tenant membership, entitlement, action/resource, and freshness. A role in tenant A does not grant access to B. Step-up is appropriate only when the principal has permission but context is insufficient; missing membership results in deny.

## 25. Review checklist

- [ ] Distinguish authentication, authentication context, and authorization.
- [ ] Context is created only from a verifier or authenticated source service.
- [ ] Principal mapping uses issuer + subject or a governed identity key.
- [ ] ID Token/Access Token are verified for issuer, audience, signature, and validity period.
- [ ] auth_time is not confused with iat or token refresh time.
- [ ] acr/amr have explicit per-issuer mappings; assurance is not inferred from claim names.
- [ ] User Presence and User Verification are distinguished and properly verified.
- [ ] Context includes provenance, timestamp, expiry, and policy mapping version.
- [ ] Session/account/credential revocation is checked commensurate with risk.
- [ ] Device/network signals are context/risk attributes, not authentication factors on their own.
- [ ] PEP/PDP check subject, action, resource, tenant, and environment.
- [ ] Entitlement/membership is evaluated independently of authentication strength.
- [ ] Step-up is bound to the right principal, session, action/resource, and expiry.
- [ ] Context from client headers/body is not trusted directly.
- [ ] Multi-tenant boundaries and resource ownership are verified.
- [ ] Stale context, policy downgrade, confused deputy, and replay are controlled.
- [ ] PIP/PDP outages do not fail open for sensitive actions.
- [ ] Audits record context source, policy version, decision, and reason code.
- [ ] Tests cover issuer mismatch, stale auth_time, untrusted acr/amr, revocation, tenant, and step-up replay.

## 26. Key takeaways

**Authentication context provides verified attributes about an authentication event and session state so authorization policies evaluate in the proper context.** Claims such as auth_time, acr, and amr are meaningful only per issuer and agreed contract; device/network signals are environmental data with their own freshness and reliability. The PDP must still verify principal, action, resource, tenant, entitlement, and current state.

When reviewing, ask: **Which verifier did this context come from? Are the issuer and claim semantics mapped? When did authentication actually occur? Is the session still active? Does the principal have permission on this resource and tenant? If context is lacking, is step-up or deny needed? Is there any way a client could forge headers or reuse old context?**
