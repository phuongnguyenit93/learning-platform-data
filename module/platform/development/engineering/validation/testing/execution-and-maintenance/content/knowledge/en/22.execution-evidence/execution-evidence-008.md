# Redacting Sensitive Data in Images, Logs, and Artifacts

Test evidence needs enough detail to reproduce and investigate defects, but it must never expose passwords, tokens, cookies, secret keys, personal data, or unnecessary internal information. Screenshots, logs, HAR files, traces, reports, database dumps, and compressed archives can all contain sensitive data beyond what the creator intended to share.

Redacting sensitive data (redaction) is part of the evidence collection and management workflow. It starts with logging and test data design, continues during evidence artifact generation, and is verified prior to upload or handoff. A black rectangle placed on an image without flattening, a PDF covered only by an overlay layer, or a log hiding a token in the UI while retaining the raw value in the underlying file can still leak data.

This lesson explains how to classify data, select appropriate redaction methods, handle screenshots/recordings, logs, HAR/network traces, PDFs, and archives, while preserving traceability. A key principle is to share only sanitized copies; originals must be kept in restricted-access storage when still needed for investigation or audit requirements.

## 1. Objectives of Data Redaction

Evidence has two simultaneous requirements:

- **Sufficient technical value:** readers can understand the action, timestamp, state, error, related request, and reproduction conditions.
- **Safe to share:** free of secrets, personal information, or out-of-scope data.

Redacting too little risks data exposure. Redacting too much can strip away evidence needed for analysis. Therefore, before redacting, define the purpose of the evidence and which fields actually need to be retained.

For example, when reporting an API HTTP 403 error, investigators usually need method, route, status, error code, request ID, normalized role, and timestamp. They generally do not need bearer tokens, session cookies, real emails, or full request bodies containing customer data.

## 2. Identifying Categories of Sensitive Data

Categories commonly appearing in test evidence:

| Category | Examples | Common Handling |
|---|---|---|
| Authentication secrets | Passwords, bearer tokens, refresh tokens, session cookies | Strip completely or replace with placeholders |
| Cryptographic secrets | Private keys, signing keys, client certificate secrets | Exclude from shared evidence |
| Service credentials | API keys, database passwords, connection strings | Redact; replace with secret reference names |
| Personal data | Full names, emails, phone numbers, addresses, identifiers | Mask, pseudonymize, or remove per purpose |
| Financial/transaction data | Account numbers, cards, transactions, invoices | Mask or use synthetic data |
| Health/regulated data | Medical records, test results, or protected data | Remove or use synthetic data |
| Internal infrastructure | Hostnames, internal IPs, topology, account names | Retain only as needed or replace with aliases |
| Business confidential | Pricing, contracts, customer records, strategy | Mask or share minimum required fields |
| User-generated content | Chat messages, uploaded files, comments | Inspect and redact per policy |
| Browser/device metadata | Tab titles, URLs, notifications, clipboard | Keep only parts needed for reproduction |

Not every ID is harmless. User IDs, tenant IDs, order IDs, or URL paths can link back to a specific person or transaction. Classify data by identifiability and linkability, not solely by field name.

## 3. Distinguishing Redaction, Masking, Pseudonymization, and Anonymization

These techniques have different goals:

| Technique | Method | Can It Be Recovered or Re-linked? |
|---|---|---|
| Redaction | Remove value from the shared copy | Not from the redacted copy if done properly |
| Masking | Hide partially, e.g., keep only last 4 characters | Can leak partially or be inferred in some cases |
| Pseudonymization | Replace identifier with a stable alias | Can be re-linked if mapping/keys remain |
| Anonymization | Transform so reasonable identification is no longer possible | Hard or impossible to re-link if done properly; requires re-identification risk assessment |

For example, email `minh@example.test` can be replaced with `[EMAIL_01]`. If the same person appears across multiple logs, a stable alias helps connect events without exposing the email. This is pseudonymization, not absolute anonymization.

Do not call data “anonymous” just because names were removed. Timestamps, locations, transaction IDs, or combined fields can re-identify subjects.

## 4. Choosing Which Data to Keep Based on Evidence Purpose

