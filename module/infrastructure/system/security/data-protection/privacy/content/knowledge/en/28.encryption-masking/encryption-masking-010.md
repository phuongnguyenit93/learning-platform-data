# Testing for Sensitive Data Exposure

An application may encrypt its database, use HTTPS, and partially mask phone numbers in the UI yet still leak sensitive data through APIs, logs, error messages, CSV exports, or analytics tools. Therefore, **data leak testing** must examine the entire data path, from collection, processing, display, and sharing through retention and deletion.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this topic connects directly to **Privacy by Design**: defining usage purposes, minimizing collection, limiting recipients, maintaining transparency with data subjects, and protecting data across its entire lifecycle. Testing verifies whether those commitments are enforced at every access boundary.

After this lesson, learners will be able to:

- Identify data and channels at risk of exposing personal data, sensitive information, or authentication secrets.
- Design test scenarios for encryption, masking, authorization, APIs, logs, reports, and data exports.
- Use **synthetic data with recognizable markers (canaries)** to trace leak paths without putting real data into test environments.
- Distinguish pattern-matching checks from real protection evidence; reduce false negatives and false positives.
- Record, triage, and remediate findings by privacy impact severity.

## 1. Understanding "Sensitive Data Exposure" Correctly

Data is considered **exposed in a testing context** when an **unauthorized** person, system, role, or channel can view, infer, download, or continue accessing data beyond approved usage purposes. Data does not need to appear on the public Internet to constitute an incident: a support agent seeing full payment details when only the last four digits are needed is a signal requiring investigation.

Examples of categories to review:

| Category | Examples | Risk if exposed |
| --- | --- | --- |
| Personal identifiers | Full name with customer ID, email, phone number, national ID number | Identification, unauthorized contact, impersonation |
| High-privacy personal data | Health info, precise location, biometric data, financial info, children's data | Privacy harm, discrimination, fraud |
| Authentication secrets | Passwords, access tokens, refresh tokens, API keys, encryption keys | Account/access takeover, incident expansion |
| Linkable data | Device identifiers, consistent pseudonyms, event histories with detailed timestamps | Tracking and re-identification |
| Inferred data | Customer segments, risk scores, predictions, behavior-derived attributes | Disclosing private information even without direct identifiers |

What counts as "sensitive" depends on context, content, and applicable regulations. A single string may carry low risk alone, yet when joined with timestamps, location, and other info can identify a person. Therefore, never rely solely on column names or fixed keyword lists to conclude data is safe.

### Four Core Questions for Every Test

1. **Which data?** Which fields are secrets, personal data, quasi-identifiers, or sensitive derivations?
2. **Who may see it?** Data subject, support agent, analyst, partner, unauthenticated user, or observability system?
3. **At what detail level?** Full, partially masked, pseudonymized, aggregated statistics, or completely absent?
4. **Through which channels and for how long?** UI, API, logs, queues, caches, storage, downloads, backups, emails, and deletion deadlines?

A sound test must specify **recipient – context – data – expected result**. Example: "Support agents see only the last four digits of phone numbers on the ticket screen and in the JSON called by that screen; never receiving the full number to mask in the browser."

## 2. Encryption and Masking Protect Different Boundaries

Encryption and data masking are often used together, yet solve different problems.

| Measure | Primary function | What must be tested? | What can it not guarantee on its own? |
| --- | --- | --- | --- |
| **Encryption in transit** (TLS) | Reduces eavesdropping on network paths | Required connections and protocols, valid certificates, no endpoints transmitting sensitive data over unprotected HTTP | Authorized recipients can still log or return excessive data |
| **Encryption at rest** | Protects stored data against certain unauthorized access to disks, copies, or devices | Data and backups are within encryption scope, keys are managed, decryption permissions are sound | Users or apps with decryption permission can still view raw data |
| **Field-level encryption** | Protects specific fields at the application layer or data store | Decryption permissions, key lifecycle, no post-decryption leaks in outputs | Does not replace business authorization |
| **Data masking / redaction** | Reduces info displayed or transmitted to recipients | Data in **API responses, exports, and logs** is masked or stripped per rules | Masking solely via CSS/JavaScript can still leave raw values in network responses |
| **Tokenization / pseudonymization** | Replaces identifiers with references to limit direct sharing | Mapping vault, reversibility, and linkability are protected | Consistent codes can still track an individual |
| **Aggregation and granularity reduction** | Returns metrics at group level rather than individual level | Small groups cannot be exposed or inferred across tables | An aggregated report does not automatically become anonymous data |

