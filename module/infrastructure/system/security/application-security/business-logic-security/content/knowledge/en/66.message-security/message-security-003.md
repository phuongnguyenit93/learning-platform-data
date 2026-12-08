# Message schema integrity — Preserving message structure and meaning

> This lesson belongs to the **Message Security** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. The focus is preventing messages from being misinterpreted, having their meaning altered, or exploiting differences between producer and consumer to bypass authorization, alter monetary values, skip approvals, or execute duplicates.

## 1. What does schema integrity protect?

A system receiving refund messages might encounter data like this:

```json
{
  "refundId": "RF-81",
  "amountMinor": "125000",
  "currency": "VND",
  "approved": true
}
```

This JSON may be syntactically valid. Yet that does not answer:

- Is an `approved` field even allowed in the message?
- Is the monetary value an integer string, or will the consumer coerce from arbitrary types?
- Who issued the message and are they authorized to request refunding that amount?
- Does `refundId` belong to the tenant being processed?
- Which schema version defines the meaning of the fields?
- Will receiving the message again create a second refund?

**Message schema integrity** is the ability to preserve the exact structural contract and interpretation semantics of a message across system boundaries. The consumer must know the allowed message type, supported version, permitted fields, data types, constraints, and business meaning defined by that contract.

Schema validation is one part of this. It does not by itself prove the sender is legitimate, the data has not been tampered with by an adversary, or the business command is authorized to execute.

### Four questions to separate

| Verification layer | Question | Example |
|---|---|---|
| Syntax and decodability | Can the data be read deterministically within resource limits? | Valid JSON, no duplicate keys, not excessively deep |
| Schema contract | Does the message match the accepted structure and version? | `amountMinor` is a positive integer string; no out-of-contract fields |
| Provenance and transport integrity | Who sent it and up to what boundary is the content protected? | Producer identity from broker; content signature if design requires it |
| Business rules | Is the actor allowed to perform this on the current object? | Right tenant, sufficient approval, within limit, not executed twice |

A message can pass the first three layers and still request a refund exceeding the allowed amount. The consumer must verify all relevant layers before causing an effect.

## 2. Interpretation discrepancies that can become abuse paths

### 2.1. Missing fields, `null`, and default values

The following inputs can carry three different meanings:

```json
{}
```

```json
{"approvalId": null}
```

```json
{"approvalId": "AP-19"}
```

If a required field is missing, the consumer must not assume it means "no approval required." If `null` is not part of the contract, reject it instead of turning it into an empty string or a default approval.

Do not use default values that escalate privileges, such as falling back to a global tenant when tenant is missing or refunding the entire remaining balance when amount is missing.

### 2.2. Implicit type coercion

```json
{"amountMinor": "1000"}
```

```json
{"amountMinor": 1000}
```

```json
{"amountMinor": 1e3}
```

A contract may pick one representation, but each consumer should not independently accept and coerce different forms. Discrepancies with large integers, floating-point numbers, negative signs, empty strings, or scientific notation can corrupt monetary amounts and deduplication fingerprints.

For money, represent amounts precisely and define units per currency. Do not infer the unit solely from the field name or use floating-point numbers with consumer-dependent rounding.

### 2.3. Duplicate keys and look-alike field names

Dangerous example:

```json
{
  "tenantId": "shop-a",
  "tenantId": "shop-b"
}
```

Different parsers may pick different values or raise errors. If one component inspects the first value while the execution component uses the last value, the same message will have two interpretations of the tenant.

Detect duplicate keys at the parsing layer, before the data is collapsed into a map holding only one value. Schema validators running after parsing typically cannot recover this lost information.

Field names must be matched strictly per contract. Do not treat `tenant`, `TenantId`, or a name containing visually similar Unicode characters as equivalent unless an explicitly controlled version migration defines that mapping.

### 2.4. Extra fields and mass assignment

If the consumer binds the entire message directly into an entity, fields such as `approved`, `ownerId`, `status`, `refundableLimit`, or `skipAuthorization` could be written straight into the business model.

For effect-causing commands, map explicitly to a narrow input type. Fields outside the contract must be handled per defined policy, never silently becoming active properties in a newer library release.

Do not let the payload dictate an arbitrary class name, execution type, or handler. Selecting a message handler must rely on an allowlisted message-type catalog, never on class-loading driven by input data.

