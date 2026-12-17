# Replay Protection in Messages

## Learning objectives

After this lesson, you can:

1. Explain a **replay attack** against an authenticated message, distinguishing it from signature forgery, eavesdropping, legitimate retry duplicates, and out-of-order processing.
2. Describe why **TLS, mTLS, HMAC, digital signatures, and encryption** do not automatically guarantee a message is **accepted and causes side effects only once**.
3. Design **freshness** mechanisms using timestamps, nonces, message IDs, sequences/epochs, expirations, challenges, or transaction IDs suited to each protocol.
4. Bind authentication evidence to **sender, audience, tenant, action, endpoint, content, and context** to prevent shifting a valid message across domains.
5. Use **atomic anti-replay stores**, durable inboxes, idempotency keys, transactions, and outboxes to avoid duplicate side effects in asynchronous systems.
6. Choose fail-secure modes when caches/Redis, brokers, policy services, clocks, or networks fail; handle key rotation, multi-region setups, and retries properly.
7. Build a test matrix covering negative results, side effects, and post-restart/failover evidence; write an ADR for a message security architecture before deployment.

## 1. A validly signed message can still be an attack

Suppose a billing system receives a webhook:

```http
POST /webhooks/payments HTTP/1.1
Host: billing.example.test
Content-Type: application/json
X-Sender-Id: payment-partner
X-Message-Id: evt-9234
X-Issued-At: 1800000000
X-Signature: <HMAC-signature>

{"invoice_id":"inv-42","event":"payment.succeeded","amount_minor":250000}
```

The partner genuinely emitted this message and the system verifies the HMAC successfully. An attacker or a component with read access to traffic, logs, or message queues **does not need the HMAC secret** if it can obtain a complete copy of the message and resend it over an accepted path.

If the handler executes:

```python
if verify_hmac(request):
    credit_customer_balance(request.json["amount_minor"])
```

then **the exact same valid message can credit the balance multiple times**, even though the HMAC was never broken. Another attacker could submit tenant A's signed message to tenant B's endpoint or use a webhook signature to trigger an admin operation if the protocol fails to bind audience, action, and resource.

A **replay attack** is the **retransmission of previously valid protocol data**, or a copy of an already-authenticated message, at an unauthorized time or context to repeat or alter its effects. The copy does not need any content modification.

> **Core invariant:** A message with valid provenance/integrity may cause effects **only within the right scope and validity window**, according to the **authorized count and business semantics**. Never equate "valid signature" with "first-time use."

Replay protection belongs to **Secure communication** and supports secure design principles: trust boundaries, deny by default, complete mediation, least privilege, defense in depth, attack surface reduction, and fail-secure error handling.

## 2. Concepts that must be separated

| Concept | Question it answers | What it does **not** guarantee on its own |
|---|---|---|
| **Authentication** | Which verified principal sent the message? | That the message was never sent before |
| **Integrity / HMAC / signature** | Was protected content tampered with, and was it signed by an allowed key? | Freshness, right resource, or single processing |
| **TLS/mTLS** | Who is the connected peer, and is the transit channel protected? | That a copy taken from logs/queues won't be resent on a new connection |
| **Timestamp / expiration** | Is the message within an acceptable time window? | That it isn't replayed **multiple times inside that window** |
| **Nonce** | A one-time value distinguishing a delivery | Useless if the verifier forgets it has already seen the nonce |
| **Message/event ID** | Which logical event or delivery is this? | Does not distinguish two business ops if IDs are misgenerated or swapped |
| **Sequence number / epoch** | Where does the message sit in an ordered stream? | Safe across multi-producer, multi-partition systems without scoping |
| **Replay cache / nonce ledger** | Has the value already been accepted in the window? | Exactly-once side effects across crashes if state is ephemeral |
| **Idempotency** | Does re-executing the same command cause extra effects? | Cryptographic validity or authorization of the command |
| **Durable inbox** | Which events were received/processed/completed and with what outcome? | Automatic signature verification or sender authorization |
| **Transactional outbox** | Are state changes and event intent in one durable transaction? | That downstream never receives duplicates |
| **AEAD nonce / IV** | Did each encryption under a key/algorithm use a proper nonce? | That the application message isn't reprocessed post-decryption |

### 2.1. Replay is not forgery

In **forgery**, an attacker creates or alters a message to look valid; HMAC/signatures defend against this when keys and protocols are handled properly. In **replay**, the message is **an exact original** already carrying a valid HMAC/signature. Therefore, replay resistance requires **state, time, ordering, or challenges** alongside cryptography.

### 2.2. Malicious replay vs. legitimate duplicate delivery

Brokers commonly provide **at-least-once** delivery, so a consumer can receive the same message multiple times due to retries, timeouts, or lost ACKs. Not every duplicate delivery comes from an attacker.

Design must distinguish:

- **Message failing authentication, audience, or expiration:** reject at the security boundary.
- **Valid message already completed:** do not repeat effects; return the prior outcome or ACK the duplicate.
- **Valid message currently processing:** disallow unauthorized parallel runs; manage leases/locks/processing states.
- **Valid message retried after crash before commit:** allow safe recovery via transactions/inbox.
- **A new request with a new business ID but identical content:** business authorization and policy decide; do not automatically conflate with a network duplicate.

If you merely record a nonce in Redis and reject every subsequent arrival, the system can **lose tasks** if it crashes between saving the nonce and updating the DB. Replay defense and idempotent processing must be designed as **two related layers with distinct goals**.

## 3. Threat model: where does replay happen?

```mermaid
flowchart LR
    P["Partner signed message"] --> EDGE["HTTPS webhook endpoint"]
    EDGE --> Q[("Ingress / queue")]
    Q --> W["Worker"]
    W --> DB[("Billing database")]
    EDGE -. "Trace/log raw message" .-> L[("Logs / diagnostic")]
    L -. "Read and retransmit" .-> A["Attacker or compromised worker"]
    A -->|"Replay via endpoint"| EDGE
    A -->|"Replay directly to queue if permitted"| Q
```

Boundaries:

1. **Partner → public endpoint:** network/path actors, proxies, log systems, or clients may hold copies of messages.
2. **Gateway → backend:** if the backend trusts unprotected `X-Verified=true` headers, attackers can bypass verification or replay internally.
3. **Endpoint → broker:** message queues and dead-letter queues can be readable/replayable for days.
4. **Broker → worker:** messages can be redelivered or reordered.
5. **Worker → DB/payment provider:** side effects may commit even when ACKs/responses are lost.
6. **Control plane → data plane:** replaying an older signed config can re-enable weak routes/permissions.
7. **Multi-region/failover:** rolled-back nonce ledgers or inboxes, replication lag, or split-brain can admit old messages again.

### 3.1. Assets to protect

- Balances, invoices, payment approvals, and certificates/receipts.
- IAM privileges, role assignments, policies, tokens/certificates, and user sessions.
- Email/SMS jobs, report exports, webhook triggers, and payment partner integrations.
- Gateway routes/configs and control-plane commands.
- Audit records, job execution states, transactions/outboxes, and replay ledgers.
- HMAC secrets, public-key trust stores, signer identities, and time configurations.

### 3.2. Attacker goals

- Repeat a profitable action: refunds, top-ups, coupons, transfer commands.
- Shift a valid tenant A message to tenant B (**cross-context replay**).
- Replay an old privilege grant after revocation (**rollback/replay**).
- Resend an old webhook to force illegal state-machine transitions.
- Cause **DoS** with floods of fake messages/nonces exhausting caches, logs, KMS, or DBs.
- Exploit race conditions where two workers process one event before duplicate marking.
- Exploit cache outages to push the system into **allow-on-error** mode.

**Assumption:** the attacker may hold a copy of a valid message **without necessarily knowing the signing secret**. If the signing secret leaks, the attacker can mint fresh cryptographically valid messages; replay defense alone does not solve **key compromise**.

## 4. Why do TLS and HMAC not stop replay automatically?

### TLS

TLS 1.2/1.3 protects the record layer with sequences/nonces and authentication to prevent modifying or replaying records within that TLS session. However, when an attacker obtains **a signed HTTP webhook from logs**, they can open a **brand-new valid TLS connection** to the server and send the exact old body/headers. TLS protects the new channel; it has no idea the webhook was already processed yesterday.

