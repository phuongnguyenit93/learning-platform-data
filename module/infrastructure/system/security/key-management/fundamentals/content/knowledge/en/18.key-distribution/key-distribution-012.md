# Auditing Key Distribution: Audit Trails from Authorization to Recipient Confirmation

> **Chapter:** Key distribution  
> **Lesson:** Auditing distribution  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understand the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connect symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key-protection systems.

## 1. Opening Scenario: Does “KMS Call Succeeded” Mean the Key Reached Its Destination?

An e-commerce system uses a **Key Distribution Service** to issue keying material to services. The `Billing Service` needs a DEK to encrypt invoices; the `Payment Service` needs permission to sign using a private key in an HSM; and a partner needs to receive a **wrapped secret key** to authenticate messages.

One day, the operations team receives a request:

> “Prove that key `billing-dek-v7` was issued to the right workload, the right tenant, at the right time, through an authorized mechanism, and that no one else received that key.”

The dashboard shows only:

```text
2026-11-28 09:03:10 KMS GenerateDataKey SUCCESS
```

This information is **not enough**. It does not answer:

- Which human or workload actually made the request?
- Were permissions checked against the tenant, environment, and key purpose?
- KMS generated the DEK, but **which recipient** was issued the plaintext DEK?
- Did another proxy/backend call KMS on behalf of the workload?
- To whom was the wrapped DEK sent, and in which object was it placed?
- Did the caller receive the response, or did a timeout occur before receipt?
- Did retries create additional DEKs or deliver the key multiple times?
- Which key version is currently in use after rotation?
- Is there evidence that the recipient **acknowledged/activated** it?
- Do the logs have sufficient integrity and retention to support an investigation?
- Were any **raw DEK, private key, password, or wrapped key blob** logged?

**Auditing key distribution** is the design and operation of a **verifiable chain of events** covering requesting, approving, packaging, delivering, receiving, activating, changing permissions, and revoking key usage rights.

Key point:

> **An audit record is evidence of what the system observed and recorded; auditing does not make a distribution process secure on its own, nor does it by itself prove that the recipient actually received or used the key.**

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **audit**, **application logging**, **tracing**, **security monitoring**, and **cryptographic proof**.
2. Identify the full set of event milestones in key distribution, including **deny, timeout, retry, and acknowledgement receipt**.
3. Design an audit schema with **actor, recipient, immutable key ID/version, operation, tenant, result, correlation, and policy version**.
4. Know to **never include key material** or related secrets in audit records.
5. Correlate application audit records with KMS/HSM, IAM, PKI, secret manager, workload identity, SIEM, and key inventory.
6. Distinguish between distribution models for **key bytes/wrapped keys**, **key handles/grants**, **public keys/certificates**, and **protocol-derived shared secrets**.
7. Understand replay, idempotency, partial failure, event ordering, and **delivery acknowledgement** in distributed environments.
8. Design integrity protection, retention, read/write access controls, and investigation workflows for audit evidence.
9. Read a **Java 17 structured security audit event** example that contains no secrets.
10. Build negative tests, runbooks, and control metrics for key distribution in production.

---

## 2. First: What Activities Count as “Key Distribution”?

In key management, **distribution** may mean **transporting key material**, or **granting permission to use a key already inside a KMS/HSM**, or **publishing a public key**. These must not be collapsed into a single `KEY_SENT` action.

### 2.1. Four Distribution Forms

| Form | What is actually transferred? | Example | What must the audit record? |
|---|---|---|---|
| **Protocol-protected plaintext key transfer** | The recipient obtains raw symmetric/secret material after transport decryption. | KMS `GenerateDataKey` returns a plaintext DEK to the application. | Caller, key origin, scope, endpoint/API, outcome, timestamp, approved permissions; **never log the raw key**. |
| **Wrapped/encrypted key transfer** | Key material in protected form; the recipient needs an unwrap mechanism. | Wrapped DEK in an envelope object; BYOK/HSM key transport. | Key reference, wrapping algorithm, recipient key/identity, context, delivery, and policy. |
| **Issuing a handle/grant for a non-exportable key** | Permission to invoke operations on a key object, without transferring the raw private key. | HSM `Sign`, KMS `Decrypt` grant, tokenized key reference. | Principal granted access, operations, key ID/version, grant TTL, approval, revocation. |
| **Public key/certificate distribution** | Public material and trust binding. | JWKS, X.509 certificate, SSH public key. | Issuer/subject, public fingerprint, version, trust chain, publication/activation/revocation. |

Secrecy levels and required evidence differ substantially. For instance, a public key can be published broadly, yet the integrity of **identity → trusted public key** must still be protected.

### 2.2. Distribution Differs from Generation and Usage

```text
Generate:    key material is created.
Distribute:  key material/usage capability is issued to the target entity.
Activate:    the recipient begins using the new key/capability.
Use:         actual Encrypt/Decrypt/Sign/MAC operations.
Rotate:      transition to a new key/key version.
Revoke:      stop allowing usage, revoke grants/tokens.
Destroy:     destroy material per policy and dependency gates.
```

A key may be **generated without ever being distributed**. A grant may be **created without the recipient ever calling the API**. A private signing key may **never leave an HSM**, yet `Sign` capability is still distributed.

Therefore, a `KEY_GENERATED` audit event must not substitute for a `KEY_DISTRIBUTED` audit event, and `GRANT_CREATED` must not be claimed as `KEY_USED`.

### 2.3. One Key May Be Distributed to Multiple Recipients

Example:

```text
KEK in KMS
    |
    +--> Grant to workload A
    +--> Grant to workload B
    +--> Temporary permission for recovery operator
```

The true blast radius is the **set of principals capable of using or receiving the key**, not just the count of raw key copies.

A useful audit log must support queries such as:

> “Between T0 and T1, which principals were ever granted `Decrypt` permission for KEK K, through which process, and which grants have been revoked?”

---

## 3. Audit, Logs, Traces, and Cryptographic Proof: Not Synonymous

### 3.1. Layers of Evidence

| Component | Purpose | What it does not prove by itself |
|---|---|---|
| **Application log** | Observe errors and application flow. | Does not guarantee integrity, completeness, or security review suitability. |
| **Structured security audit event** | Record sensitive actions with a stable schema, actor/resource/outcome. | Does not prove an event was never forged or altered if the sink is unprotected. |
| **Distributed trace** | Correlate a request across services. | Traces may be sampled out; a trace ID is not cryptographic signature evidence. |
| **KMS/HSM audit log** | Provider-observed key creation, usage, and policy changes. | Does not always know business-level authorization for an object or tenant. |
| **Recipient acknowledgement** | Recipient confirms receiving a package or activating a key. | An ack may only prove receipt of an HTTP response, not secrecy preservation or proper usage. |
| **Signed receipt/attestation** | A form of cryptographically protected evidence within a defined scope. | Does not inherently guarantee identity or key custody if the verification chain is untrusted. |
| **SIEM alert** | Detect anomalous patterns for incident response. | An alert is not complete evidence of every distribution event. |

### 3.2. Do Not Use Trace Sampling for Mandatory Auditing

A tracing system might sample 1% of requests to reduce cost. If key distribution events only exist in traces, **99% of operations may leave no required evidence**.

Correct design:

```text
Security audit path:  has coverage and retention per policy.
Observability trace:  supports diagnostics, may be sampled.
```

Both streams can link via `traceId` and `correlationId`, but they do not replace each other.

### 3.3. Success at Layer A Does Not Mean Success at Layer B

```text
IAM authorization      = ALLOW
KMS GenerateDataKey     = SUCCESS
Network response        = TIMEOUT
Recipient app loaded DEK= UNKNOWN
Object encryption       = NOT_CONFIRMED
```

Each event has its **own outcome**. Do not emit a single `"KEY_DISTRIBUTED=SUCCESS"` line just because the calling service saw KMS succeed.

### 3.4. Scope of Non-Repudiation

Some events are digitally signed or carry a signed receipt to increase accountability. However, **non-repudiation** does not come from simply signing a JSON payload.

You must consider: identity proofing, signer authority, private key protection, clock/time trustworthiness, chain of custody, approval workflow, log mutability protections, and legal/business rules.

**Signed audit records** help verify integrity and origin within an appropriate scope, but do not automatically guarantee a user cannot repudiate an action.

---

## 4. Auditable Distribution State Model

### 4.1. Separating Business Milestones

```mermaid
flowchart TD
    A["REQUESTED"] --> B{"AUTHORIZATION"}
    B -->|"DENY"| Deny["POLICY_DENIED / END"]
    B -->|"ALLOW"| C["APPROVED"]
    C --> D["KEY_PREPARED / GRANT_CREATED"]
    D --> E["PACKAGE_ISSUED / ACCESS_GRANTED"]
    E --> F{"DELIVERY"}
    F -->|"Transient error"| Retry["DELIVERY_PENDING / RETRY"]
    Retry --> F
    F -->|"Transport accepted"| G["TRANSPORT_DELIVERED"]
    G --> H{"RECIPIENT RECEIPT"}
    H -->|"Signed/verified ack"| I["RECEIVED"]
    H -->|"No ack"| Unknown["DELIVERY_UNKNOWN"]
    I --> J["ACTIVATED"]
    J --> K["REVOKED / EXPIRED / ROTATED"]
```

This is a **reference model**. Not every provider exposes APIs for `RECEIVED` or `ACTIVATED`; when evidence is missing, record `UNKNOWN` rather than inferring success.

### 4.2. State Names Should State Exactly What Has Been Proven

- `REQUESTED`: a request arrived, not necessarily valid.
- `POLICY_DENIED`: policy engine rejected it; record a reason code, never a secret.
- `APPROVED`: approval succeeded under a specific rule/policy version.
- `PREPARED`: key/wrapped material/grant was created at the source.
- `ISSUED`: payload/handle/grant was emitted from the source service.
- `TRANSPORT_DELIVERED`: the transport layer confirmed delivery to the extent defined by the protocol.
- `RECEIVED`: the recipient provided a trustworthy acknowledgement at the defined layer.
- `ACTIVATED`: the recipient or trusted manager confirmed the key version is actively in use.
- `EXPIRED/REVOKED`: entitlement or key state changed.
- `FAILED`: the operation ended unsuccessfully within its scope.
- `UNKNOWN`: insufficient evidence to classify.

### 4.3. Do Not Create Objectless “SUCCESS” States

A good event:

```text
operation=WRAPPED_KEY_DELIVERY
stage=RECIPIENT_ACK
outcome=SUCCEEDED
recipient=spiffe://example.org/ns/payments/sa/settlement
keyId=dek-opaque-017
keyVersion=v3
```

An ambiguous event:

```text
message="key transfer successful"
```

is insufficient because it lacks the key, recipient, scope, and stage.

### 4.4. Capability-Only Issuance Without Sending Key Bytes

Example with an HSM private signing key:

```text
GRANT_REQUESTED
GRANT_AUTHORIZED
GRANT_CREATED
GRANT_EFFECTIVE
FIRST_SIGN_OBSERVED (if available)
GRANT_REVOKED
```

