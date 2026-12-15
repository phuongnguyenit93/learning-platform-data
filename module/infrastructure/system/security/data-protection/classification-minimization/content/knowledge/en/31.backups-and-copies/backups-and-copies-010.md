# Temporary Copy: Governing Temporary Copies to Prevent Out-of-Purpose Data Retention

A Spring Boot application lets customers upload PDF files to support appointment scheduling. The API receives the file, the multipart library writes data into a server temporary directory, a worker moves the file to object storage, an OCR engine generates extracted text, and the system sends an extract to the support team before returning a response. When the request succeeds, the database stores only an attachment reference. However, **temporary files on the application host**, **PDF page images in the OCR directory**, **retry jobs**, **caches**, **pending export files**, and **diagnostic archives generated on failure** can persist far beyond the original purpose.

Those copies do not become safe simply because their name contains “temp” or they sit in `/tmp`. They may contain **emails, contact details, sensitive notes, identity documents, tokens, or another tenant's content**. A primary-store data protection policy that overlooks temporary copies fails at data minimization and retention limitation.

A **temporary copy** is a copy of source data or a derived representation created **to complete a specific processing stage**, with an explicit purpose, access scope, storage location, end-of-need trigger, and disposal mechanism. It may be a **temp file, object staging artifact, extracted archive, cache/queue entry, operation snapshot, rendered preview, OCR text, or queued export**. A “short” lifetime is merely an intent; to be genuinely temporary, it requires **enforceable and verifiable expiry/cleanup**.

This lesson belongs to the **Backups and Copies** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides the design of data classification and minimization policies from inventory, sensitivity labels, purposes, and sharing scope through masking, collection limitation, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle. Temporary copies are the easily overlooked link between **legitimately processed data** and **unmanaged shadow copies**.

After this lesson, learners can:

- Distinguish temporary copies from sources of truth, caches, backups, replicas, archives, logs, permanent exports, and transient in-memory state.
- Identify temporary copies across file uploads, HTTP multipart, PDF/OCR, ETL, queues, build/test pipelines, containers, serverless, data warehouses, AI/RAG, printing, desktops, and vendors.
- Build a **copy inventory/data map** with classification, purpose, owner, tenant/record scope, storage, TTL, and downstream dependencies.
- Apply **data minimization, least privilege, isolation, encryption, allowlisted fields, and bounded retention** at each processing step.
- Design **safe cleanup** across happy paths, validation errors, exceptions, timeouts, cancellations, retries, and restarts.
- Evaluate differences among unlink/delete, TTL, cache eviction, object version purge, cryptographic erasure, secure sanitization, and backup handling.
- Write YAML policies, inventory SQL, Java/Spring Boot skeletons, pseudocode, Mermaid diagrams, JSON audits, and test suites.
- Verify cleanup without spawning additional raw PII copies in logs, incident tickets, or evidence.

> **Scope limit:** This is an architectural and operational guide, not a single universal retention period for every temporary copy. TTLs, processing conditions, and disposal mechanisms must fit the approved purpose, policy, legal/contractual conditions, and actual system capabilities. Examples use synthetic data; never use real customer files as fixtures.

## 1. Why is a temporary copy a distinct governance object?

Even when data enters a system for a valid purpose, each processing step can spawn a new storage location:

- Multipart requests get buffered to disk before the controller runs.
- A document-parsing library writes intermediate files.
- A worker copies a file into a staging directory before object upload.
- A PDF renderer generates HTML or image previews.
- Batch ETL writes temporary CSVs before loading into a warehouse.
- A consumer places failed messages with full payloads onto a dead-letter queue.
- An AI pipeline extracts OCR text, splits chunks, and caches prompts.
- An export generated for a vendor fails during delivery.
- A print spooler retains content after the user cancels printing.
- Application failures create heap dumps, crash dumps, or support bundles.

If every component assumes “this copy is only temporary” without assigning an owner, a short data pipeline can produce **dozens of new storage locations**.

### 1.1. Three decision questions

1. **Is creating a copy even necessary?** Can streaming, field projection, or operating on already-scoped source data avoid duplication?
2. **If unavoidable, how is the copy governed?** Who, what purpose, where, what TTL/cleanup, and what permissions?
3. **How do we verify disposal?** What events, reconciliation, scans, tests, and exception states exist?

### 1.2. Temporary does not mean anonymous

A file that is encrypted, randomly renamed, compressed, placed in `/tmp`, or given a TTL can still be a **copy of personal/sensitive data**. Classification is generally inherited or re-evaluated based on **remaining content**, never directory names.

### 1.3. A temporary copy can still be governed by policy

For instance, a customer attachment may need retention under a support workflow, whereas **rendered images for OCR** only need to exist for the active job. The fact that the source is retained longer does not justify keeping temporary rendered images for the same duration.

## 2. Distinguishing copy types and states

| Type | Why it exists | Can it be temporary? | Key governance questions |
|---|---|---|---|
| **Primary/source of truth** | Stores authoritative records | Not by default | Purpose, retention, access, deletion |
| **Replica** | Increases availability/read throughput | Usually not a workflow temp copy | Replication, permissions, consistency |
| **Backup/snapshot** | Disaster recovery | Has its own lifecycle | Retention, encryption, restore/deletion replay |
| **Temporary working copy** | Parse, transform, render, upload | Yes, with finish/cleanup | TTL, isolation, finalization |
| **Cache** | Accelerates retrieval | Can have a TTL | TTL, invalidation, sensitive fields |
| **Queue/retry payload** | Delivery or retry handling | Can be time-bounded | Queue retention, DLQ, replay |
| **Export/download file** | Transfers data to a recipient | Not automatically temporary | Recipient, data schedule, output retention |
| **Archive** | Preserved for obligations/value | Not by default | Access purpose, review, expiry |
| **Log/trace/crash dump** | Observability/diagnostics | Separate retention | Raw PII/secret capture, collectors |
| **AI/RAG derivative** | Search/inference | Can be temporary or long-lived | ACLs, lineage, cache, deletion |
| **Clipboard/print spool** | Interaction support | Typically short-lived | OS/app handling, device/physical copies |
| **Test/staging copy** | Testing | Can be project-scoped temp | Synthetic data, cleanup, restricted environment |

**An object can change roles**: a file created to send to a vendor in 5 minutes becomes a permanent export if saved/retained on the receiving side. The lifecycle owner must update classification, purpose, recipient, and retention accordingly.

### 2.1. Is “transient memory” a copy?

Data in memory/buffers can also create exposure via crash dumps, swap, telemetry, debug snapshots, or memory inspection. Not every buffer requires an inventory registry row, yet **unintended persistence paths** need threat modeling and controls. You cannot promise that clearing a Java variable removes all physical copies from RAM.

### 2.2. Is a “temporary file” the same as ephemeral storage?

**Temporary file** refers to a file used for transient work. **Ephemeral storage** describes the lifecycle of a machine/instance resource—not guaranteed immediate secure erasure upon job completion. Container restarts, node reallocations, volume mounts, and snapshots have platform-specific semantics.

## 3. Lifecycle of a temporary copy

~~~mermaid
flowchart TD
    A["Purpose: process specific file/job"] --> B{"Can copying be avoided?"}
    B -- "Yes" --> C["Direct stream or projection"]
    B -- "No" --> D["Verify actor, source, classification"]
    D --> E["Allocate trusted temp location + owner/job ID"]
    E --> F["Write minimal payload / bounded size"]
    F --> G["Process in authorized workflow"]
    G --> H{"How did it end?"}
    H -- "Success" --> I["Finalize approved output"]
    H -- "Failure/timeout/cancel" --> J["Abort & bounded retry policy"]
    I --> K["Cleanup temporary inputs/intermediates"]
    J --> K
    K --> L["Verify accessible copies & reconcile"]
    L --> M{"Complete?"}
    M -- "Yes" --> N["CLOSED_FOR_TEMP_SCOPE"]
    M -- "No" --> O["PARTIAL / OWNER / REMEDIATION"]
    C --> P["No extra temp copy created"]
~~~

### 3.1. More than just “success” and “failure”

A practical state machine:

~~~text
PLANNED
  -> ALLOCATED
  -> WRITING
  -> PROCESSING
  -> READY_FOR_FINALIZATION
  -> FINALIZED | FAILED | CANCELED | TIMED_OUT
  -> CLEANUP_PENDING
  -> CLEANUP_ATTEMPTED
  -> CLEANUP_VERIFIED | CLEANUP_PARTIAL | UNKNOWN
~~~

Separate **business output finalized** from **temporary copy cleaned up**. An HTTP 200 can return before cleanup runs, and retry jobs may still retain data.

### 3.2. When is a temporary copy considered “closed”?

A temporary copy should only be treated as closed under policy when:

- The processing need is completed, canceled, or expired.
- No authorized consumer is still using it.
- Valid output has moved to its approved destination.
- Cleanup has executed across all in-scope storage locations.
- No outstanding retries/DLQs remain, or they are handled separately.
- Verification/reporting matches the risk level.
- Any unverified items have an explicit owner and status.

Never mark “completely erased on all media” solely because a filesystem path is no longer visible.

## 4. Data map: where can temporary copies be created?

A PDF upload and report-generation flow:

~~~mermaid
flowchart TD
    A["Browser upload"] --> B["Ingress / proxy body handling"]
    B --> C["HTTP multipart temp storage"]
    C --> D["Application validation"]
    D --> E["Malware/content scanner staging"]
    E --> F["PDF parser / temporary images"]
    F --> G["OCR text / intermediate JSON"]
    G --> H["Approved support summary"]
    H --> I["Authorized object store"]
    G --> J["Search/AI input candidate"]
    D --> K["Exception log / diagnostic capture"]
    F --> L["Temporary cache / local spool"]
    H --> M["Temporary vendor export"]
    M --> N["Approved recipient / transfer"]
    C --> O["Host disk / container volume / snapshots"]
~~~

**Not every flow has all components.** What matters is inspecting the actual layers capable of writing bodies/files—including libraries or SDKs running before your controller executes.

### 4.1. Commonly overlooked locations

| Location | Example temporary copy | Why it gets missed |
|---|---|---|
| Reverse proxy/API gateway | Request body buffering | App team only inspects the service |
| Servlet container/multipart | Uploaded part on disk | Framework creates it automatically |
| Browser | Download cache, offline file | Invisible to backend |
| PDF/OCR library | Images, text, fonts, extracted tables | Nested library writes to temp directory |
| Archive processing | Unpacked ZIP, tar, temp output | Cleanup skips nested paths |
| ETL/analytics | CSV/parquet staging, scratch tables | Data team has a separate owner |
| Job orchestration | Retry payload, checkpoint | Failure paths retain longer than success |
| Observability | Raw payload debug, crash reports | “Only enabled on errors” |
| Container/node | Writable layer, emptyDir, mounted temp | Pod deletion does not explain every volume |
| CI/test | Artifacts, screenshots, fixtures | Synthetic and prod data get mixed |
| Email/print | MIME spool, print queue, PDF intermediates | Handled outside the main app |
| AI | OCR text/chunks/prompt cache | Model pipelines lack lineage |
| Vendor | Upload staging and diagnostic copies | Contracts mention only main data stores |

