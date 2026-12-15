# Configuration review — Security configuration review for authentication systems

A team deploys a new identity provider and enables OIDC login for an internal application. The initial configuration uses wildcard redirect URIs, long-lived refresh tokens, cookies missing `SameSite`, MFA required only for a small group of admins, and a service account with read access to all production secrets. These settings are copied across multiple environments. After one change, a staging application starts accepting production tokens, and a legacy endpoint continues accepting logged-out sessions.

**Configuration review** is the systematic inspection of settings across authentication components and their dependencies to identify misconfigurations, overly broad permissions, unclear trust boundaries, disabled safeguards, or behaviors misaligned with the threat model. The review must examine the actual running configuration, configuration sources, deployment methods, exceptions, modification permissions, and test evidence.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson equips learners to review configurations for identity providers, passwords, MFA, passkeys, OAuth/OIDC, tokens, sessions, cookies, API authentication, certificates, workload identities, secret managers, and auditing. Learners will know how to establish baselines, classify risks, detect environment drift, evaluate changes, automate testing, and build remediation plans. The goal is to ensure running configurations enforce authentication policies and reduce opportunities for phishing, replay, session theft, privilege abuse, and account takeover.

## 1. What problems does a configuration review solve?

A system may use strong algorithms yet remain vulnerable due to misconfiguration. Examples:

- An OIDC client accepts wildcard redirect URIs or open redirects.
- A native app embeds a client secret in its binary and omits PKCE.
- Refresh tokens live too long, lack rotation, or lack reuse detection.
- Session cookies lack `Secure`, `HttpOnly`, or appropriate `SameSite` flags.
- MFA is not required for sensitive actions, or recovery flows are weaker than login.
- Passkey registration does not enforce user verification per policy.
- APIs accept tokens with the wrong audience or issuer.
- Certificate validation skips hostname, expiry, or chain validation.
- A workload identity can obtain production tokens from a staging environment.
- Secret manager policies grant read access to an entire namespace.
- Audit logs record raw tokens or lack retention/integrity.

Configuration review identifies discrepancies between **security intent**, **approved configuration**, and **actual configuration**. It is not just reading YAML files or admin screens; it requires inspecting runtime behavior, framework defaults, cloud/platform permissions, reverse proxies, and downstream resource servers.

### 1.1. Review Questions

1. Which components authenticate users, clients, or workloads?
2. Which factors and trust anchors verify each principal?
3. Are redirects, issuers, audiences, origins, RP IDs, and certificate identities strictly constrained?
4. Do tokens/sessions have appropriate lifetimes, rotation, revocation, and bindings?
5. Do permissions for reading secrets, managing keys, and modifying policies follow least privilege?
6. Do dev, staging, and production isolate identities, keys, endpoints, and data?
7. Who approves, deploys, and tests configuration changes?
8. Is there runtime evidence proving the configuration behaves as intended?
9. Do exceptions have an owner, scope, expiry, and removal plan?
10. If misconfigured, what are the blast radius and rollback path?

## 2. Review Scope and Boundaries

A review should start from end-to-end authentication flows rather than inspecting individual products in isolation.

~~~mermaid
flowchart LR
    U[User / workload] --> C[Client app]
    C --> I[Identity provider]
    I --> T[Token endpoint]
    T --> G[API gateway]
    G --> R[Resource server]
    C --> S[Session / cookie]
    R --> K[KMS / secret manager]
    I --> A[Audit / monitoring]
    T --> A
    G --> A
    R --> A
~~~

### 2.1. Components to Inspect

| Component | Critical Configuration |
| --- | --- |
| Identity provider | Password policy, MFA, passkeys, recovery, sessions, federation |
| OAuth/OIDC client | Client type, redirect URIs, PKCE, grants, scopes, token policy |
| Authorization server | Issuer, signing keys, audience, token lifetime, refresh rotation |
| Browser/web app | Cookies, CSRF, CORS, origins, CSP, referrer, and cache policies |
| Mobile app | External user-agent, callback URIs, App Links/Universal Links, secure storage |
| API gateway/resource server | Issuer/audience validation, scopes, authorization, rate limits |
| PKI/mTLS | Trust store, SAN, EKU, expiry, revocation, key protection |
| Workload identity | Issuer, subject, audience, attestation, service account scopes |
| Secret manager/KMS | Authentication, policies, key boundaries, rotation, audit |
| Logging/SIEM | Event coverage, redaction, retention, integrity, and alerts |
| Platform/network | TLS, proxy headers, DNS, egress, service mesh, and environment isolation |
| CI/CD/IaC | State source, approvals, secret injection, drift, and deployment identity |

