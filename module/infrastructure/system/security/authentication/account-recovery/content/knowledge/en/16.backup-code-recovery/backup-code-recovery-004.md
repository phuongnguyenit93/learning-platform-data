# Backup code storage — Storing backup codes for account recovery

## 1. Two storage sides, two different types of data

A **backup code** is a pre-issued secret that a user employs when their regular authentication method is no longer available, such as losing a phone with an authenticator app or being unable to use a passkey. Each code is typically accepted only once, per the account's recovery policy.

"Storing backup codes" has two meanings that must be distinguished:

- **User side:** keeping a plaintext copy of the codes that can be read or entered when recovery is needed.
- **Server side:** keeping verification values to validate submitted codes and state to prevent reuse, without needing to recover plaintext codes.

If the server stores plaintext codes to support "view again anytime," a single data breach can immediately provide an MFA bypass. If the user stores codes only on the very phone they are about to lose, they may have no way to read the codes when they need them most. The design must address both problems.

This lesson focuses on where data is stored, what form it takes, and state consistency for codes. These decisions directly affect secure recovery when a password, MFA, passkey, or authentication device is lost.

A valid backup code is proof under policy; it does not automatically authorize every action on an account. For instance, permission to replace an authenticator and permission to change a recovery address may require different conditions.

## 2. Understanding the secrets being stored

Saved backup codes differ from SMS-delivered OTPs and app-based TOTP:

| Secret type | How it is used | Storage implications |
| --- | --- | --- |
| Pre-issued backup code | User keeps it longer-term for use when another factor is lost | Must be stored independently, protected as a recovery secret, and managed as single-use |
| On-demand OTP | Server issues it for a short-lived challenge | Needs verification window, attempt limits, and consumption state |
| TOTP seed | App and server use it to compute multiple codes over time | Regular verifier needs access to the seed; unlike hashing individual backup codes |
| Backup code verifier | Server uses it to validate user-entered codes | Can be stored in one-way form without requiring decryption |

NIST SP 800-63B-4 describes *saved recovery codes* as having at least 64 bits of randomness, kept securely by the user for later use, and stored by the server in hashed form using an appropriate one-way function. The standard also requires invalidating used codes and issuing a replacement code after use. The standard's conditions must be evaluated within their proper scope of application. [NIST SP 800-63B-4, Saved Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b.html#saved-recovery-codes).

This lesson uses an illustrative product model: each set contains multiple independent codes, each containing 128 bits of randomness. The code count and replenishment policy are product choices; do not infer that every standard mandates the same code count or full-set replacement behavior.

Anyone holding the plaintext copy can use it before the account owner does. Backup codes do not prove the submitting device is the original device and do not inherently stop phishing sites from harvesting codes.

## 3. Starting from a storage threat model

| Incident | Data or privilege affected | What the design must prevent |
| --- | --- | --- |
| Backup code table leaked | Verifier values and state | Prevent data readers from immediately reading plaintext or guessing offline easily |
| Logs or monitoring data leaked | Requests, responses, or displayed content | Never turn observability tools into a plaintext code store |
| Phone lost | Authenticator app and code file on the same device | User still has an appropriate independent copy |
| Cloud storage account compromised | Screenshots, notes, or code files | Limit simultaneous exposure of all recovery paths |
| Two requests use the same code | `ACTIVE` state read concurrently | At most one request consumes the code and receives permission to proceed |
| Old database backup restored | State prior to code usage or revocation | Never allow invalidated codes to become usable again |
| Support staff deceived | Reissuance or data export privileges | Never allow exporting old codes or replacing sets based solely on verbal request |

Disk encryption or database backup encryption protects data if physical storage media is stolen. It does not replace storing one-way verifiers: an application authorized to read tables after disk decryption can still read plaintext columns if the system stored them that way.

Restricting table read permissions is also insufficient if plaintext codes appear in audit tables, event queues, or support data exports. The secret's entire path from generation to user storage must be tracked.

## 4. Randomness and formatting before hashing

In the illustrative model, the server draws 16 bytes from a cryptographic random number generator for each code. Sixteen bytes correspond to 128 bits; they can be represented as 32 hex characters split into groups for readability.

Formatting example, not a real code for use:

```text
B7.03.F5A1-7C20-9D44-6E81-2A0B-8F39-C6D2-105E
│  │  └───────────────── 128-bit secret portion ─────────────────┘
│  └── code index within set, not counted toward secret entropy
└───── set lookup label, not authentication proof
```

