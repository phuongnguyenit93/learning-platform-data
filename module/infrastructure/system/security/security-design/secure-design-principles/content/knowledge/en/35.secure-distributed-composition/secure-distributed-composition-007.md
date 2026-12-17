# Message Authenticity and Integrity

> **Chapter:** Secure distributed composition  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Learning scope:** Apply secure design principles—least privilege, secure defaults, defense in depth, trust boundaries, attack surface reduction, and fail-safe error handling—to ensure messages between distributed components truly originate from an authorized principal and have not been tampered with.

## 1. Why Is Message Authentication a Distributed Architecture Problem?

A distributed system receives many messages over REST APIs, webhooks, message brokers, event streams, RPCs, service meshes, and asynchronous jobs. Each message can trigger effects: transferring funds, releasing goods, changing user permissions, updating records, deleting data, or starting a new workflow.

If a system only checks whether a message is **syntactically valid** and executes it, attackers can deceive it with spoofed requests, in-transit tampering, unauthorized queue writes, a compromised internal service, or replayed legitimate messages.

Two core properties:

- **Message authenticity:** the receiver has appropriate cryptographic proof that the message was issued by an authorized identity or entity in the expected context.
- **Message integrity:** the protected content and metadata have not changed relative to the authenticated data.

These two properties **are not enough** to prove a message is fresh, authorized to execute, processed only once, or truthful inside its payload. An entity with a valid identity can still send out-of-scope requests or malicious messages if compromised.

**Learning objective:** select appropriate MAC/signature mechanisms, define exact signed bytes and context, prevent spoofing and replay, protect keys, enforce receiver authorization, handle errors safely, and prove controls through testing.

## 2. Distinguishing Security Properties

| Property | Question to answer | Typical mechanisms |
|---|---|---|
| Confidentiality | Who can read the content? | TLS, payload encryption, access control |
| Integrity | Was content altered unintentionally or maliciously? | MAC, digital signature, AEAD; hash when expected digest is trusted |
| Authenticity | Who could produce an accepted message? | Shared-key MAC, identity-bound signature, mTLS connection |
| Authorization | Is that identity allowed to perform this action? | Permission policies by resource, tenant, action, and context |
| Freshness / anti-replay | Is this a fresh message or valid retry attempt? | Timestamps, nonces, IDs, time windows, and state storage |
| Ordering | Is processing order valid when mutating state? | Sequences, versions, preconditions, optimistic concurrency |
| Idempotency | Do retries repeat business effects? | Idempotency keys, transactions, and processed-results tables |
| Auditability | Can we trace who requested and what happened? | Secret-redacted logs, trace IDs, audit evidence |
| Non-repudiation | Is accountability evidence sufficient under the chosen model? | Digital signatures paired with key management, identity, timestamps, and legal process |

**A bare hash does not prove authenticity.** If an attacker can alter both payload and accompanying digest, the values still match. A hash detects tampering only when the expected digest comes from a trusted source.

**TLS does not replace end-to-end verification.** TLS protects one connection hop; once a request passes through an API gateway, broker, proxy, or intermediary service, the message can be altered or re-emitted by an intermediary. Decide explicitly whether intermediaries are trusted or payload protection must reach the final consumer.

## 3. Threat Model and Trust Boundaries

### Actors in an Example System

Suppose an online learning platform has:

- **Payment service:** records payments.
- **Enrollment service:** unlocks paid course access.
- **Notification service:** sends order completion notices.
- **Message broker:** transports asynchronous events.
- **Webhook gateway:** receives notices from an external payment provider.

A `payment.succeeded` message can grant a user access to a course. If Enrollment Service relies solely on trusting a `payments` topic, any producer with write access to that topic can grant unpaid course access.

### Boundaries to Question

| Boundary | Threat | Defenses |
|---|---|---|
| Internet → webhook | Provider impersonation; replaying old webhooks | Verify provider signature/MAC, timestamp/ID, permissions, and transaction state |
| Client → API gateway | Spoofed headers, tampered body, algorithm forcing | TLS, client auth, schema validation, signature binding to request |
| Gateway → microservice | Misconfigured gateway or spoofed identity headers | Inter-service mTLS/identity, trust only explicitly authenticated gateway metadata |
| Producer → broker | Compromised producer, overly broad topic ACLs | Service identity, tight ACLs, publish limits, message verification |
| Broker → consumer | Message tampering/replay in queue or DLQ | Consumer MAC/signature check, anti-replay/idempotency |
| Tenant A → tenant B | Valid event attached to wrong tenant | Sign tenant/context and verify resource authorization independently |
| KMS/secret store → service | Key leaks, uncontrolled shared keys across services | Least privilege, per-env and per-sender keys, rotation, audits |
| Log/DLQ → operators | Exposure of sensitive messages or proofs | Log data minimization, encryption and TTLs, access controls |