### mTLS

mTLS verifies peer identity on the current connection. A compromised workload holding a valid client key can replay its own messages. If a system relies solely on mTLS, an application-signed request routed through a broker may still require duplicate protection after TLS termination.

### HMAC and digital signatures

Signatures prove content was signed by the private key/secret of a trusted signer, assuming sound canonicalization and key policies. They **have no clock** and cannot remember "this message was already used." To add freshness, include timestamps/nonces/sequences inside the signed input and verify them.

### Encryption and AEAD

Encryption hides payloads from eavesdroppers. A valid authenticated AEAD ciphertext can still be **decrypted multiple times** if the application skips replay checks. **AEAD nonces** satisfy cryptographic requirements per encryption; they are not application processed-event records.

### TLS 1.3 0-RTT

TLS 1.3 supports **early data/0-RTT** in some setups, carrying replay risk by protocol design. Do not process payments, permission changes, deletions, or non-idempotent actions via early data without appropriate replay policies and controls. Many systems choose **to disallow 0-RTT** on side-effecting APIs.

## 5. Define the guarantees the system actually needs

Avoid vague goals like "never see duplicate messages"; define measurable invariants.

| Use case | Replay risk | Appropriate guarantee |
|---|---|---|
| Webhook `payment.succeeded` | Recording the same payment twice | Source auth + freshness + event ID + durable idempotent ledger |
| `POST /transfer` | Creating two transfers from one request | Authorization + idempotency key per actor/transaction + transaction guards |
| Public read API | Reloading only consumes compute | Rate limits, caching, timeouts; strict replay resistance may be unnecessary |
| Role/IAM change | Replaying an old grant post-revocation | Signature + actor/action/target + expiry + revision/epoch + current policy |
| Signed gateway config | Rolling back to weak routes/auth | Verify signer/scope + durable monotonic version + controlled rollback |
| Worker queue | Redelivery, races, out-of-order | Durable inbox/leases + conditional updates + outbox |
| Login challenge | Replaying old authentication proof | Challenge nonce, expiration, and binding to session/context |
| Device command delivery | Replaying unlock or relay-on commands | Signed counter/sequence/challenge and anti-rollback state |

**Frame goals around side effects:** "A payment ID transitions from PENDING to PAID once with no duplicate ledger postings, even if the same webhook arrives 100 times, workers restart, or commits time out." That is stronger than "API returns 409 on the second request."

## 6. What must a secure message bind?

A signed or HMAC-protected message should define a concrete **security contract**:

```json
{
  "sender": "payment-partner",
  "audience": "billing-webhook-api",
  "tenant_id": "tenant-a",
  "action": "payment.confirm",
  "method": "POST",
  "path": "/webhooks/payment",
  "event_id": "evt-9234",
  "issued_at": 1800000000,
  "nonce": "qLazO1pZo5d3S7YvIc9HCHh5",
  "body_sha256": "<SHA-256 of actual body bytes>"
}
```

This is **illustrative metadata**, not a standalone message standard. In production designs, specify exact **signed bytes**, timestamp format, key ID, encoding, signed fields, and verifier matching rules.

### 6.1. Inventory of fields to protect

| Field | What it protects | Bug if omitted |
|---|---|---|
| `sender/issuer` | Identifies principal and key policy | Choosing wrong key/role for source |
| `audience` | Permitted target recipient | Message meant for API A used at API B |
| `tenant/resource scope` | Data boundary | Cross-tenant replay |
| `action`, method, path | Command semantics | Signature for GET/read used for write |
| `body digest` or body bytes | Real payload integrity | Valid metadata while body is altered |
| `issued_at` / expiry | Time-window limit | Very old events still accepted |
| `nonce` | Distinguishes a single transmission | Replaying valid HMAC inside window |
| `event_id` | Binds to business event | Fails to detect logical duplicate processing |
| `key_id` | Selects provisioned key | Key confusion or probing out-of-store roots |
| `protocol version` | Signing and parser semantics | Unintended byte reinterpretation |

**Never sign only the body and trust unprotected headers.** If tenant or action lives in unsigned headers, an attacker can keep body/HMAC intact and swap scope. If reverse proxies rewrite routes/paths, define a **canonical endpoint** agreed upon by both sides rather than trusting self-asserted `X-Forwarded-Host` as audience.

### 6.2. Canonicalization

Both parties must agree on the **exact byte sequence** signed:

- JSON can vary field ordering or whitespace while representing the same object.
- Duplicate JSON keys may be parsed differently by two parsers.
- Unicode normalization, URI encoding, repeated query params, and header casing can shift bytes.
- Proxies can alter paths or header formatting.
- Bodies can be compressed/decompressed, altering bytes between signer and verifier.

A simple approach: **sign exact raw request body bytes** along with strictly normalized protocol-defined metadata. After verifying the signature, still validate schemas and reject duplicate-field/ambiguous parses wherever data affects authorization.

### 6.3. Selecting keys from registered sources

The `key_id` field **only selects an existing key from the receiver's trusted configuration**. It must never authorize fetching secrets/public keys from a URL supplied inside the message. With multiple senders, the key store must bind `(sender, key_id, environment, purpose)` and matching policies.

**A valid signature does not prove the action is authorized.** Receivers must still check resources, tenants, event types, states, and workflows.

## 7. Timestamps: helpful, yet insufficient

A protocol might accept messages when:

```text
server_now - maximum_age <= issued_at <= server_now + future_clock_skew
```

Illustrative values:

- `maximum_age = 300 seconds`: reject messages older than 5 minutes from issuance.
- `future_clock_skew = 30 seconds`: reject timestamps too far in the future.
- Sender/receiver clocks must stay synchronized via trusted operational mechanisms.

**This window still allows repeated acceptance** without a nonce ledger or idempotency.

### 7.1. Windows and clock skew

Too short a window drops valid messages during slow networks, broker backlogs, or offline intervals. Too long widens replay exposure and nonce storage costs.

Never pick "5 minutes" blindly. Base it on:

- Sender delivery and retry SLAs.
- Measured clock latency/drift.
- Side-effect sensitivity.
- Online/offline patterns and queue retention.
- Revocation/rotation mechanisms and anti-replay state needs.

### 7.2. Clocks can jump

NTP/system clocks can drift or be altered. If a clock steps backward, an old message can look fresh. Protect time sources per threat model, monitor clock drift, and prevent low-privilege workloads from changing clocks or anti-replay epochs.

**Nonce ledgers and durable idempotency** complement timestamps rather than relying solely on clocks.

### 7.3. Ledger TTL must span the full acceptance window

If a receiver accepts messages up to `future_skew` early and `maximum_age` late relative to `issued_at`, nonces may need retention **at least** through the latest acceptable timestamp.

For example, with `maximum_age = 300` and `future_skew = 30`, a message first accepted at `issued_at - 30` remains acceptable until `issued_at + 300` — **330 seconds** total. Thus a `60-second` TTL is wrong. Code examples use `360 seconds` as an **illustrative buffer**, while production must account for cache guarantees, clocks, replication, and concrete SLAs.

## 8. Nonces and message IDs: distinct roles

### 8.1. Nonces stop replaying a single transmission

A **nonce** is a one-time value within a defined scope. Senders can generate it with a CSPRNG (e.g., `secrets.token_urlsafe()`), or use a managed counter if the protocol specifies one.

Receivers must:

1. Verify signature and basic permissions.
2. Check freshness.
3. Scope the anti-replay namespace by sender/tenant/protocol/audience.
4. Perform an atomic **set-if-not-seen** state operation.
5. Reject or classify the message when the value was already recorded.

An in-memory `set` inside one worker **cannot stop replay** across multiple Pods or restarts.

### 8.2. Event IDs stop reprocessing a business event

Partners may retry the **same event ID** with a fresh nonce/timestamp/signature. The nonce ledger allows it because it is a newly signed request, yet **the business ledger must recognize the same event** so funds are not credited twice.

Therefore separate:

