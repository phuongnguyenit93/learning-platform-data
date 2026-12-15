# Temporary password — Temporary Passwords in IAM

## 1. What Is a Temporary Password?

A **temporary password** is a password issued to support a transitional step in the account lifecycle, typically the first sign-in or a controlled recovery workflow. The recipient uses it to establish their own credential under conditions enforced by the system.

For example, operations creates an account for a new employee on an internal admin portal. At this point, the employee does not yet have a password of their own choosing. The system can issue a temporary password, require the employee to change to a new password, and complete remaining steps such as MFA enrollment before accessing business features.

The word "temporary" does not by itself create security properties. A password labeled temporary that can sign in for months, be reused repeatedly, and obtain full access tokens remains a high-value account-takeover path. Lifetime, usage count, granted permissions, and completion conditions must all be specified explicitly.

In an IAM platform, temporary passwords sit at the intersection of account provisioning, authentication, recovery, session management, and auditing. They do not automatically grant administrative rights. Business permissions must still be controlled via RBAC, ABAC, and the principle of least privilege.

After this lesson, learners will be able to:

- Distinguish temporary passwords from OTPs, password-reset tokens, and default passwords.
- Describe the lifecycle from issuance to password change, expiration, or revocation.
- Design bounded sessions for users to complete credential setup.
- Handle re-issuance, concurrent use, and mid-flow failures.
- Identify responsibilities of administrators, IdPs, and business applications.

## 2. Distinguishing Time-Limited Secret Types

| Mechanism | Primary Purpose | What Must Be Checked |
| --- | --- | --- |
| Temporary password | Support starting an authentication or password-setup flow | Whether it genuinely expires, forces change, and restricts permissions |
| OTP | Prove an authentication factor with a one-time code | Code generation source, validity window, and replay prevention |
| Password reset token | Authorize performing a specific recovery action | Account binding, purpose, lifetime, and usage count |
| Activation invite | Start onboarding from an issued invitation | Recipient, activation scope, and required additional proof |
| Default password | Initial value of a device or product | Whether it is shared, guessable, or left unchanged after deployment |
| Short-lived account password | Credential of an account existing only for a set duration | Account lifetime and account permissions, beyond credential lifetime |

A time-limited six-digit string does not automatically become a suitable password for a password sign-in flow. If the design is a recovery code or OTP, apply the corresponding model and controls rather than merely renaming a data field.

Likewise, requiring "change on next sign-in" does not mean "the secret can only be used once." A product might allow repeating temporary-password sign-in until the password change completes. If true single use is required, anti-replay state or an equivalent mechanism is needed.

### Connection to Guidance and Real Products

