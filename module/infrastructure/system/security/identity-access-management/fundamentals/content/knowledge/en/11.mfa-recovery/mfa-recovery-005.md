# MFA recovery code — Recovery Codes for Lost MFA Methods

## 1. What problem do recovery codes solve?

A user still remembers their password but loses the phone storing their TOTP app. If the system offers only two choices—enter TOTP or ask support to turn off MFA—the user may lose access, while support becomes a bypass around authentication controls.

An **MFA recovery code** is a backup secret issued for use in a defined recovery flow. Users store the code in a safe place and present it when their regular MFA method is unavailable. The system must define what that code proves, which evidence must accompany it, and which actions it permits.

In an IAM platform, recovery codes are part of the identity and credential lifecycle. They intersect with authentication, session management, MFA re-enrollment, lost-device handling, auditing, and the principle of least privilege. A strong login mechanism can still be weakened if the recovery path lets anyone who knows the password disable MFA.

After this lesson, learners will be able to:

- Distinguish saved recovery codes from TOTP, email/SMS codes, and reset tokens.
- Design code issuance, verifier storage, consumption, and revocation.
- Explain entropy, attempt limits, and reuse prevention.
- Handle concurrent requests so one code produces only one valid recovery outcome.
- Restrict permissions of recovery sessions and properly re-enroll MFA methods.
- Build a code-saving experience and event monitoring without leaking secrets.

## 2. Commonly confused concepts

### 2.1. Backup codes are not identical to every type of OTP

| Mechanism | How the value is obtained | Typical lifecycle | Key distinction |
|---|---|---|---|
| Saved recovery code | Pre-issued; user saves it | Can outlive a single session; single-use | Must protect stored copy and manage revocation. |
| TOTP | Derived from seed and time | Value changes per time window | Seed enables generating many subsequent codes. |
| On-demand recovery code | Sent via an established channel | Time-limited for that recovery attempt | Depends on control over the receiving channel. |
| Password reset token | Issued for a password reset request | Short-lived and purpose-bound | Does not implicitly allow changing MFA or granting business access. |
| Password manager recovery code | Managed by another product | Governed by that product's policy | Does not automatically become a recovery code for the application being built. |

This lesson focuses on **saved recovery codes**: pre-issued random codes kept for use when needed. The term "backup code" is often used for a similar mechanism, but a UI label alone does not define the assurance level or granted permissions.

Do not mechanically apply the expiration of an SMS OTP to a printed and stored backup code. Conversely, a long-lived code must be sufficiently unpredictable and replaceable when exposed, lost, or no longer trusted.

### 2.2. A recovery code is not authority to disable all controls

Knowing one valid code does not grant permission to change email, remove MFA, create API keys, link a new identity, and reopen a suspended account. Those actions carry their own risk levels and evidence requirements.

Nor does it follow that two codes from the same set equal two independent methods. If the entire code set was copied, whoever took it possesses both values. The number of code input fields does not determine the number of factors or the assurance level of the flow.

### 2.3. Aligning NIST requirements within scope

