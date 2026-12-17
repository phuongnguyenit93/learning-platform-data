# Removing Sensitive Data from Evidence and Report Files

A security test result can be technically accurate yet **the security tool's own report can become a data leak**. For example, OWASP ZAP saves a request containing a session cookie; a HAR report retains the full `Authorization` header; Semgrep detects a hardcoded API key and an automated PR comment copies the raw key value; CodeQL SARIF embeds a code snippet containing a password; or an XSS screenshot inadvertently captures customer information. Publishing those files into CI artifacts, tickets, emails, or shared storage can expand the exposure of sensitive data.

This lesson belongs to the **Interpreting Findings** chapter of the **DEVSECOPS_SAST_DAST** module, tying into distinguishing SAST/DAST, verifying findings, and integrating checks into CI/CD. The focus is **minimizing sensitive data in evidence and reports** while retaining enough information to verify findings, fix bugs, and evaluate false positives.

**After this lesson, you will be able to:**

- Identify secrets and personal data inside HTTP exchanges, code snippets, SARIF, JSON, HTML/PDF, images, videos, and CI logs.
- Distinguish **non-collection**, **omission**, **redaction**, **masking**, **pseudonymization**, and **encrypted storage**.
- Design a model separating **access-restricted raw evidence** from **sanitized derived reports** tailored to recipient needs.
- Build workflows using **allowlists, fail-closed checks**, and synthetic canary testing before publishing reports.
- Read high-risk fields in outputs from **Semgrep, CodeQL/SARIF, and ZAP/HAR**.
- Preserve the trustworthiness of SAST/DAST conclusions after removing sensitive content, managing `NEEDS_VERIFICATION`, `FALSE_POSITIVE`, and `FIXED` states.
- Design CI/CD publication gates and respond properly if a report has already leaked real data.

> **Practice principle:** Use only authorized test reports and test accounts. Examples contain synthetic values such as `TEST_ONLY_EVIDENCE_CANARY_001`, never real secrets. Never paste real system tokens, cookies, keys, or PII into tickets, study notes, prompts, or online tools to “test redaction.” Whenever real credentials are suspected of being shared, treat it as an incident—not merely a formatting bug.

## 1. Evidence Is Both Essential and Potentially Dangerous

A quality finding must demonstrate **what happened, where, under what conditions, and why it violates security policy**. It does not necessarily need to include the entire HTTP capture or every surrounding line of code.

| Tool or Source | Data Useful for Triage | Data to Exclude from Broadly Shared Reports |
|---|---|---|
| Semgrep | Rule ID, code location, issue class, commit, source/sink class | Literal secrets, full code blocks, messages echoing source data |
| CodeQL | Query ID, CWE, source → sink dataflow, build/version | Full snippets, variables holding secret values, sensitive paths |
| ZAP | Alert/risk/confidence, method, route, status, verification conditions | HTTP History, bearer/cookies, request/response bodies, session database |
| HAR/browser trace | Operation sequence, response status, content type | URLs with tokens, headers, cookies, postData, response content |
| CI/test | Test ID, artifact digest, outcome, environment | Runner secrets, CLI arguments, debug dumps, assertions leaking data |
| Screenshot/video | Visual layout, DOM state, failing screen | Real emails/addresses, DevTools tokens, private messages |
| HTML/PDF report | Finding summary, impact, owner, recommendation | Embedded JSON, metadata, text layers, attachments with raw data |

**Example:** To prove a BOLA flaw, a team may need to know `buyer-B` accessed `buyer-A`'s fixture object and received `200`, when expected was DENY. The report does not need to print order contents, A's email, or B's token. Raw details should only be viewed inside an **access-restricted evidence store** when genuinely justified.

### Three Questions Before Collecting Data

1. **What is the proof objective?** Confirming SQL injection, cookie flags, authorization flaws, code paths, or regressions?
2. **Who needs to read it?** Direct developers, triage team, ops, auditors, management, or external partners?
3. **How long must the data persist?** Only for the test run, until fix verification, or per approved evidence retention policy?

Without a clear need, **do not collect it**. Collecting less upfront is far safer than recording everything and trying to scrub it later.

## 2. Classifying Sensitive Data in Evidence

| Data Category | Examples | Risk | Default Handling |
|---|---|---|---|
| Credentials | Passwords, access/refresh tokens, API keys, session cookies, private/signing keys | Account/session takeover or service impersonation | **Never include values in shared reports** |
| Single-use tokens / signed URLs | Reset links, invitations, signed download URLs, OAuth codes | Privilege abuse while valid | Omit raw value; evaluate revocation if leaked |
| PII | Full names, emails, phones, addresses, account identifiers | Privacy violation, identity inference | Use synthetic fixtures, omit, or pseudonymize under controls |
| Business data | Orders, balances, records, contracts | Exposure of proprietary assets | Retain only data class and verification outcome |
| Infrastructure details | Internal IPs, DNS, buckets, filesystem paths, connection strings | Topology exposure; may contain secrets | Restrict by recipient group |
| Source code | Internal snippets, config values, dataflow traces | IP, secret, or design leakage | Reviewed code/line references; limit raw snippets |
| Security metadata | CWE, rule/query ID, category, severity, status | Usually required for reporting | Share per recipient policy |
| Evidence reference | Reference ID pointing to evidence store | May reveal data location | ID must never act as a bearer capability link |

**Do not rely solely on field names.** Credentials can sit in custom headers like `X-Internal-Credential`, custom-named cookies, query params `ticket`, `sig`, JWTs, or opaque strings lacking the word `password`. PII can sit directly inside URL paths or filenames.

**Base64, URL encoding, and HTML escaping do not remove secrets.** A Base64 response body in a HAR still carries the data; a visually blacked-out PDF may still retain its underlying text layer.

