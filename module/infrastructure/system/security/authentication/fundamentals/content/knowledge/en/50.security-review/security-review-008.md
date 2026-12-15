# Security sign-off

> **Chapter:** Security review  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Making an evidence-based security approval decision for an authentication-related system or change, grounded in scope, threat models, test evidence, operational configurations, and residual risk.

## 1. What is a security sign-off?

**Security sign-off** is a documented decision by an authorized person or group that a system, feature, or change has been reviewed against agreed security criteria and may proceed to the next stage under explicitly stated conditions. Sign-off must rest on verifiable evidence, concrete scope, findings, residual risk, and accountable owners.

In authentication systems, sign-off can apply when launching a new login flow, migrating from passwords to passkeys, integrating OpenID Connect, rotating signing keys, deploying mTLS for workloads, altering session policies, or introducing account recovery workflows.

For example, an application prepares to adopt an enterprise IdP. The engineering team implemented OIDC Authorization Code Flow with PKCE, session cookies, MFA, and logout. Security sign-off inspects whether callbacks validate `state`/nonce/issuer/audience, whether sessions rotate after login, whether tokens are protected, whether roles are checked server-side, whether recovery is safe, and whether operations can revoke access upon compromise. A successful login demo alone does not prove readiness.

Security sign-off is not a guarantee that a system is vulnerability-free. It is a decision bounded by the scope, point in time, version, environment, and evidence reviewed. When architecture, threats, dependencies, or configurations change significantly, a prior sign-off may no longer hold.

### Learning Outcomes

After this lesson, learners can:

- Define the scope, owners, and authority for a security sign-off.
- Establish approval criteria grounded in threat models and trust boundaries.
- Evaluate evidence for passwords, MFA, passkeys, certificates, tokens, sessions, and federation.
- Inspect authorization boundaries, recovery, logging, privacy, and operations.
- Classify findings by severity, exploitability, and impact.
- Assess residual risk and manage security exceptions.
- Issue decisions of approve, conditional approval, or reject.
- Record decisions, conditions, accountable owners, and review expiration dates.

## 2. Purpose and Scope of Sign-Off

Before reviewing, specify the exact target being approved. “Authentication reviewed” is far too broad and unverifiable.

### Scope Details to Document

- System, service, application, or feature.
- Environment: development, staging, production, or specific tenant.
- Build version, commit, release, or configuration baseline.
- Authentication flows reviewed.
- Principal types: end users, administrators, partners, services, or workloads.
- Supported credentials and factors.
- Related IdPs, directories, gateways, session stores, KMS/HSMs, and dependencies.
- Protected data and resources.
- In-scope regions, tenants, clients, and relying parties.
- Excluded components and rationale for exclusion.

### Example Scope

A sign-off might approve:

> Web portal version 4.2 in production, using OIDC Authorization Code Flow with PKCE from the enterprise IdP, server-side session cookies, mandatory MFA for privileged actions, and backend per-tenant access enforcement.

That scope does not automatically approve mobile clients, workload API keys, helpdesk recovery workflows, or another IdP. If those components can create or sustain access to the same data, include them in the review or explicitly record residual risks and dependencies.

## 3. Who is accountable?

Security sign-off is an accountable decision, not a checkbox ticked by someone without authority.

| Role | Responsibility |
|---|---|
| Product/system owner | Accountable for business purpose, scope, and release decision |
| Engineering owner | Provides architecture, configuration, implementation, and technical evidence |
| Security reviewer | Evaluates threats, controls, findings, and residual risk |
| Identity/IAM owner | Confirms IdP, credential lifecycle, federation, and access governance |
| Operations/SRE | Confirms monitoring, incident response, recovery, and operability |
| Privacy/data owner | Confirms personal data, logging, retention, and processing purpose |
| Risk owner/approver | Accepts residual risk within delegated authority |
| Incident commander/on-call owner | Confirms detection, containment, and response readiness |

