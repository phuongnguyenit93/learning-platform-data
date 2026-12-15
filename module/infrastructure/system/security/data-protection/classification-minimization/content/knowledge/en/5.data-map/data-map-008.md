# Temporary Data Copies in the Data Map

A **temporary data copy** is data copied or generated for a period of time to serve short-term operations such as request processing, inter-service transfer, query acceleration, format conversion, report generation, or error recovery. Copies can reside in memory, on disk, in queues, caches, staging areas, agent buffers, or external storage repositories. The word "temporary" describes **intended purpose and lifecycle**, not a guarantee that data is deleted immediately after use.

For example, a support-request service reads a shipping address from the primary system and stores the response in a cache for a few minutes. That cache holds a copy that may contain personal data; even though it is not the authoritative record, it still needs to be inventoried, classified, access-controlled, time-bounded, and handled when the original data changes or must be deleted.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the data map must show where data comes from, where it passes through, who uses it, and how long it persists. Identifying temporary copies connects directly to sensitivity classification, usage purpose, sharing scope, masking, collection limits, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle.

## 1. What Is a Temporary Data Copy?

Suppose the orders database is the authoritative source for delivery status. When a user opens the tracking page, the application may:

1. Read status and delivery address from the database.
2. Put a subset of data into a cache to reduce load.
3. Send a status event into a message broker.
4. Create an intermediate file for an aggregation job.
5. Write event metadata into logs and telemetry.
6. Export a CSV file for short-term verification.

Steps 2, 3, 4, and 6 create copies or derived data with distinct lifecycles. Step 5 can also create a copy of **source information** if logging configuration lacks controls. In governance terms, data sitting in a cache, queue, or temp file remains an asset needing protection whenever its content can be read or recovered.

### Distinguishing from Source Data and Long-Term Copies

| Data Type | Role | Example | Note |
| --- | --- | --- | --- |
| **System of record (SoR)** | Authoritative place to confirm and update business values within a defined scope | Orders database managing order status | Does not necessarily hold every attribute of an entity |
| **Temporary copy** | Holds data to complete short-term work or boost performance | Temp upload file, queue message, cache with TTL | TTL may not be enforced as intended; secondary copies may exist |
| **Read model / search index** | Copy serving queries and search | Ticket index, dashboard status table | May be maintained long-term; should not be called temporary by default |
| **Backup / archive** | Serves recovery or policy-mandated storage | Database snapshot, disaster recovery copy | Has separate retention and obligations; does not share temp file lifecycle |
| **Derived data** | Created from aggregation, transformation, or inference | Weekly late-order statistics | Must assess linkability and re-identification, not inherently less sensitive |

A queue designed to store messages briefly can become a prolonged retention point when consumers fail. Similarly, a temp file created to handle one request can persist for weeks if the process stops before running its cleanup step. That is why **actual lifecycle**, not just design intent, must be examined.

## 2. Why Are Temporary Copies Easily Missed in a Data Map?

Inventorying often starts with primary databases, business tables, and document stores. Yet temporary copies can be created automatically by frameworks, libraries, cloud platforms, monitoring tools, or asynchronous processing workflows:

- Applications create temp files when handling uploads, decompression, PDF/CSV exports, image conversion, or virus scanning.
- Reverse proxies and API gateways may buffer request/response bodies; APM tools may retain query details.
- Database engines may use temp areas, temp tables, spill-to-disk, or snapshots to serve queries.
- Redis or in-memory caches hold objects for speed yet may create snapshots or persistence depending on configuration.
- Message brokers retain pending messages, retry topics, dead-letter queues (DLQs), and broker-side retention logs.
- ETL/ELT pipelines pass data through staging tables, object storage, and batch files before aggregating.
- Customer support jobs may create export files, attachments, or copies on employee machines.
- Testing, debugging, and crash dump tools may save requests, memory snapshots, or production data used to reproduce bugs.

You cannot conclude a component "runs only in RAM" and therefore cannot have disk copies. When systems use swap, dumps, snapshots, backups, or platform tracing, data can exist elsewhere. Infrastructure characteristics and running configurations must be verified.

