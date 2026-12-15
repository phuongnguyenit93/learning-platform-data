# Session compromise — Responding when a login session is hijacked

## Learning Objectives

A user may enter the correct password, complete MFA, and receive a valid session. Afterwards, an attacker obtains the session cookie, refresh token, or control over an open browser. The attacker can continue acting under the user's identity without repeating the initial authentication steps. If the system checks the password only at login and lacks session lifecycle management, changing the password may fail to terminate the compromised session.

**Session compromise** is an incident in which an unauthorized party obtains or uses the delegated authority of an authenticated session. An attacker may steal a session identifier, cookie, bearer token, or refresh token, control a device, or exploit session fixation to bind their session to the victim's login. Consequences depend on the principal's privileges, session lifetime and scope, token type, revocation capabilities, and additional per-action controls.

**Incident response for session compromise** is the process of detecting, verifying, limiting impact, revoking affected authentication state, removing root causes, securely restoring access, preserving evidence, and improving the system. The response must be fast because the attacker may actively be using the session; at the same time, it must be precise to avoid destroying evidence or locking out many legitimate users.

This lesson belongs to the **Incident response** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Session compromise connects these topics in a real-world scenario: a session credential has passed authentication yet is being used by the wrong party or in the wrong context.

After this lesson, you can:

- Distinguish session hijacking, session fixation, token theft, refresh-token reuse, and device compromise.
- Identify anomalous session signals without jumping to conclusions from a single indicator.
- Classify incident severity by account, privileges, data, and blast radius.
- Preserve logs, audits, traces, and metadata without exposing additional tokens or secrets.
- Revoke the right affected sessions, token families, device credentials, and grants.
- Understand revocation limitations of self-contained JWT access tokens and choose appropriate controls.
- Coordinate containment, eradication, recovery, and user communication.
- Design session lifecycles, cookies, refresh-token rotation, and step-up to reduce impact.
- Build playbooks, illustrative Java/SQL examples, test matrices, and response checklists.

## 1. What Is a Session and When Is It Compromised?

A session is authentication state maintained by a system after a user or workload proves its identity. A session allows a client to keep making requests without repeating the entire authentication ceremony on every call.

A session may be represented by:

- A random session identifier in a browser cookie.
- A refresh token or token family on a native application.
- A short-lived access token.
- A server-side session record bound to a principal, device, and authentication context.
- A set of credentials linked to an SSO login session.
- A device-bound key or proof-of-possession credential used to prove the device.

A session is not synonymous with a cookie or a JWT. A cookie is only a transport mechanism for a session identifier; a JWT is a token format that can carry claims; a server-side session is state the system uses to check whether a session remains valid.

### Session Compromise

A session is compromised when an attacker can use the session or session proof on behalf of the legitimate subject. Cases include:

- An attacker copies a session cookie from a browser or via malware.
- A refresh token is extracted from files, logs, backups, or memory.
- An attacker controls the browser via malware or a malicious extension.
- A session identifier is fixed prior to login and the victim inadvertently authenticates onto the session known to the attacker.
- A token is sent to the wrong audience or forwarded to an unauthorized service.
- A user approves push MFA after an attacker initiated the login.
- A device is lost while a session remains valid.
- A privileged account leaves an open session on a shared or unmanaged machine.

### Distinguishing Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Session hijacking** | Attacker takes over an active session | Stealing a cookie and sending requests as the user |
| **Session fixation** | Attacker forces victim to use a session identifier known in advance | Session ID not rotated after login |
| **Token theft** | Access/refresh token stolen from storage or in transit | Token appears in logs or malware reads storage |
| **Refresh-token reuse** | A rotated or consumed token reappears | Both attacker and client use the same refresh token |
| **Credential compromise** | Password, passkey, or auth secret exposed | Phished password |
| **Device compromise** | Attacker controls or has high privilege on a device | Malware reads browser state |
| **Account takeover** | Attacker controls the account long or broadly enough to alter privileges/credentials | Changing recovery email, adding an unfamiliar passkey |

A session compromise can lead to account takeover, though the two concepts are not identical. An exposed session can be revoked without evidence that the attacker modified credentials or took control of the whole account.

## 2. Common Attack Paths

### Stealing Cookies or Bearer Tokens

Session cookies and bearer tokens typically carry direct usage authority. If an attacker obtains a valid value, they can send requests like a legitimate client.

Leak sources may include:

- XSS or script injection reading tokens from JavaScript storage.
- Malware, browser extensions, or remote access tools.
- Logs, telemetry, crash dumps, or support bundles.
- Insecure URLs, query strings, referrers, or redirects.
- Unprotected device backups or app data.
- Shared computers, clipboards, or synced browser profiles.
- Proxy/debug tooling recording Authorization headers.
- Screenshots or exported files containing session material.

