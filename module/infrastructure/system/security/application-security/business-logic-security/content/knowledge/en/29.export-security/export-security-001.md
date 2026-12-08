# Export eligibility: determining conditions for exporting data

In the **Export Security** chapter, export eligibility is the set of conditions that determines whether a subject is allowed to request exporting a specific dataset, whether the system is allowed to generate that file, and who is allowed to download the result. The decision depends on the object, data fields, purpose, state, limits, and time of execution; it is not merely a role named `EXPORT`.

In the business logic security module, an export feature can turn single-record read access into the ability to retrieve a large dataset, keep a copy, or send it elsewhere. If a background job blindly trusts an `eligible=true` flag or uses a worker's broad technical privileges, the caller can cross tenant boundaries, retrieve additional sensitive columns, or continue downloading after the relevant permissions have expired or been revoked.

This lesson uses the example of exporting an expense request report within a tenant. The illustrative policy only provides private file downloads; sharing with others or sending to an external system are actions that require separate policies.

After this lesson, you will be able to:

- Distinguish view permissions from export permissions by scope and purpose.
- Design conditions at request creation, file generation, and file download time.
- Bind approvals to the exact export plan and avoid accepting self-asserted evidence from the client.
- Control row counts, columns, size, destinations, and cumulative limits.
- Handle permission changes, snapshots, retries, and stale workers.
- Test file contents along with the result access authorization paths.

## 1. Permission to read one record does not determine full export rights

Suppose a user is allowed to view requests in department A. A full data export endpoint can introduce differences in:

- The number of objects retrieved in one request and the total amount of data across multiple requests.
- The column set: the UI only shows basic data, while the file also contains payout bank accounts.
- Copy retention duration and re-download capability.
- Recipients or destination systems.
- Purpose and additional approval workflows.

Therefore, you must not infer permission to export an entire tenant or all columns of an entity from permission to read a single row.

At the same time, export limits alone cannot prevent all ways of copying data that a user is already allowed to read. If an authorized user has already received the content, a server-side permission change cannot retrieve the copy they saved locally. The goal must be stated accurately: controlling export paths, data volume, new access, and consequences that the system can still manage.

Do not treat the presence or absence of an export button in the UI as the final source of decision. Both the API and workers must enforce the same authoritative boundaries.

## 2. Eligibility spans multiple dimensions of the same request

| Evaluation dimension | Question |
| --- | --- |
| Subject | Who is the actual actor, are they active, and do they have a sufficient authentication assurance level? |
| Tenant and objects | Which set of records falls within the permitted scope? |
| Data fields | Which columns are permitted for export for this task? |
| Purpose | Is the task or case valid, and is the actor allowed to handle it? |
| State | Are the records, job, and evidence in an appropriate state? |
| Volume | Are rows, bytes, duration, and quota within limits? |
| Approval | Does this plan require an independent reviewer, and is there sufficient evidence? |
| Format, destination | Is it permitted to export in this format and deliver to this destination? |
| Time | Until when are permissions, evidence, snapshots, and files valid? |

All dimensions must match the same plan. Do not combine the scope of one grant, the column set of another grant, and the largest limit from elsewhere to synthesize a capability that no basis actually allows.

Limit numbers must be based on policy and system capacity. For example, a maximum of 500 rows in one flow is merely an illustrative contract, not a claim that 500 rows are always low-sensitivity or always cheap.

## 3. Define three decisions at three points in time

A job can outlive the initial request. You need to separate:

```text
mayRequestExport  → is opening an export request under this plan allowed?
mayGenerateFile   → at execution time, are conditions sufficient to generate this exact file?
mayDownloadFile   → at download time, is the caller allowed to receive the entire file content?
```

The permission types at each point may differ. Someone permitted to create a job is not necessarily permitted to share the file; someone allowed to view an artifact under policy is not necessarily allowed to create a new job with the same scope.

