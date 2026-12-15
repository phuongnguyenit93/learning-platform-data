# Revoking Compromised Keys and Assessing Affected Tokens

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Keys and JWKS  
> **Scope:** Cryptographic, protocol, and operational incident response for JWT/JOSE keys; independent of Java, Spring, or specific frameworks.

When a JWT signing private key or HMAC secret leaks, an attacker can forge tokens that trusting verifiers will accept as long as they still trust that key. When a JWE decryption key leaks, encrypted data can be read without authorization. If a JWKS distribution source or trust metadata is hijacked, verifiers can accept a public key controlled by an attacker.

**Revoking a key during an incident differs from scheduled key rotation.** Normal rotation typically includes an overlap period so older tokens continue verifying. When a key is compromised, keeping that key in an overlap period enables ongoing forgery or unauthorized decryption. You must block the compromised key, identify everywhere it was trusted, assess affected tokens and data, and then restore trust with a new key through an authenticated channel.

No single standard JWT/JWK field forces every verifier to revoke a key instantaneously. Removing a public key from a JWKS does not automatically clear cached or pinned keys inside individual services. Therefore, a response plan must combine **key blocking at verifiers, JWKS updates, cache purging, token/state revocation, and auditing dependent systems**.

## 1. Understanding the Type of Key Incident

### 1.1. Asymmetric Signing Private Key Compromise

For example, an issuer signs access tokens with RS256 or PS256. Either the private key is copied, or an attacker gains permission to invoke signing operations inside KMS/HSM.

Consequences:

- The attacker can produce valid signatures for new tokens that verifiers cannot distinguish through signature checks alone.
- The attacker can set arbitrary payloads, subjects, audiences, scopes, expirations, and other claims within what verifiers accept.
- Every verifier trusting that public key may be affected, even if the private key leaked from only one system.
- If the same private key served multiple token profiles or environments, the incident blast radius expands across all of them.

A private key does not need to be exported as a file to count as compromised. If an attacker can call the signing service with sufficiently broad privileges, the capability to mint forged signatures already exists.

### 1.2. HMAC Secret Compromise

With HS256, HS384, or HS512, the issuer and verifier share a secret. Any party holding the secret can compute valid MACs.

Consequences:

- The attacker can forge tokens accepted by every verifier using that secret.
- If the secret is shared across multiple issuers, APIs, or environments, all of those domains must be assessed.
- You cannot keep a verifier as "verify-only" if that verifier still holds the HMAC secret.
- Replacing the secret at the issuer without replacing/blocking the old secret at every verifier leaves revocation incomplete.

When an HMAC secret leaks, treat every party ever provisioned with that secret as capable of minting tokens. The inherent trust scope of HMAC designs must be factored into impact assessment.

### 1.3. JWE Decryption Private Key Compromise

A JWE decryption key serves a different purpose from a JWS signing key. When a private decryption key or JWE key-management secret leaks:

- The attacker can decrypt ciphertexts protected by that key, depending on the key-management algorithm and key-establishment mode.
- If the attacker previously captured JWEs, certain algorithms relying on long-lived recipient keys expose historical data as well.
- A leaked decryption key does not automatically enable creating valid JWS signatures.
- If the same key material was reused for both signing and encryption, the incident can impact both functions; sound design separates keys by purpose.

For JWE, evaluate secrets inside stored tokens, tokens transmitted over networks, logs, queues, backups, and copies in intermediary systems. Revoking a key cannot erase ciphertexts that were already copied.

### 1.4. Public Key Exposure Is Not Key Compromise

Public keys in a JWKS are designed for public distribution. An attacker knowing an RSA/EC public key does not gain the ability to forge valid signatures.

Distinguish carefully:

| Situation | Assessment |
|---|---|
| Public key is downloaded or appears in public logs | Normally not a key secrecy incident |
| Private key or HMAC secret is accessed without authorization | Cryptographic key compromise |
| Attacker gains signing permission via KMS/HSM | Compromise of signing capability, even if private key is non-exportable |
| JWKS/metadata modified to point to attacker's public key | Compromise of distribution/trust channel |
| DNS, TLS, admin account, or JWKS config store hijacked | May cause verifiers to accept rogue keys; treat as a trust incident |

