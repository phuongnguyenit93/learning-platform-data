# Determine Data Access: Identifying Accessed Data and Exposure Scope After an Injection Incident

## 1. The Problem to Solve: Which Data Was Actually Affected?

After discovering an **injection** vulnerability or signs of exploitation, the hardest question is not just "has the bug been patched?" but:

> **During the incident window, which datasets could the actor access, what operations were performed, what data was returned or transferred externally, and what currently remains unverifiable?**

**Determine data access** is the investigation, reconstruction, and assessment of **actual data access** during an incident. Its results guide containment, remediation, account/credential handling, notifications to relevant parties, legal/regulatory evaluations, and system hardening. It is neither an inventory of "every table the database user has SELECT rights on," nor concluding "no exfiltration evidence means zero leakage."

In the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, incidents can start when untrusted data is interpreted as SQL/NoSQL, OS commands, LDAP/XPath, templates, HTML/JavaScript, XML, prompt instructions, or another query language. Depending on parsers and process privileges, data may be:

- **Read server-side** without being returned to the client.
- **Returned in API responses** or exports.
- **Written into logs, caches, queues, or object storage** through secondary behavior.
- **Modified/deleted**, affecting integrity without necessarily involving exfiltration.
- **Sent externally** via webhooks, network callbacks, emails, or tool integrations.
- **Exposed to an unauthorized tenant/user** via browsers/GraphQL/search APIs.
- Only **potentially accessible**, because evidence is insufficient to confirm the outcome.

The investigation aims to separate these states accurately—neither exaggerating nor downplaying conclusions.

### Learning Objectives

After this lesson, the reader can:

1. Distinguish **reachable data**, **authorized capability**, **attempted query**, **executed access**, **returned data**, **observed disclosure**, **confirmed exfiltration**, and **unknown**.
2. Begin evidence preservation and containment without destroying logs, session state, or critical traces.
3. Build an incident timeline with timezones, clock skew, trace IDs, and timestamp reliability.
4. Trace source→parser→sink→data store→output for SQL/NoSQL/XSS/XXE/SSTI/command/prompt injection.
5. Use DB/service identity permissions, tenant scoping, query semantics, and data classification to estimate **maximum plausible exposure**.
6. Correlate application logs, DB audits, query/transaction telemetry, network flows, cloud audits, API gateways, CDNs, object storage, and queue workers.
7. Separate direct evidence, inferred evidence, and assumptions/missing data.
8. Assess record counts, data subjects, sensitive data classes, and affected identities/tenants without replicating real data in insecure locations.
9. Document confidence, "known," "possible," and "unknown" data scopes, and limitations from retention/log gaps.
10. Write reports usable by security, privacy, legal, the incident commander, and service owners; avoid making legal conclusions without evaluating applicable regulations.

## 2. Seven Distinct Levels of "Data Access"

The word "access" is easily misused. A helpful model:

| Level | Concept | Example | What can be concluded? |
| --- | --- | --- | --- |
| 0 | **In scope / reachable** | Table exists in the DB schema | Data may be architecturally relevant |
| 1 | **Permission/capability** | DB role has `SELECT` on table | Actor could use capability if gaining suitable context |
| 2 | **Attempted access** | Request/probe contains suspect input | Intent or attempt to probe; unknown if query hit DB |
| 3 | **Executed access** | DB audit logs successful statement execution | Engine ran operation; must check predicates/rows |
| 4 | **Data materialized** | Rows returned to app/worker memory | Data left engine; uncertain if it left the system |
| 5 | **Unauthorized disclosure observed** | API returns tenant B records to actor A | Data reached an unauthorized principal |
| 6 | **External exfiltration observed** | Controlled outbound trace has verified payload | Evidence shows data crossed a defined trust boundary |

**These levels do not necessarily form a linear chain.** XSS can display data inside an unauthorized user's browser without a DB query at that moment; a compromised worker can read object storage via cloud SDKs instead of SQL; a SQL `UPDATE` impacts integrity without reading rows into the app.

### 2.1. "Usable Privilege" Is Not "Used Privilege"

A DB role can read `customers`, `invoices`, and `sessions`. Proof that the role was exposed shows **potential access scope**, not that every table was queried. Check:
- Which sessions were actually used.
- Which source hosts/workloads.
- Which statements/actions ran.
- Which rows/data classes were involved.
- What network/output activity was logged.
- During which intervals evidence is missing.

### 2.2. "Query Succeeded" Does Not Equal "Actor Read Every Record"

A successful query may return 0 rows, return many rows to the server while the app serializes only 10, or return data into an export downloaded multiple times. Seeing only SQL success must never become "the actor downloaded the entire table." Separate **rows scanned**, **rows matched**, **rows returned to app**, **rows sent to client**, and **bytes transferred**.

### 2.3. "No Outbound Network Seen" Does Not Prove No Data Leak

Data can exit **in an HTTP response over an existing ingress connection**, through CDN logs, WebSockets, GraphQL subscriptions, allowlisted email providers, object storage, or tool adapters. A firewall blocking arbitrary outbound traffic does not prove data wasn't returned to an unauthorized user.

### 2.4. "Viewed" Must Name a Specific Subject

Recipients vary:
- HTTP client issuing the request.
- A test account, tenant, or service principal.
- Victim's browser.
- Internal worker.
- External partner API.
- Public log/object storage bucket.
- Unknown downstream consumer.

Specify **who received it and across which boundary**; the phrase "data was accessed" without a subject causes confusion.

## 3. Establish Definitions and Trust Boundaries at Investigation Start

### 3.1. Operational Terms

- **Affected asset:** service, worker, data store, browser flow, or third-party integration potentially involved.
- **Principal:** user, tenant, service account, DB login, cloud role, client certificate, or API token performing access.
- **Entry point:** endpoint, file import, queue message, saved filter, RAG document, email, or tool result.
- **Interpreter/sink:** point where data can become SQL/NoSQL, shell, template, XPath, XML/HTML, or tool instructions.
- **Data source:** table, view, API, object bucket, cache, search index, log store, or file.
- **Data recipient:** where data is materialized or displayed.
- **Exfiltration boundary:** boundary across which the organization forbids data crossing without authorization.
- **Evidence source:** a system recording events with its own metadata, retention, and trustworthiness.

### 3.2. Boundaries Can Be Data Permissions, Not Just Networks

Tenant A and tenant B may share one DB server, CIDR, or API endpoint. If A's request returns B's record, **cross-tenant disclosure** happens even with zero new outbound Internet connections. In incident response, map:
- Network boundaries.
- Principal/resource authorization.
- Tenant/data classification boundaries.
- Secrets/process execution privileges.
- Third-party processors and contractual data flows.

### 3.3. Do Not Equate a Vulnerability With an Exploited Incident

- **Vulnerability confirmed:** injection flaw exists or reproduces in a test environment.
- **Exposure confirmed:** affected build/config/route ran in production with a concrete attack surface.
- **Attempt observed:** requests/actions tried to trigger the flaw.
- **Exploitation confirmed:** evidence shows operations crossed boundaries causing out-of-policy effects.
- **Data impact confirmed:** evidence shows specific data was accessed/altered/disclosed as defined.
- **Unknown:** evidence is insufficient to confirm or rule out.

A flaw spotted via SAST/DAST today might have existed for ages without exploitation indicators; conversely, missing logs do not prove zero historical exploitation.

## 4. Safety and Priority: Protect Users, Evidence, and Systems

Before querying data or running investigative queries, teams should coordinate **incident commander, security/IR, service owner, SRE, data owner, and privacy/legal** per organizational policy.

**Parallel goals:**
1. Limit or close the open attack path.
2. Preserve volatile evidence.
3. Avoid causing further impact to systems or data.
4. Determine data/identity scope using verifiable methods.
5. Make operational and notification decisions grounded in actual certainty.

### 4.1. A Containment Action Can Also Destroy Evidence

Examples:
- Restarting pods loses memory/session state and part of ephemeral logs.
- Rotating credentials makes old tokens harder to trace if metadata wasn't saved first.
- Resetting database connection pools loses session/transaction IDs.
- Disabling WAF/gateways or changing log sampling drops traffic history.
- Deleting suspicious files erases timestamps, hashes, and provenance.
- Running bulk exports "to see what leaked" creates extra sensitive data copies.

**Containment may have to prioritize safety even at the cost of evidence**, especially during ongoing leakage. Record decisions, timestamps, approvers, and artifacts preservable pre/post-containment when safe and feasible; never delay stopping urgent attacks for forensic perfection.

### 4.2. Never Re-Exploit Production Yourself

Investigating data access does not require:
- Sending SQL/OS payloads that can read, delete, or alter real data.
- Accessing real cloud metadata credentials to test SSRF.
- Sending private data to external domains/collectors.
- Planting stored XSS waiting for real staff to open it.
- Running code inside a compromised host just to reproduce.

Use **isolated forensic copies**, query plan/permission analyses, synthetic records, instrumentation, or equivalent environments with approval. Intrusive forensic actions belong to dedicated IR workflows.

## 5. Initializing the Incident Record and Investigative Questions

An incident record may include:

```yaml
# Internal record illustration, not a file to create.
incident_id: INC-EXAMPLE-2026-42
status: investigating
suspected_vector: sql_injection
first_observed_at_utc: "2026-11-30T03:10:00Z"
last_observed_at_utc: null
affected_service: orders-api
artifact_version: build-example-42
assigned_roles:
  incident_commander: ir-lead
  application_owner: orders-team
  data_owner: data-platform
  privacy_legal: privacy-review
data_access_assessment: unknown
evidence_location: restricted-case-store
next_review: "2026-11-30T06:00:00Z"
```

**All IDs/times in examples are synthetic, not describing a real incident.** Production systems should use approved incident management platforms and retention/access controls.

### 5.1. Opening Questions

1. What vulnerability or indicator was detected? What is the evidence source?
2. Which build/version contains the flaw and where was it deployed?
3. Which routes/roles/tenants can reach the sink?
4. Earliest possible vs. first observed attack window?
5. Which data stores and credentials sit within the execution context?
6. Are there signs of suspicious requests, DB operations, exports, or callbacks?
7. Which audit logs currently survive, and what are their sampling/retention policies?
8. Are pending workers/queues/caches still processing data from that period?
9. Is there evidence data actually crossed authorization boundaries?
10. Which containment/notification decisions are constrained by unknowns?

### 5.2. Hypothesis Log

Do not collapse all hypotheses into one conclusion. Record:
- `H1`: Input affects SQL query structure.
- `H2`: Query reads rows outside the permitted tenant.
- `H3`: Those rows were serialized into HTTP responses.
- `H4`: Response crossed the trust boundary and reached the client.
- `H5`: Data was exported/replicated to an external processor.

Each hypothesis needs **evidence for**, **evidence against**, **open questions**, and an owner. `H2` may be confirmed while `H3`/`H4` remain unclear.

## 6. Timeline: Incident Time Is More Than One Request Timestamp

An investigation should separate milestones:

| Milestone | Meaning | How to verify |
| --- | --- | --- |
| Vulnerable code introduced | Start of possible exposure window | Commit/build history |
| First affected deployment | Endpoint actually ran vulnerable build | Deployment manifests/artifacts |
| First suspicious attempt | First attack probe seen in logs | Gateway/WAF/API events |
| First confirmed exploitation | Evidence of crossing the sink | Query/DOM/tool/worker traces |
| First data disclosure | Data returned out of privilege | Response/object/export evidence |
| Last observed malicious action | Last visible activity | Logs/correlation |
| Containment effective | Exploit path effectively blocked | Runtime verification |
| Vulnerability fixed | Artifact/config corrected | Patch, regression tests |
| Full rollout confirmed | No affected version remains active | Deployment/inventory |
| Monitoring complete | Post-containment heightened watch | Alert coverage |
| Assessment closed | Data access scope documented | IR approval/report |

### 6.1. Three Types of "Start Time"

- **Earliest possible exposure:** since when did the vulnerable build run publicly?
- **First observed suspicious event:** what is the earliest trace surviving in logs?
- **First confirmed impact:** what is the earliest event with confirmed data access/disclosure?

Do not use the first observed event to claim zero prior access if logs retain only 7 days or sampling is incomplete.

### 6.2. Syncing UTC, Offsets, and Clock Skew

