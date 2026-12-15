# Credential policy test

> **Chapter:** Testing  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Learners learn how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Verifying credential management and usage policies across the entire lifecycle; checking creation, storage, verification, enrollment, usage, rotation, recovery, and revocation requirements for passwords, MFA, passkeys, certificates, API keys, tokens, sessions, and workload identities; detecting policy bypasses, inconsistent configurations, and weak fallback paths.

## Learning objectives

After this lesson, learners can:

1. Explain credential policy testing and distinguish it from testing a single login flow.
2. Translate credential policies into testable requirements and acceptance criteria.
3. Build a testing matrix by credential type, principal, assurance level, and lifecycle state.
4. Test password policies, password blocklists, password hashing, and verifier upgrades.
5. Test MFA, passkeys, certificates, API keys, tokens, and sessions against their respective policies.
6. Verify that credential enrollment, rotation, recovery, disabling, and revocation are consistent across endpoints.
7. Detect weak fallbacks, policy downgrades, credential reuse, replay, and privilege escalation.
8. Design positive, negative, boundary, concurrency, resilience, and regression tests.
9. Automate testing using safe fixtures, API tests, integration tests, and browser tests.
10. Assess findings based on exploitability, impact scope, and degraded assurance level.

## 1. What is a credential policy test?

A **credential policy test** is the process of verifying that a system enforces the rules governing how credentials are created, stored, verified, used, changed, recovered, and revoked.

Credentials can be passwords, passkeys, OTP authenticators, certificates, API keys, client secrets, private keys, access tokens, refresh tokens, or session credentials. Each type has its own lifecycle, characteristics, and risks. A policy is only secure when every path capable of using a credential complies with its corresponding rules.

For example, a system specifies:

- Passwords must meet length requirements and be rejected if on the blocklist.
- Privileged accounts must use phishing-resistant MFA.
- Passkey registration requires a session authenticated with sufficient assurance.
- Client certificates must be valid and have a valid identity mapping.
- API keys may only be used within their granted scope, tenant, and validity period.
- Access tokens must match the issuer, audience, lifetime, and token profile.
- Revoked sessions must not be able to continue accessing resources.
- Recovery must not become a path to bypass MFA.

Credential policy testing verifies those rules across primary flows, secondary endpoints, internal APIs, background jobs, and failure scenarios.

### Policy testing vs. login testing

A login test might only verify that a valid username/password succeeds in logging in. Credential policy testing also checks:

- Are passwords created and stored properly?
- Are compromised credentials rejected?
- Does enrollment/removal require step-up authentication?
- Can a weak factor substitute for a strong factor outside policy?
- Can a token be used for the wrong audience?
- Do revoked credentials still work on other nodes?
- Do recovery, support, and legacy endpoints enforce the same policy?

The goal is to verify that the policy is enforced system-wide, not just on the login screen.

## 2. Distinguishing credentials, authenticators, identities, and authorization

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity** | The subject represented by the system. | User subject, workload principal. |
| **Credential** | Evidence or secret material used to prove control. | Password, private key, API key. |
| **Authenticator** | Device/software or mechanism generating authentication evidence. | Passkey authenticator, TOTP app, security key. |
| **Authentication policy** | Rules specifying which credentials/factors are accepted in which contexts. | Admins require phishing-resistant MFA. |
| **Authentication assurance** | Level of confidence in the authentication process per policy/profile. | Recent step-up with user verification. |
| **Authorization** | Decision on what a principal can do on which resources. | User can read profiles belonging to their tenant. |

A valid credential does not automatically grant access to every resource. Conversely, a user with an appropriate role still cannot bypass authentication requirements when their credential or session does not satisfy the policy.

### Do not conflate factors of the same nature

Two different passwords still belong to the same knowledge factor type. A password plus a security question does not necessarily create independent MFA. Testing must verify that factors are genuinely of different categories and independent by design, rather than merely counting UI steps.

## 3. Defining scope and test assets

Before writing test cases, map where credentials are created, verified, stored, transmitted, and revoked.

~~~mermaid
flowchart TD
    U["User / workload identity"] --> E["Enrollment and provisioning"]
    E --> C["Credential store / key store"]
    U --> A["Authentication endpoint"]
    C --> A
    A --> P["Policy evaluation"]
    P --> S["Session / token issuance"]
    S --> R["Resource API"]
    A --> V["Recovery / rotation / revoke"]
    V --> C
    V --> S
    A --> L["Audit and security events"]
    V --> L
~~~

### Assets to consider