If only a public key became public, no revocation is needed merely for its visibility. If the trusted source distributing public keys was compromised, re-verify the trust chain and every key received by verifiers.

### 1.5. Classification by Compromised Asset

| Asset | Capability Attacker May Gain | Scope to Investigate |
|---|---|---|
| JWS private signing key | Mint forged tokens | All issuers/profiles/verifiers using the key |
| HMAC secret | Forge valid MACs | All parties and environments holding the secret |
| JWE private decryption key | Read ciphertexts | Tokens and data encrypted with the key |
| KMS/HSM signing permission | Request signatures with the key | All signing operations within the compromised permission scope |
| JWKS publishing credential | Alter published public keys | Verifiers trusting that JWKS source |
| Discovery/issuer metadata | Alter trust endpoints or JWKS URI | Verifiers consuming the affected metadata |
| Backup, snapshot, or secrets store | Potentially recover key material | All replicas and recovery systems |

## 2. When Must Emergency Revocation Be Triggered?

Trigger the incident workflow whenever there is credible evidence or suspicion of:

- A private key or secret appearing outside authorized storage.
- Signing or decryption permissions granted to unauthorized identities, workloads, or individuals.
- Anomalous, unexplained, or out-of-scope signing operations recorded by KMS/HSM.
- Compromise of credentials managing JWKS, discovery metadata, or trust stores.
- Tokens with valid signatures containing anomalous claims/subjects/audiences indicative of unauthorized signing.
- Unauthorized access to backups, snapshots, images, or logs containing key material.
- Confirmation from a vendor, operations team, or monitoring system that a key was compromised.

Do not wait to confirm whether the attacker has already issued forged tokens before blocking the key if evidence shows the attacker can sign. Delay expands the window in which forged tokens are accepted.

### 2.1. Priority Levels

| Level | Example | Action |
|---|---|---|
| Emergency | Signing private key/HMAC secret leaked; attacker holds signing permission | Block key at verifiers and halt issuance with that key immediately |
| High | KMS/HSM or JWKS publishing account hijacked, actions not yet confirmed | Isolate permissions, preserve logs, verify trust, and prepare key blocking |
| Investigate | Only public key visibility found, or an alert without evidence of private key access | Verify origin, permissions, and logs; never confuse public keys with secrets |

Actual severity must reflect observed data, system scope, and the organization's incident response policy.

## 3. Immediate Actions Upon Detection

### 3.1. Open an Incident and Assign a Coordinator

Record:

- Detection timestamp and earliest suspected start of compromise.
- Key type, key identifier, issuer, and affected environments.
- Who detected it, alert source, and initial evidence.
- Systems authorized to sign/decrypt or trusting the key.
- Incident coordinator, and leads for issuer, verifier, KMS/HSM, and internal communications.

Use a single incident ID to correlate logs, revocation decisions, key replacements, tests, and post-incident reports.

### 3.2. Preserve Evidence Before Changes Erase Traces

Collect and protect:

- Audit logs from KMS/HSM, secrets managers, and key management systems.
- Access history for secrets stores, backups, snapshots, and CI/CD pipelines.
- Token issuance logs and key rotation metadata.
- JWKS snapshots, discovery metadata, and configuration change history.
- Token verification logs across API gateways, resource servers, and authorization servers.
- Network/access logs covering JWKS fetches, signing API calls, and keystore access.

Record timestamps against synchronized clocks, preserve originals, and restrict access under organizational forensic procedures. Never paste private keys or secrets into tickets, chats, or logs to illustrate the incident.

### 3.3. Isolate Continued Key Usage

Depending on incident type:

- Stop the issuer from signing tokens with the compromised key.
- Revoke credentials or signing permissions inside KMS/HSM.
- Isolate accounts, workloads, pipelines, or hosts able to reach the key.
- For HMAC, identify all secret copies and prepare replacement across every verifier.
- For JWE, halt new encryption using the compromised key and assess previously encrypted data.
- Secure accounts authorized to edit JWKS, discovery metadata, and trust configurations.

If an attacker retains permission to call the signing service, deleting a private key file from one host alone is insufficient to prevent forged signatures.