### What an Attacker Can Control

1. Entire HTTP body, headers, and query parameters of public requests.
2. A legacy client or secondary service already compromised, without keys to sign for the primary service.
3. Copies of previously valid messages, including timestamps, signatures, and message IDs.
4. Queues holding failed messages, if DLQ read/write permissions are unguarded.
5. Network behavior: delays, reordering, duplication, disconnects.
6. A proxy or webhook forwarder handling content before the consumer.

Designs must distinguish **attackers without keys** from **attackers who compromised a key-holding service**. MACs/signatures block external forgery, yet if a key holder is compromised, you need permission limits, anomaly detection, and key revocation.

## 4. Trust Model: Who Verifies What?

A message authentication design asks four sequential questions:

1. **Origin:** Which key or session identity produced valid proof?
2. **Scope:** Is that identity permitted to emit this event/action for this resource and tenant?
3. **Data:** Which exact bytes and metadata are protected?
4. **Timing:** Is the message still valid, un-replayed, and not already successfully processed?

For example, a validly signed message from `notification-service` must still **never be allowed** to emit `payment.succeeded` if policy grants only `payment-service` that event type.

Never configure `"all services in the cluster trust each other."` An internal network is a deployment boundary, not authorization proof. A process in the same VPC has no inherent right to emit financial events or modify user data.

## 5. Choosing MAC, Digital Signatures, or Transport Authentication?

| Option | Properties | Best fit | Limitations |
|---|---|---|---|
| **HMAC** with shared secret | Any key holder can create/verify MACs | Two-party webhooks, producer-consumer with clear trust | Verifiers holding the key can also forge MACs; hard to attribute across many key sharers |
| **Digital signatures** (e.g., Ed25519/ECDSA per policy) | Private key signs; public key verifies | Multiple consumers, distinct producers, broadly distributed proof | Must manage public-key identity, key IDs, algorithms, revocation |
| **mTLS** | Mutual TLS connection authentication | Direct service-to-service, service mesh | Authenticates channel peers; does not automatically protect multi-hop brokered events |
| **AEAD** | Authenticated encryption of content + associated data | Payloads needing message-level confidentiality and integrity | Requires proper nonces, key management, anti-replay, and separate authorization |
| **JWT/JWS** | Signed or MAC'd claims/payload per secure config | Tokens with issuer, audience, subject, TTL, and structured claims | Does not solve replay/idempotency alone; verifiers must restrict algorithms, issuer, audience, and keys |
| **Hash/digest** | Byte comparison against expected value | Checking files/artifacts when digest source is trusted | Does not identify sender if digest is unauthenticated |

Never roll your own MAC/signature algorithm. Use maintained cryptographic libraries, configure allowed algorithms on the verifier side, and test against the chosen algorithm. For HMAC, HMAC-SHA-256 with strong random keys is standard; a homegrown `SHA256(key || body)` is not an approved substitute.

### Beware of Shared Keys

If ten services share one HMAC secret, a leak at any service allows impersonating the other nine. Issue per-sender/receiver pairs or use digital signatures where each producer holds its own private key. Key lookup must follow **verified identity and environment**, never a caller-supplied `sender` header.

### When Is mTLS Sufficient?

For direct RPC between two services in the same trust domain, mTLS plus per-service authorization and validation may meet goals. When messages sit in brokers, enter DLQs, cross teams, or run asynchronously later, message-level MACs/signatures let consumers re-verify identity and integrity without trusting every intermediary hop.

## 6. Defining the "Signed Message" With an Explicit Contract

A common mistake is signing only the `body` field while acting on other inputs: HTTP method, route, tenant, subject, resource ID, timestamp, or action headers. Attackers can keep the valid body while altering unsigned parts to change semantics.

Illustrative **message envelope**:

```json
{
  "envelopeVersion": "1",
  "messageId": "evt_9c4a0c7f...",
  "type": "payment.succeeded",
  "producer": "payment-service",
  "tenantId": "school-42",
  "resourceId": "order-1038",
  "issuedAt": "2026-12-03T03:00:00Z",
  "expiresAt": "2026-12-03T03:05:00Z",
  "schemaVersion": "2",
  "body": {
    "orderId": "order-1038",
    "amountMinor": 129000,
    "currency": "VND"
  }
}
```

This is synthetic data; message IDs, timestamps, and contents are not trustworthy by default. Signing the entire envelope in an agreed byte representation protects these fields from post-signing tampering. Still, **the receiver must verify authorization** of `producer` to emit `type` and the validity of `tenantId` and `resourceId`.

