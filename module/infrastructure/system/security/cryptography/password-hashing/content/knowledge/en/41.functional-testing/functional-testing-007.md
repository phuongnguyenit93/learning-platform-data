# Testing Password Change: Functional and Security Testing for Password Change Flows

## 1. Goal of the Password Change Feature

**Password change** is an authenticated workflow allowing users to replace their current password with a new secret. The system must verify the requester is authorized to update the credential, validate the new password against policy, generate a password verifier using an approved KDF, and update authentication state consistently.

Within the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this feature connects directly to:

- **Argon2id, bcrypt, scrypt, or PBKDF2** for creating and verifying password verifiers.
- **Unique random salts** for every new verifier.
- **Work factors** benchmarked and persisted in the hash format.
- Unicode normalization/encoding and library input limits.
- Peppers (if used) managed outside the database.
- Upgrading legacy verifiers and revoking sessions/tokens after changing the password.

A password-change endpoint can return HTTP 200 yet still be insecure if it stores plaintext, skips verifying the current password, overwrites a just-completed reset, or leaves old sessions active contrary to policy. Therefore, testing must confirm **observable behavior and final security state**, not just a success response.

> **Principle:** Only change a credential after verifying authorization; only store a new verifier generated under the active policy; keep state consistent on failures; and enforce session revocation according to published policy.

## 2. Scope and Boundaries of the Test Suite

A password-change test suite should cover the entire path:

~~~mermaid
flowchart TD
    A["Authenticated request"] --> B["CSRF / session / rate-limit checks"]
    B --> C["Resolve account from trusted identity"]
    C --> D["Load credential and auth version"]
    D --> E["Verify current password or step-up"]
    E --> F{"Current proof valid?"}
    F -->|"No"| X["Reject; credential unchanged"]
    F -->|"Yes"| G["Validate new password policy"]
    G --> H{"New password allowed?"}
    H -->|"No"| Y["Reject; credential unchanged"]
    H -->|"Yes"| I["Hash with current KDF policy + fresh salt"]
    I --> J["CAS/transaction credential update"]
    J --> K{"Commit successful?"}
    K -->|"No"| Z["Resolve conflict; no stale overwrite"]
    K -->|"Yes"| L["Revoke/rotate sessions as policy requires"]
    L --> M["Audit event + notification"]
    M --> N["Return success"]
~~~

### In Scope

- API/UI password change for logged-in accounts.
- Verification of current password, re-authentication, or step-up.
- New password checks and breached-password policies.
- Generating, storing, and verifying password verifiers.
- Race conditions across password change, reset, and rehash.
- Sessions, refresh tokens, JWTs, and security notifications.
- Rate limits, CSRF, replay, error handling, and auditing.
- Interoperability with still-supported legacy verifiers.

Unauthenticated password resets, account registration, and MFA enrollment are separate workflows. Still, test their interactions with password change because resets/changes can run concurrently and mutate the same credential.

## 3. Distinguishing Unit, Integration, API, and End-to-End Tests

| Test Type | Component | Examples |
| --- | --- | --- |
| **Unit test** | Validation functions, policies, password encoder adapters | New password passes/fails policy; `needs_rehash` |
| **Integration test** | Real KDF, repositories, transactions, session stores | New hash verifies; CAS prevents overwrites |
| **API/contract test** | HTTP endpoints, auth middleware, schemas | Missing current password, bad CSRF, generic errors |
| **End-to-end test** | Browser and required services | User changes password then logs back in with new password |
| **Security regression test** | Abuse and race conditions | IDOR, replay, brute force, stale sessions |
| **Operational test** | Timeouts, retries, dependency outages | Indeterminate DB commit, session revocation backlog |

Never mock the KDF in every test. Unit tests may mock adapters to check control flow, but integration tests with **real password-hashing libraries** are required to verify format, salt, cost, encoding, and verification behavior.

Conversely, you do not need thousands of production-cost KDF calls inside the unit suite. Use controlled test parameters in integration tests alongside a dedicated suite running near-production configs to catch performance and compatibility drift.

## 4. Defining the API Contract Before Writing Tests

Example endpoint:

~~~http
POST /v1/me/password
Authorization: Bearer <session-access-token>
Content-Type: application/json
X-CSRF-Token: <csrf-token-if-cookie-auth>

{
  "current_password": "old-password-from-test-fixture",
  "new_password": "new-password-from-test-fixture"
}
~~~

This is an example contract; applications need not use the exact path or token scheme. The contract should specify:

- Account is derived from the **verified session/identity**, never trusting client-supplied user IDs.
- Whether current password, MFA, or risk-based step-up is required.
- New password rules, byte limits, and Unicode policy.
- HTTP statuses/error codes for success, validation, re-auth, rate limits, and dependency failures.
- Which sessions are revoked or retained after the change.
- Requirements for notifications, audits, and idempotency.
- Whether responses avoid disclosing account existence, password correctness, or overly granular internal policies.

If an endpoint accepts a user ID in the body, the backend must ignore it or strictly enforce it matches the authenticated principal. Tests changing the user ID to another account must **never alter a victim's password**. This is an IDOR/authorization test, not just input validation.

## 5. Safe Test Datasets

Create synthetic accounts and credentials in an isolated test database:

| Fixture | Purpose |
| --- | --- |
| Active account, current verifier | Happy path |
| Account with legacy bcrypt/PBKDF2 verifier | Compatibility and upgrade testing |
| Locked/disabled/suspended account | State policy checks |
| Account with multiple sessions | Revocation checks |
| Account with MFA enabled | Step-up checks |
| Account without MFA | Fallback policy checks |
| Two distinct accounts | IDOR/cross-account checks |
| Account with active reset in progress | Race with password reset |
| Denylisted test password | Breached/common password checks |

**Never use real employee or customer passwords**, never copy production verifiers into fixtures, and never put test secrets into logs/CI artifacts. Use synthetic secrets strictly in test environments with restricted database access and retention.

Choose test passwords purposefully: long enough, Unicode, special characters, too short, on a simulated denylist, matching current password, more UTF-8 bytes than visible characters, near input bounds, and clearly beyond bounds.

Avoid placing literal passwords in test names, assertion messages, snapshots, or public reports. Use runtime-generated fixtures and test-output redaction where helpful.

## 6. Happy Path: Successful Password Change

**Given:** an authenticated user, an active account, a valid current password, and a policy-compliant new password.

**When:** a valid password-change request is submitted.

**Then:** the system must:

1. Verify the principal and current password/step-up proof.
2. Validate the new password against policy.
3. Generate a new verifier under the writer KDF policy.
4. Use a **fresh random salt** for the new verifier.
5. Persist scheme/version/cost/salt/derived key in a supported format.
6. Increment credential revision and auth version per session policy.
7. Revoke or preserve sessions per design.
8. Emit a secret-free audit event.
9. Return a success response containing no verifier.

### Key Assertions

- The new password verifies against the newly stored verifier.
- The old password no longer verifies against the new verifier.
- The new verifier differs from the old verifier.
- The new salt differs from the old salt in the test fixture.
- The database contains no plaintext password.
- The response contains no password, salt, derived key, or full encoded hash.
- Exactly one audit event is created per committed change.

**Never assert only HTTP 200.** Read authoritative state back from the test database and verify using the password verifier API.

## 7. Wrong or Missing Current Password

| Case | Expected Outcome |
| --- | --- |
| Wrong current password | Rejected, verifier unchanged |
| Missing current password when policy requires it | Validation/re-auth failure |
| Current password is empty string | Rejected |
| Current password has invalid encoding | Safely rejected, no crash |
| Current password exceeds input limit | Rejected before KDF per policy |
| Session no longer valid | Rejected before modifying credential |
| Account disabled/suspended | Disallowed via regular flow |
| Mandatory step-up/MFA incomplete | New password not committed |

When the current password is wrong:

- The password verifier must remain unchanged.
- Verifier revision and auth version do not increment.
- Sessions are not revoked as if the password changed, unless a separate protective policy triggers after repeated failures.
- No "password changed" notification is sent.
- A redacted failure event and rate-limit update are recorded.

### Testing for Zero Side Effects

A solid test snapshots state before the request, sends the invalid request, and compares afterward:

~~~text
before = {
  verifier,
  verifier_revision,
  auth_version,
  credential_state,
  session_ids
}

send_change(current_password="wrong", new_password=valid_new)

after = read_authoritative_state()
assert after.verifier == before.verifier
assert after.verifier_revision == before.verifier_revision
assert after.auth_version == before.auth_version
assert after.credential_state == before.credential_state
~~~

If the system intentionally increments a brute-force counter, assert that counter specifically and confirm it is not conflated with a password change.

## 8. Testing Password Policy on the New Password

Password policy may cover min/max length, denylists, password reuse, Unicode handling, and input limits. Tests should cover **both valid and invalid boundaries**.

| Test Input | Assertion |
| --- | --- |
| Exact minimum threshold | Valid if other conditions pass |
| Below minimum threshold | Rejected |
| Exact maximum threshold | Handled per policy |
| Above maximum threshold | Controlled rejection, no truncation |
| Common/breached password | Rejected if denylist policy requires |
| New password matches current | Rejected if reuse is disallowed |
| Password with leading/trailing whitespace | Not trimmed unless policy specifies |
| Unicode password | Consistent encoding/normalization |
| Password with NUL/control characters | Handled per contract, no silent truncation |
| Password with too many UTF-8 bytes | Rejected per published byte limit |

