# XSS payload detection: context-aware monitoring and detection of Cross-Site Scripting indicators

## 1. What is XSS payload detection?

**XSS payload detection** is the collection and analysis of signals to spot **inputs, outputs, or browser behaviors potentially tied to Cross-Site Scripting (XSS)**. The goal is not merely spotting strings that resemble HTML tags, but helping answer verifiable security questions:

- Is low-trust data reaching an **HTML, JavaScript, URL, CSS, or DOM sink** capable of interpreting it as syntax?
- Did a control such as a **WAF, application validation, CSP, Trusted Types, or sanitizer** reject an operation?
- Are there signs a request is probing multiple contexts, or that stored content is spreading across many viewers?
- Is the signal an **attempt, policy violation, vulnerable code path, or confirmed XSS execution**?
- Can the affected route, component, template, tenant, and software version be isolated **without storing raw payloads/PII**?

Within the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, injection flaws occur when untrusted data is interpreted as commands, queries, or executable syntax; scope spans SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defense. In the **Monitoring** chapter, XSS payload detection acts as a **detective/investigative** layer complementing **safe sinks, context-aware encoding, sanitization, CSP, Trusted Types, and authorization**.

> **Invariant:** Never treat “no payload observed” as proof of zero XSS, and never treat “payload observed” as proof code executed. Detection must report **what was observed, where, and at what confidence level**.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **reflected, stored, and DOM-based XSS**, along with their specific telemetry signals.
2. Design a detection pipeline across **edge, API, renderer, browser, CSP reporting, and logging**.
3. Explain why **regexes on raw strings** suffer high false positives and false negatives.
4. Explain **HTML/URL/Unicode parsing, decoding order, canonicalization, and nested contexts**.
5. Build a **structured event schema** carrying request ID, route, field, sink, and reason code while limiting sensitive data.
6. Apply **CSP violation reports** and **Trusted Types enforcement** appropriately without overestimating their guarantees.
7. Write safe, tested, bounded detection rules that never propagate executable payloads.
8. Triage alerts using concrete evidence of data reaching sinks, browser behavior, and user/tenant impact.
9. Design response playbooks, regression tests, metrics, and signal handling when scanners or libraries upgrade.

## 2. How detection differs from prevention and verification

| Activity | Question | Example |
|---|---|---|
| **Prevention** | How do we prevent text from becoming code/HTML? | Use `textContent` instead of `innerHTML`, autoescaping, URL allowlists. |
| **Detection** | Are signals suggesting probing or risky data paths? | WAF rule match, CSP violation, unsafe-sink telemetry. |
| **Verification** | Is there evidence untrusted data creates unintended DOM/syntax/behavior? | Browser test confirming unexpected elements or sink policy violations. |
| **Investigation** | Where did input originate, what code processed it, and who is impacted? | Link request ID, object ID, component, and deployment. |
| **Response** | How do we isolate, fix root cause, and check impact? | Disable unsafe HTML path, sanitize/quarantine stored content. |

### 2.1. A suspicious request does not equal successful XSS

~~~text
POST /comments
body.text = "<b>example</b>"
~~~

That string could be a technical example in a legitimate post. If the server stores it as text and the browser displays it via `textContent`, it is **not XSS just because it contains `<` and `>`**.

Conversely, XSS introduced by a **DOM logic or template/helper bug** might leave no corresponding raw request trace in WAF logs.

### 2.2. CSP reports do not necessarily prove exploitation

CSP violations can be triggered by browser extensions, third-party scripts, misconfigured deployments, or malicious input. They are **browser policy signals**, not automatic proof of malicious actors or data exfiltration.

### 2.3. Never substitute detection for fixing the sink

If code runs:

~~~javascript
// DO NOT DO THIS if value comes from a user.
panel.innerHTML = value;
~~~

adding a WAF rule does not prove every XSS variant is blocked. The right fix is **using a text sink or policy-compliant HTML sanitizer**; detection helps locate affected paths and catch regressions.

## 3. Threat model for XSS monitoring

### 3.1. Low-trust data sources

- URL queries/hashes, request forms/JSON, HTTP headers rendered later.
- Comments, reviews, profiles, chat messages, CMS rich text, and file metadata.
- Partner APIs, imported CSV/JSON, webhook bodies, and queue events.
- Client storage, `postMessage`, browser referrers, and extension data.
- Log/search events, error messages, or stack traces displayed on dashboards.
- Template snippets, HTML-to-PDF inputs, Markdown, and AI-generated content.

**Stored data is not automatically trusted.** A DB string may have originated from a user; when rendered inside an admin dashboard, the impacted audience shifts beyond the original author.

### 3.2. Sinks to observe

| Sink | Why it matters | Preferred defense |
|---|---|---|
| `textContent`, text nodes | Renders text, typically without HTML parsing. | Keep data-only; inspect downstream consumers. |
| `innerHTML`/`outerHTML` | HTML fragment parser can create new markup. | Avoid or use approved sanitizer/TrustedHTML. |
| `insertAdjacentHTML` | Inserts HTML source into the DOM. | Avoid raw user HTML. |
| `document.write` | Feeds strings to the HTML document parser. | Never use with untrusted input. |
| JSX/raw templates, `v-html` | UI framework escape hatches. | Render text or sanitized rich HTML. |
| `href`, `src`, `srcdoc` | URL navigation, resource loads, embedded documents. | Scheme/origin/resource policies and sandboxes. |
| Inline handlers/`eval` | Strings interpreted as JS source. | Fixed handlers/functions; never `eval`. |
| `style.cssText`/CSS sources | Lets data enter CSS grammar. | Property/value allowlists. |
| SSR/HTML email/PDF | Server rendering or non-browser HTML consumers. | Autoescape/sanitize + renderer isolation. |

A detector spotting `<svg` in a request **does not know** whether that data ever reaches any sink in this table. Therefore, correlate source, object, and **actual rendering path**.

### 3.3. Attack goals and impact

XSS can trigger actions under the viewer's session, read or alter the DOM, spoof UI, issue requests to APIs accessible to the page, or read on-screen data. Not every XSS can steal cookies: `HttpOnly`, origin policies, and CSP constrain capabilities. Assess **viewer privileges, origin, on-page data, and browser controls** rather than guessing impact solely from a payload string.

## 4. Distinguishing reflected, stored, and DOM-based XSS in detection

### 4.1. Reflected XSS

~~~text
User-supplied query parameter
  -> server inserts into HTML response
  -> browser parses response
~~~

Signals can include suspicious request parameters, a route returning `text/html`, and flawed output encoding. Still, **raw requests alone are insufficient**: verify server rendering and HTML context.

### 4.2. Stored XSS

~~~text
Write request -> database/CMS/queue -> later read
  -> admin/customer page -> DOM/HTML sink
~~~

Input signals may occur **hours or months before** a browser violation. Link **stored object ID/version, original write event, readership, and consumer component** to trace the true source. Never assume the reporting viewer's browser originated the payload.

### 4.3. DOM-based XSS

~~~text
location.hash / postMessage / storage / API response
  -> client-side transformations
  -> unsafe DOM sink
~~~

The server may serve a completely normal HTML shell; WAF request logs may lack any attack string in expected positions. DOM sink instrumentation, browser tests, Trusted Types violations, and source-to-sink analysis carry higher value than gateway regexes.

### 4.4. One source can reach multiple consumers

A product name may flow to a web SPA, SSR, HTML emails, admin dashboards, mobile WebViews, and PDF renderers. Detect per **consumer context and version**: the web SPA safely using `textContent` does not prove the admin dashboard avoids raw HTML.

## 5. Signal pipeline: from edge to browser

~~~mermaid
flowchart LR
  U["Browser / API client"] --> W["Edge / WAF"]
  W --> A["API + schema / sanitizer"]
  A --> D[("Storage / queue")]
  D --> R["SSR / frontend"]
  R --> B["Browser DOM + CSP/TT"]
  W --> E["Security event collector"]
  A --> E
  R --> E
  B --> E
  E --> P["Normalize + redact + deduplicate"]
  P --> C["Correlate request/object/sink"]
  C --> T["Triage + alert + investigation"]
  T --> F["Fix source-to-sink boundary"]
~~~

### 5.1. Edge/WAF signals

- XSS-related rule category or rule ID.
- Request route/method and privacy-protected source metadata.
- Action: `log`, `challenge`, `block`, or `allow`.
- Counts/frequency, grouped request IDs, bot-like repetition.
- Avoid logging full raw bodies to centralized logs by default.

**WAFs see requests**, yet lack visibility into template/DOM sinks or backend authorization decisions. WAF blocks can be false positives; WAF allows do not prove safe output.

### 5.2. Application signals

- Validation rejects when fields breach data contracts.
- Sanitizer stripping markup/attributes per defined policy.
- Attempts calling raw HTML helpers with untrusted sources.
- Template render errors on specific fields/objects.
- Server-defined route/component/DTO-field identifiers.
- Bounded detection rules matching by **field classification** without echoing raw payloads.

### 5.3. Browser signals

- CSP violation reports from report-only or enforced policies.
- Trusted Types violations when assigning plain strings to protected sinks.
- Runtime/client errors near renderers or markup parsers.
- **Authorized** component-level telemetry on unsafe sink invocations.
- Security regression tests asserting DOM structure.

### 5.4. Storage/worker signals

Stored content may be edited by low-privilege editors and distributed via notifications. For these sources, log **content ID/version/hash or record revision**, verified tenant/workflow, sanitizer policy version, and consumer class—never dumping entire bodies.