### 2.2. What Configuration Review Does Not Replace

- Penetration testing verifies actual exploitability within an authorized scope.
- Code review inspects logic and implementation.
- Threat modeling identifies assets, attacker capabilities, and trust boundaries.
- Compliance audits assess requirements against specific standards/regulations.
- Operational readiness reviews assess operability, backups, and incident response.

A configuration review can uncover issues requiring those activities for verification. Never conclude “secure” simply because configuration checkboxes are enabled.

## 3. Preparation: Inventory, Owners, and Authoritative Sources

Before inspecting settings, build an inventory so you know what is under review.

### 3.1. Configuration Inventory

Each component should document:

- Service name, owner, and technical contact.
- Environment, tenant, region, and deployment ID.
- Component/version, framework, and identity provider.
- Associated principals/clients/workloads.
- Endpoints, issuers, audiences, redirect URIs, and trust domains.
- Config sources: IaC, Git, config service, admin console, or runtime secrets.
- Policy version, last change, and approver.
- Data classification and privilege level.
- Dependencies on KMS, secret manager, PKI, gateway, and logging.

### 3.2. Source of Truth

Establish the approved configuration source for each setting type:

- Infrastructure as Code for networks, cloud resources, and service policies.
- Version-controlled configuration for apps and gateways.
- Identity provider configuration exports/APIs with restricted access.
- Policy-as-code for authorization and workload identity.
- Secret manager for secret values, versions, and access policies.
- Certificate management/PKI for issuance and trust configuration.

Do not treat a file in Git as the source of truth if runtime allows admin console overrides. Document the precedence among environment variables, config files, remote configs, databases, feature flags, and admin UIs.

### 3.3. Environment Baselines

Dev, staging, and production may share patterns but must isolate:

- Client IDs and redirect URIs.
- Issuers/tenants and signing keys.
- Certificates and trust bundles.
- Workload identity subjects/audiences.
- Secret paths and KMS keys.
- Cookie domains and allowed origins.
- API endpoints, scopes, and data boundaries.
- CI/CD deployment identities.

Do not allow staging tokens or credentials to be accepted in production. Never use production signing keys in test environments just to save configuration effort.

## 4. Classifying Configuration by Risk Level

Not all settings carry the same impact. Classification can follow:

| Level | Examples | Review Approach |
| --- | --- | --- |
| Critical | Signing keys, issuer trust, redirect URIs, admin roles, recovery overrides | Dual review, mandatory tests, audit, and rollback plan |
| High | MFA policy, token lifetimes, session revocation, certificate trust | Owner + security review, runtime evidence |
| Medium | Rate limits, cookie lifetimes, logging coverage, cache TTLs | Change-based review and periodic testing |
| Low | Metadata/labels, non-sensitive display settings | Owner review and config validation |

Risk depends on context. A cookie setting can be critical if it protects an admin session; a scope can be high if it accesses sensitive data. Document rationale and impact rather than relying solely on field names.

## 5. Reviewing Identity Provider and Account Policies

### 5.1. Issuer and Tenant Boundaries

- Issuer URLs must be exact and stable.
- Clients trust only registered issuers; do not accept arbitrary issuer inputs.
- Separate tenants and environments; avoid accidentally using test tenants in production.
- Check signing key/JWKS trust and key rotation.
- Verify discovery metadata is fetched from trusted endpoints.
- Reject lookalike issuers or attacker-controlled hosts.

### 5.2. Account Lifecycle

- Inspect provisioning/deprovisioning and group/role synchronization.
- Departing accounts must be disabled and have sessions/credentials revoked within SLA.
- Dormant accounts require dedicated policies.
- Shared accounts should be restricted, with clear owners and per-actor auditing if they remain.
- Privileged accounts must be separated from standard accounts where policy requires.
- Role/group mappings must allowlist claims and trusted sources.
- Do not automatically grant roles based on email domains or client-controlled claims.

### 5.3. Account Lockout and Anti-Abuse

- Rate-limit by account, source, device, and client.
- Defend against brute force, password spraying, and credential stuffing.
- Lockouts must not allow account DoS via intentional failed logins.
- Implement progressive delays, risk-based challenges, or bot defenses.
- Error messages must not reveal whether an account exists.
- Support unlocks must require identity verification and audit logging.

## 6. Password and Password Reset Configuration

### 6.1. Password Verifiers

