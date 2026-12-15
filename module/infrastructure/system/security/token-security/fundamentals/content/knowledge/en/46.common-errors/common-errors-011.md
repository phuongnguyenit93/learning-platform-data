# Not Rotating Keys: Risks and Operating the Token Key Lifecycle

## 1. Context and Objectives

Authentication systems rely on cryptographic keys to sign JWTs, verify signatures, encrypt stored refresh tokens, generate fingerprints, and authenticate OAuth clients. Keys can be leaked, copied, reach the end of their operational lifetime, fail to meet algorithm policies, or require periodic operational replacement. If a system does not rotate keys, an old key can continue protecting tokens and data for far longer than intended. When a key is compromised, an attacker may forge tokens, decrypt data, or impersonate clients depending on the key type.

**Key rotation** is the process of replacing an active key with a new key under a controlled plan while managing transitions, verifying legacy data, retiring the old key, and handling data created with the prior key. Rotation is not just creating a new key in KMS and changing one config line; issuers, resource servers, JWKS caches, token storage, backups, and clients may require synchronized transition windows.

Within **Security Token Security Fundamentals**, this lesson explains the common mistake of failing to rotate keys across the lifecycle of JWTs, opaque tokens, access tokens, refresh tokens, and OAuth 2.0/OIDC. Learners must distinguish signing keys, encryption keys, HMAC secrets, peppers, and client secrets because each has different replacement mechanics, blast radius, and old-key retention conditions.

After this lesson, learners will be able to:

- Identify the types of keys used in issuing, verifying, and storing tokens.
- Explain the consequences when keys expire, leak, or become incompatible.
- Plan a rollover with publish, activate, overlap, and retire phases.
- Configure `kid`, JWKS, caches, and algorithms using allowlists.
- Rotate encryption keys using envelope encryption and manage key versions.
- Execute emergency rotation when key compromise is suspected.
- Test rotation, rollback, backup/restore, and token verification during transition periods.

## 2. Common Key Types in Token Systems

There is no single rotation procedure for all secrets. Before replacing a key, determine what role the key performs and what data depends on it.

| Key / Secret Type | Purpose | Typical Holder | Typical Rotation Approach |
| --- | --- | --- | --- |
| Asymmetric signing private key | Signs JWTs/JWSs issued by the issuer. | Authorization server or identity provider, typically via KMS/HSM. | Generate new key pair, publish public key, switch signer to new private key, keep old public key until old tokens expire or are revoked. |
| Asymmetric verification public key | Verifies JWT signatures. | Resource server / JWKS cache. | Update JWKS or trust store; retain old public key for the required overlap window. |
| HMAC signing secret | Signs and verifies tokens with the same secret, e.g., HS256. | Issuer and all verifiers permitted to verify. | Distribute new secret version to parties, transition signer/verifier in phases; revoke old secret once no tokens depend on it. |
| Data encryption key (DEK) | Encrypts refresh tokens or credentials stored in databases. | Service or KMS-managed envelope flow. | Generate new DEK and re-encrypt data; or use per-record DEKs. |
| Key encryption key (KEK) | Wraps/unwraps DEKs in envelope encryption. | KMS/HSM. | Rewrap DEKs with new KEK; keep old key until all copies/backups migrate or retention ends. |
| HMAC pepper/fingerprint key | Generates fingerprints to look up tokens without storing raw tokens. | Authorization server, KMS/secret manager. | Introduce new key version, support multi-version lookup during transition, then migrate records. |
| OAuth client secret | Authenticates confidential clients at the token endpoint. | Client and authorization server. | Generate new credential, deploy to client, allow overlap if supported by AS, then revoke old secret. |
| DPoP/mTLS private key or certificate | Binds tokens/requests to a client. | Client or workload identity provider. | Issue new key/certificate, update bindings and trust chains, transition per policy. |

`kid` in a JWT's protected header is typically an identifier helping the verifier select a key from a trusted key set. `kid` is not a key, does not prove issuer origin, and must never permit a verifier to load an arbitrary key from a URL supplied by the token.

## 3. Why Is Failing to Rotate Keys a Security Error?

Keys must not be treated as secrets to be used forever. Over time, key exposure probability grows due to accumulating personnel/service access, backups and snapshots, debug/logging misconfigurations, staff turnover, compromised servers, or provider-discovered algorithm issues.

Key consequences:

1. **Token forgery:** an exposed private signing key or HMAC secret lets attackers mint JWTs with signatures considered valid by verifiers trusting that key.
2. **Decryption of historical data:** an exposed KEK/DEK can expose encrypted refresh tokens and other credentials protected under that key.
3. **Expanded compromise scope:** an HMAC secret shared across services means compromise of one service affects all verifiers sharing that secret.
4. **Inability to revoke trust cleanly:** without knowing which tokens were signed by which key version, the issuer struggles to determine which tokens must be revoked during an incident.
5. **Reliance on outdated configurations:** older libraries, algorithms, or key sizes may no longer comply with security policy.
6. **Service outages during forced replacement:** lacking an overlap procedure and testing turns emergency replacement into widespread 401s or broken client refreshes.

Rotation does not replace key access control. If an attacker still has read access to the new private key or can call KMS to sign arbitrarily, creating a new key version does not eliminate the root cause of compromise.

## 4. Establishing a Key Lifecycle Policy

Every key needs an auditable lifecycle profile:

- **Owner:** responsible service/team and operation approvers.
- **Purpose:** JWT signing, credential encryption, token fingerprinting, or client authentication.
- **Algorithm/key type:** RSA, EC, HMAC, AES-GCM, or appropriate type.
- **Key ID/version:** immutable identifier; never reuse a `kid` for different key material.
- **Created/activated/retired times:** timestamps for creation, start of use, and retirement.
- **Rotation trigger:** periodic schedule, key age, algorithm changes, owner changes, or incidents.
- **Dependencies:** issuers, resource servers, JWKS caches, database records, backups, clients, and DR environments.
- **Access policy:** which workloads may sign, decrypt, rewrap, or manage the key.
- **Recovery/retirement:** recovery procedures and conditions for deleting/disabling old keys.

Specific rotation intervals depend on applicable standards, key type, KMS/HSM capabilities, sensitivity, and threat models. No single day count fits all signing keys, encryption keys, and client secrets. Organizations must define schedules and thresholds from approved policies while maintaining an independent emergency rotation procedure.

### 4.1. Distinguishing Rotation, Rekey, and Rewrap

- **Rotation:** replacing an active key with a new key and managing the transition.
- **Rekey:** generating a new key and re-encrypting data with the new key; commonly used for DEKs or when replacing key material protecting data.
- **Rewrap:** using a new KEK to re-wrap an existing DEK without decrypting and re-encrypting all plaintext. Common in envelope encryption.
- **Revocation/disable:** stopping trust in or usage of a key; necessary on compromise, though it can cause immediate failures if dependencies are not updated.

A new key version does not automatically protect old data with the new key. For ciphertext, re-encrypt or rewrap at the appropriate key layer. For already-signed JWTs, old signatures still depend on the old public key until tokens expire or are rejected by policy.

## 5. Signing Key Rollover for JWT/JWS

With asymmetric signatures like RS256 or ES256, the issuer signs with the private key and resource servers verify with the public key. The JWKS model allows the issuer to publish multiple public keys simultaneously so verifiers select the right key via `kid`.

### 5.1. Standard Four-Phase Rollover

```mermaid
flowchart TD
    A[Key K1 currently signing] --> B[Create K2 and publish public key K2]
    B --> C[Verifiers update JWKS/cache]
    C --> D[Issuer starts signing new tokens with K2]
    D --> E[Retain public K1 to verify old tokens]
    E --> F[K1 tokens expire + skew/cache window]
    F --> G[Remove public K1 from JWKS and trust store]
```

**Phase 1 — Prepare:** create a new key pair in KMS/HSM. Grant signing permission to the issuer without switching the signer yet. Publish the new public key in JWKS with a unique `kid` and proper `kty`, `use`, `alg`, and key parameters.

**Phase 2 — Propagate:** wait for resource servers to download the new JWKS or confirm caches have updated. Proactively refresh caches if supported by libraries. Never assume all instances receive the new key instantaneously.

**Phase 3 — Activate:** switch the issuer to sign new tokens with private key K2 and set header `kid=K2`. Keep public key K1 in JWKS to verify tokens signed prior to cutover.

**Phase 4 — Retire:** after all tokens signed with K1 have expired—plus clock skew, propagation time, and cache policy—remove K1 from JWKS. Delete/disable private key K1 per retention and audit procedures; if kept for offline historical verification, isolate permissions and mark it non-signable.

