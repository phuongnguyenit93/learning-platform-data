# Case Study: Password-Based Login

## 1. Context

The fictional company An Phu has a browser-based employee portal for viewing personal information, looking up internal documents, and submitting business requests. Employees log in with their corporate email and password. Certain groups, such as administrators or employees accessing sensitive data, must complete MFA according to policy after their password is verified.

The current system has three issues:

- The login endpoint returns different errors for a non-existent email versus a wrong password, allowing outsiders to enumerate accounts.
- Passwords are stored using an old hash with a low cost; continuous failed requests cause high CPU usage.
- After login, the session ID is not rotated, and cookies lack full protective attributes.

The engineering team needs to redesign the password login flow, preserve a familiar experience for employees, and reduce the risks of account takeover, enumeration, brute force, credential stuffing, and session hijacking.

This case study focuses on a password-based web application. It also points out where to connect with MFA, account recovery, and session lifecycle in the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module.

## 2. Objectives and Scope

### Objectives

1. Issue a session only after the password is verified and all required factors are completed.
2. Do not let public responses disclose whether an email exists.
3. Protect password verifiers against database disclosure.
4. Limit rate and concurrency before resource-intensive steps.
5. Defend against replay, session fixation, and CSRF in browser flows.
6. Log sufficient security events to detect abuse without logging secrets.
7. Establish a secure password reset and session revocation process.

### Scope

- Browser-based employee portal.
- Corporate email as the account identifier.
- Server-side password verification.
- MFA step-up by user group or risk policy.
- Server-side session with cookies.
- Password reset via verified contact channel.
- Auditing, monitoring, and rate limiting.

### Out of Scope

- Passwordless login using passkeys.
- SAML/OIDC federation with external IdPs.
- Workload identity and API keys.
- Detailed design of the HR system or account provisioning.

Out-of-scope components may be integrated later, provided they preserve the trust boundaries and session/credential protection principles outlined in this case study.

## 3. Security Requirements and Assumptions

| Requirement | Chosen Design | Rationale |
| --- | --- | --- |
| Confidentiality | TLS for all login/reset requests; never write passwords to logs. | Protects credentials in transit and during operations. |
| Password storage | Purpose-built password hashing with a unique random salt per account. | Slows down offline guessing if verifiers are leaked. |
| Authentication response | Generic error for all unauthenticated outcomes. | Reduces account enumeration. |
| Online abuse | Rate limiting by source, account hint, tenant, and global capacity. | Mitigates brute force, spraying, and overload. |
| MFA | Mandatory per policy; do not automatically downgrade on provider failure. | Preserves assurance for high-risk groups and operations. |
| Session | Rotate session ID after authentication, protected cookies, and timeouts. | Reduces session fixation and prolonged session hijacking. |
| Recovery | Random, short-lived, single-use token sent via a verified channel. | Prevents reset from becoming a login bypass path. |
| Audit | Log events and outcomes without logging secrets. | Supports detection and investigation. |

Assumptions:

- Each employee has an internal account with an email verified through the onboarding process.
- Email is an identifier to look up an account, not a secret.
- The application uses HTTPS and controls its official domain.
- Password verifiers are accessed through the authentication service; clients never access the database.
- A policy engine or internal configuration determines which groups require MFA.
- The operations team can revoke sessions and disable accounts when compromise is detected.

## 4. Actors, Assets, and Trust Boundaries

### Actors

| Actor | Responsibility |
| --- | --- |
| Employee | Enters email and password; completes MFA if required. |
| Browser | Sends login requests and stores the session cookie. |
| Web application | Orchestrates login, creates sessions, and serves the portal. |
| Authentication service | Looks up accounts, verifies passwords, and enforces login policy. |
| Credential database | Stores account references, password verifiers, and account state. |
| MFA service | Issues and verifies challenges/factors when required by policy. |
| Session store | Stores session state and supports revocation. |
| Email provider | Sends notifications or password reset links to verified addresses. |
| Security monitoring | Receives secret-scrubbed events to detect abuse. |

### Assets

- Email/account identifier and internal subject ID.
- Password submitted by the user in the request.
- Password verifier, salt, and pepper reference if applicable.
- MFA seed or factor reference, challenge, and recovery metadata.
- Pre-authentication transaction and session ID.
- Session cookie, CSRF token, and reset token.
- Audit events, login history, and risk signals.

