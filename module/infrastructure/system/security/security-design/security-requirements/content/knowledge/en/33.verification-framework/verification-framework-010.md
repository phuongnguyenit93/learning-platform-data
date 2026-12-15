# Cryptography Requirements

## 1. Cryptographic Specifications Start from Protection Goals

**Cryptography** provides mechanisms such as encryption, message authentication, signatures, hashing, and key derivation. Security requirements must define the properties to achieve, protected data, and relevant adversaries, rather than merely naming an algorithm.

Saying "data must be encrypted with AES" does not specify the mode, key generation and storage, nonce, integrity, tenant binding, error handling, or recovery conditions. An implementation using AES can still choose an improper mode, reuse nonces, or allow unauthorized principals to invoke decryption.

In the **Verification framework** chapter of the security requirements module, the goal is to turn risks into concrete, measurable, verifiable conditions. This lesson references requirement groups of **ASVS 5.0.0 V11**, while building an illustrative product profile. ASVS emphasizes inventory, reliable cryptographic implementation, key lifecycles, and adaptability when mechanisms must change. [Source: ASVS 5.0.0 — V11 Cryptography](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x20-V11-Cryptography.md).

The running example is storing sensitive reports in object storage. Anyone holding a storage copy must not read contents from stored bytes alone; tampering with ciphertext or moving it to another report/tenant must be detected; only authorized callers may request decryption.

### Learning Objectives

After this lesson, learners will be able to:

1. Select protection properties and mechanism types suited to each asset.
2. Write profiles with clear algorithms, parameters, formats, key scopes, and failure behavior.
3. Specify key generation, usage, rotation, revocation, recovery, and destruction.
4. Link requirements to enforcement points and test evidence.
5. Distinguish proper implementation of one mechanism from whole-system security conclusions.

## 2. Choosing the Right Properties and Mechanisms

### 2.1. Mechanisms Do Not Substitute for One Another

| Mechanism | Primary Property | What Is Not Automatically Guaranteed |
|---|---|---|
| Encryption | Keep contents confidential from parties without the key | Integrity if encryption mode lacks authentication; caller permissions |
| AEAD | Authenticated encryption with associated-data binding | Automatic replay prevention or business permission checks |
| Unkeyed hash | Produces digests supporting suitable security constructs | Origin authentication against an adversary able to alter both data and digest |
| MAC/HMAC | Authentication/integrity among parties sharing a key | Identifying the exact signer within a key-sharing group; verifiers can also compute MACs |
| Digital signature | Message verification against corresponding public key | Content confidentiality; identity trust without trust binding |
| Password hashing/KDF | Increases password-guessing cost and supports verification | Guaranteeing weak passwords are never guessed; replacing rate limits |
| TLS or protected channel protocol | Protects data on the wire and verifies peers per config | Protecting stored copies or an already compromised endpoint |

Each purpose needs an appropriate dedicated key, context, and policy. Never reuse one secret string simultaneously as encryption key, MAC key, and token signing key merely because libraries accept identical byte types.

### 2.2. Placing Protection Layers Against the Right Adversary

Volume encryption can address scenarios like lost hardware or raw storage copies, yet does not stop a process granted volume read permissions. Application-layer encryption can reduce storage-reader exposure, yet an application process holding decryption permissions still requires protection.

OWASP recommends selecting encryption layers per threat model and preferring authenticated modes where appropriate. [Source: OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html).

In the example, encrypted objects do not replace report authorization. If the API lets user A request decryption of B's report, data still leaks through the authorized decryption function itself. Specify controls over ciphertext reads, key usage, and plaintext receipt.

## 3. Threat Model and Requirement Profile

### 3.1. Scenarios Requiring Control

| Risk ID | Scenario | What Must Be Verified |
|---|---|---|
| R1 | Theft of storage, backups, or transit channels | In-scope copies alone do not suffice to recover unauthorized contents |
| R2 | Tampering with ciphertext, metadata, or swapping data across contexts | Authentication mechanism detects it and emits no plaintext before verification |
| R3 | Improper key/nonce generation or reuse past bounds | Generation source, uniqueness scope, and behavior on retry/restart |
| R4 | Unauthorized principal uses keys or misuses environment/purpose | Policy at application and key service, exact resource binding |
| R5 | Key compromise, faulty rotation, or premature old-key destruction | End-to-end revocation, migration, and data recoverability |
| R6 | Wrong primitive, parameters, or custom unreviewed mechanism | Approved profile and implementation, appropriate tests |
| R7 | Decryption, key-service, or oversized-input errors create oracles/leaks | Safe error handling, resource bounds, and no protection-dropping fallback |
| R8 | Reports/tests target wrong revision or miss rarely used crypto paths | Inventory and evidence bound to artifact/configuration/platform |

### 3.2. What Fields Does a Cryptographic Requirement Need?

