# Stored XSS and Post-Test Data Cleanup Requirements

## 1. Context: Stored XSS Does Not End When the Test Request Finishes

In web applications, **Cross-Site Scripting (XSS)** is a class of vulnerabilities in which untrusted data is interpreted by a browser as code or active content capable of unintended execution within the page's security context. For **stored (persistent) XSS**, input data can be written to a database, file store, message queue, search index, or another durable data source; **other users** may encounter it later when viewing a page or opening an administrative interface.

A defining characteristic of this topic: **an unsafe test can leave behind artifacts that cause impact long after the scanner stops**. For example, if a test string is saved as a comment and rendered unsafely, a content moderator opening the page the next day could still be affected. Consequently, **discovering and verifying stored XSS must go hand in hand with a test data cleanup plan**.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module. **DAST** via **OWASP ZAP**, browsers, and test clients helps observe actual runtime behavior; **SAST** via **Semgrep/CodeQL** helps trace paths from input ingestion points to HTML/DOM/template sinks. Practitioners must separate verified findings from false positives, test strictly within authorized environments, and integrate **cleanup, cleanup verification, and residue controls** into CI/CD.

### Objectives

After completing this lesson, you will be able to:

1. Describe the **source → storage → retrieval → render/DOM sink → browser** chain and distinguish stored XSS from reflected XSS or DOM-based XSS.
2. Identify commonly overlooked storage locations and review interfaces: comments, Markdown/rich-text content, profiles, admin tables, log viewers, notifications, and reports.
3. Author a **test plan** covering test authorization, unique markers, synthetic accounts/tenants, action limits, measurements, and stop conditions.
4. Distinguish evidence of **stored input**, **reflected/rendered input**, and **actual unintended code execution**, without conflating these levels.
5. Apply **context-appropriate output encoding**, policy-backed rich-text sanitization, safe DOM APIs, and appropriate defense-in-depth layers.
6. Perform **verifiable data cleanup**, including source records, derived data, caches, indexes, jobs/events, and replicas with separate retention schedules.
7. Design exercises, regression tests, and CI gates that do not declare success until test data is deleted or isolated.

**Overarching safety boundary:** test only in **authorized labs/staging** using **synthetic data, test accounts, and team-owned destinations**. Never propagate test payloads into content viewable by real users; never use real data, real cookies, or token-harvesting scripts. Examples focus on **harmless markers** and verification in isolated browsers.

## 2. Distinguishing XSS Variants

| Type | Where Does Data Travel? | Conceptual Example | Verification Requirement |
| --- | --- | --- | --- |
| **Reflected XSS** | Current request → current response | Search parameter immediately placed into results page | Input causes unintended browser execution in that response |
| **Stored XSS** | Write request → persistence → subsequent read/render | User comment saved and later shown on admin page | Data is persisted and triggers execution when stored content renders |
| **DOM-based XSS** | Client-side JavaScript consumes untrusted data at a DOM sink | JS reads text from URL/storage and assigns to `innerHTML` | Browser interprets data into dangerous DOM/code |

**These categories can overlap:** a stored XSS can manifest through a **DOM sink** when data is persisted on the server, returned as JSON, and inserted by JavaScript via **`innerHTML`**. Never claim “an API returns JSON so stored XSS is impossible”: you must trace **where the JSON is ultimately consumed**.

### 2.1. Comparing Two Data Flows

~~~mermaid
flowchart LR
    R["Request with input"] --> P["Server processing"]
    P --> RR["Immediate response"]
    RR --> RB["Browser A"]
    S["Content-creation request"] --> V["Validation and storage"]
    V --> DB[("Database / index / queue")]
    DB --> Q["Read request at another time"]
    Q --> E["Template / JSON + DOM renderer"]
    E --> B["Browser B / admin"]
~~~

The upper branch illustrates reflection; the lower branch illustrates data persisting across at least one store/read cycle. **Persistence does not mean the data will execute**: a saved comment that is always rendered as encoded text may not be XSS.

## 3. Threat Model of Stored XSS

Consider a customer support management application:

1. User A submits a **comment** on a ticket.
2. The server stores the comment in the database.
3. A job indexes the comment for internal search.
4. Support agent B opens the **ticket detail page** or **admin console**.
5. Content from the database is rendered into HTML/DOM.

If A-controlled data is rendered as **executable syntax**, the flaw spans the **complete data path**, not just the form submission step.

~~~mermaid
flowchart TD
    A["Untrusted input: comment / profile / message"] --> B["Storage API"]
    B --> C[("Content table")]
    C --> D["Read / search / admin API"]
    C --> E["Job / queue / export"]
    D --> F["HTML template or JSON"]
    E --> G["Notification / dashboard / report"]
    F --> H["Browser DOM sink"]
    G --> H
    H --> I{"Context-safe?"}
    I -->|Yes| J["Display plain text / sanitized HTML"]
    I -->|No| K["Risk of unintended execution"]
~~~

### 3.1. Roles and Trust Boundaries

| Role/Source | What Can It Control? | Who May Encounter the Content? |
| --- | --- | --- |
| Regular user | Comments, display name, avatar metadata, profile content | Other users, moderators, admins |
| Team member | Project content, shared documents, labels, and titles | Teammates, reviewers, reporting systems |
| Partner/API client | JSON fields, webhook payloads, ticket descriptions | Internal systems and dashboards |
| Ingestion service | CSV/imports, external feeds, messages | Administrators processing data |
| Administrator | Rich-text templates and announcements | Many users; trust policy may differ |

**Do not assume “internal” means trusted.** A ticket ingested from an external channel and rendered on an admin dashboard remains untrusted data. Similarly, logs containing strings from headers or `User-Agent` do not become safe just because a logging system wrote them.

### 3.2. Blind Stored XSS

Some content is invisible to the creator yet appears in **another interface or at a later time**. A tester may see no indication in the write response, while a moderator or background job later consumes the content. This is commonly called **blind stored XSS** when the issue manifests only at a consumer surface the creator cannot directly observe.

**Never inject scripts that call back to a random server or plant tracking in real data to “catch an admin.”** Proper verification uses a **synthetic moderator account**, an authorized lab UI, and a **harmless locally observable signal**, or telemetry to an **internal team-controlled receiver** when genuinely needed and explicitly approved.

## 4. Where Test Data Can Persist After the Scanner Stops

Stored XSS complicates cleanup because data can be **replicated**:

| Location | Why Data Remains | Cleanup / Verification Requirement |
| --- | --- | --- |
| **Primary database** | Comment/record stored for review | Delete/isolate exact record by ID, permission, and tenant |
| **Drafts/edits/history** | Revisions or versions retain old values | Review deletion/sanitization policy for revisions and audit |
| **Search index** | Delayed sync job or separate index | Delete from index, verify search queries post-sync |
| **App/CDN cache** | Cached HTML/API responses | Invalidate exact keys/URLs, verify stale copies are gone |
| **Message queue/event stream** | Events containing content awaiting consumer processing | Stop/mark/isolate to prevent recreation after deletion |
| **Notification/email template** | Content forwarded to alerts | Use only fake mail sinks; inspect outbox and test queues |
| **Exports/reports** | Temporary PDF/CSV/HTML or generated artifacts | Delete/isolate test preview/export files per policy |
| **Object storage/attachment metadata** | Filenames, descriptions, previews, Markdown files | Clean up objects, metadata, copies, and thumbnails |
| **Browser storage/service worker** | `localStorage`/cache/IndexedDB or offline cache | Reset test browser profile, verify UI holds no residual content |
| **Logs/APM/analytics** | Payload/marker recorded in telemetry | Redact/restrict access, apply retention; never tamper with audit logs |
| **Backups/snapshots** | Copies on separate retention schedules | Document retention window and handling on restore |

