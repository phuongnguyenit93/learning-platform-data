# Secure tenant data export

Data export is a path that moves many records out of the system at once. A detail API may check permissions thoroughly, yet CSV, spreadsheet, report, or background export jobs end up using a broad query and leaking another tenant's data.

The risk does not end when a query includes a tenant condition. Temporary files may be shared across jobs, workers may run with stale context, download links may skip permission checks, or a user's access may be revoked while the file still exists.

This lesson belongs to the **Tenant Isolation** chapter in business logic security. The focus is protecting the entire export lifecycle: establishing authoritative scope, fetching data, building artifacts, publishing, downloading, and expiring.

The running example is exporting purchase requests along with a tenant's approval decisions.

## 1. Defining the data boundary to protect

An export typically traverses multiple components:

```text
User requests export
    → API creates job
    → queue
    → worker fetches data
    → CSV or report writer
    → file storage
    → publish and download API
```

Each step must preserve the exact granted scope. Tenant is not merely a search parameter; it is an authority boundary.

Invariants to protect:

1. The caller is permitted to operate in the right tenant and has permission to export the corresponding dataset.
2. User filters only narrow the granted scope; they never replace or widen it.
3. Primary data, related tables, aggregations, and file metadata all obey the scope.
4. Jobs, temporary files, artifacts, and download links are tied to the right tenant and access basis.
5. Retries or concurrency do not mix data or publish results from an attempt that lost permission.
6. The downloader satisfies the artifact's policy at download time.
7. Cancellation, expiration, and revocation have clear semantics for jobs and created files.
8. Errors do not leak other tenants' data through messages, logs, or partial files.

### 1.1. Read permission does not imply bulk export permission

Being allowed to view one request does not automatically grant exporting all of a tenant's requests. Likewise, permission to export one set of columns does not open full payment, beneficiary, or sensitive history data.

A permission contract can distinguish:

| Capability | Scope example |
|---|---|
| View individual request | Own requests or assigned requests |
| Export own requests | Requests within the caller's current permissions |
| Export unit data | A granted branch or project |
| Export entire tenant | Dedicated role with defined dataset and columns |
| Cross-tenant export | Separate admin flow, with dedicated authority and audit |

Do not infer from a caller's tenant membership that they have permission to export all data in that tenant.

## 2. Locking export scope from trusted sources

An endpoint can receive the intent:

```http
POST /purchase-request-exports
Idempotency-Key: export-attempt-01
Content-Type: application/json

{
  "format": "CSV",
  "filters": {
    "state": "APPROVED",
    "createdFrom": "2026-11-01",
    "createdBefore": "2026-12-01"
  },
  "columns": ["requestId", "state", "total", "approvedAt"]
}
```

The server must independently determine the authorized tenant, requesting principal, dataset, row scope, and effective columns. Time boundaries in filters also need explicit conventions so UI and workers do not interpret them differently.

This can be expressed as:

```text
EffectiveExportScope =
    TenantBoundary
    ∩ DatasetExportPermission
    ∩ ResourceScope
    ∩ AllowedColumns
    ∩ ValidatedUserFilters
```

Users can ask for less data. They must not widen scope by sending `tenantId`, `ownerId`, `includeAllTenants=true`, or a SQL fragment.

### 2.1. Tenant from the request must be verified

A header, subdomain, or UI tenant selection can serve as input to select a context. It does not prove membership by itself.

If a user operates across multiple tenants, each export must clearly identify the selected tenant and corresponding authority. Permissions in tenant A do not carry over to tenant B merely because of the same account.

A missing valid tenant must result in denial or error per contract. Do not default to “all tenants” for an ordinary job.

### 2.2. Filters must not become arbitrary queries

Use a schema specifying allowed fields, operators, and data types. Values like IDs, date ranges, or states are bound as data.

Parameterized queries keep input in data positions, yet can still query the wrong tenant if developers forget scope conditions. Injection prevention and data authorization are two distinct requirements that must both be met.