Never delete the old private key before the issuer stops using it. Never remove the old public key before valid tokens signed by it have passed their required verification window. Conversely, never keep old public keys indefinitely if tokens could stay accepted longer than expected or if a key is compromised.

### 5.2. Calculating the Overlap Window

The overlap must cover:

- Maximum lifetime of access tokens signed with the old key.
- Clock skew permitted by verifiers when checking `exp`/`nbf`.
- JWKS propagation time across all instances and regions.
- Cache durations of verifiers, proxies, or JWT libraries.
- Any offline or batch jobs still verifying tokens signed with the old key.

Example: the issuer stops signing with K1 at 12:00. The last token signed by K1 has `exp` at 12:15. Verifiers allow 60 seconds of clock skew and JWKS caches may retain stale data for 5 more minutes. K1's removal time must account for real bounds and system sync times, rather than just deleting the key at 12:15.

### 5.3. Validating `kid`, `alg`, and JWKS

- `kid` must be unique within an issuer/key set and never reused for different key material.
- Verifiers select keys only from trusted configured JWKS URIs or onboarded trust stores.
- Never fetch `jku`, `x5u`, or other token-supplied URLs without explicit policy permission and strict controls.
- Allowlist algorithms at the verifier; never trust `alg` in the token to enable algorithms dynamically.
- Verify key type/curve compatibility with the algorithm, e.g., RSA key for RS256 and matching EC key for ES256.
- If `kid` is missing from cache, perform a bounded JWKS refresh; if still missing, reject the token.
- Never fall back to `alg=none`, HMAC, or another key just to make parsing succeed.

`kid` is not a secret. It may appear in safe logs to troubleshoot key selection, without logging full tokens or sensitive claims.

## 6. Rotating HMAC Secrets

With HS256, the same secret both signs and verifies. This makes secret distribution harder than asymmetric models: every verifier holding the secret can also mint signatures, not just verify them.

When rotating:

1. Generate a new high-entropy secret using a CSPRNG or secret manager.
2. Assign an explicit key ID/version and configure verifiers to accept the permitted secret set during transition.
3. Roll out the new secret to the issuer and verifiers via secret manager/KMS, never through source code, tickets, or chat logs.
4. Switch the issuer to sign with the new secret and include the key ID if supported by the format/contract.
5. Keep the old secret only long enough to verify remaining old tokens.
6. After old tokens expire or are revoked, remove permissions for the old secret from verifiers and secret stores per policy.

If the JWT profile or library does not support `kid`/multiple secrets, use a controlled cutover—such as synchronized rollout or rotating token sessions at an agreed milestone. Never write verifiers that blindly loop through arbitrary secrets and algorithms.

Sharing an HMAC secret across many services increases blast radius. When resource servers only need to verify tokens, consider asymmetric signatures so only the issuer holds the private signing key. Never use an RSA public key as an HMAC secret; that is a severe algorithm confusion vulnerability.

## 7. Rotating Token Storage Encryption Keys

Backend OAuth clients may store encrypted refresh tokens for reuse at the token endpoint. With envelope encryption, distinguish DEKs and KEKs.

### 7.1. KEK Rotation via Rewrap

When changing only the KEK in KMS:

1. Create a new KEK version and grant least-privilege access to workloads.
2. Verify the service can unwrap DEKs with the old KEK and write newly wrapped DEKs using the new KEK.
3. Rewrap DEKs in bounded batches; record the new `kek_version` alongside each record.
4. Verify ciphertexts still decrypt and authentication tags validate.
5. Reconcile remaining records depending on the old KEK, including replicas, snapshots, and backups.
6. Only disable/destroy the old KEK when no valid data needs decryption and DR procedures are verified.

Rewrapping does not change the DEK or token ciphertext; it changes the protection layer around the DEK. This is typically efficient when the goal is changing KEKs without re-encrypting every credential.

### 7.2. DEK Rotation via Re-Encryption

If a DEK is suspected of exposure or policy mandates DEK replacement:

1. Generate a new DEK.
2. Decrypt ciphertext with the old DEK inside a protected environment.
3. Encrypt plaintext with the new DEK using a unique nonce and AEAD.
4. Wrap the new DEK with the active KEK.
5. Atomically write the new ciphertext, nonce/tag, wrapped DEK, and key version.
6. Verify readability of new records, then delete/disable the old DEK per retention and backup policies.

Never write plaintext refresh tokens to temporary files or logs during migration. If migration fails, records must remain in a consistent state without losing active credentials.

