# Password compromise — Handling Exposed or Compromised Passwords

## 1. What Is Password Compromise?

**Password compromise** is a situation where the confidentiality or legitimate control of a password is no longer assured. An unauthorized party may have learned, copied, or used that password. The user may still sign in normally while the attacker also possesses the same secret.

For example, an employee enters their password on a fake sign-in page. Later they change their password on the real system, yet before the change, the attacker established a login session and added a recovery method. If the application only replaces the password hash value, those access paths may still persist.

In an Identity and Access Management platform, handling password compromise involves the entire credential lifecycle: detection, evidence evaluation, access restriction, credential invalidation, account-owner re-verification, and post-recovery monitoring. It also connects to MFA, sessions, OAuth/OIDC, SSO, privileges, and auditing.

After this lesson, learners will be able to:

- Distinguish an exposed password, an exposed password verifier, and a stolen session.
- Evaluate suspicious signals without automatically concluding the account is compromised.
- Design a controlled containment and recovery flow.
- Explain why changing a password is not enough to revoke all issued access rights.
- Apply account states and authentication epochs to restrict stale sessions.
- Identify evidence required before restoring normal access.

## 2. Distinguishing Types of Affected Assets

### 2.1. Passwords, Verifiers, and Sessions Play Different Roles

| Asset | When Exposed, What Can Happen? | Scope to Examine |
|---|---|---|
| Plaintext password | Another party can try signing in with that exact password | Current account and places reusing the same password. |
| Password verifier in database | Can be guessed offline, depending on algorithm, parameters, and password strength | Set of accounts with exposed verifiers, plus related infrastructure. |
| Session cookie or bearer access token | Can be used for access without re-entering the password | Sessions, tokens, permission scope, and remaining lifetime. |
| Refresh token | Can allow continuing to obtain access tokens per server policy | Authorization grant or related token family. |
| Reset token or recovery code | Can allow changing credentials or recovering the account | Recovery flow and accepted proofs. |
| Recovery email or MFA factor | Can weaken additional checks and ability to regain the account | Authenticators, communication channels, and change history. |

A password verifier is a representation used to verify passwords, typically consisting of a KDF output and related salt and parameter data. It is not ciphertext that can be decrypted to retrieve the password in the ordinary way. However, verifier exposure must never be treated as harmless: attackers can test many candidates offline.

Stealing a session cookie does not by itself prove the password is known. Conversely, a known password does not prove the attacker bypassed MFA or performed unauthorized actions. Response must be based on actual assets and evidence.

### 2.2. Paths Leading to Compromise

Typical scenarios include entering passwords on fake sites, reusing passwords breached at other services, device malware, credential sharing, exposure in logs or configuration, and unauthorized access to the authentication store.

Credential stuffing exploits exposed credentials to replay them on other systems. Brute force or password spraying relies on testing likely candidates. Mechanisms may appear together, yet evidence sources and blast radii are not necessarily identical.

MFA raises the requirement for sign-in; it does not erase the fact that the password was exposed. If a device or session is also compromised, changing the password on that same uncleaned device can let the new password continue to be captured.

## 3. From Suspicious Signals to Response Decisions

### 3.1. Do Not Collapse Every Alert into One Conclusion

| Signal | What Can Be Inferred | What Cannot Yet Be Asserted |
|---|---|---|
| Multiple failed sign-ins | Credential testing activity or user errors | That the password was guessed correctly. |
| Sign-in from a new device or location | Unusual context needing evaluation | Definitely an attacker; VPNs and network changes can add noise. |
| Current password matches breached-password data | That secret should no longer continue in use | That this application itself leaked or unauthorized login occurred. |
| User confirms entering password on a fake page | Strong grounds for password exposure | That sessions, MFA, and business data are unaffected. |
| Unrecognized MFA addition or recovery email change | Signs of loss of account control | That scope stopped at a single recovery method. |
| Confirmed unauthorized access to credential database | Incident affecting the authentication store | That every password has been recovered in plaintext. |

An alert needs a source, observation time, involved objects, and confidence level. New signals can raise or lower the initial assessment. Do not store merely a `compromised=true` flag lacking reason, scope, and actions taken.

