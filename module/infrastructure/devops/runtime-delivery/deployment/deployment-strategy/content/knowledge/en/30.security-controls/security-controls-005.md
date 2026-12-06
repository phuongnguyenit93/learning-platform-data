# Controlling Personal Data in Shadow Traffic and Analytics Tools

**Chapter: Security and Controls**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. When comparing and practicing Recreate, Rolling Update, Blue-Green, or Canary on Kubernetes/cloud, teams may duplicate a portion of production requests to a Candidate version to observe behavior without returning the Candidate's response to users. This technique is commonly called shadow traffic or traffic mirroring. Logging, tracing, metrics, and analytics tools also collect data from those same requests.

Production requests may contain names, phone numbers, email addresses, physical addresses, account identifiers, message contents, tokens, cookies, payment details, or health information. Copying raw payloads to a Candidate, log collector, tracing backend, or analytics platform replicates personal data across additional systems, extra copies, and broader access groups. A single mirror can dramatically expand the data processing footprint even though users never see the Candidate's response.

This lesson aims to design shadow traffic and analytics with data protection built in from the start: define purpose, retain only needed fields, transform data before duplication, isolate the Candidate, block side effects, restrict access, set explicit retention, and verify with policy gates. **Shadow traffic is not a justification to duplicate all production data.** Only approved, minimized data should enter the testing flow.

## 1. Where Do Shadow Traffic and Analytics Process Data?

Shadow traffic creates a duplicate request for the Candidate to process in parallel with Stable. Normally Stable still sends the response to the user; the Candidate's response is discarded. Implementation may live in a gateway, reverse proxy, service mesh, application middleware, or traffic replay platform.

Analytics may ingest data from:

- Access logs at gateways, load balancers, and applications.
- Application logs and error reports.
- Distributed traces, span attributes, and baggage.
- Metric labels and analytics events.
- Profiling, crash dumps, and diagnostic bundles.
- Request/response captures or session replays.
- Data warehouses, lakehouses, APMs, and observability SaaS platforms.

Data can be duplicated multiple times: the gateway mirrors to the Candidate, the Candidate writes logs, the tracing SDK exports spans, the collector forwards traces to a backend, the analytics pipeline stores events, and dashboards materialize extracts. Therefore, map the entire data flow rather than inspecting payloads only at the gateway.

## 2. Data Flow and Trust Boundaries

~~~mermaid
flowchart LR
    U["Production client"] --> G["Gateway / proxy"]
    G --> S["Stable service"]
    S --> R["Response to client"]
    G --> P["Privacy filter / allowlist"]
    P --> M["Shadow traffic controller"]
    M --> C["Isolated Candidate"]
    C --> X["Read-only / sandbox dependencies"]
    C --> D["Discard Candidate response"]
    S --> O["Telemetry filter"]
    C --> O
    O --> A["Logs / traces / metrics"]
    A --> T["Analytics platform"]
    P -.-> V["Policy and audit"]
    O -.-> V
~~~

Trust boundaries to identify:

1. **Client → gateway:** user data and credentials enter the system.
2. **Gateway → mirror path:** duplicated requests may leave the primary processing flow.
3. **Candidate → dependencies:** the Candidate could access databases, queues, payments, or external services.
4. **Application → telemetry collector:** logs/traces/metrics may contain sensitive data.
5. **Collector → analytics backend:** data may be persisted, exported, or shared with vendors.
6. **Analytics → dashboard users:** dashboard access may be broader than production access.

Place privacy filters as close to the data source as possible, prior to duplication or export. Redacting at the dashboard after data is already stored does not keep raw data out of collectors, indexes, archives, or backups.

## 3. Inventorying and Classifying Personal Data

Before enabling a new mirror or analytics stream, catalog fields that may appear in requests, responses, logs, and traces.

