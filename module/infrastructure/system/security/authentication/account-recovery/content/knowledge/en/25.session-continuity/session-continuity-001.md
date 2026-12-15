# Pre recovery session handling

## 1. Why must sessions be handled before recovery?

A user forgets their password, yet the application is still open on their laptop. Another person loses a phone that is still signed in. In a more severe incident, both the account owner and an attacker hold active sessions when a recovery request is submitted.

If the system focuses only on the reset token or the MFA re-enrollment step, existing sessions can continue changing the email address, adding a passkey, issuing new tokens, or reading data while the account owner is verifying their identity.

**Pre recovery session handling** is the evaluation and control of access sessions that already exist before a recovery transaction completes. Its scope includes inventorying, retaining, restricting privileges, requiring fresh evidence, or revoking those sessions according to the level of verification and risk.

In designing account recovery when a password, MFA, passkey, or authentication device is lost, two requirements must be satisfied simultaneously:

- An unverified request must not become a tool for arbitrarily locking out legitimate users.
- A live session must not become a path that allows an attacker to bypass an account protection decision.

The goal of this lesson is to determine **which events are sufficient to change session privileges**, where those changes take effect, and how renewal paths are prevented from restoring blocked privileges.

## 2. Which access sessions must be inventoried?

A “session” should not be equated solely with a cookie in an open browser tab.

| Component | Example | Issue to evaluate before recovery |
|---|---|---|
| Server-side web session | Cookie referencing a session record | Is it still valid, or could it be copied or renewed? |
| Mobile application session | App holding a session secret | Can a lost device continue calling APIs? |
| Access token | Token sent to a resource server | Do authorization checkpoints recognize the new protection state? |
| Refresh token and renewal chain | Token used to obtain a new access token | Can an old session keep generating new privileges? |
| Long-lived connection | WebSocket or private data stream | Are already-open connections re-checked? |
| Remember-login mechanism | Remember-me token or trusted-browser record | Can it re-establish a session without the required evidence? |
| External SSO session | Session at an Identity Provider | After blocking at the application, can SSO re-create unauthorized access? |