If a user supplies an ID list, verify them within the permitted set. The contract may reject the whole request or export only the valid subset with a clear response; never export unauthorized items or silently report as if all requested IDs were exported.

### 2.3. Columns and derived data are also inside scope

The effective column set is the intersection of requested fields and those the caller is permitted to export. Sensitive fields require separate policies if applicable.

Derived data such as total amounts, request counts, approver labels, project lists, or failed record counts can also disclose information. Do not protect only main data rows while letting summary reports use system-wide data.

If a report template has hidden sheets, source data sections, or auxiliary content, they must still obey the export's scope.

## 3. Explicit tenant-scoped job and artifact models

A job can store:

```text
ExportJob:
    jobId
    tenantId
    requestedBy
    actualActorId
    dataset
    normalizedFilters
    effectiveScopeRef
    allowedColumns
    format
    dataConsistencyPolicy
    permissionContextRef
    status
    version
    attempt or leaseGeneration
    createdAt
    expiresAt if applicable
```

An artifact is a distinct entity from the job:

```text
ExportArtifact:
    artifactId
    jobId
    tenantId
    producingAttempt
    internalStorageRef
    size
    rowCount
    checksum if used
    classification
    accessPolicyRef
    availableUntil
```

Authoritative fields are written and protected by the server. Clients must not modify `tenantId`, `requestedBy`, `storageRef`, or scope after the job has been accepted.

### 3.1. Status is not access permission

A lifecycle can look like:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> READY
    RUNNING --> FAILED
    QUEUED --> CANCELLED
    RUNNING --> CANCELLED
    READY --> EXPIRED
```

`READY` only indicates the artifact has been published per protocol. Someone knowing `jobId` must still pass download checks.

`FAILED` does not permit accessing partial files. `CANCELLED` does not mean every byte vanished automatically from file storage; publication and download permissions must be blocked per model.

### 3.2. Job creator vs. authorized downloader

Files can be restricted to the requester, or to an authorized group within the tenant. Choose and document explicitly.

Someone permitted to list jobs is not necessarily allowed to download every job's contents. Operational support roles might see only statuses and safe error codes.

Do not use `createdBy == currentUser` as the sole check if tenant permissions or data permissions have been revoked.

## 4. Scoped queries across all data sources

An illustrative query for someone authorized to export the corresponding dataset across the whole tenant:

```sql
SELECT p.id AS request_id,
       p.state,
       p.total_minor_units,
       p.currency,
       d.id AS decision_id,
       d.stage_id,
       d.decision,
       d.decided_at
FROM purchase_request p
LEFT JOIN approval_decision d
  ON d.tenant_id = p.tenant_id
 AND d.request_id = p.id
WHERE p.tenant_id = :authorized_tenant_id
  AND p.created_at >= :from_inclusive
  AND p.created_at < :until_exclusive
