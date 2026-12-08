# Evidence preservation during business incident response

An order with a tampered price, a bypassed approval step, or two captures appearing for the same payment obligation typically leaves trails across multiple places: business audits, databases, authorization systems, idempotency stores, outboxes, and payment providers. If operations immediately patches order state, deletes duplicate requests, or restarts/reruns workers without recording context, the trails needed to explain the incident may be lost or mixed with remediation actions.

In the **Incident Response** chapter of the Business Logic Security module, evidence preservation means safeguarding the **content, context, integrity, and provenance** of incident-related data. The goal is to establish which business rule was violated, which targets were affected, and what actually happened before deciding to restore, compensate, or fix the system.

## 1. Evidence preservation must answer business questions

A large log archive is not automatically sufficient for investigation. For an order-confirmation operation, you must be able to answer:

- Which user or service requested the action, within which tenant, and acting on which object?
- Which permissions were evaluated at that time, based on which policy and data?
- Which content version was approved, who approved it, and what was the effective price?
- Which state transitions were requested, which committed, and which were only logged?
- Did different requests share one intent or represent distinct obligations?
- Which captures or refunds actually took effect outside the database?
- Which changes were made by responders after incident discovery?

### 1.1. Concepts to distinguish

| Concept | Meaning in this lesson | Example |
|---|---|---|
| Artifact | An acquired and uniquely identified unit of data | Audit export file, snapshot of relevant rows, provider lookup response |
| Provenance | Origin and how data was created, acquired, and processed | Exported from which cluster, by which account, with which query, and when |
| Integrity | Ability to detect whether data changed relative to a trusted baseline | Comparing SHA-256 at acquisition and at handoff |
| Chain of custody | Log tracking control, transfer, and access to evidence | Collector hands off EV-004 to analyst with digest verification |
| Working copy | Copy used for searching, authorized decryption, analysis, or timeline building | Parsed logs in a table linked back to source artifacts |
| Retention | Policy governing storage duration and deletion conditions | Retaining the incident package per recorded decision instead of letting normal TTL purge it |

Handoff formality depends on incident type and organizational policy. Not every incident needs identical formal forensic procedures, yet investigative data and actions still require protection for integrity, provenance, and access control. This aligns with RS.AN-06 and RS.AN-07 in [NIST SP 800-61 Rev. 3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf).

### 1.2. Evidence has limits

A valid hash does not prove events inside the file are true. A forged file can have a valid hash. An intact export can still omit pages, miss tenants, or come from a lagging replica.

Therefore, keep three claims separate:

```text
This file has not changed since verified acquisition.
This file came from an identified source via a documented procedure.
To what degree the file's content is complete and trustworthy to support a specific conclusion.
```

Never let one of these three claims stand in for the other two.

## 2. End-to-end scenario and evidence map

Suppose operations receives a complaint about order `ORD-742` in tenant `T1`:

- Presumably approved content has version 7 and total amount 195,000 VND.
- A confirmation request sent price 19,500 VND from the client.
- The client timed out and sent another request with a different idempotency key.
- The user reports two charges.
- Current order state is `PAID`, yet it is unclear which transition produced it.

This is a **synthetic learning scenario**. A complaint, request body, and current state are leads; they are not enough to conclude fraud or a double charge occurred.

Invariants to verify in the model:

```text
I1: Captured amount must match valid server-accepted content.
I2: Confirmed content must have valid approval for the exact version.
I3: Caller must be authorized for the action on the right order and tenant.
I4: One payment obligation in the sample flow has at most one valid capture.
I5: Transitioning to PAID must have valid payment evidence per the state machine.
```

If price adjustments, re-approvals, or multi-installment payments exist, include those rules in the model before comparing. Never assume every discrepancy is a violation.