Before redacting, write down the questions the evidence must answer:

- Which action did the user perform?
- On which screen or component did the error appear?
- Which request failed?
- What status and error code did the API return?
- In what order did events occur?
- Can client logs be linked to server traces?
- Which environment/build/browser was involved?

Keep fields serving those questions and strip the rest. Example:

| Field | Original Value | Shared Copy |
|---|---|---|
| Method | POST | POST |
| URL | `/api/users/93821?email=...` | `/api/users/[USER_ID]?email=[REDACTED]` |
| Status | 403 | 403 |
| Request ID | `req-7a21` | Keep if free of sensitive info |
| Authorization | Real bearer token | `[REDACTED]` |
| Email | Real email | `[EMAIL_01]` or `[REDACTED]` |
| Timestamp | Exact timestamp | Keep or shift consistently per policy |
| Error code | `ROLE_NOT_ALLOWED` | Keep |

Do not delete an entire request/response if only a few fields need redacting. Likewise, do not keep raw bodies merely for debugging convenience.

## 5. End-to-End Redaction Workflow

A workflow applicable to all evidence types:

1. **Identify purpose and audience:** is the evidence for an internal defect, a vendor, or a broader report?
2. **Classify sources:** screenshots, videos, text logs, HARs, PDFs, archives, dumps, or traces.
3. **Select fields to keep:** determine minimal info needed to reproduce and trace.
4. **Create a working copy:** copy from source into a controlled processing area.
5. **Redact in native format:** handle content, metadata, layers, attachments, and nested files.
6. **Export a shareable copy:** generate a new flattened/serialized file that retains no redacted data.
7. **Independent verification:** scan for secrets, OCR, extract text, inspect archives, and check metadata.
8. **Write manifest:** source, derivative, tool, rule version, operator, and timestamp.
9. **Approve and release:** upload only copies that pass checks.
10. **Manage retention:** store, restrict access to, or delete originals per policy.

Never modify the original evidence directly when investigative integrity must be preserved. The shared copy is a derivative linked to the original via manifest and hashes.

## 6. Redacting Data in Screenshots

Browser or application screenshots can contain data outside the primary area:

- Usernames, emails, avatars, or account identifiers.
- URLs with tokens, emails, tenant IDs, or query parameters.
- Tab titles, bookmarks, notifications, or other open app content.
- DevTools showing headers, cookies, or request payloads.
- Clipboard contents, autocomplete, or password managers.
- Customer data in tables, popups, or tooltips.
- QR codes, barcodes, or traceable reference codes.

Before capturing, use test accounts and synthetic data whenever possible. Close unrelated tabs, turn off notifications, remove personal info from the viewport, and scope the region to prove. If DevTools must be captured, inspect Headers, Payload, Preview, and Response tabs.

## 7. Redacting Images So Masks Cannot Be Removed

Do not simply place a black rectangle in an editor and save an editable file. If the mask is a separate layer, recipients can move or delete the layer to reveal the original content.

A safer workflow:

- Create a copy of the original image in a restricted area.
- Use opaque, non-transparent blocks completely covering data to remove.
- Flatten/rasterize or export as a new image with merged contents.
- Strip layers, hidden objects, and unnecessary metadata.
- Re-open the newly exported file in an independent viewer.
- Zoom in on masked areas to verify no readable pixels/edges remain.
- Run OCR or text search if the image contains text.
- Check embedded thumbnails/previews if supported by the format.

Blurring or pixelation is not always safe. Short text, account numbers, or faces can still be inferred. When complete concealment is required, use solid opaque fills and export a flattened copy.

## 8. Checking Metadata and Hidden Content in Images

Images can contain metadata beyond visible pixels:

- EXIF: timestamps, camera, GPS, or device info.
- IPTC/XMP: author, description, keywords, and edit history.
- Original image thumbnails.
- Color profiles or application tags.
- Filenames containing usernames, customer IDs, or case references.
- Format-dependent layers or objects.

When exporting shared images, keep only necessary metadata. Strip GPS, author names, or internal comments unless required for investigation. Name files using Run ID and Evidence ID rather than usernames or customer data.

