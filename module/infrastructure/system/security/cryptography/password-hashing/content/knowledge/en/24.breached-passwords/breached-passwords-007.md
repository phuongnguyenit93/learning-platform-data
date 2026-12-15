# Forced password change

When an active password is discovered in breached data, an authentication system must decide **when to require users to change their password, how to verify who is performing the change, and what to do with active login sessions**. If handled too lightly, attackers can keep using the exposed password. If handled mechanically, the system can lock out masses of legitimate users, open takeover paths via weak recovery, or force users into endless rotations without addressing the root cause.

**Forced password change** (*forced password reset*) is a reactive control applied when there are grounds to believe a password is no longer trustworthy: for instance, the current password was confirmed breached, the account shows signs of compromise, or an incident affected authentication data. It **differs from periodic forced-rotation policies** enforced without evidence of compromise.

This lesson belongs to the **Breached Passwords** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module covers storing and verifying passwords against offline guessing, distinguishing password hashing from encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salting, cost tuning, hash upgrades, and login-flow protection. The focus here is **deciding when to force rotation, blocking breached passwords, verifying account ownership with sufficiently strong proof, replacing password verifiers cleanly, and invalidating risky access**.

## 1. Why are breached passwords still dangerous despite password hashing?

A system may store verifiers with Argon2id, scrypt, bcrypt, or PBKDF2 using proper salts and work factors. That provides vital protection if the **password database is copied**: attackers must test candidates on their own hardware and pay the KDF cost per guess.

Yet password hashing **does not protect a password an attacker already learned from another source**. Users may reuse a password leaked at service A on service B; an attacker merely submits that right password at B's login interface.

| Scenario | Risk | Role of forced change |
| --- | --- | --- |
| User's password matches an entry in a breached-password store | Easy to guess, especially if reused | Reject at creation/change; consider forcing rotation of active password |
| Evidence of unauthorized login on an account | Attacker may know the password or hold sessions/tokens | Force a new password, revoke sessions, and investigate |
| Copy of verifier DB stolen | Offline guessing risk; does not prove all passwords were cracked | Assess scope, KDF strength, passwords, and compromise signs to decide reset scope |
| Password appears in logs, tickets, or internal plaintext stores | Secret may have been accessed by multiple parties | Eliminate leak source, run incident response, and rotate affected passwords |
| Password remains secret, simply reached 90-day mark | No evidence by itself of compromise | **Not a default reason** to force rotation |

**Two defenses must work together:** raise the cost of *online attacks* with rate limiting/MFA and raise the cost of *offline guessing* with dedicated password KDFs. Once a password is genuinely exposed, increasing the work factor or rehashing the same old password **does not make it secret again**.

## 2. When should forced change be triggered?

Never rely on one vague signal as a blanket verdict across all accounts. Categorize by **evidence confidence, blast radius, and account risk**.

| Signal | Interpretation | Potentially appropriate response |
| --- | --- | --- |
| User enters a breached password during **registration/password change** | Candidate password should not be accepted | **Block creating new verifier** and ask for another password; no need to flag current account as compromised |
| User confirms current password was breached | Secret is no longer trustworthy | Route into a secure change/recovery flow; review sessions and other factors |
| Incident evidence shows a **specific account's plaintext password** leaked | Direct, high-confidence risk | Force change, revoke sessions/tokens per risk, notify |
| Login behavior shows multiple takeover indicators | Possible credential stuffing/session theft | Restrict sensitive actions; step-up auth, reset, and investigate |
| Password verifier DB leaked using properly salted/costed hashes | Offline risk, unknown which passwords are cracked | Assess incident response; consider scoped/risk-based forced resets without claiming all passwords were cracked |
| Only a warning that password matches a common pattern without takeover proof | Guessability signal, not a completed account investigation | Block that password on new creation and decide proportionate intervention |
| A support agent unilaterally asks to “reset every password to be safe” | Lacks incident assessment or authority | Require policy approval; avoid self-inflicted operational outages |

**Key distinction:**

- **Blocking a breached new password** evaluates a *password candidate* at creation or change time.
- **Forcing a change of the current password** alters the *security state of an account*. It impacts logins, sessions, notifications, and recovery, so it requires justification and auditability.

Modern NIST guidance emphasizes checking common or breached passwords and requiring changes upon evidence of authenticator compromise, rather than unmotivated periodic rotation.

## 3. Identifying breached passwords without leaking more data

A common step is **comparing candidate passwords against a known-breached dataset**, such as a maintained blocklist or a privacy-preserving lookup service.

### Three common approaches

| Approach | Strength | Watch-outs |
| --- | --- | --- |
| **Local blocklist** on server | Candidate data does not leave to external services during checks | Data freshness, lawful sourcing, lookup performance, and access controls |
| **Hash-prefix lookup service** (e.g., k-anonymity model) | Does not send plaintext or full hashes externally in range-query mode | Audit API calls, proxy/logs, and perform suffix matching **at the server** |
| **Internal incident-response signals** | Can pinpoint specific accounts/events and exposure windows | Require reliable evidence; avoid logging/resending plaintext passwords |

