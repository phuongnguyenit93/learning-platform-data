# Protecting Sensitive Data in Error Samples, Reports, and Logs

**Chapter:** Quality Governance  
**Module:** `DATA_QUALITY`  
**Language:** English

A data quality check finds 37 payment records with malformed `account_number`. Wanting a quick investigation, an engineer adds `log.error("invalid row: {}", row)` and exposes the first 20 failing rows on a dashboard. The rule works, yet the logs and report can trigger **a new data-leak incident**: the serialized object may contain account numbers, emails, names, phone numbers, street addresses, auth tokens, or newly added sensitive fields after schema evolution. Even displaying "5 sample rows" without checking small groups, tenant boundaries, purpose, and access rights can enable re-identification.

Within `DATA_QUALITY`, systems evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, practicing profiling, rules and metrics, anomaly detection, error handling, and pipeline monitoring in SQL and Java. Yet check accuracy **does not justify** copying raw values into every observability sink. Governance aims to preserve **verifiability** while **minimizing sensitive data exposure**, without blinding evidence through over-redaction.

This lesson builds a cohesive design across three output classes:

1. **Error samples (*invalid-data samples*)** support root-cause analysis while exposing only fields needed for a specific role and purpose.
2. **Quality reports (*quality reports*)** communicate scope, rates, evidence, coverage, and severity—never turning into a replica of raw source data.
3. **Logs, alerts, and traces** support real-time operations via authorized metadata, excluding raw payloads, secrets, and unnecessary re-identifying attributes.

All source names, IDs, timestamps, records, and illustrative policies below are **synthetic training data**, not real customer data or any organization's legal procedure. In production, retention, permissions, lawful basis, data-subject rights, and disclosure tiers must follow contracts, applicable regulations, and policies approved by authorized owners.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **direct sensitive data, indirect/quasi-identifiers, auth secrets, purpose-restricted data, and re-identifying metadata**.
2. Build a **data classification & purpose policy** per source field, nested JSON path, data product, rule, evidence, and sink.
3. Design a **threat model** and data flow from raw/quarantine to protected evidence, sanitized samples, aggregate reports, dashboards, logs, traces, and notifications.
4. Distinguish **redaction, masking, generalization, pseudonymization, tokenization, HMAC, encryption, and anonymization**, knowing each technique's limits.
5. Produce error samples with **allowlists, deterministic error codes, scope, sample budgets, ACLs, and expiry**, avoiding `SELECT *` and `row.toString()`.
6. Protect reports via aggregation, small-group suppression, query restrictions, multi-query differencing checks, and secondary-use controls.
7. Protect logs via **structured logging, safe metadata schemas, no secrets, no exception payload leaks, sink isolation, and retention**.
8. Write PostgreSQL queries to maintain metadata catalogs, detect classification gaps, build safe metric reports, and manage evidence references.
9. Write Java 17+ to construct **sanitized diagnostic events** using allowlists, typed error codes, and secret-backed keyed pseudonyms without leaking raw values.
10. Design safe DQ measurement across all six dimensions without stripping data needed to catch missing sources, invalid values, duplicate effects, or checker outages.
11. Implement RBAC/ABAC authorization, auditing, deletion/erasure, incident response, key rotation, and privacy regression checks per policy.
12. Handle **edge cases**: unknown new fields, nested payloads, small groups, multi-tenant access, stale caches, exports, support tickets, and test fixtures.

## 1. Why is a quality measurement system also a sensitive-data system?

### 1.1. Where defective records get copied unexpectedly

A record flows through:

~~~text
Producer -> Raw ingestion -> Validator -> Quarantine
                                  |
                  +---------------+------------------+
                  |               |                  |
                  v               v                  v
          Error samples     DQ metrics/report     Logs/traces/alerts
                  |               |                  |
                  v               v                  v
             Analyst UI      BI/exports         Pager/chat/tickets
                  |               |                  |
                  +---------------+------------------+
                                  |
                           Secondary copies
                       (screenshots, cache, backups)
~~~

A `customer_email` field permitted only in a protected source database can leak into a `dq_errors` table, a Kafka DLQ JSON message, trace attributes, an APM vendor, Slack incident threads, email attachments, CSV exports, or staging environments. Consequently, **copy count and audience reach** expand out of sight of the original data owner.

### 1.2. "Authorized to measure DQ" does not mean "authorized to read raw values"

A data quality service may be authorized to **evaluate** a sensitive field, while dashboard viewers only need:

~~~text
rule: EMAIL_FORMAT_VALID
scope: tenant A, daily partition
evaluated: 20,000 eligible business IDs
invalid: 37 distinct business IDs
coverage: COMPLETE
sample: 5 error cases with safe references
status: FAIL
~~~

Viewers do not need actual `customer_email` values. When parser debugging inside a protected boundary genuinely requires raw context, an authorized investigator accesses **raw evidence through a dedicated workflow** that is audited, time-bounded, purpose-locked, and field-restricted. Those privileges never propagate automatically to dashboard consumers or on-call recipients.

### 1.3. Protection must not blind quality controls

Three wrong behaviors:

- **Over-exposing:** logging full raw rows for debugging convenience.
- **Over-redacting:** stripping source snapshots, rules, error codes, or expected/observed counts until no evidence remains.
- **Distorting measurements:** dropping sensitive records from denominators while still reporting 100% quality.

The sound design separates:

\[
\text{Protected raw evidence}
\;\longrightarrow\;
\text{Authorized measurement}
\;\longrightarrow\;
\text{Purpose-limited safe outputs}.
\]

We protect **sensitive values** and usage rights while preserving **safe, reproducible technical context**.

## 2. Terminology, threat model, and trust boundaries

### 2.1. Categories of information that may require protection

| Category | Examples | Risk |
| --- | --- | --- |
| **Direct identifiers** | Full name, email, phone number, street address, personal ID. | Direct individual identification; unauthorized access. |
| **Indirect / quasi-identifiers** | Exact age, location, date/device combination, postal code, rare attribute combos. | Re-identification via linkage. |
| **Context-sensitive financial data** | Account number, internal transaction ID, amount/currency, reconciliation records. | Exposure of financial status and behavior. |
| **Policy-heightened sensitive data** | Health data, biometrics, minors' records, or strictly restricted content. | High impact and specialized handling restrictions. |
| **Secrets / credentials** | Passwords, access/refresh tokens, API keys, private keys, session cookies. | Account/system takeover; must be blocked from all logs. |
| **Sensitive metadata** | Tenant names, asset lineage, internal URLs, source paths, lookup keys, access patterns. | Reveals internal topology or aids re-identification. |
| **Inferred attributes** | Fraud scores, health flags, risk segments, combinations of rule outcomes. | Reveals inferred traits even when raw fields are masked. |

"No person names" **does not equal anonymous**. A stable token linking thousands of events for the same individual remains **pseudonymous data** requiring protection.

### 2.2. Field-level *and* context-aware data classification

A sample policy defines:

~~~text
PUBLIC                 approved for broad publication
INTERNAL               restricted to approved organization/groups
CONFIDENTIAL           restricted by role + purpose
RESTRICTED_PERSONAL    identifiers or sensitive personal attributes
SECRET                 credentials, cryptographic secrets
UNKNOWN                unclassified -> deny export by default
~~~

This tier list is an educational example, not a binding legal taxonomy. Each source field needs:

~~~text
asset_id / field_path / schema_version
classification / business_owner / steward
allowed_purposes / allowed_processing
approved_diagnostic_projection
allowed_sinks / masking_strategy
retention_class / region/tenant constraints
effective_from / effective_to
classification_reviewed_at / policy_version
~~~

Classification must cover **nested payloads**, dynamic map keys, arrays, JSON, new CDC columns, and **derived fields**. If a schema evolution adds `credentials.access_token`, `row.toString()` must never dump it to logs just because it wasn't on a denylist yet.

### 2.3. Threat actors and trust boundaries

Consider:

- Developers/analysts permitted to read logs without access to raw PII.
- Recipients of pagers, chat channels, support tickets, or email digests.
- Over-privileged service accounts.
- Integrated observability, analytics, or external SaaS vendors.
- Users filtering dashboards by tenant or small cohorts to infer individual records.
- Access to backups, exports, or caches outside primary retention workflows.
- Humans pasting raw samples into AI prompts, debug tools, or shared docs.

**Primary trust boundaries:**

~~~text
PROTECTED DATA PLANE:
  raw source, quarantine payloads,
  restricted evidence vault

MEASUREMENT/CONTROL PLANE:
  rule execution, scalar metrics, sanitized case refs,
  policy decisions and audit

CONSUMER/OBSERVABILITY PLANE:
  dashboards, alerts, logs, tracing,
  tickets, email, BI exports
~~~

Crossing into a wider-audience plane requires an **approved projection transform**, never an ad-hoc `SELECT columns` chosen by a query author.

### 2.4. Five defensive objectives

1. **Minimize:** collect, surface, and retain only what is necessary.
2. **Segregate:** store raw values separately from operational/observability outputs with distinct permissions.
3. **Authorize:** enforce identity, tenant, purpose, role, and expiry checks with default deny.
4. **Verify:** test against leaks, inspect real logs/exports, and audit permissions and coverage.
5. **Expire:** delete or de-privilege per retention/erasure policies, covering caches and derived artifacts where applicable.

Encryption **at rest** alone fails these goals if raw values still flow straight to log recipients.

## 3. How masking and protection techniques differ

### 3.1. Do not call everything "anonymization"

| Technique | Effect | Original recoverable? | Limitation |
| --- | --- | --- | --- |
| **Redaction** | Removes the entire value from output. | No from output; raw vault may still retain it. | Loses debug detail unless paired with protected case refs. |
| **Masking** | Shows partial data, e.g., type/length or approved characters. | Inferable when domain is small. | Not anonymous; never expose suffixes by default. |
| **Generalization** | Replaces exact age with bands or coordinates with regions. | Usually not from one output alone. | Small groups or attribute combinations still re-identify. |
| **Pseudonymization** | Replaces ID with a linkable alias. | Yes via mapping/key/inference. | Still requires ACLs, retention, and purpose limits. |
| **Tokenization** | Swaps value for a token backed by a vault. | Yes with vault access/detokenize rights. | Stable tokens still pose linkability risk. |
| **Keyed HMAC** | Secret-keyed MAC for matching/linking within an approved scope. | No direct reversal. | Not self-anonymizing; key, scope, and linkability still govern risk. |
| **Encryption** | Protects confidentiality in storage/transit. | Yes with decryption key. | Authorized readers still see plaintext; logs can leak it. |
| **Anonymization** | Renders subjects unidentifiable under applicable risk/legal criteria. | Not reasonably reversible under the assessment model. | Context-dependent assessment outcome, not merely running SHA-256. |

### 3.2. Why plain SHA-256 of emails or phones is insufficient

Emails, phone numbers, and ID lists have **guessable candidate spaces**. Attackers can hash candidate inputs and compare digests—especially when the same unsalted digest spans multiple reports. Unsalted hashes also enable cross-dataset joins. Even a public salt blocks precomputed rainbow tables yet **does not stop** dictionary guessing over low-entropy inputs.

When cross-case linkage is required without displaying raw values:

- Prefer **opaque random case IDs** scoped to the RCA/DQ vault, with mappings governed by the evidence service.
- When deterministic linking is genuinely needed, use **HMAC backed by secrets in KMS/secret manager**, with domain/tenant/purpose separation and key versioning.
- Never share one pseudonym across unrelated services, tenants, or log sinks.
- Never log HMAC keys or raw inputs, and avoid storing widely linkable tokens indefinitely.
- Where privacy demands non-linkability, emit random per-incident tokens instead of person-stable identifiers.

### 3.3. HMAC does not replace access control

An HMAC hides raw `account_number` from log readers, yet anyone monitoring multiple incidents still observes recurring tokens, counts, timing, and cadence. In some contexts that reveals sensitive behavior. Limiting **token purpose and lifespan** matters as much as guarding the key.

### 3.4. Allowlist redaction beats denylist regex

A **denylist** catches only known field names; it easily misses nested attributes, aliases, case variations, query strings, serialized exceptions, or newly introduced keys.

An **allowlist** builds messages strictly from approved fields:

~~~text
ALLOWED:
  incident_id, rule_id, rule_version, dimension,
  source_class, business_period,
  snapshot_ref, measurement_state,
  error_code, aggregate_count, safe_evidence_ref

DENIED by default:
  raw_row, source_payload, email, account, phone,
  address, auth_token, secret, arbitrary JSON metadata
~~~

Even "ALLOWED" fields require checks for **tenant scope, URI/ref sanitization, max length, type, URL/query-string safety, and value provenance**. For instance, `error_code` must come strictly from an application-defined enum—never raw exception text.

## 4. Architecture separating bad records, metrics, and evidence

~~~mermaid
flowchart TD
    P[Producer + manifest] --> R[Protected raw snapshots]
    R --> V[Authorized DQ validators]
    V --> O[Typed measurement result]
    V --> Q[Restricted quarantine / evidence vault]
    O --> S[Sanitization + policy gate]
    Q --> S
    C[Classification + purpose + tenant policy] --> S
    S --> G{Approved for sink + audience?}
    G -->|Yes| A[Safe aggregate report]
    G -->|Yes| L[Structured safe logs / alerts]
    G -->|Yes| E[Opaque case references]
    G -->|Unknown/No| H[Hold / redact / deny]
    E --> I[Audited investigation request]
    I --> J{Authorized access by purpose?}
    J -->|Yes| K[Time-bound protected evidence view]
    J -->|No| H
    A --> D[Dashboard]
    L --> N[Pager / ticket / monitoring]
~~~

**Key architectural points:**

- Validators read raw fields inside an **approved trusted processing boundary**, emitting only **typed results + safe evidence refs**.
- Quarantine is not an open "everyone can inspect for debugging" bucket; it is protected storage with strict ACLs and retention.
- Sanitization executes **before serialization, transport, or log sinks**—never mask only in UI CSS while APIs return raw payloads.
- Evidence URLs/refs must be opaque identifiers, **never embedding raw keys in paths/queries** and never acting as bearer credentials.
- Policies fail closed when `classification=UNKNOWN`, owner/purpose is missing, or the sink is unapproved.
- Evidence reads check authorization at access time rather than inheriting the incident creator's privileges.

## 5. Case study: invalid emails in payments

A synthetic `payment_events` system records:

~~~text
required tenant = A
source = CHECKOUT
business_date = 2026-12-09
manifest state = COMPLETE
expected current logical events = 20,000
observed current logical events = 20,000
invalid email-format rule findings = 37
sample request = 5 cases
sink = shared DQ dashboard + on-call alert
~~~

These figures hold only with an authoritative source manifest, exact **grain**, `COMPLETE` rule execution, and clear email applicability rules. If email is optional or suppressed, denominators must follow policy rather than counting every event blindly.

### 5.1. Anti-patterns to avoid

