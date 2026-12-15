# Webhook signature

## 1. What do webhook signatures protect?

In the **Communication security** chapter, a webhook signature is a mechanism enabling the recipient to verify whether a webhook notification was created by a principal holding the right key and whether protected components remain intact.

A webhook is typically an HTTP request initiated by another system when an event occurs, such as document completion, order status change, or finished background work. The receiving endpoint may need to be externally exposed, while a forged request could cause the application to alter data.

A requirement like "webhooks must be signed" is insufficient. Specify:

- Which bytes and fields are protected.
- Which sender, endpoint, and environment the key belongs to.
- How timestamps, algorithm versions, and headers are handled.
- How replays are blocked while still accepting valid retries.
- When success may be returned and how duplicate side effects are prevented.
- What evidence connects the received request to the business decision.

The lesson's goal is to turn communication risk into a requirement chain:

**Event source → key scope → protected data → verification → replay protection → business handling and audit.**

Header names, message formats, thresholds, and lifetimes in this lesson are an **illustrative profile for a hypothetical system**, not a universal protocol across all providers. When integrating with a real system, follow that provider's exact signing and delivery contract.

## 2. Distinguishing integrity, origin, and other controls

### 2.1. HMAC and asymmetric signatures

In many integrations, a "signature" is an HMAC authentication tag computed from a shared secret. Any party holding the secret can both generate and verify this tag.

With asymmetric signatures, the sender uses a private key and the recipient verifies using a trusted public key. Key distribution, algorithm selection, and rotation must be specified accordingly.

The two models do not share identical properties:

| Property | HMAC | Asymmetric signature |
|---|---|---|
| Secret used to create message tag | Shared secret | Signer's private key |
| Data needed to verify | Also requires the secret | Trusted public key |
| Can the recipient forge a valid tag? | Yes, if holding the same secret | No, not from the public key alone |
| Concerns to manage | Secret scoping, exposure, and distribution | Public-key origin, key-ID mapping, and key lifecycle |

Never treat HMAC as non-repudiation proof distinguishing which of the two secret-holders created a message. Likewise, never invent a custom hash-concatenation scheme to replace HMAC or a chosen signature algorithm.

### 2.2. Signatures do not encrypt content

A signed payload remains readable without an encrypted channel. Webhooks require HTTPS with proper server-identity verification and TLS policy to protect data in transit.

HTTPS does not replace message authentication under the webhook contract. Conversely, signatures do not replace server authentication, endpoint authorization, or log data protection.

### 2.3. A signature does not prove business authorization

A validly signed event proves only properties according to the key model and signed data. The recipient must still verify:

- Whether the event type is enabled for processing.
- Whether the sender is authorized to notify for this tenant and object.
- Whether the data is valid and consistent with current state.
- Whether the event was already processed, arrived late, or arrived out of order.

A partner's secret must never become arbitrary authority to update all resources.

## 3. Threat model and message contract

| Risk | Impact | Specification direction |
|---|---|---|
| Forged request from the Internet | Unauthorized business state change | Verify message with properly scoped key |
| Tampered payload or decision fields | Alters target object, quantity, or status | Define complete protected data scope |
| Replayed valid request | Triggers side effects multiple times | Protected timestamp and durable deduplication |
| Swapped endpoint or tenant | Uses valid message in another context | Bind audience and key scope |
| Retry after lost response | Re-processes an already-committed event | Stable event identity, inbox, and idempotency |
| Arbitrary key ID or algorithm | Selects disallowed key or mode | Profile allowlist, trusted lookup, no fallback |
| Parser or proxy mutates bytes | False rejections or verifying wrong content | Preserve bytes and align encoding rules |
| Exposed secret | Forged messages carry valid auth tags | Secret isolation, revocation, rotation, and reconciliation |

The contract must define **logical event** and **delivery attempt** separately. One event may be delivered multiple times, each with a new timestamp and signature yet the same event ID and event content.

Do not use a proxy request ID as the event ID if each retry receives a new request ID. Conversely, never treat a field self-declared by an unverified request as grounds for business updates prior to verification.

## 4. Illustrative HMAC profile and protected data

### 4.1. Components

Example endpoint accepts only `POST` with JSON payloads and no compressed content encoding. Each endpoint configuration pre-defines the producer and `endpoint_id` from a trusted source.

The sender may supply headers:

```http
Webhook-Version: v1
Webhook-Key-Id: key_prod_a
Webhook-Timestamp: <unix_timestamp_seconds>
Webhook-Event-Id: evt_001
Webhook-Signature: <64_lowercase_hex_characters>
Content-Type: application/json
```

Values in `<...>` are placeholders, not valid signatures or timestamps for deployment.

The profile specifies:

- `endpoint_id`, `key_id`, and `event_id` are ASCII strings of bounded length and character set containing no newlines.
- Timestamp is a Unix integer in seconds in canonical decimal form, with no sign, whitespace, or leading zeros.
- Each security header may appear at most once; never merge ambiguous values.
- Version `v1` uniquely fixes HMAC-SHA-256 and representation rules.
- Signature is 32 bytes encoded as exactly 64 lowercase hex characters.
- Secret is high-entropy random material provisioned via secret management; the example uses 32 cryptographically random bytes.

The server never lets requests select another algorithm outside the profile. Key ID serves solely to look up an already-configured key within the exact scope, never as an address to fetch arbitrary keys.

### 4.2. Byte string used for HMAC

Let `LF` denote the newline byte and `||` denote byte concatenation:

```text
signed_bytes =
    ASCII("whsig-v1") || LF ||
    ASCII(endpoint_id) || LF ||
    ASCII(key_id) || LF ||
    ASCII(timestamp) || LF ||
    ASCII(event_id) || LF ||
    raw_body

tag = HMAC-SHA-256(secret, signed_bytes)
signature = lowercase_hex(tag)
```

Fields preceding the body are constrained so they cannot contain delimiters. The body is the trailing segment whose length is determined by HTTP framing, eliminating any need to infer boundaries from parsed JSON.

This is an illustrative profile with its own rules. Never apply this formula in place of a partner's actual protocol formula.

### 4.3. What exactly does `raw_body` mean?

In this profile, `raw_body` is the payload bytes delivered by the HTTP server after transport framing removal, prior to JSON parsing or content canonicalization. HTTP chunk boundaries are not signed.

Because the profile rejects compressed content encodings, no decompression step alters bytes before verification. If an integration supports other encodings, the contract must specify which side signs which representation.

Transformations like changing whitespace, reordering JSON fields, changing newlines, or decoding and re-encoding Unicode alter bytes and change the HMAC. Never parse JSON and re-serialize to guess what bytes the sender signed.

Middleware or proxies must not alter the protected representation without corresponding design. Test with actual bytes across the entire delivery path.

### 4.4. Binding to context

`endpoint_id` is obtained by the receiver from authoritative route configuration rather than trusting a caller-declared audience. That prevents a message intended for one endpoint from automatically working on another endpoint with the same schema.

Keys must also bind producer, environment, and endpoint per policy. Do not share one secret across all tenants and environments merely to reduce configuration count.

With a fixed JSON profile, non-contract Content-Types and methods are rejected rather than used to pick another parser. Parameters capable of altering business logic must lie inside protected data or be safely bound by contract, never added at execution time from an unsigned header.

## 5. Receiver verification workflow

### 5.1. From intake to decision

A pipeline may consist of:

1. Check route, method, Content-Type, encoding, and header limits.
2. Read body via bounded streaming, preserving exact bytes for verification.
3. Validate header syntax, version, and signature format.
4. Look up key in trusted configuration for the exact producer and endpoint.
5. Reconstruct `signed_bytes` per exact profile.
6. Compare tag using the cryptographic library's constant-time verification function.
7. Check timestamp window against an authoritative clock.
8. Parse and validate schema, event ID, event type, and business scope.
9. Record the event under deduplication rules before acknowledging durable receipt.

Requests may be rejected early for syntax, size, or out-of-contract values. However, never treat unverified fields as authoritative grounds to update data or grant permissions.

### 5.2. Proper tag comparison and input control

Decode tags strictly for length and character set before byte comparison. Never accept missing signatures, unsupported multi-values, or truncated strings.

Use appropriate library HMAC and tag-comparison functions. Never write custom string comparisons that short-circuit on the first differing character.

Constant-time tag comparison does not mean the entire endpoint must respond in identical wall-clock time for every request. Syntax checks, bounds, and lookup controls remain necessary to cap processing costs.

Never try every secret in the system when a key ID does not exist. If a transitional key set is supported, that set must be bounded and belong to the same trust scope.