A breached list **cannot guarantee coverage of every leaked password**. A “not found” outcome does not prove absolute safety; a “found” outcome means the candidate should be rejected, yet **does not by itself prove unauthorized login on a specific account**.

### Example: Pwned Passwords range-query model

In a common lookup model, the server computes SHA-1 of the **in-memory candidate password**, extracts the **first 5 hex characters** of the digest as a prefix to fetch the suffix bucket, and matches the remainder **on the server**, sending neither plaintext nor the full digest.

```text
candidate_password_bytes
    -> SHA-1 digest (uppercase hex)
    -> prefix = first 5 hex characters
    -> look up suffixes in prefix bucket
    -> match remaining suffix on server
    -> if matched: reject candidate / trigger appropriate flow
```

**SHA-1 here is strictly an identifier for querying the breached dataset, not a password verifier storage algorithm.** Never store `SHA-1(password)` as a DB hash. Always create new verifiers with Argon2id/scrypt/bcrypt/PBKDF2 per policy.

Privacy notes:

- Never send plaintext passwords, full digests, suffixes, or full matching values to unapproved services.
- Keep passwords/digests out of URL queries, analytics, logs, traces, and error messages.
- A 5-character prefix still poses statistical-analysis risks; **k-anonymity is not an absolute secrecy guarantee**. Assess data policies and threat models before using external services.
- For high-privacy systems, a local blocklist may fit better if data sourcing and updates are manageable.
- Libraries and APIs evolve; verify official documentation prior to production integration.

## 4. Forcing a change does not mean automatically changing the password

The server **does not store plaintext passwords** and cannot decrypt hashes to recover them. Setting `password_change_required` only **requires the account owner to replace the secret**; it cannot mutate the verifier on its own.

A useful enforcement state might include:

```text
account_id
password_change_required = true
required_reason = "confirmed_exposure"   # internal code, contains no password
required_at = timestamp
security_event_id = opaque_event_id
credential_version = previous_version + 1
auth_epoch = previous_epoch + 1
```

This is a **conceptual model**, not a mandatory schema. Meaning:

- `password_change_required` gates access until the change flow finishes.
- `required_reason` and `security_event_id` aid auditing and prevent baseless forced changes; never store plaintext in metadata.
- `credential_version` catches concurrent updates across resets, changes, and hash upgrades.
- `auth_epoch` (or equivalent session version) blocks stale sessions/tokens from continuing access.

**Never clear the forced-change flag simply because a user logs in successfully with the old password.** That old password may be the exact secret the attacker already knows. Clear the flag only when **an appropriately authorized credential-change transaction actually commits**.

## 5. Safe state machine for accounts requiring password change

To prevent bypasses across different APIs, define explicit states and invariants:

| State | Permitted | Forbidden |
| --- | --- | --- |
| `NORMAL` | Authenticate and use application per permissions | Any special path bypassing MFA |
| `PASSWORD_CHANGE_REQUIRED` | Access security notice, additional verification, and restricted password-change flow | Accessing sensitive app data/actions merely because old password matched |
| `RECOVERY_PENDING` | Only actions within the policy-verified recovery flow | Issuing full sessions from incomplete tokens/emails |
| `ROTATION_COMMITTING` (technical state) | Complete CAS transaction updating verifier and tokens/flags | Two concurrent transactions changing the credential from the same old version |
| `NORMAL` after change | Re-login/re-authenticate per policy; optionally establish new session | Restoring access to revoked sessions/tokens |

```mermaid
flowchart TD
    A[Detect/assess breached password] --> B{Sufficient grounds to force change?}
    B -->|No| C[Monitor, recommend, or run additional checks]
    B -->|Yes| D[Mark PASSWORD_CHANGE_REQUIRED + bump auth_epoch]
    D --> E[Notify via trusted channel]
    E --> F{Owner has sufficiently strong proof?}
    F -->|Has backup MFA/passkey| G[Step-up and restricted action session]
    F -->|Lost usual proof| H[Protected recovery workflow]
    H --> I{Sufficient recovery authority?}
    I -->|No| J[Deny access; route to safe support]
    I -->|Yes| G
    G --> K[Choose new password: check blocklist and policy]
    K --> L[New hash with fresh salt]
    L --> M[Atomic CAS: update verifier, clear flag, consume grant]
    M --> N{Commit succeeded?}
    N -->|No| O[Do not overwrite; re-verify/re-read state]
    N -->|Yes| P[Revoke old sessions/tokens, notify, audit]
    P --> Q[Re-login or re-authenticate sufficiently to use app]
```

A request that passed password verification while **not yet having changed the password** may receive only a **restricted transaction context** (*restricted recovery/change context*). That context must be short-lived, scoped strictly to required endpoints, and never act as a full-privilege user session.

If the server lacks fine-grained restricted session permissions, use a dedicated reset flow with a purpose-specific grant. Crucially, **never issue a normal token and hope frontend UI hides other screens**: enforcement must live in the backend/API and every token-verifying service.

## 6. Someone holding a breached password is not necessarily the account owner

A severe flaw is letting anyone who enters the breached password **immediately set a new password and take over the account**. The attacker themselves may know that password and arrive before the legitimate owner.

