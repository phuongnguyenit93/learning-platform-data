# Fallback Authentication — Designing Safe Backup Authentication Methods

> **Chapter:** Availability  
> **Topic:** Fallback authentication

**Fallback authentication** is a mechanism that enables users or workloads to continue authenticating when the primary method, device, identity provider, or a dependent component is temporarily unavailable. Examples include a user who lost their primary security key using a backup key; an application switching to a standby IdP when the primary IdP suffers an outage; or an operator using a controlled break-glass procedure when normal authentication is down.

Fallback increases availability, but it can also introduce a weaker path than the primary method. If an admin account normally uses a phishing-resistant passkey but falls back to email OTP or security questions upon error, an attacker can deliberately trigger disruption to force the system to lower its assurance level. This is an **authentication downgrade**. Therefore, fallbacks must be designed as part of the security policy and threat model, providing equivalent assurance or being bounded by risk, duration, action, and approver.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting credentials, passwords, MFA, passkeys, certificates, tokens, sessions, SSO, account recovery, risk-based authentication, and availability. Learners will learn to distinguish fallback authenticators from account recovery, build method priority ordering, handle outages of IdPs and dependent services, preserve trust boundaries, and test failover scenarios without opening authentication bypasses.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain fallback authentication and distinguish it from retry, failover, recovery, and break-glass.
2. Identify components that can fail within an authentication flow.
3. Design backup methods with assurance appropriate to the primary method and account type.
4. Recognize downgrade attacks and weak fallback paths such as SMS OTP, email OTP, or security questions.
5. Build authenticator selection policies based on assurance, risk, user population, and action.
6. Design backup passkeys/security keys, MFA recovery, and secure credential lifecycles.
7. Handle IdP failover, JWKS/introspection outages, certificate rotation, and workload identity failures.
8. Define fail-open, fail-closed, and degraded modes according to action impact.
9. Protect sessions, tokens, tenant context, and authorization when switching to a fallback method.
10. Build runbooks, test plans, and production checklists for fallback authentication.

## 2. What Is Fallback Authentication?

Fallback authentication is an alternative authentication option activated when the normal method or authentication component cannot complete the flow. The alternative may be another registered authenticator, a backup identity provider, a supervised verification workflow, or a restricted access mode.

Examples:

- A user without their phone uses a backup security key;
- A laptop loses connectivity to its platform authenticator, but the user has a roaming security key;
- The primary IdP suffers an outage and the organization switches to a pre-configured backup IdP with explicit identity mapping and trust anchors;
- On-call operators use an independent break-glass account to restore identity services;
- A workload service cannot obtain short-lived credentials and falls back to re-issuance via the workload identity control plane.

Fallbacks must be defined upfront. Users or services must never be allowed to arbitrarily pick any weaker method whenever the primary method fails.

### 2.1. Fallback Is Not Retry

Retry means attempting the same method or request again after a transient error, such as resending a challenge after a timeout. Fallback switches to an alternative method or component, such as using a second security key instead of a platform authenticator.

Retries must not generate unbounded challenges, bypass rate limits, or cause a transaction to execute multiple times.

### 2.2. Fallback Is Not Recovery

Recovery is the process of regaining control of an account when a user loses or can no longer use registered credentials. Recovery may require identity proofing, approvals, waiting periods, notifications, and revoking old credentials.

Fallback typically uses a previously registered backup authenticator. If the user has no backup method remaining, the system transitions to the recovery policy rather than automatically treating email or SMS as an equivalent fallback.

### 2.3. Fallback Is Not Failover

Failover is shifting an infrastructure component to another instance/region/provider to maintain service. Fallback authentication is selecting an alternative method or trust path. A system may fail over an IdP while still requiring users to authenticate with the same authenticators and policies.

### 2.4. Fallback Is Not Break-Glass

Break-glass is tightly scoped emergency access reserved for exceptional situations with supervision/approval. It is not a convenient everyday login method. Break-glass requires independent credentials, secure storage, time limits, auditing, and drills.

## 3. Availability and Security Must Be Balanced

Authentication is a control protecting data and functionality. When it stops working, users may lose access to the service. However, letting everyone pass through a weaker method to restore availability can cause account takeover.

A sound policy classifies actions by impact:

| Action | Suggested Fallback Control Level |
| --- | --- |
| View public content | May allow unauthenticated mode |
| View normal personal data | Requires valid authentication; fallback must preserve account policy |
| View/edit sensitive data | Requires sufficient authenticator assurance and appropriate session |
| Add/remove authenticators | Re-authentication/step-up and notification |
| Change recovery channel | Step-up, approval, or risk-based delay |
| Grant admin privileges | Phishing-resistant method, approval, and audit |
| Bulk data export | Recent step-up near time of action and dedicated policy |
| Rotate keys/signing keys | Privileged workflow, dual control, and out-of-band verification |
| Operational break-glass | Designated accounts only, narrow scope, TTL, and post-incident review |

