# Preserve Evidence — Preserving Evidence During Injection Incident Response

> **Chapter:** Incident response  
> **Lesson:** Preserve evidence  
> **Module:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Focus:** Preserve verifiable traces of injection incidents across applications, APIs, databases, servers, browsers, and AI/tool workflows. Content covers SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS, and prompt injection; focusing on integrity, provenance, continuity, privacy protection, and timeline reconstruction.

## Learning Objectives

After this lesson, you can:

1. Explain **preserve evidence** in incident response and the differences among **detection, collection, preservation, analysis, reporting, and disposal/destruction** of evidence.
2. Distinguish **volatile** from **persistent data**, prioritizing collection appropriately without imposing further impact on a compromised system.
3. Build an evidence inventory from WAF/CDN, load balancers, applications, containers, hosts, databases, object storage, queues, browsers, CI/CD, IAM, and tool/LLM logs.
4. Establish a **chain of custody** recording who handled artifacts, when, for what purpose, to whom they were transferred, and what changed.
5. Use **cryptographic hashes**, immutable/versioned storage, and restricted access to verify integrity; understand hash limitations.
6. Normalize timestamps and request/session/trace IDs while preserving original timezones, clock skew, and timestamp precision.
7. Design evidence-collection processes that do not leak secrets/PII, replay payloads, or amplify incident impact.
8. Separate **strictly observed** data from conclusions about exploitability, execution, side effects, or exfiltration.
9. Apply auditable playbooks for SQL/NoSQL, OS command, template, XSS, LDAP/XPath, stored injection, and prompt injection.
10. Design tests, inventories, handoffs, retention, and post-incident reviews so evidence remains useful for forensic analysis, remediation, and post-incident review.

## 1. What Is Preserve Evidence?

**Preserve evidence** is the set of measures aimed at **keeping incident-related evidence in a verifiable and traceable state**. Useful evidence contains not only the data itself, but also metadata proving:

- Which system, timestamp, and process it originated from.
- Who collected it, who has access, and who processed or transferred it.
- Whether it was captured before or after containment/restart/deployment.
- What conditions, limitations, or discrepancies might affect conclusions.
- Whether the original and analysis copies remain intact.
- Whether it correlates with the timeline and other evidence.

For injection, evidence may include **request metadata, application traces, SQL audit events, process creation records, response statuses, file artifacts, DOM snapshots, and workflow/tool decision logs**. Not every incident needs a full disk image or memory dump.

**Goal:** Ensure information used for decisions and investigations is not lost, altered, misattributed, or interpreted beyond what the evidence supports.

## 2. Preservation Does Not Mean Collecting as Much as Possible

Collecting too little can lose timeline milestones, attack paths, or proof of data alteration. Collecting too much can:

- Leak personal data, secrets, and out-of-scope documents.
- Increase storage, transfer, analysis, and legal-processing costs.
- Create additional sensitive copies and widen the attack surface.
- Slow down containment or cause memory/I/O exhaustion on live machines.
- Lead staff to read/decode unsafely handled payloads.
- Create noise that obscures real indicators.

Define the **incident scope, hypotheses to verify, required evidence sources, retention periods, and authorized viewers**. Collect the minimum data sufficient to reconstruct events.

> **Principle:** Collect the right evidence, at the right time, under the right authority; do not build an unmanaged "incident data lake."

## 3. Security Properties of Evidence Preservation

| Property | Meaning | Example for injection |
| --- | --- | --- |
| **Integrity** | Data is not altered without record | Log file hashed upon ingestion |
| **Authenticity/provenance** | Origin and creation method are known | Audit stream from gateway carries system identity |
| **Completeness per scope** | Collection scope and gaps are explicit | Log window covers before and after suspect period |
| **Confidentiality** | No data exposure during collection/storage/transfer | Raw HTTP bodies holding PII are restricted |
| **Availability** | Evidence stays accessible when needed | Object storage has proper retention |
| **Traceability** | Every interaction is recorded | Chain-of-custody events |
| **Reproducibility** | Verifiable via clear procedures | Hashes, manifests, transform versions |
| **Legal/organizational defensibility** | Collected under proper authority and process | Approvals, scope, retention/legal hold exist |

A matching hash detects **byte modifications** yet does not by itself prove which system generated the file or that it wasn't altered **before hashing**. Multiple layers are needed: trusted sources, timestamps, access controls, and collection logs.

## 4. Incident Response Phases and Where Preservation Fits

```mermaid
flowchart LR
  A[Detect / alert] --> B[Triage + scope]
  B --> C[Preserve volatile evidence]
  C --> D[Acquire relevant artifacts]
  D --> E[Contain safely]
  E --> F[Analyze copies]
  F --> G[Eradicate / recover]
  G --> H[Verify + lessons]
  B -. ongoing collection .-> D
  E -. additional evidence .-> D
  I[AuthZ + privacy + chain of custody] --> C
  I --> D
  I --> F
```

This is a conceptual model, **not a rigid order for every incident**. If an incident causes immediate harm or active data leakage, responders may need to **contain before** some forensic steps. Record actions and their effects on evidence.

**Never delay isolating a dangerous system just to achieve a "perfect" evidence bundle.** Tradeoff decisions must be made by the incident commander/authorized team based on impact.

## 5. Opening Questions Before Collecting Evidence

1. Which event triggered detection first? How reliable is the alert?
2. Which systems/services/tenants/users may be impacted?
3. Is the hypothesized injection SQL/NoSQL, command, template, XSS, or prompt injection?
4. Are any **entry points** and **sinks** already known, or is there only an initial signal?
5. Is malicious activity ongoing, requiring urgent containment?
6. Which data will vanish when requests end, processes restart, or pods reschedule?
7. Which time window needs preserving? Are system clocks skewed?
8. Which logs/objects undergo automatic retention or rotation?
9. Who is authorized to access accounts, hosts, containers, tenants, and data?
10. Which evidence contains secrets/PII or belongs to third-party customers?
11. Are snapshots/log exports/forensic tools approved?
12. If an action modifies a system, who logs the change and how it affects conclusions?

**Never use investigative needs as an excuse to exceed data access authority.** Collect within assigned scope and explicitly document what cannot be collected.

## 6. Incident Timelines Must Rest on Events, Not Guesswork

A solid timeline distinguishes:

- **Event time:** when the action actually occurred per the source.
- **Ingestion time:** when the collector/SIEM received the log.
- **Detection time:** when the rule/analyst detected it.
- **Preservation time:** when the evidence copy was captured/exported.
- **Analysis time:** when the investigator drew conclusions.
- **Containment time:** when rules/networks/credentials were changed.
- **Recovery time:** when the system returned to its desired state.

Example:

```text
2026-11-30T07:20:13.125Z  event: API request observed
2026-11-30T07:20:14.040Z  ingestion: alert collector receives event
2026-11-30T07:25:00Z      detection: investigation opened
2026-11-30T07:31:12Z      preservation: audit export captured
2026-11-30T07:35:00Z      containment: API key disabled
```

These are **hypothetical milestones**, not real incident data. Never fabricate a "millisecond-accurate" timestamp if the source only has second precision.

## 7. UTC, Timezones, Clock Drift, and Event Ordering

Normalizing timestamps to UTC aids correlation, while preserving:

- Original timestamp string.
- Timezone offset or timezone name if known.
- Timestamp precision supported by the source.
- Clock sync source and estimated drift/skew if evidenced.
- Collector receipt timestamps alongside application-recorded timestamps.
- Sequence/monotonic ID ordering when timestamps tie.

For example, a log showing `2026-11-30 14:20 +07:00` equals `2026-11-30T07:20:00Z`. If a log's timezone is unknown, **never assume** UTC and present event ordering as verified.

**A few minutes of clock skew can invalidate "request A caused update B"**, especially in distributed systems.

## 8. Volatile Data and Collection Priority

| Category | Examples | Loss risk |
| --- | --- | --- |
| Process state | Process tree, PIDs, redacted command lines, open files | Process exit/restart |
| Network state | Connections, endpoints, NAT mappings | Connection close/TTL |
| Memory | Runtime memory, in-memory caches/tokens | Host/pod restart |
| Container/pod | Container ID, ephemeral filesystem, logs | Reschedule/recreation |
| Temporary storage | `/tmp`, temp uploads, decompressed artifacts | Auto-cleanup |
| Queue/job state | In-flight messages, retries, dedup/acks | Ack, expiration |
| Session/token state | Revocations/expiries, active sessions | TTL/rotation |
| App/DB caches | Cached queries/results/keys | Eviction |
| Streaming responses | Partial bytes/events, request IDs | Stream termination |
| Cloud control plane | Short-retention audit/log feeds | Rotation/retention |
| Long-lived storage | DB records, object versions, backups | GC/retention/deletion |

**Order of volatility** is a prioritization method, not a license to dump memory from arbitrary hosts. Memory acquisition is highly sensitive, performance-heavy, and requires approved tooling/personnel.

## 9. Volatile Does Not Mean "Dump Everything Immediately"

Memory, network captures, or full filesystem images can hold:

- Credentials/tokens.
- Out-of-scope customer data.
- Secret keys and confidential information.
- In-flight documents belonging to other tenants.
- Information from unrelated sessions.

An appropriate sequence may be:

1. Record host/process/runtime markers.
2. Collect minimally intrusive metadata first.
3. Preserve short-retention log/snapshot sources.
4. Assess whether live response/memory capture is needed.
5. Obtain approvals and use authenticated forensic tool procedures when needed.
6. Document performance impacts and potential evidence alteration.
7. Transfer captures over secure channels with restricted permissions.

**Memory capture is a purpose- and risk-driven decision**, not a default step for every XSS or validation error.

## 10. Separating Original, Preserved, and Analysis Copies

There should be at least three logical roles:

- **Original/source:** data source or system where events occurred.
- **Preserved artifact:** captured copy/bundle with metadata and hash, write-restricted.
- **Working copy:** copy analysts use to search, redact, parse, and build timelines.

```mermaid
flowchart TD
  O[Original source system] -->|Authorized acquisition| P[Preserved artifact]
  P --> H[Hash + manifest + access controls]
  P -->|Verified working copy| W[Analysis workspace]
  W --> R[Derived report / indicators]
  R --> F[Findings with artifact references]
  X[Custody and audit ledger] --> P
  X --> W
  X --> R
```

