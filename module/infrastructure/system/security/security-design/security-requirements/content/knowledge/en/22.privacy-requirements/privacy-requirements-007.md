# Data portability

## 1. From Data Control Rights to System Requirements

Data portability is the ability to receive data in a reusable format and transmit it to another system or recipient within a defined scope. A report download satisfies this goal only if the data matches scope, is structured, preserves meaning, and can be processed by another system.

In the **Privacy requirement** chapter, this is simultaneously a product requirement and a data-protection problem. Export packages typically aggregate diverse personal information scattered across services. If delivered to the wrong person, scope, or destination, a user empowerment feature becomes a bulk exfiltration vector.

Design must turn "users can take their data elsewhere" into verifiable answers:

- Who may request, for which subject, and within what scope?
- Which data is included, excluded, or handled specially?
- Does the format preserve types, relations, and semantics for reuse?
- At what cutoff point is data frozen, and how are missing parts detected?
- Who may download or receive directly, for how long, and under what verification?
- How do we prove completion without leaking extra data into logs, notices, or temp files?

This lesson uses a multi-tenant online learning platform as an example. Learners want their profile, saved course lists, and activity data within approved scope for use in another service. IDs, timeframes, and thresholds here are design examples, not mandatory standards for every organization.

## 2. Defining Scope Before Designing the Export Button

### 2.1. Distinguishing Related Needs

| Need | Purpose | What Must Not Be Inferred |
| --- | --- | --- |
| Data subject access | Inform individual of processed data and related info per scope | Does not default to identical dataset and format as portability |
| Data portability | Receive and transfer eligible data in reusable form | Does not mean receiving entire databases or system secrets |
| Account backup | Create a snapshot to restore state per design | Vendor-proprietary format may not work elsewhere |
| Report export | Serve a specific viewing or analysis task | Summary PDFs do not satisfy granular data reuse |
| Deletion or closure | End usage and manage data lifecycle | Generating or downloading a portability package does not execute deletion |
| Continuous data sharing | Grant ongoing recipient access over time | One-off export requests do not authorize perpetual integration access |

Make sure users understand which operation they are triggering. Never couple a "transfer data" button to account closure, or treat it as consent for marketing at the recipient.

### 2.2. Legal Examples Carry Application Conditions

Under GDPR, Article 20 sets out the right to receive personal data concerning a subject that they provided, in a structured, commonly used, and machine-readable format, subject to conditions such as automated processing and consent or contract bases specified in the article. It also covers direct transmission where technically feasible while protecting others' rights. [GDPR, Article 20 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679)

Do not assume every service or dataset falls under this exact right. Projects must determine applicable regimes, request types, and obligation scopes. Products may also offer portability broader than statutory minimums by explicit decision, yet still must govern permissions and third-party data.

Never use a portability exclusion rule to reject data belonging to a separate subject access request. For mixed requests, classify and process each part explicitly.

### 2.3. Provided Data Is Not Only Typed Input Fields

WP242 rev.01 explains that "provided" data can encompass data observed from a subject's activity, while distinguishing data inferred or derived by the organization via analytics. Thus, avoid mechanical rules like "export only manually typed fields." [WP29: Guidelines on the right to data portability, WP242 rev.01](https://www.cnil.fr/sites/default/files/atoms/files/wp242_rev01_en-data-portability.pdf)

Accountable teams decide scope by activity and applicable regime. Database tags like `generated`, `event`, or `profile` do not determine eligibility by themselves.

## 3. Data Mapping and Scoping Rules

### 3.1. Decision Table by Data Category