NIST notes that access tokens and refresh tokens may remain valid after an authentication session ends; possessing an access token does not by itself prove the user is present. [Source: NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

An API key or a grant issued to a third-party application is not necessarily an interactive session. However, if it allows account access after sessions are revoked, it must be included in the incident scope assessment. One should not claim to have “closed all access paths” merely by deleting web sessions.

## 3. Separating old sessions, recovery context, and fresh evidence

These three objects serve different purposes:

| Object | Role | What must not be inferred automatically |
|---|---|---|
| Pre-recovery existing session | Maintains privileges from a prior authentication | The holder is definitely the account owner |
| Recovery context | Links steps within a recovery case | The context holder may use the entire account |
| Fresh verified evidence | Supports a decision for a specific action | Every other method or session is safe |

Someone holding a session may have forgotten one factor while still being the legitimate owner. It could also be an attacker who stole a cookie. Therefore, a session is useful context data, but it should not be the sole condition for replacing MFA or approving a sensitive recovery request.

For example, a “I am still signed in on this device” button may lead to reauthentication using a still-trusted factor. It should not directly issue a grant to replace a passkey or change an email address.

If the user can no longer provide the required evidence, the system needs an appropriate recovery path. It should not create a loop forcing them to always use the exact lost device in order to start recovery.

## 4. Distinguishing public requests from verified protection events

### 4.1. Unverified recovery request

Someone who knows an email address submits a forgot-password request. At this step, the system does not yet know whether it is the account owner or someone trying to harass them.

OWASP recommends consistent responses for existing and non-existing accounts, and not altering the account solely because an unverified reset request was made. [Source: OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Following that principle, a design may record the request, apply rate limits, and provide guidance while keeping the current session policy intact. Do not revoke all sessions or expose a list of devices solely from an account identifier.

### 4.2. Loss or suspected compromise report eligible for protection

A report may be verified sufficiently to limit damage before it qualifies to grant full recovery privileges. These two decisions need separate criteria.

For example, an organization may have a process to verify a lost-device report via a backup authenticator or a controlled support channel. Once eligible, the system can suspend the related access privileges or place the account in protection mode. That decision does not simultaneously grant authority to enroll a new authenticator.

There is no single combination of evidence suitable for every product. Policy must describe who may make the request, what evidence is accepted, the scope of protection, and how false reports are handled.

### 4.3. Approved or completed recovery

When the evidence satisfies policy, the system may allow replacing the lost factor using a narrowly scoped grant. Existing sessions must still be handled according to the protection decision, rather than automatically regaining full privileges simply because the case transitions state.

OWASP points out that resetting a password is not sufficient to regain control of a compromised account if the attacker still holds sessions or has modified security methods. [Source: OWASP — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

## 5. Capturing state before changing privileges

A pre-recovery context record helps explain why a session was kept, restricted, or revoked. This is protected operational information, not data returned to anyone who knows the account email.

| Reference data | Intended use |
|---|---|
| Internal session reference | Correlates decisions without logging session secrets |
| Session creation time | Identifies which phase the session belongs to |
| Actual authentication time | Evaluates the freshness of evidence |
| Recorded authentication method and source | Identifies what evidence established the privileges |
| Last seen activity | Supports investigation and user experience |
| Associated renewal chain | Blocks issuing further tokens from revoked authority |
| Session security version | Compares against the current protection decision |
| Necessary environment signals | Supports risk analysis, with data minimization |

Three timestamps should not be conflated:

```text
issuedAt   : when the session or token under evaluation was issued
authTime   : when the user actually performed the corresponding authentication
lastSeenAt : when the system most recently observed activity
```

A token freshly issued via refresh may have a new `issuedAt` while still relying on an old authentication event. A continuously active session may also be in use by an attacker. Thus, “newly appeared” and “currently active” do not inherently elevate trust.

If the system lacks part of the history, record what is unknown. Do not infer that a session lacking risk data is a safe session.

During an ongoing incident, obtaining a full report should not delay immediate protective measures. The decision point can be recorded with the available references, and investigative data can be enriched afterward from controlled sources.

## 6. Policies for retaining, restricting, and revoking

The table below is an illustrative lesson policy. It must be adapted to the account type and potential impact, rather than treated as a mandatory rule set for every application.

| Scenario | Existing sessions | Sensitive security operations |
|---|---|---|
| Public recovery request only | Keep current policy | Continue enforcing baseline authentication requirements |
| Forgotten password, trusted evidence still available | May retain or require reauthentication per policy | Do not automatically allow changing MFA or email from an old session |
| Verified lost-device report | Restrict or revoke related sessions | Require separate criteria for factor replacement |
| Suspected compromise with unclear scope | May enable protection mode based on verified decision | Block changes that entrench access |
| Confirmed exposed session or access domain | Revoke according to incident scope, possibly account-wide | Do not rely on affected sessions for approval |

### Do not bind privileges to HTTP methods

If partial access is allowed in restricted mode, use an explicit allowlist of actions. Do not treat every `GET` request as safe: reading private data or downloading an account export can cause severe harm.

For instance, a learning application might allow reading public guides while blocking email changes, adding passkeys, exporting data, and viewing recovery secrets. When there are signs a session was stolen, read access to personal data must also be reviewed; “read-only” does not eliminate data exposure risk.

### Do not treat closing a tab as revocation

OWASP emphasizes invalidating sessions on the server side; deleting a cookie in one browser does not invalidate a stolen copy. [Source: OWASP — Session Management, Session Expiration](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-expiration).

A message telling the user to “log out from your old device” does not replace a revocation control that the user cannot perform because they have already lost that device.

## 7. State model with clear decision authority

**Recovery case state** can be separated from **account protection state**:

```text
Recovery case:
REQUESTED → EVIDENCE_PENDING → APPROVED → COMPLETED
                    └──────→ EXPIRED or CANCELLED

Account protection mode:
NORMAL
RECOVERY_PROTECTED
INCIDENT_LOCKDOWN
```

The names above are a reference model. The key point is not to conflate the two flows automatically.

- `REQUESTED` is insufficient to transition an account into full lockdown.
- `RECOVERY_PROTECTED` may retain a very narrow set of permissions once a protection decision is valid.
- `INCIDENT_LOCKDOWN` may require denying all existing normal sessions within the incident scope.
- Case expiration does not automatically clear a protection decision created by another incident.

For example, two cases coexist: a forgot-password request and a verified compromise report. When the forgot-password case expires, the system must not reset the entire account to `NORMAL` and reopen the attacker's access.

Each restriction should have a decision source, scope, version, and lifting condition. When multiple decisions overlap, they must be merged according to protection policy rather than letting the latest event overwrite all prior restrictions.

## 8. Validity boundaries using session versioning

One reference implementation uses a monotonically increasing version number for account session authority:

```text
Account.securityEpoch = 17
Session.securityEpoch = 17

Decision to revoke all old sessions:
Account.securityEpoch = 18

Sessions with epoch 17 are no longer accepted.
```

`securityEpoch` is an application design construct, not a standard claim built into every protocol. It is effective only when authorization checkpoints and token issuers actually enforce the corresponding rule.

Distinguish among:

| Attribute | Effect |
|---|---|
| `securityEpoch` | Determines which set of sessions remains acceptable |
| `guardVersion` | Detects changes to restriction mode or policy |
| Individual session revocation status | Blocks a specific session or renewal chain |
| Recovery case state | Coordinates evidence and authority for the recovery process |

It is unnecessary to increment the account-wide epoch for every public action or every recovery progress update. If only the restriction policy for a group of actions changes, a guard can be updated as designed. Once the decision is made to revoke all old sessions, incrementing the epoch provides a clearer boundary than comparing timestamps alone.

Do not decrement the epoch to “restore sessions” when a report is cancelled. Revoked privileges must be re-established through an authorized authentication flow. Reopening an old session record can also reopen a copy held by an attacker.

### Recording protection decisions as a business transaction

A flow entering protection mode can:

1. Verify that the internal decision is valid, targets the right account, and has not already been applied.
2. Lock or apply concurrency control to the authoritative security record.
3. Record the restriction mode, revocation scope, and new version according to policy.
4. Write the audit trail along with an outbox event in the same transaction boundary if sharing the same data store.
5. Signal relevant components and verify actual enforcement.

Asynchronous events propagate quickly, but they do not guarantee every consumer has updated. For high-impact operations, check sufficiently fresh state at the authoritative source or an equivalent well-designed mechanism.

## 9. Java pseudocode for evaluating existing sessions

The snippet below illustrates the authorization decision layer for a **regular application session**. It is not a complete cookie verifier, JWT validator, or recovery protocol.

`VerifiedSession` must be constructed by the backend after verifying the secret or signature, issuer, audience, and conditions corresponding to the session type. `AccountSecurity` must come from an authoritative state source sufficiently fresh for the action being evaluated.

```java
enum Decision {
    ALLOW,
    DENY,
    HOLD_DURING_RECOVERY,
    REQUIRE_FRESH_EVIDENCE
}

Decision evaluateExistingSession(
    VerifiedSession session,
    AccountSecurity security,
    Operation operation,
    Instant now
) {
    if (!session.accountId().equals(security.accountId())) {
        return Decision.DENY;
    }

    if (!session.isUsableAt(now) || session.isRevoked()) {
        return Decision.DENY;
    }

    if (session.securityEpoch() != security.securityEpoch()) {
        return Decision.DENY;
    }

    if (security.mode() == INCIDENT_LOCKDOWN) {
        return Decision.DENY;
    }

    if (security.mode() == RECOVERY_PROTECTED
            && !security.allowedDuringProtection(operation)) {
        return Decision.HOLD_DURING_RECOVERY;
    }

    if (!authorizationPolicy.permits(session, operation)) {
        return Decision.DENY;
    }

    if (!evidencePolicy.satisfies(session, operation, now)) {
        return Decision.REQUIRE_FRESH_EVIDENCE;
    }

    return Decision.ALLOW;
}
```

Constraints to preserve during implementation:

- Do not accept `mode`, `securityEpoch`, or evidence verification results from client-supplied JSON.
- `allowedDuringProtection` is an explicitly defined set of actions, not a “not a POST” condition.
- `evidencePolicy` checks the method, freshness, and evidence status; it does not merely check whether the session was recently refreshed.
- Recovery authority is checked using a separate context and grant. Do not change `INCIDENT_LOCKDOWN` into broad permission just to let recovery endpoints run.
- Logout endpoints, public guidance, and evidence submission have protection suited to their specific functions; do not force them through a full session that is supposed to be revoked.
- An `ALLOW` result must be bound to the state just read. For sensitive mutations, re-check security invariants at the point of write to avoid mid-flight state changes.

Do not implement this check only in the web UI while leaving mobile APIs, GraphQL, or background jobs on separate paths.

## 10. Blocking race conditions on renewal paths and in-flight requests

### 10.1. Refresh must not legitimize revoked authority

Suppose a refresh token belonging to epoch 17 is being processed while the account transitions to epoch 18.

Two outcomes can be acceptable in a design with a clear revocation boundary:

- A token issued before the boundary remains bound to the old authority and is rejected once the epoch changes.
- Token issuance is synchronized with the protection decision and rejected if the underlying authority is no longer valid.

Outcome to avoid:

```text
Old refresh token, epoch 17
  → reads current Account.securityEpoch = 18
  → stamps epoch 18 onto the new token
  → old token has regenerated authority after revocation
```

Issuing a new token must verify that the underlying authority is still permitted and synchronize with the protection boundary. Do not copy the account's new version to mask an old authentication origin.

RFC 9700 describes refresh token rotation and reuse detection as mechanisms to protect refresh tokens. Those mechanisms do not replace the application's decision on which sessions must be blocked during recovery. [Source: RFC 9700 — Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

### 10.2. Requests past middleware may still need re-evaluation

An email change request may pass middleware before protection mode is written. If it commits data after that boundary without re-checking, an attacker can still entrench control.

For sensitive operations, use a version condition on write, per-account locking, or an equivalent coordination mechanism. If the security state has changed, the request must be re-evaluated or aborted per policy.

Queued jobs to export data, issue keys, or change configuration must also carry the authorization context and re-verify at execution time. Revoking sessions does not automatically undo every job previously accepted.

### 10.3. Distributed latency must be visible

RFC 7009 notes that there may be propagation delay for revocation information across servers. Revoking related tokens also depends on the policy and capabilities of the authorization server. [Source: RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1).

Therefore, if a resource server only verifies a JWT signature without checking revocation, an old token may continue to be accepted until another blocking mechanism applies or it expires. Any claim of “immediate revocation” must match the actual enforcement path.

A design may use introspection, session state lookup, epoch checking, or a revocation list depending on architecture. With caching, define acceptable staleness, behavior when the state source fails, and how sensitive operations are handled. Do not promise a time bound if the system cannot guarantee it during faults.

WebSocket connections or private data streams must be re-checked or closed upon protection events. Blocking only new HTTP requests misses connections opened earlier.

## 11. SSO sessions and reauthentication via an IdP

When an application uses SSO, there are at least two state domains: the session at the RP and the session at the Identity Provider. Closing an RP session does not by itself prove the IdP session has been revoked.

In OpenID Connect, `auth_time` represents the time of authentication, while `iat` represents the time the ID Token was issued. The `max_age` parameter allows the RP to request an authentication age limit; the RP must validate the returned result accordingly. [Source: OpenID Connect Core 1.0 — Authentication Request and ID Token](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

The design consequence is that a browser returning from the IdP without requiring further user interaction should not be treated as fresh evidence strong enough for recovery. The RP must define the required evidence type and freshness, as well as how it coordinates with the IdP.

Claims about authentication methods or assurance levels must be validated within a legitimate protocol flow and mapped under a trust agreement. Do not elevate privileges merely because a client sends an `mfa` string or a `reauthenticated=true` flag.

Even when the IdP authenticates validly, the RP must still enforce the account's current protection state. If an old SSO session can silently mint a new RP session to bypass a lock, revocation at the RP has not achieved its goal.

## 12. User experience during the pre-recovery phase

### 12.1. Explain accurately what is being restricted

Messages should tie to actions, such as: “Security method changes are temporarily on hold while your recovery request is being processed.” Users need to know the next step without having to understand epochs or refresh tokens.

When reauthentication is required, inform the user which methods remain accepted and provide a support path if they no longer have any method. Do not loop endlessly asking for an OTP from a phone already reported lost.

If the current session must be revoked, explain the impact and where to continue recovery through a separately protected context. Revocation should not force the user to restart every case or allow submitted evidence to be mixed with another account.

### 12.2. Do not silently switch the identity of an open tab

For example, a browser is signed in to account B, but the user opens a recovery link for account A. The backend must bind evidence to the recovery case's account, not take the tab's current signed-in account as the default target.

Similarly, a valid session for B is not proof of ownership of A. Switching or signing in to an account requires explicit steps rather than merging contexts merely because they share a browser.

Simply opening a link via GET should not automatically log out another account, change security methods, or consume sensitive grants. Consider also that email scanners may prefetch links before the user interacts with them.

### 12.3. Preserve progress within safe data boundaries

Recovery progress can be maintained using a case reference or a clearly scoped short-lived context. Do not rely on a revoked old session as the sole way to continue.

For in-progress form data, evaluate sensitivity before preserving drafts. Do not move passwords, recovery codes, identity documents, or private data into browser storage merely to avoid losing input on logout.

## 13. Three timeline scenarios

### Scenario A — False recovery request meant to disrupt

1. Lan is using her account normally.
2. Someone else repeatedly enters Lan's email into the forgot-password form.
3. The system records the requests and rate-limits repeated submissions; Lan's sessions are not automatically revoked.
4. Changing security settings still requires completing appropriate evidence.

Lesson learned: initiating a public recovery case does not mean authority to request account changes has been verified.

### Scenario B — Both the account owner and an attacker hold sessions

1. Two sessions S1 and S2 both belong to epoch 17; the system does not know for sure who holds each session.
2. The account owner reports compromise and completes a process sufficient for a decision to revoke all old sessions.
3. The backend records epoch 18 and protection state per policy. S1 and S2 can no longer be used as normal sessions.
4. Recovery proceeds via a narrow, separately verified context.
5. A refresh using epoch 17 authority must not automatically mint an epoch 18 token.
6. After recovery, account usage privileges are re-established per policy; old sessions are not reopened by decrementing the epoch.

Lesson learned: when legitimate and stolen copies cannot be distinguished, keeping the “current session” just because it sent the request first can preserve the attacker's access.

### Scenario C — Forgotten password while an eligible trusted device remains

1. Minh forgets his password but still has another policy-accepted authenticator.
2. The old session helps Minh navigate to account management; authority to change the password relies on separately requested evidence.
3. The system allows only the targeted method change, without dropping MFA or allowing changes to every recovery channel.
4. Policy determines which sessions are retained, require reauthentication, or are revoked once the change completes.

Lesson learned: not every forgot-password request is an account takeover incident; handling must be based on evidence and potential impact.

## 14. Operational observability and limits of notifications

A reference event for the pre-recovery stage:

```json
{
  "eventType": "PRE_RECOVERY_SESSION_POLICY_APPLIED",
  "accountRef": "internal-account-reference",
  "recoveryCaseRef": "internal-case-reference",
  "decisionRef": "verified-protection-decision-reference",
  "previousSecurityEpoch": 17,
  "currentSecurityEpoch": 18,
  "action": "REVOKE_EXISTING_ACCOUNT_SESSIONS",
  "reason": "VERIFIED_ACCOUNT_COMPROMISE_REPORT",
  "policyVersion": "example-v1"
}
```

This is a decision record; it does not by itself prove every resource server has stopped accepting tokens. Distinguish between when the decision was committed and when components confirmed enforcement, if the architecture tracks confirmations.

Metrics that can help evaluate the policy:

| Metric | Question answered |
|---|---|
| Revocations caused by unverified requests | Is there a flaw letting outsiders easily cause account lockouts? |
| Requests blocked from old sessions | Are protection rules actually being enforced? |
| Successful refreshes after revocation boundary | Is there an unintended path regenerating authority? |
| Time to enforce protection state | Which service or cache introduces delay? |
| Users unable to continue recovery | Is the narrow context or guidance broken? |
| Sensitive changes during recovery | Are there actions needing investigation or tighter constraints? |

Do not log cookies, access tokens, refresh tokens, or recovery tokens. Use internal references to correlate events and protect read access to operational data. User notifications are a detection and guidance mechanism; they do not replace server-side access controls.

If a communication channel might be compromised, choose notification channels according to incident policy. Do not let an old session that just changed the email address become the sole authority on where all alerts are sent.

## 15. Design self-assessment questions

1. Which events are sufficient to retain, restrict, or revoke sessions, and where does the evidence for those events reside?
2. Can knowing only an account identifier cause all legitimate sessions to be closed?
3. Are old sessions treated as contextual signals or mistaken for proof of full account ownership?
4. Do the rules cover web sessions, mobile sessions, refresh tokens, long-lived connections, and SSO paths?
5. Do new tokens preserve their original authentication provenance, or are they elevated merely because they have a newer issuance timestamp?
6. Can requests that already passed middleware commit security changes after the account enters protection?
7. When a case expires, can the system accidentally lift restrictions from another case or incident?
8. If all old sessions are revoked, do users still have a narrowly scoped path to continue recovery?
9. Do “revoked” notices accurately reflect the system's enforcement boundaries and propagation delays?

Pre-recovery session handling must preserve a clear boundary between prior authority, evidence currently under verification, and newly granted authority. Experience continuity has value only when it does not let an untrusted session keep controlling the account.