**Never promise “completely purged from all systems” if immutable audit logs, backups, or un-converged replicas exist.** A proper procedure specifies **where data was deleted**, **where it is only isolated/hidden or awaiting retention expiry**, **who the owner is**, and **verification evidence**.

## 5. Preparing a Safe Scope Before Testing

### 5.1. Items That Must Be Agreed Upon in Advance

| Item | Question to Answer | Example Plan |
| --- | --- | --- |
| **Environment** | Is it isolated from production and real users? | Dedicated lab/staging, test DNS, synthetic data |
| **Input surface** | Which routes and fields may be written? | Ticket description/comment in lab project |
| **Read surface** | Which actors/roles will render the content? | User A, moderator B, admin-lab |
| **Test method** | Plain marker/HTML text only or browser execution check? | Start with harmless marker; next step requires approval |
| **Side effects** | Are there emails, webhooks, chat, indexing, exports, background jobs? | Fake mail/queue, block Internet egress |
| **Resources** | Limits on record count, size, and frequency? | A few fixtures and agreed quota |
| **Cleanup** | Which API deletes records? Who holds permissions? | Lab delete API, teardown job, or DB fixture reset |
| **Observation** | How long to wait for index/cache/jobs to converge? | Bounded timeout suited to the system |
| **Incident plan** | What if content appears on a real page? | Stop immediately, notify owner, isolate/delete |
| **Evidence** | What is captured/stored and for how long? | Redacted screenshots/HARs under ACL |

Do not expand scope from the **staging application** to the **IdP, real email, employee browsers, or third-party systems** without explicit approval. Authorization to test XSS never implies permission to harvest other people's cookies.

### 5.2. Rules to Prevent Unintended Impact

1. **Prefer non-executing tests first:** send a plain-text marker to discover where it is stored and rendered.
2. **Never let payloads run on interfaces viewed by real users.** If browser execution must be demonstrated, run the case only in a lab page/tenant where the tester is the viewer.
3. **Never place credential-harvesting or outbound-calling scripts** into fixtures.
4. **Never trigger external webhooks, real emails, payments, or unauthorized systems.**
5. **Avoid uncategorized crawling:** spiders may follow links that send notifications or mutate state.
6. **Avoid creating large volumes of records:** data can fan out repeatedly to search indexes and reports, inflating cleanup cost.
7. **Set time and quota limits**, running only verifiable steps with a rollback/cleanup plan.
8. **Stop and isolate** immediately if a marker appears in a channel or account outside the test list.

## 6. Using Unique Markers to Track Test Data

A **marker** must be distinctive enough to search in data and logs, without being attack code:

~~~text
LAB_XSS_CANARY_2026_12_07_RUN_A1
~~~

This is an example format; each test run should generate a **unique, secret-free run ID**. Markers can appear in:

- Comment bodies, display names, ticket titles, notes.
- HTML responses, JSON APIs, email sinks, or previews.
- Sanitized logs and search indexes.
- Caches/HTML snapshots and exported files.

**Seeing a marker does not mean XSS exists.** It proves **data reached a surface**. To prove XSS, you must confirm data is processed as **executable content** rather than safe text under realistic lab browser conditions.

### 6.1. Tagging and Traceability Pattern

~~~json
{
  "runId": "lab-run-a1",
  "owner": "appsec-lab",
  "comment": "LAB_XSS_CANARY_2026_12_07_RUN_A1",
  "expiresAt": "2026-12-08T00:00:00Z"
}
~~~

This is strictly an **illustrative internal schema**; do not assume the application API has `runId`/`owner`/`expiresAt` fields. If the API lacks them, store the marker ↔ record ID mapping in a **separate harness and permission-restricted artifact store**, or attach metadata to fixtures via an owner-approved mechanism. Never alter production schemas just for testing without approval.

### 6.2. Why Are Run IDs and Record IDs Mandatory?

A test can fail mid-run. If you only log “tested stored XSS” without **record IDs**, locating exact content to delete becomes difficult, especially when multiple runners operate concurrently. Therefore, before starting a write test:

1. Identify the **cleanup owner** and deletion permissions.
2. Generate a unique **scan ID/marker**.
3. Record **environment, user, tenant, operation, timestamp, and TTL**.
4. Upon creation, capture the **record ID** from the response.
5. Register the ID in a **permission-restricted cleanup registry**.
6. After cleanup, verify the ID and marker are gone from all inspected surfaces.

## 7. Three-Phase Testing Workflow

~~~mermaid
flowchart TD
    A["Preflight: scope, fixture, permission"] --> B["Generate harmless marker"]
    B --> C["Write test data to lab environment"]
    C --> D["Check storage and render locations"]
    D --> E{"Data interpreted as code?"}
    E -->|No| F["Record reflection/storage, XSS unverified"]
    E -->|Yes in authorized lab| G["Assess harmless browser behavior"]
    F --> H["Clean up all records and replicas"]
    G --> H
    H --> I{"Cleanup verified?"}
    I -->|No| J["BLOCKED/PARTIAL + escalation"]
    I -->|Yes| K["Report with evidence and limitations"]
~~~

### Phase A — Preparation

- Review UI/API contracts, schemas, dataflows, and related data stores.
- Identify **input sources** and expected **render sinks**.
- Provision synthetic users A/B and a test moderator, plus resettable lab data.
- Block or mock email, notifications, webhooks, and export jobs.
- Prepare cleanup permissions, TTL schedule, on-call contact, and stop thresholds.
- Run preflight checks confirming **no integration points to production**.

### Phase B — Write and Observe

- Submit a **plain-text marker** through an authorized field (e.g., comment).
- Confirm the server returns a record ID and the data resides in the expected tenant.
- Read it back via **API/HTML** across in-scope roles and routes.
- Check whether content flows through an HTML template, rich-text renderer, DOM API, or Markdown converter.
- If an unsafe sink is identified, design a harmless proof **strictly within the lab browser** approved by the owner.
- Save relevant requests/responses with cookies/tokens/PII **redacted**.

### Phase C — Clean Up and Verify

- Delete/isolate records via the fixture API or authorized teardown.
- Inspect **revisions, search indexes, caches, notifications, exports, queues, and attachments**.
- Wait for eventual consistency under a bounded timeout; if it fails to converge, raise a blocker.
- Re-verify via API + browser tests and authorized logs.
- Revoke test sessions/accounts per procedure and archive cleanup evidence.

**Work does not end at Phase B.** A scan that discovers a vulnerability yet leaves test data behind can continue impacting future viewers of that content.