```text
Nonce: prevents reusing the exact authenticated delivery.
Event ID: identifies the logical event across deliveries.
Payment ID / operation ID: preserves idempotency of the business side effect.
```

Never include `key_id` inside business idempotency keys: when a signer rotates from key A to key B, **retrying the same event ID must not turn into a new payment**.

### 8.3. Must nonces always be unpredictable?

For properly signed requests, **uniqueness** and the receiver's ability to remember seen values determine replay resistance. CSPRNG nonces minimize collisions and predictability across many protocols; counters can also fit if sender/session rules, durable state, and anti-rollback are strictly enforced.

Never confuse message nonces with **AEAD encryption nonces**. Reusing encryption nonces under certain algorithms/modes causes severe cryptographic failures even if the application replay ledger flags no duplicate.

## 9. Sequence numbers, epochs, and anti-rollback

Not every application should use timestamps/random nonces. Ordered command streams can use:

- `sequence`: monotonically increasing sender number in a stream.
- `epoch`: session/key/producer generation across restarts or leader changes.
- `stream_id`: namespace preventing two producers' sequences from colliding.
- `last_accepted_sequence`: durably protected state at the verifier.
- `window/bitmap`: allows bounded out-of-order arrivals when the protocol needs it.

```mermaid
flowchart TD
    M["Authenticated message: sender, stream, epoch, seq"] --> V{"Right identity, action, audience, signature?"}
    V -- "No" --> X["Reject"]
    V -- "Yes" --> S{"Epoch/sequence valid per policy?"}
    S -- "Old/duplicate/out of window" --> X
    S -- "Valid" --> C["Commit sequence state and side effect per contract"]
    C --> A["ACK outcome / audit"]
```

### 9.1. When sequences work well

- Devices sending commands/telemetry with a single primary writer.
- Config streams with increasing revisions requiring downgrade resistance.
- Control protocols with clear state machines.

### 9.2. When sequences can drop legitimate messages

One global sequence across multi-partition queues can deliver `101` before `100`. If the receiver sets `last=101` and rejects `100`, valid operations are lost.

Never use a system-wide counter without strict ordering guarantees. Consider per-sender/per-partition sequences, reorder windows, processing dependencies, or event-ID idempotency.

### 9.3. Restarts and failovers

When senders or receivers restart:

- Counters must not reset to `0` under the same identity/epoch in a way permitting replay.
- New epochs must be **authenticated/authorized**, not arbitrary attacker-asserted numbers.
- Verifiers must not restore stale state snapshots and re-trust revoked configs.
- Multi-region setups must establish an authoritative state source.

## 10. HMAC webhooks: secure verification pipeline

For HMAC-SHA-256 webhooks, receivers can implement this pipeline:

```mermaid
sequenceDiagram
    participant P as Partner sender
    participant E as Webhook endpoint
    participant K as Key/identity registry
    participant N as Atomic replay ledger
    participant I as Durable inbox + business DB
    P->>E: Message + signature + timestamp + nonce + event ID
    E->>E: Enforce size limits, safely parse headers
    E->>K: Fetch key for sender/key_id from policy
    K-->>E: Key provisioned for webhook endpoint
    E->>E: HMAC + compare_digest + audience + time
    alt Invalid signature/scope/time
        E-->>P: Reject, no side effects
    else Valid authenticated delivery
        E->>N: Atomic Reserve(sender, audience, nonce)
        alt Already seen
            N-->>E: Duplicate
            E-->>P: Duplicate/no new execution
        else First verified delivery
            N-->>E: Reserved
            E->>I: Transactional event ID / business effect
            I-->>E: Completed, processing, or previous outcome
            E-->>P: ACK per contract
        end
    end
```

**The diagram separates two goals:** the nonce ledger catches the **same authenticated delivery**, while the durable inbox/business ledger stops the **same logical event from causing side effects twice**. Critical tasks must coordinate reservation and transactions so crashing between reservation and processing is handled safely.

### 10.1. Crucial verification order

1. **Rate/size limits first** so attackers cannot exhaust CPU/memory with huge payloads.
2. Parse metadata with strict schemas; disallow ambiguous multi-interpretation headers.
3. Resolve sender/key from a **registered allowlist**; never fetch HMAC secrets from attacker-supplied URLs.
4. Compute signature over specified bytes; use constant-time comparison like `hmac.compare_digest`.
5. Check issuer, audience, action, tenant, method/path, timestamp, and active/revoked key status.
6. **Only after authentication succeeds, write to the nonce ledger**, avoiding spoofed requests filling the replay store and blocking valid messages.
7. Bind the action to business state, transactions/inboxes, and resource permissions at execution time.
8. Never log full bodies/credentials/signatures; log sufficient metadata/IDs for auditing.

### 10.2. Why never reserve before signature verification?

If a system receives `nonce=N` and marks it "used" **before authenticating**, an attacker can send invalid-signature requests using observed or predicted nonces to block legitimate requests. This is **nonce poisoning**. Checking the signature prior to the ledger mitigates this, though rate limits remain necessary since HMAC verification also consumes compute.

### 10.3. What does `compare_digest` do?

`hmac.compare_digest` mitigates timing leaks when comparing signatures of matching type. It **does not** fix canonicalization bugs, wrong keys, leaked keys, missing audiences, or replay ledgers. Ensure signatures match expected format/length before comparing.

## 11. Python example: HMAC verification and anti-replay at the boundary

This example uses the Python standard library to demonstrate invariants. `RequestMessage` records model inputs after a parser has checked sizes, encoding, and eliminated duplicate/ambiguous headers or JSON keys. In production, the parser must guard the **raw request** itself; never accept a prebuilt dataclass from callers and assume trust.

### 11.1. Safe protocol and state checks

```python
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest, new as hmac_new
from json import dumps
from re import fullmatch
from threading import Lock
from typing import Protocol


MAX_BODY_BYTES = 262144
MAX_AGE_SECONDS = 300
MAX_FUTURE_SKEW_SECONDS = 30
# Buffer above the 300 + 30 second acceptance window.
REPLAY_TTL_SECONDS = 360


@dataclass(frozen=True)
class RequestMessage:
    sender: str
    key_id: str
    audience: str
    tenant_id: str
    action: str
    method: str
    path: str
    event_id: str
    nonce: str
    issued_at: int
    body: bytes
    signature_hex: str


class ReplayLedger(Protocol):
    def reserve_once(
        self, *, namespace: str, nonce: str,
        now_seconds: int, ttl_seconds: int
    ) -> bool: ...


class InMemoryLedger:
    """For illustration or single-process unit tests only.

    Not durable across restarts and not shared across Pods.
    """
    def __init__(self):
        self._seen: dict[tuple[str, str], int] = {}
        self._lock = Lock()

    def reserve_once(
        self, *, namespace: str, nonce: str,
        now_seconds: int, ttl_seconds: int
    ) -> bool:
        with self._lock:
            # Evict only genuinely expired records.
            self._seen = {
                key: expire_at
                for key, expire_at in self._seen.items()
                if expire_at > now_seconds
            }
            key = (namespace, nonce)
            if key in self._seen:
                return False
            self._seen[key] = now_seconds + ttl_seconds
            return True


def signed_payload(message: RequestMessage) -> bytes:
    # Metadata uses a protocol-defined canonical form.
    # Actual body is bound via SHA-256 of raw bytes.
    fields = {
        "protocol": "webhook-v1",
        "sender": message.sender,
        "key_id": message.key_id,
        "audience": message.audience,
        "tenant_id": message.tenant_id,
        "action": message.action,
        "method": message.method,
        "path": message.path,
        "event_id": message.event_id,
        "nonce": message.nonce,
        "issued_at": message.issued_at,
        "body_sha256": sha256(message.body).hexdigest(),
    }
    return dumps(
        fields, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True
    ).encode("ascii")


def expected_hmac(secret: bytes, message: RequestMessage) -> str:
    return hmac_new(
        secret, signed_payload(message), "sha256"
    ).hexdigest()


def verify_and_reserve(
    message: RequestMessage,
    *,
    trusted_keys: dict[tuple[str, str], bytes],
    allowed_tenants: dict[str, frozenset[str]],
    ledger: ReplayLedger,
    now_seconds: int,
    expected_audience: str,
    expected_method: str,
    expected_path: str,
    expected_action: str,
) -> bool:
    # This is a delivery security gate; business execution happens downstream.
    if not isinstance(message.body, bytes):
        return False
    if len(message.body) > MAX_BODY_BYTES:
        return False
    if type(message.issued_at) is not int:
        return False
    if type(now_seconds) is not int:
        return False

    fields = (
        message.sender, message.key_id, message.audience,
        message.tenant_id, message.action, message.method,
        message.path, message.event_id, message.nonce,
        message.signature_hex,
    )
    if not all(isinstance(value, str) for value in fields):
        return False
    if any(len(value) > 256 for value in fields):
        return False
    if fullmatch(r"[A-Za-z0-9_-]{16,128}", message.nonce) is None:
        return False
    if not message.event_id or len(message.event_id) > 128:
        return False
    if fullmatch(r"[0-9a-f]{64}", message.signature_hex) is None:
        return False

    if (
        message.audience != expected_audience
        or message.method != expected_method
        or message.path != expected_path
        or message.action != expected_action
    ):
        return False
    if message.tenant_id not in allowed_tenants.get(
        message.sender, frozenset()
    ):
        return False
    if not (
        now_seconds - MAX_AGE_SECONDS <= message.issued_at
        <= now_seconds + MAX_FUTURE_SKEW_SECONDS
    ):
        return False

    # Never accept key_id from the message as a new trust anchor.
    secret = trusted_keys.get((message.sender, message.key_id))
    if secret is None:
        return False
    expected = expected_hmac(secret, message)
    if not compare_digest(expected, message.signature_hex):
        return False

    # Exclude key_id from namespace: resending the same nonce
    # after rotation A -> B must still not count as a fresh message.
    namespace = (
        "webhook-v1:" + message.sender + ":" + message.audience
    )
    # Production needs atomic/durable operations with failure handling.
    return ledger.reserve_once(
        namespace=namespace,
        nonce=message.nonce,
        now_seconds=now_seconds,
        ttl_seconds=REPLAY_TTL_SECONDS,
    )
```