### Trust Boundaries

1. Browser and public network to web application.
2. Web application to authentication service.
3. Authentication service to credential database.
4. Authentication service to MFA provider.
5. Web application to session store.
6. Recovery service to email provider.
7. Internal services to log/monitoring pipeline.

TLS protects the transport channel but does not replace principal verification or authorization. Requests from a browser are always untrusted data until verified by the server.

## 5. Login Flow Architecture

The design uses server-side password verification. The browser never verifies passwords itself and never receives the password verifier.

~~~mermaid
sequenceDiagram
    participant U as Employee
    participant B as Browser
    participant W as Web App
    participant A as Auth Service
    participant DB as Credential DB
    participant M as MFA Service
    participant S as Session Store
    U->>B: Enter email and password
    B->>W: POST /login over TLS
    W->>A: Request authentication
    A->>A: Check size, format, and quota
    A->>DB: Look up account by normalized identifier
    DB-->>A: Account + verifier or not found
    A->>A: Verify real password or dummy verifier
    A->>A: Check account state and policy
    alt MFA required
        A->>M: Create/verify MFA challenge
        M-->>A: Factor verified
    end
    A-->>W: Authentication result
    W->>S: Create new session ID
    S-->>W: Session saved
    W-->>B: Set-Cookie session
    B-->>U: Display portal
~~~

The diagram illustrates the conceptual flow. In implementation, the MFA step may be split into multiple requests and use a dedicated pre-authentication transaction. A full session is only created after all required factors are completed.

## 6. Account Identifiers and Input Normalization

Corporate email is used as the account identifier. The system must standardize normalization rules so that the same address does not create multiple accounts or multiple rate-limit keys.

Steps:

1. Validate content type and enforce request body size limits.
2. Reject empty, overly long, or basically malformed identifiers.
3. Apply canonicalization rules consistent with the provisioning process.
4. Do not arbitrarily alter the local-part according to email-provider-specific rules unless the system explicitly specifies it.
5. Use the internal subject ID as the stable principal key after locating the account.

Never use email as a secret or proof of identity. Knowing an email is insufficient to reset a password or modify MFA.

## 7. Secure Password Storage

### 7.1. Password Verifier

When an employee creates or changes a password, the server generates a verifier using a purpose-built password hashing algorithm, such as Argon2id or an option suitable for the platform and current policy. Each account has its own random salt. The system stores the verifier along with the algorithm and parameters so it can be verified and upgraded later.

Never store plaintext passwords, never encrypt passwords with a decryptable key, and never use a general-purpose fast hash such as standalone SHA-256 to store passwords.

### 7.2. Cost Parameters

Cost parameters must be benchmarked on production hardware to resist offline guessing without making legitimate logins too slow. Parameters should be configurable and versioned. Upon successful login with an older verifier, the system can rehash with new parameters and perform a controlled update.

Never automatically lower cost during overload. Doing so trades CPU pressure for weakened password storage. Use admission control and concurrency limits instead.

### 7.3. Pepper and Secret Management

Some architectures may use an additional pepper managed outside the database, such as in a KMS/HSM. If applied:

- Never store the pepper alongside the database verifier.
- Only the authentication service is authorized to use the key per policy.
- Maintain a rotation plan and handle verifiers during transition periods.
- Never let the pepper appear in logs, environment dumps, or source control.

A pepper is an additional defense layer; it does not replace per-account salts and purpose-built password hashing.

### 7.4. Password Policy

- Allow long passphrases and password managers.
- Allow paste/autofill to encourage strong passwords.
- Never silently truncate passwords.
- Block common or known breached passwords according to approved data sources.
- Do not impose complex character-composition rules without a usability/security evaluation.
- Do not force periodic password rotation without signs of compromise or specific requirements.
- Support password changes and session revocation when a user suspects exposure.

## 8. Login Request and Response

Example request:

~~~http
POST /login
Content-Type: application/json

{
  "email": "employee@example.test",
  "password": "<password entered by the user>"
}
~~~

Example response on authentication failure:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "error": "authentication_failed",
  "message": "Invalid login credentials."
}
~~~

Never return distinct messages such as "email does not exist", "wrong password", "account is locked", or "MFA not enrolled" to an unauthenticated caller. Detailed reasons may be recorded in internal audits with restricted access.

