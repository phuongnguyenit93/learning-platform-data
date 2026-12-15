# Cryptographic key rotation

## 1. Key rotation in an account recovery system

Cryptographic key rotation is the transition to new key material according to an explicit policy while managing the ability to process data protected by older keys. In account recovery, unplanned key changes can cause valid recovery links to be rejected, temporary grants to become unverifiable, or queued delivery payloads to fail decryption.

Conversely, keeping old keys accepted indefinitely reduces the value of rotating keys. If a key has been compromised, merely starting to issue tokens with a new key does not prevent an attacker from continuing to forge tokens with the old key still trusted by verifiers.

Therefore, three decisions must be separated: which key is used to create new data, which keys remain allowed to verify or decrypt legacy data, and when a version must be revoked or destroyed. The states and configurations in this article form an illustrative model for a recovery service, not mandatory state names across all KMS implementations.

## 2. Identifying the exact key type to rotate

Not every secret in a recovery flow is the same type of key:

| Type | Usage example | Impact when changing keys |
| --- | --- | --- |
| HMAC key | Create keyed verifiers for opaque tokens or recovery codes | Old tokens require the matching key version for verification |
| Signing key pair | Sign structured recovery grants | Verifiers need the right public key; the new private key is used for new issuance |
| Data encryption key, DEK | Protect token delivery payloads or sensitive documents | Existing ciphertexts still require the corresponding DEK |
| Key-wrapping key, KEK | Wrap DEKs in envelope encryption | DEKs may need re-wrapping before retiring the old KEK |
| Recovery cookie encryption key | Protect restricted session state | Instances must handle cookies across the transition window |

Each request's random token is a distinct credential. Re-sending a token does not rotate a shared HMAC key. Similarly, unkeyed SHA-256 used as a verifier for high-entropy tokens has no secret key to rotate; changing the hash function is changing the storage scheme.

Keys should be separated by purpose and environment. A key signing recovery grants should not simultaneously sign login access tokens, compute token HMACs, or encrypt email contents. If one key serves too many duties, revoking it creates broad impact and makes scoping related data difficult.

## 3. Metadata and lifecycle of a key version

A version management record may contain:

```text
key_id                  : specific version identifier
purpose                 : permitted duty
algorithm               : algorithm per server policy
material_reference      : reference to the key in the managed store
issue_state             : whether creating new data is permitted
accept_state            : whether processing legacy data is permitted
issue_started_at        : timestamp when use for new issuance started
issue_stopped_at        : timestamp when new issuance actually stopped
accept_not_after        : policy cutoff timestamp for acceptance
policy_revision         : administrative configuration version
```

Metadata does not contain raw private keys, HMAC keys, or decryption keys. `key_id` is an identifier that may appear in tokens or records; knowing it grants no permission to read key material.

An illustrative lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> PRIMARY: start new issuance
    PRIMARY --> OLD_DATA_ONLY: stop new issuance
    OLD_DATA_ONLY --> DISABLED: end acceptance
    DISABLED --> DESTROYED: no dependencies remain to protect
    PREPARED --> REVOKED: compromised or no longer trusted
    PRIMARY --> REVOKED: key incident
    OLD_DATA_ONLY --> REVOKED: key incident
```

`OLD_DATA_ONLY` means different things by key type: verifying legacy signatures, recomputing HMAC for legacy verifiers, or decrypting legacy ciphertexts. With HMAC, any party holding the key to verify also has the ability to compute new MACs; a "verify-only" restriction is an application or cryptographic-service policy, not an inherent asymmetric property.

With asymmetric signatures, the public key used for verification does not need the same secrecy as the private key. Legacy signed data may need the public key for audit verification longer than a token is permitted to grant recovery privileges. Those two uses must be distinguished.

## 4. Choosing key lifetimes and transition windows

A cryptoperiod is the time span during which a key is authorized for a specific duty. OWASP recommends determining it based on algorithm, key strength, environment, threat model, and data sensitivity; no single day count suits every key. Usage volume should also be evaluated alongside the calendar schedule. [Source: OWASP Key Management — Cryptoperiods and Rotation](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html#cryptoperiods-and-rotation).

For keys protecting short-lived tokens with no sign of compromise, the transition cutoff can be calculated from the last legacy issuance actually permitted:

```text
old_key_accept_not_after = last_old_issue_time
                          + maximum_token_lifetime
                          + permitted_clock_skew
