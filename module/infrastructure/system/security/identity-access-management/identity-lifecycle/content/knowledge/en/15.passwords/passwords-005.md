# Forgot Password in IAM Identity Management

**Forgot password** is the situation in which a user no longer remembers the secret used to sign in and needs to set a new password through an **account recovery / password reset** workflow. In **Identity and Access Management (IAM)**, this is not merely a convenience feature: if the password reset process is weak, an attacker can take over an account without knowing the current password.

A secure workflow must balance **verifying the right subject**, **recoverability for legitimate users**, **protecting tokens and communication channels**, **controlling active sessions**, and **audit logging**. In particular, password reset eligibility must depend on **Joiner–Mover–Leaver (JML)** lifecycle state: departing employees or disabled accounts must never be automatically reactivated merely via a "forgot password" link.

## 1. Distinguishing Forgot Password from Other Operations

| Scenario | Goal | Distinct Conditions |
| --- | --- | --- |
| **Forgot password** | Set a new password when the old password is not remembered | Must verify the requester using a recovery method |
| **Change password** | Change the password while controlling the account | Typically has a valid session and may require re-authentication |
| **Account unlock** | Remove a temporary lock caused by multiple failed authentications | Does not inherently change the password or reactivate a Leaver account |
| **Authenticator recovery** | Restore sign-in ability when MFA/passkey is lost | Must evaluate the assurance level of the replacement method |
| **Admin-initiated reset** | Administrator or help desk assists with reset | Must verify the request and control support staff privileges |
| **Lifecycle reactivation** | Activate an account after a valid relationship change | Requires authoritative source event / JML conditions, not a reset link |

**Resetting a password is not proof that the requester owns the identity.** The recovery process must establish a sufficiently strong trust basis before allowing credential replacement. At the same time, resetting a password does not automatically fix roles or entitlements in applications.

## 2. Threats to the Forgot-Password Function

| Threat | Example | Controls to Consider |
| --- | --- | --- |
| **Account enumeration** | Responses reveal which emails have accounts | Neutral responses, balanced processing times, monitoring |
| **Predictable tokens** | Short reset codes or weak random sources | Sufficiently high-entropy tokens from CSPRNG, attempt limits |
| **Token exposure** | Reset link appears in logs, referrer headers, or analytics tools | Do not log tokens, control URLs/referrers, TLS |
| **Token replay** | Reusing a link after a new password was already set | Single-use tokens, expiration, and invalidation after use |
| **Account takeover via email** | Attacker controls the inbox receiving the link | Protect recovery channels, raise verification under high risk |
| **SIM swap / SMS hijacking** | Hijacking a phone number to receive codes | Do not treat SMS as a strong phishing-resistant method |
| **Help-desk social engineering** | Impersonating an employee to request a reset | Independent verification procedures and support auditing |
| **Reset flood** | Sending thousands of requests to one person | Rate limiting and notification throttling |
| **Session persistence** | Attacker keeps using an old session after reset | Revoke/evaluate sessions and tokens based on risk |

Risks do not arise only in the user interface. Recovery APIs, email templates, redirects, mobile deep links, support systems, and notification services are all part of the attack surface.

## 3. Secure Forgot-Password Workflow

```mermaid
flowchart TD
    A[User selects Forgot Password] --> B[Enter account identifier]
    B --> C[Neutral response, anti-abuse checks]
    C --> D{Account eligible for recovery?}
    D -->|No| E[Do not issue link; log event per policy]
    D -->|Yes| F[Create reset request and time-limited token]
    F --> G[Send via verified recovery channel]
    G --> H[User opens link or enters code]
    H --> I[Verify token, expiry, purpose, and JML state]
    I --> J{Eligible?}
    J -->|No| K[Reject, limit attempts, and offer safe support]
    J -->|Yes| L[Set new password per policy]
    L --> M[Consume token, handle old sessions/tokens]
    M --> N[Notify, write audit, confirm outcome]
```

The flow above describes **security decisions**, not a requirement to implement each step as a separate endpoint. If an account is highly sensitive or shows signs of compromise, the organization may require additional verification steps or route to controlled support.