- Store passwords using dedicated password hashing functions such as Argon2id, scrypt, or bcrypt with unique salts.
- Select cost parameters based on operational capacity and threat model.
- Do not use plain SHA-256 or reversible encryption to store passwords.
- If a pepper is used, protect it separately in a KMS/secret manager.
- Maintain a process to upgrade cost parameters and rehash upon user login.
- Never log passwords or request bodies containing passwords.

### 6.2. Password Policy

- Minimum and maximum lengths must be appropriate; avoid silent truncation.
- Block common, breached, and easily guessed passwords.
- Allow password managers and pasting.
- Do not force periodic password rotation without signs of compromise or specific requirements.
- Verify consistent encoding, Unicode normalization, and password comparison.
- Error messages must not leak account enumeration.

### 6.3. Reset and Recovery

- Reset tokens must have high entropy, single-use semantics, and short TTLs.
- Tokens are stored server-side as hashes or secure references.
- Reset links use HTTPS, host allowlists, and do not accept arbitrary redirects.
- Successful resets must handle existing sessions/tokens per policy.
- Recovery contact changes require notifications and delays/step-up for high risk.
- Do not use weak security questions as the sole factor.
- Support-assisted resets must enforce identity proofing and audit logging.

### 6.4. Password Checklist

| Check | Expected Evidence |
| --- | --- |
| Password hashing | Algorithm/cost/salt policy confirmed |
| Breached password screening | Service/rules and fail behavior documented |
| Rate limits | Account/source burst and distributed pattern tests |
| Enumeration resistance | Response body/status/timing do not distinguish accounts |
| Reset tokens | TTL, one-time use, secure storage, and invalidation tests |
| Password change | Session/recovery policy and audit events |
| Logging | Canary passwords do not appear in logs/traces |

## 7. MFA, Passkeys, and Authentication Assurance

### 7.1. MFA Policy

- Define which accounts/roles/actions require MFA.
- Privileged actions require risk-appropriate step-up.
- Do not treat two factors on the same device/source as independent by default.
- Enforce attempt limits on OTP/push challenges.
- Prevent push fatigue and require clear user context.
- Factor enrollment/removal requires current authentication or strong recovery.
- Recovery codes are single-use, stored securely, and audited when used.
- Support-initiated factor resets require approval and identity proofing.

### 7.2. Passkeys/WebAuthn

- RP ID and allowed origins are configured accurately.
- Challenges are random, time-limited, and bound to transactions.
- Server validates `clientData` origin, RP ID hash, challenge, and signature.
- User verification requirements match policy.
- Credential IDs are bound to the right account with lifecycle tracking.
- Attestation policy is chosen intentionally; avoid unnecessary attestation requirements.
- Backup/sync eligibility is handled per threat model.
- Credential removal, renaming, and recovery are audited.

Do not assume passkeys are secure merely because the UI displays “biometric.” Verify the WebAuthn protocol and RP/origin settings on the server.

### 7.3. Authentication Assurance

Define assurance by action and risk:

- Normal login may accept a current session if still valid.
- Changing recovery contacts requires reauthentication.
- Adding a factor or passkey requires strong authentication and notification.
- Exporting sensitive data or modifying payments may require step-up.
- Privileged configuration changes may require phishing-resistant factors and dual approval.

Assurance must rely on verified methods and context, not a self-asserted claim from the client.

## 8. OAuth 2.0 and OpenID Connect Configuration

### 8.1. Client Types and Grants

- Native apps and browser-based public clients use Authorization Code + PKCE.
- Confidential clients keep secrets/keys in server-side secure storage.
- Do not use the implicit flow for new applications.
- Do not use the Resource Owner Password Credentials grant for new designs.
- Enable only the grants required by the client.
- Client credentials are used only for machine-to-machine flows with appropriate workload identities/credentials.
- Use sender-constrained tokens where risk and platforms support them.

### 8.2. Redirect URIs

- Exact-match redirect URIs per client registration.
- Do not use broad host/path wildcards.
- Do not allow redirects to arbitrary user/client-specified domains.
- Validate scheme, host, port, path, and query per profile.
- Native apps should prefer claimed HTTPS App Links/Universal Links where appropriate; custom schemes must be protected by PKCE.
- Do not use open redirects as callbacks.
- Separate dev/staging/prod redirect URIs.

### 8.3. PKCE, State, and Nonce