### 3.1. Availability Does Not Mean Always Allowing Sign-In

Certain actions can be deferred when sufficiently strong identity verification is unavailable. For example, if both an admin's passkey and backup method are unusable, the system can deny admin privilege grants during the outage and require an approved break-glass workflow.

### 3.2. Setting Dedicated Service Objectives

Define SLOs for:
- Login endpoint availability;
- IdP and MFA provider availability;
- Authenticator re-issuance time;
- Recovery processing time;
- Fallback activation detection time;
- Ratio of logins completed using fallback methods;
- Ratio of fallbacks rejected by policy or risk.

Do not measure only login success rates; also measure assurance levels and how often fallbacks are used.

## 4. Threat Model for Fallbacks

Fallbacks create additional paths to the same account or resource. Attackers can target the least-protected path.

### 4.1. Attacker Objectives

- Deliberately disrupt the primary method to force users onto a fallback;
- Locate weaker fallback endpoints and call them directly;
- Abuse email/SMS recovery to take over accounts;
- Social-engineer helpdesk staff into adding an authenticator;
- Exploit a backup IdP with weak mapping or policies;
- Replay challenges or tokens from a fallback flow;
- Exploit caches/stale sessions during provider switches;
- Abuse break-glass credentials or emergency procedures;
- Use outages as cover for compromise activity.

### 4.2. Trust Boundaries

- User and device;
- Browser/app and authenticator;
- RP/application and IdP;
- Primary provider and backup provider;
- Gateway and backend;
- Control plane and workload;
- Helpdesk/operator and recovery requester;
- Independent notification channel;
- Session/token issuer and resource server.

Every boundary requires authentication evidence, policy, auditing, and revocation mechanisms.

### 4.3. Downgrade Attacks

Downgrade occurs when a system accepts a lower-assurance method or policy because the stronger method failed, was disrupted by an attacker, or was misconfigured.

Example: a passkey times out, the login page shows a "Use email to get a code" button, and allows that code to grant the same admin privileges. If the email account is compromised, an attacker can bypass phishing-resistant authentication through the weaker path.

## 5. Classifying Situations Requiring Fallback

| Scenario | Failure Type | Appropriate Approach |
| --- | --- | --- |
| Primary security key lost | Lost authenticator | Use registered backup key; if none, recovery |
| Platform authenticator unavailable | Device/platform | Roaming security key or other registered authenticator |
| Phone battery dead | Device unavailable | Backup key or recovery code per policy |
| TOTP app out of time sync | Device/config error | Sync time, use backup authenticator |
| SMS provider outage | Telecom dependency | Use independent registered method; do not drop to weak email |
| Primary IdP outage | Provider availability | Pre-trusted failover IdP or restricted mode |
| JWKS endpoint outage | Key discovery | Use policy-valid cached keys; do not trust unverified new keys |
| Introspection outage | Token state lookup | Approved TTL cache or fail closed by risk |
| Certificate expired | Credential lifecycle | Rotate/re-issue via PKI; do not skip certificate validation |
| Workload identity service outage | Machine identity | Policy-bound short-lived cached credential or restore control plane |
| Session store outage | Session availability | Failover store; never accept unverified sessions |
| MFA provider outage | Second-factor service | Independent registered authenticator or restrict actions |
| Recovery channel lost | Account recovery | Controlled identity proofing/helpdesk |
| Admin emergency | Operational emergency | Dedicated break-glass and post-incident review |

## 6. Assurance and Method Priority Ordering

Not all methods carry the same assurance. Policies must classify methods by phishing resistance, device/channel binding, user verification, replay resistance, factor independence, and credential recovery strength.

### 6.1. Example Grouping

| Group | Examples | Notes |
| --- | --- | --- |
| Phishing-resistant public-key | Passkeys/WebAuthn, FIDO2 security keys | RP/origin bound when properly implemented |
| Certificate/channel-bound | mTLS client certificates, smart cards | Requires proper PKI, hostname, and key validation |
| OTP-based | TOTP, SMS OTP, email OTP | Vulnerable to real-time phishing/relay; not phishing-resistant by default |
| Knowledge-based | Passwords, remote PINs, security questions | Risk of phishing, reuse, or guessing |
| Recovery artifacts | Recovery codes, recovery keys | Single-use/bounded; protect as sensitive credentials |
| Human-assisted recovery | Helpdesk/identity proofing | Requires proofing, approval, audit, and anti-social-engineering |