## 8. Stored XSS in Comments: From Creation to Read

Suppose the lab API exposes:

~~~text
POST   /lab/tickets/{ticketId}/comments
GET    /lab/tickets/{ticketId}/comments
DELETE /lab/tickets/{ticketId}/comments/{commentId}
GET    /lab/moderation/tickets/{ticketId}
~~~

These are **hypothetical endpoints**; they must be implemented in a lab server to run hands-on tests. `DELETE` is a mutating operation used solely by the authorized cleanup test harness.

### 8.1. Request Creating a Marked Record

~~~http
POST /lab/tickets/ticket-lab-1/comments HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json
Authorization: Bearer <lab-token>

{"body":"LAB_XSS_CANARY_RUN_A1"}
~~~

Hypothetical response:

~~~json
{
  "id": "comment-lab-17",
  "ticketId": "ticket-lab-1",
  "body": "LAB_XSS_CANARY_RUN_A1",
  "status": "PUBLISHED"
}
~~~

**This result only proves the application accepted/stored the value under the hypothetical contract**, not XSS. You must inspect the read path and renderer.

### 8.2. Same Data, Two Different Ways to Render

**Rendering the string as text:**

~~~javascript
const comment = await fetch("/lab/comments/comment-lab-17").then(r => r.json());
document.querySelector("#comment-body").textContent = comment.body;
~~~

**Pattern requiring review:**

~~~javascript
const comment = await fetch("/lab/comments/comment-lab-17").then(r => r.json());
document.querySelector("#comment-body").innerHTML = comment.body;
~~~

**`textContent`** inserts content as a **text node**, without parsing HTML markup from the string. **`innerHTML`** parses the string as HTML, creating risk if untrusted data has not been properly sanitized. Still, **seeing `innerHTML` in source does not prove exploitability**: inspect where data originates, sanitizers/guards, expected content type, and actual browser execution feasibility.

**Do not treat JSON serialization as an HTML sanitizer.** An API returning a valid JSON string does not determine whether JavaScript later passes that string into a dangerous sink.

## 9. Output Encoding Must Match the Context

No single “escape everything” function works everywhere:

| Output Context | Example | Appropriate Handling |
| --- | --- | --- |
| **HTML text node** | Comment body inside a paragraph | Escape HTML characters or use DOM **`textContent`** |
| **HTML attribute** | `title`/`data-*` value | Escape for attribute context and quote attributes; never put input in event handlers |
| **JavaScript literal** | Data embedded in a script | Serialize for JS context; avoid manual script-string concatenation |
| **URL/href** | User-supplied link | Parse and restrict scheme/destination + encode properly for URL context |
| **CSS/style** | `style` attribute value | Never let arbitrary input dictate CSS; use APIs/allowlisted style tokens |
| **Rich-text HTML** | Comment allowed a small set of tags | Allowlist-based HTML sanitizer with tests and explicit output policy |
| **DOM sink** | `innerHTML`, `insertAdjacentHTML` | Avoid sink or sanitize trusted HTML per context |
| **Markdown render** | README/comment containing Markdown | Configure renderer, control raw HTML, sanitize HTML output |

### 9.1. Spring MVC and Thymeleaf Example

~~~html
<!-- Text representation of comment; template engine encodes properly for HTML text -->
<p th:text="${comment.body}">Comment preview</p>

<!-- Needs review: allows unescaped HTML output -->
<p th:utext="${comment.body}">Comment preview</p>
~~~

In Thymeleaf, **`th:text`** renders text escaped for the appropriate context, whereas **`th:utext`** inserts unescaped content into HTML. If the data is user-generated content, **`th:utext`** requires a verified sanitization pipeline; never use it merely to preserve line breaks or simple formatting.

For URL attributes, event handlers, or script blocks, inspect the exact **context** rather than copying the HTML-text strategy elsewhere.

### 9.2. React/JSX Example

~~~jsx
// Renders text by default; React handles text escaping.
function CommentText({ body }) {
  return <p>{body}</p>;
}

// Must review and strictly control actual input data.
function RichComment({ sanitizedHtml }) {
  return <article dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />;
}
~~~

The name **`sanitizedHtml`** does not prove a sanitizer ran properly. If rich text is permitted, verify **where content is generated, tag/attribute policy, URL schemes, library/version, and caching**. If HTML rendering is unnecessary, rendering plain text is the simpler choice.

### 9.3. HTML Sanitization Differs from Encoding

- **Encoding** turns data into text for a specific output context; suited when users do not need custom HTML.
- **Sanitization** parses and strips/restricts dangerous HTML constructs; used when rich text is genuinely needed.
- **Input validation** constrains data types, lengths, and rules, but does not replace output encoding.
- **CSP** and **Trusted Types** reduce risk or restrict DOM sinks in supported browsers, yet **do not replace safe rendering**.

For rich text, prefer a widely tested, maintained library such as **DOMPurify** in compatible environments; use an **audited version** and avoid configurations permitting unsafe tags, attributes, or protocols. If the server renders HTML from Markdown, server-side sanitization or an equivalent safe pipeline is needed—never assume a sanitizer on one SPA screen protects email or export channels.

## 10. Browser Verification: Marker vs. Executable Code

Verification has three levels:

| Level | Observation | Conclusion |
| --- | --- | --- |
| **M1 — Accepted/persisted** | API creates record and reads marker back | Input persists across a request cycle |
| **M2 — Re-rendered** | Marker appears on user B/lab-admin UI | Input is distributed to a render surface |
| **M3 — Browser execution confirmed** | Harmless JavaScript effect from an approved lab case actually occurs | Evidence of unintended execution under test conditions |

**M1 and M2 do not equal M3.** A page displaying **`LAB_XSS_CANARY...`** as escaped text may be working properly. An alert based solely on HTML reflection may need further verification.

### 10.1. Step-by-Step Safe Verification

1. Use a text marker to identify the **storage path and read locations**.
2. Inspect the **actual HTML/DOM**, especially when JSON is injected into the DOM after page load.
3. Review sources/sinks in code and HTML sanitization/encoding mechanisms.
4. If execution must be demonstrated, design a **harmless test case in an isolated team-controlled browser**. The test case may only flip **a local DOM state/test flag**, never read cookies/tokens, never make outbound network calls, and never self-propagate.
5. Collect evidence via sanitized screenshots/DOM assertions and document exact conditions.
6. **Clean up test data immediately after observation**, without waiting until all other objectives finish.

Building phishing pages or extracting secrets is unnecessary to conclude stored XSS. Having the lab browser execute unintended behavior along an untrusted data path is sufficient technical evidence for the tested flaw class; impact on real users must be **evaluated**, not assumed.

### 10.2. Controls That Affect Outcomes

- **CSP:** scripts may be blocked in some scenarios; this does not prove the sink was coded safely.
- **Sanitizers or template encoders:** can render input as safe text or safe HTML.
- **Trusted Types:** can block passing strings to dangerous sinks depending on browser/policy.
- **Browser engine:** identical data may be handled differently across contexts/versions.
- **User role:** regular users might see safe text while an admin dashboard uses a different renderer.
- **Caches or deploy versions:** a screen might still be serving an older template.
- **HTML in email/exports:** outcomes can differ from the web app, requiring simulation of the appropriate in-scope client.

