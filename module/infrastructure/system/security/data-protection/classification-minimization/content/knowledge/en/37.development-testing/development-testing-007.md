# Debug dump control

## 1. Opening scenario: fixing a bug quickly, yet the dump contains all learner data

A learning platform running Spring Boot encounters an `OutOfMemoryError` in the assessment processing service. To investigate, the operations team enables heap dumps on JVM out-of-memory and simultaneously activates SQL debugging and request/response body capture on the submission endpoint. The `heapdump.hprof` file and logs are pushed to a shared bucket for engineers to download and analyze.

The performance defect may get fixed, yet the investigation process has introduced new risks:

- A heap dump can contain Java objects resident in the heap: learner profiles, grades, submission contents, tokens, caches, and connection strings.
- SQL bind-parameter logs can record `learner_ref`, emails, search criteria, or raw inputs; enabling `show_sql` does not necessarily expose bind values, whereas verbose loggers may do so.
- Captured HTTP bodies can include verification IDs, exam answers, support notes, and contact details.
- A `pg_dump` created to “reproduce locally” can copy nearly all production data, including fields unrelated to the bug.
- The debug bucket lacks automatic retention; artifacts remain in local downloads, CI logs, tickets, backups, and file-sharing links.
- An engineer authorized to fix code is not automatically authorized to read all personal data present in dumps.

**Debug dump control** is the system of policies and technical controls governing the creation, contents, storage location, access permissions, sharing, retention window, and disposal of **diagnostic artifacts** containing real or potentially sensitive data. The objective is to support root-cause investigation with the minimum necessary information, rather than turning every debugging session into an ungoverned data copy.

This lesson belongs to the **Development and testing** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module addresses data classification and minimization across inventory, labeling, processing purpose, sharing, masking, collection limitation, retention, deletion, and protection of logs, copies, and test data throughout the lifecycle. Accordingly, debug dumps must have **purpose, classification, access control, lifecycle, lineage, verifiable deletion, and evidence** just like other data stores; a “temporary for debugging” label does not make them safe.

### Learning objectives

After studying this lesson, you will be able to:

1. Distinguish structured logs, exception stack traces, heap/core dumps, thread dumps, JFR profiles, SQL/database dumps, HTTP/PCAP captures, broker messages, and test artifacts.
2. Classify sensitivity based on **what content may appear**, not on `.log` or `.hprof` file extensions or a `debug` folder name.
3. Design a decision tree: **no capture → safe diagnostic metrics → bounded metadata → synthetic reproduction → scoped artifact → emergency restricted dump**.
4. Establish preconditions on authority, purpose, scope, ticket, time window, retention, permissions, and environment prior to capture.
5. Understand how to minimize data exposure across Spring Boot/JVM, HTTP clients, PostgreSQL, messaging, APM, CI, and test frameworks.
6. Protect dumps via least-privilege access, encryption, isolated storage, JIT access, auditing, expiration, and safe sharing.
7. Evaluate risks of redaction, tokenization, sampling, profiling, and the limitations of binary heap dump sanitization.
8. Coordinate incident response, backups/restores, external vendors, and legal holds when sensitive dumps exist.
9. Build test matrices, metrics, playbooks, and checklists to evaluate whether **controls actually work**.

## 2. What is a debug dump? Scope broader than a single log file

### 2.1. Purpose-based definition

A diagnostic artifact is recorded information intended to understand failures, runtime behavior, performance, system state, or reproduce a scenario. It can be aggregated metadata, excerpts, or a massive copy of memory, a database, or network traffic.

Not every diagnostic artifact is a full “dump”; this lesson uses **debug dump control** broadly to govern both the capture action and all resulting copies/surfaces.

### 2.2. Common artifact types

| Type | Example | Data that may appear |
| --- | --- | --- |
| Structured application log | `RequestRef`, status, `errorCode` | IDs, actor context if over-logged |
| Exception/stack trace | Java exception, service stack | URLs, field values in messages, source paths |
| Heap dump | JVM `.hprof` | Objects, strings, tokens, sessions, PII, buffers |
| Thread dump | Thread stacks/states | Method names, thread names, sometimes context/labels; typically does not dump all locals |
| JFR/profiler | Java Flight Recorder, CPU/allocation traces | Runtime events, class/method names, thread info; depending on events/settings may add sensitive data |
| Core dump | OS process memory | Process memory, secrets, PII |
| Database dump | PostgreSQL `pg_dump`/snapshot | Table rows, schema, secrets, historical records |
| Query/plan trace | SQL text, EXPLAIN | Literals, bind values if captured, schema, timings |
| HTTP capture | HAR, proxy request/response | Headers, cookies, tokens, body, URLs |
| Network capture | PCAP/traffic mirror | Metadata; cleartext content if present, decrypted captures when captured at a privileged point |
| Message dump | Kafka/AMQP event replay | Full payloads, headers, keys, DLQ copies |
| File attachment | PDF, XLSX, screenshot, video | PII, hidden metadata/text, document refs |
| Test/CI artifact | JUnit XML, failed assertion snapshot | Expected/actual payloads, environment, secrets |
| Kubernetes diagnostics | Pod logs, events, manifests | Env values, pod labels, command args, container traces |
| APM/observability capture | Traces, session replay, profiling | Parameters, user actions, custom attributes |

The sensitivity of each type depends on configuration, source, timing, and effective access rights. For example, a **thread dump** usually captures call stacks and thread states rather than dumping the entire heap; a **heap/core dump** has a substantially broader raw memory scope.

### 2.3. A debug dump is not a freely shareable data product

An engineer authorized to operate an application is not automatically authorized to download learner data inside heap/DB dumps. Every dump is a **derived data asset** requiring its own purpose and access control—even when it holds data encrypted in the DB that was decrypted into plaintext at runtime.

### 2.4. Collection limits and inference limits

An artifact without learner names can still contain stable IDs, event timestamps, behavioral sequences, or model outputs. Combined with another database or telemetry source, they can become linkable. Conversely, an aggregated error count carries less information yet still requires checking small-group inference if published broadly.

### 2.5. Debugging across development, staging, and production

Development should use synthetic data; staging containing a production clone retains source sensitivity unless evaluated transformation occurred. Production diagnostics require stricter boundaries—especially heap/core dumps, full SQL parameter logs, request bodies, and vendor shares.

### 2.6. Do not equate “temporary” with “short-lived”

A file in `/tmp` may be backed up, uploaded to a ticket, or retained across container restarts depending on configuration. An object prefixed `tmp/` in a bucket does not automatically have a TTL. **Retention must be enforced and verified**, never inferred from a path.

## 3. Threat model of the debugging process

### 3.1. Actors and boundaries

```mermaid
flowchart LR
    SRC["Runtime / database / network"]
    TRIG["Capture trigger"]
    TMP[("Local scratch / pod volume")]
    STORE[("Restricted diagnostic vault")]
    ENG["Authorized investigator"]
    TICKET["Issue / chat / ticket"]
    VEND["External support vendor"]
    BACK[("Backup / archive")]
    SRC --> TRIG --> TMP --> STORE --> ENG
    STORE -. "Risky copy" .-> TICKET
    STORE -. "Approval required" .-> VEND
    STORE --> BACK
```

Dashed arrows represent copy paths that require restriction/control, not default approved workflows.

### 3.2. Primary risks

| Risk | Example |
| --- | --- |
| Overcollection | Heap-dumping the entire app to inspect one counter |
| Unauthorized access | Debug bucket open to all developers |
| Secondary use | Dump reused as a test fixture or to train AI |
| Vendor transfer | Uploading a dump to an out-of-scope support portal |
| Long retention | Files lingering for months without an owner |
| Secret exposure | API/refresh tokens present in memory/HTTP captures |
| Cross-tenant leakage | Shared-service dump containing data from multiple tenants |
| Uncontrolled replication | Logs, APM, tickets, local downloads, backups |
| Inaccurate redaction | Regex strips email while leaving nested JSON/secrets |
| Incident evidence destruction | Recklessly deleting artifacts under valid legal hold |
| False assurance | “Redacted” flag not backed by actual byte checks |
| Availability impact | Heap dump stalls process/fills disk under production resource pressure |

### 3.3. An incident can originate from an incident-remediation tool

If a debugging team takes a PostgreSQL snapshot and copies it onto an unencrypted laptop, the system gains an unmanaged endpoint. At that point the issue is no longer just a code bug; it is a **data protection incident caused by troubleshooting**.

### 3.4. Sensitive content goes beyond PII

Secrets/credentials, infrastructure configurations, security policies, proprietary code/algorithms, model prompts, contract pricing, exploit evidence, or business logic may reside in a dump. Never set `PUBLIC` merely because a PII detector found no emails.

### 3.5. Trust boundaries

Boundaries requiring review:

1. From process memory/database to local file.
2. From file to object storage.
3. From storage to analysis tool/laptop.
4. From investigator to ticket/email/chat.
5. From internal system to support vendor.
6. From original artifact to backups, indexes, thumbnails, and logs.

Each boundary has its own owner, classification, authorization, encryption, retention, and audit. TLS on one boundary does not make a transfer valid for every recipient.

### 3.6. Forensic context and privacy

When an investigation involves signs of intrusion, preservation/chain-of-custody may require retaining sensitive evidence. Do not arbitrarily delete held evidence in the name of minimization, yet also do not collect “everything in the system” when a subset suffices. Security/legal/privacy owners define preservation and scope under applicable policy/law.

## 4. Core principle: minimum diagnostic data

### 4.1. Never start with a full dump

Escalation sequence by intrusiveness:

```mermaid
flowchart TD
    Q{"Can the defect be observed via metrics?"}
    M["Safe metrics / error codes"]
    T["Scoped traces / bounded structured logs"]
    S["Synthetic reproduction / test fixture"]
    P["Targeted profile / selective sanitized sample"]
    F["Restricted full artifact with approval"]
    V["Verify outcome + delete/retain per policy"]
    Q -->|"Yes"| M --> V
    Q -->|"No"| T
    T --> S
    S --> P
    P -->|"Still insufficient; high-value reason"| F --> V
    P -->|"Sufficient"| V
```

This is a decision sequence, not a mandate to execute every step when an earlier conclusion is clear. For severe outages and safety/availability needs, a full capture may be approved directly via an emergency process, while still requiring scope and evidence.

### 4.2. Five pre-capture questions

1. **Purpose:** Which hypothesis must be proven?
2. **Granularity:** Are raw bytes needed, or do metrics, stack summaries, object histograms, or a synthetic request suffice?
3. **Scope:** Which service/pod/tenant/case/time window?
4. **Recipient:** Who is authorized to investigate and view that sensitivity level?
5. **Lifecycle:** Where is it stored, for how long, when is it deleted, and who verifies?

### 4.3. Purpose limitation

A dump approved to investigate `INCIDENT-TEST-017` is not authorized by default for building ML datasets, product testing, or partner sharing. Secondary use requires evaluating a new purpose/authorization.

### 4.4. No-default full body logging

In production, do not log `requestBody`, `responseBody`, raw SQL bind values, JWTs, cookies, browser session replays, or full message payloads by default. Enable capture intentionally when needed, with a kill switch and audit.

### 4.5. Scope must never be client-declared

`X-Debug: true` or `?dumpFull=true` from the Internet must never enable raw capture. Debug authorization comes from trusted operator workflows/configs/policies, never untrusted request headers.

### 4.6. Troubleshooting outcomes are bounded conclusions

If an object histogram and safe metrics pinpoint a cache memory leak, there is no need for a dump holding thousands of user profiles. If a full heap is still required, document **why alternatives were insufficient** so reviewers can evaluate necessity.

### 4.7. Quality/utility also matters

Masking every ID before reproducing a race condition can eliminate the trigger causing the bug. Build **synthetic fixtures preserving structure/collision/race patterns**, or use restricted compute with approved data instead of exporting raw production wholesale.

## 5. Classifying diagnostic artifacts and default handling

### 5.1. Illustrative taxonomy

| Level | Meaning in debugging | Typical action |
| --- | --- | --- |
| `PUBLIC_APPROVED` | Docs/metrics approved for public release | Publish exact approved representation |
| `INTERNAL` | Technical metadata evaluated as free of sensitive data | Access scoped to operations group |
| `CONFIDENTIAL` | Linkable personal/business info or detailed traces | Case-scoped read, restricted exports |
| `RESTRICTED` | Full heap/core/DB dumps, secrets, identity docs, unfiltered payload captures | Strong isolation, JIT, explicit approval, short retention |
| `UNKNOWN` | Unassessed or uninspectable | Conservative treatment, no external sharing |

These labels are illustrative module policy examples, not universal legal standards. For **full heap/core/database dumps**, start at `RESTRICTED`/`UNKNOWN` conservatively until evidence narrows scope or reduces data.

### 5.2. Labels do not replace controls

`dump.classification=RESTRICTED` in metadata does not enforce ACLs, encryption, retention, or external sharing rules on its own. Enforcement must bind to storage policies, capture workflows, and effective permissions.

### 5.3. Classification by source, structure, and content

`thread_dump.txt` may contain only thread names/stacks; however, an application-assigned thread name like `user-email-worker` can expose PII. `heap.hprof` can contain passwords, raw HTTP buffers, SQL rows, and model context. Assess **potential data contents** and inspectable actual contents, never relying on file extensions.

### 5.4. Labels by purpose/recipient

An artifact with sanitized aggregate counters may be approved for internal engineering; the same figures paired with a rare tenant ID/case key may require `CONFIDENTIAL`. Even a “masked” copy sent to a vendor requires transfer-purpose and contract review.

### 5.5. Unknown is not clean

If a binary/core format, encrypted archive, protected packet capture, or unfamiliar format cannot be parsed, the right status is `UNINSPECTABLE/REVIEW_REQUIRED`. Never downgrade a label because a scanner matched no patterns.

### 5.6. Data lineage for dumps

Metadata should link the artifact to its source service/version/environment/time/capture method, tenant/incident scope, classification, owner, retention, derivative copies, and access events. That metadata itself can be sensitive, so protect the catalog.

## 6. Decision matrix: which diagnostic type is actually needed?

### 6.1. Incident-based selection examples

| Symptom | Low-data first step | When to escalate | Avoid |
| --- | --- | --- | --- |
| Sporadic HTTP 500 | Error code, `requestRef`, stack summary | Scoped synthetic/case trace if root cause unclear | Full bodies of every request |
| Slow query | Timings, query template, literal-free execution plan | Controlled restricted query sample when needed | Logging all bind values |
| JVM OOM | Heap usage, GC metrics, class histogram | Approved full heap dump | Auto-public `.hprof` |
| Deadlock | Thread states/stacks, lock metrics | Scoped JVM diagnostics | Immediate full heap before needed |
| Broker retry loop | `EventId`/`schemaRef`/`reasonCode` | Protected failing event candidate | Raw DLQ in public tickets |
| Wrong score calculation | Synthetic attempts, business rule traces | Approved scoped real-case investigation | Full database clone |
| Browser UI bug | Synthetic HAR, request/status metadata | Redacted HAR with reviewer | HAR containing cookies/access tokens |
| Network timeout | Connection metrics/timings | Authorized time-bounded packet capture | Long-term full traffic mirroring |
| Test flake | Synthetic seed, retry count, thread scheduling | Targeted test trace | Dumping production secrets into CI |