| Field | Examples to Clarify |
|---|---|
| Data and lifecycle | Which reports, exports, temp files, logs, and backups are in scope? |
| Properties and adversary | Confidentiality against storage readers, tamper detection, anti-forgery, or anti-replay? |
| Profile | Algorithm/mode, key length, tag, nonce, and permitted formats/versions |
| Key binding | Which key, who may use it, environment/tenant/purpose, and lifetime |
| Authenticated data | Which metadata enters AAD/MAC/signatures; their authoritative sources |
| Errors and limits | When to reject, which data stays undisclosed, contracted byte/time/RAM limits |
| Lifecycle | Rotation, compromise, historical decryption, migration, and destruction conditions |
| Evidence | Test vectors, negative tests, reviews, provider configs, audits, and recovery |

An algorithm choice must be evaluated alongside actual key sizes and parameters, not algorithm names alone. If the product requires validated cryptographic modules, verify the exact module/version/mode configuration; using an approved algorithm name does not prove the entire application holds that certification.

## 4. Algorithm Profiles, Randomness, and Nonces

### 4.1. Approved Profiles and Rejection Capability

Applications need profile allowlists by purpose and version. Callers must not pick arbitrary algorithms, shrink tags, swap modes, or supply keys to bypass policy. Unknown profiles, invalid parameters, or invalid metadata must be rejected per contract.

The name "AES" does not sufficiently specify safe encryption. For new data in the example, the team selects a managed AEAD profile; never auto-fallback to another mode when a provider lacks support. Legacy mechanisms supporting migration need read-only scope and retirement conditions, never reopened for new writes.

### 4.2. Randomness Must Match Purpose

| Value | Requirements to Clarify |
|---|---|
| Secret keys | Trusted CSPRNG/key-generation source, adequate length, and usage scope |
| Unguessable tokens | Entropy per profile; Base64/hex encoding adds no entropy |
| Nonces/IVs | Uniqueness/unpredictability rules exact to the algorithm; never apply one rule to every mode |
| Password salts | Unique per record per password-hashing mechanism; not a secret key |