In the example, the system checks validity at all three boundaries. Download permission must cover the artifact's contents under the current permission contract; a `READY` record is not automatically a permanent read right.

If the product chooses a capability model or a different permission model for historical snapshots, it must clearly state the expiration and revocation mechanism. Do not let such semantics emerge accidentally because a worker caches an allow flag and reuses it indefinitely.

```mermaid
flowchart TD
    A["Actor proposes request"] --> R["Check permissions and export plan"]
    R --> P{"Approval required?"}
    P -->|Yes| V["Independent reviewer examines exact snapshot"]
    P -->|No| Q["Enqueue with limits"]
    V --> Q
    Q --> G["Re-check and generate private file"]
    G --> F["Publish artifact after mandatory checks"]
    F --> D["Check download permission and artifact validity"]
```

## 4. Example policy for an expense request report

Suppose a basic export flow has the following rules:

- The actor has export permission within the tenant and assigned departments.
- Only export records in states permitted for the report type; this example uses records finalized under policy.
- Basic columns may include request code, submission date, amount, currency, and state.
- Payout bank accounts or tax identifiers require sensitive export permission and independent approval.
- There is a per-request row limit along with an aggregate quota per actor or tenant.
- Only supported formats and private downloads are accepted.
- The data recipient on this path is the authorized caller downloading the artifact.
- Once expired, cancelled, or no longer proven to have sufficient permissions, do not grant a new download outside the contract.

These are illustrative choices. Another system might allow exporting drafts in a specific workflow, or disallow certain fields even with a reviewer. You must define the real policy instead of assuming all data is exportable as long as the role is sufficient.

The client must not mark a record as exportable itself, declare a reviewer itself, or set `includeSensitive=true` to turn a basic plan into a plan with broader authority.

## 5. Create a well-defined export plan

The plan should cover the data that determines scope:

```text
tenant, actual actor, and authorization context
report type
normalized filters and permitted object scope
column set and projection definition
snapshot, selection, or current data semantics
format and delivery method
verified purpose and case if required
row, byte, and related resource ceilings
policy version, expiration, and approval requirements
```

A client filter is not an authoritative scope on its own. The server must reconcile or intersect it with the set permitted by contract, rather than using an arbitrary `departmentId` to query with broad worker credentials.

If narrowing the scope changes the meaning of the report, reject it or clearly present the plan that was actually accepted. Do not claim "all requested data" while silently dropping important parts.

A client choosing a historical time range also does not prove they have permission to read data from that time. Access to historical data or snapshots must be determined separately.

## 6. API contract only accepts proposed intent

Example:

```http
POST /expense-export-jobs
Idempotency-Key: expense-export-close-202611-01
Content-Type: application/json

{
  "reportType": "CLOSED_EXPENSES",
  "filters": {
    "departmentId": "department-a",
    "period": "2026-11"
  },
  "columns": ["REQUEST_CODE", "AMOUNT", "CURRENCY", "STATE"],
  "format": "CSV",
  "requestedRowLimit": 500,
  "purposeCode": "MONTHLY_RECONCILIATION",
  "caseId": "case-17"
}
```

The server validates the actor, tenant, case, time period, column permissions, source state, and limits. `purposeCode` only expresses the proposed purpose; it is not a client-written grant of authorization.

Do not accept `eligible`, `approved`, `approvedBy`, `requesterId`, or an arbitrary storage path as a basis for authorization. Do not accept SQL, a table name, or an unbounded condition graph for the worker to execute.

A job requiring approval may be created in `PENDING_APPROVAL`. A job not requiring approval may enter `QUEUED`. In both cases, accepting the request does not mean the file has been generated or the caller has been granted a download URL.

## 7. Java illustration: checking columns and limits before creating a plan

The snippet uses Java 16+ records. `ExportCapabilities` is the result of server policy established for the exact actor, tenant, and task; it must not be bound from the request body. The example only prepares the projection and limits, and does not yet grant permission to generate or download the artifact.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