ORDER BY p.id, d.id;
```

Placeholders are bound parameters. The column set is illustrative and must still lie within export permissions.

If the caller is only permitted to export their own requests or one unit, add the corresponding server-determined scope predicate. A tenant condition alone does not protect narrower permissions within the tenant.

### 4.1. Joins must also preserve tenant relationships

Writing only `d.request_id = p.id` can mis-join when IDs are only unique per tenant, or when linked data already has inconsistencies.

Design data relationships and referential keys to express both tenant and object properly. Every private tenant source joined requires appropriate scope constraints.

A system-wide shared catalog table may have a different policy. Clearly distinguish shared data from tenant data; do not apply a mechanical rule that every table must have the same tenant column.

### 4.2. Preserve scope conditions when adding filters

Suppose the caller can view their own requests or shared ones, but only in the current tenant. Condition grouping must preserve:

```text
tenant = authorizedTenant
AND (owner = subject OR share_is_valid_for_subject)
AND user_filters
```

An improperly grouped `OR` branch can escape the tenant condition. Advanced filters, search, date ranges, and ID lists must not rewrite that security structure.

Similarly, pagination cursors must be bound to the tenant and locked criteria. Do not accept a cursor from another job and use it to alter scope.

### 4.3. Distinguish permission snapshot from data snapshot

Two distinct concepts:

| Snapshot | Question it answers |
|---|---|
| Job permission scope | Which objects, fields, and conditions was the job accepted to export? |
| Data snapshot | At what point or by which mechanism are record contents read consistently? |

Saving scope at job creation does not make permissions last forever. A consistent data snapshot also does not prove the downloader currently has permission over it.

Choose a data policy: reproducible snapshot, read-at-worker-time, or another clearly described contract.

A `dataCutoff` field filtering solely by date does not automatically reconstruct historical data if records were modified, deleted, or backdated. Keyset pagination by ID also does not automatically freeze column values.

If consistent exports are needed, use the data source's snapshot capabilities, immutable versions, or an equivalent mechanism. Across multiple services, do not assume a global snapshot exists just because jobs share a timestamp.

### 4.4. Multiple export rows per object

Joining approval decisions can produce multiple rows for one request. The file's `RowCount` and the number of requests are two different quantities.

Preserve semantics when paginating, summing, and recording metadata. Do not pull global data or another tenant's totals just to populate report footers.

## 5. Workers must use verified scope

Queue messages should not be where callers provide full queries, authoritative tenants, or storage paths.

One approach is for messages to reference a stored job. The worker verifies the dispatch source, acquires a lease, and reads the tenant and scope from the authoritative record. If a message carries a tenant hint, match it against the job; never use the hint to change that job's tenant.

A worker's technical account may read broadly, yet acting on a user's behalf must be bounded by the export plan. Database connection privileges are not business permission to retrieve all data.

### 5.1. Java example for the artifact generation flow

This is pseudocode using Java syntax. Lease, data source, file storage, and authorization ports must be implemented according to the chosen contract.

```java
void processExport(TrustedJobReference reference) {
    JobLease lease = jobs.claim(reference);
    ExportJob job = lease.persistedJob();

    WorkerTenantContext tenantContext =
            tenantContexts.fromPersistedJob(job);

    ExportReadPlan plan = exportAuthorization.requireCanExecute(
            job, tenantContext);

    StagedArtifact staged;

    try (ExportSource source = exportSources.open(job, plan);
         PrivateExportWriter writer = artifacts.newPrivateWriter(
                 job.tenantId(), job.id(), lease.attemptId(), plan)) {

        for (ExportRow row : source.rows()) {
            isolationChecks.requireRowWithinPlan(row, plan);
            writer.write(plan.projectAllowedColumns(row));
        }

        staged = writer.finishPrivate();
    }

    PublicationPermit permit =
            exportAuthorization.requireCanPublish(job, plan);

    boolean published = jobs.publishIfLeaseAndPermitCurrent(
            job.id(), lease, permit, staged);

    if (!published) {
        cleanup.scheduleOwnedStagingArtifact(staged);
    }
}
```

Important contracts:

- `TrustedJobReference` must come from a verified job-dispatch path. Merely naming a data type does not make a message trustworthy.
- `fromPersistedJob` does not accept an arbitrary tenant from body or leftover global state.
- `ExportReadPlan` carries dataset, scope, filters, and effective columns, not merely an `authorized=true` flag.
- `open` enforces scope at the source; checking each row is an extra discrepancy-detection layer, not a substitute for authorized queries.
- Row tenant or scope facts must come from the real source. Do not stamp every row with `job.tenantId` and then use that stamped value to prove isolation.
- If out-of-scope data is detected, halt and do not publish the artifact; never proceed as a valid export.
- The writer creates a private object per job and attempt. Unfinished content must not be accessible via normal download APIs.
- `publishIfLeaseAndPermitCurrent` checks attempt, status, version, and validity conditions required by the protocol before attaching the artifact to published results.
- If permissions reside in another source, the permit needs clear version and validity-point semantics. This method does not automatically create a global transaction.
- Cleanup may only delete staging artifacts owned by the matching attempt, not by a shared name or client-supplied prefix.

Errors must transition state or retry per protocol, preventing stale workers from overwriting a newer attempt's state.

### 5.2. Do not use leftover tenant context

In a multi-job worker, an improperly managed global tenant variable or thread-bound context can cause job B to use job A's tenant.

Pass context explicitly through required ports or enforce strict lifecycle management. Async branches, callbacks, and child threads must not implicitly inherit valid permissions.

In particular, missing tenant must be blocked. Do not use null to mean “no filter” on ordinary export paths.

## 6. Publishing artifacts and downloading

Writing files to object storage and updating jobs in the database usually do not share one transaction.

A protocol can be:

```text
Create file in private staging area
    → finalize and verify metadata
    → check permission, status, and lease per policy
    → attach artifact via conditional write
    → job READY
    → download API checks permissions before serving data
