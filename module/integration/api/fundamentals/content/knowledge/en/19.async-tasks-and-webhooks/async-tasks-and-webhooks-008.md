# Authenticating Webhook Sources with Signatures and Anti-Replay Checks

## 1. Webhooks Entering the System: An HTTP Notification Does Not Automatically Become Truth

An e-commerce platform integrates with a shipping carrier. Upon delivering a parcel successfully, the carrier calls a webhook to notify:

```http
POST /v1/webhooks/carrier-events HTTP/1.1
Host: commerce.example.test
Content-Type: application/json

{
  "eventId": "evt-carrier-0192",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

If the server simply accepts structurally valid JSON and updates `SHP-9027` to `DELIVERED`, anyone who discovers this URL can try **spoofing the webhook**. And even when messages are genuine, the server can still receive **the same message multiple times** when the sender retries after lost HTTP responses.

Two distinct security questions arise:

1. **Origin and integrity:** Was the message actually signed by a sender the system trusts, and were the critical bytes left unmodified?
2. **Anti-replay:** Is this a fresh message within the allowed time window, or an old/validly captured message replayed to trigger side effects again?

The lesson **"Authenticating Webhook Sources with Signatures and Anti-Replay Checks"** belongs to the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of module `INTEGRATION_API_FUNDAMENTALS`. The goal is designing **communication contracts between systems**: specifying precisely how senders sign, receivers verify, replay windows operate, HTTP acknowledgments behave, and duplicate event deliveries are handled—bringing together security, reliability, performance, and compatibility.

> **Foundational principle:** A valid signature proves only that the message is valid under the **configured keys and trust scope**. It **does not prove** the event has never been processed, does not guarantee it is the latest event, and does not grant permission to mutate every resource mentioned inside.

## 2. Threat Model: How Can Webhooks Be Abused?

### 2.1. An Inbound Webhook Crosses Externally Exposed Components

Inbound webhooks travel from a partner system over the internet, through CDNs/API gateways, to internal services:

```mermaid
flowchart LR
    P["Carrier webhook sender"] -->|"HTTPS POST"| G["Gateway / ingress"]
    A["Actor sending forged requests"] -->|"HTTPS POST"| G
    G --> W["Webhook receiver"]
    W --> V["Signature + freshness verification"]
    V --> I[("Inbox / event dedup")]
    I --> Q[("Queue / outbox")]
    Q --> C["Business consumer"]
    C --> DB[("Shipment DB")]
```

Boundaries to evaluate:

- **Internet → ingress:** webhook URLs may be discovered, scanned, or targeted from unexpected origins.
- **Ingress → application:** bodies, headers, proxy metadata, and byte sequences may undergo inconsistent normalization.
- **Credential → principal:** signing keys/certificates must map to **the exact sender** per trust configuration.
- **Verified event → business logic:** even validly signed messages contain IDs, statuses, and actions needing **business authorization**.
- **Synchronous → asynchronous:** servers may durably accept an event and return `2xx` before processing; queues can redeliver.
- **Consumer → database/other services:** repeated or out-of-order processing can create duplicate side effects.

### 2.2. Common Attacks and Failures

| Scenario | How It Happens | Primary Controls |
| --- | --- | --- |
| **Source spoofing** | An attacker calls the endpoint with crafted JSON | Signature verification or contracted sender authentication |
| **Payload tampering** | `shipmentId`/`status` altered in transit or across untrusted hops | Signatures covering contracted content; TLS; verify before processing |
| **Out-of-window replay** | Re-sending a validly signed request from yesterday | Signed timestamp and skew validation |
| **In-window replay** | Immediately replaying a valid event while its timestamp is fresh | Deduplication by event ID / message ID within trusted scope |
| **Legitimate duplicate delivery** | Provider retries after missing `2xx` | Idempotent consumer and durable inbox |
| **Out-of-order events** | `delivered` arrives before `in_transit` | Version/sequence rules and state machine transitions |
| **Tenant or object spoofing** | Carrier A signs an event referencing Carrier B's shipment | Object-level authorization and assignment checks |
| **Secret leakage** | HMAC secret exposed in repositories, logs, or env leaks | Secret managers, least privilege, and rotation |
| **Body-based DoS** | Huge payloads, deeply nested JSON, floods of invalid signatures | Body/header caps, concurrency/rate limits, early rejection |
| **Byte-interpretation mismatch** | Signer signs different bytes than verifier checks | Exact signing input and canonicalization contract |

**Attacks and legitimate redeliveries must be distinguished.** Duplicate messages often come from normal *at-least-once delivery*, not necessarily attackers. Yet receivers must prevent **duplicate side effects** in both cases.

## 3. What Do HTTPS, IP Allowlists, API Keys, and Signatures Actually Solve?

### 3.1. HTTPS Alone Does Not Authenticate Webhook Senders at the Business Level

HTTPS protects data **over the TLS hop** and normally lets HTTP clients verify the destination server. For inbound webhooks, the sender connects to your server; having a valid HTTPS certificate on your server **does not prove the caller is the shipping carrier**.

A forged request can still use HTTPS:

```http
POST /v1/webhooks/carrier-events HTTP/1.1
Host: commerce.example.test
Content-Type: application/json

{"eventId":"evt-fake","eventType":"shipment.delivered","shipmentId":"SHP-9027"}
```

The request reaches the right host over TLS yet **must not be accepted** because it lacks sender proof.

### 3.2. IP Allowlists Are Supplemental, Not Complete Cryptographic Proof

Restricting source IP ranges published by a provider reduces attack surface. However:

- Providers may change IP ranges or send through shared infrastructure.
- Reverse proxies can forward requests so the backend no longer sees the original client IP.
- Client-supplied `X-Forwarded-For` headers **are untrustworthy** unless normalized by a trusted gateway.
- Multiple actors may share the same network or proxy.

Thus, IP allowlists can **complement** signatures, yet cannot replace verifying that **specific content** was signed by an authorized party.

### 3.3. Header API Keys Differ From Message Signatures

If a webhook sends `X-API-Key: <secret>`, the receiver authenticates a bearer credential: anyone holding the key can send requests. However, a static key does not directly bind **body bytes, timestamp, and event ID** into a signed message. When strong message authenticity and integrity are required, well-designed HMAC or asymmetric signatures are usually superior.

That **does not make API keys useless**; contracts may combine mTLS, API keys, signatures, and policies to achieve required assurance. Know **what each mechanism actually proves**.

### 3.4. mTLS and Message Signatures Differ

**mTLS** authenticates workload identity at the **transport channel** using client certificates and private keys. **Message signatures** bind authenticity and integrity directly to event data per a defined signing input.

If a gateway terminates mTLS and pushes events onto a queue, downstream backends might not see the original client certificate; verified context must be propagated across trust boundaries. Message signatures can be verified directly by event-receiving components when keys and contracts allow. Never assume TLS or a single signature **replaces every layer**.

## 4. HMAC Signatures: Simple and Common When Two Parties Share a Secret

### 4.1. How HMAC Works Conceptually

**HMAC** is a message authentication code using a **shared secret key** with a hash function such as SHA-256. Sender and receiver share the secret:

```text
signingInput = timestamp + "." + rawBodyBytes
signature = HMAC-SHA256(sharedSecret, signingInput)
```

`rawBodyBytes` is the **exact byte sequence** per contract; `timestamp` in this example is ASCII-encoded Unix epoch seconds. `"."` is ASCII byte 0x2e. Order, delimiters, encodings, and signed fields **must be specified unambiguously**; there is no single universal formula across all webhook providers.

Illustrative headers:

```http
POST /v1/webhooks/carrier-events HTTP/1.1
Host: commerce.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1795766400
X-Webhook-Id: evt-carrier-0192
X-Webhook-Key-Id: carrier17-key-2026-11
X-Webhook-Signature: v1=<hex-hmac-sha256>

