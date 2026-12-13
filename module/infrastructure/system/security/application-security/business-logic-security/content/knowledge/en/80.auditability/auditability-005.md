# Audit event integrity

## 1. What does audit event integrity protect?

**Audit event integrity** is the ability to protect and verify that evidence of a business action retains the exact content recorded, has an authentic origin, and has not been silently replaced over its lifecycle. For a sequence of events, the design must also help detect missing records, replays, reordering, or truncation of a historical segment within the committed scope.

In the **Auditability** chapter of the business logic security module, this lesson focuses on the trustworthiness of evidence regarding rules, permissions, and state. Audits must be able to answer questions such as:

- Who edited an order's price, from what level to what level, and under which policy?
- Who approved a refund request and which version of the record was approved?
- Did a command grant an entitlement once or get executed again after a retry?
- Did the operator hold permissions on the exact object and tenant at decision time?
- Did anyone alter or delete traces after bypassing an approval step?

Suppose a refund record transitioned from `PENDING_APPROVAL` to `APPROVED` by `user-18`. Afterward, someone with database administrative privileges changes the approver field in the audit log to `user-11`, or deletes the record to eliminate evidence of self-approval. A business rule may already have been violated; if the audit is also easy to alter, the subsequent investigation loses its basis as well.

A structured log line, a unique ID, or a table named `audit_log` does not automatically provide integrity. You must determine what an attacker can do, which data is protected, which evidence is anchored in a trusted place, and who actually verifies it.