TLS protects data in transit between TLS termination points, but does not protect tokens after decryption at the browser, application, proxy, or server.

### Session Fixation

In session fixation, the attacker knows a session identifier beforehand and tricks the victim into signing in with that exact identifier. After the victim authenticates, the attacker uses the known identifier to access the authenticated session.

The core defense is generating a new session identifier after authentication and after privilege changes, and invalidating the old identifier. Never accept client-chosen session IDs or preserve the same ID before and after login.

### Refresh-Token Theft and Reuse

Refresh tokens can live longer than access tokens. If an attacker obtains a refresh token, they can request new access tokens until the token is revoked or expires.

Refresh-token rotation issues a new token on every use. If an already-rotated old token reappears, the authorization server can detect reuse and revoke the token family. Account for legitimate retries and concurrent refreshes to avoid false positives; clients should synchronize refreshes in a single transaction or single-flight mechanism.

### XSS, CSRF, and Browser Compromise

- XSS can execute scripts within the application origin and manipulate the session.
- CSRF exploits browsers automatically sending cookies to force unintended user actions.
- `HttpOnly` reduces JavaScript's ability to read cookies, but does not stop XSS from sending same-origin requests.
- `SameSite` and CSRF tokens mitigate CSRF, but do not replace authorization.
- Malware/extensions can operate outside webpage protections.

### Phishing and MFA Fatigue

Attackers may trick users into entering passwords, OTP codes, or approving push challenges. Once authentication completes, the attacker captures the session or token. When investigating, check the initial authentication source, device, MFA events, and session creation time.

### Token Leakage Through Intermediaries

Tokens may be sent to the wrong API, recorded in tracing attributes, or forwarded through services with the wrong audience. Check issuer, audience, scope, actor/delegation chain, and where the token appeared. A token with a valid signature can still be used across the wrong trust boundary.

## 3. Indicators of Session Compromise

No single signal always proves a session is hijacked. Systems must combine behavior, device, network, session lifecycle, and credential change events.

### Technical Signals

- The same session identifier is used concurrently from two implausible environments.
- A session appears from a new device/browser right after token exposure or refresh-token reuse.
- Sudden shift in network/ASN, location, or client characteristics.
- An old refresh token is used after rotation.
- A session continues acting after logout/revocation when design dictates invalidation.
- Multiple step-up or MFA prompts not initiated by the user.
- A session performs rare or high-value actions after an idle period.
- A session uses endpoints/admin APIs inconsistent with the principal's history.
- A revoked device credential or certificate still has requests accepted.
- A session with low authentication age or assurance executes an action requiring step-up.

### Business Signals

- Changing email, phone, recovery method, or passkey followed immediately by money transfers/data exports.
- Creating API keys, adding OAuth grants, or registering unusual new devices.
- Reading large volumes of data or accessing multiple tenants in a short span.
- Modifying permissions, creating users/admins, or altering audit settings.
- Issuing refunds, payouts, or changing payment details.
- Creating multiple recovery requests or asking support to reset credentials after an unusual login.

### User-Reported Signals

- User sees unfamiliar login or device notifications.
- Email notifications for password/credential changes they did not perform.
- Unrecognized transactions or activity.
- User is unexpectedly logged out or receives continuous MFA prompts.
- User notices a session remains active after logging out.

### Do Not Rely Exclusively on IP or Geography

IPs can change due to mobile networks, VPNs, corporate proxies, or roaming. Geo-IP does not pinpoint a user's exact location. User-agents can be spoofed. Use these signals as risk inputs combined with timing, device-bound keys, actions, history, and assurance level; do not automatically conclude compromise solely from a new IP.

## 4. Incident Severity Classification

Severity must reflect both compromise likelihood and impact. An exposed session for an account reading public data differs from an admin session authorized to alter credentials and security configurations.

### Assessment Matrix

| Factor | Lower Risk | Higher Risk |
| --- | --- | --- |
| Principal | Test/low-privilege account | Admin, finance, support, service principal |
| Session privileges | Read-only, narrow scope | Write, approve, export, credential management |
| Data | Public/low-sensitivity data | PII, financial, secrets, multi-tenant data |
| Evidence | Single unconfirmed signal | Token reuse, unauthorized actions, user confirmation |
| Scope | One session, one device | Multiple accounts, multiple sessions, or workloads |
| Timing | Already revoked, no subsequent activity | Attacker still active or established persistence |
| Other credentials | No signs of alteration | Recovery email, passkey, MFA, or privileges changed |

### Classification Examples