**Avoid two sources of truth:** if the signature covers `tenantId` in the body yet middleware authorizes using an unverified `X-Tenant-ID` header, attackers can swap the header to hit the wrong tenant. Decide which field is authoritative, bind it into the signature, and match it against session identity.

### Fields to Consider Signing

- Signing format version and policy-approved algorithm.
- Message ID or nonce issued under agreed rules.
- Event type, action, target resource, and tenant.
- Issuance and expiration timestamps if policy requires freshness.
- Digest of raw body bytes (when signing headers + digest) or the entire body.
- HTTP method, path, query, and host/audience for HTTP request signing.
- Schema version and event version to prevent misinterpretation.
- Sender identity when bound by a trusted signing system; never trust self-asserted senders as proof.
- Context or audience to prevent **cross-protocol replay** across webhooks, internal flows, and test/prod environments.

Not every app needs to sign every field above. Select the minimal set protecting **the decision being made**, and capture it in a compatibility contract across producers, gateways, and consumers.

## 7. Canonicalization: Agreeing on Bytes Before Computing MAC/Signatures

Two JSON strings can represent the same object with different bytes:

```json
{"amount":100,"currency":"VND"}
```

and

```json
{
  "currency": "VND",
  "amount": 100
}
```

If the sender signs raw bytes while the receiver parses and re-serializes, the MAC differs even though the app sees equivalent data. Conversely, loose canonicalization lets two components parse the same bytes differently, creating a **parser differential**.

### Three Common Approaches

1. **Sign raw bytes:** producer and verifier use exact transmitted body bytes; ideal for webhooks. Middleware must not parse and re-emit JSON before verification.
2. **Standardized canonical serialization:** both sides agree on canonical JSON or deterministic byte rules, check versions, and reject invalid inputs.
3. **Sign deterministic field encodings:** use length-prefixed/domain-separated structures or evaluated standards; avoid ambiguous string concatenation.

Avoid writing `signature = HMAC(key, JSON.stringify(parsedBody))` unless the protocol defines exact parsing/serialization/encoding rules and all components align. Watch out for Unicode normalization, `1` vs `1.0`, duplicate keys, whitespace, key ordering, newlines, and big numbers.

### Signing HTTP Requests: Raw Body or Request-Target?

When requests pass through proxies, hosts and paths may change via rewrites. Policies must choose a **stable representation** both client and verifier can reconstruct unambiguously. If binding HTTP method/path, agree on percent-encoding, duplicate query params, casing, and post-normalization paths.

A strong pattern is using a protocol-appropriate request-signing standard or configuring edge proxies to verify before rewriting, then forwarding a protected **authenticated context** to backends.

## 8. Example: Webhook With Raw-Body HMAC

Suppose provider and webhook receiver agree on:

- `X-Webhook-Key-Id`: key ID used to look up an **allowed key** for the expected provider.
- `X-Webhook-Timestamp`: issuance time as Unix seconds per contract.
- `X-Webhook-Id`: unpredictable event/nonce ID, unique within the protection window.
- `X-Webhook-Signature`: hex MAC of the defined signing string.
- Body: raw transmitted bytes, never re-serialized.

Illustrative signing rule (not a universal standard across providers):

```text
signingInput =
    "webhook-v1\n"
    + providerId + "\n"
    + timestamp + "\n"
    + messageId + "\n"
    + SHA256_HEX(rawBody)

signature = HMAC_SHA256(sharedSecret, UTF8(signingInput))
```

**Domain separation** via `webhook-v1` and provider ID prevents proofs from one protocol being replayed in another. `providerId` must come from verified endpoint/channel config, never solely from a self-asserted request field. The body digest inside `signingInput` must hash raw bytes.

### Node.js/TypeScript Pseudocode (Illustrative)

```typescript
import {
  createHash,
  createHmac,
  timingSafeEqual,
} from "node:crypto";

type VerifyInput = {
  providerId: string;      // from permitted route config
  keyId: string;           // metadata used to locate key by provider
  timestamp: string;
  messageId: string;
  signatureHex: string;
  rawBody: Buffer;         // bytes received before JSON parsing
};

function isLowercaseHexSha256Mac(value: string): boolean {
  return /^[0-9a-f]{64}$/.test(value);
}

function constantTimeMacEqual(actual: Buffer, expected: Buffer): boolean {
  return actual.length === expected.length &&
    timingSafeEqual(actual, expected);
}

function verifyHmac(
  input: VerifyInput,
  secret: Buffer,           // loaded from secret manager by key ID/owner
  nowSeconds: number,
): boolean {
  // Format, size, and rate limits must be enforced externally.
  if (!/^[0-9]{10,12}$/.test(input.timestamp)) return false;
  if (!/^[A-Za-z0-9_-]{10,128}$/.test(input.messageId)) return false;
  if (!isLowercaseHexSha256Mac(input.signatureHex)) return false;

  const issuedAt = Number(input.timestamp);
  if (!Number.isSafeInteger(issuedAt)) return false;
  if (Math.abs(nowSeconds - issuedAt) > 300) return false; // e.g., 5 minutes

  const bodyDigest = createHash("sha256")
    .update(input.rawBody)
    .digest("hex");

  const canonical = [
    "webhook-v1",
    input.providerId,
    input.timestamp,
    input.messageId,
    bodyDigest,
  ].join("\n");

  const expected = createHmac("sha256", secret)
    .update(canonical, "utf8")
    .digest();
  const actual = Buffer.from(input.signatureHex, "hex");

  return constantTimeMacEqual(actual, expected);
}

// After MAC succeeds:
// 1. Check keyId belongs to permitted provider and key is active.
// 2. Check messageId via stateful anti-replay store.
// 3. Parse schema and authorize event/tenant/resource.
// 4. Process idempotently in a transaction; ACK only per rules.
```

