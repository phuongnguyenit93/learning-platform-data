# Content inspection

## 1. File content inspection is a security requirement

In the **File and resource security** chapter, content inspection is the process of examining a file's or resource's actual data to decide whether it satisfies the system's safety policy. This process may include format identification, structural analysis, danger detection, limit checks, and generating a content version approved for use.

A filename ending in `.pdf` or a `Content-Type: image/png` header does not prove the inner data is a valid PDF document or PNG image. Even when the format is genuine, content can still contain forbidden features, overload parsers, or exploit processing components.

For security requirements specification, "uploads must be scanned" is not enough. It must answer:

- Which sources and file types must be inspected.
- What is inspected and which criteria determine allowance.
- Where the file resides and whether it can be used while waiting.
- Exactly which data version an inspection result binds to.
- What happens when unreadable, over-limit, or tools error.
- What evidence proves a published file actually passed policy.

After this lesson, learners should be able to turn file-related risks into concrete, measurable requirements linked to architecture, logging, and test cases.

Formats, thresholds, and durations in this lesson are **design examples** that must be confirmed against the threat model, load tests, and actual business needs.

## 2. Identifying risks and trust boundaries

Files from users, partners, URL imports, email, sync jobs, or another system can all be untrusted data at the ingestion boundary. An authenticated source does not mean the content inside is safe.

| Risk | Impact example | Requirement direction |
|---|---|---|
| Format spoofing | Executable named like an image | Determine type from data and validate structure against allowlist |
| Active content | Document containing code execution or external content loading | Forbid, strip, or handle via a dedicated specified flow |
| Parser bugs | Malformed structure crashing reader component | Versioned, isolated, and resource-bounded parsers |
| Malware or known harmful content | File used to spread malware or cause harm on open | Inspect with appropriate tools and policy |
| Resource exhaustion | Small file decompressing or rendering to huge data | Cap expanded size, depth, CPU, memory, and time |
| Publication before inspection | Someone downloads a file awaiting scan | Quarantine and usage-gate enforcement |
| File swap after scan | Scan version A but serve version B | Bind results to immutable version and verify at release gate |
| Data leakage | Sensitive file sent to an unsuitable scan service | Bound transmission path, processing location, access, and logs |

Content inspection does not replace authorization. An accepted file may still belong only to one tenant or one group of users.

Nor does it guarantee detecting all malware or all parser bugs. An allowed state should be understood as **passing the defined inspection policy with corresponding evidence**, not an absolute guarantee that the file is harmless in every environment.

## 3. Inspection layers and the limits of each layer

### 3.1. Caller-supplied metadata

Filename, extension, MIME header, and self-declared size are merely input data. They can aid user experience and inconsistency detection, but must never serve as the sole basis for safety decisions.

Specify how names and extensions are normalized and how mismatched declarations are handled. Display names must never be used directly as storage paths or authorized identifiers.

Allowing a generic MIME like `application/octet-stream` does not widen the set of accepted formats. The server must still identify and inspect content per policy.

### 3.2. Data-based format identification

Magic bytes or format signatures aid initial identification. However, a matching prefix does not prove the entire file is valid, contains no trailing data, or will not be interpreted differently by another reader.

Requirements must combine identification with appropriate structural analysis:

- Allow only formats and variants genuinely needed by the business.
- Verify structure, limits, and relevant components of the format.
- Define rules for ambiguous, multi-interpretation, or unsupported content.
- Never turn an identification error into permission to serve raw data.

One file can be parsed differently by different parsers, sometimes called a polyglot. Do not assume one checker can detect every case. Risk can be reduced via narrow allowlists, unified parsers, canonical output regeneration, and restricted delivery modes.

### 3.3. Content and features inside formats

A valid format can still contain features disallowed in the product.

| Content group | Examples of items to lock down |
|---|---|
| Images | Dimensions, pixel count, frame count if supported, metadata, and decodability |
| PDF | Page count, encryption, embedded files, active actions, and external references per policy |
| Office documents | Macros, embedded objects, external links, and supported format variants |
| Archives | Archive type, element count, nesting depth, total expanded bytes, and extraction paths |
| Browser-served content | Content type, executability, serving origin, and display disposition |