Do not infer a formal AAL or assurance level from a method's name alone. Assurance depends on the entire enrollment, authenticator, verifier, session, recovery, and policy lifecycle. If an organization adopts a specific assurance standard, map against the exact standard requirements and actual implementation.

### 6.2. Never Automatically Lower Assurance

If an action requires phishing-resistant authentication, any fallback must also satisfy that policy or the action must be restricted. Never allow password/TOTP/email OTP to replace a passkey simply because the user clicks "can't use passkey."

### 6.3. Independence Between Methods

Two backup methods should not share a single point of failure. For example, a passkey on a phone and TOTP on the same phone can both be lost if the phone is lost. A separately stored security key reduces shared failure risk.

## 7. Designing Fallbacks for Passkeys and Security Keys

Passkeys/WebAuthn resist phishing through RP ID/origin binding. Fallbacks must preserve this property when required by policy.

### 7.1. Multiple Registered Passkeys

Users can register:
- A passkey on a personal device;
- A passkey on a second device;
- A backup physical security key;
- Synced passkeys through an organization-approved ecosystem.

Each credential requires a credential ID, public key, status, creation timestamp, appropriate last-used metadata, and a user-recognizable device label. Never store passkey private keys at the RP.

### 7.2. Backup Keys

For privileged accounts, maintaining a separately stored backup key is recommended. Backup keys should be:
- Registered before an incident occurs;
- Tested periodically;
- Tracked with inventory/owner;
- Never shared across multiple people;
- Covered by a revocation process if lost;
- Monitored with alerts upon first use after a long period.

### 7.3. Synced Passkeys

Synced passkeys help users keep signing in across devices, but assurance depends on the sync account, key protection, and platform recovery mechanisms. If the platform account is compromised, an attacker may reach synced passkeys. Include the sync account provider in the threat model.

### 7.4. Never Fall Back to OTP Without Policy Evaluation

If security policy mandates phishing resistance, TOTP or SMS is not an equivalent fallback. Controlled recovery may be used to re-issue a passkey after identity proofing, but the same privileges should not be granted immediately via weak OTP alone.

## 8. Designing Fallbacks for MFA

MFA often combines multiple factors, but their independence and phishing resistance vary.

### 8.1. Registered Backup Factors

Examples:
- A second security key;
- Another passkey;
- A backup TOTP authenticator;
- Recovery codes;
- A hardware token per policy.

Select backup factors according to account risk. For admins, email or SMS should not be the default option merely for convenience.

### 8.2. Recovery Codes

Recovery codes should:
- Have sufficiently high entropy;
- Be displayed only once upon generation;
- Be stored server-side as verifiers/hashes;
- Be single-use;
- Track consumed/revoked state;
- Be rotated upon suspected exposure;
- Never be sent via email or logged;
- Be stored securely off the user's primary device.

If the system generates multiple codes, each code must track its own consumed state. Reject reuse and avoid revealing how many codes remain before proper verification.

### 8.3. TOTP Fallback

TOTP can help when a platform authenticator is unavailable, though codes can be phished/relayed in real time. Where permitted, use it only for actions with appropriate risk; require step-up or limit sessions when policy dictates. Never market TOTP as phishing-resistant.

### 8.4. SMS/Email OTP

SMS and email depend on SIMs, mailboxes, carriers, forwarding, and social engineering resistance. Use them only when accepted by the threat model, with rate limits and recovery controls. For admins or sensitive data, use stronger options.

## 9. Fallbacks for Passwords and Knowledge-Based Credentials

Passwords may serve as a primary or emergency method, but passwords do not provide phishing resistance on their own.

### 9.1. Password Fallback

If an application supports password fallback for passkey accounts:
- Maintain an explicit policy;
- Hash passwords with an appropriate KDF;
- Enforce rate limiting and breached-password controls;
- Require MFA/step-up based on risk;
- Do not leak account state;
- Audit whenever password fallback is used;
- Do not let password fallback authorize actions requiring phishing-resistant authentication.

### 9.2. Never Use Security Questions

Questions such as pet names, schools, or dates of birth are often guessable, searchable online, or obtainable via social engineering. Never use them as a strong-enough fallback for account recovery.

### 9.3. Never Email Temporary Passwords

If a password must be reset, use a one-time recovery transaction with a short TTL, purpose binding, and notification over a verified channel. Never send temporary passwords or shared credentials.

## 10. Fallbacks During Identity Provider Outages

An IdP outage can prevent many applications from authenticating users. A backup IdP can be used, but identity failover is not as simple as swapping a URL.

### 10.1. Pre-Failover Requirements