Different sources may:
- Use local timezones vs. UTC.
- Log seconds vs. milliseconds.
- Store event creation time vs. ingestion time.
- Have clock skew.
- Timestamp at request start vs. response completion.
- Lag due to queues, buffering, or log pipelines.

When linking events, prefer normalized UTC and **time windows with uncertainty**, rather than matching exact timestamps if system clocks aren't synchronized.

### 6.3. Simulated Timeline Example

```text
03:10:00Z   HTTP request accepted at gateway
03:10:01Z   Application trace enters report resolver
03:10:01Z   Database statement completes
03:10:02Z   Response started, partial bytes recorded
03:10:03Z   Worker queue event emitted
03:12:14Z   Background export completed
03:12:15Z   Object storage GET event from another principal
03:20:00Z   Feature disabled; route returns safe error
```

This is not necessarily a real exploit chain; investigators must prove events genuinely belong to the **same request/job/actor**, not merely sit close in time.

## 7. Collecting and Preserving Evidence: Chain of Custody

An evidence preservation process should:
1. Identify source systems and log retention.
2. Snapshot or export via platform-approved mechanisms.
3. Keep **immutable originals** in a restricted evidence store.
4. Compute integrity digests and record source/collection time.
5. Separate originals from redacted working copies.
6. Restrict viewing/downloading personnel.
7. Log all processing, transformations, and queries in an investigation log.
8. Avoid editing source logs or production DBs directly.
9. Manage retention/deletion/legal holds per policy.
10. Protect secrets/PII and never spread evidence through public chats/tickets.

### 7.1. Sample Evidence Manifest

| Field | Example value | Why |
| --- | --- | --- |
| Evidence ID | `EV-014` | Links reports/hypotheses |
| Source | `api-gateway-prod-1` | Collection origin |
| Collection time | UTC timestamp | Chain of custody |
| Event time span | UTC start/end | Data coverage |
| Original format | JSONL, native audit export | Preserves schema |
| Integrity | SHA-256 digest | Detects copy alteration |
| Storage | Restricted evidence case store | Access control |
| Collector | Authorized role | Accountability |
| Transform | None / documented redaction | Separates evidence/raw |
| Known gaps | Sampling, missing shard | Prevents over-inference |
| Retention/hold | Policy reference | Compliance/legal process |

**SHA-256 verifies byte consistency; it does not prove logs were generated honestly or weren't modified prior to collection.** Inspect log protection, signing/immutability, and privileges of actors capable of altering evidence.

### 7.2. Store Requests/Responses at Minimum Needed Detail

If raw HTTP dumps hold tokens, cookies, PII, or customer data, copy them only when genuinely necessary and authorized. Instead, store:
- Route template, method, request ID.
- Pseudonymized authenticated principal ID.
- Response status, bytes sent, selected schema fields.
- DB operation ID/statement fingerprint.
- Object/export IDs.
- Secret-free indicator of payload class.

When originals must be captured, use a controlled evidence store; broadly shared reports should contain only normalized/redacted metadata.

### 7.3. Memory, Disk, and Volatile Traces

For suspected process compromise/RCE, volatile evidence can matter, yet memory/host imaging carries operational impact and separate authorization. Never dump process memory into tickets, as it can contain credentials/customer records. Hand off to the IR team per runbook and authority scope.

## 8. Mapping Evidence by Source and Proof Capability

| Evidence source | Can support | Typical limitations |
| --- | --- | --- |
| CDN/WAF | Request route/IP, rule, block/allow | Payloads may truncate; misses DB results |
| API gateway | Auth result, request ID, route, response bytes | Unknown actual rows/field names |
| Application logs | Principal, operation, errors, resource IDs | May lack bodies/responses; inconsistent log levels |
| Distributed tracing | Span correlation, downstream calls | Sampling, limited span attributes |
| Database audit | Logins, statements, object access | Does not always log returned rows/payloads |
| Database query stats | Statement fingerprints, counts/timings | Aggregates don't map per user/request |
| DB transaction/replication log | Changes and transaction IDs | Mostly writes; does not prove reads |
| Object storage access logs | GET/PUT/copy, object identity, principal | Does not confirm client viewed contents |
| Search/query engine audit | Queries/filters, indices, principals | Index/DSL may differ from primary DB |
| Service mesh/proxy/network flow | Destinations, bytes, protocols | Meaning of data unknown if encrypted |
| Identity provider | Login/token issuance/session changes | Token issuance does not equal data read |
| Queue/job logs | Async consumers and artifact IDs | Ordering/retention/retries |
| Browser telemetry | DOM sinks, client errors, runtime | Incomplete client coverage; privacy constraints |
| Email/webhook providers | Delivery events and recipients | Delivery status does not always verify reading |
| Cloud control-plane audit | Role/API actions | Data-plane logging may need separate enabling |
| Backups/snapshots | Historical state | Not an access history |

**Evidence sources complement one another.** An API gateway logging `200` and 50 KB response does not reveal whether those 50 KB held tenant B records; a DB audit logging `SELECT` does not prove the client received the result.

### 8.1. Logging Gaps and Negative Evidence

Before writing "none seen," ask:
- Was logging enabled at that time?
- Was there sampling or retention expiration?
- Were there exceptions/rollovers/drops?
- Did the actor hold permissions to delete/alter logs?
- Only one region/replica or all?
- Did traffic bypass via alternate ingress/proxies?
- Did background consumers fail to emit traces?
- Did CDN caches prevent hitting the app/DB?
- Was there client-side/browser data flow outside server logs?

Without adequate visibility, conclude **"no evidence observed in inspected sources"** with limitations—not "no access."

## 9. Correlation: Linking Request, Principal, Query, Result, and Output

Good investigations establish links:

```mermaid
flowchart LR
    A["Inbound request: request_id"] --> B["Auth principal / tenant"]
    B --> C["Application operation + trace_id"]
    C --> D["DB session / query execution ID"]
    D --> E["Rows / object IDs / response creation"]
    E --> F["HTTP response / object export / job"]
    F --> G["Recipient / destination / delivery"]
    H["Evidence confidence and gaps"] --- D
    H --- G
```

Complicating scenarios:
- Multiple requests sharing a DB connection pool.
- One HTTP request generating many SQL statements.
- Async workers processing events minutes later.
- Response caches serving data without querying the DB.
- DB sessions reused across multiple tenant users.
- Retries producing duplicate events.
- Batch exports merging multiple requests into one file.

Therefore **matching time + IP** rarely suffices for causal linking. Use **request/trace/span IDs, authenticated identities, resource IDs, job/event IDs, DB `application_name`/session metadata, and artifact IDs** where available.

### 9.1. IP Addresses Are Not Unique Users

Client IPs can represent NAT/CDN/proxies or corporate networks. Client-sent `X-Forwarded-For` headers are untrustworthy unless controlled by reverse proxies. Identity correlation must rest on verified auth/sessions and trusted ingress logs; avoid inferring "same IP = same actor."

### 9.2. Session ID Is Not Automatically One Person's Action

A stolen token or service credential can be used by another actor. Record **credential identity and anomalous usage**, without automatically concluding the legitimate account owner performed the activity.

### 9.3. Sampling Breaks Links

If tracing samples only 1% of requests, DB audits may show events with no app spans. Never treat missing traces as proof a request never existed. Check sampling policies active at incident time and rely on unsampled logging systems.

## 10. Determining Code/Version and Privileges at Incident Time

A current hotfix does not represent older build behavior. Determine:

1. Vulnerable source commit and deployed binary/container digest.
2. Feature flags/configs at event time.
3. Framework/driver/parser versions affecting syntax/binding.
4. Authorization middleware/tenant rules at that time.
5. DB schemas, views, grants, row-level security.
6. Secrets/roles bound to affected workloads.
7. Network egress/ingress policies.
8. Sidecar/proxy/gateway behavior.
9. Worker jobs/cron scripts calling the same helper.
10. Server replicas/regions/blue-green deployments running concurrently.

### 10.1. Effective DB Role Permissions Differ From Just Checking Current GRANTs

Access scope can be shaped by:
- Role inheritance/membership.
- Default privileges and schema grants.
- Views and stored routines.
- `SECURITY DEFINER`/owner rights.
- Row-level security policies.
- Triggers/extensions/functions.
- Temporary tables or federation.
- Session settings and search paths.
- DB version and configuration.
- Cloud IAM delegation for DB integrations.

Determine **effective capabilities at incident time**, rather than inferring from grants tightened post-containment.

### 10.2. Applications May Impose Further Limits

A DB role might `SELECT` all customers, while the app only serializes `id` and `display_name`, or 100 rows/page. That narrows scope **if proven** on the vulnerable code path; do not rely on assumptions from normal logic when injection can bypass filters/projections.

### 10.3. One Service Can Hold Multiple Identities

API workers, export schedulers, batch importers, and read replicas may use different DB users/cloud roles. When an actor triggers a background job, the **worker's** privileges can matter more than the inbound API's. Map the entire delegated data access path.

## 11. Data Inventory and Classification: "Which Data" Needs a Catalog

When SQLi touches `accounts`, knowing the table name isn't enough. Classify:
- Public data.
- Tenant-private business data.
- Personal data/PII.
- Credentials/session secrets.
- Financial/payment-related data.
- Health/sensitive data if present.
- Authentication/authorization metadata.
- Internal business/confidential data.
- Regulatory/contractually restricted data.
- Derived analytics or search indexes holding copies.

### 11.1. Forms of Data

| Form | Example | What to verify |
| --- | --- | --- |
| Primary rows | `customers`, `orders` | Record IDs, tenant, columns |
| Views | `customer_summary` | Joins/source tables, masking |
| Materialized views | BI snapshots | Snapshot age, hidden fields |
| Search indexes | Index documents | Index permissions/projections |
| Object storage | Exports, attachments | Object keys, read logs, share links |
| Caches | Session/query caches | Key isolation, TTL, persisted state |
| Logs | Raw requests/errors | Were secrets/PII written? |
| Queue messages | Payload-bearing jobs | Producers, consumers, retention |
| Backups | Historical snapshots | Did actor have read/download capability? |
| Third-party processors | Email/analytics/payments | External data flows and contracts |

### 11.2. Do Not Count the Same Record Multiple Times

One customer may appear in tables, search indexes, and CSV exports. When calculating "affected individuals/customers," **deduplicate by a defined identity** and document the method; when deduplication isn't possible without inspecting more PII, report bounded counts/ranges and assumptions.

### 11.3. Sensitive Columns Differ From Sensitive Records

A query returning `id` and `status` is not equivalent to returning `password_hash` or `api_token`. When query projection evidence exists, separate **fields accessed/returned**. If projection is unknown, state uncertainty instead of assuming all columns were returned.

## 12. Analyzing SQL Injection: Executed Queries and Materialized Data

A suspect request:

```text
GET /api/orders?status=<untrusted>
  -> route
  -> repository
  -> SQL driver
  -> database
  -> serializer
  -> HTTP response
```

Determine:
- Code line building the query.
- Bound values vs. concatenated query text?
- On which DB session did the statement run?
- Which credentials/grants applied?
- Actual query text/AST/predicates/projections/joins?
- Which DB objects were involved?
- Were rows returned, and how many?
- Which fields did the app filter/serialize?
- What were response bytes/statuses to the client?
- Were there alternate data flows (exports/workers/logs)?

### 12.1. Illustration to Distinguish Query Structure

Wrong:

```python
# DO NOT DO: untrusted value concatenated into SQL source.
sql = "SELECT id, email FROM users WHERE email = '" + email + "'"
rows = conn.execute(sql).fetchall()
```

Safer, SQLite illustration:

```python
rows = conn.execute(
    "SELECT id, email FROM users WHERE email = ?",
    (email,),
).fetchall()
```

Incidents belong to the **vulnerable build**; to assess historical data access, examine evidence/query behavior from that time. Running a patched build and seeing clean binding **does not prove** past requests were safe.

### 12.2. Cases That Cannot Be Inferred From Query Logs

- DB audit logs only normalized SQL fingerprints without bound values.
- DB logs statement success without result rows.
- Query hits a view pulling data from multiple underlying tables.
- Query scans many rows to aggregate yet returns one total.
- Query has `LIMIT` while the app retries/paginates repeatedly.
- Stored procedure runs dynamic SQL with high privileges.
- App serves cached results without issuing a new DB query.
- Streaming response breaks mid-way.
- Driver fetches partial results before client disconnects.