Inspect metadata using format-appropriate tools. Do not assume “saved as PNG/JPEG” automatically strips all sensitive information; open and verify the exported file.

## 9. Redacting Data in Videos and Recordings

Screen recordings can expose data in a brief frame, notification, another tab, or when a user opens DevTools.

Inspect:

- The entire timeline, not only the first/last frames.
- Unexpectedly appearing notifications.
- Tooltips, dropdowns, autocomplete, and clipboards.
- Briefly visible URLs or tokens.
- Audio reading out names, emails, or credentials.
- Previews/thumbnails and metadata.
- Subtitle tracks or transcripts if present.

If redaction is required, apply masking across the entire duration the data is visible and render a new video. Check risk regions frame-by-frame and play back the exported file. Never merely add a toggleable overlay in a video project file.

For timing-sensitive bugs, preserve frame rate, relative timestamps, and interaction order. Displayed data can be replaced with aliases while ensuring the video still demonstrates the exact failure state.

## 10. Designing Safe Logging at the Source

The most effective redaction begins before logs are written. Prefer structured logging with an allowlist of permitted fields instead of logging entire objects and trying to scrub secrets afterward.

Example of appropriate logging:

~~~json
{
  "timestamp": "2026-12-11T04:10:00Z",
  "level": "WARN",
  "event": "profile_update_rejected",
  "request_id": "req-7a21",
  "route": "/api/profiles/{profileId}",
  "method": "PATCH",
  "status": 403,
  "user_ref": "USER_01",
  "error_code": "ROLE_NOT_ALLOWED"
}
~~~

This example retains investigative details without logging emails, tokens, or full profiles. Route templates avoid logging personal IDs inside URLs.

Do not serialize entire requests, responses, entities, or authentication contexts into logs just for convenience. Log only reviewed fields.

## 11. Fields That Should Not Be Logged

Fields typically needing removal or masking right at the application layer:

- `Authorization`, `Proxy-Authorization`.
- `Cookie`, `Set-Cookie`.
- Passwords, PINs, OTPs, reset tokens.
- Access tokens, refresh tokens, API keys.
- Private keys, signing secrets, client secrets.
- Database URLs containing usernames/passwords.
- Cloud credentials or service account JSON.
- Request bodies containing personal/sensitive data.
- Session IDs or CSRF tokens if usable for session hijacking.
- Uploaded file contents.
- Internal headers carrying authentication info.

Field names vary across frameworks and providers. Do not rely solely on a fixed list of names; identify all places where secrets can appear in the real system.

## 12. Redaction in Structured Logs

For JSON logs, parse the structure and process by field path. This is more accurate than running a broad regex over the entire string.

Example policy:

~~~yaml
redaction:
  fields:
    - path: request.headers.authorization
      action: remove
    - path: request.headers.cookie
      action: remove
    - path: user.email
      action: pseudonymize
    - path: payment.card_number
      action: mask_last_four
    - path: request.body.password
      action: remove
  preserve:
    - request_id
    - trace_id
    - error_code
    - http_status
~~~

This is an illustrative policy, not a specific product schema. Handle nested objects, arrays, field aliases, varying casing, and data serialized inside strings. If logs are free text, change log generation to emit structured fields instead of relying entirely on regexes.

## 13. Masking Identifiers While Preserving Log Correlation

Sometimes you need to know multiple events belong to the same user or transaction without knowing their real identity.

You can use stable aliases scoped to the test:

- `customer@example.test` → `CUSTOMER_01`.
- `order-93821` → `ORDER_01`.
- `tenant-17` → `TENANT_TEST_A`.

If stable aliases are needed across multiple files, use a protected mapping or keyed HMAC with keys stored in a secret manager. Do not use plain hashes for emails, phone numbers, or low-cardinality IDs because others can guess inputs and match hashes.

Linkable aliases remain pseudonymized data. Restrict who can access the mapping and keep mappings only as long as necessary. If cross-run correlation is unneeded, scope aliases per Run ID.

## 14. Preserving Timestamps, Request IDs, and Trace IDs

Redaction must not break event correlation.

Fields typically helpful to preserve if policy allows:

- Request ID.
- Correlation ID/Trace ID.
- Span ID.
- Run ID and test case ID.
- Build/commit ID.
- Timestamp and timezone.
- HTTP method, route template, and status.
- Error code.
- Attempt number and sequence number.

If timestamps could identify users or sensitive schedules, shift times by a consistent offset across the same evidence set. Explicitly document the shift and preserve relative intervals/ordering for investigation. Never shift individual timestamps independently, as that can distort event ordering.

Do not arbitrarily replace request IDs or trace IDs per file; if aliasing is needed, use consistent mappings to preserve links across client logs, gateway logs, and server traces.

## 15. Redacting URLs, Query Strings, and Request Bodies

Sensitive data can reside in URLs, not just bodies:

- Query strings containing emails, tokens, search terms, or private filters.
- Path parameters containing customer IDs, order IDs, or account numbers.
- URL fragments containing state or application data.
- Redirect URLs containing authorization codes.
- Request bodies containing passwords, addresses, or payment details.

In shared evidence, replace actual URLs with route templates and keep query parameter names while redacting values:

~~~text
GET /api/customers/12345?email=linh@example.test&status=active

GET /api/customers/[CUSTOMER_ID]?email=[REDACTED]&status=active
~~~

Retain query values only if needed for reproduction and permitted for sharing. For JSON bodies, redact by schema and field path. For `multipart/form-data`, inspect filenames, metadata, and uploaded file contents.

## 16. Stack Traces, SQL, and Command Logs

Exceptions and command output can contain unexpected data:

- SQL statements with literals containing emails or tokens.
- JDBC/HTTP connection strings.
- File paths containing usernames.
- Command lines with secret arguments.
- Exception messages containing request bodies.
- Debug object dumps containing credentials.
- Environment variables printed when commands fail.

Prefer not passing secrets as command-line arguments if a secret store or secure environment injection can be used. Do not print the entire environment when debugging. Filter exception contexts and SQL parameter logging.

When SQL evidence is needed, keep statement templates, table/column names, and error codes; replace sensitive literals with placeholders. Do not ship raw bind values unless necessary for reproduction.

## 17. Redacting HARs and Browser Network Traces

HAR files or browser traces can contain:

- Request/response headers.
- Cookies and authorization.
- URLs, query parameters, and redirects.
- POST bodies and response bodies.
- Timings and IPs/hosts.
- Browser state, DOM snapshots, screenshots, or videos.
- Local storage/session storage or page data.

Before sharing, inspect each request and response. Keep method, route template, status, timing, and request ID when safe; strip credentials, cookies, and personal data. If a trace archive contains multiple files, unpack it in a controlled workspace and inspect every component before repackaging.

Do not rely on hiding the cookie column in DevTools to assume a HAR is clean. Exported HAR files may still contain full headers and bodies. Use a schema-aware HAR redaction tool, then inspect the resulting JSON file.

## 18. Redacting PDFs and Documents

PDFs can retain original content beneath overlays, in text layers, annotations, or attachments.

When redacting PDFs:

- Use the tool's true redaction feature, not merely drawing rectangles.
- Apply/commit redactions to strip underlying content.
- Flatten or rasterize per policy when needed.
- Remove annotations, form fields, hidden layers, and unneeded attachments.
- Inspect document info and XMP metadata.
- Test text extraction, search, and copy/paste.
- Re-open the file in an independent viewer.
- Inspect all pages, thumbnails, and embedded images.

Rasterizing an entire PDF can remove text search, accessibility, or resolution. Choose an approach suited to the evidence purpose and keep originals in a restricted area. Shared copies must be verified to ensure no text layer still holds redacted data.

## 19. Redacting Archives and Nested Artifacts

A ZIP/TAR archive can contain many files the creator no longer remembers:

- Screenshots and videos.
- HARs and traces.
- JUnit XML or test reports.
- Application logs and debug logs.
- `.env`, config files, or credential files.
- Crash dumps/core dumps.
- Database dumps.
- Source maps or build metadata.
- Browser profiles.
- Temporary files and backups.
- Hidden files or files with altered extensions.

Do not scan only top-level filenames. List archive contents, unpack safely, and inspect nested archives and files that might contain secrets. After redaction, build a new archive and re-scan the entire contents.