- Backup IdP is pre-configured and tested;
- Issuer and signing keys are trusted under dedicated configuration;
- Subject mapping is stable and does not rely solely on email;
- Audience/client registrations are aligned;
- Authentication context and MFA policies are equivalent;
- Redirect URIs, `state`, `nonce`, and callbacks are protected;
- Logout, session revocation, and account disable state are synchronized;
- Tenant/organization mappings cannot shift unintentionally;
- Audits record which IdP authenticated the user.

### 10.2. Never Automatically Trust Arbitrary IdPs

Never accept tokens from a new issuer merely because the primary IdP is unresponsive. Trust anchors must be pre-registered, keys verified, and identity mappings intentional.

### 10.3. Subject Mapping

In OIDC, `sub` is typically unique only within an issuer's scope. The `(issuer, subject)` pair is the critical identifier; never automatically link two accounts solely because emails match. Email addresses can change, be recycled, or remain unverified.

### 10.4. Failover May Invalidate Sessions

Sessions created by the primary IdP are not automatically valid on the backup IdP. Re-login may be required. Never skip verification just to keep sessions continuous. If federation/session bridging exists, it requires a dedicated trust contract and testing.

## 11. JWKS, Introspection, and Token Validation During Outages

### 11.1. JWKS Caching

Resource servers can cache public keys fetched from the JWKS endpoint to verify JWTs when the endpoint is temporarily unreachable. Use only keys fetched from a trusted issuer that remain within the cache policy. Never trust a new key solely because the JWT header carries a `kid` or `jku`.

### 11.2. Key Rotation

When an issuer rotates signing keys, verifiers must support overlap and policy-driven JWKS refreshes. If an endpoint outage occurs before a new key is known, tokens signed with the new key may fail verification. Never disable signature validation to preserve availability.

### 11.3. Introspection Outages

For opaque tokens, introspection may be the source for active status. Cache results with bounded TTLs. During an outage:
- Low-risk actions may use valid cached results if policy permits;
- Sensitive actions must fail closed or require re-authentication;
- Never treat all opaque tokens as active simply because the endpoint failed;
- Explicitly record degraded mode and its active duration.

### 11.4. Token Expiry

Never arbitrarily extend `exp` during an IdP outage. If session continuity is needed, design refresh token rotation, grace periods, and sender constraints in advance; do not accept expired tokens simply because the issuer cannot be reached.

## 12. Fallbacks for Certificates and Workload Identities

Certificate-based authentication and workload identities need backup mechanisms to avoid service disruption without skipping peer verification.

### 12.1. Certificate Rotation

When a certificate nears expiration:
- Issue the new certificate before the old one expires;
- Allow a brief, controlled overlap;
- Validate SAN/EKU/identity mappings;
- Verify chains and revocation;
- Retire the old certificate once rollout completes.

If the CA is unavailable, never bypass chain validation or accept untrusted self-signed certificates. Follow approved backup PKI procedures.

### 12.2. Workload Identity

Workloads can obtain short-lived credentials from a platform identity service. During a control plane outage, already-issued unexpired credentials may be used per policy. Never store an indefinite shared static secret as a fallback for all workloads.

### 12.3. Service-to-Service Fallbacks

If service A cannot obtain a token for service B, never forward a user token with a different audience or switch to a shared admin service account. Use only an alternate credential whose audience, scope, actor, and expiry fit the operation.

## 13. Fail-Open, Fail-Closed, and Degraded Modes

The three strategies carry distinct trade-offs.

- **Fail-closed:** deny authentication/operations when required conditions cannot be verified.
- **Fail-open:** allow execution to proceed even when a control cannot be verified.
- **Degraded mode:** permit only a restricted set of functions with defined conditions and duration.

| Scenario | Usually Appropriate Behavior |
| --- | --- |
| Password or passkey cannot be verified | Fail closed |
| IdP outage, public content | May continue without auth |
| IdP outage, reading sensitive data | Fail closed or use tested backup trust path |
| JWKS outage with valid cached keys | May verify per cache policy |
| Introspection outage for privileged action | Fail closed |
| MFA provider outage | Use registered independent authenticator or restrict actions |
| Certificate validation failure | Fail closed |
| Risk engine outage | Approved fallback policy; high-risk actions fail closed |
| Audit pipeline outage | May pause privileged actions if audit cannot be guaranteed |
| Session store outage | Failover store; never bypass session validation |

### 13.1. Classifying by Action

Do not apply one fail mode across the entire application. Consider:
- Data sensitivity;
- Principal privilege level;
- Reversibility of the action;
- Blast radius;
- Existing assurance level;
- Audit capability;
- Outage duration;
- Existence of an alternate trust path.

### 13.2. Bounded Degraded Mode

