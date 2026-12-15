# Key Access Audit

## 1. What Is a Key Access Audit?

A **key access audit** is the activity of recording, monitoring, and reviewing who or which workload accessed, used, or modified cryptographic keys. In OAuth 2.0/OIDC systems, keys can be used to sign JWT access tokens, verify signatures, encrypt data, secure mTLS connections, or prove key possession via DPoP. Without controlling access to and operations on keys, attackers can forge tokens, decrypt data, or impersonate workloads.

A useful audit trail must answer:

- **Who** requested the operation: user, service principal, workload identity, or administrator?
- **Which key** was used: key ID, version, alias, purpose, and environment?
- **What operation** occurred: sign, decrypt, retrieve public key, rotate, modify policy, disable, or schedule deletion?
- **When and from where**: timestamp, workload, network origin, and request/correlation ID?
- **What outcome**: succeeded, denied, policy error, or service error?
- **Why**: which business flow triggered the request and which policy permitted it?

Key access auditing is part of key governance and security monitoring. It helps detect anomalous key usage, prove policy enforcement, investigate incidents, and supply evidence for audits.

### Distinguishing Key Audits from Token Audits

| Audit Type | Observed Target | Example |
|---|---|---|
| Key access audit | Cryptographic keys and key operations | Workload calls KMS to sign a JWT with key version **signing-2026-03** |
| Token issuance audit | Token minting | AS issues an access token to client **order-worker** for audience Payment API |
| Token usage audit | Resource Server acceptance/rejection of tokens | Request rejected due to wrong audience |
| Identity/admin audit | Changes to identities and permissions | Admin grants **kms.sign** permission to a new workload |
| Data access audit | Accessing protected data | Service decrypts records containing payment information |

Different audit types can correlate via timestamps, principals, key IDs, token **kid**, request IDs, and correlation IDs. **Raw tokens or key material never need to be logged** to link events; standardized metadata is generally sufficient for investigation.

## 2. Which Key Types Require Auditing?

A token security architecture involves multiple key types, each with distinct purposes and sensitivity levels.

| Key Type | Purpose | Events to Track |
|---|---|---|
| JWT signing private key | Sign JWT access tokens or assertions | Sign operations, principal, key version, policy decision, volume |
| JWT verification public key | Verify token signatures | Public key retrieval, JWKS publication/changes, key status |
| Encryption/decryption key | Encrypt data or perform envelope encryption | Encrypt/decrypt, unwrap, generate data key, key version |
| mTLS private key/certificate | Authenticate workloads and bind tokens to certificates | Key usage, certificate issuance/rotation/revocation |
| DPoP private key | Sign per-HTTP-request proofs | Key creation/usage, key binding, and client lifecycle |
| Client authentication key | **private_key_jwt** or signing client assertions | Assertion signing, client identity, key rotation |
| Backup/archive key | Protect backups or archival keys | Restores, exports/imports if allowed, access approvals |

For asymmetric signing, private keys must be strictly protected; public keys can be published via JWKS for Resource Server verification. Fetching public keys from JWKS is typically less sensitive than signing with private keys, yet **changes to JWKS contents, `kid` changes, origin changes, or public key deletions** directly affect token verification and require integrity auditing.

For symmetric keys, the same secret can serve both signing/verification or encryption/decryption depending on the algorithm. Read/export permissions on key material can expose the ability to forge signatures or decrypt data. Prefer KMS/HSM and designs that prevent applications from retrieving raw keys whenever the use case allows.

## 3. Distinguishing Key Metadata from Key Material

Audits must record enough detail to identify keys while strictly avoiding recording the keys themselves or secret data.

| Data | Should It Be Audited? | Reason |
|---|---|---|
| Key ID / key version | Yes | Identifies which key was used |
| Alias / purpose / environment | Yes, per policy | Helps classify keys |
| Algorithm / key type / key size | Yes | Evaluates configuration and compatibility |
| Principal / workload identity | Yes | Identifies who performed the action |
| Operation / result / timestamp | Yes | Builds investigative event sequences |
| Public key fingerprint/thumbprint | Optional | Identifies public keys without storing private keys |
| Raw private key / secret | **No** | Exposes signing or decryption capability |
| Raw symmetric key | **No** | Exposes cryptographic secret |
| Full access token / refresh token | **No** | Tokens can act as usable credentials |
| Decrypted plaintext | No, unless business data is separately authorized for auditing | Prevents sensitive data leakage |
| Full request payload | Only when justified and filtered | May contain PII, tokens, or secrets |