In production, select keys using a **per-provider allowlist** and key ID—never query arbitrary keys from untrusted parameters. Also enforce body/header size caps, rate limits, anti-replay, retries, and consistent error handling.

MAC comparison must use an appropriate constant-time equality function after strictly validating length/encoding and rejecting malformed formats. Early rejection for invalid headers is fine, yet never let public responses leak key ID details or account existence.

### Why Is Checking MAC Alone Not Enough?

An old webhook with a valid MAC can still be replayed to generate duplicate invoices or grant permissions twice. A MAC proves bytes were unaltered post-signing, **not that the message is unprocessed**. Therefore, combine it with freshness, replay protection, and business idempotency.

## 9. Replay, Timestamps, Nonces, and Idempotency

### What Is Replay?

An attacker needs no keys if they capture or copy a valid message—they simply resend it. For example, a properly signed `withdraw 100000` message replayed three times. If the receiver tracks no state, all three requests execute.

**Timestamps** bound the acceptance time window. **Nonces/message IDs** detect duplicates within a window. **Idempotency** ensures legitimate retries do not repeat side effects.

### Designing Anti-Replay

| Control | Role | Notes |
|---|---|---|
| Signed timestamp | Bounds acceptance window for messages | Clock skew; must be signed; insufficient alone against replays within window |
| Unique nonce | Detects previously seen requests/events | Stored with TTL, namespaced by sender/tenant; atomic check |
| Message ID | Key for deduplication and audits | Attackers must not swap IDs while keeping signatures valid |
| Transaction/idempotency key | Returns prior outcome or skips duplicate effects | Bind key to payload digest and operation type |
| Sequence/version | Blocks backward or out-of-order state writes | Suited for state mutations; guard against races and out-of-order arrivals |
| Contract TTL | Limits validity duration | Never use unbounded TTLs for sensitive events |

Never store nonces only in per-process memory: load balancers route retries to other instances. Use a shared state store with **insert-if-absent** semantics or concurrency-safe equivalents.

### Replay and Legitimate Retry Are Not the Same

A webhook provider may resend an event after consumer timeouts. If your system rejects every duplicate with `500`, the provider keeps retrying. Define explicit contract rules:

- **Unseen message ID:** verify MAC, persist processing record, and execute.
- **Already succeeded with matching payload digest:** return ACK/idempotent response without re-running side effects.
- **In progress:** wait or return a controlled retry state; never spawn parallel execution.
- **Duplicate message ID with differing payload digest:** reject and alert on potential attack or provider bug.
- **Past TTL yet with saved success outcome:** may return idempotent result per policy without reopening execution.
- **Replay store unreachable:** fail safely for sensitive actions; never process blindly hoping to deduplicate later.

### Illustrative Transaction Sequence

```mermaid
sequenceDiagram
  participant P as Producer
  participant V as Verifier
  participant D as Dedupe store
  participant B as Business transaction
  P->>V: Event + signature + timestamp + ID
  V->>V: Verify signature, identity, TTL, schema
  V->>D: Reserve (sender, message ID, payload digest)
  alt New ID
    D-->>V: Reserved
    V->>B: Authorize and process atomically/idempotently
    B-->>V: Business result
    V->>D: Mark completed / outbox
    V-->>P: ACK
  else Already processed matching payload
    D-->>V: Completed + stored outcome
    V-->>P: Prior ACK, do not re-run
  else Duplicate ID differing payload
    D-->>V: Conflict
    V-->>P: Reject + audit
  end
```

In real systems, "reserve" and business effects need crash-consistent strategies: shared DB transactions, outbox/inbox, or controlled compensations. If a consumer crashes post-side-effect yet before marking complete, retries can repeat actions if markers were only ephemeral.

## 10. Event Design With Message Brokers

