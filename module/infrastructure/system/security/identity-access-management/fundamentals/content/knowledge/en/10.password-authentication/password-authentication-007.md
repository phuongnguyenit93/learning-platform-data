# Password change

**Password change** is the operation of replacing an account's password after the system verifies the requester has permission to perform that change. In a typical self-service flow, the user is signed in and re-proves control of the account, usually with their current password and additional factors per policy.

This is a sensitive change in the identity lifecycle: whoever completes the operation can invalidate the old password and affect access of open sessions. Therefore, a password-change feature must address authentication, account scope, credential storage, login sessions, and auditing.

In an IAM platform, password change belongs to credential management. It does not by itself change RBAC roles, ABAC attributes, or granted permissions. After this lesson, learners will be able to describe a secure password-change flow, spot concurrent-update bugs, and explain why changing a password does not implicitly revoke all tokens.

## 1. Distinguishing Password Change from Related Operations

| Operation | Context | Proof and Scope |
|---|---|---|
| Self-service password change | User wants to replace the password currently in use | Valid session and re-verification per policy; local-password accounts typically check current password |
| Password reset | User forgot or cannot use current password | Valid recovery proof, such as a single-use token; has its own verification flow |
| Forced password change | System requires changing credential due to account state or incident | Only permits a restricted flow until completed; does not treat an unauthenticated request as sufficient |
| Hash upgrade | System changes algorithm or protection parameters | Recomputes record after having a valid password; user's password may not change |
| Admin-assisted recovery | Authorized staff assists user | Separate admin flow, separate permissions, separate proof, and audit trail |

Do not turn password change into password reset by skipping the `currentPassword` field when the user leaves it blank. When the current password is no longer available, the UI must transition to a properly designed recovery process.

OWASP describes recovery tokens or codes as time-limited, single-use proof, and requires validating them before modifying the account. This is why the forgot-password flow must have a separate contract from the signed-in password-change flow. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Someone might sign in using a passkey or via SSO without ever having a local password. In that case, it must be determined whether this is changing a password where the credential is managed or enrolling a new authentication method. Do not create an exception skipping checks merely because the account has no password hash.

## 2. An Active Sign-In Session Is Not Enough for Every Change

Suppose An signs in on a shared machine and forgets to sign out. The next person may hold An's valid session without knowing the password. If the endpoint only checks the login cookie, that person can change the password and take control of the account away from An.

A local password-change flow must distinguish:

- **Session continuity:** the request belongs to a session recognized by the system.
- **Re-authentication proof:** the acting person supplies proof appropriate for the sensitive action.
- **Permission on the target account:** that person is allowed to replace this exact account's credential.