Once an account's password is flagged untrustworthy, **the old password is no longer sufficient standalone proof to clear the enforcement state**. Depending on risk and enrolled authenticators, require:

1. **Previously bound independent authentication factor**: passkey, security key, strong MFA, or unused high-entropy recovery code.
2. **Account recovery flow** using single-use tokens sent over an evaluated channel with rate limiting and channel-hijack defenses.
3. **Enhanced identity proofing** when normal factors are lost, if the account has prior identity bindings and policy supports it. Do not treat ID photos or KBA alone as sufficient proof.
4. **Special approval/recovery** for privileged accounts when demanded by the threat model.

Never assume **email/SMS equals the assurance of a security key**. Mailboxes can be compromised, phone numbers SIM-swapped, and old sessions stolen. Base choices on required assurance, prior channel binding, and recent change signals.

### Risk comparison table

| Scenario | What can authorize setting a new password? | What not to do |
| --- | --- | --- |
| Breached password, user still has independent passkey/MFA | Step-up with that factor and bounded change grant | Only asking to re-enter the breached password |
| Breached password, MFA lost | Recovery code or approved recovery flow | Automatically disabling MFA just because old password matched |
| Suspected email compromise too | Independent backup factor/recovery or escalation | Sending reset link to high-risk email and trusting it by default |
| Admin account affected | Privileged workflow plus additional approvals if needed | Having support write hashes directly to DB without audit |
| No sufficiently assured factor available | Defer access issuance; safe support handling | Lowering standards to guessable name/DOB questions |

## 7. From flagging to changing: closing bypass paths

Setting a DB flag works only if **every authorization path** enforces that flag or security epoch. Commonly missed places:

- Mobile and web APIs using separate login endpoints.
- **Refresh tokens**: clients refreshing access tokens even while the account requires a password change.
- Service-to-service or GraphQL endpoints verifying JWTs without checking `auth_epoch`/account state.
- Long-lived cached session cookies unaware of revocation events.
- Devices already logged in prior to the alert.
- “Remember me” tokens, trusted devices, or support impersonation sessions.

One pattern is **incrementing `auth_epoch`** whenever an account is flagged for forced change and whenever a password change completes. Session tokens carry their issued epoch; on access, server-side session/token verifiers compare against the current epoch to reject stale tokens. This is only one model; if the app issues purely stateless JWTs with no revocation checks or epoch propagation, **you cannot claim old tokens are revoked immediately**.

**Changing a password does not automatically revoke all sessions.** Implement session invalidation, refresh-token revocation, node propagation, and tests verifying when old access actually stops working. Policy may revoke every session and force re-login post-incident; any exception needs clear justification.

## 8. The new password must be genuinely new and absent from the blocklist

A forced change succeeds only if the new password does not reuse the risky secret.

| Check | Why needed | Avoid |
| --- | --- | --- |
| **New password differs from old password** | Prevent users from “changing” while keeping the exposed secret | Comparing two salted hash strings to infer they differ |
| **Not in common/breached blocklist** | Avoid picking instantly guessable passwords | Sending plaintext externally or logging values |
| **Sufficient length and passphrase support** | Improve guessing resistance | Rigid complexity rules and overly short caps |
| **No silent truncation/mutation** | Prevent distinct passwords colliding or suffixes being dropped | Silent `strip()`, `lower()`, or 72-byte truncation |
| **Consistent encoding** | Hash identical byte sequences across registration, change, and verify | Changing Unicode normalization without accounting for legacy |
| **Password manager support** | Encourage unique per-service passwords | Requiring unnecessary human memorization of complex strings |
| **MFA/passkey where appropriate** | Extra protection if credentials leak again | Treating MFA as an excuse for fast hashes or skipping breach checks |

To detect whether the new password matches the old one, **verify the new candidate against the old verifier** via the hashing library. Since each verification costs a KDF run, rate-limit attempts, bound concurrency, and validate input first. If the old verifier is corrupted or uses an unsupported algorithm, **never assume** the candidate differs; handle per recovery and blocklist policies.

Discourage replacing a breached password with trivial mutations like `Password123!` → `Password123!!`. Encourage a genuinely new, unique, sufficiently long password generated/stored by a password manager.

## 9. Creating a new verifier with a password hasher—never editing old metadata

**Password hashing is one-way**: there is no operation that “upgrades” an old hash into a new password without knowing the new password just chosen by the user. During rotation:

1. Receive the new password over HTTPS/TLS inside an authorized context.
2. Check policy and blocklist **before the KDF** where possible.
3. Use an approved password hasher to generate a fresh salt and fresh hash.
4. Store algorithm, version, cost, salt, and hash as a self-describing verifier or consistent metadata.
5. Atomically update the DB along with `password_change_required`, credential version, and security event state.

| Algorithm | Metadata to preserve | Notes on rotation |
| --- | --- | --- |
| **Argon2id** | Version, `m,t,p`, salt, hash | Commonly preferred for new systems when supported by libraries and resources |
| **scrypt** | `N,r,p`, salt, output length, hash | Memory-hard; measure RAM under concurrent load |
| **bcrypt** | Variant, cost, salt, hash | Watch traditional 72-byte input limit; verify library behavior |
| **PBKDF2-HMAC** | Exact PRF, iterations, salt, output length, hash | Primarily CPU-bound; measure CPU and compliance rules if applicable |