### 11.2. Key design points

**(1) Never store shared secrets in requests.** `trusted_keys` loads from trusted runtime configuration; `key_id` never creates new keys. In multi-tenant setups, protect sender–tenant mappings and issuer rights.

**(2) Bodies are signed via raw-byte digests.** Never let callers supply `body_sha256` inside the payload without the receiver recomputing it. Message integrity covers critical metadata and the actual content.

**(3) Signatures are checked before the nonce ledger.** Bad-HMAC requests cannot consume valid nonces. Hex signatures have fixed format and length verified before comparison.

**(4) Nonce ledgers are scoped by protocol/sender/audience.** Multi-tenant systems may also include tenant in namespaces where identity and policy warrant it; never let one sender's key mask another sender's events. `key_id` **does not define business identity**.

**(5) Timestamp windows are bounded on both ends.** Use server time backed by properly operated time synchronization. Timestamps are sender-signed claims, not absolute authority.

**(6) `InMemoryLedger` is for unit tests only.** It fails across crashes, failovers, multiple replicas, or rollbacks. Never use it for production payment replay protection.

**(7) `ledger.reserve_once` may raise errors.** In production, catch errors at the endpoint and **halt execution** when anti-replay state cannot be confirmed per policy. The example uses `bool` for clarity; real services need typed failures and metrics.

**(8) This function checks delivery only.** `event_id` has not yet guarded against duplicate business events. A durable inbox and data-store transaction must stop the **same event ID signed with a new nonce** from repeating side effects.

**(9) Auditing/redaction must wrap externally.** Never log raw HMAC secrets, full sensitive bodies, or bearers. Log sender, event ID, replay decision, timestamp, policy version, and correlation IDs.

**(10) Body size and input type checks are only the first layer.** HTTP servers must still bound header counts/lengths, request streaming, duplicate headers, canonical paths, content types, and JSON parsers. Signing raw bodies while parsing duplicate fields ambiguously still causes business flaws.

### 11.3. Unit tests simulating valid messages and replays

```python
from dataclasses import replace


TEST_NOW = 1800000000
TEST_SECRET = b"synthetic-education-only-hmac-secret"


def fixture():
    message = RequestMessage(
        sender="payment-partner",
        key_id="partner-key-a",
        audience="billing-webhook-api",
        tenant_id="tenant-a",
        action="payment.confirm",
        method="POST",
        path="/webhooks/payment",
        event_id="evt-9234",
        nonce="testNonce_1234567890abcDEF",
        issued_at=TEST_NOW,
        body=b'{"invoice_id":"inv-42","amount_minor":250000}',
        signature_hex="",
    )
    signed = replace(
        message, signature_hex=expected_hmac(TEST_SECRET, message)
    )
    keys = {("payment-partner", "partner-key-a"): TEST_SECRET}
    tenants = {"payment-partner": frozenset({"tenant-a"})}
    return signed, keys, tenants


def check(msg, keys, tenants, ledger, now=TEST_NOW):
    return verify_and_reserve(
        msg,
        trusted_keys=keys,
        allowed_tenants=tenants,
        ledger=ledger,
        now_seconds=now,
        expected_audience="billing-webhook-api",
        expected_method="POST",
        expected_path="/webhooks/payment",
        expected_action="payment.confirm",
    )


def test_first_valid_message_then_exact_replay():
    msg, keys, tenants = fixture()
    ledger = InMemoryLedger()
    assert check(msg, keys, tenants, ledger) is True
    assert check(msg, keys, tenants, ledger) is False


def test_tampered_body_does_not_consume_nonce():
    msg, keys, tenants = fixture()
    ledger = InMemoryLedger()
    forged = replace(msg, body=b'{"amount_minor":999999999}')
    assert check(forged, keys, tenants, ledger) is False
    # Subsequent genuine request suffers no nonce poisoning.
    assert check(msg, keys, tenants, ledger) is True


def test_wrong_audience_action_tenant_and_time_are_rejected():
    msg, keys, tenants = fixture()
    for changed in (
        replace(msg, audience="admin-api"),
        replace(msg, action="payment.refund"),
        replace(msg, tenant_id="tenant-b"),
        replace(msg, issued_at=TEST_NOW - 301),
        replace(msg, issued_at=TEST_NOW + 31),
    ):
        assert check(changed, keys, tenants, InMemoryLedger()) is False


def test_valid_resigned_message_with_new_nonce_still_needs_inbox():
    msg, keys, tenants = fixture()
    ledger = InMemoryLedger()
    assert check(msg, keys, tenants, ledger) is True
    updated = replace(
        msg, nonce="anotherNonce_12345678901234",
        signature_hex="",
    )
    resigned = replace(
        updated,
        signature_hex=expected_hmac(TEST_SECRET, updated)
    )
    # HMAC + nonce layer accepts the valid new delivery.
    assert check(resigned, keys, tenants, ledger) is True
    # Since event_id remains evt-9234, the durable inbox must prevent
    # duplicate side effects. Endpoint tests alone are insufficient.


def test_same_nonce_after_key_rotation_is_still_replay():
    msg, keys, tenants = fixture()
    ledger = InMemoryLedger()
    assert check(msg, keys, tenants, ledger) is True
    new_secret = b"synthetic-second-key-for-rotation"
    rotated = replace(
        msg, key_id="partner-key-b", signature_hex=""
    )
    rotated = replace(
        rotated,
        signature_hex=expected_hmac(new_secret, rotated)
    )
    keys[("payment-partner", "partner-key-b")] = new_secret
    assert check(rotated, keys, tenants, ledger) is False


def test_ledger_unavailable_must_not_become_allow():
    msg, keys, tenants = fixture()

    class FailingLedger:
        def reserve_once(self, **kwargs):
            raise OSError("replay store unavailable")

    try:
        check(msg, keys, tenants, FailingLedger())
        assert False, "Failure must not grant execution"
    except OSError:
        pass
    # Real endpoint must translate this error to fail-secure/no-effect.
```

**Note:** These tests are examples to study/adapt in learning environments, not executed reports. Passing unit tests do not prove Redis atomicity, HA, ACLs, clock drift, key rotation, or business transactions.

