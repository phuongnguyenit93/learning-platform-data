# File upload requirement

## 1. Why does upload need a dedicated set of security requirements?

Uploading brings caller-controlled data into the application's storage, processors, and distribution pipeline. A file can affect the uploader, the downloader, parsing services, and tenants sharing the same infrastructure. Therefore, a requirement such as "only allow PDF and image uploads" is not sufficient to define a secure upload flow.

In the **File and resource security** chapter of the security requirements module, the goal is to turn protected assets and threat models into concrete, measurable, verifiable conditions. Authentication, authorization, data, resources, logging, and recovery must all be specified across the file lifecycle.

For example, a system might check file extensions properly and still suffer from the following issues:

- An uninspected file already has a public download URL.
- A parser consumes excessive memory when opening an image with a small byte size but huge decoded dimensions.
- A user from tenant A swaps an identifier to download a file belonging to tenant B.
- Content is modified after a scanner validated an earlier version.
- An abandoned upload session holds temporary storage and quota indefinitely.
- A file is served under the application origin with a rendering mode that allows active content to cause unintended effects.

Upload must be specified as a stateful process with explicit trust boundaries, from before receiving the first byte until the file and all its copies reach the end of their retention period.

### Learning objectives

After this lesson, learners can:

1. Identify risks at each stage of receiving, inspecting, storing, and distributing files.
2. Write requirements for file types, sizes, access permissions, and processing budgets.
3. Distinguish declared metadata from evidence derived from actual content.
4. Specify quarantine, error states, and binding inspection results to byte versions.
5. Build a traceability matrix and acceptance criteria for an upload flow.

## 2. Scope and threat model

Before selecting a scanner or formats, business needs must be defined: who is allowed to submit files, to which object they are submitted, who is allowed to read them, whether the system processes content or only stores it, and how long they must be retained.

| Asset or objective | Threat scenario | Requirements to consider |
|---|---|---|
| Tenant data | Reading or writing files outside authorized scope | Object-level authorization and isolation of storage, cache, and URLs |
| File integrity | Overwriting another file or replacing content after inspection | Server-assigned identifiers, immutable versions, and concurrency checks |
| Content processor | File exploiting a parser or triggering outbound access | Processing isolation, resource limits, and least privilege |
| Service capacity | Large files, many abandoned sessions, many inspection jobs | Byte limits, quotas, concurrency limits, and job age limits |
| Downloader | Active content or harmful files | Appropriate format, inspection, and delivery policies |
| System secrets | Logs or error messages leaking paths, tokens, or contents | Data minimization and evidence controls |
| Forensic investigability | Not knowing who introduced a file or which version was downloaded | Audit linking subject, version, decision, and action |

Entry points must be enumerated separately: upload through backend, direct upload to object storage, mobile APIs, support tools, internal imports, and chunked upload if supported. Every path that creates a file used by the product must enforce the appropriate invariants.

**Importing a file from a URL** is a different capability from receiving bytes from a client. If supported, it must have dedicated requirements for server network access, redirects, destination addresses, DNS, timeouts, and download limits. Never enable such a capability implicitly just because an API has a filename or path field.

## 3. Reference profile for an upload feature

Consider a multi-tenant case management portal. Users with case-edit permission can attach documents; users with case-view permission can download files that have been approved for use.

The following parameter set illustrates how to write a specification, not standard thresholds for all applications:

| Attribute | Example policy |
|---|---|
| Formats | PDF, JPEG, PNG according to their respective content policies |
| Encryption or passwords | Do not accept files that the system cannot inspect due to encryption or passwords |
| Compressed archives | Archives are not supported in this feature |
| Single-file size | Greater than 0 and not exceeding 10 MiB of actual received bytes |
| Files per attachment batch | Maximum 5 |
| Total file bytes per batch | Not exceeding 25 MiB |
| Multipart request size | Not exceeding 26 MiB, including protocol framing |
| Display filename | Maximum 128 characters; reject control characters and path separators |
| Tenant storage | Maximum 1 GiB for file data within quota scope |
| Active receiving sessions | Maximum 3 concurrent sessions per tenant |
| Data reception deadline | Maximum 120 seconds for one session in this feature |
| Chunked upload | Not yet supported; no file-assembly path bypassing the limits above |