The labels `B7` and `03` help the server select the verification record once the account is identified. They can be non-secret and must not be counted as randomness protecting the code. Visible string length does not equal strength if many characters are merely labels or separators.

Never generate codes from timestamps, phone numbers, account IDs, or sequential counters. Base64, hex, and grouping styles are representation encodings and add no randomness.

A canonical form must be defined before storing or verifying. For the hex example, lowercase letters may be converted to uppercase and explicitly defined group hyphens removed. Then require exactly 32 ASCII characters in `0-9A-F` for the secret portion.

Do not apply the same rule to every format. A case-sensitive Base64URL code must not be converted entirely to uppercase. Do not strip arbitrary unexpected characters as an "auto-fix" for input, as that can collapse distinct inputs into the same code unexpectedly.

If `m` independent codes are simultaneously accepted for an account and each has `b` bits of randomness, the probability of a single guess hitting any code is approximately `m / 2^b` when `m` is small relative to the code space. Rate limits remain necessary to stop abuse, and a long hash cannot compensate for a secret portion that is too short.

## 5. What should the server store?

### Store one-way verifiers per code

A conservative option is using a key derivation function intended for verifiable secrets, with a per-code salt and server-approved parameters:

```text
canonicalSecret = normalizeAccordingToFormat(userSecret)
salt            = randomBytes(16)
verifier        = KDF(canonicalSecret, salt, approvedParameters)
```

An example KDF could be PBKDF2-HMAC-SHA256 or an alternative suited to system requirements. When selecting algorithms and parameters, consider cryptographic policy, verification resources, and abuse resistance; never accept algorithm names or iteration counts directly from a user request.

The salt is stored alongside the verifier. Salt is not secret; it separates verifications and limits the benefit of precomputation. For low-entropy codes, adding a salt and using a fast hash does not make the guessing space large. OWASP explains the distinct roles of salts and peppers in secret storage. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#salting).

With sufficiently strong random codes, entropy plays the key role in resisting offline guessing. A KDF does not add entropy, but provides a consistent storage policy, especially when the system must support or migrate legacy formats. When adhering to a specific standard, the algorithm and parameters must meet that standard; a function name in an example does not by itself prove compliance.

### Distinguishing protection layers

| Mechanism | Primary protection | Limitations |
| --- | --- | --- |
| Plaintext storage | Convenient for reading back | Anyone reading the data immediately obtains usable secrets |
| Reversible code encryption | Protects against those without the decryption key | Applications or key holders can still retrieve codes; unnecessary when only verifying |
| KDF with per-code salt | Stores one-way verifiers and raises guessing cost | Does not stop use of plaintext stolen from the user side |
| Pepper or HMAC with separate key | Adds a barrier if only the database is leaked | Depends on key protection and lifecycle; does not replace online attempt limits |
| Disk and backup encryption | Protects storage media | Does not replace column design and application access controls |

A pepper is an optional additional layer that must be thoroughly designed. Never store a pepper right next to the hash and treat it as an independent secret layer. If using a separate key, store the key version, have a key rotation plan, and define how the system responds if the key becomes unavailable.

Issued codes whose plaintext is no longer held generally cannot be re-hashed under a new policy unless the user re-enters them. Thus, algorithm upgrades may require supporting old verifier versions for a limited window or requiring issuance of a new batch. Never claim to have "upgraded all hashes" merely by changing an algorithm label in the data.

## 6. Data model: verifiers paired with state

A structure comprising code sets and individual codes supports replacement, consumption, and revocation management:

```text
BackupCodeSet
  id, tenantId, accountId
  generation, lookupLabel
  state, createdAt, activatedAt, revokedAt
  formatVersion, storagePolicyVersion

BackupCode
  id, setId, lookupIndex
  algorithm, algorithmParameters, salt, verifier
  state, createdAt, usedAt, revokedAt
  usedByRecoveryAttemptId
  version
```

Conditions to check do not stop at matching a hash:

```text
matching tenant and account
code set belongs to an allowed generation
code set is ACTIVE
code is ACTIVE and unconsumed
expiration policy, if any, is still satisfied
attempt budget and recovery conditions still pass
```

Each code needs its own salt. Never store a single string containing the entire plaintext set encrypted together just so the UI can display it again.

Unique constraints should exist for the lookup label within the required scope and for the code index within a set. When a product allows only one active set, enforce that with constraints or transactions rather than UI-only checks.