### 3.4. Select Immediate Blocking Controls

For a compromised signing key, the most effective containment is forcing every verifier to reject signatures verified with that key. Achieve this via:

- Key-identity denylists at verifiers.
- Updating trust configuration to drop the key from accepted key sets.
- Updating JWKS and forcing cache refreshes.
- Updating policies at gateways and independent resource servers.
- Disabling the issuer/profile if exact affected keys cannot yet be isolated.

Never rely solely on removing the key from JWKS; caches or fallbacks may keep accepting the old key.

## 4. Scoping the Affected Key

### 4.1. Establish a Stable Key Identity

Do not rely solely on **kid** to identify a key. `kid` is an issuer-assigned identifier, not a global identifier, and may be omitted, duplicated, or reused.

Cross-reference:

- Configured issuer or trust domain.
- Key ID (**kid**) in JWKS and token headers.
- Cryptographic JWK thumbprint or public key fingerprint per RFC 7638 where applicable.
- Key version/resource ID in KMS/HSM.
- Key type, algorithm, `use`, `key_ops`, and purpose.
- Creation, activation, rotation, revocation, and deletion timestamps.

For HMAC secrets or unexposed private keys, use the keystore asset/key-version identifier; never generate a fingerprint by logging the secret. Incident identifiers must enable verifiers to block the exact key material even when headers carry a different or missing `kid`.

### 4.2. Inventory Everywhere the Key Is Used

Locate all:

| Scope | Question |
|---|---|
| Issuer | Which services sign or encrypt with the key? |
| Verifier | Which APIs/clients verify with the public key or HMAC secret? |
| Token profile | Which access tokens, ID tokens, service tokens, or business tokens use the key? |
| Audience | Which resource servers accept tokens from the key? |
| Environment | Which production, staging, development, DR, or tenant scopes share key material? |
| KMS/HSM | Who holds permissions to sign, export, rotate, or change policies? |
| JWKS | Which endpoints publish the key, and where is it cached? |
| Backup/replica | Which regions, accounts, or recovery systems hold copies? |
| Downstream | Do token-exchange or downstream services mint follow-on tokens from affected tokens? |

If the same key material was reused across multiple contracts, assess all of them. Do not confine investigation to the first service that spotted the incident.

### 4.3. Distinguish Compromised Keys from Compromised Trust Channels

If the private key remained safe yet an attacker altered the JWKS, verifiers may have loaded the attacker's public key. In that case:

1. Regain control of publishing accounts and channels.
2. Verify issuer metadata and JWKS URI through an independent trusted source.
3. Inspect every JWKS version verifiers might have fetched.
4. Identify rogue key entries and the time window they were published.
5. Purge poisoned caches and replace trust configurations.
6. Re-verify permitted key fingerprints before re-enabling verification.

Never trust a newly fetched JWKS solely because it downloaded cleanly from an endpoint suspected of compromise.

## 5. Blocking Keys and Revocation in Distributed Systems

### 5.1. Blocking by Issuer and Key Identity

An emergency denylist should bind to the issuer/trust domain and selected key identity, for example:

~~~yaml
emergency_key_blocks:
  - issuer: "https://id.example.com"
    kid: "signing-2026-01"
    key_thumbprint: "sha256-thumbprint-placeholder"
    reason: "suspected_signing_key_compromise"
    blocked_at: "2026-11-16T12:00:00Z"
    status: blocked
~~~

This is illustrative data, not a standard schema. Timestamps and identifiers must come from the actual incident record and inventory.

Verifiers should check key identity after the resolver selects a candidate from a trusted source. Even when blocking early by configured issuer/key ID pairs, ensure aliases or missing `kid` values cannot resolve to the same blocked key material. JWK thumbprints or key versions provide more stable identification than `kid` alone.

Never trust an unverified **iss** claim as the sole basis for selecting a denylist. The issuer is determined by the endpoint contract; headers and payloads are untrusted inputs.

### 5.2. Removing the Key from JWKS

After blocking at verifiers, remove the compromised public key from the public JWKS so new verifiers do not fetch it. Ensure:

- JWKS updates propagate across all regions, replicas, and CDNs.
- The compromised key entry is stripped from the published key set.
- Discovery endpoints still point to the right JWKS.
- CDNs, reverse proxies, and intermediary caches received the update.
- No automated job restores an old published version.

JWKS removal is one step in the workflow, not an instant revocation mechanism for every verifier.

### 5.3. Handling Caches and Stale Fallbacks

Verifiers may retain public keys in memory or HTTP caches. Some systems also use stale-if-error or local caches to keep verifying during JWKS outages.

During an incident:

1. Issue cache refresh/purge commands to all verifiers, gateways, and regions.
2. Evict the compromised key from active caches.
3. Check whether libraries or services hold old keys in memory longer than TTL.
4. Disable stale fallback for the blocked key; JWKS fetch failures must never resurrect a revoked key.
5. Confirm verifiers are enforcing the updated policy/denylist before declaring containment.

Do not extend cache TTLs to reduce load during revocation. During an incident, reliably enforcing blocks outweighs continuing verification with old keys.

### 5.4. Blocking Must Reach Every Verifier

One issuer may serve tokens to many APIs, each with its own caches and deployment schedules. Confirm:

- All resource servers received the denylist or blocking configuration.
- Gateways, edge nodes, batch workers, and queue consumers updated.
- DR/standby regions do not keep trusting the old key.
- Legacy verifiers or low-traffic services no longer hold old JWKS snapshots.
- Third-party verifiers have been notified per contract.

If a verifier cannot apply the block, isolate it from protected traffic or switch it to fail-closed mode per policy. Never declare system-wide revocation simply because the central JWKS was updated.

## 6. Generating and Distributing Replacement Keys

### 6.1. Generate New Keys Inside a Restored Trust Domain

Before issuing with a new key:

- Confirm the attacker no longer has access to KMS/HSM, secrets managers, pipelines, or admin accounts.
- Generate new key material via approved procedures.
- Never copy or reuse suspected compromised private keys or secrets.
- Assign a new, unique key version and **kid**.
- Bind the key to the right issuer, algorithm, and purpose.
- Restrict signing/decryption rights by workload under least privilege.
- Record the key fingerprint/version in the incident record.

If the administrative domain or key-admin account remains compromised, generating a new key inside that same domain does not restore trust.

### 6.2. Distributing the Replacement Public Key

For asymmetric signatures:

1. Publish the new public key via the restored and verified JWKS.
2. Verifiers fetch and validate key type, algorithm, purpose, and fingerprint.
3. Verify caches across regions and services.
4. Run test tokens with the new key through all relevant verifiers.
5. Only after confirmation does the issuer start signing with the new private key.

During routine rotation, old keys remain active in overlap. For a compromised key, **maintain zero overlap accepting that key**. The old key must stay blocked independently of whether the new key is ready.

### 6.3. Replacing HMAC Secrets

For HMAC:

- Generate a new secret inside the restored secrets vault.
- Replace the secret at the issuer and all verifiers permitted to verify.
- Delete or disable old secret copies across all accessible regions and backups.
- Block the old secret by key version/secret identifier; never retain it as a fallback.
- Confirm no service still uses the old secret before resuming traffic.

If a verifier cannot update to the new secret, reject its tokens or isolate that verifier. Never keep accepting a leaked secret for compatibility.

### 6.4. Replacing JWE Decryption Keys

For decryption keys:

- Generate a new recipient key and publish/configure the new public encryption key for senders per contract.
- Stop encrypting new data to the recipient using the compromised key.
- Update senders, verifiers/decryptors, and all relevant queues/workers.
- Determine which historical ciphertexts require decryption, re-encryption, or retirement.
- If plaintext data may have been read, handle it as a data breach; rotate secrets or credentials embedded in payloads if needed.

Never treat rotating a JWE key as restoring confidentiality to ciphertexts an attacker already copied and decrypted.

## 7. Assessing Affected Tokens

### 7.1. Identifying Tokens by Key Identity and Time

Gather the following from logs and issuance systems:

| Data | Purpose |
|---|---|
| Issuer / contract ID | Identifies trust domain and profile |
| **kid** / key version / thumbprint | Links tokens to signing/decryption keys |
| Algorithm and key use | Distinguishes signatures, MACs, and encryption |
| Server-recorded issuance timestamp | Correlates against potential exposure window |
| **iat**, **nbf**, **exp** | Reference lifetime and validity window, weighted by trustworthiness |
| **jti** | Locates specific tokens if issuer stores issuance records |
| **sub**, **client_id**, **act** | Assesses affected principals/actors |
| **aud**, scopes, and token profile | Identifies potentially affected resources and permissions |
| Verifier logs | Finds accepted tokens and related requests |
| KMS/HSM audit | Finds anomalous signing/decryption calls |

If tokens lack **kid**, or multiple `kid`s map to one key material, correlate via key resolver history, key version, or fingerprint rather than searching logs solely for `kid` strings.

### 7.2. Never Rely Solely on `iat` as Proof

Once a signing private key or HMAC secret leaks, an attacker can craft tokens with backdated **iat**, distant **exp**, or arbitrary **jti**. Consequently:

- **iat** inside a token does not prove when the token was signed.
- **jti** cannot enumerate forged tokens if the attacker picks arbitrary IDs.
- **sub**, **aud**, **scope**, or **client_id** claims signed by the attacker with the leaked key may also be fabricated.
- Trusted timestamps from issuance databases, KMS/HSM audits, and server logs carry far greater forensic weight than self-asserted token claims.

A signature alone cannot reliably distinguish real tokens from forged ones once an attacker holds the signing key. A signature proves only which key created the token; after compromise, it no longer proves the issuer authorized its contents.

### 7.3. Determining the Exposure Window

Construct a timeline:

1. Earliest time with evidence of unauthorized access to key material or signing rights.
2. Time anomalous behavior began.
3. Last confirmed legitimate use of the key.
4. Time the issuer stopped signing or using the key.
5. Time every verifier finished blocking the key.
6. Time the replacement key was verified and put into service.

If the exact compromise start time is unknown, use the earliest evidence-supported bound and widen investigation scope accordingly. Never use the detection time as the incident start time.

### 7.4. Classifying Affected Tokens and Data

| Group | Assessment Approach |
|---|---|
| Tokens recorded by issuer as minted with the compromised key | Legitimate pre-incident issuances per records, yet lifetime and revocation policy still apply |
| Tokens signed with the compromised key lacking issuance records | Likely forged; claims cannot be trusted based on signature |
| Tokens accepted by verifiers during the exposure window | Investigate requests, resources, actions, and accessed data |
| Unexpired tokens still using the blocked key | Must be rejected once denylists take effect |
| Refresh tokens or token exchanges signed with the compromised key | Assess grants, sessions, and downstream child tokens |
| JWEs encrypted under a compromised decryption key | Assess whether plaintext was read, including historical ciphertexts |
| Tokens signed with another key yet minted from a forged token | Trace downstream issuance chains and revoke derived tokens as needed |

### 7.5. Revoking Only Discovered Tokens Is Insufficient

When a signing key leaks, an attacker can mint forged tokens absent from any issuance database. Denylisting only discovered **jti** values is therefore insufficient.

The clearest, strongest measure is rejecting every token verified by the compromised key identity across the relevant issuer/profile scope. That may invalidate legitimate tokens minted with that key; anticipate and communicate that consequence in the incident plan.

## 8. Revoking Related Tokens, Sessions, and Permissions

### 8.1. JWT Access Tokens

If resource servers verify access tokens offline, tokens remain accepted until **exp** if verifiers still trust the old public key. During a signing-key incident:

- Block the key identity to reject every token signed by that key.
- Where needed, also revoke known tokens by **jti** as an extra layer—not a substitute for blocking the key.
- Update gateways, APIs, and authorization caches.
- Require fresh tokens minted under the replacement key after re-verifying grants and principals.
- Monitor for requests continuing to send tokens using the old key.

Never merely shorten token lifetimes at the issuer; previously minted or attacker-forged tokens can still carry future **exp** timestamps.

### 8.2. Refresh Tokens and Grants

If refresh tokens are JWTs signed by the compromised key:

- Block the key to reject refresh tokens signed with that key identity.
- Revoke related grants/sessions in server-side state stores.
- Inspect refresh-token rotation families and reuse detection logs.
- Prevent old refresh tokens from minting new access tokens post-incident.

