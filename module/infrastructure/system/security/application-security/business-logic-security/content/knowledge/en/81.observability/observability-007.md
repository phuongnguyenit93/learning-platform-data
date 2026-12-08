# Sensitive telemetry handling: managing sensitive data in telemetry

## 1. Telemetry is also a path for business data

In the **Observability** chapter, *sensitive telemetry handling* is how you identify, limit, protect, and govern sensitive data appearing in logs, metrics, traces, and audit events. The goal is to investigate approval bypasses, price tampering, unauthorized object actions, or duplicate requests without creating an extra data store prone to exposure or misuse.

A refund API may properly block an unauthorized user's request. However, if an interceptor logs the entire request, the system can still leak login tokens, payout account details, idempotency keys, and order identifiers into logs. Someone authorized only to view operational dashboards could access data the API itself forbids them to read.

The invariant to uphold is:

> Enough information to observe and explain business decisions must be collected within a defined scope; telemetry must never open a bypass around object-level authorization, tenant isolation, or confidential data.

A denial decision does not make a request safe to log verbatim. Attackers can deliberately send secrets, personal data, very long strings, or control characters inside blocked requests to inject them into logging systems.

## 2. Distinguishing signal types and purposes

Not every telemetry type needs the same detail level or retention mechanism.

| Signal type | Primary question | Data to prioritize |
|---|---|---|
| Metrics | Did frequency, ratios, or latency shift? | Aggregated counters/histograms, bounded labels |
| Diagnostic logs | Which branch did a single execution take? | Event codes, reason codes, controlled correlation references |
| Traces | Where did time go and how do steps relate? | Operation name, status, duration, selected attributes |
| Audit events | Who performed which action, under which decision, with what effect? | Schema-enforced events, trustworthy emitter, required IDs and evidence in restricted storage |

Metrics do not need emails to count `ownership_mismatch`. Traces do not need request bodies to show an evaluator took 300 ms due to a slow state store. Audits may require richer details to explain a price change, yet those details should not be copied into general dashboards.

Also distinguish two event types:

- **Check decision:** whether a rule allowed, denied, or failed to evaluate at a given moment.
- **Business effect:** whether a transaction committed a refund or a specific state transition.

A log saying `decision=allow` does not prove an effect committed. Separating semantics both cuts unnecessary data and prevents misinvestigations from incomplete records.

## 3. Classifying data before collection

### 3.1. Passwords are not the only sensitive data

Sensitive data in the business logic protection module can fall into these categories:

| Category | Examples | Default handling in ordinary telemetry |
|---|---|---|
| Access secrets | Passwords, access tokens, refresh tokens, session cookies, API keys | Do not collect; do not log even encrypted values just for debugging |
| Capability tokens | Password-reset links, verification codes, pre-signed URLs | Do not log values or full URLs |
| Identifying data | Emails, phone numbers, addresses, internal user IDs | Collect only with clear purpose; prefer link-restricted references |
| Transaction data | Account numbers, payment details, order contents | Do not put verbatim into ordinary logs/traces; dedicated audit with separate schema if needed |
| Commercial data | Base costs, profit margins, discount tiers, partner terms | Select minimal fields; restrict read access |
| Anti-abuse internals | Risk thresholds, scoring formulas, approval exceptions | Use decision codes in general telemetry; details in restricted investigative channels |
| Linkable identifiers | Order ID, correlation ID, trace ID, idempotency key | Evaluate linkability and cardinality; do not assume harmless |

A client-submitted idempotency key may contain an email or order details. Never assume every key is a safe random string. To connect attempts, generate a server-managed operation reference or a clearly scoped reference token rather than logging the raw key.

### 3.2. Field combinations can be more sensitive than single fields

Exact timestamps, tenant, operation type, and transaction value together can suffice to link an event to a specific person or customer. Even actor pseudonyms can enable long-term behavioral tracking.

Thus, "no name or email" does not automatically mean anonymous data. Assess linkability across logs, traces, customer-support systems, and business databases.

For sensitive decisions, disclose detailed reasons only to personnel with investigative need. API responses to unauthorized users should not reveal whether someone else's order was approved or how much limit remains.

## 4. Minimizing data at the source with an allowlist schema

### 4.1. Choose fields to emit rather than trying to scrub every dangerous field

Leak-prone patterns:

```java
log.info("refund request={}", request);
log.warn("rule failed payload={}", objectMapper.writeValueAsString(command));
```