A code can pass through this lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Generate and store verifiers
    PENDING --> ACTIVE: Activate code set
    PENDING --> REVOKED: Cancel or replace pending set
    ACTIVE --> USED: Verify and consume atomically
    ACTIVE --> REVOKED: Set replaced or leak detected
    ACTIVE --> EXPIRED: If policy has expiration
```

In this model, `USED`, `REVOKED`, and `EXPIRED` never transition back to `ACTIVE`. A set's revoked status must also invalidate every code inside it, even if a child row still shows `ACTIVE` because it was not updated individually.

Information such as remaining code count or most recent issuance date may be provided on the security page after authorization checks. Public APIs must not return those details for strangers to probe accounts or recovery readiness.

## 7. Display plaintext only at issuance time

Issuing or replacing a code set is a sensitive operation. Users need re-authentication or an appropriate recovery privilege, not merely an open session. OWASP treats changing authentication factors as high-risk and recommends re-verifying authorization for changes. [OWASP MFA Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

An issuance flow may work as follows:

1. The server verifies code-issuance authorization for the right account and purpose.
2. Generate random codes in memory, normalize them, and create individual verifiers.
3. Store the pending set and verifiers without storing the plaintext code list.
4. Return plaintext codes once over HTTPS to the authorized session, with explicit print or download options.
5. Activate the new set per product workflow and consistently revoke the prior set.
6. Send a notification that the code set was replaced, without including the codes in the message.

Distinguish between a user clicking "I have saved these" and the system proving they hold a safe copy. A checkbox only records user confirmation; it does not guarantee a printout won't be lost or a downloaded file is encrypted.

If keeping the old set active while a new set is pending, limit the number of pending sets and their expiration window. Once the new set is activated, old codes must never remain usable merely because old records still exist in the database. If the old set is suspected compromised, revocation may need to happen earlier while preserving an appropriate recovery flow for the account owner.

### What if the response containing codes is lost?

Because the server retains only one-way verifiers, it cannot redisplay those old codes from hashes. Users can be allowed to request a new set after authorization checks, revoking the prior pending set and updating the generation accordingly.

Do not solve retries by accidentally saving the entire response containing codes into a long-lived idempotency store. Idempotency can return the created status and instructions to reissue per policy; it does not obligate the system to retain plaintext codes for replay.

If a product intentionally designs a short-lived secret response replay mechanism, that is a separate secret store requiring encryption, access controls, expiration, and deletion that must be explicitly evaluated. Never treat response caches as non-sensitive data. The simple model in this lesson does not use such a plaintext replay store.

The display screen must restrict caching, analytics, session replay tools, and third-party resources. Print or download mechanisms must come from explicit user actions; security notifications state only the event, without containing codes.

## 8. Where should users keep their plaintext copy?

No storage location suits everyone universally. The two primary criteria are **hard for others to obtain** and **still accessible if the primary factor is lost**.

| Storage location | Benefits | Considerations |
| --- | --- | --- |
| Printout or written note in safe storage | Independent of phone and cloud accounts | Risk of reading, misplacement, fire, or damage; managing copies and old versions |
| Encrypted password manager | Easy to organize and access-controlled | Must still have a way to unlock the vault if the device or MFA needing recovery is lost |
| Encrypted file with independent unlock | Can create deliberate backups | Requires managing keys, copies, reading devices, and recoverability |
| Auto-synced screenshots | Easy to create and find | Can leak via photo galleries, cloud accounts, shared devices, or long-lived copies |
| Unprotected email or notes | Convenient | Easily compromised alongside recovery channels or other synced data |
| Saved only on the phone with the authenticator | Minimal effort | Losing the device can lose both the primary factor and the backup copy |

A helpful test is asking: "If I lose my phone right now, can I still read these codes without needing the authenticator on that phone?"

If storing codes in a password manager, understand the risk model. Keeping passwords and backup codes in the same vault is convenient, yet anyone who compromises vault access gets both. The vault must also avoid a dependency loop where unlocking it requires the very factor that was lost without an alternative path.

More than one copy may be kept against data loss, but each extra copy opens another potential leak location. Create only as many copies as needed, track where they are, and replace or destroy copies containing revoked code sets.

Never put codes into repositories, issues, shared documents, or support messages. Support staff do not need to know codes to explain how to use them. Users should enter codes only on the official site or app within a recovery flow they initiated.

After using a code, users can mark it as used on their saved copy to avoid re-entering it by mistake. However, the server must still enforce single-use; crossing off paper is not a system security control.

## 9. Java illustration for storing verifiers

The following snippet targets Java 17 or later. It illustrates generating a 128-bit secret portion, creating a salt, and deriving a verifier. Iteration counts must come from reviewed server configuration, never from the request.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.HexFormat;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class BackupCodeStorageExample {
    private final SecureRandom random = new SecureRandom();

    public String newCanonicalSecret() {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return HexFormat.of().withUpperCase().formatHex(bytes);
    }

    public byte[] newSalt() {
        byte[] salt = new byte[16];
        random.nextBytes(salt);
        return salt;
    }

    public byte[] deriveVerifier(
            char[] canonicalSecret,
            byte[] salt,
            int approvedIterations) throws GeneralSecurityException {
        if (approvedIterations <= 0 || salt.length != 16) {
            throw new IllegalArgumentException("Invalid storage parameters");
        }

        PBEKeySpec spec = new PBEKeySpec(
                canonicalSecret, salt, approvedIterations, 256);
        try {
            return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
                    .generateSecret(spec)
                    .getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    public boolean sameVerifier(byte[] stored, byte[] candidate) {
        return MessageDigest.isEqual(stored, candidate);
    }
}
```