```

If upload succeeds while publication fails, an orphaned private file may need cleanup. It must not become an unauthenticated download path.

If the database published a reference lacking a complete file, the API must not return partial content as a valid report. Status and recovery must reflect the actual failure.

### 6.1. Object names are not an authorization mechanism

A key formatted as:

```text
tenant-A / job-410 / attempt-3 / result.csv
```

organizes data, yet does not prove the downloader belongs to tenant A. Do not treat knowing a path or `artifactId` as access permission.

Names and `storageRef` must be server-generated and bound to the same-tenant job. Never let users choose a key pointing to an existing file of another job.

Encrypting data at rest in storage is a separate protection layer. It does not replace verifying who may download the plaintext.

### 6.2. Verify the entire chain on download

The download API must confirm:

1. The caller is authenticated and has a valid tenant scope.
2. The job and artifact match the published tenant, job, and attempt relationship.
3. The job is in a downloadable state and the artifact is neither expired nor invalidated.
4. The caller has permission to download the artifact under current policy.
5. Any additional data or distribution constraints are still met.

Do not verify the job's tenant and then use a different `storageRef` from the query string to fetch the file. The actual object downloaded must be the exact one verified.

### 6.3. Signed links and revocation

If issuing signed links, understand that they grant access according to that mechanism's contract. Expiration, scope, and revocation capabilities must be defined.

Revoking permissions in the application does not automatically invalidate already-issued links if the download path does not re-check the application. To guarantee new accesses obey live permissions, the download architecture must enforce that requirement.

Cancelling a job or deleting a database reference also does not guarantee holders of old links can no longer download. Test the exact mechanism in use and document its limits.

## 7. Permission changes while a job is running

A job can take minutes. During that time, the requester may leave the tenant, lose export rights, switch groups, or lose read access to some objects.

Choose clear check points:

| Checkpoint | What to determine |
|---|---|
| Job creation | Is the caller allowed to request this scope? |
| Worker start | Is the job still allowed to execute per policy? |
| Artifact publication | Does the read scope still qualify for publication? |
| Download | May the downloader receive this artifact at download time? |

The illustrative model checks the above points against current permissions and artifact constraints. If an organization chooses a different authorization model for historical exports, describe that right and its revocation explicitly; do not let it arise implicitly from having saved a snapshot.

### 7.1. Old scope does not become a permanent grant

Suppose U was allowed to export project X's requests when creating the job. Before download, U is removed from the project.

Checking only that U still belongs to the tenant is insufficient. The artifact contains data from a scope U can no longer receive under the example's live permission model.

The artifact may need invalidation, re-evaluation, or regeneration from the currently permitted scope. Do not patch a permission label on the artifact and continue serving the original file if its contents still exceed scope.

### 7.2. Versions must cover the right types of changes

An unchanged `policyVersion` does not prove ownership, membership, or sharing relationships have not changed.

If using epochs or versions for verification, the version-bumping mechanism must cover all permission-affecting changes. For instance, a tenant or dataset epoch is only meaningful if every related permission-change path updates it per protocol.

A scope fingerprint helps identify the chosen scope. It does not prove the relationships constituting that scope still hold.

Choose source re-verification, permission generations, artifact invalidation, or another policy sufficient to meet guarantees. Do not use a stale cached value to validate itself.

### 7.3. Permission over generated files is permission over real data

Artifacts can hold historical values even if the source changed. Deleting or changing ownership of source records does not alter the generated file's contents.

If policy requires live read permission, handle pre-existing artifacts as well. If policy permits storing a separately granted historical export, model and protect read rights on that export explicitly.

Once data has been downloaded by the recipient, cancelling the job cannot pull those bytes back. Revocation features must state accurately the scope the system actually controls.

## 8. Retries, concurrency, cancellation, and file cleanup

### 8.1. Idempotency of job creation commands

A key scope can include tenant, requesting principal, and command type. The fingerprint must cover dataset, normalized filters, columns, meaningful ordering, format, and options affecting output.

If delivery channels, recipients, or snapshot policies exist in the command, bind them according to their semantics as well.

Do not hash only part of the body and omit tenant context or influential path parameters. Same key with a different command must be detected.

Exact command retries can return the stored job after checking current access. Do not create duplicate jobs because the first response was lost. Conversely, idempotency does not replace quotas or data authorization.

### 8.2. Leases and attempts prevent stale workers from publishing

A job may be reassigned after timeout. The old worker might not have stopped immediately.

A lease generation or equivalent mechanism is needed so only the current attempt can publish:

```sql
UPDATE export_job
SET status = 'READY',
    artifact_id = :artifact_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :job_id
  AND status = 'RUNNING'
  AND version = :expected_job_version
  AND lease_generation = :expected_lease_generation;