### 11.4. Semantic gaps if using only a nonce ledger

Three cases require handling:

1. **Duplicate exact delivery:** nonce already present → do not execute a second time.
2. **Same business event, new nonce:** signature and freshness pass → **durable inbox on event ID** must prevent applying business effects twice.
3. **Crash after reserve, before commit:** nonce marked used while side effects never committed → need **status/lease/transaction/recovery** to recover without opening duplicates.

For payments, never treat an in-memory `seen` set or Redis-only `SETNX` as a complete guarantee of **exactly-once business effects**.

## 12. Atomic replay stores: Redis, SQL, and practical limits

### 12.1. Redis `SET ... NX EX`

A common Redis operation:

```text
SET replay:webhook-v1:sender:audience:nonce "1" NX EX 360
```

When a Redis server executes this successfully, `NX` sets the key only if absent, and `EX` sets TTL. On **a single Redis primary**, this command is atomic. That is completely different from:

```text
if GET(nonce) == null:
    SET(nonce) = used
```

Separate `GET` then `SET` are non-atomic; two workers can both see unused and both execute.

**Never build Redis keys from unvalidated length/character strings.** For network-supplied nonces, validate formats or hash components after setting namespaces to avoid key injection, log pollution, and uneven key partitioning.

### 12.2. Redis replication and failover

An ACK from a primary **does not prove** state has durably replicated to every replica or cannot be lost on failover. Redis topology, persistence mode, replication consistency, and failover behavior must match risk. If state is lost, an old nonce could be accepted again.

For financial actions, pair with a **durable transactional business inbox/ledger** so effects never repeat even if the Redis replay cache loses state.

### 12.3. SQL unique constraints

A data store can enforce uniqueness:

```sql
CREATE TABLE message_inbox (
    sender_id       TEXT NOT NULL,
    tenant_id       TEXT NOT NULL,
    event_id        TEXT NOT NULL,
    body_digest     TEXT NOT NULL,
    status          TEXT NOT NULL,
    result_ref      TEXT,
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (sender_id, tenant_id, event_id)
);
```

**Schema invariants:**

- Primary key separates **sender/tenant/event ID**, excluding `key_id` so rotation does not create new events.
- `body_digest` detects **same event ID with different content**, refusing to treat it as a valid retry.
- `status` tracks `RECEIVED`, `PROCESSING`, `COMPLETED`, or designed recovery states.
- `result_ref` returns prior outcomes to sender retries.
- Retention ensures event IDs are not purged while old events can still arrive under protocol/business rules.

**Never trust message timestamps directly inside an approved transaction.** Verifiers check provenance and permissions first, while DB unique constraints protect business execution.

## 13. Durable inbox + business effect: stopping double processing

A business workflow with side effects should bind **claiming the event** and the **database mutation** inside one transaction, or use a state machine/lease with explicit recovery.

### 13.1. Simple transactional pattern

```sql
BEGIN;

-- 1. Record authenticated event; only one transaction claims a new event.
INSERT INTO message_inbox (
    sender_id, tenant_id, event_id, body_digest,
    status, created_at, updated_at
)
VALUES (
    :verified_sender, :verified_tenant, :event_id, :body_digest,
    'PROCESSING', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
)
ON CONFLICT (sender_id, tenant_id, event_id) DO NOTHING
RETURNING event_id;

-- If INSERT returns nothing:
--   Read existing status/digest in an appropriate transaction.
--   If digest differs -> security conflict/audit, do not execute.
--   If COMPLETED -> return prior outcome/ACK duplicate.
--   If PROCESSING -> apply retry/lease protocol, DO NOT run in parallel.
--   Never fall through to the steps below on the duplicate branch.

-- 2. Only the valid new-event branch proceeds.
UPDATE invoices
SET payment_status = 'PAID',
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant
  AND payment_status = 'PENDING'
  AND version = :expected_version
RETURNING id;

-- 3. Record audit and outbox inside the transaction.
INSERT INTO outbox_events (
    event_id, tenant_id, event_type, payload
)
VALUES (
    :event_id, :verified_tenant,
    'invoice.payment_recorded', :safe_event_payload
);

UPDATE message_inbox
SET status = 'COMPLETED',
    result_ref = :result_ref,
    updated_at = CURRENT_TIMESTAMP
WHERE sender_id = :verified_sender
  AND tenant_id = :verified_tenant
  AND event_id = :event_id;

COMMIT;
```

**This is SQL sequence pseudocode**: real implementations must check updated row counts, transaction isolation, amount/payment ID matches, business unique constraints, auditing, and conflict handling. Never run sample snippets verbatim as migrations/tests against real DBs without adapting and reviewing.

### 13.2. Key points on rollback upon failure

If the transaction rolls back before commit, both the inbox claim **and the business update** roll back, allowing controlled retries. If commit succeeds yet the response is lost, `COMPLETED` in the inbox prevents repeating side effects.

For effects **outside the DB transaction**—sending money via a partner, sending emails, writing objects, or calling external APIs—combine **outboxes, partner-side idempotency keys, reconciliation, and state machines**, because a single SQL transaction cannot span external networks.

### 13.3. Scoped exactly-once guarantees

Brokers may offer "exactly once" semantics within a bounded scope like internal read–process–write, yet **do not by default** guarantee external payment/email/API side effects happen once. Always state the exact **guarantee scope**, commit points, and failure points.

**Practical target:** delivery may be at-least-once, while **business effects maintain proven idempotency/uniqueness**.

## 14. Recoverability when messages duplicate or stay in progress

A production inbox typically needs explicit states and leases:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: validated message / durable claim
    RECEIVED --> PROCESSING: worker claim lease
    PROCESSING --> COMPLETED: business commit + outbox
    PROCESSING --> RETRYABLE: controlled failure / lease expiry
    RETRYABLE --> PROCESSING: lease re-acquired
    PROCESSING --> REJECTED: permanent policy/schema error
    COMPLETED --> COMPLETED: duplicate event => prior outcome
    REJECTED --> REJECTED: duplicate => no side effect