Never just rewrite `algorithm_id`, bump cost in the stored string, or tweak the old verifier's salt. **Lazy rehashing on valid login** uses the same password to raise work factors; **forced change due to breach** requires a **new password**, so rehashing the old password must never clear the forced-change flag.

## 10. Atomicity: never let two operations race to clear the enforcement flag

Attackers and users can submit requests concurrently. A dangerous race:

```text
Account currently holds verifier H0, credential_version=12
Security event E sets forced password change.

Request A: valid user passed proof, reads version=12.
Request B: stale flow read version=12 or holds stale session.
Request A derives H_A.
Request B attempts to write H_B or clear flag under stale state.

Without version checks:
    B can overwrite the new password or wrongly clear event E's flag.

With CAS/transaction:
    Only the transaction matching both current version and event commits.
    Stale request is rejected or forced to re-verify.
```

**Compare-and-swap** (*CAS*) must check **credential version** and the active security state/event, not just frontend timestamps. Recovery/step-up proof must also verify **matching account, purpose, unexpired TTL, and unused state**; only one transaction may consume it.

### SQL illustrating conditional updates

```sql
-- PostgreSQL illustration: demonstrates state checking only.
-- Production must wrap transactions and outbox/grant handling in app layer.
CREATE TABLE password_credentials (
    account_id BIGINT PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    auth_epoch BIGINT NOT NULL DEFAULT 1,
    password_change_required BOOLEAN NOT NULL DEFAULT FALSE,
    required_event_id TEXT,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Executed inside a transaction verifying a single-use grant/step-up:
UPDATE password_credentials
SET password_verifier = :fresh_verifier,
    credential_version = credential_version + 1,
    auth_epoch = auth_epoch + 1,
    password_change_required = FALSE,
    required_event_id = NULL,
    changed_at = NOW()
WHERE account_id = :authenticated_account_id
  AND credential_version = :expected_version
  AND password_change_required = TRUE
  AND required_event_id = :expected_security_event_id
RETURNING credential_version, auth_epoch;
```

Report completion only when **UPDATE returns exactly one row and the transaction commits**. For single-use grants, **consume the grant and update the verifier/flag within the same transaction**; persist required session-version/audit/outbox updates cleanly inside the transaction. Never execute this UPDATE directly from client input without verifying change authority.

If a new breach event occurs while the user is mid-change, updating the event and `credential_version` must follow the same synchronization rules so **a stale request cannot accidentally clear a newer warning**.

## 11. Python example: completing forced change with a restricted grant

The snippet below illustrates **policy and execution order** with `argon2-cffi`. `auth`, `repository`, and `password_policy` are hypothetical interfaces; real implementations need DB transactions, single-use grant management, anti-enumeration, rate limiting, and dependency error handling. **This is not a drop-in production endpoint.**

```python
from enum import Enum
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class Outcome(str, Enum):
    CHANGED = "changed"
    NOT_AUTHORIZED = "not_authorized"
    REJECTED = "rejected"
    CONFLICT = "conflict"
    UNAVAILABLE = "unavailable"


# Illustrative parameters for readability, NOT a general production policy.
hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def complete_forced_change(
    restricted_grant,
    new_password: str,
    *,
    auth,
    repository,
    password_policy,
    admission_limiter,
) -> Outcome:
    # Derive account_id strictly from server-verified grant.
    # Grant must rest on independent proof fitting threat model;
    # the breached password alone is NOT sufficient to mint this grant.
    proof = auth.validate_restricted_grant(
        restricted_grant, purpose="forced_password_change"
    )
    if proof is None:
        return Outcome.NOT_AUTHORIZED

    if not admission_limiter.allow(proof.account_id):
        return Outcome.REJECTED

    # Check length, blocklist, and policy before CPU-heavy hashing.
    if not password_policy.accepts(new_password):
        return Outcome.REJECTED

    record = repository.read_credential(proof.account_id)
    if record is None or not record.password_change_required:
        return Outcome.CONFLICT
    if record.required_event_id != proof.bound_security_event_id:
        return Outcome.CONFLICT
    if record.credential_version != proof.bound_credential_version:
        return Outcome.CONFLICT

    # Illustrates valid Argon2id current verifiers only.
    # Legacy systems must dispatch appropriately for bcrypt/scrypt/PBKDF2.
    if not repository.is_supported_argon2id_verifier(
        record.password_verifier
    ):
        return Outcome.UNAVAILABLE

    # Disallow "changing" to the same password despite fresh salt/hash.
    try:
        hasher.verify(record.password_verifier, new_password)
    except VerifyMismatchError:
        pass  # New password differs from old: continue.
    except (InvalidHashError, VerificationError):
        return Outcome.UNAVAILABLE  # Never treat corrupt verifier as mismatch.
    else:
        return Outcome.REJECTED  # New password still matches old password.

    fresh = hasher.hash(new_password)  # Generates fresh salt.

    # Repo MUST inside a single transaction:
    # - re-check grant: account/purpose/TTL/consumed + proof strength;
    # - re-check event ID + credential_version + required flag;
    # - write fresh verifier, clear flag, bump credential_version/auth_epoch;
    # - consume grant, write audit/outbox;
    # - roll back everything if any condition fails.
    committed = repository.atomic_complete_forced_change(
        account_id=proof.account_id,
        expected_event_id=proof.bound_security_event_id,
        expected_version=proof.bound_credential_version,
        grant_id=proof.grant_id,
        new_verifier=fresh,
    )
    return Outcome.CHANGED if committed else Outcome.CONFLICT
```