Write **narrow conclusions matched to provable evidence**, never inferring a full dump from one database event.

### 12.3. Rows Scanned Differ From Rows Returned

A `COUNT(*)` query can scan millions of rows yet return one integer. That may leak aggregate info, but does not equal the actor receiving row lists. Conversely, a `SELECT` returning 5,000 rows might hit pagination/proxy byte caps; determine **how many rows were materialized and serialized**.

### 12.4. Read Replicas and Pooled Connections

An API may read from replicas or BI databases. Primary DB query logs alone are insufficient. Pooling causes one DB session ID to serve many app requests; application-side correlation is needed to avoid misattributing users/tenants.

## 13. NoSQL, Search DSLs, and GraphQL: Data Access Is Not Only SQL Logs

### 13.1. NoSQL Filters/Aggregations

A document query may use:
- `$or`, `$regex`, or user-controlled operators.
- Projections selecting sensitive fields.
- Aggregation pipelines reading multiple collections.
- Lookups/joins touching other tenants.
- Pagination/skip and cursor streaming.
- Raw JSON passed through search/API clients.

If untrusted JSON becomes query structure, inspect the **actual filter/pipeline** and effective DB identity, not just HTTP parameter names. Driver/query audits may record shape without full returned documents.

### 13.2. GraphQL: One Endpoint, Many Resolvers

`POST /graphql` does not indicate which operations ran. Capture:
- Operation names and variable schemas.
- Resolver field paths.
- Principal/tenant.
- Per-field/resource authorization.
- Downstream DB/search queries.
- DataLoader/cache keys.
- Response fields and error handling.
- Subscription/WebSocket events.

GraphQL query variables protect **GraphQL document source** when used properly, yet do not automatically protect SQL/NoSQL expressions inside resolvers. A field-level authorization bug can expose data even without injection.

### 13.3. Search Indexes Can Differ From Primary Sources

Search indexes can store full document text or private metadata no longer in the primary DB. An injected search DSL can return unintended index fields. Inventories must cover index mappings, query operations, result projections, access controls, and caching.

### 13.4. Queries Evaluated Before Errors Can Still Have Side Effects

A DB/search function or stored routine can trigger side effects before returning an error. Never conclude "failed so no access" solely from HTTP `500`. Check transaction/audit evidence and separate rollback capability.

## 14. OS Command, SSTI, XXE, and Deserialization: Accessing Data via Processes

**SQL injection is not the only path to extract data.** Other interpreters can:
- Read local files or environment secrets.
- List object storage using workload credentials.
- Call internal APIs.
- Send outbound HTTP requests from the server.
- Generate export files.
- Read template contexts containing objects with sensitive data.
- Run privileged tools via deserialization/callbacks.

### 14.1. Process Permissions Are an Upper Bound, Not Observed Access

If a worker can read `/run/secrets/...` or reach Vault, that establishes **capability**. To confirm secrets were read or sent:
- Inspect filesystem/cloud/vault audits if available.
- Inspect process events and authorized commands.
- Inspect network/data-plane outputs.
- Check secret usage anomalies.
- Document absence/limitations of visibility.

Never read real secrets in production yourself just to prove they exist and are readable.

### 14.2. XXE and SSRF Evidence

An XML parser may attempt to fetch an external entity. If proxies log a request to a test URL, the evidence is a **server-side request**. It does not prove local file contents were read or exfiltrated. If logs record body hashes/byte counts without contents, assess whether the data class can be determined without re-exposing it.

### 14.3. SSTI and Template Contexts

A template renderer may receive objects holding sessions, user profiles, or configs. If user text compiles as template source:
- Determine execution capabilities of the engine/version.
- Check which objects/context were actually passed to the renderer.
- Check whether secrets sit in context.
- Check output/render logs and data recipients.
- Check process egress/file permissions.

Do not assume every SSTI equals RCE. Capabilities depend on engine, sandbox, available objects, and privileges.

### 14.4. Deserialization and Type Metadata

A JSON/YAML/XML deserializer may instantiate object types or invoke constructors/hooks if configured to do so. Assess specific vulnerable APIs/type policies and which callbacks ran; do not lump every parse error into arbitrary code execution.

## 15. XSS and Client-Side Injection: Data Access in the Browser

A stored/reflected/DOM XSS incident can expose data within the **victim's browser context**, where the browser may:
- Display data the user is authorized to view.
- Hold in-memory app state.
- Hold session cookies (`HttpOnly` cookies cannot be read directly by JavaScript, yet do not block authenticated requests).
- Hold access tokens readable by JavaScript, depending on app design.
- Call APIs with session authority and perform actions.
- Store data in the DOM, LocalStorage/SessionStorage, IndexedDB, or caches per implementation.

### 15.1. Do Not Count Every Page Visitor as "Compromised"

Determine:
- Where was the payload stored/published?
- Which pages/routes actually hold the unsafe DOM sink?
- Which users loaded the page **during the payload window**?
- Did CSP/Trusted Types/sanitizers block execution?
- Which browser/client versions and feature flags applied?
- Is there evidence of script execution, abnormal API calls, navigation, or network requests?
- What distinguishes script execution from harmless text display?

A "page view" proves only that the page loaded, not that scripts ran or data was transmitted. Conversely, **browser telemetry rarely covers all clients**, so zero events does not confirm all clients are safe.

### 15.2. Investigate by Dataflow, Not Only Cookies

Even when `HttpOnly` prevents JS from reading cookies, in-origin scripts can:
- Invoke authenticated APIs where the browser attaches cookies.
- Read same-origin API responses if policy permits.
- Exfiltrate data from DOM/app state to permitted endpoints.

Data scope depends on **user session privileges, API responses, browser-origin policies, and client network egress**. Never write "HttpOnly cookies so zero data exposed" or "XSS automatically steals all cookies."

### 15.3. Browser Caches and Client-Side Storage

Sources to consider:
- Access logs for affected pages.
- Frontend release/config history.
- CSP violation reports (may have sampling or false positives).
- Client error/telemetry events.
- API access logs for affected sessions.
- Token issue/revoke events.
- Browser upload/download or exfiltration indicators where authorized to collect.

Never collect browser storage from personal devices without authorization and privacy review. Request only minimal details from endpoint/browser forensic teams.

## 16. Prompt Injection/Agents and Data Accessed via Tools

In agent workflows, untrusted documents/emails/web pages can inject instructions to abuse high-privilege tools. To determine data access, inspect **tool execution** rather than merely reading model replies.

### 16.1. Five Points of the Tool-Call Chain

```mermaid
flowchart TD
    A["Untrusted content"] --> B["Model proposes action"]
    B --> C["Policy and schema authorization"]
    C --> D{"Tool executed?"}
    D -->|"No"| E["Attempt / denied action"]
    D -->|"Yes"| F["Tool identity + args + resource access"]
    F --> G["Tool result / data materialized"]
    G --> H["Model context / response / external API"]
    I["Audit evidence at each transition"] --- B
    I --- F
    I --- H
```

**A model message saying "I will send the report" does not equal an outbound action.** To confirm access:
- Tool call ID and validated arguments.
- Principal, tenant, tool permission state.
- Actual resource IDs read.
- Tool result size/classification.
- Whether model context received sensitive data.
- Which tool sent external notifications/webhooks/exports.
- Server/tool provider evidence of acceptance or completion.

### 16.2. "Approved Destination" Is Not "Approved Disclosure"

If a tool sends data to an approved SaaS host yet the wrong account, project, receiver, or body, network allowlists still permit it. Investigations must verify:
- Tenant/account identifier.
- Authorized operation and recipient.
- Payload schema/classification.
- Secret minimization.
- Downstream retention and provider delivery records.
- Service credential privileges.

### 16.3. Model Outputs Are Not Forensic Ground Truth

An LLM may describe taking an action even when:
- The tool never ran.
- Policy rejected the tool.
- The tool returned a partial response.
- The action retried multiple times.
- The tool reported an error while the side effect committed.

Cross-check **independent tool/service audits**; never use model self-narration to confirm data exfiltration.

## 17. Exports, Object Storage, Downloads, and Indirect Data Paths

Query builder injection may not return data immediately in an HTTP body. It can generate:
- CSV/PDF reports written to object storage.
- Signed URLs for later download.
- Email attachments.
- Batch queue jobs.
- Search index snapshots.
- Third-party analytics exports.
- Shared generated documents.
- CDN cache objects.

### 17.1. Mapping the Output Chain

```text
Suspicious input
  -> query/job execution
  -> export object created
  -> object ACL / presigned link issued
  -> GET / download / email delivery
  -> actual recipient
```

**Object created** ≠ **link issued** ≠ **object downloaded** ≠ **recipient read contents**. Each state has distinct evidence.

### 17.2. Signed URLs and Object Access

Verify:
- Who created the signed URL, and when?
- URL scope: object, operation, expiry.
- Did the object already exist and what data class did it hold?
- Is there an object storage data-plane `GetObject`/equivalent event?
- Did a CDN cache serve the object?
- Download bytes/statuses/times and range requests.
- Was the token URL written into logs/tickets or shared?

HTTP `206 Partial Content` may transfer only part of a file. When calculating transferred data, do not blindly sum every `Content-Length` if retries/range requests overlap. Likewise, network byte counts may include TLS framing/compression.

### 17.3. Cloud Control Plane Differs From Data Plane

Cloud audit logs for `CreateBucket` or IAM changes can be detailed while **data-plane object reads** require a separate log type or config. Never say "zero `GetObject` events" if that feature was disabled during the incident.

### 17.4. Email/Webhook Delivery and Recipients

A provider reporting "accepted" does not necessarily mean delivered; delivered does not mean opened. Yet from a disclosure perspective, **sending data to an unauthorized recipient** may already constitute disclosure even if unopened. Classify per privacy/legal policy without demanding proof of "email read" to confirm disclosure.

## 18. Caches, Queues, and Second-Order Injection

A request creating a record may trigger no errors, while a worker reading that record later concatenates it into SQL/filters/template source. Thus data access investigations must span **time and downstream consumers**.

### 18.1. Second-Order Timeline

```mermaid
flowchart LR
    A["Actor stores data through API"] --> B["Parameterized INSERT"]
    B --> C["DB saved configuration"]
    C --> D["Async worker / scheduled report"]
    D --> E["Dynamic SQL / template / export"]
    E --> F["Sensitive result"]
    F --> G["Storage / response / recipient"]
    H["Track original event and later job"] --- D
```

Searching for indicators only inside the initial request misses actual access by scheduled jobs.

### 18.2. Which IDs Are Needed?

- Source record ID and creator principal.
- Original input event/request ID.
- Queue message ID/partition/offset.
- Job ID/retry attempt.
- Worker deployment version/service identity.
- Query execution ID.
- Export artifact ID and storage object version.
- Delivery/recipient ID.

Do not link an export to a request solely by filename or nearby timestamp. For retries, deduplicate by **idempotency key/job outcome**.

### 18.3. CDNs and Caches Can Cause Disclosure Without Hitting the DB

If cache keys omit tenant/user context, actor B can receive A's cached response. This may be an access-control/cache-isolation bug, **not necessarily injection**. Injection can poison cached content, yet requires separate evidence of cache keys, origin responses, cache hits, and recipients.

## 19. Credential Exposure: Separating Exposed, Used, and Data Read

In many incidents, investigators discover passwords, API keys, session tokens, or DB credentials **may have been accessed**. Never conflate three states:

| State | Example evidence | Appropriate action |
| --- | --- | --- |
| Secret sat in compromised context | Process held env variable/token | Triage potential exposure; rotate per risk |
| Secret contents materialized | Sensitive field returned in query/file output | Assess confirmed disclosure |
| Credential used abnormally | Cloud/IdP logs show API actions | Investigate specific actions/resources |
| Credential transferred out | Approved forensic evidence payload/network | Incident impact + containment |
| Credential revoked | Revocation record | Does not erase historical activity |

### 19.1. Rotating Credentials Does Not Answer "Which Data Was Read"