Do not assume "passwords must include uppercase, numbers, and special characters" is a universal rule for all products. Tests must reflect **the organization's chosen policy**, not an invented test-only policy.

### Never Silently Modify Input Passwords

Never automatically lowercase, trim, truncate, or normalize passwords without versioned rules. If the application applies Unicode normalization, apply it consistently across registration, login, change, and reset; test Unicode-equivalent strings to verify behavior.

## 9. Unicode, Encoding, and Byte Length

A password displaying a certain character count can have a different UTF-8 byte count. For example, an accented letter may be represented as a single precomposed code point or a base letter plus a combining mark.

Tests must verify:

- Inputs traverse the HTTP parser and backend without encoding corruption.
- Normalization rules (if any) are versioned and consistently applied.
- New passwords are hashed from the exact byte sequence defined by policy.
- Logging in with policy-supported representations verifies as expected.
- No byte-based truncation accidentally makes two distinct passwords equivalent.
- Error responses never echo passwords or raw bytes.

### bcrypt and Input Limits

Some bcrypt implementations cap password processing at **72 bytes**; behavior on longer inputs varies by library/version (from rejection to silent truncation or custom compatibility rules). Tests must:

1. Establish the exact behavior of the library in use.
2. Test around the 71/72/73-byte UTF-8 boundaries and multi-byte sequences.
3. Never permit silent truncation creating unintended password collisions.
4. When migrating off bcrypt, preserve vetted compatibility policies for old verifiers.

Never extrapolate the 72-byte limit onto Argon2id, scrypt, or PBKDF2; each implementation has its own limits that must be verified against library documentation.

## 10. Testing the KDF and New Verifier

Password-change tests must prove the new verifier was generated properly, not merely that a hash-like string exists.

| Check | Expected Outcome |
| --- | --- |
| Scheme | Matches configured writer policy |
| Version/format | Readable by the system's parser |
| Salt | Fresh CSPRNG salt matching policy length |
| Work factor | Matches current cost, within allowlist |
| Derived key | Verifies the new password |
| Current password | No longer verifies against the new verifier |
| Two changes to same password | Salts/verifiers differ across creations |
| Pepper (if used) | Absent from DB/logs; key lookup uses exact version |
| Error during KDF hash | Never stores empty hash/plaintext; never reports success |

### Never Assert a Fixed Hash String

Because salts are random, hashing the same password twice usually produces different verifiers. Tests should not compare against a hardcoded hash, except when testing primitive parsers/known test vectors in dedicated cryptographic tests.

For functional tests, the proper assertions are:

~~~python
new_verifier = password_hasher.hash(new_password)
assert password_hasher.verify(new_verifier, new_password)
assert not password_hasher.verify(new_verifier, old_password)
assert new_verifier != old_verifier
~~~

API names here are pseudocode; use the application's actual encoder library. **Never implement a custom password KDF** to make tests pass.

## 11. Testing Legacy Verifier Upgrades During Password Change

A user may have a legacy verifier, yet when setting a new password the system should mint the new verifier under the active writer policy.

Fixtures may include older supported bcrypt costs, older PBKDF2 iteration counts, older scrypt parameter sets, lower-than-target Argon2id parameter sets, and formats removed from the allowlist.

On a successful password change:

- The new password must use the **current writer scheme/cost**.
- There is no reason to retain the legacy algorithm just because the old verifier used it.
- Never merely edit cost metadata in the DB.
- If the current password cannot verify because its format was retired, require verified recovery/reset; never fall back to a fast hash.
- If the writer KDF is unavailable, never commit plaintext passwords or invalid hashes.

### Distinguishing Rehash from Password Change

Password change replaces the user-chosen secret. Opportunistic rehash on login keeps the secret unchanged while upgrading storage. Both need CAS, though session policies and audit reasons may differ.

Never let a slow rehash overwrite a newly changed password. Conversely, a password change must never overwrite a newer reset.

## 12. Testing When Current Password and New Password Match

If policy disallows reusing the current password, test:

- New password identical to current password → rejected.
- New password differing in case → handled per exact password bytes, no automatic case-folding.
- New password differing only by whitespace → per policy, no automatic trimming.
- New password Unicode-equivalent post-normalization → per normalization policy version.
- New password matching an entry in password history if enforced → rejected strictly within history scope.