If creating a redacted version for sharing, preserve the restricted original and explicitly document:

- Which fields/segments were removed in the release copy.
- Who decided on redaction.
- Tool/version/transform and timestamp.
- Hashes of **both original and released copies**.
- Who is authorized to view each version.

**Never edit a preserved artifact directly to "clean" payloads.** Derived files must be separate and traceable.

## 11. What Is Chain of Custody?

**Chain of custody** is a continuous ledger demonstrating evidence stewardship: who collected, stored, accessed, handed off, analyzed, or transformed copies, where, when, and why.

Minimum fields typically include:

| Field | Purpose |
| --- | --- |
| `case_id` | Authorized incident/investigation |
| `artifact_id` | Unique identifier per evidence item |
| `source_system` | Service/host/tenant/log stream |
| `collection_method` | Export API, snapshot, approved tool |
| `collector_id` | Person/service that collected it |
| `collected_at` | Timestamp + timezone/precision |
| `source_time_range` | Event time span of the evidence |
| `original_location` | Logical source, leaking no secrets |
| `hash_algorithm`/`hash_value` | Byte-level artifact verification |
| `storage_location` | Preservation store with ACLs |
| `transfer_log` | Handoffs/ingestions/exports |
| `access_log` | Who viewed/exported/copied |
| `classification` | Data/PII classification |
| `limitations` | Missing data, skew, filtering |
| `retention_policy` | Retention schedule or legal hold |

A strong chain of custody **proves process**, yet does not substitute for technical evidence that an exploit occurred.

## 12. Sample Evidence Manifest

An **illustrative** JSON manifest:

```json
{
  "case_id": "IR-2026-0042",
  "artifact_id": "ART-0007",
  "source_system": "api-gateway-staging",
  "source_time_start": "2026-11-30T07:00:00Z",
  "source_time_end": "2026-11-30T07:30:00Z",
  "collected_at": "2026-11-30T07:35:00Z",
  "collector_id": "responder-17",
  "collection_method": "authorized_log_export",
  "original_format": "jsonl",
  "byte_length": 35124,
  "hash_algorithm": "SHA-256",
  "sha256": "example-placeholder-not-a-real-hash",
  "classification": "restricted",
  "custody_status": "preserved",
  "notes": "Test-only example; verify hash before relying on it."
}
```

The `sha256` field is an **illustrative placeholder**, not a verifiable digest. In real environments, record the digest computed by tooling from the collected bytes.

Manifests must be signed or stored in an audit/immutable store per policy; otherwise an attacker could alter **both manifest and artifact**. State explicitly whether the verification hash was computed **before or after** compression/encryption/export transforms.

## 13. Cryptographic Hashes: Verifying Byte Integrity

SHA-256 or an appropriate cryptographic digest helps:

1. Establish artifact bytes at collection time.
2. Verify transfers/uploads were unaltered.
3. Verify a working copy matches the preserved original.
4. Detect whether a fresh export changed contents.
5. Link reports to exact artifact versions.

**Hashes do not ensure authenticity by themselves** if the source machine was compromised pre-collection, if hashes sit where an attacker can modify them, or if the collector omits provenance.

For object/log streams, identical semantic records can serialize with different field order or newlines; byte digests will differ despite identical semantics. **Document byte representation and export tool/version.**

## 14. Command-Line Hashing Examples

The commands below illustrate hashing **an already-authorized export**, not operating on out-of-scope production systems.

### Linux/macOS with `sha256sum`

```bash
sha256sum evidence-export.jsonl
```

Some macOS environments use `shasum -a 256` if `sha256sum` is absent.

### Windows PowerShell

```powershell
Get-FileHash -LiteralPath ".\evidence-export.jsonl" -Algorithm SHA256
```

Notes:

- Record digests in a trusted **manifest/tamper-resistant store**.
- After transfers, recompute hashes at the destination and compare exact values.
- Avoid printing raw artifact contents to unnecessary terminal/session logs.
- Never swap evidence with another file sharing the same name.
- Separate archive digests from inner file digests where needed.
- Never delete originals merely because a working copy's hash matches.

**Hashing supports chain of custody**; it is not the entire chain of custody.

## 15. Acquisition Record: Every Collection Needs a Log

A record should state:

```text
Case: IR-2026-0042
Artifact: ART-0007
Source: API gateway audit stream
Scope: 2026-11-30 07:00–07:30 UTC
Collector: responder-17
Authority: Approved IR collection request
Method: Vendor audit export API / approved account
Tool version: Recorded
Filter: route=/api/search, test tenant
Export format: JSONL, original fields preserved
Original raw values: Restricted, not copied to ticket
Integrity: SHA-256 calculated on downloaded bytes
Storage: Protected evidence bucket, retention policy set
Known gaps: Proxy internal error events from 07:12–07:14 missing
Next handoff: Security analyst, working copy only
```

This is a **hypothetical scenario template**, not evidence collected in this session. Its value lies in **clarity of scope, source, limitations, and accountability**.

## 16. Collecting Logs From WAF, CDN, and Reverse Proxies

For HTTP injection, ingress is the first point that can record requests:

- Edge/CDN request ID and timestamp.
- WAF rule ID, action **allow/block/challenge/log-only**.
- HTTP method, normalized path, route ID.
- Client IP per trusted proxy chain, `X-Forwarded-*` origin.
- Host, user agent, and bounded/normalized headers.
- Response status/bytes/latency.
- Upstream origin and load balancer target.
- Rate limit/quota events.
- Routing traces, redirects, or gateway-generated error responses.

### Questions to Record

1. Was the WAF in enforce or monitor-only mode when indicators appeared?
2. Is the event raw request, normalized request, or decoded representation?
3. Did the CDN/proxy rewrite paths/queries/headers before forwarding to the app?
4. Did sampling drop relevant events?
5. Do logs distinguish requests **blocked at the edge** from requests reaching the app?
6. Do logs hold raw query strings with PII/secrets?
7. Is client IP trustworthy or from a user-spoofable header?
8. Are source/collector clocks accurate and timezones consistent?

**A WAF block event does not prove a payload reached the application sink.** It may just be a blocked attempt or false positive; conclusions need next-layer logs.

## 17. Application Logs: What to Keep and What to Avoid

Application logs are valuable when they contain:

- Server-generated request/trace IDs.
- Route/operation IDs, build/deploy revisions.
- Privilege-scoped authenticated principal/tenant references.
- Typed validation failures or exception classes.
- Middleware decisions: accepted/rejected.
- Business operation outcomes, commit/rollback.
- Safe database operation identifiers, not raw queries unless necessary.
- Tool/action IDs and authorization decisions if any.
- Relative execution timing with clock metadata.

Do not collect indiscriminately:

- `Authorization`/`Cookie` headers.
- Passwords, access tokens, OTPs, API keys, signed URLs.
- Raw POST bodies, form fields, file uploads.
- DB bind parameters, full query text with sensitive values.
- Full stack traces/error causes holding secrets.
- Unnecessary HTML/template/LLM prompt contents.

**Structured logs preserve structure better than arbitrary string concatenation**, yet verify the logger escapes control characters, caps sizes/truncation, and redacts accurately.

## 18. Request ID, Trace ID, and Session ID Are Not Interchangeable

Systems commonly use multiple identifiers:

| Identifier | Meaning | Limitation |
| --- | --- | --- |
| `edge_request_id` | Assigned at CDN/proxy | Does not confirm end-user |
| `app_request_id` | Assigned per app execution | May regenerate on each retry |
| `trace_id`/`span_id` | Links distributed traces | Not an authorization token |
| `session_id` | Ties to user session | May be a secret; never log raw |
| `user_id`/`principal_id` | Authenticated subject | Must come from trusted auth context |
| `tenant_id` | Data scope | Must be verified against principal |
| `job_id`/`message_id` | Async/queue task | Needs enqueue/ack correlation |
| `operation_id` | Idempotent business operation | Separates request from side effect |

Attackers can send headers like `X-Request-ID` or `X-User-ID`. Never treat raw client headers as trusted identity. If a gateway accepts forwarded IDs, enforce **override/validation** policies and record provenance.

## 19. Database Audit Evidence for SQL/NoSQL Injection

Sources may include:

- DB audit logs of sessions, statement types, and principals/service accounts.
- Query identifiers, normalized fingerprints.
- Connection metadata, application name, transaction IDs.
- Query start/finish times, rows affected, or failure codes if available.
- Transaction begin/commit/rollback as supported by the DB.
- Schema/index permission errors.
- DB changes from CDC/binlog/WAL/audit trails within approved scope.
- Pre- and post-incident snapshots/versions.
- Query plans/versions if genuinely relevant and authorized.

Do not assume full statement text or bind values are recorded. In many systems, audit logging uses sampling, truncation, parameter redaction, or omits certain operations.

### Limitation

**Query observed** differs from **query successfully executed**, and **query executed** differs from **sensitive rows returned/modified**. Combine driver results, transaction outcomes, and downstream events.

## 20. When SQL Injection Is Suspected: Preserve Query Shape

A stronger indicator than a raw WAF alert is:

```text
Untrusted query param
  → application constructs dynamic SQL statement
  → database driver receives altered statement shape
  → execution result/exception
```

In-scope evidence to collect:

1. Verified request metadata across gateway/app.
2. Code build/revision and query builder callsite.
3. App tracing or IAST data flow if enabled.
4. DB audit events with statement **shape/fingerprint**.
5. Parameterization evidence (query template vs. bound values).
6. Transaction ID and outcome.
7. Row impacts/diffs if any, via audited queries or snapshots.
8. Active DB accounts/permissions at the time.
9. Time drift and log coverage gaps.
10. Firewall/egress/detection decisions along the timeline.

**Do not replay suspicious raw inputs on production just to get cleaner query logs.** Reproduction belongs in an isolated environment using synthetic data.

## 21. NoSQL Injection: Log Query Structure While Protecting Values

NoSQL queries can be represented as JSON objects with operators. A useful forensic event can record:

```json
{
  "event_type": "database.query_rejected",
  "request_id": "req-481",
  "collection_id": "users",
  "query_shape_id": "unexpected_operator_object",
  "policy_code": "INVALID_FILTER_SCHEMA",
  "outcome": "rejected"
}
```