| Data Category | Examples | Default Handling |
|---|---|---|
| Direct identifiers | Full name, email, phone number, national ID | Remove or tokenize if linkage is truly required |
| Online identifiers | User ID, device ID, IP, cookie, session ID | Reduce precision, tokenize, or drop |
| Location data | Street address, coordinates, exact location | Keep only region/area if needed |
| User-generated content | Chat messages, notes, files, search queries | Do not mirror by default; use fixtures/synthetic data |
| Financial data | Accounts, cards, transactions, balances | Strip or use sandbox data |
| Special/sensitive data | Health, biometrics, other sensitive personal info | Exclude from shadow/analytics unless specifically approved with dedicated controls |
| Credentials/secrets | Passwords, bearer tokens, API keys, auth cookies | Always strip; never tokenize for reuse |
| Operational data | Route, release, region, latency, status code | Retain if free of personal identifiers |

Do not look only at field names. Fields named `metadata`, `context`, `payload`, `debug`, or `attributes` can contain free text, emails, phone numbers, or tokens. Inspect schemas, nested objects, headers, query strings, multipart uploads, and error messages.

## 4. Defining Purpose and Scope of Use

Every shadow experiment requires a clear objective, such as:

- Comparing response times and error rates between Stable and Candidate.
- Detecting schema/serialization differences.
- Checking API and dependency compatibility.
- Evaluating query plans or cache behavior.
- Testing logic against a representative synthetic dataset.

Do not repurpose mirrored data for new uses such as advertising, user profiling, employee evaluation, or behavioral analytics outside the approved scope.

Before enabling, record:

- Experiment and service owners.
- Purpose and start/end dates.
- Required data fields and justification.
- Data sources and affected user groups.
- Candidate, analytics destinations, and storage regions.
- Authorized individuals/roles.
- Retention, deletion, and incident contacts.
- Privacy/security approvals per organizational policy.

If the goal can be achieved using synthetic data, aggregate metrics, or schema-only tests, choose the option involving less personal data.

## 5. Data Minimization Before Mirroring

Mirror requests only after applying a field allowlist. Never copy all headers, cookies, query strings, and bodies hoping an analytics tool will mask them later.

Fields typically removed or transformed:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- API keys, access tokens, refresh tokens, session secrets.
- Email, phone, full name, postal address.
- Query parameters containing tokens or personal info.
- Free-form request bodies, file uploads, and attachments.
- User-Agent or IP when unnecessary for the objective.
- Trace baggage carrying identifiers.
- Internal debug fields holding raw objects.

Example policy for a catalog request:

~~~json
{
  "experiment": "catalog-shadow-2026-11",
  "allowed_headers": [
    "content-type",
    "accept-language",
    "x-request-class"
  ],
  "dropped_headers": [
    "authorization",
    "cookie",
    "set-cookie",
    "proxy-authorization"
  ],
  "allowed_body_fields": [
    "product_category",
    "sort_order",
    "page_size"
  ],
  "dropped_body_fields": [
    "email",
    "phone",
    "customer_name",
    "shipping_address",
    "payment_details"
  ],
  "response_capture": false
}
~~~

This is an illustrative policy, not a standard schema for Envoy, Kubernetes, or a specific service mesh. Translate it into policies/configurations supported by your deployment platform and test with fake-data request fixtures. Allowlisted headers like `x-request-class` must still be validated against allowed enums/values; never accept arbitrary client text. For bodies, keep only schema-approved fields, traverse nested objects recursively, and drop unknown fields by default rather than passing them through.

If the Candidate needs a field to execute logic, consider tokenizing it or generating synthetic values matching type/length/distribution. Never retain a field merely because it "might be useful later."

## 6. Redaction, Masking, Tokenization, and Anonymization

These techniques are not interchangeable:

| Technique | How It Works | Limitations |
|---|---|---|
| Redaction | Removes the field or replaces it with a fixed marker | Loses field data; must also cover nested fields |
| Masking | Hides part of the value, e.g., keeping a few characters | Remaining characters may still identify or link individuals |
| Tokenization | Substitutes a placeholder token; mapping may live in a vault | Re-identifiable if mapping or stable tokens are retained |
| Pseudonymization | Replaces identifiers with pseudonyms while retaining controlled linkability | Remains personal data if re-identification is possible |
| Anonymization | Transforms data so individuals cannot be re-identified by reasonable means | Difficult to guarantee, especially across joined datasets |
| Aggregation | Outputs only group-level summary statistics | Small groups or overly granular dimensions can still leak identity |

For example, masking an email as `a***@example.test` does not make the data anonymous. A plain SHA-256 hash of an email or phone number without a secret key is also unsafe because the input space can be reversed by dictionary lookup.

Choose the technique to fit the goal. If only per-route latency is needed, no user token is required. If multiple requests from the same test subject must be correlated, use a synthetic subject ID or an experiment-scoped random token with explicit expiry and scope.

## 7. Controlled Tokenization and Pseudonymization

If a sequence of requests for the same subject must be linked within an experiment, use tokens issued by a controlled service or HMAC with a dedicated managed key. Never use unsalted plain hashes of emails or phone numbers.

Pseudocode:

~~~python
import hmac
import hashlib