### 5.5. Every layer has blind spots

If the edge observes `&lt;...&gt;`, the browser may just render text; conversely, client JS passing `localStorage` data to `innerHTML` generates zero WAF XSS matches. Sound detection blends **complementary signal types** rather than treating any single layer as absolute proof.

## 6. Recognizing syntax cues without equating them to exploits

### 6.1. Reference cues

Notable token patterns **when appearing in fields meant strictly for plain text/IDs**:

- Tag-like markup such as `<tag>` or closing tags.
- Behavioral attribute names, e.g., starting with `on` in **HTML attribute grammar**.
- URL schemes outside allowlists at **URL-bearing sinks**.
- Strings capable of closing HTML comments, quoted attributes, or script elements **in the relevant parser context**.
- Unusual HTML entity/percent encodings or nested encodings on inputs that forbid them.
- Flows pushing data into **raw HTML sinks or code evaluation**.

**These are only hints**, not an exhaustive payload list or universal character ban. An HTML tutorial blog can legitimately contain every cue above.

### 6.2. Why searching only for `<script>` fails

XSS does not require a literal `script` tag in an HTTP request: numerous browser contexts, event handler attributes, URL behaviors, transformations, encodings, and DOM APIs exist. Still, **you do not need complex payload lists** for effective monitoring; measure **whether data hits unsafe sinks, violates policies, or causes parsers to build out-of-contract structures**.

### 6.3. Never replace output encoding with blacklists

~~~javascript
// DO NOT DO THIS: stripping one substring then using a raw HTML sink.
const filtered = userText.replaceAll("<script>", "");
node.innerHTML = filtered;
~~~

This is not a sanitizer. For plain text, use:

~~~javascript
node.textContent = userText;
~~~

For legitimate rich text, use a dedicated HTML sanitizer enforcing **tag/attribute/URL-scheme allowlists**, tested alongside integration paths.

### 6.4. Never treat unusual characters as malicious intent

Usernames with quotes, coding posts containing HTML, docs pages with JavaScript snippets, or math content using `<`/`>` are normal. **Alert severity must depend on field contract, sink, policy violation, and behavioral indicators**, not single characters.

## 7. Canonicalization: knowing which representation data is in

A request traverses multiple representations:

~~~text
Raw HTTP bytes
  -> HTTP content decoding
  -> UTF-8 decoding
  -> URL/form decoding (if form/query)
  -> JSON string parsing (if JSON)
  -> HTML/template rendering
  -> browser HTML entity parsing
  -> DOM insertion
~~~

Detectors **must not blindly decode until nothing changes**. Each interpreter has distinct grammar, encoding, and decode count; if a detector produces a different representation than the application, it generates false positives or misses flaws.

### 7.1. HTML entities mean different things in different places

~~~text
Text sent as: "&lt;b&gt;hello&lt;/b&gt;"
~~~

Assigned via `textContent`, viewers see the literal entity string; placed into HTML source, browsers decode entities as text at that position; if code explicitly HTML-decodes and passes to a raw HTML sink, the trust boundary shifts.

### 7.2. Percent-encoding is a URL component rule

`%3C` does not mean an HTML tag in every context. If the framework already URL-decoded `q` and the app URL-decodes it again, that introduces **another interpretation step** requiring review. Detectors should record `representation=decoded_query_value` rather than guessing.

### 7.3. Unicode normalization

NFC/NFKC alters certain string representations; normalization suits domain identifiers in specific scenarios but is **not a general XSS sanitizer**. Avoid inconsistent normalization across WAF, validation, storage, and rendering.

### 7.4. JSON inputs with escapes

In JSON source, `\u003c` decodes to `<` upon parsing; JSON escape decoding does not create XSS if the value renders as text. Detectors must recognize **this is a JSON-decoded string in a known field**, not just grep the raw body.

### 7.5. Evidence collection for investigation

To compare representations across layers, use **approved test fixtures or a restricted evidence path**. Never enable full raw-body logging in production “to see every encoding”. Where raw snippets are genuinely needed for investigation, cap size, scrub sensitive data, and enforce RBAC and separate retention.

## 8. Components of a sound detection rule

A rule can be modeled as:

~~~text
DetectionRule:
  name/version
  applicable fields or sink classes
  expected data contract
  representation stage (parsed, canonicalized, rendered)
  signal or policy violation
  context-specific confidence
  severity and action
  sampling/aggregation policy
  privacy/logging policy
  regression fixtures
~~~

### 8.1. Apply rules per field contract

A `username` field restricted to a narrow character set rejects other input at validation. An `articleBody` field permitting Markdown/HTML snippets has a distinct contract. **Never enforce uniform sensitivity** across all fields and force technical writers to strip syntax characters.

### 8.2. Separate rule match from action

A `rule matched` does not require `block`. During tuning, rules can run in `observe` mode to gauge false-positive rates, privacy impact, and severity. Clear defects like **untrusted strings reaching active HTML sinks** must be **fixed in code**, not merely flagged on requests.

### 8.3. Base confidence on real evidence

Example:

- **Low confidence:** markup-like characters inside a text field.
- **Medium confidence:** one actor sending repeated input variations toward an HTML-rendering endpoint and tripping validator/WAF rules.
- **High confidence for unsafe path:** telemetry confirms raw user values entered `innerHTML` without a sanitizer policy, or Trusted Types enforcement blocked the write.
- **Confirmed impact:** authorized test/investigation confirms data created unintended markup/behavior at the sink.

These levels are an **illustrative taxonomy**, not a universal numerical score. A standalone CSP violation never warrants declaring “confirmed compromise”.

## 9. Event schema design for XSS detection

Events should help pinpoint **where data could enter syntax** without capturing excessive content.

~~~json
{
  "eventType": "security.xss.signal",
  "schemaVersion": "1",
  "eventId": "evt-demo-006",
  "requestId": "req-demo-006",
  "time": "2026-11-30T09:00:00Z",
  "environment": "staging",
  "operation": "comments.create",
  "field": "commentBody",
  "sourceClass": "http_json",
  "sinkClass": "rich_html_renderer",
  "representation": "parsed_json_string",
  "signal": "DISALLOWED_HTML_ATTRIBUTE",
  "decision": "sanitize",
  "policyVersion": "comment-html-v4",
  "confidence": "medium",
  "contentIncluded": false
}
~~~

**All sample data above is illustrative**, not a mandatory schema. `operation`, `field`, `sinkClass`, and `signal` should be **allowlisted constants**, never copied from raw request bodies. Timestamps and sample IDs do not represent real incidents.

### 9.1. Core fields

| Field | Purpose | Privacy rule |
|---|---|---|
| `eventId`, `requestId` | Link access-controlled logs/traces. | Generated by trusted runtime, free of PII. |
| `operation` | Stable route/action. | Never use raw URL paths with user IDs as labels. |
| `sourceClass` | HTTP JSON, DB, queue, postMessage... | Enum; never record raw source text. |
| `sinkClass` | HTML fragment, URL, JS source, CSS... | Enum; avoid raw code or PII-containing selectors. |
| `signal` | Rule/violation/reason code. | Approved taxonomy. |
| `decision` | Observe, sanitize, reject, block. | Never equate “block = exploit”. |
| `policyVersion` | Ties to sanitizer/CSP/feature version. | Deployment metadata. |
| `actorScope`/`tenantScope` | Correlation and quotas. | Properly hashed/pseudonymized, access-controlled. |
| `contentLength` | Work bounds/risk scoring. | Numeric quantity; never log body. |
| `contentHash` | Group repetitions when needed. | Keyed hash with rotation to deter guessing/linkability. |

### 9.2. Do not log raw payloads by default

Payloads can hold **PII, authorization tokens, or HTML fragments with personal info**. Central logs have broad readership and long retention; raw payloads can also trigger **stored XSS inside log viewers** if UIs fail to escape them.

### 9.3. Hashes have privacy limits too

Unkeyed hashes of short or common strings fall to dictionary guessing. If linking repeated contents, consider **HMAC with a protected key**, rotation, and explicit scope/time windows; **never treat hashes as fully anonymized data**.

### 9.4. Field names and route labels can be sensitive

An event with `route=/admin/customer/12345` leaks a customer ID even without a payload. Use route template `/admin/customer/:id` and a separately governed reference ID, avoiding raw identifiers as high-cardinality metric labels.

## 10. Privacy-by-design in XSS monitoring

### 10.1. Collect only what is necessary

If the goal is catching a component misusing `innerHTML`, the event needs only `componentCode`, `sinkClass`, `policyVersion`, and `requestId`. **You do not need user text** to prove which DOM method was invoked.

### 10.2. Access control on diagnostic channels

- Aggregate dashboards display counts/ratios.
- Security investigators inspect event metadata under RBAC and auditing.
- Original content access goes through application data authorization, never public log links.
- Temporary evidence enforces **short retention, encryption, and restricted access**.
- Never forward raw captured content to third parties without a data-transfer policy.

### 10.3. Do not turn error loggers into new sinks

~~~javascript
// DO NOT DO THIS: raw user content built into HTML on log dashboard.
logDashboard.innerHTML = event.payload;
~~~

Use `textContent` or escaped template interpolation; especially avoid “safe HTML” markers on event messages.

### 10.4. Log forging and metric cardinality

Newlines/control chars in input forge log entries when loggers concatenate strings. User-supplied field names, URLs, or tags used as metric labels cause **cardinality explosions**. Emit structured **fixed labels** and cap value lengths where required.

### 10.5. Monitoring also needs resource budgets