## 3. Separating the envelope from the payload and authoritative data

An illustrative envelope:

```json
{
  "messageId": "msg-204-01",
  "messageType": "RefundExecutionRequested",
  "schemaVersion": 1,
  "tenantId": "shop-a",
  "issuedAt": "2026-11-22T03:00:00Z",
  "expiresAt": "2026-11-22T04:00:00Z",
  "payload": {
    "refundId": "RF-81",
    "paymentId": "PAY-41",
    "amountMinor": "125000",
    "currency": "VND",
    "expectedRefundVersion": 7
  }
}
```

In the example:

- `messageId` identifies a message within the authenticated producer's identifier namespace.
- `messageType` and `schemaVersion` select a contract permitted by the consumer.
- `tenantId` is an assertion that must be bound to the producer, ingestion route, and actual target object.
- `issuedAt` and `expiresAt` describe timing under the command's contract. They do not prove the sender is authorized.
- `payload` only carries the request data. It has no authority to self-approve.
- `expectedRefundVersion` helps detect stale data or concurrency conflicts. It does not replace state and authorization checks.

A schema can verify that fields exist and have the right types. It does not know whether `RF-81` actually belongs to `PAY-41` or `shop-a`. The consumer must load authoritative data to verify those relationships.

### Commands differ from events

`RefundExecutionRequested` is a request to perform work. It must be evaluated before creating a new effect.

An event such as `RefundSettled` describes a fact that already occurred. The consumer must still authenticate the source and bind objects, but should not automatically discard a financial fact merely because it arrived late like an expired command.

Do not apply a single expiration policy to all messages while ignoring command vs. event semantics. Nor should a self-declared event be accepted as truth to bypass reconciling the source and original operation.

## 4. Example strict schema for a refund command

The example below uses familiar JSON Schema constructs to illustrate the contract. Real integrations must pick an explicit dialect and validator configuration, verifying feature support before use.

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": [
    "messageId", "messageType", "schemaVersion", "tenantId",
    "issuedAt", "expiresAt", "payload"
  ],
  "properties": {
    "messageId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 128,
      "pattern": "^[A-Za-z0-9][A-Za-z0-9._:-]*$"
    },
    "messageType": { "const": "RefundExecutionRequested" },
    "schemaVersion": { "type": "integer", "const": 1 },
    "tenantId": {
      "type": "string",
      "pattern": "^[a-z][a-z0-9-]{2,39}$"
    },
    "issuedAt": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
    },
    "expiresAt": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "refundId", "paymentId", "amountMinor", "currency",
        "expectedRefundVersion"
      ],
      "properties": {
        "refundId": {
          "type": "string",
          "pattern": "^RF-[A-Za-z0-9-]{1,60}$"
        },
        "paymentId": {
          "type": "string",
          "pattern": "^PAY-[A-Za-z0-9-]{1,60}$"
        },
        "amountMinor": {
          "type": "string",
          "pattern": "^[1-9][0-9]{0,11}$"
        },
        "currency": { "type": "string", "enum": ["VND"] },
        "expectedRefundVersion": {
          "type": "integer",
          "minimum": 0,
          "maximum": 2147483647
        }
      }
    }
  }
}
```

### Limitations of this schema

1. Date-time patterns only check syntactic shape. You must still parse timestamps strictly, reject nonexistent calendar dates, verify ordering between `issuedAt` and `expiresAt`, and enforce clock-skew and validity-window policies.
2. The 12-digit limit on `amountMinor` is an illustrative structural bound, not the permitted refund amount. Business limits may be far lower.
3. `VND` is restricted because the example contract only supports that currency. When expanding currencies, define units, limits, and how to match against the original payment.
4. `additionalProperties: false` appears on both the envelope and the payload. Locking down one level does not automatically lock down nested objects underneath.
5. Integer-typed fields must still be represented accurately by both parser and target data type. Never let the post-validation mapping step silently round or overflow numbers.
6. The schema does not confirm permissions, approvals, object relationships, balances, or current state.

If extensible metadata is needed, design a dedicated section with a clear field allowlist or strict rules. Do not let free-form metadata become a place to pass commands such as `skipApproval` that the consumer silently obeys.

## 5. Checks from raw input bytes to business decision

A processing pipeline can be structured as follows:

```mermaid
flowchart TD
    A[Receive bytes and transport context] --> B[Enforce size and decoding cost limits]
    B --> C[Authenticate source and content protection per design]
    C --> D[Parse strictly, detect duplicate keys]
    D --> E[Select contract from allowlisted catalog]
    E --> F[Validate schema and cross-field constraints]
    F --> G[Map explicitly to narrow input type]
    G --> H[Check authorization, state, approval, and idempotency]
    H --> I[Commit changes and outbox]
    I --> J[Acknowledge processing per transport contract]