### “Mere Metadata” Can Also Be Sensitive

Fields such as `tenantId`, `customerReference`, `Host`, `Referer`, `User-Agent`, source file paths, and timestamps can enable linking to an individual, environment, or confidential project. Classify by **content and context**, not file extension or field name alone.

## 3. Separating Raw Evidence Stores from Distribution Channels

A sound workflow separates **raw evidence** from **derived sanitized reports**. Never use the same raw HAR file both for deep technical debugging and as an attachment on a ticket accessible to every project member.

```mermaid
flowchart TD
    A["Scanner / API tests / browser trace"] --> B{"Need to keep raw evidence?"}
    B -->|No| C["Extract only required metadata"]
    B -->|Approved| D["Restricted evidence store"]
    D --> E["Transform via allowlist + policy version"]
    C --> E
    E --> F["Schema validation + canary + secret checks"]
    F --> G{"Publication gate?"}
    G -->|Fail / unknown| H["Quarantine and manual review"]
    G -->|Pass| I["Derived report"]
    I --> J["Tickets / dashboards / partner reports"]
    D -. "Authorized personnel only" .-> K["Investigation team"]
```

### Zone A — Restricted Evidence

Keep raw requests, responses, code snippets, or traces only when **genuinely necessary** and authorized. When retained:

- Use staging and low-privilege test accounts at the source.
- Encrypt storage, enforce role/group RBAC, audit access, and enforce retention limits.
- Restrict download and redistribution rights.
- Never put raw credentials into filenames, object tags, access links, or logs.
- Issue reference IDs for authorized staff lookup; **never** use signed URLs as evidence IDs in public reports.
- Support retention-based deletion, targeted holds when required for investigations, and avoid creating extra copies.
- If evidence contains real credentials exposed outside scope, **revoke/rotate them** rather than merely tightening read ACLs.

Retaining raw evidence should not be the default. If a test canary and route/status metadata suffice to prove the issue, dropping raw traffic is usually better.

### Zone B — Derived Reports

Keep only the data needed by recipients:

```json
{
  "finding_id": "SEC-017",
  "tool": "SAST_OR_DAST",
  "category": "broken-object-authorization",
  "method": "GET",
  "route_template": "/api/orders/{id}",
  "expected": "DENY for cross-owner access",
  "observed": "200 with unauthorized test-only field set",
  "environment": "staging",
  "artifact_ref": "approved-build-digest",
  "state": "NEEDS_VERIFICATION",
  "owner": "orders-team",
  "restricted_evidence_ref": "EV-RESTRICTED-017"
}
```

This example does not represent a verified real finding. `restricted_evidence_ref` must never grant automatic access; viewers must hold independent authorization in Zone A.

## 4. Principles for Effective Sanitization

### 4.1. Data Minimization Before Redaction

Configure scanners/test frameworks **not to log** request headers/bodies unless needed. Reduce verbose HTTP logging, disable unnecessary trace/screenshot exports, and use test accounts instead of production credentials. Apply redaction afterward at the report export layer.

A sanitizer running **after a job already printed raw tokens to stdout** cannot scrub those tokens from CI logs. Protect the **data capture path before the report file is even written**.

### 4.2. Allowlist Over Passthrough + Regex

For a broad report, pick `finding_id`, `rule_id`, `route_template`, `severity`, and `status`. Never copy an entire JSON object and delete only a few keys named `password` or `token`; fields like `extra`, `data`, `body`, or `properties` can harbor unexpected data.

### 4.3. Fail Closed on Unknown Input

```text
if input_schema_unknown:
    mark REPORT_UNVERIFIED
    quarantine
    block publication
else:
    derive with approved allowlist
    validate output schema
    scan for canary and sensitive patterns
    if validation fails:
        mark SANITIZATION_FAILED
        block publication
    else:
        request approval / publish by policy
```

Never allow a **fallback to upload raw results** when a sanitizer fails or lags. Never treat an empty report caused by a parse error as “0 vulnerabilities.”

### 4.4. Do Not Alter Finding Semantics

Sanitization must never turn `NEEDS_VERIFICATION` into `CONFIRMED`, nor strip vital proof while keeping a confident conclusion. When readers need more detail to confirm, grant restricted-store access or retest with synthetic fixtures; **never re-insert secrets into shared reports**.

### 4.5. Apply Before Every Distribution Channel

- CI artifact uploads and PR comments.
- Automated issues/tickets/chat/emails.
- Dashboards, SIEMs, or shared log stores.
- HTML/PDF exports, CSVs, screenshots, and videos.
- External analytics systems and AI tools receiving reports.

Automated distribution must depend on passing the **publication gate**, not merely a scanner exit code of 0.

## 5. Distinguishing Removal and Protection Mechanisms

| Mechanism | Purpose | Must Not Be Assumed |
|---|---|---|
| Omit / do not collect | Avoids creating copies of credentials | That sufficient proof exists for every finding |
| Allowlists | Keeps only explicitly permitted fields | That every value inside a permitted field is harmless |
| Schema-based redaction | Strips values at known locations | That unknown, encoded, or image-embedded tokens are caught |
| UI masking | Hides raw values on screen | That underlying files/source omit raw data |
| Pseudonymization | Replaces real people with `actor-A` | That the mapping table needs no protection |
| Keyed HMAC | Creates correlation fingerprints when truly needed | That keys can be exported or fingerprints reused globally |
| Unsalted hash | Specific uses per threat model | That low-entropy passwords/emails become safe public data |
| Encryption at rest | Protects against certain storage-loss scenarios | That authorized readers cannot view secrets |
| RBAC and audit | Restricts access and logs views | That downloads/re-sharing risks vanish |
| Retention | Limits copy lifetime | That already-copied credentials are revoked |