| Investigative question | Sources to preserve | Context not to lose |
|---|---|---|
| Which price was approved? | Order/quote versions, approval records, edit history | Amount, currency, currency unit, version, expiration, and adjustment rules |
| Was the caller authorized? | Authorization decisions, membership/role/policy history | Principal, tenant, object, action, policy version, delegation if any |
| How was the request accepted? | Gateway logs and application audits | Request ID, normalized data, server price, outcome, app version |
| Were steps skipped? | Transition audits, order history, operations | Before/after state, version, guard conditions, verifiable commit timestamp |
| Did retries create new intents? | Idempotency mappings, fingerprints, operation and retry metadata | Scope key, TTL, operation ID, conflict/replay decision, external key reference |
| Which events were emitted? | Outbox, inbox, broker metadata, consumer audits | Event ID, payload/version, publish/ACK/redelivery, worker attempts |
| How many actual captures occurred? | Provider transactions/ledger, callbacks, and lookup results | Provider account, effect ID, amount, currency, capture/void/refund state |
| Was data altered after discovery? | Response logs, DB/admin audits, deployment/config history | Operator, timestamp, reason, command/query, before and after values |

Current state in the order table does not replace history. A user's current permissions likewise do not prove their permissions when the request was processed.

## 3. Initial actions: preserve trails while stopping damage

### 3.1. Record start point and scope

Create a case ID and record detection time in UTC, alert source, suspected objects, owner, and urgency. Distinguish detection time from when the event may have begun.

Initial scope should include tenant, object/operation IDs, time range, and involved components. Starting from `ORD-742` does not guarantee only one order is affected; expand by evidence and invariants while versioning query scopes.

### 3.2. Coordinate containment with preservation

Containment may require disabling the buggy order-confirmation flow, restricting endpoints, blocking new operations by a principal, or stopping a specific worker. Record who decided, what changed, and effects on data/processes.

When halting ongoing damage, do not wait for perfect acquisition of every artifact before acting. When possible, preserve trails and contain in parallel; if an emergency action must take precedence, record potentially lost data and the rationale.

Do not shut down all callbacks/reconciliation and strand payment obligations with unknown outcomes. Blocking new obligations and continuing reconciliation of existing ones may be two distinct operational decisions.

### 3.3. Prioritize by risk of data loss

| Trail | Risk | Appropriate preservation action |
|---|---|---|
| Short-retention requests/traces | Sampling, rotation, agent restarts | Export or retain relevant partitions/objects; document sampling rate and potential gaps |
| Idempotency/cache/leases | TTL, eviction, worker updates | Capture relevant values, scope, remaining TTL, and read timestamp |
| Outbox/inbox/queues | Cleanup, ACK, retries mutating metadata | Preserve relevant records and metadata before cleanup; avoid consuming with side effects |
| Business data | Ongoing updates by users/workers | Consistent snapshot or export with explicit version mark |
| Permission audits, feature flags, deployments | Config altered by containment/hotfix | Save versions and related history before or alongside changes |
| Provider data | Query/export windows, subsequent state updates | Acquire relevant effects and record observation time; run follow-up reconciliations |
| Volatile in-process data | Lost on restart or scale-down | Have specialists capture scoped data if needed; document operational impact |

There is no single fixed sequence fitting every architecture. Prioritize based on volatility, investigative value, operational impact, and safe acquisition feasibility. Avoid defaulting to dumping entire memory or databases for every business bug.

### 3.4. Log every action that alters the scene

Before editing states, issuing refunds, replaying outboxes, or deploying hotfixes, record existing artifacts and relevant state. Afterward, record results and new effect identifiers.

```text
03:14:10Z: confirmed retention hold on relevant audit partition.
03:14:22Z: blocked new confirmation creation for affected flow.
03:15:08Z: captured snapshot of operations and reservations.
03:18:40Z: restarted worker to reconcile existing operations.
03:20:12Z: received provider lookup results; saved as new artifact.
```

Timestamps above illustrate logging format, not a mandatory schedule. Never alter timestamps in original logs to make them match the incident report.

## 4. Preserve sufficient business decision context

### 4.1. Identifiers for linking across sources