- Password verifiers, salts, and pepper references.
- Passkey credential IDs, public keys, and authenticator metadata.
- TOTP seeds, OTP challenge states, and recovery codes.
- Certificates, trust bundles, private key references, and revocation states.
- API key verifiers, key IDs, scopes, owners, and expiries.
- OAuth client credentials, access tokens, and refresh-token families.
- Session identifiers, session stores, and device bindings.
- Workload identities, service accounts, and role mappings.
- Recovery emails/phones and support approvals.
- Policy configurations, exceptions, allowlists, and versions.
- Audit events, policy decisions, and test evidence.

### Scope to specify explicitly

- Environment: local, test, staging, or approved production.
- Principal: regular user, admin, service, partner, tenant.
- Credential type and authentication method.
- Endpoints, APIs, UI, background jobs, and legacy paths.
- Policy version, feature flags, and configuration sources.
- Data classification and impact if tests fail.

Do not run destructive tests, high-volume brute force, or bulk revocations in production without approval, bounds, and a rollback plan.

## 4. Translating policies into testable requirements

Policies written in natural language are often ambiguous. Translate them into specific conditions, scopes, and expected results.

### Conversion examples

| Policy statement | Test condition | Expected result |
| --- | --- | --- |
| Admins must use phishing-resistant MFA. | Admin has only password or password + SMS. | Privileged login cannot complete; an accepted factor is required. |
| API keys have an expiry. | Use key before and after expiration timestamp. | Allowed per scope before expiry; rejected after expiry. |
| Passwords on the blocklist are prohibited. | Set a test password belonging to the banned list. | Server rejects and does not store a new verifier. |
| Session revocation must take effect. | Use session reference after revocation. | API rejects request within SLA. |
| Certificates must have the right purpose. | Use certificate with wrong EKU or SAN mapping. | Authentication is rejected. |
| Recovery must not bypass MFA. | Use recovery flow to replace factor for an admin. | Requires assurance/approval per policy. |

### Attributes each policy needs

- Policy ID and version.
- Applicable principals/roles/tenants.
- Credential type.
- Preconditions and exceptions.
- Enforcement point.
- Expected deny/allow behavior.
- Audit events to emit.
- Owner and effective date.
- Test ID and evidence.
- Handling when dependencies are unavailable.

Do not test only the policy engine. Verify that every endpoint and service actually calls the right version of the policy.

## 5. Credential policy matrix

A matrix helps uncover areas lacking tests or tested through only a single access path.

| Credential | Create/enroll | Verify/use | Rotate/change | Revoke/recover |
| --- | --- | --- | --- | --- |
| Password | Strength, blocklist, confirmation. | Correct/incorrect, rate limit. | Change, history, reset. | Disable/reset and session response. |
| TOTP/push MFA | Bind to right account and challenge. | Valid, invalid, expired, replay. | Re-enroll, factor replacement. | Remove, recovery, and audit. |
| Passkey | Challenge, origin, RP ID, user verification. | Assertion signature and challenge. | Add/remove credential. | Revoke, lost device recovery. |
| Certificate | Issuer, SAN, EKU, key binding. | Chain, expiry, revocation. | Renew, key rollover. | Revoke and trust update. |
| API key/client secret | Entropy, owner, scope. | Scope, tenant, expiry. | Overlap rotation. | Revoke and usage review. |
| Access/refresh token | Issuance policy. | Issuer, audience, scope, time. | Refresh/rotation. | Grant/session revoke. |
| Session | Session creation and cookie policy. | Binding, timeout, access. | Rotate/renew. | Logout, revoke, global sign-out. |
| Workload identity | Provisioning/attestation. | Principal and audience. | Certificate/token renewal. | Deprovision and deny. |
| Recovery credential | Channel verification and issuance. | One-time and purpose-bound. | Regenerate/change channel. | Consume, expire, revoke. |

## 6. Test case design and test oracles

A test case must specify initial conditions, actions, expected results, and evidence.

### Test case structure

| Field | Content |
| --- | --- |
| Test ID | Stable identifier. |
| Policy ID/version | Rule being tested. |
| Principal fixture | Synthetic user/service/role/tenant. |
| Credential fixture | Test credential and state. |
| Preconditions | Account, session, policy, and dependency state. |
| Steps | Ordered sequence of operations. |
| Expected result | Allow, deny, challenge, or state transition. |
| Security invariant | Condition that must not be violated. |
| Evidence | Redacted response, event ID, audit reference. |
| Cleanup | Revoke fixtures, delete sessions, and reset state. |

### Test oracle

A test oracle is the criterion determining the correct outcome. For example, after revoking an API key:

- API requests using the old key are rejected.
- The new key works within its granted scope.
- Audit records successful revocation.
- Usage counter of the old key does not increment from blocked requests.
- Replicas do not continue accepting the old key beyond the revocation SLA.