**Directly hashing tokens or emails is not a safe default redaction method.** Low-entropy tokens can be brute-forced; identical hashes correlate users across reports. Unless correlation is strictly necessary, omit fingerprints.

**Blur/CSS hiding is not data removal.** Text hidden visually in the UI may remain in HTML source, embedded JSON state, PDF text layers, or raw screenshots.

## 6. URL Sanitization: Query Strings Are Not the Only Secret Carrier

A URL can hold secrets in authority, path, query, signed redirects, or fragments captured by browser traces:

```text
https://user:TEST_ONLY_PASS@api.staging.example.test/api/orders/ord-test-101
        ^^^^^^^^^^^^^^^^^^^    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        authority credentials   path may contain IDs/PII

?access_token=TEST_ONLY_TOKEN&email=test@example.invalid
 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
 query containing tokens or PII

#fragment_with_test_only_state
 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
 fragment may be captured by JS/traces
```

**Stripping only query strings is insufficient**: reset tokens/signed URLs can appear in paths; credentials can appear in authority; unmapped URLs can contain customer names or custom keys.

### Using Trusted Route Templates

| Raw URL in Evidence Zone | Shareable Metadata |
|---|---|
| `/api/orders/ord-test-101?access_token=...` | `GET /api/orders/{id}` |
| `/api/users/u-test-19/profile` | `GET /api/users/{id}/profile` |
| `/api/reset/TEST_ONLY_TOKEN...` | `POST /api/reset/{token}` |
| `/api/search?q=...&tenant=...` | `GET /api/search` |
| Path lacking an approved mapping | `UNMAPPED_ROUTE` + restricted reference |

Route templates should come from a reviewed **API contract/router inventory**, rather than broad regexes preserving unknown path segments. If a route is unmapped, **never fall back to the raw path**.

### Avoid Distorting Results When Normalizing URLs

A finding involving path traversal, proxy normalization, or cache keys may require raw path bytes to prove root cause. In shared reports, describe the discrepancy **semantically** (e.g., proxy classified public, origin routed private) while keeping raw bytes in the restricted store when needed. A sanitizer is **not a vulnerability verdict oracle**.

### Do Not Turn Evidence Into Token-Bearing Hyperlinks

Never put URLs containing bearer/query tokens into `href` attributes of HTML, Markdown, or tickets. When linking to reports, use access-controlled permalinks containing no credentials in the URL. A signed download URL **can itself be a credential**.

## 7. Headers, Cookies, and Session Information

| HTTP Field | May Contain | Handling in Broad Reports |
|---|---|---|
| `Authorization` / `Proxy-Authorization` | Bearer/Basic credentials | Omit value |
| `Cookie` | Session, CSRF, identifiers | Omit; note “cookie-based auth” only if needed |
| `Set-Cookie` | Session or refresh tokens | Omit value; extract `Secure`/`HttpOnly`/`SameSite` flags if required |
| `X-API-Key` / custom auth | Service keys | Omit; do not rely only on fixed field names |
| `X-CSRF-Token` | Anti-CSRF token | Omit value |
| `Referer` | URL with queries/tokens/PII | Never publish raw |
| `Location` | Redirect with auth codes/signed URLs | Use reviewed origin/route classification |
| `Forwarded` / `X-Forwarded-For` | IPs and topology | Strip or coarsen per policy |
| `User-Agent` | Client metadata/identifiers | Keep class only if genuinely needed |
| `Content-Type` | Media type | Often useful, still validate values |

### When a Finding Involves Cookie Flags

Reports do not need the cookie value:

```json
{
  "finding_id": "COOKIE-FLAGS-001",
  "cookie_role": "session",
  "observed": {
    "Secure": false,
    "HttpOnly": true,
    "SameSite": "Lax"
  },
  "cookie_value": "[OMITTED]",
  "status": "NEEDS_VERIFICATION"
}
```

Values are illustrative, not real test results. Parse cookies strictly per protocol and verify each flag; if the cookie name itself reveals internal architecture, replace it with a functional role label.

**Header names are not always harmless.** A custom auth header can reveal internal architecture; when disclosure is unnecessary, describe it as a “custom authentication header” instead of printing the literal name.

## 8. Request and Response Bodies: JSON, Form, Multipart, GraphQL

Login requests, API updates, file uploads, and error responses can embed sensitive data deeply.

```json
{
  "username": "TEST_ONLY_USER",
  "password": "TEST_ONLY_PASSWORD",
  "profile": {
    "email": "test@example.invalid",
    "phone": "TEST_ONLY_PHONE"
  },
  "payment": {
    "account": "TEST_ONLY_ACCOUNT"
  }
}
```

Summaries usually need only:

```json
{
  "operation": "POST /api/login",
  "request_schema": "LoginRequest",
  "response_status": 401,
  "sensitive_field_classes": ["credentials", "contact_details"],
  "request_body": "[OMITTED]",
  "response_body": "[OMITTED]"
}
```

**Do not copy a body and delete only top-level keys.** Nested fields like `payload`, `data`, or `metadata` can contain passwords. Without complete schema/policy knowledge, **omit the entire body**.

Other formats requiring care:

- `application/x-www-form-urlencoded` carrying passwords, OTPs, or auth callbacks.
- `multipart/form-data` carrying filenames with PII, private key files, or customer documents.
- XML/SOAP carrying data inside text, attributes, and namespace-specific fields.
- GraphQL carrying `query`, `variables`, and errors with personal data.
- CSV/Excel carrying cells, comments, metadata, or hidden sheets.
- Protobuf/binary/compressed bodies cannot be declared clean merely because text regexes did not match.
- Responses Base64-encoded inside HARs; **never decode and dump text into broad reports**.

