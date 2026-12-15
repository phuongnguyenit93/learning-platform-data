# Message integrity

## 1. Message integrity objective

**Message integrity** is the property that enables a recipient to detect unauthorized modification to data within a protected scope, based on defined verification mechanisms and trust relationships.

In the **Communication security** chapter, integrity requirements must answer much more than "messages must have a hash":

- Which bytes, fields, and metadata must be protected?
- Who is authorized to create evidence and who verifies it?
- Does the evidence remain valid across proxies, queues, or intermediate storage?
- Does the recipient actually use the exact verified data?
- When evidence is missing, a key is revoked, or verification fails, what does the system do?
- Which tests prove tampering produces no business effect?

Integrity must be distinguished from data confidentiality, identity authentication, authorization, and replay protection. These objectives are related, yet do not automatically replace one another.

After this lesson, learners can turn message-tampering risks into measurable requirements, choose protection boundaries, specify verified data, and link to architecture, logging, testing, and recovery.

**Schemas, algorithms, and thresholds in examples are illustrative profiles requiring evaluation before adoption.**

## 2. Running scenario and threat model

A records-management platform has a service receiving access-grant requests and a service enforcing permissions. Messages traverse a gateway, broker, and worker before a read permission is created.

The message describes the tenant, beneficiary, resource, role, and duration. Tenant is an organizational boundary; altering the tenant or resource can lead to out-of-scope data access.

Example of valid content:

```json
{
  "schemaVersion": 1,
  "messageId": "msg-6d2f",
  "issuer": "access-request-service",
  "audience": "access-enforcement-service",
  "environment": "prod",
  "tenantId": "tenant-12",
  "operation": "GRANT_ACCESS",
  "issuedAt": "2026-11-27T08:00:00Z",
  "expiresAt": "2026-11-27T08:05:00Z",
  "requestId": "req-81",
  "approvalCycleId": "cycle-3",
  "expectedVersion": 7,
  "beneficiaryId": "user-31",
  "resourceId": "dataset-27",
  "role": "READER",
  "durationSeconds": 86400
}
```

This is illustrative content before packaging and signing, not a message already carrying cryptographic evidence.

| Scenario | Consequence to prevent |
|---|---|
| Changing `READER` to a stronger role | Granting privileges exceeding approved intent |
| Changing beneficiary, resource, or tenant | Acting on an unauthorized target |
| Modifying duration or version | Extending permissions or reusing a stale decision |
| Changing audience or sending test message to production | Using evidence outside its context |
| Altering routing header while keeping body | Recipient applies a different context than the protected data |
| Middleware parses and re-serializes | Losing evidence or verifying data different from what is executed |
| Broker stores message and admin modifies content | Connection-level protection alone is no longer sufficient |
| Using another issuer's key | Mathematically valid signature yet wrong authoritative source |
| Resending the exact signed message | Integrity remains valid, yet effects may be duplicated |

### Sample traceability chain

| Element | Example |
|---|---|
| Risk | Role is altered on the path from approval service to worker |
| Objective | Worker executes only exact content issued by an authorized issuer |
| Requirement | Permission-deciding fields lie within verified payload; missing or invalid evidence is blocked |
| Design | Signed message profile, per-issuer trust store, and pre-effect verification gate |
| Evidence | Tamper each critical field and verify no permission, outbox, or external effect is created |

## 3. What do different mechanisms protect?

| Mechanism | What it helps with | Limitations to understand |
|---|---|---|
| Checksums like CRC | Detecting certain accidental transmission or storage errors | Provides no evidence against someone who can modify data and recompute the checksum |
| Unkeyed cryptographic hash | Comparing content against a trustworthy digest | A digest sent with data from an unauthenticated source can be replaced together with the data |
| MAC or HMAC | Integrity and authentication within a group holding a shared secret | A party holding the verification secret usually can also generate MACs |
| Digital signature | Verification via public key matching the signing private key | Must properly establish keys, issuer, and usage authority; does not prove business permissions |
| Authenticated encryption, such as AEAD | Confidentiality and integrity within the chosen protocol scope | Must handle keys, nonces, and associated data correctly per protocol |
| TLS | Protecting data on a connection between TLS endpoints | Does not preserve application evidence after connection termination or across intermediaries |

### 3.1. A hash helps only when the digest has a trusted source