Never put private keys, passwords, API secrets, raw tokens, or decrypted contents into application logs, exceptions, tracing spans, message queues, or audit events. To link events, use key IDs, token `kid`, `jti`, fingerprints, or request IDs per data policy.

## 4. Key Operations to Record

Classify operations across the key lifecycle rather than logging only sign/decrypt calls.

### Creation and Configuration

- Create key or new key version.
- Import key, if permitted by workflow.
- Create alias and map alias to key version.
- Modify purpose, algorithm, key policy, IAM permissions, or HSM partitions.
- Grant permissions to a new principal or revoke old principal permissions.
- Modify rotation, exportability, backup, or replication settings.

### Usage

- Sign JWTs, client assertions, or DPoP proofs.
- Verify signatures if performed inside KMS/HSM.
- Encrypt/decrypt, wrap/unwrap keys, or generate data keys.
- Fetch public keys or download JWKS.
- Perform operations with an older key version during post-rotation overlap windows.

### Modification and Termination

- Rotate keys or promote new key versions.
- Disable/enable keys.
- Revoke certificates or revoke key bindings.
- Schedule/cancel deletion and destroy keys.
- Restore/import key backups.
- Change key status due to incidents or policy violations.

Failed events must also be recorded. For instance, **AccessDenied**, **InvalidKeyState**, **SignatureFailure**, or signing requests from non-allowlisted principals can signal misconfigurations or permission probing. Distinguish repeated operational errors from deliberate anomalies.

## 5. Who May Use Which Keys?

Key access auditing is meaningful only when policies define exactly which principals may perform which operations on which keys.

| Principal | Key | Permitted Actions | Disallowed Actions |
|---|---|---|---|
| **authorization-server** | JWT signing key | Sign with active key version | Export private key, schedule deletion |
| **payment-api** | JWT verification public key | Read public key/JWKS | Sign or decrypt with signing key |
| **billing-worker** | Billing data encryption key | Encrypt/decrypt data within workload scope | Sign JWTs or administer key policy |
| **key-rotation-operator** | Signing key | Promote version, initiate rotation per approval | Read raw private key |
| **security-auditor** | Audit logs/key metadata | Read audit evidence | Sign, decrypt, or alter logs |
| **break-glass-admin** | Key administration | Time-bound emergency permissions with approval | Unmonitored standing access |

Apply these principles:

1. **Least privilege:** grant only needed actions; signing permission does not imply admin or export permissions.
2. **Separation of duties:** key policy approvers should be independent from executors when risk warrants.
3. **Environment isolation:** production, staging, and development keys must remain strictly separate.
4. **Purpose separation:** avoid using one key across unrelated purposes whenever separable.
5. **Workload identity:** bind permissions to authenticated workload identities rather than shared credentials.
6. **Time-bound access:** support/emergency access requires expiration, justification, and auditing.
7. **Deny by default:** principals not explicitly declared in policy cannot use keys.

Never grant private key read access to every service simply because those services verify JWTs. With asymmetric signing, Resource Servers only need public keys from JWKS or an equivalent trusted source.

## 6. Auditing JWT Signing and JWKS Verification Flows