### Step 1 — Receive the Request Without Disclosing the Account

The user provides an email or username. The system should use equivalent responses whether the account exists or not, such as: "If the information matches an eligible account, you will receive recovery instructions."

At this step, do not disclose that an account belongs to a former employee, is security-locked, or lacks a recovery address. **Neutral responses do not replace rate limiting**; requests must still be throttled by account, source address, and behavioral signals to prevent harassment and account probing.

### Step 2 — Check Status and Recovery Eligibility

IAM determines the root identity, target account, policy allowing reset, and trusted registered recovery channel. Distinguish accounts that are **temporarily locked**, **suspended due to an incident**, and **disabled due to Leaver**.

If the account's relationship has ended, the system must not allow reset to reopen access. If the user is in the Joiner stage before their start date, the system must also ensure issuing new credentials does not accidentally activate permissions prior to the effective time.

### Step 3 — Generate a Recovery Token and Bind It to Purpose

A common design generates a random token using a **cryptographically secure random number generator (CSPRNG)** with adequate unpredictability. The token must bind strictly to the **right account, reset purpose, recovery request, and expiration**, with mechanisms preventing reuse.

Example storage model:

```json
{
  "resetRequestId": "PR-2049",
  "accountId": "idp-user-882",
  "purpose": "PASSWORD_RESET",
  "tokenDigest": "<hash-of-random-token>",
  "issuedAt": "2026-11-23T02:00:00Z",
  "expiresAt": "2026-11-23T02:15:00Z",
  "consumedAt": null,
  "requestState": "PENDING"
}
```

This is an illustrative schema, not a mandatory standard. The 15-minute expiration is just an example; systems must choose durations based on risk and usability. Storing a **digest of the token** instead of the raw token limits damage if backend data is leaked. Never write tokens directly to logs, analytics, shared URLs, or ticketing systems.

### Step 4 — Deliver via a Trusted Recovery Channel

Recovery email is a common channel, though it does not inherently guarantee high identity assurance: if email is compromised, an attacker can intercept the link. For sensitive accounts, evaluate additional verification methods, registered devices, previously issued recovery codes, or dedicated support procedures.

Reset links should use **HTTPS** and the organization's official domain, disallow arbitrary redirects to external domains, and prevent leaking tokens via `Referer` when loading third-party resources. Reset pages should minimize non-essential scripts/analytics and set appropriate referrer policies.

### Step 5 — Verify the Token Server-Side

When the user opens the link, the server checks that the token is valid, unexpired, unconsumed, matches the purpose, and belongs to an eligible account. Verification and token consumption must be designed **atomically** (or with an equivalent safe mechanism) to prevent two concurrent requests from redeeming the same token.

Invalid, expired, or already-used tokens must be rejected with responses that do not leak sensitive details. If using short numeric codes instead of long tokens, tightly limit attempt counts, lifetime, and transaction bindings to prevent brute-force guessing.

### Step 6 — Set the New Password

The user enters the new password on a valid interface. The system enforces appropriate policy: allowing long passwords, blocking common or breached values, avoiding ineffective complexity rules, and avoiding arbitrary periodic rotation without risk/policy justification.

Passwords must be transmitted over a secure channel and stored using **salted password hashing** with an appropriate algorithm and parameters such as Argon2id per system capability; never store plaintext or use reversible encryption instead of password hashing. Password managers and paste support help users choose stronger secrets.

Never email the new password or display stored passwords again. Once updated successfully, the reset token must be invalidated so it cannot be reused.

### Step 7 — Handle Sessions, Credentials, and Notifications

After reset, the system must apply policy to **existing sessions, refresh tokens, other authenticators, and linked application sessions**. If account takeover is suspected, revoking sessions on other devices and requiring re-authentication are critical actions; some architectures do not support immediate revocation of self-contained access tokens before expiry.

Send a notification to a trusted channel stating the password was just changed, with instructions to contact support via official channels if the user **did not perform** the action. Notifications **must not contain passwords or tokens**. Audits should log timestamp, account, outcome, risk level, recovery method, and session revocation actions, without secrets.