A degraded mode must define:
- Permitted user groups;
- Permitted endpoints/resources;
- Prohibited actions;
- Minimum assurance;
- Maximum duration;
- Owner and approver;
- Dedicated monitoring;
- Auto-exit conditions and rollback.

Never let degraded mode become a permanent configuration.

## 14. Sessions and Tokens in Fallback Flows

Switching authentication methods must not break the bindings between principal, session, assurance, and action.

### 14.1. Authentication Context

Sessions should retain necessary information such as:
- Principal/subject;
- Issuer and authentication method;
- Authentication time;
- Policy-defined assurance/context;
- Verified tenant context;
- Session version;
- Fallback indicator;
- Risk decision and expiry.

Never store secrets or raw authenticator responses in session metadata.

### 14.2. Session Assurance Never Escalates Automatically

If a user signs in via a lower-assurance fallback method, the session must not inherit the primary method's high-assurance label. High-assurance actions must require step-up via an appropriate method.

### 14.3. Session Rotation

When transitioning from recovery/fallback to a new session:
- Rotate the session identifier;
- Revoke or mark old sessions per policy;
- Check the token family;
- Preserve actor and audit context;
- Re-verify current tenant membership and authorization.

### 14.4. Token Audience and Issuer

Tokens from a backup IdP require issuer/audience trusted by backend configuration. Never skip issuer validation or accept tokens from two issuers via a broad list without explicit subject mapping.

## 15. Tenant Context and Multi-Tenant Fallbacks

In SaaS, a user may belong to multiple tenants. Fallbacks must never auto-select another tenant or reinstate revoked memberships.

### 15.1. Re-Checking Membership

Upon successful fallback login:
- Resolve the tenant from a trusted source;
- Check that the tenant is active;
- Check current membership;
- Check role/action/resource permissions;
- Do not trust stale tenant claims solely because a token is signed;
- Enforce authorization version/freshness policies.

### 15.2. Tenant Switching

When a user switches tenants in degraded mode, verify membership for the new tenant and ensure session/context does not bleed across browser tabs or concurrent requests.

### 15.3. Support Access

Support staff must not use fallbacks to bypass tenant isolation. Support access requires a case, purpose, approval, tenant scope, TTL, and audit.

## 16. Account Recovery and Fallback

When no valid authenticators remain, users require recovery. This is a high-risk target for social engineering.

### 16.1. Recovery Assurance

Recovery may involve:
- Registered backup authenticators;
- Recovery codes;
- Risk-appropriate identity proofing;
- Helpdesk with dual control;
- Cooldown or delayed activation;
- Notifications to verified channels;
- Revocation of lost credentials and sessions.

Recovery methods must be evaluated by actual assurance. Never use a weak email channel to recover admin privileges if login policy mandates phishing-resistant authenticators.

### 16.2. Never Verify Solely with Public Information

Names, dates of birth, job titles, phone numbers, or publicly available data are insufficient to prove account ownership. Helpdesks require independent verification procedures and anti-social-engineering controls.

### 16.3. Recovery Holds and Notifications

For high-risk changes, apply a waiting period before new credentials can perform sensitive actions. Send notifications to verified channels and provide a way to report uninitiated requests.

### 16.4. Post-Recovery

- Revoke lost or suspected compromised credentials;
- Revoke old sessions/tokens per policy;
- Enroll new authenticators;
- Check email/phone/IdP linkages;
- Check roles and memberships;
- Monitor for anomalous behavior;
- Record complete audits.

## 17. Break-Glass Authentication

Break-glass is an emergency access path when the normal identity system cannot operate. It carries a large blast radius and must be managed as a special control.

### 17.1. Principles

- Dedicated accounts, never regular personal accounts;
- Explicitly designated authorized operators;
- Credentials independent of the outaged system;
- Strong protection and secure custody;
- Minimal scope, short duration;
- Dual control/approval where appropriate;
- Immediate alerting upon use;
- Independent auditing and post-incident review;
- Periodic drills.

### 17.2. Never Share Credentials

Never share an admin password in chat or internal docs. Break-glass credentials must be issued to identified individuals/devices with checkout tracking, rotation, and attribution.

### 17.3. Post-Use Procedure

After an incident:
1. Verify who used it and why;
2. Review every action and resource accessed;
3. Revoke or rotate the credentials;
4. Terminate sessions and tokens;
5. Restore normal authentication configuration;
6. Inspect for unauthorized modifications;
7. Document a post-incident review and update runbooks.

## 18. Policy Matrix for Fallbacks

A policy matrix prevents ad-hoc decisions during outages.