If refresh tokens are opaque tokens, inspect state stores and revoke affected tokens/grants. Never assume all refresh tokens carry **kid** or are JWTs.

### 8.3. ID Tokens and Login Sessions

If ID tokens used the compromised key:

- Relying parties must reject ID tokens verifying against the blocked key.
- Audit login sessions established during the exposure window.
- Revoke or force re-authentication for at-risk sessions per policy.
- Check nonce/session bindings and related authentication events.

The fact that an older ID token once verified does not prove an active session remains safe after issuer compromise.

### 8.4. Business and Derived Tokens

Password reset, email verification, action tokens, or service tokens may share the same signing key. If so, those business endpoints must also block the key and evaluate:

- Whether requests already completed.
- Whether one-time tokens were consumed or remain valid.
- Which accounts, emails, transactions, or resources were affected.
- Whether token-exchange or intermediary services minted new tokens from forged tokens.

If forged tokens triggered password resets, email verifications, or transactions, investigate business state and reverse/lock via dedicated remediation workflows.

### 8.5. Assessing Actions Already Executed

Do not stop at finding tokens. Locate requests authenticated under the compromised key:

- Resources read or downloaded.
- Data created, modified, deleted, or exported.
- Permissions, roles, tenant memberships, or credentials altered.
- Sensitive transactions or actions approved.
- New tokens minted or exchanged.
- Downstream systems that trusted verification results from affected verifiers.

Distinguish **potentially forgeable tokens** from **confirmed unauthorized actions**. Incident reports must clearly state evidence and uncertainty bounds.

## 9. Service Recovery and Re-Establishing Trust

### 9.1. Preconditions Before Re-Enabling

Resume issuance/verification only after:

- The compromise vector has been isolated or remediated.
- Access permissions across KMS/HSM, secrets managers, JWKS publishers, and pipelines have been audited.
- A new key has been generated inside a trusted governance domain.
- The new public key/secret has been securely distributed to the right parties.
- All required verifiers enforce the old-key block.
- Caches and stale fallbacks cannot resurrect the revoked key.
- Positive and negative verification tests pass across all critical verifiers.
- Workflows for token re-issuance, re-authentication, or state recovery are ready.

### 9.2. Verification Through an Independent Channel

If JWKS/discovery or publishing accounts were compromised, verify the new key's fingerprint via an independent channel trusted by the organization. Never treat the suspected compromised endpoint alone as sole proof of the new key.

An independent channel may be an approved key-governance workflow, controlled configuration management, or signed/authenticated confirmation from the responsible team. The exact mechanism must match organizational trust architecture.

### 9.3. Re-Issuing Tokens and Requiring Re-Authentication

- Mint new tokens only after re-validating principals, clients, grants, and permissions.
- Require login/re-authentication whenever sessions or ID tokens may have been forged.
- Require clients to obtain fresh access tokens through normal token-issuance flows.
- Never blindly carry over claims from untrusted old tokens.
- For one-time business tokens, generate fresh requests bound to new server-side state.

### 9.4. Never Roll Back to a Compromised Key

If the new key hits deployment problems, fail over to another independently generated, protected, and verified backup key. Never re-enable a compromised key to restore availability. If no trusted path exists, temporarily deny functionality depending on the key rather than accepting potentially forged tokens.

## 10. Sample Incident Response Playbook

### 10.1. Phases

| Phase | Objective | Key Actions | Completion Evidence |
|---|---|---|---|
| 0. Detect | Confirm suspicion | Record incident ID, key type, issuer, and timestamps | Incident opened |
| 1. Contain | Stop attacker signing/decrypting | Halt signing, revoke permissions, block key identity | Issuer stops using key; verifiers enforce deny |
| 2. Scope | Bound impact | Inventory, logs, tokens, profiles, audiences, data | List of affected systems and tokens |
| 3. Recover | Restore trust | Generate new key, publish safely, update verifiers | Tests pass on all critical verifiers |
| 4. Revoke | Invalidate old authority | Revoke tokens/grants/sessions and derived tokens | Old state blocked |
| 5. Review | Lessons learned | Forensics, data impact, strengthen controls | Incident report and action items |

