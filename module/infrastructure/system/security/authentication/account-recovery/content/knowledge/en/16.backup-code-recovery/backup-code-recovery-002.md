# Backup code generation for account recovery

The **Backup code generation** topic belongs to the **Backup Code Recovery** chapter.

Backup codes are pre-issued secrets that allow a user to complete an authentication or recovery step when their regular method is no longer usable. They can help handle the loss of an MFA app, passkey, or authentication device, depending on product policy. Because anyone holding a valid code may obtain sensitive privileges, code generation must be treated as credential issuance.

Within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, backup code generation must combine unpredictability, issuance authorization, secure storage, a single-use lifecycle, and binding to the recovery flow. A random-looking string is insufficient if anyone with an old session can issue a new set or if the old set continues to be accepted after replacement.

## 1. Define the privilege that a backup code represents

Before choosing a length or format, answer: what is the code used for?

| Usage | Meaning | What must be specified |
| --- | --- | --- |
| Replacing an MFA step during sign-in | The code acts as fallback proof | Other sign-in conditions must still be checked per policy |
| Starting a lost-factor replacement flow | The code allows transitioning into a recovery process | Privileges, flow expiration, and allowed actions must be restricted |
| Passwordless account recovery | The code can be an important piece of recovery proof | Do not implicitly assume a password still exists as another protection layer |
| Reissuing a backup code set | This creates new secrets for future use | Do not automatically allow it just because one old code was recently accepted |

A single backup code is not inherently sufficient for every action. The product must explicitly specify which factors a code can replace, whether additional proof is needed, and when extra risk evaluation is required.

A code is a privilege-bearing secret: the holder may be the account owner, someone with whom the owner mistakenly shared it, or an attacker who stole the saved copy. A valid code proves the requester knows the issued secret; it does not by itself prove legal identity. Codes can also be phished in real time, so they must not be considered phishing-resistant merely because they are single-use.

## 2. Properties of a properly generated code set

A design needs to preserve the following properties:

1. Each code has sufficient unpredictability for the privilege level granted and the maximum possible number of guesses.
2. Codes are generated using a cryptographically suitable random source, not from predictable account data.
3. Codes within a set are distinct and cannot be derived from other known codes.
4. Codes are bound to the account, the issued batch, and server-side state.
5. Each code is consumed only once via an atomic mechanism.
6. The user receives the codes over a protected flow; logs and analytics systems never receive plaintext.
7. Replacement issuance makes clear which batch is active and which batch has been revoked.

Backup codes typically live longer than OTPs sent via SMS or email. This lets users store them until needed, but it also means a leaked copy remains valuable for a long time. Expiration periods and revocation conditions must be explicit product decisions.

## 3. Choosing entropy, length, and number of codes

If each character is chosen uniformly and independently under cryptographic assumptions from an alphabet of `A` characters and the code has `L` characters, the number of possible values is:

```text
N = A^L
H = log2(N) = L * log2(A)
```

`H` is the number of bits of entropy in the secret portion. Illustrative table:

| Secret portion format | Value space | Approximate entropy |
| --- | --- | --- |
| 6 decimal digits | 10^6 | 19.9 bits |
| 8 decimal digits | 10^8 | 26.6 bits |
| 12 characters uniformly chosen from 32 characters | 32^12 | 60 bits |
| 20 characters uniformly chosen from 32 characters | 32^20 | 100 bits |
| 16 uniform random bytes | 2^128 | 128 bits |

This is a comparison for design purposes, not a universal minimum for every product. You cannot simply count displayed characters: hyphens, prefixes, sequence numbers, and checksums add no secret entropy if they can be publicly inferred.

### How does risk change when multiple valid codes exist?

Suppose an account has `m` distinct valid codes remaining, each chosen uniformly from a space of size `N`, and an attacker has at most `q` guesses. A simple upper bound is:

```text
P(guessing at least one code) <= min(1, q * m / N)
```

In an illustrative design with 10 codes of 100 bits each and one million guesses:

```text
P <= 1,000,000 * 10 / 2^100
  approximately 7.9 * 10^-24
```

This formula only considers guessing under the assumptions above. It does not cover code theft, authorization bugs, browser exposure, or bypassed state checks. The service must still enforce attempt limits to prevent abuse and protect resources.

Ten 100-bit codes do not mean a recovery attempt is protected by 1,000 bits: an attacker usually only needs to hit one code. The more active codes exist, the more secrets can be leaked and the more values are accepted.

## 4. Readable formatting while preserving unpredictability

An illustrative choice is a 32-character alphabet:

```text
0123456789ABCDEFGHJKMNPQRSTVWXYZ
```

This alphabet omits several letters easily confused when read. Generating 20 characters and splitting them into five groups of four yields:

```text
9G2M-7Q4R-D6NX-3V8T-K5WP
```

The string above is only a documentation example, not a real code to be used. After removing group separators, the secret portion has 20 characters, corresponding to 100 bits if properly generated.

Normalization rules must be defined upfront and applied identically during verifier generation and verification. For example:

- Accept uppercase or lowercase ASCII letters and convert to uppercase using a stable rule.
- Strip ASCII hyphens and ASCII spaces if the UI intentionally supports them.
- After normalization, require exactly 20 characters belonging to the chosen alphabet.
- Do not automatically map arbitrary visually similar Unicode characters to a valid character.
- Do not truncate an overly long string to force it to match the required length.

You may choose to map visually confusable characters if the product requires it, but that rule must be explicitly designed and tested. Never silently add different interpretations across different endpoints.

If adding a checksum to detect typos, separate the checksum from the secret portion in entropy calculations. A checksum detects input mistakes; it does not prove the person entering it owns the account.

## 5. Randomness source and Java example

Never generate codes from the current time, phone number, account ID, counter, or a hash of those values. Never use simulation-oriented generators like `java.util.Random` or `Math.random()` to issue recovery secrets.

The following example uses `SecureRandom` to generate each character uniformly from the 32-character alphabet. It only illustrates in-memory generation and formatting; it does not include authorization, storage, activation, or code verification.

```java
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class BackupCodeGenerator {
    private static final char[] ALPHABET =
            "0123456789ABCDEFGHJKMNPQRSTVWXYZ".toCharArray();
    private static final int SECRET_LENGTH = 20;
    private static final int MAX_BATCH_SIZE = 20;

    private final SecureRandom random = new SecureRandom();

    public List<String> generate(int count) {
        if (count < 1 || count > MAX_BATCH_SIZE) {
            throw new IllegalArgumentException("Invalid batch size");
        }

        Set<String> canonicalCodes = new LinkedHashSet<>();
        while (canonicalCodes.size() < count) {
            char[] value = new char[SECRET_LENGTH];
            for (int i = 0; i < value.length; i++) {
                value[i] = ALPHABET[random.nextInt(ALPHABET.length)];
            }
            canonicalCodes.add(new String(value));
        }

        List<String> displayCodes = new ArrayList<>(count);
        for (String canonical : canonicalCodes) {
            StringBuilder formatted = new StringBuilder();
            for (int i = 0; i < canonical.length(); i++) {
                if (i > 0 && i % 4 == 0) {
                    formatted.append('-');
                }
                formatted.append(canonical.charAt(i));
            }
            displayCodes.add(formatted.toString());
        }
        return displayCodes;
    }
}
```

`nextInt(bound)` provides an appropriate way to select indices for the character alphabet. With custom approaches that map random numbers to a different-sized alphabet, avoid modulo bias: some characters may be chosen more frequently if the mapping is non-uniform.

Do not manually seed the generator with a predictable value. Do not use a fixed seed in production for testing convenience. Also do not arbitrarily truncate a UUID or structured string and assume the remainder has enough entropy.

`LinkedHashSet` eliminates duplicate codes within the batch being generated. If a collision occurs, the loop generates another code. With 10 codes in a `2^100` space, random collision probability is already tiny, yet keeping the uniqueness constraint keeps the data model clean.