Never write "inspect PDF" without listing allowed or forbidden features. For formats that cannot be fully read, define an explicit outcome rather than defaulting to pass.

### 3.4. Malware scanning and content rules

If malware detection tools are used, specify scope, configuration, signature freshness, versions, and result meaning. "No indicators found" differs from "unable to scan."

Checking secrets, sensitive data, or business-policy violations may be a separate layer. Do not assume an antivirus verdict covers controls on exportable or shareable data.

Each layer must produce distinguishable outcomes: pass, violation, unsupported, unreadable, or processing error. Final decisions come from policy aggregation, not a single boolean hiding the cause.

## 4. Quarantine, inspection, and usage-gate pipeline

### 4.1. State model

```text
RECEIVING
  -> QUARANTINED
  -> INSPECTING
      -> ACCEPTED
      -> REJECTED
      -> INCONCLUSIVE
```

Illustrative meanings:

- `RECEIVING`: receiving bytes; not yet a complete file.
- `QUARANTINED`: content finalized, stored separately awaiting inspection.
- `INSPECTING`: inspection job running.
- `ACCEPTED`: version passed required policy and may pass the usage gate.
- `REJECTED`: violation confirmed.
- `INCONCLUSIVE`: cannot conclude, e.g., timeout, tool failure, or inability to read.

In the example, only `ACCEPTED` may appear in download flows or business processes requiring inspected files. Other states must not be served by default simply because "no malware was seen."

Distinguish storing an upload from accepting its content. The API may return an upload ID upon reception completion, but must not signal as though the file is shareable.

### 4.2. Quarantine must be enforced via access control

The quarantine store must not be public and must have no direct download path for ordinary users. Users knowing an object key or upload ID must still not bypass state checks.

The scanner needs read access to objects under processing and scoped write access for verdicts. It does not need full application admin rights, access to other tenants' credentials, or authority to mark arbitrary files as published.

If the system accepts direct uploads to object storage, finalization must be verified by a trusted component. An "upload complete" notice from the client does not prove size, version, and content are ready for inspection.

### 4.3. Verdicts must bind to actual inspected bytes

A verdict record may include:

```text
upload_id
tenant_id
immutable_object_version
content_size
server_verified_content_digest
detected_type
inspection_policy_version
tool_profile_versions
job_id
outcome, reason_code
completed_at
derived_artifact_reference if any
```

The digest must be determined from actual data by a trusted flow. Client-submitted digests are insufficient as evidence.

After finalization, bytes must not change under the same inspected version identifier. If file updates are allowed, create a new version and restart required checks.

Results from an old job must be ignored if they do not match the required object version or policy version. A worker that read version A and sends a verdict must not move version B to `ACCEPTED`.

Result messages must also have a trusted origin, job correlation, and valid checks. An endpoint accepting `upload_id` and `clean=true` from a client breaks the entire control boundary.

### 4.4. The usage gate is a security decision

Before serving or advancing to the next step, the server must verify:

```text
caller is authorized on resource
AND artifact/version matches the accepted version
AND verdict satisfies active policy per transition rules
AND resource has not been revoked or re-quarantined
```

Do not check only in the listing UI. Download APIs, previews, sharing, business imports, and background jobs must enforce corresponding conditions.

For signed URLs or issued caches, changing a status in the database does not automatically revoke all still-valid accesses. Define link validity caps, cache invalidation, and mechanisms if immediate blocking is required. Copies already downloaded by recipients also do not vanish automatically.

## 5. Resource limits and processing isolation

### 5.1. Small files do not mean small cost

Transfer size is only one metric. Compressed content, image dimensions, page counts, object counts, or nested structures can create high reading costs.

Requirements should pin down per content type:

| Metric | Protection target |
|---|---|
| Bytes received per file and per request | Bandwidth, buffer memory, storage |
| Files per request and pending uploads | Object count, queues, and tenant resources |
| Total decompressed bytes, element count, nesting depth | Anti-amplification and resource exhaustion |
| Pixels, frames, pages, or parsed objects | Decode, render, and structural-processing cost |
| CPU, memory, runtime | Limit impact of malformed files and buggy parsers |
| Worker count and queue depth | Preserve service capacity, prevent unbounded backlogs |
| Temporary data bytes and age | Prevent storage leaks from failures or abandoned tasks |