### 3.2. Balancing Containment and Abuse Potential

If sending a single public request can lock any account, attackers turn protective features into disruption tools. A compromise report must pass through intake and verification mechanisms commensurate with risk.

At the same time, waiting for proof of every piece of damage before restricting a confirmed exposed credential can prolong unauthorized access windows. The system must predefine which signal levels permit stepping up verification, temporary restriction, or disabling credentials.

According to [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), evidence of authenticator compromise is grounds to force a password change and promptly suspend or revoke the affected authenticator. The document also distinguishes this from periodic password-change requirements. This is an event- and evidence-driven decision, not merely schedule-driven.

### 3.3. Two Distinct Response Scopes

**Single-account incident:** focuses on that account's sessions, credentials, recovery methods, activity, and permissions. Check whether secrets were reused elsewhere, without changing credentials of unrelated accounts.

**Credential store or authentication infrastructure incident:** determine the set of affected accounts, data access capability, and system integrity. Before collecting new passwords, contain the leak vector; if the environment remains compromised, newly changed secrets can continue to be exposed. The set of accounts to remediate is based on grounded scope, not merely how many people reported losing accounts.

## 4. Response Workflow in IAM

### 4.1. Stages and Observable Outcomes

```mermaid
flowchart TD
    A[Compromise signal or report] --> B[Verify source and determine scope]
    B --> C[Contain credential and restrict access]
    C --> D[Revoke related sessions, tokens, and access paths]
    D --> E[Verify account owner with appropriate proof]
    E --> F[Replace credential and address unauthorized changes]
    F --> G[Re-authenticate, restore access per policy]
    G --> H[Monitor and close incident when evidence suffices]
```

Stages can overlap in time. For example, revoking sessions and investigating access history can happen in parallel. The diagram shows conditional relationships, not a requirement to finish investigating every detail before containment.

| Stage | Observable Outcome Required |
|---|---|
| Intake and triage | Incident record, signal source, and initial scope exist. |
| Containment | Credential can no longer be used to create normal access per issued decision. |
| Revocation | In-scope session and token types are processed, with execution evidence. |
| Recovery | Account owner is verified, credential replaced, and unauthorized control paths addressed. |
| Monitoring | No unresolved remediation obligations remain; signs of re-intrusion are monitored. |

### 4.2. Retaining Evidence Without Retaining Secrets

Record sign-ins, authenticator changes, recovery-method changes, token issuances, permission changes, and related sensitive actions. Correlate timestamps across systems and preserve event identifiers for traceability.

Never ask users to resend the exposed password as proof. Never put passwords, OTPs, reset tokens, or bearer tokens into tickets. A protected event ID or internal session identifier supports investigation without increasing secret copies.

## 5. Account State and Permissions During Remediation

### 5.1. Illustrative State Model

```text
ACTIVE
  | containment decision from authorized source
  v
RECOVERY_REQUIRED
  | complete recovery conditions and re-authenticate
  v
ACTIVE

DISABLED: suspension state per separate policy;
does not automatically reopen merely because a new password was set.
```

`RECOVERY_REQUIRED` is a usable design, not a mandatory IAM protocol state name. This state distinguishes whether an account exists from whether existing credentials and sessions are permitted for use.

State-transition decisions must execute via authorized actions. Client-sent data such as `isCompromised=false` or `recoveryComplete=true` is not evidence to self-unlock an account.

### 5.2. Narrowly Scoped Recovery Sessions

A session serving recovery should invoke only operations necessary for the approved flow. For example, it may allow completing proof of control and setting a new credential, yet must not export data, create API keys, or grant roles.

| Action | Valid Normal Session | Recovery Session |
|---|---|---|
| Access business data | Per RBAC/ABAC and account state | Disallowed by default. |
| Execute granted recovery step | Per corresponding policy | Only the exact step and exact purpose. |
| Add MFA, change recovery email | Requires verification and separate policy | Not implicitly permitted merely by holding a reset token. |
| Grant administrative rights | Per privilege management flow | Never granted from password-recovery authority. |

Credential recovery authority does not equate to authority to edit the entire identity. This is applying least privilege during a high-risk period of the account.