A request ID typically identifies a single call; an operation ID identifies a business intent that can span multiple requests. An event ID identifies a logical event; a provider effect ID identifies an actual capture/refund. These identifiers are not interchangeable.

A desired linking chain:

```text
tenant + order/version + approval
    -> request ID + authorization decision
    -> operation ID + idempotency scope/fingerprint
    -> outbox event ID + worker attempt
    -> provider account + payment/capture effect ID
    -> callback event ID + local transition
```

One request can produce multiple events, and one operation can be retried multiple times. Multiple log lines sharing an operation ID do not prove duplicate charges; count effects by business semantics.

### 4.2. Example of an accepted-decision event

The JSON example below illustrates a desired audit structure using synthetic data. It represents an event from a valid acceptance to illustrate needed fields, not a conclusion about `ORD-742` in the suspected scenario.

```json
{
  "schema_version": 1,
  "event_id": "AUD-901",
  "event_type": "order.confirmation.accepted",
  "event_time": "2026-11-23T03:00:01.230Z",
  "ingested_at": "2026-11-23T03:00:01.900Z",
  "service": "order-service",
  "deployment_id": "release-42",
  "request_id": "REQ-81",
  "tenant_id": "T1",
  "actor": {
    "principal_id": "USER-A",
    "kind": "user"
  },
  "target": {
    "order_id": "ORD-EXAMPLE",
    "version_before": 7,
    "version_after": 8
  },
  "authorization": {
    "action": "order.confirm",
    "decision": "ALLOW",
    "policy_version": "policy-12",
    "decision_id": "AUTHZ-31"
  },
  "business_context": {
    "approval_id": "APR-70",
    "approved_version": 7,
    "requested_amount": 195000,
    "authoritative_amount": 195000,
    "currency": "VND",
    "amount_unit": "VND_integer"
  },
  "operation_id": "OP-63",
  "idempotency": {
    "scope_id": "T1:USER-A:order.confirm",
    "key_ref": "KEYREF-14",
    "fingerprint_ref": "FPREF-20",
    "decision": "CREATED"
  },
  "transition": {
    "from": "APPROVED",
    "to": "PAYMENT_PENDING",
    "commit_outcome": "CONFIRMED"
  }
}
```

In this design, an "accepted" event is published only from committed data, such as via an audit/outbox written in the same transaction. If logged pre-commit, label it accurately as `attempted` or `pending` and retain separate outcome evidence. A "success" log printed when code reaches the end of a function does not guarantee the database committed.

`key_ref` and `fingerprint_ref` are illustrative references to controlled data. When using hashes/HMACs for linkage, document the scheme, scope, and key version; never turn an unresolvable reference into "proof of deduplication."

### 4.3. Permission evidence must have a time dimension

For approval or refund operations, preserve the authenticated principal, acting service if any, tenant, target, action, and authorization decision. Capture policy/rule version and key attributes actually used to decide.

A role name in logs is insufficient if the role's permissions changed or the caller faced object-level constraints. Distinguish general `refund:create` permissions from rules restricting refunds to orders within an assigned tenant and limit.

A log showing actor `USER-A` only proves the system bound the operation to that identifier in the captured context. Attributing a specific human requires additional evidence; IP addresses or usernames alone cannot resolve session hijacking, delegation, or shared accounts.

## 5. Acquire data without fabricating history

### 5.1. Document methodology before exporting

Each acquisition should record source, account/permissions used to read, start/end times, tool/version, query/filter, parameters, timezone, pagination, and result limits. Never put credentials inside query text or manifests.

Distinguish clearly:

- Source export at acquisition time.
- Snapshot/backup at an identified recovery point.
- Filtered query output.
- Parsed, normalized, de-identified, or aggregated datasets.

Each type supports a different confidence level. A filtered export is not a full system image, even if kept bit-for-bit intact.

### 5.2. Database: consistent snapshots and related scope