### 7.3. HMAC Pepper / Fingerprint Keys

Authorization servers may use an HMAC pepper to compute token fingerprints. When rotating pepper, store the key version in metadata so lookups know how to compute fingerprints. During transition, the server can query across permitted pepper versions, then update records to the new version as tokens rotate or via a controlled migration.

Never store the pepper in the same database backup containing fingerprints. If an old pepper is compromised, consider forcing related token families to re-issue or transition state per incident plan; swapping pepper without handling old fingerprints/tokens can either break lookups for valid tokens or leave exposure risks from leaked data.

## 8. Rotating OAuth Client Secrets and Sender-Constrained Credentials

A client secret authenticates a confidential client, not an access token signing key. Rotation mechanics depend on whether the authorization server supports multiple concurrent secrets, overlap windows, and revocation mechanisms.

Typical procedure:

1. Create a new client secret at the authorization server.
2. Update the new secret in the client's secret manager without deleting the old secret yet.
3. Deploy or reload the client using a mechanism that does not log secrets.
4. Confirm the token endpoint accepts client authentication with the new secret across all instances.
5. Revoke the old secret at the authorization server.
6. Remove the old secret from the secret manager, pipelines, and obsolete configs per policy.

If the authorization server does not support overlap, use a synchronized cutover plan, a maintenance window, or a secondary credential mechanism supported by the provider. Never leave half the instances using the new secret while the rest keep sending the old secret after server-side revocation.

For mTLS certificates or DPoP keys, rotation must update bindings between the client, certificate/key thumbprint, and tokens. Tokens bound to the old key may fail with the new key; re-issue tokens or support overlap per profile and policy. Never simply swap a client certificate and assume old access tokens remain valid.

## 9. Periodic Rotation Runbook

A general runbook can serve each key type once specialized steps are added:

### Before Rotation

1. Identify key type, owner, key ID/version, purpose, and dependent data.
2. Check key age, access permissions, algorithm, key size/curve, and KMS/HSM health.
3. List issuers, resource servers, JWKS caches, clients, backups, replicas, and DR regions requiring updates.
4. Determine overlap, token lifetime, clock skew, cache TTL, and retirement time.
5. Confirm valid backup/restore paths and rollback capability without re-enabling compromised keys.
6. Prepare dashboards and alerts for signature failures, unknown `kid`, KMS errors, token endpoint auth failures, and decrypt failures.

### During Rotation

1. Create the new key version in KMS/HSM or secret manager.
2. Verify signing/decryption permissions for workloads and verify published public keys/metadata.
3. Deploy verifiers/consumers supporting the new key before switching the issuer if needed.
4. Switch the issuer or encryption writer to the new key.
5. Monitor results across all instances/regions; verify new tokens carry the new key ID/version.
6. Retain the old key strictly for verifying/decrypting dependent data during the defined overlap.

### After Rotation

1. Confirm no issuer is signing with the old key or writer encrypting with the old DEK.
2. Confirm old tokens have expired/been revoked or data has been re-encrypted/rewrapped.
3. Confirm backups and DR no longer depend on the old key, or that the old key is kept in controlled archival state.
4. Revoke usage permissions for the old key, disable or destroy per policy.
5. Record audit details: key ID, owner, timestamps, approver, scope, outcome, and exceptions.
6. Update inventory and schedule the next rotation.

## 10. Emergency Rotation on Suspected Compromise

Periodic rollover allows overlap to avoid service disruption. When a key is compromised, the priority is stopping trust in the exposed key. Do not apply normal overlap if doing so lets an attacker keep signing tokens or decrypting data.

Response procedure:

1. **Determine scope:** key type, key ID/version, possible exposure window, dependent services and data.
2. **Block usage:** disable signing/decryption permissions on the compromised key; isolate workloads or identities allowed to call KMS if needed.
3. **Generate and deploy new key:** issue a new key version, update issuers/verifiers/consumers, and verify the new path.
4. **Invalidate related tokens:** for exposed signing keys, remove the public key from trust once verifiers have updated and reject tokens signed by it; consider revoking grants/sessions and requiring re-issuance.
5. **Replace related secrets:** if HMAC/client secrets/peppers were exposed, replace credentials and review every shared service.
6. **Handle encrypted data:** if KEK/DEK was exposed, rewrap or re-encrypt data; evaluate whether an attacker obtained both ciphertext and key.
7. **Investigate:** review KMS audits, secret access, signing events, JWKS fetches, token issuance, and anomalous access.
8. **Post-incident monitoring:** monitor token signature failures, unknown keys, `invalid_grant`, reuse detection, and API 401/403 rates.