```

**Semantics:**

- `RECEIVED` is created in an authoritative transaction, not just in memory.
- `PROCESSING` holds a lease/version preventing two workers from running concurrently.
- `COMPLETED` returns the durable outcome or ACKs duplicates.
- `RETRYABLE` differs from `REJECTED`: transient outages differ from permanently invalid messages.
- `REJECTED` plus auditing ensures invalid messages never turn "authorized" on a subsequent retry.
- Marking an event `COMPLETED` must align accurately with real side effects.

### 14.1. Poison messages

A message repeatedly failing parsing or policy checks can trigger infinite retry loops. Classify errors, bound retries, handle dead-letter queues, quarantine, and audit. Never turn DLQ insertion into **an unverified execution path**.

### 14.2. ACK before or after commit?

If a consumer ACKs a broker **before commit**, crashes lose messages. If it ACKs **after commit**, brokers may redeliver when ACKs drop; the inbox must catch duplicates and avoid repeating side effects.

For financial operations, ACKing after suitable durable confirmation generally aids recovery, though exact semantics must align with the specific broker/provider.

## 15. Detecting cross-context replay and confused deputies

A validly signed event does not apply across every context.

Suppose two APIs share one HMAC secret:

```text
POST /webhooks/payment-confirm  -> credits funds
POST /admin/trigger-refund      -> issues refunds
```

If the signature covers only `body` and both endpoints accept that key, an attacker can try replaying a request from the first endpoint against the second if parsers/handlers accept overlapping payloads.

**Defense:** sign and verify `audience`, `method`, `canonical path`, `action`, `tenant/resource`, and `protocol version`. Webhook keys must never hold the authority of admin configuration signing keys.

### 15.1. Scoping trust domains

- Production messages must not be accepted in staging or vice versa unless policy permits.
- Tenant A cannot become tenant B by altering URLs/queries.
- Sender `partner-A` cannot emit events for `partner-B`.
- Keys signing `payment.succeeded` cannot sign `refund.approve` commands.
- A valid mTLS message from `report-worker` grants no right to alter IAM.
- Authenticated users cannot act on arbitrary invoice IDs.

### 15.2. Key rotation must not reset business idempotency

If payment event `evt-9234` was first signed with key A and retried with key B during rotation, **the business inbox must still recognize the same event**—never include `key_id` in logical event uniqueness. Separate key rotation from business event identity.

### 15.3. Authorization at the point of effect

Even with verified HMAC and unseen nonces, DB/data services must still verify invoice state, tenant, payment ID, amount/currency, and business permissions. If checks live only at the gateway, direct DB access from a worker can bypass them.

## 16. Multi-region, multi-replica deployments, and replay state consistency

A system running 6 webhook Pods across two regions must never keep nonces per Pod.

### 16.1. Anti-replay stores must be shared across the receiving scope

A message can arrive in region A first and region B second. If a store is **eventually consistent** without atomic uniqueness across the shared authority domain, both regions may treat it as first-time.

Design choices:

| Option | Strengths | Risks / requirements |
|---|---|---|
| In-memory per Pod | Fast, simple | Fails across replicas, restarts, or failovers |
| Central Redis primary `SET NX` | Atomic on one primary, built-in TTL | Replication/failover durability, outage handling, scope |
| SQL unique constraint | Durable, binds inside business transaction | Latency/throughput, transaction contention |
| Partition by sender/tenant | Cuts contention, clear authority point | Requires accurate routing, rebalancing/failover handling |
| Partner-side idempotency key | Prevents duplicate external effects | Depends on partner guarantees and retention |
| Sequence/epoch per stream | Efficient for ordered streams | Out-of-order arrivals, counter resets, state rollback |

### 16.2. Match consistency to asset criticality

For non-sensitive log metrics, an occasional duplicate may be tolerable. For money transfers or IAM changes, **two regions must never commit conflicting policy-violating effects**. Single-writer/strong consistency, business DB uniqueness, or an authoritative coordinator may be needed.

Never advertise `exactly-once` simply because Redis sits in front of a database lacking uniqueness constraints.

### 16.3. When the replay store loses connectivity

If an endpoint cannot confirm whether a nonce was used:

- **Never assume unused by default** and proceed with sensitive actions.
- Return an appropriate retry/defer status code matching the sender contract.
- Limit retry storms and keep received data safe.
- If a durable inbox still guards business effects, document an **explicit architectural decision** regarding temporary replay-cache degradation rather than silently bypassing it.
- Alert on anti-replay degradation and monitor backlogs.

### 16.4. Anti-replay data also needs protection

If an attacker can delete ledger entries or reset `last_sequence`, old messages can replay. Replay ledgers need least-privilege IAM/DB roles, deletion audits, approved retention, and rollback-resistant backups/recovery.

## 17. Key rotation, revocation, and acceptance windows

A sender may keep two keys active during rotation. Receivers need a clear policy:

1. Keys A and B are registered **from an authoritative source**, scoped by sender/environment/purpose.
2. `key_id` in messages selects **already trusted** keys only—never dynamically adding new roots.
3. Once A is revoked, receivers stop accepting signatures from A per policy timing.
4. Events already in the inbox under A retain their business identity/uniqueness; retries re-signed with B cause no new effects.
5. Nonce ledgers and event IDs are scoped properly so rotation never resets duplicate detection.
6. Key cache TTLs, revocation propagation, offline workers, and replay state are tested.
7. Never share one global signing secret across webhooks, JWTs, control configs, and admin commands.

### 17.1. Secret exposure is a different threat model

If an HMAC secret is compromised, an attacker can forge **fresh messages, fresh nonces, and fresh timestamps** with valid signatures. Nonce ledgers will not block those. You must revoke keys, rotate secrets, constrain action/resource privileges, inspect audits, and check anomalous effects.

### 17.2. Key scope and lifecycle

- Dedicated keys per partner/issuer where appropriate.
- Separate trust domains across production/staging and message types.
- Receivers look up keys by identity/ID with restricted read access.
- Long-lived keys/secrets never appear in logs, DLQs, source code, container images, or live test fixtures.
- Rotation never requires disabling signature verification.
- Maintain root/issuer recovery runbooks rather than trusting keys sent inside messages.

## 18. Replay defense for messages without trusted clocks

Some embedded devices, offline hosts, or intermittently connected systems lack reliable clocks. Timestamp windows cannot serve as the primary defense there.

Options:

- **Server-generated challenge:** verifier issues a fresh nonce; client signs response binding the nonce and session/action; server consumes the challenge once.
- **Monotonic counter:** sender uses a counter resistant to unauthorized resets within scope; verifier persists a durable high-watermark.
- **Epoch/key generation:** when a device swaps keys/firmware, increment a signed, policy-verified epoch.
- **Authenticated transaction token:** server issues a single-use scoped capability with consumption state and TTL when server clocks are trustworthy.

### 18.1. Challenge-response

```mermaid
sequenceDiagram
    participant D as Device
    participant S as Server
    D->>S: Request to perform action
    S->>S: Generate CSPRNG challenge, store TTL and context
    S-->>D: Challenge + audience + action + deadline
    D->>D: Sign challenge + action + device identity
    D->>S: Signed response
    S->>S: Verify key, scope, unused challenge
    S->>S: Atomically consume challenge
    S-->>D: Outcome or rejection