### Risks When Uninventoried

| Risk | Scenario | Potential Consequence |
| --- | --- | --- |
| **Excess data** | Copying the entire customer profile into cache just to display order status | Increases the amount of info requiring protection across many places |
| **Broad read rights** | Multiple services sharing read access to a staging bucket | Access exceeding business needs |
| **Improper expiration** | TTL is configured yet the cleanup job stops running | Temp files persist too long |
| **Hidden copies** | Temp files get backed up or collected by agents | Data continues to exist after deleting the primary file |
| **Unpropagated changes** | SoR updates/deletes a profile yet cache is not invalidated | Users receive stale data or data that should have expired |
| **Leakage via logging** | Writing queue payloads or objects into error logs | Sensitive data appears in monitoring systems |
| **Cross-environment leak** | Using production files as testing inputs | Real data appears in dev/test with broad access |

## 3. Copy Categories to Represent on the Data Map

Each category has distinct processing traits and durations. The table below serves to kick off discovery; specific components depend on architecture.

| Generation Point | Data That May Exist | Inventory Questions to Answer |
| --- | --- | --- |
| **App cache / Redis** | Serialized records or objects, cache keys with identifiers | What is the TTL? Is there persistence/snapshot? Who can read? How does invalidation work? |
| **Temp files / temp dirs** | Uploaded files, converted files, intermediate exports | Which directory? File permissions? How deleted on success, error, crash? Are they backed up? |
| **Message broker / retry / DLQ** | Events, job payloads, identifying details | Retention and retry count? Are failed messages kept longer? Who can view DLQ? |
| **ETL/ELT staging** | Temp tables, CSV/Parquet objects, unfiltered datasets | Which fields are needed for transformation? Which job deletes? Is there version history? |
| **Temp object storage** | Exports, import data, processing results | Is there a lifecycle policy? How do versioning, replicas, and multipart uploads affect it? |
| **Proxy / CDN / edge** | Response caches, request body buffers, edge copies | Is private data stored? How do Cache-Control, key partitioning, purge, and access work? |
| **Logs / traces / crash dumps** | Error records, payloads, memory snapshots | Contain PII/tokens? How long? Sent to which system? Must dumps be kept? |
| **Workstations / support tools** | Downloaded files, spreadsheets, manual dumps | Who creates, what purpose, where stored, when deleted, is cloud sync active? |
| **Test environments** | Production snapshots, pseudonymized data, or synthetic data | Is real data mandatory? Can it be re-identified? What is the lifecycle? |

A copy can traverse multiple locations: e.g., a CSV file in object storage is downloaded to an analyst's machine, attached to a ticket, and automatically backed up. Each point is **a place where data exists** and may have different owners, access permissions, and retention durations.

## 4. Link to Classification: Labels Follow Content

Data classification aims to determine protection levels matching the impact of data exposure, erroneous alteration, or loss. Creating a temporary copy **does not lower the sensitivity level** of the data.

Examples using a reference label model:

| Source Data | Generated Copy | Classification Assessment |
| --- | --- | --- |
| Non-identifying order status approved for publication | Cache displaying public info | Can be PUBLIC if content and publication conditions are verified |
| Ticket containing email and private request contents | CSV export for bug investigation | Still requires protection at CONFIDENTIAL per illustrative policy |
| Record with sensitive identification info | Temp file processing ID document image | May need RESTRICTED and very restricted access |
| Production access token | Token accidentally placed in log/queue | Handle as a secret-exposure incident; do not treat merely as an INTERNAL log |
| Aggregated statistical report | Statistical staging file | Consider downgrading only after assessing inference/re-identification potential and approval |

Two reminders:

1. **Encryption, compression, or format conversion** does not change impact if original data can be decrypted. These are processing/protection measures, not reasons to automatically downgrade labels.
2. **Masking or pseudonymization** can reduce risk for properly created copies, yet linkability or re-identification capability must be evaluated. The source copy retains its appropriate classification.