**Testing principle:** wherever data is **decrypted**, **transformed**, **logged**, **exported**, or **handed off to another role**, commensurate privacy tests must exist.

For example, a database encrypted at rest does not prove the profile-reading API is safe. The API can still send raw ID numbers to under-privileged accounts. Conversely, data masked on the UI is insufficient if JSON bodies, HTML attributes, browser logs, or downloaded files still hold original values.

## 3. Mapping Data Paths and Potential Leak Points

To avoid testing only the visible page, start from the actual data flow:

~~~mermaid
flowchart LR
    A[Data collection] --> B[Intake API]
    B --> C[(Protected data store)]
    C --> D[App processing and controlled decryption]
    D --> E[API returning results]
    D --> F[Logs and monitoring]
    D --> G[Analytics and reporting]
    E --> H[UI and client apps]
    G --> I[File exports and partner sharing]
    C --> J[Backups and long-term storage]
~~~

Place checks on both **primary paths** and **secondary paths**:

| Checkpoint | Question to answer | Representative tests |
| --- | --- | --- |
| Forms, client apps | Is input collected minimally and sent over protected channels? | Inspect outbound payloads, notice/consent conditions, and protocols |
| Internal / public APIs | Are sensitive fields returned to unauthorized roles? | Test roles, nested fields, pagination, search, legacy endpoints |
| UI | Is data masked per role and kept out of HTML/JavaScript? | Compare UI against API responses and browser-generated data |
| Logs, APM, tracing | Are raw values written to events, tags, breadcrumbs, payloads, or errors? | Trigger events using canaries and search across all log and trace paths |
| Databases, object stores | Can unauthorized principals read plaintext records or decrypt? | Check permissions, encryption config, service accounts, and read paths |
| Background jobs, queues | Do messages carry unneeded data, linger, or land in dead-letter queues? | Check sample payloads, permissions, TTLs, and retries |
| Exports, reports, sharing | Is raw personal data pushed to CSV, Excel, JSON, emails, or partners? | Inspect actual files, metadata, hidden cells, extra tabs, and download rights |
| Caches, backups, temp files | When permissions are revoked or data is deleted, do copies persist outside policy? | Test cache invalidation, retention, backup lifecycles, and restore limits |

Systems may permit **different visibility levels per recipient**. Thus, data blocking rules should stem from API contracts and permission models rather than a blanket "never include the email field" rule across every flow.

## 4. Designing Safe Test Datasets

**Never put real personal data into tests just to induce leaks.** Use fictional profiles, illustrative values, and approved environments. Prepare data distinctive enough to detect leaks across multiple formats.

Example for a test account controlled by the QA team:

~~~json
{
  "test_subject_id": "qa-subject-042",
  "email": "privacy-canary-042@example.invalid",
  "phone": "000-555-0142",
  "address": "SIMULATED_ADDRESS_042",
  "private_note": "CANARY_PRIVATE_NOTE_042",
  "test_token": "FAKE_TEST_TOKEN_CANARY_042"
}
~~~

These values are **synthetic** and must never serve as real credentials. The `.invalid` domain clarifies that sample emails are not real mail addresses. When testing national ID or phone formats, use reserved testing ranges/values where available to avoid colliding with real people.

### How to Use Canaries

1. **Assign recognizable markers:** create distinct strings for email, address, and notes; never use real secrets.
2. **Inject into permitted paths:** create test profiles in test environments, or an approved test account in a tightly scoped production check.
3. **Exercise target workflows:** view detail pages, search, update, export reports, trigger controlled errors.
4. **Search for traces at sinks:** network responses, downloaded files, logs, traces, analytics events, caches, or shared data.
5. **Collect minimal evidence:** record system name, path, role, version, timestamp, and location of appearance; avoid copying raw sensitive values into tickets.
6. **Clean up data and verify lifecycle:** tear down test fixtures per procedure, accounting for temp files and backup expiration.

**Caution:** do not send canaries into external systems or production without authorization; do not enable full request/response logging containing personal data merely to run tests.

## 5. Example: Testing Customer Profiles by Role

Suppose a service holds fields `email`, `phone`, `shipping_address`, `payment_last4`, and `support_note`. The organization specifies:

- **Authenticated owner:** can view and update certain personal fields after permission verification; auth secrets are never returned.
- **Support agent:** sees only masked phone number, last four digits of payment method, and minimal data needed to handle the ticket; cannot see out-of-scope private notes.
- **Analyst:** receives only risk-assessed aggregated metrics, no profile records.
- **Unauthenticated visitor:** cannot fetch personal profiles from private endpoints.