## 4. Reset API Design Preventing Business-Logic Flaws

Server-side pseudocode example:

```text
request_password_reset(identifier, context):
    enforce_request_rate_limits(identifier, context)
    account = resolve_account(identifier)
    if account exists AND account.is_eligible_for_recovery():
        token = secure_random_token()
        store_digest_and_expiry(account, token)
        send_reset_message_to_verified_channel(account, token)
    return generic_response()

complete_password_reset(token, new_password):
    request = find_valid_reset_request_by_digest(token)
    if request is absent:
        return generic_invalid_or_expired_response()
    atomically:
        assert request.is_unused_and_unexpired()
        assert account_is_still_eligible(request.accountId)
        validate_new_password(new_password)
        update_password_hash(request.accountId, new_password)
        mark_request_consumed(request)
    apply_session_revocation_policy(request.accountId)
    send_security_notification(request.accountId)
    audit_without_secrets()
```

The pseudocode illustrates only security invariants. Production systems need transaction handling, email-delivery failure handling, retries, and consistent recovery mechanisms. If the password update succeeds while session revocation fails, never hide the risk state: log the error and continue remediation per procedure.

## 5. Forgot Password, IdP, and SSO

With **Single Sign-On (SSO)**, a user may have one central sign-in account at an **Identity Provider (IdP)** and many linked application accounts. When forgetting a password, determine **which system actually manages the credential**:

| Architecture | Where to Handle | Notes |
| --- | --- | --- |
| Centralized IdP, SSO-enabled apps | IdP manages passwords or corresponding authenticators | Do not build weaker local password reset paths in the application |
| App still has internal local login | IdP and app may have separate credentials | Inventory and protect local reset endpoints too |
| Federated from partner IdP | Issuing identity party manages its credentials | Relying app must not pretend to have authority to reset external secrets |
| App uses passwordless passkeys | No password to reset via normal flow | Use controlled recovery or new authenticator enrollment |

**SCIM** normally supports user/group and attribute lifecycle management per integration; do not assume SCIM is a secure password recovery protocol across all applications. Credential updates must follow the capabilities and policies of the system owning the authenticator.

## 6. Relationship to RBAC/ABAC and Joiner–Mover–Leaver

**RBAC/ABAC** determines access rights after successful authentication. Forgot password changes only the authentication credential; **it never grants additional roles or expands resource scope**.

| Stage | Scenario | Correct Behavior |
| --- | --- | --- |
| **Joiner** | New hire forgets temporary password before effective date | Support enrollment/recovery without enabling permissions before the allowed time |
| **Mover** | Employee changes departments and needs a password reset | Keep same identity if appropriate; new roles and old permissions are managed independently |
| **Leaver** | Former employee still accesses the forgot-password page | Disallow reset from reactivating a disabled account |
| **Security suspension** | Account is suspected of compromise | Separate recovery workflow; do not auto-clear suspension via reset email alone |

For example, employee Ha moves from accounting to data analytics. After Ha successfully resets her password, the ERP system must still deny invoice approval if that entitlement was revoked during Mover. Re-authenticating confers no authority to restore old roles.

For **Leaver**, handle IdP accounts, target applications, sessions/tokens, and residual credentials. An old reset link issued before the departure date but used afterward must undergo lifecycle-state verification and be rejected if no longer eligible.

## 7. Help Desk, Identity Re-Verification, and Social Engineering

When users lose access to both email and MFA, self-service reset may not suffice. The help desk needs a recovery workflow **matched to the account's risk level**, verifying identity via approved methods while avoiding reliance on easily discovered data such as full name, department, or public phone number.

For privileged accounts, stronger verification, additional approvals, or independent checks may be required. Support staff must never read out a stored password to a user, as passwords must be stored as irreversible hashes.

Support workflows require a ticket, identity correlation info, operator, verification basis, action taken, and notification to the account owner. If signs of deception or anomalous recovery requests appear, escalate to incident response and never pressure support staff into bypassing controls over self-declared urgency.

## 8. Service Accounts and Scenarios Without Human Passwords

