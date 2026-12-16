# Masking Sensitive Information in Logs and Failure Evidence

Logs and failure evidence help testing teams explain what happened, reproduce defects, and verify fixes. However, these data sources can also contain passwords, tokens, session cookies, API keys, personal data, customer records, or internal information. A log line saved in CI, a screenshot attached to a ticket, or a HAR file shared within a team can become a data leak vector if left uncontrolled.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, protecting logs and evidence is part of test operations. Teams must retain enough technical detail for diagnosis while minimizing sensitive data at collection time, sanitizing prior to storage or sharing, and managing access controls and retention periods. The goal is for evidence to remain useful, traceable, and reproducible without exposing secrets or unnecessary data.

## 1. Why Test Logs and Evidence Can Leak Data

Sensitive information frequently appears unexpectedly. A failed test may print an entire request for debugging; a framework may log variable values inside assertion failures; a browser may store cookies inside a HAR file; or a screenshot may display email addresses and account details. Data can also hide in stack traces, filenames, command-line arguments, environment variables, fixture contents, XML reports, distributed traces, and pipeline artifacts.

Common sources include:

- **Application and test runner logs:** requests/responses, headers, query strings, exception messages, configuration values, SQL statements, and fixture data.
- **CI/CD logs:** shell commands, environment variables, script output, build arguments, branch names, and artifact contents.
- **Images and videos:** login screens, profile pages, customer data, browser notifications, URLs, or terminal windows.
- **HAR files and network traces:** Authorization headers, cookies, tokens in URLs, request/response bodies, and inter-service payloads.
- **Test reports:** usernames, test parameters, assertion diffs, stdout/stderr, snapshots, and attachments.
- **Traces, crash dumps, and diagnostic bundles:** span attributes, payloads, process memory, internal paths, and environment metadata.

Risk does not come only from outsiders. Personnel with broader log-read permissions than production access may inadvertently receive data they do not need for their work. Artifacts can be copied to tickets, chats, archives, or personal machines, making later revocation and complete deletion difficult.

## 2. Identifying and Classifying Information to Protect

Before designing filters, teams must identify what types of data can appear in each evidence source. Organizational data classification policies are the primary reference; the table below provides a baseline checklist.

| Data Category | Examples | Default Handling |
|---|---|---|
| Authentication secrets | Passwords, API keys, access tokens, refresh tokens, private keys, client secrets | Do not log; if exposed, redact completely and treat as a secret exposure incident. |
| Session information | Cookies, session IDs, CSRF tokens, Authorization headers | Strip from logs and shared artifacts; never reuse sessions from evidence. |
| Personal data | Full names, emails, phone numbers, addresses, government IDs | Use synthetic or dummy data; retain only the minimum needed for diagnosis. |
| Financial data | Card numbers, bank accounts, transactions, payment details | Never log full values; use fake test data and mask per policy. |
| Customer or business data | Profiles, orders, correspondence, contracts | Minimize, pseudonymize, or aggregate; restrict access and retention. |
| Internal information | Hostnames, internal IPs, project names, file paths, topology | Classify per policy; share only on a need-to-know basis. |
| Technical data that may act as secrets | URLs with credentials, query parameters with tokens, command lines, environment variables | Sanitize before storing; avoid logging full configurations or payloads. |

Not every identifier is a secret in every context. A random `run_id` is useful for traceability; a real email address is personal data; an internal hostname may be considered restricted. Evaluate based on purpose, linkability to individuals or systems, and applicable data policies.

A practical step is creating an **evidence data map** for each test type: which source emits logs, which fields are recorded, where they are stored, which groups read them, and when they are deleted. This map helps teams place controls at the right points rather than relying solely on an end-of-pipeline filter.

## 3. Distinguishing Removal, Masking, Pseudonymization, and Anonymization

Data sanitization techniques serve different purposes. Choosing the wrong one can leave users identifiable or strip away essential diagnostic context.