Password history is not a universal requirement for every product. If enforced, store verifiers securely and understand that reuse checks require the newly submitted plaintext password; never store plaintext password lists for comparison.

## 13. Authorization: Users May Only Change Their Own Passwords

Test these cases:

1. User A calls the endpoint with A's session → only A's credential can change.
2. User A supplies B's user ID in the body → must not change B.
3. User A alters a path parameter to B → rejected.
4. Expired/revoked session → cannot change password.
5. Access token of a disabled/suspended account → barred from regular flow.
6. Support/admin cannot change someone else's password except through an approved delegated reset workflow.

If an admin reset feature exists, it is **a distinct business privilege** requiring actor, reason, approval audits, and notification to the account owner. Never reuse the "change my password" endpoint by letting clients pick an arbitrary account ID.

## 14. Re-Authentication, MFA, and Step-Up

Depending on risk, password change may require the current password, MFA, a passkey, or recent re-authentication. Tests must match policy:

| State | Expected Outcome |
| --- | --- |
| Valid current password, no step-up required by policy | Allowed to proceed |
| Wrong current password | Rejected |
| MFA required but challenge missing | Not committed |
| MFA wrong or expired | Not committed; appropriate event logged |
| Step-up succeeded but session was revoked | Rejected |
| Re-authentication too stale | Requires fresh verification |
| Account has risk flag/high-risk change | Requires step-up per policy |

Never log OTPs, seeds, recovery codes, or private keys. Log only factor type, challenge ID, and outcome.

## 15. CSRF, Replay, and Request Integrity

If the endpoint relies on cookie sessions, test CSRF:

- Missing CSRF token → rejected.
- Invalid CSRF token → rejected.
- Disallowed `Origin`/`Referer` per policy → rejected.
- `SameSite` cookies do not replace CSRF checks in every architecture.

If using bearer tokens in the `Authorization` header, the threat model differs, yet you must still guard against XSS, unsafe token storage, and origin abuse. Do not mechanically apply cookie CSRF tests while ignoring the real auth mechanism.

### Replay

Password change must not allow an old request to be replayed indefinitely. Verify how the system enforces this:

- Session/auth version changes once the password updates.
- Re-auth proofs/challenges carry TTLs and purpose bindings.
- Retrying a request after a timeout does not emit duplicate audit events or notifications.
- Idempotency keys (if used) bind to the principal and a safe payload digest, without storing plaintext passwords.

Never store new passwords in idempotency stores or event queues to support retries. If a client does not know whether a commit succeeded, inspect authoritative state or use an appropriate status protocol—never log passwords to trace retries.

## 16. Rate Limiting and Brute-Force Protection

Password change can be abused to guess current passwords or burn KDF capacity. Test limiters across appropriate dimensions:

- Pseudonymized account/principal.
- IP/source from trusted proxy chains.
- Account-source pairs.
- Tenant and global system limits.
- Related MFA challenges and recovery paths.

Tests:

- Exceeding current-password failure quota → throttled per policy.
- Requests rate-limited **before the KDF** are not counted as password mismatches.
- Retrying after the appropriate cooldown window works again.
- Shared NAT IPs do not permanently lock out legitimate users.
- Client-spoofed `X-Forwarded-For` headers cannot bypass limiters.
- Rate limits do not disclose account existence.

Do not hardcode one universal threshold in tests. Use the application's policy config and test boundaries before and after the threshold.

## 17. Transactions, CAS, and Credential Updates

A password change commonly updates several fields: password verifier, verifier revision, auth version, password changed timestamp, credential state, and audit/outbox events.

Illustrative SQL:

~~~sql
UPDATE identity.credentials
SET password_verifier = :new_verifier,
    verifier_revision = verifier_revision + 1,
    auth_version = auth_version + 1,
    password_changed_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :authenticated_user_id
  AND verifier_revision = :observed_verifier_revision
  AND auth_version = :observed_auth_version
  AND credential_state = 'ACTIVE';
~~~

This is pseudocode; real schemas and transactions may vary. The application must check the affected row count. If 0 rows, the credential changed, account state changed, or the request is stale.

### Why Does CAS Matter?

~~~text
T0: Password change reads verifier revision=12 and auth_version=5.
T1: A password reset completes, writing a new verifier,
    revision=13 and auth_version=6.
T2: The in-flight password change verified the current password and built a new verifier.
T3: An UPDATE without CAS would overwrite the just-completed password reset.
~~~

Race tests must prove a newer password reset cannot be overwritten by an older password-change request. On a CAS conflict, never blindly retry the write; re-read state and require re-authentication if needed.

## 18. Session Revocation After Changing Password

Policy must specify:

- Revoke **all sessions** or keep the session performing the password change?
- Which refresh token families are revoked?
- Are security notifications sent to other sessions/devices?
- How long do self-contained access JWTs stay valid?
- Is auth version incremented or are introspection/denylists checked?

Tests should sign in on Browser A and Browser B, change the password on A, and verify B is revoked or forced to re-authenticate per policy. Confirm old refresh tokens cannot mint new tokens; test old access JWTs against the actual TTL/introspection/revocation design.

**Never assume deleting refresh tokens immediately invalidates issued JWT access tokens.** If resource servers do not check auth versions or revocation lists, self-contained access tokens can remain valid until expiry.

## 19. Audits and Notifications

After a successful password change, the system may emit an event such as `credential.password_changed`. Events should include a controlled account reference, timestamp, request ID, service, actor type, outcome, policy version, session revocation outcome, or outbox event ID.

Never record current/new passwords, full password verifiers, salts, derived keys, peppers, reset tokens, access/refresh tokens, MFA OTPs, or full request bodies.

### Audit Tests

- Success → exactly one event after commit.
- Wrong current password → no `password_changed` event.
- DB rollback → no false success audit event.
- Notification failure → credential state remains consistent; event retried per design.
- Retrying same request → no duplicate notifications if operation already committed.

Notifications should go to the appropriate registered channel without passwords or verifiers. If the email service fails, do not roll back a committed password change just because an email failed to send; rely on durable events/outboxes and alerts.

## 20. Dependency Failures and Fail-Closed Behavior

| Dependency/Failure | Expected Behavior |
| --- | --- |
| KDF verify unavailable | Cannot validate current password; credential unchanged |
| KDF hash of new password fails | Never store plaintext/empty hash; never report success |
| DB lookup timeout | Password unchanged |
| DB commit rollback | Credential remains in old state |
| Indeterminate commit outcome on timeout | Re-read authoritative state before retrying |
| Session store error | Fail closed/mark revocation pending per policy; never report revocation complete |
| KMS/pepper unavailable | Never fall back by dropping pepper; do not change credential if pipeline needs key |
| Breached-password service error | Follow explicit policy: fail closed or approved degraded mode; never silently skip check |
| Audit/outbox write error | If audit is transactionally mandatory, roll back; if outbox is designed, ensure atomic commit |
| Notification provider error | Preserve committed credential state and safely retry notification |

Never classify infrastructure failures as "wrong current password". Public responses may stay generic to prevent enumeration, yet internal telemetry needs distinct error classes.

## 21. Timing and Information Leakage

Do not write tests demanding every response finish in the exact same millisecond. Latency varies with DB, CPU, KDF, queues, and network; absolute assertions are flaky.

Instead, verify:

- Responses do not vary to reveal account existence.
- KDF is not skipped in branches that visibly expose info if the threat model requires dummy verification.
- No gross discrepancies arise from application bugs like early returns before session checks in one branch.
- Out-of-allowlist KDF costs/formats are rejected before consuming unbounded resources.
- Random delays are never used as the sole defense against timing leaks.

For authenticated password changes, endpoints still need to restrict leaking other accounts' states. User A must never use error responses to infer User B's verifier or status.

## 22. Testing Error Messages and Response Contracts

| Case | Example Response Contract | What Must Not Leak |
| --- | --- | --- |
| Success | 200 or 204 | Verifier, salt, password |
| Wrong current password | Generic verification failure code | Whether another account exists |
| New password fails policy | 400 with appropriate code/field | Sensitive internal password lists |
| Re-auth/MFA required | Defined 403/challenge contract | MFA seed/OTP |
| CSRF failure | 403 | Cookie/session token |
| Rate limit | 429 and retry policy if applicable | Account state |
| Dependency unavailable | Appropriate 5xx | Stack trace, SQL params, secrets |
| CAS conflict | Response requiring safe re-auth/retry | Internal verifier or auth version |

Never echo the new password verbatim in validation responses. Never return raw exceptions or SQL statements. Also check response headers/cookies to ensure no new credentials or invalid old sessions leak.

## 23. Python Illustration: Unit Tests for Policy and Password-Change Service

This example uses pytest and hypothetical interfaces. It illustrates a **testing contract**, not a custom hashing library. In real projects, inject an approved encoder/hasher.

~~~python
from dataclasses import dataclass


@dataclass
class Credential:
    verifier: str
    verifier_revision: int
    auth_version: int
    state: str = "ACTIVE"


class CurrentPasswordInvalid(Exception):
    pass


class PasswordPolicyRejected(Exception):
    pass