- Require PKCE `S256` for native/public clients.
- `state` is random, transaction-bound, single-use, and time-limited.
- OIDC `nonce` is generated and verified in the ID token.
- Do not reuse `state`/`nonce` across transactions.
- Callbacks must be bound to the right client, issuer, and transaction.
- Handle error callbacks with `state` and do not render error text as trusted HTML.

### 8.4. Issuer, Audience, and Token Claims

- APIs accept only configured issuers.
- Audience must match the resource server.
- Validate signature, allowed algorithms, key ID, expiry, and not-before.
- Validate authorized party/client when required by the profile.
- Perform scope/role/tenant mapping server-side.
- Do not trust tokens from other issuers merely because the signature is valid.
- Do not accept `alg=none` or algorithm downgrades.
- Do not fetch arbitrary key URLs from token headers.

### 8.5. Scope and Consent

- Minimal scopes per use case.
- Separate read/write/admin scopes.
- Consents and delegated grants have owners, clients, and expiry/reviews.
- Do not automatically grant broad permissions via default scopes.
- Review `offline_access`/refresh token scopes.
- Revoke grants when a client no longer needs them or is compromised.

## 9. Token Lifetime, Refresh Rotation, and Revocation

### 9.1. Access Tokens

- Lifetimes aligned with sensitivity and revocation capability.
- Specific audiences; do not share one token across unrelated resources.
- Minimal scopes.
- Signing keys and JWKS rotation have reasonable overlap.
- Resource servers validate issuer/audience/signature/expiry.
- Do not log raw JWTs or opaque tokens.

### 9.2. Refresh Tokens

- Stored on client/server in appropriate secure storage.
- Rotation and reuse detection enabled if supported by the authorization server.
- Token families have references for revocation and auditing.
- TTL, absolute lifetime, and inactivity timeout are defined.
- Logout/password reset/credential compromise have clear revocation policies.
- Handle concurrency/retries so legitimate concurrent use is not misclassified as theft.

### 9.3. Revocation Propagation

Review the entire path:

1. Identity provider marks the principal/session/token family revoked.
2. Authorization server stops refreshing or exchanging.
3. Introspection/caches update.
4. Gateway/resource servers receive denies or check state.
5. Downstream sessions/tokens are invalidated.
6. Mobile/web clients clear local credentials.

If JWTs are verified offline, revoking at the IdP may not immediately invalidate tokens. Use short lifetimes, denylists, introspection, subject versions, or gateway policies based on risk. Document propagation SLAs and test in practice.

## 10. Session and Browser Cookie Configuration

### 10.1. Session Lifecycle

- Session IDs have sufficient entropy and rotate after login/step-up/privilege changes.
- Idle timeouts and absolute timeouts match sensitivity.
- Server-side revocation on logout, recovery, or compromise.
- Limit concurrent sessions per policy.
- Device binding where threat model and UX align.
- Do not place session IDs in URLs.
- Avoid session fixation-prone flows.
- Reauthenticate before sensitive actions.

### 10.2. Cookie Flags

For session cookies:

- `Secure`: sent only over HTTPS.
- `HttpOnly`: inaccessible to JavaScript.
- `SameSite`: select `Lax`/`Strict`/`None` per flow; `None` requires `Secure`.
- `Path` and `Domain`: narrowest possible scope.
- `__Host-` prefix where appropriate: `Secure`, `Path=/`, and no `Domain`.
- `Max-Age`/`Expires`: aligned with session lifecycle.

Cookie flags do not replace CSRF protection or XSS prevention. Review callbacks/cross-site POSTs and embedded flows to select the right `SameSite` setting.

### 10.3. CSRF, CORS, and Origin

- CSRF tokens or suitable anti-CSRF mechanisms for cookie-authenticated state changes.
- Exact CORS origin allowlists; do not reflect arbitrary `Origin` headers.
- Do not combine wildcard origins with credentials.
- Check `Origin`/`Referer` per policy where appropriate.
- Do not treat CORS as authorization; servers still check user and resource permissions.
- CSP, frame policies, and referrer policies help reduce the attack surface.

## 11. API Authentication and Authorization Configuration

- Choose auth mechanisms per client: OAuth access tokens, mTLS, signed requests, or workload identities.
- Validate issuer, audience, expiry, signature, and key rotation.
- Enforce scope/role/tenant/object authorization at the resource server.
- Do not trust client-supplied user ID, role, or tenant headers.
- Rate-limit login, token endpoints, and sensitive APIs.
- Distinguish `401` authentication failure from `403` authorization denial per semantics.
- Prevent health/debug endpoints from exposing tokens/config.
- Use request signing or sender-constrained tokens when replay protection is required.
- Idempotency keys and replay windows must be defined for operations with side effects.
- Do not record `Authorization` headers or raw credentials in access logs.