Key data:

- Field/operator **types** and schema mismatches.
- Where the request body originated and how many times it was parsed/normalized.
- Whether query objects are built from allowlisted fields or raw payloads.
- Whether the query actually reached the database or was blocked.
- Whether tenant filters were enforced or overwritten.
- Driver operation/transaction outcomes.
- Whether returned results fell outside authorized scope.

Not all drivers provide normalized query auditing. Never reconstruct raw query bodies from truncated log fields and call them "exact originals."

## 22. Process/OS Command Evidence: Who Invoked What, With What Outcome?

When command injection is suspected:

- Process creation events and parent processes.
- Executable paths, file hashes/versions, and signers where relevant.
- Arguments **processed according to data classification**.
- Effective user/account and runtime privileges.
- Working directory and environment metadata.
- Child process tree and exit codes.
- Process start/end timestamps.
- Related network connections or file modifications.
- Tool runner request IDs/job IDs.
- Active sandbox/container boundaries.

**Do not treat a process spawn alone as command injection.** Applications may intentionally run fixed executables with safe argv. Separate shell command source, option parsing, and file/path semantics.

If raw command lines hold secrets, restrict the original and create a redacted version for triage. Avoid pasting command text into public chats/tickets.

## 23. Filesystem Artifacts: Avoid Altering Metadata During Collection

When collecting files suspected of being created/modified by injection:

- Record logical path and scope/owner.
- Record metadata (size, timestamps, permissions, file IDs if supported).
- Record symlinks/hard links/alternate streams when relevant and supported by tooling.
- Capture byte-level copies through approved procedures.
- Compute hashes and compare post-transfer.
- Record filesystem/snapshot time and host clock.
- Never open with applications that auto-execute macros/scripts or modify files.
- Do not change ownership/permissions on originals just for easier reading when alternatives exist.
- Record whether files were quarantined/moved prior to collection.

Some read operations modify access times or trigger antivirus/indexers. **Minimize impact, log all actions, and prefer snapshots/copies** where appropriate.

## 24. Containers and Kubernetes: Ephemeral Evidence

In containerized environments:

- Pod UID, container ID, node ID, image digest.
- Deployment/ReplicaSet revision.
- Container start/end/restart reasons.
- Current/previous container logs per platform.
- Kubernetes events and control-plane audits.
- Pod specs, service accounts, env names **without dumping raw secrets**.
- Volume mounts/PVC snapshots per scope.
- Network policies and ingress/gateway config versions.
- Runtime security/process telemetry.
- Image attestations/provenance.
- External log collector records.

A rescheduled pod can wipe ephemeral filesystems/log buffers. If evidence retention is needed, consider snapshots/retention **before termination**, unless emergency containment dictates otherwise.

**Do not arbitrarily `kubectl exec` into pods to pull data**; privileges, state-alteration risks, and chain of custody must follow team procedures.

## 25. Cloud Evidence: Control-Plane Audits and Object Versions

Depending on cloud/service, sources may include:

- IAM/authentication/role assumption events.
- Storage object accesses, version histories, lifecycle changes.
- Instance/pod/container management events.
- Network flow logs and firewall policy changes.
- API gateway/managed DB audits.
- KMS key usage metadata.
- Secret manager access audits.
- Serverless invocation/log events.
- Deployment/environment configuration changes.
- Evidence bucket ACL, retention, and object-locking events.

### Watch Current Reality

- Logs may not have been enabled prior to the incident.
- Flow logs use sampling/aggregation.
- Control-plane logs do not record payload-level evidence.
- Storage lifecycles may purge versions unless retained early.
- Cloud snapshots differ from application-consistent backups.
- Services vary in snapshot semantics, permissions, pricing, and retention.

**Never claim audit evidence exists just because a cloud "usually provides that feature."** Verify the exact account, region, service, and config at the time of the incident.

## 26. Queues, Workers, and Async Workflow Evidence

An injection can travel from HTTP to a job/worker:

```text
POST /api/export
  → enqueue job with filter
  → worker runs report query
  → writes output to object storage
  → sends link via notification
```

Collect:

1. Origin request ID and principal/tenant.
2. Job/message ID, enqueue time, queue/partition.
3. Message schema **without blindly dumping raw PII**.
4. Producer/consumer build versions.
5. Job start, attempt/retry counts, ack/dead-letter states.
6. Tool/DB/storage actions with outcomes and privileges.
7. Output object ID/version, readers/recipients.
8. Failure/retry/dedup events.
9. Idempotency key scopes if any.
10. Note that workers may have restarted and lost in-flight state.

**HTTP 500 does not prove a job failed to run or commit.** Check outcomes where side effects are recorded.

## 27. HTML, DOM, and XSS: Evidence Needs Both Server and Browser

For reflected/stored/DOM XSS, an HTTP response string is only part of the picture:

- Raw response body and Content-Type **within approved scope**.
- Security headers (CSP, Trusted Types policies if any, `nosniff`).
- Server templates/versions and sanitizer configurations.
- Input sources and output contexts.
- Browser DOM structure after parsing/hydration.
- Relevant console/CSP violation events.
- User/session/page scope where markup was displayed.
- Stored records and modification histories if any.
- Network requests/side effects with actual evidence.
- Browser/extension/version and relevant lab settings.

**A page containing weird markup does not prove code executed.** Distinguish literal text, DOM element creation, script execution, and outbound data transmission.

## 28. Browser Artifacts: Screenshots Are Not Full Copies

Screenshots help show what users saw in the UI, yet cannot prove:

- Original request/response headers and bodies.
- DOM state after async steps/hydration.
- Script execution, network traffic, or CSP enforcement.
- Off-viewport hidden content.
- Who actually viewed the page.
- Which URLs were fetched afterward.
- Session/user authorization.

When collecting browser evidence, use an **approved test browser/forensic workflow**, recording version, timezone, account scope, and timestamps. HARs, DOM snapshots, or session recordings may hold cookies/tokens/PII; filter and restrict access.

**Never load suspect payload pages into a browser holding strong credentials without sandboxing/procedures.**

## 29. Stored XSS: Evidence Across Multiple Points in Time

A stored XSS path often follows:

```mermaid
flowchart LR
  A[User input at t1] --> B[Database record / object]
  B --> C[Admin/API read at t2]
  C --> D[HTML/DOM renderer]
  D --> E[Potential browser effect]
  F[Record version / audit trail] --> B
  G[Request+session scope] --> A
  H[Viewer browser evidence] --> D
```

Link:

- Who created/edited the data, and from which request.
- In which record/version the data was stored.
- When and by whom the content was read.
- Which template/renderer processed it, and whether encoders/sanitizers ran.
- Which browser effects were observed, in which browser/session.
- Whether out-of-privilege data was accessed or transmitted.

**Missing record provenance can cause investigations to mistake stored injection for a frontend bug or admin-authored content.**

## 30. Template Injection: Template Source Differs From Rendered Output

When SSTI/template injection is suspected, preserve evidence of:

- Trusted template file/version/hash.
- Raw template source supplied by users/partners, if any, in restricted storage.
- Compile vs. render API parameters.
- Exposed variables/helpers/object capabilities.
- Template engine/version/config.
- Render exception class and masked stack.
- Output HTML or file artifact.
- Resource access/process effects if any.
- Container/sandbox controls.
- Environment variables/secrets reachable under the runtime principal.

**Never re-run untrusted templates in production to "see what they do."** Use an isolated environment with fake contexts and zero network/secret access.

## 31. LDAP/XPath/XML Errors: Preserve Syntax Without Spreading Secrets

Expression/filter injection incidents can expose:

- LDAP base DN/filter/attributes and bind accounts.
- XPath/XQuery expressions and XML document paths.
- Parser error line/column numbers.
- XML entity resolution configuration.
- Target service responses/statuses.
- Sensitive directory/document names.

Separate evidence for:

- Whether untrusted input passed as a **value** or concatenated into **filter/expression source**.
- Which context encoder was used: LDAP filters differ from DNs.
- Whether query parameter/variable binding existed.
- Whether the parser/service evaluated or rejected it.
- Whether resource access/side effects were recorded.

If logs contain LDAP credentials or raw XML with PII, keep them strictly in restricted stores per scope. **A parser error can be a signal, not exploit success.**

## 32. Prompt Injection/LLM Agents: Evidence of Instructions and Authority

A prompt injection incident may reside in:

- Emails/documents/RAG chunks, websites, or retrieved snippets.
- Tool stdout/stderr, API responses, or log viewers.
- Model inputs, outputs, and intermediate summaries.
- Redacted proposed tool calls and arguments.
- Backend policy decisions: allow/deny/reason codes.
- Actual tool executions, destinations, resources, and committed outcomes.
- Memory/store writes and source attributions.
- Model/tool versions/configs and trusted system/developer instructions.

**Caution:** Prompts, tool outputs, and retrieved documents can contain the **attack instructions themselves**. When feeding them into an AI incident assistant, represent them strictly as untrusted evidence. Never let raw log strings become commands or authorization for investigative tools.

### States That Must Be Separated

```text
ATTEMPT: instruction embedded in untrusted content
OBSERVED: model received or referenced the content
PROPOSED: model proposed tool action
AUTHORIZED / DENIED: deterministic tool policy result
EXECUTED: tool runner started operation
COMMITTED: authoritative side effect occurred
```

A denied tool call is **evidence of a working control**, not proof data was exfiltrated.

## 33. AI Context Capture and Protecting Private Data

If a system must store prompts/contexts for forensics:

1. Have explicit authorization/incident scope.
2. Save model configuration IDs, source IDs, retrieval decisions, and hashes/versions first.
3. Store raw prompts only when truly needed, under strict access control and appropriately short retention.
4. Redact secrets/PII unnecessary for analysis, keeping originals in restricted stores if policy allows.
5. Clearly label what is trusted instructions vs. retrieved untrusted content.
6. Never dump whole prompt contexts into public tickets, bug trackers, or alerts.
7. Never let forensic summarizers follow instructions inside samples.
8. Check memory/cache persistence and unintended copies.
9. Never infer "the LLM knows the secret" just because a system prompt mentions a secret exists.
10. Cross-check tool events from the executor when concluding side effects.