A DTO that has only an ID and amount today may gain an account number or partner token tomorrow. Serializing whole objects makes new fields flow into logs automatically without an explicit collection decision.

A safer design is a schema with explicitly selected fields:

```json
{
  "event": "business_rule_decision",
  "schema_version": 1,
  "event_id": "evt-generated-by-server",
  "occurred_at": "2026-11-22T02:00:00Z",
  "correlation_ref": "corr-generated-by-server",
  "tenant_ref": "h2.tenant-reference",
  "actor_ref": "h2.actor-reference",
  "object_type": "refund_request",
  "object_ref": "h2.object-reference",
  "operation": "refund",
  "rule": "refund_approval_required",
  "decision": "deny",
  "reason": "approval_missing",
  "rule_revision": "approval-policy-3",
  "entrypoint": "api"
}
```

The reference values above only illustrate form, not real tokens or mandatory formats. Timestamps are server-generated; rule, reason, operation, and entrypoint come from managed catalogs. Tenant, actor, and object references derive from verified context, not arbitrary fields in the request.

This schema excludes request bodies, authorization headers, idempotency key values, exception text, and risk formulas. If investigations need additional data, specify exact fields, storage location, read permissions, and retention duration.

### 4.2. Schema boundaries to protect

- Accept only declared fields; constrain types, lengths, and value sets.
- Disallow catch-all fields like `extra`, `metadata`, or `context` that let callers stuff whole requests behind the schema.
- Normalize enums and references in shared components; do not leave each controller to improvise.
- Invalid fields must be rejected or stripped per contract; never dump raw failing events into side logs to "debug the schema."
- If quarantining invalid events is necessary, retain only safely processed data or error metadata; never turn quarantine into a raw payload warehouse.

Collector-level filters are a supplemental defense. They cannot erase data already written to stdout, local files, or pre-collector queues. Data minimization must begin before the first write.

## 5. Choosing the right protection technique per data class

### 5.1. Omission, redaction, masking, pseudonymization, and encryption have different goals

| Technique | Suitable when | Limitations |
|---|---|---|
| Do not collect | Value is unnecessary for observability goals | Cannot investigate using that exact value; pick another signal |
| Redaction | Structure is needed while completely removing sensitive values | Field-name filters can miss aliases or nested fields |
| Masking | Partial display needed in appropriately permissioned channels | Remaining characters may still identify or link |
| HMAC pseudonym | Need to correlate events by identifier within a defined scope | Still linkable; must protect keys and read permissions |
| Encryption | Data must be protected in transit or at rest | Users with decryption access still read it; does not replace minimization |

For instance, masking an email as `p***@example.test` still exposes the domain and can identify someone in a small tenant. Keeping the last four digits of an account number also does not make logs public data.

Do not hash passwords or tokens and log them to prove they were masked. For secrets unneeded in telemetry, the right choice is not to collect them. Stable digests can also become unexpected correlation tools.

### 5.2. HMAC for scoped identifier references

Directly hashing emails or phone numbers is usually insufficient against guessing because value spaces are predictable. When legitimate correlation is needed, generate references using HMAC with a secret key:

```text
reference = HMAC-SHA256(
  secretKey,
  encodeLengthPrefixed(
    "telemetry-reference-v2",
    tenantId,
    objectKind,
    canonicalIdentifier
  )
)
```

Including domain, tenant, and object kind prevents accidentally reusing the same reference across purposes or tenants. Explicit length-prefixed encoding prevents two different tuples from producing the same message through ambiguous string concatenation.

Accompanying requirements:

1. Obtain keys from a secret management system; never hardcode or log them.
2. Define canonicalization per ID type; do not arbitrarily fold case if identifiers are case-sensitive.
3. Keep outputs long enough; do not truncate to a few characters prone to collisions.
4. Manage key versions and desired correlation horizons; rotation can give an entity a new reference afterward.
5. Never call references anonymous data. They still require access control and retention governance.
6. If the key leaks, predictable identifiers can be brute-forced; key protection is part of the design.

Any service resolving references back to real objects, if one exists, needs separate authorization and auditing. Never expose a free-for-all lookup API to everyone reading logs.

If reference generation fails, never fall back to writing raw IDs. For optional telemetry, drop the event or field per contract; for mandatory audits, handle errors according to defined business policy.