| Example Data Category | Source | Decisions to Clarify | Protection Conditions |
| --- | --- | --- | --- |
| Self-declared learner profile | Account service | Which fields and versions are in scope? | Exact subject only; omit auth secrets |
| Saved course lists | Learning list service | Export order, added dates, and custom tags? | Preserve links and types for reuse |
| Observed activity history | Event service | Which events belong to approved scope? | Do not drop merely for being non-manual; exclude others' data |
| Inferred scores or profiles | Analytics service | Classify separately per applicable requirements | Never infer export or refusal solely from column names |
| Multi-party messages, threads | Collaboration service | Which parts concern subject vs. affect others? | Assess per type, redact/transform safely, preserve valid meaning |
| Proprietary course content | Content store | Distinguish personal data from IP content assets | Do not export full courseware solely due to enrollment links |
| Tokens, API keys, password hashes | Auth system | Exclude from portability package in example | Never reuse credentials as portable user data |
| Audits and internal security logs | Monitoring system | Evaluate separately; never dump entire store blindly | Prevent exposing others or weakening security controls |

Each row needs an owner, decision basis, retrieval point, and tests. Specifications should reference exact field IDs or data contracts rather than saying "export all relevant info" without a catalog.

### 3.2. Resolving Subject and Tenant Accurately

Someone may study across multiple organizations, use multiple contact addresses, or hold linked accounts. Verify request eligibility per scope rather than querying by email alone or matching name substrings.

`tenantId` and `subjectRef` resolve from context, verified relationships, and request rules. Clients may suggest scope yet never unilaterally dictate which tenant or identity the worker exports.

Never use tenant admin rights to export personal packages on behalf of every member by default. Where authorized representatives exist, verify subject, actor, authority proof, scope, and expiration independently.

### 3.3. Protecting Others' Rights Without Rejecting Whole Requests

Multi-party threads should not swing between two extremes: dumping all raw data or denying everything due to third-party presence.

Specify explainable rules: select relevant parts, strip unnecessary details, substitute references where suitable, and route edge cases to dedicated review. Transformations must preserve essential meaning without distorting source facts.

When parts cannot be exported, document omitted scope and rationale per workflow. Never drop data silently while reporting "complete."

## 4. Threat Model for Portability Flows

| Risk ID | Scenario | Resulting Requirement |
| --- | --- | --- |
| R-PORT-01 | Hijacked session requests full data export | Risk-based verification, appropriate alerts, and checks at key milestones |
| R-PORT-02 | Tamper with job ID to steal another user's or tenant's package | Object-level authorization on create, status, cancel, and download |
| R-PORT-03 | Download URL leaks via email, logs, or intermediaries | Controlled delivery, expiry, token protection, and non-public storage |
| R-PORT-04 | Over-privileged worker queries without scope filters | Approved export plan, server-side filters, and out-of-scope checks |
| R-PORT-05 | Export misses sources or spans inconsistent timestamps | Manifest, data cutoff, and clear completion criteria |
| R-PORT-06 | Client enters destination URL targeting internal network | Destination validation and egress controls preventing SSRF |
| R-PORT-07 | Exported file triggers formulas or active content at recipient | Safe formats and data encoding preventing unintended execution |
| R-PORT-08 | Temp files linger or restores revive expired packages | Dedicated retention, derivative cleanup, and post-restore reconciliation |
| R-PORT-09 | Transfer retries create duplicates or falsely report success | Transfer IDs, idempotency, receipts, and unknown-delivery states |

```mermaid
flowchart LR
    U[Requester] --> A[Verify and authorize API]
    A --> Q[(Request and export plan)]
    Q --> W[Scope-limited worker]
    S[(Data sources)] --> W
    W --> V[Schema, scope, and completeness checks]
    V --> B[(Private package store)]
    B --> G[Authenticated download portal]
    G --> U
    B --> T[Transfer engine to verified destination]
    T --> R[Recipient]
```

The user download path and direct-transfer path carry different trust boundaries. A secure download URL does not substitute for destination checks, and TLS alone does not prove the endpoint belongs to the user's intended recipient.

## 5. Specifying Reusable Data Packages

### 5.1. Formats Must Carry Data Contracts