Taking the “first/last 100 characters” of a body can still capture a full password or token. Never use truncation as a substitute for redaction.

## 9. Semgrep: Source Code Snippets and Finding Messages

SAST can replicate hardcoded credentials when reporters paste matched code into tickets.

```java
// Example containing only a fake key, never used in a real project.
class LegacyIntegration {
    private static final String API_KEY = "TEST_ONLY_DEMO_KEY";
}
```

When secret scanning detects a real key, shared reports should record the **credential type, rule ID, commit, and reviewed location** instead of the literal value.

### Places to Audit in Semgrep JSON/Reports

- Rule/check ID, severity, message.
- File path and start/end positions.
- Extra metadata added by rules or integrations.
- Lines/snippets/code excerpts containing credentials.
- Taint/dataflow traces across source and sink.
- Scanner and job wrapper stdout/stderr.
- PR comments auto-posted by integrations from findings.

Never copy `extra`/`metadata` verbatim into derived reports. Rule messages can be interpolated from matches and include source literals.

```json
{
  "finding_id": "SAST-001",
  "tool": "Semgrep",
  "rule_id": "java-hardcoded-credential-review",
  "category": "hardcoded-secret",
  "source_ref": "RESTRICTED_SOURCE_LOCATION_001",
  "evidence": "credential literal detected; value omitted",
  "status": "NEEDS_VERIFICATION",
  "owner": "service-team"
}
```

**Preserving verifiability:** keep rule ID, commit/build digest, and an authorized source reference. When fixed, verify on the new commit and assess key rotation if a real secret ever lived in Git history. Never paste the literal value into unit tests, code review comments, or issues to reproduce it.

## 10. CodeQL/SARIF: Many Places Where Raw Data Hides

SARIF is an **analysis result format**, not a secret filter. Text fields, file locations, and custom properties can hold snippets or internal details.

| SARIF 2.1.0 Location | Risky Data | Handling |
|---|---|---|
| `runs[].results[].message.text` | Messages interpolating literal tokens/inputs | Use reviewed rule-level descriptions |
| `results[].locations[]` | File URIs, regions/context | Keep approved location references |
| `physicalLocation.region.snippet.text` | Source snippets containing keys | Omit snippets |
| `codeFlows[].threadFlows[].locations[]` | Source→sink paths and code excerpts | Summarize flow; keep raw restricted |
| `relatedLocations[]` | Secondary file paths/locations | Audit each location |
| `fixes[] / replacements` | Raw patches that may embed secrets | Exclude raw patches |
| `runs[].artifacts[]` | File URIs, contents, and metadata | Do not copy verbatim |
| `invocations[]` | Command args, execution environment | Strip args/env holding secrets |
| `properties` | Tool-specific extension fields | Never pass through unreviewed |
| `tool.driver.rules[]` | Rule help/messages/metadata | Extract approved rule catalog |

Derived dataflow summary example:

```text
Finding: credential exposure to logs
Source class: Authorization request header
Propagation: AuthLoggingHelper.format(...)
Sink: logger.debug(...) in authentication filter
Observed: raw credential may reach debug log under configured condition
Evidence reference: EV-RESTRICTED-017
Status: NEEDS_VERIFICATION
```

**This is an interpretation**, not a SARIF copy. If creating a stripped report, do not label it **original SARIF**; it may lack detailed code-flow traces or fail code scanning importers. Keep restricted originals when needed and give shared reports their own versioned schema.

## 11. ZAP and HAR: HTTP History Is Not a Safe Report

A HAR typically contains:

```text
log.entries[].request.url
log.entries[].request.headers[]
log.entries[].request.cookies[]
log.entries[].request.queryString[]
log.entries[].request.postData
log.entries[].response.headers[]
log.entries[].response.cookies[]
log.entries[].response.content.text
log.entries[].response.redirectURL
log.entries[].serverIPAddress
log.pages[] and extension fields
```

An exporter may store response bodies in `content.text` with `encoding=base64`. Extensions may include WebSocket frames or browser diagnostics. **Never copy unknown fields automatically.**

Depending on version and add-ons, ZAP also retains HTTP History, session databases, script logs, authentication configs, JSON/XML/HTML reports, and evidence snippets. **Passive scan** only describes how observed traffic is analyzed; it does not mean raw session/report data is sanitized.

A derived report can retain:

```json
{
  "finding_id": "DAST-017",
  "tool": "ZAP",
  "category": "session-cookie-policy",
  "method": "GET",
  "route_template": "/api/profile",
  "response_status": 200,
  "evidence": "required cookie flag absent from observed response",
  "raw_request": "[OMITTED]",
  "raw_response": "[OMITTED]",
  "restricted_evidence_ref": "EV-RESTRICTED-017",
  "status": "NEEDS_VERIFICATION"
}
```

If a BOLA finding requires comparing two responses, use actor-A/actor-B fixtures and **field categories or counts**, never copying customer data. A SQLi finding uses synthetic record counts, never printing full rows. An XSS finding can use a harmless DOM marker, never strings designed to exfiltrate cookies.

## 12. HTML, PDF, and Images Can Retain Data in Hidden Layers

A report that looks clean visually may still leak data underneath. After sanitizing JSON, report renderers might re-inject raw evidence into HTML or PDFs.

### HTML and Embedded JavaScript

```html
<!-- Displayed area is masked, yet underlying page data remains unremoved. -->
<div class="evidence">[REDACTED]</div>
<script type="application/json" id="report-state">
  {"raw_request":"TEST_ONLY_EVIDENCE_CANARY_001"}
</script>
```

Inspect HTML source, inline `script`/JSON, hidden inputs, `data-*` attributes, comments, `href`/`src` links, JS source maps, attachments, and metadata. **Never use CSS to hide raw data**; generate HTML directly from already-sanitized reports.