Rotation reduces ongoing risk, yet investigations still require:
- Token creation/last-use timeline.
- Service/role permissions when used.
- Accessed resources/actions.
- Source IP/device/identity context.
- Suspicious delegated calls.
- Other long-lived generated links/tokens.

### 19.2. Watch Refresh Tokens and Service Identities

If session tokens are revoked while refresh tokens stay active, actors can mint new sessions. If API keys are swapped while the principal retains permission to create new keys, check IAM/control-plane logs. Coordinate with the IAM owner and audit along **privilege-granting paths**, not just one secret string.

### 19.3. Password Hashes and Plaintext Differ

If a query potentially returned password hashes, impact differs from evidence of plaintext passwords or active session tokens being transmitted. Classify accurately; still assess credential compromise risk per security policy.

## 20. Determining "Who/What/When/How Much" With an Evidence Matrix

A central table for incidents:

| Question | Stronger evidence | Weaker evidence |
| --- | --- | --- |
| Who initiated the request? | Verified principal + session/gateway trace | IP alone |
| Did request reach the sink? | Instrumented trace / DB audit correlation | Gateway 200 alone |
| Did the query execute? | DB audit statement + success/transaction | Speculated from SQL error message |
| Which data did the query touch? | Query AST/projection + schema/view graph | Endpoint name alone |
| Were rows returned? | Driver/app instrumentation or result artifact | Rows scanned in query plan |
| Was a response sent? | Trusted server/CDN byte counts + serializer path | DB query success alone |
| Was there external transfer? | Object GET/webhook delivery/proxy payload evidence | Outbound connection metadata alone |
| Was it cross-tenant? | Verified principal + actual record tenant IDs | Unverified ID on request |
| Was integrity impacted? | Transaction/change logs/diffs | HTTP 500 code |
| Zero data access seen? | Complete coverage of relevant audits + controls | Lack of alerts |

### 20.1. "Maximum Plausible" vs. "Minimum Confirmed"

Instead of one unfounded number, use two tiers:

- **Minimum confirmed exposure:** data entities/fields/recipients backed by strong direct evidence.
- **Maximum plausible exposure:** reasonable reachable scope based on **effective permissions, reachable code paths, vulnerable window, and existing data**.

"Maximum plausible" **is not an absolute mathematical upper bound** if unknown downstream accesses or log gaps remain. Where data is insufficient, document assumptions and possible undercounts/overcounts.

### 20.2. Uncertainty Zones

Examples:
- Query access succeeded yet result values weren't logged.
- Query had a tenant filter, yet the vulnerable branch could omit it.
- Object storage logs exist yet record only metadata without recipient identities.
- CDN served responses while edge logs were sampled.
- Worker retries may have repeated exports.

Never force every case into "yes/no"; use **bounded/unknown** accurately matching the data.

### 20.3. Data Class and Subject Scope Are Two Dimensions

You may confirm the data type `invoice_id + amount` materialized while not knowing how many distinct customers were included. Or confirm 200 subject IDs while not knowing which sensitive fields sat in the projection. Report **both dimensions separately** to avoid false precision.

## 21. Methods for Scoped Access Inventory

Investigations should avoid **causing extra access to sensitive data** whenever possible.

### 21.1. Use Metadata and Catalogs First

From trusted catalogs/schemas:
- Table/view/index names.
- Column data classifications.
- Tenant ownership fields.
- Row-level security policies.
- Foreign key relations.
- Service account grants.
- Stored procedure/function dependency maps.
- Data retention windows.

Then combine **audit events** to deduce potentially involved datasets. You don't need `SELECT *` on whole production tables just to know which data classes exist.

### 21.2. Read-Only Forensic Copies

When verifying historical query results is necessary:
- Use approved snapshots/copies.
- Avoid high-privilege credentials or shared production connections.
- Record snapshot timestamps and transaction consistency.
- Block outbound network access from the analysis environment.
- Use read-only accounts with access logging.
- Store results in restricted evidence stores.
- Never keep raw PII dumps in notebooks or issue trackers.
- Export only aggregates/pseudonymized identifiers where sufficient.

**A snapshot from today does not prove contents at incident time** if data changed. Use point-in-time restores or historical logs per system capabilities; note snapshot limits.

### 21.3. Querying Must Not Exceed Authorized Scope

Even an analyst holding technical DBA privileges must obey investigative authority, data minimization, and chain of custody. Never say "let's dump all production data to be sure." Questions answerable with counts/metadata/known IDs should use less-intrusive methods.

## 22. Triangulation: Combine at Least Two Independent Sources Where Possible

Simulated example:

```text
Gateway:
  request_id = req-9
  response_status = 200
  bytes_sent = 15840
  authenticated_principal = viewer-A

Application:
  request_id = req-9
  operation = reports.list
  query_execution_id = sql-21
  response_row_count = 32

DB audit:
  query_execution_id = sql-21
  db_role = reports_read_role
  statement_status = success
  tables = reports, customers
  rows_returned = not_logged
```

**Appropriate conclusion:** request authenticated as principal `viewer-A`; query `sql-21` succeeded involving the listed tables; app recorded 32 response rows and gateway logged 15,840 bytes sent. **Cannot yet conclude** which tenants those 32 rows belonged to or whether they held sensitive fields without response schema/data classification evidence.

### 22.1. Two Sources Are Not Necessarily Independent

A "DB queries" dashboard and APM traces might pull data from the same agent. A SIEM alert and log pipeline might be two views on the same event. When reporting corroboration, cite **provenance**, never calling two views of one source two independent proofs.

### 22.2. Client Receipt Cannot Always Be Verified

Server bytes written, reverse proxy response bytes, TCP ACKs, or object logs do not guarantee a human read and understood the contents. For data disclosure assessments, grounds may already exist once data is sent out of privilege as defined by the organization; **do not set an unrealistic bar requiring proof that "the actor read every byte."**

## 23. Estimating Record Counts and Bytes: Avoid Unfounded Math

An easily wrong formula:

```text
request_count * database_table_row_count = records_exfiltrated
```

**Incorrect** if:
- Each request returns only a subset.
- Requests overlap.
- Pagination/filters apply.
- DB reads more rows than the app serializes.
- Requests fail prior to output.
- Caches serve outputs.
- Rows do not map 1:1 to data subjects.
- Compression/partial responses occur.
- Requests return aggregates rather than raw rows.

### 23.1. Reporting Counts by Provenance

Example:

| Metric | Illustrative value | Source and limitations |
| --- | --- | --- |
| Suspicious requests | 37 | Gateway logs; may miss alternate routes |
| Requests reaching DB | 18 | App trace coverage |
| Executed queries confirmed | 21 | DB audit + correlation |
| Responses with 2xx | 16 | Gateway logs |
| Total bytes sent | 2.4 MB | Before subtracting headers/compression/retries |
| Distinct known record IDs in results | 12 | Only 8 responses had result-level evidence |
| Potential table scope | 4 tables | Effective permissions; does not mean read |
| Confirmed cross-tenant records | 2 | Pseudonymized output evidence |
| Unknown | 8 uncaptured responses | Cannot infer 0 records |

This is a **synthetic illustrative table**, not a real incident. For a figure like "2.4 MB," specify whether it was measured at HTTP body, network flow, or object transfer; each has different semantics.

### 23.2. Deduplication

When counting unique subjects:
- Define a stable identity key, pseudonymizable.
- Join inside a protected analysis environment.
- Deduplicate retries/caches/range reads.
- Avoid exposing primary identifiers in final reports.
- Document mappings among data subjects, records, and tables.

### 23.3. Confidence Intervals Only When a Model Exists

Never invent a "95% confidence interval" without a valid sampling/statistical model. When log coverage is missing, **bounds + narrative uncertainty** are far more honest than unfounded precision percentages.

## 24. Assessing Integrity and Availability Alongside Confidentiality

"Determine data access" is not just data exfiltration. An injection can:
- `UPDATE`/`DELETE` records.
- Alter business rules or approval states.
- Create users/roles/tokens.
- Modify search indexes/caches.
- Inject HTML/CSV content impacting downstream consumers.
- Create exports or alter destinations.
- Cause database locks/resource exhaustion disrupting services.

### 24.1. Integrity Evidence

Use:
- Transaction/audit/change data capture logs.
- Object version history.
- Before/after snapshots within permitted scope.
- Access control/config diffs.
- Queue event sequences.
- Admin audit events.
- Deployment/feature flag changes.

**A failed HTTP response does not prove a transaction rolled back.** Verify commit/rollback semantics, triggers, external side effects, and retries.

### 24.2. Availability Evidence

Record:
- Outage start/end and error rates.
- Saturated DB connections/worker CPU/memory.
- Queued/backlogged requests.
- Per-tenant impact.
- Failed imports/exports.
- Downstream retries and costs.

Never infer data theft from an availability impact without independent evidence.

## 25. Legal/Privacy and Notifications: Responsibilities, Deadlines, and Credibility

Organizational procedures may evaluate notification obligations by **jurisdiction, data type, legal basis, contracts, industry, and risk level**. These obligations vary over time and legal systems. This lesson provides a **technical framework**, not legal/privacy counsel or a universal notification SLA.

### 25.1. Facts to Pass to Privacy/Legal

- Affected service(s) and relevant jurisdictions.
- Earliest possible/confirmed access timelines.
- Nature of the exploit and degree of actor control.
- Data types and subject categories.
- Known vs. possible count of data subjects.
- Whether data was encrypted/tokenized/masked at the access boundary.
- Access/use of credentials.
- Observed external recipients/third parties.
- Logging gaps and confidence limitations.
- Containment actions and residual risk.
- Available evidence/chain of custody.
- Time-sensitive dependencies: regulatory/contractual notification windows needing immediate evaluation.

### 25.2. Never Delay Escalation Due to Incomplete Data Scoping

If sensitive data exposure is suspected, escalate early to IR/privacy/legal per policy to assess timing obligations, even before all records are counted. Yet **never send notices claiming data was exfiltrated** when evidence only shows capability.

### 25.3. Communications Must Separate Facts and Assumptions

A solid status update:
- **Confirmed:** "Confirmed role `reports-read` executed an out-of-business-scope query on build X."
- **Potential:** "Per grants at that time, views A/B fell within accessible scope."
- **Unknown:** "DB audit did not record result rows; correlating app outputs and object access."
- **Not yet observed:** "No external transfer events observed in network sources with coverage Y."
- **Next action:** "Verify 4 worker exports and client downloads."

Never write "no data loss" merely because no event was seen.

## 26. Severity and Prioritization Based on Known Impact

Risk/severity should weigh:
- Data sensitivity.
- Number/significance of affected subjects.
- Principal and effective permissions.
- Internet-facing vs. authenticated scope.
- Actor control/observed actions.
- Encryption/masking/tokenization.
- Trust boundaries crossed.
- Persistence and third-party distribution.
- Integrity/availability changes.
- Evidence confidence and unknowns.
- Ongoing threat activity vs. contained state.

### 26.1. CWE/CVSS Severity Differs From Incident Impact

A SQLi vulnerability may have high technical severity while a specific incident hasn't proven data disclosure. Conversely, a BOLA from query-result mis-scoping can expose highly sensitive data without any injection. **Classify root cause and incident impact separately**, rather than using one metric for everything.

### 26.2. "Worst-Case" Serves Risk Management, Not Forensic Conclusions

When logs are missing, risk management may decide to act on the highest plausible exposure (rotating credentials, notifying appropriate groups, increasing monitoring). Keep the **potential** label rather than writing maximum plausible scope as an established fact.

## 27. Designing a Data-Access Assessment Record

A per-dataset/resource assessment table:

| Field | Interpretation |
| --- | --- |
| Dataset/resource | Logical name, not necessarily physical table |
| Data class | PII, financial, credentials, public |
| Owner | Service/data steward |
| Principal | Verified identity/capability |
| Vulnerable window | UTC earliest/latest |
| Injection path | Entry point→sink→query/tool |
| Effective rights | SELECT/WRITE/export/object read |
| Confirmed operations | Audited DB/API/object actions |
| Confirmed fields/records | Datasets with evidence |
| Potential scope | Views/tables/tenants per privileges |
| Output recipient | Client, storage, third party, unknown |
| Exfil evidence | Confirmed/possible/no evidence with gaps |
| Integrity impact | Writes/config changes |
| Evidence refs | Evidence IDs and query/trace IDs |
| Confidence/gaps | Collection/sampling limits |
| Next step | Owner, deadline, and tests needed |

