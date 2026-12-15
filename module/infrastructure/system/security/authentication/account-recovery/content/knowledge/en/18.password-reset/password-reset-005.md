# Password History Enforcement in the Password Reset Flow

## 1. What Does Password History Protect?

**Password history enforcement** is checking and preventing a new password from matching passwords that still fall within the historical window where policy prohibits reuse. In the **Password Reset** chapter, this check must be present in the password reset flow, not only on the signed-in change-password screen.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, users may need recovery when losing a password, MFA, passkey, or authentication device. If the system allows a reset using appropriate proof yet immediately accepts the very password that was recently compromised, the recovery process may fail to eliminate a secret already known to an adversary.

For example, Huy discovers his old password was leaked and sets a new password. Later, Huy forgets the new password, opens the recovery flow, and enters the leaked password again because it is easy to remember. If the reset flow skips history checks, the system could accept the exact secret it needed to keep out.

Password history has a finite protection scope:

- Prevents reuse across the number of changes or time span for which policy actually retains verification data.
- Does not automatically detect every password leaked elsewhere.
- Does not prevent every minor variation similar to an old password.
- Does not replace recovery proof, password quality policy, abuse prevention, or session revocation.
- Does not require the system to force periodic password rotation. A policy requiring password change and a policy prohibiting reuse are two distinct decisions.

A good design must both verify accurately and limit the number of retained verification secrets. Retaining infinite history can amplify harm in a data breach without delivering a clearly defined commensurate benefit.

## 2. Defining the Reuse-Prohibited Scope Precisely

### 2.1. "Do Not Reuse Three Passwords" Can Be Interpreted Two Ways

One team may interpret it as the current password plus two prior passwords. Another team may interpret it as the current password plus three prior passwords. The two interpretations lead to different check outcomes and numbers of stored records.

In this lesson, the illustrative rule is defined explicitly:

```text
N = number of prior passwords to retain, excluding the current password.

The new password must not match:
    1. The current password.
    2. Up to N prior passwords still within policy scope.
```

`N = 3` is only an example for explanation, not a recommended configuration for every product. If policy sets `N = 0`, disallowing resetting to the current password itself remains a separate condition in this lesson's design.

Suppose symbols `P1`, `P2`, ... represent distinct secrets, not actual sample password strings:

| State | Current Password | History Retained with N = 3 | Prohibited Set |
|---|---|---|---|
| After setting P3 | P3 | P2, P1 | P3, P2, P1 |
| After setting P4 | P4 | P3, P2, P1 | P4, P3, P2, P1 |
| After setting P5 | P5 | P4, P3, P2 | P5, P4, P3, P2 |

In the final state, `P1` is no longer blocked by this counting rule alone. It may still be rejected by another condition, such as a policy against known-compromised passwords. Never describe a finite window as remembering every password a user has ever had.

### 2.2. If Using a Time Window, Define the Starting Point

A time-based rule must specify whether it is measured from when the password was set or when it ceased to be the current password. Never arbitrarily use the last sign-in timestamp and treat it as the password-change time.

If combining count and time, specify the combining operator explicitly. "Prohibited if within the last N changes **or** within W days since retirement" differs from a condition joined by **and**. Under **or**, records beyond N cannot all be purged if some still lie within the W-day window.

The main algorithms in this lesson use a count-based window to keep examples consistent. A product's pruning procedure must match its actual rule, rather than blindly copying a record-count cap onto a different time-based policy.

## 3. History Must Not Weaken Remaining Protection Layers

Resetting a password remains a sensitive action. Before checking history, the server must have grounds to permit the requester into this step. Never create a public API allowing anyone to ask "was this string ever that account's password?".

Distinguish three questions:

1. Does the requester have sufficient authority to reset this exact credential?
2. Does the new password meet applicable conditions, including history?
3. At write time, are the authority and check results still valid?

A password passing history does not prove the submitter is the account owner. Conversely, someone holding a valid reset token must still obey current password policy.

For SSO-only or passkey-only accounts, the application must not create a local password just to run history checks. Determine which service has authority over passwords and whether that method is allowed to exist at all.

History should also never be cross-checked across accounts using a shared password store. The scope in this lesson is one credential of one principal within its proper management domain. Matching secrets across different users changes the privacy model and opens additional data-linkage risks.