enum ExportColumn {
    REQUEST_CODE,
    SUBMITTED_AT,
    AMOUNT,
    CURRENCY,
    STATE,
    REQUESTER_NAME,
    BANK_ACCOUNT_NUMBER,
    TAX_IDENTIFIER
}

enum ExportFormat {
    CSV, XLSX
}

enum PreparationDecision {
    ELIGIBLE_TO_REQUEST,
    NEEDS_INDEPENDENT_APPROVAL
}

record ExportInput(
        Set<ExportColumn> columns,
        ExportFormat format,
        int requestedRowLimit) {
}

record ExportCapabilities(
        boolean requestAllowed,
        boolean purposeValidated,
        Set<UUID> departmentScope,
        Set<ExportColumn> allowedColumns,
        Set<ExportFormat> allowedFormats,
        int maxRows) {
}

record PreparedProjection(
        Set<UUID> departmentScope,
        Set<ExportColumn> columns,
        ExportFormat format,
        int rowLimit,
        PreparationDecision decision) {
}

final class ExportProjectionPolicy {
    private static final Set<ExportColumn> REVIEW_REQUIRED = Set.of(
            ExportColumn.BANK_ACCOUNT_NUMBER,
            ExportColumn.TAX_IDENTIFIER);

    private ExportProjectionPolicy() {
    }

    static PreparedProjection prepare(
            ExportCapabilities capabilities, ExportInput input) {
        Objects.requireNonNull(capabilities);
        Objects.requireNonNull(input);
        require(capabilities.requestAllowed(), "EXPORT_NOT_ALLOWED");
        require(capabilities.purposeValidated(), "PURPOSE_NOT_VALIDATED");

        Set<UUID> scope = Set.copyOf(capabilities.departmentScope());
        Set<ExportColumn> columns = Set.copyOf(input.columns());
        Set<ExportColumn> allowed = Set.copyOf(capabilities.allowedColumns());
        Set<ExportFormat> formats = Set.copyOf(capabilities.allowedFormats());

        require(!scope.isEmpty(), "NO_EXPORT_SCOPE");
        require(!columns.isEmpty() && allowed.containsAll(columns),
                "EXPORT_COLUMN_NOT_ALLOWED");
        require(input.format() != null && formats.contains(input.format()),
                "EXPORT_FORMAT_NOT_ALLOWED");
        require(capabilities.maxRows() > 0
                && input.requestedRowLimit() >= 1
                && input.requestedRowLimit() <= capabilities.maxRows(),
                "EXPORT_ROW_LIMIT_EXCEEDED");

        boolean needsReview = columns.stream().anyMatch(REVIEW_REQUIRED::contains);
        PreparationDecision decision = needsReview
                ? PreparationDecision.NEEDS_INDEPENDENT_APPROVAL
                : PreparationDecision.ELIGIBLE_TO_REQUEST;

        return new PreparedProjection(scope, columns, input.format(),
                input.requestedRowLimit(), decision);
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new SecurityException(code);
        }
    }
}
```

A column requiring review must still be in `allowedColumns`. A reviewer does not turn a prohibited field into an allowed field simply by casting an approval vote.

`purposeValidated` must come from verifying the case, actor permissions, and relevant policies. It is not a copy of `purposeCode` or a client-declared boolean.

This example does not check individual record states, source data, cumulative quotas, approvals, or download permissions. The result must be attached to a complete plan containing the appropriate tenant, actor, version, and snapshot. The name `ELIGIBLE_TO_REQUEST` only refers to the intake step after the checks described; it does not mean all data can be exported immediately.

## 8. Approvals must bind to the exact export plan

If an independent reviewer is required, the evidence should point to an immutable plan or a revision with clear semantics. Its contents include scope, columns, purpose, format, delivery destination, and critical limits.

Do not allow:

```text
approve exporting basic columns for department A
  → then change to the entire tenant and add payout bank accounts
  → still reuse the same approved = true