### PDF

A black rectangle drawn over text may leave the underlying text intact. PDFs can retain content in text layers, annotations, embedded files, metadata, or object streams.

PDF release procedure:

1. Generate directly from sanitized data whenever possible.
2. When redacting an existing document, use a tool that genuinely **removes underlying content**, not just overlays.
3. Verify extractable text, metadata, and attachments.
4. Re-render to inspect layout and all redacted regions.
5. Check filename, document title, and final exported PDF.

### Images, Videos, and Browser Traces

- Light blurring can be reversible or insufficient; prefer solid masking or re-capturing with synthetic data.
- Inspect URL bars, DevTools, notifications, tab titles, and thumbnails.
- A single video frame can still expose a token.
- EXIF/metadata can leak device, location, or timestamp details.
- Browser traces can retain raw network traffic even when screenshots are masked.
- Omit media altogether whenever expected/actual descriptions with test fixtures suffice.

## 13. Practice: Deriving a Sanitized HAR Summary via Allowlist

The Python script below runs **offline** on a staging HAR file without making HTTP requests. It outputs only `entry_index`, `method`, `route_template`, `response_status`, and out-of-scope counts; it never copies raw URLs, queries, headers, cookies, bodies, or unknown extension fields.

### Permitted Route Mapping

| Path in HAR | Output Route Template |
|---|---|
| `/api/profile` | `/api/profile` |
| `/api/login` | `/api/login` |
| `/api/orders/ord-test-101` | `/api/orders/{id}` |
| Out-of-scope host | Omit entry; increment counter only |
| Unmapped path | `UNMAPPED_ROUTE` |

### Python Code (Standard Library Only)

```python
# sanitize_har_summary.py
# Run only inside an approved staging artifact environment.

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

APPROVED_HOST = "api.staging.example.test"

ROUTES = [
    (re.compile(r"/api/profile"), "/api/profile"),
    (re.compile(r"/api/login"), "/api/login"),
    (
        re.compile(r"/api/orders/[A-Za-z0-9_-]{1,64}"),
        "/api/orders/{id}"
    ),
]
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}

def route_template(raw_url):
    if not isinstance(raw_url, str):
        return "INVALID_URL"
    try:
        parsed = urlsplit(raw_url)
        hostname = parsed.hostname
    except ValueError:
        return "INVALID_URL"

    if parsed.scheme not in {"https", "http"}:
        return "OUT_OF_SCOPE"
    if hostname != APPROVED_HOST:
        return "OUT_OF_SCOPE"

    # Drop query, fragment, and authority credentials.
    for pattern, route in ROUTES:
        if pattern.fullmatch(parsed.path):
            return route
    # Never fall back to raw path: may contain PII or secrets.
    return "UNMAPPED_ROUTE"

def method_class(raw):
    if not isinstance(raw, str):
        return "OTHER"
    candidate = raw.upper()
    return candidate if candidate in METHODS else "OTHER"

def status_class(raw):
    if type(raw) is int and 100 <= raw <= 599:
        return raw
    return "UNAVAILABLE"

def derive_report(har):
    if not isinstance(har, dict):
        raise ValueError("Invalid HAR root")
    log = har.get("log")
    if not isinstance(log, dict):
        raise ValueError("Invalid HAR log")
    entries = log.get("entries")
    if not isinstance(entries, list):
        raise ValueError("Invalid HAR entries")

    result_entries = []
    out_of_scope = 0

    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError("Invalid HAR entry")
        req = entry.get("request")
        res = entry.get("response")
        if not isinstance(req, dict) or not isinstance(res, dict):
            raise ValueError("Invalid HTTP exchange")

        route = route_template(req.get("url"))
        if route == "OUT_OF_SCOPE":
            out_of_scope += 1
            continue

        result_entries.append({
            "entry_index": index,
            "method": method_class(req.get("method")),
            "route_template": route,
            "response_status": status_class(res.get("status"))
        })

    return {
        "schema_version": "sanitized-har-summary-v1",
        "source_type": "HAR",
        "environment": "staging",
        "input_entry_count": len(entries),
        "out_of_scope_entry_count": out_of_scope,
        "entries": result_entries
    }

def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: sanitize_har_summary.py INPUT OUTPUT")

    source = Path(sys.argv[1])
    target = Path(sys.argv[2])
    # Do not print raw HAR on parse failure.
    data = json.loads(source.read_text(encoding="utf-8"))
    derived = derive_report(data)

    # Create new file without overwriting. Windows requires separate ACLs;
    # 0o600 applies when creating files on POSIX.
    fd = os.open(
        target,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600
    )
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(derived, stream, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
```

Illustrative invocation in an authorized test project:

```bash
python sanitize_har_summary.py \
  staging-test.har \
  staging-sanitized-summary.json
```

Expected output for a known request:

```json
{
  "schema_version": "sanitized-har-summary-v1",
  "source_type": "HAR",
  "environment": "staging",
  "input_entry_count": 1,
  "out_of_scope_entry_count": 0,
  "entries": [
    {
      "entry_index": 0,
      "method": "GET",
      "route_template": "/api/orders/{id}",
      "response_status": 200
    }
  ]
}
```

### What This Code Does and Does Not Do

**Does:** retains only allowlisted fields; omits `request.url`, `headers`, `cookies`, `postData`, `response.content.text`, `log.pages`, and unknown extensions; replaces unknown routes with a fixed label.

**Does not:** this is neither a general-purpose HAR sanitizer nor a HAR file re-importable into browsers/ZAP. Production pipelines still need exporter schema/version validation, OpenAPI/router-driven route mappings, input/output path checks, ACLs/retention, and final canary/secret scanning. Any parse error must **block publication**, never fall back to uploading raw HARs. `UNMAPPED_ROUTE` is a **coverage gap** needing human review, not a pass.