A 256-bit KDF output does not turn a 128-bit secret portion into a 256-bit secret. Checking `approvedIterations > 0` in the example is only basic input validation; real systems must check parameters against policy versions and permitted cost levels. A single iteration is not a reasonable protective configuration.

Normalization and input length limits must happen before expensive derivation. `sameVerifier` does not check whether the code is already used, the set is revoked, or the caller is authorized. Nor does the snippet create a code consumption transaction.

`PBEKeySpec.clearPassword()` clears the copy inside that object; it does not guarantee every copy of the code has vanished from JVM memory. `String` objects, request buffers, and responses may still retain data. Minimize plaintext lifetime, avoid logging, and clear temporary char arrays when no longer needed, within the limits of the memory-managed runtime.

## 10. Single-use state must be persisted atomically

Storing hashes well while updating state improperly still lets the same code open multiple recovery flows. A common bug is reading `ACTIVE`, verifying the code, issuing a token, and only then marking `USED`.

One possible approach is:

```text
redeemBackupCode(flowCredential, submittedCode):
    check flow binding, format, and request-source rate limits
    determine account and tenant from server context
    parse set label, index, and secret portion per formatVersion
    fetch exact verifier record within account scope
    apply anti-guessing policy and KDF resource limits
    compute candidateVerifier using stored, approved salt and parameters

    begin transaction
    lock account, code set, and code state in consistent order
    reconfirm version and data used for verification
    verify set is ACTIVE, right generation, code unused and unrevoked
    recheck flow authorization and recovery policy

    if verifier does not match:
        increment and persist failure counter before returning error
        do not grant continuation privilege

    transition code ACTIVE → USED
    record usedAt and recoveryAttemptId
    create properly scoped recovery grant in the same transaction
    persist notification event without codes
    commit
    return committed grant
```

When the KDF runs outside the transaction to avoid holding locks for long, recheck that the record, algorithm, salt, verifier, generation, and state did not change before updating. If the code set was revoked while the KDF ran, the computed result must not override the revocation decision.

Conditional updates or appropriate locking can ensure only one request wins. Continuation privileges must never be issued if the state-change operation fails. Nodes should not verify consumption state from a lagged replica and independently grant access.

If commit succeeds but the response is lost, a retried request must not re-consume a code or issue an extra privilege. The system may return the saved result for the same request and flow binding under an explicitly designed idempotency mechanism.

Per-account attempt budgets must persist beyond a single form open, so restarting a flow does not reset code-guessing capacity. Source limits and concurrent KDF task counts must also be controlled so the endpoint cannot become a resource-exhaustion vector.

## 11. Database backups must not resurrect codes

This is an easily overlooked storage risk. Consider the timeline:

```text
08:00  Snapshot records code C as still ACTIVE in generation 7.
09:00  User redeems C; system records USED.
10:00  User replaces code set; generation 7 is revoked.
11:00  Data incident; snapshot from 08:00 is restored.
```

If the system fully trusts the restored snapshot, C appears `ACTIVE` again. The fact that the snapshot holds only hashes does not stop someone holding plaintext C from reusing it.