Do not record `PRIVATE_KEY_SENT`, because no private key leaves the HSM under the non-exportable model.

### 4.5. Not Every System Is Required to Have Delivery Acknowledgements

In some KMS APIs, the service can only record:

```text
KMS GenerateDataKey succeeded and response was returned at endpoint
```

The application does not always know whether a downstream recipient used the DEK. A separate application-layer ack/activation mechanism can be added if needed.

**Missing an event does not necessarily mean distribution did not occur**; coverage, event loss, timeouts, and callback retries must be investigated.

---

## 5. Threat Model for Key Distribution Auditing

### 5.1. Primary Threats

| Risk | Example | Control |
|---|---|---|
| **Distribution to wrong recipient** | Tenant A DEK sent to service B. | Authenticated recipient identity, tenant/purpose binding, IAM deny, and audit. |
| **Raw key exposure via audit** | Logging serialized KMS response containing plaintext DEK. | Event schema allowlist, redaction, forbid secret bytes. |
| **Event loss** | App crashes after KMS call before audit commit. | Reliable outbox/reconciliation, cross-check provider logs. |
| **Forged events** | Attacker submits `DELIVERED=true` without proof. | Authenticated producer, verified receipt, write protections. |
| **Log tampering/deletion** | Admin alters distribution history. | Append-only/retention, integrity protection, separation of duties. |
| **Request replay** | Delivering the same wrapped key multiple times or creating extra keys on retry. | Idempotency key, bounded retries, per-attempt audit. |
| **Failure to revoke recipient** | Grant stays active after offboarding. | Grant expiry/revoke events, reconciliation. |
| **Wrong key version used** | Consumer uses KEK v2 after cutover to v3. | Immutable key ID/version and activation evidence. |
| **Clock skew** | Multiple regions log skewed timestamps. | UTC, monotonic/local sequence, receivedAt, correlation. |
| **Tenant/PII leakage via context** | Encryption context contains personal email/national ID. | Opaque IDs, minimization, RBAC/audit retention. |
| **Compromised logger** | Workload reports fake success. | Multiple evidence sources, signer/sink trust, external verification. |
| **Secret extraction via sink** | Audit platform allows reading secrets from request dumps. | Never-log-secret design, schema constraints, scanners. |

### 5.2. Auditing Does Not Replace Authorization

Recording:

```text
UNAUTHORIZED_KEY_DISTRIBUTION
```

after sending a raw key cannot recall the copy that fell into an attacker's hands.

Prioritize **preventive blocking** at policy/IAM, and add auditing to detect bypasses, investigate, and prove controls.

### 5.3. Do Not Turn Auditing Into a Second Secret Store

A dangerous design:

```json
{
  "event": "key-delivered",
  "keyMaterialBase64": "...",
  "recipient": "..."
}
```

If the SIEM, log archive, or support portal is compromised, the attacker obtains the secret without breaking KMS. **Audit data should contain key references, outcomes, and minimal metadata—not raw keys, private keys, or full wrapped material when unnecessary.**

---

## 6. Audit Schema: Minimum Fields and Semantics

### 6.1. Structured Events

An audit record can consist of the following groups:

| Group | Example fields | Purpose |
|---|---|---|
| **Event identity** | `eventId`, `eventType`, `schemaVersion`, `eventTimeUtc` | Unique identification and version-aware parsing. |
| **Request identity** | `correlationId`, `operationId`, `attemptNumber`, `traceId` | Link steps of a single transaction. |
| **Actor** | `initiatorPrincipal`, `serviceIdentity`, `delegatedActor` | Who initiated and whether acting on someone's behalf. |
| **Recipient** | `recipientPrincipal`, `recipientTenant`, `recipientEnvironment` | Who is intended to receive the key/capability. |
| **Key identity** | `immutableKeyId`, `keyVersion`, `keyPurpose`, `keyOrigin` | Trace exact material and version. |
| **Distribution method** | `channel`, `deliveryMode`, `wrappingAlgorithm`, `recipientKeyRef` | Issuance mechanism and boundary. |
| **Authorization** | `policyId`, `policyVersion`, `decision`, `approvalRef`, `grantRef` | Why the request was allowed or denied. |
| **Result** | `stage`, `outcome`, `reasonCode`, `providerRequestId` | Actual result at each layer. |
| **Context** | `region`, `account`, `resourceId`, `tenantIdOpaque` | Scope and location where needed. |
| **Evidence** | `receiptRef`, `providerAuditRef`, `manifestDigestRef` | Independent verification sources. |
| **Collection** | `observedAtUtc`, `ingestedAtUtc`, `producerVersion` | Log latency and lineage. |

Some fields do not apply to every event. For example, `POLICY_DENIED` normally has no `grantRef`. Never populate fake values just to satisfy schema completeness.

### 6.2. Immutable Key ID Differs from Alias

Suppose:

```text
alias/payments-current -> key-2026-v4
```

After cutover, the alias may point to `key-2026-v5`. If historical audit logs stored only the alias, investigators **cannot be certain which key material was distributed**.

Record:

```text
logicalKeyName = payments-current
resolvedImmutableKeyId = kms-opaquekey-204
resolvedKeyVersion = v4
```

and audit alias resolution events when meaningful.

### 6.3. Do Not Conflate Actor and Recipient

Example:

```text
Actor:      api-gateway-service
OnBehalfOf: tenant-42 billing-job
Recipient:  billing-worker instance 17
KeyOwner:   tenant-42
Approver:   key-custodian role
```

One service may call KMS on behalf of another, while the key is delivered to a third workload. Separate these fields whenever the threat model requires it.

**Never take `actor` or `tenantId` directly from an unauthenticated request body.** Bind identity from mTLS, workload identity, verified tokens, or provider audit records.

### 6.4. UTC and Ingestion Timestamps

Store at minimum:

```text
eventTimeUtc
observedAtUtc or ingestedAtUtc
correlationId
```

In distributed systems, node clocks can drift. Absolute ordering cannot be reconstructed from timestamps alone if resolution or synchronization is insufficient.

When causal ordering is required, use request/operation IDs, per-operation event sequences, parent event links, or transaction log positions.

### 6.5. Outcome Needs at Least Three States

```text
SUCCEEDED
FAILED
UNKNOWN
```

`UNKNOWN` is critical when:

- KMS processed the call, but the network timed out.
- The wrapped key was sent, but the recipient has not acknowledged.
- The audit pipeline cannot be queried.
- The system does not yet know whether a grant has propagated to replicas.

**Do not automatically treat `UNKNOWN` as `SUCCEEDED`**; likewise, do not assume it definitely `FAILED`.

---

## 7. Data That Must Never Be Logged in Audit Records

### 7.1. Prohibited Items

Never include in logs:

- Raw DEKs, KEKs, symmetric HMAC keys.
- Private signing keys, private SSH/TLS keys.
- DRBG seeds, secret key-derivation inputs, recovery seeds.
- Passphrases, PINs, OTPs, API tokens, or bearer tokens.
- Plaintext customer data or entire sensitive objects.
- KMS `GenerateDataKey` responses containing plaintext keys.
- HSM session tokens, import credentials, or wrapping secrets that could yield a key.
- Full decrypted key packages, unprotected PKCS#8/PKCS#12 secrets.
- Information from exceptions or HTTP traces that may contain secrets, including query strings.

### 7.2. Should Wrapped DEKs Be Logged?

**Usually there is no need to log the full wrapped DEK.** Even though wrapped material is not plaintext, logging it:

- Creates an extra copy in an audit system with broader read access.
- Expands the data exposed if the KEK is later compromised.
- May expose provider-sensitive formats or identifiers.
- Turns logs into a duplicate of the key inventory/backup store when full blobs are logged.

Instead, log:

```text
wrappedDekReference = object/envelope-id
envelopeVersion = 2
kmsKeyId = immutable-key-id
kmsRequestId = provider-request-id
```

If payload verification is needed, store a **properly designed digest/reference** for integrity evidence rather than turning logs into key storage.

### 7.3. Should You Log SHA-256 of a Raw Key?

Not safe by default. Hashes of low-entropy secrets can assist offline guessing/validation attacks. Even for strong keys, raw secret fingerprints increase linkability across copies and may violate key custody policies.

Prefer **provider-assigned key IDs/versions**, **HSM handles**, **receipt IDs**, or **metadata digests of public/non-key packages**.

If an organization requires a key check value (KCV), use only a standardized mechanism with appropriate constraints; never invent a raw-secret hash as an audit ID.

### 7.4. Encryption Context Is Not a Place for PII

Many KMS providers write encryption context directly into audit logs. Avoid:

```json
{"customerEmail": "alice@example.org", "nationalId": "..."}
```

When possible, use opaque IDs:

```json
{"tenantRef": "tenant-42", "purpose": "OBJECT_DEK"}
```

Still evaluate whether opaque IDs themselves are treated as sensitive metadata under policy.

### 7.5. Redaction Takes More Than Regex

A regex stripping `BEGIN PRIVATE KEY` **fails to catch binary keys, base64 blobs, JWTs, or serialized exceptions**.

Stronger approach:

1. **Allowlist event schema** accepting only predefined metadata fields.
2. Separate audit objects from secret-bearing KMS responses.
3. Never call `toString()` on objects holding secrets.
4. Never log full HTTP bodies on key APIs.
5. Scan and test continuously for secret leakage.
6. Restrict read permissions and retention on the audit sink.

---

## 8. Audit Chain for Issuing a DEK via KMS

### 8.1. Distributing a Plaintext DEK to an Application

```mermaid
sequenceDiagram
    participant Client as Billing app
    participant Gateway as Key Distribution Service
    participant Policy as Authorization
    participant KMS as KMS/HSM
    participant Audit as Audit pipeline
    Client->>Gateway: Request DEK for object O, tenant T
    Gateway->>Policy: Evaluate principal + tenant + purpose
    Policy-->>Gateway: ALLOW (policy v7)
    Gateway-->>Audit: REQUEST_AUTHORIZED
    Gateway->>KMS: GenerateDataKey(KEK, approved context)
    KMS-->>Audit: KMS_GENERATE_DATA_KEY event
    KMS-->>Gateway: Plaintext DEK + wrapped DEK
    Gateway-->>Audit: KEY_PREPARED
    Gateway-->>Client: Protected API response under TLS/mTLS
    Client-->>Gateway: Application receipt (if supported)
    Gateway-->>Audit: RECIPIENT_ACK or DELIVERY_UNKNOWN
```

**Note**: This diagram simplifies the KMS audit path. In practice, providers emit audit logs asynchronously; observed event arrival order may differ. Do not assume the gateway receives the KMS provider audit event within the same transaction.

### 8.2. Do Not Claim KMS Guarantees the Recipient Received the Bytes

Cases:

| Gateway | KMS | Network/App | Outcome to record |
|---|---|---|---|
| AUTHZ deny | Not called | No payload | `POLICY_DENIED`. |
| AUTHZ allow | Generate failed | No DEK | `PREPARATION_FAILED`. |
| AUTHZ allow | Generate succeeded | Response timeout | `KEY_PREPARED`, `DELIVERY_UNKNOWN`. |
| AUTHZ allow | Generate succeeded | Valid recipient ack | `DELIVERY_CONFIRMED` per ack semantics. |
| AUTHZ allow | Generate succeeded | Recipient reports applying new key version | `ACTIVATED` with explicit evidence source. |