{"eventId":"evt-carrier-0192","eventType":"shipment.delivered","shipmentId":"SHP-9027"}
```

Here `v1=<hex-hmac-sha256>` is a **placeholder**, not a usable real signature. Header names and fields are **this lesson's hypothetical contract**; when integrating real providers, follow their exact format rather than altering headers or signing strings.

### 4.2. When Does HMAC Protect Content?

As long as attackers **do not know the shared secret**, changing one byte of the signed input changes the expected HMAC, causing properly verifying receivers to reject the altered request.

However:

- If **the secret leaks**, others can forge valid HMACs; rotation and incident response are required.
- The receiver knowing the secret can also **compute signatures**, so HMAC provides **no non-repudiation** between two secret holders.
- If the signing input **omits timestamps, IDs, or business-critical fields**, attackers can alter unsigned parts without invalidating the signature.
- HMAC **does not encrypt** payloads. Anyone able to inspect the traffic could read contents; TLS and proper data handling remain necessary for confidentiality.

### 4.3. What Must an HMAC Webhook Contract Specify?

| Item | Required Specification | Illustrative Example |
| --- | --- | --- |
| Algorithm | MAC function, fixed version; never let clients pick algorithms arbitrarily | HMAC-SHA256, `v1` |
| Key | Who issues, stores, revokes, and identifies key versions | `X-Webhook-Key-Id` mapped from provider config |
| Signed input | Exact bytes, ordering, and delimiters | ASCII timestamp + `"."` + raw UTF-8 body bytes |
| Timestamp | Units and representation | Unix seconds, not milliseconds |
| Signature header | Encoding, casing, prefix | `v1=<lowercase-hex>` |
| Retries | Is each delivery attempt re-signed? | Policy must state |
| Replay window | Acceptable clock skew relative to server clock | e.g., ±5 minutes |
| Event ID | Which field identifies the logical event? | `eventId` inside signed JSON body |
| Tenant/provider scope | Which secret applies to which sender? | `carrier-17`'s key never valid for other carriers |
| Rotation | Overlap window for two active keys, retirement rules | Two key versions overlap for a bounded period |
| Errors | HTTP responses for bad signatures, stale events, duplicates | Status/codes per contract |

**±5 minutes is just a teaching example.** Real windows depend on clock skew, delivery delays, retry policies, and risk levels; wider windows lengthen the time captured messages can be replayed unless backed by durable deduplication.

## 5. Asymmetric Signatures: Sender Holds Private Key, Receiver Holds Public Key

Some webhook providers use asymmetric digital signatures (e.g., mechanisms based on Ed25519 or RSA-PSS per contract) instead of shared HMAC secrets.

```mermaid
flowchart LR
    S["Sender: private signing key"] -->|"Sign signing input"| E["Webhook event + signature"]
    E --> R["Receiver"]
    K["Configured trusted public key / JWKS"] -->|"Verify"| R
    R --> D{"Valid signature + policy?"}
    D -->|Yes| P["Proceed to freshness, dedup, authorization"]
    D -->|No| X["Reject"]
```

### 5.1. Differences From HMAC

| Criterion | Shared-Secret HMAC | Asymmetric Signature |
| --- | --- | --- |
| Signer | Any holder of the shared secret | Private key holder |
| Verifier | Needs shared secret | Needs trusted public key |
| Must receiver keep verification key secret? | **Yes** | Public key is usually **not** secret |
| Verification key leak at receiver | Allows forging signatures if HMAC secret leaks | Public key leak does not enable signing |
| Lifecycle management | Secret rotation and secure distribution to both sides | Public key trust/distribution, private key protection, rotation |
| Failure modes | Mismatched bytes/secret, replay, timing, key sharing | Wrong algorithm/public key, trust-chain bugs, replay |

Asymmetric signatures **do not automatically prevent replay**; a valid signature on an old message remains valid. Timestamps, event IDs, state transitions, and deduplication remain necessary per contract.

### 5.2. Never Let Requests Dictate Which Key to Trust

A request may carry `keyId` to support rotation. Yet `keyId` is untrusted external input until the signature verifies; use it only to **select from pre-configured trusted keys for that provider/tenant**, never treating an arbitrary URL in a header as a trusted public-key source.

When using JWKS or a public-key endpoint, fetch only from a **fixed configured issuer/URL** with cache limits, TTLs, network policies, and proper rotation; never load keys from paths supplied inside incoming requests. This is also a boundary against SSRF and trust-chain spoofing.

### 5.3. Message Signatures Do Not Replace Authorization

Even when a signature verifies under `carrier-17`'s public key, an event carrying `shipmentId` belonging to `carrier-18` must still be rejected at the business layer. A signature proves **event origin by key**, not permission to alter every shipment.

## 6. The Byte Boundary: Signing Raw Bodies vs. Parsed JSON

### 6.1. Logically Equivalent JSON Can Differ in Bytes

Two bodies produce identical objects after parsing:

```json
{"eventId":"evt-0192","status":"DELIVERED"}
```

```json
{
  "status": "DELIVERED",
  "eventId": "evt-0192"
}
```

Yet differing key order, whitespace, newlines, and Unicode escaping yield **different byte sequences**. When providers sign **raw body bytes**, receivers must never do:

```text
body = JSON.parse(httpRequest.body)
canonical = JSON.stringify(body)
verifyHmac(timestamp + "." + canonical) // May differ from original bytes
```

Parsing and re-serializing JSON can cause valid requests' signatures to **fail** despite identical logical objects. Conversely, inventing an uncoordinated canonicalization can leave fields unbound to the final parsed data.

### 6.2. Proper Verification Flow Under a Raw-Body Signing Contract

```mermaid
sequenceDiagram
    participant P as Provider
    participant G as Gateway
    participant R as Webhook Receiver
    participant Q as Durable Inbox
    P->>P: Build body bytes and HMAC(timestamp + "." + body)
    P->>G: HTTPS POST + timestamp + signature
    G->>R: Forward raw body per contract without altering signed bytes
    R->>R: Enforce size limit and check metadata
    R->>R: Verify HMAC on received raw bytes
    R->>R: Only after verification: parse JSON, validate schema/policy
    R->>Q: Write verified event + dedup
    Q-->>R: Commit
    R-->>P: 2xx acknowledgment
```

If a gateway decompresses, transcodes, normalizes newlines, or modifies JSON **before the application gets the raw bytes to verify**, redesign the verification point or adopt a clean signing canonicalization aligned with infrastructure. **Never simply write "verify payload" in docs**; specify exact signed bytes and verified bytes.

### 6.3. Content-Encoding, Charsets, and Duplicate JSON Keys

Details that cause sender/receiver mismatches:

- Request has `Content-Encoding: gzip`: does the signature cover compressed bytes or decompressed bytes?
- UTF-8 bodies with diacritics, escape sequences, or different Unicode normalizations.
- JSON with duplicate keys, e.g., two `eventId`s; parsers and canonicalizers may pick different values.
- Multiple signature/timestamp headers, joined or overwritten by proxies.
- Form data and multipart payloads having differing boundaries despite identical logical data.
- Inconsistent body, header-count, and JSON-depth limits between gateway and service.

**Contracts must specify unambiguous rules**; implementations should reject ambiguous encodings instead of letting gateways verify one interpretation while backends process another. If a provider uses **canonical JSON or field-based signing**, both sides must follow that exact canonicalization rather than swapping in raw-body signing.

### 6.4. Raw Bodies Must Still Be Size-Bounded

Retaining raw bytes to verify **does not mean buffering unbounded inputs**. An attacker could send multi-gigabyte bodies with bad signatures. Servers must limit `Content-Length`/body size, read timeouts, and concurrent connections, or consider streaming HMAC where contracted rather than buffering arbitrarily in RAM.

## 7. Signed Timestamps: Blocking Replays Outside the Time Window

### 7.1. Why Must Timestamps Be Signed?

Suppose only the body is signed while the timestamp header stays outside the HMAC. An attacker holding an old validly signed message can simply replace the timestamp with the current time and pass freshness checks. Therefore, in the HMAC example design, signatures must cover **the timestamp alongside raw body**:

```text
signedBytes = ASCII(timestamp) || ASCII(".") || rawBodyBytes
expectedSignature = HMAC-SHA256(secret, signedBytes)
```

In some real providers, the timestamp sits inside the signature header itself or another signing string; the critical requirement is that **values checked for freshness must be integrity-protected**.

### 7.2. Checking the Time Window

Suppose the server receives `timestampSeconds` and reads `nowSeconds`, both in Unix seconds. An illustrative policy:

```text
allowedPastAgeSeconds = 300
allowedFutureSkewSeconds = 60

if timestampSeconds < nowSeconds - allowedPastAgeSeconds:
    reject("EVENT_TOO_OLD")

if timestampSeconds > nowSeconds + allowedFutureSkewSeconds:
    reject("EVENT_FROM_FUTURE")