Brokers provide transport, storage, and sometimes producer-to-broker ACLs. Never treat a message's presence in a topic as proof of trusted contents.

### Four Defensive Layers

1. **Producer identity:** producers authenticate to the broker and can write only to permitted topics.
2. **Message-level proof:** MAC/signature binds the event to producer and content if consumers do not trust all intermediate hops.
3. **Consumer authorization:** consumers verify the identity is allowed to emit this event type/tenant/resource.
4. **Idempotent processing:** consumers handle duplicates, reordering, DLQs/retries with explicit rules.

**At-least-once semantics:** many brokers/consumers deliver at least once and may duplicate. Platform-advertised **exactly-once** features typically have narrow scopes and assumptions; they do not make external side effects automatically execute once. Business workflows still require idempotency.

### Keys and Identities in Event Streams

- Per-producer or per-trust-domain signing keys; prevent one producer from signing for another.
- `kid` headers select keys only from an **allowed set**, never arbitrary URLs to download JWKs/secrets.
- Events forwarded by relays should specify **originating sender** versus **intermediary**. Preserve original signatures and add forwarder attestations rather than turning the forwarder into the transaction originator.
- If brokers add transport metadata (offset, partition, retry count), define which fields are signed versus transport-only. Do not let changing offsets break signatures protecting business fields.
- DLQs require matching read/write controls, re-verification, and anti-replay on replay.

### Message Schemas and Semantic Validation

After verifying signatures/MACs, perform **bounded parsing** and versioned schema validation. Reject unexpected fields capable of altering behavior or causing misinterpretation (per compatibility contract). Check:

- Are `type` and `schemaVersion` supported?
- Does `resourceId` belong to the stated `tenantId`?
- Is `producer` authorized to emit this event type in this tenant?
- Does current business state allow the transition?
- Are numbers, currencies, and timezones interpreted consistently?
- Is the event out of order or already cancelled/revoked?

A valid signature does not make `amount=-99999` valid business data.

## 11. Key Lifecycle and Trust Roots

Without sound key management, MACs/signatures become mere checkbox theater. Designs must define who generates, stores, signs with, rotates, and revokes keys.

### HMAC Shared Secrets

- Generate strong random keys via cryptographic RNGs; never use human passwords as HMAC secrets.
- Store in secret managers/KMS or equivalent controls; bound IAM and audit users/services accessing them.
- Isolate keys across `dev`, `staging`, and `production`; consider separating by provider/tenant/sender at scale.
- Distribute keys over protected channels; never hardcode into repos, container images, CI logs, or public configs.
- During rotation, allow multiple valid `kid`s within a **bounded overlap window**; immediately cease accepting keys revoked due to incidents.
- Retain key ID history and status long enough to verify events per policy; avoid keeping secrets past business necessity.

### Digital Signatures

- Private keys belong to producer/signing services with least privilege; public keys distribute over trusted channels.
- Verifiers pin approved trust roots and identities; never fetch public keys from attacker-controlled URLs.
- Validate algorithm metadata against a fixed allowlist to avoid algorithm confusion or accepting `none`.
- Define policies for certificate/JWKS caching, expiration, key replacement, compromise, and invalidation.
- For long-term verifiability, define timestamp proofs, trust-root lifecycles, and revocation status.

### Decision Matrix

| Incident | Impact | Response |
|---|---|---|
| One producer's HMAC secret leaked | Attacker can forge messages for that producer | Revoke/rotate, investigate events by key ID, narrow permissions |
| Signer's private key leaked | Attacker can forge signatures under that identity | Revoke signer/cert, replace key, re-evaluate sensitive messages |
| JWKS endpoint unreachable | Verifier cannot fetch new keys | Use cached keys per bounded TTL/policy or reject new messages |
| Unknown Key ID | No basis for verification | DENY and record appropriate reason code |
| Old key expired yet needed for audits | Should not necessarily allow processing old events | Separate historical evidence verification from active execution rights |
| Clock skew | Can reject valid messages or widen replay windows | NTP, bounded skew tolerance, monitoring, and alerts |

## 12. Authorization at Consumption: Proof Is Not Permission

After verifying a MAC/signature, the consumer must evaluate **verified identity** against **action permissions**. Decisions typically depend on sender, event type, tenant, resource, environment, and business state.

Illustrative policy example:

```yaml
policyId: enrollment-events-prod-v1
trustedSenders:
  payment-service:
    eventTypes:
      - payment.succeeded
      - payment.refunded
    tenants:
      - school-42
    audience: enrollment-service
requiredProof:
  kind: asymmetric-signature
  algorithmAllowlist:
    - Ed25519
  requireKeyTrustRoot: true
  requireSubjectBinding: true
freshness:
  maxClockSkewSeconds: 300
  requireMessageId: true
  requireSharedReplayState: true
onMissingOrInvalidProof: DENY
```