When comparing orders, approvals, operations, reservations, and outboxes, prefer consistent read or snapshot mechanisms supported by the system. Record cluster/database, primary vs. replica, snapshot/backup mark, and known lag.

Pseudocode for an export pass:

```text
open consistent read session per database mechanism
record snapshot mark and observation time

export order for tenant T1, id ORD-742
export versions/approvals related to that order
export related operations and idempotency mappings
export related reservations, payment records, outbox/inbox
export authorization and transition audits within defined scope

record row counts, join keys, and query limitations
close read session
```

Do not assume `READ ONLY` automatically gives a uniform snapshot across multiple queries; that depends on isolation level and DBMS. Avoid arbitrarily holding long read transactions that impact production resources.

A database snapshot does not create an atomic snapshot with a broker or provider. Record each source's acquisition timestamp and potential in-flight changes separately. To inspect historical points, use historical audits or managed point-in-time restores—never take current state and project it onto the past.

### 5.3. Logs and messages: check for omissions

A time-range query should state open/closed bounds (e.g., `[03:00:00Z, 03:30:00Z)`), the filtered timestamp field, and query version. For late-arriving events, filtering solely by ingestion time differs from event time.

When exporting via paginated APIs:

1. Record query criteria and per-page size limits.
2. Fetch all pages per source mechanics; store pagination tokens/cursors inside controlled storage.
3. Record page count, record count, errors/timeouts, and truncation indicators.
4. Determine whether the source guarantees snapshot stability across pagination.
5. If overlapping reads are required to avoid missed records, preserve IDs and apply deduplication in analysis copies; never silently delete source records.

Expand by linked IDs, not timestamps alone: approvals may precede the window, and callbacks or refunds may follow it. Record supplemental artifacts and expansion rationale rather than blending them into an old file while keeping its old name/hash.

Never call dequeue/ACK/replay APIs merely to "view messages" if doing so alters queue state or triggers side effects. Use proper read/export capabilities; if impact is unavoidable, record before/after states and acquisition limitations.

### 5.4. Provider: distinguish dispatch traces from actual effects

Preserve request/operation references, provider account, effect ID, amount, currency, status, and lookup timestamp. If data arrives across multiple pages or suffers observation lag, note that limitation.

Receiving a callback twice may simply be redelivery of the same event. Two distinct effect IDs must be checked for semantics: authorization, capture, void, and refund are not the same effect type. Two notifications do not equal two captures.

A request returning a timeout does not prove no capture happened. Never send a new payment request to "test if the system works" on an order under investigation; doing so alters the very target you are verifying.

If webhook signatures must be preserved, keep data required for protocol verification: payload representation, signature headers, verification config time/version, and observed results. Never store signing secrets inside evidence packages. Parsed and re-serialized JSON may no longer match the originally signed byte sequence.

## 6. Maintain integrity and provenance after acquisition

### 6.1. Separate acquired artifacts from working copies

After acquisition, store artifacts in an appropriately access-controlled location. Compute digests over the exact stored byte sequence, verify after transfer to storage, write the manifest, and store the manifest baseline separately from artifact modification permissions.

Illustrative directory layout:

```text
IR-2026-017/
    acquired/       acquired artifacts, never edited in place
    manifests/      manifest versions and accompanying verification info
    custody/        handoff, access, and permission-change logs
    working/        parsed copies, analytical query outputs
    reports/        timelines, conclusions, limitations, and artifact references
```

This is a data organization model, not security guaranteed by folder names. Real access controls, encryption where appropriate, auditing, and retention/deletion policies are required.

When using object storage supporting versioning or retention/immutability, record object versions and related settings. Versioning alone does not prevent someone with sufficient permissions from deleting all versions; read-only file flags do not stop administrators from modifying data.

### 6.2. Hash the exact byte sequence

The PowerShell example below illustrates computing SHA-256 for an acquired artifact:

```powershell
Get-FileHash -LiteralPath 'D:\IncidentEvidence\IR-2026-017\acquired\EV-004-provider-export.json' -Algorithm SHA256
```