| Principal/Action | Primary Method | Permitted Fallback | Not Permitted |
| --- | --- | --- | --- |
| Regular user, low-sensitivity content | Passkey or password + MFA per policy | Second registered authenticator | Bypassing all verification |
| User accessing personal data | Passkey/MFA | Backup authenticator meeting policy | Email alone if policy requires MFA |
| Admin portal | Phishing-resistant MFA | Backup security key or approved break-glass | SMS/email OTP granting the same privileges |
| Add/remove credentials | Re-authentication + step-up | Backup phishing-resistant authenticator | New recovery factor authenticating itself |
| Workload service | Short-lived workload identity | Pre-issued unexpired backup credential | Shared static admin secret |
| Certificate client | mTLS certificate | Second certificate from trusted PKI | Skipping chain/hostname validation |
| IdP outage | Primary federation | Pre-trusted/mapped backup IdP | Accepting arbitrary issuers |
| Helpdesk recovery | Identity proofing + approval | Dual-control procedure | Public personal info alone |
| Break-glass | Normal auth unavailable | Managed emergency credential | Unlogged or non-expiring bypass |

This matrix is an example. Organizations must define policies aligned with their threat model, data, assurance standards, and operational capabilities.

## 19. Pseudocode for Safe Fallback Selection

~~~text
authenticate_with_fallback(request):
    principal = resolve_principal(request)
    require principal_is_eligible(principal)

    policy = load_authentication_policy(
        principal = principal,
        action = request.action,
        tenant = resolve_verified_tenant(request)
    )

    primary_result = try_primary_authenticator(request, policy)

    if primary_result.success:
        return create_session(
            principal = principal,
            assurance = primary_result.assurance,
            method = primary_result.method,
            fallback_used = false
        )

    if not primary_result.is_temporary_unavailability:
        return deny_with_generic_response()

    candidates = registered_fallback_authenticators(principal)

    for candidate in policy.allowed_fallbacks:
        if candidate not in candidates:
            continue
        if not candidate_meets_required_assurance(candidate, policy):
            continue
        if candidate_is_revoked_or_expired(candidate):
            continue

        result = verify_fallback(candidate, request)
        if result.success:
            recheck_account_membership_and_risk(principal, request)
            return create_session(
                principal = principal,
                assurance = result.assurance,
                method = result.method,
                fallback_used = true
            )

    return start_controlled_recovery_or_deny()
~~~

This pseudocode illustrates policy flow only. Production implementations require transaction binding, challenge freshness, replay protection, rate limiting, atomic consumption, auditing, race handling, and assurance checks per organizational standards. Never let a client-declared candidate dictate policy.

## 20. Pseudocode for Controlled IdP Failover

~~~text
authenticate_via_federation(request):
    primary = configured_primary_idp()
    result = call_idp(primary, request)

    if result.success:
        return validate_federated_result(
            result,
            expected_issuer = primary.issuer,
            expected_audience = configured_audience
        )

    if not outage_policy_allows_failover(result.error):
        return deny_or_degraded_mode()

    backup = configured_backup_idp()
    require backup.is_pre_registered
    require backup.issuer in trusted_issuer_allowlist

    backup_result = call_idp(backup, request)
    require backup_result.success

    claims = validate_federated_result(
        backup_result,
        expected_issuer = backup.issuer,
        expected_audience = configured_audience
    )

    principal = map_subject_by_issuer_and_subject(claims.issuer, claims.sub)
    require principal exists
    require principal_is_active(principal)
    require required_authentication_context(claims, policy)

    audit_idp_failover(
        principal = principal,
        primary_issuer = primary.issuer,
        backup_issuer = backup.issuer
    )

    return issue_limited_session_if_policy_allows(principal, claims)
~~~

Never auto-link principals by matching email addresses. Tokens must pass signature, issuer, audience, expiry, flow-appropriate `nonce`/`state`, and authentication context validation. Backup IdPs must be tested before an outage occurs.

## 21. Architecture Example: Multi-Tenant Learning Service

A learning platform operates portals for students, instructors, and administrators. Passkeys are the preferred method; some accounts have backup security keys. The primary identity provider uses OIDC. Backend services verify access tokens and tenant membership.

### 21.1. Regular Users

1. The user tries the passkey on their primary device.
2. If the authenticator is unavailable due to a device issue, the UI presents another registered security key or passkey.
3. The backend verifies the assertion against the exact RP ID/origin and challenge.
4. The session records `method`, `auth_time`, and `fallback_used`.
5. If no valid authenticators remain, the recovery policy starts.

### 21.2. Instructors Accessing Gradebooks

If the primary IdP suffers an outage:
- Fail over to a pre-trusted and mapped backup IdP;
- The backend verifies tokens from the backup issuer;
- Class membership and ownership are still checked;
- If current permissions cannot be verified, deny editing/exporting gradebooks;
- Viewing public materials or non-sensitive content may be allowed.