Checking only HTTP status is insufficient when state, audit, and downstream behavior must be verified.

## 7. Testing password policies

Password policies must balance guess resistance against usability and password manager support.

### Conditions to test

- Minimum/maximum length per policy.
- Unicode, special characters, whitespace, and normalization.
- Long passwords are processed without silent truncation.
- Blocklist containing common or known breached passwords.
- New password cannot match the current password if policy forbids it.
- Password confirmation does not create a side channel.
- Password reset/change requires sufficiently strong verification.
- Rate limits for password verification.
- Disabled/suspended accounts cannot authenticate solely with a correct password.
- Password changes apply consistently across API, web, and mobile.

### Length and composition

Do not test under the assumption that every password must contain a fixed set of uppercase letters, digits, and symbols if current policy does not require it. Verify actual requirements, prioritizing length, blocklists, password manager support, and anti-guessing.

Maximum limits must be large enough not to hinder valid passphrases while protecting against overly long requests causing resource exhaustion. Test values near boundaries and Unicode encodings.

### Expiration

Do not assume passwords must expire periodically unless there are signs of compromise or a specific policy requirement. If the organization enforces expiration, test warnings, grace periods, reset flows, session handling, and avoidance of unintended lockouts.

## 8. Testing password verifiers and storage

Password verifiers must use dedicated password hashing, unique salts, and configurations matching the threat model.

### Tests

- Passwords are not stored in plaintext or reversible encryption.
- Each password has a unique salt.
- Appropriate password hashing such as Argon2id or an organization-approved choice is used.
- Cost/work factors are configured and upgradable.
- Pepper, if used, is managed separately from the database.
- Sensitive passwords or verifiers are never written to logs/traces.
- Timing and error responses do not reveal password correctness outside policy.
- Password changes create a new verifier without breaking account mappings.
- Migrations from legacy algorithms do not downgrade cost or retain weak verifiers indefinitely.
- Backup/restore preserves verification capability without exposing peppers/keys.

### Testing migrations

Some systems upgrade verifiers after a user logs in successfully. Tests must verify:

1. A correct password against the old verifier is accepted.
2. After authentication, the verifier is upgraded per policy.
3. A wrong password does not trigger rehashing.
4. Two concurrent logins do not overwrite the new verifier with the old verifier.
5. KMS/pepper provider failures follow explicit fail-policy behavior.

Do not implement password hashing algorithms yourself in the test harness. Use vetted implementations and dedicated fixtures.

## 9. Testing MFA policies

MFA policies must specify accepted factors by principal, transaction, and risk.

### Enrollment

- Only verified accounts may add factors.
- Enrollment requires an appropriate authentication context.
- Challenges bind to the right user, session, and transaction.
- New factors do not elevate privileges before verification.
- Adding or removing factors emits audit events.
- Admin accounts cannot choose fallbacks weaker than policy.

### Verification

- Correct, wrong, expired, and already-used OTPs.
- Push approve, deny, timeout, and challenge replay.
- Number matching/context is checked if deployed.
- Retry and resend limits.
- OTPs from other accounts are not accepted.
- Login cannot complete when a required factor fails.
- Concurrent requests cannot consume one challenge multiple times.

### Factor independence

Password + security question are still two factors from the same knowledge category. Policy tests must verify that factors belong to accepted categories or profiles rather than just counting screens.

### Fallback

- Fallbacks require equivalent assurance or are explicitly allowed by policy.
- SMS/email OTP does not silently replace phishing-resistant MFA for admins.
- Recovery codes are one-time use and revocable/regenerable.
- Support overrides have approvals, expiry, and audit trails.
- No legacy endpoints bypass MFA.

## 10. Testing passkey and WebAuthn policies

Passkey policies must test registration, authentication, lifecycle, and account recovery.

### Registration

- Fresh, random, time-limited challenges.
- Origin matches the configured RP origin.
- RP ID hash is accurate.
- Registration binds to the right authenticated account.
- Public key and credential ID are stored for the right subject.
- User verification satisfies policy.
- Attestation is handled per policy; never assume all attestations must be trusted by default.
- Duplicate credentials and invalid credential formats are handled safely.
- Enrollment events and notifications are emitted.

### Authentication

- Valid assertion signature.
- Unused and unexpired challenge.
- Correct origin/RP ID.
- Credential belongs to the account or discoverable flow is handled per policy.
- User presence/user verification meets requirements.
- Assertion replay is rejected.
- Revoked credentials are rejected.
- Credential counter is interpreted according to authenticator type/profile; do not treat a value of 0 as automatic proof of cloning.

### Policy downgrade

If an account requires passkeys or phishing-resistant factors, test password-only, email link, support reset, and legacy login paths. All fallback paths must comply with defined policies.