For storage holding multiple copies of different tiers, access rights and protection policies must consider **the most sensitive content a user can actually read**. Labeling an entire folder INTERNAL just because it is named "tmp" cannot replace classification controls.

## 5. Data Map Must Show Temporary Branches Too

The following diagram describes a workflow handling delivery support requests. Components illustrate how to ask inventory questions, not a mandatory architecture.

~~~mermaid
flowchart TD
    A["User submits request"] --> B["Support API"]
    B --> C["SoR: Support DB"]
    B --> D["Cache / temporary memory"]
    B --> E["Job processing queue"]
    E --> F["Report generation worker"]
    F --> G["Temp file in processing area"]
    G --> H["Object storage / shared results"]
    E --> I["Retry queue / DLQ on error"]
    B --> J["Event log / trace"]
    F --> J
    C --> K["Backup"]
    D --> L["TTL / invalidation"]
    G --> M["Cleanup on finish"]
    H --> N["Expiry / revoke sharing"]
    I --> O["Retention and failed message handling"]
    J --> P["Log policy"]
~~~

The diagram should annotate each **node and arrow**:

- Field set or data types transferred, including identifiers linkable to individuals.
- Source, destination, environment, storage region/location, provider, and recipient.
- Purpose requiring the copy, owner, and under which cases access is permitted.
- Classification level, safeguards in transit and at rest.
- Creation time, expected lifespan, expiration policy, and party responsible for deletion.
- Relationship to source data: one-way, synchronized, regenerable, or independent export.
- Error paths: retries, DLQ, snapshots, backups, dumps, leftover files.
- Requirements to propagate updates or deletions from source.

**A single arrow is insufficient to show lifecycle.** If the data map shows only "Support API → Queue," add where the broker stores messages, retention duration, retry/DLQ, and consumer read permissions. That is typically the missed part causing temporary data to persist longer than intended.

## 6. Minimum Metadata to Inventory a Copy

A catalog can be established for each copy group with the following structure:

| Field | Purpose | Example |
| --- | --- | --- |
| **copyId / assetId** | Stable identifier for the copy set | support-report-staging |
| **sourceAsset / sourceOwner** | Trace origin and data accountability | support-db / support-operations |
| **copyOwner / technicalOwner** | Accountable for operations, deletion, and bug fixes | support-analytics / platform |
| **storageLocation** | Logical location, service, environment, processing region | restricted-staging / production |
| **copyPurpose** | Reason for creating the copy | Generate daily aggregated reports |
| **fields / transformation** | Copied fields and data-reduction method | ticketId, createdAt, issueType; drop ticket content |
| **classification** | Label and classification rationale | CONFIDENTIAL if containing ticket IDs linked to customers |
| **authorizedReaders** | Roles, services, or partners needing access | report-worker |
| **createdAt / expiryRule** | Starting point and termination condition | After job completes and policy max age |
| **cleanupMechanism** | Deletion method on success, error, crash, and orphan | finally + scheduled sweeper |
| **backup / replicas** | Places where secondary copies may exist | No staging area backups; verify platform configuration |
| **deletePropagation** | Handling when source data is modified or deleted | Cancel unfinished jobs, purge related artifacts |
| **verification** | Evidence of policy enforcement | Cleanup job has metrics, status logs, backlog alerts |

### YAML Metadata Example

The following values are only a model for discussion and inclusion in a data catalog; not a default configuration for a storage service.

~~~yaml
copyId: support-report-staging
assetType: temporary_copy
sourceAsset: support-tickets-sor
sourceOwner: support_operations
technicalOwner: reporting_platform
purpose: "Aggregate ticket counts by day and issue type"
environment: production
storageLocation: "private staging object storage"
classification: CONFIDENTIAL
allowedFields:
  - ticketId
  - createdAt
  - issueType
forbiddenFields:
  - customerEmail
  - customerMessage
  - accessToken
allowedReaders:
  - reporting_worker
expiry:
  event: "job_finished"
  maximumAgePolicyRef: TEMP_REPORT_MAX_AGE