NIST SP 800-53 Rev. 5, control AU-9, addresses protecting audit information from unauthorized access, modification, and deletion. AU-9(3) addresses cryptographic mechanisms to protect integrity. The architecture and examples in this lesson are learning approaches, not a protocol prescribed by NIST. See [NIST SP 800-53 Rev. 5, AU-9](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf#page=101).

## 2. Distinguishing properties often lumped together

| Property | Question to answer | A limitation to keep in mind |
|---|---|---|
| Content integrity | Has the content changed since it was protected? | A hash stored beside the data can be changed along with the data |
| Origin authenticity | Did the evidence come from a trusted source or key? | A compromised source can still produce false data |
| Completeness within scope | Are all required events of a flow or committed interval still present? | Signatures on individual records do not detect dropped records |
| Ordering and correlation | Which position, chain, and command does the event belong to? | Timestamps across machines do not automatically create a reliable total order |
| Availability | When an investigation is needed, can evidence be read and verified? | Intact data with a lost decryption key may still be unusable |
| Confidentiality | Who is allowed to view audit information? | HMACs or signatures do not encrypt content |
| Business truthfulness | Does the event describe the true decision and actual effect? | A false claim can still carry a valid signature |

Distinguish **preventing alteration via write controls** from **detecting alteration via verifiable evidence**. Append-only policies reduce the ability to modify history through a given identity. Hashes, MACs, signatures, and checkpoints can help detect when history no longer matches prior commitments. These two layers complement each other and have different trust boundaries.

A signature from `refund-service` only binds the record to the service key under trust policy. It does not prove a user directly signed the transaction, does not prove the login session was not hijacked, and does not replace object-level authorization checks.

In particular, a system can protect every received event very well while still missing events for an endpoint that never called audit. To conclude business completeness, you need recording-point controls and reconciliation against authoritative sources of business changes.

## 3. Threat model and trust boundaries

Before choosing an algorithm, determine the capabilities of each party that can affect the audit trail.

| Party or incident | Possible capability | Control layer to consider |
|---|---|---|
| Untrusted client | Spoof actor, tenant, amount, reason, or log-injection characters | Server-constructed context, evidence allowlist, bounded schema |
| Network eavesdropper or tamperer | Read, alter, or replay messages | Protected channel, origin authentication, replay checks |
| Failing relay or consumer | Duplicate delivery, out-of-order receipt, mid-step crash | Durable outbox, deduplication, acknowledgement after persistence |
| Someone able to edit audit tables | Alter payload, replace hash, delete records | Cryptographic evidence and checkpoints outside that privilege scope |
| Log platform administrator | Change retention, edit index, disable collection | Separation of duties, independent original copy, configuration change monitoring |
| Compromised business process | Omit emitting events or emit false claims | Independent reconciliation, restricted signing scope, supplemental evidence sources |
| Party holding signing or MAC key | Forge new evidence passing cryptographic checks | Key isolation, revocation, scope limitation, and investigation of exposed window |
| Capacity or recovery failure | Tail loss, reverting to an old snapshot | Track committed position, test recovery, lag alerting |

A signing service is useful only to the extent it genuinely restricts what may be signed. If an application can request signing of arbitrary payloads without source or schema policies, an attacker who compromises the application can use that very service as a tool to legitimize forged records.

Separating the audit storage system from the business database reduces the blast radius of certain compromises. However, two systems sharing one all-powerful admin account, the same keys, or the same backups may still share a single point of failure.

Key assumptions should be explicitly documented: who manages keys, who can alter retention policies, who verifies checkpoints, and which administrator capabilities fall outside the current protection mechanism.

## 4. Data contract before cryptographic protection

### 4.1. Creating evidence from trusted state

An approval event can carry the following business data:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-refund-42-approval-7",
  "producerId": "refund-service",
  "tenantId": "tenant-a",
  "actionId": "PAYMENT.REFUND.APPROVE",
  "commandId": "cmd-approval-61",
  "attemptId": "attempt-92",
  "initiatorId": "user-18",
  "executorId": "refund-service",
  "targetType": "refund-request",
  "targetId": "refund-42",
  "policyVersion": "refund-policy-v7",
  "phase": "LOCAL_COMMIT",
  "outcome": "COMMITTED",
  "occurredAt": "2026-11-22T02:15:00Z",
  "evidence": {
    "requesterId": "user-11",
    "approverId": "user-18",
    "resourceVersionBefore": 6,
    "resourceVersionAfter": 7,
    "fromState": "PENDING_APPROVAL",
    "toState": "APPROVED",
    "approvedAmountMinor": "250000",
    "currency": "VND"
  }
}
```

This is an illustrative schema. The amount field is represented as an integer string per contract to avoid accidental precision loss across numeric processing layers. For VND in this example, this value represents 250,000 dong. Readers must know the unit, currency, and field interpretation rather than guessing from the name.

The server determines the actor from authenticated context, loads the object within the verified tenant, enforces permissions, and takes the amount from the business record. Do not take `approvedBy`, `tenantId`, or `outcome` directly from client claims and sign them.

`COMMITTED` must have semantics tied to the local transaction. An event created inside a transaction becomes commit evidence only when durably saved alongside the change and readable after commit. Prior to that point, it is merely prepared data.

The approval event does not assert that money has been paid. External effects require separate evidence from the execution flow and reconciliation with the provider.

### 4.2. Define the exact protected portion

An envelope may consist of:

```text
businessEvent
integrity:
  formatVersion
  algorithm
  keyId
  chainId
  sequence
  previousTag
  tag