If a test only observes a marker without confirming execution, record **needs verification**, rather than turning it into a true positive from the rule name alone.

## 11. OWASP ZAP for Stored XSS

ZAP records **HTTP history**, performs **passive/active scanning**, and supports browser/proxy workflows. For stored XSS, sending input and checking the immediate response is insufficient: you must **store the data and revisit where it renders**, potentially under a different role or login session.

### 11.1. ZAP Preflight

| Check | Requirement |
| --- | --- |
| **Target scope** | Strictly approved lab/staging hosts and paths |
| **Auth/session** | Account A/B or admin-lab; identity verified before each pass |
| **Write surface** | Only test fields/endpoints with fixtures and quotas |
| **Read surface** | Authorized user/moderator/admin pages; never real accounts |
| **Active rules** | Payload-sending rules explicitly reviewed, never enabled indiscriminately |
| **Redirects and egress** | Do not follow URLs to unauthorized external hosts; trigger no real webhooks/emails |
| **Cleanup hook** | Working delete/revoke/reset mechanism and designated owner |
| **Artifacts** | Redact cookies, tokens, sensitive headers, personal data |
| **Stop conditions** | Halt if data leaks across tenants, unexpected jobs run, tokens leak, or cleanup fails |

### 11.2. Illustrative Scan Sequence

~~~mermaid
sequenceDiagram
    actor T as Tester / runner
    participant Z as ZAP proxy
    participant A as Lab app
    participant D as Store/index
    participant B as Lab moderator browser
    T->>Z: POST comment with harmless marker
    Z->>A: Forward in-scope request
    A->>D: Write comment fixture
    A-->>T: Record ID and status
    T->>B: Sign in as test moderator
    B->>Z: GET page containing comment
    Z->>A: Role-scoped read request
    A->>D: Read comment fixture
    D-->>A: Stored content
    A-->>B: HTML/JSON with comment
    B-->>T: Controlled render observation
    T->>A: DELETE/reset fixture via harness
    A->>D: Delete/isolate comment
    T->>A: Verify cleanup via API/UI
~~~

**Never assume ZAP handles this sequence out of the box:** logging in with two roles, switching sessions, writing records, capturing IDs, reloading, and cleaning up must match the version/add-ons and test harness. If the workflow cannot be maintained, report **partial coverage**.

### 11.3. Reading an Alert

When ZAP flags a potential XSS:

1. Check **rule ID, risk/confidence, URL, parameter, and attack/evidence** if present.
2. Determine whether the request **writes or only reads** data.
3. Determine whether the evidence is a **reflected/stored marker** or **verified browser behavior**.
4. Inspect the response and DOM renderer: is data encoded, sanitized, or flowing into a DOM sink?
5. Verify **role and state** where the content appears.
6. Locate the associated **record ID** to execute cleanup.
7. Mark **confirmed/FP/needs verification/scan failure** with rationale.

**Scanner confidence is not exploit probability** and does not replace browser observation. A high-risk finding lacking verification still needs triage; a verified lab case must state **the scope of data and viewers**.

## 12. SAST: Tracing from Source Through Storage to Render Sink

A source-to-sink diagram for stored XSS:

~~~text
HTTP comment body            [source]
  -> DTO / service
  -> repository.save(...)
  -> database field          [persistent propagation]
  -> repository.find(...)
  -> response DTO / template
  -> HTML/DOM unsafe sink    [render]
~~~

The challenge: **SAST may fail to connect two separate requests or processes across a database/queue.** A scanner tracing only the comment-creation call graph might miss the DOM sink in the GET request; a JavaScript scanner might only see an API response value entering `innerHTML` without knowing who can write that field.

### 12.1. Semgrep: Review Rule for DOM Sinks

A **training-oriented** Semgrep rule targeting direct assignments in JavaScript:

~~~yaml
rules:
  - id: training.js.innerhtml-assignment-review
    languages: [javascript]
    severity: WARNING
    message: "Review dynamic HTML assignment; require safe rendering or approved sanitizer"
    pattern: $ELEMENT.innerHTML = $VALUE
~~~

The rule identifies a **code pattern needing review**, without proving stored XSS. It can trigger even when `$VALUE` is a safe constant; conversely, it can miss helpers, template abstractions, React **`dangerouslySetInnerHTML`**, Vue **`v-html`**, and other sinks. In real deployments, include **positive/negative** tests, verify version/rule scope, and never treat a variable named **`sanitized`** as proof of sanitization.

### 12.2. CodeQL: Dataflow and Framework Modeling

CodeQL can provide XSS-related queries and dataflow paths when languages/frameworks are supported. When reading a finding:

- **Source:** request input, API response, or stored user-influenced value?
- **Propagation:** which variables, objects, Promises/observables, templates, serializers, and wrappers?
- **Sink:** DOM API, HTML template, executable URL, or other sink?
- **Guard:** was context-appropriate encoding or a sanitizer applied?
- **Reachability:** does the code execute in the deployed build, tested user role, and route?
- **Stored boundary:** must data from a DB/queue be treated as a new source on read screens?

**Never assume a query pack detects all stored XSS across multiple services or browser frameworks.** Where models for internal renderers are missing, write custom rules/queries and regression fixtures within the tool's capabilities. DAST in a lab browser confirms whether a path **can actually produce unintended effects**.

### 12.3. Example Where Server and Client Code Must Be Reviewed Together

~~~java
// Spring REST service: persists value as data.
@PostMapping("/lab/comments")
public CommentDto create(@RequestBody CreateCommentRequest request) {
    return commentService.create(request.body());
}
~~~

~~~javascript
// SPA on admin route: value fetched from API and inserted into DOM.
const response = await fetch("/lab/comments");
const comments = await response.json();
for (const comment of comments) {
  const node = document.createElement("p");
  node.textContent = comment.body; // Safe text rendering for this context
  document.querySelector("#list").appendChild(node);
}
~~~

Server-side SAST sees input being stored; client-side SAST sees **`textContent`** being used. When both halves are verified, this is evidence of safe rendering on the **inspected path**; you still cannot conclude every admin/export/email page uses the same implementation.

## 13. Data Cleanup Is Part of Test Completion Criteria

A stored XSS test cannot be marked **COMPLETED** simply because a flaw was found or screenshotted. The test must have a **cleanup plan before creating records**, and **cleanup evidence afterward**.

### 13.1. Minimum Cleanup Plan

| Item | Record Before Running | How to Verify Afterward |
| --- | --- | --- |
| **Record ID** | Captured from response, tracked by run ID | GET/search no longer returns values outside policy |
| **Owner/tenant** | Which test user created it, who has delete rights | No accidental deletion of others' records |
| **TTL** | Auto-deletion deadline or responsible owner | Escalate if overdue |
| **Cleanup API** | Authorized endpoint/teardown job | Response + DB/API state after deletion |
| **Search index** | Is indexing asynchronous? | Index queries no longer return marker post-convergence |
| **Cache/CDN** | Cache keys/URLs and TTL | Invalidate and verify cached page lacks marker |
| **Jobs/events** | Queue/topic, consumer, and run schedule | No pending jobs recreating content |
| **Email/notifications** | Fake adapter/mail sink only | Outbox cleaned up, nothing sent externally |
| **Exports/attachments** | Which files/objects were generated | Delete/isolate files per owner and retention |
| **Logs/backups** | Are copies retained that cannot be deleted immediately? | Document retention limits and isolation steps on restore |
| **Evidence** | Where are reports/screenshots/HARs stored? | Redaction, permissions, and retention verified |