cleanup:
  onSuccess: true
  onFailure: true
  orphanSweeper: true
  verifyDeletion: true
replicaPolicy: "No intentional backup; verify storage configuration"
reviewTriggers:
  - new_data_field
  - new_consumer
  - log_destination_change
  - retention_change
~~~

This example does not dictate hours/days of retention because durations must derive from organizational needs and approved policies. In implementation, attach concrete duration values and a mechanism checking that expiration actually executes.

## 7. Designing the Lifecycle: Create, Use, Expire, Delete

A temporary copy has a lifecycle that must be clearly described:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Created: valid need and authorized
    Created --> InUse: consumer starts processing
    InUse --> CleanupPending: success, cancel, or error
    Created --> CleanupPending: expired before use
    InUse --> CleanupPending: expired / permission revoked
    CleanupPending --> Deleted: deleted and outcome verified
    CleanupPending --> RetryCleanup: deletion error
    RetryCleanup --> CleanupPending: retry / handle exception
    Deleted --> [*]
~~~

**Creation step.** Prove purpose and field scope, use approved storage locations, control permissions, and protect data in transit or at rest. If creation can repeat on retries, copy identifiers must allow tracking and avoid creating unmanaged artifacts.

**Usage step.** Allow only necessary consumers to read; limit access duration. When data requires transformation, apply masking or strip fields before passing down another branch. Do not log full payloads just to know a job ran.

**Expiration step.** Define at least two condition types: business completion (job finished, user canceled, file processed) and a maximum time limit in case jobs hang. If a valid deletion request arrives from source data, check whether the copy must be deleted/modified immediately per process or falls under special retention obligations.

**Deletion step.** Handle both success and error paths, with an orphan-collection mechanism when processes crash or lose connectivity. Verify deletion results on the storage system and log errors for retry/investigation.

**Verification step.** Monitor volume of overdue copies, maximum age, deletion failure rate, unhandled DLQ counts, exports still shared, and copies appearing outside allowed locations. A promise "to delete after use" is insufficient without observability into execution.

### TTL Does Not Equal Instant or Complete Deletion

Time-to-live (TTL) usually describes when an item is no longer valid for retrieval, while physical cleanup may happen asynchronously depending on product and configuration. Even when cache keys expire, data may still reside in snapshots, replicas, logs, backups, or related buffers.

Items to verify:

1. Does TTL start at creation time or renew upon access?
2. Is expiration logical read blocking, physical cleanup, or both?
3. Are there persistence, backups, replication, versioning, or a recycle bin?
4. What happens if the process stops midway or the cleanup job fails?
5. When restoring backups, can expired copies reappear?
6. Who confirms data was deleted **within the verified scope**?

Specifically, file deletion or logical object deletion does not guarantee overwriting every data copy on physical media. When stricter deletion is required, select mechanisms suited to platform and policy, such as encryption with proper key governance or lifecycle expiration of backup copies.

## 8. Layered Technical Controls

| Control Layer | How to Implement | What to Avoid |
| --- | --- | --- |
| **Data minimization** | Copy only fields and records serving a specific operation | Copying entire entities out of serialization convenience |
| **Access permissions** | Separate service accounts, restrict read/write/delete rights, isolate staging zones | Shared buckets or uncontrolled shared temp directories |
| **Data protection** | Protected transport channels, encryption at rest where suitable, manage keys and decryption rights | Assuming encryption automatically makes copies public |
| **Naming and metadata** | Assign random/unpredictable IDs, avoid PII in filenames/keys | Putting emails, tokens, ID numbers in paths or object keys |
| **Validation and content handling** | Validate input types and sizes, limit copy counts, protect file uploads | Trusting user-supplied filenames or writing payloads straight to logs |
| **Lifecycle** | Delete on success/error paths, TTL, sweeper, control retries and DLQ | Deleting only on the happy path |
| **Monitoring** | Metrics for copy count, age, size, deletion errors, unusual access | Waiting for an incident to search for temp files |
| **Sharing** | Download URLs with appropriate permissions and lifespan, track exports | Long-lived public links, sending real files into unauthorized chat |
| **Recovery** | Check snapshots, backups, replicas, restore configs | Assuming source deletion makes every replica disappear |