## 11. Testing certificate policies

Certificates can authenticate workloads, clients, or users depending on the architecture. Both PKI validation and identity mapping must be tested.

### Certificate validation

- Chain to a trusted CA.
- Validity period and clock skew.
- Subject Alternative Name (SAN) mapping.
- Extended Key Usage (EKU) matches purpose.
- Key usage and key algorithm comply with policy.
- Revocation via CRL/OCSP or equivalent status mechanism.
- Issuer and trust domain match the environment.
- Certificates cannot be misused across staging and production.

### Lifecycle

- Provisioning certificates to the right workload.
- Private keys are protected and not exported outside policy.
- Renewal prior to expiry.
- Key rotation and overlap.
- Revocation of compromised certificates.
- Verification that old connections/tokens are no longer accepted within SLA.
- Audit records issuer, serial/fingerprint reference, and action without logging private keys.

### Negative tests

Use expired certificates, wrong SANs, wrong EKUs, untrusted chains, revoked certificates, and certificates from other workloads. Expected result is rejection at the proper trust boundary.

## 12. Testing API key and client secret policies

API keys are typically bearer secrets; client secrets also require protection as credentials.

### Creation

- Sufficient entropy by design.
- Key ID separated from secret value.
- Secret displayed only via secure mechanisms.
- Owner, purpose, environment, tenant, and scope are recorded.
- Explicit expiry/rotation policy.
- Secret verifier stored appropriately, avoiding plaintext if hashing is supported by design.

### Usage

- Only granted endpoints and scopes are permitted.
- Tenant/resource checks enforced.
- Expired or disabled keys are rejected.
- Rate limits per client/key.
- Keys are not passed via URL/query string.
- Secrets or authorization headers are not logged.
- Keys from other environments are rejected.

### Rotation and revocation

- New key created before old key expires if overlap is used.
- Clients switch to the new key.
- Usage of the old key is monitored.
- Revoking the old key causes new requests to be rejected.
- Any secret appearing in repositories/logs must be treated as compromised.
- Owners are notified via trusted channels when a key is revoked.

## 13. Testing access token and refresh token policies

Token policies define issuer, audience, scope, lifetime, binding, and grant lifecycle.

### Access tokens

- Signature or introspection is verified.
- Exact issuer.
- Audience matches the resource server.
- `exp`/`nbf` and clock skew per policy.
- Appropriate token type/profile.
- Scopes sufficient for the action without over-privileging.
- Tenant/resource context verified.
- ID tokens cannot be used in place of access tokens.
- Sender constraints checked if tokens are bound to a certificate/DPoP key.

### Refresh tokens

- Bound to the right client/session/user per grant.
- Rotation works per policy.
- Reuse detection catches rotated old tokens.
- Family revocation takes effect.
- Expiry and inactivity timeouts are enforced.
- Clients cannot refresh disabled grants.
- Tokens do not appear in logs or URLs.

### Policy consistency

API gateways and resource servers must not interpret issuer, audience, or scopes differently. Test each resource server directly and check gateway-bypass paths if the architecture permits them.

## 14. Testing session credential policies

Session IDs/cookies serve as bearer credentials in many web applications.

### Cookie policies

- `Secure` sent only over HTTPS.
- `HttpOnly` restricts JavaScript from reading cookies.
- `SameSite` fits the flow.
- Minimal `Domain`/`Path`.
- `__Host-` or `__Secure-` prefixes if usage conditions are met.
- Never place session IDs in URLs.
- Never store raw cookies in logs/traces.

### Session lifecycle

- Session ID rotates after login and appropriate step-ups.
- Old anonymous sessions cannot be used as authenticated sessions.
- Idle timeouts and absolute timeouts are enforced.
- Logout revokes server-side.
- Password resets or account suspensions handle sessions per policy.
- Session concurrency/device limits work properly.
- Old sessions are rejected after revocation within SLA.
- Refresh/renewal does not extend sessions past policy limits.

### Boundary tests

Test right before, at, and right after expiry; clock skew; concurrent requests; session store outages; stale node caches; repeated logouts; and back-button behavior.

## 15. Testing workload identity and service credential policies

Workload identities must be tested as distinct principals, separate from user identities.

### Provisioning and attestation

- Workloads only receive identities from trusted platforms/providers.
- Subject, namespace, service account, and environment are allowlisted.
- Spoofed pods/workloads cannot obtain identities.
- Tokens/certificates have the target service audience.
- Dev/staging identities are rejected in production.
- Decommissioning a workload revokes its credentials.

### Usage