### 21.3. Administrators

Admins require phishing-resistant authentication. If the primary passkey fails, use a second security key. If neither is available, break-glass requires approval and alerting; email OTP must never grant equivalent admin access.

## 22. Testing Fallbacks and Failover

Test in staging using test accounts, IdPs, authenticators, and provider sandboxes. Never deliberately cause production outages or attempt bypasses on real accounts.

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Primary success | Primary authenticator works | Normal login per policy |
| Backup authenticator | Registered backup key | Accepted if assurance is met |
| Unknown fallback | Client submits unregistered factor type | Rejected |
| Revoked backup | Revoked backup credential | Rejected |
| Expired recovery code | Expired/used code | Rejected |
| Recovery code replay | Reusing a code a second time | Rejected and event logged |
| Passkey outage | Platform authenticator unavailable | Display only registered fallbacks |
| Downgrade | Admin passkey fails, tries SMS OTP | Rejected if policy mandates phishing resistance |
| TOTP relay risk | TOTP used in phishing-resistant flow | Not treated as equivalent to passkey |
| MFA provider outage | Provider times out | Use registered independent factor or degraded policy |
| Primary IdP outage | Primary unresponsive | Fail over only to trusted backup issuer |
| Unknown issuer | Token from unregistered issuer | Rejected |
| Subject collision | Matching email across two IdPs | No automatic account linking |
| Wrong audience | Backup token issued for another resource | Rejected |
| Invalid signature | Unverifiable token | Rejected |
| JWKS outage | Cached keys remain valid | Verify only with trusted keys per cache policy |
| Unknown signing key | New `kid` while JWKS unreachable | Rejected; do not disable signature validation |
| Introspection outage | Privileged action needs active state | Fail closed or follow approved policy |
| Expired access token | Prolonged IdP outage | Do not extend `exp` |
| Certificate expiry | mTLS certificate expired | Rotate/re-issue; do not skip validation |
| Workload outage | Cannot mint new short-lived credentials | Use unexpired credentials per policy or halt workload |
| Session store outage | Cannot read sessions | Failover store; never accept unverified sessions |
| Tenant switching | Fallback session switches tenant | Re-resolve membership and resource scope |
| Recovery | No authenticators left | Transition to controlled recovery, no bypass |
| Break-glass | Emergency credential used | Alert, audit, scope/TTL, and post-use rotation |
| Notification | Fallback/recovery activated | Notify via verified channel |
| Concurrent requests | Two fallback flows consume same recovery code | Only one transaction succeeds |
| Rollback | Primary provider recovers | Return to normal policy, exit degraded mode |
| Audit | Fallback succeeds/fails | Record `method`, `reason`, `issuer`, `actor`, and `policy version` |
| Privacy | Alert/log generated | Contains no passwords, OTPs, tokens, or private keys |

### 22.1. Security Invariants

- Fallbacks use only pre-registered authenticators or approved trust paths;
- Session assurance reflects the actual method used;
- Actions requiring phishing resistance never drop to weak OTPs/passwords;
- Fallbacks never bypass account state, membership, tenant, or resource authorization;
- Challenges/recovery artifacts enforce purpose, TTL, replay protection, and one-time consumption;
- IdP failover uses only pre-configured issuers, keys, and subject mappings;
- Never accept wrong-issuer/wrong-audience tokens or skip signature validation;
- Degraded modes define scope, owner, TTL, monitoring, and rollback;
- Break-glass is audited and reviewed after use.

## 23. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Weaker fallback keeps full privileges | Authentication downgrade | Assurance-aware policies and action restrictions |
| Showing email OTP after passkey fails | Attackers force the weak path | Allow only registered, policy-compliant fallbacks |
| Treating recovery as everyday fallback | Recovery becomes a bypass | Separate recovery, proofing, and approval |
| Untested backup IdP | Broken mappings or token trust | Pre-register issuers, audiences, keys, and test |
| Linking accounts by email | Account takeover/collision | Map by `issuer + subject` and proofing |
| Accepting unverified tokens during JWKS outage | Forged tokens | Use only trusted cached keys; fail closed if needed |
| Extending tokens during outages | Overly long-lived sessions | TTL, refresh policies, and bounded degraded mode |
| Shared static secret for workloads | Large blast radius and poor attribution | Workload identity and short-lived credentials |
| Skipping certificate validation | Workload impersonation | PKI validation and rotation |
| Not rotating sessions after recovery | Attacker session stays alive | Revoke/rotate sessions and token families |
| Unaudited fallbacks | Unknown who used emergency paths | Audit `method`, `actor`, `reason`, and `policy` |
| Non-expiring break-glass | Emergency account becomes a backdoor | TTL, checkout, rotation, and review |
| Degraded mode never turns off | Prolonged assurance reduction | Expiry, owner, and rollback |
| Using IP as identity | Misidentifying callers | Workload identity and mTLS |
| Not checking tenant after failover | Cross-tenant access | Current membership/resource checks |