```

**Challenges must never be reused** across the same scope once consumed. Bind challenges to the right session, sender, action, and resource as needed. If a server generates CSPRNG challenges yet never stores state or bounds usage count, replay still succeeds.

### 18.2. Sequences must survive power loss

If a device loses power and its counter resets to `0`, the verifier must reject old sequences or execute an **authoritative rebootstrap**. Never wipe high-watermarks just to keep devices running without assessing replay risk.

## 19. Error handling, privacy, and auditing

An anti-replay pipeline should distinguish outcomes clearly:

| Status | Meaning | Behavior |
|---|---|---|
| `INVALID_SIGNATURE` | Failed source/integrity verification | Reject, do not reserve nonce |
| `WRONG_SCOPE` | Wrong sender/tenant/audience/action | Reject, no side effects |
| `STALE` | Message too old / expired | Reject per policy |
| `FUTURE_TIMESTAMP` | Too far in future | Reject, alert clock drift if needed |
| `REPLAY_DETECTED` | Nonce/challenge/sequence already used | Do not re-execute delivery |
| `ALREADY_COMPLETED` | Event ID already finished | Return controlled outcome/duplicate ACK |
| `IN_PROGRESS` | Event ID currently processing | Do not run concurrently; use protocol retry/lease |
| `PAYLOAD_CONFLICT` | Same event ID with different body | Reject and audit; not a valid retry |
| `LEDGER_UNAVAILABLE` | Cannot confirm nonce unused | Fail secure/defer; never default PERMIT |
| `BUSINESS_CONFLICT` | Resource state disallows operation | Keep transaction guards intact |

### 19.1. Responses should avoid over-disclosure

Public endpoints may return generic error codes for certain signature/identity errors to avoid aiding key or resource probing. Internally, log **categorized error types** and correlation IDs, never printing HMAC secrets, raw bearers, full PII bodies, or private keys.

### 19.2. Rate limits and resource exhaustion

Attackers can send millions of invalid-HMAC messages, oversized nonces, or rapidly rotating key IDs. Enforce size/header caps, per-sender rate limits, bounded validation, timeouts, and capacity planning. **Write to the anti-replay cache only after authenticating messages** to prevent nonce poisoning.

### 19.3. Privacy of the replay ledger

Nonces/message IDs can link to users/tenants. Store the minimum needed for uniqueness and audit, under suitable retention and access controls. You do not need raw payloads or secrets to prove a message was seen; structured hashes/keys and references suffice in most cases.

## 20. Anti-replay test matrix R01–R30

| ID | Scenario | Expected outcome |
|---|---|---|
| R01 | Valid webhook first arrival | Signature, scope, time valid; processed exactly once |
| R02 | Resend **exact bytes**, signature, nonce | Replay detected; zero second side effect |
| R03 | Modify body keeping old HMAC | Bad signature; valid nonce unconsumed |
| R04 | Alter unauthorized tenant/header | Signature or scope failure; rejected |
| R05 | Signature meant for API A sent to API B | Wrong audience; rejected |
| R06 | Same body with altered HTTP method/path | Signature rejected outside signed endpoint |
| R07 | Timestamp older than maximum age | STALE, no side effects |
| R08 | Timestamp too far in future | FUTURE_TIMESTAMP, no side effects |
| R09 | Message near valid window boundary | Handled accurately per time and clock-skew policy |
| R10 | Duplicate nonce for same sender/audience | Atomic ledger allows only one reservation |
| R11 | Forged bad-HMAC message carrying real message's nonce | Causes no nonce poisoning |
| R12 | Two workers concurrently reserve same nonce | Only one reservation succeeds |
| R13 | Same event ID, new nonce/signature | Durable inbox avoids repeating business effect |
| R14 | Same event ID with different body digest | PAYLOAD_CONFLICT, audited; not treated as retry |
| R15 | Crash after nonce reserve, before business commit | Recovery neither drops event nor double-runs per contract |
| R16 | Crash after DB commit, before ACK | Redelivery returns prior outcome, no double posting |
| R17 | Broker redelivers message multiple times | Idempotent consumer and proper ACK policy |
| R18 | Two messages arrive out of order | No valid commands dropped or state machine corrupted |
| R19 | Sender counter resets after restart | Verifier refuses old sequences automatically |
| R20 | Replay older-version config | Anti-rollback state rejects |
| R21 | Replay same message in another region | Shared authority/business uniqueness blocks side effects |
| R22 | Redis failover drops nonce record | Durable inbox/transaction still prevents business duplicates |
| R23 | Anti-replay store unavailable | Never fails open; appropriate metrics and retry/defer |
| R24 | Key rotation A→B, same event ID | Idempotency does not reset by key ID |
| R25 | Signer key A revoked | Messages signed by A rejected per policy |
| R26 | Partner A's key used for partner B | Issuer/key/policy mapping rejects |
| R27 | Attacker sends key ID and forged key URL | No new key added from untrusted source |
| R28 | TLS 1.3 0-RTT carries non-idempotent command | Blocked from executing against early-data policy |
| R29 | Parser receives duplicate JSON fields / ambiguous headers | Rejected or safely normalized prior to decisions |
| R30 | Post-incident rollback/recovery | Leaves no replay bypass, state rollback, or broad store rights |

### 20.1. Evidence to collect

- Signature/key policy and actual sender identity.
- Verified audience, method/path, tenant, action, and event ID.
- Server time, freshness window, and clock-drift behavior.
- Nonce ledger: key namespace, TTL, atomic responses, post-failover state.
- Durable inbox: unique constraints, digests, statuses, leases, and prior outcomes.
- DB/queue/storage/external APIs: **side-effect counts before and after**.
- Audit: sender, executing worker, policy version, replay decision, trace ID.
- Results across restarts, concurrency, retries, and key rotation.

An HTTP 409/403 is insufficient proof if the DB credited funds twice. Conversely, HTTP 200 on a duplicate can be **contract-compliant** when the receiver ACKs that the event already succeeded without repeating effects.

### 20.2. Sample result record

```text
TEST_ID: R16
ENVIRONMENT: isolated staging, synthetic data
SENDER: test payment-partner identity
MESSAGE_ID: evt-9234; tenant-a
FAULT: simulate lost ACK after DB commit
EXPECTED: retry does not increment ledger balance a second time
OBSERVED: <fill after test>
SIGNATURE_AND_SCOPE: <secret-redacted verification result>
NONCE_STATE: <TTL and key namespace>
INBOX_STATE: <event ID, status, body digest, result_ref>
SIDE_EFFECT: <reconciled DB, outbox, external sandbox>
RESULT: <PASS/FAIL>
OWNER: <executor>
```

Never mark `PASS` without running. Use test sandboxes/identities; never run live balance credits or revocations in production outside authorized scope.

## 21. Practice scenario: multi-tenant payment ingress gateway

A SaaS company deploys webhooks for payment partners. Current design:

1. Public API accepts any message with a valid HMAC signature.
2. Signature covers only the JSON body—not tenant, audience, action, or method/path.
3. Endpoint accepts timestamps within **24 hours** and stores no nonces.
4. Gateway writes raw webhooks to logs and dead-letter queues.
5. Clients can hit multiple regions, each region processing with its own local cache.
6. Queue workers use `if not seen(event_id): mark_paid(); seen(event_id)` in Redis.
7. On Redis errors, the handler defaults to `allow` to avoid dropping webhooks.
8. The DB has no unique constraint for payment events.
9. When rotating HMAC keys, the system includes `key_id` in the idempotency key.
10. When payment provider calls time out, workers retry without an idempotency key.
11. An `/internal/replay-event` endpoint lets support bypass policies to "rerun events."
12. No crash/rollover recovery tests or real side-effect checks exist.

### 21.1. Vulnerability assessment

| Issue | Consequence | Improvement |
|---|---|---|
| Body-only signature | Cross-context replay into other actions/tenants | Sign scope metadata, audience, endpoint, and content |
| Overly wide timestamp without nonces | Long replay window | Justified window, nonces/challenges, and ledger |
| Logs/DLQs hold raw signed events | Many places expose replay material | Redaction, retention, read controls, payload limits |
| Per-region replay cache | Same event processed concurrently | Strong uniqueness/inbox per business domain |
| Check-then-SET non-atomic | Two workers both treat event as new | Atomic reservation, DB uniqueness/transactions |
| Redis error → allow | Outages create replay bypass | Fail secure/defer, durable protection |
| DB lacks unique event ID | No idempotency guarantee if Redis drops state | Inbox with unique constraints and outcomes |
| `key_id` in dedup key | Rotation creates "new" events | Business event ID independent of signer key |
| External payment retry without key | Duplicate transfers or refunds | Partner idempotency key, reconciliation |
| Support replay endpoint outside policy | Operational backdoor | JIT approvals, actor, scope, audit, invariants |
| No crash/restart tests | Dropped events or double commits undetected | Fault injection, concurrency, persistence tests |

### 21.2. Improved architecture

```mermaid
flowchart LR
    P["Partner signs event with scope/nonce/time"] --> E["Ingress: rate limit, verify HMAC"]
    E --> N[("Atomic replay ledger, right TTL")]
    E --> I[("Durable inbox, unique event_id")]
    I --> W["Worker claim + lease"]
    W --> B["Business authorization + state check"]
    B --> T[("DB transaction + outbox")]
    T --> O["External effects via idempotent adapter"]
    O --> A["Reconciliation + audit"]