### 13.2. Do Not Arbitrarily Delete Audit Logs or Backups

Some stores—such as **immutable audit logs, backups, snapshots, and data warehouses**—have independent retention rules. Cleaning a test record from the primary database **does not guarantee** removal from replicas. Proper practice:

1. Avoid sending executable content into **systems that cannot be cleaned** in the first place.
2. Isolate lab environments from real ETL/analytics/notification pipelines.
3. If data still enters retained stores, record **owner, access path, retention window, and controls preventing unsafe rendering/restore**.
4. Never delete or tamper with audit logs to hide test traces; coordinate with system owners per retention policy.
5. For restored backups, ensure the **restore procedure** does not inadvertently reintroduce test data into public UIs or indexes.

## 14. Repeatable Cleanup Workflow

~~~mermaid
flowchart TD
    A["List of run IDs, markers, and record IDs"] --> B["Stop generation of new replicas"]
    B --> C["Authorized deletion/isolation of source records"]
    C --> D["Check revisions and derived data"]
    D --> E["Handle caches, indexes, queues, exports, files"]
    E --> F["Wait for convergence under bounded timeout"]
    F --> G["Verify API + browser + search + fake sinks"]
    G --> H{"No visible data remaining?"}
    H -->|Yes| I["Cleanup verified + redacted evidence"]
    H -->|No| J["PARTIAL/FAILED, owner escalation, isolation"]
~~~

### 14.1. Order and Safety of Cleanup

1. **Stop data-generating jobs** and prevent consumers from recreating records after deletion.
2. **Lock the run's ID list** (do not search/delete by broad prefixes and accidentally touch other data).
3. **Delete exact source records** via authorized API/teardown, verifying owner/tenant before deletion.
4. Clean **revisions, drafts, attachments, thumbnails, exports, queues/outboxes** per policy.
5. Invalidate **caches and search indexes** through official lab administration mechanisms.
6. Wait for **eventual consistency** within an approved time bound; never sleep indefinitely.
7. Re-verify from **user A**, **lab moderator**, search API, admin pages, and fake notification sinks.
8. Reset **browser profile/session storage**, revoke test tokens/accounts, and store sensitive artifacts under restricted ACLs.
9. Save a report of **cleaned, uncleaned, or retention exceptions** with owners and evidence.

If a secondary service cannot be cleaned within the deadline, **do not record `CLEANUP_PASS`**. Transition to **`CLEANUP_PARTIAL`** and keep the environment closed to other users until resolved.

### 14.2. What Counts as “Successful” Cleanup?

At minimum, for in-scope surfaces:

- Records are no longer readable by tested actors/routes per policy.
- Markers no longer appear in **HTML/JSON**, search results, cached pages, or dashboards.
- No pending notifications/jobs will re-emit the content.
- No test exports/files remain accessible to unauthorized roles.
- Copies governed by retention are **documented and controlled**, never silently assumed deleted.
- Cleanup has **timestamp, run ID, owner, and per-step results**.

**Never conclude cleanup solely from HTTP 204 on DELETE.** Deleting a source record does not guarantee indexes/caches/outboxes updated; verify post-deletion at each sink.

## 15. Python Harness Example: Create, Read, Clean Up in `finally`

The snippet below is strictly a **model for a localhost lab API**, assuming the API exposes the exact endpoints and contract listed. It sends no executable payloads, calls no out-of-scope sites, and tests no real users.

### 15.1. Hypothetical API Contract

~~~text
POST   /lab/comments
  Body: {"body":"LAB_XSS_CANARY_RUN_A1"}
  -> 201 {"id":"comment-lab-17","body":"LAB_XSS_CANARY_RUN_A1"}

GET    /lab/comments/{id}
  -> 200 {"id":"...","body":"..."}

DELETE /lab/comments/{id}
  -> 204 No Content

GET    /lab/comments/{id} after delete
  -> 404 Not Found
~~~

**`DELETE` is the only side effect permitted in this teardown step**; execute it strictly on IDs created by the current run. In systems with soft delete and retention, a 404 from the API is one piece of evidence but **does not replace verifying caches/indexes**.

### 15.2. Test Harness Example

~~~python
import os
import uuid

import requests

BASE_URL = "http://127.0.0.1:8000"
TOKEN = os.environ["LAB_TEST_TOKEN"]   # Lab account only, do not print token

def create_comment(session, marker):
    response = session.post(
        f"{BASE_URL}/lab/comments",
        json={"body": marker},
        timeout=5,
    )
    response.raise_for_status()
    assert response.status_code == 201
    data = response.json()
    assert data["body"] == marker
    return data["id"]

def verify_readback(session, comment_id, marker):
    response = session.get(
        f"{BASE_URL}/lab/comments/{comment_id}",
        timeout=5,
    )
    response.raise_for_status()
    assert response.json()["body"] == marker

def delete_comment(session, comment_id):
    response = session.delete(
        f"{BASE_URL}/lab/comments/{comment_id}",
        timeout=5,
    )
    assert response.status_code in (204, 404)

def verify_deleted(session, comment_id):
    response = session.get(
        f"{BASE_URL}/lab/comments/{comment_id}",
        timeout=5,
    )
    assert response.status_code == 404

def run_test_with_cleanup():
    run_id = uuid.uuid4().hex[:12]
    marker = f"LAB_XSS_CANARY_{run_id}"
    created_id = None

    with requests.Session() as session:
        session.headers["Authorization"] = f"Bearer {TOKEN}"
        try:
            created_id = create_comment(session, marker)
            verify_readback(session, created_id, marker)
            # Only verifies marker persistence.
            # Browser rendering and replica cleanup must be tested separately.
        finally:
            if created_id is not None:
                delete_comment(session, created_id)
                verify_deleted(session, created_id)

if __name__ == "__main__":
    run_test_with_cleanup()
~~~

### 15.3. Limitations to Resolve Before Real CI

- If **`POST` succeeds on the server but the response is lost**, **`created_id` may be `None`** and the **`finally`** block will not know which ID to delete. Real systems need a **queryable run ID**, a registry/tombstone, or an approved ownership-based cleanup endpoint; never delete blindly by keyword.
- If a test assertion fails or `DELETE` errors, the job must report a **cleanup failure**, rather than masking it with a “done” log. Preserve both the original test error and the teardown error in the report.
- For **soft delete**, verify search/index/cache and render paths; a single API 404 is insufficient.
- For **eventual consistency** systems, add bounded polling and defined wait limits, never infinite sleeps.
- If adding a comment automatically sends emails/webhooks, **mock dependencies and check task counts** before running.
- Record deletion must fit within the test account's permissions or a dedicated **cleanup service**, without granting superuser credentials to the DAST runner.
- The test only verifies **persistence and API cleanup**; it does not prove stored XSS or browser execution.