```

In a chained HMAC design, the MACed message must include format version, allowed algorithm, key identifier, chain, position, previous tag, and the entire business payload under an agreed encoding. The current `tag` field stays outside the message being tagged to avoid self-reference.

Critical attributes such as tenant, producer, event ID, outcome, policy, and object version must sit inside the protected portion. Signing only the amount while leaving the actor or target outside the signature still permits changing the business meaning.

Labels added during ingestion or indexing should live in a separate metadata layer. Never add or modify a field inside the signed payload and continue presenting it as the original.

### 4.3. Choose deterministic byte rules

Two JSON documents with identical meaning can have different bytes due to property ordering or number formatting. Two common approaches exist:

- Protect the exact bytes emitted and store those raw bytes for verification.
- Use a versioned canonicalization rule so all parties produce identical bytes for the same valid data.

If choosing the JSON Canonicalization Scheme, use a compliant RFC 8785 implementation. JCS requires no duplicate property names, restricts number representation, and does not automatically normalize Unicode. Large integers or high-precision numbers may need string representation per schema. Merely sorting keys with a generic serializer is insufficient to claim JCS compliance. See [RFC 8785, Section 3](https://www.rfc-editor.org/rfc/rfc8785.html#section-3).

The schema must also specify the semantics of `null` and absent fields, timestamp formats, currency units, and enums. Canonicalization solves representation; it does not decide whether two business payloads should be treated as equivalent.

Invalid data must be rejected or quarantined per policy. Never parse by dropping duplicate fields and sign the result as though the input message had no issue.

## 5. Hashes, HMACs, and digital signatures have different capabilities

| Mechanism | Provides under suitable conditions | Does not provide by itself |
|---|---|---|
| Cryptographic hash of payload | A fingerprint to compare against a trusted original value | Origin authentication if an alterer can recompute the hash |
| HMAC with secret key | Detects content modification by parties without the key | Distinguishing which holder of the shared key created the tag |
| Digital signature | Verification via public key per trusted key source | Proof that the payload reflects actual business reality |
| Hash or MAC chain | Binds content to position and preceding part of the chain | Automatic detection of tail truncation or rewriting entire history |
| Append-only storage | Restricts edits/deletes via configured permissions and policies | Guarantee that endpoints emitted all events or that all admins are blocked |

### 5.1. Why a hash stored beside a record is insufficient

```text
payload = refund event
digest = SHA-256(payload)
```

If an attacker can edit both columns, they can alter the payload and compute a new digest. Re-checking `SHA-256(payload) == digest` proves only that the two current values match.

A hash becomes much more useful evidence when the reference value or commitment containing it is independently protected: for example, a signed manifest held in a different administrative domain.

### 5.2. Limitations of HMAC

HMAC uses a shared secret key. Anyone authorized to create tags usually also has the capability to generate a valid tag for a new message. If the verifier holds the same secret key, that verifier is also within the set of parties capable of forging a MAC.

Therefore, do not call HMAC non-repudiation proof for an individual. It fits when the trust model accepts the key-holding parties and needs tamper resistance against others.

Do not concatenate `SHA-256(secret || payload)` yourself as a substitute for HMAC. Use primitives provided by vetted cryptographic libraries and manage keys per system policy.

### 5.3. Limitations of digital signatures

Digital signatures allow distributing public keys for verification without granting signing capability. However, the verifier must have a trusted source establishing which key belongs to which producer, which event types it may sign, and during which period.

Never accept an arbitrary public key bundled with a record and treat a valid signature as an authenticated origin. Never let an `algorithm` field declared in the record choose a prohibited algorithm or a check-bypass mode.

Both HMACs and signatures still require schema validation, producer scoping, tenant checks, replay protection, and reconciliation. They protect received claims within the chosen key model; they do not replace transactions, state machines, or object-level authorization.

## 6. Chaining records and anchoring independent checkpoints

### 6.1. Linking records within a defined scope

An illustrative formula using HMAC-SHA-256:

```text
P_i = canonicalized payload bytes

M_i = Encode(
  "audit-mac-v1",
  "HmacSHA256",
  keyId_i,
  chainId,
  sequence_i,
  previousTag_i,
  P_i
)

T_i = HMAC-SHA-256(K_i, M_i)