One person may wear multiple hats in smaller organizations, yet the implementer must not self-approve every risk of their own change without appropriate independent review.

### Approval Authority

- Reviewers provide technical recommendations.
- Risk owners hold authority to accept residual risk.
- Product/system owners make release decisions under organizational governance.
- Findings exceeding delegated authority must escalate to authorized decision-makers.
- Never treat silence or closed tickets as evidence of approval.

## 4. Security Sign-Off in the Development Lifecycle

Sign-off typically serves as a pre-release checkpoint or gate before modifying a trust boundary. Prepare early so findings can be resolved ahead of launch.

~~~mermaid
flowchart TD
    A["Define scope and owners"] --> B["Architecture and threat review"]
    B --> C["Implement security controls"]
    C --> D["Collect test and operational evidence"]
    D --> E["Review findings and residual risk"]
    E --> F{"Decision"}
    F -->|Approve| G["Release within approved scope"]
    F -->|Conditional| H["Track conditions and deadlines"]
    H --> I["Verify conditions"]
    I --> F
    F -->|Reject| J["Fix and resubmit"]
    G --> K["Monitor and re-review on change"]
    J --> B
~~~

Sign-off does not replace secure design review, code review, penetration testing, privacy review, or production readiness review. It synthesizes relevant outputs and confirms mandatory criteria are met or residual risks are explicitly accepted by an authorized owner.

## 5. Preparing the Evidence Package

Effective review requires an evidence package traceable to the exact version under assessment.

### Typically Required Documents and Evidence

- System context and data-flow diagrams.
- Trust boundaries and list of principals.
- Threat model and abuse cases.
- Authentication/authorization sequence diagrams.
- Credential, token, session, and recovery designs.
- Sanitized IdP/federation configurations (secrets removed).
- Cookie, TLS, CORS, redirect URI, and gateway policies.
- Test plans, test reports, test data versions, and regression results.
- Security test or penetration test findings if in scope.
- Dependency inventory and owners.
- Logging, monitoring, alerting, and audit design.
- Incident response, containment, revocation, and recovery runbooks.
- Privacy assessment, data inventory, and retention policies.
- Change records, build/commit IDs, and configuration versions.

### Evidence Must Be Verifiable

Each artifact should state:

- Name and purpose.
- System/version/environment.
- Author or generating tool.
- Timestamp of creation.
- Results and limitations.
- Link to requirements or findings.

A screenshot of a successful login proves only one UI case. It does not prove token signatures are verified, sessions revoke across multiple nodes, or account recovery resists abuse. Use test reports, reviewed configs, redacted log samples, and independent verification for the corresponding controls.

### Protecting Evidence

- Never attach passwords, OTPs, recovery codes, access tokens, refresh tokens, session cookies, or private keys.
- Redact unnecessary personal data.
- Retain originals and checksums when evidence integrity is required.
- Store in access-controlled, audited systems.
- Never use production secrets in test reports.

## 6. Threat Model and Trust Boundaries

Sign-off must confirm the threat model reflects the real architecture rather than a simplified login sketch.

### Threat Model Questions

- To what degree can an attacker control browsers, devices, networks, or recovery emails?
- Which credentials can be phished, replayed, stuffed, or stolen?
- Who can issue tokens, sign assertions, or modify IdP configurations?
- Which gateways/proxies are allowed to inject identity headers?
- Can sessions/tokens be reused across other applications or tenants?
- Can recovery or helpdesk paths bypass MFA?
- Can workloads spoof principals or audiences?
- How are signing keys, KMS/HSM, and directories protected?
- If a dependency is compromised, what other trust relationships are affected?
- How does the system detect and rate-limit credential abuse?

### Threats to Consider