Complex detector or WAF regexes can be abused for CPU exhaustion (ReDoS); telemetry queues can fill up; CSP report endpoints can be spammed. Enforce **byte caps, parser limits, rate limits, bounded queues, and backpressure** on the detection pipeline itself.

## 11. Detecting at the HTTP/API boundary: know fields and contracts

### 11.1. Observe after the framework parses the exact format

An HTTP body may be JSON, form, multipart, or text. Detectors should inspect **values parsed and validated by schema**, tagged with `operation`/`field` metadata. Re-parsing the raw body with a different parser handling duplicates/escapes differently creates parser discrepancies against the app.

~~~text
HTTP bytes / media type
    |
    v
Ingress size + encoding checks
    |
    v
Approved parser (JSON/form/...)
    |
    v
Schema/field validation
    |
    +-- invalid -> validation reason code
    |
    v
Approved source-to-sink routing
    |
    +-- signal about sink/policy violation
~~~

Rules on `username` must differ from rules on `blogPostMarkdown`. **Never treat HTML syntax in a blog post as attack proof**.

### 11.2. Example event when schema rejects input

~~~json
{
  "eventType": "security.input.rejected",
  "operation": "accounts.updateDisplayName",
  "field": "displayName",
  "reasonCode": "DISPLAY_NAME_CONTRACT_VIOLATION",
  "contentIncluded": false
}
~~~

The error code describes a **validation failure**, without claiming the input is XSS. Mistyped or oversized inputs should be classified by contract violation rather than labeled `XSS_EXPLOIT`.

### 11.3. Avoid letting detectors execute or render inputs

Never test-insert request data into HTML “to see if XSS triggers” in production. A detector is a **data-processing component**, not a browser sandbox authorized to cause side effects. For active verification, use an **isolated test harness, synthetic data, and strict bounds**.

### 11.4. Keep decisions consistent

If the validator rejects duplicate JSON keys while telemetry uses a map dropping duplicates, events misrepresent inputs; if the gateway percent-decodes twice while the backend decodes once, rule matches diverge from app reality. Explicitly track **stage, parser version, and contract** across the pipeline.

## 12. WAF signals: helpful, not final truth

### 12.1. What do WAFs observe?

Web Application Firewalls identify suspicious HTML/JavaScript syntax, encoding patterns, request anomaly scores, reputation/rate patterns, or rule groups within the HTTP data they receive. WAFs can block requests before reaching the app.

### 12.2. Limitations to account for

- **False positives:** technical documentation, posts with HTML snippets, names with special characters.
- **False negatives:** DOM XSS originating from client-side state or stored data absent from the current request.
- **Parser differentials:** WAF and backend interpret URL/JSON/encodings differently.
- **Context blindness:** WAF cannot tell whether a string hits `textContent` or `innerHTML`.
- **Version drift:** rule updates shift detection behavior or anomaly scores.
- **TLS/topology:** WAF observes only traffic decrypted and routed through its deployment point.

### 12.3. Recommended WAF event shape

~~~json
{
  "source": "edge_waf",
  "operation": "comments.create",
  "ruleGroup": "xss-pattern",
  "ruleId": "xss-rule-example",
  "action": "challenge",
  "anomalyBand": "medium",
  "requestId": "req-demo-006"
}
~~~

This is an **illustrative schema**. Rule IDs identify matched rules, not an exhaustive catalog of XSS behaviors. Never use raw `matchedData` as a metric label, as it leaks sensitive data and inflates cardinality.

### 12.4. When to block

Blocking out-of-contract requests (e.g., invalid JSON types) is usually a clearer application decision than generic blacklists. For WAF rules, weigh **confidence, baseline traffic, use cases, and false-positive cost** before switching from log-only to block/challenge. For sinks confirmed unsafe, **fixing the sink** is an independent duty regardless of blocking rules.

## 13. CSP violation reporting: browser-side signals

**Content Security Policy (CSP)** lets servers declare restrictions on scripts, styles, objects, frames, and resource/execution origins. Browsers can emit **violation reports** when actions violate policy, if reporting is supported and configured.

### 13.1. Report-Only vs enforced policies

- `Content-Security-Policy`: browser attempts to **enforce** supported directives.
- `Content-Security-Policy-Report-Only`: browser **evaluates and reports**, without blocking solely for that report-only policy.

**Report-Only is for observing compatibility/tuning**, not blocking. Some directives have Report-Only restrictions or varied browser support; always test on real target browser versions.

### 13.2. Sample experimental policy

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-uri /security/csp-reports
~~~

This illustrative policy will generate many reports if the app currently uses legitimate inline scripts. `report-uri` is a legacy mechanism still helpful for compatibility; modern deployments may use **Reporting API, Reporting-Endpoints, and `report-to`** depending on browser support. **Never assume all browsers send reports or support both identically.**

### 13.3. What does a violation report contain?

A report may include fields like:

~~~json
{
  "csp-report": {
    "document-uri": "https://app.example.test/page",
    "effective-directive": "script-src-elem",
    "blocked-uri": "inline",
    "disposition": "report",
    "source-file": "https://app.example.test/app.js",
    "line-number": 1
  }
}
~~~

Shapes and field availability vary by browser, CSP version, and reporting mechanism. This is an **illustrative example**, not a guaranteed client format.

### 13.4. CSP reports do not self-prove malicious payloads

A `blocked-uri=inline` report could stem from the app's own inline script, script injection, extensions, third-party widgets, or policy mistakes. Correlate with **deployment, route, user action, code stack, and DOM sink**.

### 13.5. Privacy considerations

`document-uri`, `source-file`, and `sample` (if enabled) can contain URLs/query params or fragments with sensitive data. Do not store full URLs/snippets by default; normalize to route templates, origin classes, and reason codes. Report endpoints receive client data and must **never treat report fields as authenticated proof**.

## 14. Designing a bounded CSP report endpoint

CSP reporting endpoints can be called directly by any network client, not just real browsers. They are **untrusted-data ingress endpoints**, needing parsing, rate limits, and quotas like any API.

### 14.1. Node/Express example capturing minimal metadata

~~~javascript
import express from "express";
import crypto from "node:crypto";

const app = express();

app.post(
  "/security/csp-reports",
  express.json({
    type: ["application/csp-report", "application/reports+json"],
    limit: "16kb",
    strict: true
  }),
  (req, res) => {
    // Legacy report shape, or a Reporting API array.
    const payload = req.body;
    const legacy = (
      payload && typeof payload === "object" &&
      !Array.isArray(payload) && payload["csp-report"]
    ) || null;

    const modern = Array.isArray(payload) &&
      payload.length > 0 &&
      payload[0] &&
      typeof payload[0] === "object"
      ? payload[0].body
      : null;

    const report = legacy || modern;
    if (report && typeof report === "object") {
      const directive =
        report["effective-directive"] ||
        report.effectiveDirective ||
        "unknown";

      const allowedDirectives = new Set([
        "script-src", "script-src-elem", "script-src-attr",
        "style-src", "style-src-elem", "style-src-attr",
        "object-src", "trusted-types"
      ]);

      // Do not log raw URLs, samples, request headers, or report bodies.
      // Labels are allowlisted to prevent metric cardinality blow-up.
      if (typeof directive === "string") {
        const label = allowedDirectives.has(directive)
          ? directive
          : "other";

        // Use a bounded security telemetry client in production.
        console.info("csp_violation_received", {
          eventId: crypto.randomUUID(),
          directive: label,
          source: "client_report",
          authenticated: false
        });
      }
    }

    // Do not echo payload back.
    return res.status(204).end();
  }
);
~~~

### 14.2. Limitations of the example

- Some browsers send legacy `application/csp-report`, others Reporting API batches via `application/reports+json`; shapes vary. Demo code **inspects only the first report** in a modern batch to show data minimization, not full production ingestion.
- Middleware `limit` still requires **ingress byte caps, rate/abuse limits, and queues/backpressure**.
- Endpoints should avoid requiring cookie auth or CSRF tokens so browser reporting works consistently; instead **treat reports as unauthenticated data** and never use them for authorization.
- Browsers may omit reports when offline, blocked by network policies, or unsupported. **Absence of reports never proves absence of XSS**.
- If sampling or report-only sampling is used in production, record sampling rates so metrics aren't misread.
- Keep raw `document-uri`/`blocked-uri` out of logs; if correlation is needed, use privacy-reviewed fields and server-side join policies.
- Parsers still need error handlers so malformed reports do not leak stack traces.

### 14.3. Testing the endpoint against spam

Test invalid JSON, large arrays, oversized batches, missing fields, wrong content types, and high request rates in staging with budgets. Never let a spoofed client report open a **confirmed security incident** without independent server-side evidence.

## 15. CSP policy development is a process, not a header string

### 15.1. Sequential rollout

1. Inventory scripts, inline handlers, third-party dependencies, and HTML sinks.
2. Design policies matching origin/nonce/hash needs and business workflows.
3. Enable **Report-Only** to collect compatibility and baseline signals.
4. Classify reports by directive, route, browser, release, and signal source.
5. Refactor unnecessary inline scripts/handlers; avoid adding `'unsafe-inline'` just to silence reports.
6. Enable enforcement by cohort/route with tests and rollback plans.
7. Continue monitoring reports, source-to-sink code, and browser tests.

### 15.2. Nonces cannot be constants in production

Script nonces must be **unpredictable, fresh per response**, and attached strictly to server-authorized script elements. Caching/SSR must account for per-response nonces. Literals like `nonce-EXAMPLE` are for documentation only.

### 15.3. Never rely on CSP to mask DOM bugs