## 6. Commonly overlooked leak points

### 6.1. HTTP logs at gateways and applications

Even when a service avoids logging bodies, proxies, gateways, or access loggers can still log URLs containing query strings. A URL like `/reset?token=...` or `/orders?email=...` creates exposure before the business handler is ever called.

Prefer route templates like `/orders/{orderId}` for operation names and route fields. Do not collect query strings, cookies, or authorization headers by default. Exclusion lists must cover logging frameworks, middleware, HTTP clients, and their debug modes.

Fields like `User-Agent`, IP addresses, and client-sent headers can also identify, link, or bloat data volumes. If needed for abuse detection, choose bounded representations and appropriate storage channels rather than logging all headers.

### 6.2. Exceptions and dependency error messages

Exceptions can carry bound SQL queries, connection strings, pre-signed URLs, or partner response bodies. Calling `log.error("failed", ex)` typically prints both messages and cause chains; avoiding direct request logging does not close that leak.

An ordinary diagnostic record can retain just:

```text
event=rule_evaluation_failed
rule=refund_approval_required
error_code=dependency_unavailable
correlation_ref=corr-generated-by-server
```

If stack traces are needed, use controlled channels and sanitizers, avoiding local variables, payloads, or raw sensitive messages. Never build a fallback like "if serializer fails, print the whole object and exception."

### 6.3. Traces, span attributes, and baggage

Auto-instrumentation may capture URLs, query statements, headers, or remote call details before business code creates custom spans. Configure it at the emitting source rather than fixing only manually created spans.

A span sufficient to investigate a check step may contain:

```text
span_name: refund.evaluate_approval
operation: refund
rule: refund_approval_required
decision: deny
reason: approval_missing
```

Do not put request bodies, account numbers, or token values into span names, attributes, or span events. Do not pass sensitive data in baggage: context items can propagate across many services or outbound calls.

Trace context from requests is untrusted input. Validate format and length on intake, and keep it distinct from server-managed references. It does not prove authorization, identity provenance, or audit event integrity. Never let clients turn on verbose capture via a debug header or sampling flag.

### 6.4. Metrics and exemplars

Metrics should use bounded labels like rule, operation, entrypoint, decision, and reason. Never add actor references, order references, or trace IDs as labels, even when pseudonymized.

Appropriate example:

```text
business_rule_decisions_total{
  rule="refund_approval_required",
  operation="refund",
  entrypoint="api",
  decision="deny",
  reason="approval_missing"
} 42
```

If the platform supports exemplars linking metrics to traces, trace access paths must still be restricted. Someone permitted to view aggregate charts is not automatically authorized to read every detail of linked traces.

Aggregate metrics can also leak information when groups are tiny—such as a per-tenant chart for a single-user tenant. Controlling cardinality and protecting privacy are related, yet not identical problems.

### 6.5. Queues, dead-letter queues, and temporary files

An event sanitized in dashboards can still exist verbatim in intermediate layers:

```text
stdout or local files
→ agent buffers
→ collector queues
→ dead-letter queues
→ search indices
→ query result caches
→ exported files or backups
```

Feed only field-selected, safely processed events into the pipeline. Protect queues, disk spools, and dead-letter queues with proper read permissions, encryption, and retention limits. Invalid-event notifications should hold schema error codes and minimal metadata, without embedding raw payloads.

Debug dumps, heap dumps, and core dumps can also contain pre-redaction data. They need dedicated authorization and retention controls; never assume safety just because a file was generated for diagnostics.

## 7. Controlled event creation example in Java

The pseudocode below illustrates explicit mapping from verified context into a telemetry event. Types are hypothetical to express design, independent of any specific library:

```java
public void recordRefundApprovalDecision(
        VerifiedBusinessContext context,
        ValidatedRuleResult result) {

    // Best-effort boundary encompasses reference generation and serialization.
    decisionTelemetry.tryBuildAndEmitSanitized(() -> DecisionEvent.of(
        1,
        eventIds.nextServerEventId(),
        clock.instant(),
        correlation.currentServerReference(),
        references.forTenant(context.tenantId()),
        references.forActor(
            context.tenantId(), context.actorId()),
        references.forObject(
            context.tenantId(),
            ObjectKind.REFUND_REQUEST,
            context.refundRequestId()),
        Operation.REFUND,
        RuleId.REFUND_APPROVAL_REQUIRED,
        result.decision(),
        result.reason(),
        policy.auditRevision(),
        EntryPoint.API
    ));
}
```