- **Sev 1 / Critical:** Privileged session hijacked, unauthorized actions taken, attacker established persistence, or large-scale sensitive data access.
- **Sev 2 / High:** Evidence that token/session is used by an unauthorized party, with currently bounded scope.
- **Sev 3 / Medium:** Credible anomalous signals without confirmed unauthorized actions yet; preventive containment required.
- **Sev 4 / Low:** Weak alert or explainable false positive; continue monitoring and tuning detection.

Actual severity names and thresholds must follow organizational incident policy. When scope is unknown, provisionally classify under a reasonably high-risk scenario and downgrade as evidence warrants.

## 5. Overall Response Process

A session compromise incident typically moves through these phases:

1. Detect and triage.
2. Preserve evidence.
3. Contain sessions/tokens and halt ongoing actions.
4. Eradicate root causes and persistence.
5. Safely recover accounts/devices/services.
6. Monitor post-incident and confirm no recurrence.
7. Review, report, and improve controls.

```mermaid
flowchart TD
    A[Alert or user report] --> B[Triage: verify principal, session, risk]
    B --> C[Preserve evidence and timeline]
    C --> D{Credible evidence of compromise?}
    D -->|Yes or high risk| E[Contain: revoke session/token/device]
    D -->|Unclear| F[Step-up, restrict actions and investigate]
    F --> E
    E --> G[Eradicate: fix root cause, remove persistence]
    G --> H[Recover: verify user and enroll safe credentials]
    H --> I[Monitor: check new sessions and behavior]
    I --> J[Post-incident review]
```

Do not wait for investigation to finish before containing if the attacker can keep performing dangerous actions. For actions that destroy evidence or impact many users, coordinate with the incident commander and service owners per procedure.

## 6. Early-Stage Triage

Triage aims to quickly identify which session, which principal, which privileges, and whether the attacker is still active.

### Questions to Answer

- Who is the principal, and which account/tenant owns the session?
- Which session ID/reference, device reference, and token family are involved?
- When was the session created, and via which authentication method?
- Was MFA required and completed? Were there anomalous prompts?
- Was there step-up or reauthentication near the incident time?
- Which resources/actions did the session access?
- Were there refresh-token reuse or revocation events?
- Were any credentials, recovery methods, or roles modified?
- Are other sessions or devices on the same account affected?
- What data was read, modified, exported, or deleted?
- Are there signs the attacker still has access?

### Investigation Scope

Start from the suspected session, then expand by relationships:

- Other sessions of the same subject.
- Related refresh-token families and device credentials.
- Access tokens issued from the session.
- OAuth grants, passkeys, TOTP, and recovery methods.
- Linked/SSO accounts and IdP sessions if applicable.
- API keys or service credentials created during the suspicious window.
- Accounts/tenants/resources accessed by the session.
- Services accepting tokens from the same issuer or audience.

Do not assume every session system-wide is compromised. Expand scope based on evidence of affected credentials, signing keys, issuers, or control planes.

## 7. Preserving Evidence

Fast containment is essential, yet deleting sessions or resetting devices before recording metadata can destroy evidence. Collect minimum metadata before or alongside containment; do not delay revocation just for a perfect record.

### Evidence to Retain

| Category | Required Data | Notes |
| --- | --- | --- |
| Session metadata | Session reference, created/last-seen, expiry, status, device reference | Do not export raw session secrets |
| Authentication events | Method, factor, assurance, outcome, timestamp | Do not store raw passwords/OTPs/assertions |
| Token lifecycle | Token family reference, jti/reference, issued/rotated/revoked times | Do not store intact bearer tokens |
| Request activity | Route/action, resource reference, result, timestamp | Minimize PII |
| Device/network | Risk signal, normalized device/network class | Full IP only in restricted evidence store when needed |
| Authorization | Scope, permissions, policy version, decision | Do not log full tokens |
| Account changes | Password reset, email/recovery changes, passkey enrollment | Record actor and source |
| Administrative actions | Who revoked, when, reason, ticket/incident reference | Append-only audit |
| Infrastructure | Gateway/auth logs, IdP/MFA provider status, deployment changes | Synchronized timestamps and sources |

### Chain of Custody

- Record collector, timestamp, source, and reason.
- Use storage with access control and integrity protection.
- Keep originals or snapshots per policy.
- Record artifact hashes if integrity verification is needed.
- Restrict permission to view raw evidence.
- Log all accesses and exports.
- Apply retention and legal hold per applicable requirements.

Never send session cookies, access tokens, or refresh tokens via chat/email to “inspect.” If token verification is needed, use references, hashes, or a controlled investigation environment.

## 8. Containment: Revoking Sessions and Tokens

Containment must strip the attacker's ability to use the hijacked session. You must understand the session architecture to know which revocation operations take effect immediately.