```

The pipeline needs **authoritative decision points**: ingress verifies provenance, the inbox tracks which events arrived, the DB enforces valid resource state transitions, and the external adapter preserves idempotency per partner contract. No single Redis nonce cache replaces all of those layers.

### 21.3. Phased implementation plan

1. **Inventory:** list senders, secrets/key IDs, event types, tenant scopes, endpoints, and side effects.
2. **Signing contract:** version the protocol; include audience/action/path/tenant/event ID/timestamp/nonce in authenticated data.
3. **Strict verifier:** use raw body bytes, trusted key registries, constant-time signature checks, time/scope validation, and size limits.
4. **Replay detection:** atomic ledger with TTL spanning the full window, least-privilege IAM, fail-secure outage handling.
5. **Durable inbox:** unique `(sender, tenant, event_id)`, body digest, status, lease, and prior result.
6. **Business idempotency:** check payment ID, invoice state, amount/currency, version, transactions, and outbox.
7. **External idempotency:** use payment-provider idempotency keys where supported; no blind retries.
8. **Audit & observability:** track replay rates, nonce conflicts, missing ACKs, status drift, key rotations; never log secrets.
9. **Testing:** execute R01–R30, focusing on races, Redis failovers, multi-region, and post-commit crashes.
10. **Migration:** support legacy protocols strictly with deadlines if forced, never indefinite bypasses.
11. **Rollback:** preserve new versions/issuer policies and durable anti-replay state; never enable `skip_replay_check`.

### 21.4. Learner exercises

**Exercise 1 — Threat boundaries.** Diagram sender, ingress, gateway, broker, worker, DB, and partner. Mark where raw signed messages can be copied and what each boundary checks.

**Exercise 2 — Ledger TTL.** A receiver accepts messages up to 20 seconds early and 240 seconds late. At minimum, how long must nonces be remembered from the **earliest acceptance moment**? Explain why 60 seconds is inadequate. *Hint: the minimum coverage needed is 260 seconds, plus an operational buffer.*

**Exercise 3 — Same event, two signatures.** A partner retries `evt-9` with a new nonce and post-rotation key. How should the system respond if the payment already succeeded? Write test criteria and side effects to inspect.

**Exercise 4 — Crashes at two points.** Compare crashing before DB commit versus after commit but before ACK. Describe how inbox, outbox, broker ACKs, and idempotency respond.

**Exercise 5 — Sequences and out-of-order.** Two partitions deliver `seq=31` before `seq=30`. Design per-sender/partition ordering or reorder windows without permitting old replays.

**Exercise 6 — Fail-secure.** The Redis replay cache drops for 90 seconds while the durable inbox and DB stay up. State an approved failure mode, residual risks, and how to prove zero duplicate business effects.

### 21.5. Self-check questions

**1. Does a valid HMAC signature mean the message was sent only once?** No. Signatures prove source/integrity under a key; replay resistance needs freshness, state, and business idempotency.

**2. Is a 5-minute timestamp limit enough against replay?** No. Messages can be replayed repeatedly within those 5 minutes.

**3. Does Redis `SET NX` guarantee transferring money exactly once?** Not automatically. It atomically reserves a key on a primary, yet crashes, failovers, new nonces for the same event, and external effects still require inbox/transactions/idempotency.

**4. Can a nonce replace an event ID?** No. Nonces identify one transmission; event IDs identify the business event across deliveries, including re-signed retries.

**5. Should `key_id` be part of payment-event uniqueness?** Usually no. Key rotation must not turn one event into a new payment.

**6. Does mTLS protect messages inside a queue?** It protects mTLS-configured transit hops, not copies stored in queues/DLQs or double processing.

**7. If the nonce ledger errors, can we default to assuming unseen?** Not for sensitive actions. Fail securely or rely on another designed, proven durable mechanism.

**8. Once using an idempotency key, is authentication unnecessary?** False. Idempotency prevents duplicate side effects; it does not prove the caller has permission on the action/resource.

**9. Why can HTTP 200 be valid for a duplicate webhook?** Because it can ACK that **the event already completed** and return the prior outcome without repeating effects, if the protocol specifies it.

**10. What if there is no reliable clock?** Use challenge-response, counters/epochs, server-side state, or suitable protocols; never trust device timestamps blindly.

## 22. Architecture Decision Record (ADR)

> **ADR-SEC-COMM-007 — Replay protection for authenticated messages**
>
> **Context:** Billing receives HMAC-signed webhooks over HTTP, enqueues them, and workers update the DB and call partners. Senders retry; multiple Pods/regions run concurrently; messages may be copied from logs/DLQs.
>
> **Goal:** Accept only messages matching valid provenance, audience, tenant, action, content, and time window. Authenticated deliveries must not execute repeatedly, and business events must not duplicate side effects across retries, crashes, or failovers.
>
> **Options:** (A) HMAC checks only; (B) HMAC + timestamp/nonce + atomic replay cache; (C) Add durable inbox/unique constraints, transactions/outbox, external idempotency, and recovery.
>
> **Decision:** Choose C for payments and sensitive actions. B acts only as a perimeter layer, never replacing business idempotency. Messages authenticate version, sender, audience, tenant, action, method/path, `issued_at`, nonce, `event_id`, and body digest.
>
> **Trust boundaries:** Secrets/keys read from trusted registry; ingress verifies before recording nonces; workers hold dedicated identities; data services/DBs check permissions and state; support replay/maintenance requires separate policies.
>
> **Failure modes:** Invalid signature/scope/time → reject. Replay ledger error → never fail open. Duplicate COMPLETED inbox → controlled prior outcome/ACK. Pre-commit crash → safe retry. Post-commit crash → zero double effects.
>
> **Trade-offs:** Added state stores, durability, retention, capacity, clock monitoring, leases/recovery, and fault tests; in exchange for eliminating double processing and stale-event privilege hijacking.
>
> **Evidence:** R01–R30 matrix; concurrency, multi-region, pre/post-commit crash, Redis failover, key rotation, nonce TTL, tenant/action scoping, log/DLQ replay, and external sandbox tests.
>
> **Residual risks:** Leaked keys allow minting new messages; parser ambiguity, clock drift, replication failovers, misconfigured TTLs, event ID collisions, admin replay paths, and non-idempotent external APIs. Assigned owners and response runbooks.

## 23. Pre-release checklist

- [ ] Is there a trust-boundary diagram from sender through gateway, queue, worker, DB, external APIs, and logs/DLQs?
- [ ] Have you specified which actions need **per-delivery replay resistance**, **business idempotency**, and/or anti-rollback/ordering?
- [ ] Do HMAC/signatures use trusted libraries with keys/issuers from authoritative config, never message-supplied key URLs?
- [ ] Do signatures cover raw body/digest and critical metadata: sender, audience, tenant, action, method/path, event ID, timestamp, nonce, protocol version?
- [ ] Are parser/header canonicalization rules exact, with size bounds and duplicate/ambiguity rejection?
- [ ] Are issuer/key purpose, environment, and action/resource permissions verified?
- [ ] Are timestamp windows and future skew sized for SLAs, clock drift, backlogs, and risk, with clock monitoring?
- [ ] Are nonces generated/validated per protocol and namespaced by sender/audience/trust domain?
- [ ] Does the nonce ledger retain entries across the entire acceptance window rather than arbitrarily short TTLs?
- [ ] Are signatures and scopes verified **before** reserving nonces to prevent nonce poisoning?
- [ ] Are replay reservations atomic, avoiding separate `GET` then `SET`?
- [ ] Have Redis durability, replication/failover, TTL expiration, and state-loss risks been evaluated?
- [ ] For sensitive tasks, is durable inbox uniqueness `(sender, tenant, event_id)` independent of `key_id`?
- [ ] Are same event IDs with differing bodies rejected/audited rather than treated as valid retries?
- [ ] Are transactions, state machines, leases/locks, and recovery in place for pre/post-commit crashes?
- [ ] Are DB/queue/storage side effects guarded by conditional updates/idempotency/outboxes as needed?
- [ ] Do external payment/email/partner APIs use scoped idempotency/reconciliation rather than expecting SQL transactions to span external networks?
- [ ] Do queue ACKs, retries, and DLQ/quarantine enforce policies with no signature/authorization bypasses?
- [ ] Do multi-region setups maintain sufficiently consistent uniqueness for business effects rather than per-Pod caches?
- [ ] Does key rotation avoid resetting nonce/business identity, while revoked keys stop signing per policy?
- [ ] Have anti-replay store/STS/PDP/KMS outages been tested to confirm no fail-open behavior?
- [ ] Do configs/commands enforce anti-rollback sequences/epochs with state surviving restarts and restores?
- [ ] With TLS 1.3 0-RTT, are non-idempotent actions blocked or replay-protected by design?
- [ ] Do logs, traces, metrics, DLQs, and backups avoid holding secrets or excess raw sensitive messages?
- [ ] Are rate/size limits, redaction, and auditing of replay/rejected/duplicate outcomes active?
- [ ] Does matrix R01–R30 include negative, concurrency, retry, crash, failover, clock-drift, key-rotation, and cross-tenant tests?
- [ ] Do tests measure **real side effects** in DB, outbox, storage, and external sandboxes rather than HTTP status alone?
- [ ] Are ADRs, owners, retention/revocation SLAs, rollback plans, and ledger/key compromise runbooks documented?

**Takeaway:** Secure communication does not stop at TLS and valid signatures. **Replay prevention combines trusted sources, properly scoped signed data, freshness, single-use state, and durable business idempotency.** Timestamps only bound time; nonces only work when remembered; valid signatures can still be resent. For side-effecting messages, pair transactions/inboxes/outboxes with least-privilege runtime rights and test crashes, retries, and multi-region flows so **a message delivered multiple times never becomes multiple unauthorized effects**.