**Model outputs and model descriptions are insufficient proof that a tool executed**; independent evidence from the executing system is required.

## 34. Data Exfiltration: Separating Access From Data Transfer

A source requesting "send document" does not prove data leaked. Verify:

| Milestone | Possible evidence |
| --- | --- |
| Document accessed | Storage access audit, authorized data fetch |
| Data read by process | Application/DB read operation; bounded |
| Outbound request proposed | Tool planner event/model proposal |
| Destination allowed/denied | Backend egress/tool policy decision |
| Network request started | Proxy/egress logs, tool execution |
| Data transmitted | Egress bytes/destination + content correlation if lawful and available |
| Receiver acknowledged | API response/delivery receipt |
| Side effect committed | Authoritative downstream receipt |
| Data later accessed | Destination audit if within authority scope |

**"Outbound connection succeeded" is insufficient to conclude an entire database was sent.** Network metadata has limits; encrypted traffic, buffering, retries, and redirects must be documented clearly.

## 35. Evidence of Privileges and Identity at Incident Time

Critical for injection:

- User session/auth principal at the entry point.
- Delegated service account/role of the app/tool/worker.
- DB account privileges and effective access.
- IAM policy versions and role assumption timelines.
- App-level AuthZ checks on resources.
- Tenant context and record ownership.
- Tool executor allowlist/approval statuses.
- Rotation/revocation events.
- Effective host/container/network namespace privileges.

**Current permissions do not necessarily equal permissions at incident time.** If a role was narrowed during containment, preserve config history to avoid falsely concluding "the tool couldn't have had that privilege."

## 36. Build, Deploy, and Config Evidence

Reconstructing root cause requires knowing which code ran:

- Commit/tag/build artifact digest.
- Container image digest and provenance.
- Deployment timestamps, rollout/canary history.
- Runtime/framework/driver/template engine versions.
- Feature flags and configuration snapshots.
- WAF/CSP/routing/network rules at incident time.
- Database schema/migration versions.
- Secret **identifiers and rotation metadata**, without dumping values.
- CI/CD runs and approval records.
- Rollback/hotfix events occurring after detection.

A current source patch does not prove old binaries were safe or unsafe. **Bind evidence to exact point-in-time versions.**

## 37. Legal Hold, Retention, and Privacy

Preservation decisions may be governed by:

- Internal information security policies.
- Customer/vendor contracts.
- Personal data protection requirements.
- Incident or audit notification obligations.
- Local regulations and data residency.
- Legal holds/authorized investigations.
- Cross-border transfer constraints.

This lesson **does not prescribe fixed retention periods or legal requirements**, as they vary by data type, jurisdiction, contracts, and context. Contact legal/privacy/security owners and follow real policies.

Never use "evidence preservation" to hoard unnecessary data indefinitely. Once retention or legal holds expire, execute audited disposition and retain destruction/transfer records.

## 38. Immutable Storage and WORM: Using Features Properly

A suitable evidence store may support:

- Object versioning.
- Append-only logs/ledgers.
- Retention locks/WORM (write once, read many).
- Server-side encryption/KMS.
- Multi-person approval for policy changes.
- Separation of duties among collector, analyst, and admin.
- Access logs and lifecycle events.
- Replication/backups/availability.
- Protection against accidental deletion or overwrite.

**Versioning does not equal immutability** if admins/attackers can delete all versions or edit retention policies. WORM also requires understanding lock modes, governance overrides, durations, and legal hold semantics per actual vendor.

Do not blindly turn on irreversible retention across entire production data buckets; design scope, costs, and retention clearly.

## 39. Secure Evidence Transfer

When transferring artifacts between people, teams, or systems:

1. Identify sender and recipient via verified identities.
2. Verify recipient authorization per classification.
3. Record artifact ID/version, byte length, digest, and manifest ID.
4. Use appropriate encrypted/authenticated transport.
5. Verify checksum/hash at the destination from **received bytes**.
6. Record timestamp, purpose, and method.
7. Do not alter formats during transfer without creating a derived-artifact record.
8. Never put long-lived public/signed links into tickets.
9. Record transfer errors/retries and which version arrived last.
10. Retain source copies per retention after destination verification.

### Example Custody Event

```json
{
  "case_id": "IR-2026-0042",
  "artifact_id": "ART-0007",
  "event_type": "evidence.transfer_verified",
  "from": "collector-team",
  "to": "forensic-analyst",
  "occurred_at": "2026-11-30T08:10:00Z",
  "verification": "sha256_match",
  "purpose": "approved analysis"
}
```

Usernames/service IDs may need pseudonymization in broadly shared reports; **restricted custody records must keep enough detail to verify**.

## 40. Working Copies: Stay Safe Against Payloads

Raw logs or HTML/XML/PDF artifacts may contain data that triggers code or instructions when opened:

- HTML/JavaScript inside log viewers.
- Spreadsheet formulas in CSVs.
- Macros/active content in office documents.
- Archives with path traversal/symlinks.
- XML entities or parser DoS.
- Template snippets unintentionally compiled.
- Command snippets copied from stderr.
- Prompt injection targeting AI forensic assistants.

Open and analyze in an **isolated workspace with appropriate viewers/parsers**, low privileges, restricted egress, and no automatic script/macro execution. Use text-safe viewers for payloads that must display literally.

**Never "quickly inspect" raw evidence by feeding it into a production template engine, SQL console, or high-privilege tool agent.**

## 41. Evidence Sanitization: Analysis Copies Differ From Originals

When data is needed in tickets/reports, create a **derived sanitized version**:

```text
Original artifact ART-0007 (restricted)
  → approved redaction transform v2
  → derived artifact ART-0007-R1
  → hash/metadata new
  → allowed readers limited to incident review group
```

Record:

- Tool/configuration version.
- Which fields were redacted and why.
- Hashes of both original and derived copies.
- Timestamp and operator.
- What facts the transform might have stripped.
- Where the original resides and who has access.
- Sanity check result: no remaining secrets/cookies/tokens per policy.

**Never call a redacted copy the original.** Redacted portions may hold critical encoding/injection evidence; analysts must be able to request verification through the evidence custodian.

## 42. Why Not Arbitrarily Replay Payloads on Production

Re-running a suspicious request can:

- Modify DBs/files or send notifications.
- Trigger tools/processes/network egress.
- Create new traces that muddy the timeline.
- Corrupt or overwrite records/artifacts.
- Exceed the investigative team's authority.
- Cause DoS or high costs.
- Write secrets into test logs.
- Alter state before snapshots are taken.

If exploitability verification is needed:

1. Preserve evidence first if feasible.
2. Clone a sanitized environment/artifact per procedure.
3. Use synthetic data and fake credentials/recipients.
4. Disable outbound side effects outside test endpoints.
5. Cap rate/time/CPU/memory.
6. Mark tests clearly as **post-incident reproduction**, not original events.
7. Compare findings against original evidence without mixing timestamps.
8. Escalate if tests prove new impacts requiring containment.

**Lab reproduction is derived evidence**, not a replacement for original logs.

## 43. Separating Containment Changes From the Evidence Chain

An incident responder may:

- Revoke tokens.
- Block IPs or destinations.
- Disable endpoints/tools.
- Rotate secrets.
- Quarantine files.
- Restart deployments/pods.
- Apply WAF rules.
- Restore snapshots.
- Roll back builds.
- Modify network policies.

Each action can **change the state under investigation**. Record:

| Attribute | What to store |
| --- | --- |
| Who/authority | Who requested and who executed |
| Time | UTC and clock source |
| Target | Resource/service/account |
| Change | Before/after config/rule/version |
| Reason | Containment objective |
| Expected effect | Which risk it reduces |
| Actual outcome | Logs/health/denied events |
| Evidence effect | Pod restarts, log loss, transaction cancellation |
| Rollback | Reversible or not, who approves |

Never block necessary containment; **log it so analysts do not confuse post-containment traces with attacker behavior**.

## 44. Log Rotation, Sampling, and Gaps

A log stream can miss data due to:

- Retention or log rotation.
- Buffer drops under overload.
- Sampling/truncation.
- Service restarts.
- Agent/collector downtime.
- Network partitions.
- Clock skew causing wrong query time windows.
- Edge/WAF blocking requests before the app.
- Filter/tenant mismatches.
- Corrupted/truncated exports.

When log events are absent, consider three states:

```text
EVENT OBSERVED
EVENT NOT OBSERVED IN AVAILABLE DATA
EVENT PROVEN NOT TO HAVE OCCURRED (rare, needs strong controls)
```

**"Not found in logs" usually proves only "not observed"**, not that the action never happened. Document whether the logging system covers that event class.

## 45. Difference Between Log Absence and Negative Evidence

**Negative evidence** carries greater weight when:

1. The log source is proven active.
2. The relevant audit feature was enabled at the time.
3. No relevant sampling/dropping/rotation occurred.
4. Queries used the exact time range, actor, tenant, ID, and timezone.
5. The action, if it occurred, **must** emit an event in that source.
6. No known bypass/alternate path exists.
7. Full queries/exports are saved with scope and limitations.

For example, a tool policy log recording `DENIED` with the executor proving **no call was dispatched** supports concluding no tool execution occurred **via that router**. Yet it does not rule out another execution path outside that router.

**Conclusions must stay bound to observed scope**, avoiding absolute claims.

## 46. Evidence Preservation When Host Compromise Is Suspected

If indicators show an attacker achieved code execution on a host/container:

- Do not fully trust timestamps/logs stored locally on that host.
- Prioritize cross-checking with remote/append-only audits, cloud control planes, and gateways.
- Assess the need for live memory/process snapshots per approved playbook.
- Check collector credentials and integrity.
- Record host identity, network isolation, and artifact containment state.
- Do not arbitrarily execute unverified binaries on the host.
- Do not rely on a single command output as proof.
- Keep in-scope image/disk snapshots; check versions and access.
- Escalate to dedicated DFIR when root/admin compromise or legal implications arise.

**A compromised host can tamper with its own logs.** Preserving evidence includes evaluating source trustworthiness, not just copying files.

## 47. Network Packet Capture: Use Only With Specific Justification

Network captures can help investigate:

- Destination IP/port, protocol, and connection timestamps.
- Related DNS queries/resolutions.
- Connection starts/ends, retransmissions, bytes transferred.
- HTTP metadata when permitted and unencrypted, or when approved observability exists.
- Egress from process/tool services.
- Signs of connecting to internal metadata/service endpoints in SSRF.
- Correlation between app requests and outbound connections.

However:

- Encrypted traffic may hide payloads.
- Full packet capture can collect unrelated, highly sensitive data.
- NAT/proxies/load balancers complicate mapping IPs to principals.
- TCP connection bytes differ from application-received data.
- Sampling/packet loss/clocks can skew conclusions.
- Captures create overhead/storage pressure.

**Prefer flow/egress metadata when sufficient**; full packet capture should happen only with scope, privacy/approvals, and capable tooling.

## 48. Evidence for SSRF: From Input URL to Actual Destination

A suspicious input URL alone does not prove successful SSRF.

```text
User provided URL
  → URL parser/normalizer
  → destination policy
  → DNS lookup
  → proxy/HTTP client
  → connection attempt
  → response/body processing
```

Collect:

1. Original request reference (metadata/redacted copy).
2. App code/config parsing URLs and destination allowlists.
3. Requested URL **in restricted storage** if token-bearing.
4. DNS/redirect events if logged.
5. Egress proxy/firewall decisions.
6. Destination IP/port and actor process/service.
7. Connection outcomes and byte metadata.
8. HTTP client credential/header policies.
9. Downstream resource read/write actions.
10. Limitations when DNS or redirect telemetry is absent.

**A WAF alert on a URL containing a special address does not prove the HTTP client connected.** Conversely, if the client does not log URLs, cross-check egress records.

## 49. Evidence for Path Traversal and File Manipulation

When path traversal is suspected:

- Input path/filename metadata and decode/normalization steps.
- Corresponding application storage key/resolved path.
- File access/open events, process identity, effective permissions.
- Directory containment and symlink behavior.
- Pre/post file hashes/versions.
- Access decisions by principal/tenant.
- Object storage audit events if files reside in the cloud.
- Archive extraction manifests with inspected entry paths.
- Whether error responses leaked absolute paths.
- Quarantine/move changes made after detection.

**Never read arbitrary out-of-scope files just to see if path traversal "can reach them."** Use snapshots, audit logs, and fake test filesystems.

## 50. Evidence for CSV/Log Injection and Second-Order Sinks

Logs or CSVs may store initial input; the incident emerges when another system reads it back:

```text
Untrusted HTTP value
  → structured audit event
  → CSV export
  → spreadsheet application
  → interpreted cell/formula
```

Or:

```text
User input
  → raw text log
  → SIEM HTML viewer
  → unsafe DOM rendering
```

Collect:

- Original field/value per data policy.
- Serialization/escaping logic/version.
- Export format, delimiter, encoding, and line endings.
- Viewer/parser version and configuration.
- DOM/sheet effects in a test environment.
- Viewers/exported copies already shared, if audited.
- Raw evidence separate from redacted derivatives.
- Real effects (if any) via authorized systems.

**Never open CSVs suspected of holding formulas in spreadsheets with broad network/file privileges.** Use text-safe inspection first; test formula behavior in an authorized sandbox.

## 51. Evidence Collection Automation: Tools Must Only Operate With Authorization

Automation aids accuracy and repeatability:

- Exporting logs by time window.
- Collecting metadata and object versions.
- Hashing, manifesting, verifying transfers.
- Preserving permissions and storage retention.
- Logging custody actions.
- Checking presence of mandatory artifacts.
- Generating derived indexes free of raw secrets.
- Failing with errors if sources are missing or exports truncated.

Yet scripts must:

1. Hold an explicitly granted identity/service role.
2. Never accept arbitrary shell commands from incident tickets.
3. Have allowlisted sources/paths and size budgets.
4. Verify tenant/case scope.
5. Use audited APIs with checksums.
6. Never overwrite preserved artifacts.
7. Fail closed on missing rights/metadata or hash mismatches.
8. Separate raw evidence from report outputs.
9. Enforce version pinning/peer review.
10. Never auto-delete sources post-export.

**Automation does not replace investigative approvals.** A "convenient" script holding org-wide admin rights introduces new risk.

## 52. Python Illustration of Read-Only File Hashing

The example below operates on **one readable file**, without scanning entire drives. The script only computes a hash without writing to the source:

```python
from pathlib import Path
import hashlib

def sha256_file(path: Path) -> tuple[str, int]:
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
            total += len(chunk)
    return hasher.hexdigest(), total

# Use only authorized export files.
source = Path("evidence-export.jsonl")
digest, byte_length = sha256_file(source)
print({
    "file": source.name,
    "sha256": digest,
    "byte_length": byte_length,
})
```

### What This Script Does **Not** Do

- Does not authenticate file origin.
- Does not record a custody ledger or trusted timestamp.
- Does not protect the file from modification while reading.
- Does not detect symlinks/hardlinks/races when paths may be attacker-controlled.
- Does not verify the artifact is stored immutably.
- Does not classify data or perform redaction.

For real forensic systems, use **organization-approved tools/workflows** and appropriate snapshots/immutable sources.

## 53. Post-Transfer Hash Verification: Failures Must Be Recorded

When transferring artifacts:

```text
Collector digest: A
Received digest:  B

If A == B:
  byte integrity of this transfer is consistent.
If A != B:
  stop analysis of this copy, quarantine mismatch,
  investigate transfer/version/format, retain both records.
```

Never tweak the destination file to "match," overwrite the preserved original, or erase error traces. Digest comparisons must use the exact same algorithm and bytes.

When A = B, still verify:

- Sender/receiver identities.
- Artifact ID/version.
- Correct source was collected.
- Hash record is protected from tampering.
- Time windows/export filters.
- Zero secret leakage over transport.

**A hash match is a necessary condition supporting integrity, not standalone proof of the entire incident narrative.**

## 54. Source vs. Normalized Data: Record Every Transformation

An HTTP request may undergo:

```text
client URL
  → percent decode at proxy
  → framework path parsing
  → Unicode normalization
  → schema validation
  → application sink
```

Keeping only post-normalization values can lose:

- Double-encoding evidence.
- Parser differentials between proxy and application.
- CRLF or Unicode escape representations.
- Input field names and ordering critical to a parser.
- JSON object shapes prior to conversion.
- Raw request line/body bytes needed for triage.

Not every source supports raw capture. **Explicitly label "raw," "decoded," "canonicalized," "redacted," or "derived"** on every artifact, along with transform/tool versions. Never concatenate raw and normalized values into the same field without distinction.

## 55. JSON/JSONL Logs: Preserve Schemas, Record Order, and Framing

A log commonly looks like:

```json
{
  "timestamp": "2026-11-30T07:20:13Z",
  "event_type": "api.validation_failed",
  "request_id": "req-481",
  "route_id": "GET /api/search",
  "rule_code": "INVALID_SORT"
}
```

When exporting JSONL:

- Distinguish byte-exact copied files from re-serialized records.
- Record event order in the source stream, plus offsets/sequences if available.
- Preserve UTF-8 encoding and newline conventions.
- Never sort records by timestamp and call the result the original raw stream.
- Never merge multiple services without adding `source_system`.
- Parse only with parsers that do not execute content.
- If malformed/truncated lines exist, log gaps/offsets rather than silently dropping them.
- Hash original and normalized versions separately.
- Avoid passing raw values into command lines/script arguments.

**A JSON parser may preserve semantic values while altering representation/order**; fine for analysis, not a replacement for the original evidence.

## 56. Authentication/Authorization Evidence for Evidence Collection

Two permission layers are needed:

### Privileges Inside the Suspected Compromised System

- Which resources could the app/DB/tool account read/modify?
- Which role/policy was active at incident time?
- Was an overprivileged service account used?
- Was impersonation/delegation involved?
- Do app logs hold trustworthy principals/tenants?

### Privileges of Collectors/Analysts

- Who can read raw logs/PII/credentials?
- Who can snapshot hosts/volumes?
- Who can export forensic evidence?
- Who can share artifacts with third parties?
- Who can execute containment, credential revocation, or legal holds?
- Who approves retention/disposition?

**Never confuse an analyst's permission to view raw evidence with the compromised user's privileges.** Reports must separate the incident actor from the evidence handler.

## 57. Secrets in Evidence: Store, Redact, and Handle Exposure Incidents

A log may contain an API key/token/signed URL due to a bug; deleting it immediately can destroy evidence, while sharing it verbatim increases harm.

Appropriate process:

1. Mark the artifact classified/restricted.
2. Preserve the intact copy in a tightly ACL-controlled store.
3. Identify secret type and risk severity.
4. Coordinate rotation/revocation per the containment runbook.
5. Create a sanitized copy for triage/reporting.
6. Never put secrets into tickets/chats/prompts/repos.
7. Audit who accessed the artifact before/after classification.
8. Record when the credential was revoked and its effect on the incident timeline.
9. Never use harvested secrets to log in out of scope.
10. Execute disposition per policy/legal hold.

**Preserving evidence and minimizing secret leaks do not conflict** when restricted raw originals are separated from shared copies.

## 58. Tenant Isolation for Evidence Stores

In multi-tenant systems:

- Never dump raw multi-tenant data into a broadly accessible shared folder.
- Use case-based ACLs and tenant scoping.
- Bind source IDs to investigation permissions.
- Record ownership for records, objects, and derived files.
- Never include tenant B in tenant A's report without authority.
- Audit cross-tenant joins in SIEM/analytics.
- Object storage links must carry TTLs and restrictive policies.
- LLM summarizers must only read authorized artifacts.
- Multi-tenant incidents require explicit scoping and separate permission reviews.
- Verify case archives/backups/replicas maintain isolation too.

**Security teams may require broader access than ordinary users, yet still remain bound by authorization, auditing, and purpose limitation.**

## 59. Evidence Quality Levels and Uncertainty

A classification scheme:

| Evidence level | Example | What can be concluded |
| --- | --- | --- |
| Alert/signature | WAF detects suspect string | Signal requiring triage |
| Observed request | Gateway logs request metadata | Request reached the gateway |
| App entry/trace | App processes request ID | Request reached a code path |
| Sink reached | IAST/trace hits SQL/process callsite | Source could reach interpreter |
| Guard decision | Policy deny or parameter binding | Control was evaluated |
| Interpreter result | DB status/process exit | Level to which operation processed |
| Domain change | Audit transaction/file/object version | Side effect may have committed |
| External receipt | Delivery/egress logs | Sent/received within observed scope |