When a quota is exceeded, the server may return `429 Too Many Requests` or an appropriate temporary response per policy. Avoid letting this difference reveal account existence; quotas should apply even to non-existent account hints.

## 9. Password Verification and Timing Protection

If an account does not exist, returning an error immediately is faster than the existing-account branch that runs password hashing. An attacker could measure timing to probe valid emails.

Design using a dummy verifier:

1. Look up the account by normalized identifier.
2. If found, retrieve the real verifier.
3. If not found, use a pre-generated dummy verifier with the same scheme and cost.
4. Execute password verification in both cases.
5. Accept only if the account exists, the password matches, and the account state permits login.
6. Return the same response for all unauthenticated cases.

~~~ts
async function verifyLogin(email: string, password: string) {
  const normalized = normalizeEmail(email);
  const account = await accountStore.findByEmail(normalized);
  const verifier = account?.passwordVerifier ?? DUMMY_PASSWORD_VERIFIER;

  const passwordMatches = await passwordHasher.verify(verifier, password);
  const accountAllowed = account?.status === "active";

  if (!account || !passwordMatches || !accountAllowed) {
    return { ok: false, reason: "generic_failure" };
  }

  return { ok: true, subjectId: account.subjectId };
}
~~~

This is pseudocode, not production code. The dummy verifier must be pre-generated with the same algorithm and equivalent cost as real verifiers. Never log passwords, verifiers, or secret values. Balancing password verification does not make every request take identical time; combine it with rate limiting and latency distribution testing.

## 10. Rate Limiting and Online Guessing Defense

The system coordinates multiple quota layers:

| Limit Dimension | Purpose |
| --- | --- |
| Source/network | Reduces bursts from a single source; note that NAT/VPN may be shared. |
| Account hint | Mitigates brute force against a single identifier; applies to non-existent accounts too. |
| Tenant/client | Prevents one organization or application from exhausting capacity. |
| Device/pre-auth session | Adds abuse signals without treating fingerprints as definitive identity. |
| Global KDF concurrency | Keeps CPU/memory within benchmarked limits. |
| MFA/recovery endpoint | Defends against OTP guessing, push fatigue, SMS pumping, and email bombing. |

Prefer progressive throttling/cooldown over permanent hard account lockouts after a few failed attempts. Hard account lockouts can be abused by attackers to cause denial of service for victims.

Quotas must be checked before the resource-intensive KDF step. The KDF worker pool and queue must be bounded; never queue requests indefinitely waiting for password hashing.

## 11. Account State Handling and MFA Policy

After the password is correct, the system checks:

- Whether the account is active or disabled.
- Whether a password change or credential compromise action is required.
- Whether the principal belongs to a group requiring mandatory MFA.
- Whether risk policy requires step-up due to a new device, unusual location, or sensitive operation.
- Whether the pre-auth transaction is still valid and unused.

If MFA is required, the server creates a challenge bound to the principal, login transaction, purpose, and expiration. A full session is not issued until a valid factor is verified.

Never automatically drop MFA if the provider is unavailable. Approved and enrolled backup factors may be used per policy; if no suitable option exists, fail closed temporarily.

## 12. Pre-Authentication Transaction

When the password is valid but MFA is still pending, the system needs a temporary state:

- Random, unpredictable transaction ID.
- Bound to the browser/session that initiated login.
- Bound to the subject and login purpose.
- Short expiry.
- Bounded attempt and challenge counts.
- No access to business resources.
- Can transition to authenticated state only after required factors complete.

Never issue a full session and merely mark MFA as pending on the client. The server must check transaction state on every protected endpoint.

## 13. Session Creation and Protection

After password and MFA policy complete:

1. Generate a new session ID using a CSPRNG.
2. Store the session server-side before sending the cookie.
3. Rotate or invalidate the pre-authentication session ID.
4. Bind the session to subject, assurance level, authentication time, and expiry.
5. Send the cookie with appropriate attributes.

Illustrative cookie:

~~~http
Set-Cookie: __Host-employee_session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Explanation:

- `Secure`: sent only over HTTPS.
- `HttpOnly`: JavaScript cannot directly read the cookie.
- `SameSite`: reduces certain CSRF risks; value must fit application flows.
- `__Host-` prefix: helps bind the cookie to the host, requiring `Secure`, `Path=/`, and no `Domain` attribute in supporting browsers.

