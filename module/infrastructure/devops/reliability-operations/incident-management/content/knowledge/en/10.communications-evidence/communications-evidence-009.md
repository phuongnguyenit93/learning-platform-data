# Redacting Personal Data, Credentials, and Sensitive Content

During a production incident, responders must share logs, distributed traces, dashboards, screenshots, deployment details, and transaction statuses to quickly identify impact. These artifacts can contain **personal data**, **authentication credentials**, and **sensitive internal information**: tokens in HTTP headers, session cookies, emails, phone numbers, transaction IDs, URLs carrying signed strings, request bodies, IP addresses, SQL errors with parameter values, internal hostnames, or even customer details in call recordings.

An engineer pasting a raw log line into an incident channel can accidentally expose secrets to dozens of people; a dashboard screenshot placed in an external report can disclose customer lists; a trace attached to a postmortem may still carry authorization headers even after the main display was masked. Conversely, stripping all identifiers indiscriminately prevents the team from **linking requests – traces – actions – outcomes**, impairing service recovery and post-incident analysis.

This lesson belongs to the **Communications and Evidence** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module develops capabilities in detection, impact classification, Incident Command organization, investigation, mitigation, and recovery verification, while training emergency communications, blameless postmortems, runbook improvements, and response drills. The focus here is **sharing enough evidence to act while disclosing only minimum information to the right audience**, preserving provenance and verifiability within permitted bounds.

> **Principle:** Never distribute sensitive data first and redact afterwards. Follow **classify → define purpose/recipients → minimize → redact or substitute appropriately → verify output → share via properly permissioned channels → manage retention and revocation**. For exposed secrets, redacting copies alone is insufficient; evaluate revocation/rotation and investigate exposure scope.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize personal data, credentials/secrets, and sensitive internal content across logs, traces, dashboards, screenshots, incident documents, and exports.
2. Distinguish **redaction**, masking, pseudonymization, tokenization, hashing/HMAC, aggregation, and encryption, along with each technique's limits.
3. Determine sharing levels by audience: authorized technical responders, war room, leadership, customers, and postmortem reports.
4. Produce sanitized evidence artifacts that retain timestamps, event types, request/trace correlation, scope, metrics, and necessary diagnostic value.
5. Design safe handling for Authorization headers, cookies, API keys, signed URLs, request payloads, SQL/exception logs, and distributed traces.
6. Execute a verification workflow before sending files, links, or screenshots; catch secondary leak paths like metadata and prior versions.
7. Handle a case where **credentials or personal data were accidentally shared**, following organizational response and escalation procedures.
8. Hand off controlled evidence sources supporting Incident Command, recovery verification, communications, and blameless postmortems.

## 2. Classifying Data Properly Before Sharing

What needs protection is not limited to fields explicitly named `password`. Many seemingly ordinary technical attributes can identify people, reconstruct sessions, or reveal system internals.

| Category | Examples that can appear during incidents | Typical risk |
| --- | --- | --- |
| **Direct personal data** | Full names, emails, phone numbers, addresses, system-assigned personal IDs | Identity exposure, unauthorized contact, privacy loss |
| **Linkable data** | User/account IDs, IPs, device IDs, session IDs, locations, access history, user-linked traces | Re-identification across other systems or combined datasets |
| **Contextually sensitive personal data** | Health records, financial info, children's data, precise locations, communication contents | Particularly severe consequences if leaked |
| **Credentials** | Passwords, API keys, access/refresh tokens, session cookies, private keys, signing secrets, recovery codes | Impersonation, unauthorized access, abusing service permissions |
| **Credentials embedded in links** | URLs carrying tokens, temporary access signatures, credential query parameters | Anyone receiving the link can exercise the embedded permissions |
| **Confidential business content** | Payment payloads, orders, partner data, contracts, customer conversion rates | Business data leak, breach of confidentiality obligations |
| **Sensitive operational details** | Topology, hostnames, private endpoints, defense architecture, network configs, privileged account names | Increases exploitation risk or widens attack surface |
| **Security/investigation intel** | IOCs, undisclosed vulnerabilities, sensitive access logs, suspected intrusion evidence | Obstructs investigation or aids adversaries if disclosed early |

Whether a specific field counts as `"personal data"` or `"sensitive data"` also depends on **context, linkability, legal regulations, contracts, and organizational policy**. For example, an IP or user ID might not contain a person's name in that log line, yet still links to an individual when joined with account tables. Never assume an encrypted or hashed ID is completely anonymous.

### 2.1. When Does "Non-Sensitive" Data Become Sensitive?

Suppose an incident document contains three separate facts:

- A pseudonymized `customer_id`.
- A transaction timestamp precise to the millisecond.
- A small market where only one customer transacted at that time.

Each piece looks harmless alone, yet combined, someone with access to another source can pinpoint the exact user. This is **re-identification risk through data linkage**. Always inspect the whole evidence package, not just line-by-line scans for emails or phone numbers.

### 2.2. Secrets Can Hide in Fields Not Named "Secret"

Commonly overlooked sources:

- `Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, and custom authentication headers.
- URLs with `access_token`, `key`, `signature`, `code`, or credentials in the URL userinfo section.
- Connection strings, environment variables, command-line arguments, config dumps, CI/CD logs, and Kubernetes Secret references.
- Exception messages printing entire requests, SQL bind parameters, stack traces with local variables.
- HTTP query strings, request/response bodies, webhook payloads, message queue bodies.
- Trace span attributes, baggage, custom labels, exemplars, and log attachments.
- QR codes, terminal scrollback, browser address bars, or credential management screens in screenshots/videos.
- Export files with hidden worksheets/columns, metadata, comments, or older snapshots.

**Field names are not security controls.** A JSON object named `debug_info` can still hold a bearer token. Conversely, not every token-looking string is a live credential; when unsure, treat it provisionally as sensitive and ask the owner to verify.

## 3. Deciding "Who Needs to Know What" Instead of Sharing One Copy With Everyone

The goal of redaction is not making data useless, but **preserving what recipients need to do their job**. One incident may require multiple versions at differing detail levels.

| Audience | Objective | Appropriate information | Should not be included by default |
| --- | --- | --- | --- |
| **Authorized Technical Lead / SME** | Investigate requests and dependencies | Metrics/queries, trace IDs, error codes, config revisions, correlation IDs; raw evidence in restricted stores when genuinely required | Usable credentials, unnecessary customer payloads |
| **Incident Commander and war room** | Prioritize, assign, track recovery | Impact, scope, action status, safe evidence refs, and owners | Full personal data dumps, private keys, raw requests |
| **Communications Lead** | Draft internal/customer updates | Affected journeys, regions, status, update milestones, certainty levels | Headers, internal endpoints, PII-bearing queries, unapproved security hypotheses |
| **Leadership / business units** | Assess impact and support decisions | Verified impact scale, risks, progress, owners | Detailed customer lists when aggregate counts suffice |
| **Customers / public** | Know affected features and handling status | Approved wording, clear language, no root cause speculation | System internals, other users' data, partner data |
| **Internal postmortem** | Learn and improve systems | Timeline, decisions, sanitized facts, hypotheses, and limits | Raw payloads with PII or tokens when unnecessary for the lesson |
| **Authorized Security/Privacy/Forensics** | Assess/handle security risks, preserve evidence | Primary evidence in restricted storage, audits, metadata, dedicated workflows | Ad-hoc copies lacking proper permissions or chain of custody |

**Never equate `"internal channel"` with `"safe to share everything."`** War rooms can include support teams, partners, and new joiners with varying needs and clearances. Verify ACLs/recipients before pasting images or attaching files.

### 3.1. Practical Three-Tier Document Model

One way to organize an incident:

1. **Restricted source evidence:** necessary raw logs, traces, dumps, query payloads; stored in systems with access controls, retention, and audits.
2. **Sanitized evidence:** redacted/field-stripped excerpts retaining timestamps, request correlation, versions, error types, and source refs; used in incident documents and technical discussion.
3. **Stakeholder-safe summary:** impact scope, actions, certainty level, and update schedule; free of unnecessary detail.

A dedicated tier can be added for security/legal-workflow data. These tiers are **organizational patterns**, not replacements for official enterprise data classification and access controls.

## 4. Distinguishing Data Protection Techniques

Different techniques deliver different protection levels and traceability.

| Technique | How it works | Suitable when | Risks / limitations |
| --- | --- | --- | --- |
| **Redaction / removal** | Removes all sensitive content from shared copy, often replacing with a label | Credentials, unnecessary PII, highly sensitive content | Can break correlation if correlation IDs are also wiped |
| **Partial masking** | Masks some characters, e.g., keeping only last four digits when policy permits | Operators need minimal object recognition | Remaining characters may still be sensitive or guessable; avoid on secrets |
| **Pseudonymization** | Replaces identifiers with representative codes mappable inside protected systems | Need to track the same request/user across steps | Still re-identifiable; mapping table/keys must be controlled |
| **Tokenization** | Replaces data with tokens, mapping held in a token vault | Need consistent IDs without exposing raw values | Token vault or detokenize privileges become sensitive points |
| **Plain hashing** | Transforms data into a one-way digest | Matching high-entropy values under suitable threat models | Emails/phones/small IDs fall to dictionary attacks; hashing **does not anonymize PII by itself** |
| **HMAC / keyed deterministic transform** | Computes keyed tag for stable linkage | Need consistent correlation without exposing raw IDs | Key/mapping must be managed; outputs remain pseudonymous in many contexts |
| **Aggregation** | Replaces detailed records with group counts/rates | Impact notices, executive dashboards | Tiny groups can still reveal individuals; loses per-request debugging detail |
| **Generalization / bucketing** | Coarsens timestamps, geography, age… | Individual granularity unneeded | Can hide signals if overly broad; attribute combos can still re-identify |
| **Encryption** | Encrypts data at rest/in transit, decrypts by privilege | Protecting stored raw evidence | Does not hide content from authorized decryptors; not a substitute for redaction when sharing |

### 4.1. When to Use Placeholder Labels Instead of Values

For credentials, the safest approach in shared copies is usually **removing the entire value**:

~~~text
Authorization: <REDACTED:CREDENTIAL>
Cookie: <REDACTED:SESSION_COOKIE>
database_password: <REDACTED:SECRET>
signed_url: <REDACTED:SIGNED_URL>
~~~

Do not keep the start/end of a token just `"for convenience,"` because even partial tokens or query parameter names add risk, and credential types vary in properties. If the team must tell **whether two tokens are identical**, use a safe surrogate tag generated by an approved mechanism rather than handing out raw fragments.

### 4.2. Preserving Correlation Without Personal Identifiers

Suppose you need to know whether three checkout errors belong to the same account. Use a stable pseudonymous label inside the evidence package:

~~~text
account_ref: ACCOUNT-PSEUDO-017
trace_id: TRACE-SAFE-42
event: payment_authorization_timeout
service: checkout-api
region: sg
observed_at_utc: 2026-10-14T10:05:12Z
~~~

`ACCOUNT-PSEUDO-017` is only a sample surrogate here. In real systems, mappings must be generated/managed by approved mechanisms—never copy the mapping table into the war room. **Trace IDs** and **request IDs** also require scrutiny: if an ID lets broadly accessible tools look up an account or embeds customer data directly, it is not automatically safe to share widely.

Often, a helpful pattern is keeping an **incident-system-assigned event/case ID** and holding raw trace IDs in restricted evidence storage so authorized reviewers can trace back when needed.

### 4.3. Why Regex or Plain Hashing Alone Is Insufficient

Regexes looking for emails or card-like strings **miss** nested JSON, URL encoding, base64, non-standard fields, nested attributes, UTF-8 variants, or binary files. Unsalted SHA-256 hashes of emails fall easily to trials against common email lists. Renaming `customer_email` to `id` while keeping the value intact **is not redaction**.

A more reliable approach is an **allowlist** of fields required for the task, redacting at the source or before telemetry exits systems, combined with context checks and output testing. For free-text fields, pair detectors, review, and access restrictions; never trust a single filter to catch all secrets.

## 5. Data Flow During an Incident: Where Leaks Easily Happen

A secret logged in one trace can replicate across multiple tools without responders noticing.

~~~mermaid
flowchart LR
    A["Application / requests / logs"] --> B["Telemetry collector"]
    B --> C["Log / trace / metric backend"]
    C --> D["Queries/exports/screenshots"]
    D --> E["Incident document"]
    E --> F["Chat / tickets / email"]
    E --> G["Postmortem"]
    G --> H["Stakeholder reports"]
    I["Secrets / personal data"] -. "can leak into" .-> A
    I -. "can leak into" .-> D
~~~

The control point is **before data is copied or widened in audience**. For example, even after editing a paragraph in an incident document, chat previews, edit history, attachments, or prior exports may still hold the secret. Deleting a message in the original channel **does not guarantee** the data vanished from backups, notifications, caches, or audit logs.

### 5.1. Prefer Stripping Sensitive Data at the Source

If the app logs full `Authorization` headers, configure logging/instrumentation **not to collect that header value in the first place**, rather than waiting for an incident to manually redact it. Commonly configurable points:

- HTTP server/client logging: keep only method, route template, status code, duration; omit raw headers/bodies by default.
- OpenTelemetry/span attributes: avoid placing user identifiers and bearer tokens into baggage/custom attributes.
- Reverse proxies/service meshes: configure redaction before exporting access logs; restrict query strings.
- Exception/error reporting: never attach full objects containing request bodies, credentials, or DB parameters.
- CI/CD and automation: platform secret masking and restricted debug output; remember masking may miss encoded or transformed variants.
- Application instrumentation: separate business-safe identifiers from customer PII and credentials.

When changing logging mid-incident, recognize it may **reduce investigation visibility** or impact performance. IC/Technical Lead should approve, log timestamps, and monitor effects; preserve critical permitted evidence before modifying if it does not hinder recovery.

### 5.2. When Raw Evidence Is Genuinely Required

An engineer investigating fraud or payment failures may need a raw request within a very narrow scope. The right mechanism is **access-controlled storage, justified access, access logging, and proper retention**—never sending raw payloads over chat `"so everyone can look quickly."` General summaries carry only reference IDs and redacted facts.

Security/forensics data may follow dedicated preservation rules; never delete originals just to `"clean up"` if preservation duties apply. Redaction applies to **shared copies**, not arbitrarily destroying protected source evidence.

## 6. Logs: Preventing Leaks via Requests, Exceptions, and Queries

Logs frequently carry sensitive data because many frameworks serialize entire request or exception objects.

### 6.1. High-Risk Log Example

Values below are **dummy strings only, unusable for authentication**:

~~~text
2026-10-14T10:05:12Z WARN checkout-api
route=POST /checkout
customer_email=example-user@example.invalid
account_id=ACCOUNT-EXAMPLE-17
Authorization="Bearer TEST_ONLY_NOT_A_VALID_TOKEN"
Cookie="session=TEST_SESSION_PLACEHOLDER"
payment_reference=TEST_ORDER_REFERENCE
exception="timeout while authorizing payment"
trace_id=TRACE-EXAMPLE-42
~~~

Sending this verbatim into a war room—even if demo tokens here are harmless—mirrors a risky real-world habit. In production, auth and cookie fields may hold live credentials; emails and account IDs link identities.

**Safer minimized version for timeout diagnostics:**

~~~text
2026-10-14T10:05:12Z WARN checkout-api
route=POST /checkout
subject_ref=SUBJECT-PSEUDO-017
auth_present=true
authorization=<REDACTED:CREDENTIAL>
cookie=<REDACTED:SESSION_COOKIE>
payment_reference=<REDACTED:BUSINESS_IDENTIFIER>
error_type=payment_dependency_timeout
trace_ref=EVIDENCE-TRACE-42
region=sg
source_ref=E12 (restricted log query with absolute UTC range)
~~~

Keep `auth_present=true` only when knowing `"header existed"` genuinely helps and does not itself become a sensitive signal in context. `trace_ref` is an incident-document ID, not automatically a raw trace ID safe for broad sharing.

### 6.2. Do Not Strip Necessary Diagnostic Value

A record useful to Incident Command should preserve **non-sensitive, relevant fields**:

| Retain when needed | Rationale |
| --- | --- |
| Event time UTC, service, route template, region | Pinpoints where and when errors occurred |
| HTTP status/error type, reviewed exception class | Groups failure mechanisms |
| Version/build digest or change ID | Links rollouts and configurations |
| Duration/latency, retry count | Evaluates timeouts and retry storms |
| Safe correlation surrogate/ref | Connects logs–traces–decisions within permitted scope |
| Sample size, query, time range, and source | Confirms observation boundaries |
| Redaction status and owner | Shows what review level the copy underwent |

Do not retain full URLs if a **route template** like `POST /checkout/{id}` suffices. Full URLs can embed account IDs or query credentials. Never paste raw SQL bind parameters; record query fingerprints or error classes unless specific permissions and needs apply.

### 6.3. Common Log Redaction Oversights

- Redacting email while leaving `user_id` and timestamp that point to the same person.
- Redacting `Authorization` while leaving `X-Custom-Auth` or cookies intact.
- Redacting request bodies in error logs while trace span attributes still hold the body.
- Redacting one line while an exception stack prints multi-line payloads further down.
- Replacing a password with `********` while leaving the full connection string in the same log.
- Attaching unredacted logs to a file or channel first, then editing only the visible chat message.
- Regex-truncating tokens at a dot while JWT headers/payloads remain decodable.
- Screenshotting dashboard rows containing PII before applying filters.

When raw logs must be inspected for verification, do so inside **permissioned viewers** and never pipe raw values into unapproved tools or destinations.

## 7. Distributed Traces, Metrics, and Dashboards: Sensitive Data Lives Beyond Logs

### 7.1. Traces and Baggage

Traces can carry:

- Full HTTP URLs, query strings, methods, statuses.
- Custom attributes: `user.email`, `account.id`, `request.payload`, `authorization`.
- Cross-service baggage/context, which can propagate sensitive attributes everywhere.
- DB statements, bind variables, message bodies, and resource names.
- Trace IDs linking to query UIs with broader permissions than the document.

Establish an **allowlist** of attributes for exports or sharing—never assume `"traces are technical data so they're safe."` A trace in a postmortem may need only operation, service, duration, status, disclosable dependency name, error type, timestamp, and minimized correlation ID.

### 7.2. Metric Labels and Cardinality

Teams sometimes accidentally attach `email`, `phone`, `customer_id`, full URLs, or tokens as metric labels. This both **explodes cardinality/observability costs** and risks leaking PII when dashboards are shared. Instead:

- Use route templates instead of full paths containing IDs.
- Use approved regions, services, versions, error classes, and cohorts.
- Never use tokens, user IDs, or session IDs as direct labels without proper design and approval.
- For per-customer analysis, use permissioned business sources or properly pseudonymized IDs.

### 7.3. Dashboards Can Leak via Tooltips and Panel Variables

An aggregate chart may not print emails on the line itself, yet hover tooltips, legends, drill-downs, or dropdowns can reveal customer names/IDs. When capturing screenshots:

1. Select the time range, metric, filters, and aggregation level needed for the goal.
2. Inspect legends, table rows, hover tooltips, dashboard variables, and the browser address bar.
3. If redaction is needed, strip data at the **export generation layer**; never slap an overlay rectangle onto a graphic with hidden layers/text underneath.
4. Check the final output for metadata or original URLs carrying secrets.
5. Keep primary links in restricted storage; broad documents use safe links or Evidence IDs.

Never erase axes, timezones, units, or sample counts while redacting. If redaction renders a chart uninterpretable, replace it with a **reviewed summary table** or share separately with an authorized group.

## 8. Screenshots, Exports, Attachments, and Links

### 8.1. The Trap of "Drawing a Black Box Over an Image"

A black rectangle **placed as an overlay layer** inside a doc or slide may leave underlying text selectable, copyable, or toggleable. Properly flattened raster exports reduce that risk, yet you must still inspect **thumbnails, EXIF/metadata, crop margins, raw originals in attachments, OCR/text layers, and version history**.

For PDFs, editors may offer **true redaction** that removes underlying content; drawing shapes over a PDF is usually **insufficient**. Use organizationally approved tools and verify the final output file—never assume safety from `"looks covered on screen."`

### 8.2. Verification Checklist by Artifact Type

| Artifact | Common leak points | Pre-sharing check |
| --- | --- | --- |
| Screenshot | Browser URL, tab titles, tooltips, notifications, sidebars, table PII | Zoom and inspect entire image, crop strictly, flatten, inspect file |
| PDF/report | Text layers, hidden objects, comments, annotations, revision history | True redaction with proper tool; test copy/search on final file |
| CSV/JSON | Hidden columns, nested fields, free-text, identifiers | Field allowlist, drop payloads, scan content and schema |
| Spreadsheet | Hidden sheets, cells, comments, connections, external links | Export minimal summary copy and inspect actual file |
| Video / screen recording | Brief token popups, clipboard, spoken secrets, attendee list | Watch entire clip and check metadata; prefer reviewed clips or text summaries |
| Log/trace export file | Headers, bodies, attributes, multi-line exceptions | Review/redact whole file; check nested, encoded, and sample rows |
| Dashboard permalink | Token/query params, `"anyone with link"` sharing, rolling time window | Verify URL, ACL, link expiry, and absolute time range |
| Chat/ticket attachment | Previews, old versions, notifications, quoted replies | Send only reviewed copies; check recipients and surviving copies |

A log link might **contain no credentials** yet still grant viewers access to raw PII. Always enforce recipient permissions rather than just tidying up a URL. Conversely, a self-authorizing signed URL must be treated like a credential—never put it in a broadly shared postmortem.

### 8.3. "Redacted and Ready" Applies to a **Specific Copy**

When creating a sanitized copy, record:

- Copy ID: `E14-SANITIZED-v2`.
- Which raw evidence it derived from, and when.
- Who created it and who reviewed it per process.
- Which field categories were removed/transformed.
- Where the shareable copy lives and target audience.
- Any investigative limits introduced by redaction.

Never edit an `"immutable"` investigation raw source directly unless policy dictates. If corrections are needed, generate a new version and deprecate/replace links to the old shared copy per workflow while keeping audit trails.

## 9. Redaction in War Rooms, Decision Logs, and Communications

During severe outages, teams communicate rapidly. Time pressure increases the temptation to paste a sensitive string into a general channel `"so everyone can look right now."` The **central incident hub** needs upfront conventions: coordination channels hold only what is needed to coordinate; raw sensitive data lives and is accessed strictly inside dedicated tools.

### 9.1. Recording Decisions Without Exposing Payloads

A decision log never needs raw tokens or failing customer accounts. Example:

| Field | Appropriate value |
| --- | --- |
| **Decision ID** | `D04` |
| **Timestamp** | `2026-10-14T10:18:00Z` |
| **Question** | sg checkout 5xx elevated; temporarily bypass provider P branch? |
| **Evidence** | E04 error rate; E07 timeout trace (sanitized copy); E09 consistency checks |
| **Rationale** | Checkout journey degraded; root cause unconfirmed |
| **Approver** | Incident Commander within delegated authority |
| **Executor** | Payments Lead; action A05 |
| **Scope limits** | sg region and approved cohort only; no out-of-scope user data mutations |
| **Risks** | Retries/duplicate transactions, backup capacity, idempotency behavior |
| **Verification** | Success rate, latency, synthetic checkout, transaction reconciliation, backlog |
| **Sensitive data** | Reference only to E07 raw in restricted storage; no copied request bodies |

This template supports coordination while preserving provenance: authorized engineers can open E07, while progress trackers read the sanitized version.

### 9.2. Emergency Communications: Reduce Detail, Not Honesty

| Risky phrasing | Appropriate phrasing |
| --- | --- |
| "Customer [name] with email [address] failed payment 12 times" | "A subset of checkout transactions is failing; affected user scope under verification" |
| "Payment service API token [value] encountered errors" | "Team detected anomalies in dependency authentication flow; sensitive details moved to restricted channel" |
| "Here is the customer request body, everyone take a look" | "Trace E07 shows timeout at authorization step; raw copy sits in restricted storage" |
| "Probably broken by whoever rotated the secret at 09:50" | "Audit records rotation at 09:50; relationship to symptoms under investigation" |
| "Everything is redacted, feel free to send to anyone" | "Copy E07-S2 reviewed for audience X; do not broaden sharing scope unilaterally" |

**Reducing sensitivity does not mean hiding severity.** Updates must clearly state affected journeys, progress, confirmed bounds, and update schedules—without disclosing individual customer identities or credentials.

### 9.3. Channels Requiring Clear Boundaries

- **Incident document:** has ACLs, owners, version history, and restricted evidence links. Summaries retain only E/D/A IDs and safe numbers.
- **War room/chat:** never paste tokens, passwords, raw customer payloads; use restricted-storage links or redacted descriptions.
- **Ticket/issue tracker:** check who has access, whether tickets sync externally, and retention rules.
- **Email/calendar/recordings:** recipient lists can be broad, auto-forwarded, or long-lived; never attach raw dumps for convenience.
- **Status page/customers:** approved by Communications Lead/IC or authorized roles; avoid internal endpoints and other users' data.
- **Third-party/AI analysis tools:** submit data strictly per organizational usage policies, contracts, permissions, and protection settings; never paste secrets or PII into unapproved services.

If tools auto-generate link previews, log-snippet bots, or cross-workspace syncs, check **data replication scope** before putting sensitive data into the source channel.

## 10. Pre-Sharing Evidence Handling Workflow

This workflow applies to artifacts from monitoring, log stores, tracing backends, screenshots, CSVs/JSONs, and tickets. Steps may be streamlined in a war room, yet **permission and data controls** should never be skipped.

~~~mermaid
flowchart TD
    A["Need to share incident evidence"] --> B["Identify recipients and question to answer"]
    B --> C["Select minimum data, check classification"]
    C --> D{"Contains credentials, PII, sensitive data?"}
    D -- "Uncertain" --> E["Restrict access, ask owner/Privacy/Security to review"]
    D -- "Yes" --> F["Remove/mask/tokenize/aggregate appropriately"]
    D -- "No" --> G["Verify context, source, metadata, and ACL"]
    E --> F
    F --> G
    G --> H{"Final copy safe for target group?"}
    H -- "No" --> F
    H -- "Yes" --> I["Save sanitized version and provenance"]
    I --> J["Share permissioned link + Evidence ID"]
    J --> K["Monitor retention, access, and feedback"]
~~~

### Step 1 — State Purpose and Audience

Write one sentence: `"Technical Lead needs to determine whether timeouts happen at provider P or gateway during 10:04–10:10 UTC."` That makes clear the team needs **error types, trace spans, durations, and versions**—not emails, cardholder data, or access tokens.

If the audience is customers, the question might be `"Which service is affected and when is the next update?"`—requiring zero raw traces.

### Step 2 — Query a Narrow Scope at Source

Prefer querying by **service/route/time window/region/safe trace ID** inside authorized systems. Never export a whole month of logs when 50 requests across 5 minutes suffice. Use structured field selection or allowlists first, especially on nested JSON and trace attributes.

**Keep raw data** inside approved systems under proper retention; generate a **separate sanitized copy** to share. Never stage raw dumps in a broadly accessible temp folder hoping to redact later.

### Step 3 — Pick Technique by Risk

| Question to solve | Needed data | Suggested handling |
| --- | --- | --- |
| Checkout error magnitude | Status, route, region, request count and rate | Aggregate across large enough groups; drop individual customers |
| Which span timed out for one request | Span/operation, duration, error code, source ref | Drop headers/body, keep safe trace ref |
| Do multiple retries belong to same transaction | Stable linkage across events | Pseudonymous transaction ref with restricted mapping |
| Which version was deployed | Version, digest, config revision, deployment ID | Save change IDs; strip credentials from pipeline logs |
| Was a cookie/session exposed | Existence/type of secret, data flow path | Write `SESSION_COOKIE_PRESENT` only; investigate raw in restricted zone |
| Need to report affected customer count | Aggregate count with clear method and limits | Aggregate; assess small-cohort risks and uncertainty |
| Investigate suspected data exposure | Specialist raw evidence | Security/Privacy/Forensics workflow, special ACL; never disclose ad hoc |

If engineering needs durable correlation, determine the **minimum sufficient linkage**. For example, use a pseudonym scoped to a single incident rather than a cross-system permanent pseudonym unless required and approved.

### Step 4 — Sanitize Structured and Free-Text Fields

A reliable pattern for safe JSON is **constructing a fresh output object** containing only approved fields, rather than running one regex over the entire raw payload:

~~~json
{
  "incident_id": "INC-20261014-061",
  "evidence_id": "E07-S1",
  "event_time_utc": "2026-10-14T10:05:12Z",
  "service": "checkout-api",
  "route_template": "POST /checkout",
  "region": "sg",
  "http_status": 503,
  "error_type": "payment_dependency_timeout",
  "duration_ms": 920,
  "auth_header": "<REDACTED:CREDENTIAL>",
  "subject_ref": "SUBJECT-PSEUDO-017",
  "trace_ref": "TRACE-EVIDENCE-42",
  "source_ref": "RESTRICTED-E07",
  "sanitization": "allowlisted-fields-and-reviewed"
}
~~~

This is an **illustrative sanitized output**, holding no real data. In practice, if knowing whether an auth header existed is unnecessary, **drop the `auth_header` field entirely**—even safer than a placeholder.

For stack traces and free text, inspect nested strings, multi-line logs, encoded fields, and chained exceptions. Whenever filter output cannot be trusted, **do not send the raw snippet**; replace with a summary describing the error and link the ACL-protected source for those who genuinely need it.

### Step 5 — Verify the Final Artifact

Inspect **the exact file or link recipients will view**, not just the editor canvas:

- Are any literal tokens, JWTs, cookies, connection strings, passwords, or signed links left over?
- Are emails, phone numbers, account/transaction IDs, IPs, or unnecessary sensitive data present?
- Do nested attributes, text layers, comments, hidden sheets, thumbnails, metadata, filenames, or access URLs retain raw values?
- Do placeholders collide in ways that make one request look like multiple users or vice versa?
- Are metrics, axes, timezones, scope, and sampling warnings intact to prevent misinterpretation?
- Does the file embed links to raw evidence with overly broad permissions or embedded tokens?
- Do actual recipients hold exact—not excessive—permissions? Can they reshare externally?

Before wide sharing or when handling high-sensitivity data, a **second reviewer** may be required by policy. During active user impact, the IC should organize brief, role-appropriate reviews so checks never become a bottleneck delaying recovery.

### Step 6 — Record Provenance and Publish Within Scope

A sanitized copy should record ID, origin, creator, reviewer (if needed), timestamp, purpose, and categories redacted. Raw copies stay permission-restricted elsewhere.

Example:

~~~text
E07-S2:
  derived_from: E07-RAW (restricted)
  created_at_utc: 2026-10-14T10:20:00Z
  owner_role: On-call SRE
  reviewed_for: Incident war room
  changes: removed auth/cookie/body; replaced customer ID with incident-scoped ref
  access: Incident responders only
  quality: trace timing/service/error remain verifiable
~~~

Never declare `"anonymization guaranteed"` merely because a file is tagged `sanitized`. Redaction quality depends on **the recipients and their ability to combine datasets**.

## 11. Verifying Whether a Redacted Copy Still Poses Risk

Redaction must be checked for both **information leakage** and **operational accuracy**. Optimizing only one side creates failures on the other.

### 11.1. Two Evaluation Dimensions

| Dimension | Verification questions |
| --- | --- |
| **Security / privacy** | Do direct credentials or PII remain? Can individuals be re-identified via field combos? Are hidden metadata or originals present? |
| **Investigative utility** | Are timestamps, event types, error classes, region/route/version, source links, and needed correlation intact? |
| **Accuracy** | Do numbers/units/sample counts remain accurate after aggregation, with lost-detail caveats noted? |
| **Traceability** | Can authorized users locate raw data via Evidence ID without widening access to others? |
| **Copy control** | Are unreviewed previews, attachments, or older v1/v2 copies still shared? |
| **Lifecycle** | Who owns it, how long must it be kept, and when will access be revoked? |

### 11.2. Testing with Synthetic Data

When building filters, use **synthetic fixtures—never live credentials—to verify**:

- Are authorization headers, cookies, and query credentials stripped?
- Are three-level nested JSON objects, arrays of objects, and multi-line exceptions handled?
- Are URL-encoded and alternate encodings of test strings detected or dropped at source?
- Does free-text testing cover fake email/phone examples in varied formats?
- Are attachment metadata, filenames, text layers, and hidden contents checked?
- Does output keep correlation surrogates **consistent within needed scope** without exposing mappings?

Never put real secrets into unit tests, public issues, or code repos to test masking. Clean test runs **do not guarantee perfection** across unknown formats; combine schema allowlists, access controls, and risk reviews whenever sources evolve.

### 11.3. Nested-Field Test Example

Hypothetical raw source:

~~~json
{
  "service": "checkout-api",
  "status": 503,
  "request": {
    "route": "/checkout",
    "headers": {
      "Authorization": "TEST_ONLY_NOT_A_VALID_TOKEN",
      "X-Extra-Auth": "FAKE_SECRET_VALUE"
    },
    "body": {
      "contact": "example-user@example.invalid",
      "note": "customer requested callback"
    }
  },
  "error": {
    "type": "timeout",
    "message": "payment dependency did not respond"
  }
}
~~~

A filter stripping only `request.headers.Authorization` **is insufficient**: `X-Extra-Auth`, `contact`, and free-text `note` remain. For analyzing timeout rates, a reasonable output might be simply:

~~~json
{
  "service": "checkout-api",
  "route_template": "/checkout",
  "status": 503,
  "error_type": "timeout",
  "source_ref": "E07-RAW-RESTRICTED"
}
~~~

If knowing whether multiple requests share the same customer is needed, add an **incident-scoped pseudonymous ref** from an approved system—never the raw email.

## 12. If a Secret or Personal Data Was Accidentally Exposed

A secondary incident can erupt mid-outage: someone accidentally pastes an API key into the war room, uploads PII-bearing raw logs to an overly broad ticket, or sends a PDF with unredacted underlying text. When that happens, **deleting the message cannot be treated as "resolved."**

### 12.1. Prioritized Response Workflow

1. **Stop further spread.** Do not paste the secret again in a `"correction"` message or explanatory screenshot. Restrict sharing / disable public links if authorized and per procedure.
2. **Notify the right teams.** Escalate to Security/Privacy/Incident Commander and the credential/data owner per policy. State risk type, channel, timestamp, recipient scope—**never repeat raw values** in broad reports.
3. **Evaluate whether the secret is live.** If usable, the owner and Security determine revocation/rotation/session invalidation, key replacement, privilege reduction, or isolation based on secret type and operational impact.
4. **Assess rotation fallout.** Revoking an active production secret can trigger an outage; coordinate cutover plan, owner, blast radius, and verification under emergency workflows.
5. **Determine exposure scope.** Who could view or received it, which bots ingested it, do previews/caches/notifications/exports/backups exist? Use audit logs and access records—never assume `"only the sender saw it."`
6. **Preserve appropriate evidence.** Keep event metadata and investigation sources per Security/Privacy/forensics demands; never destroy primary evidence when preservation obligations apply.
7. **Remove or replace the exposed copy where feasible.** Revoke permissions, replace links/files, apply supported deletion/redaction; explicitly document the limitation that copies may still exist.
8. **Track and communicate under proper authority.** Determine whether internal, customer, or regulatory notifications apply under relevant rules; never promise `"every copy was wiped."`
9. **Fix systemic causes.** Add source telemetry filtering, bot guardrails, training, policy reviews, and leak-handling drills.

If **personal data without credentials** leaks, still classify sensitivity, verify scope, restrict exposure, notify Privacy/Security, preserve audits, and evaluate notification requirements under policy/law. Never use a token-rotation checklist as a substitute for a privacy assessment.

### 12.2. Distinguishing Related Yet Distinct Exposure Incidents

| Situation | Immediate goal | Must not be overlooked |
| --- | --- | --- |
| **Live API key sent to broad channel** | Prevent abuse, revoke/rotate, and reduce privileges if needed | Inspect key usage logs, dependent systems, and safe replacement steps |
| **Logs with customer names/emails exported to wrong ACL** | Halt sharing, assess exposed data/recipients and access permissions | Privacy assessment, copies, and notification duties if applicable |
| **PDF looks blacked out yet text remains underneath** | Revoke distribution, create truly redacted copy, check recipients | Test final file with search/copy and distribution history |
| **Raw trace sits in properly permissioned internal store** | Confirm access/retention fit purpose | Never make link public or paste raw into broad postmortem |
| **Team discovers tokens were logged for days** | Bound telemetry scope holding secrets and retention age | Rotate/revoke if needed; fix source instrumentation and valid retention |

### 12.3. Logging a Leak Event Without Repeating the Secret

An entry might read:

> "SEC-E01 — 10:27 UTC, a record containing **service access credential data** was pasted into an incident channel broader than intended. Raw value is not reproduced in this document. Security notified via restricted channel; assessing credential validity, viewer scope, and authorized revocation plan. Audit/source links saved in restricted case record."

Never write `"revoked"` before the owner executes and confirms it. Separate detection time, initial exposure time, sharing-stop time, revoke/rotate time, and impact assessment time.

## 13. End-to-End Scenario: Checkout Errors, Trace Containing PII and Tokens

This is a **hypothetical scenario for learning**; all IDs and sample data belong to no real system. The Checkout API in Singapore sees rising HTTP 503 after a gateway deployment. The team opens `INC-20261014-061`, defines initial scope, and needs to send a failing trace to Payments SME to separate timeout errors from auth errors.

### 13.1. Observations and What Should Be Shared

| UTC time | Event | Appropriate data handling |
| --- | --- | --- |
| 10:02 | CD job releasing gateway v2.7.1 finishes | Deployment ID and artifact digest; cause unconcluded |
| 10:05–10:10 | sg checkout 5xx rises in metric window | E01: PromQL/query, rate, denominator, version, and region |
| 10:08 | Alert triggered | E02: alert rule and detection time |
| 10:11 | IC assigns Technical Lead and Payments SME | D01: owners, investigation objective |
| 10:13 | SME locates failing trace containing `Authorization` and contact in span attributes | E03-RAW: raw trace in restricted storage |
| 10:15 | SRE builds E03-S1 for war room | Stripped headers/payload, kept span/duration/status |
| 10:18 | IC reviews E01 and E03-S1, approves evaluating mitigation options | D02: root cause unconfirmed |
| 10:22 | SRE discovers an older export link with overly broad permissions | SEC-E01: restrict link and escalate per workflow |

At 10:13, **never send the raw trace over chat** just because the SME asks urgently. If the SME is authorized on the source, provide a link to restricted storage under proper ACL; otherwise create E03-S1 answering `"which span timed out, what latency, what status."`

### 13.2. Structure of a Trace Before and After Sanitization

**Hypothetical source E03-RAW (inactive test strings only):**

~~~text
trace_id = TRACE-TEST-42
span = checkout.payments.authorize
start = 2026-10-14T10:09:14.000Z
duration = 920ms
status = ERROR timeout
http.route = POST /checkout
http.request.header.authorization = TEST_ONLY_NOT_A_VALID_TOKEN
http.request.header.cookie = TEST_SESSION_PLACEHOLDER
user.email = example-user@example.invalid
customer.account_id = ACCOUNT-EXAMPLE-17
payment.amount_minor = 145000
payment.currency = VND
~~~

For investigating timeouts, **sanitized copy**:

~~~text
evidence_id = E03-S1
source_ref = E03-RAW (restricted)
trace_ref = TRACE-EVIDENCE-42
span = checkout.payments.authorize
start = 2026-10-14T10:09:14.000Z
duration = 920ms
status = ERROR timeout
http.route = POST /checkout
region = sg
authorization = <REDACTED>
cookie = <REDACTED>
user_contact = <REMOVED>
customer_account_id = <PSEUDONYMIZED_IF_NEEDED>
payment_amount = <REMOVED_NOT_RELEVANT>
sanitized_at_utc = 2026-10-14T10:15:00Z
~~~

If **monetary amount** is genuinely needed to check whether failures hit only large transactions, consider an appropriate bucket (e.g., `"high-value tier"`) per policy and check re-identification risk; never publish exact transaction amounts by default.

### 13.3. When the Team Still Needs to Link Logs and Traces

Technical Lead says: `"We need to know if three traces share the same account; wiping account ID stops us from telling."` The Scribe can coordinate with the owner to issue an **incident-scoped account reference**:

| Raw identity | Shared copy |
| --- | --- |
| Appears only in restricted system | `SUBJECT-PSEUDO-017` |
| Mapping kept in approved service/vault | Never copy mapping to war room |
| Every event tied to that account | Same `SUBJECT-PSEUDO-017` within defined scope |
| Broader postmortem | May retain only transaction group counts, dropping pseudonyms |

This is **pseudonymization**, not full anonymization. Anyone with access to the mapping or raw source can re-identify; controlling the mapping and its retention is part of the solution.

### 13.4. A Mistaken Copy and How to Correct It

Suppose at 10:22 someone discovers `E03-export-before-redaction.csv` was shared in a broadly readable ticket. The team must not assume the file is safe just because E03-S1 in the incident document was fixed.

Response steps:

1. Scribe marks **the old CSV deprecated and unusable**, without repeating its link in broad updates.
2. Incident Commander and Security/Privacy Owner are notified via restricted channels.
3. Owner inspects which field categories the file held and who could access it; evaluates whether embedded credentials are live.
4. Per procedure, revoke permissions or replace the file where feasible, while preserving required evidence/audits.
5. If live credentials were exposed, owner evaluates revocation/rotation and verifies dependent systems.
6. Produce safe E03-S2 noting `derived_from`, timestamp, and audience; review content before resending.
7. Log an action item to add guardrails: allowlist-based trace exports and alerts when headers/payloads enter sharing tools.

**Never declare `"no more leak"` merely because one link was revoked.** Evaluate copies, notifications, downloads, and pre-existing permissions.

### 13.5. Continuing the Primary Incident Response

Even with a data-leak workstream active, availability goals must remain tracked. The IC assigns clear owners to both tracks so leak handling does not cause 5xx mitigation to stall. Decision/action logs maintain:

- D02: checkout error mitigation, owner, and verification criteria.
- SEC-E01: data/credential exposure risk, response team, and restricted channel.
- E01/E03-S1: technical decision facts containing no raw secrets.
- E04: post-action metrics and synthetic checkout passing runbook thresholds before declaring recovery.

Customer availability updates usually omit internal technical details; if the exposure event triggers notification duties, content and timing must be assessed separately by authorized roles under applicable rules.

## 14. Access Policy, Retention, and Auditability

### 14.1. Controls Across the Lifecycle

| Phase | Required control |
| --- | --- |
| **Collection** | Who can run raw queries; extract minimum scope; identify logs/traces holding PII |
| **Storage** | Approved repository; encryption/access logging when policy requires |
| **Sanitization** | Raw and sanitized copies tagged separately; who transformed, method, timestamp |
| **Sharing** | Channels/recipients/ACLs; forbid links broader than approved audience |
| **Handoff** | Incoming owner holds matching access; source links valid, expiration clear |
| **Postmortem** | Postmortem holds minimum facts; source refs carry proper permissions |
| **Expiration** | Retention/deletion per policy, with approved preservation exceptions when needed |

This lesson sets no universal `"standard retention period"` for all data. Logs, traces, customer records, security evidence, and postmortems follow **different policies, contracts, and legal mandates**. Never extend PII storage arbitrarily for postmortem convenience, nor destroy evidence when Security/Legal holds apply.

### 14.2. Technical Limits of Deletion

Redacted content can persist in:

- Document version history.
- Exports/attachments inside chat or tickets.
- Forwarded emails, notifications, preview caches.
- Backups or already downloaded copies.
- Search indexes and the sharing platform's own logging/monitoring.

Therefore, for **mis-shared** data, work with system admins and Security/Privacy to establish realistic controls; never promise total erasure across every copy without ability to verify.

### 14.3. Recording Audits Without Further Spreading Secrets

An audit entry can record:

- Incident ID, Evidence ID, sanitized version.
- Categories of data removed, without raw values.
- Creator/approver roles, UTC timestamps, target channels, ACLs.
- Event IDs for permission revocation, rotation, or corrections.
- Storage path of restricted source evidence.
- Known limits: `"Cannot confirm whether downloaded copies exist"` if accurate.

This helps investigation and postmortems—never treat it as another secret list to paste into broad channels.

## 15. Common Pitfalls and Fixes

| Symptom | Consequence | Fix |
| --- | --- | --- |
| `"It's internal, raw logs are fine"` | Exposes PII/tokens to people without need | Enforce need-to-know, restricted storage, sanitized summaries |
| Stripping only fields named `password` | Misses tokens/cookies/secrets in URLs, headers, bodies | Schema allowlist and scan nested/free-text fields |
| Masking only part of an access token `"for recognition"` | Partial credentials still carry risk | Remove entire value; use secret refs if needed |
| Unkeyed email hashing treated as anonymous | Dictionary attack / re-identification | Assess threat model; use proper pseudonymization and ACLs |
| Wiping all IDs including request/trace | Breaks correlation across facts | Use incident-scoped safe refs and protected mappings |
| Pasting PII, then editing or deleting message | Previews, history, and copies remain | Sanitize **before sending**; treat as leak if already sent |
| Drawing black boxes on PDFs | Underlying text layer still copyable/searchable | True redaction and test final output |
| Cropping image while tab URL still holds token | Leaks signed URL or session query | Inspect full image, browser chrome, and metadata |
| Checking main chart only, forgetting tooltips/legends | Leaks customer IDs via panels | Review variables, tables, labels, and exports |
| Redacting names while keeping exact time/location for tiny cohort | Re-identification via attribute combo | Aggregate/bucket appropriately and check small cohorts |
| Sharing raw trace links with everyone | Grants payload access broadly | Restricted links; sanitized copies in general channels |
| Deleting copied message after token leak | Secret remains usable for access | Escalate, assess revoke/rotate, and verify |
| Mass rotation without checking dependencies | Triggers secondary outage | Owners and Security coordinate safe key cutover |
| Saying `"all deleted"` after removing one file | Misjudges exposure scope | Note limits on downloads, backups, caches, and audits |
| Copying raw PII tickets into postmortem | Long-term PII leak to broad audience | Summary with ref IDs; raw remains in restricted store |
| Sanitized copy omits numbers/time range | Cannot verify cause or outcome | Retain measurement method, scope, source ref, and limits |
| Using live data to test redaction | Creates new leak paths | Use synthetic fixtures; review outputs and ACLs |

## 16. Hands-On Exercise: Handling Sensitive Data in a War Room

### 16.1. Hypothetical Scenario

Operations is investigating `POST /checkout` errors. An engineer is about to paste the simulated payload below into a channel containing SRE, Support, Payments SME, and partner representatives. **All values are synthetic placeholders unusable for authentication.**

~~~json
{
  "ts": "2026-10-14T14:11:09Z",
  "service": "checkout-api",
  "route": "POST /checkout",
  "region": "sg",
  "http_status": 503,
  "duration_ms": 1150,
  "headers": {
    "Authorization": "Bearer TEST_ONLY_NOT_A_VALID_TOKEN",
    "Cookie": "session=TEST_SESSION_PLACEHOLDER",
    "X-Client-Auth": "FAKE_AUTH_VALUE"
  },
  "customer": {
    "email": "test-person@example.invalid",
    "phone": "TEST_PHONE_NUMBER",
    "account_id": "ACCOUNT_TEST_0007"
  },
  "payment": {
    "order_id": "ORDER_TEST_0091",
    "amount_minor": 145000,
    "currency": "VND"
  },
  "error": {
    "type": "dependency_timeout",
    "target": "payments-provider-connector"
  },
  "trace_id": "TRACE_TEST_34"
}
~~~

### 16.2. Tasks

1. Classify at least **eight fields** into credentials, personal/linkable data, sensitive business data, or retainable technical data.
2. Produce a **war-room sanitized copy** still letting the Technical Lead see where the timeout happened, which route, when, and latency. If correlation is needed, use a safe ref.
3. Write a **leadership summary** mentioning no specific customer or transaction.
4. Explain why stripping only `Authorization` is insufficient and why `SHA-256(email)` does not solve re-identification risk.
5. Suppose a CSV containing raw payloads was uploaded to a broad-access ticket. List emergency steps **without repeating credential values**.
6. Design a post-sanitization verification check covering content, metadata, ACLs, copies, and investigative sufficiency.

### 16.3. Suggested Answer Key: Classification

| Field | Appropriate handling for war-room audience |
| --- | --- |
| `headers.Authorization` | Secret/credential; remove entire value |
| `headers.Cookie` | Session credential; remove entire value |
| `headers.X-Client-Auth` | Custom auth credential; remove entire value |
| `customer.email` | Personal data; remove |
| `customer.phone` | Personal data; remove |
| `customer.account_id` | Linkable data; replace with incident-scoped safe ref only if genuinely needed |
| `payment.order_id` | Linkable business data; substitute ref or remove |
| `payment.amount_minor` | Financial/business data; remove unless needed for timeout analysis |
| `payment.currency` | Retainable if meaningful for segmentation; assess small-cohort context |
| `trace_id` | May link directly to PII source; keep safe `trace_ref` if needed |
| `ts`, `service`, `route`, `region` | Usually needed for investigation; keep for permitted audiences |
| `http_status`, `duration_ms`, `error.type` | Key technical facts; usually retainable |
| `error.target` | Internal component name; keep for permitted technical teams, hide from external audiences if needed |

Never apply a rigid classification list blindly across every company. For instance, dependency names may be contractually confidential and `region=sg` paired with a tiny user cohort can raise re-identification risk.

### 16.4. Suggested Answer Key: War-Room Sanitized Copy

~~~json
{
  "incident_id": "INC-EXERCISE-CHECKOUT",
  "evidence_id": "E09-SANITIZED-01",
  "event_time_utc": "2026-10-14T14:11:09Z",
  "service": "checkout-api",
  "route_template": "POST /checkout",
  "region": "sg",
  "http_status": 503,
  "duration_ms": 1150,
  "error_type": "dependency_timeout",
  "dependency_ref": "PAYMENT-CONNECTOR",
  "trace_ref": "TRACE-EVIDENCE-34",
  "raw_source_ref": "RESTRICTED-E09",
  "limitations": [
    "Headers, customer fields and payment details removed",
    "Single request example, not an incident-wide rate"
  ]
}
~~~

This preserves the fact that **one request** timed out without extrapolating `"all customers impacted."` `TRACE-EVIDENCE-34` is a document placeholder; raw trace lookup remains restricted to authorized roles.

**Reference leadership update:**

> "Checkout in the Singapore region is seeing elevated HTTP 503 errors. The team confirmed timeouts on some requests at the payment integration step and is verifying affected user scope while deploying mitigations under Incident Command. Insufficient evidence yet to conclude root cause; next update per IC schedule."

Specific customer details are unnecessary to communicate status and actions. When reporting affected counts, pull aggregate metrics with documented methods and limits—never extrapolate from a single sample log.

### 16.5. Suggested Answer Key: Handling Mis-Sent Raw File

- Stop further sharing of the link/file; restrict access per tool and policy.
- Notify Security/Privacy and IC using **data-category descriptions**, never pasting secrets again.
- Assess whether live credentials exist, what needs revoking/rotating, and outage risk during rotation.
- Verify who had view access or downloaded it, and which bots/indexes/notifications may hold copies.
- Preserve audits/evidence per workflow; never destroy primary evidence when investigation duties apply.
- Remove/replace the sent file where possible; create a reviewed sanitized copy.
- Check with responsible teams whether policy/regulatory notification duties apply.
- Propose source log/export fixes to prevent auth/PII from entering similar artifacts.

**Fail** any answer claiming `"deleting the message makes it safe"` or `"just replace the word token with asterisks."` Credential status, exposure scope, and copies must all be assessed.

### 16.6. Self-Assessment Criteria

The solution is sufficient when appropriate recipients:

1. See which component hit 503/timeout and during which window.
2. Can locate raw sources **only if authorized** without receiving secrets over chat.
3. See no unnecessary credentials, emails, phones, or raw transaction IDs.
4. Understand pseudonymous codes remain linkable and require mapping controls.
5. See sample/causal limits without inferring incident-wide impact from one event.
6. Know the leak-response workflow and roles' responsibilities if raw data was mis-shared.
7. Have provenance records: source, `created_at`, owner, audience, sanitized version, and retention.

## 17. Sample Runbook: Sanitizing Evidence Safely Before Sharing

~~~markdown
## Incident evidence sanitization — <INCIDENT_ID>

### A. Purpose
- Question to answer: ...
- Specific recipient person/group: ...
- Intended channel: ...
- Data classification / ACL per policy: ...

### B. Source
- Raw Evidence ID and restricted location: ...
- Source query, UTC window, service/route/region: ...
- Owner and captured_at UTC: ...
- Any credentials, PII, financial, customer content, sensitive internals? ...

### C. Minimization and sanitization
- Allowlisted fields retained: ...
- Stripped fields: auth/cookie/secret/body/PII/...
- Pseudonymized/aggregated fields: ...
- Where mapping/keys are stored and who has access: ...
- Investigative limits introduced by removal: ...

### D. Verification
- Nested JSON / free-text / encoded fields checked?
- Screenshot / PDF / text layer / metadata / hidden files checked?
- Final file free of signed URLs, credentials, or unnecessary personal IDs?
- Needed queries / time ranges / units / correlation still accurate?
- ACL and recipients verified? Reviewer (if required): ...

### E. Publication
- Sanitized Evidence ID/version: ...
- Created/reviewed at UTC: ...
- Permissioned share link: ...
- Restricted source ref: ...
- Retention/owner and revocation conditions: ...

### F. If a leak is detected
- Stop sharing / restrict link: ...
- Security/Privacy/IC escalation: ...
- Credential owner and revoke/rotate assessment: ...
- Exposure scope and copy audit: ...
- Correction, replacement copy, and follow-up actions: ...
~~~

Runbooks must be tailored to live systems, policies, and permissions; a `"checked"` box never replaces inspecting the final file. Teams can drill with synthetic fixtures, PDFs with hidden text, trace queries with fake auth headers, and simulated mis-attached files to catch gaps before real incidents.

### 17.1. Quick Pre-"Send" Checklist

- **Right people:** Checked audience/ACLs, including bots/partners/guests present?
- **Right purpose:** Do recipients genuinely need these fields to act?
- **Least data:** Can aggregate metrics, error types, route templates, or safe references replace raw payloads?
- **Credentials:** Stripped tokens, cookies, API keys, private keys, passwords, signed URLs, and connection strings?
- **Personal data:** Reviewed emails, phones, IDs, locations, transaction history, and re-identifiable combos?
- **Nested/free-text:** Checked nested JSON, exceptions, encoded fields, trace attributes, and comments?
- **Artifacts:** Checked screenshots/PDFs/CSVs/videos for text layers, tooltips, metadata, hidden sheets, prior versions, or sensitive URLs?
- **Correlation:** Do trace/request refs preserve necessary linkage within permitted bounds without exposing mappings?
- **Quality:** Retained UTC timestamps, queries, metric units, scope, denominators, and limits?
- **Provenance:** Raw evidence stored with proper ACLs and retention; sanitized copy separately versioned?
- **Final-output check:** Inspected the exact file/link recipients will open, not just the editing UI?
- **If leaked:** Escalation channels, revoke/rotate assessment, copy scope, and follow-up owners ready?

**Remember:** Proper data redaction combines **information minimization, access control, and bounded traceability**. Incident evidence must suffice to measure impact, test hypotheses, and verify recovery—without spreading customer identities or secrets. Whenever a credential is exposed, deleting or masking a copy alone does not eliminate risk. Verifiable sharing workflows keep Incident Command fast while protecting data, supporting honest communications, blameless postmortems, and safer runbooks and drills.