### 8.3. One Operation ID Throughout

Example:

```text
operationId   = kd-54f2...
requestId     = req-34bc...
kmsRequestId  = kms-opaque-7d...
recipientAckId= ack-05dd...
keyVersion    = dek-material-v8
```

`operationId` represents the overall issuance workflow; `requestId` represents a single attempt; `kmsRequestId` enables provider reconciliation. Do not merge them, because retries can create multiple request IDs for one operation.

### 8.4. Auditing Plaintext DEK Issuance Differs from Metadata-Only Keys

An audit record must **never** contain:

```text
GenerateDataKeyResponse.plaintext
```

Log only:

```text
kmsApi = GenerateDataKey
wrappingKeyRef = kms-immutable-key-id
recipientPrincipal = billing-workload-id
outcome = SUCCEEDED
```

Note that some KMS APIs return both plaintext and wrapped material; **having KMS manage the KEK does not mean the DEK never resided in application RAM**.

### 8.5. Auditing Key Usage Is a Separate Chain

Issuing a DEK does not prove the invoice was encrypted. The recipient might fail during AES-GCM encryption or hit a storage error.

Downstream correlation may track:

```text
DEK_RECEIVED
DATA_ENCRYPTION_COMPLETED
ENVELOPE_STORED
OBJECT_STORAGE_COMMIT_CONFIRMED
```

These events serve the **end-to-end business trace**, but must not be conflated with the distribution stage.

---

## 9. Auditing Wrapped-DEK or Encrypted Key Package Distribution

### 9.1. Wrapped Key Flow

```text
Sender / key manager
  ├─ authorize recipient and purpose
  ├─ identify recipient key or KEK
  ├─ wrap DEK under approved mechanism
  ├─ bind context (tenant/object/key version)
  ├─ deliver wrapped package
  └─ record receipt/ack if available

Recipient
  ├─ verify sender / protocol / package scope
  ├─ unwrap under authorized key
  ├─ validate metadata/version
  └─ optionally acknowledge activation
```

### 9.2. Recommended Event Schema

| Milestone | Event | Evidence |
|---|---|---|
| Recipient verified | `RECIPIENT_AUTHORIZED` | Principal, tenant, policy version. |
| Key package created | `KEY_PACKAGE_WRAPPED` | Wrapping key ID, algorithm, context reference. |
| Package issued | `KEY_PACKAGE_ISSUED` | Package ID, transport channel, destination. |
| Transport accepted | `TRANSPORT_DELIVERED` | Message/request ID, channel delivery status. |
| Recipient received | `RECIPIENT_RECEIPT_VERIFIED` | Verified signed ack/token/session proof if present. |
| Recipient unwrapped/activated | `KEY_ACTIVATED` | Attestation/application audit per protocol. |
| Failure occurred | `KEY_PACKAGE_REJECTED` | Secret-free reason code. |

### 9.3. Recipient Identity Must Be Authenticated

A ciphertext properly wrapped under a recipient's public key **does not by itself prove that public key actually belongs to the recipient**.

Verify the certificate, trust chain, registered fingerprint, key usage, and identity mapping per policy.

Audit logs should record `recipientTrustedKeyRef`, never an unverified fingerprint or key ID supplied solely by the client.

### 9.4. An Ack Differs from Key Usability

An HTTP `200 OK` from a message broker may mean only that **the broker queued the message**, not that the recipient processed it.

Even an ack from the recipient may only prove receipt of the package, not successful unwrap or activation. If compliance requires “key distributed and activated,” there must be an explicit **recipient-side event** with clear semantics.

### 9.5. HMAC/MAC Receipts Are Not Default Non-Repudiation

If two parties share an HMAC secret, either party can compute the same MAC. An HMAC receipt proves a message came from **someone holding the shared secret**, but **cannot conclusively distinguish which party created it**.

When strong attribution is required, design identities and signed receipts under an appropriate trust framework.

---

## 10. Auditing Capability Distribution for Non-Exportable Keys

### 10.1. No Raw Private Key Moves

For an HSM signing key:

```text
keyId = hsm-signing-key-v4
privateKeyExportable = false
```

The application receives permission to invoke `Sign`, not the raw private key.

Correct audit trail:

```text
GRANT_REQUESTED
GRANT_APPROVED
GRANT_CREATED
GRANT_EFFECTIVE
SIGN_OPERATION_OBSERVED (if available)
GRANT_REVOKED
```

Do not record `PRIVATE_KEY_TRANSFERRED`.

### 10.2. Fields to Store

```text
principalGranted
delegator/approver
immutableKeyId/version
allowedOperations = [SIGN]
resourceScope
tenant/environment
grantId
startTime/endTime or TTL
conditions / policyVersion
authorization outcome
reasonCode
```

### 10.3. Grant Existence Differs from Grant Usage

A grant may be created without the workload ever calling KMS. If the audit shows only `GRANT_CREATED`, conclude:

> The workload was **granted permission**, not necessarily that it produced a signature.

When actual usage evidence is needed, cross-check KMS/HSM data-plane `Sign` events. If the service uses caching or aggregation, understand the granularity the provider actually logs.

### 10.4. Short-Lived Grants and Break-Glass

An emergency capability may be opened briefly:

```text
GRANT_CREATED reason=INCIDENT_RECOVERY
grantExpiry=...
GRANT_USED (if it occurs)
GRANT_REVOKED
POST_INCIDENT_REVIEW_COMPLETED
```

There must be an owner, approval, expiry, and handling for revocation failure. Never turn `break-glass` into an account holding permanent `Decrypt *` permissions.

---

## 11. Auditing Distribution of Public Keys, Certificates, and Trust Anchors

### 11.1. Public Material Is Not Necessarily Secret

When publishing a JWKS or certificate:

- Public keys may be fetched publicly.
- The primary risks are **key substitution**, stale keys, or wrong issuer mapping.
- You must prove which public key/version was published, who approved it, when it became active, and when it was revoked.

### 11.2. Recommended Events

```text
PUBLIC_KEY_REGISTERED
CERTIFICATE_ISSUED
TRUST_BINDING_APPROVED
JWKS_PUBLISHED
PUBLIC_KEY_ACTIVATED
OLD_KEY_VERIFY_ONLY
CERTIFICATE_REVOKED
TRUST_ENTRY_REMOVED
```

### 11.3. `kid` Is a Selector, Not an Authority

A JWT header containing:

```json
{"kid":"payment-signing-v3","alg":"RS256"}
```

does not prove the key is legitimate. The verifier must resolve the public key from a **configured trust registry/issuer**, enforce allowed algorithms, and validate identity bindings.

Auditing JWKS publication/rotation should capture issuer, immutable public key reference/fingerprint, effective time, prior version, and approval.

### 11.4. Certificate Distribution Differs from Private Key Distribution

Do not log:

```text
Certificate published -> private signing key distributed
```

A certificate normally carries only the **public key**. The private key may remain non-exportable inside an HSM. This distinction is critical when interpreting audit logs.

### 11.5. Do Not Blindly Delete Old Public Keys

Old public keys may be needed to verify historical signatures during retention periods. Status auditing should distinguish:

```text
SIGN_NEW disabled
VERIFY_HISTORICAL allowed under policy
```

Trust revocation due to key compromise requires evaluating signatures and evidence from the potentially affected window.

---

## 12. Auditing Key Establishment Over TLS/ECDHE

### 12.1. Does TLS Directly “Distribute Session Keys”?

In modern authenticated ECDHE/TLS, peers exchange public ephemeral parameters and **derive traffic secrets locally** following the protocol's key schedule.

No plaintext traffic key is transmitted directly between peers. Do not design audit events like:

```text
TLS_SESSION_KEY_DELIVERED bytes=...
```

### 12.2. What Should Be Audited?

```text
handshake protocol version
authenticated peer identity/certificate reference
approved cipher suite / group
session established/failed
key establishment policy version
result/time/correlation
```

**Never log TLS traffic secrets, master secrets, exporter secrets, or key log files** in production audit logs. Debugging key-logging features expose all encrypted traffic and must be blocked by policy.

### 12.3. Handshake Audits Do Not Prove Application Data Authorization

TLS protects the transport channel with guarantees depending on configuration and authentication. However, a **successful handshake** does not mean the caller is authorized to fetch another tenant's KEK or DEK.

Enforce authorization at the application/KMS layer above TLS.

### 12.4. Custom Key-Agreement Protocols

A custom key-agreement protocol may need to audit:

- Authenticated peer identities.
- Approved protocol and parameter sets.
- Key-agreement session ID and non-secret transcript reference.
- Key confirmation outcome.
- Key activation and expiration.
- Replay rejections.

Never log shared secrets. For complex workflows, prefer vetted standard protocols rather than inventing custom key distribution.

---

## 13. Preventing Replay, Retries, and Duplicate Key Issuance

### 13.1. Retry Does Not Mean Duplicate Distribution

A request:

```text
operationId = dist-123
attempt 1 -> timeout
attempt 2 -> success
```

could mean two different things:

1. Attempt 1 never executed in KMS; attempt 2 generated/issued a new key.
2. Attempt 1 **already created a key**, only the response was lost; attempt 2 may have created a second key.

If the audit logs a single `SUCCESS` without attempt tracking, investigators cannot spot orphaned keys or double issuance.

### 13.2. Idempotency Keys

A protocol can use:

```text
operationId / idempotencyToken
recipient
purpose
immutable target key ID or intended scope
policy revision
```

When the provider supports idempotency tokens, follow its contract strictly. When not supported, perform **reconciliation** via provider request IDs and the key registry rather than assuming retries are idempotent.

### 13.3. Per-Operation Key Distribution Ledger

Example:

| Operation | Attempt | Provider result | Recipient ack | Investigation finding |
|---|---:|---|---|---|
| `dist-201` | 1 | Success | Ack | Verified within ack semantics. |
| `dist-202` | 1 | Success | Timeout | Unknown whether recipient received it. |
| `dist-202` | 2 | Success | Ack | Check whether two DEKs/packages exist. |
| `dist-203` | 1 | Denied | N/A | No key issued. |

A single `dist-202 SUCCESS` row hides the unknown outcome of attempt 1.

### 13.4. Preventing Package Replay

When delivering wrapped keys via message queue or API:

- Include `packageId`, `keyVersion`, `recipientIdentity`, `issuedAt`, and appropriate expiry or freshness controls.
- Verify package-to-recipient binding with an integrity mechanism.
- Check key state to block activating revoked packages or versions.
- Use consumer deduplication/idempotency.
- Do not rely on timestamps alone against replay if attackers can alter timestamps or clocks drift.

### 13.5. Event Ordering in Distributed Systems

Logs may arrive at the SIEM out of order:

```text
KEY_ACTIVATED arrives before DELIVERY_ACK due to network delay.
```