The 20-code limit in the example is solely a limit of this illustrative component. It does not replace limits on the number of active batches or the issuance rate per account. Created Java strings also offer no guarantee of being wiped from memory merely by dropping references; minimize their lifetime and avoid copying them into logs or diagnostic tools.

## 6. Storing verifiers instead of plaintext

Once codes are delivered to the user, the system generally only needs to check whether a submitted code matches a valid code. There is no need to retain plaintext long-term for redisplay.

For randomly generated codes with high entropy, an appropriate cryptographic digest can serve as a verifier. Bind the account and code batch to prevent cross-context reuse. One keyed option is:

```text
verifier = HMAC(
  serverKey,
  encode("backup-code:v1", tenantId, accountId, batchId, canonicalCode)
)
```

`encode` must be unambiguous, such as length-prefixed encoding of each field. The HMAC key must be managed separately from verifier data, with access controls and version identifiers. If not using HMAC, choose a digest design suited to the actual entropy and threat model; a fast hash does not turn a short, guessable code into a strong secret.

When data contains only verifiers, someone reading the database does not immediately receive a plaintext code list. Still, the database, consumption state, and system keys must be protected. Someone with permission to alter state or bypass verification can cause damage that code hashing cannot prevent.

If HMAC is used, key rotation must be planned. All verifiers cannot be recomputed under a new key from old verifiers alone once plaintext is gone. It may be necessary to retain old keys for still-valid batches during a permitted window or require issuing replacement batches through a controlled workflow. Never downgrade all code batches into an error state and bypass verification.

For small batches, the application can check verifiers within the account scope using an appropriate comparison primitive. If using an index for lookups, still control scope and responses to avoid leaking unnecessary information. Do not provide a public API indicating which account a code belongs to.

## 7. Data model for a code batch

A conceptual model might include:

```text
BackupCodeBatch
  batchId
  accountId
  formatVersion
  verifierKeyId
  status
  createdAt
  expiresAt
  activatedAt
  revokedAt
  authorizedByRef
  baseActiveBatchVersion

BackupCode
  codeId
  batchId
  verifier
  status
  usedAt
  consumedByFlowId

BackupCodeIssuance
  issuanceId
  accountId
  browserBindingRef
  requestId
  requestFingerprint
  pendingBatchId
  expiresAt
  state
```

Batch status can be `PENDING`, `ACTIVE`, `REVOKED`, or `EXPIRED`. Individual code status can be `UNUSED` or `USED`; an unused code inside a revoked batch is still invalid.

The system must check both batch status and code status simultaneously. Checking only that `usedAt` is null would inadvertently accept unused codes from an old batch.

`codeId`, `batchId`, or a code's sequence number are management identifiers, not secret entropy if they are exposed. Never use record IDs as the backup codes themselves.

## 8. Authorizing code issuance

The endpoint that generates or replaces a code batch is sensitive. A session sufficient for reading ordinary content is not necessarily sufficient for issuing secrets for future recoveries.

Before generating, the server needs to verify current permissions, authentication recency, appropriate assurance level, request forgery protection, and risk signals. It may require re-authentication with an active factor or a recovery privilege explicitly granted for code issuance.

Do not let the client choose the target account or assert that MFA was completed. The server derives the account and authentication context from trusted state. Do not let a password-reset-only token generate a backup code set if that scope is not permitted.

In particular, a backup code used to pass a single sign-in should not automatically permit generating unlimited new codes immediately. If the product allows reissuance after recovery, it must clearly define conditions, remaining proof, and session controls for that branch.

Rate-limiting issuance by account, flow, and request source helps prevent abuse. However, never revoke an active code set merely because an unauthorized issuance request occurred; a stranger could exploit that to destroy the victim's fallback path.

## 9. Consistent issuance, presentation, and activation

Two common approaches should be distinguished:

| Issuance approach | When the new batch becomes valid | Issue to handle |
| --- | --- | --- |
| Activate immediately on creation | Within the issuance transaction | If the response is lost, the user may never receive the batch that just replaced the old one |
| Create a pending batch then confirm activation | After an authorized confirmation action | Must protect the pending batch, its expiration, and the switchover operation |