`entry_index` can leak API traversal order. For lower-privilege recipients, consider keeping only **aggregate counts** per route.

## 14. Testing with Harmless Sentinels

A sanitizer should be tested using a **non-authenticating canary**, such as `TEST_ONLY_EVIDENCE_CANARY_001`, never a real token.

### Test HAR Fixture

```json
{
  "log": {
    "entries": [
      {
        "request": {
          "method": "GET",
          "url": "https://api.staging.example.test/api/orders/ord-test-101?access_token=TEST_ONLY_EVIDENCE_CANARY_001",
          "headers": [
            {
              "name": "Authorization",
              "value": "Bearer TEST_ONLY_EVIDENCE_CANARY_001"
            }
          ],
          "cookies": [
            {
              "name": "session",
              "value": "TEST_ONLY_EVIDENCE_CANARY_001"
            }
          ]
        },
        "response": {
          "status": 200,
          "content": {"text": "TEST_ONLY_EVIDENCE_CANARY_001"}
        }
      }
    ]
  }
}
```

### Basic Unit Tests

```python
import json
import unittest

# In a real project, import derive_report from the sanitizer module.
class SanitizerTests(unittest.TestCase):
    def test_canary_does_not_appear_in_output(self):
        marker = "TEST_ONLY_EVIDENCE_CANARY_001"
        har = {
            "log": {"entries": [{
                "request": {
                    "method": "GET",
                    "url": (
                        "https://api.staging.example.test"
                        "/api/orders/ord-test-101?key=" + marker
                    ),
                    "headers": [{"name": "Authorization", "value": marker}],
                    "cookies": [{"name": "session", "value": marker}]
                },
                "response": {
                    "status": 200,
                    "content": {"text": marker}
                }
            }]}
        }
        result = derive_report(har)
        self.assertNotIn(marker, json.dumps(result))
        self.assertEqual(
            result["entries"][0]["route_template"],
            "/api/orders/{id}"
        )

    def test_unknown_route_is_not_echoed(self):
        marker = "TEST_ONLY_EVIDENCE_CANARY_001"
        har = {
            "log": {"entries": [{
                "request": {
                    "method": "GET",
                    "url": (
                        "https://api.staging.example.test"
                        "/unmapped/" + marker
                    )
                },
                "response": {"status": 404}
            }]}
        }
        output = derive_report(har)
        self.assertNotIn(marker, json.dumps(output))
        self.assertEqual(
            output["entries"][0]["route_template"],
            "UNMAPPED_ROUTE"
        )

    def test_invalid_schema_fails_closed(self):
        with self.assertRaises(ValueError):
            derive_report({"log": {"entries": "invalid"}})

if __name__ == "__main__":
    unittest.main()
```

**Note:** This test code assumes `derive_report` is properly imported/defined; organize test files to fit your project. If an assertion fails, test runners may print the canary to error logs, so sentinels must be completely harmless.

Clean canary tests do not guarantee all secrets are stripped: different formats, encodings, binaries, images, new fields, or downstream report renderers can still leak information. Combine **schema validation, secret scanning, per-format reviews, and publication gates**.

## 15. Preserving Finding Trustworthiness After Sanitization

A report must keep enough fields to explain **what was proven**, rather than leaving only a defect label and severity.

### SQLi Example with Synthetic Fixtures

```yaml
finding_id: SAST-DAST-SQLI-017
category: SQL_INJECTION
cwe: CWE-89
environment: staging
artifact_ref: approved-build
method: GET
route_template: /api/reports
source_class: HTTP_QUERY
sink_class: RAW_SQL_EXECUTION
expected: "one synthetic record"
observed: "three synthetic records before fix"
state: CONFIRMED
restricted_evidence_ref: EV-RESTRICTED-017
owner: reports-team
```

This is an **illustrative report**, not a real test outcome. It can preserve comparisons of synthetic record counts without printing query payloads or raw rows.

### BOLA Example by Actor/Object

```text
In staging, buyer-B (same role, non-owner) sent
GET /api/orders/{id} using a fixture ID owned by buyer-A.
Expected: DENY. Observed: HTTP 200 with fields classified private.
Original evidence: EV-RESTRICTED-018.
```

Neither B's raw token nor A's full order is needed. When detailed reproduction is required, authorized personnel use the evidence reference and test fixtures.

### Mistakes That Distort Conclusions

- Stripping role/tenant/feature flag so risk appears different from reality.
- Recording “confirmed SQLi” solely from a `500` response without a verification oracle.
- Recording “confirmed XSS” with only HTML injection evidence in a text-only field.
- Turning `SCAN_FAILED` into zero vulnerabilities.
- Stripping essential codeflow details so source/sink can no longer be traced.
- Cropping/editing screenshots in a way that misleads readers into believing an unproven behavior occurred.
- Reusing an older commit's report to certify a new fix.

If redaction strips away proof, keep `NEEDS_VERIFICATION` or re-test using synthetic data—never inflate the status.

## 16. Versioning, Provenance, and Chain of Custody

Every derived report should record **policy version, sanitizer version, source artifact reference, environment, and validation status**.

```yaml
report_id: SEC-REPORT-017
source_type: ZAP_HAR
sanitized_schema: sanitized-har-summary-v1
sanitizer_version: v1.0.0
policy_id: SEC-EVIDENCE-PUBLICATION-v2
environment: staging
artifact_ref: approved-build-digest
restricted_evidence_ref: EV-RESTRICTED-017
validation:
  schema: PASS
  canary: PASS
  secret_check: PASS
  manual_review: PENDING
publication: BLOCKED_UNTIL_APPROVED
owner: security-engineering
```