```

Reasons:

- **Too old:** stolen validly signed requests cannot be replayed arbitrarily hours or days later.
- **Too far in the future:** prevents misconfigured sender clocks or attackers fabricating future timestamps.
- **Clock synchronization:** senders and receivers need synchronized clocks (e.g., properly configured NTP); large skew can cause valid events to be rejected.

Thresholds like **300s and 60s are examples only**. Policies can be symmetric or asymmetric depending on SLAs, networks, and risk. If legitimate senders may emit delayed events hours later, **do not open the window indefinitely**; separate **when the business event occurred** from **when the webhook delivery was signed**.

### 7.3. `occurredAt` Differs From Delivery Signing Timestamp

JSON may carry `occurredAt` indicating business timing: the parcel was delivered at 09:00. The provider might send the webhook at 09:05 or retry at 10:00. Thus:

| Time Field | Meaning | Used For |
| --- | --- | --- |
| `occurredAt` | When the business event happened | Auditing, state transitions, and domain ordering |
| `X-Webhook-Timestamp` | When the signature/delivery attempt was created per contract | HTTP message freshness |
| `receivedAt` | When the receiver observed arrival | Monitoring delays and operations |
| `processedAt` | When the business consumer finished processing | Queue lag, auditing |

If a sender **reuses the initial signature and timestamp** across every retry, valid retries past the window will be rejected. Contracts must state whether providers **re-sign each delivery** or use another retry mechanism; receivers should not disable freshness checks merely to accommodate unaligned configurations.

### 7.4. A Valid Request Can Still Be Replayed Immediately

While a timestamp is fresh (within 5 minutes), an attacker holding the **exact request bytes, timestamp, and signature** can replay it right away without knowing the secret. Signature verification **still PASSES** because bytes are intact and inside the window.

That is why **timestamps alone are not enough**. You also need **event/delivery identifiers**, deduplication, and idempotent business handling.

## 8. Event ID, Delivery ID, and True Replay Protection

### 8.1. Three Distinct Identifiers

| Identifier | Represents | Across Provider Retries |
| --- | --- | --- |
| **Event ID** | One provider-generated **logical event** | Usually stays constant for the same event |
| **Delivery ID** | One specific HTTP send attempt | May change on each attempt |
| **Business resource ID** | Target resource, e.g., `SHP-9027` | Many distinct events share one resource |

Never use `shipmentId` as a dedup key for all webhooks: a single shipment validly emits `created`, `picked_up`, `in_transit`, and `delivered`. Blocking on "already saw this shipment" drops subsequent updates.

Similarly, deduplicating solely by **delivery ID** fails to stop the same **logical event** arriving under multiple delivery IDs. Provider contracts must clarify **which identifier remains stable across retries**.

### 8.2. Event ID Must Be Inside Authenticated Data

When `eventId` sits inside the **signed body**, or in metadata **included in the signing input**, receivers can trust it belongs to the verified message.

If `X-Webhook-Id` is an **unsigned** header while the body holds only status, an intermediary can swap the header ID without breaking the signature. Thus receivers **must never rely on unauthenticated ID headers** as trustworthy anti-replay keys.

In this lesson's sample API, `eventId` sits in the signed JSON body. `X-Webhook-Id` may mirror it for logging, but post-verification code must **cross-check** both values or treat the signed body alone as authoritative—never trusting a header just because it "looks like a UUID."

### 8.3. Choosing Dedup Scope: Provider + Event ID

Example:

```text
dedupScope = verifiedProviderId + ":" + signedEventId
```

If `carrier-17` and `carrier-18` both happen to use `eventId=evt-0192`, they are not the same event. Conversely, within one provider, a retried logical event must map to **the same dedup key**.

Some systems also need a product/account namespace per the provider's contract. Never guess scope from a self-declared `tenantId` in the body; **verify provider identity by key/certificate/policy first**.

### 8.4. Replay Window TTL and Dedup TTL Are Two Separate Policies

- **Signature timestamp window** bounds the **age of a signed delivery**.
- **Dedup retention** governs **how long the receiver remembers a logical event was accepted/processed**.

When providers re-sign each retry with a fresh timestamp, an older logical event arrives with a **fresh signature**. Hence dedup retention must typically cover at least the **provider's promised retry/delivery window**, rather than matching the 5-minute signature window.

If providers support manual historical replays days later, use durable event identities and reconciliation; never promise "permanent anti-replay" based on a short-TTL cache.

## 9. Layered Verification Pipeline for Inbound Webhooks

A sound defensive sequence for raw-body HMAC contracts:

```mermaid
flowchart TD
    A["Receive HTTP POST"] --> B{"Valid method/route, TLS, size, and headers?"}
    B -->|No| X["Reject + minimal metrics"]
    B -->|Yes| C["Read raw body bytes within limit"]
    C --> D{"Key ID in configured provider keyset?"}
    D -->|No| X
    D -->|Yes| E["Verify HMAC / signature with exact algorithm"]
    E -->|Invalid| X
    E -->|Valid| F{"Signed timestamp within window?"}
    F -->|No| Y["Reject stale replay / clock skew"]
    F -->|Yes| G["Parse and validate event schema"]
    G --> H{"Sender authorized for resource and action?"}
    H -->|No| Z["Reject business authorization"]
    H -->|Yes| I{"Event ID already in durable inbox?"}
    I -->|Duplicate| J["Skip reprocessing; ACK per contract"]
    I -->|New| K["Persist durably, atomic dedup"]
    K --> L["ACK 2xx once acceptance commitment met"]
    L --> M["Worker processes event idempotently"]
```

**Order may be tuned for performance and security**, while preserving core invariants:

- Never run business logic before **verifying origin and permissions**.
- Never trust `eventId`/`tenantId` from an unsigned body to make authorization decisions.
- Never parse into objects and **re-serialize** when the contract signs raw bytes.
- Never return a success ACK before **meeting the contract's durability commitment**.
- Never double-process a logical event due to non-atomic dedup checks.

Oversized payloads or malformed metadata can be rejected early before crypto operations to protect resources. Those preliminary checks **do not establish identity**.

## 10. Properly Scoped HMAC Verification Pseudocode

### 10.1. Receiving and Verifying Pseudocode

```text
function verifyWebhook(httpRequest):
    require POST on configured webhook route
    require TLS at trusted ingress and bounded request size

    timestampText = parseExactlyOneHeader("X-Webhook-Timestamp")
    signatureText = parseExactlyOneHeader("X-Webhook-Signature")
    keyId = parseExactlyOneHeader("X-Webhook-Key-Id")
    rawBody = readRawBodyBytes(maxBytes = configuredBodyLimit)

    reject ambiguous, malformed or unsupported header format
    reject non-integer timestamp or unexpected time unit
    reject unexpected signature version or invalid hex length/encoding

    verifiedProviderConfig = lookupTrustedProviderKey(keyId)
    if no configured key:
        reject with generic authentication failure

    signingInput = ASCII(timestampText) || ASCII(".") || rawBody
    expectedMac = HMAC_SHA256(
        verifiedProviderConfig.sharedSecret,
        signingInput
    )

    suppliedMac = strictHexDecode(signatureText after "v1=")
    if length(suppliedMac) != length(expectedMac):
        reject authentication

    if not constantTimeEqual(expectedMac, suppliedMac):
        reject authentication

    timestampSeconds = parseUnixSeconds(timestampText)
    if outsideConfiguredPastAndFutureWindow(timestampSeconds, nowUTC()):
        reject stale_or_future_delivery

    event = parseJsonStrictly(rawBody)
    validateEventSchema(event)
    verifySenderResourceAuthorization(
        verifiedProviderConfig.providerId, event
    )
    return VerifiedWebhook(verifiedProviderConfig.providerId, event, rawBody)
```

This is **conceptual pseudocode**, not copy-paste code. In real systems:

- Use standard cryptographic libraries; **never hand-roll HMAC** or write short-circuiting byte-comparison loops.
- **Constant-time comparison** reduces timing side channels; verify encoding and length beforehand to avoid API pitfalls on mismatched buffer lengths.
- Select **keys from trusted configuration**; never accept secrets or key-fetching URLs from requests.
- Cap key versions tried per request and invalid-request rates to prevent crypto DoS.
- Never log secrets, raw MACs, or PII-bearing bodies for debugging.

### 10.2. Why Not Compare Signatures With String `===`?

```text
if receivedSignature == expectedSignature:
    accept()