Phases may run in parallel across teams, yet re-opening verification depends strictly on containment and trust-recovery evidence.

### 10.2. Decision Flow

~~~mermaid
flowchart TD
    A[Suspected key incident detected] --> B{Asset / key type?}
    B -->|Signing private key or HMAC secret| C[Stop signing and block key identity]
    B -->|JWE decryption key| D[Stop decrypting / new encryption with leaked key]
    B -->|JWKS or metadata trust| E[Isolate publisher and verify trust independently]
    B -->|Public key exposure only| F[Check origin and permissions; do not treat public key as secret]
    C --> G[Inventory issuers, verifiers, profiles, and tokens]
    D --> H[Assess ciphertexts and potentially exposed data]
    E --> G
    F --> I{Evidence of trust tampering?}
    I -->|Yes| E
    I -->|No| J[Close alert or keep monitoring]
    G --> K[Revoke affected tokens/sessions/grants]
    H --> K
    K --> L[Generate and distribute replacement key via restored trust]
    L --> M[Test all verifiers]
    M --> N[Monitor and close incident]
~~~

### 10.3. Incident Record Template

~~~yaml
incident:
  id: SEC-INC-EXAMPLE
  status: active
  detected_at: "2026-11-16T12:00:00Z"
  suspected_start: "unknown"
  key:
    issuer: "https://id.example.com"
    kid: "signing-2026-01"
    key_version: "kms-key-version-placeholder"
    thumbprint: "sha256-thumbprint-placeholder"
    purpose: signing
    algorithm: PS256
  containment:
    issuer_signing_stopped: true
    verifier_key_blocked: true
    jwks_entry_removed: true
    caches_purged: pending
  impact:
    contracts_under_review:
      - orders-access-v1
      - inventory-access-v1
    verifiers_confirmed_blocked: []
    tokens_and_sessions_under_review: true
    data_access_review: pending
  recovery:
    replacement_key_created: pending
    replacement_jwks_verified: pending
    verifier_conformance_passed: pending
~~~

This template illustrates incident record structure only. Never put key material, secrets, bearer tokens, or sensitive data directly inside incident YAML.

## 11. Testing Revocation Readiness Before an Incident

A procedure existing only on paper has not proven it can execute within required timeframes. Test periodically in controlled environments.

| ID | Scenario | Expected Outcome |
|---|---|---|
| K01 | Block a key ID cached by verifiers | Tokens using that key fail once block policy takes effect |
| K02 | Delete key from JWKS while verifier holds old cache | Test proves denylist/cache purge blocks old key |
| K03 | Token uses `kid` alias pointing to same key material | Key fingerprint/version remains blocked |
| K04 | Token omits `kid` yet resolver picks compromised key | Verifier still rejects by key identity |
| K05 | One region fails to fetch updated JWKS | Region is detected and stops accepting blocked key |
| K06 | JWKS endpoint fails with stale fallback enabled | Revoked key cannot be resurrected from cache |
| K07 | One issuer replica still signs with old private key | Test detects rogue replica and confirms signing halt |
| K08 | Old HMAC secret remains on a legacy verifier | Un-updated verifier is isolated or rejects |
| K09 | JWT refresh token uses compromised key | Token endpoint rejects and invalidates grant/family |
| K10 | One-time business token already used but unexpired `exp` | Replay rejected via server-side state |
| K11 | JWE decryption key revoked | New ciphertexts no longer processed by old key; historical data assessed |
| K12 | Replacement key published | Every verifier fetches new key and passes test tokens |
| K13 | New key incompatible with one verifier | That verifier is never restored by re-enabling the old key |
| K14 | KMS signing permission revoked | Old identities can no longer invoke signing calls |

### 11.1. Revocation Time Objectives

Organizations should set measurable targets, such as:

- Time from detection to signing halt.
- Time from decision until every verifier blocks the key identity.
- Time to purge caches across all regions.
- Time to revoke refresh tokens/grants/sessions.
- Time to validate replacement keys and reopen each service.

Never treat a sample number as a universal SLA. Targets must reflect architecture, risk, verifier count, and automation maturity. What matters is knowing precisely when blocking has taken effect everywhere.