### 11.1. Multi-Tenant Boundaries

Tenants must be derived from verified claims/identities and cross-checked against resource ownership. Do not let clients supply a tenant ID and use it directly as authorization context. Review cache keys, database row-level policies, and background jobs to prevent cross-tenant mix-ups.

## 12. Certificates, mTLS, and Key Management

### 12.1. Certificate Validation

- Validate chains to configured trust anchors.
- Check validity periods and clocks.
- Verify SAN/hostname or URI identity matches the expected service.
- Check appropriate EKU/key usage.
- Maintain revocation/OCSP/CRL policies or short-lived certificates.
- Do not bypass validation upon encountering self-signed certs or chain errors.
- Trust stores contain only necessary CAs; review CA additions/removals.

### 12.2. mTLS

- Client certificates map to specific workload identities.
- Do not share a common subject DN across multiple workloads if accountability is needed.
- Gateways pass identity downstream over trusted channels; do not trust client-sent headers.
- Certificate rotation includes overlap and consumer verification.
- Revocation propagation to service mesh/gateways is measured and tested.

### 12.3. Private Keys

- Prefer KMS/HSM or hardware-backed storage.
- Do not embed private keys in images, source code, or logs.
- Separate permissions for key admins, signers, and auditors.
- Rotation, backup, and recovery require approval.
- Audit sign/decrypt operations and key policy changes.

## 13. Workload Identity and Service Authentication

- Isolate identities by service, namespace, environment, and workload.
- Audience/subject/issuer in federation trust policies must be exact.
- Tokens have short TTLs and minimal scopes.
- Avoid using default service accounts unnecessarily.
- Kubernetes projected tokens have appropriate audiences/expiry.
- RBAC accounts for permissions to create pods, exec, modify service accounts, and read secrets.
- CI/CD federation restricts repository, branch, workflow, and environment.
- mTLS/SPIFFE identities map to the proper trust domain.
- Workload termination revokes credentials/leases within SLA.
- Avoid shared static secrets as long-term bootstraps when platform identity is available.

## 14. Secret Manager and Credential Storage

- Workloads authenticate before reading secrets.
- Policies bind principal, path, action, version, and environment.
- Avoid broad wildcards.
- Envelope encryption uses DEKs/KEKs and appropriate KMS/HSMs.
- Secret values are absent from source, images, build artifacts, and command lines.
- Runtime injection and caches have TTLs/versions.
- Rotation covers overlap, consumer adoption, and old secret revocation.
- Dynamic credentials have leases/revocation if supported upstream.
- Audit read/write/rotate/revoke without logging plaintext.
- Backups and key recovery are tested.

## 15. Logging, Monitoring, and Audit Configuration

- Event schemas include actor, subject, action, resource, outcome, and timestamp.
- Record authentication, factor, token, session, recovery, key, and policy lifecycles.
- Producers are authenticated; clients cannot self-assert actors.
- Do not log passwords, OTPs, recovery codes, tokens, cookies, or private keys.
- Include `event_time` and `observed_time`, plus request/trace/session references.
- Audit stores are append-only/tamper-evident per risk.
- Separate roles for producers, storage admins, key admins, retention admins, and auditors.
- Alert on policy changes, admin actions, factor resets, token reuse, and anomalous secret reads.
- Monitor event loss, ingestion lag, and schema drift.
- Retention, privacy, and export access are defined.

## 16. TLS, Proxies, and Network Boundaries

- TLS version/cipher policies align with current organizational baselines.
- Certificate hostname validation is enabled on clients.
- Never disable TLS verification in production.
- Reverse proxies trust forwarded headers only from configured proxies.
- Redirect/issuer hosts cannot be influenced by untrusted `Host` headers.
- Admin endpoints restrict network and identity access.
- Egress from IdPs, token services, and secret managers is controlled.
- DNS and service discovery prevent attackers from redirecting trust endpoints.
- Service-to-service channels use mTLS/workload identity where appropriate.
- Network segmentation does not replace authentication/authorization.

## 17. Configuration as Code and Change Management

### 17.1. Change Review

Every security-sensitive change should have:

- Owner and purpose.
- Threat/risk rationale.
- Config diff and policy version.
- Environment and blast radius.
- Peer/security approval commensurate with risk.
- Automated tests and runtime validation.
- Rollback plan and rollback triggers.
- Deployment identity and audit event.