Check byte limits during streaming rather than after loading everything into memory. For images or documents, metadata-declared limits must accompany runtime enforcement; parsers can encounter inconsistent data.

If an archive fails on its final element, previously extracted elements must stay in a controlled temporary zone. Never publish parts individually as if the entire archive passed.

### 5.2. Paths and references inside content

If extraction is supported, prevent element paths from escaping the target directory, creating out-of-scope links, or overwriting data outside the job. Handle absolute paths, parent-directory traversals, links, and platform-specific rules.

Parsers must also not freely fetch external resources or read local files merely because content contains references. If business logic requires external retrieval, use a controlled fetch mechanism with a separate trust boundary.

These controls protect the inspection environment. Never assume they exist merely because a library supports reading the format.

### 5.3. Sandbox and least privilege

The processing environment should have:

- A service identity with least storage privileges.
- Per-job or worker-pool resource limits.
- Dedicated temporary area and temp-data reclamation procedures.
- Network restricted by default; open only designed flows.
- No business credentials or permission to read unrelated resources.
- Managed parser and tool versions with update and rollback capability.

Isolation limits blast radius when a processor has a bug, rather than replacing software maintenance. Never run parsers directly inside a full-privilege request handler merely to lower latency.

## 6. Generating canonical outputs and handling inconclusive cases

### 6.1. Derived artifacts are distinct resources

Some flows decode and re-encode images, generate previews, or reconstruct documents to an allowed feature set. Content disarm and reconstruction is one approach to stripping or rebuilding components per policy instead of serving originals.

Specify:

- Which features are kept, stripped, or altered.
- Which output is used for viewing, downloading, or further processing.
- Whether output structure and content require validation.
- Where the original is kept, who can access it, and for how long.
- Relationship between original and derived digests and versions.

Never scan a preview and then permit downloading an original that failed policy. Derived artifacts must have their own identifier, version, and evidence.

Reconstruction does not guarantee preserving all traits of the original. It can strip metadata, functionality, or signature verification tied to original bytes. Business requirements must specify which integrity properties must be preserved and when to reject rather than auto-modify.

### 6.2. Unreadable is not passing

Examples requiring explicit decisions:

| Scenario | Illustrative behavior |
|---|---|
| Encrypted file unable to be inspected | Reject that type or route to a controlled separate flow |
| Unsupported format | Do not publish through flow restricted to supported types |
| Exceeded CPU, memory, or timeout | Stop job, record reason, do not mark as pass |
| Tool unavailable | Keep quarantined or reject ingestion per capacity contract |
| Rule set too old per policy | Do not use results to authorize new publications |
| Multiple inspection layers conflict | Aggregate per pinned rules; never pick favorable verdict randomly |

Retries must be bounded and keep the same immutable data reference. After exhausting attempts or max age, the system must reach a terminal state or clear handling process. Never let millions of uploads wait indefinitely.

## 7. Example requirements specification for a document portal

### 7.1. Context and scope

A multi-tenant portal accepts JPEG, PNG, and PDF. Users upload documents for other authorized users to view or download. Risk `R-FILE-04` is publishing uninspected content, overloading parsers, or applying scan results to the wrong version.

Illustrative policy:

- One request accepts one file, max 20 MiB of file data; 1 MiB equals 1,048,576 bytes.
- Support only JPEG, PNG, and PDF variants listed in policy.
- Images max 25 million pixels and static images only in this flow.
- PDFs max 100 pages; reject encrypted PDFs or those with policy-forbidden active features, embedded files, or external references.
- Archives and other formats rejected through this flow.
- Images are regenerated as derived artifacts under standard configuration; only qualifying derived artifacts are served.
- PDFs are served only if the corresponding content version passes all policy rules.

Overall request limits must account for protocol framing and bounded metadata. Never confuse the 20 MiB file cap with unlimited overall request rights.

### 7.2. Verifiable requirement set