A record may span **multiple rows** for the same incident because SQLi can read orders, a token can hit object storage, and a webhook can send reports. Never force it into one "data leak yes/no" boolean.

### 27.1. Sample Bounded Assessment

```yaml
# Sample assessment; does not reflect a real incident.
dataset: orders-summary
data_class:
  - tenant_private
  - financial_summary
vulnerable_window_utc:
  earliest_possible: "2026-11-29T15:00:00Z"
  first_observed: "2026-11-30T03:10:00Z"
principal: reports-read-service
confirmed:
  operation: read_query_executed
  query_execution_ids:
    - sql-example-21
  data_returned_to_app: unknown
potential:
  tenant_scope: multiple_tenants
  effective_rights: read_orders_view
external_disclosure:
  status: no_confirmed_evidence
  coverage_note: response_bodies_not_recorded
confidence: limited
next_action: correlate_worker_export_and_gateway_logs
```

Never convert `no_confirmed_evidence` into `not_exfiltrated` in dashboards or notices. `potential` fields must never be presented as confirmed.

## 28. A 12-Step Process to Determine Data Access

A runbook usable sequentially yet flexible per risk:

### Step 1: Activate IR, Protect Users

- Assign incident commander, technical owners, security/IR, data owners, and privacy/legal.
- Identify incident signals, trust boundaries, and hypothesized vectors.
- Apply necessary containment; never delay blocking active data leakage.
- Log changes that may affect evidence.

**Deliverable:** Incident record, initial containment state, and owners.

### Step 2: Determine Vulnerable Window

- Locate commits/builds containing the flaw.
- Check deployment times across regions/services/workers.
- Establish earliest possible exposure and first observed suspicious event.
- Check log retention.
- Build a timeline with UTC and uncertainties.

**Deliverable:** Earliest/latest times and rationale.

### Step 3: Map All Data Access Paths

- Endpoint→app→DB/search.
- Stored config→queue→worker→export.
- Template/HTML→browser.
- XML/URL parser→network/file resources.
- Agent→tool adapter→external API.
- Cache/CDN→client.
- Cloud SDK→object/vault.

**Deliverable:** Dataflow diagram with principal, resource, interpreter, and recipient.

### Step 4: Determine Effective Capabilities

- Database roles/grants/row-level security.
- Cloud/service account permissions.
- Filesystem mounts/process rights.
- Network egress policies.
- Application authz/tenant scoping.
- Query function/tool allowlists.
- Downstream service delegations.

**Deliverable:** Maximum plausible capability set **with assumptions**, not confirmed access.

### Step 5: Collect Evidence From the Right Sources

- Gateway/CDN/WAF.
- Application and distributed traces.
- DB/search audits, read replicas, query result instrumentation if any.
- Object storage/exports.
- Queue/job logs.
- Provider/tool API actions.
- Identity/token events.
- Network/egress flows.
- Browser telemetry if available and authorized.

**Deliverable:** Evidence manifest, retention/gaps, and integrity controls.

### Step 6: Correlate Requests–Sinks–Outputs

- Verified principal, request ID, trace ID, query execution ID, job ID.
- Account for clock skew, retries, and pooled sessions.
- Never join solely on IP or close timestamps.
- Attach evidence/confidence to every link.

**Deliverable:** Event graph and normalized timeline.

### Step 7: Verify Operations

- Query attempted vs. executed.
- Read vs. write.
- Statement success vs. returned rows.
- Object created vs. downloaded.
- Tool proposed vs. executed.
- Browser page loaded vs. script executed.

**Deliverable:** Action classification with observed facts.

### Step 8: Verify Data and Recipients

- Tables/views/indices/object keys and column classifications.
- Tenant/resource ownership.
- Count unique subjects if evidence suffices.
- Data materialized and output serialized.
- Recipient principals/third parties across trust boundaries.
- Avoid creating extra sensitive copies when metadata suffices.

**Deliverable:** Minimum confirmed exposure, possible scope, and unknowns.

### Step 9: Assess Confidentiality/Integrity/Availability

- Was data disclosed/exfiltrated?
- Were records/configs/credentials modified?
- Were there effects in caches/queues/third-party APIs?
- Was there business downtime/cost?

**Deliverable:** Multi-dimensional impact assessment.

### Step 10: Coordinate Risk, Privacy/Legal, Communications

- Escalate potential sensitive-data exposure early per policy.
- Keep facts/potential/unknown separate.
- Update stakeholders at an appropriate cadence.
- Have authorized personnel decide notifications/contractual obligations.

**Deliverable:** Approved status updates and decision records.

### Step 11: Fix, Regression, Deployment Verification

- Fix source/sink injection.
- Narrow privileges and rotate relevant credentials.
- Verify WAF/network controls serve strictly as supplemental layers.
- Run security tests in a sandbox.
- Confirm fixed build rollout across all surfaces.
- Monitor for signs of recurrence.

**Deliverable:** Remediation evidence and residual exposure.

### Step 12: Close With Remaining Uncertainty

- Never close as "no access" if audit gaps disallow it.
- Document verified affected data classes, users/tenants, and counts.
- Retain evidence/working copies per retention.
- Track open questions and follow-up controls.
- Hold postmortem and plan telemetry/query-audit improvements.

**Deliverable:** Final IR report and improvement backlog.

```mermaid
flowchart TD
    A["Signal + IR activation"] --> B["Containment + evidence preservation"]
    B --> C["Vulnerable window + dataflow map"]
    C --> D["Effective identity permissions"]
    D --> E["Collect gateway/app/DB/cloud events"]
    E --> F["Correlate request -> sink -> output"]
    F --> G["Classify executed access and data/recipient"]
    G --> H{"Enough evidence?"}
    H -->|"Yes"| I["Confirmed impact + data scope"]
    H -->|"No"| J["Potential scope + explicit gaps"]
    I --> K["Risk/privacy/legal review"]
    J --> K
    K --> L["Fix + verify + communicate"]
    L --> M["Closure with evidence and follow-up"]
```

## 29. Forensic Signals to Watch Carefully

### 29.1. "HTTP 200" Can Mask App Errors

GraphQL responses carry `errors` inside JSON with HTTP 200; workers return HTTP 202 "accepted" before running jobs; APIs return generic statuses even after DB transaction rollbacks. Never use status alone to infer data access.

### 29.2. WAF-Blocked Requests May Still Not Be the Only Story

A gateway logging `BLOCK` proves that matching request was rejected there, **provided** no bypass route exists and logs actually correspond. It does not confirm other requests from the actor failed to reach the backend.

### 29.3. Database Connection Established Does Not Equal SELECT

Connection/session audits show a principal opened a session. Confirming data access requires statement/action audits or application output evidence.

### 29.4. Query Planners Describe Potential Behavior, Not Historical Result Logs

`EXPLAIN` on current schemas shows **plans/costs**, not which rows a past query read or materialized. `EXPLAIN ANALYZE` or live production query execution actually runs queries and adds load/side effects; **never run these for incident investigation without explicit approval**.

### 29.5. DB Row Counts May Mean Scanned/Matched/Returned

Logs report `rows examined`, `rows affected`, or `rows sent` with varying semantics. Never rename them `records leaked` without understanding engine/driver and result paths.

### 29.6. Response Bytes Are Not PII Bytes

A 10 KB response might contain JSON metadata, empty arrays, error pages, compression overhead, or masked data. Conversely, a tiny response might hold a critical secret. Classify by **content/field evidence**, not size alone.

### 29.7. An External Connection May Be Legitimate

Servers connecting to email providers or monitoring collectors is normal operation. Concluding exfiltration requires evidence of unauthorized payloads/data categories/recipients or evidenced abnormal sequences. Never auto-label all outbound traffic as exfiltration.

## 30. Confidence Labels and Phrasing Conclusions

A usable classification scheme:

| Label | Criteria | Phrasing sample |
| --- | --- | --- |
| **Confirmed** | Direct event/artifact, complete provenance, strong correlation | "Audit confirms object X was fetched via GET by principal Y." |
| **Strongly supported** | Multiple independent sources agree, minor gap remains | "Response likely held class Z, though body was unlogged." |
| **Possible** | Effective capabilities and path exist, no observed event yet | "Role could read view V during the vulnerable window." |
| **Not observed within coverage** | Searched specific sources/logs without finding | "No outbound transfer seen in proxy logs for window T; coverage noted below." |
| **Unknown** | Insufficient coverage or event cannot be reconstructed | "Cannot determine how many rows were returned." |
| **Ruled out under constraints** | Evidence excludes under explicitly stated assumptions | "Route was absent from deployed builds until date X per inventory Y." |

### 30.1. Never Invent Arbitrary Percentages

"90% certain of exposure" requires a statistical model and measurement definition. Without one, use qualitative evidence-based confidence + assumptions pointing to evidence IDs.

### 30.2. Never Mix "Not Observed" With "Ruled Out"

Seeing zero events in 3 days of network logs does not rule out data exiting via client HTTP responses or dropped logs due to sampling. Say "ruled out" only when controls/coverage are proven complete within the concluded scope.

### 30.3. Severity and Confidence Are Two Separate Axes

Possible exposure of production API tokens has **high potential impact yet low confidence**. It can still warrant urgent containment. Never lower severity because logs are missing, and never inflate confidence because impact sounds scary.

## 31. Building an Investigation Graph Instead of Isolated Greps

An event graph can hold nodes for:
- Actor principal / service identity.
- Request.
- API operation.
- DB query.
- Table/view/index.
- Result artifact.
- Queue job.
- Object storage file.
- Download recipient.
- External destination.

Edge attributes:
- `linked_by`: `request_id`, `trace_id`, `job_id`, known mapping.
- `time_window` and clock uncertainty.
- `evidence_id`.
- `confidence`.
- `operation`: read/write/create/export/send.
- `data_class`.
- `candidate_or_confirmed`.

### 31.1. Why Not Join by Arbitrary Substrings?

A log showing `customerId=abc` and an object name containing `abc` may coincide accidentally. Use stable typed identifiers and provenance; if only weak correlation exists, mark it as a hypothesis.

### 31.2. Query Fingerprints Help Group, Not Prove Values

Normalized statement fingerprints identify matching query shapes, yet:
- Values/tenant IDs may be stripped.
- Thousands of users invoke the same query shape.
- Dynamic raw fragments can alter SQL query structure.
- Fingerprints have DB-specific collision/normalization limits.

Use fingerprints to locate candidate events, then add principal/session/parameter/result evidence.

### 31.3. Job Retries and Idempotency

A job retried 4 times might:
- Overwrite one export object.
- Create 4 distinct objects.
- Send 4 notifications.
- Fail before exporting.
- Log "started" all 4 times.

Separate attempts from committed side effects. When counting sent data, count **actual successful deliveries**, not queue attempt counts.

## 32. Safe Log Analysis: Pseudocode and Principles

Forensic pipelines should process **protected log copies**. Never pull raw payloads/PII onto local machines or CI artifacts. Example using normalized, pseudonymized events:

```json
[
  {
    "event_id": "gw-1",
    "kind": "gateway_response",
    "request_id": "req-9",
    "principal_ref": "principal-A",
    "operation": "reports.list",
    "status": 200,
    "bytes_sent": 15840
  },
  {
    "event_id": "app-1",
    "kind": "app_query",
    "request_id": "req-9",
    "query_id": "sql-21",
    "row_count": 32
  },
  {
    "event_id": "db-1",
    "kind": "db_audit",
    "query_id": "sql-21",
    "status": "success",
    "data_class": "tenant_private",
    "actual_rows_returned": null
  }
]
```

This is a synthetic dataset. Application `row_count` lacks tenant IDs; `data_class` only indicates the query touched a sensitive class per catalog, not which fields returned.

### 32.1. Python: Join by Verified IDs Without Printing Sensitive Data

