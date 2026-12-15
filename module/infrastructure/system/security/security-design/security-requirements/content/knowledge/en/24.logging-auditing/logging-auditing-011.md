# Data export

## 1. Export audits must answer how far data traveled

Data export is the process of creating or transmitting a data representation across current processing boundaries: downloading CSVs, generating reports, exporting PDFs, sending files to partners, or streaming data to another system.

In the Logging and Auditing chapter, the goal is identifying which evidence explains who requested it, the permitted scope, what data was actually generated, who received access, and what delivery outcome was observed.

An access log showing HTTP 200 for a job-creation API does not prove a file was generated. An existing object does not prove anyone downloaded it. A download request logged as successful on the server also does not prove the recipient read the contents.

OWASP includes data import and export—including on-screen reports—among high-risk functions to consider logging. See [OWASP Logging Cheat Sheet — Which events to log](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#which-events-to-log).

In the security requirements module, specifications must link:

> Export risk → milestones to prove → minimal audit data → trusted sources → durable recording and reconciliation → conclusion limits.

Audits support accountability and detection; authorization, data minimization, and distribution controls must still be enforced at their respective boundaries.

## 2. Inventorying export flows and investigative questions

### 2.1. More than a CSV download button

| Illustrative flow | Evidence characteristics to consider |
|---|---|
| Synchronous export | Permission decision, scope, and content transfer may occur in one request |
| Background export job | Must link requester to worker, each run, artifacts, and downloads |
| Scheduled report | Configurer, current delegating subject, schedule run, and recipients may differ |
| Partner data transfer | Must separate sent, partner-accepted, and confirmed processing |
| PDF export or print | Involves artifacts or distribution channels beyond HTML responses |
| Queries and on-screen reports | Can deliver large data volumes even without an export file |
| Admin or support tools | Have direct read paths and different permissions from normal users |
| Export via object storage | App, gateway, and object store may observe different milestones |

Scope must state which paths fall under the project's responsibility. Instrumenting only the CSV controller does not support concluding every data-egress path is observed.

### 2.2. Questions requiring evidence

For a specific case, the system should help determine:

- Who initiated the request, who executed it, who approved if applicable, and who was permitted to receive it?
- Which tenant did the request belong to, and which policy evaluated it?
- How did requested scope differ from authorized scope and actual scope?
- Which artifact belonged to which run, generated from which snapshot or source read method?
- How many rows or bytes were generated under the chosen counting definition?
- Through which channel and time window was access granted?
- Were any accesses or transfers observed, and with what confidence level?
- Were any parts failed, cancelled, expired, or lacking evidence?

Not every question requires content data. Controlled references and metadata can suffice for investigation if designed upfront.

## 3. Threat model for export evidence

| Risk | Situation | Requirement goal |
|---|---|---|
| R1: broken evidence chain | Only job-creation events exist, unable to link artifacts and downloads | Clear milestones, correlation IDs, and responsible sources |
| R2: misrecorded scope | Logs record client-sent filter while worker exports more broadly | Separate requested, permitted, and actual scope |
| R3: misattributed subject | Only worker service account or signing key visible | Distinguish initiator, workload, and observed identity |
| R4: false success reporting | Partial file or dropped connection still logged as "data received" | Precise status definitions and observation points |
| R5: audit leaks data | Logs hold CSVs, raw SQL, sensitive filters, or tokenized URLs | Minimize and protect before distributing events |
| R6: loss or double-counting | Retries, late events, or incomplete provider logs | Durable recording, deduplication, reconciliation, and gap visibility |
| R7: unauthorized audit reading/editing | Support reads cross-tenant exports or alters traces | Authorization, integrity protection, and auditing audit access |
| R8: evidence or copies kept too long | Exports, logs, mappings, and backups lack clear lifecycles | Retention and ownership for each data class |

Account for attackers controlling clients, user accounts, workers, artifact stores, or operator accounts. A single logging mechanism does not provide every assurance level against all those capabilities.

A user permitted to export can still abuse permissions in volume or purpose. Conversely, rising volume alone is insufficient to conclude malicious behavior without examining schedules and business context.

## 4. Lifecycle event catalog

### 4.1. Every milestone must have concrete meaning

| Milestone | Illustrative event | What the event can prove |
|---|---|---|
| Request received | `EXPORT_REQUEST_RECEIVED` | Source received a request; does not assert allowed |
| Permission evaluation | `EXPORT_DECISION_RECORDED` | Policy evaluated a decision and scope |
| Approval if applicable | `EXPORT_APPROVAL_RECORDED` | Authoritative subject decided per workflow |
| Execution started | `EXPORT_GENERATION_STARTED` | A worker and attempt began processing |
| Artifact created | `EXPORT_ARTIFACT_GENERATED` | Artifact and actual metadata recorded at defined milestone |
| Publishing permitted | `EXPORT_ARTIFACT_PUBLISHED` | Artifact transitioned to accessible state per contract |
| Access granted | `EXPORT_ACCESS_GRANTED` | Scoped permission or access means granted |
| Transfer started | `EXPORT_DELIVERY_STARTED` | A distribution path began serving per observation point |
| Transfer observation ended | `EXPORT_DELIVERY_OBSERVED` | Server or channel observed concrete outcome of transfer attempt |
| Failure or cancellation | `EXPORT_ATTEMPT_FAILED`, `EXPORT_CANCELLED` | An attempt or request ended per recorded cause |
| Access terminated | `EXPORT_ACCESS_EXPIRED`, `EXPORT_ACCESS_REVOKED` | Access capability handled at defined boundary |
| Artifact cleanup | `EXPORT_ARTIFACT_DISPOSAL_RECORDED` | Lifecycle action outcome within verified scope |

Event names are illustrative designs, not mandatory standards. A project may use fewer event types with clear `phase` and `outcome` fields.

### 4.2. Decision, execution, and verification must not merge

`ALLOWED` is a decision outcome. `GENERATED` describes an artifact. `DELIVERY_STARTED` describes a transfer attempt. They do not substitute for one another via a generic `SUCCESS` state.

A "job accepted" response does not prove a worker ran. A partner receipt may confirm task acceptance only, not that data was imported or read.

When outcomes are indeterminate, events must represent that. Never fill in "failed" or "succeeded" simply because a code path lacked an unknown-state branch.

### 4.3. Recording meaningful denial decisions too

Over-privileged requests, requests for disallowed columns, cross-tenant artifact downloads, or expired-link uses can be vital investigative signals.

Metadata in denial events must also be bounded. Never log full data of resources the caller was unauthorized to learn just to explain why they were denied.

## 5. Schema linking subject, scope, and artifact

### 5.1. Field groups to select

| Group | Illustrative fields | What to specify |
|---|---|---|
| Event | `eventId`, `eventType`, `schemaVersion` | Specific observation and interpretation |
| Time and source | `occurredAt`, `observedAt`, `producerId`, `release` | Which source knew what, and when |
| Workflow | `requestId`, `jobId`, `generationAttemptId` | Request, job, and individual execution attempt |
| Subject | `initiatorRef`, `executorRef`, `approverRef` | Initiator separated from worker or approver |
| Organizational scope | `tenantRef` or corresponding `scopeRef` | Values from verified context |
| Policy | `decision`, `reasonCode`, `policyVersion` | Decision at which milestone and lookupable basis |
| Data | `datasetRef`, `requestedScopeRef`, `effectiveScopeRef`, `schemaRef` | Requested scope, permitted scope, and output shape |
| Data source | `snapshotRef` or `consistencyMode` | How dataset was determined at runtime |
| Artifact | `artifactId`, `artifactVersion`, `contentDigest` if appropriate | Link to exact produced artifact |
| Volume | `rowsWritten`, `artifactBytes`, `countDefinition` | Rules for counting rows, headers, formats, and bytes |
| Distribution | `accessGrantId`, `deliveryAttemptId`, `recipientRef` | Granting access differs from each usage attempt |
| Outcome | `phase`, `outcome`, `evidenceRef` | Observed state and supplemental evidence |

Every event need not include every field. Pre-job denial events lack job IDs or artifacts. Streaming flows may create no durable file and need transfer-session references.

### 5.2. Actor and tenant must come from appropriate sources

Users may submit tenant IDs, purposes, or recipient addresses in requests. Audits must separate requested data from verified, accepted information.

Workers often use workload identities to read data. If audits log only that service account, tracing the authorizing person or schedule becomes hard. Link initiator, decision, and execution.

For scheduled exports, retain approved schedule configs and accountable subjects. Never assume someone who created a schedule long ago is the current executing identity on every download.

### 5.3. Actual scope needs separate evidence

Raw client filters do not prove the worker enforced those filters. Record permitted scope outcomes and how the worker bound queries to that scope.

If data mutates during export, snapshots or consistency modes help explain the dataset. Never log an initial estimate as actual rows written to the file.

Output schemas need clear references or versions. An accurate row count can still accompany unauthorized sensitive columns; audits must not store only `rowCount` and conclude scope complied.

## 6. Event and reconciliation-chain example

### 6.1. Artifact generation event

Suppose a job generates a customer CSV under an approved column profile:

```json
{
  "schemaVersion": 1,
  "eventId": "event-example-111",
  "eventType": "EXPORT_ARTIFACT_GENERATED",
  "occurredAt": "2026-11-27T08:00:00Z",
  "producerId": "customer-export-worker",
  "tenantRef": "tenant-example-a",
  "initiatorRef": "user-example-7",
  "executorRef": "workload-example-export",
  "requestId": "request-example-83",
  "jobId": "job-example-17",
  "generationAttemptId": "generation-example-2",
  "datasetRef": "dataset-example-customer",
  "effectiveScopeRef": "scope-example-31",
  "schemaRef": "customer-contact-export-example-4",
  "snapshotRef": "snapshot-example-9",
  "policyVersion": "export-policy-example-4",
  "artifactId": "artifact-example-17",
  "artifactVersion": "version-example-2",
  "rowsWritten": 2500,
  "artifactBytes": 153600,
  "countDefinition": "DATA_ROWS_EXCLUDING_HEADER",
  "outcome": "GENERATED"
}
```

All values are synthetic and the schema belongs to the illustrative app. The event neither claims the file was downloaded, recipients read it, nor all data was permitted solely from volume.

If the job reruns, assign a new `generationAttemptId` and clear identification of which artifact is published. Never reuse one immutable ID for differing contents without explicit versions or relationships.

### 6.2. Chain that must be linkable

```text
request-example-83
    → permission and scope decision
    → job-example-17
    → generation-example-2
    → artifact-example-17 / version-example-2
    → publication decision
    → access grant or download session
    → each delivery attempt and observed outcome
```

Investigations must examine these links and identify missing segments. Never stitch solely by filename or nearby timestamps when similar exports occur.

### 6.3. References and digests have limited roles

Scope references must point to protected metadata with stability sufficient to explain decisions over required lifecycles. Never let in-place scope edits alter historical interpretation.

Artifact digests aid verifying content integrity when paired with proper evidence. They do not prove authorization or completeness of data, and can also reveal equality across files.

Never store hashes of individual emails or phone numbers and assume they are anonymous. Assess linkability and retention purposes of references or digests.

## 7. Durable recording at meaningful boundaries

### 7.1. Job creation and events must coordinate

If a job commits while the decision event is lost, investigations lack basis. If logging "job created" first and the transaction rolls back, logs describe something that never occurred.

When sharing a transaction boundary, job state and outbox events can commit together. Publishers forward with retries and deduplication per contract.

Specify which milestone counts as durable, fault tolerance, and reconciliation methods. An async logging library accepting a call does not prove the event durably exists at destination.

### 7.2. Off-database artifacts need dedicated workflows

Writing objects and updating jobs usually do not share an atomic transaction. Illustrative flow:

```text
Create artifact in undistributed area
    → verify write outcome, version, schema, and actual metadata
    → bind artifact to job and attempt
    → record publication decision with required audit evidence
    → open access via controlled path
```

If a worker stops after creating the object but before recording state, orphaned artifacts remain. Reconcile, quarantine, or clean per policy; never treat that object as an approved export.

If using `ready` states and database outboxes, distribution paths must actually enforce those checks. A public object or alternate read path bypassing checks breaks this boundary.

### 7.3. Record exact milestone before data leaves the system

For sensitive exports, projects may require access-grant decisions to be durably written before issuing links or serving contents.

Pre-transmission events must accurately state access was granted or distribution prepared. Never call them "transfer complete." When servers observe transfer start and end, emit corresponding supplemental events or outcomes.

No simple transaction spans audit databases and every byte reaching recipient devices. Crashes between milestones can leave indeterminate outcomes. Contracts and reports must represent that limit.

### 7.4. Audit errors must not alter authorization decisions

If mandatory durability conditions fail, flows must pause or deny per chosen policy. Never let logger exceptions fall into a default artifact-publishing branch.

If the collector temporarily fails while durable outboxes meet contracts, systems may proceed under approved policies. Enforce backlog bounds, capacity limits, and conditions to stop granting further access.

Distinguish loss of immediate queryability from loss of mandatory evidence. Do not apply identical responses to all logging errors without examining design.

## 8. Download paths, signed links, and provider logs

### 8.1. Authenticated application downloads

When content passes through an authenticated download service, it can record the verified caller, active permission decision, artifact version, and `deliveryAttemptId`.

Cover fresh downloads, resumes, range requests if supported, redirects, CDNs, and other paths serving artifacts. Metadata-only or HEAD requests must not count as downloading full data.

If connections end abnormally, events must state what the server observed and byte counts per source definition. Never conclude the recipient definitely received zero data.

### 8.2. Presigned URLs are an access capability

A signed link can be forwarded to others. Identities in storage logs are not necessarily the application user utilizing the link.

Amazon S3 documentation notes presigned URLs act as bearer tokens, with logs identifying the signer rather than asserting who used the link later; issuance should be logged at the app for reconciliation. See [Amazon S3 — Auditing presigned URLs](https://docs.aws.amazon.com/AmazonS3/userguide/using-presigned-url.html#auditing-presigned-urls).

Thus, "issued link to U" does not prove "U downloaded." Keep distinct attributes: grantee, signer, store-observed request, and user-attribution confidence.

If business rules require identifying downloaders by app session, choose distribution paths capable of enforcing that. Never infer that capability merely from signed URLs.

### 8.3. Checking data-tier observability configuration

Bucket admin logs and object-read logs have different scopes. In the S3 example, CloudTrail data events are not logged by default and do not appear in Event history; configure per resource and event type. See [Amazon S3 CloudTrail events](https://docs.aws.amazon.com/AmazonS3/userguide/cloudtrail-logging-s3-info.html).

This exemplifies checking provider contracts. An option labeled "audit enabled" somewhere does not prove all data-read paths are covered.

Verify with permitted test reads in test environments, confirming source, operation, resource version/reference, and latency per contract. Do not inspect config files alone.

### 8.4. Late or missing logs must be interpreted accurately

Amazon S3 server access logging is documented as best-effort, lacking completeness or timeliness guarantees and potentially containing duplicates. See [Amazon S3 — Best-effort server log delivery](https://docs.aws.amazon.com/AmazonS3/userguide/ServerLogs.html#LogDeliveryBestEffort).

One consequence of that limit is never treating absent records as definitive proof of zero requests. When a source lacks guarantees for audit goals, add supplementary sources or change distribution paths.

A 60-second queryability target for internal events, if present, does not apply automatically to provider logs with different delivery times. Dashboards must separate sources and latency states.

### 8.5. Do not log raw links for easy reconciliation

Applications should store `accessGrantId` or issuance references, artifacts, expirations, and authorized subjects per schema. Never log full presigned URLs or credentials.

Some infrastructure logs capture sensitive URIs or queries. Control permissions at origin sinks and sanitize before forwarding elsewhere—do not fix only app events and overlook this source.

## 9. Counting volume and contextual behavioral detection

### 9.1. Quantities are not interchangeable

| Quantity | Question answered | Limits |
|---|---|---|
| Request count | How many export intents were received | May include retries or denials |
| Job count | How many processing units were created | One job has multiple attempts |
| Artifact count | How many content artifacts created or published | An artifact may never be downloaded |
| Access grant count | How many access capabilities granted | One grant may be used multiple times by design |
| Delivery attempt count | How many requests or transfer sessions | Includes resumes, range requests, and failures |
| Rows written | How many data rows written to artifact | Not automatically unique individuals or rows read |
| Bytes observed | Bytes observed by distribution source per definition | Involves compression, overhead, retries, and overlaps |

For example, a 2,500-row artifact downloaded twice does not mean 5,000 unique individuals. Logging the same request twice also does not create two real downloads.

### 9.2. Bytes and rows need counting definitions

Specify whether `artifactBytes` means object size, uncompressed content, or encrypted form. On transfer paths, sources may measure app-written bytes rather than bytes guaranteed saved on user devices.

Range requests can overlap. Their byte sum can exceed artifact size; never use that sum to infer unique rows received.

`rowsWritten` must specify whether headers, totals, extra sheets, or error rows are counted. One row might represent multiple subjects, so never convert row counts directly into person counts.

### 9.3. Detection must weigh accumulation and context

Monitor volume by initiator, workload, tenant, dataset, and time window. Splitting exports into many small files may stay under per-file thresholds while dramatically increasing total volume.

Reconcile against scheduled runs, role shifts, data types, new recipients, and denied request sequences. A valid reconciliation export differs from repeatedly probing sensitive schemas.

Metric labels should use finite catalogs like data class and operation. Request IDs, links, emails, or arbitrary object keys must not become unbounded labels.

An alert denotes a signal and evidence to inspect, never declaring unauthorized leakage solely because volume increased.

## 10. Minimization, permissions, and evidence lifecycle

### 10.1. Do not create a second export inside logs

Audits rarely need CSV contents, sample records, full SQL, or every filter value. That data can make audit stores as sensitive as the exported source itself.

Use `datasetRef`, `schemaRef`, `scopeRef`, and approved aggregate attributes. References must suffice to explain decisions within required retention, carrying access controls and expiration handling.

Scopes with sensitive conditions also need protection. Hashing filters or IDs does not eliminate guessing or linkability.

Inputs like filenames, free-form reasons, and recipient names must be validated, bounded, and encoded. Never let them inject fake events or markup into viewers.

### 10.2. Protecting sources and integrity

Event-emitting workloads need only scoped permissions by type and scope. Investigators need case-scoped read rights; modify, delete, or retention-change permissions require separation and auditing.

Immutable storage, manifests, or integrity checks may fit the threat model. Define trust roots and gap detection rather than merely checksumming one log file.

Integrity mechanisms do not prove events were not mis-scoped at the source. Combine worker checks and reconciliation against inventories, job states, or other sources.

### 10.3. Auditing viewing and exporting of audits

Lookup tools must verify tenant, case, role, and permitted fields. Knowing a job ID or artifact ID does not grant reading corresponding audits.

Exporting audit results creates a new artifact requiring recipient, schema, download, and lifecycle management. Never skip controls merely because it serves internal investigation.

### 10.4. Separating artifact lifecycle from audit lifecycle

An artifact's download window may expire after 15 minutes and be purged within 24 hours, while audit metadata stays longer per policy. These serve distinct goals.

Expired access does not prove objects were deleted. Deleting primary objects does not prove versions or backups ended their lifecycle. Disposal events must state verified scope and level.

Audits may retain minimal references and evidence per purpose, never keeping raw export data by default simply because audit retention is longer.

## 11. Measurable requirement example and acceptance matrix

### 11.1. Admin portal assumptions

The illustrative project uses background jobs, a private artifact store, and an authenticated download service. The team selects:

- Export decisions, artifact creation, publication, access grants, download denials, and distribution outcomes belong to the mandatory event catalog.
- Every event has IDs, source, and references linking request, job, attempt, artifact, or grant per milestone.
- Mandatory events in committed flows are unsampled.
- Publication or access-grant decisions have durable evidence at approved boundaries prior to opening access.
- Internal events queryable within 60 seconds from source durable write under normal pipeline operation.
- Reconciliation discrepancies or backlogs exceeding 5 minutes emit operational signals.
- JSON events do not exceed 8 KiB UTF-8 and carry no payloads or access-secret URLs.
- Audit metadata in primary stores retained 90 days per chosen trusted anchor; copies and mappings have dedicated policies included in overall retention bounds.

**Figures are illustrative assumptions, not default requirements from OWASP or AWS.** Guarantees for internal sources and providers must be described separately.

If pipelines fail mandatory durability requirements, flows may hold or deny per policy. Rising load is never a reason to silently disable audits and distribute normally.

### 11.2. Risk, requirement, and acceptance evidence matrix

| Code | Risk | Concrete requirement | Acceptance evidence |
|---|---|---|---|
| EXA-01 | R1 | Catalog covers in-scope APIs, jobs, schedules, and distribution paths | Execute each simulated flow; verify accountable source and missing milestones if any |
| EXA-02 | R1, R4 | Separate decision, artifact creation, publication, and distribution; cover denials | Denied requests emit no artifact-creation success events; job-accepted APIs never reported as downloaded |
| EXA-03 | R3 | Preserve initiator, workload, approver, and access-granted subject links where applicable | Background jobs and schedules never show only service accounts; self-declared actors or tenants never treated as verified |
| EXA-04 | R2 | Requested, effective, and actual scopes have versioned references and schemas | Test data with unauthorized columns or rows excluded from artifacts; metadata matches actual results |
| EXA-05 | R2, R4 | Artifacts bind to exact attempts, versions, and post-write measured metadata | Worker retries or partial objects never mis-published; digests match inspected artifacts |
| EXA-06 | R6 | Durable writes precede publication or access-grant boundaries per policy | Fault mandatory durable store: object stays private with no links issued; qualifying outboxes processed per contract |
| EXA-07 | R3, R4 | Each distribution attempt clarifies identification level and observed outcome | Forwarded links not misattributed conclusively to grantee; dropped connections never become "user read" |
| EXA-08 | R6 | Deduplicate events and separate job, artifact, grant, and delivery attempt counts | Event retries never inflate job counts; redownloads or ranges match counting definitions without inferring person counts |
| EXA-09 | R5 | Minimal schemas, pre-distribution sanitization, and anti-log-injection | Tokens, signed URLs, sensitive filters, and test payloads absent from prohibited sinks; zero forged events |
| EXA-10 | R7 | Audit read, export, and config-change permissions scoped by tenant and role | Tampering job ID, tenant, or endpoint yields no unauthorized audits; policy edits leave dedicated trails |
| EXA-11 | R6 | Source reconciliation, backlog alerts, and evidence quality visibility | Stop log sources or drop events controllably; reports show gaps rather than concluding zero exports |
| EXA-12 | R8 | Retention and disposal of artifacts, audits, mappings, versions, and backups scoped clearly | Test download expiry, artifact cleanup, and audit lifecycles; reports never equate expiry with deleting all copies |

Checks must inspect events alongside actual states and data. A self-declared log saying "valid scope" is insufficient to accept export scoping.

### 11.3. Acceptance criteria for durable recording before distribution

```gherkin
Given artifact A has been created in a private area
And policy requires durable evidence before publication
When the mandatory durable store cannot accept the event
Then A is not opened for access along distribution paths
And no download links or access permissions are issued to recipients
And pending or denied status is reflected per policy
And no payload or tokenized URL is written to fallbacks
```

### 11.4. Acceptance criteria for interrupted transfers

```gherkin
Given an authenticated and permitted download session
When the server observes connection drop after sending a partial stream
Then the delivery attempt records an interrupted observation outcome
And byte counts if present follow the measuring source's definition
And reports do not claim the recipient received zero data
And nor do they claim the recipient received or read the entire artifact
```

### 11.5. Acceptance criteria for missing storage logs

```gherkin
Given an access log source carries best-effort guarantees per contract
When no records are found for a time interval
Then reports state the source and latency or coverage limits
And do not conclusively assert zero requests occurred
And reconcile against alternative sources if goals require
```

These snippets are criteria for building project tests, not statements that an actual system has passed those checks.

## 12. Investigation, operations, and change management

### 12.1. Testing errors and bypass paths

Test data must cover valid requests, privilege escalations, tenant switches, worker crashes, partial artifacts, retries, repeated downloads, resumes, and forwarded links.

Test direct object-read paths or admin tools if in scope. Fully instrumented application flows cannot compensate for completely unmonitored, uncontrolled alternate data paths.

Test automated channels like scheduled reports, emails, and partners. Schedule creators, executing workloads, and recipients must be accurately interpreted along evidence chains.

### 12.2. Reports must preserve conclusion limits

Reports can state artifacts were generated, links issued, and read requests observed per defined sources. Conclude about recipients or read content only when appropriate evidence exists.

When data-loss gaps, delayed logs, or collection config shifts occur, document reconciliation impacts. Never backfill fake events as if observed earlier.

Insufficient evidence for a conclusion is also a manageable outcome. It identifies where architecture or logging policies need improvement.

### 12.3. Architectural changes must update audits

Moving from app-proxied downloads to signed links alters downloader identification capability. Enabling CDNs, ranges, compression changes, or worker splits also shifts counts and observation sources.

When updating schemas, policies, or transaction boundaries, update event catalogs, mappings, runbooks, and tests. Keeping a field name while changing its meaning corrupts historical reports.

### 12.4. Specification statements needing clearer wording

| Vague statement | What must be added |
|---|---|
| "Log every export" | Milestone: request receipt, file creation, access grant, or data transfer |
| "Log who downloaded" | Authenticated identity, link signer, grantee, or observed network source |
| "Log filters and row counts" | Permitted scope, snapshots, schemas, actual counts, and counting rules |
| "HTTP 200 means success" | Success of which step and which data was observed |
| "Storage logs are enough" | Event types, source config, completeness, latency, and correlation IDs |
| "Logs hold no sensitive data" | Payloads, tokens, URLs, raw queries, references, and linkability |
| "Keep audits 90 days" | Anchor timestamp, indexes, mappings, evidence exports, backups, and exceptions |
| "No downloads seen means no leak" | Source quality, alternate access paths, and conclusion bounds |

An audit specification for data export must connect **request → permission and scope decision → execution attempt → artifact → access grant → observed distribution outcome → lifecycle and reconciliation**. This chain lets organizations explain data egress with properly scoped evidence while avoiding new leaks inside the audit system itself.