### 5.3. Parsers must not execute business logic prior to verification

Preserving raw body does not mean buffering unbounded requests in memory. Bounded reads or controlled buffers may be used by design.

Even after a valid signature, parse with explicit rules: schema, depth, field lengths, types, and duplicate-field handling. Never let different parsers choose different values for the same security-relevant field.

If event ID appears in both a protected header and the body, both values must match per contract. Permitted producer principals and tenants must never be taken arbitrarily from the body; they must bind to sender configuration and policy.

### 5.4. Pseudocode

```text
receive_webhook(request):
    enforce_route_method_media_type_and_size_limits(request)
    raw_body = read_bounded_body_without_json_transformation(request)

    fields = parse_strict_signature_headers(request)
    profile = require_supported_version(fields.version)
    endpoint = trusted_endpoint_configuration(request.route)
    key = require_eligible_key(endpoint.producer, endpoint.id, fields.key_id)

    expected_tag = hmac_sha256(key, build_signed_bytes(
        endpoint.id, fields.key_id, fields.timestamp,
        fields.event_id, raw_body
    ))

    if not constant_time_verify(expected_tag, decode_strict_tag(fields.signature)):
        return authentication_failure

    verify_signed_timestamp_against_trusted_clock(fields.timestamp)
    event = parse_and_validate_event_schema(raw_body)
    verify_event_identity_and_authorized_business_scope(event, fields, endpoint)

    result = persist_or_find_event_atomically(
        producer=endpoint.producer,
        endpoint=endpoint.id,
        event_id=fields.event_id,
        body_digest=server_computed_digest(raw_body),
        trusted_verification_record=verification_context
    )

    return delivery_receipt_after_durable_result(result)
```

Pseudocode expresses responsibilities, not deployable code verbatim. Key expiration, input formatting, persistence states, and conflict outcomes require concrete rules.

Never execute business side effects mid-pipeline simply because HMAC passed. The intake gate must also enforce schema, scope, and deduplication.

## 6. Replay protection and handling duplicate deliveries

### 6.1. Timestamps must be protected

If timestamps lie outside signed data, a replayer can replace them with the current time. In the illustrative profile, the timestamp is an HMAC component.

Example receiver acceptance:

```text
now - 300 seconds <= signed_timestamp <= now + 60 seconds
```

Both boundaries are inclusive in this example. Specify units, clocks, skew, and behavior when clocks are out of bounds.

This window limits acceptance of overly stale deliveries, yet does not stop the same request from being sent repeatedly within 5 minutes. Nor does it know whether the event already altered data.

### 6.2. Stable event IDs and durable receipts

A deduplication key may be:

```text
(producer_principal_id, endpoint_id, event_id)
```

Never use key ID as the sole producer identity because producers rotate keys. If rotating keys changed the deduplication namespace, the same event could be reprocessed.

For the same logical key:

- Absent: record a new event.
- Present with identical immutable payload: return the appropriate receipt without creating new side effects.
- Present with differing payload: reject or route to reconciliation as a conflict; never silently overwrite.

The example profile requires retries to preserve exact body bytes. Senders must persist the event and finalized byte representation rather than re-serializing differently on each attempt. If a system permits representation or content changes across retries, define another deterministic comparison; never blindly apply raw-body digest rules.

### 6.3. Valid retries differ from uncontrolled replays

In this profile, each redelivery has a fresh timestamp and signature while preserving event ID and body:

```text
Attempt 1: event_id=evt_001, body=B, timestamp=T1, signature=S1
Attempt 2: event_id=evt_001, body=B, timestamp=T2, signature=S2
```

If attempt 1 committed the receipt yet lost the response, attempt 2 is still verified and receives the existing receipt. Never skip verification merely because the event ID already exists; otherwise anyone knowing an ID could hit the endpoint without origin proof.

Replaying an old request inside the window can still verify, yet must only be absorbed as a duplicate delivery. Past the window, an old timestamp must not bypass authentication even if the ID was seen before.

### 6.4. Event age and deduplication retention

Delivery timestamp is not when the event occurred. A retry signed today may carry an event several days old.

Example supplemental policy:

- Body carries immutable `occurredAt`, protected by HMAC.
- Reject events older than 72 hours or occurring more than 60 seconds in the future.
- Retain deduplication receipts at least 7 days from initial receipt.
- Producers must never reuse an event ID for a different event.