## 16. Browser Verification with UI Automation

In a lab environment, Playwright or an equivalent browser test tool can confirm **a marker renders as text** and does not enter a known sink directly. Illustrative example:

~~~javascript
// Test used in a lab app with an existing comment fixture.
import { test, expect } from "@playwright/test";

test("render stored comment as text", async ({ page }) => {
  await page.goto("http://127.0.0.1:8000/lab/comments");
  const comment = page.getByTestId("comment-body");
  await expect(comment).toContainText("LAB_XSS_CANARY_");

  // Directly inspect the DOM behavior of the render surface per fixture.
  // This is not proof that all XSS variants are impossible.
  await expect(comment.locator("script")).toHaveCount(0);
});
~~~

Assumes the lab UI has **`data-testid="comment-body"`** and a corresponding fixture was created. The test only verifies the marker is displayed and no `<script>` element exists inside the selected container; **XSS can still occur via event handlers, URLs, or other DOM sinks**. Never use this assertion as certification of “no XSS”.

For cases requiring proof of execution impact, coordinate with the owner to design a **completely harmless local JavaScript signal** in the lab browser, verifiable via an in-test DOM state/counter without sending any data externally. Data containing markup/JavaScript, if authorized, must remain **strictly inside isolated fixtures and be deleted immediately after the case**.

## 17. How Can a DAST Scan Replicate Data?

The following activities can cause a marker to appear more than once:

| Activity | Residue Risk |
| --- | --- |
| Spider follows a comment-creation link via GET due to flawed app design | Creates unexpected records |
| Active scanner sends multiple variants into a content-saving form | Creates many records containing test values |
| Retry on request timeout | Creates duplicate records if the API is not idempotent |
| Auto-save draft | Saves multiple versions of content |
| Notification worker | Sends copies to fake mail or dashboard |
| Search indexing | Index retains value after source record is deleted |
| Export/snapshot | Generates HTML/PDF/CSV files containing the marker |
| Report aggregator | Writes payload into logs/artifacts viewable through another UI |

A DAST program for stored XSS must **separate discovery from test-value insertion**. Use **known fixtures, record-creation quotas, request IDs/idempotency where supported**, and a **mandatory cleanup step** after each test group. If the scanner cannot bound the number of records created, **do not enable active scanning** on write surfaces until isolation controls exist.

## 18. Handling False Positives and False Negatives

| Observation | Common Hasty Conclusion | How to Verify |
| --- | --- | --- |
| Marker persisted successfully | “Stored XSS confirmed” | Only proves storage; verify rendering and execution |
| Marker appears in HTML response | “Browser must have executed it” | Inspect escaping, context, and actual DOM |
| DOM uses `innerHTML` | “All comments have XSS” | Inspect dataflow, sanitizer, templates, and roles |
| User page is safe | “Admin page is also safe” | Test with lab admin role; renderers differ |
| Scanner reports zero alerts | “No XSS” | Check whether crawler reached sink, auth/session, JS/browser support |
| `DELETE` returns 204 | “Payload completely purged” | Check index/cache/queue/revisions and UI |
| Lab browser does not execute script | “No dangerous sink” | Check CSP/Trusted Types/browser and tool visibility |
| App blocks script creation in form | “Nobody can put HTML into DB” | Check imports, other APIs, legacy data, webhooks, migrations |

**True positive (TP)** means proving untrusted data was persisted and caused unintended execution on an in-scope render surface. **False positive (FP)** requires evidence that the flagged path actually handles data safely or cannot occur as described. When evidence is insufficient, use **needs verification**; if the scanner missed roles/routes or failed to run, record **coverage gap/scan failure**.

### 18.1. Admin Impact Cannot Be Assumed

If a record from user A is stored and readable by `admin-lab`, **that does not prove an admin executed a script**. You must verify the **admin renderer**, read permissions, policies, browser conditions, and execution state. Do not treat “an admin will open the page” as an event that occurred on a real system.

## 19. Classifying Risk Severity and Impact Scope

Do not assign a fixed severity to every stored XSS. Evaluate:

- **Who can submit data?** Public, authenticated user, partner, admin.
- **Who can view it?** Only the creator, other users, moderators, admins, privileged accounts.
- **Where is content displayed?** Public pages, dashboards, HTML emails, notifications, PDF/HTML exports.
- **Execution context:** origin, CSP/Trusted Types, sandboxing, iframes, and API access capabilities.
- **Session policy:** cookie flags, token storage, and auxiliary controls; never assume cookies will be leaked.
- **Replication paths:** caches, search indexes, notifications, history views.
- **Persistence duration:** does content survive for days or only in a short-lived draft?
- **Measured scope:** roles, build, browser, fixtures, and unchecked channels.

A **self-XSS** appearing only on the creator's private page has a different threat model than a stored XSS actually opened by **admins or other users**. However, external ingestion flows can make an apparently self-only field externally controllable. Assess based on **source control and viewer reach**, not merely the bug category name.

## 20. Plan for When Cleanup Fails

### 20.1. Statuses That Must Be Distinguished

| Status | Meaning | Action |
| --- | --- | --- |
| **CLEANUP_PASS** | Required surfaces checked; no markers remain accessible within scope | Archive evidence and close run |
| **CLEANUP_PARTIAL** | Primary record deleted, but index/cache/export/retention remains unhandled | Isolate data, assign owner, do not fully close run |
| **CLEANUP_FAILED** | Unable to delete record or risky payload still renders | Stop testing, restrict lab access, escalate |
| **CLEANUP_UNVERIFIED** | Delete command sent without readback/observation | Do not mark pass; add verification |
| **RETAINED_BY_POLICY** | Data remains in backups/audit logs per mandatory retention | Record owner, TTL, access rights, and restore plan |

### 20.2. Emergency Handling Runbook

1. **Stop** sending new requests; disable jobs or record-creating steps via authorized means.
2. **Isolate** surfaces containing markers from accounts outside the test team; if blocking a route/feature on staging is needed, notify the owner.
3. **Record IDs and minimal redacted evidence** to aid remediation and cleanup without spreading executable payloads.
4. **Execute targeted deletion** via approved API/DB teardown.
5. **Clean replicas**: indexes, caches, queues, notifications, exports.
6. **Re-verify** across applicable roles and channels within a bounded wait time.
7. If unresolvable, **escalate** to app owner, security, and data/platform owner, logging partial/failed status.
8. **Do not return staging to shared use** until the risky surface is resolved per policy.

If test data accidentally enters production or reaches real users, switch to the organization's **incident response procedure**; never try to cover it up by deleting logs or hiding results.

## 21. Reporting a Stored XSS Finding with Cleanup Evidence

### 21.1. Finding Record