```

Standard equality can **exit early at the first mismatching byte** or exhibit runtime-dependent timing variations. For sensitive values like MACs/signatures, use platform-provided **constant-time** comparison functions where available. That does not make an entire application "perfectly constant-time," yet is an essential control alongside error and logging hygiene.

### 10.3. Avoid "Algorithm Confusion"

Never implement:

```text
algorithm = request.headers["X-Algorithm"]
verifyWithAnyAlgorithm(algorithm, request.signature)
```

because unauthenticated requests could pick weak algorithms or trigger unexpected verification paths. Receivers must **allowlist signature versions and algorithms configured per provider**; upgrading algorithms requires explicit policy and compatibility tests.

### 10.4. Never Invent Meanings for Real Providers' Signature Headers

Some providers sign raw bodies, some sign timestamp + body, some sign request targets, and some include **multiple signatures** during rotation. Some use `t=...,v1=...` formats, others use prefixes or base64. Never treat this lesson's pseudocode as overriding a real provider's specification. **The partner's exact signing contract is the source of truth.**

## 11. Preventing Duplicate Processing With Durable Inboxes and Concurrency Control

### 11.1. The "SELECT Then INSERT" Bug When Two Deliveries Arrive Simultaneously

If two webhook receiver instances receive `evt-carrier-0192` at the same instant:

```text
Receiver A: SELECT eventId -> absent
Receiver B: SELECT eventId -> absent
Receiver A: updates shipment = DELIVERED
Receiver B: updates shipment = DELIVERED
Receiver A: marks event processed
Receiver B: marks event processed
```

When the update simply sets the same status, the shipment record might appear fine; however, if concurrent logic sends emails, deducts fees, awards points, or creates invoices, **side effects execute twice**. **Per-instance in-memory deduplication** fails too because instances do not share memory.

You need atomicity/consistency across the protected scope. One example is a **durable inbox** with a unique constraint on `(provider_id, event_id)`:

```sql
CREATE TABLE webhook_inbox (
  provider_id      VARCHAR(100) NOT NULL,
  event_id         VARCHAR(200) NOT NULL,
  payload_digest   VARCHAR(128) NOT NULL,
  received_at      TIMESTAMP NOT NULL,
  processing_state VARCHAR(30) NOT NULL,
  PRIMARY KEY (provider_id, event_id)
);
```

This schema is illustrative; choose types, lengths, timezones, transactions, and indexes for your DBMS. `payload_digest` can detect **same event ID with a different body**; a digest alone is not authentication and never replaces webhook HMAC/signatures.

### 11.2. Keep Acceptance Atomic

An illustrative workflow:

```text
function receiveWebhook(request):
    verified = verifyWebhook(request)       // origin, bytes, timestamp, policy
    event = verified.event
    dedupKey = (verified.providerId, event.eventId)

    begin transaction
        inserted = insertInboxIfAbsent(
            dedupKey,
            payloadDigest = digestOfLogicalEvent(event),
            state = "RECEIVED"
        )

        if not inserted:
            existing = loadInbox(dedupKey)
            if not sameLogicalEvent(existing, event):
                recordSecurityConflictWithoutReprocessing()
                return conflictOrQuarantineAccordingToContract()
            return acknowledgedDuplicateAccordingToContract()

        writeOutboxWorkItem(dedupKey)
    commit transaction

    return durableAcceptedResponse()
```

**Core idea:** the inbox record and asynchronous processing intent must **reach durability together** before ACKing. If the inbox write commits while the job drops due to separate uncoordinated steps, the provider gets `2xx` while the event never runs. A transactional outbox or equivalent transactional queue guarantees atomicity.

Implement this with **unique constraints/locking or equivalent guarantees**, not a bare `SELECT` before `INSERT`. When detecting an existing record, close/roll back the transaction cleanly per framework/DB semantics before returning the ACK.

### 11.3. ACKed Does Not Mean Business Logic Applied

Receivers can return `200`, `202`, or `204` once **accepted per their commitment** and placed on a reliable processing path. For longer work, `202 Accepted` fits well after durable persistence before updating the shipment.

```mermaid
sequenceDiagram
    participant P as Carrier Provider
    participant R as Webhook Receiver
    participant I as Durable Inbox
    participant Q as Worker Queue
    participant B as Business Service
    P->>R: Event E + signature
    R->>R: Verify signature, timestamp, sender rights
    R->>I: Atomic insert (provider,E) and outbox
    I-->>R: Commit
    R-->>P: 202 Accepted / 2xx per contract
    I->>Q: Event E published from outbox
    Q->>B: Process E (may redeliver)
    B->>B: Idempotent business transition
    B-->>Q: Result / internal ACK