CSP can block certain script executions, yet raw HTML can still enable **phishing/UI redressing, unwanted resource loads, or unintended displayed content**. Fixing flawed `innerHTML` remains essential even when browsers report blocked scripts.

### 15.4. Non-zero reports can actually mean progress

After enabling a stricter CSP, reports may **increase** because previously unseen behaviors are now detected/blocked. Never interpret rising report counts as rising XSS risk without checking **policy version, traffic, and denominators**.

## 16. Trusted Types: signals at HTML/script injection sinks

**Trusted Types** is a feature supported in certain browsers that controls assigning strings to specific DOM injection sinks; when enforced via CSP, passing plain strings to protected sinks is rejected.

### 16.1. CSP example

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

These directives are an **example on supporting browsers**. `trusted-types app-html` restricts which policy names can be created, while `require-trusted-types-for 'script'` enforces typed values on supported sinks. It is not a universal shield for all CSS/URL/database sinks.

### 16.2. Diagnostic value of a violation

If code executes:

~~~javascript
// May be blocked by Trusted Types enforcement in supporting browsers.
container.innerHTML = untrustedString;
~~~

and the browser sends a report, it exposes a **code path passing plain strings into a protected sink**. It **does not prove the string held an XSS payload or would execute unblocked**; nonetheless, that code path warrants review.

### 16.3. Never create pass-through policies to silence alerts

~~~javascript
// DO NOT DO THIS: policy performs no sanitization.
const unsafePolicy = trustedTypes.createPolicy("unsafe", {
  createHTML: (value) => value
});
~~~

Pass-through policies erase the signal while leaving the vulnerability intact. Where user-supplied rich HTML is genuinely required, policies must invoke a **version-tested HTML sanitizer enforcing allowlists and URL policies**.

### 16.4. Detect by code path rather than raw user string

Prefer events carrying `componentCode`, `sinkClass=html_fragment`, `policyName`, `releaseVersion`, and correlation ID. Never send full HTML fragments into telemetry; the violation alone identifies the **blocked operation type**.

### 16.5. Browser support affects reliability

If only a subset of clients supports Trusted Types, **normalize violation counts by sessions/client versions enforcing TT**. Never divide by total sessions across all browsers and conclude uniform protection.

## 17. Monitoring DOM sinks in the application

### 17.1. Prefer APIs with safe contracts

~~~javascript
function renderDisplayName(node, value) {
  if (typeof value !== "string") {
    throw new TypeError("Invalid display name");
  }
  node.textContent = value;
}
~~~

If a function renders plain text, **never add an optional switch to raw HTML**. Lint/sink review rules can scan codebases to verify these components never invoke `innerHTML`.

### 17.2. For rich HTML, measure policy decisions

~~~javascript
function renderCommentHtml(node, rawHtml, sanitizer, report) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 12000) {
    throw new TypeError("Invalid comment size");
  }

  // Sanitizer must be app-supplied and verified.
  const sanitized = sanitizer(rawHtml);

  if (typeof sanitized !== "string") {
    throw new TypeError("Invalid sanitizer output");
  }

  // Telemetry captures event metadata, not rawHtml.
  if (sanitized !== rawHtml) {
    report({
      operation: "comments.render",
      signal: "HTML_SANITIZER_TRANSFORMED",
      policyVersion: "comment-html-v4"
    });
  }

  // Appropriate only when sanitizer and sink policy are reviewed,
  // including Trusted Types returning TrustedHTML if enforced.
  node.innerHTML = sanitized;
}
~~~

**Warning:** This illustrates a **rich-markup boundary**. Under Trusted Types enforcement, `sanitizer` must integrate with a policy returning `TrustedHTML`, not a raw string. String inequality does not prove exploitation: sanitizers also normalize whitespace or valid attributes. Never treat this demo function as a complete sanitizer.

### 17.3. Monitoring must never alter security ordering

Never run a side-effectful detector or second HTML parser **before the sanitizer** just to log “matched payload”. Preserve the safe sequence: validate → sanitize → render, with async telemetry that neither blocks cleanup nor stalls UI.

### 17.4. Never blindly monkey-patch all browser sinks in production

Overriding `Element.prototype.innerHTML` or global DOM APIs can break frameworks/libraries, add overhead, conflict with Trusted Types, and over-collect data. Prefer **typed component interfaces, lint/taint checks, browser tests, and measured targeted instrumentation**.

## 18. Output-context monitoring: right location yields right conclusion

A request may contain HTML/JS-like text that the browser displays purely as text. Whether data causes XSS depends on **context**.

### 18.1. HTML text

- Safe sinks: `textContent`, text nodes, auto-escaped template interpolation.
- Monitoring: assert DOM creates no new elements from user strings.
- Never pass entity-encoded text into `innerHTML` to “decode” it, as that opens parser boundaries.

### 18.2. HTML attributes

- Fixed, quoted attributes or corresponding DOM properties.
- Event handler attributes like `onclick` are JS code contexts, **not plain text attributes**.
- Monitoring: code paths using dynamic attribute names, raw HTML attribute interpolation, or sanitizer-stripped attributes.

### 18.3. URLs

- `href`/`src` and server-fetched URLs need scheme/origin policies.
- An HTML-escaped URL can still carry a disallowed scheme.
- Monitoring: `URL_SCHEME_REJECTED`, blocked origin class, component code; never log full signed URLs/tokens.

### 18.4. JavaScript and JSON-in-HTML

- Avoid JS source interpolation, string handlers, and `eval`.
- When embedding JSON inside `<script type="application/json">`, guard against **HTML script termination**; JSON encoding alone is insufficient.
- Monitoring: confirm source-to-script-data paths serialize safely via tests, not by grepping requests for `<script>`.

### 18.5. CSS, SVG, and rich HTML

- CSS values can accept `url(...)` or varied property grammars.
- SVG behavior depends on embedding mode and sanitizer/browser handling.
- For rich HTML, logs should record **policy decisions** rather than claiming whether a tag was malicious.

## 19. Template/SSR diagnostics are signals, yet can leak data

Template errors can expose paths, source lines, object attributes, stack traces, and render context data. **Map to public codes** and restrict internal logs, especially when templates can be user-authored.

### 19.1. Never use raw template exceptions as payload-detection logs

~~~javascript
// DO NOT DO THIS:
console.error("Potential XSS", err.stack, templateContext);
~~~

Contexts can hold PII/secrets. Collecting more data does not improve detector accuracy without knowing which sink was hit.

### 19.2. Safer event format

~~~json
{
  "operation": "invoice.render",
  "sourceClass": "stored_data",
  "sinkClass": "html_template",
  "signal": "TEMPLATE_RENDER_ERROR",
  "errorFamily": "render",
  "requestId": "req-demo-007",
  "contentIncluded": false
}
~~~

Render failures are strictly **error signals**. Do not label them SSTI/XSS without evidence input became source code/HTML or tripped a relevant policy violation.

### 19.3. Development overlays

SSR/dev overlays can display code frames or stack traces. Disable public debug modes and avoid exposing server-side source maps out of policy. Monitoring should verify via integration tests that **public responses expose no internal template details**.

## 20. Stored-XSS detection: inspect both write and read paths

### 20.1. Checks at write time

When accepting comments or CMS content:

- Enforce schema, maximum length, and allowed content types.
- For plain text, store verbatim and render as text.
- For rich HTML, sanitize per policy or store structured documents and sanitize at render.
- When emitting signals, record **content reference/version, operation, sanitizer policy code**, without raw bodies.

### 20.2. Checks at read time

Many stored-XSS cases happen when **a new consumer** adopts raw HTML where older consumers were safe. Monitoring must track:

- Consumer class: web product page, admin dashboard, email, PDF, WebView.
- Template/component release version.
- Sink class and sanitizer policy version.
- Actor/tenant permissions and read data scope.
- CSP/Trusted Types violations from supporting browsers.

### 20.3. Never scrub historical data with regex “remove script”

If suspicious stored content is found, avoid mass regex replacements that corrupt valid data and miss browser grammar edge cases. Instead, **disable/fix the unsafe sink**, quarantine verified records, re-sanitize via allowlists, and preserve audit/rollback trails.

### 20.4. Never label stored input a payload before verification

A stored field containing a security tutorial legitimately holds HTML snippets. Avoid locking accounts or deleting records just because detectors see angle brackets; verify the contract and **how viewers can actually be impacted**.

## 21. Correlation: linking request, stored object, sink, and browser event

### 21.1. Why a single isolated alert lacks context

A WAF match on `POST /comments` and a CSP violation on `GET /admin/reviews` might relate to the same comment, yet **you cannot conclude that simply because both occurred the same day**. Require trustworthy, access-controlled, time-bounded linkage keys:

~~~text
comment.write
  requestId = R1
  contentRef = C42 / version 3
  tenantScope = T
      |
      v
comment.read
  requestId = R2
  contentRef = C42 / version 3
  consumer = admin-review-table
  release = frontend-24
      |
      v
browser violation
  pageRoute = /admin/reviews/:id
  sinkClass = html_fragment
  reportId = B1
      |
      v
correlation: candidate incident
~~~

If IDs are not generated/bound by trusted code, clients can spoof correlation IDs to trigger false attribution. **Never use client-declared values as sole identity keys.**

### 21.2. Progressive evidence

A case may evolve through:

1. **Input signal:** suspicious validation/WAF hit.
2. **Stored record signal:** suspicious field persisted per contract.
3. **Sink signal:** consumer uses raw HTML or sanitizer reports transformations.
4. **Browser signal:** CSP/Trusted Types violation matching route/release.
5. **Verified defect:** code review or tests confirm untrusted data can create out-of-contract structure/behavior.