```python
from collections import defaultdict

def correlate_normalized_events(events):
    by_request = defaultdict(list)
    by_query = defaultdict(list)
    by_event_id = set()

    for event in events:
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("Invalid event ID")
        if event_id in by_event_id:
            raise ValueError("Duplicate event ID")
        by_event_id.add(event_id)

        req_id = event.get("request_id")
        if isinstance(req_id, str) and req_id:
            by_request[req_id].append(event)

        query_id = event.get("query_id")
        if isinstance(query_id, str) and query_id:
            by_query[query_id].append(event)

    assessments = []
    for req_id, related in by_request.items():
        query_ids = {
            x["query_id"]
            for x in related
            if isinstance(x.get("query_id"), str)
        }

        confirmed_queries = [
            qid
            for qid in query_ids
            if any(
                e.get("kind") == "db_audit"
                and e.get("status") == "success"
                for e in by_query.get(qid, [])
            )
        ]

        # This is not a count of leaked records.
        observed_response_bytes = [
            x["bytes_sent"]
            for x in related
            if x.get("kind") == "gateway_response"
            and type(x.get("bytes_sent")) is int
            and x["bytes_sent"] >= 0
        ]

        assessments.append({
            "request_ref": req_id,
            "confirmed_query_count": len(confirmed_queries),
            "gateway_responses_observed": len(
                observed_response_bytes
            ),
            "reported_bytes_sent": sum(
                observed_response_bytes
            ),
            "data_disclosure_confirmed": False,
            "disclosure_status": "requires_output_evidence",
        })

    return assessments
```

### 32.2. Limitations of the Example

The illustrative code **does not perform complete forensic inference**:
- Assumes unique, sanitized event IDs.
- Assumes `db_audit` shares `query_id` with app traces; if query events omit `request_id`, lookup still tracks by query ID.
- Does not correlate timestamps, regions, or session/identity uniqueness.
- Does not separate retries or duplicated gateway responses.
- Does not prove bytes belong to customer data.
- Cannot assess what an actor received from a `row_count`.
- Cannot classify "exfiltration yes/no" from byte counts.
- If `query_id` is reused across pools/regions, namespace by cluster/time.
- Does not automatically satisfy evidence preservation/access control standards.

**Purpose:** aggregate evidence using **trusted identifiers** for triage; confirming data disclosure still relies on output/recipient sources and forensic analysis.

### 32.3. Do Not Run Ad-Hoc Code Against Production Log Stores

When building real tools:
1. Security/IR review input schemas and data-handling policies.
2. Run inside an approved restricted analysis environment.
3. Pin tool versions and log sources/provenance.
4. Bound memory/query costs.
5. Never write raw rows to stdout/CI reports.
6. Audit who runs what, when, and on which evidence set.
7. Reproduce results from immutable snapshots.
8. Record missing records/gaps rather than silently skipping them.

## 33. Transformed, Encrypted, or Masked Data: Changing Impact

A record may hold:
- Fields encrypted with a separate key.
- Tokenized identifiers.
- Masked display values.
- Hashes (passwords/identifiers).
- Aggregated or anonymized results.
- Data narrowed via projection.

### 33.1. "Encrypted at Rest" Does Not Mean Output Was Encrypted

DB disk encryption usually decrypts for query runtime. If the API returns plaintext because the service holds keys, **storage encryption** does not protect against query/response disclosure. Identify where data is decrypted and whether the actor reached that boundary.

### 33.2. View Masking Can Narrow Scope If Proven

A `masked_customer_view` may omit full emails, yet:
- Can injection access the underlying base table?
- Can the DB role bypass the view?
- Does the app decrypt post-query?
- Does masking apply across all routes/tenant contexts?
- Are there joins or side channels exposing other data?

Only assert reduced data exposure with evidence matching the exact **build, role, query, and output**.

### 33.3. Aggregates Can Still Disclose

Counts/averages over sensitive data can be abused to infer information, especially on small sets or across repeated queries. Never assume aggregate outputs have zero impact; evaluate business privacy policies and query constraints.

## 34. Assessing Concealment or Log Tampering

If an actor gained RCE or admin capabilities, they could:
- Disable auditing/telemetry.
- Alter service configs.
- Change access policies.
- Delete or edit logs.
- Swap container/process images.
- Create shadow credentials.
- Pivot to alternate data paths.

### 34.1. Signals to Inspect

- Audit logging enabled/disabled events.
- Abnormal log ingestion gaps.
- Clock/time configuration changes.
- Storage retention/ACL changes.
- Process/container restarts.
- Admin/config/role modifications.
- Newly issued tokens/keys.
- Unexpected data exports.
- Unknown workers or scheduled tasks.

Never conclude tampering solely from a log gap; compare logging system health, deployment/maintenance events, and authorization.

### 34.2. Cross-Source Corroboration

External append-only log stores or cloud control-plane audits often sit behind an independent trust boundary from a compromised workload. When assessing potential concealment, prioritize sources the actor lacked authority to edit, without assuming external services are automatically infallible.

### 34.3. Bounded Confirmation Scenario

If a compromised DB role had permission to disable DB auditing, and DB logs vanish from that timestamp onward, you cannot conclude "no SELECT seen = zero reads." Raise uncertainty and prioritize containment, credential rotation, and privacy escalation per risk.

## 35. Privacy-Preserving Investigation and Reporting

A data-access investigation risks **causing a second data leak** if investigators export raw customer data to prove the incident.

### 35.1. Data Minimization Principles

- Use stable pseudonymized IDs in timelines/case reports.
- Never place raw DB rows or tokens into public issue trackers.
- Cite only fields necessary to distinguish data classes.
- Keep full raw evidence in restricted stores.
- Audit every access to evidence.
- Use aggregate counts when subject lists aren't needed.
- Share subject lists only with privacy/support over approved channels.
- Account for cross-border transfers/third-party tooling per policy.
- Apply proper retention/legal holds and secure deletion upon expiry.

### 35.2. Hashing IDs Is Not Always Anonymous

If deterministic hashing uses low-entropy keys, IDs can be brute-forced or joined with public datasets. Choose pseudonymization endorsed by the privacy team, with key controls and documented join purposes.

### 35.3. Never Pull Unrelated People's Data Yourself

Knowing a SQL query could read all customers does not authorize an investigator to re-run it on production to view sample records. Use authorized access and forensic copies; when enumerating data subjects is needed, coordinate with data owners/legal to bound scope.

## 36. Communication Template: Facts, Potential, Unknown, Next Steps

A structured internal status update:

> **Investigation status:** Confirmed injection-affected execution path on build and timeframe X. **Confirmed:** N successful query events under DB role Y, correlated with M API requests via trace IDs; row volumes delivered to clients cannot be inferred from this alone. **Potential:** Views A/B holding data class Z lie within effective permissions. **Unknown:** Number of subjects/fields returned because result-body logs were not captured at the time; correlating gateway/exports and per-tenant ownership evidence. **Containment:** Feature X disabled and DB permissions narrowed, verified at runtime. **Next:** Complete evidence review with privacy/legal and test the fixed build.

This is a language template with no real figures; populate specifically after gathering evidence. In general reports, cite only minimal data and evidence IDs.

### 36.1. Avoid Unproven Absolute Statements

Avoid:
- "Nobody read the data" when access logs are missing.
- "Attacker dumped the entire DB" when only SQL errors appeared.
- "Only 1 user" when token reuse/shared exports exist.
- "Safe because WAF blocked" while vulnerable code stays active.
- "No breach because data is encrypted at rest" when queries can return plaintext.

### 36.2. When Information Changes

When new logs emerge, issue a versioned/dated assessment revision documenting what changed conclusions and who approved; never silently alter final reports or erase prior assessments.

## 37. Case Study A: SQL Injection in Multi-Tenant Order Reporting

### 37.1. Architecture

An API lets tenants view reports:

```text
GET /api/reports?status=PAID&sort=created
  -> auth principal + tenant
  -> report query builder
  -> PostgreSQL read role
  -> JSON response or background export
```

Upon code review, the team finds `sort` concatenated directly into `ORDER BY` in an older release. The vulnerable build ran for 12 days prior to hotfix. The investigative question is **not** "can raw sort be concatenated?"—that is confirmed—but **which report data did actors access during the exposure window**.

### 37.2. Simulated Evidence Set

| Evidence | Observation | Unknowns |
| --- | --- | --- |
| `EV-A1` deployment | Build V held raw sort from day D1 to D12 | Traffic across all replicas? |
| `EV-A2` gateway | 24 requests with unapproved sort across 3 sessions | Any alternate bypass paths? |
| `EV-A3` application | 8 requests reached repository query | Any queries from background workers? |
| `EV-A4` DB audit | 6 successful statements, 2 parser errors | Rows returned unlogged |
| `EV-A5` output | 3 responses have pseudonymized record IDs and tenant markers | Remaining responses |
| `EV-A6` object storage | One report file created; download unverified | Link recipients, caches |
| `EV-A7` DB grants | Read role can access 4 report views | Which views were actually queried? |

Values are **illustrative only**, not real evidence.

### 37.3. Separating Three Conclusions

**Confirmed:**
- Vulnerable code path existed.
- 6 DB statements matching events executed cleanly.
- 3 responses contained identifiable data per forensic test evidence.
- One report artifact was created.

**Potential:**
- Other views under the DB role might fall in scope if query structure allowed access.
- One report artifact could have been shared/downloaded if a signed URL existed.

**Unknown:**
- Rows/fields in the 3 uncaptured responses.
- Report download status if object/CDN data-plane logs are absent.
- Whether worker executions occurred outside API trace coverage.

**Never write:** "All 4 views were exfiltrated" just because the role held rights and 6 queries ran.

### 37.4. Next Investigation Steps

1. Verify original SQL query text/AST and query IDs on the **historical build**.
2. Map views/columns and tenant ownership.
3. Correlate gateway bytes and app serializer outputs.
4. Check object GET/download events and signed URL issuance.
5. Inspect session/token identities and actors.
6. Classify confirmed/potential fields/subjects.
7. Fix raw sort via business allowlist; keep value bindings.
8. Write positive/negative regression tests.
9. Privacy/legal review of scope and notification needs.

### 37.5. Root Fix Does Not Alter Historical Evidence

Example post-fix query builder:

```javascript
const SORTS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});

function buildSort(sortKey) {
  if (
    typeof sortKey !== "string" ||
    !Object.hasOwn(SORTS, sortKey)
  ) {
    throw new TypeError("Unsupported sort");
  }
  return "ORDER BY " + SORTS[sortKey];
}
```

This fix prevents raw input from choosing SQL syntax in new code; it **does not prove** pre-hotfix requests didn't read data. IR and remediation must be tracked independently.

## 38. Case Study B: NoSQL Filter Injection and Tenant Access Rights

### 38.1. Architecture

A REST API accepts a JSON filter. Code:

```javascript
// DO NOT DO:
async function findOrders(db, req) {
  return db.collection("orders")
    .find(req.body.filter)
    .toArray();
}
```

The raw filter object can contain query operators. The app originally intended searching by `status` inside the current tenant.

### 38.2. Investigation Goes Beyond the HTTP Request Body

Inspect:
- Graph of client-selectable fields/operators.
- Driver/server query API version.
- DB credentials/roles.
- Actual query filter/aggregation events.
- Which results and fields were serialized.
- Actual tenant ownership of returned documents.
- Pagination/projection/result caps.
- Downstream cache/analytics consumers.

A POST JSON with an unknown operator returning 400 may be an **attempt** blocked by schema validation. Only when query operations reach the DB with altered semantics do grounds for exploitation exist.

### 38.3. Simulated Forensic Assessment

```yaml
dataset: orders
issue: untrusted_filter_structure
confirmed:
  - route_accepted_generic_filter
  - database_query_reached
  - response_schema_includes_order_ids
potential:
  - cross_tenant_query_scope_due_to_missing_fixed_tenant_filter
unknown:
  - actual_tenant_ownership_of_uncaptured_result_rows
  - count_of_distinct_records_returned
next_steps:
  - join_pseudonymized_result_ids_with_tenant_catalog
  - review_server_query_audit_and_cache
  - deploy_typed_filter_builder
```

Never write "cross-tenant disclosure confirmed" before correlating resource ownership and output evidence.

### 38.4. Remediation

- Input schema accepts only approved fields/types.
- Fixed operators, typed query builder.
- Tenant identity from authenticated context.
- Never merge raw `req.body.filter` into trusted objects.
- Projection, pagination, and aggregation cost limits.
- Tests with two test tenants proving results never mix.
- Alert when unapproved operators are rejected without logging raw sensitive payloads.