- Phishing and credential theft.
- Credential stuffing, password spraying, and brute force.
- MFA fatigue and factor replacement abuse.
- Passkey/recovery abuse and compromised devices.
- Token theft, replay, substitution, and audience confusion.
- Session fixation, hijacking, CSRF, and XSS.
- OIDC state/nonce/redirect URI flaws.
- Certificate/private key compromise.
- API key leakage and workload impersonation.
- Clock skew causing premature/delayed token/certificate expiration.
- Account enumeration and privacy leakage.
- Privilege escalation via group/role mappings.
- Compromise of IdPs, federation partners, or signing keys.

### Sign-Off Criteria

- Threat model has an owner and review date.
- Trust boundaries cover browsers, gateways, backends, IdPs, directories, and resource servers.
- Data flows cover credentials, tokens, sessions, and recovery.
- Threats have controls, tests, or documented risk acceptance rationales.
- Dependencies and assumptions are clearly recorded.
- Architectural changes trigger threat model updates.

## 7. Credential and Password Controls

If passwords are supported, sign-off must verify both authentication checks and credential lifecycles.

### Checks

- Passwords travel over TLS.
- Password verifiers use dedicated password hashing schemes with unique salts and proper parameters.
- Passwords are never stored in plaintext or reversible encryption instead of hashing.
- Passwords and sensitive request bodies are never logged.
- Password policies support password managers, pasting, and adequate lengths.
- Common/breached passwords are screened per policy.
- Rate limits mitigate brute force, stuffing, and spraying.
- Public responses minimize account enumeration.
- Password reset tokens have sufficient entropy, single-use semantics, and expiry.
- Password changes after compromise handle related sessions/tokens properly.

### Evidence

- Reviewed password verifier configuration/library.
- Test cases for valid/invalid passwords, non-existent accounts, and policy boundaries.
- Rate-limit and enumeration tests.
- Log samples confirmed free of passwords.
- Recovery flow tests and session revocation results.

Never demand real user passwords or hashes inside the evidence package.

## 8. MFA, Passkeys, and Phishing Resistance

MFA policies must align with account types and protected actions. “MFA enabled” is insufficient for sign-off if methods are easily phished or recovery bypasses MFA.

### MFA

- Challenges bind to principal, session, and login attempt.
- Challenges enforce expiry, retry limits, and single-use semantics per policy.
- Correct password without completed MFA does not establish a full session.
- Push prompts include context/number matching where appropriate and resist fatigue.
- TOTP enforces rate limits and bounded clock-skew windows.
- Recovery codes are single-use, unlogged, and rotatable.
- Factor additions/removals require proof/step-up and emit audit events.

### Passkeys/WebAuthn

- Server challenges are sufficiently random and validated.
- Origin and RP ID are verified.
- Signatures, credential IDs, and user verification are checked per policy.
- Private keys are never sent to the server.
- Credential lifecycles, revocation, and lost-device recovery have defined workflows.
- Synced passkeys and security keys are evaluated against appropriate assurance levels.

### Phishing Resistance

- Prefer phishing-resistant authenticators for privileged users and high-risk actions when feasible.
- Do not treat SMS/TOTP as equivalent to passkeys/security keys for phishing resistance.
- Login pages, redirects, and recovery channels must not open secondary phishing vectors.
- Tests verify authenticators reject spoofed origins/RP IDs.

### Evidence

- MFA policy matrix by user class/action.
- Passkey registration/assertion tests.
- MFA challenge expiry/replay/rate-limit tests.
- Factor enrollment/removal audits.
- Recovery tests and lost-device handling procedures.

## 9. Certificates, API Keys, and Workload Identity

For machine-to-machine certificates or credentials, sign-off must confirm both peer identity and granted scope.

### Certificates/mTLS

- Trust anchors and certificate chains are valid.
- Hostnames/SANs, validity, EKU, and key usage are checked.
- Revocation and rotation procedures exist.
- Private keys are protected in KMS/HSM or suitable secret stores.
- TLS termination/proxies prevent clients from spoofing identity headers.
- Backends verify identity header origin via trusted connections.

### API Keys/Client Secrets