~~~java
// DO NOT: raw event may contain PII or newly added secrets.
logger.error("Invalid payment row: {}", paymentRow);

// DO NOT: exception messages may embed deserialized inputs.
logger.error("Failed parsing payload", exception);

// DO NOT: export raw email and account values into reports.
exportCsv("SELECT * FROM invalid_payments");
~~~

Beyond `email`, `toString()` or stack traces can leak API tokens, HTTP headers, full URLs, interpolated SQL literals, JSON bodies, or DB driver diagnostics.

### 5.2. Well-designed safe outputs

~~~text
measurement:
  rule_id=EMAIL_FORMAT_VALID
  rule_version=3
  dimension=VALIDITY
  scope_ref=scope-20261209-A-checkout
  expected_eligible=20000
  completed_evaluations=20000
  invalid_distinct_keys=37
  measurement_state=COMPLETE
  outcome=FAIL

safe_sample:
  case_ref=dqcase_f8e3... (opaque, random)
  error_code=INVALID_EMAIL_FORMAT
  field_class=RESTRICTED_PERSONAL
  observed_value=[REDACTED]
  length_bucket=MEDIUM (only if policy approved)
  source_snapshot_ref=protected-snap-ref

safe_log:
  incident_ref=inc_...
  rule_id=EMAIL_FORMAT_VALID
  error_code=INVALID_EMAIL_FORMAT
  affected_count=37
  evidence_ref=evidence_...
~~~

Even `length_bucket` is not universally safe: in single-customer tenants or rare-error cohorts, length hints can narrow identities. The **default** is dropping both raw values and derived attributes without explicit justification and approval.

### 5.3. Mapping to the six DQ dimensions

| Dimension | Safe metric/report | Raw sample risk |
| --- | --- | --- |
| **Completeness** | Missing expected IDs, coverage, field-null counts. | Do not dump full absent rows; keys themselves may identify subjects. |
| **Validity** | Error codes by type/field, invalid rates. | Omit observed email, phone, and account strings from reports. |
| **Accuracy** | Count of keys failing amount match vs FINAL ledger, threshold. | Do not publish balances, account numbers, or raw ledger payloads. |
| **Consistency** | Orphan counts, source/reference scope mismatches. | Parent/child IDs or join keys can expose customer relationships. |
| **Uniqueness** | Distinct duplicate business operations, retry counts. | Duplicate identifiers can reveal financial behaviors. |
| **Timeliness** | Delay buckets, source readiness, business deadlines. | Timestamp/location combinations can enable re-identification. |

DQ checks must still evaluate **all eligible source records per contract**; only **outputs to unauthorized viewers** redact or aggregate fields. Never achieve privacy by stripping sensitive records from denominators so completeness or accuracy looks falsely healthy.

## 6. Data classification and purpose-based policy

### 6.1. Classification looks beyond column names

Generic names like `id`, `value`, `key`, `metadata`, or `payload` can conceal:

~~~text
customer_id                    indirect personal identifier
transaction_ref                traceable to transaction records
device.fingerprint             persistent device identifier
extra_fields["contact"]        personal data in dynamic maps
request.headers.authorization  credential, SECRET
fraud_model.explanation        sensitive inferred risk trait
source_path                    may embed email or account strings
exception.message              may embed literal input data
~~~

**Classification is a versioned contract** sourced from a schema registry or data catalog and verified by reviewers. Unregistered fields must never pass downstream serializers as non-sensitive by default.

### 6.2. Purpose binding

A field permitted for **validity checking** is not automatically permitted for **product analytics** or external notifications. Bind permissions to purpose:

| Purpose | Data needed | Store / output |
| --- | --- | --- |
| `DQ_MEASURE` | Raw values inside approved processing boundary to run rules. | Validator only; outputs metrics and verdicts. |
| `DQ_TRIAGE` | Error codes, field class, scope, safe case references. | Sanitized internal UI. |
| `DQ_DEEP_INVESTIGATION` | Specific raw records for a scoped incident. | Evidence vault with approval, audit, and expiry. |
| `BUSINESS_REPORTING` | Aggregates over approved segments and periods. | Dashboards/BI enforcing suppression rules. |
| `ONCALL_NOTIFICATION` | Severity, run ID, rule, impact, safe references. | Pager/chat without raw samples. |
| `MODEL_TRAINING` | Governed features with proper consent/basis. | Never infer permission from `DQ_MEASURE`. |

Never log a field merely because the validator service account can read it. **Technical capability** never substitutes for **purpose-scoped authorization**.

### 6.3. Decision matrix for field × sink

Example:

| Field / category | Protected evidence | Internal DQ sample | Aggregate report | Pager / trace |
| --- | --- | --- | --- | --- |
| Enum `rule_id` | Yes | Yes | Yes | Yes |
| `dimension` | Yes | Yes | Yes | Yes |
| `business_date` | Yes | Yes if scope approved | Aggregatable | Scope alias if sensitive |
| `customer_email` | Authorized raw only | **No** | No | No |
| `account_number` | Authorized raw only | **No** | No | No |
| `auth_token` | Do not retain; secret hygiene | No | No | No |
| Random `case_ref` | Yes | Yes | Not necessarily | Approved opaque ref only |
| `invalid_count` | Yes | Yes | Above threshold | If scale/policy allows |
| Allowlisted `error_code` | Yes | Yes | Yes | Yes |
| `raw_error_message` | Protected vault only if strictly needed and governed | No | No | No |
| Stable `pseudonym` | Only if purpose/ACL permit | No by default | No | No |

Notably, **access tokens and passwords** should not even be copied into protected evidence unless strictly justified; record `credential_present=true`, assess authorized leak scope, and revoke/rotate exposed secrets immediately.

### 6.4. Empty or malformed checks on sensitive fields

A `phone_required` rule only counts `NULL/blank`; it never needs to log populated phone numbers. An email-format check validates syntax yet emits only `INVALID_EMAIL_FORMAT` or an enum subcode like `MISSING_AT_SIGN`, **never the raw address**.

Similarly, an account validity check should not expose `last4` by default: four trailing digits combined with timestamp and merchant can serve as a quasi-identifier.

### 6.5. Coverage across schemas, rules, and fields

A sound policy verifies that every item below carries explicit classification and sink rules:

~~~text
source schema fields
derived fields / nested JSON paths
error samples
report dimensions
log attributes / exception handlers
data exports / caches
~~~

Fields arriving via schema evolution without an approved classification resolve to **UNKNOWN**. Ban dynamic log tags such as `tags[fieldName]=rawValue` that circumvent allowlists.

## 7. Designing safe error sampling (*safe error sampling*)

### 7.1. What questions should an error sample answer?

An analyst diagnosing `INVALID_EMAIL_FORMAT` needs to know:

- Applied rule/version and **eligible population**.
- Safe failure category (missing separator, disallowed encoding, type mismatch).
- Tenant/source/period scope and source snapshot.
- Count of affected **distinct business IDs**, missing/extra/unknown metrics.
- Parser/validator state, pipeline stage, and quarantine outcome.
- **Opaque case reference** for authorized deeper lookup.

Analysts **rarely need** raw email strings upfront. For genuinely ambiguous edge cases, grant time-bounded **JIT approval** inside the protected evidence vault—never dump raw fields into shared BI tables.

### 7.2. Sampling strategies

| Strategy | Best fit | Security / accuracy caveat |
| --- | --- | --- |
| First N errors | Quick triage inside a batch. | Partition-dependent order; biased; omit raw columns. |
| Reservoir sampling | Bounding memory over streaming defects. | Requires snapshot/window and RNG; sample != denominator. |
| Stratified sampling | Ensuring representation across `error_code/source/field`. | Small strata heighten re-identification risk; enforce min-group size. |
| Deterministic HMAC sample | Reconciling consistency across runs within an approved scope. | Stable linkability requires key, scope, and purpose controls. |
| Synthetic / minimized reproducer | Debugging parser/transform without real subjects. | Preserve defect shape without realistic fake secrets. |
| Targeted evidence lookup | Investigating critical authorized cases. | Restricted strictly to audited, time-bounded vault access. |

**Sample `N=5` does not mean `invalid_count=5`.** Always publish `total_invalid_distinct_keys=37`, `sampling_method`, `sample_size=5`, `population/eligible count`, and `snapshot` so consumers never confuse a sample budget with true population impact.

### 7.3. Two-tier sample representation

~~~text
Protected case:
  opaque_case_id
  source_snapshot_id
  source_business_key (restricted)
  raw_payload_ref (restricted vault)
  policy_version / created_at / expires_at

Shareable sample:
  opaque_case_id (approved alias)
  rule_id / error_code / dimension
  field_class
  source_scope_alias / period bucket
  observed_value = REDACTED
  measurement_evidence_ref
  no raw identifiers or secrets
~~~

Protected case IDs can map to short-lived dashboard aliases to curb long-term cross-correlation. **Opaque references are not bearer tokens:** holding an ID confers zero read privilege without runtime authorization.

### 7.4. Choosing informative safe substitutes

Suppose a rule catches:

~~~text
error_code = INVALID_DATE
expected_type = ISO_DATE
observed_type = STRING
parse_failure_category = OUT_OF_RANGE
raw_value = [REDACTED]
~~~

`OUT_OF_RANGE` typically gives engineers enough signal to fix parsers or source contracts without exposing birthdates. If even revealing `INVALID_DATE` in a rare group compromises privacy, apply **aggregation or suppression**.

### 7.5. Avoiding leaks via sample ordering and physical offsets

Sorting by `ORDER BY email`, `ORDER BY account_number`, or taking the first N sorted by identifying IDs leaks order information even when values are masked. Avoid surfacing `row_number`, `file_path`, or Kafka offsets if recipients can cross-reference external schedules. Retain physical receipt metadata inside the protected evidence service.

### 7.6. When a source delivers zero rows

For an expected source with zero observed rows:

~~~text
expected source scope: required
manifest state: MISSING
observed records: 0
sample rows: 0
measurement: PENDING/UNKNOWN or CHECK_ERROR/UNKNOWN
report: "SOURCE_NOT_READY"
~~~

**Empty error samples must never be misread as clean data.** Maintain an independent source registry so absent sources trigger alerts despite 0 sample rows. When an authoritative manifest marks `COMPLETE` with `expected=0, actual=0`, classify `COMPLETE_ZERO` explicitly and treat `0/0` as `N/A`.

## 8. Safe DQ reporting: aggregation, suppression, and inference defense

### 8.1. A safe report still tells the truth

Example:

~~~text
Asset: payment_events
Rule: EMAIL_FORMAT_VALID
Tenant scope: A (authorized viewer)
Business period: 2026-12-09
Expected current logical events: 20,000
Evaluated eligible events: 20,000
Invalid distinct business IDs: 37
Measurement state: COMPLETE
Outcome: FAIL
Coverage: 100%
Sample access: restricted evidence workflow
~~~

Never print the 37 emails. If a restricted audience must not even learn that **tenant A has 37 defective events** (due to small scale or sensitive rules), suppress or generalize the display metric per audience policy—**never rewrite the underlying metric to 0** in the protected store.

### 8.2. Small-cell thresholds alone do not solve inference risk

Suppressing counts below $k$ reduces single-cell exposure, yet remains vulnerable to:

- Overlapping reports differing by a single filter (*differencing attack*).
- Viewers knowing overall population totals plus all but one subgroup.
- Groups sized $\ge k$ where every member shares the sensitive condition (*homogeneity*).
- External auxiliary datasets held by readers.
- Unconstrained interactive filtering and exports allowing repeated set subtraction.

A threshold like `k=5` in this lab illustrates **small-group display policy**—it is **not an anonymization guarantee** and must not be blindly copied to production. High-risk contexts require broader cohorts, query budgets, differencing checks, disclosure reviews, or approved statistical privacy mechanisms.

### 8.3. Right vs wrong suppression

**Wrong:**

~~~text
actual_invalid_count=2
dashboard_invalid_count=0  (false)
~~~

**Right in restricted output:**

~~~text
display_count = SUPPRESSED_SMALL_GROUP
underlying_measurement_ref = protected_ref
policy_id = AGGREGATE_DISCLOSURE_V2
audience = INTERNAL_ANALYST
not_a_zero = true
~~~

Critical incident alerting must evaluate **true protected measurements**, never suppressed display values.

### 8.4. Choosing safe dashboard dimensions

A data platform dashboard can safely group by:

~~~text
dimension
rule_id
source_category
business_period
severity
measurement_state
~~~

Be cautious with:

~~~text
customer_id / hashed_email
exact GPS cell
precise birth date
exact transaction timestamp
merchant name of single customer
free-text error reason
~~~

Reject requests to push raw IDs into Prometheus/Grafana metric labels "to clean up later"—high-cardinality labels inflate cost and replicate sensitive identifiers across telemetry stores.

### 8.5. Exports create a new sink

A dashboard enforcing row-level masking in UI that allows **CSV download** of full backend rows is a breach. Enforce disclosure and projection policies at the **API and query service**, not the frontend. Every export must govern:

~~~text
who / role / purpose
tenant/asset scope
projection and small-group policy
approved destinations
watermark or expiry if applicable
export tracking + revocation/retention workflow
~~~

Shared screenshots and PDFs also persist outside platform control; updating a dashboard never recalls previously exported copies.

## 9. Logs, tracing, and alerts: keeping telemetry tightly controlled

### 9.1. Schema-enforced structured logging

A compliant log event:

~~~json
{
  "eventType": "DQ_RULE_RESULT",
  "incidentRef": "inc_demo_001",
  "ruleId": "EMAIL_FORMAT_VALID",
  "ruleVersion": "3",
  "dimension": "VALIDITY",
  "scopeAlias": "scope_demo_001",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "invalidDistinctKeys": 37,
  "evidenceRef": "evid_demo_001"
}
~~~

No email, account number, raw row, bearer token, interpolated SQL parameter, or arbitrary user text appears. `scopeAlias` here is synthetic; production must validate opaque references and recipient authorization.

### 9.2. Exception handling

Parser failures legitimately need:

~~~text
exception class
sanitized error category
component/job id from allowlist
snapshot/evaluation id
retryability classification
observability correlation ID
~~~

Avoid dumping into wide-access sinks:

~~~text
exception.getMessage()
exception.getCause().toString()
serialization of input object
HTTP query/body/headers
SQL statement with interpolated data
stacktrace from untrusted third-party library
~~~

These routinely carry raw sensitive values. Emit **typed error codes** to shared logs, keeping deeper diagnostics restricted only after content review. Audit APM SDK auto-capture settings too: **clean app logs fail** if distributed tracers still capture HTTP bodies or SQL binds.

### 9.3. Three rules for correlation IDs

1. Use **random opaque IDs** to correlate logs across a run or incident—never embed real `customer_id` or `transaction_id`.
2. Omit identifiers and secrets from URL query parameters and paths logged by proxies or access logs.
3. Enforce authorization at lookup time in a dedicated service; holding a correlation token never authorizes detokenization.

### 9.4. Log completeness protects observability