This is synthetic syntax to illustrate decisions, not a drop-in configuration for a specific product.

Server-side rules to enforce:

- If a key is bound to `payment-service`, a self-asserted `producer=admin-service` header cannot switch identities.
- If a message binds tenant `school-42`, recipient and target permissions must belong to that same verified tenant.
- Valid messages from `test` environments must never write to `production` data.
- A `payment.succeeded` webhook does not prove settlement on its own; applications may need to reconcile transaction ID/state against providers or trusted ledgers depending on risk.
- If a service is compromised, per-event-type and per-tenant emit policies limit blast radius.

## 13. Layered Defense in Distributed Systems

Rather than relying on one cryptographic primitive, combine layers along trust boundaries:

```mermaid
flowchart TD
    A["External event / internal producer"] --> B["Ingress: TLS/mTLS, rate limit, size limit"]
    B --> C["Verify message MAC/signature + allowed key"]
    C --> D{"Proof valid + fresh?"}
    D -->|No| X["Reject / quarantine / audit"]
    D -->|Yes| E["Schema + domain authorization"]
    E --> F{"Action, tenant, state allowed?"}
    F -->|No| X
    F -->|Yes| G["Atomic dedupe / replay protection"]
    G --> H["Idempotent business transaction"]
    H --> I["Outbox / ACK / security telemetry"]
```

### Layer 1 — Channel

Use TLS/mTLS, broker permissions, and network policies. Protect connections and shrink exposure; never treat internal networks as implicitly trusted.

### Layer 2 — Message Proof

Verify MAC/signature over real bytes using approved trust roots and key IDs. If messages traverse multiple hops or queues, ensure proof remains verifiable at the final consumer.

### Layer 3 — Semantic Authorization

Check that the authenticated sender is authorized to emit this message type and affect this tenant/resource. Never confuse authentication with authorization.

### Layer 4 — State and Freshness

Verify events are not stale, improperly replayed, out of version, or out of order before mutating state. Allow valid retries via idempotency.

### Layer 5 — Operational Controls

Auditing, anomaly alerting, key rotation, policy checks, operator permissions, and incident response.

**Defense in depth** does not mean repeating pointless checks. Each layer must address an independent risk or contain fallout when an earlier layer fails.

## 14. Common Implementation Mistakes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Sending `SHA256(body)` alongside payload | Attacker alters both body and digest | Use MAC/signature and trust root; use hashes only against trusted expected digests |
| Comparing signatures with ordinary string equality | Can introduce timing side channels under suitable conditions | Compare valid bytes using library constant-time equality |
| Verifying JSON after divergent parse/serialize | Byte mismatch, auth failures, or parser differentials | Verify raw bytes or standardized consistent canonicalization |
| Treating `kid` as an arbitrary public-key URL | Attacker supplies their own key | Look up Key ID strictly within allowed trust-root sets |
| Accepting any algorithm from headers | Algorithm confusion, downgrade | Fixed allowlist bound to key/issuer; reject `none` |
| Signing body only, omitting tenant/action | Metadata altered to change semantics | Sign/bind all decision-critical fields |
| Checking signature while skipping TTL/nonce | Valid messages replayed | Stateful anti-replay, idempotency |
| Trusting messages because they're in internal queue | Producer or broker compromised | ACLs, consumer-side proof, per-event-type permissions |
| One key for all producers/tenants | Single leak impacts everything | Key separation and least privilege |
| Logging raw tokens or signature secrets | Secret leaks, replay while events remain valid | Minimize telemetry, redact, control log access and TTL |
| Skipping verification on KMS errors | Security bypass during outages | Fail securely; pre-defined cache/offline policies |
| Verifying only at gateway while backend trusts any header | Another party spoofs `X-Verified-User` | Protect internal connections and authenticated context |

### Special Bug Case: Divergent Parsing

Suppose a signature protects JSON with duplicate keys:

```json
{"amount":100, "amount":100000}
```

One parser picks the first value while another picks the last. Even though the signature matches the bytes, components **interpret different meanings**. Enforce strict parsing rules, reject duplicate keys when contracts require, and fix encoding and schema rules upfront. Never validate with parser A and execute with parser B without proving identical interpretation.

## 15. Error Behavior and Fail-Secure Policies

When proof is missing or unverifiable, the default action for sensitive tasks is **do not execute business mutations**. Simultaneously design resilience to avoid prolonged denial of service.