`ValidatedRuleResult` is a result already checked by the business layer against the decision/reason contract; that validation is not delegated to telemetry. The `tryBuildAndEmitSanitized` adapter wraps mapping, reference creation, and serialization: errors in these steps must follow best-effort handling without falling back to raw data or changing business decisions.

`VerifiedBusinessContext` must be built after authenticating and resolving tenant, actor, and object. Do not merely rename a client DTO to "verified" and treat it as safe. For requests targeting unauthorized objects, collect only facts permitted to be known; never load another user's object details just to populate logs.

`references` enforces the defined reference-generation policy. Enums and schemas block adding arbitrary strings to events. Whenever the schema expands, evaluate new fields for purpose and sensitivity before release.

The publisher never receives the full `request`, `command`, `headers`, or `Throwable`. If serialization fails, emit only a safe diagnostic like `telemetry_schema_encode_failed`; never print the original object. If the event is a mandatory audit, use a separate durable persistence contract rather than relying on a best-effort method.

## 8. Preventing log injection and pipeline abuse

Attackers can submit fake names containing newlines, control characters, or JSON resembling a success event. Direct string concatenation can trick readers or parsers into misreading record boundaries:

```text
hypothetical input:
  bad-value\r\nlevel=INFO event=approval_granted
```

Structured logging with a proper encoder keeps data inside a field and escapes control characters. However, it does not protect secrets by itself: a properly escaped token is still an exposed token.

Combine:

- Allowlisted fields and explicit data provenance.
- Length, type, and value-set bounds before serialization.
- Safe encoders and viewers that do not interpret data as commands or markup.
- Parameterized queries or safe query builders when searching by input; never concatenate user data into log-store queries.
- Quotas on buffers, event counts, and processing cost so blocked requests cannot fill disks or memory.

Event codes like `approval_granted` must be server-emitted from an authoritative path. Clients must never choose event names, decisions, or actors to spoof a successful business event.

Diagnostic log rate limiting or sampling may be needed under floods. Disclose which data slices may be missing; never arbitrarily sample mandatory audits or counters and still present them as complete evidence.

## 9. Access controls must follow data across every system

### 9.1. Dashboard view access does not equal detail read access

A tiered model might be:

| Role group | Information scope |
|---|---|
| Routine operational monitoring | Aggregate metrics and minimized logs |
| Application incident investigation | Needed logs/traces, scoped to assigned services and environments |
| Security or business investigation | Audits and supplemental case facts, with access logging |
| Telemetry platform administration | Infrastructure management; reading sensitive payloads reviewed separately |

Do not assume collector administrators need permission to decrypt every audit record. Separate infrastructure administration, data reading, and key management where design permits.

In multi-tenant systems, query restrictions must be enforced at the backend or a trusted authorization tier. Tenant filters in a UI are insufficient if users can edit queries or call the log store API directly.

Tenant or actor references in logs are not authorization proof. Even an unguessable reference does not replace checking whether the reader has permission to view that data.

### 9.2. Data export paths need controls too

Read permissions must extend to shared dashboards, trace links, query APIs, CSV exports, reports, screenshots, and support-tool attachments. Sharing a private dashboard via a public URL can break the entire authorization model of the underlying store.

Exports must constrain scope, selected columns, and time ranges, with expiration policies and creator tracking where required. Never ship raw logs to another system merely because it is easier to search.

For elevated investigative access, use time-bound grants, clear case scopes, and access auditing. Avoid shared support accounts that erase visibility into who read or exported data.

### 9.3. Transport security and emitter trustworthiness

Connections among applications, collectors, and stores must be authenticated and protected in transit. Grant write access only to legitimate producers; dashboard viewers must never be able to inject events that look like business-service emissions.

Encryption at rest protects media on disk, yet does not stop an overly broad query account. Identifier HMACs only produce references; they do not prove whole log events are untampered.

If audits require tamper resistance or tamper detection, explicitly design controls such as append-only write rights, deletion restrictions, authenticated emitters, integrity verification, and gap monitoring. Never assume JSON formatting or an event ID suffices for tamper-evident evidence.

## 10. Data lifecycle, retention, and deletion

### 10.1. Define policies by purpose

Data permitted in audits does not automatically get kept for the same duration in every diagnostic copy. Separate policies as follows:

| Store | Purpose | Decisions required |
|---|---|---|
| Diagnostic logs | Debugging and operational triage | Minimal fields, appropriately short duration, search restrictions |
| Traces | Flow and latency analysis | Sampling, attributes, retention, and drill-down permissions |
| Business audits | Explaining critical decisions and changes | Completeness, integrity, retention, and dedicated read access |
| Aggregate metrics | Trend monitoring | Labels, aggregation level, and useful lifespan |
| Queues, spools, dead-letter queues | Forwarding or error handling | Capacity, read permissions, expiration, and cleanup procedures |
| Exports, snapshots, backups | Controlled sharing or recovery | Copy inventory, access controls, expiration times |

Do not pick a single retention period merely because the search engine supports it. Decisions must align with concrete system needs and requirements rather than infrastructure's ability to store data forever.

### 10.2. Deleting from an index does not delete all copies

A deletion or data-minimization process must track every sink that received events: hot indices, archives, query caches, spools, dead-letter queues, exports, and backups. A record disappearing from a search screen can still survive in downloaded files.

If backups cannot selectively delete immediately, control access, expiration, and restore procedures so purged records are not unconditionally re-indexed. Promises made to users and internal teams must reflect real system capabilities.

Rotating HMAC keys does not erase old references or stop anyone holding prior copies from correlating them together. Shared-key encryption also does not automatically let you erase one subject's data via key destruction without affecting others. Designs relying on crypto-shredding must establish matching key granularity and key copies from the start.

Do not build a full personal-data lookup table just to make log searches convenient. If subject-based lookup or deletion is needed, scope that capability narrowly with separate access controls and lifecycle rules.

## 11. Telemetry failures and mandatory audits have different contracts

### 11.1. Diagnostic telemetry is normally best-effort

If the collector fails to receive data, the business operation must never flip from `deny` to `allow`. Likewise, logger exceptions must not mask original errors or falsely return success.

For optional diagnostic events, use bounded queues and drop per policy when full. Dropped events should be observable through an appropriate mechanism, without logging original payloads to report that payloads were dropped.

Never make unbounded synchronous network calls to ship logs inside a refund transaction. Slow observability systems must not hold business locks beyond designed limits.

### 11.2. Mandatory audit is an up-front condition

Certain actions may require durable audit records alongside business changes. In those cases, specify explicitly whether the action is rejected if the audit cannot be written.

For example, a transaction can write the state change and a minimized audit outbox record in the same database. Only after commit does a publisher forward events to the audit store:

```text
Transaction:
  check authorization and invariants
  → write business change
  → write field-selected audit outbox
  → commit

Publisher:
  read committed outbox
  → send to protected audit store
  → mark forwarded per retry protocol
```

If writing the outbox fails and the contract marks it mandatory, the transaction must roll back per design. If the exporter fails after commit, never claim the business effect rolled back; the outbox must retry and alert on backlogs.

Retries can deliver an event multiple times. Stable event IDs and receiver-side deduplication preserve event meaning without implying the pipeline magically achieves exactly-once delivery. All outbox and queue copies must still obey sensitive-data policies.

Do not mix mandatory audit channels with debug logs under a shared drop or sampling policy. Conversely, do not block business operations on every diagnostic log failure unless the product actually requires it.

## 12. When sensitive data exposure is discovered

Incident response must simultaneously stop new emissions, restrict access, and assess already-propagated data. A practical sequence:

1. **Stop the source:** fix or disable the leaking capture path, including middleware, auto-instrumentation, and debug modes. Downstream pipeline filters are only supplemental.
2. **Restrict access:** tighten query, sharing, and export permissions on affected datasets; keep investigative details inside proper channels.
3. **Assess scope:** identify services, time windows, exposed fields, queues, indices, exported files, and recipients that may have received the data.
4. **Invalidate access if needed:** revoke or rotate exposed tokens, sessions, or keys based on secret type and impact scope. Deleting logs does not invalidate a token already copied.
5. **Handle copies:** purge or restrict data per defined procedures, covering caches, spools, dead-letter queues, and backup policies; coordinate with investigative evidence preservation needs.
6. **Verify with test data:** prove the source is fixed and the pipeline no longer ingests sensitive fields.

Never paste real tokens or payloads into tickets, chat, screenshots, or terminal commands when describing the incident. Use event IDs, time ranges, and redacted examples; investigators access raw facts through authorized procedures.