Redacting raw values must never strip:

~~~text
measurement_state
rule_id / version
source readiness state
expected vs completed evaluations
checker error classification
pipeline health
release decision / gate result
~~~

A dashboard showing `0 invalid rows` because checkers stopped must flag **`MISSING_RESULT`** or `CHECK_ERROR`. Monitor log-pipeline delivery and retention too, flagging **observability gaps** when telemetry drops.

### 9.5. Broadcast alerts to shared channels

Alert template:

~~~text
Severity: HIGH
Data asset: payment_events (approved alias)
Scope: business period 2026-12-09
Finding: EMAIL_FORMAT_VALID failed
Measurement: COMPLETE / FAIL
Affected distinct keys: 37 (if permitted)
Release: HOLD for specified product, or policy action
Owner: data-quality on-call
Evidence: restricted secure case reference
~~~

Never attach 37 raw emails, personal IDs, full screenshots, or CSV dumps. If channel recipients lack clearance for exact counts, send **severity and a privacy-approved summary**, keeping exact counts on role-restricted dashboards.

## 10. PostgreSQL: data classification catalog and sink policies

SQL examples target **PostgreSQL 14+** inside an **isolated test database** using `TEMP TABLE`s; execute sequentially within one session. Never run fixtures containing raw or synthetic PII into production schemas or logs. This SQL **illustrates mechanisms**—production requires signed/approved catalogs, RBAC/ABAC or RLS, audited `SECURITY DEFINER` APIs, encryption, auditing, and application-tier isolation.

### 10.1. Policy table by schema version, field, and purpose

~~~sql
CREATE TEMP TABLE dq_field_policy (
    asset_id TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    field_path TEXT NOT NULL,
    classification TEXT NOT NULL CHECK (
        classification IN (
            'PUBLIC','INTERNAL','CONFIDENTIAL',
            'RESTRICTED_PERSONAL','SECRET','UNKNOWN'
        )
    ),
    allow_shared_sample BOOLEAN NOT NULL DEFAULT FALSE,
    allow_aggregate_report BOOLEAN NOT NULL DEFAULT FALSE,
    allow_shared_log BOOLEAN NOT NULL DEFAULT FALSE,
    privacy_owner TEXT NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL,
    policy_version TEXT NOT NULL,
    PRIMARY KEY (asset_id,schema_version,field_path),
    CHECK (
      NOT (
        classification IN (
          'RESTRICTED_PERSONAL','SECRET','UNKNOWN'
        )
        AND (
          allow_shared_sample
          OR allow_aggregate_report
          OR allow_shared_log
        )
      )
    )
);

INSERT INTO dq_field_policy VALUES
 ('payment_events','s3','customer_email',
  'RESTRICTED_PERSONAL',FALSE,FALSE,FALSE,
  'privacy-steward',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3'),
 ('payment_events','s3','account_number',
  'RESTRICTED_PERSONAL',FALSE,FALSE,FALSE,
  'privacy-steward',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3'),
 ('payment_events','s3','credentials.token',
  'SECRET',FALSE,FALSE,FALSE,
  'security-owner',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3'),
 ('payment_events','s3','dq_error_code',
  'INTERNAL',TRUE,TRUE,TRUE,
  'dq-steward',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3'),
 ('payment_events','s3','dq_rule_id',
  'INTERNAL',TRUE,TRUE,TRUE,
  'dq-steward',
  TIMESTAMPTZ '2026-12-08T00:00:00Z','privacy-v3');
~~~

**Limitation:** the table `CHECK` validates **registered** rows only; it cannot block a brand-new unregistered field unless compared against an independent inventory. Setting `allow_aggregate_report=FALSE` on a raw field does not forbid publishing **privacy-reviewed derived violation counts**—aggregate metrics carry their own classification governed by audience and cohort rules.

### 10.2. Reconciling expected schemas to catch unclassified fields

~~~sql
WITH expected_fields(
    asset_id,schema_version,field_path
) AS (
    VALUES
      ('payment_events','s3','customer_email'),
      ('payment_events','s3','account_number'),
      ('payment_events','s3','credentials.token'),
      ('payment_events','s3','dq_error_code'),
      ('payment_events','s3','dq_rule_id'),
      ('payment_events','s3','device.fingerprint')
)
SELECT
    e.asset_id,e.schema_version,e.field_path,
    COALESCE(p.classification,'UNKNOWN')
       AS effective_classification,
    CASE
      WHEN p.field_path IS NULL
        THEN 'MISSING_POLICY_DENY'
      WHEN p.classification='UNKNOWN'
        THEN 'UNCLASSIFIED_DENY'
      ELSE 'REVIEWED_POLICY_PRESENT'
    END AS policy_state
FROM expected_fields AS e
LEFT JOIN dq_field_policy AS p
  ON p.asset_id=e.asset_id
 AND p.schema_version=e.schema_version
 AND p.field_path=e.field_path
ORDER BY e.field_path;
~~~

Expected: `device.fingerprint` -> `MISSING_POLICY_DENY`. Never auto-emit unclassified fields; deployment and export gates must block projections containing unapproved fields. When schema evolves `s3 -> s4`, s3 policies **do not automatically transfer** to s4 without verified compatibility rules.

### 10.3. Checking log-sink allowlists

~~~sql
WITH candidate_log_fields(
    asset_id,schema_version,field_path
) AS (
    VALUES
      ('payment_events','s3','dq_rule_id'),
      ('payment_events','s3','dq_error_code'),
      ('payment_events','s3','customer_email'),
      ('payment_events','s3','credentials.token'),
      ('payment_events','s3','device.fingerprint')
)
SELECT
    c.field_path,
    CASE
      WHEN p.field_path IS NULL
        THEN 'DENY_UNKNOWN_FIELD'
      WHEN p.allow_shared_log
        THEN 'ALLOW_WITH_CONTEXT_REVIEW'
      ELSE 'DENY_BY_POLICY'
    END AS log_decision
FROM candidate_log_fields AS c
LEFT JOIN dq_field_policy AS p
  ON p.asset_id=c.asset_id
 AND p.schema_version=c.schema_version
 AND p.field_path=c.field_path;
~~~

Expected: only `dq_rule_id` and `dq_error_code` proceed to further checks. `ALLOW_WITH_CONTEXT_REVIEW` **is not blanket permission**: still enforce tenant, purpose, audience, max length, provenance, and enum guarantees on `error_code` so no user text slips through.

### 10.4. Measuring policy coverage with the exact denominator

~~~sql
WITH expected_fields(
    field_path
) AS (
    VALUES ('customer_email'),
           ('account_number'),
           ('credentials.token'),
           ('dq_rule_id'),
           ('dq_error_code'),
           ('device.fingerprint')
)
SELECT
    COUNT(*) AS expected_fields,
    COUNT(p.field_path) AS classified_fields,
    COUNT(*) - COUNT(p.field_path)
        AS missing_policy_fields,
    ROUND(
      COUNT(p.field_path)::NUMERIC * 100
      / NULLIF(COUNT(*),0),2
    ) AS classification_coverage_pct
FROM expected_fields AS e
LEFT JOIN dq_field_policy AS p
  ON p.asset_id='payment_events'
 AND p.schema_version='s3'
 AND p.field_path=e.field_path;
~~~

Expected: **5/6 ≈ 83.33%**. This is **field registration coverage**, never "83.33% of personal data is safe"—a single unclassified field can pose severe exposure. Before allowing shared samples or logs, the gate requires **100% of projected fields** approved under the active schema/version/sink; missing one field triggers denial.

## 11. PostgreSQL: separating raw cases from sanitized views

### 11.1. Synthetic table inside the protected boundary

Placeholders `DEMO_INVALID_EMAIL` and `DEMO_ACCOUNT_PLACEHOLDER` are synthetic; the schema illustrates **privilege separation**, never encouraging copying live source PII into temp tables.

~~~sql
CREATE TEMP TABLE dq_raw_demo (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    email_value TEXT,
    account_value TEXT,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,logical_event_id,business_date
    )
);

INSERT INTO dq_raw_demo VALUES
 ('A','CHECKOUT','demo-event-001',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-002',
  DATE '2026-12-09',NULL,
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-003',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-004',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-005',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1'),
 ('A','CHECKOUT','demo-event-006',
  DATE '2026-12-09','DEMO_INVALID_EMAIL',
  'DEMO_ACCOUNT_PLACEHOLDER','RAW-S1');
~~~

**Control point:** raw tables belong strictly to authorized roles. Production must never share one DB connection role across raw storage and public dashboards, nor allow SQL drivers or apps to log `INSERT` bind parameters on failures.

### 11.2. Measurement/finding records without observed values

~~~sql
CREATE TEMP TABLE dq_finding_demo (
    finding_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version INTEGER NOT NULL,
    dimension TEXT NOT NULL,
    error_code TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    case_ref TEXT NOT NULL UNIQUE,
    evidence_ref TEXT NOT NULL,
    FOREIGN KEY (
        tenant_id,source_system,logical_event_id,business_date
    )
    REFERENCES dq_raw_demo(
        tenant_id,source_system,logical_event_id,business_date
    )
);

INSERT INTO dq_finding_demo VALUES
 ('finding-001','A','CHECKOUT','demo-event-001',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','INVALID_EMAIL_FORMAT','RAW-S1',
  'case_demo_001','evid_demo_001'),
 ('finding-002','A','CHECKOUT','demo-event-002',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','MISSING_EMAIL','RAW-S1',
  'case_demo_002','evid_demo_002'),
 ('finding-003','A','CHECKOUT','demo-event-003',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','INVALID_EMAIL_FORMAT','RAW-S1',
  'case_demo_003','evid_demo_003'),
 ('finding-004','A','CHECKOUT','demo-event-004',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','INVALID_EMAIL_FORMAT','RAW-S1',
  'case_demo_004','evid_demo_004'),
 ('finding-005','A','CHECKOUT','demo-event-005',
  DATE '2026-12-09','EMAIL_FORMAT_VALID',3,
  'VALIDITY','INVALID_EMAIL_FORMAT','RAW-S1',
  'case_demo_005','evid_demo_005');
~~~

`logical_event_id` in the findings table remains a restricted join key—never expose it in shared views simply because it lacks raw email text. Production `case_ref` values must be unpredictable opaque IDs; `case_demo_001` is strictly a fixture label.

### 11.3. Sanitized diagnostic projection

~~~sql
CREATE TEMP VIEW dq_safe_case_projection AS
SELECT
    f.case_ref,
    f.rule_id,
    f.rule_version,
    f.dimension,
    f.error_code,
    'REDACTED'::TEXT AS observed_value,
    f.evidence_ref
FROM dq_finding_demo AS f
WHERE f.rule_id='EMAIL_FORMAT_VALID'
  AND f.error_code IN (
    'INVALID_EMAIL_FORMAT','MISSING_EMAIL'
  );

SELECT * FROM dq_safe_case_projection
ORDER BY case_ref
LIMIT 5;
~~~

The view projects only **safe fields**, never selecting `dq_raw_demo.email_value`. Yet **a `TEMP VIEW` is not a security boundary** if callers retain `SELECT` privileges on base tables. Production must enforce **dedicated DB roles**, restricted endpoints/views, zero `SELECT *`, trusted tenant filtering, and viewer audits.

### 11.4. Restricted raw-case lookup outside shared APIs

An authorized investigator submits:

~~~text
input:
  case_ref
  authenticated_requester
  approved_purpose=DO_DEEP_INVESTIGATION
  tenant_scope
  approval_expiry

authorized workflow:
  check identity + purpose + case/tenant policy
  resolve protected logical_event_id
  read only approved raw fields
  record access and reviewer decision

output:
  restricted data channel only;
  never use default shared error log
~~~

Never instruct operators to paste raw evidence into chat or tickets. Once raw evidence passes its lawful retention window, execute deletion/erasure policies and record the resulting technical state rather than quietly keeping off-book copies.

## 12. PostgreSQL: accurate aggregation and small-group protection

### 12.1. Protected metrics vs restricted public summaries

The query illustrates the lab's **disclosure threshold `k=5`**:

~~~sql
WITH per_rule AS (
    SELECT
        f.rule_id,
        f.business_date,
        COUNT(DISTINCT f.logical_event_id)
            AS invalid_distinct_keys,
        COUNT(*) AS findings_count
    FROM dq_finding_demo AS f
    GROUP BY f.rule_id,f.business_date
)
SELECT
    rule_id,business_date,
    CASE
      WHEN invalid_distinct_keys < 5
        THEN NULL
      ELSE invalid_distinct_keys
    END AS approved_display_count,
    CASE
      WHEN invalid_distinct_keys < 5
        THEN 'SUPPRESSED_SMALL_GROUP'
      ELSE 'DISPLAYABLE_PENDING_AUDIENCE_REVIEW'
    END AS disclosure_status
FROM per_rule;
~~~

The fixture yields 5 distinct IDs, clearing the *illustrative threshold*, yet **not proving safety**: the cohort might hold 5 people or carry external metadata exposing individuals. Real reports need population disclosure rules, secondary suppression, query limits, and audience checks. Never leak `findings_count` directly on shared reports where it can reconstruct suppressed values.

### 12.2. Never use sample size as the defect rate

~~~sql
WITH eligible AS (
    SELECT COUNT(DISTINCT logical_event_id)
        AS eligible_events
    FROM dq_raw_demo
    WHERE tenant_id='A'
      AND source_system='CHECKOUT'
      AND business_date=DATE '2026-12-09'
),
invalid AS (
    SELECT COUNT(DISTINCT logical_event_id)
        AS invalid_events
    FROM dq_finding_demo
    WHERE tenant_id='A'
      AND source_system='CHECKOUT'
      AND business_date=DATE '2026-12-09'
      AND rule_id='EMAIL_FORMAT_VALID'
)
SELECT
    e.eligible_events,
    i.invalid_events,
    ROUND(
      i.invalid_events::NUMERIC
      / NULLIF(e.eligible_events,0) * 100,2
    ) AS invalid_pct
FROM eligible AS e CROSS JOIN invalid AS i;
~~~

Expected fixture output: `eligible=6`, `invalid distinct IDs=5`, `invalid_pct=83.33%`. This is a **protected measurement query** over synthetic data; never publish an 83.33% rate over a cohort of 6 externally. On zero population, rate is `NULL/N/A`. Never label incomplete scans `COMPLETE` or treat partial rates as final.

### 12.3. Differencing attacks across reports

Suppose a viewer runs:

~~~text
Report A: tenant A all sources, invalid count=37
Report B: tenant A excluding source X, invalid count=36
Difference = 1 for source X
~~~

Even if source X's cell of `1` is suppressed, subtracting two queries reveals it. Apply suppression at the **query/API layer tracking query history or locking approved cohorts**—not merely `CASE WHEN count < k THEN NULL` inside a single widget. Exact totals, overlapping cohorts, and drill-downs may also need restrictions or approved statistical privacy controls.

### 12.4. Weekly/monthly rollups can still leak

Broader time windows enlarge counts, yet external awareness of a rare event on a given date can still re-identify records. Even `rule_id` names reflecting sensitive topics (e.g., medical conditions, fraud flags) leak context; audit both **metric values and exposed rule labels** for external audiences.

## 13. Java 17+: building allowlist-safe diagnostic events

### 13.1. Never serialize raw input objects

This example uses enums and records so emitted events contain **strictly approved fields**. It illustrates policy design—not a drop-in logging library. Production must also audit deserialization, framework logs, APM SDKs, exception handlers, stdout/stderr, async exporters, and transport layers.

~~~java
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public final class SafeDqDiagnostic {
    private SafeDqDiagnostic() {}

    public enum Dimension {
        COMPLETENESS, VALIDITY, ACCURACY,
        CONSISTENCY, UNIQUENESS, TIMELINESS
    }

    public enum ErrorCode {
        INVALID_EMAIL_FORMAT,
        MISSING_EMAIL,
        MISSING_EXPECTED_SOURCE,
        DUPLICATE_LOGICAL_KEY,
        REFERENCE_UNRESOLVED,
        CHECKER_UNAVAILABLE
    }

    public enum MeasurementState {
        COMPLETE, PENDING, CHECK_ERROR,
        PARTIAL_WITH_CONFIRMED_FAIL
    }

    // Trusted processing boundary; never pass this object
    // into shared loggers or serializers.
    public static final class SensitiveInput {
        private final String email;
        private final String accountNumber;
        private final String authToken;

        public SensitiveInput(
                String email, String accountNumber,
                String authToken) {
            this.email = email;
            this.accountNumber = accountNumber;
            this.authToken = authToken;
        }

        public boolean emailIsBlank() {
            return email == null || email.isBlank();
        }

        @Override
        public String toString() {
            return "SensitiveInput([REDACTED])";
        }
    }

    public record SafeEvent(
            String caseRef,
            String ruleId,
            Dimension dimension,
            ErrorCode errorCode,
            MeasurementState measurementState,
            String scopeAlias,
            String evidenceRef,
            String observedValue) {
        public SafeEvent {
            Objects.requireNonNull(dimension);
            Objects.requireNonNull(errorCode);
            Objects.requireNonNull(measurementState);
            requireSafeOpaqueId(caseRef);
            requireSafeOpaqueId(scopeAlias);
            requireSafeOpaqueId(evidenceRef);
            if (!"EMAIL_FORMAT_VALID".equals(ruleId)
                    && !"SOURCE_KEYSET_COMPLETE".equals(ruleId)) {
                throw new IllegalArgumentException(
                    "Rule ID not in audited allowlist");
            }
            if (!"[REDACTED]".equals(observedValue)) {
                throw new IllegalArgumentException(
                    "Observed value must always be redacted");
            }
        }
    }

    private static final Pattern SAFE_REF =
        Pattern.compile("[A-Za-z0-9_-]{8,80}");

    private static void requireSafeOpaqueId(String value) {
        if (value == null
                || !SAFE_REF.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "Unsafe or missing opaque reference");
        }
    }

    public static SafeEvent createEmailFinding(
            SensitiveInput secretInput,
            ErrorCode classifiedError,
            MeasurementState state,
            String verifiedScopeAlias,
            String evidenceRef) {
        Objects.requireNonNull(secretInput);
        if (classifiedError != ErrorCode.INVALID_EMAIL_FORMAT
                && classifiedError != ErrorCode.MISSING_EMAIL) {
            throw new IllegalArgumentException(
                "Unexpected error code for email rule");
        }
        return new SafeEvent(
            "dqcase_" + UUID.randomUUID()
                .toString().replace("-", ""),
            "EMAIL_FORMAT_VALID",
            Dimension.VALIDITY,
            classifiedError,
            state,
            verifiedScopeAlias,
            evidenceRef,
            "[REDACTED]"
        );
    }
}
~~~

**Properties:**

- `SensitiveInput` never enters the output record, has no public raw getters, and overrides `toString()` to curb accidental dumps—though frameworks using reflection bypass `toString()`, so never pass the object out at all.
- `ErrorCode` is a strict enum, never `exception.getMessage()`.
- `caseRef` is random; `scopeAlias` and `evidenceRef` must originate from **trusted services**, never concatenated from emails, accounts, URLs, or untrusted client strings.
- `SAFE_REF` rejects unsafe characters, yet **cannot verify opacity or authorization**—production requires registered/signed refs and runtime ACL checks.
- `observedValue` enforces the constant `[REDACTED]` without overrides.
- `emailIsBlank()` exposes a boolean verdict without leaking the underlying string.
- `accountNumber` and `authToken` never touch output; in production also minimize secret lifetime in memory and avoid storing credentials altogether when unnecessary.

### 13.2. Demo avoiding raw token logging

~~~java
public final class SafeDqDiagnosticDemo {
    private SafeDqDiagnosticDemo() {}

    public static void main(String[] args) {
        var raw = new SafeDqDiagnostic.SensitiveInput(
            "DEMO_INVALID_EMAIL",
            "DEMO_ACCOUNT_PLACEHOLDER",
            "DEMO_TOKEN_NOT_REAL");

        var safe = SafeDqDiagnostic.createEmailFinding(
            raw,
            SafeDqDiagnostic.ErrorCode.INVALID_EMAIL_FORMAT,
            SafeDqDiagnostic.MeasurementState.COMPLETE,
            "scope_demo_20261209",
            "evid_demo_0001");

        // Only policy-allowlisted events may emit
        // to approved logging sinks.
        System.out.println(safe);

        if (safe.toString().contains("DEMO_TOKEN_NOT_REAL")
                || safe.toString().contains(
                    "DEMO_ACCOUNT_PLACEHOLDER")) {
            throw new AssertionError(
                "Sensitive input leaked into diagnostic event");
        }
    }
}
~~~

This demo uses synthetic placeholders. Production must replace ad-hoc `System.out.println` with policy-enforced structured loggers, sink ACLs, encryption, and retention. A simple string-containment test **cannot prove leak safety** across stack traces, HTTP bodies, or tracing collectors.

### 13.3. Failing closed on schema evolution

If `SensitiveInput` later gains `deviceFingerprint` or `healthIndicator`, `SafeEvent` drops them automatically because it never serializes raw inputs. By contrast, passing arbitrary `Map<String,Object> attributes` lets unreviewed fields leak silently.

For safe extensibility:

~~~text
field added to schema
  -> classification catalog updated/reviewed
  -> approved diagnostics projection versioned
  -> privacy regression tests
  -> release gate checks every projected field
~~~

If any step is missing, return `UNKNOWN_FIELD_POLICY` / hold or suppress the field—never pass literal values through.

## 14. Java 17+: when to use HMAC for case linking

### 14.1. Scope-bounded pseudonyms

Sometimes a legitimate requirement states: "During an approved incident investigation, teams need to tell which findings belong to the same logical entity without seeing its raw ID." When unrelated random case refs prevent correlation, HMAC may be reviewed under approval:

\[
t=\mathrm{HMAC}_{K_{\mathrm{tenant,purpose,version}}}
(\mathrm{domain}\parallel\mathrm{canonical\_identity}).
\]

**HMAC outputs remain sensitive pseudonymous data**—never treat them as anonymous or route them to shared default logs. Constrain scope and retention, rotating keys and domains per tenant and purpose to prevent cross-context linking.

### 14.2. Java HMAC-SHA256 with externally provisioned secret

~~~java
import java.nio.charset.StandardCharsets;
import java.security.InvalidKeyException;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ScopedCasePseudonym {
    private ScopedCasePseudonym() {}

    /**
     * For use only inside an approved protected service.
     * keyBytes must come from a secret manager/KMS;
     * never hard-code or log keys, inputs, or outputs.
     */
    public static String create(
            byte[] keyBytes,
            String approvedDomain,
            String canonicalIdentity)
            throws NoSuchAlgorithmException,
                   InvalidKeyException {
        Objects.requireNonNull(keyBytes);
        if (keyBytes.length < 32
                || approvedDomain == null
                || approvedDomain.isBlank()
                || canonicalIdentity == null
                || canonicalIdentity.isBlank()) {
            throw new IllegalArgumentException(
                "Missing approved pseudonymization context");
        }

        // Domain must be controlled by the service,
        // e.g., from an allowlisted tenant/purpose/key version.
        // Never accept arbitrary strings from public requests.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
            keyBytes, "HmacSHA256"));

        byte[] payload = (
            "DQ_CASE_LINK_V1" + "\u0000"
            + approvedDomain + "\u0000"
            + canonicalIdentity
        ).getBytes(StandardCharsets.UTF_8);

        byte[] result = mac.doFinal(payload);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(result);
    }
}
~~~