| Technique | How It Works | When Appropriate | Limitations |
|---|---|---|---|
| Removal / Redaction | Deletes fields or replaces them with labels such as `[REDACTED]` | Authentication secrets, cookies, unnecessary payloads | Can remove diagnostic details if applied too broadly. |
| Partial masking | Retains only part of a value, e.g., `***1234` | When distinguishing records or supporting reconciliation per policy | Remaining portion may still identify; unsuitable for secrets. |
| Pseudonymization | Replaces identifiers with substitute codes linkable via a mapping table or key | Correlating the same entity across events when permitted | Data remains re-identifiable; mapping tables and keys must be protected. |
| Aggregation | Stores only counts, ratios, or statistical groupings | Trend and quality reporting | Cannot debug individual records; small groups may still disclose identity. |
| Anonymization | Transforms data so individuals are no longer reasonably identifiable under the threat model | Sharing data for analysis after thorough assessment | Hard to guarantee absolutely; combined fields can re-identify. |

Partial masking does not automatically render data anonymous. For example, the last four digits of a phone number combined with timestamp and location may suffice to identify an individual. Similarly, hashing an email with SHA-256 is not necessarily anonymization because the email space can be guessed and pre-hashed for lookup. When stable identifiers are needed to correlate events, use managed pseudonymization—such as HMAC with a protected key—and only within approved scopes.

For tokens, passwords, and secret keys, the safe rule is full removal. Do not retain leading or trailing characters if they could aid guessing, verification, or exploitation. If you need to know which credential was used, log the secret reference name or secret version in the vault—never the secret value.

## 4. Designing Safe Logging from the Start

The most effective measure is limiting what gets logged. A secure logging system should emit structured events with an explicit allowlist of fields rather than dumping raw requests, responses, or arbitrary objects.

### Log Only Fields Needed for Diagnosis

A test failure event typically needs only:

- `event_name`: event type, e.g., `test_failed`.
- `run_id`, `job_id`, `test_id`: run and test identifiers.
- `commit_sha`, `environment`: source revision and environment.
- `status`, `error_code`: normalized status and error code.
- `duration_ms`: execution duration.
- `correlation_id`: non-sensitive correlation identifier.
- `occurred_at`: event timestamp.

Do not automatically attach all environment variables, request headers, cookies, bodies, user objects, or application configurations to events. Before adding any new field, define its purpose, data classification, intended readers, and retention period.

Structured event example:

```json
{
  "event_name": "test_failed",
  "run_id": "run-8f21",
  "job_id": "job-api-03",
  "test_id": "payment.authorization.denied",
  "commit_sha": "a1b2c3d4",
  "environment": "staging",
  "status": "failed",
  "error_code": "HTTP_403",
  "duration_ms": 842,
  "correlation_id": "corr-71bd",
  "occurred_at": "2026-12-11T06:15:00Z"
}
```

This example uses synthetic values. It allows locating the associated run, test, and failure without storing access tokens, payment details, or request contents.

### Avoid Logging Raw Data from Exceptions

Exception messages and stack traces are valuable but can contain URLs with credentials, SQL queries with real bind values, file paths containing usernames, or raw payloads. Prefer logging exception type, error code, source location, and correlation ID. When stack traces are required, inspect framework behavior, apply filters at log emission points, and restrict read access.

Never assume every library masks secrets automatically. An HTTP client may log request headers at debug level; an assertion library may print full expected and actual objects; a framework may write test parameters into reports. Inspect logging configuration across dependencies and disable full payload dumping in environments holding sensitive data.

### Example: Filtering Events with an Allowlist

The Python snippet below illustrates emitting only approved fields. This serves as an additional safeguard at the logging boundary; it does not replace safe data design at the source.

```python
import json
import logging

logger = logging.getLogger("test.events")

ALLOWED_FIELDS = {
    "event_name",
    "run_id",
    "job_id",
    "test_id",
    "commit_sha",
    "environment",
    "status",
    "error_code",
    "duration_ms",
    "correlation_id",
    "occurred_at",
}

def emit_test_event(event: dict) -> None:
    safe_event = {
        key: value
        for key, value in event.items()
        if key in ALLOWED_FIELDS
    }
    logger.info(json.dumps(safe_event, ensure_ascii=False))

emit_test_event({
    "event_name": "test_failed",
    "run_id": "run-8f21",
    "test_id": "profile.read",
    "status": "failed",
    "error_code": "ASSERTION_MISMATCH",
    "password": "example-only-do-not-use",
})
```

The `password` field is dropped because it is not in the allowlist. In production implementations, define dedicated schemas per event type, validate field types and lengths, and ensure fields like `test_id` cannot be abused to smuggle arbitrary strings. Do not use an allowlist to justify passing sensitive payloads into logging calls.

### Managing Log Levels