```

The exact order depends on the authentication mechanism. For instance, a signature inside the envelope may require a bounded pre-parse step to extract verification metadata. Regardless of layout, untrusted data must never select arbitrary executable code, fetch resources from arbitrary URLs, or cause business effects before verification.

### 5.1. Enforce resource limits early

Enforce appropriate limits on byte size, decompressed size if applicable, nesting depth, string lengths, element counts, and processing time. Even a schema-valid message can exhaust resources if the contract sets no bounds.

Schemas should be prepared and verified before receiving messages. Avoid recompiling complex schemas per message or using validation expressions with unbounded evaluation cost.

Never let a message bring its own arbitrary schema and ask the consumer to trust it. An adversary-defined document can always claim its payload is valid.

### 5.2. Parse deterministically

Configure the parser to reject duplicate keys and representations outside the contract. Never accept an alternate format merely because the parser offers a permissive mode.

After validation, map each field explicitly. Avoid binding directly onto entities that expose setters for state, permissions, limits, or approval flags.

Pseudocode example for monetary values:

```text
parseAmountMinor(text):
  require text has between 1 and 12 characters
  require every character is an ASCII decimal digit
  require first character is not '0'
  parse with an exact integer representation and checked bounds
  return the parsed positive integer
```

This conversion step does not trim whitespace and rejects plus signs, minus signs, separators, and scientific notation. It re-verifies the domain type's invariants rather than assuming parser and validator details are identical.

Identifiers also need a clear canonicalization policy. For authoritative IDs, typically use the defined canonical form and match exactly; do not alter names or strip characters to turn a different value into an allowed value.

### 5.3. Check cross-field constraints

After schema validation, verify relationships that single-field structure alone cannot resolve:

- `expiresAt` is after `issuedAt`, and the validity duration does not exceed the command type's policy.
- The supported version matches `messageType` and the ingestion route.
- The envelope tenant is compatible with the producer's granted scope and the resource's tenant.
- `refundId` actually belongs to the specified `paymentId`.
- Currency and amount match the approved operation.
- The content version referenced by the approval matches the content about to be executed.

Never let header and body carry conflicting tenant or message type values where each component picks whichever side it prefers. Establish an authoritative source and verify consistency across representations if both exist.

## 6. Schema provenance and content must have a trust boundary

### 6.1. System-controlled contract catalog

The consumer should resolve schemas through an allowlisted catalog, such as:

```text
trusted producer namespace
  + message type
  + schema version
  + allowed destination / consumer
    -> approved local contract