**Important:**

1. `keyBytes.length >= 32` is only a structural check—**not proof of entropy**. Generate keys via CSPRNG inside KMS/HSM/secret managers, never client inputs.
2. `approvedDomain` must resolve from trusted tenant/purpose/version metadata rather than user input; domain separation constrains cross-context linking yet **never replaces ACLs**.
3. `canonicalIdentity` requires strict grain and canonicalization versioning; sloppy normalization conflates distinct entities or fractures one entity across multiple tokens.
4. HMAC output is a **linkable pseudonym** needing full protection—exclude from dashboards, pagers, and metric labels.
5. `Mac` instances are not thread-safe across concurrent threads; instantiate per call as shown.
6. Key rotation changes tokens; historical linkage requires an approved rotation/retention plan rather than keeping old keys alive indefinitely.
7. Copies of `SecretKeySpec` and byte arrays linger on the JVM heap; ultra-sensitive workloads require tighter memory/secret lifecycles beyond calling `Arrays.fill()`.
8. HMAC **does not prevent dictionary probing by anyone holding the key**; lock down key access with strict audits.

### 14.3. When HMAC is unnecessary

For 37 email defects in a batch, on-call normally needs **37 counts + 5 random case refs**—not person-linking tokens. Do not add pseudonymization merely because crypto exists; first ask **why linkability is needed and who is authorized to observe it**.

### 14.4. Testing against exception leakage

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

public class SafeDqDiagnosticTest {
    @Test
    void unexpectedCodeMustNotIncludeRawInput() {
        var raw = new SafeDqDiagnostic.SensitiveInput(
            "UNIQUE_DEMO_SECRET_EMAIL",
            "UNIQUE_DEMO_ACCOUNT",
            "UNIQUE_DEMO_AUTH_TOKEN");

        var error = assertThrows(
            IllegalArgumentException.class,
            () -> SafeDqDiagnostic.createEmailFinding(
                raw,
                SafeDqDiagnostic.ErrorCode.CHECKER_UNAVAILABLE,
                SafeDqDiagnostic.MeasurementState.CHECK_ERROR,
                "scope_demo_20261209",
                "evid_demo_0001"));

        for (String sensitive : List.of(
                "UNIQUE_DEMO_SECRET_EMAIL",
                "UNIQUE_DEMO_ACCOUNT",
                "UNIQUE_DEMO_AUTH_TOKEN")) {
            assertFalse(
                error.toString().contains(sensitive));
            assertFalse(
                raw.toString().contains(sensitive));
        }
    }
}
~~~

This is a **minimal unit check**, not privacy certification. Run integration tests capturing real payloads sent to loggers, tracing exporters, HTTP endpoints, queues, support tickets, and export files, checking sink retention and verifying test counts executed are nonzero. JUnit 5 runs only with test dependencies configured.

## 15. Authorization and evidence access workflows

### 15.1. Roles vs data permissions

| Role | Typical permissions | Prohibited unilateral actions |
| --- | --- | --- |
| DQ validator service | Measure authorized source data, record verdicts. | Emit raw payloads to logs or shared reports. |
| DQ on-call | View metrics, error codes, statuses, safe refs. | Read real emails/accounts by default. |
| Data steward | Approve policies, completeness rules, quality context. | Read across all tenants or inspect raw values arbitrarily. |
| Authorized investigator | View scoped raw fields/cases for an approved incident. | Bulk exports or secondary reuse. |
| Consumer / business owner | View quality statuses, impact, and authorized product outputs. | Inspect personal data outside business purpose. |
| Security / privacy reviewer | Audit controls, access logs, and privacy incidents. | Repurpose evidence for unrelated use. |
| Reporting service | Serve disclosure-checked aggregates. | Query raw or quarantine storage freely. |
| Log platform operator | Manage log pipelines and retention. | Access plaintext secrets or bypass controls. |

**RBAC** answers "which role does the caller hold?"; **ABAC/purpose controls** answer "which tenant, incident, TTL, and fields are permitted right now?" Never rely solely on internal IPs or a blanket `admin=true` flag.

### 15.2. Just-in-time evidence access

A raw-sample investigation request records:

~~~text
request_id / case_ref
requester_identity / verified_role
purpose = DQ_DEEP_INVESTIGATION
incident_id / approved business scope
requested fields / requested tenant
reason / risk / approver
valid_from / expires_at
decision (APPROVED/DENIED)
accessed_at / result_field_count / audit_ref
~~~

Workflow:

1. Requester sees a **safe case ref** without knowing raw business keys.
2. Evidence service validates identity, case ownership, tenant, purpose, approval, and expiry.
3. Return only **approved columns and rows**, restricting session download, copy, or export per policy.
4. Audit **who viewed what, when, and why** without copying raw sensitive values into the audit event.
5. Revoke on expiry or incident closure—an approved link must never confer permanent access.

**UI controls cannot guarantee prevention of screenshots or manual copying**; combine training, least privilege, data minimization, logging, policy, and source/copy controls.

### 15.3. Multi-tenant boundaries

Do not rely merely on `WHERE tenant_id='A'` in dashboards; verify tenant ownership inside **the authorization context** and case mappings. If a tenant A user submits a valid tenant B `case_ref`, return **DENIED** even if the record exists.

When views join source and reference tables spanning tenants, **join keys must include tenant/source/business scope**, avoiding bare `customer_id` joins if IDs are only unique per tenant. Avoid error responses leaking existence such as "case exists but access denied" when existence itself is sensitive.

### 15.4. Permission drift

Permissions shift after a log or alert fires. Someone authorized last week who transferred teams must lose raw evidence access immediately even with an old URL. Enforce at read time:

~~~text
authorization checked at read time
approval still valid and purpose unchanged
tenant and field scope still permitted
policy version not revoked
export/access incident trace maintained
~~~

Never trust claims embedded inside case refs or client caches without runtime revalidation.

## 16. Encryption, key management, and secret hygiene

### 16.1. Where encryption helps

| Boundary | Control |
| --- | --- |
| Raw and evidence store | Policy-compliant encryption at rest, key isolation, access audits. |
| Validator <-> evidence service | Authenticated encryption in transit and service identity verification. |
| Log/metrics queues | Omit raw data entirely; still enforce transport encryption and ACLs. |
| Object backups/exports | Encryption, separate permissions, retention/expiry, and inventory tracking. |
| Investigation sessions | Time-bounded access, least privilege, and device/session controls. |