Do not deploy changes to redirect URIs, issuer trust, signing keys, MFA policies, or admin roles via un-audited console actions without a change record.

### 17.2. IaC and Policy-as-Code

Store non-sensitive configurations in version control, review diffs, and validate with linters/policy engines. Secret values stay in the secret manager. Pipelines need dedicated identities and per-environment permissions; never let pull requests from forks read production secrets.

### 17.3. Drift Detection

Drift is the divergence between approved and actual configuration. Detect drift via:

- Periodic runtime exports/snapshots.
- Comparisons against desired state.
- Audit events for admin/config changes.
- Cloud configuration monitors.
- Policy evaluation in CI/CD.
- Post-deployment reconciliation.

Do not automatically overwrite all drift. It may represent a valid emergency change or an indicator of compromise. Triage, preserve evidence, identify the owner, and obtain approval before remediating.

### 17.4. Exceptions

Each exception requires:

- Rationale and accepted risk.
- Specific principal/component/environment.
- Compensating controls.
- Owner and approver.
- Expiry/review date.
- Measurement criteria and removal plan.

Do not use indefinite exceptions to mask non-compliant configurations.

## 18. Configuration Examples and Automated Checks

The YAML example below illustrates desired policy for a public OAuth client. This is a conceptual structure, not a specific IdP schema:

~~~yaml
client:
  id: mobile-app-prod
  type: public
  environment: production
  grants:
    - authorization_code
  require_pkce: true
  pkce_method: S256
  redirect_uris:
    - https://login.example.com/mobile/callback
  scopes:
    - openid
    - profile
  refresh_token:
    rotation: enabled
    reuse_detection: enabled
    absolute_lifetime: policy_defined
  client_secret:
    embedded: false
~~~

Never put real secrets or tokens into config files. Values such as lifetimes must be determined by risk, platform capabilities, and actual policy; for instance, do not apply a single duration across all systems.

### 18.1. Java: Validating Configuration at Startup

~~~java
public record OAuthClientSettings(
    String issuer,
    String clientId,
    boolean publicClient,
    boolean pkceRequired,
    String pkceMethod,
    List<URI> redirectUris,
    Set<String> allowedAudiences
) {}

public final class OAuthSettingsValidator {
    public void validate(OAuthClientSettings settings) {
        requireHttps(settings.issuer());

        if (settings.publicClient() && !settings.pkceRequired()) {
            throw new IllegalStateException(
                "Public client must require PKCE"
            );
        }

        if (settings.publicClient()
                && !"S256".equals(settings.pkceMethod())) {
            throw new IllegalStateException(
                "Public client must use PKCE S256"
            );
        }

        if (settings.redirectUris().isEmpty()) {
            throw new IllegalStateException(
                "At least one exact redirect URI is required"
            );
        }

        settings.redirectUris().forEach(this::validateExactRedirectUri);
    }

    private void requireHttps(String value) {
        URI uri = URI.create(value);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null) {
            throw new IllegalStateException("Issuer must be HTTPS");
        }
    }

    private void validateExactRedirectUri(URI uri) {
        if (uri.getHost() == null || uri.getFragment() != null
                || uri.getUserInfo() != null) {
            throw new IllegalStateException("Invalid redirect URI");
        }
    }
}
~~~

This is an illustrative example. Production needs exact allowlist validation, client-type-appropriate schemes, host/path/port checks, duplicate URI detection, query policies, and issuer metadata checks—not just checking whether a URI uses HTTPS. For native custom schemes, apply dedicated profiles and PKCE. Use standard URI libraries rather than substring matching.

### 18.2. Illustrative Policy Tests

~~~java
@Test
void publicClientMustUsePkceS256() {
    OAuthClientSettings settings = new OAuthClientSettings(
        "https://id.example.com",
        "mobile-app-prod",
        true,
        true,
        "S256",
        List.of(URI.create(
            "https://login.example.com/mobile/callback"
        )),
        Set.of("api.example.com")
    );

    assertDoesNotThrow(() -> validator.validate(settings));
}

@Test
void publicClientWithoutPkceIsRejected() {
    OAuthClientSettings settings = validSettings()
        .withPkceRequired(false);

    assertThrows(
        IllegalStateException.class,
        () -> validator.validate(settings)
    );
}
~~~

These tests assume helper/builder methods for illustration; the key principle is testing both valid configurations and configurations that must be rejected. Add tests for wildcard redirects, wrong issuers, wrong audiences, missing cookie flags, insecure TLS, overly broad secret policies, and missing audits.