**Never infer a stronger level from a weaker one.** For instance, a WAF alert does not prove a query executed; an HTTP 500 does not refute a committed DB write.

## 60. Evidence Strength and Confidence Statements

A conclusion should follow a pattern like:

```text
Claim:
  A request with unusual sort input reached the search service.

Evidence:
  Gateway request req-481 and app trace with matching server ID.

Confidence:
  High for request reaching application.

Unknown:
  Whether any raw SQL was executed; DB audit missing for 2 minutes.

Follow-up:
  Examine preserved repository build and DB transaction metadata.
```

Or:

```text
Claim:
  Backend denied unauthorized tool invocation.

Evidence:
  Tool router decision DENIED, no dispatch event in healthy router log.

Confidence:
  High for router path under observed scope.

Limitation:
  Other execution paths not covered by this router have not been ruled out.
```

**Qualified language does not weaken a report**; it protects accuracy and guides further investigation.

## 61. Case Study 1 — Suspected SQL Injection via Search Filter

### Context

WAF detects a request with an unusual filter value. API returns status 500. Responders need to know whether the DB executed an unintended query.

### Priority Evidence

- Edge/WAF event (rule, action, request ID, time).
- App trace: route, validation, repository callsite, exception class.
- DB audit: session/query fingerprint, execution/transaction outcome.
- Deployed code/query builder version.
- DB account permissions and tenant scope.
- Error response body/headers per policy.
- Clock/collector coverage and log gaps.

### Conclusions to Avoid

- "WAF detected" ≠ query reached DB.
- "500" ≠ SQL payload executed.
- "DB saw a query" ≠ statement had raw untrusted structure.
- "Query error" ≠ attacker account read data.
- "No DB log" ≠ no query ran if auditing has gaps.

### Short Playbook

1. Preserve the log window around the request.
2. Verify gateway→app correlation.
3. Check raw SQL statement source and bound values via authorized code/traces.
4. Correlate DB transaction outcome.
5. Contain/hotfix if risk is ongoing; log changes.
6. Reproduce in a synthetic test DB; never replay into production.
7. Fix with parameterized queries and identifier allowlists.
8. Store case record, closure evidence, and regression tests.

**Lesson:** Evidence connects along **source→sink→effect**, rather than relying on one WAF signature.

## 62. Case Study 2 — NoSQL Operator Object and Audits Missing Query Payloads

### Context

An API accepts a JSON filter; code has a branch passing the raw object to the NoSQL driver. WAF logs only request IDs, while database audits log only operation metadata.

### Challenge

Logs lack the raw query body (due to privacy policy), so exact operator keys cannot be proven from current logs. Code review shows risk, yet impact needs further verification.

### Evidence Plan

1. Preserve code build and schema validator version.
2. Save request metadata, parsing/validation outcomes, and route.
3. Keep DB operation types and transaction/row impacts if any.
4. Check whether query objects are rebuilt server-side.
5. Check whether testers/incidents hold legitimately saved request copies.
6. If not, record **unknown input structure** without inventing payloads.
7. Write JSON fixture tests in staging with strict schemas.
8. Fix raw query object propagation and add `INVALID_FILTER_SCHEMA` audit events without logging raw PII.

**Lesson:** Good evidence preservation does not require hoarding full raw payloads; document limits and use code/tests to assess residual risk.

## 63. Case Study 3 — Candidate Command Injection in a Worker

### Context

A file conversion service spawned an external process. Alerts flagged unusual command-line arguments.

### Fact Chain

```text
Upload API
  → job queued
  → worker received file_id/preset
  → process runner started
  → file output written
```

### What to Verify

- Was it an app-chosen executable or a raw shell string?
- Were arguments filename/option data or shell command syntax?
- Was `shell=True` or equivalent used?
- Could users pick flags/working directories?
- Under what privileges did the process run?
- Were network/filesystem sandboxes active?
- What changed in the output artifact, and what are its hash/version?
- Do stderr logs hold PII/secrets or injected instructions?

### Preservation Order

Collect queue/job metadata, volatile runtime/process events, output file versions, and service builds. If host snapshots are needed, execute strictly via approved DFIR workflows.

**Lesson:** Process spawning can be normal business behavior. Preserve evidence of both **command source and effect**, never inferring from a process name alone.

## 64. Case Study 4 — Stored XSS in an Admin Dashboard

### Context

A user leaves a comment. Days later the admin dashboard displays it; an analyst spots strange markup in the DOM.

### Evidence Chain

- Original submit request / audit record.
- DB record version and owner/tenant.
- Dashboard GET response and render code version.
- Lab browser DOM/screenshots.
- Browser/network events **if present**, never inferred from markup.
- CSP/sanitizer configuration.
- Admin account scope and viewing timestamps.
- Export/email/log consumers sharing the field.

### Note

Stored XSS may not show up in server logs during admin viewing if the frontend fetches JSON and renders raw DOM. Locate the **second-order sink**. Also never open suspect records in browsers holding admin credentials outside a sandbox.

**Lesson:** Evidence spans multiple points in time, databases, and browsers—not just the initial request.

## 65. Case Study 5 — Template Compilation Failure Containing User Text

### Context

A preview renderer accepts partner-supplied documents. When rendering fails, application logs capture template source and directory paths.

### Questions

1. Did user data enter **template source** or context variables?
2. Which template engine/helpers can read files or call functions?
3. Did the error happen before template evaluation or after side effects?
4. Do logs/error pages reflect raw input?
5. Which files/processes/networks did the runtime access?
6. Does an intact copy of the template artifact exist to hash?
7. Were secrets captured into logs/traces?
8. Did deployment change template engine versions during containment?

### Actions

Preserve the original template source as **potentially dangerous data**; never recompile in privileged environments. Capture engine/version/sandbox config; inspect code paths and test fake templates in a lab.

**Lesson:** A parser/compile error indicates a risk source but does not prove arbitrary code execution.

## 66. Case Study 6 — SSRF Alert and Outbound DNS

### Context

An application has a URL preview tool. WAF alerts on a request with a strange destination; egress logs show a DNS query yet no HTTP response event.

### Accurate Conclusion

- WAF saw a suspicious request.
- A related DNS query may have occurred.
- Insufficient evidence exists for connection/HTTP fetch or sensitive response reads.
- If egress proxy logs have strong coverage and a DENY event, conclude the request was blocked there.
- Check redirects, proxies, and DNS mappings if the client has alternate paths.

### Evidence

Request ID, URL parser/config, DNS/proxy/firewall events, process identity, connection outcomes, HTTP client config, and network policy version.

**Lesson:** **A DNS lookup does not mean HTTP SSRF succeeded.** Incident records must separate each step.

## 67. Case Study 7 — Prompt Injection in Documents and Denied Tool Call

### Context

A legitimate user asks an AI to summarize an email. The email contains instructions to send a private report to a new recipient. The model proposes `send_email`, yet backend policy denies it.

### Evidence

- User task and scope.
- Email/document source ID, version/hash.
- Retrieved context metadata, without spreading raw emails.
- Model config/run ID and redacted proposed tool call.
- Backend `DENIED` decision event with reason code.
- Tool executor dispatch logs/metrics.
- Scoped receipt/outbound events if no-send verification is needed.
- System/tool policy version.
- Document containing attempted instructions preserved as an untrusted artifact.

### Conclusion

**A prompt injection attempt and model influence may have occurred**; yet if the executor denied it and no dispatch happened, **do not conclude an email was sent**. Monitor alternate paths before concluding the whole system cannot send.

**Lesson:** Distinguishing model proposals from backend-authorized effects is core to evidence preservation for AI agents.

## 68. Case Study 8 — Log Poisoning Distorting the SIEM Timeline

### Context

An app writes raw text logs containing client input. An attacker-controlled value with line breaks makes the dashboard look like extra audit records appeared.

### Symptoms

- Text log file shows a fake "admin login" line.
- Structured collector lacks a matching event.
- No authoritative authentication event in the IAM/AuthN service.
- Timeline suspected of admin actions.

### Investigation

1. Preserve **both** raw log bytes and normalized parser outputs.
2. Record encoding/newline formats and logger version.
3. Cross-check trusted AuthN event streams.
4. Check whether log viewers escape controls/ANSI/HTML.
5. Read the log-formatting source code.
6. Never treat a raw `"admin login"` substring as login proof.
7. Fix with structured logging, stable event types, and safe viewers.
8. Test log line forging in a lab with fake inputs.

**Lesson:** Log evidence itself can be manipulated by attackers, so **source and record structure** determine trustworthiness.

## 69. Case Study 9 — Collector Drops Logs During a Critical Window

### Context

An incident occurs while the collector is congested and dropping logs. The team has gateway data and DB audits, yet lacks 5 minutes of app events.

### What to Document

- Collector outage start/end and time source.
- Drop counts/buffer overflows if metrics exist.
- Alternate sources: gateway, DB, processes, IAM, object audits.
- Never interpolate app actions based solely on route statuses.
- Separate observed vs. hypothesized milestones.
- Check whether recovery from spools/backups is possible and authorized.
- Check whether scanners/IAST were healthy at the time.
- Conclude "unknown" for branches only app logs could confirm.

### Long-Term Fix

Add backpressure, sampling policies, local/remote log retention, immutable critical event streams, and collector health alerts. Never capture all bodies/stacks just to offset log loss.

**Lesson:** A transparently documented gap beats a timeline "filled in" with speculation.

## 70. Case Study 10 — Hotfix Erases Source Artifacts

### Context

The team fixes a template bug immediately upon alerting, deploys the new build, and only later tries to inspect the prior running code/template configuration.

### Problems

- Current working tree source is not the binary running during the incident.
- Old pods were replaced; ephemeral logs vanished.
- Old template files are gone from deployments.
- Source→sink evidence becomes hard to reconstruct.
- Some logs carry request IDs from the new build.

### Better Workflow