[NIST SP 800-63B, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#accountrecovery) requires saved recovery codes to have at least 64 bits of randomness, be stored hashed, enforce rate/attempt limits, be invalidated after use, and trigger replacement issuance. The document also specifies evidence combinations by assurance level: at AAL2, one option is a recovery code combined with a bound single-factor authenticator; two codes must come from different methods. Do not claim AAL2 compliance merely because a recovery code screen exists.

The designs and numbers illustrated in this lesson aid mechanism analysis. Complying with a standard depends on the entire authentication, recovery, cryptographic, and notification pipeline of the system.

## 3. Placing recovery codes in the risk model

### 3.1. Situations requiring a backup

- Lost or broken phone containing TOTP.
- Lost security key with no usable spare key yet.
- Device under repair or MFA method temporarily unreachable.
- Need to replace authentication methods after a security incident.

Before using a code, the system may let users choose another valid previously bound authenticator. Having multiple suitable methods reduces how often recovery flows are needed. Still, additional methods must be risk-assessed; adding a weak option can undermine overall protection.

### 3.2. What attackers may target

| Scenario | What the mechanism must protect against |
|---|---|
| Another party knows only the password | Must not allow issuing a new code set or disabling MFA from that evidence alone. |
| Another party obtains one code | Limit blast radius, combine evidence, and detect anomalous usage. |
| Recovery code database is read | No usable plaintext available for direct use. |
| Two requests use the same code | Only one consumption outcome is accepted. |
| Browser session is hijacked | Do not allow viewing or rotating the code set based only on an old session. |
| Entire code set is exposed | Able to revoke the whole set and reissue with a new version. |
| Helpdesk targeted with false claims | Do not treat "I lost my codes too" as grounds to skip verification. |

String-based recovery codes can be entered onto a phishing site. Being single-use does not make them phishing-resistant: an unused code can still be captured and used ahead of the account owner.

## 4. Lifecycle of a code set

### 4.1. States to distinguish

```mermaid
flowchart LR
    A[Eligible for code issuance] --> B[Generate secret and store verifier]
    B --> C[Display for user to save]
    C --> D[Code is active]
    D --> E[Successfully used once]
    D --> F[Revoked or set rotated]
    D --> G[Expired if policy defines expiry]
    E --> H[Issue replacement codes via controlled flow]
```

A used, revoked, or expired code must never become active again when the user logs in, changes password, or restarts the server. If code sets are versioned, every endpoint must verify the code belongs to the currently active version.

### 4.2. Issuing a code set requires re-verification

Issuing or rotating recovery codes is a sensitive operation because it creates an account recovery path. An old login session is not sufficient to assume the operator is still the account owner.

[OWASP Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors) recommends re-authenticating when changing MFA factors rather than relying solely on an active session. Apply this principle to code management: define required evidence, check risk, and notify changes over appropriate channels.

During initial MFA enrollment, confirm that the new MFA method actually works before completing the workflow as designed. When the UI provides backup codes, clearly explain that the user is saving a secret capable of opening recovery, not a harmless reference note.

### 4.3. Rotating the entire code set

A common design groups codes under a `generation_id`. When issuing a new set, the system revokes the old set. Updating the version and storing the new verifiers must be atomic to avoid a state where old codes are revoked while no valid new set exists due to a write failure.

The UI should warn users in advance: unused codes from the old set may also become invalid when generating a new set. Do not silently keep multiple sets active if policy permits only one.

If policy issues a replacement code after each use, specify whether the replacement belongs to the active set or a new set. Never repeat the secret just consumed. Adding or rotating codes must still be tied to a trusted recovery session and account state.

## 5. Generating sufficiently unpredictable codes

### 5.1. Entropy comes from the generation process

Codes must be generated using a cryptographic random generator. Do not derive them from current timestamps, user sequence numbers, phone numbers, hand-crafted UUIDs, or standard `Random` and call them secure codes.

An illustrative design uses 16 random bytes, or 128 bits, per code. Represented in hex, that is 32 characters; grouping separators aid readability without adding entropy.

```text
16 random bytes -> 32 hex characters -> readable display grouping

Format template:
XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX
```

The `X` characters only illustrate formatting. Do not generate real codes from template strings or documentation examples.

If there are `m` independent valid codes, each with `b` bits of entropy, and `q` independent guesses, the probability of guessing correctly is approximately upper-bounded by:

```text
P(success) <= q × m / 2^b
```

This bound is meaningful only when random values are sound and no side-channel leaks exist; when the expression exceeds 1, probability remains capped at 1. Increasing the number of valid codes increases guessable targets. High entropy still needs to be paired with attempt limits, rate controls, and reuse prevention.

### 5.2. Rule-based input canonicalization

With the designed hex format, uppercase/lowercase variation and stripping ASCII hyphens or ASCII spaces can be permitted. After canonicalization, accept strictly 32 characters in `0-9`, `A-F`.

Do not blindly copy this rule to another format. For example, `-` can be a valid character in the Base64URL alphabet; stripping it alters the secret. Display rules, canonicalization, and verifier computation must be designed together.

Limit input length before parsing. Reject unsupported characters instead of guessing user intent through opaque error-correction heuristics.

## 6. Storing verifiers instead of plaintext codes

### 6.1. Necessary operational data

A record model may contain:

| Field | Meaning |
|---|---|
| `tenant_id`, `subject_id` | Account owning the code within the exact identity scope. |
| `generation_id` | Code set version. |
| `code_id` | Internal identifier for updates and auditing, not a secret. |
| `verifier` | One-way representation used for comparison. |
| `created_at` | Issuance timestamp. |
| `consumed_at` | Successful consumption timestamp, initially null. |
| `revoked_at` | Revocation timestamp, if any. |
| `expires_at` | Policy expiration, if applicable. |

Do not store plaintext merely to support a "view codes again" feature. With a verifier-only design, viewing old secrets in full is no longer possible; the UI can display how many codes remain and permit generating a new set when eligible.

### 6.2. Hash functions and secret characteristics

User-chosen passwords often have predictable distributions and require a password storage KDF. A high-entropy random recovery code has different characteristics. A verifier can be designed with a cryptographic hash suitable for sufficiently long random secrets, or HMAC with a separately managed key.

The critical precondition is actual randomness. Hashing a six-digit code does not turn it into a 128-bit secret: if hashed data is leaked, the candidate space remains tiny. Do not shorten codes and assume hashing compensates for the missing entropy.

Binding the verifier to tenant, account, purpose, and version prevents misusing the same representation across contexts. When combining fields, use unambiguous encoding such as length-prefixing each field; naive string concatenation can let two different tuples produce the same input message.

If choosing HMAC or a pepper, implement key protection, version management, and a key-compromise plan. Rotating a key cannot recompute verifiers from old codes when the system retains no plaintext. Design whether old keys are accepted temporarily or code regeneration is required.

### 6.3. Safe display and delivery

Return codes only over an authenticated and protected channel. Responses containing codes must be handled as secret data: prevent caching and exclude from logs, APM, analytics, and session-replay tools.

Do not automatically email the entire code set or paste it into support tickets. Allowing download or printing is a UX choice that must weigh storage location, download history, and shared devices. "Display once" does not prevent users or device software from taking screenshots.

## 7. Java example: generating codes and context-bound verifiers

The Java 17 snippet below illustrates a 128-bit hex format and a context-bound SHA-256 verifier. This handles random secret processing; authorization, attempt limits, and code consumption must be implemented in separate layers.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Objects;

public final class RecoveryCodeCodec {
    private static final SecureRandom RANDOM = new SecureRandom();

    private RecoveryCodeCodec() {
    }

    public static String generate() {
        byte[] randomBytes = new byte[16];
        RANDOM.nextBytes(randomBytes);

        try {
            String hex = HexFormat.of()
                    .withUpperCase()
                    .formatHex(randomBytes);
            StringBuilder displayed = new StringBuilder(39);

            for (int offset = 0; offset < hex.length(); offset += 4) {
                if (offset > 0) {
                    displayed.append('-');
                }
                displayed.append(hex, offset, offset + 4);
            }
            return displayed.toString();
        } finally {
            Arrays.fill(randomBytes, (byte) 0);
        }
    }

    public static String canonicalize(String submitted) {
        if (submitted == null || submitted.length() > 64) {
            throw new IllegalArgumentException("Invalid recovery code");
        }

        String canonical = submitted
                .replace("-", "")
                .replace(" ", "")
                .toUpperCase(Locale.ROOT);

        if (!canonical.matches("[0-9A-F]{32}")) {
            throw new IllegalArgumentException("Invalid recovery code");
        }
        return canonical;
    }

    public static byte[] verifier(
            String tenantId,
            String subjectId,
            String generationId,
            String submitted) throws NoSuchAlgorithmException {
        String canonical = canonicalize(submitted);
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        updateField(digest, "IAM:RECOVERY-CODE:V1");
        updateField(digest, tenantId);
        updateField(digest, subjectId);
        updateField(digest, generationId);
        updateField(digest, canonical);
        return digest.digest();
    }

    private static void updateField(MessageDigest digest, String value) {
        byte[] encoded = Objects.requireNonNull(value)
                .getBytes(StandardCharsets.UTF_8);
        try {
            byte[] length = ByteBuffer.allocate(Integer.BYTES)
                    .putInt(encoded.length)
                    .array();
            digest.update(length);
            digest.update(encoded);
        } finally {
            Arrays.fill(encoded, (byte) 0);
        }
    }
}
```

### 7.1. Usage in the design

During issuance, the server calls `generate()`, computes the verifier with tenant, account, and code generation, and stores the verifier. Display secrets are delivered to the user only through an authenticated flow; do not put them into objects that might be auto-logged.

When receiving a code, the server obtains context from server-side state and recomputes the verifier. Do not let the client choose `subjectId` or `generationId` and treat that as proven context. If comparing verifier arrays in Java, use an appropriate comparison method such as `MessageDigest.isEqual`; atomicity during consumption must still be guaranteed by the state store.

Canonicalization does not reduce randomness because the code was generated from 16 independent bytes, while separator and case variants are merely representation. Java `String` instances cannot be guaranteed to be zeroed immediately; clearing byte arrays reduces only part of in-memory copies. Minimize retention and avoid creating unnecessary copies.

This code snippet does not prove a system's cryptographic configuration meets every standard. It also does not handle storage, transactions, notifications, session recovery, or code-set regeneration; those responsibilities are described below.

## 8. Consuming codes exactly once

### 8.1. Why "read then mark" is insufficient

An error-prone implementation works as follows:

```text
read record -> observe unused -> create session -> mark as used
```

Two concurrent requests can both observe the unused state before either writes the update. The result is one code producing multiple sessions or multiple recovery grants.

The invariant to guarantee is: only one operation transitioning a code from valid to consumed succeeds, and only that operation creates the corresponding recovery outcome.

### 8.2. Illustrative transaction

```text
before code check:
    check attempt limits and record attempt per policy
    verify recovery flow, additional evidence, and target account

begin short transaction
    lock shared account record for code-set management
    verify account state and flow version remain valid
    fetch active generation
    compute verifier in exact context

    conditionally update code record:
        matching account, generation, and verifier
        not consumed, not revoked, not expired
        transition to consumed

    if updated row count != 1:
        do not issue recovery grant
        terminate on failure branch

    create recovery grant bounded by purpose, expiration, and allowed step
    bind grant to flow and just-consumed code
    write audit and notification events via outbox
commit

return recovery outcome only after commit succeeds
```

Code-set rotation must use the same locking rules or equivalent serialization mechanism. If regeneration and consumption check the generation on independent snapshots, an old code could be accepted while the new set is being activated.

Attempt limits must persist even when verification fails. If all counter updates live inside a transaction that rolls back, failed guesses vanish from the counter. The design needs durable attempt tracking that is safe under concurrent requests.

In distributed architectures, transaction outcomes must be decided at an authoritative source. A compare-and-set operation or appropriate data constraint can substitute for locks, but do not rely on an eventually consistent cache as the sole source of truth for single-use enforcement.

### 8.3. Retries and lost responses

If a code was consumed but the response was lost due to a network error, do not flip the code back to unused. Doing so can enable replay when a successful outcome was actually issued.

Continuation of the same flow can be designed using an authenticated state and proper request binding. Safe idempotency must bind to account, flow, and created outcome; an arbitrary idempotency string supplied by the caller is insufficient to retrieve someone else's recovery grant.

If no safe continuation proof exists, instruct the user to use another code or defined recovery method. Do not relax verification requirements because of a transport error.

## 9. Attempt limits and error responses

### 9.1. Multi-scope rate limiting

Attempt limits can combine account, flow, request source, and system-wide scopes. IP-only limits fail against distributed sources, while permanently locking accounts after a few public requests can be abused to cause denial of service.

Thresholds such as attempt count, progressive delays, and cooldown durations must fit the risk model and user support capacity. Never treat high entropy as an excuse for unlimited endpoint calls.

Limits must be shared across instances or properly coordinated. Do not let callers obtain a fresh budget merely by hitting another node, starting a new flow, or switching from web UI to mobile app.

### 9.2. Informative errors without creating an oracle

A failure response may state:

> This code cannot be used to complete the recovery step. Please check the entered code or choose another recovery method.

Responses need not publicly distinguish codes belonging to another account, already used codes, or nonexistent codes. In an appropriately authenticated session, the management UI can show remaining code counts or usage history per policy.

Separate business errors from operational errors. An unavailable database or verification service is not proof that the code was wrong. In that case, do not issue a grant and return an appropriate retry message; internal logs must surface the outage without recording secrets.

## 10. After the code is accepted

### 10.1. Issue permissions scoped to the defined purpose

One option is to issue a time-limited `RECOVERY` session allowing only completion of approved replacement authenticator binding. Business APIs must deny this session if it lacks full authentication conditions and corresponding authorization.

| Permission | Should a recovery session grant it automatically? |
|---|---|
| Continue authorized control-verification step | Yes, within the exact flow and expiration. |
| Bind replacement MFA | Only after meeting workflow conditions. |
| Disable all MFA | Not by default. |
| Change recovery email or linked identity | Requires separate controls for sensitive actions. |
| Create API keys, export data, or grant roles | Not from a recovery grant alone. |

A product may allow recovery codes as a backup method during login. In that case, define required combined evidence, assurance level, and actions needing further verification. Do not label a session with a higher assurance level than what was actually performed.

### 10.2. MFA re-enrollment must confirm functionality

Sending a TOTP QR or starting a new key registration does not prove the authenticator was bound successfully. Complete the confirmation step appropriate to the method before treating replacement as finished.

If the old device was lost or suspected compromised, determine whether old authenticators and related sessions must be revoked. Adding a new authenticator does not automatically invalidate old TOTP seeds, old keys, session cookies, or refresh tokens.

When recovering after suspected compromise, review changing MFA, recovery addresses, linked identities, and other access paths. [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise) notes that changing one secret may not restore full control if attacker sessions or recovery details persist.

### 10.3. Issuing replacement codes and notifications

The flow must fulfill code-replacement obligations under applicable policy or standards. If choosing to replace the entire set, clearly notify that the old set is no longer usable. Do not finish the UI flow while leaving the user without a backup path for the next lost device.

Send notifications for code-usage or rotation events via appropriate established channels. Notifications should include timestamp, action type, and how to report unrecognized activity. Do not include the used code, new codes, or links that auto-grant privileges without checks.

## 11. Code-saving UX and applicability scope

### 11.1. Store backups somewhere still accessible

If codes are photographed and stored on the exact phone containing TOTP, losing the phone can lose both primary and backup methods. Storage guidance must account for single events causing loss of multiple components.

Options include a safely stored printed copy or a protected secret vault that remains accessible when the primary method is lost. Storing passwords and recovery codes in the same vault has trade-offs: convenient, yet vault compromise affects both. Choices depend on risk model, product capabilities, and other backup options.

[GitHub Docs](https://docs.github.com/en/authentication/securing-your-account-with-two-factor-authentication-2fa/configuring-two-factor-authentication-recovery-methods) is an example of a product offering single-use recovery codes with safe storage guidance and recommending multiple authentication methods. That product's UI details are not a mandatory schema for the application being built.

### 11.2. Running out of codes or losing the entire set

If the user still has a suitable authenticator, allow re-verification to generate a new set per policy. If they lost all authenticators and have no codes left, route to a designed alternative recovery process; do not provide shortcuts based solely on name, date of birth, or verbal claims on a call.

Support staff must know what they are permitted to verify and perform. They do not need to view plaintext code sets or ask users to read codes aloud to record in tickets. Support and administrator intervention rights must be restricted, audited, and approved when necessary.

### 11.3. SSO and privileged accounts

If MFA is managed by an IdP, recovery codes usually belong to the IdP's credential lifecycle. Relying-party applications should not create a local recovery path capable of bypassing IdP policy without explicit design and authority.

Privileged accounts may require additional evidence, waiting periods, approvals, or compliant authenticators before restoring administrative actions. RBAC and ABAC are still evaluated after authentication; possessing a code does not grant additional roles.

Workload identities using client secrets, certificates, or federated tokens require separate credential management workflows. Never use a human's recovery code set as a shared secret rotation mechanism for a service account.

## 12. Auditing and scenarios to verify

### 12.1. Logging events without logging codes

```text
event_type: RECOVERY_CODE_CONSUMED
subject_id: internal-subject-reference
generation_id: recovery-generation-12
code_id: internal-code-reference
flow_purpose: MFA_REBIND
result: SUCCESS
notification_state: PENDING
```

This is an example of a scrubbed event. Do not add submitted codes, verifiers, or full request bodies to logs. The verifier also does not belong in audit events merely for tracing; `code_id` and flow identifiers already support internal correlation.

Track failed attempts, verification latency, code usage count, remaining code counts, and set-rotation events within appropriate scopes. Do not use secrets, emails, or user IDs as unbounded metric labels. Audit data can reveal account activity and therefore still requires read controls and retention limits.

### 12.2. Implementation verification scenarios

| Scenario | Expected outcome |
|---|---|
| Enter valid code in supported format | Matches exact verifier after canonicalization. |
| Enter unsupported characters or overly long string | Rejected before expensive processing. |
| Code belongs to another tenant, account, or generation | Not accepted in the current flow. |
| Reuse a code a second time | Does not create a new grant. |
| Two concurrent requests use the same code | Only one consumption and corresponding outcome succeed. |
| Code consumption runs concurrently with set rotation | Outcome follows atomic ordering; old set does not revive. |
| Code consumed successfully but response is lost | Do not revert to unused state for arbitrary retries. |
| Wrong guesses across multiple nodes or flows | Attempt budget is not multiplied beyond design. |
| Database or verification system error | No grant issued; error classified properly. |
| Recovery session calls business API | Denied according to purpose and permissions. |
| New set issued, unused code from old set tested | Rejected if policy allows only the new set. |
| Logging, tracing, and session recording enabled | Does not capture codes or verifiers. |
| New MFA added without successful confirmation | Binding workflow not treated as complete. |
| Recovery standard compliance required | Verify full evidence combination, code replacement, and notification; not just code length. |

Criteria can be tested using synthetic accounts, test-only secrets, and concurrent request harnesses. Never use real user codes in screenshots, bug reports, or public examples.

## 13. Common design mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Storing plaintext to let users view codes again | Anyone reading the datastore can use them directly | Store verifiers and design authorized regeneration. |
| Deriving from timestamps or counters | Codes are structurally predictable | Use cryptographic randomness and sufficient entropy. |
| Regenerating code sets with only a password | Turns leaked passwords into an MFA bypass | Require re-verification and apply credential policy. |
| Checking then marking in two independent operations | Race condition enables multi-use | Consume conditionally and issue grant inside an appropriate transaction. |
| Accepting any generation with records | Old codes still work after rotation | Check active version at an authoritative source. |
| Auto-disabling MFA right after one code | Recovery authority is overly broad | Restrict purpose and complete re-enrollment flow. |
| Assuming single-use codes resist phishing | Unused codes can still be stolen | Protect flows and state method limits accurately. |
| Fast-hashing short codes and dropping attempt limits | Guessing space remains small | Evaluate entropy, store appropriate verifiers, and rate-limit verification. |
| Treating two codes from one set as independent factors | Overestimates assurance level | Analyze actual methods and control sources. |

## 14. Design exercise

An administrative portal uses passwords, TOTP, and a set of 8 random recovery codes. A user loses their phone, still remembers their password, and holds a printed copy of the codes. The system runs three authentication instances, business APIs, and an API key issuance feature.

Describe the process from selecting the recovery method to re-enrolling TOTP. Clarify combined evidence, where verifiers live, how reuse of the same code across two instances is prevented, permissions of the recovery session, and conditions for restoring administrative access.

Next, examine two variants: the entire code set is exposed, and a code-set rotation request runs concurrently with a request using an old code. The design must specify the authoritative state source, update ordering, revocation, notification, and behavior if a success response is lost. Do not treat code matching as the end of the identity recovery process.