Do not just delete a key from KMS and assume old tokens become invalid automatically. Verifiers may have cached public keys, or issued tokens may still remain active. Update trust/caches and acceptance policies in a controlled manner. In severe compromises, revoking all tokens signed by the compromised key—forcing users to log in again—may be necessary.

## 11. Rollback and Compatibility

Software rollback must not mean reverting to signing with the old key. If the old key is retained solely to verify old tokens during overlap, rolling back the signer could mint new tokens under a key slated for retirement and complicate investigations.

Rules:

- Never re-enable a compromised key.
- Never reuse an old `kid` for new key material.
- Never delete an old key before knowing which data/backups depend on it.
- Keep version metadata on records so the required key can always be identified.
- If rolled-back code must read legacy formats, keep readers compatible for a limited time while writers still use the new key version per policy.
- If compatibility cannot be ensured safely, re-issue tokens/credentials rather than weakening cryptographic controls.

## 12. Observability and Alerting

Metrics should help detect rotation failures without exposing key material:

| Metric/Event | Meaning |
| --- | --- |
| `security.token.signature.verify.failure` | Count of signature verification failures. |
| `security.token.signing.key_id` | Key ID currently used by the issuer, if exported as a bounded state. |
| `security.token.jwks.unknown_kid` | Verifier received a token whose `kid` was missing from JWKS. |
| `security.token.jwks.refresh.failure` | Failed to refresh JWKS. |
| `security.token.encryption.decrypt.failure` | Token storage/credential decryption errors. |
| `security.token.key.version.remaining` | Number of records/backups still depending on old key versions. |
| `oauth.client.authentication.failure` | Client authentication failures caused by client secret/certificate rotation. |
| `security.token.key.rotation.duration` | Time taken to complete a rotation cycle. |

Tags should use only normalized key IDs/versions and service aliases. Never export private keys, HMAC secrets, client secrets, plaintext tokens, or token hashes into metrics. If key IDs can be arbitrarily supplied by users, never put them directly into high-cardinality labels.

Dashboards should show the share of new tokens using the new key version, verifiers still caching the old key, unknown `kid` errors, records awaiting rewrap/re-encryption, and workloads still calling the old key. Alert when issuers still sign with retired keys, JWKS lacks the active key, verifiers fail to fetch new keys, or legacy record counts stop dropping during migration.

## 13. Common Mistakes When Not Rotating Keys

| Mistake | Why It Happens | Consequence | Fix |
| --- | --- | --- | --- |
| Using one signing key for years | No owner or rotation schedule. | Large blast radius if private key leaks. | Inventory, rotation schedule, KMS/HSM, and emergency procedures. |
| Deleting old public key immediately on signer switch | Ignoring old tokens and caches. | Valid JWTs get 401s on out-of-sync verifiers. | Retain overlap until old tokens expire plus skew/cache. |
| Keeping old keys indefinitely | No retirement criteria. | Enlarges trusted key set and complicates compromise response. | Set retirement timestamps and verify dependencies. |
| Publishing new key after signer uses it | Verifiers do not know the new public key yet. | New tokens rejected due to unknown `kid`. | Publish/propagate first, then activate signer. |
| Reusing `kid` | Using a fixed name across key versions. | Caches may map `kid` to an old or wrong key. | Unique `kid`, never reused. |
| Verifier loads keys from URL inside token | Uncontrolled trust in `jku`/`x5u`. | SSRF or trusting attacker-controlled keys. | Use only trusted configured JWKS URIs. |
| Not restricting `alg` | Relying on client-sent headers. | Algorithm confusion or downgrade. | Allowlist algorithms and verify key types. |
| Using RSA public key as HMAC secret | Confusing key types or dynamic library config. | Attackers can forge signatures in misconfigured setups. | Separate algorithms/key types; allow only explicit configs. |
| Rotating KEK and assuming ciphertext changed | Confusing rewrap with re-encryption. | Old DEK/ciphertext remains unchanged. | Specify which key layer rotates and verify versions. |
| Deleting old KEK before backups expire | Ignoring DR dependencies. | Unable to restore valid ciphertexts. | Retain keys per backup retention and test restores. |
| Unsynchronized client secret rotation | Instances still send old secret. | Token endpoint returns `invalid_client`. | Controlled overlap/cutover and monitor all instances. |
| Rotating keys without handling issued tokens | Assuming key change auto-revokes old JWTs. | Tokens signed with old keys remain accepted. | Retain/retire per expiry or revoke tokens/families on compromise. |