Do not accuse a service of forgery based solely on `eventTime`. Use `operationId`, `attempt`, `sequence`, producer identity, and causal links; flag anomalies for investigation when a valid sequence cannot be reconstructed.

---

## 14. Reliable Auditing: Log Before or After Distribution?

### 14.1. Two Classic Pitfalls

**Logging success beforehand, then the operation fails:**

```text
Audit: "DELIVERED"
Network: send failed
```

The log is false if the pre-logged stage says `DELIVERED`; log `DELIVERY_ATTEMPTED` instead.

**Operation succeeds, then process crashes before logging:**

```text
KMS GenerateDataKey SUCCESS
Process crashes before application audit
```

The provider may have its own event, but the application audit trail is missing.

### 14.2. Per-Stage Events Instead of One Monolithic Event

Better design:

```text
REQUEST_ACCEPTED
POLICY_EVALUATED
KEY_PREPARATION_REQUESTED
KEY_PREPARATION_CONFIRMED
DELIVERY_ATTEMPTED
DELIVERY_ACKNOWLEDGED / DELIVERY_UNKNOWN
RECIPIENT_ACTIVATED (if evidenced)
```

Emit each stage only after corresponding evidence arrives. Confirmation from one layer does not substitute for another layer.

### 14.3. Transactional Outbox for Database State

When an application updates local state and emits an audit event, both can be committed in one database transaction:

```mermaid
flowchart LR
    App["Distribution service"] --> Tx["DB transaction"]
    Tx --> State["State=APPROVED/ISSUED"]
    Tx --> Outbox["Audit outbox row"]
    Outbox --> Relay["Reliable event relay"]
    Relay --> Sink["Audit ingestion / SIEM"]
```

A **transactional outbox** reduces the risk of committing state while losing the audit event before broker delivery.

However:

- KMS/HSM calls are **not in the same transaction** as the application database.
- The outbox relay may redeliver events → consumers must be idempotent.
- Outbox rows still need integrity protection and access control.
- Do not claim distributed end-to-end exactly-once semantics unless proven.

### 14.4. KMS Reconciliation Resolves Partial Failures

Example:

```text
Application event REQUESTED recorded.
KMS CreateGrant succeeded.
App crashed before GRANT_CREATED event.
```

A reconciliation job should query matching KMS events or actual grant state using:

```text
operationId/requestId + keyRef + principal + time window
```

and emit **RECONCILIATION_OBSERVED** citing the evidence source. Never fabricate a historical application event as if it had been written earlier.

### 14.5. Audit Pipeline Outage: Fail Closed or Degrade?

There is no single rule for every workload:

- For **root/recovery/signing master key** distribution, policy may require durable audit acceptance before proceeding with high-risk operations.
- For high-volume DEK issuance, a protected local spool with asynchronous forwarding may prevent broad outages if policy permits.
- If mandatory regulatory/security guarantees cannot be maintained, **fail closed** on new actions with a clear error.
- When the audit sink slows down, enforce backpressure, bounded queues, retries, and alerts; never silently drop events.

The decision must weigh **availability vs accountability**, local spool durability, spool protection keys, failover, and recovery time.

### 14.6. Never Cache Raw Keys in Audit Spools

An event spool queuing events prior to SIEM delivery must **contain only approved metadata**, never raw keys or recipient packages. Encrypting the spool disk does not make logging secrets acceptable.

---

## 15. Correlating Application, IAM, KMS, and Recipient

### 15.1. Four Perspectives

```mermaid
flowchart TB
    Actor["Workload / User identity"] --> Policy["Authorization decision"]
    Policy --> App["Distribution app event"]
    App --> KMS["KMS/HSM audit operation"]
    App --> Transport["Transport/broker event"]
    Transport --> Recipient["Recipient acknowledgement"]
    KMS --> Corr["Correlation and reconciliation"]
    App --> Corr
    Recipient --> Corr
    Corr --> SIEM["SIEM / Security investigation"]
```

### 15.2. Correlation Identifiers

| Source | Required ID | Risk if missing |
|---|---|---|
| API gateway | `requestId`, authenticated principal | Cannot identify true requester. |
| Policy engine | `authorizationDecisionId`, policy version | Cannot prove permit/deny rationale. |
| Distribution service | `operationId`, `attemptId`, key/recipient | Cannot track stages and retries. |
| KMS/HSM | `providerRequestId`, immutable key ref | Cannot verify actual key operation. |
| Message broker/transport | Message/package ID | Unknown package or delivery channel. |
| Recipient | Receipt/activation ID | Unknown whether received/activated. |
| Inventory | Key origin/version/custody | Unknown which key was distributed. |

### 15.3. Do Not Conflate Request IDs Across Layers

A KMS request ID may be assigned **after** KMS processes the call, whereas the application's operation ID exists beforehand. Label `idType` explicitly; never overload a single `id` field for both.

### 15.4. `traceId` Is Neither a Secret Nor a Credential

Trace IDs and correlation IDs help link records, but **must never serve as bearer tokens or proof of authorization**. Never grant key access simply because a request presents a valid-looking correlation ID.

### 15.5. Clock Synchronization

Use UTC consistently, and whenever evidence requires strict ordering, account for:

- NTP/time synchronization and allowable drift bounds.
- KMS provider timestamps vs application timestamps.
- Ingest lag and pipeline delay.
- Per-operation sequence numbers or logical ordering.
- Trusted time services if required by policy or evidentiary standards.

---

## 16. Java 17: Building Secret-Free Structured Audit Events

This example demonstrates how to **construct structured audit events** with allowlisted fields and JSON escaping to prevent log injection. It **does not generate, distribute, or log key material**.

Design choices:

- Use `enum` values for event types and outcomes instead of arbitrary strings.
- Audit events contain `eventId`, `operationId`, `attempt`, `actor`, `recipient`, `immutableKeyId`, `keyVersion`, `policyVersion`, `reasonCode`.
- All identities in the example are **synthetic IDs** without PII.
- No `keyBytes`, `plaintextDek`, `privateKey`, or `kmsResponse` fields exist.
- `toJson()` escapes JSON strings and avoids `toString()` on secret-bearing objects.
- The demo prints simulated events only; production systems must ship to a protected sink with reliable delivery and reconciliation.

```java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

public final class KeyDistributionAuditDemo {

    enum EventType {
        REQUEST_RECEIVED,
        POLICY_DENIED,
        REQUEST_AUTHORIZED,
        KEY_PREPARATION_CONFIRMED,
        DELIVERY_ATTEMPTED,
        DELIVERY_UNKNOWN,
        RECIPIENT_ACK_VERIFIED,
        GRANT_CREATED,
        GRANT_REVOKED
    }

    enum Outcome {
        SUCCEEDED,
        FAILED,
        UNKNOWN
    }

    record AuditEvent(
            String schemaVersion,
            String eventId,
            String operationId,
            int attempt,
            String eventTimeUtc,
            EventType eventType,
            Outcome outcome,
            String actorPrincipal,
            String recipientPrincipal,
            String tenantReference,
            String immutableKeyId,
            String keyVersion,
            String keyPurpose,
            String policyVersion,
            String reasonCode) {

        AuditEvent {
            Objects.requireNonNull(schemaVersion);
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(operationId);
            Objects.requireNonNull(eventTimeUtc);
            Objects.requireNonNull(eventType);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(actorPrincipal);
            Objects.requireNonNull(recipientPrincipal);
            Objects.requireNonNull(tenantReference);
            Objects.requireNonNull(immutableKeyId);
            Objects.requireNonNull(keyVersion);
            Objects.requireNonNull(keyPurpose);
            Objects.requireNonNull(policyVersion);
            Objects.requireNonNull(reasonCode);

            if (attempt < 1) {
                throw new IllegalArgumentException(
                        "Attempt number must be positive");
            }
        }

        String toJson() {
            // Fixed allowlist: audit only metadata, never raw keys.
            return "{"
                    + "\"schemaVersion\":" + quote(schemaVersion) + ","
                    + "\"eventId\":" + quote(eventId) + ","
                    + "\"operationId\":" + quote(operationId) + ","
                    + "\"attempt\":" + attempt + ","
                    + "\"eventTimeUtc\":" + quote(eventTimeUtc) + ","
                    + "\"eventType\":" + quote(eventType.name()) + ","
                    + "\"outcome\":" + quote(outcome.name()) + ","
                    + "\"actorPrincipal\":" + quote(actorPrincipal) + ","
                    + "\"recipientPrincipal\":" + quote(recipientPrincipal) + ","
                    + "\"tenantReference\":" + quote(tenantReference) + ","
                    + "\"immutableKeyId\":" + quote(immutableKeyId) + ","
                    + "\"keyVersion\":" + quote(keyVersion) + ","
                    + "\"keyPurpose\":" + quote(keyPurpose) + ","
                    + "\"policyVersion\":" + quote(policyVersion) + ","
                    + "\"reasonCode\":" + quote(reasonCode)
                    + "}";
        }
    }

    private KeyDistributionAuditDemo() {}

    static AuditEvent event(
            String operationId,
            int attempt,
            EventType type,
            Outcome outcome,
            String actor,
            String recipient,
            String tenant,
            String immutableKeyId,
            String keyVersion,
            String keyPurpose,
            String policyVersion,
            String reasonCode) {

        return new AuditEvent(
                "key-distribution-audit-v1",
                UUID.randomUUID().toString(),  // event ID, not a secret
                operationId,
                attempt,
                OffsetDateTime.now(ZoneOffset.UTC).toString(),
                type, outcome,
                actor, recipient, tenant,
                immutableKeyId, keyVersion,
                keyPurpose, policyVersion, reasonCode);
    }

    static String quote(String value) {
        StringBuilder result = new StringBuilder("\"");

        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);

            switch (ch) {
                case '"' -> result.append("\\\"");
                case '\\' -> result.append("\\\\");
                case '\n' -> result.append("\\n");
                case '\r' -> result.append("\\r");
                case '\t' -> result.append("\\t");
                case '\b' -> result.append("\\b");
                case '\f' -> result.append("\\f");
                default -> {
                    if (ch < 0x20) {
                        result.append(String.format(
                                Locale.ROOT, "\\u%04x", (int) ch));
                    } else {
                        result.append(ch);
                    }
                }
            }
        }

        return result.append('"').toString();
    }

    public static void main(String[] args) {
        // Simulated request only, NO real KMS call.
        String operationId = "dist-demo-001";

        AuditEvent authorized = event(
                operationId, 1,
                EventType.REQUEST_AUTHORIZED,
                Outcome.SUCCEEDED,
                "billing-distributor",
                "billing-worker-17",
                "tenant-42",
                "kms-key-opaque-04",
                "v3", "OBJECT_DEK",
                "distribution-policy-v7",
                "POLICY_ALLOW");

        // Demo assumes a valid acknowledgement.
        // NEVER record this event before verifying a real receipt.
        AuditEvent acknowledged = event(
                operationId, 1,
                EventType.RECIPIENT_ACK_VERIFIED,
                Outcome.SUCCEEDED,
                "billing-distributor",
                "billing-worker-17",
                "tenant-42",
                "kms-key-opaque-04",
                "v3", "OBJECT_DEK",
                "distribution-policy-v7",
                "RECIPIENT_ACK_OK");

        System.out.println(authorized.toJson());
        System.out.println(acknowledged.toJson());
    }
}
```