**Lesson:** "JSON is data" is false once it becomes a NoSQL query DSL. Yet a potentially dangerous filter object does not prove specific records reached the client.

## 39. Case Study C: Stored XSS on a Support Request Page

### 39.1. Flow

```text
Customer submits note
  -> database
  -> support dashboard renders note as raw HTML
  -> employee opens dashboard in authenticated browser
  -> browser may execute script with origin privileges
```

A note record holds data capable of running as markup/script. The central post-discovery question is **which browser sessions loaded the note, whether scripts executed, and which resources browsers accessed**.

### 39.2. Evidence Sources

| Source | What it tells | What it doesn't know alone |
| --- | --- | --- |
| Note DB record/version | Content and save timestamp | Who opened it |
| Admin page access logs | Which sessions loaded the route | Whether payload actually rendered |
| Frontend release history | Which builds had `innerHTML` | Browser execution across all clients |
| CSP reports | Some blocked actions | Full browser coverage |
| Client telemetry | Runtime events if collected | Every script behavior |
| API access logs | Which session called which API | Who drove the call |
| Egress/proxy/CDN logs | Requests and bytes | Data meaning without payload evidence |
| Identity events | Session/token anomalies | Disclosed data fields |

### 39.3. Data Access Scope

**Potential:** customer cases and API resources the support role could access in affected sessions. **Confirmed** only with evidence of:
- Payload/script execution.
- Unintended API calls or DOM reads.
- Responses/secrets materialized in traces.
- Data sent to unauthorized recipients.

You cannot say "every support agent was compromised" just because the dashboard held an affected note; nor rule out impact just because CSP reports are empty.

### 39.4. Browser Security Controls Affecting Scope

- `HttpOnly` shields cookies from direct JS reading, yet browsers still send authenticated requests.
- CSP/Trusted Types can block some sinks/actions depending on policy and browser support.
- Same-origin controls govern reading responses.
- App-specific authorization governs API resources.
- Browser/network exfiltration restrictions require separate evaluation.

### 39.5. Actions

- Stop the unsafe render path or sanitize/encode per context.
- Preserve affected notes and version history in the evidence store.
- Inspect affected browser sessions per authorized forensic process.
- Narrow session/token scopes and rotate if needed.
- Correlate API calls and external requests.
- Write stored-XSS regressions with synthetic admin/test accounts.
- Privacy/legal review if possible data access via privileged browsers occurred.

**Lesson:** For XSS, **the browser session is the execution context**; server-side DB access logs cannot tell whether browser scripts accessed user data.

## 40. Case Study D: XML Import, XXE, and Object Storage Credentials

### 40.1. Flow

A worker parses XML from partner uploads, holding rights to read an object storage prefix and write records to the DB. A vulnerable XML parser can fetch external resources under certain configs.

### 40.2. Illustrative Events

- `EV-D1` API logs XML upload from a test partner.
- `EV-D2` Queue emits job ID `job-5`.
- `EV-D3` Worker logs show the XML parser began processing `job-5`.
- `EV-D4` Egress proxy logs an unusual request to a network destination outside approved feeds.
- `EV-D5` Cloud data-plane logs were not enabled at that time.
- `EV-D6` Worker service identity can read `bucket/report-prefix`.

**Observed:** an outbound request from the worker matching the time window while the XML parser path ran. If correlation is strong enough, resource-fetch behavior is confirmed. **Unproven:** whether object storage contents or metadata credentials were read/transmitted.

### 40.3. Why Missing Object Data-Plane Audits Increase Uncertainty

Cloud control-plane logs may run while omitting individual object GETs. Seeing zero `GetObject` events because data-plane logging was off **does not prove zero reads**. Must:
- Confirm exact audit configs at incident time.
- Gather supplemental network/proxy/app logs.
- Verify accessible resource prefixes and credential scopes.
- Assess parser logic and potential file/cloud API calls.
- Constrain conclusions where payload visibility lacks.

### 40.4. Fix and Privilege Reduction

- Disable DTD/external entities/resource resolution.
- Parser byte/depth/timeout limits.
- Network egress default-deny and isolated workers.
- Minimal IAM/storage prefix access.
- Avoid mounting unnecessary credentials.
- Controlled regression tests with local fake resolvers/endpoints.
- Monitor async job retries and exporter paths.

**Lesson:** An outbound event is a vital indicator yet does not prove data theft by itself; require effective identity permissions + actual file/object access evidence.

## 41. Case Study E: Prompt Injection Into an Agent With Search and Notification Rights

### 41.1. Architecture

```mermaid
flowchart LR
    A["Untrusted RAG document"] --> B["LLM agent"]
    B --> C["Tool authorization policy"]
    C --> D["Search tool"]
    C --> E["Notification tool"]
    D --> F["Tenant-private documents"]
    E --> G["Approved external provider"]
    H["Audit tool arguments and results"] --- C
```

An untrusted document asks the agent to send private content to an out-of-task recipient. Questions are **whether the agent suggested the tool call, the tool ran, data was read, and notifications actually went out**.

### 41.2. Example Evidence Chain

| Event | Interpretation |
| --- | --- |
| Model output holds send proposal | Attempt/instruction influence; not yet an action |
| Tool policy denies | Action blocked, assuming no alternate route |
| Search tool runs under tenant A | Data access within tool scope; check resource IDs |
| Tool returned private document | Data materialized into agent context |
| Notification tool args contain private marker | Possible unauthorized disclosure intent |
| Provider accepted send | Outbound delivery event; validate recipient/payload |
| Provider delivery confirmed | Increases confidence in external disclosure |

A text reply "Sent" from the model **is nowhere near as trustworthy as provider audits**.

### 41.3. Token/Context Retention

Investigate:
- Was retrieved data kept in prompt/context logs?
- Under which contract did model providers/processors receive data?
- Which tracing/training/retention settings applied at incident time?
- Did tool adapters log full arguments/results?
- Did cross-tenant caching/context reuse occur?

Never claim the model "permanently memorized" data or the provider "trained" on it just because text entered context. Rely on platform configurations/contracts and real evidence.

### 41.4. Remediation

- Data classification and tenant authz at retrieval.
- Tool schema/operation allowlists.
- Human approval for sensitive outbound actions.
- No generic HTTP capabilities.
- Minimal secrets in context.
- Prevent untrusted content from modifying trusted tool policies.
- Test synthetic prompt-injection attempts with tool audits.
- Network egress/proxies as a backstop.
- Logging/retention minimization.

**Lesson:** Separate **model proposed action** from **tool execution** and **recipient disclosure**, just as SQL query attempted differs from results returned.

## 42. Case Study F: CSV Export Turned Into an Unintended Public Object

### 42.1. Context

A reporting endpoint lets users choose filters. The query is parameterized, yet authorization lacks tenant scoping. Results export to CSV in object storage, and a signed URL goes to the caller.

The issue may be **BOLA/IDOR**, not SQL injection, even if spotted during an injection test campaign.

### 42.2. Classifying the Data Path

1. Filter input is syntactically valid.
2. Query runs and returns 500 rows.
3. Worker builds CSV object.
4. Object ACL or signed link is created.
5. User receives URL.
6. User sends GET; provider logs record download.
7. Which fields/subjects are in the file?

To confirm cross-tenant disclosure, link:
- Authenticated user/tenant.
- Query result records and ownership.
- Export object version/contents or validated metadata.
- Access events from users/recipients.
- Data class classification.

### 42.3. An Evidence-Backed Conclusion

> "An export file created by job J held 12 record IDs belonging to tenant B, while the job-creating principal belonged to tenant A. Storage auditing confirmed the signed URL was accessed cleanly from the corresponding session. Verified field scope includes `id`, `status`, and `amount`. No evidence exists yet for other exports in the investigation window, though logs from one worker replica are missing 20 minutes."

This is a **synthetic template** illustrating phrasing, not a real event.

### 42.4. Beyond Data Access Lies CSV Formula Injection

If CSV holds user-controlled cells and opens in spreadsheets, values may be interpreted as formulas depending on the spreadsheet app. That is **another downstream injection sink** needing safe CSV export policies. Yet when assessing current data access, never equate "CSV file exists" with "CSV formula executed on the recipient's machine."

## 43. Anti-Patterns: Easily Wrong Forensic Conclusions

| Anti-pattern | Reasoning flaw | Correct approach |
| --- | --- | --- |
| DB role has SELECT so all tables were read | Capability ≠ usage | Statement/result evidence |
| One SQL parser error = data exfiltration | Syntax error is only a signal | Query execution + output traces |
| Gateway 200 = actor got sensitive data | Response content unknown | Serializer/output evidence |
| DB scanned 1M rows = 1M rows leaked | Scanned ≠ returned | Row/materialization/response semantics |
| HTTP bytes = PII bytes | Bodies include metadata/compression | Data class/projection evidence |
| Query success = client got results | App can drop/filter | Correlate downstream |
| No outbound Internet = no exfil | HTTP responses, approved SaaS, caches | Map all output channels |
| No logs = no events | Retention/sampling/tampering | Evidence coverage assessment |
| First observed attack = first ever attack | Logs are time-bounded | Earliest possible exposure |
| Current DB grants = historical grants | Permissions changed | Historical configs/audits |
| Hotfix tests = prod unaccessed earlier | Does not reflect the past | Historical artifact analysis |
| SQLi and BOLA are one | Different trust boundaries | Root-cause classification |
| One object GET = user read whole file | Partial/retries/client consumption | Data-plane event interpretation |
| Object created = downloaded | No download evidence | Separate output stages |
| Provider accepted = receiver opened | Delivery states differ | State accurately |
| Model says "sent" = tool sent | Model is not system-of-record | Tool/provider audits |
| One OOB callback = RCE | Only confirms outbound request/resolution | Bound conclusions |
| Token issued = token used to read data | Issuance ≠ action | IAM/data-plane access logs |
| Token revoked = data access determined | Containment ≠ forensic assessment | Continue timeline review |
| Browser page load = XSS executed | CSP/sink/browser behavior varies | Runtime/API evidence |
| HttpOnly cookie = XSS has zero impact | Same-origin requests still run | Browser capability analysis |
| Encrypted disk = SQL result encrypted | Queries can return plaintext | Data-in-use analysis |
| Masked views always protect | Roles may bypass | Historical effective rights |
| Anonymized aggregates always harmless | Sensitive stats can be inferred | Privacy impact review |
| Hashed IDs are anonymous | Re-identification risk | Approved pseudonymization |
| "Not observed" = "ruled out" | Coverage gaps | Explicit confidence categories |
| All sessions on same IP = one actor | NAT/CDN | Verified principals/sessions |
| Sum retries into unique records | Overcounting | Dedup by stable IDs |
| Replay exploits on production | Causes impact/evidence pollution | Isolated verified tests |
| Dump tables to count affected users | Creates secondary privacy risk | Metadata/pseudonymized queries |
| Check primary DB logs only | Replicas/caches/workers differ | Asset-wide collection |
| Alerts on 2 dashboards = 2 independent sources | Same pipeline | Track provenance |
| A `500` = zero commits | Side effects before error | Transaction/queue evidence |
| Conclude RCE whenever SSTI exists | Engine/capabilities vary | Confirm actual execution |
| Inspect raw logs in public tickets | Leaks PII/tokens | Restricted evidence store |
| Join events by exact timestamps | Clock skew/queue delays | Windows + trustworthy IDs |
| Treat worst-case as confirmed | Misstates impact | Potential vs. confirmed |
| Wait for 100% record count to inform legal | Risks missing deadlines | Early escalation with unknowns |
| Pick regulatory deadlines by gut feel | Jurisdictional variation | Legal/privacy determination |

## 44. Incident Response Checklist: Determine Data Access

### A. Incident Activation, Scope, and Evidence Preservation