**How to read this example and its limits:**

- `VerifyMismatchError` inherits from `VerificationError`, so it must be caught **before** the general exception. When checking whether *new password matches old password*, mismatch is the desired result. During login/reauthentication with the *old password*, mismatch must trigger rejection.
- For legacy bcrypt/PBKDF2/scrypt records, invoke the verifier matching that format and library API—never feed another scheme into Argon2id's `PasswordHasher.verify()`.
- `repository.is_supported_argon2id_verifier` must validate format/version and bound `m,t,p` **before** invoking the KDF to prevent absurdly large cost DoS.
- `password_policy.accepts()` must include privacy-preserving breached/common password checks without leaking passwords via HTTP requests or logs.
- `auth.validate_restricted_grant` alone is insufficient if the grant can be replayed: consumption must be checked and updated **atomically inside the repository**.
- `Outcome.CHANGED` means the credential transaction committed. Session revocation, cache updates, and notifications need durable propagation (e.g., `auth_epoch` + outbox) before claiming all security side effects are complete.

## 12. Recovery tokens and resets when users have no remaining login factors

If a password is breached and the account owner holds no trusted session or factor, an **independent account recovery path** is needed. A suitable flow:

1. Accept reset requests with generic responses that never reveal account existence.
2. Evaluate **previously bound** recovery channels, recent email/phone changes, and risk level.
3. Generate high-entropy recovery tokens from a CSPRNG, **bound to account, purpose, TTL**, and single use.
4. Store only an appropriate digest/HMAC instead of plaintext tokens; exclude tokens from logs, analytics, referrers, or debug emails.
5. Verify the token and any policy-required extra proof; issue a **restricted grant permitting only setting a new password**.
6. Upon committing the new verifier, **atomically consume the token/grant**, revoke sessions, and transition the account state.

```mermaid
flowchart TD
    A[Account flagged for forced change] --> B{Independent auth factor available?}
    B -->|Yes| C[Step-up / MFA or passkey]
    B -->|No| D[Recovery via evaluated channel]
    D --> E[Short-TTL token/grant, account + purpose, single-use]
    C --> F[Grant restricted to password change only]
    E --> F
    F --> G[Check new password and blocklist]
    G --> H[Appropriate Argon2id/scrypt/bcrypt/PBKDF2]
    H --> I[Transaction: swap verifier, consume grant, clear flag]
    I --> J[Revoke sessions, notify, require re-login]
```

**Long random tokens and user passwords follow different security models.** Sufficiently high-entropy tokens can be stored via digests or HMACs for lookup; human-chosen passwords typically have low entropy and must use salted, cost-configured password KDFs. For short OTPs, enforce strict online attempt caps, short expirations, and replay protections.

Never rely solely on **names, birthdates, or security questions** to bypass MFA or a breached password. If all factors are lost, require enhanced ownership verification bound to account history; an ID photo alone does not prove ownership of a pseudonymous account.

## 13. Post-incident session/token revocation and protection

Forcing a new password **does not automatically invalidate an attacker's existing tokens**. Immediately upon a password-exposure event, review active session states:

| Access type | What to review |
| --- | --- |
| **Session cookies** | Should all sessions or untrusted sessions be revoked? |
| **Refresh / remember-me tokens** | Increment session version, revoke long-lived tokens, and re-issue per policy? |
| **Self-contained JWT access tokens** | Enforce `auth_epoch`/revocation checks or shorten lifetimes? |
| **MFA/passkeys** | Were any altered, removed, or newly enrolled by an unauthorized party? |
| **API keys, OAuth grants, third-party apps** | Is there evidence of compromise requiring separate revocation? |
| **Recovery codes and contact channels** | Any signs of exposure or unauthorized changes? |
| **Trusted devices** | Could any be spoofed or abused to skip re-authentication? |

**Not every incident demands wiping every authenticator on an account.** A password breach may call for rotating the password and revoking sessions, whereas wiping independent passkeys without evidence could lock the victim out of recovery. Decide per threat model, preserving trustworthy factors while locking down compromised ones.

### Outbox and consistency

If the DB commits the new password while the session service fails, stale tokens could keep working. One implementation pattern:

- Write the new verifier, `auth_epoch`, and audit/outbox inside the transaction.
- APIs check `auth_epoch` to reject old tokens **as soon as the new epoch takes effect in consistent state**.
- Outbox workers purge sessions, tokens, caches, send notifications over trusted channels, and retry idempotently on failure.
- Monitor **revocation lag** and failure rates; never tell users “all devices signed out” before verifying enforcement.