- Keys have owners, scopes, environments, and expirations/reviews.
- Secrets are absent from source code, URLs, logs, or client-side bundles.
- Rotation includes controlled overlap and verified revocation of old keys.
- Rate limits and audits tie to key/application references.
- Key compromise has a runbook and consumer identification capability.

### Workload Identity

- Workloads hold dedicated identities rather than shared human accounts.
- Tokens/certificates have appropriate audiences and lifetimes.
- Services receive only required privileges.
- Credentials are issued via verifiable trust paths.
- Offboarding/redeployment revokes old identities.
- Network segmentation and service authorization complement authentication.

## 10. Tokens, Federation, and OpenID Connect

Sign-off must verify tokens are used solely for intended purposes and federation trust is tightly configured.

### Token Validation

- Signatures and algorithms are verified against an allowlist.
- Issuer, audience, expiry, and required claims are checked.
- `nbf`/`iat` and clock tolerance have clear semantics.
- Key rotation does not lead verifiers to trust unverified keys.
- Tokens omit unnecessary sensitive data.
- Access tokens and ID tokens are properly distinguished.
- Refresh token rotation/reuse detection/revocation are tested.
- Bearer token exposure and replay risks are evaluated.

### OIDC/Federation

- Authorization Code Flow and PKCE match the client profile.
- `state`, `nonce`, and redirect URIs are validated.
- Authorization codes are short-lived and single-use.
- Issuers are allowlisted; discovery/JWKS never load from arbitrary client-controlled URLs.
- Account linking relies on stable `issuer + subject`.
- Emails do not automatically merge two identities.
- RP logout and IdP logout are distinguished.
- Federation metadata/key rotation and partner outages are handled.

### Evidence

- OIDC integration tests and negative callback tests.
- JWT validation tests with wrong issuer/audience/signature/timestamps.
- JWKS rotation tests.
- Token revocation/refresh reuse tests.
- Federation configuration reviews.

## 11. Session Lifecycle and Browser Security

Sessions are bearer credentials that can remain valid after initial credentials change.

### Checks

- Session IDs are sufficiently random and contain no predictable data.
- Session IDs rotate after login and step-up.
- Old sessions are invalidated server-side.
- Cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, and scope attributes.
- Session IDs never appear in URLs or logs.
- Idle timeouts and absolute timeouts are enforced.
- Logout revokes sessions server-side.
- Password resets, account compromises, and admin disables trigger revocation.
- CSRF/login CSRF, XSS, clickjacking, and open redirects are evaluated.
- Session revocation propagation is tested across all nodes/regions.

### Evidence

- Cookie/configuration reviews.
- Session fixation and logout tests.
- Multi-node revocation propagation tests.
- Browser security header/CSP reviews.
- Session timeout and reauthentication tests.

## 12. Account Recovery and Identity Lifecycle

Recovery often carries lower assurance than primary login. A strong login design can be negated if helpdesk or recovery links are easily abused.

### Checks

- Recovery proofs match risk level and account type.
- Public responses do not disclose account existence.
- Recovery tokens are single-use, time-limited, and narrowly scoped.
- Tokens do not automatically grant full sessions if policy requires re-login.
- Recovery method changes require appropriate step-up/approval.
- Helpdesks never reset MFA based solely on easily guessed details.
- Notifications are sent to verified channels.
- Suspicious sessions, refresh tokens, and factors are revoked.
- Joiner/mover/leaver and offboarding processes update principals, groups, and credentials.
- Identity linking/unlinking enforces verification and auditing.

### Evidence

- Recovery positive/negative tests.
- Helpdesk procedures and training records.
- Account lifecycle workflows.
- Factor replacement/revocation audit samples.
- Session/token invalidation tests post-recovery.

## 13. Post-Authentication Authorization Boundaries

Authentication verifies the principal; authorization determines what the principal may do. Sign-off must ensure the two layers are not conflated.

### Checks

