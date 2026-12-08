# Import result reporting

## 1. Import result reporting is part of business security

An import process does not end when a CSV is read or a processing loop finishes. Users also need to know which records were applied, which were rejected, which data remains unprocessed, and whether the next step is safe.

If a report says “failed” while part of the data committed, users may re-upload the file and cause duplicate orders, double inventory credits, or repeated payments. If a report says “success” before the transaction commits, users may approve downstream steps on data that does not actually exist. If error messages return information from another tenant, the report itself becomes a data leakage channel.

**Import result reporting** is the mechanism for publishing confirmed outcomes of an import, at both the job level and per-record level, in accordance with access controls and business transaction semantics.

Within business logic security, a good report must guarantee three things:

- Outcomes reflect confirmed business effects, distinct from validation, projections, and in-progress states.
- Retries, parallel processing, and mid-run failures do not double-count results or hide committed changes.
- Viewers receive only authorized information, in a format that introduces no new vulnerabilities in the UI or exported files.

Statuses, error codes, and schemas in this lesson represent an illustrative design. Production systems must choose a consistent contract, publish its semantics clearly, and enforce it in both backend and UI.

## 2. Finalize the apply mode before designing notifications

Suppose an inventory management system allows importing stock adjustments per tenant and warehouse. Each record contains product code, target warehouse, adjustment quantity, and reference code. Certain adjustment levels require approval; users may not adjust stock in warehouses outside their managed scope.

This feature can support multiple processing modes:

| Mode | Business commitment | What the report must state clearly |
|---|---|---|
| `VALIDATE_ONLY` | Validate only, apply no business changes | How many records passed checks; never call this imported count |
| `ALL_OR_NOTHING` | Entire promised business dataset succeeds or rolls back together | Whether the whole set committed; valid records may still remain unapplied |
| `PARTIAL` | Each processing unit has an independent transaction | Which records committed, were rejected, remain unprocessed, or are undetermined |
| `CHUNKED` | Each group of records is one transaction unit | Which groups committed, which rolled back; never imply whole-file atomicity |

A chunked import cannot be described as `ALL_OR_NOTHING` if earlier chunks already committed and the system lacks a business mechanism guaranteeing complete rollback. Compensation is itself a process that can fail and requires its own state; it does not turn independent transactions into a single transaction.

An “all-or-nothing” commitment must specify its scope. It may cover only tables in one database, without covering sent emails, written files, or commands dispatched to a payment service. If an import triggers external side effects, reports must distinguish recording the business command from completing the external effect.

Processing mode must be validated and stored on the job by the server. Never let clients alter the mode after approval, or switch from “validate only” to “apply” merely by changing a status parameter in a report-fetch request.

## 3. Establish invariants for data and outcomes

For the stock adjustment example, critical invariants include:

| Invariant | Enforcement measure | Corresponding report outcome |
|---|---|---|
| Affect only authorized tenant and warehouse | Object-level authorization at apply time | Safe rejection when object usage is unauthorized |
| Never bypass required approval | State machine and approval bound to content version | `AWAITING_APPROVAL` never described as applied data |
| Each logical adjustment executes once within promised scope | Idempotency and business constraints | Retry returns original result without re-adding quantity |
| Business effect and durable outcome must match | Same transaction when sharing database | Record `APPLIED` only when the change commits alongside the outcome |
| Never declare completion while operations remain uncertain | Finalizer, checkpoints, and reconciliation | Expose a verifying state instead of guessing failure |
| Statistics partition records, not attempts | Outcome ledger with unique key per record | Retries never push success count above record count |
| Reports never exceed the current reader's permissions | Authorization on summary, details, and file downloads | Job owner does not automatically retain read rights forever |

A record exceeding a quota should never merely be flagged as an error in the report while the change was still applied. Outcomes must be the consequence of business controls, not decorative labels attached after writing data.

## 4. Design job-wide states and per-record outcomes

### 4.1. Job state reflects degree of confirmation