In the example, packages contain the components below. This is an illustrative layout in documentation, not an instruction to create workspace files:

```text
manifest.json
profile.json
saved-learning.jsonl
activity.jsonl
attachments/
schema/
```

"JSON" or "CSV" are merely format names. Specify further:

- Encoding, newline conventions, record delimiters, and schema versions.
- Identifier types: use strings to preserve leading zeros and avoid precision loss.
- Timestamp semantics, timezones, units, enum values, and null rules.
- Links between records and attachments, plus representing omitted objects.
- Data scope, cutoff timestamps, and applied transformations.
- Pagination or chunking without duplicates, gaps, or lost required ordering.

Do not provide screenshots or PDFs alone when machine-reusable data is required. Readable guides may accompany packages yet never substitute for the data contract.

### 5.2. Illustrative Manifest

```json
{
  "exportId": "portability-test-042",
  "formatVersion": "learning-portable-v2",
  "scopeProfile": "learner-portability-v3",
  "subjectRef": "export-subject-01",
  "asOf": "2026-11-27T03:00:00Z",
  "consistencyProfile": "coordinated-cut-v1",
  "generatedAt": "2026-11-27T03:12:00Z",
  "status": "COMPLETE",
  "files": [
    {
      "path": "saved-learning.jsonl",
      "recordCount": 23,
      "mediaType": "application/x-ndjson",
      "digestAlgorithm": "SHA-256",
      "digest": "<computed-from-exact-file-bytes>"
    }
  ],
  "scopeAdjustments": [
    { "category": "third_party_fields", "ruleRef": "privacy-scope-v2" }
  ]
}
```

Values are synthetic fixtures. The digest string is an example placeholder, not a valid checksum. Real packages must include entries for every released file.

The manifest itself requires protection: it reveals which data categories the subject holds. Never leave manifests public while securing only payload files.

### 5.3. Integrity Does Not Equal Completeness or Right Subject

Digests detect modifications relative to reference values. If both files and manifest are altered, checking them against each other proves no provenance. Where provenance is required, establish a trust anchor such as signing and proper key management.

Even with valid digests, a package can still omit a source or include the wrong tenant. Check scope and completeness independently. A format is truly portable only when an independent reader parses it via published schemas without proprietary source logic.

### 5.4. Avoid Corrupting Data Just for Spreadsheet Convenience