In this lesson, `1 MiB = 1,048,576 bytes`. During implementation, consistent units must be used across UI, API, configuration, and testing. A 10 MiB limit per file is not a 10 MiB limit for the entire multipart request.

Tenant quota in the example must account for received data still retained: quarantined files, files under inspection, available files, retained old versions, and uncleaned data from abandoned sessions. Temporary processing copies require a separate infrastructure budget; do not assume logical quotas block all physical storage usage.

PDF, JPEG, and PNG are accepted only when they pass their respective checks. The list of supported formats is not an assertion that every file carrying those labels is safe.

## 4. Ingestion contract: authorization and resources before expensive bytes

### 4.1. Checking file-creation authorization

The server must determine identity, tenant, target object, and attachment permission. A case ID or tenant ID sent by the client is not proof that the sender is authorized.

Business state must also be checked. For instance, a locked case or one whose edit permission expired might not accept new files even if the user can still view the case. For long uploads or direct uploads, the contract must specify whether permissions are pinned at session issuance or re-evaluated upon attachment completion.

If the endpoint uses credentials automatically sent by the browser such as cookies, it must be protected against another website triggering unintended user actions according to the application's authentication model. Being logged in does not prove an upload request originated from an authorized action.

### 4.2. Measuring actual received bytes

Do not rely solely on `Content-Length`, SDK-declared size, or object metadata. The reception stream must count actual bytes and stop when the limit is exceeded, even when no trustworthy declared size is present.

Limits must be enforced consistently across relevant layers: proxy, backend, storage service, and upload finalization step. UI limits only assist user experience; the API must still enforce them server-side.

When a limit is exceeded, the system must stop receiving or storing according to appropriate protocol mechanisms, mark the attempt as failed, exclude the file from distribution, and clean up received data per policy. Do not continue buffering the entire file into RAM just to return a message saying it is too large.

### 4.3. Controlled quota allocation

Two upload sessions can both see that a tenant still has sufficient quota and then both receive data exceeding the limit. Requirements need an appropriate reservation or atomic accounting mechanism, including adjustment to actual bytes and release after data is no longer retained.

Do not allow clients to declare a tiny size to reserve a slot and then send much more. If there is a discrepancy, the system must top up budget in a controlled manner or terminate the session before exceeding the allowed amount.

Quota rules must also handle retries. A new upload that genuinely occupies data must be counted; a retry referencing only the same operation must not corrupt the counter. Only release quota upon a confirmed deletion or cleanup event in the chosen model.

### 4.4. Time and session counts

Byte limits alone do not stop very slow sending sessions or too many concurrently open sessions. Overall session lifetime, protocol-appropriate data-idle timeouts, concurrency caps, and expiration behavior must be specified.

Limits must have an explicit scope: per account, per tenant, per instance, or cluster-wide. Three sessions per tenant per instance is not equivalent to three sessions across the entire system.

## 5. File types and metadata: multi-layer validation

### 5.1. Extensions and MIME are only signals

Client-declared filename and `Content-Type` do not prove actual content. Magic bytes or format signatures can aid identification, but a few matching leading bytes also do not prove valid structure or permitted content.

A policy must specify:

1. An allowlist of permitted formats, not merely a denylist of forbidden formats.
2. How content-based identification is performed and which parser verifies structure.
3. How conflicts among extension, declared MIME, and detected format are handled.
4. Which internal format features are allowed or rejected.
5. Behavior when tools cannot identify with certainty or fail to parse.

In the example, the filename extension must match the format confirmed by the system according to an approved mapping table. Declared MIME is cross-check data; a generic value such as `application/octet-stream` is not treated as proof of a confirmed format.

A file can be interpreted differently by different tools. Avoid situations where the validator treats data as one format while the distributor or browser interprets it as a different active format.

### 5.2. Specifying permitted features inside files

PDFs can contain features beyond document reading needs; images have metadata and distinct decoding costs. The specification must choose which content is permitted—for example, policies for scripts, embedded files, external references, or sensitive metadata.

