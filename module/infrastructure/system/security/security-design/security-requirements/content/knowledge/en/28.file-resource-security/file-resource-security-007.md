# Virus scanning

## 1. Objective of malware scanning requirements

**Virus scanning** in file protection is the step of using anti-malware tools to inspect content before permitting use per policy. In practice, scope may cover many classes of malware beyond viruses, depending on engine capability and configuration.

A verifiable requirement cannot merely state "uploaded files must be virus-scanned." It must specify:

- Which files and ingestion paths must be scanned?
- Where does the file reside and who can access it before results arrive?
- Which verdicts qualify to continue processing?
- How are timeouts, encrypted files, or bounded scans handled?
- Are results bound to the exact content and file version being used?
- What conditions must the engine, signature database, and configuration meet?
- What evidence proves unapproved files are never downloaded or processed early?

In the **File and resource security** chapter, the goal is to reduce the risk of malware propagation through file features while protecting the data and resources of the scanning system itself.

OWASP places antivirus or sandboxing inside a multi-layered upload control set alongside file type validation, size limits, authorization, and storage controls. A scan verdict does not replace those controls. [Source: OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

After this lesson, learners can write scanning requirements with scope, state models, release conditions, and test criteria, linking requirements to threat models, architecture, and operations.

**Numeric thresholds in this lesson are specification examples only and must be validated against actual systems.**

## 2. End-to-end scenario and threat model

Suppose a multi-tenant case management platform accepts files from users, integration APIs, and imports. Tenant is the organizational boundary; only users authorized on a case may submit or access files.

Files are stored privately, scanned, further validated by content type, and only then allowed for download, preview generation, indexing, or forwarding to other systems.

| Scenario | Risk to control |
| --- | --- |
| File containing malware uploaded | Downstream users or systems exposed to dangerous content |
| File downloaded while awaiting scan | Later scanning cannot undo earlier distribution |
| Scanner errors yet app treats as no detection | Operational failures become a check-bypass path |
| Encrypted archive or document inadequately inspected | System assigns good verdict to unobserved content |
| Object replaced after scanning | Used file differs from file that received verdict |
| Scan callback spoofed or replayed | Unauthorized source promotes file to allowed state |
| Preview or OCR worker reads file pre-scan | Non-quarantine parser processes unaccepted data |
| Many complex files overload scanner | Queues and quarantine grow, harming availability |
| Sensitive content sent to public scan service | Leaks data or metadata externally |
| Scanner exploited via file format | Scanner worker privileges used to access other resources |

### Sample traceability chain

| Element | Example |
| --- | --- |
| Risk | Unscanned file served via direct download path |
| Objective | Prevent users or business components from using files failing policy |
| Requirement | Only `READY` state of exact version granted read access via resource gate |
| Design | Private quarantine zone, scan orchestrator, atomic state-transition guards |
| Evidence | Calling download, preview, and export across all non-passing states |

Naming an antivirus product or installing a daemon on the host does not prove the objective is met. The blocking gate in the application flow must be verified.

## 3. Properly interpreting scan verdicts

### 3.1. No detection differs from absolute safety

A no-detection verdict means the tool found no indicators given its engine, signature set, configuration, and the content it inspected. It is not proof the file contains no unknown threats or cannot cause harm in another way.

For example, a file without malware signatures can still carry phishing links, out-of-policy active content, or business-inappropriate data. File type validation, authorization, content-serving configs, and domain rules remain necessary.

Do not specify "detect 100% of all viruses" without a finite sample scope and measurable criteria. A feasible requirement describes required capabilities, accepted test suites, and handling of unknowns.

### 3.2. Normalizing verdicts to application policy

| Normalized outcome | Meaning | Default behavior in example |
| --- | --- | --- |
| `NO_DETECTION_COMPLETE` | Scan completed within mandatory scope, nothing detected | Permitted to advance through remaining gates |
| `MALWARE_DETECTED` | Indicators classified as malware by policy | Block usage, record, and process quarantine handling |
| `SCAN_INCOMPLETE` | Content skipped, limits exceeded, unreadable, or unsupported | Do not publish; handle by cause |
| `SCAN_ERROR` | Technical failure such as timeout, disconnect, or broken engine | Do not publish; finite retries if appropriate |
| `PENDING` | No valid result yet | Hold in quarantine |

Never map "no detection string found in logs" to `NO_DETECTION_COMPLETE`. Exit codes, protocol responses, limit warnings, and completion metadata must be interpreted by an adapter under a tested contract.

When multiple engines are mandatory, the example policy requires all of them to complete without detection. Any single detection blocks; any single error or incomplete scan fails acceptance even if another engine detected nothing.

Adding multiple engines does not guarantee detecting all malware; it also increases cost, latency, and divergent outcomes. Aggregation rules must be approved by the risk owner.

## 4. Quarantine prior to use

### 4.1. Quarantine is an enforced state

**Quarantine** means the file is not yet allowed through normal usage paths. Simply renaming a folder or adding a status column without checking it at access time is insufficient.

In the example, newly received files must:

- Be stored in a non-public zone.
- Have permissions scoped solely to ingestion, orchestration, and scanning services.
- Never be attached to normal download routes.
- Never undergo preview, OCR, indexing, emailing, or export before meeting corresponding conditions.
- Never be issued direct access URLs capable of bypassing state.

Format classification and minimal metadata extraction may form part of an inspection gate, provided they run in a bounded environment and are treated as processing untrusted content. Never use the label "reading metadata" to bypass parser threat models.

### 4.2. On-access scanning is not necessarily an application gate

On-access scanning can assist host protection, yet its actual mode must be verified. For instance, ClamAV documentation notes default on-access modes may only notify rather than block reads or writes. Thus, having alerts does not prove the application prevented usage. [Source: ClamAV — Scanning](https://docs.clamav.net/manual/Usage/Scanning.html).

Platform requirements must still place the decision gate at file publication and usage. If synchronous scanning on the access path is chosen, measure latency impact and behavior when the scanner is unavailable.

### 4.3. Direct uploads and other ingestion paths

Files going straight to object storage must still enter quarantine. An "upload complete" callback proves only an ingestion step, not a scan verdict.

Imports, legacy APIs, admin tools, email attachments, and copies from external systems must all be included in the ingestion-path inventory. Any exempted path requires explicit justification and scope; never exempt solely because the source sits on an internal network.

## 5. Binding verdicts to exact content

### 5.1. Identifying the scanned object

A scan record should contain at least:

```text
tenant_id
file_id
object_key
object_version or immutable content identifier
content_digest and algorithm
content_length
scan_job_id
scan_generation
engine_version
signature_database_revision
scan_profile_version
policy_version
started_at, completed_at
verdict, completeness, reason
```

Digests help reconcile content but do not replace access controls or prove benignness. The algorithm and computation source must be defined; never trust a client-declared hash directly to bind results to another object.

Verdicts must apply to the exact version the scanner actually read. If a streaming path can truncate mid-flight, verify the scanner received the full content per contract.

### 5.2. Preventing file swaps between check and use

If object A is scanned and the client overwrites the same key with B, A's verdict must not authorize publishing B.

Designs can use version IDs, write-once post-ingestion objects, or verified copies placed in write-controlled zones. In all cases, published metadata and download paths must reference the exact passing content.

Advance state only when file version, scan generation, and policy still match. Late verdicts for an old version must never unlock a new version.

### 5.3. Caching scan verdicts

If reusing verdicts, cache keys must include content identity and context affecting conclusions, such as engine, signature revision, profile, and policy.

Old verdicts do not automatically remain valid when profiles change or stale signature bases fall out of acceptance. Dedicated expirations and invalidation rules are required.

Internal reuse must also never leak that another tenant uploaded the same file. Never return existence info or verdicts outside permission scope just because hashes match.

## 6. Engine, signature database, and completeness

### 6.1. A running engine is not enough

Independently monitor:

- Whether the process or service is healthy.
- Whether it can read files needing scans.
- Which engine and configuration are actually active.
- Which signature database is loaded.
- Whether the loaded revision remains accepted by policy.
- Whether a controlled probe scan runs through and returns accurate verdicts.

For ClamAV, the signature updater and scan engine are separate components requiring proper management. Official documentation describes FreshClam for signature updates; downloading files does not replace evidence that workers loaded the corresponding revision. [Source: Updating Signature Databases](https://docs.clamav.net/manual/Usage/SignatureManagement.html).

Never rely on disk file mtimes as sole proof of freshness. Require revisions, release sources, or trusted metadata plus confirmation of the active loaded base.

### 6.2. Freshness threshold is a risk decision

For example, a policy requires checking update sources at least hourly and permits new publications only when the active revision is within 24 hours of a trusted release timestamp.

This is an illustrative threshold, not an antivirus default or a guarantee that no threats emerge within 24 hours. Products must evaluate impact if no updates exist or update infrastructure fails.

If the threshold is unmet, never convert verdicts into passes. New files can be held pending or new ingestion paused per budget. Policies for already-published files must be decided separately; never implicitly assume all old files must stay open or all must close.

When a revision breaks or spikes false positives, require an evaluation process, controlled rollback, and evidence. Never let operators arbitrarily disable scanning system-wide.

### 6.3. Files that cannot be scanned completely

Cases requiring explicit classification:

| Case | Policy requirement |
| --- | --- |
| Password-protected archive or encrypted document | Do not mark complete if mandatory content was unobserved |
| Unsupported format | Reject or route through a separate approved workflow |
| Exceeded extraction size, entry count, or depth | Mark incomplete, keep blocked |
| Engine skipped oversized portions | Never treat unscanned parts as passing |
| Timeout or out-of-memory | Error or incomplete per adapter; never publish |
| Object unreadable or stream incomplete | Produce no whole-file verdict |
| Detection requiring human review | Remain quarantined until valid decision |

If business needs require encrypted content, create a dedicated flow covering decryption, permissions, secrets, and processing environment. A user saying "this file is safe" does not replace evidence.

## 7. Protecting the scanning system and data

### 7.1. Scanners are untrusted-content processors

Scanners contain parsers for many formats. Limit blast radius if a flaw occurs:

- Run with least privilege inside an isolated execution boundary.
- Read only the job's object; no arbitrary read access across all tenants' files.
- Write only to needed temp areas with quotas and cleanup deadlines.
- No privilege to publish files or modify verdicts outside protocol.
- Restrict outbound worker network access as needed; control update paths separately.
- Never execute uploaded content as business programs.

Behavioral analysis sandboxes, if used, have their own isolation models. Do not equate them with invoking a standard antivirus engine.

Never concatenate user-supplied filenames into shell commands. Pass arguments via safe APIs and handle structured responses. Never grep for `"OK"` in free-form logs as proof of a clean scan.

### 7.2. Securing scanner protocols and callbacks

The application must authenticate result sources and verify which jobs a source is allowed to answer. Protect transport channels, service identities, job correlation, and message bounds.

A scanner listening only on an internal network does not inherently have authentication. For example, ClamAV documentation warns that `clamd`'s TCP socket provides no built-in protection or traffic authentication; architectures using it must add network boundaries or appropriate protection layers. [Source: ClamAV — Scanning](https://docs.clamav.net/manual/Usage/Scanning.html).

Never allow uploaders to supply arbitrary URLs for the scanner to fetch using internal privileges. Jobs should reference service-verified objects rather than turning the scanner into an out-of-scope resource-access proxy.

Stale, duplicate, or wrong-generation callbacks must not overwrite newer decisions. A malware detection must never be cleared simply because a no-detection response arrives later.

### 7.3. External scanning services

Before sending files to a vendor, determine data classification, processing region, access permissions, retention, sample-sharing terms, and deletion mechanisms under organizational policy.

Never send sensitive files or hashes to public services solely because they offer multi-engine scanning. Hashes themselves can be sensitive metadata in certain contexts.

External service usage must be intentionally designed and authorized in the product flow. This lesson does not mandate uploading any user file to external scan services.

## 8. Lifecycle, retries, and availability

### 8.1. Reference state model

```mermaid
stateDiagram-v2
    [*] --> RECEIVING
    RECEIVING --> QUARANTINED: Fully received and version-pinned
    QUARANTINED --> SCAN_PENDING
    SCAN_PENDING --> SCANNING
    SCANNING --> SCANNED_NO_DETECTION: Completed without detection
    SCANNED_NO_DETECTION --> READY: Remaining gates pass
    SCANNING --> REJECTED_MALWARE: Policy detection
    SCANNING --> SCAN_INCOMPLETE: Incompletely inspected
    SCANNING --> SCAN_ERROR: Technical error
    SCAN_ERROR --> SCAN_PENDING: Retry budget remains
    READY --> REVALIDATION_REQUIRED: Re-evaluation requested
    REVALIDATION_REQUIRED --> SCAN_PENDING
```

`SCANNED_NO_DETECTION` does not yet equal `READY`. File type validation, authorization, integrity checks, or other content processing can still fail.

Non-passing states require disposal and data-cleanup paths; the diagram above does not depict the full deletion or evidence-preservation lifecycle.

### 8.2. Never publish without a valid verdict

In the example, if the scanner is unavailable, new files remain quarantined. This does not mean the API must hold connections open indefinitely.

The API can return an accepted-ingestion response with a file ID and checking status. Clients poll via an authorized endpoint. "Uploaded" must be distinguished from "permitted for use."

If queues or quarantine hit budget, stop accepting new uploads under backpressure policy. Never fail open into pass-through mode to drain backlogs.

### 8.3. Finite retries

Retry only eligible technical errors. Unreadable encrypted files or extraction-limit violations rarely improve when re-run against the same engine and configuration.

Each execution attempt and wait window must be bounded, preserving the original job age. If a worker dies, the job may be reassigned, yet only the active generation's verdict may advance state.

Example:

- Max 30 seconds per scan attempt.
- Max three execution attempts total.
- Two base retry backoffs of five seconds and 15 seconds, with jitter within published bounds.
- Max five minutes end-to-end from job intake to final verdict, including waits and retries.
- On timeout, transition to terminal failure or review workflow, still never `READY`.

### 8.4. Bounded queues and storage

For example, max 500 unfinished jobs cluster-wide and max 50 per tenant. Schedulers must enforce fair queuing so one tenant cannot monopolize processing capacity.

Quarantine is capped at five GiB cluster-wide and 500 MiB per tenant in the example profile, counting retained blocked files. Byte limits are independent of job counts: finished jobs can still leave files requiring accounting.

Failing files need retention limits per data classification. For instance, retain at most seven days unless under approved evidence preservation; retention still counts against budgets. Expiration does not equal physical deletion if delete operations fail.

## 9. Sample verifiable requirements

### VS-001 — Scope and quarantine

Every new file from inventoried ingestion paths must enter private quarantine before use. For example, an upload profile accepts up to 10 MiB; scanner configurations must support or explicitly classify the entire product-permitted input domain.

Only files in `READY` state for the exact version may be accessed under business permissions. Downloads, previews, OCR, indexing, emails, and exports must never use unapproved versions.

If a component must read content for inspection prior to `READY`, that component must sit inside the designed untrusted-content processing boundary.

### VS-002 — Verdict conditions

Only `NO_DETECTION_COMPLETE` across all mandatory engines, with accepted profile and revision, permits advancing past the inspection gate.

`MALWARE_DETECTED`, `SCAN_INCOMPLETE`, `SCAN_ERROR`, or missing responses must never map to passing. Adapters must map every response type, error, and content-skip condition of the chosen engine.

Encrypted, corrupted, or unsupported files must carry distinct reason codes for operations and users; never misreport inability to inspect as malware detection.

### VS-003 — Content, version, and state binding

Every verdict binds to tenant, file ID, object version or immutable content, length, trusted digest, scan job, and generation.

When recording verdicts, conditionally verify the file has not been deleted, replaced with a new version, or moved to a different generation. Only the orchestrator has authority to perform corresponding state transitions.

Stale or duplicate responses must not recreate publication rights. A no-detection result from an old job must never overwrite an active detection or revocation decision.

### VS-004 — Freshness and active configuration

Workers report actual engine version, signature database revision, and profile in use. Check update sources at least hourly; the example policy accepts revisions within 24 hours of a trusted release mark for new publication decisions.

If conditions are unmet, hold blocking and alert. Never rely solely on updater exit success or fresh disk timestamps.

Changing engines, profiles, or revisions requires operational and compatibility validation per process. Results from in-flight jobs must be checked against policy at the publication gate.

### VS-005 — Scan limits and completeness

The example profile allows up to 100 MiB decompressed content, 1,000 entries, and container depth three under published counting rules. Measure and align these limits with engine capabilities.

If limits prevent inspecting mandatory content, the verdict is incomplete or blocked per policy, not complete without detection.

Each scan attempt has a 30-second deadline. Worker memory must be capped in capacity profiles, accounting for engine, loaded signatures, and temp data rather than sizing solely from upload size.

### VS-006 — Failures, retries, and reclamation

Apply max three execution attempts and a five-minute end-to-end deadline as described in section 8. Never auto-retry invariant data errors without a new handling mechanism.

Upon timeout or cancellation, stop execution and reclaim job resources within five seconds per chosen isolation mechanism. If a worker must be terminated to meet this target, ensure other jobs recover cleanly without false publication.

Files remain quarantined once retries exhaust. Temp data from each scan attempt must be cleaned within ten minutes; uncleaned leftovers stay budgeted and cleanup errors are tracked.

### VS-007 — Capacity and backpressure

Enforce job and byte caps from section 8 cluster-wide rather than multiplying caps as replicas scale. When budget is exhausted, reject new ingestion or pause producers per published contract.

Under a fixed valid-load profile—for example, one file per second—at least 95% of jobs complete scanning within 60 seconds. Profiles must define file types, sizes, structures, machine specs, and revisions rather than using a tiny text file to represent all content.

Latency targets never authorize moving files to `READY` without verdicts. Reporting must separate complete-no-detection, detection, incomplete, and error outcomes.

### VS-008 — Data, service identity, and audit

Scanners read only objects of assigned authorized jobs; verdicts are accepted only from authoritative identities. Callbacks must match job, generation, and schema.

Never send content or metadata to external services beyond data-policy scope. Never log file contents, secrets, authenticated upload URLs, or unnecessary sensitive data.

Auditing includes service identity, tenant, file ID, version, timestamp, engine version, revision, profile, verdict, and reason under appropriate access permissions. Records must suffice to reconcile served files with inspection evidence.

### VS-009 — Re-evaluation and revocation

When new intelligence demands blocking an identified file set, the orchestrator transitions affected versions to disallow new access and schedules re-evaluation jobs.

In the example architecture, downloads pass through a state- and authorization-checking gate; no public store or direct URL bypasses the gate. Target for blocking new access requests is within 60 seconds of revocation taking effect.

If CDNs or direct-access URLs are added, incorporate TTL, caching, and revocability into the same measurement before maintaining this commitment. Data already downloaded previously cannot be revoked solely by changing server state.

Stale responses must not reopen revoked files. Restoring usage requires a current decision and appropriate evidence.

### VS-010 — False positives and exceptions

Detections can be wrong; users need a way to receive information and request review without bypassing scanning themselves.

Review workflows require authorized personnel, evidence, content scope, and decision expiration. If allowed by exception, explicitly record it as an exception decision rather than rewriting history as "engine detected nothing."

Never whitelist by filename, broad path, or entire tenant just to handle one sample. Modified or replaced files must be re-evaluated under policy.

## 10. Reference architecture and publication logic

```mermaid
flowchart TD
    A[Users and integration sources] --> B[AuthN, AuthZ, file type, and size]
    B --> Q[Private quarantine zone, pinned version]
    Q --> J[Durable job, quota, and scheduler]
    J --> S[Isolated and bounded scanner]
    U[Controlled update source] --> S
    S --> V[Adapter normalizing verdict and completeness]
    V --> G[Policy, version, and generation gate]
    G -->|Pass| P[Remaining checks and READY]
    G -->|Detected| R[Block and quarantine handling]
    G -->|Error or incomplete| E[Keep blocked, retry, or review]
    P --> D[Authorized download and processing]
    G -.-> M[Audit, metrics, and alerts]
    D -.-> M
```

Conceptual logic:

```text
receive_authenticated_scan_result()
validate_result_schema_and_job_scope()
normalize_engine_verdict_and_completeness()

begin_state_transition()
    verify_current_file_version_and_scan_generation()
    verify_engine_profile_and_revision_are_accepted()

    if detection:
        persist_detection_and_block()
    else if complete_no_detection:
        persist_scan_evidence()
        evaluate_all_other_required_gates()
        mark_ready_only_if_all_gates_pass()
    else:
        persist_incomplete_or_error_and_keep_blocked()
commit_state_transition()
```

This describes invariants, not direct implementation code. Job creation and file-state persistence need a durable protocol so no file ends up "received yet never assigned a job." Outbox patterns or equivalent reconciliation mechanisms may be used.

If a job is reassigned, results must be idempotent by job and generation. Download authorization must check current state rather than relying solely on a previously received notification.

## 11. Testing with controlled samples and fault injection

### 11.1. Role of EICAR

EICAR provides a test pattern to verify anti-malware responses without using a real virus. It can verify that the engine is invoked and the blocking flow works. [Source: EICAR Anti-Malware Testfile](https://www.eicar.org/download-anti-malware-testfile/).

Detecting EICAR does not prove capability to recognize all malware or emerging threats. Separate integration-pipeline testing from detection-efficacy evaluation on curated sample sets.

If the file type allowlist blocks the sample before the scanner, that result proves only the type gate works. Scanner integration tests need an authorized test harness in a test environment so the sample actually reaches the engine; never loosen production allowlists just to run a test.

Timeouts, spoofed callbacks, or incomplete results can use mocks and controlled fault injection. Real malware never needs to be introduced into user environments to verify these invariants.

### 11.2. Acceptance matrix

| ID | Requirements | Scenario | Outcome to prove |
| --- | --- | --- | --- |
| T-01 | VS-001 | File in `RECEIVING`, `PENDING`, or `SCANNING`; invoke download, preview, OCR, export | No normal usage path bypasses quarantine |
| T-02 | VS-002 | EICAR sample actually traverses scanner in test environment | Engine detects; file never `READY`; audit and response accurate |
| T-03 | VS-002 | Clean valid file fails another file-type gate | Scan pass never equated with `READY` |
| T-04 | VS-002, VS-005 | Encrypted, broken, unsupported file, or skipped portion | Never assigns complete-no-detection to uninspected content |
| T-05 | VS-003 | Content swapped on same key, new version, or truncated stream | Old verdict never applies to new object or incomplete data |
| T-06 | VS-003, VS-008 | Spoofed, wrong-job, duplicate, or late callback | Only authorized source and current generation change state |
| T-07 | VS-004 | Updater failure, stale revision, worker hasn't loaded new base | Publication gate checks real state, stays blocked when unmet |
| T-08 | VS-005 | Exceeded decompressed bytes, entry count, depth, or memory | Controlled stop; hitting cap never treated as pass |
| T-09 | VS-006 | Engine down, network loss, worker crash, or timeout | Finite retries, resource reclamation, file stays quarantined |
| T-10 | VS-007 | One tenant floods jobs; queue or quarantine full | Backpressure and fair scheduling active; never fails open |
| T-11 | VS-008 | Worker tries reading another object or sending data to disallowed destination | Least privilege and data boundaries enforced |
| T-12 | VS-009 | Revoke a `READY` file; caches or stale requests remain | New access blocked within committed time window |
| T-13 | VS-010 | False-positive review and content change after exception | Exception audited, never implicitly widened or hides history |
| T-14 | VS-003, VS-006 | Restore or job replay after incident | Version bindings intact; old decisions never resurrected |

Observe actual access permissions, object versions, states, jobs, resources, and audits. A UI banner claiming "virus blocked" does not prove direct download URLs stopped working.

Acceptance records retain configurations, engine, revision, profile, test datasets, timings, injected faults, raw verdicts, and normalized verdicts. Sensitive data must be masked or replaced with appropriate fixtures; never log full samples.

## 12. Common mistakes and long-term operations

| Insufficient practice | Consequence | What to clarify |
| --- | --- | --- |
| Scanning after allowing download | File may already have spread | Quarantine and access gate prior to use |
| Treating timeout as clean | System failures open check bypasses | Distinct error outcomes, stay blocked |
| No detection means complete scan | Content may have been skipped | Completeness checks and limit warnings |
| Trusting name or MIME to skip scan | Client-declared data untrusted | Appropriate policies and content checks |
| Only installing antivirus on host | Notify mode may fail to block app | Test actual publication paths |
| Scanning one version, serving another | Evidence unbound to content | Immutable identifiers and conditional transitions |
| Monitoring only process liveness | Revision or read rights may be broken | Monitor real scan capability and loaded revision |
| Sending all files to public services | May leak content and metadata | Data classification and vendor-usage rights |
| Deleting all detected files immediately | May lose evidence or mishandle false positives | Quarantine, retention, and approval policies |
| Skipping scans under high backlog | High load becomes a bypass | Quotas, backpressure, and verified scaling |

At analysis, identify who can receive, open, or process files and the impact if dangerous content passes through. Choose supported file types and residual risks accepted by the business.

At design, establish quarantine, version identifiers, verdict models, publication gates, and behavior when results are absent. Allocate budgets for scanners, queues, temporary data, and evidence.

At implementation, manage engines, profiles, and updates with versions; separate scanner privileges from publication rights. Verify actual configurations rather than merely checking software installation.

At testing, tie requirements to controlled samples, version mismatches, spoofed results, uninspectable content, and infrastructure failures. Test every file consumer and access paths outside the application.

At operations, monitor detection rates, incomplete rates, errors, revision freshness, queue age, false positives, and cleanup errors. When new intelligence arrives, re-evaluate the exact affected file set and revoke per policy.

A verifiable virus scanning requirement must connect **risk → file and ingestion scope → quarantine → complete scan with accepted version → verdict on exact content → publication gate → evidence of blocking, errors, and recovery**. Through this linkage, malware scanning becomes an operable and verifiable control in the file lifecycle.