```

Do not fetch and execute a `schemaUrl`, `className`, or path supplied arbitrarily by the payload. If the schema mechanism supports references, resolve them only from controlled sources; do not let validation become a way to probe internal networks or swap contracts externally.

A schema registry is also part of the defense boundary. Permissions to register, modify, delete, or move aliases must be controlled, audited, and governed by a release process. If a schema can be silently replaced under the same identifier, the consumer may accept a different meaning even for an unchanged message.

Schema artifacts or digests can be pinned per deployment. Digests only detect tampering when the expected digest comes from a trusted source; never trust a schema just because an attacker supplied both the schema and a matching digest.

### 6.2. Schema validation does not authenticate the producer

TLS and broker authentication can protect a transport hop and identify the connection. You must know how that identity is propagated to the consumer and which producers may send which message types.

A `producerId` field inside JSON is a self-declared claim unless bound to an authenticated context. The same logic applies to `actorId`, `tenantId`, and `approvedBy`.

Content signatures may be required when messages traverse intermediaries or when the threat model demands content protection beyond a single hop. Whether to use signatures depends on the boundary being protected, not something the schema itself provides.

### 6.3. If using signatures, define the protected region precisely

The design must specify:

- Which content bytes are signed, or which canonical representation is used uniformly.
- Which message type, version, tenant, object, monetary fields, and validity details are included in the protected region.
- Whether target context such as audience or route must be bound to prevent redirecting the message elsewhere.
- Key catalog, allowed algorithms, lifetimes, and key revocation procedures.
- How replays and duplicates are handled; a valid signature does not prevent resending the same message.

One option is a detached signature over the exact body bytes and defined context. In that case, verify before modifying or re-serializing the body. Do not parse, re-emit JSON differently, and hope the signature still preserves the same meaning.

If content canonicalization is chosen, use a standardized rule and appropriate tooling. Never invent ad-hoc key sorting or field stripping that might accidentally drop a security-relevant field.

Key selection metadata must not become an arbitrary URL or path. Algorithms and keys must belong to an allowlisted policy; never trust an algorithm selection just because the message requests it.

Even a message with a valid signature must be rejected if it contains duplicate keys, an unsupported schema, or a command exceeding business authority.

## 7. Managing versions without creating bypasses

### 7.1. Structural changes can be authorization changes

For example, version 1 requires an approval reference, whereas version 2 drops that field because "the consumer already knows." That is not merely a data compatibility change; it changes how transaction authorization is proven.

Changes that must be reviewed semantically include:

- Adding or removing approval, tenant, limit, or object-version fields.
- Changing monetary units or currency representations.
- Allowing default values when a field is absent.
- Expanding action or state enums.
- Changing the scope of a command type.
- Changing how idempotency fingerprints are computed.

A schema compatibility tool can help detect structural differences. It does not by itself prove that business invariants are preserved.

### 7.2. Reject arbitrary fallbacks

Typical mistake:

```text
if schemaVersion is unknown:
    try to read it as version 1
```

The consumer might ignore a new field carrying an important condition, such as approval type or object scope. Unsupported versions must reach an explicit outcome: reject, hold awaiting upgrade, or quarantine per contract.

Do not try multiple schemas until a permissive one accepts the message. Select the contract from the allowed type, version, and source, then validate against that exact contract.

### 7.3. Version transformations must be explicit

A controlled adapter can translate an older message into the internal model, provided it:

1. Verifies the original message and validates against the exact original version.
2. Uses a published, tested, and versioned transformation rule.
3. Preserves references to the original content and verification result.
4. Never fabricates approvals, permissions, or monetary data that the original message had no basis to supply.
5. Continues checking authorization and invariants on the internal model.

Do not label transformed bytes as "original signature valid" as if they were the signed content. Signature evidence is bound to the original representation and context; transformation history is separate evidence.

### 7.4. Version skew during rollout

If a new consumer rejects extra fields per contract, a producer must not add fields under the same version hoping every consumer ignores them. For sensitive commands, a closed version helps detect unintended semantic shifts.

An open policy may be chosen for low-sensitivity metadata, but it must explicitly ensure metadata is never used for authorization, monetary values, or action selection. No single unknown-field policy fits every message type.

## 8. Idempotency must bind to verified meaning

### 8.1. Two layers of identification

An inbox may key by:

```text
consumer identity
  + trusted producer namespace
  + tenant
  + messageId