If a modifier can alter both the body and the `sha256` field, recomputing the hash still matches. To use a digest as anti-tampering evidence, protect the digest with a signature, MAC, or authoritative reference source.

HTTP `Content-Digest` describes a content digest; a digest alone does not provide full origin protection or protect all message components. RFC 9530 distinguishes content digests from end-to-end protection and using digests inside signatures. [Source: RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530.html).

### 3.2. Signatures do not make content confidential

A signed message remains readable by anyone inspecting the payload. Base64 or Base64url encoding also provides no confidentiality.

If data is sensitive, specify channel, storage, and access-control confidentiality requirements. When application-level encryption is needed, use a selected protocol rather than ad-hoc combining of encryption and hashing.

### 3.3. Valid key differs from valid authority

A signature proves a key generated evidence over data, assuming the key is uncompromised. It does not automatically prove:

- The issuer is authorized to grant every role.
- The issuer is authorized to represent every tenant.
- The user in the payload still holds permissions.
- The business decision remains valid in the current state.
- A specific individual directly approved it.

Separate trust relationships and business checks are required. Never replace semantic validation with "it has a signature, so trust every field".

## 4. Choosing protection boundaries

### 4.1. Hop-by-hop protection

Example path:

```text
Producer --TLS--> Gateway --TLS--> Broker --TLS--> Consumer
```

Each connection can be protected, yet content is decrypted at each endpoint. Gateways or brokers have the ability to alter messages unless the architecture includes evidence verified by the consumer.

mTLS can authenticate the service connecting to the broker, but does not prove who created the payload hours earlier or whether the payload was altered after ingestion.

If risk is confined to connections and all intermediaries lie within an accepted trust boundary, hop-by-hop protection may be chosen. Document that decision explicitly; do not assume every system requires application-layer signing.

### 4.2. Producer-to-consumer protection

When tampering across storage or multiple intermediaries must be detected, the producer creates evidence over content and the consumer verifies it before use. The broker transports the message and must not be able to re-create evidence under the producer's identity.

TLS remains necessary for confidentiality and connection protection. Message-level signatures are no reason to skip endpoint authentication or certificate verification in transit.

### 4.3. Intermediaries authorized to transform

Some systems genuinely need schema transformation or message aggregation. Specify one of two options:

- Preserve the original message and evidence intact, adding a separate intermediary envelope.
- Verify the input, perform permitted transformation, and issue a new message under the transforming component's own identity.

In the second option, consumers must know they are trusting the transforming component, no longer receiving original end-to-end producer evidence for the new content.

Do not allow a bridge to blindly re-sign unverified data and make it appear trustworthy. Transformation chains must retain appropriate origin linkage and versioning.

## 5. Scope of data that must be protected

### 5.1. Both payload and context matter

Protecting only `role` without protecting `tenant` or `beneficiary` still allows swapping who receives the permission.

For the example, mandatory protected scope includes:

- Message type and schema version.
- Issuer, audience, and environment.
- Tenant and operation.
- Message ID, issued time, and expiration time.
- Request ID, approval cycle, expected version.
- Beneficiary, resource, role, and permission duration.

If a field affects authorization, billing, limits, ordering, or target selection, check whether it belongs in the evidence and is verified.

Metadata used solely for observability may stay outside scope, but must never silently become a security-decision input.

### 5.2. Verify consistency with the envelope

Queue names, routing keys, or HTTP headers may repeat tenant or operation type. Consumers must use verified sources and cross-check repeated values per policy.

For example, if the signed body says `tenant-12` while an unprotected header says `tenant-87`, never execute against `tenant-87`. Reject conflicts or ignore out-of-scope metadata per contract, never letting two layers interpret differently.

### 5.3. HTTP messages must select the right components

If using HTTP Message Signatures, the profile must specify which method, target, header components, and content digest are mandatorily protected.

Signing a `Content-Digest` without comparing it against the actual body is insufficient. Likewise, protecting the body without binding method or target may allow reusing content in a different context.

RFC 9421 describes protecting HTTP components and requires applications to choose appropriate scope; the standard does not choose system policy for you. [Source: RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421.html).

### 5.4. References to large data

If a message contains only a file reference, signing the message does not protect file bytes stored elsewhere.

Protect a manifest containing ID, immutable version, length, and object digest. Consumers must fetch the authorized version and verify data against the manifest before use.

Do not turn a protected URL into arbitrary download capability under server privileges. Access rights and data origin must still be enforced.