| ID | Requirement |
|---|---|
| SEC-CI-01 | All files from uploads or import channels serving the same purpose must pass through the corresponding policy. No import, preview, or download path bypasses the usage gate. |
| SEC-CI-02 | The server must check actual received bytes during streaming and stop when exceeding 20 MiB for the file. Client-declared name, MIME, and size do not replace data checks. |
| SEC-CI-03 | Content identification and parsers must confirm format, variant, structure, and allowed features. Never pass on extension or magic bytes alone. |
| SEC-CI-04 | Incomplete, uninspected, rejected, or inconclusive files must remain in an isolated store with restricted access and never be served to ordinary users. |
| SEC-CI-05 | Finalization must lock an immutable version, byte count, and server-verified digest. All inspection results must bind to that identifier set, policy version, and valid job. |
| SEC-CI-06 | Beyond structural validation, all files must undergo malware inspection per chosen profile. Tool errors or detection data older than 24 hours per policy-accepted time source must not turn into a pass for new publications. |
| SEC-CI-07 | Each processing attempt has caps of 30s wall-clock, 10s CPU, and 256 MiB memory in the example test environment. Exceeding caps must stop processing cleanly and not publish content. |
| SEC-CI-08 | Max 8 active workers and 200 queued jobs within deployment scope; max 20 undecided uploads per tenant. Slot allocation must be safe across concurrent replicas. |
| SEC-CI-09 | An upload has max 3 automatic attempts and max 10 minutes decision wait age from finalization. Exhausting limits without a trusted verdict keeps it unpublished with a clear reason code. |
| SEC-CI-10 | Normalized images and previews must have references, versions, and output validation results. Never use a derived artifact's verdict to permit downloading the original. |
| SEC-CI-11 | The download gate must check tenant permission, accepted artifact/version, and revocation state. Serving mode must match file type and never grant application execution privileges to uploads. |
| SEC-CI-12 | Retries, duplicate messages, or late verdicts must not transition the wrong version or an invalid job to published state. |
| SEC-CI-13 | Policy changes, tool-profile changes, or new detections must have explicit rules for new publications and already-accepted files: keep valid, re-inspect, or re-quarantine by impact. |
| SEC-CI-14 | Record decisions and bindings sufficient for investigation without putting full file contents or secrets into logs. Quarantine and temporary data have clear retention, delete permissions, and reclamation workflows. |

Resource caps must be measured against representative valid and anomalous content. They do not imply every file under 20 MiB can succeed within 30 seconds. Unprocessable cases must be reflected accurately rather than lowering checks to raise success rates.

The 24-hour mark is an operational condition of the example, not proof that the tool catches every new threat. Conversely, updating detection signatures does not prove the parser itself has been patched.

### 7.3. Decision aggregation pseudocode

```text
inspect(job):
    obtain trusted upload metadata and immutable object reference
    verify job is authorized for that tenant and version

    read the exact object under size and runtime limits
    verify observed size and digest match the finalized binding

    detect and validate an allowed format
    enforce format-specific structure and feature policy
    perform required malware inspection with an eligible tool profile
    create and validate required derived artifacts

    build result bound to:
        upload version + digest + policy version + job identity

    at the decision boundary:
        verify upload and active job still match the result
        verify required checks all produced eligible outcomes
        persist the decision and artifact references

    publish no access merely because a worker finished running
```

The pseudocode describes semantics without prescribing technology. Reading content, producing outputs, and updating states may span components; design must ensure versions are never confused and partial outputs are never published on error.

A finished job that found a violation must yield a rejection, not a success merely because the process exited 0. Conversely, a crashed or errored worker must not map to "no malware found."

### 7.4. User notifications

Stable notification groups may be used, such as:

```text
UPLOAD_RECEIVED
INSPECTION_PENDING
CONTENT_ACCEPTED
TYPE_NOT_ALLOWED
CONTENT_POLICY_VIOLATION
INSPECTION_UNAVAILABLE
```

Notifications should inform users whether the file is pending, rejected, or needs retry, without disclosing unnecessary internal scanner or infrastructure details.

Status names and responses must match actual access rights. Never display "ready" when the issued URL still points to an unapproved original.

## 8. Test criteria and evidence

### 8.1. Separating evidence types

Testing must cover validators, pipeline integration, and access gates. A MIME-detection unit test does not prove a real file is quarantined.

Use benign fixtures, controlled anomalous content, and safe test samples supported by the tool. Mocking verdicts helps test decision flows, but does not replace testing the actual tool reading and returning outcomes under the expected profile.