If downstream services still accept stateless access tokens without checking revocation state, document that limitation in risk assessments rather than pretending password changes revoke tokens instantaneously.

## 14. Mass forced changes after an incident: sequencing and scope

When an incident spans thousands or millions of accounts, “flip the flag for everyone and blast emails immediately” can overload infrastructure, swamp customer support, and fuel phishing mimicking reset emails.

Reasonable operational playbook:

1. **Determine leaked data type:** plaintext, session tokens, verifier DB, pepper, account metadata, or a mix. Draw calibrated risk conclusions rather than asserting every password was cracked from hashes alone.
2. **Scope evidence and accounts:** identify truly impacted users, verifier types, costs, account privileges, anomalous logins, and blocklist hits.
3. **Close the leak vector:** fix the vulnerability, revoke other leaked credentials/tokens if needed, lock down logs/backups, rotate DB permissions, and address root causes.
4. **Prioritize high-risk accounts:** admins, accounts showing takeover signs, known-breached passwords; enforce flags/protections per incident decisions.
5. **Provision infrastructure capacity:** resets trigger heavy password KDF runs, email volume, and MFA challenges. Prepare rate limits, bounded queues/concurrency, and p95/p99 tracking.
6. **Notify via trusted channels** without asking users to click unfamiliar links or reply with passwords.
7. **Test recovery paths**, including users lacking email/MFA, passwordless (passkey-only) accounts, accessibility needs, and support workflows.
8. **Monitor rollout:** completion percentage, remaining restricted accounts, recovery volume, false positives, session revocation rates, and fraud events.

### Phishing-resistant notification template

```text
We detected a security risk involving your account password.
To protect your account, you need to set a new password before
continuing to use certain features.

Please open our app directly or type our official website address
yourself, then follow the instructions in Account Security.

We will never ask you to send your password, MFA codes, or
recovery codes via email or text message.
```

This is a **reference template**. Incident communications must remain accurate about confirmed facts, uncertainties, and exact user actions. Regulatory notification obligations require review by appropriate teams; this lesson is not legal advice.

## 15. Preventing abuse of the forced-change flow

Even a cryptographically sound policy can be exploited for **denial of service** or information leakage if poorly guarded.

| Risk | Example | Mitigation |
| --- | --- | --- |
| **Targeted lockout** | Attacker spoofs a “password breached” signal to lock a victim's account | Allow only authorized security systems to set flags; record events/audits; require evidence |
| **Account enumeration** | API responds “this account requires a password change” for real emails | Keep public responses generic; handle attempt identifiers uniformly |
| **Brute force on reset page** | Bots guess OTPs or short tokens rapidly | Rate limit per source/account/challenge, enforce TTLs and finite attempts |
| **MFA bypass** | Breached password used to enroll a new factor | Require independent proof for step-up/recovery |
| **Resource exhaustion** | Bots trigger thousands of fresh hash calculations | Enforce rate limits before KDF, bounded worker pools and queues |
| **Token replay/race** | Two requests simultaneously consume a grant and set passwords | Transactions/CAS and strict single-use grant consumption |
| **Stale flag clear** | Old flow clears a newer incident's enforcement flag | Condition updates on `credential_version` and `security_event_id` |
| **Notification phishing** | Attackers send fake emails demanding password resets | Instruct users to open official apps/sites; use consistent comms |
| **Telemetry leakage** | Logs capture new passwords, verifiers, or recovery tokens | Redact at source; enforce permissions and retention |
| **Fail-open on recovery outage** | Support bypasses checks to clear ticket backlogs | Require approved incident procedures; never skip verification |

A caller submitting “forgot password” or a blocklist check **must never gain authority to unilaterally disable an account** without verified signal rules. Soft warnings or risk-based limits can precede drastic state transitions.

## 16. Monitoring and distinguishing success from failure

Tracking each stage reveals whether policy reduces risk or strands users out of their accounts.

| Metric | Meaning |
| --- | --- |
| `forced_change_required_total` by reason/incident | How many accounts were flagged, and from which evidence source |
| `forced_change_completed_total` | How many accounts actually committed a new verifier |
| `time_to_rotation` | Time elapsed from flagging to valid password replacement |
| `recovery_failure_rate` | Share of users ineligible for or hitting recovery errors |
| `MFA_step_up_failure_rate` | Potential takeover attempts or UX/infra friction |
| `auth_epoch_mismatch` and `revocation_lag` | Whether stale tokens/sessions are actually blocked |
| `CAS_conflict_rate` | Concurrent change/reset contention or retry bugs |
| `password_blocklist_rejected_count` | New candidates blocked for being common/breached |
| KDF p95/p99, worker count, RAM, CPU | Whether forced rotation is overloading infrastructure |
| Helpdesk case count and resolution time | Need for backup recovery options |
| False-restriction rate on legitimate users | Whether detection signals or policies are overly broad |

**Use only sanitized metadata in metrics/logs**: never record old passwords, new passwords, full verifiers, recovery tokens, OTPs, or peppers. Even non-secret algorithm/cost fields need not be logged widely alongside account IDs unnecessarily.