| Field | What to Record |
| --- | --- |
| **Finding ID** | Internal tracking ID and stored XSS type |
| **Input source** | Method/path/field, actor, and trust boundary |
| **Storage** | Record ID, table/object per permitted disclosure level |
| **Render surface** | URL/view/role, output context, and DOM sink |
| **Build/tool versions** | App commit, browser, ZAP, Semgrep/CodeQL ruleset |
| **Observation** | Marker written/read and response evidence |
| **Execution verification** | Yes/no, harmless method, lab conditions |
| **Risk/impact** | Viewers and potential impact by context |
| **Classification** | TP/FP/needs verification/coverage gap |
| **Recommendation** | Encoding/sanitization/DOM changes and regression tests |
| **Cleanup manifest** | Run ID, record IDs, replicas/sinks cleaned |
| **Cleanup status** | PASS/PARTIAL/FAILED/UNVERIFIED and retention exceptions |
| **Owner/time** | Responsible owner, test date, deadline if incomplete |

### 21.2. Separating Observation from Conclusion

Example of a calibrated report:

~~~text
Observed:
  Marker LAB_XSS_CANARY_RUN_A1 was stored at test comment ID.
  Marker renders on moderator-lab page as text.
Inference:
  User A data can reach the moderator renderer.
Verified:
  No evidence yet of unintended browser execution.
  Classification: Needs verification (do not label confirmed XSS).
Cleanup:
  Source comment deleted; API GET returns 404.
  Search index still contains marker -> CLEANUP_PARTIAL.
Next owner:
  Search/platform team to process index and re-verify before closing run.
~~~

If XSS is verified in the lab, record **harmless execution evidence** and timestamps rather than vague phrasing like “script ran.” If output is handled safely, the record may be **justified FP** or **not reproduced**, depending on test thoroughness.

## 22. Integrating Testing and Cleanup into CI/CD

### 22.1. Four Control Layers

| Layer | Scope | Purpose |
| --- | --- | --- |
| **PR SAST** | Semgrep/CodeQL for DOM/template sinks, unsafe rendering, dataflow | Catch risky changes before deployment |
| **Unit/component** | Output encoding/sanitizer tests across contexts | Ensure rendering logic has regression cases |
| **Integration/lab DAST** | Create marker records, read across multiple roles/render surfaces | Test real save → read → browser flows |
| **Cleanup gate** | Delete fixtures, sync replicas, verify none remain accessible | Prevent tests from leaving harmful residue |

### 22.2. Pipeline Flow

~~~mermaid
flowchart TD
    A["PR / scheduled test"] --> B["Preflight: lab, quota, owner, fake deps"]
    B --> C["SAST + unit security tests"]
    C --> D["Create fixture and unique marker"]
    D --> E["Scoped DAST / browser tests"]
    E --> F["Collect redacted evidence"]
    F --> G["Cleanup in finally/teardown"]
    G --> H["Verify DB/API + index/cache + fake sink"]
    H --> I{"Cleanup complete?"}
    I -->|No| J["FAIL/PARTIAL + escalation"]
    I -->|Yes| K["Publish report, coverage, and gate"]
~~~

### 22.3. Conceptual Policy Schema (Not Directly Executable)

~~~yaml
# Internal responsibility model, not executable GitHub Actions/ZAP YAML.
stored_xss_test:
  scope:
    environment: isolated-staging
    allowed_writes:
      - POST /lab/comments
    allowed_reads:
      - GET /lab/comments/{id}
      - GET /lab/moderation/comments
    forbidden:
      - production-data
      - external-mail
      - external-webhook
  safety:
    marker_prefix: LAB_XSS_CANARY
    synthetic_accounts: true
    default_external_egress: deny
    max_records_per_run: 3
  tests:
    - verify_persistence
    - verify_render_for_user_and_moderator
    - verify_context_appropriate_output_handling
    - record_scanner_health_and_coverage
  cleanup:
    - stop_replication_jobs_for_fixture_if_approved
    - delete_created_records_by_id
    - clear_derived_test_artifacts
    - invalidate_cache_and_search_index
    - check_browser_and_fake_notification_sink
    - verify_cleanup_with_bounded_retries
    - revoke_test_session
  gate:
    fail_on_confirmed_security_regression: true
    fail_on_required_cleanup_failure: true
    do_not_treat_scan_failure_as_no_findings: true
~~~

These example fields **do not self-enforce** network ACLs or quotas. Real CI must enforce them via **jobs, secret managers, test harnesses, gateways, fake dependencies, and artifact ACLs**. Cleanup must not depend on the preceding test job succeeding: use **`finally`/after hooks** and an independent cleanup mechanism if a runner disconnects.

### 22.4. CI Statuses to Distinguish

| Status | Meaning |
| --- | --- |
| **PASS** | Required tests completed and cleanup passed, with no gate violations |
| **SECURITY_FAIL** | Regression test confirmed stored XSS or another security defect |
| **SCAN_FAILURE** | Tool errored or could not reach the render surface |
| **PARTIAL_COVERAGE** | Only a subset of roles/routes were tested |
| **CLEANUP_FAILED** | Test data remains accessible or could not be cleaned |
| **CLEANUP_UNVERIFIED** | No post-delete readback evidence |
| **NEEDS_TRIAGE** | Alert lacks sufficient evidence to conclude |

**Do not collapse statuses into “0 findings = PASS.”** A scan that finds no XSS yet leaves a marker in cache or an admin dashboard is not a completed security check.

## 23. When Data Persists Across Multiple Services

In microservices or event-driven architectures:

~~~mermaid
flowchart LR
    A["Comments API"] --> B[("Primary DB")]
    B --> C["Outbox event"]
    C --> D["Search service/index"]
    C --> E["Notification service/mail sink"]
    B --> F["Admin API"]
    D --> G["Search UI"]
    E --> H["Moderator inbox"]
    F --> I["Admin dashboard"]
~~~

A `DELETE` at the Comments API may only remove the primary record. The **Search service** may not have processed the delete event yet, the **notification outbox** may still hold the old message, and the **admin dashboard** may maintain a separate cache. That is why you need:

- **Correlate run ID/record ID** across service boundaries.
- Use **tombstone events** or system-supported delete propagation mechanisms.
- Ensure consumers **do not recreate records** from stale events.
- Design **idempotent cleanup**: safe to re-run if an initial attempt times out.
- Maintain **quarantine** for secondary pipelines that cannot yet delete or isolate records.
- Account for backup/restore, search snapshots, and independent retention policies.
- Explicitly document **what remains unverified**, never extrapolating from a single API.

If the architecture cannot guarantee verifiable cleanup, **restrict testing to harmless plain-text markers** and keep execution verification in a single-service lab that can be fully reset; never risk leaving executable content out of scope.

## 24. Hands-On Exercise: Stored XSS and Evidenced Cleanup

### 24.1. Scenario

A lab support desk app provides:

~~~text
POST   /lab/tickets/{ticketId}/comments
GET    /lab/tickets/{ticketId}
GET    /lab/moderation/tickets/{ticketId}
GET    /lab/search?q=...
DELETE /lab/tickets/{ticketId}/comments/{commentId}
~~~

Accounts:

- **`user-a-lab`:** authorized to comment on synthetic tickets.
- **`moderator-lab`:** authorized to read and moderate synthetic tickets.
- **`cleanup-bot-lab`:** authorized to clean only fixtures created by the run.