A simplified state machine for imports might look like:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> AWAITING_APPROVAL: approval required
    VALIDATING --> PROCESSING: permitted to apply
    VALIDATING --> VALIDATED: validate-only mode
    VALIDATING --> REJECTED: request ineligible
    AWAITING_APPROVAL --> PROCESSING: exact version approved
    AWAITING_APPROVAL --> REJECTED: request denied
    PROCESSING --> RECONCILING: operation outcome uncertain
    RECONCILING --> PROCESSING: verified and permitted to continue
    PROCESSING --> COMPLETED: all records resolved
    PROCESSING --> STOPPED: error or cancel after confirming processed part
    RECONCILING --> STOPPED: reconciled and stopped
```

In this model, `COMPLETED` means the input set within the contract has been processed and resolved; it still needs a `completionOutcome` to distinguish all-applied from having rejected records. `STOPPED` must state the reason, committed portions, and unprocessed portions. Never display green checkmarks or “100% succeeded” merely because the worker stopped running.

Awaiting-approval and validation states are not applied-data states. If the UI offers a “Resume” button, the corresponding endpoint must still check current permissions and state; viewing a report does not constitute approval.

### 4.2. Per-record outcomes must distinguish effects

An illustrative set of outcomes:

| Outcome | Semantics |
|---|---|
| `APPLIED` | The record's business change committed per the apply contract |
| `REJECTED` | Record rejected by validation or business rules; no change from that record committed |
| `SKIPPED` | Intentionally not applied per published rules, e.g., unchanged data when business rules permit skipping |
| `NOT_APPLIED` | Not applied due to halt, cancellation, or group/job-level rollback; does not imply record data is invalid |
| `PENDING` | Record identified but processing not yet started |
| `IN_FLIGHT` | An attempt is currently processing, no final outcome yet |
| `UNRESOLVED` | Not yet confirmed whether the effect committed; reconciliation required |

Never label a record `REJECTED` merely due to a worker timeout. A caller-side timeout does not prove the database transaction did not commit. Likewise, a record that passed validation but rolled back with the whole file must be `NOT_APPLIED` or equivalent, not `APPLIED`.

`SKIPPED` requires an explicit reason code. An unauthorized record must be rejected per policy, never hidden under a “skipped successfully” label. Retrying an already-applied record should return the original `APPLIED` outcome; do not turn it into `SKIPPED` and obscure actual business effects.

### 4.3. Count against a consistent snapshot

Let `D` be the number of identified data records. If every record falls into exactly one outcome bucket at a given report version, maintain the invariant:

```text
D = applied + rejected + skipped + notApplied
    + pending + inFlight + unresolved
