# Evaluating Identity Providers

## Learning Objectives

After this lesson, you can:

- Define the scope of identity services your organization is procuring or integrating: Identity Provider (IdP), Customer Identity and Access Management (CIAM), workforce identity, federation broker, or token issuance service.
- Evaluate a provider's protections for token lifecycles, signing keys, refresh tokens, sessions, and OAuth 2.0/OIDC flows.
- Inspect security, privacy, compliance, operational, and incident response evidence.
- Design a proof of concept (PoC), acceptance criteria, and risk-weighted scoring rubric.
- Translate technical requirements into contracts, SLAs, and ongoing monitoring plans throughout the relationship.
- Prepare transition or exit plans without losing control over identities and tokens.

## 1. Why Evaluate Identity Providers?

An identity provider typically sits directly on the critical path of login, token issuance, and identity verification. If the service suffers an outage or misconfiguration, users cannot sign in; if administrative accounts, signing keys, or token issuance infrastructure are compromised, attackers can impersonate identities and access multiple applications.

Within the token security module, vendor evaluation goes well beyond asking "do you support OAuth/OIDC?" You must verify how critical controls are implemented:

- How are tokens signed, verified, and restricted by audience and scope?
- How are signing keys generated, stored, rotated, and revoked?
- Do refresh tokens enforce rotation, reuse detection, and revocation?
- When a token, client secret, or signing key leaks, how long does it take to block access?
- Can the organization retrieve logs, investigate, export data, and migrate to another provider?
- Where are identity data and consents stored, who can access them, and how long are they kept?

A vendor with impressive certifications or marketing materials still requires verification against your organization's specific architecture and risk profile. Certifications serve as partial evidence within their evaluated scope; they do not automatically guarantee every feature, tenant configuration, or customer integration is secure.

## 2. Defining the Provider Scope Correctly

"Identity provider" can refer to several distinct service categories. Before comparing vendors, clarify which responsibilities your system will delegate to the provider.

| Service Type | Common Responsibilities | Questions to Clarify |
| --- | --- | --- |
| Workforce IdP | Employee login, MFA, SSO to internal apps | How are employee lifecycles, devices, and privileged accounts managed? |
| CIAM | Customer registration, sign-in, and user management | Does it handle high traffic, account recovery, and account takeover defense? |
| Authorization server | Issuing access/refresh tokens and managing grants | How are token policies, consent, revocation, and custom authorization handled? |
| Federation broker | Connecting multiple IdPs or domains | How are subjects, issuers, claims, and trust boundaries mapped? |
| Identity verification service | Verifying real-world identity or attributes | How are ID documents/biometrics processed, stored, and deleted? |
| Managed directory | Storing accounts, groups, and attributes | How are syncing, exports, backups, and admin permissions handled? |

A single vendor may offer several of these services. Draw a clear responsibility boundary across the vendor, your organization, and integrated systems. For example, the IdP authenticates users and issues tokens, while your organization's resource servers must still enforce audience, scope, tenant, and per-resource permissions.

~~~mermaid
flowchart LR
    U["User / Workload"] --> I["Identity Provider"]
    I -->|ID Token / Access Token| C["Application / API Gateway"]
    C --> R["Resource Server"]
    R --> D["Data and Business Logic"]
    I --> L["Audit / Event / Admin API"]
    L --> M["Organization's SIEM & Monitoring"]
    K["KMS / HSM / JWKS"] --> I
~~~

This diagram is a conceptual model only. In some architectures, the organization manages KMS/HSM or signing keys itself; in others, the vendor manages everything. Document clearly who controls each key, who can change configurations, and who is accountable during incidents.

## 3. Evaluating Protocols and Interoperability

### 3.1 OAuth 2.0 and OpenID Connect

Verify the provider properly supports the exact flows you need, not merely an "OAuth 2.0" marketing checkbox:

- Authorization Code Flow with PKCE for user-facing apps and public clients.
- OIDC ID Token validation, discovery metadata, and JWKS endpoints.
- Client authentication matched to client type; prefer strong mechanisms like `private_key_jwt` or mTLS where architecture allows.
- Audience/resource restriction and clear scope semantics.
- Refresh token rotation, reuse detection, and revocation.
- Token introspection/revocation when using opaque tokens or needing centralized state.
- PAR, JAR, mTLS, or DPoP if required by your risk profile and security standards.

Do not accept Implicit Flow or Resource Owner Password Credentials for new deployments without an exception evaluated and approved under current standards. For browser/mobile apps, evaluate exact redirect URIs, PKCE, state/nonce, deep linking, and on-device token storage.

### 3.2 Inspecting Metadata and Token Contracts

Request the vendor's discovery document (such as OIDC discovery metadata) and sample tokens stripped of real data. Check:

| Component | Evaluation Questions |
| --- | --- |
| Issuer | Is the issuer value stable, unique, and documented? |
| JWKS | Does the endpoint enforce TLS, support multiple keys during rotation, and publish clear `kid` values? |
| Signing algorithms | Does it allowlist strong algorithms and reject disallowed ones? |
| Audience | Does it issue separate tokens per API/resource? |
| Scope | Can scopes be restricted per client, user, tenant, and grant? |
| Claims | Can required claims be controlled while avoiding excess PII issuance? |
| Expiration | Do access tokens, ID tokens, and refresh tokens have separate lifetime policies? |
| Clock tolerance | How is clock skew configured and bounded? |
| Token type | Does it distinguish ID tokens, access tokens, and tokens for other purposes? |
| Key ID | Does it support rotation and define behavior when a `kid` is no longer trusted? |

Verify applications can validate signatures, issuers, audiences, lifetimes, and token types per contract without relying on unguaranteed claims. Never use ID tokens in place of access tokens when calling APIs.

### 3.3 Federation and Account Linking

If connecting multiple IdPs, evaluate:

- How subjects are mapped stably without accidentally merging two accounts.
- How new issuers, revoked issuers, and domain changes are handled.
- Email/phone verification policies prior to account linking.
- Rules for account linking, unlinking, and recovery.
- Controls over claim transformations, group mappings, and role mappings.
- Protections preventing an external IdP from granting internal admin roles via untrusted claims.

## 4. Evaluating Token Security and Signing Keys

This is the core evaluation area for authentication and authorization systems.

### 4.1 Signing Keys and Key Management

Ask the provider to document:

- Are keys generated inside KMS/HSM or generated externally and imported?
- Can private keys be exported? Who holds export or usage permissions?
- Are keys isolated by tenant, environment, issuer, or purpose?
- Do rotations include key overlap, advance notice, and explicit retirement schedules?
- Is emergency revocation supported if a key is compromised?
- How are JWKS caches updated and can verifiers confirm receipt of new keys?
- Are audit events emitted for create, rotate, disable, delete, and policy edits?

Never stop at asking whether the vendor "uses HSM." Probe key boundaries, admin privileges, separation of duties, backup/recovery, auditing, and compromise response. If the vendor withholds customer control over private keys, clearly understand that trust model and the accepted responsibility.

### 4.2 Access Tokens and Refresh Tokens

Check:

- Do access token lifetimes align with risk and revocation capabilities?
- Can audiences/resources be bound to reduce token misuse across APIs?
- Can scopes be constrained by client, user, tenant, and grant type?
- Do refresh tokens enforce rotation and reuse detection?
- Can you revoke an individual token, token family, session, client, or entire grant?
- Can tokens be sender-constrained via mTLS or DPoP if needed?
- Does the token endpoint enforce rate limits and brute-force/replay defenses?

Clarify revocation semantics: does a successful revocation endpoint response mean only that the token is invalidated at the authorization server, or that all resource servers reject it too? Where caches exist, what is the maximum time before revocation state reaches every verifier?

### 4.3 Claims and Sensitive Data

Require claim allowlist configuration. Issue only attributes needed for authentication/authorization. Avoid putting addresses, phone numbers, sensitive attributes, or full profiles into access tokens if resource servers do not need them.

Evaluate:

- Is the `sub` claim stable and protected from unintended reuse?
- Are tenant/role/group claims checked for provenance and freshness?
- Can user, service principal, and actor be distinguished in delegated flows?
- Are custom claims namespaced to prevent collisions?
- How do claim changes or revoked memberships reflect in currently active tokens?

### 4.4 Tenant Isolation and Admin Permissions

For multi-tenant services, check:

- Tenant administrators can administer only their own tenant.
- Admin APIs cannot read or modify users, clients, keys, or consents of other tenants.
- Logs, exports, support tooling, and backups never commingle tenant data.
- Vendor support engineers access tenants strictly under least privilege with auditing.
- Issuer configs, domains, callbacks, branding, and policies are properly isolated per tenant.

## 5. Evaluating User Authentication and Account Lifecycles

Tokens are only as trustworthy as the underlying authentication and account management. Evaluate these capabilities:

| Topic | Evidence to Request |
| --- | --- |
| MFA | Supported methods, enforcement policies, step-up auth, and bypass protections |
| Phishing resistance | Passkey/WebAuthn or equivalent support for high-risk accounts |
| Account recovery | Controls on password resets, lost devices, email/phone changes, and recovery codes |
| Provisioning | SCIM/API user/group syncing and disable/deprovision handling |
| Privileged access | Admin roles, mandatory MFA, approvals, and auditing |
| Session management | Session lifetimes, idle timeouts, logout, and revoke-all-sessions |
| Risk detection | Anomalous login detection, credential stuffing, and account takeover defenses |
| Service identity | Workload identity, client authentication, and machine credential lifecycles |

Specifically test offboarding or locked-user scenarios: does disabling an account block refresh tokens, sessions, and new token issuance? How long do already-issued access tokens remain usable? Is emergency revocation supported and verifiable across APIs?

## 6. Evaluating Security, Compliance, and Assurance Evidence

### 6.1 Assurance Documentation

Request documentation commensurate with scale and risk:

- SOC 2 Type II report or equivalent assurance report, including scope, period, exceptions, and subservice organizations.
- ISO/IEC 27001 certificate and Statement of Applicability or relevant ISMS scope.
- Recent penetration test reports, including scope, severity of findings, and remediation status.
- Vulnerability management policy, remediation SLAs by severity, and disclosure processes.
- Secure development lifecycle, code review, dependency scanning, and software supply chain controls.
- Business continuity / disaster recovery tests and recovery outcomes.
- Personnel security policies, background screening, and production access controls.

Read scope and dates carefully. A parent company's certification does not automatically cover the specific service, region, data center, or feature you are procuring. A penetration test only speaks to its tested scope and point in time.

### 6.2 Privacy and Data Processing

Check:

- Controller/processor roles and Data Processing Agreement (DPA).
- Data storage, backup, replication locations, and data residency.
- Subprocessor list and change-notification procedures.
- Purposes for processing data, telemetry, and analytics data.
- Retention, export, deletion, and deletion verification upon contract termination.
- Handling of data subject requests and support for legal obligations.
- Cross-border data transfers and applicable legal mechanisms if relevant.

Do not ask solely which country primary data sits in. Ask where support tickets, logs, backups, telemetry, disaster recovery, and subprocessors process data.

### 6.3 Incident Notification and Accountability

Contracts should specify:

- Notification deadline when an incident affects data or credentials.
- 24/7 emergency contact channels and escalation paths.
- Contents of initial notifications and investigative updates.
- Responsibilities to coordinate token revocation, key rotation, log delivery, and evidence preservation.
- How affected customers/tenants are scoped.
- Responsibility for notifying regulators or data subjects per legal allocation.

Avoid vague language like "notify within a reasonable timeframe" if your system requires rapid containment. Specify concrete timeframes aligned with risk and legal obligations.

## 7. Evaluating Operations and Service Reliability

Identity is a critical dependency. An outage can halt logins, token refreshes, or introspection checks. Evaluate:

- Endpoint-level availability SLAs for login, token endpoint, discovery, JWKS, introspection, and revocation.
- Percentile latencies, throughput, and rate limits.
- Deployment regions, multi-region failover, and data replication.
- Maintenance windows, change notices, and deprecation policies.
- Backups, RTO/RPO, disaster recovery tests, and recovery evidence.
- Status pages, incident history, and post-incident reports.
- Technical support, response times, and critical incident escalation.

Platform-wide SLAs do not necessarily apply equally to every endpoint. Require distinct figures for token issuance, JWKS, introspection, and revocation since each has different operational impact.

### Failure Modes to Test

| Failure | Operational Question |
| --- | --- |
| Authorization server unavailable | How do applications handle login/refresh? |
| JWKS endpoint timeout | How long do verifiers cache keys and when do they fail closed? |
| Introspection unavailable | Do resource servers reject or use cached results under policy? |
| Revocation endpoint unavailable | Are there retries, queues, or pending states to verify? |
| Region outage | Can tokens/issuers still be verified in alternate regions? |
| Clock drift | Does token validation enforce configured and monitored skew bounds? |
| Failed key rotation | Are safe rollback and emergency key change procedures available? |

Never accept a blanket "fail open" fallback for identity failures. If degraded modes exist, explicitly define permitted resources, duration, conditions, and auditing.

## 8. Running a PoC and Acceptance Testing

Vendor documentation never replaces testing. Stand up a sandbox with synthetic clients, issuers, resource servers, and dummy data. Never use production accounts, tokens, or data in a PoC.

### 8.1 Minimum Technical Test Suite

1. **Discovery/JWKS:** fetch metadata, verify issuer, and load keys; test key rotation and verifier caching.
2. **Signature validation:** valid tokens succeed; bad signatures, disallowed algorithms, and untrusted `kid` values are rejected.
3. **Audience/scope:** tokens for API A cannot call API B; missing scopes are rejected.
4. **Expiration:** expired tokens and future `nbf` tokens are rejected; clock skew matches policy.
5. **Refresh rotation:** old refresh tokens are rejected after rotation; reuse detection fires per contract.
6. **Revocation:** revoke opaque tokens / refresh families; measure time until resource servers reject.
7. **Client authentication:** invalid secrets/certificates/keys are rejected; old credentials stop working after rotation.
8. **Tenant isolation:** tenant A admins/users cannot read or edit tenant B.
9. **MFA/recovery:** test MFA bypass, reset, and recovery edge cases.
10. **Auditing:** logs capture actor, client, event, and timestamp without raw tokens or secrets.

### 8.2 Failure Injection Tests

Simulate controlled scenarios:

- Revoke a refresh token family while descendant access tokens remain unexpired.
- Remove a signing key from JWKS and test all verifiers after cache refresh.
- Disable a client holding active sessions and grants.
- Temporarily disable the introspection endpoint.
- Sever connectivity to one region.
- Send duplicate or out-of-order revocation events.

Record outcomes, detection times, revocation times, propagation delays, and fallback behaviors. If the vendor restricts simulating a scenario in sandbox, require independent test evidence and document verification limits.

### 8.3 Acceptance Criteria

Before the PoC, define expected results per test. For example:

| Criterion | Illustrative Acceptance Condition |
| --- | --- |
| Issuer/audience validation | All tokens with wrong issuer or audience are rejected |
| Key rotation | Verifiers obtain new keys before new tokens are used; old keys retired on schedule |
| Revocation propagation | All verifiers reject tokens within the agreed SLA |
| Refresh reuse | Token families are handled per published policy |
| Auditing | Who changed policies/keys or revoked tokens is traceable |
| Tenant isolation | Zero cross-tenant access in APIs and admin consoles |
| Incident support | Emergency channels and evidence-delivery processes exist |

Exact thresholds and durations must be set by your organization based on risk. Never treat illustrative examples as universal defaults across every deployment.

## 9. Vendor Assessment Scorecard

A 0–5 scoring scale can be used:

- **0:** No capability or no evidence provided.
- **1:** Claimed capability without sufficient evidence.
- **2:** Basic capability with significant gaps.
- **3:** Meets requirements with documentation and adequate evidence.
- **4:** Strong controls with independent testing and measurable operations.
- **5:** Mature controls with current evidence, continuous testing, and ongoing improvement.