previousTag_1 = 32 zero bytes, if defined so by the chain's genesis
previousTag_i = T_(i-1), for i > 1
```

`Encode` must use unambiguous framing: for example, length prefixes before data, fixed field ordering, and UTF-8 encoding. Joining strings with an arbitrary delimiter can cause ambiguity if the data itself contains that delimiter.

A chain must have a pre-accepted identity and genesis. If a checker allows any record to declare itself the start of a new chain, an attacker can evade checks for missing history.

When verifying the full chain, the verifier recomputes each record's tag, checks contiguous positions, and compares `previousTag` against the preceding record's tag. A record with a valid individual MAC does not prove that preceding records are still intact.

### 6.2. Why are checkpoints needed?

Suppose history once held 1,000 records, and an attacker deletes 901 through 1,000. Records 1 through 900 can still verify as a valid chain. If the verifier does not know the last committed position, it may mistake this for the complete history.

An independent checkpoint can commit:

```text
checkpointVersion
chainId
lastSequence
lastTag
checkpointCreatedAt
previousCheckpointReference
checkpointAuthority
checkpointSignature
```

Checkpoints must be authenticated and stored outside the modification reach of the party considered in the threat model. `lastSequence` and `lastTag` allow detecting that the current store no longer matches previously committed history.

Checkpoint freshness also needs protection: an attacker can replay an old checkpoint with a valid signature. The verifier should track the latest accepted milestone or check against an independent checkpoint source, while applying policies on intervals without new checkpoints.

Checkpoints do not recover lost data on their own. Nor do they prove no events were omitted before entering the chain. The gap after the latest checkpoint remains a risk window requiring monitoring, reconciliation, and policy-bounded limits.

### 6.3. Contention and chain partitioning

If two writers simultaneously read the last tag and append a next record, they can create two history branches. Sequence allocation, event insertion, and head updates must be serialized—for instance using locks or compare-and-set within a transaction—alongside a unique constraint on `(chainId, sequence)`.

A single system-wide chain is not mandatory. Chains can be partitioned by producer, tenant, or shard to match write load. In return, verifiers need a manifest or registry indicating which chains must exist. Verifying one chain does not prove another chain was not deleted entirely.

Sequence within a chain represents ordering within that scope, not by default a global commit order or wall-clock time across the system. Across multiple services, additionally use commands, object versions, and causal links to reconstruct workflows.

## 7. Java example computing a MAC for a chain link

The following example uses JDK 17 APIs to illustrate framing data before computing HMAC-SHA-256. This is a cryptographic helper for the educational format in section 6, not a complete audit system. It assumes the payload has already been validated and canonicalized per the application's contract.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class AuditMac {
    private static final int TAG_BYTES = 32;
    private static final int MAX_PAYLOAD_BYTES = 65_536;

    private AuditMac() {}

    public static byte[] compute(
            SecretKey key,
            String keyId,
            String chainId,
            long sequence,
            byte[] previousTag,
            byte[] canonicalPayload
    ) throws GeneralSecurityException, IOException {
        Objects.requireNonNull(key);
        requireId(keyId);
        requireId(chainId);
        Objects.requireNonNull(previousTag);
        Objects.requireNonNull(canonicalPayload);

        if (sequence < 1 || previousTag.length != TAG_BYTES) {
            throw new IllegalArgumentException("Invalid chain position");
        }
        if (canonicalPayload.length == 0
                || canonicalPayload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Invalid payload size");
        }

        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            field(out, utf8("audit-mac-v1"));
            field(out, utf8("HmacSHA256"));
            field(out, utf8(keyId));
            field(out, utf8(chainId));
            out.writeLong(sequence);
            field(out, previousTag);
            field(out, canonicalPayload);
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return mac.doFinal(buffer.toByteArray());
    }

    public static boolean verify(
            SecretKey key,
            String keyId,
            String chainId,
            long sequence,
            byte[] previousTag,
            byte[] canonicalPayload,
            byte[] receivedTag
    ) throws GeneralSecurityException, IOException {
        if (receivedTag == null || receivedTag.length != TAG_BYTES) {
            return false;
        }
        byte[] expected = compute(
                key, keyId, chainId, sequence, previousTag, canonicalPayload
        );
        return MessageDigest.isEqual(expected, receivedTag);
    }

    private static void field(DataOutputStream out, byte[] value)
            throws IOException {
        out.writeInt(value.length);
        out.write(value);
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static void requireId(String value) {
        Objects.requireNonNull(value);
        if (!value.matches("[A-Za-z0-9._:/-]{1,128}")) {
            throw new IllegalArgumentException("Invalid identifier");
        }
    }
}
```

This format uses 4-byte integer length prefixes and an 8-byte sequence as written by `DataOutputStream`; verifiers must use the exact same convention. Identifiers are restricted to an ASCII subset to avoid unexpected encoding issues in those fields. The 32-byte tag must be preserved intact when encoded for storage, such as standardized Base64.

The helper instantiates a separate `Mac` per invocation and uses `MessageDigest.isEqual` for comparison. APIs and algorithm names can be referenced in [JDK 17 Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html) and [JDK 17 MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D)).

Responsibilities remaining outside the helper:

- Fetch keys from a protected source and verify the key is permitted for the corresponding producer, chain, and period.
- Validate schemas and canonicalize payloads; never pass unvalidated JSON from a client into the function and treat it as valid evidence.
- Allocate sequences, read previous tags, and update heads using mechanisms safe under concurrent writers.
- Validate genesis, check chain continuity, detect duplicate events, and reconcile against independent checkpoints.
- Choose an appropriate payload limit; the 65,536-byte limit is merely illustrative.
- Handle primitive or key errors per policy. Never catch exceptions and write an empty tag, fall back to a plain hash, or skip verification.