Suppose the Authorization Server signs JWT access tokens using a private key in KMS/HSM. The JWT header can include **kid** so Resource Servers locate the matching public key:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "as-signing-2026-03"
}
```

**kid** is a key identifier in the issuance/verification contract—not a secret. Resource Servers fetch public keys from a trusted configured JWKS and verify the signature and claims such as **iss**, **aud**, **exp**, and **scope**.

### Events to Correlate

1. AS requests KMS/HSM to sign the JWT.
2. KMS/HSM records the principal, key ID/version, operation, and outcome.
3. AS records a token issuance event with **client_id**, **jti** or appropriate token identifier, **kid**, audience, scope, and correlation ID.
4. AS issues the token to the client.
5. Resource Server records verification results and authorization decisions without logging raw tokens.
6. During key rotation, audits link old/new key versions and the cutover timestamp.

Example JWT signing audit event:

```json
{
  "event_id": "evt-key-501",
  "timestamp": "2026-11-23T10:45:12Z",
  "actor": {
    "type": "workload",
    "id": "authorization-server-prod"
  },
  "key": {
    "key_id": "as-signing-key",
    "version": "v7",
    "kid": "as-signing-2026-03",
    "purpose": "jwt-access-token-signing",
    "algorithm": "RS256"
  },
  "operation": "SIGN",
  "resource": "oauth-access-token",
  "result": "SUCCESS",
  "correlation_id": "corr-82f1",
  "policy_id": "jwt-signing-prod-v4"
}
```

This payload illustrates metadata only; it contains no JWT, private key, or full claims. A standardized **jti** may be added if correlation to token issuance logs is needed, while assessing event linkability to users or transactions.

### Distinguishing Sign Operations from Token Issuance

A signing operation may serve a token, client assertion, or another message type. Therefore, do not infer every **SIGN** event represents access token issuance. The AS should emit separate issuance events correlated via correlation ID, key ID, and safe token identifiers. Conversely, an issuance event lacking a corresponding signing operation (when architecture mandates KMS signing) can indicate a logging gap or alternate signing path needing investigation.

## 7. Auditing Key Access in KMS/HSM

KMS/HSM typically enforces key operations and policies. Auditing must combine two sources:

- **Control-plane events:** key creation, policy edits, alias updates, rotations, disabling, scheduled deletion, replication changes, or access changes.
- **Data-plane events:** sign, decrypt, encrypt, unwrap, generate data key, verify, or export if supported.

Not every provider logs all operations identically. Verify the service's event catalog, fields, retention limits, and semantics. If KMS logs only a subset of operations to the audit stream, applications may need supplemental application audits for business context.

### Questions When Configuring KMS/HSM Audits

- Is auditing enabled across all required accounts/projects/subscriptions and regions?
- Are both successful and failed operations logged?
- Is the logged principal the actual workload identity or merely an intermediate role?
- Do key IDs and key versions sufficiently distinguish rotations?
- Are key policy, grant, alias, and deletion schedule changes logged?
- Are audit logs shipped to an independent security account/project?
- Can KMS operational principals modify or delete the audit logs themselves?
- Are alerts configured when the log pipeline stops delivering or lags?
- Can KMS events be reconciled against token issuance, application requests, and deployments?

For self-managed HSMs, also audit administrative logins, partition/role changes, backups/restores, firmware/config changes, and key ceremony actions per policy. Appliance logs must be time-synchronized and shipped to controlled storage.

## 8. Key Lifecycle and Audit Evidence

Every key needs an inventory and clear lifecycle states:

```mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Generated
    Generated --> Active
    Active --> Rotating
    Rotating --> ActiveNewVersion
    ActiveNewVersion --> RetiringOldVersion
    RetiringOldVersion --> Disabled
    Disabled --> Destroyed
    Active --> Compromised
    Rotating --> Compromised
    Compromised --> Disabled
    Disabled --> [*]
    Destroyed --> [*]