Level 5 outweighs a regex match; **not every case needs all five steps**. If code review spots raw user input entering `innerHTML`, you already have a defect worth fixing even with zero flagged traffic.

### 21.3. Correlation must respect tenant boundaries

Security analysts may investigate cross-system, yet dashboards for tenant A must never expose event metadata from tenant B. Event stores, query APIs, and exports require **RBAC/tenant segmentation**; an event ID never grants read access to raw content.

### 21.4. Time windows and clock skew

Servers, browsers, and edge nodes have clock differences, and browsers can delay CSP reports. Correlation needs **event time + ingest time + tolerance window**; never discard valid links simply because browser reports lag, nor merge every nearby event into one attempt.

## 22. Classifying signals by certainty and impact

### 22.1. Signal taxonomy

| Signal tier | What is known for sure | What remains unknown |
|---|---|---|
| `INPUT_MARKUP_LIKE` | Field contains markup-like pattern. | Whether it reaches a sink, or intent. |
| `VALIDATION_REJECTED` | Input violated data contract. | Whether it was an XSS attempt or user typo. |
| `WAF_RULE_MATCH` | WAF matched a pattern under active rules. | Whether a browser will render/execute it. |
| `SANITIZER_TRANSFORMED` | Content was altered by sanitizer per policy. | Whether that edit stopped an exploit. |
| `TRUSTED_TYPES_VIOLATION` | Protected sink received non-policy value on supporting browser. | Whether value held malicious code. |
| `CSP_VIOLATION` | Browser reported a policy violation. | Whether cause was user input, extension, or app code. |
| `UNTRUSTED_TO_HTML_SINK` | Code/telemetry proves input reaches raw HTML path. | Whether another control blocked execution. |
| `VERIFIED_XSS_DEFECT` | Tests/code review prove out-of-contract browser/parser behavior. | Exact victim count/real impact needing investigation. |

### 22.2. Never name every signal `XSS_ATTACK`

When event names say “attack”, analysts subconsciously infer malicious intent and high severity. Use **observation-based names**. Add an analyst-updated `assessmentStatus`: `unreviewed`, `benign`, `defect-confirmed`, `incident-confirmed`.

### 22.3. Severity is more than confidence

A high-confidence defect on an unprivileged sandbox page differs from a defect on an admin dashboard holding sensitive records. Severity must weigh **viewer privileges, origin, reachable routes, persistence, audience, exploit preconditions, and active protections**.

### 22.4. Prioritization

An operational priority model might look like:

- **Immediate investigation:** code path rendering stored untrusted content via raw HTML on a privileged dashboard.
- **High:** CSP/TT signals spike post-deploy on a sensitive route alongside sink telemetry.
- **Medium:** repeated validation/WAF signals on an HTML-rendering route, sink unconfirmed.
- **Low:** legitimate posts containing HTML snippets flagged by overly broad rules.

These are **triage examples**, calibrated to your team's risk model and capacity.

## 23. Techniques to cut false positives

### 23.1. Anchor on data contracts

A rich-text editor allowing `<strong>` naturally generates tag-like inputs—that is normal. For rich content, monitor **sanitizer policy violations, unapproved attributes/URL schemes, and unsafe sinks**, not `<` characters alone.

### 23.2. Check browser/extension baselines

Some CSP reports come from browser extensions or automated tools. Never block users solely over unfamiliar source URLs. Compare **browser family, deployment build, route, script baseline, and report disposition** while maintaining privacy-by-design.

### 23.3. Distinguish authorized scanners

Organizations run DAST/pentests in staging or approved change windows, generating rule matches/violation reports. Tag traffic with an **infrastructure-issued authorized test campaign ID**, never trusting user query params like `scanner=true`.

### 23.4. Deduplicate by rule/route/time window

Repeated submissions can generate thousands of events; deduplicate by **stable signatures** such as `policyVersion + operation + signal + sinkClass`. Avoid collapsing events solely by IP or raw characters—that hides distinct tenants or vulnerabilities.

### 23.5. Feed benign confirmations back into tuning

When analysts confirm benign traffic, record **rule version, field contract, root cause, and a synthetic regression fixture** to improve the rule. Never simply disable detection globally or add permanent `allow *` exceptions.

## 24. Understanding false negatives and blind spots

### 24.1. Easy-to-miss scenarios

- Stored input rendered much later on a rarely visited route.
- DOM XSS from `location.hash` or `postMessage` invisible to the WAF.
- Browsers lacking Trusted Types support or omitting CSP reports.
- HTML/JS context shifting across decode/serialization steps or third-party renderers.
- Data arriving via queues/partners bypassing public ingress WAFs.
- User content entering HTML-to-PDF or non-standard WebViews.
- Payloads omitting literal `<script>` and evading naive regex rules.
- Signals dropped from sampling, network errors, or collector overload.

### 24.2. Expanding coverage without capturing all payloads

- Static analysis/taint tracking for raw sinks.
- Real-browser security tests across critical routes/components.
- Trusted Types enforcement on supporting clients.
- Tight CSP policies with calibrated reporting.
- Sanitizer policy telemetry and versioning.
- Stored object → consumer mapping audits.
- Separate reviews for HTML-to-PDF, mobile WebViews, and admin dashboards.

### 24.3. “Zero alerts in 30 days” is not proof of safety

If collectors broke, traffic shifted, or report-only headers vanished, counts drop to zero. Maintain **health metrics/coverage controls** to tell “no events” apart from “no data received”.

## 25. Analyzing trends and baselines properly

### 25.1. Denominators matter

Never graph raw daily WAF/CSP event counts alone. Normalize against:

- Total requests reaching policy-covered operations.
- Sessions/browsers supporting CSP/Trusted Types.
- Render operations for the relevant component.
- Created stored records and active consumer reads.
- Share of traffic with telemetry actively collected.

Report spikes may reflect policy rollout to more users rather than increased attacks.

### 25.2. Before/after deployment comparisons

Slice timelines by `releaseVersion` and `policyVersion`. If a component switches from `textContent` to `innerHTML` to add highlighting, Trusted Types violations can spike right after deploy. That is a **regression signal needing review** even when WAF traffic stays flat.

### 25.3. Seasonal/feature traffic

Launching a Markdown editor naturally increases HTML-like snippets. When alerts track feature adoption, check **data contracts and sink behavior** before assuming malicious intent.

### 25.4. Baselines must never become allowlists

A long-standing misuse of a raw HTML sink can look like a “steady baseline”. Steady does not mean safe; pair anomaly detection with **code reviews and security invariants**.

## 26. Designing a verifiable alert and SIEM pipeline

~~~mermaid
flowchart TD
  A["WAF, application, CSP, Trusted Types, CI tests"] --> B["Schema validation + bounded ingestion"]
  B --> C["Redact + fixed labels"]
  C --> D["Deduplicate + trusted-ID correlation"]
  D --> E["Versioned rules, calibrated thresholds"]
  E --> F{"Triage"}
  F -->|"Weak signal"| G["Aggregate trend / review later"]
  F -->|"Actionable"| H["Case with evidence and owner"]
  H --> I["Verify source-to-sink behavior"]
  I --> J["Fix code + regression test"]
~~~

### 26.1. Rule: sudden spike in CSP/TT violations

~~~text
IF:
  operation = "comments.render"
  AND signal IN {"CSP_VIOLATION", "TRUSTED_TYPES_VIOLATION"}
  AND report_count exceeds calibrated baseline
  AND releaseVersion recently changed
THEN:
  open triage case with route, release and coverage denominator
  do not mark "compromised" automatically
~~~

Thresholds depend on traffic, sampling, browser support, and collector health—not raw counts alone. This is **pseudocode**, not syntax for a specific SIEM.

### 26.2. Rule: source reaching raw HTML sink

~~~text
IF:
  static analysis confirms untrusted source reaches raw HTML sink
  AND no approved sanitizer/TrustedHTML boundary exists
THEN:
  fail CI or require security review
~~~

This rule outperforms payload grepping by **catching defects even with zero traffic**. Taint analysis still needs tuning for false positives where sources are properly constrained in context.

### 26.3. Rule: repeated input-contract violations

~~~text
IF:
  trusted principal/session cohort repeatedly triggers
  field-validation failures across adjacent render endpoints
THEN:
  raise investigation priority
  consider abuse controls under reviewed policy
~~~

Never auto-infer malicious intent: buggy clients or authorized tests can trigger this too. Never accept client-sent `scanner=true` as proof to skip inspection.

### 26.4. Never let client-sent events dictate severity

A CSP report claiming `severity=critical` is **unverified data**; SIEMs must compute severity from trusted evidence and policies. CSP reporting endpoints must defend against spam/rate/size abuse and never open incidents or lock accounts solely on unverified reports.

## 27. Triaging an XSS alert: investigation workflow

### Step 1 — Check signal quality

Did the event originate from WAF, application, CSP reporting, Trusted Types, or test automation? Is the collector healthy? Any recent policy rollouts, browser updates, sampling shifts, or clock skew?

### Step 2 — Separate observation from conclusion

Record `sourceClass`, `sinkClass`, `operation`, `policyVersion`, `decision`, `disposition`, and confidence; never label HTML-like input as “successful XSS execution”.

### Step 3 — Verify the data flow

Trace the controlling actor/producer, original stored revision if applicable, transforms/decoders, consumer routes, and exact template/DOM components reading the value.