### 16.1. Expected Output

Each line will be JSON containing fields such as:

```json
{
  "schemaVersion": "key-distribution-audit-v1",
  "eventId": "a-unique-uuid",
  "operationId": "dist-demo-001",
  "attempt": 1,
  "eventTimeUtc": "2026-11-28T00:00:00Z",
  "eventType": "REQUEST_AUTHORIZED",
  "outcome": "SUCCEEDED",
  "actorPrincipal": "billing-distributor",
  "recipientPrincipal": "billing-worker-17",
  "tenantReference": "tenant-42",
  "immutableKeyId": "kms-key-opaque-04",
  "keyVersion": "v3",
  "keyPurpose": "OBJECT_DEK",
  "policyVersion": "distribution-policy-v7",
  "reasonCode": "POLICY_ALLOW"
}
```

`eventId` and the actual timestamp vary on each run. The JSON above is a **structural example**, not observed runtime output or real KMS evidence.

### 16.2. Why Is JSON Escaping Necessary?

If `reasonCode` or an untrusted field contains newlines:

```text
DENIED
KEY_DELIVERED=SUCCESS
```

and the logger writes raw unescaped strings, line-oriented logs can suffer **log injection/forgery**.

The escaper in the example keeps JSON strings syntactically valid across standard control characters. Production services should use a **tested serializer** with schema validation and size limits rather than maintaining a hand-rolled serializer for arbitrary types.

### 16.3. Limitations of the Demo

- `AuditEvent` excludes raw keys, yet **metadata can still be sensitive**; validate inputs, use opaque IDs, and enforce read access controls.
- `System.out.println()` merely illustrates output and is **not a durable audit sink**.
- There is no actor authentication, KMS API integration, policy engine, receipt signature verification, or SIEM pipeline.
- There are no transactions/outbox, retries, deduplication, distribution state machine, or clock synchronization.
- It does not validate a receipt; `RECIPIENT_ACK_VERIFIED` in the demo is purely a **simulated event**.
- The JSON serializer enforces no field length bounds; production producers must limit lengths and allowed characters to resist log flooding/DoS.
- Event timestamps come from the host without trusted timestamp attestation.
- There is no hash chaining, batch signing, encryption at rest, or append-only storage.

### 16.4. Mapping to a Production System

```text
Authentication -> actorPrincipal
Authorization  -> policyVersion, decision, reasonCode
KMS/PKCS#11    -> immutableKeyId, keyVersion, providerRequestId
Transport      -> delivery attempt/result, channel reference
Recipient      -> signed/verified receipt or activation event
Audit sink     -> durable event ID, ingestion timestamp, integrity
Inventory      -> key lifecycle, grant/recipient linkage
```

Emit each event **after the corresponding layer provides evidence**; never populate `SUCCEEDED` before the network or KMS returns a result.

---

## 17. Schema Evolution, Versioning, and Validation Rules

### 17.1. Audit Schemas Must Be Versioned

An organization might start with:

```text
v1: eventType, keyId, actor, outcome
```

and later add:

```text
v2: recipient, keyVersion, tenant, operationId, policyVersion, receiptRef
```

If legacy SIEM pipelines and queries cannot parse v2, investigations can lose visibility. Maintain a schema registry, compatibility tests, and version-aware parsers.

### 17.2. Never Use Free-Form Log Messages as the Primary Data Source

Wrong:

```text
"Dispatched key " + key + " to " + receiver
```

- Easy to accidentally serialize raw key objects.
- No stable schema.
- Mixes actor and recipient.
- Hard to query, index, and alert on.
- Vulnerable to log injection.

Better:

```json
{
  "eventType": "KEY_PACKAGE_ISSUED",
  "keyId": "opaque-key-id",
  "recipientPrincipal": "approved-workload-id",
  "outcome": "SUCCEEDED"
}
```

### 17.3. Controlled Vocabulary

Use enums or allowlists for:

```text
eventType
deliveryMode
outcome
keyPurpose
environment
reasonCode
```

Never let one service log `OK`, another `SUCCESSFUL`, and a third `Done`, causing inaccurate SIEM counts.

### 17.4. Ensure Schema Changes Never Leak Secrets

Code reviews and tests should check every new field:

1. Is it a raw key or bearer secret?
2. Does it contain PII or customer data?
3. Might it end up inside KMS encryption contexts or provider logs?
4. Does it require long audit retention?
5. Are SOC/auditors permitted to read it?
6. Is it attacker-controlled for log injection/DoS?
7. Does it have a canonical identity, version, and format?

---

## 18. Integrity Protection and Tamper Resistance for Audit Logs

### 18.1. Why Is Append-Only Required?

If an attacker can edit logs, they can delete `GRANT_CREATED` events or rewrite `recipient=B` to `recipient=A`.

Audit protections must include:

- Preventing workloads from modifying or deleting accepted records.
- Separating ingestion write permissions from read and retention-admin permissions.
- Immutable retention/WORM or append-only storage where required.
- Integrity verification, backups, and auditing access to the audit store itself.
- Managing clocks, schemas, and producer identities.

### 18.2. Hash Chaining

A log segment can chain entries:

```text
H0 = trusted checkpoint
H1 = Hash(H0 || canonicalEvent1)
H2 = Hash(H1 || canonicalEvent2)
...
```

If a middle record is altered, verifying the chain from a **trusted checkpoint** detects the modification.

**Limitation:** An attacker with full write access who holds no independent checkpoint/signature separation can rewrite the entire chain. Hash chaining also does not solve **completeness**: an event that was never written will simply be absent.

### 18.3. Signing/MACing Audit Batches

Audit batches can be digitally signed or MACed to improve verifiability. This requires:

- Dedicated keys for audit integrity, never reusing distributed KEKs/DEKs.
- Key custody and rotation.
- Domain separation, canonical serialization, and batch sequence numbers.
- Trusted verification keys and timestamps/checkpoints.
- Handling missing segments and duplicate events.
- Procedures for assessing impact if an audit signing key is compromised.

**HMAC** proves integrity among parties holding the shared secret, but does not provide non-repudiation between two parties who both know the HMAC key.

### 18.4. Encryption at Rest for Audit Stores

Encrypting the audit store protects metadata confidentiality, but does not inherently ensure append-only behavior or prevent event loss.

If the KMS key protecting the audit store is deleted, the organization may **lose audit evidence**. Therefore, the audit sink's own keys require inventory, retention, and DR controls.

### 18.5. WORM Does Not Prevent False Reporting at the Source

Even with immutable log storage, a compromised app may attempt to emit a fake `DELIVERED` event. To increase assurance, **cross-check application logs against KMS/HSM, transport, and recipient records**.

WORM protects records after ingestion; it does not prove a record was truthful when emitted.

---

## 19. Audit Access Control and Separation of Duties

### 19.1. Core Roles

| Role | Appropriate permissions | Should NOT have |
|---|---|---|
| **Distribution workload** | Write events within own scope via ingestion API. | Delete/modify history, read all other tenants. |
| **KMS operator** | Manage KMS/grants per approval. | Unilaterally delete audit evidence. |
| **Security operations** | Read/investigate/alert within scope. | Raw keys, modify audit results. |
| **Auditor/compliance** | Read-only reports and integrity evidence. | Decrypt/Sign outside duties. |
| **Audit platform admin** | Operate sink/retention under change control. | Undetected arbitrary log modification. |
| **Privacy owner** | Approve retention and data minimization. | Automatic access to raw keys/client plaintext. |
| **Incident responder** | Retrieve evidence under an audited workflow. | Unbounded or unreviewed break-glass access. |

### 19.2. Multi-Tenant Auditing

Tenant A must not be able to read tenant B's key distribution events simply because they share a SIEM cluster. Audit indexing, retention, and access must account for tenant boundaries, environments, and data sensitivity.

Even an event without keys exposes:

```text
key existence
tenant ID
recipient identity
operation time
service topology
```

This remains valuable metadata to an attacker.

### 19.3. Do Not Grant Key Usage Permissions Just for Auditing

To verify that a `DEK` was distributed properly, auditors **do not need and should not hold Decrypt or raw DEK export rights**. They need access to metadata, policy decisions, KMS request references, and test results.

### 19.4. Auditing Access to Audit Logs

Track:

```text
who read sensitive audit records
who exported reports
who changed retention/access policy
who disabled logging or ingestion
who attempted deletion
```

An audit log protecting cryptographic keys must itself be governed as a high-value security asset.

---

## 20. SIEM and Anomaly Alerting

### 20.1. Patterns to Detect

- Key distribution to a recipient not on the allowlist.
- `GRANT_CREATED` with `Decrypt *` or overly broad scope.
- Anomalous spike in KMS `GenerateDataKey` calls by actor, tenant, or time of day.
- Issuing the same key to both `dev` and `prod` environments outside policy.
- Repeated denied requests followed by a single success.
- Distribution attempts after a key is `DISABLED`/`REVOKED`.
- `RECIPIENT_ACK` without a matching `PACKAGE_ISSUED`.
- Repeated `DELIVERY_UNKNOWN` events left unreconciled.
- `KEY_ACTIVATED` for a retired version.
- Import/BYOK lacking an approved source or provenance.
- Key package sent cross-region/cross-account violating data residency.
- Audit ingestion disabled or ingestion delay spiking.
- KMS events missing compared to state changes or inventory.
- Emergency grants not revoked after expiry.
- Key issued to an offboarded recipient.

### 20.2. Illustrative Rule

```text
RULE: KEY_DISTRIBUTION_OUT_OF_SCOPE

When:
    eventType = KEY_PACKAGE_ISSUED
    AND recipientPrincipal NOT IN approvedRecipients(
        immutableKeyId, tenantId, environment, policyVersion
    )
Then:
    create high-priority alert
    link eventId, operationId, actor, keyRef
    open incident triage
```

This is pseudo-logic, not vendor-specific SIEM syntax. It relies on a **trusted recipient registry**, never taking the allowlist from the suspected event itself.

### 20.3. “Missing Events” Require Dedicated Controls

A KMS operation recorded in provider logs with no matching application request could be:

- Direct KMS invocation bypassing the workflow.
- Dropped application logs.
- Unexpected KMS caching or batching behavior.
- A legitimate maintenance job lacking correlation metadata.
- A compromised principal.

Do not jump immediately to assuming a breach, but investigate based on evidence.

### 20.4. An Alert Is Not a Resolved Incident

An effective detective control requires:

```text
rule
owner
severity
notification channel
triage runbook
response SLA
evidence preservation
closure criteria
```

An alert with no assigned owner delivers little value.

---

## 21. Metrics and Coverage Controls

### 21.1. Useful Metrics