### Example: Creating a Temp File to Process a Report

The pseudocode below illustrates lifecycle rules for a job needing an intermediate file. For real applications, handler functions must implement steps using specific platform APIs and safeguards.

~~~text
function buildTemporaryReport(request, requester):
    assert authorized(requester, "CREATE_REPORT", request.scope)

    selected = queryOnlyRequiredFields(
        source = "support-tickets",
        fields = ["ticketId", "createdAt", "issueType"],
        scope = request.scope
    )

    tempRef = createPrivateTemporaryObject(
        randomName = true,
        restrictedReaders = ["report-worker"],
        encryption = "approved-storage-policy",
        expiryPolicy = "TEMP_REPORT_MAX_AGE"
    )

    try:
        writeValidatedRows(tempRef, selected)
        result = aggregateTicketCounts(tempRef)
        return publishOnlyApprovedAggregate(result, requester)
    finally:
        # Record outcome and retry cleanup if deletion fails.
        tryDeleteTemporaryObject(tempRef)

# A separate scheduled sweeper finds expired/orphan objects
# even if the worker is killed before running finally.
~~~

Three points to note:

- A `finally` block is normal error handling, **not guaranteed to run if the process is killed or the machine crashes**. An independent collector is required.
- Pseudocode does not implement the storage system's secure deletion mechanism; success of delete calls must be verified against actual APIs, versioning, and retention.
- If only ticket counts are needed, aggregates can be computed directly at the source or over restricted data **without creating temp files**; this is usually better to shrink the risk surface.

### Reducing Granularity Before Creating Copies

Suppose a job only needs request counts by day and type:

**Excessive copy:**

~~~json
{
  "ticketId": "T-17",
  "customerEmail": "user@example.test",
  "customerMessage": "Private conversation content",
  "issueType": "DELIVERY_DELAY",
  "createdAt": "2026-11-30T08:00:00Z"
}
~~~

**Reporting output:**

~~~json
{
  "date": "2026-11-30",
  "issueType": "DELIVERY_DELAY",
  "ticketCount": 1
}
~~~

If counts are too small or linkable to other sources, aggregated outputs still need inference-risk assessment. Selecting fewer fields does not automatically mean anonymous or PUBLIC.

## 9. Updates, Retention, and Deletion Requests from Source Data

When the SoR updates or deletes a record, temporary copies may not change automatically. For instance, a user changes their contact number while the cache keeps the old number; a running export job might continue using no-longer-valid data. The data map needs **sync or invalidation rules** matching each copy's purpose.

| Copy Type | When Source Data Changes | When Deletion Requested or Purpose Ends |
| --- | --- | --- |
| **Status cache** | Invalidate or update by version/TTL | Purge related keys; check persistence and replicas per config |
| **Queue message** | Review whether pending messages remain valid | Cancel/drop when possible; for delivered messages, handle at consumer per policy |
| **Retry/DLQ** | Evaluate whether payload is still needed for retries | Review retention and purge capability, avoid replaying revoked data |
| **Staging files** | Discard or regenerate if results depend on edited data | Delete artifacts and monitor failed cleanups |
| **Export files** | May have left direct system control | Track recipients, sharing duration, and applicable revocation/deletion workflows |
| **Logs/audits** | Do not necessarily overwrite past events | Handle per distinct purpose and retention obligations; avoid improper evidence deletion |
| **Backups** | Not always updated per individual record | Manage backup lifecycle, restores, and prevent reappearance of invalid data |

Not every deletion request results in immediate deletion in every store. Transaction retention obligations or investigative evidence may exist. Decisions must rely on purpose, processing basis, and specific retention, documented with accountable owners. On the other hand, one cannot use "backups exist" as an excuse to keep export files from finished tasks forever.

### Preventing Restored Data from Returning