## 5. Copy inventory: minimum things you must know

A registry may contain:

| Field | Meaning | Hypothetical example |
|---|---|---|
| **copy_ref** | ID of the temp copy or temp artifact group | tmp-attachment-job-demo-42 |
| **source_asset_ref** | Source and version | support/ticket-demo-9@v3 |
| **purpose_ref** | Processing purpose/stage | OCR_FOR_VERIFIED_SUPPORT_CASE |
| **classification_ref** | Sensitivity label and data categories | CONFIDENTIAL, CONTACT_EMAIL |
| **owner_ref** | Accountable lifecycle owner | team/support-data |
| **technical_custodian_ref** | Storage/job custodian | team/document-processing |
| **actor/workload_ref** | Principal creating the temp copy | service/ocr-worker |
| **tenant/record scope** | Authorization boundary | verified-tenant/job ref |
| **location_ref** | Managed temp volume, bucket/prefix, queue | temp-object-zone-v2 |
| **creation_trigger** | Event that created it | upload accepted |
| **expiry_trigger** | When the need ends | job completed/canceled/expired |
| **retention_policy_ref** | Approved retention duration | OCR_TEMP_POLICY_V2 |
| **cleanup_method_ref** | Object/key/path/version deletion method | DELETE_SCOPED_ARTIFACT_V2 |
| **encryption/access policy** | Who may access it | service identity only |
| **dependency refs** | Related derived artifacts | pages, OCR text, previews |
| **status/evidence_ref** | Active or disposed state | cleanup-reconcile-demo-9 |
| **exception/hold refs** | Applicable hold obligations | case-hold-demo-5 |

You do not need a registry row for every micro-buffer, yet **all temp zones/artifact classes holding sensitive data** must be inventoried sufficiently to drive policies and tests.

### 5.1. Temporary copies also have lineage

If temp file A generates images B, OCR text C, and JSON D, deleting A does not make B–D vanish. Bind **job ID/source version/tenant** into namespaces and manifests so all descendants can be traced.

### 5.2. Unknown copies

If a newly added library writes files to a system path unknown to owners, never assume it is covered by the cleanup manifest. Record status **UNKNOWN/REVIEW**, inspect system behavior, and expand coverage.

## 6. How classification and purpose apply to temp copies

A temporary copy typically **inherits the risk of the source data**; classification can only be adjusted after assessing whether transformation genuinely reduces identifiability/sensitivity.

| Source data | Created temporary copy | Appropriate assessment |
|---|---|---|
| Contact email | Verbatim CSV staging | Still contains personal contact |
| Ticket free text | OCR text | May contain newly surfaced PII |
| Confidential PDF | Page image | Still confidential |
| Secret token | Debug dump | Still secret; prevent dump creation |
| Raw bookings | Monthly count | Evaluate aggregates/small groups |
| Partially masked email | Text preview | Does not automatically become anonymous |
| HMAC identifier | Join scratch table | Linkable; requires valid purpose |
| Encrypted archive | Unpacked temp files | Plaintext carries higher risk than encrypted input |
| AI context | Prompt cache | Depends on fields/content, provider, and scope |

### 6.1. Do not use “tmp” to downgrade labels

A policy stating “any file in `/tmp` is PUBLIC because it will be deleted soon” is flawed: a directory name is not a data classification.

### 6.2. Step-level purpose minimization

If OCR exists solely to extract **a ticket's error code**, there is no need to retain every page image, email, and note after extraction completes. Before generating temp outputs, select **field projection, cropped/selected pages, sanitized summaries**, or other approved methods if business meaning is preserved.

### 6.3. Temporary copies create no new processing rights

A source permitted for customer support does not permit routing its temp files to marketing, external AI models, or personal cloud accounts. Recipients and purposes must be verified independently of a temporary copy's lifetime.

## 7. Access control and isolation for temporary copies

A multi-tenant temp area should be designed with:

- Namespaces isolated by **job/workload/tenant scope**.
- Least-privilege permissions and proper file ownership/ACLs.
- No shared world-readable/world-writable directories without controls.
- Unpredictable path/file names containing no emails or phone numbers.
- Path traversal/symlink race protections during read/write/delete.
- Restricted user filenames; never trust raw client filenames as filesystem paths.
- Encryption at rest where required by policy/risk, plus transport security during copies.
- Restricted admin/diagnostic vendor read access to temp storage.
- Limits on file sizes, quotas, artifact counts, and concurrency.
- Isolation of dev/test environments from production.
- No direct public static web serving from temp directories.

### 7.1. A valid path does not mean authorized access

A valid filename like `report.pdf` can still belong to another tenant. File-opening flows must verify **identity, record scope, and job ownership**, not merely sanitize dots or slashes.

### 7.2. Filenames themselves can leak data

Naming files after customer emails or case numbers in `/tmp` can expose PII via directory listings, metrics, or error messages. Use **opaque job/copy references** with protected mappings and separate retention.

### 7.3. Temporary URLs and signed URLs

Short-lived URLs shorten link exposure windows, yet **do not delete files** in backing stores, revoke already downloaded copies, or replace field-level authorization. Object cleanup and version management are still required.

## 8. Minimize copy creation before thinking about cleanup

The usual priority order is:

1. **Do not collect unnecessary data.**
2. **Avoid creating copies if streaming/bounded memory is safe and sufficient.**
3. **Generate only the projections/transforms required for the purpose.**
4. **Use dedicated, scoped temp zones with appropriate encryption and permissions.**
5. **Enforce capacity limits and lifecycles at allocation time.**
6. **Clean up on the success path and every failure path.**
7. **Run janitors/reconcilers and capture evidence for missed copies.**

### 8.1. Streaming is not magic

Streaming avoids writing full files to disk at the application layer, yet proxies, HTTP libraries, drivers, multipart object uploads, or the OS may still buffer or spool. Assess the **entire pipeline** rather than claiming “zero copies” while another component writes to disk.

### 8.2. Bounded-memory processing

Avoid loading entire large files onto the heap or allocating huge byte arrays, which elevates crash-dump risk, memory pressure, and DoS exposure. Size limits, streaming parsers, and backpressure controls reduce intermediate copies.

### 8.3. Safer data products

If BI only needs counts, build aggregates from a controlled source; do not export all customers to a temporary CSV and drop the email column only in the final report. **Minimization at the source** reduces how much content requires cleanup.

## 9. Retention of temporary copies: do not use one fixed TTL for everything

A sound policy defines:

- **Start trigger:** file allocation, upload completion, or job start?
- **End trigger:** processing finished, request canceled, approval expired, or purpose ended?
- **Maximum age:** upper bound for uncleaned artifacts, aligned with risk/policy.
- **Normal cleanup:** immediate/bounded after use where feasible.
- **Failure cleanup:** retry/backoff, orphan scanning, quarantine.
- **Hold/exception:** when retention is legitimately required, under what state and authority?
- **Location semantics:** local file, ephemeral volume, cloud object, queue, or vendor.
- **Proof:** how inaccessibility or disposal is verified per method.
- **Restoration:** can snapshots/backups reintroduce temporary data?
- **Owner:** who receives alerts when temp objects become overdue?

### 9.1. “Redis 1-hour TTL” is not a universal answer

A key TTL does not clean up PDFs in object storage; cache TTLs do not guarantee immediate deletion of disk snapshots. Methods must fit each copy class.

### 9.2. Do not confuse temp retention with source retention

A source ticket may require statutory retention while a scratch file is needed only for one job. Conversely, a temp artifact promoted into official evidence under hold must **transition to an authoritative management path/state**, not sit silently in `/tmp` forever.

### 9.3. When jobs are still running

Janitors must not delete data actively used by a legitimate job simply because the file timestamp looks old. Use bounded job leases/heartbeats or active states—while preventing hung workers from renewing leases indefinitely.

## 10. Cleanup: execution mechanisms and limitations

| Method | Typical outcome | Important limitation |
|---|---|---|
| File unlink/delete | Path/entry removed from filesystem namespace | Does not prove all blocks/backups/snapshots are gone |
| Secure overwrite/sanitize | Can sanitize data on suitable media/systems | SSDs, wear leveling, and snapshots complicate guarantees |
| Volume/container teardown | Frees runtime resources | Mounts, snapshots, logs, and external stores may remain |
| Cache invalidate/TTL | App loses scoped key access | Eviction timing, persistence/replicas, stale readers |
| Object delete | Removes object/current view via API | Versioning/delete markers/replication require separate checks |
| Object lifecycle expiry | Asynchronous policy-based purge | Does not prove immediate deletion upon job completion |
| Queue message ACK | Marks message handled per broker semantics | Retries/DLQ/log retention behave differently |
| Purge search index | Removes docs/chunks per index semantics | Caches, snapshots, and rebuilds still need checks |
| Drop staging table | Removes temp table from catalog/queries | Backups/snapshots/WAL may still hold rows |
| Crypto erasure | Renders data unreadable when properly designed | Depends on key hierarchy, plaintext copies, holds |
| Vendor delete request | Requests disposal by recipient | Request/ACK is not verified deletion evidence |
| Shredding paper | Physically destroys paper copies | Scans/cameras/other copies may still exist |

### 10.1. Missing from a directory does not prove “secure erase”

After unlinking, data may persist in filesystem internals, snapshots, storage media, or other copies depending on platform and threat model. Never promise **physical erasure** solely from `File.exists()` returning false.

### 10.2. Files still open when deleted

On many Unix-like systems, unlinking removes the name while processes holding open file descriptors can keep reading contents until handles close. On Windows, delete semantics depend on share modes/handles. Manage **stream closing, active consumers, and verification**, not just calling a delete API.

### 10.3. Clean unneeded files without breaking retained records

A temporary output can be promoted into an approved durable asset. Once promoted, it **is no longer a temp artifact**; workflows must transfer owner, policy, classification, and ACLs before the janitor sweeps it.

## 11. Happy paths, failure paths, and crash recovery