This record is **not yet approved**; never manually flip `PENDING` to `PASS`. Maintain audit logs of who approved publication and enforce retention policies.

Digests help verify the original file **was not altered**, yet a digest **is not redaction**. For predictable contents, publishing a hash could aid matching; weigh carefully who is allowed to see the original's digest. Never use digests as an excuse to retain raw evidence indefinitely.

When marking a finding `FIXED`, re-verify on the **exact new artifact**, never relying on old reports to infer new code/config is safe.

## 17. Access Control by Report Recipient

| Recipient | Should Receive | Avoid Sending by Default |
|---|---|---|
| Responsible developer | Rule ID, source reference, expected/actual, fix guidance | Tokens, full HARs, other users' data |
| Security triage | Technical summary, fixture/role, restricted reference | Real PII whenever synthetic data suffices |
| DevOps/infra | Proxy/app versions, route/header/cache behavior | Secrets, private keys, env dumps |
| Management | Risk, impact, owner, deadline, progress | Raw HTTP evidence and unnecessary source code |
| Auditor | Process, control outcomes, approved evidence | Out-of-scope credentials/PII |
| Partner/customer | Results within contractual scope | Internal hosts, cross-tenant data, sensitive source |
| Issue/PR/chat bot | Finding ID, severity, RBAC-protected link | Automated snippets/tokens/request dumps |

**ACLs do not replace data minimization.** Anyone with read permission can download, copy, and reshare. If raw data is unnecessary for a decision, do not deliver raw data to that channel.

## 18. CI/CD: Separating Scanning from Publishing

```mermaid
flowchart LR
    A["SAST / DAST with test identities"] --> B["Restricted output if needed"]
    B --> C["Parser + field allowlist"]
    C --> D["Sanitized report + manifest"]
    D --> E["Schema / canary / secret checks"]
    E --> F{"Publication gate passed?"}
    F -->|No| G["Quarantine + review"]
    F -->|Yes| H["Owner approval + RBAC"]
    H --> I["Tickets / dashboards / reports"]
```

**Before running scanners:** use staging and test identities, minimize HTTP wire debugging, avoid printing `printenv`/`set -x`, withhold secrets from untrusted PR code, and define allowed artifacts.

**After scanning:** parse strictly by schema and version, extract via allowlists instead of copying `extra/properties`; strip URLs/raw headers/bodies, emit route templates and evidence references; never log raw output if the sanitizer errors.

**Before publishing:** run schema, canary, secret pattern checks, HTML source checks, PDF text-layer checks, and media/attachment reviews; verify expected/actual and recipient permissions. Manual approval may be mandatory for external partners or sensitive findings.

### Quality Gate

| Condition | Action |
|---|---|
| Report passed validation and approved | `PUBLISH_APPROVED` |
| Bearer/cookie/credential found in derived file | `BLOCK`, fix root cause |
| Raw HAR uploaded publicly | `BLOCK + INCIDENT_REVIEW` |
| SARIF contains hardcoded key in snippet | `BLOCK`, use reference and evaluate rotation |
| PDF retains extractable text post-masking | `BLOCK`, redo redaction properly |
| Sanitizer error or unknown schema | `REPORT_UNVERIFIED`, never fall back to raw |
| Canaries clean yet images/traces unreviewed | `MANUAL_REVIEW_REQUIRED` |
| ZAP missed endpoints due to auth failure | `SCAN_INCOMPLETE`, never count as 0 findings |
| Output lacks enough evidence to verify | `NEEDS_VERIFICATION` and review |
| Raw evidence unnecessary to keep | `DO_NOT_RETAIN_RAW` per policy |

Track sanitized report rates, gate block counts, unsupported tool formats, overdue raw artifacts, and finding reproducibility. Never treat “regex masking ran without error” as your sole metric.

## 19. If a Report Already Exposed a Real Secret

A raw HAR containing a live session cookie or a SARIF file holding an API key posted to a public ticket must be treated as an **incident**, not merely a display glitch.

1. **Stop spread:** halt publish jobs and lock down artifact/ticket/link permissions per authority.
2. **Determine type and scope:** environment, privileges, credential lifetime, who had access; never paste the literal value into incident notes.
3. **Revoke/rotate:** revoke sessions/access/refresh tokens, rotate keys/passwords; signing keys need proper rollover plans.
4. **Check copies:** CI logs, issue edit history, chat/email, artifact stores, SIEM, exports, backups, and local downloads per policy.
5. **Investigate unauthorized use:** inspect audit logs and preserve forensic evidence as needed.
6. **Fix root cause:** reporter, logging, sanitizer, pipeline, RBAC, and retention.
7. **Regression test:** add synthetic canary tests to the failed export path.
8. **Close with proof:** owner confirms credentials, copies, and leak paths are resolved.

Deleting a newer report version **does not revoke** copies already downloaded. Token expiration reduces part of the window, yet the pipeline may repeat the leak with fresh tokens.

## 20. Capstone Practice: Exporting SAST/DAST Results Safely

**Scenario:** A staging pipeline scans a Spring service. Semgrep alerts on logging `Authorization`, CodeQL finds header → logger dataflow, ZAP flags a missing cookie flag per policy, and API tests check buyer B reading order A. All data and accounts are **test-only**.

### Task 1 — Build an Inventory

| Artifact | Risky Fields |
|---|---|
| Semgrep | Snippets, messages, source paths, extra |
| CodeQL/SARIF | Messages, locations, snippets, codeFlows, fixes, invocations |
| ZAP/HTML | Evidence, URLs, HTTP messages, embedded state |
| HAR | URLs, queries, headers, cookies, postData, response content |
| CI logs | Environment, CLI args, assertion output |
| Media | URL bar, DevTools, PII, metadata |
| Issue payload | Descriptions, attachments, signed links |