When restoring a backup, data modified/deleted after the snapshot timestamp can reappear in the restored environment. Restore procedures need to reapply relevant changes or processing request lists, check access permissions, and assess extra copies created during recovery.

Completion of a deletion request should be reported within **verifiably checked scope**, stating which destinations were processed, which have retention exceptions, and subsequent expiration mechanisms.

## 10. Points to Watch with Logs and Test Data

### Logs Can Be Copies of Source Info

The path "request → temp file → job → response" often generates error logs and traces. If code logs raw requests or transformation results, logs can hold personal info just like temporary copies. Then the log store must be classified by actual content, with restricted readers and retention; deleting the temp file **does not delete the copy inside logs**.

Log events using schemas with minimal fields: operation type, outcome, system-generated correlation ID, duration, error code without secrets. Avoid logging bodies, auth headers, tokens, customer data, and paths containing sensitive values.

Example file-handling event:

~~~json
{
  "event": "temporary_report_cleanup",
  "jobRef": "job-7cc3",
  "copyRef": "copy-581d",
  "result": "deleted",
  "durationMs": 27
}
~~~

Reference IDs can still link back to sources and must be properly governed. Do not use emails or document numbers as IDs merely for search convenience.

### Test and Staging Do Not Inherently Lower Sensitivity

When reproducing bugs from production, engineers may export a small dataset to test. This copy can still contain personal data, and test access rights usually differ from production. Policy should prioritize:

- Using **synthetic or artificial data** for routine testing.
- If real data is necessary and approved, take only relevant parts, reduce sensitivity with suitable measures, and protect keys/mapping tables.
- Assigning owner, purpose, label, access rights, duration, and specific deletion mechanism for each copy set.
- Avoiding putting test files into source control, CI logs, public artifacts, tickets, or shared backups outside approved scope.

A copy with only name and email masked yet keeping order IDs or combinable data sufficient to deduce customers **is not necessarily anonymous**.

## 11. Measuring and Verifying Policy

Temporary copy policy is effective when the organization knows **how many were created, how many remain, what the oldest age is, and which copies exceed policy**. Several indicators can be tracked:

| Indicator | Purpose | Signs Needing Investigation |
| --- | --- | --- |
| Existing copy count by type and location | See actual scope | Abnormal spike after a release |
| Max copy age / age percentiles | Detect backlogs | Age exceeds approved time ceiling |
| Cleanup failure count | Verify deletion mechanism | Continuous retries without exception handling |
| Temp files missing owner/job | Detect orphaned copies | Unable to trace purpose or source |
| Message count in retry/DLQ and message age | Identify unexpectedly retained data | Sensitive payloads waiting too long |
| Exports still holding sharing rights | Monitor recipient scope | Non-expiring links or recipients who changed roles |
| Unauthorized accesses to staging/cache | Detect privilege overreach | Unrelated accounts reading data |
| Drift between inventory and real infrastructure | Verify data map completeness | Undeclared data stores or buckets |

Do not apply one fixed time threshold to every copy. For example, a request-serving cache may need to live very briefly; an overnight batch file may need longer; retry queues depend on error-recovery mechanisms. Each type needs **specific SLO/retention rules and business rationale**, aligned with organizational policy.

### Meaningful Test Cases

1. Successful job: temp file is deleted and cleanup evidence exists.
2. Job throws exception: deletion path or cleanup retry still runs, no sensitive payloads logged.
3. Worker killed abruptly: sweeper detects and handles artifacts without a live job.
4. Cache expires: API no longer returns stale values; verify related persistence/snapshot settings.
5. Consumer fails to process message: retry/DLQ has proper duration and read rights.
6. Deletion request from source: in-scope copies are found, updated/deleted, or exceptions recorded.
7. User changes role: read rights to staging files and exports are revoked appropriately.
8. Backup restore: permission policies and valid edits/deletions are re-applied.
9. Debug enabled: logs do not create new copies of access tokens or sensitive content.