The `DEBUG` level typically contains the richest detail and highest data-leak risk. Define default log levels per environment, enforce time bounds when enabling debug mode, require an owner, and control storage destinations. If debug logging must be enabled for investigation, use synthetic data or a controlled environment, set an automatic expiration, and vet artifacts before sharing.

Avoid printing secrets to terminals or CI logs through commands that dump all environment variables, print configuration files, enable unnecessary shell tracing, or display commands carrying sensitive arguments. Secrets should come from a secret manager with least privilege, short lifetimes, and no-echo injection. Never pass secrets as command-line arguments if the OS or tools can record them in process lists or shell history.

## 5. Sanitizing Each Type of Failure Evidence

A single log filter cannot protect every artifact. Each evidence type requires dedicated rules and verification before attachment to tickets, storage repositories, or shared channels.

### Screenshots and Videos

Before capturing, use test accounts with synthetic data, close unrelated tabs and windows, hide OS notifications, and avoid showing the address bar if the URL contains tokens or unnecessary internal details. After capturing:

1. Inspect the entire frame, including screen corners, background tabs, tooltips, and notifications.
2. Crop irrelevant areas and redact sensitive data by flattening the processed image.
3. Re-open the output file to verify redacted regions cannot be moved or recovered from layers.
4. Inspect metadata, thumbnails, and video frames.
5. Upload only the sanitized version.

Do not merely place a black rectangle on a document layer and send the original file; recipients can move the layer or extract underlying content. For PDFs, sanitize actual text content and metadata using proper redaction tools, then test search, copy, and text extraction.

### HAR Files and Network Traces

HAR files can record request/response headers, cookies, query strings, bodies, URLs, and response payloads. Before sharing:

- Remove `Authorization`, `Cookie`, `Set-Cookie`, API keys, and tokens.
- Check query parameters and URL fragments for credentials.
- Inspect request/response bodies for PII, payment data, and business data.
- Remove unrelated requests, data from other tabs, and session information.
- Inspect `postData`, redirects, response contents, and custom headers.

Whenever possible, reproduce the HAR using synthetic accounts and data. Deleting a few headers in a file is insufficient if the same token remains inside URLs or bodies.

### Test Reports and Assertions

JUnit XML reports, HTML reports, snapshots, and test runner outputs may capture test parameters, expected/actual values, and stdout. Configure formatters to log error codes and minimal diffs. For comparison data, use pseudonymized values or sanitized snippets. Never embed full objects containing personal data inside assertion messages.

### Traces, Dumps, and Diagnostic Bundles

Distributed traces may capture span attributes, URLs, SQL statements, baggage, and custom tags. Crash dumps or memory dumps can contain in-memory data, including recently read secrets. Generate these artifacts only for clear diagnostic needs, store them in restricted storage, and limit viewer access and retention. If a stack trace or error code suffices, do not capture a full-process memory dump.

### Configuration Files and Test Data

Never attach `.env` files, full configurations, database dumps, or production-derived fixtures to defect tickets. Create a minimal configuration with synthetic values, strip secrets, and keep only properties needed to reproduce the bug. If a copy of real data is required for investigation, follow an organizationally approved procedure controlling access, purpose, and duration.

## 6. Redacting Data While Preserving Diagnostic Value

Redacting too little creates leak risks; redacting too much makes errors impossible to understand. The balance lies in preserving structure and technical context while replacing sensitive values with run-scoped stable placeholders.

For example, hypothetical raw logs might contain:

```text
POST /api/orders?access_token=eyJhbGciOi... HTTP/1.1
Authorization: Bearer eyJhbGciOi...
Cookie: session=abc123-example
X-Correlation-ID: corr-71bd
Body: {"email":"user@example.test","card_number":"4111111111111111"}
Response: 403 Forbidden
```

A version suitable for sharing in a ticket would be:

```text
POST /api/orders HTTP/1.1
Authorization: [REDACTED]
Cookie: [REDACTED]
X-Correlation-ID: corr-71bd
Body: {"email":"[REDACTED_EMAIL]","card_number":"[REDACTED_PAYMENT_DATA]"}
Response: 403 Forbidden
```

This example uses synthetic data and redaction labels. The path, HTTP method, correlation ID, and response code remain sufficient to locate related traces, while credentials and personal data are absent from the shared copy.