Never treat “number of emails sent” as proof that accounts are safe. **Only when the new verifier commits, the grant is consumed, account state updates, and session controls take effect** has recovery reached a meaningful milestone.

## 17. Common mistakes

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Forcing everyone to rotate every 90 days with no leak evidence | Adds friction and encourages predictable password patterns | Force changes on compromise evidence or justified policy |
| Only rehashing the same old password after a breach | Secret stays identical; attacker still knows it | Require a **new password** checked against the blocklist |
| Letting a matching old password authorize setting a new one immediately | Attacker may also hold the breached password | Require independent authentication/step-up or safe recovery |
| Forcing a change while still issuing full-access tokens | Easy to bypass enforcement via APIs/refresh tokens | Enforce restricted contexts and backend state checks |
| Clearing the forced-change flag on successful login | Exposed password remains usable | Clear flag only on valid credential-change commit |
| Clearing cookies only on the current device | Old sessions/tokens on other devices stay valid | Enforce architecture-wide revocation/`auth_epoch` |
| Emailing temporary passwords | Creates fresh plaintext passwords and phishing surfaces | Issue single-use tokens/grants so users choose passwords directly |
| Storing plaintext reset tokens in DB/logs | Stolen tokens can be replayed | Use high-entropy tokens stored as digests/HMACs, TTLs, and atomic consumption |
| Tweaking cost/algorithm on an old hash to “rotate” | Does not create a verifier for a new password | Hash a brand-new password with a fresh salt |
| Believing range-query SHA-1 is a password storage method | Fast hashes fail against offline guessing | SHA-1 is strictly a lookup tag; verifiers use dedicated KDFs |
| Setting forced-change flags from unverified anonymous requests | Enables targeted lockout DoS | Only allow vetted/evidenced security signals |
| Asserting every password was cracked when a verifier DB leaks | Hash copy alone does not prove plaintext recovery | Assess offline risk and communicate accurately |
| Queuing new passwords in plaintext to hash when load drops | Creates an exposable plaintext queue | Hash within trusted boundary with bounded concurrency |
| Lacking CAS when resets and changes race | Stale flows overwrite new passwords or clear newer alerts | Transactions + `credential_version` + event IDs |
| Forgetting recovery paths for users who lost email/MFA | Legitimate owners get permanently stranded | Assurance-matched recovery without bypassing MFA |

## 18. Real-world scenarios

### Scenario A — Password matches blocklist at registration

A user enters a common, known-breached password. No account exists yet to flag.

**Handling:** reject the candidate and ask for another password. Never store plaintext, never create a verifier for the rejected value, and never claim the account was hacked.

### Scenario B — Active password has breach evidence

The system confirms an active password belongs to a breached set and requires rotation per policy.

**Handling:** apply a restricted state from an authorized security source, require independent verification or proper recovery, replace with a new non-blocklisted password, and revoke risky sessions.

### Scenario C — Copy of password DB is stolen

The DB stores Argon2id hashes with evaluated salts and work factors. There is no proof plaintext passwords were cracked.

**Handling:** assess the incident, leak vector, costs, user factors, login activity, and enforcement scope. A broad reset may be warranted by risk, while avoiding unsupported claims that every password was cracked.

### Scenario D — Attacker knows old password; owner holds a security key

An attacker signs in with a breached password and tries to change it immediately. Policy requires a backup security key.

**Handling:** deny password change from the old password alone. Only someone completing step-up via the independent factor receives the restricted change grant; notify and monitor for MFA bypass attempts.

### Scenario E — User lost both email and MFA

An account is flagged for forced change, yet the owner no longer controls familiar reset channels.

**Handling:** use recovery codes/backup factors or enhanced identity proofing with prior account bindings if supported by policy. Lacking sufficient evidence, never downgrade to guessable KBA just to clear the flag.

### Scenario F — Two overlapping security events

Event E1 flags a password change. The user opens the change page; E2 then detects a newer threat and updates account state.

**Handling:** the change transaction from E1's grant must verify `required_event_id` and `credential_version`. Since E2 updated state, the stale request must not clear the flag; require re-verification per policy.

### Scenario G — Password changed successfully, yet old refresh tokens still work

The DB holds the new verifier and the user gets a notice, yet an app on a stolen device keeps calling the refresh API.

**Handling:** backend refresh and API layers must check `auth_epoch`/revocation state; monitor lag, ensure outbox/retry reliability, and confirm revocation takes effect before promising all sessions are signed out.

### Scenario H — Alert emails exploited for phishing

Attackers send fake emails claiming “your password was breached, click here to re-enter your password.”

**Handling:** official notices instruct users to **open the official app or website themselves** and never request passwords/OTPs by email. Provide an in-app trusted verification view.

### Scenario I — System contains passkey-only accounts

An incident response mandates “every account must change its password,” affecting accounts with no password credential.

**Handling:** segment by authenticator type and real blast radius; never invent password credentials or lock passkey-only accounts using password-specific flags.

### Scenario J — New password merely appends an exclamation mark

A user switches from a breached password to a nearly identical variant that may still sit on breached lists.

**Handling:** screen candidates against blocklists/strength rules and encourage password managers with unique passwords. Never let rehashing the old password satisfy rotation.