Cookies do not replace CSRF protection for all designs. For state-changing requests, the application requires a CSRF token or equivalent mechanism and Origin/Fetch Metadata checks per architecture.

## 14. Session Lifecycle

Sessions must include:

- Idle timeout and absolute lifetime.
- Session rotation after login, MFA step-up, and privilege changes.
- Revocation upon logout, password reset, account disablement, or detected compromise.
- Concurrent session limits per policy.
- Session version/revocation state check mechanism if broad revocation is needed.
- No logging of session IDs/cookies.

Logout must clear the browser cookie and revoke the server-side record. Clearing only the cookie does not guarantee the session is invalidated.

When a password is changed or reset, policy may revoke all existing sessions and refresh tokens, or require re-authentication. The decision must be consistent and audited.

## 15. Password Reset and Recovery

Password reset is part of the authentication protocol, not an auxiliary feature. If reset is weaker than login, attackers will go through recovery to take over accounts.

Recommended flow:

1. User submits their email account identifier.
2. Server returns a generic message without revealing whether the account exists.
3. If the account is eligible, generate a random, purpose-bound, short-lived reset token.
4. Store a verifier/hash of the reset token rather than plaintext token if architecture allows.
5. Send the link to the verified email via queue/outbox.
6. When the user opens the link, verify token, expiry, purpose, and unused state.
7. Require a new password conforming to policy and update the verifier.
8. Atomically consume the reset token.
9. Revoke sessions/tokens per policy and send a security notification.
10. Record an audit event without logging the reset token or password.

Never allow support agents to ask for passwords or OTPs. Changing recovery email or MFA factors requires strong verification and separate auditing.

## 16. Threat Analysis

| Threat | Exploitation Method | Controls |
| --- | --- | --- |
| Brute force | Trying many passwords against one account. | Per-account/source quota, progressive throttling, MFA, and monitoring. |
| Credential stuffing | Using passwords/emails from other breaches. | Block breached passwords per policy, rate limits, risk signals, and MFA. |
| Password spraying | Trying a few common passwords across many accounts. | Source/global detection, breached-password controls, and anomaly monitoring. |
| Account enumeration | Distinguishing existing accounts via message/status/timing. | Generic response, dummy verifier, quotas for all account hints, and timing tests. |
| Password database disclosure | Stealing verifiers to crack offline. | Argon2id/suitable scheme, unique salt, benchmarked cost, least privilege, and backup protection. |
| Phishing | Tricking users into entering passwords on fake sites. | Domain education, password managers, phishing-resistant MFA/passkeys on roadmap. |
| Session fixation | Forcing a victim to use an attacker-known session ID. | Rotate session ID after login and step-up. |
| Session hijacking | Stealing cookies/tokens. | TLS, Secure/HttpOnly, XSS prevention, short lifetime, revocation, and endpoint protection. |
| CSRF | Using the victim's browser to send authenticated cookie requests. | SameSite, CSRF tokens, Origin/Fetch Metadata, and method policy. |
| Reset abuse | Using recovery to hijack accounts or spam emails. | One-time token, verified channel, generic response, quotas, and auditing. |
| KDF exhaustion | Sending many wrong passwords to exhaust CPU/memory. | Admission control before KDF, bounded worker pool, and load shedding. |
| MFA downgrade | Skipping factor when provider fails. | No fail-open; fallback only per policy and audited. |

No single measure handles all threats. Password hashing protects stored data but does not prevent phishing; MFA reduces the impact of a leaked password but sessions can still be hijacked; rate limiting reduces guessing but does not replace authorization.

## 17. Monitoring and Audit Events

Events to record:

| Event | Fields to Record |
| --- | --- |
| Login attempt | Event ID, timestamp, pseudonymous principal reference, source category, and outcome. |
| Password verification | Success/failure category, verifier version; never log password/verifier. |
| Rate limit decision | Endpoint, quota dimension, decision, and appropriate retry window. |
| MFA challenge | Factor type, challenge reference, outcome, and expiry; never log OTP/seed. |
| Session creation | Session reference, subject, assurance, creation time, and expiry. |
| Session revoke | Session reference, actor/reason, and timestamp. |
| Password reset | Request reference, verified channel category, outcome, and session revocation result. |
| Account state change | Actor, target subject, reason/reference, and before/after state per policy. |