CSVs holding user inputs can be interpreted as formulas by spreadsheet tools. OWASP documents CSV Injection risks and application differences; quoting fields alone creates no universal safeguard. [OWASP: CSV Injection](https://community.owasp.org/attacks/CSV_Injection)

One design option uses typed JSON as the primary machine-readable artifact, alongside a spreadsheet view carrying a separate protective profile if needed. Disclose transformations and test against target applications; never silently prepend characters to primary data and claim zero changes.

Attachments also need safe content types, sanitized filenames, and controlled relative paths. Never let user-supplied filenames become OS paths or executable commands.

## 6. Export Flow Design and Completion Conditions

### 6.1. Milestones Requiring Authorization and Verification

1. **Intake:** log request, type, and requested scope; do not treat this as permission to export everything yet.
2. **Verification:** verify subject and representative authority using risk-appropriate methods.
3. **Planning:** lock data profile, sources, cutoff points, third-party rules, and delivery mode.
4. **Build:** worker reads in-scope data and writes output to a non-public staging area.
5. **Validation:** verify schema, forbidden fields, tenant, required components, relations, and manifest.
6. **Publication:** mark ready only if valid and request remains permitted.
7. **Delivery:** verify download permissions or transfer authority, logging minimal evidence.
8. **Expiry and cleanup:** block access and dispose of derivative files per defined lifecycle.

A worker granted multi-source read rights must not expand its own plan. Job status and cancellation endpoints also carry sensitive metadata and require object-level authorization.

### 6.2. Statuses Must Reflect Evidence Levels

| Example Status | Meaning |
| --- | --- |
| `REQUESTED` | Received, possibly awaiting verification |
| `QUEUED` | Eligible and queued per plan |
| `BUILDING` | Generating package internally |
| `VALIDATING` | Under inspection, not yet downloadable |
| `READY` | Complete per profile and deliverable to right subject |
| `TRANSFERRING` | Sending to verified destination |
| `DELIVERED` | Met specific contracted delivery condition; does not prove successful import |
| `DELIVERY_UNKNOWN` | Unclear whether recipient accepted after connection fault |
| `EXPIRED` | New downloads or transfers forbidden |
| `CANCELLED` | Preventable remaining work halted |
| `FAILED` | Failed build or delivery conditions; requires explicit error handling |

Never mark `READY` when only a subset of sources finished. If partial packages are supported, define a separate profile, status, and explanation; never release silently labeled complete.

`DELIVERED` must be defined per channel. Finishing writes to an HTTP socket does not prove the user opened, verified, or imported the package. For direct transfers, an acceptance response also does not prove downstream correct usage.

### 6.3. Data Cutoffs and Concurrent Mutations

A 30-minute job may encounter mutations mid-pagination. Reading live latest state per page without stability rules risks duplicates, gaps, or broken relations.

Define a consistency profile: supported snapshots, log positions, coordinated watermarks, or per-source cutoffs explained clearly. Stamping `asOf` alone does not manufacture a cross-service consistent snapshot.

If contracts demand a coordinated cut, sources must support that mechanism and verify it. If only per-source cutoffs are guaranteed, state that accurately in the manifest; never claim "all data at a single point in time" when untrue.

Deletions or processing restrictions arising mid-job require explicit handling. Prior to publication, re-check request validity and changes that might bar release. Never treat an old snapshot as license to bypass an active restriction decision.

### 6.4. Worker Pseudocode

```text
function buildPortabilityPackage(jobId):
    job = loadJob(jobId)
    requireAuthorizedPlan(job)
    requireNotCancelledOrExpired(job)
    cuts = establishSourceCuts(job.consistencyProfile, job.scope)
    staging = createPrivateStagingArea(job.id)

    for source in job.approvedSources:
        for record in source.readAt(cuts[source], job.serverResolvedScope):
            requireRecordWithinScope(record, job.serverResolvedScope)
            projected = selectApprovedFields(record, job.scopeProfile)
            safeRecord = applyApprovedThirdPartyRules(projected)
            staging.writeTypedRecord(safeRecord)

    manifest = buildManifest(staging, cuts, job.scopeProfile)
    validation = validateSchemaScopeRelationsAndCompleteness(staging, manifest)
    if not validation.passed:
        markFailedWithoutPublishing(job, validation.safeReason)
        scheduleProtectedCleanup(staging)
        return

    requireReleaseStillPermitted(job)
    packageRef = sealPrivatePackage(staging, manifest)
    publishReadyIfJobStillEligible(job, packageRef)
```

`publishReadyIfJobStillEligible` must handle races with cancellation, expiration, or permission changes. Reading status earlier does not guarantee eligibility at publication time.

If publication fails, files in storage remain externally inaccessible and enter lifecycle cleanup. Never return staging paths or source query details in error messages.

## 7. Requester Verification and Secure Delivery

### 7.1. Risk-Based Verification and Exception Paths

Packages hold more data than routine screens, justifying step-up auth or extra checks. Methods must suit subject and data sensitivity, avoiding mandatory ID uploads for all cases.

Locked or inaccessible accounts do not negate an individual's eligibility to request data. Provide controlled intake and verification outside self-service login—balancing low friction against identity assurance.

Never dispatch packages to a newly typed email solely because the caller entered it. Changing delivery addresses or recipients is high-risk, requiring authority checks and potentially re-confirmation per policy.

### 7.2. Authorization Across Every Object and Milestone

Enforce permissions on creation, status checks, cancellation, manifest reads, chunked downloads, and direct transfers. Unguessable job IDs reduce enumeration yet never replace authorization.

For background jobs, re-check during execution and before release if permissions or scope shifted. At download, verify the downloader is the valid subject or active representative and the package is unexpired and uncanceled.

Canceling after partial download or transfer cannot recall already disclosed bytes. UI and audits must reflect true prevention boundaries, never promising remote erasure from recipient machines.

### 7.3. Download Portals, Tokens, and File Stores

A sample design uses private storage and an authenticated portal. The portal checks live job state prior to initiating downloads and governs range requests per policy.

If using signed time-limited URLs, recognize they act as bearer capabilities: anyone holding the URL can download under its constraints. Use short lifetimes, exact object scoping, log exclusions, and revocation matching requirements. Never claim canceling a job instantly revokes issued URLs if underlying storage does not support it.

Email notices may state only that the package is ready and link to an authenticated page. Never attach full personal packages by default or route download tokens through link-tracking analytics.

Protect transit; encrypt stored packages and temp files with appropriate ACLs and key management. Never ship decryption keys alongside the package over the same compromised channel and call them two independent layers.

## 8. Direct Transfer to Another Recipient

### 8.1. Separating Recipient Verification from Requester Verification

A user authorized to request data does not make any arbitrary URL they type a trusted destination. Transfer flows bind subject, package scope, recipient, and specific request.

Designs may use verified recipient directories or policy-defined registration/confirmation workflows. If integration permissions are granted, scope them by action and duration; never ask users to hand over their recipient-service password to the source service.

A one-time export request does not create an ongoing sync link. Recipients must independently evaluate conditions for receiving and using data; portability itself does not automatically grant consent for all new recipient purposes.

### 8.2. Preventing SSRF and Misdirected Transfers

Never let general workers call arbitrary URLs with backend network privileges. Transfer components need destination policies, endpoint verification, and egress controls:

- Permit only contracted protocols, ports, and endpoints.
- Block internal addresses, loopback, metadata services, and out-of-scope admin endpoints.
- Validate redirects and DNS resolution at enforcement time—not only the initial URL string.
- Bind the verified endpoint to the actual connection, preventing TOCTOU gaps.
- Authenticate the remote party appropriately alongside timeouts, size caps, and retry limits.
- Keep credentials and full sensitive URLs out of logs.

Enforce rules at the transfer engine and network egress layers, not solely in URL form validation. Even connection probing can trigger unwanted access and belongs under the same controls.

### 8.3. Timeouts, Retries, and Receipts

If the source finishes sending and loses the response, it cannot know whether the recipient accepted the data. Use `DELIVERY_UNKNOWN`, a transfer ID, and status-query protocols or idempotent retries if the recipient supports them.

Never retry unknown-outcome transfers blindly forever. Nor mark success merely because an internal queue accepted the job.

Receipts should tie to recipient, package ID, format version, scope, and exact delivery outcome. Never dump entire payloads into audits as proof of sending. If a recipient cannot ingest the format, notify technical limits and provide valid alternatives within scope—never degrade into meaningless formats just to claim transferred.

## 9. Acceptable Requirement Set

| ID | Illustrative Requirement Statement | Acceptance Criteria and Evidence |
| --- | --- | --- |
| REQ-PORT-01 | Every request must have server-resolved subject, actor, request type, and scope per approved rules. | Test subject spoofing, tenant tampering, expired representatives; zero unauthorized export plans created. |
| REQ-PORT-02 | Data profiles must map fields, sources, third-party rules, and exclusions prior to release. | Reconcile fixtures against catalog; withheld parts are explained, never silently dropped. |
| REQ-PORT-03 | Machine-readable packages must obey versioned schemas preserving types, relations, and encoding. | Independent parser processes fixtures; leading-zero IDs, nulls, Unicode, and timestamps retain meaning. |
| REQ-PORT-04 | `READY` is set only after all components, scope, integrity, and consistency checks pass. | Simulate missing sources, wrong tenant, or missing files; never published as complete. |
| REQ-PORT-05 | Create, status, cancel, manifest, download, and transfer endpoints enforce object-level authorization. | Use another account and tenant with valid job IDs; zero unauthorized metadata or content leaks. |
| REQ-PORT-06 | Packages and temp files reside in private storage, protected in transit, at rest, and upon decryption per ACLs. | Negative access checks on store, staging, and downloads; audits exclude tokens and business data. |
| REQ-PORT-07 | Permissions and job state are re-verified before publication and before every download start per contract. | Revoke rights or cancel during `BUILDING`/`READY`; subsequent unstarted steps are blocked. |
| REQ-PORT-08 | Direct-transfer targets are verified, request-bound, and governed by egress policy. | Test wrong recipient, internal IPs, redirects, and DNS rebinding; zero forbidden connections. |
| REQ-PORT-09 | System distinguishes ready, delivered, and unknown outcomes; retries never spawn uncontrolled transfers. | Inject timeout post-recipient-accept; verify transfer IDs and accurate state. |
| REQ-PORT-10 | Expired packages block new access and clean up alongside derivatives per schedule. | Test boundaries, range requests, staging copies, and stale-data restores. |
| REQ-PORT-11 | User-controlled data never accidentally becomes formulas, system paths, or executable content in supported profiles. | Test control characters, filenames, CSV fields, and target readers; primary machine format stays intact. |
| REQ-PORT-12 | Processing times and load limits are measured at target scale without dropping rights or silently omitting data. | Load tests specify size, record counts, start clocks, and explicit handling when limits are exceeded. |

Statutory response deadlines require separate tracking in the applicable context. Internal engineering targets do not replace those obligations, and abuse controls must never mechanically reject legitimate large exports.

## 10. Risk-Based and Data-Contract Testing

### 10.1. Test Matrix

| Test Case | Setup or Action | Expected Outcome |
| --- | --- | --- |
| TC-PORT-01 | User A submits request specifying User B's subject | Zero User B data exported; zero fake authority evidence created |
| TC-PORT-02 | Access status, manifest, cancel, or download for another tenant's job | Authorization enforced on all paths; no unauthorized metadata leaked |
| TC-PORT-03 | Export fixture mixing self-declared, observed, inferred, and third-party data | Matches approved profile; never uses single column-name heuristic to drop/keep all |
| TC-PORT-04 | Fixture containing tokens, password hashes, and API keys | Zero secrets in contents, manifest, filenames, or error messages |
| TC-PORT-05 | Data with Vietnamese diacritics, emoji, leading-zero IDs, nulls, and big integers | Schema parser preserves semantics without precision loss |
| TC-PORT-06 | Source stops responding or referenced file missing | Never `READY` under complete profile; error explained safely |
| TC-PORT-07 | Insert, update, or delete records while worker paginates | Output satisfies consistency profile; no uncontracted gaps or duplicates |
| TC-PORT-08 | Cancel or change permissions prior to worker publication | No unauthorized release; already built files remain private |
| TC-PORT-09 | Cancel or expire, then start download or resume range request | Enforces download contract; stale caches or tokens cannot bypass |
| TC-PORT-10 | Submit forbidden transfer target or redirect to internal network | Transfer engine makes zero out-of-policy connections |
| TC-PORT-11 | Recipient accepts data while response drops | Does not falsely assume unsent; unknown status and controlled retry |
| TC-PORT-12 | Export filenames with path traversal and formula-prefixed fields | Zero paths outside package or unintended execution; primary copy preserves raw data |
| TC-PORT-13 | Flip a byte in a file after manifest generation | Validator catches integrity mismatch and rejects package |
| TC-PORT-14 | Parse full fixture package with independent reader | Parses schema, relations, scope, and files without proprietary source software |
| TC-PORT-15 | Restore snapshot containing an expired `READY` job | Reconciliation blocks access and triggers cleanup; never auto-extends |
| TC-PORT-16 | Repeat identical request or exceed resource quotas | Proper idempotency and throttling; never exports partial data marked complete |

Test both required inclusions and forbidden exclusions. Seeing all 23 expected records does not prove the package omits another person's email or metadata secrets.

Test fixtures should carry identifiable markers per subject and tenant while remaining synthetic. SSRF and recipient fault tests must target controlled test endpoints, never real external infrastructure out of scope.

### 10.2. Given–When–Then Criteria

```gherkin
Scenario: Canceling a job before publication never exposes built packages
  Given portability-test-042 belongs to user A
    And worker built files in staging but has not transitioned to READY
  When user A cancels the request and the change commits
    And worker attempts to publish results using stale state
  Then job does not become READY
    And download portal grants no access to the package
    And staging exposes no public route
    And derivative artifacts enter defined disposal lifecycle
```

This tests a publication race requiring versioning or conditional updates. Sequential steps run far apart do not prove TOCTOU safety.

### 10.3. Completeness Metrics Need Reference Baselines

Use fixtures with expected record sets per scope, checking counts alongside IDs and relations. Never take whatever the worker happened to read as ground truth: if a query skipped a source, counts and contents still self-match while missing data.

Tests must cover sources, field projections, tenant filters, time filters, and final pagination pages. When profiles change, update reference baselines per approved scope decisions rather than blindly adjusting numbers to match new output.

## 11. Processing Times, Expirations, and Cleanup

### 11.1. Performance Targets Need Scale and Clocks

For instance, a project may target 24-hour technical turnaround for eligible requests up to 100,000 records and 2 GB of files on a reference setup. Reports must specify whether measurement starts at verification or intake, and which wait times are included.

This is an illustrative engineering target. Actual statutory response clocks must be tracked separately; never drop intake elapsed time by resetting clocks on state transitions.

Larger requests need chunking, scheduling, or dedicated handling. Rate limits, fair queues, and quotas protect resources yet must never truncate data and present the package as complete.

### 11.2. Separating Lifetimes of Requests, Packages, Tokens, and Evidence

| Object | Illustrative Technical Policy | What to Verify |
| --- | --- | --- |
| `READY` package | Allows download starts for 72 hours from ready | Past cutoff, no new downloads start; polling never auto-extends |
| Short-lived download token | If used, valid at most 5 minutes and capped by package expiry | Test boundaries, live permissions, and actual revocation |
| Staging or failed job outputs | Queued for cleanup within 24 hours of terminal state per example | Stay private while awaiting; monitor cleanup failures |
| Audits and scope decisions | Per purpose and separate approved retention | Never retain full payloads merely to prove request handling |

Lifetimes in this table are illustrative choices. Blocked access and physical deletion are distinct milestones; track both alongside copies in caches, replicas, or backups.

Define behavior for downloads actively streaming at expiry. For example, block all new downloads post-expiry while allowing an already authorized stream a capped completion window. If immediate termination is required, transport must support it; never assume start-time checks recall sent bytes.

### 11.3. Restores Must Not Revive Download Rights

Post-restore, previously `READY` jobs may now be expired, canceled, or unauthorized. Reconcile current clock, permission states, and required history before opening the download portal.

Export packages are delivery derivatives, not permanent account backups. Policies may choose regeneration from source when needed rather than long-term package retention, provided source mutations are handled and new package cutoffs are explained.

## 12. Audits and Notices Without Extra Disclosure Paths

Auditable events include intake, verification, scope decisions, build start, validation failures, ready, download grants, direct transfers, cancellations, expirations, and file cleanups.

```json
{
  "event": "portability_release_decision",
  "requestRef": "portability-test-042",
  "subjectRef": "learner-test-17",
  "actorRef": "learner-test-17",
  "scopeProfile": "learner-portability-v3",
  "packageRef": "private-package-test-08",
  "deliveryMode": "authenticated_download",
  "decision": "allowed",
  "policyVersion": "portability-policy-v4",
  "correlationId": "trace-test-29"
}
```

Never log data packages, keys, cookies, signed URLs, or recipient tokens. References themselves require restricted access since they link subjects to export activity.

User notices must distinguish "received," "processing," "package ready," "delivered to channel," and "delivery outcome unknown." Never send a notice claiming the recipient imported successfully based solely on transmission completion.

Monitor per-source error rates, wait times, authorization failures, anomalous volumes, overdue uncleaned packages, and unresolved direct transfers. Alerts must aid investigation without carrying unnecessary personal payloads.

## 13. Traceability from Risks to Evidence

| Risk | Requirement | Architectural Decision | Key Evidence | Example Owner |
| --- | --- | --- | --- | --- |
| R-PORT-01, R-PORT-02 | REQ-PORT-01, REQ-PORT-05, REQ-PORT-07 | Risk-based verification, job-level auth, re-checks | TC-PORT-01, TC-PORT-02, TC-PORT-08, TC-PORT-09 | Identity team, app team |
| R-PORT-03 | REQ-PORT-06, REQ-PORT-10 | Private store, download portal, expirations, cleanup | Negative checks, TC-PORT-09, TC-PORT-15 | Platform team |
| R-PORT-04 | REQ-PORT-01, REQ-PORT-02 | Server-side export plan, field projection, third-party rules | TC-PORT-01 to TC-PORT-04 | Data owners |
| R-PORT-05 | REQ-PORT-03, REQ-PORT-04 | Schemas, consistency profiles, manifests, conditional release | TC-PORT-05 to TC-PORT-07, TC-PORT-13, TC-PORT-14 | Data team |
| R-PORT-06 | REQ-PORT-08 | Transfer engine with destination and egress policies | TC-PORT-10 | Platform, InfoSec |
| R-PORT-07 | REQ-PORT-11 | Primary machine profile, safe encoding, controlled paths | TC-PORT-12, TC-PORT-14 | Application team |
| R-PORT-09 | REQ-PORT-09 | Transfer IDs, idempotency, unknown states | TC-PORT-11, TC-PORT-16 | Integration team |

Adding data sources, schemas, tenant models, recipient systems, URL signing mechanisms, or deletion rules can invalidate assumptions. Re-evaluate related requirements during design, implementation, and operations—not only at initial launch.

Test evidence must specify versions, fixtures, target systems, and boundaries. Passing one independent parser does not prove compatibility with all providers; tie conclusions strictly to contracted profiles tested.

## 14. Practice Exercise

A learning platform has a "Download All Data" button. The backend accepts `userId` and `tenantId` from the request body, builds a ZIP using an admin account, and emails a public URL. The package includes profile, learning history, group messages, and integration tokens. If a source errors, the worker skips it and still reports complete. Users can also enter any arbitrary URL for direct delivery.

Draft a replacement specification:

1. Distinguish request types and catalog data to include, handle specially, or exclude.
2. Define subjects, tenant scope, and representatives; write authorization rules for every API.
3. Propose schemas, manifests, consistency profiles, and completeness checks.
4. Write at least six tagged requirements with error behaviors and acceptance criteria.
5. Design the download portal, lifetimes, cancellation, and derivative cleanup.
6. Design the direct-transfer flow with destination verification, SSRF prevention, and unknown-outcome timeout handling.
7. List test cases for third-party data, CSVs, concurrent pagination, restores, and revoked permissions.
8. Identify residual limits, especially already-downloaded data and recipient ingestion capabilities.

A sound design enables users to receive meaningful, reusable data while preserving exact subject, scope, delivery boundaries, and lifecycle controls—turning data portability into concrete, measurable, verifiable security and privacy requirements.