```

State names and transitions are a reference model; real implementations follow KMS/HSM policies and key types.

| Stage | Required Audit Evidence |
|---|---|
| Plan/approval | Owner, purpose, environment, risk classification, approval |
| Generate/import | Principal, algorithm, key size, key ID/version, origin |
| Activate | Approver, timestamp, policy, and authorized workloads |
| Use | Operation, principal, key version, outcome, request/correlation ID |
| Rotate | Old/new versions, cutover time, overlap window, approver |
| Retire/disable | Reason, impact, consumers migrated to new key |
| Revoke/compromise | Incident ID, containment, affected tokens/certificates |
| Destroy | Approval, timestamp, outcome, and confirmation of zero dependencies |

A good inventory records owner, purpose, algorithm, key size, creation date, activation date, cryptoperiod, rotation policy, environment, dependent services, and status. Never put key material into inventories.

### Rotation and Overlap Windows

When rotating JWT signing keys:

1. Create a new key version in KMS/HSM.
2. Publish the new public key to JWKS with a new **kid**.
3. Allow Resource Servers time to fetch and cache the new public key per policy.
4. Switch the AS to sign new tokens with the new key version.
5. Keep the old public key long enough to verify unexpired JWTs signed before cutover.
6. Once old tokens expire and cache/JWKS propagation completes, retire the old key per policy.
7. Audit all timestamps, versions, **kid** values, approvals, and verification checks.

Never delete the old public key the instant the AS switches to the new key; Resource Servers may still need to verify existing tokens. Conversely, leaving the old private key capable of signing long after cutover expands the attack surface. Disable signing on the old version while retaining the public key for verification if KMS and architecture permit.

## 9. Detecting Anomalous Key Access

Auditing has operational value only with detection rules and accountable responders.

| Signal | Potential Risk | Investigation Action |
|---|---|---|
| Unknown principal calling **Sign** | Compromised workload or overly broad policy | Verify workload, deployment, and key policy |
| Sudden spike in signing volume | Abnormal token issuance or error loop | Cross-check client, audience, scope, and request rate |
| Bulk **Decrypt** after hours | Unauthorized data exfiltration | Inspect principal, tenant, resources, and incident |
| Repeated **AccessDenied** on a key | Permission probing or misconfiguration | Verify request origin and recent policy changes |
| Production key accessed by staging workload | Environment boundary breach | Block principal, verify network/identity binding |
| Key policy modified then key used immediately | Privilege escalation | Cross-check approval, actor, and change ticket |
| Unscheduled deletion or key disablement | Sabotage or outage induction | Trigger high-priority alert and inspect changes |
| Unexpected public JWKS changes | Key substitution or misconfiguration | Check issuer, JWKS origin, `kid`, thumbprint |
| Old key still signing post-cutover | Incomplete rotation or retained permissions | Inspect aliases, versions, and signing policies |
| Audit log generation stops | Pipeline failure or tampering | Alert on log silence; inspect collector and source |

Do not apply one fixed threshold to every system. Baselines must reflect workload type, token issuance cadence, operating hours, environment, and traffic patterns. Alerts should separate high-severity events—such as policy edits or deletions—from traffic shifts caused by releases or batch jobs.

### Multi-Source Correlation

To investigate a suspicious JWT signing event, cross-check:

- KMS/HSM audits: who called **Sign**, which key version, and outcome.
- Authorization Server audits: which client requested the token, which audience/scope.
- Workload/deployment audits: service instance, image/version, deployment, and identity.
- Resource Server audits: which token **kid** was accepted and request origin.
- IAM/policy audits: who recently modified key or workload identity permissions.

If KMS logs a successful **Sign** without a matching AS issuance event, check for assertion signing or alternate usage paths. If the AS logs issuance without a KMS event, verify whether the AS uses a local key, a different HSM, or if the logging pipeline dropped events.

## 10. Protecting Audit Logs and Audit Evidence

Audit logs are security evidence; if a principal can modify or delete logs after unauthorized key use, investigative value drops sharply.

Recommended controls:

- Ship logs to an account/project/security workspace independent of key-using workloads.
- Separate log write and read permissions; workloads must lack modify/delete permissions on audit evidence.
- Use append-only or immutable/WORM storage where risk and compliance require.
- Protect integrity via signing, hash chaining, or platform integrity validation where appropriate.
- Synchronize clocks across KMS/HSM, AS, RS, and log collectors.
- Monitor log delivery, sequence gaps, collector outages, and retention expirations.
- Encrypt logs in transit and at rest; control read access because metadata can be sensitive.
- Set retention per legal, contractual, internal policy, and investigative needs.
- Audit access to the audit logs themselves: who searches, exports, alters retention, or alters policies.

Not every system must build custom hash chains; prefer platform-supported integrity/immutability features and independent checks. When exporting evidence for auditors, record retrieval time, data scope, performer, and export checksums.

## 11. Example Audit Query and Investigation Workflow

A hypothetical log-store query can detect signing operations from non-allowlisted principals:

```sql
SELECT
    timestamp,
    principal_id,
    key_id,
    key_version,
    operation,
    result,
    source_ip,
    correlation_id
FROM key_audit_events
WHERE operation = 'SIGN'
  AND environment = 'production'
  AND principal_id NOT IN (
      'authorization-server-prod',
      'token-exchange-service-prod'
  )