### Step 4 — Verify the sink

Does code use `textContent`, escaped interpolation, sanitizers, `innerHTML`, inline handlers, URL navigation, or script sources? Follow helpers and widget libraries rather than stopping at the controller.

### Step 5 — Check controls and coverage

CSP `Report-Only` does not block; Trusted Types enforcement protects only supported sinks on supporting browsers; WAF blocks do not prove stored/DOM variants are covered.

### Step 6 — Assess impact

What privileges do the page and viewer hold? How long did the input persist, and did it reach an admin dashboard? What other customer/tenant data shares that DOM? Is telemetry sufficient to estimate how many users viewed it?

### Step 7 — Reproduce safely

In an authorized staging environment, use **sentinel markup and DOM assertions**; never test with live admin accounts or real cookies/tokens to execute exploit chains. Test in actual browsers/renderers where possible.

### Step 8 — Fix and monitor

Fix the source-to-sink boundary; consider disabling raw HTML paths or quarantining records per policy. Add regression tests and monitor **the same operation/policy/release** post-deploy; never treat dropping WAF counts as sole proof.

## 28. Case study: markup comment exposes raw HTML path in admin dashboard

### 28.1. System

A website accepts plain-text comments. Product pages use text interpolation, while the admin dashboard uses a grid plugin in raw HTML mode for highlighting.

~~~text
POST /comments (plain text)
    -> database
    -> GET /admin/reviews
    -> grid renderer uses HTML insertion
    -> browser CSP violation report
~~~

### 28.2. Signals

- API validation accepts strings under the length cap.
- WAF logs `INPUT_MARKUP_LIKE`, no execution proof.
- CSP report-only fires on the dashboard, with multiple potential causes.
- Code review confirms the renderer passes raw user comments into an HTML fragment sink.

**Only the final step verified the data-to-sink defect**; there was still no proof XSS was exploited in production.

### 28.3. Remediation

Where only text is needed, render via text nodes. Where highlighting is required, create **code-owned** `strong`/`mark` elements via DOM APIs and insert text segments via `textContent`. Never patch with regexes removing `<script>`. Audit other consumers including HTML emails, PDFs, WebViews, and search previews.

### 28.4. Sentinel test

~~~javascript
const row = document.createElement("div");
const sample = "<b>example</b>";

row.textContent = sample;

console.assert(row.textContent === sample);
console.assert(row.querySelector("b") === null);
~~~

This is a unit-level demonstration; integration tests with the **real grid component** must confirm zero unintended elements or handlers. Post-deploy, watch CSP/TT telemetry without treating zero reports as standalone proof.

## 29. Email, PDF, WebViews, and dashboards are consumers too

### 29.1. HTML email

Email clients parse HTML inconsistently; one client stripping scripts does not replace output encoding. Monitor **template classes, sanitizer policies, and test outputs** rather than waiting for browser CSP reports.

### 29.2. HTML-to-PDF/headless renderers

Renderers can fetch files/URLs and consume heavy CPU depending on config. Pair **HTML sink checks, network/asset policies, SSRF controls, sandboxing, and quotas**; never rely solely on browser CSP telemetry.

### 29.3. WebViews and native bridges

WebViews have origin policies, JS/native bridges, and capabilities distinct from desktop browsers. Review **app versions, allowed navigation, bridge scopes, and content origins**; test on real runtimes rather than inferring from WAF matches.

### 29.4. Log/SIEM dashboards

Log text can be attacker-controlled. If analyst UIs render raw logs via `innerHTML`, **monitoring introduces a stored XSS surface**. Render event fields as text, restrict evidence access, and never preview untrusted HTML inside privileged dashboard origins.

## 30. Python example: preliminary detection of markup-like input

On endpoints with **plain-text-only fields**, applications can emit low-confidence hints when values *look like markup*. This is **not an HTML parser, sanitizer, or complete XSS detector**.

### 30.1. Low-confidence flagging function

~~~python
from dataclasses import dataclass
import re

MAX_CHARS = 512
MAX_UTF8_BYTES = 2048

# Bounded heuristic, not proof of XSS.
TAG_LIKE = re.compile(r"<\s*/?\s*[A-Za-z][^<>]{0,120}>")

@dataclass(frozen=True)
class DetectionEvent:
    operation: str
    field: str
    signal: str
    confidence: str
    content_included: bool = False

def observe_plain_text(value: str) -> DetectionEvent | None:
    if type(value) is not str:
        raise ValueError("Expected a string")

    if len(value) > MAX_CHARS:
        raise ValueError("Text size exceeded")
    if len(value.encode("utf-8")) > MAX_UTF8_BYTES:
        raise ValueError("Encoded byte size exceeded")

    if TAG_LIKE.search(value):
        return DetectionEvent(
            operation="profiles.updateBio",
            field="bio",
            signal="INPUT_MARKUP_LIKE",
            confidence="low"
        )
    return None
~~~

### 30.2. Security implications

- Runs only on **parsed values** with character/byte limits.
- Never feeds strings to JS interpreters, template engines, or live browsers.
- Events use **operation/field constants**, capturing no raw inputs.
- Rules yield only **low-confidence hints**, never auto-deleting posts or locking accounts.
- Oversized data is rejected per business contract, never truncated to inspect a prefix while letting the remainder pass.

### 30.3. Never treat this result as a safety condition

Inputs bypassing regexes can still cause XSS in URL/DOM/template contexts or across decode layers. Conversely, valid HTML tutorials get flagged. **Never write `if (observe_plain_text(...) === null) innerHTML = ...`**.

### 30.4. Safe sinks must stay independent of detectors

~~~javascript
document.getElementById("bio").textContent = profile.bio;
~~~

Plain-text renderers always use text sinks. Where rich HTML is supported, enforce a dedicated **allowlist schema/sanitizer**, never switching to raw HTML just because a detector spotted no pattern.

## 31. Unit tests and browser regressions

### 31.1. Python unit tests

~~~python
def test_markup_hint_not_exploit():
    result = observe_plain_text("<b>Example</b>")
    assert result is not None
    assert result.signal == "INPUT_MARKUP_LIKE"
    assert result.confidence == "low"
    assert result.content_included is False

def test_normal_text():
    assert observe_plain_text("Hello!") is None

def test_oversized_value():
    try:
        observe_plain_text("x" * (MAX_CHARS + 1))
    except ValueError:
        pass
    else:
        raise AssertionError("Expected rejection")

def test_math_text_not_proof():
    assert observe_plain_text("2 < 3 and 5 > 4") is None
~~~

These tests verify the **heuristic event contract**, not that the application's output sinks are safe.

### 31.2. Playwright DOM regression illustration

~~~javascript
// Hypothetical test route/fixture existing only in staging/test env.
import { test, expect } from "@playwright/test";

test("plain comment stays text", async ({ page }) => {
  await page.goto("/test/comments/plain-text-fixture");

  const body = page.locator("[data-test=comment-body]");
  await expect(body).toHaveText("<b>example</b>");
  await expect(body.locator("b")).toHaveCount(0);
});
~~~

When a component misuses `innerHTML`, the DOM assertion catches the newly created `b` element. Test against **real components, routes, frameworks, and browsers**, not synthetic helpers alone.

### 31.3. CSP/TT tests

In a supporting browser, trigger an **authorized synthetic fixture** causing a protected sink violation; check report-only vs enforced mode, event arrival, and that collectors **do not store raw user values**. If reports vanish, inspect policy headers, browser support, network, and sampling before drawing conclusions.

### 31.4. Never use one payload set for every context

Plain text, rich HTML, JS-in-HTML, URLs, CSS, SVG, PDFs, and WebViews have **distinct parser semantics**. Test each contract/sink directly rather than using one regex or literal string as universal proof.

## 32. XSS payload detection testing matrix

Use **small synthetic fixtures** in authorized environments; never inject live tokens or PII into payloads/evidence.

| Case | Assertion/signal | Must not be inferred |
|---|---|---|
| Normal plain text | No auto-alert. | No alert ≠ every consumer is safe. |
| HTML article with `<b>` | Possible low-confidence hint. | Not malicious by default. |
| Text into `textContent` | Browser DOM creates zero tags. | No sanitizer needed for plain text. |
| Same text into raw `innerHTML` | Static/DOM review spots sink risk. | Do not wait for production exploit. |
| Policy-compliant rich HTML | Permits approved markup. | Does not allow all attributes. |
| Out-of-policy rich HTML attr | Sanitizer strips attr, logs reason. | Sanitizer transform does not prove exploit. |
| Disallowed URL scheme | URL validator rejects. | HTML escaping does not replace URL policy. |
| Event handler interpolation | Static analysis spots code sink. | Never log code payload as metric label. |
| Input into `srcdoc` | Review HTML document sink. | Iframe sandbox does not replace authz. |
| JSON-in-HTML | Browser cannot terminate script early. | JSON serialization alone is insufficient. |
| CSS enum | Fixed property/value mapping. | Never allow arbitrary CSS. |
| Markdown renderer | Sanitized HTML + DOM checks. | Markdown is not inherently trusted. |
| Stored content | Event links content revision to consumer. | Do not inspect only write paths. |
| Admin log viewer | Renders events as text. | Logs are not trusted HTML. |
| DOM from `location.hash` | Client-side tests/telemetry. | WAF may have zero visibility. |
| `postMessage` wrong origin | Origin/source/type checks. | CSP reports are not auth evidence. |
| CSP Report-Only | Violations logged without blocking. | Never label as blocked execution. |
| CSP enforce | Supporting browsers block policy violations. | Does not cover all HTML/UI abuse. |
| Trusted Types supported | Protected sinks enforce typed values. | Does not cover all browsers. |
| Browser lacks TT support | Coverage gap explicitly noted. | Zero reports ≠ safe. |
| Spoofed CSP report | Bounded ingestion, no auto-confirm. | Client reports do not self-authenticate. |
| WAF false positive | Valid technical text triaged properly. | Never lock accounts on one match. |
| JSON/URL decoding | Representation stage logged accurately. | Never decode repeatedly unconditionally. |
| Unicode/HTML entities | Context-aware parser tests. | Normalization is not a sanitizer. |
| Oversized payload | Capped prior to detection regex. | Detectors must not trigger ReDoS. |
| CSP report spam | Rate/queue limits and drop metrics. | Telemetry must not exhaust storage. |
| Unknown event label | Reject or map to `other`. | Never use user strings as labels. |
| Sensitive document URI | Route template, not full query. | Never store signed URLs. |
| Cross-tenant stored comment | AuthZ prior to reading event details. | Incident ID grants no read privilege. |
| Browser extension report | Baseline/cohort context. | Do not infer malicious actor. |
| Approved security test | Trusted campaign metadata. | Never trust client `scanner=true`. |
| Upgraded sanitizer | Rerun policy fixtures. | Never assume version behavior stays static. |
| Template error | Masked/error reason code. | Template error does not prove SSTI. |
| Zero reports | Check collector health and coverage. | Zero count ≠ zero risk. |