These horizons must align with the retry contract. Event-age bounds prevent an expired receipt from letting an old event be accepted as new simply because the sender generated a fresh signature.

Without reliable event-age bounds or when longer historical replays are needed, build dedicated replay mechanisms and durable business invariants. Never assume a deduplication-cache TTL handles all replays.

### 6.5. Inbox and side effects

Recording receipts must be atomic by deduplication key. Two concurrent requests both reading "absent" and both processing breaks the objective.

Designs commonly separate:

```text
Verified request
  -> Durable inbox, unique by event identity
  -> State-driven worker
  -> Business changes and outbox
  -> External side effects per idempotency/reconciliation contract
```

Within the same transactional store, business updates and inbox completion markers must coordinate appropriately. When calling external systems, a local transaction cannot make HTTP calls and local updates atomic by itself.

Once the inbox stores verification evidence, internal workers rely on that trusted record. Do not re-apply the HTTP timestamp window as if queued internal work were a fresh Internet request; current business permissions and conditions still require checking per policy.

### 6.6. Event ordering is a separate requirement

Signatures do not make webhooks arrive in order. Deduplication likewise does not prevent an older event from overwriting newer state.

Object versions, sequence numbers, or reconciliation from an authoritative source may be needed. Base handling on the business contract rather than treating a newer delivery timestamp as proof of newer business state.

If querying back to the source is needed, endpoints and query rights must be defined safely. Never fetch an arbitrary URL inside a payload merely because the payload was signed by a partner.

## 7. Key lifecycle, proxies, and failure behavior

### 7.1. Scoped secret management

Secrets must be generated from suitable randomness, distributed via secret management, and granted only to components that sign or verify.

Specify storage encoding. A base64-represented secret must be decoded per contract to obtain exact bytes; never use the display string as the key unless the profile specifies doing so.

Never put secrets in URLs, webhook bodies, repositories, deployment images, or logs. Each producer, endpoint, and environment needs distinct key scope so one key incident does not spread unexpectedly.

With asymmetric signatures, public keys are not secret, yet their origin must be trusted. Never trust a public key or key-fetch URL supplied by an unverified request itself.

### 7.2. Rotation and revocation

A plan may distinguish:

- Active signing key.
- Old key still valid for verification during transition.
- Key whose verification authority expired.
- Key revoked due to incident.

Coexistence windows must be bounded, tested, and must not change the event's producer identity. Senders may sign retries with the new key while keeping the old event ID and body.

If a key is compromised, do not automatically trust it through the routine transition window. Run procedures to block use, distribute status, investigate received events, and recover delivery under control.

Key ID is protected in the illustrative profile, yet lookup must still confirm it belongs to the right endpoint and producer and remains eligible for verification. A test key ID must never resolve to a production secret.

### 7.3. Preserving data across proxies and frameworks

Frameworks must give verifiers access to body bytes per contract. Middleware that parses JSON and replaces the body with re-serialized data destroys the original representation.

If verifying at a gateway before forwarding internally, define the trusted source of verification results and binding to actual processed content. Never accept a `signature_verified=true` header from the Internet.

If the gateway alters content after verification, the original signature does not prove the transformed representation. Require derived-lineage and protected internal context, or an appropriate authentication protocol for the downstream segment.

### 7.4. Responses and retries

The response contract must distinguish:

| Situation | Illustrative behavior |
|---|---|
| Unsupported syntax or schema | 4xx response per contract, no business processing |
| Unverifiable signature or freshness | Reject with sufficiently generic external message; log distinct cause |
| Same event ID, different payload | Report conflict and record for investigation; do not overwrite |
| New event committed to inbox | Return 2xx receipt per contract |
| Verified duplicate with identical content | Return appropriate receipt without creating new side effects |
| Unable to persist durably | Do not return success as if accepted; use transient error if appropriate |

In the example, `202 Accepted` means durably received for processing, not that business work finished. Producers must understand this exact meaning.

If the receipt committed yet the response was lost on the network, the producer may retry. The receiver must tolerate this rather than promising 2xx responses always reach the sender.

Backoff, retry limits, and delivery deadlines must be agreed by both sides. Never use authentication failures as grounds for infinite retries or switching to an unsigned endpoint.

## 8. Specification example: report-ready notification webhook

### 8.1. Context