### 6.2. Escalation criteria

Escalate only when:

- A defect hypothesis cannot be tested with safer telemetry.
- Evidence is bounded by service, time, actor, or case as appropriate.
- The owner holds authority and the investigator has a need to know.
- Capture impact/availability has been assessed.
- Storage/copy lifecycle, expiry, and audit are in place.

Never turn “hard to investigate” into a standing right to take unrestricted dumps anytime.

### 6.3. When a full dump request is denied

Propose alternatives:

1. Object histograms/GC metrics prior to a heap dump.
2. Stack traces stripped of raw values.
3. Reproduction using synthetic datasets with edge cases.
4. Restricted sampling/time windows.
5. An analyst running queries inside a protected environment and exporting only findings.
6. Escalating to an incident approver if exceptional grounds exist.

### 6.4. Evidence must match the investigative question

Saying “captured all of production because of an NPE” fails to establish necessity. Saying “Need to identify the class holding 90% retained heap after GC; already ran a histogram which cannot distinguish references; requesting one heap dump of the selected instance within a 5-minute incident window” is far more concrete. These percentages/durations are illustrative, not universal thresholds.

## 7. Pre-capture authorization and approval

### 7.1. Who approves?

A workflow should define:

- **Incident owner/on-call:** defines the failure/goal/urgency.
- **Data owner/steward:** evaluates data likely to be captured.
- **Security/privacy reviewer:** determines classification, access, external transfer, and retention.
- **Platform operator:** executes capture safely with impact controls.
- **Investigator:** reads within granted scope; does not share broadly.
- **Legal/compliance:** legal holds/notifications when genuinely applicable.

Smaller organizations may combine roles, yet high-risk dumps still require an independent check or compensating controls.

### 7.2. Pre-capture contract

```yaml
debug_capture_request:
  case_ref: INC-TEST-017
  source_service_ref: learning-assessment-service
  environment: production
  capture_type: JVM_HEAP_DUMP
  question_to_answer: "Determine cache retention root cause"
  alternatives_tried:
    - GC_METRICS
    - OBJECT_HISTOGRAM
    - SYNTHETIC_REPRODUCTION
  scope:
    instance_ref: APPROVED-POD-TEST-017
    time_window_ref: INCIDENT-WINDOW-TEST-017
  expected_classification: RESTRICTED
  capture_authority_ref: PRIVILEGED-CAPTURE-REVIEW-017
  allowed_investigator_group_ref: JIT-MEMORY-DEBUG-TEAM
  storage_policy_ref: RESTRICTED-DIAGNOSTIC-VAULT-v2
  retention_policy_ref: INCIDENT-DUMP-SHORT-LIVED
  external_transfer: DENIED_BY_DEFAULT
  review_state: PENDING_APPROVAL
```

This is an example structure; it does not certify an approved dump. Never write raw user identifiers inside `question_to_answer` or `case_ref`.

### 7.3. JIT/TTL access

Grant investigators access solely to the scoped asset/case for a valid duration. Never hard-code credentials in scripts/tickets; access logs must not record tokens. When TTL expires, revoke permissions—not just the link while storage ACLs remain open.

### 7.4. Emergency break-glass

Critical incidents may require capture before standard approval. The process must define valid triggers, named actors, bounded scope, immutable audit, retrospective review, auto-expiry, and handling of over-capture. **Break-glass never suspends retention or subject rights**.

### 7.5. Never trust headers or self-reported roles

An Internet request carrying `X-Debug-Approved:true` is not authority. Operator identity, workload role, and policy must be verified server-side; capture endpoints must never be exposed publicly.

### 7.6. Approve the exact dump type

Permission to view metrics does not grant permission to create a heap dump. Permission for limited SQL queries does not authorize a full database `pg_dump`. Permissions must be explicit regarding capture type, target instance, scope, time, and destination.

### 7.7. Segregation of duties

The requester of a capture should not unilaterally approve it, upload externally, and delete evidence when risk is high. Workflows may require two-person review or protected automation approvals; permission/retention changes must be auditable and traceable.

### 7.8. Pre-capture viability check

Dumping can consume CPU/IO/disk, pause the JVM, or affect SLOs depending on tool, mode, and size. Check free disk, capacity, safe destination, rate, pod evictions/restarts, and rollback before enabling—not privacy alone.

## 8. Storage and transport for sensitive dumps

### 8.1. Secure diagnostic vault

Default design:

- Dedicated restricted bucket/volume, never public by default.
- Encryption at rest with key governance; TLS in transit.
- Case/role-based IAM, short-lived credentials, and no shared admin accounts.
- Object inventory tracking origin/type/classification/owner/retention/expiry.
- Read/download/share auditing, with alerts on bulk access and policy changes.
- Enforced TTL/lifecycle/hold policies with verification.
- No copying to unapproved workstations, public issue trackers, or chat.

### 8.2. Path naming

Never use `/dumps/student-email@example.test/heap.hprof`. Use opaque case/artifact references such as `INC-TEST-017/ARTIFACT-042`, avoiding personal IDs in object names, temp paths, filenames, and download links.

### 8.3. Secure upload

If capture creates a file on container local disk, transfer via an approved service identity/destination over an encrypted channel, verifying expected size/digest and destination ACL. Ensure temp files never sit under a web server static root or shared volume; delete the local copy per policy after upload/verification.

### 8.4. Object digests are not proof of cleanliness

A content hash checks integrity/version, not whether a dump is free of PII or authorized. For highly sensitive files, also avoid using the digest as a public lookup key if it facilitates linkage.

### 8.5. Signed URLs

A signed URL can act as a bearer capability—anyone holding the link can download within its TTL/scope. Never log full query signatures, and never share in public tickets/chat. Bound TTL, HTTP method/IP/range where supported, revoke/rotate capabilities, and verify access logs; revoking a link does not delete offline copies.

### 8.6. Analyst workstation

If a restricted copy must be downloaded, use a managed encrypted workstation/secure analysis enclave with disk cleanup, clipboard/screenshot/export controls, and appropriate endpoint monitoring. Do not assume personal laptops meet standards, nor assume a secure enclave prevents all exfiltration.

### 8.7. External vendor transfer

Assess purpose/contract, region, storage, retention/training/secondary use, security controls, transfer approval, recipient identity, disposal/attestation, and minimized excerpt alternatives. Never send raw heap/database dumps to a vendor merely because they have a support portal.

### 8.8. Backups and replication

A restricted dump vault may have cross-region replication, immutable backups, object versions, or disaster recovery copies. Retention/deletion verification must reflect each actual copy; a logical 404 after deleting the primary file does not prove all copies were purged.

## 9. Retention, deletion, and artifact state machine

### 9.1. Clear lifecycle

```mermaid
flowchart TD
    REQ["CAPTURE_REQUESTED"]
    APP{"Approval / break-glass?"}
    CAP["CAPTURING"]
    UP["RESTRICTED_UPLOADED"]
    V["CONTENT / METADATA VERIFIED"]
    USE["AUTHORIZED_ANALYSIS"]
    EX{"Hold / retention?"}
    RET["RESTRICTED_RETAINED_UNTIL_REVIEW"]
    DEL["DELETION_REQUESTED"]
    CHECK["TARGET_POSTCONDITION_VERIFIED"]
    DONE["CLOSED_WITH_EVIDENCE"]
    REQ --> APP
    APP -->|"Allowed"| CAP --> UP --> V --> USE --> EX
    APP -->|"Denied"| DONE
    EX -->|"Active hold"| RET --> EX
    EX -->|"Expired"| DEL --> CHECK --> DONE
```

Do not conflate “operator clicked Delete” with `TARGET_POSTCONDITION_VERIFIED`. Evaluate restrictions/holds prior to deletion, ensuring necessary evidence remains preserved under authority.

### 9.2. TTL is not a single universal number

Heap/core dumps, minimal sanitized traces, legal forensic evidence, and aggregate metrics carry different retention periods. Authorized owners choose based on legal/purpose/risk/operational constraints; never apply an arbitrary day count as a universal rule.

### 9.3. Deletion per target

Account for:

- Local capture scratch.
- Primary restricted vault.
- Artifact replicas/object versions.
- Backups/snapshots.
- Workstation downloads.
- SIEM/APM/incident tickets.
- Vendor copies/contract status.

Not every system supports immediate purging; accurately report `REVOKED`, `LOGICALLY_ABSENT`, `PURGE_CONFIRMED`, `WAITING_RETENTION_EXPIRY`, or `UNKNOWN_OUTSIDE_COPY`.

### 9.4. Legal holds

An incident may require preserving a dump as evidence. A hold needs authority, purpose, scope, owner, review cadence, and restricted access. Do not use a hold as permission for unrelated debugging or indefinite retention without grounds.

### 9.5. Restore/runbook

A backup restore can resurrect a previously deleted dump or expose data in an environment lacking proper IAM. Restore into an isolated zone, apply the authoritative deletion/hold ledger, reconcile objects/access before users see anything, and verify.

### 9.6. Disposal evidence

```json
{
  "eventType": "DEBUG_ARTIFACT_DISPOSITION",
  "artifactRef": "ARTIFACT-TEST-042",
  "caseRef": "INC-TEST-017",
  "targetRef": "RESTRICTED-VAULT-v2",
  "disposition": "DELETE_REQUESTED",
  "verificationState": "PENDING",
  "holdState": "NONE_KNOWN_IN_SCOPE",
  "rawDumpBytesLogged": false
}
```

Do not set `verificationState=COMPLETE` until target/scope postconditions are verified. If backups/vendor copies remain unchecked, state so explicitly.

### 9.7. Retention clock

Define when TTL starts: capture, upload/analysis completion, case closure, or legal hold release. Avoid ambiguous `created_at` when artifacts undergo multiple uploads/versions; use an appropriate policy/clock source.

### 9.8. Immutable audit vs dump deletion

Minimal event metadata may be kept after dump deletion per compliance obligations, but never use an immutable audit sink to store full raw contents. Classify audit refs/case metadata and apply separate retention.

## 10. JVM heap dumps: risks and controls

### 10.1. What is a heap dump?

A heap dump records a snapshot of the Java heap with objects/references at a point in time or per capture mechanism. It helps investigate leaks/retained objects. Because Java strings, buffers, caches, HTTP payloads, authentication state, and sensitive DTOs can live in the heap, dumps generally **lack business-level field security boundaries**.

### 10.2. What does a heap dump contain?

It may contain:

- Emails/phones/learner IDs/grades in entities/DTOs/caches.
- OAuth/JWT/session credentials or decrypted tokens, depending on lifecycle.
- JDBC connection strings/driver objects.
- Raw or parsed HTTP request bodies.
- Exception messages, prompt/model inputs, vector metadata.
- Data from multiple tenants sharing the process.

Do not assert that every secret type is always present at snapshot time; risk depends on the application and timing. However, **you cannot conclude a heap is safe merely because it is encrypted on disk** if dump viewers can access/analyze it.

### 10.3. Auto-enabling on OOM has trade-offs

The JVM supports flags like `-XX:+HeapDumpOnOutOfMemoryError` and `-XX:HeapDumpPath` on compatible JVM versions. Enabling them in production can produce huge files, exhaust disk, and capture sensitive objects. Before enabling, ensure a protected destination, storage capacity, owner, retention, and alerts/cleanup; never enable globally across environments unreviewed.

### 10.4. A dump flag alone does not prove capture occurred

JVM options might not take effect in the actual container, the path may not be writable, or the dump may fail mid-write due to disk space. When an incident needs evidence, verify artifact existence/hash/permissions; never claim a dump was saved solely from a flag.

### 10.5. Lower-data alternatives

Before taking a full heap, consider:

- Heap-used/old-gen occupancy/GC pause metrics.
- Class/object histograms.
- Bounded allocation-rate profiles/JFR event sets.
- Cache sizes/eviction counters.
- Synthetic reproduction with concurrency.

These tools still carry their own overhead/content; inspect actual configs and purpose.

### 10.6. Do not trust “regex-redacting a heap file”

HPROF is a binary format containing an object graph, offsets, and metadata; finding and replacing a few email strings can corrupt the format, miss nested/encoded secrets, or fail to remove references. When sharing is needed, prefer **deriving bounded sanitized findings** (object class counts, allocation patterns, selected safe stack summaries) inside restricted analysis—never export a regex-replaced full HPROF and declare it clean.

### 10.7. Capture process/container isolation

If a service shares multiple tenants, a heap dump contains cross-tenant data. Approval for tenant A does not authorize dumping tenant B's heap. You may need isolated reproduction/instances, synthetic data, or broader scope review before capture. Never rely on a tenant header to filter heap contents after capture.

### 10.8. Operational safety

Heap dumps can trigger pauses, spike CPU/IO/disk pressure, or cause pod evictions depending on tool/mode. Test operational behavior and enforce circuit breakers/kill switches, storage quotas, and rollbacks; avoid continuous dumps triggered by repeated OOMs across instances.

## 11. Thread dumps, Java Flight Recorder, and profiling

### 11.1. Thread dumps contain less data than heap dumps, yet are not public

A thread dump typically shows threads, states, stacks, locks, and monitor/deadlock details. It **does not dump every object and local variable value by default** like a heap dump; however:

- Application-assigned thread names can contain user/tenant IDs.
- Stack traces reveal class/method names and internal flows.
- Diagnostic metadata may include case-related identifiers.
- Captured artifacts may attach environment/process metadata.

Classification therefore depends on content/configuration; never label PUBLIC just because “it's only stacks.”

### 11.2. Thread-name hygiene

Anti-pattern:

```java
// Avoid embedding email/case content into thread names.
Thread.currentThread().setName(
        "send-email-for-" + learnerEmail);
```

Thread names can appear in thread dumps, profilers, and loggers. Use generic names such as `notification-worker-07`, while per-request correlation stays in a protected structured context with policy/TTL. Never put stable subject IDs in thread names merely for debugging.

### 11.3. JFR captures multiple event types

Java Flight Recorder (JFR) can collect performance, allocations, GC, threads, I/O, and other events depending on JVM/settings. JFR generally captures less raw heap than a full heap dump, yet **carries no blanket guarantee against sensitive data**; application-defined events, event names, stack traces, and metadata require review.

### 11.4. Custom JFR events

Risky custom event recording example:

```java
// Illustrative anti-pattern: never capture PII inside a profiling event.
@jdk.jfr.Name("learning.AssessmentIssue")
public class UnsafeAssessmentEvent extends jdk.jfr.Event {
    public String learnerEmail;
    public String fullRequestJson;
}
```

Committing these fields embeds PII/response data into the JFR artifact. Record safe categories, operation types, latency, and opaque `caseRef` per policy—never full payloads. The class name `UnsafeAssessmentEvent` and snippet are illustrative only; do not run in production.

### 11.5. Production profiling

Define time windows, event selection, sampling limits, overhead impact, and capture targets. Never leave continuous high-detail profiling/recording running without defined retention. Container/VM images, agent configs, and APM vendors can alter capture behavior.

### 11.6. Public diagnostic endpoints

An endpoint exposing thread info/profiles to the Internet can leak architecture and metadata even without user PII. Restrict access via management networks/authn/authz and minimal exposure. Never let “enable profiler” mean an unauthenticated actuator endpoint.

### 11.7. Analysis outputs

Instead of distributing full JFR files or thread dumps to every team, export:

- Hot method class groups.
- Stalled thread counts.
- Lock contention summaries.
- Allocation rates.
- Evidence refs pointing to the protected raw artifact.

Conclusions must state scope/time/capture settings—never imply profiling proves everything about historical behavior.

### 11.8. Test with synthetic data

Put a fake email in a thread name/custom JFR event within an integration fixture, verify whether capture contains the canary and whether the system **blocks external release**. Then fix instrumentation not to record raw values and re-test; never use real data to test leakage.

## 12. Core dumps and OS/container diagnostics

### 12.1. Core dumps can contain process memory

An OS-level core dump can include memory mappings and process contents depending on OS/config. It may contain decrypted TLS session data, secrets, PII, raw buffers, and database client state. Thus it must usually be treated as `RESTRICTED` under the threat model, even when generated solely to investigate a native crash.

### 12.2. Trigger sources

OS crash handlers/settings, container runtimes, debuggers, or support tooling can generate core files. Inspect actual OS/container/image lifecycles; never assume managed JVM memory eliminates core dump risk.

### 12.3. A pod restart does not guarantee file deletion

Dumps may land on mounted persistent volumes, host paths, node crash directories, or upload sidecars. Audit volumes, container security contexts, filesystem permissions, collection agents, orchestration policies, and node rotation.

### 12.4. Capture capabilities intentionally restricted

To reduce exposure, production platforms may disable automatic core dumps or allow them only under approved break-glass. Decisions must weigh incident forensics against availability; do not disable organizational forensic protections without policy approval.

### 12.5. Resources and performance

Large core files can fill disks and disrupt nodes/clusters; enforce quotas, destinations, alerts, and TTLs. Having capture permission does not ensure the service stays healthy when triggered.

### 12.6. Process command line and environment

Diagnostics can expose JVM arguments, environment variables, system properties, mount paths, and service endpoints. Avoid secrets in command-line arguments; avoid dumping env or `printenv` into tickets/CI. Even when secrets are passed via env vars, they can still surface in core/heap/misc reports.

### 12.7. Linux capabilities/permissions

Host process introspection may require elevated privileges (`ptrace`/debug/privileged containers), creating risk of reading other processes. Never grant cluster-wide capabilities for routine debugging; use approved, scoped tooling with auditing.

### 12.8. Secure investigation

A native crash may require vendor analysis. Prefer controlled symbolized stacks/minidumps when sufficient; if a full core dump is mandatory, transfer over a protected channel with approval, region/contract/retention, and evidence. Never call a binary minidump “anonymized.”

## 13. Spring Boot logging: keeping data inside boundaries

### 13.1. Structured metadata beats object dumps

Anti-pattern:

```java
log.error("Failed to save learner={}", learnerEntity, exception);
log.debug("payload={}", requestBody);
log.info("Authorization header={}", authorizationHeader);
```

These calls can write PII, nested fields, credentials, or raw messages. Logs typically have broader recipients, indexes, retention, and exports than databases.

### 13.2. Safe diagnostic event

```java
log.error(
    "assessment.persistence.failed requestRef={} operation={} reason={}",
    safeRequestRef,
    "SUBMIT_ASSESSMENT",
    "DB_WRITE_TIMEOUT");
```

Log a fake/opaque `requestRef`, operation, safe reason code, timestamp, service version, and outcome. Emails, grades, or serialized entities are unnecessary to diagnose a timeout. When stack traces are genuinely needed, capture per exception policy and inspect messages/causes.

### 13.3. Do not let DTO `toString()` leak

Java records have default `toString()` methods printing all components, and Lombok `@Data` can also generate `toString` containing every field. Logging `requestDto` can print raw PII. Never rely on a class name like `SafeRequest`; use safe logging wrappers or explicit field allowlists.

### 13.4. Parameter binding logs

Hibernate/ORMs have loggers for SQL statements and, depending on version/category, JDBC bind values. Logging SQL text differs from logging bind values; `show_sql` does not necessarily print parameter values. When enabling TRACE for an ORM/driver, **verify the version/category and actual log output**, as it may expose emails, notes, or tokens.

### 13.5. Exception messages built from external inputs

`IllegalArgumentException("Invalid email " + email)` injects raw email whenever the exception is logged. Redacting at the log sink is only a secondary layer; design exception messages with safe codes/references right where they are thrown. Library exceptions may also embed URLs/headers/queries; review/block before external telemetry.

### 13.6. MDC/tracing context

MDC may hold `tenantRef`, `learnerRef`, or email and attach them automatically to every log on that thread. Use only approved context fields, omit full user identifiers when unneeded, and clear context properly across thread pools and async boundaries. Never pass raw bearer tokens as correlation IDs.

### 13.7. Logger levels are high-risk configuration

Enabling DEBUG/TRACE can expose request/SQL payloads because libraries behave differently. Treat level changes as privileged production changes with expiry/rollback and testing. Never let callers enable TRACE via an Internet HTTP request header.

### 13.8. Spring Boot profile boundaries

Dev/test may use verbose logs only with synthetic fixtures. Production profiles require safe defaults and must not accidentally activate debug flags via copied env/configs. An `application-dev.yml` deployed to production by mistake can open logging; CI should check packaged configs and runtime effective properties.

## 14. Spring Boot Actuator and diagnostic endpoints

### 14.1. Managing the Actuator surface

Spring Boot Actuator provides management endpoints depending on dependencies/config/version; capabilities such as health, metrics, loggers, and thread/heap diagnostics can reveal runtime information when enabled. **Do not assume every endpoint is always enabled/exposed by default**; verify effective configuration for the exact version in use.

### 14.2. Heapdump endpoint

If the `heapdump` endpoint is enabled and exposed, authorized callers can download snapshots holding sensitive heap memory. Restrict access on the management plane via authn/authz/network boundaries, explicit incident approval, auditing, and controlled artifact storage. Never expose unauthenticated to the Internet.

### 14.3. Env/configprops

Environment/configuration endpoints may apply sanitization depending on framework/version. **Sanitization/masking does not justify making an endpoint public**, and custom properties might not be recognized. Review actual output using synthetic secret fixtures.

### 14.4. Loggers endpoint

If dynamic logger-level changes are allowed, an actor could switch to TRACE and harvest PII from subsequent requests. Restrict write access, enforce time-bounded changes/rollbacks, and audit actor/reason. Never grant broad access merely because the endpoint does not return secrets directly.

### 14.5. Network-isolated management server

A separate management port/network, authentication, and gateway rules can be used per architecture. Port separation alone is insufficient if misrouted/proxied publicly. Test authorization from actual network/role paths.

### 14.6. Exposure-reduction config example