Illustrative test matrix:

| ID | Scenario | Outcome to verify |
| --- | --- | --- |
| PII-01 | Unauthenticated visitor calls profile API | Properly rejected; error response includes no private data |
| PII-02 | User A views User B's profile | Returns none of B's info; authorization enforced on server |
| PII-03 | Account owner views own profile | Returns only fields needed for feature and authorized; no passwords, tokens, or keys |
| PII-04 | Support views contact info | Phone/email masked per policy right in the API, not just UI |
| PII-05 | Analyst downloads report | No emails, personal identifiers, or overly small statistical groups per release criteria |
| PII-06 | App encounters auth or validation errors | Logs and returned errors contain no passwords, tokens, private notes, or full requests |
| PII-07 | Download CSV, use v1 endpoints, pagination, and filtering | Field restriction rules remain consistent across every retrieval form |
| PII-08 | Revoke permissions / close account | Sessions, caches, and download rights stop providing data beyond allowed window |
| PII-09 | Authorized user inspects backups | Access/decryption permissions and retention mechanisms match design |
| PII-10 | Data goes to monitoring systems or vendors | Sensitive fields are stripped/masked prior to sending; sharing scope is appropriate |

### Response Example: Server-Side Masking

Suppose support agents are allowed to see phone numbers ending in `0142`. The **API** output could be:

~~~json
{
  "subject_ref": "support-case-042",
  "phone_masked": "*******0142",
  "payment_last4": "4242"
}
~~~

Fields like `phone_full`, `access_token`, and `support_note_private` must not appear in the payload if that role lacks read permission. If the API returns the full number and the client invokes `maskPhone()`, raw data has already reached the browser and is visible in network responses or JavaScript. That remains a finding requiring remediation.

## 6. Automating Structure and Leak Marker Checks

Automated checks should have at least two layers:

1. **Data contract checks:** forbidden sensitive fields must not appear in responses for designated roles.
2. **Canary value checks:** synthetic values must not appear in outputs, even under renamed fields or nested inside other structures.

The snippet below illustrates JSON checking using `pytest`. `api_client`, `sample_user`, and `support_auth` are project-provided fixtures; it does not run standalone without building integration tests.

~~~python
import json

FORBIDDEN_PUBLIC_KEYS = {
    "email",
    "phone",
    "national_id",
    "address",
    "access_token",
    "refresh_token",
    "private_note",
}