**Service accounts/workload identities** must never depend on a human "forgot password" function. When an application loses a client secret or API key, use a technical credential **rotation/reissue/revocation** workflow tied to the service owner, runtime environment, and governed configuration changes.

Where supported by the platform, prefer workload identity federation or short-lived credentials over static secrets. When secrets are unavoidable, store them in a **secret manager**, enforce read permissions and auditing, roll out replacements securely, and revoke old secrets.

Never recover a workload secret by sending a password to an engineer's personal email. If the employee owning a workload leaves, IAM must transfer ownership, revoke that person's ability to read the secret, and evaluate credential rotation rather than arbitrarily deleting an active service account.

## 9. Auditing and Operational Metrics

| Metric | Purpose |
| --- | --- |
| **Reset request rate** | Detect flooding and unusual request density |
| **Reset completion rate** | Measure legitimate users' ability to recover successfully |
| **Token rejection rate** | Detect invalid, expired, or replayed token attempts |
| **Recovery abuse indicators** | Track signs of email/SMS hijacking or social engineering |
| **Help-desk exception count** | Assess cases bypassing self-service and their reasons |
| **Session revocation coverage** | Confirm affected sessions/tokens are handled |
| **Leaver reset denial** | Confirm resets do not revive terminated accounts |

Logs must record request identifier, account, timestamp, system, recovery channel used (without secrets), risk decision, and outcome. Log data must have restricted access and retention aligned with organizational policy. **Never log reset tokens, new passwords, OTP codes, session cookies, or private keys.**

Evaluating effectiveness requires balance: blocking more resets is not necessarily better if legitimate users are rejected en masse. Track successful takeovers, false alarms, recoverability, and support turnaround together.

## 10. Common Design Flaws

| Mistake | Risk | Control |
| --- | --- | --- |
| Responding "email not registered" | Account enumeration | Use neutral responses and traffic protection |
| Short, predictable tokens | Brute-forcing reset links | CSPRNG tokens, sufficient entropy, attempt limits |
| Non-expiring or reusable tokens | Replay, later account takeover | TTL, atomic consumption, invalidation |
| Reset links captured in logs/analytics | Token leaks to other systems | Control logging, referrers, and page resources |
| Trusting compromised email alone | Recovery for attackers | Increase risk-based checks, protect channels |
| Reset auto-unlocks Leaver accounts | Unauthorized re-provisioning of access | Verify lifecycle state immediately before update |
| Ignoring existing sessions | Attacker keeps session | Session/refresh-token revocation policy, verification |
| Help desk resets using public info only | Social engineering | Independent verification, audit, and separation of duties |

## 11. Self-Check Scenarios

**Scenario A:** The reset page returns "Email not found" for unknown accounts. Is there an issue? **Yes.** The response can help attackers enumerate accounts; use neutral responses and anti-abuse controls.

**Scenario B:** A reset link stays valid for multiple days and can be reused after the password is changed. Is this safe? **No.** Tokens need an appropriate expiration, purpose binding, and invalidation after first successful use.

**Scenario C:** A former employee receives a reset link requested before their departure date. Should they be allowed to reset the password? **No**, if the account is no longer eligible under Leaver policy; status must be re-verified at completion time.

**Scenario D:** A user changes their password, yet an attacker's old session remains active. Did the reset fully resolve the incident? **No.** Session/token revocation and takeover activity investigation are still needed.

**Scenario E:** A reporting job loses its client secret. Should the engineer use the personal "forgot password" page to retrieve the secret? **No.** Use technical credential management, ownership, and secret manager workflows.

## Key Takeaways

**Forgot password** is a **credential control recovery** workflow that risks becoming an authentication bypass if weakly designed. Protect it from request intake, issue time-limited single-use random tokens, verify the right account, update the password with secure storage, handle sessions/tokens, and audit without exposing secrets. In **IAM Joiner–Mover–Leaver**, resets must never reactivate Leaver accounts or restore revoked **RBAC/ABAC** permissions; coordinate **IdP/SSO**, **SCIM** provisioning, and service identity governance to curb residual access.