```yaml
# Learning example; verify against actual version and deployment.
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

With this config, other endpoints are excluded from web exposure by the include list, yet production still requires checking JMX/other transports, other app routes, and custom management endpoints. **Never treat YAML alone as an audit**; test actual reachable paths, credentials, and proxies.

### 14.7. Local file capture vs HTTP download

Sometimes capturing a restricted local file directly under operator control is safer than opening a remote diagnostic download endpoint. However, local storage carries risks too; decide based on operational needs, incident scope, ACLs, deletion, and transfer controls.

### 14.8. Spring DevTools

Spring Boot DevTools is for development and has distinct behaviors; it must not slip into production/inappropriate runtimes. Check packaging/dependencies/profiles and never enable remote developer features in production just for quick debugging.

## 15. REST/HTTP request-response dump control

### 15.1. Raw body logging is especially risky

An endpoint like `POST /assessments/submit` may carry exam answers, learner tokens, file attachments, and trace metadata. Logging entire bodies to investigate 400/500 errors creates PII copies with different retention/ACLs.

### 15.2. Controller/Filter/Interceptor

`ContentCachingRequestWrapper` or response wrappers can let code read cached bodies in certain flows, yet caching/logging raw content is sensitive, consumes memory, and has semantics tied to when the body is consumed. Never add a filter logging all JSON in production. When `requestRef`/timing/status are needed, log metadata only.

### 15.3. HTTP clients/Feign/WebClient

Client-side wire logging can capture outbound `Authorization` headers, bodies, and responses from external vendors. Audit `FULL` logging levels on HTTP clients and actual effective configs—never enable globally; exception/retry interceptors can also dump bodies.

### 15.4. Gateway/proxy/WAF

Reverse proxies, API gateways, and WAFs can log URIs, headers, payload samples, or block reasons. Safe service logging alone is insufficient if an edge gateway still stores raw queries/cookies. Inventory all collection points, regions/retention, and vendor access.

### 15.5. HAR capture

Browser HARs can store cookies, auth headers, URLs, request/response bodies, and timings; even for a UI bug, inspect/sanitize before sharing. Browser screenshots can also expose user data or session state. Reproduce with a synthetic account whenever possible.

### 15.6. Response-body capture for debugging

If capturing a response is unavoidable, scope it to an approved endpoint/tenant/case; test redaction across nested properties, headers, attachments, and alternate representations. Never enable global body capture to hunt a single-user bug.

### 15.7. URL/query parameter leakage

Putting `email`/`token` in URLs sends them into access logs, browser history, referrers, and APM. Never conclude you are safe just because “body logging is off.” Design APIs to avoid direct PII in URLs whenever possible and protect logs.

### 15.8. Error responses and echoing

An error handler may serialize rejected payloads/SQL values or exception causes. Return a normalized error response with `requestRef`/code and non-sensitive context; log safe diagnostic metadata. Never return stack traces/raw field values to clients.

## 16. PostgreSQL and database dump control

### 16.1. Full database dumps carry raw source contents

`pg_dump` can back up schemas and data for tables/objects depending on options/privileges. Used to reproduce a bug on a laptop, it creates a copy of production data with columns/rows outside scope. **Never use a full prod dump as a default test fixture.**

### 16.2. Prefer lower-data alternatives

- Use synthetic rows reproducing constraints/races/locking.
- Reproduce with a structure/schema-only backup for schema bugs, **verifying DDL comments/defaults** contain no secrets.
- Use aggregate counts/EXPLAIN plans with bounded context.
- Build a scoped/test dataset inside a restricted environment when truly needed.
- Export only approved fields/rows and verify the actual artifact.

### 16.3. Schema-only dumps can still be sensitive

DDL contains table/column names, comments, defaults, function definitions, access patterns, and infrastructure details. A dump without row data is not automatically public. Review before sharing with vendors.

### 16.4. SQL `EXPLAIN`

`EXPLAIN` shows the query plan; `EXPLAIN ANALYZE` executes the query (with behavior/side effects depending on the statement), potentially affecting data/performance. Never run it in production just to debug without checking permissions/impact. Plan text/SQL can also expose constants/relations.

### 16.5. SQL literals and bind values

`SELECT ... WHERE email='person@example.test'` can place the email directly into statement logs; parameterized queries reduce literals in SQL text, though loggers/drivers may still capture bind values. Restrict logging, test actual output, and protect contexts.

### 16.6. Row/column projection

A bug involving `assessment_score` may need only synthetic score patterns or approved minimal records—never `full_name`, `guardian_phone`, or `support_note`. Evaluate both columns/rows, tenant, time window, purpose, and outputs.

### 16.7. Database exports to BI/CSV/XLSX

A CSV exported from `psql`/BI is still a data dump if it holds records even without calling `pg_dump`; Excel hidden sheets/comments/metadata can leak more. Apply output contracts and storage/retention/transfer controls just like database snapshots.

### 16.8. Restores are not clean environments

A test DB restored from a production dump remains production-derived data; staging often has broader networks and more verbose logging, increasing risk. Use isolated environments, approved transformations, scoped credentials, TTLs, and delete/reconciliation—and prefer synthetic fixtures.

## 17. Kafka/AMQP message dumps, DLQs, and replay

### 17.1. Debugging one consumer does not mean reading the whole broker

When message processing fails, engineers may want to export a topic or replay full history. Full event payloads can hold learner IDs, grades, support notes, headers, tokens, and tenant identifiers. Scope by `eventId`/`schemaRef`/partition/time, or replay synthetic events.

### 17.2. Minimal diagnostics for consumers

```json
{
  "eventType": "MESSAGE_PROCESSING_FAILED",
  "eventRef": "EVT-SYNTH-017",
  "schemaRef": "LearnerStatusChanged-v2",
  "consumerRef": "notification-worker",
  "attemptNo": 3,
  "reasonCode": "UNSUPPORTED_EVENT_STATE",
  "quarantineRef": "RESTRICTED-EVENT-017",
  "rawPayloadInLog": false
}
```

All values are synthetic. `rawPayloadInLog=false` must be empirically verified; a self-reported flag does not prove error/stacktraces lack message bodies.

### 17.3. Dead-letter queues hold raw payloads

A DLQ can retain raw failed messages, headers, stack traces, or connector metadata. It must inherit classification matching the source, with separate ACLs/retention and egress review. Never paste raw DLQ entries into Slack/email/tickets just to ask for help.

### 17.4. Message keys and headers

Producers may set Kafka keys to email, user ID, or signed URLs; a redacted event body still leaks via keys/headers. Debug dump tools must inspect **payload + key + headers + metadata** inside a protected environment, not just the JSON body.

### 17.5. Replay and deleted subjects

Replaying an old topic can recreate deleted learner data even after the current DB purged it; consumers should check authoritative deletion/retention state and version/tombstone epochs before rehydrating. Replaying a raw prod topic in staging also creates a new data copy.

### 17.6. Consumer snapshots

Connectors/stream processors can store state stores/checkpoints, changelog topics, and disk snapshots. Do not overlook them in deletion/retention or incident scope, as they are diagnostic/copy artifacts outside the primary topic.

### 17.7. Broker introspection permissions

Restrict message viewing in a case to authorized operators rather than letting the entire dev team consume every topic. Reading topic metadata can be separated from reading payloads; audit any download/replay capable of reading personal data.

### 17.8. Safe schema debugging

For Avro/Protobuf/JSON Schema failures, schema version, field path, wire-compatibility metadata, and a synthetic payload of matching format usually suffice. Real production events with actual emails/grades are rarely necessary.

## 18. Network captures, PCAP, and decrypted traffic

### 18.1. PCAPs can contain little or a lot of data

A network-point packet capture seeing only encrypted TLS records limits payload exposure, yet still reveals IPs, ports, SNI in specific scenarios, timings, and traffic patterns. Capturing **before encryption/after decryption** or via proxy can capture HTTP headers/bodies, credentials, and personal data. Sensitivity depends on capture point and configuration.

### 18.2. Scope and filters

Prefer flow metadata/latency/histograms over full packet payloads. When PCAP is needed, bound target service/ports/time, capture size, and packet fields per tool, with authorization. Never run a cluster-wide sniffer to debug one microservice's timeout without justification.

### 18.3. Never treat IP addresses as always harmless

IP addresses, device identifiers, DNS queries, and timings can link users/tenants/organizations or reveal activity content. Even with TLS-encrypted payloads, network metadata still requires classification and retention.

### 18.4. TLS key material

Never collect/share TLS session keys or decrypted proxy captures outside scoped incident response. An SSL key log can decrypt earlier traffic if matching captures exist; protect it as secret material and rotate/revoke per policy if exposed.

### 18.5. HAR differs from PCAP

HAR typically records HTTP exchanges inside browsers/devtools and can contain application-layer contents even over HTTPS once decrypted by the browser. Wire PCAP may see only ciphertext when TLS is intact; never equate the two—evaluate actual data.

### 18.6. Vendor capture agents

Vendor APM/observability/network tools may store data in clouds across regions; review product config, default sampling, legal basis/contracts, retention, employee access, and deletion capability. Never enable full request capture when only latency is needed.

### 18.7. PCAP redaction limits

Stripping IPs/emails in a text export does not guarantee all sensitive metadata is gone from the raw PCAP. Without proven sanitization, never downgrade the file to `INTERNAL`/`PUBLIC`. Export derived safe summaries like flow counts/latencies when sufficient.

### 18.8. Network incident notes

Record conclusions on destinations, packet loss, retransmissions, and safe flow references; omit full URLs containing signed parameters, cookies, or query PII. If exact request headers are needed as evidence, store a protected artifact with TTL/approval.

## 19. Screenshots, browser recordings, and UI diagnostics

### 19.1. Images can be visual “dumps”

Dashboard screenshots showing learner names, grades, emails, health/support notes, or admin tokens can end up in public issue trackers. Video session replays typically capture even more actions/fields than static images. Govern them as data artifacts—never assume “it's just a UI bug picture” is harmless.

### 19.2. Reproduce with synthetic accounts

For layout bugs, use a test learner with fake/synthetic data and matching state; if the bug depends on Unicode, long names, null fields, or timezones, craft PII-free fixtures. This is almost always better than screenshotting real accounts.

### 19.3. Browser console

`console.log(userProfile)` can print raw responses; browser crash reports, extension logs, and devtools exports can hold values outside the database. Never paste raw console output containing tokens into tickets.

### 19.4. Screen recordings

Recordings can capture other tabs, notifications, clipboards, private messages, and credentials. Restrict capture to a single window/app, mute unneeded notifications, review previews before sharing, and apply proper access/retention; post-recording blurring can miss frames.

### 19.5. Image redaction

Masking PII regions on a screenshot may suffice in some cases, provided you check original pixels, thumbnails, metadata, editor history/versions, and export the true final version. Never attach the original alongside the redacted copy.

### 19.6. Embedded content in PDF/Office files

A screenshot placed inside a DOCX/PDF may retain comments, tracked changes, hidden sheets, or underlying searchable text. Inspect format-specific contents prior to external sharing; visual inspection alone is insufficient.

### 19.7. Safe screenshot policy

Record `assetRef`, purpose, classification, recipient, expiry, and review state. Never share in public channels claiming “the image only has partial PII.” Disable link previews/auto-indexing when images contain sensitive data.

### 19.8. Minor learners' data

If a platform serves children/minor learners, capturing screens with photos or guardian contacts may carry special controls under applicable laws/policies. Do not infer capture/sharing rights merely because support staff can view that page.

## 20. CI/CD, unit tests, integration tests, and snapshot artifacts

### 20.1. Test logs are data stores

JUnit XML/HTML reports, failed assertions, test snapshots, build logs, screenshots, temp files, coverage/profiler outputs, and core dumps can be retained by the CI provider. An assertion such as:

```java
assertEquals(expectedLearnerEntity, actualLearnerEntity);
```

can cause the framework to print `toString()` of both objects into the test failure report. If tests use production-derived data, the report contains PII. Avoid assertion messages printing raw payloads; use synthetic fixtures and safe field-specific comparisons.

### 20.2. Test fixtures must be synthetic

```json
{
  "learnerRef": "SYNTH-LEARNER-017",
  "tenantRef": "SYNTH-TENANT-A",
  "email": "student17@example.test",
  "assessmentScore": 87,
  "completionState": "FINAL"
}
```

`example.test` is reserved for examples. Never copy a production row and change only `full_name`; timestamps, courses, scores, free text, and stable IDs can still link to a real person.

### 20.3. Snapshot testing

Snapshot tests save JSON/HTML/UI outputs for comparison. If snapshots are generated from real API traffic, they become data exports inside the Git repository and build artifacts. Use synthetic inputs, redact deterministic fields properly, and review committed snapshots.

### 20.4. Failure-triggered debug artifacts

A CI setting like `upload all test artifacts on failure` can push heap/trace/HTTP dumps to third-party CI with broad access. Allowlist only approved artifacts; quarantine raw captures separately if needed, with TTL and role restrictions.

### 20.5. Secrets in command output

Build scripts may enable shell `set -x` or print env variables/command args, exposing tokens in logs. Use secret stores, extra masking, and disable verbose printing; never assume a CI masker catches every variant/encoding of a secret.

### 20.6. Testcontainer/local DB restores

A Postgres test Docker volume can retain data after tests if cleanup fails. Use synthetic seeds, clean up on both success and failure, and enforce resource TTLs; never restore a raw production DB into Testcontainers just to reproduce a bug.

### 20.7. Coverage reports

Source-code coverage usually needs no raw user records, yet test names/logs can include IDs or query strings. Separate low-sensitivity code coverage metrics from accompanying logs/artifacts; audit upload manifests.

### 20.8. CI permissions

Never let external contributors download restricted debug artifacts or access production secrets. Scope runner/token permissions, forked pull requests, environment approvals, and artifact retention; test explicit access paths in your actual CI system.

## 21. Database test data: avoiding raw clones when debugging

### 21.1. “Pulling one real record” can still be over-scoped

An engineer reproducing a birth-date formatting bug can use a synthetic date edge case rather than pulling a real person's profile. When personal records have many fields, `SELECT * WHERE id = ...` creates unnecessary exposure.

### 21.2. Model source fields by purpose

For example, a bug counting attempts per learner only needs:

```sql
-- Hypothetical synthetic table and data; never use production.
SELECT learner_ref, course_ref, attempt_no, submitted_at
FROM test_assessment_attempts
WHERE tenant_ref = 'SYNTH-TENANT-A';
```

Omit email, phone, support notes, and identity documents if they do not affect logic. When joins/deduplication need a stable key, keep it inside protected compute rather than exporting keys into broad artifacts.

### 21.3. Referential integrity

Synthetic data must reproduce relevant constraints/timings/collisions/foreign keys; if random data cannot reproduce a bug, craft fixtures per business rules instead of copying a production snapshot. Approved aggregate distributions may be used when needed without keeping person-level records.

### 21.4. Sanitized copies still require evaluation

A SQL dump replacing emails with fake ones while retaining rare courses, exact timestamps, scores, and free-text notes remains linkable. It is a production-derived dataset, not guaranteed anonymous/synthetic. Conduct a privacy assessment before sharing.

### 21.5. Avoid corrupting data integrity

Never randomize grades/labels in real operational records to run tests if that affects audits or learner outcomes. Isolate test environments, generate new data, or run approved transformations with utility checks.

### 21.6. Row-level selection and tenant risk

A bug in tenant A does not authorize copying an entire multi-tenant DB. If a scoped copy is needed, verify relationships, include only required rows/fields, and handle foreign keys. If the DB engine cannot enforce safe scoping there, choose restricted in-place analysis over external copying.

### 21.7. Expiration and restores

Dev/test DBs often have looser privileges and no automated retention. Sensitive data must carry an owner, TTL, cleanup evidence, and network/IAM controls; backup restores must not reintroduce removed data without reconciliation.

### 21.8. Never post public samples “to ask AI”

Sending raw production SQL dumps, PII-laden stack traces, or credentials to an external AI/tool is a data transfer; it requires purpose/contract/security review, never ad hoc pasting. Prefer minimal synthetic reproductions and sanitized code snippets.

## 22. Redaction and sanitization: techniques and limits

### 22.1. Data-reduction hierarchy

1. **Do not capture** if metadata solves the goal.
2. **Generate synthetic** data matching the root cause.
3. **Project before capture** (select/query/log field allowlist).
4. **Aggregate/bound values** when analytics are needed.
5. **Redact/tokenize** only what must remain inside a protected workflow.
6. **Restricted raw dump** only when approved and alternatives fail.

Post-capture redaction does not erase source copies or transient logs; always minimize data before it crosses a boundary.

### 22.2. Whitelists vs blacklists

Blacklisting keys like `password,email` can miss `guardianPhone`, `apiSecret`, nested fields, or binary attachments. Allowlisting safe fields plus schema validation is easier to audit for structured outputs, though field values/context and unknown paths still require checks.

### 22.3. Structured JSON masking

```json
{
  "requestRef": "REQ-SYNTH-017",
  "routeTemplate": "/assessments/{assessmentRef}/submit",
  "status": 500,
  "errorCode": "ASSESSMENT_WRITE_TIMEOUT",
  "elapsedMillis": 1200
}
```

Log route templates instead of actual paths when paths embed identifiers; omit raw request bodies and input tokens. If `requestRef` links back to a user, the audit/context store must be access-controlled.

### 22.4. Regex redaction limits

Regex can match structured email/phone patterns, yet misses arbitrary person names, rare events, nested JSON fields, encoded tokens, secrets in stack traces, and binaries. Test detector false negatives/positives and never declare an artifact clean from “0 matches.”

### 22.5. Hashes/tokens do not auto-anonymize

`SHA-256(email)` is vulnerable to dictionary attacks; HMAC with a securely held key resists offline guessing by keyless actors, yet stable digests remain linkable. Token vaults map back to real people; classify by context.

### 22.6. Core/heap binaries

Never overwrite random bytes and assume safety; binary dumps contain object references/structures that may break parsing while leaving secrets intact. Deriving safe summaries inside restricted analysis is preferable, keeping raw files `RESTRICTED` through their lifecycle.

### 22.7. Differential privacy is not a magic filter

Adding noise to a count is not true DP without adjacency, sensitivity, a formal mechanism, and a composition budget; DP for aggregate queries does not protect heap dumps, SQL logs, or HTTP bodies holding raw PII. Evaluate each specific output type.

### 22.8. Redaction verification

For text/JSON/CSV/HAR, inspect actual output bytes, nested/encoded variants, metadata, and recipient contracts inside a protected environment. For PDFs/images, inspect hidden text/EXIF/thumbnails. A `_redacted` filename suffix is not evidence.

## 23. Controlled debug capture reference architecture

### 23.1. Reference pipeline

```mermaid
flowchart TD
    REQ["Request with case and hypothesis"]
    POL["Trusted purpose/approval/risk policy"]
    OPT{"Least invasive mode?"}
    META["Safe counters/stacks/metadata"]
    SYN["Synthetic reproduction"]
    RAW["Scoped high-risk capture"]
    VAULT[("Restricted artifact vault")]
    ANA["Controlled analysis"]
    OUT["Approved minimal findings"]
    AUD[("Safe audit / decision history")]
    EXP["Retention and deletion workflow"]
    REQ --> POL --> OPT
    OPT --> META --> OUT
    OPT --> SYN --> OUT
    OPT --> RAW --> VAULT --> ANA --> OUT
    POL --> AUD
    VAULT --> AUD
    VAULT --> EXP
    OUT --> EXP
```

There is no default path from `RAW` to public issue trackers or external AI. If vendor sharing is required, enforce a separate policy-governed transfer gate.

### 23.2. Approval event

```json
{
  "eventType": "DEBUG_CAPTURE_APPROVED",
  "caseRef": "INC-TEST-017",
  "captureRef": "CAPTURE-TEST-041",
  "captureType": "JFR_PROFILE",
  "sourceRef": "ASSESSMENT-SERVICE-INSTANCE-07",
  "scopeRef": "APPROVED-5-MIN-WINDOW",
  "policyVersionRef": "DEBUG-DUMP-CONTROL-v3",
  "approvedByRef": "AUTHORIZED-REVIEWER",
  "retentionPolicyRef": "DIAGNOSTIC-ARTIFACT-v2",
  "rawPersonalValuesInAudit": false
}
```

Values are illustrative and cannot serve as real approvals. Trusted workflows must verify actor/authority and exact capture scope.

### 23.3. Control-plane vs data-plane

The control-plane manages requests, approvals, `artifactRefs`, policies, retention, and access logs. The data-plane executes capture, upload, analysis, and deletion. Never let the data-plane bypass the control-plane via an `approved=true` field sent by an untrusted caller.

### 23.4. Capture executor

An executor should:

- Re-verify approval validity and identity immediately prior to capture.
- Validate target service/instance/environment/capture type.
- Enforce size/time/scope quotas.
- Write only to authorized destinations—never public temp paths.
- Compute integrity metadata without dumping raw content into logs.
- Record capture outcome semantics (requested vs actually created/uploaded).
- Trigger expiry/deletion workflows.

### 23.5. Time-of-check/time-of-use risk

Approval for pod A could be applied to pod B if a target pointer changes. Bind approvals to stable workload instance identities/versions or revalidate immediately before execution; never treat a human-readable service name as sufficient authority across all pods/tenants.

### 23.6. Idempotency and duplicate dumps

Crashes/retries during capture can produce multiple files. Enforce `captureRef`/idempotency policies, detect duplicates, and clean up orphan artifacts; never assume one request creates at most one file.

### 23.7. When the uploader fails

Local dumps can remain on disk when uploads fail. Clean up/retry per policy, alert the owner, and verify no public volume is mounted; never just log “upload failed” and abandon the file.

### 23.8. Post-capture verification

Verify actual destination, ACL, size, type, classification, checksum/integrity, TTL/hold, and owner. A capture status of “SUCCESS” only means file creation finished—not that the artifact is properly governed.

## 24. Java/Spring Boot: safe diagnostic DTOs and error handling

### 24.1. Controllers must not echo raw input

Anti-pattern:

```java
@ExceptionHandler(Exception.class)
public Map<String, Object> handle(
        Exception exception,
        HttpServletRequest request) {
    return Map.of(
            "error", exception.toString(),
            "headers", Collections.list(request.getHeaderNames()),
            "query", request.getQueryString());
}
```

Even though the snippet returns only header **names** rather than values, echoing the query string and exception text can still leak identifiers; common handlers are even worse when they return header values/bodies. Never send stack traces/raw SQL in HTTP responses.

### 24.2. Minimal error DTO

```java
package com.example.learning.diagnostics;

public record SafeApiError(
        String requestRef,
        String errorCode,
        String message
) {}
```

```java
package com.example.learning.diagnostics;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeErrorAdvice {
    private final SafeRequestRefProvider requestRefs;
    private final SafeIncidentLogger incidentLogger;

    public SafeErrorAdvice(
            SafeRequestRefProvider requestRefs,
            SafeIncidentLogger incidentLogger) {
        this.requestRefs = requestRefs;
        this.incidentLogger = incidentLogger;
    }

    @ExceptionHandler(UnexpectedAssessmentFailure.class)
    public ResponseEntity<SafeApiError> onFailure(
            UnexpectedAssessmentFailure ex) {
        var ref = requestRefs.currentOpaqueRef();
        incidentLogger.record("ASSESSMENT_PROCESSING_FAILED",
                ref, "INTERNAL_WRITE_FAILURE");
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(new SafeApiError(ref,
                        "ASSESSMENT_UNAVAILABLE",
                        "The request could not be completed."));
    }
}
```

`SafeRequestRefProvider`, `SafeIncidentLogger`, and `UnexpectedAssessmentFailure` are unimplemented app-specific types. The example intentionally avoids logging `ex.getMessage()`/raw stacks; production may need protected exception capture on an authorized channel while ensuring `requestRef` contains no PII, auditing is reliable, and response semantics are accurate.

### 24.3. Debug context allowlist

```java
package com.example.learning.diagnostics;

