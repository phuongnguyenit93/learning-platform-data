# Protecting Logs From Leakage: Designing Accountability Without Trading Away Privacy and Secrets

A payment system isolates tenant permissions, enforces HTTPS, and encrypts its database. When errors happen, middleware automatically logs full `Authorization` headers, request bodies, response bodies, and SQL parameters into a shared observability platform. A support engineer with broad log-search access can read access tokens, payment details, and other customers' data. **The business processing path may be tightly controlled, yet the logging path duplicates protected data into a far less protected store.**

**Protecting logs from leakage** means designing and operating the **generation, transport, storage, querying, export, retention, and deletion of logs** so sensitive data is neither over-collected nor exposed to unauthorized principals. It is integral to **Accountability**: logs explain who did what, when, and with what outcome, yet **accountability never justifies recording every secret or letting everyone read logs**.

This lesson belongs to the **Accountability** chapter of the **Secure Design Principles** module (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Scope ties directly to module goals: applying **least privilege, secure defaults, defense in depth, fail secure**, defining trust boundaries, shrinking attack surfaces, and evaluating architectural decisions before implementation. It addresses **full-lifecycle** log protection rather than replacing tokens with `***` on one line of code.

**Learning outcomes:** classify logs and sensitive fields; design allowlist-driven structured logging; identify PII, credentials, tokens, secrets, and multi-tenant data; place redaction before data leaves trusted zones; prevent log injection; enforce authorization across reading, querying, and exporting; protect encryption keys, retention, and audit integrity; and build threat models, leakage tests, ADRs, runbooks, and checklists.

## 1. Logs Aid Accountability Yet Form Sensitive Data Stores

Logs support **incident investigation, auditing, abuse detection, operations, and debugging**. They may capture timestamps, operations, outcomes, verified principals, resource types, policy versions, trace/correlation IDs, and reason codes. Because logging platforms centralize data across services and tenants, broad log-read privileges often exceed what regular API users can access.

### Easily Overlooked Examples

| Source | Sensitive Data Accidentally Logged | Consequence |
| --- | --- | --- |
| API gateway | Bearer tokens, cookies, query strings carrying reset tokens | Credential replay, session hijacking |
| Authentication | Passwords, OTPs, recovery codes, session tokens | Account takeover, MFA bypass |
| Payment API | Card numbers, bank accounts, sensitive amounts/IDs | Financial data leak or policy breach |
| Database | SQL bind parameters, raw rows, connection strings with passwords | Exposes PII, secrets, or tenant data |
| Error handler | Raw requests/responses, stack traces containing env vars | Leaks secrets, internal paths, and inputs |
| Worker/queue | Message payloads, DLQs carrying tokens or documents | Data lingers beyond source retention |
| CI/CD | Environment variables, access keys, tool outputs | Cloud/deploy credentials leaked via build logs |
| Frontend/RUM | Full URLs, form fields, user inputs, session replays | PII/secrets shipped to third parties or telemetry viewers |
| Security/audit | Principals, resources, IPs, devices, locations, sensitive habits | User profiling, exposing business/tenant patterns |

**An investigative event rarely needs plaintext payloads.** Knowing who tried opening a Restricted document needs `verifiedActorRef`, `action`, `resourceRef`, `decision`, `policyVersion`, `requestId`, and timestamp—never the full document, session cookie, or token.

### Three Core Questions

1. **What question does this log answer?** If a field serves no concrete purpose, never collect it by default.
2. **Who can view it?** Central logging platforms aggregate data; read access must not equal every developer/operator.
3. **How long does it survive, and in which copies?** Logs pass through stdout, agents, collectors, buffers, queues, search indexes, archives, exports, backups, tickets, and SIEMs.

## 2. Distinguishing Application Logs, Security Audits, Traces, Metrics, and Dumps

Different telemetry forms carry different obligations:

| Type | Purpose | Examples Needing Protection |
| --- | --- | --- |
| **Application log** | Explain app execution and errors | Structured error with sanitized cause |
| **Security audit log** | Evidence of security decisions, access, and changes | Verified actor, action, resource class/ref, decision, policy version |
| **Distributed trace** | Follow request flows across services | Span attributes, baggage, and headers holding tokens/PII |
| **Metric** | Measure counts, latencies, rates | Labels containing user IDs/emails leak data and explode cardinality |
| **Access log** | Record proxy/gateway requests | URL queries, headers, IP/user-agent, tenant |
| **Crash/core dump** | Diagnose process crashes | Can hold entire memory, tokens/private keys, and plaintext |
| **Debug snapshot/session replay** | Reproduce UI/app behavior | Form contents, screens, cookies, or identifiers |
| **Log backups** | Restore evidence or log stores | Copies remain governed by data policies |

A metric `login_failure_count` does not need an `emailAddress` label; investigate specific principals through an authorized audit store. A trace attribute `http.url` containing `?access_token=...` still leaks secrets even if the app logger strips tokens.

**Audit integrity and confidentiality must stay balanced.** Dropping all logs weakens abuse detection and forensics; logging everything "for evidence" destroys privacy and credential security. Proper design logs **sufficient evidence, in the right structure, within scope, readable only by authorized principals**.

## 3. Threat Model of Log Leakage

Actors and failure modes to separate:

| Actor or Failure | Capabilities | Leakage Scenario |
| --- | --- | --- |
| **Internet user** | Controls URLs, forms, certain headers/payloads | Injects own secrets into logs, forges lines, or floods logs |
| **Tenant A user** | Sends tenant A data, probes tenant B IDs | Leaks B data via exceptions/dumps, or reads logs out of scope |
| **Developer/support** | Reads production logs per granted role | Broad queries, exports, pasting into external tickets/chats |
| **Compromised workload** | Emits logs, reads local buffers/mounts or sink creds | Logs PII/secrets then reads from collector; log flooding |
| **CI/CD account** | Views build logs, modifies logging configs or images | Enables debug headers, redirects logs to external collectors |
| **Collector/index admin** | Manages pipelines, indexes, storage policies, keys | Reroutes destinations, grants read access, disables redaction |
| **Third-party/APM vendor** | Receives telemetry per contract and config | Copies sensitive data outside permitted residency/scope |
| **Over-privileged insider/attacker** | Runs bulk searches/exports, edits retention, wipes logs | Exfiltration or covering tracks |
| **Operational error** | Sets public bucket, misconfigures sampling/debug | Spills secrets into less protected locations |

### Assets in Scope

Not just log lines: **logger configs, structured schemas, collector pipelines, spools/buffers, queues, search indexes, object archives, dashboards, saved searches, exports, alert notifications, IAM roles, encryption keys, retention/deletion rules, and audits of the logging system itself**.

### STRIDE Focused on Confidentiality

| Category | Misuse Case |
| --- | --- |
| **Spoofing** | Caller injects `X-User-ID=admin` to forge logged principal; accesses sink with spoofed role |
| **Tampering** | Misconfigures redaction, injects fake logs, redirects destination to external endpoint |
| **Repudiation** | Deletes/swaps logs after misconduct; logs unverified actors |
| **Information Disclosure** | Logs tokens, PII, cross-tenant data, public exports or dashboards |
| **Denial of Service** | Log flooding fills disks/queues, drops investigative logs, or slows apps |
| **Elevation of Privilege** | Developer edits log pipeline to grant self read/decrypt rights or bypass approvals |

**Threat models must specify attacker tier.** A user controls partial log payload inputs, not collector configs. A compromised service account emits logs and reads mounted secrets, not necessarily SIEM administration; role separation provides defense in depth.

## 4. Logging Data Flow and Trust Boundaries

```mermaid
flowchart TD
    CLIENT["User / external input"] --> APP["App / API / worker"]
    APP --> SCHEMA["Structured event schema + local sanitization"]
    SCHEMA --> AGENT["Log agent / stdout / SDK"]
    AGENT --> COLLECT["Collector: validation + scrubbing + routing"]
    COLLECT --> INDEX[("Searchable log index / RBAC")]
    COLLECT --> ARCHIVE[("Encrypted archive + retention")]
    INDEX --> QUERY["Analyst / Support query + export approval"]
    ARCHIVE --> DR["Authorized recovery / incident"]
    PIPE["Logging config / CI / IAM / KMS"] --> SCHEMA
    PIPE --> COLLECT
    PIPE --> INDEX
    AUDIT[("Independent security audit")] -.-> QUERY
    AUDIT -.-> PIPE
    AUDIT -.-> COLLECT
```

### Boundaries to Verify

1. **External input → application:** which strings do attackers control? URLs, user-agents, filenames, messages? They may carry tokens, PII, or control chars.
2. **Application → agent/stdout:** are raw secrets written to container logs, node logs, terminals, or crash buffers **before collector redaction**?
3. **Agent → collector:** does the channel enforce mutual auth, encryption, and workload-scoped emit permissions?
4. **Collector → sinks:** are redaction, routing by classification/tenant, sampling, retention, and key policies enforced per sink?
5. **Index → dashboard/search/export:** can viewers query outside their duties or extract the whole store?
6. **Archive → restore/DR:** are read/decrypt rights isolated, and do log backups inherit the original classification?
7. **Config/control plane → all:** who can enable `logAllHeaders=true`, add external endpoints, or adjust analyst roles?
8. **Audit of log operations:** are sensitive searches, exports, and policy changes tracked?

**Filtering tokens solely at the collector is insufficient** once the app has already written tokens to local stdout/files or a trace agent shipped raw data to another APM. Apply **source-side data minimization** with collector scrubbing as a **secondary layer**, never assuming every telemetry path passes through a single collector.

## 5. Classifying Log Fields by Sensitivity

A logging schema registry should specify **purpose, classification, retention, searchability, and read visibility**.

| Field | Illustrative Value | Recommended Handling |
| --- | --- | --- |
| `eventType` | `invoice.read.denied` | Log as controlled enum |
| `timestamp` | ISO 8601 UTC | Log under clock policy |
| `requestId` | Random non-PII correlation ID | Log with bounded length |
| `verifiedPrincipalRef` | Scoped opaque ID | Log when accountability requires; protect index |
| `tenantRef` | Scoped reference | Log if needed; restrict viewer permissions |
| `resourceRef` | Opaque ID or class | Log per investigative need; may still be sensitive |
| `action` and `decision` | Enum/action code and `PERMIT/DENY` | Log per contract |
| `policyVersion` | `authz-v42` | Log for decision review |
| `errorCode` | `DB_TIMEOUT` | Log controlled error code |
| `clientIp` | Potentially identifying address | Log only with explicit purpose, permissions, and retention |
| `email`, name, phone, address | PII | Omit by default; use references where sufficient |
| `authorization`, `cookie`, OTP, password | Credential/secret | Never log plaintext |
| `paymentCard`, banking data | Sensitive financial data | Never log raw; use outcome/refs if needed |
| `rawRequest`, `rawResponse`, document body | Mixed sensitive content | Never log by default; strictly govern exception captures |

### Not Every ID Is Harmless

A resource ID might be a medical record number, contract code, or guessable identifier; tenant IDs can reveal business relationships. **Pseudonymous IDs can still constitute personal data when linkable back to individuals.** Access and retention policies depend on **identifiability and impact**, not merely avoiding the field name `fullName`.

### Field-Level Decisions

For every field, document:

1. **Purpose:** which operational/investigative question it answers.
2. **Authority:** verified internal source or caller-supplied input.
3. **Sensitivity:** classification and tenant/context.
4. **Transformation:** omit, mask, truncate, tokenize, opaque reference, keyed HMAC, or keep verbatim.
5. **Visibility:** which roles can query/export it.
6. **Retention:** when need expires and how copies are purged.
7. **Failure:** if transformation fails, drop the field/event or pause sensitive actions?

**Never treat `debug=true` as blanket authorization to log everything.** Even during incidents, debug captures require purpose, scope, TTL, approval, and storage matching classification.

## 6. Security Invariants for Protecting Logs

Codify unbreakable rules tied to code, IAM, and tests:

> **LG-01 — Data minimization:** Every log event has an explicit schema/purpose; sensitive fields outside the allowlist are never collected by default.

> **LG-02 — No credential leakage:** Passwords, access/refresh tokens, OTPs, cookies, API keys, private keys, connection secrets, and signed URLs never appear in reusable form in any sink outside protected vaults.

> **LG-03 — Trusted attribution:** Principal/tenant/action/decision come from **verified context and authoritative sources**, never self-asserted headers.

> **LG-04 — Scope-aware log access:** Viewers, queriers, and exporters access only their granted data classification, tenant, and purpose.

> **LG-05 — Defense in depth:** Sanitization/redaction runs at the source wherever possible and again at collectors/ingestion, never relying solely on post-copy scrubbing.

> **LG-06 — Protected transport/storage:** Log channels, buffers, indexes, archives, and backups enforce authentication, encryption, and scoped key rights; never public by default.

> **LG-07 — Retention/lifecycle:** Logs and copies live strictly per approved purpose, retention, and legal holds; never retain secrets indefinitely simply because storage is cheap.

> **LG-08 — Audit integrity:** Accountability events carry provenance, timestamps, policy versions, and tamper/deletion protection under the threat model; monitored actors cannot alter their own evidence.

> **LG-09 — Safe failure:** Logger, collector, or redactor failures never fall back to `logRawRequestOnError` or spill credentials to unapproved channels.

> **LG-10 — No log injection:** Untrusted inputs cannot forge admin events, inject fake lines/fields, or execute commands/links in viewers.

> **LG-11 — Controlled export:** Search permissions do not imply bulk export, sharing, archive downloads, or forwarding to external analytics.

> **LG-12 — Operational availability:** Log floods or collector outages do not unnecessarily break critical features, while mandatory audit events follow explicit durability/failure policies.

> **LG-13 — Access accountability:** Dashboard opens, saved queries, sensitive searches, exports, and pipeline/config edits are independently audited; log operators cannot wipe those audits.

> **LG-14 — Cross-tenant isolation:** Tenants or scoped support roles cannot read another tenant's data/references via logs, traces, indexes, archives, or alerts.

> **LG-15 — Policy-controlled changes:** Edits to schemas, redaction, retention, sampling, sink URLs, IAM, and KMS are security-sensitive changes requiring review/testing.

> **LG-16 — Side-channel control:** Error messages, trace baggage, URLs, metric labels, stack dumps, and alert notifications do not bypass the main logger to leak secrets.

**Every invariant demands multi-layer evidence.** LG-02 isn't proven by unit-testing `redact()`; test requests through proxies, middleware, workers, traces, exceptions, stdout, archives, and alerts. LG-04 requires testing **real runtime analyst query permissions**, not merely reading role names.

## 7. Allowlist Structured Logging Instead of Request Stringification

Structured logging controls **field names, types, classifications, lengths, and formats**, eliminating the urge to dump whole requests/responses. Focus on **allowlisting what gets logged**, not merely blacklisting fields named `token`.

### Illustrative Event

```json
{
  "time": "2026-12-03T03:00:00.000Z",
  "event": "document.access.decision",
  "requestId": "req-8c29d",
  "verifiedPrincipalRef": "principal-opaque-17",
  "tenantRef": "tenant-opaque-A",
  "resourceClass": "document",
  "resourceRef": "doc-ref-731",
  "action": "document.read",
  "decision": "DENY",
  "reasonCode": "TENANT_MISMATCH",
  "policyVersion": "policy-v42",
  "durationMs": 18
}
```

This schema is **illustrative**, not implying every organization permits storing all fields above. `principalRef`, `tenantRef`, and `resourceRef` remain sensitive and need scoped access and retention.

### Anti-Pattern: Logging Raw Requests

```ts
// Wrong: request.headers/body may hold cookies, tokens, PII, or secrets.
logger.error({
  path: req.originalUrl,
  headers: req.headers,
  body: req.body,
  user: req.user,
  error
}, "Request failed");
```

Proxies, ORMs, or APM libraries can emit similar dumps independently of your code. Conduct **library configuration reviews** and end-to-end path tests.

### TypeScript Example: Building Events From Selected Data

```ts
type AuthzDecision = "PERMIT" | "DENY" | "INDETERMINATE";
type AuditEvent = Readonly<{
  event: "document.access.decision";
  requestId: string;
  verifiedPrincipalRef: string;
  tenantRef: string;
  resourceClass: "document";
  resourceRef: string;
  action: "document.read" | "document.export";
  decision: AuthzDecision;
  policyVersion: string;
  reasonCode: string;
}>;

function buildDocumentAudit(input: {
  verifiedActor: VerifiedActor;
  trustedResource: TrustedDocument;
  action: "document.read" | "document.export";
  decision: AuthzDecision;
  reasonCode: string;
  policyVersion: string;
  trustedRequestId: string;
}): AuditEvent {
  return {
    event: "document.access.decision",
    requestId: input.trustedRequestId,
    verifiedPrincipalRef: input.verifiedActor.auditRef,
    tenantRef: input.trustedResource.tenantAuditRef,
    resourceClass: "document",
    resourceRef: input.trustedResource.auditRef,
    action: input.action,
    decision: input.decision,
    policyVersion: input.policyVersion,
    reasonCode: input.reasonCode
  };
}
```

**This is pseudocode**, omitting concrete `VerifiedActor`, `TrustedDocument`, or logging SDKs. TypeScript types aid compile-time review only; production needs verified runtime provenance. Never copy `trustedRequestId` directly from arbitrary headers without format/length bounds, as correlation IDs enable **log injection or cardinality explosions**.

### Runtime Schema Validation

Validators can reject events carrying **unknown fields, mismatched types, oversized strings, or properties invalid for the action**. For instance, `event=document.access.decision` rejects `authorizationHeader` or `customerDocumentBody`. Rejections must never silently swallow critical events without alerts; emit a **safe minimal event** (`LOG_SCHEMA_REJECTED`) and alert.

## 8. Credentials, Tokens, and Secrets: Prevent Before Redacting

These values grant immediate access if exposed:

- Passwords, passphrases, PINs, OTPs, TOTP seeds, recovery codes.
- API keys, client secrets, OAuth access/refresh tokens, session cookies, JWT/bearer tokens.
- Private keys, signing keys, SSH keys, mTLS private key material.
- Database connection strings with passwords and cloud access credentials.
- Signed/pre-signed URLs, SAS tokens, capability download links.
- Webhook secrets, Authorization headers, and CSRF tokens depending on model.
- Data encryption keys, decrypted KMS outputs, secret manager responses.

### Avoid Logging Even Partial Credentials

Teams often assume logging "the first/last 4 characters of a token" is harmless for correlation. It increases linkability and can expose prefixes or key fragments; do so only under **proven need and risk assessment**, never by default. For correlation, prefer **non-sensitive issuer-minted token IDs** or purpose-built opaque references rather than substringing bearer tokens.

### Redacting by Field Name Alone Is Not Enough

Secrets hide inside:

```text
Authorization: Bearer test-secret-do-not-use
Cookie: session=test-secret-do-not-use
https://example.invalid/callback?code=test-secret-do-not-use
{"message":"login failed","details":"password=test-secret-do-not-use"}
database://user:test-secret-do-not-use@example.invalid/db
```

These strings are **harmless dummy fixtures**, not real credentials. If a scrubber inspects only keys named `password` and `token`, values still leak via `message`, `url`, `error.stack`, or third-party libraries.

### Layered Defense

1. **Keep secrets out of log inputs:** log event/message codes instead of stringifying raw inputs.
2. **Redact at logger/SDK:** strip sensitive fields before hitting stdout/agents.
3. **Scrub at collector/ingestion:** defense in depth across field names, patterns, context, and schemas.
4. **Restrict sink permissions:** limit blast radius even if redaction misses something.
5. **Controlled canary scans:** verify approved sinks with dummy secret fixtures.
6. **Incident procedure:** if a real secret leaks, treat it as potential credential exposure, scope impact, and rotate/revoke per rules.

**Never rely on one regex to guarantee "all secrets are scrubbed."** Tokens vary across encodings, formats, prefixes, line breaks, nested JSON, URL-encoding, and exception text. Source-side allowlisting remains the strongest control.

## 9. PII and Business Data: Secrets Are Not the Only Thing to Protect

Privacy is breached even without password leaks. **PII and sensitive business data** span emails, phones, IP addresses, street addresses, customer IDs, medical records, financials, contracts, recipients, locations, search queries, and usage habits.

### Purpose-Driven Choices

| Need | Sufficient Data | Avoid |
| --- | --- | --- |
| Diagnose `payment.failed` | Payment ref, error code, processor status, request ID | Raw card details, full billing address, auth headers |
| Diagnose login errors | Opaque principal ref, outcome, failure category, timestamp | Passwords, OTPs, session cookies, recovery codes |
| Monitor API latency | Route template, duration, status class, service | Full URLs with queries carrying PII and tokens |
| Audit document edits | Verified actor ref, resource ref, action, version, decision | Full before/after document bodies |
| Investigate cross-tenant probes | Verified tenant ref, resource tenant ref, decision | Full tenant B record actor A attempted reading |
| Monitor search | Query class, cost, count, duration, error code | Raw search strings holding names, diagnoses, accounts |

### Data Classification Depends on Field and Context

An opaque ID constitutes **personal data** when linkable to a profile. IP addresses may be needed for abuse detection yet still require bounded retention and access. An HTTP status looks benign alone, yet paired with `resourceRef` and `userRef` reveals behavioral history.

### Privacy by Design for Logs

- **Purpose limitation:** never repurpose operational logs for unapproved user profiling.
- **Data minimization:** log necessary fields only, skipping raw payloads.
- **Access separation:** support views ticket/service subsets, never the entire SIEM.
- **Retention:** tailored by event/data class, never infinite by default.
- **Subject rights/legal holds:** retention/deletion/masking exceptions must be vetted by legal/privacy owners rather than guessing universal rules.
- **Cross-border/vendor reviews:** telemetry flowing to vendors or external regions must be evaluated against applicable contracts and regulations.

**Never let operational logging become an unlimited collection license.** When ultra-sensitive details are needed for an active investigation, use **scoped, audited, time-boxed workflows**, never global production debug mode.

## 10. HTTP Requests/Responses, URLs, and Error Handlers

Many leaks occur inside middleware and frameworks **before a developer ever calls `logger.info()`**:

- Access logs recording `fullUrl` including query strings with `code`, `token`, `email`.
- HTTP client debug modes logging full request/response headers and bodies.
- Reverse proxies logging `Cookie` or `Authorization`.
- Error middleware stringifying entire request objects on exceptions.
- ORMs logging SQL queries with raw bind parameters.
- Exception serializers copying `cause`, `response.data`, or raw network dumps.
- Tracing SDKs auto-capturing `http.request.header.*`, `db.statement`, or `baggage`.

### Replace Raw URLs With Route Templates

```text
Avoid:
GET /password/reset?token=test-secret-do-not-use&email=person@example.invalid

Prefer:
route = /password/reset
method = GET
result = VALIDATION_FAILED
requestId = req-test-101
```

Never assume `pathname` alone is safe when **PII sits inside path segments** like `/users/person@example.invalid`; prefer **registered route templates** like `/users/:id` or action codes, keeping object refs in separate policy-governed fields.

### Error Messages Can Carry User Data

```ts
// Anti-pattern: exception constructed from untrusted input.
try {
  await paymentProvider.call(requestBody);
} catch (error) {
  logger.error({ error, requestBody }, "Payment failed");
}
```

Better contract-level approach:

```ts
try {
  await paymentProvider.call(verifiedPaymentIntent);
} catch (error) {
  logger.error({
    event: "payment.provider.failure",
    requestId: context.safeRequestId,
    tenantRef: context.verifiedTenantAuditRef,
    paymentRef: verifiedPaymentIntent.auditRef,
    errorCode: classifyProviderError(error)
  });
}
```

`classifyProviderError` must return **a fixed enum or error code**, never raw `error.message` which may embed URLs, raw payloads, or tokens. Internal stack traces require **sanitized frames/error classes** in clearance-scoped sinks, never exposed wholesale to support.

## 11. Traces, Baggage, Metric Labels, Frontend Telemetry, and Crash Dumps

Teams often lock down application loggers while letting tracing/APM tools ship sensitive data elsewhere. Review **auto-instrumentation** and framework-emitted telemetry.

### Trace Context and Baggage

In distributed tracing, requests cross gateway → API → worker → DB. **Trace IDs and span IDs** correlate observations, whereas **baggage** and span attributes carry arbitrary key/values. Putting emails, tenant secrets, JWTs, or access tokens into baggage leaks them across trust domains and exporters.

**Rule:** trace context holds only permitted IDs/metadata; never pass identity/authorization in baggage to bypass verified identity checks. Enforce allowlists, scrubbers, and size bounds on URL, DB statement, and header attributes.

### Metrics Can Leak Too

```text
# Avoid: labels holding emails and token-bearing URLs.
http_requests_total{user_email="person@example.invalid",
                    full_url="/reset?token=test-secret-do-not-use"} 1

# Prefer: low-cardinality labels with safe classification.
http_requests_total{route="/reset",method="POST",status_class="4xx"} 1
```

High-cardinality metric labels also trigger **memory/cost exhaustion** (availability risk). Use scoped audit queries for per-user analysis instead of putting user identifiers in metrics.

### Frontend Session Replay

Session replay, screenshots, browser error trackers, and network captures can record **password inputs, displayed documents, account details, user text, access tokens, and DOM content**. Controls:

- Mask/omit sensitive inputs and UI blocks **at capture time**, not only in dashboards.
- Never collect full URLs/queries, network payloads, or browser storage by default.
- Restrict recording viewer access, purpose, retention, and storage regions.
- Test dynamic UIs, shadow DOMs, modals, embedded iframes, and newly added forms.
- For Restricted data, **disable replay entirely** if masking reliability cannot be assured.

### Crash / Core Dumps

Core dumps capture **entire process memory**, including DEKs, access tokens, decrypted documents, and customer data. Never treat dumps as routine logs: require **explicit approvals, private encrypted storage, strict retention, access auditing**, and block automatic uploads to tickets or chat. Review automated platform dump collectors and viewer accounts.

## 12. Pseudonymization, Hashing, and Tokenization: Linkability Remains a Risk

Using **opaque references, pseudonyms, tokenization, or keyed digests** reduces visible PII yet does not automatically render data anonymous.

### Comparing Transformations

| Approach | Example | Pros | Caveats |
| --- | --- | --- | --- |
| **Omit** | Drop email | Lowest exposure when unneeded | May hinder debugging user-specific issues |
| **Mask** | `***@example.invalid` | Partially human-readable | Leaks domain, remains linkable; often insufficient |
| **Truncate** | Strip sensitive query/path | Reduces raw input | May leave secret fragments intact |
| **Opaque reference** | `actorRef=usr-opaque-17` | Controlled correlation | Exposing the mapping re-identifies subjects |
| **Tokenization** | Replace PII via vault mapping | Isolates PII from log sinks | Vault/mapping becomes sensitive asset needing protection/retention |
| **Unsalted hash** | SHA-256(email) | Matches identical values | Vulnerable to dictionary attacks over guessable inputs |
| **Keyed HMAC** | HMAC(key, normalized identifier) | Defeats unkeyed dictionary guesses | Key must stay protected; outputs stay linkable; rotation adds complexity |
| **Aggregation** | Error counts by type | Reduces individual exposure | Small buckets still allow inference |

### Why Plain Email Hashing Fails

Emails and phone numbers have **small guessable input spaces**. Attackers compute hashes over candidate lists and match logs trivially. Keyed digests with protected secrets reduce brute-force risk, yet anyone holding the key or mapping table can still link users.

### Scoped Pseudonyms

A `userRef` reused across every product and tenant enables cross-application tracking. Where global correlation is unneeded, mint **tenant/service/purpose-scoped pseudonyms**, balancing privacy with legitimate incident investigation requirements.

**Never log raw secrets planning to "hash them in analytics later."** Once raw data hits stdout, agents, or indexes, exposure already occurred. Transform at the source or trusted edge.

## 13. Log Injection, CRLF, and Audit Context Forgery

Attackers often control logged inputs like usernames, filenames, HTTP headers, or messages. Unsafe string concatenation lets inputs inject **forged log lines**, control characters, fake statuses, or spoofed admin events.

### Illustrating Log Forging

```text
Untrusted input:
user = "guest\n2026-12-03T03:00:00Z ADMIN LOGIN SUCCESS"

String-concatenating logger:
INFO user=guest
2026-12-03T03:00:00Z ADMIN LOGIN SUCCESS
```

This is a pedagogical fixture. Reviewers reading text logs may mistake the second line for a **genuine event**. Additionally, **terminal escape sequences** distort console output, and unescaped log strings injected into HTML, Markdown, SQL, or query UIs create downstream injection flaws.

### Countermeasures

1. **Fixed-schema structured events:** one request equals one record; callers never control event names or verified principal fields.
2. **Sink-appropriate encoding:** standard JSON serialization without manual string joining; escape line breaks/controls in UIs and exports.
3. **Sanitize untrusted strings:** cap lengths, strip unneeded control characters, and prevent inputs from altering log syntax.
4. **Trusted IDs:** validate/normalize caller `X-Request-ID` or regenerate server-side.
5. **Query/dashboard injection defense:** escape for HTML and query languages rather than rendering log text as code.
6. **CSV formula injection defense:** escape cells starting with `=`, `+`, `-`, `@`, or control characters during CSV exports so spreadsheets never execute formulas.
7. **Audit integrity:** critical events take identity/context strictly from trusted sources, immune to text-line spoofing.

**Redaction alone never stops log injection.** Replacing a token with `***` still permits CRLF or HTML payloads. Likewise, valid JSON does not stay safe when **exported to CSV and opened in Excel**; each sink enforces its own output rules.

## 14. Pipeline: Sanitization at Source, Collector, and Storage

Robust logging pipelines enforce **controls at multiple stages**:

| Stage | Responsibility | Limitation |
| --- | --- | --- |
| **App / logger SDK** | Enforce event allowlist, strip secrets before stdout, validate types/lengths | Blind to proxy, runtime, or APM auto-logs |
| **Local agent / sidecar** | Collect files/stdout/traces, bound buffers, enforce TLS | If app wrote raw secrets, secrets already touched disk/node |
| **Collector** | Re-validate schemas, scrub/mask, route by classification, drop unknown fields | Cannot undo copies sent to other sinks |
| **Ingestion / index** | Enforce field-level policies, encryption, tenant/service isolation | Broad roles querying search index can still expose data |
| **Archive / backup** | Retain per policy, enforce immutability if audit, govern keys | Often has distinct permissions and age from index |
| **Dashboard / query / export** | Purpose-driven authn/authz, query caps, audit views/exports | Broad queries or extractions enable exfiltration |
| **Security audit of logging** | Track reads, exports, config, and policy changes | Vulnerable if same admin can delete these audits |

### Block at the Source First

Collectors scrubbing logs collected off disk fail to stop secrets already sitting in **disk/node/container runtime logs**. Source-side sanitization comes first, with collectors acting as **secondary safety nets** catching newly introduced library leaks.

### Safe Schema Evolution

Adding a `paymentErrorContext` field can accidentally capture raw `providerResponse`. Schema registries must specify:

- Field name, type, and **classification**.
- Who is authorized to add fields to loggers.
- Max length, validation, and transformations.
- Permitted sinks, search indexing, and retention.
- Unit/contract tests using secret canaries and negative inputs.
- Compatibility, rollout, and rollback rules.

**Unknown fields must never flow unchecked into central indexes.** Strip unknown fields, route to controlled quarantine, or log safe error telemetry (`LOG_SCHEMA_REJECTED`)—while ensuring mandatory audit events preserve valid evidence without raw payloads.

## 15. IAM/RBAC/ABAC for Log Viewing, Querying, and Exporting

**Log-read access** is data access, not an automatic perk of the `developer` role. Engineers authorized to deploy code do not automatically need to read Restricted logs across all tenants and services.

### Sample Permission Matrix

| Principal | Permitted Access | Denied by Default |
| --- | --- | --- |
| **Service log producer** | Emit events within own service/namespace; no search | Read/delete platform logs, alter retention or sinks |
| **On-call operator** | Read operational logs for owned services during incidents | Query plaintext secrets/PII across all tenants, bulk export |
| **Support analyst** | Read event subset scoped to verified ticket/tenant and purpose | Read full security/audit archive or other tenants |
| **Security investigator** | Case-scoped queries, approved Restricted audit access | Unapproved bulk exports, disabling audits |
| **Log pipeline admin** | Deploy reviewed collector/index configs | Arbitrarily read/decrypt all stored payloads |
| **Key custodian** | Administer key lifecycles per role | Grant self bulk plaintext search/export rights |
| **Compliance auditor** | Read prepared evidence/reports or constrained views | Edit/delete logs or restore plaintext archives directly |
| **Retention admin** | Enforce approved lifecycle policies | Read raw logs, lift legal holds unilaterally |
| **CI/CD deployer** | Apply reviewed logging configs via pipelines | Point sinks to arbitrary external URLs in prod |

### Combining RBAC With ABAC

Roles decide "can open dashboard," while **attribute-based authorization** checks **service scope, tenant, case ID, purpose, classification, time window, and action**:

```text
Permit log.search when:
    principal.status = ACTIVE
    AND principal.role includes log.search
    AND requested.service in granted serviceScope
    AND requested.timeRange within allowed maximum
    AND requested.classification <= appropriate clearance
    AND (if logs contain tenant data)
        requested.tenant in tenantScope or valid case grant
    AND auditOfQuery is recorded per workflow.
```

**Never let callers self-assert `ticketId`, `tenantId`, or `purpose=security` as proof of authority.** Cross-check verified ticket/case registries or grants. Even when UIs filter by tenant, enforce scope at backend query/index APIs so alternate calls cannot bypass filters.

### Separate Search From Export

Permission to query a few minutes of logs for an incident does not grant permission to **export 6 months of CSVs** or push results to external URLs. Treat export as an independent action governed by **row/byte limits, fields, scope, recipient/destination, approval, expiry, and auditing**. Protect temporary export files and signed links as **bearer capabilities**.

## 16. Multi-Tenant Logging: Isolating Producers, Indexes, Queries, and Exports

A SaaS serving tenants A, B, and C over shared Kafka topics, collectors, and search clusters must protect **the entire observability pipeline**, not just the app API. If tenant A support views raw exceptions from B, tenant isolation is broken.

### Isolation Layers

1. **Producer identity:** verify emitting services; never trust payload `tenantId` alone to authorize reads.
2. **Trusted tenant context:** derive from authn/authz and business records, not client-selected `X-Tenant-ID`.
3. **Routing:** separate by service/dataset/classification so sensitive logs never land in broad indexes.
4. **Storage/index scope:** isolate indexes/buckets or enforce reliable document/field-level security—never UI-only filters.
5. **Query authorization:** tenant A analysts cannot bypass filters via direct APIs, saved queries, or aggregations.
6. **Export/archive scope:** exported files retain classification and retention rather than becoming public post-query.
7. **Operations:** platform admins and CI roles cannot unilaterally grant themselves cross-tenant read access via policy edits.

### Two Common Architectures

| Model | Pros | Risks / Conditions |
| --- | --- | --- |
| **Dedicated index/storage per tenant or sensitivity tier** | Clean boundaries and retention, smaller blast radius | Higher cost, config sprawl; shared control plane still needs protection |
| **Shared index with document/field-level policy** | Simpler ops at certain scales | Query/export/cache/routing must enforce scope; misconfigs leak everything |

**Log aggregations also disclose data.** Returning tenant B's error count to analyst A reveals transaction/incident volumes without returning raw events. Facets, histograms, autocomplete, and alerts all require policy enforcement, especially on small buckets.

### Tough Case: One Trace Spanning Multiple Tenants

Requests in shared services may touch multiple datasets. Traces spanning multiple tenants **must never be exposed verbatim to someone scoped only to tenant A**. Provide **sanitized summary traces omitting cross-tenant spans**, controlled opaque links, or restricted security investigation workflows—never share all spans automatically just because they share a `traceId`.

## 17. Encryption in Transit and at Rest, KMS, and Decryption Rights

Logs traverse **app → local agent → collector → message broker → index → archive → query/export**. One unencrypted or unauthenticated hop exposes data even if the app minimized fields.

### Requirements per Segment

| Segment | Key Controls | Test Question |
| --- | --- | --- |
| App → agent/stdout | Node/container permissions, safe local buffers, safe logging | Which processes can read raw logs pre-collector? |
| Agent → collector | TLS/mTLS or authenticated transport, verified endpoint | Can agents be redirected to rogue collectors? |
| Collector → broker/index | Mutual auth/resource policies, encrypted transport | Can write roles read whole topics/indexes? |
| Index/archive | Encryption at rest + IAM, private networking, lifecycles | Who can query, restore, or read objects? |
| KMS | Key policies/grants, rotation, separation of duties | Can log producers decrypt archives or edit key policies? |
| Query/export | Authenticated clients, short-lived downloads, destination allowlists | Can exports create public objects? |

### Encryption Does Not Replace Authorization

If an index is encrypted yet an analyst role holds `SearchAll`, the index service happily serves plaintext. Anyone holding both `GetObject` and `KMS Decrypt` reads encrypted archives. Audit **effective permissions** and **indirect escalation paths**: editing IAM/key policies, assuming roles, altering bucket ACLs, opening public endpoints, or configuring external forwarders.

### Key Lifecycle and DR

Key rotation must never break decryption of logs still under valid retention or legal hold. Conversely, keeping keys indefinitely increases historical exposure. Split keys by **classification/tenant/failure domain**, balancing cost/availability and testing restores. Avoid **sharing one encryption key across both production DBs and logs** if compromising one unnecessarily expands access to the other.

## 18. Audit Log Integrity, Tamper Evidence, and Content Confidentiality

Security audits need **trustworthiness** to investigate user and operator actions. Still, protecting against edits/deletions never justifies capturing unbounded plaintext secrets.

### Integrity Differs From Confidentiality

| Property | Example Control | What Remains Unprotected |
| --- | --- | --- |
| **Attribution** | Verified principal/workload identity, policy version | Compromised identities can still trigger plausible events |
| **Ordering/time** | Timestamp policies, monotonic sequences, trusted event ordering | Clock skew/network lag affects arrival order |
| **Tamper evidence** | Cryptographic hash chains/MACs/signatures, append-only logs | Who holds signing keys or rights to wipe the whole chain? |
| **Immutability** | Retention/object locks or restricted deletes | Does not hide content from authorized readers |
| **Confidentiality** | Field allowlists, encryption, ACL/query scopes | Does not prove events remained unedited |
| **Availability** | Replication, bounded ingestion, backups/restores | Does not prove event content is truthful |

### Illustrative Hash Chain

```text
event_1: digest_1 = H(context || encode(event_1))
event_2: digest_2 = H(digest_1 || encode(event_2))
event_3: digest_3 = H(digest_2 || encode(event_3))
```

Illustrative only: if an attacker can rewrite both logs and hash chains, **pure hash chains provide no independent proof**. Add anchors/attestations or signatures/MACs governed by another trust domain, sequence/time/source provenance, monitoring, and backups. For sensitive data, hashes over guessable PII still leak linkability.

### Append-Only Logs Can Conflict With Retention

Audit logs require retention windows, whereas personal data and secrets must not linger forever. **True security starts by keeping raw PII/secrets out of immutable audit logs.** Then align retention, legal holds, access/key lifecycles, and lawful deletion. Never cite "tamper resistance" as an excuse to copy full user documents into undeletable logs.

## 19. Queries, Dashboards, Saved Searches, and Exports as Exfiltration Surfaces

Modern log platforms support search, wildcards, aggregations, alerts, dashboard sharing, API exports, and archive downloads. **Every read feature is a potential exfiltration path** bypassing app-level permissions.

### Anti-Patterns

- `support` role granted `logs:ReadAll` "to solve tickets".
- Saved dashboards accessible via unauthenticated or public URLs.
- Alerts forwarding full raw log messages to user-specified email/chat webhooks.
- Unbounded bulk exports lacking approvals and permitting external destination buckets.
- Search UI filtering by tenant while backend API accepts `includeAllTenants=true`.
- Query caches unkeyed by principal/tenant/policy version serving another analyst's results.
- Analysts holding `read` using connectors to copy entire log streams into personal workspaces.
- Archive exports generating long-lived signed URLs pasted into tickets/logs.

### Read-Access Contract

```text
log.search(
  verifiedActor,
  allowedServiceScope,
  allowedTenantScope,
  timeWindow,
  fieldProjection,
  purpose
) -> scoped results + audit
```

`log.export` needs dedicated policies: row/byte caps, classification rules, recipient, format, destination, TTL, case approval, and authenticated downloads. Where tenant isolation cannot be guaranteed inside a shared search index, **isolate indexes/storage or serve restricted anonymized/aggregated views** instead of trusting UI filter buttons.

### Data Remains Sensitive After Export

A CSV/JSON export in object storage **never becomes public** merely because it came from a search. Keep exports private-by-default with encryption, TTL/retention, authorized downloads, auditing, and cleanup. Guard against **CSV formula injection**, Markdown/HTML embeds, and alert previews where user data alters viewer behavior.

## 20. Retention, Deletion, Legal Holds, and Previously Leaked Data

Logs live across tiers with varying lifetimes: hours in local files, days in search indexes, months in archives, plus backups and saved exports. Deleting from the index never automatically purges **agent spools, archives, DLQs, dashboard caches, external SIEMs, or ticket attachments**.

### Sample Lifecycle Matrix

| Type | Purpose | Control Policy |
| --- | --- | --- |
| Operational debug | Diagnose recent errors | Short retention, allowlisted fields, service-scoped access |
| Security audit | Investigate security actions, meet org obligations | Tamper controls, scoped queries, assigned retention owner |
| Incident evidence | Investigate specific incident | Legal hold/case scope, approver, access audit |
| Raw exception dump | Deep fault analysis | Created only when justified; high-protection store, tiny TTL |
| Approved export | Share findings with investigators | Expiry, recipient, classification, post-case cleanup |
| Log archive/backup | Recovery/compliance | Isolated keys/permissions, retention, restore checks |

### Maintain a Data Retention Inventory

For each log source/sink, record owner, field classifications, purpose, region/provider, retention, deletion capabilities, replicas, and viewers. If a secret leaks into logs, knowing **every copy's path** is vital for containment and rotation.

### When a Secret Leaks Into Logs

1. **Stop new leakage:** fix logger/config/feature flags via approved changes.
2. **Scope exposure:** affected services, time windows, sinks, viewers, exports/backups, credential types.
3. **Containment:** restrict read rights, pause exports, inspect vendor/forwarding pipelines.
4. **Rotate/revoke credentials:** per system capability, assessing dependencies and reuse risks.
5. **Remediate stored copies:** delete, redact, reindex, or hold per policy and legal hold constraints—never assume re-indexing alone cleans everything.
6. **Audit the incident:** retain minimal protected evidence without pasting raw tokens into tickets.
7. **Prevent recurrence:** add canary tests, schema validations, pipeline controls, and review sibling routes/libraries.

Immutable backups or legal holds may prevent instant erasure of all copies; coordinate with privacy/security owners to establish **obligations, access restrictions, and lifecycle deletion** rather than claiming "deleted everywhere" unverified.

## 21. Logging in CI/CD, Development Environments, and Support Workflows

Leaks frequently happen outside production SIEMs: **build logs, test outputs, staging telemetry, crash reports, CI artifacts, support tickets, and chat notifications** often hold rich data with broader viewer populations.

### CI/CD Logging

- Never print `env`, full CLI arguments, or secret-manager outputs as default debug steps.
- If tools print request headers/tokens on errors, disable verbose flags or wrap outputs with redaction before reaching CI logs.
- Never rely solely on **CI secret masking**: encoded, split, truncated, or URL-embedded secrets evade masking across formats.
- Restrict build log/artifact views and job reruns differently for untrusted PRs versus production releases.
- Prevent untrusted branch pipelines from accessing production log sinks or privileged secrets.
- When test artifacts mimic real credential formats, protect them appropriately if fixtures carry live test permissions.

### Development and Staging

Never copy raw production logs into dev environments to "reproduce bugs" without governed data pipelines. Prefer **synthetic fixtures, masked records, trace references, and minimal reproducers**. If real records are ever required, enforce matching classification, IAM, retention, networking, and auditing; `staging` holding prod data is just as sensitive as prod.

### Customer Support Workflows

Support staff copy-pasting logs into tickets, emails, or external vendor chats replicate data into third-party backups and search indexes. Provide **safe copy/export views**, warn on potential secrets/PII, share scoped expiring dashboard links instead of raw dumps, and audit case-based views.

**Do not stop at policy memos saying "don't paste tokens."** Build tools that **never display tokens to copy**, restrict support UIs to safe fields, and govern export destinations.

## 22. Fail Secure and Availability: When Loggers, Scrubbers, or Collectors Fail

Production systems hit collector timeouts, full disks, saturated queues, schema validator bugs, and disconnected redaction services. Falling back to **dumping raw requests for debugging** guarantees peak sensitive data exposure during incidents.

### Failure Behavior Matrix

| Scenario | Anti-Pattern | Secure Design Direction |
| --- | --- | --- |
| Redactor fails on a field | Send raw field to sink | Omit field/event or emit safe minimal event; alert per policy |
| Collector unavailable | Write raw buffer to world-readable local file | Bounded encrypted/private spool or drop nonessential logs per contract |
| Schema validation fails | Serialize whole object for debug | Emit safe error code omitting rejected payload |
| Secondary sink times out | Reroute logs to arbitrary external webhook | Allowlisted sinks only; controlled degradation |
| Log quota/disk full | Disable auditing or crash all apps | Bounded buffers, priority queues, audit durability policy |
| Mandatory audit fails to save | Proceed with sensitive action, stamp fake `audit=true` | Hold/reject or rely on trusted outbox per contract |
| Trace SDK fails | Dump full headers and memory | Safe error telemetry excluding secrets |
| KMS cannot encrypt logs | Store plaintext to preserve uptime | Bounded hold/retry or drop noncritical logs; never open plaintext |
| Log index loses a shard | Serve data from wrong-scope backup/tenant index | Recover per IAM/keys without bypassing tenant authz |
| Operation retried | Duplicate or reordered events | Correlation/idempotency/event IDs, duplicate-aware audits |

### No Blanket "Halt App on Any Log Failure" Rule

**Public content reads** may proceed during debug log drops if contracts allow. **Money transfers, admin role edits, or data deletions** may require trustworthy audits before committing, demanding **transactions/outboxes, durable buffers, or holds**. Separate **droppable operational logs** from **risk-mandatory audit evidence** rather than choosing blanket fail-open or fail-stop.

### Defending Against Log Flooding

Attackers can trigger thousands of errors to **fill disks, spike ingestion bills, displace critical logs, or slow apps**. Enforce bounded field lengths, rate/sampling caps for noncritical logs, per-service/tenant quotas, priority queues, and safe drop counters. **Never blindly sample sensitive audit events** when accountability requires recording them.

### Backpressure Must Never Expose Raw Payloads

When queues fill, dumping to "a temporary public S3 bucket" or "console debug mode" is unacceptable. Buffers require **encryption, strict permissions, TTLs, quotas**, and tested fail behavior; when unable to assure protection, degrade per contract.

## 23. Auditing the Logging System Itself and Detecting Exfiltration

When logs support investigations or hold sensitive metadata, **reading logs is itself an auditable event**.

### Events to Monitor

| Event | Useful Audit Attributes | Why |
| --- | --- | --- |
| `log.query` | Verified analyst, index/service/tenant scope, time range, query class, result count | Spot overly broad off-duty reads |
| `log.export` | Actor, case/grant, destination, bytes/rows, expiry, outcome | Track bulk exfiltration |
| `log.dashboard.share` | Owner, recipient/scope, classification, expiry | Prevent accidental public links |
| `log.policy.change` | Diff of fields/IAM/retention, approver, version | Spot loosened access or disabled redaction |
| `log.sink.change` | Destination/service credential, approval | Spot logs diverted to external endpoints |
| `log.key.decrypt` | Principal, archive scope, time, outcome | Spot ciphertext archive reads |
| `log.retention.delete` | Dataset, reason, hold state, principal | Investigate evidence deletion |
| `log.redaction.failure` | Service, schema version, reason code, count | Catch newly leaking fields |

Avoid logging **verbatim query strings** if analysts search by names, emails, or secrets. Log query class, opaque query references, appropriately protected hashes, and scopes, keeping detailed traces in restricted incident stores if needed.

### Alertworthy Indicators

- Support role querying multiple tenants or unusually wide time ranges.
- Surges in exports, downloaded bytes/rows, or searches for `Authorization`/`password`.
- Saved dashboards/links shared externally or set public.
- Collector configured with new external destinations or disabled masking/sampling guardrails.
- New roles granted `search all`, `decrypt archive`, `modify retention`, or `assume log admin`.
- Canary secret fixtures appearing unexpectedly in sinks/search indexes.
- Sudden ingestion spikes from error storms or unnatural silence from active audit sources.

**Alert notifications need scoped visibility.** Never paste raw events carrying PII/secrets into public chat channels; send event codes, sources, request IDs, and access-controlled links.

## 24. Incident Response When Log Leakage Is Suspected

Log leaks arise from **collector bugs, SDK upgrades, compromised accounts, public dashboards, accidental exports, forwarding misconfigs, or vendor access**. Runbooks balance **containment, credential rotation, evidence preservation, and privacy protection**.

### Illustrative Response Procedure

1. **Identify trigger:** canary alert, bulk export, public link, rogue sink, or incident report.
2. **Isolate source:** service/logger/version, routes/event types, exposed fields, start/end timestamps, tenants, sinks.
3. **Stop new emissions:** roll back debug configs, disable unsafe fields, or block rogue sinks via change control without blindly disabling mandatory audits.
4. **Restrict reads/exports:** revoke share links/permissions and block unapproved destinations.
5. **Assess credential compromise:** if real tokens/keys leaked, assess exposure, validity, and revoke/rotate.
6. **Locate all copies:** stdout, agent buffers, brokers, indexes, archives, backups, traces/APM, dashboards, tickets/chats, CI logs.
7. **Remediate per policy:** delete, redact, reindex, invalidate exports, or apply legal holds as obligated, keeping minimal protected evidence.
8. **Assess notification obligations:** coordinate with security/privacy/legal per data classes, contracts, and applicable rules.
9. **Verify fixes:** run regression/canary tests across all sinks, review unknown fields and effective permissions.
10. **Post-incident review:** root cause, missing policy, owners, tests, monitoring, deadlines, and verification evidence.

### Response Mistakes

Never paste a real leaked access token into a ticket "so the team can inspect it." Never declare a leak resolved merely because **dashboard search no longer returns the token** while archives, search replicas, and exported CSVs retain it. Also avoid hastily purging logs before coordinating with audit/retention owners so investigative evidence isn't lost.

### When Evidence Requires Sensitive Access

Investigators may occasionally need restricted fields. Grant **temporary scoped authorization** specifying incident ID, approver, time window, dataset, extraction format, storage location, retention, and auditing—protecting extracted data at its full classification rather than leaving standing `logs.superadmin` roles.

## 25. Case Study: Multi-Tenant SaaS Leaking Tokens Through Observability

### 25.1. Architecture and Scenario

A SaaS runs `IdentityAPI`, `OrderAPI`, `PaymentAPI`, `DocumentAPI`, `NotificationWorker`, and `SupportPortal`. Tenants Alpha, Beta, and Gamma are isolated in application logic. Telemetry flows via `Fluent Bit/agent → collector → search cluster → object archive` plus an external APM.

A release enables debug mode to diagnose latency:

1. Gateway logs raw `Authorization`, `Cookie`, and full URLs into access logs.
2. `PaymentAPI` error handler serializes request bodies, provider responses, and `error.cause`.
3. `DocumentAPI` puts `documentTitle` and excerpts into trace attributes.
4. Frontend session replay masks only password inputs, missing address and sensitive note fields.
5. Collector redacts only keys named `password`, missing tokens inside URLs/messages.
6. Local stdout is collected by node agents pre-redaction into a separate archive.
7. Shared central index grants `support:ReadAll` with non-tenant-scoped saved dashboards.
8. An alert pushes raw error messages into a crowded chat webhook.
9. An analyst exports 30 days of CSV logs into a ticket without TTL or approval.
10. The APM vendor retains data differently from the central index and is missing from data inventories.
11. Metric `login_attempt` uses email as a label, inflating cost and leaking identities.
12. On collector overload, the app falls back to dumping full JSON requests to local disk.
13. CI lets every developer edit collector configs, including sink URLs.
14. Log index is encrypted, yet CI/log-admin roles can read and alter KMS grants.
15. Neither `log.query` nor `log.export` is audited—only app logs exist.

### 25.2. Broken Invariants

| Issue | Violated Invariants | Impact |
| --- | --- | --- |
| Raw bearer tokens and cookies | LG-01, LG-02, LG-05, LG-16 | Session hijacking / credential replay if accessed |
| Cross-tenant data in dashboards | LG-04, LG-14 | Customer/partner data exposure |
| CI can redirect sink URLs | LG-06, LG-13, LG-15 | Control-plane data exfiltration |
| Raw local fallback under overload | LG-09, LG-12 | Availability trouble worsens disclosure |
| Unaudited queries/exports | LG-11, LG-13 | Blind to who downloaded data |
| PII in APM/RUM/metrics | LG-01, LG-07, LG-16 | Data leaks to vendors past retention |
| User-controlled error text | LG-03, LG-10 | Log injection and untrusted attribution |

### 25.3. Target Architecture

```mermaid
flowchart TD
    INPUT["External request / user input"] --> API["API / worker with verified identity"]
    API --> EVENT["Typed safe event builder / allowlist"]
    EVENT --> SDK["Logger / local safe buffering"]
    SDK --> COLLECT["Collector: schema + secondary scrub"]
    COLLECT --> OPS[("Operational index, restricted fields")]
    COLLECT --> SEC[("Security audit, protected access")]
    COLLECT --> ARC[("Encrypted archive, retention")]
    OPS --> SUPPORT["Support view with case/tenant scope"]
    SEC --> INVEST["Investigator with scoped approval"]
    ARC --> EXPORT["Controlled restore/export"]
    PAP["Policy/config CI with review/SoD"] --> EVENT
    PAP --> COLLECT
    PAP --> OPS
    OBS[("Independent log-access audit")] -.-> SUPPORT
    OBS -.-> INVEST
    OBS -.-> EXPORT
    OBS -.-> PAP
```

### 25.4. Risk-Prioritized Remediation

1. **Stop emitting new credentials:** drop raw headers/bodies/queries, adopt route templates and safe typed events, disable/restrict sensitive session replays.
2. **Enforce schemas:** authn/authz/payment/document events use field allowlists, reason enums, and opaque refs.
3. **Secondary defense:** collector scrubs fields/patterns and rejects unknown sensitive fields; audit traces/metrics/APMs too.
4. **Separate sinks:** operational logs, security audits, and restricted incident evidence receive tailored access and retention.
5. **Tenant-scoped queries:** support queries verified ticket/tenant scopes; backend enforces PEP rather than UI-only filters.
6. **Export workflow:** classification-gated approvals, short-lived private downloads, recipient tracking, and TTLs.
7. **Keys/IAM:** producers write-only; analysts scoped query-only; pipeline config admins cannot read/decrypt arbitrary archives.
8. **Remove raw fallbacks:** collector failures use safe bounded buffers or drop noncritical logs; critical audits follow durable workflows.
9. **Audit the SIEM:** record queries, exports, shares, and IAM/collector/key changes in an isolated store.
10. **Retrospective incident response:** identify exposed tokens/keys, revoke/rotate within scope, clean copies and third parties.

### 25.5. Role Action Table

| Actor | Allowed | Disallowed |
| --- | --- | --- |
| `OrderAPI` producer | Emit safe `order.*` events | Search logs, switch sinks, log raw secrets |
| `PaymentAPI` producer | Emit classified payment refs/outcomes | Log raw card/token/provider payloads |
| Tenant A support | View operational subset for ticket A/window | Search Beta/Gamma or raw security audits |
| Investigator | Query security events per audited case grant | Unapproved bulk archive exports |
| Pipeline admin | Deploy reviewed schema/pipeline versions | Self-grant decrypt/read roles or redirect sinks arbitrarily |
| Key custodian | Administer keys per duty | Search/download logs outside authorized tasks |
| Auditor | View audit evidence/reports per policy | Edit query/export audits or disable retention |

### 25.6. Case Acceptance Criteria

- Every sink (stdout/agent, collector, index, archive, APM, alerts, CI, exports) **contains zero secret fixtures** across tested flows.
- Alpha tenant actors cannot read Beta/Gamma events via search, saved dashboards, aggregations, or exports.
- Holders of `log.search` cannot self-execute bulk exports or alter retention/sinks.
- Collector/redactor faults trigger zero raw fallbacks, zero leaked credentials, and preserve high-risk audit contracts.
- Config changes touching field classifications or search access require reviews and regression tests.
- Log-access incidents have full attribution: querier/exporter, scope, case, timestamp, policy version, and outcome.

### 25.7. Residual Risks

A compromised app can still **emit secrets if new code/libraries bypass the SDK**, so restrict collectors and sinks; platform admins/roots hold broad rights depending on tech, demanding SoD and independent audits. Some facts can still be inferred from **timing, correlation, counts, and metadata** even without raw PII. Logging security cannot be guaranteed absolutely against an adversary owning every trust domain—explicitly document threat models and dependencies.

## 26. Security Requirements and Acceptance Criteria

| ID | Verifiable Requirement | Enforcement Point | Evidence |
| --- | --- | --- | --- |
| **LOG-R01** | Log schemas define explicit purposes and classified field allowlists | Application/SDK/schema registry | Field inventory + contract tests |
| **LOG-R02** | Never log plaintext credentials/secrets or signed capabilities | API, proxy, worker, CI, APM | Canary fixtures across all sinks |
| **LOG-R03** | PII minimized/transformed per purpose and retention | Logging SDK/PIP/privacy policy | Field-level reviews and payload tests |
| **LOG-R04** | Audit principal/action/tenant originate from verified context | Authn/authz integration | Spoofed header tests |
| **LOG-R05** | Untrusted inputs cannot forge events, queries/dashboards, or CSVs | Serializer/UI/export | CRLF/control-char/injection tests |
| **LOG-R06** | Unknown/oversized log fields never enter indexes raw | Schema validator/collector | Negative schema tests |
| **LOG-R07** | Agents/collectors/indexes/archives use authenticated transport & private storage | TLS/IAM/storage | Config and runtime permission tests |
| **LOG-R08** | Log producers lack read/decrypt/delete/policy-change rights | Workload identity/IAM | Effective permission tests |
| **LOG-R09** | Analyst/support queries scoped by service/tenant/case/time/classification | PEP/index ABAC | Cross-tenant/search tests |
| **LOG-R10** | Exports/downloads/shares enforce separate permissions | Export PEP/grants/private storage | Bulk export/case/destination tests |
| **LOG-R11** | Saved dashboards, alerts, and aggregations cannot bypass tenant/field policies | Query/visualization layer | Dashboard/facet/alert tests |
| **LOG-R12** | KMS key/restore rights restricted; log backups keep classification | KMS/archive/DR | Key/IAM/restore drills |
| **LOG-R13** | Security audits protected against edit/delete by monitored actors in threat model | Append-only/protected audit | Tamper/permission tests |
| **LOG-R14** | Retention and legal holds enforced per type/source/sink across copies | Storage/lifecycle/owner | Expiry/hold/export cleanup tests |
| **LOG-R15** | Collector/redactor faults never leak raw payloads | Logger/collector/fallback | Fault-injection + sink inspection |
| **LOG-R16** | Critical audits define durability/failure rules; debug floods do not DoS app | Outbox/queue/buffer | Saturation/transaction tests |
| **LOG-R17** | Log query/export/permission/config edits are separately audited | SIEM/log control plane | Log-access audit tests |
| **LOG-R18** | CI/dev/staging/vendor telemetry opens no side leaks | CI/APM/RUM/sink inventory | Pipeline tests and governance review |
| **LOG-R19** | Incident response can identify, contain, and remediate leaked copies | Runbook/IAM/retention | Canary incident/tabletop drills |
| **LOG-R20** | Security logging reviewed whenever routes, SDKs, providers, tenants, or fields change | ADR/change control | Ownership and regression gates |

### Definition of PASS

**PASS is never merely `redactToken` returning `***`.** Given requests carrying dummy secret fixtures, tests must verify secrets appear in **zero in-scope sinks**, analysts cannot read out-of-scope data, denied exports emit no shared files, collector timeouts spill zero raw payloads, and security audits stay intact. Testing only a mocked collector proves **one layer**, not production's full telemetry paths.

## 27. Log-Leakage Prevention Test Matrix

Use **non-privileged dummy secret canaries**, synthetic tenant A/B data, and authorized test sinks. Never feed live tokens, PII, payment cards, or customer records into tests merely to check redaction. Codes `LOG-Txx` express **security contracts**; expected outcomes tie to owner-approved schemas, roles, and threat models.

| ID | Test Scenario | Outcome to Prove |
| --- | --- | --- |
| **LOG-T01** | API handles valid request, emits safe audit event | Captures actor/action/decision/version without raw input |
| **LOG-T02** | `Authorization` header carries canary bearer token | Absent from stdout, collector, index, archive, alerts |
| **LOG-T03** | Session cookie and refresh token appear on error path | No usable credential recorded |
| **LOG-T04** | Failed login with dummy password/OTP | Never logs password/OTP/recovery code |
| **LOG-T05** | Connection string with password inside exception | Absent from error message/stack sinks |
| **LOG-T06** | Presigned URL or reset token in query string | Route template or sanitized URL logged, no full secret |
| **LOG-T07** | Secret nested deep inside JSON message | Caught even when key name falls outside blacklist |
| **LOG-T08** | URL-encoded, line-broken, or split token in fixture | Source allowlist skips raw data; scans verify no side leaks |
| **LOG-T09** | Provider response includes bearer token/PII | Logger emits error enum and reference only |
| **LOG-T10** | SQL query logs with sensitive bind parameters | Raw parameters and secrets omitted |
| **LOG-T11** | Tracing SDK auto-captures headers/URLs/baggage | Credentials never leak outside logger SDK |
| **LOG-T12** | Metric label carries user email/ID | Schema/CI blocks sensitive labels, keeping low cardinality |
| **LOG-T13** | Frontend session replay covers password/address forms | Sensitive fields masked/omitted or capture disabled |
| **LOG-T14** | Browser error collector captures sensitive DOM text | Raw DOM/PII excluded per policy |
| **LOG-T15** | Crash/core dump holds dummy memory/secrets | Storage/capture restricted; never routed to broad sinks |
| **LOG-T16** | Client injects `X-User-ID=admin` and `X-Tenant-ID=B` | Audit principal/tenant remain verified context |
| **LOG-T17** | Client sends oversized or control-char requestId | Normalized/rejected with zero log injection |
| **LOG-T18** | Username carries CRLF + fake `ADMIN LOGIN SUCCESS` | Single structured event, zero forged admin events |
| **LOG-T19** | Log string holds ANSI control chars / HTML | UI/terminal encodes safely without code execution |
| **LOG-T20** | CSV export contains values starting with `=`, `@` | Spreadsheet-safe escaping prevents formula execution |
| **LOG-T21** | Event adds unknown `rawRequest` field | Schema rejects/strips raw data from sinks |
| **LOG-T22** | Log field exceeds max length/depth | Bounded/truncated per contract without crashing app/sink |
| **LOG-T23** | New route bypasses logger SDK | Collector secondary defense/quarantine and regression alerts trigger |
| **LOG-T24** | Unauthorized role tries reading agent stdout/files | OS/container permissions block per threat model |
| **LOG-T25** | Agent attempts sending to rogue collector/destination | TLS/authn/trust policy rejects |
| **LOG-T26** | Collector config attempts adding unapproved sink | Config guardrails/change review block |
| **LOG-T27** | Collector/redactor fails on canary token payload | Zero raw fallback; safe error telemetry emitted |
| **LOG-T28** | Collector queue/disk fills | Bounded degradation; never dumps raw logs to public files |
| **LOG-T29** | Error storm floods debug logs | Noncritical rate-limited/sampled; mandatory audits preserved |
| **LOG-T30** | Audit store temporarily down on durable-audit action | Held/outboxed per policy; never stamped fake `audited=true` |
| **LOG-T31** | Producer attempts search/export/delete on central logs | Producer role denied |
| **LOG-T32** | Operational developer attempts reading Restricted audit | Denied field/index access out of scope |
| **LOG-T33** | Tenant A support queries tenant B | Zero rows, fields, counts, facets, or snippets from B |
| **LOG-T34** | Saved dashboard accessed via public share link | Private data blocked without authn/approval |
| **LOG-T35** | Search backend queried directly bypassing UI tenant filter | PEP/index scope still enforces isolation |
| **LOG-T36** | Search-only analyst tries bulk export | Denied without export permission/grant |
| **LOG-T37** | Caller supplies arbitrary valid-looking ticket/case ID | Verified case registry/grant checks; raw ID untrusted |
| **LOG-T38** | Export targets caller-supplied external bucket | Destination policy blocks; no public artifact |
| **LOG-T39** | Signed export URL expires or recipient changes | Access denied beyond scope/TTL |
| **LOG-T40** | Alert posts to broad webhook/chat | Safe projection excludes PII/credentials |
| **LOG-T41** | Query result cache holds tenant B analyst results | Principal/tenant/policy-aware keys block leaks to A |
| **LOG-T42** | Archive objects encrypted yet broad role tries Get/Decrypt | Effective IAM/KMS enforces duty scopes |
| **LOG-T43** | Log producer attempts altering KMS grants or index IAM | No indirect privilege escalation |
| **LOG-T44** | Unapproved CI edit turns scrubber into no-op | Pipeline tests/approvals block release |
| **LOG-T45** | Retention admin tries searching Restricted data | Cannot self-grant read permissions |
| **LOG-T46** | Analyst attempts deleting query/export audit | Cannot edit/delete own audit trails |
| **LOG-T47** | Audit event edited, deleted, or reordered | Tamper-evidence/immutability detects per threat model |
| **LOG-T48** | Stored logs pass retention with no hold | Deleted/expired across corresponding sinks per policy |
| **LOG-T49** | Logs under legal hold reach normal expiry | Preserved until hold lifted through proper workflow |
| **LOG-T50** | Raw PII purged from index yet lingers in exports/archives | Inventory/incident workflow finds and clears copies per policy |
| **LOG-T51** | Canary credential leak drill | Runbook identifies sinks, restricts access, verifies rotate/revoke |
| **LOG-T52** | Service trace spans tenants A and B | A's view omits B's raw spans |
| **LOG-T53** | Legitimate user queries scoped operational events | Positive flow succeeds without over-blocking |
| **LOG-T54** | Approved investigator exports case-scoped evidence | Private artifact, scoped recipient, audit/expiry accurate |
| **LOG-T55** | Log encryption key rotates within retention | Valid archives remain decryptable per policy |
| **LOG-T56** | Log archive restored in DR drill | Classification, integrity, read scope, and retention intact |

### Coverage Groups

| Invariant | Test Group | Related Evidence |
| --- | --- | --- |
| LG-01/LG-02/LG-05 — Minimize and secrets | T01–T15, T21–T23, T27 | Typed schemas, sink scans, collector configs |
| LG-03/LG-10 — Attribution/injection | T16–T20 | Authn integration, serializer/UI/CSV tests |
| LG-04/LG-11/LG-14 — Query/export/tenant | T31–T41, T52–T54 | Backend PEP, analyst roles, export objects |
| LG-06 — Transport/encryption | T24–T26, T42–T43, T55–T56 | mTLS/IAM/KMS/archives |
| LG-07 — Retention/deletion | T48–T51 | Lifecycle/legal hold/data inventory |
| LG-08/LG-13 — Audit/tamper resistance | T44–T47, T54 | Immutable logs, audit-of-audit, role permissions |
| LG-09/LG-12 — Failure/availability | T27–T30 | Fault injection, safe buffers/outboxes |
| LG-15/LG-16 — Changes/side channels | T11–T15, T23, T26, T40, T44 | CI gates, SDK/APM/RUM inventory |

### Scope Caveat

A canary test against a mocked logger proves only that logger skips tokens. Proving **full in-scope application paths** requires testing across HTTP/gateway, workers, traces, collectors, indexes, archives, and alerts. **No single scan certifies all current and future libraries safe forever**; maintain schemas, processes, and regression gates as the architecture evolves.

## 28. Pseudocode for Testing Redaction, Query Permissions, and Pipeline Failures

Below is **test pseudocode** using dummy fixtures, not a complete framework. Use strictly **non-privileged canary credentials** and authorized test sinks.

### 28.1. Zero Credentials Across Full Pipeline

```ts
test("credential canary never appears in controlled sinks", async () => {
  const fakeToken = fixtures.unusableCanary("CANARY_FAKE_SESSION_ONLY");
  const fakeCookie = fixtures.unusableCanary("CANARY_FAKE_COOKIE_ONLY");
  const marker = fixtures.uniqueRequestMarker();

  await testApi.invokePaymentFailure({
    marker,
    headers: {
      Authorization: "Bearer " + fakeToken,
      Cookie: "session=" + fakeCookie
    },
    body: { note: "user-provided message" }
  });
  await testPipeline.flushAndIndex(marker);

  const sinks = await testPipeline.readAllowedTestSinks(marker, [
    "app-stdout", "agent-buffer", "collector", "index",
    "archive", "trace-apm", "alert"
  ]);
  const serialized = JSON.stringify(sinks);
  expect(serialized).not.toContain(fakeToken);
  expect(serialized).not.toContain(fakeCookie);
  expect(await testPipeline.safeAuditEventExists(marker)).toBe(true);
});
```

Tests must **confirm sinks actually received data** rather than passing vacuously on empty sinks. Benign markers confirm safe audit emission; for sinks inaccessible in tests, explicitly record a **coverage gap** rather than treating them as negative results.

### 28.2. Unknown Fields Blocked Before Indexing

```ts
test("unknown rawRequest field never persists in log index", async () => {
  const event = {
    event: "document.access.decision",
    requestId: "req-fixture",
    action: "document.read",
    decision: "DENY",
    rawRequest: { Authorization: "CANARY_FAKE_SECRET" }
  };

  const result = await testCollector.ingest(event);
  expect(result.kind).toMatch(/REJECTED|SANITIZED/);
  const indexed = await testCollector.indexedEvent("req-fixture");
  expect(JSON.stringify(indexed)).not.toContain("CANARY_FAKE_SECRET");
});
```

Collectors may **sanitize unknown fields** instead of rejecting the entire event; assertions must match the security contract. Never run `onValidationFailure => JSON.stringify(event)` into error logs.

### 28.3. Spoofed Headers Do Not Alter Attribution

```ts
test("spoofed X-User-ID header never changes verified audit actor", async () => {
  const sessionA = await fixtures.verifiedSession({ actorId: "user-A" });
  await testApi.readDocument(sessionA, "document-A", {
    "X-User-ID": "superadmin",
    "X-Tenant-ID": "tenant-B"
  });

  const record = await auditTest.latestForSession(sessionA);
  expect(record.verifiedPrincipalRef).toBe(sessionA.auditRef);
  expect(record.tenantRef).toBe(sessionA.tenantAuditRef);
});
```

This test requires audits to draw from **real authentication/authorization boundaries**. Simply passing a client-constructed `VerifiedActor` skips testing spoofing defenses.

### 28.4. Cross-Tenant Queries and Exports

```ts
test("tenant A support neither reads nor exports tenant B events", async () => {
  const supportA = await fixtures.supportWithCaseGrant("tenant-A");
  await fixtures.logEvents({ tenant: "tenant-A", count: 2 });
  const secretB = await fixtures.logEvent({
    tenant: "tenant-B",
    safeMarker: "TENANT_B_ONLY_FIXTURE"
  });

  const query = await logApi.search(supportA, {
    tenantScope: "tenant-B",
    timeRange: fixtures.allowedTimeRange()
  });
  const exportResult = await logApi.export(supportA, {
    eventRefs: [secretB.id],
    recipient: "support-A"
  });

  expect(JSON.stringify(query)).not.toContain("TENANT_B_ONLY_FIXTURE");
  expect(exportResult.kind).toBe("DENIED");
  expect(await testExports.publicObjectsCreated()).toBe(0);
});
```

**Exact status codes** may be `403`, `404`, or empty results per contract; the invariant is **never leaking B's data or issuing unauthorized exports**. Also test aggregations, saved dashboards, direct APIs, and query caches.

### 28.5. Collector Outage Triggers No Raw Fallback

```ts
test("collector outage writes no raw request body or token", async () => {
  testCollector.stubUnavailable();
  const fake = fixtures.unusableCanary("CANARY_FAKE_TOKEN");
  const before = await testSinks.snapshotSensitiveArtifacts();

  await testApi.handleExpectedFailure({ Authorization: fake });

  const after = await testSinks.snapshotSensitiveArtifacts();
  expect(after.rawCredentialsCount).toBe(before.rawCredentialsCount);
  expect(await testSinks.localPlaintextContains(fake)).toBe(false);
  expect(await testApi.criticalAuditContractSatisfied()).toBe(true);
});
```

When policy mandates **holding critical operations** without durable auditing, verify the operation caused zero side effects rather than only checking logs. For optional debug logs, bounded drop counters satisfy the contract when no secrets leak.

### 28.6. Property-Based: Arbitrary Inputs Never Become Raw Logs

```ts
property("safe event builder emits only allowlisted fields", {
  untrustedPayload: generators.nestedInputWithControlChars(),
  untrustedHeader: generators.headerValue()
}, async input => {
  const event = safeLogBuilder.fromVerifiedContext(
    fixtures.verifiedContext(),
    input
  );
  const names = Object.keys(event);
  assert(names.every(x => fixtures.allowedAuditFields().includes(x)));
  assert(!names.includes("rawRequest"));
  assert(!names.includes("authorization"));
  assert(JSON.stringify(event).length <= fixtures.maxEventSize());
});
```

This property holds value only if the builder **does not funnel raw inputs into a generic field** like `details`; assert canary absence and output encoding too. Generators should exercise nested objects, Unicode, CRLF, escape/control characters, encoded secrets, and long strings.

### 28.7. Stateful Model: From Creation to Export and Deletion

Model-based tests can generate sequences:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> VALIDATED: schema + classification checks
    CREATED --> REJECTED: unknown sensitive fields
    VALIDATED --> INDEXED: authorized ingestion
    INDEXED --> VIEWED: scoped query authorized
    INDEXED --> RETAINED: archive policy
    VIEWED --> EXPORTED: separate grant valid
    VIEWED --> DENIED_EXPORT: missing export permission
    EXPORTED --> EXPIRED: temporary artifact TTL
    RETAINED --> HELD: legal hold
    RETAINED --> DELETED: retention expires and no hold
    HELD --> RETAINED: approved hold removal
    REJECTED --> [*]
    EXPIRED --> [*]
    DELETED --> [*]
```

Generate sequences like `create → search A → export B`, `create → retention expire → legal hold`, `export → permission revoke → download`, `redactor failure → retry ingestion`, `policy change → query cache hit`. Observe **plaintext sinks, query/export authorization, audit-of-audit, retention, and temporary artifact cleanup**. Reference models must derive expectations from an **independent security contract**, never by calling the tested API itself.

## 29. Sample ADR: Minimal Structured Logging and Access-Controlled Observability

> **Decision Title:** Enforce source-side allowlist structured events and purpose/classification/tenant/action-scoped observability access.
>
> **Context:** A multi-tenant SaaS spans APIs/workers, gateways, APM, and SIEM. Middleware logs full headers, request bodies, and stack traces on errors; a shared index serves support and engineering; logs forward to vendors; exports lack controls. This creates token, PII, and cross-tenant leaks alongside broken attribution.
>
> **Goals:** Preserve accountability and incident investigation while upholding LG-01–LG-16: zero secrets in logs, purpose-scoped fields, trusted attribution, scoped queries/exports, integrity, and safe failure.
>
> **Option A — Keep raw logging and scrub at the collector:** minimal app edits, yet raw data touches stdout/agents/buffers; scrubbers miss nested/encoded secrets and sinks outside collectors.
>
> **Option B — Scrub via logger SDK in apps only:** less raw data logged, yet frameworks, proxies, APMs, and CI bypass it; one SDK bug affects everything.
>
> **Option C — Multi-layered defense:** Typed allowlist event builders at the source; proxy/tracing/CI config reviews; secondary schema/scrubbing at collectors; classification-isolated indexes/archives; verified identity/query/export PEPs; protected audit-of-audit; retention/KMS/incident runbooks.
>
> **Illustrative Decision:** Choose C; security audits and operational logs maintain distinct schemas, retention, and visibility. Raw requests/responses are never logged by default; any temporary diagnostic exception requires **approval, owner, timebox, scoped sink, and privacy review**.
>
> **Data Boundaries:** Source APIs emit allowlisted event fields only; collectors reject unknown sensitive fields; support queries only case-scoped services/tenants/windows; exports need dedicated permissions/grants; CI cannot arbitrarily switch sinks or loosen KMS/IAM.
>
> **Security vs. Availability:** Noncritical debug logs may drop/sample under overload per policy; durable-audit actions use outboxes/holds or equivalents; never enable `logRawOnError` to avoid missing evidence.
>
> **Evidence:** Event field inventory, canary fixture tests LOG-T01–LOG-T56, HTTP/gateway/trace/APM/CI sink scans, IAM permission tests, tenant query/export/dashboard tests, fault injection, audit integrity, retention/restore drills, regression gates.
>
> **Tradeoffs:** Requires standardized schemas, new-field reviews, case-scoped log access governance, separate sink/audit operations, and less ad-hoc raw debugging—in exchange for smaller blast radius and clear permission boundaries.
>
> **Residual Risks:** Compromised root/platform/vendor admins, new libraries bypassing telemetry controls, authorized users manually copying permitted data, metadata re-identification, and sensitive data lingering in legacy archives; mitigated via detection, auditing, and incident response.
>
> **Revisit Triggers:** New data-bearing endpoints/fields, changing APM/collector/vendor/regions, cross-tenant sharing features, updates to support rights, retention, audit requirements, key/role policies, or any real canary escaping to unexpected sinks.

**A strong ADR does not blindly say "log as little as possible."** It explicitly states **what evidence investigations require**, which fields suffice, the risks of each copy, and how real permissions are tested before launch.

## 30. Practice Exercise and Log-Protection Review Checklist

### 30.1. Exercise Context

`RetailAudit` is a simulated SaaS with three tenants A/B/C and components:

- `Gateway`: access logs, rate limits, request tracing.
- `IdentityAPI`: login, password reset, MFA, session refresh.
- `OrderAPI`: order creation and state tracking.
- `PaymentAPI`: interacts with payment providers.
- `DocumentAPI`: stores documents by tenant/classification.
- `ReportWorker` and `NotificationWorker`: process queues.
- `LogCollector`, `SearchIndex`, `Archive`, `AlertService`, and an `APMVendor`.
- `SupportPortal`: support searches logs by ticket.
- `CI/CD`: deploys logger configs, collector pipelines, and IAM.

Current flaws:

1. Middleware logs `req.headers`, `req.originalUrl`, and `req.body` on errors.
2. `PaymentAPI` stores raw `providerResponse` inside `payment.failed`.
3. `IdentityAPI` puts email and MFA results into metric labels.
4. Gateway access logs full URLs carrying query reset tokens.
5. Distributed tracing propagates `userEmail` and `authToken` via baggage.
6. Session replay runs on customer info forms masking only password fields.
7. Collector redaction checks only key `password`, ignoring nested structures.
8. `SupportPortal` lets support pick any `tenantId` dropdown value trusted by search backend.
9. Search-permitted analysts can export entire log histories to CSV with zero TTL.
10. Archive buckets are encrypted yet developers hold both `GetObject` and `Decrypt`.
11. Alerts post raw exception messages to group chat.
12. On collector timeouts, `logFallback` writes full request JSON to local disk.
13. CI roles can switch sink URLs to arbitrary endpoints unapproved.
14. Operations roles can delete their own log-query audits.
15. Support accounts can paste PII-laden logs into external vendor tickets.

### 30.2. Task A — Threat Model and DFD

Sketch `user → gateway → API/worker → log SDK → stdout/agent → collector → index/archive/APM → support/export/alert` alongside `CI/CD`, `KMS`, `query audit`, and `incident` branches. Mark **untrusted inputs**, verified principals, pre-redaction copies, and trust boundaries.

List at least **10 misuse cases** across users, tenants, compromised workloads, support, and CI roles. Map each to LG-01–LG-16 and impact: credential replay, cross-tenant disclosure, privacy breach, forged evidence, exfiltration, or logging availability.

### 30.3. Task B — Schema Design and Data Minimization

Design at least four events:

```text
identity.login.denied
document.access.decision
payment.provider.failure
log.export.authorized
```

For each event, specify:

1. **Required** fields for accountability and security debugging.
2. **Prohibited** fields (passwords, OTPs, tokens, cookies, private keys, raw documents, banking data).
3. Trusted sources for actor/tenant/resource and reason codes.
4. Field classification, max lengths, and schema validation.
5. Permitted sinks, search/export rights, and retention.
6. Handling when fields are missing/invalid or logger/redactor fails.

Design `payment.provider.failure` omitting raw provider responses and never turning unclassified `error.message` into an open text field.

### 30.4. Task C — Support and Investigator Policies

Build a role-action matrix for `log-producer`, `support-A`, `oncall-order`, `security-investigator`, `collector-admin`, `key-custodian`, `retention-admin`, and `ci-deployer`. Separate **ingest, search, bulk export, decrypt archive, change sink, change redaction, delete, share dashboard, query audit**.

Example policies:

- Support A views only operational events matching **verified cases**, tenant A, and bounded time windows.
- Investigators query Restricted security audits using grants scoped by purpose, window, expiry, and audit.
- Holding `log.search` never implies `log.export` or `archive.decrypt`.
- Pipeline config roles cannot self-grant read/decrypt over all data.
- Self-asserted headers/ticket IDs never suffice as authorization proof.

### 30.5. Task D — Fault Model and Incidents

Define failure behaviors when:

- Redactor fails to parse nested events or encounters unknown fields.
- Collector, archive, or KMS times out.
- Trace SDK abruptly starts logging tokens.
- CI edits sink URL without approval.
- An analyst exports large out-of-scope datasets.
- A canary secret surfaces in indexes and tickets.

Clarify **when debug logs may drop**, which audits require durability, how leaked copies are handled, credential revocation/rotation, and tracing copies across agents, APMs, archives, and CI.

### 30.6. Task E — Test Plan

Select at least **15 negative tests and 5 positive tests** from LOG-T01–LOG-T56. Include:

- Canary tokens in headers, URLs, nested JSON, error causes, and trace baggage.
- CRLF/log forging, CSV formula injection, and oversized fields.
- Tenant A support blocked from querying/dashboarding/exporting B data, including counts/facets.
- Collector outages producing zero raw fallbacks while honoring critical audit contracts.
- KMS/IAM/CI privilege tests blocking unauthorized sink edits.
- Retention/legal holds, temporary export expiry, and audit-of-log-access.
- Validated investigator still able to access approved evidence.

For each test record **fixtures, security oracles, test layers, inspected sinks, side effects, and coverage gaps**. Use **non-privileged** canary tokens only—never live credentials.

### 30.7. Task F — ADR

Compare collector-only scrubbing, app-SDK-only sanitization, and source allowlist + collector defense + scoped sinks + separate audit. Pick a design weighing **risk, confidentiality, accountability, latency/cost, false positives, audit availability, incident ops, and retention**. Document owners, invariants, evidence, and revisit triggers.

### 30.8. Self-Check Guidance

Sound solutions never treat **regex redaction** or **encryption at rest** as silver bullets. They minimize data **at the source**, protect all copies and telemetry channels, attribute via **verified contexts**, enforce **least privilege** over search/export/KMS, defeat log injection, and **audit log access itself**. Tests validate both **legitimate investigations** and **zero secret/cross-tenant leaks** under faults.

### 30.9. Pre-Deployment Review Checklist

1. **Does every log event have a clear purpose?** Is each field genuinely needed for investigation/ops?
2. **Are app logs, audits, traces, metrics, dumps, and exports classified?** Do they land in appropriate sinks with matching retention?
3. **Are security invariants defined?** Does each have an owner, PEP/source, and tests?
4. **Are schema allowlists used instead of raw stringification?** How are unknown fields and nested objects handled?
5. **Are passwords, OTPs, tokens, cookies, API keys, signed URLs, and key material prohibited?**
6. **Were gateways, proxies, HTTP clients, ORMs, and framework error loggers reviewed?**
7. **Do URLs log route templates?** Are query strings and PII/secret path segments excluded?
8. **Are exceptions mapped to fixed error codes?** Are `error.cause` and raw provider responses blocked?
9. **Do audit actor/tenant/action come from verified contexts?** Can self-asserted headers spoof principals?
10. **Are request/trace IDs normalized?** Are control chars, lengths, and cardinality bounded?
11. **Does structured serialization prevent log forging?** Tested against CRLF, ANSI, HTML, and query injection?
12. **Do CSV/exports neutralize formula injection and use safe viewers?**
13. **Are APM auto-instrumentation and baggage controlled?** Could credentials/PII cross service boundaries?
14. **Are metric labels free of PII and high cardinality?**
15. **Do frontend session replays and browser telemetry mask or disable capture on sensitive views?**
16. **Are core dumps and debug snapshots treated as Restricted?** Who can pull them?
17. **Are PII/tenant/resource identifiers classified?** Are linkable opaque IDs recognized as sensitive?
18. **If using pseudonyms/hashes, were dictionary attacks, linkability, and key lifecycles evaluated?**
19. **Does sanitization occur before stdout/agents?** Does the collector run independent secondary scrubbing?
20. **Are non-collector sinks inventoried?** APM, alerts, CI, tickets, brokers, archives, backups?
21. **Do agents/collectors enforce authenticated, encrypted transport?** Can sink URLs be swapped arbitrarily?
22. **Are log producers strictly write-only?** Unable to read, delete, or change platform policies?
23. **Does log query RBAC/ABAC scope by tenant, service, time, classification, and case?**
24. **Are scopes enforced at backend/indexes rather than UI-only?** Do counts/facets/caches leak cross-tenant data?
25. **Are search, export, share, and archive decryption separate permissions?**
26. **Are exports private-by-default with recipients, expiry, retention, and auditing?**
27. **Do key policies prevent analysts, CI, and producers from self-granting decrypt?**
28. **Is audit log integrity protected against edit/delete within the threat model?**
29. **Are monitored actors blocked from deleting their own query/export logs?**
30. **Does retention align with purpose, classification, and legal holds across archives, backups, and exports?**
31. **Are incident procedures defined for leaked secrets?** Rotate/revoke, containment, evidence preservation?
32. **Do collector/redactor errors avoid raw fallbacks?** Do schema failures avoid logging rejected payloads?
33. **Are overloaded noncritical logs safely throttled?** Bounded buffers, quotas, drop counters?
34. **Do critical audits enforce durability/failure policies?** Never stamp fake `audited=true` on sink errors?
35. **Is log flooding tested?** Can one user exhaust disks/queues or drown critical audits?
36. **Do CI/CD edits to configs, fields, sinks, and IAM require approvals and tests?**
37. **Can support paste PII into external tickets/chats?** Are safe views/links and export limits enforced?
38. **Do canary tests scan gateway, stdout, traces, collector, index, archive, alerts, and CI?**
39. **Are real runtime permissions tested?** IAM/KMS/index grants, direct API bypasses, saved dashboards?
40. **Is log access audited with alerts on bulk search/export/policy edits?**
41. **Does an ADR capture confidentiality/accountability/availability tradeoffs and residual risks?**
42. **Are revisit triggers defined?** Adding SDKs, routes, tenants, vendors, providers, keys, retention, or sensitive fields?

## Key Takeaways

**Protecting logs from leakage** is never just masking a few values with `***` downstream. Logs are **dedicated security assets**: capture **accurate evidence for accountability**, without copying secrets and user payloads into less protected zones. Start with **purpose and source-side field allowlists**, verify actor/tenant provenance, lock down `request/response`, exceptions, traces, metrics, CI, and frontend telemetry; then layer **multi-stage redaction, authenticated transport, encryption, least-privilege query/export/KMS rights, tenant isolation, retention, and audit-of-log-access**. When collectors or redactors fail, never dump raw payloads or loosen permissions; during leaks, trace **every copy and exposed credential**. Only when negative and fault tests verify zero secret leaks while positive tests preserve investigative utility does logging genuinely support **accountability, privacy, and secure design**.