```

The reviewer must be authorized to approve that data type and scope, while also meeting independence requirements under policy. Two accounts belonging to the same individual are not automatically two distinct people.

When modifying a plan in a way that affects the decision, create a new revision and re-evaluate dependent evidence. Do not update the digest or snapshot under the same approval as if the reviewer had seen the new content.

If the policy uses a volume threshold, do not merely check an estimate and then allow actual export to exceed the threshold. Execution authority must be capped at the approved maximum; exceeding the plan must stop, require a new plan, or be handled under a predefined contract.

A timeout while waiting for a reviewer does not constitute consent. Neither workers nor administrators may fill in `approvedBy` themselves to make a job ready.

## 9. File generation must preserve scope across every query and page

The worker must load the valid plan and context from persistent storage. Worker credentials that grant technical access do not replace the business authorization of the export request.

The source query may have the following structure:

```sql
SELECT request_code, amount, currency, state
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND department_id IN (:approved_department_scope)
  AND state IN (:allowed_report_states)
  AND submitted_at >= :validated_period_start
  AND submitted_at < :validated_period_end
ORDER BY submitted_at ASC, id ASC;
```

This is illustrative SQL for a basic projection. The column set, states, and conditions are built from the plan and policy, not by concatenating raw field names or SQL sent by the client.

If exporting across multiple pages, each page must preserve the same scope and snapshot semantics. Counts, aggregations, nested data, and secondary lookups also need corresponding scoping.

A properly scoped preflight count does not protect an export query that lacks a tenant filter. Conversely, a properly scoped row query where a summary sheet or section uses global data can still leak information.

## 10. Snapshot data and effective permissions are two separate concerns

A report may require fixed data as of a cutoff point. Snapshots keep contents consistent, but they do not by themselves determine who is allowed to read that snapshot later.

You must decide clearly:

- Permissions against current data versus a separate permission for historical artifacts.
- How to handle records changing department, owner, or restriction level.
- When approved column permissions or purposes expire or lose validity.
- Which evidence or security version suffices to verify that the scope still covers the file.

In a current-permission checking model, seeing that the actor still holds the export role is not enough. The artifact may contain rows or columns the actor is no longer permitted to receive.

A manifest or sufficient scope and security version metadata may be needed to re-evaluate the entire content. If download permission cannot be proven to cover the artifact, do not grant access to the whole file; invalidate or regenerate it according to policy.

Do not use a generic hash of the plan as automatic proof that all object permissions still hold. It protects or identifies the content as designed, and does not replace updating changed permission data.

## 11. Volume limits and quotas must be enforced in practice

A small request can produce a large file due to many rows, child records, images, or a wide time range. Eligibility must consider both the actual work and the granted data volume.

Ceilings may include:

```text
actual rows and objects
number of sensitive columns or data groups
bytes and nested elements
execution time and concurrency level
pending or running jobs
total export volume per actor, tenant, or business unit over a period
```

Estimates must be checked alongside runtime ceilings. If the actual row count exceeds the accepted limit, do not silently export everything or truncate and report a complete report.

You may reject, ask to narrow, or support a clearly marked capped report per contract. If approval for a larger scope is needed, that is a new plan or revision, not a client-sent flag to bypass ceilings.

Splitting the same need across multiple jobs must not reset a quota defined at the actor or tenant level. Checking and claiming quota must be consistent across concurrent requests and instances; distinguish reserved quota from consumed quota according to policy.

## 12. Jobs, retries, and artifact publication need clear states

A lifecycle may be:

```text
PENDING_APPROVAL → QUEUED → RUNNING → READY
                               ↘ FAILED