A `verify() == true` result means only that the tag matches the supplied inputs and key. The function does not know whether that sequence is the right next position, whether a checkpoint was replayed, or whether the event content reflects a committed transaction.

Keys used by the helper must be generated via an appropriate cryptographic mechanism and provisioned through key management infrastructure. Never use user passwords, hardcoded source strings, or request-supplied values as MAC keys.

## 8. Binding evidence to transactions and forwarding flows

### 8.1. A source-chained reference architecture

In this approach, each producer partition maintains its own chain. Business changes, MAC-sealed audit records, outbox entries, and the chain head share the local transaction. The MAC key sits outside the read/write privileges of data-only database administrators.

```mermaid
flowchart TD
    A[Command with verified context] --> B[Check permissions, state, and invariants]
    B --> C[Transaction: business update, MAC audit, head, and outbox]
    C --> D[Commit]
    D --> E[Relay sends exact envelope]
    E --> F[Collector verifies, deduplicates, and persists durably]
    F --> G[Audit store and search index]
    F --> H[Checkpoint in independent trust domain]
```

Illustrative flow:

```text
BEGIN
  identify command and verify idempotency fingerprint
  load exact object and verify tenant-scoped permissions
  check state machine, version, and invariants
  lock audit partition head following consistent lock order
  generate stable eventId for the logical event
  prepare business change and evidence payload
  compute MAC using authorized keyId
  save business change
  save exact payload and integrity envelope
  save outbox referencing same eventId and same envelope
  update head with new sequence and tag
  save command result for idempotency
COMMIT
```

All save steps above must share the exact same real transaction. If `auditRecords.insert` uses a different datasource or transaction, placing two calls next to each other in code does not create atomicity.

The MAC can be computed before commit because it is prepared data, but the record is only emitted as commit evidence after the transaction commits. If the transaction rolls back, the success audit, outbox, and head update also roll back. A signing service log showing a tag was computed must not be interpreted as committed business state.

If the system uses a remote signing service, that call does not automatically participate in the database transaction. Account for latency, timeouts, held locks, and retry policies. Never pre-publish success records merely to shorten transaction duration.

This design must be evaluated against load and the threat model. When choosing another approach, explicitly identify new gaps that emerge. For instance, sealing only at the collector does not protect against payloads being altered in the outbox before the collector receives them: the collector might strongly protect an already tampered claim.

To defend against tampering prior to collection, seal at the source using keys inaccessible to the data-editing party, and have the collector verify the source evidence. Simultaneous compromise of both the application and keys remains a separate limitation requiring independent reconciliation.

### 8.2. Relays must not regenerate identities or signatures on retry

The relay should forward the exact stored payload and integrity envelope. Delivery state such as attempt count, last attempt time, or `deliveredAt` belongs outside the immutable evidence portion.

Redelivering the same event must keep the original `eventId`, sequence, payload, and tag. Never generate a new event ID or re-sign under a new key simply because a prior transfer timed out. Doing so turns one logical event into multiple distinct claims and hinders replay detection.

The collector acknowledges only after the original record and relevant receipt state are durably persisted. If an acknowledgement is lost, the relay may resend; this is a normal deduplication scenario, not evidence of two business changes.

### 8.3. Duplicate requests and duplicate actions are two different layers

`eventId` handles duplicates in the audit pipeline. It does not stop a caller from sending two different commands to refund twice. Transactions and invariants such as total refunds not exceeding the allowed amount must still be enforced in the business flow.

Idempotency keys must bind to the command's scope and fingerprint per contract. A completed command typically has one commit outcome and one set of stored success events. Retries may emit a separate replay-observation event if policy requires, but must not re-emit state-change events as a new commit.

Current permissions must also be verified before returning an old command result to a caller. Audit integrity does not compensate for using idempotency keys as an unauthorized data-reading path.

### 8.4. Evidence of denial decisions

Denial decisions carry investigative value even when no business state changes. Do not write them inside a transaction that then rolls back and assume the records survive.