The illustrative design in this lesson uses the second approach: at most one `ACTIVE` batch and one `PENDING` batch per account, with explicit replacement rules.

### Pending batch creation phase

1. Verify issuance authorization and create a time-bounded context.
2. Generate codes in memory, compute verifiers, and persist the `PENDING` batch along with code records.
3. Bind the pending batch to the account, browser, issuance authorization, and active batch version.
4. Only after saving succeeds, return the plaintext codes in a protected response for the right context.
5. Do not accept codes from a pending batch at recovery endpoints.

Store only verifiers long-term. If the model stores only verifiers and the response containing codes is lost, the server cannot redisplay that same batch. Guide the user to create a new pending batch via an authorized action, then revoke the old pending batch. Do not silently generate a different batch under the same idempotency key and pretend it is the old response.

If the product needs to resend the exact same content during a retry window, it must explicitly design temporary encrypted plaintext storage, access binding, and short-TTL deletion. In that case, it is no longer accurate to claim the system strictly retains only verifiers at all times. State the active model accurately.

### Activation phase

Once the user explicitly confirms they saved the code batch, the server performs a consistent update:

```text
Within the same account update boundary:
  recheck authorization, expiration, and bindings
  verify the exact current PENDING batch
  verify the ACTIVE batch version and related security state
  revoke the old ACTIVE batch if present
  transition the PENDING batch to ACTIVE
  increment the code batch management version
  conclude issuance authorization per policy
  persist notification event and idempotent outcome
  commit
```

A "saved" button expresses user intent; it does not prove for certain they saved the codes somewhere safe. The UI must clearly instruct that the old batch will become invalid once the new batch is activated.

If two tabs act concurrently, only the current pending batch matching the expected version is activated. If the transaction fails, never leave both batches active outside policy or leave data in a half-transitioned state.

Keeping the old batch active during the pending window fits routine replacement. If the old batch was compromised, early revocation may be needed via a separate authorized action; do not keep a compromised batch valid by default until the user confirms the new one.

## 10. Displaying and storing codes on the user side

The code presentation page holds every secret in the issued batch. Protect transport, restrict caching, avoid unnecessary scripts or trackers, and never put codes in URLs, browsing history, or analytics events.

Copying, printing, or downloading may be offered within the authorized context. Content should note the service name, an appropriate level of account identification, issuance date, batch label, and instructions that each code is single-use. Notes must not give the impression that codes are long-lived reusable passwords.

Instruct users to store codes somewhere accessible if their primary device is lost, such as a safely kept printout or a secret vault with an appropriate access path. Do not store them solely on the single phone that the codes are meant to back up. Also consider shared risk if the same vault holds the password, backup codes, and the means to recover that vault.

Do not ask users to send a photo of their code batch to support. Do not automatically email all codes as a default completion step. If a copy button is provided, clarify that the clipboard may be accessible to other apps or devices depending on the environment.

When users return to the management page later, show the remaining code count and an authorized reissuance option rather than the old code list. Non-secret metadata may be shown; there is no need to reveal enough partial code characters to introduce risk just for batch recognition.

## 11. Single-use is a server-side property

A generated string does not inherently know whether it has been used. Single-use enforcement must be maintained by server-side state.

A consumption flow must check the account, active code batch, expiration, unused status, attempt budget, and permitted purpose. Upon a match, marking the code used and granting the scoped result must be coordinated atomically.

```text
UNUSED in ACTIVE batch
    -> verified successfully and consumed atomically
    -> USED, bound to the authorized flow
```

Do not follow the pattern "read unused, grant session, then update used" as separate operations. Two concurrent requests can both pass the read step.

Retries of the same operation can return the outcome bound to the same flow without consuming another code. Reusing the same idempotency key with altered payload must be rejected. A used code must not be restored to unused merely because a later step in the flow was interrupted; design flow resumption or alternative options per policy.