## 4. Storage Model: Store Verifiers, Never Plaintext Passwords

### 4.1. Each Record Must Self-Describe How to Verify

The system needs to store enough metadata to verify a password using the exact processing applied when the record was created:

| Field | Role |
|---|---|
| `credential_id`, `account_id`, `tenant_id` if applicable | Binds to the exact principal scope |
| `secret_version` | Version of the password secret, incremented when the password actually changes |
| `encoded_verifier` | Verification value containing or referencing algorithm, parameters, salt, and derived output |
| `input_processing_version` | Identifies the input-processing rule used |
| `pepper_key_id` if applicable | Identifies an additional secret key needed for verification |
| `password_set_at` | Timestamp when that secret was set |
| `retired_at` in history | Timestamp when the secret ceased to be the current password |
| `password_change_id` or equivalent key | Prevents duplicate storage of the same change event |

A conceptual model:

```text
password_credential:
  credential_id
  current_encoded_verifier
  input_processing_version
  pepper_key_id
  secret_version
  history_revision
  password_set_at

password_history:
  credential_id
  prior_secret_version
  encoded_verifier
  input_processing_version
  pepper_key_id
  password_set_at
  retired_at
  password_change_id
```

Each new password is derived with an appropriate password-hashing mechanism, with a unique salt and managed parameters. Never store plaintext passwords or reversible ciphertext just for future history comparisons.

When the current password moves into history, its existing verifier and metadata can be archived directly. Knowing the old plaintext password is not needed for this. History records must be access-controlled like credential data, not like ordinary logs.

### 4.2. Secret Version Differs from Storage Version

If a user signs in successfully and the system upgrades the hashing parameters of the current password, the secret did not change. Never create a new history entry merely for changing the salt or raising derivation cost.

A `storage_revision` or equivalent mechanism may be needed to coordinate storage upgrades. Its role differs from `secret_version`. Separating the two prevents an algorithm upgrade from accidentally consuming a history slot or skewing "recently changed password" rules.

## 5. Reuse Cannot Be Detected by Comparing Two Fresh Hashes

### 5.1. Salts Cause the Same Password to Produce Different Stored Values

The following pseudocode is conceptually wrong:

```text
newHash = hashWithFreshSalt(candidatePassword)

if newHash == currentHash or newHash in historicalHashes:
    rejectAsReused()
```

With different salts, the same password normally produces different stored outputs. Two hash strings being unequal does not prove two passwords differ.

Never fix this by removing salts or using one fixed fast hash across all passwords. That weakens data protection in a breach and can enable password correlation across records.

### 5.2. Run the Verify Function Against Each Verifier

The principled approach is:

```text
for record in [currentCredential] + relevantHistory:
    result = verifyCandidateUsingRecordScheme(candidatePassword, record)

    if result == MATCH:
        rejectAsReused()
    if result == ERROR:
        stopWithoutChangingPassword()

acceptHistoryCheckOnlyIfAllResultsAreNO_MATCH()
```

The verification function reads the salt, algorithm, parameters, and required metadata from each record. Never derive one single value and equality-compare it across a history containing different salts and configurations.

An `ERROR` outcome must be distinguished from `NO_MATCH`. A missing pepper key, unsupported algorithm, or corrupted record does not mean the new password was never used.

Verification libraries should handle sensitive comparisons appropriately. However, an internal comparison being constant-time does not mean an entire endpoint performing multiple verifications will automatically have uniform timing.

### 5.3. Do Not Store Fast Fingerprints as an Arbitrary Shortcut

An unkeyed fast hash of a password can become an easier offline cracking target than the slowly derived verifiers themselves. Never add one just to speed up history lookups without evaluating the consequences.

Even a keyed fingerprint needs its own model for account scoping, key protection, data linkability, and key rotation. It does not replace proper password storage. The baseline design in this lesson does not require this extra secret index layer.

## 6. Input Processing and Compatibility with Older History

### 6.1. Do Not Transform Passwords Like Ordinary Text Fields

Do not automatically `trim`, lowercase the whole string, strip Vietnamese diacritics, or collapse whitespace in the reset flow unless that is an input rule designed and applied consistently for passwords.

If a Unicode-processing rule is applied, it needs a clear definition and version across setting, signing in, and history checking. Never let the UI and server use two different rules and store a value the user cannot reproduce.