- Principals come from verified credentials, not client-supplied user IDs.
- Role/group mappings use stable issuers, subjects, and source identifiers.
- Tenant and resource scopes are enforced on the backend.
- Default deny applies to ungranted privileges.
- Role claims from browsers/headers cannot self-elevate permissions.
- Service identities cannot impersonate arbitrary users or other tenants.
- Step-up context binds to specific actions and resources.
- Separation of duties is checked for sensitive workflows.
- Admin roles enforce approvals, reviews, expiry, or just-in-time elevation where appropriate.

### Evidence

- Authorization test matrices across roles/tenants/resources.
- Negative cross-tenant tests.
- Role mapping configurations and approvals.
- Privileged access reviews.
- Audit events for role/permission changes.

A successful login followed by an HTTP 403 response can be the right behavior when a principal lacks permissions. Never treat every 403 as an authentication bug.

## 14. Error Handling, Logging, and Privacy

Sign-off must verify the system can both investigate incidents and minimize data exposure.

### Error Responses

- `401`, `403`, `429`, and `5xx` follow proper semantics.
- Login/recovery responses minimize account enumeration.
- Dependency timeouts are not reported as wrong passwords.
- Never return stack traces, SQL details, internal hostnames, or file paths.
- Retries use backoff and deadlines.

### Logging and Monitoring

- Never log passwords, OTPs, recovery codes, raw tokens, cookies, authorization codes, or private keys.
- Metric labels have bounded cardinality and contain no PII/secrets.
- Audit events record required principal references, actors, methods, outcomes, and timestamps.
- Log access enforces roles, MFA, auditing, and retention.
- Alerts have owners, severities, runbooks, and tested thresholds.
- Signals exist for credential stuffing, MFA fatigue, token replay, and recovery abuse.

### Privacy

- Collected data has documented purpose and owners.
- Pseudonymization is applied where needed for correlation.
- Retention/deletion policies exist per log type.
- Authentication data is never sent to analytics/advertising outside authorized purposes.
- Dashboards default to aggregated views.

## 15. Secure Configuration and Dependency Review

Many flaws reside not in login code, but in configurations and dependencies.

### Configurations to Inspect

- HTTPS/TLS and HSTS per deployment model.
- CORS allowlists and credential modes.
- Redirect URIs and allowed return URLs.
- Cookie domains/paths/attributes.
- Trusted proxies and header forwarding.
- CSP and third-party scripts on login pages.
- NTP/time sources and clock tolerances.
- Rate limits, bot protection, and lockout policies.
- Token lifetimes, key rotations, and cache TTLs.
- Session store access, encryption, and availability.
- KMS/HSM access policies and signing key custody.
- IdP tenants, app registrations, scopes, and consent policies.

### Dependencies

For each dependency, document owner, exchanged data, authentication method, failure modes, versions, update workflows, and trust assumptions. Never approve an integration solely on vendor reputation or generic certifications; inspect how the service is configured and used in the specific system.

## 16. Security Testing Evidence

Test reports must correspond to the exact build/configuration and prove critical invariants.

### Minimum Test Groups by Scope

- Happy paths and negative paths for each authentication method.
- Credential expiry, revocation, rotation, and replay.
- Session fixation, cookies, timeouts, logout, and multi-node revocation.
- MFA challenges, factor enrollment/removal, and recovery.
- OIDC state/nonce/PKCE/issuer/audience/redirect URIs.
- Certificate validity, trust chains, and mTLS identities.
- API key scopes, rotation, and secret exposure.
- Account enumeration, rate limits, and error contracts.
- Cross-tenant authorization and role spoofing.
- Dependency outages, clock skew, and retry behavior.
- Logging/metric/trace secret scans and privacy checks.

### Interpreting Results Correctly

- Passing tests prove specific behaviors under specific conditions.
- Skipped tests do not count as passes.
- Flaky tests must be triaged and investigated, not endlessly retried.
- Tests blocked by dependencies must be recorded as `blocked`.
- Penetration tests have scope and limitations; they do not replace all functional tests.
- Never infer security purely from code coverage percentages.

## 17. Findings and Severity