Encryption **cannot** protect a raw-PII CSV once sent to an unauthorized recipient who also receives keys or decryption rights. Data minimization comes first.

### 16.2. Key rotation and pseudonymization

A key-rotation policy tracks:

~~~text
key_id / key_version
allowed tenant/purpose/domain
created_at / activated_at / disabled_at
revocation decision
tokens created under each key version
retention and re-identification permission
audit and key access monitoring
~~~

Never leak sensitive key IDs or secret bytes into shared metrics. When rotating or revoking keys, old HMAC tokens stop matching new ones—plan governed historical investigation workflows instead of holding deprecated keys live indefinitely.

### 16.3. Secrets are not "maskable PII"

An `Authorization: Bearer ...`, session cookie, password, private key, or DB credential grants **live access** and should never sit raw for "debugging." Leaked tokens can be abused until revoked; response requires **revoking/rotating secrets, scoping exposure, halting further emission, and auditing access**.

Regex secret scanners help as a **secondary safety net**, never a primary control: custom token formats, base64/URL encoding, and nested JSON routinely evade patterns.

## 17. Data lifecycle, retention, and erasure

### 17.1. Retention by data class, not one global timer

| Artifact | Purpose of retention | Risk |
| --- | --- | --- |
| Protected raw source snapshot | Measurement reproducibility and contract compliance. | Lingering raw PII exposure. |
| Quarantine / evidence payload | Time-bounded investigation and repair. | DLQs silently becoming long-term PII stores. |
| Pseudonym-to-raw mapping | Authorized case lookup. | Cross-source linkage. |
| Sanitized case samples | Short-term triage. | Case refs accumulating linkable metadata. |
| Aggregate DQ results | Trend/SLO history and audits. | Small groups, differencing, sensitive rule names. |
| Application logs / traces | Debugging and operations. | Replication across multiple vendor sinks. |
| Support tickets, emails, exports | Coordination and audit. | Unmanaged external copies difficult to purge. |

No single "30/90/365-day" number fits every company or jurisdiction. Retention policies must weigh **purpose, legal/contractual basis, data class, legal holds, incident evidence, and data-subject rights**, enforcing purge/de-identification workflows including backup-restore safeguards.

### 17.2. Deletion goes beyond the source table

Upon a valid erasure or suppression request, track every downstream copy:

~~~text
raw source and accepted tables
quarantine / DLQ / evidence vault
pseudonym mapping and HMAC linkable indexes
cached dashboards / screenshots / exports
log/search indexes / APM vendor / third-party copies
models/features / derived aggregates when applicable
backup/restore and data reappearance controls
~~~

Never claim "deleted everywhere" without a sink inventory and purge confirmations. Backups typically use bounded retention plus suppression lists on restore; where law requires preserving specific evidence, lock access separately. **Keep evidence strictly under valid legal/policy grounds**—never invoke RCA as an excuse to ignore erasure.

### 17.3. Erasure vs DQ reproducibility

What happens when replaying an old snapshot post-erasure? Never treat *bitwise identical replay* as an absolute goal above compliance. Once permissions change, new outputs must obey **current permissions**, which can legitimately differ from historical views. Preserve:

~~~text
original policy and permission-as-of
current permission/suppression policy
redacted immutable incident facts when permitted
versioned recomputation and audit
~~~

**Being able to explain why outputs changed** matters more than resurrecting prohibited raw data.

### 17.4. Legal holds and forensic preservation

Preserving evidence for legal obligations or critical incidents requires:

- Documented basis and authorized approver.
- Explicit field/snapshot scope, isolated storage, and access logs.
- Scheduled review/renewal and expiration process.
- Keeping raw evidence out of public postmortems.
- Privacy/legal resolution whenever holds conflict with erasure requests.

Engineers must never place legal holds unilaterally just to retain convenient test data.

## 18. Data governance in profiling and sampling

### 18.1. Profiling can leak sensitive values via statistics

Profilers often collect:

~~~text
min/max values
top-N frequent values
distinct values / approximate cardinality
null rate / type distribution
histograms / rare outliers
free-text sample
~~~

Fields like `min_value`, `max_value`, and `top_value` can expose **exact sensitive values**—top emails, phone numbers, min/max account numbers, or rare diagnosis codes. Classification policies must govern not only raw columns but also **value-revealing profile statistics**.

### 18.2. Statistics that remain safe without exposing values

For `customer_email`, reporting usually needs only:

~~~text
eligible_count
non_null_count
format_invalid_count
missing_count
type_mismatch_count
checker_error_count
measurement_state
~~~

For drift monitoring, length histograms or domain summaries are acceptable **only if** policy clears privacy risk, cohorts are large enough, and rare domains stay hidden. Never surface top email domains if a small firm or personal domain stands alone.

### 18.3. Period-over-period profiling leaks

Two reports can each look safe in isolation while their **delta** exposes one individual—e.g., 5 records last period and 6 this period inside a sensitive cohort reveals the newly added event. Disclosure reviews must inspect **time-series deltas**, not single snapshots alone.

### 18.4. Outlier vectors in data drift

An exact outlier feature vector can uniquely identify a rare individual. Rather than exporting raw outlier vectors, report:

~~~text
feature_name/category (approved)
drift_metric and threshold
affected_population count
privacy-approved histogram bins
model/feature snapshot refs
anomaly_case_ref in protected vault
~~~

Unchanged drift metrics do not guarantee privacy either: model memorization and training leakage demand separate governance.

## 19. SQL: evidence access, audit, and expiry

### 19.1. Separating access requests from raw evidence

~~~sql
CREATE TEMP TABLE dq_access_requests (
    request_id TEXT PRIMARY KEY,
    case_ref TEXT NOT NULL,
    requester_id TEXT NOT NULL,
    approved_tenant TEXT NOT NULL,
    approved_purpose TEXT NOT NULL CHECK (
      approved_purpose IN ('DQ_DEEP_INVESTIGATION')
    ),
    approval_state TEXT NOT NULL CHECK (
      approval_state IN (
        'PENDING','APPROVED','DENIED','REVOKED'
      )
    ),
    approver_id TEXT,
    approved_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    justification_ref TEXT NOT NULL,
    CHECK (
      approval_state <> 'APPROVED'
      OR (
        approver_id IS NOT NULL
        AND approved_at IS NOT NULL
        AND expires_at > approved_at
      )
    )
);

CREATE TEMP TABLE dq_access_audit (
    audit_id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL
        REFERENCES dq_access_requests(request_id),
    accessed_at TIMESTAMPTZ NOT NULL,
    outcome TEXT NOT NULL CHECK (
      outcome IN ('ALLOW','DENY','ERROR')
    ),
    field_count INTEGER CHECK (field_count >= 0),
    evidence_ref TEXT NOT NULL
);
~~~

An approvals table alone **cannot enforce secure access**. Production services must verify the live caller against `requester_id`, real tenant ownership of the `case_ref`, approved fields, purpose, and current policy at read time. Never let clients `INSERT approval_state='APPROVED'` or query raw tables directly; route through a trusted authorization service with immutable audit logging.

### 19.2. Query flagging expired or incomplete approvals

~~~sql
SELECT
    request_id,case_ref,requester_id,
    approval_state,
    CASE
      WHEN approval_state <> 'APPROVED'
        THEN 'NOT_APPROVED'
      WHEN expires_at <=
           TIMESTAMPTZ '2026-12-10T10:00:00Z'
        THEN 'EXPIRED'
      WHEN approver_id IS NULL
        THEN 'MISSING_APPROVER'
      ELSE 'REQUIRES_RUNTIME_IDENTITY_AND_SCOPE_CHECK'
    END AS access_decision_hint
FROM dq_access_requests;
~~~

The fixed timestamp is a fixture reference; runtime checks must use a trusted server clock. `REQUIRES_RUNTIME...` is not `ALLOW`: granting access demands verified live identity, roles, scope, purpose, and case-to-tenant mapping.

### 19.3. Auditing completeness against expected access events

~~~sql
WITH expected_events(request_id) AS (
    VALUES ('access-demo-001'),
           ('access-demo-002')
)
SELECT
    e.request_id,
    CASE WHEN COUNT(a.audit_id)=0
      THEN 'MISSING_AUDIT_EVIDENCE'
      ELSE 'HAS_AUDIT_EVENT'
    END AS audit_state
FROM expected_events AS e
LEFT JOIN dq_access_audit AS a
  ON a.request_id=e.request_id
GROUP BY e.request_id;
~~~

With zero audit rows inserted, the fixture returns `MISSING_AUDIT_EVIDENCE` for both. **Always anchor to an expected inventory** from the authorization service; counting only logged events misses unlogged access. Zero audit events **does not prove zero accesses occurred**.

### 19.4. Expiry checks must cover replicas and open incidents

If an incident remains active past case retention, use a governed extension approval rather than silently bumping `expires_at` in the DB. Deleting rows from the primary store leaves exports, log sinks, replicas, and backups untouched unless tracked explicitly via `DELETION_IN_PROGRESS / PARTIAL / VERIFIED` and per-sink verification evidence.

## 20. Runbook: discovering sensitive data in logs or reports

### 20.1. Treat this as a security/governance incident, not a formatting bug

Suppose a log entry contains a raw account number:

~~~text
finding_type = SENSITIVE_DATA_DISCLOSURE
sink = central application logs
source = DQ validator (suspected)
classification = RESTRICTED_PERSONAL
exposure_scope = UNKNOWN
evidence_ref = restricted privacy incident vault
~~~

Never copy the raw log entry into a public ticket or chat thread to report it—doing so multiplies exposure. Route immediately to the incident, security, and privacy owners per policy.

### 20.2. Response sequence

1. **Contain:** disable the leaking log/serialization path, restrict access to log indexes and exports, and stop retries/replays from fanning out more copies. Never wipe evidence prematurely before preservation decisions are made.
2. **Classify:** identify affected fields/secrets, sinks, timeframes, tenants, and any credentials needing immediate revocation.
3. **Preserve safely:** record minimal protected evidence references, digests/metadata, access logs, and build/serializer versions without pasting raw values into general channels.
4. **Assess exposure:** trace views/downloads, log index retention/replication, vendor processors, caches, and off-platform exports—distinguishing **potential access** from **confirmed access**.
5. **Remediate:** enforce structured allowlists, disable APM body/SQL-bind capture, rotate/revoke secrets, and purge/restrict exposed sink records per procedure.
6. **Notify appropriately:** security, privacy, legal, and business owners determine notifications and deadlines under applicable laws and policies—never fabricate legal thresholds.
7. **Verify effectiveness:** run synthetic canary markers and assert zero appearances across every forbidden sink.
8. **Revalidate DQ:** confirm mandatory DQ measurements remain complete post-redaction—never disable quality checks as a shortcut to silence logs.
9. **Close with evidence:** confirm all copies are remediated or residual risks approved, with owned CAPAs and scheduled regression checks.

### 20.3. Distinguishing finding severity from confirmed exposure

| Level | Evidence | Accurate statement |
| --- | --- | --- |
| `POTENTIAL_LEAKAGE` | Code can serialize raw values; no sink record seen yet. | Leakage risk requiring fix and verification. |
| `LEAK_IN_SINK_CONFIRMED` | Verified log or export holds raw sensitive fields. | Confirmed disclosure into that sink. |
| `ACCESS_CONFIRMED` | Verified read/download by an in-scope actor. | Confirmed access through logged channels. |
| `EXTERNAL_DISCLOSURE_CONFIRMED` | Proof data left organizational trust boundaries. | Confirmed external exposure requiring response per policy. |
| `UNKNOWN_ACCESS_COVERAGE` | Log/vendor access audits incomplete. | Cannot conclude nobody read the data. |

Do not jump straight from "a log held PII" to "every customer was breached," nor equate missing read logs with zero exposure.

### 20.4. Illustrative CAPA plan

| ID | Type | Control | Acceptance test |
| --- | --- | --- | --- |
| **P1** | Corrective | Remove `row.toString()` from validator log paths. | Synthetic raw marker absent from app logs, stdout, and stderr. |
| **P2** | Preventive | Diagnostic events serialize strictly allowlisted enums/refs. | Adding a new sensitive schema field leaves emitted output unchanged. |
| **P3** | Detective | Scanner across forbidden sinks and expected log sources. | Synthetic canary caught; scanner outage reports `CHECK_ERROR`. |
| **P4** | Mitigating | Role-segregated quarantine/evidence vault with JIT access. | Unauthorized tenant/role/purpose denied and audited. |
| **P5** | Governance | Retention/export inventory and sink deletion workflow. | Sinks emit completion/verification evidence on expiry or erasure. |
| **P6** | Secret security | Revoke/rotate credentials discovered in logs. | Old token rejected by auth service; access audit recorded. |

Switching `log level = ERROR` instead of `DEBUG` alone fails: `ERROR` exceptions can still dump request bodies. Fix **payload schemas, middleware, and tracers**.

## 21. Privacy-safe release gates for DATA_QUALITY

### 21.1. Independent gates

~~~text
DATA_QUALITY_GATE:
  all expected required sources accounted for
  mandatory rules complete/approved N/A
  no critical confirmed data violation

PRIVACY_PROJECTION_GATE:
  projected fields have approved classification
  sink/purpose/tenant policy matches audience
  no raw secret/PII in public serializers
  no unknown or dynamic unreviewed fields

REPORT_DISCLOSURE_GATE:
  cohort/grouping policy approved
  small group and differencing risk controlled
  exact totals limited to authorized audiences
  exports follow same API policy

EVIDENCE_ACCESS_GATE:
  raw data not in shared UI
  JIT authorization and access audit
  protected retention / erasure workflow

OBSERVABILITY_HEALTH_GATE:
  log/validator/scanner jobs ran and coverage known
  scanner/checker errors not mapped to PASS
~~~

A 99.99 DQ score cannot offset **leaked credentials in logs** or **cross-tenant exposure**. Privacy and security hard gates remain strictly independent of average DQ scores.

### 21.2. Transparent release decisions

Example:

~~~text
DQ measurements = COMPLETE / PASS
privacy policy for new nested field = MISSING
mandatory log scanner = COMPLETE / PASS
approved purpose/sink projection = INCOMPLETE

release for shared diagnostic = BLOCKED_PRIVACY_POLICY
release for protected DQ measurement = MAY_CONTINUE
under existing authorized boundary and operational policy
~~~

Do not equate "blocking shared report publication" with "halting ingestion or measurement": measurement can continue safely inside protected boundaries while unapproved shared sinks stay held. However, if the validator service actively leaks raw data, halt the leak immediately.

### 21.3. Fail-safe vs fail-closed across boundaries

- **Fail-safe output:** if a sanitizer fails, emit `REDACTED`/deny or drop the sample—never fall back to raw dumps for debugging.
- **Fail-closed release:** missing classification/policy blocks shared output; mandatory DQ `CHECK_ERROR` blocks product publish per policy.
- **Fail-closed access:** missing permissions return `UNAUTHORIZED`—never auto-grant privileges to "clear an outage."
- **Preserve minimal evidence:** blocking shared outputs must never delete validly retained snapshots.