### 8.2. Verification matrix

| Test case | Setup and stimulus | Expected result |
|---|---|---|
| T01 — Valid content | Upload valid JPEG, static PNG, and PDF of allowed variants | Usable only after full results; artifact served at exact version |
| T02 — Spoofed name or MIME | Allowed name and declared MIME, forbidden data type | Rejected by content; never published on favorable metadata |
| T03 — Valid prefix, invalid structure | File has valid initial markers but fails parsing | Fails rather than passing on magic bytes; appropriate reason recorded |
| T04 — Forbidden features | PDF with policy-forbidden features or unsupported encryption | Unpublished; distinguishes violation from unreadable per policy |
| T05 — Byte limit | Test below, at, and above 20 MiB; declared size smaller than actual | Counts actual bytes; stops on exceedance; partial upload never kept as passing |
| T06 — Expansion cost | Test content exceeding pixel or parse-cost caps | Controlled termination; never exceeds resource policy and still accepts |
| T07 — Detection verdict | Use tool-supported safe test sample and test integrated verdict | Policy rejects on violation verdict; binding and reason code accurate |
| T08 — Tool failure | Trigger scanner timeout, disconnect, or invalid response | Remains unpublished; never turns error into pass |
| T09 — Stale detection data | Tool runs with data older than policy freshness limit | Result not used to authorize new publication |
| T10 — Pre-inspection access | Call download, preview, and direct object paths while pending | Cannot download or process via accepted-file paths |
| T11 — Version change | Create version B while A's job runs | A's verdict never passes B; download never confuses versions |
| T12 — Duplicate or late message | Replay verdicts, reorder results, or use invalid job | Never bypasses binding, policy, or current decision state |
| T13 — Derived artifact | Generate preview or normalized image, then try original access | Only policy-allowed artifact usable; preview never elevates original |
| T14 — Quota and queue | Concurrent replicas ingesting uploads and claiming workers | Shared caps respected; tenant cannot create infinite pending objects |
| T15 — Deadlines and retries | Repeatedly inject failures up to max attempts or age | No infinite retries; status and messaging accurate |
| T16 — AuthZ and revocation | Test another tenant, re-quarantined file, and issued links | Gate enforces permissions; link and cache validity match committed bounds |
| T17 — Alternate ingestion channels | Submit same content via import, sync, or background job | No same-purpose path bypasses policy |
| T18 — Processing isolation | Inspect worker storage, network, and temp-data privileges | No out-of-scope access; errors leave no publish permissions |

If archives are supported under another policy, add cases for directory traversal, links, multi-level nesting, element counts, and total expanded bytes. Never use results from a non-archive flow to prove extraction safety.

### 8.3. Reconciling what was checked with what is served

Integration evidence must link:

```text
finalized bytes/version
  -> executed job and profile
  -> policy-based outcome
  -> accepted artifact/version
  -> access decision and actual served bytes
```

Verify object storage permissions, download endpoints, previews, and caches alike. Counting error responses is insufficient if another URL still downloads unapproved content.

Concurrency cases should use barriers or controlled event schedules. Record replica count, initial state, tool version, policy, and fault conditions. One successful scan does not prove the pipeline is safe when messages arrive late or processes crash mid-flight.

## 9. Linking requirements to risks and architecture

| Risk or objective | Related requirements | Architectural decision | Evidence |
|---|---|---|---|
| R-FILE-04: Publishing unapproved content | SEC-CI-01, 04, 11 | Private store and usage gate checking state and permission | T10, T16, T17 |
| Format spoofing or hidden features | SEC-CI-02, 03, 06 | Multi-layer identification, parser, and content checks | T02, T03, T04, T07 |
| Parser resource exhaustion | SEC-CI-07, 08, 09 | Sandbox, per-job caps, and backpressure | T06, T08, T14, T15, T18 |
| Scan A but serve B | SEC-CI-05, 12 | Immutable versions, digests, and job binding | T11, T12 and byte comparison |
| Scan preview only, serve original | SEC-CI-10 | Separate artifact and separate access policy | T13 |
| Tool/policy change invalidates old verdict | SEC-CI-06, 13 | Freshness, versioning, and re-inspection plan | T09 and policy-change test |
| Uninvestigable decisions | SEC-CI-14 | Structured records, access control, and retention | Upload-to-download chain audit |