Do not write a generic requirement "any valid PDF is allowed" if the product does not accept all PDF features. When a mandatory attribute cannot be verified, the outcome must be non-release or routing to policy-defined handling, never implicitly passing inspection.

Transcoding or re-encoding can reduce certain risks and strip unnecessary metadata. However, the converter itself is an untrusted-input processing surface. The converted output is a new content version and must be verified against the output policy.

### 5.3. Display name differs from storage key

The server should issue its own `file_id` and storage key. Do not concatenate a client-sent name into a path or allow the client to choose a key that could overwrite another object.

The original name, if retained, is controlled metadata for display. Length limits, consistent Unicode handling, special-character controls, and output encoding when inserted into HTML or headers are required.

Do not rely on hard-to-guess names as a substitute for authorization. A random `file_id` reduces guessability, but anyone holding the identifier must still undergo permission checks before sensitive actions.

## 6. Quarantine and the file state machine

### 6.1. Successful reception is not authorization to use

A reference flow:

```text
CREATED → RECEIVING → QUARANTINED → CHECKING → AVAILABLE
              ↓            ↓           ↓
           EXPIRED      REJECTED     REJECTED or CHECK_ERROR

AVAILABLE → DELETING → DELETED
```

State meanings:

| State | Meaning | Normal usage permissions |
|---|---|---|
| CREATED | Session and required budget allocated | No file available for download yet |
| RECEIVING | Receiving bytes; may be incomplete | No download or preview |
| QUARANTINED | Data held separately, insufficient inspection evidence | Not distributed to users |
| CHECKING | Verifying format, policy, and content | Not distributed to users |
| AVAILABLE | Content version satisfies release conditions | Downloadable under current object permissions |
| REJECTED | Fails defined policy | Not distributed; retained or deleted per policy |
| CHECK_ERROR | Inconclusive due to inspection or infrastructure error | Not treated as having passed inspection |
| EXPIRED | Session or job exceeded contract deadline | Must not auto-complete into release |
| DELETING | New access blocked and data cleanup underway per policy | Not downloadable via normal path |
| DELETED | Published deletion condition satisfied | Not accessible through the application |

The diagram shows only the main flow. Cancellation, retries from `CHECK_ERROR`, and expiration at each step must be defined during implementation. Do not allow clients to send `state=AVAILABLE` to bypass the pipeline.

### 6.2. Quarantine is an access boundary

Files not yet approved for use must reside in a zone that normal distribution paths cannot read or serve. Merely hiding links in the UI is insufficient if object storage, a proxy, or a CDN still returns bytes via a predictable URL.

The upload-receiving account needs only permission to create objects within the granted scope. The inspector needs only to read the version under processing and write corresponding results. The distribution service must serve only released versions according to authorization.

If investigative staff need access to quarantined files, there must be a dedicated access path with appropriate permissions, processing environment, and auditing. This is not a default right for the uploader or case viewer.

### 6.3. Inspection results bound to exact bytes

An illustrative content record:

```json
{
  "fileId": "file-example-42",
  "tenantId": "tenant-example-A",
  "parentRecordId": "record-example-9",
  "artifactVersion": "immutable-version-3",
  "receivedBytes": 5242880,
  "detectedFormat": "PDF",
  "inspectionPolicyVersion": "upload-policy-4",
  "state": "CHECKING"
}
```

Inspection results must bind to identifier, version, byte count, and content evidence per design. A digest can assist binding but must be computed or verified from trusted data; do not treat a self-declared digest as proof that the scanner read the file.

Inspected content must not change before or during use under the contract. A replacement upload creates a new version and requires fresh results. If a scanner returns a late result for an old version, that result must not promote the state of the new version.

## 7. Content inspection and processor limits

### 7.1. Policy-based inspection, not a promise of absolute safety

The pipeline may include structural validation, internal feature inspection, harmful-content scanning, and conversion into a permitted form. Specify which steps are mandatory for each format and which conditions cause rejection.

A scan finding no issues means only that the file passed checks under the corresponding tool, version, and policy. It does not prove all future harmful behaviors have been eliminated. Therefore, authorization, processor isolation, and delivery policies remain necessary.