| Operation state | Risk | Mitigation |
|---|---|---|
| Upload succeeds | Multipart file stays in temp | Cleanup at completion boundary |
| Validation rejected | File written before controller runs | Framework/ingress cleanup policy |
| Parser error | Intermediate images/text remain | `finally` + bounded cleanup retries |
| Client cancels request | Worker keeps running or abandons temp | Cancellation tokens + job ownership |
| Process crash | `finally` never runs | Reconciler locates orphan artifacts |
| Node restart | Disk/mounts remain or unclear state | Storage lifecycle policy + startup sweep |
| Network timeout | Upload succeeded while client saw error | Idempotency + remote object inventory |
| Background retry | Duplicate copies accumulate | Versioned job IDs, deduplication |
| Consumer DLQ | Payloads kept per queue retention | DLQ owner and TTL/permissions |
| Rolling deploy | Old workers own older temp files | Handover/lease expiry |
| Disk full | Partial files stay, cleanup fails | Quotas, disk-pressure alerts, janitor |
| Hold/incident | Relevant copy needs scoped preservation | Approved quarantine/evidence store, not endless temp |

### 11.1. `try/finally` is necessary but insufficient

A well-written `finally` block cleans up during normal runtime errors. It **does not execute during every crash, `kill -9`, power loss, or host failure**. Pair it with a job registry, lifecycle controller, sweeper, and periodic reconciliation.

### 11.2. Retries should enforce idempotency

If retried requests spawn a fresh temp copy each time, excess data accumulates. Idempotency keys bound to **job, asset/source version, actor/scope, and operation** avoid duplicate allocations, though they do not replace permissions or TTLs.

## 12. Multipart uploads and pre-controller temporary files

A Spring Boot service may use multipart handling in the servlet container or framework before controller logic runs. Verify:

- Is the body streamed or buffered at the proxy/gateway?
- At what threshold does the framework spill to disk?
- Where is the temporary directory configured?
- Can scanners read/move the file through staging?
- Is the filename field validated/sanitized and excluded from filesystem paths?
- How are uploaded size, total request size, and file count bounded?
- Does the controller move/copy into a managed zone or leave the temp path active?
- How are temp files handled on validation rejections and exceptions?
- Could async workers hold references after the framework cleans the file?
- How do crons/sweepers handle orphaned files?

### 12.1. Using a “multipart file” API does not guarantee zero disk writes

Upload APIs may use memory or disk depending on configuration, payload size, and container. Test **on actual deployment environments**; never claim memory-only operation by assumption.

### 12.2. Never use original filenames on the server filesystem

If a user uploads `customer-email-list.csv`, the name itself can reveal data categories. If it contains traversal sequences, unsafe handling can write outside the temp root. Use **server-generated opaque names** inside a controlled directory and decouple original filenames from paths.

## 13. ETL, BI, and staging data

A BI pipeline:

~~~mermaid
flowchart LR
    A["Transactional DB"] --> B["CDC / Extract"]
    B --> C["Scratch CSV/Parquet"]
    C --> D["Staging table"]
    D --> E["Approved aggregate"]
    E --> F["BI dashboard"]
    C --> G["Temp files / job artifacts"]
    D --> H["Warehouse snapshots / query cache"]
    G --> I["Cleanup + verify"]
    H --> I
~~~

### 13.1. Questions before creating scratch artifacts

- Do raw emails/phones need to enter scratch space at all?
- Can aggregation/filtering happen at the source?
- Does field-level classification propagate across schemas?
- Do Spark/SQL engines spill data to local disk?
- Do data-lake temp prefixes keep object versions?
- Do warehouse query results have separate caches and retention?
- Do ETL workers dump failed rows into logs/quarantine?
- Does the derived data product have its own owner and purpose?

### 13.2. Temporary tables do not automatically get long-term retention

A staging table named `tmp_customer_2026` can linger for months if a pipeline is abandoned. Establish **naming conventions, asset catalogs, owners, expiry, janitors, and approvals** to separate staging from core business tables.

### 13.3. Malformed/unparseable rows

If a row fails schema checks, never dump full PII records into shared debug logs. Use **error codes, schema versions, safe row references**, and restricted quarantine with separate retention if inspection is truly necessary.

## 14. Backups and temporary copies: a confusing intersection

A temp volume, staging prefix, or scratch dataset can be captured inadvertently by backups when:

- Backup agents sweep temp directories.
- VM snapshots capture disks holding spill files.
- Object storage enables versioning/replication by default.
- Database backups include staging tables.
- DR snapshots include locally mounted volumes.
- Cloud service retention holds intermediate objects.

### 14.1. “Exclude temp from backups” must be a verified policy

Temp directories can be excluded from backups **if aligned with restore requirements**. However:

- Excluding the wrong path can lose unfinalized business data.
- Other system snapshots may still capture temp areas.
- Backup agent behavior must be verified.
- Running jobs may need checkpoints covered by their own policy.
- After restoration, stale temp artifacts can reappear or become orphaned.
- Never break legally held snapshots solely to force-purge temp artifacts.

### 14.2. Restores must inspect stale temporary copies

When restoring a snapshot holding an unsent temp export, the application must not publish it automatically after restore. The workflow should:

1. Isolate the restored environment.
2. Identify temp artifacts, source versions, and job states.
3. Reconcile against current purposes, authorizations, and deletion/retention decisions.
4. Dispose of or quarantine artifacts that are no longer valid.
5. Reapply downstream deletion ledgers where needed.
6. Resume only jobs that remain explicitly authorized.
7. Record states and evidence of restore checks.

### 14.3. Encryption does not replace deletion

A backup containing encrypted temp files still carries data scope and retention. While the key exists, content can be decrypted; if keys are revoked, evaluate shared keys, plaintext copies, and retention obligations. Never equate key rotation with secure erasure.

## 15. Containers, Kubernetes, and ephemeral storage

In containers, temporary copies can live in writable layers, system directories, mounted volumes, Kubernetes `emptyDir` (disk or memory-backed by configuration), PVCs, host paths, sidecar caches, node logs, and runtime snapshots.

### 15.1. Pod termination does not mean all copies vanished

A volume lifecycle may bind to a pod, yet data can linger in mounted storage, backups, snapshots, or external logs. **Resource deletion** is not **storage sanitization**. Inspect the actual OS, mounts, nodes, and provider; never assert secure erasure simply because a pod disappeared.

### 15.2. Quotas and isolation

- Separate temp namespaces by workload/job/tenant where feasible.
- Control container/host file permissions and UIDs.
- Enforce quotas on size, artifact count, age, and concurrency.
- Avoid privileged containers or broad `hostPath` mounts unless required.
- Block path traversal, symlink escapes, and static file exposure.
- Alert on disk pressure, evictions, and orphan objects.
- Test rolling updates, worker crashes, autoscaling, and mount changes.

### 15.3. Memory-backed temp

RAM/`tmpfs` avoids certain direct disk writes yet increases memory pressure, OOM/eviction risks, and potential swap/dump exposure depending on environment. Never treat “in-memory” as a guarantee against extraction.

## 16. Serverless and cloud object staging

Serverless functions/cloud jobs may use local temp filesystems, reuse execution environments, and retry. Never assume data is securely wiped after each invocation.

A sound design includes:

1. Job-scoped opaque prefixes; no emails in paths.
2. Intent registration before allocation to prevent orphans.
3. Zone/prefix/workload-scoped IAM without unnecessary bucket-wide access.
4. Encryption, classification, retention, and quotas.
5. Lifecycle rules paired with active cleanup.
6. Version-aware object deletion when versioning is enabled.
7. Aborting abandoned multipart uploads per approved methods.
8. Retry/idempotency to avoid duplicated temp copies.
9. Reconcilers for stale/orphaned prefixes.
10. Testing cross-region replication, warm environment reuse, and failed invocations.

### 16.1. Delete markers and object versions

Deleting an object key may only write a delete marker when versioning is active. Previous versions, snapshots, and replicas require separate handling; never report “bucket clean” merely because listing current objects returns zero.

### 16.2. Restores and replication

A temp copy replicated to another region is itself a copy needing an owner. After restore, never resume workflows on old temp exports if current purpose/authorization has ended.

## 17. ZIP/TAR, PDF, OCR, and hidden content

File conversions can generate ZIP extraction folders, nested archives, PDF page images, thumbnails, OCR text, temporary JSON, form fields, embedded files, HTML previews, malware-scanner quarantine files, and debug outputs.

### 17.1. Archive bombs and path traversal

Cap compressed/uncompressed sizes, entry counts, nesting depth, expansion ratios, and timeouts; validate entry paths and block traversal/symlink escapes. Use maintained libraries and never extract into broadly shared folders. Clean up **all descendants**, not just the source archive.

### 17.2. Redacted outputs do not replace intermediate cleanup

A redacted final PDF does not prove raw page images, text layers, or OCR scratch files were removed. Manage both final exports and working copies. Drawing a black overlay box does not reliably scrub underlying text layers.

### 17.3. Malware scanners are data processors

Scanners may stage/quarantine files or upload samples to the cloud depending on configuration. Security and data owners must inspect scan locations, permissions, purposes, retention, and copies rather than assuming in-memory scanning.

## 18. Email, printing, exports, and desktop copies

~~~mermaid
flowchart LR
    A["Approved report request"] --> B["Server-side reduced projection"]
    B --> C["Temporary CSV/PDF render"]
    C --> D{"Destination"}
    D -- "Managed repository" --> E["Controlled export"]
    D -- "Email" --> F["Approved recipient"]
    D -- "Print" --> G["Print spool + secure release"]
    D -- "Download" --> H["Client copy"]
    C --> I["Cleanup local render"]
    E --> J["Downstream lifecycle"]
    F --> J
    G --> J
    H --> J
~~~

### 18.1. Deleting a PDF does not shred paper

Print spoolers, Print-to-PDF outputs, printed sheets, and printers have separate lifecycles. Deleting the server render neither recalls paper sheets nor removes client downloads. Print DLP, managed destinations, and independent export governance are needed.

### 18.2. MIME staging and retries

Notifications can create temporary MIME attachments, retry payloads, and vendor copies. Emails belong inside valid delivery boundaries—never inside general logs or debug archives. Timeouts do not prove recipients never received the message.

### 18.3. Browsers and end-user devices

Download folders, browser caches, mobile file providers, offline copies, and cloud-sync folders are untouched by backend `/tmp` cleaners. Once downloaded by a user, it becomes a **recipient/export copy** needing its own policy.

## 19. AI/RAG: prompts, OCR, chunks, and indexes

~~~mermaid
flowchart TD
    A["Ticket/PDF source"] --> B["OCR/parser"]
    B --> C["Temporary text/chunks"]
    C --> D["Prompt/context copy"]
    C --> E["Search/vector index"]
    D --> F["Approved model endpoint"]
    D --> G["Prompt logs/cache"]
    E --> H["Retriever"]
    I["Source changed/deleted"] --> J["Lineage-based cleanup"]
    J --> C
    J --> D
    J --> E
    J --> G
    J --> H