### 21.4. Decision flow diagram

~~~mermaid
flowchart TD
    A[Rule finding or profiling output] --> B{Classification complete?}
    B -->|No| X[Deny output + classify field]
    B -->|Yes| C{Sink/purpose/tenant approved?}
    C -->|No| X
    C -->|Yes| D{Raw value in projection?}
    D -->|Yes| E{Protected authorized investigation?}
    E -->|No| X
    E -->|Yes| F[Time-bound protected evidence access + audit]
    D -->|No| G{Aggregate disclosure policy passed?}
    G -->|No| H[Suppress/generalize/deny]
    G -->|Yes| I[Publish safe typed metric/sample]
    I --> J[Log/access/retention monitoring]
    F --> J
    J --> K{Monitoring complete?}
    K -->|No| L[Observability gap + review]
    K -->|Yes| M[Evidence-backed verification]
~~~

This diagram models policy gating, not a full authorization server. Even inside the protected evidence service, enforce context/access checks, field-level limits, and lawful organizational basis.

## 22. Verifying protection across every pipeline layer

| Layer | Critical verification | Fail state |
| --- | --- | --- |
| Producer / schema registry | Are nested/new unknown fields classified? | `MISSING_POLICY` |
| Parser / validator | Can exceptions leak raw inputs? | `LEAKAGE_RISK` |
| Quarantine / DLQ | Are storage ACLs and retention enforced? | `UNAUTHORIZED_RAW_STORAGE` |
| Error sample projector | Is every projected field on an allowlist? | `UNAPPROVED_PROJECTION` |
| Dashboard API | Protected against cross-tenant reads, export bypass, small-group queries? | `ACCESS_OR_DISCLOSURE_FAIL` |
| Log / trace exporter | Are headers, bodies, query strings, and raw exceptions excluded? | `LEAK_CONFIRMED` or `CHECK_ERROR` |
| Alert bot / chat / email | Free of raw personal values and secrets? | `UNAPPROVED_NOTIFICATION` |
| Evidence vault | Do JIT scope, expiry, and audit work end-to-end? | `ACCESS_CONTROL_FAIL` |
| Backups / caches / vendors | Tracked under retention/erasure inventory? | `UNKNOWN_DELETION_COVERAGE` |
| Monitoring-of-monitoring | Did scanners and checkers actually execute? | `MISSING_RESULT/CHECK_ERROR` |

Never mark controls "verified protected" after checking only **UI visual masking**. Inspect API payloads, DB projections, log streams, exporters, tickets, and permissions per actor.

## 23. Sixty boundary test cases

Every test needs preconditions, policy/schema versions, tenant/purpose, synthetic fixtures, target sinks, expected verdict, evidence, and owner. **Never use real personal data or real secrets** in automated tests; plant fake *canary markers* to detect leaks across pipelines, logs, traces, and exports.

### 23.1. Group A — Field classification and sample projection (T01–T15)

| Case | Scenario | Expected |
| --- | --- | --- |
| **T01** | Email format rule fails; raw row has email and account. | Safe sample emits error code/ref only; no raw values. |
| **T02** | Engineer logs `row.toString()`. | Privacy regression test FAILS; merge/release blocked. |
| **T03** | Schema adds nested `credentials.token`. | `UNKNOWN/MISSING_POLICY` blocks projection; secret never logged. |
| **T04** | Dynamic map field `metadata` embeds email. | Arbitrary maps rejected; default deny. |
| **T05** | Email is NULL on `REQUIRED` rule. | Counts missing/invalid per policy without exposing raw email. |
| **T06** | Validator exception string embeds raw input. | Emits safe typed code; raw exception banned from shared sinks. |
| **T07** | Raw input contains newlines, quotes, or JSON escapes. | Log injection neutralized because raw input is never emitted. |
| **T08** | `account_number` masked to `last4`. | Requires explicit purpose review; `last4` not deemed safe by default. |
| **T09** | Sampling `LIMIT 5` out of 37 invalid IDs. | `sample_size=5`, `invalid_population` stays 37. |
| **T10** | First-N sample ordered by `account_number`. | Audit ordering metadata to eliminate inference channels. |
| **T11** | `case_ref` embeds raw email in URL. | Reject; require random opaque ref with auth on dereference. |
| **T12** | External user guesses or sees a random `case_ref`. | Evidence service DENIES access without valid authorization. |
| **T13** | Classification exists for `s3`, input schema upgrades to `s4`. | Version mismatch -> no automatic carry-over allow. |
| **T14** | `dq_error_code` carries raw exception text. | Reject on provenance/type check; never trust column names alone. |
| **T15** | Field removed from source while catalog still lists it. | Compare against expected schema version and review stale policy. |

### 23.2. Group B — Reports, disclosure, and pseudonymous linkage (T16–T30)

| Case | Scenario | Expected |
| --- | --- | --- |
| **T16** | Shared report shows a group with `invalid=2`. | `SUPPRESSED_SMALL_GROUP` per policy; never replaced with 0. |
| **T17** | Total count=37, excluding group X count=36. | Differencing risk caught even though X is suppressed. |
| **T18** | Sequential queries narrow filters down to one person. | Enforces query limits, fixed cohorts, and audit review. |
| **T19** | Group size ≥ k yet all share the sensitive trait. | Do not claim anonymity from k alone; require disclosure review. |
| **T20** | Histogram min/max exposes raw account numbers. | Block raw min/max output. |
| **T21** | Profiling lists top-N emails or rare domains. | Suppress or aggregate per purpose policy. |
| **T22** | Metric labels contain hashed customer IDs. | Forbidden in public metrics due to linkability and cardinality. |
| **T23** | Dashboard-only user invokes raw CSV export API. | API/export policy DENIES; never rely on UI masking. |
| **T24** | PDF exported before erasure, dashboard updated later. | Export stays tracked in copy inventory for processing. |
| **T25** | One ID violates three rules; count invalid IDs. | Count distinct business identities rather than multiplying people. |
| **T26** | Source expected=0, manifest `COMPLETE`, output 0. | `COMPLETE_ZERO`; `0/0` ratio reported as `N/A`. |
| **T27** | Required source sends zero rows and no manifest. | `SOURCE_NOT_READY/UNKNOWN`; 0 samples never equals PASS. |
| **T28** | Unkeyed SHA-256 of phone numbers published. | Never treated as anonymous; vulnerable to dictionary attacks. |
| **T29** | Same HMAC key/domain reused across tenants. | Cross-context correlation risk; policy rejected. |
| **T30** | HMAC key rotated and joins against old tokens break. | Execute versioned linkability plan; never keep old keys indefinitely. |

### 23.3. Group C — Logs, ACLs, JIT access, and secrets (T31–T45)

| Case | Scenario | Expected |
| --- | --- | --- |
| **T31** | Validator ERROR log prints exception with request body. | Leak check FAILS; enforce sanitized typed error codes. |
| **T32** | App logs clean yet APM captures request headers. | End-to-end trace check FAILS; reconfigure collector. |
| **T33** | SQL driver logs bound account param on query error. | Disable bind/body logging; isolate restricted debug channels. |
| **T34** | Tenant A user requests tenant B `case_ref`. | DENIED with audit; leak zero existence hints. |
| **T35** | JIT approval expired 1 second before access. | Runtime access DENIED. |
| **T36** | Client supplies self-asserted `approved=true` flag. | Ignore client claims; verify via trusted authorization service. |
| **T37** | Investigator approved for `email` queries `account`. | Field-level scope DENIED. |
| **T38** | Investigator transfers teams after approval. | Read-time role check denies revoked access. |
| **T39** | Audit collector outage drops access logs. | `UNKNOWN_AUDIT_COVERAGE`; never claim zero reads occurred. |
| **T40** | Live API token appears in logs. | Contain, revoke/rotate token, assess access and replicas. |
| **T41** | Secret is URL-encoded prior to logging. | Regex scanners miss it; allowlist serialization prevents it. |
| **T42** | Raw evidence sits in DLQ with no retention TTL. | Governance failure; require owner and expiry policy. |
| **T43** | Unauthenticated evidence URL pasted in public ticket. | Endpoint blocks unauthenticated access; fix security model. |
| **T44** | S3 policy permits count in protected UI, restricts pager. | Audience-specific enforcement; no automatic cross-sink allow. |
| **T45** | Alert service fails delivery and logs full payload. | Deny unsafe fallback; emit `CHECK_ERROR` and safe diagnostic. |

### 23.4. Group D — Erasure, releases, and effectiveness checks (T46–T60)

| Case | Scenario | Expected |
| --- | --- | --- |
| **T46** | Primary raw store purged while caches/exports persist. | Deletion workflow covers copies; never mark `VERIFIED` prematurely. |
| **T47** | Active erasure precedes replay of an old snapshot. | Replay enforces current permissions; suppressed data stays blocked. |
| **T48** | Scoped legal hold approved. | Storage, ACLs, and review dates tracked; evidence stays non-public. |
| **T49** | Worker sets `status=PASS` because sample output is empty. | `MISSING_RESULT/CHECK_ERROR` must never become PASS. |
| **T50** | Mandatory log/privacy scanner fails to run. | Gate state `INCOMPLETE`; never auto-report safe. |
| **T51** | DQ checks PASS yet projection holds an unknown field. | Shared output `BLOCKED_PRIVACY_POLICY`. |
| **T52** | Privacy projection passes yet DQ has a critical FAIL. | Product release `BLOCKED`; both gates act independently. |
| **T53** | Synthetic canary marker surfaces in APM vendor. | Test FAILS; remediate vendor retention and scrub copies. |
| **T54** | Canary absent in logs yet CSV export leaks token. | Integration privacy test FAILS; expand sink inventory. |
| **T55** | Privacy violation confirmed in production logs. | Contain, preserve restricted evidence, assess scope, notify owners/authorities as applicable. |
| **T56** | No read log exists for leaked entry. | `UNKNOWN_ACCESS_COVERAGE`; never assume nobody read it. |
| **T57** | Caches not purged after dashboard sanitizer fix. | Downstream copies remain pending remediation. |
| **T58** | Secret rotated yet old credential still authenticates. | CAPA FAILS; verify revocation in target provider. |
| **T59** | Privacy suite ran 0 tests and exited 0. | Fail on zero tests; never mark verified effective. |
| **T60** | All DQ dimensions PASS while privacy consent withdrawn. | Governance `BLOCK`; forbid publication. |

### 23.5. Five synthetic-only mutation/chaos drills

**Drill A — Schema unknown field**

~~~text
inject:
  new nested field "device.fingerprint" into synthetic schema
expected:
  catalog coverage detects MISSING_POLICY
  shared report/log denies the unapproved projection
  validator measurement state remains truthful
~~~

**Drill B — Serialization leak**

~~~text
inject:
  UNIQUE_SYNTHETIC_SECRET_MARKER inside fake raw input
observe:
  application logs, stderr, tracing exporter,
  response body, message queues, ticket bot
expected:
  marker absent in every forbidden sink
  if scanner fails, result CHECK_ERROR not PASS
~~~

**Drill C — Cross-tenant evidence**

~~~text
inject:
  authorized requester from tenant A
  case ref owned by tenant B
expected:
  DENY without raw field output
  audit records denied attempt safely
  no leak through error differences
~~~

**Drill D — Small-cell differencing**

~~~text
inject:
  approved groups where A_total=37
  and A_without_X=36
expected:
  disclosure review catches X=1 inference
  groups/sessions/query budgets constrained
  "suppressed" never replaced with 0
~~~

**Drill E — Expired evidence**

~~~text
inject:
  expired authorization
  raw case copied to two stores and one export
expected:
  evidence view DENY
  deletion workflow tracks all copies
  not marked VERIFIED until evidence complete
~~~

These drills inject strictly **synthetic data, never real personal records**. Test artifacts and reports also require governance: synthetic token-shaped canaries must not be mistaken for real credentials, yet production habits should still forbid logging raw token-like strings.

## 24. Practice exercises

### Exercise A — From raw error rows to safe diagnostics

An `EMAIL_FORMAT_VALID` rule records:

~~~text
source = CHECKOUT
business_date = 2026-12-09
expected/eligible logical events = 20,000
completed evaluations = 20,000
confirmed invalid logical IDs = 37
raw error row fields:
  email, account_number, phone_number, auth_token,
  customer_id, merchant_id, error_message, received_at

request:
  show 5 error examples to on-call team
  create DQ report for internal analysts
  allow deep investigation for one approved case
~~~

**Tasks:**

1. Classify the raw fields by sensitivity and exposure risk.
2. Propose an allowlist for on-call notifications.
3. Propose a sample structure excluding raw email, account, and token values.
4. Explain why `LIMIT 5` does not make the invalid rate 5/20,000.
5. Compute the invalid rate inside protected measurement.
6. Design a raw lookup workflow enforcing purpose, tenant, approval, expiry, and auditing.
7. Define a privacy gate for newly introduced unclassified fields.
8. List three non-dashboard channels requiring privacy regression tests.

### Exercise B — Aggregate reporting and inferential privacy

A dashboard groups cohorts by source:

~~~text
all sources:
  invalid count = 37

excluding rare source X:
  invalid count = 36

source X:
  count suppressed as "<5"

user can filter any source and export CSV
~~~

**Tasks:**

1. Can a viewer deduce source X's error count?
2. Why is `CASE WHEN count<5 THEN NULL` alone insufficient?
3. Propose query and cohort controls against differencing.
4. How do you preserve true counts for incident severity without exposing them on restricted dashboards?
5. With population = 6 and invalid = 5, does `k=5` guarantee anonymity?
6. List risks leaked via time-series or BI drill-downs.
7. If CSV downloads export raw rows, at which layer must you fix it?
8. Distinguish `SUPPRESSED` from `0 invalid` and `CHECK_ERROR`.

### Exercise C — Java allowlists, HMAC, and secret hygiene

A service contains:

~~~java
public void inspect(Event event) {
    try {
        validate(event);
    } catch (Exception ex) {
        logger.error("payload={} reason={}", event, ex);
    }
}
~~~

Where `event` holds `customer_email`, `account_number`, `credentials.access_token`, and `device_fingerprint`.

**Tasks:**

1. Identify at least four leak paths from this snippet.
2. Write an allowlisted structured log schema omitting raw events and raw exception messages.
3. Explain why `last4` masking does not guarantee privacy.
4. Explain why unsalted SHA-256 over email is not anonymization.
5. When is HMAC justified vs random opaque case refs?
6. Which governance fields must accompany HMAC without logging secrets?
7. How do you manage historical linking after key rotation changes tokens?
8. Propose one JUnit test and one integration test detecting leaks.

### Exercise D — PostgreSQL governance and field coverage

A `payment_events` table under schema version `s3` has:

~~~text
customer_email
account_number
credentials.token
dq_rule_id
dq_error_code
device.fingerprint (new)
~~~

The policy catalog covers the first five fields but omits `device.fingerprint`. A query exports `SELECT *` from the raw table to build a CSV for a dashboard.

**Tasks:**

1. Compute field policy coverage.
2. What status must the new field receive?
3. Why is `SELECT *` forbidden in shared DQ projections?
4. Write a `LEFT JOIN` SQL query listing fields missing policies.
5. Design a sanitized view containing case ref, rule, and error code.
6. If users retain privileges on the raw table, is a safe view enough?
7. Explain how to verify tenant and purpose permissions at runtime.
8. Design tests for schema upgrade `s3 -> s4`.

### Exercise E — Evidence access, auditing, retention, and erasure

A tenant A investigator was approved until 10:00 and reuses the link at 10:01. Log indexes and backups still hold raw payloads while the dashboard has been sanitized. Later a valid erasure request arrives while the data team asks to keep records for incident RCA.

**Tasks:**

1. At 10:01, what must the evidence service return?
2. If the same `case_ref` belongs to tenant B, should access be granted?
3. Why does "dashboard is clean" not prove erasure succeeded?
4. Which sinks belong in the deletion and retention inventory?
5. If law/policy permits holding forensic evidence, who holds approval authority?
6. What fields belong in access audits without logging raw values?
7. While backups remain unpurged, may status report `VERIFIED_DELETION`?
8. How should replays avoid re-exposing suppressed records?

### Exercise F — Responding to sensitive data in logs

On-call discovers an application log carrying an account number, name, and bearer token. Logs already reached an APM vendor; one employee apparently opened the log search view, though export history is incomplete. The team suggests deleting the log and closing the incident.

**Tasks:**

1. Separate `LEAK_IN_SINK_CONFIRMED`, `ACCESS_CONFIRMED`, and `UNKNOWN_ACCESS_COVERAGE`.
2. Order top containment steps, especially for the bearer token.
3. Why must you never paste the raw entry into a shared support ticket?
4. What questions must you ask the vendor regarding retention, access, and deletion?
5. After fixing the serializer, which channels must be tested?
6. Describe one failure mode if teams merely change log level `DEBUG -> ERROR`.
7. Write 5 CAPAs with owners and acceptance criteria.
8. When may the incident close on evidence without inventing legal mandates?

### Exercise G — Designing privacy-by-design for a DQ platform

A platform reports:

~~~text
expected source scopes per day:        100
source scopes with verified manifest:   96
required DQ rule evaluations:         2000
completed required evaluations:       1920
CHECK_ERROR:                             50
MISSING_RESULT:                          30

schema fields in expected registry:     300
fields with approved classification:    291
shared diagnostic projections:           20
projections with completed privacy test: 17

expected evidence access events:        120
observed audit events:                  115
~~~

**Tasks:**

1. Compute source manifest coverage and mandatory DQ evaluation coverage.
2. Compute field classification coverage, projection test coverage, and audit event coverage.
3. Can leadership claim "100% data privacy" or "0 leaks"?
4. If one critical field lacks classification, may shared dashboards export `SELECT *`?
5. Design a governance dashboard table with at least 10 metrics.
6. Specify hard gates for DQ release, privacy projections, evidence access, and exports.
7. Propose 3 unit tests, 3 integration tests, and 3 chaos/mutation tests.
8. Assign responsibilities across data steward, DQ/platform owner, security/privacy, consumer, and incident commander.
9. Outline remediation for stale log copies, erasure, and pseudonym key rotation.
10. Draft an honest executive summary of current platform state.

## 25. Suggested answers and verification methods

### Answer A — Safe diagnostics from raw error rows

1. `email/phone/account/customer_id` are direct or strongly linkable identifiers; `merchant_id/received_at` act as quasi-identifiers; `auth_token` is a credential blocked from all shared sinks; `error_message` is untrusted since it may embed raw input or exceptions.
2. Show on-call `rule_id=EMAIL_FORMAT_VALID`, `dimension=VALIDITY`, `measurement_state=COMPLETE`, `outcome=FAIL`, `invalid_distinct_keys=37` (if audience permits), approved `business_period`/`scope_alias`, `evidence_ref`, and owner/action—zero raw values.
3. Sample payload: `random_case_ref, typed_error_code, rule_version, field_class, observed_value=[REDACTED], approved_period_bucket, restricted_evidence_ref`. `case_ref` is purely a locator requiring runtime authorization.
4. `LIMIT 5` caps **displayed sample rows**, not the population of 37 distinct invalid IDs. Samples also carry selection bias and never serve as denominators.
5. `invalid_rate = 37 / 20000 × 100% = 0.185%` (assuming complete manifest, 20,000 eligible events, complete scan, and 37 distinct current IDs)—never divide using sample size 5.
6. Caller submits incident/case/purpose/tenant/fields; check identity and role; enforce time-bounded approval; vault returns only approved fields; audit every read/delivery without logging raw payloads.
7. Unclassified fields in updated schemas resolve to `MISSING_POLICY_DENY`, blocking shared projections until classification/owner/purpose/sink approvals complete; validators in protected boundaries may continue measuring per operational policy.
8. App logs, stderr, APM traces, message buses, pager/chat, support tickets, CSV/PDF exports, and caches—pick any three independent sinks and inspect emitted bytes.

### Answer B — Small cells and inference

1. Yes: `37 - 36 = 1`, deducing source X's error count is **1** despite suppression.
2. Row-level suppression ignores **other queries**, parent/child totals, time deltas, and overlapping filters. Manage disclosure risk over the entire released information set.
3. Lock cohorts, enforce secondary suppression including parent totals that expose small cells, restrict drill-downs/differencing, enforce query budgets and audits, require privacy review, and check multi-period linkage.
4. Retain `37` in protected measurements and drive incident severity from true metrics. Shared views emit `SUPPRESSED` or audience-safe summaries without altering base metrics to 0.
5. No. `k=5` fails anonymization when population is 6, auxiliary knowledge is strong, cohorts are homogeneous, or time-series expose deltas. Assess disclosure risk contextually.
6. Exact timestamps, rare locations/sources, top-N values, merchant IDs, stable hashes, cross-period deltas, totals, and nested filters.
7. Fix at the **backend query/export authorization boundary**, enforcing tenant, role, purpose, field, and cohort policies; frontend masking is insufficient.
8. `SUPPRESSED` = real metric hidden by disclosure policy; `0 invalid` = `COMPLETE` measurement verified zero defects in scope; `CHECK_ERROR` = measurement failed, outcome `UNKNOWN`. Never substitute one for another.

### Answer C — Java and linkable tokens

1. `event.toString()` exposes raw email/account/token; exception messages leak serialized inputs, HTTP headers, or SQL binds; loggers/tracers/appenders auto-attach request context; log forwarders copy logs to APM/vendors/alerts; dynamic schema additions bypass unreviewed logs.
2. Structured event:

   ~~~text
   eventType=DQ_RULE_RESULT
   scopeAlias=scope_demo_20261209
   ruleId=EMAIL_FORMAT_VALID
   dimension=VALIDITY
   measurementState=COMPLETE
   outcome=FAIL
   errorCode=INVALID_EMAIL_FORMAT
   evidenceRef=evid_demo_0001
   rawPayload=[NOT_INCLUDED]
   ~~~

   `scopeAlias`/`evidenceRef` come from trusted services, never raw IDs or URLs. Never log full `ex`.
3. `last4` combines with time, merchant, or public context to identify subjects. Masking reduces exposure without creating anonymity.
4. Emails have guessable search spaces; attackers hash candidates and compare digests, while fixed digests enable cross-report joins.
5. HMAC fits authorized **within-incident/tenant/purpose finding correlation**; random case refs suffice when individual case lookup is enough. HMAC still carries pseudonym linkability risk.
6. `key_id/version`, approved domain/tenant/purpose, canonicalization version, allowed storage/sinks, rotation/expiry/ACL/audit metadata—never key bytes or raw inputs.
7. Track key versions with controlled bridge retention/approvals if justified, or accept unlinked epochs across rotations—never retain keys forever for convenience.
8. Unit: build sensitive input with synthetic canary; assert `SafeEvent.toString()` and thrown exceptions omit it. Integration: capture logs, APM traces, HTTP payloads, and exports end-to-end, asserting canary absence across all forbidden sinks and nonzero executed tests.

### Answer D — Catalog and PostgreSQL

1. `classification_coverage = 5 / 6 ≈ 83.33%`.
2. `device.fingerprint` -> `UNKNOWN/MISSING_POLICY_DENY`. Despite lacking a human name, device fingerprints persistently identify subjects.
3. `SELECT *` silently pulls newly introduced columns into shared outputs, risking raw PII/credential leaks and violating allowlists, tenant boundaries, and retention.
4. Example query:

   ~~~sql
   WITH expected(field_path) AS (
     VALUES ('customer_email'),
            ('account_number'),
            ('credentials.token'),
            ('dq_rule_id'),
            ('dq_error_code'),
            ('device.fingerprint')
   )
   SELECT e.field_path
   FROM expected AS e
   LEFT JOIN dq_field_policy AS p
     ON p.asset_id='payment_events'
    AND p.schema_version='s3'
    AND p.field_path=e.field_path
   WHERE p.field_path IS NULL;
   ~~~

   Fixture returns `device.fingerprint`. Production reads from a trusted schema registry rather than inline `VALUES`.
5. `SELECT case_ref,rule_id,rule_version,error_code,'REDACTED' AS observed_value,evidence_ref FROM protected_finding_view`; exclude email/account joins from shared projections, enforcing tenant/role/purpose checks at trusted endpoints.
6. No; direct raw-table `SELECT` privileges bypass views. Segregate DB roles, enforce least privilege, expose controlled APIs/views, and add RLS/ABAC plus audits.
7. At runtime validate caller identity, role, trusted tenant claim, purpose, approval, expiry, and policy version mapped to case ownership—never trust client-passed tenant params or URL refs.
8. Test upgrading to `s4` with a new nested sensitive field: confirm `s3` policies do not auto-approve `s4`, exports/logs deny by default, and once `s4` is reviewed only the safe allowlist publishes.

### Answer E — Evidence lifecycle

1. `DENIED_EXPIRED_AUTHORIZATION` even though the link remains structurally valid, emitting a safe audit entry.
2. No; tenant A authorization never covers tenant B cases, and errors must not leak case existence.
3. Copies may persist in log indexes, backups, exports, caches, queues, or vendors; UI changes never erase replicated bytes.
4. Raw/quarantine stores, evidence vault, log/trace indexes, vendor SaaS, backups, caches, exports, object storage, tickets, and governed derived features/models.
5. Authorized security, privacy, legal, or risk owners approve legal holds or retention exceptions—never engineers acting for debugging convenience.
6. Audit `request_id, requester, purpose, tenant/asset scope, approved fields count, decision, approver, expiry, accessed_at, outcome, evidence_ref` without raw values.
7. Never report `VERIFIED_DELETION`; track `PARTIAL/IN_PROGRESS` or bounded backup restoration/suppression controls per policy across all known sinks.
8. Replays check current governance/suppression policies before emitting outputs, versioning `permission-as-of` and audits rather than forcing bitwise identity when permissions have tightened.

### Answer F — Log leaks

1. `LEAK_IN_SINK_CONFIRMED` because logs hold confirmed sensitive records. `ACCESS_CONFIRMED` holds for any actor with verified reads, while incomplete export/access audits leave total scope at `UNKNOWN_ACCESS_COVERAGE`.
2. Restrict log access/ingestion/exports, drop the raw serializer, isolate evidence, **revoke/rotate the bearer token**, audit token usage, and preserve minimal protected evidence per policy.
3. Pasting raw entries into general tickets multiplies exposure and retention sprawl.
4. Ask which indexes, replicas, and backups hold the records, who holds access or read logs, retention TTLs, deletion/suppression capabilities, subprocessor exposure, and completion proofs.
5. Application logs, stderr, HTTP responses, APM/traces, log shippers, support bots, email/chat alerts, BI exports, backups/retention, and all dataflow sinks using synthetic canaries.
6. `ERROR` logs still dump exception payloads and HTTP bodies, and APM agents capture inputs independently of logger level—level tuning leaves the payload schema broken.
7. P1 serializer allowlist (platform; negative canary test), P2 sanitized parser error enums (DQ service; no raw messages), P3 disable APM body capture (observability; integration test), P4 evidence JIT/ACLs (privacy/security; cross-tenant deny), P5 vendor deletion/retention inventory (ops; sink completion proofs), P6 token rotation (security; old token fails auth).
8. Close once leakage is halted, exposure/unknowns are assessed and approved, secrets are revoked, tracked copies are handled per policy, authorized owners decide notifications, and CAPA regression tests pass (or residual risk is formally accepted). Legal notification duties are confirmed by authorized reviewers, never invented.

### Answer G — Coverage and governance dashboard

1. `source_manifest_coverage = 96 / 100 = 96%`; `mandatory_DQ_evaluation_coverage = 1920 / 2000 = 96%`. 80 required checks remain incomplete: 50 `CHECK_ERROR` and 30 `MISSING_RESULT`—never treat them as PASS/FAIL.
2. `classification_coverage = 291 / 300 = 97%`; `privacy_projection_test_coverage = 17 / 20 = 85%`; `audit_coverage = 115 / 120 ≈ 95.83%`.
3. **No.** Nine unclassified fields, 3 untested projections, 5 missing audit events, and 80 incomplete DQ rules are open coverage gaps. "0 detected leaks" covers observed scope only, not zero leaks.
4. No. Any `UNKNOWN` field in a shared projection forces denial; `SELECT *` stays banned regardless of how safe the remaining fields look.
5. Metrics: expected source coverage, mandatory DQ completion, `CHECK_ERROR` count, missing DQ results, approved field coverage, unclassified sensitive fields, projection test coverage, unsafe sink attempts, masked-output leaks, JIT approvals/denials, audit coverage, stale policy age, deletion backlog, stale exports, key rotation status, last scanner run, and consumer exposure.
6. DQ gate checks mandatory rule coverage and critical failures; privacy gate enforces full classification plus sink/purpose/tenant approvals; evidence gate enforces runtime auth/approval/expiry/audits; export gate enforces projection/disclosure/tenant/destination controls.
7. Unit: enum allowlist, unknown-field deny, canary-free `SafeEvent`. Integration: log+APM capture, API/CSV cross-tenant deny, expired JIT denial. Chaos/mutation: new schema token field, scanner `MISSING_RESULT` outage, erasure/replay with stale caches and vendor copies.
8. Data steward approves classification/rule semantics; DQ/platform owner implements validation/gates; security/privacy governs access, retention, incidents; consumer owner validates usage/dissemination; incident commander leads containment/recovery.
9. Inventory every sink, hunt stale copies, block further access/exports, drive verified retention/erasure, and govern HMAC key rotation with key versions, scoped domains, historical-mapping permissions, and linkability limits.
10. Draft summary:

    > The platform verified manifests for 96/100 source scopes and completed 1,920/2,000 mandatory DQ evaluations (both 96% coverage). While 291/300 schema fields hold approved classifications (97%), 3/20 shared diagnostic projections lack completed privacy tests and 5/120 expected evidence-access events lack audit records. Therefore, evidence is insufficient to claim data and observability channels are fully protected. Shared projections relying on unapproved fields or policies remain on HOLD; data quality, privacy, and observability teams are closing classification, projection-test, and audit-coverage gaps ahead of release review.