Scanner failures, timeouts, unreadable files, or invalid configurations must not be converted into acceptance results. Infrastructure errors must be distinguished from policy-violating content verdicts to support operations and proper responses.

### 7.2. Allocating a budget for each task

Additional examples for the reference profile:

| Processing resource | Illustrative limit |
|---|---|
| Image | Not exceeding 25 million pixels after dimension determination; decoding remains subject to memory cap |
| PDF | Not exceeding 100 pages; rendering operations have dedicated budgets |
| Single running inspection | Maximum 30 seconds wall-clock time from processing start |
| Memory per inspection worker | Maximum 256 MiB enforced by the environment |
| Concurrent inspection tasks | Maximum 4 cluster-wide for this feature |
| Inspection queue | Maximum 100 files and concurrently not exceeding 512 MiB of queued data |
| Automatic inspection-error retry | Maximum 1 retry after initial attempt; if still inconclusive, hold in error state for handling |

Limits must be measured at the proper scope. If there are 4 workers per instance across multiple instances, do not report that as a cluster-wide cap of 4. A file below the byte limit can still be rejected if it exceeds pixel, page, time, or memory budgets.

Specify where deadlines are enforced and where work actually stops. An HTTP request timing out does not prove a parser or remote job has stopped consuming resources. Slot reclamation must follow the actual processing lifecycle.

### 7.3. Processors are an untrusted-input surface

Workers require least privilege, restricted network access, and read/write access only to necessary data zones. Do not allow parsers to arbitrarily reach internal services, application credentials, or arbitrary paths indicated by file content.

If a format supports external references, define a clear policy: reject, ignore, or process only via a controlled mechanism. Never allow network resource fetching by default during preview generation or analysis.

Temporary areas, auxiliary file counts, output size, and data generation rates also require limits. A 10 MiB input limit does not automatically bound decoded images, rendered page counts, or converted artifact sizes.

### 7.4. When pipeline capacity is exhausted

If no quarantine budget or safe queue space remains, the system must reject new sessions or apply a bounded wait contract. Never skip the scanner to continue publishing files.

Session issuance must account for files potentially in transit that will need to enter the pipeline, avoiding a surge of uploads completing simultaneously with nowhere to hold them. Specify capacity reservation or behavior when a job cannot advance stages.

Users must see checking, error, or rejected states along with permitted actions. "Data received" and "file available for use" must have distinct meanings in both API and UI.

## 8. Extended capabilities requiring separate contracts

### 8.1. If archives are supported

The reference feature rejects compressed archives. If decompression is added, re-evaluate risks before expanding the format list.

Requirements must cover entry count, total actual decompressed bytes, per-entry size, nesting depth, time, memory, temporary space, and limit-exceeded behavior. Size metadata inside an archive is not sufficient proof of actual output size.

Entry names, absolute paths, references outside the destination zone, and special link types must be handled per platform policy. Never concatenate entry names directly into write paths. Ensure out-of-scope objects or other jobs' objects cannot be overwritten.

An archive that is structurally acceptable does not mean every inner entry is approved for release. Specify whether entries are inspected, classified, and governed by their respective policies.

### 8.2. If direct upload to storage is supported

Temporary upload permissions must be bound to the exact tenant, session, new object key, operation, and expiration. Do not grant arbitrary list, read, or overwrite permissions merely to offload the backend.

Size limits must be enforced where the direct-upload mechanism supports it and re-verified upon completion. If storage cannot enforce a mandatory attribute, the architecture must provide another safeguard; do not merely store that attribute in client-supplied metadata.

The completion API must verify authorization and session state per contract, cross-check the actual object against allowed key, version, and size, and then move that exact version into quarantine. A client claiming "upload finished" is not proof that the right file was safely stored.

Upload authorization credentials must be protected from logs, accidental sharing, and out-of-scope reuse. Session expiration in the application must also align with the usability of temporary storage credentials under the system's real guarantees.

### 8.3. If chunked upload is supported