Monitoring should detect:

- Unusual spikes in password failure rates.
- Many different account hints from a single source.
- One account targeted from many sources.
- KDF queue depth or CPU/memory exceeding thresholds.
- Sudden spikes in MFA challenges/resends.
- Sessions created from unusual devices or risk contexts.
- Increases in reset requests or concentration on a single domain.
- Multiple password/factor changes shortly after a new login.

Never log passwords, OTPs, recovery codes, raw session cookies, access tokens, or reset tokens. Use references/pseudonymous identifiers to correlate events.

## 18. Acceptance Test Suite

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Valid account, correct password, no MFA required | New session created after verifier succeeds. |
| T02 | Valid account, wrong password | Generic authentication failure; no session created. |
| T03 | Non-existent email | Public response equivalent to wrong password branch; dummy verifier executed. |
| T04 | Disabled account, correct password | No session issued; response does not reveal status to unauthenticated caller. |
| T05 | Correct password, MFA required | Only pre-auth transaction created; no portal access yet. |
| T06 | Wrong/expired/replayed MFA | Login does not complete; challenge bounded and consumed per policy. |
| T07 | Rate limit exceeded | Controlled rejection; unnecessary KDF skipped. |
| T08 | KDF worker pool full | Early reject or appropriate 503; queue does not grow unbounded. |
| T09 | Successful login with an old session ID | Session ID rotated; old ID no longer has privileges. |
| T10 | Cookie sent over HTTP | Secure cookie not sent by browser over insecure channel. |
| T11 | CSRF request from untrusted origin | State-changing request rejected. |
| T12 | Expired or already-used password reset token | Rejected; token cannot be replayed. |
| T13 | Successful password reset | New verifier stored; old sessions/tokens revoked per policy. |
| T14 | Login event logged | No password, OTP, token, or cookie in event. |
| T15 | Non-existent and existing emails timed | No stable difference sufficient to enumerate under test conditions. |

Timing tests must use many samples, interleave input groups, and compare latency distributions in staging. Never draw conclusions from a single request.

## 19. Example Login Policy

A conceptual configuration:

~~~json
{
  "login": {
    "identifier": "verified-work-email",
    "passwordVerifier": {
      "algorithm": "argon2id",
      "uniqueSaltPerAccount": true,
      "rehashOnSuccessfulLogin": true
    },
    "genericFailureResponse": true,
    "dummyVerificationForUnknownAccount": true
  },
  "abuseProtection": {
    "perSourceLimit": true,
    "perAccountHintLimit": true,
    "perTenantLimit": true,
    "globalKdfConcurrencyLimit": true,
    "boundedKdfQueue": true
  },
  "mfa": {
    "requiredForPrivilegedGroups": true,
    "stepUpForSensitiveActions": true,
    "noAutomaticDowngrade": true
  },
  "session": {
    "rotateAfterAuthentication": true,
    "serverSideStore": true,
    "secureCookie": true,
    "idleAndAbsoluteExpiry": true
  },
  "recovery": {
    "oneTimeShortLivedToken": true,
    "genericRequestResponse": true,
    "revokeExistingSessionsByPolicy": true
  }
}
~~~

This is an example policy for discussion, not a copy-paste configuration. Algorithms, costs, quotas, session lifetimes, and MFA requirements must be benchmarked, threat-modeled, and approved for the actual environment.

## 20. Phased Rollout

To reduce risk when migrating a live system:

1. **Inventory:** identify where verifiers are stored, login endpoints, sessions, recovery, and related consumers.
2. **Measure:** measure KDF latency/cost, login failures, database load, and traffic per tenant.
3. **Harden storage:** migrate verifiers to an approved scheme/cost; support rehashing upon successful login.
4. **Normalize responses:** use generic errors, dummy verifiers, and test account enumeration.
5. **Add abuse controls:** deploy layered rate limits, bounded KDF pools, and alerts.
6. **Harden session:** rotate session IDs, cookie attributes, timeouts, and revocation.
7. **Integrate MFA policy:** require factors for needed groups, test fallbacks and step-up.
8. **Harden recovery:** one-time tokens, verified channels, quotas, and session invalidation.
9. **Canary rollout:** deploy to a small group; monitor latency, false positives, and login success.
10. **Review and tune:** adjust capacity/thresholds based on data; never weaken security requirements to improve short-term metrics.