### Revoking a Single Session

For server-side sessions, mark the session revoked/invalid in the authoritative state store. Every request must check state or use caches with invalidation and bounded propagation delay.

Typical steps include:

1. Identify the session reference and principal.
2. Save necessary metadata for the incident.
3. Transition the session to `REVOKED` atomically.
4. Clear or invalidate client cookies where possible.
5. Reject subsequent requests bearing the old session identifier.
6. Audit the actor, reason, and incident reference.
7. Verify nodes/regions have received the revocation state.

Clearing cookies in a browser does not revoke the attacker's copy of the cookie. The backend must reject the old session.

### Revoking All Sessions of an Account

Use when there is evidence of account takeover, primary credential compromise, recovery method tampering, or when affected sessions cannot be isolated.

The account's session version/security stamp can be incremented. All older sessions carrying a lower version are rejected. This mechanism is useful for global logout, though caches, offline services, and policy-permitted sessions must be accounted for.

### Revoking a Refresh-Token Family

If a refresh token is exposed or reuse detection triggers:

- Revoke the token family by subject/client/device as appropriate.
- Invalidate the current refresh token and descendant tokens.
- Mark the associated device/session untrusted.
- Require reauthentication through a secure flow.
- Inspect which access tokens were issued using that token.
- Send security notifications through a verified channel.

Do not delete only the local refresh token. The attacker may hold a separate copy.

### Self-Contained JWT Access Tokens

JWT access tokens are commonly verified locally via signature and claims. If resource servers do not check server-side state, revoking a refresh token does not make an already-issued JWT vanish. The token may remain accepted until expiry.

Options to reduce the exposure window:

- Short access token lifetimes.
- Introspection or session/status lookup for sensitive actions.
- Denylist by `jti`/reference for the remaining validity period.
- Account/session version or token epoch verified at the resource server.
- Revoking grants and refresh-token families to prevent new token issuance.
- Step-up and authorization checks for high-value actions.

Each option carries trade-offs in latency, availability, and cost. If using a denylist, revocations must distribute fast enough to all verifiers. If relying solely on expiry, the remaining window until token expiration must be accepted.

### Do Not Rotate Signing Keys Merely Because One Session Leaked

Signing-key compromise is an issuer/trust-infrastructure incident. An exposed session cookie or refresh token does not by itself prove the private signing key was compromised. Rotating signing keys does not revoke server-side sessions and can cause a major outage. Perform emergency key rollover only when there is evidence or credible risk of key compromise; if needed, follow a dedicated issuer/JWKS and token validation playbook.

## 9. Containment by Impact Scope

| Scenario | Containment Action |
| --- | --- |
| Single session cookie stolen, account otherwise safe | Revoke the specific session, inspect activity and source |
| Refresh token exposed | Revoke token family, related sessions/devices, inspect issued access tokens |
| User confirms account takeover | Global logout, lock sensitive changes, re-verify identity |
| Admin session hijacked | Revoke immediately, disable/step-up admin access, audit privilege changes |
| Device lost | Revoke device key, refresh family, and device-bound sessions |
| Malware controls browser | Revoke sessions, isolate device per endpoint response procedure |
| IdP session compromised | Coordinate with IdP owner, revoke federated sessions/grants, inspect downstream |
| Token signing key exposed | Dedicated issuer/key incident, stop signing with old key, handle verifiers/tokens |
| Multiple accounts affected | Expand incident scope, rate-limit/risk controls, coordinate with incident commander |

### Rate Limits and Temporary Locks

Sensitive actions can be paused, step-up required, or accounts locked during investigation. Avoid broad, unfounded lockouts, as attackers can exploit them to cause denial of service. Choose reversible controls with owner approval.

## 10. Eradication: Removing Root Causes and Persistence

Revoking a session only stops use of the current credential. If the root cause persists, the attacker can obtain a new session or retain access via other persistence.

### Investigating the Compromise Source

- XSS, compromised dependencies, or third-party scripts.
- Malware, browser extensions, remote access tools, or rooted/jailbroken devices.
- Tokens logged in applications/APMs/traces.
- Insecure secret storage or exposed backups.
- Session fixation from failing to rotate identifiers.
- CSRF or missing origin/anti-CSRF checks.
- Misconfigured refresh-token rotation/reuse detection.
- Improper OAuth redirects/callbacks or token audiences.
- Weak admin/support session-reset workflows.
- Phishing/MFA fatigue and step-up not bound to transactions.
- Account recovery abused to enroll new credentials.
- Overly broad service permissions or confused deputy flaws.

### Removing Persistence

Check and remediate if the attacker:

- Added passkeys, authenticators, or recovery emails/phones.
- Created API keys, OAuth grants, app passwords, or device credentials.
- Added users/admins, service accounts, or roles.
- Created new sessions or additional refresh-token families.
- Modified email addresses, phone numbers, or recovery details.
- Modified forwarding rules, webhooks, integrations, or trusted devices.
- Disabled audits/alerts or altered security policies.

Do not merely reset the password and close the incident. Every mechanism that can re-establish access must be checked.

## 11. Recovery: Safely Restoring the Account

Recovery begins only once the attacker is sufficiently contained and the primary cause is addressed or controlled. Users must be verified through an appropriate flow, especially if email/phone or authenticators were modified.

### Verifying the User

- Use a pre-registered recovery method that remains trustworthy.
- If a recovery channel was compromised, do not use that channel as sole proof.
- For privileged accounts, use stronger proofing/approval procedures.
- Notify of changes and session revocations over a verified channel.
- Ask the user to check for unusual activity and data changes.
- Never ask users to send passwords, OTPs, or private keys to support.

### Establishing New Credentials

Depending on the root cause, you may need to:

- Reset the password via a secure flow.
- Enroll a new passkey or security key.
- Re-enroll TOTP/push authenticators.
- Issue new recovery codes and revoke old ones.
- Enroll a new device key and revoke the old public key.
- Reauthorize necessary OAuth apps/integrations.
- Restore verified email/phone/recovery methods.
- Create a new session with a fresh identifier and appropriate assurance.

Changing a password does not automatically revoke passkeys, TOTP seeds, refresh-token families, OAuth grants, or sessions across every system. The recovery plan must list every affected credential type.

### Post-Recovery Action Restrictions

For high-risk incidents, apply cooling-off periods or temporary restrictions on payout changes, recovery emails, API keys, and admin privileges. Clearly communicate the reason and how to verify; avoid designing a workflow that locks legitimate users out of essential data longer than necessary.

## 12. Session Design to Reduce Impact

Effective incident response requires a session foundation capable of identifying and revoking individual sessions.

### Session Identifiers

- Use cryptographically random values with sufficient entropy.
- Do not encode user IDs or timestamps into session IDs.
- Do not accept client-chosen session IDs.
- Rotate IDs after login, MFA step-up, and privilege changes.
- Never place session IDs in URLs.
- Avoid logging session secrets; log non-sensitive references.

### Browser Cookies

Attributes typically needed:

- `Secure`: sent only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `SameSite`: reduces automatic cookie transmission on certain cross-site requests.
- `Domain`/`Path` restricted to the proper scope.
- Prefixes like `__Host-` where appropriate to reduce cookie injection/domain confusion.
- `Max-Age`/`Expires` aligned with idle and absolute timeouts.

Cookie flags do not replace CSRF defenses, XSS prevention, server-side authorization, or session revocation.

### Idle Timeout and Absolute Timeout

- Idle timeout terminates a session after a period of inactivity.
- Absolute timeout caps total session age regardless of activity.
- Reauthentication/step-up is required for high-risk actions.
- Timeouts depend on assurance, account type, device, and threat model.

Do not extend sessions indefinitely simply because background requests or polling occur. Define meaningful activity and prevent attackers from keeping sessions alive via automated traffic.

### Session Binding and Device Context

Sessions can be bound to device-bound keys or select device attributes to improve detection of copied tokens. However, rigid IP/user-agent binding can cause false positives. Use binding as a risk signal or proof-of-possession when supported by the protocol, not treating fingerprints as certain identity.

## 13. Refresh-Token Rotation and Reuse Detection

Refresh-token rotation reduces the value of a stolen token by replacing it on every refresh and detecting if an old token reappears.

### Token Families

A family can be modeled as:

- Family ID bound to subject, client, and device/session.
- Current token in `ACTIVE` status.
- On each successful refresh, the old token transitions to `ROTATED` and the new token becomes `ACTIVE`.
- If a `ROTATED` token reappears, the server detects reuse.
- Policy may revoke the entire family and require reauthentication.

### Race Conditions

Two tabs or two concurrent requests may use the same refresh token. If one request rotates successfully and the other arrives slightly later, the server might mistake it for attacker reuse. Reduce risk by:

- Client single-flight refresh so only one refresh request runs at a time.
- Synchronizing the new token before subsequent requests use it.
- Well-designed idempotency or grace semantics if supported by the protocol/provider.
- Never accepting old tokens indefinitely just to support retries.
- Logging reason categories and correlation IDs to distinguish races from real reuse.

### When Reuse Is Detected

Do not merely return `invalid_grant`. Mark the family compromised/revoked per policy, record a security event, revoke related sessions/devices, and evaluate access tokens issued from that family. Notify the user when the account may be affected.