| Case | Recommended behavior | Operational notes |
|---|---|---|
| Missing required signature | DENY | Never "let through because source IP is in VPC" |
| Invalid MAC/signature | DENY, record reason code | Never return key contents or verification internals to clients |
| Expired timestamp | DENY or re-verification refresh flow | Never accept indefinitely due to clock skew |
| Already-processed Message ID | Return idempotent ACK if payload matches | Avoid duplicate business effects |
| Duplicate Message ID, differing body | DENY, alert | Potential tampered replay or producer bug |
| Unknown/revoked key | DENY | Support rotation scripts and valid overlap windows |
| KMS/secret store transient error | Use approved protected key cache or deny | Never skip proof verification |
| Replay store disconnected | Pause sensitive event processing, retry on recovery | Never assume events are new |
| Broker duplicates or reorders | Idempotency/version checks | Never assume all messages arrive once |
| Authenticated payload yet unauthorized | DENY and audit | Authentication does not grant authorization |
| Suspected private/shared key compromise | Revoke, isolate, review events, reissue | Prevent forged proofs from leaked keys |

Failures **must never escalate privileges**. For example, if a broker breaks and an admin must replay a DLQ, the admin must not edit events while keeping old signatures or skip integrity checks just because it's an emergency. Any needed break-glass process requires explicit authorization, scope, expiry, and auditing.

## 16. Observability, Auditing, and Testing

### Safe Logging

A system may log:

- Message ID, event type, verified tenant/producer, key ID or certificate identity (never private keys).
- Reason codes such as `INVALID_SIGNATURE`, `EXPIRED`, `REPLAY_CONFLICT`, `UNAUTHORIZED_EVENT`, `SCHEMA_INVALID`.
- Policy version, retry count, processing/idempotency status, trace ID, and business outcome.
- Timestamp, node/consumer group, and processing latency to detect incidents.

Minimize personal data in logs; never record HMAC keys, access tokens, raw `Authorization` headers, cookies, secrets, sensitive payment details, or unnecessary payloads. Message IDs and key IDs also need context-appropriate access controls.

### Metrics to Track

| Group | Metric | Interpretation |
|---|---|---|
| Signature/MAC | Verify failure rate by producer and version | Integration bugs, leaked keys, spoofing, parser mismatches |
| Replay | Duplicate IDs, payload digest conflicts | Legitimate retries or exploitation attempts |
| Authorization | Signature-valid messages blocked by permissions | Policy mismatch or overreaching producer |
| Keys | Traffic by key ID and age; revoked key IDs still seen | Migration/rotation monitoring |
| Broker | Retries, DLQ, out-of-order, consumer lag | Risk of duplicate or delayed processing |
| Business | Actual duplicate operations and commit latency | Measuring idempotency effectiveness |
| Availability | Verification latency, dependency errors, backlog count | Detecting bottlenecks and overly aggressive fail-closed configs |

Metrics must be evaluated against sample size and context; high signature failures can stem from key-sync bugs rather than necessarily indicating attacks.

### Mandatory Test Suite

1. Valid messages with proper keys, permissions, timestamps, schemas, and IDs process exactly once.
2. Modifying any single byte of the body or signed metadata causes verification to fail.
3. Valid signatures from producer A cannot spoof producer B; `staging` cannot write to `production`.
4. Changing tenant/resource/action outside signed regions is caught at the authorization boundary; ideally exclude no decision-critical fields from signing.
5. Malformed, expired, or far-future timestamps are denied per policy.
6. Replays within window, concurrent duplicate requests with same ID, and same ID with differing body behave consistently.
7. Producer retries post-timeout do not duplicate side effects; crashes post-DB-commit pre-ACK handle idempotently.
8. Swapping order of `payment.succeeded` and `payment.refunded` still respects order state/version.
9. Unknown key IDs, revoked keys, disallowed algorithms, and KMS failures create no bypasses.
10. JSON with duplicate keys, bad UTF-8, oversized payloads, invalid numbers, and unknown schema versions fail safely.
11. Gateway path/query rewrites do not bypass or alter signing policy interpretation.
12. Events sent to DLQ and replayed via another broker still undergo identical proof/authorization checks.
13. Logs, traces, and exception handlers leak no secrets or sensitive payloads.
14. Both key-updated consumers and stale-cache consumers comply with revocation policy within the designed window.

When testing, use test keys and synthetic data; never expose production secrets. Alongside unit tests, run integration tests from real producers to consumers across brokers/gateways to expose alterations caused by proxies, encoding, or middleware.

## 17. Case Study: Payment Webhook Unlocking Course Access

### Context

A payment gateway sends `payment.completed` webhooks to an online learning app. The webhook contains order ID, total amount, and user ID. The app's API gateway pushes messages onto a queue; an enrollment worker consumes events and unlocks courses.

An initial design had four flaws:

- Gateway only checked webhook source IP, skipping MAC/signatures.
- Worker trusted every message in the `payment-events` queue.
- Event IDs were not persisted; provider retries re-unlocked courses and sent multiple emails.
- Worker read tenant from an unprotected internal header.