def change_password(
    *,
    credential,
    current_password,
    new_password,
    hasher,
    policy,
    repository,
    account_id,
):
    if credential.state != "ACTIVE":
        raise PermissionError("Account cannot change password")

    if not hasher.verify(credential.verifier, current_password):
        raise CurrentPasswordInvalid()

    policy.validate(new_password)
    new_verifier = hasher.hash(new_password)

    updated = repository.compare_and_swap(
        account_id=account_id,
        expected_verifier_revision=credential.verifier_revision,
        expected_auth_version=credential.auth_version,
        new_verifier=new_verifier,
    )
    if not updated:
        raise RuntimeError("Credential changed; re-authentication required")

    return new_verifier


def test_success_changes_verifier_and_preserves_only_new_password(
    active_credential, fake_hasher, permissive_policy, fake_repository
):
    fake_hasher.valid = {"old-test-password"}
    fake_hasher.hash_result = "test-verifier-for-new-password"
    fake_repository.cas_result = True

    result = change_password(
        credential=active_credential,
        current_password="old-test-password",
        new_password="new-test-password",
        hasher=fake_hasher,
        policy=permissive_policy,
        repository=fake_repository,
        account_id="account-test-1",
    )

    assert result == "test-verifier-for-new-password"
    assert fake_repository.cas_calls == 1
    assert fake_repository.cas_args["new_verifier"] == result


def test_wrong_current_password_does_not_write(
    active_credential, fake_hasher, permissive_policy, fake_repository
):
    fake_hasher.valid = set()

    try:
        change_password(
            credential=active_credential,
            current_password="wrong-test-password",
            new_password="new-test-password",
            hasher=fake_hasher,
            policy=permissive_policy,
            repository=fake_repository,
            account_id="account-test-1",
        )
    except CurrentPasswordInvalid:
        pass
    else:
        raise AssertionError("Expected current password rejection")

    assert fake_repository.cas_calls == 0


def test_policy_rejection_does_not_write(
    active_credential, fake_hasher, rejecting_policy, fake_repository
):
    fake_hasher.valid = {"old-test-password"}

    try:
        change_password(
            credential=active_credential,
            current_password="old-test-password",
            new_password="blocked-test-password",
            hasher=fake_hasher,
            policy=rejecting_policy,
            repository=fake_repository,
            account_id="account-test-1",
        )
    except PasswordPolicyRejected:
        pass
    else:
        raise AssertionError("Expected policy rejection")

    assert fake_repository.cas_calls == 0


def test_cas_conflict_does_not_report_success(
    active_credential, fake_hasher, permissive_policy, fake_repository
):
    fake_hasher.valid = {"old-test-password"}
    fake_repository.cas_result = False

    try:
        change_password(
            credential=active_credential,
            current_password="old-test-password",
            new_password="new-test-password",
            hasher=fake_hasher,
            policy=permissive_policy,
            repository=fake_repository,
            account_id="account-test-1",
        )
    except RuntimeError:
        pass
    else:
        raise AssertionError("Expected CAS conflict")
~~~

### Limitations of This Example

- `fake_hasher`, `fake_repository`, fixtures, and policies are test doubles, not production implementations.
- Does not validate Argon2id/bcrypt/scrypt/PBKDF2 formats; integration tests with real libraries are required.
- Does not yet cover MFA, CSRF, session revocation, audit/outbox, or DB isolation.
- Code was not executed during lesson authoring; real test suites must execute in an authorized project environment.

## 24. API Integration Test: Verifying Authoritative State

Pseudo-test:

~~~python
def test_password_change_end_to_end(client, db, session_factory):
    user = create_test_user(
        db,
        password="old-password-fixture",
        kdf_policy="test-policy",
    )
    session_a = session_factory(user)
    session_b = session_factory(user)

    before = db.load_credential(user.id)
    response = client.post(
        "/v1/me/password",
        headers=session_a.headers,
        json={
            "current_password": "old-password-fixture",
            "new_password": "new-password-fixture",
        },
    )

    assert response.status_code in (200, 204)
    after = db.load_credential(user.id)
    assert after.verifier != before.verifier
    assert after.verifier_revision == before.verifier_revision + 1
    assert verify_with_real_hasher(
        after.verifier, "new-password-fixture"
    )
    assert not verify_with_real_hasher(
        after.verifier, "old-password-fixture"
    )

    assert_session_behavior_matches_policy(session_a, session_b)
    assert_no_secret_in_audit_or_response(user.id)
~~~

This is pseudocode for an application test framework. Real tests need an ephemeral DB, real hash library, and test session store; never run against production or real user accounts.

## 25. Testing Concurrency and Retries

Requests may run concurrently:

- Two password changes from two browsers.
- Password change and password reset.
- Password change and opportunistic login rehash.
- Password change and admin disable/suspend.
- Password change and session revocation worker.