1. Are incident ID, commander, service/data owners, and IR/security contacts set?
2. Were privacy/legal notified early if sensitive data might be impacted?
3. Do hypothesized injection vectors have evidence and identified parsers/sinks?
4. Are vulnerability, observed exploitation, and confirmed data impact separated?
5. Do active-exploit containments have owners and verification?
6. Do containment actions have timestamps and change records?
7. Is the earliest possible vulnerable deployment window established?
8. Is first observed attempt logged separately from first confirmed impact?
9. Were UTC/timezones/clock skew and log ingestion delays checked?
10. Are involved services, workers, regions, and blue-green versions listed?
11. Are ephemeral logs/memory/process events at immediate risk of loss?
12. Is evidence preserved intact with integrity digests/sources/collectors?
13. Are evidence store access controls and chain of custody enforced?
14. Are retention/legal holds applied per policy?
15. Avoided replaying exploits on production or reading out-of-scope secrets?
16. Avoided dumping raw customer data into issue trackers/CI artifacts?

### B. Data Access Flows and Effective Privileges

17. Mapped entry point→parser→sink→data source→output?
18. Inventoried HTTP, batch jobs, queues, stored filters, and exports?
19. Checked alternate ingress/egress/worker paths?
20. Are build/driver/ORM/parser versions **at incident time** known?
21. Were feature flags/configs/middlewares at that time recorded?
22. Are authenticated principals, tenants, and credential identities verified?
23. Avoided using client IP or spoofable headers as sole actor identity?
24. Evaluated DB/service account effective grants and role inheritance?
25. Reviewed views, stored procedures, security-definer functions, and row-level security?
26. Inventoried read replicas, search indices, caches, and object storage?
27. Scoped actual network egress and cloud IAM roles per workload?
28. Distinguished service principals from human user principals?
29. Assessed delegation from APIs to workers/providers/tools?
30. Verified application field/resource/tenant authorization separately from injection?
31. Does the data classification catalog match the historical schema?
32. Distinguished public, tenant-private, sensitive, and credential classes?
33. Recorded affected datasets and owners?
34. Assessed data encryption/masking/tokenization at data-in-use points?
35. Examined browser-origin/session capabilities for XSS?

### C. Query Execution and Results

36. Is there evidence requests actually reached the interpreter?
37. Separated attempted vs. executed queries?
38. Checked DB query logs/audit coverage per version/replica?
39. Correlated SQL query text/AST, parameters, views, and predicates?
40. Inspected actual NoSQL filters/pipelines or search DSLs sent?
41. Checked stored routine/dynamic query behaviors?
42. Used rows scanned/affected/matched/returned with accurate semantics?
43. Verified how many rows the app/driver materialized if evidence exists?
44. Avoided using HTTP status/response bytes as proof of PII returned?
45. Reviewed GraphQL operation/resolver/field-level outputs?
46. Separated cache hits from fresh DB queries?
47. Checked for query/result side effects despite HTTP 500?
48. Checked transaction commits/rollbacks and queued external actions?
49. Checked filesystem, object/API access when vectors are command/SSTI/XXE?
50. For prompt injection, checked actual tool calls/denials rather than model self-reports?
51. Linked stored/async second-order consumers back to initial events?
52. For browser XSS, separated page load, script execution, and API access?
53. Checked abnormal session token/credential usage?
54. Tracked writes/deletes/role changes alongside reads?

### D. Outputs and Identifying Recipients

55. Mapped API responses, exports, object storage, CDNs, and third-party channels?
56. Interpreted gateway/CDN bytes by layer/compression/partial responses?
57. Separated object created, link issued, GET event, and download?
58. Verified recipient principals/tenants and resource ownership?
59. Properly categorized email/webhook accepted/delivered/opened?
60. Avoided treating network flows alone as exfiltrated data?
61. Considered approved SaaS destinations with wrong accounts/buckets/recipients?
62. Checked ingress HTTP responses as a data exit channel?
63. Verified output schema/field projections and actual sensitive classes?
64. Checked whether cached data or report artifacts were downloadable via public links?
65. Avoided double-counting the same records/customers across retries/exports?
66. Have deduplication/pseudonymization methods for unique subject counts?
67. Distinguished counts of records/subjects/fields/bytes?
68. Reported uncertainty when output bodies or object read logs are absent?

### E. Evidence Quality, Uncertainty, and Triage

69. Does every conclusion cite evidence IDs/sources/time spans?
70. Documented sampling/retention/ingestion gaps?
71. Assessed whether the actor could alter/delete evidence sources?
72. Distinguished independent corroboration from dashboards sharing one source?
73. Correlated via trusted request/query/job IDs rather than timestamps alone?
74. Handled session/query ID reuse and namespaces/regions?
75. Separated earliest possible exposure from first observed events?
76. Backed minimum confirmed exposure with direct evidence?
77. Backed maximum plausible scope with assumptions and privileges?
78. Avoided presenting "not observed" as "ruled out"?
79. Kept confidence and impact severity as two separate axes?
80. Clearly stated unexcludable hypotheses/data gaps?
81. Avoided inventing statistical confidence percentages?
82. Evaluated log tampering, missing replicas, and cloud data-plane logging?
83. Do record counts have provenance and counting semantics?
84. Do unknowns have owners and next actions?
85. Does the case report keep history/versions after evidence updates?

### F. Remediation, Notifications, and Incident Closure

86. Root cause injection fixed at the right parser/sink?
87. Regression-tested SQL parameterization/typed builders/allowlists?
88. Tested OS argv, XML parsers, HTML encoding, and tool policies per vector?
89. Narrowed DB/cloud/service credentials and permissions where needed?
90. Treated WAF/network egress as defense in depth, not fix replacements?
91. Rolled out fixed artifacts across APIs/workers/replicas/regions?
92. Historical investigation not "closed" merely because a patch deployed?
93. Data access scope presented as confirmed/potential/unknown?
94. Privacy/legal reviewed notification obligations per jurisdiction/contracts?
95. Communicated promptly despite remaining uncertainty where policy mandates?
96. Incident severity based on impact/exposure, not just CVSS/finding type?
97. Evidence kept out of public reports and issue trackers?
98. Post-containment access logs, monitoring, and alerting audited?
99. Proposed improvements for audit/result correlation next time?
100. Closure includes approved assessment, residual risk, and follow-up owners?

**Checklists are not conclusion generators.** Checking off "reviewed DB logs" does not mean DB logs proved returned rows. For each key conclusion, attach **evidence, semantics, timezone, coverage, and limitations**.

## 45. Self-Assessment Questions

1. Why can't "Determine data access" be solved with a list of DB tables?
2. Distinguish reachable, permitted, attempted, executed, materialized, disclosed, and exfiltrated.
3. What does a database account holding `SELECT` on an entire schema prove?
4. Why is "query succeeded" insufficient to say the client received data?
5. How do rows scanned differ from rows returned?
6. Can `COUNT(*)` create privacy impact even though it returns one number?
7. Why are HTTP 200/500 not infallible access oracles?
8. Why does zero outbound Internet traffic not prove zero data leakage?
9. Can CORS and egress firewalls replace authorization?
10. Which containment actions can destroy volatile evidence?
11. When must containment precede forensic preservation?
12. Which fields does an incident evidence manifest require?
13. What does a SHA-256 digest prove and not prove?
14. Why can copying raw logs into public tickets cause a secondary incident?
15. How does earliest possible exposure differ from first observed attack?
16. Which clock/timezone/sampling issues distort timelines?
17. Why not use client IP as a verified actor ID?
18. How do request IDs, trace IDs, DB query IDs, and job IDs link together?
19. Why do pooling/retries complicate correlation?
20. Why might DB audits log statements without logging result rows?
21. How do query fingerprints help, and what are their limits?
22. How can read replicas leave primary DB audits missing evidence?
23. How do high-privilege stored procedures alter data access scope?
24. Where do historical DB grants differ from current grants?
25. Which two layers are row-level security and application tenant predicates?
26. Why can a single GraphQL endpoint harbor many data access paths?
27. How can a raw MongoDB filter alter query scope?
28. Can a search index hold data differing from the primary DB?
29. How can OS command injection read data without touching SQL?
30. Does SSTI always equal RCE and full data access?
31. What does an XXE outbound callback prove and not prove?
32. Why not read real credentials to "test SSRF" on production?
33. How can browser stored XSS extract data even when cookies are `HttpOnly`?
34. Is a support user's page view enough to confirm an XSS script executed?
35. Can empty CSP reports rule out XSS across all browsers?
36. Is a model saying "notification sent" sufficient evidence of tool execution?
37. How do agent tool proposed vs. allowed vs. executed vs. delivered differ?
38. When a tool calls an approved SaaS endpoint, which unauthorized disclosures can still happen?
39. Why does object created differ from object downloaded?
40. Is signed URL issuance enough to conclude a file was downloaded?
41. How does HTTP `206 Partial Content` affect byte calculations?
42. How does provider email accepted differ from delivered/opened?
43. Why can object storage control-plane logs miss data-plane reads?
44. How must second-order injection be traced from source records to workers?
45. How do you avoid double-counting retries or multi-exported records?
46. Is a 2.4 MB HTTP response automatically 2.4 MB of leaked PII?
47. How does data classification help distinguish fields/subjects?
48. How does maximum plausible exposure differ from minimum confirmed exposure?
49. Why does "not observed" not equal "ruled out"?
50. Without sufficient evidence, should you invent a confidence percentage?
51. Why does encrypted-at-rest not ensure query results stay encrypted?
52. How can a masked view be bypassed under another DB role?
53. When do aggregates carry privacy implications?
54. When sensitive data may have leaked, why must privacy/legal join before every row is counted?
55. How should a status update present confirmed/potential/unknown?
56. Does a high technical-severity vulnerability automatically prove production exploitation?
57. Why should data-access forensics use timestamped read-only snapshots?
58. What is the weakness of a current snapshot when investigating last week's queries?
59. What if an attacker could alter logs or disable auditing?
60. Difference between compromised token capability and actual token use?
61. When should credentials rotate before knowing full data impact?
62. How can a successful `UPDATE` cause integrity impact without reading data outward?
63. What to do when crawler/WAF blocks mean zero backend traces exist?
64. Why does a deployed hotfix not automatically close the historical data-access investigation?
65. Why must a report of 100 users state how subject IDs were deduplicated?
66. In a multi-tenant SQLi case, what evidence is needed to state "cross-tenant data disclosed"?
67. In a stored XSS case, what evidence identifies affected sessions and APIs?
68. In an XML/XXE worker case, how do network flow events and object storage GETs differ?
69. In a prompt injection case, where is the trusted system-of-record?
70. With what artifacts and open questions should a 12-step runbook close?

## 46. Summary

**Determine data access** in incident response is an **evidence-based reconstruction method**, not guessing from the severity of a vulnerability's name. In injection incidents, untrusted data can enter SQL/NoSQL, OS commands, LDAP/XPath, templates, HTML/browsers, XML, or tool workflows; yet **access capability**, **executed operations**, **materialized data**, **data sent to unauthorized principals**, and **external exfiltration** are distinct concepts.

Trustworthy investigations establish **historical vulnerable windows**, **effective permissions at incident time**, **data inventories and classifications**, **request/identity/query/job correlations**, and **output recipients** across HTTP/APIs, DBs/replicas, caches, search indices, object storage, queue workers, emails/webhooks, browsers, and cloud tools. Keep original evidence, UTC timelines, chain of custody, privacy minimization, and explicit **missing data/sampling**. Never treat HTTP 200, one successful query, one outbound connection, or one model reply as self-sufficient proof of exfiltration.

Conclusions should carry at least two tiers: **minimum confirmed exposure** backed by concrete evidence and **maximum plausible scope** grounded in rights/paths/data with assumptions. Unknowns must be presented as **unknowns or not observed within specified coverage**, never forced into "did not happen." When sensitive data is at risk, engage **IR, privacy, legal, and service/data owners** early to evaluate obligations and containment without waiting for perfect forensics; never apply one notification deadline across all jurisdictions.

Alongside investigating, fix injection roots at the exact parser boundaries: **prepared statements, typed NoSQL filters, safe argv, XPath variable binding, context-aware output encoding, XML parser controls, and tool authorization**, paired with tenant/resource authorization, least privilege, network isolation, and monitoring. Hotfixes reduce current risk, **without replacing historical data-impact determination**. Every confirmed finding should become a security regression test, and every major evidence gap should drive audit/correlation/retention improvements.

**Final question:** "For each data class and each involved principal, do we know **what the actor could do, what they actually did, which data crossed which boundaries, who the recipients were, and what still lacks sufficient evidence to conclude**—all traceable to verified evidence and assumptions?"