Sample weights below are a starting point only:

| Assessment Category | Suggested Weight |
| --- | ---: |
| Token security, key management, and revocation | 25% |
| Authentication, account lifecycle, and privileged access | 15% |
| Tenant isolation, API security, and auditing | 15% |
| Privacy, data processing, and compliance evidence | 15% |
| Availability, resilience, and incident response | 15% |
| Integration, portability, and exit strategy | 10% |
| Support, documentation, and product governance | 5% |

An overall score can sum category scores times weights. However, never let high scores in easier categories mask a critical flaw in token/key security. Establish **hard gates**: for example, inability to revoke critical credentials, lack of signing-key controls, weak tenant isolation, or inadequate incident notification results in failure regardless of total score.

### Sample Scorecard

~~~yaml
providerAssessment:
  provider: example-identity-vendor
  service: oidc-authorization-server
  assessmentDate: 2026-11-23
  environment: proof-of-concept
  groups:
    tokenSecurity:
      weight: 0.25
      score: null
      evidence: []
      gaps: []
    identityLifecycle:
      weight: 0.15
      score: null
      evidence: []
      gaps: []
    tenantAndApiSecurity:
      weight: 0.15
      score: null
      evidence: []
      gaps: []
    privacyAndCompliance:
      weight: 0.15
      score: null
      evidence: []
      gaps: []
    resilienceAndIncident:
      weight: 0.15
      score: null
      evidence: []
      gaps: []
    portability:
      weight: 0.10
      score: null
      evidence: []
      gaps: []
    supportAndGovernance:
      weight: 0.05
      score: null
      evidence: []
      gaps: []
  hardGates:
    signingKeyControl: NOT_ASSESSED
    revocationSla: NOT_ASSESSED
    tenantIsolation: NOT_ASSESSED
    incidentNotification: NOT_ASSESSED
  decision: PENDING
~~~

Never populate scores from marketing claims. Tie every score to concrete evidence: documentation, reports, PoC outputs, observable configurations, or contract clauses. Explicitly note whether evidence was independently verified or vendor self-asserted.

## 10. Contracts, SLAs, and Shared Responsibility

Before signing, convert critical requirements into measurable clauses:

- Committed endpoints, protocols, features, and versions.
- Endpoint-specific SLAs for token endpoint, JWKS, introspection, and revocation.
- Incident notification timelines, escalation paths, and evidence contents.
- Vulnerability patching SLAs by severity and disclosure processes.
- Advance notice for API, claim, signing algorithm, issuer, key changes, and deprecations.
- Audit rights or periodic assurance report delivery.
- DPA, subprocessors, data residency, retention, and deletion.
- Data ownership, export capabilities, and migration assistance.
- Accountability when vendor or customer misconfigures the service.
- Service offboarding, credential revocation, and deletion verification workflows.

Clarify shared responsibility boundaries. While the vendor secures infrastructure and the authorization server, your organization remains accountable for redirect URIs, audiences, scopes, role mappings, resource server validation, tenant authorization, and client-side token storage.

## 11. Exit Strategy and Portability

Identity vendor dependency creates lock-in because user IDs, groups, policies, federation, consents, custom claims, and applications integrate deeply. Assess upfront:

- Can users, groups, client metadata, federation configs, and audit logs be exported in structured formats?
- Can subjects be mapped stably to a new issuer?
- Can password credentials migrate, or must users reset passwords?
- Can passkey/WebAuthn credentials migrate per standards and security policies?
- Can consent/grant histories be exported while preserving audit trails?
- Can applications support multiple issuers during migration windows?
- Is there a plan to transition JWKS, issuers, redirect URIs, and audiences without unintentionally accepting old tokens?
- Upon contract termination, on what schedule does the vendor purge primary data, backups, and subprocessors?

Do not assume every credential can be exported. Non-exportable private keys are often a sound security control; password hashes or passkeys may face portability constraints. Exit plans must address user re-authentication or re-onboarding rather than weakening security for portability.