| Race | Guarantee to Enforce |
| --- | --- |
| Two changes on same verifier revision | At most one CAS commit; the other handles conflict |
| Change racing with reset | Never overwrites a newer password reset |
| Change racing with rehash | No lost update; re-reads and authenticates properly |
| Change racing with disable | Never reactivates a disabled account |
| Commit succeeded but client timed out | Retry leaves no inconsistent credential state |
| Outbox consumer runs repeatedly | Revocation/notifications are idempotent |
| Slow session store | Never reports revocation complete before confirmation |

### How to Test

1. Create a test account and read the initial credential revision.
2. Use a barrier so both requests read the same revision.
3. Let both proceed to write nearly simultaneously.
4. Check that only the valid update commits via CAS.
5. Verify the final password matches the committed operation, not a stale hash.
6. Verify auth version/session state and audit/outbox events.

Never use random `sleep` calls to simulate races when barriers/latches and transaction controls are available; tests must be reproducible.

## 26. End-to-End Testing of Sessions, Notifications, and Audits

A successful password change typically triggers side effects. Define policy and test:

| Component | Assertion |
| --- | --- |
| Current session | Kept or forced to re-login strictly per policy |
| Other device sessions | Revoked/expired per policy |
| Refresh token family | Old tokens cannot mint new sessions |
| Access JWT | Behavior matches actual TTL/introspection/version check |
| Trusted devices | Kept/revoked per risk policy |
| Audit | Success event emitted post-commit, secret-free |
| Notification | Delivered to proper channel, no password/hash |
| Outbox | Retryable, no dropped events or duplicate side effects |
| Rate-limit counter | Updated properly, never reset improperly |
| Password history | Updated per policy, no plaintext stored |

If the session store or notification provider lives outside the DB, also test **DB commit succeeding while auxiliary dependencies fail**. The system needs observable pending/retry state rather than falsely reporting all side effects succeeded.

## 27. Test Automation, CI, and Test Data

A testing pipeline can be structured as:

1. **Pull request:** unit tests for policies, validation, authorization, and mocked KDF adapters.
2. **Integration stage:** real KDF, DB migrations, repositories, CAS, and outboxes.
3. **API security stage:** CSRF, IDOR, rate limits, response contracts, and redaction.
4. **End-to-end stage:** browser/session, password change, re-login, and session revocation.
5. **Scheduled suite:** legacy verifier matrix, dependency outages, concurrency, and performance.

### Fixture Management

- Use synthetic passwords and isolated CI databases.
- Never export production verifiers as test vectors.
- Never write secrets into test reports, snapshots, or assertion failures.
- Clean up test data after jobs or use ephemeral databases.
- Restrict artifact access and retention.
- Configure test KDF costs high enough to validate behavior without overloading CI.
- Keep benchmarks separate; never turn performance checks into flaky unit tests.

Test runners may print objects/fixtures on assertion failures. Ensure `__repr__` on credential/request objects redacts passwords, verifiers, and tokens. Disable sensitive body capture in HTTP clients/debug logs.

## 28. Common Mistakes

**"The API returned 200 so password change succeeded."** Insufficient. You must verify the new verifier, confirm the old password fails, and inspect session state.

**"Test password policy only; no need to test KDF."** Wrong. Formatting, salts, costs, Unicode, and real libraries can fail even when validation passes.

**"New hash must equal a fixed sample hash."** Wrong. Random salts make verifiers differ across creations.

**"Wrong current password, yet update the hash anyway and error later."** Wrong. Never write new credentials when proof fails.

**"We can trust the user ID in the request body."** Wrong. Accounts must come from the authenticated principal; test IDOR.

**"Deleting the refresh token immediately revokes all existing JWTs."** Wrong if self-contained access JWTs are unexpired and resource servers skip revocation checks.

**"Password change and rehash are the same operation."** Wrong. Rehash keeps the same secret; password change replaces the secret and usually increments auth version.

**"Edit iterations/cost in the DB to upgrade a hash."** Wrong. You must derive a new verifier from a valid password with a fresh salt.

**"bcrypt handles long passwords identically across all libraries."** Wrong. Test byte limits and exact implementation/version behavior.

**"Trimming/lowercasing passwords is a harmless convenience."** Wrong. It alters user secrets; normalization needs a consistent, versioned policy.

**"Race conditions are rare so no tests needed."** Wrong. Concurrent reset/change/rehash can overwrite a newer password.

**"If notification fails, roll back the changed password."** Not by default. Use an outbox/retries and report state accurately.

**"Logging passwords helps debug tests."** Never; even test fixtures can leak into CI artifacts.