## 14. SSO and Identity Provider Sessions

An application may have its own local session in addition to a session at the Identity Provider. Logging out in one place does not automatically end sessions everywhere.

### Local Logout vs. IdP Logout

- Local logout: the application destroys only its own session.
- RP-initiated logout: the application requests the IdP to end the session per OIDC profile.
- SAML Single Logout: exchanges logout messages per federation configuration and trust.
- Token revocation: revokes tokens/grants per provider endpoint and semantics.
- Global session revocation: policy at the IdP or central system invalidates multiple sessions.

Understand whether the provider supports front-channel/back-channel logout, token revocation, and propagation to relying parties. Never claim system-wide logout if only local cookies were cleared.

### When an IdP Session Is Compromised

- Coordinate with the IdP owner to revoke the session.
- Identify downstream RPs/sessions created from the IdP assertion.
- Inspect authentication timestamp, issuer, subject, and assurance.
- Revoke local sessions/tokens at affected RPs.
- Inspect OAuth grants, refresh-token families, and account linking.
- Check IdP signing keys and metadata only when there is evidence of key/trust compromise.

## 15. Java: Modeling the Session Revocation Flow

The following example illustrates deciding to revoke a session and token family within a transaction. The repository must provide atomic operations; this code does not replace real adapters for Redis, databases, or authorization servers.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum SessionStatus {
    ACTIVE,
    REVOKED,
    EXPIRED
}

enum IncidentReason {
    SUSPECTED_SESSION_THEFT,
    CONFIRMED_SESSION_THEFT,
    REFRESH_TOKEN_REUSE,
    DEVICE_LOST,
    ACCOUNT_TAKEOVER
}

record SessionRecord(
        String sessionRef,
        String subjectId,
        String tokenFamilyRef,
        String deviceRef,
        SessionStatus status,
        Instant expiresAt
) {}

record RevokeCommand(
        String sessionRef,
        String subjectId,
        IncidentReason reason,
        String incidentRef,
        String actorId,
        Instant occurredAt
) {}

record RevokeResult(
        boolean revocationQueued,
        String sessionRef,
        String tokenFamilyRef
) {}

interface SessionRepository {
    // In one database transaction: revoke ACTIVE session and insert an outbox event.
    boolean revokeAndEnqueueOutboxIfActive(
            String sessionRef,
            String subjectId,
            String tokenFamilyRef,
            String actorId,
            String incidentRef,
            Instant revokedAt,
            String reason
    );

    SessionRecord findByReference(String sessionRef);
}

final class SessionIncidentResponder {
    private final SessionRepository sessions;

    SessionIncidentResponder(SessionRepository sessions) {
        this.sessions = Objects.requireNonNull(sessions);
    }