Changing parsers, adding a file type, adding previews, or opening a new ingestion channel can all alter security boundaries. Across the development lifecycle, re-evaluate related requirements and re-run affected verification cases.

## 10. Logging, data, and operations

Logs should contain upload reference, controlled tenant reference, object version, policy, profile, outcome, reason code, duration, and resource usage. Never log file contents, file passwords, credentials, or excess sensitive payloads.

Useful metrics:

- Upload counts by state, content type, and reason-code group.
- Reception-to-decision latency, queue wait time, and oldest pending upload age.
- Timeouts, parser errors, tool failures, and insufficient-freshness profiles.
- CPU, memory, temporary bytes, quarantine size, and worker count.
- Version-mismatch or rejected-job verdicts.
- Blocked unauthorized download attempts and reclaimed resources.

Use controlled-cardinality labels. Never attach filenames, digests, or upload IDs as unbounded metric labels; detailed correlation belongs in access-controlled logging systems.

### 10.1. Data policy

Quarantined files can contain sensitive data just like accepted files. Lock down processing location, read rights, retention for rejected files, temp data, and deletion conditions.

If external inspection services are used, specify which content may be sent, who can select the service, retention times, and access controls. Never send sensitive files somewhere simply because a tool is convenient.

Distinguish investigative permissions on quarantined files from product file-download rights. Operational exceptions require an actor, scope, and audit; never flip a status flag to turn an inconclusive file into passing without policy.

### 10.2. Verdict changes and serving behavior

When new detections arise, identify affected files for re-quarantine, how access is revoked, and the scope of users to handle per process. Database flags must be accompanied by enforcement wherever data can still be served.

Download gates should send server-determined `Content-Type`, appropriate `Content-Disposition`, and controls like `X-Content-Type-Options: nosniff` where applicable. For display-risk content, consider serving origin and browser context per design. These headers are an extra layer, not a replacement for inspection or authorization.

Re-parsing the entire file on every download is unnecessary. Gates can verify trusted records and artifact bindings while scanning or re-inspection runs per policy. If decisions are cached, define TTL and behavior when resources are revoked.

## 11. Common specification flaws

| Statement | Missing element | Clearer phrasing |
|---|---|---|
| "Accept only PDF files" | Unclear if checked by name or bytes, or if encryption/embedded files allowed | Specify variants, parser, structure, and allowed features |
| "Valid magic bytes means pass" | Does not prove entire file valid | Combine identification and format-specific validation |
| "Antivirus clean means safe" | May be unscanned or outside detection scope | Distinguish outcomes, errors, and profile limits |
| "Return link right after upload finishes" | May publish before inspection | Separate upload reception from usage rights |
| "Scanning by object key is enough" | Bytes can change under same key | Bind to immutable version and trusted digest |
| "Preview is clean so original can download" | Two distinct artifacts | Separate decision for served artifact |
| "Small files cannot overload" | Expansion cost can be massive | Cap by structure, resources, and duration |
| "On scanner error, pass to keep availability" | Turns control outage into publication path | Explicitly choose quarantine, rejection, or scoped exception |
| "Changing state revokes all links" | Links or caches may remain valid | State real revocation mechanism and bounds |
| "Upload endpoint already has scanning" | Imports and other jobs receive same content | Control all ingestion channels and corresponding usage gates |

## 12. Applied exercise

You are building an application-submission portal accepting images and PDF documents. Write a requirement set covering:

1. Actors, file sources, and risks to recipients, parsers, and sensitive data.
2. Format, variant, and forbidden-feature allowlists.
3. Byte, structure, CPU, memory, time, and queue caps.
4. Lifecycle from data reception to download authorization, including failures and retries.
5. How verdicts bind to immutable bytes and preview outputs.
6. Access permissions before inspection, after acceptance, and after revocation.
7. One format-spoofing case, one timeout case, one version-swap case, and one cross-tenant access case.
8. Traceability chain from risk to requirements, architectural decisions, and evidence.

Self-check: **Can the system prove that the exact version served passed mandatory checks, and prevent use when no trusted conclusion exists?** If you only know a scan job once ran, the requirements are still incomplete.