```

The producer identifier here comes from the authenticated context, not from a self-declared string in the payload. Key scope must match how the producer guarantees uniqueness.

This layer prevents reprocessing the same message. The same business intent can still be emitted under two different message IDs, so a business key or identifier such as `tenant + refundId + action` per contract is also needed.

Do not allow changing a message ID to trigger a new refund for an already-executed payout.

### 8.2. Same ID but different content

For a known message ID, verify whether the semantic content matches the original request. Do not silently ignore every duplicate ID, because a buggy or abused producer might reuse an ID for a different amount.

You can store both a raw-byte digest for investigation and a fingerprint of the contract-normalized intent. Both serve different purposes:

- The byte digest reveals whether the representation changed.
- The intent fingerprint compares fields affecting business and security decisions per defined rules.

Never compute a fingerprint by arbitrarily ignoring fields the consumer does not understand. Fields affecting tenant, permissions, target object, action, version, amount, currency, or validity must have explicit policies.

If the contract states that a message ID identifies an immutable envelope, changing content or extending a command requires a new message linked to the prior request. The new message still does not grant authority to re-execute an already-completed obligation.

### 8.3. Normalization must not alter intent

For example, the consumer should not silently turn `amountMinor = "00125000"` into `"125000"` if the contract version forbids the first form. Nor should it silently rewrite currency or tenant to "fix data."

Any normalization step used for comparison must follow deterministic rules published alongside the contract. It is not a mechanism to rescue arbitrary invalid payloads.

## 9. Bringing validated data into the business transaction

Schema validation normally does not hold locks on business data. Refund state or balances can change after the message passes structural checks. Therefore, conditions governing side effects must be verified within the transaction boundary or an appropriate coordination mechanism.

The pseudocode below illustrates a command-handling consumer:

```text
consume(rawBytes, trustedTransportContext):
  enforceInputAndDecodingLimits(rawBytes)
  source = authenticateSource(trustedTransportContext)
  verifyContentProtectionIfRequired(rawBytes, source)
  envelope = strictParseAndRejectDuplicateKeys(rawBytes)

  contract = resolveAllowedContract(
      source, envelope.messageType, envelope.schemaVersion
  )
  validateExactSchema(envelope, contract)
  validateCrossFieldRules(envelope, contract)
  command = explicitlyMapToDomainInput(envelope)

  BEGIN
  verifySourceMaySubmitForTenant(source, command.tenantId)
  load and lock the refund and related payment in that tenant
  verify object relationships and access authority

  inbox = findOrClaimInboxEntry(source, command.messageId)
  if inbox already contains a committed result:
      verify the repeated intent matches
      return the appropriate recorded result without a new effect

  operation = findExistingBusinessOperation(command.refundId)
  if the same business intent already succeeded:
      record this message as linked to that result
      COMMIT
      acknowledge without executing again
      return

  if the same intent is already in flight or has unknown outcome:
      record the message linkage and appropriate tracking work
      COMMIT
      acknowledge according to the durable tracking contract
      return

  verify command validity for a new execution at this time
  verify expected version and allowed state transition
  verify approval for the exact business content
  verify amount, currency and available refundable balance
  reserve the required balance atomically
  create the business operation / authorized dispatch with stable identity
  write business changes, inbox result and outbox durably
  COMMIT

  acknowledge according to the transport contract