A partner sends `report.ready` events to a registered endpoint on the document portal. Events apply only to tenants and reports that partner is permitted to announce.

Risk `R-WHS-01` is forged or replayed requests publishing the wrong report, issuing duplicate notifications, or updating the wrong tenant.

The example uses the HMAC profile above, a 1 MiB body limit, uncompressed JSON only, delivery timestamp at most 300 seconds in the past and 60 seconds in the future. Maximum event age is 72 hours, and receipts are retained at least 7 days.

Logical payload may include:

```json
{
  "eventId": "evt_001",
  "type": "report.ready",
  "occurredAt": 1790000000,
  "reportId": "report_17",
  "reportVersion": 3
}
```

Timestamp values illustrate schema only. Valid tests must use times within defined windows; never hardcode this static number as a currently valid message.

### 8.2. Verifiable requirement set

| ID | Requirement |
|---|---|
| SEC-WHS-01 | Endpoint accepts only allowlisted methods, media types, encodings, and profiles; actual received body bytes never exceed 1 MiB. Security headers have bounded lengths, syntax, and no ambiguous repetition. |
| SEC-WHS-02 | Receiver computes HMAC over the exact bytes and fields of the profile. Never parse/re-serialize JSON to substitute for signed raw bytes. |
| SEC-WHS-03 | Key ID looks up only in trusted configuration for that producer and endpoint. Wrong-environment, revoked, or expired-verification keys are rejected. |
| SEC-WHS-04 | Signature is strictly decoded and checked using an appropriate cryptographic library function; never accept missing, wrong-length, or fall back to unverified mode. |
| SEC-WHS-05 | Timestamp is protected data and must satisfy `now - 300 <= ts <= now + 60`. Out-of-bounds clocks or configs must have explicit handling behavior. |
| SEC-WHS-06 | Only post-verification may business parsing, schema checks, and sender-permission checks run. Event IDs in header and body must match; partners cannot pick out-of-scope tenants. |
| SEC-WHS-07 | Inbox is unique per producer, endpoint, and event ID; retries with identical body return receipts, differing bodies raise conflicts. Key rotation does not change the deduplication namespace. |
| SEC-WHS-08 | Accept only events with `occurredAt` within 72 hours and 60-second future skew per policy; retain receipts at least 7 days from first receipt. Producers never reuse IDs for distinct events. |
| SEC-WHS-09 | Acceptance response emits only after committing inbox and state sufficient to recover processing. Waiting for all external tasks is unnecessary before returning a receipt when using async processing. |
| SEC-WHS-10 | Concurrent requests for the same event must not produce two out-of-contract business outcomes. Business updates, inbox state, and outboxes coordinate per chosen transaction boundary. |
| SEC-WHS-11 | Worker retries, duplicate messages, or post-side-effect crashes must use stable operation identifiers and proper reconciliation. Never claim a local transaction guarantees once-only effects across all external systems. |
| SEC-WHS-12 | Late or out-of-order events must not overwrite newer report versions merely because delivery timestamps are newer. |
| SEC-WHS-13 | Key rotation, revocation, and cache windows must have versioning, deadlines, and test evidence. Never retain old secrets in the verification set indefinitely. |
| SEC-WHS-14 | Logs capture producer, endpoint, event reference, profile, key reference, verification decision, replay/conflict, and processing outcome; never log secrets, full signatures, or excess sensitive payloads. |

Freshness decisions use an authoritative clock. Never take the request-supplied timestamp as "current time" to validate itself.

A valid signature does not permit publishing a quarantined file or one belonging to an unshared user. `report.ready` events must link to the right report, version, and resource safety conditions before producing results.

### 8.3. Intake and processing boundaries

```text
Internet
  -> HTTPS endpoint and admission limits
  -> verifier per scoped profile/key
  -> schema, event freshness, and sender permissions
  -> inbox commit
  -> 202 receipt
  -> worker reads trusted inbox
  -> conditional update by reportVersion
  -> outbox/notification with proper duplicate handling
```

If the inbox store is unavailable, never skip this step and execute business logic directly. If backlogs grow, apply backpressure and storage limits; never relax authentication to improve acceptance rates.

## 9. Testing criteria and evidence

### 9.1. Build fixtures true to contract

Use dedicated test secrets, controllable clocks, and a signer independent of the verifier when possible. Prepare fixed body bytes, signed fields, and expected tags to catch shared bugs implemented on both sides.