Tweaking one regex is not enough to declare an incident closed. Check encodings, field aliases, nested fields, exceptions, and auto-capture paths that caused the leak initially.

## 13. Testing with synthetic data and real execution paths

### 13.1. Create test markers instead of real secrets

Use easily recognizable synthetic strings in test environments:

```text
password field: CANARY_PASSWORD_NOT_A_REAL_SECRET_81
Authorization: Bearer CANARY_TOKEN_NOT_A_REAL_TOKEN_81
idempotency key: CANARY_CLIENT_KEY_CONTAINS_PERSONAL_DATA_81
nested metadata: CANARY_NESTED_SENSITIVE_VALUE_81
exception message: CANARY_PARTNER_RESPONSE_VALUE_81
```

Place canaries in headers, query strings, nested bodies, dependency responses, and exceptions. Send requests through the gateway, application, collector, and test store, then search for those markers across authorized inspection sinks. The goal is zero occurrences anywhere prohibited by contract—including stdout, error buffers, or dead-letter queues.

Never use production tokens or real personal data to test filters. Where data undergoes transformations like encoding or escaping, test those representations too; searching only for a raw literal string does not prove all leak paths are closed.

### 13.2. Test both data security and investigative value

| Scenario | Observed outcome required |
|---|---|
| Refund blocked for missing approval | Right rule, decision, reason, and correlation present; no raw payload |
| Client alters tenant or actor in request | Telemetry neither spoofs verified context nor leaks other objects' details |
| DTO gains an account-number field | Telemetry schema does not automatically add that field |
| Token in query string or header | Gateway, access logs, spans, and app omit the value |
| Secret inside nested exception | Does not leak through message, cause chain, or fallback logger |
| Trace baggage holds sensitive data | Not propagated or arbitrarily exported to other services |
| Input has newlines, control chars, or spoofed JSON | Creates no fake records or overwritten system fields |
| Very long input or arbitrary reason | Truncated/rejected; does not expand metric label counts by input |
| Same object in same HMAC scope | Reference consistent per contract, raw ID not exposed |
| Same ID across different tenants or object kinds | References stay isolated by defined domain |
| Reference key unavailable | Never falls back to raw ID; behaves per channel policy |
| Tenant A user opens tenant B trace or export | Backend denies, not merely hidden in UI |
| Collector fails or buffer fills | Writes no raw events to side files, alters no business decisions |
| Mandatory audit fails to write | Operation behaves strictly per designed transaction contract |
| Backup restore or queue replay | Does not accidentally reintroduce expired data into queryable stores |

Reference tests must also check rotation, lookup ability, and key access permissions; merely seeing a string "different from the raw ID" does not prove linkability goals are met.

To preserve investigative value, test the opposite direction too: sanitized events still report accurate rules and reasons, link to the corresponding attempt, and are not mislabeled as commits. Overbroad redaction turning every reason into `unknown` severely degrades abuse-detection value.

### 13.3. Temporary debugging must not reopen leak paths

An incident debug configuration must bound service, scope, expiration time, and authorized users. Increasing detail can mean adding branch codes or step durations without turning on body capture.

Limits should be enforced server-side. Never let a client header turn on payload capture, alter metric labels, or extend debug windows indefinitely. Once expired, collected data must still obey access and retention policies rather than becoming forgotten copies.

## 14. Pre-production self-check

1. Which concrete investigative question does each collected field answer?
2. Which secrets are stripped before the first write, including gateways and auto-instrumentation?
3. Do metrics have bounded labels without subject identifiers, even pseudonymized?
4. Where do correlation, actor, and object references originate; can clients spoof them?
5. Are hashing, masking, or encryption being used as excuses to retain unnecessary data?
6. Who can read logs, traces, audits, and exports; are permissions enforced at the backend?
7. Does the schema stop new fields, exceptions, or arbitrary metadata from flowing into the pipeline?
8. Do queues, dead-letter queues, temporary files, caches, and backups follow the same data-protection policy?
9. Do best-effort channels and mandatory audits have separate failure, durability, and sampling contracts?
10. When a leak is detected, can you stop the source, locate copies, and invalidate exposed secrets?

Good design preserves the decision and effect information needed for investigation while limiting reading, linking, and reuse of data. Object-level authorization, tenant isolation, and business invariants must stay protected as data moves from the application into the entire observability stack.