```

When a job is announced as fully resolved, `pending`, `inFlight`, and `unresolved` must equal 0. If the parser has not finished reading the file, `D` is only the identified count so far, not the final total record count.

Counting conventions must specify whether headers, blank lines, multi-line records, or syntax errors are counted. For CSV, logical record count does not always equal physical line count because a cell can contain newlines. If the parser cannot determine record boundaries after a severe syntax error, report a file-level error and leave the total unknown rather than inventing a remaining row count.

Counters must be computed from the same snapshot or aggregation version. Reading `applied` before a batch and `pending` after that batch can cause sums to mismatch even when each individual query is accurate.

## 5. Identify records stably and prevent double counting

### 5.1. Separate file, job, record, and attempt

A useful identification model includes:

- `importJobId`: a server-accepted import request.
- `sourceVersion`: frozen source version bound to an immutable file or staging snapshot.
- `sourceRecordId`: stable post-parse record identifier within that exact source version.
- `businessOperationKey`: business operation key if deduplication must span beyond a single job.
- `attemptId`: one processing attempt; multiple attempts may resolve to one record outcome.
- `resultVersion`: published result version, keeping summaries, detail pages, and report files aligned.

A unique key for the outcome ledger could be `(tenantId, importJobId, sourceVersion, sourceRecordId)`. Record sequence numbers are suitable only when the parser and input content are frozen. When a user edits a file, it must be a new version or a new job with a clearly declared relationship.

File checksums identify source bytes, but they do not authenticate import permissions or prove two requests share the same business intent. The same file can be used with different mappings, tenants, modes, and timestamps. Never use file hashes alone as a system-wide idempotency key.

### 5.2. Distinguish in-job duplicates from business duplicates

Suppose records 12 and 28 adjust the same product. They may be two valid operations or duplicate data to reject, depending on the contract. Never silently merge them solely because they share a product code or similar payload.

Conversely, when a user re-uploads the whole file after a network error and creates a new job, a unique constraint by `importJobId` does not stop duplicate business effects. If business rules dictate each adjustment code applies only once, enforce a `businessOperationKey` in the right tenant/business scope with durable constraints.

At the request level, idempotency keys must bind to tenant, principal or suitable authorization domain, operation type, and normalized content fingerprint. Resending the same key with different content must return a conflict; never silently alter the file, mapping, or mode of an existing job.

When reading prior results via an idempotency key, the system must still verify current permissions. An anti-duplicate key is not a capability permitting someone to read another person's report.

## 6. A result reporting API contract

### 6.1. Summary does not hide rejected portions

The example below describes a `PARTIAL` job that finished processing 1,000 data records:

```json
{
  "importJobId": "import-734",
  "mode": "PARTIAL",
  "state": "COMPLETED",
  "completionOutcome": "WITH_REJECTIONS",
  "resultVersion": 8,
  "sourceVersion": 1,
  "discoveryComplete": true,
  "totalRecordCount": 1000,
  "counts": {
    "applied": 950,
    "rejected": 40,
    "skipped": 10,
    "notApplied": 0,
    "pending": 0,
    "inFlight": 0,
    "unresolved": 0
  },
  "businessEffect": "COMMITTED_PER_RECORD",
  "completedAt": "2026-11-22T07:15:40Z",
  "reportArtifact": {
    "state": "GENERATING"
  },
  "errorDetails": {
    "totalRejectedRecords": 40,
    "returnedRecords": 2,
    "truncated": true,
    "nextCursor": "opaque-cursor-2",
    "items": [
      {
        "sourceRecordId": "record-31",
        "recordNumber": 31,
        "outcome": "REJECTED",
        "errorCode": "QUANTITY_OUT_OF_ALLOWED_RANGE",
        "field": "adjustmentQuantity",
        "message": "Adjustment quantity is outside the allowed range.",
        "retryAdvice": "CORRECT_AND_RESUBMIT"
      },
      {
        "sourceRecordId": "record-57",
        "recordNumber": 57,
        "outcome": "REJECTED",
        "errorCode": "REFERENCE_NOT_USABLE",
        "field": "warehouseCode",
        "message": "The provided warehouse cannot be used for this operation.",
        "retryAdvice": "REVIEW_REFERENCE_OR_PERMISSION"
      }
    ]
  }
}
```

An appropriate user message is: “Finished processing: 950 records applied, 40 rejected, 10 skipped per rules. Detail file is being generated.” Never display “Successfully imported 1,000 records.”

`reportArtifact.state` is independent of business processing state. A report renderer failing to build a file does not turn 950 committed changes into failures. Retry report generation, not the import itself.

`recordNumber` in the example is the zero-header-excluded data record index, not necessarily the line number in a text editor. To help users locate rows, optionally include sheet name and starting line per the parser, subject to appropriate disclosure limits.

### 6.2. Use stable error codes and scoped advice

`errorCode` serves machine handling, documentation, and message localization. `message` is for humans; its text can vary by language and must not be parsed to drive retry logic.

Common error categories:

| Category | Example codes | Appropriate action |
|---|---|---|
| Input structure | `MISSING_REQUIRED_COLUMN`, `INVALID_VALUE_FORMAT` | Fix data or mapping; create new version/job per contract |
| Business rules | `APPROVAL_REQUIRED`, `QUANTITY_OUT_OF_ALLOWED_RANGE` | Satisfy business precondition or adjust request |
| Permissions/object | `REFERENCE_NOT_USABLE`, `ACTION_NOT_ALLOWED` | Check granted scope; do not auto-retry to probe objects |
| Duplicate operation | `BUSINESS_OPERATION_ALREADY_APPLIED` | Look up authorized existing outcome; do not reapply |
| Update conflict | `TARGET_VERSION_CONFLICT` | Re-read data and re-evaluate operation intent |
| Transient infrastructure | `PROCESSING_TEMPORARILY_UNAVAILABLE` | Controlled retry after confirming no duplicate effect |
| Uncertain outcome | `OUTCOME_RECONCILIATION_REQUIRED` | Wait or trigger reconciliation by original identifier |

Avoid exposing only `retryable: true` without stating the retry level. Polling status, retrying an internal attempt, fixing and resubmitting failed records, and re-uploading the entire file are completely different actions. The backend enforces apply conditions; advice in a report is never permission to skip checks.

## 7. Commit changes and outcomes together

### 7.1. Per-record processing pattern

In `PARTIAL` mode where business data and the outcome ledger share a database, a single record's transaction should encompass verifying processing authority, applying the change, saving the outcome, and writing outbox events if needed.

The following Java pseudocode illustrates that boundary. Methods are design contracts, not a ready-made library:

```java
public RowResult processRow(
        VerifiedWorkerContext worker,
        RowIdentity identity) {

    return tx.required(() -> {
        ImportJob job = jobs.lockAndVerifyProcessingLease(
                worker, identity.jobId());

        RowLedger row = ledger.lockOrCreate(
                job.tenantId(), identity);

        if (row.hasConfirmedFinalResult()) {
            return row.finalResult();
        }

        StagedRecord input = staging.loadImmutable(
                job.sourceVersion(), identity.sourceRecordId());

        RowDecision decision = rules.evaluate(
                job, input, worker, clock.instant());

        if (!decision.allowed()) {
            RowResult rejected = row.markRejected(
                    decision.publicErrorCode());
            outbox.append(events.rowRejected(job, rejected));
            return rejected;
        }

        AppliedChange change = domain.applyAllowed(
                job, input, decision);

        RowResult applied = row.markApplied(change.reference());
        outbox.append(events.rowApplied(job, applied));
        return applied;
    });
}
```

For this pattern to be sound, satisfy these conditions:

- `lockAndVerifyProcessingLease` authenticates the worker, tenant, job state, and current attempt's authority. Stale workers must not continue committing after a lease is superseded or cancellation takes effect per contract.
- `lockOrCreate` handles races when the ledger row does not yet exist, backed by an appropriately scoped unique constraint. In-memory checks or simple “not found” queries are insufficient.
- Staging must remain immutable after approval; required mappings and policy versions bind to the job. A warehouse code in the file cannot override the job's trusted tenant.
- `rules.evaluate` verifies object-level permissions, approval conditions, and business invariants—not just numeric formatting.
- Conditions that can mutate between check and write need locks, version checks, or conditional database writes. An authorization check call does not automatically create atomicity with external services outside the database.
- `domain.applyAllowed`, ledger outcome, and outbox share the same transaction. If any mandatory part cannot commit, `APPLIED` must never be announced.
- All external side effects need separate mechanisms such as outbox and target idempotency. Never send emails or call payment gateways directly assuming database rollback will undo them.

Locking the job in the pseudocode simplifies exposition but may serialize per-job processing. High-concurrency systems can use alternative lease/fencing designs, provided stopping the job and committing records follow deterministic contention rules.

### 7.2. Do not catch all exceptions and record “failed row”

A dangerous pattern is:

```text
try:
    write business change
    increment success counter