```

This is a key-management cutoff, not a replacement for checking each token's `exp` or `expires_at`. Do not extend a token merely because its key remains inside the acceptance window. Clock skew allowance must be defined consistently rather than added repeatedly across layers.

For example, if the last issuance using K1 was at `09:00:00Z`, maximum token lifetime is 10 minutes, and the system allows 30 seconds of clock skew, K1's acceptance cutoff might be `09:10:30Z`. These values are illustrative only. If an old instance still issues with K1 at `09:04`, the assumption "stopped at 09:00" no longer holds and must be treated as a deployment discrepancy.

For payload-decryption keys or DEK-wrapping keys, token TTL alone is insufficient to decide when to retire the key: records, queues, and backups may still need read access. This window must be calculated from actual data dependencies.

## 5. Routine rotation workflow: prepare reads first, switch writes second

A planned rotation from K1 to K2 can include:

1. Create K2 using an appropriate cryptographic mechanism in KMS/HSM or a managed key store; assign proper permissions per workload.
2. Distribute K2 metadata and verification or decryption capability to components that need it, while K1 continues issuing new data.
3. Confirm instances are ready to handle K2 and have loaded the configuration at the appropriate revision.
4. Switch new issuance to K2; every new token or ciphertext records the exact version actually used.
5. Prevent old instances from continuing to issue K1, then monitor the volume of K1 data still active.
6. End acceptance of K1 once conditions for that key type are met; only then consider destroying unneeded material.

Reversing the order—letting issuers use K2 before verifiers know K2—can leave users receiving new tokens that cannot complete recovery. Switching writes successfully also does not prove all legacy data has been migrated.

```text
Phase A: issue K1; read K1 and prepared K2
Phase B: issue K2; read K2 and K1 within permitted window
Phase C: issue K2; stop using K1 for recovery privileges
```

"Read K1 and K2" here applies only to the permitted purpose and algorithm. It does not mean trying every key system-wide or accepting any token carrying a verifiable signature.

## 6. Binding the exact key version to cryptographic operations

Illustrative configuration for an HMAC token verifier:

```yaml
policyRevision: 42
purpose: RECOVERY_TOKEN_VERIFIER
primaryKeyId: recovery-hmac-v2
acceptedKeys:
  recovery-hmac-v2:
    algorithm: HMAC_SHA256
    acceptNotAfter: null
  recovery-hmac-v1:
    algorithm: HMAC_SHA256
    acceptNotAfter: '2026-11-23T09:10:30Z'
