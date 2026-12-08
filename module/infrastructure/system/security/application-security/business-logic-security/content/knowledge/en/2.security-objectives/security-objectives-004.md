# Non-repudiation for critical operations

## 1. Protection objective

**Non-repudiation** aims to produce and protect evidence so that a party can verify an action or approval took place, bound to a specific actor and specific content. In business logic security, this objective is especially important when disputes arise such as:

- "I did not approve that refund."
- "I only agreed to 1,200,000 VND, not 12,000,000 VND."
- "An administrator changed the payout account after I confirmed."
- "The system reported the refund succeeded, but the provider never executed it."
- "The request was sent twice, yet I only approved one transaction."

A good design must help answer: **who confirmed what, under which permissions and data version, how far the system executed it, and whether the evidence remains intact**.

Non-repudiation does not mean every dispute disappears or that a signature always proves a human's intent. Trust also depends on binding keys to identities, protecting accounts and keys, the confirmation experience, recording timestamps, and independent verifiability.

NIST describes digital signatures as mechanisms for detecting data modification, authenticating the signer, and supporting the recipient in presenting evidence to a third party. This is one component of the non-repudiation objective. See [NIST FIPS 186-5: Digital Signature Standard](https://csrc.nist.gov/pubs/fips/186-5/final).

This lesson belongs to the **Security Objectives** chapter of module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**. After this lesson, you can:

- Distinguish non-repudiation from authentication, authorization, integrity, and traceability.
- Identify evidence needed for approvals, price edits, refunds, or privilege grants.
- Explain limits of logs, hashes, HMACs, digital signatures, and timestamps.
- Design evidence-recording flows tied to transactions, state machines, and idempotency.
- Define test criteria for generating, protecting, and verifying evidence.

## 2. Distinguishing commonly confused objectives

| Objective | Core question | Example | Limitation when standing alone |
|---|---|---|---|
| Authentication | Who is using this identity? | A login session that passed MFA | Does not prove the person agreed to specific transaction content |
| Authorization | Is the actor permitted to perform this action? | Approver has refund permission in the organization | Having permission does not mean having executed or approved |
| Integrity | Has data changed unexpectedly? | Signed content passes verification | Still must establish who controls the key and what the data refers to |
| Traceability and accountability | Can the action chain and responsible party be reconstructed? | Linking request, approval, and execution events | Trail may merely be a single system's assertion |
| Non-repudiation | Is there trustworthy evidence to evaluate a denial? | Record binding actor, content, timestamp, and outcome | Depends on trust model, key management, and verification process |

A valid access token proves the request met authentication conditions under the system's model. It does not by itself create evidence that the user saw and agreed to the amount, object, or consequences of the transaction.

Similarly, a log line containing `userId` does not by itself prove that person acted directly. The system may be using a shared account, an administrator may be acting on their behalf, a session may be hijacked, or a background service may be executing a pre-approved command.

OWASP also notes that logs can support non-repudiation controls, though log trustworthiness heavily depends on the writer and how that writer is controlled. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## 3. Identifying critical operations and what must be proven

### 3.1. Selecting by business consequence

An operation needs high-assurance evidence when it can cause loss, alter privileges, or be difficult to reverse:

| Operation category | Content to bind into evidence |
|---|---|
| Order or disbursement approval | Object, content revision, total amount, currency, requester, approver |
| Refund | Original transaction, refund amount, payout destination reference, approver, provider outcome |
| Price or discount change | Before/after price, scope, effective period, reason, authority |
| Special privilege grant | Granted actor, permission set, scope, duration, approver |
| Payout destination change | Related object, old/new destination reference, confirmation step, and effective time |
| Policy override via admin feature | Overridden rule, reason, special privilege, responsible person |

Not every read operation needs a digital signature. Protection level must align with the disputes to resolve and the consequences of missing or forged evidence.

### 3.2. Separating four propositions

Within a single refund workflow, there are at least four distinct propositions:

1. **Requested:** an actor proposed a refund.
2. **Approved:** an authorized person agreed to specific defined content.
3. **Executed:** the service sent or applied the command per that content.
4. **Outcome:** the provider succeeded, definitively failed, or the result remains unknown.

Evidence for one proposition does not prove another. A `REFUND_APPROVED` record does not prove funds were refunded. An HTTP timeout does not prove the provider did not refund the money.

Event names must accurately reflect what the system knows. Only record `REFUND_SUCCEEDED` when there is valid basis to conclude success; use pending-verification or unknown-outcome states when evidence is insufficient.

### 3.3. Identifying which party is making the claim

It is necessary to distinguish:

- **Requester:** creates the business request.
- **Approver:** approves content within their authority scope.
- **Executing service:** carries out commands or integrates externally.
- **Audit attestation service:** signs records it receives according to policy.
- **Outcome provider:** such as a payment gateway issuing processing notifications.

If the audit service signs with an organization key, the signature attests that the holder of the audit key signed that record. The `actorId` field inside remains system-supplied information; this signature does not turn into a personal signature of the named user.

If signature evidence bound directly to the approver is needed, there must be key enrollment, identity proofing, key-usage controls, and content confirmation suitable for that goal.

## 4. Running example: approving a refund

### 4.1. Example assumptions

A system has the following workflow:

- Support staff creates a request to refund 12,000,000 VND for order `order-73`.
- The refund must return to the original payment method, referenced by a transaction identifier.
- The approver must belong to the right organization, hold proper permissions and limits, and differ from the requester.
- Approved content includes amount, currency, original transaction, refund destination, and request version.
- Each refund operation has a stable `operationId` across retries.
- The system has separate controls ensuring total refunded and reserved amounts do not exceed refundable funds.

Rules on permissions, amounts, and duplicate-execution prevention must still be enforced. Evidence records add verifiability to those decisions and outcomes.

### 4.2. States and corresponding evidence

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit request
    PENDING_APPROVAL --> APPROVED: Approve exact content
    PENDING_APPROVAL --> REJECTED: Reject
    APPROVED --> EXECUTION_PENDING: Persist execution intent durably
    EXECUTION_PENDING --> SUCCEEDED: Completion evidence exists
    EXECUTION_PENDING --> FAILED: Definite failure conclusion
    EXECUTION_PENDING --> UNKNOWN: Result undetermined
    UNKNOWN --> SUCCEEDED: Reconciliation confirms success
    UNKNOWN --> FAILED: Reconciliation confirms failure
```

This is an illustrative model and omits cancellation or expiration branches. The `UNKNOWN` state is not a license to create a new refund; the system must query, retry using the agreed identifier, or reconcile to clarify the outcome.

Evidence events may include:

| Event | Assertion recorded |
|---|---|
| `REFUND_REQUESTED` | Actor created request with specific content |
| `REFUND_APPROVED` | System accepted approver for a specific version |
| `REFUND_EXECUTION_REQUESTED` | System committed execution intent |
| `REFUND_PROVIDER_ACKNOWLEDGED` | Provider acknowledged per integration contract semantics |
| `REFUND_SUCCEEDED` | Reconciled basis exists for completion outcome |
| `REFUND_RESULT_UNRESOLVED` | Outcome remains unclear and needs follow-up |

An "acknowledged" receipt may merely confirm queuing. Provider states must be understood before mapping to internal business outcomes.

### 4.3. Viewed, approved, and executed content must match

The approver needs to see critical details before confirming: original transaction, refund amount, currency, and destination in recognizable form. Generic prompts like "Confirm action?" reduce the value of intent evidence.

The system can generate an approval challenge bound to:

- Actor and organization scope.
- Action `REFUND_APPROVE` with business identifier.
- Version or digest of critical content.
- Single-use challenge code and validity expiration.
- Application or environment context to restrict misuse.

Upon receiving confirmation, the backend re-verifies permissions, state, content, and expiration. Consuming the challenge must happen atomically with the corresponding decision so two requests cannot both use the same challenge.

If the amount or destination changes, the old decision must expire by policy and the new content must be re-confirmed. Principles for binding confirmation to critical data are presented in [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 5. What should an evidence record contain?

### 5.1. Core data groups

| Group | Illustrative fields | Why needed |
|---|---|---|
| Semantics | `schemaVersion`, `eventType`, business contract version | Know what the record means |
| Scope | Application, environment, `tenantId` | Avoid mixing organizations or environments |
| Identifiers | `eventId`, `operationId`, `requestId` | Distinguish event, business operation, and invocation |
| Actor | Stable ID, identity issuer, represented party if any | Distinguish executor and delegation relationship |
| Execution | Service or job identity | Know which component applied the decision |
| Object | Object type, ID, content version | Prevent disputes over target object or version |
| Content | Amount, currency, destination reference, digest, and snapshot reference | Verify approved content |
| Decision | Allow/deny, reason code, policy version | Explain decision basis |
| Outcome | Before/after state, external result reference | Distinguish intent from known outcome |
| Time | Server-recorded timestamp, external source timestamp, time source | Reconstruct sequence without conflating timestamp types |
| Verification | Algorithm, key version ID, signature, timestamp token if any | Verify origin and integrity later |

Do not use email as a unique identifier because emails can change or be reassigned. If acting on someone's behalf, record both the acting actor and the represented actor along with delegation reference; do not overwrite into a single user.

An authentication context reference can show which step-up authentication was checked. Do not store passwords, OTPs, access tokens, or session cookies as "evidence."

### 5.2. Example payload before signing

The following JSON illustrates structure only, not canonical bytes for signing. Digest values are placeholders and must be replaced with real digests in implementation.

```json
{
  "protected": {
    "envelopeVersion": "audit-envelope/v1",
    "algorithm": "Ed25519",
    "keyId": "audit-key-2026-11",
    "issuer": "audit-service",
    "purpose": "AUDIT_ATTESTATION"
  },
  "evidence": {
    "schemaVersion": "refund-evidence/v1",
    "eventId": "evt-refund-0042-approved",
    "eventType": "REFUND_APPROVED",
    "environment": "production",
    "tenantId": "tenant-01",
    "operationId": "refund-0042",
    "requestId": "req-88",
    "actor": {
      "subjectId": "user-finance-18",
      "identityIssuer": "internal-idp",
      "authenticationContextRef": "authctx-91"
    },
    "executor": {
      "serviceId": "refund-service"
    },
    "target": {
      "type": "refund",
      "id": "refund-0042",
      "contentVersion": 7,
      "contentDigestAlgorithm": "SHA-256",
      "contentDigest": "<digest-of-canonical-snapshot>"
    },
    "approvedContent": {
      "orderId": "order-73",
      "originalChargeRef": "charge-93",
      "amountMinor": "12000000",
      "currency": "VND",
      "destinationRef": "original-payment-method:charge-93"
    },
    "decision": {
      "action": "REFUND_APPROVE",
      "result": "APPROVED",
      "policyVersion": "refund-policy-v3",
      "previousState": "PENDING_APPROVAL",
      "nextState": "APPROVED"
    },
    "serverRecordedAt": "2026-11-21T03:15:30Z",
    "confirmationChallengeId": "approval-challenge-57"
  }
}
```

`amountMinor` is a string representing an integer in the agreed currency unit to avoid discrepancies due to numeric representation limits across platforms. In this VND example, the unit is one dong. The schema contract must specify value domains, string formats, and validation rules; do not rely only on the field name.

The signature is stored separately and covers all canonical bytes of the structure excluding the signature field, including both `protected` and `evidence`. Thus fields like `keyId`, signing purpose, and schema version are not left outside the protection boundary.

A snapshot digest is only useful if the exact original content can still be retrieved to recompute it. Storing only hashes while deleting all underlying content and required schema descriptions may leave verifiers unable to know what data was approved.

## 6. Value and limits of evidence protection mechanisms

### 6.1. Operational logs and audit trails

Operational logs typically serve diagnostics: network errors, stack traces, processing duration. Audit trails record accountability-significant events: who requested, who decided, which object changed, and what happened.

One request may produce many technical logs yet correspond to only one business operation. Hence `requestId` is needed per call and a stable `operationId` to link the entire business operation.

A message like `logger.info("Refund approved")` lacks actor, content, scope, and version. It may also still sit buffered when a process crashes.

Audit trails require explicit event contracts, durable persistence, access controls, and tamper/deletion detection. Structured logging also prevents data containing newlines from being parsed as forged log entries; encoders must escape data properly.

### 6.2. Hashes, MACs, and signatures do not mean the same thing

| Mechanism | What does it help with? | What is it insufficient to conclude? |
|---|---|---|
| Cryptographic hash | Compare content against a digest with a trusted anchor | A hash stored alongside data does not authenticate the creator; anyone able to alter both can recompute it |
| HMAC | Verify integrity and origin among parties holding a shared secret | Parties holding the same key can all produce MACs, so it cannot distinguish which party created it before a third party |
| Digital signature | Verify message using public key corresponding to signing key | Must still verify who owns the key, who controls signing, and what the message means |
| Append-only or WORM storage | Restrict modification/deletion within configured bounds and retention | Does not itself prove initial input data was true or that the user consented |
| Hash chain | Links sequence and helps detect tampering when a trusted anchor exists | Does not automatically detect tail truncation, full-chain replacement, or forged branches |

Strength of evidence is not solely the strength of the algorithm. If a compromised application can ask the signing service to sign arbitrary payloads, an attacker controlling the application can obtain signatures for fabricated records. Signing services must restrict caller identities, event types, purposes, and accepted data sources.

A valid signature on fabricated data is still cryptographically valid. To strengthen verifiability, cross-check against independent sources such as authentication logs, user-side confirmations, or provider receipts.

### 6.3. Signing the right bytes and the right semantics

Two JSON payloads can carry the same data while differing in property order, whitespace, or number formatting. If each side serializes and signs or verifies differently, signatures may fail to match.

A stable byte format must be defined, such as a chosen and verified canonicalization scheme. [RFC 8785: JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785) describes how to produce canonical representations for JSON.

When applying it, specify:

- Schema and required fields, and how unknown fields are handled.
- UTF-8, numeric formatting, and handling of duplicate keys.
- Unicode rules for business data; do not transform strings after signing.
- Every meaning-determining field, including action, object, organization, environment, amount, and transaction destination.
- Metadata about format version, algorithm, and key included within the signed data.

Simply sorting keys does not mean JCS is fully implemented. If using JCS, all of its applicability requirements must be followed using a conforming implementation.

A signature also does not clarify ambiguous data. A field `amount: 12000000` still needs currency and unit. A field `approved: true` still needs to state which action, which content, and for how long.

### 6.4. Application-recorded time and trusted timestamps

`serverRecordedAt` is the server's time assertion. Clock synchronization, drift monitoring, and using UTC help reconstruct ordering, but they do not turn an application timestamp into evidence independent of the application.

A time-stamping authority can provide evidence that corresponding data existed no later than the certified timestamp, under that service's trust model. This protocol is described in [RFC 3161: Time-Stamp Protocol](https://www.rfc-editor.org/rfc/rfc3161).

Distinguish clearly:

- A timestamp does not itself prove content is accurate or that a user intended to act.
- The stamped time is not necessarily the moment a button was clicked or money was refunded.
- If proving a signature existed at a timestamp is required, the timestamp must bind the package containing that signature; stamping a draft payload alone does not prove when the signature was created.
- Timestamps and related certificates must also be verified under trust policy.

### 6.5. Keys and identities must remain verifiable in the future

Records must specify key version and issuer. Verifiers look up keys from a trusted registry or trust chain; never implicitly trust a public key or URL taken from the payload itself.

When rotating keys, retain sufficient historical verification data: public keys, identity-binding metadata, usage policies, and certificates or related status if the model uses them. Do not retain old private keys solely to verify old signatures.

If a key is compromised or revoked, conclusions about evidence must examine timing and impact scope. A self-declared application timestamp does not suffice to prove a signature predates an incident. Conversely, do not automatically treat all historical signatures as forged just because a key has since been replaced.

Long-term verifiability also depends on algorithms and supporting data. When extending protection or re-attesting records, preserve originals and linkage chains; do not replace all old evidence with a new record and lose the history.

## 7. Binding evidence to transactions and side effects

### 7.1. Avoiding gaps between state changes and audits

An approach prone to creating gaps:

```text
1. Commit refund request to APPROVED.
2. Send audit event over the network.
3. Process crashes before step 2 completes.
```

Outcome: business state changed, yet the corresponding record is missing.

When approval decisions live in the same database, persist within **one local transaction**:

1. Verify permissions, state, content, and challenge.
2. Update state using appropriate version preconditions.
3. Consume the single-use challenge.
4. Store the audit event with a stable ID and necessary snapshot.
5. Store an outbox entry to forward evidence to the protected archive.
6. Commit all or roll back all.

This guarantees atomicity of the local data portion assuming the database and transaction mechanism operate properly. It does not yet protect against someone privileged to alter the entire database; protection and verification within a separate trust boundary are required.

Events from a rolled-back transaction must not be presented as a committed approval. Failed attempts can be recorded separately, with event types and outcomes accurately reflecting reality.

### 7.2. Outboxes help deliver messages, not create independent evidence

Workers read the outbox, sign or forward records to the evidence store, and record progress. If retried after a timeout, the receiver deduplicates by `eventId`; do not create two independent business events just because delivery occurred twice.

If signing or saving to an independent store happens after commit, acknowledge the window during which evidence exists only in the local database. Monitor:

- Records waiting to be signed or archived.
- Age of the oldest unprotected event.
- Divergence between business state and acknowledged evidence.
- Verification errors, missing sequence numbers, or events routed to the wrong scope.

If policy demands evidence be acknowledged by an independent party **before irreversible side effects**, design a confirmation-wait step into the workflow. Do not assume that requirement is met just because an outbox will send later.

### 7.3. External systems need separate evidence and reconciliation

No local database transaction can automatically roll back a refund already executed by a payment gateway.

Before calling externally, the system needs durable execution intent and a stable business identifier. After calling, record provider response evidence, verified events, and reconciliation results.

What can happen:

```text
Intent persisted → Provider completes → Response lost
```

The system must maintain an appropriate unknown or pending state and resolve it using the same business identifier. Do not mark "not refunded" just because of a timeout, and do not create a new refund with a different identifier to bypass the old state.

For webhooks, verify sender origin and match receiving organization, transaction, amount, currency, and event type. Evidence that a provider received a request differs from evidence that the transaction completed.

### 7.4. Evidence persistence failures must have a clear policy

If rules state a critical approval is valid only with a durable audit record, failure to write that record must fail the approval transaction.

Failure of a diagnostic log forwarder need not halt all features. Distinguish mandatory business evidence from operational telemetry, and define clear pending states, recovery mechanisms, and alerts for each failure type.

This policy must also handle situations where a side effect occurred before a result-recording failure was detected: reconcile and append new recovery events rather than fabricating an event sequence as if nothing happened.

## 8. Protecting records after creation

### 8.1. Tamper resistance and deletion resistance need distinct mechanisms

An evidence store can combine:

- Append-only write privileges; application accounts lack permission to update/delete accepted records.
- Storage with retention lock or WORM per configured policy.
- Separation of admin roles across application, database, evidence store, and signing keys.
- Replicas within an independent administrative boundary.
- Signatures, hash chains, or checkpoints to detect tampering.
- Monitoring access, exports, and storage configuration changes.

"Immutable" must be understood within the scope of actual products, configurations, and privileges. A table with `UPDATE` blocked for the application account can still be altered by the database owner without additional protections.

### 8.2. Hash chains require trustworthy verification anchors

Records can be linked unambiguously:

```text
h_i = SHA-256(encode(streamId, sequence_i, h_previous, canonical_event_i))
```

If an attacker alters an event and recomputes every subsequent hash in the same store without an external reference anchor, a new verifier may not notice the chain was replaced.

Similarly, truncating the tail can leave an initial prefix still internally consistent. Checkpoints protected or published to an independent scope, sequence numbers, and completeness checks are needed.

In distributed systems, do not assume a perfect global order for all events. Define streams, ordering within streams, and how checkpoints cover scope; handling branches or missing events must also be designed.

### 8.3. Confidentiality and verifiability must coexist

Evidence may contain financial, personal, and access data. Data minimization, read authorization, appropriate encryption, and export controls are required.

Account references or tokens replacing sensitive data reduce exposure, yet authorized investigators must still be able to resolve references. Hashing easily guessable data also does not make that data secret.

Retention periods for evidence, snapshots, public keys, and verification data must be aligned. Keeping signatures for years while deleting the content needed to verify them earlier can render records useless.

Systems also need timely data disposal workflows, legal-hold handling, and access limits per applicable policy. Do not store every request indefinitely just because it might prove useful.

## 9. Java illustration: audit service signature

The following example illustrates only signing and verification using the Java Security API in a Java environment with a provider supporting `Ed25519`. Provider capabilities and the chosen key management system must be verified.

**The private key in the example belongs to the audit service.** The generated signature is this service's attestation of the record, not the signature of the approver named in the record.

`canonicalEnvelopeWithoutSignature` must be the canonical bytes of both protected metadata and the event, per the agreed contract. The functions below do not canonicalize JSON themselves.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public final class AuditEvidenceSignature {
    private static final String ALGORITHM = "Ed25519";

    private static final byte[] DOMAIN =
            "CRITICAL-ACTION-AUDIT/v1\n"
                    .getBytes(StandardCharsets.US_ASCII);

    private AuditEvidenceSignature() {
    }

    public static byte[] signForAuditService(
            byte[] canonicalEnvelopeWithoutSignature,
            PrivateKey auditServicePrivateKey)
            throws GeneralSecurityException {

        Signature signer = Signature.getInstance(ALGORITHM);
        signer.initSign(auditServicePrivateKey);
        signer.update(DOMAIN);
        signer.update(canonicalEnvelopeWithoutSignature);
        return signer.sign();
    }

    public static boolean verifyAuditAttestation(
            byte[] canonicalEnvelopeWithoutSignature,
            byte[] detachedSignature,
            PublicKey trustedAuditServicePublicKey)
            throws GeneralSecurityException {

        Signature verifier = Signature.getInstance(ALGORITHM);
        verifier.initVerify(trustedAuditServicePublicKey);
        verifier.update(DOMAIN);
        verifier.update(canonicalEnvelopeWithoutSignature);
        return verifier.verify(detachedSignature);
    }
}
```

The fixed `DOMAIN` prefix separates this protocol's signing purpose from others. Signer and verifier must use the exact same prefix bytes and payload format.

The `Signature` API uses a private key for signing, a public key for verification, and data fed via `update`. See [Java SE 17: Signature](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html) and [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html).

Before treating a record as trustworthy, the application layer must also:

1. Limit size, parse against schema, and reject invalid structures.
2. Select the key from a trusted registry by issuer and key ID, with algorithm and purpose allowed by policy.
3. Verify the signature over the exact bytes; `false` or verification errors must never be converted to acceptance.
4. Check semantics: environment, organization, action, object, version, and content.
5. If this evidence is used to execute, also verify current permissions per policy, challenge, expiration, and usage status.
6. If this is historical verification, evaluate keys and timestamps under the corresponding historical policy.

A valid signature does not itself prevent replay. An intact old record can still be resent; the backend must bind it to business logic and usage state.

Private keys should not live in source code or be written to logs. The example accepts key objects externally to keep key management responsibilities separate; real implementation depends on the keystore, signing service, or key management hardware supported by the system.

## 10. Verifying and handing over evidence

A record must be verifiable via a repeatable process, not merely through an application's current-status screen.

### 10.1. Verification sequence

1. **Identify the question:** are we verifying the request, approval, submission, or refund outcome?
2. **Collect exact originals:** retrieve signed payload bytes, signature, snapshot, schema version, and necessary references.
3. **Check trust root:** identify issuer, key, usage scope, and historical verification policy.
4. **Check cryptography:** verify signatures, digests, checkpoints, and timestamp attestations if present.
5. **Check semantics:** cross-check organization, object, action, amount, currency, destination, and version.
6. **Reconstruct linkage chain:** connect request, approval, execution intent, external events, and outcome by `operationId`.
7. **Assess completeness:** check for gaps, duplicate events, unresolved outcomes, and independent corroboration sources.
8. **Document scoped conclusion:** state what is proven, what is merely a system assertion, and what evidence is missing.

Do not use current prices or current permissions to replace all historical content. When evaluating past decisions, know the data, policy version, and permission scope the system used at that time.

Distinguish "invalid signature" from "unable to verify due to missing key or missing data." Neither state justifies accepting the record as verified, yet their causes and handling differ.

### 10.2. Preserving collection and handling history

When exporting records for reviewers, include a manifest listing event IDs, component names, digests, extraction source, and export time. Record who collected, copied, or transferred them; keep originals intact and build presentation views in a separate layer.

If redacting data for restricted recipients, clarify which parts were redacted and how to reconcile against originals when authorized. Do not edit the signed payload directly and still present the signature as covering the redacted version.

A human-readable HTML page or PDF is useful, but rendering does not replace signatures over raw data. Reviewers must know which evidence version the presentation corresponds to.

### 10.3. Conclusions must align with the source

Examples of differing conclusions:

- "The audit service signed a record stating that user-finance-18 was accepted as the approver."
- "There is a personal signature of the actor over refund content version 7, and the key trust chain was verified per policy."
- "The provider has a completion receipt matching operation refund-0042."
- "Only execution intent was committed; the outcome from the provider is currently undetermined."

If the system itself signs a copy of a provider's response, that signature attests to the copy as the system's claim. It does not turn into the provider's signature. With webhooks using a shared HMAC secret, independent verifiability must also be assessed based on which parties hold the secret.

## 11. Test matrix for non-repudiation

Testing must observe business operations, evidence records, and verifiability.

| Scenario | Expected result |
|---|---|
| Authorized user approves exact content | Exact approval decision committed, bound to actor, version, and operation |
| Unauthorized user attempts approval | No successful approval; denial event is not labeled as success |
| Amount or destination changed after confirmation | Old approval cannot execute new content |
| Same challenge submitted concurrently | Only one consumption succeeds per policy |
| Replay record with valid signature | No additional operation occurs; signature does not replace used-state check |
| Two requests for one operation | Idempotency rules preserved; audit distinguishes technical attempts from business decision |
| Business transaction rolls back | No committed success event remains for the rolled-back change |
| Process crashes after commit before outbox transfer | Durable record remains for retransmission; pending state observable |
| Evidence store rejects write | Failure policy enforced; never silently claim record was independently protected |
| Alter one byte of amount or protected metadata | Signature verification fails |
| Change `keyId` to untrusted key | Never implicitly accept key from payload or arbitrary URL |
| Key rotated | Old records still retain verification data per historical policy |
| Key compromised or revoked | Conclusions examine timing, impact scope, and supporting attestations; do not trust self-declared timestamps alone |
| Mid-stream event deletion or tail truncation | Completeness checks detect within protected checkpoint scope |
| Provider completes but response lost | Records reflect unknown outcome until clarified; never auto-create new refund |
| Provider event has wrong transaction or amount | Not used to conclude operation completed |
| User input contains newline characters | Encoded as data, never creates forged records |
| Restore from backup and export records | Payload, signature, public key, schema, and snapshot remain intact for verification |

Unit tests can verify schemas, policies, and signatures. Integration tests must verify transactions, outboxes, conditional updates, and storage. Flow tests with a simulated payment party must produce timeouts, late outcomes, and duplicate messages.

Do not merely count log lines or check HTTP 200. Verify that events state accurately what happened, signed data reflects the right content, and a replay produces no extra side effects.

## 12. Misconceptions that weaken evidence

| Misconception | What needs clarification |
|---|---|
| "Having userId in logs makes it undeniable." | Still depends on identity source, authentication method, delegation, and log modification permissions |
| "MFA passed, so the user agreed to every transaction in the session." | Confirmation must be bound to specific content and purpose |
| "SHA-256 next to JSON proves the JSON is original." | Anyone able to modify both can recompute the digest |
| "HMAC proves uniquely that the sender created the message." | Any party holding the shared secret can also compute the MAC |
| "The server signed the record, so it is the customer's signature." | Distinguish the key-holding actor from the actor named in the payload |
| "Valid signature means the command is permitted to execute." | Still requires permissions, state, expiration, challenge, and replay checks |
| "Timestamp inside signed payload is independent time." | Signer can still self-report time; authoritative attestation sources are needed when required |
| "Immutable storage guarantees initial content is true." | Tamper-resistance after writing does not verify initial intent or truth |
| "APPROVED log means the refund succeeded." | Approval and execution outcome are two distinct propositions |
| "Good logging lets us skip business checks." | Logging wrong actions does not replace preventing wrong actions |

An authorized person can still abuse that very authority. Evidence must capture decision content and context for later evaluation; at the same time, the system must enforce separation of duties, permission limits, and monetary invariants at execution time.

## 13. Objective specification template for a critical operation

One can start with a short specification before picking signing technologies:

```text
Operation:
- Refund approval.

Propositions to verify:
- Which actor the system accepted as approver.
- Which original transaction, amount, currency,
  refund destination, and content revision were approved.
- How far the service executed and what grounds establish the outcome.

Constraints:
- Correct organization, permissions, limits, and separation of duties.
- Changing critical content invalidates old approvals.
- Single-use challenge; retries create no extra refunds.

Mandatory evidence before recognizing approval:
- Durable decision record within the business transaction.
- Reference or snapshot sufficient to reconstruct content.

Protection and verification:
- Identify signer and scope of the signature's claim.
- Tamper/deletion protection; retention and key management policy.
- Determine whether independent acknowledgement is needed before execution.
- Repeatable process to check signatures, semantics, and completeness.

Incident handling:
- Failure to write mandatory evidence prevents decision from committing.
- Unknown external outcomes reconciled under the original operationId.
```

Select an assurance level suitable for each proposition. A protected audit trail may meet internal accountability needs; a requirement for independent proof of an actor's approval may demand different signing mechanisms and identity processes. Use in legal or business disputes also depends on applicable requirements and procedures beyond the technical verification covered in this lesson.

## 14. References

- [NIST FIPS 186-5: Digital Signature Standard](https://csrc.nist.gov/pubs/fips/186-5/final) — role of digital signatures for integrity, signer authentication, and evidence.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — design, protection, and limits of application logs.
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) — binding confirmation to transaction data and sequence.
- [RFC 8785: JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785) — stable JSON representation for cryptographic operations.
- [RFC 3161: Time-Stamp Protocol](https://www.rfc-editor.org/rfc/rfc3161) — evidence of data existence under a time-stamping service model.
- [Java SE 17: Signature](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html) — signing and verification API.
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html) — algorithm names used in the Java Security API.

IDs, states, business limits, and schemas in this lesson are illustrative. When applying them, substitute the data contracts, trust boundaries, and evidence management processes of the target system.