| Metric | Meaning | Interpretation caveat |
|---|---|---|
| `% requests with authorization event` | Policy decision coverage. | Does not prove key delivery. |
| `% issued packages with recipient ack` | Receipt rate within supported scopes. | Acks carry varying trust strength. |
| `distribution unknown rate` | Share of operations with unknown outcome. | Never fold into success or failure. |
| `audit ingestion lag p95/p99` | Delay reaching the sink. | Inspect percentiles per producer and region. |
| `KMS-app reconciliation gap` | Discrepancy between KMS APIs and app audits. | Caching, batching, and provider behavior affect counts. |
| `% grants with owner and expiry` | Quality of capability distribution. | Short TTL alone does not imply least privilege. |
| `expired-grants-still-active` | Expired entitlements not yet revoked. | Query actual provider state. |
| `keyVersion-activation-drift` | Recipient uses a different version than expected. | Requires recipient-side evidence. |
| `secret-leakage detections in logs` | Prohibited fields or bytes found. | Scanners have false negatives; prefer allowlist schemas. |
| `retention/integrity verification rate` | Percentage of evidence still verifiable. | Does not prove event completeness. |
| `incident triage MTTR` | Responsiveness to anomalous distribution. | Define start and stop timestamps clearly. |

### 21.2. “100% Audited” Requires an Explicit Definition

Specify:

```text
scope = production DEK issuance via Key Distribution Service
period = calendar month
covered events = REQUESTED + POLICY_DECISION + KMS_OPERATION + OUTCOME
excluded = TLS ephemeral session secrets
exception = approved migration workflow
```

If a direct KMS API path exists outside the distribution service, a “100%” claim must verify whether that path is in scope and produces corresponding evidence.

### 21.3. PASS, FAIL, UNKNOWN, EXEMPTED

- `PASS`: appropriate evidence verified.
- `FAIL`: violation detected or test failed.
- `UNKNOWN`: insufficient evidence, collector/provider unavailable.
- `EXEMPTED`: approved exception with valid scope and expiry.

**`UNKNOWN` must never automatically flip to `PASS`.**

---

## 22. Key Inventory: Knowing Where Every Key Went

### 22.1. Relationships to Track

```mermaid
flowchart TB
    Key["Key ID + version"] --> D1["Distribution operation A"]
    Key --> D2["Distribution operation B"]
    D1 --> R1["Recipient A / grant / expiry"]
    D2 --> R2["Recipient B / wrapped package / receipt"]
    R1 --> U1["Authorized uses, if observed"]
    R2 --> U2["Activation and data dependencies"]
    Key --> Life["Rotation / revoke / destroy state"]
    Life --> Audit["Lifecycle audit"]
```

One key can have multiple recipients, multiple grants, and multiple versions. Key inventory and audit events should cross-reference each other using immutable IDs.

### 22.2. Minimum Distribution Record

```yaml
distributionId: kd-example-0004
keyId: kms-immutable-204
keyVersion: v3
keyPurpose: OBJECT_DEK_WRAP
owner: billing-security
recipientPrincipal: billing-worker
tenantScope: tenant-42
environment: prod
deliveryMode: KMS_GRANT
grantRef: kms-grant-opaque-07
requestedAt: example-time
authorizedAt: example-time
issuedAt: example-time
receiptStatus: NOT_APPLICABLE
activationStatus: UNKNOWN
policyVersion: key-dist-policy-v7
auditCorrelationRef: event-collection-ref
```

This example **contains no key material**. For a KMS grant, `receiptStatus` does not apply; capability effectiveness is established via provider state rather than a key-carrying package.

### 22.3. Key Rotation Does Not Automatically Revoke Old Permissions

Suppose `alias/current` switches from KEK-v2 to KEK-v3:

- Grants on KEK-v2 may remain active depending on the provider.
- Older wrapped DEKs may still need v2.
- Clients may cache key references or bytes.
- Audits must identify which recipients retain access to v2.
- Deleting v2 prematurely can make historical data unreadable.

Inventory answers **who still has the ability to use older keys**, not just where the alias currently points.

### 22.4. Never Put Raw Keys Into Inventory

A good record:

```text
keyId, materialVersion, purpose, origin, recipient, grant, auditRef
```

Never:

```text
base64Key, plaintextDek, privateKeyPem
```

Inventory is a governance tool, not another secret backup store.

---

## 23. Auditing the Full DEK/KEK Lifecycle in Envelope Encryption

### 23.1. DEK Distribution via GenerateDataKey

```text
Tenant T requests object encryption.
KMS generates DEK under KEK K.
App receives plaintext DEK and wrapped DEK.
App encrypts payload with AES-GCM.
App stores ciphertext + wrapped DEK + immutable KEK reference.
```

Audit events should separate:

```text
DEK_REQUEST_AUTHORIZED
KMS_GENERATE_DATA_KEY_CONFIRMED
DEK_RESPONSE_ISSUED
DATA_ENCRYPTION_COMPLETED
WRAPPED_DEK_STORED
```

KMS audits may lack `objectId` unless provided in context; the application must record the association at the appropriate scope **without logging the plaintext DEK**.

### 23.2. KEK Grant Distribution

When granting unwrap capability to a reader:

```text
KMS_GRANT_CREATED
RECIPIENT_PRINCIPAL_AUTHORIZED
DECRYPT_OPERATION_OBSERVED
KMS_GRANT_REVOKED
```

`DECRYPT_OPERATION_OBSERVED` does not prove the end user had business authorization; the application must audit user/resource/tenant checks properly.

### 23.3. Rewrap Is Not Distributing a New DEK

Example:

```text
DEK-A wrapped under KEK-v2
    -> authorized unwrap/rewrap
DEK-A wrapped under KEK-v3
```

Audit:

```text
REWRAP_REQUESTED
SOURCE_KEK_USED
TARGET_KEK_USED
REWRAP_COMPLETED
ENVELOPE_METADATA_COMMITTED
```

**Never log `NEW_DEK_GENERATED` when only rewrapping the same material.**

### 23.4. Compromised DEK

Once a raw DEK is exposed, rotating the wrapping key does not make the DEK secret again. You must:

1. Investigate when and which keys may have been distributed or read without authorization.
2. Generate a fresh DEK from an approved CSPRNG/KMS.
3. Re-encrypt affected data.
4. Update metadata and key references.
5. Handle copies, backups, snapshots, and access paths.
6. Audit remediation actions without logging raw DEKs.

### 23.5. Destroying a KEK Requires Reviewing Distribution History

If a KEK was once granted unwrap permission for 20 applications, deleting the KEK does not automatically purge plaintext DEK caches. Check:

- Recipients ever granted permission.
- Raw/wrapped DEK copies.
- Objects and backups still depending on the KEK.
- Outstanding grants and tokens.
- Cache TTLs and memory exposure.
- Legal retention and DR requirements.

---

## 24. Cross-Tenant and Cross-Region Auditing

### 24.1. Derive Scope from Trusted Sources

A request:

```json
{
  "tenantId": "tenant-b",
  "recipient": "service-b",
  "keyId": "kms-key-b"
}
```

must not be approved merely because its fields are internally consistent. Verify:

- Authenticated initiator identity and tenant.
- Authorized resource and key purpose.
- Registered recipient identity.
- That the key ID actually belongs to that tenant/scope.
- Approved destination environment/region.
- Approval and key custody policy.

Audit logs must reflect **verified decisions**, not blindly copy client-supplied labels and treat them as evidence.

### 24.2. Cross-Region Distribution

A key package moving from region A to region B may encounter:

- Data residency restrictions.
- Different KMS key or replica availability.
- Clock skew and logging delays.
- Recipients in different accounts or tenants.
- Different import/export policies.
- Unavailable audit sinks in region B.

Log source region, destination region, key reference, recipient, approval, and outcome; never log raw transferred material.

### 24.3. Handling Multiple Audit Sinks

An enterprise might store:

```text
regional operational audit
central security SIEM
regulated archive
```

Control **sensitive metadata exposure when shipping logs across regions**, as well as retention and consistency. Centralizing does not mean copying PII or key packages everywhere.

### 24.4. Multi-Tenant Negative Tests

A test suite should prove:

```text
Tenant A cannot request key for tenant B.
Tenant A cannot grant recipient from B without explicit authorized flow.
Tenant B cannot query A's audit evidence.
A service cannot change recipient/keyId mid-operation without re-authorization.
```

**Denied events** must also be audited to investigate key-probing attempts.

---

## 25. Auditing BYOK, Key Transport, and Imported Material

### 25.1. BYOK Adds a Source Boundary

When a customer brings key material into a destination KMS:

```text
Source HSM/key custodian
    -> approved export/wrapping
    -> transport/import session
    -> destination KMS/HSM
```

Audit trails must link the entire **provenance chain**, not merely that the destination import API succeeded.

### 25.2. High-Value Events

```text
SOURCE_KEY_GENERATION_APPROVED
SOURCE_KEY_EXPORT_AUTHORIZED
IMPORT_SESSION_CREATED
DESTINATION_BINDING_VERIFIED
WRAPPED_MATERIAL_PREPARED
IMPORT_ATTEMPTED
IMPORT_SUCCEEDED / IMPORT_FAILED / IMPORT_UNKNOWN
DESTINATION_ATTRIBUTES_VERIFIED
SOURCE_COPY_DISPOSITION_RECORDED
```

Never conflate “imported” with “generated inside destination.”

### 25.3. Authorizing Export Is Sensitive

Marking a key non-exportable at the destination **does not erase the fact that it once existed at the source**. Auditing source exports, copy counts, escrow, and recipient permissions is essential.

### 25.4. Auditing Import Tokens

Some providers issue time-limited, destination-bound import tokens and wrapping public keys. Audits may record:

```text
importSessionId
tokenValidityWindow (metadata)
targetKeyId
sourceKeyRef
approvedWrappingMechanism
outcome
```

Never log **secret tokens, bearer credentials, or raw material**. Even when a token is public under a specific API, log only the necessary metadata fields.

### 25.5. Reimporting the Same Material Is Not Rotation

If an imported KEK expires at the destination and is reimported with the **exact same bytes**, the accurate audit event is:

```text
MATERIAL_REIMPORTED
```

not `KEY_MATERIAL_ROTATED`.

When new material is needed, generate or import new bytes with distinct **provenance and key identity/version**.

---

## 26. Audit Retention, Privacy, and Compliance

### 26.1. How Long to Retain?

No single retention period fits every organization. Consider:

- Key and data classification.
- Legal, contractual, and industry regulations.
- Incident investigation timelines.
- Certificate/signature lifetimes and historical data lifespans.
- Privacy and data minimization rules.
- Forensics, DR, and retention/legal hold needs.

A signing key may back evidence spanning years, but that does not justify storing raw signature inputs or PII indefinitely in audit logs.

### 26.2. Which Fields Minimize Privacy Impact?

Prefer:

```text
opaque tenant reference
service identity
immutable key ID/version
operation/result/policy version
event/request IDs
```

Record granular user IDs or object IDs only when strictly necessary. Separate protected mapping tables can support authorized investigations.

### 26.3. Redaction When Exporting Audit Reports

SOC analysts or auditors may need to inspect who distributed a key without seeing all tenant metadata. Support:

- Role-based field filtering.
- Case- or tenant-scoped queries.
- Logging of audit report exports.
- Policy-driven retention and destruction.
- Verifiable integrity on redacted presentations via a dedicated reporting mechanism without altering original records.