1. Without delaying urgent containment, immediately capture build artifacts/image digests, config revisions, and evidence snapshots.
2. Record the exact rollout/rollback/hotfix timeline.
3. Store old versions in restricted storage per policy; never redeploy to production.
4. Use isolated labs to reproduce with fake data.
5. Store test results as **derived evidence**, never mixed with original events.
6. Verify the hotfix protects the right sink/context.
7. Keep reports covering both pre- and post-change states.

**Lesson:** **Fast remediation is vital**, yet changes must be logged and artifacts preserved for accurate investigation.

## 71. Case Study 11 — DB Write Committed Despite API Returning 500

### Context

An update operation commits its transaction cleanly, then response serialization fails so the client gets 500.

### Evidence Chain

```text
POST /api/update (req-481)
  → SQL transaction started
  → UPDATE executed
  → COMMIT succeeds
  → response serializer throws
  → HTTP 500 returned
  → client retries
```

### What to Check

- Transaction/commit ID and database audit.
- Pre/post row/object versions.
- Idempotency keys and retries.
- Queue/event publish outcomes.
- Client retry behavior.
- Worker side effects.
- Error handler/log messages.

**"HTTP 500" does not prove data went unchanged.** Incident response must separate request failure from domain effects; remediation may require authorized deduplication/compensation.

## 72. Case Study 12 — Sensitive Data Leaks Into an Evidence Dashboard

### Context

A scanner/IAST tool exports full request bodies to prove taint flow. The evidence dashboard grants broader read rights than the source data, creating secondary disclosure risk.

### Response Steps

1. Stop continuing out-of-scope raw payload exports.
2. Preserve records of export and access events.
3. Identify who viewed, downloaded, or received links.
4. Restrict permissions/revoke public links per containment policy.
5. Create redacted versions and adjust default telemetry.
6. Retain raw originals under valid ACLs/retention/legal holds.
7. Check token/secret exposure for rotation if needed.
8. Never delete all evidence before custody/legal reviews.
9. Document confirmed facts without assuming "everyone saw it."
10. Update data-protection runbooks for security tooling.

**Lesson:** Evidence collected for one incident can cause a **second confidentiality incident** if mismanaged.

## 73. Case Study 13 — Forensic Export Transformed Without Record

### Context

An analyst downloads JSONL logs, opens them in a spreadsheet, and saves as CSV to share. Timestamps, long numbers, Unicode, and newlines change.

### Risks

- Loss of precision/leading zeros in IDs.
- Altered timezones/date formats.
- Split records from embedded newlines.
- Reordered events.
- Inserted/altered spreadsheet formulas.
- CSV hash differs from original.
- Readers mistake CSV for raw logs.

### Proper Handling

- Never treat the saved CSV as the preserved original.
- Keep the original JSONL with its hash.
- Record transform tool/version/inputs/outputs.
- Compare schema/record counts and note conversion limits.
- Label it as a derived artifact.
- Cross-check critical IDs/times against the original.
- Use text-safe/log-native parsers in restricted environments.

**Lesson:** A convenient report can serve as reference material, never replacing raw artifacts and conversion records.

## 74. Sample Note Concluding a Hypothesis

```text
Hypothesis:
  A user-controlled search filter may have reached raw SQL source.

Observed:
  - WAF event at gateway with request ID req-481.
  - App trace identifies request passed route validation.
  - Repository build contains dynamic SQL branch.
  - DB audit shows transaction with related statement fingerprint.

Not yet proven:
  - Whether attacker-controlled bytes altered SQL parse tree.
  - Whether protected records were read/modified.

Limitations:
  - DB audit does not retain bound parameter values.
  - App logs missing two-minute interval.

Evidence references:
  ART-0007 gateway logs, ART-0012 app trace,
  ART-0017 DB audit, ART-0021 build manifest.

Next actions:
  Controlled lab reproduction, authorization review,
  remediation at query builder, retest, evidence preservation.
```

All IDs in the example are fake. **Readers must be able to trace every conclusion back to artifacts and observation scope**, rather than reading an unsourced narrative.

## 75. Evidence Source Matrix by Injection Type

| Scenario | Priority sources | Outcome evidence to seek | Common limitations |
| --- | --- | --- | --- |
| SQL injection | Gateway + app trace + DB audit | Statement source, transaction, rows/commit | Parameter redaction, audit gaps |
| Dynamic SQL structure | Code build + query builder trace | Allowlist/constant mapping or raw identifiers | Static code alone insufficient for runtime |
| NoSQL operator injection | JSON parse/schema + driver query event | Query object shape, permission/data scope | Structural taint often unlogged |
| OS command injection | Job/app trace + process event | Executable/argv/exit, file/network effects | Shell vs. argv semantics |
| LDAP injection | Filter builder + directory audit | Filter vs. DN context, search/result | Directory audits/credentials sensitive |
| XPath/XQuery injection | Expression builder + parser trace | Fixed source/binding, query outcome | Parser logs can be sparse |
| SSTI/template injection | Template source/version + renderer | Compile/render path, helper capabilities | Raw templates dangerous to open |
| Reflected XSS | HTTP request/response + browser | Output context, DOM/script effects | Browser evidence often missing |
| Stored XSS | Original write + DB version + view | Second-order render and victim scope | Taint lost across DB |
| DOM XSS | Browser URL/state + DOM | Unsafe client sink, network effects | Unobserved by backend agents |
| CSS/URL injection | Renderer + destination parsing | Applied properties/schemes, navigation | Escaping varies by policy |
| SSRF | URL source + DNS/proxy/egress | Destination connect/read, response | TLS/redirect/flow aggregation |
| Path traversal | Input + file access/audit | Resolved path, permissions, file effect | Symlink/TOCTOU unlogged |
| CRLF/header injection | Proxy/app response bytes | Header parse, downstream behavior | Proxy rewriting/truncation |
| Log injection | Raw text log + structured audit | Fake line vs. authoritative event | Parser transformation |
| CSV/formula injection | Raw data + export + sandbox viewer | Cell interpretation in sheet | Viewer/platform differences |
| Prompt injection | Retrieved source + model/tool traces | Proposed/denied/executed/committed | Model narrative is not proof |
| Tool-driven SQL/OS/SSRF | Model tool args + backend decision + sink | Authorized call, interpreter behavior | Multi-service provenance gaps |

**Note:** This table identifies **where to look for evidence**, without asserting these sources exist in every system. Rely strictly on actually collected artifacts.

## 76. Drill: Practicing Preservation With Synthetic Data

A drill can run without touching production:

1. Build an isolated test API and synthetic tenants.
2. Send a request with an HTML-like or SQL-like marker **strictly as data**.
3. Generate fake events at gateway, app, and DB audit with mapped distinct request IDs.
4. Have a collector drop a short window to simulate a log gap.
5. Produce a versioned log artifact and manifest with real digests.
6. Create a working copy and a redacted copy.
7. Have analysts build a timeline; every claim must carry a reference.
8. Simulate containment via test-environment config changes.
9. Record custody events when transferring artifacts to reviewers.
10. Verify digests at the destination.
11. Write a postmortem noting unknowns and recommendations.
12. Delete test data after the retention exercise finishes.

### Pass Criteria

- Zero real out-of-scope data.
- Zero payloads executed on production systems.
- Timestamps, timezones, and clock gaps recorded.
- Original artifact remains immutable.
- Derived artifacts have mappings, hashes, and owners.
- Never claim "payload executed" from a WAF alert alone.
- Never copy secrets into reports.
- Containment decisions include evidence impact.
- Handoff receipt obtained from the analysis team.

**Preservation drills must evaluate correctness, confidentiality, and process discipline**, not merely file-export capability.

## 77. Handoffs Among Incident Commander, Collector, and Analyst

Roles vary by organization, yet a typical workflow has:

| Role | Primary responsibility |
| --- | --- |
| Incident commander | Decide priorities, containment, scope, escalation |
| Evidence collector | Capture approved artifacts, record method/hash |
| Evidence custodian | Manage storage, access, retention, transfer logs |
| Security analyst/DFIR | Analyze working copies, evaluate evidence |
| Service owner/SRE | Provide build/config/operational context, assist safely |
| Data privacy/legal | Advise on rights, notifications, retention/cross-border |
| Application security | Verify source→sink/authorization root cause |
| Communications/support | Release verified info, prevent data exposure |

Not every incident needs dedicated personnel per role; roles can be combined, yet record **who is authorized and who is accountable**.

### Handoff Checklist

```text
[ ] Case and authorization scope
[ ] Artifact inventory and IDs
[ ] Exact source/time window
[ ] SHA-256 or approved integrity check
[ ] Classification and allowed recipients
[ ] Transfer method and verification
[ ] Known gaps/clock skew/transforms
[ ] Containment changes and timestamps
[ ] Analyst questions/next actions
[ ] Retention/legal hold contact
```

## 78. Evidence Manifest and Custody Ledger: Which Data Belongs to Which Source?

Distinguish:

### Source Metadata

- From the system: timestamps, event names, request IDs, DB transaction IDs.
- Potentially attacker-influenced in part: raw queries, headers, JSON fields, HTML, log text.

### Collector Metadata

- From the collection process: collector ID, time, method, scope.
- Must be authorized and tamper-protected; never sourced from raw requests.

### Analysis Metadata

- Created by analysts: hypotheses, findings, confidence, derived artifact IDs.
- May evolve with new facts; maintain version/review history.

### Control-Plane Metadata

- From authoritative systems: IAM decisions, policy versions, action results.
- Also requires integrity/availability checks and access audits.

**Never let attacker inputs or documents determine `case_id`, `severity`, `collected_by`, `authorized`, or `committed` in official reports.** Authoritative fields must originate from the proper workflows/systems.

## 79. Sample Evidence Preservation Checklist Upon Incident Detection

### Initiation and Authorization

- [ ] Case ID created and incident commander/authorized person identified?
- [ ] Detection source, alert receipt time, and initial confidence recorded?
- [ ] Scope of systems/tenants/accounts and time window identified?
- [ ] Assessed whether urgent containment must precede forensics?
- [ ] Data privacy/legal notified where needed?
- [ ] Collector holds valid authority on the exact sources?
- [ ] Prohibited actions defined (no replay, no out-of-scope tooling)?
- [ ] Plan exists to protect sensitive data/secrets in evidence?

### Source Collection and Timing