def find_forbidden_keys(value, path="$"):
    """Find disallowed keys, including inside nested objects/arrays."""
    found = []
    if isinstance(value, dict):
        for key, child in value.items():
            next_path = f"{path}.{key}"
            if key.lower() in FORBIDDEN_PUBLIC_KEYS:
                found.append(next_path)
            found.extend(find_forbidden_keys(child, next_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(find_forbidden_keys(child, f"{path}[{index}]"))
    return found

def test_public_profile_has_no_private_fields(api_client, sample_user):
    response = api_client.get(f"/public-profiles/{sample_user.public_id}")
    assert response.status_code == 200
    payload = response.json()

    # Report field paths only; never dump full responses into test errors.
    forbidden = find_forbidden_keys(payload)
    assert not forbidden, f"Sensitive keys found at: {forbidden}"

    serialized = json.dumps(payload, ensure_ascii=False)
    assert sample_user.private_canary not in serialized, (
        "Sensitive canary appeared in public response"
    )

def test_support_api_masks_phone(api_client, sample_user, support_auth):
    response = api_client.get(
        f"/support/profiles/{sample_user.public_id}",
        headers=support_auth,
    )
    assert response.status_code == 200
    payload = response.json()

    assert payload["phone_masked"] == "*******0142"
    assert "phone_full" not in payload
    assert sample_user.raw_phone not in json.dumps(payload)
~~~

**Limitations of the snippet:** different field names (`mobileNumber`, `contact.phone`) can slip past allow/block lists if contracts aren't updated; data may be encoded, chunked, or inside binary files; values in nested metadata may be missed if tests don't cover all responses. Thus, this test **does not prove absence of leaks**. Supplement with schema tests, actual output checks at each export point, and manual review where needed.

### Testing Logs and Telemetry

After triggering a workflow with canaries:

- Query application logs, access logs, APM/traces, gateway logs, error queues, and event analytics tools where QA holds valid permissions.
- Check **messages**, **structured attributes**, **stack traces**, **URL query strings**, headers, tags, and breadcrumbs; a system filtering messages while ignoring attributes can still leak data.
- Verify redaction runs **before data leaves the trust domain**, even when errors occur.
- Never dump raw logs containing real data onto personal machines for "easy grepping." Use permissioned search tools and record only minimal evidence locations.

Example log test scoped to a processing unit (using synthetic strings only):

~~~python
def test_invalid_input_does_not_log_private_note(
    caplog, service, synthetic_request
):
    canary = "CANARY_PRIVATE_NOTE_042"
    synthetic_request["private_note"] = canary

    service.process_invalid_request(synthetic_request)

    # Checks log text at current layer; downstream sinks still need checking.
    text = "\n".join(record.getMessage() for record in caplog.records)
    assert canary not in text, "Private note leaked into application logs"
~~~

Note that `caplog.records` in the example covers only the logger within test scope. It cannot replace testing monitoring agents, proxies, collectors, dead-letter queues, or telemetry providers in integrated environments.

### Pattern-Based Detection: Useful, Yet Insufficient

DLP / secret scanning tools can detect email patterns, ID numbers, tokens, or keys. They aid broad scanning yet have two major limits:

- **False positives:** strings resembling emails or payment cards may just be test data or non-sensitive text.
- **False negatives:** sensitive data with unusual formats, split across fields, encoded, or inferred may not match pattern expressions.

Therefore, combine **schema and permission rules**, **canaries**, **pattern scanners**, and **business-context testing**. Prioritize remediation by exposure scope and impact, not merely pattern-match counts.

## 7. Testing Easily Overlooked Cases

### 7.1. Errors and Abnormal Branches

Test authentication errors, invalid inputs, timeouts, retries, failed queries, and downstream service failures. Happy paths may mask data properly while an exception handler prints the entire request body or user object. Tests should verify both error responses returned to callers and internal logs.

### 7.2. Roles, Permissions, and Revoked Access

Test consistency across GET, POST, search, file exports, background jobs, and legacy endpoints. When a user changes roles or has permissions revoked, caches and report download paths must reflect updated permissions on time as designed. Simply hiding UI buttons creates no server-side access control.

### 7.3. API Responses and Browsers

Beyond visible content, inspect data in network responses, browser-stored state, server-rendered HTML, and caching behavior. Ensure sensitive data never enters URLs, especially query strings that get logged at multiple layers. Verify caching policies on personal pages or responses per business needs.

### 7.4. Exports and Analytics Data

CSV/Excel/PDF/JSON exports may contain off-screen columns, hidden worksheets, metadata, or raw records. A properly masked dashboard does not mean export endpoints are also safe. Inspect actual generated files for each role, including filtered queries and scheduled reports.

### 7.5. Intermediate Data, Test Environments, and Backups

Copying production databases into development creates a new exposure point unless data is appropriately minimized or transformed. Test data store access permissions, encryption configs, key lifecycles, snapshots, temp files, and retention policies. Live deletion may differ from backup expiration; document policies clearly and test restore paths.

### 7.6. Inferable Data

When APIs do not return personal info directly, info can still leak through count differences, overly small groups, account-existence signals, or response differences based on private states. For statistical reports, assess **linkability**, **singling out**, and **inference** across repeated queries. Coarsening granularity, grouping, and query controls may be needed alongside masking.

## 8. Testing Across Development and Operations

Checks should be layered to catch bugs early and verify in real environments:

| Stage | Appropriate check | Pass criterion |
| --- | --- | --- |
| Design | Data classification matrix, purposes, view rights, data flow diagrams, and impact assessments if needed | Specific requirements on fields permitted per role |
| Unit tests | Masking functions, serialization, sensitive field stripping, error handling, redaction | Test values do not appear in disallowed outputs |
| Integration tests | API + authorization + logging + queues + exporters | Policies hold across components and error branches |
| End-to-end tests | UI, network responses, downloaded files, and sharing outputs | Raw data never leaks to unauthorized roles/channels |
| CI/CD pipeline | Schema checks, secret scanning, regression tests | Block release when critical policy violations remain unresolved |
| Operational checks | Controlled DLP/observability, permission reviews, periodic canary tests, backup/retention checks | Alerts, owners, evidence, and remediation workflows exist |

Maintain a **shared catalog of sensitive fields and release rules** across APIs, reports, and file exports. When adding a new field, update test suites alongside data changes. A newly added `customerRiskScore` field still requires privacy review even if not on familiar PII lists.

### Criteria for Evaluating Results

A test is deemed **PASS** when observed outputs match specified permissions, masking levels, and data purposes. A scan finding no sensitive patterns only means **none detected within scanned scope**, not absolute proof the system is safe.

Trackable metrics include: number of data paths tested versus inventory, test pass rate per role, critical findings per export path, remediation time, and recurrence count. Avoid interpreting "0 regex matches" as "0 leak risk."

## 9. Handling Discovered Data Exposure

When tests find canaries or real data at unauthorized points, prioritize recording minimal evidence and protecting affected individuals. Never paste raw data into bug reports with broad visibility.

1. **Determine scope:** what data, which channel, who could access it, possible exposure duration, and whether copies or third parties received it.
2. **Reduce exposure:** restrict access or halt faulty export paths per incident response procedures; avoid destroying evidence needed for investigation.
3. **Classify impact:** credentials may require key revocation/rotation; personal data requires assessing identifiability, affected subject counts, and impact severity.
4. **Fix root cause:** fix server-side authorization, serializers, log filters, export jobs, encryption configs, or faulty sharing paths; check equivalent endpoints too.
5. **Re-test:** run regression tests with canaries, verifying primary paths, error branches, logs, caches, related exports, and role permissions.
6. **Fulfill privacy responsibilities:** coordinate with security/privacy teams to assess incident notification, data subject rights, copy deletion/restriction, and obligations under applicable regulations.

Example of logging a finding without copying personal data:

| Ticket attribute | Illustrative value |
| --- | --- |
| Finding ID | PII-LOG-018 |
| Leak point | Trace attribute of profile-processing service |
| Data | `private_note` field of canary account |
| Role / channel | Monitoring vendor permitted telemetry but not note content |
| Evidence | Access-restricted trace ID, timestamp, environment, and canary search outcome |
| Fix to verify | Strip field before sending telemetry, add regression test, and check error branches |

Remediation priority depends on **recipient scope**, **sensitivity**, **exploitability**, **exposure duration**, and **continued accessibility**. Findings in test environments using fake data may carry lower impact than incidents on real data, yet still indicate a design flaw needing fixing.

## 10. Applied Exercise

**Scenario:** a customer care system shows phone numbers on the UI as `*******0142`. Support agents open DevTools and see the API response contains `phone_raw`. The system also saves full requests when APIs error out. Daily reports are exported as CSV to an analytics partner.

Answer for yourself:

1. How many potential data leak points exist? Why is UI masking insufficient?
2. Which test cases should be added for normal APIs, error APIs, logs, and CSV exports?
3. If support agents need only the last four digits, what payload is more appropriate?
4. For a partner needing only request counts by day and region, why strip `phone_raw` and linkable IDs?
5. How can canaries and minimal evidence be used to re-test after fixing?

**Reference check:** at least three export paths needing review are API responses, error logs, and CSVs. The support API should include only permitted data, e.g., `phone_masked`; log pipelines must redact before reaching storage/monitoring; partner CSVs should contain risk-checked minimal aggregates. Test both synthetic values and role-based field contracts, inspecting actual outputs at every point.

## 11. Pre-Release Acceptance Checklist

- [ ] Processing purposes, minimal data, sensitivity levels, and authorized roles are defined.
- [ ] Permission test matrix covers owners, support, analysts, partners, and unauthenticated users.
- [ ] Raw values never reach UI/API/exports of unauthorized roles; masking happens prior to sharing boundaries.
- [ ] Encryption in transit/at rest, decryption permissions, and key management meet technical requirements.
- [ ] Error flows, logs, APM, tracing, queues, caches, exports, and backups are reviewed within scope.
- [ ] Test data uses synthetic/canary values; test results and tickets create no new leak points.
- [ ] Schema-based and canary-based checks exist alongside procedures for evaluating false positives and false negatives.
- [ ] Revoked permissions and data deletion/retention are verified under applicable policies.
- [ ] Discovered flaws are fixed at root cause with regression tests and verified on actual output paths.
- [ ] Approving owners, clear test scope, and re-evaluation plans exist when systems or recipients change.

**Takeaway:** testing for sensitive data exposure is not merely hunting for email-like strings or confirming the database has encryption enabled. The goal is demonstrating, within tested scope, that **each person and each system receives only the exact data needed**, over protected channels, with appropriate access durations and retention. That is how privacy principles become verifiable quality testing criteria.