Tests must traverse actual proxies and middleware to confirm the verifier reads the exact representation. Never only invoke an HMAC helper directly on hand-crafted JSON strings.

### 9.2. Verification matrix

| Test case | Setup and stimulus | Expected result |
|---|---|---|
| T01 — Valid message | Matches profile, endpoint, key, timing, and scope | Commits one inbox record and returns receipt per contract |
| T02 — Tampered protected field | Change timestamp, event ID, key ID, or audience keeping old tag | Verification fails; creates no side effects |
| T03 — Altered body byte | Flip one byte or JSON whitespace without re-signing | Tag mismatch; never re-serialize JSON to treat message as "valid" |
| T04 — Invalid headers | Missing, repeated, oversized, wrong-length signature, or non-canonical timestamp | Controlled rejection; never picks a convenient value at random |
| T05 — Wrong profile or key | Non-allowlisted version, key ID outside endpoint, or revoked key | No fallback; never iterates through all system secrets |
| T06 — Timestamp boundaries | Test -300s boundary, +60s future boundary, and one second past each | Matches defined inclusive boundary conventions |
| T07 — In-window replay | Resend identical valid request multiple times | May verify, yet yields only one event and no extra business effects |
| T08 — Re-signed retry | Keep body and event ID; change timestamp and valid tag | Uses same receipt/operation identity; not treated as new event |
| T09 — Same ID, different payload | Validly sign two distinct bodies for same event identity | Conflict detected; never overwrites received record |
| T10 — Concurrent requests | Barrier multiple requests with same event ID across multiple replicas | Only one new inbox record and no duplicate business outcomes |
| T11 — Crashes around commit | Halt before inbox commit, after inbox commit, or around worker transaction | No false ACK before persistence; retries/recovery yield no out-of-contract side effects |
| T12 — Body through middleware | JSON containing Unicode, newlines, and whitespace through real deploy path | Verifier reads exact bytes; framing not confused with content |
| T13 — Admission limits | Body over 1 MiB, out-of-profile media type or encoding | Blocked per policy; never trusts smaller declared sizes over actual bytes |
| T14 — Wrong tenant or object | Producer holds valid tag yet targets out-of-scope report | Unauthorized object remains unmodified |
| T15 — Out of order | Receive newer report version before older version | State never regresses just because stale delivery carries a newer timestamp |
| T16 — Rotation | Retry same event with new key, then try expired old key | New key preserves deduplication namespace; retired key rejected |
| T17 — Endpoint/env swap | Send another endpoint's request or test config to production | Invalid in the new scope |
| T18 — Event age and retention | After receipt retention expires, re-sign overly old event with fresh delivery timestamp | Never accepted as new event; event-age policy still blocks |
| T19 — Slow processing queue | Verified inbox sits past HTTP timestamp window before worker runs | Not treated as fresh Internet request; business conditions still checked per policy |

T09 must be created with a valid test key to prove post-verification conflict rules. A modified payload without re-signing tests only integrity, not inbox conflict handling.

For T10 and T11, inspect inbox, business changes, outbox, and external outcomes. Counting 2xx responses does not prove absence of duplicate side effects.

For T18, control source event time, receiver time, and key validity. A key-expiration error does not substitute for proof that the event-age policy works.

### 9.3. Evidence to retain

```text
authoritative producer/endpoint/profile
  -> verified byte fields and digest
  -> signature and freshness decisions
  -> inbox identity and deduplication outcome
  -> business operation/outbox
  -> receipt or reconciliation result
```

Reports record clocks, profile version, test keys, replica counts, fault injection schedule, and initial states. Never place real secrets in test records or shared logs.

## 10. Linking risks, requirements, and architecture

| Risk or objective | Related requirements | Architectural decision | Evidence |
|---|---|---|---|
| R-WHS-01: Forged or tampered request | SEC-WHS-01–04 | Strict verifier, raw body, and scoped key lookup | T01–T05, T12, T13 |
| Replay causes repeated changes | SEC-WHS-05, 07, 08 | Signed timestamp, unique inbox, and event age | T06–T10, T18 |
| ACK yet lost work or duplicate handling on crash | SEC-WHS-09–11 | Durable inbox, transactional worker, and outbox/idempotency | T11, T19 |
| Valid producer updates wrong target | SEC-WHS-06 | Tenant, report, and event-type bindings | T14 |
| Stale event overwrites newer data | SEC-WHS-12 | Versioning rules and business reconciliation | T15 |
| Rotation reopens replay or keeps old keys | SEC-WHS-03, 07, 13 | Stable producer identity and bounded key state | T16, T17 |
| Decisions cannot be explained | SEC-WHS-14 | Structured audits linking inbox to side effects | Trace event chain to outcome |