NIST allows passwords chosen by users or randomly issued by providers. A password used as the sole authentication factor still falls under the corresponding length requirements; calling it "temporary" creates no exception. See [NIST SP 800-63B-4 — Passwords](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#passwords).

In Keycloak, the temporary password option requires the user to change their password on the next sign-in. This is an example of an IdP required action. Do not infer from this option that every product has the same lifetime or single-consumption mechanism. See [Keycloak — Resetting a user's password](https://www.keycloak.org/docs/latest/server_admin/index.html#_resetting_a_users_password).

## 3. Identifying the Right Issuance Scenario

### 3.1. New Account Onboarding

For a new employee, the system needs to know who is authorized to create the account, which tenant the account belongs to, how the recipient was verified, and when the account is activated. The temporary credential is only part of that process.

For example, an administrator creates an account without assigning production-operations permissions yet. The employee changes their password, enrolls MFA, and completes access approvals. Only when all applicable conditions are met does the system allow a business session with the approved permissions.

If the organization supports password-setup invitations, users can choose their own secret directly during the activation flow. Then the account provisioner never needs to know an initial login password. This is an architectural option worth weighing when designing onboarding.

### 3.2. Existing Account Recovery

Recovery carries different risks than onboarding: the account may already have active sessions, MFA methods, and registered recovery details. Issuing a new temporary password does not by itself prove the recipient is the account owner.

A public endpoint accepting an email must not immediately replace the current password with a temporary password. Attackers could send continuous requests to lock legitimate users out. The process must verify recovery proof or authority before altering credentials.

OWASP recommends securely generated, expiring, single-use recovery tokens or codes; post-reset notifications must not contain passwords. See [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### 3.3. Privileged Accounts and Workload Identities

Re-issuing credentials for administrators can lead to data modifications, privilege grants, and sensitive system access. Issuance authority must be restricted by role, tenant, account group, and applicable approval workflows. Do not assume every support agent may set passwords for every administrator.

For workloads, client secrets, API keys, or machine identities, do not mechanically apply a "sign in and change password in UI" flow. Use machine-appropriate credential issuance and rotation mechanisms, preferring short-lived credentials or platform-managed identities when requirements are met.

## 4. Attributes That Must Be Defined Explicitly

A temporary password design must answer these specific questions:

| Attribute | Question to Answer |
| --- | --- |
| Identity binding | Which exact account and tenant is this secret valid for? |
| Purpose | Is it for onboarding, recovery, or another action? |
| Lifetime | From when is expiration calculated and which server enforces it? |
| Usage count | Is it consumed upon successful verification or after changing the password? |
| Post-verification permissions | Only allowed to change the password, or already able to call business APIs? |
| Re-issuance | Are the old secret and old setup sessions revoked? |
| MFA | Which factor is needed before changing credentials or accessing business features? |
| Completion | When are the force-change flag and temporary state cleared? |
| Interruption | If the browser closes or network fails mid-flow, how does recovery proceed? |
| Auditing | Who issued it, for whom, for what reason, and when was it used? |

Disabled accounts must still be rejected even if the temporary password has not expired. Never create an onboarding path that can bypass IAM access-revocation decisions.

## 5. Generating and Protecting Temporary Passwords

### 5.1. Random Generation for Each Issuance

A proper design generates a unique value per issuance, not derived from username, date of birth, employee ID, or date-based formulas. A shared password for an entire onboarding cohort expands blast radius if even one person discloses that value.

The Java example below generates 24 random bytes and encodes them with unpadded URL-safe Base64. The output has 32 ASCII characters from 192 bits of random input. This number describes generation in the example, not a universal length requirement for all IAM products.

```java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

public final class TemporaryPasswordGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private TemporaryPasswordGenerator() {
    }

    public static String generate() {
        byte[] randomBytes = new byte[24];
        try {
            RANDOM.nextBytes(randomBytes);
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(randomBytes);
        } finally {
            Arrays.fill(randomBytes, (byte) 0);
        }
    }
}
```

`SecureRandom` is Java's cryptographically strong random number API. Never replace it with `Random`, timestamps, or a fixed seed to make outputs reproducible. See [Java — SecureRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html).

Clearing the byte array in the example only reduces the lifetime of one copy. The created `String` remains an immutable object; never claim the entire secret has been wiped from memory. Avoid retaining it long, copying it unnecessarily, or logging the output.

The generated value must still pass the system's credential acceptance conditions. If mandatory blocklist screening exists, the generation process must integrate that step with explicit error handling. Do not add an exemption merely because the probability of matching a known value is very low.

### 5.2. Storing the Verifier and Metadata Separately

When used as a password, the temporary secret must be protected with an appropriate password storage mechanism, with salt and hash parameters managed by a trusted library. Never store plaintext or use plain SHA-256 as a substitute for password hashing. See [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

Metadata for lifecycle control may include:

```text
temporary_credential_id
account_id
tenant_id
purpose
password_verifier
state
issued_at
expires_at
redeemed_at
generation
row_version
issued_by
reason_code
```

This is an illustrative model. `password_verifier` is the result used for verifying the password, not a viewable password. `generation` distinguishes issuance batches, while `row_version` supports concurrency control.

### 5.3. Delivering the Secret

Choose a delivery channel commensurate with the assurance level and ability to verify the recipient. An admin page displaying the secret must enforce access controls, transmit over TLS, and prevent caching of sensitive content. Secret data must never appear in audit events, support tickets, URL parameters, or request logs.

If only the verifier is stored, the system cannot display the raw password again later. When the user does not receive or loses the secret, the standard procedure is issuing a new value and revoking the old one. Never solve this by adding a plaintext column so support staff can "look it up again."

Sending two pieces of information through the same mailbox does not automatically constitute MFA. Control over the receiving channel and identification evidence must be evaluated against the actual flow.

## 6. Illustrative Lifecycle with Single Consumption

This section designs a specific flow to clarify decisions. It does not describe the default behavior of every IdP.

### 6.1. States of a Temporary Credential

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Issue temporary credential
    ISSUED --> REDEEMED: Verified and consumed successfully
    ISSUED --> EXPIRED: Past expiration
    ISSUED --> REVOKED: Revoked or re-issued
    REDEEMED --> FINALIZED: New password saved successfully
    REDEEMED --> REVOKED: Setup session expired or re-issued
    FINALIZED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

Here, `REDEEMED` means the temporary password can no longer be used to open another setup session. The user proceeds using a separate setup session. `FINALIZED` only ends the temporary credential's lifecycle; the account may still require MFA or approval steps before business use.

If the setup session is lost, the user must go through an appropriate re-issuance process. Do not automatically revert state to `ISSUED` to reuse the same secret.

### 6.2. Lifetime Example

Suppose the illustrative flow chooses:

- Temporary credential expires 30 minutes after issuance.
- Setup session has a maximum lifetime of 10 minutes, and never exceeds the issuance batch's expiration timestamp.
- Only one active issuance batch per account and purpose.

These milestones are design choices for the example. Real systems must balance secret delivery time, risk, and user support capability.

Expiration timestamps are computed and checked on the server. Browser timers only aid UX. Never rely on a cleanup job running on schedule to expire secrets: on every use, the backend must verify expiration.

### 6.3. Consumption and Session Creation Must Coordinate Atomically

After hash verification, two concurrent requests may both think the credential is still usable. Therefore, the state transition must use locks or an equivalent conditional update.

SQL example illustrating the conditional update:

```sql
UPDATE temporary_credentials
SET state = 'REDEEMED',
    redeemed_at = CURRENT_TIMESTAMP,
    row_version = row_version + 1
WHERE id = :credential_id
  AND account_id = :account_id
  AND tenant_id = :tenant_id
  AND purpose = :expected_purpose
  AND generation = :observed_generation
  AND row_version = :observed_row_version
  AND state = 'ISSUED'
  AND expires_at > CURRENT_TIMESTAMP;
```

Only the request updating exactly one row may proceed. Saving the setup session and transitioning state must happen in the same transaction or have a coordination mechanism guaranteeing equivalent properties. If saving the session fails, do not leave the credential consumed while the system reports session creation succeeded.

The SQL above is one part of the flow and does not replace checking whether the account is active, current credential generation, operation permissions, and required authentication factors. When concurrent re-issuance occurs, the final decision must verify current state rather than trusting only a snapshot read before hashing.

Hashing can run prior to the transaction to avoid holding locks long; afterward, the transaction must re-verify versions and mutable conditions. All requests still require rate limiting and protection against guessing.

## 7. Setup Sessions Have Only Required Permissions

A severe mistake is issuing a full business session and merely redirecting the UI to a "change password" page. A user or attacker can call APIs directly, bypassing that UI.

After verifying the temporary credential, the illustrative design issues a **setup session** with a dedicated purpose. It permits only setting a new password and clearly defined preparation steps. The backend rejects this session at business APIs, admin APIs, and standard token-issuance endpoints.

| Session Attribute | Value or Handling in Example |
| --- | --- |
| Subject | Account and tenant of the verified credential |
| Purpose | `INITIAL_PASSWORD_SETUP` |
| Scope | `password:initialize` |
| Lifetime | Short, verified on server |
| Issuance binding | Bound to current `generation` |
| Business permissions | Not granted by setup session |
| Revocability | Server-side state check and invalidation on re-issuance |

Purpose and scope names here are illustrative conventions, not standard OAuth scopes. If using signed tokens, a valid signature is still insufficient: recipients must verify token type, audience, purpose, and applicable revocation conditions. Never use a setup JWT as an application access token.

If transmitting the session via cookie, design cookie protection attributes and CSRF protection for credential-changing actions. If transmitting via bearer token, avoid placing it in URLs and protect client-side storage. The setup-session token is also a secret carrying authority to change credentials.

### MFA and Assurance Level

A temporary password known to support staff does not by itself prove account ownership. When recovering an account that already has MFA, specify when registered methods or accepted recovery proof must be used.

For new accounts without MFA yet, MFA enrollment is an onboarding step requiring protection. If an attacker hijacks the initial secret delivery channel and registers their own authenticator, the system reporting "MFA enabled" does not fix the initial identity-binding failure.

## 8. Completing the Password Change

The completion flow in the illustrative design includes:

1. Verify the setup session is valid and matches account, tenant, purpose, and generation.
2. Check that the account is still permitted to continue and mandatory proofs are met.
3. Validate the new password against the current credential acceptance policy, including blocklists if applicable.
4. Reject reusing the temporary password itself as the long-term password in this flow.
5. Create the new password's verifier using an appropriate library.
6. Store the new credential, finalize the temporary state, and consume the setup session atomically.
7. Handle old sessions according to onboarding or recovery purpose, notify of the result, and require normal sign-in.

In the example, the temporary verifier can be retained in a non-authenticable state until completion so the system can check whether the new candidate matches the issued secret. It is purged per retention procedures once no longer needed. There is no need to retain plaintext to check this case.

If the new password fails policy, a valid setup session can let the user re-enter within the allowed lifetime. Do not reactivate the temporary password and do not issue a business session while waiting.

When two requests complete concurrently using the same setup session, only one update is accepted. Updating the hash, clearing the force-change state, and consuming setup authority must be consistent; avoid situations where one request writes a hash and another overwrites it afterward.

### Impact on Existing Sessions and Tokens

Changing a password does not automatically invalidate all session cookies, refresh tokens, or access tokens. When recovering after suspected compromise, existing sessions must be handled per the system's revocation design while reviewing MFA methods and recovery details.

If the account signs in via SSO, the application must understand how revocation at the IdP affects application sessions. A local application session may persist without a mechanism propagating revocation decisions.

## 9. Re-issuance, Revocation, and Mid-Flow Failures

### 9.1. Re-issuance Creates a New Generation

Suppose a user requests re-issuance because they lost the temporary password. The system verifies authority, generates a new secret, transitions the old batch to an invalid state, and increments the generation.

In the illustrative design, setup sessions belonging to the old generation are also revoked. If only the old temporary password is invalidated, someone who already exchanged it for a setup session could still proceed to change the password.

Re-issuance requests must be rate-limited to prevent abuse and flooding the delivery channel. For public requests, responses should not reveal whether an account exists. System state changes only upon proper proof and authority.

### 9.2. Order of Delivering the Secret and Saving State

Successfully saving a verifier does not guarantee the recipient received the secret. Successful dispatch at an intermediary service also does not guarantee the right person received it. These two outcomes must be distinguished operationally.

If delivery fails after issuance, it may be necessary to revoke that batch and issue a new one through an authorized process. Never log secrets so support staff can resend them manually.

A delivery infrastructure with retry mechanisms must separately design protection for sensitive payloads: access permissions, encryption, retention periods, and copy handling. Never use retry requirements as an excuse to retain plaintext indefinitely in queues.

### 9.3. Typical Failure Branches

| Event | Behavior to Define |
| --- | --- |
| Temporary password expired | Reject on backend, direct to re-issuance flow |
| Valid password yet account disabled | Reject, do not create setup session |
| Verification succeeded yet network response lost | Do not allow reusing consumed secret; provide continuation or re-issuance per design |
| Setup session expired | Do not allow setting new password with that session |
| Re-issued while old setup session is open | Old session cannot complete under old generation |
| Blocklist unavailable | Execute outage policy, do not pretend check succeeded |
| Transaction saving new password fails | Do not report completion; credential and session states must stay consistent |
| User completed yet client resends request | Do not reuse setup authority to overwrite credential |

## 10. Auditing and Operational Observability

Audit events can record issuance, revocation, expiration, usage, and completion. An illustrative structure:

```text
event_type: TEMPORARY_CREDENTIAL_ISSUED
actor_id: internal-support-identity
subject_id: target-account-id
tenant_id: target-tenant-id
credential_reference: opaque-reference
purpose: INITIAL_PASSWORD_SETUP
generation: 4
reason_code: APPROVED_ONBOARDING
result: SUCCESS
```

Never include temporary passwords, hash verifiers, session tokens, or secret delivery contents in events. Actor and subject identifiers are data requiring appropriate read permissions and retention periods. Credential references serve only correlation and must never themselves become authentication proof.

Useful operational metrics include issuance counts, expired-unused rates, re-issuance counts, delivery failures, completion failures, and time from issuance to setting a new password. Avoid putting account IDs or tokens into unbounded-cardinality metric labels.

For example, a sharp rise in expiration rate may indicate slow delivery channels or unclear onboarding instructions. Do not automatically extend lifetimes for all credentials without identifying the root cause and risk impact.

## 11. Scenarios to Verify During Implementation

The table below gives design and integration-testing criteria for the illustrative flow, not an execution report of an application:

| Scenario | Condition to Verify |
| --- | --- |
| Unused and unexpired credential | Can enter the right setup flow after required verification steps |
| Same secret yet different account or tenant | Cannot authenticate cross-account/tenant |
| Past expiration timestamp | Backend rejects even if browser still shows remaining time |
| Two concurrent consumption requests | Only one request creates a setup session |
| Reusing consumed credential | Cannot open a new session |
| Setup session calls business API | Rejected on backend |
| Client alters must-change flag or skips change page | Cannot bypass server conditions |
| Re-issued while old session is alive | Credentials and sessions of old generation are no longer usable |
| New password matches temporary secret | Rejected per policy of the illustrative flow |
| New password fails policy | New credential not saved; allows correction within unexpired session |
| Account disabled mid-process | Does not complete based on stale state |
| Saving credential or session fails | No partial success state causing loss of control |
| Recovering account with old sessions | Revocation policy truly takes effect across related components |
| Request logs and APM enabled | Secrets do not appear in collected data |

Race-condition cases must inspect final persisted data and granted permissions, not just HTTP status codes. A UI displaying "must change password" does not prove the API enforced that condition.

## 12. Design Exercise

An operations portal has new employee accounts and MFA-enabled administrator accounts. Support staff can initiate employee onboarding and receive administrator recovery requests. The system currently uses temporary passwords with a force-change flag, yet still issues business access tokens immediately after verifying the temporary password.

Redesign both flows, clarifying:

1. Which permissions authorize support staff to issue credentials in each case?
2. What evidence binds the recipient to the account?
3. Where are lifetimes and usage counts enforced?
4. Which sessions are restricted to password setup and which can access business features?
5. How does re-issuance affect old credentials and sessions?
6. During admin recovery, how must MFA and issued sessions be handled?
7. Which audit events prove the flow completed without storing secrets?

A satisfactory design must demonstrate that temporary secrets open only the permitted transitional step. Business access occurs only after completing the corresponding authentication, account-lifecycle, and authorization conditions.