### 5.3. Do Not Automatically Delete or Elevate Business Permissions

Access restriction should normally be represented by explicit state or blocking policies, rather than bulk-deleting roles and trying to restore them from memory. If unauthorized permissions were granted, review and revoke them based on evidence.

After recovery, the system still enforces RBAC, ABAC, privilege policies, and account conditions. An account suspended for another reason must not automatically return to `ACTIVE` simply because the user successfully changed their password.

## 6. Regaining Account Control

### 6.1. Proving Who Is Requesting Recovery

Requiring re-entry of the very password confirmed exposed does not suffice as sole proof for credential-change authority. Rely on methods still trustworthy and matching the account's assurance level.

Options can include another previously linked authenticator, valid recovery codes, or a controlled support workflow. Evidence combination must follow account policy; a single email channel does not implicitly satisfy assurance levels for every privileged account.

[OWASP on account recovery after suspected compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise) emphasizes reviewing active sessions, recovery info, and changed MFA. Do not blindly trust recently added channels. Changes must be reconciled with the verified account owner; old addresses also cannot be restored automatically if they may have lost security.

### 6.2. Reset Tokens Prove Only Their Granted Authority

Recovery tokens must bind to account, purpose, lifetime, and usage status. Records can store a verifier of the random token instead of the plaintext token. Upon consumption, checking and marking used must occur atomically so two concurrent requests cannot both succeed.

A design may bind tokens to the account's authentication version. When an account is contained or completes a credential change, tokens from the old version are no longer accepted. This rule must apply across legacy recovery endpoints too.

URLs containing tokens must be protected from logs, analytics, and leakage via third-party assets. Password-reset pages need not load components unrelated to recovery. Never send new passwords via email or give them to support staff to set in plaintext on a user's behalf.

### 6.3. Replacing Credentials and Checking Backdoors

New passwords must pass password policy, including checks against known exposed values, and then be stored using a salted verifier and suitable KDF. Users should choose service-unique secrets, preferably via a password manager.

Review related changes during the incident window: MFA factors, recovery codes, emails, phone numbers, trusted devices, and granted authorizations. Remove only untrusted or confirmed unauthorized links; wiping all authentication factors without preparing a recovery path can lock out the owner long-term.

After completion, route the user through the normal authentication flow with matching MFA requirements. Avoid turning reset tokens into full business-privilege sessions. Mark recovery complete only when additional incident conditions are met, rather than checking only that the new password was saved.

## 7. Revoking Sessions, Tokens, and Linked Access

### 7.1. Changing a Password Does Not Change Every Authentication State

Passwords are usually checked when creating a session or re-authenticating. Subsequent requests may carry only cookies or tokens. If the server checks only cookie or token signatures without checking revocation status, updating the password verifier will not affect those requests.

According to [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#manual-session-expiration), session termination must be enforced server-side. Deleting a cookie in one browser does not invalidate a stolen copy. Risk events and recovery also need binding to appropriate re-authentication requirements.

| Access Type | Action to Design | Limitation to Understand |
|---|---|---|
| Server-stored session | Mark revoked or delete session records in incident scope | Clearing the current browser's session does not cover other devices. |
| "Remember me" cookie | Invalidate the corresponding verifier or record | This cookie can recreate a session after normal sessions are deleted. |
| Refresh token | Revoke tokens or token families per server model | Blocking new issuance does not mean old access tokens are already blocked. |
| Opaque access token | Look up status or introspection per design | Caching valid results creates a revocation delay. |
| JWT access token | Have appropriate state, version, denylist, or lifetime-limit checks | Checking only signature and `exp` does not detect compromise events. |
| Reset links and recovery tokens | Invalidate outstanding tokens within revocation scope | If still valid, they can restore blocked access. |

Never use system-wide JWT signing-key rotation as a default action for one user's exposed password. Signing keys are a different asset with a different blast radius; key handling must be based on separate evidence and planning.

### 7.2. OAuth: Defining Revocation Scope

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1) defines OAuth token revocation and describes relationships between revoked tokens and related tokens or grants per authorization server policy. Never assume every token of a user is revoked from a single call for one refresh token.