Enforce limits on file counts, extracted size, and archive nesting depth to avoid malformed archive issues. Never run executables or scripts from untrusted artifacts during inspection.

## 20. Database Dumps and Test Data Artifacts

Database dumps can contain personal data, credentials, business records, and internal state. Before sharing:

- Prefer synthetic datasets.
- If real-like data is needed, apply masking per approved schemas and policies.
- Preserve foreign key relationships and tested invariants.
- Remove non-test users/accounts.
- Strip secrets, tokens, sessions, and credentials.
- Check sequences, audit tables, comments, and metadata.
- Clearly note whether it is a sample or full dataset.
- Verify masked data still satisfies test goals.

Masking must be consistent across tables. If the same customer ID appears in order, payment, and event tables, replace it with a consistent alias to preserve relationships. However, do not include a reversible mapping inside shared artifacts unless needed.

## 21. Test Reports and JUnit XML Can Also Contain Sensitive Data

Reports are not automatically safe just because a test framework generated them.

JUnit XML or HTML reports can contain:

- Test names containing emails, usernames, or customer IDs.
- Assertion messages printing actual/expected values.
- Stack traces and exception messages.
- Parameterized test inputs.
- Screenshot attachments.
- Environment properties.
- URLs or API responses in failure details.

Design assertion messages so they do not print entire sensitive objects. Use test identifiers rather than real data in test names. Inspect reports after generation and before publishing. If an HTML report references attached files, inspect those files alongside the report.

## 22. Crash Dumps, Core Dumps, and Memory Snapshots

Crash dumps can contain the process's memory at failure time. Data may include:

- Decrypted tokens or cookies.
- Request bodies and responses.
- Temporary passwords in memory.
- Loaded private keys or secrets.
- Personal data in object caches.
- Connection strings.
- File paths and environment values.

Do not treat dumps as ordinary logs. Restrict access, encrypt at rest, limit retention, and share only after risk assessment. If memory-level forensic evidence is unnecessary, do not generate or upload full dumps; use stack traces, sanitized diagnostics, or dumps processed through approved workflows.

## 23. Keeping Originals and Creating Sanitized Derivatives

In some investigations, the original may be needed to verify integrity. Never overwrite the original with the redacted copy.

Storage model:

~~~text
Restricted evidence store
  |
  +-- Original evidence (read-only, limited access)
  |      |
  |      +-- Original SHA-256
  |
  +-- Sanitization workspace
         |
         +-- Redaction rules/version
         |
         +-- Sanitized derivative
                |
                +-- Derivative SHA-256
                +-- Review result
                +-- Shareable evidence package
~~~

Originals are accessible only to authorized personnel under retention policies. Derivatives are used for broader sharing. Manifests must link the two copies via Evidence ID and hashes without containing sensitive values.

If policy requires deleting originals after a retention period, execute via the approved retention workflow and record the outcome; never retain them indefinitely out of investigative convenience.

## 24. Chain of Custody and Evidence Manifests

To keep evidence traceable, record non-sensitive metadata:

~~~yaml
evidence:
  evidence_id: EV-2026-042-03
  run_id: RUN-2026-042
  test_case_id: CASE-API-017
  type: sanitized-har
  source_reference: restricted://evidence/original-03
  original_sha256: "example-original-hash"
  derivative_sha256: "example-derivative-hash"
  redaction_policy: evidence-redaction-v3
  tool_version: sanitizer-2.4
  created_at: "2026-12-11T04:20:00Z"
  reviewed_by: reviewer-reference
  review_status: APPROVED
~~~

Hashes and references here are illustrative only. Do not include internal URLs or access tokens in shared manifests. `source_reference` should appear only in access-controlled systems; public versions can use Evidence ID instead.

Record who created it, who reviewed it, tool/rule versions, and timestamps. If evidence is transformed multiple times, each derivative needs clear lineage.

## 25. Automated Detection of Secrets and Sensitive Data

Inspection layers can be integrated:

- Secret scanners for tokens, private keys, and credential patterns.
- DLP or classifiers for PII per policy.
- Structured field validation for JSON logs.
- Regex/pattern scans for emails, phones, account numbers, and URL queries.
- Metadata inspection for images, PDFs, and office documents.
- Recursive archive inspection.
- OCR for screenshots/rendered PDFs.
- Manual review for areas hard to detect automatically.

Scanners only assist detection; they do not prove a file is completely clean. False negatives can occur when secrets are encoded, split, compressed, embedded in images, or placed in unusual field names. False positives can also strip needed data. Review findings according to risk level.

## 26. Testing Redaction Rules Themselves

The redaction pipeline also needs tests. Create test datasets with synthetic canary values, for example:

~~~text
CANARY_TOKEN_7F3A9C
qa.person@example.test
+84-900-000-123
test-secret-value-not-real
~~~

Run through each artifact type and verify:

- Canaries no longer appear in shared files.
- None remain in nested archives.
- None remain in PDF text extraction.
- None remain in metadata or thumbnails.
- OCR does not recognize masked regions.
- HARs retain no sensitive headers/cookies/bodies.
- Aliases are consistent across related logs.
- Necessary request IDs and trace IDs remain intact.
- Files open cleanly and evidence remains meaningful.
- Original hashes remain unchanged if originals must be preserved.

Never use real secrets to test redaction. Canaries must be synthetic values incapable of authenticating or accessing systems.

## 27. Verifying Images and PDFs After Redaction

For images:

1. Open the derivative file in a different viewer from the editor that created it.
2. Zoom into masked regions and check edges.
3. Inspect thumbnails and metadata.
4. Run OCR on the derivative if text is present.
5. Confirm the file retains no editable layers or original data.

For PDFs:

1. Search for redacted strings.
2. Copy/paste masked regions into a text editor.
3. Extract text using an independent tool.
4. Inspect annotations, attachments, and hidden layers.
5. Render every page as an image for visual inspection.
6. Check metadata and the derivative file after export.

A PDF that looks black on screen can still retain underlying text. Mark PASS only after checking both visual output and file structure.

## 28. Access Control, Encryption, and Retention

Evidence can remain sensitive even after redaction. Define:

- Who can read originals?
- Who can create derivatives?
- Who reviews and approves?
- Who can upload/share?
- Where is evidence stored?
- Is encryption applied in transit and at rest?
- How long is retention?
- When must it be purged?
- Where are access audit logs stored?
- Are legal holds or incident holds required?

Apply least privilege. Do not send evidence over public chat, personal email, or unapproved file shares. Do not leave artifacts public simply because pipeline defaults generate accessible URLs.

## 29. Procedure When Exposed Evidence Is Discovered

If secrets or personal data are found in uploaded artifacts:

1. Restrict or revoke access to the artifact.
2. Determine the scope of files, runs, audience, and exposure duration.
3. Preserve audit logs needed for investigation per policy.
4. Notify owners/security/privacy contacts per internal procedure.
5. If credentials may be exposed, request revocation/rotation via authorized owners.
6. Create a sanitized replacement copy.
7. Check caches, mirrors, notifications, and downloads if applicable.
8. Record the incident reference and remediation actions.
9. Fix the log/capture source to prevent recurrence.
10. Re-test the redaction pipeline using canaries.

Deleting a file from the UI does not guarantee all copies, caches, or downloads have disappeared. Handle through the incident process and storage system controls.

## 30. Common Redaction Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Drawing cover shapes without flattening | Layers can be deleted to reveal content | Apply redaction and export derivative |
| Blurring/pixelating short text | Can still be guessed/reconstructed | Use opaque redaction |
| Redacting only screenshots | HARs/logs/traces still hold secrets | Inspect the entire evidence set |
| Filtering only in the log viewer UI | Raw files still contain the values | Redact before storage or create derivatives |
| Regex on free text | Misses nested/encoded fields | Structured logging and schema-aware redaction |
| Hashing emails with plain SHA | Vulnerable to dictionary brute-force | HMAC or protected alias mapping |
| Stripping all request IDs | Loses log correlation | Keep safe IDs or pseudonymize consistently |
| Skipping nested archives | Secrets remain in inner files | Recursive extraction/scanning |
| Using real production data directly | Data exposure and hard to control | Synthetic/masked datasets |
| Uploading first, redacting later | Artifacts may already be downloaded | Gate before publish |
| Not recording rule versions | Hard to reproduce processing | Manifests and audit trails |