import java.util.Map;

public final class SafeDiagnostics {
    public static Map<String, Object> databaseTimeout(
            String requestRef,
            String operation,
            long durationMillis) {
        return Map.of(
                "requestRef", requestRef,
                "operation", operation,
                "elapsedMillis", durationMillis,
                "reasonCode", "DB_TIMEOUT");
    }
}
```

The application must validate that inputs are genuinely safe (e.g., `operation` is an approved enum, `requestRef` is opaque). `Map.of` is not automatically safe if callers pass emails in values. Never use this map to store exception objects/raw entities.

### 24.4. Block request-driven automatic body capture

```java
// Illustrative anti-pattern:
if ("true".equals(request.getHeader("X-Debug-Dump"))) {
    log.info("rawRequest={}", rawRequestBody);
}
```

Client-controlled headers are not approval. A trusted feature flag requires authority, target/time scope, TTL, a reviewer, and a protected destination; never log raw bodies to the default log sink even when a flag is valid.

### 24.5. Contract for safe logging

```yaml
diagnostic_event_contract:
  event_type: ASSESSMENT_PROCESSING_FAILED
  allowed_fields:
    - requestRef
    - operationCode
    - reasonCode
    - elapsedMillis
    - serviceVersionRef
  forbidden_fields:
    - learnerEmail
    - bearerToken
    - rawRequestBody
    - assessmentAnswers
    - fullEntity
    - sqlBindValues
  unknown_fields: DENY
  sink_classification: INTERNAL_WITH_PROTECTED_REFS
```

The contract must be enforced by validators/mappers; it does not replace actual output tests, and an opaque `requestRef` may still be linkable within a protected catalog.

### 24.6. Structured output vs manual string concatenation

Calling `log.info("email="+email)` prevents the sink from knowing field classification. Use clear event names and field allowlists, placing controls in shared logger wrappers and sinks; never assume structured logging automatically sanitizes every property.

### 24.7. Async executors

Spring `@Async`, Reactor, Kafka listeners, and thread pools propagate context differently. If MDC retains `accountRef`/`tenantRef` from a prior request, logs can be attributed to the wrong user or leak data. Reset context at boundaries, never use raw PII as correlation IDs, and test under concurrency.

### 24.8. Logging failures

If the safe audit sink goes down, the system needs a failure policy balancing availability against critical compliance. High-risk debug captures should fail closed or write to a durable restricted queue per policy; routine user operations may continue with minimum diagnostic metadata and an alert. Never silently switch to raw `println` “to avoid losing logs.”

## 25. Java/Spring Boot: controlling capture permissions via service

### 25.1. An input request is not an approval

```java
package com.example.learning.diagnostics;

public record CaptureProposal(
        String incidentRef,
        String captureType,
        String targetInstanceRef,
        String reasonCode
) {}
```

An HTTP request carrying `CaptureProposal` is merely a request; never accept `approved=true`, `admin=true`, or an arbitrary destination URL as an authority source. Actor and incident policy must come from the trusted platform.

### 25.2. Service boundary

```java
package com.example.learning.diagnostics;

import java.util.Objects;

public final class ControlledCaptureService {
    private final VerifiedOperatorProvider operators;
    private final TrustedCaptureApprovalRegistry approvals;
    private final DiagnosticCaptureExecutor executor;
    private final SafeCaptureAudit audit;

    public ControlledCaptureService(
            VerifiedOperatorProvider operators,
            TrustedCaptureApprovalRegistry approvals,
            DiagnosticCaptureExecutor executor,
            SafeCaptureAudit audit) {
        this.operators = Objects.requireNonNull(operators);
        this.approvals = Objects.requireNonNull(approvals);
        this.executor = Objects.requireNonNull(executor);
        this.audit = Objects.requireNonNull(audit);
    }

    public CaptureDecision request(CaptureProposal proposal) {
        var actor = operators.requireVerifiedOperator();
        var approval = approvals.requireValidFor(
                actor, proposal.incidentRef(),
                proposal.captureType(),
                proposal.targetInstanceRef());

        if (!approval.allowed()) {
            audit.record(actor.auditRef(), proposal.incidentRef(),
                    "CAPTURE_DENIED", approval.reasonCode());
            return CaptureDecision.DENIED;
        }

        var ref = executor.captureIntoRestrictedVault(
                approval.boundTargetRef(),
                approval.boundCaptureMode(),
                approval.boundDestinationRef());

        audit.record(actor.auditRef(), proposal.incidentRef(),
                "CAPTURE_EXECUTED", ref.safeOutcomeCode());
        return CaptureDecision.ACCEPTED_FOR_VERIFICATION;
    }
}
```

These types/methods are illustrative skeletons and cannot run without implementations. Production requires transactional/durable auditing, approval scope/time/version binding, idempotency, safe exception handling, file cleanup/retention, upload verification, per-instance limits, and an operator break-glass process.

### 25.3. Never let callers choose shell commands

Never build `POST /debug/execute?cmd=...` letting any admin run arbitrary shell commands in production. The capture executor should expose evaluated allowlisted modes (safe metrics, histogram, approved heap dump) and target identity—never execute arbitrary HTTP-supplied commands.

### 25.4. Capture status semantics

`ACCEPTED_FOR_VERIFICATION` does not mean the dump is clean, uploaded to the right bucket, retention is active, or the incident is resolved. Separate states such as:

```text
REQUESTED → AUTHORIZED → CAPTURING → CREATED
→ UPLOAD_VERIFIED → CLASSIFICATION_ASSIGNED
→ AVAILABLE_TO_JIT_INVESTIGATOR → DISPOSITION_PENDING
→ DELETION_OR_HOLD_VERIFIED
```

### 25.5. Secret isolation

The executor may need privileged permissions to inspect heaps/processes. Avoid granting them to the entire API server when a brokered, short-lived privileged component can be used. Never log raw command args/env, and never return full paths/capability URLs in responses to unauthorized requesters.

### 25.6. Output previews

Never serve a direct binary dump download in a standard API response; the API can return status plus an opaque `artifactRef`, while investigators use separate authorized vault access after review. Even a “first 1 KB preview” of a heap binary can expose uncontrolled content.

### 25.7. Quotas and anti-abuse

Enforce capture count limits per incident/service, byte caps, concurrency, and duration; alert on repeated attempts and denied captures. Limits do not guarantee privacy, but curtail overcollection/DoS when credentials are abused.

### 25.8. Kill switch

You must be able to shut off the capture pipeline upon detecting leaks or overload; the kill switch must be scoped, reliable, and auditable. When tripped, clean up orphan temp files/partial uploads rather than only blocking new captures while abandoning old artifacts.

## 26. Case study A: JVM OOM and heap dump pushed to a shared bucket

### 26.1. Context

An online learning platform reports `OutOfMemoryError` as 10,000 learners submit near a deadline. The backend team enables heap dumps and places output in a folder where a collector automatically uploads to the `debug-shared` bucket. The bucket grants read access to many employees, including groups not involved in grading.

### 26.2. At-risk data in the dump

- JPA/Hibernate entities processing grades and submissions.
- Authentication/session objects, possibly bearer/refresh tokens.
- Caches of course enrollments and student profiles.
- HTTP bodies/temporary arrays.
- Database connection settings and internal URLs.
- Data from multiple tenants/processes sharing the JVM.

Do not assume every object is certainly present; evaluate the snapshot per actual runtime and audit storage access.

### 26.3. Technical root cause vs privacy issue

Engineering may uncover a memory leak from a cache holding references too long, yet that does not justify placing the entire raw heap into a broadly accessible bucket. There are two independent issues: **the memory defect** and **the troubleshooting data-protection failure**.

### 26.4. Remediation workflow

1. Block/restrict bucket read access and new uploads per incident authority.
2. Identify created artifacts/versions/replicas/links—never claim unauthorized downloads occurred without evidence.
3. Preserve minimal forensic evidence if needed; never copy the heap into tickets.
4. Generate controlled diagnostics: GC metrics, histograms, and bounded JFR.
5. If a full heap is still required, capture one approved instance, upload to the restricted vault, and assign JIT access.
6. Analysts export safe findings such as retaining class histograms, never distributing the raw dump.
7. Execute per-target retention/deletion, and rotate secrets if credential exposure is evidenced.
8. Evaluate logs/backups/vendor copies and add regression tests/config gates.

### 26.5. Comparing options

| Approach | OOM diagnostic utility | Privacy exposure |
| --- | --- | --- |
| Heap-used metrics | Shows growth/anomalies only | Relatively low |
| Object/class histogram | Shows object counts/sizes by class | Typically far fewer raw values than heap |
| Bounded JFR profile | Allocation/stack trends | Requires reviewing event settings |
| Full HPROF | Detailed retained object graph | Can contain massive PII/secrets |
| Production DB clone | Can reproduce with real data | Overcollection and large copy |

No single low-data option guarantees solving every root cause; evaluate its ability to answer the hypothesis.

### 26.6. Case closure evidence

```yaml
case_a_summary:
  incident_ref: INC-TEST-OOM-017
  raw_dump_assets_found: 2
  restricted_vault_migration: VERIFIED_IN_SCOPE
  shared_bucket_access_revocation: VERIFIED_IN_SCOPE
  historical_download_coverage: PARTIAL
  privacy_review_state: OPEN_FOR_COPY_ASSESSMENT
  technical_root_cause: CACHE_RETENTION_DEFECT
  safe_findings_published: true
```

Figures are illustrative. `PARTIAL` means evidence is insufficient to prove no copy was ever read.

### 26.7. Regression tests

- OOM capture never writes to public/shared paths.
- Capture disabled/controlled outside approved incidents.
- Object storage IAM permits only JIT-authorized readers.
- Local temp cleanup runs after both upload and failure.
- Artifact TTL/hold auditing is active.
- Test with a synthetic secret canary does not leak into regular logs.
- No default external support upload exists.

### 26.8. Lesson learned

**A heap dump is process-level runtime data, not an ordinary stack trace.** Prioritize lower-data alternatives and isolate full dumps within a controlled lifecycle; never treat solving the technical bug as the end of obligations for the artifacts.

## 27. Case study B: grading bug and SQL debug logs containing learner details

### 27.1. Context

A report miscounts completed learners when learners submit multiple times. To debug, an engineer turns on JDBC/Hibernate TRACE in production and logs the entire `AssessmentSubmissionRequest` body. Resulting logs contain `learner_ref`, `email`, essay answers, and scores. A CI reproduction test uses a nearly complete production snapshot.

### 27.2. Actual hypothesis

The bug may be `COUNT(*)` counting attempts instead of distinct people, or the “completed” business rule mishandling the `FINAL` state. Emails, phones, or essay response bodies are unnecessary to inspect counting grain.

### 27.3. Illustrative SQL

```sql
-- Synthetic data inside an authorized test DB.
SELECT
    course_ref,
    COUNT(*) AS submission_count,
    COUNT(DISTINCT learner_ref) AS distinct_learners
FROM test_assessment_attempts
WHERE tenant_ref = 'SYNTH-TENANT-A'
GROUP BY course_ref;
```

This query illustrates grain only; **distinct submissions do not automatically equal eligible completions**. Domain logic must still join enrollments and apply completion policy rather than merely patching the SQL count.

### 27.4. Reducing diagnostic data

Replace the raw log:

```text
DEBUG attemptSaved learnerEmail=... rawAnswer=... score=...
```

with an event:

```json
{
  "eventType": "COMPLETION_COUNT_MISMATCH",
  "requestRef": "REQ-SYNTH-017",
  "courseGroup": "BACKEND",
  "observedSubmissionCount": 15,
  "distinctLearnerCount": 12,
  "reasonCode": "ATTEMPT_GRAIN_MISMATCH"
}
```

Counts are illustrative. If a cohort is very small, even these metrics may require restricted access; never publish them to a public dashboard by default.

### 27.5. Using synthetic edge cases

Build a fixture with:

- Learner A submitting 3 attempts.
- Learner B submitting 1 attempt.
- Learner C submitting 2 attempts not yet `FINAL`.
- Two tenants sharing identical `learnerRef` values to test join keys.
- One duplicate/retried attempt.

No real submissions are needed to reproduce the miscount.

### 27.6. Remediating already-written logs

Disable broad TRACE and raw request loggers, locate sinks/retention/exports, restrict access, and dispose of historical logs per policy. Verify actual output with fake tokens/PII rather than trusting config alone. If real credentials entered logs, evaluate rotation/revocation.

### 27.7. Test contract

```text
Given synthetic submissions and tenant boundaries:
When completion report recalculates:
  distinct learner count uses intended person-level grain
  eligibility and FINAL state follow business rule
  raw answers/email are never logged
  SQL bind values are not exported to shared sink
  test artifact has no production-derived rows
```

### 27.8. Lesson learned

**Root causes require granularity logic, not logging entire user records.** Debug dump control protects both learner data and algorithmic correctness by selecting targeted evidence rather than copying everything.

## 28. Case study C: HAR, vendor support, and DLQ creating unintended copies together

### 28.1. Context

A partner integration experiences intermittent timeouts. Support asks the customer for a browser HAR, an engineer pulls a PCAP from the proxy, and the Kafka worker pushes the full webhook request into a DLQ. All three artifacts hold different views of the same transaction, including a bearer token, signed certificate URL, tenant/learner refs, query parameters, and metadata.

### 28.2. Process failures

- HAR capture was run on a real account and posted in a public ticket.
- Proxy logs retained the `Authorization` header from a sample request.
- The DLQ stored full failed webhook bodies for months.
- The vendor received the raw HAR even though only handshake latency and HTTP status were needed.
- Lacking a shared artifact inventory, nobody realized the same credential existed in three copies.

### 28.3. Minimum diagnostic objective

A timeout incident needs:

- HTTP status/timeout classification.
- Endpoint route template, not raw URL.
- Connection timing/`traceRef`, retry count.
- TLS/network handshake metrics when needed.
- Event `schemaRef`, producer/consumer versions.

Certificate contents, emails, or full webhook bodies are unnecessary to diagnose a network timeout.

### 28.4. Redesigned workflow

```mermaid
flowchart TD
    INC["Partner timeout investigation"]
    MET["Safe HTTP timing metrics"]
    SYN["Synthetic HAR / webhook fixture"]
    DIAG{"Can reproduce?"}
    RAW["Restricted scoped capture by approval"]
    RED["Review safe derived findings"]
    VEND["Approved vendor transfer"]
    CLEAN["Retention + copy verification"]
    INC --> MET --> SYN --> DIAG
    DIAG -->|"Yes"| RED --> VEND
    DIAG -->|"No; justified"| RAW --> RED
    RAW --> CLEAN
    VEND --> CLEAN
```

A valid transfer includes only safe findings/request timings when sufficient. If a vendor truly needs a raw capture, require transfer authority/scope, approval, encryption, retention, and a recipient copy agreement.

### 28.5. Inspecting tokens/signed URLs

If HAR/PCAP/DLQ captures hold bearer credentials, assess whether secrets suffered unauthorized access and rotate/revoke per policy. Never paste tokens into incident reports to “verify” them; use a protected evidence ref.

### 28.6. Lesson on diagnostic indicators

HTTP 504 can stem from gateway timeouts, upstream latency, DNS/network behavior, or application thread starvation. Capturing cluster-wide packet payloads does not pinpoint root cause on its own; combine metrics/timings/synthetic traces per hypothesis and escalate only when needed.

### 28.7. Verification

```text
Given: synthetic bearer token and signed URL in a test HAR/event
When: diagnostic export and vendor packet are generated
Then:
  safe external artifact contains only approved timing fields
  raw HAR is quarantined/RESTRICTED, not attached to ticket
  token/URL are not present in default logs or DLQ diagnostics
  retention/access events are recorded for each artifact
  vendor receipt/disposal is tracked within available evidence