Every change must have a rollback plan. Do not simultaneously change password hashing, session formats, and recovery semantics without tested migration paths and compatibility.

## 21. Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Storing plaintext or decryptable encrypted passwords | Database breach exposes passwords directly. | Purpose-built password hashing, unique salt, and access control. |
| Using a standalone fast hash | Fast offline guessing when verifiers leak. | Use a password hashing scheme with appropriate cost. |
| Different responses for missing email vs. wrong password | Account enumeration. | Generic response and dummy verifier. |
| Hashing password before rate limiting | Bots can exhaust KDF capacity. | Admission control and bounded worker pool before KDF. |
| Permanently locking accounts after a few wrong attempts | Attackers can lock victims' accounts. | Progressive throttling and secure recovery. |
| Issuing a session before MFA completes | Users can access resources before required factors complete. | Pre-auth transaction with no business permissions. |
| Not rotating session ID after login | Session fixation. | Regenerate and revoke old ID. |
| Cookies missing appropriate Secure/HttpOnly/SameSite | Increased risk of cookie exposure or CSRF. | Cookie hardening and CSRF protection per architecture. |
| Long-lived or multi-use reset tokens | Tokens replayed to take over accounts. | Random, short-lived, purpose-bound, atomic one-time use tokens. |
| Logging login/reset request bodies | Credentials and tokens saved in telemetry. | Pre-ingestion redaction and log schema allowlist. |
| Automatically dropping MFA when provider fails | Downgrade of assurance. | Approved backup factor or temporary denial. |
| Not revoking sessions after reset/compromise | Attackers retain old sessions after password change. | Policy-based session/token revocation and result verification. |

## 22. Case Study Analysis Exercises

1. If an attacker tries 10,000 random emails, which layers prevent account enumeration and KDF exhaustion?
2. If an employee enters the correct password but the MFA provider is down, what status should the system return and why?
3. If password reset emails are sent slowly, how do you avoid response timing revealing whether an account exists?
4. If the session store write succeeds but the `Set-Cookie` response is lost, how should the next retry be handled to avoid orphan or duplicate sessions?
5. If legacy password verifiers have a low cost, how do you upgrade them without forcing all employees to reset their passwords at once?
6. If an account is targeted by credential stuffing while legitimate users also log in from the same NAT, which quota dimensions should be combined?
7. Which events are needed to investigate anomalous logins without storing passwords, OTPs, or session cookies?

## 23. Summary Checklist

Before taking password login to production, the implementation team should confirm:

- [ ] Account identifiers are normalized consistently and not treated as secrets.
- [ ] Passwords are transmitted only over TLS and never appear in logs/telemetry.
- [ ] Verifiers use purpose-built password hashing, unique salts, and benchmarked cost.
- [ ] A process exists to upgrade verifiers upon successful password verification.
- [ ] Unknown accounts use a dummy verifier and generic failure response.
- [ ] Multi-dimensional rate limiting is enforced before KDF.
- [ ] KDF concurrency/queue is bounded and overload is handled gracefully.
- [ ] Account lockouts do not create an easy denial-of-service vector.
- [ ] MFA policy is enforced server-side and never automatically downgraded.
- [ ] Sessions are created only after all required factors complete.
- [ ] Session IDs are rotated; cookies are hardened; CSRF is addressed.
- [ ] Logout, password reset, and account disablement include session revocation.
- [ ] Reset tokens are random, short-lived, purpose-bound, and one-time use.
- [ ] Audits are sufficient for investigation without containing credentials/tokens/cookies.
- [ ] Tests cover brute force, stuffing, enumeration, timing, MFA failure, KDF overload, CSRF, and session fixation.

**Conclusion:** A secure password login flow does more than compare a password against a verifier. It must protect credentials in transit and at rest, balance failure branches to prevent enumeration, limit online guessing costs, enforce MFA per policy, issue a new session after authentication completes, and revoke sessions when account state changes. Password reset, monitoring, and overload control are part of the same security boundary; if one link is weak, attackers can bypass the primary login.
