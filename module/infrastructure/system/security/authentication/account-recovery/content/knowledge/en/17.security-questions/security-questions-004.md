# Question Answer Storage

## 1. Objectives and Usage Limits

In the **Security Questions** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson explains how to protect security question answers that already exist in legacy systems. The focus is on where data is stored, how it is transformed, how it is verified, and what must be handled when changing algorithms or facing data exposure.

Answers such as school name, birthplace, or pet name can simultaneously be personal data and values reused across many services. Storage design needs to reduce damage if the database is stolen, yet cannot turn easily guessable information into strong evidence.

OWASP positions its security questions guidance for legacy purposes and warns against using them as authentication factors. NIST SP 800-63B-4 also specifies not requiring KBA or security questions when users select passwords. Technically sound storage must not be interpreted as endorsement of using security questions to recover MFA or passkeys. [OWASP Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html), [NIST SP 800-63B-4, Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#passwordver)

After this lesson, learners can:

- Distinguish hashing, salting, peppering, and encryption in answer storage.
- Design versioned verifier records without retaining readable answers.
- Handle Unicode and Vietnamese consistently between write time and verification time.
- Limit online guessing and reduce offline cracking capability.
- Upgrade, rotate keys, revoke, and retire legacy data under control.

The schemas, flows, and Java code below are **reference designs for legacy systems**, not a proposal to add security questions to new products. An answer match is treated only as a policy-bounded observation; it does not automatically issue a reset token, disable MFA, or create an application session.

## 2. Data to Protect and Threat Model

### 2.1. Answers Have Fewer Possible Values Than Designers Think

Suppose a question asks for birth month and accepts only numbers 1 through 12. Under a hypothetical uniform distribution, the answer space has only 12 elements, equivalent to roughly log2(12) = 3.58 bits. Actual distributions and auxiliary information can make guessing even easier.

A long random salt does not add entropy to the answer. An attacker who obtains the verifier can test all 12 candidates sequentially for each record if they have enough material to recompute the verifier.

Even long answers can be easy to guess if they appear on social media or in another data breach. String length is not synonymous with actual secret entropy.

### 2.2. Trust Boundaries

| Scenario | Exposed data or capability | Objective of storage design |
| --- | --- | --- |
| Database read-only theft | Verifier, salt, question ID, and metadata | Raise guessing cost; add protection with a separate secret key |
| Database and pepper exposure | Full offline candidate computation possible | Slow hashing still imposes cost, though weak answers remain dangerous |
| Application process compromise | Can read input or call key service | Do not promise pepper solves full application compromise |
| Staff viewing logs or tickets | May encounter copied answers | Keep answers out of observability and support channels |
| Stored data tampering | Can alter verifier, metadata, or status | Enforce write permissions, versioning, auditing, and integrity |
| High-volume online guesses | Can use the system as a checking oracle | Limit attempts and avoid disclosing which question matched |

One-way hashing primarily helps protect data when read. If an actor already has arbitrary write privileges on account tables, they can attack many other mechanisms; a hash column should not be described as complete protection against database compromise.

## 3. Choosing Storage: What Is Protected and What Is Not?

For data that only needs comparison, the goal is to store a **verifier**: information enabling a candidate to be checked without keeping the original answer.

| Storage approach | Main issue | Assessment for legacy answers |
| --- | --- | --- |
| Plaintext | Anyone reading the DB immediately knows the answer | Unsuitable |
| Base64 or character masking | Easily reversible | Not a secret protection measure |
| Decryptable encryption | Anyone holding the key can retrieve all answers | Unnecessary if business logic only compares |
| Direct MD5, SHA-1, or SHA-256 | Allows very fast candidate testing | Insufficient for guessable secrets |
| Fast hash with salt | Mitigates shared precomputed tables, but each guess remains cheap | Does not replace password hashing functions |
| Slow hash with unique salt | Increases per-guess cost and isolates records | Verifier storage baseline of the reference design |
| Slow hash combined with out-of-DB pepper | Adds a key boundary when only the DB is exposed | Useful when key management and operations are sound |

Disk encryption or transparent data encryption still plays a role in protecting backups and storage media. However, someone querying the DB with valid privileges can still retrieve column contents; that layer does not replace a one-way verifier.

Do not maintain an extra plaintext copy "for helpdesk to read when needed." If the user forgets, the workflow needs another accepted recovery method.

## 4. Versioned Data Model

### 4.1. Per-Answer Record

PostgreSQL-style schema example, used to illustrate structure:

~~~sql
CREATE TABLE legacy_security_answer (
    id                    UUID PRIMARY KEY,
    tenant_id             UUID NOT NULL,
    account_id            UUID NOT NULL,
    question_id           VARCHAR(80) NOT NULL,
    question_version      INTEGER NOT NULL,
    verifier_scheme       VARCHAR(80) NOT NULL,
    encoded_verifier      TEXT NOT NULL,
    normalization_version VARCHAR(80) NOT NULL,
    pepper_key_id         VARCHAR(120) NOT NULL,
    status                VARCHAR(20) NOT NULL,
    row_version           BIGINT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    updated_at            TIMESTAMPTZ NOT NULL,
    revoked_at            TIMESTAMPTZ,
    UNIQUE (tenant_id, account_id, question_id)
);
~~~

In real implementations, add foreign-key constraints referencing the exact account within the tenant and restrict values of status fields. The schema does not implement tenant access control by itself.

**encoded_verifier** holds the recognized encoding of algorithm, salt, and parameters needed for verification. For example, with Argon2's PHC string format, the string typically carries algorithm name, version, parameters, salt, and hash output. No separate salt column is needed if the library encodes it completely.

**pepper_key_id** is only a reference ID to the key; the key value does not reside in the table.

**verifier_scheme** describes the entire pipeline, such as HMAC-SHA-256 followed by Argon2id, not just the final function name. Thus, legacy records can be read by the exact corresponding verifier.

**row_version** helps detect concurrent modifications. Prevent a slow verification process from overwriting an answer that the user just changed or revoked.

### 4.2. Storing Questions and Storing Answers Are Two Different Matters

Questions chosen from a catalog can be stored by ID and version. UI translations must not silently alter a question's meaning while keeping the same version.

If the legacy system allowed users to write custom questions, question text itself may contain sensitive data or the answer itself. Access must be restricted and displayed content protected, rather than treating questions as always public data.

Do not store auxiliary data that creates easier guessing paths:

- Original or normalized answers.
- Fast unpeppered hashes for lookup.
- First characters, last characters, or "hints" derived from the answer.
- Exact answer length if there is no clear operational need.
- Copies of answers in change history or event payloads.

If duplicate-answer detection is desired within a single update, it can be processed transiently in memory and discarded after the operation. Do not create a system-wide shared fingerprint just to find users with the same answer.

## 5. Vietnamese Answer Normalization

### 5.1. Why Are Stable Rules Needed?

Two visually identical strings can have different Unicode representations. An accented letter can be a precomposed code point or a base character followed by combining marks. Directly hashing different bytes produces different results.

Unicode describes NFC as a normalization form based on canonical equivalence; NFKC also handles compatibility equivalence and may merge additional character forms. Choosing a normalization form must align with the application's comparison policy. [Unicode Standard Annex #15, Unicode Normalization Forms](https://www.unicode.org/reports/tr15/)

The reference design selects **NFC** and preserves Vietnamese diacritics. Do not automatically strip diacritics to turn "Hòa" into "Hoa", as those may be two answers the user intends to distinguish.

### 5.2. An Illustrative Versioned Policy

The **vi-answer-v1** policy is defined as:

1. Reject null input, invalid Unicode, or input exceeding size limits.
2. Normalize to NFC.
3. Strip only ASCII space U+0020 at both ends.
4. Convert to lowercase using `Locale.ROOT`.
5. Normalize to NFC again.
6. Check that the string is non-empty and remains within limits after transformation.
7. Encode as UTF-8 without silently replacing invalid characters.

This policy preserves internal whitespace, punctuation, Vietnamese diacritics, and leading zeros. It is not full Unicode case folding, does not auto-correct spelling, and does not merge visually similar letters.

Illustrative limits could be 256 code points and 1,024 UTF-8 bytes, checked both before and after transformation. These are product decisions, not entropy thresholds or mandatory standards. Inputs exceeding limits must be rejected, not silently truncated.

| Input pair | Result under vi-answer-v1 | Reason |
| --- | --- | --- |
| "  Đà Nẵng  " and "đà nẵng" | Match | Leading/trailing U+0020 stripped and lowercased |
| "Hòa" and "Hoa" | No match | Diacritics preserved |
| "Hà  Nội" and "Hà Nội" | No match | Internal spaces not collapsed |
| Same accented letter in precomposed and canonically decomposed forms | Match after NFC | Defined normalization rule |
| "01" and "1" | No match | Answers not parsed as numbers |
| Non-breaking space and U+0020 | Not automatically unified | Not all whitespace types stripped or converted |

The interface should describe rules clearly and consistently. If you wish to strip additional whitespace types or alter comparison behavior, create a new policy version; do not alter `vi-answer-v1` behavior after data already exists.

### 5.3. Do Not Use DB Collation to Verify Secrets

Collation may ignore case, accents, or certain character differences depending on database configuration. Secret comparison must use the application-side verification pipeline based on the record's normalization version.

Do not query using a condition like `answer = user_input`, even if that column is masked or encrypted.

Compatibility also depends on the runtime and Unicode data supported by libraries. Store the policy contract, maintain compatibility test cases, and evaluate upon runtime upgrades; keeping the same version label while changing the underlying algorithm still causes bugs.

## 6. Verifier Generation Pipeline

### 6.1. Separating the Roles of Salt and Pepper

- **Salt:** a unique random value for each verifier creation; need not be secret; stored alongside the output.
- **Pepper:** a secret key kept outside the database containing verifiers; typically shared across many records within the same key-management scope.
- **Slow hash function:** increases computation cost per candidate, even when the attacker knows the salt.
- **Attempt limits:** controls how many candidates the system agrees to check online.

OWASP currently recommends Argon2id for password storage, with one minimum configuration of 19 MiB, t = 2, p = 1. This lesson uses the same primitive class to protect legacy answers; this is not evidence that security questions achieve the assurance level of strong passwords. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

An illustrative configuration in this lesson is Argon2id with 64 MiB, t = 3, p = 1, a 16-byte random salt, and a 32-byte output. Measure on real infrastructure and choose an organization-approved configuration. In Argon2 parameters, m represents total memory; increasing p does not multiply memory by p. [RFC 9106, Argon2 Inputs and Outputs](https://www.rfc-editor.org/rfc/rfc9106.html#section-3.1)

### 6.2. Reference Formula with Pepper

~~~text
A = UTF8(normalize(answer, normalization_version))

C = encodeLengthPrefixed(
    domain_tag,
    tenant_id,
    account_id,
    answer_record_id,
    question_id,
    question_version,
    normalization_version,
    A
)

P = HMAC-SHA-256(K_pepper, C)

V = Argon2id(
    input = P,
    salt = fresh_random_salt,
    parameters = approved_parameters
)
~~~

Store the encoded verifier of V, scheme, normalization version, and key reference ID. Never store A, C containing the answer, P, or K_pepper.

**domain_tag** distinguishes usage purpose, such as `legacy-security-answer/hmac-argon2id/v1`. Account, tenant, and record IDs are stable identifiers; do not use mutable usernames.

**encodeLengthPrefixed** is binary encoding with explicit per-field lengths and rules. Never merely concatenate strings, as pairs like "ab, c" and "a, bc" can yield the same concatenated data. Do not use arbitrary serialization that may change across library upgrades.

Context binding prevents a valid verifier from being copied verbatim to another account or question and still verifying. It does not replace database integrity protection.

HMAC creates a secret-key-dependent boundary; Argon2id creates computational cost. When both pepper and verifier are exposed, low-probability answers can still be guessed. Never interpret a 256-bit HMAC output as giving the answer 256 bits of entropy.

### 6.3. Why Not Use Only HMAC or Only Salt?

HMAC alone can protect well against certain DB-only leak scenarios, but once the key leaks, each guess becomes very cheap. Slow hashing adds cost in that scenario.

A unique salt keeps records from directly sharing identical outputs and reduces the benefit of precomputation. Salt is not a secret and does not stop an actor from recomputing a candidate for a selected record.

Pepper also does not help if the application has an unlimited endpoint allowing arbitrary candidate trials, or if an actor compromised a process authorized to call the key service. Permission to use keys must be scoped alongside the verification flow.

Do not store an additional SHA-256 of the answer to "optimize lookup before running Argon2." That auxiliary column can become a cheaper offline oracle and defeat the main pipeline.

## 7. Write and Verification Flows

### 7.1. When Writing or Replacing Legacy Data

~~~mermaid
flowchart TD
    A[Authorized maintenance workflow] --> B[Re-authentication or strong recovery completed]
    B --> C[Check permissions and record version]
    C --> D[Validate input and normalize per policy]
    D --> E[HMAC with out-of-DB pepper]
    E --> F[Argon2id with fresh salt]
    F --> G[Conditional update and audit log]
    G --> H[Invalidate related challenges and notify of change]
~~~

Resetting answers is a sensitive configuration change. Someone who only guessed one question must not be allowed to replace the entire question set or recovery method.

During security question deprecation, an organization may permit only deletion or disabling, disallowing new registrations. The write pipeline remains useful for understanding upgrades of data permitted to exist during the transition window.

A fresh salt is generated each time a verifier is created, including when changing answers or upgrading parameters. Two writes of the same answer should not produce the same encoded verifier.

### 7.2. When Verifying

1. Identify account and tenant from the server-controlled recovery context.
2. Apply attempt limits before invoking HMAC and Argon2.
3. Read the exact active record and check schema, scheme, key ID, and parameter bounds.
4. Normalize input using the record's version.
5. Compute HMAC using the exact pepper version.
6. Call the selected hashing library's verify function.
7. Before recording the result, check that the record has not been modified or revoked.
8. Record a time-bounded observation in the exact recovery request; do not grant reset authority from this result alone.
9. Clear temporary buffers where feasible and never log inputs.

Do not trust client-sent account IDs or question IDs without matching against the server-side challenge. A challenge should bind account, tenant, question set, record versions, purpose, and expiration.

If no record exists, do not disclose that via detailed responses. A dummy processing path with a valid dummy verifier can be used to reduce obvious timing differences, while still enforcing load limits. Absolute identical end-to-end timing across all network conditions cannot be promised.

## 8. Java Sketch for the Storage Layer

The following snippets are Java-typed pseudocode. Key service, hashing, and repository interfaces represent contracts to be implemented using vetted libraries; never write your own Argon2.

### 8.1. Versioned Normalization

~~~java
byte[] canonicalAnswerUtf8(SecretInput input, String version) {
    if (!version.equals("vi-answer-v1")) {
        throw new UnsupportedNormalizationVersion();
    }

    String raw = input.readForNormalization();
    inputRules.requireValidUnicodeAndBoundedSize(raw);

    String nfc = Normalizer.normalize(raw, Normalizer.Form.NFC);
    String stripped = stripAsciiSpacesAtEdges(nfc);
    String lower = stripped.toLowerCase(Locale.ROOT);
    String canonical = Normalizer.normalize(lower, Normalizer.Form.NFC);

    inputRules.requireNonEmptyAndBoundedSize(canonical);
    return strictUtf8Encode(canonical);
}

String stripAsciiSpacesAtEdges(String value) {
    int start = 0;
    int end = value.length();

    while (start < end && value.charAt(start) == ' ') {
        start++;
    }
    while (end > start && value.charAt(end - 1) == ' ') {
        end--;
    }
    return value.substring(start, end);
}
~~~

Do not replace `stripAsciiSpacesAtEdges` with a trim function using a different character set while keeping the same policy label. `strictUtf8Encode` must error on data that cannot be validly encoded; checks must also handle invalid surrogates.

The example uses `String` for readability, though immutable `String` objects cannot be reliably zeroed from memory. Clearing byte arrays reduces secret retention time somewhat; it does not prove all copies have vanished from the JVM. Manage heap dumps, crash dumps, profilers, and request lifetimes.

### 8.2. Creating a Verifier Record

~~~java
PreparedAnswer prepareVerifier(
        AuthorizedLegacyMaintenance operation,
        AnswerContext context,
        SecretInput input) {

    operation.requireCanMaintain(context.tenantId(), context.accountId());

    String normalizationVersion = "vi-answer-v1";
    String scheme = "hmac-sha256-argon2id-v1";
    String pepperKeyId = keyPolicy.currentAnswerPepperId();

    byte[] canonical = null;
    byte[] framedInput = null;
    byte[] prehash = null;

    try {
        canonical = canonicalAnswerUtf8(input, normalizationVersion);
        framedInput = framing.encodeAnswerContext(
            scheme, context, normalizationVersion, canonical);

        prehash = pepperService.hmacSha256(pepperKeyId, framedInput);

        // Library generates a fresh salt using a cryptographic RNG.
        String encoded = argon2.hashWithFreshSalt(
            prehash, approvedArgon2Parameters());

        return new PreparedAnswer(
            context, scheme, normalizationVersion, pepperKeyId, encoded);
    } finally {
        zeroIfPresent(canonical);
        zeroIfPresent(framedInput);
        zeroIfPresent(prehash);
        input.close();
    }
}
~~~

After preparation, the repository executes a conditional update based on `row_version` and still-valid authorization; audit logs are durably written alongside the change. If the version changed, do not overwrite; require reprocessing from the new state.

**AnswerContext** includes the IDs and question version used in the formula. Never take arbitrary domain tags, key IDs, or hash parameters from the client. **PreparedAnswer** must not contain plaintext or intermediate HMAC values.

### 8.3. Verifying and Returning a Bounded Result

~~~java
LegacyObservation checkLegacyAnswer(
        RecoveryContext recovery,
        UUID answerId,
        SecretInput input) {

    AttemptReservation attempt = null;
    byte[] canonical = null;
    byte[] framedInput = null;
    byte[] prehash = null;

    try {
        attempt = attempts.reserveBoundedAttempt(recovery);
        AnswerVerifier row = answers.requireBoundSnapshot(recovery, answerId);
        verifierPolicy.requireSupportedAndBounded(row);
        keyPolicy.requireAllowedAnswerPepper(row.pepperKeyId());

        canonical = canonicalAnswerUtf8(input, row.normalizationVersion());
        framedInput = framing.encodeAnswerContext(
            row.verifierScheme(), row.context(),
            row.normalizationVersion(), canonical);

        prehash = pepperService.hmacSha256(row.pepperKeyId(), framedInput);
        boolean matches = argon2.verify(row.encodedVerifier(), prehash);

        // Short transaction: verify challenge, row version, then record observation.
        return observations.recordIfStillCurrent(
            recovery, row.id(), row.rowVersion(), attempt,
            matches ? LEGACY_ANSWER_MATCH : LEGACY_ANSWER_NO_MATCH);
    } finally {
        zeroIfPresent(canonical);
        zeroIfPresent(framedInput);
        zeroIfPresent(prehash);
        input.close();
        if (attempt != null) {
            attempts.finishWithoutReleasingConsumedBudget(attempt);
        }
    }
}
~~~

The example illustrates the handling path for a valid record. An outer wrapper handles nonexistent records without disclosing state; attempt-finalization steps must be idempotent against repeated errors and not mask the original error. Timeouts are recorded per attempt-limiting policy.

**reserveBoundedAttempt** is an atomic operation on shared storage, preventing multiple instances from exceeding the attempt budget together. Never refund an attempt just because the request was canceled or timed out after counting began; otherwise, actors can exploit disconnects.

**recordIfStillCurrent** must re-check challenge state, expiration, account, tenant, and record version before recording the observation. A match result must not be returned as "account owner verified" or used to bypass remaining recovery conditions.

If multiple questions are used, external responses must not indicate which question matched. Processing steps should avoid creating obvious differences by stopping early at the first wrong answer, while also bounding total resources for the whole question set.

Do not use hand-rolled `String` comparison to verify hashes. Use the library's verifier with appropriate comparison; that alone does not make the entire endpoint constant-time.

## 9. Pepper Governance and Key Failure Scenarios

### 9.1. Where Are Keys Kept?

Pepper should be managed by an appropriate secret manager, KMS, or HSM. If the service supports non-exportable HMAC, the application should only be allowed to invoke it for the exact verification purpose; if the key must be loaded into process memory, accept and manage process-memory risks.

Never place pepper in:

- Another column or table in the same backup set as verifiers.
- Source code, container images, or widely shared configuration files.
- Startup logs, debug variables, or diagnostic responses.
- Development and production sharing the same key value.

Key IDs referenced by data must be checked against an allowlist of keys for the intended purpose. Never allow a record to point arbitrarily to a token-signing key or another tenant's key.

If HMAC runs in a separate service, API authorization is a critical boundary. That service should not become a general-purpose HMAC oracle callable by every microservice. Monitor load, authorize workloads, and restrict key usage scope.

### 9.2. When the Key Service Is Unavailable

Never try omitting pepper, never fall back to SHA-256, and never accept answers because "KMS is down." The appropriate outcome is that verification cannot currently be performed.

Users can be directed to another approved recovery method. Infrastructure errors do not automatically lower evidence requirements.

Operational metrics should distinguish mismatched answers from internal technical errors, while external messages disclose no details enabling state probing. Limit retries so a KMS outage does not cause a request storm.

### 9.3. Planned Rotation and Compromise Rotation

In this lesson's HMAC-before-Argon2id pipeline, an existing verifier's pepper cannot be changed merely by editing the key ID. The answer input is needed to regenerate the verifier under the new key.

A planned rotation workflow:

1. Create a new key for new writes.
2. Keep the old key in verify-only mode during an approved transition window.
3. When the user completes an independent strong authentication step and re-provides the answer, generate a new verifier if policy still permits keeping this data.
4. Flag unmigrated records for handling before the deadline.
5. Retire the old key only when no verifiable records permitted to verify still depend on it.

When a pepper is compromised, do not merely rotate the key and continue trusting all legacy answers. Assess whether the DB or backups were exposed alongside the key, disable the affected mechanism, and require recovery through appropriate independent evidence. Answers based on personal history usually cannot be made secret again.

Rotating a key used to wrap a secret in a keystore may not require user answers; that changes the key-wrapping layer, which differs from changing the pepper value participating in HMAC.

## 10. Anti-Guessing and Resource Limits

Strong storage does not block guessing via the API. Verification endpoints need attempt budgets bound to the account and recovery flow, not merely a cookie or an IP.

Reference implementation principles:

- Counters shared across instances and updated atomically.
- Closing tabs, starting new requests, or choosing other questions does not clear the account's attempt history.
- Have both short-term and long-term limits, with handling when under attack.
- Never return individual per-question match or mismatch responses within a question set.
- Do not allow endlessly re-picking the easiest question among registered ones.
- Limit concurrent HMAC and slow-hashing tasks.
- Set queue limits; overload returns a retry-later status, never falling back to a weaker check.

With a 64 MiB per-task configuration, 100 concurrent tasks require roughly 6,400 MiB just for Argon2 memory, excluding the JVM and the rest. This is a resource estimation for admission control design, not a performance benchmark.

If a request checks multiple questions, running all in parallel can multiply instantaneous consumption. Question count and scheduling must be bounded explicitly, rather than configuring only HTTP thread counts.

Verifier records are also untrusted data requiring validation. Never allow a tampered PHC string to request infinite RAM or iterations. Accept only configured schemes, versions, and parameter ranges; route invalid records to safe handling.

Do not apply indefinite full-account locks solely because strangers submit wrong answers. The abused recovery branch can be restricted while preserving legitimate sign-in capability.

## 11. Upgrading Legacy Data

### 11.1. Different Source Cases

| Existing data | Reference handling direction |
| --- | --- |
| Plaintext | Prioritize disabling or migrating in a controlled environment; delete all auxiliary copies |
| Decryptable encryption | If migration is permitted, decrypt in a restricted flow then generate verifier; avoid exporting intermediate files |
| Fast hash | Cannot recover answers from hashes via "decryption"; require fresh input or disable |
| Slow hash lacking version | Identify exact format from legacy contract before reading; do not try multiple algorithms arbitrarily |
| Slow hash with legacy parameters | Create new verifier from valid input during authorized maintenance conditions |
| Verifier under legacy normalization | Verify under legacy policy; changing policy requires fresh input and an explicit conversion operation |

Never build migrations by printing answers to console, exporting to CSV, or passing them through tickets. A successful technical conversion also does not erase data that previously appeared in logs and backups.

### 11.2. Avoid Confusing Rehashing with Wrapping Legacy Hashes

Suppose a legacy record holds the SHA-256 of an answer. Feeding that hash string through Argon2 can create a transitional format, but the result differs from Argon2 of the original answer. To use wrapping, a distinct scheme must be recorded and the risk of the old hash already having leaked must still be evaluated.

The reference design prefers generating verifiers directly from fresh input in an authorized context. Do not present hash wrapping as automatically fixing every weakness of legacy data.

If only `normalization_version` is changed in the DB without regenerating verifiers with matching data, users may be rejected even when entering their original answers correctly.

### 11.3. Concurrency and Atomicity

A verification request may start with `row_version = 7` while the user just deleted the question and created `version = 8`. Computation results from version 7 must not be used to record a valid observation for version 8.

Conditional updates must include tenant, account, record, version, and status. On mismatch, discard the result or require restarting from a fresh challenge; do not pick up the current record and overwrite it.

Changing a question set and invalidating related challenges should share a consistency boundary. Across separate services, versioned recovery configuration and an outbox can propagate events; consumers must still verify the version at decision time.

Storage migration is not account recovery authority. Entering a string that matches an old hash does not automatically entitle someone to receive a session or change MFA.

## 12. Logging, Backups, and Privacy

### 12.1. Preventing Data Leakage Outside the Primary Table

A system with an Argon2id column can still retain plaintext answers elsewhere:

| Channel | Easily leaked data | Control to build into design |
| --- | --- | --- |
| Request logs | JSON containing `answer` | Strip fields before logging; do not merely mask in the log viewer UI |
| APM and tracing | Body or local variables in spans | Never capture secret payloads and never use as tags |
| Exceptions | Input content in messages | Error messages contain no answers |
| DTOs and debuggers | Auto-generated `toString` | Use secret types with masked representations; restrict debug tools |
| Event bus and CDC | Propagated raw or verifier copies | Send only IDs, versions, and minimal business info |
| Support tickets | Screenshots, call recordings | Never request reading or sending answers |
| Test data | Production dumps | Use synthetic data, never real users' answers |

Verifiers are also sensitive data because they can be guessed against. Never expose hashes in admin APIs just because they are "not plaintext."

Backup, replica, analytics, and export functions must be evaluated separately. Pepper should not travel along the DB backup path. Backup read privileges and key usage privileges must be separated according to the actual operational model.

### 12.2. Data Deletion and Backup Restoration

Revoking a record must immediately stop it from being used for verification in active flows. Then process data deletion per appropriate retention policy, including replicas, caches, and downstream systems.

Immutable backups may still contain verifiers during their retention window. Restrict access, track expiration schedules, and have a mechanism to reapply deletion or revocation state upon restore, avoiding resurrecting disabled answers.

Audits usually only need ID, timestamp, actor, version, and change type. Old answers do not need to be retained to prove a change occurred.

## 13. End-to-End Example

A legacy application holds security questions for user Minh. The transitional goal is to protect existing data while moving the user toward an accepted recovery method.

1. After an independent strong authentication step, Minh enters an authorized maintenance flow.
2. The system normalizes input per `vi-answer-v1`, preserving diacritics.
3. Computes HMAC within the context of tenant, account, question version, and record.
4. Generates Argon2id with a fresh salt; stores only the encoded verifier and necessary metadata.
5. When a recovery request arrives, the server creates a time-bounded challenge and maintains a shared attempt budget.
6. Minh enters the same answer using a different canonical Unicode form; NFC produces the same normalized value.
7. If the verifier matches and the record has not changed, the server records a bounded observation for that challenge.
8. The recovery workflow still requires independent evidence per policy before granting authority to replace an authenticator.
9. Once the alternative method is properly established, the system disables legacy question data and related challenges.

If in step 7 the pepper service fails, the result is inability to verify. If Minh omits diacritics, producing a string differing from registered data, the system does not try an unaccented variant. If the database is stolen, the incident response team evaluates verifiers, keys, logs, and backups; never conclude "it is hashed so there is no impact."

## 14. Invariants to Maintain

A storage design can be described by the following invariants:

- No readable answer or cheaper fingerprint sits alongside the verifier.
- Every verifier creation uses a fresh random salt; pepper lives outside the DB and is managed by version.
- Verification uses the record's exact scheme, normalization version, context, and key.
- Wrong answers, technical errors, and stale records never grant recovery authority.
- Deleted or replaced records are never verified using old challenges.
- Guessing attempts cannot be regenerated by changing sessions, requests, or instances.
- Replacing, upgrading, and revoking do not copy secrets into logs or audits.
- An answer match never replaces the evidence needed to reset passwords, MFA, or passkeys.

Storage protection mitigates a specific set of risks. The long-term goal of account recovery flows remains using appropriate evidence and controlling permissions, tokens, and sessions throughout the entire process.