In response design, inventory in-scope clients, grants, and tokens. Monitor errors and propagation delay while verifying rejection at resource servers. A "revocation request sent" message is not proof that every token consumer has enforced the decision.

Authorizations and API keys created during the compromise window require separate review. They can persist outside the initial login session. Conversely, do not automatically revoke all legitimate user integrations without evaluating scope and business impact.

### 7.3. SSO and Identity Linking

In SSO, passwords may belong to the identity provider while each application keeps its own local sessions. Handling at the IdP and handling at relying parties are related yet non-identical responsibilities.

For example, changing the password and ending the IdP session does not guarantee an application ended its local session unless both sides have a matching coordination mechanism. Conversely, logging out of one app may not stop the browser from using an active IdP session to sign back in.

An incident record should identify who owns credentials, where sessions reside, and which revocation or logout protocols are supported. Test actual behavior in applications rather than relying only on a "logged out everywhere" label in an admin UI.

If the application lets users link additional sign-in accounts, audit links created in the incident window. An unauthorized linked identity can become a backdoor even after the original password changed.

## 8. Java Example: Checking Account State and Authentication Epoch

### 8.1. The `authEpoch` Idea

A design can store an integer `authEpoch` on the account. When issuing a normal session, the session receives the current epoch. When old sessions must be invalidated, the server increments the epoch and sessions carrying old values fail the check gate.

```text
Initial account: state=ACTIVE, authEpoch=7
Session A: purpose=NORMAL, authEpoch=7

After containment decision:
Account: state=RECOVERY_REQUIRED, authEpoch=8
Session A: still carries authEpoch=7 -> rejected

After completing recovery per policy:
Account: state=ACTIVE, authEpoch=9
New sign-in creates session B: purpose=NORMAL, authEpoch=9
```

Numbers in the example are illustrative only. `authEpoch` is application-defined data, not a standard built-in claim understood by every JWT or OIDC provider. Both issuers and every verifier must be designed to enforce the rule together.

### 8.2. Illustrative Check Gate in Java 17

```java
import java.time.Instant;
import java.util.Objects;

public final class CompromiseGate {
    public enum AccountState {
        ACTIVE,
        RECOVERY_REQUIRED,
        DISABLED
    }

    public enum SessionPurpose {
        NORMAL,
        RECOVERY
    }

    public record AccountSnapshot(
            String subjectId,
            AccountState state,
            long authEpoch) {
        public AccountSnapshot {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(state);
            if (authEpoch < 0) {
                throw new IllegalArgumentException("Invalid auth epoch");
            }
        }
    }

    // Constructed only from server-side session or fully verified token.
    public record SessionProof(
            String subjectId,
            SessionPurpose purpose,
            long authEpoch,
            Instant expiresAt) {
        public SessionProof {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(purpose);
            Objects.requireNonNull(expiresAt);
            if (authEpoch < 0) {
                throw new IllegalArgumentException("Invalid auth epoch");
            }
        }
    }

    public boolean permitsNormalAction(
            SessionProof proof,
            AccountSnapshot current,
            Instant now) {
        Objects.requireNonNull(proof);
        Objects.requireNonNull(current);
        Objects.requireNonNull(now);

        return proof.subjectId().equals(current.subjectId())
                && proof.purpose() == SessionPurpose.NORMAL
                && current.state() == AccountState.ACTIVE
                && proof.authEpoch() == current.authEpoch()
                && now.isBefore(proof.expiresAt());
    }
}
```

This gate only answers whether account state and session permit continuing on the normal access path. It does not replace verifying signatures, issuer, audience, lifetime, and token bindings; nor does it replace RBAC/ABAC checks for specific resources.

`SessionProof` must never be constructed from unverified JSON fields sent by the client. `AccountSnapshot` must come from a trusted state source for the right account. If a multi-tenant system can collide on `subjectId`, include tenant or identity namespace in identifiers and match accordingly.

A session with `purpose=RECOVERY` will be rejected at this gate even if the account returned to `ACTIVE` and the epoch matches. Recovery endpoints need separate checks for purpose, granted step, and proof; never use normal-access gate results to authorize recovery.