Backup codes should lead to the privilege level defined at the start of this lesson. If they only allow re-enrolling MFA, do not immediately create a session with full administrative privileges. Once credentials are actually replaced, apply session and remaining recovery privilege revocation policies according to risk.

## 12. Revocation, expiration, and operational observability

A batch must be revoked when replaced or when a protective decision is made due to suspected compromise. Expiration can follow product policy; balance the risk of long-lived secrets against the likelihood a user needs codes in an emergency.

When a user reports losing their saved copy without proving authorization, the system should not automatically invalidate all codes. Once the report is handled with appropriate authorization, guide them to generate a new batch and check other credentials that might also be compromised.

Useful events include batch created, pending batch cancelled, batch activated, old batch revoked, code consumed, and request rejected. Never write code contents, responses containing codes, or data sufficient for recovery privileges into logs.

Aggregate metrics can use bounded labels such as outcome and operation type. Never place codes, emails, or account IDs into metric labels. When per-account investigation is needed, use access-controlled events with appropriate retention.

Notifications of batch replacement via a registered channel help detect unauthorized issuance. Notifications should describe the action and timestamp, without containing the code set itself. An unverified wrong-code submission should not automatically revoke all of the victim's sessions.

## 13. End-to-end walkthrough

Ha has active MFA and wants to prepare a fallback before changing phones. Suppose policy allows issuing a set of 10 codes, each with 20 secret characters from the 32-character alphabet above.

1. Ha opens the security management page and completes re-authentication per policy. The server grants permission scoped only to issuing a backup code set.
2. The generator component uses `SecureRandom`, creates 10 distinct values, and formats them into readable groups.
3. The server creates batch `B2` in `PENDING` state, storing verifiers and issuance context. The active batch `B1` remains valid during routine replacement.
4. Ha receives the codes via a protected page and stores them outside the phone about to be replaced. No plaintext codes appear in logs or notification emails.
5. Ha confirms activation. The server checks authorization, pending batch, and version, then transitions `B2` to `ACTIVE` while revoking `B1`.
6. Months later, Ha loses her MFA app. An unused code from `B2` is verified alongside the flow's other requirements and consumed once.
7. A valid retry resumes the same recovery result. Reissuing a new batch afterward still requires appropriate authorization, rather than being automatically granted just because a valid code was entered.

If Ha fails to receive the response in step 4 under a verifier-only storage design, the system cannot read back the 10 codes of `B2`. Ha needs an authorized action to create a new pending batch; `B1` is not revoked simply because the response displaying the pending batch was lost.

If `B1` was suspected compromised, an emergency revocation policy must be handled explicitly with appropriate authorization rather than keeping it active by default under routine replacement.

## 14. Verification scenarios for implementation

| Scenario | Expected outcome |
| --- | --- |
| Generator receives out-of-bounds count | Rejected; does not issue a batch outside policy |
| Two random values collide in the same batch | Regenerated so the batch contains no duplicate codes |
| User enters lowercase or supported group separators | Normalized consistently with verifier creation |
| Input has disallowed characters or excessive length | Rejected; not arbitrarily truncated or interpreted |
| Session lacks issuance authorization | Does not generate or display new secrets |
| Response containing pending batch is lost | Authorized regeneration path exists; never pretends to recover codes from verifiers |
| PENDING batch is submitted to recovery endpoint | Not accepted |
| Two tabs activate different batches | Transitions only against the current batch and matching version |
| Activation of new batch fails midway | Never leaves batches in a half-transitioned state |
| Unused code from a revoked batch | Not accepted |
| Two requests attempt to consume the same code | At most one valid consumption outcome per design |
| Valid code used for an out-of-scope action | Does not grant privileges outside policy |
| HMAC key rotation | Valid batches are handled per plan without bypassing verification |
| Logs, telemetry, or issuance notification emails | Never contain the plaintext code list |

Backup code generation must connect to the entire credential issuance lifecycle: randomness source, formatting, verifiers, batch creation authorization, state transitions, and single-use consumption. Together, these parts determine whether a code set helps users recover accounts while still bounding takeover risk.