Data requiring reconciliation after restore includes used code states, revocation events, allowed set generations, and issued recovery grants. Simply adding a `generation` column is insufficient if that column itself rolls back to its old value with the snapshot.

Two design directions can be considered:

- Restore and reconcile against an authoritative source of consumption or revocation state that is isolated from the same rollback and has completeness guarantees.
- If current state cannot be proven, temporarily disable usage of code sets from restored data, then reissue through another appropriate authentication or recovery method.

An ordinary audit log only helps if it has complete events, integrity, and the ability to detect missing segments. Do not treat a fragmented log or unreliably recorded events as a complete revocation source.

Recovery procedures should block related endpoints until security state reconciliation completes. Never reopen the service first and hope a background job will soon re-revoke already-used codes.

Data backups still require encryption, reader access controls, key management, retention limits, and restore testing. When deleting used verifiers under retention policies, non-secret tombstones may still be needed to prevent re-accepting old state. Tombstone retention must be designed alongside the snapshot lifecycle.

## 12. Replacing sets, losing codes, and suspected exposure

If a user loses their plaintext copy while the server keeps only one-way values, support cannot read back old codes. The user must authenticate with an available method or complete another recovery policy to issue a new set.

If someone else is suspected of seeing the code set, marking just one code as used is insufficient. It may be necessary to revoke the entire exposed set, issue a new set after authorization checks, and review recoveries or sessions originating from that set.

Set replacement must handle concurrency with redemption. If the set-revocation transaction wins, a request using a code from the old set must not proceed to grant new privileges. If a code was consumed before the revocation decision, the recovery privilege generated from it must also be reviewed or revoked per incident policy.

Issuing a new set does not automatically delete old printouts, screenshots, or downloaded files on user devices. Those copies must be recognized as invalid and handled appropriately. The server remains the authority on which set is accepted.

After a risky recovery, review active sessions, refresh tokens, remembered devices, and related authentication factors. Securely storing backup codes does not replace controlling previously issued privileges.

## 13. Leak channels that must be eliminated

| Leak channel | Design handling |
| --- | --- |
| Request or response logs | Mask code fields; avoid logging entire payloads containing secrets |
| Analytics and session replay tools | Exclude display pages and code input fields |
| Browser caches or service workers | Never cache sensitive responses; verify actual cache behavior |
| Email or push notifications | State only the event; never send the code list |
| Error objects, traces, or debug dumps | Never attach plaintext codes as metadata; control diagnostic data |
| Exports or support tools | Export only permitted metadata; provide no feature to export old codes |
| Idempotency store | Do not retain plaintext code responses outside an approved secret model |
| Test environments and cloned data | Use synthetic test codes; never copy production secrets for testing convenience |

Verifier values also have no need to appear in logs. Restrict who can access them, as verifiers can enable offline guessing attempts and metadata can reveal account behavior.

Monitor events such as new set issuance, revocation, successful use, verification failures, and post-restore reconciliation. Use internal identifiers and reason codes, never plaintext codes or code hashes as unbounded-cardinality metric labels.

## 14. Verification scenarios

| Scenario | Expected outcome |
| --- | --- |
| Someone reading the backup code table | Sees no plaintext codes and has no decryption API to view them again |
| Two independently issued codes | Have distinct random secrets and distinct salts |
| User requests to view again after closing the issuance page | Sees only metadata; reissues with appropriate authorization if needed |
| Code issuance response is lost | Never replays codes from hashes; never silently stores plaintext responses for retry |
| User enters a valid already-used code | Rejected |
| Two concurrent requests submit the same active code | At most one consumption effect and one newly granted privilege |
| Code set is revoked while KDF is running | Final state check rejects granting privilege from that set |
| Code from another tenant or account | Never succeeds outside its bound scope |
| User loses phone containing authenticator | Independent stored copy remains accessible via the chosen method |
| Old set exists in snapshot after replacement | Does not become active again merely because snapshot was restored |
| Valid code index but wrong secret portion | No privilege granted; failure recorded per policy |
| Malformed or overly long input | Bounded before executing expensive KDF |
| Client requests weak algorithm or low iteration count | Does not alter server storage or verification policy |
| User has neither codes nor other factors | Goes through permitted recovery options; support does not export old codes |

Backup code storage design must keep three facts clear: plaintext copies belong in intentional user-side storage, the server only needs appropriate verifiers, and single-use state must be preserved across retries, set replacements, and data restores. When any of these three parts is missed, the recovery path can become an account takeover path.