Use **synthetic data with identifiable markers** when testing leakage flows, rather than injecting real personal data or production secrets into systems just to verify.

## 12. When an Unexpected Copy Is Discovered

Suppose operations discovers a staging folder holding CSV files with customer emails, persisting for weeks even though the job needs only minutes. Step-by-step handling:

1. **Determine scope:** file-creating source, content and sensitivity level, granted permissions, creation time, related jobs and copies.
2. **Stop new generation:** fix the copy-creating flow, reduce extracted fields, or pause excessive generation operations per process.
3. **Reduce access risk:** restrict readers, inspect access history, disable unnecessary shares, and assess exposure risk.
4. **Preserve appropriate investigation info:** coordinate with incident response if data may have been improperly accessed; avoid deleting needed evidence unilaterally.
5. **Remediate destinations:** handle staging files, exports, snapshots, logs, and relevant recipients per policy and valid requests.
6. **Prevent recurrence:** add TTLs, sweepers, copy-age metrics, alerts, error-path tests, and update the data map.

If tokens or secret keys are discovered in copies, evaluate revoking/rotating secrets per appropriate process. Do not copy raw tokens into tickets or chat channels to describe the incident.

## 13. Practice Exercise: Mapping a Report Generation Pipeline

A customer support app generates daily ticket count reports. The current pipeline is described as follows:

~~~text
Support DB (ticket + email + content)
   → Export entire table to CSV on worker machine
   → Upload CSV to staging bucket
   → Emit message containing CSV download URL via queue
   → Aggregation worker
   → Send report results via email

When worker errors:
   → Message goes to DLQ
   → Stack trace prints part of CSV content
   → Files on worker machine and staging bucket may remain intact
~~~

**Tasks:** (1) list copies needing inventory; (2) evaluate which data is excessively copied; (3) propose classification, sharing, and deletion controls; (4) describe checks required before putting the pipeline into production.

### Reference Solution Approach

**Step 1 – Build inventory.** Record at least the CSV file on the worker, object in the staging bucket, queue message and DLQ, error/trace logs, result copy sent via email, plus snapshots/backups if platform configures them. For each copy record source, purpose, owner, readers, data fields, classification level, creation time, and deletion rules.

**Step 2 – Minimization.** If the report only needs ticket counts by day, query or aggregate directly where valid access exists to produce output with date and count. When staging is still needed, export only calculation fields; do not copy emails or ticket content.

**Step 3 – Storage and sharing controls.** Staging bucket in a private zone with least-privilege access, encrypted transport, object keys without PII; queue passes only job ID or controlled reference instead of data content. Download links, if any, must have recipient limits, expiration, and access conditions. Assess small-group risk in aggregated reports.

**Step 4 – Lifecycle protection.** Cleanup runs on job success or error; independent job collects orphan files; expiration rules apply to staging, DLQ, and results; backups/versioning are inventoried with separate lifecycles. Never send raw stack traces containing sensitive data to emails or logs.

**Step 5 – Testing.** Trigger intentional errors after each stage, kill workers, test retries, check DLQ, measure files remaining past time ceiling, verify read/write permissions, and test deletion requests handled at relevant destinations.

### End-of-Lesson Checklist

- Can I point out **everywhere a temporary copy can appear**, including error paths, retries, logs, backups, and test?
- Does each copy have clear **purpose, owner, classification level, data fields, recipients, and lifespan**?
- Can we **avoid creating copies**, or create only aggregated/fewer-field versions while meeting functionality?
- Do expiration and deletion mechanisms work **on success, error, crash, and abandoned jobs**?
- Are TTL, versioning, replicas, snapshots, and restores accounted for accurately per platform behavior?
- Are there independent checks for **orphan copies, copy age, cleanup failures, and sharing rights**?
- When source data changes or needs deletion, is handling defined across **all related data locations**?

**Expected learning outcome:** learners can build data maps capturing temporary copies and error paths, identify classification and sharing risks, design data minimization, specify appropriate lifecycles, retention, and deletion, and verify via observation and testing that data does not continue persisting beyond approved purposes.