Limit part count, total bytes, incomplete sessions, part retention duration, and storage consumed during assembly. Every part and the assembly step must belong to the same verified session; do not allow assembling parts from another tenant or object.

The assembled file is the object requiring full inspection. Each part being under the limit does not prove the assembled file is within limits or valid in format. Part retries, duplicate completions, and concurrent cancellations must also have consistent semantics.

## 9. Storage and download

### 9.1. Store separately, never auto-execute

File storage locations must not automatically execute uploaded content as application code. Internal keys and paths must be server-controlled; create operations must not overwrite other resources outside an authorized replacement contract.

Data must be protected in transit and at rest according to classification, including management of key usage permissions and credentials. Encryption does not replace download authorization checks or tenant isolation.

If deduplication exists, sharing underlying bytes must not share permissions, reveal the existence of another tenant's file, or let someone claim ownership simply by knowing a digest.

### 9.2. Authorize every read path

The server must verify that the reader is authorized for the requested case and file version, and that the file is in a distributable state. This applies to download, preview, thumbnail, converted artifacts, metadata queries, and bulk export.

Caches and report-generation tasks must also preserve permission scope. A URL or cache key distinguishing only `file_id` while missing required context can leak data from an authorized user to an unauthorized one.

Do not allow direct read paths from storage or CDN to bypass committed policies. If temporary download URLs are used, verify authorization at issuance, restrict to the exact object and version, and define expiration and cache behavior.

Temporary URLs valid for a window do not inherently satisfy immediate revocation after permissions change. If immediate revocation for new downloads is required, choose a delivery mechanism capable of enforcing it. For models accepting validity until URL expiration, publish the window and check timing. Data already downloaded by a user is not automatically revoked by invalidating the URL.

### 9.3. Control how clients interpret content

Responses must carry a server-determined content type, permitted download or display disposition, and properly encoded display filename. Never concatenate raw original names into headers or HTML; special characters must be handled per context.

Files intended as attachments must not accidentally be served as active content within the application context. If inline preview is required, specify allowed formats, isolation mechanisms, and privileges granted to that content.

A separate delivery origin helps only if it genuinely carries no application cookies or credentials and is granted no access to the primary origin. Do not assume switching to a subdomain automatically satisfies all isolation conditions.

Content-type controls and anti-sniffing measures must be uniform across backend, proxy, and CDN. A header does not replace format verification or read access control.

## 10. Retention, deletion, and recovery

Define retention periods for abandoned data, rejected files, valid files, converted artifacts, old versions, and inspection evidence. Retention schedules need not be identical, but each must have an owner and business justification.

An illustrative cleanup policy might require: data from expired sessions and rejected files enter deletion jobs within at most 1 hour of being marked eligible for deletion; deletion progress and failures must be observable. If a deletion-completion SLA is required, additionally specify timelines and conditions for storage, replicas, and backups.

When an authorized user requests deletion, block new reads under the chosen revocation model, update state, and dispose of physical data along with related copies. Do not treat deleting a metadata row as proof that all bytes have disappeared.

Quota must be released strictly according to published semantics, avoiding holding unlimited physical data while reporting full capacity returned. Deletion jobs must be idempotent/safe to retry and must not mistakenly delete a new version due to reused names or identifiers.

When restoring data from backup, permission states, versions, and inspection results must be reconciled. Never restore a standalone blob and automatically mark it `AVAILABLE` if its evidence or policy is no longer valid. Re-inspect when required by contract.

## 11. Logging, auditing, and operational metrics

### 11.1. Tracking decisions per file version

Significant events include session issuance, start and end of data reception, rejections due to permissions or limits, inspection results, release state transitions, sensitive downloads, permission changes, and deletions.

Evidence must link identity, tenant, case, `file_id`, upload session, content version, actual received bytes, detected format, inspection policy, outcome, and reason code. For out-of-process workers, include job ID and attempt correlation to investigate failures or late results.

Original names and metadata can contain sensitive info or externally controlled data. Limit logged data, encode appropriately for display, and do not log temporary URLs, tokens, or entire file contents.

Policy changes, exception grants, viewing quarantined files, manual releases if allowed, and deletion interventions require auditing under distinct permissions. An exception must never bulk-promote all errored files to `AVAILABLE` without a justified, scoped decision.