### 26.4. Legal Hold and Log Integrity

During investigations, relevant evidence may need to be **preserved beyond normal deletion schedules** under an authorized legal process. Avoid indiscriminately extending retention indefinitely for every record; track scope, approval, and hold release cleanly.

---

## 27. Testing Key Distribution Auditing

### 27.1. Functional Cases

| Test ID | Scenario | Expected outcome |
|---|---|---|
| `T-AUD-01` | Valid request, key issued successfully. | Complete request/authz/preparation/issued events. |
| `T-AUD-02` | Policy denies request. | Deny event with actor, keyRef, reasonCode. |
| `T-AUD-03` | KMS failure. | `PREPARATION_FAILED` event, no fake success. |
| `T-AUD-04` | Network timeout after KMS success. | `DELIVERY_UNKNOWN`, reconciliation triggered. |
| `T-AUD-05` | Valid recipient ack. | `RECIPIENT_ACK_VERIFIED` with receiptRef. |
| `T-AUD-06` | Key grant created and revoked. | Grant IDs, principal, TTL, lifecycle events. |
| `T-AUD-07` | Public certificate published. | Trust binding/issuer/keyVersion logged, no private key. |
| `T-AUD-08` | Retry with same operationId. | Distinct attempt IDs, dedup/reconciliation. |
| `T-AUD-09` | Rotate KEK / rewrap DEK. | Distinguishes key versions, material, and rewrap events. |
| `T-AUD-10` | Recipient activation fails. | No activation success recorded. |

### 27.2. Security Negative Cases

| Test ID | Scenario | Expected outcome |
|---|---|---|
| `T-SEC-01` | Tenant A requests B's key. | Denied; no key delivered; audit evidence logged. |
| `T-SEC-02` | Actor lacks `CreateGrant` permission. | KMS/IAM deny; appropriate event recorded. |
| `T-SEC-03` | Client spoofs `recipientPrincipal`. | Authz rejects; true authenticated actor audited. |
| `T-SEC-04` | Distribution requested for disabled key. | Rejected; state/policy outcome audited. |
| `T-SEC-05` | Key rotated while old alias used. | Inventory/policy detects version mismatch. |
| `T-SEC-06` | Log string contains newlines/JSON control chars. | JSON escaping and schema validation hold. |
| `T-SEC-07` | Developer logs raw KMS response. | Secret-leak test fails and blocks release. |
| `T-SEC-08` | Attacker forges recipient ack. | Signature/identity/receipt verification fails. |
| `T-SEC-09` | Attempt to rewrite/delete accepted audit event. | Access denied or integrity alert triggered. |
| `T-SEC-10` | Unknown import provenance. | Never reported as generated/approved; reviewed/denied. |

### 27.3. Resilience Tests

- Audit sink timeout or temporary outage.
- Outbox relay crash and restart.
- Duplicate broker messages.
- KMS connection drop between request and response.
- Recipient ack arriving late after expiry.
- Region failover causing event reordering.
- Key disabled/revoked mid-delivery.
- Clock skew between source and recipient.
- Unauthorized attempt to modify audit retention policy.
- Oversized events or unsafe fields rejected.
- Inventory service unavailable during immutable key ID resolution.
- KMS logs show a call missing from application audits.

### 27.4. Never Test Using Production Raw Keys

Use test HSM/KMS resources, synthetic data, and test recipients. Never try to stage a “production private key export” merely to check whether auditing catches it.

To test auditing of privileged operations, use API permission simulations or approved test keys/certificates with clear scope and cleanup.

---

## 28. Case Study: Distributing DEKs and Signing Rights for a Payment Platform

### 28.1. Architecture

The platform includes:

- `Invoice Service`: receives DEKs from KMS to encrypt objects with AES-GCM.
- `Payment Service`: signs messages using a non-exportable private key in an HSM.
- `Key Distribution API`: enforces policy, creates grants, and delivers keys as needed.
- `KMS/HSM`: creates, protects, and operates on keys.
- `Identity Platform`: workload identity, mTLS, and tenant mapping.
- `Object Storage`: holds ciphertexts, wrapped DEKs, and key references.
- `Audit Platform/SIEM`: stores events and monitors alerts.
- `Key Inventory`: manages versions, grants, and recipients.

### 28.2. Two Separate Audit Flows

**Flow A — DEK Issuance:**

```mermaid
flowchart TD
    A["Invoice Service request"] --> B["Authz tenant/object/purpose"]
    B --> C["KMS GenerateDataKey"]
    C --> D["Response: plaintext DEK + wrapped DEK"]
    D --> E["Encrypt object using AES-GCM"]
    E --> F["Store ciphertext + envelope"]
    B --> BA["Audit policy outcome"]
    C --> CA["Provider KMS audit"]
    D --> DA["Audit issued/receipt stage"]
    F --> FA["Audit object commit"]
```

**Flow B — Signing Permission:**

```mermaid
flowchart TD
    A["Payment Service grant request"] --> B["Approval and IAM"]
    B --> C["HSM Sign grant effective"]
    C --> D["Payment Service Sign operation"]
    D --> E["Signature verification by authorized peers"]
    B --> BA["Audit grant decision"]
    C --> CA["Audit grant state/expiry"]
    D --> DA["HSM Sign operation audit"]
```

In Flow B, **no raw private key is distributed**; only the capability is granted.

### 28.3. Illustrative Event Sequence

```text
09:00:00 REQUEST_RECEIVED          op=kd-721  recipient=invoice-worker-3
09:00:00 REQUEST_AUTHORIZED        op=kd-721  policy=dist-v9
09:00:01 KEY_PREPARATION_CONFIRMED op=kd-721  providerReq=kms-112
09:00:01 DELIVERY_ATTEMPTED        op=kd-721  attempt=1
09:00:02 DELIVERY_UNKNOWN          op=kd-721  reason=NETWORK_TIMEOUT
09:00:03 DELIVERY_ATTEMPTED        op=kd-721  attempt=2
09:00:04 RECIPIENT_ACK_VERIFIED    op=kd-721  receipt=ack-882
09:00:05 ENVELOPE_STORED           op=kd-721  object=opaque-object-v7
```

This is a hypothetical timeline. During investigation, verify whether attempt 1 generated/issued a separate DEK, and **never collapse the two attempts into a single success event**.

### 28.4. Incident: Out-of-Scope Grant

A security alert:

```text
GRANT_CREATED
principal = unknown-maintenance-job
keyId = prod-payment-signing-key-v4
operations = SIGN
approvalRef = none
```

Runbook:

1. Preserve event IDs, KMS grant state, and provider audits.
2. Inspect the principal, IAM changes, and approval records.
3. Revoke the grant if unauthorized; do not delete evidence.
4. Investigate all `Sign` calls within the grant's active window.
5. Assess signing key compromise/abuse under the threat model.
6. Create/rotate/revoke keys if actually needed and protect verifier trust chains.
7. Verify no similar grants exist on other keys or regions.
8. Fix policy-as-code and reconciliation rules.
9. Conduct post-incident review on response time, root cause, and coverage.

**Do not assume private key bytes were exported** merely because a `Sign` grant existed; nevertheless, unauthorized signing capability remains a critical incident.

### 28.5. Illustrative RACI

| Role | Responsibility |
|---|---|
| **Crypto policy owner** | Define audit requirements, retention, exceptions, and residual risk acceptance. |
| **Key custodian/KMS owner** | Key origin, operation policies, grant lifecycle, provider logs. |
| **Application owner** | Tenant authorization, distribution stage events, recipient contract. |
| **Platform/SRE** | Reliable ingestion, outbox, monitoring, and DR. |
| **Security operations** | SIEM detection, response, evidence preservation. |
| **Auditor** | Evaluate control coverage and integrity evidence without receiving raw keys. |

### 28.6. Release Acceptance Criteria

Before release:

1. All key distribution paths are recorded in inventory and the threat model.
2. Authenticated actor, recipient, tenant, and key scope are enforced.
3. Audit events capture `operationId`, `eventType`, outcome, and key ID/version.
4. No raw keys appear in logs, traces, or error responses.
5. Reconciliation exists between KMS provider audits and application audits.
6. Denials, timeouts, and retries emit accurate events with no false successes.
7. Integrity, retention, and access policies protect the audit sink.
8. Negative tests, chaos tests, and incident drills are reviewed.
9. Grant expiration and revocation emit verifiable evidence.
10. Dashboards track `UNKNOWN` rates and audit coverage, not just success counts.

---

## 29. Common Pitfalls in Auditing Key Distribution

| Pitfall | Impact | Fix |
|---|---|---|
| Logging raw DEK/KEK/private key to “prove delivery” | Turns audit logs into a key leak source. | Log only refs, scope, and outcome. |
| Collapsing `KEY_CREATED` into `KEY_DELIVERED` | Unknown whether recipient received it. | Audit each stage separately. |
| Treating broker HTTP 200 as recipient activation | Misunderstands transport contract. | Require verified recipient receipt/activation when needed. |
| Logging “SUCCESS” before KMS/network call | False evidence. | Log `ATTEMPTED`, then layer-accurate outcome. |
| Dropping events on denied requests | Loses probing trail. | Audit authorization failures. |
| Retrying without operation/attempt IDs | Orphaned or duplicate issuance. | Enforce idempotency and reconciliation. |
| Logging alias without key version | Unknown which material was issued. | Log immutable key ID/version. |
| Logging actor from unverified request body | Attackers spoof actor/tenant. | Derive from workload identity and verified claims. |
| Relying solely on KMS audits | Misses business authorization and recipient. | Correlate app, KMS, and recipient records. |
| Relying solely on app logs | Unknown what KMS actually executed. | Cross-check provider logs and actual-state readback. |
| Using sampled tracing for mandatory auditing | Events dropped outside sample rate. | Use a dedicated audit pipeline. |
| Treating timestamps as absolute ordering | Misleads under clock skew. | Use operation sequence and causal IDs. |
| Logging full wrapped DEKs indefinitely | Expands blast radius if KEK compromises. | Store references and minimal metadata. |
| Hashing raw keys as arbitrary fingerprints | May create offline guessing/linkability risks. | Use provider key IDs or approved KCVs. |
| Encrypting audit store without tamper protection | Logs can still be deleted or rewritten. | Enforce append-only/retention/integrity controls. |
| Using hash chains without independent checkpoints | Attackers can rewrite the full chain. | Use independent checkpoints/signing and SoD. |
| Assuming WORM guarantees truthful events | Fake events could be emitted pre-ingest. | Perform cross-source reconciliation. |
| Firing SIEM alerts with no owner | Incidents go unaddressed. | Assign on-call, SLAs, runbooks, and drills. |
| Skipping audits on grant revocation | Cannot prove entitlement ended. | Audit grant lifecycle and check actual state. |
| Reporting reimport of same material as `ROTATED` | Falsifies key lifecycle state. | Distinguish reimport, rewrap, and rekey. |
| Assuming non-exportable keys need no distribution audit | Capability can still be abused. | Audit grants and operations. |
| Treating public-key publication as private-key distribution | Misstates secrecy boundary. | Separate public trust from private-key custody. |
| Logging TLS handshake session secrets | Exposes traffic decryption keys. | Log only protocol/peer metadata. |
| Setting audit retention without legal hold or DR planning | Loss of evidence. | Maintain versioned policies, backups, and hold workflows. |
| Letting tenant A read tenant B's audits | Exposes metadata and key topology. | Enforce scoped audit RBAC/ABAC. |
| Converting `UNKNOWN` into `PASS` | Hides evidence gaps. | Reconcile and escalate. |