**"Timing tests must assert exactly 100 ms."** Wrong. Latency varies by environment; test behavior and distributions, never hardcode absolute latency.

## 29. Password-Change Functional Testing Checklist

- [ ] Define API contract, principal resolution, re-authentication, and session policy.
- [ ] Happy path updates password and verifies the new verifier with the real library.
- [ ] Old password no longer verifies; new password verifies.
- [ ] New verifier has a fresh salt, matches writer policy scheme/cost, and parses back cleanly.
- [ ] Wrong/missing current password leaves verifier, revision, auth version, and state intact.
- [ ] Policy/denylist-rejected new passwords cause zero side effects.
- [ ] Test length boundaries, byte lengths, Unicode, normalization, and invalid inputs.
- [ ] Test long-password behavior of the bcrypt implementation if still supported.
- [ ] Never arbitrarily trim, lowercase, truncate, or alter passwords outside policy.
- [ ] Test legacy verifiers: verify via legacy metadata, write new passwords with current writer.
- [ ] Unsupported schemes/costs fail closed; never fall back to fast hashes.
- [ ] Test IDOR: User A cannot change User B's password.
- [ ] Test expired/revoked sessions, disabled/suspended accounts, and MFA step-up.
- [ ] Test CSRF per auth mechanism, replay, and rate limits.
- [ ] Test CAS across concurrent changes, resets, rehashes, and disables.
- [ ] Test commit timeouts/indeterminate outcomes by re-reading authoritative state.
- [ ] Test session/refresh/JWT revocation matching the actual design.
- [ ] Test post-commit audit/outbox/notification correctness and idempotent retries.
- [ ] Test KDF, DB, KMS, session store, and notification dependency failures.
- [ ] Responses/logs/traces/metrics contain no passwords, verifiers, peppers, OTPs, or tokens.
- [ ] Rate-limited responses are distinguished from `invalid_credentials`.
- [ ] Use test databases, synthetic secret fixtures, and access/retention-controlled CI artifacts.
- [ ] Test real KDF integration; do not only mock encoders.
- [ ] Maintain regression tests for past security bugs and race conditions.

## 30. Self-Check Questions

1. **What is the primary goal of password-change tests?** Verify authorization, policy, KDF/verifier, transactions, and session side effects.
2. **Why not just assert HTTP 200?** Responses can succeed while hashes are wrong, old passwords still work, or sessions remain unrevoked.
3. **What state must a wrong current password leave behind?** Verifier, credential revision, auth version, and state remain untouched.
4. **Why is a real KDF needed in integration tests?** To test real formatting, salting, costs, encoding, and verification behavior.
5. **Why not compare hashes against a fixed string?** Random salts make every new verifier distinct.
6. **Which salt should a new password use?** A fresh, unique random salt for the new verifier.
7. **Can an old verifier be rehashed without the password?** No; it requires a freshly verified valid password or an authorized reset.
8. **Why test bcrypt by byte length?** Some implementations cap inputs at 72 bytes and handle longer passwords differently.
9. **Why not automatically trim or lowercase passwords?** It alters secrets and creates mismatches across registration/login/change.
10. **What does an IDOR test for password change check?** Users cannot change another account's credential by altering user IDs/paths.
11. **What does CAS protect against?** Preventing stale changes/rehashes from overwriting newer resets/password changes.
12. **Does deleting refresh tokens immediately revoke access JWTs?** Not necessarily; it depends on TTL and introspection/revocation mechanisms.
13. **What if the notification service fails after DB commit?** Keep the committed credential consistent and retry notification via outbox, without falsely reporting failure.
14. **Should pre-KDF rate limits count as wrong passwords?** No; the password was never verified.
15. **Can KDF or DB errors issue temporary sessions?** No; fail closed on credential changes.
16. **Should current/new passwords be logged to debug tests?** No; even test fixtures must be redacted.
17. **What should timing tests assert?** Avoid revealing state/secrets via obvious branches; avoid absolute latency assertions.
18. **When must tests check sessions in a second browser?** Whenever policy mandates revoking or re-authenticating other sessions after a password change.

**Key takeaway:** Password-change tests must verify **authorization, current password/step-up, password policy, KDF execution, and post-commit state**. New passwords must be hashed under writer policy with a **fresh salt**, old passwords must stop verifying, and any verification or validation failure must leave credentials untouched. Use **CAS/transactions** to prevent races with resets and rehashes; test session/refresh/JWT revocation, audits, notifications, CSRF, and rate limits. Combine unit, real-KDF integration, API, and end-to-end tests; never put passwords, verifiers, or tokens into logs and CI artifacts.