## 19. Implementation checklist

| Question | Passing criteria |
| --- | --- |
| Distinguish compromise-driven forced change from periodic rotation? | Enforce only on justified events/policies |
| Distinguish breached candidate password from compromised account? | Candidate-blocking rules stay separate from account flagging |
| Check blocklists without sending plaintext externally? | Local blocklist or privacy-reviewed range query |
| Block full access while `password_change_required=true`? | Backend and refresh APIs verify state/epoch |
| Scope restricted contexts/grants strictly to password change? | Short TTL, narrow scope, no app-level privileges |
| Require independent proof when current password is breached? | Step-up/MFA, passkey, or risk-based recovery |
| Provide paths for users who lost email/MFA? | No automatic fail-open; proper escalation/recovery |
| Verify new password differs from old and is unbreached? | Verify old correctly plus privacy-safe blocklist check |
| Hash anew on server with fresh salt and proper cost? | Argon2id/scrypt/bcrypt/PBKDF2 per policy |
| Update flag, verifier, version, and grant atomically? | CAS, event ID, transaction, and row-count check |
| Prevent login lazy rehashing from clearing forced-change flags? | Lazy rehash never counts as password change |
| Revoke sessions/refresh tokens and review API keys? | Clear revocation policy and measured effective lag |
| Defend against account enumeration and targeted lockouts? | Only authorized security service sets flags; generic responses |
| Enforce rate limits before KDF and cap concurrent resets? | Prevent unbounded CPU/RAM exhaustion under spam |
| Craft notices that discourage clicking phishing links? | Direct users to official channels; never ask for passwords/OTPs |
| Exclude passwords, full hashes, and tokens from logs/audits? | Only event codes, authorized sources, and safe statuses |
| Prepare bulk-rollout procedures for major incidents? | Risk prioritization, capacity testing, and non-MFA user paths |
| Evaluate false positives and recoverability? | Avoid indefinite false lockouts; provide support channels |

### Suggested test cases

```text
01. New password in blocklist -> REJECT before hashing.
02. New password differs from old, meets policy -> fresh verifier, fresh salt.
03. New password equals old -> REJECT even though fresh salt yields a new hash.
04. Flagged account, old password valid -> NO full access.
05. Flagged account, missing independent proof -> NO change permitted.
06. Proof/grant mismatched to account/purpose -> REJECT.
07. Expired or already-consumed grant -> REJECT.
08. Two concurrent requests sharing one grant -> at most one transaction commits.
09. Event ID changes mid-flow -> stale request does not clear flag.
10. Concurrent login lazy rehash during forced change -> does not clear flag or overwrite.
11. Malformed/oversized candidate password -> bounded before KDF.
12. Abnormal verifier cost -> fail closed before KDF.
13. Successful change -> credential_version and auth_epoch increment.
14. Old refresh token -> blocked by revocation checks.
15. Redis/rate-limiter outage -> graceful degradation without unbounded fail-open.
16. User lost MFA/email -> routed to recovery, never bypassed via breached password.
17. Reset on non-existent account -> zero leakage in response.
18. Passkey-only account -> unaffected by meaningless password flags.
19. Logs/analytics/emails -> contain no passwords, verifiers, or reset tokens.
20. DB commit failure -> never claim change succeeded or clear flag.
21. Event from unauthorized source -> cannot flag accounts.
22. Bulk forced change -> track p95/p99, CPU/RAM, and recovery volume.
```

## 20. Summary

- **Force password changes based on evidence of breached passwords or account compromise**, not arbitrary calendar schedules. Separate blocking a leaked candidate from flagging an existing account.
- **Never just rehash the old password.** Breached passwords must be replaced with a new secret absent from blocklists and hashed via a salted, cost-configured password KDF.
- **A breached password is no longer sufficient standalone proof to authorize changing passwords.** Require MFA/passkey/step-up or strong recovery per your threat model.
- **Backends must block full access and refresh tokens** while an account requires rotation, issuing restricted contexts/grants solely for recovery steps.
- **Update password verifiers, enforcement flags, versions, and single-use grants atomically via transactions/CAS.** Never let stale requests clear newer incident flags or let lazy rehashing overwrite newly changed passwords.
- **Revoke risky sessions/tokens and use phishing-resistant messaging**, monitoring revocation lag, false positives, KDF load, and stranded-user recovery.
- **Rate limiting protects online paths; Argon2id, scrypt, bcrypt, and PBKDF2 protect verifiers against offline guessing.** Neither layer replaces the other during incident response.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): checking common/breached passwords, authenticator compromise risk, and authentication lifecycle.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDFs, salts, work factors, upgrades/rehashing, and verifier protection.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): generic error messages, MFA, online guessing defenses, and re-authentication for sensitive actions.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): recovery tokens, anti-enumeration, single-use rules, and secure password resets.
- [OWASP — Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): credential-stuffing prevention, automation detection, and layered mitigations.
- [Have I Been Pwned — Pwned Passwords API](https://haveibeenpwned.com/API/v3#PwnedPasswords): hash-prefix range lookup model for checking breached-password datasets.