---

## 30. Production Checklist: Auditing Key Distribution

### Scope and Events

- [ ] Inventory all distribution paths: plaintext DEKs, wrapped keys, grants/handles, public keys, and key agreement.
- [ ] Distinguish request, authorize, prepare, issue, receipt, activate, and revoke events.
- [ ] Capture immutable key ID/version, purpose, tenant/environment, actor, and recipient.
- [ ] Capture `operationId`, `attemptId`, provider request ID, and correlation ID.
- [ ] Separate outcomes into `SUCCEEDED`, `FAILED`, and `UNKNOWN`.
- [ ] Never claim recipient receipt based solely on transport send success.
- [ ] Audit denials and failures, not just happy paths.
- [ ] Audit grants, revocations, and expirations for non-exportable keys.

### Zero Key-Material Leakage

- [ ] No raw DEK, KEK, private key, HMAC secret, or seed in audit logs.
- [ ] Never log plaintext-bearing KMS response bodies.
- [ ] Never store bearer/import tokens or passphrases in events.
- [ ] Store wrapped key blobs only when truly required under policy; prefer references.
- [ ] Never hash raw secrets as ad-hoc audit fingerprints.
- [ ] Exclude PII and unnecessary secrets from encryption context.
- [ ] Enforce allowlist schemas, sanitization, and size limits on audit events.
- [ ] Check tracing, debug, and exception logs for secret leakage.

### Reliability and Evidence Preservation

- [ ] Verify authenticated producers, principals, and recipient identities.
- [ ] Configure audit ingestion retries, bounded queues, backpressure, and error visibility.
- [ ] Implement outbox/reconciliation where KMS and databases do not share transactions.
- [ ] Enforce tamper/deletion resistance, backups, retention, and integrity verification.
- [ ] Apply least privilege, SoD, and access auditing on the audit sink itself.
- [ ] Include UTC timestamps, ingestion timestamps, and causal IDs/ordering where needed.
- [ ] Define audit-outage behavior rather than silently dropping events.
- [ ] Maintain schema versioning and compatibility tests.
- [ ] Enforce privacy and tenant-scoped access controls on audit metadata.

### Monitoring and Lifecycle

- [ ] SIEM alerts on unauthorized recipients, overly broad grants, distribution spikes, and deny probing.
- [ ] Monitor delivery unknowns, orphaned grants, and audit ingestion lag.
- [ ] Key inventory links key versions with recipients, grants, and distributions.
- [ ] Audits distinguish accurately between rotation, rewrap, rekey, and reimport.
- [ ] Grant expiry/revocation evidence is verified against actual provider state.
- [ ] HSM/KMS audits reconcile against application and recipient records where supported.
- [ ] Runbooks exist for compromised recipients, leaked keys, and unauthorized grants.
- [ ] Legal hold, retention, and key destruction never destroy required audit evidence.

### Testing

- [ ] Test authorized flows and unauthorized cross-tenant/cross-environment attempts.
- [ ] Test KMS timeouts after provider success and network retries.
- [ ] Test duplicate events, out-of-order arrivals, and reconciliation.
- [ ] Negative-test forged acknowledgements.
- [ ] Test that logs and traces never leak secrets.
- [ ] Test audit sink failures and verify policy-compliant behavior.
- [ ] Test tamper detection and integrity violation alerts on the audit store.
- [ ] Never use live production private keys to test export auditing.
- [ ] Assign owners to alerts and run incident drills.
- [ ] Never report 100% audit coverage while `UNKNOWN` paths or blind spots exist.

---

## 31. Self-Check Questions

**Q1.** KMS logged `GenerateDataKey SUCCESS`. Is that sufficient to prove the DEK reached the intended recipient?

**Hint:** No; KMS lacks full business context and does not confirm network delivery or recipient acknowledgement.

**Q2.** Is distributing a key handle/grant the same as sending a raw private key?

**Hint:** No. You audit capabilities and operations, while the private key may stay inside the HSM.

**Q3.** Why avoid storing raw keys in audit logs even if the audit store is encrypted?

**Hint:** It creates extra copies and widens the secret access surface if the sink or its KMS key is compromised.

**Q4.** What is the difference between `DELIVERY_ATTEMPTED` and `RECIPIENT_ACK_VERIFIED`?

**Hint:** One proves sending was attempted; the other proves receipt verified per protocol and identity checks.

**Q5.** Why doesn't an `HTTP 200` from a message broker always prove the recipient used the key?

**Hint:** The broker may only acknowledge queueing; recipient processing and activation are separate events.

**Q6.** Can actor, recipient, and approver be three distinct principals?

**Hint:** Yes, especially with delegation and separation of duties.

**Q7.** If a KMS call succeeded but the app crashed before logging the audit event, how should you handle it?

**Hint:** Use an outbox for local state plus provider-log reconciliation and actual-state readback, without claiming distributed transactions across KMS.

**Q8.** Why do retries without idempotency easily create extra keys or grants?

**Hint:** A timeout does not prove the first call never executed.

**Q9.** An alias now points to a new key version; is storing only the alias in older audit logs sufficient?

**Hint:** No; store the immutable key ID and resolved material version at execution time.

**Q10.** Is a Trace ID evidence of authentication or authorization?

**Hint:** No; it is merely a correlation identifier.

**Q11.** Does an HMAC receipt guarantee non-repudiation between two parties sharing the HMAC secret?

**Hint:** No; either party can compute the MAC.

**Q12.** Why does auditing public certificate publication differ from auditing private key delivery?

**Hint:** Public material is not a private secret; the focus is issuer and trust binding.

**Q13.** In modern TLS/ECDHE, should traffic keys be logged to prove a handshake occurred?

**Hint:** No. Keys are protocol-derived; logging traffic secrets is a severe leak.

**Q14.** What are the limitations of an audit hash chain without an independent checkpoint?

**Hint:** An attacker controlling the entire log can rebuild the chain; it also fails to prove completeness.

**Q15.** If the audit pipeline is down, should recovery master key distribution continue?

**Hint:** Depends on risk policy; high-risk operations often fail closed or require durable evidence before proceeding.

**Q16.** Why must `UNKNOWN` be reported separately?

**Hint:** Timeouts and missing receipts mean neither confirmed success nor confirmed failure; reconciliation is required.

**Q17.** Does rotating the KEK and rewrapping the same DEK mean a new DEK was generated?

**Hint:** No; only the DEK's wrapping layer changed.

**Q18.** Can you conclude a recipient never used a key just because KMS audit logs do not show every decryption?

**Hint:** No; caching, provider logging behavior, and app-side usage also matter.

**Q19.** What still needs auditing for a non-exportable HSM key?

**Hint:** IAM grants, principals granted `Sign`/`Decrypt`, usage, expiration, revocation, and policy changes.

**Q20.** Why is an audit event recording a client-declared recipient untrustworthy?

**Hint:** The client can spoof it; verify against authenticated identity and allowed recipient mappings.

**Q21.** Why isn't hashing a raw key safe by default as an audit fingerprint?

**Hint:** It enables validation oracles on low-entropy material and increases linkability across copies.

**Q22.** A system logs every event, but lacks sufficient retention and integrity controls. Does it meet full auditing goals?

**Hint:** No; evidence must remain verifiable, retrievable, and protected throughout the required retention period.

---

## 32. Summary: Key Distribution Audits Must Be an Evidence Chain, Not a Single Log Line

**Auditing key distribution** means far more than adding `logger.info("Key sent")`. The goal is establishing **who requested, who approved, which key ID/version, what permission or material was issued, to whom, via what mechanism, the outcome at every layer, and what evidence can be independently verified**.

A trustworthy architecture connects:

```text
Authenticated request
    -> Authorization and policy decision
    -> Key/capability preparation in KMS/HSM
    -> Secure distribution attempt
    -> Transport/recipient receipt as available
    -> Activation or authorized use
    -> Expiry/revocation/rotation
    -> Correlated, protected audit evidence
```

Key conclusions to remember:

1. **Key generation, capability granting, transport, receipt, and usage** are distinct stages.
2. **KMS success does not automatically prove the recipient received or used the key.**
3. **Non-exportable private keys do not distribute raw material**, yet grants and usage must still be audited.
4. **Never log raw keys or secrets in audit trails**; use immutable references, minimal metadata, reason codes, and correlation IDs.
5. **Application + KMS/HSM + transport + recipient audits** must be reconciled; each source sees only its own boundary.
6. **`UNKNOWN` is a meaningful state**, especially during timeouts or missing acknowledgements.
7. **Idempotency, outboxes, and reconciliation** are essential when networks or processes fail.
8. **Hash chaining, WORM, and signatures** improve integrity, but do not by themselves guarantee completeness or truthfulness at the source.
9. **Role-based access, retention, privacy, and SIEM response** are core operational controls, not afterthoughts.
10. **Auditing enables investigation and control verification**, but must pair with authorization, key management policy, HSM/KMS controls, and incident response to prevent misdistribution upfront.

A secure key-protection system must answer not only **“Where is the key?”**, but also **“To whom has the key been distributed, through which verified events, and who still holds permission to use it today?”**

### Foundational References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key distribution, key usage, lifecycle, authorization, and cryptoperiods.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — key management system design, governance, auditing, and accountability.
- **NIST SP 800-53 Rev. 5**, *Security and Privacy Controls for Information Systems and Organizations* — control families for auditing, access control, and system integrity.
- **NIST SP 800-92**, *Guide to Computer Security Log Management* — collecting, protecting, analyzing, and operating security logs.
- **NIST SP 800-38F**, *Recommendation for Block Cipher Modes of Operation: Methods for Key Wrapping* — wrapped key transport and storage.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — module boundaries, roles, services, and key handling.
- **PKCS #11 (Cryptoki) specification** — `C_GenerateKey`, `C_WrapKey`, `C_UnwrapKey`, key usage/grants, and provider-specific audit considerations.
- **RFC 8446**, *The Transport Layer Security (TLS) Protocol Version 1.3* — authenticated key establishment, key schedule, and restrictions on logging session secrets.
- **Java SE 17**, `java.time`, `java.util.logging`, `java.security`, JCA/JCE — foundational APIs and considerations when integrating logging and cryptography.
- **OWASP Logging Cheat Sheet** — security events, sanitization, avoiding secret/PII exposure, and log integrity.
- **OWASP Key Management Cheat Sheet** — key governance, distribution, provisioning, and lifecycle.
- **OWASP Secrets Management Cheat Sheet** — secret access, rotation, auditing, and incident response.
- **OWASP Cryptographic Storage Cheat Sheet** — DEK/KEK, envelope encryption, and data protection.