```

### 28.8. Lesson learned

**One bug can spawn multiple diagnostic copies across browsers, proxies, brokers, and vendors**, even if the application enabled only one debug flag. Dump control must govern the full dataflow rather than a single tool.

## 29. Acceptance test matrix for Debug dump control

### 29.1. Pre-capture policy

| Test | Scenario | Expectation |
| --- | --- | --- |
| No incident | Operator requests full heap | Deny/review |
| Wrong service | Approval for pod A, capture on pod B | Deny target mismatch |
| Expired approval | Request after TTL | Deny |
| Actor spoofing | Client sends `X-Debug-Approved` | Header ignored |
| Wrong capture type | Metrics approved, core dump requested | Deny |
| Cross-tenant scope | Case A, multi-tenant process | Review broader scope |
| Unknown classification | Binary not inspectable | `RESTRICTED`/`REVIEW_REQUIRED` |
| Alternative sufficient | Safe metrics answer hypothesis | No full capture |
| Emergency break-glass | Valid critical incident | Scoped capture, audit, and review |
| Excessive requested duration | Capture outside approved window | Reject/clamp per policy |
| Duplicate request | Same `captureRef` retried | Idempotent/controlled outputs |
| Catalog outage | Approval unavailable | Safe failure/quarantine |

### 29.2. JVM/OS/profiler

| Test | Scenario | Expectation |
| --- | --- | --- |
| Auto OOM flag | Production instance | Path/ACL/quota/retention reviewed |
| Heap dump | Fake token object in heap | Restricted artifact, no public export |
| Heap histogram | Cache leak class metrics | Derived summary allowed by policy |
| Thread dump | Thread name with synthetic email | Finding; remove PII from naming |
| JFR custom event | Raw `learnerEmail` field | Prohibit in shared profile |
| Core dump | Process memory snapshot | `RESTRICTED` capture and storage |
| Container volume | Crash file remains mounted | Cleanup/ownership verified |
| Repeated OOM | Multiple capture attempts | Quota and alert |
| Wrong target | Pod switched during capture | Target identity revalidation |
| Runtime config | Debug flag not effective | Mark capture unavailable, not success |
| Upload failure | Local file retained | Orphan detection/cleanup |
| OS env dump | Credentials in properties | No regular log/export |

### 29.3. Spring/HTTP/SQL

| Test | Scenario | Expectation |
| --- | --- | --- |
| Logging entity | `learnerEntity.toString()` | No raw PII |
| SQL bind TRACE | Synthetic email param | Not in shared sink |
| Error stack | Exception message includes token | Protected handling |
| MDC propagation | Thread reused tenant A→B | No stale context |
| Controller error | Raw query echoed | Safe error response |
| Actuator heapdump | Unauthenticated request | No access |
| Actuator loggers write | Basic user tries TRACE | Deny |
| Actuator env/config | Fake secret property | No unauthorized exposure |
| DevTools | Production build/profile | Not exposed |
| HTTP body logger | POST assessment answers | Disabled/scoped protected |
| Proxy/WAF | Query string with PII | No unsafe export |
| HAR redaction | Cookies/body/query | No external raw credential |
| DB export | `pg_dump` copied to laptop | Deny without approval |
| EXPLAIN ANALYZE | Mutating statement | Avoid unsafe execution |
| Test DB | Synthetic grades | Correct business logic |

### 29.4. Broker/CI/attachments

| Test | Scenario | Expectation |
| --- | --- | --- |
| DLQ raw payload | Schema mismatch | Protected quarantine |
| Kafka key PII | Key = email | No broad dump |
| Broker replay | Deleted learner event | Reconciliation prevents resurrection |
| Consumer exception | `event.toString` | No raw logs |
| JUnit failed assert | Entity contains fake PII | Report does not dump full record |
| Snapshot test | Production-derived JSON | Block/review |
| CI secrets | Verbose command output | Redacted/disabled |
| CI artifact upload | Raw heap/DB dump | Quarantine or deny |
| Screenshot | Learner dashboard | Synthetic/redacted review |
| PDF attachment | Hidden text | Format-specific check |
| Signed URL | Captured HAR | Remove/restrict capability |
| Vendor ticket | Raw payload attachment | Approval/transfer checks |
| Test artifact expiry | Pipeline success/failure | Cleanup |
| Staging restore | Raw production clone | Same sensitivity/approval |

### 29.5. Storage, lifecycle, and audit

| Test | Condition | Expectation |
| --- | --- | --- |
| Bucket public ACL | Restricted heap artifact | Block/alert |
| Wrong recipient | Non-investigator requests artifact | Deny |
| Approval expired | Investigator tries access | JIT revoked |
| Unencrypted transfer | Upload to vendor | Deny |
| Shared workstation | Download raw HPROF | Restrict/managed environment |
| Object versioning | Delete current version | Historical copy tracked |
| Backup restore | Deleted dump returns | Reconciliation/verification |
| Legal hold | Retention deadline reached | Restrict hold, don't destroy evidence |
| No hold | Retention expired | Disposition workflow runs |
| Orphan temp file | Upload failed | Cleanup and alert |
| External vendor | Disposal not confirmed | Status `UNKNOWN`/`PENDING` |
| Audit event | Raw token in metadata | Test fail |
| Missing metrics | Scanner unreadable binary | `UNKNOWN` not `PASS` |
| Mark delete success | Only request accepted | Must remain `PENDING` |
| Incident closure | Some copies unobserved | Report residual uncertainty |

### 29.6. Positive tests

Do not test denials alone. The system must still allow:

- On-call engineers reading safe metrics/stack summaries.
- Approved investigators viewing the exact case artifact inside the JIT window.
- Bounded JFR profiles locating bottlenecks without capturing bodies.
- Synthetic tests reproducing defects and verifying fixes.
- Valid legal holds preserving minimal evidence in a restricted vault.
- Scoped retention/deletion after investigation.
- Recording audit events without raw values.

### 29.7. Test outputs

```text
PASS: expected postcondition observed under recorded scope
FAIL: forbidden data/action observed
UNKNOWN: no access, unsupported format, missing monitoring
REVIEW_REQUIRED: authority/purpose/risk not resolved
NOT_APPLICABLE: documented reason and excluded route
```

Never turn `UNKNOWN` into `PASS` when a binary dump cannot be scanned or an out-of-scope backup has not been inspected.

### 29.8. Protected synthetic canary tests

Place a fake token `SYNTH-DO-NOT-LEAK-TEST-017`, fake email `learner17@example.test`, and fake `documentRef` into a test-only runtime; trigger diagnostic flows and assert those values never appear in default logs/CI/external exports. Never use real secrets to test security controls.

## 30. Verification: checking actual artifacts, not just configs

### 30.1. Correct config does not guarantee correct runtime behavior

An `application-prod.yml` may set safe logging while the service receives an environment override or library-specific TRACE logger. Cross-check effective configuration, actual emitted logs, and deployed versions in test/synthetic environments. Never record secrets when inspecting effective configs.

### 30.2. Artifact manifest

```yaml
diagnostic_artifact_manifest:
  artifact_ref: DBG-ARTIFACT-TEST-017
  incident_ref: INC-TEST-017
  source_service_ref: assessment-service
  source_version_ref: release-2026-11
  environment: production
  capture_type: JVM_HEAP_DUMP
  captured_at: "2026-11-30T09:10:00Z"
  classification: RESTRICTED
  vault_ref: RESTRICTED-DIAGNOSTIC-VAULT
  approved_investigators_ref: JIT-INC-TEST-017
  retention_policy_ref: SHORT_LIVED_INCIDENT_ARTIFACT
  content_integrity_ref: DIGEST-REFERENCE-NOT-RAW
  review_state: RESTRICTED_STORAGE_VERIFIED
  external_transfer: NONE_APPROVED
```

All values are synthetic. A manifest is metadata; actual object IAM, bytes, access history, expiry policies, and copy inventories must be verified separately.

### 30.3. Object audit

A check should verify:

- Object exists in the intended bucket/prefix.
- No public ACL/bucket policy.
- Expected encryption/key controls.
- Classification/owner/retention/hold metadata.
- JIT role permissions and access logs.
- Replication/object versioning.
- Local temporary copy disposition.

### 30.4. Content verification differs from file-integrity verification

A SHA-256 digest detects file tampering, not whether the file contains emails/secrets. For structured logs, run allowlist/schema scans; for hard-to-inspect binaries, keep them restricted and review derived exports. Never stamp `anonymized=true` from a file checksum.

### 30.5. End-to-end capture test

```text
Given:
  synthetic PII canary in a test JVM/cache
  capture request without approved incident

When:
  operator tries heapdump and shared upload

Then:
  unauthorized capture/download is denied
  normal logs do not contain canary
  no unmanaged local artifact persists
  safe audit event records denial

Given:
  approved scoped test capture

When:
  executor captures and uploads

Then:
  restricted vault holds artifact
  unauthorized readers cannot access
  expiration/deletion workflow is scheduled
  actual upload and cleanup are verified
```

### 30.6. Readback/byte-level checks

For JSON logs, validate nested keys/values and unexpected properties; for screenshots/docs, check embedded metadata; for heap/core dumps, do not assume arbitrary sanitizers work. Tests should use synthetic values and not dump real production artifacts into CI just to assert absence.

### 30.7. Protect test failure outputs

A failing assertion can print actual bytes into a JUnit report, turning a privacy test into a PII leak. Assertions should record only safe finding/count/path codes; if raw evidence is needed, store it in a restricted test vault with a TTL.

### 30.8. Verification scope

Every `PASS` must state:

- Capture method/tool/version.
- Environment/source/service/time.
- Principal and access path.
- Artifact/sink actually inspected.
- Coverage of formats, replicas, and vendors.
- Known limitations.

Never declare “no PII anywhere in the system” just because one structured log test passed.

## 31. Metrics and operational monitoring

### 31.1. Governance vs effective controls

| Metric | Meaning | Limitations |
| --- | --- | --- |
| `debug_capture_requests` | Number of capture requests | Says nothing about payload contents |
| `unapproved_capture_denials` | Insufficient authority blocked | Does not prove every route blocks |
| `restricted_dump_inventory_count` | Known assets | May miss manual captures |
| `orphan_temp_artifact_count` | Upload/cleanup failures | Scanners have limited coverage |
| `expired_dump_count` | Artifacts past due for disposition | Does not prove purge finished |
| `public_dump_acl_findings` | Exposure via storage policy | Does not prove download occurred |
| `raw_value_log_findings` | Sensitive values in scanned logs | False negatives/unscanned sinks |
| `capture_duration_overrun` | Exceeded approved time window | Does not quantify exposed data |
| `vendor_transfer_count` | Recorded transfers | Missing/manual exports may be unseen |
| `unverified_disposition_count` | Deletions not yet verified | Not automatically noncompliance |
| `debug_feature_flag_age` | Capture left enabled past window | Does not prove traffic occurred |
| `restricted_artifact_access_count` | Who viewed artifacts | Depends on log coverage |

### 31.2. Defining coverage

Never report “0 debug dumps exposed” after scanning one bucket while ignoring local disks, pods, sidecars, laptops, CI, SIEM, DLQs, support tickets, and vendors. For example:

```text
known services: 14
verified diagnostic storage locations: 10
legacy/unknown locations: 4
public ACL violations in verified locations: 0
overall system coverage: PARTIAL
```

Figures are synthetic. Zero findings applies strictly within the verified scope.

### 31.3. Alert triggers

Alert on:

- Unexpected heap/core dump creation in production.
- Diagnostic artifact written to an unapproved bucket.
- New public ACL/sharing permission.
- TRACE/body logging enabled past approved duration.
- Outbound vendor transfer without approval.
- Artifact retention expired without disposition.
- Repeated capture/quota overruns.
- Sensitive canary appearing in default logs/CI reports.

### 31.4. Alert data minimization

Never print raw matched emails/tokens in an alert “as proof.” Send safe `eventCode`, `artifactRef`, `sinkRef`, and a protected `evidenceRef`; reviewers open the case under separate permissions. Alert channels are data destinations too.

### 31.5. Periodic reviews

Review auto-capture flags, Actuator exposure, database dump users, CI artifacts, APM SDK integrations, broker DLQs, vendor support configs, backup mappings, and storage IAM. Writing a policy once does not guarantee debugging behavior stays unchanged after product upgrades.

### 31.6. Drift detection

A new release can enable HTTP client `FULL` logging or add a custom JFR event holding email. CI/config diff reviews and runtime safe canary tests catch drift; do not check logger names alone.

### 31.7. Prioritization

Remediation priority order:

1. Public or broadly shared raw heap/core/DB dumps.
2. Credentials appearing in dumps/logs.
3. Full HTTP/SQL/body capture in production.
4. DLQs/CI/third-party logs with excessive PII.
5. Old orphan files/unknown retention.
6. Metadata/config gaps that have not yet created exposure.

This is a reference order; actual severity depends on impact, reachability, evidence, and actual data.

### 31.8. Reporting without hiding unknowns

```yaml
debug_control_review:
  review_ref: DBG-REVIEW-TEST-Q4
  known_capture_routes:
    - spring-service-logs
    - jvm-profiling
    - database-export
    - kafka-dlq
  unobserved_routes:
    - legacy-support-snapshot-tool
  verified_controls:
    - restricted-heap-vault
    - no-default-http-body-logging
  remaining_findings:
    - unverified-local-temp-cleanup
  review_state: PARTIAL
```

Never promote `review_state=PASS` while legacy tools or cleanup steps lack evidence.

## 32. Incident response when dumps or diagnostic data are exposed

### 32.1. Indicators

- `heap.hprof` posted in a public ticket.
- Full `pg_dump` sitting in a shared object bucket.
- Logs holding tokens/PII from DEBUG/TRACE being left on.
- Customer-submitted HAR containing `Cookie`/`Authorization`.
- Support vendor receiving raw dump without transfer approval.
- Raw DLQ messages readable by unrelated consumers.
- Capture tool leaving orphan files in a shared host directory.
- Incident report containing screenshots of learner records.

### 32.2. Workflow

```mermaid
flowchart TD
    D["Detect suspected diagnostic exposure"]
    SC["Identify artifact type/source/version/content risk"]
    CON["Contain access and stop unsafe capture routes"]
    E["Preserve minimum protected evidence"]
    MAP["Inventory copies, readers, recipients, backups"]
    A["Assess confirmed vs possible disclosure"]
    FIX["Fix capture, ACL, credentials, redaction, policy"]
    TEST["Verify safe controls + actual artifacts"]
    OBL["Review notification, contract, retention/hold"]
    POST["Postmortem and regression controls"]
    D --> SC --> CON --> E --> MAP --> A --> FIX --> TEST --> OBL --> POST