Whenever changing frameworks, proxies, body formats, retry policies, or key-management systems, re-evaluate affected requirements. Enabling a verification library does not replace verifying the entire intake and processing pipeline.

## 11. Logging and operations

A record may contain:

```text
request_reference
producer_reference, endpoint_reference
profile_version, key_reference
event_reference
body_digest
signature_result, freshness_result
schema_result, authorization_result
inbox_decision = new | duplicate | conflict
processing_state, operation_reference
reason_code
received_at, verified_at
```

Fields extracted from requests prior to verification must be distinguished from trusted identities and data. Never log an authenticated producer solely because the caller claimed a name in a header.

Never log secrets, raw signatures, or full payloads by default. Data needed for processing and reconciliation is stored in appropriate stores with dedicated access controls and retention; audit retention need not match body retention.

Useful metrics include:

- Valid requests, signature mismatches, and unsupported profiles.
- Stale timestamps, future timestamps, and over-age events.
- Key lookup failures, expired keys, or unpropagated revocations.
- New events, duplicate deliveries, payload conflicts, and retries.
- Unprocessed inbox age, worker errors, outbox errors, and items needing reconciliation.
- Durable intake latency, backlogs, and resource utilization.

Do not place arbitrary event IDs, unbounded raw key IDs, or digests as metric labels. Keep details in controlled logs and bound the impact of bulk invalid-request bursts.

When signature errors spike, distinguish wrong secrets, middleware byte mutations, clock skew, profile mismatches, and invalid traffic. Never remediate by temporarily disabling verification on live endpoints.

When a secret is exposed, valid signatures no longer distinguish real events from forged ones within the affected scope. Block the key, reconcile with the source, review created changes, and recover per procedure.

Operational replays require their own identity, scope, reason, and evidence. Never mass-delete receipts or swap event IDs to force old events through as new without checking business consequences.

## 12. Common specification mistakes

| Statement | What is missing | Clearer phrasing |
|---|---|---|
| "We have HTTPS so webhook origin checks are unneeded" | TLS server auth does not authenticate messages per contract | Specify origin auth and protected data |
| "Just hashing the body is enough" | Unkeyed hashes can be recomputed after altering body | Use HMAC or signatures per chosen profile |
| "Sign parsed JSON for convenience" | Bytes may differ from what sender signed | Preserve exact bytes or use mutually defined canonicalization |
| "Timestamps don't need signing" | Can be altered during replay | Protect timestamp alongside decision fields |
| "A 5-minute window stops replay" | Same request remains valid repeatedly inside window | Combine event identity with durable deduplication |
| "Key ID is the producer ID" | Rotation can alter deduplication namespace | Keep producer principal independent of key version |
| "Retries need a new event ID" | Loses ability to recognize the same event | Keep ID and content immutable; update delivery metadata per contract |
| "Return 2xx then persist later" | Events can be lost after sender stops retrying | ACK only after durable receipt |
| "Valid signature updates all tenants" | Source may hold rights only for one scope | Check object permissions and event type |
| "When dedup cache expires, process as new" | Opens historical replay | Define event age, retention, and controlled replay paths |

## 13. Practice exercise

You are designing an endpoint receiving document-processed events from a partner. Write a requirement set covering:

1. Producer identity, endpoint audience, environment, and key scope.
2. Signed bytes and fields, encoding rules, headers, and versioning.
3. Timestamp window, event age, clock skew, and failure behavior.
4. Event identity, retry rules, payload conflicts, and retention.
5. Inbox boundary, intake response, and business side effects.
6. Rules when events arrive late, out of order, or for another tenant.
7. Test cases for byte tampering, replay, rotation, and post-commit crashes.
8. Traceability chain from risks to requirements, architecture, and evidence.

Self-check: **Does the receiver prove the origin and integrity of the exact message being processed while controlling how many times that message creates side effects?** If there is merely a header named "signature" without answering these questions, requirements remain incomplete.