When entities must be correlated within a single test, use run-scoped stable labels such as `user-1` and `user-2`. When correlation across multiple runs is required, use managed, scope-limited pseudonym IDs; avoid reusing a single identifier capable of tracking real individuals across the entire system. Never use production data simply because manual masking takes time.

## 7. Placing Safeguards at the Right Stage

Redacting at the end of a pipeline may be too late: secrets have already reached centralized logs, temporary artifacts, or caches. Apply defense-in-depth in the following order:

1. **At the source:** design safe schemas, use synthetic data, and avoid logging secrets or unnecessary payloads.
2. **In libraries and frameworks:** configure filters for headers, URLs, exceptions, reports, and traces; disable sensitive dump modes.
3. **Before writing or exporting:** apply allowlists and filters to events, log lines, and artifacts.
4. **Before storage/sharing:** run automated scans, followed by manual review for high-risk artifacts.
5. **In storage:** enforce permissions, encryption, retention limits, access auditing, and copy management.

Any single layer can miss a format or data path. Do not rely on regex filters as the sole defense. Pattern filters can miss encoded secrets, new field names, split strings, or non-standard tokens, and can also accidentally redact legitimate error codes. Source allowlists, controlled schemas, and artifact checks remain foundational.

### Example Evidence Collection Pipeline

```mermaid
flowchart TD
    A[Test fails] --> B[Collect minimal logs and artifacts]
    B --> C[Normalize events against schema]
    C --> D[Redact and run automated checks]
    D --> E{Checks pass?}
    E -- No --> F[Quarantine artifact and notify owner]
    E -- Yes --> G[Manual review if high risk]
    G --> H[Store with access controls and retention]
    H --> I[Link run ID and evidence to defect]
```

If checks fail, do not upload the artifact to tickets or shared channels. Quarantine the record in restricted storage for authorized handling. Never print the detected secret value itself inside scanner error messages; report only the finding type, location, and a safe reference ID.

## 8. Automated Scanning and Verifying Redaction Filters

Automated checks catch mistakes before artifacts are shared. Combine multiple methods:

- Scan for sensitive field names such as `password`, `secret`, `token`, `authorization`, `cookie`, and variants.
- Scan for high-confidence format patterns such as private key blocks, bearer tokens, or credentials embedded in URLs.
- Scan against organizational data policies for emails, phone numbers, ID numbers, and payment data.
- Inspect structured artifacts such as HAR, JSON, XML, HTML, PDF, and image metadata rather than scanning plaintext only.
- Validate allowlists and schemas to catch unapproved new fields.

Pattern scanning produces both false positives and false negatives. A random string may resemble a token without being a secret; an encoded or unusually named token may evade regexes. Never declare an artifact automatically safe merely because a scanner reported nothing. For high-risk artifacts, require human review and controlled test data sources.

### Testing Filters with Canary Data

Generate synthetic values formatted like sensitive data—such as `CANARY_SECRET_DO_NOT_USE_7F31`, email `qa-user@example.test`, and fake bearer strings. Inject them into expected positions like headers, URLs, bodies, exceptions, stdout, reports, and sample screenshots. Then verify:

1. Canary values are removed or masked across all shareable outputs.
2. Values do not appear in secondary logs, temporary artifacts, caches, or scanner error messages.
3. Required technical fields such as `run_id`, `test_id`, `error_code`, and correlation IDs remain intact.
4. Filters handle nested structures, lists, Unicode, long strings, and varying formats.
5. Sanitized artifacts remain openable, readable, and usable to reproduce the relevant failure.

Run these tests whenever modifying loggers, frameworks, CI plugins, report formats, or redaction rule versions. Store the policy version and test results so you can explain which rules produced a given artifact.

### Example Canary Output Verification

```python
def assert_no_canary(serialized_artifact: str, canaries: list[str]) -> None:
    leaked = [value for value in canaries if value in serialized_artifact]
    if leaked:
        # Do not include canary values in scanner errors or logs.
        raise RuntimeError(
            f"Sensitive-data scan failed: {len(leaked)} canary value(s) remain"
        )
```

In real implementations, scanners should inspect the final exported output and all shareable subfiles. Never write the `leaked` list or matched content into public logs; if investigation is needed, record locations and finding codes in a restricted area.

## 9. Storage, Access Control, and Retention Periods

Even after sanitization, evidence may still contain internal information or permitted personal data. Storage repositories require dedicated controls.

### Need-Based Access Control