The system includes a **DB, search index, and fake notification sink**. There is no real email or webhook integration. The exercise requires only harmless markers; verifying browser execution requires a separate lab step and additional approval.

### 24.2. Steps

1. **Map the flow:** comment input → DB → read API → user and moderator templates/DOM → search results → fake notification.
2. **Preflight:** verify lab DNS/host, users/roles, fake dependencies, cleanup permissions, quotas, and network limits.
3. **Generate a unique marker:** e.g., **`LAB_XSS_CANARY_...`**; log run ID and cleanup deadline.
4. **Create one record:** send via test client through ZAP proxy; store the returned comment ID.
5. **Read as user A:** verify where the marker appears in HTML/DOM.
6. **Read as `moderator-lab`:** inspect the alternate view and identify the renderer; never use a real admin account.
7. **Check search/fake notifications:** determine whether data replicated and trace its retrieval path.
8. **Compare with SAST:** review the saving controller/service, templates, and DOM sinks; document each view's encoding/sanitization.
9. **Triage:** distinguish “stored”, “rendered”, and “browser-executed”; do not auto-mark confirmed if only a marker was seen.
10. **Cleanup:** delete source record by ID, clean search/cache/outbox/exports per lab procedure.
11. **Verify:** API, user/moderator UIs, search, and fake notifications no longer have an accessible marker.
12. **Report:** findings, coverage, cleanup status, retention exceptions, and responsible owner.

### 24.3. Sample Acceptance Table

| Criterion | Evidence |
| --- | --- |
| Scope and authorization | Lab host, test accounts, permitted route list |
| Marker and fixture | Run ID, comment ID, creation timestamp |
| Dataflow | Source → storage → render surfaces |
| Browser evidence | Whether marker renders as text or HTML/JS, role, and build |
| SAST | Semgrep/CodeQL findings, custom sinks, model limitations |
| DAST | ZAP history, redacted requests/responses, auth state |
| Classification | TP, FP, needs verification, or scan failure |
| Root-cause remediation | Context encoding, sanitizer policy, or DOM text API |
| Source cleanup | Delete/teardown executed, API readback |
| Replica cleanup | Index, cache, outbox, export, and browser checks |
| Retention | Unpurged backups/logs, owner, and retention window |
| Verdict | Accurate `PASS`/`SECURITY_FAIL`/`PARTIAL`/`CLEANUP_FAILED` |

## 25. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| “A saved comment equals stored XSS.” | Storage alone is insufficient; examine render paths and execution feasibility. |
| “An API returning JSON cannot have XSS.” | Clients can insert JSON into `innerHTML` or another unsafe template. |
| “Marker in HTML means a script ran.” | Must check encoding/DOM and real execution evidence. |
| “Checking the user page is enough.” | Admin, moderator, search, email, and exports may use different renderers. |
| “Deleting the record removes all test data.” | Indexes, caches, queues, revisions, backups, and artifacts have separate lifecycles. |
| “DELETE 204 means cleanup passed.” | Requires readback and replica verification. |
| “CSP replaces output encoding.” | CSP is a mitigation layer, not a substitute for context-safe rendering. |
| “An HTML sanitizer covers URLs, CSS, and scripts.” | Each context requires its own policy and appropriate sanitizer/validator tests. |
| “Semgrep finding `innerHTML` proves stored XSS.” | Requires source, sanitizer, reachability, persistence, and browser evidence. |
| “0 ZAP alerts means the system is clean.” | Crawler may not have reached the screen, lost session, or lacked rule support. |
| “Cleanup can happen after the report is closed.” | Plan and verify cleanup before declaring the test complete. |
| “Delete audit logs to remove payloads.” | Never destroy audit evidence/retention; handle via retention policy and proper isolation. |

## 26. Self-Assessment Questions

**Question 1.** A comment with a marker is saved to the DB and rendered properly as text on the user page. Can you confirm stored XSS?

**Question 2.** Why must lab moderator/admin interfaces be checked separately even if the user page escapes safely?

**Question 3.** When can a valid JSON string returned by an API create an XSS risk on the client?

**Question 4.** Why is the difference between **`textContent`** and **`innerHTML`** important?

**Question 5.** A comment was successfully deleted, yet the search index still holds the marker. What is the cleanup status?

**Question 6.** If `POST` succeeds in creating a record but the response times out so the harness never gets the ID, how should it be handled?

**Question 7.** Is it acceptable to submit an XSS test containing a callback to an external machine on a page visited by real admins?

**Question 8.** Why must every test dataset use a unique run ID, owner, and TTL?

**Question 9.** Only a marker appears in ZAP evidence, and the lab browser executes no code. Should it be logged as true positive or needs verification?

**Question 10.** CSP blocks a script in one case. Can output encoding/sanitizers be removed?

**Question 11.** After cleanup, immutable backups still contain the record. Should audit/backups be manually purged to report a pass?

**Question 12.** Why should a CI XSS scan job with zero findings still fail if cleanup fails?

**Question 13.** If stored XSS traverses a queue and search service, what limitation might single-repository SAST encounter?

**Question 14.** A renderer uses `th:utext` for sanitized rich text. What must be verified before considering it safe?

### Suggested Answers

1. No. Persistence exists, but if every relevant render surface treats the data as text, there is no execution evidence.
2. They may use different templates/DOM sinks and privileges; you cannot extrapolate from one UI.
3. When JavaScript passes untrusted values into an HTML-parsing DOM sink or an executable context without proper controls.
4. `textContent` inserts a text node; `innerHTML` parses HTML markup, requiring strict control for untrusted data.
5. **`CLEANUP_PARTIAL`** or **`CLEANUP_FAILED`** depending on policy and user reachability—not a pass.
6. You need a mechanism to look up fixtures by run ID/ownership with authorized cleanup and verification; never delete other users' data indiscriminately.
7. No. Test strictly on lab/synthetic roles and team-controlled targets; never collect real data.
8. For traceability, targeted cleanup, avoiding accidental deletion of wrong records, and recovery if a job fails mid-run.
9. **Needs verification** or a justified FP depending on conditions and test depth; marker evidence alone does not prove stored XSS.
10. No. CSP is only a mitigation layer; render contexts still need proper controls.
11. No. Follow retention policy, restrict access, document exceptions, and control restores; never delete audit logs against policy.
12. Because leftover test data can still impact future viewers; cleanup is a safety requirement independent of alert count.
13. Storage/retrieval flows across persistence and service boundaries may remain unconnected by running queries/rules; supplement with models and DAST evidence.
14. HTML allowlist policy, library/version, URL/attribute handling, where data enters the sanitizer, alternate render paths, and regression tests.

**Remember:** Stored XSS must be viewed as **a data lifecycle**, not merely a suspicious response: **untrusted input → storage → replication → rendering → browser → cleanup**. For DAST/SAST to provide real value, verify **execution flaws strictly within an authorized lab**, remediate with **context-appropriate output handling**, and **clean/isolate all test replicas with readback evidence**. A test run cannot be declared complete while leftover test data can still cause effects across UIs, indexes, queues, or other environments.