### 11.2. Measuring pipeline quality and capacity

Useful metrics include:

- Reception sessions, actual bytes received, and abandoned sessions within permitted scope.
- Rejected files by reason: permission, bytes, format, features, or content verdict.
- Files and bytes currently quarantined, queued, checking, and in error state.
- Queue age, inspection duration, timeouts, and retry counts.
- Quota utilization, temporary storage, and storage pending deletion.
- Version-mismatch results, download authorization failures, and storage reconciliation discrepancies.

Each metric requires clear units, scope, and time window. Do not use inspection duration of completed files alone to conclude all files are processed quickly while many other files are stuck.

Rejection paths and logging must be budgeted so they do not become a new resource-exhaustion vector. Full counters combined with sampled logs can be used for high-volume events, provided sampling is disclosed and mandatory evidence for sensitive actions is retained.

## 12. Illustrative set of security requirements

The requirements below apply to the lesson's reference profile. During implementation, requirement owners must finalize detailed content policies, permissions, retention, delivery, and revocation behavior for the product.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| FU-01 | Session issuance, attachment completion, and all read paths must verify identity, tenant, object permission, and state per contract | Tests with unauthorized users, locked cases, other tenants, and direct links |
| FU-02 | Enforce actual bytes: max 10 MiB per file, max 5 files and 25 MiB file data per batch, max 26 MiB multipart request | Boundary, over-boundary data, and proof that declared size alone is insufficient |
| FU-03 | Max 3 active receiving sessions per tenant system-wide for this feature; session duration max 120 seconds; 1 GiB quota accounts for retained data across specified states | Concurrent uploads near quota, slow sessions, abandonment, and cleanup |
| FU-04 | Accept only structurally and policy-verified PDF, JPEG, PNG; in the example, PDFs with scripts, embedded files, or encryption are rejected; archives unsupported | Conflicts in name, MIME, format, and internal features |
| FU-05 | Storage keys must be server-assigned, preventing client names from choosing paths or overwriting; display names obey the 128-character limit and character rules | Duplicate names, special characters, oversized names, and unauthorized replacement attempts |
| FU-06 | Files not `AVAILABLE` must not be readable via normal distribution paths, even if the client knows the identifier or storage address | Access attempts during receiving, quarantine, checking, and error states |
| FU-07 | Inspection and release results must bind to the exact content version; changing bytes or versions requires corresponding inspection | Content swap between inspection and release, stale callbacks |
| FU-08 | Enforce reference processing budgets: 25 million pixels, 100 PDF pages, 30 seconds per check, 256 MiB per worker, 4 cluster-wide tasks, queue max 100 files and 512 MiB | Resource-amplifying files, worker errors, and burst load |
| FU-09 | Inspection errors must not yield acceptance; max 1 automatic retry after initial attempt; all processing attempts remain subject to budgets and state rules | Scanner disconnect, timeout, parser error, and late results |
| FU-10 | Download and preview must use server-controlled content type, disposition, metadata, and cache scope; temporary URLs if used must match the published validity model | Verification of responses, caching, permissions, and post-revocation behavior |
| FU-11 | Critical decisions and state transitions must produce version-bound evidence; logs must not contain credentials or out-of-policy file contents | Audit reconciliation, read permissions, and sensitive-data checks |
| FU-12 | Eligible expired or rejected data must enter deletion tasks within at most 1 hour; failures, related copies, and quota release must be tracked per contract | Session cancellation, idempotent deletion retries, storage failures, and backup restore |

For FU-08, temporary and output storage caps must be configured separately before acceptance; do not use the queue limit as the storage cap across all stages. For FU-10, revocation model and cache configuration must be explicitly specified rather than merely writing "secure URL".

The reference limits are examples to make requirements measurable. A product serving video, scientific datasets, or large dossiers needs different parameters and a fresh threat-model review rather than simply raising sizes while keeping all assumptions unchanged.

## 13. Acceptance criteria

### 13.1. End-to-end authorization and tenant isolation