```

Typically **`2xx` tells the sender the delivery was accepted** under the provider–receiver contract. It **does not necessarily** prove all downstream side effects completed. If a sender requires ACKs only after business completion, both sides must document that policy and size timeouts/retries accordingly.

### 11.4. Duplicate ID Yet Different Content

If two webhooks share `eventId=evt-0192` under the same provider yet one says `DELIVERED` and the other says `CANCELLED`, the receiver must never:

- Ignore the difference as an ordinary duplicate without guaranteed immutable event IDs.
- Blindly pick the latest arrival without checking business truth.
- Execute both as independent events sharing one ID.

Mark it **conflict/quarantine**, store minimal technical evidence, verify the provider contract, and reconcile if needed. **When a provider re-signs a logical event with a new delivery timestamp**, raw HTTP bytes differ while **the logical event payload remains identical**; never hash the entire HTTP request to flag "different event" when the contract only keeps logical event IDs immutable.

### 11.5. Dedup Retention and Cleanup

Systems must balance:

- **Provider retention:** how long can the provider retry?
- **Manual replay:** does the provider expose an API to resend older events on demand?
- **Business invariance:** can the event trigger payouts, generate labels, send alerts, or just update snapshots?
- **Storage volume:** millions of event IDs require partitioning and archival policies.

Never purge pending `RECEIVED` records merely because TTL elapsed, causing a redelivery to appear brand-new and trigger parallel side effects. Separate **dedup evidence retention** from **active job lifecycles**.

## 12. Anti-Replay Does Not Replace Business Idempotency

### 12.1. Valid Events Can Arrive Multiple Times With Different IDs

Suppose a provider emits two distinct logical events:

```json
{
  "eventId": "evt-0192",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

and:

```json
{
  "eventId": "evt-0193",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

If the provider genuinely emits two distinct event IDs representing **one delivery**, event-ID deduplication **does not prevent** crediting customer rewards twice. You need a **business idempotency key** or monotonic state transition guarding repeatable side effects.

### 12.2. Idempotent State Transition Handling

An illustrative business rule:

```text
shipment = loadShipmentInAuthorizedScope(event.shipmentId, sender)

if shipment.status == "DELIVERED":
    acknowledgeNoChangeIfSameConfirmedDelivery(event)
else if allowedTransition(shipment.status, "DELIVERED", sender):
    atomicallySetDeliveredAndRecordBusinessEvent(event)
else:
    rejectOrQuarantineBusinessConflict(event)
```

Yet **non-atomic check-then-update** still races. If transitioning to `DELIVERED` triggers a reward or invoice, enforce "trigger side effect once" using transactions, unique constraints, or domain-appropriate idempotency.

Example:

```sql
-- Illustrative model; add full permission and state conditions.
UPDATE shipments
SET status = 'DELIVERED',
    version = version + 1
WHERE id = :shipment_id
  AND assigned_carrier_id = :verified_carrier_id
  AND status = 'IN_TRANSIT';
```

Checking affected rows tells whether a transition actually occurred. If other states may also transition, enforce the **real API state machine** rather than one hardcoded condition. For rewards or outbox messages, write those effects **consistently within the same transition decision**.

### 12.3. Validly Signed Events Can Still Be Stale

Suppose a shipment is already `DELIVERED`, yet a delayed `IN_TRANSIT` webhook arrives. Its signature is completely valid; it still does not prove that status is the latest.

If the provider supplies a **reliable per-stream sequence/version**, compare versions at the write point. If the provider only sends `occurredAt`, account for clock skew, state-transition rules, and authoritative reconciliation. **HTTP arrival time is never guaranteed business order.**

An illustrative sequence check:

```text
if event.sequence <= stored.providerSequence:
    acknowledgeOldOrDuplicateWithoutApplying()
else if event.sequence == stored.providerSequence + 1:
    applyTransitionAtomically()
else:
    queueForReconciliationIfGapsMatter()
```

Use this logic only when **sequences are contiguous and scoped per contract**. Never assume every provider uses contiguous versions; some intentionally omit intermediate events or emit independent snapshots.

### 12.4. External Side Effects Outside the Database Need Dedicated Protection

A receiver might:

1. Write shipment status.
2. Emit an event to Orders Service.
3. Send an SMS to the customer.
4. Create a shipping invoice.

A transaction on the shipment DB **does not automatically roll back** sent SMS messages or external API invoices. Use **transactional outboxes, consumer inboxes, idempotency keys, and reconciliation** across side-effecting boundaries. Never claim "exactly-once end-to-end" solely because a `webhook_inbox` table exists.

## 13. Authenticate Origin First, Then Authorize Resource Actions

### 13.1. Sender Identity Must Map From Verified Keys

If key `carrier17-key-2026-11` belongs to `CAR-17`, after valid HMAC verification the system establishes:

```text
VerifiedSender {
  providerId = "carrier-platform-A"
  carrierId = "CAR-17"
  allowedWebhookTypes = ["shipment.picked_up", "shipment.delivered"]
}
```

This identity comes from server configuration after verification—**never take a self-declared `carrierId` from the body** and treat it as identity.

### 13.2. Per-Shipment Authorization

Suppose an event says:

```json
{
  "eventId": "evt-carrier-0192",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "carrierId": "CAR-91",
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

while the verified key belongs to `CAR-17`. The system must check the shipment's assignment and policy to confirm whether `CAR-17` is allowed to update `SHP-9027`. Carrier 17's signature **does not grant Carrier 91's permissions** or permit spoofing carrier IDs inside the body.

### 13.3. Event Type Is Also a Permission

A sender may be authorized for `shipment.picked_up` and `shipment.delivered` yet barred from emitting `payment.refunded`, `order.cancelled`, or `admin.role_granted`. **Never build one catch-all webhook endpoint** dispatching arbitrary `eventType` values to privileged handlers merely because a partner's signature verified.

Enforce per-sender event-type allowlists and explicit schemas/handlers, rejecting unsupported types. Actions affecting money, permissions, or personal data require dedicated business policy checks.

### 13.4. Never Use Webhooks as an Implicit Privilege-Granting Channel

If a body contains:

```json
{
  "eventId": "evt-0199",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "tenantId": "TENANT-B",
  "ownerId": "USR-200"
}
```

the server must never reassign `tenantId`/`ownerId` from out-of-scope input. Privileged fields belong to the data/authorization authority. **Signature authentication, business authorization, schema validation, and field-level protection are four independent layers.**

## 14. Secret Lifecycles and Zero-Downtime Rotation

### 14.1. Shared Secrets Must Be Managed as Credentials

With HMAC, shared secrets allow **creating valid signatures**, so you must:

- Generate secrets with sufficient entropy using a cryptographically secure random generator.
- Store them in a secret manager/KMS or infrastructure vault—never in source code, container images, or frontends.
- Grant least-privilege read access only to receivers/services that verify.
- Separate secrets across production/test environments and across providers/accounts whenever possible.
- Never print raw secrets in dashboards, traces, error responses, emails, or logs.
- Maintain procedures to report leaks, revoke, issue new secrets, and verify rollout.

If a secret leaks, attackers can forge validly signed webhooks; **timestamps and event IDs cannot stop an attacker who can sign**. Rotate keys and audit events received during the suspected exposure window.

### 14.2. Overlapping Key Rotation

An illustrative procedure:

```mermaid
flowchart LR
    A["Provision new key"] --> B["Receiver trusts old + new keys boundedly"]
    B --> C["Provider switches to signing with new key"]
    C --> D["Observe requests signed with new key succeeding"]
    D --> E["Valid delivery window for old key expires"]
    E --> F["Revoke old key, verify rejection"]
```

**Do not try every secret blindly** when `keyId` routes selection; use `keyId` to pick from configured keys and verify. If a provider sends multiple signatures during rotation, implement the provider's exact scheme. Limit how many keys/algorithms are attempted per request to avoid turning verification into CPU DoS.

For events retried after rotation, clarify whether the provider **re-signs with the currently active key** or keeps old signatures. Keeping old keys too long expands exposure; revoking too early rejects valid retries. **This is part of the webhook contract and operations**, not merely flipping an environment variable.

### 14.3. Key-Compromise Incident Response

A response workflow may include:

1. Urgently revoke the compromised key in coordination with the provider.
2. Issue a new key and update the receiver over a protected channel.
3. Audit logs/metrics for anomalous events by provider, resource, event type, and time.
4. Reconcile states and side effects that could have been forged.
5. Restrict or pause sensitive events until safety is confirmed.
6. Ensure other accounts do not share the compromised secret.

Never treat rotating the secret as finishing incident response if forged events **were already accepted and applied** earlier.

## 15. HTTP Acknowledgments, Timeouts, and Sender Retries

### 15.1. Senders Usually Need Fast Replies

Webhook senders typically impose short HTTP request timeouts. If a receiver runs a long synchronous chain, the sender may miss `2xx` and **retry the same event** while the first receiver is still running.

An appropriate pattern for heavy processing:

1. Validate headers/body within limits.
2. Verify signature, freshness, schema, and sender permissions.
3. **Durably persist** the event and dedup key.
4. ACK quickly per contract.
5. Independent workers run business logic with retries, idempotency, and monitoring.

**ACK is an acceptance commitment**, not necessarily a processing-completion commitment. Providers and consumers must agree on these semantics so senders do not wait for outcomes receivers cannot produce synchronously.

### 15.2. Example Acceptance Response

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "eventId": "evt-carrier-0192",
  "receiptStatus": "ACCEPTED"
}
```

In this example, the receiver **committed durable inbox/outbox** before returning `202`; workers might not have updated the shipment yet. Other providers may accept any `2xx`, or only `200`/`204`. **Never guess a provider's retry policy from generic HTTP status rules**; read that provider's delivery contract.

### 15.3. Example Response for Duplicate Events

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "eventId": "evt-carrier-0192",
  "receiptStatus": "ALREADY_ACCEPTED"
}
```

Once a logical event is **verified and durably accepted**, returning `2xx` for duplicate deliveries is helpful: the provider knows to stop retrying while the receiver avoids re-running side effects. This does not skip signature checks: **every delivery must still be verified** per contract before safely returning an ACK.

### 15.4. When to Return 4xx vs. 5xx

| Scenario | Potentially Appropriate Response | Notes |
| --- | --- | --- |
| Malformed schema or unsupported event type | `400 Bad Request` or `422 Unprocessable Content` per contract | Do not process event |
| Bad signature, sender unverified | `400`/`403` or auth code per defined mechanism | HTTP `401` requires an appropriate `WWW-Authenticate` challenge |
| Timestamp too old or too far in future | 4xx with clear code per contract | Possible replay or clock skew |
| Sender authenticated yet unauthorized for shipment | `403` or safe rejection per policy | Do not leak sensitive tenant/resource info |
| Event durably accepted, duplicate delivery | `2xx` per contract | Do not re-run business logic |
| Unable to durably commit inbox/queue | `503 Service Unavailable` or temporary error | **Do not ACK success** if commitment not met |
| System exceeds receiver/provider quota | `429 Too Many Requests` if quota policy fits | Provider retries per contract and `Retry-After` if supported |
| Body too large | `413 Content Too Large` | Protects parsing and memory |
| Unexpected internal error | `500` or `503` depending on cause | Do not leak secrets or stack traces |

`401` and `403` have distinct HTTP semantics; **not every bad signature must return `401`** when the API defines no HTTP authentication scheme/challenge. The contract's goal is telling the sender whether the request is **permanently invalid** or **should be retried later**.

### 15.5. Never Assume All 4xx Stop Forever or All 5xx Retry Forever

Providers apply varying delivery policies:

- Retry all non-2xx within a window.
- Retry only 5xx/429, never 4xx.
- Retry with exponential backoff, multi-day limits, and dead-letter deliveries.
- Allow operators to replay events manually.

Receivers should publish and test **observable outcomes** while understanding real provider limits. If a provider retries `403` forever after key revocation, coordinate remediation or disable the subscription rather than expecting status-code tweaks alone to manage everything.

### 15.6. Sender Timeout Does Not Roll Back the Receiver

If the receiver persisted the inbox while the sender missed `202` due to network loss, the sender retries. The receiver must find the existing event and return an ACK without **creating a second job** for the same logical event.

```mermaid
sequenceDiagram
    autonumber
    participant P as Provider
    participant R as Receiver
    participant I as Durable Inbox
    P->>R: POST event E, valid signature
    R->>I: INSERT event E and outbox
    I-->>R: COMMIT
    R--xP: 202 response lost
    Note over P,R: Provider does not know whether E was accepted
    P->>R: Retry E (possibly re-signed)
    R->>R: Re-verify signature/freshness
    R->>I: Atomic dedup check (provider,E)
    I-->>R: Already accepted
    R-->>P: 200 ALREADY_ACCEPTED
```

A fresh signature on retry **does not mean a new logical event**. And if a sender reuses the original signature/timestamp past the window, agree on a proper retry contract rather than turning off freshness checks.

## 16. Protecting Receivers Against Untrusted Traffic and Payloads

### 16.1. Defend Before Heavy Crypto or Data Parsing

Public webhook endpoints can be bombarded by unrelated callers. Even with invalid signatures, servers waste CPU/memory if they:

- Buffer huge request bodies into RAM.
- Trial-verify hundreds of keys per request.
- Parse deeply nested JSON or decompress zip-bomb payloads.
- Dump entire bodies and headers into logs.
- Open DB connections to look up events before verifying origin.

Required protections:

| Defense Point | Example |
| --- | --- |
| Gateway/ingress | TLS, body/header limits, connection timeouts, route allowlists |
| Key selection | Restrict key ID format, look up in configured keyset |
| Signature verification | Standard libraries, allowlisted algorithms, constant-time comparison |
| Parser | Support only published content types and schemas; cap depth/arrays |
| Inbox/DB | Unique constraints, short transactions, indexes on provider/event |
| Queue | Bounded backlog, retry budgets, DLQs, and observability |
| Business worker | Concurrency limits and idempotent side effects |
| Logging | Redact credentials/signatures, cap PII and log sizes |

### 16.2. Rate Limits Do Not Replace Signatures

Capping at 100 requests/second mitigates DoS, yet **a single forged request** suffices to corrupt shipment state if verification is skipped. Conversely, validating HMACs at 10,000 requests/second does not mean the receiver has capacity to ingest and process all of them.

**Authentication and availability** are separate goals. Both signature verification, authorization, and capacity protections are needed.

### 16.3. Never Use Origin/CORS to Authenticate Webhooks

Webhooks are typically **server-to-server HTTP**, not browser requests subject to same-origin rules. `Origin` may be absent or forged; CORS does not protect public webhooks. Firewalls/mTLS provide network/connection layers while still requiring event-level policies.

### 16.4. Watch Response Times and Dead-Letter Queues

If a verified event encounters a prolonged business snag (e.g., shipment not yet created due to sync ordering), do not hold the HTTP connection open for tens of minutes. Durably persist the event as `PENDING_RECONCILIATION`, enqueue within bounds, and ACK per contract. **ACK only when recovery/reconciliation and authorization are genuinely ensured**, never using queues as a place to lose events.

A DLQ does not make an event safe or valid; it holds unprocessable items for operators or automated recovery under data-retention and security policies.

## 17. Observing, Auditing, and Reconciling Webhooks End-to-End

### 17.1. One HTTP Request Is Not Always One Business Event

Identifiers serve distinct goals:

| Field | Scope | Example Purpose |
| --- | --- | --- |
| `requestId` | One HTTP delivery hop to receiver | Trace request across gateway and logs |
| `deliveryId` | One provider HTTP send attempt | Reconcile provider retry counts |
| `eventId` | One provider logical event | Deduplicate redelivered requests |
| `providerId` | Verified sender identity | Scope IDs and sender permissions |
| `shipmentId` | Business object | Check permissions, state, and relations |
| `businessOperationId` | One specific side effect | Prevent duplicate invoices/SMS/labels across worker retries |

**Request ID** may differ on every retry; **event ID** stays stable. Never use an ingress-generated `X-Request-Id` as a logical-event dedup key, and never use `shipmentId` to suppress subsequent valid events about that shipment.

### 17.2. Metrics to Track Separately

| Signal | What It Detects |
| --- | --- |
| `webhook_received_total` by provider and event type | Total inbound deliveries and traffic mix |
| `webhook_signature_invalid_total` | Bad signatures, key mismatch, or spoofing |
| `webhook_timestamp_rejected_total` | Out-of-window replays or clock skew |
| `webhook_unknown_key_total` | Broken key rotation or forged `keyId` |
| `webhook_deduplicated_total` | Valid duplicate deliveries |
| `webhook_event_id_conflict_total` | Same event ID with differing logical payloads |
| `webhook_business_denied_total` | Valid sender lacking permission on resource/event type |
| `webhook_inbox_commit_failed_total` | Failures preventing safe ACK |
| `webhook_processing_lag_seconds` | Elapsed time from `receivedAt` to business `processedAt` |
| `webhook_queue_depth` and DLQ depth | Backlogs, slow workers, or stuck events |
| `webhook_business_replay_skipped_total` | Duplicate side effects blocked at consumer |
| `webhook_last_verified_at` by provider | Provider silence or widespread signature breakage |

Metric names are illustrative. Never put **raw event IDs, phone numbers, addresses, tokens, signatures, or bodies** into metric labels, as they explode cardinality and leak data. Use bounded labels: configured provider, event type group, verification result, and error category.

### 17.3. What to Log for Investigations While Protecting Secrets

You can log:

```json
{
  "requestId": "req-7731",
  "providerId": "carrier-platform-A",
  "eventId": "evt-carrier-0192",
  "eventType": "shipment.delivered",
  "verificationResult": "VERIFIED",
  "acceptanceResult": "DURABLY_ACCEPTED",
  "dedupResult": "FIRST_SEEN"
}
```

Include these fields only within organizational log-access rules. **Never log shared HMAC secrets, private keys, bearer tokens, or PII-rich request bodies.** For invalid signatures, log high-level failure reason codes instead of dumping full signatures and raw bodies; forensic evidence needs a separately access-controlled store.

### 17.4. Provide a Reconciliation Path When Events Go Missing

Signatures and dedup protect **deliveries that arrive and process under the contract**. Events can still go missing if the provider fails to send, the subscription is disabled, inbox storage fails before saving, or retries expire.

For critical business states, maintain:

- Resource lookup APIs from the **authoritative source**.
- Scheduled or anomaly-triggered reconciliation.
- Alerts when deliveries from a provider go silent abnormally.
- Controlled replay by event ID / operation ID from the provider if supported.
- Snapshot state-update rules when events are missed, guarding against overwriting newer versions.

**Webhooks are not an unconditionally reliable synchronization bus.** They are notifications delivered under bounded guarantees; long-term accuracy requires reconciliation against the source system.

## 18. Signature, Replay, and Business Test Matrix

Tests below assume the sample contract: HMAC-SHA256, signing input `ASCII(timestamp) + "." + rawBodyBytes`, bounded body, timestamp window, event ID inside signed JSON, dedup namespace `(verifiedProviderId, eventId)`. **Adapt assumptions to the real provider's contract.**

| Test ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| A01 | Webhook signed with right provider secret, unaltered raw body | Origin verified, proceeds to validation/policy |
| A02 | Request missing signature | Rejected, no business write |
| A03 | Signature off by one byte | Rejected, not written to inbox as verified |
| A04 | `shipmentId` modified in body after signing | Signature mismatch |
| A05 | `eventType` modified in body after signing | Signature mismatch |
| A06 | Timestamp header altered while old signature kept | Signature mismatch when timestamp is in signing input |
| A07 | Provider uses key/algorithm outside allowlist | Verification fails |
| A08 | Request specifies new key URL outside config | Arbitrary key not fetched, no SSRF |
| A09 | Same JSON object with altered whitespace or key order post-signing | Signature fails; never re-serialized to "fix" |
| A10 | Valid body containing Vietnamese Unicode | Verified against exact **raw UTF-8 bytes** per contract |
| A11 | Malformed hex or wrong-length signature header | Gracefully rejected, no crash |
| A12 | Two conflicting timestamp headers | Rejected or handled per strict single-header rule |
| A13 | JSON with duplicate keys parsed differently by libraries | No split authority; ambiguous representation rejected |
| A14 | Valid signature yet JSON violates schema | Business handler not executed |
| A15 | IP in allowlist yet invalid signature | Still rejected |
| A16 | Valid HTTPS request without sender credentials | Still rejected |
| R01 | Timestamp inside window, valid signature | Proceeds to dedup, not blindly treated as new |
| R02 | Timestamp too old | Rejected per freshness policy |
| R03 | Timestamp too far in future | Rejected; clock-skew metric recorded |
| R04 | Timestamp in milliseconds instead of seconds | Not mistakenly accepted as Unix seconds |
| R05 | Replay exact HTTP body + signature inside window | Side effects not re-run thanks to dedup |
| R06 | Sender re-signs delivery with fresh timestamp and same event ID | Recognized as same logical event, not reprocessed |
| R07 | Sender reuses event ID for different logical body | Conflict/quarantine per policy, never silently swapped |
| R08 | Two different providers emit identical event IDs | Dedup namespaces do not collide |
| R09 | Same shipment receives two event IDs for two valid states | Not wrongly dropped because of shared shipment ID |
| R10 | Dedup TTL expired while provider replays very old event | Handled per retention/reconciliation; no policy-violating side effects |
| R11 | Receiver restarts after ACKing event | Inbox/outbox and results survive durably |
| R12 | Two deliveries with same key hit two instances concurrently | Unique constraint / transaction prevents dual acceptance |
| R13 | Worker processes event then crashes before queue ACK | Redelivery produces no duplicate business side effects |
| B01 | Carrier A signs event for shipment assigned to Carrier B | Object-level authorization rejects |
| B02 | Event type outside sender's permissions | Privileged handler not invoked |
| B03 | Body self-declares `tenantId`/`ownerId` differing from server config | Permissions or ownership not changed by input |
| B04 | `IN_TRANSIT` event arrives after `DELIVERED` | Does not regress state against state machine |
| B05 | Event version 12 arrives after version 13 | Does not overwrite newer state under version semantics |
| B06 | Two distinct event IDs representing one reward grant | Business dedup/uniqueness stops double credit |
| B07 | Event for deleted shipment or revoked assignment | Handled per current policy; not blindly allowed |
| O01 | Inbox/DB fails to commit | No fake `2xx` ACK returned |
| O02 | Receiver commits inbox/outbox yet HTTP ACK is lost | Provider retries and receiver safely ACKs duplicate |
| O03 | Old and new keys both valid during rotation overlap | Valid per policy, no identity mix-up |
| O04 | Old key already revoked | Rejected even with fresh timestamp |
| O05 | Provider secret compromised and rotated | Signatures from compromised key rejected immediately |
| O06 | Body exceeds size limit | Blocked early without unbounded RAM allocation |
| O07 | Flood of invalid-signature requests | Rate/concurrency protections keep receiver healthy |
| O08 | Slow worker while sender has short timeout | ACK after durable accept, do not wait for long side effects if async contract |
| O09 | Queue full / at capacity | Backpressure and proper error response, never accept and drop |
| O10 | Provider replays hours later | Handled per re-signed timestamp contract and dedup retention |
| O11 | Migrating from HMAC to new signature scheme | Only configured algorithms/versions/keys accepted |
| O12 | Event missed due to subscription failure | Reconciliation detects state divergence |

### 18.1. Generating Test Signatures Properly

Use **fixed raw-body byte fixtures**, controllable test-clock timestamps, and **fake test-only secrets**. In tests, compute MACs using real crypto libraries matching the signing recipe; never hardcode plausible-looking strings that fail real inputs.

Example test input fixture:

```text
providerId = "carrier-test"
secret = test-only-secret-loaded-from-fixture
timestamp = fixedFakeClockNowInUnixSeconds()
rawBody = UTF8('{"eventId":"evt-0192","eventType":"shipment.delivered","shipmentId":"SHP-9027"}')
signedBytes = ASCII(timestamp) || "." || rawBody
signature = Hex(HMAC_SHA256(secret, signedBytes))

assert verify(timestamp, rawBody, signature) == VERIFIED
assert verify(timestamp, rawBody + ASCII(" "), signature) == REJECTED
assert verify(timestamp + 1, rawBody, signature) == REJECTED
```

In replay tests, **never assert only HTTP response statuses**. After two deliveries, assert that state transitions, outbox events, SMS messages, invoices, or labels were created **once** per contract. Under DB failures, verify both error responses and subsequent successful provider retries.

### 18.2. Negative Tests Must Target Exact Boundaries

Verify:

- Unverified requests **never create inbox records** marked VERIFIED.
- Verified yet unauthorized events **never mutate resources**.
- Valid late events **never overwrite newer versions**.
- Events ACKed after durable commit whose workers crash **still recover safely**.
- Re-signed retries **never turn an old logical event into a new event**.
- Replayed events with spoofed ID headers while signed body IDs stay unchanged **never bypass deduplication**.

These tests isolate **message authenticity**, **replay defense**, and **business correctness** as independent assertions.

## 19. Gherkin Scenarios: Genuine Webhooks, Forged Webhooks, and Lost-ACK Retries

```gherkin
Feature: Carrier webhook source authentication and anti-replay

  Scenario: Properly signed webhook updates authorized shipment
    Given carrier CAR-17 has an active signing secret
    And shipment SHP-9027 is assigned to CAR-17
    And event evt-0192 is signed over timestamp and raw body
    When the receiver receives the HTTP POST within the time window
    Then the receiver verifies the signature successfully
    And the receiver verifies carrier permission on the shipment
    And the event is durably persisted before ACK

  Scenario: Payload altered while keeping signature
    Given the provider signed event evt-0192 for SHP-9027
    When the body shipmentId is changed to SHP-OTHER
    And the signature is not recomputed
    Then the receiver rejects the signature
    And no shipment update occurs

  Scenario: Replay within timestamp window
    Given event evt-0192 was already accepted and processed
    And the signature and timestamp remain within the window
    When the same event is sent again
    Then the receiver verifies that delivery's signature
    And recognizes eventId already exists in the provider's inbox
    And does not re-execute business side effects
    And ACKs the duplicate per contract

  Scenario: Server accepts event yet response is lost
    Given the receiver committed durable inbox and outbox for evt-0192
    And the 202 response never reached the provider
    When the provider retries the same event in a valid delivery
    Then the receiver does not create a second business job
    And the provider receives a 2xx acceptance per contract

  Scenario: Webhook signed by another carrier
    Given the verified key belongs to CAR-91
    And shipment SHP-9027 is assigned only to CAR-17
    When CAR-91 sends shipment.delivered for SHP-9027
    Then the signature may be valid for CAR-91's identity
    But the receiver rejects because the sender lacks permission on the shipment
    And shipment status remains unchanged

  Scenario: Signature still valid yet timestamp too old
    Given an old delivery with valid raw body and signature
    When the request is replayed past the allowed window
    Then the receiver rejects per freshness policy
    And does not invoke the business handler
```

## 20. Practice Scenario: Delivery Event Sent Four Times

A marketplace integrates with carrier `CAR-17`. Hypothetical contract:

- Carrier uses **HMAC-SHA256** with a per-merchant-account secret.
- Sender signs **ASCII Unix timestamp + dot + raw UTF-8 JSON body**.
- Receiver accepts deliveries signed no more than **300 seconds** before receipt and no more than **60 seconds** in the future.
- Logical event ID sits in the signed body and stays constant across provider retries.
- Events follow **at-least-once** delivery for up to **48 hours**, re-signed on each delivery attempt.
- Receiver ACKs `2xx` after durable persistence and processes asynchronously.

Suppose the event:

```json
{
  "eventId": "evt-DELIVERED-731",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "carrierId": "CAR-17",
  "occurredAt": "2026-11-27T09:00:00Z",
  "sequence": 12
}
```

Illustrative timeline:

| Attempt | What Happens | What Receiver Observes |
| --- | --- | --- |
| **1** | Validly signed event sent at 09:01 | Receiver commits inbox/outbox, yet ACK is lost |
| **2** | Provider re-signs at 09:02 | New signature valid, event ID **unchanged** |
| **3** | Old HTTP delivery replayed at 10:30 | Original 09:01 timestamp past window |
| **4** | Valid provider retry at 10:31, re-signed at new time | Fresh timestamp valid, yet event ID already exists |

### 20.1. Self-Analysis Questions

1. Should Attempt 1 count as received if the durable inbox committed yet the client/provider missed the ACK?
2. Why must Attempt 2 re-verify the signature even though the event ID is a duplicate?
3. If Attempt 2 has the exact same raw HTTP body yet a new timestamp/signature, is deduplicating by **full-request hash** appropriate?
4. Which check blocks Attempt 3? If an attacker replays within 30 seconds instead, what extra control is needed?
5. For Attempt 4, why does a fresh timestamp not mean sending a second SMS?
6. If the receiver caches event IDs for only 5 minutes while the provider retries for 48 hours, what risk arises?
7. If another carrier signs an event for `SHP-9027`, should a valid signature allow updating status?
8. If `sequence=11` arrives after `sequence=12` was already applied, what policy prevents state regression?
9. Why is `occurredAt` at 09:00 not the sole basis for checking freshness of the 10:31 delivery?
10. If the job was recorded yet the outbox failed to emit due to a worker crash, how should recovery run without treating the event as brand new?
11. If logs accidentally expose a merchant's HMAC secret, what else must be done besides changing user passwords?
12. If `DELIVERED` triggers COD payout or sends an email, what guards side effects against duplication?
13. If the same event ID is validly signed with two different bodies on retries, how should the server treat it differently from merely updated timestamps/signatures?
14. If the backend returns `503` because inbox commit failed, should the provider treat it as retryable or definitely accepted?
15. If a gateway parses and re-serializes JSON before the service verifies HMAC, what is the risk?

### 20.2. Guided Answers

**Questions 1–3:** Inbound is accepted if the receiver holds proof of **durable commit**. Retries must be verified like any request; the event ID inside the signed payload enables deduplication. Hashing the entire HTTP request fails when providers re-sign deliveries for the same logical event.

**Questions 4–6:** Signed timestamps block out-of-window deliveries; in-window replays require event deduplication. Retention must match **how long providers can resend**, or rely on more durable persistence/reconciliation. Compromised secrets allow forging fresh signatures at any time, requiring rotation and audits.

**Questions 7–9:** Signatures authenticate the provider, while **authorization** decides which carrier can modify which shipment. Sequence/version and state machines protect business ordering; `occurredAt` is not the delivery signing time, so it does not prove delivery freshness by itself.

**Questions 10–12:** Durable inbox/outbox with recovering workers; downstream consumers need idempotency/unique business keys. Stop trusting the leaked HMAC secret immediately; revoke, reissue, and audit potentially forged events.

**Questions 13–15:** Same ID with different logical event content requires quarantine/conflict rather than ignoring or silently applying; `503` before commit does not mean accepted, so retry per contract. Gateway-modified raw bodies break signing-byte verification or cause split parsing interpretations.

## 21. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "The webhook URL is secret, so no authentication is needed." | URLs can leak; verify origin per contract |
| "Using HTTPS proves the carrier sent the webhook." | TLS usually authenticates the destination server, not the business sender |
| "An IP allowlist proves the provider signed the payload." | IPs are only a network layer; signatures bind signed content |
| "A valid signature proves the event was never seen before." | Validly signed messages can be replayed |
| "Signed timestamps eliminate the need for dedup." | In-window replays still pass freshness; need event identity |
| "Event ID alone stops every replay." | IDs must be authenticated, and dedup must be atomic and retained long enough |
| "Duplicate event IDs can skip signature verification." | Every external delivery still needs verification |
| "Changing JSON whitespace does not affect HMAC." | Under raw-byte signing, even one changed byte alters the signature |
| "Parsing and stringifying before verify is always safe." | Can alter signed bytes or introduce parser ambiguity |
| "HMAC secrets are just public IDs." | Secrets can forge signatures; protect and rotate them |
| "Both public and private keys must be hidden." | Verification public keys are typically public; private keys must stay secret |
| "Fetch keys from whatever URL `keyId` in the request points to." | Select only from pre-configured trusted keys/sources |
| "A valid signature means the carrier can edit any shipment." | Enforce object-level authorization and action policies |
| "A unique inbox makes the whole system exactly-once." | External side effects need their own idempotency and reconciliation |
| "`2xx` always means SMS and DB finished updating." | ACK may indicate durable acceptance only |
| "`202` works even before the queue persists the job." | Never ACK success before meeting acceptance commitments |
| "`403` makes every provider stop retrying." | Retry policies belong to the sender's contract |
| "A shipment should process only one event ever." | One resource can have many valid distinct events |
| "Later-arriving events are definitely newer." | Deliveries can lag or reorder; enforce versions/state machines |
| "Rotating the HMAC secret undoes forged events." | Reconcile and remediate side effects that already ran |

## 22. Design and Handoff Checklist for Webhook Contracts

**Webhook provider:**

1. Publish delivery endpoints and supported **authentication methods**: HMAC, asymmetric signatures, mTLS, or combinations.
2. Specify **exact byte-level signing input**, charset, canonicalization, algorithm, signature encoding, and headers.
3. Ensure freshness timestamps have explicit units and sit inside signed content.
4. Provide a **stable logical event ID** across retries; distinguish any separate delivery ID.
5. Publish retry policies, timeouts, ordering/duplicate behavior, max windows, and manual replay options.
6. Publish schemas/versions, event-type permissions, and non-breaking evolution rules.
7. Provide key/secret provisioning, rotation, and revocation without unplanned disruption to valid deliveries.
8. Provide reconciliation or source-status lookup APIs for missed events when appropriate.

**Webhook receiver:**

1. Accept only published methods, routes, content types, body/header sizes, and algorithms.
2. Verify **raw bytes or canonical form per contract**; never parse/serialize arbitrarily before verifying raw-body signatures.
3. Load secrets/public keys from **trusted configuration**; never trust request-supplied key URLs or algorithms.
4. Compare MACs safely and handle malformed signatures or unknown versions cleanly.
5. Validate signed timestamps, clock skew, and time windows; separate event time from delivery time.
6. Use only **integrity-protected** event/header IDs for anti-replay.
7. Deduplicate **atomically and durably** by provider and logical event ID, with retention covering retries.
8. Detect identical event IDs carrying conflicting logical payloads instead of silently picking one.
9. Sender authentication **does not replace** authorization over resources, tenants, fields, and event types.
10. Process events idempotently with version/ordering policies preventing stale overwrites.
11. Use reliable inboxes/outboxes/queues when ACKing prior to processing; return `2xx`/`202` only after committed acceptance.
12. Never treat lost responses as meaning webhooks went unrecorded; accept retries and ACK duplicates safely.
13. Bound concurrency, rates, body size, JSON depth, processing time, retry budgets, and DLQs.
14. Never log raw secrets, private keys, raw signatures, or policy-prohibited PII payloads.
15. Test forged signatures, single-byte tampering, stale/future timestamps, in-window replays, concurrency, and key rotation.
16. Test that external side effects (emails, invoices, notifications, payouts) never duplicate.
17. Emit metrics for verified/invalid/replayed/failed/inbox commits and real processing lag.
18. Maintain playbooks for leaked secrets, missed events, provider silence, broken rotations, and source reconciliation.
19. Manage compatibility when changing schemas, signing versions, or event ID semantics; test both sides before rolling out.

## 23. Summary

**Webhook source authentication** begins with an explicit signing contract: which keys are trusted, which bytes are signed, which algorithms are allowed, and how receivers verify exact raw bodies or canonical forms. **HMAC** relies on shared secrets, while asymmetric signatures use sender private keys and receiver-trusted public keys; both demand key-lifecycle hygiene, TLS, and strong policies.

**Anti-replay protection** requires multiple layers: timestamps protected inside signing inputs to cap delivery age, authenticated logical event IDs to catch in-window replays and re-signed retries, durable inboxes with uniqueness/transactions to prevent races, and idempotent business logic to prevent duplicate side effects upon redelivery. Valid signatures must still pass **per-resource sender authorization** and state-machine/version checks.

Finally, returning HTTP `2xx` must reflect **the exact acceptance level committed by the API**, never implying business processing finished without proof. When senders and receivers publish signing contracts, replay windows, retry/ACK semantics, and reconciliation paths, webhooks become an asynchronous integration channel that is **verifiable, resilient, and scalable without sacrificing data correctness**.