catch any error:
    write failed record
continue
```

An SQL error can put the transaction into an uncommittable state; changes may have rolled back, or the commit outcome may be unknown on connection loss. You cannot simply catch the exception and keep writing reliable outcomes inside the broken transaction.

Predictable business rejections should be modeled as pre-effect decisions, or handled with transactions/savepoints having clear semantics. Infrastructure errors must flow through dedicated orchestration paths. Never increment success counters prior to commit, and never equate loop iterations executed with changes applied.

### 7.3. Handling lost commit acknowledgments

Suppose the database commits both the change and ledger entry, but the connection drops before the worker receives the ACK. If the worker immediately marks failure and retries under a new key, stock could be adjusted again.

The solution is preserving the original identifier, reconciling against the ledger or business operation key via a suitably consistent read source, and returning the confirmed outcome. When uncertain, use an orchestration state like `RECONCILING`; never overwrite a potentially committed final outcome with a speculative `REJECTED`.

If a reconciliation query hits a lagging replica, “not found” is insufficient to conclude uncommitted. Retries must obey the same idempotency and concurrency controls even after a reconciliation read finds nothing.

## 8. Finalizing results and managing report versions

### 8.1. Finalizers must wait for effects to resolve

For parallel jobs, the finalizer must verify:

1. Source discovery and classification finished, or stopped intentionally with unread scope stated clearly.
2. No valid attempts remain capable of committing outside the aggregated result set.
3. Uncertain operations have been reconciled; if any remain, the job is not yet declared resolved.
4. The summary is built from the durable outcome ledger, counting each record once and satisfying count invariants.
5. Summary version and completion status are persisted consistently; completion events are durably recorded per audit commitments.

When a user clicks cancel, do not immediately mark all running records as `NOT_APPLIED`. Block new work acquisition, identify attempts still holding commit authority, and wait for or reconcile running portions. Committed records must keep their applied outcomes unless a separate compensation workflow completes and is clearly reported.

### 8.2. Downloadable reports are derived products

A renderer reads a finalized outcome snapshot to produce CSV, JSON, or UI tables. Report files should carry `importJobId`, `resultVersion`, filters, schema, and generation timestamp. If a file contains only error rows, label it clearly as an error report, not the full input dataset.

If the summary is version 8 while the CSV pulls mutable data from version 7, users may fix or resubmit the wrong records. Pin one consistent version across summary, pagination, and artifacts; if a snapshot cannot be retained, prompt for refresh rather than silently mixing versions.

Pagination cursors must be tamper-protected and bound to the job, version, and active filters. Even with a valid cursor, every request must check current permissions; cursor signatures do not replace authorization.

Capping returned error rows is necessary to avoid oversized payloads. However, include `truncated`, total rejected record count, and how to view the rest. A report returning only the first 100 errors must not lead the UI to claim only 100 errors exist. Field-level errors also do not equal rejected record count: one record may have multiple errors.

If file generation fails due to size or renderer errors, preserve confirmed business outcomes and report artifact status separately. The renderer can retry on the same version without re-executing business changes.

## 9. Protecting read access and preventing leaks via error messages

### 9.1. Authorize every result-retrieval path

Endpoints such as the following all require checks against the job, tenant, and active sharing policies:

```text
GET /imports/{jobId}
GET /imports/{jobId}/results
GET /imports/{jobId}/error-report
GET /imports/{jobId}/report-download
```

Do not protect only the main page while leaving report files at public URLs. Upload permissions, apply permissions, and detailed error-read permissions may differ. Someone who created a job but transferred departments or had permissions revoked does not automatically retain report-read access.

Summaries, details, searches, pagination, and artifact downloads must enforce matching policies. Counts, filenames, and timestamps can also leak another tenant's activity even without individual record contents.

If the application issues signed URLs, recognize that such URLs are bearer capabilities for their validity window. Revoking permissions in the application does not necessarily invalidate already-issued URLs immediately. Where immediate permission enforcement is required, use online-checked download endpoints or real revocation supported by the serving tier.

For sensitive reports, apply cache policies like `Cache-Control: no-store` on appropriate responses alongside consistent proxy/CDN configuration. Cache headers do not replace access control or delete copies already saved by an authorized downloader.

### 9.2. Do not turn import errors into object enumeration oracles

Suppose a tenant A user enters a warehouse code belonging to tenant B. A message like “This warehouse exists in tenant B and is managed by employee X” leaks unauthorized information. Public responses can return `REFERENCE_NOT_USABLE`; diagnostic details stay in permission-restricted internal channels.

Not all errors need obfuscation. Someone authorized for their own warehouse may need to know a required field is missing or quantity exceeded a published limit. Detail levels should depend on read permissions and error category, not merely whether the caller is authenticated.

For unexpected errors, return a safe message and investigation reference ID; never return stack traces, SQL, internal table names, server paths, or driver messages. Separating user responses from internal diagnostics is covered in [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html).

Internal channels also need data minimization: do not log entire input rows, tokens, payment info, or request bodies merely because an error needs investigation. `supportReference` must be a reference ID, not a key granting anyone who knows it access to diagnostics.

## 10. Error reports are untrusted output

### 10.1. Do not echo raw input files verbatim

Importers often want to download an “error rows” file, fix it, and resubmit. However, that file can repeat personal data, spreadsheet formulas, or HTML supplied by others. Decide explicitly which fields truly belong in the report.

A risk-reducing design might include only:

- Record identifier and canonical source position.
- Error code, allowlisted field name, and safe description.
- Authorized reference key or masked value when disambiguation is needed.
- Remediation instructions, source version, and result version.

Never embed full raw values inside `message`. A multi-megabyte “notes” field can bloat reports; a field holding secrets can be copied into logs, APM, or support emails if unbounded from the outset.

### 10.2. CSV injection and HTML content

A cell containing `=1+1` is a benign example showing how spreadsheet software can interpret data as formulas. Untrusted data copied into error files can cause formula injection when support staff or administrators open the file.

Proper CSV quoting protects cell boundaries, but does not automatically render formulas as plain text. Behavior depends on the application, locale, and save/reopen cycles. OWASP notes leading-character variants and that certain escaping approaches become unsafe once files are re-saved. [OWASP CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection)

Therefore, choose explicit formats and reader contracts. When generating typed workbooks, untrusted text fields must be written as text cell types, not via formula APIs. For CSV, apply neutralization policies suited to supported clients, use proper serializers, and test save/reopen round-trips. Never claim adding double quotes alone solves every case.

If spreadsheet safety cannot be guaranteed, offer structured JSON reports or a safe viewer UI for untrusted text fields. Alternative formats still require authorization and proper output encoding.

In web UIs, render messages and values via the framework's text/escaping mechanisms rather than concatenating HTML. Download filenames must also be server-generated or sanitized against an allowlist; never use raw upload names in paths or headers.

### 10.3. Never treat edited error files as trusted data

An error file containing added columns like `approved=true` or `originalRowStatus=REJECTED` must never control outcomes of a subsequent import. When a user edits and resubmits, it remains untrusted input: re-validate schema, permissions, scope, approvals, version conflicts, and idempotency.

If supporting “retry rejected records,” the server must determine the retryable set from its own outcome ledger. Never trust client-tagged lists, and never retry already-applied records merely because they appear in a new file.

## 11. Interpreting commonly confused scenarios

### 11.1. Whole-file rollback

A file has 100 records: 97 pass validation and 3 violate rules. Under `ALL_OR_NOTHING`, if zero changes are applied, an accurate report is:

```text
Mode: ALL_OR_NOTHING
Result: No business changes applied
Applied: 0
Rejected due to data errors: 3
Not applied because the overall request was ineligible: 97
```

You may additionally provide `validationPassedCount=97`, but never display it as successfully imported count. If a system-level error occurs after validation, use appropriate codes and outcomes rather than misattributing errors to three rows as in this example.

### 11.2. Partial import followed by worker halt

With 1,000 identified records—400 committed, 20 rejected, and 580 unprocessed—the system must not say “import failed, please re-upload everything.” After blocking remaining attempts from committing and confirming outcomes, it can report:

```text
Processing stopped; committed changes were retained.
Applied: 400
Rejected: 20
Not applied due to processing halt: 580
Next action: resume the original job or resubmit the server-permitted subset.
```

If records with uncertain outcomes remain, do not lump them all into the 580 `NOT_APPLIED` records. Keep the `UNRESOLVED` bucket and reconciling status until resolved.

### 11.3. Validation succeeds but data changes before apply

A dry run confirms a product is at version 8 and the warehouse has quota remaining. When the real import runs, the product may be at version 9 or warehouse permissions may have been revoked. Dry-run outcomes describe conditions at check time only; they do not hold locks or grant long-lived permissions.

To ensure an approval applies to the exact dataset, bind approval to source, mapping, scope, and requested version. At execution time, still verify current required conditions; report `TARGET_VERSION_CONFLICT` or an appropriate reason instead of using an old validation report to bypass checks.

### 11.4. Data committed while notifications remain pending

A stock adjustment commits alongside an outbox command to send notifications. If the import contract commits only to recording stock changes, the record may be `APPLIED` with a separate notification status of `PENDING_DELIVERY`. Do not turn this into a data import failure and tell users to rerun the stock adjustment because an email was not sent.

If the business contract requires the target service's effect to complete before considering it done, track workflow states and target confirmation. The term `APPLIED` must be defined accordingly; never inflate guarantees through wording in reports.

## 12. Observability, reconciliation, and retention

User results and audit logs serve different purposes. Results help fix data and understand effects; audits explain who initiated, who approved, who executed, under what scope, and who viewed/downloaded reports. Never return raw internal audit logs as user reports.

Useful operational signals include:

| Signal | What to investigate |
|---|---|
| `applied` exceeds identified record count | Counting by attempts, duplicate ledger entries, or broken aggregation |
| Job completed with `IN_FLIGHT`/`UNRESOLVED` remaining | Finalizer ran early or lost lease control |
| Business effect exists without matching outcome | Missing shared transaction or write path bypassing ledger |
| Summary mismatches detail file | Mixed snapshots, wrong `resultVersion`, or renderer using wrong filters |
| Frequent cross-tenant job lookups | Possible object probing; investigate alongside client errors and legitimate activity |
| Frequent retries creating new jobs after network errors | Flawed idempotency contract or misleading user guidance |
| Error report artifact takes longer than SLA | Isolated renderer/storage issue, not necessarily import business logic failure |

Count reconciliation alone does not prove data correctness: 400 changes to the wrong warehouse can still match 400 `APPLIED` outcomes. Link each effect to record identifiers and trusted business references, and enforce tenant/scope invariants at write time.

Retention periods for uploaded sources, staging, ledgers, report files, and audit logs may differ. Deleting original files must not break the ability to return outcomes within the promised retry window. Deleting deduplication keys too early can permit duplicate effects; retention must fit the idempotency domain and business rules.

Conversely, do not keep sensitive data inside error files indefinitely. Limit retention, enforce read authorization, manage copies, and clarify what remains retrievable after artifacts expire. Expired downloadable results should be reported as expired per policy rather than pretending an import never happened.

## 13. Scenarios to test during implementation

The following scenarios describe guarantees to verify in a real system; they are not test results from this lesson.

| Scenario | What to verify |
|---|---|
| Two workers pick up the same record | One business effect and one logical outcome, not double-counted |
| Same request key with different file or mapping | Returns conflict; does not alter old job content |
| Commit succeeds but worker loses ACK | Reconciles original identifier; neither reapplies nor reports false rejection |
| Database rolls back after building in-memory results | Zero durable `APPLIED` rows or fake success summary |
| `ALL_OR_NOTHING` has one invalid record | Total `applied` equals 0 within promised scope |
| `PARTIAL` stops after several committed records | Accurately reports retained and unapplied portions; never suggests unguarded whole-file replay |
| User cancels while worker is committing | Outcome obeys defined contention rules without hiding committed effects |
| Dry run completes, then permissions or data change | Execution re-checks; reports conflict or rejection appropriately |
| Accessing another tenant's job or artifact | Leaks no details, counts, filenames, or content |
| Looking up an unauthorized object code | Message leaks neither existence nor out-of-scope owner |
| Report contains HTML or formula-like content | Rendered as data without unintended formula execution on supported clients |
| Hundreds of thousands of errors | Payloads and artifacts are bounded; truncation and totals reported accurately |
| One record has three field-level errors | Does not inflate rejected record count to three |
| Parser stops mid-way through a multi-line record | Does not fabricate record totals or source positions |
| User alters cursor or loses permission between pages | Cannot read out-of-scope data; report versions never mixed |
| Renderer fails after import commits | Report generation retries independently without re-running business changes |
| Resubmitting error file with fake approval column | Server ignores or rejects invalid field and re-enforces required controls |

Testing transactions, unique constraints, lost ACKs, and leases requires suitable integration environments. A unit test verifying `setStatus("SUCCESS")` was called does not prove outcomes match commits. When testing failures, inspect business data, ledger, summary, and artifacts simultaneously rather than checking only the HTTP response.

## 14. Decisions to clarify before publishing reports

Before releasing the feature, ensure you can answer:

1. Which transactions or business effects does “applied” cover, and how does it differ from validation and external effects?
2. When an import stops mid-way, which authoritative source determines committed vs. uncertain portions?
3. How are records, attempts, and business operations identified so retries neither double-count nor double-write?
4. Which source version, mapping, and scope does an approval bind to; how are post-dry-run changes handled?
5. Do summaries, pagination, and downloadable files share the exact same `resultVersion`?
6. Who is permitted to view summaries, raw data, and diagnostics; are permissions re-checked on report download?
7. Which error codes are public, which are internal-only, and at what level does retry advice apply?
8. When a result file is truncated, expired, or not yet generated, how is the user accurately informed?

Trustworthy import result reporting enables users to take next steps without duplicating or omitting business effects. To achieve this, outcomes must be built from commit evidence, bound to the exact scope and version, and protected with the same rigor as the data the import modifies.