~~~

### 19.1. Temporary context still carries permissions and classification

A prompt containing an email remains personal data even if it exists for seconds. Prompting “do not reveal the email” does not stop the provider from receiving raw input. Minimize before ingestion/context assembly, enforce source ACLs, use approved endpoints, and govern outputs.

### 19.2. Temp copies vs. long-lived data products

OCR text may sit in a working directory, while embeddings/chunks/indexes are durable search data products. Each layer needs lineage, retention, permissions, and deletion; do not label durable indexes as TEMP to bypass governance.

### 19.3. Provider retention and request timeouts

Clearing local prompt caches does not erase provider-side copies. A timeout can occur after the provider received the request; without verification, record `SUBMISSION_UNKNOWN/PARTIAL`. Never claim “the model forgot the data” based on a local delete.

## 20. Test/staging, CI artifacts, and synthetic fixtures

Production records can accidentally enter unit-test outputs, browser screenshots/HAR captures, test DB dumps, container layers, build caches, retained CI logs, and support bundles.

### 20.1. Synthetic data by default

Use synthetic emails, attachments, canary tokens, tenants, and records. Never push raw customer exports into CI or shared chat to debug when a synthetic fixture reproduces the bug.

### 20.2. CI runner completion does not delete artifacts

Logs, test reports, image layers, and cached artifacts have their own retention and storage. Restrict downloads, permissions, expiry, and cleanup. Temporary files must never bake into shared container image layers.

### 20.3. When viewing real data is strictly required

Use approved restricted environments, strict scoping, authorized personnel, metadata audits, expiry, and policy-compliant cleanup/holds. Never upload raw dumps to public issues.

## 21. Vendors, third-party SDKs, and external copies

OCR, AI, malware-scanning, email-delivery, PDF-conversion, or managed-print vendors can create staging copies, caches, logs, backups, and subprocessor transfers.

| Question | What to check |
|---|---|
| Purpose | What is the vendor authorized to do with content? |
| Scope | Which files, fields, tenants, and records? |
| Minimization | Can minimized data be sent instead? |
| Temporary storage | Where are staging, logs, and caches created? |
| Retention | When and how are copies disposed of? |
| Access | Who can read them? |
| Subprocessors | Do additional third parties receive copies? |
| Evidence | What job/transfer statuses and attestations exist? |
| Exceptions | What policies cover holds, incidents, and backups? |
| Contract exit | How are copies handled upon termination? |

An email stating “deletion request received” is merely **ACKNOWLEDGED**, not verified deletion. Record assurance based on evidence and assign `UNKNOWN/PARTIAL` states to owners.

### 21.1. Debugging rarely needs full raw payloads by default

If a vendor only needs error codes, service versions, and safe `jobRef` identifiers, send those metadata fields instead of entire customer PDFs/CSVs. When raw access is truly necessary, enforce separate scoping, approval, and retention.

## 22. Architecture: policy, copy registry, cleanup controller, and reconciler

A temporary-copy governance system relies on three responsibility layers:

1. **Policy/governance:** source classification, purpose, owner, retention, holds, and recipients.
2. **Runtime lifecycle:** intent registration, allocation, processing, finalization, cleanup, leases/retries.
3. **Evidence/reconciliation:** checking real storage presence, reconciling the registry, resolving orphans/partials.

~~~mermaid
flowchart TD
    A["Authorized request/job"] --> B["Policy: source + purpose + classification"]
    B --> C{"Is a copy truly needed?"}
    C -- "No" --> D["Stream or projection"]
    C -- "Yes" --> E["Registry intent + owner + expiry"]
    E --> F["Allocate scoped temp resource"]
    F --> G["Process with limits"]
    G --> H["Validate approved output"]
    H --> I["Cleanup all intermediates"]
    G --> J["Error/timeout/cancel"]
    J --> I
    I --> K["Verify per location"]
    K --> L{"Sufficient evidence?"}
    L -- "Yes" --> M["CLOSED_FOR_DECLARED_SCOPE"]
    L -- "No" --> N["PARTIAL/UNKNOWN + owner"]
    N --> O["Janitor + remediation"]
    O --> K
    P["Actual storage scan/lineage"] --> O
~~~

### 22.1. Register intent before creating objects

If metadata is written **after file creation**, a mid-flight crash leaves an orphan invisible to the registry. Register intent/lease prior to allocation, update location upon success, and have a reconciler diff actual storage against expected objects. Because metadata and storage may cross transaction boundaries, design **recoverable state, outbox patterns, or equivalent reconciliation**.

### 22.2. Leases and heartbeats

Janitors must distinguish:

- Legitimate jobs actively using artifacts.
- Expired leases after crashes.
- Slow jobs still within approved processing.
- Finalized jobs whose cleanup has not run yet.
- Retries safely reusing scoped artifacts.
- Files promoted into approved durable data products.
- Legal holds requiring transfer to an evidence store.

Never delete solely by stale modification time while a job holds valid authority. Likewise, prevent heartbeats from extending indefinitely past expired approvals/purposes.

### 22.3. Orphaned copies and unscannable zones

A registry can reconcile only inventoried, accessible zones. An unregistered bucket or BYOD endpoint cannot be declared “verified clean” merely because the root scanner saw nothing. Record **coverage limits** and assign an owner.

## 23. Sample YAML policy for temporary copies

This is a **conceptual lesson schema**, not native syntax for Spring Boot, Kubernetes, cloud storage, or DLP vendors.

~~~yaml
policy_id: TEMP_COPY_PROTECTION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Backups and Copies
topic: Temporary copy
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  lifecycle_owner_ref: team/data-governance
  data_owner_ref: team/booking-business
  technical_owner_ref: team/document-platform
  security_reviewer_ref: team/security
  retention_policy_ref: APPROVED_TEMP_RETENTION_V2
  missing_owner: RESTRICT_AND_ESCALATE

data:
  classification_registry_ref: BOOKING_DATA_LABELS_V3
  purpose_registry_ref: BOOKING_PURPOSES_V2
  require_verified_tenant_and_record_scope: true
  inherit_source_classification: true
  reclassify_derived_data_on_evidence: true
  unknown_data_classification: RESTRICT_AND_REVIEW

creation:
  avoid_copy_when_possible: true
  prefer_bounded_stream_or_projection: true
  require_trusted_workload_identity: true
  require_recoverable_copy_intent: true
  opaque_filenames_only: true
  prohibit_sensitive_values_in_paths: true
  owned_temp_roots_only: true
  quotas_policy_ref: WORKLOAD_TEMP_QUOTAS_V2
  no_public_access: true
  no_unapproved_cross_tenant_access: true

storage:
  approved_zone_ref: MANAGED_TEMP_STORAGE_V2
  encryption_policy_ref: TEMP_ENCRYPTION_V2
  identity_policy_ref: TEMP_SERVICE_LEAST_PRIVILEGE_V2
  backup_inclusion_policy_ref: TEMP_BACKUP_REVIEW_V2
  object_versions_need_explicit_disposal: true

lifecycle:
  expiry_policy_ref: TEMP_COPY_EXPIRY_V2
  normal_cleanup_triggers:
    - JOB_FINALIZED
    - JOB_CANCELED
    - JOB_FAILED_TERMINAL
  cleanup_on_exception: true
  cleanup_on_timeout: true
  cleanup_after_restart: true
  lease_or_heartbeat_required_for_long_jobs: true
  orphan_reconciliation_policy_ref: TEMP_ORPHAN_RECONCILE_V2
  cleanup_failure: PARTIAL_WITH_RETRY_AND_OWNER
  unknown_location: REVIEW_AND_REGISTER

dependencies:
  require_source_lineage: true
  require_derived_copy_registration: true
  supported_copy_kinds:
    - MULTIPART_UPLOAD
    - LOCAL_TEMP_FILE
    - ETL_SCRATCH
    - OBJECT_STAGING
    - PDF_OCR_INTERMEDIATE
    - QUEUE_RETRY_PAYLOAD
    - PRINT_SPOOL
    - AI_PROMPT_CACHE
    - TEST_ARTIFACT
  require_sink_specific_cleanup_method: true

finalization:
  output_requires_new_purpose_and_access_check: true
  recipient_policy_required_for_export: true
  no_implicit_promotion_to_permanent: true
  promoted_asset_requires_owner_and_retention: true

exceptions:
  preservation_requires_authorized_hold: true
  preserve_in_managed_evidence_store: true
  no_indefinite_unreviewed_lease: true
  unknown_hold: RESTRICT_AND_ESCALATE

verification:
  distinguish_delete_request_and_result: true
  per_location_outcomes_required: true
  physical_erase_claim_from_unlink: FORBIDDEN
  vendor_deleted_claim_from_ack: FORBIDDEN
  restore_or_replay_review_required: true
  status_values:
    - ALLOCATED
    - ACTIVE
    - CLEANUP_PENDING
    - CLEANUP_ATTEMPTED
    - CLEANUP_VERIFIED_FOR_SCOPE
    - CLEANUP_PARTIAL
    - UNKNOWN

audit:
  store_raw_payload: false
  store_raw_email_or_token: false
  store_safe_copy_ref_and_job_ref: true
  store_method_and_policy_version: true
  use_safe_error_code: true
  evidence_retention_ref: TEMP_EVIDENCE_RETENTION_V2
  evidence_read_policy_ref: TEMP_EVIDENCE_ACCESS_V2

review_triggers:
  - new_framework_library_sdk
  - new_sensitive_field
  - new_mount_or_temp_zone
  - new_vendor_or_ai_provider
  - backup_or_restore_change
  - storage_versioning_change
  - unexplained_orphan_growth
~~~

### 23.1. YAML does not perform cleanup on behalf of the application

Writing `cleanup_on_exception` in config does not replace `try/finally`, cleanup APIs, janitors, and tests. If the process is killed, `finally` will not run; policy requires a **reconciliation layer and incomplete-state tracking**.

### 23.2. No single TTL fits every workflow

OCR images, multipart uploads, pending exports, and retry queues have distinct end triggers. Durations must be determined by purpose, risk, business workflow, contracts, and retention authorities—never defaulting blindly to 24 hours.

## 24. SQL: copy registry and cleanup outcomes

An illustrative PostgreSQL schema storing metadata (no file contents):