- Developers should only read artifacts for the projects or pipelines they maintain.
- On-call operators receive role-based and time-bounded access.
- Artifacts containing restricted data reside in private zones, never behind public links or broad default sharing.
- Service accounts hold read/write permissions limited strictly to required buckets or projects.
- Privileged access must be audit-logged and periodically reviewed.

Never assume internal artifact stores are safe to share with every employee. Links can be forwarded, access tokens can persist too long, or inherited parent folder permissions can be wider than intended. Verify artifact-level permissions and link expirations.

### Encryption and Key Management

Apply encryption in transit and at rest per organizational standards. Manage encryption keys separately from data, with least privilege and rotation procedures. Never place keys inside the same artifacts, logs, or shared configuration files. Encryption does not replace data minimization or access control; users authorized to decrypt can still read the contents.

### Retention and Deletion

Define retention periods by purpose: operational logs, test reports, defect evidence, release artifacts, and investigation records may require different lifetimes. Upon expiration, delete via repository mechanisms—including copies, caches, and managed exports. If retention is required for investigation or legal obligations, apply an approved hold process recording the authorizing owner.

Do not retain sensitive data indefinitely "just in case it helps someday." Longer retention, wider access, and more copies continually increase exposure risk.

## 10. Handling Exposed Sensitive Information

If secrets or sensitive data are discovered in logs or artifacts, handle them as a data incident per organizational procedure. Deleting a log line from a UI screen does not revoke an exposed secret.

Practical steps:

1. **Contain exposure:** restrict access, disable sharing links, and quarantine affected artifacts or job logs.
2. **Assess scope:** determine data types, exposure window, storage systems, copies, and groups with read access. Never copy exposed secrets into new tickets to describe the incident.
3. **Revoke or rotate secrets:** revoke tokens, change passwords, and rotate API keys or cryptographic keys per procedure. Prioritize potentially active credentials.
4. **Clean stored data:** delete or replace copies per incident response and retention policies; check artifacts, caches, centralized logs, tickets, and exports.
5. **Notify proper contacts:** inform security, data owners, or stewards per policy; never forward sensitive data over unapproved channels.
6. **Preserve safe evidence:** document data types, affected systems, timelines, and actions taken using safe reference IDs; keep restricted originals if required for forensics.
7. **Fix root cause:** remediate the log emitter, rule, pipeline, or permissions; add canary tests to prevent recurrence.

If original evidence must be preserved for forensics, do not edit the original directly, as that breaks integrity and chain of custody. Quarantine it, restrict access, record its hash and custodian per procedure, and produce a sanitized copy for the defect resolution team. Retaining originals requires documented justification, an owner, and an expiration date.

## 11. Maintaining Integrity and Traceability

Redaction should not sever the link between a failure, its run, and the source version. Each sanitized artifact should carry an accompanying manifest or metadata, for example:

| Field | Purpose |
|---|---|
| `evidence_id` | Artifact identifier. |
| `run_id`, `job_id`, `test_id` | Links to execution run and test. |
| `commit_sha`, `environment` | Identifies source revision and environment. |
| `captured_at` | Collection timestamp. |
| `artifact_type` | Log, screenshot, HAR, report, or trace. |
| `redaction_policy_version` | Version of sanitization rules applied. |
| `redaction_status` | Automated and manual check outcomes. |
| `sha256` | Hash of the sanitized artifact to verify integrity. |
| `retention_until` | Scheduled expiration timestamp. |

Compute the hash over the final sanitized artifact. Hashing detects post-collection modification, though it does not prove the original content was safe and does not replace access control. Avoid generating plain hashes of low-entropy personal data for use as pseudonyms.

If evidence must be corrected after creation, produce a new version with a new manifest and link it to the prior version in controlled storage. Never silently overwrite content under the same identifier without audit history. In defect tickets, link to the sanitized copy, commit, test ID, and correlation ID so authorized engineers can locate corresponding sources in controlled environments.

## 12. Example Workflow for Handling a Failed Test

Suppose an API test fails with HTTP 403. The test runner produces logs, an HTML report, and a HAR file. The request included a bearer token, session cookie, and test account email.

The team can execute the following workflow:

1. The test uses a synthetic account and email provisioned specifically for the run.
2. The logger records `run_id`, `test_id`, `error_code`, duration, and correlation ID—omitting headers and bodies.
3. The HAR is generated in restricted temporary storage, then processed to strip Authorization, cookies, and unneeded fields.
4. The HTML report displays only error codes and sanitized assertions; stdout contains no configurations or environment variables.
5. Scanners inspect the HAR, report, logs, and metadata; fake canary tokens must be absent from all shareable artifacts.
6. The owner reviews high-risk artifacts, then uploads sanitized versions to the defect with a manifest and `run_id` link.
7. Temporary artifacts are purged per policy; shared copies enforce restricted read access and appropriate retention.

In the defect ticket, the summary can read: "Test `payment.authorization.denied` received HTTP 403 in staging; correlation ID `corr-71bd`; occurred on commit `a1b2c3d4`; see attached sanitized logs and HAR." This supplies full traceability without putting tokens or account data into ticket text.

## 13. Common Mistakes

1. **Masking only main logs:** forgetting HARs, reports, screenshots, traces, caches, and temp artifacts. Inventory all pipeline outputs.
2. **Relying solely on regex:** patterns can miss new formats or redact valid data. Combine allowlists, schemas, format-aware inspection, and reviews.
3. **Masking only visually:** underlying content remains in files, layers, metadata, or thumbnails. Flatten/sanitize exports and reopen to verify.
4. **Logging raw exceptions for convenience:** exceptions may embed URLs, SQL, payloads, and paths. Use error codes, correlation IDs, and controlled stack traces.
5. **Using production data in tests:** increases risk across every log and artifact. Prefer synthetic data and fake fixtures.
6. **Hashing personal data and calling it anonymous:** predictable inputs can be reversed. Use managed pseudonymization or remove fields.
7. **Sharing internal links too broadly:** inherited permissions and long-lived links widen exposure. Verify permissions, expirations, and audits.
8. **Deleting logs without revoking secrets:** leaked tokens may still be active. Revoke or rotate per procedure.
9. **Not recording redaction policy versions:** makes it unclear which rules processed an artifact. Record `redaction_policy_version` and check results.
10. **Over-redacting until reproducibility is lost:** preserve error codes, test IDs, correlation IDs, environment, and necessary technical structure.

## 14. Pre-Storage and Pre-Sharing Evidence Checklist

### Before Running Tests

- [ ] Use dedicated synthetic test accounts, fixtures, and data.
- [ ] Identify all log, report, trace, screenshot, and artifact outputs.
- [ ] Configure loggers against approved schemas and allowlists.
- [ ] Disable unnecessary payload or environment variable dumping.
- [ ] Supply secrets via secret managers with least privilege and appropriate lifetimes.

### Before Attaching to Defects or Sharing

- [ ] Check for Authorization headers, cookies, passwords, tokens, API keys, and private keys.
- [ ] Check for PII, payment data, and business records.
- [ ] Check URLs, query parameters, request/response bodies, and exceptions.
- [ ] Inspect images, videos, metadata, PDF layers, HARs, traces, and reports.
- [ ] Run scanners on final exports and verify no canary values remain.
- [ ] Reopen sanitized artifacts to verify readability and usefulness.
- [ ] Verify recipients, access permissions, and retention periods.
- [ ] Generate manifests, hashes, and appropriate run/test/commit links.

### When Data Exposure Occurs

- [ ] Quarantine artifacts and restrict read access.
- [ ] Determine exposure scope, copies, and timeframe.
- [ ] Revoke or rotate potentially affected secrets.
- [ ] Follow organizational notification and data incident procedures.
- [ ] Preserve original evidence in restricted storage if required.
- [ ] Fix the emitting source and add preventive canary tests.

## 15. Outputs to Retain for Traceability

A sound redaction workflow retains logging schema versions, redaction policy versions, scanner configurations, verification results, artifact manifests, exception approvals, and retention periods. Whenever frameworks, CI plugins, report formatters, or screenshot/HAR capture mechanisms change, re-evaluate potential new leak points.

During defect investigation, responders should locate sanitized evidence by `run_id`, `test_id`, commit, and correlation ID. During audits or incident reviews, teams can determine where artifacts were created, who accessed them, which redaction rules applied, and when data was deleted. When originals must be retained, access must be strictly controlled and separately logged.

Masking sensitive information in logs and failure evidence is an integral part of test operational quality. Collecting minimal data, sanitizing prior to sharing, securing storage, and testing filters regularly help teams preserve diagnostic evidence while protecting secrets, personal data, and test environments.