```

This is a processing model, not runnable code as-is. Loading and locking the inbox, refund, and balance must follow a consistent lock order alongside unique constraints or conditional updates so two consumers cannot both authorize the effect.

All handling branches must conclude the transaction cleanly in implementation. A committed outcome may be acknowledged again without causing a new effect, but idempotency must never grant permission for an unauthorized principal to read results.

### 9.1. Checking version after identifying an existing operation

A command redelivered after success might carry `expectedRefundVersion = 7`, while the refund is now at version 8. Do not create a new operation or roll state back to an old version because of this.

The consumer must recognize the original operation and matching intent to return the existing result per contract. For a new intent or altered content, a stale version may be a conflict to reject.

Similarly, an expired command must not authorize a new execution. Recording that the same operation already completed earlier is a distinct behavior that must be governed by the contract without reviving execution authority.

### 9.2. An outbox does not prove an external effect happens once

An inbox and outbox can coordinate message ingestion with database changes. A dispatcher can still send an external call and crash before saving the response.

Therefore, dispatching to an external provider needs a stable identifier, deduplication per the provider's capabilities, and a reconciliation workflow. Without the required capabilities, keep the outcome in an unknown state rather than claiming a local DB transaction solved uniqueness of external effects.

Acking before persisting work durably can lose requests if the process crashes. Conversely, committing before acking can cause redeliveries; the consumer must absorb them safely using deduplication.

## 10. Classifying errors so bad messages do not loop in retries

| Error category | Example | Handling per contract |
|---|---|---|
| Cannot decode safely | Too large, too deep, duplicate keys | Reject or quarantine; do not execute business logic |
| Invalid source or content protection | Unauthorized producer, bad signature | Cause no effect; record with bounds and investigate as needed |
| Known schema violation | Missing field, wrong type, extra field | Classify contract error; avoid infinite retries of identical bytes |
| Unsupported version | Newer producer ahead of consumer | Hold or quarantine per rollout plan; do not fall back |
| Invalid relationship or invariant | Cross-tenant refund, amount over limit | Business rejection or route to dedicated handling workflow |
| Data not ready due to arrival order | Command arrives before a required fact | Wait within bounds if contract allows; do not skip prerequisites |
| Transient infrastructure failure | Database unreachable | Controlled retry preserving the same intent and identity |
| Unknown external effect | Provider timeout | Reconcile; do not blindly send a new request |

Not every state error is permanent, and not every error should be retried. Classify by root cause, command deadline, and per-flow rules.

### Dead-letter queues are also an authorization boundary

Moving a message into a DLQ does not make it safe data. Anyone authorized to read or replay from a DLQ can access sensitive data and influence business flows.

When replaying:

1. Preserve references to the original message, quarantine reason, and replay requester.
2. Re-verify source, contract, content, and current execution conditions under replay policy.
3. Preserve idempotency linkage to the old obligation.
4. Do not edit amount, tenant, or approvals and emit as if it were the original message.
5. If content must change, create an authorized new request with historical linkage and appropriate content protection.

Never extend an expired command simply by editing `expiresAt`. Extending request authority is a business decision requiring valid grounds, not a technical data edit.

If errors or quarantine state cannot be persisted durably, define ack vs. retry behavior explicitly so messages are neither silently dropped nor caught in an uncontrolled loop.

## 11. End-to-end scenario: producer submits a refund command

### 11.1. Baseline data

`shop-a` has payment `PAY-41` and refund `RF-81`. Refund version 7 is approved for 125,000 VND, with sufficient remaining limit. The producer is authorized to emit this command type for `shop-a`.

The producer builds a message matching the envelope example and publishes via an authorized route. The consumer supports exactly version 1.

### 11.2. Valid case

1. The consumer verifies provenance and content protection per design.
2. The parser finds no duplicate keys, and data is within limits.
3. Type and version map to the approved schema; envelope and payload are valid.
4. The consumer verifies timing, tenant binding, relationship of `RF-81` to `PAY-41`, and authoritative data.
5. Within a transaction, the consumer checks version, state, approval, and reserved balance.
6. Inbox, business changes, and outbox are durably persisted. The message is acknowledged per contract.
7. If the message is redelivered, it links to the existing operation; no second refund is created.

### 11.3. Variants blocked at different layers

| Variant | Primary detection layer |
|---|---|
| Adding `payload.approved = true` | Payload schema rejects out-of-contract field |
| Changing `amountMinor` to a JSON number | Schema rejects non-contract type |
| Using `amountMinor = "-125000"` or string with whitespace | Schema and domain type conversion reject |
| Repeating `tenantId` twice | Strict parser rejects before mapping |
| Sending version 99 | Contract catalog explicitly rejects or holds |
| Producer lacks permission for this command | Source, route, and message-type check |
| Authorized producer picks another tenant's refund | Tenant binding, object authorization, and authoritative data |
| Valid amount type, but increased to 250,000 | Approval, content, and business limit checks |
| Same message ID with modified content | Message intent immutability and idempotency check |
| Swapping message ID to re-request an already-succeeded refund | Business operation and refund state check |
| Valid payload, but header requests another handler | Type, source, and route consistency check |

When content signatures are properly applied, modifying protected fields can also be caught early at verification. Still, an authorized producer can emit business-invalid content, so downstream layers remain necessary.

## 12. Contract releases and operational controls

### 12.1. Things that must be managed together

A schema-related release should specify:

- Schema artifact, identifier, version, and trusted source.
- Which producers may emit that message type, to which consumers or routes.
- Parser and validator configurations affecting interpretation.
- Target data types and mapping/normalization rules.
- Compatibility rules, adapters, and handling of unsupported versions.
- Invariants, intent fingerprints, and timing policies.
- Rollout, rollback, and backlog-handling plans.

Changing a schema without updating the corresponding adapter or target data types can create discrepancies even when every component appears individually valid.

### 12.2. Observing errors without leaking data

You can record error codes, violating field paths, type, version, verified source, tenant within permitted scope, and reference identifiers.

Do not return or log full sensitive payloads just to explain validation failures. Field paths and error codes usually suffice for operations, while raw data is stored in appropriately access-controlled storage if investigation is needed.

Useful metrics:

- Schema error rate by producer, type, and version.
- Count of unsupported-version messages and age of the pending set.
- Count of duplicate keys, invalid type coercions, or out-of-contract fields.
- Count of message ID or business-intent conflicts.
- Count of tenant, authorization, and approval failures after schema validation passed.
- Count of DLQ replays and their outcomes.

A sudden spike in schema errors after deployment is a signal to reconcile contracts. Never turn on a validation-bypass mode merely to make error metrics drop.

## 13. Logic-attack test matrix

The scenarios below are proposed tests for systems applying this design, not a report of tests executed within this lesson.

| Scenario | Outcome to verify |
|---|---|
| Missing required field or `null` sent | No privilege-escalating defaults created |
| Amount is float, exponential notation, negative string, or too long | Rejected per chosen representation and bounds |
| Duplicate key in envelope or nested object | Parser detects before data is lost in a map |
| Extra field at root and payload | Exact per-object policy enforced; no mass assignment |
| Field name differs in casing or uses look-alike characters | Not silently merged into canonical field outside contract |
| Syntactically valid date that does not exist | Strict timestamp parser rejects |
| `expiresAt` before `issuedAt` or exceeding allowed lifetime | Cross-field constraints detect |
| Valid signature but invalid schema | No effect merely because signature verified |
| Valid schema but unauthorized producer | Rejected at source and authorization boundary |
| Header and body have different tenant or type | Does not pick whichever value is convenient at each step |
| Message specifies arbitrary schema URL or class name | Does not load external resources or classes outside allowlist |
| Unsupported version | Does not read as old version or try permissive schemas |
| Conversion adapter drops approval condition | Contract tests detect semantic change |
| Same ID, different amount or target object | Conflict detected; not silently ignored or re-executed |
| Two different IDs for same refund | At most one intent authorized to execute per invariant |
| Consumer stops after commit before ack | Redelivered message causes no new effect |
| Consumer stops before commit | No completed inbox entry hides uncommitted work |
| Message arrives before approval fact | Waits or rejects per contract; does not skip condition |
| DLQ replay after command expiration | Does not auto-extend or grant new execution rights |
| Large compressed payload or deeply nested structure | Halts within resource limits before overload |

Use the same payload suite to test producers, consumers, and adapters together. If two components behave differently on the same duplicate key, large number, or extra field, their contracts and configurations are misaligned.

For race conditions, have two consumers receive the same intent and drive them up to the inbox-claim and effect-authorization points. Verify the count of operations, reservations, and effects rather than merely checking whether both handlers returned success.

## 14. Designs that commonly break integrity

- **Checking only that JSON parses:** ignores types, versions, extra fields, and business authority.
- **Trusting schemas bundled in the message:** lets untrusted input define the rules it must pass.
- **Loading schemas or execution types from URLs, paths, or class names in the payload:** expands the trust boundary beyond intent.
- **Implicit coercion and sensitive defaults:** turns missing or bad data into granted permissions or allowed actions.
- **Locking extra fields only at the envelope:** nested payloads can still carry out-of-contract properties.
- **Trusting signatures in place of approvals:** a valid source can still request an unauthorized operation.
- **Changing versions while keeping the same semantic label:** consumers may apply old contracts to new data.
- **Ignoring every duplicate-ID message:** hides content conflicts and producer bugs.
- **Minting new IDs on replay to bypass deduplication errors:** breaks linkage to the original obligation.
- **Acking before durable decisions or work:** risks losing messages on process crashes.
- **Disabling validation when producers emit bulk errors:** turns a compatibility bug into an uncontrolled data-ingestion path.

## 15. Self-assessment questions

1. Does the consumer know the exact schema permitted for each source, type, and version?
2. Where are duplicate keys, extra fields, `null`, large numbers, and type coercions handled uniformly?
3. From which authoritative data are tenant, amount, and approvals fetched before causing an effect?
4. If a message has a valid signature yet requests an over-limit amount, which layer blocks it?
5. During a version upgrade, what guarantees authorization semantics and idempotency fingerprints are not silently altered?
6. Could replay or two different message IDs cause the same refund to execute twice?
7. If the consumer stops between commit and ack, does the system recover safely without losing or duplicating the effect?

A well-protected message contract must preserve the exact same meaning from input bytes to business decision. Schemas close the structural boundary; trusted provenance, object-level authorization, transactions, and idempotency keep valid structures from turning invalid commands into successful executions.