## 6. Signed bytes, canonicalization, and semantics

### 6.1. Sign exact bytes and preserve them

One approach is to serialize the payload once, sign those exact bytes, and transport them unchanged.

For example:

```json
{"role":"READER","durationSeconds":86400}
```

and:

```json
{
  "durationSeconds": 86400,
  "role": "READER"
}
```

may share the same application meaning yet differ in bytes. Under an exact-byte signing profile, changing serialization causes verification failure—which is expected behavior.

Never verify version A and then pass a middleware-transformed version B to business logic without corresponding controls.

### 6.2. Canonicalization must be an explicit protocol

If two parties must derive identical byte representations from an object, choose a versioned canonicalization specification with matching data domains and compatible libraries.

JSON Canonicalization Scheme specifies one deterministic JSON representation within its data domain. It is an option to evaluate, not an automatic mandatory step for every message. [Source: RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785.html).

Do not merely "strip whitespace and sort keys" and assume full canonicalization. Consider numbers, Unicode, escaping, duplicate keys, and data domains.

Cryptographic canonicalization also does not replace semantic rules. A case-sensitive ID must not be lowercased merely for signing convenience.

### 6.3. Avoid two parsers interpreting differently

A payload with duplicate field names or out-of-domain numbers can be interpreted differently across libraries. Requirements must reject ambiguous data per schema.

Business objects must be built from the exact verified payload using defined parsers and rules. Never let an adapter verify one field while business logic reads another field from unprotected queries, headers, or bodies.

For precision-sensitive values, use appropriate types and representations. Never pass a large integer through a floating-point type and silently alter an authorized value.

## 7. Illustrative JWS profile

### 7.1. Packaging with an existing protocol

JSON Web Signature (JWS) describes representing content protected by digital signatures or MACs. JWS does not mean every payload is a JWT or carries identical authentication semantics. [Source: RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515.html).

In the example, choose JWS Compact Serialization carrying the payload directly and preserving exact bytes. The profile disallows detached payloads and unsupported extensions outside the catalog.

Illustrative protected header:

```json
{
  "alg": "ES256",
  "kid": "access-request-service/key-2026-11",
  "typ": "access-command+jws"
}
```

The system requires these fields in the protected header per application profile. Header values are untrusted prior to verification; they serve only as bounded hints to select configured verification rules.