## 14. Key Rotation Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| KEY-01 | Old token signed by K1 during overlap. | Verifier validates successfully using K1 public key. |
| KEY-02 | New token signed by K2 after activation. | Verifier validates successfully using K2 public key. |
| KEY-03 | JWKS publishes K2 before issuer signs with K2. | All verifiers fetch the new key prior to cutover. |
| KEY-04 | Token has non-existent `kid`. | Bounded JWKS refresh, then reject if still missing. |
| KEY-05 | `kid` reused for different key material. | Configuration check detects collision; no wrong cache mapping. |
| KEY-06 | `alg` outside allowlist or incompatible key type. | Rejected before granting authentication. |
| KEY-07 | JWKS timeout/HTTP failure. | Never skip verification; apply cache/fail-closed policy. |
| KEY-08 | Overlap ends, K1 tokens expired. | K1 retires cleanly without rejecting valid unexpired tokens. |
| KEY-09 | Signing key K1 compromised. | K1 blocked per emergency policy; related tokens revoked/re-authenticated as needed. |
| KEY-10 | Rewrap DEK with new KEK. | Ciphertext still decrypts; record shows new key version. |
| KEY-11 | Re-encrypt credential with new DEK. | New ciphertext/tag valid; plaintext never appears in logs/temp files. |
| KEY-12 | Old KMS key version needed for backup. | Restore succeeds before old key is retired. |
| KEY-13 | HMAC secret rotation with old tokens. | Verifiers accept old secret within controlled overlap, then retire it. |
| KEY-14 | Client secret rotation across multiple instances. | All instances authenticate with new secret before old secret is revoked. |
| KEY-15 | Application version rollback. | Never re-enables compromised key or reuses `kid`. |
| KEY-16 | Metric/log/audit inspection. | No private keys, secrets, or raw tokens appear. |

Run integration tests against a real JWKS server and the real cache of your library rather than mocking a key resolver. For encryption rotation, test against database engines and backup/restore fixtures resembling production to catch missed legacy records.

## 15. Operations Checklist

- [ ] Maintain inventory and owners for signing keys, verification keys, DEKs, KEKs, peppers, client secrets, and sender-constrained keys.
- [ ] Every key has a clear ID/version, purpose, algorithm, created/activated/retired times, and dependencies.
- [ ] Private signing keys and KEKs are protected in KMS/HSM or appropriate secret management.
- [ ] Periodic rotation schedules and emergency rotation triggers exist.
- [ ] JWKS publishes new keys before the issuer starts signing with them.
- [ ] `kid` values are unique; verifiers load keys only from trusted issuer/JWKS URIs.
- [ ] Algorithms are allowlisted and key types explicitly verified.
- [ ] Old public keys stay through exact overlap for old tokens; compromised keys do not receive normal overlap.
- [ ] KEK rotation, DEK re-encryption, and pepper rotation are clearly distinguished.
- [ ] Backups/DR retain access to needed key versions until retention expires.
- [ ] Client secrets/certificates are cut over synchronously and old secrets revoked.
- [ ] Metrics track unknown `kid`, signature failures, KMS errors, and remaining key versions.
- [ ] Tests cover routine rotation, emergency rotation, rollback, caching, backup, and restore.
- [ ] No key material, client secrets, or tokens are written to logs, traces, or metrics.

**Key takeaway:** Key rotation is a lifecycle process comprising publish, activate, overlap, and retire. For asymmetric JWT signing, publish the new public key before signing with the new private key, and retain the old public key long enough for unexpired tokens. For encryption keys, specify whether to rewrap DEKs or re-encrypt data. When a key is compromised, stop trusting it and handle dependent tokens/data under emergency procedures.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure, headers, and signature verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signing/encryption algorithms and JOSE key types.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm controls, key confusion, and secure JWT verification.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token protection and secure OAuth 2.0 practices.
- [NIST SP 800-57 Part 1 Rev. 5](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle management and usage.
- [NIST SP 800-131A Rev. 2](https://csrc.nist.gov/pubs/sp/800/131/a/r2/final): cryptographic algorithm transitions and key lengths.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): key generation, storage, rotation, backup, and destruction.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and access control management.