Record algorithm, digest, byte length, and artifact ID in the manifest. Recompute on the receiving side or on copies to compare against the trusted baseline.

Changing encoding, newlines, JSON field order, or compression alters byte sequences and digests. If transformations are needed for analysis, create a derived artifact with a new ID/hash linked back to the source; never update the original hash to pretend nothing changed.

Unkeyed hashes detect differences when a trusted baseline exists. If an attacker can modify the file, manifest, and baseline together, "hashes match" no longer suffices. Digital signatures, trusted timestamps, or independent append-only stores can strengthen verifiability depending on threat models and key/permission protection.

### 6.3. Preserve readers and interpretive context

An intact file without schema or currency units remains difficult to use. Preserve schema versions, field definitions, app/deployment versions, relevant policies/configs, timezones, and tool versions needed to interpret the data.

Not every artifact is a bit-for-bit image of a source. For cloud/API data, document accurately which export/response method acquired it. [NIST SP 800-86](https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-86.pdf) distinguishes collection, examination, analysis, and reporting; analytical copies must retain links and integrity back to collected data.

## 7. Manifests and chain-of-custody logs

### 7.1. Manifests accurately describe what was acquired

A manifest is more than a file list. It must let others verify source, acquisition method, scope, byte sequence, limitations, and relationships among artifacts.

The example below is a template with synthetic data. Values inside `<...>` are placeholders filled after real acquisition, not verified digests or identifiers.

```json
{
  "manifest_version": 1,
  "case_id": "IR-2026-017",
  "artifact_id": "EV-004",
  "description": "Provider export for payment effects related to ORD-742",
  "source": {
    "system": "payment-provider",
    "environment": "production",
    "account_ref": "PROVIDER-ACCOUNT-1",
    "source_reference": "<export-job-or-query-reference>"
  },
  "collection": {
    "collector_id": "RESPONDER-02",
    "started_at": "2026-11-23T03:20:00Z",
    "completed_at": "2026-11-23T03:20:09Z",
    "method": "read-only provider export",
    "tool_version": "<collector-and-version>",
    "query_reference": "QUERY-004",
    "scope": {
      "tenant_id": "T1",
      "order_id": "ORD-742",
      "operation_ids": ["OP-63", "OP-64"],
      "filter_time_field": "provider_created_at",
      "window_start_inclusive": "2026-11-23T02:50:00Z",
      "window_end_exclusive": "2026-11-23T03:30:00Z"
    },
    "page_count": 1,
    "record_count": 2,
    "truncation_observed": false
  },
  "stored_artifact": {
    "file_name": "EV-004-provider-export.json",
    "media_type": "application/json",
    "byte_length": 18432,
    "digest_algorithm": "SHA-256",
    "digest": "<64-hex-characters-computed-from-stored-bytes>",
    "storage_version_ref": "<protected-object-version>"
  },
  "limitations": [
    "Export is provider data as observed during collection, not a cross-system snapshot",
    "An empty result outside the query scope has not been established"
  ]
}
```

`record_count` and `byte_length` above are illustrative figures. In practice, populate from actual output; never insert expected numbers just to make the manifest look complete.

Detailed queries/filters may reside in a separate artifact with corresponding access controls and be referenced by the manifest. If a query contains sensitive data, protect it like incident data; never strip parameters to the point the acquired scope becomes unintelligible.

### 7.2. Avoid hash loops

Digest lists inside a manifest apply to the listed artifacts. Never require the manifest to contain the hash of its own complete byte sequence, as embedding the digest alters that very byte sequence.

One approach is finalizing the manifest and storing the manifest's digest/signature in a separate record in a protected system. Whenever artifacts are added, create a new manifest version linking the prior version. Never edit an old manifest and pretend it described the new data from the start.

### 7.3. Custody transfer and access logs

Depending on policy, logs may be produced by an evidence management system or suitable audit mechanism. Useful fields include:

| Field | Content to record |
|---|---|
| Case/artifact ID | Stable identifier of the operated data |
| Timestamp | UTC time and clock source when meaningful |
| Acting user/service | Traceable identity and relevant role |
| Action | Acquired, copied, transferred, verified, read, derived copy created |
| Source and destination | Controlled location/object version, never URLs containing secrets |
| Purpose and scope | Why the action was needed and which artifacts were authorized |
| Verification outcome | Digest/size compared against which baseline; PASS or discrepancy |
| Derivation lineage | Parent artifact, tool, transformation, output ID/hash |
| Exceptions | Transfer error, missing data, break-glass access, unverified actions |

If a digest mismatches upon receipt, log an incident, quarantine the discrepant copy, and preserve related records for inspection. Never overwrite the baseline or silently swap files and mark handoff successful. Re-acquiring from the source must create a new acquisition/artifact with its own history.

## 8. Building verifiable timelines

### 8.1. Distinguish three types of time

- **Event time:** when the event source states the action occurred.
- **Ingestion/observation time:** when the collector or system received/observed the data.
- **Collection time:** when responders acquired the artifact into the evidence package.

Retain original source timestamps, timezones/offsets, and resolution; add a UTC-normalized column in analytical copies. `2026-11-23T03:00:00Z` and `2026-11-23T10:00:00+07:00` represent the same instant, yet stripping offsets makes two local-time strings appear differently ordered.

If a node has clock skew or second-level precision only, record known skew/uncertainty. Never sort all events solely by timestamp and declare that the exact causal sequence.

### 8.2. Use links and versions to verify order

Order versions, transition sequences, event ID/cause references, outbox sequences, provider effect references, and transaction metadata help establish relationships. Understand each field's scope: some sequences are meaningful only within a single object, partition, or database.

Client-sent trace IDs can be repeated or spoofed if uncontrolled. Keep source info and cross-check using clearly scoped server/provider identifiers; never trust a field merely because it appears in logs.

### 8.3. Example timeline for the synthetic scenario

Suppose post-acquisition artifacts yielded the following data. This is an illustrative continuation, not findings from a real investigation.

| Source event time UTC | Artifact | Observed data | What it supports or still lacks |
|---|---|---|---|
| 02:59:40 | EV-001 | Approval `APR-70` linked `ORD-742` v7, amount 195000 VND | Identifies approved content; need to verify approver authority and valid adjustments |
| 03:00:01 | EV-002 | `REQ-81` sent amount 19500; audit created `OP-63`, guard noted v7 | Request vs. approved mismatch; must verify amount server actually used |
| 03:00:02 | EV-003 | `OP-63` and `PaymentRequested EVT-1` committed, amount 19500 | Local evidence of mismatched payment intent assuming no valid adjustment |
| 03:00:03 | EV-004 | Provider recorded capture `CAP-1` for `OP-63`, amount 19500 VND | One actual capture per acquired provider state |
| 03:00:04 | EV-002 | Gateway logged timeout for `REQ-81` | Client may not know outcome; timeout does not negate `CAP-1` |
| 03:00:05 | EV-002, EV-003 | `REQ-82` used different key, created `OP-64` for same obligation | Suspected object-level dedup gap; check flow policy and version |
| 03:00:06 | EV-004 | Provider recorded capture `CAP-2` for `OP-64`, same order/obligation | Two captures if `CAP-1` and `CAP-2` are genuinely two valid captures per contract |
| 03:14:22 | EV-005 | Responders blocked new confirmation creation | Containment action mark; do not mix with pre-detection behavior |

Cross-check records by ID and context, not timestamps alone. From this timeline, hypotheses of pricing flaws and duplicate operation creation emerge; to conclude, rule out authorized price adjustments, distinct payment obligations, and how the provider models effects.

### 8.4. Separate facts, hypotheses, and unknowns

A report should distinguish clearly:

```text
FACT:
    EV-004 contains two distinct valid capture effect IDs
    returned by the provider for two operations linked to ORD-742.

HYPOTHESIS:
    The retry branch with a new key bypassed payment-obligation constraints.

UNKNOWN:
    Missing policy snapshot/decision inputs at REQ-82 time;
    unconfirmed cause of privilege/control or which human controlled the session.
```

The `FACT` example applies only once `EV-004` semantics and links are verified as described. Without that data, state "user reported two charges" or "export shows two records needing reconciliation"—never inflate certainty through wording alone.

Finding no approval log does not prove no approval ever existed. Check retention windows, sampling, audit sources, pipeline outages, and query scopes before treating absence as proof.

## 9. Protecting sensitive data during preservation

### 9.1. Collect enough to investigate, limit who can view

Object IDs, amounts, currencies, roles/policies, and fingerprints suffice for many questions; passwords, access tokens, session cookies, signing secrets, or full card numbers rarely belong in business logs.

If an artifact already contains sensitive data, enforce access controls and produce a derived copy suitable for sharing. Document incident-policy handling of the original; never edit/mask a finalized file in place while keeping the old digest.

Per [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), logs need sufficient event context and correlation while handling sensitive data, untrusted input, and log injection risks. Here, that means designing structured business telemetry upfront rather than turning on full request-body logging when an incident hits.

### 9.2. Redaction is a transformation with lineage

Example of producing a shareable copy:

```text
Parent: EV-002, preserved application export
Method: drop Authorization/Cookie fields; replace emails with stable pseudonyms
Tool/config: filter version and rule set recorded
Output: EV-002-R1, separate digest, separate recipient scope
Limitations: do not use EV-002-R1 to verify signatures over original payload bytes
```

If pseudonyms must join across sources, use controlled scoped rules and protect mappings/keys. Directly hashing low-entropy sets like emails or employee IDs is vulnerable to guessing; never assume "hashed" equals anonymized.

### 9.3. Avoid turning evidence into a new attack vector

Acquired data can contain control characters, spreadsheet formulas, URLs, or executable payloads. Viewing/analysis tools must treat them as untrusted data: encode on display, control rendering, and never execute/open payloads just because they reside in logs.

Never modify the original to make input "safer" and lose original bytes. Create a sanitized working copy and document the transformation, especially when normalizing newlines, parsing JSON, or exporting CSV.

## 10. Pre-incident testing of preservation capabilities

The checks below should use fixtures and test accounts with controlled data/effects. The goal is proving acquisition and handoff pipelines work, not merely proving the app prints logs.

| Test | Simulation method | Expectation |
|---|---|---|
| Post-acquisition tampering | Flip one byte in a working copy used for verification testing | Comparison against trusted baseline detects mismatch without updating digest |
| Missing export page | Have paginated API fail on one page | Package marked incomplete; manifest does not claim complete acquisition |
| TTL and cleanup | Create idempotency mapping/outbox and advance cleanup to expiration | Incident hold protects scoped data or explicitly reports unretained portions |
| Post-commit crash | Commit operation then kill process before response | Operation/event links remain traceable from durable data |
| Duplicate callbacks | Redeliver same provider event ID | Timeline distinguishes redelivery from new capture |
| Capture then timeout | Stub records capture before cutting response | Artifacts from stub/provider and app expose the local unknown outcome |
| Clock skew | Skew one node and simulate delayed ingestion | Report retains uncertainty without inventing false causal order |
| Post-event permission change | Revoke role after test operation | Action-time policy/decision evidence remains or gap is reported |
| Unauthorized access | Non-incident user reads/exports another tenant's artifact | Blocked with proper audit; redacted export still enforces scope |
| Log injection | Test fields with CR/LF and delimiters | Creates no forged records; anomalous data parses safely |
| Remediation actions | Run refund/recovery via separate operation | New trail stays distinct from incident-causing effects |
| Handoff and re-read | Transfer package to receiving store/team | Recipient verifies digest, provenance, scope, and opens format cleanly |