```

`null` in the example means acceptance cessation has not yet been scheduled under this configuration—not that the key can be used forever or bypass revocation state. The key must still remain in a permitted state under current policy.

A subtle bug occurs when an application resolves the "current" alias to K1, and the alias switches to K2 before the signing call runs. If the token records `kid=K1` while the cryptographic operation actually uses K2, the new token will fail verification as expected.

The application must hold a consistent snapshot of key ID, algorithm, and specific version reference for the operation. If the cryptographic API returns the actual version used, metadata stored with the result must match that version. Do not record a mutable alias as if it were an immutable version identifier.

For opaque tokens, store `key_version` alongside the verifier in the server record. For encrypted data, store the key version identifier or envelope metadata in the supported format. Without this information, the next rotation easily leads to trial-and-error across multiple keys or loss of ability to read legacy data.

## 7. Rotating HMAC keys for token verifiers

Suppose a record stores:

```text
transaction_id = R1
key_version = recovery-hmac-v1
verifier = HMAC(K1, canonical_context || secret)
expires_at = issued expiration
status = ISSUED
```

After switching new issuance to K2, this record still needs K1 if it remains accepted. You cannot compute `HMAC(K2, secret)` solely from the old verifier, because the system does not keep `secret`. Computing an HMAC of the old verifier with K2 is a different scheme, not an equivalent replacement.

For short-lived tokens, K1 tokens can be allowed to age out of their validity window and then have their records cleaned up. When a token is validly presented during the transition window, the system can consume it and issue a new grant using K2 per workflow; do not automatically extend the original privilege.

The selector-and-secret model lets the server locate the right row first, read the stored key version, and then verify the secret. If looking up directly by HMAC without a selector or row-selecting context, design the lookup over a bounded set of permitted versions rather than trying every historical key on every request.

If tokens use unkeyed SHA-256 verifiers, rotating an HMAC key in another group does not require re-hashing those tokens. Maintain an accurate inventory so a generic config name like `TOKEN_KEY` does not inadvertently invalidate all recovery flows.

## 8. Selecting keys and verifying signed recovery grants

`kid` in a token header helps select a key, yet before signature verification it remains untrusted data. Verifiers use it only to look up within the configured key set for the right issuer and grant type. Never turn `kid` into a file path, concatenated SQL query, or URL to fetch arbitrary keys.

An illustrative verification flow:

```text
parse bounded token structure
select current trusted policy for recovery grants
validate key-id format and look up an allowed key entry
reject unknown, revoked, disabled or out-of-window keys
require algorithm and token type allowed by server policy
verify signature with the selected key
validate issuer, audience, subject, time bounds and maximum lifetime
check purpose, recovery transaction, grant state and one-time-use rules
perform only the authorized recovery step atomically
```

Do not use a sender-supplied `alg` value to pick a weaker algorithm, or treat the public key of an asymmetric pair as an HMAC key. A valid signature under K1 does not turn a login access token into a recovery grant.

RFC 8725 requires controlling algorithms, validating issuer/audience by profile, and avoiding confusion between JWT types; it also warns that header data used for key lookup can lead to injection or SSRF if handled without proper controls. [Source: RFC 8725, sections 3.1 and 3.8–3.12](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

After key rotation, expired, used, or revoked tokens must still be rejected. Adding K2 to the trust set must never clear server-side state checks or reset single-use markers.

## 9. Rotating encryption keys does not automatically re-encrypt ciphertexts

For email payloads containing raw tokens or verification data stored encrypted, legacy records may still depend on K1 after new data shifts to K2. Two approaches address this depending on needs:

| Approach | Execution | Condition for keeping the old key |
| --- | --- | --- |
| Wait until data retention expires | New data uses K2; K1 data is read during the permitted window and then purged | K1 remains needed until dependencies end |
| Migrate still-needed data | Read using the old version, re-encrypt or re-wrap using the new version | K1 remains needed until migration and recoverability are resolved |

In envelope encryption, re-wrapping a DEK with a new KEK does not change the DEK encrypting the data. Thus, that operation does not reset usage limits or remediate a compromised DEK. Changing the DEK protecting existing ciphertexts requires re-encrypting the data under an appropriate design. [Source: OWASP Key Management — Envelope Encryption](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html#cryptoperiods-and-rotation).

Use properly designed encryption APIs and formats; when re-encrypting, obey the algorithm's nonce/IV requirements and protect associated metadata with an appropriate authentication mechanism. Do not disable ciphertext authentication to salvage failing records during rotation.

Verify exact provider behavior. For example, Cloud KMS states clearly that key rotation does not automatically re-encrypt data and does not automatically disable or destroy old versions; destroying a version still in use can cause data loss. [Source: Google Cloud KMS — Key rotation](https://docs.cloud.google.com/kms/docs/key-rotation#after_you_rotate_keys).

Migrations should be batched, stateful, and version-conditional so retries do not overwrite newly updated data. Clean up old copies only after the new copy is safely persisted under the recovery contract—never delete first and attempt encryption afterward.

## 10. Keys suspected of compromise require emergency revocation

Routine rotation typically includes a transition window to keep legacy tokens valid. When a signing or HMAC key is compromised, keeping a normal transition window can allow continued acceptance of attacker-forged data.

An incident response workflow must cover:

1. Identify the key version, purpose, and affected data; block the source of ongoing exposure or unauthorized key use.
2. Stop issuing with that key and push the revocation state to every component making trust decisions.
3. Create a replacement key through an environment and access path whose root cause has been remediated.
4. Invalidate affected tokens, grants, or privileges as the protocol allows; require users to restart verification steps where necessary.
5. Review account changes made during the affected window and handle them under incident recovery procedures.

OWASP requires revoking potentially compromised secrets and ensuring systems can recognize revocation state; this differs from merely generating a new secret. [Source: OWASP Secrets Management — Revocation and Remediation](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html#92-remediation).

Disabling a key in KMS does not automatically cause every verifier to forget cached keys. With asymmetric signatures, verifiers holding public keys often do not call KMS during verification; old tokens may still be accepted if the verifier's policy has not excluded the revoked key. With HMAC keys exported into memory, blocking new key reads also does not erase copies already held.

Consequently, there must be a path to update trust state and bound configuration staleness at verifiers. Deleting a key from one configuration page or changing an alias is not sufficient proof that acceptance has stopped.

Rotating an encryption key after compromise does not restore confidentiality for ciphertexts an attacker already copied alongside the key. It protects future operations within the new scope; previously exposed data must be evaluated separately.

## 11. Caching, KMS outages, and deployment rollbacks

| Scenario | Appropriate behavior |
| --- | --- |
| Token carries an unauthorized key ID | Reject; do not fetch keys from a sender-supplied address |
| An instance does not yet know K2 | Handle configuration skew; do not skip verification or fall back to an arbitrary key |
| Temporary KMS error during new issuance | Report temporary error or bounded retry; do not generate a default key |
| Valid cached key snapshot exists | Use only within the designed cache lifetime and revocation policy |
| Cache is too stale or required trust state is unknown | Do not proceed with security operations based on guesswork |
| Application code rollback is needed | Preserve current metadata and revocation state; do not restore compromised keys |

Using cached keys for availability is a decision that must carry a time-to-live, revocation mechanism, and privilege scope. Do not call it fail-safe if caching allows a revoked key to remain active without limits.

Rolling back from a K2 deployment to older code must not silently let K1 issue new tokens again. Software must understand current configuration, or deployment controls must block instances failing to meet the minimum revision. Rolling back code and rolling back trust decisions are two distinct operations.

Each process may have in-flight operations when configuration changes. Define the issuance-stop boundary and how stale operations are blocked past that point. Do not just observe that an alias changed and assume no instance or background job still uses K1.

## 12. When can an old key be retired?

Before retiring key material, distinguish no longer issuing new data, no longer accepting for recovery, and no longer having data to decrypt. These three states do not necessarily occur at the same time.

Dependencies may include unexpired tokens, grants at subsequent steps, payloads in outboxes, dead-letter queues, data replicas, and backups needing restoration. A record migrated to K2 in the primary DB does not prove every K1 copy has disappeared.

For signing keys, the private key may be retired once no longer needed for signing per policy, while the public key is kept for audit verification. That does not oblige verifiers to keep granting recovery privileges from K1 tokens past their permitted lifetime.

For decryption keys, destroying a key while backups still need reading can break disaster recovery. Conversely, keeping a compromised key solely to avoid recovery errors does not eliminate the incident. Choose a data recovery plan and isolate access privileges under a specific plan.

Restoring an old configuration snapshot must never return a revoked key to a trusted state. When restoring a service, reconcile revisions, revocation lists, and lifetimes against an authoritative administrative source before reopening the recovery flow.

## 13. Trails and metrics to observe

Rotation audits can record key ID and purpose, policy revision, acting principal, timestamps of creation/issuance-switch/revocation, and rollout status per component. Never log key material, raw tokens, verifiers, or decrypted contents.

Useful metrics include:

- New issuance count by key ID, especially any operations using K1 after its issuance-stop cutoff.
- Counts of successful legacy-data verifications, unknown key IDs, and re-presented revoked keys.
- Policy propagation lag, cache age, and count of instances below the required revision.
- KMS/HSM errors, permission errors, and verification or decryption failures during version transitions.
- Volume of data still dependent on old keys and batch migration progress.

Use key IDs in metrics across the managed version set; avoid creating unbounded label cardinality from caller-supplied `kid` values. Large volumes of unknown key IDs must be controlled at the parser, lookup, and rate limiter rather than triggering repeated calls to the key store.

A successful rotation exhibits the right behavior: new data uses the new key, legacy data works only within permitted bounds, revoked keys stop granting privileges, and data requiring retention remains readable per policy. Seeing K2 exist in the key store is only one piece of that outcome.