## 31. Integrating Redaction into CI/CD

Pipelines should place redaction and data checks before the artifact publish step:

~~~text
Execute test
    |
    v
Collect raw evidence in restricted workspace
    |
    v
Apply source-level filters / redaction rules
    |
    v
Create sanitized derivatives
    |
    v
Scan secrets, PII, metadata and nested files
    |
    v
Review / policy gate
    |
    +---- FAIL ----> Block publish, retain restricted evidence
    |
    v
Publish sanitized artifacts
    |
    v
Record manifest, hashes and retention
~~~

Operational principles:

- Never upload raw evidence to shared artifact stores before sanitization.
- Separate raw evidence and sanitized artifacts via access controls.
- Use versioned redaction rules.
- Run scanners on final output files, not only on inputs.
- Block publishing if unhandled secrets are detected.
- Allow reviewers to approve exceptions with justification and audit trails.
- Keep reports, traces, and screenshots linked to Run ID.
- Manage retention separately for raw and sanitized evidence.
- Monitor blocked artifact rates and root causes.

If the pipeline cannot safely redact a format, keep the file in a restricted zone and require manual handling; never auto-publish unverified copies.

## 32. Checklist Before Sharing Evidence

~~~markdown
# Sensitive data redaction checklist

## Scope and classification
- [ ] Purpose and audience of evidence are defined
- [ ] Secrets, PII, business data, and infrastructure metadata are classified
- [ ] Fields needed for investigation are identified
- [ ] Synthetic data was used where appropriate

## Images and recordings
- [ ] Screenshots contain no out-of-scope tabs/notifications/clipboards
- [ ] Masked areas are opaque and flattened/rendered
- [ ] Blurring/pixelation is not used where full redaction is needed
- [ ] Metadata, thumbnails, layers, and OCR were checked
- [ ] Videos were reviewed across the full timeline and audio

## Logs and network evidence
- [ ] Authorization, cookies, tokens, keys, and passwords were removed
- [ ] Request/response bodies and query strings were reviewed
- [ ] PII is masked or pseudonymized consistently
- [ ] Necessary request IDs/trace IDs remain traceable
- [ ] HAR/trace archives had all inner files inspected

## Documents and artifacts
- [ ] PDF redaction was applied, not merely overlaid with shapes
- [ ] Text extraction/search/copy-paste does not expose old content
- [ ] Nested archives and hidden files were scanned
- [ ] JUnit reports, dumps, configs, and attachments were reviewed
- [ ] Secret scanner/DLP/OCR ran on final derivatives

## Integrity and release
- [ ] Originals are kept in a restricted area if needed
- [ ] Derivatives have hashes and manifests
- [ ] Redaction rule/tool versions are recorded
- [ ] Reviewer confirmed
- [ ] Access, encryption, and retention are defined
- [ ] Only sanitized artifacts are published
~~~

Tailor the checklist to evidence types, data classifications, and organizational policies. Non-applicable items should note the reason.

## 33. Concluding Principles

Redacting sensitive data is part of the evidence management workflow, not a cosmetic step before sending files. Screenshots must be flattened and checked for metadata; videos must be reviewed across the entire timeline; logs require structured allowlists and secret stripping at the source; HAR/traces require inspecting headers, bodies, and nested files; PDFs require true redaction and text-layer verification; archives require recursive scanning.

Sanitized evidence must still retain information needed for investigation such as Run ID, test case, build, timestamp, request/trace ID, route, status, and error code where policy permits. When linking identifiers across files is necessary, use consistent aliases or controlled pseudonymization. Never use plain hashes for guessable identifiers.

Keep originals in restricted areas when integrity or investigation requires them; create separate derivatives for sharing, recording hashes, rule versions, reviewers, and lineage. Pipelines should publish only after scanners and reviews pass. Traceability should be maintained from **raw evidence → data classification → redaction policy → sanitized derivative → independent verification → approval → controlled publication → retention**. This protects data while preserving evidence reliable enough for testing and defect analysis.