Character length and byte length are also not the same. Understand input-handling and library limits; never silently truncate strings and treat the remainder as the full password.

### 6.2. History Must Be Checked Using How Each Record Originally Accepted Input

An older system may have processed inputs differently from the new system. Applying only the new processing to all old records can miss a password the old record would have accepted.

For instance, if an older mechanism discarded part of the input, multiple strings may verify as the same secret. In that case, the system cannot infer from the hash which exact original string the user typed. Actual history represents the equivalence class of inputs accepted by the old mechanism, not a recoverable plaintext record.

This may cause some candidates to be rejected even when the user considers them different. A compatibility policy and clear messaging are needed, without pretending the system knows exact historical plaintext passwords.

### 6.3. Never Silently Skip Unverifiable Records

If an old key is missing or a record is corrupted, fail safely and route to an appropriate incident workflow. Never turn an error outcome into "no match" to let the reset continue.

If the organization decides to retire part of history due to a technical migration, that is an approved, traceable policy change with documented protective limits. It should never happen accidentally because a library call threw an exception.

## 7. Placing History Checks Correctly in the Recovery Flow

A sensible ordering of responsibilities:

1. Validate the request and apply initial resource limits.
2. Preliminarily verify the token or recovery grant and target principal.
3. Evaluate reset eligibility, proof scope, and applicable holds.
4. Check the new password policy, including authoritative history.
5. Re-check authority, state, and consistency right before writing.
6. Write the new password, history, token validity, and session changes within an appropriate atomic boundary.

Never batch-check history hashes for someone lacking suitable proof merely because they know an email address. Expensive derivations and responses can leak information about prior passwords.

### 7.1. Responses Must Not Reveal Which Record Matched

Once authorized to enter the password-setting step, the UI may inform the user that the candidate does not satisfy the reuse policy. There is no need to disclose which month's password it matched, at what position, or prior to which incident.

Never return history details during the public reset-request step. Never send hashes or verifier data to the browser for client-side checking.

### 7.2. Rejecting a Candidate and Consuming a Token Are Two Different Decisions

One UI choice is not immediately consuming the reset token when a user enters a password failing policy, allowing them to correct it. If choosing this approach, strictly limit candidate-check attempts within the recovery session and per account.

An unexpired token must not become unlimited permission to probe whether strings were ever old passwords. Rejections due to history must also fall under abuse-prevention limits, not just invalid-token counts.

Conversely, consuming the token on every input error can force users to restart repeatedly. Policy must be designed explicitly with recoverable limits, rather than accidentally choosing one behavior via exception handling.

## 8. Checking and Writing Must Stay Consistent Across Concurrent Requests

### 8.1. Time-of-Check to Time-of-Use Vulnerability

Suppose request A reads the current password and history and concludes the candidate is valid. While A is deriving the new hash, request B changes the password and updates history. If A still writes based on its stale check, it decided against a secret set that is no longer the one requiring validation.

Locks or version checks must cover the relationship between verification results and written data. Adding a single `if` statement calling a history-check function at the start of the request is not enough.

### 8.2. Two Common Organization Patterns

| Pattern | Strength | What Must Be Handled |
|---|---|---|
| Hold locks while reading and verifying all history | Clear consistency boundary | Holds locks across multiple expensive derivations; must evaluate latency and overload |
| Verify outside locks on a snapshot, then check versions at commit | Reduces lock duration | Must detect every change invalidating the result and re-verify when needed |

Neither pattern is automatically correct by name alone. This lesson's illustrative algorithm uses the second pattern.

The snapshot must include values sufficient to determine whether the result remains usable, such as:

```text
snapshot:
  account_security_version
  credential_id
  secret_version
  history_revision
  effective_history_policy_version
  current_verifier_and_metadata
  relevant_history_verifiers_and_metadata
```

Changes that can alter the conclusion—such as adding or deleting records in scope, changing input rules, or changing policy—must be reflected in the corresponding versioning mechanism. Snapshots stay inside trusted server-side processing; never send them to the client and trust a "checked" flag.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Recovery Service
    participant D as Credential Store
    U->>A: Reset token and new password
    A->>A: Verify proof and abuse limits
    A->>D: Read current and history snapshot
    D-->>A: Verifiers, metadata, and versions
    A->>A: Verify candidate against snapshot
    A->>A: Derive verifier for new password
    A->>D: Begin transaction, lock related state
    A->>D: Re-verify token, eligibility, and versions
    alt Snapshot still valid
        A->>D: Archive old history, update password, consume token
        A->>D: Update versions, revoke per policy, write outbox
        A->>D: Commit
        A-->>U: Completed
    else State changed
        A->>D: Do not write, end transaction
        A-->>U: Request reprocessing against current state
    end