An independent security audit channel or a post-rollback write step after the failed transaction ends can be used. Specify minimal event content, input limits, durability level, and behavior when this channel is unavailable. Audit data must not disclose attributes of an object the caller has no permission to view.

Inability to record audit must never turn an unauthorized request into an allowed one. For valid actions where evidence is mandatory, policy may require rejecting the change if durable evidence cannot be saved. That does not imply every centralized log outage must halt the entire application: distinguish failures to save evidence at the source from forwarding delays while the original remains safe.

## 9. Verification workflow and replay handling

A collector or verification tool needs an explicit contract rather than simply calling a signature-check function.

### 9.1. Checks before accepting a record

1. **Input validation:** verify sending channel identity, size, schema, and format. The producer in the payload must match an authorized sender; a TLS channel does not automatically make all fields trustworthy.
2. **Trust policy lookup:** fetch allowed algorithms, keys, and scopes from a protected registry. Never load keys from an arbitrary URL inside the event and never trust bundled keys by default.
3. **Recover exact protected bytes:** use the original bytes or versioned canonicalization. Verify actor, target, outcome, and all required evidence reside inside the protected scope.
4. **Verify MAC or signature:** accept only allowed mechanisms. Unknown keys, invalid algorithms, or mismatched tags must be categorized distinctly.
5. **Verify event identity and chain:** compare `eventId`, chain, sequence, and link to known position.
6. **Store original and verification outcome:** persist durably before acknowledging; do not keep only a transformed copy built for indexing.
7. **Reconcile checkpoints and freshness:** verify committed spans, checkpoint history, and presence of required chains.

Not having the preceding record yet does not automatically prove the received record is forged: networks can reorder deliveries. Hold out-of-order events in a bounded, time-limited buffer awaiting missing links. Mark a contiguous range verified only once fully connected; never skip gaps to speed up ingestion.

### 9.2. Distinguishing forms of duplication and conflict

| Case | Illustrative handling |
|---|---|
| Same producer, event ID, and protected envelope | Handle idempotently; do not count as a new effect |
| Same producer and event ID, different payload or envelope | Quarantine, alert on conflict, preserve evidence of both deliveries |
| Same chain and sequence, different tag or content | Detect fork or replacement; never silently pick the later arrival |
| Sequence higher than expected position | Track gap, bounded buffer, and reconcile |
| Old record received again after verification | Never regress accepted head or checkpoint |
| Unregistered producer or self-created new chain | Check registration and genesis process; do not trust automatically |

The scope of `eventId` must be clearly defined, such as `(producerId, eventId)`. A collector must not trust a globally unique event ID if producers generate IDs themselves without proper namespacing.

### 9.3. Verification results must express exact scope

A verification report should state the chain and sequence range, referenced checkpoint, policy/key version, missing or conflicting records, and verification timestamp.

Do not use a vague `verified=true` flag for all of these distinct states:

- A single record's tag is valid.
- A chain segment is contiguously linked.
- The store matches the latest trusted checkpoint.
- Data has been reconciled against all business changes in the requested scope.

If an investigator queries only records related to one order, the filtered result may not include every link of the chain. Include sufficient proof or scope to verify per design, or state clearly that only individual records were verified. Never declare a filtered query result a complete history merely because each signature is valid.

## 10. Key lifecycle, retention, and recovery operations

### 10.1. Key lifecycle is part of integrity

`keyId` is used to look up key policy, not as self-proving trust. Manage at minimum:

- Which producer, tenant, or chain is permitted to use the key.
- Allowed algorithms and format versions.
- Activation, rotation, and revocation timestamps.
- MAC/signing rights vs. verification rights.
- Trusted source of key metadata, including change history.
- Long-term verification plan for evidence still within retention.

When rotating keys mid-chain, new records can use the new key ID while still linking to the previous tag per contract. Verifiers must accept key transitions based on policy or protected transition evidence, not merely claims inside the record.

If creating a new epoch or chain, register its genesis and relationship to the prior chain. Never reset sequence to 1 and treat old history as irrelevant.

With digital signatures, old public keys and trust policies typically remain needed to verify historical records after the signing key is retired. With HMAC, verifying past records requires access to the corresponding secret key, so verification infrastructure must be protected as an entity capable of creating MACs.