- Services call only allowlisted APIs.
- Scopes do not exceed responsibilities.
- Secret managers issue secrets only to the right workloads.
- mTLS peer identities are verified.
- Token exchanges preserve subject/actor without privilege escalation.
- Credential rotation does not leave authentication gaps.

### Negative tests

Test workloads with wrong namespaces, service accounts, issuers, audiences, certificates, or deployment identities. APIs must reject and emit appropriate audit events.

## 16. Testing recovery and credential replacement

Recovery is part of credential policy, not an isolated support function.

### Password recovery

- Reset tokens have sufficient entropy, short TTL, and one-time use.
- Tokens bind to the right account and purpose.
- Used/expired tokens are rejected.
- Reset requests do not reveal account existence.
- New passwords comply with policy and blocklists.
- Old sessions/tokens are handled per policy.
- Notifications are sent to verified channels.

### MFA/passkey recovery

- Recovery proof matches account assurance.
- Never automatically drop MFA for admins using only weak email/phone checks.
- Recovery codes are one-time and regenerable.
- Changing recovery methods requires step-up/approval per policy.
- Support overrides have audit trails, owners, and expiry.
- Old authenticators are revoked upon replacement per policy.
- Users receive notifications via previously registered channels.

### Recovery must not be a bypass path

Test all support, legacy, mobile, and admin endpoints. A strong login policy paired with a weak helpdesk reset still leads to account takeover.

## 17. Testing policy consistency and bypasses

A policy may be enforced in the UI yet bypassed through an API or legacy endpoint.

### Paths to test

- Web login and mobile login.
- API login and token endpoints.
- Password reset/change.
- MFA enrollment/removal.
- Passkey registration/removal.
- Account recovery and helpdesk.
- SSO callbacks and federation linking.
- Session refresh and logout.
- Admin consoles and support APIs.
- Background jobs, migrations, and service-to-service flows.

### Policy drift

- Different endpoints apply different factors to the same principal.
- Feature flags cause one replica to enforce an old policy.
- Tenant overrides lack authorization checks.
- Caches retain revoked policies.
- Legacy endpoints skip the policy engine.
- API gateways and backends interpret scopes differently.

Tests should compare policy decisions for the same principal/context across different entry points and versions.

## 18. Positive, negative, boundary, and concurrency tests

A complete test suite requires multiple layers.

### Positive

- Valid, correctly scoped, active credentials.
- Factors meeting assurance requirements.
- Certificates matching the trust domain.
- API keys matching the tenant.
- Recovery completing per policy.

### Negative

- Wrong, revoked, expired, or disabled credentials.
- Wrong issuer/audience/SAN/EKU.
- Insufficient factor assurance.
- Token replay or refresh reuse.
- Actor/tenant mismatch.
- Legacy endpoints bypassing policy.

### Boundary

- Right before/after expiry.
- Passwords at exact length limits.
- Rate limits near thresholds.
- Certificates nearing expiry.
- Token clock skew.
- Recovery token immediately after consumption.
- Policy version changing mid-request.

### Concurrency

- Two requests using the same one-time OTP.
- Two requests consuming the same recovery token.
- Two sessions rotating simultaneously.
- Credential revoked while a request is in flight.
- Two admins modifying factors simultaneously.
- Multiple replicas reloading policies concurrently.

Expected results must clearly state whether one or multiple requests may succeed and what the final state must be.

## 19. Resilience and failure-mode tests

Credential policies must remain safe when dependencies fail.

| Dependency | Failure scenario | Expected behavior to define |
| --- | --- | --- |
| Policy service | Timeout/unavailable. | Do not silently skip policy; fail behavior per risk level. |
| Secret manager | Unable to retrieve credentials. | Do not use expired secrets outside policy. |
| KMS/HSM | Signing/decryption unavailable. | Do not fall back to weak or hardcoded keys. |
| IdP | Outage or stale metadata. | Explicit policy for existing sessions and new logins. |
| Session store | Read/write errors. | Do not create fake sessions; revocation semantics preserved. |
| Certificate status | OCSP/CRL unavailable. | Per policy fail mode; never accept all certificates by default. |
| Audit pipeline | Broker/storage outage. | Durable queue/outbox for mandatory events. |
| Clock source | Clock skew. | Do not accept tokens/challenges outside allowed windows. |

Do not default to fail-open just to preserve availability. For each credential type, evaluate the impact of false acceptance versus false rejection.

## 20. Test fixtures and protecting test data

Tests need sufficient diversity without using real credentials.

### Recommended fixtures

- Regular users, admins, suspended users, and deprovisioned users.
- Users with password-only, MFA, passkeys, and multiple factors.
- Multi-tenant users.
- Valid and invalid synthetic workload identities.
- Active, expired, revoked, and narrow-scoped API keys.
- Valid, expired, revoked, wrong-SAN/EKU certificates.
- Tokens with right issuer/audience and wrong profile.
- Active, idle-expired, absolute-expired, and revoked sessions.
- Active, expired, consumed, and wrong-purpose recovery tokens.