## 12. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Deleting key solely from JWKS | Caches may continue trusting old key | Enforce verifier denylists and purge caches |
| Waiting for old tokens to expire | Attacker can keep minting new tokens | Block the key immediately |
| Revoking only discovered `jti` values | Misses unrecorded forged tokens | Block the entire compromised key identity |
| Trusting `iat` to separate real vs. forged tokens | Attacker can backdate claims | Use trusted logs/issuance records; block the key |
| Keeping compromised key in overlap | Continues accepting forged signatures/MACs | Zero overlap for compromised keys |
| Rotating private key only at the issuer | Verifiers or replicas retain old config | Synchronize blocks and updates across all verifiers |
| Forgetting staging/DR/secondary regions | One domain still accepts forged tokens | Inventory all environments and replicas |
| Forgetting refresh tokens or child tokens | Attacker can keep requesting fresh tokens | Revoke grants, families, and derived tokens |
| Confusing public key visibility with secret exposure | Unnecessary revocation causing outages | Classify private vs. public material accurately |
| Reusing key material or `kid` | Resolvers may select the wrong key | New key, new `kid`/version, distinct fingerprint |
| Trusting a newly updated JWKS from a hijacked source | Attacker keeps distributing rogue keys | Restore trust through an independent channel |
| Rolling back by re-enabling the old key | Reopens forgery vector | Use only verified replacement keys |

## 13. Revocation and Impact Assessment Checklist

**Triage and containment**

- [ ] Correctly classify key/asset type: signing private key, HMAC secret, JWE decryption key, or trust/distribution credential.
- [ ] Open incident, recording detection time and earliest possible compromise point.
- [ ] Preserve KMS/HSM, JWKS, issuer, verifier, and access logs.
- [ ] Halt unauthorized signing/decryption and revoke related access permissions.
- [ ] Block key identity across every verifier; never rely solely on JWKS removal.

**JWKS and trust**

- [ ] Remove compromised key from JWKS and all replicas/CDNs.
- [ ] Purge caches, memory caches, and stale fallbacks.
- [ ] Block by issuer alongside key version/fingerprint; handle aliases or missing `kid`.
- [ ] Verify metadata/JWKS via an independent channel if publisher/trust was compromised.
- [ ] Collect confirmation from every verifier, region, gateway, and DR site.

**Token and business impact assessment**

- [ ] Inventory every contract, issuer, audience, profile, and environment using the key.
- [ ] Locate tokens by key identity, issuance records, and verification logs.
- [ ] Never rely solely on `iat`, `jti`, or untrusted claims to spot forged tokens.
- [ ] Revoke affected access tokens, refresh tokens, grants, sessions, and business tokens.
- [ ] Investigate executed requests, accessed data, and derived tokens.
- [ ] Separately assess data confidentiality impact when a JWE decryption key leaks.

**Recovery**

- [ ] Confirm compromise vector is remediated and administrative rights audited.
- [ ] Generate new key material and new key ID/version inside a trusted domain.
- [ ] Publish/exchange replacement key via a verified channel.
- [ ] Every verifier enforces the old denylist and verifies tokens under the new key.
- [ ] Never re-enable a compromised key as a rollback.
- [ ] Monitor for old tokens, verification errors, and anomalous post-recovery activity.

**Key takeaway:** When a signing key or HMAC secret leaks, signatures can no longer distinguish legitimate tokens from forged tokens minted by an attacker using that same key. Block the entire key identity at verifiers, purge caches/JWKS, audit all related tokens and actions, revoke affected sessions and grants, and recover using a new key over verified trust. For JWE decryption keys, assess both historical ciphertexts and potentially exposed plaintext data.

## Reference Standards

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): Signature/MAC mechanism and protected header.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): Encryption, key management, and authentication tags.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key parameters.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and key requirements.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): Stable fingerprints for JWKs.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Binding issuer, audience, algorithms, and keys during JWT verification.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): OAuth token revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Checking token state.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Protecting refresh tokens and OAuth token handling practices.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): Cryptographic key lifecycle management and protection.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): Organizing cybersecurity incident response and recovery.