```

## 9. Pseudocode for Enforcement with Snapshots and Transactions

```text
resetPasswordWithHistory(request):
    enforceRequestAndResourceLimits(request)
    proof = precheckResetProof(request.token)
    requireEligibleForPasswordReset(proof)

    snapshot = loadConsistentPasswordAndHistorySnapshot(proof.credentialId)
    validateCandidateAgainstCurrentPasswordPolicy(request.newPassword)

    records = [snapshot.currentCredential] + snapshot.relevantHistory
    for record in records:
        result = verifyWithStoredMetadata(request.newPassword, record)
        if result == MATCH:
            recordBoundedPolicyRejectionWithoutSecrets()
            return PASSWORD_NOT_ALLOWED_BY_HISTORY
        if result == ERROR:
            recordOperationalFailureWithoutSecrets()
            return HISTORY_CHECK_UNAVAILABLE

    candidateVerifier = deriveNewPasswordVerifier(request.newPassword)

    transaction:
        account = lockAccountSecurityState(proof.accountId)
        credential = lockPasswordCredential(proof.credentialId)
        challenge = lockResetChallenge(proof.challengeId)

        requireResetProofStillValid(challenge, request.token)
        requireCurrentResetEligibility(account, credential, challenge)
        requireRelevantVersionsStillMatch(snapshot, account, credential)
        requireCurrentPolicyMatchesCheckedPolicy(snapshot)

        insertPreviousCredentialIntoHistoryOnce(
            credential,
            passwordChangeId = challenge.operationId
        )
        replaceCurrentVerifier(credential, candidateVerifier)
        incrementSecretVersion(credential)
        setPasswordChangedAt(credential, authoritativeServerTime())
        pruneHistoryAccordingToCheckedPolicy(credential)
        incrementHistoryRevision(credential)

        consumeResetChallenge(challenge)
        invalidateOtherResetProofsForOldCredentialVersion(credential)
        applySessionRevocationPolicy(account)
        insertAuditAndSecurityNotificationOutboxWithoutSecrets(account)

    return RESET_COMPLETED_WITHOUT_AUTOMATIC_LOGIN