### Protecting fixtures

- Use test domains and sandbox providers.
- Never use production passwords/tokens.
- Keep secrets out of source code or test reports.
- Mask/redact browser storage and HTTP headers.
- Delete sessions, revoke keys, and reset accounts after tests.
- Isolate test tenants from real user data.
- Restrict CI runner permissions and maintain test audit logs.

## 21. Automation and testing in CI/CD

Credential policies should have tests across multiple layers.

| Layer | Content |
| --- | --- |
| Unit | Policy evaluator, expiry, scope mapping, verifier rules. |
| Integration | Databases, secret providers, IdPs, session stores, and key services. |
| API contract | All endpoints enforce the same policy contract. |
| Browser/mobile E2E | Enrollment, login, step-up, recovery, and logout. |
| Protocol conformance | WebAuthn, OIDC, SAML, mTLS, and token profiles. |
| Security regression | Replay, bypass, downgrade, revoked credentials. |
| Resilience | Timeouts, stale caches, rotations, and dependency outages. |
| Deployment validation | Policy versions, secret injection, and environment isolation. |

### Suggested pipeline

~~~mermaid
flowchart TD
    A["Policy change / code change"] --> B["Static config and secret scan"]
    B --> C["Unit policy tests"]
    C --> D["Integration and API contract tests"]
    D --> E["Credential lifecycle E2E"]
    E --> F["Security regression and resilience"]
    F --> G["Review evidence and coverage"]
    G --> H["Controlled deployment"]
    H --> I["Post-deploy policy verification"]
~~~

Do not run tests only on code changes. Policy configurations, issuer metadata, certificate trust bundles, and feature flags must also trigger regression tests.

## 22. Java: testable policy decision model

Example illustrating a policy determining required factors by principal and action:

~~~java
import java.util.Set;

public record CredentialContext(
        String principalType,
        String role,
        String action,
        Set<String> verifiedFactors,
        boolean accountActive
) {}

public record PolicyDecision(
        boolean allowed,
        String reasonCode,
        Set<String> requiredFactors
) {}

public final class CredentialPolicy {

    public PolicyDecision evaluate(CredentialContext context) {
        if (!context.accountActive()) {
            return new PolicyDecision(
                    false,
                    "account_inactive",
                    Set.of()
            );
        }

        if ("admin".equals(context.role())) {
            Set<String> required = Set.of("passkey_uv");
            boolean satisfied = context.verifiedFactors().containsAll(required);

            return new PolicyDecision(
                    satisfied,
                    satisfied ? "policy_satisfied" : "phishing_resistant_factor_required",
                    required
            );
        }

        return new PolicyDecision(
                context.verifiedFactors().contains("password"),
                "standard_policy",
                Set.of("password")
        );
    }
}
~~~

This is a simple example, not a production policy engine. Real systems require policy versions, tenants, authentication freshness, risk context, factor binding, exceptions, and auditing. Never treat client-submitted factor names as proof; `verifiedFactors` must come from a trusted verifier.

### Testing policy decisions

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

class CredentialPolicyTest {

    private final CredentialPolicy policy = new CredentialPolicy();

    @Test
    void inactiveAccountIsDenied() {
        var context = new CredentialContext(
                "user", "admin", "change_role",
                Set.of("passkey_uv"), false
        );

        var decision = policy.evaluate(context);

        assertFalse(decision.allowed());
        assertEquals("account_inactive", decision.reasonCode());
    }

    @Test
    void adminWithoutRequiredFactorIsDenied() {
        var context = new CredentialContext(
                "user", "admin", "change_role",
                Set.of("password"), true
        );

        var decision = policy.evaluate(context);

        assertFalse(decision.allowed());
        assertEquals(
                "phishing_resistant_factor_required",
                decision.reasonCode()
        );
    }

    @Test
    void adminWithRequiredFactorIsAllowed() {
        var context = new CredentialContext(
                "user", "admin", "change_role",
                Set.of("password", "passkey_uv"), true
        );

        assertTrue(policy.evaluate(context).allowed());
    }
}
~~~

These tests only verify the example logic. Integration tests must verify that factors are emitted by verifiers after checking signatures/challenges, not fabricated by callers.

## 23. Audit and evidence for credential policy tests

Every security test must retain enough evidence to confirm the policy was enforced.

### Evidence to collect