### 32.1. Negative and positive tests

**Negative:** unsafe sinks must reject untrusted strings, disallowed URLs/attributes must be blocked, report endpoints must handle malformed inputs safely, and errors must not leak raw payloads. **Positive:** technical articles must still display `<script>` as text, valid rich markup stays intact, and approved links work.

### 32.2. Privacy assertions

Send fake markers through test events and assert **public logs, SIEM labels, CSP event stores, and analyst UIs** exclude them. Where evidence retention is genuinely needed, enforce restricted stores, RBAC, and separate TTLs.

## 33. Dashboards, metrics, and coverage

### 33.1. Recommended metrics

- WAF rule matches by operation/action and rule version.
- CSP/TT violations by route, policy/release, and browser support cohort.
- Count of remaining `untrusted → raw HTML sink` paths in static analysis.
- Sanitizer transforms/rejects by policy version.
- Ingest failures, dropped events, queue backlogs, and report latency.
- Confirmed defects vs false positives; triage and remediation turnaround times.
- Browser regression test coverage on critical components.

### 33.2. Denominators determine meaning

~~~text
TT violation rate =
  violations on browsers enforcing TT
  / sessions or protected sink opportunities in that exact cohort
~~~

This formula is **conceptual**; not all implementations measure sink opportunities directly. If only 10% of users have the policy active, never divide counts by 100% of users to boast system safety.

### 33.3. Health is an independent metric

A dashboard can display:

~~~text
Edge event ingestion: operational/degraded
CSP headers installed on critical routes: %
CSP endpoint: operational/degraded
Trusted Types capable sessions: %
Reviewed raw HTML sinks: count
Critical browser renderer tests: passed/failed
Security event queue backlog/drop rate: monitored
~~~

If collectors fail and event counts hit zero, display a **telemetry gap**, never “no XSS”.

### 33.4. Keep raw payloads out of metric labels

User-supplied URLs, strings, or field names leak PII and cause cardinality explosions. Use **fixed enums, route templates, and bounded sampling**; put full evidence in an access-controlled store.

## 34. Incident response when XSS is suspected or confirmed

### 34.1. Verify severity and scope

Identify source/sink, route, policy/release, persistence, viewer roles, and browser evidence. Never wait for proof of active exploitation before fixing an exposed unsafe source-to-sink path.

### 34.2. Boundary-targeted containment

1. Switch plain text to safe sinks like `textContent`.
2. For rich HTML, apply a verified, versioned allowlist sanitizer.
3. Pause raw previews or quarantine affected records/features where necessary.
4. Audit other consumers: admin UIs, emails, PDFs, WebViews, caches.
5. Keep CSP/Trusted Types active as defense in depth per compatibility policies.
6. Never rely solely on raising WAF scores or regex tag-stripping.

### 34.3. Assess impact and handle sensitive data

Identify impacted viewers, page permissions/data, and rendered scope. Do not assume all cookies were stolen—`HttpOnly` and browser controls behave differently—nor ignore session-riding request risks. If session/token exposure is confirmed, execute revocation/rotation, forensics, and notifications per organizational policy.

### 34.4. Evidence and recovery

Record request/correlation IDs, content versions, routes, releases, and sanitizer/CSP policies. Keep any needed raw content in restricted evidence stores. Post-fix, **DOM tests, taint checks, URL/sanitizer regressions**, and release-scoped telemetry must collectively verify improvement.

### 34.5. Postmortem

Document trust-boundary root causes, which controls succeeded or failed, verified data impact, false-positive/negative costs, and why monitoring missed early signs. Add rules/tests to prevent recurrence.

## 35. Operationalizing XSS detection

### Step 1 — Inventory routes, fields, and sinks

Start with high-audience or privileged workflows: search results, comments, profiles, chat, admin dashboards, log viewers, email templates, and document previews. Document `sourceClass` and **actual sink implementations**, including third-party components.

### Step 2 — Classify data contracts

Label fields as `plain_text`, `approved_rich_html`, `url`, `css_enum`, `json_data`, etc. Rules carry distinct meanings per class; never apply “flag every HTML tag” and break technical documentation features.

### Step 3 — Fix obvious unsafe sinks first

Use `textContent`/escaped interpolation for plain text; URL scheme/origin allowlists for links; dedicated sanitizers for rich HTML; and remove `eval`, string handlers, and arbitrary template compilation on untrusted data. **Never wait for WAF/CSP reports to confirm** an unsafe untrusted-to-code path already visible in source.

### Step 4 — Design event schemas and privacy controls

Lock down `operation`, `field`, `sourceClass`, `sinkClass`, `signal`, `decision`, `policyVersion`, IDs, and retention. Use fixed labels, minimize raw payloads, and define read permissions for events vs evidence.

### Step 5 — Enable multi-layer signals

Connect WAF/app validation, sanitizer decisions, CSP Report-Only, Trusted Types (where supported), static analysis, and DOM tests. Never count the same single-request event reported across layers as **multiple independent proofs**.

### Step 6 — Validate CSP/report collectors

Verify headers on real routes, browser support, report endpoint Content-Types/shapes, rate/byte caps, queues, drop metrics, and spoofing threats. Start in Report-Only for compatibility tuning before enforcing per policy.

### Step 7 — Tune with valid data and synthetic fixtures

Run regression suites: posts with HTML snippets, math comparisons, Unicode text, valid/invalid URLs, and sanitizer-permitted HTML fragments. Feed false positives into tuning rather than adding permanent exclusions.

### Step 8 — Build an owned triage queue with evidence tiers

Distinguish `candidate`, `policy_violation`, `confirmed_defect`, and `incident_confirmed` per case. Never infer intent or damage from WAF signatures alone. Enforce owners, risk-tiered SLAs, and verifiable remediation steps.

### Step 9 — Canary and monitor post-release

Roll out CSP/TT or sanitizer updates by version/cohort; track legitimate content breakage, reports, render errors, queue backlogs, and client coverage. Keep explicit rollback steps without reopening raw HTML sinks as a “quick fix”.

### Step 10 — Review periodically

Whenever updating frameworks, UI libraries, sanitizers, browser policies, or rich-text features, re-verify **sink ownership, library versions, CSP reporting, and tests**. Monitoring is an ongoing lifecycle, not a one-time rule deployment.

## 36. Common misconceptions

**“Finding `<script>` means XSS occurred.”** No. It may simply be safely rendered prose in an article; check the sink and parser behavior.

**“No `<script>` means no XSS.”** False. XSS spans many contexts and can emerge after transforms or inside DOM sinks unseen by the WAF.

**“A payload-matching regex is a sanitizer.”** No. Regex detection never replaces HTML sanitizers, autoescaping, or safe DOM APIs.

**“Input passed a JSON parser, so it cannot be XSS.”** No. JSON values can still flow into `innerHTML`, event handlers, or inline script contexts later.

**“A WAF stops all reflected and stored XSS.”** No. WAFs suffer visibility limits, parser differentials, and blindness to client-side DOM execution.

**“A WAF rule match proves a malicious user.”** No. Technical docs, authorized scanners, and client bugs trigger matches too.

**“CSP Report-Only blocks scripts.”** No. It primarily observes and reports violations without enforcing blocking for that policy.

**“A CSP violation proves an attacker ran code.”** No. Violations can represent blocked actions, browser extensions, app bugs, or policy conflicts.

**“Trusted Types catches all XSS.”** No. It applies only to protected sink classes in supporting browsers; it does not replace server rendering, URL policies, or authorization.

**“A Trusted Types policy returning raw input is safe enough.”** No. Pass-through policies surrender content control.

**“Sanitizer modifications mean the payload was an attack.”** No. Sanitizers also normalize markup and strip harmless unallowed attributes from normal content.

**“No sanitizer edits mean HTML is safe for any sink.”** No. Output policies are scoped; an HTML-safe fragment is not automatically JS/CSS/SQL-safe.

**“A stored comment cleaned at write time is safe for all consumers.”** No. New consumers may invoke raw HTML paths, or sanitizer versions/contexts may drift.

**“Data inside logs is trusted.”** No. Log entries can carry user input; analyst dashboards must render them strictly as text.