### Task 2 — Label Data Classes

Classify items into `PUBLIC_SUMMARY`, `INTERNAL_METADATA`, `RESTRICTED_EVIDENCE`, and `DO_NOT_COLLECT`. Explain why `ruleId` may be retained while bearer tokens must be omitted, and when source snippets belong in a restricted store.

### Task 3 — Draft Report Schema

```json
{
  "finding_id": "SEC-017",
  "tool": "SAST_OR_DAST",
  "category": "security-control",
  "cwe": "CWE-XXX",
  "route_template": "/api/orders/{id}",
  "environment": "staging",
  "artifact_ref": "approved-build",
  "expected": "DENY for cross-owner actor",
  "observed": "NEEDS_VERIFICATION",
  "state": "NEEDS_VERIFICATION",
  "restricted_evidence_ref": "EV-RESTRICTED-017",
  "owner": "service-team"
}
```

This is an unverified template; never pre-fill confirmed solely from a SAST alert.

### Task 4 — Test the HAR Sanitizer

Inject `TEST_ONLY_EVIDENCE_CANARY_001` into query, headers, cookies, and response body in a synthetic HAR. Run `derive_report`, confirm the canary never appears in output, leaving only route template/method/status. Test unmapped paths and invalid schemas to confirm fail-closed behavior.

### Task 5 — Verify Publication

Generate HTML from the summary; inspect source/embedded JSON/links. If exporting PDF, inspect text layers and metadata; if screenshots are needed, use synthetic fixtures. Configure gates blocking raw HARs and unvalidated files.

### Task 6 — Result Sheet

| Field | Content |
|---|---|
| Finding ID, tool/rule | Traceability of detection |
| Artifact, environment | Exact build and test location |
| Data classification | Stripped data classes |
| Policy/sanitizer version | Transformation specification |
| Expected/observed | Test conditions and outcomes |
| Restricted reference | ID granting no implicit permissions |
| Validation | Schema, canary, secret checks |
| Publication | Approved / Blocked / Pending |
| Owner/retention | Accountable party and retention window |

### Self-Check Questions

1. **If the UI displays `[REDACTED]`, is the HTML guaranteed secret-free?** No; raw state may remain inside scripts or attributes.
2. **Is stripping query strings enough for URLs?** No; paths, authority credentials, and signed URLs remain risky.
3. **Does SARIF automatically filter credentials?** No; snippets, `codeFlows`, and messages can hold raw data.
4. **Does dashboard RBAC replace data minimization?** No; files can still be copied or re-shared.
5. **What if a route map lacks an entry?** Emit `UNMAPPED_ROUTE` and a restricted reference, never raw paths.
6. **Does unsalted hashing make tokens safe public data?** No; brute-force and cross-report correlation risks remain.
7. **Is regex masking `Bearer` sufficient for HARs?** No; secrets can hide in cookies, bodies, Base64, and extensions.
8. **Does omitting raw HTTP messages destroy proof?** Not necessarily; keep expected/observed, context, and restricted references.
9. **Is a PDF with black rectangles redacted?** Not reliably; text layers may persist underneath.
10. **Does a clean canary prove all tokens are removed?** No; evaluate other schemas and formats too.
11. **If the sanitizer errors, can we upload raw results?** No; fail closed.
12. **If raw evidence holds real tokens in a restricted store, is risk zero?** No; permissions, retention, and leak-response remain necessary.
13. **Once a leaky report is fixed, is the incident over?** Not until leaked credentials and all copies are addressed.
14. **Can a finding fixed in an older commit be marked fixed for a new build?** Only after verifying the deployed build.

## 21. Pre-Publication Checklist

- [ ] Identified intended recipients and proof purpose.
- [ ] Inventoried all outputs: Semgrep, CodeQL, ZAP/HAR, CI logs, and media.
- [ ] Prioritized **omitting** credentials/PII whenever unnecessary.
- [ ] Stored raw evidence in an access-restricted vault only with approved justification.
- [ ] Converted URLs to route templates; zero raw tokens in queries, paths, or authority.
- [ ] Omitted `Authorization`, `Cookie`, `Set-Cookie`, and custom auth headers.
- [ ] Stripped HTTP bodies and binary/encoded payloads per schema.
- [ ] Audited SARIF snippets, flows, fixes, messages, and extension properties.
- [ ] Checked HTML/inline JS, PDF text layers, screenshots, videos, and metadata.
- [ ] Verified UI masking is never confused with data removal.
- [ ] Enforced **fail-closed** handling for unknown schemas/routes and sanitizer errors.
- [ ] Implemented schema validation, canary tests, and secret checks.
- [ ] Preserved expected/observed, artifact, environment, owner, and honest status.
- [ ] Ensured references grant zero access to raw evidence without explicit authorization.
- [ ] Enforced RBAC/auditing/encryption/retention on raw zones if retained.
- [ ] CI distinguishes `SCAN_FAILED`, `REPORT_UNVERIFIED`, `MANUAL_REVIEW_REQUIRED`, and `PUBLISH_APPROVED`.
- [ ] Maintained a runbook for revoking credentials and auditing copies upon leaks.

**Conclusion:** Strong security evidence is not evidence **containing as much raw data as possible**, but **the exact data required for the conclusion, delivered to authorized viewers**. Credentials and PII can appear in URLs, HTTP headers/bodies, Semgrep snippets, CodeQL SARIF, ZAP/HAR, CI logs, and HTML/PDF/screenshots. A trustworthy workflow **minimizes collection, exports via allowlists, restricts raw evidence when genuinely required, validates artifacts before publication, and executes incident response upon leaks**. This lets DevSecOps teams verify findings with Semgrep, CodeQL, and ZAP without turning the reporting pipeline itself into a new leak channel.