When key compromise is suspected, determine the affected time window and evidence scope. Producer-reported timestamps do not suffice to prove a record existed before compromise; anyone holding the key can backdate records. Checkpoints or receipts from an independent trust domain provide a more reliable reference milestone.

Never re-sign all history with a new key and delete originals to handle an incident. That destroys the ability to distinguish original evidence from data reconstructed after the incident.

### 10.2. Protecting originals and query copies

OWASP recommends detecting log tampering/deletion, promptly saving or copying to read-only media, restricting access, and protecting transport. See [OWASP Logging Cheat Sheet, Protection](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#protection).

An implementation approach can separate:

| Component | Responsibility and limits |
|---|---|
| Sealed originals | Hold payload and envelope for verification |
| Retention store | Enforce write controls, tamper protection, and platform retention policies |
| Search index | Serve queries; rebuildable from originals |
| Registry/checkpoint | Hold commitments, key origins, chains, and accepted milestones |
| Reports/exports | Reference originals, scope, and verification results |

Application accounts typically need only append access, not edit or delete rights on history. Investigators need scoped read permissions, not default authority to change retention or edit collection configs.

Do not call every "append-only" mechanism immutable against everyone. Admin privileges, retention modes, policy-change capabilities, and bypass mechanisms are platform-dependent. Verify actual capabilities against the chosen threat model.

A search index can be modified while originals remain intact. Therefore, important reports should reconcile query hits against originals and corresponding integrity proofs. Conversely, the hash of an exported file only proves the current file matches a commitment if that commitment is protected; it does not prove the query selected all relevant records.

### 10.3. Retention and data protection

Do not collect unnecessary sensitive data and then treat immutability as a reason to keep it forever. Select minimal evidence fields, read permissions, retention durations, and expiration workflows by design.

Never record passwords, bearer tokens, or cryptographic keys in audit logs. Free-form reasons must be bounded, filtered per contract, and properly encoded to prevent forged record injection. A valid tag on sensitive data does not justify collecting it unnecessarily.

When deletion is permitted by policy, execute it as a scoped job with approval where needed, a manifest, and separate outcome evidence. Never present a validly purged interval as though no events ever existed. Registries/checkpoints and verification rules must interpret expired intervals properly rather than equating them with unauthorized deletion.

Keeping a digest does not recover deleted content. A digest of low-entropy data also does not guarantee anonymity, since anyone knowing the candidate set can test matches.

### 10.4. Recovery must not silently roll back history

A database snapshot may contain an older head and audit set that remain internally consistent. Checking MACs solely within the snapshot may fail to notice newer records were lost.

After recovery, reconcile against independent checkpoints or latest positions, recover missing originals, and verify the head/epoch before allowing writers to resume. Never reuse an old sequence for new content in the same chain.

A recovery missing data must be flagged and handled as an evidence-loss event within a defined scope. Never regenerate records "as they originally looked" from current state and treat them as original history.

Changes to audit config, keys, verifiers, and retention are also critical actions. Evidence of them should flow through an appropriate control domain so someone disabling the pipeline cannot simultaneously erase all traces of disabling it.

## 11. Testing attack scenarios and failures

The following tests are design criteria for a target implementation, not a claim that the documentation's examples have been executed in an application environment.

| Scenario | Outcome to verify |
|---|---|
| Alter approver, amount, or tenant after sealing | MAC/signature no longer matches; record not treated as valid evidence |
| Recompute only a plain hash after editing payload | Fails MAC/signature and independent commitments |
| Move an event to another chain or sequence | Violates protected fields or scope policy |
| Delete a mid-chain record | Verifier detects gap or previous-link mismatch |
| Truncate tail while keeping valid prefix | Checkpoint reconciliation detects failure to reach committed position |
| Delete an entire chain | Registry/manifest and reconciliation detect missing expected chain |
| Replay an old checkpoint with valid signature | Does not regress trust milestone; freshness check raises appropriate signal |
| Redeliver same event and envelope | Handled idempotently; does not count extra business changes |
| Same event ID with different content | Quarantined with conflict evidence preserved; old record not overwritten |
| Two writers append simultaneously after one head | Only one next position commits; other writer handles contention |
| Out-of-order arrival | Held in bounded pending state; contiguous range not marked prematurely |
| Business transaction rolls back | No commit event or success outbox published |
| Mandatory audit write or MAC computation fails | Local change not reported as successful outside policy |
| Collector persists but acknowledgement is lost | Relay resends keeping original identifiers and tag |
| Unauthorized key or algorithm | Rejected or quarantined per policy; never falls back to skipping checks |
| Reorder JSON properties with same data | Matches chosen strategy: raw bytes or versioned canonicalization |
| JSON with duplicate keys, precision loss, or invalid Unicode | Handled per schema before acceptance as evidence |
| Reason contains newlines, delimiters, or secrets | No forged log injection; no prohibited data leaked |
| Restore old snapshot with internally valid chain | Independent checkpoint or reconciliation detects history rollback |
| Compromised producer emits forged payload with valid tag | Cryptographic checks may pass; independent reconciliation indicates limits or discrepancies |

Test across the real boundaries that must hold: commit, rollback, storage permissions, sequence allocation, key protection, and recovery. A unit test calling `verify` successfully proves only a tiny fraction of the evidence path.

Specifically test behavior when outcomes are undetermined. A timeout at commit may leave the caller uncertain whether the transaction succeeded. Never automatically record a "definite failure" event and re-run the command under a new ID; look up idempotency results and reconcile first.

Metrics to monitor include invalid tags, unknown keys, forks, conflicting event IDs, unresolved gaps, relay lag, checkpoint age, and reconciliation discrepancies. Integrity alerts must not depend solely on the very pipeline currently experiencing an outage.

## 12. Example investigation of a refund request

Suppose the system maintains chain `refund-service:tenant-a:epoch-3`, and an independent checkpoint has committed up to sequence 782. An event at position 781 records that `user-18` approved `refund-42`, version 6 to 7, amount 250,000 VND.

**Case one: someone with data modification access changes the approver in the audit record.** The tool reads the original record, looks up the key in the registry, and recomputes the MAC over payload and envelope. The tag mismatches. Investigators preserve the altered original for analysis, fetch another protected copy if available, and inspect write-permission trails. Never fix the tag to make reports green again.

**Case two: someone deletes positions 781 and 782.** The store up to 780 can verify its chain internally, yet fails to reach trusted checkpoint 782. Investigative findings must clearly state loss of committed history, rather than reporting all audit logs valid.

**Case three: the application is compromised before generating the event.** The attacker generates a false claim with a valid MAC using the application's key privileges. Cryptographic verification cannot detect this false claim. Reconcile against the business change ledger, independent approval sources, provider evidence, or controls outside the compromised process. If no suitable independent source exists, document the evidence limitation.

**Case four: the relay resends event 781 after a lost acknowledgement.** The collector sees the same event ID, sequence, payload, and tag and handles it idempotently. There is no basis to conclude two approvals occurred. If two commands actually created two effects, that is a business question to reconcile separately.

Investigative findings should distinguish whether data was altered after sealing, which portion of history remains complete per commitments, which source made the claim, and what cannot be proven. Never extrapolate a valid signature status to mean all actions obeyed permissions and rules.

## 13. Design completion criteria

An audit event integrity design can be evaluated against these concrete criteria:

- Contracts define action, actor, tenant, object, version, outcome, and protected data scope.
- Evidence is generated from trusted business decisions and bound accurately to commits, rejections, or external effects.
- Encoding and canonicalization are versioned; verifiers never alter data meaning to make tags match.
- Algorithms and keys have trusted sources, explicit usage scopes, and rotation/revocation procedures.
- Sequence, genesis, and concurrent write mechanisms are defined; never assume an auto-increment database ID is always gap-free.
- Relays preserve original event IDs and envelopes; collectors handle duplicates, conflicts, and out-of-order arrivals safely.
- Checkpoints and registries are independently protected, with freshness checks and expected-chain tracking.
- Originals, indexes, exports, and recoveries carry distinct verification responsibilities and are not conflated.
- Retention policies and sensitive data limits are defined upfront; all critical config edits generate evidence.
- Audit pipeline monitoring and reconciliation with business sources exist to detect events that were never emitted at all.

Audit integrity is a property of the entire evidence pipeline, from business decision to retention and verification. Cryptographic primitives hold value only when input data, keys, commit points, and reconciliation sources all share clear trust boundaries.