Each finding must document the issue, exploit preconditions, impact, and remediation.

### Finding Record

- ID and title.
- Component, version, and environment.
- Evidence/reference.
- Preconditions and attack path.
- Affected principals/data/trust boundaries.
- Likelihood and impact.
- Severity per organizational rubric.
- Recommended remediation.
- Owner and due date.
- Retest result.

### Example Severity Tiers

| Level | Authentication Examples |
|---|---|
| Critical | Attacker can spoof issuers/signing keys for widespread access |
| High | Hijacked sessions/tokens access sensitive data; MFA can be bypassed |
| Medium | Weak rate limits or recovery controls under specific exploit preconditions |
| Low | Missing audit details or hardening settings with limited impact |
| Informational | Observability or documentation improvements without proven exploit |

Actual rubrics must follow organizational policy and asset context. Never downgrade severity merely because fixes are hard or a release is imminent.

### Retesting

A finding can be closed only when evidence shows the fix is deployed in the relevant version/scope and tests confirm the attack path no longer works. A merged code commit not yet deployed or verified against production configs is insufficient to close an operational finding.

## 18. Residual Risk and Security Exceptions

Not every risk can be eliminated before release. Remaining risks must be documented and accepted by an authorized approver.

### Residual Risk Contents

- Remaining threats and attack paths.
- Affected assets/principals/data.
- Expected likelihood and impact.
- Existing controls and their limitations.
- Rationale for not remediating now.
- Temporary mitigating controls.
- Accountable owner.
- Authorized risk approver.
- Expiration/review date.
- Mandatory re-review triggers.

### Security Exceptions

Exceptions must be narrowly scoped, time-bound, owned, and have exit criteria. Never issue indefinite exceptions or apply one across an entire module just because a single integration is incomplete.

Re-review triggers:

- Changes to authentication methods or IdPs.
- Changes to signing keys, certificates, or token lifetimes.
- Changes to tenant models, role mappings, or recovery.
- Increased data sensitivity.
- Emergence of new exploits or related incidents.
- Exception expiration.
- Compensating controls becoming ineffective.

Risk acceptance does not turn a missing control into a passing control. Reports must retain the finding and clearly show who accepted the risk.

## 19. Approve, Conditional Approval, or Reject Decisions

Decisions should use states with clear meaning.

| Decision | When to Use | Conditions |
|---|---|---|
| Approve | Mandatory criteria met, evidence sufficient, residual risk within thresholds | Scope and version explicitly recorded |
| Conditional approval | Outstanding items controllable pre- or post-release per policy | Specific owner, deadline, compensating controls, and release gates |
| Reject / No-go | Unacceptable risk, critical missing evidence, or core control failures | Fix, retest, and resubmit |
| Deferred | Insufficient information to decide | Specify missing evidence and review date |

### Avoid Vague Conditional Approvals

A condition like “add security later” is unverifiable. Specify:

- What must be completed?
- Who is accountable?
- What is the deadline?
- Is release allowed before completion?
- Which compensating controls protect the system meanwhile?
- Who verifies and closes the condition?

If a core control is missing—such as issuer/signature validation, session revocation after account takeover, or signing key protection—do not turn it into a post-release condition without strong compensating controls and explicit sign-off from an authorized approver.

## 20. Authentication Go/No-Go Checklist

### Identity and Credentials

- [ ] Principals have stable identifiers and verified sources.
- [ ] Credentials are stored, transmitted, and verified securely.
- [ ] Password verifiers and policies meet requirements.
- [ ] MFA/passkeys/certificates are verified to required assurance.
- [ ] Factor enrollment, removal, and recovery are protected.
- [ ] Credential expiry, rotation, and revocation are effective.

### Tokens, Sessions, and Federation