### 8.3. State Updates Need Atomicity and Idempotency

Pseudocode for an account containment decision:

```text
begin transaction
    verify acting person or service has authority
    read and lock current account state

    if incident_action_id has already been applied to this account:
        return stored result, do not re-apply

    increment authEpoch
    if current state is not DISABLED:
        transition to RECOVERY_REQUIRED

    write decision and new epoch to audit
    write revocation event to outbox in same transaction
commit transaction

consumer processes revocation event with deduplication
track each target system until execution outcome is confirmed
```

The deduplication key must include the exact incident action and account. If a new incident occurs after the account has already been recovered, the system must be able to perform a new containment. Never use an "already handled" flag to ignore all future events.

An outbox avoids gaps between database updates and event publishing, yet does not make every service revoke instantaneously. Track event age, retries, errors, and results at execution points. Never mark response complete merely because writing to the outbox succeeded.

### 8.4. Caching and In-Flight Requests

If a service caches `AccountSnapshot` too long, stale sessions may still be accepted during the cache window. Define propagation limits, update mechanisms, and handling when state is unreachable. For sensitive actions, reading a fresher consistent source may be needed rather than an unverified snapshot.

A request may pass the gate right before `authEpoch` increments. Incrementing the epoch does not automatically cancel in-flight tasks, WebSocket connections, or queued background jobs. Depending on risk, re-check before performing sensitive side effects, attach the epoch to queued commands, or actively close related connections.

For credential replacement, version checks and change writes need concurrency control. Two recovery flows both passing preliminary checks must never both consume a token or overwrite each other's outcomes. Row locking, version-conditional updates, or equivalent transactional mechanisms can be used.

## 9. End-to-End Scenario: Admin Account Phished

An administrator reports entering their password on a fake page. The system has web sessions, a mobile app, refresh tokens for a client, and a feature to link extra SSO accounts.

| Relative Time | Event and Response |
|---|---|
| T0 | Receive report via designed channel; record account, timestamp, and evidence source. |
| T1 | Verify grounds, restrict account, increment authentication epoch, and block normal session creation with affected credential. |
| T2 | Revoke in-scope sessions and tokens; check remember-me mechanisms and open connections too. |
| T3 | Audit activity around incident window: role grants, API key creation, MFA additions, email changes, and identity links. |
| T4 | Verify account owner with trustworthy remaining proof; replace credential and address unauthorized changes. |
| T5 | Confirm revocation results across related systems, complete recovery conditions, then require re-login. |
| T6 | Monitor access and sensitive behavior; close incident once response obligations complete. |

If an unauthorized linked identity is found, changing the local password will not automatically unlink it. If a newly created API key is found, terminating the web session also does not prove the key is invalidated. Each access path needs its own owner and remediation action.

If review finds the account signs in solely via an IdP, the place to change the password is the IdP. The application must still handle its own sessions and coordinate checking related access paths. Never ask the user to give their IdP password to the application to "verify the incident."

For privileged accounts, review administrative actions within the affected window. Restoring credentials does not undo permission changes, data downloads, or configuration edits the attacker already performed.

## 10. Communication, Auditing, and Incident Closure Conditions

### 10.1. Appropriate Notification via Appropriate Channels

Notifications should state the action taken, what the user needs to do, and how to respond if they do not recognize the event. Never ask to reply to emails with passwords, OTPs, or recovery codes. Direct users to visit the known official application or recovery page instead of trusting arbitrary links in messages.

If recovery email is suspected compromised, do not send all required proof solely into that channel. Use notification and verification options designed by the organization, avoiding adding new channels solely on a support requester's claim.

Example wording after a containment decision:

> We have restricted normal access to your account following a security event. Please open the official application and follow the recovery process. If you do not recognize this event, contact support via published channels. Never share passwords or verification codes with anyone contacting you.

Do not claim "all access has been blocked" while still waiting for revocation confirmation from a system. Notifications must reflect actually observed state.

### 10.2. Audit Events Must Describe Decisions

Example filtered data for an event:

```text
event_type: ACCOUNT_CONTAINMENT_APPLIED
incident_id: incident-example-42
subject_id: internal-subject-reference
actor_type: SECURITY_WORKFLOW
reason: VERIFIED_PASSWORD_EXPOSURE
state_after: RECOVERY_REQUIRED
auth_epoch_after: 8
revocation_delivery: PENDING
```

This is an illustration, not a mandatory schema. Record authorized actor, reason, state version, timestamp, and outcome. Logs require appropriate read-access controls, retention periods, and integrity protection.

Never log raw tokens, old passwords, new passwords, or full recovery requests. Metrics can track time from compromise verification to access restriction, revocation latency, and open recovery incidents. Avoid using email or user IDs as unbounded metric labels.

### 10.3. Closing Incidents by Outcomes, Not Merely Actions

Closure criteria must match verified scope. For a single-account incident, this may include affected credential invalidated, account owner verified, related sessions and tokens handled, unauthorized changes reviewed, and notifications performed per policy.

For infrastructure incidents, confirm the leak vector is contained and remediation plans for affected accounts are complete. Never use a single user signing in successfully as proof that an entire credential-store incident has ended.

## 11. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Only updating the password verifier | Old sessions, tokens, or recovery paths may still work | Inventory and handle in-scope access paths. |
| Locking accounts from any public lost-password request | Can be abused to cause disruption | Distinguish reset requests from grounded containment decisions. |
| Using the exposed password as sole proof to recover | Anyone knowing the secret can hijack the change flow | Use other trustworthy remaining proof. |
| Trusting recently changed email or MFA | Can hand recovery authority to the attacker | Reconcile change origin and verify independently. |
| Automatically reopening `DISABLED` accounts after reset | Bypasses another suspension decision | Preserve state and require matching reopen approval. |
| Assuming valid JWT signatures are always acceptable | Fails to reflect revocation and current state | Add state-enforcement mechanisms suited to the token model. |
| Having revocation events without tracking consumers | Unknown whether target systems applied them | Record outcomes, bounded retries, and backlog alerts. |
| Requiring users to change passwords on a compromised device | New secret may continue to be stolen | Combine device remediation and use trusted environments. |
| Automatically restoring all previously held rights | May restore unauthorized granted rights | Evaluate permissions against authoritative sources and incident evidence. |

## 12. Scenarios to Verify During Implementation

The scenarios below help test response designs using test accounts and mock data. They are implementation criteria and do not require using real user passwords or tokens.

| Scenario | Expected Result |
|---|---|
| Session with stale epoch after containment decision | Normal access rejected wherever enforcement is required. |
| Recovery session calls data-export or role-grant API | Rejected for wrong purpose and missing permission. |
| `DISABLED` account completes password reset | Not automatically reopened. |
| Two requests concurrently consume one reset token | At most one credential change succeeds transactionally. |
| Repeating the same containment action due to retry | Produces no unintended extra effect; deduplicated result. |
| New incident occurs after prior recovery | Can perform new containment with new action identifier. |
| Revocation event arrives slowly at a service | Latency is observable; no false completion reported. |
| Resource server caches stale state | Revocation window is measured and meets defined policy. |
| Sensitive request started prior to event | Re-check or task-cancellation mechanism executes per design. |
| IdP logged out yet application still has a session | Application session is still handled and checked independently. |
| Unauthorized MFA or linked identity exists | Reviewed and removed within scope before closing incident. |
| Support workflows and error logs enabled | No passwords, raw reset tokens, or bearer tokens appear in collected data. |

## 13. Design Exercise

A learning platform has regular accounts and administrator accounts. Users sign in with password and MFA; the system issues web sessions and refresh tokens for a mobile app. An administrator reports entering their password on a fake page. Logs show an MFA method was added and an API key was created after that time.

Design the workflow from intake to incident closure. Clarify proof to verify, restricted access scope, how sessions and tokens are revoked, how newly created MFA and API keys are handled, and conditions to reopen administrative access.

Also explain behavior when the token-revocation service is unavailable, when two recovery requests run concurrently, and when the account is suspended for an independent reason. A complete design must show where the system observes execution outcomes, rather than merely listing called APIs.