```gherkin
Given user U is authorized to attach to and view cases of tenant A
And U has no permission on cases of tenant B
When U requests session issuance or attaches a file to a case of B
Then the operation is rejected per the authorization contract
And no file is attached to B's case

When U requests download, preview, or sensitive metadata of B's file
Then no out-of-scope data is returned
And caches or direct links do not bypass authorization checks
```

Add variants where permission is revoked during upload, case state changes prior to completion, and the file transitions to `DELETING`. Outcomes must obey the chosen authorization and revocation semantics regardless of whether the UI still displays buttons.

### 13.2. Byte, count, and quota enforcement

Create format-valid fixtures while keeping other conditions within budget and verify:

- A file of exactly 10 MiB can pass the size check; a file one byte larger must be rejected for that limit.
- An empty file is rejected per policy.
- Five files totaling 25 MiB satisfy the batch condition; a sixth file or a total exceeding 25 MiB is not accepted as a valid batch.
- A request exceeding 26 MiB is handled per request limit, including protocol framing.
- Lack of a trustworthy declared size still prevents unbounded byte reception.

Have two sessions race for remaining quota sufficient for only one file. Reconcile held bytes, reserved budget, and actual storage data to prove check-then-update separation does not overcommit.

For the system-wide 3-session limit per tenant, test across multiple instances. A fourth session must not begin occupying a slot against policy; after a session genuinely finishes or is cancelled, slot reuse must remain consistent.

### 13.3. File type cross-check and content policy

Test names and MIMEs claiming one format while bytes belong to another, malformed structures, double extensions, and unsupported content. Verify reason codes and final states against policy.

For PDF, test forbidden features in the example and files unreadable due to encryption. For images, test pixel dimensions and decoding errors. An image under 10 MiB but exceeding 25 million pixels must not pass inspection merely because it cleared the byte limit.

Test fixtures should be benign with controlled properties. When testing the scanner, a test component returning deterministic verdicts may be used to verify state transitions without introducing real malware into standard environments.

### 13.4. No access before inspection or on scanner error

```gherkin
Given a file has been received into QUARANTINED
And the scanner has not produced a valid result
When the uploader attempts to download or open a preview
Then the distribution path returns no file content

When the scanner errors or exceeds 30 seconds of processing
Then the file does not transition to AVAILABLE
And retries obey the defined limit
And the user sees an inconclusive or error state per contract
```

Check API, storage, CDN, and converted artifacts alike. An eagerly generated thumbnail must not become a read path for quarantined content outside policy.

### 13.5. Stale results never release a new version

Have the scanner inspect version V1 and pause before returning its verdict. Create or point to version V2 via an authorized replacement flow. When V1's result arrives, it must apply only to that exact version.

V2 must not become `AVAILABLE` from V1's verdict. Replay result callbacks and upload completions multiple times to confirm no extra records, jobs, or access grants are created beyond contract.

### 13.6. Resource exhaustion and abandoned work

Test files structured to cause long processing in a controlled environment, exceeding page or memory budgets. Verify workers are stopped or isolated properly, slots are not released while real work still runs, and other services are not dragged into the incident.

Fill the queue by file count and by bytes separately. Once either cap is reached, the system must not exceed budgets and must not skip inspection to drain the queue. Also track in-flight uploads that may soon generate new jobs.

Disconnect mid-transfer, wait past session expiration, and verify data is marked for cleanup. Check deletion job scheduling, deletion errors, and quota rather than merely observing that the session vanished from the UI.

### 13.7. Distribution, deletion, and recovery

Verify content types and display names against server-verified data. Verify metadata containing special characters does not alter headers or page structure. For inline preview, verify isolation mechanisms and privileges of the delivery origin per design.

If temporary URLs are used, test issuing URLs without permission, accessing after expiration, and accessing after revocation under the chosen contract. Verify caches do not keep serving outside the permitted window.

Delete one version while another version exists for the same file and re-run the cleanup job. Versions outside deletion scope must remain intact. On backup restore, rejected files or those lacking evidence must not automatically revert to downloadable state.

## 14. Traceability to architecture and development lifecycle

