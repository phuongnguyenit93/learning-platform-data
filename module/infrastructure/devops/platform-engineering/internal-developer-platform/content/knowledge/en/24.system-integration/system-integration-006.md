# Preventing Duplicate Processing and Verifying Inbound Event Authenticity

An **Internal Developer Platform (IDP)** integrates with Git, CI, Kubernetes, cloud providers, identity providers, and message brokers. These systems emit webhooks or events whenever repositories, pipelines, resources, or identities change. Notifications are typically delivered **at-least-once**: the same event may arrive multiple times, arrive late, or arrive out of order.

The IDP must answer two questions before allowing any message to mutate the system:

1. **Did the message genuinely originate from the registered integration/provider?** This is authenticity verification (authenticity/authentication).
2. **If the message is redelivered or processed concurrently, how do we avoid repeating side effects?** This is duplicate prevention (deduplication/idempotency).

A validly signed webhook can still carry stale data, reference another tenant, or lack authority to alter a service owner. An authenticated event can still be redelivered after a consumer crashes. Conversely, deduplicating by event ID cannot save the system if an attacker can forge event IDs or tamper with payloads.

This lesson belongs to the **System Integration** chapter, module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Within the context of designing an Internal Developer Platform **as an internal product**, the goal is to build the service catalog, templates, self-service API, policy guardrails, and platform operations so inbound integration signals are secure, durably processed, and auditable.

**Core principle:** verify sender and scope before trusting payloads; durably persist events before ACKing; use unique keys and transactions against duplicate deliveries; enforce idempotency on external side effects as well; verify authoritative state before declaring success.

## 1. Why Are Both Authenticity and Idempotency Needed?

A CI provider sends a `BuildCompleted` webhook. The IDP receives it, updates the operation to `SUCCEEDED`, and triggers a deploy. The provider retries the same webhook because the previous ACK was lost. Without deduplication, the IDP could create two releases or send two deploy commands.

Alternatively, an attacker could send a forged POST containing `operationId=op-71` and `status=SUCCEEDED`. If the IDP trusts the payload, the workflow might bypass artifact checks or approvals. Even a valid webhook from Git must not be allowed to change a service owner if the service catalog is the authoritative source.

| Control Layer | Question | Guarantee |
| --- | --- | --- |
| Transport security | Is the connection protected in transit? | TLS/mTLS protects channel and peer per configuration |
| Authenticity | Was the message signed/sent by the registered integration? | Valid signature, MAC, or mTLS identity |
| Freshness/replay defense | Is the message being replayed? | Timestamp/nonce/event identity and replay store |
| Schema validation | Does the payload match the expected format? | Parse/validate against schema/version |
| Scope binding | Which provider account/tenant does the event belong to? | Server-side mapping from integration registry |
| Authorization | What is the source/actor allowed to request? | Policy decision at the proper boundary |
| Authority validation | Which source holds authority for this field/state? | Read source of truth or check domain owner |
| Deduplication | Was this event occurrence already received/processed? | Unique key/inbox |
| Side-effect idempotency | Will retrying write commands duplicate resources? | Stable operation key and provider protections |

**TLS does not replace event signatures; signatures do not replace authorization; event IDs do not replace provider API idempotency.**

## 2. Delivery ID, Event ID, and Business Occurrence ID

Three identifiers answer different questions:

| Identifier | Represents | Can Change on Retry? | Example |
| --- | --- | --- | --- |
| Delivery/attempt ID | A single provider webhook delivery attempt | Often yes | `delivery-9001`, `delivery-9002` |
| Event ID | A single emitted source event | Usually no if provider guarantees | `evt-71` |
| Business occurrence ID | A business fact to apply once | No per domain | `pipeline-71-completed` |
| Operation/idempotency key | A side-effect command requested by IDP | Must remain stable | `op-71:provision-db` |
| Correlation ID | Links steps across a workflow | Preserved end-to-end | `corr-71` |

Example of one event delivered three times by a provider:

~~~text
delivery-1 -> eventId=evt-71 -> businessOccurrence=run-71-completed
delivery-2 -> eventId=evt-71 -> businessOccurrence=run-71-completed
delivery-3 -> eventId=evt-71 -> businessOccurrence=run-71-completed
~~~

If a provider generates a fresh delivery ID on every retry, deduplicating by delivery ID fails. Use a stable event ID per contract; if a provider does not guarantee reliable event IDs, derive a business key from authoritative fields and document the limitation.

**Never use payload hashes as default event identities.** Two legitimate events can have identical payloads while representing two separate occurrences. Conversely, identical event IDs with differing payloads indicate a conflict, tampering, or a provider contract defect and must never be silently ignored.

## 3. Delivery Duplicates vs. Business Duplicates

**Delivery duplicate:** the same event is sent again due to provider retries, network timeouts, broker redelivery, or consumer crashes.

**Business duplicate:** two messages with different IDs requesting the exact same action, such as:
- Two separate webhooks both reporting the same pipeline run completed.
- One webhook and one periodic poll both confirming the same build.
- Two users clicking Create Service with the same service key.
- Two different event versions describing the same ownership transfer.
- A workflow retrying after a timeout while the provider already created the database.

Deduplicating by event ID catches only delivery duplicates. Business duplicates require:
- Meaningful business occurrence keys or aggregate revisions.
- Command/side-effect idempotency keys.
- Unique constraints in the domain store.
- Conditional state transitions.
- Reading authoritative state whenever two signals describe the same object.