cancellation, expiration, or loss of eligibility branches are handled by state
```

`READY` should only be recorded after the artifact has been stored privately and all mandatory generation-step checks have completed. Unverified temporary files must have no user-facing download path.

Recording requests, quotas, or approval references requires appropriate transactions. Do not hold a database transaction open for the entire file generation duration; use durable state, operations, and short boundaries.

A restarting worker or redelivered message must resume the exact job. A stale worker must not publish a file after the job has been cancelled or superseded by a new attempt. Version or generation must be checked at the authoritative update point.

Idempotency at request creation must bind the tenant, actor, report type, and meaningful plan. Retries must not create additional jobs or deduct quota again. Nor should a new key allow bypassing cumulative limits.

If an artifact or intent is sent to an external system, handle duplicates and ambiguous delivery outcomes according to the corresponding protocol. A local transaction does not automatically guarantee exactly-once delivery across all services.

## 13. Download permission must not be inferred from knowing a job ID or URL

The download path must check:

```text
caller is authenticated or holds a capability accepted under contract
job and artifact belong to the correct tenant and relationship
caller is authorized to receive this artifact under policy
contents and column set remain covered by corresponding permissions
artifact is in a permitted state, not expired or invalidated
```

The storage key must be looked up from the authorized job. Do not let the caller supply another path, bucket, or artifact ID and have the service read it using its broad credentials.

A signed URL can act as a separate capability and remains valid according to the storage provider's mechanism. It does not automatically become invalid when the application's permission table changes. If current-permission checks are required on every download, design the enforcement path or invalidation mechanism to satisfy that requirement.

Short expiration reduces the window of use, but is not equivalent to immediate revocation. File state in the application must also align with how the storage or distribution layer actually grants access.

Do not promise to revoke data that has already been downloaded and copied locally. Control new download capability, initial content scope, and sharing within the boundaries the system can manage.

## 14. Format and delivery destination are also business conditions

Permission to export CSV does not automatically grant permission to send a sensitive report to any email, URL, or storage bucket.

If multiple destinations are supported, you must define:

- Permitted recipients or destination systems verified under policy.
- Scope, column set, and purpose that the destination is allowed to receive.
- Whether separate approval is required for sharing or external transfer.
- Expiration, download permissions, and auditing of the created copy.
- Handling of errors, retries, and ambiguous delivery outcomes.

In the private-download-only example flow, the API does not accept an arbitrary `destinationUrl`. Opening an additional delivery channel is a contract change requiring review, not merely adding an optional field.

Eligibility also does not replace format safety. When exporting spreadsheets or structured documents, user-supplied content must be handled appropriately for the format and reading application; being eligible for export does not mean all raw values are safe to insert into a file.

Do not serialize the entire entity and delete a few columns at the final step. Use the approved projection directly on the read and file-generation path, including summaries or auxiliary data.

## 15. Previews, errors, and caching of eligibility decisions

A preview can indicate allowed columns, limits, and whether approval is required. It assists the UI, but is not a permanent license for subsequent file generation.

A preview count is also a read operation that requires scoping. Do not count across the entire tenant or return restricted record details just to explain why an actor is ineligible.

You must distinguish:

- Lacking permission to export the data type.
- Invalid plan schema or exceeded limits.
- Unvalidated or invalid purpose or case.
- Permitted to request, but awaiting approval.
- Job not yet started, running, or no artifact yet.
- Artifact expired or no longer authorized for download.
- Mandatory dependency failing, so a result cannot be established.

Do not turn a policy service error into `eligible=true`. Do not treat missing approval as a technical error so a worker skips the step.

If caching decisions, the key and validity must cover the actor, tenant, plan, field set, purpose, scope, and relevant versions as designed. An eligibility result for a basic plan must not be reused for a plan that added sensitive columns.

## 16. Export eligibility test matrix

Prepare synthetic data spanning multiple tenants, departments, states, and sensitivity levels. Include valid positive control exports to prove the route, fixtures, and worker actually function.

| Test case | Expected outcome |
| --- | --- |
| Actor has read permission but no export permission | Cannot create a bulk export job |
| Basic export actor within valid scope | File contains only exact permitted rows and columns |
| Sending self-asserted tenant, requester, or eligibility flags | Does not override authoritative context |
| Selecting another department, ID, or tenant's data | Does not expand query scope or artifact |
| Adding an unauthorized bank account column | Field is not exported even if other columns are valid |
| Has sensitive column permission but lacks mandatory approval | Remains in pending state per contract; no downloadable file generated |
| Reviewer is the requester or same person via another account | Does not satisfy independence condition when policy forbids it |
| Plan changes fields, scope, destination, or limits after approval | Does not reuse old approval out of scope |
| Client self-declares inappropriate purpose or case | Does not escalate privileges or bypass guards |
| Record not yet in a report-supported state | Not included via an arbitrary filter |
| Small estimate but actual exceeds ceiling | Does not publish an over-plan or falsely complete artifact |
| Splitting into multiple jobs below individual ceilings | Actor or tenant quota is still enforced |

Inspect file contents using format-appropriate tools, not just filename, size, or job metadata. Prohibited fields must have non-null values in fixtures so tests do not pass merely because they are null.

Expected results must come from independent policy and fixtures. Do not use the same production column-selection function as the sole source to assert the file has no extra columns.

## 17. Testing lifecycle, retries, and permission validity

| Scenario | What to verify |
| --- | --- |
| Relevant permission revoked after job creation but before generation | Execution step applies the exact validity contract |
| Column or object permission changes after file is READY | Cannot download an artifact exceeding currently permitted scope under the chosen model |
| Caller knows another user's job ID or storage key | Receives no bytes, links, or unauthorized metadata |
| Job cancelled while worker is generating file | Stale worker does not publish results violating state |
| Two workers or retries on the same job | No duplicate side effects, results, or quota consumption |
| Lost response after successful job creation | Replay returns matching job; does not consume extra quota beyond policy |
| Data paginated during report generation | All pages, counts, and summaries preserve the same scope and snapshot |
| Signed URL or cache exists after permission change | Actual behavior matches stated validity guarantees |
| Temporary file remains after error | Not accessible as a READY artifact |
| Mandatory service unavailable | Does not default to allowing via broad worker permissions |

Observe the job, approval, plan revision, quota, manifest, artifact, outbox, and accesses at storage or outbound delivery boundaries. An HTTP error is insufficient if the sensitive file was already published earlier.

Audit logs should record the actor, verified tenant, report type, plan and field set, purpose or case, applied limits, approval, snapshot, operation, and outcome. Distinguish requested, approved, file generated, and download granted.

Do not log download tokens, credentials, sensitive raw queries, or report contents. Keep minimal data sufficient for investigation in a location with appropriate read permissions.

Concurrency and transaction test cases require controlled storage mechanisms and execution schedules. Mocking an `eligible=true` result does not prove that the worker and download path enforce actual permissions.

## 18. How to design export eligibility for a report

1. Identify the data and consequences of creating, storing, downloading, or transferring copies.
2. Separate permissions for requesting, generating files, and receiving artifacts, along with validity boundaries for each step.
3. Lock down the plan including scope, field set, purpose, format, destination, snapshot, and limits.
4. Check conditions using authoritative data; do not accept eligibility or approval flags from the client.
5. Bind independent approval to the exact plan revision when policy requires it.
6. Preserve scope in every query, page, auxiliary data, and worker; enforce actual volume and aggregate quotas.
7. Publish artifacts privately after completing mandatory checks, with versioning and deduplication.
8. Verify download permissions cover the file contents, expiration, and actual access mechanism.
9. Test artifact contents along with permission lifecycle, retries, cancellation, caching, and delivery channels.

An eligible export request must specify precisely who is permitted to receive which data, for what purpose, and within what limits. When decisions are verified at intake, generation, and download, background jobs cannot turn a limited read permission into the ability to extract a broader dataset.