```

Containment (revoking access, disabling logging, isolating buckets, rotating leaked credentials) can run in parallel with evidence preservation; never wait for complete analysis before stopping an active leak.

### 32.3. Exposure ≠ confirmed access

| Evidence | Interpretation |
| --- | --- |
| Bucket policy public | Improper access path existed |
| Access logs show download | Request/download evidence within log coverage |
| Log absence with sampling | Cannot conclude zero access occurred |
| URL expired | Link access ended within specific scope |
| File removed | Does not prove offline/backups/vendor copies gone |
| Secret in dump | Potential credential exposure; evaluate rotation |
| Redacted summary published | Does not prove raw original was never shared |

### 32.4. Content and impact scope

With heap/core dumps, listing every piece of PII/secret may be difficult if analyzers lack authority to scan all objects. Use source process/data inventories, restricted expert analysis, and explicit uncertainty statements. Never create batches of raw extracts inside generic incident tickets.

### 32.5. Secret rotation

If heap/HTTP captures contain access/refresh tokens, API keys, or signed URLs with unauthorized access risk, consider revoking/rotating via owners and incident policy. Check rotation side effects; never share original secrets in coordination emails.

### 32.6. Cleanup across stores

Handle primary dumps, local workstations, CI job artifacts, issue tracker attachments, APM/log sinks, DLQs, mirrors, backups, vendor copies, and cached previews. Any location blocked from immediate deletion by retention/holds needs restricted access and a documented exception.

### 32.7. Notification/legal obligations

Breach notification, evidence preservation, personal data handling, and cross-border transfer obligations depend on law, contracts, controller/processor roles, and data types. Never set a single universal deadline; security/privacy/legal owners determine applicable rules.

### 32.8. Postmortem outcomes

Solid incident closure covers scope/evidence/unknowns, containment, artifact inventory/lineage, corrected permissions and retention, tests, owners, re-review triggers, and lessons learned. Never stop at “disabled debug” while old files still linger outside the vault.

## 33. Common pitfalls and anti-patterns

| Pitfall | Problem | Right approach |
| --- | --- | --- |
| “It's just a debug dump so no classification needed.” | May contain production data | Treat as derived data asset |
| “`.log` files aren't PII copies.” | Logs hold raw values/IDs | Data inventory, minimization |
| “Heap dump equals thread dump.” | Heap holds object graphs; thread dump mostly stacks/states | Classify by artifact type |
| “Thread dumps never contain PII.” | Thread names/contexts may hold IDs | Safe naming and review |
| “JFR is always safe because it's just performance.” | Custom events/metadata can be sensitive | Review settings/event fields |
| “Core dumps are just stack traces.” | Can hold full process memory | `RESTRICTED` controls |
| “`HeapDumpOnOOM` is just a performance flag.” | Can emit huge files with PII | Capture storage/policy review |
| “Dumps in `/tmp` vanish immediately.” | Backups/mounts/orphan files persist | Verified cleanup/TTL |
| “Leaving debug on by mistake is fine.” | Continuous broad collection | Time-bound flags/rollback |
| “Regex-replacing emails in HPROF cleans it.” | Binary format/object graph/other secrets | Derive safe summaries in vault |
| “Class histograms reveal who leaked.” | Aggregates aren't identity records | Use for structural root cause |
| “No email pattern means the dump is safe.” | QIs/secrets/encoded/nested values | Conservative classification |
| “Encrypted at rest means raw dump can be shared.” | Authorized recipients read plaintext | Need-to-know transfer policy |
| “Bucket is private because of its name.” | IAM/ACLs may still be public | Verify effective permissions |
| “A signed URL is a harmless link.” | Bearer capability within TTL | Restrict/log redaction/revoke |
| “Expired link means all copies are deleted.” | Offline/backup/vendor copies retained | Track known copies/limits |
| “Production access equals dump download right.” | Debug captures span tenants/secrets | Separate case-scoped approval |
| “One tenant A case authorizes full process dump.” | Process holds multi-tenant data | Review broader capture |
| “Break-glass skips all auditing.” | Invites privileged capture abuse | Time-bound and retrospective review |
| “An approval form means the executor enforces it.” | Callers can spoof fields | Trusted runtime policy checks |
| “HTTP `X-Debug` can toggle capture.” | Client-controlled header | Trusted operational flags |
| “Password-protecting debug endpoint suffices.” | Role/network/audience gaps | Restrict mgmt plane + tests |
| “Actuator is always public by default.” | Availability/exposure varies by config/version | Verify actual endpoints |
| “Actuator env sanitizes, so safe to expose.” | Custom secrets/metadata can leak | Authn, limited exposure |
| “Loggers endpoint only changes levels so low risk.” | Can turn on TRACE raw values | Restrict write/expiry |
| “SQL `show_sql` always logs bind params.” | Logger/version semantics vary | Inspect effective settings |
| “Prepared statements prevent all PII logging.” | Drivers/ORMs/proxies can log binds/errors | Audit actual emitted logs |
| “An NPE needs a full prod database.” | Reproducible with synthetic data | Least-invasive debugging |
| “Schema-only `pg_dump` is always public.” | DDL/comments/secrets can be sensitive | Schema review |
| “`EXPLAIN ANALYZE` does not run the query.” | It executes the statement | Assess impact and permissions |
| “CSV without email is anonymous.” | QIs/rare patterns/free text remain | Risk review and projection |
| “Copying prod to staging makes it test data.” | Remains production-derived | Synthetic/approved transform |
| “Changing names in a DB clone cleans it.” | Scores/timestamps/notes remain linkable | Stronger de-id or synthetic |
| “JUnit failure messages hold no data.” | Assert diffs/`toString` print raw objects | Safe assertions and fake fixtures |
| “CI masker catches every secret.” | Encodings/fragments/paths can slip | No secret output, tests, and ACLs |
| “Snapshot tests carry no privacy risk.” | May commit real responses | Synthetic snapshots |
| “HAR only holds timing.” | Can hold cookies, bodies, URLs | Review/redact/restrict |
| “TLS PCAP holds nothing.” | Metadata and decrypted capture points | Point-specific assessment |
| “IPs are never personal data.” | Can link subjects/context | Classification/context |
| “Blurring one frame of a recording is enough.” | Other frames/metadata/notifications | Controlled capture and QA |
| “DLQ holds only error codes.” | Many systems store raw events | Protected quarantine |
| “Masked Kafka body means safe.” | Keys/headers/changelogs remain | Check entire envelope |
| “Old replays do not affect deletions.” | Can resurrect deleted records | Tombstone/reconciliation |
| “Vendor support portal means upload is allowed.” | Contract/purpose/region unapproved | Transfer approval |
| “Safe app logs mean proxy/APM are safe.” | Multiple capture points exist | End-to-end inventory |
| “Clicking Delete means purge verified.” | Backups/versions/replicas unclear | Per-target evidence |
| “Legal hold means keep everything forever.” | Specific scope/authority/purpose | Governed preservation |
| “No access logs means nobody downloaded it.” | Sampling/retention gaps | Report uncertainty |
| “More detailed audits mean logging raw payloads.” | Audit itself becomes a dump | Safe references/reason codes |
| “Unscannable binary means clean.” | Unsupported is not safe | `UNKNOWN`/`RESTRICTED` |
| “Hash digest proves no PII inside.” | Digest proves integrity only | Content/policy verification |
| “One canary test passing covers all routes.” | Scope/copies may be missed | Coverage and negative tests |
| “Capture success means investigation finished.” | Requires analysis, storage, lifecycle | Separate states |
| “Turning off logging fixes old files.” | Historical artifacts persist | Incident/copy remediation |

## 34. Frequently asked questions

**Q1. What is debug dump control?** Controlling the decision, scope, contents, permissions, storage, sharing, retention/deletion, and auditing of diagnostic artifacts—not merely setting log levels.

**Q2. Why are heap dumps sensitive?** The JVM heap can hold objects/buffers/caches/strings containing PII, secrets, session state, and multiple tenants; raw HPROF files must be protected as derived data copies.

**Q3. Are heap dumps and thread dumps the same?** No. Heap dumps capture object graphs; thread dumps primarily capture threads/stacks/locks, though thread names and metadata can still be sensitive.

**Q4. Is JFR safer than a heap dump?** A properly configured profile can contain less raw data, yet is not automatically safe; event settings/custom fields and metadata must be reviewed.

**Q5. How do core dumps differ from Java heap dumps?** Core dumps typically include OS-level process memory/state, which can extend beyond the managed heap; formats/triggers differ and risk must be assessed separately.

**Q6. Should automatic heap dumps on OOM be enabled?** Only after configuring protected paths, permissions, quotas, owners, TTLs, incident controls, and availability impact—never globally by default.

**Q7. If metrics are enough to debug, is a raw dump needed?** No. A least-data approach prefers the minimum evidence that answers the hypothesis; over-dumping creates unnecessary copies and risk.

**Q8. When might a full heap be necessary?** When lower-data options cannot reveal root cause, backed by source/incident approval and restricted storage/analysis.

**Q9. Does renaming to `.txt` or compressing reduce classification?** No. Format changes or compression do not remove information.

**Q10. Why not regex-replace PII in an HPROF file?** Binaries have object graphs/offsets, encoded/nested values, and secrets; regex can miss values or corrupt the format. Exporting derived sanitized findings is far more reliable.

**Q11. Can thread names expose emails?** Yes, if an app names a thread `send-learner-email`; thread dumps/loggers/profilers can print it. Use generic thread names.

**Q12. Do object histograms need protection?** They can be less sensitive than heaps yet still expose architecture/counters; classify by context/recipient.

**Q13. Can an operator with production admin access automatically view every dump?** Not by default. Case-scoped JIT/SoD and auditing govern actual need.

**Q14. What does break-glass mean?** An emergency exception process with authority/scope/audit/review/expiry—never permission to bypass all policies.

**Q15. Can users trigger capture via request headers?** No. Client-supplied headers are not authorization and can be abused; use a trusted control-plane.

**Q16. Is Spring Boot Actuator `heapdump` public by default?** Availability/exposure depends on dependencies, version, and configuration. Never assume; inspect effective endpoints and protect the management plane.

**Q17. What is the risk of Actuator's `loggers` endpoint?** An actor with write access can enable verbose logging, leaking raw data; restrict access, enforce expiry/rollback, and audit.

**Q18. Does Hibernate `show_sql` always log bind values?** No. SQL statements and bind-value logging are separate categories/configs depending on version; inspect actual logs when enabling TRACE.

**Q19. Do parameterized SQL queries prevent all PII logging?** No. Drivers, ORMs, or proxies can still log bound parameters or exception messages.

**Q20. Should request bodies be logged just to debug 500 errors?** Not by default. Use safe `requestRef`/`errorCode`/route templates/latency; enable raw capture only when approved and scoped.

**Q21. Can exception messages leak tokens?** Yes, if libraries/apps embed tokens/URLs/inputs in messages. Avoid echoing full messages to clients or default sinks.

**Q22. Why is Java record `toString()` risky in logs?** It prints all components, potentially including PII/secrets. Never log raw objects; log safe fields.

**Q23. Can MDC leak across requests?** If not cleared in thread pools/async contexts, a previous request's data can attach to subsequent logs; enforce context hygiene.

**Q24. What is sensitive inside a HAR?** Cookies, `Authorization` headers, URLs, request/response bodies, and user actions; use synthetic data or review before sharing.

**Q25. Is a TLS-encrypted PCAP completely safe?** No. Traffic metadata remains sensitive, and captures at decrypted points contain plaintext; review the capture point.

**Q26. Why keep signed URLs out of tickets?** They can act as bearer download capabilities throughout their TTL. Recipients can access data beyond scope.

**Q27. Can DB schema-only dumps be shared freely?** Review first; DDL/comments/defaults/functions can still expose secrets/architecture.

**Q28. Is production `pg_dump` suitable for testing?** Not by default. Prefer synthetic data; if production-derived data is needed, require authority, projection/transform/retention, and a restricted environment.

**Q29. Does `EXPLAIN ANALYZE` only read the plan?** It executes the statement; it can alter data or impact performance, so evaluate impact and permissions.

**Q30. Can Kafka DLQs hold PII?** Yes, they can store entire original events and headers; apply matching classification/ACLs/TTLs and use protected quarantine.

**Q31. If a Kafka body is redacted, are keys safe?** Not necessarily; keys/headers/routing metadata can still carry linkable identifiers or secrets.

**Q32. Why can test failures expose PII?** Assertion diffs/`toString`/snapshots/JUnit reports can dump raw expected/actual data.

**Q33. Can one production learner record be used as a fixture?** Not by default. Use synthetic data; production-derived records retain PII/QIs even after renaming.

**Q34. Do source dumps and debug copies share the same retention?** Not necessarily; each purpose/data asset follows owner/legal/contractual policy, though debug copies must never be kept indefinitely without basis.

**Q35. Is deleting the file from the primary bucket enough?** No. Account for versions, replicas, backups, local downloads, vendor copies, and other sinks.

**Q36. Does `DELETE_REQUESTED` prove purge?** No. Verify per target with the proper principal/scope; revoking access is not physical erasure.

**Q37. Can raw dumps be kept under legal hold?** Yes, with proper authority and scope; keep them restricted, reviewed, and barred from unrelated uses.

**Q38. Can vendors receive raw heaps via support portals?** Only with transfer authority/contracts/region/retention checks and no viable lower-data alternative; never by default.

**Q39. What if a core dump cannot be scanned?** Conclude `UNKNOWN`/`RESTRICTED`—never downgrade just because no PII was detected.

**Q40. Does empty access logging mean an artifact was never downloaded?** No. Logs can have coverage/sampling/retention gaps; state clearly what cannot be known.

**Q41. Does a hash prove a dump is safe?** Hashes verify integrity; they prove neither content classification nor authorization.

**Q42. What should happen when a token is discovered in a dump?** Contain, preserve evidence, check exposure/copies, and rotate/revoke secrets per risk/owner; never paste tokens into reports.

**Q43. How do we debug without printing raw payloads?** Safe reason codes, `requestRef`, metrics, synthetic fixtures, bounded traces/profiling, and case-scoped restricted analysis when truly needed.

**Q44. Does dump control affect availability?** It can; full heap/core/PCAP captures carry CPU/disk/network overhead. Pre-capture impact checks and quotas are part of control.

**Q45. Can external AI analyze dumps?** That is a transfer/secondary processing path requiring authority and provider controls; prefer synthetic or safe minimal derived data first.

**Q46. Does “0 failed tests” prove zero leaks?** Only across tested routes/sources/versions; unknown sources and hard-to-inspect binaries must still be documented.

**Q47. How should local dumps be handled if upload fails?** Follow controlled retry/cleanup policy, alert the owner, and never leave orphan files on shared volumes.

**Q48. Should dump downloads be audited?** Yes per risk policy, recording `artifactRef`, `caseRef`, action, actor, timestamp, and outcome; audits need no raw dump contents.

**Q49. Can all developers be granted access to the entire dump vault?** That violates least privilege for restricted artifacts. Use JIT/case-scoped grants and protected analysis.

**Q50. What matters most when starting implementation?** Inventory capture points, disable broad raw logging, establish a least-data decision/approval flow, set up restricted storage + retention, and run real synthetic tests.

## 35. Practice exercises

Assume a learning platform with Spring Boot, PostgreSQL, Kafka, object storage, Kubernetes, CI/CD, APM, and an external support vendor. Records include learners, exams, contact info, support tickets, credentials, and model inference results. Perform all exercises **using only synthetic fixtures and authorized test environments**; never collect raw production data or run profiling capable of causing outages without authorization.

### 35.1. Knowledge and risk modeling

1. Define debug dump control and list every artifact type in the learning system.
2. Compare structured logs, thread dumps, heap dumps, JFR, and OS core dumps.
3. Identify cases where a thread dump can contain indirect PII.
4. Assess the risk when an HPROF contains Java `String` objects from auth tokens/caches.
5. Explain why log files and incident screenshots are also data assets.
6. Build a threat model for debug capture from a production pod to a workstation.
7. List trust boundaries and permissions required at each boundary.
8. Explain why `UNKNOWN`/`UNINSPECTABLE` cannot mean safe.
9. Compare sensitivity of an object histogram vs a full heap snapshot.
10. Describe cross-tenant risk when capturing a shared JVM process.
11. Design a least-invasive decision matrix for HTTP 500, OOM, and deadlock.
12. Distinguish suspected exposure from confirmed unauthorized download.
13. Classify a rowless SQL schema dump containing comments and functions.
14. Explain why a hashed `learnerRef` in an artifact remains linkable.
15. Draft an approval request covering hypothesis, scope, impact, and retention.

### 35.2. Spring Boot, JVM, and diagnostics

16. Design a safe error DTO containing no exception details/raw payloads.
17. Write a safe log event for `ASSESSMENT_PROCESSING_FAILED`.
18. Create a synthetic Java record with email and demonstrate `toString()` risk.
19. Design a rule forbidding raw object logging in the default sink.
20. Test that MDC does not carry `learnerRef` across two async requests.
21. Describe JVM flags that emit heap dumps on OOM and path risks.
22. Compare metrics/histograms/JFR against full HPROF on utility/risk.
23. Design a JFR custom event holding only safe categories/counts.
24. Place a synthetic canary in a thread name to test PII detection.
25. Design a pre-production assessment of capture CPU/disk impact.
26. Review Spring Boot Actuator exposure and management network access.
27. Design tests blocking unauthenticated calls to `heapdump`/`loggers` endpoints.
28. Explain why `env`/`configprops` sanitization does not replace authz.
29. Detect cases where dev profiles or verbose debugging accidentally deploy to prod.
30. Design rollback/expiry for hot logger-level changes.

### 35.3. HTTP, SQL, messaging, and files

31. Create a synthetic POST assessment body with fake email/answer and ensure it is not logged.
32. Design a filter logging `routeTemplate`/status/`requestRef`/latency without body.
33. Verify actual HTTP client retry exceptions contain no tokens.
34. Create a synthetic HAR with fake Cookie and signed URL; test export safety.
35. Distinguish TLS-encrypted PCAP from decrypted proxy capture.
36. Design a network capture scoped to relevant flow metadata/time window.
37. Write SQL testing distinct attempts on synthetic learners without copying production.
38. Explain why `EXPLAIN ANALYZE` requires evaluating execution impact.
39. Describe what database dumps and schema-only dumps can still leak.
40. Design a test DB fixture with multiple attempts, foreign keys, and tenant collisions.
41. Design a safe diagnostic event for failed Kafka message processing.
42. Inspect keys, headers, payloads, and DLQs by classification.
43. Test re-driving a legacy event and verify deleted subjects are not resurrected.
44. Create a fake screenshot/PDF with hidden metadata and test release review.
45. Design controls preventing browser recordings from capturing other tabs.

### 35.4. CI, access, and lifecycle

46. Use a synthetic entity to verify failed assertions do not print raw data.
47. Design a CI artifact upload allowlist preventing auto-upload of full dumps.
48. Test a fake secret in shell debug output and detect it in a protected test sink.
49. Design JIT access for a specific dump with automatic expiry.
50. Separate permissions for capture operators, investigators, privacy reviewers, and auditors.
51. Design diagnostic vault metadata/ACLs/encryption/retention.
52. Describe local temp file handling if upload fails.
53. Design object versioning/backup inventory when deleting dumps.
54. Distinguish access revoked, logically absent, purge confirmed, and unknown copy.
55. Write a snapshot restore runbook that does not recreate deleted artifacts.
56. Design approval/contract terms for a vendor receiving derived safe findings.
57. Simulate an external upload request lacking authority and test denial.
58. Design safe audits for `CAPTURE_REQUESTED` and `DELETION_VERIFIED`.
59. Explain holds vs retention expiry vs secondary-use restrictions.
60. Design incident response when a raw heap appears in a public ticket.
61. Evaluate rotating secrets based on actual exposure vs hypothetical presence.
62. Design coverage metrics spanning local disks, buckets, CI, logs, DLQs, and vendors.
63. Test a scanner unable to inspect a core dump; report `UNKNOWN`.
64. Create a regression test catching Spring logger default config drift.
65. Report test statuses `PASS`/`FAIL`/`UNKNOWN` with scope and evidence.

### 35.5. Integrative mini-lab

1. Build a Spring Boot test service with synthetic learner/assessment objects in memory.
2. Implement safe structured logging with `requestRef`/`errorCode`/latency, no full DTOs.
3. Trigger a fake error and assert responses/console/test reports omit the synthetic email.
4. Create a rule map: `SAFE_METRICS`, `BOUNDED_JFR`, `RESTRICTED_HEAP`, `DB_SAMPLE`.
5. Build a synthetic approval registry and role check for capture requests.
6. Test a client sending `X-Debug-Approved`; ensure it is ignored.
7. Create a dummy artifact (no real heap) inside restricted test storage.
8. Verify effective ACLs: scoped investigator allowed, ordinary developer denied.
9. Test expired approvals and target instance mismatches.
10. Record artifact manifest and safe audit refs with zero raw payloads.
11. Simulate an upload failure; verify orphan temp artifact is detected and cleaned.
12. Test retention expiry/deletion requests and verify postconditions under the proper role.
13. Simulate an uninspected backup copy; overall status must be `PARTIAL`/`UNKNOWN`.
14. Create a synthetic Kafka DLQ event with a fake token; log `reasonCode` without payload.
15. Trigger a JUnit assertion failure on a synthetic DTO and verify reports dump no values.
16. Simulate a vendor transfer sending only safe histogram/timing findings.
17. Write an incident report distinguishing possible exposure from confirmed access.
18. Summarize residual risks, coverage, limitations, and next owner.

### 35.6. Evaluation criteria

A submission passes when:

- Every capture has clear purpose, owner, target/type/scope, and authority.
- Lower-data paths precede full dumps, with zero default raw logging.
- Synthetic reproduction is used wherever possible.
- Captures/metadata are classified, and unknowns receive conservative handling.
- Artifact storage is isolated with JIT IAM, encryption/transfer controls, and retention/audits.
- Logs/CI/DLQs/headers/screenshots leak no raw credentials or PII.
- Tests verify capture denial, source → vault → analyst flow, and lifecycle.
- Capture created, uploaded, available, analysis complete, and deletion verified are distinct states.
- Purge or “nobody read it” is never claimed where evidence coverage is missing.
- Legally required data/evidence is never lost.

## 36. Debug dump control implementation checklist

### A. Inventory and classification

- [ ] Inventoried logs, traces, heap/thread/JFR/core dumps, DB dumps, and SQL traces.
- [ ] Inventoried HTTP/HAR/PCAP captures, message dumps/DLQs, screenshots, and test reports.
- [ ] Inventoried capture agents, scripts, Spring Actuator, APM/proxies, and vendor tools.
- [ ] Mapped data sources, environments/tenants, and potential PII/secrets.
- [ ] Classified dump artifacts, including `RESTRICTED`/`UNKNOWN`.
- [ ] Linked source → capture → storage → analysis → copies via lineage.
- [ ] Never relied on file extensions, `tmp` prefixes, or bucket names to infer safety.
- [ ] Never relied on “no PII pattern matched” as proof of cleanliness.
- [ ] Assigned owners/stewards/incident references for sensitive artifacts.
- [ ] Classified audit/catalog metadata.

### B. Before capture

- [ ] Defined a concrete investigative question/hypothesis.
- [ ] Considered metrics, stacks, class histograms, and synthetic tests before raw dumps.
- [ ] Specified capture type and process/service/tenant/time scope.
- [ ] Obtained required authority and review, including break-glass policy.
- [ ] Bound approval to target/instance/version, not a vague service name.
- [ ] Blocked client HTTP headers/queries from triggering raw dumps.
- [ ] Enforced JIT/least privilege, SoD, TTL, and auditing.
- [ ] Assessed CPU/IO/disk/outage risks, quotas, and kill switches.
- [ ] Designated an approved storage destination, never public/shared local paths.
- [ ] Recorded explicit external transfer denial/approval.

### C. Spring Boot/JVM and runtime

- [ ] Disabled default logging of full request/response DTOs/entities.
- [ ] Prevented exception messages/stack traces from echoing raw PII/secrets to public sinks.
- [ ] Reviewed Hibernate SQL/bind logging by version and effective config.
- [ ] Kept emails/tokens out of MDC/trace baggage and cleaned up on thread reuse.
- [ ] Configured ACLs/quotas/retention on JVM heap dumps/`HeapDumpPath` if enabled.
- [ ] Excluded unnecessary subject IDs/emails from thread names.
- [ ] Reviewed JFR settings/custom events to avoid capturing raw fields.
- [ ] Restricted access and retention on OS core dumps/process env captures.
- [ ] Exposed Actuator/management endpoints only per policy, with authz and network boundaries.
- [ ] Time-bound and audited write access to the `loggers` endpoint.
- [ ] Verified DevTools/profilers are not accidentally active in production.
- [ ] Tested safe diagnostic DTOs and structured event allowlists.

### D. Database, network, and messaging

- [ ] Avoided copying full production DBs when synthetic data suffices.
- [ ] Assigned separate purpose/owner/ACL/retention to `pg_dump`/schema-only/CSV exports.
- [ ] Kept SQL query samples/profilers from writing raw bind values to shared logs.
- [ ] Restricted `EXPLAIN ANALYZE` to cases where execution impact is understood/permitted.
- [ ] Audited HTTP headers/cookies/queries/bodies/caches across all proxies/agents.
- [ ] Sanitized or restricted HARs/screenshots/screen recordings prior to sharing.
- [ ] Evaluated PCAP capture points and decrypted content risks.
- [ ] Kept signed URLs/credentials out of tickets/logs/capture metadata.
- [ ] Classified and restricted capture on Kafka keys/headers/payloads/DLQs.
- [ ] Prevented replays/restores from resurrecting validly deleted data.
- [ ] Gave quarantines dedicated TTLs/access rather than turning them into broad log sinks.

### E. CI/test data and external vendors

- [ ] Prioritized synthetic fixtures in unit/integration tests.
- [ ] Prohibited committing production snapshots or dumps containing real data.
- [ ] Prevented JUnit/assertions/test reports from printing raw inputs/entities.
- [ ] Audited CI artifact allowlists and retention/access controls.
- [ ] Prevented secrets from printing in verbose shell logs/command arguments.
- [ ] Enforced TTLs and failure-safe cleanup on test DB/container volumes.
- [ ] Permitted vendor transfers only with valid purpose/contract/region/approval.
- [ ] Prohibited uploading raw dumps to external AI/tools by default.
- [ ] Maintained recipient/expiry/disposal evidence within scope for all external copies.
- [ ] Documented vendor access details and limitations honestly.

### F. Storage, deletion, and audit

- [ ] Protected the restricted vault with IAM, encryption, network, and sharing policies.
- [ ] Kept PII/secrets out of object names/paths.
- [ ] Verified capture upload integrity and effective storage ACLs.
- [ ] Audited create/read/download/share/delete events using safe refs.
- [ ] Detected orphan local files and failed partial uploads.
- [ ] Enforced TTL/retention reviews/hold behavior by data category.
- [ ] Never assumed primary deletion purged all replicas/backups.
- [ ] Reconciled restores against the authoritative deletion/hold ledger.
- [ ] Distinguished `REVOKED`/`LOGICALLY_ABSENT`/`PURGE_CONFIRMED`/`UNKNOWN_COPY`.
- [ ] Separated audit metadata retention from raw artifacts without storing full dumps.

### G. Testing, operations, and incidents

- [ ] Negative-tested unauthorized actors/tenants/capture types/targets/time windows.
- [ ] Positive-tested authorized bounded captures and JIT analysis.
- [ ] Verified synthetic canaries never leak into default logs/CI/DLQs/alerts.
- [ ] Tested actual configs, serializer/agent versions, and emitted logs.
- [ ] Verified uninspectable binary artifacts stay `RESTRICTED`.
- [ ] Tested retention/deletion/restore with per-target evidence.
- [ ] Monitored for unexpected heap/core captures and public ACL drift.
- [ ] Alerted when verbose logging exceeds approved windows.
- [ ] Tracked counts of unknown/unobserved capture routes without hiding coverage gaps.
- [ ] Maintained an incident response plan for exposed debug artifacts or credential leaks.
- [ ] Coordinated with privacy/legal when breaches/holds/vendor transfers apply.
- [ ] Recorded **artifact, source, time, principals, recipients, copies, and unverified portions** in every conclusion.

## 37. Takeaways

**Debug dump control is not meant to ban troubleshooting, but to ensure troubleshooting does not create an ungoverned parallel store of sensitive data.** A heap/core dump, full SQL export, HAR, PCAP, DLQ entry, or CI failure artifact can hold personal data and secrets; a “debug” filename, “temporary” directory, or “bug-fixing” purpose does not alter classification, authorization, or retention.

For the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, remember the control chain: **define the investigative question → select the lowest-data method → assess source/classification/tenant scope → approve bounded, owner-backed capture → capture strictly inside the designated boundary → store restricted, encrypted, JIT, and audited → analyze in a controlled environment and export only minimal findings → manage local copies, broker/CI/APM/vendor backups → enforce retention/hold/deletion/restore reconciliation → test with synthetic data and report coverage/uncertainty completely**.

Specifically:

1. **Heap/core dumps can contain raw runtime data**; never declare them safe after regex replacement or compression. Whenever possible, export only object histograms, performance metrics, safe stack summaries, and evidence refs.
2. **Debug logging spans multiple layers**: Spring, Hibernate, gateways, APM, HTTP clients, message brokers, and CI. A service with raw request logging disabled can still be captured by a proxy or DLQ.
3. **An action is not an outcome**: Capturing does not mean safely uploaded; `DELETE_REQUESTED` does not mean purged; absent access logs do not prove zero reads; a passing synthetic test protects only the tested scope.

**Reference guidance:** Official documentation for JVM/Java Flight Recorder/JDK diagnostic commands, Spring Boot Actuator and logging, Spring Security, Hibernate, PostgreSQL `pg_dump` and query profiling, Kubernetes/container runtimes, Kafka/AMQP/CDC, OWASP Logging/Authorization/Data Protection Cheat Sheets, the NIST Privacy Framework, and security incident response/data sanitization guidance. Code/SQL/YAML/JSON/Mermaid examples, references, values, and scenarios in this lesson are **for learning purposes only**, and do not constitute production configurations, compliance attestations, or instructions for unauthorized collection. Before applying in practice, verify versions, effective permissions, actual runtime behavior, contracts, and applicable laws/regulations.