## 24. Production Checklist

1. **Inventory:** Are primary authenticators, backup authenticators, IdPs, and dependencies cataloged?
2. **Policy:** Are fallbacks specified per principal, action, tenant, and assurance?
3. **Registration:** Are backup authenticators registered and verified before incidents?
4. **Independence:** Do backups avoid sharing single points of failure with primaries?
5. **Phishing resistance:** Do actions requiring phishing resistance have equivalent fallbacks?
6. **Recovery:** Is recovery separated from fallback and gated by proofing/approval?
7. **Recovery artifacts:** Do codes enforce entropy, hashing, TTL, one-time use, and rotation?
8. **IdP failover:** Have issuers, keys, audiences, subject mappings, and auth contexts been tested?
9. **Tokens:** Do JWKS/introspection outages have explicit cache policies and fail modes?
10. **Certificates:** Are PKI rotation, trust anchors, expiry, and revocation protected?
11. **Workloads:** Do service identities avoid falling back to broad shared secrets?
12. **Sessions:** Are fallback indicators, assurance, issuer, `auth_time`, and session rotation managed?
13. **Authorization:** Are tenant membership, resource ownership, and roles re-checked?
14. **Degraded mode:** Are scope, endpoints, TTL, owner, approval, monitoring, and rollback defined?
15. **Break-glass:** Are dedicated accounts, independent credentials, dual control, alerting, and post-use review in place?
16. **Abuse protection:** Are rate limits, replay protection, and anti-recovery-spam controls active?
17. **Privacy:** Are notifications/logs free of tokens, OTPs, recovery codes, or secrets?
18. **Observability:** Are there metrics for fallback success/failure, downgrade attempts, provider outages, and recovery?
19. **Testing:** Have primary failures, backups, unknown factors, replays, wrong issuer/audience, and rollbacks been tested?
20. **Governance:** Are owners, runbooks, review dates, and periodic drills established?

## 25. Scenario Exercise

An organization uses passkeys as the primary login method for administrators. When passkeys fail, the login page automatically offers an option to receive an OTP via email. The administrator's email is protected by a password and SMS. The primary IdP experiences an outage, so the application accepts tokens from a second IdP based on the `email` claim without subject mapping. The backend preserves existing sessions after recovery completes. Operators share a single break-glass account with no TTL.

**Tasks:**

1. Identify at least **eight risks** across fallback, IdP failover, recovery, and session lifecycle.
2. Design separate fallback policies for regular users, instructors, and admins.
3. Specify independent backup authenticators for admins and pre-incident enrollment.
4. Design IdP failover with explicit issuer, audience, keys, and subject mapping.
5. Propose a recovery flow with proofing, approval, notification, and revocation of old credentials.
6. Specify which sessions/tokens must be revoked after recovery.
7. Design break-glass accounts with scope, owner, TTL, dual control, and auditing.
8. Write tests for downgrade, unknown issuer, subject collision, recovery replay, and degraded-mode expiry.

**Reference Hints:** Email OTP is not equivalent to passkeys; accounts must not be linked by email alone; backup IdPs must be pre-trusted; recovery must re-establish assurance; old sessions must be handled; break-glass requires owners, expiry, rotation, and review.

## 26. Key Takeaways

- **Fallback authentication** maintains authentication capability when primary methods or dependencies fail, but must obey security policies.
- Fallback, retry, failover, recovery, and break-glass are distinct concepts.
- Backup methods must be pre-registered or pre-trusted, provide appropriate assurance, and be tested.
- Never downgrade from phishing-resistant authentication to weaker SMS/email/TOTP for actions with the same assurance requirement.
- IdP failover requires pre-configured issuer, signing keys, audience, subject mapping, and authentication context.
- JWKS/introspection outages are never a reason to skip signature, issuer, audience, or expiry validation.
- Sessions must record the actual method used without inflating assurance; recovery must handle old sessions/tokens.
- Tenant membership, resource ownership, and authorization must be re-verified after fallback.
- Degraded modes require scope, TTL, owner, approval, monitoring, and rollback.
- Break-glass is a separate emergency workflow with independent credentials, auditing, rotation, and post-use review.

Fallback authentication is safe when **service continues within defined boundaries, while every alternative path still proves the right principal, preserves action-level assurance, and maintains auditing/revocation capabilities**. When adequate verification is impossible, controlled denial is a deliberate availability decision to protect accounts and data.