## 19. Configuration Review Process

A review cycle can follow these steps:

1. **Scope:** identify services, environments, data, identities, and owners.
2. **Collect:** gather desired configs, effective runtime configs, versions, and audit history.
3. **Threat model:** identify credentials, trust boundaries, attack paths, and blast radius.
4. **Baseline:** apply internal standards and client/service-specific profiles.
5. **Inspect:** check configs, permissions, keys, tokens, sessions, network, and logging.
6. **Test:** verify runtime behavior with safe tests, negative tests, and policy simulations.
7. **Rate:** classify findings by severity, exploitability, and impact.
8. **Remediate:** assign owners, deadlines, change plans, and rollback procedures.
9. **Verify:** validate effective config post-deploy and runtime evidence.
10. **Record:** archive reports, exceptions, approvals, and next review dates.

### 19.1. Evidence to Retain

- Config snapshots and version/hashes.
- Environment, service, owner, and deployment ID.
- Policy evaluation outputs.
- Test results, request IDs, and sanitized responses.
- Admin/audit events for changes.
- Findings, severity, risk rationale, and exceptions.
- Remediation owners, due dates, and verification evidence.

Do not store secret values in reports. Redact endpoint parameters, credentials, private keys, and PII prior to export.

## 20. Findings, Severity, and Remediation

| Severity | Examples | Resolution Expectation |
| --- | --- | --- |
| Critical | Wrong production issuer trust, redirect to attacker domain, leaked signing key, cross-environment token accepted | Immediate containment, emergency change, and verification of all downstream components |
| High | MFA bypass on privileged actions, unrotated refresh tokens, overly broad secret policies | Prioritize fix, assign owner/deadline, and apply compensating controls |
| Medium | Broad cookie scope, audit missing some lifecycle events, token lifetime longer than policy | Schedule fix based on risk and test |
| Low | Non-standard metadata/labels, warnings not affecting trust boundaries | Add to backlog with an owner |

Each finding needs:

- Description of current configuration and expected state.
- Affected assets/principals/environments.
- Specific attack path.
- Impact and likelihood.
- Evidence/references without secrets.
- Remediation and rollback.
- Owner, due date, approver.
- Retest criteria and status.

Do not rate severity solely by setting name. A misconfigured redirect URI on a production client may be Critical; the same error in an isolated sandbox might be lower if there is no trust or data path to production.

## 21. Common Review Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Reviewing only Git files | Misses runtime overrides/admin console | Compare desired vs. effective config |
| Using one baseline for all clients | Native, web, and service clients have different threat models | Profile by client/principal type |
| Checking only toggle on/off | Fails to verify actual behavior | Negative tests and runtime evidence |
| Ignoring framework defaults | Defaults may be weak or change across versions | Pin versions and inspect effective defaults |
| Not isolating environments | Staging credentials/tokens enter production | Separate issuers/clients/keys/secrets |
| Wildcard redirects/origins | Opens paths for token/code leakage | Exact allowlists and tests |
| Overly long token lifetimes | Increases abuse window after theft | Lifetimes based on risk and revocation capability |
| Treating password reset as session revocation | Old sessions/tokens remain active | Test end-to-end revocation |
| Ignoring recovery flows | Attackers bypass MFA via support/recovery | Review assurance at login parity |
| Skipping workload identity review | Service accounts hold overly broad production permissions | Exact subject/audience and least privilege |
| Checking TLS only at the edge | Downstream connections may skip validation | End-to-end certificate validation |
| Untested logging | Tokens/OTPs leak into SIEM | Canary secrets and redaction tests |
| Exceptions without expiry | Temporary bypasses become permanent | Owner, compensating controls, and expiry |
| Auto-overwriting drift | Erases evidence of compromise or emergency changes | Triage drift before remediation |
| Not testing rollback | Changes cause lockouts/outages | Canaries, rollback triggers, and recovery tests |
| Not recording policy versions | Unable to reconstruct decisions before an incident | Versioned policies and audit references |