    RevokeResult revoke(RevokeCommand command) {
        if (command == null
                || blank(command.sessionRef())
                || blank(command.subjectId())
                || blank(command.incidentRef())
                || blank(command.actorId())
                || command.reason() == null
                || command.occurredAt() == null) {
            throw new IllegalArgumentException("Invalid revoke command");
        }

        SessionRecord record =
                sessions.findByReference(command.sessionRef());

        if (record == null
                || !command.subjectId().equals(record.subjectId())) {
            return new RevokeResult(false, command.sessionRef(), null);
        }

        boolean queued = sessions.revokeAndEnqueueOutboxIfActive(
                record.sessionRef(),
                record.subjectId(),
                record.tokenFamilyRef(),
                command.actorId(),
                command.incidentRef(),
                command.occurredAt(),
                command.reason().name()
        );

        if (!queued) {
            return new RevokeResult(
                    false,
                    record.sessionRef(),
                    record.tokenFamilyRef()
            );
        }

        return new RevokeResult(
                true,
                record.sessionRef(),
                record.tokenFamilyRef()
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

This is a policy sketch. The repository must update the session and insert the outbox event within the same database transaction. An outbox dispatcher will idempotently retry revoking the token family, emit cache invalidations, and write audits; thus a failure in one dependency will not drop follow-up processing. The `revocationQueued` result only confirms the work was durably written to the outbox, not that all verifiers have received the revocation. Track propagation until complete. Never pass raw cookies/tokens into commands or audits.

### Atomic SQL Revocation

```sql
UPDATE auth_sessions
SET status = 'REVOKED',
    revoked_at = :now,
    revoke_reason = :reason,
    incident_ref = :incident_ref
WHERE session_ref = :session_ref
  AND subject_id = :subject_id
  AND status = 'ACTIVE'
  AND expires_at > :now;
```

Check the update count. Use unique references and transactions/outbox to emit invalidation events to caches/verifiers. If the update count is 0, check whether the status is already revoked/expired per policy; never reactivate the session.

### Account-Wide Revocation

```sql
UPDATE auth_sessions
SET status = 'REVOKED',
    revoked_at = :now,
    revoke_reason = 'ACCOUNT_SECURITY_RESET',
    incident_ref = :incident_ref
WHERE subject_id = :subject_id
  AND status = 'ACTIVE';
```

In large systems, a session epoch/security stamp can be used to avoid updating millions of records synchronously. Resource servers must check the epoch with appropriate consistency and propagation; if cached too long, the attacker can keep using the old session.

## 16. Communication and Coordination During the Incident

Notifications must be timely, accurate, and avoid disclosing details that help attackers evade detection.

### User Notification Content

May include:

- The organization detected suspicious login/session activity.
- Affected sessions or devices have been revoked if that is complete.
- The user must sign in again via the official website/app.
- Guidance to review activity and change credentials if required.
- How to contact support via a verified channel.
- Which changes or transactions the user should check.
- Time of the next update if the incident is not yet closed.

Never declare “your account is safe” before investigation finishes. Never ask users to send passwords, OTPs, recovery codes, tokens, or private keys.

### Internal Coordination

| Role | Responsibilities |
| --- | --- |
| Incident commander | Decides severity, scope, priorities, and escalation |
| Identity/auth owner | Revokes sessions, token families, grants, and credentials |
| Security/IR | Triage, forensics, threat hunting, and containment |
| Service owner | Inspects actions/resources and restores services |
| Endpoint/IT | Supports isolation, cleaning, or device replacement |
| Privacy/legal | Assesses notification obligations and data handling |
| Support/communications | Assists users using verified scripts |

Only authorized personnel may perform global revocations, disable accounts, or make broad policy changes. Record decisions and rationale.

## 17. Monitoring and Metrics for Session Compromise

Metrics help spot trends, but keep labels bounded and avoid PII.

| Metric | Meaning |
| --- | --- |
| `auth_session_created_total` | Sessions created by outcome/method |
| `auth_session_revoked_total` | Sessions revoked by reason category |
| `auth_session_active` | Aggregate active session count |
| `auth_session_revoke_propagation_seconds` | Time for revocation to reach verifiers/caches |
| `auth_refresh_reuse_detected_total` | Refresh token reuse detections |
| `auth_session_anomaly_total` | Risk engine recorded anomaly categories |
| `auth_step_up_required_total` | Count of policy-triggered step-up prompts |
| `auth_step_up_failed_total` | Failed step-ups |
| `auth_device_credential_revoked_total` | Revoked device keys/certificates |
| `auth_global_logout_total` | Account-wide revocations executed |
| `auth_session_invalid_after_revoke_total` | Requests continuing to use revoked sessions |

### Suggested Alerts

- Refresh-token reuse spikes above baseline.
- Session is revoked yet old requests continue being accepted past SLA.
- Admin session appears from an unusual risk context.
- One account gains many new sessions/devices in a short time.
- Multiple accounts exhibit the same session anomaly pattern.
- New session created immediately after account recovery or unusual MFA change.
- Global logout/revocation fails or propagation lags.
- Audit event fails to record after a critical revocation action.

Do not use usernames, session IDs, tokens, full IPs, or arbitrary device IDs as metric labels. Drill-down by principal/session reference must go through an access-controlled event store.

## 18. Session Compromise Response Test Matrix

| Case | Action | Expected Result |
| --- | --- | --- |
| Revoke one session | Revoke ACTIVE session with matching subject | Session moves to REVOKED, subsequent requests rejected |
| Subject mismatch | Send command to revoke another user's session | Not revoked, audited/alerted per policy |
| Duplicate revoke | Resend identical command | Idempotent, no invalid state change |
| Copied cookie | Use old cookie after revocation | Server rejects |
| Unexpired JWT | Revoke refresh token while self-contained JWT remains valid | Test confirms limit; denylist/introspection/expiry policy operates |
| Refresh-token reuse | Use already-rotated token | Family revoked per policy and security event logged |
| Concurrent refresh | Two simultaneous refresh requests from valid client | Race handled per policy, avoiding false compromise if synchronized |
| Session fixation | Keep pre-login ID | ID rotated; old ID cannot access authenticated session |
| Global logout | Increment session epoch/revoke all sessions | Old sessions rejected within propagation SLA |
| Multi-region revoke | Revoke in region A, send request to B | B rejects within defined propagation bound |
| Stale cache | Verifier holds cached old session | Invalidation or TTL ensures SLA compliance |
| Device lost | Revoke device credential and token family | Old device proof/session rejected |
| MFA fatigue | Multiple unusual push prompts | Detection/rate controls trigger |
| Attacker-added passkey | Detect unauthorized new credential | Credential removed/revoked and account audited |
| Recovery method changed | Email/phone recovery altered | Changes frozen/restricted, re-verified |
| SSO logout | Local and IdP sessions differ in state | Logout scope accurately reflected/recorded |
| Audit failure | Audit store temporarily unavailable during revocation | Outbox/retry ensures record is not lost |
| Token leak in logs | Scan logs/APM | No raw bearer tokens/cookies |
| Session replay | Replay request with old session | Revocation/expiry/risk policy rejects as designed |
| Admin compromise | Admin session performs sensitive action | High-priority containment, full audit |
| Recovery completion | User verifies and enrolls new credentials | New session created, old credentials stay revoked |
| Post-incident monitoring | Monitor account after recovery | No unusual new persistence/sessions appear |

## 19. Common Response Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Only clearing browser cookies | Attacker retains cookie copy | Revoke session server-side |
| Only changing password | Old refresh tokens/passkeys/sessions may remain valid | Revoke every related credential/session |
| Only revoking refresh token | Self-contained JWT access tokens may still be accepted | Short lifetime, introspection, denylist, or session epoch |
| Not checking token family | Attacker uses other descendant tokens | Revoke family and inspect issuance history |
| Rotating signing keys without basis | Major outage while exposed sessions persist | Distinguish session compromise from issuer key compromise |
| Deleting evidence before triage | Loss of timeline and scope | Preserve metadata alongside containment |
| Treating IP as identity | Locking out legitimate users or missing attackers | Combine multiple risk signals |
| Resetting password via weak recovery | Attacker re-takes account | Appropriate proofing/step-up and notification |
| Not checking new passkeys/MFA | Attacker retains persistence | Credential inventory and enrollment audit |
| Only revoking local session | IdP or downstream RP sessions stay alive | Coordinate SSO/IdP and downstream revocation |
| Ignoring caches/regions | Revoked session still accepted on other nodes | Propagation SLA, shared state, and testing |
| Bulk locking accounts | Attacker causes denial of service | Risk-based containment and narrow scope |
| Not checking actions performed | Unaddressed data/financial damage | Resource audit, transaction review, and remediation |
| Communicating too early or inaccurately | Causes panic or leaks detection logic | Comms grounded in evidence and incident commander |
| No post-recovery monitoring | Attacker re-enters | Post-incident watch and credential reviews |

## 20. Applied Exercise

A finance employee reports receiving a new login notification despite not logging in. The backend detects the same session reference used from two client contexts minutes apart. The session was created after a password + push MFA login. The user confirms tapping approve on a push notification they did not initiate. During that session, the attacker read payout lists, added an OAuth integration, and generated a new refresh token. The access token is a 20-minute JWT; resource servers verify only signature and expiry, without introspection. The system runs across three regions and caches session status for 10 minutes.

**Requirements:**

1. Classify the incident and identify what evidence supports the conclusion of session/account compromise.
2. Build a timeline from password verification, push approval, and session creation to payout access and OAuth integration.
3. Identify the session, refresh-token family, OAuth grant, integration, and credentials/devices to revoke.
4. Propose immediate containment within the first 15 minutes, covering all three regions and the session status cache.
5. Analyze the 20-minute unexpired access JWT: what does revoking the refresh token achieve and what does it not achieve?
6. Design how to prevent the old session from continuing to work during the 10-minute cache window.
7. Hunt for persistence: OAuth integrations, passkeys, MFA, recovery methods, and other sessions.
8. Design recovery for the finance employee to verify identity, enroll new MFA/passkeys, and audit payouts.
9. Propose push MFA improvements to defend against fatigue and bind approval to transaction/context.
10. Write tests for multi-region revocation, unexpired JWT, refresh-token reuse, global logout, and audit propagation.
11. Propose user notifications and post-incident monitoring metrics.

**Self-Assessment Hint:** This is an incident with strong evidence because the user did not initiate the push yet approved it, the session shows usage from a different client context, and the attacker created an integration/refresh token. You must revoke the session and token family, revoke the unauthorized OAuth grant/integration, inspect payouts and new credentials, and address unexpired access JWTs at resource servers. A 10-minute cache creates a window where the attacker can keep using the session; containment must account for real propagation across all three regions.

---

**Key Point:** Session compromise response must **preserve evidence, revoke authentication state at the right scope, eliminate persistence, and restore identity through a trusted flow**. Clearing cookies or changing passwords is insufficient if the attacker still holds refresh tokens, access JWTs, IdP sessions, OAuth grants, or device credentials. Design revocable sessions, monitor propagation to every verifier, and require transaction-bound step-up for high-risk actions.