OWASP states two basic conditions for a password-change feature: the user has an active session and the current password is verified. The document also places password change in the group of operations requiring re-authentication. [OWASP Authentication Cheat Sheet — Change Password Feature](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#change-password-feature)

For MFA-enabled or privileged accounts, policy may require a recent additional authentication step. Having completed MFA many hours ago does not by itself prove the person currently holding the session is still the account owner.

If using a re-authentication step separate from the password-change request, the server must manage that proof. Design example:

```text
reauthenticationGrant = {
    subjectId,
    sessionId,
    purpose: PASSWORD_CHANGE,
    authenticationEpoch,
    expiresAt,
    consumed: false
}
```

These fields are an illustrative model, not a standard protocol format. The server verifies subject, session, purpose, expiration, and usage status. A `mfaPassed: true` or `recentlyAuthenticated: true` value submitted by the browser does not substitute for server-verified proof.

Re-authentication lifetime is a policy choice based on account type and risk. There is no single number of minutes suited to every system. If proof expires before the change transaction commits, the system must require re-authentication rather than silently accepting it.

## 3. Target Account Must Come from a Trusted Context

A self-service endpoint may use the path:

```text
POST /api/me/password/change
```

The server derives the target account from the verified principal. Never derive the target account merely from a `userId` field in the request body.

Risk example:

```text
Authenticated principal: account-A
Client-sent body:        targetAccountId = account-B

If the service updates B simply because the body says B,
credential ownership has been bypassed.
```

In multi-tenant applications, tenant context must also be verified. Do not treat an arbitrary `tenantId` from the browser as proof that the user may act on that tenant. If one identity belongs to multiple organizations, determine whether credentials belong to the shared identity or to each organization's account before building the endpoint.

For administrators assisting others, there should be a dedicated admin flow. Permission to view profiles or edit contact details does not implicitly include permission to reset passwords. Support flows must record the actor, affected user, reason, and applied verification mechanism.

This is where the principle of least privilege enters the design: services and staff only have credential permissions needed for their assigned function, rather than using a blanket admin permission for all account changes.

## 4. Validating the New Password Before Updating

The new password must go through the same policy applied when creating an account. Checks may include input limits, supported length, and lists of common or breached passwords. Policy must be enforced server-side; UI checks only provide early feedback.

NIST SP 800-63B-4 requires checking new passwords against a blocklist and does not require arbitrary scheduled periodic password changes; when evidence of credential compromise exists, a change must be forced. The document also does not require rigid combinations of character types as password composition rules. These requirements must be understood within NIST's scope of applicability. [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

When building the input experience:

- Allow password managers to fill the current password and generate the new password.
- Clearly distinguish the current-password field from the new-password field.
- If a confirmation field exists, check that the two new values match to reduce typing errors.
- Do not automatically truncate, alter case, or strip whitespace under an uncoordinated rule.
- If Unicode normalization is supported, use the same rule across password creation, change, and verification.

The confirmation field is not a second authentication factor: two identical inputs only show the user typed the same value twice.

If policy prohibits setting a new password identical to the current password, verify the new password against the **current hash record**. Never hash fresh and compare two hash strings, as random salts allow the same password to produce many different encoded strings.

Password history, if genuinely required, must be bounded and protected like credential data. Never store old passwords in plaintext or decryptable form just to check reuse. Also do not impose retaining numerous old verifiers if the product has no corresponding need or policy.

## 5. HTTP Request Design and Browser Protection

The example below illustrates a request using cookie sessions. All values in curly braces are placeholders:

```http
POST /api/me/password/change HTTP/1.1
Host: identity.example.test
Content-Type: application/json
Cookie: session={session-cookie}
X-CSRF-Token: {csrf-token}

{
  "currentPassword": "{current-password}",
  "newPassword": "{new-password}",
  "confirmNewPassword": "{new-password}"
}
```

Related requests and pages must be transmitted over HTTPS. Never place passwords in query strings: URLs can appear in history, access logs, or observability tools.

With cookie-based authentication, browsers can automatically attach cookies to requests. Therefore, password-change endpoints need CSRF protection appropriate to the framework and deployment model. Merely switching the HTTP method to `POST` does not complete CSRF protection; the server must validate the chosen mechanism. `SameSite` helps, yet its protection scope must be evaluated against domain structure and usage flows. [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

If the application uses bearer tokens attached by JavaScript via `Authorization`, the CSRF model differs from auto-sent cookies. However, using JSON or CORS is not proof that every access path is safe. Cookies, secondary endpoints, and accepted content types must all be inventoried.

A success response may contain only status and next-step guidance, such as requiring re-login. Never return the new password, old password, or verifier to the client. Responses containing sensitive account information should have appropriate cache policies, such as `Cache-Control: no-store`.

## 6. A Complete Processing Flow

An illustrative design chooses the policy of **terminating old sessions and requiring re-login after a password change**. Other products may retain the current session after re-authentication, yet must explicitly design how that is done.

```mermaid
sequenceDiagram
    participant U as User
    participant A as IAM API
    participant P as Verifier and Policy Engine
    participant D as Data Store
    participant W as Event Worker
    U->>A: Submit current password and new password
    A->>P: Check session, scope, and re-authentication
    P-->>A: Valid proof
    A->>D: Read credential and version
    D-->>A: Current record
    A->>P: Verify old password and validate new password
    P-->>A: New password record
    A->>D: Conditional update transaction and write event
    D-->>A: Commit succeeded
    A-->>U: Password changed; re-login required
    D->>W: Event durably persisted
    W->>W: Retryable notifications and sync tasks
```

Key steps of the flow:

1. Verify session, target account, and request protections.
2. Apply rate limiting so the endpoint does not become an unlimited place to guess current passwords.
3. Read the credential record and version needed for concurrency control.
4. Verify the current password using the password-storage library.
5. Check MFA or additional re-authentication proof when required by policy.
6. Validate the new password and create a new record with a new salt.
7. Inside the transaction, re-check mutable conditions and perform a conditional update.
8. Commit invalidation state for old sessions per design and record outbound events.
9. Report change success only after commit.

Some check ordering may be adjusted to balance UX and cost, yet conditions at update time must never be dropped. For example, an account locked after the request began must still be blocked per policy when the transaction prepares to replace the credential.

## 7. Verifying the Right Password and Creating a New Hash in Java

In Spring Security, `PasswordEncoder` has two operations matching the problem: `matches` verifies a password against a one-way encoded record and `encode` creates a new record. Algorithm, parameters, and ability to verify legacy formats depend on encoder configuration. [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html)

The Java snippet below only demonstrates API usage, not a complete endpoint or transaction:

```java
boolean currentPasswordMatches = passwordEncoder.matches(
    currentPassword,
    storedPasswordRecord
);

boolean newPasswordMatchesCurrent = passwordEncoder.matches(
    newPassword,
    storedPasswordRecord
);

String replacementPasswordRecord = passwordEncoder.encode(newPassword);
```

In a real flow, proceed to creating a replacement record only when the current password has matched, additional proofs are valid, and the new password is accepted by policy. Checking `newPasswordMatchesCurrent` is only needed if policy has a corresponding rule.

Do not do the following:

```text
encode(currentPassword) == storedPasswordRecord
```

An encoder with a random salt can produce a different string for the same password on each `encode` call. The verification library must read the stored record's salt and parameters to check accurately.

The application must also limit input data lifetimes. In Java, a `String` cannot normally be wiped in place; do not create extra copies or keep passwords in long-lived objects. Switching to `char[]` does not automatically eliminate copies already made by the framework. Memory handling does not replace disabling body logging and masking sensitive data across all observability layers.

## 8. Transactions and Two Concurrent Password-Change Requests

Suppose the same old password is used in two nearly simultaneous requests:

```text
T1: Request A reads record version 10.
T2: Request B also reads record version 10.
T3: A verifies old password and prepares new password A.
T4: B verifies old password and prepares new password B.
T5: A updates successfully.
T6: B overwrites A if the UPDATE statement does not check version.
```

The user might see A report success while password A immediately stops working because B wrote afterwards. Worse, a request started from an old state could overwrite a change intended to recover control of the account.

One way to handle this is a conditional update by version:

```sql
UPDATE account_credential
SET password_record = :replacement_record,
    row_version = row_version + 1,
    auth_epoch = auth_epoch + 1,
    password_changed_at = :changed_at
WHERE account_id = :trusted_account_id
  AND row_version = :expected_row_version;
```

The SQL example only illustrates a data model. The affected row count must be checked:

- Exactly one row: the conditional update succeeded.
- Zero rows: the record no longer matches the verified state; do not report change success.
- Any unexpected count: treat as an integrity error or query design bug.

Do not retry by reading the new version and writing the new password while skipping re-verification. Doing so turns concurrency control into a mere formality.

Two versions should be distinguished in the illustrative model:

| Field | Meaning |
|---|---|
| `row_version` | Detects any competing update on the record |
| `auth_epoch` | Marks the authentication-state generation to invalidate old proofs or sessions when needed |

Upgrading the hash for the same password can increment `row_version` without necessarily incrementing `auth_epoch`. A genuine password change in the example policy increments both. These two fields are application design choices, not mandatory standard claims in JWT or OIDC.

If there is a single-use re-authentication proof, checking and consuming it must coordinate with the change transaction. Proof meant for account A cannot be used for B; proof belonging to an old authentication generation also is not implicitly accepted after another credential change.

## 9. How Does Password Change Affect Sessions and Tokens?

Passwords are used to establish a session or obtain tokens, yet issued access proofs typically have their own state and lifetimes. Changing `password_record` does not automatically modify issued tokens.

| Proof Type | What Needs Designing After Password Change |
|---|---|
| Server-stored session | Delete, mark revoked, or check the session's authentication generation |
| Refresh token | Revoke tokens or token families within policy scope |
| Self-contained access token | May still be accepted until expiration if the verifier does not know revocation state |
| Remember-me cookie | Invalidate the related record or secret per design |
| Unused password-reset token | Check whether it remains permitted after credential change |
| Re-authentication code/proof | Do not let old proof keep permitting sensitive changes out of scope |

RFC 7009 defines OAuth token revocation and explains how token implementation affects revocability. Self-contained tokens verified purely locally need additional mechanisms if recipients must know about revocation before token expiry. Never assume password change automatically invokes or replaces those mechanisms. [RFC 7009, sections 2 and 3](https://www.rfc-editor.org/rfc/rfc7009.html#section-3)

With the `auth_epoch` model, the service can store the generation at session issuance and compare it against the current generation when accepting requests. Incrementing a number in the database only achieves revocation if the checking component actually uses it. If an API only verifies JWT signatures and `exp`, adding this number to the database does not automatically alter the API's decision.

If generation data is cached or revocation events propagate asynchronously, the window during which stale state remains accepted must be accounted for. Latency acceptable for the risk and handling when the state-checking component is unreachable must be defined.

A product may let users choose to terminate other sessions during routine password changes. For suspected account compromise, recovery mechanisms must examine sessions, MFA, recovery addresses, and altered methods; changing a single password alone may not suffice to regain control.

## 10. Notifications, Auditing, and Post-Commit Errors

After a successful change, the system should send a notification via an established channel so the account owner can detect unintended actions. The notification can include timestamp, how to get support, and steps to take if the user did not perform it. Never send passwords in notifications.

An audit event may carry data:

```text
eventType: PASSWORD_CHANGED
actorId: acting subject
subjectId: affected account
occurredAt: commit timestamp
requestId: technical correlation ID
changeChannel: SELF_SERVICE
result: SUCCESS
```

Never include old passwords, new passwords, full hashes, cookies, or authentication tokens in events. If IP addresses or device info are recorded, store only within necessary bounds and manage access rights appropriately.

Sending email and updating the database are not a simple atomic operation. For example, the password changed yet the email service is failing. Never claim the password is still the old one merely because the email failed to send.

A design may write events to an **outbox** in the same transaction as the credential update. A worker reads events after commit and retries notification delivery. This approach must handle duplicate delivery via event IDs; never store passwords in the outbox for retry purposes.

Pseudocode for data writing:

```text
replacement = encode(newPassword) after all initial checks pass

begin transaction
    re-verify account state and valid proof
    update credential with expectedRowVersion
    if not exactly one record updated: rollback and return conflict
    consume single-use proof if present
    write revocation/auth-generation change state per design
    write PASSWORD_CHANGED event to outbox
commit

return password-changed result
event worker performs external tasks and retries as needed
```

Outbox records intent to perform external tasks; it does not guarantee every other system has revoked sessions immediately at commit time. If the product promises instant revocation, session-acceptance mechanisms must fulfill that promise even when the event worker is slow or down.

## 11. Attempt Limits and Error Responses

Password-change endpoints can be abused to guess the current password from a hijacked session. Hashing cost also causes continuous requests to consume resources.

Limits by account, session, and request source must coordinate with anti-abuse systems. A threshold locking the entire account easily gets exploited to cause lockouts for others; response behavior must balance defense and access recovery.

| Outcome | Business Handling |
|---|---|
| Invalid session | Require re-authentication via supported flow |
| Additional proof missing or expired | Do not update credential; request missing step |
| Current password mismatch | Make no data change; record bounded failure |
| New password rejected by policy | State actionable reason without echoing password |
| Record changed concurrently | Do not overwrite; require restarting from current state |
| Database rollback | Do not report change success |
| Post-commit notification error | Keep true change outcome; handle side-task retries |

A self-service endpoint does not need to accept an arbitrary account's email to probe whether that account exists. Error messages should also not return stack traces, hash records, or internal details.

If the client loses connection after commit, they may not know whether the operation succeeded. The system needs to guide checking or signing in again; do not automatically replay the operation with the old password and treat every failure as a sign the first attempt failed.

## 12. SSO, Privileged Accounts, and Workload Identities

### Applications Using SSO

When an IdP is where passwords are managed, an application receiving OIDC results should not change an unrelated local hash and report that the SSO password was changed. Direct users to the IdP's account-management feature or use an IdP-supported API with appropriate permissions.

Application sessions and IdP sessions are distinct states. Changing a password at the IdP may not automatically end every session of every application without corresponding policies and sync mechanisms. Actual behavior of the identity federation system must be tested.

### Privileged Accounts

For administrative accounts, designs may require stronger authentication, stricter notifications, and clearer traceability. Support personnel do not need to know the user's new password to complete a properly designed recovery process.

After an incident, never delete MFA or lower verification checks just to get a password-change operation to run. Changing MFA methods is a separate sensitive action requiring corresponding proof and permissions.

### Workload Identities

Workloads using keys, certificates, or short-lived tokens need machine credential provisioning and rotation flows. Do not copy human password-change UI patterns to all service accounts. Secret type, managing owner, and dependent components must be identified before making changes.

## 13. Scenarios to Verify in the Design

The following scenarios help learners track full outcomes rather than looking only at an HTTP success response:

1. Valid user changes password: old password fails sign-in, new password succeeds sign-in.
2. Holder of a session who does not know the current password: cannot complete the normal local password-change flow.
3. Client modifies target identifier in body: cannot change another account's credential.
4. Missing CSRF proof in a cookie model requiring CSRF: data does not change.
5. New password fails policy: old verifier and session state continue following the designed failure outcome.
6. Two requests read the same version: no silent overwriting update occurs.
7. External notification fails after commit: new password remains the true state and the event is still retried.
8. Old token sent to another API: behavior matches published revocation policy and propagation delay.
9. SSO user without a local password: system directs to the right place managing credentials.
10. Logs, traces, and audit events: have sufficient data to correlate the operation yet contain no login secrets.

A complete password-change feature must preserve these relationships: the right subject is permitted to change the right credential, changes commit consistently, old proofs are handled per policy, and users can observe the outcome. Simply updating a hash column does not capture all of these.