## 22. Configuration Review Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Public OAuth client without PKCE | Policy test fails |
| PKCE using `plain` instead of `S256` | Policy test fails per baseline |
| Redirect URI with host/path wildcards | Review detects and rejects |
| Production client pointing redirect URI to staging | Environment boundary test fails |
| Issuer not in allowlist | Token is rejected |
| Wrong audience | Resource server rejects |
| Expired token or invalid signature | Authentication validation rejects |
| Old refresh token reused under rotation policy | Token family revoked/alerted |
| Logged-out session still accesses API | Revocation test fails |
| Session cookie missing `Secure`/`HttpOnly` | Configuration test fails |
| Cookie `SameSite` mismatched to flow | CSRF/callback integration test detects |
| CORS reflects arbitrary `Origin` with credentials | Security test fails |
| API trusts role/tenant headers from client | Authorization test fails |
| Password log canary appears | Redaction test fails |
| Recovery token reused or expired TTL | Server rejects |
| Factor enrollment without step-up | Policy test fails |
| Wrong WebAuthn origin/RP ID | Server rejects assertion |
| Wrong certificate hostname/SAN | TLS client rejects |
| Staging workload requests production audience | Federation trust test fails |
| Service account reads secret outside path | Authorization test fails |
| KMS key policy allows overly broad principals | Policy review fails |
| Audit event missing actor/outcome | Schema validation fails |
| Audit store fails to receive events | Completeness alert and degraded-mode policy trigger |
| Runtime config drifts from approved state | Drift detection generates a finding |
| Emergency exception lacks expiry | Governance test fails |
| Deployment identity holds org-wide admin rights | CI/CD least-privilege test fails |
| Configuration rollback fails to restore service | Release gate fails |

## 23. Practical Scenario

A web and mobile application share an identity provider. A review finds:

- Web client allows wildcard redirect URIs.
- Mobile client embeds a client secret in its binary and uses a custom URI scheme without PKCE.
- Access tokens share a single audience across three APIs; refresh tokens have long lifetimes without rotation.
- Session cookies lack `SameSite` and set `Domain` scope to the parent domain.
- API gateway verifies signatures but does not validate audience.
- Staging workloads share the same service account as production and can read production secrets.
- Admin console allows MFA resets without requiring step-up.
- Gateway logs record the `Authorization` header on failed requests.

**Task:** create a prioritized review and remediation plan.

**Analysis approach:**

1. Critical: block cross-environment access; separate workload identities/service accounts and secret paths; fix audience validation; remove raw `Authorization` headers from logs and handle previously stored logs per incident policy.
2. High: restrict redirect URIs to exact-match; migrate the native app to Authorization Code + PKCE `S256` and remove the client secret from the binary; add step-up for MFA resets.
3. High/Medium: enable refresh token rotation/reuse detection and set risk-based lifetimes; split audiences per API.
4. Medium/High: set cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` flags; narrow `Domain`/`Path` scope and test CSRF.
5. Isolate client IDs, issuers, keys, redirect URIs, and secrets by environment.
6. Implement policy-as-code, automated negative tests, and drift detection.
7. Roll out via canary, measure login/token/API success rates, prepare rollback, and verify revocation propagation.
8. Record findings, owners, approvals, exception expiries, and retest evidence.

## 24. Self-Check Questions

1. **What is configuration review?** Inspecting desired/effective configurations of an authentication system against its threat model and baseline.
2. **Why is reviewing Git files insufficient?** Runtime settings may be overridden via environment variables, admin consoles, databases, or remote configs.
3. **Why must redirect URIs be exact-matched?** To prevent authorization codes/tokens from being sent to unintended endpoints.
4. **What does a native public client require?** Authorization Code Flow with PKCE `S256` and no embedded client secret.
5. **Does resetting a password revoke all sessions?** Not automatically; revocation policies and testing are required for sessions, tokens, and downstream components.
6. **Why must recovery be reviewed like login?** Weak recovery can bypass MFA and hand the account to an attacker.
7. **What does audience validation protect against?** It prevents tokens meant for another resource from being accepted at the current API.
8. **What must a workload identity policy constrain?** Issuer, subject, audience, environment, scopes, and resources.
9. **Should drift be automatically overwritten?** Not before triage; drift could be an emergency change or a sign of compromise.
10. **What does a good finding contain?** Expected/current state, attack path, impact, evidence, owner, remediation, rollback, and retest criteria.

**Key Takeaway:** Configuration reviews must compare approved configurations against actual configurations and verify them via runtime behavior. Inspect trust boundaries, issuers/audiences, redirect URIs, PKCE, MFA/recovery, tokens/sessions, cookies, API authorization, certificates, workload identities, secret storage, and auditing. Prioritize by blast radius, apply policy-as-code and negative tests, control exceptions and drift, and verify remediations after deployment. Secure configuration only matters when enforced consistently across every environment and every downstream component.