- Test ID and policy ID/version.
- Principal fixture reference.
- Credential type and state, without storing secrets.
- Endpoint/service and environment.
- Request ID/correlation ID.
- Expected/actual decisions.
- Reason codes.
- Audit event references.
- Policy version and configuration snapshot.
- Timestamp and cleanup result.

### Do not store

- Real passwords or test passwords in shared reports.
- OTPs, recovery codes, tokens, cookies, and private keys.
- Raw HTTP Authorization headers.
- Secret manager responses.
- Full certificate private key material.

If proving a credential was rejected is necessary, store safe references/hashes or fixture IDs; never store actual usable credentials.

## 24. Evaluating findings and reporting

Findings must identify the violated policy, exploitation conditions, and impact.

| Level | Example |
| --- | --- |
| Critical | Authentication or MFA policy bypass across multiple privileged accounts; broad-privilege credential accepted system-wide. |
| High | Recovery bypass, revoked token/session still accesses sensitive data, workload identity spoofed. |
| Medium | Policy inconsistency on secondary endpoints, expiry/rotation exceeding SLA, weak rate limiting within bounded scope. |
| Low | Missing audit fields or unclear policy messages without direct bypass. |
| Informational | Improvements to coverage, testability, or policy documentation. |

Severity must factor in principal, asset, assurance, exploitability, tenant count, data sensitivity, and compensating controls. Do not rank severity solely by technical name.

### Finding structure

- Title and finding ID.
- Affected policy ID/version.
- Credential/principal type.
- Affected endpoints/services/environments.
- Preconditions and test fixtures.
- Steps to reproduce in an approved environment.
- Expected vs. actual behavior.
- Redacted evidence.
- Impact, scope, and severity rationale.
- Recommendation and owner.
- Retest result.

## 25. Practical example: Learning Platform

Learning Platform has learners, instructors, staff admins, and internal services.

### Policies

- Learners use passwords combined with MFA or passkeys per configuration.
- Staff admins require phishing-resistant MFA.
- Passwords on the blocklist are rejected.
- Integration API keys only have catalog-read scope.
- Access tokens have an audience specific to the Enrollment API.
- Revoked sessions must be rejected across all API nodes.
- Recovery replacing authenticators requires appropriate assurance and approval.

### Test plan

1. Create fixtures for learner, instructor, admin, and service client.
2. Test password length, blocklist, Unicode, and password change.
3. Verify verifiers are not stored in plaintext and hashes upgrade per policy.
4. Attempt admin login with password only; expect deny or challenge.
5. Enroll passkeys with valid and invalid challenges/origins.
6. Use a catalog API key to call a write endpoint; expect deny.
7. Send a Learning API audience token to the Enrollment API; expect deny.
8. Revoke a session and send requests across all nodes.
9. Attempt email-only recovery for an admin; expect no policy bypass.
10. Rotate workload certificates and verify old certificates cannot open new connections.
11. Cross-check audit events and policy versions for every decision.
12. Rerun the full regression suite after policy changes.

### Example finding

Tests discovered that the Staff Console requires passkeys for admins, yet the recovery endpoint lets support remove factors with only email confirmation. This is a policy bypass via fallback. The finding must describe actor, subject, recovery endpoint, missing assurance, impact, and test evidence. Corrective action may require step-up/approval, audit, and notification; retesting must prove web, API, and support paths all comply.

## 26. Comprehensive test matrix

| Group | Representative test | Expected result |
| --- | --- | --- |
| Password strength | Password below/at/above boundary. | Policy enforced; no silent truncation. |
| Password blocklist | Common/compromised password fixture. | Rejected. |
| Password verifier | Inspect DB fixtures and logs. | No plaintext; hash config meets policy. |
| Password migration | Login with legacy verifier. | Rehash only after successful verification. |
| MFA enrollment | Enroll from insufficient-assurance session. | Denied or requires step-up. |
| MFA verification | Wrong/expired/replayed OTP. | Rejected and audited. |
| MFA fallback | Admin switches to SMS/email. | No downgrade outside policy. |
| Passkey registration | Wrong origin/RP ID/challenge. | Registration rejected. |
| Passkey authentication | Assertion with wrong signature or replayed challenge. | Authentication rejected. |
| Certificate | Expired/revoked/wrong SAN/EKU. | TLS/client authentication rejected. |
| API key | Wrong scope/tenant/expiry. | Request rejected. |
| API key rotation | Use old key after revocation. | Old key cannot open new requests. |
| Access token | Wrong issuer/audience/exp/type. | Resource server rejects. |
| Refresh token | Reuse rotated token. | Detection/revocation per policy. |
| Session | Old session after logout/revocation. | Backend rejects. |
| Workload identity | Wrong namespace/service account. | Identity not issued or not accepted. |
| Recovery | Reset/re-enroll with weak proof. | Does not bypass assurance. |
| Policy consistency | Same context across web/API/mobile/legacy. | Consistent decisions. |
| Concurrency | Two requests consume one-time code. | Only one accepted. |
| Resilience | Policy/secret provider outage. | Fail behavior matches policy. |
| Audit | Inspect events and reason codes. | Evidence present, no secrets. |
| CI regression | Run tests after policy/config change. | Regression detects drift. |