ES256 in JOSE is ECDSA with P-256 and SHA-256. This is the algorithm chosen for the example, not a claim every system must pick it. [Source: RFC 7518, Section 3.4](https://www.rfc-editor.org/rfc/rfc7518.html#section-3.4).

Never implement custom cryptographic algorithms or ad-hoc signature format conversions outside the selected and tested library.

### 7.2. Allowlists instead of input-driven decisions

Verifiers must enforce an allowlist of algorithms and key types per issuer, purpose, and protocol version.

- Reject `none` in this signature-required profile.
- Reject algorithms outside the catalog.
- Never use a public key as the secret for a MAC algorithm.
- Never try all algorithms until one verifies.
- Reject unsupported critical extensions.
- Never accept another message type merely because it uses the same library.

A `kid` value does not grant arbitrary key access. Map it strictly within an established trust store rather than concatenating it into sender-chosen paths or URLs.

### 7.3. Key sources and issuer relationships

A public key attached by the sender does not prove it belongs to an authorized issuer. Use trusted configuration or an appropriate relationship-establishment process.

If reading `issuer` or `kid` prior to verification to locate candidates, treat them strictly as bounded hints against an allowlist. After verification, match the protected `issuer` against the actual key identity.

Never fetch keys dynamically from URLs embedded in messages. If trust-store synchronization exists, endpoints and update permissions must live outside untrusted data, with rate-limited refreshes to prevent resource exhaustion.

## 8. Key management and limits of evidence

### 8.1. Protect signing authority

Private keys or secrets must be stored in an organization-approved key-management mechanism. Only authorized workloads may invoke signing operations for their exact intended purpose.

Do not share one secret across all services if doing so lets every recipient impersonate every sender. With MACs, document the secret-holding group and each party's MAC-generation capability.

Do not log keys, key-system access tokens, or excess sensitive info. Separate signing privileges from key-administration privileges per risk.

### 8.2. Coordinated rotation

A workflow may include:

1. Distribute the new public key and acceptance policy to verifiers.
2. Verify verifiers can validate with the new key.
3. Switch the issuer to sign with the new key.
4. Keep the old key for the window needed by valid in-flight messages per profile.
5. Stop accepting the old key per policy and retain change evidence.

The transition window must account for maximum message age, clock skew, and delivery paths. Never keep old keys indefinitely merely because messages remain queued.

### 8.3. Revocation when a key is suspected compromised

Emergency revocation differs from routine rotation. Messages signed by a revoked key may no longer be accepted even if the signature verifies and payload expiration has not elapsed.

Define key-status propagation targets, cache policy, and behavior when trust-store freshness cannot be verified.

In the example, the target to block new verifications using a revoked key is 60 seconds from decision publication at the authoritative source. Distribution latency and caches must fit this budget; nodes unable to maintain trust conditions must stop creating new sensitive side effects.

Effects created prior to revocation require a separate assessment workflow. Key revocation does not automatically reverse business data or previously issued grants.

### 8.4. Valid evidence does not fix bad issuer data

If an issuer has a business bug or compromised signing privilege, it can issue unwanted messages with valid signatures. Consumers must still bound issuer authority and validate tenant, schema, state, and business rules.

A signature protects an established trust relationship; it does not make every payload from that source valid.

## 9. Expiration, replay, and ordering

Integrity does not prevent replaying an identical message. Protect message ID, timestamps, and state data, then enforce corresponding checks.

In the illustrative profile:

- `issuedAt` and `expiresAt` are UTC timestamps in valid schema format.
- The span from `issuedAt` to `expiresAt` is greater than 0 and at most 300 seconds.
- `issuedAt` may not lie more than 30 seconds in the future per authoritative receiver clock.
- At the decision point, receive time must be strictly less than `expiresAt`.
- Time equal to `expiresAt` is rejected.
- Time checks apply even after queue delays, not only at the gateway.

Message ID helps detect redelivery, while preventing duplicate effects also requires business locks and atomic decisions. The same intent must not gain extra grants simply by re-signing with a new message ID.

`expectedVersion` binds decisions to expected state. A signature on an older version remains cryptographically valid; the consumer must check current state before commit.

If business logic requires ordering, include appropriate sequence or versioning rules. Having a signed sequence field does not mean the consumer actually enforced ordering rules.

## 10. Verifiable sample requirement set

### MI-001 — Scope and trust boundaries

Every permission-grant command in the example must carry message-level evidence created by a registered issuer and verified by the consumer before side effects. Inter-component links still use protected channels per the communication profile.

The inventory of producers, gateways, brokers, bridges, and consumers must state which components may modify content. Transforming components issue new messages under their own identity without impersonating original producers.

### MI-002 — Protected data

Payloads must protect all fields in the illustrative schema, including tenant, audience, environment, timestamps, beneficiary, resource, role, and duration.

Any duplicates of decision-critical fields in headers or routing metadata must be reconciled or ignored as decision inputs per contract. Conflicts must never execute using unprotected portions.

If a message references files, manifests, or external data, the profile must specify which contents need binding via version, length, and digest.

### MI-003 — Cryptographic profile and trust store

Commands use JWS Compact with ES256 and protected headers `alg`, `kid`, and `typ` as described. Verifiers accept only keys, algorithms, issuers, and purposes in managed configuration.

Reject missing signatures, invalid signatures, `none`, inappropriate key types, wrong message types, or unsupported critical extensions. No verification-bypass mode exists on the production path for this command.

`kid` must never specify key sources outside the trust store. Every issuer-key mapping change is audited and tested before activation.

### MI-004 — Bytes, parser, and limits

Payloads are signed byte-for-byte and transported intact. Consumers build business objects solely from the verified payload.

Reject duplicate JSON keys, unknown schemas, out-of-domain values, or ambiguous decision fields. Never silently ignore unknown fields that could alter command semantics.

In the example, incoming envelopes are capped at 96 KiB, decoded protected headers at 2 KiB, decoded payloads at 64 KiB, and JSON nesting depth at 32 per published counting rules.

Minimal parsing to identify structure and select keys must be bounded prior to verification. Do not resolve URLs, run business logic, or deserialize into dangerous types from unaccepted data.

### MI-005 — Pre-effect verification gate

Before creating permissions, writing effective business state, or emitting external commands, the consumer must complete:

- Evidence verification using the appropriate key.
- Issuer, audience, environment, and message-type reconciliation.
- Expiration and schema checks.
- Tenant, issuer permission scope, and business condition checks.
- Version, redelivery, and operation-invariant checks.

Never return success and verify asynchronously afterward. Durable intake records or safe logs may precede verification, but must never be represented as authorized effects.

### MI-006 — Errors and unverified state

If evidence is missing, no trusted key is found, the signature fails, or policy sources lack required freshness, create no sensitive effects.

Malformed inputs and invalid signatures must not retry infinitely. Transient key-source or network failures retry within bounded deadlines; messages remain unverified while waiting.

Pending or quarantined data has quotas, retention limits, and access controls. Never return full payloads, internal key details, or other tenants' data in errors.

### MI-007 — Time, replay, and atomicity

Enforce the 300-second lifetime and 30-second future skew from Section 9. Authoritative server time is checked at the final decision gate.

Deduplication records, state transitions, and local effects must coordinate atomically or via a protocol with equivalent invariants. Messages redelivered after commit must not create extra permissions or extend expiration.

When emitting commands to other systems, use stable operation IDs plus deduplication or reconciliation at recipients. Signatures do not replace that protocol.

### MI-008 — Rotation, revocation, and recovery

The target to block new verifications with a revoked key is 60 seconds within defined scope. Caches and propagation delays must be tested alongside the update source.

After restart or restore, never restore older key policy in a way that revives revoked keys. Procedures must re-establish trust state before creating new effects.

Routine rotation must accommodate valid message windows. Emergency revocation takes precedence per incident policy rather than extending acceptance merely to drain backlogs.

### MI-009 — Data protection and observability

Signed messages remain protected per data classification in transit, queues, quarantine, and logs.

Audits include message ID, verified issuer, key ID, profile version, check outcomes, denial reasons, timestamps, and operation ID under appropriate permissions. Unverified data must be marked untrusted if logged for investigation.

Never log secrets, private keys, credentials, or excess full sensitive payloads. Bound log lengths and metric label cardinality so error floods cannot exhaust observability systems.

### MI-010 — Contract changes and interoperability

Changes to schemas, serializers, proxies, bridges, JOSE libraries, or compression must be evaluated for impact on bytes and verification scope.

Parties must maintain test vectors for valid, invalid-evidence, and wrong-context cases. Never relax verification requirements when a change causes mass rejections; diagnose and resolve protocol mismatches through process.

## 11. Reference architecture and verification path

```mermaid
flowchart TD
    U[Validated business intent] --> P[Producer builds payload and signs]
    K[Key management and signing rights] --> P
    P --> G[Gateway and broker transport]
    G --> B[Receive bounded envelope]
    B --> T[Select key from established trust store]
    T --> V[Verify evidence over exact bytes]
    V --> C[Schema, issuer, audience, time, tenant]
    C --> S[Authorization, version, and deduplication]
    S --> D[Business commit and outbox if any]
    V -->|Fail| X[Reject or bounded quarantine]
    C -->|Fail| X
    S -->|Fail| X
    V -.-> A[Audits and metrics]
    D -.-> A
```

Conceptual logic:

```text
enforce_envelope_and_decode_limits()
parse_minimal_protected_header()
resolve_candidate_key_from_configured_trust()
verify_signature_with_expected_profile()

payload = parse_verified_payload_strictly()
verify_issuer_audience_environment_type_and_time(payload)
verify_routing_consistency(payload)
authorize_issuer_and_business_action(payload)

begin_consistent_business_decision()
    verify_current_version_and_business_invariants()
    resolve_duplicate_or_record_new_operation()
    apply_effect_and_persist_result()
commit()

return_result()
```

This is a requirement description, not production cryptographic code. Libraries must be configured properly and key selection must never become an arbitrary input-execution path.

Never allow middleware after the verification gate to alter data while preserving the "verified" state. If transformation is required, transformed outputs must follow designed rules and be distinguished from the original.

## 12. Tampering tests and acceptance evidence

### 12.1. What must be tested

| ID | Requirements | Scenario | Outcome to prove |
|---|---|---|---|
| T-01 | MI-002, MI-005 | Alter each field: tenant, beneficiary, resource, role, duration | No new effects; invalid evidence or context detected |
| T-02 | MI-002 | Alter routing header while keeping payload | Never executes under unprotected context |
| T-03 | MI-003 | Missing signature, `none`, unknown algorithm, or wrong key type | Rejected per profile, no fallback |
| T-04 | MI-003 | Valid signature using an unauthorized issuer's key | Cryptographic validity not confused with authority |
| T-05 | MI-003 | Unknown `kid`, input-specified key URL, or rapid refresh attempts | No arbitrary fetches; key-lookup resources bounded |
| T-06 | MI-004 | Re-serialize, alter whitespace or key order in exact-byte profile | Evidence no longer matches; unverified copy never used |
| T-07 | MI-004 | Duplicate JSON keys, out-of-domain numbers, excessive depth or size | Bounded rejection, no effects created |
| T-08 | MI-005, MI-007 | Validly signed message with wrong audience, environment, expiration, or version | Rejected at the exact semantic layer |
| T-09 | MI-007 | Redeliver after commit before response; multiple messages for same intent | No duplicate effects created |
| T-10 | MI-008 | Rotation, revocation, stale caches, and disconnected nodes | Revocation bound held; insufficient trust status blocks execution |
| T-11 | MI-002 | Signed manifest message whose referenced object was altered | Data differing from protected version or digest is never used |
| T-12 | MI-001, MI-010 | Bridge transforms schema or middleware edits after verification | Invalid end-to-end protection claim not maintained |
| T-13 | MI-006, MI-009 | Flood of invalid messages or temporary key-store outage | Retries, quarantine, logs, and metrics remain bounded |
| T-14 | MI-008 | Restore older configs or data | Revoked keys do not revive and existing effect markers remain |

If canonicalization is used, add test vectors for the exact chosen rules. Never apply exact-byte-profile expectations to a canonicalization profile and draw false conclusions.

For HTTP signatures and digests, test altered bodies with original digests, altered methods or targets, and permitted proxy transformations per contract.

### 12.2. Observe actual effects

Rejection responses alone do not prove compliance. Inspect created permissions, request states, permission expirations, outboxes, and external system side effects.

Evidence records should include profile, library, and schema versions, topology, test keys and trust states, sanitized inputs, per-gate outcomes, and before/after state.

Use authorized test vectors and environments; never use production private keys for illustration or documentation.

## 13. Common mistakes and maintaining requirements

| Mistake | Consequence | What to add |
|---|---|---|
| Sending hash with body and calling it tamper-proof | Modifier can replace both | Trusted-source digest, MAC, or signature |
| TLS only to gateway | Intermediaries past TLS termination can modify data | Explicit hop-by-hop or end-to-end boundaries |
| Signing body while trusting tenant from another header | Decision data sits outside evidence | Complete scope and envelope reconciliation |
| Valid signature skips authorization checks | Issuer can exceed business scope | Issuer authority and current state checks |
| Letting message pick arbitrary algorithm or key source | Bypass or expanded trust | Allowlist and controlled trust store |
| Verifying one copy then parsing another | Effect no longer tied to verified data | Single verified payload source |
| Disabling verification on key errors | Operational failure becomes bypass | Keep blocking, bounded retry, and recovery |
| Keeping old public keys forever to avoid queue errors | Retired keys stay valid | Timed rotation and revocation |
| Treating signatures as replay protection | Old messages remain intact | Expiration, state, and idempotency |
| Logging full payloads for debugging | Data leakage and cost spikes | Scoped and budgeted auditing |

During analysis, identify which fields determine effects and who can modify them in transit. Decide whether the goal covers accidental corruption, intentional tampering, or both.

During design, lock down boundaries, byte or canonicalization profiles, permitted algorithms, key sources, and pre-effect gates. Document who may transform or re-issue messages.

During implementation, use selected libraries, bounded parsers, and explicit verification configs. Protect signing privileges, trust-store updates, and policy distribution paths.

During testing, link requirement IDs to data tampering, context confusion, key errors, replay, and recovery. Verify against business side effects rather than just library return codes.

During operations, monitor invalid-evidence rates, unknown keys, unsupported schemas, message ages, and revocation status. Protocol or key changes require compatibility paths and evidence.

A verifiable message-integrity requirement must connect **risk → boundary and protected data → evidence under authoritative key → exact-byte verification → semantic and authorization checks → atomic effects → proof that tampering is blocked and recovery holds**. This linkage turns message integrity into a concrete security requirement throughout the development lifecycle.