In Java, an API like `SecureRandom` is an example of a suitable source for cryptographic needs when used properly; regular PRNGs meant for simulation must never substitute for security keys/tokens. [Source: OWASP Cryptographic Storage — Secure Random Number Generation](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html#secure-random-number-generation).

Never seed cryptographic generators with timestamps, user IDs, or constants. When generation fails, dependent operations must stop per policy rather than using default strings. Distribution tests or observing zero collisions in a finite sample do not prove a source is cryptographically secure.

### 4.3. GCM Uniqueness Must Be Designed

With GCM, IV/nonce values must never repeat across encryptions under the same key. Violations break confidentiality/integrity guarantees; finite random nonces still need volume bounds and suitable design rather than assuming zero collision probability. AAD is authenticated but not encrypted. [Source: NIST SP 800-38D](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-38d.pdf).

A design sharing one key across many records must manage invocation limits, nonce strategies, and durability across restarts, multiple instances, restores, and retries. Never track a counter solely in single-process RAM.

The illustrative profile below chooses issuing a fresh DEK for each encryption of an immutable object version, paired with a single-use encryption ticket. If retrying a failed encryption, acquire a fresh DEK/nonce; if re-transmitting already completed ciphertext, that is copying bytes rather than re-encrypting plaintext under the same key/nonce pair.

## 5. Example: Envelope Encryption for Reports

### 5.1. Contract of the Illustrative Profile

**DEK** is a Data Encryption Key; **KEK** is a Key Encryption Key protecting data keys. Envelope encryption keeps ciphertext alongside a wrapped DEK while the KEK is managed under its own policy. This example is an architectural specification; implementations must use reviewed libraries/formats and wrap mechanisms rather than inventing custom primitives or cryptographic protocols.

| Attribute | Example Profile `report-aead-v1` |
|---|---|
| Content | One immutable report version, max 1 MiB plaintext |
| Encryption | AES-256-GCM via approved implementation |
| DEK | 256 bits, generated from trusted source, fresh per encryption |
| Nonce | 96 bits, per accepted generation mechanism; DEK ticket used for at most one encryption |
| Tag | 128 bits; shortened tags rejected |
| AAD | Version/profile, environment, tenant, report ID, object version, and purpose in specified canonical representation |
| DEK wrapping | Key service/KMS with matching key binding and authenticated context |
| Key access | Workload identity for exact environment/purpose plus verified report permission |
| DEK caching | Not retained across requests in the example baseline profile |
| Non-body metadata | Max 8 KiB per profile schema; validated prior to unbounded allocation |

Lengths and limits in the table are an illustrative profile, not substitutes for product-specific assessment. `1 MiB = 1,048,576 bytes`, `1 KiB = 1,024 bytes`. Actual formats must define limits on decoded bytes, headers, and how parsers validate before allocating.

### 5.2. Metadata Sufficient for Verification and Recovery

```yaml
envelope_version: 1
crypto_profile: report-aead-v1
key_ref: kms://production/report-data
key_version: immutable-version-reference
wrapped_dek: BASE64_PLACEHOLDER
nonce: BASE64_PLACEHOLDER
ciphertext: BASE64_PLACEHOLDER
tag: BASE64_PLACEHOLDER
context:
  environment: production
  tenant_id: tenant-fixture
  report_id: report-fixture
  object_version: version-fixture
  purpose: report-storage
```

This is a descriptive schema, not a verbatim KMS format. Placeholders are not real keys, nonces, or ciphertexts. Metadata is not inherently secret yet still needs authorization and integrity; tenant/report IDs can also be sensitive depending on the system.

AAD must use a unique specified representation, such as length-delimited versioned encoding rather than ambiguous string concatenation. Readers construct expected context from identity and authoritative records rather than trusting all self-declared envelope `context`.

Wrap fields may need updating during KEK rewrapping. Profiles must separate immutable context authenticated by AEAD from wrap metadata protected by the key service's wrap/binding mechanism. Never accidentally place mutable wrap fields inside AAD and assume they can change without re-authenticating data.

### 5.3. Reference Read and Decrypt Flow

```text
read_report(request):
    context = verified_identity_and_tenant(request)
    grant = authorize_exact_report_version(context, request.report_id)
    envelope = load_bounded_envelope(grant.object_reference)
    profile = require_approved_profile_and_schema(envelope)
    expected = build_canonical_context_from_trusted_record(grant, profile)
    require envelope.context matches expected
    require key_reference_is_allowed_for(grant, profile, envelope.key_ref)

    dek = NONE
    try:
        dek = key_service.unwrap_as_authorized_workload(
            envelope.wrapped_dek,
            allowed_key_version=envelope.key_version,
            authenticated_context=expected
        )
        plaintext = approved_aead.decrypt_and_authenticate_complete(
            key=dek,
            nonce=envelope.nonce,
            ciphertext=envelope.ciphertext,
            tag=envelope.tag,
            aad=expected,
            profile=profile
        )
        audit_success_without_sensitive_values(grant, envelope.key_version)
        return plaintext_to_authorized_consumer(plaintext)
    finally:
        release_key_material_with_platform_supported_protection(dek)
```

Functions express responsibility contracts, not built-in APIs. Business permissions must be checked before invoking decryption capabilities; the key service must also enforce workload permissions. `key_ref`/version from the envelope may only be used after binding against allowed sets, never becoming an arbitrary unwrap oracle under system privileges.

Never release plaintext to callers, downstream parsers, or logs before tag verification completes. If streaming APIs might emit bytes before authentication completes, buffer privately with bounds or use an evaluated framing scheme with an explicit authentication contract; never skip this merely to save RAM.

AEAD does not automatically prove data is the latest version or that an operation has not occurred before. Expected object versions, access rights, and replay/freshness conditions must come from application contracts. Copying a valid envelope to another record must not open read access since the tag remains valid only under the original context.

### 5.4. Write Flow and Single-Use Encryption Tickets

```text
write_report_version(request):
    grant = authorize_new_immutable_version(request)
    plaintext = receive_and_validate_bounded_report(max_bytes=1MiB)
    expected = canonical_context_from_authoritative_grant(grant)
    ticket = issue_fresh_data_key_ticket(grant, expected, report_aead_v1)

    try:
        # Durable state transition prior to invoking primitive.
        require consume_ticket_atomically_for_one_encryption(ticket)
        sealed = approved_aead.encrypt_and_authenticate(
            key=ticket.dek,
            nonce=ticket.nonce,
            plaintext=plaintext,
            aad=expected,
            profile=report_aead_v1
        )
        envelope = assemble_bounded_envelope(sealed, ticket.wrapped_key, expected)
        persist_and_publish_exact_immutable_version(envelope, grant)
    finally:
        retire_ticket_even_if_attempt_outcome_is_unknown(ticket)
        release_key_material_with_platform_supported_protection(ticket.dek)
```

Tickets are coordination objects of this illustrative design, not default guarantees of KMS or AEAD. They bind DEK, nonce, purpose, and object version; issuing fresh tickets must genuinely generate fresh key material via approved mechanisms. A ticket must never replay across restarts, restores, or retries. If consumption status is unknown, retire the ticket and issue a fresh one rather than retrying with the same material.

The single-encryption limit does not limit how many times a stored valid ciphertext may be read. Retries transmitting an already completed envelope may resend those exact bytes; preserve identical contents and bindings without re-invoking the primitive on potentially modified plaintext. Two workers racing on the same report version need publish/idempotency controls so only the permitted outcome is published.

This design reduces tracking millions of nonces under a shared DEK, yet still relies on generator quality, ticket mechanisms, and key scoping. Tests must actively force duplicate ticket consumption to verify blocking; merely sampling distinct DEKs/nonces does not prove correctness.

## 6. Key Lifecycle, Rotation, and Recovery

### 6.1. Separating Keys and Responsibilities

Key inventories must record purpose, environment, consumers, algorithm/profile, key ID/version, permitted usage locations, dependent data, and owner. Never store raw keys in the inventory. Generation/wrap/unwrap, policy administration, and key destruction rights must follow duties rather than bundling into broad runtime principals.

OWASP guides lifecycle key management across generation, distribution, storage, compromise, recovery, and destruction. [Source: OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).

Keys across production/staging and across encryption/MAC/signing must be separated by design. If deriving keys for distinct purposes, use an approved KDF and domain separation; never slice substrings or ad hoc hashes from a master secret.

### 6.2. Rotation Is Not a Single Operation

| Change | What Can Stay Intact? | What Must Be Verified |
|---|---|---|
| Rewrap DEK with new KEK | DEK and ciphertext can stay if profile allows | New wrap/context/version, new permissions, and timely old-data reads |
| Replace DEK or data encryption profile | Old ciphertext/tags cannot be assumed kept | Re-encrypt with fresh key/nonce and controlled metadata updates |
| Replace signing/MAC key | Old messages may still need verification per policy | Trust, acceptance windows, revocation, and replay/freshness |
| Revoke key usage permissions | Does not undo prior plaintext or stolen keys | Block new ops, caches/consumers, and scope of exposed data |

Rewrapping does not fix a compromised DEK, since DEK and ciphertext can remain identical. On suspected DEK compromise, assess affected data and re-encryption/capability revocation plans; on KEK compromise, assess which DEKs the adversary could have unwrapped.

Revocation requirements need deadlines and enforcement points. For instance, a product might require blocking new decryption ops within 5 minutes of accepting an authoritative revocation command. Use that figure only when provider, caches, jobs, and current permissions prove compliance; it never means previously read copies were recalled.

### 6.3. Never Destroy Keys While Data Still Depends on Them

Historical ciphertexts and backups may need older key versions. Processes must identify migrated data, retention windows, copies still needing decryption, and restore tests confirming recoverability. Keys retired from new writes may still require restricted historical read rights.

Premature destruction causes data loss; keeping all keys indefinitely with broad permissions raises risk. Crypto-erasure also requires proving coverage of copies and related keys, never concluding a delete-key command erased all pre-existing plaintext/dumps.

In managed-memory runtimes, limit retention duration and copies of keys/plaintext using appropriate platform APIs to release or clear where feasible. Never promise absolute zeroization of every copy across GC, swap, or crash dumps unless the platform supplies that evidence.

## 7. Specifications per Cryptographic Purpose

### 7.1. Password Hashing Differs from Recoverable Data Encryption

For login passwords, the goal is usually verification without retaining recoverability of the original password. Use password hashing with salts and appropriate cost; plain fast hashes or reversible encryption are not default choices here. [Source: OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

A password hashing profile must specify:

- Permitted algorithm and version; e.g., choosing Argon2id must state approved memory, iteration, and parallelism parameters.
- Per-record unique salt generation, storing parameters with hashes, and pepper management if designed.
- Input, concurrency, and CPU/RAM bounds plus overload behavior so authentication endpoints do not become resource exhaustion targets.
- Verification of legacy records, parameter upgrades upon valid authentication, and rejecting disallowed formats.
- Reset workflows when verification conditions are lost; never attempt "hash decryption" to recover passwords.

Parameters must come from current guidance and benchmarks on target infrastructure. This lesson sets no single cost number for all products. Lowering cost under high load or falling back to fast hashes without policy weakens protection and must be blocked per contract.

Salts need not be secret and do not replace peppers/keys. If using a pepper, specify separate sourcing, read permissions, rotation, and loss/leak handling; rotating peppers may be impossible across all records without user passwords or matching migration plans.

### 7.2. Hashes, MACs, and Signatures Need Proper Data Binding

A digest stored beside a file helps identify content, yet anyone able to modify both file and digest can replace both together. If authentication against such an adversary is needed, use a mechanism with proper trust/key binding rather than calling checksums trusted origin proof.

For MACs/signatures, profiles must define authenticated bytes, canonicalization, version, purpose, sender/receiver identities, and key selection. Merely `signature_valid=true` does not prove the message targets this service, remains valid, or is authorized for the current action.

For example, a report-export confirmation message may need bindings for `issuer`, `audience`, `report_id`, `object_version`, `action`, expiry, and message ID. Anti-replay needs tracking/rejection or matching idempotency contracts; a valid signature does not prevent replay.

`key_id` inside messages is untrusted input. Verifiers look up keys only within authoritatively configured key/issuer/purpose sets, never fetching arbitrary key URLs supplied by callers. Permitted algorithms must also come from policy; never let messages downgrade to unauthenticated modes.

When comparing MACs or secret values, use constant-time verification/comparison primitives from the library and evaluate side channels in execution context. One timing test showing no variance does not prove code stays constant-time across all runtimes, compilers, and hardware.

### 7.3. Public-Key Cryptography and Channel Protocols

Determine whether signatures, key agreement, or hybrid encryption are needed; a key-agreement primitive alone does not supply ciphertext formatting, peer authentication, or anti-replay. Prefer reviewed protocols and implementations rather than stitching primitives into a custom protocol.

For TLS, maintain a dedicated channel profile: accepted versions/suites, trust stores, peer identity checks, certificates, rotation, and verification-failure behavior. A passing AES-256-GCM storage profile does not prove the HTTP client verifies hostnames properly.

Switching to a newly named algorithm does not automatically prepare a system for future risks. When data needs long-term confidentiality or relies on public keys, transition plans must cover protocols, key wrapping, libraries, message sizes, and interoperability. Specific choices must follow standards and implementations accepted at adoption time.

## 8. Error Handling, Resources, and Data in Use

### 8.1. Fail Securely at Every Dependency Point

Errors like unknown profiles, disallowed key versions, unwrap denials, invalid tags, wrong-length nonces, or generator failures must yield zero plaintext and publish no partial writes. Never try every key, swap algorithms, disable tag checks, or write plaintext "to keep the service running."

An envelope may fail parsing prior to invoking crypto. Check schemas, duplicate fields, lengths, and types before large allocations or calling the key service. Never trust a declared `length` field to allocate unbounded RAM; count actual bytes along specified boundaries.

The example profile uses max 1 MiB plaintext, matching max 1 MiB GCM ciphertext, and a separate 16-byte tag. Metadata max 8 KiB is measured in canonical storage form, covering context, key references, wrapped DEK, nonce, and non-ciphertext/tag fields; transport encoding needs a separate wire ceiling due to Base64 overhead. Profiles must match actual provider wrap blob sizes rather than assuming all KMS outputs share one size.

Decryption failures must never leak temporary plaintext into responses, logs, events, or downstream parsers. Private staging also needs permissions, quotas, and cleanup; writing plaintext to a world-readable temp file fails requirements even before HTTP return.

### 8.2. External Errors and Internal Evidence

Responses to callers must not leak key material, internal states, or details enabling oracle probing. Systems may record structured error codes in permissioned audits so ops can separate data-authentication failures, missing permissions, and provider outages.

Hiding messages alone does not stop all oracles: response timing, size, and side effects must also be examined. Never claim "side-channel free" solely because all errors return identical strings or status codes.

Key service calls need quotas, deadlines, concurrency caps, and contracted retries. For example, implementations might set max 3 seconds per unwrap and 5 seconds for the entire read operation, with zero auto-retries in the baseline profile. These are illustrative budgets needing per-component measurement; API timeouts do not prove background calls or buffers stopped/cleaned up.

### 8.3. Plaintext in Memory and Observability

Encryption at rest or in transit does not eliminate plaintext during processing. Identify where plaintext appears: buffers, heaps, temp files, caches, swap, diagnostics, and crash dumps. Process isolation, read permissions, and minimizing unnecessary retention belong to the threat model.

Audits need principal/workload, environment, purpose, resource/version ID, profile/key version, decision, and correlation IDs. Never log DEKs/KEKs, passwords, plaintext, raw tokens, or full payloads. Even AAD or IDs may need privacy policies; never assume all metadata is public.

## 9. Verification Framework and How to Reference ASVS

### 9.1. Versioned Requirement Links

IDs in the table reference **ASVS 5.0.0**; summaries guide cross-referencing without replacing official clause text or proving full level compliance. [Source: ASVS 5.0.0 — V11 Cryptography](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x20-V11-Cryptography.md).

| Reference | Focus of Comparison |
|---|---|
| `v5.0.0-11.1.1`, `v5.0.0-11.1.2` | Key policy/lifecycle and scoped inventory |
| `v5.0.0-11.2.1`, `v5.0.0-11.2.2` | Evaluated implementations and transition capability |
| `v5.0.0-11.3.3`, `v5.0.0-11.3.4` | Modification protection and nonce/IV usage |
| `v5.0.0-11.4.2`, `v5.0.0-11.5.1` | Password hashing and unguessable values |

`CR-*` and `AC-*` IDs below are illustrative product requirements/tests. One CR may contribute to multiple standard items or span authorization, data, and operations beyond V11. Never treat every decision in the illustrative profile as verbatim ASVS obligations.

### 9.2. Four Evidence Layers to Coordinate

| Layer | What to Verify | Evidence Limitations |
|---|---|---|
| Decisions/architecture | Data, threat model, profiles, key bindings, and lifecycles locked | Existing docs do not prove code obeys them |
| Code/library/provider | Primitives called with right parameters, generators, permissions, and configs | Library names do not prove all wrappers/paths are right |
| Functional and negative tests | Ciphertext tampering, wrong context, unauthorized calls, KMS/RNG faults, resources | Finite tests do not prove mathematical strength or eliminate all side channels |
| Operations/recovery | Rotation, revocation, restore, migration, and audits | Swapping an alias does not prove data/backups switched keys |

Independent test vectors or known-answer tests confirm primitives/wrappers process bytes and parameters accurately within scope. Round-trip tests alone only confirm two sides of one implementation agree; matching bugs on both sides can still pass round-trips.

Never evaluate algorithm strength by "running brute force unsuccessfully for a few hours." Mechanism selection must rest on standards, analysis, and accepted implementations; product tests focus on integration, parameters, permissions, formats, and failure behavior.

### 9.3. Results Must Bind to Exact Targets

Records need requirement/profile versions, artifact/revision, library/provider/config, platform, test key resources, methods, expected/actual, and accountable owners. Never put production keys in evidence.

Uninventoried crypto paths or inaccessible providers require unverified/blocked status. N/A needs justification that the condition is absent; missing tests is not N/A. Risk acceptance is a separate decision, never turning a violating requirement into PASS.

## 10. Risk, Requirement, and Acceptance Evidence Matrix

The requirements below specify the report profile and other crypto uses if present in the application. Data owners own protection scope; app teams own permissions, formats, and integration; key-service platform owns capabilities and key lifecycles; security teams support profiles and verification. Specific responsibilities must be assigned to concrete principals upon adoption.

| ID / Risks | Verifiable Requirement | Enforcement Point | Acceptance Evidence |
|---|---|---|---|
| CR-01 / R1, R8 | Maintain an inventory of in-scope use cases/keys/profiles/certificates, protection goals, data, and owners; store zero raw keys in inventory. | Design and inventory management | AC-01: real crypto paths reconcile against records and uncover gaps. |
| CR-02 / R6 | Use approved profiles and implementations; new writes use only active profiles, rejecting out-of-policy profiles/params without auto-downgrade. | Crypto wrappers and provider configs | AC-02: unknown profiles, truncated tags, or legacy modes cannot write new data or fall back. |
| CR-03 / R3 | Keys/tokens use approved generators; GCM profiles uphold per-key nonce rules across retries/restarts/restores; example ticket encrypts at most once. | Key gen, ticket store, and AEAD wrapper | AC-03: generator faults or ticket reuse blocked; retries never encrypt under old pair. |
| CR-04 / R2 | Ciphertext and context must authenticate; expected AAD comes from authoritative sources; emit zero plaintext before verification completes. | AEAD, envelope parser, and downstream sinks | AC-04: altering bytes/tag/nonce/AAD or swapping tenant/report fails without plaintext leaks. |
| CR-05 / R4 | Before decryption, verify report permissions and key/purpose/environment binding; key service enforces workload rights, rejecting arbitrary key refs. | API/service and key service | AC-05: unauthorized callers never reach unwrap; wrong-environment principals rejected independently by key service. |
| CR-06 / R5 | Rotation/revocation have deadlines and scope; illustrative profile blocks new decryptions using revoked permissions within max 5 minutes, without caching DEKs across requests. | Key policy, consumers, and ops | AC-06: measure actual rights at consumer/provider, distinguish rewrap from DEK rotation, no revival of old permissions. |
| CR-07 / R1, R5 | Do not destroy historical keys while data/backups depend on them; test restores and verify migration/retention preconditions prior to destruction. | Key lifecycle and data recovery | AC-07: retained sample data remains readable under proper permissions; premature destruction blocked by workflow. |
| CR-08 / R6 | If storing login passwords, use approved password-hashing profile with salt/cost/version and upgrade plan; never use fast hashes or reversible encryption by default. | Auth component and param policy | AC-08: params/salts/upgrades accurate, no cost-lowering fallback; load stays within budget. |
| CR-09 / R2, R6 | MACs/signatures verify exact bytes, trust/key/purpose; freshness/replay enforced under dedicated contracts; messages never choose out-of-policy keys/algorithms. | Verifiers and business state | AC-09: wrong key/issuer/audience/purpose and out-of-contract replays rejected. |
| CR-10 / R7 | Parse/auth/KMS/RNG errors publish no plaintext or partial data; profile caps 1 MiB plaintext, 8 KiB metadata, and specified 3s/5s unwrap/read budgets. | Parser, supervisor, storage, and error handler | AC-10: byte bounds, timeouts, and per-step faults handled finitely without leaks or fallbacks. |
| CR-11 / R1, R7 | Keys/plaintext/secrets never written to logs, traces, dumps, or unauthorized temp files; audits preserve IDs/decisions for investigation. | Runtime, diagnostics, audit, and storage perms | AC-11: fixture markers protected across in-scope outputs while audits remain traceable. |
| CR-12 / R5, R8 | Maintain profile/key transition plans and evidence bound to artifact/configuration; migrations/rollbacks never reopen banned write profiles or skip permission checks. | Migration, gates, and release/restore | AC-12: historical reads obey policy, new writes obey active profile, mismatched evidence rejected. |

Do not treat this table as a complete check for ASVS V11 or the whole application. For example, systems using TLS or crypto in specialized processing environments still need requirements and evidence fitting that scope. Passing `CR-04` does not prove `CR-05` on permissions or `CR-07` on recovery.

## 11. Tests and Acceptance Criteria

### 11.1. Environment and Oracles

Use test key resources, tenant A/B fixtures, immutable object versions, exact target library/provider versions, and a test key service whose decisions are observable. Never use production keys, passwords, or data to demonstrate flaws.

Observe at least appropriate points: key grant/unwrap calls, AEAD wrappers, plaintext sinks, object states, audits, and background tasks. Sinks receiving test data must record whether any bytes were published prior to verification completion; HTTP codes alone are insufficient oracles.

Fixture keys in known-answer tests may be fixed to compare expected bytes, yet must never enter production key-generation paths or carry fixed-nonce mechanisms into live configurations. Keep test fault injection separate from anything callers can toggle in production.

### 11.2. Detailed Acceptance Cases

**AC-01 — Inventory and protection scope, traces to CR-01.**

Reconcile inventory against code/configuration and in-scope API, worker, and backup/restore paths. Add an unrecorded signing/MAC fixture or crypto helper; the profile must record the gap and remediation owner rather than assuming only one encryption path exists. Each key/profile must identify allowed data and environments plus prohibited locations. Inventory/reports contain zero raw keys.

**AC-02 — Profiles and implementations, traces to CR-02.**

For valid profiles, run known-answer tests with independent expected sources for primitives/wrappers and envelope integration tests. Probe unknown profiles, wrong key lengths, under-12-byte nonces, or under-16-byte tags in the report profile; operations must reject per contract. Disable profile support at the provider: system must not switch to unauthenticated modes or write plaintext. If a read-only legacy profile exists for migration, attempting new writes with it must be rejected.

Passing round-trips are useful sanity checks yet do not replace known-answer tests or implementation source checks. If validated modules are required, evidence must name the exact module/version/mode in use, not merely algorithm names in configs.

**AC-03 — Generators and single-use guarantees, traces to CR-03.**

Fault the DEK generator/issuer and verify zero fallback to constants, timestamps, or default keys. Two workers race to consume one ticket: at most one worker may invoke the encryption primitive with that ticket's material. Retry consumption after restarts, restores, and unknown prior outcomes; old tickets must reject while retries pull fresh material.

Retry uploading an already completed envelope: system resends exact persisted bytes without re-encrypting plaintext under the same key/nonce pair. Verify ticket issuers genuinely generate DEKs per design; fresh ticket tokens internally returning the same cached key fail requirements. Observations use fixture ticket/key-version IDs or controlled instrumentation, never logging real DEKs.

**AC-04 — Tamper resistance and context mismatch, traces to CR-04.**

Create a valid envelope for report A/version V1 then flip one bit at a time in ciphertext, tag, nonce, truncate content, and alter AAD. Every invalid variant must fail authentication or reject earlier without releasing plaintext to responses/parsers/events/logs. Control test confirms intact envelopes decrypt accurately for authorized callers.

Copy an intact envelope to another report or tenant B, changing self-declared metadata to match the new context: expected context from authoritative records must still block mis-bound decryption. Restoring a V1 envelope into a position expecting V2 must be blocked by version/freshness checks; a valid tag under V1 context never proves V1 is current.

For streaming adapters, intentionally corrupt the trailing tag after producing partial internal plaintext; external sinks must receive zero unauthenticated plaintext. This is an API integration check, not just checking that the primitive throws at the end.

**AC-05 — Permissions at two enforcement points, traces to CR-05.**

Caller A probes B's report, a same-tenant report lacking permission, and an out-of-allowlist key reference. Unauthorized report paths must reject prior to unwrap; envelope fields must never pick broader KMS keys. Next, use a staging fixture principal calling the production-fixture key service directly: the provider must reject even when application checks are bypassed.

Verify authorized callers with valid bindings still read properly. A key service granting workload rights unaware of per-report permissions never replaces business authorization; both conditions need matching evidence.

**AC-06 — Rotation, rewrap, and revocation, traces to CR-06.**

Rewrap a wrapped DEK from an old KEK version to a new one per profile: immutable ciphertext/AAD can remain intact and data stays readable under proper permissions. Then rotate DEKs: new ciphertext/tag must be generated with a fresh key/nonce pair rather than only editing `key_version` in the envelope. Test cases must distinguish these two operations with actual evidence.

Commit an authoritative revocation command at `t0`, keeping some in-flight requests and issuing new requests across instances. Within at most 5 minutes of `t0`, zero new decryption ops under revoked permissions may succeed within specified scope; key service and consumers must not reuse cached DEKs across requests. Separately define handling for requests accepted before `t0` and delivered plaintext, never claiming those copies were recalled.

Old jobs or restoring old configurations must not reactivate permissions. If providers cannot meet this target, record the requirement unmet or redesign via process rather than merely measuring command-send time.

**AC-07 — Historical keys and restore, traces to CR-07.**

Create fixture data/backups under two key versions, shift new writes to the newer version, and restrict the old key to historical-read policy. Restores in authorized environments must read valid retained data; unauthorized principals stay denied. Prior to destroying old keys, workflows must check whether dependent data/backups remain.

Destruction requests while dependencies remain must not execute as routine maintenance. After satisfying retention/migration conditions, test destruction on fixtures and verify expected consequences. Never use fixtures rendered undecryptable as evidence production will always recover.

**AC-08 — Password hashing, traces to CR-08.**

If the app stores passwords, create two records with the same fixture password: unique salts and records storing algorithm/params/version needed to verify. Check cost configs match profile, wrong passwords, oversized inputs, and concurrent load within auth budgets. Never try proving strength by failing short brute-force runs.

Authenticate an allowed legacy record and upgrade per plan; new records use the active profile and still verify accurately. Missing algorithms at providers or high load must not trigger fallbacks to fast hashes/lower costs against policy. If the real product stores no passwords, record scoped, evidenced N/A rather than fabricating a fake PASS for nonexistent functionality.

**AC-09 — MACs/signatures and replay, traces to CR-09.**

Where present, verify valid messages then test byte tampering, wrong keys, wrong purpose/issuer/audience, out-of-policy algorithms, or `key_id` pointing to ungranted sources. The system must reject per contract without calling arbitrary message-supplied key endpoints.

Replay a validly signed message in non-replayable contexts: state/message-ID policies must prevent duplicate effects. If operations are designed idempotent, outcomes must honor contracts without repeating unauthorized side effects. Inspect suitable verification primitive choices; steady timing tests are not reported as mathematical proof of constant-time execution.

**AC-10 — Resource bounds and errors, traces to CR-10.**

| Fixture Case | Observed Outcome |
|---|---|
| Valid plaintext of `1 MiB - 1` and exact `1 MiB` | Not rejected just for hitting limit when other conditions pass |
| Plaintext/ciphertext or metadata exceeding profile ceiling | Bounded rejection without allocating/reading all before checking |
| Declared length small while actual bytes large | Real byte counters and wire/decode bounds still hold |
| Duplicate envelope fields, wrong types, missing tag, or banned key version | Rejected per schema/policy without probing all keys or profiles |
| Unwrap > 3s or full read > 5s | Stops/cleans work per measured contract without unbounded background tasks |
| KMS/RNG fault, storage write error, or invalid tag | No protection-dropping fallback; publishes no plaintext/partial files |

The 8 KiB metadata ceiling uses the specified canonical measurement rather than arbitrary debug-string sizing. Lock clock skew, buffer sizes, and background cancellation prior to running. The 3s/5s budget illustrates reads; longer migrations need dedicated budgets rather than silently lifting limits on user requests.

**AC-11 — Audits, memory, and sensitive data, traces to CR-11.**

Pass fixture plaintext/key markers through logs, traces, exceptions, diagnostics, caches, and temp files in scope. Markers must never appear in unauthorized channels; permitted dumps need clear access/retention policies rather than sitting in public CI artifacts. Audits still link principal, report/version, profile/key-version, and outcome without raw material.

Review material retention/release patterns and platform traits; finite memory tests never guarantee every copy zeroized. Connections to key service/storage must preserve identity checks and active channel profiles, never disabling TLS checks to bypass trust errors in test cases.

**AC-12 — Migration, rollback, and evidence, traces to CR-12.**

Transition from old to new fixture profile: new writes use only the new profile, old reads stay within permitted scope, and migration publishes no unauthenticated data. Interrupt migration mid-run and resume; per-object/version state, permissions, and tickets must prevent re-encrypting with stale material or losing data.

Test rolling back to an app build unaware of the new profile: plans need compatible consumers or authorized recovery approaches rather than reopening banned write profiles. Reports from different artifacts/providers/configurations never auto-apply to the current candidate. Conclude migration complete only when data, backup, and permission evidence satisfies locked criteria.

### 11.3. Acceptance Conditions and Conclusion Limits

`CR-01–CR-12` require owners, enforcing configs/designs, and matching in-scope evidence. Not-applicable items, unverified parts, and accepted risks must appear separately; one failing mandatory item is never offset by PASS counts elsewhere.

`AC-01–AC-12` are acceptance specifications for implementers to run. This lesson does not claim they were executed, that cryptographic modules were validated, or that any full application complies with ASVS. Specifically, round-trip, bit-flip, and provider-fault tests do not prove primitives lack mathematical flaws or that all side channels are eliminated.

## 12. Crypto Agility and Maintaining Requirements Over Time

### 12.1. Controlled Mechanism Changes

Crypto agility is the ability to swap keys/profiles/implementations per plan while preserving permissions, data, and verifiability. It does not mean letting callers pick arbitrary algorithms or letting configs lower protection at will.

Transition plans must state formats/versions, legacy data recognition, write profiles, read allowlists, migration, recoverability, and legacy retirement timing. For data needing long-term confidentiality, examine DEK protection, key establishment, and all recipients, not only body encryption algorithms.

Self-describing formats aid operations when bounded by parsers and policies. Conversely, an unvalidated or unbounded `algorithm` field enables downgrade/confusion attacks. Changing parameters, libraries/providers, or platforms requires re-evaluating affected evidence even when profile names stay unchanged.

### 12.2. Connecting Requirements with Architecture and Operations

For the report example, the evidence chain must connect: data classification → threat model → `report-aead-v1` profile → report/key-service permissions → envelopes/tickets → negative tests → rotation/restore → deployed artifact/configuration. Every key-policy update or added worker must re-identify active paths and who can obtain plaintext.

When compromise is detected, never just rotate keys and close the ticket. Investigate which permissions/keys were used, which data copies could have been read, audits, and recoverability; those facts determine whether to rewrap, re-encrypt, or alter mechanisms/permission scopes. Confidentiality of already exfiltrated data cannot be restored merely by rotating current keys.

Cryptographic requirements are verifiable when they specify properties to preserve, materials and permissions involved, normal/failure behaviors, data lifecycles, and scope-matched evidence. Algorithm names are one piece of that profile; integration quality and key management determine whether mechanisms uphold objectives in production.

### 12.3. Official Sources

- [ASVS 5.0.0 — V11 Cryptography](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x20-V11-Cryptography.md): versioned reference requirement group.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): guidance on protection layers, mechanisms, and generators.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): managing key material and lifecycles.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): profiles and implementations for protecting passwords.
- [NIST SP 800-38D](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-38d.pdf): GCM/GMAC, IV, associated data, and authentication specification.

CR requirements, AC cases, single-use tickets, byte limits, and profile deadlines are illustrative lesson designs. Upon adoption, confirm fitness for data, providers, and environments while preserving semantics of the standard requirements used as references.