### Tasks

1. Map the event flow and list trust boundaries at each hop.
2. Specify identities authorized to emit `payment.completed`, fields to sign, and freshness bounds.
3. Design raw-body + signature verification and handling of authenticated headers when Gateway enqueues.
4. Design an event envelope with tenant, order ID, event ID, provider ID, timestamp, and schema version; bind authorization fields.
5. Build an idempotent transaction so courses are not unlocked twice despite provider retries or broker redeliveries.
6. Analyze what happens if the worker crashes after writing course access yet before ACK.
7. Define policies for bad signatures, duplicate IDs with differing payloads, expired replays, provider key rotations, or Gateway verification outages.

### Reference Solution Direction

```mermaid
flowchart LR
  P["Payment provider"] -->|Signed webhook| G["Webhook gateway"]
  G --> V["Verify signature + policy + time"]
  V -->|DENY| Q["Reject + audit"]
  V -->|Valid| M["Signed internal event / authenticated context"]
  M --> B["Broker with producer ACL"]
  B --> C["Enrollment consumer"]
  C --> E["Validate proof/context + tenant + order"]
  E --> D["Dedupe transaction + state check"]
  D --> U["Grant course access + outbox notification"]
```

You can pick between two explicit architectures:

- **End-to-end proof:** the worker re-verifies the provider's signature over the exact raw payload stored in the message; the gateway never alters signed payloads. If adding internal metadata, use a separate internal envelope/proof.
- **Trusted gateway termination:** the gateway verifies the provider, then emits a **new** internal event signed by the gateway and accepted by queue/consumer per ACL + policy. Consumers must understand what this proof certifies rather than mistaking the gateway's signature for the provider's. The gateway becomes a high-value trust boundary requiring strict protection.

Enrollment worker still reconciles order ID, tenant, and payment status against trusted business records—never granting access solely because an event bears a signature.

**Crash analysis:** if access was persisted yet ACK failed, retries must find the completed event and return ACK without resending emails or re-granting access. Typically, pair a uniquely keyed inbox/dedupe table inside the access-granting transaction with an outbox for notifications.

### Minimal State Storage Suggestion

```text
ProcessedEvent
  verified_sender_id       // verified identity, never copied raw from body
  message_id               // unique within sender scope
  payload_digest           // SHA-256 of verified bytes
  tenant_id
  effect_key               // e.g., order_id + enrollment_operation
  processing_state         // reserved, completed, rejected
  resulting_business_id
  first_seen_at
  completed_at
  retention_until
```

Place a unique constraint on `(verified_sender_id, message_id)` and an independent business constraint on `effect_key`. Establish atomicity between event state and side effects; retain anti-replay records matching retry lifespans/bounds. Never purge dedupe records early if producers may still retry the same event after TTL.

## 18. Pre-Deployment Architecture Review Checklist

- [ ] Identified who can emit messages and which actions messages trigger.
- [ ] Mapped trust boundaries across clients, API gateways, brokers, consumers, and secret stores.
- [ ] Clear understanding of proof mechanisms used (HMAC, signatures, mTLS, or combined) and each layer's limits.
- [ ] Sign/MAC exact raw bytes or strictly defined canonical formats with consistent encoding.
- [ ] Protect decision-critical fields: event type, tenant, resource, audience, and method/path as needed.
- [ ] Never trust sender, key URL, algorithm, or tenant merely from self-asserted headers.
- [ ] Look up Key IDs only in allowlists; separate keys per sender/environment and support revocation.
- [ ] Timestamps, nonces, TTLs, replay stores, and idempotency handle legitimate retries cleanly.
- [ ] Concurrency, crashes, out-of-order arrivals, DLQs, and redeliveries create no duplicate side effects.
- [ ] Consumers verify authorization and schemas after authenticating identity.
- [ ] Verifier/KMS/replay-store failures never open paths to skip checks.
- [ ] Sufficient logging/telemetry for auditing without leaking secrets or sensitive payloads.
- [ ] Tested invalid signatures, tampered metadata, replays, key rotation, and parser differentials.
- [ ] Incident response plan exists for compromised senders or signers.
- [ ] Tested end-to-end pre-production from producer to side effects and ACK/notifications.

## 19. Key Takeaways

**Message authenticity and integrity ensure receivers know messages truly come from the authenticated origin with intact content and critical context.** Designing securely in distributed systems combines cryptographic proof with authorization, freshness, replay protection, idempotency, and key management. When messages cross multiple trust boundaries, verifiers must validate the executing subject, restrict sender privileges, and handle errors fail-safely. Properly signing messages is the starting point; only full lifecycle control prevents forged or unintended duplicate actions.