| Risk | Related requirements | Enforcement points | Primary verification |
|---|---|---|---|
| Submitting or reading another tenant's data | FU-01, FU-10 | Identity source, API, storage, and cache | Unauthorized requests across all read and write paths |
| Exhausting bytes, sessions, or pipeline | FU-02, FU-03, FU-08 | Ingestion layer, quota, and workers | Size boundaries, concurrent load, and amplifying data |
| Overwriting or choosing arbitrary paths | FU-05 | Identifier issuance and storage operations | Untrusted names and object-creation races |
| Releasing uninspected files | FU-06, FU-09 | State machine and distribution boundary | Slow/errored scanner and direct access |
| Swapping bytes after inspection | FU-07 | Versioned storage, verdicts, and release step | Stale verdicts, version replacement, and duplicate jobs |
| Losing data control after deletion or restore | FU-11, FU-12 | Audit, cleanup jobs, and backups | Data, permission, and quota reconciliation |

During analysis, determine who needs to upload, data types, readers, and consequences if files are leaked, altered, or exhaust resources. Lock down supported capabilities, especially archives, URL imports, and direct uploads.

During design, define the state machine, quarantine boundaries, identifiers and versions, content policies, budgets, and per-component privileges. Selecting a scanner or storage system must satisfy these requirements rather than replace them.

During implementation and acceptance, link requirement IDs to configurations and tests. Measure where bytes are actually received, jobs are executed, and data is served; do not rely solely on UI-reported status.

During operations, monitor the pipeline, quarantine age, inspection errors, quotas, accesses, and deletions. When changing processing libraries, inspection policies, storage backends, or delivery origins, re-evaluate relevant guarantees and reuse of prior inspection results.

## 15. Common specification pitfalls

| Error-prone specification | Gap | How to clarify |
|---|---|---|
| "Accept only PDF and JPG extensions" | Names do not prove content | Verify structure, internal policy, and delivery mode |
| "Client already checked 10 MB" | API or direct upload can bypass it | Enforce actual received bytes, units, and per-layer limits |
| "Upload finishes and returns a URL immediately" | Quarantined file is already distributed | Separate byte reception from release state |
| "Scanner returned no error so file is clean" | Inconclusive is not passing inspection | Specify verdicts, errors, timeouts, and default state |
| "Byte limit is enough" | Decoding, rendering, and outputs can be huge | Bound pixels, pages, time, memory, and temporary storage |
| "Random names mean no permissions needed" | Leaked identifiers still allow reads | Enforce object and tenant permissions on every path |
| "Using a subdomain already provides isolation" | Cookies or cross-access may still exist | Pin origins, credentials, and content privileges |
| "Deleting metadata returns all quota" | Bytes, versions, and copies remain | Define deletion conditions and capacity reconciliation |
| "Once scanned, bytes can be replaced" | Result no longer binds to used content | Immutable versions and version-bound results |
| "On scanner error, temporarily allow downloads to avoid disruption" | Availability traded for unapproved control bypass | Keep quarantined, apply bounded wait or rejection |

## 16. Self-check exercise

An application lets users submit `.pdf` files, uses the original filename as the storage key, and returns a URL as soon as reception completes. The UI limits uploads to 10 MB, but the backend trusts only `Content-Length`. The scanner runs asynchronously; if no result arrives after 30 seconds, the system automatically marks the file usable. Anyone holding `file_id` can download the file via storage. Abandoned upload sessions have no cleanup job.

Perform the following tasks:

1. List risks to confidentiality, integrity, and availability at each step.
2. Write requirements for session issuance, completion, and download authorization.
3. Define file types, byte limits, session counts, quota, and processing budgets.
4. Design a state machine along with quarantine boundaries and release conditions.
5. Specify how inspection results bind to the exact content version.
6. Write tests for scanner errors, another tenant, and concurrent uploads near quota.
7. Specify abandoned-data cleanup, deletion, auditing, and recovery.

A complete solution must prove the file has the right permissions, version, and policy at ingestion, processing, and distribution alike. Upload requirements are verifiable when every state has entry conditions, access permissions, resource budgets, and evidence authorizing transition to the next step.