- [ ] Issuer, audience, signature, algorithm, and lifetimes are verified.
- [ ] OIDC `state`, `nonce`, PKCE, and redirect URIs are checked.
- [ ] Access tokens and ID tokens are used strictly for intended purposes.
- [ ] Session IDs rotate after login/step-up.
- [ ] Cookie attributes, timeouts, logout, and revocation are verified.
- [ ] Multi-node/cache propagation has evidence.

### Authorization and Trust Boundaries

- [ ] Roles/permissions do not derive from untrusted client inputs.
- [ ] Tenant/resource ownership is enforced on the backend.
- [ ] Default deny and least privilege are enforced.
- [ ] Privileged actions require appropriate step-up/approvals.
- [ ] Gateway/proxy headers and service identities have clear trust boundaries.

### Operations and Privacy

- [ ] Logs contain no credentials or secrets.
- [ ] Monitoring/alerts have owners and runbooks.
- [ ] Incident containment and recovery have been rehearsed or tested.
- [ ] Dependency outages do not fail open.
- [ ] Time synchronization and key rotation are monitored.
- [ ] Data minimization, retention, and log access are approved.

### Governance

- [ ] Scope, build/configuration, and evidence package are recorded.
- [ ] Findings have severity, owner, due date, and retest.
- [ ] Residual risks have approvers and expiration dates.
- [ ] Conditional approvals define concrete release gates.
- [ ] Post-change re-review triggers and schedules exist.

## 21. Practical Scenario: Sign-Off for an Employee Portal

**Context:** An enterprise prepares to launch an employee portal into production. The portal uses OIDC with the enterprise IdP, passkeys for admins, MFA for sensitive actions, and server-side session cookies. The portal handles HR data and allows certain administrative actions.

### Required Evidence

1. Architecture diagrams covering browser, portal backend, IdP, directory, session store, and HR API.
2. Threat model covering phishing, token theft, session hijacking, recovery abuse, and privileged account compromise.
3. OIDC integration tests for `state`, `nonce`, PKCE, issuer, audience, signature, and redirect URIs.
4. Passkey tests for origin, RP ID, challenge, and user verification.
5. Session tests for rotation, cookie attributes, timeouts, logout, and multi-node revocation.
6. Authorization tests for tenant isolation, role mapping, and privileged actions.
7. Recovery tests for lost devices, factor replacement, and helpdesk processes.
8. Logging/privacy review and secret scans.
9. Incident runbooks for account takeover, IdP compromise, and signing key rotation.
10. Production configuration baseline and dependency owners.

### Review Finding

The review finds that the session cookie rotates in the browser, yet the old session ID is not invalidated in one node cache. This creates a session fixation/hijacking path with far greater impact than a UI defect.

### Decision

- Do not approve release until session revocation is verified across all nodes.
- Engineering owner fixes cache invalidation and adds integration tests.
- Security reviewer retests using the old session across every region.
- Operations owner confirms dashboards detect revocation propagation failures.
- Once evidence passes, the approver records the decision against the specific build/configuration.

This example shows sign-off rests on verifiable controls and release conditions, not merely ticking off a document list.

## 22. Sample Security Sign-Off Record

Illustrative JSON decision record. Actual data must conform to the organization's governance system.

~~~json
{
  "review_id": "SEC-REV-2026-042",
  "system": "employee-portal",
  "scope": {
    "environment": "production",
    "release": "4.2.0",
    "flows": ["oidc-login", "passkey-step-up", "session-cookie", "account-recovery"]
  },
  "reviewers": {
    "engineering_owner": "portal-engineering",
    "security_reviewer": "application-security",
    "risk_approver": "system-risk-owner"
  },
  "evidence": [
    "architecture-v4.2",
    "threat-model-v3",
    "oidc-test-report-118",
    "session-revocation-test-24",
    "privacy-review-19"
  ],
  "findings": {
    "open_critical": 0,
    "open_high": 0,
    "open_medium": 1,
    "open_low": 2
  },
  "decision": "conditional_approval",
  "conditions": [
    {
      "id": "COND-01",
      "requirement": "Complete log retention configuration review",
      "owner": "operations",
      "due_date": "2026-12-05",
      "release_gate": false
    }
  ],
  "residual_risk_owner": "system-risk-owner",
  "review_again_on": ["identity-provider-change", "session-policy-change", "new-critical-finding"]
}
~~~