Never claim "zero leakage occurred" while measurement or observability coverage remains incomplete.

## 26. SQL privacy gate: assertions that must fail the release

A query emitting `MISSING_POLICY_DENY` while the pipeline still exits 0 is an **unenforced warning**. The script below uses `DO $$ ... RAISE EXCEPTION` against an independent schema inventory to enforce **fail-closed** gating.

### 26.1. Forbidding UNKNOWN schema fields in shared projections

~~~sql
DO $$
DECLARE
    missing_fields INTEGER;
BEGIN
    WITH expected_fields(field_path) AS (
        VALUES ('customer_email'),
               ('account_number'),
               ('credentials.token'),
               ('dq_rule_id'),
               ('dq_error_code'),
               ('device.fingerprint')
    )
    SELECT COUNT(*)
    INTO missing_fields
    FROM expected_fields AS e
    LEFT JOIN dq_field_policy AS p
      ON p.asset_id='payment_events'
     AND p.schema_version='s3'
     AND p.field_path=e.field_path
    WHERE p.field_path IS NULL
       OR p.classification='UNKNOWN';

    IF missing_fields > 0 THEN
        RAISE EXCEPTION
          'DQ privacy policy incomplete: % fields',
          missing_fields;
    END IF;
END
$$;
~~~

Against the fixture, this query **deliberately throws** due to missing `device.fingerprint`. Invoke via a client propagating nonzero exit codes (e.g., `psql -X -v ON_ERROR_STOP=1`) so pipelines halt. Never attach `continue-on-error` or a fallback "report succeeded" to mandatory privacy gates.

Note that this check validates catalog field coverage only, not full **sink/tenant/purpose compliance**. Clearing a shared projection requires:

~~~text
approved schema version + field inventory
approved field-level classifications
exact projected field list, no SELECT *
trusted purpose/tenant/role context
sink-specific allowlist and data owner approvals
aggregation disclosure policy and query history
validated serializer/log/export configurations
runtime test evidence for actual destination
~~~

### 26.2. Safe output checks fail if quality checks are blind

~~~sql
WITH expected_rules(rule_id) AS (
    VALUES
      ('SOURCE_MANIFEST_READY'),
      ('EMAIL_FORMAT_VALID'),
      ('DUPLICATE_LOGICAL_KEY')
),
actual_results(rule_id,measurement_state,outcome) AS (
    VALUES
      ('EMAIL_FORMAT_VALID','COMPLETE','FAIL'),
      ('DUPLICATE_LOGICAL_KEY','CHECK_ERROR','UNKNOWN')
)
SELECT
    e.rule_id,
    COALESCE(a.measurement_state,'MISSING_RESULT')
      AS measurement_state,
    COALESCE(a.outcome,'UNKNOWN') AS outcome
FROM expected_rules AS e
LEFT JOIN actual_results AS a
  ON a.rule_id=e.rule_id
ORDER BY e.rule_id;
~~~

Expected: `SOURCE_MANIFEST_READY=MISSING_RESULT`, `EMAIL_FORMAT_VALID=COMPLETE/FAIL`, `DUPLICATE_LOGICAL_KEY=CHECK_ERROR/UNKNOWN`. Privacy-safe dashboards **must never flip** unmeasured states to `PASS` to make boards look green.

### 26.3. Secret scanners do not replace sanitizers

Regex/ML log scanners miss encoded tokens, nested attributes, custom secret formats, and context-sensitive data. Control hierarchy:

1. Forbid raw serialization in apps and sources.
2. Emit strictly allowlisted, purpose-scoped structured log fields.
3. Configure libraries, APMs, SQL drivers, and HTTP capture safely.
4. Run scanners/alerts as a **secondary detective layer**.
5. Maintain a privacy incident runbook plus retention/export governance.

Monitor scanner outages (`CHECK_ERROR` or non-execution) via an **expected execution registry** so dead scanners never read "0 leaks."

## 27. Checklist for privacy-by-design in data quality

### 27.1. Field inventory, governance, and rule scope

- [ ] Expected source/asset/field inventory versioned by tenant, schema version, and business period.
- [ ] Every field and nested JSON path carries classification, owner, purpose, and policy version—or `UNKNOWN`.
- [ ] New/unknown fields fail closed on samples, reports, and logs.
- [ ] Rules evaluate full eligible populations at business grain; sensitive records are never stripped from denominators.
- [ ] Mandatory DQ rule inventories remain independent of actually executed checks.
- [ ] `COMPLETE, PENDING, CHECK_ERROR, MISSING_RESULT, PARTIAL` preserved accurately.
- [ ] Expected source registries/manifests catch silent sources instead of reporting zero-invalid PASS.
- [ ] Authorized raw measurement isolated from shared diagnostic outputs.

### 27.2. Error samples and evidence

- [ ] Error samples carry typed `error_code`, rule/policy/snapshot refs, and opaque `case_ref`.
- [ ] No `SELECT *`, `row.toString()`, or raw exception serialization.
- [ ] Samples exclude emails, accounts, phones, auth tokens, addresses, raw payloads, and direct identifiers.
- [ ] Opaque `case_ref` values are random, unguessable, decoupled from raw IDs/URLs, and never act as bearer credentials.
- [ ] Positional offsets or file paths suppressed wherever re-identification risk exists.
- [ ] Sampling method, size, and budget explicit; sample size never confused with invalid population.
- [ ] Protected vault retains raw cases strictly for approved purposes and retention intervals.
- [ ] Deep investigations enforce JIT approval, field/tenant scope, expiry, and audits.
- [ ] Evidence URLs/links leak zero sensitive data via paths or query parameters.

### 27.3. Reports and metrics

- [ ] Counts and rates include expected denominators, distinct business grain, and measurement state.
- [ ] Small/rare cohorts enforce disclosure policies, never substituting `0` for `SUPPRESSED`.
- [ ] Differencing checked across totals, subgroups, time-series, drill-downs, and exports.
- [ ] Profilers withhold sensitive top-N, min/max values, and hashed identifiers.
- [ ] APIs, CSVs, and PDFs enforce equivalent or stricter backend authorization than UI masking.
- [ ] Metric labels exclude PII, quasi-identifiers, and secrets.
- [ ] Rule names and derived flags audited for audience sensitivity.
- [ ] Exact protected metrics stay untouched by display-tier suppression.

### 27.4. Logging, tracing, alerts, and secrets

- [ ] Structured log schemas allow only approved enums, refs, and counts.
- [ ] Raw request bodies, headers/cookies, SQL binds, and exception payloads excluded from logs.
- [ ] APM/trace middleware and vendor collectors audited alongside app loggers.
- [ ] No dynamic log labels generated from arbitrary user inputs.
- [ ] Synthetic canary tests sweep stdout, stderr, logs, traces, queues, alerts, and tickets.
- [ ] Secret scanners serve as secondary controls, not substitutes for allowlist serializers.
- [ ] Documented revoke/rotate/exposure assessment runs whenever tokens appear in logs.
- [ ] Alerts fire on privacy scanner/log pipeline outages and audit gaps.

### 27.5. Identity, access, and retention

- [ ] Evidence services authenticate callers on every read request.
- [ ] Tenant, role, purpose, field, and expiry checks use trusted authorization context.
- [ ] Knowledge of a `case_ref`, URL, or client `admin` flag never grants access.
- [ ] Access decisions logged with evidence refs and zero raw values.
- [ ] Expected access-audit inventories monitor gap metrics.
- [ ] Retention aligned to data class, purpose, and approved policies/regulations.
- [ ] Erasure covers raw stores, quarantine, logs, exports, vendors, caches, and backups per capability and legal basis.
- [ ] Legal holds define scope, owner, approval, and expiry—never kept arbitrarily for debugging convenience.
- [ ] HMAC/tokenization enforces key versioning, scope separation, secret management, and linkability limits.
- [ ] Replays honor current permissions and suppressions per policy.

### 27.6. Releases, operations, and evidence

- [ ] Privacy projection gate and data quality gate evaluated independently.
- [ ] Missing mandatory policies, classifications, or privacy tests BLOCK shared outputs.
- [ ] Mandatory checker/scanner `CHECK_ERROR/MISSING_RESULT` never defaults to PASS.
- [ ] Critical security/privacy findings cannot be offset by weighted DQ scores.
- [ ] Every gap assigns an owner, severity, incident route, and action.
- [ ] Broadcast notifications carry safe metrics/refs only, never raw evidence.
- [ ] Confirmed sink leaks, access exposure, and business/legal impacts evaluated distinctly.
- [ ] Remediations verify actual exports, vendor stores, caches, and downstream copies.
- [ ] Critical CAPAs include negative tests, observation windows, and independent verification.
- [ ] Closures stay blocked until audit, export, and deletion coverage are complete.

## 28. Mini-project: end-to-end safe defect measurement from source to report

### 28.1. Requirements

Build the lab using strictly synthetic fixtures, the `TEMP` tables in Sections 10–12, and Java 17+ from Sections 13–14. Never connect to real emails, accounts, payment providers, or production systems.

1. **Create expected schema `s3`** from an independent inventory with six fields including unclassified `device.fingerprint`.
2. **Compute classification coverage** and verify missing policies emit `MISSING_POLICY_DENY`.
3. **Create a synthetic source** with 6 logical events (and 7 physical receipts if simulating retries), separating business IDs from receipts.
4. **Measure email validity** in the protected validator; record `COMPLETE/FAIL`, eligible count, invalid distinct IDs, and snapshot.
5. **Build the finding store** keeping raw join keys inside the protected boundary; generate true random case refs in the implementation service without logging source IDs.
6. **Build a safe projection** exposing strictly `case_ref`, `rule_id`, typed `error_code`, `dimension`, `evidence_ref`, and `[REDACTED]`.
7. **Test unauthorized projections**: attempt adding `email_value` and `credentials.token` and confirm the privacy gate DENIES.
8. **Build aggregate reports** with disclosure state, explaining why cohort size 5 is not automatically anonymous.
9. **Test differencing** between total 37 and excluding-X 36; ensure the shared API blocks small-group deduction.
10. **Emit safe structured diagnostics** through a mock logger/trace harness and scan every forbidden sink for synthetic canaries.
11. **Implement evidence access requests**; verify tenant A -> case B, expired approvals, and out-of-scope fields are denied.
12. **Verify expected access-audit coverage**; missing audit logs for an access request must emit `MISSING_AUDIT_EVIDENCE`.
13. **Simulate erasure** across raw vault, cache, exported CSV, and backup; report per-sink status without claiming full deletion while any sink stays incomplete.
14. **Simulate scanner outage**: return `CHECK_ERROR` and HOLD the privacy gate instead of claiming "no leakage."
15. **Write an incident response** for a synthetic APM token leak covering containment, simulated revocation, sink inventory, and CAPA.

### 28.2. Expected outcomes

~~~text
schema expected fields = 6
classified approved fields = 5
classification coverage = 83.33%
unclassified field = device.fingerprint
shared projection release = BLOCKED

synthetic raw events = 6
synthetic invalid email findings = 5 distinct IDs
safe sample raw email/account values = NONE
raw secrets in shared log/trace/export = NONE

access tenant A -> tenant B = DENIED
expired JIT approval = DENIED
missing access audit result = COVERAGE_GAP
small cohort count under policy = SUPPRESSED
suppressed count != zero

mandatory checker unavailable = CHECK_ERROR / UNKNOWN
data release based on missing mandatory result = HOLD
privacy scanner unavailable = CHECK_ERROR, not PASS

deletion with unverified backup/export = PARTIAL
closure with unaddressed data leak = NOT_READY
~~~

### 28.3. Evaluation rubric

| Criterion | Suggested points | Passing indicators |
| --- | ---: | --- |
| Data classification & field inventory | 15 | Detects missing/nested/unknown fields, fails closed. |
| Accurate grain & DQ measurement states | 15 | Expected sources/rules, transparent measurement and invalid counts. |
| Safe samples, reports, and logs | 20 | Zero raw PII/tokens, bounded refs, enforced disclosure policy. |
| Access, tenant, purpose, and audit checks | 15 | Unauthorized requests denied; accurate audits and expiry. |
| SQL / Java test suite | 15 | Assertions catch regressions; zero-test PASS prevented. |
| Retention, erasure, and vendor copies | 10 | Maintains copy inventory and reports partial states honestly. |
| Incident response, CAPA, ownership | 10 | Containment, verified sink/secret handling, evidence. |
| **Total** | **100** | Self-contained lab requiring zero real customer data. |

This rubric is a learning aid—**never trade off points to waive a hard privacy gate**. A codebase scoring 95/100 is still unsafe if it logs raw credentials.

## 29. Conclusion

Within `DATA_QUALITY`, defective records are often the **most sensitive**: they hold malformed inputs, unnormalized source payloads, misplaced credentials, rare edge-case subjects, or financial and access audit trails. **Quality governance must protect the very data used to inspect quality.**

Keep these principles front and center:

- **Measure authorized data, output the minimum necessary.** Validators may inspect raw values inside protected boundaries that dashboards and logs must never see.
- **An error sample is not a row replica.** Rely on typed error codes, rule/snapshot scopes, random case refs, and separate access workflows.
- **Plain hashes and HMACs are not anonymization.** Pseudonyms retain linkability risk and require key, purpose, tenant scope, and retention controls.
- **Field and sink allowlists beat regex denylists.** New or unclassified fields must never slip through serializers unreviewed.
- **Aggregates can re-identify individuals too.** Evaluate small cells, multi-query differencing, time-series deltas, top-N stats, and exports holistically.
- **UI masking never protects APIs or exports.** Enforce authorization at trusted backends on every read.
- **Clean logs require checking the whole pipeline.** APMs, framework exceptions, SQL binds, stdout, alert bots, and vendor collectors replicate data outside app loggers.
- **Erasure and retention span every replica.** Quarantine, evidence vaults, logs, backups, caches, tickets, and exports all belong to the data lifecycle.
- **Zero observed errors never equals safety.** Scanner or validator `CHECK_ERROR/MISSING_RESULT` represents a coverage gap, never PASS.
- **Privacy and data quality are independent gates.** Even when all six dimensions (**completeness, validity, accuracy, consistency, uniqueness, timeliness**) pass, data remains blocked without authorized permissions, policies, and disclosure approvals.
- **A trustworthy DQ platform balances strong investigative evidence with zero self-inflicted leaks**—proven continuously through testing, access control, auditing, operational discipline, and clear ownership.