Migration plans should cover parallel-run phases, subject mapping, federation testing, client cutovers, handling unexpired tokens, user communications, and rollback criteria. Tokens issued by the old issuer must be accepted or rejected under deliberate deadlines and policies.

## 12. Red Flags

1. Vendor cannot explain who controls private signing keys or lacks an emergency revocation process.
2. No evidence of refresh token rotation/reuse detection despite use-case requirements.
3. Cannot restrict audiences or scopes per resource/client.
4. Revocation endpoint returns success without explaining resource-server state and cache behavior.
5. No audit logs for changes to keys, clients, admin roles, or policies.
6. Tenant administrators can view another tenant's data or configuration.
7. Provides only parent-company certifications without proving coverage of the procured service/region.
8. Lacks defined incident notification deadlines or emergency communication channels.
9. Does not disclose subprocessors, processing locations, or retention periods.
10. Lacks an export/exit plan or imposes fees/terms preventing departure.
11. Marketing claims "compliant" without naming standards, scope, assessment period, and evidence.
12. Blocks testing basic security behaviors in a sandbox without offering independent test reports instead.

A red flag does not automatically prove a vendor is insecure. It signals an area requiring clarification, evidence, contractual protections, or disqualification from the shortlist if risk is unacceptable.

## 13. Decision Checklist

- [ ] Defined identity service type and vendor/organization responsibility boundaries.
- [ ] Verified OAuth/OIDC flows match client types and use cases.
- [ ] Established clear contracts for issuer, audience, scope, claims, expiration, and JWKS.
- [ ] Verified signing key protection, auditing, rotation, and emergency revocation.
- [ ] Validated refresh token rotation, reuse detection, session revocation, and grant revocation.
- [ ] Confirmed MFA, account recovery, provisioning, and privileged access meet requirements.
- [ ] Verified tenant isolation across APIs, admin consoles, logs, and support processes.
- [ ] Reviewed assurance reports, penetration tests, vulnerability SLAs, and certification scopes.
- [ ] Reviewed DPA, subprocessors, residency, retention, and deletion.
- [ ] Defined endpoint SLAs, DR, incident notifications, and escalation paths.
- [ ] Completed PoC tests covering tokens, keys, revocation, failure modes, audits, and tenant boundaries.
- [ ] Built evidence-backed scorecard with hard gates for critical risks.
- [ ] Captured shared responsibility and audit rights in the contract.
- [ ] Prepared export, migration, issuer transition, and exit strategies.

## Key Takeaways

**Evaluating an identity provider means evaluating governance across identities, tokens, keys, and operations throughout the entire partnership lifecycle.** Verify protocols via PoC, inspect independent evidence, measure revocation and failure behavior, review privacy/contracts, and establish an exit strategy before creating deep dependencies. Select providers based on evidence aligned with real risk and architecture—never solely on feature checklists or certification logos.

### References

- IETF RFC 9700 — Best Current Practice for OAuth 2.0 Security: https://www.rfc-editor.org/rfc/rfc9700
- OpenID Connect Core 1.0: https://openid.net/specs/openid-connect-core-1_0.html
- OpenID Connect Discovery 1.0: https://openid.net/specs/openid-connect-discovery-1_0.html
- IETF RFC 7009 — OAuth 2.0 Token Revocation: https://www.rfc-editor.org/rfc/rfc7009
- IETF RFC 7662 — OAuth 2.0 Token Introspection: https://www.rfc-editor.org/rfc/rfc7662
- IETF RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens: https://www.rfc-editor.org/rfc/rfc8705
- IETF RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP): https://www.rfc-editor.org/rfc/rfc9449
- NIST SP 800-63-4 — Digital Identity Guidelines: https://pages.nist.gov/800-63-4/
- ISO/IEC 27001 — Information security management systems: https://www.iso.org/standard/27001
- AICPA SOC 2 resources: https://www.aicpa-cima.com/resources/landing/system-and-organization-controls-soc-suite-of-services