```

This pseudocode illustrates responsibilities and consistency boundaries. It does not replace a complete token management, password library, or session policy implementation.

`loadConsistentPasswordAndHistorySnapshot` must read a consistent dataset. Reading parts at different times without version verification can produce a snapshot that never represented any real state.

`requireRelevantVersionsStillMatch` must compare conditions affecting history outcomes and reset authority. Other flows modifying credentials, history, or policies must obey compatible coordination rules. A version check not updated by other write paths protects nothing.

If versions changed, never ignore the error and keep writing. Reprocessing can be requested or a bounded retry executed with a fresh snapshot and full checks. Never create an unbounded derivation loop when an account is undergoing continuous changes.

Updating the password, archiving history, pruning history, consuming the token, and writing revocation state must succeed or fail within the designed boundary. Never leave the new password active while the old token can still change it again.

## 10. Concurrency, Resubmission, and Rehash-on-Login

### 10.1. Two Reset Requests on the Same Version

If two tokens were issued for the same `secret_version`, the first successful reset increments that version. The second must be rejected or routed to an appropriate recovery flow, never continuing to write from the stale snapshot.

This protects both tokens and history. Never rely solely on each token individually being single-use, because two distinct tokens can still target the same secret.

### 10.2. Store History Records by Event, Not by Hash String

An appropriate uniqueness constraint can bind `credential_id` with the prior secret version or change ID. Never use matching verifier strings as the uniqueness key to prevent duplicates.

If a commit succeeds while the response is lost, resubmitting must not append another history record or change the password twice. This can be handled via secret-free operation status or returning completion proof per the API contract. Never return plaintext passwords inside a "saved result."

### 10.3. Rehashing Is Not Changing the Password

Upon successful authentication, the system may upgrade the storage scheme of the current password. If the secret and input semantics did not change, do not add a history entry and do not increment the secret version merely for this storage maintenance.

However, hash upgrades still need protection against concurrent overwrites. For instance, a login request verified the old password, and then a reset flow wrote a new password. The login request must not overwrite the current record with the upgraded hash of the old password.

Conditional updates or locks are required to ensure `secret_version` is still the verified version. If it no longer matches, discard that rehash update. This shows how separating secret version from storage version directly protects recovery safety.

## 11. Rapid Cycling to Evade History and Time Policies

### 11.1. A Finite Window Can Be Pushed Out

Under a policy keeping only N prior passwords, multiple successful changes can push a secret out of range. A user or adversary with sufficient password-change access could try cycling back to that secret once the window shifts.

This is not a bug in the verify function. It is a limitation of count-only rules. Policy must assess whether operation rate limits, time windows, or additional recovery controls are needed.

Each reset still requires valid proof against the current version. Never allow one token to perform multiple changes to flush history. Submitting forgot-password requests alone must never shift history; only a committed secret change creates a corresponding event.

### 11.2. Minimum Password Age Can Conflict with Incident Response

A rule requiring "enough elapsed time since the previous change" can curb rapid cycling, yet it can also block someone who just discovered their new password leaked. Never enforce a rigid waiting period across all scenarios without an emergency path.

If incident exceptions exist, they must be granted under policy and logged clearly. Never let the client send `emergency = true` to bypass it. An exception to the waiting period also does not automatically permit returning to a history-prohibited password.

Reset rate limits and minimum password age are different tools. Specify whether they apply to the change-password flow, the reset flow, or both, with concrete consequences for recovering users.

### 11.3. Exact History Does Not Detect Every Variant

A password differing by a few characters will not match the hash of a prior password, even if users consider them nearly identical. Never promise that exact history checks catch every meaningful variation.

Never solve this by storing old passwords in plaintext to measure similarity. If a product has additional quality or compromised-password policies, implement and document their scope separately rather than conflating them with history capabilities.

## 12. Cost, Retention, and Technical Migrations

### 12.1. More Records Means More Verifications

With `m` records to check, approximate cost is the sum of verifying each record plus deriving the new verifier. When records use different algorithms or parameters, you cannot simply take one fixed cost and multiply by count without evaluating actual workload.

This directly impacts the reset flow:

- Cap record count per defined policy and operational capacity.
- Run expensive checks only after appropriate preliminary proof.
- Enforce concurrency, resource, and candidate-attempt limits.
- Measure latency and errors by processing type without putting passwords or verifiers in metric labels.

Stopping early on a match can introduce timing differences; checking all records consumes more resources. Evaluate this within the threat model and protect responses. Never claim the entire endpoint is constant-time solely because it calls a constant-time comparison helper.

### 12.2. Old Verifiers Are Also Sensitive Assets

If an older hash used weaker configuration, an adversary can focus cracking efforts there in a breach. Recovered secrets may still relate to the user or other accounts, even if no longer the current password.

Historical hashes cannot all be upgraded to newer algorithms without the corresponding plaintext passwords. Never retain plaintext passwords to work around this limitation. Retention windows, legacy algorithm support, and migration paths must be managed with clearly stated consequences.

Similarly, retiring a pepper key still needed for history can render records unverifiable. A key-lifecycle plan and handling policy must exist before deleting keys; never let this turn into bypassing history checks during reset.

### 12.3. Increasing History Depth Does Not Recreate Deleted Data

If the system previously kept two passwords and now increases to five, it cannot recover the three already deleted passwords. Record current coverage honestly and let history populate over subsequent changes.

Never synthesize dummy records or claim five passwords were checked when the data does not exist. The same applies to new accounts: having fewer records can be a valid state, distinct from a bug that lost required records.

Reducing depth or shortening retention must coordinate with data-pruning policies. Audits can keep change events per their own retention needs without keeping verifiers indefinitely; event logs do not replace deleted verification data.

## 13. Session Controls and Other Methods After Reset

A new password does not automatically invalidate old cookies or refresh tokens. If recovery policy requires session revocation, revocation state must be updated and enforced at session verification checkpoints.

Never automatically disable MFA or revoke all passkeys merely because the password changed. Users who lost multiple factors need the corresponding recovery workflows; password reset permission is not permission to replace every credential.

The illustrative flow does not automatically sign in after reset. Users sign in under current policy, including MFA if still required. If a product grants a restricted recovery session, retain proof provenance and never escalate privileges merely because a candidate passed history checks.

Security notifications can state that the password just changed and explain how to act if the user did not perform it. Never include passwords, hashes, or history lists in emails. Writing to an outbox inside the same transaction ensures notifications fire only for committed changes; subsequent delivery failures must never resurrect the old secret.

## 14. End-to-End Example: Resetting After Password Compromise

An account has current password `P4` and three history entries `P3`, `P2`, `P1`. The user has completed appropriate recovery proof. Symbols in this example represent secrets only, not sample passwords to use.

1. The user tries `P2`. The service verifies the candidate against verifiers and metadata; the corresponding history record returns `MATCH`. The system rejects the candidate without revealing which position matched, while enforcing defined attempt limits.
2. The user enters `P5`. It matches neither the current password nor the three history entries and satisfies other password conditions.
3. The service derives the new verifier outside lock duration. Before writing, it locks related state and re-checks the token, reset eligibility, and snapshot versions.
4. No concurrent change occurred, so the transaction saves `P4` into history, sets `P5` as current, increments secret and history versions, drops `P1` from the counting window, consumes the token, and records session revocation state per policy.
5. Another token issued for `P4`'s version no longer has authority to set the password. Resubmission does not record `P4` a second time.
6. The user signs back in with `P5` and satisfies remaining factors. If they also lost their MFA device, the system transitions to that factor's recovery flow rather than dropping the requirement.

If at step 3 another request already changed the password or history policy changed, the old verification result must not be used to write. The service must reprocess against current state within allowed resource limits.

This example illustrates that history's value lies not only in finding a matching hash. It depends on checking the right dataset, preserving accurate versions, and committing changes consistently with recovery authority.

## 15. Verification Scenarios and Operational Trail

### 15.1. Behavioral Criteria

| Scenario | Expected Outcome |
|---|---|
| New password matches current password | Rejected under separately defined rule |
| New password matches a history item still in scope | Rejected even if salts and storage algorithms differ |
| Same password re-hashed with a new salt | Not concluded to be a different password merely because hash strings differ |
| Candidate differs from all checked entries | Passes history condition only; must still meet reset eligibility and other policies |
| N = 0 under this lesson's model | Does not check prior passwords, yet still blocks resetting to the current password |
| Account has fewer than N changes so far | Checks existing records; never synthesizes dummy history records |
| No valid reset authority | Endpoint cannot be used as an oracle to probe past passwords |
| Trying many candidates with the same token | Rate-limited per policy, including rejections caused by history |
| A verifier is corrupted or lacks a required key | Verification error is never converted into a non-match result |
| Older record used a different input-processing rule | Uses corresponding metadata and documents compatibility bounds |
| Two requests use the same snapshot and write concurrently | Stale result cannot be used to commit |
| Policy increases depth between check and write | Re-evaluate under effective policy and actually existing data |
| Login rehash runs concurrently with reset | Must not overwrite the new password with the rehashed old password |
| Upgrading hash parameters without changing secret | Does not add a password-change entry to history |
| Transaction fails while saving history or consuming token | Never leaves the new password partially effective |
| Response lost after commit | Does not change password twice or insert duplicate history on retry |
| Time-window combined with count history | Prunes strictly per defined logical operator, not blindly truncating to N |
| Newly set password found compromised during waiting period | Controlled incident path exists without relying on client-sent bypass flags |

These are verification criteria for implementers, not test results from a specific system.

### 15.2. Recording Enough for Operations Without Storing Secrets

Audits can retain operation type, internal principal, change ID, policy version, prior and new secret versions, outcome, reason code, and timestamp. Number of records checked and error types can aid operations if access-controlled appropriately.

Never log new passwords, old passwords, verifiers, salts with digests, pepper keys, reset tokens, or full request bodies. Watch out for exceptions, objects with automatic stringification, and UI session-capture tools.

A complete policy specification must answer: how history is counted, which credential owns the scope, how verification works, when data is pruned, who can handle errors, and what mechanism prevents stale checks from committing writes. Only when those answers are clear does password history become a consistently enforced safeguard in account recovery.