```

This is only job-state protection. It does not verify permissions in external sources or prove the artifact has valid contents.

The handler must verify exactly one row was updated and the artifact matches tenant, job, and attempt. When losing the write race, the worker must not issue download links or overwrite a cancelled status.

Each attempt's staging file must be isolated. Two workers must never write to a shared `report.csv` and mix results.

### 8.3. Cancellation is more than sending a stop signal

A cancel command must persist a status or version effective at blocking publication per protocol. Merely sending a signal to a worker is insufficient if the worker has not received it or is at the final step.

If cancellation took effect before publication, the publication write must fail per model. If the artifact was already published beforehand, handle download permissions and revocation per contract.

A worker may still finish writing a private file after cancellation. That must not become an uncontrolled download path.

### 8.4. Cleaning up the right objects

File cleanup must rely on authoritative system metadata and resource ownership: tenant, job, attempt, and `storageRef`.

Never delete by user-submitted filenames, shared directories, or unverified prefixes. Cleanup for an old attempt must also never delete an artifact being published by a new attempt. Before deleting, verify the file remains an unreferenced staging object; a lost response after publish is not enough to conclude the file was never published.

Access expiration and physical deletion are two distinct points. The API may need to block downloads immediately upon expiration even if deletion runs later. Conversely, file deletion does not replace audits or job-status handling.

## 9. Contents, metadata, and output formats

Tenant isolation must apply to every packaged component:

| Component | Leak example |
|---|---|
| Primary data rows | Requests or approval decisions of another tenant |
| Labels and joined data | Employee, project, or supplier names from wrong tenant |
| Aggregations | System-wide request counts or total amounts |
| Templates and branding | Logos, headers, or contact info leftover from previous job |
| Auxiliary sheets or data | Hidden report sources containing out-of-scope columns or rows |
| Attached error files | Raw payloads, queries, or failed content of another tenant |
| File metadata | Author name, internal paths, or inappropriate descriptions |
| Temp files and archives | Accidental merging of multiple jobs' outputs |

A shared template can be valid if genuinely public data per model. Tenant-customized content needs proper cache keys and data sources.

### 9.1. Text data in CSV or spreadsheets

Reasons, names, and comments can be untrusted input. Beyond proper row/column escaping and encoding, consider how programs opening the file interpret data.

Some contents can be evaluated by spreadsheet programs as formulas. Wrapping CSV values in double quotes alone does not guarantee they will be treated as plain text.

Choose format-appropriate text representation mechanisms and test against target consumption flows. Do not let exports turn a comment field into unintended executable content.

### 9.2. Do not put real data into public diagnostic errors

If a scope mismatch is detected, do not return entire rows of another tenant to explain the error. Responses can use safe error codes and a correlationId.

Investigation logs must also have scoped access. Avoid copying large amounts of sensitive data to log systems merely because an export job failed.

Nice filenames, valid checksums, or expected row counts do not prove the right tenant. Those are distinct properties requiring separate checks.

## 10. Cross-tenant administration and external distribution

### 10.1. Admin flows must have separate authority

An operational need may genuinely require exporting multiple tenants. It needs its own endpoint or action with a separate policy, explicit allowed tenant set, and appropriate audits.

Do not let ordinary user flows bypass tenant conditions with `admin=true` or an empty `tenantId`.

If multi-tenant export is permitted, preserve links between each source, sub-file, and manifest according to the approved scope. Intentional broad rights must not erase traceability of where data came from.

Support accounts allowed only to view job statuses must not automatically become accounts that can export all customer data.

### 10.2. Recipients and delivery channels are also boundaries

A right-tenant file can still go to the wrong person if the command allows entering any email or storage destination.

External distribution requires separate permissions and destination checks per policy: who may receive, which channels are used, which data is transferred, and whether additional conditions apply.

Do not deduce that a user having download rights means the system may push files to any address they enter. Store verified recipients or destinations and bind them to meaningful commands.

## 11. Audits, quotas, and operability

Audits must link requester, actual actor, tenant, scope, columns, job, attempt, artifact, publication time, and download access grants.

Distinguish:

```text
export requested
data read started
artifact published
download permitted or link issued
transfer observed per system observability capabilities
```

Merely issuing a link does not prove the user finished downloading. A `READY` job does not prove anyone received the file.

Cancellations, denials, permission changes, scope mismatches, and expirations need sufficient investigative context without leaking other tenants' contents.

### 11.1. Quotas within authoritative scope

Concurrent jobs, size, time range, row counts, or resources can be capped per tenant and caller. The goal is preventing one party from exhausting resources or creating excessive data copies.

Counters and job intake must coordinate if quotas must hold under concurrency. Two requests both seeing “one slot left” should not both claim it if policy forbids.

The tenant charged for quota must be verified. Do not let users swap tenant in payload to shift cost onto another organization.

Monitor backlogs and errors per tenant to prevent one tenant from monopolizing all workers. These mechanisms protect availability, yet do not replace content and download permission checks.

## 12. Testing data leaks across the full lifecycle

### 12.1. Preparing data that clearly distinguishes tenants

Create at least tenants A and B with:

- Requests sharing the same local IDs yet differing in content.
- Separate decisions, approvers, projects, and suppliers.
- Different documents, labels, report configs, and logos if used by the feature.
- Users with full-tenant export rights, narrow rights, and no export rights.
- One user participating in multiple tenants with differing scopes.

Distinctive markers can be placed in test facts to make mis-exports easy to spot. Inspect auxiliary contents and metadata as well.

For packaged or compressed formats, parse and inspect according to format structure. Searching for a string in raw bytes alone does not prove data is absent from sheets, sub-files, or other content sections.

### 12.2. Scenario matrix

| Scenario | What must be verified |
|---|---|
| A requests export of A's permitted data | Contains only in-scope rows, columns, and metadata |
| A sends B's tenantId | Does not alter authoritative context |
| Missing tenant or non-member tenant | Does not default to system-wide export |
| A sends B's ID in list | Does not export unauthorized data; response matches contract |
| Colliding order ID between A and B | Joins do not pull B's decisions or labels into A |
| User allowed only own requests asks for full tenant | Scope cannot be widened |
| Client adds sensitive columns or arbitrary filters | Does not exceed granted columns and predicates |
| Main data is right while summary uses system-wide data | Leaks caught via counts or total amounts |
| Worker processes A then B in same process | Does not reuse wrong-tenant context, buffers, or templates |
| Queue message alters tenant or job ref | Mismatch caught between dispatch source and authoritative record |
| A swaps jobId or artifactId to B's | Cannot view or download B's file |
| Job belongs to A but download query passes B's storageRef | Does not use storageRef outside verified relationship |
| Partial file exists in staging | Inaccessible through public download flow |
| Requester loses rights before worker or before download | Handled per chosen live permission model |
| Object scope narrowed while policyVersion unchanged | Does not treat policyVersion as proof artifact remains downloadable |
| Job cancelled before publish | Worker cannot transition back to READY |
| Stale worker finishes after new attempt | Does not overwrite current artifact |
| Exact retry of job creation command | Returns stored job after permission check, no duplicate per contract |
| Two jobs share identical display filenames | Temp files and real objects are not mixed |
| Expired before cleanup runs | Download permission still blocked per expiration |
| Link issued before permission change | Behavior matches revocation guarantees published by architecture |
| User alters distribution destination | Does not send data outside granted channels and recipients |
| Export uses template holding stale data | No other tenant's content remains in auxiliary parts |
| CSV contains user data interpretable as formulas | Representation and target opening flow obey format safety requirements |

### 12.3. Concurrency and fault-injection tests

Integration cases should cover:

1. Membership revoked after job creation but before worker reads.
2. Ownership or sharing changed after reading data but before publication.
3. Permissions revoked after READY but before download.
4. Job cancelled while worker is writing or preparing to publish.
5. Lease expires, new attempt runs, old worker continues.
6. Upload finishes but publication write fails.
7. Publication commits yet worker loses response.
8. Cleanup runs concurrently with publication or retry.
9. Two concurrent create commands contend on idempotency or quota.
10. Source data changes during pagination.
11. File store or permission source interrupted, then job reassigned.

For lost publication responses, reconcile before cleaning up. An ambiguous outcome must not cause cleanup to delete an artifact that was successfully published.

Tests must verify job status, artifact references, download permissions, and actual data. Merely confirming an endpoint returns an error does not prove staging files were not exposed.

### 12.4. Checking what must never happen when blocked

```text
no out-of-scope rows or columns exported
no unauthorized artifact published
no links issued to staging files or other tenants
no real data returned in errors
no fake publication or download success audits recorded
no stale worker overwriting cancelled state or new attempt
no validly referenced artifact deleted during file cleanup
no other tenant used as fallback
no source business data modified outside export contract
```

Rejected jobs may leave security traces. Private staging artifacts may await cleanup per protocol, yet must have no unauthorized access path.

If an export is partially permitted, metadata must accurately reflect only what was actually exported and disclose no details of unauthorized parts.

## 13. Practice exercise

Design an export feature for purchase orders and approval history in a multi-tenant system, executed by background workers and stored in object storage.

1. Define who may export, row scopes, columns, and formats per permission class.
2. Design the job creation command so tenant and authoritative fields cannot be chosen by clients.
3. Write join queries preserving the right tenant for orders, decisions, and related data.
4. Distinguish permission snapshots, data snapshots, and artifact download policies.
5. Diagram staging creation, publication, download, cancellation, and expiration flows.
6. Choose idempotency scope, lease mechanism, and write guards preventing stale workers from publishing.
7. Describe how permission loss or ownership transfer affects jobs and generated files.
8. Define cleanup that never deletes referenced files and how to reconcile uncertain commits.
9. Write test cases for two tenants with colliding local IDs, wrong-tenant metadata, and cancellation concurrent with publication.
10. Point out audits, quotas, and practical limits of the chosen download-link mechanism.

A safe export must preserve the link between requester, tenant, data scope, job, and artifact all the way to the right recipient. Tenant isolation must exist across queries, background processing, file storage, and download paths so a valid initial step never turns into a leak later on.