For instance, distinct event IDs `evt-a` and `evt-b` might both describe one pipeline run reaching terminal success. The domain key can combine source, project, run, and transition kind if the contract guarantees uniqueness.

## 4. Choosing the Right Deduplication Scope Key

Deduplication keys should isolate integrations and tenants:

~~~text
dedupKey = tenantId + integrationId + source + eventId
~~~

Never use `eventId` alone if a provider guarantees uniqueness only within a single account, organization, or event type.

| Component | Reason |
| --- | --- |
| `tenantId` | Isolates keys across tenants |
| `integrationId` | Distinguishes registered credentials/configurations |
| `source/provider` | Avoids collisions across sources |
| `eventId` | Identifies event occurrence per provider contract |
| `account/project scope` | Required if provider uniqueness is scoped to those |

`tenantId` must be resolved from the integration binding in the database—**never trust a tenant ID declared by the payload**. If the payload claims tenant B while the integration is bound to tenant A, reject/quarantine and audit.

### Unique Keys Are the Race-Condition Boundary

Never use a `SELECT`-to-check followed by processing and `INSERT` later. Two workers can concurrently see "not found" and both execute the side effect. Use unique constraints or atomic inserts/claims so only one worker wins ownership of the event.

## 5. The Inbox Pattern: Persist Durably Before ACKing

An **inbox** stores verified events so consumers can process them durably. Ingress should not hold HTTP requests open until workflows complete.

~~~mermaid
sequenceDiagram
    participant S as Provider
    participant I as Webhook ingress
    participant DB as Durable inbox
    participant W as Worker
    participant D as Domain store

    S->>I: POST signed event
    I->>I: Verify signature, timestamp, schema, scope
    I->>DB: Atomic insert if new
    DB-->>I: Committed
    I-->>S: 2xx ACK
    W->>DB: Claim pending event
    W->>D: Apply conditional transition
    D-->>W: Commit result
    W->>DB: Mark processed
~~~

Sequence:
1. Receive request within size and timeout limits.
2. Verify transport, authenticity, and freshness.
3. Validate schema/version and scope binding.
4. Insert inbox record via unique key inside a transaction.
5. ACK only after the inbox commits durably.
6. Worker processes asynchronously and persists outcomes.
7. If the worker crashes, the event stays in the inbox for resumption/retry.

If the database fails to commit the inbox, return an error so the provider retries. If the inbox committed yet the ACK was lost, the provider retries; the unique key detects the duplicate and ingress returns 2xx without inserting a second record.

## 6. Inbox Schema and Processing States

~~~sql
CREATE TABLE inbound_event_inbox (
    tenant_id          TEXT NOT NULL,
    integration_id     TEXT NOT NULL,
    source             TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    event_type         TEXT NOT NULL,
    event_version      INTEGER NOT NULL,
    business_key       TEXT,
    received_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    occurred_at        TIMESTAMPTZ,
    payload_hash       TEXT NOT NULL,
    payload            JSONB NOT NULL,
    processing_status  TEXT NOT NULL DEFAULT 'RECEIVED',
    attempts           INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMPTZ,
    lease_owner        TEXT,
    lease_until        TIMESTAMPTZ,
    fencing_token      BIGINT NOT NULL DEFAULT 0,
    processed_at       TIMESTAMPTZ,
    last_error_code    TEXT,
    PRIMARY KEY (tenant_id, integration_id, source, event_id)
);
~~~

| Status | Meaning |
| --- | --- |
| `RECEIVED` | Event verified and durably saved |
| `PROCESSING` | Worker holds active lease |
| `RETRY_WAIT` | Transient error, `next_attempt_at` scheduled |
| `PROCESSED` | Domain effect committed |
| `QUARANTINED` | Signature/schema/scope/semantics issue |
| `NEEDS_REVIEW` | Requires human or domain owner action |
| `DEAD_LETTERED` | Retry budget exhausted or non-recoverable error |

Illustrative schema; production needs indexes on status/retry time, retention, encryption, partitioning, and tenant access controls. If storing raw bodies for verification/audit, bound size, retention, and access.

### Payload Hash Detects Same ID with Differing Content

- Same event ID and matching payload hash: normal duplicate delivery.
- Same event ID but differing hash: conflict requiring quarantine/alert; never overwrite the older event.
- Different event IDs with the same business key: likely a business duplicate; resolve via domain state/idempotency.

Hashes should be computed over the verified raw bytes or a contract-defined canonical representation. Never hash parsed-then-restringified JSON, as key order, number formatting, and Unicode escaping may vary.

## 7. Atomic Inserts and Concurrency

A deduplicating insert can use:

~~~sql
INSERT INTO inbound_event_inbox (
    tenant_id, integration_id, source, event_id,
    event_type, event_version, payload_hash, payload
)
VALUES (
    :tenant_id, :integration_id, :source, :event_id,
    :event_type, :event_version, :payload_hash, :payload
)
ON CONFLICT DO NOTHING;
~~~

After inserting, check the affected row count. One new row means first arrival; zero new rows means read the existing row to compare hash/status. A mismatched hash must be quarantined/flagged as a conflict.

**The unique constraint is the final arbiter**, never a `SELECT` before `INSERT`. Multiple workers claiming events need atomic leases:

~~~sql
WITH candidate AS (
    SELECT tenant_id, integration_id, source, event_id
    FROM inbound_event_inbox
    WHERE processing_status IN ('RECEIVED', 'RETRY_WAIT')
      AND (next_attempt_at IS NULL OR next_attempt_at <= now())
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY received_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE inbound_event_inbox AS i
SET processing_status = 'PROCESSING',
    lease_owner = :worker_id,
    lease_until = now() + interval '60 seconds',
    fencing_token = fencing_token + 1,
    attempts = attempts + 1
FROM candidate AS c
WHERE i.tenant_id = c.tenant_id
  AND i.integration_id = c.integration_id
  AND i.source = c.source
  AND i.event_id = c.event_id
RETURNING i.*;
~~~

Illustrative SQL. Workers must verify `lease_owner` and `fencing_token` when committing. Lease expiration does not prove the old worker stopped; fencing tokens block stale workers from overwriting after a new worker takes over.

## 8. Transaction Boundaries: Commit Domain State Together with Inbox Status

If an inbox is marked `PROCESSED` before the domain effect commits, a crash can permanently skip the event. If the domain effect commits first and the worker crashes before marking processed, the event redelivers and requires deduplication.

When inbox and domain state share a database, wrap both in one transaction:

~~~sql
BEGIN;

SELECT *
FROM inbound_event_inbox
WHERE tenant_id = :tenant
  AND integration_id = :integration
  AND source = :source
  AND event_id = :event
FOR UPDATE;

UPDATE pipeline_runs
SET status = 'SUCCEEDED',
    verified_revision = :revision
WHERE provider_run_id = :run_id
  AND current_revision <= :revision;

UPDATE inbound_event_inbox
SET processing_status = 'PROCESSED',
    processed_at = now(),
    lease_owner = NULL,
    lease_until = NULL
WHERE tenant_id = :tenant
  AND integration_id = :integration
  AND source = :source
  AND event_id = :event;

COMMIT;
~~~

Example requires row-count checks and revision semantics. When domain effects live in an external system, ACID transactions cannot span the database and the provider. Use durable operations, outbox/command records, and provider idempotency/verification in separate steps.

## 9. Inbox + Outbox

An inbound event can update domain state and require emitting an internal `PipelineVerified` event. Committing domain state and publishing to a broker separately risks dying between the two steps.

Use a **transactional outbox**: in the same transaction, write domain state, mark the inbox processed, and insert the outbox event. A relay publishes afterward. Relays can still publish duplicates if crashing after broker ACK before marking sent; downstream consumers must also deduplicate.

~~~mermaid
flowchart TD
    IN["Verified inbound event"] --> IB[("Inbox")]
    IB --> W["Consumer worker"]
    W --> TX["DB transaction"]
    TX --> DOM[("Domain state")]
    TX --> OUT[("Outbox event")]
    OUT --> RELAY["Outbox relay"]
    RELAY --> BUS[("Internal event broker")]
    BUS --> C1["Catalog projection"]
    BUS --> C2["Notification"]
    BUS --> C3["Audit / analytics"]
~~~

Outboxes do not yield system-wide exactly-once delivery. They guarantee **the fact and the intent to publish are recorded in the same transaction**; delivery and downstream side effects must remain idempotent.

## 10. Exactly-Once: State the Exact Scope

In distributed systems, one party may commit a side effect while the ACK gets lost. The sender cannot tell whether to retry or stop. Thus, "exactly-once delivery" across HTTP, brokers, databases, and cloud APIs generally cannot be guaranteed with a single flag.

| Guarantee | Achievable Via | Limitation |
| --- | --- | --- |
| At-most-once attempt | No retries | Work can be lost |
| At-least-once delivery | Retry until ACK within retention | Can deliver duplicates |
| Effectively-once domain transition | Unique inbox + transactions + conditional updates | Within the controlled DB/domain boundary |
| Effectively-once external effect | Stable idempotency keys or provider lookup/reconcile | Depends on provider contract |
| End-to-end exactly-once | Every boundary participates in a compatible protocol | Rare; never assumed by default |

Realistic phrasing: **at-least-once delivery, idempotent processing, and effectively-once effects within each controlled boundary**. If a provider lacks idempotency tokens or verification queries, document the gap and handle `UNKNOWN_OUTCOME` rather than promising exactly-once.

## 11. Idempotency Keys for External Side Effects

When a verified inbound event triggers the IDP to create a deployment, the worker calls the provider using a key tied stably to the business action:

~~~text
idempotencyKey = tenant + service + environment + desiredRevision + action
~~~

Example:

~~~http
POST /v1/deployments
Authorization: Bearer <workload-token>
Idempotency-Key: tenant-a:orders-api:staging:release-41:deploy
Content-Type: application/json
~~~

The contract should state:
- Same key + same payload: returns the same operation/result or resource reference.
- Same key + different payload: conflicts; never silently overwrites.
- Keys are scoped by tenant/account/operation.
- Key TTL exceeds the retry/recovery window.
- How to query the operation after a timeout.
- Behavior when a key expires while the resource still exists.

If a provider does not support idempotency keys, adapters can combine deterministic resource keys, owner/UID validation, and read-before-retry, accounting for eventual consistency and races. Never claim parity with provider tokens if underlying guarantees are weaker.

## 12. Idempotency Fingerprints

For self-service APIs or internal commands, store a fingerprint of the normalized request:

~~~json
{
  "tenantId": "tenant-a",
  "serviceId": "orders-api",
  "environment": "staging",
  "desiredRevision": "release-41",
  "action": "deploy",
  "profileVersion": "runtime-v3"
}
~~~

The fingerprint can be a SHA-256 of the normalized intent; canonicalization must specify defaults, field ordering, number/string types, and versions. Never hash raw JSON assuming two requests are identical when one omits a defaulted field.

| Request | Same Idempotency Key? | Outcome |
| --- | --- | --- |
| Same normalized intent | Yes | Returns existing/in-flight operation |
| Intent with different `desiredRevision` | Yes | `409 IDEMPOTENCY_KEY_REUSED` |
| Identical intent with new key | No | Potentially new command; domain uniqueness/policy decides |
| Identical payload, different tenant | Same key string | Tenant scopes must stay separate; never share results |

The idempotency registry stores actor/integration, key scope, fingerprint, operation reference, status, and retention. Never return an old operation's data to a caller from another tenant or lacking permissions.

## 13. Deduplication Retention and TTL

If inbox records purge after 24 hours while a provider retries for 7 days, older events can be reprocessed. A workflow waiting 30 days for approval may retry side effects after short-lived idempotency keys expire.

Retention must account for:
- Provider retry horizons and delivery policies.
- Broker retention/replay windows.
- DLQ retention and manual re-drive windows.
- Workflow lifetimes/deadlines/approval waits.
- Backup restores/disaster recovery.
- Provider idempotency token TTLs.
- Audit/legal retention and data minimization.

## 14. Verifying Webhook Signatures: HMAC and Asymmetric Signatures

### HMAC / Shared Secret

The provider and IDP share a secret. The provider computes a MAC over specified bytes; the IDP recomputes and performs a constant-time comparison. HMAC fits when supported by the provider and each integration holds its own secret.

Conceptual example:

~~~text
signature = HMAC-SHA256(secret, timestamp + "." + rawRequestBody)
~~~

Actual header formats vary by provider; never impose the syntax above if the provider specifies another. Store secrets in a secret manager, isolated per integration/tenant/environment, with least privilege and zero logging.

### Asymmetric Signatures

The provider signs with a private key; the IDP verifies with a public key. This avoids storing secrets in the IDP capable of forging signatures. Manage key IDs, trust roots, allowed algorithms, key expiry, and rotation per contract.

### mTLS

mTLS verifies the peer certificate during the TLS handshake. It authenticates clients/services at the transport layer, though if webhooks traverse a proxy/load balancer, configure certificate validation and trusted identity forwarding securely. mTLS does not verify message bodies if an over-privileged intermediary could tamper with payloads; consider message signatures per your threat model.

| Method | Verifies | Watch Outs |
| --- | --- | --- |
| HMAC | Shared secret MAC | Both sides can sign; secret/rotation management |
| Asymmetric signature | Public key verification | Key trust, key IDs, algorithms, and rotation |
| mTLS | Client certificate/peer | Termination point, certificate mapping, proxy trust |
| OAuth bearer token | Token issuer/audience/scope | Does not inherently sign payloads or prevent replay |
| IP allowlist | Source address | Supplementary layer only; IPs can change/be shared |

Use the official mechanism supported by the provider. Never roll custom crypto protocols or swap algorithms without security review.

## 15. Signing Raw Bodies and Canonicalization

Many webhooks sign the **raw request body**. If middleware parses JSON and re-stringifies it before verifying, bytes can shift:
- Whitespace and newlines.
- Key ordering.
- Unicode escaping.
- Number formatting.
- Compression/content encoding.
- Character sets/encodings.

The original signature will fail to match. Proper sequence:
1. Read raw bytes within body-size limits.
2. Extract signature/timestamp/key ID headers per provider contract.
3. Verify against the exact bytes and canonical input defined by the provider.
4. Parse JSON and validate schemas only after verification passes.
5. If the provider signs canonical JSON rather than raw bodies, apply the exact canonicalization spec and version.

Never parse and re-stringify JSON to verify unless the contract explicitly mandates it. Ensure reverse proxies do not rewrite bodies or signature headers.

## 16. Timestamps, Nonces, and Replay Protection

A validly signed request can be intercepted and replayed. A signature proves only that the payload was signed, not that the request hasn't already been used.

Some providers include timestamps in the signature:

~~~text
signedPayload = timestamp + "." + rawBody
signature = HMAC(secret, signedPayload)
~~~

The IDP checks:
- Timestamp falls within the contract's acceptance window and clock skew.
- Event ID has not been processed in the dedup store.
- Nonce has not been used if the protocol supplies nonces.
- Integration key is still active for the right environment.
- Event has not expired per source policy.

**Timestamp windows do not replace deduplication.** A provider may validly retry an event minutes later; if its event ID is unseen, accept it; if already processed, ACK the duplicate. Overly old timestamps can be rejected or routed to resync per the retry contract without automatically executing side effects.

### Replay Caches

If the provider issues a fresh nonce per request, store nonces under a unique constraint with a TTL exceeding the replay window. If the provider only supplies a stable event ID, the inbox unique key deduplicates the occurrence. If delivery IDs rotate on every retry, never use delivery IDs as the occurrence key.

## 17. Constant-Time Comparisons, Key IDs, and Secret Rotation

- Compare MAC/signature bytes using standard library constant-time comparison functions.
- Validate signature length/encoding prior to comparing.
- Never implement HMAC/EdDSA/RSA primitives manually.
- Accept only configured algorithms; never let payload/header values pick weak algorithms.
- Key ID (`kid`) is only a lookup hint inside a trusted registry; never let headers point to arbitrary URLs to fetch public keys.
- Give each integration/environment its own key set.
- Never store secrets in source code, plaintext configs, logs, or error messages.

### Rotation with Overlap Windows

A safe rotation cycle:
1. Create a new key in the secret manager/registry.
2. Configure the verifier to accept both old and new keys during a transition window.
3. Update the provider to sign using the new key.
4. Monitor signature counts by key ID and confirm zero traffic remains on the old key.
5. Revoke the old key after the contract's grace period.
6. Maintain an emergency revocation flow for compromised keys.

If a key is compromised, revoke immediately per incident policy; never keep weak keys active just for compatibility. Trigger legitimate redelivery or API resync for events rejected during rotation.

## 18. Source Authentication, Authorization, and Authority Are Different

A validly signed CI provider webhook may state a build succeeded. That does not mean:
- CI is authorized to approve a production release.
- The event has authority to change the service catalog owner.
- Artifacts referenced in the event passed scan/provenance verification.
- The run ID belongs to the claimed repository/tenant.
- The desired revision is still current.

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who sent it? | Integration `git-prod` signed the event |
| Authorization | What may this source/actor request? | CI may submit build status for its bound project |
| Authority | Which source decides this field/state? | Git decides commits; catalog decides ownership |
| Validation | Is the data well-formed? | Run ID, digest, revision match expected formats |
| Freshness | Is the information still current? | Event revision is not older than applied state |

**A valid signature does not grant admin privileges to the payload.** The IDP maps `integration → provider account/project → tenant/service` using server-side configuration, then enforces policy and authority per action.

## 19. Binding Tenant, Account, and Resource Scope

Never trust these fields solely because a payload is signed:
- `tenantId`, `teamId`, `ownerTeamId`.
- `cloudAccountId`, `cluster`, `namespace`.
- `repositoryUrl`, `projectId`, `environment`.
- `callbackUrl`, `targetUrl`, `endpoint`.
- `operationId`, `resourceName`, or terminal status.

Required steps:
1. Resolve the verified integration ID and key.
2. Look up registry bindings to provider installation/account/project.
3. Map that scope to authorized tenants/services.
4. Verify the resource ID/run ID belongs to that scope.
5. Fetch owner and policy facts from authorities.
6. Verify current desired generation/attempt.
7. Apply only fields owned by that source.

If an event references an out-of-scope resource, quarantine and audit; never attempt to "find the same name" in another tenant.

## 20. Schema Validation, Size Limits, and Parser Safety

After signature verification, still validate payloads:
- Content-Type, encoding, schema version, and event type.
- Body size, nesting depth, array lengths, and string bounds.
- Required fields, enums, numeric ranges, and timestamp formats.
- Unknown critical fields per policy.
- Duplicate JSON keys if parsers allow ambiguity.
- Compression ratios and decompression limits for compressed bodies.
- Maximum event age and payload retention.
- Event type allowlist per integration.

Parse once with a uniform parser; avoid gateways and workers interpreting JSON differently. Never use `eval`, dynamic class loading, or unsafe deserialization on payloads. Never log full bodies.

### Schema Evolution and Unknown Event Types

- Known event type with unsupported version: quarantine or defer to an appropriate decoder.
- Event type not registered for the integration: reject/quarantine.
- New optional field: may ignore if contract guarantees zero impact on safety decisions.
- Field altering authority/permissions/completion: requires explicit version/approval.
- Unrecognized status: never default to `SUCCEEDED`.

## 21. Preventing SSRF and Confused Deputy Attacks from Inbound Payloads

Webhook payloads may carry URLs, artifact links, repository URLs, or callbacks. If workers holding cloud credentials fetch arbitrary URLs, payloads can turn the IDP into a privileged proxy.

Controls:
- Never fetch arbitrary URLs from payloads.
- Resolve provider hosts/endpoints from the integration registry and allowlists.
- Block loopback, link-local, and private metadata endpoints unless explicitly part of a valid private design.
- Validate DNS resolution and redirects; never forward credentials across redirects to other hosts.
- Enforce egress policies/network segmentation.
- Cap response size, timeouts, and content types when fetching artifacts.
- Never let webhook bodies choose secrets/keys/credentials.
- Separate the inbox-writing ingress role from the provider-accessing worker role.

This defends against **confused deputy** attacks: external sources cannot borrow the IDP's cloud permissions by tricking workers into calling attacker-specified targets.

## 22. ACK Semantics: When to Return 2xx, 4xx, and 5xx

| Scenario | Typically Appropriate Response | Why |
| --- | --- | --- |
| Invalid signature | 401/403 per provider contract | Reject unauthenticated sources |
| Invalid timestamp/nonce replay | Reject/quarantine per contract | Prevent replay |
| Unsupported schema/type | 4xx or quarantine + ACK per contract | Retries will not fix malformed payloads |
| Scope mismatch | Reject/quarantine and audit | Prevent cross-tenant application |
| New event, inbox committed | 2xx | Durably accepted |
| Duplicate event already committed | 2xx | Avoid infinite provider retries |
| Inbox/DB unavailable before commit | 5xx/timeout | Not yet durably persisted |
| Worker async processing pending | 2xx after inbox commit | ACK does not mean domain effect finished |
| Downstream provider API transient error after inbox commit | 2xx at ingress; worker retries internally | Do not let provider delivery retries drive the entire workflow |

Match the provider's retry semantics closely. Some providers retry only 5xx; some cap retries or never retry 4xx. Quarantining an authenticated yet unprocessable event may require ACKing after durable persistence to prevent retry storms, paired with alerts and a re-drive path.

**2xx means accepted per the ingress contract**, not necessarily that builds, deploys, or resources succeeded. The portal reads status from the workflow/domain store.

## 23. Handling Out-of-Order Events and Stale Callbacks

A pipeline might emit `RUNNING` revision 8, `SUCCEEDED` revision 10, and then a delayed `RUNNING` revision 9. Never use "last received wins." Use meaningful source sequences/revisions if supplied; otherwise read current run state via API. State machines block backward transitions and check workflow attempts/generations.

~~~mermaid
flowchart TD
    E["Authenticated event"] --> S["Resolve source and aggregate"]
    S --> V{"Revision / attempt current?"}
    V -->|Stale| IGN["Record stale; no state regression"]
    V -->|Current| A{"Source authoritative for field?"}
    A -->|No| DRIFT["Record signal / drift proposal"]
    A -->|Yes| P["Re-read or validate state"]
    P --> T{"Allowed transition?"}
    T -->|Yes| APPLY["Atomic conditional update"]
    T -->|No| QUAR["Quarantine / needs review"]
~~~

Old events remain evidence that a side effect may have occurred. Keep them if needed for resource reconciliation, without letting them revive canceled jobs or overwrite newer desired revisions.

## 24. Broker Events: Authenticating Publishers and Isolating Consumers

For internal event brokers, controls should include:
- Producer/workload identities.
- TLS/mTLS or SASL/OAuth per platform standards.
- Per-producer and per-consumer topic/stream ACLs.
- Schema registry and subject permissions.
- Tenant partitioning/isolation and encryption.
- Consumer group identities, offset management, and replay permissions.
- Retention/DLQ ACLs and re-drive audits.

If the broker and ACLs form a sufficiently strong trust boundary, per-message signatures may be unnecessary. However, when events cross trust domains, stay stored long-term, or pass through untrusted intermediaries, message-level signatures may be required. Decide based on your threat model—never assume every event needs signing or that broker ACLs alone suffice.

## 25. IDP Example: CI Webhook Confirming Build Completion

A CI webhook reports `run-71` succeeded:

~~~json
{
  "eventId": "evt-71",
  "eventType": "pipeline.completed",
  "eventVersion": 2,
  "projectId": "payments",
  "runId": "run-71",
  "commitSha": "abc123",
  "status": "SUCCEEDED",
  "artifactDigest": "sha256:...",
  "occurredAt": "2026-12-01T10:00:00Z"
}
~~~

Flow:
1. Verify signature over raw body, timestamp, and key ID.
2. Resolve `integration → CI installation/project → tenant/service`.
3. Verify `runId` belongs to the bound project/repository.
4. Insert into inbox keyed by tenant, integration, source, and `eventId`.
5. Worker queries the CI API to verify the live run, commit, conclusion, and artifact digest.
6. Verify workflow attempt, desired revision, and policy.
7. Atomically transition build step; emit outbox `BuildVerified` if conditions pass.
8. Release consumer continues verifying approvals/provenance prior to deployment.

A `SUCCEEDED` webhook is a signal to verify. It **does not auto-approve production** and does not prove a Deployment is Ready.

## 26. IDP Example: Git Webhooks and Service Ownership

A Git provider sends `repository.transferred` or `repository.renamed`. The IDP authenticates the integration, maps the repository ID to the catalog entity, and checks who holds owner authority:

- If catalog governance is owner authority, the webhook only raises drift/proposals and an ownership transfer workflow.
- If the Git organization is the chosen authority, the adapter updates the owner projection after re-reading the API and validating team mappings.
- Never infer teams from payload emails without directory/catalog confirmation.
- Never treat a same-named repository with a different immutable provider ID as the same resource.
- Duplicate events record once; ownership transitions enforce revisions/preconditions.

Afterward, emit `ServiceOwnershipSyncObserved`—not necessarily `ServiceOwnerChanged` if the authority hasn't committed a change.

## 27. IDP Example: Cloud Callbacks for Long-Running Provisioning

A cloud provider callback reports a database `AVAILABLE`. Safe flow:
1. Verify signature/mTLS per provider contract.
2. Map account/region from integration bindings.
3. Resolve provider request ID to the stored operation ID.
4. Insert inbox and ACK post-commit.
5. Worker calls `DescribeDatabase`/operation API.
6. Verify resource UID, account, region, owner tags, encryption/network profile, and requested spec.
7. Record `DATABASE_READY_VERIFIED` only once the completion policy is satisfied.
8. Publish internal event via outbox; if callbacks are lost, durable reconciliation still verifies.

An `AVAILABLE` callback alone does not prove the resource belongs to the right tenant or satisfies network/security policies.

## 28. When Providers Do Not Sign Webhooks

Not all providers support signatures. Never invent fake signatures for them. Combine:
- mTLS or OAuth client authentication where supported.
- Private ingress endpoints/network allowlists as a supplemental layer.
- Integration-specific secret headers if supported.
- Pull verification via provider APIs upon receiving notifications.
- Strict source/account/project mappings.
- Deduplication and replay controls.
- Reduced ingress privileges—never let webhooks trigger privileged side effects directly.
- Audits and alerts on anomalous signals.

If only IP allowlists are available, account for limitations: IPs can rotate, be shared, or sit behind proxies. For sensitive operations, callbacks should only wake verifiers; authoritative reads and policy decisions must execute prior to mutations/terminal successes.

## 29. Observability and Auditing: Measuring Both Verification and Impact

| Metric | Question |
| --- | --- |
| `inbound_events_received_total{source,type}` | Which sources emit the most events? |
| `inbound_signature_failures_total{integration,reason}` | Are keys/signatures/timestamps failing? |
| `inbound_replay_rejected_total{source}` | Are replay attempts increasing? |
| `inbound_scope_mismatch_total{source}` | Are events crossing tenant/account bindings? |
| `inbound_schema_rejected_total{source,version}` | Is provider schema drifting? |
| `inbox_duplicates_total{source,type}` | Are duplicate deliveries rising? |
| `inbox_payload_conflicts_total{source}` | Same event ID with differing payloads? |
| `inbox_processing_lag_seconds{source}` | Are received events waiting unprocessed? |
| `inbox_retry_total{reason}` | Are consumers hitting transient errors? |
| `inbox_quarantined_total{reason}` | How many events require investigation? |
| `business_duplicate_suppressed_total{domain}` | How many business duplicates were blocked? |
| `stale_event_ignored_total{source,type}` | Are stale callbacks being blocked? |
| `outbox_publish_lag_seconds{event_type}` | Is domain commit → event publish lagging? |
| `unknown_side_effects_total{provider,operation}` | Which side effects await verification? |

Audit records should retain:
- Integration ID, source, resolved tenant.
- Event ID, event type/version, and payload hash.
- Signature key ID, verification outcome, and timestamp decision.
- Received/processed timestamps, deduplication outcome.
- Actor/worker identity, policy decision reference.
- Correlation/causation IDs, provider request ID, and resource UID.
- Domain transition/evidence references and quarantine reasons.

Never log secrets, raw signatures unnecessarily, authorization headers, or full sensitive payloads. Keep metric labels low-cardinality; place detailed event IDs/tenants/resources inside access-controlled logs/traces.

## 30. Runbook: Sudden Spike in Webhook Signature Failures

1. Identify integration/source, key ID, algorithm, and start timestamp.
2. Check recent key rotations, secret versions, provider configs, and clock skew.
3. Verify whether proxies are rewriting raw bodies, encodings, or signature/timestamp headers.
4. Compare payload bytes against the provider's signing contract using safe fixtures; never log secrets.
5. Verify the key ID belongs to the trusted registry; never fetch keys from request-supplied URLs.
6. If key compromise is suspected, revoke per incident process and isolate the integration.
7. Retain rejected events in appropriate audits/quarantine; never disable verification to "recover fast."
8. Trigger legitimate provider redelivery or API resync once keys/configs are fixed.
9. Monitor signature failures, replay rejections, and event delivery lag.
10. Add regression tests for raw bodies, timestamps, key rotation, and proxy paths.

## 31. Runbook: Duplicate Events Trigger Repeated Side Effects

1. Gather event ID, delivery ID, business key, operation key, and correlation ID.
2. Inspect inbox unique keys, payload hashes, statuses, and delivery counts.
3. Identify whether duplication occurred at delivery, event occurrence, or business operation level.
4. Inspect worker leases/fencing: did two workers claim simultaneously, or did a lease expire while the old worker kept running?
5. Inspect provider side effects: resource IDs, idempotency keys, and request IDs.
6. If the effect already happened, reconcile state; never retry create just to turn status green.
7. Block duplicates with unique constraints, atomic state transitions, or side-effect idempotency.
8. If two differing event IDs share a business key, handle via domain uniqueness/revisions.
9. If identical event IDs carry differing payload hashes, quarantine and investigate source/keys.
10. Fix retention and metrics; test crashes between commit and ACK, lost ACKs, and concurrent deliveries.

## 32. Fault and Security Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Same event delivered twice with same ID/hash | One inbox row, one domain transition |
| ACK lost after inbox commit | Redelivery recognized as duplicate and returns 2xx |
| Worker crashes before domain transaction | Event stays pending for retry |
| Worker crashes after domain commit | Inbox/domain transaction prevents second transition |
| Two workers claim simultaneously | Unique/lease/fencing allows only one valid owner |
| Lease expires, stale worker wakes up | Fencing blocks stale worker commit |
| Same event ID with different payload | Conflict/quarantine, no overwrite |
| Different delivery IDs with same event ID | Deduplicated by event occurrence |
| Different event IDs with same business key | Domain idempotency blocks duplicate side effects |
| Invalid HMAC | Rejected, never inserted into trusted inbox |
| Valid signature with overly old timestamp | Replay policy handles; no automatic side effects |
| Reused nonce | Rejected as replay |
| Raw body with altered whitespace | Signature verified strictly per provider contract |
| Key rotation overlap | Both old/new keys honored within defined window |
| Revoked old key | Signatures from revoked key rejected |
| `kid` points to external URL | Arbitrary key fetching blocked |
| Payload tenant ID mismatches integration | Quarantined/scope rejected |
| Validly signed event without field authority | Does not change owner; records drift/proposal |
| CI event reports SUCCEEDED before run API finishes | Does not emit `BuildVerified` prematurely |
| Stale revision arrives after newer revision | Zero state regression |
| Oversized payload / deeply nested JSON | Rejected before excessive resource burn |
| Unknown event type/version | Quarantined/deferred, never defaults to success |
| Payload carries internal callback URL | Arbitrary URL fetching blocked |
| Inbox DB down prior to commit | Does not ACK as durably received |
| Downstream provider 503 post-inbox commit | Ingress ACKs; worker retries internally |
| Outbox relay crashes after publish | Downstream consumers deduplicate |
| DLQ re-drive past retention | Checks event age, idempotency, and current policy |

Tests must validate both **inbox/domain state and external side effects**, not just HTTP status codes or signature helper return values.

## 33. Scenario Exercises

### Exercise 1 — Delivery ID Rotates on Every Retry

A provider sends the same event three times with different delivery IDs while keeping the event ID constant. Which deduplication key fits?

**Hint:** `(tenant, integration, source, eventId)` per the provider's uniqueness scope; delivery IDs track attempts, not occurrence identity.

### Exercise 2 — Same Event ID, Different Payloads

Two webhooks share an integration and event ID yet show different statuses; both signatures verify cleanly.

**Hint:** never overwrite. Compare payload hashes, quarantine/alert, and inspect provider contract, event versions, keys/configs, and collision bugs.

### Exercise 3 — Two Different Event IDs Complete One Pipeline

Both a webhook and a poller emit completion signals for the same run.

**Hint:** event inbox prevents delivery duplicates; a domain key on project/run/terminal transition or a conditional state machine blocks business duplicates. Verify the run via the CI API.

### Exercise 4 — Worker Crashes After Cloud Create

A worker sends `CreateDatabase`, the provider creates the resource, and the worker crashes before marking the inbox processed.

**Hint:** durable operation keys, provider request ID/resource lookups, idempotency keys, and owner/UID checks; never blindly send a fresh Create.

### Exercise 5 — Valid Signature with Wrong Tenant

A webhook has a valid signature, yet the body declares tenant B while the integration binds to tenant A.

**Hint:** server-side tenant binding wins; reject/quarantine and audit. Authenticity does not replace scope authorization.

### Exercise 6 — Valid Timestamp on Already-Processed Event

A validly signed event is replayed within the valid timestamp window.

**Hint:** the inbox unique key/event ID blocks occurrence replay. Timestamps check freshness only, never replacing deduplication.

### Exercise 7 — Out-of-Sync Key Rotation

The provider switches to a new key while ingress knows only the old key.

**Hint:** use overlap rotation windows, monitor key IDs, and configure verifiers before the provider switches. Never disable signature checks to work around it.

### Exercise 8 — Cloud Callback Reports AVAILABLE

A validly signed provider callback arrives, yet `DescribeDatabase` shows a different account/region than requested.

**Hint:** events only wake verifiers. Scope/UID/spec mismatches must quarantine/trigger review rather than marking `READY`.

### Exercise 9 — Two Workers Process Concurrently

Worker A claims an event, its lease expires while the provider is slow, and Worker B reclaims it. Worker A wakes up and writes results after B.

**Hint:** leases + fencing tokens, conditional commits, and stable provider idempotency keys. Never rely on lease timeouts alone.

### Exercise 10 — Downstream Consumer Sends Two Emails

The outbox relay publishes the same domain event twice after a crash, causing the email consumer to send two emails.

**Hint:** downstream inbox dedup and an email side-effect idempotency key tied to the business occurrence; outboxes do not yield end-to-end exactly-once delivery.

## 34. Inbound Event Security Checklist

1. Register integrations, provider accounts/projects, tenant bindings, and keys/certificates in a registry.
2. Enforce TLS; apply mTLS/signatures per provider contract and threat model.
3. Verify signatures against raw bytes or official canonical representations before trusting payloads.
4. Use standard crypto libraries, constant-time comparisons, and allowlisted algorithms.
5. Manage key IDs/rotation/expiry/revocation; never fetch keys from request-supplied URLs.
6. Validate timestamps/nonces/replay per contract; never use timestamps in place of dedup.
7. Separate delivery IDs, event IDs, business occurrence IDs, and operation idempotency keys.
8. Scope deduplication keys by tenant/integration/source/event identity.
9. Use unique constraints/atomic inserts, never `SELECT`-then-`INSERT`.
10. Same event ID with differing payload hashes must conflict/quarantine.
11. Commit inbox durably before returning a successful ACK.
12. Use worker leases/fencing to handle concurrency and crashes/restarts.
13. Commit inbox status together with domain state when sharing a transaction.
14. Use outboxes for downstream events; downstream consumers must still deduplicate.
15. Enforce provider idempotency/lookup/verification for external side effects.
16. Retain dedup tombstones longer than retry/replay/DLQ/workflow windows.
17. Resolve tenant/account/resource scopes from the integration registry; never trust self-declared scopes.
18. Distinguish authentication, authorization, and source authority.
19. Validate schemas, versions, size, depth, event types, and parser safety.
20. Prevent SSRF/confused deputy; never fetch URLs or select credentials dictated by payloads.
21. Handle stale/out-of-order events via revisions/attempts or authoritative reads.
22. Clear ACK semantics: 2xx confirms durable acceptance, not domain operation completion.
23. Maintain quarantine/DLQ, controlled replay, and runbooks.
24. Measure signature failures, replays, duplicates, conflicts, processing lag, side effects, and time-to-verified-ready.
25. Test duplicates, concurrent delivery, crashes, lease expiry, key rotation, replays, scope mismatches, and provider timeouts.
26. Explicitly document limitations when a provider lacks signatures, stable event IDs, or idempotency.

## Key Takeaways

**Duplicate prevention and authenticity verification are two independent layers that must work together.** Signatures/mTLS authenticate the sender per trust contract; timestamps/nonces and event identities block replays; integration bindings, authorization, and authority stop valid payloads from acting out of scope; inboxes, unique constraints, and atomic transitions prevent delivery and business duplicates; idempotency and reconciliation protect external side effects.

For an Internal Developer Platform, **verify raw messages → resolve integration and tenant scope → validate schema/freshness/authority → atomically insert into inbox → ACK post-durable-commit → process with leases/fencing → apply idempotent domain transitions → use outboxes and provider idempotency for downstream side effects**. This ensures webhooks and events can be redelivered, processed concurrently, or arrive out of order without turning repeated or forged signals into unintended deployments, resource provisions, or privilege changes.