Never put passwords, tokens, keys, raw user identifiers, or unnecessary personal data into sign-off records. Evidence references should point to access-controlled document stores.

## 23. Testing the Sign-Off Process

The sign-off process itself should be tested to avoid approving the wrong version, missing findings, or accepting risks without authority.

| Case | Expected Outcome |
|---|---|
| Scope omits release/build | Cannot approve |
| Evidence belongs to an older build | Must update or assess impact |
| Threat model missing key trust boundary | Review blocked or gap explicitly recorded |
| Critical flow tests skipped | Does not count as pass |
| Open critical finding | No-go per policy |
| Open high finding without valid risk acceptance | No-go |
| Conditional approval missing owner/deadline | Invalid |
| Risk approver lacks authority | Escalate to higher approval level |
| Fixed finding not yet retested | Remains open |
| Release config differs from reviewed config | Requires re-evaluation |
| IdP/signing key changed post-sign-off | Triggers re-review |
| Exception expired | Requires approved review/renewal |
| Evidence contains secrets | Reject storage and handle per incident/data policy |
| Sign-off record modified | Version history/audit exists |
| Monitoring/runbook lacks owner | Operational criteria not met |

## 24. When must you re-review?

Sign-off is not a permanent approval. Re-review when changes alter threats, trust, or controls:

- Adding or changing IdPs, federation partners, or authentication methods.
- Changing password/MFA/passkey/recovery policies.
- Changing issuers, signing keys, certificate authorities, or token validation.
- Changing session lifetimes, cookies, logout, or revocation architectures.
- Changing gateways, reverse proxies, trusted headers, or network boundaries.
- Changing role mappings, tenant models, or privileged access.
- Adding sensitive data or broadening token audiences.
- Changing major dependencies or migrating clouds/regions.
- Incidents, exploits, or critical findings emerging.
- Expiration of residual risks/exceptions.

Minor changes may not require repeating the entire review. Use impact analysis to identify what needs retesting and who has authority to approve.

## 25. Security Sign-Off Completion Checklist

- [ ] Scope, build, environment, and authentication flows are defined.
- [ ] Owners, reviewers, and approvers have clear accountability.
- [ ] Architecture/data flows and trust boundaries are up to date.
- [ ] Threat model covers credential theft, phishing, replay, and recovery abuse.
- [ ] Passwords, MFA, passkeys, certificates, and workload credentials are reviewed per scope.
- [ ] Tokens, OIDC/federation, sessions, and revocation are verified.
- [ ] Authorization boundaries, role mappings, and tenant isolation are verified.
- [ ] Recovery, helpdesk, and factor replacement are evaluated.
- [ ] Error handling, logging, monitoring, and privacy are reviewed.
- [ ] Dependencies, secure configurations, and key management have owners.
- [ ] Test evidence ties to the right build/configuration and contains no secrets.
- [ ] Findings include severity, remediation, owner, deadline, and retest.
- [ ] Residual risks are recorded and accepted by authorized owners.
- [ ] Conditional approvals specify concrete conditions, release gates, and deadlines.
- [ ] Incident containment, recovery, and operational runbooks are ready.
- [ ] Decision record includes version, approver, scope, and review triggers.

## Key Takeaways

Security sign-off is a scoped and time-bound decision grounded in evidence across threat models, credentials, MFA/passkeys, certificates, tokens, sessions, federation, recovery, authorization, privacy, and operations. A successful login or a green test suite does not by itself prove an entire system is secure.

Explicitly record findings, residual risks, owners, and approval authority; use approve, conditional approval, or reject with verifiable conditions. Sign-off must bind to the exact build/configuration and be revisited whenever trust boundaries, IdPs, credentials, sessions, recovery, or threats change.