**“URL percent-encoding stops all script URLs.”** No. URL scheme/origin validation and HTML/JS context policies are distinct layers.

**“Decoding repeatedly in detectors until unchanged is more accurate.”** No. It diverges from app behavior and induces false positives/negatives; bind each parser stage to its real contract.

**“CSP reports arriving at collectors are authenticated.”** No. Report endpoints receive raw client data vulnerable to spoofing and spam.

**“Using raw `blocked-uri` as a metric label is more informative.”** No. It risks leaking sensitive data and exploding cardinality.

**“Hashing raw payloads guarantees anonymity.”** No. Short strings fall to dictionary guessing and remain linkable; evaluate keys, retention, and scope.

**“Zero reports over several days proves zero XSS.”** No. Collectors may be dead or browsers may not support the policy.

**“Alert count alone measures risk.”** No. Consider denominators, coverage, traffic, severity, confirmed defects, and data impact.

**“An alert requires locking the account immediately.”** No. Triage, intent evidence, and abuse policies are needed to avoid harming legitimate users.

**“Seeing `<` rendered literally in UI tests is enough.”** No. Tests must check DOM structure, attributes, URLs, and real browser parser contexts.

**“CSP/TT can substitute for fixing `innerHTML`.”** No. They are defense in depth; code must use safe sinks or verified sanitizers.

**“Payload detection covers PDF and WebViews automatically.”** No. Those renderers possess unique capabilities and rarely send browser CSP reports.

**“Raising WAF thresholds is the only fix for false positives.”** No. Refine field classifications, separate content types, tighten app contracts, and instrument sinks.

**“Template render exceptions prove SSTI.”** No. Template errors have many causes; SSTI requires proof untrusted source was compiled/interpreted.

**“A SIEM event claiming `severity=critical` means a confirmed incident.”** No. Client or low-trust events can be forged; compute severity from verified evidence and policy.

## 37. Pre-merge and production readiness checklist

1. **Scope:** Are critical routes, fields, templates, and consumers inventoried?
2. **Data contracts:** Is each field classified as plain text, rich HTML, URL, or CSS data?
3. **Sink mapping:** Are final HTML/JS/URL/CSS/DOM sinks identified?
4. **Safe rendering:** Does plain text always use text nodes or escaped templates?
5. **Rich HTML:** Do sanitizers enforce allowlists, versioning, and integration tests?
6. **URLs:** Are scheme/origin/path/resource policies independent of HTML escaping?
7. **Scripts:** Is user data kept out of `eval`, handler strings, and template sources?
8. **Stored flows:** Are write revisions mapped to all downstream consumers/renderers?
9. **DOM flows:** Are `location`, storage, `postMessage`, and wrappers tested?
10. **WAF contract:** Are WAF vs backend parsing/normalization differences understood?
11. **WAF false positives:** Are technical content and valid Markdown tested?
12. **CSP:** Are Report-Only/enforced policies documented and tested in real browsers?
13. **CSP reporting:** Do endpoints enforce byte/rate limits without echoing input?
14. **Report authenticity:** Are browser reports never treated as server-authenticated facts?
15. **Trusted Types:** Is there a support matrix protecting appropriate sink classes?
16. **TT policies:** Are pass-through policies barred from silencing warnings?
17. **Source-to-sink rules:** Are static/taint checks enabled for raw HTML helpers?
18. **Representation:** Do detectors track URL/JSON/HTML decode stages accurately?
19. **No re-decoding:** Do detectors avoid arbitrary re-canonicalization outside app contracts?
20. **Rule versioning:** Do events include rule IDs/versions/field policies?
21. **Semantic labels:** Are matches prevented from automatically claiming successful XSS?
22. **Confidence:** Are input hints, policy violations, and verified defects distinct?
23. **Impact:** Does severity factor in role/origin/persistence/audience?
24. **Telemetry schema:** Do event fields use bounded enums/route templates?
25. **Privacy:** Are raw payloads/bodies/secrets excluded by default?
26. **Hashing:** Do pseudonyms enforce keys, retention, and threat-model checks?
27. **Log UI:** Do analyst dashboards render event text safely?
28. **Metrics:** Do labels omit full URLs, user text, and raw tenant IDs?
29. **RBAC:** Do event/evidence APIs enforce permissions and tenant isolation?
30. **Collector limits:** Are ingress, queues, sizes, CPU/rates, and drop metrics bounded?
31. **Health:** Are there alerts when collectors/reporters go silent?
32. **Sampling:** Are sampling rates and denominators explicitly recorded?
33. **Coverage:** Are browser support denominators and route coverage tracked?
34. **Correlation:** Do IDs come from trusted sources rather than client claims?
35. **Deduplication:** Are duplicate incidents prevented for a single request?
36. **Triage:** Are owners, queues, evidence tiers, and false-positive reviews defined?
37. **Response:** Do fixes target unsafe sinks rather than raising WAF scores alone?
38. **Tests:** Are DOM, sanitizer, URL, CSP/TT, and log-privacy assertions in place?
39. **Non-browser:** Are email, PDF, WebView, SSR, and admin dashboards reviewed?
40. **Rollout:** Are canarying, compatibility metrics, and safe rollbacks configured?
41. **Upgrades:** Do framework/sanitizer/WAF/browser policy upgrades trigger regressions?
42. **Audit:** Are incident response workflows and mitigation proofs documented?
43. **Governance:** Do rule/sink exceptions have owners, expirations, and rationales?
44. **Defense in depth:** Is detection kept strictly complementary to output encoding and authz?

## 38. Self-check questions

**Q1.** How does XSS payload detection differ from XSS prevention?

**A:** Detection surfaces XSS-related input/sink/policy signals for investigation; prevention stops untrusted data from becoming dangerous HTML/JS/URL syntax. Detection does not replace safe DOM sinks or sanitizers.

**Q2.** Why isn't `<b>hello</b>` automatically XSS?

**A:** It may be valid technical content. When rendered via `textContent`, browsers create no elements from the string; the actual sink determines risk.

**Q3.** Does a WAF XSS rule match prove a browser ran a script?

**A:** No. WAFs inspect incoming requests against rules without observing final context, rendering, execution, or impact.

**Q4.** How does CSP Report-Only differ from CSP enforce?

**A:** Report-Only observes policy violations without blocking solely for that policy; enforce instructs browsers to apply supported directives. Both require testing browser support and reporting transport.

**Q5.** What does a Trusted Types violation prove?

**A:** On enforcing browsers, a protected sink received a value violating typed policies. It highlights a code path for review without proving the input was a working exploit.

**Q6.** Why shouldn't raw CSP reports alone justify penalizing a user?

**A:** Report endpoints ingest client data that can be spoofed; reports can also stem from extensions or app code itself. Require correlated server/browser/code evidence.

**Q7.** An HTML tutorial keeps tripping XSS detectors; how should this be handled?

**A:** Verify the field contract is technical/rich text, dial down markup-like heuristics, and focus on sanitizer/URL/sink policies rather than banning valid characters system-wide.

**Q8.** Why must stored XSS detection link writes with reads?

**A:** Content may sit stored long before an admin or another user views it. Flaws often enter via new consumers rather than writes, requiring content-version and consumer/sink correlation.

**Q9.** How do you prevent SIEMs from becoming sensitive data stores?

**A:** Use structured fixed labels, request/content references, redaction/minimization, RBAC, and retention. Keep any strictly necessary raw evidence in separate access-controlled stores.

**Q10.** What do zero CSP reports prove?

**A:** Only that collectors recorded no events in the window. Verify headers, browser support, traffic, network, sampling, and health before concluding anything else.

**Q11.** How do you verify a component does not interpret plain text as HTML?

**A:** Pass synthetic markup-like strings in browser tests and assert `textContent` stays intact with zero unintended DOM elements/handlers; also review the source-to-sink path.

**Q12.** Finding an admin grid passing comments directly to `innerHTML`, what should you do?

**A:** Confirm the data flow, switch the renderer to text nodes or a policy sanitizer if rich HTML is genuinely required, audit sibling consumers, add tests, and monitor rollout—not just add regexes/WAF rules.

**Q13.** Why are denominators required when graphing violation counts?

**A:** Report counts depend on traffic, policy rollouts, and browser support. Comparing raw counts across days misrepresents actual risk.

**Q14.** Can XSS monitoring itself suffer DoS?

**A:** Yes. Expensive regexes, spammed report endpoints, raw payload logging, and high metric cardinality can exhaust resources. Enforce byte/rate/queue/retention caps.

## 39. Remember

**XSS payload detection is a multi-signal observation system, not a keyword-hunting regex.** It connects source, field contracts, transformations, output sinks, browser policies, and dataflow evidence to distinguish markup-like inputs; validator/sanitizer/WAF/Trusted Types/CSP blocks; code paths using unsafe sinks; and verified XSS defects in authorized environments.

**Reliable implementation:** guard data at sinks via text APIs/autoescaping, sanitizers, and URL policies → collect structured metadata from edge, app, renderer, and browser → minimize sensitive data → correlate via trusted IDs → triage by confidence/impact → fix the exact trust boundary → regression-test and track policy versions, coverage, and collector health. CSP, Trusted Types, WAF, detection rules, and SIEM are **defense in depth**, never replacements for source-to-sink security design.

This applies the principle from **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **untrusted data must never dictate interpreter syntax or execution capabilities; nor should monitoring turn that data into a new leakage or attack vector**. Sound security conclusions always state **what was observed, at which boundary, and within what evidence limits**.