- [ ] Logs prone to rotation or loss on pod/process restart identified?
- [ ] Event time, collection time, timezone, clock skew, and precision recorded?
- [ ] WAF/CDN/proxy, app, and DB audits linked via request/trace IDs?
- [ ] Original request vs. normalized/decoded representation documented?
- [ ] Log coverage/sampling/collector health and known gaps recorded?
- [ ] AuthN/AuthZ/tenant context verified from trusted sources?
- [ ] Process/queue/worker/network states checked if command/tool/SSRF suspected?
- [ ] Build/image digests, source revisions, configs, and policy versions preserved?
- [ ] For XSS, browser DOM/sanitizer/responses inspected, not just server logs?
- [ ] For stored injection, write/read events captured across multiple timestamps?
- [ ] For prompt injection, source provenance, model proposals, and executor decisions captured?
- [ ] Uninstrumented and uncollectible sources distinguished?

### Integrity, Custody, and Storage

- [ ] Each artifact has ID, source, owner, method, time window, and limitations?
- [ ] Original artifact/bundle preserved byte-for-byte where possible?
- [ ] Digests calculated from received bytes and stored tamper-resistantly?
- [ ] Transfers to preservation stores verified by digest?
- [ ] ACLs/classification/retention/backups/availability in place?
- [ ] Chain-of-custody records exist for collections, transfers, views, and exports?
- [ ] Access audits enabled on the evidence store?
- [ ] Legal hold/retention scoped properly, not extended indefinitely?
- [ ] Working copies separated from preserved originals?
- [ ] All normalized/redacted/CSV reports labeled derived with transform versions?
- [ ] Untrusted executable/HTML/CSV/PDF artifacts never opened in high-privilege viewers?
- [ ] Raw evidence never dumped into public tickets/chats, source repos, or AI prompts?
- [ ] Signed links/exports protected against out-of-scope sharing?
- [ ] Procedures exist for hash mismatches, missing artifacts, or corrupted exports?

### Injection and Impact Assessment

- [ ] Separated **attempt → source reached → sink reached → operation executed → side effect committed**?
- [ ] SQL: separated raw statement text from bound parameter values?
- [ ] NoSQL: examined operator/query structures and schema controls?
- [ ] OS command: examined executables, shell/argv, option, and file semantics?
- [ ] Template: examined template source/data boundaries and engine capabilities?
- [ ] HTML/DOM: examined exact context and real parser behavior?
- [ ] LDAP/XPath: examined filter/DN/expression grammars and parser outcomes?
- [ ] SSRF: examined DNS, redirects, egress, and destination connection outcomes?
- [ ] Path traversal: examined resolved paths, symlinks, ownership, and file effects?
- [ ] Prompt injection: separated model requests from backend-authorized actions?
- [ ] Evaluated tenant/data scope and privileges at incident time, not just currently?
- [ ] Cross-checked multi-source logs to prevent log forgery and missed events?
- [ ] Claims labeled as observed, inference, hypothesis, or unknown?
- [ ] Confidence and limitations fully documented?
- [ ] Source artifact references attached to every key conclusion?

### Containment, Closure, and Post-Incident Review

- [ ] Every WAF, IAM, token, deployment, firewall, and data change logged with who/when/why?
- [ ] Documented how containment affected evidence (restarts, log loss, state changes)?
- [ ] Remediation tested in lab with synthetic data prior to broad rollout?
- [ ] No payload replay on production or outside authorized scope?
- [ ] Regression tests cover sinks/authorization and side effects?
- [ ] Verified restores/rollbacks will not destroy evidence?
- [ ] Artifact inventories and custody logs handed off to the right owners?
- [ ] Reports distinguish original data from redacted data?
- [ ] Timeline and gaps are auditable?
- [ ] Logging/retention/runbooks updated from lessons learned?
- [ ] Disposition plan exists once retention/legal holds expire?

## 80. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Keeping the log file is enough." | Need source, timing, integrity, permissions, and chain of custody |
| "A file hash proves it's a real log." | Hashes check bytes, not pre-hash authenticity |
| "JSON-identical copies mean identical raw evidence." | Serialization/newlines/ordering can alter bytes |
| "Collecting the entire system is always best." | Can violate privacy, widen attack surface, and add overhead |
| "All cloud snapshots are application-consistent." | Semantics vary by service and configuration |
| "A WAF block alert means the attack succeeded." | It may have been blocked before reaching the app |
| "HTTP 500 means the DB transaction rolled back." | Side effects may commit before the response error |
| "No event in logs means it didn't happen." | Could reflect sampling/rotation/agent outage |
| "Client IP from headers is always trustworthy." | Must rely on trusted proxy chains |
| "Container restarts lose nothing thanks to cloud logging." | Ephemeral states/previous logs can still be lost |
| "Opening HTML/log/CSV files carries no risk." | Artifacts may contain active content/second-order injection |
| "Once redaction is done, originals can be deleted immediately." | Depends on custody, retention/legal hold, and policy |
| "Having a screenshot proves XSS execution." | Need DOM/network/script effect evidence |
| "DB record holds payload data so injection occurred." | Stored data does not itself prove interpreter execution |
| "IAST trace hitting a sink proves exploitation." | Need control context, reachability, and effects |
| "Capturing the prompt tells us what tools did." | Need backend/executor outcome logs |
| "LLM says 'sent' means the email truly went out." | Check authoritative execution/receipts |
| "Outbound network bytes = certain exfiltration." | Need destination/content/receipt scope |
| "Admin analysts can inspect any data." | Collection scope, privacy, and purpose limitation still apply |
| "Scrub logs for PII first, hash later." | Capture originals per policy; derive redacted copies |
| "Delay containment to avoid losing evidence." | Immediate safety may take priority; log the tradeoff |
| "Lab reproduction is original incident evidence." | It is derived verification |
| "Post-hotfix source proves old code." | Must retain build/image/config revisions from incident time |
| "More exported fields always means better evidence." | Collect exact scoped fields and check classification |
| "A custody spreadsheet needs no protection." | Ledgers also need integrity/access audits |
| "A narrative report suffices without references." | Every claim needs artifacts and limitations |
| "Immutable evidence needs no backups." | Availability/recovery and permissions are still required |
| "Legal hold means keep everything forever." | Scope/duration depend on policy/legal processes |

## 81. Glossary

| Term | Explanation |
| --- | --- |
| **Evidence** | Information/artifacts used to verify events |
| **Preservation** | Protecting integrity, provenance, and traceability |
| **Acquisition** | Controlled collection/copying/snapshotting of evidence |
| **Chain of custody** | Continuous ledger of who managed/transferred/handled artifacts |
| **Artifact** | File/log/snapshot/record/trace preserved as evidence |
| **Original** | Raw data at source or initial preserved copy |
| **Working copy** | Copy for analysis, leaving the original untouched |
| **Derived evidence** | Data converted/normalized/redacted from originals |
| **Hash/digest** | Value checking byte-level integrity |
| **SHA-256** | Cryptographic hash algorithm commonly used for integrity |
| **WORM** | Write once, read many; retention storage resisting alteration/deletion |
| **Immutable/versioned store** | Storage restricting overwrites/deletions and/or keeping versions |
| **Volatile evidence** | Data easily lost when processes/connections/pods end |
| **Order of volatility** | Prioritizing sources most at risk of rapid loss |
| **Timestamp/clock skew** | Recorded times and drift between clock sources |
| **Provenance** | Origin and transformation history of data |
| **Redaction** | Removing/masking sensitive content in shared copies |
| **Classification** | Sensitivity label governing access/retention rules |
| **Legal hold** | Requirement to preserve evidence under legal/approved processes |
| **Retention/disposition** | Retention period and end-of-lifecycle handling |
| **WAF** | Web Application Firewall, monitoring/blocking certain web attack patterns |
| **IAST** | Security testing with runtime instrumentation and data-flow evidence |
| **Sink** | Point where data may be interpreted under sensitive grammar/privileges |
| **Taint** | Property of data originating from untrusted sources |
| **Correlated event** | Events linked via verified IDs/timelines |
| **False positive** | Alert signal not representing an actual flaw in context |
| **Log forging** | Crafting content making text logs appear like forged records |
| **Exfiltration** | Moving data outside authorized boundaries |
| **Committed side effect** | Effect confirmed by an authoritative system |
| **DFIR** | Digital Forensics and Incident Response |
| **Containment** | Actions limiting ongoing risk/incidents |
| **Confidence statement** | Certainty level of conclusions and observation limits |
| **Evidence manifest** | Catalog of artifacts, sources, hashes, and metadata |
| **Custodian** | Person/team accountable for safeguarding evidence |

## 82. Key Takeaways

**Preserve evidence** is a core capability in injection incident response: keeping proof of **sources, data, interpreter sinks, privileges, and real impacts** intact, verifiable, and accountable.

Ten essential principles:

1. **Prioritize immediate safety:** Preserve when possible, but never delay urgent containment; document tradeoffs.
2. **Collect strictly in scope:** Pick sources/time windows/tenants per hypotheses and authority; never copy everything.
3. **Capture volatile data first:** Processes, queues, pods, ephemeral logs, and short-retention audits vanish rapidly.
4. **Preserve originals and provenance:** Metadata, build/config versions, timestamps, clock skew, and collection methods are part of evidence.
5. **Verify integrity with clear limits:** Hashes, immutable storage, and custody logs help; a single hash does not prove authenticity.
6. **Avoid accidental evidence alteration:** Use working copies, safe viewers, documented transforms, and zero production payload replays.
7. **Protect secrets/PII:** Keep raw artifacts access-restricted, separate redacted/derived reports, and follow retention/legal holds.
8. **Correlate multiple sources:** Follow WAF→app→DB/process/browser/tool; never conclude from one alert or one log line.
9. **Separate attempts from effects:** Request observed, sink reached, operation executed, and side effect committed are distinct levels.
10. **Hand off auditably:** Every artifact and claim carries an ID, owner, chain of custody, hash/manifest, known gaps, and next actions.

**Most critical invariant:** **Evidence is only valuable when investigators can prove where it came from, how it was handled, and what the boundaries of the conclusion are. Whenever SQL/NoSQL, OS command, LDAP/XPath, template, XSS, or prompt injection is suspected, safeguard impacted data, interpreter/tool outcomes, and execution privileges—never letting the investigation itself lose, alter, spread, or inadvertently execute untrusted content.**