ORDER BY timestamp DESC;
```

Table and column names are illustrative only. In production, allowlists must come from managed policies/inventories rather than scattered hardcoded queries.

An investigation workflow:

1. Identify event ID, key ID/version, principal, and timestamp.
2. Check the policy active at the event's timestamp, not solely current policy.
3. Cross-check deployment/workload identity and request/correlation ID.
4. Inspect corresponding AS issuance events and Resource Server usage events.
5. Identify potentially affected tokens, data, or services without collecting raw secrets.
6. If private key compromise is suspected, restrict signing permissions, cut over to a new key version, update JWKS, and execute appropriate revocation/denylist/TTL workflows.
7. Preserve evidence, handling decisions, approvers, and recovery outcomes.

## 12. Responding to Unauthorized Key Access

When unauthorized key access is detected, respond according to the key's purpose and actual impact.

### Suspected Compromised Signing Key

- Block or revoke **Sign** permissions for the suspect principal.
- Create a new key version in KMS/HSM via emergency procedure.
- Switch AS signing to the new key and publish the new public key with a new **kid**.
- Assess JWTs/assertions signed during the suspected compromise window.
- Reject suspect tokens via denylists, token status checks, issuer/key policies, or appropriate TTLs.
- Consider removing the old public key from JWKS once blocking verification of old tokens is warranted; weigh impact on legitimate tokens before acting.
- Inspect clients, audiences, scopes, subjects, and requests issued during the incident window.
- Preserve audit evidence and record the exact containment timestamp.

Rotating a signing key alone does not revoke existing JWTs. Resource Servers can still validate old signatures as long as the old public key remains published and tokens remain unexpired. Response plans must pair key rotation with token status/revocation policies.

### Suspected Compromised Encryption Key

- Restrict decrypt and key access permissions.
- Identify data, backups, and data keys depending on that key version.
- Rotate keys or re-encrypt data per capabilities and requirements.
- Assess ciphertext/plaintext exposure, data scope, and notification obligations.
- Keep the old key in decrypt-only status if required for data recovery and permitted by policy; never continue new encryption with a suspected compromised key.
- Verify backup/restore flows and downstream applications have transitioned.

Never destroy an old encryption key before confirming required data and backups have been re-encrypted or have valid recovery plans. For severely compromised keys, decisions to retain or disable must follow incident policy and risk owners.

## 13. Key Access Audit Test Examples

| Test Case | Action | Expected Result |
|---|---|---|
| Authorized sign | Prod AS signs with active key version | KMS allows and audit logs principal/key/version/result |
| Unauthorized sign | Non-permitted workload calls sign | Denied and logged as audit failure |
| Public key read | RS fetches JWKS/public key | Public key readable per policy; zero private key exposure |
| Key policy change | Modify sign/decrypt permissions | Audit logs actor, before/after or policy version, approval/change ID |
| Key rotation | Create new version and cut over | Events for creation, publication, activation, retirement, and overlap window |
| Old key use | Principal continues signing with old key version after cutover | Denied or alerted per overlap policy |
| Disabled key | Call sign/decrypt on disabled key | Denied with matching event and alert |
| Deletion schedule | Schedule production key deletion | Requires approval, audit, and alert |
| Break-glass access | Emergency admin uses key | Linked ticket, time bound, approval, and detailed audit |
| Audit tampering | Application principal attempts to delete/edit logs | Denied |
| Log pipeline outage | Simulated delivery interruption in test | Log-gap alert and recovery mechanism verified |
| Unexpected sign volume | Abnormal surge in signing requests | Alert triggers and correlates to client/workload |
| Cross-environment | Staging principal accesses production key | Denied and logged |
| Key compromise drill | Simulate signing key compromise | Rotation runbook, token containment, and evidence execute properly |

A test passes not merely when logs appear, but when logs are verified complete, accurate, correlatable, and secret-free. For denied operations, confirm zero signing/decryption side effects occurred and audit events capture the exact principal and denial reason.

## 14. Operational Checklist

- Each key has a clear owner, purpose, environment, algorithm, version, and cryptoperiod.
- Private keys reside in KMS/HSM or an appropriate secure boundary; applications do not need raw key exports.
- Permissions for sign, decrypt, manage, rotate, and delete are separated.
- Audits record both control-plane and data-plane events, successes and failures.
- Events include principal, key ID/version, operation, result, timestamp, and correlation ID.
- Private/symmetric keys, raw tokens, refresh tokens, and sensitive plaintexts are never logged.
- KMS/HSM audits ship to independent storage with integrity controls.
- Alerts cover unknown principals, sign/decrypt spikes, policy edits, disabling, and deletions.
- Token issuance audits link to key signing events via **kid**/correlation ID.
- Rotations include overlap windows, JWKS propagation, and retirement plans.
- Compromise playbooks exist for both signing and encryption keys.
- Tests cover unauthorized access, multi-instance behavior, log pipeline outages, and audit tampering.
- Audit log retention and access controls satisfy investigative/compliance needs.

## Reference Standards

- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle management, protection, and cryptoperiods.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): Audit and Accountability, Access Control, and System and Communications Protection control families.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): collecting, protecting, analyzing, and retaining logs.
- [FIPS 140-3 — Security Requirements for Cryptographic Modules](https://csrc.nist.gov/pubs/fips/140-3/final): security requirements for cryptographic modules.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): representing and distributing public keys/JWKS.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signature structure used in JWT/JWS.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and verification.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): recommendations for protecting tokens and OAuth ecosystems.

**Key Takeaway:** Key access audits must link principals, key versions, operations, and outcomes without exposing key material. Combining KMS/HSM, token issuance, and Resource Server audits detects key misuse, supports investigations into forged tokens, and proves rotation/revocation processes operate properly.