def experiment_token(normalized_value: str, key: bytes) -> str:
    digest = hmac.new(
        key,
        normalized_value.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return digest[:24]
~~~

This illustrates the technique only. The key must come from a KMS/secret manager at runtime—never hardcoded in source, images, or notebooks. Considerations:

- Stable tokens allow linking activity across multiple accesses.
- Use separate keys per experiment or purpose to prevent cross-linking.
- Never use tokens as authentication credentials.
- Restrict access to mapping/re-identification vaults.
- Enforce expirations and deletion workflows for tokens and mappings.
- Avoid low-entropy inputs if tokens are designed without secret keys.
- Never include raw values in exceptions, debug logs, or audit messages.

If linkage is unnecessary, generate a fresh random token per record/request. If relational links across records are needed, use synthetic mappings generated specifically for test datasets.

## 8. Synthetic Data and Representative Datasets

Synthetic data is generally the preferred choice for Candidate testing. Data should preserve necessary structure and characteristics without copying real records.

You can generate:

- Fake customer IDs.
- Emails under reserved test domains.
- Fake phone numbers from allocated test ranges.
- Fake addresses or coarse regions.
- Sample products, orders, and business states.
- Payloads with production-like lengths and encodings.
- Value distributions and data relationships resembling live workloads.

Synthetic data must avoid colliding with real people or sending external notifications. Use mail sinks, payment sandboxes, and mock endpoints. Never generate fake card numbers or credentials in formats accepted by live systems.

When performance evaluation requires production-like distributions, synthesize data from controlled summary statistics: null rates, string lengths, payload size distributions, route frequencies, and status ratios. Avoid publishing tiny cohorts or overly detailed distributions that could single out individuals.

## 9. Controlling Request Replay and Side Effects

Shadow Candidates normally must not produce the same side effects as Stable. Mirroring a `POST` request could cause the Candidate to duplicate payments, create orders, send emails, fire webhooks, or write to databases.

Safeguards:

- Run the Candidate against a read-only database or a clone/sandbox database.
- Disable outbound writes to payment, email, SMS, webhook, and partner systems.
- Block producers from publishing to production queues/topics.
- Point external APIs to sinks/mocks.
- Disable job schedulers and cron tasks.
- Enable dry-run mode for mutating operations if supported by the app.
- Assign a dedicated idempotency namespace for the experiment.
- Use network egress allowlists so the Candidate reaches only approved dependencies.
- Check indirect side effects such as triggers, CDC, event hooks, and stored procedures.

Do not rely on HTTP method to decide whether a request is safe. A poorly designed `GET` can trigger tracking or mutate state; a `POST` can be a query operation. Evaluate endpoint semantics and dependencies directly.

When write paths must be tested, send synthetic requests into a resettable sandbox. Never replay raw production writes into a production database.

## 10. Candidate Responses Can Also Contain Personal Data

Even though Candidate responses are not returned to users, they can still carry personal or confidential data:

- Response bodies containing profiles, addresses, or transaction histories.
- Error messages exposing SQL, paths, or request fragments.
- Debug headers holding internal identifiers.
- Traces/spans recording response previews.
- Diff tools storing both Stable and Candidate responses.

Disable response body capture by default. If comparison is required:

1. Enable only on approved endpoints and experiments.
2. Redact both responses prior to storage.
3. Compare only needed fields or checksums after normalization.
4. Never save raw bodies in diff artifacts.
5. Limit sampling and retention.
6. Verify whether diff tools upload data to external SaaS services.

You can compare status codes, response sizes, schema validity, latencies, and normalized field diffs without retaining full bodies.

## 11. Protecting Application Logs and Access Logs

Logging should follow an allowlist. Never dump entire request objects, environments, or payloads just to debug a shadow experiment.

Fields commonly safe to keep:

- Coarsened timestamps when sub-millisecond precision is unneeded.
- Service, release, route template, and region.
- HTTP status, latency, and retry count.
- Random request/correlation ID.
- Experiment ID and coarse traffic cohort.
- Standardized error category.

Fields to strip or redact:

- `Authorization`, `Cookie`, and session tokens.
- Sensitive query strings.
- Request/response bodies.
- Email, phone, name, and physical address.
- Database connection strings.
- Raw exceptions containing request payloads.
- Raw IPs unless justified by purpose and permitted by policy.

Example minimized log:

~~~json
{
  "event": "shadow_request_completed",
  "service": "catalog-api",
  "release": "candidate-4.8.2",
  "experiment": "catalog-shadow-2026-11",
  "route": "/v1/catalog/search",
  "status": 200,
  "duration_ms": 84,
  "request_id": "req-test-8f21",
  "subject_token": "exp-7b19a0c4",
  "response_capture": false
}
~~~

The token in this example is placeholder data. If subject linkage is unnecessary, omit `subject_token` entirely. The safest log is one that never collects sensitive fields in the first place.

## 12. Protecting Distributed Traces, Baggage, and Span Attributes

Tracing can automatically capture HTTP headers, URLs, queries, exceptions, and database statements. Inspect default instrumentation across SDKs, agents, and collectors; never assume only application loggers can leak data.

Rules:

- Never put `Authorization`/`Cookie` into span attributes.
- Never put emails, phones, raw user IDs, or tokens into baggage.
- Never use full URLs with query strings as span names.
- Use route templates instead of actual URLs.
- Do not record request/response bodies by default.
- Redact headers in SDKs or collectors prior to export.
- Disable auto-capture for unnecessary fields.
- Restrict trace access permissions and retention.
- Never use PII as metric labels or trace indexes.

Baggage propagates across multiple services and duplicates at every hop. A field injected into baggage at the gateway can end up in traces across dozens of services. Propagate only approved correlation metadata.

## 13. Designing Non-Identifying Metrics

Metrics should measure system behavior rather than track individual users.

Use:

- Request counts by route template, status class, and release.
- Latency histograms by service/route.
- Error rates and retry rates by version.
- Resource usage by workload.
- Queue lag and processing duration.
- Shadow sample counts and mirror success/failure rates.
- Candidate/Stable comparisons across broad cohorts.

Avoid:

- Emails, phone numbers, raw user IDs, or session IDs as labels.
- Full URLs or query strings.
- Tokens or cookies.
- Ultra-high-cardinality labels.
- Combining enough small dimensions to single out an individual.

When analyzing cohorts, enforce minimum group size thresholds and aggregate rare buckets. Never build dashboards that filter down to an individual unless explicitly required and approved.

## 14. Controlling Analytics Platforms and Data Pipelines

Analytics backends may copy data across raw landing zones, staging tables, warehouses, search indexes, dashboard caches, exports, and backups.

Control every stage:

- Accept only approved schemas.
- Validate and redact at the ingestion edge.
- Partition datasets by purpose/experiment.
- Separate restricted raw data from sanitized analytics.
- Enforce RBAC/ABAC and row/column-level access where appropriate.
- Encrypt in transit and at rest.
- Disable public sharing and exports by default.
- Audit queries, downloads, API tokens, and sharing actions.
- Restrict connectors/plugins permitted to read datasets.
- Inspect caches, extracts, notebooks, and local downloads.
- Define distinct retention policies for raw, sanitized, and aggregate datasets.

Do not assume a dashboard is where data becomes safe. Raw events may still reside in ingestion buckets or warehouse tables backing the dashboard.

## 15. Retention, Deletion, and Data Residency

Every experiment needs an explicit retention limit. Do not retain raw shadow payloads "for future analysis" without an approved purpose and duration.

A retention plan should state:

- Whether raw requests/responses are stored (off by default).
- How long sanitized events are kept.
- Trace and log retention.
- Aggregate metric retention.
- Backup/archive retention.
- Deletion propagation to indexes, caches, exports, and downstream copies.
- Who is accountable for confirming deletion.

If an analytics SaaS or cloud region sits outside permitted data jurisdictions, verify data residency, cross-border transfer, and subprocessor policies before sending data. Never assume tokenized data is automatically exempt from all data-protection obligations.

Upon a deletion request or incident, locate datasets by experiment ID, time range, and token scope; delete or restrict copies per approved procedure. Immutable backups may not support immediate per-record deletion; define backup expiry and safeguards ensuring restores do not reintroduce deleted data into production.

## 16. Identity, Access Control, and Separation of Duties

The Candidate should not share Stable's production permissions merely because it runs similar code.

Access design:

- Dedicated service account for the Candidate.
- Read-only database role or sandbox database.
- Do not grant full customer table reads if only catalog data is needed.
- Do not grant publish rights to production queues.
- Do not grant permissions to call live payment/email/webhook services.
- Analytics readers access sanitized datasets only.
- Restricted raw data requires specialized roles and approvals.
- Separate experiment creators from approvers of raw data access.
- Use short-lived identities and audit all accesses.

When an experiment ends, revoke tokens, service accounts, temporary roles, and access grants. Never leave a Candidate deployment running indefinitely with unreviewed test permissions.

## 17. Encryption and Key Management

Encryption is an added defense layer; it does not replace minimization and access control.

Requirements:

- TLS for mirrored traffic and telemetry exports.
- Encryption at rest for queues, object storage, logs, traces, and warehouses.
- Dedicated keys per environment or data class where appropriate.
- Key access via KMS/secret manager with tightly scoped identities.
- Key rotation and key usage audits.
- Never write encryption or tokenization keys into manifests or logs.
- Never share keys across dev/staging/production when policy mandates separation.
- Key backup/recovery plans aligned with retention.

If Candidate and analytics share a single broadly scoped key, compromising the Candidate widens exposure into analytics data. Separating keys limits the blast radius.

## 18. DLP, Schema Validation, and Policy Gates

DLP/secret scanning should inspect data before mirroring and before exporting to analytics. Pattern scanners cannot catch all personal data, so combine them with schema allowlists, field classifiers, and testing.

Reference gates:

| Gate | Check | PASS Condition |
|---|---|---|
| Source schema | Field allowlist/denylist | No prohibited fields |
| Header filter | Auth/cookie/secrets | Not copied |
| Body transform | PII and nested objects | Only approved fields retained |
| Candidate isolation | DB, queue, egress | No production side effects |
| Response capture | Body capture | Disabled or redacted/approved |
| Telemetry | Log/trace/metric schemas | No prohibited PII/secrets |
| Analytics destination | Region, access, retention | Matches policy |
| DLP scan | Sample payloads and artifacts | No unresolved findings |
| Access review | Users/roles/tokens | Valid owner and scope |
| Deletion | TTL and downstream copies | Verified cleanup evidence |

If any gate returns `UNKNOWN`, `STALE`, or `INCONCLUSIVE`, never treat it as `PASS`. Pause mirroring/export and investigate the data source or policy engine.

## 19. Observing Privacy Signals During an Experiment

Monitor both performance and data-protection indicators:

- Mirrored request volume and policy-filtered ratio.
- Counts of fields dropped/tokenized per schema.
- DLP findings by severity and source.
- Events rejected for invalid schemas.
- Blocked Candidate egress attempts.
- Raw dataset accesses and export events.
- Retention/deletion job success rates.
- Telemetry source freshness and coverage.
- Out-of-allowlist schema changes.
- Expired experiments still holding active resources/access.

Never place PII values into privacy metric labels. Count by field type or rule ID without logging the detected value itself.

## 20. Responding When Personal Data Exposure Is Detected

When raw PII is discovered in shadow payloads, logs, traces, or analytics:

1. Pause the affected mirror or ingestion pipeline to stop further propagation.
2. Identify impacted datasets, fields, experiments, timeframes, and destinations.
3. Restrict access and exports per incident procedure.
4. Preserve necessary audit evidence without creating extra copies of leaked data.
5. Identify every index, cache, backup, notebook, or downstream export reached.
6. Execute deletion/masking/token rotation per policy and incident owner guidance.
7. If credentials leaked, revoke/rotate them; redaction does not replace revocation.
8. Assess scope, potential viewers, and data exposure risk.
9. Notify privacy/security/legal owners per internal procedures.
10. Fix filters/policies, add regression tests, and re-enable only after approval.

Never delete investigative audit logs. Distinguish leaked data copies requiring restriction/deletion from audit metadata preserved under retention policy. Record decisions and approvers.

## 21. Runbook for Safely Enabling Shadow Traffic

**Step 1 – Approve the Experiment**

- Document purpose, owner, service, Candidate, and duration.
- List required fields and data classifications.
- Prefer synthetic data if it meets the goal.
- Confirm privacy/security review and destination.

**Step 2 – Prepare Filters**

- Configure header/body allowlists.
- Strip `Authorization`, `Cookie`, tokens, and unneeded PII.
- Tokenize fields only when linkage is required.
- Disable response body capture by default.
- Test using fixtures with fake data.

**Step 3 – Isolate the Candidate**

- Assign a dedicated service account.
- Use a read-only or sandbox database.
- Block production queue publishing and external side effects.
- Configure egress allowlists, mocks, and sinks.
- Disable schedulers/workers not designed for shadow execution.

**Step 4 – Control Analytics**

- Select approved datasets/regions.
- Verify RBAC, encryption, and retention.
- Enable schema validation and DLP.
- Audit log/trace/metric auto-capture settings.
- Disable public sharing and unnecessary exports.

**Step 5 – Run Shadow Canary**

- Start with a small sample.
- Verify mirrored request and filter counts.
- Verify Candidate produces zero production writes/side effects.
- Verify analytics receives only approved fields.
- Monitor resource usage, latency, and privacy signals.

**Step 6 – Expand or Stop**

- Increase sampling only while all privacy/security gates PASS.
- Stop immediately if out-of-allowlist PII/secrets or anomalous egress appear.
- Hold if telemetry becomes stale.
- Document decisions and accountable owners.

**Step 7 – Conclude the Experiment**

- Turn off mirroring and verify zero residual requests.
- Revoke temporary identities/tokens.
- Delete datasets/raw samples per retention plan.
- Verify downstream index, cache, export, and backup handling.
- Retain approved aggregate results and audit evidence.

## 22. Hands-On Exercise: Building a PII-Free Shadow Pipeline

Execute in lab/staging using fake request fixtures, an isolated Candidate, and an analytics sandbox.

**Step 1 – Create Fixtures**

- Build sample requests with fake emails, phone numbers, user IDs, cookies, and `Authorization` headers.
- Include nested objects and free-text fields in the payload.
- Mark allowed and prohibited fields.

**Step 2 – Design Filters**

- Implement header and body allowlists.
- Redact or tokenize required fields.
- Test query strings, multipart uploads, and exception paths.
- Verify zero raw credentials appear in output.

**Step 3 – Send Shadow Requests**

- Send fixtures through Stable.
- Mirror the filtered copy to Candidate.
- Verify Stable responses are unaffected.
- Verify Candidate responses are discarded.
- Verify Candidate neither writes to production DB/queues nor triggers external side effects.

**Step 4 – Inspect Analytics**

- Collect logs/traces/metrics from both versions.
- Inspect span attributes, baggage, URLs, and labels.
- Run DLP/schema scans on exported data.
- Confirm only route/release/latency/status and approved fake tokens appear.

**Step 5 – Test Policy Failures**

- Intentionally inject an out-of-allowlist PII field.
- Verify the request is dropped/rejected or the field is redacted prior to mirroring.
- Make a telemetry source stale and confirm the gate does not PASS.
- Trigger an egress attempt to an unauthorized endpoint and verify it is blocked.

**Step 6 – Retention and Deletion**

- Record ingestion timestamps and TTLs.
- Run the deletion workflow in the sandbox.
- Verify raw events, indexes, caches, and exports are cleaned up.
- Confirm required audit metadata remains per policy.

**Step 7 – Reconcile**

- Compare Stable, mirrored, filtered, and Candidate-processed counts.
- Confirm zero side effects or real data exposure.
- Record DLP findings, access audits, and privacy gate results.
- Issue a `PASS`/`FAIL`/`INCONCLUSIVE` determination.

### Recording Sheet

| Item | Details to Record |
|---|---|
| Experiment | ID, owner, purpose, duration |
| Data inventory | Fields, classification, and justification |
| Filters | Header/body allowlists, redaction/tokenization |
| Shadow | Sample rate, mirrored count, Candidate results |
| Side effects | DB, queue, payment, email, webhook, and egress |
| Telemetry | Logs, traces, baggage, metric labels |
| Analytics | Destination, region, RBAC, encryption |
| DLP | Rules, findings, severity, and disposition |
| Retention | TTL, deletion scope, and downstream copies |
| Access | Roles, exports, audit, and approvals |
| Result | `PASS` / `FAIL` / `INCONCLUSIVE` and action items |

## 23. Completion Criteria

A shadow traffic/analytics pipeline meets requirements when the operations team demonstrates:

- Experiment purpose, owner, scope, duration, and destinations are defined.
- Data flows and trust boundaries from gateway to Candidate and analytics are mapped.
- Fields are classified; personal data is used only when justified and properly approved.
- Requests are allowlisted/minimized before duplication.
- `Authorization`, cookies, tokens, secrets, and unneeded PII are stripped.
- Redaction, masking, tokenization, pseudonymization, and anonymization are applied accurately.
- Synthetic data is prioritized whenever feasible.
- The Candidate is isolated using appropriate identity, database, queue, and network policies.
- Production side effects are blocked; Candidate responses are never sent to users.
- Logs, traces, baggage, metrics, and analytics events do not capture out-of-policy fields.
- Analytics destinations enforce clear access controls, encryption, residency, and retention.
- DLP/schema gates can block or hold non-compliant data.
- `UNKNOWN`/`STALE` telemetry is never treated as `PASS`.
- Incident, deletion, and audit-evidence procedures exist.
- Ending an experiment disables mirroring, revokes permissions, and handles downstream copies.

Shadow traffic is valuable for observing a Candidate under near-realistic workloads, yet every request copy creates another place where personal data can be processed. By minimizing data before mirroring, isolating the Candidate, eliminating side effects, and exporting only approved telemetry, teams can validate release behavior without unnecessarily expanding data scope. Privacy controls must be verified end-to-end across gateways, applications, collectors, and analytics backends—not solely on the final dashboard.