### 10.1. Acceptance criteria for an evidence package

A package is ready for handoff when authorized recipients can:

1. Identify where each artifact originated, who collected it, when, and how.
2. Verify byte sequences against protected baselines and detect discrepancies.
3. Understand query scope, pagination, sampling, retention, gaps, and timing uncertainty.
4. Link actor, target/version, approval, operation, event, and external effects for invariants under investigation.
5. Reproduce analytical steps from working copies without touching acquired artifacts.
6. Distinguish facts, hypotheses, unknowns, and state-altering response actions.
7. Access/share within proper scope and know when retention must be reviewed.

A package may be handed off with gaps if gaps are explicitly documented and assessed by the owner. Never turn "not yet collected" into "no events occurred" to pass criteria.

### 10.2. Unacceptable criteria

- Only dashboard screenshots, lacking record IDs, queries/filters, and observation marks.
- Only HTTP logs, lacking approved content versions or links to payment effects.
- Digests match, yet both manifest and artifacts could be altered by a suspected compromised app account.
- Unknown whether export came from primary or replica, or whether pages truncated.
- Files redacted or re-encoded yet presented as original acquisitions.
- Current data used to infer historical permissions or states without historical backing.
- Replays/refunds mutated data without logs or new effect identifiers.
- Handoff package fails to open or omits currency units/schemas.

## 11. Minimum runbook for business logic incidents

The runbook below is a starting template to adapt to specific systems; it does not mandate universal retention periods or SLAs.

1. **Open case:** record discovery, initial scope, owner, suspected violated invariants, and alert source.
2. **Assess trail-loss risk:** check TTLs, rotation, cleanup, worker state, and volatile short-lived sources.
3. **Documented containment:** block new damage, record changes, and handle pending obligations per defined policy.
4. **Apply holds to relevant data:** enforce retention/legal holds per authority and policy; verify activation rather than merely logging requests.
5. **Context-rich acquisition:** logs, business snapshots, approvals/permissions, idempotency, outbox/inbox, provider data, and deployment/configs.
6. **Finalize artifacts:** record byte sizes/digests, verify post-transfer, version manifests, and protect baselines plus access controls.
7. **Analyze on copies:** build timelines with timezones/uncertainty; check invariants and document facts/hypotheses/unknowns.
8. **Record remediation:** link hotfixes, recovery, refunds, and reconciliation outcomes via new artifacts.
9. **Handoff and review:** recipients verify integrity/provenance; decide expanded scope, retention review timing, and case closure criteria.

Once hold requirements expire and policy criteria are met, releasing holds/deleting data also requires appropriate decisions and audits. "Preservation" does not mean copying all sensitive data and keeping it forever.

## 12. Practice exercises

### 12.1. Design an evidence package for ORD-742

For the scenario in section 2, list artifacts to collect for each invariant `I1–I5`. For each artifact, state source, linking keys, acquisition method, data-loss risks, and what that source still cannot prove alone.

Solutions must include both confirming data and hypothesis-refuting data. For instance, a re-approved price adjustment history could explain discrepancies; duplicate callbacks could explain multiple notifications without two captures.

### 12.2. Handle three incidents during an investigation

1. An idempotency mapping expired past TTL before acquisition. Which sources recover the link, and what limitations do you record if recovery fails?
2. An operator issued a refund before opening the case. How do you distinguish the original capture, the corrective refund, and retries of the refund?
3. An artifact's digest differs from the baseline at handoff. How do you preserve the discrepancy, re-acquire, and log history without altering initial trails?

### 12.3. Read and critique a conclusion

The following statement lacks sufficient basis:

> Logs lack APPROVED, HTTP returned 500, and the log file hash matches, so the user definitely bypassed approval yet was not charged.

Identify what is observed, what is inferred, and which additional sources are needed to evaluate. A strong answer states the limits of log absence, HTTP errors, and hash verification, then connects them to approvals/versions, commit outcomes, and payment ledgers.