## 27. Credential policy test checklist

- [ ] Policies have clear ID/version, owner, and principal/tenant scope.
- [ ] A credential type × lifecycle × endpoint matrix exists.
- [ ] Password length, blocklists, Unicode, and verifiers are tested.
- [ ] Passwords are not stored in plaintext; hashing/salt/pepper match policy.
- [ ] MFA factor independence and phishing resistance are verified.
- [ ] Enrollment/removal/step-up/fallback follow the same policy.
- [ ] Passkeys test challenge, origin, RP ID, signature, and user verification.
- [ ] Certificates test chain, SAN, EKU, expiry, revocation, and rotation.
- [ ] API keys/client secrets test scope, owner, expiry, storage, and revocation.
- [ ] Tokens test issuer, audience, scope, time, type, and sender binding.
- [ ] Sessions test cookies, rotation, timeouts, logout, and revocation.
- [ ] Workload identities test attestation, environment, audience, and deprovisioning.
- [ ] Recovery does not create a weaker bypass path than login.
- [ ] Policies are compared across web, API, mobile, support, and legacy endpoints.
- [ ] Positive, negative, boundary, concurrency, and resilience tests exist.
- [ ] Test fixtures do not use production credentials or real data.
- [ ] Evidence contains redacted policy versions, correlations, and audit references.
- [ ] CI/CD runs regressions when code or policy configuration changes.
- [ ] Findings include severity rationale, owner, recommendation, and retest.
- [ ] Fixtures are cleaned up/revoked and verified that no test credentials remain active.

## 28. Self-check

**Question 1.** How does credential policy testing differ from login testing?

**Answer:** Login testing verifies an authentication flow; credential policy testing verifies rules for creation, storage, verification, enrollment, usage, rotation, recovery, and revocation across multiple credentials and entry points.

**Question 2.** Why must the same policy be tested across web, API, mobile, and recovery?

**Answer:** Because secondary endpoints or legacy paths may skip the main flow's policy, creating downgrades or bypasses.

**Question 3.** Should password policies only check uppercase letters, numbers, and symbols?

**Answer:** No. Follow actual policy, emphasizing length, blocklists, anti-guessing, password managers, and secure verifiers; do not impose arbitrary composition rules unless required.

**Question 4.** Why must password verifier tests also cover migrations?

**Answer:** Systems might retain old verifiers or upgrade incorrectly. You must verify rehashing happens only after successful verification and never lowers protection levels.

**Question 5.** Does an admin using password plus SMS satisfy a phishing-resistant MFA policy?

**Answer:** No, if policy requires a phishing-resistant factor. Weak fallbacks must not silently substitute for mandatory factors.

**Question 6.** Is an unexpired certificate guaranteed to be accepted?

**Answer:** No. Chain, issuer, SAN, EKU, key usage, revocation, and mapping to the workload principal must also be verified.

**Question 7.** Why do tokens need audience validation at each resource server?

**Answer:** So tokens meant for one API cannot be used at another API, even when signed by the same issuer.

**Question 8.** Does revoking a password or API key automatically terminate all sessions?

**Answer:** Not necessarily. Sessions, refresh tokens, open connections, and caches must be tested against their specific policies.

**Question 9.** When the policy service is unavailable, should systems default to `allow` to maintain availability?

**Answer:** No. Fail behavior must be defined by risk level and credential type; never silently drop authentication controls.

**Question 10.** What proves that credential policy tests succeeded?

**Answer:** Test evidence showing accurate allow/deny decisions and state transitions across all entry points, accurate audits, old credentials revoked within SLA, and regressions maintained after changes.

## Key takeaways

**Credential policy testing** verifies that rules protecting credentials are enforced across the entire lifecycle and all entry points. Testing must cover passwords/verifiers, MFA, passkeys, certificates, API keys, tokens, sessions, workload identities, and recovery; while checking policy consistency, fallbacks, rotation, revocation, and failure modes.

Translate each policy into testable conditions, use safe fixtures, cover positive/negative/boundary/concurrency cases, and inspect backend audits/state. Pay special attention to recovery paths, legacy endpoints, and caches that could weaken policies. **A credential policy is only trustworthy when every way of creating, using, replacing, and revoking credentials obeys the exact same defined security boundaries.**