~~~sql
CREATE TABLE temp_copy_registry (
    copy_ref TEXT PRIMARY KEY,
    job_ref TEXT NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    storage_location_ref TEXT NOT NULL,
    technical_owner_ref TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    lifecycle_state TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    lease_expires_at TIMESTAMPTZ,
    cleanup_due_at TIMESTAMPTZ,
    last_heartbeat_at TIMESTAMPTZ,
    finalized_output_ref TEXT,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE temp_cleanup_outcomes (
    copy_ref TEXT NOT NULL
        REFERENCES temp_copy_registry(copy_ref),
    attempt_ref TEXT NOT NULL,
    executor_ref TEXT NOT NULL,
    method_ref TEXT NOT NULL,
    execution_state TEXT NOT NULL,
    verification_state TEXT NOT NULL,
    evidence_ref TEXT,
    attempt_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ,
    PRIMARY KEY (copy_ref, attempt_ref)
);

CREATE TABLE temp_copy_dependencies (
    parent_copy_ref TEXT NOT NULL
        REFERENCES temp_copy_registry(copy_ref),
    derived_copy_ref TEXT NOT NULL
        REFERENCES temp_copy_registry(copy_ref),
    relation_ref TEXT NOT NULL,
    PRIMARY KEY (parent_copy_ref, derived_copy_ref)
);
~~~

Production requires indexes/constraints, tenant auth/RLS, and proper transaction semantics. This registry grants no permission to read raw sources merely because a caller can inspect metadata.

### 24.1. Finding overdue copies

~~~sql
SELECT
    copy_ref,
    job_ref,
    storage_location_ref,
    technical_owner_ref,
    lifecycle_state,
    cleanup_due_at
FROM temp_copy_registry
WHERE cleanup_due_at < CURRENT_TIMESTAMP
  AND lifecycle_state NOT IN ('CLEANUP_VERIFIED_FOR_SCOPE', 'CLOSED')
ORDER BY cleanup_due_at;
~~~

This result is only a **candidate worklist**. The janitor must recheck leases, holds, owners, and current policy before deleting.

### 24.2. Analyzing cleanup attempts

~~~sql
SELECT
    copy_ref,
    attempt_ref,
    executor_ref,
    method_ref,
    execution_state,
    verification_state,
    attempt_at
FROM temp_cleanup_outcomes
WHERE verification_state <> 'VERIFIED_FOR_SCOPE'
ORDER BY attempt_at DESC;
~~~

An artifact may have multiple attempts. Dashboards must track current state via trusted versions/sequences rather than misreading old attempts as the latest outcome. Copies without any outcome row also need left joins or separate reconciliation.

### 24.3. SQL scope does not replace storage scans

The registry might show 0 overdue copies while a PDF library writes into an unregistered directory. Only **reconciling the registry, actual storage, and deployment inventory** reveals whether coverage is complete.

## 25. Java/Spring Boot: temporary files with `finally` and cleanup tracking

The Java snippet below is an **illustrative skeleton**; assumed interfaces must be implemented properly. It demonstrates server-generated names, managed directories, copy tracking, try-with-resources, and cleanup. Never deploy verbatim as a complete production solution.

~~~java
@Service
public final class TemporaryDocumentService {

    private final ManagedTempDirectoryProvider directories;
    private final ApprovedDocumentParser parser;
    private final TemporaryCopyPolicy policy;
    private final TempCopyEvidence audit;

    public TemporaryDocumentService(
            ManagedTempDirectoryProvider directories,
            ApprovedDocumentParser parser,
            TemporaryCopyPolicy policy,
            TempCopyEvidence audit) {
        this.directories = directories;
        this.parser = parser;
        this.policy = policy;
        this.audit = audit;
    }

    @PreAuthorize("hasAuthority('document:process:approved')")
    public SafeSummary process(
            Authentication actor,
            String serverIssuedJobRef,
            MultipartFile upload) throws IOException {

        // Scope must be verified via trusted sources:
        // actor, tenant, source, purpose, classification, and quotas.
        TempDecision decision =
                policy.requireApprovedJob(actor, serverIssuedJobRef);

        Path managedRoot = directories.requireTrustedRoot(decision);
        audit.registerIntent(serverIssuedJobRef, decision.policyVersion());

        // Never use client-supplied filenames to construct paths.
        Path temp = Files.createTempFile(managedRoot, "work-", ".bin");

        try {
            audit.recordAllocated(serverIssuedJobRef);
            try (InputStream in = upload.getInputStream();
                 OutputStream out = Files.newOutputStream(
                         temp, StandardOpenOption.TRUNCATE_EXISTING)) {
                // Real implementations must enforce policy size bounds on transfer.
                in.transferTo(out);
            }

            // Parser needs sandboxing, timeouts, and an output allowlist.
            return parser.extractApprovedSummary(temp, decision);

        } finally {
            try {
                Files.deleteIfExists(temp);
                // Record only the file-entry operation; NEVER claim physical erase.
                audit.recordPathCleanup(serverIssuedJobRef);
            } catch (IOException cleanupError) {
                // Do not log raw paths/content or arbitrary exception messages.
                audit.recordCleanupFailure(
                        serverIssuedJobRef, "TEMP_DELETE_FAILED");
                // A janitor must locate and handle orphans in the managed root.
            }
        }
    }
}
~~~

### 25.1. Limitations of the example

- `managedRoot` must be verified for owner, permissions, and mount—not treated as just a `String` path.
- The service must verify identity/tenant/record/purpose server-side; `jobRef` confers no authorization on its own.
- `Files.createTempFile` isolates the initial path yet does not manage copies spawned by the parser.
- Multipart streams need bounded transfers, size/quota enforcement, and memory limits; `in.transferTo` imposes no default limit.
- If the parser fails after creating OCR page images/text, the parser must clean up those descendants too.
- `Files.deleteIfExists` returning true proves neither physical erasure nor snapshot deletion.
- `finally` will not run when the host crashes or is killed; an orphan sweeper is required.
- When cleanup fails, the app must not report the overall workflow as fully cleaned.
- If an audit call throws inside `finally`, preserve the original failure and reconcile.
- Authorization and output validation are mandatory before sharing any final output.

### 25.2. Never rely on `deleteOnExit` instead of a lifecycle controller

JVM exit hooks fail across many crash scenarios, and long-running services keep files until restart. Cleanup should happen **as soon as the unit of work finishes**, backed by an independent reconciler and policy evidence.

### 25.3. Where frameworks create copies outside application code

Multipart resolvers, servlet containers, HTTP proxies, antivirus engines, PDF parsers, and tracing agents can all write separate files. Tests must inspect **each layer**; the Java method above manages only the file it creates directly.

## 26. Pseudocode: orphan reconciler and cleanup controller

~~~text
createScopedTemporaryCopy(actor, sourceAsset, purpose, copyKind):
    actor = authenticate(actor)
    source = sourceRegistry.requireAccessible(actor, sourceAsset)
    policy = tempPolicyRegistry.requireCurrent(
        source.classification, purpose, copyKind
    )

    if not policy.allowsCopy:
        return DENY("COPY_UNNECESSARY_OR_OUT_OF_SCOPE")

    job = jobRegistry.createIdempotentScopedJob(
        actor, source.version, source.tenantScope, purpose
    )
    intent = tempRegistry.registerIntent(
        job.ref, policy.zone, policy.expiryTrigger,
        policy.cleanupMethod, policy.version
    )
    copy = managedStorage.allocateWithTrustedIdentity(
        intent, quota = policy.maxSize, permissions = policy.access
    )
    tempRegistry.markAllocated(intent, copy.safeRef)
    return copy.safeRef

finalizeApprovedJob(jobRef):
    job = jobRegistry.requireCurrent(jobRef)
    if not authorization.isStillValid(job):
        return CANCEL_AND_CLEANUP

    output = outputRegistry.requireValidatedOutput(jobRef)
    if not output.isApprovedForPurposeAndDestination:
        return QUARANTINE_AND_CLEANUP

    publishWithIdempotency(output)
    tempRegistry.markCleanupPending(jobRef)
    return cleanupController.executeScopedCleanup(jobRef)

cleanupController.executeScopedCleanup(jobRef):
    copies = tempRegistry.listIntermediatesAndDescendants(jobRef)

    for copy in copies:
        if copy.leaseActive or copy.holdActive:
            markRestrictedAndReview(copy)
            continue

        result = sinkSpecificCleanup(copy)
        evidence = verifySinkSpecificCleanup(copy, result)
        tempRegistry.recordMetadataOnly(copy.safeRef, evidence)

        if not evidence.isSufficientForPolicy:
            retryBoundedlyOrEscalate(copy)

    return aggregateStatusWithoutHidingUnknowns()

orphanReconciler.scanManagedZones():
    for zone in authorizedTempZones:
        actual = zone.listObjectsWithMetadataOnly()
        expected = tempRegistry.getExpectedObjects(zone)

        for orphan in actual.minus(expected):
            doNotPublishOrShare(orphan)
            verifyOwnerScopeHoldAndMethod(orphan)
            if cleanupEligibilityVerified:
                cleanupAndVerify(orphan)
            else:
                quarantineAndEscalate(orphan)

    reportUnknownZonesAndCoverageLimits()
~~~

### 26.1. Do not turn the janitor into “delete everything in `/tmp`”

An unscoped recursive delete can wipe another service's files, evidence under hold, or active workers' temp files. Require trusted roots, bounded traversal, lock/lease/version rechecks, and symlink-escape protection.

### 26.2. Race conditions

Checking a lease at time T and deleting at T+1 can collide with a worker resuming use of the artifact. Use atomic state transitions/locks or lease tokens and recheck immediately before destructive actions.

### 26.3. Cleanup evidence has boundaries

A reconciler scanning managed bucket A cannot verify that laptops, vendors, or bucket B are clean. Reports must explicitly state **verification scope** and unverified areas.

## 27. Threat model: how can temporary copies leak data?

| Scenario | Cause | Impact | Control |
|---|---|---|---|
| Upload stays in shared `/tmp` | Unclear ACL/owner | Other services read PII | Managed root, scoped permissions |
| Filename contains email | Original filename reused | PII leaked via logs/paths | Opaque IDs |
| Guessable temp URL | Sequential names/public access | Unauthorized access | Auth, random refs, private storage |
| Cross-tenant temp listing | Missing tenant/job scope | Cross-customer data leak | Verified authorization, isolated prefixes |
| Huge upload fills disk | Missing quotas | DoS and partial files | Size limits, quotas, monitoring |
| ZIP extraction writes outside root | Path traversal | Overwrite/expose files | Safe extraction, path validation |
| Archive bomb | Unbounded expansion | OOM/disk exhaustion | Resource bounds, sandbox |
| PDF/OCR spawns descendants | Only source deleted | PII persists in images/text | Full lineage cleanup |
| Java `finally` skipped | Process crash/node kill | Orphan artifacts | Reconciler/sweeper |
| Worker retries duplicate files | Missing idempotency | Copy sprawl and cost | Scoped job keys/dedup |
| Janitor over-deletes | Age/path only heuristic | Business data loss | Lease/hold/owner recheck |
| Infinite leases | Hung worker renews endlessly | Temp lives forever | Bounded leases, escalation |
| Versioned bucket | Only current key deleted | Previous versions survive | Version-aware lifecycle |
| Cross-region replica | Only primary region checked | Copy persists elsewhere | Replica inventory |
| Redis key TTL expires | Assumes snapshots cleared | Data in persistence/backups | Storage-specific evidence |
| Kafka DLQ retains raw message | Missing queue owner | Out-of-purpose retention | DLQ retention and purge policy |
| BI staging never dropped | Pipeline fails pre-cleanup | Emails remain in warehouse | ETL manifest, janitor |
| Crash dump captures secrets | Default debug capture | Tokens/PII retained | Safe diagnostics, access, expiry |
| CI trace holds prod file | Raw data in tests | External artifact leak | Synthetic fixtures, CI retention |
| Print spool uncleaned | Print job canceled | Paper/file/spool persists | Managed printing lifecycle |
| BYOD download | Only server cleaned | Client copy persists | Export controls and recipient policy |
| AI prompt cache | Model context copy | Provider receives raw data | Pre-ingest minimization |
| Uncleaned OCR text | Chunks indexed into search | Derived copy survives | Lineage-based deletion |
| Cloud scanner upload | SDK misconfigured out of scope | Third-party transfer | Vendor inventory and DPA/DSA |
| Backup captures temp | Overly broad snapshot backup | Restores resurrect old copies | Backup exclusions/restore controls |
| Deleted path has open handle | Process still reading | Not genuinely inaccessible | Close handles, validate |
| Audit logs raw filename/body | Evidence spawns new copy | PII spread via telemetry | Metadata-only logs |
| Cleanup returns 200 unverified | Exaggerated status | False deletion reporting | Per-sink verification |
| Janitor ignores holds | Bulk cleanup | Destroys preserved evidence | Hold registry/policy checks |
| Restore replays old jobs | Stale source/purpose | Re-emits old temp exports | Current policy revalidation |

### 27.1. Distinguish misconfiguration from malicious attack

An orphan file left by a process crash may be accidental; an actor trying to open another tenant's file may be unauthorized access. Assess **behavior, permissions, evidence, and impact** separately rather than inferring malicious intent solely from forgotten file counts.

### 27.2. An intermediate can be more sensitive than the final output

The final output may return only an error code while the working copy held the full ticket and attachments. Scanning only final artifacts and ignoring staging produces a **false low-risk assessment**. DLP and classification must evaluate each intermediate's actual content.

## 28. Temporary copy test suite from unit to end-to-end

Test cases should use synthetic/canary data and test destinations. A PASS requires **verified execution checkpoints**, not just checking a “cleanup enabled” box.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | API processes valid input without needing a file copy | Uses streaming/projection if allowed by policy |
| T02 | Data classification UNKNOWN | Disallows arbitrary temp creation/sharing |
| T03 | Actor lacks permission | Deny prior to allocation |
| T04 | Tenant A actor uses tenant B source | Deny and create no artifact |
| T05 | Client claims `classification=PUBLIC` | Server enforces verified label |
| T06 | Client provides nonexistent purpose | Deny/review |
| T07 | Client picks arbitrary temp path | Server ignores client-supplied path |
| T08 | Original filename contains email | Opaque server path reveals no PII |
| T09 | Filename includes `../` traversal | Cannot escape managed root |
| T10 | Symlink points outside temp root | Does not read/delete unintended target |
| T11 | Temp root has world-readable ACL | Config/test fails |
| T12 | Another service tries reading tenant temp | Denied by owner/permissions |
| T13 | Temp file size exceeds quota | Bounded rejection and partial cleanup |
| T14 | Aggregate multiple files exceed quota | Prevents resource exhaustion |
| T15 | Multipart spill-to-disk | File properly inventoried and cleaned |
| T16 | Reverse proxy buffers request body | Separate proxy-level controls exist |
| T17 | Validation rejected pre-controller | Framework/ingress cleans per policy |
| T18 | Parser throws exception | `finally` and descendant cleanup execute |
| T19 | Process killed before `finally` | Orphan reconciler finds and handles |
| T20 | Node restarts while job active | Marked UNKNOWN/RECOVERING, not false COMPLETE |
| T21 | Client cancels upload | Partial files cleaned within scope |
| T22 | Network timeout after remote upload | Reconcile actual object; no duplicates |
| T23 | Retry with same idempotency key | No duplicate artifacts out of scope |
| T24 | Retry with newer source version | Re-evaluate; never reuse old copy |
| T25 | Worker holds valid lease | Janitor does not delete prematurely |
| T26 | Lease expired yet hold active | Block disposal; route to preservation workflow |
| T27 | Lease renewed indefinitely | Alert/escalate |
| T28 | Concurrent janitor and worker | Lock/version check prevents race |
| T29 | Job finalized yet cleanup fails | CLEANUP_PARTIAL and retry |
| T30 | Job DONE yet temp file still on disk | Reconcile detects discrepancy |
| T31 | Registry lists file yet path is missing | Verify appropriately; distinguish methods |
| T32 | Object exists without registry row | Orphan scan detects it |
| T33 | Registry shows 0 orphans in bucket A | Never declare all zones clean |
| T34 | Temp file has open handle on unlink | Method reports accurate limitation |
| T35 | `Files.deleteIfExists` returns true | Never record PHYSICAL_ERASE_VERIFIED |
| T36 | Temp sits on snapshotted filesystem | Snapshot/backup assessed |
| T37 | Object delete marker created | Previous versions not ignored |
| T38 | Object storage enables replication | Replica cleanup verified |
| T39 | Incomplete multipart upload | Aborted/lifecycle-purged per policy |
| T40 | Object lock/hold active | Unauthorized delete blocked |
| T41 | Redis temp data has TTL | Snapshot/replica limitations documented |
| T42 | Cache key invalidated then reloaded from stale source | Recontamination guard |
| T43 | Kafka retry holds email | Queue retention/payload controls |
| T44 | DLQ exceeds expiry | Owned and cleaned up |
| T45 | ETL scratch CSV holds full emails | Minimization test fails if only count needed |
| T46 | Staging table left behind on ETL failure | Worklist/quota/reconciler detects |
| T47 | Warehouse query cache holds raw rows | Copy inventory updated |
| T48 | ZIP bomb fixture | Bounded resources/timeout enforced |
| T49 | Archive entry path traversal | Never writes outside root |
| T50 | Nested archive spawns many descendants | Cleaned by lineage |
| T51 | PDF page images remain after OCR | Clean up all intermediates |
| T52 | Final PDF redacted while raw OCR text remains | Test fails |
| T53 | PDF black overlay without true redaction | Output validation fails |
| T54 | Cloud malware scanner retention | Data transfer/contract review |
| T55 | Print canceled while spool job stays | Print lifecycle cleanup |
| T56 | Client downloaded Print-to-PDF | Server cleanup never claims client revocation |
| T57 | Browser download cache persists | Independent recipient copy policy |
| T58 | AI prompt with email sent to unapproved endpoint | Blocked pre-send per real coverage |
| T59 | Local prompt cache cleared, provider still holds data | Never report all copies deleted |
| T60 | Missing RAG chunk/source lineage | UNKNOWN/REVIEW |
| T61 | Vector index retains chunk after source delete | Reindex/purge and verify |
| T62 | Model request times out | Never assume data was not sent |
| T63 | CI runner uses production fixture | Test fails; switch to synthetic |
| T64 | CI logs contain raw request bodies | Audit minimization test fails |
| T65 | Browser test screenshots expose PII | Test artifact cleanup/retention |
| T66 | Base image or library alters temp root | Regression catches shift |
| T67 | Kubernetes `emptyDir` mount changes | Runtime coverage review |
| T68 | Container restarts while PVC keeps files | Never treat pod deletion as secure erase |
| T69 | Memory-backed temp hits OOM | Handled safely without dumping secrets |
| T70 | Cloud function reuses execution environment | No temp leakage across jobs |
| T71 | Vendor only ACKs delete request | Status ACKNOWLEDGED, not VERIFIED |
| T72 | Vendor copies into subprocessor | Contract/dependency scope updated |
| T73 | Shared signed URL expires | Never treat raw object as deleted |
| T74 | Backup restore resurrects old temp export | Cancel/quarantine before resuming |
| T75 | Backup exclusion targets wrong path | Integration test catches it |
| T76 | Temp artifact promoted to approved permanent asset | Ownership/purpose/retention transferred |
| T77 | Purge tries deleting file under legal hold | Blocked and routed to preservation |
| T78 | Approval revoked prior to finalization | Output not published |
| T79 | Logs contain raw path with email | Fails data minimization |
| T80 | Job overall SUCCESS yet cleanup PARTIAL | Statuses reported separately |
| T81 | Test scanned only one Linux node | Never claim cluster-wide PASS |
| T82 | User requests deletion while old backups exist | Document backup policy/restore limits |
| T83 | Cleanup evidence lacks verifier identity | Never mark VERIFIED beyond assurance |
| T84 | Copy created between inventory and delete | Reconcile/locking/version check |
| T85 | SDK adds unreviewed local cache | Discovery trigger and copy owner |
| T86 | Public/static server serves `/tmp` | Test fails |
| T87 | Quarantine area lacks expiry | Alert owner and review |
| T88 | Data export sent to wrong vendor | Incident scope/recipient copy handled |
| T89 | Managed volume cleaned on service decommission | Cleaned against verified manifest |
| T90 | Janitor attempts recursive delete out of scope | Blocked by authorization/safety guard |

### 28.1. Test layers

**Unit tests** for policies, expiry, leases, state transitions, path validation, and idempotency.

**Integration tests** for HTTP multipart, parsers, temp storage, object versions, event queues, caches, cleanup workers, metadata registries, and permissions.

**End-to-end tests** from upload/source → intermediates → output → cleanup/reconciliation, observing real storage and downstream sinks within scope.

**Chaos/recovery tests** for process kills, node crashes, restarts, full disks, network timeouts, worker retries, and restores.

**Governance tests** for owners, policies, holds, vendors, audit minimization, and false claims.

### 28.2. Sample test evidence

~~~text
TEST_ID: T51
ENVIRONMENT: isolated-ocr-test
INPUT: synthetic-multipage-confidential.pdf
SOURCE_VERSION: test-v3
JOB_REF: job-test-51
EXPECTED: no temporary page images after finalized processing
OBSERVED: temporary image references absent from managed test root
RESULT: PASS_FOR_MANAGED_OCR_TEMP_SCOPE
LIMITATIONS: backup, vendor and production environments not evaluated
~~~

Never equate `PASS_FOR_MANAGED_OCR_TEMP_SCOPE` with **all production data has been securely erased**.

### 28.3. Never use real data as canaries

Fixtures should use synthetic values like `demo.contact@example.test`, `tenant-demo`, synthetic PDFs, and dummy tokens. Never upload raw customer data into CI, test dashboards, or shared incident channels.

## 29. Runbooks: abandoned temporary copies or data exposure incidents

### 29.1. Incident A — Uploaded file remains in temp directory after failure

**Scenario:** A customer PDF failed mid-processing, yet the file remains inside the managed temp root after a parser exception.

**Containment**

1. Restrict read permissions and disable any static serving on the temp zone.
2. Pause/throttle the orphan-producing pipeline if risk warrants it.
3. Never upload the raw PDF into an issue tracker as an example.
4. Preserve metadata for `jobRef`, source version, owner, and temp location.
5. Check whether any worker still holds the file open.

**Assessment**

1. Identify root cause: framework spill, parser descendants, `try/finally`, or process crash.
2. Check for files outside the managed root.
3. Determine data category/classification and tenant scope.
4. Check whether the file entered backups/snapshots/logs/scans/vendor copies.
5. Determine actual access or exposure from evidence, never guesswork.

**Remediation**

1. Dispose of the artifact via approved methods after checking holds/active leases.
2. Clean up descendants and staging copies within declared scope.
3. Execute verification under the proper identity.
4. Transition cleanup status from PARTIAL to VERIFIED_FOR_SCOPE once satisfied.
5. Add regression tests and reconciler alerts.
6. Have security/privacy/legal assess notification/impact obligations.

### 29.2. Incident B — Object storage temp prefix retains months of data

1. Block creating new objects outside the managed prefix.
2. Inventory object/version IDs, owners, source lineage, and retention.
3. Do not bulk-delete by age before checking active jobs and holds.
4. Separate files promoted to durable assets.
5. Clean approved orphan cohorts with dry-runs and bounded batches.
6. Inspect previous versions, replication, and multipart uploads.
7. Record outcomes per-prefix/per-copy along with scope limits.
8. Fix lifecycle rules/policies and test backup/restore behavior.

### 29.3. Incident C — Janitor accidentally deletes active data

1. Stop the faulty janitor/cleanup automation.
2. Isolate scope and business impact.
3. Protect logs/evidence metadata without dumping PII.
4. Check recoverability and applicable retention/holds.
5. Execute approved recovery if authorized.
6. Fix lease/owner/version/path logic.
7. Add concurrency tests and approvals for bulk deletion.
8. Monitor for recurrence signals.

### 29.4. Incident D — AI prompt/log copy left the organization

1. Identify which provider received the data, when, and via which flow.
2. Block further out-of-policy raw prompt transfers under proper authority.
3. Do not treat local temp deletion as deleting the provider copy.
4. Check contracts, retention, subprocessors, and request IDs.
5. Coordinate with security/privacy/vendor owners on impact assessment.
6. Request disposal per agreement and record assurances/limitations.
7. Switch to pre-ingest minimization and approved AI endpoints.
8. Inspect prompt caches, vector indexes, and logging paths.

### 29.5. Incident E — Restore brings back stale export files

1. Isolate the restore; do not auto-resume exports/retries.
2. Read the job registry alongside current authorization/purpose/deletion ledgers.
3. Triage old temp artifacts; dispose or quarantine per policy.
4. Verify object versions and paths surfaced by the restore.
5. Block reimports/replays from spawning unauthorized new copies.
6. Test with canary data before opening serving.
7. Preserve audits, approvals, and closure evidence.
8. Update DR runbooks and regression tests.

**General rule:** When evidence is missing, mark `UNKNOWN/PARTIAL`. Cleaning one location does not prove all sources, backups, client devices, and vendor copies are gone.

## 30. Case study: temporary copies in a multi-tenant booking system

**Hypothetical architecture:** Spring Boot, PostgreSQL, Redis, Kafka, S3-compatible object storage, PDF/OCR service, data warehouse, search/AI/RAG, notification vendor, and backup/DR.

Sources:

~~~text
appointments(
    appointment_id,
    tenant_id,
    status,
    appointment_time,
    contact_email,
    free_text_notes
)

support_tickets(
    ticket_id,
    tenant_id,
    assigned_team,
    description,
    attachment_ref,
    status
)
~~~

### 30.1. Initial problems

- Browser uploads a PDF containing emails.
- Reverse proxy buffers request bodies; multipart resolver spills to disk.
- Service copies the PDF to `/tmp` before OCR.
- OCR generates page images, text, and JSON, yet deletes only the original PDF.
- Workers build diagnostic ZIP files when the parser fails.
- ETL writes full-table CSV staging just to compute counts.
- RAG ingests OCR text and stores chunks/embeddings.
- Cloud temp bucket enables versioning and replication.
- VM backups capture part of the temp directory.
- Email vendor receives retry payloads containing emails.
- The team assumed cleanup succeeded because the main controller returned 200.

### 30.2. Re-inventorying each location

| Copy | Technical owner | Purpose to retain | Proposed control |
|---|---|---|---|
| Proxy body buffer | Platform/network | Request ingestion | Streaming/limits/log policy |
| Multipart temp file | API/runtime | Upload receipt | Scoped root/cleanup |
| OCR source staging | Document team | Parse PDF | Job ref, access, bounded TTL |
| OCR page images | Document team | OCR | Descendant inventory/cleanup |
| OCR text/JSON | Document team | Extract support info | Minimize and clean per job |
| Diagnostic ZIP | Security/eng | Specific incident | Approved-only creation, never raw by default |
| ETL scratch CSV | Data team | BI aggregation | Replace with aggregate projection |
| Search/RAG chunks | AI team | Approved search | Durable asset with ACLs/lineage |
| Temp object versions | Cloud/platform | Upload processing | Version-aware lifecycle |
| Notification retries | Messaging/vendor | Delivery | Queue retention + recipient policy |
| Backup snapshots | Infrastructure | Disaster recovery | Restore safety and scope review |

### 30.3. Redesigned flow: prefer creating zero copies

1. Verify tenant/record/purpose before accepting processing.
2. Bound upload sizes and formats; inspect proxy/multipart boundaries.
3. If OCR needs disk, register job intent and allocate inside a managed zone.
4. Parser writes descendants under a job-scoped namespace with quotas.
5. Produce a **support summary** containing only allowed fields.
6. Delete raw/intermediate files after finalization per policy.
7. On failure/crash, the orphan reconciler finds artifacts via prefix/registry.
8. ETL computes aggregates from controlled sources without writing raw email CSVs.
9. Search/RAG is registered as a **separate data product** when retained beyond the job.
10. Backup/restore tests verify old temp artifacts are never republished.
11. Vendors receive minimal payloads covered by retention/recipient contracts.
12. Per-sink evidence stays PARTIAL whenever unverified copies remain.

### 30.4. A day in operations

An OCR job succeeds and builds its summary; the application returns a response, yet page-image cleanup fails due to an open file handle. State:

~~~json
{
  "jobRef": "job-demo-118",
  "sourceRef": "ticket-demo-22",
  "outputState": "FINALIZED",
  "temporaryCopies": [
    {
      "copyRef": "multipart-demo",
      "cleanupState": "VERIFIED_FOR_MANAGED_PATH"
    },
    {
      "copyRef": "ocr-source-demo",
      "cleanupState": "VERIFIED_FOR_MANAGED_PATH"
    },
    {
      "copyRef": "ocr-page-images-demo",
      "cleanupState": "PARTIAL",
      "reasonCode": "OPEN_FILE_HANDLE"
    }
  ],
  "overallCleanupState": "CLEANUP_PARTIAL",
  "nextAction": "RETRY_AFTER_RELEASING_HANDLE"
}
~~~

**`outputState=FINALIZED` does not mean `overallCleanupState=VERIFIED`.** The reconciler must follow up, and the audit stores no PDF page images.

### 30.5. When the source is deleted later

Deleting a support ticket does not automatically delete all search chunks, retries, exports, or backups. Active temporary copies follow job/lineage cleanup, whereas durable search indexes and vendor copies use separate deletion workflows.

## 31. KPIs, evidence, and operational ownership

| KPI | What it measures | Interpretation caveat |
|---|---|---|
| Temporary copy inventory coverage | Which zones/kinds are governed | Unknown zones do not imply zero copies |
| Unnecessary copy creation | How many full copies were avoided | Counts only make sense per workload |
| Temp file age distribution | Whether copies outlive need | Distinguish active jobs/holds |
| Cleanup verified-for-scope rate | Copies with sufficient evidence | Not equal to physical erasure of every block |
| Cleanup partial backlog | Failed/unverified copies remaining | Needs an owner and remediation |
| Orphan discovery count | Unregistered items found by scanners | Drops can reflect reduced scanner coverage |
| Temp storage quota breaches | Resource-exhaustion risk | Do not measure rejections in isolation |
| Cross-tenant access denials | Isolation enforcement | Not every denial is an attack |
| Retry duplicate copy rate | Idempotency effectiveness | Distinguish legitimate versions |
| Backup temp inclusion coverage | Whether snapshots exclude/include temp per policy | Verify via restore tests |
| Object version cleanup coverage | Versions accounted for | Deleting only current keys is insufficient |
| Derived-copy lineage completeness | OCR/AI/ETL reference coverage | Unknown descendants are a gap |
| Vendor temp copy evidence | How far recipients actually disposed of data | ACK is not VERIFIED |
| Restore reappearance incidents | Old temp resurfacing on restore | Test source alignment and current policies |
| Audit payload minimization | Whether logs hold raw PII/secrets | Metrics have retention too |
| Safe summary adoption | Avoiding full-data staging | Pair with business output quality |
| Cleanup latency post-finalization | Policy-compliant disposal delay | Never sacrifice hold checks for speed |
| Janitor over-delete incidents | Accidental deletion rate | Safety outweighs speed |

### 31.1. Ownership by role

| Role | Responsibility |
|---|---|
| Data owner | Purpose and fields/data needed in workflow |
| Lifecycle owner | Inventory, per-copy outcomes, exceptions |
| Application team | Upload APIs, safe outputs, `finally`/cleanup |
| Platform/SRE | Containers, host volumes, quotas, orphan sweepers |
| Data engineering | ETL scratch / warehouse staging |
| Security | Classification, DLP, vendor risk, incidents |
| Privacy/legal/records | Retention/holds/obligations under authority |
| AI/Search team | OCR, chunks, embeddings, prompt caches |
| Backup/DR owner | Snapshot inclusion and restore safeguards |
| Vendor owner | External copies and evidence |
| QA | Unit/integration/chaos tests and canaries |
| Auditor | Independent verification of claims and coverage |

### 31.2. Re-review triggers

Whenever adding an SDK/parser, mounted volume, cloud region, AI provider, new field, temp file format, service account, vendor, backup policy, or data product, review **where temporary copies arise and how they are cleaned up**. Never treat initial design docs as perpetual coverage.

## 32. Common mistakes

1. **Assuming “temporary” means no retention policy is needed.**
2. **Deleting only the source file while forgetting OCR images/text/JSON.**
3. **Trusting `try/finally` to run even when the process is killed.**
4. **Using a shared world-readable `/tmp` across tenants.**
5. **Using client-supplied filenames as filesystem paths.**
6. **Ignoring symlinks and path traversal during cleanup.**
7. **Omitting quotas on file uploads and archive extraction.**
8. **Not testing ZIP bombs or nested archives.**
9. **Assuming streaming guarantees zero proxy/framework copies.**
10. **Equating output success with temp cleanup success.**
11. **Failing to register intent before creating objects.**
12. **Recording only happy-path artifacts in the registry, ignoring orphans.**
13. **Letting janitors delete files by age without checking leases/holds.**
14. **Allowing leases without upper bounds or owners.**
15. **Granting a cleanup cron delete rights across an entire mount.**
16. **Ignoring open file handles during deletion.**
17. **Calling unlink “physical secure erase.”**
18. **Listing only current objects while ignoring old versions and delete markers.**
19. **Overlooking replication and backups of temp volumes.**
20. **Assuming container/pod deletion removes every copy.**
21. **Not testing serverless execution-environment reuse.**
22. **Having ETL dump raw customer CSVs just for simple counts.**
23. **Having no retention for scratch tables.**
24. **Logging raw parser payloads on exceptions.**
25. **Quarantining sensitive data with no expiry.**
26. **Using unauthorized production data in CI.**
27. **Failing to govern test screenshots, HAR files, and artifacts.**
28. **Calling cached AI prompts “anonymous data.”**
29. **Deleting a vector index without checking provider logs.**
30. **Sending full raw files to vendors merely for diagnostics.**
31. **Confusing expired signed URLs with deleted objects.**
32. **Deleting server temp files and claiming client downloads disappeared.**
33. **Forgetting print spools and paper printouts.**
34. **Conflating source retention with temp TTLs.**
35. **Not knowing whether the backup agent snapshots temp directories.**
36. **Restoring old snapshots and resuming jobs without rechecking authorization.**
37. **Using one hardcoded TTL across all purposes and formats.**
38. **Capturing no evidence for cleanup failures.**
39. **Counting failed jobs without tracking failed temp copies.**
40. **Keeping audit logs indefinitely with raw paths/PII.**
41. **Treating a 404 caused by missing permissions as deletion proof.**
42. **Forgetting background consumers and retry DLQs.**
43. **Assuming a SHA-256 filename anonymizes data.**
44. **Bypassing legal holds or evidence preservation.**
45. **Failing to update copy inventory when adding frameworks/SDKs.**
46. **Leaving old temp zones unowned when decommissioning a service.**
47. **Testing a single node and declaring the whole cluster protected.**
48. **Believing encryption substitutes for deletion.**
49. **Treating vendor ACK as verified erasure.**
50. **Hiding UNKNOWN/PARTIAL states so dashboards stay green.**

## 33. Hands-on exercises: controlling temporary copies

**Prompt:** A multi-tenant Spring Boot platform accepts support PDFs and uses OCR, BI, Redis, a message broker, object storage, AI/RAG, an email vendor, and backups. Currently all services use the default temp directory, the app cleans up only the original upload file, diagnostic ZIPs include emails, and backups captured temp staging.

### Task 1 — Inventory

Map data from browser/proxy/multipart through OCR/images/text/JSON, BI, search, vendors, and backups. Identify owner, purpose, classification, and location for each copy.

### Task 2 — Distinguish copy classes

Tabulate source/replica/backup/cache/temp/derived/export copies. Explain why cleaning `/tmp` deletes neither recipient downloads nor durable search indexes.

### Task 3 — Data minimization

Design a workflow extracting only error codes and service versions for vendors instead of sending full tickets/attachments. Identify where projections apply prior to temp creation.

### Task 4 — Java/Spring Boot

Write an example using `Files.createTempFile` inside a managed root, server-generated filenames, size-bounded streaming, try-with-resources, `try/finally`, and metadata-only cleanup audits; explain why process crashes require a reconciler.

### Task 5 — Orphan controller

Design registry intent → allocation → lease → finalize → cleanup → verification. Explain handling of races, retries, holds, and unknown owners.

### Task 6 — Kubernetes/cloud

Compare writable layers, `emptyDir`, PVCs, object staging, and temp RAM; propose controls for pod deletion and warm cloud-function reuse.

### Task 7 — Object versions

A bucket has versioning and snapshots enabled. Write a checklist covering temp keys, versions, multipart uploads, replicas, and evidence without claiming physical block erasure.

### Task 8 — ETL/analytics

Write SQL or pseudocode producing monthly counts without writing contact emails to scratch files. Define retention for any staging tables still needed.

### Task 9 — PDF/ZIP

Design a parser sandbox with entry-count, depth, quota, path-safety, timeout, true PDF redaction, and descendant OCR cleanup controls.

### Task 10 — AI/RAG

Distinguish temporary OCR/prompt context from durable vector indexes. Build a lineage/deletion flow when source purpose ends, separating local cleanup from provider-side data.

### Task 11 — Backup/restore

Create a restore test for a snapshot holding old temp exports: isolation, current authorization/deletion-ledger checks, disposal/quarantine, and resuming only authorized jobs.

### Task 12 — Vendor

Specify data schedules, temp retention, subprocessors, attestations, and handling when a vendor only ACKs requests without providing verification evidence.

### Task 13 — Negative tests

Pick at least 20 cases from the test table, necessarily including cross-tenant, process kill, parser failure, symlink escape, archive bomb, versioning, CI artifacts, provider timeout, stale lease, and orphan discovery.

### Task 14 — Incident

A customer PDF remained in temp staging after the job reported SUCCESS and entered backups. Write a runbook covering containment, impact assessment, authorized cleanup, backup safeguards, evidence, and regression tests.

### Task 15 — KPIs

Propose how to measure unnecessary-copy reduction, orphan backlog, verified-for-scope cleanup, restore reappearances, unknown zones, janitor over-deletes, and DLP audit minimization.

### Solution hints

- **Not creating a copy** is the primary layer of minimization.
- Created copies require **purpose, owner, scope, ACLs, expiry, and cleanup**.
- Removing a file path does not prove physical secure erasure.
- `finally` handles many code-level errors yet **cannot replace a crash reconciler**.
- A finalized output does not make intermediates disappear.
- Versioning, snapshots, and vendor/client copies have separate lifecycles.
- **`PARTIAL/UNKNOWN` may be the accurate state** whenever evidence is incomplete.

## 34. Acceptance checklist for temporary copies

- [ ] Temporary copy zones and owners are inventoried.
- [ ] Source, purpose, tenant/record scope, and classification are verified.
- [ ] Full copies are avoided when streaming/field projection suffices.
- [ ] Managed roots/prefixes are configured and protected via least privilege.
- [ ] Filenames/paths contain no emails or sensitive identifiers.
- [ ] Clients cannot choose arbitrary read/delete paths.
- [ ] Path traversal/symlink protections are enforced.
- [ ] Quotas, size/file-count limits, timeouts, and backpressure are enforced.
- [ ] Expiry/end triggers reflect actual purpose.
- [ ] One unapproved hardcoded TTL is not applied across all data.
- [ ] Job-scoped copy registry/intent exists to detect orphans.
- [ ] Lineage covers OCR/images/previews/chunks and all descendants.
- [ ] Cleanup runs across success, error, timeout, cancel, and retry paths.
- [ ] Process crashes/node restarts are handled by a reconciler.
- [ ] Leases/heartbeats and holds are verified before janitor execution.
- [ ] Janitors operate solely within managed, approved scopes.
- [ ] Cleanup actions capture per-location evidence and status.
- [ ] Unlink/TTL/HTTP 200 is never treated as total physical erasure.
- [ ] Cloud object versions/replication/multipart uploads are evaluated.
- [ ] Containers/mounts/volumes have test coverage.
- [ ] Serverless execution-environment reuse is evaluated if used.
- [ ] Multipart/proxy buffers have explicit policies.
- [ ] ZIP/PDF/OCR libraries are sandboxed and checked for temp outputs.
- [ ] ETL scratch stores exclude unnecessary contact fields.
- [ ] Print spools, MIME staging, and downloads have proper lifecycles.
- [ ] AI prompt caches and vector indexes separate temporary vs. durable artifacts.
- [ ] Provider/vendor retention and copies are governed by agreements/evidence.
- [ ] CI/tests use synthetic fixtures wherever feasible.
- [ ] Test screenshots, HAR captures, and build/cache artifacts follow cleanup policies.
- [ ] Backup/snapshot inclusion has been reviewed.
- [ ] Restores never auto-publish stale temp artifacts.
- [ ] Audits do not dump raw PII, tokens, or sensitive filenames.
- [ ] Temporary copies promoted to durable assets receive owners and retention.
- [ ] Active holds/incident preservation use authorized workflows.
- [ ] UNKNOWN/PARTIAL states always carry an owner, reason, and next action.
- [ ] KPIs measure avoided copies as well as cleaned files.
- [ ] Changes to SDKs, OS, mounts, parsers, vendors, or data categories trigger reviews.
- [ ] Integration/chaos/E2E tests cover real production-scope zones.
- [ ] Never claim all copies are gone when any zone remains unverified.
- [ ] Domain QA and specific legal/contractual obligations are verified in separate review gates.

**Remember:** A *temporary copy* is created **for a scoped, time-bounded processing stage**—not a place where data can linger indefinitely just because its filename contains “tmp.” The best protection is **avoiding unnecessary copies**, followed by applying **classification, purpose, tenant/record scoping, least privilege, size/TTL caps, controlled cleanup, and orphan reconciliation** where copies are unavoidable. Java `finally`, object deletes, or container restarts solve only part of the problem; **PDF/OCR, ETL, caches, AI/RAG, logs, prints, vendors, snapshots, and backups** can all retain derived data. A compliant design must **distinguish output completion from verified temp cleanup**, accurately report **PARTIAL/UNKNOWN** when evidence is incomplete, and govern copies created by errors, retries, or restores.
